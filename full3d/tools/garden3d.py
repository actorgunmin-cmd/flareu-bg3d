# Paper flower hill - fully modelled set. blender -b --python tools/garden3d.py -- <project_dir> <out.png> [pct] [samples] [cam]
import bpy, sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pc
from pc import *
from ground import row, floor_dust, bed, tuft, crumbs, petals, mound, GRASS, SOIL
# user 12-04 evening: "back to just before the weeds were planted - only the floor": none of the ground dressing of ground.py (soil beds and
# rows, grass tufts, pebbles, fallen petals, soil stain worked into the floor). FLU_GROUND=1 brings it back. (ground.py uses its own
# random generators, so leaving it out changes nothing else in the set.)
GROUND = os.environ.get("FLU_GROUND", "0") == "1"
if not GROUND:
    row = floor_dust = bed = tuft = crumbs = petals = mound = (lambda *a__, **k__: None)

a = sys.argv[sys.argv.index("--") + 1:]
ROOT, OUT = a[0], a[1]
PCT = int(a[2]) if len(a) > 2 else 50
SMP = int(a[3]) if len(a) > 3 else 128
CAMN = a[4] if len(a) > 4 else "E04"
random.seed(21)
setup(1672, 941, 1857.8, 1.81, -2.45)
PAPER.update(scale=1.0, felt=True, edge_px=1.7, edge_t=.26, edge=.24, edge_hex="#ffffd0", leaf=leaf_soft, crease=.8, petal=.62, root=.17)
SKY, MTN, HILL, FLOOR, PROP, FLORA, HERO, FG = (coll(n) for n in ("10_SKY", "20_MTN", "30_HILLS", "40_FLOOR", "50_PROPS", "60_FLORA", "70_HERO", "80_FG"))
SY = 22.0

# ---------------------------------------------------------------- floor and sky board
bm = bmesh.new()
bm.faces.new([bm.verts.new(p) for p in ((-30, -4, 0), (30, -4, 0), (30, SY + .1, 0), (-30, SY + .1, 0))])
PAPER.update(fibre=2.0, tooth=1.4, mottle=2.6)
obj("Floor", bm, FLOOR, [paper("#eeab9a", rough=0.8, key="floor")], loc=Vector((0, 0, 0)))
PAPER.update(fibre=1.0, tooth=1.0, mottle=1.0)
bm = bmesh.new()
bm.faces.new([bm.verts.new(p) for p in ((-30, SY, -.5), (30, SY, -.5), (30, SY, 16), (-30, SY, 16))])
sm = paper("#6faef4", key="sky").copy()
nt = sm.node_tree
hs = next(n for n in nt.nodes if n.type == 'HUE_SAT')
tc, sp, mr, mx = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMapRange", "ShaderNodeMix"))
mx.data_type = 'RGBA'
mr.inputs[1].default_value, mr.inputs[2].default_value = 1.5, 6.2
mx.inputs[6].default_value, mx.inputs[7].default_value = lin("#8bc8ff") + [1], lin("#61a6f2") + [1]
nt.links.new(tc.outputs["Object"], sp.inputs[0])
nt.links.new(sp.outputs[2], mr.inputs[0])
nt.links.new(mr.outputs[0], mx.inputs[0])
nt.links.new(mx.outputs[2], hs.inputs["Color"])
obj("SkyBoard", bm, SKY, [sm], loc=Vector((0, 0, 0)))
CL = "#dfdff8"
card("Cloud_L", round_tips(arcs([((155, 166), (166, 153), (192, 150)), ((192, 150), (242, 118), (297, 133)), ((297, 133), (340, 115), (375, 121)),
                      ((375, 121), (452, 97), (517, 162)), ((517, 162), (557, 163), (592, 181)), ((592, 181), (620, 184), (633, 198)),
                      ((633, 198), (600, 211), (548, 208)), ((548, 208), (495, 212), (437, 201)), ((437, 201), (345, 209), (258, 186)), ((258, 186), (200, 188), (155, 166))], 26), 5.5),
     SY - .058, CL, SKY, thick=.045)
card("Cloud_R", round_tips(arcs([((1098, 292), (1119, 277), (1152, 274)), ((1152, 274), (1176, 260), (1207, 258)), ((1207, 258), (1266, 228), (1329, 249)),
                      ((1329, 249), (1357, 252), (1378, 265)), ((1378, 265), (1397, 267), (1405, 275)), ((1405, 275), (1370, 292), (1322, 290)),
                      ((1322, 290), (1263, 305), (1201, 300)), ((1201, 300), (1150, 307), (1098, 292))], 26), 4.5), SY - .058, CL, SKY, thick=.045)
_cl = [((1098, 292), (1119, 277), (1152, 274)), ((1152, 274), (1176, 260), (1207, 258)), ((1207, 258), (1266, 228), (1329, 249)), ((1329, 249), (1357, 252), (1378, 265)), ((1378, 265), (1397, 267), (1405, 275)),
       ((1405, 275), (1370, 292), (1322, 290)), ((1322, 290), (1263, 305), (1201, 300)), ((1201, 300), (1150, 307), (1098, 292))]
for n_, dx_, dy_, s_ in (("Cloud_H1", 520, -232, 1.25), ("Cloud_H2", 1500, -318, .95), ("Cloud_H3", -260, -330, .9)):       # high clouds, only seen when the camera tilts up
    card(n_, round_tips(arcs([tuple((dx_ + (x_ - 1250) * s_, dy_ + (y_ - 270) * s_) for x_, y_ in g_) for g_ in _cl], 26), 4.5), SY - .058, CL, SKY, thick=.045)
card("Sun", [(1404 + 52.5 * math.cos(t * math.pi / 120), 149 + 52.5 * math.sin(t * math.pi / 120)) for t in range(240)], SY - .058, "#fedc3e", SKY, thick=.045)


def ridge(name, pts, Y, hexs, bottom=520):
    r = catmull(pts, 24)
    return card(name, r + [(r[-1][0], bottom), (r[0][0], bottom)], Y, hexs, MTN, thick=.10)


ridge("Mountains", [(300, 486), (380, 440), (430, 415), (480, 385), (536, 350), (600, 344), (660, 338), (740, 318), (816, 305), (880, 318), (960, 345),
                    (1040, 374), (1122, 397), (1200, 367), (1292, 342), (1370, 362), (1442, 392), (1520, 416), (1620, 440), (1760, 452)], 20.0, "#59a9ba", 600)


def hill(name, cx, top, hw, base, Y, hexs, bottom=None, thick=None):
    p = dome_pts(cx, top, hw, base)
    if bottom:
        p += [(cx + hw, bottom), (cx - hw, bottom)]
    return card(name, p, Y, hexs, HILL, thick)


G1, G2, G3, G4 = "#a6c850", "#92be40", "#72a848", "#5f9a48"
hill("Hill_farL", -40, 303, 200, 450, 18.8, G1, 640)
hill("Hill_farR", 1690, 340, 170, 480, 18.8, G1, 640)
hill("Hill_farR2", 1660, 392, 150, 520, 17.6, "#82b84a", 640)
hill("Hill_L_green", 310, 344, 270, 600, 18.0, "#a6cd50")
TG = "#668f26"
tree("Tree_A", 91, 174, 420, 45, 17.4, TG, HILL)
tree("Tree_B", 170, 232, 420, 34, 17.1, TG, HILL)
tree("Tree_C", 627, 344, 480, 34, 17.4, TG, HILL)
tree("Tree_D", 683, 310, 480, 36, 17.1, TG, HILL)
tree("Tree_E", 1471, 302, 470, 33, 17.0, TG, HILL)
tree("Tree_F", 1553, 247, 470, 42, 16.7, TG, HILL)
hill("Hill_L_yellow", 80, 360, 205, 560, 16.2, "#fdd028", 640)
hill("Hill_mid_yellow", 662, 442, 200, 575, 15.6, "#fdcf28", 640)
hill("Hill_R1", 1490, 425, 222, 640, 13.75, "#95c642")
hill("Hill_mid_dk", 640, 512, 118, 650, 12.9, "#72ab48", 700)
hill("Hill_mid_dk2", 545, 536, 128, 690, 12.4, "#68a24a", 712)
hill("Hill_mid_front", 842, 492, 205, 704, 10.9, "#80b543")
hill("Hill_L_dome", 160, 506, 105, 690, 12.4, "#70aa4a", 720)
hill("Hill_L_dome2", 120, 615, 92, 716, 10.9, "#64a04a", 735)
hill("Dome_a", 685, 632, 76, 703, 10.75, "#a2c246")
hill("Dome_b", 592, 658, 66, 717, 10.3, "#9cc046")
hill("Hill_Rsmall", 1136, 556, 92, 652, 13.2, "#88bc48", 665)
hill("Hill_farR3", 2060, 352, 250, 560, 18.4, "#9cc850", 640)
hill("Hill_R3", 2090, 452, 215, 660, 13.4, "#86bc4a", 720)
hill("Hill_R4", 1985, 560, 120, 705, 11.2, "#70aa4a", 745)
tree("Tree_G", 1905, 296, 585, 36, 17.6, TG, HILL)
tree("Tree_H", 1975, 258, 585, 42, 17.3, TG, HILL)
hill("Hill_R2", 1655, 487, 329, 711, 10.5, "#7fba56")

