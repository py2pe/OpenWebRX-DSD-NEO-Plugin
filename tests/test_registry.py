import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("gpsmanager",BASE/"gps-manager.py")
manager=importlib.util.module_from_spec(spec)
spec.loader.exec_module(manager)
from dsd_neo_registry import snapshot

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"gps_radios.json"
    def tearDown(self):
        self.temp.cleanup()
    def run_cmd(self,*args,expect=0):
        p=subprocess.run([sys.executable,str(BASE/"gps-manager.py"),"--registry",str(self.path),*args],capture_output=True,text=True)
        self.assertEqual(p.returncode,expect,p.stdout+p.stderr)
        return p.stdout
    def test_lifecycle_hot_reload_and_family(self):
        self.run_cmd("init")
        self.assertEqual(snapshot(self.path,"DMR"),(1,frozenset()))
        self.run_cmd("add","dmr","1001","400000000","--name","Unidade A")
        self.assertEqual(snapshot(self.path,"DMR"),(2,{(1001,400000000)}))
        self.assertEqual(snapshot(self.path,"P25"),(2,set()))
        self.run_cmd("add","p25","1001","400000000")
        self.assertIn("Unidade A",self.run_cmd("list"))
        status=self.run_cmd("status")
        self.assertIn("DMR: 1",status)
        self.assertIn("P25: 1",status)
        self.assertNotIn("1001",status)
        before=self.path.read_bytes()
        self.run_cmd("add","dmr","1001","400000000",expect=2)
        self.run_cmd("init",expect=2)
        self.assertEqual(self.path.read_bytes(),before)
        self.run_cmd("remove","dmr","1001","400000000")
        self.assertEqual(snapshot(self.path,"DMR"),(4,set()))
        self.assertEqual(snapshot(self.path,"P25"),(4,{(1001,400000000)}))
    def test_fail_closed(self):
        self.run_cmd("init")
        self.run_cmd("add","dmr","1001","400000000")
        self.path.chmod(0o666)
        self.assertEqual(snapshot(self.path,"DMR"),(None,set()))
        self.path.chmod(0o644)
        self.path.write_text("{bad")
        self.assertEqual(snapshot(self.path,"DMR"),(None,set()))
        self.path.unlink()
        self.assertEqual(snapshot(self.path,"DMR"),(None,set()))
    def test_verified_migration(self):
        config=self.path.with_name("config.py")
        config.write_text("GPS_RADIOS = ((1001,400000000),)\nGPS_P25_RADIOS = ((2002,410000000),)\n")
        manifest=self.path.with_name("manifest.json")
        manifest.write_text(json.dumps({"plugin_version":"0.5.1","files":{"csdr/module/dsd_neo_config.py":{"installed":hashlib.sha256(config.read_bytes()).hexdigest()}}}))
        data=manager.migrate(config,manifest)
        self.assertEqual(len(data["radios"]),2)
        self.assertEqual(data["radios"][1]["family"],"P25")
        config.write_text(config.read_text()+"# changed\n")
        with self.assertRaises(ValueError): manager.migrate(config,manifest)
