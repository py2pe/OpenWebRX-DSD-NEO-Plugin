const assert = require("node:assert/strict"), vm = require("node:vm"), fs = require("node:fs"), path = require("node:path");
const nodes = [], ticks = [], listeners = new Set();
function node(tag) {
    const n = {tag, style:{}, children:[], handlers:{},
        set textContent(v){this._text=v;this.children=[];},get textContent(){return this._text||"";},
        appendChild(x){this.children.push(x);},setAttribute(k,v){this[k]=v;},addEventListener(k,f){this.handlers[k]=f;}};
    nodes.push(n);return n;
}
let opened=[];
let mode="dmr-neo", frequency=460000000, now=1700000000000;
const ctx={document:{body:node("body"),createElement:node},
    UI:{getDemodulator:()=>({get_modulation:()=>mode}),getFrequency:()=>frequency},
    ws:{addEventListener(k,f){listeners.add(f);},removeEventListener(k,f){listeners.delete(f);}},
    window:{addEventListener(k,f){f();},setInterval(f){ticks.push(f);},open(url){opened.push(url);}},
    Date:class extends Date{static now(){return now;}},Number,Math,JSON};
for (const file of ["dsdneo-gps-ui.js","dsdneo-panel.js","p25neo-panel.js","tetraneo-panel.js"]) vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),ctx);
function tick(){ticks.forEach(f=>f());}
function send(v){listeners.forEach(f=>f({data:JSON.stringify({type:"metadata",value:v})}));}
tick(); now+=1000;
const dmr=nodes.find(n=>n.id==="dsd-neo-telemetry-panel");
mode="tetra-neo";tick();now+=1000;
const panel=nodes.find(n=>n.id==="tetra-neo-telemetry-panel");
assert.equal(dmr.style.display,"none");
assert.equal(panel.style.display,"block");
const valid={protocol:"DSD-NEO-TETRA",profile:"TETRA",status:"connected",frequency,slots:[{slot:1,active:true,source:123,target:99,kind:2,encrypted:true,elapsed:2500}]};
send({...valid,profile:"NXDN48"});
assert.equal(nodes.find(n=>n.id==="tetra-status").textContent,"Aguardando telemetria");
send(valid);
const find=id=>nodes.find(n=>n.id===id);
assert.equal(find("tetra-field-target").textContent,"99");
assert.equal(find("tetra-field-encrypted").textContent,"Detectada");
// Live site identity and four physical slots, not the logical audio slot.
const system={...valid,event:"tetra_system",tetra:{schema:2,generation:0,mode:1,mcc:724,mnc:640,cc:1,la:1,carrier:123,control_hz:460000000,uplink_hz:450000000,reverse:0,network_utc_seconds:86402,network_offset_seconds:-10800,cell_load:2,neighbors:[{cell:2,carrier:10,dl_hz:400250000}],air_enc:1,tn:3,fn:8,mn:21,codec_frames:20,codec_errors:1,aach_count:40,timeslots:[{tn:1,usage:5,cid:15,source:123,target:99},{tn:2,usage:2},{tn:3,usage:5,marker:8},{tn:4,usage:1}]}};
send(system);
assert.equal(find("tetra-field-network").textContent,"724 / 640");
assert.equal(find("tetra-field-uplink").textContent,"450.00000 MHz");
assert.equal(find("tetra-field-networkTime").textContent,"Dia 2 · 00:00:02");
assert.match(find("tetra-field-neighborList").textContent,/400.25000 MHz/);
assert.equal(find("tetra-field-clock").textContent,"3 / 8 / 21");
assert.equal(find("tetra-ts-1").children[1].textContent,"Tráfego");
assert.match(find("tetra-ts-1").children[2].textContent,/CID 15/);
assert.equal(find("tetra-ts-2").children[1].textContent,"Controle");
assert.equal(find("tetra-ts-3").children[1].textContent,"Tráfego");
assert.equal(find("tetra-ts-4").children[1].textContent,"Livre");
assert.match(find("tetra-history-count").textContent,/2 eventos/);
send({...valid,event:"tetra_metrics",tetra:{snr_db:12.3,cfo_hz:22}});
assert.equal(find("tetra-field-snr").textContent,"12.3 dB");
send({...valid,event:"gps_diagnostic",gps_diag:{counts:{valid_hidden:2},last:"valid_hidden"}});
assert.match(find("tetra-gps-diag").textContent,/Posição válida sem exibição: 2/);
panel.children[0].children[1].handlers.click();
assert.match(find("tetra-history-count").textContent,/0 eventos/);
send(system);
assert.match(find("tetra-history-count").textContent,/0 eventos/);
now+=3000;tick();
assert.equal(find("tetra-ts-1").children[1].textContent,"Sem dados");
frequency+=25000;tick();now+=1000;
send(valid);
assert.match(find("tetra-status").textContent,/Mude para FM/);
send({...valid,frequency,status:"retuned",slots:[]});
assert.match(find("tetra-status").textContent,/Mude para FM/);
mode="p25-neo";tick();
assert.equal(panel.style.display,"none");
assert.equal(nodes.find(n=>n.id==="p25-neo-telemetry-panel").style.display,"block");
console.log("TETRA physical slots / network panel: OK");