# ---------------------------------------------------------------- pedestals
YEL = floor_pt(320, 736)
pedY = brick_box("PedYellow", YEL, 44, .74, .74, .955, (.235, .0955, .0105, .0055), "#f5b61e", "#fdeab4", (.232, .062, .07, .12, "#e1cbb8"), PROP)
pedG = brick_box("PedGreen", floor_pt(1224, 664), 42, .56, .56, 1.02, (.262, .125, .0105, .0055), "#9cc98f", "#eaf3df", (.205, .045, .055, .10, "#e1cbb8"), PROP, inner="#8a7a66")

RED, COR, WHT, YLW = "#f2544a", "#f8936f", "#f7e4d8", "#fdcd18"
YC, WC = "#f3a712", "#fbc21d"
random.seed(22)
GR = ["#85b844", "#98c44c", "#74ab46", "#a6cc54", "#68a248"]
DK = ["#5a9a4c", "#66a24c", "#528f48", "#76a946"]

# ---------------------------------------------------------------- left bed
card("BigLeaf_L", arcs([((-30, 520), (48, 438), (146, 420)), ((146, 420), (140, 478), (100, 520))], 40) + [(100, 600), (-30, 600)], 14.9, "#6d9c4b", FLORA)
leaf((232, 520), (145, 450), 50, 14.6, "#5f9448", FLORA, lean=0, crease=.10)
leaf((360, 508), (455, 458), 52, 14.5, "#6aa05a", FLORA, lean=0, crease=.12)
leaf((330, 520), (530, 520), 96, 13.6, "#62984f", FLORA, lean=0, crease=.08)
leaf((120, 660), (30, 560), 70, 12.0, "#5c9048", FLORA, lean=.05)
leaf((-6, 640), (40, 590), 60, 11.8, "#98c44c", FLORA, lean=.05)
leaf((10, 690), (-10, 575), 66, 11.5, "#74ab46", FLORA, lean=.05)
leaf((86, 668), (128, 560), 46, 11.4, "#94c24c", FLORA, lean=.1)
leaf((212, 640), (198, 520), 58, 11.9, "#a6cc54", FLORA, lean=.05, twist=12)
leaf((248, 640), (205, 560), 60, 11.6, "#76b04e", FLORA, lean=.05)
for bx, by, Y, n, l0, l1 in ((330, 470, 14.3, 5, 34, 60), (270, 500, 14.0, 6, 40, 80), (420, 520, 13.4, 6, 40, 74), (480, 560, 12.9, 7, 40, 80),
                             (40, 620, 12.1, 6, 40, 80), (100, 640, 11.9, 6, 36, 76), (520, 640, 11.9, 7, 40, 80)):
    auto_bush(bx, by, n, l0, l1, Y, FLORA, DK)
flower(316, 382, 33, 17.75, "#ffdc28", "yellow", FLORA, centre=YC, stem_to=at(316, 470, 17.82))
auto_bush(318, 440, 5, 22, 44, 17.7, FLORA, GR)
flower(262, 468, 63, 13.2, RED, "red", FLORA, yaw=4, stem_to=at(262, 600, 13.3))
flower(364, 464, 35, 13.6, "#fff4ea", "white6", FLORA, centre=WC, yaw=-6, stem_to=at(364, 560, 13.7))
P = at(64, 568, 11.6)


def tulip(cx, cy, s, Y, hexs):
    tulip_cup(cx, cy, s, Y, hexs, FLORA, stem_hex="#6f9a3f")


tulip(64, 541, 60, 11.6, "#fdb04a")
flower(110, 581, 30, 11.3, WHT, "white9", FLORA, centre=WC, yaw=6, stem_to=floor_pt(112, 690))
flower(188, 619, 47, 10.6, RED, "red", FLORA, yaw=-4, stem_to=floor_pt(184, 737))
flower(236, 659, 30, 10.15, WHT, "white9", FLORA, centre=WC, stem_to=floor_pt(236, 730))
flower(270, 704, 31, 9.45, YLW, "yellow", FLORA, centre=YC, stem_to=floor_pt(268, 738))
leaf((178, 737), (62, 660), 58, 9.9, "#9ec64e", FLORA, lean=.12, twist=-8)
leaf((186, 738), (150, 640), 40, 9.95, "#68a248", FLORA, lean=.08)
leaf((184, 738), (206, 668), 34, 9.8, "#74ab46", FLORA, lean=.15)
leaf((192, 738), (150, 690), 32, 9.6, "#90bf4a", FLORA, lean=.25)
auto_bush(228, 741, 6, 34, 62, 9.65, FLORA, GR, 55, .28)
auto_bush(60, 745, 7, 50, 100, 10.2, FLORA, DK, 75, .34)
auto_bush(120, 742, 6, 40, 84, 10.0, FLORA, GR, 70, .34)
_before = set(o.name for o in bpy.data.objects)
# fuller beds
for bx, by, Y, n, l0, l1, g_ in ((20, 700, 11.0, 7, 60, 110, DK + GR), (75, 712, 10.8, 7, 50, 100, DK), (150, 700, 10.9, 7, 46, 92, GR), (215, 700, 10.7, 6, 40, 80, DK),
                                 (470, 690, 11.4, 7, 46, 92, DK + GR), (530, 690, 11.5, 7, 40, 84, GR), (590, 690, 11.5, 6, 40, 78, DK), (640, 640, 12.0, 6, 34, 66, DK + GR),
                                 (300, 560, 13.1, 7, 44, 88, DK), (390, 560, 13.0, 7, 44, 88, DK + GR), (440, 540, 13.3, 6, 40, 76, GR), (180, 560, 13.0, 7, 44, 84, DK)):
    auto_bush(bx, by, n, l0, l1, Y, FLORA, g_, 72, .33)
FILL = [o.name for o in bpy.data.objects if o.name not in _before]
# right of the yellow pedestal
flower(505, 568, 39, 11.6, "#fff4ea", "white6", FLORA, centre=WC, yaw=-8, stem_to=at(505, 690, 11.7))
flower(547, 641, 32, 10.9, YLW, "yellow", FLORA, centre=YC, stem_to=floor_pt(545, 716))
flower(584, 501, 35, 15.38, "#ffe63c", "yellow", FLORA, centre=YC, stem_to=at(584, 560, 15.45))
tulip(613, 590, 50, 12.0, "#f98f5e")
leaf((440, 702), (507, 597), 74, 10.9, "#94c468", FLORA, lean=.1, crease=.10)
leaf((446, 721), (552, 651), 88, 10.2, "#68a858", FLORA, lean=.1, crease=.10)
leaf((446, 720), (489, 671), 38, 10.0, "#9ec64e", FLORA, lean=.2)
leaf((470, 722), (548, 690), 34, 9.95, "#5a9c52", FLORA, lean=.2)
leaf((596, 700), (576, 612), 36, 11.2, "#74ab46", FLORA, lean=.08)
leaf((640, 660), (655, 590), 36, 11.9, "#85b844", FLORA, lean=.08)
auto_bush(500, 722, 7, 36, 74, 10.4, FLORA, DK, 74, .34)
auto_bush(575, 700, 6, 34, 66, 11.0, FLORA, GR, 70, .34)
for bx, by, Y in ((680, 600, 12.2), (712, 618, 11.9), (690, 630, 11.6), (735, 690, 11.0)):
    auto_bush(bx, by, 8, 36, 72, Y, FLORA, GR + DK, 70, .26)
