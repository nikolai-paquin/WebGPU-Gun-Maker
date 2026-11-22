"""Pistol platform (group `pistol`): striker-fired polymer-frame 9 mm duty pistol.

Layout (frame space, metres): bore axis on z = 0, frame/slide front face at y = 0.
  slide   origin = frame origin (socket `slide` at 0,0,0); std slide spans y in [-0.184, 0], z in [-0.015, +0.0135]
  barrel  origin = breech face at y = -0.102 (socket `barrel`), std barrel ends flush at y = 0
  mag     origin = feed lips at (y=-0.120, z=-0.016), canted 18 deg back to match the grip
  rail    under the dust cover, base z = -0.030, top surface z = -0.0395, y in [-0.046, -0.006]
"""
import math
import bmesh
from mathutils import Vector, Matrix, Euler
from lib import part, _AXIS

# ---------------------------------------------------------------------------- shared dimensions
TH = math.radians(18.0)                     # grip angle (rake from vertical)
DIR = (-math.sin(TH), -math.cos(TH))        # down the grip axis (y, z)
NRM = (math.cos(TH), -math.sin(TH))         # forward, perpendicular to the grip axis
MAG = (-0.120, -0.016)                      # magazine feed-lip point (y, z)
GRIP_BOT = 0.106                            # grip length along the axis from MAG
BREECH = -0.102
SLIDE_TOP, SLIDE_BOT, SLIDE_W, SLIDE_REAR = 0.0135, -0.015, 0.0255, -0.184
FRAME_TOP, DUST_BOT = -0.0105, -0.030
SIGHT_Z = 0.0185
OPTIC_Y, OPTIC_Z = -0.140, 0.011
REAR_SIGHT_Y = -0.1695


def G(t, s):
    """Point on the grip: t along the grip axis (down) from the mag feed lips, s forward of the axis."""
    return (MAG[0] + t * DIR[0] + s * NRM[0], MAG[1] + t * DIR[1] + s * NRM[1])


def G3(t, s, x=0.0):
    y, z = G(t, s)
    return (x, y, z)


# ---------------------------------------------------------------------------- local helpers
def _xfm(loc, rot):
    return Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()


def boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Many boxes in ONE mesh object (cheap cutters for serrations, ribs). items: (size, loc[, rot])."""
    bm = bmesh.new()
    for it in items:
        size, loc = it[0], it[1]
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        M = _xfm(loc, rot) @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def cyls(b, name, items, mat='metal', segs=12, bevel=0.0, node=None):
    """Many cylinders in one mesh object. items: (r, length, loc, axis)."""
    bm = bmesh.new()
    for r, ln, loc, axis in items:
        M = Matrix.Translation(Vector(loc)) @ _AXIS[axis]
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r,
                              depth=ln, matrix=M)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def studs(b, name, centers, u, v, nrm, half=0.0015, top=0.0005, h=0.0007, mat='primary', node=None):
    """Diamond stipple pyramids (grip texture). u, v span the surface, nrm points out."""
    u, v, nrm = Vector(u), Vector(v), Vector(nrm)
    bm = bmesh.new()
    for c in centers:
        c = Vector(c)
        bv = [bm.verts.new(c + d * half) for d in (u, v, -u, -v)]
        tv = [bm.verts.new(c + nrm * h + d * top) for d in (u, v, -u, -v)]
        bm.faces.new(bv[::-1])
        bm.faces.new(tv)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((bv[i], bv[j], tv[j], tv[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def frustum(b, name, top, bot, h, loc, rot=(0, 0, 0), mat='primary', bevel=0.0012, node=None):
    """Tapered block: `top`/`bot` = (x, y) sizes, height h; loc = centre of the BOTTOM face."""
    bm = bmesh.new()
    vs = []
    for (sx, sy), z in ((bot, 0.0), (top, h)):
        vs.append([bm.verts.new((cx * sx / 2, cy * sy / 2, z)) for cx, cy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    a, c = vs
    bm.faces.new(a[::-1])
    bm.faces.new(c)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((a[i], a[j], c[j], c[i]))
    return b._add(name, bm, loc, rot, mat, bevel, node)


# ============================================================================ FRAME
BASE = dict(damage=28, fireRate=420, recoil=1.4, spread=1.8, adsTime=0.14, mobility=1.10, range=20,
            velocity=360, loudness=1.0, modes=["semi"], caliber="9mm")


def _frame(b, tac=False):
    # --- upper frame / dust cover (narrower than the slide; top hidden inside the slide)
    b.profile("upper", [
        (0.0, FRAME_TOP), (-0.176, FRAME_TOP), (-0.181, -0.0128), (-0.1885, -0.0168), (-0.1892, -0.0200),
        (-0.1855, -0.0233), (-0.1765, -0.0263), (-0.1665, -0.0295), (-0.1585, -0.0340), (-0.1500, -0.0362),
        (-0.1050, -0.0322), (-0.0600, -0.0300), (-0.0520, -0.0300), (-0.0470, -0.0340), (-0.0040, -0.0340), (0.0, -0.0300)],
        width=0.0235, bevel=0.0015)
    # --- grip (wider than the upper, with a gentle finger swell and palm swell)
    grip = b.profile("grip", [
        (-0.1010, -0.0305), G(0.030, 0.0205), G(0.050, 0.0225), G(0.063, 0.0200), G(0.095, 0.0210),
        G(GRIP_BOT, 0.0222), G(GRIP_BOT, -0.0280), G(0.090, -0.0292), G(0.060, -0.0298), G(0.035, -0.0280),
        (-0.1630, -0.0303), (-0.1560, -0.0278)], width=0.029, bevel=0.0035)
    # magwell opening (shows the mag walls at the bottom of the grip)
    b.cut(grip, b.box("magwell", (0.0228, 0.0350, 0.026), G3(GRIP_BOT, 0.0), rot=(-18, 0, 0)))
    if tac:
        flare = frustum(b, "flare", (0.0290, 0.0500), (0.0345, 0.0590), 0.0150, G3(GRIP_BOT, -0.0029),
                        rot=(-18, 0, 0), mat='secondary', bevel=0.0012)
        b.cut(flare, b.box("flare_in", (0.0245, 0.0400, 0.030), G3(GRIP_BOT, 0.0), rot=(-18, 0, 0)))
        b.cut(flare, b.box("flare_fun", (0.0275, 0.0450, 0.008), G3(GRIP_BOT + 0.001, 0.0), rot=(-18, 0, 0)))

    # --- grip texture: stipple panels both sides + front strap
    cs = []
    for i, t in enumerate([0.038 + k * 0.0042 for k in range(14)]):
        off = 0.0021 if i % 2 else 0.0
        s = -0.0215 + off
        while s < 0.0150:
            cs.append((t, s))
            s += 0.0042
    u = (0, DIR[0], DIR[1]); v = (0, NRM[0], NRM[1])
    for sx, nm in ((1, 'r'), (-1, 'l')):
        studs(b, "stip_" + nm, [G3(t, s, sx * 0.01435) for (t, s) in cs], u, v, (sx, 0, 0))
    fs = []
    for i, t in enumerate([0.068 + k * 0.0042 for k in range(7)]):
        for xx in (-0.0084, -0.0042, 0.0, 0.0042, 0.0084):
            fs.append(G3(t, 0.0210, xx + (0.0021 if i % 2 else 0.0)))
    studs(b, "stip_front", fs, u, (1, 0, 0), (0, NRM[0], NRM[1]), half=0.0014)
    # back strap grooves
    boxes(b, "bs_grooves", [((0.016, 0.0012, 0.0010), G3(0.045 + k * 0.006, -0.0294), (-18, 0, 0))
                            for k in range(8)], mat='primary')

    # --- trigger guard with squared, serrated front
    guard = b.profile("guard", [
        (-0.0500, -0.0290), (-0.0505, -0.0500), (-0.0525, -0.0572), (-0.0570, -0.0605), (-0.0980, -0.0605),
        (-0.1050, -0.0572), (-0.1100, -0.0500), (-0.1060, -0.0290)], width=0.0125, bevel=0.0016)
    b.cut(guard, b.profile("tg_hole", [
        (-0.0550, -0.0300), (-0.0550, -0.0500), (-0.0582, -0.0556), (-0.0960, -0.0556), (-0.1012, -0.0525),
        (-0.1042, -0.0450), (-0.1037, -0.0300)], width=0.03))
    boxes(b, "tg_serr", [((0.0110, 0.0012, 0.0010), (0, -0.0502, -0.0335 - k * 0.0028)) for k in range(6)])

    # --- trigger (curved blade + safety blade)
    b.profile("trigger", [
        (-0.0715, -0.0300), (-0.0722, -0.0360), (-0.0745, -0.0430), (-0.0778, -0.0490), (-0.0805, -0.0502),
        (-0.0812, -0.0480), (-0.0792, -0.0420), (-0.0779, -0.0350), (-0.0776, -0.0300)],
        width=0.0062, mat='secondary', bevel=0.0008)
    b.profile("trig_safety", [
        (-0.0730, -0.0365), (-0.0713, -0.0400), (-0.0731, -0.0462), (-0.0765, -0.0466), (-0.0748, -0.0400),
        (-0.0746, -0.0365)], width=0.0022, mat='metal', bevel=0.0004)

    # --- dust-cover picatinny section + accessory socket
    b.rail("rail", 0.031, (0, -0.032, DUST_BOT + 0.0005), rot=(0, 180, 0), mat='primary')

    # --- controls
    ext = 0.0045 if tac else 0.0
    # slide stop (left), sits just under the slide edge
    b.profile("slide_stop", [
        (-0.1130, -0.0156), (-0.0905, -0.0156), (-0.0885, -0.0180 - ext * 0.4), (-0.0930, -0.0222 - ext),
        (-0.1020, -0.0215 - ext), (-0.1080, -0.0188), (-0.1130, -0.0178)],
        width=0.0016, loc=(-0.0124, 0, 0), mat='metal', bevel=0.0004)
    b.cyl("slide_stop_pin", 0.0019, 0.0020, (-0.0124, -0.1095, -0.0165), axis='X', mat='bare', segs=12)
    # takedown lever tabs (both sides)
    for sx in (1, -1):
        b.box("takedown_%d" % sx, (0.0014, 0.0090, 0.0032), (sx * 0.0122, -0.0625, -0.0182), mat='metal',
              bevel=0.0004)
    # magazine release (left; tac frame: extended + ambidextrous)
    mr_w = 0.0042 if tac else 0.0026
    sides = (-1, 1) if tac else (-1,)
    for sx in sides:
        b.box("mag_rel_%d" % sx, (mr_w, 0.0085, 0.0085), (sx * (0.0145 + mr_w / 2 - 0.0008), -0.1115, -0.0370),
              mat='secondary', bevel=0.0008)
        boxes(b, "mag_rel_rib_%d" % sx, [((0.0006, 0.0078, 0.0009),
                                          (sx * (0.0145 + mr_w - 0.0006), -0.1115, -0.0340 - k * 0.0021))
                                         for k in range(4)], mat='secondary')
    # pins
    cyls(b, "pins", [(0.0016, 0.0241, (0, -0.0545, -0.0205), 'X'), (0.0016, 0.0241, (0, -0.0855, -0.0235), 'X'),
                     (0.0016, 0.0241, (0, -0.1600, -0.0195), 'X')], mat='bare', segs=12)
    # serial plate on the dust cover (right side) + frame slide-rail inserts peeking under the slide
    b.box("serial", (0.0006, 0.0140, 0.0060), (0.01180, -0.0300, -0.0215), mat='metal', bevel=0.0002)
    b.box("rail_insert", (0.0252, 0.0100, 0.0030), (0, -0.0600, -0.0135), mat='bare', bevel=0.0003)
    # recoil spring assembly (guide rod + spring), mostly hidden in the slide
    b.cyl("guide_rod", 0.0029, 0.0760, (0, -0.0385, -0.0108), mat='bare', segs=14)
    b.tube("spring", 0.0044, 0.0030, 0.0640, (0, -0.0450, -0.0108), mat='metal', segs=14)
    # hidden striker block = anim_bolt (the slide itself is the moving part on the pistol)
    b.box("striker_blk", (0.0060, 0.0120, 0.0030), (0, -0.150, -0.0095), mat='metal', node='anim_bolt')

    # --- sockets & fx
    b.socket("slide", (0, 0, 0), slot="slide", tags=["pistol"], default="pistol_slide_std")
    b.socket("barrel", (0, BREECH, 0), slot="barrel", tags=["pistol"], default="pistol_barrel_std")
    b.socket("magazine", (0, MAG[0], MAG[1]), slot="magazine", tags=["pistol"], rot=(-18, 0, 0),
             default="pistol_mag_15")
    b.socket("accessory", (0, -0.012, DUST_BOT - 0.0090), slot="accessory", tags=["pistol_rail"],
             rot=(0, 180, 0), default="acc_light_compact")
    b.fx("eject", (0.0135, -0.082, 0.009))
    b.fx("sight", (0, (REAR_SIGHT_Y - 0.008) / 2, SIGHT_Z))


@part(id="pistol_frame", name="Warden P9 Frame", slot="receiver", base=BASE,
      desc="Striker-fired polymer duty frame with stippled grip and dust-cover rail.")
def pistol_frame(b):
    _frame(b)


@part(id="pistol_frame_tac", name="Warden P9 Tactical Frame", slot="receiver",
      base=dict(BASE, recoil=1.35, adsTime=0.145, mobility=1.06),
      desc="Competition-tuned frame: flared magwell, extended slide stop and ambidextrous mag release.")
def pistol_frame_tac(b):
    _frame(b, tac=True)


# ============================================================================ SLIDES
def _slide(b, front=0.0, ported=False, optic_default=None):
    F, R = front, SLIDE_REAR
    L = F - R
    mid = (F + R) / 2
    body = b.profile("slide", [
        (F, 0.0110), (F - 0.0025, SLIDE_TOP), (R + 0.0020, SLIDE_TOP), (R, 0.0115), (R, SLIDE_BOT),
        (F - 0.0040, SLIDE_BOT), (F, -0.0135)], width=SLIDE_W, mat='metal', bevel=0.0)
    for sx in (1, -1):   # top chamfers
        b.cut(body, b.box("chamf%d" % sx, (0.0060, L + 0.02, 0.0060), (sx * SLIDE_W / 2, mid, SLIDE_TOP),
                          rot=(0, 45, 0)))
    # bore channel, barrel hood pocket, guide rod hole
    b.cut(body, b.cyl("chan", 0.0068, F + 0.072, (0, (F - 0.070) / 2, 0), segs=24))
    b.cut(body, b.box("hood_chan", (0.0176, 0.0440, 0.0194), (0, -0.0840, -0.0003)))
    b.cut(body, b.cyl("rod_hole", 0.0034, 0.020, (0, F - 0.008, -0.0108), segs=16))
    # ejection port (top + right side)
    b.cut(body, b.box("port", (0.0215, 0.0320, 0.0200), (0.00525, -0.0820, 0.0110)))
    # front + rear cocking serrations
    ser = []
    for sx in (1, -1):
        for k in range(8):
            ser.append(((0.0024, 0.0013, 0.0215), (sx * SLIDE_W / 2, R + 0.0060 + k * 0.0034, -0.0020), (-10, 0, 0)))
        for k in range(5):
            ser.append(((0.0024, 0.0013, 0.0215), (sx * SLIDE_W / 2, F - 0.0100 - k * 0.0034, -0.0020), (-10, 0, 0)))
    b.cut(body, boxes(b, "serr", ser))
    # optic cut + screw holes
    b.cut(body, b.box("optic_cut", (0.0205, 0.0440, 0.0060), (0, OPTIC_Y, OPTIC_Z + 0.0030)))
    b.cut(body, cyls(b, "optic_screws", [(0.0013, 0.006, (0, OPTIC_Y + dy, OPTIC_Z), 'Z') for dy in (-0.012, 0.012)]))
    # lower side panel groove (visual break between slide and frame)
    b.cut(body, boxes(b, "groove", [((0.0016, L - 0.050, 0.0009), (sx * SLIDE_W / 2, mid - 0.004, -0.0095))
                                    for sx in (1, -1)]))
    if ported:
        win = []
        for sx in (1, -1):
            win.append(((0.0110, 0.0240, 0.0062), (sx * 0.0105, -0.0475, 0.0)))
        for yc in (-0.0575, -0.0465, -0.0355):
            win.append(((0.0075, 0.0080, 0.0120), (0, yc, 0.0100)))
        b.cut(body, boxes(b, "windows", win))
    # extractor (right, behind the port) + loaded-chamber flag
    b.box("extractor", (0.0012, 0.0110, 0.0040), (SLIDE_W / 2 + 0.0002, -0.1030, 0.0045), mat='bare', bevel=0.0003)
    b.box("lci", (0.0008, 0.0030, 0.0018), (SLIDE_W / 2 + 0.0004, -0.1010, 0.0045), mat='accent', bevel=0.0002)
    # rear cover plate + striker indicator
    b.box("rear_plate", (0.0160, 0.0012, 0.0175), (0, R - 0.0003, -0.0020), mat='secondary', bevel=0.0004)
    b.cyl("striker", 0.0015, 0.0012, (0, R - 0.0009, -0.0005), mat='accent', segs=10)
    # rear sight (dovetail) with notch and dots
    rs = b.profile("rear_sight", [(-0.1755, SLIDE_TOP - 0.0006), (-0.1635, SLIDE_TOP - 0.0006), (-0.1648, 0.0195),
                                  (-0.1755, 0.0198)], width=0.0172, mat='metal', bevel=0.0005)
    b.cut(rs, b.box("notch", (0.0032, 0.020, 0.0040), (0, -0.170, 0.0200)))
    cyls(b, "rs_dots", [(0.0008, 0.0008, (sx * 0.0048, -0.1757, 0.0178), 'Y') for sx in (1, -1)], mat='bare', segs=10)
    # front sight with high-visibility dot
    fy = F - 0.0080
    b.profile("front_sight", [(fy + 0.0045, SLIDE_TOP - 0.0006), (fy - 0.0045, SLIDE_TOP - 0.0006), (fy - 0.0035, 0.0195),
                              (fy + 0.0025, 0.0195)], width=0.0036, mat='metal', bevel=0.0004)
    b.cyl("fs_dot", 0.0009, 0.0008, (0, fy - 0.0037, 0.0178), mat='accent', segs=10)
    b.socket("optic", (0, OPTIC_Y, OPTIC_Z), slot="optic", tags=["micro"], default=optic_default)
    b.fx("sight", (0, (REAR_SIGHT_Y + fy) / 2, SIGHT_Z))


SLIDE_PROPS = dict(reciprocates=True, travel=0.035)


@part(id="pistol_slide_std", name="Duty Slide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      desc="Optic-cut duty slide with front and rear serrations and steel night-sight style irons.")
def pistol_slide_std(b):
    _slide(b, optic_default="opt_micro_dot")


@part(id="pistol_slide_ported", name="Ported Slide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      mods=dict(recoil=-0.06, adsTime=-0.04, spread=0.05),
      desc="Lightened slide with windows over the barrel: faster cycling, slightly less stable.")
def pistol_slide_ported(b):
    _slide(b, ported=True)


@part(id="pistol_slide_long", name="Longslide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      mods=dict(range=0.12, spread=-0.10, recoil=-0.04, adsTime=0.08, mobility=-0.04),
      desc="+30 mm longslide: longer sight radius and more forward weight.")
def pistol_slide_long(b):
    _slide(b, front=0.030)


# ============================================================================ BARRELS
def _barrel_base(b, tube_end):
    b.box("hood", (0.0158, 0.0300, 0.0150), (0, 0.0150, 0.0010), mat='bare', bevel=0.0008)   # top z = 0.0085
    b.cut(b.objs[-1], b.cyl("chamber", 0.0050, 0.008, (0, 0.0, 0), segs=16))
    b.profile("lug", [(0.0040, -0.0060), (0.0300, -0.0060), (0.0350, -0.0095), (0.0300, -0.0160), (0.0160, -0.0160),
                      (0.0070, -0.0110)], width=0.0090, mat='metal', bevel=0.0006)
    b.lathe("tube", [(0.0290, 0.0063), (0.0310, 0.0060), (tube_end, 0.0060)], mat='metal', segs=24)


@part(id="pistol_barrel_std", name="Duty Barrel", slot="barrel", fits=["pistol"],
      desc="Flush 4-inch duty barrel.")
def pistol_barrel_std(b):
    L = -BREECH
    _barrel_base(b, L - 0.0015)
    crown = b.lathe("crown", [(L - 0.0016, 0.0060), (L - 0.0004, 0.0058), (L, 0.0053)], mat='metal', segs=24)
    b.cut(crown, b.cyl("bore", 0.0045, 0.010, (0, L, 0), segs=16))
    b.fx("muzzle", (0, L, 0))


@part(id="pistol_barrel_threaded", name="Threaded Barrel", slot="barrel", fits=["pistol"],
      mods=dict(range=0.04, mobility=-0.02),
      desc="Extended barrel threaded for muzzle devices, shipped with a knurled thread protector.")
def pistol_barrel_threaded(b):
    L0 = -BREECH
    L = L0 + 0.015
    _barrel_base(b, L0 + 0.001)
    pts = []
    y = L0 + 0.001
    while y < L0 + 0.0042:            # exposed thread
        pts += [(y, 0.0056), (y + 0.0004, 0.0062)]
        y += 0.0008
    b.lathe("threads", [(L0 + 0.0005, 0.0058)] + pts, mat='bare', segs=20)
    prot = [(L0 + 0.0042, 0.00675)]
    y = L0 + 0.0050
    while y < L - 0.003:              # knurl rings on the protector
        prot += [(y, 0.00675), (y + 0.0004, 0.0063), (y + 0.0008, 0.00675)]
        y += 0.0012
    prot += [(L - 0.0010, 0.00675), (L, 0.0062)]
    pr = b.lathe("protector", prot, mat='metal', segs=24)
    b.cut(pr, b.cyl("bore", 0.0045, 0.010, (0, L, 0), segs=16))
    b.socket("muzzle", (0, L, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, L, 0))


@part(id="pistol_barrel_comp", name="Compensated Barrel", slot="barrel", fits=["pistol"],
      mods=dict(recoil=-0.15, spread=-0.04, loudness=0.12, adsTime=0.05, mobility=-0.03, range=0.06),
      desc="Long barrel with an integral three-port compensator; threaded tip.")
def pistol_barrel_comp(b):
    L0 = -BREECH
    C0 = L0 + 0.032                  # comp starts past the longslide's nose
    L = C0 + 0.032
    _barrel_base(b, C0 + 0.002)
    comp = b.lathe("comp", [(C0 + 0.0005, 0.0066), (C0 + 0.0030, 0.0082), (L - 0.0030, 0.0082), (L - 0.0005, 0.0076),
                            (L, 0.0068)], mat='metal', segs=28)
    b.cut(comp, b.cyl("bore", 0.0048, 0.034, (0, L - 0.016, 0), segs=16))
    b.cut(comp, boxes(b, "ports", [((0.0058, 0.0042, 0.012), (0, C0 + 0.008 + k * 0.0080, 0.0070)) for k in range(3)]
                      + [((0.0060, 0.0035, 0.0030), (sx * 0.0070, C0 + 0.012 + k * 0.0080, 0.0028))
                         for sx in (1, -1) for k in range(2)]))
    b.box("comp_rib", (0.0040, 0.0240, 0.0016), (0, C0 + 0.016, -0.0083), mat='metal', bevel=0.0003)
    b.socket("muzzle", (0, L, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, L, 0))


# ============================================================================ MAGAZINES
def _round(b, i, x, z):
    node = "round_%d" % i
    b.lathe("case%d" % i, [(-0.0150, 0.00475), (-0.0148, 0.00495), (-0.0142, 0.00495), (-0.0140, 0.0044),
                           (-0.0136, 0.0049), (0.0040, 0.00480)], loc=(x, 0, z), mat='brass', segs=14, node=node)
    b.lathe("bullet%d" % i, [(0.0039, 0.00452), (0.0078, 0.00445), (0.0108, 0.0034), (0.0126, 0.0016),
                             (0.0130, 0.0004)], loc=(x, 0, z), mat='copper', segs=14, node=node)


def _mag_body(b, L, holes, stick=False):
    """Steel double-stack tube from the feed lips (z=0) down to z=-L, local +Y = forward."""
    body = b.profile("mag_body", [(-0.0165, -0.0095), (0.0145, -0.0095), (0.0165, -0.0118), (0.0165, -L),
                                  (-0.0165, -L)], width=0.0220, mat="metal", bevel=0.0)
    hl = []
    for k in range(holes):
        z = -0.026 - k * 0.0068
        for sx in (1, -1):
            hl.append((0.0014, 0.0004, (sx * 0.01105, -0.0115, z), 'X'))
    if hl:
        cyls(b, "witness", hl, mat='rubber', segs=10)
    # front spine rib
    b.box("spine", (0.0080, 0.0018, L - 0.016), (0, 0.0168, -(L + 0.014) / 2), mat='metal', bevel=0.0005)
    if stick:   # stiffening ribs on long tubes
        boxes(b, "ribs", [((0.0010, 0.0035, L - 0.110), (sx * 0.0112, yy, -(L + 0.108) / 2))
                          for sx in (1, -1) for yy in (-0.002, 0.008)], mat='metal')
    # feed lips + follower-side rounds
    for sx in (1, -1):
        b.box("lip%d" % sx, (0.0016, 0.0240, 0.0096), (sx * 0.0102, -0.0030, -0.0048), mat='metal', bevel=0.0004)
    _round(b, 0, 0.0042, -0.0042)
    _round(b, 1, -0.0045, -0.0088)


def _baseplate(b, L, y0=-0.0185, y1=0.0185, w=0.0245):
    b.profile("baseplate", [(y0, -L + 0.0006), (y1, -L + 0.0006), (y1 + 0.0018, -L - 0.0030), (y1 + 0.0006, -L - 0.0056),
                            (y0, -L - 0.0056)], width=w, mat='secondary', bevel=0.0012)


def _sleeve(b, top, L):
    """Grip-matching polymer sleeve below the frame (local coords match the grip's s axis)."""
    sl = b.profile("sleeve", [(-0.0290, -top), (0.0228, -top), (0.0224, -top - 0.012), (0.0215, -L), (-0.0270, -L),
                              (-0.0286, -top - 0.012)], width=0.0288, mat='secondary', bevel=0.0030)
    n = int((L - top - 0.010) / 0.005)
    if n > 0:   # horizontal grip grooves wrapping the sleeve sides
        b.cut(sl, boxes(b, "sleeve_grv", [((0.0020, 0.0420, 0.0010), (sx * 0.0144, -0.004, -top - 0.0070 - k * 0.0050))
                                          for k in range(n) for sx in (1, -1)]))
    return sl


MAG_TOP_IN = GRIP_BOT + 0.0005


@part(id="pistol_mag_15", name="15rd Magazine", slot="magazine", fits=["pistol"],
      props=dict(magSize=15, reloadTime=1.5, visibleRounds=2), desc="Flush-fit 15-round steel magazine.")
def pistol_mag_15(b):
    L = MAG_TOP_IN
    _mag_body(b, L, 5)
    _baseplate(b, L)


@part(id="pistol_mag_21", name="21rd Extended Magazine", slot="magazine", fits=["pistol"],
      props=dict(magSize=21, reloadTime=1.65, visibleRounds=2), mods=dict(adsTime=0.03, mobility=-0.02),
      desc="Extended magazine with a grip-matching sleeve for a full four-finger hold.")
def pistol_mag_21(b):
    L = MAG_TOP_IN + 0.028
    _mag_body(b, L, 7)
    _sleeve(b, MAG_TOP_IN + 0.0003, L)
    _baseplate(b, L, y0=-0.0272, y1=0.0212, w=0.0280)


@part(id="pistol_mag_33", name="33rd Stick Magazine", slot="magazine", fits=["pistol"],
      props=dict(magSize=33, reloadTime=1.95, visibleRounds=2), mods=dict(adsTime=0.10, mobility=-0.06, recoil=-0.02),
      desc="Long stick magazine: deep capacity, slow to handle.")
def pistol_mag_33(b):
    L = MAG_TOP_IN + 0.106
    _mag_body(b, L, 11, stick=True)
    _baseplate(b, L)


@part(id="pistol_mag_drum_50", name="50rd Drum", slot="magazine", fits=["pistol"],
      props=dict(magSize=50, reloadTime=2.8, visibleRounds=2), mods=dict(adsTime=0.20, mobility=-0.12, recoil=-0.04),
      desc="Compact 50-round drum with a winding key and round-count window.")
def pistol_mag_drum_50(b):
    L = MAG_TOP_IN + 0.024
    _mag_body(b, L, 3)
    _sleeve(b, MAG_TOP_IN + 0.0003, MAG_TOP_IN + 0.018)
    R = 0.040
    cz = -L - R + 0.010
    cy = 0.002
    b.cyl("drum", R, 0.0440, (0, cy, cz), axis='X', mat='secondary', segs=40, bevel=0.0020)
    for sx in (1, -1):
        b.tube("band%d" % sx, R + 0.0008, R - 0.0020, 0.0050, (sx * 0.0185, cy, cz), axis='X', mat='metal', segs=40)
        b.cyl("hub%d" % sx, 0.0150, 0.0030, (sx * 0.0230, cy, cz), axis='X', mat='metal', segs=28)
        rc = 0.027
        boxes(b, "drum_ribs%d" % sx, [((0.0018, 0.0035, 0.0200),
                                       (sx * 0.0225, cy - rc * math.sin(math.radians(a)), cz + rc * math.cos(math.radians(a))),
                                       (a, 0, 0)) for a in range(0, 360, 45)], mat='secondary')
    # winding key (left) and round-count window (right)
    b.cyl("key_shaft", 0.0040, 0.0060, (-0.0265, cy, cz), axis='X', mat='bare', segs=16)
    b.box("key", (0.0035, 0.0240, 0.0060), (-0.0290, cy, cz), mat='metal', bevel=0.0012)
    b.box("window", (0.0010, 0.0050, 0.0280), (0.0222, cy - 0.024, cz + 0.004), rot=(-20, 0, 0), mat='window',
          bevel=0.0003)
    b.box("feed_tower", (0.0240, 0.0360, 0.0140), (0, 0.0, -L + 0.004), mat='secondary', bevel=0.0015)
