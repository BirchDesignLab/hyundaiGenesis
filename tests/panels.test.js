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

function viewer(home = false) {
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
    label, home, theme:"theme" + i, stock:"stock" + i, edited:"edited" + i, matched:String(i)
  }));
  vm.runInNewContext(script.replace("{{panels}}", JSON.stringify(rows)), {document});
  return {get, controls};
}

test("Home centers the divider on the map tile and restores it after viewing stock", () => {
  const {get, controls} = viewer(true);
  assert.equal(get("figure").style["--split"], "25%");
  assert.equal(get("#name").textContent, "Home · Milk");
  controls[0].onclick();
  assert.equal(get("figure").style["--split"], "100%");
  controls[1].onclick();
  assert.equal(get("figure").style["--split"], "25%");
  assert.equal(controls[1]["aria-pressed"], "true");
});

test("switching the palette keeps the slider and updates both captures and metrics", () => {
  const {get, controls} = viewer();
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