flower(732, 480, 38, 15.36, "#ff9c7c", "coral", FLORA, centre="#fbb924", stem_to=at(734, 560, 15.42))
flower(815, 456, 27, 15.42, "#ff9c7c", "coral", FLORA, centre="#fbb924", stem_to=at(815, 520, 15.5))
leaf((812, 500), (842, 478), 18, 15.2, "#85b844", FLORA)
leaf((812, 500), (786, 480), 18, 15.2, "#98c44c", FLORA)
leaf((740, 540), (690, 512), 24, 14.9, "#98c44c", FLORA)
# beyond the right edge of the concept frame (seen by the close cameras)
flower(1985, 598, 44, 11.0, RED, "red", FLORA, stem_to=at(1985, 700, 11.1))
flower(2052, 560, 34, 12.9, WHT, "white9", FLORA, centre=WC, stem_to=at(2052, 660, 13.0))
flower(1925, 642, 30, 10.8, YLW, "yellow", FLORA, centre=YC, stem_to=at(1925, 720, 10.9))
flower(2110, 520, 34, 13.0, COR, "coral", FLORA, centre="#fbb924", stem_to=at(2110, 640, 13.1))
for bx, by, Y, n, l0, l1 in ((1940, 706, 10.7, 8, 46, 92), (2030, 690, 11.0, 8, 46, 92), (2090, 650, 12.6, 7, 40, 80)):
    auto_bush(bx, by, n, l0, l1, Y, FLORA, GR + DK, 74, .33)
# right bed
flower(1134, 598, 30, 12.0, COR, "coral", FLORA, centre="#fbb924", stem_to=floor_pt(1134, 668))
for b_, t_, w_, h_ in (((1130, 670), (1098, 612), 34, "#98c44c"), ((1138, 670), (1176, 606), 24, "#85b844"), ((1146, 671), (1202, 662), 36, "#74ab46"),
                       ((1118, 671), (1090, 640), 24, "#68a248"), ((1140, 671), (1160, 640), 20, "#9ec64e")):
    leaf(b_, t_, w_, 11.95, h_, FLORA, lean=.15)
auto_bush(1112, 673, 6, 22, 42, 11.9, FLORA, GR)
auto_bush(1160, 672, 6, 18, 36, 11.85, FLORA, GR)
flower(1311, 545, 28, 13.2, YLW, "yellow", FLORA, centre=YC, stem_to=floor_pt(1310, 630))
flower(1400, 521, 45, 13.3, RED, "red", FLORA, stem_to=floor_pt(1400, 640))
flower(1481, 478, 30, 13.5, WHT, "white9", FLORA, centre=WC, stem_to=at(1481, 560, 13.6))
for b_, t_, w_, h_, Y in (((1308, 632), (1362, 555), 32, "#90bf4a", 13.0), ((1304, 632), (1280, 562), 30, "#85b844", 13.05), ((1312, 633), (1358, 598), 34, "#9ec64e", 12.9),
                          ((1300, 633), (1276, 602), 30, "#74ab46", 12.9), ((1390, 628), (1368, 562), 34, "#98c44c", 13.0), ((1480, 540), (1452, 508), 26, "#98c44c", 13.4),
                          ((1484, 540), (1522, 506), 26, "#85b844", 13.4)):
    leaf(b_, t_, w_, Y, h_, FLORA, lean=.15)
auto_bush(1345, 634, 8, 26, 50, 12.8, FLORA, GR)
auto_bush(1290, 633, 6, 22, 42, 12.8, FLORA, GR)
tulip(1547, 548, 46, 10.2, "#f24a42")
flower(1502, 612, 52, 10.0, RED, "red", FLORA, yaw=3, stem_to=floor_pt(1504, 726))
flower(1596, 636, 38, 9.8, WHT, "white6", FLORA, centre=WC, yaw=-5, stem_to=floor_pt(1596, 728))
flower(1652, 639, 31, 9.85, YLW, "yellow", FLORA, centre=YC, stem_to=floor_pt(1650, 729))
for b_, t_, w_, h_, Y in (((1502, 722), (1404, 641), 64, "#aacb58", 9.75), ((1508, 724), (1532, 640), 36, "#74ab46", 9.85), ((1514, 725), (1568, 678), 44, "#85b844", 9.7),
                          ((1592, 727), (1564, 678), 40, "#90bf4a", 9.65), ((1602, 727), (1634, 660), 38, "#68a248", 9.7), ((1580, 726), (1542, 702), 30, "#85b844", 9.55),
                          ((1560, 640), (1592, 575), 34, "#98c44c", 10.1), ((1535, 640), (1500, 570), 30, "#74ab46", 10.15)):
    leaf(b_, t_, w_, Y, h_, FLORA, lean=.2)
auto_bush(1545, 729, 6, 26, 50, 9.5, FLORA, GR)
auto_bush(1640, 730, 7, 34, 66, 9.55, FLORA, GR)
butterfly(449, 305, 60, SY - .045, "#fbb26a", "#fbeedd", FLORA, roll=39, yaw=0, pitch=-3, di=9)
butterfly(1328, 421, 56, 19.94, "#aed3f2", "#c0dff6", FLORA, roll=-32, yaw=0, pitch=-3, di=20)
# denser leaf bed under the hero flowers
for bx, by, Y, n, l0, l1, g_ in ((705, 858, 7.06, 7, 46, 84, DK + GR), (760, 852, 7.2, 8, 50, 96, DK), (850, 850, 7.22, 8, 46, 92, DK), (905, 856, 7.16, 8, 44, 90, DK + GR),
                                 (975, 862, 7.04, 7, 42, 78, GR)):
    auto_bush(bx, by, n, l0, l1, Y, HERO, g_, 76, .33)

for bx, by, Y, n, l0, l1 in ((1400, 634, 12.75, 7, 26, 54), (1440, 600, 13.1, 6, 26, 50), (1480, 728, 9.7, 7, 34, 66), (1600, 700, 10.05, 7, 40, 80), (1660, 690, 10.05, 6, 40, 80)):
    auto_bush(bx, by, n, l0, l1, Y, FLORA, GR + DK, 70, .32)

# ---------------------------------------------------------------- hero cluster
hb = floor_pt(945, 871)
flower(966, 633, 107, 6.95, RED, "red", HERO, centre="#fdca1f", yaw=3, pitch=-4, stem_to=hb, cup=7)
flower(788, 620, 63, 7.1, "#f8e8dc", "heroW", HERO, centre="#f9bd1c", yaw=-5, pitch=-7, stem_to=floor_pt(797, 862))
flower(813, 756, 35, 6.95, YLW, "yellow", HERO, centre=YC, pitch=-10, stem_to=floor_pt(815, 866))
piv = flower(688, 738, 62, 7.02, "#f69574", "back", HERO, yaw=-22, pitch=12, roll=-8, cup=-16)
bpy.context.view_layer.update()
_rb = 62 * mpp(7.02)
_bc = piv.matrix_world @ Vector((0, -.10 * _rb, 0))            # the stem grows out of the calyx, bends over the petals and goes down
_cu = bpy.data.curves.new("Coral_stem", 'CURVE')
_cu.dimensions, _cu.bevel_depth, _cu.bevel_resolution, _cu.use_fill_caps, _cu.resolution_u = '3D', .0115, 6, True, 32
_sp = _cu.splines.new('BEZIER')
_sp.bezier_points.add(2)
_fl = floor_pt(752, 862) + Vector((0, .03, -.02))
for _p, _c, _hl_, _hr in zip(_sp.bezier_points, (_bc, at(706, 762, 6.925), _fl), (_bc, at(698, 748, 6.915), _fl + Vector((-.02, 0, .12))), (_bc + Vector((.012, -.075, -.004)), at(722, 795, 6.945), _fl)):
    _p.co, _p.handle_left, _p.handle_right = _c, _hl_, _hr
