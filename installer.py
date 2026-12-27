#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Transactional, conflict-detecting installer for an existing supported OpenWebRX+ tree."""
import argparse
import ast
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path("/usr/lib/python3/dist-packages")
DEFAULT_STATE = Path("/var/lib/openwebrx-dsd-neo-plugin")
ID = "OWRX-DSD-NEO"
SUPPORTED_VERSIONS = ("1.2.133", "1.2.134")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def one(src, pattern, add, before=False):
    matches = list(re.finditer(pattern, src, re.MULTILINE))
    if len(matches) != 1:
        raise ValueError(f"expected exactly one anchor {pattern!r}; got {len(matches)}")
    match = matches[0]
    pos = match.start() if before else match.end()
    return src[:pos] + add(match) + src[pos:]


def patch_modes(src):
    src = one(src, r'^([ \t]*)AnalogMode\("dmr", "DMR",[^\n]*\),$', lambda m:
        "\n" + "\n".join(m[1] + f'AnalogMode("{key}", "{name}", bandpass=Bandpass(-6250, 6250), requirements=["dsd_neo_dmr"], squelch=False),'
            for key, name in [("dmr-neo", "DMR NEO")]))
    src = one(src, r'^([ \t]*)AnalogMode\("p25", "P25",[^\n]*\),$', lambda m:
        '\n' + m[1] + 'AnalogMode("p25-neo", "P25 NEO P1", bandpass=Bandpass(-6250, 6250), requirements=["dsd_neo_p25"], squelch=False),\n' + m[1] + 'AnalogMode("p25-neo-p2", "P25 NEO P2", bandpass=Bandpass(-6250, 6250), requirements=["dsd_neo_p25p2"], squelch=False),')

    src = one(src, r'^([ \t]*)AnalogMode\("nxdn", "NXDN",[^\n]*\),$', lambda m:
        '\n' + m[1] + 'AnalogMode("nxdn-neo-48", "NXDN NEO 48", bandpass=Bandpass(-3250, 3250), requirements=["dsd_neo_nxdn"], squelch=False),\n' +
        m[1] + 'AnalogMode("nxdn-neo-96", "NXDN NEO 96", bandpass=Bandpass(-6250, 6250), requirements=["dsd_neo_nxdn"], squelch=False),\n' +
        m[1] + 'AnalogMode("dpmr-neo", "dPMR NEO", bandpass=Bandpass(-3250, 3250), requirements=["dsd_neo_dpmr"], squelch=False),')

    src = one(src, r'^([ \t]*)AnalogMode\("ysf", "YSF",[^\n]*\),$', lambda m:
        '\n' + m[1] + 'AnalogMode("ysf-neo", "YSF NEO", bandpass=Bandpass(-6250, 6250), requirements=["dsd_neo_ysf"], squelch=False),')

    src = one(src, r'^([ \t]*)AnalogMode\(\n[ \t]*"dstar", "D-Star",[^\n]*\n[ \t]*\),$', lambda m:
        '\n' + m[1] + 'AnalogMode("dstar-neo", "D-STAR NEO", bandpass=Bandpass(-3250, 3250), requirements=["dsd_neo_dstar"], squelch=False),')

    return one(src, r'^([ \t]*)AnalogMode\("tetra", "TETRA",[^\n]*\),$', lambda m:
        '\n' + m[1] + 'AnalogMode("tetra-neo", "TETRA NEO", bandpass=Bandpass(-12500, 12500), requirements=["dsd_neo_tetra"], squelch=False),\n' + m[1] + 'AnalogMode("auto-neo", "AUTO DETECT", bandpass=Bandpass(-15000, 15000), requirements=["dsd_neo_detect"], squelch=False),')


