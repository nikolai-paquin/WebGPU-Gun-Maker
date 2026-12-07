"""Machine pistol platform (group `autopistol`): the Strix AP-10 "Stinger", a select-fire 9.2x20 mm sidearm (fictional).

Pistol-sized, reciprocating slide (same conventions as the `pistol` group), long stick magazine in the grip, a
fold-down front grip nub under the dust cover and a stock trunnion behind the tang.

Layout (frame space, metres): bore axis on z = 0, frame / slide front face at y = 0.
  slide   origin = frame origin (socket `slide`); std slide spans y in [-0.200, 0], z in [-0.015, +0.014]
  barrel  origin = breech face at y = -0.112 (socket `barrel`); the flush barrel ends at y = 0
  mag     origin = feed lips at (y=-0.136, z=-0.016), canted 14 deg back to match the grip
  rail    under the dust cover, top surface z = -0.040, y in [-0.037, -0.006]
  nub     folding front grip, hinge pin at (y=-0.055, z=-0.0365), shown deployed
  stock   socket on the steel trunnion plate at (0, -0.2165, -0.0210)

Grip space: t = distance down the grip axis from the feed lips, s = offset forward of that axis.
The magazine's local frame is exactly grip space (local y = s, local -z = t).
"""
import math
import bmesh
from mathutils import Vector, Matrix, Euler
from lib import part, _AXIS

# ---------------------------------------------------------------------------- shared dimensions
RAKE = 14.0
TH = math.radians(RAKE)
DIR = (-math.sin(TH), -math.cos(TH))        # down the grip axis (y, z)
NRM = (math.cos(TH), -math.sin(TH))         # forward, perpendicular to the grip axis
MAG = (-0.136, -0.016)                      # magazine feed-lip point (y, z)
GRIP_BOT = 0.108
GRIP_ROT = (-(90.0 + RAKE), 0, 0)
BREECH = -0.112
SLIDE_TOP, SLIDE_BOT, SLIDE_W, SLIDE_REAR = 0.0140, -0.015, 0.0265, -0.200
FRAME_TOP, DUST_BOT = -0.0105, -0.031
FRAME_W = 0.0250
SIGHT_Z = 0.0190
OPTIC_Y, OPTIC_Z = -0.156, 0.0115
REAR_SIGHT_Y = -0.1855
PORT_Y = -0.092
STOCK_P = (0, -0.2165, -0.0210)
NUB_PIN = (-0.055, -0.0365)


def G(t, s):
    return (MAG[0] + t * DIR[0] + s * NRM[0], MAG[1] + t * DIR[1] + s * NRM[1])


def G3(t, s, x=0.0):
    y, z = G(t, s)
    return (x, y, z)


# ---------------------------------------------------------------------------- local helpers
def _xfm(loc, rot):
    return Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()


def boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Many boxes in ONE mesh object. items: (size, loc[, rot])."""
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


def stad_pts(length, width, segs=6):
    r = width / 2
    half = max(0.0, length / 2 - r)
    pts = []
    for k in range(segs + 1):
        a = -math.pi / 2 + math.pi * k / segs
        pts.append((half + r * math.cos(a), r * math.sin(a)))
    for k in range(segs + 1):
        a = math.pi / 2 + math.pi * k / segs
        pts.append((-half + r * math.cos(a), r * math.sin(a)))
    return pts


def rrect_pts(length, width, r, segs=4):
    r = min(r, length / 2 - 1e-5, width / 2 - 1e-5)
    pts = []
    for (sa, sc, a0) in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
        ca, cc = sa * (length / 2 - r), sc * (width / 2 - r)
        for k in range(segs + 1):
            a = math.radians(a0 + 90.0 * k / segs)
            pts.append((ca + r * math.cos(a), cc + r * math.sin(a)))
    return pts


def prisms(b, name, items, mat='metal', bevel=0.0, node=None):
    """Many extruded outlines in one mesh. items: (pts, depth, loc, rot). Base frame: outline a -> local Y,
    c -> local Z, extruded along local X (a side-face slot needs rot=(0,0,0); a top slot rot=(0,90,0))."""
    bm = bmesh.new()
    for pts, depth, loc, rot in items:
        M = _xfm(loc, rot)
        h = depth / 2
        lo = [bm.verts.new(M @ Vector((-h, a, c))) for a, c in pts]
        hi = [bm.verts.new(M @ Vector((h, a, c))) for a, c in pts]
        bm.faces.new(lo)
        bm.faces.new(hi[::-1])
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def xloft(b, name, secs, loc, side=1, mat='primary', bevel=0.0, node=None, segs=4):
    """Loft whose stations run outwards along +X (side=1) or -X (side=-1); section w spans Y, h spans Z."""
    return b.loft(name, secs, loc=loc, rot=(0, 0, -90 if side > 0 else 90), mat=mat, bevel=bevel, node=node,
                  segs=segs, interp=1)


def fillet(pts, r, n=4):
    out = []
    N = len(pts)
    for i in range(N):
        p = Vector(pts[i])
        rr = r[i] if isinstance(r, (list, tuple)) else r
        if rr <= 0:
            out.append((p.x, p.y))
            continue
        a, c = Vector(pts[i - 1]), Vector(pts[(i + 1) % N])
        da, dc = a - p, c - p
        d = min(rr, da.length * 0.45, dc.length * 0.45)
        p0 = p + da.normalized() * d
        p1 = p + dc.normalized() * d
        for k in range(n + 1):
            t = k / n
            q = p0 * (1 - t) ** 2 + p * (2 * (1 - t) * t) + p1 * (t * t)
            out.append((q.x, q.y))
    return out


def wire(b, name, pts, r, x=0.0, closed=True, mat='bare', segs=10, node=None):
    """Round rod swept along a (y, z) polyline lying in the plane x = const."""
    dense = []
    n = len(pts)
    for i in range(n if closed else n - 1):
        a, c = Vector(pts[i]), Vector(pts[(i + 1) % n])
        m = max(1, int((c - a).length / 0.012))
        dense += [a.lerp(c, k / m) for k in range(m)]
    if not closed:
        dense.append(Vector(pts[-1]))
    P = [Vector((x, p.x, p.y)) for p in dense]
    n = len(P)
    bm = bmesh.new()
    rings = []
    for i in range(n):
        if closed:
            tan = (P[(i + 1) % n] - P[i - 1]).normalized()
        else:
            tan = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        n1 = Vector((1, 0, 0))
        n2 = tan.cross(n1).normalized()
        rings.append([bm.verts.new(P[i] + n1 * (r * math.cos(2 * math.pi * k / segs)) +
                                   n2 * (r * math.sin(2 * math.pi * k / segs))) for k in range(segs)])
    for i in range(n if closed else n - 1):
        a, c = rings[i], rings[(i + 1) % n]
        for k in range(segs):
            j = (k + 1) % segs
            bm.faces.new((a[k], a[j], c[j], c[k]))
    if not closed:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def _cr(p0, p1, p2, p3, t):
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


# ---------------------------------------------------------------------------- grip shape
# (t, front s, rear s, width, front radius, rear radius)
GRIP_KEYS = [
    (0.008, 0.0125, -0.0260, 0.0236, 0.004, 0.008),
    (0.020, 0.0180, -0.0290, 0.0250, 0.006, 0.010),
    (0.034, 0.0200, -0.0300, 0.0296, 0.008, 0.012),
    (0.055, 0.0222, -0.0306, 0.0318, 0.009, 0.013),
    (0.080, 0.0216, -0.0304, 0.0314, 0.009, 0.013),
    (0.098, 0.0222, -0.0296, 0.0308, 0.009, 0.012),
    (0.108, 0.0230, -0.0290, 0.0304, 0.009, 0.012),
]


def gsec(t, f, r, w, rf, rr):
    return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rb=rr)


def grip_sec(t, keys=GRIP_KEYS):
    ks = keys
    i = 0
    while i < len(ks) - 2 and t > ks[i + 1][0]:
        i += 1
    k0, k1, k2, k3 = ks[max(0, i - 1)], ks[i], ks[i + 1], ks[min(len(ks) - 1, i + 2)]
    u = max(0.0, min(1.0, (t - k1[0]) / (k2[0] - k1[0])))
    v = [_cr(k0[j], k1[j], k2[j], k3[j], u) for j in range(1, 6)]
    return dict(f=v[0], r=v[1], w=v[2], rf=v[3], rr=v[4])


def grip_x(t, s):
    """Half width of the grip surface at (t, s)."""
    S = grip_sec(t)
    f, r, w2 = S['f'], S['r'], S['w'] / 2
    rf, rr = min(S['rf'], w2), min(S['rr'], w2)
    if s > f - rf:
        d = min(rf, s - (f - rf))
        return w2 - rf + math.sqrt(max(0.0, rf * rf - d * d))
    if s < r + rr:
        d = min(rr, (r + rr) - s)
        return w2 - rr + math.sqrt(max(0.0, rr * rr - d * d))
    return w2



# ============================================================================ FRAME
BASE = {"class": "pistol", "action": "auto", "damage": 21, "fireRate": 1000, "recoil": 1.2, "spread": 2.3,
        "adsTime": 0.15, "mobility": 1.1, "range": 18, "velocity": 360, "loudness": 1.0,
        "modes": ["auto", "semi"], "caliber": "9.2x20"}

UPPER_PTS = [
    (0.0, FRAME_TOP), (-0.2125, FRAME_TOP), (-0.2160, -0.0135), (-0.2160, -0.0285), (-0.2130, -0.0310),
    (-0.1990, -0.0310), (-0.1930, -0.0296), (-0.1860, -0.0302), (-0.1800, -0.0332), (-0.1740, -0.0375),
    (-0.1640, -0.0390), (-0.1200, -0.0340), (-0.0700, -0.0312), (-0.0440, -0.0312), (-0.0405, -0.0350),
    (-0.0050, -0.0350), (0.0, -0.0325)]


@part(id="autopistol_frame", name="Strix AP-10 Stinger Frame", slot="receiver", base=BASE,
      props=dict(platform="AUTOPISTOL", boltTravel=0.035),
      desc="Select-fire machine-pistol frame with a rubber-panelled grip, fold-down front grip nub, "
           "dust-cover rail and a steel stock trunnion behind the tang.")
def autopistol_frame(b):
    HW = FRAME_W / 2
    # --- upper frame / dust cover / tang + stock trunnion
    up = b.profile("upper", UPPER_PTS, width=FRAME_W, bevel=0.0007, round=0.0040)
    b.cut(up, b.box("nose_ch", (0.03, 0.006, 0.006), (0, 0.0005, -0.0355), rot=(45, 0, 0), bevel=0))
    gr = []
    for sx in (1, -1):
        gr.append((stad_pts(0.030, 0.0022), 0.0016, (sx * HW, -0.0225, -0.0282), (0, 0, 0)))
        gr.append((stad_pts(0.060, 0.0012), 0.0014, (sx * HW, -0.090, -0.0165), (0, 0, 0)))
        gr.append((rrect_pts(0.0150, 0.0100, 0.0020), 0.0016, (sx * HW, -0.2040, -0.0215), (0, 0, 0)))
    b.cut(up, prisms(b, "dc_grooves", gr))
    # steel trunnion plate the stock bolts to
    b.loft("trunnion", [dict(y=-0.2165, w=0.0220, h=0.0170, z=-0.0210, r=0.0030),
                        dict(y=-0.2150, w=0.0232, h=0.0182, z=-0.0210, r=0.0034),
                        dict(y=-0.2120, w=0.0232, h=0.0182, z=-0.0210, r=0.0034)], mat='metal', bevel=0.0005,
           segs=4, interp=0)
    for sx in (1, -1):
        b.screw("tr_scr%d" % sx, (sx * (HW - 0.0010), -0.2040, -0.0215), axis='X' if sx > 0 else '-X', r=0.0024,
                height=0.0010, kind='hex')

    # --- grip: lofted along the raked axis
    gloc = (0, MAG[0], MAG[1])
    grip = b.loft("grip", [gsec(*k) for k in GRIP_KEYS], loc=gloc, rot=GRIP_ROT, mat='primary', segs=6, interp=4)
    b.cut(grip, b.box("magwell", (0.0228, 0.0350, 0.026), G3(GRIP_BOT, 0.0), rot=(-RAKE, 0, 0), bevel=0))
    # front-strap finger grooves
    fg = []
    for k in range(9):
        t = 0.046 + k * 0.0062
        fg.append(((0.0200, 0.0030, 0.0016), G3(t, grip_sec(t)['f'] + 0.0002), (-RAKE, 0, 0)))
    b.cut(grip, boxes(b, "fs_grooves", fg))
    # backstrap: separate layered panel wrapping the rear of the grip, grooved
    bk = []
    for (t, f, r, w, rf, rr) in GRIP_KEYS[1:]:
        tt = min(t, 0.1055)
        S = grip_sec(tt)
        bk.append(gsec(tt, S['r'] + 0.0120, S['r'] - 0.0010, S['w'] + 0.0014, 0.0008, S['rr'] + 0.0008))
    bs = b.loft("backstrap", bk, loc=gloc, rot=GRIP_ROT, mat='secondary', segs=6, interp=3)
    b.cut(bs, b.box("magwell2", (0.0228, 0.0350, 0.026), G3(GRIP_BOT, 0.0), rot=(-RAKE, 0, 0), bevel=0))
    b.cut(bs, boxes(b, "bs_grooves", [((0.040, 0.0013, 0.0016), G3(0.046 + k * 0.0055, -0.0312), (-RAKE, 0, 0))
                                      for k in range(10)]))
    b.cyl("bs_pin", 0.0014, 0.0336, G3(0.100, -0.0235), axis='X', mat='bare', segs=12)
    # checkered rubber side panels, each held by one screw
    pp = [G(0.0400, 0.0105), G(0.0480, 0.0150), G(0.1010, 0.0150), G(0.1010, -0.0165), G(0.0400, -0.0165)]
    panel = b.profile("grip_panel", fillet(pp, [0.003, 0.004, 0.005, 0.005, 0.005], 3), 0.0330, mat='rubber',
                      round=0.0030, bevel=0.0)
    cy, cz = G(0.072, -0.001)
    for sx in (1, -1):
        for ang in (-RAKE + 38, -RAKE - 38):       # one cut per direction: crossing cutters must not share a mesh
            a = math.radians(ang)
            ny, nz = -math.sin(a), math.cos(a)
            b.cut(panel, boxes(b, "checker", [((0.0018, 0.090, 0.0010), (sx * 0.0166, cy + ny * k * 0.0044, cz + nz * k * 0.0044),
                                               (ang, 0, 0)) for k in range(-9, 10)]))
    for sx in (1, -1):
        sy, sz = G(0.0720, -0.0010)
        b.cyl("gp_boss%d" % sx, 0.0040, 0.0012, (sx * 0.0162, sy, sz), axis='X', mat='rubber', segs=16, bevel=0.0003)
        b.screw("gp_scr%d" % sx, (sx * 0.0166, sy, sz), axis='X' if sx > 0 else '-X', r=0.0026, height=0.0009,
                kind='slot')
    # lanyard-free flared lip at the grip base
    lip = b.loft("grip_lip", [gsec(0.1025, 0.0226, -0.0293, 0.0306, 0.009, 0.012),
                              gsec(0.1060, 0.0240, -0.0300, 0.0322, 0.009, 0.012),
                              gsec(GRIP_BOT + 0.0010, 0.0244, -0.0302, 0.0326, 0.009, 0.012)], loc=gloc, rot=GRIP_ROT,
                 mat='primary', segs=6, interp=1, bevel=0.0005)
    b.cut(lip, b.box("magwell3", (0.0228, 0.0350, 0.026), G3(GRIP_BOT, 0.0), rot=(-RAKE, 0, 0), bevel=0))

    # --- trigger guard: squared, serrated front (the nub folds against it)
    guard = b.profile("guard", [
        (-0.0660, -0.0300), (-0.0665, -0.0510), (-0.0685, -0.0582), (-0.0730, -0.0615), (-0.1140, -0.0615),
        (-0.1220, -0.0585), (-0.1295, -0.0532), (-0.1310, -0.0450), (-0.1290, -0.0300)],
        width=0.0130, bevel=0.0006, round=0.0030)
    b.cut(guard, b.profile("tg_hole", [
        (-0.0710, -0.0310), (-0.0710, -0.0508), (-0.0744, -0.0566), (-0.1120, -0.0566), (-0.1172, -0.0535),
        (-0.1200, -0.0460), (-0.1197, -0.0310)], width=0.03, bevel=0))
    # --- trigger with safety blade
    b.profile("trigger", [
        (-0.0875, -0.0310), (-0.0882, -0.0370), (-0.0905, -0.0440), (-0.0938, -0.0500), (-0.0965, -0.0512),
        (-0.0972, -0.0490), (-0.0952, -0.0430), (-0.0939, -0.0360), (-0.0936, -0.0310)],
        width=0.0064, mat='metal', bevel=0.0003, round=0.0018)
    b.profile("trig_safety", [
        (-0.0890, -0.0375), (-0.0873, -0.0410), (-0.0891, -0.0472), (-0.0925, -0.0476), (-0.0908, -0.0410),
        (-0.0906, -0.0375)], width=0.0022, mat='accent', bevel=0.0003)

    # --- dust-cover picatinny section
    b.rail("rail", 0.031, (0, -0.037, DUST_BOT + 0.0005), rot=(0, 180, 0), mat='primary')

    # --- fold-down front grip nub (deployed), hinged ahead of the guard
    py, pz = NUB_PIN
    ears = b.profile("nub_ears", fillet([(py - 0.0095, -0.0300), (py + 0.0095, -0.0300), (py + 0.0085, pz - 0.0030),
                                         (py + 0.0040, pz - 0.0058), (py - 0.0040, pz - 0.0058), (py - 0.0085, pz - 0.0030)],
                                        [0, 0, 0.002, 0.003, 0.003, 0.002], 3), 0.0200, mat='primary', bevel=0.0005,
                     round=0.0020)
    b.cut(ears, b.box("ear_gap", (0.0122, 0.030, 0.0130), (0, py, pz - 0.0030), bevel=0))
    nub = b.loft("nub", [dict(y=-0.0040, w=0.0116, h=0.0110, z=0.0, r=0.0050),
                         dict(y=0.0050, w=0.0118, h=0.0130, z=0.0, r=0.0045),
                         dict(y=0.0120, w=0.0150, h=0.0160, z=0.0004, r=0.0060),
                         dict(y=0.0240, w=0.0162, h=0.0150, z=-0.0004, r=0.0066),
                         dict(y=0.0360, w=0.0166, h=0.0166, z=0.0006, r=0.0068),
                         dict(y=0.0420, w=0.0172, h=0.0180, z=0.0010, r=0.0070),
                         dict(y=0.0450, w=0.0150, h=0.0160, z=0.0010, r=0.0070)],
                 loc=(0, py, pz), rot=(-90, 0, 0), mat='secondary', segs=5, interp=3)
    # finger grooves around the nub + a latch slot on its rear
    rings = []
    for t in (0.0165, 0.0225, 0.0285, 0.0345):
        rings.append((0.0105, 0.0090, 0.0013, (0, py, pz - t), 'Z', (0, 0, 0)))
    for (ro, ri, ln, loc, ax, rot) in rings:
        c = b.tube("nub_grv", ro, ri, ln, loc, axis=ax, rot=rot, segs=20, bevel=0)
        b.cut(nub, c)
    b.cyl("nub_pin", 0.0019, 0.0206, (0, py, pz), axis='X', mat='bare', segs=12, bevel=0.0002)
    b.cyl("nub_detent", 0.0017, 0.0212, (0, py + 0.0062, pz + 0.0030), axis='X', mat='accent', segs=12, bevel=0.0003)

    # --- pins with raised bosses
    bosses, pins = [], []
    for (y, z) in ((-0.0730, -0.0215), (-0.0950, -0.0235), (-0.1900, -0.0205)):
        for sx in (1, -1):
            bosses.append((0.0031, 0.0020, (sx * (HW - 0.0004), y, z), 'X'))
        pins.append((0.0016, FRAME_W + 0.0020, (0, y, z), 'X'))
    cyls(b, "pin_bosses", bosses, mat='primary', segs=16, bevel=0.0004)
    cyls(b, "pins", pins, mat='bare', segs=12, bevel=0.0)

    # --- slide stop (left)
    b.profile("slide_stop", [
        (-0.1290, -0.0156), (-0.1065, -0.0156), (-0.1045, -0.0178), (-0.1085, -0.0222),
        (-0.1180, -0.0216), (-0.1240, -0.0188), (-0.1290, -0.0178)],
        width=0.0017, loc=(-HW - 0.0007, 0, 0), mat='metal', bevel=0.0002, round=0.0006)
    boxes(b, "ss_ribs", [((0.0007, 0.0008, 0.0040), (-HW - 0.0017, -0.1075 - k * 0.0022, -0.0192))
                         for k in range(4)], mat='metal', bevel=0.0002)
    # --- takedown tabs
    for sx in (1, -1):
        b.profile("takedown_%d" % sx, [(-0.0850, -0.0162), (-0.0758, -0.0162), (-0.0752, -0.0190), (-0.0772, -0.0207),
                                       (-0.0850, -0.0200)], width=0.0014, loc=(sx * (HW + 0.0005), 0, 0), mat='metal',
                  bevel=0.0002, round=0.0005)
        boxes(b, "td_ribs_%d" % sx, [((0.0005, 0.0007, 0.0030), (sx * (HW + 0.0013), -0.0835 + k * 0.0018, -0.0183))
                                     for k in range(4)], mat='metal')

    # --- fire selector (both sides): hub + lever pointing forward; S / 1 / A on the left
    sel = [(-0.1720, -0.0250), (-0.1590, -0.0243), (-0.1535, -0.0218), (-0.1590, -0.0193), (-0.1720, -0.0186)]
    for sx in (1, -1):
        b.cyl("sel_hub%d" % sx, 0.0050, 0.0024, (sx * (HW + 0.0010), -0.1680, -0.0218), axis='X', mat='metal',
              segs=16, bevel=0.0005)
        lv = b.profile("sel_lever%d" % sx, fillet(sel, 0.0012, 2), 0.0022, loc=(sx * (HW + 0.0030), 0, 0),
                       mat='metal', bevel=0.0004)
        b.cut(lv, boxes(b, "sel_serr%d" % sx, [((0.0010, 0.0009, 0.0080), (sx * (HW + 0.0041), -0.1570 - k * 0.0022, -0.0218))
                                               for k in range(3)]))
        b.cyl("sel_dot%d" % sx, 0.0010, 0.0008, (sx * HW, -0.1485, -0.0218), axis='X', mat='accent', segs=10, bevel=0)
    b.text("m_safe", "S", 0.0024, (-HW, -0.1500, -0.0172), side='left')
    b.text("m_semi", "1", 0.0024, (-HW, -0.1440, -0.0218), side='left')
    b.text("m_auto", "A", 0.0024, (-HW, -0.1500, -0.0268), side='left')

    # --- magazine release (left) with fence, pin end on the right
    mt, ms = 0.0180, 0.0140
    _, my, mz = G3(mt, ms)
    xs = max(grip_x(mt, ms), HW)
    b.tube("mr_fence", 0.0062, 0.0046, 0.0026, (-xs + 0.0002, my, mz), axis='X', mat='primary', segs=16, bevel=0.0)
    btn = b.cyl("mag_rel", 0.0042, 0.0042, (-xs - 0.0004, my, mz), axis='X', mat='metal', segs=16, bevel=0.0006)
    b.cut(btn, boxes(b, "mr_grv", [((0.0016, 0.0100, 0.0007), (-xs - 0.0025, my, mz + dz)) for dz in (-0.0018, 0.0, 0.0018)]))
    b.cyl("mag_rel_r", 0.0028, 0.0016, (xs, my, mz), axis='X', mat='metal', segs=16, bevel=0.0004)

    # --- markings
    xloft(b, "serial_plate", [dict(y=0.0, w=0.0200, h=0.0058, r=0.0012), dict(y=0.0009, w=0.0196, h=0.0054, r=0.0010)],
          (HW - 0.0004, -0.0240, -0.0205), side=1, mat='metal')
    b.text("serial", "SX10-33817", 0.0021, (HW + 0.0005, -0.0240, -0.0205), side='right')
    b.text("cal", "9.2x20", 0.0026, (-HW, -0.0240, -0.0205), side='left')
    b.text("model", "STRIX AP-10", 0.0027, (HW, -0.1130, -0.0270), side='right')

    # recoil spring assembly, mostly hidden in the slide
    b.cyl("guide_rod", 0.0029, 0.0760, (0, -0.0385, -0.0108), mat='bare', segs=14)
    b.tube("spring", 0.0044, 0.0030, 0.0640, (0, -0.0450, -0.0108), mat='metal', segs=14)
    # hidden striker block = anim_bolt (the slide itself is the moving part)
    b.box("striker_blk", (0.0060, 0.0120, 0.0030), (0, -0.166, -0.0095), mat='metal', node='anim_bolt')

    # --- sockets & fx
    b.socket("slide", (0, 0, 0), slot="slide", tags=["autopistol"], default="autopistol_slide_std")
    b.socket("barrel", (0, BREECH, 0), slot="barrel", tags=["autopistol"], default="autopistol_barrel_flush")
    b.socket("magazine", (0, MAG[0], MAG[1]), slot="magazine", tags=["autopistol"], rot=(-RAKE, 0, 0),
             default="autopistol_mag_33")
    b.socket("stock", STOCK_P, slot="stock", tags=["autopistol"], default="autopistol_stock_wire")
    b.socket("accessory", (0, -0.0110, DUST_BOT - 0.0090), slot="accessory", tags=["pistol_rail"],
             rot=(0, 180, 0), default=None)
    b.fx("eject", (0.0140, PORT_Y, 0.009))
    b.fx("sight", (0, (REAR_SIGHT_Y - 0.008) / 2, SIGHT_Z))
    b.fx("hand_r", G3(0.066, -0.003), rot=(-RAKE, 0, 0))
    b.fx("hand_l", (0, py, pz - 0.024))


# ============================================================================ SLIDES
def _slide(b, ported=False, optic_default=None, mark="STRIX AP-10"):
    F, R, W, T, B = 0.0, SLIDE_REAR, SLIDE_W, SLIDE_TOP, SLIDE_BOT
    L = F - R
    mid = (F + R) / 2
    body = b.profile("slide", [
        (F, 0.0085), (F - 0.0060, T), (R + 0.0016, T), (R, 0.0116), (R + 0.0010, B),
        (F - 0.0060, B), (F, -0.0100)], width=W, mat='metal', bevel=0.0005)
    ch = []
    for sx in (1, -1):
        ch.append(((0.0070, L + 0.02, 0.0070), (sx * W / 2, mid, T), (0, 45, 0)))
        ch.append(((0.0030, L + 0.02, 0.0030), (sx * W / 2, mid, B), (0, 45, 0)))
    b.cut(body, boxes(b, "chamf", ch))
    ang = math.degrees(math.atan2(0.0018, 0.016))
    tp = []
    for sx in (1, -1):
        n = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        px = W / 2 - 0.0018
        tp.append(((0.010, 0.040, 0.040), (sx * (px + n[0] * 0.005), F + n[1] * 0.005, 0), (0, 0, sx * ang)))
    b.cut(body, boxes(b, "nose_taper", tp))
    b.cut(body, boxes(b, "low_step", [((0.0024, L - 0.026, 0.0034), (sx * (W / 2 + 0.0006), mid - 0.004, B + 0.0028))
                                      for sx in (1, -1)]))
    # bore channel, barrel hood pocket, guide rod hole
    b.cut(body, b.cyl("chan", 0.0068, 0.082, (0, -0.040, 0), segs=24, bevel=0))
    b.cut(body, b.box("hood_chan", (0.0176, 0.0440, 0.0198), (0, PORT_Y - 0.002, -0.0001), bevel=0))
    b.cut(body, b.cyl("rod_hole", 0.0034, 0.020, (0, F - 0.008, -0.0108), segs=16, bevel=0))
    # ejection port with stepped rim
    b.cut(body, b.box("port", (0.0220, 0.0320, 0.0200), (0.00525, PORT_Y, 0.0115), bevel=0))
    b.cut(body, b.box("port_flare_s", (0.0030, 0.0350, 0.0215), (W / 2 + 0.0008, PORT_Y, 0.0105), bevel=0))
    b.cut(body, b.box("port_flare_t", (0.0250, 0.0350, 0.0030), (0.0060, PORT_Y, T + 0.0008), bevel=0))
    # cocking serrations: rear always, front on the standard slide only
    ser = []
    SER = [(0.0082, 0.0009), (-0.0082, 0.0009), (-0.0082, -0.0009), (0.0082, -0.0009)]
    for sx in (1, -1):
        for k in range(7):
            ser.append((SER, 0.0026, (sx * W / 2, R + 0.0062 + k * 0.0040, -0.0016), (80, 0, 0)))
        if not ported:
            for k in range(4):
                ser.append((SER, 0.0026, (sx * W / 2, F - 0.0200 - k * 0.0040, -0.0016), (80, 0, 0)))
    b.cut(body, prisms(b, "serr", ser))
    # optic cut
    b.cut(body, prisms(b, "optic_cut", [(rrect_pts(0.0440, 0.0205, 0.0030), 0.0080, (0, OPTIC_Y, OPTIC_Z + 0.0040), (0, 90, 0))]))
    b.cut(body, cyls(b, "optic_holes", [(0.0013, 0.006, (0, OPTIC_Y + dy, OPTIC_Z), 'Z') for dy in (-0.012, 0.012)] +
                     [(0.0016, 0.003, (sx * 0.0065, OPTIC_Y + dy, OPTIC_Z), 'Z') for sx in (1, -1) for dy in (-0.017, 0.017)], segs=8))
    if ported:
        # compensator: three top ports over the muzzle end + a V of chamfer ports, long lightening windows in the flanks
        b.cut(body, prisms(b, "top_ports", [(stad_pts(0.0100, 0.0050), 0.014, (0, yc, 0.0105), (0, 90, 90))
                                            for yc in (-0.0120, -0.0205, -0.0290)]))
        for sx in (1, -1):
            b.cut(body, prisms(b, "v_ports%d" % sx, [(stad_pts(0.0050, 0.0030, 4), 0.012, (sx * 0.0108, yc, 0.0112), (0, -45 * sx, 0))
                                                     for yc in (-0.0120, -0.0205, -0.0290)]))
            b.cut(body, prisms(b, "windows%d" % sx, [(rrect_pts(0.0300, 0.0062, 0.0022, 3), 0.008, (sx * 0.0110, -0.0560, 0.0010), (0, 0, 0))]))
        b.cut(body, prisms(b, "top_window", [(stad_pts(0.0240, 0.0062), 0.014, (0, -0.0540, 0.0105), (0, 90, 0))]))
    else:
        # anti-glare ribs along the top flat
        b.cut(body, boxes(b, "glare", [((0.0118, 0.0011, 0.0010), (0, -0.0660 + k * 0.0056, T)) for k in range(8)]))
    # extractor + loaded-chamber flag
    b.profile("extractor", [(-0.1220, 0.0028), (-0.1090, 0.0028), (-0.1086, 0.0062), (-0.1160, 0.0066),
                            (-0.1220, 0.0060)], width=0.0014, loc=(W / 2 + 0.0002, 0, 0), mat='bare',
              bevel=0.0002, round=0.0005)
    b.box("lci", (0.0008, 0.0030, 0.0016), (W / 2 + 0.0009, -0.1110, 0.0045), mat='accent', bevel=0.0002)
    # rear cover plate + striker indicator
    b.loft("rear_plate", [dict(y=R - 0.0010, w=0.0158, h=0.0172, z=-0.0018, r=0.0022),
                          dict(y=R + 0.0006, w=0.0166, h=0.0180, z=-0.0018, r=0.0025)],
           mat='secondary', segs=4, interp=1)
    b.cyl("striker", 0.0016, 0.0016, (0, R - 0.0008, -0.0005), mat='accent', segs=12)
    # rear sight
    ry = REAR_SIGHT_Y
    rs = b.profile("rear_sight", [(ry - 0.0060, T - 0.0008), (ry + 0.0060, T - 0.0008), (ry + 0.0057, 0.0195),
                                  (ry + 0.0047, 0.0203), (ry - 0.0060, 0.0203)], width=0.0176, mat='metal',
                   bevel=0.0002, round=0.0016)
    b.cut(rs, prisms(b, "notch", [(stad_pts(0.010, 0.0032), 0.020, (0, ry, 0.0225), (90, 0, 90))]))
    cyls(b, "rs_dots", [(0.0008, 0.0008, (sx * 0.0048, ry - 0.0062, 0.0177), 'Y') for sx in (1, -1)], mat='bare', segs=10)
    # front sight
    fy = F - 0.0085
    b.profile("front_sight", [(fy + 0.0045, T - 0.0008), (fy - 0.0045, T - 0.0008), (fy - 0.0035, 0.0200),
                              (fy + 0.0025, 0.0200)], width=0.0036, mat='metal', bevel=0.0002, round=0.0010)
    b.cyl("fs_dot", 0.0009, 0.0008, (0, fy - 0.0037, 0.0183), mat='accent', segs=10)
    # markings
    b.text("mark", mark, 0.0030, (-W / 2, -0.1000 if not ported else -0.0900, -0.0040), side='left')
    b.text("cal", "9.2x20", 0.0026, (W / 2, -0.1420, -0.0040), side='right')
    b.socket("optic", (0, OPTIC_Y, OPTIC_Z), slot="optic", tags=["micro"], default=optic_default)
    b.fx("sight", (0, (REAR_SIGHT_Y + fy + 0.0005) / 2, SIGHT_Z))


SLIDE_PROPS = dict(reciprocates=True, travel=0.035)


@part(id="autopistol_slide_std", name="AP-10 Service Slide", slot="slide", fits=["autopistol"], props=SLIDE_PROPS,
      desc="Full-weight optic-cut slide with front and rear serrations and steel three-dot irons.")
def autopistol_slide_std(b):
    _slide(b, optic_default="opt_micro_dot")


@part(id="autopistol_slide_ported", name="AP-10 Ported Comp Slide", slot="slide", fits=["autopistol"],
      props=SLIDE_PROPS, mods=dict(recoil=-0.10, fireRate=0.06, spread=0.07, loudness=0.08, range=-0.03),
      desc="Skeletonised slide with compensator ports over the muzzle: flatter and faster-cycling, but louder and looser.")
def autopistol_slide_ported(b):
    _slide(b, ported=True, mark="AP-10 C")


# ============================================================================ BARRELS
def _barrel_base(b, tube_end):
    hood = b.loft("hood", [dict(y=0.0, w=0.0158, h=0.0152, z=0.0012, r=0.0018),
                           dict(y=0.0290, w=0.0158, h=0.0152, z=0.0012, r=0.0018),
                           dict(y=0.0320, w=0.0150, h=0.0144, z=0.0012, r=0.0016)], mat='bare', segs=3, interp=1)
    b.cut(hood, b.cyl("chamber", 0.0050, 0.008, (0, 0.0, 0), segs=16, bevel=0))
    b.cut(hood, b.box("ramp", (0.0060, 0.008, 0.008), (0, 0.0005, -0.0050), rot=(-35, 0, 0), bevel=0))
    b.cut(hood, prisms(b, "lci_notch", [(stad_pts(0.0050, 0.0014), 0.002, (0, 0.0040, 0.0088), (0, 90, 0))]))
    b.profile("lug", [(0.0040, -0.0060), (0.0320, -0.0060), (0.0370, -0.0095), (0.0320, -0.0160), (0.0160, -0.0160),
                      (0.0070, -0.0110)], width=0.0090, mat='metal', bevel=0.0003, round=0.0015)
    b.cyl("lug_pin", 0.0018, 0.0094, (0, 0.0255, -0.0125), axis='X', mat='bare', segs=12)
    b.lathe("tube", [(0.0310, 0.0066), (0.0320, 0.0066), (0.0326, 0.0061), (tube_end, 0.0059)], mat='metal', segs=24)


@part(id="autopistol_barrel_flush", name="AP-10 Flush Barrel", slot="barrel", fits=["autopistol"],
      desc="112 mm service barrel that ends flush with the slide.")
def autopistol_barrel_flush(b):
    L = -BREECH
    _barrel_base(b, L - 0.0015)
    crown = b.lathe("crown", [(L - 0.0016, 0.0059), (L - 0.0005, 0.0059), (L, 0.0054)], mat='metal', segs=24)
    b.cut(crown, b.lathe("bore", [(L - 0.006, 0.0045), (L - 0.0006, 0.0045), (L + 0.001, 0.0052)], segs=16))
    b.fx("muzzle", (0, L, 0))


@part(id="autopistol_barrel_threaded", name="AP-10 Threaded Barrel", slot="barrel", fits=["autopistol"],
      mods=dict(range=0.04, velocity=0.02, mobility=-0.02, adsTime=0.02),
      desc="Extended barrel with a 13.5 mm threaded tip for muzzle devices, shipped with a knurled protector.")
def autopistol_barrel_threaded(b):
    L0 = -BREECH
    L = L0 + 0.015
    _barrel_base(b, L0 + 0.001)
    pts = []
    y = L0 + 0.001
    while y < L0 + 0.0042:
        pts += [(y, 0.0056), (y + 0.0004, 0.0062)]
        y += 0.0008
    b.lathe("threads", [(L0 + 0.0005, 0.0058)] + pts, mat='bare', segs=20)
    prot = [(L0 + 0.0042, 0.0063), (L0 + 0.0048, 0.00675)]
    y = L0 + 0.0055
    while y < L - 0.004:
        prot += [(y, 0.00675), (y + 0.0004, 0.0063), (y + 0.0008, 0.00675)]
        y += 0.0012
    prot += [(L - 0.0018, 0.00675), (L - 0.0006, 0.0066), (L, 0.0059)]
    pr = b.lathe("protector", prot, mat='metal', segs=24)
    b.cut(pr, b.cyl("bore", 0.0045, 0.010, (0, L, 0), segs=16, bevel=0))
    b.cut(pr, boxes(b, "flats", [((0.004, 0.0040, 0.020), (sx * 0.0081, L - 0.0026, 0)) for sx in (1, -1)]))
    b.socket("muzzle", (0, L, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, L, 0))


@part(id="autopistol_barrel_long", name="AP-10 Long Ported Barrel", slot="barrel", fits=["autopistol"],
      mods=dict(range=0.12, velocity=0.07, recoil=-0.12, loudness=0.12, adsTime=0.07, mobility=-0.04),
      desc="+46 mm heavy barrel with twin rows of gas ports ahead of the slide: more reach and less climb, "
           "louder and nose-heavy.")
def autopistol_barrel_long(b):
    L0 = -BREECH
    L = L0 + 0.046
    RH = 0.0082
    _barrel_base(b, L0 + 0.003)
    hv = b.lathe("heavy", [(L0 + 0.0012, 0.0060), (L0 + 0.0040, RH), (L0 + 0.0300, RH), (L0 + 0.0318, 0.0074),
                           (L0 + 0.0345, 0.0074), (L0 + 0.0355, 0.00675), (L - 0.0008, 0.00675), (L, 0.0060)],
                 mat='metal', segs=32)
    b.cut(hv, b.cyl("bore", 0.0045, 0.060, (0, L - 0.028, 0), segs=16, bevel=0))
    for sx in (1, -1):
        a = math.radians(34.0)
        b.cut(hv, prisms(b, "ports%d" % sx, [(stad_pts(0.0050, 0.0026, 4), 0.007,
                                             (sx * RH * math.sin(a), L0 + 0.0080 + k * 0.0064, RH * math.cos(a)),
                                             (0, 90 - sx * 34.0, 0)) for k in range(4)]))
        b.cut(hv, boxes(b, "flat%d" % sx, [((0.004, 0.0240, 0.0070), (sx * (RH + 0.0012), L0 + 0.0170, -0.0010))]))
    # thread rings on the tip
    b.lathe("thr_rings", [(L - 0.0090 + k * 0.0016 + d, r) for k in range(5) for (d, r) in ((0.0, 0.00676), (0.0004, 0.0070), (0.0008, 0.0070), (0.0012, 0.00676))],
            mat='bare', segs=24)
    b.screw("set_screw", (0, L0 + 0.0170, -RH + 0.0002), axis='-Z', r=0.0018, height=0.0010, kind='hex')
    b.socket("muzzle", (0, L, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, L, 0))


# ============================================================================ STOCKS
def _stock_block(b, mat='metal'):
    """Block that bolts onto the frame's trunnion plate (22 x 17 mm interface)."""
    blk = b.loft("block", [dict(y=-0.0200, w=0.0200, h=0.0160, z=0.0, r=0.0040),
                           dict(y=-0.0150, w=0.0228, h=0.0180, z=0.0, r=0.0036),
                           dict(y=-0.0010, w=0.0232, h=0.0182, z=0.0, r=0.0034),
                           dict(y=0.0, w=0.0222, h=0.0172, z=0.0, r=0.0030)], mat=mat, bevel=0.0005, segs=4, interp=1)
    return blk


