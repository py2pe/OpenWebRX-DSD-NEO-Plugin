"""Verify exact source anchors and compile extracted routing helpers against a tiny C harness.
Not a full DSD-NEO build or RF test."""
from pathlib import Path
import os, subprocess, tempfile, unittest, sys
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import patch_stereo

class StrictRoutingTests(unittest.TestCase):
    def test_source_anchor_failure(self):
        with self.assertRaises(ValueError): patch_stereo.patch("unrelated source")

    def test_exact_source_and_c_harness(self):
        path=os.environ.get("DSD_TEST_AUDIO_SOURCE")
        if not path:
            self.skipTest("set DSD_TEST_AUDIO_SOURCE to pinned upstream mixer file")
        source=Path(path).read_text()
        patched=patch_stereo.patch(source)
        self.assertEqual(patched.count(patch_stereo.MARKER),2)
        with self.assertRaises(ValueError): patch_stereo.patch(patched)
        def get_function(name):
            a=patched.index("static int\n"+name+"(")
            begin=patched.index("{",a)
            depth=1
            for i in range(begin+1,len(patched)):
                if patched[i]=="{": depth+=1
                elif patched[i]=="}":
                    depth-=1
                    if not depth: return patched[a:i+1]
            raise AssertionError(name)
        harness="""
#include <assert.h>
typedef struct { int pulse_digi_out_channels, dmr_mono, dmr_mono_slot, slot1_on, slot2_on; } dsd_opts;
typedef struct { int dmrburstL, dmrburstR, synctype, dmr_mono_slot; } dsd_state;
#define DSD_SYNC_IS_DMR(x) (1)
static int dsd_dmr_preferred_slot_fills_both(const dsd_state *s,int p,int l,int r) { (void)s;(void)p;(void)l;(void)r;return -1; }
""" + "\n".join(get_function(n) for n in patch_stereo.HELPERS) + """
int main(void) {
  dsd_opts o={2,0,0,1,1}; dsd_state s={16,0,0,0};
  for(int p=0;p<3;p++) for(int l=0;l<2;l++) for(int r=0;r<2;r++) {
    assert(dsd_ss3_should_copy_right_to_left(&o,&s,p,l,r)==0);
    assert(dsd_ss3_should_copy_left_to_right(&o,&s,p,l,r)==0);
  }
  o.pulse_digi_out_channels=1;
  assert(dsd_ss3_should_copy_left_to_right(&o,&s,2,0,1)==1);
  assert(dsd_ss3_should_copy_right_to_left(&o,&s,2,1,0)==1);
  return 0;
}
"""
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"test.c"; p.write_text(harness); out=p.with_suffix("")
            subprocess.run(["cc","-std=c99","-Wall","-Wextra",str(p),"-o",str(out)],check=True)
            subprocess.run([str(out)],check=True)
