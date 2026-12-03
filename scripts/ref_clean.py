# Performer-free input pictures for the image model (faces never leave the machine).
#  python ref_clean.py <project_dir> masks         -> ref/hole_<set>.png  + overlay to check
#  python ref_clean.py <project_dir> jsx           -> work/fill_<set>.jsx : run in Photoshop (local content-aware fill)
#  python ref_clean.py <project_dir> compose       -> gen/in/<set>_clean.png : reference pixels outside the hole, fill inside
import sys, os
import numpy as np, cv2
import bgcfg
from bgcfg import P, imread, imwrite

root, rest = bgcfg.args()
c = bgcfg.load(root)
step = rest[0] if rest else "masks"


def person_mask(im):
    import torch
    from torchvision.models.detection import maskrcnn_resnet50_fpn_v2
    w = os.path.expanduser("~/.cache/torch/hub/checkpoints/maskrcnn_resnet50_fpn_v2_coco-73cbd019.pth")
    net = maskrcnn_resnet50_fpn_v2(weights=None, weights_backbone=None)
    net.load_state_dict(torch.load(w, map_location="cpu", weights_only=True))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    net.eval().to(dev)
    with torch.no_grad():
        o = net([torch.from_numpy(im[..., ::-1].copy()).permute(2, 0, 1).float().to(dev) / 255])[0]
    m = np.zeros(im.shape[:2], np.float32)
    for lab, sc, mk in zip(o["labels"], o["scores"], o["masks"]):
        if int(lab) == 1 and float(sc) > 0.6:
            m = np.maximum(m, mk[0].cpu().numpy())
    return (m > 0.4).astype(np.uint8) * 255


JSX = r"""#target photoshop
(function () { var dl = app.displayDialogs; app.displayDialogs = DialogModes.NO; var log = "OK";
  try { var m = app.open(new File("%(mask)s")); if (m.mode != DocumentMode.RGB) m.changeMode(ChangeMode.RGB);
    m.selection.selectAll(); m.selection.copy(); m.close(SaveOptions.DONOTSAVECHANGES);
    var d = app.open(new File("%(img)s")); if (d.mode != DocumentMode.RGB) d.changeMode(ChangeMode.RGB); d.flatten();
    var ch = d.channels.add(); d.activeChannels = [ch]; d.paste(); d.selection.deselect(); d.selection.load(ch, SelectionType.REPLACE);
    d.activeChannels = d.componentChannels; var de = new ActionDescriptor();
    de.putEnumerated(charIDToTypeID("Usng"), charIDToTypeID("FlCn"), stringIDToTypeID("contentAware"));
    de.putUnitDouble(charIDToTypeID("Opct"), charIDToTypeID("#Prc"), 100);
    de.putEnumerated(charIDToTypeID("Md  "), charIDToTypeID("BlnM"), charIDToTypeID("Nrml"));
    executeAction(charIDToTypeID("Fl  "), de, DialogModes.NO); d.selection.deselect(); ch.remove();
    d.saveAs(new File("%(out)s"), new PNGSaveOptions(), true, Extension.LOWERCASE); d.close(SaveOptions.DONOTSAVECHANGES);
  } catch (e) { log = "ERROR " + e; } app.displayDialogs = dl; var f = new File("%(out)s.log"); f.open("w"); f.write(log); f.close(); })();
"""
for nm, s in c["sets"].items():
    ref, hole = P(root, s["reference"]), P(root, "ref", "hole_%s.png" % nm)
    if step == "masks":
        im = imread(ref)
        m = np.zeros(im.shape[:2], np.uint8) if s.get("person_polygons") else person_mask(im)
        for poly in s.get("person_polygons", []) + s.get("extra_polygons", []):       # hats and thin parts the detector misses
            cv2.fillPoly(m, [np.array(poly, np.int32)], 255)
        r = s.get("dilate_px", 9)
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
        for poly in s.get("keep_polygons", []):                                        # props in front of the performer
            cv2.fillPoly(m, [np.array(poly, np.int32)], 0)
        imwrite(hole, m)
        ov = im.copy()
        ov[m > 0] = (0, 0, 255)
        imwrite(P(root, "ref", "hole_%s_check.png" % nm), ov)
        print(nm, "hole %.1f%% of the frame -> look at ref/hole_%s_check.png" % (100 * (m > 0).mean(), nm))
    elif step == "jsx":
        f = lambda p: os.path.abspath(p).replace("\\", "/")
        q = P(root, "work", "fill_%s.jsx" % nm)
        os.makedirs(os.path.dirname(q), exist_ok=True)
        open(q, "w", encoding="utf-8-sig").write(JSX % dict(mask=f(hole), img=f(ref), out=f(P(root, "ref", "fill_%s.png" % nm))))
        print(q)
    elif step == "compose":
        o, fl = imread(ref).astype(np.float32), imread(P(root, "ref", "fill_%s.png" % nm)).astype(np.float32)
        a = cv2.GaussianBlur((imread(hole, 0) > 0).astype(np.float32), (0, 0), 1.5)[..., None]
        imwrite(P(root, "gen", "in", nm + "_clean.png"), np.clip(o * (1 - a) + fl * a, 0, 255).astype(np.uint8))
        print("gen/in/%s_clean.png" % nm)
