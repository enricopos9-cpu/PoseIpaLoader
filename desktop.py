import json, secrets, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import msvcrt, flow
import pose, details, catalog, updates, inventory, tempfile, os
ui = flow.Flow()

TOKEN = secrets.token_urlsafe(32)
selected = None
busy = threading.Lock()
last = time.monotonic()
LANGUAGE = pose.HOME / "language.txt"
LANGUAGES = ("it","en","es","fr","de","pt")
verified = None

def register(file):
    global selected
    app=pose.inspect_ipa(file)
    key=pose.digest(file)
    meta=catalog.register(pose.HOME,file,app,key)
    selected=(file,key)
    return meta

def upload(stream,size):
    if not 0<size<=12*1024**3:
        raise ValueError("Archivio danneggiato o oltre 12 GB non compressi.")
    folder=pose.HOME/"Imports"
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder,suffix=".ipa",delete=False) as f:
        path=pose.Path(f.name)
    try:
        with path.open("wb") as out:
            while size:
                block=stream.read(min(size,1024*1024))
                if not block: raise ValueError("Trasferimento interrotto")
                out.write(block)
                size-=len(block)
        bid=pose.inspect_ipa(path)
        key=pose.digest(path)
        dest=folder/(bid[:85]+"-"+key[:16]+".ipa")
        os.replace(path,dest)
        global selected
        meta=catalog.register(pose.HOME,dest,bid,key)
        selected=(dest,key)
        return meta
    finally:
        path.unlink(missing_ok=True)

