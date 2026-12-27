// Minimal DOM and WebSocket doubles; not a real browser.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const nodes = [];
function node(tag) {
    const n = {tag, style: {}, children: [], handlers: {},
        get textContent() { return this._text || ""; },
        set textContent(x) { this._text=x; this.children=[]; },
        appendChild(x) { this.children.push(x); },
        setAttribute(k,v) { this[k]=v; }, addEventListener(k, f) { this.handlers[k] = f; }};
    nodes.push(n); return n;
}
let opened=[], sent=[], tick, listener, now = 1700000000000, frequency = 469000000, mode = "dmr-neo";
const context = {
    document: {body: node("body"), createElement: node},
    UI: {getDemodulator: () => ({get_modulation: () => mode}), getFrequency: () => frequency},
    ws: {send(msg){sent.push(JSON.parse(msg));},addEventListener(k,f) { listener=f; }, removeEventListener() { listener=null; }},
    window: {addEventListener(k,f) { f(); }, setInterval(f) { tick=f; }, open(url){ opened.push(url); }},
    Date: class extends Date { static now() { return now; } },
    Number, Math, JSON
};
for (const file of ["dsdneo-gps-ui.js","dsdneo-panel.js"]) vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../plugin",file),"utf8"),context);
tick(); now+=1000;
const send = v => listener({data: JSON.stringify({type:"metadata",value:{protocol:"DSD-NEO",status:"connected",frequency,mask:3,...v}})});
const speakers = nodes.filter(n=>n.tag==="button" && n.title && n.title.includes("áudio"));
assert.equal(speakers.length,2);
speakers[0].handlers.click();
assert.equal(sent.at(-1).params.dsd_neo_filter,2);
speakers[1].handlers.click();
assert.equal(sent.at(-1).params.dsd_neo_filter,0);
speakers[0].handlers.click();
assert.equal(sent.at(-1).params.dsd_neo_filter,1);
const gps = nodes.find(n=>n.tag==="section" && n!==nodes.find(x=>x.id==="dsd-neo-telemetry-panel"));
send({gps:"discovery",slots:[]}); assert.equal(gps.style.display,"block");
assert.match(gps.children[1].textContent,/Descoberta automática/);
send({event:"gps_detected",gps:"discovery",detected:{source:9999,family:"DMR",kind:"LRRP",slot:1}});
const list = gps.children[2].children[3];
send({event:"gps_diagnostic",gps:"discovery",gps_diag:{counts:{weak_check:2},last:"weak_check"}});
assert.match(gps.children[3].textContent,/Verificação insuficiente: 2/);
assert.match(list.children[0].children[0].textContent,/9999/);
assert.equal(list.children[0].children.some(x=>x.tag==="button"),false);
assert.match(gps.children[2].children[0].textContent,/sem posição/);
send({gps:"enabled",slots:[{slot:1,active:true,source:1234,target:99,cc:0}]});
assert.equal(gps.style.display,"block");
const button = gps.children[0]; button.handlers.click();
send({event:"position",gps:"enabled",authorized:true,detected:{source:1234,family:"DMR",kind:"LRRP",slot:1},position:{source:1234,family:"DMR",kind:"LRRP",slot:1,lat:-23,lon:-46,rx:now/1000,speed:0}});
assert.match(gps.children[2].children[0].textContent,/Latitude: -23.0000000/);
assert.match(gps.children[2].children[0].textContent,/Velocidade: 0 km\/h/);
const map = list.children[0].children.find(x=>x.tag==="button");
assert.ok(map); assert.equal(opened.length,0); map.handlers.click();
assert.equal(opened.length,1); assert.match(opened[0],/openstreetmap.org/);
send({event:"position",gps:"enabled",authorized:true,detected:{source:5678,family:"DMR",kind:"LOCN",slot:2},position:{source:5678,family:"DMR",kind:"LOCN",slot:2,lat:-24,lon:-47,rx:now/1000}});
assert.match(gps.children[2].children[1].textContent,/Radio ID: 5678/);
assert.match(gps.children[2].children[0].textContent,/Radio ID: 1234/);
send({gps:"enabled",slots:[]});
assert.match(gps.children[2].children[0].textContent,/Latitude/);
assert.match(gps.children[2].children[1].textContent,/Latitude/);
frequency+=12500; tick();
map.handlers.click(); assert.equal(opened.length,1);
assert.match(gps.children[2].children[0].textContent,/sem posição/);
assert.match(gps.children[2].children[1].textContent,/sem posição/);
assert.equal(gps.style.display,"block");
now+=1000; send({gps:"retuned",slots:[]});
assert.match(gps.children[1].textContent,/Alterne FM/);
const clear=nodes.find(n=>n.tag==="button" && n.textContent==="Limpar");
send({gps:"discovery",gps_diag:{counts:{valid_hidden:8},last:"valid_hidden"},slots:[]});
send({event:"gps_detected",gps:"discovery",detected:{source:9999,family:"DMR",kind:"LRRP",slot:1},gps_diag:{counts:{valid_hidden:8},last:"valid_hidden"}});
clear.handlers.click();
assert.match(list.children[0].textContent,/Nenhum GPS detectado/);
send({gps:"discovery",gps_diag:{counts:{valid_hidden:8},last:"valid_hidden"},slots:[]});
assert.match(gps.children[3].textContent,/Nenhum relatório/);
mode="nfm"; tick();
assert.equal(nodes.find(x=>x.id==="dsd-neo-telemetry-panel").style.display,"none");
console.log("GPS panel mock: OK");
