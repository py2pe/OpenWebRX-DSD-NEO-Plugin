"""D-STAR mode tests: simulated PCM, explicit API call fields and rollback."""
import os
import pickle
import struct
import unittest
from test_plugin import neo, meta, Writer, Reader, fmt
import test_plugin

class DstarTests(unittest.TestCase):
    def test_mono_and_dprs_subscription(self):
        item=neo.DstarNeoModule()
        self.assertIn("-fd",item._command())
        self.assertEqual(item.getOutputFormat(),fmt.Format.SHORT)
        tele=item._telemetry()
        try:
            self.assertEqual(tele.profile,"DSTAR")
            self.assertIsNotNone(tele.publish_position)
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
        call=dict(slot=0,state=2,protocol_label="D-STAR",src_text="PY2TEST",tg_text="ALL",service_label="Voice",kind=2,elapsed_ms=1000,enc=False,tg_id=123)
        def norm(s):return meta.normalize_call({"type":"call","slots":[s]},"DSTAR")[0]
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
        item=neo.DstarNeoModule();item.setMetaWriter(Writer());item.setDialFrequency(145000000);item._hold=0
        item._publish("connected",[result])
        payload=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(payload["protocol"],"DSD-NEO-DSTAR")
        self.assertEqual(payload["slots"][0]["source_text"],"PY2TEST")
        self.assertEqual(payload["gps"],"discovery")

    def test_dprs_counts_only(self):
        import time
        from test_plugin import gps
        item=neo.DstarNeoModule()
        item.setMetaWriter(Writer())
        item.setDialFrequency(145000000);item._hold=0
        report=dict(type="position",kind=10,flags=0,slot=0,source_id=0,source_text="PY2TEST",
                    lat=12.3,lon=23.4,rx_time=int(time.time()),fix_time=None,rx_clock=0,freq_hz=0)
        p,reason=gps.classify_position(report,family="DSTAR")
        self.assertIsNone(reason)
        self.assertIsNotNone(p)
        item._publish_position(p)
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps_diag"]["counts"],{"valid_hidden":1})
        self.assertEqual(msg["protocol"],"DSD-NEO-DSTAR")
        for key in ("position","detected","lat","lon","source","source_text"):
            self.assertNotIn(key,msg)
        p,reason=gps.classify_position(dict(report,flags=2),family="DSTAR")
        self.assertIsNone(p)
        self.assertEqual(reason,"identity_unverified")
        item.setDialFrequency(146000000)
        item._hold=0
        # Existing retune gate remains closed; never mixes previous reports.
        item._publish_diagnostic(reason)
        self.assertTrue(item.metaWriter.q.empty())

class DstarInstallTests(unittest.TestCase):
    setUp=test_plugin.InstallerTests.setUp
    tearDown=test_plugin.InstallerTests.tearDown
    snapshot=test_plugin.InstallerTests.snapshot
    cmd=test_plugin.InstallerTests.cmd
    def test_dstar_install_and_rollback(self):
        self.cmd("install","--apply")
        modes=(self.root/"owrx/modes.py").read_text()
        self.assertIn('"dstar", "D-Star"',modes)
        self.assertIn("dstar-neo",modes)
        self.assertIn("dstarneo-panel.js",(self.root/"htdocs/index.html").read_text())
        self.assertIn("NXDN_GAIN_DB = 3",(self.root/"csdr/module/dsd_neo_config.py").read_text())
        self.cmd("uninstall","--apply")
        self.assertEqual(self.orig,self.snapshot())

    def test_bad_dstar_cli(self):
        old=os.environ.get("FAKE_NEO_DSTAR_DECODE")
        os.environ["FAKE_NEO_DSTAR_DECODE"]='"auto"'
        try:
            self.cmd("install","--apply",expect=2)
            self.assertEqual(self.orig,self.snapshot())
        finally:
            if old is None:os.environ.pop("FAKE_NEO_DSTAR_DECODE",None)
            else:os.environ["FAKE_NEO_DSTAR_DECODE"]=old
