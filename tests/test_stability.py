import os
from pathlib import Path
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from test_plugin import BASE, neo, Reader, Writer
import doctor

class StabilityTests(unittest.TestCase):
    def test_four_mixed_sessions_repeated(self):
        count=int(os.environ.get("NEO_STRESS_CYCLES","6"))
        self.assertTrue(1<=count<=1000)
        with patch.object(neo,"_LIMIT",threading.BoundedSemaphore(4)):
            for _ in range(count):
                items=[neo.DsdNeoModule(),neo.P25NeoModule(),neo.P25P2NeoModule(),neo.TetraNeoModule(),neo.DsdNeoModule()]
                procs=[]
                tokens=[]
                try:
                    for item in items:
                        item.reader,item.writer,item.metaWriter=Reader(),Writer(),Writer()
                        item.setDialFrequency(400000000)
                        item.start()
                        if item.process:
                            procs.append(item.process)
                            tokens.append(Path(item._meta.token_file))
                    self.assertEqual(len(procs),4)
                    self.assertIsNone(items[-1].process)
                    self.assertEqual(len(set(tokens)),4)
                    for item in items[:4]:
                        data=struct.pack("<ff",.25,-.5) if isinstance(item,neo.P25P2NeoModule) else struct.pack("<h",37)
                        item.reader.q.put(data)
                    for item,expected in zip(items,[struct.pack("<hh",37,37),struct.pack("<h",37),struct.pack("<hh",250,-500),struct.pack("<h",250)]):
                        self.assertEqual(item.writer.collect(len(expected)),expected)
                    items[0].reader.q.put(None)
                    procs[0].wait(timeout=3)
                    deadline=time.monotonic()+3
                    while tokens[0].exists() and time.monotonic()<deadline: time.sleep(.01)
                    self.assertFalse(tokens[0].exists())
                    self.assertTrue(all(p.poll() is None for p in procs[1:]))
                finally:
                    for item in items: item.stop()
                self.assertTrue(all(p.poll() is not None for p in procs))
                self.assertTrue(all(not t.exists() for t in tokens))
                self.assertTrue(all(not t.is_alive() for i in items for t in i._threads))
                self.assertTrue(all(not i._reserved for i in items))
            for _ in range(4): self.assertTrue(neo._LIMIT.acquire(blocking=False))
            self.assertFalse(neo._LIMIT.acquire(blocking=False))
            for _ in range(4): neo._LIMIT.release()

    def test_bootstrap_dry_run_and_arguments(self):
        script=str(BASE/"bootstrap.sh")
        out=subprocess.check_output(["bash",script,"--dry-run","--jobs","3"],text=True)
        self.assertIn("no network, package or file changes",out)
        self.assertNotEqual(subprocess.run(["bash",script,"--jobs","0"],capture_output=True).returncode,0)
        self.assertNotEqual(subprocess.run(["bash",script,"--owrx-package-version","--bad arg"],capture_output=True).returncode,0)

    def test_doctor_stat_and_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            entry=root/"123";entry.mkdir()
            fields=["S"]+["0"]*22
            for idx,v in ((1,42),(11,12),(12,8),(19,99),(21,15)): fields[idx]=str(v)
            (entry/"stat").write_text("123 (foo ) bar) "+" ".join(fields))
            binary=root/"dsd-neo";binary.touch();(entry/"exe").symlink_to(binary)
            self.assertEqual(doctor.processes(42,{binary},root),{(123,99):(20,15)})
            self.assertEqual(doctor.processes(41,{binary},root),{})
            self.assertEqual(doctor.cpu_percent({(123,99):(20,15)},{(123,99):(70,15)},1,100),50)
            config=root/"config.py";config.write_text("MAX_SESSIONS = 4\n")
            self.assertEqual(doctor.config_limit(config),4)
