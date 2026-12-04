// Final composite layers in the open After Effects project. Safe to run again and again. One undo step ("SET layers"). Never saves.
// For every "BG3D | <shot>" layer (top to bottom, only what exists for the shot):
//   GRAIN FG | <shot>    film grain on the pieces in front (E04 E06 E07 E08)     - eye = on/off, opacity 50 % = strength measured on the performers
//   DOF FRAME R | <shot> E04 E06 E07: the framing flowers on the RIGHT only - eye off = they are gone (sharp or lens follows DOF FRAME)
//   FRAME3D R | <shot>   the same right flowers sharp (shy; shows only while DOF FRAME R is on and DOF FRAME is off)
//   DOF FRAME | <shot>   framing flowers in front, out of focus (lens; E04 E06 E07: the left ones) - eye off -> FRAME3D shows the same pieces sharp
//   FRAME3D | <shot>     the same framing pieces, sharp (hidden by expression while DOF FRAME is on)
//   FG3D | <shot>        flower cluster the performer passes behind (focus plane, sharp)
//   COLOR | <shot>       performer colour: adjustment layer (Levels per channel = temperature, exposure, shadows; Channel Mixer = saturation), matte = KEY FIX
//   SPILL | <shot>       green spill correction of the performer (Linear Light, matte = KEY FIX): eye = on/off, opacity = amount
//   KEY FIX | <clip>     cleaned key (edge green, matte levels, linear-light mix); the untouched KEY stays below with its eye off
//   GRAIN | <shot>       film grain of the background (Linear Light, matte = GRAIN M): eye = on/off, opacity 50 % = measured, 100 % = twice
//   SH3D | <shot>        shadow: adjustment layer, strength = opacity; matte = SH3D M | <shot>
//   DOF+ | <shot>        adjustable lens blur (Camera Lens Blur driven by the depth map Z | <shot>), eye off by default
//   \uc7a1\ucd08 | <shot>        weeds (garden): THE switch for all weeds of the shot - eye off = no weeds. Plate with weeds cut out where it differs
//                        from the plate without them (gen/grain/weeds_layer.py), with the depth of field; hidden by expression while DOF is off
//   DOF | <shot>         background with the rendered depth of field: eye = on/off, opacity = amount (garden: plate WITHOUT weeds)
//   \uc7a1\ucd08 \uc120\uba85 | <shot>   the same weeds sharp, for DOF off (shy; follows the eye of \uc7a1\ucd08 | <shot>)
//   BG3D | <shot>        sharp background (garden: without weeds)
//   (\uc7a1\ucd08 \uc55e | <shot> sits over FG3D: the weeds of the flower cluster in front, also follows \uc7a1\ucd08 | <shot>)
(function () {
  var log = [], root = null, d = new File($.fileName).parent;
  for (var i = 0; i < 6 && d; i++) { if (new File(d.fsName + "/project.json").exists) { root = d.fsName; break; } d = d.parent; }
  function rj(f) { f.encoding = "UTF-8"; f.open("r"); var o = eval("(" + f.read() + ")"); f.close(); return o; }
  try {
    var CFG = rj(new File(root + "/project.json")), PL = root + "/" + CFG.plate_dir + "/", SHD = PL + "shadow/";
    var LEV = rj(new File(SHD + "levels.json")), KD = root + "/AF/CorridorKey2_KEY_FINAL/", SPD = root + "/AF/CorridorKey2_SPILL_LL2/",
        KD2 = root + "/AF/CorridorKey2_KEY_FINAL2/", SPD3 = root + "/AF/CorridorKey2_SPILL_LL3/", GRD = PL + "grain/", p = app.project;
    //  KD2 / SPD3 (12-04 late): E04 E06 E07 key filled in behind the real paper flower (tools/key_holdfill.py) and the spill movie made from it
    var CLR = rj(new File(root + "/tools/color.json")), FORCE = false;       // FORCE: write the delivered COLOR / GRAIN values again over changed ones
    //          blur radius of DOF+ (comp pixels) per plate, chosen to match the rendered lens
    var RAD = { BG_E01_E03: 18, BG_E02: 33, BG_E04_E06_E07: 21, BG_E08: 21, BG_E05: 51, BG_E09_E12: 48, BG_E10: 60, BG_E11: 62, BG_G01_G05_G08: 10, BG_G02_G04_G06: 26, BG_G03_G07: 30, BG_H01: 9, BG_H02: 20 };
    //          review 12-04 evening: garden lens opened behind the focus plane (E10 kept); late evening (user: "a little less") 1.5x the old blur circle
    //          instead of 2x (E11 1.25x instead of 1.5x). Radii that still have one of the earlier defaults follow.
    var RAD0 = { BG_E01_E03: [12, 24], BG_E02: [22, 44], BG_E04_E06_E07: [14, 28], BG_E08: [14, 28], BG_E05: [34, 68], BG_E09_E12: [32, 64], BG_E11: [50, 75] };
    var WEED = "\uc7a1\ucd08 | ", WEEDS = "\uc7a1\ucd08 \uc120\uba85 | ", WEEDF = "\uc7a1\ucd08 \uc55e | ";
    function nw(path) { var f = new File(path.replace(/\/(BG|DOF|FG)_([^\/]+)$/, "/$1nw_$2")); return f.exists ? f.fsName : path; }      // plate without weeds, if there is one
    app.beginUndoGroup("SET layers");
    if (p.bitsPerChannel == 8) { p.bitsPerChannel = 16; log.push("bit depth 8 -> 16"); }
    var F = {}, items = {}, adj = null;
    function folder(n) { if (F[n]) return F[n]; for (var i = 1; i <= p.numItems; i++) if (p.item(i) instanceof FolderItem && p.item(i).name == n) return F[n] = p.item(i); return F[n] = p.items.addFolder(n); }
    for (var i = 1; i <= p.numItems; i++) {
      var it = p.item(i);
      if (it instanceof FootageItem && it.mainSource instanceof FileSource) {
        var fp = it.mainSource.file ? it.mainSource.file.fsName.replace(/\\/g, "/") : "";
        if (fp.indexOf("/BG_3D/") > 0 || /\/CorridorKey2_(KEY_FINAL2?|SPILL_LL[23]?)\//.test(fp)) { items[fp] = it; try { it.mainSource.reload(); } catch (e) {} }
      }
      if (it instanceof FootageItem && it.name == "SET adjustment") adj = it;
    }
    function foot(path, fold, seq) {
      var f = new File(path);
      var k = f.fsName.replace(/\\/g, "/");
      if (items[k]) return items[k];
      if (!f.exists) { log.push("MISSING " + path); return null; }
      var io = new ImportOptions(f);
      if (seq) { io.sequence = true; io.forceAlphabetical = false; }
      var t = p.importFile(io);
      t.parentFolder = folder(fold);
      try { t.mainSource.alphaMode = AlphaMode.STRAIGHT; } catch (e) {}
      if (seq) t.mainSource.conformFrameRate = 24000 / 1001;
      return items[k] = t;
    }
    for (var c = 1; c <= p.numItems; c++) {
      var comp = p.item(c);
      if (!(comp instanceof CompItem) || !/^SC_[EGH]/.test(comp.name)) continue;
      var have = {}, codes = [];
      for (var j = 1; j <= comp.numLayers; j++) { var nm = comp.layer(j).name; have[nm] = comp.layer(j); var mm = /^BG3D \| (\w+)$/.exec(nm); if (mm) codes.push(mm[1]); }
      for (var k = 0; k < codes.length; k++) {
        var code = codes[k], bg = have["BG3D | " + code], sh = CFG.shots[code], kx = null, sx = null;
        if (!sh) continue;
        var note = [], bgf = foot(nw(PL + sh.bg + ".png"), "BG_3D"), key = null;
        if (bgf && bg.source != bgf) { bg.replaceSource(bgf, false); note.push("bg swapped"); }
        for (var n in have) if (/^KEY \| FlareU_A-/.test(n) && n.indexOf("FlareU_A-" + code) > 0) key = have[n];
        function copyOf(src, name, item, before) {       // a duplicate with another source; keeps the LUT and the shot-match keys
          var l = have[name];
          if (!l) { l = src.duplicate(); l.name = name; l.locked = false; have[name] = l; l.enabled = true; note.push("+" + name); if (before) l.moveBefore(before); }
          if (l.source != item) l.replaceSource(item, false);
          return l;
        }
        function adjust(name, before) {
          var l = have[name];
          if (l && !l.adjustmentLayer) { l.remove(); l = null; }
          if (!l) {
            if (!adj) { var s = comp.layers.addSolid([.5, .5, .5], "SET adjustment", comp.width, comp.height, 1, comp.duration); adj = s.source; adj.parentFolder = folder("BG_3D"); s.remove(); }
            l = comp.layers.add(adj);
            l.adjustmentLayer = true; l.name = name; l.startTime = 0; l.inPoint = bg.inPoint; l.outPoint = bg.outPoint;
            l.moveBefore(before); have[name] = l; note.push("+" + name);
          }
          return l;
        }
        // depth of field
        var di = foot(nw(PL + sh.bg.replace("BG_", "DOF_") + ".png"), "BG_3D"), zi = foot(PL + sh.bg.replace("BG_", "Z_") + ".png", "BG_3D"), top = bg;
        if (di) { top = copyOf(bg, "DOF | " + code, di, bg); top.label = 10; }
        // weeds (garden): one switch, WEED + code; the sharp copy and the copy over the front cluster follow its eye
        var wsf = new File(PL + sh.bg.replace("BG_", "WS_") + ".png"), wdf = new File(PL + sh.bg.replace("BG_", "WD_") + ".png");
        if (wsf.exists && wdf.exists) {
          var fresh = !have[WEED + code], wl = copyOf(bg, WEED + code, foot(wdf.fsName, "BG_3D"), top);
          var wsl = copyOf(bg, WEEDS + code, foot(wsf.fsName, "BG_3D"), bg);
          if (fresh) { wl.label = 5; wsl.label = 5; wsl.shy = true; wl.enabled = true; wsl.enabled = true; }
          wl.transform.opacity.expression = 'try{ thisComp.layer("DOF | ' + code + '").active ? value : 0 }catch(e){ value }';
          wsl.transform.opacity.expression = 'try{ thisComp.layer("' + WEED + code + '").active ? value : 0 }catch(e){ 0 }';
          top = wl;
        }
        if (zi) {
          var z = have["Z | " + code];
          if (!z) { z = comp.layers.add(zi); z.name = "Z | " + code; z.startTime = bg.startTime; z.inPoint = bg.inPoint; z.outPoint = bg.outPoint; z.enabled = false; z.moveAfter(bg); z.label = 0; z.shy = true; have["Z | " + code] = z; note.push("+Z"); }
          if (z.source != zi) z.replaceSource(zi, false);
          var dp = adjust("DOF+ | " + code, top);
          if (dp.property("ADBE Effect Parade").numProperties == 0 || dp.label != 10) {
            while (dp.property("ADBE Effect Parade").numProperties) dp.property("ADBE Effect Parade").property(1).remove();
            var fx = dp.property("ADBE Effect Parade").addProperty("ADBE Camera Lens Blur");
            fx.property("ADBE Camera Lens Blur-0001").setValue(RAD[sh.bg] || 14);
            fx.property("ADBE Camera Lens Blur-0003").setValue(7);
            fx.property("ADBE Camera Lens Blur-0004").setValue(100);
            fx.property("ADBE Camera Lens Blur-0010").setValue(z.index);
            fx.property("ADBE Camera Lens Blur-0013").setValue(0.5);        // grey .5 of the depth map = focus plane
            fx.property("ADBE Camera Lens Blur-0021").setValue(1);
            dp.enabled = false; dp.label = 10;
          }
          try { var rr = dp.property("ADBE Effect Parade").property(1).property("ADBE Camera Lens Blur-0001"); if (RAD0[sh.bg] && (Math.abs(rr.value - RAD0[sh.bg][0]) < .01 || Math.abs(rr.value - RAD0[sh.bg][1]) < .01)) { rr.setValue(RAD[sh.bg]); note.push("DOF+ radius " + RAD[sh.bg]); } } catch (e) {}
          if (have[WEED + code]) dp.moveBefore(have[WEED + code]);
          top = dp;
        }
        // shadow
        var sm = new File(SHD + code + "/SH_" + code + "_0001.png");
        if (sm.exists && LEV[code]) {
          var mt = foot(sm.fsName, "BG_3D_shadow", true), m = have["SH3D M | " + code];
          var s = adjust("SH3D | " + code, top);
          var ep = s.property("ADBE Effect Parade"), lv = LEV[code];
          if (ep.numProperties == 0 || ep.property(1).matchName != "ADBE Pro Levels2") {
            while (ep.numProperties) ep.property(1).remove();
            ep.addProperty("ADBE Pro Levels2");
          }
          for (var q = 0; q < 3; q++) {       // red, green, blue: gamma, output black, output white
            ep.property(1).property("ADBE Pro Levels2-00" + (13 + 7 * q)).setValue(lv[q][2]);
            ep.property(1).property("ADBE Pro Levels2-00" + (14 + 7 * q)).setValue(lv[q][0]);
            ep.property(1).property("ADBE Pro Levels2-00" + (15 + 7 * q)).setValue(lv[q][1]);
          }
          s.enabled = true; s.label = 13;
          if (!m) {
            m = comp.layers.add(mt); m.name = "SH3D M | " + code; have[m.name] = m;
            m.startTime = bg.startTime; m.inPoint = bg.inPoint; m.outPoint = Math.min(bg.outPoint, m.startTime + mt.duration);
            m.transform.scale.setValue([comp.width / mt.width * 100, comp.height / mt.height * 100]);
            m.transform.position.setValue([comp.width / 2, comp.height / 2]); note.push("+matte");
          } else if (m.source != mt) m.replaceSource(mt, false);
          m.transform.anchorPoint.setValue([mt.width / 2, mt.height / 2]);
          m.transform.scale.setValue([comp.width / mt.width * 100, comp.height / mt.height * 100]);
          m.moveBefore(s);
          m.label = 13;
          s.setTrackMatte(m, TrackMatteType.LUMA);
        }
        // cleaned key
        if (key) {
          var kn = key.source.mainSource.file.name.replace(/_KEY(\.mov)$/i, "_KEY_FIX$1"), kf = new File(KD2 + kn), kfo = "CorridorKey2_KEY_FINAL2";
          if (!kf.exists) { kf = new File(KD + kn); kfo = "CorridorKey2_KEY_FINAL"; }
          if (kf.exists) {
            var ki = foot(kf.fsName, kfo); kx = have["KEY FIX | FlareU_A-" + code];
            if (!kx) { kx = key.duplicate(); kx.name = "KEY FIX | FlareU_A-" + code; have[kx.name] = kx; kx.moveBefore(key); kx.enabled = true; kx.label = 9; note.push("+KEY FIX"); }
            if (kx.source != ki) kx.replaceSource(ki, false);
            key.enabled = false;
          } else log.push("no key fix for " + code);
        }
        // background grain
        function grain(name, mname, mfile, before) {
          var gi = foot(GRD + "GRAIN_" + (code.charAt(0) == "E" ? "E" : "GH") + "_v2.mov", "BG_3D_grain"), gm = foot(GRD + mfile, "BG_3D_grain");
          if (!gi || !gm) return;
          if (gi.mainSource.loop < 60) gi.mainSource.loop = 60;
          var g = have[name], m = have[mname], fresh = !g;
          if (!g) { g = comp.layers.add(gi); g.name = name; have[name] = g; note.push("+" + name); }
          else if (g.source != gi) g.replaceSource(gi, false);
          if (fresh || FORCE) {
            g.startTime = bg.inPoint - ((k * 7) % 48) * comp.frameDuration; g.inPoint = bg.inPoint; g.outPoint = bg.outPoint;
            g.blendingMode = BlendingMode.LINEAR_LIGHT; g.transform.opacity.setValue(50); g.label = 14; g.enabled = true;
          }
          if (!m) { m = comp.layers.add(gm); m.name = mname; have[mname] = m; m.startTime = bg.startTime; m.inPoint = bg.inPoint; m.outPoint = bg.outPoint; m.label = 14; m.shy = true; }
          else if (m.source != gm) m.replaceSource(gm, false);
          g.moveBefore(before); m.moveBefore(g);
          g.setTrackMatte(m, TrackMatteType.LUMA); m.enabled = false;
        }
        if (key) grain("GRAIN | " + code, "GRAIN M | " + code, "GM_" + code + ".png", have["SH3D M | " + code] || have["DOF+ | " + code] || bg);
        // performer: spill, colour
        if (key && kx) {
          var sn = key.source.mainSource.file.name.replace(/_KEY\.mov$/i, "_SPILL.mov"), sf = new File(SPD3 + sn), sfo = "CorridorKey2_SPILL_LL3";
          if (!sf.exists || kfo != "CorridorKey2_KEY_FINAL2") { sf = new File(SPD + sn); sfo = "CorridorKey2_SPILL_LL"; }
          if (sf.exists) {
            var si = foot(sf.fsName, sfo), on = kx.enabled; sx = have["SPILL | " + code];
            if (!sx) {
              sx = kx.duplicate(); sx.name = "SPILL | " + code; have[sx.name] = sx; note.push("+SPILL");
              sx.replaceSource(si, false); sx.blendingMode = BlendingMode.LINEAR_LIGHT; sx.label = 11; sx.enabled = true; sx.moveBefore(kx); sx.parent = kx;
            } else if (sx.source != si) sx.replaceSource(si, false);
            sx.setTrackMatte(kx, TrackMatteType.ALPHA);
            kx.enabled = on;
          } else log.push("no spill movie for " + code);
          var cp = CLR[code];
          if (cp) {
            var old = have["COLOR | " + code], on2 = kx.enabled, cl = adjust("COLOR | " + code, sx || kx), ce = cl.property("ADBE Effect Parade");
            if (!old || FORCE || ce.numProperties < 2) {
              while (ce.numProperties) ce.property(1).remove();
              var le = ce.addProperty("ADBE Pro Levels2"); le.name = "\uc0c9\uc628\ub3c4 \u00b7 \ub178\ucd9c \u00b7 \uadf8\ub9bc\uc790";
              for (var q = 0; q < 3; q++) {
                le.property("ADBE Pro Levels2-00" + (11 + 7 * q)).setValue(cp.ib[q]);
                le.property("ADBE Pro Levels2-00" + (13 + 7 * q)).setValue(cp.g[q]);
                le.property("ADBE Pro Levels2-00" + (14 + 7 * q)).setValue(cp.ob[q]);
                le.property("ADBE Pro Levels2-00" + (15 + 7 * q)).setValue(cp.ow[q]);
              }
              var cm = ce.addProperty("ADBE CHANNEL MIXER"), yw = [.30, .59, .11]; cm.name = "\ucc44\ub3c4";
              for (var a1 = 0; a1 < 3; a1++) for (var b1 = 0; b1 < 3; b1++)
                cm.property("ADBE CHANNEL MIXER-00" + (a1 * 4 + b1 + 1 < 10 ? "0" : "") + (a1 * 4 + b1 + 1)).setValue(100 * ((a1 == b1 ? cp.sat : 0) + (1 - cp.sat) * yw[b1]));
              cl.label = 11; cl.enabled = true;
            }
            cl.inPoint = kx.inPoint; cl.outPoint = kx.outPoint;
            cl.moveBefore(sx || kx);
            cl.setTrackMatte(kx, TrackMatteType.ALPHA);
            kx.enabled = on2;
          }
        }
        // pieces in front
        var fg = have["FG3D | " + code], part = sh.bg.replace("BG_", "");
        if (fg) {
          var fi = foot(nw(PL + "FG_" + part + ".png"), "BG_3D"), fr = foot(PL + "FR_" + part + ".png", "BG_3D"), df = foot(PL + "DOFFR_" + part + ".png", "BG_3D");
          if (fi && fg.source != fi) fg.replaceSource(fi, false);
          var wff = new File(PL + "WF_" + part + ".png");
          if (wff.exists && have[WEED + code]) {
            var frw = !have[WEEDF + code], wfl = copyOf(fg, WEEDF + code, foot(wff.fsName, "BG_3D"), fg);
            if (frw) { wfl.label = 5; wfl.enabled = true; }
            wfl.transform.opacity.expression = 'try{ thisComp.layer("' + WEED + code + '").active ? value : 0 }catch(e){ 0 }';
          }
          // 12-04 evening (user): the right framing flowers on their own layer (E08, the next cut, has none): left = FRL_/DOFFRL_, right = FRR_/DOFFRR_
          var sp = { L: new File(PL + "FRL_" + part + ".png").exists && new File(PL + "DOFFRL_" + part + ".png").exists,
                     R: new File(PL + "FRR_" + part + ".png").exists && new File(PL + "DOFFRR_" + part + ".png").exists };
          if (sp.L && sp.R) { fr = foot(PL + "FRL_" + part + ".png", "BG_3D"); df = foot(PL + "DOFFRL_" + part + ".png", "BG_3D"); }
          if (fr) { var a = copyOf(fg, "FRAME3D | " + code, fr, fg);
            if (df) { var b = copyOf(fg, "DOF FRAME | " + code, df, a); b.label = 10;
              a.transform.opacity.expression = 'try{ thisComp.layer("DOF FRAME | ' + code + '").active ? 0 : value }catch(e){ value }';
              if (sp.L && sp.R) {      // DOF FRAME R = THE switch of the right flowers (eye off = gone); sharp or lens follows DOF FRAME
                var ar = copyOf(fg, "FRAME3D R | " + code, foot(PL + "FRR_" + part + ".png", "BG_3D"), b);
                var br = copyOf(fg, "DOF FRAME R | " + code, foot(PL + "DOFFRR_" + part + ".png", "BG_3D"), ar); br.label = 10;
                br.transform.opacity.expression = 'try{ thisComp.layer("DOF FRAME | ' + code + '").active ? value : 0 }catch(e){ value }';
                ar.transform.opacity.expression = 'try{ (thisComp.layer("DOF FRAME R | ' + code + '").active && !thisComp.layer("DOF FRAME | ' + code + '").active) ? value : 0 }catch(e){ value }';
                ar.shy = true;
              } } }
          grain("GRAIN FG | " + code, "GRAIN FG M | " + code, "GMF_" + code + ".png", have["DOF FRAME | " + code] || have["FRAME3D | " + code] || fg);
        }
        log.push("OK " + comp.name + " | " + code + " [" + note.join(", ") + "]");
      }
    }
    // footage of earlier versions that nothing uses any more, and their empty folders
    var OLD = ["/CorridorKey2_KEY_FIX/", "/CorridorKey2_KEY_FIX2/", "/CorridorKey2_KEY_CLEAN/", "/CorridorKey2_SPILL/", "/AF/_t/", "/grain/GRAIN_E_v1.mov", "/grain/GRAIN_GH_v1.mov"], gone = 0;
    for (var i = p.numItems; i >= 1; i--) { var o = p.item(i);
      if (!(o instanceof FootageItem) || !(o.mainSource instanceof FileSource) || !o.mainSource.file || o.usedIn.length) continue;
      var fp = o.mainSource.file.fsName.split("\\").join("/");
      for (var j = 0; j < OLD.length; j++) if (fp.indexOf(OLD[j]) >= 0) { o.remove(); gone++; break; } }
    for (var i = p.numItems; i >= 1; i--) { var o = p.item(i);
      if (o instanceof FolderItem && o.numItems == 0 && ("|CorridorKey2_KEY_FIX|CorridorKey2_KEY_FIX2|CorridorKey2_KEY_CLEAN|CorridorKey2_SPILL|").indexOf("|" + o.name + "|") >= 0) o.remove(); }
    if (gone) log.push("removed " + gone + " unused old footage items");
    app.endUndoGroup();
  } catch (e) { log.push("ERROR " + e.toString() + " line " + e.line); try { app.endUndoGroup(); } catch (e3) {} }
  var out = new File(root + "/ae_layers_log.txt");
  out.encoding = "UTF-8"; out.open("w"); out.write(log.join("\n") + "\nDONE"); out.close();
})();