def patch_dsp(src):
    src = one(src, r'^([ \t]*)elif demod == "dmr":$', lambda m:
        m[1] + 'elif demod == "dmr-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoDmr\n' +
        m[1] + '    return DsdNeoDmr(3)\n', before=True)
    src = one(src, r'^([ \t]*)elif demod == "p25":$', lambda m:
        m[1] + 'elif demod == "p25-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoP25\n' +
        m[1] + '    return DsdNeoP25()\n' +
        m[1] + 'elif demod == "p25-neo-p2":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoP25P2\n' +
        m[1] + '    return DsdNeoP25P2()\n', before=True)
    src = one(src, r'^([ \t]*)elif demod == "nxdn":$', lambda m:
        m[1] + 'elif demod in ("nxdn-neo-48", "nxdn-neo-96"):\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoNxdn\n' +
        m[1] + '    return DsdNeoNxdn(48 if demod == "nxdn-neo-48" else 96)\n' +
        m[1] + 'elif demod == "dpmr-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoDpmr\n' +
        m[1] + '    return DsdNeoDpmr()\n', before=True)
    src = one(src, r'^([ \t]*)elif demod == "ysf":$', lambda m:
        m[1] + 'elif demod == "ysf-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoYsf\n' +
        m[1] + '    return DsdNeoYsf()\n', before=True)
    src = one(src, r'^([ \t]*)elif demod == "dstar":$', lambda m:
        m[1] + 'elif demod == "dstar-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoDstar\n' +
        m[1] + '    return DsdNeoDstar()\n', before=True)
    src = one(src, r'^([ \t]*)elif demod == "tetra":$', lambda m:
        m[1] + 'elif demod == "tetra-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoTetra\n' +
        m[1] + '    return DsdNeoTetra()\n' +
        m[1] + 'elif demod == "auto-neo":\n' +
        m[1] + '    from csdr.chain.dsd_neo import DsdNeoDetect\n' +
        m[1] + '    return DsdNeoDetect()\n', before=True)
    src = one(src, r'^([ \t]*)def setSlotFilter\(self, filter: int\) -> None:$', lambda m:
        m[1] + 'def setNeoSlotFilter(self, mask: int) -> None:\n' +
        m[1] + '    setter = getattr(self.demodulator, "setNeoSlotFilter", None)\n' +
        m[1] + '    if setter is not None and type(mask) is int and 0 <= mask <= 3:\n' +
        m[1] + '        setter(mask)\n\n', before=True)
    src = one(src, r'^([ \t]*)"dmr_filter": "int",$', lambda m:
        '\n' + m[1] + '"dsd_neo_filter": "int",')
    src = one(src, r'^([ \t]*)self.props.wireProperty\("dmr_filter", self.chain.setSlotFilter\),$', lambda m:
        '\n' + m[1] + 'self.props.wireProperty("dsd_neo_filter", self.chain.setNeoSlotFilter),')
    src = one(src, r'^([ \t]*)if not isinstance\(self.demodulator, FixedAudioRateChain\):$', lambda m:
        "", before=False)  # check unique original anchor
    src = re.sub(r'^([ \t]*)if not isinstance\(self.demodulator, FixedAudioRateChain\):$',
        r'\1if not isinstance(self.demodulator, FixedAudioRateChain) or hasattr(self.demodulator, "setNeoSlotFilter") or getattr(self.demodulator, "neo_fixed_audio", False):', src, flags=re.MULTILINE)
    return one(src, r'^([ \t]*)self.chain.setDemodulator\(demodulator\)$', lambda m:
        '\n' + m[1] + 'self.chain.setNeoSlotFilter(self.props["dsd_neo_filter"] if "dsd_neo_filter" in self.props else 3)')


