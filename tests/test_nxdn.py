"""NXDN regression tests using the existing fake decoder and metadata writer."""
import os
import pickle
import struct
import unittest
import time
from test_plugin import neo, meta, gps, Writer, Reader, fmt
import test_plugin

class NxdnTests(unittest.TestCase):
    def test_audio_modes(self):
        for rate, flag in ((48,"-fi"),(96,"-fn")):
            item=neo.NxdnNeoModule(rate)
            self.assertEqual(item._command()[3:5],["none",flag])
            self.assertEqual(item.getOutputFormat(),fmt.Format.SHORT)
            item.reader,item.writer=Reader(),Writer()
            try:
                item.start()
                raw=struct.pack("<hhh",100,-200,300)
                item.reader.q.put(raw)
                self.assertEqual(item.writer.collect(len(raw)),struct.pack('<hhh',141,-283,424))
            finally:
                item.stop()

    def test_audio_gain_bounds_fragmentation_and_passthrough(self):
        raw=struct.pack("<hhhhh",1000,-1000,30000,-30000,0)
        for gain in (0,3,6,9,12):
            pcm=neo.NxdnPCM(gain)
            out=b"".join(pcm.feed(bytes([x])) for x in raw)
            expected=tuple(max(-32768,min(32767,round(x*10**(gain/20)))) for x in (1000,-1000,30000,-30000,0))
            self.assertEqual(struct.unpack("<hhhhh",out),expected)
        self.assertEqual(neo.MonoPCM().feed(raw),raw)
        for invalid in (-3,15,3.0,True):
            with self.assertRaises(ValueError):
                neo.NxdnPCM(invalid)

    def test_ran_and_protocol(self):
        slot=dict(slot=0,state=2,protocol_label="NXDN",src_id=123,tg_id=456,
                  receive_known=True,receive_kind=2,receive_value=0,enc=True,kind=2)
        for profile in ("NXDN48","NXDN96"):
            msg=lambda s:meta.normalize_call({"type":"call","slots":[s]},profile)[0]
            self.assertEqual(msg(slot)["ran"],0)
            self.assertTrue(msg(slot)["encrypted"])
            self.assertEqual(msg(dict(slot,receive_value=63))["ran"],63)
            for changed in ({"receive_value":64},{"receive_known":False},{"receive_kind":1}):
                self.assertIsNone(msg(dict(slot,**changed))["ran"])
            for changed in ({"protocol_label":"DMR"},{"slot":1},{"state":0}):
                self.assertFalse(msg(dict(slot,**changed))["active"])
        self.assertFalse(meta.normalize_call({"type":"call","slots":[slot]},"DMR")[0]["active"])

    def test_gps_diagnostic_no_coordinates(self):
        item=neo.NxdnNeoModule(48)
        item.setMetaWriter(Writer())
        item.setDialFrequency(150000000)
        item._hold=0
        report=dict(type="position",kind=9,flags=0,slot=0,source_id=555,lat=11.1,lon=22.2,
                    rx_time=int(time.time()),fix_time=None,rx_clock=0,freq_hz=0)
        p,reason=gps.classify_position(report,family="NXDN")
        self.assertIsNone(reason)
        item._publish_position(p)
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps_diag"]["counts"],{"valid_hidden":1})
        self.assertEqual(msg["profile"],"NXDN48")
        self.assertEqual(msg["protocol"],"DSD-NEO-NXDN")
        for key in ("position","detected","lat","lon","source"):
            self.assertNotIn(key,msg)
        p,reason=gps.classify_position(dict(report,flags=8),family="NXDN")
        self.assertIsNone(p)
        self.assertEqual(reason,"weak_check")
        item._publish_diagnostic(reason)
        self.assertEqual(pickle.loads(item.metaWriter.q.get(timeout=1))["gps_diag"]["counts"]["weak_check"],1)

class NxdnInstallTests(unittest.TestCase):
    setUp=test_plugin.InstallerTests.setUp
    tearDown=test_plugin.InstallerTests.tearDown
    snapshot=test_plugin.InstallerTests.snapshot
    cmd=test_plugin.InstallerTests.cmd
    def test_nxdn_mode_install_rollback(self):
        self.cmd("install","--apply")
        modes=(self.root/"owrx/modes.py").read_text()
        self.assertIn('AnalogMode("nxdn", "NXDN"',modes)
        self.assertIn("nxdn-neo-48",modes)
        self.assertIn("nxdn-neo-96",modes)
        self.assertIn("nxdnneo-panel.js",(self.root/"htdocs/index.html").read_text())
        self.cmd("uninstall","--apply")
        self.assertEqual(self.orig,self.snapshot())

    def test_configurable_gain_install(self):
        self.cmd("install","--apply","--nxdn-gain-db","6")
        config=(self.root/"csdr/module/dsd_neo_config.py").read_text()
        self.assertIn("NXDN_GAIN_DB = 6",config)
        self.cmd("uninstall","--apply")
        self.assertEqual(self.orig,self.snapshot())
        self.cmd("install","--apply","--nxdn-gain-db","15",expect=2)
        self.assertEqual(self.orig,self.snapshot())

    def test_bad_nxdn_cli_rejects(self):
        old=os.environ.get("FAKE_NEO_NXDN_DECODE")
        os.environ["FAKE_NEO_NXDN_DECODE"]='"auto"'
        try:
            self.cmd("install","--apply",expect=2)
            self.assertEqual(self.orig,self.snapshot())
        finally:
            if old is None: os.environ.pop("FAKE_NEO_NXDN_DECODE",None)
            else: os.environ["FAKE_NEO_NXDN_DECODE"]=old