@part(id="autopistol_stock_wire", name="AP-10 Folding Wire Stub", slot="stock", fits=["autopistol"],
      mods=dict(recoil=-0.16, spread=-0.10, adsTime=0.06, mobility=-0.04),
      desc="Side-folding steel wire stub with a rubber-sleeved butt, shown open: tames bursts, slower to bring up.")
def autopistol_stock_wire(b):
    blk = _stock_block(b)
    # hinge knuckle on the right side, vertical pin, latch button on the left
    b.cyl("knuckle", 0.0052, 0.0200, (0.0118, -0.0105, 0.0), axis='Z', mat='metal', segs=16, bevel=0.0006)
    b.cyl("hinge_pin", 0.0022, 0.0230, (0.0118, -0.0105, 0.0), axis='Z', mat='bare', segs=12, bevel=0.0003)
    b.tube("latch_fence", 0.0052, 0.0038, 0.0020, (-0.0118, -0.0100, 0.0), axis='X', mat='metal', segs=16)
    b.cyl("latch_btn", 0.0034, 0.0034, (-0.0124, -0.0100, 0.0), axis='X', mat='accent', segs=14, bevel=0.0005)
    b.cut(blk, boxes(b, "blk_grv", [((0.030, 0.0012, 0.0012), (0, -0.0140, sz * 0.0090)) for sz in (1, -1)]))
    # spine rod + open triangular shoulder loop in bent 8 mm wire
    Z0 = -0.0010
    wire(b, "spine", [(-0.0170, Z0), (-0.0640, Z0)], 0.0040, closed=False, segs=12)
    b.cyl("ferrule", 0.0056, 0.0090, (0, -0.0215, Z0), axis='Y', mat='metal', segs=16, bevel=0.0006)
    tri = fillet([(-0.0560, Z0), (-0.1560, Z0 + 0.0040), (-0.1500, -0.0840)], [0.004, 0.010, 0.012], 5)
    wire(b, "loop", tri, 0.0040, closed=True, segs=12)
    # rubber butt sleeve on the upright, ribbed
    tilt = math.degrees(math.atan2(0.0056, 0.0870))
    c = (0, -0.1532, -0.0400)
    pad = b.loft("butt_pad", [dict(y=-0.0300, w=0.0150, h=0.0120, r=0.0060),
                              dict(y=-0.0240, w=0.0200, h=0.0140, r=0.0065),
                              dict(y=0.0000, w=0.0215, h=0.0145, r=0.0068),
                              dict(y=0.0240, w=0.0200, h=0.0140, r=0.0065),
                              dict(y=0.0300, w=0.0150, h=0.0120, r=0.0060)],
                 loc=c, rot=(90 - tilt, 0, 0), mat='rubber', segs=5, interp=2)
    b.cut(pad, boxes(b, "pad_grv", [((0.030, 0.0030, 0.0011), (0, -0.1608 + k * 0.0056 * 0.064, -0.0400 + k * 0.0056), (-tilt, 0, 0))
                                    for k in range(-4, 5)]))
    # gusset plate tying the spine into the loop
    gus = b.profile("gusset", fillet([(-0.0520, Z0 + 0.0030), (-0.0800, Z0 + 0.0034), (-0.0760, Z0 - 0.0200), (-0.0640, Z0 - 0.0120)],
                                     [0.002, 0.003, 0.004, 0.004], 3), 0.0050, mat='metal', bevel=0.0004, round=0.0012)
    b.cut(gus, cyls(b, "gus_hole", [(0.0028, 0.02, (0, -0.0715, Z0 - 0.0090), 'X')], segs=12))
    b.screw("top_scr", (0, -0.0090, 0.0090), axis='Z', r=0.0022, height=0.0009, kind='hex')


