#!/usr/bin/env python3
"""Read-only extension to the pinned TETRA monitor, after the four-slot patch."""
from pathlib import Path
from patch_tetra_monitor import replace
import sys

def patch(root):
    root=Path(root)
    h=root/"include/dsd-neo/core/tetra_publication.h"
    t=root/"src/protocol/tetra/tetra.c"
    a=root/"src/api/api_feed.c"
    m=root/"src/protocol/tetra/tetra_mac.c"
    l=root/"src/protocol/tetra/tetra_mle.c"
    bsch=root/"src/protocol/tetra/tetra_bsch.c"
    mh=root/"src/protocol/tetra/tetra_mle_pdu.h"
    hs=replace(h.read_text(),"} dsd_tetra_publication;",'''    /* Network announcements belonging to the current confirmed carrier epoch. */
    uint32_t owrx_plan_epoch, owrx_plan_dl, owrx_plan_ul;
    uint8_t owrx_plan_band, owrx_plan_offset, owrx_plan_duplex, owrx_plan_reverse;
    uint32_t owrx_bcast_epoch, owrx_bcast_seen;
    uint8_t owrx_bcast_known, owrx_time_known, owrx_neighbors_known, owrx_neighbors_count;
    uint8_t owrx_cell_load;
    uint64_t owrx_network_time;
    uint8_t owrx_neighbor_cell[7];
    uint16_t owrx_neighbor_carrier[7];
    uint32_t owrx_neighbor_dl[7];
} dsd_tetra_publication;''')
    # ETSI TS 100 392-15 table 2 (kHz); verify all reserved combinations.
    # Positive entries in band/spacing switches; code 2 is zero duplex.
    ms=replace(m.read_text(),"static int\napply_sysinfo(const mac_block* b, const tetra_mac_sysinfo* si) {",'''static uint32_t
owrx_control_ul(uint32_t dl, unsigned band, unsigned ds, unsigned reverse) {
    unsigned khz = 0;
    if (!dl || band == 0 || band > 9 || ds > 7 || reverse > 1) return 0;
    switch (ds) {
        case 0: if (band == 1) khz = 1600; else if (band >= 2 && band <= 6) khz = 10000; else return 0; break;
        case 1: switch (band) {
            case 1: khz = 4500; break; case 3: khz = 36000; break; case 4: khz = 7000; break;
            case 8: case 9: khz = 45000; break; default: return 0;
        } break;
        case 2: break;
        case 3: if (band == 3 || band == 4) khz = 8000; else if (band == 8 || band == 9) khz = 18000; else return 0; break;
        case 4: switch (band) {
            case 3: khz = 18000; break; case 4: khz = 5000; break;
            case 6: case 7: khz = 30000; break; case 9: khz = 39000; break; default: return 0;
        } break;
        case 5: if (band == 4) khz = 9500; else return 0; break;
        default: return 0;
    }
    const int64_t hz = (int64_t)dl + (reverse ? 1 : -1) * (int64_t)khz * 1000;
    return hz > 0 && hz <= UINT32_MAX ? (uint32_t)hz : 0;
}

static int
apply_sysinfo(const mac_block* b, const tetra_mac_sysinfo* si) {''')
    ms=replace(ms,"    tetra_bsch_sysinfo_cell(b->opts, b->state, dl_hz, si->mle_present, si->la);",'''    tetra_bsch_sysinfo_cell(b->opts, b->state, dl_hz, si->mle_present, si->la);
    dsd_tetra_publication* const op = &b->state->tetra_pub;
    op->owrx_plan_epoch = tetra_confirm_carrier_epoch(b->state);
    op->owrx_plan_dl = dl_hz > 0 && (uint64_t)dl_hz <= UINT32_MAX ? (uint32_t)dl_hz : 0;
    op->owrx_plan_band = si->band;
    op->owrx_plan_offset = si->offset;
    op->owrx_plan_duplex = si->duplex_spacing;
    op->owrx_plan_reverse = si->reverse;
    op->owrx_plan_ul = owrx_control_ul(op->owrx_plan_dl, si->band, si->duplex_spacing, si->reverse);''')
    mhs=replace(mh.read_text(),"    uint8_t reselect_types; /**< cell reselection types supported */",'''    uint8_t reselect_types; /**< cell reselection types supported */
    uint8_t owrx_extension_present;
    uint16_t owrx_extension;''')
    ls=replace(l.read_text(),"#include <dsd-neo/core/state_fwd.h>","#include <dsd-neo/core/state_fwd.h>\n#include <dsd-neo/core/state.h>")
    ls=replace(ls,"        (void)read_type2_elements(r, k_type2, 10, values);",'''        const unsigned present = read_type2_elements(r, k_type2, 10, values);
        n->owrx_extension_present = (uint8_t)type2_present(present, 0);
        n->owrx_extension = (uint16_t)values[0];''')
    ls=replace(ls,"static void\nmle_report_nwrk_broadcast(const mle_ctx* ctx, const tetra_mle_pdu* pdu) {",'''/* EN 300 392-2: 25 kHz carriers and 2-bit offset. Only a verified serving plan
 * or explicit neighbour extension gives a frequency, never guess from tuning. */
static uint32_t
owrx_neighbor_hz(unsigned carrier, unsigned band, unsigned offset) {
    static const int offsets[] = {0, 6250, -6250, 12500};
    if (!band || band > 9 || carrier > 4095 || offset > 3) return 0;
    const int64_t hz = (int64_t)band * 100000000 + (int64_t)carrier * 25000 + offsets[offset];
    return hz > 0 && hz <= UINT32_MAX ? (uint32_t)hz : 0;
}

static void
owrx_note_network(const mle_ctx* ctx, const tetra_mle_nwrk_broadcast* b) {
    if (!ctx->sdu || tetra_mac_sdu_other_cell(ctx->sdu) ||
        ctx->ts->dmo || ctx->ts->uplink ||
        !tetra_confirm_carrier_proven(ctx->state) || !tetra_confirm_burst_current(ctx->state)) return;
    dsd_tetra_publication* const p = &ctx->state->tetra_pub;
    const uint32_t epoch = tetra_confirm_carrier_epoch(ctx->state);
    p->owrx_bcast_epoch = epoch;
    p->owrx_bcast_seen = (uint32_t)ctx->state->symbolcnt;
    p->owrx_bcast_known = 1;
    p->owrx_cell_load = b->load;
    p->owrx_time_known = b->network_time_valid;
    p->owrx_network_time = b->network_time;
    p->owrx_neighbors_known = b->neighbor_count_valid;
    p->owrx_neighbors_count = b->neighbor_count <= 7 ? b->neighbor_count : 0;
    for (unsigned i = 0; i < p->owrx_neighbors_count; ++i) {
        const tetra_mle_ca_neighbor* n = &b->neighbor[i];
        p->owrx_neighbor_cell[i] = n->cell_id;
        p->owrx_neighbor_carrier[i] = n->main_carrier;
        p->owrx_neighbor_dl[i] = 0;
        if (n->owrx_extension_present) {
            p->owrx_neighbor_dl[i] = owrx_neighbor_hz(n->main_carrier, n->owrx_extension >> 6u,
                                                      (n->owrx_extension >> 4u) & 3u);
        } else if (p->owrx_plan_epoch == epoch && p->owrx_plan_dl &&
                   ctx->ts->dl_carrier_hz == (long)p->owrx_plan_dl) {
            p->owrx_neighbor_dl[i] = owrx_neighbor_hz(n->main_carrier, p->owrx_plan_band, p->owrx_plan_offset);
        }
    }
}

static void
mle_report_nwrk_broadcast(const mle_ctx* ctx, const tetra_mle_pdu* pdu) {''')
    ls=replace(ls,"    const tetra_mle_nwrk_broadcast* const b = &pdu->nwrk_broadcast;\n    DSD_FPRINTF",'''    const tetra_mle_nwrk_broadcast* const b = &pdu->nwrk_broadcast;
    owrx_note_network(ctx, b);
    DSD_FPRINTF''')
    ts=replace(t.read_text(),"    owrx_tetra_publish_slots(state, ts, pub);",'''    owrx_tetra_publish_slots(state, ts, pub);
    const uint32_t owrx_epoch = tetra_confirm_carrier_epoch(state);
    if (pub->mode != DSD_TETRA_MODE_TMO_DOWNLINK || pub->owrx_plan_epoch != owrx_epoch ||
        !pub->cc_known || pub->cc_freq_hz != pub->owrx_plan_dl) pub->owrx_plan_dl = 0;
    if (pub->mode != DSD_TETRA_MODE_TMO_DOWNLINK || pub->owrx_bcast_epoch != owrx_epoch ||
        (uint32_t)((uint32_t)state->symbolcnt - pub->owrx_bcast_seen) > 2160000u)
        pub->owrx_bcast_known = 0;''')
    ts=replace(ts,"    state->tetra_pub.owrx_hf_known = 0;","    state->tetra_pub.owrx_hf_known = 0;\n    state->tetra_pub.owrx_plan_dl = 0;\n    state->tetra_pub.owrx_bcast_known = 0;")
    api=replace(a.read_text(),'dsd_json_kv_u64(w,"schema",1)','dsd_json_kv_u64(w,"schema",2)')
    api=replace(api,'        if (p->cc_known) (void)dsd_json_kv_u64(w,"control_hz",p->cc_freq_hz);','''        if (p->cc_known) (void)dsd_json_kv_u64(w,"control_hz",p->cc_freq_hz);
        if (p->cc_known && p->owrx_plan_dl == p->cc_freq_hz && p->owrx_plan_dl) {
            if (p->owrx_plan_ul) (void)dsd_json_kv_u64(w,"uplink_hz",p->owrx_plan_ul);
            (void)dsd_json_kv_u64(w,"band",p->owrx_plan_band);
            (void)dsd_json_kv_u64(w,"duplex_code",p->owrx_plan_duplex);
            (void)dsd_json_kv_u64(w,"reverse",p->owrx_plan_reverse);
        }
        if (p->owrx_bcast_known && (uint32_t)((uint32_t)state->symbolcnt - p->owrx_bcast_seen) <= 2160000u) {
            (void)dsd_json_kv_u64(w,"cell_load",p->owrx_cell_load);
            if (p->owrx_time_known) (void)dsd_json_kv_u64(w,"network_time_raw",p->owrx_network_time);
            if (p->owrx_neighbors_known) {
                (void)dsd_json_key(w,"neighbors");
                (void)dsd_json_arr_begin(w);
                for (unsigned i=0; i<p->owrx_neighbors_count && i<7; ++i) {
                    (void)dsd_json_obj_begin(w);
                    (void)dsd_json_kv_u64(w,"cell",p->owrx_neighbor_cell[i]);
                    (void)dsd_json_kv_u64(w,"carrier",p->owrx_neighbor_carrier[i]);
                    if (p->owrx_neighbor_dl[i]) (void)dsd_json_kv_u64(w,"dl_hz",p->owrx_neighbor_dl[i]);
                    (void)dsd_json_obj_end(w);
                }
                (void)dsd_json_arr_end(w);
            }
        }''')
    # A cell identity can change on the same tuned carrier and epoch.
    bs=replace(bsch.read_text(),"    ts->frames_sysinfo = 0;", """    ts->frames_sysinfo = 0;
    state->tetra_pub.owrx_plan_dl = 0;
    state->tetra_pub.owrx_bcast_known = 0;""")
    for p,s in ((bsch,bs),(h,hs),(m,ms),(mh,mhs),(l,ls),(t,ts),(a,api)):
        p.write_text(s)

if __name__=="__main__":
    patch(sys.argv[1])
