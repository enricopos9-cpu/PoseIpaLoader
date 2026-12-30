"""Pose's Ipa Loader — Windows."""
import argparse, getpass, hashlib, json, os, plistlib, re, socket, struct
import subprocess, sys, tempfile, time, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "isidecli.exe"
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PoseIpaLoader"
STATE = HOME / "apps.json"
DAY = 86400

def devices():
    msg = plistlib.dumps(dict(MessageType="ListDevices", ClientVersionString="Pose 0.1",
                               ProgName="PoseIpaLoader", kLibUSBMuxVersion=3))
    with socket.create_connection(("127.0.0.1", 27015), 5) as conn, conn.makefile("rb") as f:
        conn.sendall(struct.pack("<4I", len(msg)+16, 1, 8, 1) + msg)
        size, version, kind, tag = struct.unpack("<4I", f.read(16))
        if not (16 < size <= 8000000 and kind == 8):
            raise ValueError("Risposta inattesa dal servizio Apple.")
        result = plistlib.loads(f.read(size-16))
    if "DeviceList" not in result:
        raise ValueError("Servizio Apple non disponibile.")
    return {d["Properties"]["SerialNumber"]: d["Properties"]["ConnectionType"]
            for d in result["DeviceList"]}

def target(found, udid):
    if not found:
        raise ValueError("Nessun dispositivo. Collega via USB, sblocca e autorizza il PC.")
    if not udid and len(found) == 1:
        return next(iter(found))
    if udid not in found:
        raise ValueError("Specifica un dispositivo collegato con --udid.")
    return udid

def inspect_ipa(path):
    if path.suffix.lower() != ".ipa":
        raise ValueError("Seleziona un file .ipa.")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(set(names)) != len(names) or any(
            n.startswith("/") or ":" in n or chr(92) in n or ".." in n.split("/")
            for n in names):
            raise ValueError("Percorsi non validi o duplicati.")
        apps = [n for n in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
        if len(apps) != 1 or z.getinfo(apps[0]).file_size > 4194304:
            raise ValueError("Info.plist mancante, ambiguo o troppo grande.")
        info = plistlib.loads(z.read(apps[0]))
        bid = info.get("CFBundleIdentifier")
        exe = info.get("CFBundleExecutable")
        if not isinstance(bid, str) or not re.fullmatch("[A-Za-z0-9.-]+", bid):
            raise ValueError("Identificativo app non valido.")
        if not exe or apps[0][:-10] + exe not in names:
            raise ValueError("Eseguibile mancante.")
        if sum(i.file_size for i in z.infolist()) > 12*1024**3 or z.testzip():
            raise ValueError("Archivio danneggiato o oltre 12 GB non compressi.")
        return bid

def engine(*args, auto=False, login=False):
    if not ENGINE.exists():
        raise ValueError("Manca isidecli.exe nella cartella del programma.")
    env = {k:v for k,v in os.environ.items() if k not in ("APPLE_ID","APPLE_PASSWORD")}
    if login:
        print("Accesso con isidecli. Servizio Anisette:", "ani.iloader.app")
        env["APPLE_ID"] = input("Account Apple: ").strip()
        env["APPLE_PASSWORD"] = getpass.getpass("Password Apple (i caratteri restano nascosti): ")
        if not env["APPLE_ID"] or not env["APPLE_PASSWORD"]:
            raise ValueError("Inserisci account e password per continuare.")
        print("Accesso in corso. Se richiesto, digita qui il codice di verifica Apple.",flush=True)
    opts = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if auto else {}
    result = subprocess.run([ENGINE, "--log-level", "warn", *args], env=env, timeout=900, creationflags=subprocess.CREATE_NO_WINDOW if auto else 0, **opts)
    if result.returncode:
        raise ValueError("Operazione Apple fallita. Verifica sessione, certificati e autorizzazione.")

def save(rows):
    HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=HOME, mode="w", delete=False) as f:
        json.dump(rows, f, indent=2)
    os.replace(f.name, STATE)

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def renew(rows, found, *, record=False, report=None):
    import catalog, flow
    failed = False
    if report is None: report={}
    report.update(renewed=0,waiting=0,errors=0)
    for row in rows:
        if row["next"] > time.time():
            continue
        if row["udid"] not in found:
            report["waiting"]+=1
            row["status"] = "Dispositivo assente"
            save(rows)
            continue
        try:
            if row.get("owner") and row["owner"] != account_key(flow.account()):
                raise ValueError("Account cambiato. Aggiorna la schermata.")
            path = Path(row["path"])
            if digest(path) != row["hash"]:
                raise ValueError("File cambiato. Reinstalla manualmente.")
            engine("sideload", "--udid", row["udid"], str(path), auto=True)
            report["renewed"]+=1
            row.update(status="Rinnovata", next=time.time()+3*DAY)
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            report["errors"]+=1
            row.update(status=str(e), next=time.time()+3600)
            failed = True
        save(rows)
        if record:
            catalog.event(HOME,row,"renew","ok" if row["status"]=="Rinnovata" else row["status"])
        print(row["app"], row["status"])
    return int(failed)

