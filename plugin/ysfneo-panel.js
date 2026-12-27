/* SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
    "use strict";
    var panel, body, state, freq, title, socket, mode, tuned;
    var fields={}, last=0, ignore=0;
    function el(tag,text,parent) {
        var n=document.createElement(tag);n.textContent=text;
        if(parent)parent.appendChild(n);return n;
    }
    function build() {
        panel=el("section","",document.body);panel.id="ysf-neo-telemetry-panel";
        panel.style.cssText="position:fixed;bottom:44px;left:10px;z-index:100;width:min(390px,calc(100vw - 24px));background:rgba(22,27,32,.94);color:#eee;border:1px solid #53636b;border-radius:8px;padding:10px;box-sizing:border-box;font:13px Arial,sans-serif;display:none;max-height:calc(100vh - 85px);overflow:auto";
        var head=el("div","",panel);head.style.cssText="display:flex;gap:5px;justify-content:space-between;align-items:center";
        el("strong","YSF NEO · SYSTEM FUSION",head);
        var toggle=el("button","−",head);toggle.style.cssText="color:#eee;background:#39454a;border:0;border-radius:4px;cursor:pointer;padding:4px 8px";
        freq=el("div","",panel);freq.style.color="#9ecae1";
        state=el("div","",panel);state.style.cssText="color:#bbb;margin:6px 0";
        body=el("div","",panel);body.style.cssText="border:1px solid #52616a;border-radius:5px;padding:8px";
        title=el("strong","FDMA · C4FM",body);
        var grid=el("div","",body);grid.style.cssText="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px";
        [["state","Estado"],["elapsed","Duração"],["source","Indicativo / Origem"],["target","Destino"],["kind","Tipo"],["service","Serviço"]].forEach(function(row){
            var cell=el("div","",grid);el("div",row[1],cell).style.cssText="color:#9caab1;font-size:11px";
            fields[row[0]]=el("div","—",cell);fields[row[0]].style.cssText="font-weight:600;overflow-wrap:anywhere";
        });
        toggle.addEventListener("click",function(){
            var hide=body.style.display!=="none";body.style.display=hide?"none":"block";toggle.textContent=hide?"+":"−";
        });
    }
    function reset(text) {
        last=0;if(!panel)return;
        state.textContent=text;title.style.color="#acbbc2";
        Object.keys(fields).forEach(function(k){fields[k].textContent="—";});
    }
    function text(x){return typeof x==="string"&&x.length<=128&&x.trim()?x:"—";}
    function msg(evt) {
        if(mode!=="ysf-neo"||!panel||typeof evt.data!=="string")return;
        var obj;try{obj=JSON.parse(evt.data);}catch(_){return;}
        var v=obj&&obj.value;
        if(!v||obj.type!=="metadata"||v.protocol!=="DSD-NEO-YSF"||v.profile!=="YSF"||
            v.frequency!==tuned||!Number.isFinite(tuned)||Date.now()<ignore)return;
        if(v.status!=="connected"){reset(v.status==="unavailable"?"Telemetria indisponível; áudio independente":"Reconectando telemetria");return;}
        state.textContent="Telemetria conectada";last=Date.now();
        var s=Array.isArray(v.slots)&&v.slots.find(function(x){return x&&x.slot===1&&x.active===true;});
        title.style.color=s?"#72e4a4":"#acbbc2";
        fields.state.textContent=s?"Recebendo":"Ocioso";
        fields.elapsed.textContent=s&&Number.isInteger(s.elapsed)&&s.elapsed>=0&&s.elapsed<=86400000?(s.elapsed/1000).toFixed(1)+" s":"—";
        fields.source.textContent=s?text(s.source_text):"—";
        fields.target.textContent=s?text(s.target_text):"—";
        fields.kind.textContent=s?({1:"Voz",2:"Grupo",3:"Privada",4:"Dados"}[s.kind]||"Não informado"):"—";
        fields.service.textContent=s?text(s.service):"—";
    }
    function tick(){
        var nextMode,nextFreq;
        try{var d=UI.getDemodulator();nextMode=d?d.get_modulation():"";nextFreq=Number(UI.getFrequency());}catch(_){return;}
        var active=nextMode==="ysf-neo";
        if(active&&!panel)build();
        if(panel){
            panel.style.display=active?"block":"none";
            if(mode!==nextMode||tuned!==nextFreq){reset("Aguardando telemetria");ignore=Date.now()+750;}
            if(active){freq.textContent=Number.isFinite(nextFreq)?(nextFreq/1e6).toFixed(5)+" MHz":"";
                if(last&&Date.now()-last>2200)reset("Sem atualização");}
        }
        mode=nextMode;tuned=nextFreq;
        var next=typeof ws!=="undefined"?ws:null;
        if(next!==socket){if(socket)socket.removeEventListener("message",msg);socket=next;if(socket)socket.addEventListener("message",msg);reset("Aguardando telemetria");}
    }
    window.addEventListener("load",function(){window.setInterval(tick,250);});
}());