@part(id="autopistol_stock_cap", name="AP-10 End Cap", slot="stock", fits=["autopistol"],
      mods=dict(mobility=0.03, adsTime=-0.03, recoil=0.05, spread=0.04),
      desc="Stockless trunnion cap with a steel lanyard loop: lightest and quickest, nothing to brace against.")
def autopistol_stock_cap(b):
    cap = b.loft("cap", [dict(y=-0.0125, w=0.0150, h=0.0110, z=0.0006, r=0.0050),
                         dict(y=-0.0095, w=0.0212, h=0.0162, z=0.0002, r=0.0056),
                         dict(y=-0.0040, w=0.0234, h=0.0184, z=0.0, r=0.0040),
                         dict(y=-0.0008, w=0.0234, h=0.0184, z=0.0, r=0.0034),
                         dict(y=0.0, w=0.0224, h=0.0174, z=0.0, r=0.0030)], mat='secondary', bevel=0.0, segs=5, interp=2)
    b.cut(cap, boxes(b, "cap_grv", [((0.0012, 0.0012, 0.030), (sx * 0.0050, -0.0128, 0)) for sx in (1, 0, -1)] +
                     [((0.030, 0.0010, 0.0010), (0, -0.0052, sz * 0.0092)) for sz in (1, -1)]))
    b.screw("cap_scr", (0, -0.0122, 0.0005), axis='-Y', r=0.0028, height=0.0010, kind='slot')
    # lanyard loop: steel staple under the cap with a free ring
    b.loft("loop_boss", [dict(y=-0.0105, w=0.0070, h=0.0060, z=-0.0100, r=0.0020),
                         dict(y=-0.0035, w=0.0070, h=0.0060, z=-0.0100, r=0.0020)], mat='metal', bevel=0.0004,
           segs=3, interp=0)
    b.tube("staple", 0.0056, 0.0034, 0.0040, (0, -0.0070, -0.0138), axis='X', mat='metal', segs=20)
    b.tube("ring", 0.0092, 0.0074, 0.0020, (0, -0.0082, -0.0238), axis='X', rot=(0, 0, 14), mat='bare', segs=28)