def patch_feature(src):
    src = one(src, r'^([ \t]*)"digital_voice_digiham": \["digiham", "codecserver_ambe"\],$', lambda m:
              '\n' + m[1] + '"dsd_neo_dmr": ["dsd_neo_binary"],\n' + m[1] + '"dsd_neo_p25": ["dsd_neo_binary"],\n' + m[1] + '"dsd_neo_p25p2": ["dsd_neo_p25p2_binary"],\n' + m[1] + '"dsd_neo_nxdn": ["dsd_neo_binary"],\n' + m[1] + '"dsd_neo_dpmr": ["dsd_neo_binary"],\n' + m[1] + '"dsd_neo_ysf": ["dsd_neo_binary"],\n' + m[1] + '"dsd_neo_dstar": ["dsd_neo_binary"],\n' + m[1] + '"dsd_neo_tetra": ["dsd_neo_tetra_binary"],\n' + m[1] + '"dsd_neo_detect": ["dsd_neo_detect_binary"],')
    return one(src, r'^([ \t]*)def has_requirements\(self, requirements\):$', lambda m:
        m[1] + 'def has_dsd_neo_detect_binary(self):\n' +
        m[1] + '    try:\n' +
        m[1] + '        from csdr.module.dsd_neo_detect import available_detect\n' +
        m[1] + '        return available_detect()\n' +
        m[1] + '    except (ImportError, OSError):\n' +
        m[1] + '        return False\n\n' +
        m[1] + 'def has_dsd_neo_tetra_binary(self):\n' +
        m[1] + '    try:\n' +
        m[1] + '        from csdr.module.dsd_neo import available_tetra\n' +
        m[1] + '        return available_tetra()\n' +
        m[1] + '    except (ImportError, OSError):\n' +
        m[1] + '        return False\n\n' +
        m[1] + 'def has_dsd_neo_p25p2_binary(self):\n' +
        m[1] + '    try:\n' +
        m[1] + '        from csdr.module.dsd_neo import available_p25p2\n' +
        m[1] + '        return available_p25p2()\n' +
        m[1] + '    except (ImportError, OSError):\n' +
        m[1] + '        return False\n\n' +
        m[1] + 'def has_dsd_neo_binary(self):\n' +
        m[1] + '    """Independent DSD-NEO DMR decoder."""\n' +
        m[1] + '    try:\n' +
        m[1] + '        from csdr.module.dsd_neo import available\n' +
        m[1] + '        return available()\n' +
        m[1] + '    except (ImportError, OSError):\n' +
        m[1] + '        return False\n\n', before=True)


def read_regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"not a regular file: {path}")
    return path.read_bytes()


def snapshot(path):
    if not path.exists() and not path.is_symlink():
        return None
    data = read_regular(path)
    st = path.stat()
    return dict(sha256=digest(data), mode=stat.S_IMODE(st.st_mode),
                uid=st.st_uid, gid=st.st_gid)


def atomic_write(path, data, mode=0o644, uid=None, gid=None):
    fd, tmp = tempfile.mkstemp(prefix=".dsd-neo-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            if uid is not None:
                os.fchown(out.fileno(), uid, gid)
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
        os.replace(tmp, path)
        syncdir(path.parent)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def version_check(root):
    tree = ast.parse(read_regular(root / "owrx/version.py").decode())
    versions = [n.value.value for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "_versionstring" for t in n.targets)
                and isinstance(n.value, ast.Constant)]
    if len(versions) != 1 or versions[0] not in SUPPORTED_VERSIONS:
        raise ValueError(f"requires OpenWebRX+ {SUPPORTED_VERSIONS}; detected {versions}")
    return versions[0]


