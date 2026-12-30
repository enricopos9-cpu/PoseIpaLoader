import asyncio, base64, hashlib, io, time
from PIL import Image, ImageOps
import pose

def photo_path(account):
    key = hashlib.sha256(account.strip().casefold().encode()).hexdigest()
    return pose.HOME / "Photos" / (key+".jpg")

def photo(account, image=None):
    if not account:
        raise ValueError("Accesso Apple richiesto.")
    path = photo_path(account)
    if image == "":
        path.unlink(missing_ok=True)
    elif image is not None:
        with Image.open(io.BytesIO(base64.b64decode(image,validate=True)), formats=["JPEG"]) as pic:
            if max(pic.size)>512:
                raise ValueError("Immagine troppo grande.")
            path.parent.mkdir(parents=True,exist_ok=True)
            out = ImageOps.fit(pic.convert("RGB"),(256,256))
            out.info.clear()
            out.save(path,"JPEG",quality=92)
    return "data:image/jpeg;base64,"+base64.b64encode(path.read_bytes()).decode() if path.exists() else ""

async def read_device(uid):
    from pymobiledevice3.lockdown import create_using_usbmux
    async with await create_using_usbmux(serial=uid,autopair=False) as client:
        values = client.all_values
        result=dict(model=client.display_name or client.product_type,
                    family=values.get("DeviceClass"),version=values.get("ProductVersion"),
                    name=values.get("DeviceName"),product=client.product_type)
        if hasattr(client,"get_value"):
            for domain,key,label in (("mobile.battery","BatteryCurrentCapacity","battery"),
                                     ("disk_usage","TotalDataAvailable","space")):
                try:
                    value=await asyncio.wait_for(client.get_value("com.apple."+domain,key),.7)
                    if isinstance(value,(int,float)): result[label]=value
                except Exception:
                    pass
        return result

_cache={}
def models(devices):
    for uid in set(_cache)-set(devices):
        del _cache[uid]
    async def lookup(uid):
        try:
            result = await asyncio.wait_for(read_device(uid), timeout=3)
            _cache[uid] = (time.monotonic()+45,result)
        except Exception:
            # Locked or unpaired devices can still appear in the USB list.
            _cache.pop(uid,None)
    async def refresh():
        await asyncio.gather(*(lookup(u) for u in devices if u not in _cache or _cache[u][0]<time.monotonic()))
    if devices:
        asyncio.run(refresh())
    return {uid:info for uid,(_,info) in _cache.items()}
