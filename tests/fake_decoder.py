#!/usr/bin/env python3
"""Synthetic pipe fixture, NOT a DMR decoder."""
import os
import struct
import sys
import time
import socket
if "-h" in sys.argv:
    print("--frontend -V -fs -f1 -f2 -fi -fn -fy -fd -fm -fT --no-config iqtcp --api --api-bind --api-token-file")
    sys.exit(0)
if "--print-config" in sys.argv:
    print("[mode]\ndecode = " + ('"auto"' if "-fa" in sys.argv else '"p25p2"' if "-f2" in sys.argv else os.environ.get("FAKE_NEO_TETRA_DECODE", '"tetra"') if "-fT" in sys.argv else os.environ.get("FAKE_NEO_DPMR_DECODE", '"dpmr"') if "-fm" in sys.argv else os.environ.get("FAKE_NEO_DSTAR_DECODE", '"dstar"') if "-fd" in sys.argv else os.environ.get("FAKE_NEO_YSF_DECODE", '"ysf"') if "-fy" in sys.argv else os.environ.get("FAKE_NEO_NXDN_DECODE", '"nxdn48"' if "-fi" in sys.argv else '"nxdn96"') if ("-fi" in sys.argv or "-fn" in sys.argv) else os.environ.get('FAKE_NEO_P25_DECODE', '"p25p1"') if '-f1' in sys.argv else os.environ.get('FAKE_NEO_DECODE', '"dmr"')))
    sys.exit(0)
if "-fa" in sys.argv or "-f2" in sys.argv or "-fT" in sys.argv:
    spec=sys.argv[sys.argv.index("-i")+1]
    port=int(spec.split(":")[2])
    with socket.create_connection(("127.0.0.1",port),timeout=5) as conn:
        with conn.makefile("rb") as src:
            while True:
                b=src.read(8)
                if len(b)!=8: break
                i,q=struct.unpack("<ff",b)
                os.write(1,struct.pack("<h",int(i*1000)) if "-fT" in sys.argv else struct.pack("<hh",int(i*1000),int(q*1000)))
    sys.exit(0)
# Echo a deterministic stereo frame for every incoming PCM16 sample.
while True:
    buf = sys.stdin.buffer.read(2)
    if len(buf) != 2:
        break
    value = struct.unpack("<h", buf)[0]
    data = buf if any(f in sys.argv for f in ("-f1","-fi","-fn","-fy","-fd","-fm")) else struct.pack("<hh", value, value)
    os.write(1, data[:1])
    os.write(1, data[1:])
    os.write(2, b"test diagnostic\n")
