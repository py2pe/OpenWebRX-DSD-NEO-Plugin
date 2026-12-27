# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only loopback NDJSON client for one DSD-NEO decoder."""
import json
import logging
import math
import os
import secrets
import socket
import tempfile
import threading
import time
from csdr.module.dsd_neo_gps import normalize_position, classify_position, PositionFeed

LOG = logging.getLogger(__name__)
LIMIT = 262144


def integer(value, low, high):
    if type(value) is int and low <= value <= high:
        return value
    return None


def call_text(value):
    """Display strings only; reject control characters and oversized input."""
    if not isinstance(value, str) or len(value) > 128 or any(not c.isprintable() for c in value):
        return None
    return value.strip() or None


def normalize_call(message, profile="DMR"):
    """Copy only explicit call fields for the selected protocol; UI slots 1/2."""
    if not isinstance(message, dict) or message.get("type") != "call":
        return None
    slots = message.get("slots")
    if not isinstance(slots, list):
        return None
    if profile not in ("DMR", "P25p1", "P25p2", "NXDN48", "NXDN96", "YSF", "DSTAR", "TETRA", "dPMR"):
        return None
    count = 1 if profile in ("P25p1", "NXDN48", "NXDN96", "YSF", "DSTAR", "TETRA", "dPMR") else 2
    label = "NXDN" if profile.startswith("NXDN") else "D-STAR" if profile == "DSTAR" else profile
    result = [{"slot": i + 1, "active": False} for i in range(count)]
    for item in slots:
        if not isinstance(item, dict):
            continue
        slot = integer(item.get("slot"), 0, count - 1)
        if slot is None or item.get("protocol_label") != label or item.get("state") != 2:
            continue
        if profile in ("YSF", "DSTAR"):
            result[slot] = {
                "slot": slot + 1, "active": True,
                "source_text": call_text(item.get("src_text")),
                "target_text": call_text(item.get("tg_text")),
                "service": call_text(item.get("service_label")),
                "kind": integer(item.get("kind"), 0, 4),
                "elapsed": integer(item.get("elapsed_ms"), 0, 86400000),
            }
            continue
        if profile == "dPMR":
            # API slot 0. Dial strings and OTA identities are not interchangeable.
            # receive_kind/receive_value do not carry dPMR colour code in this commit.
            result[slot] = {
                "slot": slot + 1, "active": True,
                "source_text": call_text(item.get("src_text")),
                "target_text": call_text(item.get("tg_text")),
                "source": integer(item.get("src_id"), 1, 16777215),
                "target": integer(item.get("tg_id"), 1, 16777215),
                "kind": integer(item.get("kind"), 0, 4),
                "encrypted": item.get("enc") if type(item.get("enc")) is bool else None,
                "emergency": item.get("emergency") if type(item.get("emergency")) is bool else None,
                "elapsed": integer(item.get("elapsed_ms"), 0, 86400000),
            }
            continue
        if profile == "TETRA":
            result[slot] = {
                "slot": slot + 1, "active": True,
                "source": integer(item.get("src_id"), 1, 16777215),
                "target": integer(item.get("tg_id"), 1, 16777215),
                "kind": integer(item.get("kind"), 0, 4),
                "encrypted": item.get("enc") if type(item.get("enc")) is bool else None,
                "elapsed": integer(item.get("elapsed_ms"), 0, 86400000),
            }
            continue
        kind, high, field = (1, 15, "cc") if profile == "DMR" else (2, 63, "ran") if profile.startswith("NXDN") else (3, 4095, "nac")
        code = (integer(item.get("receive_value"), 0, high)
                if item.get("receive_kind") == kind and item.get("receive_known") is True else None)
        result[slot] = {
            "slot": slot + 1, "active": True,
            "source": integer(item.get("src_id"), 1, 16777215),
            "target": integer(item.get("tg_id"), 1, 16777215),
            field: code, "kind": integer(item.get("kind"), 0, 4),
            "encrypted": item.get("enc") if type(item.get("enc")) is bool else None,
            "elapsed": integer(item.get("elapsed_ms"), 0, 86400000),
        }
    return result


