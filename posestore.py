"""Fetch an existing PoseStore artifact only. Never dispatch a workflow."""
import json
import os
import subprocess
import tempfile
from pathlib import Path
import pose

REPO = "enricopos9-cpu/PoseStore"
BUNDLE = "io.github.enricopos9.posestore"
UNAVAILABLE = "PoseStore non disponibile. Serve una build iOS completata."
NO_ACCESS = "Verifica GitHub CLI e l’accesso al progetto PoseStore."
INVALID = "Pacchetto PoseStore non valido o modificato."

def github(*args):
    exe = Path(os.environ["ProgramFiles"]) / "GitHub CLI" / "gh.exe"
    try:
        return subprocess.run([str(exe), "run", *args, "--repo", REPO],
            capture_output=True, check=True, timeout=100, creationflags=subprocess.CREATE_NO_WINDOW,
            env={**os.environ, "GH_PROMPT_DISABLED":"1", "GH_NO_UPDATE_NOTIFIER":"1"}).stdout
    except (OSError, subprocess.SubprocessError):
        raise ValueError(NO_ACCESS) from None

def check(file, expected):
    if (not file.is_file() or file.stat().st_size > 512*1024**2 or
        pose.digest(file) != expected or pose.inspect_ipa(file) != BUNDLE):
        raise ValueError(INVALID)
    return file, expected

def acquire(ui):
    root = pose.HOME / "PoseStore"
    root.mkdir(parents=True, exist_ok=True)
    pointer = root / "current.txt"
    if pointer.exists():
        ui.stage("Controllo del pacchetto")
        key = pointer.read_text(encoding="ascii").strip()
        if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError(INVALID)
        return check(root / (key+".ipa"), key)
    ui.stage("Ricerca di PoseStore")
    runs = json.loads(github("list","--workflow","ios.yml","--branch","main",
        "--event","workflow_dispatch","--status","success","--limit","1","--json","databaseId"))
    if not runs:
        raise ValueError(UNAVAILABLE)
    with tempfile.TemporaryDirectory(dir=root) as folder:
        ui.stage("Download di PoseStore")
        try:
            github("download",str(int(runs[0]["databaseId"])),"--name","PoseStore-unsigned","--dir",folder)
        except ValueError:
            raise ValueError(UNAVAILABLE) from None
        ui.stage("Controllo del pacchetto")
        checksum = Path(folder)/"PoseStore.ipa.sha256"
        if not checksum.is_file():
            raise ValueError(INVALID)
        parts = checksum.read_text(encoding="ascii").split()
        if len(parts)!=2 or parts[1]!="PoseStore.ipa":
            raise ValueError(INVALID)
        file,key = check(Path(folder)/"PoseStore.ipa",parts[0])
        target = root/(key+".ipa")
        os.replace(file,target)
        temp = Path(folder)/"current.txt"
        temp.write_text(key,encoding="ascii")
        os.replace(temp,pointer)
        return target,key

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
