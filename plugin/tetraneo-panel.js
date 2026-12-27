/* SPDX-License-Identifier: GPL-3.0-or-later */
(function(){
"use strict";
var panel,content,status,frequency,modeLine,gpsDiag,activity,activityCount,sock,mode,tuned,ignore=0;
var fields={},cards=[],lastCall=0,lastSystem=0,lastMetrics=0,history=[],prev={},rate=null,baseline={},lastDiag=null;
var activeColor="#72e4a4",muted="#a9b7c0";
function el(tag,t,p,id){var n=document.createElement(tag);n.textContent=t;if(id)n.id=id;if(p)p.appendChild(n);return n;}
function css(n,s){n.style.cssText=s;return n;}
function button(t,p){return css(el("button",t,p),"color:#eee;background:#38454d;border:0;border-radius:4px;cursor:pointer;padding:4px 7px;font:inherit");}
function field(parent,k,label){var box=el("div","",parent);css(el("div",label,box),"font-size:10px;color:#9eafb9");fields[k]=css(el("div","—",box,"tetra-field-"+k),"font-size:13px;font-weight:600;overflow-wrap:anywhere");}
function grid(p,cols){return css(el("div","",p),"display:grid;grid-template-columns:repeat("+cols+",minmax(0,1fr));gap:6px 10px");}
function section(p,label){var a=css(el("section","",p),"border-top:1px solid #40515b;padding:7px 0 4px");css(el("div",label,a),"color:#9ecae1;font-weight:600;font-size:11px;margin-bottom:5px");return a;}
function build(){
 panel=css(el("section","",document.body,"tetra-neo-telemetry-panel"),"position:fixed;bottom:44px;left:10px;z-index:100;width:min(400px,calc(100vw - 24px));background:rgba(17,25,32,.96);color:#e7edf1;border:1px solid #53636b;border-radius:8px;padding:9px;box-sizing:border-box;font:12px Arial,sans-serif;display:none;max-height:calc(100vh - 85px);overflow:auto");
 var head=css(el("div","",panel),"display:flex;gap:5px;align-items:center");
 css(el("strong","TETRA NEO",head),"font-size:15px;color:#d8eaf6");
 var clear=button("Limpar",head),toggle=button("−",head);clear.style.marginLeft="auto";
 var line=css(el("div","",panel),"display:flex;justify-content:space-between;gap:4px;margin:5px 0");
 frequency=css(el("strong","",line),"color:#a7d6ed");
 modeLine=css(el("span","Aguardando sincronismo",line,"tetra-mode"),"color:#a9b7c0;text-align:right");
 status=css(el("div","Aguardando telemetria",panel,"tetra-status"),"font-size:11px;color:#a9b7c0;margin-bottom:5px");
 content=el("div","",panel);
 var network=section(content,"REDE / PORTADORA");
 var g=grid(network,3);
 [["network","MCC / MNC"],["la","Área (LA)"],["cc","Color Code"],["carrier","Portadora"],["control","Controle (DL)"],["uplink","Controle (UL)"],["duplex","Separação / duplex"],["air","Criptografia aérea"],["aie","AIE da rede"],["algorithm","Algoritmo indicado"]].forEach(function(x){field(g,x[0],x[1]);});
 var extra=section(content,"ANÚNCIOS DA REDE");
 g=grid(extra,2);
 [["networkTime","Horário UTC da rede"],["timeOffset","Offset local transmitido"],["load","Carga anunciada"],["neighbors","Células vizinhas"]].forEach(function(x){field(g,x[0],x[1]);});
 fields.neighborList=css(el("div","—",extra,"tetra-field-neighborList"),"font-size:11px;white-space:pre-line;max-height:78px;overflow:auto;margin-top:4px;color:#b6c5ce");
 var physical=section(content,"TIMESLOTS FÍSICOS · TDMA");
 var slots=grid(physical,4);
 for(var i=1;i<=4;i++){
   var c=css(el("div","",slots,"tetra-ts-"+i),"border:1px solid #46555f;border-radius:5px;padding:5px;min-height:78px;background:#202b33;overflow-wrap:anywhere");
   var title=css(el("strong","TS "+i,c),"font-size:13px;color:#b8c5cd");
   var state=css(el("div","Sem dados",c),"font-size:11px;margin-top:4px;color:#a9b7c0");
   var ids=css(el("div","—",c),"font-size:10px;white-space:pre-line;margin-top:4px;color:#d8e4ec");
   cards.push({title:title,state:state,ids:ids});
 }
 css(el("div","AACH: indicação de uso do slot, não quatro fluxos de áudio.",physical),"color:#9eafb9;font-size:10px;margin-top:5px");
 var call=section(content,"CHAMADA DE ÁUDIO SELECIONADA");
 g=grid(call,3);
 [["state","Estado"],["source","ISSI / Origem"],["target","GSSI / Destino"],["kind","Tipo"],["encrypted","Criptografia"],["elapsed","Duração"]].forEach(function(x){field(g,x[0],x[1]);});
 var quality=section(content,"SINCRONISMO / QUALIDADE");
 g=grid(quality,3);
 [["clock","TN / FN / MN"],["hf","Hiperframe"],["aach","AACH/s"],["snr","SNR"],["cfo","Desvio CFO"],["codec","Frames / erros"]].forEach(function(x){field(g,x[0],x[1]);});
 var log=section(content,"ATIVIDADE DOS SLOTS");
 activityCount=css(el("span","0",log,"tetra-history-count"),"color:#a9b7c0;font-size:11px");
 activity=css(el("div","Nenhuma atividade",log,"tetra-history"),"max-height:100px;overflow:auto;color:#b6c5ce;font-size:11px;white-space:pre-line;margin-top:4px");
 var gps=section(content,"GPS / LIP");
 var b=button("Diagnóstico ▸",gps);
 gpsDiag=css(el("div","Nenhum relatório",gps,"tetra-gps-diag"),"display:none;white-space:pre-line;font-size:11px;color:#b4c3cb;margin-top:5px");
 b.addEventListener("click",function(){var hide=gpsDiag.style.display!=="none";gpsDiag.style.display=hide?"none":"block";b.textContent=hide?"Diagnóstico ▸":"Diagnóstico ▾";});
 clear.addEventListener("click",function(){history=[];renderHistory();baseline=window.NeoGpsBaseline(lastDiag);gpsDiag.textContent="Nenhum relatório desde a limpeza";});
 toggle.addEventListener("click",function(){var hide=content.style.display!=="none";content.style.display=hide?"none":"block";toggle.textContent=hide?"+":"−";});
}
function int(v,max){return Number.isInteger(v)&&v>=0&&v<=max;}
function val(v,max){return int(v,max)?String(v):"—";}
function set(k,v){fields[k].textContent=v;}
function mhz(v){return int(v,6000000000)&&v>0?(v/1e6).toFixed(5)+" MHz":"—";}
function clearFields(keys){keys.forEach(function(k){set(k,"—");});}
function renderHistory(){activityCount.textContent=String(history.length)+" eventos";activity.textContent=history.length?history.join("\n"):"Nenhuma atividade";}
function resetSystem(){
 lastSystem=0;rate=null;modeLine.textContent="Aguardando sincronismo";modeLine.style.color=muted;
 clearFields(["network","la","cc","carrier","control","uplink","duplex","networkTime","timeOffset","load","neighbors","neighborList","air","aie","algorithm","clock","hf","aach","codec"]);
 cards.forEach(function(c){c.state.textContent="Sem dados";c.state.style.color=muted;c.title.style.color=muted;c.ids.textContent="—";});prev={};
}
function resetCall(){lastCall=0;clearFields(["state","source","target","kind","encrypted","elapsed"]);}
function reset(text,wipe){if(!panel)return;status.textContent=text;resetCall();resetSystem();lastMetrics=0;clearFields(["snr","cfo"]);if(wipe){history=[];renderHistory();baseline={};lastDiag=null;gpsDiag.textContent="Nenhum relatório";}}
var usageLabels={0:"Sem dados",1:"Livre",2:"Controle",3:"Ctrl. atribuído",4:"Ctrl. misto",5:"Tráfego"};
var usageColors={0:muted,1:"#8b9ba4",2:"#72bde6",3:"#72bde6",4:"#72bde6",5:"#ffb66b"};
function system(t){
 if(!t||t.schema!==2)return;
 lastSystem=Date.now();
 var valid=t.mode===1;
 modeLine.textContent=({1:"TMO · Downlink",2:"TMO · Uplink",3:"TMO · Uplink controle",4:"DMO · Direto",5:"DMO · Repetidor",6:"DMO · Gateway",7:"DMO · Rep./Gateway"}[t.mode]||"Aguardando sincronismo");
 modeLine.style.color=t.mode?activeColor:muted;
 set("network",int(t.mcc,1023)&&int(t.mnc,16383)?String(t.mcc)+" / "+String(t.mnc):"—");
 set("la",val(t.la,16383));set("cc",val(t.cc,63));set("carrier",val(t.carrier,4095));set("control",mhz(t.control_hz));
 set("uplink",valid?mhz(t.uplink_hz):"—");
 var d=valid&&int(t.uplink_hz,6000000000)&&t.uplink_hz>0&&int(t.control_hz,6000000000)&&t.control_hz>0?Math.abs(t.control_hz-t.uplink_hz):null;
 set("duplex",d===null?"—":(d/1e6).toFixed(4).replace(/0+$/,"").replace(/\.$/,"")+" MHz"+(d===0?" · simplex":t.reverse===1?" · inverso":""));
 function pad(n){return String(n).padStart(2,"0");}
 function clock(sec){return pad(Math.floor(sec/3600))+":"+pad(Math.floor(sec/60)%60)+":"+pad(sec%60);}
 var utc=valid&&int(t.network_utc_seconds,31622400)?t.network_utc_seconds:null;
 set("networkTime",utc===null?"Não recebido":"Dia "+(Math.floor(utc/86400)+1)+" · "+clock(utc%86400));
 var off=t.network_offset_seconds;
 set("timeOffset",valid&&Number.isInteger(off)&&Math.abs(off)<=86400?(off<0?"−":"+")+clock(Math.abs(off)):"—");
 set("load",valid&&int(t.cell_load,3)?String(t.cell_load)+" / 3":"—");
 var nb=valid&&Array.isArray(t.neighbors)?t.neighbors:null;
 set("neighbors",nb===null?"Não anunciado":String(nb.length)+" no anúncio");
 set("neighborList",nb===null?"—":nb.length?nb.map(function(n){return "Célula "+val(n.cell,31)+" · Port. "+val(n.carrier,4095)+" · "+mhz(n.dl_hz);}).join("\n"):"Sem informação de vizinhas");
 set("air",({1:"Clara",2:"Detectada"}[t.air_enc]||"Desconhecida"));
 set("aie",({1:"Não oferecida",2:"Disponível"}[t.aie]||"—"));
 var algorithms=[];if(int(t.ksg_mask,65535)){for(var k=0;k<16;k++){if(t.ksg_mask&(1<<k))algorithms.push(k<4?"TEA"+(k+1):"KSG "+k);}}
 set("algorithm",algorithms.length?algorithms.join(" / "):"—");
 fields.air.style.color=t.air_enc===2?"#ff9999":t.air_enc===1?activeColor:muted;
 set("clock",valid&&t.tn>0&&t.fn>0&&t.mn>0? t.tn+" / "+t.fn+" / "+t.mn:"—");set("hf",val(t.hf,65535));
 set("codec",int(t.codec_frames,4294967295)&&int(t.codec_errors,4294967295)?t.codec_frames+" / "+t.codec_errors:"—");
 if(int(t.aach_count,4294967295)){
   if(rate&&rate.gen===t.generation&&lastSystem-rate.time>=800){
     var d=t.aach_count-rate.count;
     set("aach",d>=0?String(Math.round(d*1000/(lastSystem-rate.time))):"—");
     rate={gen:t.generation,time:lastSystem,count:t.aach_count};
   }else if(!rate||rate.gen!==t.generation){set("aach","—");rate={gen:t.generation,time:lastSystem,count:t.aach_count};}
 }
 var slots=Array.isArray(t.timeslots)?t.timeslots:[];
 cards.forEach(function(c,i){
   var s=valid?slots.find(function(x){return x&&x.tn===i+1;}):null;
   var u=s&&int(s.usage,5)?s.usage:0;
   c.state.textContent=usageLabels[u];c.state.style.color=usageColors[u];c.title.style.color=usageColors[u];
   var cid=s&&u===5&&int(s.cid,16383)?"CID "+s.cid:"";
   var source=s&&u===5&&s.source>0&&int(s.source,16777215)?"ISSI "+s.source:"";
   var dst=s&&u===5&&s.target>0&&int(s.target,16777215)?"DST "+s.target:"";
   c.ids.textContent=[cid,source,dst].filter(Boolean).join("\n")||(u===5&&int(s.marker,63)?"Uso "+s.marker:"—");
   var sig=[u,cid,source,dst].join("|");
   if(u===5&&prev[i]!==sig){history.unshift(new Date().toLocaleTimeString("pt-BR")+"  TS "+(i+1)+" · "+[cid,dst,source].filter(Boolean).join(" · ").replace(/^$/,"Tráfego"));history=history.slice(0,20);renderHistory();}
   prev[i]=sig;
 });
}
function call(v){
 lastCall=Date.now();var s=Array.isArray(v.slots)&&v.slots.find(function(x){return x&&x.slot===1&&x.active===true;});
 set("state",s?"Recebendo":"Ocioso");fields.state.style.color=s?activeColor:muted;
 set("source",s&&s.source>0?val(s.source,16777215):"—");set("target",s&&s.target>0?val(s.target,16777215):"—");
 set("kind",s?({1:"Voz",2:"Grupo",3:"Privada",4:"Dados"}[s.kind]||"Não informado"):"—");
 set("encrypted",s?(s.encrypted===true?"Detectada":s.encrypted===false?"Não indicada":"Desconhecida"):"—");
 set("elapsed",s&&int(s.elapsed,86400000)?(s.elapsed/1000).toFixed(1)+" s":"—");
}
function onMessage(e){
 if(mode!=="tetra-neo"||!panel||typeof e.data!=="string")return;
 var m;try{m=JSON.parse(e.data);}catch(_){return;}
 var v=m&&m.value;
 if(!v||m.type!=="metadata"||v.protocol!=="DSD-NEO-TETRA"||v.profile!=="TETRA"||v.frequency!==tuned||!Number.isFinite(tuned)||Date.now()<ignore)return;
 if(v.status!=="connected"){reset(v.status==="retuned"?"Mude para FM e volte ao TETRA NEO":v.status==="unavailable"?"Telemetria indisponível; áudio independente":"Reconectando telemetria",false);return;}
 status.textContent="Telemetria conectada";
 if(v.gps_diag&&typeof window.NeoGpsDiagnostics==="function"){lastDiag=v.gps_diag;gpsDiag.textContent=window.NeoGpsDiagnostics(v.gps_diag,baseline);}
 if(v.event==="tetra_system"){system(v.tetra);return;}
 if(v.event==="tetra_metrics"&&v.tetra){lastMetrics=Date.now();set("snr",Number.isFinite(v.tetra.snr_db)?v.tetra.snr_db.toFixed(1)+" dB":"—");set("cfo",Number.isFinite(v.tetra.cfo_hz)?v.tetra.cfo_hz.toFixed(0)+" Hz":"—");return;}
 if(v.event)return;
 call(v);
}
function tick(){
 var nextMode,nextFreq;try{var d=UI.getDemodulator();nextMode=d?d.get_modulation():"";nextFreq=Number(UI.getFrequency());}catch(_){return;}
 var on=nextMode==="tetra-neo";
 if(on&&!panel)build();
 if(panel){
 panel.style.display=on?"block":"none";
 if(mode!==nextMode||tuned!==nextFreq){reset(mode===nextMode&&on?"Mude para FM e volte ao TETRA NEO":"Aguardando telemetria",true);ignore=Date.now()+750;}
 if(on){frequency.textContent=mhz(nextFreq);if(lastCall&&Date.now()-lastCall>2200)resetCall();if(lastSystem&&Date.now()-lastSystem>2200)resetSystem();if(lastMetrics&&Date.now()-lastMetrics>2200){clearFields(["snr","cfo"]);lastMetrics=0;}}
 }
 mode=nextMode;tuned=nextFreq;
 var next=typeof ws!=="undefined"?ws:null;
 if(next!==sock){if(sock)sock.removeEventListener("message",onMessage);sock=next;if(sock)sock.addEventListener("message",onMessage);reset("Aguardando telemetria",true);}
}
window.addEventListener("load",function(){window.setInterval(tick,250);});
}());
