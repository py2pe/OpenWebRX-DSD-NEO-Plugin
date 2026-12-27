/* SPDX-License-Identifier: GPL-3.0-or-later */
(function(){
"use strict";
var panel,body,freq,status,phase,results,toggle,socket,mode,tuned,last=0,ignore=0;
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
 results=el("div","",body);results.id="detect-neo-results";
 css(el("div","Selecione manualmente o modo sugerido. Diagnóstico sem áudio; sinais curtos podem passar despercebidos.",body),"font-size:11px;color:#a9b7c0;margin-top:8px;line-height:1.4");
 toggle.addEventListener("click",function(){var hide=body.style.display!=="none";body.style.display=hide?"none":"block";toggle.textContent=hide?"+":"−";});
}
function reset(t){last=0;if(!panel)return;status.textContent=t;phase.textContent="";results.textContent="Nenhum protocolo identificado";}
function message(evt){
 if(mode!=="auto-neo"||!panel||typeof evt.data!=="string")return;
 var obj;try{obj=JSON.parse(evt.data);}catch(_){return;}
 var v=obj&&obj.value;
 if(!v||obj.type!=="metadata"||v.protocol!=="DSD-NEO-DETECT"||v.frequency!==tuned||!Number.isFinite(tuned)||Date.now()<ignore)return;
 last=Date.now();
 status.textContent=({connected:"Telemetria conectada",starting:"Iniciando etapa",reconnecting:"Reconectando",unavailable:"Detector indisponível ou limite de sessões",probe_error:"Falha na etapa; nova tentativa"})[v.status]||"Telemetria indisponível";
 phase.textContent=v.phase==="tetra"?"ETAPA 2 / 2 · TETRA":"ETAPA 1 / 2 · MULTIPROTOCOLO";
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
  if(mode!==m||tuned!==f){reset("Aguardando nova análise");ignore=Date.now()+750;}
  if(on){freq.textContent=Number.isFinite(f)?(f/1e6).toFixed(5)+" MHz":"";if(last&&Date.now()-last>3500)reset("Sem atualização");}
 }
 mode=m;tuned=f;
 var n=typeof ws!=="undefined"?ws:null;
 if(n!==socket){if(socket)socket.removeEventListener("message",message);socket=n;if(socket)socket.addEventListener("message",message);reset("Aguardando telemetria");}
}
window.addEventListener("load",function(){window.setInterval(tick,250);});
}());
