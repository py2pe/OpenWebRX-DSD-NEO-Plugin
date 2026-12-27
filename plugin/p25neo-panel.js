/* SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
    "use strict";
    var panel, body, status, frequency, title, sock, mode, tuned, fields = {};
    var last = 0, ignore = 0;
    var gpsPanel, gpsStatus, gpsDetail, gpsDiag, gpsMap, position, positionTime=0;
    var expanded = false, gpsRevision, gpsBaseline={}, lastDiag;
    function clearPosition() {
        position = null; positionTime = 0;
        if (gpsDetail) gpsDetail.textContent = "Sem posição disponível";
        if (gpsMap) gpsMap.style.display = "none";
    }
    function gpsState(state) {
        if (!gpsStatus) return;
        if (state !== "enabled") clearPosition();
        gpsStatus.textContent = state === "retuned" ? "Alterne FM → P25 NEO para reativar GPS" :
            state === "enabled" ? (position ? "Posição recebida" : "Aguardando posição autorizada") :
            state === "registry_unavailable" ? "Cadastro GPS indisponível — sem coordenadas" :
                state === "discovery" ? "Descoberta automática — sem coordenadas" : "Aguardando telemetria";
    }
    function renderPosition(p) {
        if (!p || p.family !== "P25" || p.slot !== 1 || !Number.isInteger(p.source) ||
            p.source < 1 || p.source > 16777215 || !Number.isFinite(p.lat) || !Number.isFinite(p.lon) ||
            Math.abs(p.lat)>90 || Math.abs(p.lon)>180 || !Number.isFinite(p.rx) ||
            Math.abs(Date.now()/1000-p.rx)>35) return;
        position = p; positionTime = Date.now();
        gpsStatus.textContent = "Posição recebida";
        gpsDetail.textContent = [
            "Radio ID: "+p.source+" · "+p.kind,
            "Latitude: "+p.lat.toFixed(7),
            "Longitude: "+p.lon.toFixed(7),
            "Velocidade: "+(Number.isFinite(p.speed) ? (p.speed_lower_bound?"≥ ":"")+p.speed+" km/h" : "—"),
            "Direção: "+(Number.isFinite(p.heading) ? p.heading+"°":"—"),
            "Precisão: "+(Number.isFinite(p.accuracy) ? (p.accuracy_lower_bound?"≥ ":"")+p.accuracy+" m":"—"),
            "Altitude: "+(Number.isFinite(p.altitude) ? p.altitude+" m":"—"),
            "Fix: "+(Number.isFinite(p.fix)?new Date(p.fix*1000).toLocaleString():"Horário não informado")
        ].join("\n");
        gpsMap.style.display = "inline-block";
    }
    function el(tag, text, parent) {
        var n = document.createElement(tag);
        n.textContent = text;
        if (parent) parent.appendChild(n);
        return n;
    }
    function build() {
        panel = el("section", "", document.body);
        panel.id = "p25-neo-telemetry-panel";
        panel.style.cssText = "position:fixed;bottom:44px;left:10px;z-index:100;width:min(390px,calc(100vw - 24px));background:rgba(22,27,32,.94);color:#eee;border:1px solid #53636b;border-radius:8px;padding:10px;box-sizing:border-box;font:13px Arial,sans-serif;display:none;max-height:calc(100vh - 85px);overflow:auto;";
        var header = el("div", "", panel);
        header.style.cssText = "display:flex;justify-content:space-between;align-items:center";
        el("strong", "P25 NEO · PHASE 1", header);
        var clear=el("button","Limpar",header);
        clear.style.cssText="color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;margin-left:auto;padding:4px 8px";
        clear.addEventListener("click",function(){clearPosition();gpsBaseline=window.NeoGpsBaseline(lastDiag);gpsDiag.textContent="Nenhum relatório desde a limpeza";gpsStatus.textContent="Painel GPS limpo";expanded=false;details.style.display="none";gpsToggle.textContent="GPS / GNSS ▸";});
        var toggle = el("button", "−", header);
        toggle.style.cssText = "color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;font-size:16px;width:28px";
        frequency = el("div", "", panel);
        frequency.style.cssText = "color:#9ecae1;margin-top:4px";
        status = el("div", "", panel);
        status.style.cssText = "color:#bbb;margin:6px 0";
        body = el("div", "", panel);
        body.style.cssText = "border:1px solid #52616a;border-radius:5px;padding:8px";
        title = el("strong", "FDMA · C4FM", body);
        var grid = el("div", "", body);
        grid.style.cssText = "display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px";
        [["state","Estado"],["nac","NAC"],["target","TG / Destino"],["source","Radio ID"],
         ["kind","Tipo"],["encrypted","Criptografia"],["elapsed","Duração"]].forEach(function (row) {
            var cell = el("div", "", grid);
            var label = el("div", row[1], cell);
            label.style.cssText = "color:#9caab1;font-size:11px";
            fields[row[0]] = el("div", "—", cell);
            fields[row[0]].style.cssText = "font-weight:600;overflow-wrap:anywhere";
        });
        gpsPanel = el("section","",panel);
        gpsPanel.style.cssText = "border-top:1px solid #52616a;margin-top:8px;padding-top:8px";
        var gpsToggle = el("button","GPS / GNSS ▸",gpsPanel);
        gpsToggle.style.cssText="background:#39454a;color:#eee;border:0;padding:5px 8px;cursor:pointer;border-radius:4px;font-weight:600";
        gpsStatus = el("div","Aguardando telemetria",gpsPanel);
        gpsStatus.style.cssText="color:#9ecae1;margin:5px 0";
        var details = el("div","",gpsPanel);
        details.style.display="none";
        gpsDetail = el("div","Sem posição disponível",details);
        gpsDetail.style.cssText="white-space:pre-line;user-select:text;border:1px solid #52616a;border-radius:4px;padding:6px;line-height:1.45";
        gpsMap = el("button","Abrir mapa externo",details);
        gpsMap.style.cssText="display:none;background:#39454a;color:#eee;border:0;padding:5px;margin-top:5px;cursor:pointer";
        gpsMap.addEventListener("click",function(){
            if (mode!=="p25-neo" || !position || Date.now()-positionTime>60000) return;
            var lat=position.lat.toFixed(7),lon=position.lon.toFixed(7);
            window.open("https://www.openstreetmap.org/?mlat="+lat+"&mlon="+lon+"#map=17/"+lat+"/"+lon,"_blank","noopener,noreferrer");
        });
        gpsDiag = el("div","",gpsPanel);
        gpsDiag.style.cssText="color:#b4c3cb;font-size:11px;white-space:pre-line;margin-top:5px";
        gpsToggle.addEventListener("click",function(){
            expanded=!expanded;details.style.display=expanded?"block":"none";
            gpsToggle.textContent=expanded?"GPS / GNSS ▾":"GPS / GNSS ▸";
        });
        toggle.addEventListener("click", function () {
            var hide = body.style.display !== "none";
            body.style.display = hide ? "none" : "block";
            toggle.textContent = hide ? "+" : "−";
            gpsPanel.style.display = hide ? "none" : "block";
        });
    }
    function reset(text) {
        last = 0;
        if (!panel) return;
        status.textContent = text;
        title.style.color = "#acbbc2";
        clearPosition(); gpsState("pending");
        if (gpsDiag) gpsDiag.textContent = "";
        Object.keys(fields).forEach(function(k) { fields[k].textContent = "—"; });
    }
    function integer(x, max) {
        return Number.isInteger(x) && x >= 0 && x <= max;
    }
    function onMessage(evt) {
        if (mode !== "p25-neo" || !panel || typeof evt.data !== "string") return;
        var msg;
        try { msg=JSON.parse(evt.data); } catch (_) { return; }
        var v = msg && msg.value;
        if (!v || msg.type !== "metadata" || v.protocol !== "DSD-NEO-P25" ||
            v.profile !== "P25p1" || v.frequency !== tuned || !Number.isFinite(tuned) ||
            Date.now() < ignore) return;
        if (v.status !== "connected") {
            reset(v.status === "unavailable" ? "Telemetria indisponível; áudio independente" : "Reconectando telemetria");
            return;
        }
        if (v.gps_revision !== gpsRevision) {
            gpsRevision = v.gps_revision;
            clearPosition();
        }
        gpsState(v.gps);
        if (gpsDiag && typeof window.NeoGpsDiagnostics === "function")
            gpsDiag.textContent = window.NeoGpsDiagnostics(v.gps_diag,gpsBaseline);
        lastDiag=v.gps_diag;
        if (v.event) {
            if (v.event==="position" && v.authorized===true && v.gps==="enabled")
                renderPosition(v.position);
            return;
        }
        last = Date.now();
        status.textContent = "Telemetria conectada";
        var s = Array.isArray(v.slots) && v.slots.find(function(x) {return x && x.slot===1 && x.active===true;});
        title.style.color = s ? "#72e4a4" : "#acbbc2";
        fields.state.textContent = s ? "Recebendo" : "Ocioso";
        fields.nac.textContent = s && integer(s.nac,4095) ? "0x"+s.nac.toString(16).toUpperCase().padStart(3,"0") : "—";
        fields.source.textContent = s && integer(s.source,16777215) && s.source>0 ? String(s.source) : "—";
        fields.target.textContent = s && integer(s.target,16777215) && s.target>0 ? String(s.target) : "—";
        fields.kind.textContent = s ? ({1:"Voz",2:"Grupo",3:"Privada",4:"Dados"}[s.kind] || "Não informado") : "—";
        fields.encrypted.textContent = s ? (s.encrypted===true ? "Detectada" : s.encrypted===false ? "Não indicada" : "Desconhecida") : "—";
        fields.elapsed.textContent = s && integer(s.elapsed,86400000) ? (s.elapsed/1000).toFixed(1)+" s" : "—";
    }
    function tick() {
        var nextMode, nextFreq;
        try {
            var demod = UI.getDemodulator();
            nextMode = demod ? demod.get_modulation() : "";
            nextFreq = Number(UI.getFrequency());
        } catch (_) { return; }
        var active = nextMode === "p25-neo";
        if (active && !panel) build();
        if (panel) {
            panel.style.display = active ? "block" : "none";
            if (mode !== nextMode || tuned !== nextFreq) {
                gpsBaseline={};lastDiag=null;
                reset("Aguardando telemetria");
                ignore = Date.now()+750;
            }
            if (active) {
                frequency.textContent = Number.isFinite(nextFreq) ? (nextFreq/1e6).toFixed(5)+" MHz" : "";
                if (last && Date.now()-last>2200) reset("Sem atualização");
                if (positionTime && Date.now()-positionTime>60000) {
                    clearPosition(); gpsStatus.textContent="Posição expirada";
                }
            }
        }
        mode = nextMode; tuned = nextFreq;
        var next = typeof ws !== "undefined" ? ws : null;
        if (next !== sock) {
            if (sock) sock.removeEventListener("message",onMessage);
            sock = next;gpsBaseline={};lastDiag=null;
            if (sock) sock.addEventListener("message",onMessage);
            reset("Aguardando telemetria");
        }
    }
    window.addEventListener("load",function() {window.setInterval(tick,250);});
}());
