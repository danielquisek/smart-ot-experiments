/* Run with node --test tests/browser-compatibility.test.cjs. */
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const logic = html.slice(html.indexOf("const FONT_V ="), html.indexOf("const style = document.createElement"));
const experiments = ["AnimatedSVG", "Gradients", "VariableCOLR", "Phonics"];
const scenarios = [
  ["Chromium", {colrv1:true, svg:false, ios:false, gecko:false}, [true,false,false,false], [true,false,false,false]],
  ["Firefox", {colrv1:true, svg:true, ios:false, gecko:true}, [false,false,false,false], [false,false,false,false]],
  ["desktop Safari", {colrv1:false, svg:true, ios:false, gecko:false}, [false,true,true,false], [true,true,true,false]],
  ["iOS WebKit", {colrv1:false, svg:true, ios:true, gecko:false}, [true,true,true,false], [true,true,true,false]],
  ["older browser", {colrv1:false, svg:false, ios:false, gecko:false}, [true,true,true,false], [true,true,true,false]]
];
for (const [label, caps, fallback, warning] of scenarios) {
  test(label, () => {
    const queries = {"font-tech(color-COLRv1)":caps.colrv1,"font-tech(color-SVG)":caps.svg,"(-webkit-touch-callout:none)":caps.ios};
    const context = vm.createContext({CSS:{supports:q=>!!queries[q]},navigator:{userAgent:caps.gecko?"Mozilla/5.0 Gecko/20100101 Firefox/150.0":"Mozilla/5.0 (KHTML, like Gecko)"}});
    vm.runInContext(logic,context);
    experiments.forEach((name,i) => {
      const expected = "SmartOT-" + name + (fallback[i]?"-fallback":"");
      context.e = {name};
      const support = vm.runInContext("browserCompatibility(e)",context);
      assert.equal(support.file,expected);
      assert.equal(Boolean(support.warning),warning[i]);
      assert.match(vm.runInContext("fontFace(e)",context),new RegExp("fonts/"+expected+"\\.woff2"));
      for(const [folder,ext] of [["fonts","woff2"],["fonts-ttf","ttf"]])
        assert.ok(fs.existsSync(path.join(__dirname,"..",folder,expected+"."+ext)),expected);
    });
  });
}
test("palette and download keep the selected variant", () => {
  assert.match(html,/const \{file\} = browserCompatibility\(forExp\);\s+try \{\s+const r = await fetch\(`fonts-ttf\/\$\{file\}\.ttf/);
  assert.match(html,/a\.download = `\$\{paletteState\.file\}\.ttf`/);
});

test('specimen styles have balanced blocks and DataPlot stays static', () => {
  const css = html.match(/<style>([\s\S]*?)<\/style>/)[1];
  assert.equal((css.match(/{/g) || []).length, (css.match(/}/g) || []).length);
  assert.doesNotMatch(html, /id="plot(?:Width|Weight)"/);
});
