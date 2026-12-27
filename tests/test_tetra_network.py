"""Check pinned anchor application and run native helper logic with test doubles."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
from patch_tetra_monitor import patch
from patch_tetra_network import patch as network_patch
import test_plugin
from test_plugin import meta

class NetworkNative(unittest.TestCase):
    def test_native_helpers(self):
        src=os.environ.get("DSD_TEST_TETRA_TREE")
        if not src: self.skipTest("pinned source unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"src"
            shutil.copytree(src,root)
            patch(root); network_patch(root)
            h=root/"include/dsd-neo/core/tetra_publication.h"
            m=root/"src/protocol/tetra"
            mac=(m/"tetra_mac.c").read_text()
            mle=(m/"tetra_mle.c").read_text()
            f=Path(tmp)/"test.c"
            f.write_text(r"""
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include "tetra_publication.h"
#include "tetra_mle_pdu.h"
typedef struct {dsd_tetra_publication tetra_pub;unsigned epoch,symbolcnt;int proven,current;} dsd_state;
typedef struct {long dl_carrier_hz;int dmo,uplink;} tetra_state_t;
typedef struct {dsd_state* state;tetra_state_t* ts;int* sdu;} mle_ctx;
static unsigned tetra_confirm_carrier_epoch(dsd_state*s){return s->epoch;}
static int tetra_confirm_carrier_proven(dsd_state*s){return s->proven;}
static int tetra_confirm_burst_current(dsd_state*s){return s->current;}
static int tetra_mac_sdu_other_cell(int*s){return *s;}
"""+mac[mac.index("static uint32_t\nowrx_control_ul"):mac.index("static int\napply_sysinfo")]+mle[mle.index("static uint32_t\nowrx_neighbor_hz"):mle.index("static void\nmle_report_nwrk_broadcast")]+r"""
int main(void){
 assert(owrx_control_ul(461293750,4,4,0)==456293750);
 assert(owrx_control_ul(393825000,3,0,0)==383825000);
 assert(owrx_control_ul(393825000,3,4,1)==411825000);
 assert(owrx_control_ul(393825000,3,6,0)==0);
 assert(owrx_control_ul(400000000,4,2,0)==400000000);
 assert(owrx_control_ul(10,4,0,0)==0);
 dsd_state s={0}; tetra_state_t t={0}; int other=0; mle_ctx ctx={&s,&t,&other};
 tetra_mle_nwrk_broadcast b={0};
 s.epoch=9;s.proven=1;s.current=1;
 t.dl_carrier_hz=400000000;s.tetra_pub.owrx_plan_dl=400000000;
 s.tetra_pub.owrx_plan_epoch=9;s.tetra_pub.owrx_plan_band=4;s.tetra_pub.owrx_plan_offset=0;
 b.network_time_valid=1;b.network_time=UINT64_C(1234)<<24;
 b.neighbor_count_valid=1;b.neighbor_count=2;
 b.neighbor[0].cell_id=2;b.neighbor[0].main_carrier=40;
 b.neighbor[1].cell_id=3;b.neighbor[1].main_carrier=10;
 b.neighbor[1].owrx_extension_present=1;b.neighbor[1].owrx_extension=(3<<6)|(2<<4);
 owrx_note_network(&ctx,&b);
 assert(s.tetra_pub.owrx_bcast_known&&s.tetra_pub.owrx_time_known);
 assert(s.tetra_pub.owrx_neighbor_dl[0]==401000000);
 assert(s.tetra_pub.owrx_neighbor_dl[1]==300243750);
 other=1;b.neighbor_count=0;owrx_note_network(&ctx,&b);assert(s.tetra_pub.owrx_neighbors_count==2);
 other=0;t.dmo=1;owrx_note_network(&ctx,&b);assert(s.tetra_pub.owrx_neighbors_count==2);
 t.dmo=0;s.epoch=10;b.neighbor_count=2;owrx_note_network(&ctx,&b);assert(!s.tetra_pub.owrx_neighbor_dl[0]);
 return 0;
}
""")
            subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-I",str(h.parent),"-I",str(m),str(f),"-o",str(Path(tmp)/"test")],check=True)
            subprocess.run([str(Path(tmp)/"test")],check=True)
            self.assertIn('dsd_json_kv_u64(w,"schema",2)',(root/"src/api/api_feed.c").read_text())

class NetworkSanitizer(unittest.TestCase):
    def test_optional_and_invalid(self):
        def norm(**kw):
            return meta.normalize_tetra_system({"type":"system","owrx_tetra":{"schema":2,"mode":1,**kw}})
        d=norm(network_time_raw=(43201<<24)|0x800708,
               neighbors=[{"cell":2,"carrier":100,"dl_hz":400000000,"extra":"ignored"}],
               uplink_hz=390000000,cell_load=0)
        self.assertEqual(d["network_utc_seconds"],86402)
        self.assertEqual(d["network_offset_seconds"],-3600)
        self.assertEqual(d["neighbors"],[{"cell":2,"carrier":100,"dl_hz":400000000}])
        self.assertEqual(d["uplink_hz"],390000000)
        self.assertIsNone(norm(network_time_raw=0xffffffffffff)["network_utc_seconds"])
        self.assertIsNone(norm(network_time_raw=(1<<24)|0x7fffff)["network_offset_seconds"])
        self.assertIsNone(norm()["neighbors"])
        self.assertEqual(norm(neighbors=[])["neighbors"],[])
        self.assertIsNone(norm(neighbors=[{}]*8)["neighbors"])
        self.assertIsNone(norm(mode=4,neighbors=[],uplink_hz=390000000)["uplink_hz"])
