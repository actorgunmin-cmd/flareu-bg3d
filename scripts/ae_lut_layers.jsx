// Puts the two LUT layers on top of the ACTIVE scene comp and writes their per-shot keys:
//   1  "LogC Return | AI Rec.709 to LogC"            (off; Undo Shot Match gamma 1/g, then the Rec.709 -> LogC LUT)
//   2  "AI Input | LogC to Rec.709 + Shot Match"     (on;  ALEXA LogC -> Rec.709, then Shot Match gamma g)
// Layers come from lut/FlareU_LUT_layers.aep, gammas from lut/flareu-shot-gamma.csv (shot,red,green,blue - add a row per new shot).
// Shots are found by plate layer/source names like FlareU_A-E01.mov. One undo step, project is not saved. Log on screen and in work.
(function () {
  var base = new File($.fileName).parent.parent.fsName + "/lut/", log = [], comp = app.project.activeItem;
  var IDS = ["ADBE Pro Levels2-0013", "ADBE Pro Levels2-0020", "ADBE Pro Levels2-0027"];
  function done() { var f = new File(new File($.fileName).parent.parent.fsName + "/ae_lut_layers_log.txt"); f.encoding = "UTF-8"; f.open("w"); f.write(log.join("\n")); f.close(); }
  try {
    if (!(comp instanceof CompItem)) throw new Error("open the scene comp first");
    for (var j = 1; j <= comp.numLayers; j++) if (/^(LogC Return|AI Input)/.test(comp.layer(j).name)) throw new Error("this comp already has the LUT layers");
    var csv = new File(base + "flareu-shot-gamma.csv"), g = {}, cuts = [], seen = {};
    csv.open("r"); var rows = csv.read().split(/\r?\n/); csv.close();
    for (var r = 1; r < rows.length; r++) if (rows[r]) { var v = rows[r].split(","); g[v[0]] = [Number(v[1]), Number(v[2]), Number(v[3])]; }
    for (var j = 1; j <= comp.numLayers; j++) {
      var ly = comp.layer(j), m = /FlareU_[A-Z]-([A-Z]\d{2})/i.exec(ly.name) || (ly.source ? /FlareU_[A-Z]-([A-Z]\d{2})/i.exec(ly.source.name) : null);
      if (!m || seen[m[1]] || /^(BG|FG)3D/.test(ly.name)) continue;
      seen[m[1]] = true;
      if (!g[m[1]]) { log.push("NO GAMMA for " + m[1] + " - using 1,1,1 (add it to the csv)"); g[m[1]] = [1, 1, 1]; }
      cuts.push({ code: m[1], t: Math.round(ly.inPoint / comp.frameDuration) * comp.frameDuration, g: g[m[1]] });
    }
    if (!cuts.length) throw new Error("no FlareU shots in this comp");
    cuts.sort(function (a, b) { return a.t - b.t; });
    app.beginUndoGroup("FlareU LUT layers");
    var fold = app.project.importFile(new ImportOptions(new File(base + "FlareU_LUT_layers.aep"))), src = null;
    for (var i = 1; i <= app.project.numItems; i++) if (app.project.item(i) instanceof CompItem && app.project.item(i).name == "LUT_LAYERS_E") src = app.project.item(i);
    var names = ["AI Input", "LogC Return"];
    for (var n = 0; n < 2; n++) {
      var from = null;
      for (var j = 1; j <= src.numLayers; j++) if (src.layer(j).name.indexOf(names[n]) == 0) from = src.layer(j);
      from.copyToComp(comp);
      var L = comp.layer(1);
      L.startTime = 0; L.inPoint = 0; L.outPoint = comp.duration;
      L.enabled = n == 0;
      if (comp.width != L.source.width || comp.height != L.source.height) L.property("ADBE Transform Group").property("ADBE Scale").setValue([100 * comp.width / L.source.width, 100 * comp.height / L.source.height]);
      L.property("ADBE Transform Group").property("ADBE Position").setValue([comp.width / 2, comp.height / 2]);
      var lv = L.property("ADBE Effect Parade").property("ADBE Pro Levels2");
      for (var c = 0; c < 3; c++) {
        var P = lv.property(IDS[c]);
        while (P.numKeys) P.removeKey(P.numKeys);
        for (var k = 0; k < cuts.length; k++) {
          var key = P.addKey(cuts[k].t);
          P.setValueAtKey(key, n == 0 ? cuts[k].g[c] : 1 / cuts[k].g[c]);
          P.setInterpolationTypeAtKey(key, KeyframeInterpolationType.HOLD, KeyframeInterpolationType.HOLD);
        }
      }
      log.push("LAYER " + L.name + " on=" + L.enabled + " keys=" + lv.property(IDS[0]).numKeys);
    }
    app.endUndoGroup();
    for (var k = 0; k < cuts.length; k++) log.push("SHOT " + cuts[k].code + " t=" + cuts[k].t.toFixed(3) + " gamma " + cuts[k].g.join(","));
  } catch (e) { log.push("ERROR " + e.toString() + " line " + e.line); try { app.endUndoGroup(); } catch (e2) {} }
  done();
})();