def account_key(account):
    return hashlib.sha256(account.strip().casefold().encode()).hexdigest() if account else ""

def schedule(active):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
        name = "PoseIpaLoaderRefresh"
        if active:
            cmd = [str(Path(sys.executable).with_name("pythonw.exe")), str(ROOT/"worker.py")]
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
            subprocess.Popen(cmd, close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


def main(argv=None, ui=None, data=None):
    parser = argparse.ArgumentParser(prog="Pose's Ipa Loader")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("dispositivi","login","logout","stato","rinnova","stop"):
        sub.add_parser(name)
    for name in ("analizza","installa","firmata"):
        p = sub.add_parser(name)
        p.add_argument("ipa", type=Path)
        if name != "analizza":
            p.add_argument("--udid")
        if name == "installa":
            p.add_argument("--auto", action="store_true")
    a = parser.parse_args(argv)
    rows = json.loads(STATE.read_text()) if STATE.exists() else []
    if a.cmd == "dispositivi":
        print(devices() or "Nessun dispositivo collegato.")
    elif a.cmd in ("login","logout"):
        if rows and (not ui or a.cmd=="logout" or data.get("email","").strip().casefold()!=ui.account().casefold()):
            raise ValueError("Usa stop prima di cambiare sessione Apple.")
        if ui:
            ui.run([ENGINE,"auth",a.cmd], data if a.cmd=="login" else None)
        else:
            engine("auth", a.cmd, login=a.cmd=="login")
    elif a.cmd == "stop":
        save([])
        schedule(False)
        print("Rinnovi disattivati.")
    elif a.cmd == "stato":
        if not rows:
            print("Nessun rinnovo attivo.")
        for row in rows:
            print(row["app"], row["udid"][-6:], row["status"], time.ctime(row["next"]))
    elif a.cmd == "rinnova":
        report = {} if data is None else data.setdefault("report",{})
        return renew(rows, devices() if rows else {},record=True,report=report)
    else:
        path = a.ipa.resolve(strict=True)
        bid = inspect_ipa(path)
        if data and "event" in data:
            data["event"]["app"]=bid
        print("App:", bid, flush=True)
        if a.cmd == "analizza":
            return
        udid = target(devices(), a.udid)
        sha = digest(path)
        if ui and data.get("expected") != sha:
            raise ValueError("Seleziona di nuovo il file.")
        if ui and a.cmd == "firmata":
            ui.stage("Installazione del pacchetto firmato")
            ui.run([Path(sys.executable).with_name("python.exe"),"-m","pymobiledevice3","apps","install","--udid",udid,str(path)])
        elif ui:
            ui.stage("Preparazione della firma")
            ui.run([ENGINE,"--log-level","info","sideload","--udid",udid,str(path)])
        elif a.cmd == "firmata":
            subprocess.run([sys.executable,"-m","pymobiledevice3","apps","install",
                            "--udid",udid,str(path)], check=True, timeout=900)
        else:
            engine("sideload","--udid",udid,str(path))
        rows = [r for r in rows if (r["app"], r["udid"]) != (bid, udid)]
        if getattr(a,"auto",False):
            import flow
            rows.append(dict(app=bid, udid=udid, hash=sha, path=str(path),
                             owner=account_key(flow.account()),next=time.time()+3*DAY, status="Installata"))
        save(rows)
        print('Installazione completata.')
        if rows or getattr(a,'auto',False):
            schedule(True)
        else:
            schedule(False)

if __name__ == "__main__":
    try:
        import msvcrt
        HOME.mkdir(parents=True, exist_ok=True)
        with (HOME/"operation.lock").open("a+b") as lock:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError,
            zipfile.BadZipFile, plistlib.InvalidFileException, struct.error) as error:
        print(f"Errore: {error}",file=sys.stderr)
        if os.environ.get("POSE_INTERACTIVE"):
            input("Premi Invio per chiudere.")
        sys.exit(1)
