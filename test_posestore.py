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