_co = bpy.data.objects.new("Coral_stem", _cu)
_cu.materials.append(paper("#6f9a3f"))
HERO.objects.link(_co)
card("Dome_hero", dome_pts(814, 812, 76, 876), depth_of(876), "#b0c83c", HERO, thick=.045)
butterfly(815, 573, 63, 6.83, "#d3abf6", "#cfa4f5", HERO, roll=40, yaw=6, pitch=-12, di=14)
for b_, t_, w_, h_, Y in (((946, 806), (850, 715), 66, "#8fbd47", 6.93), ((950, 796), (1056, 740), 62, "#98c44c", 6.93),
                          ((790, 762), (730, 711), 50, "#68a248", 7.12), ((800, 772), (836, 682), 44, "#90bf4a", 7.14), ((905, 780), (920, 716), 30, "#5f9a5a", 7.25)):
    leaf(b_, t_, w_, Y, h_, HERO, lean=.08, crease=.16)
for b_, t_, w_, h_, Y in (((742, 852), (668, 788), 46, "#85b844", 6.98), ((738, 860), (650, 812), 34, "#98c44c", 6.9), ((744, 866), (648, 854), 36, "#68a248", 6.82),
                          ((756, 868), (692, 862), 36, "#5a9548", 6.8), ((766, 850), (712, 790), 40, "#74ab46", 7.14), ((800, 830), (752, 766), 34, "#90bf4a", 7.1),
                          ((860, 850), (850, 770), 40, "#68a248", 7.05), ((880, 862), (868, 786), 32, "#9ec64e", 6.95), ((900, 865), (884, 778), 34, "#90bf4a", 6.9),
                          ((905, 866), (940, 790), 38, "#74ab46", 7.2), ((925, 866), (900, 806), 26, "#85b844", 6.85), ((960, 866), (1018, 806), 36, "#9ec64e", 6.9),
                          ((965, 868), (1024, 852), 34, "#85b844", 6.82), ((955, 862), (985, 800), 30, "#68a248", 7.0), ((970, 869), (1008, 832), 28, "#90bf4a", 6.8),
                          ((905, 868), (896, 832), 24, "#68a248", 6.95), ((722, 862), (690, 826), 28, "#85b844", 6.9), ((840, 846), (868, 800), 26, "#5f9c4c", 7.06)):
    leaf(b_, t_, w_, Y, h_, HERO, lean=.16)
Yd = depth_of(876) - .004
lr = 10.5 * mpp(Yd)
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=lr)
lb = obj("Ladybug", bm, HERO, [paper("#d12318", bump=.4, rough=.6)], loc=Vector((0, 0, 0)), smooth=True)
lb.matrix_world = Matrix.Translation(at(841, 841, Yd)) @ Matrix.Rotation(math.radians(38), 4, 'Y') @ Matrix.Diagonal((1.05, .5, .85, 1))
for dx, dz, rr in ((-.35, .45, .2), (.35, .4, .2), (.05, -.05, .18), (-.4, -.35, .18), (.45, -.3, .18)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=lr * rr)
    o = obj("dot", bm, HERO, [paper("#241512", bump=.2)], loc=Vector((0, 0, 0)), smooth=True)
    o.matrix_world = lb.matrix_world @ Matrix.Translation((dx * lr, -math.sqrt(max(0, 1 - dx * dx - dz * dz)) * lr, dz * lr)) @ Matrix.Diagonal((1, .35, 1, 1))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=lr * .42)
o = obj("head", bm, HERO, [paper("#241512", bump=.2)], loc=Vector((0, 0, 0)), smooth=True)
o.matrix_world = lb.matrix_world @ Matrix.Translation((-.95 * lr, -.1 * lr, .15 * lr))

# ---------------------------------------------------------------- foreground framing (real pieces, out of focus through the lens)
F1 = 0.95
flower(62, 912, 232, F1, "#f2503f", "red", FG, centre="#fdc41c", yaw=10, pitch=-6, cup=6)
flower(325, 858, 80, F1 + .22, WHT, "white9", FG, centre="#fbc21d", pitch=-8)
flower(1664, 480, 120, F1, "#f2503f", "white6", FG, centre="#fdc41c", yaw=-6, pitch=-4)
flower(1642, 893, 160, F1 - .1, "#f6e0d2", "white6", FG, centre="#fdc41c", yaw=-4, pitch=-6)
for b_, t_, w_, h_, dY in (((258, 860), (192, 735), 96, "#6c9a44", .2), ((470, 1010), (470, 905), 260, "#5f8f48", .1), ((1560, 800), (1292, 786), 96, "#98c44c", .16),
                           ((1330, 1010), (1262, 838), 200, "#5f8f48", .1), ((1420, 1000), (1450, 806), 190, "#547f46", .15), ((1190, 1010), (1190, 896), 190, "#a6cc54", 0),
                           ((1700, 900), (1620, 650), 210, "#7fae48", .25), ((1520, 1010), (1410, 830), 150, "#98c44c", .0), ((300, 960), (282, 890), 60, "#5a9548", .18),
                           ((-10, 760), (14, 690), 50, "#5a9548", .14)):
    leaf(b_, t_, w_, F1 + dY, h_, FG, lean=0, crease=.12, curl=0)

# ---------------------------------------------------------------- ground: soil, small grass, crumbs, fallen petals
PC_ = ("#f2544a", "#f8936f", "#f7e4d8", "#fdcd18")
for i_, (bx, by, rpx, ry, h_, gr, cr, pt, co_) in enumerate(((838, 868, 200, .25, .030, 30, 150, 7, HERO), (196, 741, 134, .27, .034, 26, 150, 4, FLORA), (40, 748, 110, .24, .034, 14, 90, 0, FLORA),
                                                              (505, 722, 78, .15, .026, 14, 90, 2, FLORA), (640, 713, 105, .07, .016, 14, 60, 0, FLORA), (742, 704, 86, .10, .018, 12, 60, 0, FLORA),
                                                              (1575, 729, 120, .19, .030, 18, 110, 4, FLORA), (1586, 742, 150, .24, .032, 28, 150, 5, FLORA), (1470, 736, 70, .15, .026, 12, 70, 1, FLORA), (1395, 713, 70, .06, .014, 10, 46, 0, FLORA), (1138, 671, 72, .15, .024, 14, 80, 2, FLORA),
                                                              (1318, 634, 66, .15, .022, 13, 70, 0, FLORA), (1430, 636, 60, .14, .022, 10, 60, 0, FLORA))):
    p_ = floor_pt(bx, by)
    bed("Bed_%02d" % i_, p_.x, p_.y, rpx * mpp(p_.y), ry, co_, 400 + i_, h=h_, grass=gr, crumb=cr, petal=pt, petal_cols=PC_, second=ry > .12,
        gh=(.032, .075) if by > 800 else (.045, .115), size=(.004, .012) if by > 800 else (.006, .017))
# small growth along the foot of the pedestals
_r = random.Random(77)
for K_, ang_, sx_ in ((YEL, 44, .74), (floor_pt(1224, 664), 42, .56)):
    u_ = Vector((math.cos(math.radians(ang_)), math.sin(math.radians(ang_)), 0))
    v_ = Vector((-u_.y, u_.x, 0))
    for d_, n_ in ((u_, -v_), (v_, -u_)):
        for t_ in (.04, .16, .5, .78, .97):
            q_ = K_ + d_ * sx_ * (t_ + _r.uniform(-.04, .04)) + n_ * _r.uniform(.03, .07)
            tuft(q_, _r.randint(3, 5), .035, .085, PROP, _r)
            crumbs("PedFoot", q_.x, q_.y, .09, .05, 9, PROP, _r, r0=.0, h=.004, size=(.004, .010))
for i_, (cx, hw, base, Y, kw) in enumerate(((842, 205, 704, 10.9, {}), (685, 76, 703, 10.75, {}), (592, 66, 717, 10.3, {}), (1136, 92, 665, 13.2, dict(gh=(.05, .13))), (1655, 329, 711, 10.5, dict(fill=.7)),
                                             (2090, 215, 720, 13.4, dict(gh=(.05, .13))), (1985, 120, 745, 11.2, {}), (120, 92, 735, 10.9, {}), (160, 106, 720, 12.4, dict(gh=(.05, .12))),
                                             (640, 118, 700, 12.9, dict(gh=(.05, .13))), (545, 128, 712, 12.4, dict(gh=(.05, .13))), (662, 200, 575, 15.6, dict(gh=(.07, .17), depth=.16, h=.03)),
                                             (310, 270, 600, 18.0, dict(gh=(.08, .20), depth=.18, h=.034, gap=.4)), (80, 205, 640, 16.2, dict(gh=(.07, .18), depth=.16, h=.03)), (1490, 222, 640, 13.75, dict(gh=(.05, .13))))):
    a_, b_ = at(cx - hw + 3, base, Y), at(cx + hw - 3, base, Y)
    row("Row_%02d" % i_, Vector((a_.x, Y - .015, 0)), Vector((b_.x, Y - .015, 0)), Vector((0, -1, 0)), PROP, 700 + i_, **kw)
