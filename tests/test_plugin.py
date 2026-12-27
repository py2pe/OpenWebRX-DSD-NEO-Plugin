import importlib.util
import os
from pathlib import Path
import queue
import socket
import json
import pickle
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import installer

# Minimal API doubles; explicitly not real pycsdr.
mod = types.ModuleType("csdr.module")
class AutoStartModule:
    def __init__(self):
        self.reader = self.writer = None
    def stop(self):
        self.reader = self.writer = None
mod.AutoStartModule = AutoStartModule
fmt = types.ModuleType("pycsdr.types")
fmt.Format = types.SimpleNamespace(SHORT=1, COMPLEX_SHORT=2, COMPLEX_FLOAT=3)
cfg = types.ModuleType("csdr.module.dsd_neo_config")
cfg.BINARY = str(BASE / "tests/fake_decoder.py")
cfg.MAX_SESSIONS = 2
cfg.OUTPUT_CHANNELS = 2
cfg.ENABLE_METADATA = True
cfg.GPS_REGISTRY = "/nonexistent/registry.json"
cfg.P25P2_BINARY = cfg.BINARY
cfg.TETRA_BINARY = cfg.BINARY
cfg.CONTROL_BINARY = cfg.BINARY
cfg.NXDN_GAIN_DB = 3
sys.modules.update({"csdr.module": mod, "pycsdr.types": fmt,
                    "csdr.module.dsd_neo_config": cfg})
gps_spec = importlib.util.spec_from_file_location("csdr.module.dsd_neo_gps", BASE / "plugin/dsd_neo_gps.py")
gps = importlib.util.module_from_spec(gps_spec)
sys.modules[gps_spec.name] = gps
gps_spec.loader.exec_module(gps)
control_spec = importlib.util.spec_from_file_location("csdr.module.dsd_neo_control", BASE / "plugin/dsd_neo_control.py")
control = importlib.util.module_from_spec(control_spec)
sys.modules[control_spec.name] = control
control_spec.loader.exec_module(control)
meta_spec = importlib.util.spec_from_file_location("csdr.module.dsd_neo_meta", BASE / "plugin/dsd_neo_meta.py")
meta = importlib.util.module_from_spec(meta_spec)
sys.modules[meta_spec.name] = meta
meta_spec.loader.exec_module(meta)
registry_spec = importlib.util.spec_from_file_location("csdr.module.dsd_neo_registry", BASE / "plugin/dsd_neo_registry.py")
registry = importlib.util.module_from_spec(registry_spec)
sys.modules[registry_spec.name] = registry
registry_spec.loader.exec_module(registry)
spec = importlib.util.spec_from_file_location("neo", BASE / "plugin/dsd_neo_module.py")
neo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(neo)

class Reader:
    def __init__(self):
        self.q = queue.Queue()
    def read(self):
        return self.q.get(timeout=12)
    def resume(self):
        pass
    def stop(self):
        self.q.put(None)

class Writer:
    def __init__(self):
        self.q = queue.Queue()
    def write(self, data):
        self.q.put(data)
    def collect(self, size):
        data = b""
        while len(data) < size:
            data += self.q.get(timeout=3)
        return data