# ============================================================================ MAGAZINES
MAG_ROT = (-90.0, 0, 0)      # loft stations run down local -Z; section z offset = forward (local +Y)
MAG_TOP_IN = GRIP_BOT + 0.0005


def _round(b, i, x, z):
    node = "round_%d" % i
    b.lathe("case%d" % i, [(-0.0155, 0.00475), (-0.0153, 0.00495), (-0.0147, 0.00495), (-0.0145, 0.0044),
                           (-0.0141, 0.0049), (0.0040, 0.00480)], loc=(x, 0, z), mat='brass', segs=14, node=node)
    b.lathe("bullet%d" % i, [(0.0039, 0.00452), (0.0078, 0.00445), (0.0108, 0.0034), (0.0126, 0.0016),
                             (0.0130, 0.0004)], loc=(x, 0, z), mat='copper', segs=14, node=node)


def _mag_body(b, L, holes, stick=False):
    """Steel double-stack tube from the feed lips (z=0) down to z=-L, local +Y = forward."""
    secs = [dict(y=0.0095, w=0.0192, h=0.0312, z=-0.0004, rt=0.0065, rb=0.0024),
            dict(y=0.0180, w=0.0220, h=0.0330, z=0.0, rt=0.0080, rb=0.0030),
            dict(y=0.0260, w=0.0220, h=0.0330, z=0.0, rt=0.0080, rb=0.0030),
            dict(y=L, w=0.0220, h=0.0330, z=0.0, rt=0.0080, rb=0.0030)]
    body = b.loft("mag_body", secs, rot=MAG_ROT, mat="metal", segs=5, interp=2)
    hl, br = [], []
    for k in range(holes):
        z = -0.028 - k * 0.0136
        for sx in (1, -1):
            hl.append((0.0017, 0.0060, (sx * 0.0110, -0.0118, z), 'X'))
        br.append((0.0016, 0.0172, (0, -0.0118, z), 'X'))
    cuts = [(stad_pts(L - 0.036, 0.0026), 0.0016, (sx * 0.0110, 0.0040, -(L + 0.024) / 2), (90, 0, 0)) for sx in (1, -1)]
    b.cut(body, prisms(b, "ribs", cuts))
    if hl:
        b.cut(body, cyls(b, "witness", hl, segs=10))
        cyls(b, "witness_brass", br, mat='brass', segs=10)
    b.box("spine", (0.0070, 0.0018, L - 0.018), (0, 0.0168, -(L + 0.016) / 2), mat='metal', bevel=0.0006)
    if stick:   # raised stiffening ribs + numbered index band on the exposed tube
        for sx in (1, -1):
            for yy in (-0.0045, 0.0115):
                b.loft("stiff_%d_%d" % (sx, int(yy * 1e4)), [dict(y=MAG_TOP_IN + 0.012, w=0.0012, h=0.0030, r=0.0006),
                                                              dict(y=L - 0.012, w=0.0012, h=0.0030, r=0.0006)],
                       loc=(sx * 0.0112, yy, 0), rot=MAG_ROT, mat='metal', segs=3, interp=1)
    for sx in (1, -1):
        b.profile("lip%d" % sx, [(-0.0150, -0.0102), (0.0098, -0.0102), (0.0098, -0.0062), (0.0040, -0.0012),
                                 (-0.0150, -0.0012)], width=0.0018, loc=(sx * 0.0100, 0, 0), mat='metal',
                  bevel=0.0002, round=0.0006)
    b.box("follower_tab", (0.0040, 0.0060, 0.0020), (0, 0.0130, -0.0110), mat='accent', bevel=0.0004)
    _round(b, 0, 0.0042, -0.0042)
    _round(b, 1, -0.0045, -0.0088)


