// Read-only: saves chosen frames of the open comps at full resolution. Request file: <project>/ae_frames.json
//   {"out": "ae_check/mf", "tag": "before", "frames": {"E04": [12, 13, 14]}}      frame numbers count from 0 inside the shot
// -> <out>/<tag>_<shot>_<frame 4 digits>.png, log in ae_frames_log.txt. The preview resolution of the comps is put back afterwards.
(function () {
  var log = [], NF = 0, root = null, d = new File($.fileName).parent;
  for (var i = 0; i < 6 && d; i++) { if (new File(d.fsName + "/project.json").exists) { root = d.fsName; break; } d = d.parent; }
  try {
    var q = new File(root + "/ae_frames.json");
    q.encoding = "UTF-8"; q.open("r");
    var R = eval("(" + q.read() + ")"); q.close();
    var dir = root + "/" + R.out + "/"; new Folder(dir).create();
    var p = app.project;
    for (var i = 1; i <= p.numItems; i++) {
      var c = p.item(i);
      if (!(c instanceof CompItem) || !/^SC_[EGH]/.test(c.name)) continue;
      var rf = c.resolutionFactor, want = false;
      for (var j = 1; j <= c.numLayers; j++) { var m0 = /^BG3D \| (\w+)$/.exec(c.layer(j).name); if (m0 && R.frames[m0[1]]) want = true; }
      if (!want) continue;
      c.resolutionFactor = [1, 1];
      try {
        for (var j = 1; j <= c.numLayers; j++) {
          var ly = c.layer(j), m = /^BG3D \| (\w+)$/.exec(ly.name);
          if (!m || !R.frames[m[1]]) continue;
          var L = R.frames[m[1]];
          for (var k = 0; k < L.length; k++) {
            var n = ("0000" + L[k]).slice(-4);
            try { c.saveFrameToPng(ly.inPoint + (L[k] + 0.5) * c.frameDuration, new File(dir + R.tag + "_" + m[1] + "_" + n + ".png")); log.push("OK " + m[1] + " " + n); if (++NF % 4 == 0) { try { app.purge(PurgeTarget.IMAGE_CACHES); } catch (e2) {} } } catch (e) { log.push("FAILED " + m[1] + " " + n + " " + e.toString()); }
          }
        }
      } finally { c.resolutionFactor = rf; }
    }
  } catch (E) { log.push("ERROR " + E.toString() + " line " + E.line); }
  var out = new File(root + "/ae_frames_log.txt"); out.encoding = "UTF-8"; out.open("w"); out.write(log.join("\n") + "\nDONE"); out.close();
})();