for i_, (bx, by, rx_, g_) in enumerate(((1010, 752, .14, 5), (1290, 742, .12, 4), (640, 762, .12, 4), (380, 762, .15, 6), (1090, 700, .16, 5))):      # a little growth that has spread onto the path
    p_ = floor_pt(bx, by)
    bed("Loose_%d" % i_, p_.x, p_.y, rx_, rx_ * .55, PROP, 760 + i_, h=.010, grass=g_, crumb=26, gh=(.03, .075), second=False)
# ---------------------------------------------------------------- light
KEY = sun("KEY", (0.84, -0.40, 0.50), 1.92, 4, (1.0, 0.95, 0.89))
sun("FRONT_soft", (0.10, -0.92, 0.38), 1.02, 60, (1.0, 0.99, 0.975))
KB = bpy.data.collections.new("LL_key_blockers")         # the big cards do not throw the key shadow over the flowers behind them
KB2 = bpy.data.collections.new("LL_floor_blockers")
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE") and not o.name.startswith(("Hill_", "Tree_", "Sky", "Floor", "Mount")):
        KB.objects.link(o)
        if o.name not in FG.objects:
            KB2.objects.link(o)
KEY.light_linking.blocker_collection = KB
KF = sun("KEY_floor", (0.84, -0.40, 0.50), 2.75, 1.1, (1.0, 0.95, 0.89))      # the stage floor: crisp, deeper shadows like in the concept
FC, NF = bpy.data.collections.new("LL_floor"), bpy.data.collections.new("LL_not_floor")
for c_ in (FC, NF):
    c_.objects.link(bpy.data.objects["Floor"])
for e_ in NF.collection_objects:
    e_.light_linking.link_state = "EXCLUDE"
KF.light_linking.receiver_collection, KF.light_linking.blocker_collection = FC, KB2
KEY.light_linking.receiver_collection = NF
world((.94, .97, 1.0), .66)
FW = 2923.0
SOL = json.load(open(os.path.join(ROOT, "out", "block_solve.json")))
VW = SOL["views"]
PHI = 26.2
F0 = floor_pt(945, 871)


def solved(name, v, focus, N):
    ph = math.radians(PHI)
    c, s_ = math.cos(ph), math.sin(ph)
    x, y, z = v["pos"]
    return camera(name, Vector((YEL.x + c * x - s_ * y, YEL.y + s_ * x + c * y, z)), PHI + math.degrees(v["yaw"]), math.degrees(v["pitch"]), v["f_px"], focus, N)


d2 = math.radians(90 + 13.65)
c2 = Vector((F0.x - 4.2 * math.cos(d2), F0.y - 4.2 * math.sin(d2), 1.30))
c10 = Vector((F0.x + 1.05, F0.y - 1.5, 1.62))
cams = dict(E04=camera("CAM_E04", C.POS, 90, -2.45, 1857.8 * 3840 / 1672, 7.4, .62),
            E01=solved("CAM_E01_E03", VW["E01"], 6.7, 1.5), E02=solved("CAM_E02", VW["E02"], 3.4, 2.2),
            E09=camera("CAM_E09_E12", c2, 90, 10.4, FW, 4.2, .58), E05=camera("CAM_E05", c2, 84, 10.4, FW, 4.0, .58),
            E11=camera("CAM_E11", c2, 87, 3.0, 7200, 2.3, 2.67), E10=camera("CAM_E10", c10, 106, -37.0, 7200, .85, 2.8))
if CAMN in ("E01", "E02"):
    bpy.context.view_layer.update()
    for nme in FILL:
        if bpy.data.objects[nme].matrix_world.translation.x > -2.6:
            bpy.data.objects[nme].hide_render = True
if CAMN in ("E01", "E02"):      # pipe set-ups: the pedestal at the measured size of the stage block
    for o in [o for o in bpy.data.objects if o.name.startswith("PedYellow")]:
        bpy.data.objects.remove(o)
    ph = math.radians(PHI)
    u, v = Vector((math.cos(ph), math.sin(ph), 0)), Vector((-math.sin(ph), math.cos(ph), 0))
    bpy.context.view_layer.update()
    camp = cams[CAMN].location
    gone = 0
    for o in list(bpy.data.objects):
        if o.type not in ("MESH", "CURVE") or o.name.startswith(("Floor", "Sky", "Hill", "Dome", "Mount", "Cloud", "Sun", "Tree")):
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        cen = sum(bb, Vector()) / 8
        near = min(bb, key=lambda p: ((p - YEL) - u * .56 - v * .56).to_2d().length)
        hit = False
        for p in bb + [cen, near]:
            q = p - YEL
            if -.14 < q.dot(u) < SOL["a"] + .14 and -.14 < q.dot(v) < SOL["b"] + .14:
                hit = True
        q = cen - YEL                         # nothing may stand between the camera and the block faces
        if -1.6 < q.dot(u) < SOL["a"] + .1 and -2.2 < q.dot(v) < SOL["b"] * .75 and (q.dot(u) < 0.05 or q.dot(v) < 0.05) and abs((cen - camp).to_2d().normalized().dot((YEL - camp).to_2d().normalized())) > .985:
            hit = True
        if hit:
            top = o
            while top.parent:
                top = top.parent
            for ch in [x for x in bpy.data.objects if x == top or x.parent == top]:
                ch.hide_render = True
            gone += 1
    print("cleared", gone)
    brick_box("PipeYellow", YEL, PHI, SOL["a"], SOL["b"], SOL["body_h"], (.262, .1, .010, .007), "#f5b61e", "#fdeab4", (SOL["cap_t"], SOL["overhang"], .15, .6, "#e1cbb8"), PROP)
    for p0_, d_, n_, s_ in ((YEL, u, -v, SOL["a"]), (YEL, v, -u, SOL["b"])):
        row("PipeRow", p0_, p0_ + d_ * s_, n_, PROP, 740 + int(s_ * 100), depth=.085, h=.020, gap=.20, gh=(.035, .085), fill=.9, crumb=50)
    G = [(-.62, 1.10, 8, .20, .40), (-.55, 1.42, 7, .24, .44), (-.78, .80, 6, .14, .28)]
    for qx, qy, n, l0, l1 in G:
        p = YEL + u * qx + v * qy
        for i in range(n):
            ang = math.radians((i + .5) / n * 150 - 75 + random.uniform(-6, 6))
            Lm = random.uniform(l0, l1) * (1 - .18 * abs(ang))
            t_ = Vector((math.cos(math.radians(75 - 90)), math.sin(math.radians(75 - 90)), 0))
            right = Vector((math.cos(math.radians(75 - 90)), math.sin(math.radians(75 - 90)), 0))
            fwd = (camp - p)
            fwd.z = 0
            fwd.normalize()
            right = Vector((-fwd.y, fwd.x, 0)) * -1
            yv = (right * math.sin(ang) + UPZ * math.cos(ang) + fwd * random.uniform(.05, .3)).normalized()
            zv = (fwd + UPZ * .25)
            zv = (zv - yv * yv.dot(zv)).normalized()
            xv = yv.cross(zv)
            bm = bmesh.new()
            blade_mesh(bm, Matrix.Rotation(-ang * .25, 4, 'Y'), Lm, Lm * .33, leaf_prof, rows=40, cols=4, crease=.22, curl=.06)
            hx = random.choice(GR + DK)
            o = obj("PipeLeaf", bm, FLORA, [paper(hx, thin=.22), paper(mixhex(hx, "#f4ffd0", .3))], loc=Vector((0, 0, 0)))
            o.matrix_world = Matrix.Translation(p + fwd * (.10 - .2 * i / n) + right * .03 * (i - n / 2)) @ Matrix((xv, yv, zv)).transposed().to_4x4()
            solid(o, .0035)
