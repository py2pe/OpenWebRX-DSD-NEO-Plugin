/* SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
    "use strict";
    var panel, body, headerTitle, status, frequency, title, gps, gpsStatus, gpsDiag, sock, mode, tuned;
    var fields = {}, last = 0, ignore = 0, baseline = {}, lastDiag = null;
    var profiles = {"nxdn-neo-48":"NXDN48", "nxdn-neo-96":"NXDN96"};
    function el(tag, text, parent) {
        var n = document.createElement(tag);
        n.textContent = text;
        if (parent) parent.appendChild(n);
        return n;
    }
    function btn(text, parent) {
        var b=el("button",text,parent);
        b.style.cssText="color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;padding:5px 8px";
        return b;
    }
    function build() {
        panel=el("section","",document.body);
        panel.id="nxdn-neo-telemetry-panel";
        panel.style.cssText="position:fixed;bottom:44px;left:10px;z-index:100;width:min(390px,calc(100vw - 24px));background:rgba(22,27,32,.94);color:#eee;border:1px solid #53636b;border-radius:8px;padding:10px;box-sizing:border-box;font:13px Arial,sans-serif;display:none;max-height:calc(100vh - 85px);overflow:auto";
        var head=el("div","",panel);
        head.style.cssText="display:flex;gap:5px;justify-content:space-between;align-items:center";
        headerTitle=el("strong","NXDN NEO",head);
        var clear=btn("Limpar",head), toggle=btn("−",head);
        clear.style.marginLeft="auto";
        frequency=el("div","",panel); frequency.style.color="#9ecae1";
        status=el("div","",panel); status.style.cssText="color:#bbb;margin:6px 0";
        body=el("div","",panel);
        body.style.cssText="border:1px solid #52616a;border-radius:5px;padding:8px";
        title=el("strong","FDMA",body);
        var grid=el("div","",body);
        grid.style.cssText="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px";
        [["state","Estado"],["ran","RAN"],["target","TG / Destino"],["source","Radio ID"],["kind","Tipo"],["encrypted","Criptografia"],["elapsed","Duração"]].forEach(function(row){
            var cell=el("div","",grid);
            el("div",row[1],cell).style.cssText="color:#9caab1;font-size:11px";
            fields[row[0]]=el("div","—",cell);
            fields[row[0]].style.cssText="font-weight:600;overflow-wrap:anywhere";
        });
        gps=el("section","",panel);
        gps.style.cssText="border-top:1px solid #52616a;margin-top:8px;padding-top:8px";
        gpsStatus=el("div","GPS NXDN · diagnóstico",gps);
        gpsStatus.style.color="#9ecae1";
        gpsDiag=el("div","Nenhum relatório",gps);
        gpsDiag.style.cssText="white-space:pre-line;color:#b4c3cb;font-size:11px;margin-top:5px";
        el("div","Coordenadas não exibidas nesta versão.",gps).style.cssText="color:#9caab1;font-size:11px;margin-top:5px";
        clear.addEventListener("click",function(){
            baseline=window.NeoGpsBaseline(lastDiag);
            gpsDiag.textContent="Nenhum relatório desde a limpeza";
        });
        toggle.addEventListener("click",function(){
            var hide=body.style.display!=="none";
            body.style.display=hide?"none":"block"; gps.style.display=hide?"none":"block";
            toggle.textContent=hide?"+":"−";
        });
    }
    function reset(text, wipe) {
        last=0;
        if (!panel) return;
        status.textContent=text; title.style.color="#acbbc2";
        Object.keys(fields).forEach(function(k){fields[k].textContent="—";});
        if (wipe) {baseline={};lastDiag=null;gpsDiag.textContent="Nenhum relatório";}
    }
    function integer(x,max) {return Number.isInteger(x)&&x>=0&&x<=max;}
    function onMessage(evt) {
        if (!profiles[mode] || !panel || typeof evt.data!=="string") return;
        var msg;
        try {msg=JSON.parse(evt.data);} catch (_) {return;}
        var v=msg && msg.value;
        if (!v || msg.type!=="metadata" || v.protocol!=="DSD-NEO-NXDN" ||
            v.profile!==profiles[mode] || v.frequency!==tuned || !Number.isFinite(tuned) || Date.now()<ignore) return;
        if (v.status!=="connected") {
            reset(v.status==="unavailable"?"Telemetria indisponível; áudio independente":"Reconectando telemetria",false);
            return;
        }
        status.textContent="Telemetria conectada";
        gpsStatus.textContent=v.gps==="retuned"?"Alterne FM → NXDN NEO para reativar diagnóstico":"GPS NXDN · diagnóstico";
        if (v.gps_diag && typeof window.NeoGpsDiagnostics==="function")
            gpsDiag.textContent=window.NeoGpsDiagnostics(v.gps_diag,baseline);
        lastDiag=v.gps_diag;
        if (v.event) return;
        last=Date.now();
        var s=Array.isArray(v.slots)&&v.slots.find(function(x){return x&&x.slot===1&&x.active===true;});
        title.style.color=s?"#72e4a4":"#acbbc2";
        fields.state.textContent=s?"Recebendo":"Ocioso";
        fields.ran.textContent=s&&integer(s.ran,63)?String(s.ran):"—";
        fields.source.textContent=s&&integer(s.source,16777215)&&s.source>0?String(s.source):"—";
        fields.target.textContent=s&&integer(s.target,16777215)&&s.target>0?String(s.target):"—";
        fields.kind.textContent=s?({1:"Voz",2:"Grupo",3:"Privada",4:"Dados"}[s.kind]||"Não informado"):"—";
        fields.encrypted.textContent=s?(s.encrypted===true?"Detectada":s.encrypted===false?"Não indicada":"Desconhecida"):"—";
        fields.elapsed.textContent=s&&integer(s.elapsed,86400000)?(s.elapsed/1000).toFixed(1)+" s":"—";
    }
    function tick() {
        var nextMode,nextFreq;
        try {var d=UI.getDemodulator();nextMode=d?d.get_modulation():"";nextFreq=Number(UI.getFrequency());} catch (_) {return;}
        var active=!!profiles[nextMode];
        if (active&&!panel) build();
        if (panel) {
            panel.style.display=active?"block":"none";
            if (mode!==nextMode||tuned!==nextFreq) {reset("Aguardando telemetria",true);ignore=Date.now()+750;}
            if (active) {
                headerTitle.textContent=nextMode==="nxdn-neo-48"?"NXDN NEO · 48":"NXDN NEO · 96";
                title.textContent=nextMode==="nxdn-neo-48"?"FDMA · 6,25 kHz":"FDMA · 12,5 kHz";
                frequency.textContent=Number.isFinite(nextFreq)?(nextFreq/1e6).toFixed(5)+" MHz":"";
                if (last&&Date.now()-last>2200) reset("Sem atualização",false);
            }
        }
        mode=nextMode;tuned=nextFreq;
        var next=typeof ws!=="undefined"?ws:null;
        if (next!==sock) {
            if (sock) sock.removeEventListener("message",onMessage);
            sock=next;
            if (sock) sock.addEventListener("message",onMessage);
            reset("Aguardando telemetria",true);
        }
    }
    window.addEventListener("load",function(){window.setInterval(tick,250);});
}());
