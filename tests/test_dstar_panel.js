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
for (const file of ["dsdneo-gps-ui.js","dsdneo-panel.js","p25neo-panel.js","nxdnneo-panel.js","ysfneo-panel.js","dstarneo-panel.js"]) vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),ctx);
function tick(){ticks.forEach(f=>f());}
function send(v){listeners.forEach(f=>f({data:JSON.stringify({type:"metadata",value:v})}));}
tick();now+=1000;
mode="dstar-neo";tick();now+=1000;
const panel=nodes.find(n=>n.id==="dstar-neo-telemetry-panel");
assert.equal(panel.style.display,"block");
const valid={protocol:"DSD-NEO-DSTAR",profile:"DSTAR",status:"connected",frequency,slots:[{slot:1,active:true,source_text:"PY2TEST",target_text:"ALL",service:"Voice",kind:2,elapsed:3000}]};
send({...valid,profile:"NXDN48"});assert.equal(panel.children[2].textContent,"Aguardando telemetria");
send(valid);assert.equal(panel.children[2].textContent,"Telemetria conectada");
const grid=panel.children[3].children[1];
assert.equal(grid.children[2].children[1].textContent,"PY2TEST");
assert.equal(grid.children[3].children[1].textContent,"ALL");
assert.equal(grid.children[1].children[1].textContent,"3.0 s");
send({...valid,frequency:frequency+12500});assert.equal(grid.children[2].children[1].textContent,"PY2TEST");
send({...valid,slots:[]});assert.equal(grid.children[2].children[1].textContent,"—");
send({...valid,event:"gps_diagnostic",gps_diag:{counts:{valid_hidden:2},last:"valid_hidden"}});
assert.match(panel.children[4].children[1].textContent,/Posição válida sem exibição: 2/);
panel.children[0].children[2].handlers.click();
send({...valid,event:"gps_diagnostic",gps_diag:{counts:{valid_hidden:2},last:"valid_hidden"}});
assert.match(panel.children[4].children[1].textContent,/Nenhum relatório/);
mode="nxdn-neo-48";tick();
assert.equal(panel.style.display,"none");
assert.equal(nodes.find(n=>n.id==="nxdn-neo-telemetry-panel").style.display,"block");
console.log("D-STAR panel: OK");
