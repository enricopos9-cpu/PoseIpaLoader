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
