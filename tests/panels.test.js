"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function element() {
  return {
    children: [], hidden: true, dataset: {}, style: {setProperty(key, value) {this[key] = value;}},
    setAttribute(name, value) {this[name] = value;},
    append(node) {this.children.push(node);}
  };
}

test("switching the palette keeps the slider and updates both captures and metrics", () => {
  const html = fs.readFileSync(path.join(__dirname, "../scripts/gen4lab/vm/compare.html"), "utf8");
  const script = html.split("<script>")[1].split("</script>")[0];
  const nodes = new Map();
  const get = name => {
    if (!nodes.has(name)) nodes.set(name, element());
    return nodes.get(name);
  };
  const controls = [100, 50, 0].map(split => ({...element(), dataset:{split:String(split)}}));
  const document = {
    querySelector: get,
    getElementById: id => get("#" + id),
    querySelectorAll: selector => selector === "[data-split]" ? controls : [],
    createElement: element,
  };
  const rows = ["Milk", "Caffé Latte", "Mocha", "Night"].map((label, i) => ({
    label, theme:"theme" + i, stock:"stock" + i, edited:"edited" + i, matched:String(i)
  }));
  vm.runInNewContext(script.replace("{{panels}}", JSON.stringify(rows)), {document});
  const tabs = get("#themes");
  assert.equal(tabs.hidden, false);
  assert.equal(tabs.children.length, 4);
  assert.equal(get("#stock").src, "stock0");
  assert.equal(controls[1]["aria-pressed"], "true");
  get("input").value = "35";
  get("input").oninput();
  tabs.children[3].onclick();
  assert.equal(get("#stock").src, "stock3");
  assert.equal(get("#edited").src, "edited3");
  assert.equal(get("#matched").textContent, "3");
  assert.equal(tabs.children[3]["aria-pressed"], "true");
  assert.equal(get("figure").style["--split"], "35%");
  controls[2].onclick();
  assert.equal(get("i").hidden, true);
  assert.equal(get("figure").style["--split"], "0%");
});
