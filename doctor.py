#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only aggregate monitoring of installed NEO processes (Linux)."""
import argparse
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import time

STATE=Path("/var/lib/openwebrx-dsd-neo-plugin/manifest.json")

def read_process(pid, proc=Path("/proc")):
    path=proc/str(pid)
    # comm can contain whitespace and parentheses; fields after final ')' are fixed.
    fields=(path/"stat").read_text().rsplit(")",1)[1].split()
    return int(fields[1]), int(fields[11])+int(fields[12]), int(fields[19]), int(fields[21])

def processes(main, binaries, proc=Path("/proc")):
    found={}
    for entry in proc.iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            pid=int(entry.name)
            parent,ticks,start,rss=read_process(pid,proc)
            if parent==main and Path(os.readlink(entry/"exe")).resolve() in binaries:
                found[(pid,start)]=(ticks,max(0,rss))
        except (OSError, ValueError, IndexError):
            continue
    return found

def service():
    output=subprocess.check_output(["systemctl","show","openwebrx.service","-p","MainPID","-p","ActiveState"],text=True,timeout=10)
    data=dict(line.split("=",1) for line in output.splitlines() if "=" in line)
    if data.get("ActiveState")!="active" or int(data.get("MainPID",0))<=0:
        raise ValueError("OpenWebRX service is not active")
    return int(data["MainPID"])

def config_limit(path):
    for node in ast.parse(path.read_text()).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id=="MAX_SESSIONS":
            value=ast.literal_eval(node.value)
            if type(value) is int and 1<=value<=32:
                return value
    raise ValueError("invalid MAX_SESSIONS")

def cpu_percent(old,new,elapsed,hz):
    return 100*sum(max(0,new[k][0]-old[k][0]) for k in old.keys()&new.keys())/(elapsed*hz) if elapsed>0 else 0

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--duration",type=int,default=0,help="monitor seconds (0 = one sample)")
    ap.add_argument("--interval",type=int,default=5)
    args=ap.parse_args()
    if not 0<=args.duration<=86400 or not 1<=args.interval<=60:
        ap.error("duration 0..86400 and interval 1..60")
    if subprocess.call(["bash",str(Path(__file__).resolve().parent/"check.sh")]):
        return 1
    manifest=json.loads(STATE.read_text())
    binaries={Path(manifest[key]).resolve() for key in ("binary","p25p2_binary","tetra_binary")}
    if manifest.get("control_binary"): binaries.add(Path(manifest["control_binary"]).resolve())
    limit=config_limit(Path(manifest["root"])/"csdr/module/dsd_neo_config.py")
    pid=service()
    print(f"Plugin {manifest['plugin_version']} | OpenWebRX+ {manifest['version']} | session limit {limit}",flush=True)
    print("Only direct decoder children matching the manifest; CPU = total % of one core; RSS = summed MiB.",flush=True)
    hz=os.sysconf("SC_CLK_TCK"); page=os.sysconf("SC_PAGE_SIZE")
    started=time.monotonic(); last=started; prev={}; peak=0
    while True:
        if service()!=pid:
            raise ValueError("OpenWebRX service restarted during observation")
        now=time.monotonic()
        current=processes(pid,binaries)
        peak=max(peak,len(current))
        cpu=f"{cpu_percent(prev,current,now-last,hz):.1f}%" if prev.keys()==current.keys() and now>last else "n/a"
        memory=sum(rss for _,rss in current.values())*page/1048576
        print(f"{now-started:7.1f}s | decoders {len(current)}/{limit} | CPU {cpu} | RSS {memory:.1f} MiB",flush=True)
        if now-started>=args.duration: break
        prev=current; last=now
        time.sleep(min(args.interval,max(0,args.duration-(now-started))))
    print(f"Peak concurrent decoders: {peak}; {'ABOVE LIMIT' if peak>limit else 'within limit'}")
    return int(peak>limit)

if __name__=="__main__":
    try:
        sys.exit(main())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:
        print("ERROR:",e,file=sys.stderr);sys.exit(2)
