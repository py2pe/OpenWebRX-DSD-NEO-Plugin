import importlib.util
import sys
import socket
import queue
import threading
import types
import time
import unittest
from unittest.mock import patch
from test_plugin import BASE, neo, meta, Reader, Writer

sys.modules["csdr.module.dsd_neo"]=neo
spec=importlib.util.spec_from_file_location("csdr.module.dsd_neo_detect",BASE/"plugin/dsd_neo_detect.py")
detect=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=detect
spec.loader.exec_module(detect)

class EvidenceTests(unittest.TestCase):
    def test_sync_not_call_or_crc(self):
        out={}
        e=detect.Evidence("auto",out)
        for n in (-1,2,8,14,39,40,41,76):
            e.consume({"type":"system","synctype":n})
        self.assertEqual(out,{})
        e.consume({"type":"system","synctype":12})
        e.consume({"type":"system","synctype":12})
        self.assertEqual(out["DMR"]["level"],1)
        e.consume({"type":"call","slots":[{"state":2,"protocol_label":"P25p1"}]})
        self.assertEqual(out["DMR"]["level"],1)
        e.consume({"type":"call","slots":[{"state":2,"protocol_label":"DMR","src_id":123,"tg_id":456}]})
        self.assertEqual(out["DMR"],{"protocol":"DMR","level":2,"variant":None})
    def test_p25_counter_delta(self):
        out={};e=detect.Evidence("auto",out)
        e.consume({"type":"system","synctype":35})
        for n in (10,10):
            e.consume({"type":"metrics","decode_health":{"p25p2_facch_ok":n}})
        self.assertEqual(out["P25 P2"]["level"],1)
        e.consume({"type":"metrics","decode_health":{"p25p2_facch_ok":11}})
        self.assertEqual(out["P25 P2"]["level"],3)
    def test_tetra_validation(self):
        out={};e=detect.Evidence("tetra",out)
        e.consume({"type":"system","synctype":12})
        self.assertEqual(out,{})
        e.consume({"type":"system","synctype":41,"owrx_tetra":{"schema":2,"mode":0}})
        self.assertEqual(out["TETRA"]["level"],1)
        e.consume({"type":"system","synctype":41,"owrx_tetra":{"schema":2,"mode":1,"mcc":724}})
        self.assertEqual(out["TETRA"]["level"],3)
        self.assertNotIn("mcc",out["TETRA"])
    def test_nxdn_variant_only_profile(self):
        out={};e=detect.Evidence("auto",out)
        e.consume({"type":"metrics","stream_active":True,"symbol_rate_hz":2400})
        self.assertEqual(out,{})
        e.consume({"type":"system","synctype":28})
        self.assertEqual(out["NXDN"]["variant"],"48")
        self.assertEqual(out["NXDN"]["level"],1)

class SubscriptionTests(unittest.TestCase):
    def test_detector_topics_no_positions_or_control(self):
        messages=queue.Queue()
        client=meta.Telemetry(lambda *_:None,profile="AUTO",publish_detect=messages.put)
        server=socket.socket()
        server.bind(("127.0.0.1",client.port))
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
                        assert req["cmd"]=="auth" and req["params"]["token"]==client.token
                        meta.send(c,dict(id=1,ok=True))
                        req=meta.receive(f)
                        assert req["cmd"]=="subscribe" and req["params"]["topics"]==["call","system","metrics"]
                        meta.send(c,dict(id=2,ok=True))
                        meta.send(c,dict(type="positions",radio_id=123))
                        meta.send(c,dict(type="system",synctype=12))
                        client.closed.wait(3)
            except Exception as e:
                errors.append(e)
        t=threading.Thread(target=serve,daemon=True)
        t.start()
        try:
            client.start(types.SimpleNamespace(poll=lambda:None))
            self.assertEqual(messages.get(timeout=3),{"type":"system","synctype":12})
            self.assertTrue(messages.empty())
        finally:
            client.stop()
            t.join(4)
            server.close()
        self.assertFalse(errors)

class SyntheticTelemetry:
    processes=[]
    def __init__(self,status,profile,publish_detect):
        self.status=status;self.cb=publish_detect
    def args(self): return []
    def start(self,proc):
        if self.processes:
            assert self.processes[-1].poll() is not None, "concurrent probe processes"
        self.processes.append(proc)
        self.status("connected",[])
    def stop(self): pass

class WorkerTests(unittest.TestCase):
    def test_silence_retune_and_release(self):
        SyntheticTelemetry.processes=[]
        module=detect.DetectNeoModule()
        module.reader,module.writer,module.metaWriter=Reader(),Writer(),Writer()
        module.setDialFrequency(400000000)
        module._hold=0
        with patch.object(detect,"Telemetry",SyntheticTelemetry),patch.object(detect,"STAGES",(("auto","-fa",.3),("tetra","-fT",.3))):
            module.start()
            try:
                deadline=time.monotonic()+4
                while time.monotonic()<deadline:
                    module.reader.q.put(bytes(8*90))
                    time.sleep(.04)
                    if module._phase=="tetra": break
                self.assertEqual(module._phase,"tetra")
                self.assertEqual(module.writer.collect(20),bytes(20))
                with module._meta_guard:
                    module._results["DMR"]={"protocol":"DMR","level":1}
                module.setDialFrequency(401000000)
                self.assertEqual(module._results,{})
                self.assertIsNone(module._token)
            finally:
                module.stop()
            self.assertGreaterEqual(len(SyntheticTelemetry.processes),2)
            self.assertTrue(all(p.poll() is not None for p in SyntheticTelemetry.processes))
            self.assertFalse(module._reserved)
            self.assertFalse(any(t.is_alive() for t in module._threads))


class LockTests(unittest.TestCase):
    def test_control_lock_and_expiration(self):
        control_module=sys.modules["csdr.module.dsd_neo_control"]
        class ProofTelemetry(SyntheticTelemetry):
            processes=[]
            def start(self,proc):
                super().start(proc)
                for n in (0,2):
                    self.cb(dict(type="system",synctype=0,owrx_control=dict(schema=1,epoch=1,family=2,p25_tsbk=n,p25_lcch=0)))
        module=detect.DetectNeoModule()
        module.reader,module.writer,module.metaWriter=Reader(),Writer(),Writer()
        module.setDialFrequency(400000000);module._hold=0
        with patch.object(detect,"Telemetry",ProofTelemetry),patch.object(detect,"STAGES",(("auto","-fa",.2),("tetra","-fT",.2))),patch.object(control_module,"TTL",1.2):
            module.start()
            try:
                end=time.monotonic()+3
                while not ProofTelemetry.processes and time.monotonic()<end: time.sleep(.02)
                start=time.monotonic()
                while time.monotonic()-start<.55:
                    module.reader.q.put(bytes(720));time.sleep(.04)
                self.assertEqual(module._phase,"auto")
                self.assertEqual(len(ProofTelemetry.processes),1)
                end=time.monotonic()+3
                while len(ProofTelemetry.processes)<2 and time.monotonic()<end:
                    module.reader.q.put(bytes(720));time.sleep(.04)
                self.assertGreaterEqual(len(ProofTelemetry.processes),2)
            finally:
                module.stop()
            self.assertTrue(all(p.poll() is not None for p in ProofTelemetry.processes))
            self.assertFalse(module._reserved)
