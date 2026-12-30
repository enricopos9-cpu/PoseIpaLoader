import json, plistlib, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import desktop, pose, posestore, flow

class Companion(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.bundle = posestore.BUNDLE
        for obj,attr,value in [(pose,"HOME",self.root),(pose,"ROOT",self.root),(pose,"devices",lambda:{"phone":"USB"}),
                               (flow,"account",lambda:"example@example.org"),(desktop,"ui",flow.Flow()),
                               (desktop,"selected",("before","123")),(desktop,"verified",None)]:
            p=patch.object(obj,attr,value)
            p.start()
            self.addCleanup(p.stop)

    def package(self):
        ipa = self.root/"PoseStore.ipa"
        with zipfile.ZipFile(ipa,"w") as archive:
            archive.writestr("Payload/PoseStore.app/Info.plist",plistlib.dumps(
                dict(CFBundleIdentifier=self.bundle,CFBundleExecutable="PoseStore")))
            archive.writestr("Payload/PoseStore.app/PoseStore","fixture")
        return pose.digest(ipa)

    def test_signed_flow_and_reuse(self):
        with patch.object(posestore,"SHA256",self.package()), patch.object(posestore,"download",side_effect=AssertionError):
            with patch.object(pose,"main",return_value=0) as main:
                desktop.action("posestore",dict(uid="phone",auto=True))
                args,_,data=main.call_args.args
                self.assertEqual(args[0],"installa")
                self.assertEqual(args[2:],["--udid","phone","--auto"])
                self.assertEqual(data["expected"],pose.digest(Path(args[1])))
                self.assertEqual(desktop.selected,("before","123"))
            cached,_=posestore.acquire(desktop.ui)
            cached.write_bytes(b"modified")
            restored,_=posestore.acquire(desktop.ui)
            self.assertEqual(pose.digest(restored),posestore.SHA256)

    def test_first_public_download_and_cache(self):
        digest=self.package()
        raw=(self.root/"PoseStore.ipa").read_bytes()
        (self.root/"PoseStore.ipa").unlink()
        with patch.object(posestore,"SHA256",""), patch.object(posestore,"published_digest",return_value=digest) as lookup, patch.object(posestore,"download",lambda file,ui:file.write_bytes(raw)):
            self.assertEqual(posestore.acquire(desktop.ui)[1],digest)
            self.assertEqual(posestore.acquire(desktop.ui)[1],digest)
            lookup.assert_called_once()

    def test_wrong_package(self):
        self.bundle="example.wrong"
        with patch.object(posestore,"SHA256",self.package()), patch.object(pose,"main") as main:
            with self.assertRaises(ValueError): desktop.action("posestore",dict(uid="phone"))
            main.assert_not_called()

    def test_download_fallback(self):
        digest=self.package()
        raw=(self.root/"PoseStore.ipa").read_bytes()
        (self.root/"PoseStore.ipa").unlink()
        def fetch(file,ui): file.write_bytes(raw)
        with patch.object(posestore,"download",fetch), patch.object(posestore,"SHA256",digest):
            self.assertEqual(posestore.acquire(desktop.ui)[1],digest)
        with patch.object(posestore,"download",fetch), patch.object(posestore,"SHA256","0"*64):
            with self.assertRaises(ValueError): posestore.acquire(desktop.ui)

    def test_usb_documents(self):
        import asyncio, io
        from unittest.mock import AsyncMock
        self.package()
        original=self.root/"PoseStore.ipa"
        key=pose.digest(original)
        name="Pose-"+self.bundle+"-"+key+".ipa"
        shared=AsyncMock()
        shared.listdir.return_value=[name,"personal.txt","../"+name,"random.ipa"]
        shared.stat.return_value={"st_size":original.stat().st_size,"st_ifmt":"S_IFREG"}
        shared.fread.side_effect=lambda handle,count:stream.read(count)
        def run(n):
            return asyncio.run(posestore.from_documents(shared,n,desktop.ui))
        self.assertEqual(run(None),[name])
        with self.assertRaises(ValueError): run("../"+name)
        stream=io.BytesIO(original.read_bytes())
        path,bid,digest=run(name)
        self.assertEqual((pose.digest(path),bid,digest),(key,self.bundle,key))
        for bad in [b"cut",b"x"*original.stat().st_size]:
            stream=io.BytesIO(bad)
            with self.assertRaises(ValueError): run(name)
            self.assertEqual(pose.digest(path),key)
        shared.stat.return_value["st_ifmt"]="S_IFLNK"
        with self.assertRaises(ValueError): run(name)

    def test_wifi_refused(self):
        with patch.object(pose,"devices",return_value={"phone":"Network"}), patch.object(posestore,"receive") as read:
            with self.assertRaises(ValueError): desktop.action("poseFiles",{"uid":"phone"})
            read.assert_not_called()

    def test_request_validation_and_scope(self):
        import asyncio, catalog, time
        from unittest.mock import AsyncMock
        shared=AsyncMock()
        shared.listdir.return_value=["Pose-Renewals.json"]
        shared.stat.return_value={"st_size":20,"st_ifmt":"S_IFREG"}
        def read(rows):
            shared.fread.return_value=json.dumps(rows).encode()
            shared.stat.return_value["st_size"]=len(shared.fread.return_value)
            return asyncio.run(posestore.read_requests(shared))
        now=int(time.time())
        row={"id":self.bundle,"created":now-20}
        for invalid in [[row,row], [{"id":"../foo","created":now}], [{"id":"org.app","created":"now"}]]:
            with self.assertRaises(ValueError): read(invalid)
        requests=read([row])
        with patch.object(pose,"main") as main:
            catalog.event(self.root,dict(app=self.bundle,udid="other",hash="wrong"),"installa","ok")
            self.assertIsNone(posestore.match_requests("phone",requests)[0]["key"])
            catalog.event(self.root,dict(app=self.bundle,udid="phone",hash="local"),"installa","ok")
            self.assertTrue(posestore.match_requests("phone",requests)[0]["done"])
            fresh=posestore.match_requests("phone",[(self.bundle,now+60)])[0]
            self.assertEqual(fresh["key"],"local")
            self.assertFalse(fresh["done"])
            main.assert_not_called()

    def test_mixed_renewal_report(self):
        path=self.root/"file.ipa"
        path.write_bytes(b"fixture")
        rows=[dict(app="id",udid=uid,hash=pose.digest(path),path=str(path),next=0)
              for uid in ["one","two","three"]]
        rows[1]["hash"]="changed"
        report={}
        with patch.object(pose,"save"),patch.object(pose,"engine") as engine:
            pose.renew(rows,{"one","two"},report=report)
            engine.assert_called_once()
        self.assertEqual(report,dict(renewed=1,waiting=1,errors=1))
        with patch.object(pose,"STATE",self.root/"absent.json"):
            empty=desktop.action("rinnova",{})["report"]
            self.assertEqual(empty,dict(renewed=0,waiting=0,errors=0))
