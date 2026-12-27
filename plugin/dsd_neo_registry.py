# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only authorization registry. Fail closed on missing or malformed data."""
import json
import os
from pathlib import Path
import stat

DEFAULT_REGISTRY = Path("/etc/openwebrx-dsd-neo/gps_radios.json")
MAX_BYTES = 65536
MAX_RADIOS = 128

def validate(data):
    if not isinstance(data, dict) or set(data) != {"schema", "revision", "radios"} or data["schema"] != 1:
        raise ValueError("invalid GPS registry schema")
    if type(data["revision"]) is not int or not 1 <= data["revision"] <= 2**53-1:
        raise ValueError("invalid registry revision")
    radios = data["radios"]
    if not isinstance(radios, list) or len(radios) > MAX_RADIOS:
        raise ValueError("invalid registry size")
    seen = set()
    for entry in radios:
        if not isinstance(entry, dict) or set(entry) != {"family", "id", "hz", "name"}:
            raise ValueError("invalid radio record")
        family, source, hz, name = (entry[k] for k in ("family","id","hz","name"))
        if family not in ("DMR", "P25"):
            raise ValueError("unsupported family")
        if type(source) is not int or not 1 <= source <= (16777211 if family=="P25" else 16777215):
            raise ValueError("invalid radio ID")
        if type(hz) is not int or not 1000000 <= hz <= 10000000000:
            raise ValueError("invalid frequency in Hz")
        if not isinstance(name, str) or len(name)>80 or any(ord(c)<32 or ord(c)==127 for c in name):
            raise ValueError("invalid unit name")
        key = (family,source,hz)
        if key in seen:
            raise ValueError("duplicate radio")
        seen.add(key)
    return data

def read_registry(path):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        parent = path.parent.lstat()
        # In production only root can change the registry or its directory.
        # Non-root ownership is allowed only for offline/test paths.
        expected = 0 if path == DEFAULT_REGISTRY else parent.st_uid
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != expected or st.st_mode & 0o022
                or not stat.S_ISDIR(parent.st_mode) or parent.st_uid != expected or parent.st_mode & 0o022 or st.st_size > MAX_BYTES):
            raise ValueError("unsafe registry permissions or size")
        with os.fdopen(fd, "rb") as f:
            fd = None
            raw = f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            raise ValueError("registry too large")
        return validate(json.loads(raw))
    finally:
        if fd is not None:
            os.close(fd)

def snapshot(path, family):
    try:
        data = read_registry(path)
        return data["revision"], frozenset((r["id"],r["hz"]) for r in data["radios"] if r["family"] == family)
    except (OSError, ValueError, UnicodeError, RecursionError):
        return None, frozenset()