def make_plan(root, binary, channels, max_sessions, enable_metadata=True, registry=Path("/etc/openwebrx-dsd-neo/gps_radios.json"), p2_binary=None, nxdn_gain_db=3, tetra_binary=None, control_binary=None):
    version_check(root)
    plan = {}
    for rel, transform in [
        ("owrx/modes.py", patch_modes),
        ("owrx/dsp.py", patch_dsp),
        ("owrx/feature.py", patch_feature),
    ]:
        src = read_regular(root / rel).decode("utf-8")
        if "dmr-neo" in src or "dsd_neo_dmr" in src or "has_dsd_neo_binary" in src:
            raise ValueError(f"existing plugin marker in {rel}; stop, inspect backups")
        plan[rel] = transform(src).encode("utf-8")
    for rel, name in [
        ("csdr/chain/dsd_neo.py", "dsd_neo_chain.py"),
        ("csdr/module/dsd_neo.py", "dsd_neo_module.py"),
        ("csdr/module/dsd_neo_meta.py", "dsd_neo_meta.py"),
        ("csdr/module/dsd_neo_detect.py", "dsd_neo_detect.py"),
        ("csdr/module/dsd_neo_control.py", "dsd_neo_control.py"),
        ("csdr/module/dsd_neo_gps.py", "dsd_neo_gps.py"),
        ("csdr/module/dsd_neo_registry.py", "dsd_neo_registry.py"),
    ]:
        plan[rel] = read_regular(HERE / "plugin" / name)
    if enable_metadata:
        src = read_regular(root / "htdocs/index.html").decode("utf-8")
        if "detectneo-panel.js" in src or "dpmrneo-panel.js" in src or "dsdneo-compact.css" in src or "tetraneo-panel.js" in src or "dstarneo-panel.js" in src or "ysfneo-panel.js" in src or "nxdnneo-panel.js" in src or "dsdneo-panel.js" in src or "p25neo-panel.js" in src or "dsdneo-gps-ui.js" in src:
            raise ValueError("existing frontend plugin marker")
        plan["htdocs/index.html"] = one(src, r'^([ \t]*)<script src="static/plugins\.js"></script>[ \t]*$',
            lambda m: '\n' + m[1] + '<link rel="stylesheet" href="static/dsdneo-compact.css?v=0.99.2" />\n' + m[1] + '<script src="static/dsdneo-gps-ui.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/dsdneo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/p25neo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/nxdnneo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/ysfneo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/dstarneo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/tetraneo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/dpmrneo-panel.js?v=0.99.2"></script>\n' + m[1] + '<script src="static/detectneo-panel.js?v=0.99.2"></script>').encode()
        plan["htdocs/dsdneo-gps-ui.js"] = read_regular(HERE / "plugin/dsdneo-gps-ui.js")
        plan["htdocs/dsdneo-panel.js"] = read_regular(HERE / "plugin/dsdneo-panel.js")
        plan["htdocs/p25neo-panel.js"] = read_regular(HERE / "plugin/p25neo-panel.js")
        plan["htdocs/nxdnneo-panel.js"] = read_regular(HERE / "plugin/nxdnneo-panel.js")
        plan["htdocs/ysfneo-panel.js"] = read_regular(HERE / "plugin/ysfneo-panel.js")
        plan["htdocs/dsdneo-compact.css"] = read_regular(HERE / "plugin/dsdneo-compact.css")
        plan["htdocs/tetraneo-panel.js"] = read_regular(HERE / "plugin/tetraneo-panel.js")
        plan["htdocs/detectneo-panel.js"] = read_regular(HERE / "plugin/detectneo-panel.js")
        plan["htdocs/dpmrneo-panel.js"] = read_regular(HERE / "plugin/dpmrneo-panel.js")
        plan["htdocs/dstarneo-panel.js"] = read_regular(HERE / "plugin/dstarneo-panel.js")
    plan["csdr/module/dsd_neo_config.py"] = (
        f"BINARY = {str(binary)!r}\nMAX_SESSIONS = {max_sessions}\nOUTPUT_CHANNELS = {channels}\nENABLE_METADATA = {enable_metadata!r}\nGPS_REGISTRY = {str(registry)!r}\nP25P2_BINARY = {str(p2_binary or binary)!r}\nNXDN_GAIN_DB = {nxdn_gain_db}\nTETRA_BINARY = {str(tetra_binary or p2_binary or binary)!r}\nCONTROL_BINARY = {str(control_binary or tetra_binary or binary)!r}\n"
    ).encode()
    for rel, data in plan.items():
        dest = root / rel
        if not dest.parent.is_dir():
            raise ValueError(f"missing module directory: {dest.parent}")
        if (rel.startswith("csdr/") or rel in ("htdocs/dsdneo-panel.js", "htdocs/p25neo-panel.js", "htdocs/dsdneo-gps-ui.js", "htdocs/nxdnneo-panel.js", "htdocs/ysfneo-panel.js", "htdocs/dstarneo-panel.js", "htdocs/tetraneo-panel.js", "htdocs/dpmrneo-panel.js", "htdocs/detectneo-panel.js", "htdocs/dsdneo-compact.css")) and (dest.exists() or dest.is_symlink()):
            raise ValueError(f"refusing to overwrite {dest}")
        if dest.suffix == ".py":
            compile(data, str(dest), "exec")
    return plan


