import json
import pickle
import socket
import tempfile
import threading
import time
import types
import queue
import unittest
from pathlib import Path
from test_plugin import gps, meta, neo, Writer

def report(**kw):
    now=int(time.time())
    out=dict(type="position",kind=1,protocol=10,flags=0,source_id=1001,slot=0,
             lat=10.0,lon=20.0,rx_clock=0,rx_time=now,fix_time=now,freq_hz=0)
    out.update(kw)
    return out


class ReviewTests(unittest.TestCase):
    def test_protocol_and_phase(self):
        for r,f,p,reason in [
            (report(protocol=0),"DMR","DMR","protocol_mismatch"),
            (report(kind=7,protocol=35),"P25","P25p1","phase_mismatch"),
            (report(kind=8,protocol=0),"P25","P25p2","phase_mismatch"),
            (report(kind=8,protocol=35),"P25","P25p2",None),
            (report(kind=9,protocol=28),"NXDN","NXDN48",None),
            (report(kind=12,protocol=41),"TETRA","TETRA",None),
            (report(kind=10,protocol=6,source_id=0,source_text="PY2TEST"),"DSTAR","DSTAR",None),
        ]:
            with self.subTest(family=f,profile=p,reason=reason):
                pos,actual=gps.classify_position(r,family=f,profile=p)
                self.assertEqual(actual,reason)
                self.assertEqual(pos is not None, reason is None)

    def test_clock_and_identity_reasons(self):
        now=int(time.time())
        for r,f,expected in [
            (report(rx_time=now-31),"DMR","rx_expired"),
            (report(fix_time=now-121),"DMR","fix_expired"),
            (report(rx_clock=False),"DMR","not_live"),
            (report(kind=10,protocol=6,source_id=0,source_text="PY2TEST",lat=91),"DSTAR","invalid"),
            (report(kind=10,protocol=6,source_id=0,source_text=""),"DSTAR","identity_unverified"),
            (report(kind=7,protocol=0,source_id=16777215),"P25","identity_unverified"),
        ]:
            self.assertEqual(gps.classify_position(r, family=f,now=now),(None,expected))

    def test_scope_mismatch_and_identity_frequency(self):
        self.assertEqual(gps.classify_position(report(sender_scope={"kind":2,"a":1,"b":0},
            reception_scope={"kind":2,"a":2,"b":0})),(None,"scope_mismatch"))
        item=neo.DsdNeoModule()
        item.setMetaWriter(Writer());item.setDialFrequency(400000000);item._hold=0
        item._publish_position(gps.normalize_position(report(identity_freq_hz=410000000)))
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps_diag"]["last"],"frequency_mismatch")
        self.assertNotIn("position",msg)
        self.assertNotIn("detected",msg)

    def test_feed_sequence_and_no_backlog(self):
        f=gps.PositionFeed()
        self.assertEqual(f.accept(dict(pos_stream="11",pos_seq=30)),(True,None))
        self.assertEqual(f.accept(dict(pos_stream="11",pos_seq=30)),(False,"duplicate_report"))
        self.assertEqual(f.accept(dict(pos_stream="11",pos_seq=29)),(False,"duplicate_report"))
        self.assertEqual(f.accept(dict(pos_stream="11",pos_seq=36)),(True,"sequence_gap"))
        self.assertEqual(f.accept(dict(pos_stream="11",pos_seq=37)),(True,None))
        self.assertEqual(f.accept(dict(pos_stream="22",pos_seq=5)),(True,None))
        self.assertEqual(f.accept(dict(pos_stream="x",pos_seq=6)),(False,"invalid"))
        self.assertEqual(f.accept(dict(pos_stream="22",pos_seq=True)),(False,"invalid"))

    def test_format_counts_diagnostic_only(self):
        item=neo.TetraNeoModule()
        item.setMetaWriter(Writer());item.setDialFrequency(400000000);item._hold=0
        item._publish_position(gps.normalize_position(report(kind=12,protocol=41),family="TETRA"))
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps_diag"]["formats"],{"LIP":1})
        self.assertEqual(msg["gps_diag"]["counts"],{"valid_hidden":1})
        self.assertNotIn("position",msg)
        self.assertNotIn("detected",msg)
        item.setDialFrequency(410000000)
        item._hold=0
        item._publish("connected",[])
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps_diag"]["formats"],{})

    def test_registry_unavailable_never_implies_enabled(self):
        item=neo.DsdNeoModule()
        item.setMetaWriter(Writer());item.setDialFrequency(400000000);item._hold=0
        item._publish_position(gps.normalize_position(report()))
        msg=pickle.loads(item.metaWriter.q.get(timeout=1))
        self.assertEqual(msg["gps"],"registry_unavailable")
        self.assertNotIn("position",msg)

    def test_live_feed_dedup_and_gap(self):
        pos,diag=queue.Queue(),queue.Queue()
        t=meta.Telemetry(lambda *_:None,pos.put,profile="P25p1",publish_diagnostic=diag.put)
        server=socket.socket()
        server.bind(("127.0.0.1",t.port));server.listen(1);server.settimeout(3)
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
                        meta.send(c,report(kind=7,protocol=0,pos_stream="42",pos_seq=10))
                        meta.send(c,report(kind=7,protocol=0,pos_stream="42",pos_seq=10))
                        meta.send(c,report(kind=8,protocol=0,pos_stream="42",pos_seq=13))
                        meta.send(c,report(kind=7,protocol=35,pos_stream="42",pos_seq=14))
                        t.closed.wait(3)
            except Exception as e:
                errors.append(e)
        worker=threading.Thread(target=serve,daemon=True);worker.start()
        try:
            t.start(types.SimpleNamespace(poll=lambda:None))
            self.assertEqual(pos.get(timeout=3)["kind"],"Motorola APX")
            self.assertEqual(diag.get(timeout=3),"duplicate_report")
            self.assertEqual(diag.get(timeout=3),"sequence_gap")
            self.assertEqual(pos.get(timeout=3)["kind"],"L3Harris")
            self.assertEqual(diag.get(timeout=3),"phase_mismatch")
            self.assertTrue(pos.empty())
        finally:
            t.stop();worker.join(4);server.close()
        self.assertFalse(errors)
