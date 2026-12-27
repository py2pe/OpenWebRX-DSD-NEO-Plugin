"""YSF mode tests: simulated PCM, explicit API call fields and rollback."""
import os
import pickle
import struct
import unittest
from test_plugin import neo, meta, Writer, Reader, fmt
import test_plugin

class YsfTests(unittest.TestCase):
    def test_mono_and_call_only(self):
        item=neo.YsfNeoModule()
        self.assertIn("-fy",item._command())
        self.assertEqual(item.getOutputFormat(),fmt.Format.SHORT)
        tele=item._telemetry()
        try:
            self.assertEqual(tele.profile,"YSF")
            self.assertIsNone(tele.publish_position)
        finally:
            tele.stop()
        item.reader,item.writer=Reader(),Writer()
        try:
            item.start()
            raw=struct.pack("<hhh",100,-200,300)
            item.reader.q.put(raw)
            self.assertEqual(item.writer.collect(len(raw)),raw)
        finally:
            item.stop()

    def test_text_fields_and_isolation(self):
        call=dict(slot=0,state=2,protocol_label="YSF",src_text="PY2TEST",tg_text="ALL",service_label="Voice",kind=2,elapsed_ms=1000,enc=False,tg_id=123)
        def norm(s):return meta.normalize_call({"type":"call","slots":[s]},"YSF")[0]
        result=norm(call)
        self.assertEqual(result["source_text"],"PY2TEST")
        self.assertEqual(result["target_text"],"ALL")
        self.assertEqual(result["service"],"Voice")
        self.assertNotIn("target",result)
        self.assertNotIn("encrypted",result)
        self.assertIsNone(norm(dict(call,src_text="bad\ntext"))["source_text"])
        self.assertIsNone(norm(dict(call,tg_text="x"*129))["target_text"])
        self.assertFalse(norm(dict(call,protocol_label="NXDN"))["active"])
        self.assertFalse(norm(dict(call,slot=1))["active"])
        self.assertFalse(meta.normalize_call({"type":"call","slots":[call]},"NXDN48")[0]["active"])
        item=neo.YsfNeoModule();item.setMetaWriter(Writer());item.setDialFrequency(145000000);item._hold=0
        item._publish("connected",[result])
        payload=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(payload["protocol"],"DSD-NEO-YSF")
        self.assertEqual(payload["slots"][0]["source_text"],"PY2TEST")
        self.assertNotIn("gps",payload)

class YsfInstallTests(unittest.TestCase):
    setUp=test_plugin.InstallerTests.setUp
    tearDown=test_plugin.InstallerTests.tearDown
    snapshot=test_plugin.InstallerTests.snapshot
    cmd=test_plugin.InstallerTests.cmd
    def test_ysf_install_and_rollback(self):
        self.cmd("install","--apply")
        modes=(self.root/"owrx/modes.py").read_text()
        self.assertIn('AnalogMode("ysf", "YSF"',modes)
        self.assertIn("ysf-neo",modes)
        self.assertIn("ysfneo-panel.js",(self.root/"htdocs/index.html").read_text())
        self.assertIn("NXDN_GAIN_DB = 3",(self.root/"csdr/module/dsd_neo_config.py").read_text())
        self.cmd("uninstall","--apply")
        self.assertEqual(self.orig,self.snapshot())

    def test_bad_ysf_cli(self):
        old=os.environ.get("FAKE_NEO_YSF_DECODE")
        os.environ["FAKE_NEO_YSF_DECODE"]='"auto"'
        try:
            self.cmd("install","--apply",expect=2)
            self.assertEqual(self.orig,self.snapshot())
        finally:
            if old is None:os.environ.pop("FAKE_NEO_YSF_DECODE",None)
            else:os.environ["FAKE_NEO_YSF_DECODE"]=old
