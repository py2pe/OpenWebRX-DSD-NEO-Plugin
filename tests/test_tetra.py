"""TETRA adapter tests: synthetic IQ, calls, LIP diagnostics and reversible install."""
import os
import pickle
import struct
import time
import unittest
from test_plugin import neo, meta, gps, Writer, Reader, fmt
import test_plugin

class TetraTests(unittest.TestCase):
    def test_iq_mono_and_retune(self):
        item=neo.TetraNeoModule()
        item.reader,item.writer=Reader(),Writer()
        item.setMetaWriter(Writer())
        item.setDialFrequency(400000000)
        self.assertEqual(item.getInputFormat(),fmt.Format.COMPLEX_FLOAT)
        self.assertEqual(item.getOutputFormat(),fmt.Format.SHORT)
        try:
            item.start()
            proc=item.process
            self.assertIn("-fT",proc.args)
            self.assertTrue(proc.args[proc.args.index("-i")+1].endswith(":72000:cf32:400000000"))
            self.assertNotIn("-T",proc.args)
            item.reader.q.put(struct.pack("<ffff",0.1,-0.2,0.3,-0.4))
            self.assertEqual(struct.unpack("<hh",item.writer.collect(4)),(100,300))
            item.setDialFrequency(400025000)
            proc.wait(timeout=3)
            self.assertTrue(item._retuned.is_set())
            item._publish("connected",[{"slot":1,"active":True,"source":999}])
            last=None
            while not item.metaWriter.q.empty():
                last=pickle.loads(item.metaWriter.q.get_nowait())
            self.assertEqual(last["status"],"retuned")
            self.assertEqual(last["slots"],[])
        finally:
            item.stop()

    def test_missing_frequency_fails(self):
        item=neo.TetraNeoModule()
        with self.assertRaises(ValueError):
            item._command()

    def test_call_fields(self):
        slot=dict(slot=0,state=2,protocol_label="TETRA",src_id=123,tg_id=456,enc=False,
                  kind=2,elapsed_ms=2500,receive_value=999,receive_kind=3,receive_known=True)
        def norm(s): return meta.normalize_call({"type":"call","slots":[s]},"TETRA")[0]
        self.assertEqual(norm(slot),dict(slot=1,active=True,source=123,target=456,kind=2,encrypted=False,elapsed=2500))
        for changed in ({"protocol_label":"P25p1"},{"slot":1},{"state":0}):
            self.assertFalse(norm(dict(slot,**changed))["active"])

    def test_extended_system_four_slots_and_validation(self):
        msg={"type":"system","owrx_tetra":{"schema":2,"mode":1,"mcc":724,"mnc":640,"cc":0,
            "timeslots":[{"tn":1,"usage":5,"cid":10,"source":11,"target":12,"lat":42.0},
                         {"tn":2,"usage":2},{"tn":3,"usage":5,"marker":8},{"tn":4,"usage":1}]}}
        data=meta.normalize_tetra_system(msg)
        self.assertEqual([x["usage"] for x in data["timeslots"]],[5,2,5,1])
        self.assertEqual(data["cc"],0)
        self.assertEqual(data["timeslots"][0]["cid"],10)
        self.assertNotIn("lat",data["timeslots"][0])
        msg["owrx_tetra"]["timeslots"].append({"tn":1,"usage":5})
        self.assertEqual(meta.normalize_tetra_system(msg)["timeslots"][0]["usage"],0)
        msg["owrx_tetra"]["mode"]=4
        self.assertEqual([x["usage"] for x in meta.normalize_tetra_system(msg)["timeslots"]],[0]*4)
        self.assertIsNone(meta.normalize_tetra_system({"type":"system"}))
        self.assertEqual(meta.normalize_tetra_metrics({"type":"metrics","snr_db":12.1,"cfo_hz":float("nan")}),
                         {"snr_db":12.1,"cfo_hz":None})

    def test_lip_counts_only(self):
        item=neo.TetraNeoModule()
        item.setMetaWriter(Writer())
        item.setDialFrequency(400000000)
        item._hold=0
        report=dict(type="position",kind=12,flags=0,slot=3,source_id=123,lat=12.3,lon=45.6,
                    rx_time=int(time.time()),fix_time=None,rx_clock=0,freq_hz=400000000)
        p,reason=gps.classify_position(report,family="TETRA")
        self.assertIsNone(reason)
        item._publish_position(p)
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps_diag"]["counts"],{"valid_hidden":1})
        self.assertEqual(msg["protocol"],"DSD-NEO-TETRA")
        for key in ("position","detected","lat","lon","source"):
            self.assertNotIn(key,msg)

class TetraInstallTests(unittest.TestCase):
    setUp=test_plugin.InstallerTests.setUp
    tearDown=test_plugin.InstallerTests.tearDown
    snapshot=test_plugin.InstallerTests.snapshot
    cmd=test_plugin.InstallerTests.cmd
    def test_mode_and_rollback(self):
        self.cmd("install","--apply")
        modes=(self.root/"owrx/modes.py").read_text()
        self.assertIn('AnalogMode("tetra", "TETRA"',modes)
        self.assertIn('AnalogMode("tetra-neo", "TETRA NEO"',modes)
        index=(self.root/"htdocs/index.html").read_text()
        self.assertIn("tetraneo-panel.js",index)
        self.assertIn("dsdneo-compact.css?v=0.99.0",index)
        css=(self.root/"htdocs/dsdneo-compact.css").read_text()
        self.assertIn(".openwebrx-section:not(.closed)",css)
        self.assertIn("overflow-y: auto",css)
        self.assertIn("font-size: 12px",css)
        self.cmd("uninstall","--apply")
        self.assertEqual(self.orig,self.snapshot())

    def test_bad_cli_rejects(self):
        old=os.environ.get("FAKE_NEO_TETRA_DECODE")
        os.environ["FAKE_NEO_TETRA_DECODE"]='"auto"'
        try:
            self.cmd("install","--apply",expect=2)
            self.assertEqual(self.orig,self.snapshot())
        finally:
            if old is None: os.environ.pop("FAKE_NEO_TETRA_DECODE",None)
            else: os.environ["FAKE_NEO_TETRA_DECODE"]=old