VAR = a[5] if len(a) > 5 else ""
if CAMN in ("E01", "E02"):        # what was built after the lights also throws shadows
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVE") and o.name.startswith(("Pipe", "Grass", "PipeRow")):
            for K_ in (KB, KB2):
                if o.name not in K_.objects:
                    K_.objects.link(o)
if CAMN == "E10":                 # looking down: more growth on the floor next to the cluster
    for i_, (dx_, dy_, rx_, ry_, g_) in enumerate(((.62, .02, .20, .15, 16), (.98, .42, .26, .17, 18), (.35, -.42, .17, .12, 12))):
        bed("BedE10_%d" % i_, F0.x + dx_, F0.y + dy_, rx_, ry_, HERO, 520 + i_, h=.013, grass=g_, crumb=60, petal=5, petal_cols=PC_, gh=(.035, .10), second=False)
floor_dust(bpy.data.objects["Floor"])
bpy.context.view_layer.update()
_ped = [o for o in bpy.data.objects if o.name.startswith(("PedYellow", "PedGreen", "PipeYellow")) and o.type == 'MESH']
_lf = [o for o in FLORA.objects if o.type == 'MESH' and o.name.startswith(("Leaf_", "PipeLeaf"))]
_heads = [o for c_ in (FLORA, HERO) for o in c_.objects if o.type == 'MESH' and o.name.startswith("Flower_") and o.name.endswith(("_p0", "_p1", "_c"))] + [o for o in FLORA.objects if o.name.startswith("Tulip_card")]
_hl = [o for o in HERO.objects if o.type == 'MESH' and o.name.startswith("Leaf_")]
resolve(_lf, _ped, steps=())                               # through a pedestal: out
resolve(_lf, list(HILL.objects))                           # through a hill card: forward along its own view ray, else out
resolve(_hl, [o for o in HERO.objects if o.name.startswith("Dome_hero")])
_st = (.994, 1.006, .988, 1.012, .982, 1.018, .976, 1.024, .97, .96, .95)
resolve(_lf, _heads + list(HILL.objects) + _ped, _st)
resolve(_hl, _heads, _st)
resolve_leaves(_lf)
resolve_leaves(_hl)
resolve(_lf, _heads + list(HILL.objects), _st)
if CAMN in ("E05", "E09", "E11"):
    _st0 = [Vector((o.data.splines[0].bezier_points[0].co.x, o.data.splines[0].bezier_points[0].co.y)) for o in FLORA.objects if o.type == 'CURVE' and o.name.startswith(("Flower_", "Tulip_stem"))]
    for o in list(FLORA.objects):
        if o.type == 'MESH' and o.name.startswith("Leaf_") and not o.hide_render:
            b_ = o.matrix_world.translation
            if b_.z > .17 and not any((Vector((b_.x, b_.y)) - s_).length < .09 for s_ in _st0):
                o.matrix_world = Matrix.Translation((0, 0, .002 - b_.z)) @ o.matrix_world
    for o in bpy.data.objects:
        if o.name.startswith("Hill_bush"):
            o.hide_render = True
    bpy.context.view_layer.update()
    resolve(_lf, _heads + list(HILL.objects) + _ped, _st)
from bpy_extras.object_utils import world_to_camera_view as _wcv
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 3840, 2160
bpy.context.view_layer.update()
for o in _lf:                                               # seen from the concept camera no bed leaf crosses a pedestal face
    if o.hide_render or not o.name.startswith("Leaf_"):
        continue
    uv = [_wcv(bpy.context.scene, cams["E04"], o.matrix_world @ v_.co) for v_ in o.data.vertices]
    if any((1158 < u_.x * 1672 < 1279 and 520 < (1 - u_.y) * 941 < 664 and u_.z < 12.75) or (296 < u_.x * 1672 < 440 and 560 < (1 - u_.y) * 941 < 733 and u_.z < 9.9) for u_ in uv):
        o.hide_render = o.hide_viewport = True
        print("LEAF OFF", o.name)
if CAMN in ("E01", "E02"):      # nothing may hang in the air or poke through a hill card when the angle changes
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.name.startswith("Hill_bush"):
            o.hide_render = True
        if o.name.startswith("Leaf_"):
            zs = [(o.matrix_world @ Vector(c)).z for c in o.bound_box]
            if min(zs) > .10:
                o.hide_render = True
    for n_ in ("Leaf_0220", "Leaf_0221", "Leaf_0075", "Leaf_0087", "Leaf_0086"):
        if CAMN == "E01":
            bpy.data.objects[n_].hide_render = True
if CAMN in ("E01", "E02", "E05", "E09", "E10", "E11"):
    FG.hide_render = True
    bpy.context.view_layer.update()
    cp_ = cams[CAMN].location
    for o in _lf:
        if o.hide_render or not o.name.startswith("Leaf_"):
            continue
        b0 = o.matrix_world.translation.copy()
        fw = b0 - cp_
        fw.z = 0
        fw.normalize()
        rt = Vector((fw.y, -fw.x, 0))
        for k_ in range(9):
            vs = [o.matrix_world @ v_.co for v_ in o.data.vertices]
            low = -min(v_.z for v_ in vs)
            if low < .022:
                break
            tipv = max(vs, key=lambda q: (q - b0).length) - b0
            s_ = 1 if tipv.dot(rt) < 0 else -1
            o.matrix_world = Matrix.Translation(b0) @ Matrix.Rotation(math.radians(5 * s_), 4, fw) @ Matrix.Translation(-b0) @ o.matrix_world
        if k_:
            print("TURNED", o.name, k_ * 5, round(low, 2))
# --- review round 9: cluster leaves never run through the soil or the floor (turned up round their root), fallen petals never through a leaf
bpy.context.view_layer.update()
_cam9 = cams["E04"].location
for o in _hl:
    if o.hide_render:
        continue
    b0 = o.matrix_world.translation.copy()
    if b0.z > .12:
        continue
    fw = b0 - _cam9
    fw.z = 0
    fw.normalize()
    rt = Vector((fw.y, -fw.x, 0))
    Lm_ = max((o.matrix_world @ v_.co - b0).length for v_ in o.data.vertices)
    for k_ in range(13):
        vs = [o.matrix_world @ v_.co for v_ in o.data.vertices]
        low = min(v_.z for v_ in vs if (v_ - b0).length > .30 * Lm_)
        if low > .042:
            break
        tipv = max(vs, key=lambda q: (q - b0).length) - b0
        s_ = 1 if tipv.dot(rt) < 0 else -1
        o.matrix_world = Matrix.Translation(b0) @ Matrix.Rotation(math.radians(4 * s_), 4, fw) @ Matrix.Translation(-b0) @ o.matrix_world
        bpy.context.view_layer.update()
    if k_:
        print("TURNED hero", o.name, k_ * 4, round(low, 3))
bpy.context.view_layer.update()
resolve_leaves(_hl)
bpy.context.view_layer.update()
from mathutils.bvhtree import BVHTree as _BT9
def _bv9(o):
    return _BT9.FromPolygons([o.matrix_world @ x.co for x in o.data.vertices], [tuple(x.vertices) for x in o.data.polygons])
# cluster: what still crosses (leaf / stem / head), away from the common root
_dg9 = bpy.context.evaluated_depsgraph_get()
def _ev9(o):
    e = o.evaluated_get(_dg9)
    me = e.to_mesh()
    t = _BT9.FromPolygons([o.matrix_world @ x.co for x in me.vertices], [tuple(x.vertices) for x in me.polygons])
    pv = [o.matrix_world @ p.center for p in me.polygons]
    e.to_mesh_clear()
    return t, pv
_h9 = [(o, _ev9(o)) for o in HERO.objects if o.type in ('MESH', 'CURVE') and not o.hide_render and (o.name.startswith(("Leaf_", "Coral_stem", "Dome_hero")) or (o.name.startswith("Flower_") and o.name.endswith(("_stem", "_p0", "_p1", "_c"))))]
for i_, (o, (t_, pv_)) in enumerate(_h9):
    for q, (u_, pw_) in _h9[i_ + 1:]:
        if o.name[:10] == q.name[:10] and o.name.startswith("Flower_"):
            continue
        hit_ = [pv_[a_] for a_, b_ in t_.overlap(u_) if pv_[a_].z > .10]
        if hit_:
            print("TOUCH9", o.name, q.name, len(hit_), [round(v_, 3) for v_ in hit_[0]])
