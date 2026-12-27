#!/usr/bin/env python3
"""Require schema 2 over authenticated local API, using synthetic IQ silence."""
import json, os, secrets, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path

def send(sock,obj):
    sock.sendall(json.dumps(obj).encode()+b"\n")
def read(stream):
    data=stream.readline(262146)
    if not data.endswith(b"\n") or len(data)>262145:
        raise RuntimeError("invalid API frame")
    return json.loads(data)

def run(binary, flag):
    env={k:v for k,v in os.environ.items() if not k.startswith("DSD_") and k!="LD_LIBRARY_PATH"}
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as srv, socket.socket() as reserve:
        srv.bind(("127.0.0.1",0));srv.listen(1);srv.settimeout(.3)
        reserve.bind(("127.0.0.1",0));port=reserve.getsockname()[1];reserve.close()
        token=secrets.token_hex(32);path=Path(tmp)/"token";path.write_text(token+"\n");path.chmod(0o600)
        cmd=[str(binary),"--no-config","--frontend","none",flag,"-i",
             f"iqtcp:127.0.0.1:{srv.getsockname()[1]}:72000:cf32:400000000","-o","-",
             "--api",str(port),"--api-bind","127.0.0.1","--api-token-file",str(path)]
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
        stop=threading.Event()
        def iq():
            try:
                while not stop.is_set() and proc.poll() is None:
                    try: conn,_=srv.accept();break
                    except socket.timeout: continue
                else: return
                with conn:
                    conn.settimeout(1)
                    while not stop.is_set():
                        conn.sendall(bytes(7200*8))
                        stop.wait(.1)
            except OSError: pass
        thread=threading.Thread(target=iq,daemon=True);thread.start()
        try:
            deadline=time.monotonic()+15
            while time.monotonic()<deadline and proc.poll() is None:
                try: sock=socket.create_connection(("127.0.0.1",port),timeout=.5); break
                except OSError: time.sleep(.15)
            else: raise RuntimeError("TETRA API did not start")
            with sock,sock.makefile("rb") as stream:
                sock.settimeout(5)
                hello=read(stream)
                if hello.get("type")!="welcome" or hello.get("auth_required") is not True: raise RuntimeError("unexpected API welcome")
                send(sock,{"id":1,"cmd":"auth","params":{"token":token}})
                if read(stream).get("ok") is not True: raise RuntimeError("API authentication failed")
                send(sock,{"id":2,"cmd":"subscribe","params":{"topics":["system"]}})
                deadline=time.monotonic()+12
                while time.monotonic()<deadline:
                    msg=read(stream)
                    if msg.get("id")==2 and msg.get("ok") is not True: raise RuntimeError("subscription refused")
                    if msg.get("type")=="system":
                        t=msg.get("owrx_control",{})
                        if not t: continue
                        keys=("dmr_signal","dmr_tscc","p25_tsbk","p25_lcch","tetra_main")
                        if t.get("schema")!=1 or t.get("channels_schema")!=1 or t.get("channels")!=[] or any(type(t.get(k)) is not int or t[k]!=0 for k in keys):
                            raise RuntimeError("control schema unavailable or false evidence on silence")
                        print("Control schema 1 + channels schema 1 / silence:",flag,"OK")
                        return
                raise RuntimeError("TETRA system telemetry timed out")
        finally:
            stop.set()
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
            thread.join(timeout=2)
if __name__=="__main__":
    for flag in ("-fa","-fT"): run(Path(sys.argv[1]),flag)
