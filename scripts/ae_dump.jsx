// Read-only: lists the open project's comps and layers to a text file. Changes nothing.
(function () {
  var out = new File(Folder.desktop.fsName + "/ae_dump.txt");
  out.encoding = "UTF-8";
  var L = [];
  try {
    var p = app.project;
    L.push("PROJECT\t" + (p.file ? p.file.fsName : "(unsaved)") + "\titems=" + p.numItems);
    var act = p.activeItem;
    L.push("ACTIVE\t" + (act ? act.name : "(none)") + (act && act instanceof CompItem ? "\ttime=" + act.time : ""));
    for (var i = 1; i <= p.numItems; i++) {
      var it = p.item(i);
      if (it instanceof CompItem) {
        L.push("COMP\t" + it.id + "\t" + it.name + "\t" + it.width + "x" + it.height + "\tfps=" + it.frameRate + "\tdur=" + it.duration.toFixed(3) + "\tlayers=" + it.numLayers + "\tfolder=" + it.parentFolder.name + "\trenderer=" + it.renderer);
        for (var j = 1; j <= it.numLayers; j++) {
          var ly = it.layer(j), kind = "AV", src = "", extra = "";
          if (ly instanceof CameraLayer) { kind = "CAMERA"; extra = "zoom=" + ly.property("ADBE Camera Options Group").property("ADBE Camera Zoom").value.toFixed(1) + " posKeys=" + ly.property("ADBE Transform Group").property("ADBE Position").numKeys; }
          else if (ly instanceof LightLayer) kind = "LIGHT";
          else if (ly instanceof TextLayer) kind = "TEXT";
          else if (ly instanceof ShapeLayer) kind = "SHAPE";
          else if (ly.nullLayer) kind = "NULL";
          if (ly instanceof AVLayer && ly.source) {
            src = ly.source.name + " [" + ly.source.width + "x" + ly.source.height + "]";
            if (ly.source instanceof FootageItem && ly.source.file) src += " " + ly.source.file.fsName;
            else if (ly.source instanceof CompItem) src += " (comp)";
            var fx = ly.property("ADBE Effect Parade"), names = [];
            for (var k = 1; fx && k <= fx.numProperties; k++) names.push(fx.property(k).matchName);
            var mk = ly.property("ADBE Mask Parade");
            extra = "3d=" + ly.threeDLayer + " masks=" + (mk ? mk.numProperties : 0) + " fx=" + names.join(",") + " matte=" + (ly.hasTrackMatte ? "y" : "n") + " blend=" + ly.blendingMode;
          }
          L.push("  LAYER\t" + j + "\t" + kind + "\t" + ly.name + "\ton=" + ly.enabled + "\tin=" + ly.inPoint.toFixed(3) + "\tout=" + ly.outPoint.toFixed(3) + "\tstart=" + ly.startTime.toFixed(3) + "\tparent=" + (ly.parent ? ly.parent.index : "-") + "\t" + src + "\t" + extra);
        }
      } else if (it instanceof FootageItem) {
        L.push("FOOTAGE\t" + it.id + "\t" + it.name + "\t" + it.width + "x" + it.height + "\tdur=" + it.duration.toFixed(3) + "\tfps=" + it.frameRate + "\t" + (it.file ? it.file.fsName : "(solid/none)") + "\tfolder=" + it.parentFolder.name);
      }
    }
  } catch (e) { L.push("ERROR\t" + e.toString() + " line " + e.line); }
  out.open("w");
  out.write(L.join("\n"));
  out.close();
})();
