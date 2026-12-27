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
for (const file of ["detectneo-panel.js"]) vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),ctx);
function tick(){ticks.forEach(f=>f());}
function send(v){listeners.forEach(f=>f({data:JSON.stringify({type:"metadata",value:v})}));}


mode="auto-neo";tick();now+=1000;
const find=id=>nodes.find(n=>n.id===id);
const panel=find("detect-neo-panel"), results=find("detect-neo-results");
const valid={protocol:"DSD-NEO-DETECT",status:"connected",frequency,phase:"auto",
 results:[{protocol:"DMR",level:2},{protocol:"NXDN",level:1,variant:"48"},{protocol:"M17",level:3}]};
send(valid);
assert.equal(panel.style.display,"block");
assert.equal(results.children.length,2);
assert.equal(results.children[0].children[0].textContent,"DMR");
assert.match(results.children[1].children[2].textContent,/48/);
send({...valid,frequency:frequency+1,results:[]});assert.equal(results.children.length,2);
frequency+=6250;tick();now+=1000;send(valid);assert.equal(results.children.length,0);
send({...valid,frequency,phase:"tetra",results:[{protocol:"TETRA",level:3}]});
assert.equal(results.children[0].children[0].textContent,"TETRA");
const control=find("detect-neo-control");
send({...valid,frequency,control:{protocol:"DMR",role:"control",evidence:"dmr_tscc",frames:3,age_ms:0,network:{color_code:0}}});
assert.equal(control.children.length,1);
assert.equal(control.children[0].children[0].textContent,"CONTROL CHANNEL");
send({...valid,frequency,control:{protocol:"DMR",role:"control",evidence:"dmr_signal",frames:3,age_ms:0}});
assert.equal(control.children.length,0);
function allText(n){return [n.textContent,...n.children.map(allText)].join(" ");}
send({...valid,frequency,control:{protocol:"P25 P1",role:"control",evidence:"p25_tsbk",frames:4,age_ms:0,channels:[
 {kind:1,channel:0x1001,slot:1,slots:2,hz:410000000,age_ms:2000},
 {kind:1,channel:0x1002,slot:0,slots:0,hz:0,age_ms:15000},
 {kind:5,channel:2,slot:1,slots:0,hz:420000000,age_ms:1}
]}});
assert.match(allText(control),/VOICE CHANNEL MONITOR/);
assert.match(allText(control),/410.00000 MHz/);
assert.match(allText(control),/Não resolvida/);
assert.doesNotMatch(allText(control),/420.00000 MHz/);
now+=4000;tick();assert.equal(results.children.length,0);
assert.equal(control.children.length,0);
mode="nfm";tick();assert.equal(panel.style.display,"none");
console.log("AUTO DETECT panel, ranking, mode/frequency isolation and expiration: OK");
