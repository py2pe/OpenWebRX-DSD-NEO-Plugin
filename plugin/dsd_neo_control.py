# SPDX-License-Identifier: GPL-3.0-or-later
"""Receive-only channel evidence. No snapshots count as independent frames."""
import time

TTL = 7.0
CHANNEL_RECENT = 10.0
CHANNEL_HISTORY = 120.0
CHANNEL_MAX = 24
PROOFS = {"DMR": ("dmr_tscc", "dmr_signal"), "P25 P1": ("p25_tsbk",),
          "P25 P2": ("p25_lcch",), "TETRA": ("tetra_main",)}
FAMILY = {"DMR":1, "P25 P1":2, "P25 P2":2, "TETRA":6}
LIMITS = {
    "DMR": {"color_code":15,"system_code":65535,"network":65535,"site":65535,
            "dmr_trunk":4,"rest_lsn":16,"free_lcn":15},
    "P25 P1": {"nac":4095,"wacn":1048575,"system_id":4095,"rfss":255,"site":255,"lra":255},
    "P25 P2": {"nac":4095,"wacn":1048575,"system_id":4095,"rfss":255,"site":255,"lra":255},
    "TETRA": {"mcc":1023,"mnc":16383,"colour_code":63,"location_area":16383},
}

def uint(v, hi=4294967295):
    return type(v) is int and 0 <= v <= hi

class ControlEvidence:
    def __init__(self, frequency, clock=time.monotonic):
        self.frequency=frequency
        self.clock=clock
        self.context=None
        self.counters={}
        self.observed={}
        self.deltas={}
        self.network={}
        self.sync=None
        self.role=None
        self.channels={}

    def clear(self):
        self.context=None
        self.counters.clear()
        self.observed.clear()
        self.deltas.clear()
        self.network={}
        self.sync=None
        self.role=None
        self.channels.clear()

    def consume(self, msg, protocol):
        d=msg.get("owrx_control")
        if protocol not in PROOFS or not isinstance(d,dict) or type(d.get("schema")) is not int or d["schema"]!=1:
            self.clear(); return
        if not uint(d.get("epoch")) or d.get("family")!=FAMILY[protocol] or type(d.get("family")) is not int:
            self.clear(); return
        ctx=(protocol,d["epoch"])
        new_context=ctx!=self.context
        if new_context:
            self.clear()
            self.context=ctx
        self.sync=protocol
        values={k:d.get(k) for k in PROOFS[protocol]}
        if not all(uint(v) for v in values.values()):
            self.clear(); return
        if any(v<self.counters.get(k,0) for k,v in values.items()):
            self.clear(); return
        now=self.clock()
        for k,v in values.items():
            # Establish a baseline on first observation; old/replayed snapshots may not re-confirm.
            old=self.counters.get(k,v)
            if v>old:
                if k not in self.observed or now-self.observed[k]>TTL:
                    self.deltas[k]=0
                self.deltas[k]=self.deltas.get(k,0)+v-old
                self.observed[k]=now
            self.counters[k]=v
        self.network={k:d[k] for k,hi in LIMITS[protocol].items() if uint(d.get(k),hi)}
        if protocol=="DMR" and self.network.get("dmr_trunk")==1 and d.get("dmr_capmax") is True:
            self.network["dmr_capmax"]=True
        if protocol.startswith("P25") and d.get("tdma_capable") is True:
            self.network["tdma_capable"]=True
        cc=d.get("control_hz")
        self.role=None
        # A native TSCC/TETRA main proof is tied to the tuned carrier. If the native
        # current identity provides a frequency, refuse mismatch for any protocol.
        if uint(cc,6000000000) and cc>0:
            self.network["control_hz"]=cc
            if cc!=self.frequency:
                self.observed.clear()
                self.deltas.clear()
                self.channels.clear()
                return
        if protocol=="TETRA":
            t=msg.get("owrx_tetra")
            if not isinstance(t,dict) or t.get("schema")!=2 or t.get("mode")!=1 or self.network.get("control_hz")!=self.frequency:
                self.observed.clear()
                self.deltas.clear()
                self.channels.clear()
                return
        if protocol=="DMR" and self.network.get("control_hz")!=self.frequency:
            self.observed.pop("dmr_tscc",None)
            self.deltas.pop("dmr_tscc",None)

        self._channels(d, protocol, now)

    def _channels(self, d, protocol, now):
        # Native snapshots are complete, bounded inventories. Replays may not
        # extend a row's lifetime. Late IDEN resolution may fill a frequency.
        rows=d.get("channels")
        if type(d.get("channels_schema")) is not int or d["channels_schema"]!=1 or not isinstance(rows,list) or len(rows)>CHANNEL_MAX:
            self.channels.clear()
            return
        allowed={1} if protocol.startswith("P25") else {2,3,4} if protocol=="DMR" else {5}
        next_rows={}
        for row in rows:
            if not isinstance(row,dict):
                continue
            k,ch,slot,slots,hz,seq=(row.get(f) for f in ("kind","channel","slot","slots","hz","seq"))
            if (not uint(k,5) or k not in allowed or not uint(ch,65534) or not uint(slot,15)
                or not uint(slots,4) or not uint(hz,6000000000) or not uint(seq) or not seq):
                continue
            if k==1:
                if slots not in (0,1,2,4) or (slots<=1 and slot!=0) or (slots>1 and not 1<=slot<=slots):
                    continue
                if (slots==0)!=(hz==0):
                    continue
            elif k in (2,3,4):
                if not ch or ch>({2:4094,3:15,4:16}[k]) or slot not in (1,2) or slots!=0:
                    continue
            elif ch>4095 or not slot or not hz or slots!=0:
                continue
            key=(k,ch,0 if k==1 else slot)
            old=self.channels.get(key)
            if key in next_rows or (old and seq<old[0]["seq"]):
                continue
            seen=old[1] if old and seq==old[0]["seq"] else now
            clean=dict(kind=k,channel=ch,slot=slot,slots=slots,hz=hz,seq=seq)
            next_rows[key]=(clean,seen)
        self.channels=next_rows

    def _channel_snapshot(self, now):
        rows=[]
        for row,seen in self.channels.values():
            age=now-seen
            if 0<=age<=CHANNEL_HISTORY:
                rows.append(dict(row,age_ms=int(age*1000),recent=age<=CHANNEL_RECENT))
        return sorted(rows,key=lambda r:(not r["recent"],r["kind"],r["channel"],r["slot"]))

    def snapshot(self):
        if self.sync is None:
            return None
        now=self.clock()
        for key in PROOFS[self.sync]:
            if self.deltas.get(key,0)>=2 and key in self.observed and now-self.observed[key]<=TTL:
                role="control_signaling" if key=="dmr_signal" else "control"
                return dict(protocol=self.sync,role=role,evidence=key,
                            frames=self.counters[key],network=dict(self.network),
                            age_ms=int((now-self.observed[key])*1000),
                            channels=self._channel_snapshot(now))
        return None