class DspTests(unittest.TestCase):
    def test_fragmented_stereo(self):
        stereo = neo.StereoPCM()
        raw = struct.pack("<hhhhhh", 200, 100, -100, -200, 32767, -32768)
        out = b"".join(stereo.feed(bytes([b])) for b in raw)
        self.assertEqual(out, raw)
        self.assertEqual(stereo.tail, b"")
    def test_stereo_mute_masks(self):
        raw = struct.pack("<hhhh", 200, 100, -100, -200)
        for mask, expected in [(0,(0,0,0,0)),(1,(200,0,-100,0)),(2,(0,100,0,-200)),(3,(200,100,-100,-200))]:
            self.assertEqual(struct.unpack("<hhhh",neo.StereoPCM().feed(raw,mask)), expected)
        item = neo.DsdNeoModule(3)
        item.setNeoSlotFilter(2)
        self.assertEqual(item.audio_mask,2)
        item.setNeoSlotFilter(4)
        self.assertEqual(item.audio_mask,2)
        self.assertEqual(item.getOutputFormat(),fmt.Format.COMPLEX_SHORT)
    def test_cli_slots(self):
        for mask in (1, 2, 3):
            cmd = neo.command(mask)
            self.assertEqual(cmd[cmd.index("-V")+1], str(mask))
            self.assertEqual(cmd[cmd.index("-s")+1], "48000")
            self.assertNotIn("-T", cmd)
        with self.assertRaises(ValueError):
            neo.command(0)
    def test_multi_session_and_cleanup(self):
        modules = [neo.DsdNeoModule(i) for i in (1, 2, 3)]
        processes = []
        try:
            for item in modules:
                item.reader, item.writer = Reader(), Writer()
                item.start()
            first, second, third = modules
            processes = [first.process, second.process]
            self.assertIsNotNone(first.process)
            self.assertIsNotNone(second.process)
            self.assertNotEqual(first.process.pid, second.process.pid)
            self.assertIsNone(third.process)
            for i, item in enumerate(modules[:2], 1):
                payload = struct.pack("<hhh", i*10, i*20, i*30)
                item.reader.q.put(payload)
                self.assertEqual(item.writer.collect(len(payload)*2), b"".join(struct.pack("<hh", x if i==1 else 0, x if i==2 else 0) for x in (i*10,i*20,i*30)))
            first.start()
            self.assertIs(first.process, processes[0])
            first.stop()
            self.assertIsNotNone(processes[0].poll())
            self.assertIsNone(processes[1].poll())
            fourth = neo.DsdNeoModule()
            modules.append(fourth)
            fourth.reader, fourth.writer = Reader(), Writer()
            fourth.start()
            self.assertIsNotNone(fourth.process)
            processes.append(fourth.process)
        finally:
            for item in modules:
                item.stop()
        for process in processes:
            self.assertIsNotNone(process.poll())

    def test_p25_mono_and_concurrent_dmr(self):
        self.assertIn("-f1", neo.p25_command())
        self.assertNotIn("-fs", neo.p25_command())
        p25, dmr = neo.P25NeoModule(), neo.DsdNeoModule()
        self.assertEqual(p25.getOutputFormat(), fmt.Format.SHORT)
        self.assertEqual(dmr.getOutputFormat(), fmt.Format.COMPLEX_SHORT)
        raw = struct.pack("<hhh", 15, -20, 300)
        pcm = neo.MonoPCM()
        self.assertEqual(b"".join(pcm.feed(bytes([x])) for x in raw), raw)
        try:
            for item in (p25, dmr):
                item.reader, item.writer = Reader(), Writer()
                item.start()
                item.reader.q.put(raw)
            self.assertEqual(p25.writer.collect(len(raw)), raw)
            self.assertEqual(dmr.writer.collect(len(raw)*2), struct.pack("<hhhhhh", 15,15,-20,-20,300,300))
            self.assertNotEqual(p25.process.pid, dmr.process.pid)
        finally:
            p25.stop()
            dmr.stop()

    def test_p25p2_iq_socket_and_audio(self):
        item=neo.P25P2NeoModule()
        item.reader,item.writer=Reader(),Writer()
        self.assertEqual(item.getInputFormat(),fmt.Format.COMPLEX_FLOAT)
        self.assertEqual(item.getOutputFormat(),fmt.Format.COMPLEX_SHORT)
        try:
            item.start()
            proc=item.process
            self.assertIsNotNone(proc)
            self.assertIn("-f2",proc.args)
            item.reader.q.put(struct.pack("<ffff",0.1,-0.2,0.3,-0.4))
            data=item.writer.collect(8)
            self.assertEqual(struct.unpack("<hhhh",data),(100,-200,300,-400))
            item.setNeoSlotFilter(1)
            item.reader.q.put(struct.pack("<ff",0.5,-0.5))
            self.assertEqual(struct.unpack("<hh",item.writer.collect(4)),(500,0))
        finally:
            item.stop()
        self.assertIsNotNone(proc.poll())

    def test_decoder_exit_releases_slot(self):
        item = neo.DsdNeoModule()
        item.reader, item.writer = Reader(), Writer()
        item.start()
        proc = item.process
        try:
            item.reader.q.put(None)
            proc.wait(timeout=3)
            deadline = time.monotonic() + 3
            while item._reserved and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertFalse(item._reserved)
        finally:
            item.stop()

    def test_env_not_inherited(self):
        old = os.environ.get("DSD_NEO_CONFIG")
        os.environ["DSD_NEO_CONFIG"] = "/bad"
        try:
            self.assertNotIn("DSD_NEO_CONFIG", neo.decoder_env())
        finally:
            if old is None:
                del os.environ["DSD_NEO_CONFIG"]
            else:
                os.environ["DSD_NEO_CONFIG"] = old


