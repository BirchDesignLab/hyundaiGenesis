// Browser test. Evaluate this function in a fresh private studio built with
// --roads, once per location. All changes are to the current view only.
() => {
  const initial = JSON.stringify(recipe());
  const preset = skins.map(sk => ({
    theme: sk.name, sha256: sk.sha256,
    edits: [...sk.roads].sort((a,b) => a.id-b.id || a.channel-b.channel)
  }));
  if (!real || disabledLayers.size || $("studio").hidden || document.querySelector("dialog[open]") ||
      JSON.stringify(recipe().themes) !== JSON.stringify(preset)) {
    throw Error("Open a fresh --roads page with all layers visible");
  }
  const results = [];
  function choose(id, value) {
    $(id).value = value;
    $(id).dispatchEvent(new Event("change"));
  }
  const start = [$("place").value, $("theme").value, level];
  try {
    for (const [index, view] of roads.views.entries()) {
      choose("place", index);
      for (const sk of skins) {
        choose("theme", sk.name);
        for (const zoom of [-2, 0, 2]) {
          $("home").click();
          for (let i=0; i<Math.abs(zoom); i++) $(zoom<0?"minus":"plus").click();
          for (const draw of [5,6,13,14,15,17]) {
            choose("drawLevel", draw);
            const row = preview.measureRoads();
            if (row.count !== 0 && row.edited <= row.stock) throw Error("Median road contrast did not improve");
            results.push({view:view.name, theme:sk.name, zoom, level:draw, ...row});
          }
        }
      }
    }
  } finally {
    choose("place", start[0]);
    choose("theme", start[1]);
    choose("drawLevel", start[2]);
  }
  if (initial !== JSON.stringify(recipe())) throw Error("View changes mutated the recipe");
  return {version:snap.nav, map:snap.map, coverage:$("coverage").textContent, results};
}
