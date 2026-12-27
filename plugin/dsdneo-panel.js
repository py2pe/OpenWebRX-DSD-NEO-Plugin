/* SPDX-License-Identifier: GPL-3.0-or-later
 * Independent read-only DMR NEO panel. No edits to existing metapanels. */
(function () {
    "use strict";
    var modes = ["dmr-neo","p25-neo-p2"];
    var panelTitle, gpsToggle, ccLabels=[], gpsBaseline={}, lastDiag;
    function family(){return currentMode==="p25-neo-p2" ? "P25" : "DMR";}
    var sock = null, panel = null, fields = [], status = null, freq = null;
    var currentMode = "", currentFreq = null, last = 0, ignoredUntil = 0;
    var collapsed = false, body = null;
    var audioMask = 3, audioButtons = [], pendingAudio = 0;
    var gpsPanel = null, gpsStatus = null, gpsDetails = null, gpsLast = [0,0], gpsSlots = [];
    var gpsOpen = false, gpsDiag = null, gpsRevision;
    var radios = [], radioList = null, authorizedPositions = [null,null], gpsMode = "";

    function element(tag, text, parent) {
        var node = document.createElement(tag);
        if (text !== null) node.textContent = text;
        if (parent) parent.appendChild(node);
        return node;
    }

    function build() {
        panel = element("section", null, document.body);
        panel.id = "dsd-neo-telemetry-panel";
        panel.style.cssText = "position:fixed;bottom:44px;left:10px;z-index:100;width:min(390px,calc(100vw - 24px));background:rgba(22,27,32,.94);color:#eee;border:1px solid #53636b;border-radius:8px;padding:10px;box-sizing:border-box;max-height:calc(100vh - 85px);overflow:auto;font:13px Arial,sans-serif;display:none;";
        var header = element("div", null, panel);
        header.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:8px";
        panelTitle = element("strong", "DMR NEO", header);
        var clear=element("button","Limpar",header);
        clear.style.cssText="color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;margin-left:auto;padding:4px 8px";
        clear.addEventListener("click",function(){radios=[];resetGPS("Painel GPS limpo");gpsBaseline=window.NeoGpsBaseline(lastDiag);if(gpsDiag)gpsDiag.textContent="Nenhum relatório desde a limpeza";gpsOpen=false;gpsDetails.style.display="none";gpsToggle.textContent=(family()==="P25"?"GPS / GNSS":"GPS / LRRP")+" ▸";});
        var toggle = element("button", "−", header);
        toggle.style.cssText = "color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;font-size:16px;width:28px;";
        freq = element("div", "", panel);
        freq.style.cssText = "color:#9ecae1;margin-top:4px";
        status = element("div", "Aguardando telemetria", panel);
        status.style.cssText = "color:#bbb;margin:6px 0";
        body = element("div", null, panel);
        body.style.cssText = "display:grid;grid-template-columns:1fr 1fr;gap:8px";
        toggle.addEventListener("click", function () {
            collapsed = !collapsed;
            body.style.display = collapsed ? "none" : "grid";
            toggle.textContent = collapsed ? "+" : "−";
            if (gpsPanel) gpsPanel.style.display = collapsed ? "none" : "block";
        });
        [1, 2].forEach(function (slot) {
            var card = element("div", null, body);
            card.style.cssText = "border:1px solid #52616a;border-radius:5px;padding:8px;min-width:0";
            var top = element("div", null, card);
            top.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:4px";
            var title = element("strong", "SLOT " + slot, top);
            var speaker = element("button", "🔊", top);
            speaker.style.cssText = "color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;padding:3px 6px";
            speaker.title = "Ativar/desativar áudio " + (slot===1 ? "esquerdo" : "direito");
            speaker.addEventListener("click",function() { toggleAudio(slot); });
            audioButtons.push(speaker);
            var side=element("div",slot===1 ? "ESQUERDO (L)" : "DIREITO (R)",card);
            side.style.cssText="font-size:10px;color:#9ecae1;margin-top:3px";
            title.style.cssText = "color:#acbbc2";
            var f = {title:title};
            [["state","Estado"],["target","TG / Destino"],["source","Radio ID"],["cc","Color Code"],["kind","Tipo"],["encrypted","Criptografia"]].forEach(function (row) {
                var name = element("div", row[1], card);
                if(row[0]==="cc")ccLabels.push(name);
                name.style.cssText = "font-size:11px;color:#9caab1;margin-top:7px";
                f[row[0]] = element("div", "—", card);
                f[row[0]].style.cssText = "font-weight:600;overflow-wrap:anywhere";
            });
            fields.push(f);
        });
        gpsPanel = element("section", null, panel);
        gpsPanel.style.cssText = "border-top:1px solid #52616a;margin-top:8px;padding-top:8px;display:none";
        gpsToggle = element("button", "GPS / LRRP ▸", gpsPanel);
        gpsToggle.style.cssText = "background:#39454a;color:#eee;border:0;padding:5px 8px;cursor:pointer;border-radius:4px;font-weight:600";
        gpsStatus = element("div", "Aguardando configuração GPS", gpsPanel);
        gpsStatus.style.cssText = "color:#9ecae1;margin:5px 0";
        gpsDetails = element("div", null, gpsPanel);
        gpsDetails.style.cssText = "display:none;white-space:pre-line;user-select:text;overflow-wrap:anywhere;line-height:1.45";
        for (var i=0; i<2; i++) {
            var g=element("div", "", gpsDetails);
            g.style.cssText="margin-top:6px;border:1px solid #52616a;border-radius:4px;padding:6px";
            gpsSlots.push(g);
        }
        element("strong", "Rádios com GPS detectado", gpsDetails);
        radioList = element("div", null, gpsDetails);
        radioList.style.cssText = "max-height:150px;overflow:auto;margin-top:4px";
        renderRadios();
        gpsDiag = element("div", "", gpsPanel);
        gpsDiag.style.cssText = "color:#b4c3cb;font-size:11px;white-space:pre-line;margin-top:5px";
        gpsToggle.addEventListener("click", function () {
            gpsOpen = !gpsOpen;
            gpsToggle.textContent = (family()==="P25"?"GPS / GNSS":"GPS / LRRP") + (gpsOpen?" ▾":" ▸");
            gpsDetails.style.display = gpsOpen ? "block" : "none";
        });
    }

    function drawAudio() {
        audioButtons.forEach(function(b,i) {
            var on=Boolean(audioMask & (1<<i));
            b.textContent=on ? "🔊" : "🔇";
            b.style.opacity=on ? "1" : ".55";
            b.setAttribute("aria-pressed",String(on));
        });
    }

    function toggleAudio(slot) {
        if (modes.indexOf(currentMode)<0 || !sock) return;
        var next=audioMask^(1<<(slot-1));
        try {
            sock.send(JSON.stringify({type:"dspcontrol",params:{dsd_neo_filter:next}}));
            audioMask=next;
            pendingAudio=Date.now()+750;
            drawAudio();
        } catch (_) { /* preserve last acknowledged state */ }
    }

    function clearSlot(i) {
        gpsLast[i] = 0;
        authorizedPositions[i] = null;
        if (gpsSlots[i]) gpsSlots[i].textContent = "SLOT " + (i+1) + " — sem posição";
    }

    function resetGPS(message) {
        clearSlot(0);
        clearSlot(1);
        if (gpsStatus) gpsStatus.textContent = message || "Aguardando telemetria";
        renderRadios();
    }

    function gpsState(state) {
        if (!gpsPanel) return;
        gpsPanel.style.display = collapsed ? "none" : "block";
        if (state !== "enabled" && state !== gpsMode) {
            resetGPS(state === "retuned" ? "Alterne FM → modo NEO para reativar GPS" :
                state === "registry_unavailable" ? "Cadastro GPS indisponível — sem coordenadas" :
                state === "discovery" ? "Descoberta automática — sem coordenadas" :
                state === "disabled" ? "GPS não configurado" : "Aguardando telemetria");
        } else if (state === "enabled" && !gpsLast.some(Boolean)) {
            gpsStatus.textContent = "Aguardando posição autorizada";
        }
        gpsMode = state;
    }

    function showPosition(p) {
        if (!gpsPanel || !p || p.family !== family() || ![1,2].includes(p.slot) ||
            !Number.isFinite(p.lat) || !Number.isFinite(p.lon) ||
            Math.abs(p.lat)>90 || Math.abs(p.lon)>180 || !Number.isInteger(p.source)) return;
        if (!Number.isFinite(p.rx) || Math.abs(Date.now()/1000-p.rx)>35) return;
        gpsLast[p.slot-1] = Date.now();
        authorizedPositions[p.slot-1] = {p:p, frequency:currentFreq};
        gpsStatus.textContent = "Posição recebida • SLOT " + p.slot;
        var lines = [
            "SLOT " + p.slot + " • " + p.family + " / " + p.kind,
            "Radio ID: " + p.source,
            "Latitude: " + p.lat.toFixed(7),
            "Longitude: " + p.lon.toFixed(7),
            "Velocidade: " + (Number.isFinite(p.speed) ? (p.speed_lower_bound ? "≥ " : "") + p.speed + " km/h" : "—"),
            "Direção: " + (Number.isFinite(p.heading) ? p.heading + "°" : "—"),
            "Precisão: " + (Number.isFinite(p.accuracy) ? (p.accuracy_lower_bound ? "≥ " : "") + p.accuracy + " m" : "—"),
            "Altitude: " + (Number.isFinite(p.altitude) ? p.altitude + " m" : "—"),
            "Fix: " + (Number.isFinite(p.fix) ? new Date(p.fix*1000).toLocaleString() : "Horário não informado"),
            "Recebido: " + new Date(p.rx*1000).toLocaleTimeString()
        ];
        gpsSlots[p.slot-1].textContent = lines.join("\n");
        renderRadios();
    }

    function rememberRadio(v) {
        var r=v.detected;
        if (!r || r.family!==family() || !Number.isInteger(r.source) ||
            r.source<1 || r.source>16777215 || ![1,2].includes(r.slot) ||
            !Number.isFinite(v.frequency) || v.frequency!==currentFreq) return;
        var key=r.source+"@"+v.frequency;
        radios=radios.filter(function(item){return item.key!==key;});
        radios.unshift({key:key, source:r.source, frequency:v.frequency,
                        slot:r.slot, kind:String(r.kind || "GPS").slice(0,24), seen:Date.now()});
        radios=radios.slice(0,20);
        renderRadios();
    }

    function renderRadios() {
        if (!radioList) return;
        radioList.textContent="";
        if (!radios.length) { element("div","Nenhum GPS detectado",radioList); return; }
        radios.forEach(function(r) {
            var row=element("div",null,radioList);
            row.style.cssText="padding:5px 0;border-bottom:1px solid #52616a";
            element("strong","ID "+r.source+" · "+r.kind,row);
            element("div",(r.frequency/1e6).toFixed(5)+" MHz · SLOT "+r.slot,row);
            var pos=authorizedPositions.find(function(x) {
                return x && x.p.source===r.source && x.frequency===r.frequency &&
                    Date.now()-gpsLast[x.p.slot-1]<=60000;
            });
            if (!pos) {
                element("div","Sem posição autorizada disponível",row);
                return;
            }
            var btn=element("button","Abrir mapa externo",row);
            btn.style.cssText="background:#39454a;color:#eee;border:0;padding:4px;cursor:pointer";
            btn.addEventListener("click",function(){
                var active=authorizedPositions[pos.p.slot-1];
                if (active!==pos || Date.now()-gpsLast[pos.p.slot-1]>60000) return;
                // User explicitly opens external map; no network request before click.
                var lat=pos.p.lat.toFixed(7), lon=pos.p.lon.toFixed(7);
                window.open("https://www.openstreetmap.org/?mlat="+lat+"&mlon="+lon+
                            "#map=17/"+lat+"/"+lon,"_blank","noopener,noreferrer");
            });
        });
    }

    function reset(text) {
        last = 0;
        if (!panel) return;
        status.textContent = text;
        resetGPS();
        if (gpsDiag) gpsDiag.textContent="";
        gpsMode="";
        gpsState("pending");
        fields.forEach(function (f) {
            f.title.style.color = "#acbbc2";
            ["state","target","source","cc","kind","encrypted"].forEach(function(k) { f[k].textContent = "—"; });
        });
    }

    function onMessage(evt) {
        if (typeof evt.data !== "string" || !panel || modes.indexOf(currentMode) < 0) return;
        var msg;
        try { msg = JSON.parse(evt.data); } catch (_) { return; }
        if (!msg || msg.type !== "metadata" || !msg.value || (currentMode==="p25-neo-p2" ? msg.value.protocol!=="DSD-NEO-P25" || msg.value.profile!=="P25p2" : msg.value.protocol!=="DSD-NEO")) return;
        var v = msg.value;
        if (Date.now() < ignoredUntil || !Number.isFinite(currentFreq) || v.frequency !== currentFreq) return;
        if (v.status !== "connected") {
            reset(v.status === "unavailable" ? "Telemetria indisponível; áudio independente" : "Reconectando telemetria");
            return;
        }
        if (v.mask !== 3) return;
        if (Number.isInteger(v.audio_mask) && v.audio_mask>=0 && v.audio_mask<=3 &&
            (Date.now()>=pendingAudio || v.audio_mask===audioMask)) {
            pendingAudio=0;
            audioMask=v.audio_mask;
            drawAudio();
        }
        if (v.gps_revision !== gpsRevision) {
            gpsRevision = v.gps_revision;
            resetGPS("Cadastro GPS atualizado");
        }
        gpsState(v.gps);
        if (gpsDiag && typeof window.NeoGpsDiagnostics === "function")
            gpsDiag.textContent = window.NeoGpsDiagnostics(v.gps_diag,gpsBaseline);
        lastDiag=v.gps_diag;
        if (v.event === "gps_diagnostic") return;
        if (v.event === "position" || v.event === "gps_detected") {
            rememberRadio(v);
            if (v.event === "position" && v.authorized === true && v.gps === "enabled" && v.frequency === currentFreq) showPosition(v.position);
            return;
        }
        last = Date.now();
        status.textContent = "Telemetria conectada";
        var slots = Array.isArray(v.slots) ? v.slots : [];
        fields.forEach(function(f, i) {
            var slot = slots.find(function(s) { return s && s.slot === i+1 && s.active === true; });
            f.title.style.color = slot ? "#72e4a4" : "#acbbc2";
            f.state.textContent = (v.mask & (1 << i)) === 0 ? "Desativado" : slot ? "Recebendo" : "Ocioso";
            f.target.textContent = slot && Number.isInteger(slot.target) ? String(slot.target) : "—";
            f.source.textContent = slot && Number.isInteger(slot.source) ? String(slot.source) : "—";
            f.cc.textContent = family()==="P25" ? (slot && Number.isInteger(slot.nac) ? "0x"+slot.nac.toString(16).toUpperCase().padStart(3,"0") : "—") : (slot && Number.isInteger(slot.cc) ? String(slot.cc) : "—");
            f.kind.textContent = slot ? ({1:"Voz",2:"Grupo",3:"Privada",4:"Dados"}[slot.kind] || "Não informado") : "—";
            f.encrypted.textContent = slot ? (slot.encrypted === true ? "Detectada" : slot.encrypted === false ? "Não indicada" : "Desconhecida") : "—";
        });
    }

    function tick() {
        var mode = "", tuned = null;
        try {
            var demod = UI.getDemodulator();
            mode = demod ? demod.get_modulation() : "";
            tuned = Number(UI.getFrequency());
            if (!Number.isFinite(tuned)) tuned = null;
        } catch (_) { return; }
        var active = modes.indexOf(mode) >= 0;
        if (active && !panel) build();
        if (panel) {
            panel.style.display = active ? "block" : "none";
            if (mode !== currentMode || tuned !== currentFreq) {
                radios=[];gpsBaseline={};lastDiag=null;
                reset("Aguardando telemetria");
                ignoredUntil = Date.now() + 750;
            }
            if (active) {
                panelTitle.textContent=mode==="p25-neo-p2"?"P25 NEO · PHASE 2":"DMR NEO";
                ccLabels.forEach(function(x){x.textContent=mode==="p25-neo-p2"?"NAC":"Color Code";});
                gpsToggle.textContent=(mode==="p25-neo-p2"?"GPS / GNSS":"GPS / LRRP")+(gpsOpen?" ▾":" ▸");
                freq.textContent = tuned === null ? "" : (tuned/1e6).toFixed(5) + " MHz";
                if (last && Date.now()-last > 2200) reset("Sem atualização");
                var retained=radios.filter(function(r){return Date.now()-r.seen<300000;});
                if (retained.length!==radios.length) { radios=retained; renderRadios(); }
                gpsLast.forEach(function(t,i) {
                    if (t && Date.now()-t > 60000) {
                        clearSlot(i);
                        if (!gpsLast.some(Boolean)) gpsStatus.textContent = "Posição expirada";
                        renderRadios();
                    }
                });
            }
        }
        currentMode = mode; currentFreq = tuned;
        var next = typeof ws !== "undefined" ? ws : null;
        if (next !== sock) {
            radios = [];gpsBaseline={};lastDiag=null;
            audioMask=3; pendingAudio=0; drawAudio();
            renderRadios();
            if (sock) sock.removeEventListener("message", onMessage);
            sock = next;
            if (sock) sock.addEventListener("message", onMessage);
            reset("Aguardando telemetria");
        }
    }
    window.addEventListener("load", function () { window.setInterval(tick, 250); });
}());