def _baseplate(b, L, y0=-0.0185, y1=0.0185, w=0.0245, h=0.0056):
    bp = b.loft("baseplate", [dict(y=y0, w=w, h=h, z=-L - h / 2 + 0.0006, r=0.0016),
                              dict(y=y1 - 0.004, w=w, h=h + 0.0002, z=-L - h / 2 + 0.0005, r=0.0018),
                              dict(y=y1 + 0.0022, w=w - 0.0016, h=h + 0.0012, z=-L - h / 2 - 0.0002, rt=0.0010, rb=0.0030)],
                mat='secondary', segs=4, interp=3)
    b.cut(bp, prisms(b, "bp_grips", [(stad_pts(0.0050, 0.0014), 0.006, (0, y1 + 0.0022, -L - 0.0012 - k * 0.0018), (0, 0, 90))
                                     for k in range(3)] +
                     [(stad_pts((y1 - y0) * 0.55, 0.0018), 0.0012, (sx * w / 2, (y0 + y1) / 2 - 0.002, -L - h / 2 + 0.0004), (0, 0, 0))
                      for sx in (1, -1)]))
    b.cyl("bp_button", 0.0026, 0.0012, (0, y0 + 0.008, -L - h + 0.0006), axis='Z', mat='metal', segs=16, bevel=0.0003)


