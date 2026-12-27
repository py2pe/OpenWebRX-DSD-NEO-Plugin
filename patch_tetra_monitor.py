#!/usr/bin/env python3
"""Patch only the pinned DSD-NEO tree, adding read-only TETRA monitoring."""
from pathlib import Path
import sys

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError("unexpected upstream anchor: " + repr(old[:100]))
    return s.replace(old,new,1)

def patch(root):
    root=Path(root)
    h=root/"include/dsd-neo/core/tetra_publication.h"
    t=root/"src/protocol/tetra/tetra.c"
    a=root/"src/api/api_feed.c"
    if "owrx_aach_count" in h.read_text() or "owrx_tetra_note_aach" in t.read_text() or "owrx_encode_tetra" in a.read_text():
        raise ValueError("TETRA monitor patch already present")
    # All outputs generated before any write. Fields only contain received metadata.
    hs=replace(h.read_text(),"} dsd_tetra_publication;",'''    /* OpenWebRX monitor: observed downlink AACH (FEC, not a CRC guarantee).
       Status 0 unknown, 1 unallocated, 2 common control, 3 assigned control,
       4 common+assigned control, 5 traffic. A physical TN is index + 1. */
    uint32_t owrx_epoch, owrx_aach_count;
    uint32_t owrx_seen[4];
    uint8_t owrx_usage[4], owrx_marker[4], owrx_call_known[4];
    uint16_t owrx_call_id[4];
    uint32_t owrx_source[4], owrx_target[4];
    uint8_t owrx_tn, owrx_fn, owrx_mn, owrx_hf_known;
    uint16_t owrx_hf;
} dsd_tetra_publication;''')
    ts=t.read_text()
    anchor="static void\ntetra_process_ndb(dsd_opts* opts, dsd_state* state) {"
    ts=replace(ts,anchor,'''/* These fields are published on the decode thread, never from the UI. */
static void
owrx_tetra_clear_slots(dsd_tetra_publication* pub, uint32_t epoch) {
    pub->owrx_epoch = epoch;
    for (unsigned i = 0; i < 4; ++i) {
        pub->owrx_usage[i] = 0;
        pub->owrx_marker[i] = 0;
        pub->owrx_call_known[i] = 0;
        pub->owrx_seen[i] = 0;
        pub->owrx_call_id[i] = 0;
        pub->owrx_source[i] = 0;
        pub->owrx_target[i] = 0;
    }
}

static void
owrx_tetra_note_aach(dsd_state* state, const tetra_state_t* ts, int read, uint16_t aach,
                     uint32_t epoch, uint8_t tn) {
    dsd_tetra_publication* pub = &state->tetra_pub;
    if (!tetra_confirm_burst_current(state) || tetra_confirm_carrier_epoch(state) != epoch ||
        !ts->tdma_valid || ts->dmo || ts->uplink || tn != ts->tn || tn < 1 || tn > 4 ||
        tetra_tdma_control_frame(ts) || state->rx_id.family != DSD_RXID_FAMILY_TETRA ||
        (state->rx_id.valid & DSD_RXID_TETRA_NET) == 0U) return;
    if (pub->owrx_epoch != epoch) owrx_tetra_clear_slots(pub, epoch);
    const unsigned i = tn - 1;
    if (!read) return; /* Retain the last observation only until its short expiry. */
    uint8_t marker = 0;
    uint8_t usage = 0;
    switch (tetra_access_assign_dl_usage(aach, &marker)) {
        case TETRA_DL_UNALLOCATED: usage = 1; break;
        case TETRA_DL_COMMON_CONTROL: usage = 2; break;
        case TETRA_DL_ASSIGNED_CONTROL: usage = 3; break;
        case TETRA_DL_COMMON_ASSIGNED_CONTROL: usage = 4; break;
        case TETRA_DL_TRAFFIC: usage = 5; break;
        default: break;
    }
    pub->owrx_seen[i] = (uint32_t)state->symbolcnt;
    pub->owrx_usage[i] = usage;
    pub->owrx_marker[i] = marker;
    if (usage != 0) pub->owrx_aach_count++;
}

static void
owrx_tetra_publish_slots(const dsd_state* state, const tetra_state_t* ts, dsd_tetra_publication* pub) {
    const uint32_t epoch = tetra_confirm_carrier_epoch(state);
    const int valid = ts->tdma_valid && !ts->dmo && !ts->uplink && pub->mode == DSD_TETRA_MODE_TMO_DOWNLINK
        && state->rx_id.family == DSD_RXID_FAMILY_TETRA && (state->rx_id.valid & DSD_RXID_TETRA_NET) != 0U;
    if (!valid || pub->owrx_epoch != epoch) owrx_tetra_clear_slots(pub, epoch);
    pub->owrx_tn = valid ? ts->tn : 0;
    pub->owrx_fn = valid ? ts->fn : 0;
    pub->owrx_mn = valid ? ts->mn : 0;
    pub->owrx_hf_known = valid && ts->hyperframe_valid;
    pub->owrx_hf = pub->owrx_hf_known ? ts->hyperframe : 0;
    for (unsigned i = 0; i < 4; ++i) {
        pub->owrx_call_known[i] = 0;
        pub->owrx_source[i] = 0;
        pub->owrx_target[i] = 0;
        if ((uint32_t)((uint32_t)state->symbolcnt - pub->owrx_seen[i]) > 18000u) pub->owrx_usage[i] = 0;
        if (pub->owrx_usage[i] != 5 || ts->rx_tuned_hz <= 0) continue;
        const tetra_call_t* best = NULL;
        for (unsigned j = 0; j < TETRA_CALLS_MAX; ++j) {
            const tetra_call_t* c = &ts->calls.call[j];
            if (c->phase == TETRA_CALL_FREE || c->phase == TETRA_CALL_CEASED ||
                c->alloc.freq_hz != ts->rx_tuned_hz || c->alloc.cell_change || !(c->alloc.up_down & 1u) ||
                !(c->alloc.timeslots & (1u << (3u-i))) ||
                !(c->flags & TETRA_CALL_F_USAGE_MARKER) || c->usage_marker != pub->owrx_marker[i]) continue;
            if (!best || c->alloc_m > best->alloc_m) best = c;
        }
        if (best) {
            pub->owrx_call_known[i] = 1;
            pub->owrx_call_id[i] = best->call_id;
            pub->owrx_source[i] = best->talker_ssi;
            pub->owrx_target[i] = best->called_ssi;
        }
    }
}

'''+anchor)
    ts=replace(ts,"    tetra_calls_on_aach(opts, state, aach_read, aach);\n    tetra_nb_decode(opts, state, &ctx, b2_dibits, b2_soft);",
      """    const uint32_t owrx_epoch = tetra_confirm_carrier_epoch(state);
    const uint8_t owrx_tn = ts->tn;
    tetra_calls_on_aach(opts, state, aach_read, aach);
    tetra_nb_decode(opts, state, &ctx, b2_dibits, b2_soft);
    owrx_tetra_note_aach(state, ts, aach_read, aach, owrx_epoch, owrx_tn);""")
    ts=replace(ts,"    pub->codec_errors = ts->voice.codec_errors;","    pub->codec_errors = ts->voice.codec_errors;\n    owrx_tetra_publish_slots(state, ts, pub);")
    # Explicitly clear on carrier reset, including no more bursts.
    ts=replace(ts,"    ts->rx_tuned_hz = 0;\n    tetra_confirm_reset(state);","    ts->rx_tuned_hz = 0;\n    tetra_confirm_reset(state);\n    owrx_tetra_clear_slots(&state->tetra_pub, tetra_confirm_carrier_epoch(state));\n    state->tetra_pub.owrx_tn = 0;\n    state->tetra_pub.owrx_fn = 0;\n    state->tetra_pub.owrx_mn = 0;\n    state->tetra_pub.owrx_hf_known = 0;")
    api=a.read_text()
    api=replace(api,"#include <dsd-neo/core/analog_mode.h>","#include <dsd-neo/core/analog_mode.h>\n#include <dsd-neo/core/opts.h>\n#include <dsd-neo/core/tetra_publication.h>")
    anchor="static int\nbuild_system(const dsd_state* state, dsd_json_buf* b, const dsd_app_notification_status* st, int have_record) {"
    api=replace(api,anchor,'''/* Extension of the existing system topic; no new command or coupling with audio. */
static void
owrx_encode_tetra(dsd_json_writer* w, const dsd_state* state) {
    if (!g_live_opts || !g_live_opts->frame_tetra) return;
    const dsd_tetra_publication* p = &state->tetra_pub;
    const dsd_received_identity* id = &state->rx_id;
    (void)dsd_json_key(w, "owrx_tetra");
    (void)dsd_json_obj_begin(w);
    (void)dsd_json_kv_u64(w,"schema",1);
    (void)dsd_json_kv_u64(w,"generation",p->generation);
    (void)dsd_json_kv_u64(w,"mode",p->mode);
    if (p->mode == DSD_TETRA_MODE_TMO_DOWNLINK && id->family == DSD_RXID_FAMILY_TETRA &&
        (id->valid & DSD_RXID_TETRA_NET) != 0U) {
        (void)dsd_json_kv_u64(w,"mcc",id->tetra_mcc);
        (void)dsd_json_kv_u64(w,"mnc",id->tetra_mnc);
        (void)dsd_json_kv_u64(w,"cc",id->tetra_colour);
        if (id->valid & DSD_RXID_TETRA_LA) (void)dsd_json_kv_u64(w,"la",id->tetra_la);
        if (p->rx_carrier_known) (void)dsd_json_kv_u64(w,"carrier",p->rx_carrier);
        if (p->cc_known) (void)dsd_json_kv_u64(w,"control_hz",p->cc_freq_hz);
    }
    (void)dsd_json_kv_u64(w,"air_enc",p->air_encryption);
    (void)dsd_json_kv_u64(w,"aie",p->aie);
    (void)dsd_json_kv_u64(w,"ksg_mask",p->ksg_mask);
    (void)dsd_json_kv_u64(w,"codec_frames",p->codec_frames);
    (void)dsd_json_kv_u64(w,"codec_errors",p->codec_errors);
    (void)dsd_json_kv_u64(w,"aach_count",p->owrx_aach_count);
    (void)dsd_json_kv_u64(w,"tn",p->owrx_tn);
    (void)dsd_json_kv_u64(w,"fn",p->owrx_fn);
    (void)dsd_json_kv_u64(w,"mn",p->owrx_mn);
    if (p->owrx_hf_known) (void)dsd_json_kv_u64(w,"hf",p->owrx_hf);
    (void)dsd_json_key(w,"timeslots");
    (void)dsd_json_arr_begin(w);
    for (unsigned i=0;i<4;++i) {
        const unsigned usage = p->mode == DSD_TETRA_MODE_TMO_DOWNLINK && p->owrx_tn != 0 &&
            (uint32_t)((uint32_t)state->symbolcnt - p->owrx_seen[i]) <= 18000u ? p->owrx_usage[i] : 0;
        (void)dsd_json_obj_begin(w);
        (void)dsd_json_kv_u64(w,"tn",i+1);
        (void)dsd_json_kv_u64(w,"usage",usage);
        if (usage == 5) {
            (void)dsd_json_kv_u64(w,"marker",p->owrx_marker[i]);
            if (p->owrx_call_known[i]) {
                (void)dsd_json_kv_u64(w,"cid",p->owrx_call_id[i]);
                (void)dsd_json_kv_u64(w,"source",p->owrx_source[i]);
                (void)dsd_json_kv_u64(w,"target",p->owrx_target[i]);
            }
        }
        (void)dsd_json_obj_end(w);
    }
    (void)dsd_json_arr_end(w);
    (void)dsd_json_obj_end(w);
}

'''+anchor)
    marker='    begin_line(b, &w, "system");'
    api=replace(api,marker,marker+'\n    owrx_encode_tetra(&w, state);')
    for p,s in ((h,hs),(t,ts),(a,api)):
        p.write_text(s)
if __name__=="__main__":
    patch(sys.argv[1])
