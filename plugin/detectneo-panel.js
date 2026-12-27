/* SPDX-License-Identifier: GPL-3.0-or-later */
(function(){
"use strict";
var panel,body,freq,status,phase,results,control,toggle,socket,mode,tuned,last=0,ignore=0,generation=-1,session=null;
var names={"DMR":"DMR NEO","P25 P1":"P25 NEO P1","P25 P2":"P25 NEO P2","NXDN":"NXDN NEO 48 / 96","dPMR":"dPMR NEO","D-STAR":"D-STAR NEO","YSF":"YSF NEO","TETRA":"TETRA NEO"};
var levels={1:"Indício de sincronismo",2:"Chamada reconhecida",3:"Validação do decodificador"};
function el(tag,text,p){var n=document.createElement(tag);n.textContent=text;if(p)p.appendChild(n);return n;}
function css(n,s){n.style.cssText=s;return n;}
function build(){
 panel=css(el("section","",document.body),"position:fixed;bottom:44px;left:10px;z-index:100;width:min(390px,calc(100vw - 24px));background:rgba(17,25,32,.96);color:#e7edf1;border:1px solid #53636b;border-radius:8px;padding:10px;box-sizing:border-box;font:12px Arial,sans-serif;display:none;max-height:calc(100vh - 85px);overflow:auto");
 panel.id="detect-neo-panel";
 var head=css(el("div","",panel),"display:flex;align-items:center");
 css(el("strong","AUTO DETECT NEO",head),"font-size:15px;color:#d8eaf6");
 toggle=css(el("button","−",head),"margin-left:auto;border:0;background:#38454d;color:#eee;border-radius:4px;padding:4px 9px;cursor:pointer");
 freq=css(el("div","",panel),"color:#a7d6ed;margin:6px 0");
 body=el("div","",panel);
 status=css(el("div","Aguardando telemetria",body),"font-size:11px;color:#a9b7c0");
 phase=css(el("strong","",body),"display:block;color:#9ecae1;margin:8px 0");
 control=el("div","",body);control.id="detect-neo-control";
 results=el("div","",body);results.id="detect-neo-results";
 css(el("div","Selecione manualmente o modo sugerido. Diagnóstico sem áudio; sinais curtos podem passar despercebidos.",body),"font-size:11px;color:#a9b7c0;margin-top:8px;line-height:1.4");
 toggle.addEventListener("click",function(){var hide=body.style.display!=="none";body.style.display=hide?"none":"block";toggle.textContent=hide?"+":"−";});
}
function reset(t){last=0;if(!panel)return;status.textContent=t;phase.textContent="";control.textContent="";results.textContent="Nenhum protocolo identificado";}
var proofs={"DMR":["dmr_tscc","dmr_signal"],"P25 P1":["p25_tsbk"],"P25 P2":["p25_lcch"],"TETRA":["tetra_main"]};
var labels={color_code:"Color Code",system_code:"System Code",network:"Network (raw)",site:"Site (raw)",rest_lsn:"Announced Rest LSN",free_lcn:"Announced Free LCN",nac:"NAC",wacn:"WACN",system_id:"System ID",rfss:"RFSS",lra:"LRA",mcc:"MCC",mnc:"MNC",colour_code:"Colour Code",location_area:"Location Area",control_hz:"Control frequency",tdma_capable:"TDMA capability"};
function renderControl(c){
 control.textContent="";
 if(!c||!Object.prototype.hasOwnProperty.call(proofs,c.protocol)||!proofs[c.protocol].includes(c.evidence)||
    c.role!==(c.evidence==="dmr_signal"?"control_signaling":"control")||
    !Number.isInteger(c.frames)||c.frames<2||c.frames>4294967295||!Number.isInteger(c.age_ms)||c.age_ms<0||c.age_ms>7000)return;
 var box=css(el("div","",control),"border:1px solid #41865d;background:#172b24;border-radius:6px;padding:8px;margin:8px 0");
 css(el("strong",c.role==="control"?"CONTROL CHANNEL":"CONTROL SIGNALING",box),"color:#72e4a4;font-size:15px");
 var types={1:"DMR Tier III",2:"DMR Capacity Plus",3:"DMR Connect Plus",4:"DMR Hytera XPT"};
 var n=c.network&&typeof c.network==="object"?c.network:{};
 el("div",c.protocol==="DMR"?(n.dmr_trunk===1&&n.dmr_capmax===true?"DMR Tier III · Capacity Max":types[n.dmr_trunk]||"DMR"):c.protocol==="P25 P1"?"P25 FDMA":c.protocol==="P25 P2"?"P25 TDMA LCCH":"TETRA Main Control Carrier",box);
 el("div","Validated messages: "+c.frames,box);
 Object.keys(labels).forEach(function(k){
  var v=n[k];if(k==="tdma_capable"){if(v===true)el("div",labels[k]+": decoder reported",box);return;}
  if(!Number.isInteger(v)||v<0||v>6000000000)return;
  if(k==="control_hz")v=(v/1e6).toFixed(5)+" MHz";
  else if(k==="wacn"||k==="nac"||k==="system_id")v=v.toString(16).toUpperCase().padStart(k==="wacn"?5:3,"0");
  el("div",labels[k]+": "+v,box);
 });
 el("div","Receive-only · diagnostic mode",box);
 renderChannels(c,box);
}
function renderChannels(c,box){
 if(!Array.isArray(c.channels))return;
 var rows=c.channels.filter(function(r){
  if(!r||!Number.isInteger(r.kind)||r.kind<1||r.kind>5||!Number.isInteger(r.channel)||r.channel<0||r.channel>65534||
     !Number.isInteger(r.slot)||r.slot<0||r.slot>15||!Number.isInteger(r.slots)||r.slots<0||r.slots>4||
     !Number.isInteger(r.hz)||r.hz<0||r.hz>6000000000||!Number.isInteger(r.age_ms)||r.age_ms<0||r.age_ms>120000)return false;
  return c.protocol==="TETRA"?r.kind===5:c.protocol==="DMR"?r.kind>=2&&r.kind<=4:r.kind===1;
 }).slice(0,24);
 var section=css(el("div","",box),"border-top:1px solid #43675a;margin-top:8px;padding-top:8px");
 css(el("strong",c.protocol==="TETRA"?"CHANNEL ALLOCATION MONITOR":"VOICE CHANNEL MONITOR",section),"color:#72e4a4;font-size:13px");
 if(!rows.length){el("div","Aguardando anúncios válidos de canais",section);return;}
 var table=css(el("table","",section),"width:100%;font-size:11px;margin-top:5px;text-align:left;table-layout:auto");
 var head=el("tr","",table);
 ["Canal","Frequência","TS","Anúncio"].forEach(function(t){el("th",t,head);});
 rows.forEach(function(r){
  var tr=el("tr","",table), name={1:"P25",2:"LPCN",3:"LCN",4:"LSN",5:"TETRA"}[r.kind];
  var ch=r.kind===1?r.channel.toString(16).toUpperCase().padStart(4,"0"):String(r.channel);
  el("td",name+" "+ch,tr);
  el("td",r.hz?(r.hz/1e6).toFixed(5)+" MHz":"Não resolvida",tr);
  var ts=r.kind===5?"0x"+r.slot.toString(16).toUpperCase():r.slot?String(r.slot):r.slots===1?"FDMA":"—";
  el("td",ts,tr);
  css(el("td",r.age_ms<=10000?"Recente":Math.floor(r.age_ms/1000)+"s atrás",tr),"color:"+(r.age_ms<=10000?"#72e4a4":"#a7b5bd"));
 });
 css(el("div","Anúncios observados; não comprovam voz ativa ou canal livre. Sem mudança de sintonia.",section),"font-size:10px;color:#a9b7c0;margin-top:5px");
}
function message(evt){
 if(mode!=="auto-neo"||!panel||typeof evt.data!=="string")return;
 var obj;try{obj=JSON.parse(evt.data);}catch(_){return;}
 var v=obj&&obj.value;
 if(!v||obj.type!=="metadata"||v.protocol!=="DSD-NEO-DETECT"||v.frequency!==tuned||!Number.isFinite(tuned)||Date.now()<ignore)return;
 if(typeof v.session==="string"&&/^[0-9a-f]{16}$/.test(v.session)&&Number.isInteger(v.generation)){if(v.session!==session){session=v.session;generation=-1;}if(v.generation<generation)return;generation=v.generation;}
 last=Date.now();
 renderControl(v.status==="connected"?v.control:null);
 status.textContent=({connected:"Telemetria conectada",starting:"Iniciando etapa",reconnecting:"Reconectando",unavailable:"Detector indisponível ou limite de sessões",probe_error:"Falha na etapa; nova tentativa"})[v.status]||"Telemetria indisponível";
 phase.textContent=v.control&&v.control.role==="control"&&v.status==="connected"?"PROTOCOL LOCK":v.phase==="tetra"?"ETAPA 2 / 2 · TETRA":"ETAPA 1 / 2 · MULTIPROTOCOLO";
 var list=Array.isArray(v.results)?v.results.filter(function(x){return x&&Object.prototype.hasOwnProperty.call(names,x.protocol)&&Number.isInteger(x.level)&&x.level>=1&&x.level<=3;}).slice(0,8):[];
 list.sort(function(a,b){return b.level-a.level;});
 results.textContent="";
 if(!list.length){results.textContent="Nenhum protocolo identificado";return;}
 list.forEach(function(r){
  var box=css(el("div","",results),"border:1px solid #46555f;border-radius:5px;padding:8px;margin:5px 0");
  css(el("strong",r.protocol,box),"color:"+(r.level>=2?"#72e4a4":"#f3cf82")+";font-size:14px");
  css(el("div",levels[r.level],box),"margin-top:3px");
  var next=names[r.protocol];
  if(r.protocol==="NXDN"&&(r.variant==="48"||r.variant==="96")) next="NXDN NEO "+r.variant+" (perfil provável)";
  css(el("div","Modo para testar: "+next,box),"color:#a7d6ed;margin-top:4px");
 });
}
function tick(){
 var m,f;
 try{var d=UI.getDemodulator();m=d?d.get_modulation():"";f=Number(UI.getFrequency());}catch(_){return;}
 var on=m==="auto-neo";if(on&&!panel)build();
 if(panel){panel.style.display=on?"block":"none";
  if(mode!==m){generation=-1;session=null;}
  if(mode!==m||tuned!==f){reset("Aguardando nova análise");ignore=Date.now()+750;}
  if(on){freq.textContent=Number.isFinite(f)?(f/1e6).toFixed(5)+" MHz":"";if(last&&Date.now()-last>3500)reset("Sem atualização");}
 }
 mode=m;tuned=f;
 var n=typeof ws!=="undefined"?ws:null;
 if(n!==socket){generation=-1;session=null;if(socket)socket.removeEventListener("message",message);socket=n;if(socket)socket.addEventListener("message",message);reset("Aguardando telemetria");}
}
window.addEventListener("load",function(){window.setInterval(tick,250);});
}());
