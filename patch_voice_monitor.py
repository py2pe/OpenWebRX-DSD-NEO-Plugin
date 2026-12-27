#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded, receive-only channel announcements; no trunking commands or subscriber IDs."""
from pathlib import Path
import sys
from patch_tetra_monitor import replace

def patch(root):
    root=Path(root)
    def edit(path, fn):
        p=root/path
        p.write_text(fn(p.read_text()))
    h="include/dsd-neo/core/received_identity.h"
    idp="src/core/util/received_identity.c"
    api="src/api/api_feed.c"
    p1="src/protocol/p25/phase1/p25p1_tsbk.c"
    p2="src/protocol/p25/phase2/p25p2_vpdu.c"
    dmr="src/protocol/dmr/dmr_csbk.c"
    tetra="src/protocol/tetra/tetra_mac.c"
    decl="""/* Observed grants only: one fixed table per isolated decoder process. */
enum { OWRX_CH_P25=1, OWRX_CH_LPCN, OWRX_CH_LCN, OWRX_CH_LSN, OWRX_CH_TETRA, OWRX_CH_MAX=24 };
typedef struct {
    uint32_t seq;
    uint16_t channel;
    uint8_t kind, slot;
    uint64_t hz;
} owrx_channel_row;
void owrx_channel_note(dsd_state*, unsigned kind, unsigned channel, unsigned slot, long hz);
int owrx_channel_get(const dsd_state*, unsigned index, owrx_channel_row*);
void owrx_channel_clear(const dsd_state*);
"""
    edit(h,lambda s:replace(s,"void owrx_control_note(dsd_state* state, unsigned kind);",decl+"void owrx_control_note(dsd_state* state, unsigned kind);"))
    rows="""
/* One reader/decoder context, as for the Control Monitor counters. */
static const dsd_state* owrx_ch_owner;
static uint32_t owrx_ch_epoch, owrx_ch_seq;
static uint8_t owrx_ch_family;
static owrx_channel_row owrx_ch_rows[OWRX_CH_MAX];
void
owrx_channel_clear(const dsd_state* state) {
    if (owrx_ch_owner == state) {
        DSD_MEMSET(owrx_ch_rows, 0, sizeof owrx_ch_rows);
    }
}
void
owrx_channel_note(dsd_state* state, unsigned kind, unsigned channel, unsigned slot, long hz) {
    dsd_received_identity* id = rxid_record(state);
    if (!id || kind < OWRX_CH_P25 || kind > OWRX_CH_TETRA || channel > 65534U || slot > 15U) return;
    unsigned family = kind == OWRX_CH_P25 ? DSD_RXID_FAMILY_P25 :
                      kind == OWRX_CH_TETRA ? DSD_RXID_FAMILY_TETRA : DSD_RXID_FAMILY_DMR;
    if (id->family != family) return;
    if (owrx_ch_owner != state || owrx_ch_epoch != id->epoch || owrx_ch_family != id->family) {
        owrx_ch_owner = state;
        owrx_ch_epoch = id->epoch;
        owrx_ch_family = id->family;
        owrx_ch_seq = 0;
        DSD_MEMSET(owrx_ch_rows, 0, sizeof owrx_ch_rows);
    }
    if (owrx_ch_seq == UINT32_MAX) return;
    unsigned index = 0;
    for (unsigned i=0; i<OWRX_CH_MAX; ++i) {
        const owrx_channel_row* r = &owrx_ch_rows[i];
        if (r->seq && r->kind == kind && r->channel == channel && r->slot == slot) {
            index = i;
            break;
        }
        if (r->seq < owrx_ch_rows[index].seq) index = i;
    }
    owrx_ch_rows[index] = (owrx_channel_row){++owrx_ch_seq, (uint16_t)channel, (uint8_t)kind,
                                           (uint8_t)slot, hz > 0 && (uint64_t)hz <= 6000000000ULL ? (uint64_t)hz : 0};
}
int
owrx_channel_get(const dsd_state* state, unsigned index, owrx_channel_row* out) {
    if (!state || !out || index >= OWRX_CH_MAX || state != owrx_ch_owner ||
        state->rx_id.epoch != owrx_ch_epoch || state->rx_id.family != owrx_ch_family ||
        !owrx_ch_rows[index].seq) return 0;
    *out = owrx_ch_rows[index];
    return 1;
}
"""
    edit(idp,lambda s:replace(s,"if (owrx_owner == state) DSD_MEMSET(owrx_counts, 0, sizeof(owrx_counts));","if (owrx_owner == state) DSD_MEMSET(owrx_counts, 0, sizeof(owrx_counts));\n        owrx_channel_clear(state);")+rows)
    # For P25, resolve from one unambiguous checked identifier table. Do not use
    # cached/fallback frequencies. A later IDEN may resolve an earlier grant.
    encoder="""
static void
owrx_encode_channels(dsd_json_writer* w, const dsd_state* state) {
    (void)dsd_json_kv_u64(w, "channels_schema", 1);
    (void)dsd_json_key(w, "channels");
    (void)dsd_json_arr_begin(w);
    for (unsigned i=0; i<OWRX_CH_MAX; ++i) {
        owrx_channel_row r;
        if (!owrx_channel_get(state, i, &r)) continue;
        unsigned slots = 0, slot = r.slot;
        if (r.kind == OWRX_CH_P25) {
            const unsigned iden = r.channel >> 12;
            const p25_iden_entry_t* f = &state->p25_iden_fdma[iden];
            const p25_iden_entry_t* t = &state->p25_iden_tdma[iden];
            const p25_iden_entry_t* e = f->populated && !t->populated ? f :
                                       t->populated && !f->populated ? t : NULL;
            if (e && e->trust >= 2 && e->base_freq > 0 && e->chan_spac > 0) {
                slots = e == t ? (unsigned)p25_channel_type_slots_per_carrier(e->chan_type) : 1U;
                const uint64_t hz = (uint64_t)e->base_freq * 5ULL +
                    ((uint64_t)(r.channel & 4095U) / slots) * (uint64_t)e->chan_spac * 125ULL;
                if (hz && hz <= 6000000000ULL) {
                    r.hz = hz;
                    slot = slots > 1 ? (r.channel & 4095U) % slots + 1U : 0U;
                } else { slots = 0; }
            }
        }
        (void)dsd_json_obj_begin(w);
        (void)dsd_json_kv_u64(w, "kind", r.kind);
        (void)dsd_json_kv_u64(w, "channel", r.channel);
        (void)dsd_json_kv_u64(w, "slot", slot);
        (void)dsd_json_kv_u64(w, "slots", slots);
        (void)dsd_json_kv_u64(w, "hz", r.hz);
        (void)dsd_json_kv_u64(w, "seq", r.seq);
        (void)dsd_json_obj_end(w);
    }
    (void)dsd_json_arr_end(w);
}

"""
    def encode(s):
        s=replace(s,"#include <dsd-neo/core/call_state.h>","#include <dsd-neo/core/call_state.h>\n#include <dsd-neo/protocol/p25/p25_frequency.h>")
        s=replace(s,"static void\nowrx_encode_control",encoder+"static void\nowrx_encode_control")
        return replace(s,'(void)dsd_json_kv_u64(w, "tetra_main", owrx_control_count(state, OWRX_TETRA_MAIN));',
          '(void)dsd_json_kv_u64(w, "tetra_main", owrx_control_count(state, OWRX_TETRA_MAIN));\n    owrx_encode_channels(w, state);')
    edit(api,encode)
    def p1edit(s):
        s=replace(s,"    long int freq = process_channel_to_freq(opts, state, channel);\n    char suf[32];","    long int freq = process_channel_to_freq(opts, state, channel);\n    owrx_channel_note(state, OWRX_CH_P25, (unsigned)channel, 0, 0);\n    char suf[32];")
        return replace(s,"    long int freq2 = (ch2 != 0) ? process_channel_to_freq(opts, state, ch2) : 0;","    long int freq2 = (ch2 != 0) ? process_channel_to_freq(opts, state, ch2) : 0;\n    owrx_channel_note(state, OWRX_CH_P25, (unsigned)ch1, 0, 0);\n    if (ch2 != ch1 && ch2 != 0) owrx_channel_note(state, OWRX_CH_P25, (unsigned)ch2, 0, 0);")
    edit(p1,p1edit)
    def p2edit(s):
        s=replace(s,"#include <dsd-neo/core/call_state.h>","#include <dsd-neo/core/call_state.h>\n#include <dsd-neo/core/received_identity.h>")
        anchor="static int\np25p2_vpdu_is_bridged_p1(const p25p2_vpdu_ctx* ctx) {\n    return ctx != NULL && ctx->bridged_p1 != 0;\n}"
        s=replace(s,anchor,anchor+"""
static void
owrx_p25_grant(const p25p2_vpdu_ctx* ctx, int channel) {
    if (ctx && ctx->state && ctx->crc_ok && channel >= 0 && channel < 65535 &&
        (p25p2_vpdu_is_bridged_p1(ctx) || ctx->state->p2_is_lcch))
        owrx_channel_note(ctx->state, OWRX_CH_P25, (unsigned)channel, 0, 0);
}
""")
        # Before policy skips, observe all independently decoded grants.
        hooks=[
          ("    p25p2_vpdu_set_active_group_single(state, grant->channelt, grant->group, grant->svc);","    owrx_p25_grant(ctx, grant->channelt);"),
          ("        p25p2_vpdu_set_active_group_single(state, channel, group, svc);","        owrx_p25_grant(ctx, channel);"),
          ("        p25p2_vpdu_set_active_group_pair(state, channel1, group1, channel2, group2);","        owrx_p25_grant(ctx, channel1);\n        if (channel2 != channel1) owrx_p25_grant(ctx, channel2);"),
          ("        p25p2_vpdu_set_active_group_triple(state, channel1, group1, channel2, group2, channel3, group3);","        owrx_p25_grant(ctx, channel1);\n        if (channel2 != channel1) owrx_p25_grant(ctx, channel2);\n        if (channel3 != channel1 && channel3 != channel2) owrx_p25_grant(ctx, channel3);"),
          ("        freq2t = p25p2_vpdu_block07_print_entry(opts, state, svc2, channelt2, channelr2, group2, /*slot_idx*/ 1);","        owrx_p25_grant(ctx, channelt1);\n        if (channelt2 != channelt1) owrx_p25_grant(ctx, channelt2);"),
          ("        p25_set_mfid90_active_channel_update(state, channel1, group1, channel2, group2);","        owrx_p25_grant(ctx, channel1);\n        if (channel2 != channel1) owrx_p25_grant(ctx, channel2);"),
          ("        if (p25p2_vpdu_channel_is_valid(channel)) {\n            char suffix[32];","        owrx_p25_grant(ctx, channel);"),
        ]
        for anchor,code in hooks: s=replace(s,anchor,code+"\n"+anchor)
        # These anchors are scoped to a specific handler, to avoid matching data grants.
        for name,ch in [("p25p2_vpdu_handle_unit_to_unit_grant_abbreviated","channel"),("p25p2_vpdu_handle_unit_to_unit_grant_extended","channelt")]:
            start=s.index("static void\n"+name+"(")
            end=s.index("\nstatic void\n",start+1)
            segment=s[start:end]
            anchor="    freq = process_channel_to_freq(opts, state, "+ch+");"
            s=s[:start]+replace(segment,anchor,anchor+"\n    owrx_p25_grant(ctx, "+ch+");")+s[end:]
        # Regroup single occurs twice, both checked by the same helper.
        anchor="        p25_set_mfid90_active_channel_single(state, channel, sgroup, svc);"
        if s.count(anchor)!=2: raise ValueError("unexpected regroup grant anchors")
        return s.replace(anchor,"        owrx_p25_grant(ctx, channel);\n"+anchor)
    edit(p2,p2edit)
    def dmr_edit(s):
        anchor="    dmr_cspdu_pf0_publish_active_grant(state, lcn, lpchannum, mbc_lpchannum, freq, &grant, st2);"
        s=replace(s,anchor,"""    if (!grant.data && call_channel > 0 && call_channel < 4095 &&
        dmr_csbk_crc_checked(state) &&
        dmr_cspdu_current_shape()->origin == (uint8_t)DMR_BURST_ORIGIN_BS)
        owrx_channel_note(state, OWRX_CH_LPCN, call_channel, lcn + 1U, stated_freq);
"""+anchor)
        anchor="    dmr_csbk_publish_activity(state, g.tslot, g.tslot, kind, (uint64_t)g.grp_addr, (uint64_t)g.src_addr, &channel, 0,"
        s=replace(s,anchor,"""    if (g.lcn > 0 && dmr_csbk_crc_checked(state) &&
        dmr_cspdu_current_shape()->origin == (uint8_t)DMR_BURST_ORIGIN_BS)
        owrx_channel_note(state, OWRX_CH_LCN, g.lcn, g.tslot + 1U, 0);
"""+anchor)
        # Single complete Cap+ status: group busy slots only, never P||D.
        anchor="    dmr_cspdu_cap_plus_3e_render_activity(opts, state, &ctx);"
        return replace(s,anchor,"""    if (ctx.fl == 3 && !state->cap_plus_csbk_crc_invalid[ctx.ts] &&
        dmr_csbk_crc_checked(state) &&
        dmr_cspdu_current_shape()->origin == (uint8_t)DMR_BURST_ORIGIN_BS) {
        for (unsigned i=0; i<16U; ++i) {
            if (ctx.ch[i] == 1 && ctx.group_tg[i] != 0)
                owrx_channel_note(state, OWRX_CH_LSN, i+1U, (i&1U)+1U, 0);
        }
    }
"""+anchor)
    edit(dmr,dmr_edit)
    # TETRA allocations aren't necessarily voice. Export separately and never
    # parse encrypted data, follow another cell, or imply voice occupancy.
    def tetra_edit(s):
        anchor="static void\ndeliver_tm_sdu(const mac_block* b, const uint8_t* sdu, int sdu_bits, tetra_mac_sdu* ctx) {"
        return replace(s,anchor,anchor+"""
    if (ctx->has_alloc && ctx->enc_mode == TETRA_ENC_MODE_NONE && !b->ts->uplink &&
        !b->other_cell && !tetra_mac_sdu_other_cell(ctx) && tetra_confirm_burst_current(b->state) &&
        ctx->alloc.timeslots && ctx->alloc.freq_hz > 0)
        owrx_channel_note(b->state, OWRX_CH_TETRA, ctx->alloc.carrier, ctx->alloc.timeslots, ctx->alloc.freq_hz);
""")
    edit(tetra,tetra_edit)

if __name__=="__main__":
    patch(sys.argv[1])
