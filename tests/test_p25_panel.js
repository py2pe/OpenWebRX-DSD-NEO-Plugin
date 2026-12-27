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
for (const file of ["dsdneo-gps-ui.js","dsdneo-panel.js","p25neo-panel.js"]) vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),ctx);
function tick(){ticks.forEach(f=>f());}
function send(v){listeners.forEach(f=>f({data:JSON.stringify({type:"metadata",value:v})}));}
tick(); now+=1000;
const dmr=nodes.find(n=>n.id==="dsd-neo-telemetry-panel");
assert.equal(dmr.style.display,"block"); assert.ok(!nodes.find(n=>n.id==="p25-neo-telemetry-panel"));
mode="p25-neo"; tick(); now+=1000;
const p25=nodes.find(n=>n.id==="p25-neo-telemetry-panel");
assert.equal(dmr.style.display,"none"); assert.equal(p25.style.display,"block");
const valid={protocol:"DSD-NEO-P25",profile:"P25p1",status:"connected",frequency,slots:[{slot:1,active:true,nac:0x293,source:123,target:99,kind:2,encrypted:false,elapsed:2500}]};
send({...valid,protocol:"DSD-NEO"}); assert.equal(p25.children[2].textContent,"Aguardando telemetria");
send({...valid,frequency:frequency+12500}); assert.equal(p25.children[2].textContent,"Aguardando telemetria");
send({...valid,profile:"P25p2"}); assert.equal(p25.children[2].textContent,"Aguardando telemetria");
send(valid); assert.equal(p25.children[2].textContent,"Telemetria conectada");
const grid=p25.children[3].children[1];
assert.equal(grid.children[0].children[1].textContent,"Recebendo");
assert.equal(grid.children[1].children[1].textContent,"0x293");
assert.equal(grid.children[2].children[1].textContent,"99");
assert.equal(grid.children[3].children[1].textContent,"123");
assert.equal(grid.children[6].children[1].textContent,"2.5 s");
const gps=p25.children[4], detail=gps.children[2].children[0], map=gps.children[2].children[1];
send({...valid,event:"gps_detected",gps:"discovery",gps_diag:{counts:{valid_hidden:1},last:"valid_hidden"}});
assert.match(gps.children[3].textContent,/Posição válida sem exibição: 1/);
assert.equal(grid.children[0].children[1].textContent,"Recebendo");
assert.equal(map.style.display,"none");
const position={family:"P25",slot:1,source:123,kind:"Motorola APX",lat:10,lon:20,rx:now/1000,speed:0};
send({...valid,event:"position",gps:"enabled",authorized:false,position});
assert.equal(map.style.display,"none");
send({...valid,event:"position",gps:"enabled",authorized:true,position});
assert.match(detail.textContent,/Latitude: 10.0000000/);
assert.equal(opened.length,0);map.handlers.click();assert.equal(opened.length,1);
send({...valid,gps:"enabled",gps_revision:2});
assert.equal(map.style.display,"none");
map.handlers.click(); assert.equal(opened.length,1);
send({...valid,event:"position",gps:"enabled",gps_revision:2,authorized:true,position});
assert.equal(map.style.display,"inline-block");
assert.match(opened[0],/openstreetmap.org/);
frequency+=12500;tick();map.handlers.click();assert.equal(opened.length,1);
assert.equal(map.style.display,"none");
frequency-=12500;tick();now+=1000;
send({...valid,slots:[]}); assert.equal(grid.children[0].children[1].textContent,"Ocioso");
assert.equal(grid.children[1].children[1].textContent,"—");
send({...valid,gps:"enabled",gps_diag:{counts:{displayed:5},last:"displayed"}});
send({...valid,event:"position",gps:"enabled",authorized:true,position:{...position,rx:now/1000},gps_diag:{counts:{displayed:5},last:"displayed"}});
const clear=nodes.find(n=>n.tag==="button" && n.textContent==="Limpar" && p25.children[0].children.includes(n));
clear.handlers.click();assert.equal(map.style.display,"none");
send({...valid,gps:"enabled",gps_diag:{counts:{displayed:5},last:"displayed"}});
assert.match(gps.children[3].textContent,/Nenhum relatório/);
send(valid);now+=2300;tick();assert.equal(p25.children[2].textContent,"Sem atualização");
mode="dmr-neo";tick();assert.equal(p25.style.display,"none");
assert.equal(dmr.style.display,"block");
console.log("P25 panel and DMR/P25 isolation mock: OK");
