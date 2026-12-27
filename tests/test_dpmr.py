"""dPMR: PCM pipe fixture, API isolation, retune, install guard."""
import os, pickle, struct, unittest
from test_plugin import neo, meta, Writer, Reader, fmt
import test_plugin

class DpmrTests(unittest.TestCase):
    def test_pcm_and_call_only(self):
        item=neo.DpmrNeoModule()
        self.assertIn("-fm",item._command())
        self.assertEqual(item.getInputFormat(),fmt.Format.SHORT)
        self.assertEqual(item.getOutputFormat(),fmt.Format.SHORT)
        tele=item._telemetry()
        try:
            self.assertEqual(tele.profile,"dPMR")
            self.assertIsNone(tele.publish_position)
        finally: tele.stop()
        item.reader,item.writer=Reader(),Writer()
        try:
            item.start()
            raw=struct.pack("<hhh",100,-200,300)
            item.reader.q.put(raw)
            self.assertEqual(item.writer.collect(len(raw)),raw)
        finally: item.stop()

    def test_validated_api_fields(self):
        call=dict(slot=0,state=2,protocol_label="dPMR",src_text="0001234",tg_text="0004567",
                  src_id=1234,tg_id=4567,kind=1,enc=True,emergency=False,elapsed_ms=1500,
                  receive_kind=6,receive_known=False,receive_value=0)
        def norm(s): return meta.normalize_call({"type":"call","slots":[s]},"dPMR")[0]
        data=norm(call)
        self.assertEqual(data,dict(slot=1,active=True,source_text="0001234",target_text="0004567",
                         source=1234,target=4567,kind=1,encrypted=True,emergency=False,elapsed=1500))
        self.assertFalse(norm(dict(call,protocol_label="DMR"))["active"])
        self.assertFalse(norm(dict(call,slot=1))["active"])
        self.assertFalse(norm(dict(call,state=3))["active"])
        self.assertIsNone(norm(dict(call,src_id=2**24,src_text="bad\ntext"))["source"])
        self.assertIsNone(norm(dict(call,src_text="bad\ntext"))["source_text"])
        self.assertIsNone(norm(dict(call,enc=1))["encrypted"])
        self.assertNotIn("cc",norm(dict(call,receive_kind=1,receive_known=True,receive_value=7)))
        self.assertFalse(meta.normalize_call({"type":"call","slots":[call]},"DMR")[0]["active"])

    def test_retune_and_payload(self):
        item=neo.DpmrNeoModule()
        item.setMetaWriter(Writer());item.setDialFrequency(450000000);item._hold=0
        data=[dict(slot=1,active=True,source=123,target=456)]
        item._publish("connected",data)
        p=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(p["protocol"],"DSD-NEO-DPMR")
        self.assertEqual(p["profile"],"dPMR")
        self.assertEqual(p["slots"],data)
        self.assertNotIn("gps",p)
        item.setDialFrequency(450006250)
        p=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(p["status"],"retuned");self.assertEqual(p["slots"],[])
        item._hold=0;item._publish("connected",data)
        p=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(p["status"],"retuned");self.assertEqual(p["slots"],[])

class DpmrInstallTests(unittest.TestCase):
    setUp=test_plugin.InstallerTests.setUp
    tearDown=test_plugin.InstallerTests.tearDown
    snapshot=test_plugin.InstallerTests.snapshot
    cmd=test_plugin.InstallerTests.cmd
    def test_install_rollback(self):
        self.cmd("install","--apply")
        modes=(self.root/"owrx/modes.py").read_text()
        self.assertIn('AnalogMode("dpmr-neo", "dPMR NEO"',modes)
        self.assertIn('AnalogMode("nxdn", "NXDN"',modes)
        self.assertNotIn("m17-neo",modes)
        dsp=(self.root/"owrx/dsp.py").read_text()
        self.assertIn("return DsdNeoDpmr()",dsp)
        self.assertIn("dpmrneo-panel.js",(self.root/"htdocs/index.html").read_text())
        self.cmd("uninstall","--apply")
        self.assertEqual(self.orig,self.snapshot())

    def test_wrong_preset_rejected(self):
        old=os.environ.get("FAKE_NEO_DPMR_DECODE")
        os.environ["FAKE_NEO_DPMR_DECODE"]='"auto"'
        try:
            self.cmd("install","--apply",expect=2)
            self.assertEqual(self.orig,self.snapshot())
        finally:
            if old is None:os.environ.pop("FAKE_NEO_DPMR_DECODE",None)
            else:os.environ["FAKE_NEO_DPMR_DECODE"]=old