@part(id="autopistol_mag_20", name="AP-10 20rd Magazine", slot="magazine", fits=["autopistol"],
      props=dict(magSize=20, reloadTime=1.55, visibleRounds=2),
      desc="Near-flush 20-round magazine with a grip-matching finger bumper: handy, but empties in just over a second.")
def autopistol_mag_20(b):
    L = MAG_TOP_IN + 0.0140
    _mag_body(b, L, 6)
    S = grip_sec(GRIP_BOT)
    f, r, w = S['f'] + 0.0014, S['r'] - 0.0012, S['w'] + 0.0022
    top = MAG_TOP_IN + 0.0006
    bump = b.loft("bumper", [gsec(top, f, r, w, 0.009, 0.012), gsec(top + 0.0040, f + 0.0006, r - 0.0002, w + 0.0002, 0.009, 0.012),
                             gsec(L - 0.0010, f + 0.0030, r, w - 0.0004, 0.009, 0.012),
                             gsec(L + 0.0045, f + 0.0052, r + 0.0006, w - 0.0014, 0.008, 0.011),
                             gsec(L + 0.0065, f + 0.0040, r + 0.0020, w - 0.0040, 0.007, 0.009)],
                  rot=MAG_ROT, mat='secondary', segs=6, interp=2)
    b.cut(bump, prisms(b, "bump_grv", [(stad_pts(0.030, 0.0018), 0.0020, (sx * (w / 2), -0.004, -top - 0.0050 - k * 0.0045), (0, 0, 0))
                                       for k in range(3) for sx in (1, -1)]))
    b.cyl("bp_button", 0.0026, 0.0012, (0, -0.010, -L - 0.0066), axis='Z', mat='metal', segs=16, bevel=0.0003)
    b.text("cap", "20", 0.0030, (w / 2 - 0.0002, 0.0150, -L + 0.0010), side='right')