def action(cmd, data):
    global selected, verified
    if cmd in ("poseFiles","poseImport","poseRequests"):
        import posestore
        uid=data.get("uid")
        if not uid or pose.devices().get(uid)!="USB":
            raise ValueError("Collega il dispositivo via USB.")
        if cmd=="poseRequests":
            requests=posestore.receive(uid,None,ui,requests=True)
            return dict(requests=posestore.match_requests(uid,requests))
        if cmd=="poseFiles":
            return dict(files=posestore.receive(uid,None,ui))
        path,bid,key=posestore.receive(uid,data["name"],ui)
        meta=catalog.register(pose.HOME,path,bid,key)
        selected=(path,key)
        return meta
    if cmd=="posestore":
        import posestore
        if not data.get("uid"):
            raise ValueError("Collega e seleziona un dispositivo")
        pose.target(pose.devices(),data["uid"])
        if not flow.account():
            raise ValueError("Accesso Apple richiesto.")
        path,key=posestore.acquire(ui)
        if ui.cancelled:
            raise ValueError("Operazione annullata.")
        catalog.register(pose.HOME,path,posestore.BUNDLE,key)
        # Keep the user's IPA selection untouched.
        original=selected
        try:
            selected=(path,key)
            return action("installa",data)
        finally:
            selected=original
    if cmd=="connections":
        return pose.devices()
    if cmd=="updates":
        return updates.check(pose.HOME)
    if cmd=="library":
        return catalog.recent(pose.HOME)
    if cmd=="reuse":
        path,meta=catalog.find(pose.HOME,data["key"])
        file=pose.Path(path)
        if not file.is_file() or pose.digest(file)!=data["key"]:
            raise ValueError("Seleziona di nuovo il file.")
        selected=(file,data["key"])
        return meta
    if cmd in ("inventory","icons","wifi"):
        devices=pose.devices()
        uid=pose.target(devices,data["uid"])
        if cmd=="wifi" and devices[uid]!="USB":
            raise ValueError("Collega il dispositivo via USB.")
        return inventory.fetch(uid,cmd,data,catalog.managed(pose.HOME,uid))
    if cmd=="theme":
        if data.get("value") not in ("light","dark","auto"): raise ValueError("Invalid theme")
        pose.HOME.mkdir(parents=True,exist_ok=True)
        (pose.HOME/"theme.txt").write_text(data["value"])
        return dict(ok=True)
    if cmd == "language":
        language = data.get("language")
        if language not in LANGUAGES:
            raise ValueError("Invalid language")
        pose.HOME.mkdir(parents=True,exist_ok=True)
        LANGUAGE.write_text(language,encoding="ascii")
        return dict(ok=True)
    if cmd == "photo":
        account = flow.account()
        if data.get("account")!=account:
            raise ValueError("Account cambiato. Aggiorna la schermata.")
        return dict(photo=details.photo(account,data.get("image")))
    if cmd == "status":
        rows = json.loads(pose.STATE.read_text()) if pose.STATE.exists() else []
        online=True
        try:
            devices = pose.devices()
        except OSError:
            online=False
            devices = {}
        if data.get("refresh"): details._cache.clear()
        account=flow.account()
        valid=bool(account and verified and verified[0]==account and time.monotonic()-verified[1]<600)
        return dict(account=account,verified=valid,service=online,devices=devices, models=details.models(devices), apps=[dict(name=r["app"],key=r["hash"],uid=r["udid"],id=r["udid"][-6:],
             status=r["status"],date=time.strftime("%d/%m %H:%M",time.localtime(r["next"]))) for r in rows])
    if cmd == "select":
        picker=pose.ROOT/"window"/"PoseDesktop.exe"
        if picker.is_file():
            path=subprocess.check_output([picker,"--pick"],creationflags=subprocess.CREATE_NO_WINDOW).decode("utf-8")
            return register(pose.Path(path)) if path else {}
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            path = filedialog.askopenfilename(parent=root,filetypes=[("App iOS","*.ipa")])
        finally:
            root.destroy()
        if not path:
            return {}
        return register(pose.Path(path))
    if cmd not in ("login","logout","installa","firmata","stop","rinnova","verify","renewOne","stopOne"):
        raise ValueError("Azione sconosciuta")
    args = [cmd]
    if cmd in ("installa","firmata"):
        if not data.get("uid") or not selected or not selected[0].is_file():
            raise ValueError("Seleziona di nuovo il file.")
        uid = pose.target(pose.devices(), data["uid"])
        data["expected"]=selected[1]
        args.extend([str(selected[0]),"--udid",uid])
        if cmd=="installa" and data.get("auto"):
            args.append("--auto")
    pose.HOME.mkdir(parents=True,exist_ok=True)
    with (pose.HOME/"operation.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise ValueError("Operazione già in corso. Riprova tra poco.")
        if cmd=="verify":
            verified=None
            ui.stage("Verifica in corso…")
            ui.run([pose.ENGINE,"account","list-certificates"])
            verified=(flow.account(),time.monotonic())
            return dict(ok=True)
        if cmd in ("renewOne","stopOne"):
            rows=json.loads(pose.STATE.read_text()) if pose.STATE.exists() else []
            uid=data["uid"]
            key=data["key"]
            match=next((r for r in rows if r["udid"]==uid and r["hash"]==key),None)
            if cmd=="stopOne":
                if match:
                    rows.remove(match)
                    pose.save(rows)
                    if not rows: pose.schedule(False)
                return dict(ok=True)
            if not uid or not flow.account(): raise ValueError("Accesso Apple richiesto.")
            if match:
                if match.get("owner") and match["owner"]!=pose.account_key(flow.account()):
                    raise ValueError("Account cambiato. Aggiorna la schermata.")
                path=match["path"]
            else:
                if key not in catalog.managed(pose.HOME,uid).values():
                    raise ValueError("Seleziona di nuovo il file.")
                path,_=catalog.find(pose.HOME,key)
            data["expected"]=key
            args=["installa",path,"--udid",uid]+(["--auto"] if match else [])
        row=None
        if cmd in ("installa","firmata","renewOne"):
            row=dict(udid=uid,hash=data["expected"],app="")
            data["event"]=row
        try:
            failed=pose.main(args,ui,data)
            if cmd=="rinnova":
                return dict(report=data["report"])
            if failed:
                raise ValueError("Controlla lo stato dei rinnovi.")
        except Exception as exc:
            if row and row["app"]: catalog.event(pose.HOME,row,"renew" if cmd=="renewOne" else cmd,str(exc) if isinstance(exc,ValueError) else "Errore")
            if cmd in ("login","renewOne","installa"): verified=None
            raise
        if row: catalog.event(pose.HOME,row,"renew" if cmd=="renewOne" else cmd,"ok")
        if cmd in ("login","installa","renewOne"): verified=(flow.account(),time.monotonic())
        if cmd=="logout": verified=None
    return dict(ok=True)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,b,kind):
        self.send_response(200)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(b)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.headers.get("Host") != host:
            return self.send_error(403)
        if self.path not in ("/","/app.js","/extras.js","/languages.js","/style.css","/extras.css","/wave.svg","/pose.svg","/pose.ico"):
            return self.send_error(404)
        name = self.path[1:] or "index.html"
        b = (pose.ROOT/name).read_bytes().replace(b"__TOKEN__",TOKEN.encode())
        if name == "index.html" and LANGUAGE.exists():
            language = LANGUAGE.read_text(encoding="ascii").strip()
            if language in LANGUAGES:
                b = b.replace(b'lang="it"',f'lang="{language}"'.encode())
        if name=="index.html":
            theme=pose.HOME/"theme.txt"
            value=theme.read_text().strip() if theme.exists() else "dark"
            if value in ("auto","dark","light"):
                b=b.replace(b'data-theme="dark"',f'data-theme="{value}"'.encode())
            b=b.replace(b"__VERSION__",updates.VERSION.encode())
        self.send(b,{"html":"text/html; charset=utf-8","css":"text/css","js":"text/javascript","svg":"image/svg+xml","ico":"image/x-icon"}[name.split(".")[-1]])
    def do_POST(self):
        global last
        if self.headers.get("Origin")!="http://"+host or self.headers.get("X-Pose")!=TOKEN or self.headers.get("Host")!=host:
            return self.send_error(403)
        last = time.monotonic()
        try:
            cmd = self.path[1:]
            if cmd=="upload":
                with busy:
                    ui.reset("Selezione e analisi del file")
                    result=upload(self.rfile,int(self.headers["Content-Length"]))
                return self.send(json.dumps(result).encode(),"application/json")
            data = json.loads(self.rfile.read(min(300000 if cmd=="photo" else 4096,int(self.headers["Content-Length"]))))
            if cmd=="updates":
                result=action(cmd,data)
            elif cmd == "progress":
                with ui.lock:
                    result = ui.state.copy()
            elif cmd == "reply":
                ui.reply(data["answer"])
                result = dict(ok=True)
            else:
                with busy:
                    ui.reset({"login":"Accesso ad Apple","installa":"Controllo del pacchetto",
                              "rinnova":"Verifica dei rinnovi","select":"Selezione e analisi del file"}.get(cmd,"Operazione in corso…"))
                    result = action(cmd,data)
        except Exception as e:
            result = dict(error=str(e))
        last = time.monotonic()
        self.send(json.dumps(result).encode(),"application/json")

if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        host = "127.0.0.1:"+str(server.server_port)
        print("Pose's Ipa Loader   http://"+host,flush=True)
        native=None
        if "--test" not in sys.argv:
            window = pose.ROOT/"window"/"PoseDesktop.exe"
            chrome = pose.Path(pose.os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"
            if window.is_file():
                native=subprocess.Popen([window,str(server.server_port)],creationflags=subprocess.CREATE_NO_WINDOW)
            elif chrome.is_file():
                subprocess.Popen([chrome,"--app=http://"+host],creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                webbrowser.open("http://"+host)
        server.timeout = 3
        while busy.locked() or (native.poll() is None if native else time.monotonic()-last < 600):
            server.handle_request()
