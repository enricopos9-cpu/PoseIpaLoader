import datetime,io,json,plistlib,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import desktop,catalog,inventory,updates,pose,flow

class Features(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        for obj,key,value in [(pose,"HOME",self.home),(pose,"STATE",self.home/"apps.json"),
                              (desktop,"selected",None),(desktop,"verified",None)]:
            p=patch.object(obj,key,value)
            p.start()
            self.addCleanup(p.stop)
        self.data=io.BytesIO()
        icon=io.BytesIO()
        Image.new("RGB",(80,80),"red").save(icon,"PNG")
        with zipfile.ZipFile(self.data,"w") as z:
            folder="Payload/Example.app/"
            z.writestr(folder+"Info.plist",plistlib.dumps(dict(CFBundleIdentifier="test.app",
                       CFBundleDisplayName="Example",CFBundleShortVersionString="1.2",CFBundleExecutable="Example")))
            z.writestr(folder+"Example","fixture")
            z.writestr(folder+"AppIcon60x60.png",icon.getvalue())
        self.data.seek(0)

    def upload(self):
        return desktop.upload(self.data,len(self.data.getvalue()))

    def test_import(self):
        meta=self.upload()
        self.assertEqual(meta["version"],"1.2")
        self.assertTrue(meta["icon"].startswith("data:image/png;base64,"))
        self.assertEqual(desktop.action("library",{})["packages"],[meta])
        self.assertEqual(desktop.action("reuse",{"key":meta["key"]})["name"],"Example")
        desktop.selected[0].write_bytes(b"modified")
        with self.assertRaises(ValueError):desktop.action("reuse",{"key":meta["key"]})

    def test_renew_device(self):
        meta=self.upload()
        args={"uid":"one","key":meta["key"]}
        with patch.object(pose,"devices",return_value={"one":"Network"}),patch.object(pose,"schedule"),patch.object(flow,"account",return_value="test"),patch.object(desktop.ui,"run") as call:
            desktop.action("installa",dict(uid="one",auto=True))
            self.assertTrue(pose.STATE.exists())
            desktop.action("renewOne",args)
            self.assertEqual(call.call_count,2)
            self.assertEqual(call.call_args.args[0][-2],"one")
            self.assertEqual(catalog.recent(self.home)["history"][0]["action"],"renew")
            with self.assertRaises(ValueError):
                desktop.action("renewOne",dict(uid="two",key=meta["key"]))
            desktop.action("stopOne",args)
            self.assertFalse(json.loads(pose.STATE.read_text()))

    def test_slots(self):
        apps={"example.ABCDE12345":{"CFBundleDisplayName":"Test"}}
        profile=dict(LocalProvision=True,Entitlements={"application-identifier":"TEAM.example.ABCDE12345"},
                     ExpirationDate=datetime.datetime(2027,1,1))
        result=inventory.summarize(apps,[profile,profile],{"example":"key"})
        self.assertEqual(result["slots"],2)
        self.assertEqual(result["items"][0]["expires"],"2027-01-01T00:00:00Z")
        self.assertEqual(result["items"][0]["key"],"key")
        self.assertIsNone(inventory.summarize(apps,None,{})["slots"])

    def test_update(self):
        self.assertFalse(updates.check(self.home)["configured"])
        for v in ("1.0.1","1.1.0","1.1.1","1.10"):
            (self.home/"update.json").write_text(json.dumps(dict(version=v,notes="sample")))
            self.assertEqual(bool(updates.check(self.home)["latest"]),v in ("1.1.1","1.10"))
        with self.assertRaises(ValueError):updates.version("1.2/invalid")

    def test_verify(self):
        with patch.object(desktop.ui,"run") as call,patch.object(flow,"account",return_value="test"),patch.object(pose,"devices",return_value={}):
            self.assertFalse(desktop.action("status",{})["verified"])
            desktop.action("verify",{})
            self.assertEqual(call.call_args.args[0][-1],"list-certificates")
            self.assertTrue(desktop.action("status",{})["verified"])
            call.side_effect=ValueError("expired")
            with self.assertRaises(ValueError):desktop.action("verify",{})
            self.assertFalse(desktop.action("status",{})["verified"])