def normalize_tetra_system(message):
    """Only explicitly exported fields; no GPS, keys, raw text or inferred slots."""
    if not isinstance(message,dict) or message.get("type")!="system":
        return None
    data=message.get("owrx_tetra")
    if not isinstance(data,dict) or type(data.get("schema")) is not int or data["schema"]!=2:
        return None
    bounds={"generation":4294967295,"mode":7,"mcc":1023,"mnc":16383,"cc":63,"la":16383,"carrier":4095,
            "control_hz":6000000000,"uplink_hz":6000000000,"band":15,"duplex_code":7,"reverse":1,"cell_load":3,"air_enc":2,"aie":2,"ksg_mask":65535,"codec_frames":4294967295,
            "codec_errors":4294967295,"aach_count":4294967295,"tn":4,"fn":18,"mn":60,"hf":65535}
    out={k:integer(data.get(k),0,v) for k,v in bounds.items()}
    out["schema"]=2
    # Optional CA announcement; do not use local clock to fabricate a year.
    out["neighbors"]=None
    out["network_utc_seconds"]=None
    out["network_offset_seconds"]=None
    if out["mode"]==1:
        raw=integer(data.get("network_time_raw"),0,(1<<48)-1)
        if raw is not None:
            ticks=raw>>24
            local=raw&0xffffff
            magnitude=local&0x7fffff
            if ticks<0xf142ff:
                out["network_utc_seconds"]=ticks*2
                if magnitude<=43200 and not (local==0x800000):
                    out["network_offset_seconds"]=(-1 if local&0x800000 else 1)*magnitude*2
        neighbors=data.get("neighbors")
        if isinstance(neighbors,list) and len(neighbors)<=7:
            cleaned=[]
            for item in neighbors:
                if not isinstance(item,dict): continue
                cell=integer(item.get("cell"),1,31)
                carrier=integer(item.get("carrier"),0,4095)
                if cell is None or carrier is None: continue
                cleaned.append({"cell":cell,"carrier":carrier,"dl_hz":integer(item.get("dl_hz"),1,6000000000)})
            out["neighbors"]=cleaned
    else:
        for k in ("uplink_hz","band","duplex_code","reverse","cell_load"):
            out[k]=None
    slots=data.get("timeslots")
    out["timeslots"]=[{"tn":i,"usage":0} for i in range(1,5)]
    if out["mode"]!=1 or not isinstance(slots,list):
        return out
    seen=set()
    for item in slots:
        if not isinstance(item,dict): continue
        tn=integer(item.get("tn"),1,4)
        usage=integer(item.get("usage"),0,5)
        if tn is None or usage is None: continue
        if tn in seen:
            out["timeslots"][tn-1]={"tn":tn,"usage":0}
            continue
        seen.add(tn)
        record={"tn":tn,"usage":usage}
        if usage==5:
            record.update(marker=integer(item.get("marker"),4,63),
                          cid=integer(item.get("cid"),0,16383),
                          source=integer(item.get("source"),1,16777215),
                          target=integer(item.get("target"),1,16777215))
        out["timeslots"][tn-1]=record
    return out


def normalize_tetra_metrics(message):
    if not isinstance(message,dict) or message.get("type")!="metrics": return None
    def number(key, limit):
        v=message.get(key)
        return float(v) if type(v) in (int,float) and -limit<=v<=limit and math.isfinite(v) else None
    return {"snr_db":number("snr_db",100),"cfo_hz":number("cfo_hz",100000)}


def send(sock, obj):
    sock.sendall(json.dumps(obj, separators=(",", ":")).encode() + b"\n")


def receive(stream):
    raw = stream.readline(LIMIT + 2)
    if not raw or len(raw) > LIMIT + 1 or not raw.endswith(b"\n"):
        raise OSError("invalid/closed telemetry stream")
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("invalid message type")
    return obj