class TelemetryTests(unittest.TestCase):
    def call(self, **changes):
        data = dict(slot=0, state=2, protocol_label="DMR", src_id=12345,
                    tg_id=99, receive_known=True, receive_kind=1,
                    receive_value=0, enc=False, kind=2)
        data.update(changes)
        return data

    def test_fields_and_isolation(self):
        a = self.call()
        b = self.call(slot=1, src_id=67890, tg_id=42, receive_value=15, enc=True)
        slots = meta.normalize_call(dict(type="call", slots=[a,b]))
        self.assertEqual([s["cc"] for s in slots], [0,15])
        self.assertEqual([s["source"] for s in slots], [12345,67890])
        self.assertEqual([s["target"] for s in slots], [99,42])
        self.assertEqual([s["encrypted"] for s in slots], [False,True])
        slots = meta.normalize_call(dict(type="call", slots=[
            self.call(receive_known=False, src_id=-99), self.call(slot=1,state=3), "bad"]))
        self.assertIsNone(slots[0]["cc"])
        self.assertIsNone(slots[0]["source"])
        self.assertFalse(slots[1]["active"])
        self.assertIsNone(meta.normalize_call(dict(type="other",slots=[])))

    def test_p25_calls(self):
        p = self.call(protocol_label="P25p1", receive_kind=3, receive_value=0x293)
        data = meta.normalize_call(dict(type="call", slots=[p, self.call(slot=1)]), "P25p1")
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["nac"], 0x293)
        self.assertEqual(data[0]["source"], 12345)
        self.assertIsNone(meta.normalize_call(dict(type="call", slots=[dict(p, receive_known=False)]), "P25p1")[0]["nac"])
        self.assertFalse(meta.normalize_call(dict(type="call", slots=[p]))[0]["active"])
        self.assertFalse(meta.normalize_call(dict(type="call", slots=[self.call()]), "P25p1")[0]["active"])
        # Phase 2 schema is prepared only; no live P2 mode.
        p2 = dict(p, protocol_label="P25p2", slot=1)
        self.assertEqual(meta.normalize_call(dict(type="call", slots=[p2]), "P25p2")[1]["nac"], 0x293)
        item = neo.P25NeoModule()
        item.setMetaWriter(Writer())
        item._publish("connected", data)
        msg = pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["protocol"], "DSD-NEO-P25")
        self.assertEqual(msg["gps"], "registry_unavailable")
        telemetry = item._telemetry()
        try:
            self.assertEqual(telemetry.profile, "P25p1")
            self.assertIsNotNone(telemetry.publish_position)
        finally:
            telemetry.stop()

    def test_authenticated_subscription(self):
        published = queue.Queue()
        t = meta.Telemetry(lambda state, slots: published.put((state,slots)))
        server = socket.socket()
        server.bind(("127.0.0.1", t.port))
        server.listen(1)
        server.settimeout(3)
        errors = []
        def serve():
            try:
                with server.accept()[0] as c:
                    c.settimeout(3)
                    with c.makefile("rb") as f:
                        meta.send(c, dict(type="welcome",auth_required=True))
                        req = meta.receive(f)
                        assert req["cmd"]=="auth" and req["params"]["token"]==t.token
                        meta.send(c,dict(id=1,ok=True))
                        req = meta.receive(f)
                        assert req["cmd"]=="subscribe" and req["params"]["topics"]==["call"]
                        meta.send(c,dict(id=2,ok=True))
                        meta.send(c,dict(type="call",slots=[self.call()]))
                        t.closed.wait(3)
            except Exception as e:
                errors.append(e)
        worker = threading.Thread(target=serve,daemon=True)
        worker.start()
        try:
            self.assertEqual(os.stat(t.token_file).st_mode & 0o777,0o600)
            t.start(types.SimpleNamespace(poll=lambda:None))
            self.assertEqual(published.get(timeout=3),("connected",[]))
            status, slots = published.get(timeout=3)
            self.assertEqual(status,"connected")
            self.assertEqual(slots[0]["source"],12345)
        finally:
            t.stop()
            worker.join(4)
            server.close()
        self.assertFalse(errors)
        self.assertFalse(Path(t.token_file).exists())

    def test_masked_output(self):
        item = neo.DsdNeoModule(1)
        item.setMetaWriter(Writer())
        item._publish("connected",meta.normalize_call(dict(type="call",slots=[self.call(), self.call(slot=1)])))
        msg = pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["protocol"],"DSD-NEO")
        self.assertEqual([x["slot"] for x in msg["slots"]],[1])

