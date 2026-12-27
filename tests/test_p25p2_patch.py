from pathlib import Path
import os,subprocess,tempfile,unittest,sys
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import patch_p25p2

class P25P2RoutingTests(unittest.TestCase):
    def test_anchor(self):
        with self.assertRaises(ValueError): patch_p25p2.patch("unrelated")
    def test_c_harness(self):
        path=os.environ.get("DSD_TEST_P25P2_SOURCE")
        if not path: self.skipTest("set DSD_TEST_P25P2_SOURCE")
        source=patch_p25p2.patch(Path(path).read_text())
        with self.assertRaises(ValueError): patch_p25p2.patch(source)
        a=source.index("static void\nemit_block(")
        b=source.index("// @p verdict",a)
        func=source[a:b]
        harness="""
#include <string.h>
#include <assert.h>
#define BLOCK_FRAMES 160
#define DSD_MEMCPY memcpy
typedef struct {int pulse_digi_out_channels;} dsd_opts;
typedef struct {struct {int mono_limiter;} p25p2_playout;} dsd_state;
typedef struct {struct {short s16[160];} pcm; int fresh;} dsd_p25p2_playout_entry;
static short result[320];
static void audio_mix_interleave_stereo_s16(const short*l,const short*r,int n,int ml,int mr,short*out) {
    for(int i=0;i<n;i++){out[2*i]=ml?0:l[i];out[2*i+1]=mr?0:r[i];}
}
static void audio_mix_mono_sum_s16(const short*l,const short*r,int n,int al,int ar,int*lim,short*out){
    (void)lim;for(int i=0;i<n;i++)out[i]=(al?l[i]:0)+(ar?r[i]:0);
}
static void dsd_output_s16_block(const dsd_opts*o,dsd_state*s,const short*p,int n,int channels){
    (void)o;(void)s;memcpy(result,p,n*channels*sizeof(short));
}
static void write_static_wav(const dsd_opts*o,const short*p,dsd_p25p2_playout_entry*e[2],const int a[2]){
    (void)o;(void)p;(void)e;(void)a;
}
"""+func+"""
int main(void){
    dsd_opts o={2};dsd_state s={0};dsd_p25p2_playout_entry l={0},r={0};
    l.pcm.s16[0]=111;r.pcm.s16[0]=-222;l.fresh=r.fresh=1;
    dsd_p25p2_playout_entry*e[2]={&l,&r};
    for(int m=0;m<4;m++){
        int audible[2]={m&1,!!(m&2)};
        emit_block(&o,&s,e,audible);
        assert(result[0]==(audible[0]?111:0));
        assert(result[1]==(audible[1]?-222:0));
    }
    o.pulse_digi_out_channels=1;int a[2]={1,1};
    emit_block(&o,&s,e,a);assert(result[0]==-111);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.c";p.write_text(harness);out=p.with_suffix("")
            subprocess.run(["cc","-std=c99","-Wall","-Wextra",str(p),"-o",str(out)],check=True)
            subprocess.run([str(out)],check=True)