class Telemetry:
    def __init__(self, publish, publish_position=None, profile="DMR", publish_diagnostic=None, publish_tetra=None, publish_detect=None):
        self.profile = profile
        self.publish = publish
        self.publish_position = publish_position
        self.publish_diagnostic = publish_diagnostic
        self.publish_tetra = publish_tetra
        self.publish_detect = publish_detect
        self._position_feed = PositionFeed()
        self.closed = threading.Event()
        self.thread = None
        self.sock = None
        self._lock = threading.Lock()
        self.tmp = tempfile.TemporaryDirectory(prefix="owrx-dsdneo-")
        try:
            self.token = secrets.token_hex(32)
            self.token_file = os.path.join(self.tmp.name, "token")
            fd = os.open(self.token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(self.token + "\n")
            # Let the OS choose a loopback port. There is a close-to-bind race;
            # token authentication prevents connecting to another decoder on collision.
            with socket.socket() as reserv:
                reserv.bind(("127.0.0.1", 0))
                self.port = reserv.getsockname()[1]
        except BaseException:
            self.tmp.cleanup()
            raise

    def args(self):
        return ["--api", str(self.port), "--api-bind", "127.0.0.1",
                "--api-token-file", self.token_file]

    def start(self, proc):
        self.thread = threading.Thread(target=self.run, args=(proc,),
                                       name="dsd-neo-telemetry", daemon=True)
        self.thread.start()

    def run(self, proc):
        connected = False
        delay = .15
        deadline = time.monotonic() + 8
        while not self.closed.is_set() and proc.poll() is None:
            if not connected and time.monotonic() > deadline:
                LOG.warning("DSD-NEO telemetry unavailable; audio is independent")
                self.publish("unavailable", [])
                break
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=1) as sock:
                    with self._lock:
                        if self.closed.is_set():
                            return
                        self.sock = sock
                    sock.settimeout(3)
                    with sock.makefile("rb") as stream:
                        hello = receive(stream)
                        if hello.get("type") != "welcome" or hello.get("auth_required") is not True:
                            raise ValueError("unexpected or unauthenticated API")
                        send(sock, {"id": 1, "cmd": "auth", "params": {"token": self.token}})
                        response = receive(stream)
                        if response.get("id") != 1 or response.get("ok") is not True:
                            raise ValueError("authentication refused")
                        topics = ["call", "positions"] if self.publish_position else ["call"]
                        if self.publish_detect is not None:
                            topics += ["system", "metrics"]
                        if self.publish_tetra is not None and self.profile == "TETRA":
                            topics += ["system", "metrics"]
                        send(sock, {"id": 2, "cmd": "subscribe", "params": {"topics": topics}})
                        # The API may interleave a call message and the subscribe acknowledgment.
                        acknowledged = False
                        while not self.closed.is_set() and proc.poll() is None:
                            msg = receive(stream)
                            if msg.get("id") == 2:
                                if msg.get("ok") is not True:
                                    raise ValueError("subscription refused")
                                acknowledged = True
                                connected = True
                                delay = .15
                                self.publish("connected", [])
                                LOG.info("DSD-NEO telemetry connected")
                            elif acknowledged:
                                if self.publish_detect is not None:
                                    if msg.get("type") in ("call", "system", "metrics"):
                                        self.publish_detect(msg)
                                    continue
                                if self.publish_tetra is not None and self.profile == "TETRA":
                                    if msg.get("type") == "system":
                                        system = normalize_tetra_system(msg)
                                        if system is not None: self.publish_tetra("tetra_system", system)
                                        continue
                                    if msg.get("type") == "metrics":
                                        metrics = normalize_tetra_metrics(msg)
                                        if metrics is not None: self.publish_tetra("tetra_metrics", metrics)
                                        continue
                                data = normalize_call(msg, self.profile)
                                if data is not None:
                                    self.publish("connected", data)
                                elif self.publish_position is not None:
                                    family = "TETRA" if self.profile == "TETRA" else "DSTAR" if self.profile == "DSTAR" else "NXDN" if self.profile.startswith("NXDN") else "P25" if self.profile in ("P25p1", "P25p2") else "DMR"
                                    if msg.get("type") == "position":
                                        accepted, feed_reason = self._position_feed.accept(msg)
                                        if feed_reason and self.publish_diagnostic is not None:
                                            self.publish_diagnostic(feed_reason)
                                        if not accepted:
                                            continue
                                    position, reason = classify_position(msg, family=family, profile=self.profile)
                                    if position is not None:
                                        self.publish_position(position)
                                    elif reason is not None and self.publish_diagnostic is not None:
                                        self.publish_diagnostic(reason)
            except (OSError, ValueError, UnicodeError, RecursionError):
                if not self.closed.is_set():
                    if connected:
                        self.publish("reconnecting", [])
                        deadline = time.monotonic() + 8
                    connected = False
                    self.closed.wait(delay)
                    delay = min(delay * 2, 1)
            finally:
                with self._lock:
                    self.sock = None

    def stop(self):
        self.closed.set()
        with self._lock:
            if self.sock is not None:
                try:
                    self.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=1.5)
        self.tmp.cleanup()