_lt9 = [_bv9(o) for c_ in (FLORA, HERO) for o in c_.objects if o.type == 'MESH' and o.name.startswith(("Leaf_", "PipeLeaf", "Dome_hero")) and not o.hide_render]
for o in bpy.data.objects:
    if o.name.startswith("FallenPetal") and not o.hide_render:
        t_ = _bv9(o)
        if any(t_.overlap(q_) for q_ in _lt9):
            o.hide_render = True
bpy.context.view_layer.update()
_stems = [Vector((o.data.splines[0].bezier_points[0].co.x, o.data.splines[0].bezier_points[0].co.y)) for c_ in (FLORA, HERO) for o in c_.objects if o.type == 'CURVE' and o.name.startswith(("Flower_", "Tulip_stem"))]
for c_ in (FLORA, HERO):                                    # every leaf stands on a stalk that reaches the ground
    for o in list(c_.objects):
        if o.type == 'MESH' and o.name.startswith("Leaf_") and not o.hide_render:
            b_ = o.matrix_world.translation
            if b_.z > .17 and not any((Vector((b_.x, b_.y)) - s_).length < .09 for s_ in _stems):
                yv_ = (o.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
                w_ = max(abs(v_.co.x) for v_ in o.data.vertices) * 2
                stem("Stalk_" + o.name[5:], Vector((b_.x, b_.y + .012, -.02)), b_ + yv_ * .05, min(.008, max(.003, .05 * w_)), "#6f9a3f", c_)
if CAMN == "E10":     # review 12-04: from 2 m above, the red flower's big lower leaf (Leaf_0399) read as a flat blob with a cut-looking edge,
    bpy.context.view_layer.update()      # its stem running through it. Turned versions still read as a blob at this distance, so it is left out
    bpy.data.objects["Leaf_0399"].hide_render = True         # of this camera; the floor leaf that ran into the same stem is turned 15 deg
    for n_, yaw_ in (("Leaf_0357", -15),):                    # round its root (searched with BVH: it crosses nothing then)
        o = bpy.data.objects[n_]
        b0 = o.matrix_world.translation.copy()
        o.matrix_world = Matrix.Translation(b0) @ Matrix.Rotation(math.radians(yaw_), 4, 'Z') @ Matrix.Translation(-b0) @ o.matrix_world
        print("E10 LEAF", n_, yaw_)
# --- review 12-04 evening (user's E01 still): "the sun too low", "one more cloud", then "with this (E01) as the reference: the sun a bit higher,
# over the top edge of the frame, and every cloud where it can plausibly be". So ONE sky for every camera, no per-camera cheat: the sun and the
# third cloud are placed on the backdrop where E01 sees them, and all the other cameras see that same backdrop (E04-E08 then also get the sun
# over the top edge and the third cloud; E02/E11 lose the sun above the frame, as a closer camera would).
SKY_E01 = {"Sun": (3456, 80), "Cloud_N": (1900, 480)}     # centre in E01, 4K pixels from the top left (sun was at row 510 on the backdrop)


def _ray_pt(cam, px, py, yw):
    """world point on the plane y = yw that the camera sees at 4K pixel (px, py) from the top left"""
    tr, br, bl, tl = [cam.matrix_world @ v_ for v_ in cam.data.view_frame(scene=bpy.context.scene)]
    p = tl + (tr - tl) * (px / 3840) + (bl - tl) * (py / 2160)
    o_ = cam.matrix_world.translation
    return o_ + (p - o_) * ((yw - o_.y) / (p - o_).y)


def _move_to(o, cam, px, py):
    bpy.context.view_layer.update()
    cen = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
    t = _ray_pt(cam, px, py, cen.y)
    o.matrix_world = Matrix.Translation((t.x - cen.x, 0, t.z - cen.z)) @ o.matrix_world


bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 3840, 2160
bpy.context.view_layer.update()
_move_to(bpy.data.objects["Sun"], cams["E01"], *SKY_E01["Sun"])
cn_ = card("Cloud_N", round_tips(arcs([tuple((2500 - x_, y_) for x_, y_ in g_) for g_ in _cl], 26), 4.5), SY - .058, CL, SKY, thick=.045)   # Cloud_R mirrored
bpy.context.view_layer.update()
cen_ = sum((cn_.matrix_world @ Vector(c) for c in cn_.bound_box), Vector()) / 8
cn_.matrix_world = Matrix.Translation(cen_) @ Matrix.Diagonal((.80, 1, .80, 1)) @ Matrix.Translation(-cen_) @ cn_.matrix_world
_move_to(cn_, cams["E01"], *SKY_E01["Cloud_N"])
for K_ in (KB, KB2):
    K_.objects.link(cn_)
print("SKY sun and third cloud on the backdrop where E01 sees", SKY_E01)
# user, same evening: "the moon does not have to be in every cut - in the close cuts only the clouds and the moon where they really are".
# The sun stays in the wide cuts that see it over the top edge (E01/E03 and the concept camera E04-E08). The close cuts keep the very same
# clouds; E02 would only show a sliver in the corner and E05/E09/E12 (wide lens tilted up, camera not solved but set by hand) the whole disc
# in mid sky, which read as an extra sun in every cut - there it is taken out of the set (only hiding it from the camera left its shadow on
# the backdrop right behind it: a black disc).
SUN_CAMS = ("E01", "E04")
if CAMN not in SUN_CAMS:
    bpy.data.objects["Sun"].hide_render = True
    print("SKY no sun in", CAMN)
if os.environ.get("FLU_SKY_DUMP"):     # dry run: where the sun and the clouds land in every camera (pixel boxes at 4K), no render
    from bpy_extras.object_utils import world_to_camera_view as _wcv4
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 3840, 2160
    bpy.context.view_layer.update()
    _sd = {}
    for k_, c_ in cams.items():
        _sd[k_] = {}
        for o in SKY.objects:
            if not o.name.startswith(("Sun", "Cloud")) or o.hide_render:
                continue
            q_ = [_wcv4(bpy.context.scene, c_, o.matrix_world @ Vector(b_)) for b_ in o.bound_box]
            xs_, ys_ = [v_.x * 3840 for v_ in q_], [(1 - v_.y) * 2160 for v_ in q_]
            _sd[k_][o.name] = [round(min(xs_)), round(min(ys_)), round(max(xs_)), round(max(ys_))]
    if os.environ.get("FLU_SKY_PLAN"):          # where a sun that E01 sees at (x, y) would be in the other cameras, for a few depths
        px_, py_ = (float(v_) for v_ in os.environ["FLU_SKY_PLAN"].split(","))
        so_ = bpy.data.objects["Sun"]
        bb_ = [so_.matrix_world @ Vector(b_) for b_ in so_.bound_box]
        cen_ = sum(bb_, Vector()) / 8
        r0_ = (max(v_.x for v_ in bb_) - min(v_.x for v_ in bb_)) / 2
        e1_ = cams["E01"].matrix_world.translation
        for d_ in (cen_.y, 18.0, 15.0, 12.0, 10.0, 8.0):
            P_ = _ray_pt(cams["E01"], px_, py_, d_)
            r_ = r0_ * (d_ - e1_.y) / (cen_.y - e1_.y)
            row_ = []
            for k_, c_ in cams.items():
                a_ = _wcv4(bpy.context.scene, c_, P_)
                b_ = _wcv4(bpy.context.scene, c_, P_ + Vector((r_, 0, 0)))
                row_.append("%s (%d,%d) r%d" % (k_, a_.x * 3840, (1 - a_.y) * 2160, abs(b_.x - a_.x) * 3840))
            print("PLAN y=%.1f" % d_, " | ".join(row_))
    json.dump(_sd, open(os.environ["FLU_SKY_DUMP"], "w"), indent=0)
    print("SKY DUMPED")
    sys.exit(0)
# report: anything that still touches what it should not
bpy.context.view_layer.update()
from mathutils.bvhtree import BVHTree as _BT
def _bv(o):
    v_, q_ = [o.matrix_world @ x.co for x in o.data.vertices], [tuple(x.vertices) for x in o.data.polygons]
    return _BT.FromPolygons(v_, q_)
_hb = [(o.name, _bv(o)) for o in _heads if not o.hide_render]
_sb = [(o.name, _bv(o)) for o in list(HILL.objects) + _ped if o.type == 'MESH' and not o.hide_render]
for n_, t_ in _hb:
    for m_, u_ in _sb:
        if t_.overlap(u_):
            print("TOUCH", n_, m_)
for i_, (n_, t_) in enumerate(_hb):
    for m_, u_ in _hb[i_ + 1:]:
        if n_[:10] != m_[:10] and t_.overlap(u_):
            print("TOUCH", n_, m_)
if VAR in ("bg", "bg8"):         # back plate: the cluster and the framing pieces have their own layers, their shadows stay
    for c_ in (HERO, FG):
        for o in c_.objects:
            o.visible_camera = False
            if o.name.startswith(("Bed_", "FallenPetal")):      # lies flat on the floor: no shadow to keep, only a dark hole underneath
                o.hide_render = True
if VAR in ("hero", "frame", "frame8"):
    for c_ in (SKY, MTN, HILL, FLOOR, PROP, FLORA, FG if VAR == "hero" else HERO):
        for o in c_.objects:
            o.visible_camera = False
if VAR.startswith("frame"):
    cams["E04"].data.dof.focus_distance, cams["E04"].data.dof.aperture_fstop = 8.4, 2.4
if VAR == "fg":                 # transparent plate: cluster + framing pieces, lit by the whole set
    for c_ in (SKY, MTN, HILL, FLOOR, PROP, FLORA):
        for o in c_.objects:
            o.visible_camera = False
if VAR in ("e08", "fg8", "bg8", "frame8"):       # the performer kneels on the right: no framing pieces there
    for o in list(FG.objects):
        w = o.matrix_world.translation if o.parent is None else o.parent.matrix_world.translation
        if w.x > 0:
            o.hide_render = True
            for ch in o.children:
                ch.hide_render = True
if VAR == "fg8":
    for c_ in (SKY, MTN, HILL, FLOOR, PROP, FLORA):
        for o in c_.objects:
            o.visible_camera = False
# --- review 12-04 evening: weeds (the small grass tufts). User: "only a little, naturally, round the leaves (like the ones at the foot of
# the leaves in E01) - the rest can go", and they are switched on/off in AE. FLU_WEEDS=leaf (default) decides per camera, the way the frame
# shows it: a tuft stays when the foot of a leaf that the camera really sees (ray cast, framing pieces in front ignored) is next to it in
# the frame (within WR of the tuft's distance, sideways) and at about the same distance; everything else goes (foot of the blocks, rows
# along the hills, growth on the open floor). Two simpler rules were tried: distance to any leaf also kept the rows along the hills
# (bushes stand hidden behind those cards), the source bed lost the tufts at the foot of the leaves in E01.
# FLU_WEEDS=0 renders the same plate without any; gen/grain/weeds_layer.py turns the pair into the weeds layer (with their shadows).
# FLU_WEEDS=all = every tuft, as before.
# user 12-04 (crop of the block foot in E01): "these stones too" - the small pebbles (all crumbs objects of ground.py) go, every camera;
# the soil they lay on stays
_nc = 0
for o in bpy.data.objects:
    if "_crumb" in o.name and not o.hide_render:
        o.hide_render = True
        _nc += 1
print("CRUMBS off", _nc)
WMODE = os.environ.get("FLU_WEEDS", "leaf")
WEEDS = WMODE != "0"
WR = .12
if WMODE != "all":
    from bpy_extras.object_utils import world_to_camera_view as _wcv3
    from mathutils.kdtree import KDTree as _KD
    sc_ = bpy.context.scene
    sc_.render.resolution_x, sc_.render.resolution_y = 3840, 2160
    bpy.context.view_layer.update()
    cam_ = cams[CAMN]
    co_ = cam_.matrix_world.translation.copy()
    fpx_ = cam_.data.lens / 36 * 3840
    dg_ = bpy.context.evaluated_depsgraph_get()

    def _pass(ob):           # does not stop the eye: not rendered, framing pieces in front, the tufts themselves
        ob = ob.original
        return ob.hide_render or ob.name.startswith("Grass") or FG in ob.users_collection or any(c_.hide_render for c_ in ob.users_collection)

    def _seen(p):
        d = p - co_
        L = d.length
        d.normalize()
        o, t = co_.copy(), 0.0
        for _ in range(8):
            hit, loc, nrm, idx, ob, mw = sc_.ray_cast(dg_, o, d, distance=L - t - .012)
            if not hit:
                return True
            if not _pass(ob):
                return False
            t += (loc - o).length + .003
            o = loc + d * .003
        return True

    def _scr(p):
        c_ = _wcv3(sc_, cam_, p)
        return c_.x * 3840, (1 - c_.y) * 2160, c_.z

    _lp = []
    if WMODE == "leaf":
        for o in bpy.data.objects:
            if o.type == 'MESH' and o.name.startswith(("Leaf_", "PipeLeaf")) and not _pass(o):
                M_ = o.matrix_world
                for v_ in list(o.data.vertices)[::4]:
                    w_ = M_ @ v_.co
                    if w_.z < .15:
                        x_, y_, z_ = _scr(w_)
                        if z_ > 0 and -400 < x_ < 4240 and -200 < y_ < 2800 and _seen(w_):
                            _lp.append((x_, y_, z_))
    _kd = _KD(max(1, len(_lp)))
    for i_, (x_, y_, z_) in enumerate(_lp):
        _kd.insert((x_, y_, 0), i_)
    _kd.balance()
    kept_, off_, _dump = 0, 0, []
    for o in bpy.data.objects:
        if not o.name.startswith("Grass") or o.hide_render:
            continue
        x_, y_, z_ = _scr(o.matrix_world.translation)
        keep_ = False
        if WMODE == "leaf" and CAMN != "E10" and z_ > 0 and _lp:      # E10 (user 12-04): none at all, they come into focus and look messy
            for co_, i_, dd_ in _kd.find_range((x_, y_, 0), fpx_ * WR / z_):       # the tree holds (x, y, 0): depth from the list
                if abs(_lp[i_][2] - z_) < max(.25, .06 * z_):
                    keep_ = True
                    break
        if keep_:
            kept_ += 1
        else:
            o.hide_render = True
            off_ += 1
        _dump.append((round(x_, 1), round(y_, 1), keep_))
    print("WEEDS", WMODE, "kept", kept_, "off", off_, "leaf feet seen", len(_lp))
    if os.environ.get("FLU_WEEDS_DUMP"):        # dry run: where the tufts are in the frame and which stay, no render
        json.dump([d_ for d_ in _dump if -200 < d_[0] < 4040 and -100 < d_[1] < 2700], open(os.environ["FLU_WEEDS_DUMP"], "w"))
        print("DUMPED")
        sys.exit(0)
# FLU_DOFK: aperture scale of the lens (user 12-04: more background blur; .5 = twice the blur circle). The near part of the frame keeps
# the old lens: FLU_BORDER="top,bottom" (fractions of the frame height from the top) renders only those rows, for the blend in tools/dof_mix.py.
if os.environ.get("FLU_DOFK"):
    cams[CAMN].data.dof.aperture_fstop *= float(os.environ["FLU_DOFK"])
    print("FSTOP", CAMN, round(cams[CAMN].data.dof.aperture_fstop, 3), "focus", cams[CAMN].data.dof.focus_distance)
if os.environ.get("FLU_BORDER"):
    t_, b_ = (float(v_) for v_ in os.environ["FLU_BORDER"].split(","))
    r_ = bpy.context.scene.render
    r_.use_border, r_.use_crop_to_border = True, False
    r_.border_min_x, r_.border_max_x, r_.border_min_y, r_.border_max_y = 0, 1, 1 - b_, 1 - t_
os.makedirs(os.path.dirname(OUT), exist_ok=True)
if WEEDS and not os.environ.get("FLU_BORDER") and not os.environ.get("FLU_NOSAVE"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "out", "sets", "GARDEN_full3d_%s.blend" % CAMN), compress=True)
print("OBJECTS", len(bpy.data.objects))
render(OUT, cams[CAMN], PCT, SMP, transparent=VAR.startswith("fg") or VAR in ("hero", "frame", "frame8"))
if os.environ.get("FLU_DEPTH"):
    depth_map(os.environ["FLU_DEPTH"], cams[CAMN], cams[CAMN].data.dof.focus_distance, PCT)