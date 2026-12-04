// 2026-12-04: "KEY FIX | FlareU_A-E01" had been moved off the centre (position 1416,1443) so the performer sat lower-left of the
// set and was cut by the block. Puts every KEY FIX layer's transform back on its KEY layer's (all are centred, scale 100, no rotation).
// One undo step, never saves. Log: <project>/ae_fix_keyfix_log.txt
(function () {
  var log = [], root = null, d = new File($.fileName).parent;
  for (var i = 0; i < 6 && d; i++) { if (new File(d.fsName + "/project.json").exists) { root = d.fsName; break; } d = d.parent; }
  function v2s(p) { try { return p.value.toString(); } catch (e) { return "err " + e.message; } }
  try {
    var p = app.project;
    app.beginUndoGroup("KEY FIX transform back");
    for (var i = 1; i <= p.numItems; i++) {
      var c = p.item(i);
      if (!(c instanceof CompItem) || !/^SC_/.test(c.name)) continue;
      for (var j = 1; j <= c.numLayers; j++) {
        var L = c.layer(j), m = /^KEY FIX \| (.+)$/.exec(L.name);
        if (!m) continue;
        var K = null;
        try { K = c.layer("KEY | " + m[1]); } catch (e) {}
        if (!K) { log.push("no KEY for " + L.name); continue; }
        var t = L.property("ADBE Transform Group"), tk = K.property("ADBE Transform Group"), ch = [];
        var P = t.property("ADBE Position");
        var sep = false; try { sep = P.dimensionsSeparated; } catch (e) {}
        var names = ["ADBE Anchor Point", "ADBE Position", "ADBE Scale", "ADBE Rotate Z"];
        if (sep) { try { P.dimensionsSeparated = false; ch.push("pos dims joined"); } catch (e) { ch.push("sep " + e.message); } }
        for (var k = 0; k < names.length; k++) {
          var a = t.property(names[k]), b = tk.property(names[k]);
          if (!a || !b) continue;
          var before = v2s(a), want = b.value, same = false;
          try { same = (a.numKeys == 0 && before == want.toString()); } catch (e) {}
          if (same) continue;
          while (a.numKeys) a.removeKey(1);
          if (a.expressionEnabled) { a.expression = ""; }
          a.setValue(want);
          ch.push(names[k].replace("ADBE ", "") + " " + before + " -> " + v2s(a));
        }
        log.push(c.name.slice(0, 4) + " " + L.name + (ch.length ? " : " + ch.join(" | ") : " ok"));
      }
    }
    app.endUndoGroup();
  } catch (E) { log.push("ERROR " + E.toString() + " line " + E.line); try { app.endUndoGroup(); } catch (e3) {} }
  var out = new File(root + "/ae_fix_keyfix_log.txt"); out.encoding = "UTF-8"; out.open("w"); out.write(log.join("\n") + "\nDONE"); out.close();
})();
