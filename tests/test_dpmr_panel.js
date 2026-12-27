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
for (const file of ["dsdneo-gps-ui.js","dsdneo-panel.js","p25neo-panel.js","nxdnneo-panel.js","ysfneo-panel.js","dpmrneo-panel.js"]) vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),ctx);
function tick(){ticks.forEach(f=>f());}
function send(v){listeners.forEach(f=>f({data:JSON.stringify({type:"metadata",value:v})}));}

tick();now+=1000;
mode="dpmr-neo";tick();now+=1000;
const find=id=>nodes.find(n=>n.id===id);
const panel=find("dpmr-neo-telemetry-panel");
assert.equal(panel.style.display,"block");
const valid={protocol:"DSD-NEO-DPMR",profile:"dPMR",status:"connected",frequency,slots:[{slot:1,active:true,source_text:"0001234",target_text:"0004567",source:1234,target:4567,kind:1,encrypted:true,emergency:false,elapsed:3000}]};
send({...valid,profile:"DMR"});assert.equal(find("dpmr-status").textContent,"Aguardando telemetria");
send(valid);assert.equal(find("dpmr-status").textContent,"Telemetria conectada");
assert.equal(find("dpmr-field-sourceText").textContent,"0001234");
assert.equal(find("dpmr-field-target").textContent,"4567");
assert.equal(find("dpmr-field-encrypted").textContent,"Indicado");
assert.equal(find("dpmr-field-emergency").textContent,"Não indicada");
assert.equal(find("dpmr-field-elapsed").textContent,"3.0 s");
send(valid);assert.equal(find("dpmr-history-count").textContent,"1 chamadas");
panel.children[0].children[1].handlers.click();send(valid);
assert.equal(find("dpmr-history-count").textContent,"0 chamadas");
send({...valid,frequency:frequency+6250});assert.equal(find("dpmr-field-source").textContent,"1234");
send({...valid,slots:[]});assert.equal(find("dpmr-field-source").textContent,"—");
send(valid);now+=3000;tick();assert.equal(find("dpmr-field-source").textContent,"—");
frequency+=6250;tick();now+=1000;send({...valid,frequency,status:"retuned",slots:[]});
assert.match(find("dpmr-status").textContent,/Alterne FM/);
mode="nxdn-neo-48";tick();assert.equal(panel.style.display,"none");
assert.equal(find("nxdn-neo-telemetry-panel").style.display,"block");
console.log("dPMR panel, history and isolation: OK");
