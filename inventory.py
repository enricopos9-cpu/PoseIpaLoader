import asyncio, datetime, re
from contextlib import suppress
import catalog

def summarize(apps,profiles,managed):
    expires={}
    free=set()
    for profile in profiles or []:
        ent=profile.get("Entitlements",{})
        app=ent.get("application-identifier","").partition(".")[2]
        if app not in apps: continue
        if profile.get("LocalProvision"): free.add(app)
        when=profile.get("ExpirationDate")
        if isinstance(when,datetime.datetime):
            expires.setdefault(app,set()).add(when.isoformat().split("+")[0]+"Z")
    items=[]
    for bid,app in apps.items():
        key=managed.get(bid) or managed.get(re.sub(r"\.[A-Z0-9]{10}$","",bid))
        dates=expires.get(bid,set())
        items.append(dict(app=bid,name=app.get("CFBundleDisplayName") or app.get("CFBundleName") or bid,
                          version=str(app.get("CFBundleShortVersionString") or app.get("CFBundleVersion") or ""),
                          expires=next(iter(dates)) if len(dates)==1 else None,
                          profileDates=sorted(dates),key=key))
    return dict(items=sorted(items,key=lambda r:(not r["key"],not r["expires"],r["name"].casefold())),
                slots=max(0,3-len(free)) if profiles is not None and free else None)

async def query(uid,cmd,data,managed):
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.installation_proxy import InstallationProxyService
    from pymobiledevice3.services.misagent import MisagentService
    from pymobiledevice3.services.springboard import SpringBoardServicesService
    async with await create_using_usbmux(serial=uid,autopair=cmd=="wifi",pair_timeout=15) as client:
        if cmd=="wifi":
            await client.set_enable_wifi_connections(True)
            if not await client.get_enable_wifi_connections():
                raise ValueError("Wi-Fi non attivo")
            return dict(ok=True)
        if cmd=="icons":
            icons={}
            async with SpringBoardServicesService(client) as springboard:
                for bid in data["ids"][:12]:
                    with suppress(Exception):
                        raw=await springboard.get_icon_pngdata(bid)
                        if raw: icons[bid]=catalog.thumbnail(raw)
            return icons
        async with InstallationProxyService(client) as service:
            apps=await service.get_apps(application_type="User")
        profiles=None
        with suppress(Exception):
            async with MisagentService(client) as service:
                profiles=[p.plist for p in await service.copy_all()]
        return summarize(apps,profiles,managed)

def fetch(uid,cmd,data,managed):
    try:
        return asyncio.run(asyncio.wait_for(query(uid,cmd,data,managed),30))
    except Exception as exc:
        raise ValueError("Sblocca e autorizza il dispositivo per continuare.") from exc
