"""Use the published PoseStore build, without GitHub login or workflow access."""
import json
import os
import shutil
import tempfile
import urllib.request
import urllib.error
from pathlib import Path
import pose

BUNDLE = "io.github.enricopos9.posestore"
VERSION = "0.8.2"
SHA256 = ""
URL = f"https://github.com/enricopos9-cpu/PoseStore/releases/download/v{VERSION}/PoseStore.ipa"
INVALID = "Pacchetto PoseStore non valido o modificato."
UNAVAILABLE = "PoseStore non disponibile. Controlla la rete o reinstalla il Loader."

def download(target,ui):
    try:
        with urllib.request.urlopen(URL,timeout=45) as response, target.open("wb") as stream:
            if not response.geturl().startswith("https://"):
                raise ValueError(INVALID)
            total = int(response.headers.get("Content-Length") or 0)
            count = 0
            while chunk := response.read(256*1024):
                count += len(chunk)
                if count > 512*1024**2:
                    raise ValueError(INVALID)
                stream.write(chunk)
                ui.stage("Download di PoseStore",min(100,count*100//total) if total else None)
    except OSError as exc:
        raise ValueError(UNAVAILABLE) from exc

def published_digest():
    import re
    try:
        with urllib.request.urlopen(URL+".sha256",timeout=15) as response:
            if not response.geturl().startswith("https://"):
                raise ValueError(INVALID)
            parts=response.read(256).decode("ascii").split()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ValueError("IPA non ancora pubblicata. Riprova dopo la build iOS.") from None
        raise ValueError(UNAVAILABLE) from exc
    except OSError as exc:
        raise ValueError(UNAVAILABLE) from exc
    if len(parts)!=2 or parts[1]!="PoseStore.ipa" or not re.fullmatch("[a-f0-9]{64}",parts[0]):
        raise ValueError(INVALID)
    return parts[0]

def acquire(ui):
    root = pose.HOME / "PoseStore"
    root.mkdir(parents=True, exist_ok=True)
    bundled = pose.ROOT / "PoseStore.ipa"
    pointer = root / ("v"+VERSION+".sha256")
    ui.stage("Ricerca di PoseStore")
    expected = SHA256
    if not expected and pointer.is_file():
        value = pointer.read_text(encoding="ascii").strip()
        if len(value)==64 and all(c in "0123456789abcdef" for c in value):
            expected=value
    if not expected:
        expected=published_digest()
    target = root / (expected+".ipa")
    ui.stage("Controllo del pacchetto")
    if target.is_file() and pose.digest(target)==expected and pose.inspect_ipa(target)==BUNDLE:
        return target,expected
    with tempfile.TemporaryDirectory(dir=root) as folder:
        item = Path(folder)/"PoseStore.ipa"
        if bundled.is_file() and pose.digest(bundled)==expected:
            shutil.copyfile(bundled,item)
        else:
            ui.stage("Download di PoseStore")
            download(item,ui)
        if pose.digest(item)!=expected or pose.inspect_ipa(item)!=BUNDLE:
            raise ValueError(INVALID)
        os.replace(item,target)
        if not SHA256:
            (Path(folder)/"checksum").write_text(expected,encoding="ascii")
            os.replace(Path(folder)/"checksum",pointer)
        return target,expected

# Only files explicitly prepared by PoseStore in the shared Documents folder.
async def from_documents(documents, name, ui):
    import re
    pattern = re.compile(r"Pose-[A-Za-z0-9.-]{1,70}-([a-f0-9]{64})\.ipa")
    available = sorted(n for n in await documents.listdir("/Documents") if pattern.fullmatch(n))
    if name is None:
        return available
    if not isinstance(name,str) or name not in available:
        raise ValueError(INVALID)
    expected = pattern.fullmatch(name).group(1)
    source = "/Documents/" + name
    stat = await documents.stat(source)
    size = stat["st_size"]
    if stat["st_ifmt"] != "S_IFREG" or not 0 < size <= 4*1024**3:
        raise ValueError(INVALID)
    folder = pose.HOME / "Imports"
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = Path(temp)/"copy.ipa"
        handle = await documents.fopen(source,"r")
        try:
            with path.open("wb") as stream:
                done = 0
                while done < size:
                    chunk = await documents.fread(handle,min(size-done,1024**2))
                    if not chunk or len(chunk)>size-done:
                        raise ValueError(INVALID)
                    stream.write(chunk)
                    done += len(chunk)
                    ui.stage("Importa da PoseStore",done*100//size)
        finally:
            await documents.fclose(handle)
        ui.stage("Controllo del pacchetto")
        if pose.digest(path) != expected:
            raise ValueError(INVALID)
        bid = pose.inspect_ipa(path)
        if name != "Pose-"+bid[:70]+"-"+expected+".ipa":
            raise ValueError(INVALID)
        target = folder / (expected+".ipa")
        os.replace(path,target)
        return target, bid, expected

async def read_requests(shared):
    import re
    filename = "/Documents/Pose-Renewals.json"
    if "Pose-Renewals.json" not in await shared.listdir("/Documents"):
        return []
    info = await shared.stat(filename)
    if info["st_ifmt"] != "S_IFREG" or not 0 < info["st_size"] <= 65536:
        raise ValueError(INVALID)
    handle = await shared.fopen(filename,"r")
    try:
        raw = await shared.fread(handle,info["st_size"])
    finally:
        await shared.fclose(handle)
    try:
        requests = json.loads(raw)
        if not isinstance(requests,list) or len(requests)>100:
            raise ValueError()
        ids = {}
        for row in requests:
            bid = row["id"]
            if not re.fullmatch(r"[a-zA-Z0-9.-]{1,255}",bid) or bid in ids or type(row["created"]) is not int:
                raise ValueError()
            ids[bid] = row["created"]
        return list(ids.items())
    except (ValueError,TypeError,KeyError,RecursionError) as error:
        raise ValueError(INVALID) from error

def match_requests(uid,requests):
    import catalog
    with catalog.database(pose.HOME) as db:
        history=db.execute("""SELECT app,hash,stamp FROM events WHERE uid=? AND result='ok'
            AND action IN ('installa','renew') ORDER BY stamp""",(uid,))
        known={r["app"]:r for r in history}
    return [dict(app=bid,key=known[bid]["hash"] if bid in known else None,
                 done=bid in known and known[bid]["stamp"]>=created)
            for bid,created in requests]

async def transfer(uid,name,ui,requests=False):
    import re
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.installation_proxy import InstallationProxyService
    from pymobiledevice3.services.house_arrest import HouseArrestService
    async with await create_using_usbmux(serial=uid,autopair=False) as client:
        async with InstallationProxyService(client) as service:
            apps = await service.get_apps(application_type="User")
        candidates = [bid for bid in apps if re.fullmatch(re.escape(BUNDLE)+r"(?:\.[A-Z0-9]{10})?",bid)]
        if len(candidates)!=1:
            raise ValueError("Verifica che PoseStore sia installato sul dispositivo selezionato.")
        async with await HouseArrestService.create(client,candidates[0],documents_only=True) as shared:
            if requests:
                return await read_requests(shared)
            return await from_documents(shared,name,ui)

def receive(uid,name,ui,requests=False):
    import asyncio
    try:
        return asyncio.run(asyncio.wait_for(transfer(uid,name,ui,requests),900 if name else 30))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Sblocca e autorizza il dispositivo per continuare.") from exc