def binary_check(binary, enable_metadata=True):
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError(f"DSD-NEO executable missing: {binary}")
    if sys.byteorder != "little":
        raise ValueError("only little endian Linux is supported")
    env = {k: v for k, v in os.environ.items() if not k.startswith("DSD_")}
    result = subprocess.run([str(binary), "-h"], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=10, env=env, check=False)
    help_text = result.stdout.decode(errors="replace")
    # Do not guess older executable flags.
    flags = ("--frontend", "-V", "-fs", "-f1", "-fi", "-fn", "-fy", "-fd", "-fm")
    if enable_metadata:
        flags += ("--api", "--api-bind", "--api-token-file")
    for flag in flags:
        if flag not in help_text:
            raise ValueError(f"binary help lacks {flag}; use a compatible DSD-NEO build")
    if result.returncode not in (0, 1):
        raise ValueError(f"DSD-NEO help returned {result.returncode}")
    # Same decoder options as the module; print-config validates arguments without opening a radio.
    probe = subprocess.run([str(binary), "--no-config", "--frontend", "none", "-fs",
                            "-i", "-", "-s", "48000", "-o", "-", "-V", "3", "-z", "2",
                            "--print-config"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=10, env=env, check=False)
    if probe.returncode != 0 or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"dmr"|dmr)[ \t]*\r?$', probe.stdout):
        raise ValueError("DSD-NEO did not confirm decode=dmr with the selected CLI arguments")
    p25 = subprocess.run([str(binary), "--no-config", "--frontend", "none", "-f1",
                          "-i", "-", "-s", "48000", "-o", "-", "--print-config"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, timeout=10, env=env, check=False)
    if p25.returncode != 0 or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"p25p1"|p25p1)[ \t]*\r?$', p25.stdout):
        raise ValueError("DSD-NEO did not confirm decode=p25p1; v0.4 remains compatible")
    for flag, mode in (("-fi", "nxdn48"), ("-fn", "nxdn96"), ("-fy", "ysf"), ("-fd", "dstar"), ("-fm", "dpmr")):
        probe = subprocess.run([str(binary), "--no-config", "--frontend", "none", flag,
                               "-i", "-", "-s", "48000", "-o", "-", "--print-config"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=10, env=env, check=False)
        if probe.returncode != 0 or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"'+mode.encode()+rb'"|'+mode.encode()+rb')[ \t]*\r?$', probe.stdout):
            raise ValueError("DSD-NEO did not confirm decode=" + mode)
    return digest(binary.read_bytes())


def p25p2_check(binary, offline=False):
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError("missing isolated P25 Phase 2 binary; run build-p25p2.sh first")
    env={k:v for k,v in os.environ.items() if not k.startswith("DSD_")}
    probe=subprocess.run([str(binary),"--no-config","--frontend","none","-f2","-i",
                          "iqtcp:127.0.0.1:12345:48000:cf32","-o","-","-V","3","-z","2","--print-config"],
                         stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,env=env)
    if probe.returncode!=0 or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"p25p2"|p25p2)[ \t]*\r?$',probe.stdout):
        raise ValueError("P25 Phase 2 CLI probe failed")
    tetra=subprocess.run([str(binary),"--no-config","--frontend","none","-fT","-i",
                          "iqtcp:127.0.0.1:12345:72000:cf32:400000000","-o","-","--print-config"],
                         stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,env=env)
    if tetra.returncode!=0 or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"tetra"|tetra)[ \t]*\r?$',tetra.stdout):
        raise ValueError("TETRA CLI probe failed")
    binary_hash=digest(binary.read_bytes())
    if not offline:
        proof=json.loads(read_regular(binary.with_name(binary.name+".owrx-stereo.json")))
        if proof.get("sha256")!=binary_hash or proof.get("routing")!="P25P2_S1_LEFT_S2_RIGHT" or proof.get("input")!="IQTCP_CF32" or proof.get("commit")!="d2f02d879de8e135577a4864c8c90cdcbb75eb0c":
            raise ValueError("P25 Phase 2 isolated binary proof mismatch")
    return binary_hash


def tetra_check(binary, offline=False):
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError("missing TETRA monitor binary; run build-tetra-monitor.sh first")
    env={k:v for k,v in os.environ.items() if not k.startswith("DSD_") and k!="LD_LIBRARY_PATH"}
    probe=subprocess.run([str(binary),"--no-config","--frontend","none","-fT","-i",
                          "iqtcp:127.0.0.1:12345:72000:cf32:400000000","-o","-","--print-config"],
                         stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,env=env)
    if probe.returncode!=0 or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"tetra"|tetra)[ \t]*\r?$',probe.stdout):
        raise ValueError("TETRA monitor CLI probe failed")
    h=digest(binary.read_bytes())
    if not offline:
        proof=json.loads(read_regular(binary.with_name(binary.name+".owrx-tetra.json")))
        if proof.get("sha256")!=h or proof.get("schema")!=2 or proof.get("commit")!="d2f02d879de8e135577a4864c8c90cdcbb75eb0c":
            raise ValueError("invalid TETRA extended telemetry proof")
    return h


