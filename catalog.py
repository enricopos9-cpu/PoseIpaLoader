"""Local IPA references and installation events, scoped to this Windows user."""
import base64, io, json, plistlib, re, sqlite3, time, zipfile
from contextlib import contextmanager
from PIL import Image, ImageOps

@contextmanager
def database(home):
    home.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(home/"catalog.sqlite")
    db.row_factory=sqlite3.Row
    try:
        with db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS packages(hash TEXT PRIMARY KEY, path TEXT, meta TEXT, stamp REAL);
            CREATE TABLE IF NOT EXISTS events(stamp REAL, uid TEXT, app TEXT, hash TEXT, action TEXT, result TEXT);
            """)
            yield db
    finally:
        db.close()

def thumbnail(raw):
    try:
        with Image.open(io.BytesIO(raw),formats=["PNG","JPEG"]) as pic:
            if max(pic.size)>2048:
                return ""
            result=io.BytesIO()
            ImageOps.fit(pic.convert("RGBA"),(88,88)).save(result,"PNG")
            return "data:image/png;base64,"+base64.b64encode(result.getvalue()).decode()
    except Exception:
        return ""

def metadata(path,bid):
    with zipfile.ZipFile(path) as z:
        plist=next(n for n in z.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist",n))
        info=plistlib.loads(z.read(plist))
        prefix=plist[:-10]
        icons=(info.get("CFBundleIcons") or {}).get("CFBundlePrimaryIcon",{})
        names=icons.get("CFBundleIconFiles") or info.get("CFBundleIconFiles") or ["AppIcon","Icon"]
        choices=[n for n in z.namelist() if n.startswith(prefix) and "/" not in n[len(prefix):]
                 and n.lower().endswith(".png") and z.getinfo(n).file_size<4194304
                 and any(n[len(prefix):].startswith(str(name).removesuffix(".png")) for name in names)]
        icon=""
        for n in sorted(choices,key=lambda n:z.getinfo(n).file_size,reverse=True)[:5]:
            icon=thumbnail(z.read(n))
            if icon: break
        return dict(app=bid,name=str(info.get("CFBundleDisplayName") or info.get("CFBundleName") or bid),
                    version=str(info.get("CFBundleShortVersionString") or info.get("CFBundleVersion") or ""),
                    minimum=str(info.get("MinimumOSVersion") or ""),size=path.stat().st_size,icon=icon,file=path.name)

def register(home,path,bid,digest):
    meta=metadata(path,bid)
    with database(home) as db:
        db.execute("INSERT OR REPLACE INTO packages VALUES(?,?,?,?)",(digest,str(path),json.dumps(meta),time.time()))
    return dict(meta,key=digest)

def find(home,key):
    with database(home) as db:
        row=db.execute("SELECT path,meta FROM packages WHERE hash=?",(key,)).fetchone()
        if not row:
            raise ValueError("Seleziona di nuovo il file.")
        return row["path"],json.loads(row["meta"])

def event(home,row,action,result):
    with database(home) as db:
        db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",(time.time(),row["udid"],row["app"],row["hash"],action,result))
        db.execute("DELETE FROM events WHERE rowid NOT IN (SELECT rowid FROM events ORDER BY stamp DESC LIMIT 500)")

def recent(home):
    with database(home) as db:
        packages=[dict(json.loads(r["meta"]),key=r["hash"]) for r in db.execute("SELECT * FROM packages ORDER BY stamp DESC")]
        history=[dict(r) for r in db.execute("SELECT stamp,substr(uid,-6) device,app,action,result FROM events ORDER BY stamp DESC LIMIT 100")]
        return dict(packages=packages,history=history)

def managed(home,uid):
    with database(home) as db:
        rows=db.execute("""SELECT app,hash FROM events WHERE uid=? AND result='ok'
            AND action IN ('installa','renew') ORDER BY stamp""",(uid,))
        return {r['app']:r['hash'] for r in rows}
