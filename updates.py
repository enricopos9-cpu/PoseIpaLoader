"""Check release notices only. Never fetch or execute packages."""
import json,re,urllib.request,urllib.parse
VERSION="1.0"

def version(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{1,5}(?:\.\d{1,5}){1,3}",value):
        raise ValueError("Versione non valida")
    numbers=tuple(map(int,value.split(".")))
    return numbers+(0,)*(4-len(numbers))

def check(home):
    source=home/"update-source.txt"
    local=home/"update.json"
    if source.is_file():
        address=source.read_text(encoding="utf-8-sig").strip()
        if urllib.parse.urlsplit(address).scheme!="https":
            raise ValueError("HTTPS required")
        with urllib.request.urlopen(address,timeout=6) as response:
            if urllib.parse.urlsplit(response.url).scheme!="https":
                raise ValueError("HTTPS required")
            raw=response.read(65537)
    elif local.is_file():
        raw=local.read_bytes()
    else:
        return dict(current=VERSION,configured=False)
    if len(raw)>65536: raise ValueError("Invalid manifest")
    data=json.loads(raw.decode("utf-8-sig"))
    newer=version(data["version"])>version(VERSION)
    return dict(current=VERSION,configured=True,latest=data["version"] if newer else None,
                notes=str(data.get("notes",""))[:2000])
