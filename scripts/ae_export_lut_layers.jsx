// Rebuilds lut/FlareU_LUT_layers.aep. Put a COPY of the project next to this script as _copy.aep, then run in a separate, empty instance:
//   AfterFX.com -m -noui -r ae_export_lut_layers.jsx
// Refuses to run if this instance already has anything open, so it can never touch the working project.
(function () {
  var here = new File($.fileName).parent.fsName, log = [];
  function out() { var f = new File(here + "/_make_lut_aep.log"); f.encoding = "UTF-8"; f.open("w"); f.write(log.join("\n")); f.close(); }
  if (app.project.file || app.project.numItems > 0) { log.push("ABORT: this instance has a project open (" + app.project.numItems + " items)"); out(); return; }
  app.beginSuppressDialogs();
  try {
    app.open(new File(here + "/_copy.aep"));
    var p = app.project, keep = [];
    for (var i = 1; i <= p.numItems; i++) {
      var c = p.item(i), m = c instanceof CompItem ? /^SC_([A-Z])_/.exec(c.name) : null;
      if (!m) continue;
      for (var j = c.numLayers; j >= 1; j--) {
        var n = c.layer(j).name;
        if (n.indexOf("LogC Return") != 0 && n.indexOf("AI Input") != 0) { c.layer(j).locked = false; c.layer(j).remove(); }
      }
      c.name = "LUT_LAYERS_" + m[1];
      keep.push(c);
      for (var j = 1; j <= c.numLayers; j++) {
        var fx = c.layer(j).property("ADBE Effect Parade"), s = [];
        for (var k = 1; k <= fx.numProperties; k++) s.push(fx.property(k).name + "(" + fx.property(k).matchName + ")");
        log.push(c.name + " | " + c.layer(j).name + " | on=" + c.layer(j).enabled + " | " + s.join(" > "));
      }
    }
    p.reduceProject(keep);
    for (var i = p.numItems; i >= 1; i--) { var it = p.item(i); if (it instanceof FootageItem && it.file) { log.push("removed footage " + it.name); it.remove(); } }
    for (var i = p.numItems; i >= 1; i--) { var it = p.item(i); if (it instanceof FolderItem && it.numItems == 0) it.remove(); }
    p.save(new File(new File(here).parent.fsName + "/lut/FlareU_LUT_layers.aep"));
    log.push("SAVED items=" + p.numItems);
  } catch (e) { log.push("ERROR " + e.toString() + " line " + e.line); }
  app.endSuppressDialogs(false);
  out();
  app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
  app.quit();
})();