def detect_check(binary):
    env={k:v for k,v in os.environ.items() if not k.startswith("DSD_") and k!="LD_LIBRARY_PATH"}
    probe=subprocess.run([str(binary),"--no-config","--frontend","none","-fa","-i",
                          "iqtcp:127.0.0.1:12345:72000:cf32:400000000","-o","-","--print-config"],
                         stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,env=env)
    if probe.returncode or not re.search(rb'(?m)^[ \t]*decode[ \t]*=[ \t]*(?:"auto"|auto)[ \t]*\r?$',probe.stdout):
        raise ValueError("AUTO DETECT CLI probe failed")

def require_stopped(args):
    if args.offline_tree:
        if args.root == DEFAULT_ROOT:
            raise ValueError("--offline-tree forbidden for system tree")
        return
    if os.geteuid() != 0:
        raise ValueError("run with sudo for system installation")
    p = subprocess.run(["systemctl", "show", "openwebrx.service", "-p", "ActiveState",
                        "-p", "LoadState"], capture_output=True, text=True, timeout=10)
    if p.returncode != 0 or "LoadState=loaded" not in p.stdout or "ActiveState=inactive" not in p.stdout:
        raise ValueError("stop openwebrx.service before modifying its files (must be loaded and inactive)")


@contextlib.contextmanager
def lock(state):
    state.parent.mkdir(parents=True, exist_ok=True)
    path = state.parent / (state.name + ".lock")
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def manifest_path(state):
    return state / "manifest.json"


def load_manifest(args):
    manifest = json.loads(read_regular(manifest_path(args.state)))
    if manifest["root"] != str(args.root):
        raise ValueError("state belongs to another target tree")
    return manifest


def current_digest(path):
    current = snapshot(path)
    return current and current["sha256"]


def status(args):
    if not manifest_path(args.state).exists():
        print("Not installed (no manifest).")
        return 1
    manifest = load_manifest(args)
    ok = True
    for rel, entry in manifest["files"].items():
        current = current_digest(args.root / rel)
        old = entry["original"] and entry["original"]["sha256"]
        state = "installed" if current == entry["installed"] else "original" if current == old else "CONFLICT"
        print(f"{state:10} {rel}")
        ok &= state == "installed"
    binary = Path(manifest["binary"])
    binary_ok = binary.is_file() and digest(binary.read_bytes()) == manifest["binary_sha256"]
    print("DSD-NEO binary:", "unchanged" if binary_ok else "missing/changed")
    if manifest.get("plugin_version") in ("0.5.2","0.5.3","0.6.0","0.6.1","0.7.0","0.8.0","0.9.0","0.9.1","0.9.2","0.9.3","0.10.0","0.11.0","0.12.0","0.13.0","0.99.0","0.99.1","0.99.2") and not args.offline_tree:
        try:
            sys.path.insert(0, str(HERE / "plugin"))
            from dsd_neo_registry import read_registry
            data = read_registry(args.registry)
            print("GPS registry: valid;", len(data["radios"]), "authorized entries")
        except (OSError, ValueError, UnicodeError, RecursionError):
            print("GPS registry: invalid or unavailable; location display disabled")
            ok = False
    if "p25p2_binary" in manifest:
        p2=Path(manifest["p25p2_binary"])
        p2_ok=p2.is_file() and digest(p2.read_bytes())==manifest["p25p2_sha256"]
        print("P25 Phase 2 binary:", "unchanged" if p2_ok else "missing/changed")
        ok &= p2_ok
    if "tetra_binary" in manifest:
        tetra=Path(manifest["tetra_binary"])
        tetra_ok=tetra.is_file() and digest(tetra.read_bytes())==manifest["tetra_sha256"]
        print("TETRA monitor binary:", "unchanged" if tetra_ok else "missing/changed")
        ok &= tetra_ok
    if manifest.get("control_binary"):
        control=Path(manifest["control_binary"])
        control_ok=control.is_file() and digest(control.read_bytes())==manifest["control_sha256"]
        print("Control monitor binary:", "unchanged" if control_ok else "missing/changed")
        ok &= control_ok
    return 0 if ok and binary_ok else 1


