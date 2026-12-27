# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded, read-only protocol diagnosis. No audio, GPS, IDs or retuning."""
import logging
import os
import secrets
import queue
import socket
import subprocess
import threading
import time

from csdr.module import AutoStartModule
from csdr.module.dsd_neo import DsdNeoModule, _LIMIT, available_tetra, decoder_env
from csdr.module.dsd_neo_config import CONTROL_BINARY, ENABLE_METADATA
from csdr.module.dsd_neo_control import ControlEvidence
from csdr.module.dsd_neo_meta import Telemetry
from pycsdr.types import Format

LOG = logging.getLogger(__name__)
STAGES = (("auto", "-fa", 15), ("tetra", "-fT", 8))
SYNC = {0:"P25 P1",1:"P25 P1",6:"D-STAR",7:"D-STAR",18:"D-STAR",19:"D-STAR",
        10:"DMR",11:"DMR",12:"DMR",13:"DMR",32:"DMR",33:"DMR",34:"DMR",
        **{n:"dPMR" for n in range(20,28)},28:"NXDN",29:"NXDN",
        30:"YSF",31:"YSF",35:"P25 P2",36:"P25 P2",
        **{n:"TETRA" for n in range(41,45)}}
LABELS = {"DMR":"DMR","P25p1":"P25 P1","P25p2":"P25 P2","NXDN":"NXDN",
          "dPMR":"dPMR","D-STAR":"D-STAR","YSF":"YSF","TETRA":"TETRA"}


def available_detect():
    return ENABLE_METADATA and available_tetra() and os.path.isfile(CONTROL_BINARY) and os.access(CONTROL_BINARY, os.X_OK)


class Evidence:
    """Fresh decoder per stage; snapshots are not independent frames."""
    def __init__(self, stage, results):
        self.stage, self.results = stage, results
        self.sync = None
        self.active = set()
        self.health = {}
        self.rate = None

    def record(self, protocol, level):
        if not protocol or (protocol == "TETRA") != (self.stage == "tetra"):
            return
        if protocol == "NXDN" and self.rate in (2400,4800):
            # Rate is decoder profile, not proof of the precise air interface.
            variant = "48" if self.rate == 2400 else "96"
        else:
            variant = None
        old = self.results.get(protocol, {})
        self.results[protocol] = dict(protocol=protocol, level=max(level, old.get("level",0)),
                                      variant=variant or old.get("variant"))

    def consume(self, msg):
        kind = msg.get("type")
        if kind == "system":
            sync = msg.get("synctype")
            self.sync = SYNC.get(sync) if type(sync) is int else None
            self.record(self.sync, 1)
            if self.sync in self.active:
                self.record(self.sync, 2)
            t = msg.get("owrx_tetra")
            if (self.stage == "tetra" and self.sync == "TETRA" and isinstance(t,dict)
                and t.get("schema") == 2 and type(t.get("mode")) is int and 1 <= t["mode"] <= 7):
                self.record("TETRA", 3)
        elif kind == "call":
            slots = msg.get("slots")
            self.active = set()
            if isinstance(slots,list):
                for s in slots[:4]:
                    if isinstance(s,dict) and s.get("state") == 2 and isinstance(s.get("protocol_label"),str):
                        self.active.add(LABELS.get(s["protocol_label"]))
            if self.sync and self.sync in self.active:
                self.record(self.sync, 2)
        elif kind == "metrics":
            self.rate = msg.get("symbol_rate_hz") if msg.get("stream_active") is True else None
            if self.sync == "NXDN":
                self.record("NXDN", 1)
            h = msg.get("decode_health")
            if not isinstance(h,dict):
                return
            for k,p in (("p25p1_fec_ok","P25 P1"),("p25p2_facch_ok","P25 P2"),
                        ("p25p2_sacch_ok","P25 P2")):
                v=h.get(k)
                if type(v) is int and 0 <= v <= 2**64-1:
                    if k in self.health and v > self.health[k] and self.sync == p:
                        self.record(p,3)
                    self.health[k]=v


