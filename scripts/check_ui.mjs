// Offline JS behavior tests with a minimal DOM test double, not a real browser.
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import assert from "node:assert/strict";
const html=readFileSync(new URL("../docs/index.html",import.meta.url),"utf8");
const raw=html.match(/<script id="research-data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const source=html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
class Node {
  constructor(props={}) {
    Object.assign(this,{value:"",checked:false,dataset:{},textContent:"",innerHTML:"",listeners:{},attributes:{},classList:{toggle(){},remove(){}}},props);
  }
  addEventListener(name,fn){this.listeners[name]=fn;}
  setAttribute(k,v){this.attributes[k]=v;}
  querySelectorAll(){return this.children||[];}
  fire(name,event={}){return this.listeners[name]?.(event);}
}
const node=(props)=>new Node(props);
const versionButtons=["v0.1","v0.2","v0.3","v0.4","v0.4.2"].map(version=>node({dataset:{version},closest(){return this;}}));
const gateInputs=Array.from({length:5},(_,i)=>node({dataset:{gate:"gate "+i}}));
const els={"research-data":node({textContent:raw}),host:node({value:"chat"}),scope:node({value:"chat",options:["chat","workspace","global"].map(value=>({value,disabled:false}))}),prompt:node(),"host-note":node(),"copy-status":node(),copy:node(),scenario:node({value:"simple"}),delegation:node(),capability:node(),reviewer:node(),route:node(),gates:node({children:gateInputs}),"gate-result":node(),"reset-gates":node(),experiments:node({children:versionButtons}),"evidence-content":node()};
let copied;
let context={document:{getElementById(id){assert(els[id],id);return els[id];}},navigator:{clipboard:{async writeText(t){copied=t;}}},window:{},console};
runInNewContext(source,context);
assert.match(els.prompt.textContent,/within this conversation/);
assert(els.scope.options[2].disabled);
els.host.value="codex";els.host.fire("change");els.scope.value="global";els.scope.fire("change");
assert.match(els.prompt.textContent,/CODEX_HOME/);
assert.match(els.prompt.textContent,/only after I explicitly authorize/);
await els.copy.fire("click");assert.equal(copied,els.prompt.textContent);assert.match(els["copy-status"].textContent,/copied/);
els.host.value="antigravity";els.scope.value="workspace";els.host.fire("change");
assert.match(els.prompt.textContent,/\.agents\/rules\/ucos\.md/);
els.host.value="other";els.host.fire("change");assert.match(els.prompt.textContent,/do not guess a path/);
els.host.value="chat";els.host.fire("change");assert.equal(els.scope.value,"chat");
const route=(scenario,delegation,capability,reviewer,expected)=>{els.scenario.value=scenario;els.delegation.checked=delegation;els.capability.checked=capability;els.reviewer.checked=reviewer;els.scenario.fire("change");assert.match(els.route.innerHTML,expected)};
route("simple",true,true,true,/Direct execution/);
route("repeat",false,false,false,/Direct \/ deterministic first/);
route("repeat",true,true,false,/Reuse the approved capability/);
route("parallel",false,false,false,/Direct staged execution/);
route("parallel",true,false,false,/Bounded delegation candidate/);
route("conflict",false,false,false,/Corroborate directly/);
route("conflict",false,false,true,/Independent evaluation/);
assert.match(els["gate-result"].innerHTML,/0 \/ 5/);
gateInputs.forEach(x=>x.checked=true);els.gates.fire("change");
assert.match(els["gate-result"].innerHTML,/Eligible for authorized promotion/);
gateInputs[2].checked=false;els.gates.fire("change");assert.match(els["gate-result"].innerHTML,/Keep candidate experimental/);
els["reset-gates"].fire("click");assert.match(els["gate-result"].innerHTML,/0 \/ 5/);
for(const b of versionButtons){els.experiments.fire("click",{target:b});assert(els["evidence-content"].innerHTML.includes(b.dataset.version));assert.equal(b.attributes["aria-pressed"],"true");assert.equal(versionButtons.filter(x=>x.attributes["aria-pressed"]==="true").length,1);}
assert.match(els["evidence-content"].innerHTML,/disabled in every arm/);
els.experiments.fire("click",{target:versionButtons[3]});assert.match(els["evidence-content"].innerHTML,/69\.98s/);assert.match(els["evidence-content"].innerHTML,/19 \+ 1/);
console.log("PASS: host/scope, copy, seven routing examples, gate pass/fail/reset, five evidence versions (DOM test double only)");
