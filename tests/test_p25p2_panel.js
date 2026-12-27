const assert=require("node:assert/strict"), vm=require("node:vm"), fs=require("node:fs"), path=require("node:path");
const nodes=[], ticks=[], listeners=new Set(), sent=[];
function node(tag){const n={tag,style:{},children:[],handlers:{},get textContent(){return this._text||"";},set textContent(x){this._text=x;this.children=[];},appendChild(x){this.children.push(x);},setAttribute(k,v){this[k]=v;},addEventListener(k,f){this.handlers[k]=f;}};nodes.push(n);return n;}
let mode="p25-neo-p2", frequency=400000000, now=1700000000000;
const ctx={document:{body:node("body"),createElement:node},UI:{getDemodulator:()=>({get_modulation:()=>mode}),getFrequency:()=>frequency},
ws:{addEventListener(k,f){listeners.add(f);},removeEventListener(k,f){listeners.delete(f);},send(s){sent.push(JSON.parse(s));}},
window:{addEventListener(k,f){f();},setInterval(f){ticks.push(f);}},Date:class extends Date{static now(){return now;}},Number,Math,JSON};
for(const file of ["dsdneo-gps-ui.js","dsdneo-panel.js","p25neo-panel.js"])vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),ctx);
const tick=()=>ticks.forEach(f=>f());
const send=v=>listeners.forEach(f=>f({data:JSON.stringify({type:"metadata",value:v})}));
tick();now+=1000;
const panel=nodes.find(n=>n.id==="dsd-neo-telemetry-panel");
assert.equal(panel.children[0].children[0].textContent,"P25 NEO · PHASE 2");
const data={protocol:"DSD-NEO-P25",profile:"P25p2",status:"connected",frequency,mask:3,audio_mask:3,gps:"discovery",slots:[{slot:1,active:true,nac:0x293,source:1,target:2},{slot:2,active:true,nac:0x123,source:3,target:4}]};
send({...data,profile:"P25p1"});assert.equal(panel.children[2].textContent,"Aguardando telemetria");
send(data);assert.equal(panel.children[2].textContent,"Telemetria conectada");
assert.ok(nodes.some(n=>n.textContent==="0x293"));assert.ok(nodes.some(n=>n.textContent==="0x123"));
const speaker=nodes.find(n=>n.tag==="button" && n.title && n.title.includes("esquerdo"));
speaker.handlers.click();assert.equal(sent.at(-1).params.dsd_neo_filter,2);
mode="dmr-neo";tick();now+=1000;
assert.equal(panel.children[0].children[0].textContent,"DMR NEO");
send(data);assert.equal(panel.children[2].textContent,"Aguardando telemetria");
console.log("P25 P2 panel, NAC and slot control mock: OK");
