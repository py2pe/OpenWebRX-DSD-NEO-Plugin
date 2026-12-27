#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Local SSH-only management of explicitly authorized radio IDs."""
import argparse
import ast
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parent / "plugin"))
from dsd_neo_registry import DEFAULT_REGISTRY, validate, read_registry

CONFIG = Path("/usr/lib/python3/dist-packages/csdr/module/dsd_neo_config.py")
MANIFEST = Path("/var/lib/openwebrx-dsd-neo-plugin/manifest.json")

def entry(family, source, hz, name=""):
    return {"family":family.upper(), "id":source, "hz":hz, "name":name}

def migrate(config=CONFIG, manifest=MANIFEST):
    raw=config.read_bytes()
    m=json.loads(manifest.read_text())
    if m.get("plugin_version") != "0.5.1" or m["files"]["csdr/module/dsd_neo_config.py"]["installed"] != hashlib.sha256(raw).hexdigest():
        raise ValueError("v0.5.1 config does not match its installed manifest")
    vals={}
    for node in ast.parse(raw).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            key=node.targets[0].id
            if key in ("GPS_RADIOS","GPS_P25_RADIOS"):
                vals[key]=ast.literal_eval(node.value)
    if set(vals)!={"GPS_RADIOS","GPS_P25_RADIOS"}:
        raise ValueError("missing v0.5.1 GPS lists")
    radios=[]
    for key,family in (("GPS_RADIOS","DMR"),("GPS_P25_RADIOS","P25")):
        for source,hz in vals[key]:
            radios.append(entry(family,source,hz))
    return validate({"schema":1,"revision":1,"radios":radios})

def save(path,data):
    validate(data)
    fd,tmp=tempfile.mkstemp(prefix=".gps-",dir=path.parent)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(data,f,indent=2,ensure_ascii=False)
            f.write("\n");f.flush();os.fsync(f.fileno())
            os.fchmod(f.fileno(),0o644)
        os.replace(tmp,path)
        d=os.open(path.parent,os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry",type=Path,default=DEFAULT_REGISTRY,help=argparse.SUPPRESS)
    sub=parser.add_subparsers(dest="cmd",required=True)
    sub.add_parser("init",help="initialize empty registry (no overwrite)")
    sub.add_parser("migrate",help="copy existing v0.5.1 authorization list (before uninstall)")
    sub.add_parser("list",help="list authorized radios")
    sub.add_parser("status",help="validate registry and show counts without IDs")
    for cmd in ("add","remove"):
        p=sub.add_parser(cmd)
        p.add_argument("family",choices=["dmr","p25"])
        p.add_argument("id",type=int)
        p.add_argument("hz",type=int)
        if cmd=="add": p.add_argument("--name",default="")
    args=parser.parse_args(argv)
    path=args.registry
    if path==DEFAULT_REGISTRY and os.geteuid()!=0:
        raise ValueError("run with sudo/root")
    if args.cmd in ("init","migrate"):
        path.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    # A symlinked or writable registry directory must not be used.
    st=path.parent.lstat()
    if path.parent.is_symlink() or st.st_mode & 0o022 or (path==DEFAULT_REGISTRY and st.st_uid!=0):
        raise ValueError("unsafe registry directory")
    fd=os.open(path.with_name(".gps.lock"),os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        if args.cmd in ("init","migrate"):
            if path.exists() or path.is_symlink():
                raise ValueError("registry already exists; not overwritten")
            data=migrate() if args.cmd=="migrate" else {"schema":1,"revision":1,"radios":[]}
            save(path,data)
            print("GPS registry ready:", len(data["radios"]), "radios")
            return 0
        data=read_registry(path)
        if args.cmd=="status":
            print("GPS registry: valid")
            print("Revision:",data["revision"])
            for family in ("DMR","P25"):
                print(family+":",sum(r["family"]==family for r in data["radios"]))
            print("Total:",len(data["radios"]))
            return 0
        if args.cmd=="list":
            for r in data["radios"]:
                print(r["family"],r["id"],r["hz"],r["name"],sep="\t")
            print("Total:",len(data["radios"]))
            return 0
        requested=entry(args.family,args.id,args.hz,getattr(args,"name",""))
        validate({"schema":1,"revision":1,"radios":[requested]})
        key=lambda r:(r["family"],r["id"],r["hz"])
        found=next((r for r in data["radios"] if key(r)==key(requested)),None)
        if args.cmd=="add":
            if found is not None: raise ValueError("radio already registered")
            data["radios"].append(requested)
        else:
            if found is None: raise ValueError("radio not registered")
            data["radios"].remove(found)
        data["revision"]+=1
        save(path,data)
        print("Updated:",args.cmd,requested["family"],requested["id"],requested["hz"])
        return 0
    finally:
        os.close(fd)

if __name__=="__main__":
    try: sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as e:
        print("ERROR:",e,file=sys.stderr)
        sys.exit(2)