def restore(args, manifest):
    # Validate all paths and all backups before the first restore.
    for rel, entry in manifest["files"].items():
        cur = current_digest(args.root / rel)
        old = entry["original"] and entry["original"]["sha256"]
        if cur not in (old, entry["installed"]):
            raise ValueError(f"conflict in {rel}; do not overwrite other plugin or administrator edits")
        if old is not None and digest(read_regular(args.state / "backup" / rel)) != old:
            raise ValueError(f"corrupt backup in {rel}")
    for rel, entry in manifest["files"].items():
        path = args.root / rel
        original = entry["original"]
        if original is not None:
            data = read_regular(args.state / "backup" / rel)
            atomic_write(path, data, original["mode"], original["uid"], original["gid"])
        elif path.exists():
            path.unlink()
            syncdir(path.parent)
    # Preserve the backup and manifest in a separate archive directory.
    import time
    archive = args.state.with_name(args.state.name + ".removed-" + str(time.time_ns()))
    args.state.rename(archive)
    syncdir(args.state.parent)
    print("Restored; backup archive:", archive)


def install(args):
    if args.state.exists():
        raise ValueError("state already exists; use check or uninstall first")
    binary = Path(args.binary).resolve()
    binary_hash = binary_check(binary, not args.no_metadata)
    if not args.offline_tree:
        proof_path = binary.with_name(binary.name + ".owrx-stereo.json")
        if not proof_path.is_file():
            raise ValueError("missing strict stereo proof; run build-stereo.sh before installing")
        proof = json.loads(read_regular(proof_path))
        if proof.get("sha256") != binary_hash or proof.get("routing") != "DMR_S1_LEFT_S2_RIGHT" or proof.get("commit") != "d2f02d879de8e135577a4864c8c90cdcbb75eb0c":
            raise ValueError("use the isolated strict-stereo binary built by build-stereo.sh")
    if not args.offline_tree:
        sys.path.insert(0, str(HERE / "plugin"))
        from dsd_neo_registry import read_registry
        read_registry(args.registry)
    p2_binary=Path(args.p25p2_binary or (binary if args.offline_tree else "/opt/dsd-neo-p25p2-runtime/bin/dsd-neo")).resolve()
    p2_hash=p25p2_check(p2_binary,args.offline_tree)
    tetra_binary=Path(args.tetra_binary or (binary if args.offline_tree else "/opt/dsd-neo-tetra-runtime-v0.9.3/bin/dsd-neo")).resolve()
    tetra_hash=tetra_check(tetra_binary,args.offline_tree)
    control_binary=None
    control_hash=None
    if not args.no_metadata:
        control_binary=Path(args.control_binary or (binary if args.offline_tree else "/opt/dsd-neo-control-runtime-v0.99.2/bin/dsd-neo")).resolve()
        control_hash=tetra_check(control_binary,args.offline_tree)
        detect_check(control_binary)
        if not args.offline_tree:
            proof=json.loads(read_regular(control_binary.with_name(control_binary.name+".owrx-control.json")))
            if proof.get("sha256")!=control_hash or proof.get("schema")!=1 or proof.get("channels_schema")!=1 or proof.get("commit")!="d2f02d879de8e135577a4864c8c90cdcbb75eb0c":
                raise ValueError("invalid control monitor proof; run build-control-monitor.sh")
    target_version = version_check(args.root)
    plan = make_plan(args.root, binary, args.output_channels, args.max_sessions, not args.no_metadata, args.registry, p2_binary, args.nxdn_gain_db, tetra_binary, control_binary)
    originals = {rel: snapshot(args.root / rel) for rel in plan}
    print("Validated anchors and syntax for OpenWebRX+", target_version)
    for rel in plan:
        print("PATCH " if originals[rel] else "CREATE", rel)
    if not args.apply:
        print("Dry run; no files modified.")
        return 0
    require_stopped(args)
    with lock(args.state):
        if args.state.exists():
            raise ValueError("state exists; use check or uninstall first")
        # Stage all backups atomically as a directory; no source changes before manifest.
        stage = Path(tempfile.mkdtemp(prefix=".dsd-neo-stage-", dir=args.state.parent))
        manifest = dict(root=str(args.root), binary=str(binary), binary_sha256=binary_hash,
                        version=target_version, plugin_version="0.99.2", p25p2_binary=str(p2_binary), p25p2_sha256=p2_hash, tetra_binary=str(tetra_binary), tetra_sha256=tetra_hash, control_binary=str(control_binary) if control_binary else None, control_sha256=control_hash, files={})
        try:
            for rel, data in plan.items():
                original = originals[rel]
                if snapshot(args.root / rel) != original:
                    raise ValueError(f"file changed during preflight: {rel}")
                if original:
                    backup = stage / "backup" / rel
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write(backup, read_regular(args.root / rel), 0o600)
                manifest["files"][rel] = dict(original=original, installed=digest(data))
            atomic_write(stage / "manifest.json", json.dumps(manifest, indent=2).encode(), 0o600)
            stage.rename(args.state)
            syncdir(args.state.parent)
        except Exception:
            if stage.exists():
                shutil.rmtree(stage)
            raise
        try:
            for rel, data in plan.items():
                original = originals[rel]
                atomic_write(args.root / rel, data,
                             original["mode"] if original else 0o644,
                             original["uid"] if original else None,
                             original["gid"] if original else None)
            if status(args):
                raise RuntimeError("post-install verification failed")
        except BaseException:
            restore(args, manifest)
            raise
    print("Installed. Restart openwebrx manually and refresh browser.")
    return 0