@part(id="autopistol_mag_33", name="AP-10 33rd Stick Magazine", slot="magazine", fits=["autopistol"],
      props=dict(magSize=33, reloadTime=1.95, visibleRounds=2), mods=dict(adsTime=0.08, mobility=-0.05, recoil=-0.02),
      desc="Long 33-round stick that hangs well below the grip: two seconds of fire, clumsy to holster and reload.")
def autopistol_mag_33(b):
    L = MAG_TOP_IN + 0.0920
    _mag_body(b, L, 12, stick=True)
    # short polymer collar where the stick leaves the grip
    S = grip_sec(GRIP_BOT)
    f, r, w = S['f'], S['r'], S['w']
    top = MAG_TOP_IN + 0.0006
    b.loft("collar", [gsec(top, f + 0.0010, r - 0.0010, w + 0.0018, 0.009, 0.012),
                      gsec(top + 0.0050, f + 0.0008, r - 0.0008, w + 0.0014, 0.009, 0.012),
                      gsec(top + 0.0120, f - 0.0010, r + 0.0030, w - 0.0030, 0.009, 0.010),
                      gsec(top + 0.0170, 0.0180, -0.0180, 0.0240, 0.008, 0.004)], rot=MAG_ROT, mat='secondary', segs=6,
           interp=1)
    _baseplate(b, L, y0=-0.0195, y1=0.0195, w=0.0255, h=0.0066)