class GpsTests(unittest.TestCase):
    def report(self, **kw):
        now = int(time.time())
        r = dict(type="position", kind=1, flags=4, slot=0, source_id=1234,
                 lat=-23.0, lon=-46.0, rx_time=now, fix_time=now, rx_clock=0,
                 freq_hz=0, speed_dkmh=421, heading_ddeg=1350, err_m=10, alt_dm=7800)
        r.update(kw)
        return r

    def test_position_fields(self):
        p = meta.normalize_position(self.report())
        self.assertEqual((p["lat"],p["lon"]),(-23.0,-46.0))
        self.assertEqual((p["slot"],p["source"],p["kind"]),(1,1234,"LRRP"))
        self.assertEqual((p["speed"],p["heading"],p["accuracy"],p["altitude"]),(42.1,135,10,780))
        p = meta.normalize_position(self.report(flags=16|32|64, fix_time=None, speed_dkmh=0))
        self.assertIsNone(p["heading"])
        self.assertTrue(p["accuracy_lower_bound"])
        self.assertTrue(p["speed_lower_bound"])
        self.assertEqual(p["speed"],0)

    def test_common_family_schema(self):
        for kind, family, label in ((7,"P25","Motorola APX"),(8,"P25","L3Harris"),
                                   (9,"NXDN","NXDN GPS"),(12,"TETRA","LIP"),
                                   (10,"DSTAR","DPRS"),(11,"M17","GNSS")):
            with self.subTest(family=family):
                r = self.report(kind=kind, source_text="PY2TEST", target_id=99,
                    sender_scope={"kind":2,"a":123,"b":0})
                p = gps.normalize_position(r, family=family)
                self.assertEqual((p["schema"],p["family"],p["kind"]),(1,family,label))
                self.assertIsNone(p["slot"]) # adapter maps non-DMR slot
                self.assertEqual(p["target"],99)
                self.assertEqual(p["sender_scope"]["a"],123)
                self.assertIsNone(gps.normalize_position(r)) # never leak into live DMR
        for kind in (5,6):
            self.assertIsNone(gps.normalize_position(self.report(kind=kind)))

    def test_rejected_reports(self):
        for changes in (dict(lat=91),dict(lon=float("nan")),dict(source_id=0),
                        dict(flags=1),dict(flags=2),dict(flags=8),dict(flags=128),
                        dict(kind=9),dict(rx_clock=1),dict(rx_time=1),dict(fix_time=1)):
            with self.subTest(changes=changes):
                self.assertIsNone(meta.normalize_position(self.report(**changes)))
        self.assertIsNone(meta.normalize_position(self.report(flags=1024))["slot"])

    def test_authorization_and_retune(self):
        original = neo.GPS_REGISTRY
        temp = tempfile.TemporaryDirectory()
        neo.GPS_REGISTRY = str(Path(temp.name)/"gps_radios.json")
        Path(neo.GPS_REGISTRY).write_text(json.dumps({"schema":1,"revision":1,"radios":[{"family":"DMR","id":1234,"hz":469000000,"name":""}]}))
        try:
            item = neo.DsdNeoModule(1)
            item.setMetaWriter(Writer())
            item.setDialFrequency(469000000)
            item._hold = 0
            item._publish_position(meta.normalize_position(self.report(source_id=5678)))
            discovered = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertEqual(discovered["event"],"gps_detected")
            self.assertNotIn("position",discovered)
            self.assertEqual(set(discovered["detected"]),{"source","family","kind","slot"})
            for changes in (dict(freq_hz=468000000),dict(slot=1),dict(flags=1024)):
                item._publish_position(meta.normalize_position(self.report(**changes)))
                rejected = pickle.loads(item.metaWriter.q.get(timeout=1))
                self.assertEqual(rejected["event"], "gps_diagnostic")
                self.assertNotIn("position", rejected)
                self.assertNotIn("detected", rejected)
            self.assertTrue(item.metaWriter.q.empty())
            item._publish_position(meta.normalize_position(self.report()))
            msg = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertEqual(msg["event"],"position")
            self.assertEqual(msg["position"]["source"],1234)
            item.setDialFrequency(468000000)
            item.setDialFrequency(469000000)
            item._hold=0
            item._publish_position(meta.normalize_position(self.report()))
            self.assertTrue(item.metaWriter.q.empty())
        finally:
            neo.GPS_REGISTRY = original
            temp.cleanup()

    def test_discovery_default(self):
        item = neo.DsdNeoModule(3)
        item.setMetaWriter(Writer())
        item.setDialFrequency(469000000)
        item._hold = 0
        item._publish_position(meta.normalize_position(self.report()))
        discovered = pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(discovered["event"],"gps_detected")
        self.assertNotIn("position",discovered)
        self.assertFalse(discovered["authorized"])

    def test_classification_only_sanitized_reasons(self):
        cases = [(dict(kind=6), "unsupported"), (dict(kind=7), "other_family"),
                 (dict(flags=1), "identity_unverified"), (dict(flags=8), "weak_check"),
                 (dict(flags=128), "stale_fix"), (dict(rx_clock=1), "not_live"),
                 (dict(lat=91), "invalid"), (dict(lat=0,lon=0), "invalid")]
        item = neo.DsdNeoModule()
        item.setMetaWriter(Writer())
        item.setDialFrequency(469000000)
        item._hold = 0
        for fields, reason in cases:
            pos, actual = gps.classify_position(self.report(**fields))
            self.assertIsNone(pos)
            self.assertEqual(reason, actual)
            item._publish_diagnostic(actual)
            msg = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertEqual(msg["gps_diag"]["last"], reason)
            self.assertNotIn("position", msg)
            self.assertNotIn("detected", msg)
            self.assertEqual(sum(msg["gps_diag"]["counts"].values()),
                             cases.index((fields, reason))+1)
        item._publish_diagnostic("arbitrary raw content")
        self.assertTrue(item.metaWriter.q.empty())

    def test_p25_gps_isolated_and_authorized(self):
        original = neo.GPS_REGISTRY
        temp = tempfile.TemporaryDirectory()
        neo.GPS_REGISTRY = str(Path(temp.name)/"gps_radios.json")
        data={"schema":1,"revision":1,"radios":[{"family":"DMR","id":1234,"hz":469000000,"name":""}]}
        Path(neo.GPS_REGISTRY).write_text(json.dumps(data))
        try:
            item = neo.P25NeoModule()
            item.setMetaWriter(Writer())
            item.setDialFrequency(469000000)
            item._hold=0
            position = gps.normalize_position(self.report(kind=7), family="P25")
            item._publish_position(position)
            msg = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertEqual(msg["event"], "gps_detected")
            self.assertEqual(msg["protocol"], "DSD-NEO-P25")
            self.assertEqual(msg["gps"], "discovery")
            self.assertEqual(msg["gps_diag"]["counts"]["valid_hidden"], 1)
            self.assertNotIn("detected", msg)
            self.assertNotIn("position", msg)
            data["radios"].append({"family":"P25","id":1234,"hz":469000000,"name":""})
            data["revision"] += 1
            Path(neo.GPS_REGISTRY).write_text(json.dumps(data))
            item._publish_position(position)
            msg = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertTrue(msg["authorized"])
            self.assertEqual(msg["position"]["slot"], 1)
            self.assertEqual(msg["position"]["kind"], "Motorola APX")
            self.assertEqual(msg["gps_revision"], 2)
            data["radios"].pop()
            data["revision"] += 1
            Path(neo.GPS_REGISTRY).write_text(json.dumps(data))
            item._publish_position(position)
            msg = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertEqual(msg["gps_revision"],3)
            self.assertEqual(msg["event"],"gps_detected")
            self.assertNotIn("position",msg)
            for fields in (dict(kind=8,flags=1024), dict(kind=8,slot=1), dict(kind=8,freq_hz=470000000)):
                item._publish_position(gps.normalize_position(self.report(**fields), family="P25"))
                msg = pickle.loads(item.metaWriter.q.get(timeout=1))
                self.assertEqual(msg["event"], "gps_diagnostic")
                self.assertNotIn("position", msg)
            self.assertIsNone(gps.normalize_position(self.report(kind=7,source_id=16777215), family="P25"))
            item._publish_position(gps.normalize_position(self.report()))
            self.assertTrue(item.metaWriter.q.empty())
            item.setDialFrequency(470000000)
            item.setDialFrequency(469000000)
            item._hold=0
            item._publish_position(position)
            self.assertTrue(item.metaWriter.q.empty())
            item._publish("connected", [])
            msg = pickle.loads(item.metaWriter.q.get(timeout=1))
            self.assertEqual(msg["gps"],"retuned")
            self.assertEqual(msg["gps_diag"]["counts"], {})
        finally:
            neo.GPS_REGISTRY = original
            temp.cleanup()

    def test_p25_positions_subscription(self):
        positions, diagnostics = queue.Queue(), queue.Queue()
        t = meta.Telemetry(lambda *unused: None, positions.put, profile="P25p1",
                           publish_diagnostic=diagnostics.put)
        server = socket.socket()
        server.bind(("127.0.0.1",t.port))
        server.listen(1)
        server.settimeout(3)
        errors=[]
        def serve():
            try:
                with server.accept()[0] as c:
                    c.settimeout(3)
                    with c.makefile("rb") as f:
                        meta.send(c,dict(type="welcome",auth_required=True))
                        req=meta.receive(f)
                        assert req["cmd"]=="auth" and req["params"]["token"]==t.token
                        meta.send(c,dict(id=1,ok=True))
                        req=meta.receive(f)
                        assert req["params"]["topics"]==["call","positions"]
                        meta.send(c,dict(id=2,ok=True))
                        meta.send(c,self.report(kind=7))
                        meta.send(c,self.report(kind=8,flags=128))
                        meta.send(c,self.report())
                        t.closed.wait(3)
            except Exception as e:
                errors.append(e)
        worker=threading.Thread(target=serve,daemon=True)
        worker.start()
        try:
            t.start(types.SimpleNamespace(poll=lambda:None))
            self.assertEqual(positions.get(timeout=3)["kind"],"Motorola APX")
            self.assertEqual(diagnostics.get(timeout=3),"stale_fix")
            self.assertEqual(diagnostics.get(timeout=3),"other_family")
            self.assertTrue(positions.empty())
        finally:
            t.stop()
            worker.join(4)
            server.close()
        self.assertFalse(errors)

    def test_positions_subscription(self):
        published = queue.Queue()
        t = meta.Telemetry(lambda *unused: None, published.put)
        server = socket.socket()
        server.bind(("127.0.0.1",t.port))
        server.listen(1)
        server.settimeout(3)
        errors=[]
        def serve():
            try:
                with server.accept()[0] as c:
                    c.settimeout(3)
                    with c.makefile("rb") as f:
                        meta.send(c,dict(type="welcome",auth_required=True))
                        req=meta.receive(f)
                        assert req["cmd"]=="auth" and req["params"]["token"]==t.token
                        meta.send(c,dict(id=1,ok=True))
                        req=meta.receive(f)
                        assert req["params"]["topics"]==["call","positions"]
                        meta.send(c,dict(id=2,ok=True))
                        meta.send(c,self.report())
                        t.closed.wait(3)
            except Exception as e:
                errors.append(e)
        worker=threading.Thread(target=serve,daemon=True)
        worker.start()
        try:
            t.start(types.SimpleNamespace(poll=lambda:None))
            self.assertEqual(published.get(timeout=3)["source"],1234)
        finally:
            t.stop()
            worker.join(4)
            server.close()
        self.assertFalse(errors)

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "tree"
        self.state = Path(self.tmp.name) / "state"
        for p in ["owrx", "csdr/chain", "csdr/module", "htdocs"]:
            (self.root / p).mkdir(parents=True)
        upstream = os.environ.get("OWRX_TEST_UPSTREAM")
        if upstream:
            for name in ["version.py", "modes.py", "feature.py", "dsp.py"]:
                shutil.copy2(Path(upstream) / "owrx" / name, self.root / "owrx" / name)
        else:
            files = {
                "version.py": '_versionstring = "1.2.133"\n',
                "modes.py": 'class Modes:\n    modes = [\n        AnalogMode("dmr", "DMR", bandpass=Bandpass(-6250, 6250), requirements=["digital_voice_digiham"], squelch=False),\n        AnalogMode("tetra", "TETRA", bandpass=Bandpass(-12500, 12500), requirements=["tetra"], squelch=False),\n        AnalogMode("p25", "P25", bandpass=Bandpass(-6250, 6250), requirements=["digital_voice_digiham"], squelch=False),\n        AnalogMode("nxdn", "NXDN", bandpass=Bandpass(-3250, 3250), requirements=["digital_voice_digiham"], squelch=False),\n        AnalogMode("ysf", "YSF", bandpass=Bandpass(-6250, 6250), requirements=["digital_voice_digiham"], squelch=False),\n        AnalogMode(\n            "dstar", "D-Star", bandpass=Bandpass(-3250, 3250), requirements=["digital_voice_digiham"], squelch=False\n        ),\n    ]\n',
                "feature.py": 'class FeatureDetector:\n    features = {\n        "digital_voice_digiham": ["digiham", "codecserver_ambe"],\n    }\n    def has_requirements(self, requirements):\n        return True\n',
                "dsp.py": 'class Dsp:\n    def setSlotFilter(self, filter: int) -> None:\n        pass\n    def rate(self):\n        if not isinstance(self.demodulator, FixedAudioRateChain):\n            pass\n    def setup(self):\n        validators = {\n            "dmr_filter": "int",\n        }\n        subscriptions = [\n            self.props.wireProperty("dmr_filter", self.chain.setSlotFilter),\n        ]\n        self.chain.setDemodulator(demodulator)\n    def _getDemodulator(self, demod):\n        if demod == "nfm":\n            return None\n        elif demod == "dmr":\n            return Dmr()\n        elif demod == "p25":\n            return P25()\n        elif demod == "nxdn":\n            return Nxdn()\n        elif demod == "ysf":\n            return Ysf()\n        elif demod == "dstar":\n            return Dstar()\n        elif demod == "tetra":\n            return Tetra()\n',
            }
            for name, value in files.items():
                (self.root / "owrx" / name).write_text(value)
        if upstream:
            shutil.copy2(Path(upstream) / "htdocs/index.html", self.root / "htdocs/index.html")
        else:
            (self.root / "htdocs/index.html").write_text('<html>\n<script src="static/plugins.js"></script>\n</html>\n')
        self.orig = self.snapshot()
    def tearDown(self):
        self.tmp.cleanup()
    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}
    def cmd(self, action, *extra, expect=0):
        proc = subprocess.run([sys.executable, str(BASE / "installer.py"), action,
                               "--root", str(self.root), "--state", str(self.state),
                               "--binary", cfg.BINARY, "--offline-tree", *extra],
                              capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, expect, proc.stdout + proc.stderr)
        return proc
    def test_unquoted_config_accepted(self):
        old = os.environ.get("FAKE_NEO_DECODE")
        os.environ["FAKE_NEO_DECODE"] = "dmr"
        try:
            self.cmd("install")
        finally:
            if old is None:
                os.environ.pop("FAKE_NEO_DECODE", None)
            else:
                os.environ["FAKE_NEO_DECODE"] = old

    def test_non_dmr_config_rejected(self):
        old = os.environ.get("FAKE_NEO_DECODE")
        os.environ["FAKE_NEO_DECODE"] = '"auto"'
        try:
            self.cmd("install", "--apply", expect=2)
            self.assertEqual(self.snapshot(), self.orig)
        finally:
            if old is None:
                os.environ.pop("FAKE_NEO_DECODE", None)
            else:
                os.environ["FAKE_NEO_DECODE"] = old

    def test_p25_bad_probe_no_write(self):
        old = os.environ.get("FAKE_NEO_P25_DECODE")
        os.environ["FAKE_NEO_P25_DECODE"] = '"auto"'
        try:
            self.cmd("install", "--apply", expect=2)
            self.assertEqual(self.snapshot(), self.orig)
        finally:
            if old is None:
                os.environ.pop("FAKE_NEO_P25_DECODE", None)
            else:
                os.environ["FAKE_NEO_P25_DECODE"] = old

    def test_gps_registry_config(self):
        self.cmd("install","--apply")
        config=(self.root/"csdr/module/dsd_neo_config.py").read_bytes()
        self.assertIn(b"GPS_REGISTRY = ",config)
        self.assertTrue((self.root/"csdr/module/dsd_neo_registry.py").exists())
        self.cmd("uninstall","--apply")
        self.assertEqual(self.snapshot(),self.orig)
        self.cmd("install","--gps-radio","1234@469000000",expect=2)
        self.cmd("install","--gps-p25-radio","1234@172882500",expect=2)
        self.assertEqual(self.snapshot(),self.orig)

    def test_audio_only(self):
        self.cmd("install", "--apply", "--no-metadata")
        self.assertEqual((self.root/"htdocs/index.html").read_bytes(), self.orig["htdocs/index.html"])
        self.assertFalse((self.root/"htdocs/dsdneo-panel.js").exists())
        self.assertIn(b"ENABLE_METADATA = False", (self.root/"csdr/module/dsd_neo_config.py").read_bytes())
        self.cmd("uninstall", "--apply")
        self.assertEqual(self.snapshot(), self.orig)

    def test_dry_run(self):
        self.cmd("install")
        self.assertEqual(self.snapshot(), self.orig)
        self.assertFalse(self.state.exists())
    def test_install_restore(self):
        self.cmd("install", "--apply")
        self.cmd("status")
        self.assertIn(b"p25-neo-p2", (self.root/"owrx/modes.py").read_bytes())
        self.assertIn(b"p25-neo", (self.root/"owrx/modes.py").read_bytes())
        self.assertIn(b'AnalogMode("p25", "P25"', (self.root/"owrx/modes.py").read_bytes())
        self.assertTrue((self.root/"htdocs/p25neo-panel.js").exists())
        self.assertTrue((self.root/"htdocs/dsdneo-gps-ui.js").exists())
        self.assertIn(b"dmr-neo", (self.root/"owrx/modes.py").read_bytes())
        self.assertIn(b'AnalogMode("dmr", "DMR"', (self.root/"owrx/modes.py").read_bytes())
        self.assertNotIn(b"dmr-neo-s1", (self.root/"owrx/modes.py").read_bytes())
        self.assertNotIn(b"dmr-neo-s2", (self.root/"owrx/modes.py").read_bytes())
        self.cmd("install", "--apply", expect=2)
        self.cmd("uninstall")
        self.cmd("uninstall", "--apply")
        self.assertEqual(self.snapshot(), self.orig)
        self.assertFalse(self.state.exists())
    def test_conflict_preserves_everything(self):
        self.cmd("install", "--apply")
        path = self.root / "owrx/dsp.py"
        path.write_bytes(path.read_bytes() + b"\n# external change\n")
        snapshot = self.snapshot()
        self.cmd("uninstall", "--apply", expect=2)
        self.assertEqual(self.snapshot(), snapshot)
    def test_supported_134(self):
        path = self.root / "owrx/version.py"
        path.write_text('_versionstring = "1.2.134"\n')
        snap = self.snapshot()
        p = self.cmd("install", "--apply")
        self.assertIn("1.2.134", p.stdout)
        self.cmd("uninstall", "--apply")
        self.assertEqual(self.snapshot(), snap)

    def test_unknown_version_no_write(self):
        path = self.root / "owrx/version.py"
        path.write_text('_versionstring = "1.2.135"\n')
        snap = self.snapshot()
        self.cmd("install", "--apply", expect=2)
        self.assertEqual(self.snapshot(), snap)
    def test_anchor_missing_no_write(self):
        path = self.root / "owrx/dsp.py"
        path.write_text(path.read_text().replace('elif demod == "dmr":', 'elif demod == "dmr-changed":'))
        snap = self.snapshot()
        self.cmd("install", "--apply", expect=2)
        self.assertEqual(self.snapshot(), snap)
    def test_existing_module_no_overwrite(self):
        path = self.root / "csdr/module/dsd_neo.py"
        path.write_text("# foreign file\n")
        snap = self.snapshot()
        self.cmd("install", "--apply", expect=2)
        self.assertEqual(self.snapshot(), snap)

if __name__ == "__main__":
    unittest.main()