class DetectNeoModule(DsdNeoModule):
    """One IQ subprocess at a time; reader and probe have independent lifetimes."""
    def __init__(self):
        self._queue = queue.Queue(maxsize=12)
        self._generation = 0
        self._session = secrets.token_hex(8)
        self._results = {}
        self._phase = "auto"
        self._status = "starting"
        self._token = None
        self._control = None
        self._overflow = threading.Event()
        super().__init__(1)

    def getInputFormat(self):
        return Format.COMPLEX_FLOAT

    def getOutputFormat(self):
        return Format.SHORT

    def setDialFrequency(self, frequency):
        with self._meta_guard:
            if frequency != self._dial:
                self._dial = frequency
                self._generation += 1
                self._hold = time.monotonic()+1
                self._results.clear()
                self._control = None
                self._token = None
                self._status = "starting"

    def _snapshot(self):
        with self._meta_guard:
            data=dict(protocol="DSD-NEO-DETECT", frequency=self._dial, session=self._session, generation=self._generation, status=self._status,
                      phase=self._phase, results=[dict(v) for v in self._results.values()],
                      control=self._control.snapshot() if self._control and self._status=="connected" else None)
        self._write_meta(data)

    def start(self):
        with self._lock:
            if self._started or self._stopped.is_set():
                return
            self._started=True
            reader, writer = self.reader, self.writer
            if not available_detect() or not _LIMIT.acquire(blocking=False):
                self._status="unavailable"
                self._snapshot()
                return
            self._reserved=True
            try:
                reader.resume()
                for name,target,args in (("detect-input",self._read,(reader,writer)),
                                         ("detect-probe",self._run,())):
                    t=threading.Thread(target=target,args=args,name=name,daemon=True)
                    self._threads.append(t)
                    t.start()
            except Exception:
                self._stopped.set()
                reader.stop()
                self._release()
                LOG.exception("AUTO DETECT startup failed")

    def _read(self, reader, writer):
        remainder=0
        try:
            while not self._stopped.is_set():
                with self._meta_guard:
                    generation=self._generation
                data=reader.read()
                if data is None or len(data)==0:
                    break
                raw=bytes(memoryview(data).cast("B"))
                if len(raw)%8 or len(raw)>4*1024*1024:
                    self._overflow.set()
                    continue
                samples,remainder=divmod(remainder+len(raw)//8,9)
                if samples:
                    writer.write(bytes(samples*2))
                try:
                    self._queue.put_nowait((generation,raw))
                except queue.Full:
                    self._overflow.set()
        except (OSError,ValueError,BufferError,queue.Empty):
            pass
        finally:
            self._stopped.set()

    def _current(self,generation):
        with self._meta_guard:
            return not self._stopped.is_set() and generation==self._generation

    def _drain(self):
        while True:
            try: self._queue.get_nowait()
            except queue.Empty: return

    def _probe(self, phase, flag, seconds, freq, generation):
        token=object()
        with self._meta_guard:
            if generation != self._generation:
                return
            self._phase,self._status,self._token=phase,"starting",token
            evidence=Evidence(phase,self._results)
            control=ControlEvidence(freq)
            self._control=control
            # Copy previous stage evidence; never share mutable state across generations.
            evidence.results={k:dict(v) for k,v in self._results.items()}
        def status(s,_):
            with self._meta_guard:
                if self._token is token:
                    self._status=s
                    if s!="connected": control.clear()
        def consume(msg):
            with self._meta_guard:
                if self._token is token and not self._overflow.is_set():
                    evidence.consume(msg)
                    if msg.get("type")=="system":
                        control.consume(msg,evidence.sync if (evidence.sync=="TETRA")==(phase=="tetra") else None)
                        c=control.snapshot()
                        if c and c["role"]=="control": evidence.record(c["protocol"],3)
                    self._results.update({k:dict(v) for k,v in evidence.results.items()})
        proc=meta=conn=None
        self._drain()
        self._overflow.clear()
        try:
            with socket.socket() as server:
                server.bind(("127.0.0.1",0))
                server.listen(1)
                server.settimeout(.2)
                meta=Telemetry(status,profile="AUTO",publish_detect=consume)
                cmd=[CONTROL_BINARY,"--no-config","--frontend","none",flag,"-i",
                     f"iqtcp:127.0.0.1:{server.getsockname()[1]}:72000:cf32:{freq}","-o","-"]+meta.args()
                proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL,env=decoder_env())
                meta.start(proc)
                LOG.info("AUTO DETECT phase=%s pid=%s",phase,proc.pid)
                deadline=time.monotonic()+8
                while self._current(generation) and proc.poll() is None and time.monotonic()<deadline:
                    self._snapshot()
                    try:
                        conn,_=server.accept()
                        break
                    except socket.timeout:
                        pass
                if conn is None:
                    raise OSError("IQ connection unavailable")
                conn.settimeout(.5)
                # Ignore samples queued before the decoder was ready.
                self._drain()
                self._overflow.clear()
                deadline=time.monotonic()+seconds
                next_tick=0
                while self._current(generation) and proc.poll() is None:
                    with self._meta_guard:
                        c=control.snapshot()
                        locked=c is not None and c["role"]=="control" and self._status=="connected"
                    if time.monotonic()>=deadline and not locked: break
                    if self._overflow.is_set():
                        raise OSError("IQ queue saturated")
                    now=time.monotonic()
                    if now>=next_tick:
                        self._snapshot()
                        next_tick=now+.5
                    try: gen,raw=self._queue.get(timeout=.1)
                    except queue.Empty: continue
                    if gen==generation:
                        conn.sendall(raw)
                if proc.poll() is not None and self._current(generation):
                    raise OSError("decoder exited")
        except (OSError,ValueError,BufferError,subprocess.SubprocessError):
            with self._meta_guard:
                if self._token is token:
                    self._status="probe_error"
                    self._control=None
            self._snapshot()
            self._stopped.wait(.5)
        finally:
            with self._meta_guard:
                if self._token is token:
                    self._token=None
                    self._control=None
            if conn is not None: conn.close()
            if meta is not None: meta.stop()
            self._terminate(proc)

    def _run(self):
        index=0
        previous=None
        try:
            while not self._stopped.is_set():
                with self._meta_guard:
                    generation,freq,hold=self._generation,self._dial,self._hold
                if type(freq) not in (int,float) or not 1<=freq<=6000000000 or int(freq)!=freq or time.monotonic()<hold:
                    self._drain()
                    self._stopped.wait(.1)
                    continue
                if generation!=previous:
                    index=0
                    previous=generation
                self._probe(*STAGES[index],int(freq),generation)
                index=(index+1)%len(STAGES)
        finally:
            self._stopped.set()
            try: self.reader.stop()
            except (AttributeError,OSError,ValueError): pass
            with self._lock:
                self._release()

    def stop(self):
        self._stopped.set()
        with self._meta_guard:
            self._token=None
            self._control=None
        if self.reader is not None:
            self.reader.stop()
        for t in self._threads:
            if t is not threading.current_thread():
                t.join(timeout=6)
        # Probe worker owns semaphore until the subprocess has actually exited.
        AutoStartModule.stop(self)
