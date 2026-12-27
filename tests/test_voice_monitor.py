import os, shutil, tempfile, subprocess, unittest
from pathlib import Path
from test_plugin import control
from patch_tetra_monitor import patch as monitor
from patch_tetra_network import patch as network
from patch_control_monitor import patch as controls
from patch_voice_monitor import patch

class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.now=100
        self.e=control.ControlEvidence(400000000,lambda:self.now)

    def row(self,**kw):
        return dict(dict(kind=1,channel=0x1234,slot=1,slots=2,hz=410000000,seq=1),**kw)

    def feed(self,n,rows,epoch=1,protocol="P25 P1"):
        d=dict(schema=1,family=control.FAMILY[protocol],epoch=epoch,p25_tsbk=n,p25_lcch=n,dmr_signal=n,dmr_tscc=n,tetra_main=n,channels_schema=1,channels=rows,control_hz=400000000)
        self.e.consume(dict(owrx_control=d,owrx_tetra=dict(schema=2,mode=1)),protocol)
        snap=self.e.snapshot()
        return snap["channels"] if snap else None

    def test_row_and_late_frequency(self):
        self.assertIsNone(self.feed(0,[self.row(hz=0,slots=0,slot=0)]))
        self.now+=3
        rows=self.feed(3,[self.row()])
        self.assertEqual(rows[0]["hz"],410000000)
        self.assertEqual(rows[0]["age_ms"],3000)
        self.now+=10
        self.feed(4,[self.row()])
        rows=self.feed(5,[self.row()])
        self.assertFalse(rows[0]["recent"])
        self.assertEqual(self.feed(6,[self.row(seq=2)])[0]["age_ms"],0)

    def test_epoch_reset_and_isolation(self):
        self.feed(0,[])
        self.assertEqual(len(self.feed(3,[self.row()])),1)
        self.assertIsNone(self.feed(0,[],epoch=2))
        self.assertEqual(self.feed(2,[],epoch=2),[])
        other=control.ControlEvidence(400000000,lambda:self.now)
        self.assertEqual(other.channels,{})

    def test_validation(self):
        self.feed(0,[])
        rows=self.feed(3,[self.row(source=123,keys="x"),self.row(channel=2,slot=True),self.row(channel=3,kind=5),self.row(channel=4,hz=-1)])
        self.assertEqual(len(rows),1)
        self.assertNotIn("source",rows[0])
        self.assertNotIn("keys",rows[0])
        self.assertEqual(self.feed(4,[self.row()]*25),[])

    def test_dmr_and_tetra(self):
        self.feed(0,[],protocol="DMR")
        d=self.row(kind=2,channel=1,slot=2,slots=0,hz=0)
        self.assertEqual(self.feed(2,[d],protocol="DMR")[0]["hz"],0)
        self.feed(0,[],protocol="TETRA")
        t=self.row(kind=5,channel=10,slot=12,slots=0)
        self.assertEqual(self.feed(2,[t],protocol="TETRA")[0]["slot"],12)

    def test_history_expiry(self):
        self.feed(0,[])
        self.feed(2,[self.row()])
        self.now+=121
        self.feed(3,[self.row()])
        self.assertEqual(self.feed(4,[self.row()]),[])

