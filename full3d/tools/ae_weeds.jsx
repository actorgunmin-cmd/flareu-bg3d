// Switches the weeds of every garden shot on or off in the open project (eye of the layers "잡초 | <shot>"; the sharp copy and the
// copy over the flower cluster follow by expression). Request file <project>/ae_weeds.json: {"on": false}. One undo step. Never saves.
(function () {
  var log = [], root = null, d = new File($.fileName).parent;
  for (var i = 0; i < 6 && d; i++) { if (new File(d.fsName + "/project.json").exists) { root = d.fsName; break; } d = d.parent; }
  try {
    var q = new File(root + "/ae_weeds.json"); q.encoding = "UTF-8"; q.open("r"); var R = eval("(" + q.read() + ")"); q.close();
    var p = app.project, W = "잡초 | ", n = 0;
    app.beginUndoGroup("weeds " + (R.on ? "on" : "off"));
    for (var i = 1; i <= p.numItems; i++) {
      var c = p.item(i);
      if (!(c instanceof CompItem) || !/^SC_E/.test(c.name)) continue;
      for (var j = 1; j <= c.numLayers; j++) if (c.layer(j).name.indexOf(W) == 0) { c.layer(j).enabled = !!R.on; n++; }
    }
    app.endUndoGroup();
    log.push((R.on ? "ON " : "OFF ") + n + " weeds layers");
  } catch (E) { log.push("ERROR " + E.toString() + " line " + E.line); try { app.endUndoGroup(); } catch (e3) {} }
  var out = new File(root + "/ae_weeds_log.txt"); out.encoding = "UTF-8"; out.open("w"); out.write(log.join("\n") + "\nDONE"); out.close();
})();
