import os, shutil, tempfile, unittest, subprocess
from pathlib import Path
from patch_tetra_monitor import patch as monitor
from patch_tetra_network import patch as network
from patch_control_monitor import patch
class ControlPatchTests(unittest.TestCase):
    def test_pinned_source_anchors(self):
        src=os.environ.get("DSD_TEST_TETRA_TREE")
        if not src: self.skipTest("set DSD_TEST_TETRA_TREE")
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"src"
            shutil.copytree(src,p)
            monitor(p); network(p); patch(p)
            api=(p/"src/api/api_feed.c").read_text()
            self.assertIn('owrx_encode_control(&w, state);',api)
            self.assertIn('id->fresh & id->valid',api)
            with self.assertRaises(ValueError): patch(p)
            source=(p/"src/core/util/received_identity.c").read_text()
            a=source.index("static const dsd_state* owrx_owner;")
            b=source.index("static void\nrxid_set",a)
            helper=source[a:b]
            harness=Path(temp)/"control.c"
            harness.write_text(r"""
#include <stdint.h>
#include <string.h>
#include <assert.h>
#define DSD_MEMSET memset
enum { DSD_RXID_FAMILY_DMR=1, DSD_RXID_FAMILY_P25=2, DSD_RXID_FAMILY_TETRA=6 };
enum { OWRX_DMR_SIGNAL, OWRX_DMR_TSCC, OWRX_P25_TSBK, OWRX_P25_LCCH, OWRX_TETRA_MAIN, OWRX_CONTROL_COUNT };
typedef struct { uint32_t epoch; uint8_t family; } dsd_received_identity;
typedef struct { dsd_received_identity rx_id; int lost; } dsd_state;
static dsd_received_identity* rxid_record(dsd_state* s) { return s && !s->lost ? &s->rx_id : 0; }
"""+helper+r"""
int main(void) {
  dsd_state s={{1,DSD_RXID_FAMILY_DMR},0}, other={{1,DSD_RXID_FAMILY_DMR},0};
  owrx_control_note(&s, OWRX_DMR_TSCC);
  owrx_control_note(&s, OWRX_DMR_TSCC);
  assert(owrx_control_count(&s,OWRX_DMR_TSCC)==2);
  assert(owrx_control_count(&other,OWRX_DMR_TSCC)==0);
  owrx_control_note(&s, OWRX_P25_TSBK);
  assert(owrx_control_count(&s,OWRX_P25_TSBK)==0);
  s.lost=1; owrx_control_note(&s, OWRX_DMR_TSCC);
  assert(owrx_control_count(&s,OWRX_DMR_TSCC)==2);
  s.lost=0; s.rx_id.epoch++;
  assert(owrx_control_count(&s,OWRX_DMR_TSCC)==0);
  s.rx_id.family=DSD_RXID_FAMILY_P25;
  owrx_control_note(&s, OWRX_P25_LCCH);
  assert(owrx_control_count(&s,OWRX_P25_LCCH)==1);
  assert(owrx_control_count(&s,OWRX_P25_TSBK)==0);
  return 0;
}
""")
            exe=Path(temp)/"control"
            subprocess.run(["gcc","-std=c11","-Wall","-Wextra","-Werror",str(harness),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)