class NativeVoiceTests(unittest.TestCase):
    def test_native_table_and_anchors(self):
        src=os.environ.get("DSD_TEST_TETRA_TREE")
        if not src: self.skipTest("set DSD_TEST_TETRA_TREE")
        with tempfile.TemporaryDirectory() as tmp:
            tree=Path(tmp)/"src";shutil.copytree(src,tree)
            monitor(tree);network(tree);controls(tree);patch(tree)
            h=(tree/"include/dsd-neo/core/received_identity.h").read_text()
            decl=h[h.index("enum { OWRX_CH_P25"):h.index("void owrx_control_note")]
            s=(tree/"src/core/util/received_identity.c").read_text()
            native=s[s.index("/* One reader/decoder context, as for the Control Monitor counters. */"):]
            c=Path(tmp)/"test.c"
            api=(tree/"src/api/api_feed.c").read_text()
            encoder=api[api.index("static void\nowrx_encode_channels"):api.index("static void\nowrx_encode_control")]
            c.write_text("""#include <stdint.h>
#include <string.h>
#include <assert.h>
#define DSD_MEMSET memset
enum { DSD_RXID_FAMILY_DMR=1, DSD_RXID_FAMILY_P25=2, DSD_RXID_FAMILY_TETRA=6 };
typedef struct { uint32_t epoch; uint8_t family; } dsd_received_identity;
typedef struct { int populated, trust, chan_type; long base_freq, chan_spac; } p25_iden_entry_t;
typedef struct { dsd_received_identity rx_id; int lost; p25_iden_entry_t p25_iden_fdma[16], p25_iden_tdma[16]; } dsd_state;
static dsd_received_identity* rxid_record(dsd_state* s) {return s && !s->lost ? &s->rx_id : 0;}
"""+decl+native+"""
typedef struct { uint64_t hz, slots, slot; } dsd_json_writer;
static int dsd_json_kv_u64(dsd_json_writer* w,const char* key,uint64_t v) {
    if(!strcmp(key,"hz")) w->hz=v;
    if(!strcmp(key,"slots")) w->slots=v;
    if(!strcmp(key,"slot")) w->slot=v;
    return 0;
}
static int dsd_json_key(dsd_json_writer* w,const char* k) {(void)w;(void)k;return 0;}
static int dsd_json_arr_begin(dsd_json_writer* w) {(void)w;return 0;}
static int dsd_json_arr_end(dsd_json_writer* w) {(void)w;return 0;}
static int dsd_json_obj_begin(dsd_json_writer* w) {(void)w;return 0;}
static int dsd_json_obj_end(dsd_json_writer* w) {(void)w;return 0;}
static int p25_channel_type_slots_per_carrier(int t) {return t<=2?1:t==4?4:2;}
"""+encoder+"""
int main(void) {
    dsd_state a={.rx_id={1,2}}, b={.rx_id={1,2}}; owrx_channel_row r;
    owrx_channel_note(&a,OWRX_CH_P25,10,0,0);
    assert(owrx_channel_get(&a,0,&r) && r.seq==1 && r.channel==10);
    assert(!owrx_channel_get(&b,0,&r));
    owrx_channel_note(&a,OWRX_CH_P25,10,0,0);
    assert(owrx_channel_get(&a,0,&r) && r.seq==2);
    a.lost=1; owrx_channel_note(&a,OWRX_CH_P25,11,0,0); a.lost=0;
    assert(!owrx_channel_get(&a,1,&r));
    owrx_channel_note(&a,OWRX_CH_LCN,1,1,0);
    assert(!owrx_channel_get(&a,1,&r));
    for(unsigned i=0;i<30;i++) owrx_channel_note(&a,OWRX_CH_P25,100+i,0,0);
    unsigned count=0;
    for(unsigned i=0;i<OWRX_CH_MAX;i++) count+=owrx_channel_get(&a,i,&r);
    assert(count==OWRX_CH_MAX);
    a.rx_id.epoch++;
    assert(!owrx_channel_get(&a,0,&r));
    owrx_channel_note(&a,OWRX_CH_P25,12,0,0);
    assert(owrx_channel_get(&a,0,&r) && r.seq==1);
    owrx_channel_clear(&a);
    assert(!owrx_channel_get(&a,0,&r));
    owrx_channel_note(&a,OWRX_CH_P25,0x1003,0,0);
    dsd_json_writer w={0};
    owrx_encode_channels(&w,&a);
    assert(w.hz==0 && w.slots==0);
    a.p25_iden_tdma[1]=(p25_iden_entry_t){1,2,3,82000000,100};
    owrx_encode_channels(&w,&a);
    assert(w.hz==410012500 && w.slots==2 && w.slot==2);
    a.p25_iden_fdma[1]=(p25_iden_entry_t){1,2,0,81000000,100};
    owrx_encode_channels(&w,&a);
    assert(w.hz==0 && w.slots==0);
    return 0;
}
""")
            exe=Path(tmp)/"test"
            subprocess.run(["gcc","-std=c11","-Wall","-Wextra","-Werror",str(c),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
            api=(tree/"src/api/api_feed.c").read_text()
            self.assertIn("owrx_encode_channels(w, state);",api)
            self.assertIn("e->trust >= 2",api)
            with self.assertRaises(ValueError): patch(tree)
