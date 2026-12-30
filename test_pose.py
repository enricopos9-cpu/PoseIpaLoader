import tempfile, unittest, plistlib, zipfile
from pathlib import Path
from unittest.mock import patch
import pose

class Tests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.file = Path(d.name)/"test.ipa"
        with zipfile.ZipFile(self.file,"w") as z:
            z.writestr("Payload/Test.app/Info.plist",plistlib.dumps(
                dict(CFBundleIdentifier="test.app",CFBundleExecutable="Test")))
            z.writestr("Payload/Test.app/Test",b"fixture")
        self.row = dict(app="test.app", next=0, udid="A", path=str(self.file),hash=pose.digest(self.file))
        for name in ("engine","save","schedule"):
            p=patch.object(pose,name)
            self.addCleanup(p.stop)
            p.start()

    def test_archive(self):
        self.assertEqual(pose.inspect_ipa(self.file),"test.app")
        with zipfile.ZipFile(self.file,"a") as z:
            z.writestr("../bad","")
        self.assertRaises(ValueError,pose.inspect_ipa,self.file)

    def test_target(self):
        self.assertRaises(ValueError,pose.target,{},None)
        self.assertRaises(ValueError,pose.target,{"A","B"},None)
        self.assertEqual(pose.target({"A","B"},"B"),"B")

    def test_changed(self):
        self.file.write_bytes(b"changed")
        self.assertEqual(pose.renew([self.row],{"A"}),1)
        pose.engine.assert_not_called()

    def test_renew(self):
        pose.renew([self.row],{"B"})
        pose.engine.assert_not_called()
        pose.renew([self.row],{"A"})
        pose.renew([self.row],{"A"})
        pose.engine.assert_called_once_with("sideload","--udid","A",str(self.file),auto=True)

    def test_retry(self):
        pose.engine.side_effect=ValueError("sessione scaduta")
        self.assertEqual(pose.renew([self.row],{"A"}),1)
        self.assertAlmostEqual(self.row["next"]-pose.time.time(),3600,delta=2)

import sys, threading
import flow, desktop

class BridgeTests(unittest.TestCase):
    def test_interactive_hidden(self):
        bridge=flow.Flow()
        code="print('Enter the 2FA code sent to your devices:',flush=True); assert input()=='123456'; print('Installing: 45%')"
        seen=[]
        def wait_prompt():
            for _ in range(100):
                if bridge.state['prompt']=='code':
                    bridge.reply('123456')
                    return
                threading.Event().wait(.02)
            if bridge.process: bridge.process.kill()
        original=bridge.line
        def track(raw):
            original(raw)
            seen.append(bridge.state["percent"])
        bridge.line=track
        t=threading.Thread(target=wait_prompt)
        t.start()
        bridge.run([sys.executable,'-c',code])
        t.join()
        self.assertIn(45,seen)

    def test_team(self):
        b=flow.Flow()
        b.line('Please select a team:')
        b.line('1: Test')
        self.assertEqual(b.state['options'],['1: Test'])

    def test_saved_account(self):
        with patch.object(flow,'account',return_value='me@example.org'),patch.object(pose,'devices',return_value={}):
            self.assertEqual(desktop.action('status',{})['account'],'me@example.org')

    def test_account_reauth(self):
        with patch.object(desktop.ui,'run') as run,patch.object(desktop.ui,'account',return_value='me@example.org'),patch.object(pose,'STATE') as state:
            state.read_text.return_value='[{}]'
            pose.main(['login'],desktop.ui,{'email':'me@example.org'})
            run.assert_called_once()
            self.assertRaises(ValueError,pose.main,['login'],desktop.ui,{'email':'other@example.org'})

class PersonalizationTests(unittest.TestCase):
    def test_device_lookup(self):
        import details
        from pymobiledevice3.lockdown import LockdownClient
        class Device:
            product_type="iPhone18,3"
            display_name=LockdownClient.display_name
            all_values={"DeviceClass":"iPhone","ProductVersion":"26.1","DeviceName":"Test"}
            async def __aenter__(self): return self
            async def __aexit__(self,*args): pass
        with patch("pymobiledevice3.lockdown.create_using_usbmux",return_value=Device()) as read:
            self.assertEqual(details.models(["test"])["test"]["model"],"iPhone 17")
            read.assert_awaited_once_with(serial="test",autopair=False)
            self.assertEqual(details.models([]),{})

    def test_photo_isolated(self):
        import details,io,base64
        from PIL import Image
        with tempfile.TemporaryDirectory() as d,patch.object(pose,"HOME",Path(d)):
            stream=io.BytesIO()
            Image.new("RGB",(32,32),"blue").save(stream,"JPEG")
            photo=details.photo("test@example.org",base64.b64encode(stream.getvalue()))
            self.assertTrue(photo.startswith("data:image/jpeg;base64,"))
            self.assertEqual(details.photo("TEST@example.org"),photo)
            self.assertFalse(details.photo("other@example.org"))
            self.assertFalse(details.photo("test@example.org",""))
