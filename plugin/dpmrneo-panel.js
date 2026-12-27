/* SPDX-License-Identifier: GPL-3.0-or-later */
(function(){
"use strict";
var panel,body,status,frequency,heading,activity,count,socket,mode,tuned,last=0,ignore=0;
var fields={},history=[],signature=null;
function el(tag,t,p,id){var n=document.createElement(tag);n.textContent=t;if(id)n.id=id;if(p)p.appendChild(n);return n;}
function css(n,s){n.style.cssText=s;return n;}
function button(t,p){return css(el("button",t,p),"color:#eee;background:#38454d;border:0;border-radius:4px;cursor:pointer;padding:4px 7px;font:inherit");}
function field(p,k,l){var c=el("div","",p);css(el("div",l,c),"font-size:10px;color:#9eafb9");fields[k]=css(el("div","—",c,"dpmr-field-"+k),"font-weight:600;overflow-wrap:anywhere");}
function build(){
 panel=css(el("section","",document.body,"dpmr-neo-telemetry-panel"),"position:fixed;bottom:44px;left:10px;z-index:100;width:min(390px,calc(100vw - 24px));background:rgba(17,25,32,.96);color:#e7edf1;border:1px solid #53636b;border-radius:8px;padding:9px;box-sizing:border-box;font:12px Arial,sans-serif;display:none;max-height:calc(100vh - 85px);overflow:auto");
 var head=css(el("div","",panel),"display:flex;gap:5px;align-items:center");
 css(el("strong","dPMR NEO",head),"font-size:15px;color:#d8eaf6");
 var clear=button("Limpar",head),toggle=button("−",head);clear.style.marginLeft="auto";
 frequency=css(el("strong","",panel,"dpmr-frequency"),"display:block;color:#a7d6ed;margin:5px 0");
 status=css(el("div","Aguardando telemetria",panel,"dpmr-status"),"font-size:11px;color:#a9b7c0;margin-bottom:6px");
 body=el("div","",panel);
 var box=css(el("div","",body),"border:1px solid #46555f;border-radius:5px;padding:8px");
 heading=css(el("strong","FDMA · 4FSK · 6,25 kHz",box),"color:#a9b7c0");
 var grid=css(el("div","",box),"display:grid;grid-template-columns:1fr 1fr;gap:8px 10px;margin-top:8px");
 [["state","Estado"],["elapsed","Duração"],["sourceText","Origem (dígitos)"],["targetText","Destino (dígitos)"],["source","ID de origem"],["target","ID de destino"],["kind","Tipo"],["encrypted","Scrambling"],["emergency","Emergência"]].forEach(function(x){field(grid,x[0],x[1]);});
 var log=css(el("section","",body),"border-top:1px solid #40515b;margin-top:8px;padding-top:7px");
 css(el("strong","CHAMADAS RECENTES",log),"color:#9ecae1;font-size:11px");
 count=css(el("div","0 chamadas",log,"dpmr-history-count"),"font-size:11px;color:#a9b7c0;margin:4px 0");
 activity=css(el("div","Nenhuma chamada",log,"dpmr-history"),"white-space:pre-line;max-height:100px;overflow:auto;color:#b6c5ce;font-size:11px");
 clear.addEventListener("click",function(){history=[];render();});
 toggle.addEventListener("click",function(){var hide=body.style.display!=="none";body.style.display=hide?"none":"block";toggle.textContent=hide?"+":"−";});
}
function render(){count.textContent=history.length+" chamadas";activity.textContent=history.length?history.join("\n"):"Nenhuma chamada";}
function reset(t,wipe){last=0;if(!panel)return;status.textContent=t;heading.style.color="#a9b7c0";Object.keys(fields).forEach(function(k){fields[k].textContent="—";});signature=null;if(wipe){history=[];render();}}
function str(x){return typeof x==="string"&&x.length<=128&&x.trim()?x:"—";}
function id(x){return Number.isInteger(x)&&x>0&&x<=16777215?String(x):"—";}
function msg(evt){
 if(mode!=="dpmr-neo"||!panel||typeof evt.data!=="string")return;
 var obj;try{obj=JSON.parse(evt.data);}catch(_){return;}
 var v=obj&&obj.value;
 if(!v||obj.type!=="metadata"||v.protocol!=="DSD-NEO-DPMR"||v.profile!=="dPMR"||v.frequency!==tuned||!Number.isFinite(tuned)||Date.now()<ignore)return;
 if(v.status!=="connected"){reset(v.status==="retuned"?"Alterne FM → dPMR NEO para renovar telemetria":v.status==="unavailable"?"Telemetria indisponível; áudio independente":"Reconectando telemetria");return;}
 status.textContent="Telemetria conectada";last=Date.now();
 var s=Array.isArray(v.slots)&&v.slots.find(function(x){return x&&x.slot===1&&x.active===true;});
 heading.style.color=s?"#72e4a4":"#a9b7c0";
 fields.state.textContent=s?"Recebendo":"Ocioso";
 fields.elapsed.textContent=s&&Number.isInteger(s.elapsed)&&s.elapsed>=0&&s.elapsed<=86400000?(s.elapsed/1000).toFixed(1)+" s":"—";
 fields.sourceText.textContent=s?str(s.source_text):"—";fields.targetText.textContent=s?str(s.target_text):"—";
 fields.source.textContent=s?id(s.source):"—";fields.target.textContent=s?id(s.target):"—";
 fields.kind.textContent=s?({1:"Voz",2:"Grupo",3:"Privada",4:"Dados"}[s.kind]||"Não informado"):"—";
 fields.encrypted.textContent=s?(s.encrypted===true?"Indicado":s.encrypted===false?"Não indicado":"Desconhecido"):"—";
 fields.encrypted.style.color=s&&s.encrypted===true?"#ff9999":"#e7edf1";
 fields.emergency.textContent=s?(s.emergency===true?"Indicada":s.emergency===false?"Não indicada":"Desconhecida"):"—";
 var sig=s?[s.source,s.target,s.source_text,s.target_text,s.kind].join("|"):null;
 if(s&&sig!==signature){
    var src=fields.sourceText.textContent!=="—"?fields.sourceText.textContent:fields.source.textContent;
    var dst=fields.targetText.textContent!=="—"?fields.targetText.textContent:fields.target.textContent;
    history.unshift(new Date().toLocaleTimeString("pt-BR")+" · "+src+" → "+dst+" · "+fields.kind.textContent);
    history=history.slice(0,20);render();
 }
 signature=sig;
}
function tick(){
 var nextMode,nextFreq;
 try{var d=UI.getDemodulator();nextMode=d?d.get_modulation():"";nextFreq=Number(UI.getFrequency());}catch(_){return;}
 var on=nextMode==="dpmr-neo";if(on&&!panel)build();
 if(panel){panel.style.display=on?"block":"none";
   if(mode!==nextMode||tuned!==nextFreq){reset(on&&mode===nextMode?"Alterne FM → dPMR NEO para renovar telemetria":"Aguardando telemetria",true);ignore=Date.now()+750;}
   if(on){frequency.textContent=Number.isFinite(nextFreq)?(nextFreq/1e6).toFixed(5)+" MHz":"";if(last&&Date.now()-last>2200)reset("Sem atualização");}
 }
 mode=nextMode;tuned=nextFreq;
 var next=typeof ws!=="undefined"?ws:null;
 if(next!==socket){if(socket)socket.removeEventListener("message",msg);socket=next;if(socket)socket.addEventListener("message",msg);reset("Aguardando telemetria",true);}
}
window.addEventListener("load",function(){window.setInterval(tick,250);});
}());
