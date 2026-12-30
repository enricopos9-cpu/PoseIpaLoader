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
        self.sha = None
        for obj,attr,value in [(pose,"HOME",self.root),(pose,"devices",lambda:{"phone":"USB"}),
                               (flow,"account",lambda:"example@example.org"),(desktop,"ui",flow.Flow()),
                               (desktop,"selected",("before","123")),(desktop,"verified",None)]:
            p=patch.object(obj,attr,value)
            p.start()
            self.addCleanup(p.stop)

    def download(self,*args):
        if args[0]=="list":
            return json.dumps([{"databaseId": 123}])
        self.assertEqual(args[0],"download")
        ipa = Path(args[-1])/"PoseStore.ipa"
        with zipfile.ZipFile(ipa,"w") as archive:
            archive.writestr("Payload/PoseStore.app/Info.plist",plistlib.dumps(
                dict(CFBundleIdentifier=self.bundle,CFBundleExecutable="PoseStore")))
            archive.writestr("Payload/PoseStore.app/PoseStore","fixture")
        ipa.with_suffix(".ipa.sha256").write_text((self.sha or pose.digest(ipa))+"  PoseStore.ipa")

    def test_signed_flow_and_reuse(self):
        with patch.object(posestore,"github",self.download), patch.object(pose,"main",return_value=0) as main:
            desktop.action("posestore",dict(uid="phone",auto=True))
            args,_,data=main.call_args.args
            self.assertEqual(args[0],"installa")
            self.assertEqual(args[2:],["--udid","phone","--auto"])
            self.assertEqual(data["expected"],pose.digest(Path(args[1])))
            self.assertEqual(desktop.selected,("before","123"))
        with patch.object(posestore,"github",side_effect=AssertionError):
            cached,_=posestore.acquire(desktop.ui)
            cached.write_bytes(b"modified")
            with self.assertRaises(ValueError): posestore.acquire(desktop.ui)

    def test_wrong_package(self):
        with patch.object(posestore,"github",self.download), patch.object(pose,"main") as main:
            self.bundle="example.wrong"
            with self.assertRaises(ValueError): desktop.action("posestore",dict(uid="phone"))
            self.bundle=posestore.BUNDLE
            self.sha="0"*64
            with self.assertRaises(ValueError): desktop.action("posestore",dict(uid="phone"))
            main.assert_not_called()

    def test_no_build(self):
        with patch.object(posestore,"github",return_value="[]"), patch.object(pose,"main") as main:
            with self.assertRaisesRegex(ValueError,"build iOS"): desktop.action("posestore",dict(uid="phone"))
            main.assert_not_called()

    def test_usb_documents(self):
        import asyncio, io
        from unittest.mock import AsyncMock
        self.download("download",str(self.root))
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
