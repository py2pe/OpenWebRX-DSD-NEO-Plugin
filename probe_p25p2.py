#!/usr/bin/env python3
"""Verify the isolated binary actually connects to a local raw IQ server."""
import os, socket, subprocess, sys, time
from pathlib import Path

def smoke(binary):
    env={k:v for k,v in os.environ.items() if not k.startswith("DSD_") and k!="LD_LIBRARY_PATH"}
    with socket.socket() as server:
        server.bind(("127.0.0.1",0));server.listen(1);server.settimeout(.25)
        port=server.getsockname()[1]
        cmd=[str(binary),"--no-config","--frontend","none","-f2","-i",
             f"iqtcp:127.0.0.1:{port}:48000:cf32","-o","-","-V","3","-z","2"]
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
                    conn.sendall(bytes(4800*8))
                    time.sleep(.05)
                    if proc.poll() is not None: raise RuntimeError("P25p2 IQ input exited")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
    print("P25p2 raw IQ loopback connection: OK (synthetic silence, not RF)")
if __name__=="__main__":
    smoke(Path(sys.argv[1]))
