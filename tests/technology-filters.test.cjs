/* Run with node --test tests/technology-filters.test.cjs. */
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const {group, tech} = {
  group: html.slice(html.indexOf("const GROUP_ORDER ="), html.indexOf("function renderList()")),
  tech: html.slice(html.indexOf("const EXPERIMENTS ="), html.indexOf("let paletteState ="))
};

function makeContext(){
  const nodes = {};
  const mk = () => ({
    children: [], attrs: {}, dataset: {},
    set innerHTML(_) { this.children = []; },
    appendChild(n) { this.children.push(n); },
    setAttribute(k,v) { this.attrs[k] = String(v); }
  });
  const doc = {getElementById(id){return nodes[id] ??= mk();}, createElement:mk};
  const calls = {home:0,list:0};
  const context = vm.createContext({document:doc,window:{},
    renderHome:()=>calls.home++,renderList:()=>calls.list++});
  vm.runInContext(tech + group,context);
  return {context,nodes,calls};
}

test("technology facet intersection, toggles, selected states and All reset", () => {
  const {context,nodes,calls} = makeContext();
  vm.runInContext("renderTechChips()",context);
  const click = (id,name) => nodes[id].children.find(b=>b.dataset.technology===name).onclick();
  const active = id => nodes[id].children.filter(b=>b.attrs["aria-pressed"]==="true").map(b=>b.dataset.technology);
  const names = () => Array.from(vm.runInContext("filteredExperiments().map(e => e.name)",context));
  const all = names();
  assert.deepEqual(active("homeTechChips"), ["All"]);
  click("homeTechChips","State machines");
  const machines = names();
  assert.ok(machines.includes("Math") && !machines.includes("Phonics"));
  assert.deepEqual(active("homeTechChips"), ["State machines"]);
  assert.deepEqual(active("techChips"), ["State machines"]);
  click("techChips","Annotation");
  assert.deepEqual(active("homeTechChips"), ["State machines","Annotation"]);
  const intersection = names();
  assert.ok(intersection.includes("Life") && !intersection.includes("Math"));
  assert.ok(intersection.every(n=>machines.includes(n)));
  click("homeTechChips","State machines");
  assert.deepEqual(active("techChips"), ["Annotation"]);
  click("techChips","All");
  assert.deepEqual(active("homeTechChips"), ["All"]);
  assert.deepEqual(names(),all);
  assert.deepEqual(calls,{home:4,list:4});
});

test("category selections remain independent; empty intersection is supported", () => {
  const {context,nodes} = makeContext();
  vm.runInContext("renderChips(); renderTechChips();",context);
  nodes.homeGroupChips.children.find(b=>b.textContent==="Typography & font technology").onclick();
  const cats = () => Array.from(vm.runInContext("filteredExperiments().map(e=>e.group)",context));
  assert.ok(cats().length>0 && cats().every(c=>c==="Typography & font technology"));
  nodes.techChips.children.find(b=>b.dataset.technology==="Variable font").onclick();
  assert.ok(Array.from(vm.runInContext("filteredExperiments().map(e=>e.name)",context)).includes("VariableCOLR"));
  nodes.techChips.children.find(b=>b.dataset.technology==="SVG").onclick();
  assert.equal(cats().length,0);
  nodes.chips.children.find(b=>b.textContent==="Expressive type").onclick();
  assert.equal(cats().length,0);
  assert.equal(nodes.homeTechChips.children.find(b=>b.dataset.technology==="Variable font").attrs["aria-pressed"],"true");
  nodes.homeTechChips.children.find(b=>b.dataset.technology==="All").onclick();
  assert.ok(cats().length>0 && cats().every(c=>c==="Expressive type"));
});
