"""Apply to pinned source files and compile the extracted monitor helpers with test doubles."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
from patch_tetra_monitor import patch

class NativePatchTest(unittest.TestCase):
    def test_anchors_and_four_slot_native_logic(self):
        src=os.environ.get("DSD_TEST_TETRA_TREE")
        if not src: self.skipTest("pinned upstream source tree not supplied")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"src";shutil.copytree(src,root)
            patch(root)
            h=root/"include/dsd-neo/core/tetra_publication.h"
            t=(root/"src/protocol/tetra/tetra.c").read_text()
            helper=t[t.index("static void\nowrx_tetra_clear_slots"):t.index("static void\ntetra_process_ndb")]
            harness=r"""
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include "tetra_publication.h"
enum {DSD_RXID_FAMILY_TETRA=6,DSD_RXID_TETRA_NET=1,TETRA_CALLS_MAX=8,TETRA_CALL_FREE=0,TETRA_CALL_CEASED=4,TETRA_CALL_F_USAGE_MARKER=4};
enum { TETRA_DL_UNALLOCATED=0,TETRA_DL_COMMON_CONTROL,TETRA_DL_ASSIGNED_CONTROL,TETRA_DL_COMMON_ASSIGNED_CONTROL,TETRA_DL_TRAFFIC };
typedef struct {long freq_hz;uint8_t up_down,timeslots,cell_change;} alloc_t;
typedef struct {uint8_t phase,flags,usage_marker;double alloc_m;alloc_t alloc;uint16_t call_id;uint32_t talker_ssi,called_ssi;} tetra_call_t;
typedef struct {uint8_t tdma_valid,dmo,uplink,tn,fn,mn,hyperframe_valid;uint16_t hyperframe;long rx_tuned_hz;struct{tetra_call_t call[8];} calls;} tetra_state_t;
typedef struct {unsigned family,valid;} dsd_received_identity;
typedef struct {dsd_tetra_publication tetra_pub;dsd_received_identity rx_id;uint32_t symbolcnt,epoch;int current;} dsd_state;
static uint32_t tetra_confirm_carrier_epoch(const dsd_state*s){return s->epoch;}
static int tetra_confirm_burst_current(const dsd_state*s){return s->current;}
static int tetra_tdma_control_frame(const tetra_state_t*s){return s->fn==18;}
static int tetra_access_assign_dl_usage(uint16_t p,uint8_t*m){*m=10;return p;}
"""
            main=r"""
int main(void){
 dsd_state s={0};tetra_state_t t={0};s.epoch=1;s.current=1;s.symbolcnt=100;
 s.rx_id.family=6;s.rx_id.valid=1;s.tetra_pub.mode=1;t.tdma_valid=1;t.fn=2;t.mn=3;t.rx_tuned_hz=400000000;
 for(unsigned i=1;i<=4;i++){t.tn=i;owrx_tetra_note_aach(&s,&t,1,(uint16_t)(i==1||i==3?TETRA_DL_TRAFFIC:i==2?TETRA_DL_COMMON_CONTROL:TETRA_DL_UNALLOCATED),1,i);}
 tetra_call_t*c=&t.calls.call[0];c->phase=3;c->flags=4;c->usage_marker=10;c->alloc.freq_hz=400000000;c->alloc.up_down=1;c->alloc.timeslots=8;c->call_id=12;c->called_ssi=99;c->talker_ssi=123;
 owrx_tetra_publish_slots(&s,&t,&s.tetra_pub);
 assert(s.tetra_pub.owrx_usage[0]==5&&s.tetra_pub.owrx_usage[1]==2&&s.tetra_pub.owrx_usage[2]==5&&s.tetra_pub.owrx_usage[3]==1);
 assert(s.tetra_pub.owrx_call_known[0]&&s.tetra_pub.owrx_call_id[0]==12&&!s.tetra_pub.owrx_call_known[2]);
 c->alloc.freq_hz=400025000;owrx_tetra_publish_slots(&s,&t,&s.tetra_pub);assert(!s.tetra_pub.owrx_call_known[0]);
 s.symbolcnt+=18001;owrx_tetra_publish_slots(&s,&t,&s.tetra_pub);assert(!s.tetra_pub.owrx_usage[0]);
 t.tn=1;owrx_tetra_note_aach(&s,&t,1,4,1,1);s.epoch=2;owrx_tetra_publish_slots(&s,&t,&s.tetra_pub);assert(!s.tetra_pub.owrx_usage[0]);
 return 0;
}
"""
            f=Path(tmp)/"test.c";f.write_text(harness+helper+main)
            subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-I",str(h.parent),str(f),"-o",str(Path(tmp)/"test")],check=True)
            subprocess.run([str(Path(tmp)/"test")],check=True)
            api=(root/"src/api/api_feed.c").read_text()
            self.assertIn('owrx_encode_tetra(&w, state);',api)
            self.assertIn('dsd_json_kv_u64(w,"schema",1)',api)
            with self.assertRaises(ValueError): patch(root)
