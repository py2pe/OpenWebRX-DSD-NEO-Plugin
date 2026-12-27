# SPDX-License-Identifier: GPL-3.0-or-later
"""One decoder per primary chain. Linux little-endian PCM only."""
import logging
from array import array
import os
import subprocess
import socket
import sys
import threading
import pickle
import time
from csdr.module import AutoStartModule
from pycsdr.types import Format
from csdr.module.dsd_neo_config import BINARY, MAX_SESSIONS, OUTPUT_CHANNELS, ENABLE_METADATA, GPS_REGISTRY, P25P2_BINARY, NXDN_GAIN_DB, TETRA_BINARY
from csdr.module.dsd_neo_meta import Telemetry
from csdr.module.dsd_neo_registry import snapshot as registry_snapshot

LOG = logging.getLogger(__name__)
_LIMIT = threading.BoundedSemaphore(MAX_SESSIONS)


def available():
    return sys.byteorder == "little" and os.path.isfile(BINARY) and os.access(BINARY, os.X_OK)


def available_p25p2():
    return sys.byteorder == "little" and os.path.isfile(P25P2_BINARY) and os.access(P25P2_BINARY, os.X_OK)


def available_tetra():
    return sys.byteorder == "little" and os.path.isfile(TETRA_BINARY) and os.access(TETRA_BINARY, os.X_OK)


def p25p2_command(port):
    return [P25P2_BINARY,"--no-config","--frontend","none","-f2","-i",
            f"iqtcp:127.0.0.1:{port}:48000:cf32","-o","-","-V","3","-z","2"]


def command(slots):
    if slots not in (1, 2, 3):
        raise ValueError("invalid DMR slot mask")
    return [
        BINARY, "--no-config", "--frontend", "none", "-fs",
        "-i", "-", "-s", "48000", "-o", "-", "-V", str(slots), "-z", "2",
    ]


def p25_command():
    return [BINARY, "--no-config", "--frontend", "none", "-f1",
            "-i", "-", "-s", "48000", "-o", "-"]


class MonoPCM:
    """Align S16LE mono samples across arbitrary pipe reads."""
    def __init__(self):
        self.tail = b""

    def feed(self, data, mask=1):
        data = self.tail + data
        n = len(data) // 2 * 2
        self.tail = data[n:]
        return data[:n]


class NxdnPCM(MonoPCM):
    """Post-decode PCM gain only; protect S16 range without integer wrap."""
    def __init__(self, gain_db):
        super().__init__()
        if type(gain_db) is not int or gain_db not in (0, 3, 6, 9, 12):
            raise ValueError("invalid NXDN audio gain")
        self.gain = 10 ** (gain_db / 20)

    def feed(self, data, mask=1):
        data = super().feed(data, mask)
        if self.gain == 1 or not data:
            return data
        # Native signed short, Linux little-endian (checked by available()).
        samples = array("h")
        samples.frombytes(data)
        for i, value in enumerate(samples):
            samples[i] = max(-32768, min(32767, round(value * self.gain)))
        return samples.tobytes()


def decoder_env():
    # Never inherit decoder key/config/API environment settings.
    return {k: v for k, v in os.environ.items() if not k.startswith("DSD_")}


