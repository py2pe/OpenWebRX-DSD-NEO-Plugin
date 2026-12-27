# SPDX-License-Identifier: GPL-3.0-or-later
"""Common GPS schema, independent of the live DMR audio decoder."""
import math
import re
import time

def integer(value, low, high):
    if type(value) is int and low <= value <= high:
        return value
    return None

# Explicit format/family mapping from the pinned API documentation.
# 5 (LIP over DMR or UDP) and 6 (NMEA) are ambiguous; defer until a
# future adapter can prove the radio protocol and identity scope.
GPS_KINDS = {
    1: ("DMR", "LRRP"), 2: ("DMR", "LOCN"), 3: ("DMR", "Embedded GPS"),
    4: ("DMR", "USBD LIP"), 7: ("P25", "Motorola APX"),
    8: ("P25", "L3Harris"), 9: ("NXDN", "NXDN GPS"),
    10: ("DSTAR", "DPRS"), 11: ("M17", "GNSS"), 12: ("TETRA", "LIP"),
}

# Pinned src/core/util/synctype.c, docs/api.md: protocol is the actual
# reception sync, not the report format (kind).
PROTOCOL_CODES = {
    "DMR": {10,11,12,13,32,33,34},
    "P25": {0,1,35,36}, "NXDN": {28,29},
    "DSTAR": {6,7,18,19}, "TETRA": {41,42,43,44},
    "M17": {8,9,16,17,76,77,86,87,98,99,100,101},
}
PHASE_CODES = {"P25p1": {0,1}, "P25p2": {35,36}}


class PositionFeed:
    """Track one authenticated decoder feed; no location or identity stored."""
    def __init__(self):
        self.stream = None
        self.last = 0

    def accept(self, msg):
        stream, seq = msg.get("pos_stream"), msg.get("pos_seq")
        if stream is None and seq is None:
            return True, None  # legacy/synthetic frames, no sequence diagnostics
        if (not isinstance(stream,str) or not re.fullmatch(r"[0-9]{1,20}",stream)
            or not 0 < int(stream) < 2**64 or type(seq) is not int or not 1 <= seq < 2**64):
            return False, "invalid"
        if stream != self.stream:
            self.stream,self.last=stream,seq
            return True,None  # no backlog; initial sequence may be >1
        if seq <= self.last:
            return False,"duplicate_report"
        gap = seq > self.last+1
        self.last=seq
        return True,"sequence_gap" if gap else None


def protocol_reason(message, family, profile=None):
    if "protocol" not in message:  # older synthetic clients
        return None
    code=message["protocol"]
    if type(code) is not int or code not in PROTOCOL_CODES.get(family,set()):
        return "protocol_mismatch"
    if profile in PHASE_CODES and code not in PHASE_CODES[profile]:
        return "phase_mismatch"
    return None


def identity_reason(message, family):
    if family in ("DSTAR","M17"):
        text=message.get("source_text")
        if not isinstance(text,str) or not re.fullmatch(r"[A-Z0-9 /-]{1,16}",text) or not text.strip():
            return "identity_unverified"
    else:
        source=integer(message.get("source_id"),1,16777215)
        if source is None or (family=="P25" and source>=16777212):
            return "identity_unverified"
    return None


def clock_reason(message, now):
    if type(message.get("rx_clock")) is not int or message["rx_clock"] != 0:
        return "not_live"
    rx=integer(message.get("rx_time"),1,4102444800)
    fix=integer(message.get("fix_time"),1,4102444800)
    if rx is None:
        return "invalid"
    if not -5 <= now-rx <= 30:
        return "rx_expired"
    if message.get("fix_time") is not None:
        if fix is None:
            return "invalid"
        if not -5 <= now-fix <= 120:
            return "fix_expired"
    return None


def scope_reason(message, family):
    if family not in ("DMR","P25"):
        return None
    a,b=scope(message.get("sender_scope")),scope(message.get("reception_scope"))
    if a and b and a["kind"] and b["kind"] and a!=b:
        return "scope_mismatch"
    return None


def scope(value):
    if not isinstance(value, dict):
        return None
    kind = integer(value.get("kind"), 0, 255)
    a = integer(value.get("a"), 0, 10_000_000_000)
    b = integer(value.get("b"), 0, 10_000_000_000)
    if kind is None or a is None or b is None:
        return None
    return {"kind": kind, "a": a, "b": b}