def uninstall(args):
    manifest = load_manifest(args)
    if not args.apply:
        for rel, entry in manifest["files"].items():
            cur = current_digest(args.root / rel)
            old = entry["original"] and entry["original"]["sha256"]
            if cur not in (old, entry["installed"]):
                raise ValueError(f"conflict in {rel}; no changes")
            print("RESTORE", rel)
        print("Dry run; no files modified.")
        return 0
    require_stopped(args)
    with lock(args.state):
        restore(args, load_manifest(args))
    return 0


def parse_gps_radio(value):
    try:
        source, freq = map(int, value.split("@"))
        if not (1 <= source <= 16777215 and 1_000_000 <= freq <= 10_000_000_000):
            raise ValueError()
        return (source, freq)
    except ValueError:
        raise argparse.ArgumentTypeError("expected authorized RADIO_ID@FREQUENCY_HZ")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "uninstall", "status"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--binary", default="/opt/dsd-neo-stereo-runtime/bin/dsd-neo")
    parser.add_argument("--control-binary", help="isolated AUTO DETECT control monitor runtime")
    parser.add_argument("--tetra-binary", help="isolated TETRA extended telemetry binary")
    parser.add_argument("--p25p2-binary", help="isolated P25 Phase 2 IQ decoder")
    parser.add_argument("--nxdn-gain-db", type=int, choices=(0, 3, 6, 9, 12), default=3, help="NXDN post-decode gain in dB; default 3")
    parser.add_argument("--output-channels", type=int, choices=(2,), default=2)
    parser.add_argument("--max-sessions", type=int, choices=range(1, 33), default=4, metavar="1..32")
    parser.add_argument("--offline-tree", action="store_true", help="only a disposable test tree")
    parser.add_argument("--gps-radio", action="append", type=parse_gps_radio, metavar="ID@HZ", help="enable GPS for an authorized radio on a private receiver; repeat for each pair")
    parser.add_argument("--gps-p25-radio", action="append", type=parse_gps_radio, metavar="ID@HZ", help="enable GPS for an authorized P25 radio on a private receiver; repeat for each pair")
    parser.add_argument("--no-metadata", action="store_true", help="audio only; no browser changes or API")
    parser.add_argument("--apply", action="store_true", help="actually modify files")
    args = parser.parse_args()
    if args.no_metadata and (args.gps_radio or args.gps_p25_radio):
        parser.error("GPS radio options require metadata")
    if len(args.gps_radio or ()) + len(args.gps_p25_radio or ()) > 128:
        parser.error("at most 128 authorized radio/frequency pairs")
    args.registry = Path("/etc/openwebrx-dsd-neo/gps_radios.json")
    if args.offline_tree:
        args.registry = args.root.resolve().parent / "gps_radios.json"
    if args.gps_radio or args.gps_p25_radio:
        parser.error("v0.5.2 uses gps-manager.sh; migrate before uninstalling v0.5.1")
    args.root = args.root.resolve()
    args.state = args.state.resolve()
    try:
        return {"install": install, "uninstall": uninstall, "status": status}[args.action](args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        print("ERROR:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