class StereoPCM:
    """S16LE interleaved LR. Preserve partial frames and independently mute channels."""
    def __init__(self):
        self.tail = b""

    def feed(self, data, mask=3):
        data = self.tail + data
        n = len(data) // 4 * 4
        self.tail = data[n:]
        data = data[:n]
        if mask == 3 or not data:
            return data
        out = bytearray(data)
        zeros = bytes(n // 4)
        if not (mask & 1):
            out[0::4] = zeros
            out[1::4] = zeros
        if not (mask & 2):
            out[2::4] = zeros
            out[3::4] = zeros
        return bytes(out)


def write_all(pipe, data):
    data = memoryview(data).cast("B")
    while data:
        n = pipe.write(data)
        if not n:
            raise BrokenPipeError("decoder stdin closed")
        data = data[n:]


class DsdNeoModule(AutoStartModule):
    gps_family = "DMR"
    profile = "DMR"
    def __init__(self, slots=3):
        self.slots = slots
        self.audio_mask = slots
        self.process = None
        self._lock = threading.RLock()
        self._threads = []
        self._started = False
        self._reserved = False
        self._stopped = threading.Event()
        self.metaWriter = None
        self._meta = None
        self._dial = None
        self._hold = 0
        self._gps_retuned = False
        self._gps_counts = {}
        self._gps_formats = {}
        self._gps_last = None
        self._meta_guard = threading.Lock()
        super().__init__()

    def setNeoSlotFilter(self, mask):
        if type(mask) is int and 0 <= mask <= 3:
            self.audio_mask = mask & self.slots

    def setMetaWriter(self, writer):
        self.metaWriter = writer

    def setDialFrequency(self, frequency):
        with self._meta_guard:
            if frequency != self._dial:
                if self._dial is not None:
                    self._gps_retuned = True
                self._gps_counts.clear()
                self._gps_formats.clear()
                self._gps_last = None
                self._dial = frequency
                self._hold = time.monotonic() + 1.0

    def _registry(self):
        return registry_snapshot(GPS_REGISTRY, self.gps_family)

    def _gps_state_locked(self, allowed, revision=None):
        if self._gps_retuned:
            return "retuned"
        if revision is None and self.gps_family in ("DMR","P25"):
            return "registry_unavailable"
        return "enabled" if any(freq == self._dial for _, freq in allowed) else "discovery"

    def _count_locked(self, reason):
        self._gps_counts[reason] = min(self._gps_counts.get(reason, 0) + 1, 1000000)
        self._gps_last = reason

    def _count_format_locked(self, position):
        kind=position.get("kind")
        if kind in ("LRRP","LOCN","Embedded GPS","USBD LIP","Motorola APX","L3Harris",
                    "NXDN GPS","DPRS","LIP"):
            self._gps_formats[kind]=min(self._gps_formats.get(kind,0)+1,1000000)

    def _base_locked(self, status, registry=None):
        revision, allowed = self._registry() if registry is None else registry
        return {"protocol": "DSD-NEO", "status": status,
                "frequency": self._dial, "mask": self.slots, "audio_mask": self.audio_mask,
                "gps": self._gps_state_locked(allowed, revision), "gps_revision": revision,
                "gps_diag": {"counts": dict(self._gps_counts), "formats":dict(self._gps_formats), "last": self._gps_last}}

    def _write_meta(self, payload):
        writer = self.metaWriter
        if self._stopped.is_set() or writer is None:
            return
        try:
            writer.write(pickle.dumps(payload))
        except (OSError, ValueError, BufferError):
            pass

    def _publish(self, status, slots):
        with self._meta_guard:
            if time.monotonic() < self._hold:
                slots = []
            slots = [s for s in slots if self.slots & (1 << (s["slot"] - 1))]
            payload = self._base_locked(status)
            payload["slots"] = slots
        self._write_meta(payload)

    def _gps_ready_locked(self):
        return (self._dial is not None and not self._gps_retuned
                and time.monotonic() >= self._hold)

    def _gps_slot(self, position):
        return position.get("slot")

    def _publish_diagnostic(self, reason):
        if reason not in ("unsupported", "other_family", "invalid", "identity_unverified",
                          "weak_check", "stale_fix", "not_live", "rx_expired", "fix_expired",
                          "protocol_mismatch", "phase_mismatch", "scope_mismatch", "sequence_gap", "duplicate_report"):
            return
        with self._meta_guard:
            if not self._gps_ready_locked():
                return
            self._count_locked(reason)
            payload = self._base_locked("connected")
            payload["event"] = "gps_diagnostic"
        self._write_meta(payload)

    def _publish_position(self, position):
        if self._stopped.is_set() or self.metaWriter is None:
            return
        with self._meta_guard:
            if not self._gps_ready_locked():
                return
            dial = self._dial
            if position.get("family") != self.gps_family:
                return
            slot = self._gps_slot(position)
            if position.get("freq") not in (0, dial) or position.get("identity_frequency") not in (None,0,dial):
                reason = "frequency_mismatch"
            elif slot is None or not (self.slots & (1 << (slot-1))):
                reason = "slot_unknown"
            else:
                reason = None
            if reason:
                self._count_locked(reason)
                payload = self._base_locked("connected")
                payload["event"] = "gps_diagnostic"
            else:
                self._count_format_locked(position)
                registry = self._registry()
                allowed = (position["source"], dial) in registry[1]
                self._count_locked("displayed" if allowed else "valid_hidden")
                payload = self._base_locked("connected", registry)
                payload.update(event="position" if allowed else "gps_detected", authorized=allowed)
                # DMR discovery retains its existing non-coordinate data.
                # P25 discovery is aggregate only unless provisioned.
                if allowed or self.gps_family == "DMR":
                    payload["detected"] = {"source": position["source"], "family": self.gps_family,
                                           "kind": position["kind"], "slot": slot}
                if allowed:
                    payload["position"] = dict(position, slot=slot)
        self._write_meta(payload)

    def getInputFormat(self):
        return Format.SHORT

    def getOutputFormat(self):
        return Format.COMPLEX_SHORT

    def _command(self):
        return command(self.slots)

    def _telemetry(self):
        return Telemetry(self._publish, self._publish_position, profile=self.profile,
                         publish_diagnostic=self._publish_diagnostic)

    def _pcm(self):
        return StereoPCM()

    def _available(self):
        return available()

    def start(self):
        with self._lock:
            if self._started or self._stopped.is_set():
                return
            self._started = True
            if not self._available() or not _LIMIT.acquire(blocking=False):
                LOG.warning("DSD-NEO unavailable or session limit reached; switch modes to retry")
                return
            self._reserved = True
            try:
                cmd = self._command()
                if ENABLE_METADATA and self.metaWriter is not None:
                    try:
                        self._meta = self._telemetry()
                        cmd += self._meta.args()
                    except OSError:
                        LOG.warning("DSD-NEO telemetry setup failed; audio only")
                proc = subprocess.Popen(
                    cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, bufsize=0, env=decoder_env(),
                )
                self.process = proc
                reader, writer = self.reader, self.writer
                reader.resume()
                for name, target, args in (
                    ("input", self._input, (proc, reader)),
                    ("audio", self._output, (proc, writer)),
                    ("stderr", self._stderr, (proc,)),
                    ("watch", self._watch, (proc, reader)),
                ):
                    thread = threading.Thread(target=target, args=args,
                                              name="dsd-neo-" + name, daemon=True)
                    self._threads.append(thread)
                    thread.start()
                if self._meta is not None:
                    self._meta.start(proc)
                LOG.info("DSD-NEO started pid=%s slots=%s", proc.pid, self.slots)
            except Exception:
                LOG.exception("DSD-NEO startup failed")
                self._finish()
                if self._meta is not None:
                    self._meta.stop()
                    self._meta = None

    def _input(self, proc, reader):
        try:
            while not self._stopped.is_set():
                data = reader.read()
                if data is None or len(data) == 0:
                    break
                write_all(proc.stdin, data)
        except (OSError, ValueError, BufferError):
            pass
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

    def _output(self, proc, writer):
        pcm = self._pcm()
        try:
            while not self._stopped.is_set():
                data = proc.stdout.read(4096)
                if not data:
                    break
                out = pcm.feed(data, self.audio_mask)
                if out:
                    writer.write(out)
        except (OSError, ValueError, BufferError):
            pass
        finally:
            # A closed consumer must not leave the decoder running.
            if not self._stopped.is_set():
                self._terminate(proc)

    def _stderr(self, proc):
        # Drain bounded chunks without exposing call IDs, payloads or keys to logs.
        try:
            while proc.stderr.read(4096):
                pass
        except (OSError, ValueError):
            pass

    def _watch(self, proc, reader):
        status = proc.wait()
        with self._lock:
            self._release()
            # A decoder can exit before the browser disconnects. Detach the
            # telemetry exactly once, also when stop() races with this watcher.
            meta, self._meta = self._meta, None
        if meta is not None:
            meta.stop()
        try:
            reader.stop()
        except (OSError, ValueError):
            pass
        if not self._stopped.is_set():
            LOG.warning("DSD-NEO pid=%s ended, status=%s", proc.pid, status)

    @staticmethod
    def _terminate(proc):
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
        except ProcessLookupError:
            pass

    def _release(self):
        if self._reserved:
            self._reserved = False
            _LIMIT.release()

    def _finish(self):
        self._stopped.set()
        reader = self.reader
        if reader is not None:
            try:
                reader.stop()
            except (OSError, ValueError):
                pass
        self._terminate(self.process)
        self._release()

    def stop(self):
        with self._lock:
            self._finish()
            proc = self.process
            self.process = None
            threads = list(self._threads)
            meta = self._meta
            self._meta = None
        if meta is not None:
            meta.stop()
        for thread in threads:
            if thread is not threading.current_thread():
                thread.join(timeout=0.5)
        if proc is not None:
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                try:
                    pipe.close()
                except (OSError, ValueError):
                    pass
        alive = [t.name for t in threads if t.is_alive()]
        if alive:
            LOG.warning("DSD-NEO worker teardown pending: %s", alive)
        super().stop()


class P25NeoModule(DsdNeoModule):
    """Phase 1 only. Mono PCM, shared session limit, independent metadata."""
    def __init__(self):
        super().__init__(1)

    def _command(self):
        return p25_command()

    gps_family = "P25"
    profile = "P25p1"

    def _gps_slot(self, position):
        # P25 Phase 1 is FDMA: zero-based API slot zero is its only path.
        return 1 if position.get("raw_slot") == 0 else None

    def _pcm(self):
        return MonoPCM()

    def getOutputFormat(self):
        return Format.SHORT

    def _base_locked(self, status, registry=None):
        payload = super()._base_locked(status, registry)
        payload["protocol"] = "DSD-NEO-P25"
        payload["profile"] = self.profile
        return payload


class NxdnNeoModule(P25NeoModule):
    """FDMA NXDN48/96 audio and call metadata; position diagnostics only."""
    gps_family = "NXDN"

    def __init__(self, rate):
        if rate not in (48, 96):
            raise ValueError("invalid NXDN profile")
        self.profile = "NXDN" + str(rate)
        self.flag = "-fi" if rate == 48 else "-fn"
        super().__init__()

    def _command(self):
        return [BINARY, "--no-config", "--frontend", "none", self.flag,
                "-i", "-", "-s", "48000", "-o", "-"]

    def _pcm(self):
        return NxdnPCM(NXDN_GAIN_DB)

    def _base_locked(self, status, registry=None):
        payload = super()._base_locked(status, registry)
        payload["protocol"] = "DSD-NEO-NXDN"
        return payload

    def _publish_position(self, position):
        # No coordinates or sender identity leave this diagnostic adapter.
        with self._meta_guard:
            if not self._gps_ready_locked() or position.get("family") != "NXDN":
                return
            if position.get("freq") not in (0, self._dial):
                reason = "frequency_mismatch"
            else:
                reason = "valid_hidden"
            self._count_locked(reason)
            if reason=="valid_hidden": self._count_format_locked(position)
            payload = self._base_locked("connected")
            payload["event"] = "gps_diagnostic"
        self._write_meta(payload)


class YsfNeoModule(P25NeoModule):
    """Conventional System Fusion, mono PCM, read-only call telemetry."""
    profile = "YSF"
    gps_family = "YSF"

    def _command(self):
        return [BINARY, "--no-config", "--frontend", "none", "-fy",
                "-i", "-", "-s", "48000", "-o", "-"]

    def _telemetry(self):
        return Telemetry(self._publish, profile=self.profile)

    def _base_locked(self, status, registry=None):
        # Only call metadata; no GPS registry or coordinates for YSF.
        return {"protocol": "DSD-NEO-YSF", "profile": self.profile,
                "status": status, "frequency": self._dial}


class DstarNeoModule(P25NeoModule):
    """Conventional D-STAR. Mono audio and aggregate D-PRS diagnostics."""
    profile = "DSTAR"
    gps_family = "DSTAR"

    def _command(self):
        return [BINARY, "--no-config", "--frontend", "none", "-fd",
                "-i", "-", "-s", "48000", "-o", "-"]

    def _base_locked(self, status, registry=None):
        # The numeric DMR/P25 registry cannot authorize callsign positions.
        payload = super()._base_locked(status, (None, ()))
        payload["protocol"] = "DSD-NEO-DSTAR"
        return payload

    def _publish_position(self, position):
        # Publish counts only, never coordinates, position identity or raw data.
        with self._meta_guard:
            if not self._gps_ready_locked() or position.get("family") != "DSTAR":
                return
            reason = "valid_hidden" if position.get("freq") in (0, self._dial) else "frequency_mismatch"
            self._count_locked(reason)
            if reason=="valid_hidden": self._count_format_locked(position)
            payload = self._base_locked("connected")
            payload["event"] = "gps_diagnostic"
        self._write_meta(payload)


class DpmrNeoModule(P25NeoModule):
    """Conventional dPMR, mono 8 kHz and isolated call telemetry."""
    profile = "dPMR"

    def _command(self):
        return [BINARY, "--no-config", "--frontend", "none", "-fm",
                "-i", "-", "-s", "48000", "-o", "-"]

    def _telemetry(self):
        # No position subscription: no verified dPMR position API schema.
        return Telemetry(self._publish, profile=self.profile)

    def _base_locked(self, status, registry=None):
        return {"protocol": "DSD-NEO-DPMR", "profile": self.profile,
                "status": status, "frequency": self._dial}

    def _publish(self, status, slots):
        with self._meta_guard:
            if self._gps_retuned:
                status, slots = "retuned", []
            elif time.monotonic() < self._hold:
                slots = []
            payload = self._base_locked(status)
            payload["slots"] = [s for s in slots if s.get("slot") == 1]
        self._write_meta(payload)

    def setDialFrequency(self, frequency):
        super().setDialFrequency(frequency)
        # PCM keeps playing; the previous call must not be relabelled on a new frequency.
        if self._gps_retuned:
            self._publish("retuned", [])


class P25P2NeoModule(DsdNeoModule):
    """One local, fixed-channel IQ stream per receiver session; no trunk following."""
    gps_family = "P25"
    profile = "P25p2"

    def __init__(self):
        self._iq_listener = None
        self._iq_socket = None
        super().__init__(3)

    def _available(self):
        return available_p25p2()

    def getInputFormat(self):
        return Format.COMPLEX_FLOAT

    def _command(self):
        server = socket.socket()
        try:
            server.bind(("127.0.0.1", 0))
            server.listen(1)
            server.settimeout(.25)
            self._iq_listener = server
            return p25p2_command(server.getsockname()[1])
        except BaseException:
            server.close()
            raise

    def _gps_slot(self, position):
        slot = position.get("raw_slot")
        return slot + 1 if slot in (0,1) else None

    def _base_locked(self, status, registry=None):
        payload = super()._base_locked(status, registry)
        payload.update(protocol="DSD-NEO-P25", profile=self.profile)
        return payload

    def _input(self, proc, reader):
        server = self._iq_listener
        conn = None
        try:
            deadline = time.monotonic()+12
            while not self._stopped.is_set() and proc.poll() is None and time.monotonic()<deadline:
                try:
                    conn, _ = server.accept()
                    break
                except socket.timeout:
                    pass
            if conn is None:
                raise OSError("P25p2 IQ connection unavailable")
            self._iq_socket = conn
            conn.settimeout(2)
            while not self._stopped.is_set():
                data=reader.read()
                if data is None or len(data)==0:
                    break
                conn.sendall(memoryview(data).cast("B"))
        except (OSError, ValueError, BufferError):
            pass
        finally:
            if conn is not None:
                conn.close()
            if server is not None:
                server.close()
            if not self._stopped.is_set():
                self._terminate(proc)

    def _finish(self):
        self._stopped.set()
        for sock in (self._iq_socket,self._iq_listener):
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                sock.close()
        super()._finish()

class TetraNeoModule(P25P2NeoModule):
    """Fixed-frequency TETRA downlink; one mono decoded call, not four audio paths."""
    profile = "TETRA"
    gps_family = "TETRA"

    def __init__(self):
        self._iq_listener = None
        self._iq_socket = None
        self._iq_frequency = None
        self._retuned = threading.Event()
        DsdNeoModule.__init__(self, 1)

    def _available(self):
        return available_tetra()

    def _telemetry(self):
        return Telemetry(self._publish, self._publish_position, profile=self.profile,
                         publish_diagnostic=self._publish_diagnostic,
                         publish_tetra=self._publish_tetra)

    def _publish_tetra(self, event, data):
        with self._meta_guard:
            if self._retuned.is_set() or time.monotonic() < self._hold:
                return
            payload = self._base_locked("connected")
            payload["event"] = event
            payload["tetra"] = data
        self._write_meta(payload)

    def _command(self):
        with self._meta_guard:
            freq = self._dial
            if type(freq) not in (int, float) or not 1 <= freq <= 6000000000 or int(freq) != freq:
                raise ValueError("TETRA requires a known fixed dial frequency")
            freq = int(freq)
            self._iq_frequency = freq
            self._gps_retuned = False
        server = socket.socket()
        try:
            server.bind(("127.0.0.1",0))
            server.listen(1)
            server.settimeout(.25)
            self._iq_listener = server
            return [TETRA_BINARY,"--no-config","--frontend","none","-fT","-i",
                    f"iqtcp:127.0.0.1:{server.getsockname()[1]}:72000:cf32:{freq}","-o","-"]
        except BaseException:
            server.close()
            raise

    def setDialFrequency(self, frequency):
        super().setDialFrequency(frequency)
        with self._meta_guard:
            if self._iq_frequency is None or frequency == self._iq_frequency:
                return
            self._retuned.set()
        # Stop the old frequency session; never attribute a call to the new dial.
        proc = self.process
        if proc is not None:
            try:
                proc.terminate()
            except OSError:
                pass
        self._publish("retuned", [])

    def _input(self, proc, reader):
        if self._retuned.is_set():
            if self._iq_listener is not None:
                self._iq_listener.close()
            self._terminate(proc)
            return
        super()._input(proc, reader)

    def _pcm(self):
        return MonoPCM()

    def getOutputFormat(self):
        return Format.SHORT

    def _base_locked(self, status, registry=None):
        payload = DsdNeoModule._base_locked(self, status, (None, ()))
        payload.update(protocol="DSD-NEO-TETRA", profile=self.profile)
        return payload

    def _publish(self, status, slots):
        with self._meta_guard:
            if self._retuned.is_set():
                status, slots = "retuned", []
            elif time.monotonic() < self._hold:
                slots = []
            payload = self._base_locked(status)
            payload["slots"] = [s for s in slots if s.get("slot") == 1]
        self._write_meta(payload)

    def _publish_position(self, position):
        with self._meta_guard:
            if not self._gps_ready_locked() or position.get("family") != "TETRA":
                return
            reason = "valid_hidden" if position.get("freq") in (0, self._dial) else "frequency_mismatch"
            self._count_locked(reason)
            if reason=="valid_hidden": self._count_format_locked(position)
            payload = self._base_locked("connected")
            payload["event"] = "gps_diagnostic"
        self._write_meta(payload)