def normalize_position(message, now=None, *, family='DMR', profile=None):
    """Common schema; family must be supplied by the trusted decoder adapter.
    DMR and P25 are wired to live chains; callers still enforce authorization.
    """
    if not isinstance(message, dict) or message.get("type") != "position":
        return None
    kind = integer(message.get("kind"), 1, 12)
    descriptor = GPS_KINDS.get(kind)
    if descriptor is None or descriptor[0] != family:
        return None
    if protocol_reason(message,family,profile) or scope_reason(message,family):
        return None
    flags = integer(message.get("flags"), 0, 2047)
    # Hash, unverified sender, weak checksum or potentially stale position.
    if kind is None or flags is None or flags & (1 | 2 | 8 | 128):
        return None
    source = integer(message.get("source_id"), 1, 16777215)
    lat, lon = message.get("lat"), message.get("lon")
    identity_text = message.get("source_text")
    if family in ("DSTAR", "M17"):
        if not isinstance(identity_text, str) or not re.fullmatch(r"[A-Z0-9 /-]{1,16}", identity_text):
            return None
        identity_text = identity_text.strip()
        if not identity_text:
            return None
    else:
        identity_text = None
        if source is None or (family == "P25" and source >= 16777212):
            return None
    if type(lat) not in (float, int) or type(lon) not in (float, int):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    if not math.isfinite(lat) or not math.isfinite(lon) or (lat == 0 and lon == 0):
        return None
    now = time.time() if now is None else now
    rx = integer(message.get("rx_time"), 1, 4102444800)
    fix = integer(message.get("fix_time"), 1, 4102444800)
    # Live reports only (not replay); never display a known outdated fix.
    if clock_reason(message, now):
        return None
    slot = integer(message.get("slot"), 0, 3 if family == "TETRA" else 1)
    if flags & 1024:
        slot = None
    elif slot is None:
        return None
    freq = integer(message.get("freq_hz"), 0, 10_000_000_000)
    if freq is None:
        return None
    speed = integer(message.get("speed_dkmh"), 0, 20000)
    heading = integer(message.get("heading_ddeg"), 0, 3599)
    accuracy = integer(message.get("err_m"), 0, 1000000)
    altitude = integer(message.get("alt_dm"), -15000, 1000000)
    return {"schema": 1, "family": family, "kind": descriptor[1], "source": source,
            "source_text": identity_text,
            "target": integer(message.get("target_id"), 1, 16777215),
            "target_group": bool(flags & 4),
            "sender_scope": scope(message.get("sender_scope")),
            "reception_scope": scope(message.get("reception_scope")),
            "identity_frequency": integer(message.get("identity_freq_hz"), 0, 10_000_000_000),
            "protocol_code": integer(message.get("protocol"), 0, 65535),
            "raw_slot": slot, "flags": flags,
            "lat": round(lat, 7), "lon": round(lon, 7),
            "slot": None if slot is None or family != "DMR" else slot+1,
            "freq": freq, "rx": rx, "fix": fix,
            "speed": None if speed is None else speed/10,
            "speed_lower_bound": bool(flags & 16),
            "heading": None if heading is None or flags & 64 else heading/10,
            "accuracy": accuracy, "accuracy_lower_bound": bool(flags & 32),
            "altitude": None if altitude is None else altitude/10}



# These are diagnostic categories, not location records. Never return an
# identifier, coordinate, raw payload, scope, timestamp, or position here.
def classify_position(message, *, family="DMR", now=None, profile=None):
    if not isinstance(message, dict) or message.get("type") != "position":
        return None, None
    kind = integer(message.get("kind"), 1, 12)
    descriptor = GPS_KINDS.get(kind)
    if descriptor is None:
        return None, "unsupported"
    if descriptor[0] != family:
        return None, "other_family"
    flags = integer(message.get("flags"), 0, 2047)
    if flags is None:
        return None, "invalid"
    if flags & (1 | 2):
        return None, "identity_unverified"
    if flags & 8:
        return None, "weak_check"
    if flags & 128:
        return None, "stale_fix"
    now=time.time() if now is None else now
    for reason in (protocol_reason(message,family,profile), identity_reason(message,family),
                   clock_reason(message,now), scope_reason(message,family)):
        if reason:
            return None,reason
    position=normalize_position(message,now=now,family=family,profile=profile)
    return (position,None) if position is not None else (None,"invalid")
