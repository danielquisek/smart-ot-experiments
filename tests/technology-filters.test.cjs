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

test("original single-select chips and reset remain unchanged", () => {
  const {context,nodes,calls} = makeContext();
  vm.runInContext("renderTechChips()",context);
  const click = (id,name) => nodes[id].children.find(b=>b.textContent===name).onclick();
  const active = id => nodes[id].children.filter(b=>b.attrs["aria-pressed"]==="true").map(b=>b.textContent);
  const names = () => Array.from(vm.runInContext("filteredExperiments().map(e => e.name)",context));
  const all = names();
  assert.deepEqual(nodes.homeTechChips.children.map(b=>b.textContent), ["All","Colour","Annotation","Axis","Glyphs"]);
  assert.deepEqual(active("homeTechChips"), ["All"]);
  click("homeTechChips","Glyphs");
  assert.ok(names().includes("Rewrite"));
  assert.deepEqual(active("techChips"), ["Glyphs"]);
  click("techChips","Colour");
  assert.deepEqual(active("homeTechChips"), ["Colour"]);
  assert.ok(!names().includes("Rewrite"));
  click("techChips","All");
  assert.deepEqual(names(),all);
  assert.deepEqual(calls,{home:3,list:3});
});
test("category and technology filters remain independent", () => {
  const {context,nodes} = makeContext();
  vm.runInContext("renderChips(); renderTechChips();",context);
  nodes.homeGroupChips.children.find(b=>b.textContent==="Typography & font technology").onclick();
  const cats = () => Array.from(vm.runInContext("filteredExperiments().map(e => e.group)",context));
  assert.ok(cats().length>0 && cats().every(c=>c==="Typography & font technology"));
  nodes.techChips.children.find(b=>b.textContent==="Axis").onclick();
  assert.ok(Array.from(vm.runInContext("filteredExperiments().map(e => e.name)",context)).includes("VariableCOLR"));
  nodes.chips.children.find(b=>b.textContent==="Expressive type").onclick();
  assert.ok(cats().every(c=>c==="Expressive type"));
  assert.equal(nodes.homeTechChips.children.find(b=>b.textContent==="Axis").attrs["aria-pressed"],"true");
  nodes.homeTechChips.children.find(b=>b.textContent==="All").onclick();
  assert.ok(cats().length>0 && cats().every(c=>c==="Expressive type"));
});
test("original markup retained without new filter heading or chip styling", () => {
  assert.match(html, /<div class="chips tech-chips" id="homeGroupChips"><\/div>\s*<div class="chips tech-chips" id="homeTechChips" style="margin-top:16px"><\/div>/);
  assert.match(html, /<div class="chips" id="chips"><\/div>\s*<div class="chips" id="techChips"><\/div>/);
  assert.doesNotMatch(html, /filter-label|technology-chips|Match all selected/);
});
