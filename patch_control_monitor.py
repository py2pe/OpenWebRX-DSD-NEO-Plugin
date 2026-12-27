#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Add receive-only proof counters to the isolated pinned decoder."""
from pathlib import Path
import sys
from patch_tetra_monitor import replace

def patch(root):
    root=Path(root)
    paths={
        "h":"include/dsd-neo/core/received_identity.h",
        "id":"src/core/util/received_identity.c",
        "dmr":"src/protocol/dmr/dmr_csbk.c",
        "p1":"src/protocol/p25/phase1/p25p1_tsbk.c",
        "p2":"src/protocol/p25/phase2/p25p2_frame.c",
        "tetra":"src/protocol/tetra/tetra_mac.c",
        "api":"src/api/api_feed.c",
    }
    data={k:(root/v).read_text() for k,v in paths.items()}
    if "owrx_control_note" in data["h"] or "owrx_encode_control" in data["api"]:
        raise ValueError("control monitor patch already applied")
    # No state struct layout changes. Each isolated decoder has one decoder thread.
    anchor='/** The family a `DSD_SYNC_*` value belongs to: NONE for no sync, OTHER for a protocol without system identity. */'
    data["h"]=replace(data["h"],anchor,'''/* OpenWebRX monitor: evidence from checked receive boundaries only. */
enum { OWRX_DMR_SIGNAL = 0, OWRX_DMR_TSCC, OWRX_P25_TSBK, OWRX_P25_LCCH,
       OWRX_TETRA_MAIN, OWRX_CONTROL_COUNT };
void owrx_control_note(dsd_state* state, unsigned kind);
uint32_t owrx_control_count(const dsd_state* state, unsigned kind);

'''+anchor)
    anchor='static void\nrxid_set(dsd_received_identity* id, uint32_t parts) {'
    data["id"]=replace(data["id"],anchor,'''/* One state per isolated CLI process. No tuning or protocol state changes. */
static const dsd_state* owrx_owner;
static uint32_t owrx_epoch;
static uint32_t owrx_counts[OWRX_CONTROL_COUNT];
static const uint8_t owrx_family[OWRX_CONTROL_COUNT] = {
    DSD_RXID_FAMILY_DMR, DSD_RXID_FAMILY_DMR, DSD_RXID_FAMILY_P25,
    DSD_RXID_FAMILY_P25, DSD_RXID_FAMILY_TETRA
};
void
owrx_control_note(dsd_state* state, unsigned kind) {
    dsd_received_identity* id = rxid_record(state);
    if (!id || kind >= OWRX_CONTROL_COUNT || id->family != owrx_family[kind]) return;
    if (owrx_owner != state || owrx_epoch != id->epoch) {
        owrx_owner = state;
        owrx_epoch = id->epoch;
        DSD_MEMSET(owrx_counts, 0, sizeof(owrx_counts));
    }
    if (owrx_counts[kind] != UINT32_MAX) ++owrx_counts[kind];
}
uint32_t
owrx_control_count(const dsd_state* state, unsigned kind) {
    if (!state || kind >= OWRX_CONTROL_COUNT || owrx_owner != state ||
        owrx_epoch != state->rx_id.epoch || state->rx_id.family != owrx_family[kind]) return 0;
    return owrx_counts[kind];
}

'''+anchor)
    anchor="    if (state != NULL) {\n        state->rx_id.fresh = 0U;\n    }"
    data["id"]=replace(data["id"],anchor,"    if (state != NULL) {\n        if (owrx_owner == state) DSD_MEMSET(owrx_counts, 0, sizeof(owrx_counts));\n        state->rx_id.fresh = 0U;\n    }")
    anchor='            dsd_rxid_note_cc_freq(state, DSD_RXID_FAMILY_DMR, dsd_opts_tuned_freq_hz(opts));'
    data["dmr"]=replace(data["dmr"],anchor,anchor+'\n            owrx_control_note(state, OWRX_DMR_TSCC);')
    anchor='        dmr_cspdu_handle_moto_unknown(cs_pdu, csbk_o, csbk_fid);'
    data["dmr"]=replace(data["dmr"],anchor,anchor+'''
        if (shape->proves_content && csbk_pf == 0 && dmr_csbk_crc_checked(state))
            owrx_control_note(state, OWRX_DMR_SIGNAL);''')
    # The TSBK decoder explicitly calls this only on its checked blocks.
    anchor='        p25_sm_note_validated_cc(opts, state);'
    data["p1"]=replace(data["p1"],anchor,anchor+'\n        owrx_control_note(state, OWRX_P25_TSBK);')
    anchor='#include <dsd-neo/protocol/p25/p25_crc.h>'
    data["p1"]=replace(data["p1"],anchor,anchor+'\n#include <dsd-neo/core/received_identity.h>')
    anchor='        s_ts_lcch_checked = kind == P25P2_ACCH_LCCH && verdict.checksum_ok;'
    data["p2"]=replace(data["p2"],anchor,anchor+'\n        if (s_ts_lcch_checked) owrx_control_note(state, OWRX_P25_LCCH);')
    anchor='        dsd_rxid_note_cc_freq(b->state, DSD_RXID_FAMILY_TETRA, tuned_hz);'
    data["tetra"]=replace(data["tetra"],anchor,anchor+'\n        owrx_control_note(b->state, OWRX_TETRA_MAIN);')
    anchor='static int\nbuild_system(const dsd_state* state, dsd_json_buf* b, const dsd_app_notification_status* st, int have_record) {'
    data["api"]=replace(data["api"],anchor,'''/* Only network identity fields, never call IDs, text, keys or positions.
 * A counter increments at the checked decoder boundary, not per API snapshot. */
static void
owrx_encode_control(dsd_json_writer* w, const dsd_state* state) {
    const dsd_received_identity* id = &state->rx_id;
    const uint32_t fresh = id->fresh & id->valid;
    (void)dsd_json_key(w, "owrx_control");
    (void)dsd_json_obj_begin(w);
    (void)dsd_json_kv_u64(w, "schema", 1);
    (void)dsd_json_kv_u64(w, "epoch", id->epoch);
    (void)dsd_json_kv_u64(w, "family", id->family);
    (void)dsd_json_kv_u64(w, "dmr_signal", owrx_control_count(state, OWRX_DMR_SIGNAL));
    (void)dsd_json_kv_u64(w, "dmr_tscc", owrx_control_count(state, OWRX_DMR_TSCC));
    (void)dsd_json_kv_u64(w, "p25_tsbk", owrx_control_count(state, OWRX_P25_TSBK));
    (void)dsd_json_kv_u64(w, "p25_lcch", owrx_control_count(state, OWRX_P25_LCCH));
    (void)dsd_json_kv_u64(w, "tetra_main", owrx_control_count(state, OWRX_TETRA_MAIN));
    if (fresh & DSD_RXID_CC_FREQ) (void)dsd_json_kv_u64(w, "control_hz", id->cc_freq_hz);
    if (id->family == DSD_RXID_FAMILY_DMR) {
        if (fresh & DSD_RXID_ACCESS) (void)dsd_json_kv_u64(w, "color_code", id->access);
        if (fresh & (DSD_RXID_DMR_T3_SYSCODE | DSD_RXID_DMR_SITE | DSD_RXID_DMR_REST_LSN |
                     DSD_RXID_DMR_XPT_FREE_LCN | DSD_RXID_DMR_BRAND)) {
            (void)dsd_json_kv_u64(w, "dmr_trunk", id->dmr_trunk);
        }
        if (fresh & DSD_RXID_DMR_T3_SYSCODE) (void)dsd_json_kv_u64(w, "system_code", id->dmr_t3_syscode);
        if ((fresh & (DSD_RXID_DMR_NET | DSD_RXID_DMR_SITE)) == (DSD_RXID_DMR_NET | DSD_RXID_DMR_SITE) &&
            (id->valid & DSD_RXID_DMR_T3_CAPMAX) && id->dmr_trunk == DSD_RXID_DMR_TRUNK_TIER3 &&
            id->dmr_t3_capmax_model == id->dmr_t3_model && id->dmr_t3_capmax_net == id->dmr_net)
            (void)dsd_json_kv_bool(w, "dmr_capmax", 1);
        if (fresh & DSD_RXID_DMR_NET) (void)dsd_json_kv_u64(w, "network", id->dmr_net);
        if (fresh & DSD_RXID_DMR_SITE) (void)dsd_json_kv_u64(w, "site", id->dmr_site);
        if (fresh & DSD_RXID_DMR_REST_LSN) (void)dsd_json_kv_u64(w, "rest_lsn", id->dmr_rest_lsn);
        if (fresh & DSD_RXID_DMR_XPT_FREE_LCN) (void)dsd_json_kv_u64(w, "free_lcn", id->dmr_xpt_free_lcn);
    } else if (id->family == DSD_RXID_FAMILY_P25) {
        if (fresh & DSD_RXID_ACCESS) (void)dsd_json_kv_u64(w, "nac", id->access);
        if (fresh & DSD_RXID_P25_WACN) (void)dsd_json_kv_u64(w, "wacn", id->p25_wacn);
        if (fresh & DSD_RXID_P25_SYSID) (void)dsd_json_kv_u64(w, "system_id", id->p25_sysid);
        if (fresh & DSD_RXID_P25_SITE) {
            (void)dsd_json_kv_u64(w, "rfss", id->p25_rfss);
            (void)dsd_json_kv_u64(w, "site", id->p25_site);
        }
        if (fresh & DSD_RXID_P25_LRA) (void)dsd_json_kv_u64(w, "lra", id->p25_lra);
        if ((fresh & DSD_RXID_P25_SYSID) && state->p25_sys_is_tdma == 1)
            (void)dsd_json_kv_bool(w, "tdma_capable", 1);
    } else if (id->family == DSD_RXID_FAMILY_TETRA) {
        if (fresh & DSD_RXID_TETRA_NET) {
            (void)dsd_json_kv_u64(w, "mcc", id->tetra_mcc);
            (void)dsd_json_kv_u64(w, "mnc", id->tetra_mnc);
            (void)dsd_json_kv_u64(w, "colour_code", id->tetra_colour);
        }
        if (fresh & DSD_RXID_TETRA_LA) (void)dsd_json_kv_u64(w, "location_area", id->tetra_la);
    }
    (void)dsd_json_obj_end(w);
}

'''+anchor)
    anchor='    owrx_encode_tetra(&w, state);'
    data["api"]=replace(data["api"],anchor,anchor+'\n    owrx_encode_control(&w, state);')
    for k,v in paths.items(): (root/v).write_text(data[k])

if __name__=="__main__":
    patch(sys.argv[1])
