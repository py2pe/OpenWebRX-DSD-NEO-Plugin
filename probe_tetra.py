#!/usr/bin/env python3
"""Verify the isolated binary actually connects to a local raw IQ server."""
import os, re, socket, subprocess, sys, time
from pathlib import Path

def smoke(binary):
    env={k:v for k,v in os.environ.items() if not k.startswith("DSD_") and k!="LD_LIBRARY_PATH"}
    probe=subprocess.run([str(binary),"--no-config","--frontend","none","-fT","-i",
                          "iqtcp:127.0.0.1:12345:72000:cf32:400000000","-o","-","--print-config"],
                         stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,env=env)
    if probe.returncode!=0 or not re.search(rb'(?m)^\s*decode\s*=\s*(?:"tetra"|tetra)[ \t]*\r?$',probe.stdout):
        raise RuntimeError("TETRA CLI preset not available")
    with socket.socket() as server:
        server.bind(("127.0.0.1",0));server.listen(1);server.settimeout(.25)
        port=server.getsockname()[1]
        cmd=[str(binary),"--no-config","--frontend","none","-fT","-i",
             f"iqtcp:127.0.0.1:{port}:72000:cf32:400000000","-o","-"]
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
        try:
            deadline=time.monotonic()+12
            conn=None
            while proc.poll() is None and time.monotonic()<deadline:
                try: conn,_=server.accept();break
                except socket.timeout: pass
            if conn is None: raise RuntimeError("DSD-NEO did not connect to raw IQ server")
            with conn:
                conn.settimeout(2)
                for _ in range(20):
                    conn.sendall(bytes(7200*8))
                    time.sleep(.05)
                    if proc.poll() is not None: raise RuntimeError("TETRA IQ input exited")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
    print("TETRA raw IQ loopback connection: OK (synthetic silence, not RF)")
if __name__=="__main__":
    smoke(Path(sys.argv[1]))
