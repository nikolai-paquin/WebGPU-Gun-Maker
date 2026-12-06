"""Pistol platform (group `pistol`): striker-fired polymer-frame 9 mm duty pistol (v2 remodel).

Layout (frame space, metres): bore axis on z = 0, frame/slide front face at y = 0.
  slide   origin = frame origin (socket `slide` at 0,0,0); std slide spans y in [-0.184, 0], z in [-0.015, +0.0135]
  barrel  origin = breech face at y = -0.102 (socket `barrel`), std barrel ends flush at y = 0
  mag     origin = feed lips at (y=-0.120, z=-0.016), canted 18 deg back to match the grip
  rail    under the dust cover, base z = -0.030, top surface z = -0.0395, y in [-0.046, -0.006]

Grip space: t = distance down the grip axis from the mag feed lips, s = offset forward of that axis.
The magazine's local frame is exactly grip space (local y = s, local -z = t).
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
GRIP_ROT = (-108.0, 0, 0)                   # rotates a loft's +Y onto the grip axis (local z -> s)
BREECH = -0.102
SLIDE_TOP, SLIDE_BOT, SLIDE_W, SLIDE_REAR = 0.0135, -0.015, 0.0255, -0.184
FRAME_TOP, DUST_BOT = -0.0105, -0.030
FRAME_W = 0.0235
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


def stad_pts(length, width, segs=6):
    """Rounded-end slot outline in (a, c): a = long axis, c = width axis."""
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
    """Rounded rectangle outline in (a, c)."""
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
    c -> local Z, extruded along local X (so a side-face slot needs rot=(0,0,0); a top slot rot=(0,90,0))."""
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


def studs(b, name, pts, half=0.0010, top=0.00035, h=0.0006, mat='primary'):
    """Diamond stipple pyramids. pts: (centre, normal, u) with u a tangent along the surface."""
    bm = bmesh.new()
    for c, n, u in pts:
        c, n, u = Vector(c), Vector(n).normalized(), Vector(u).normalized()
        v = n.cross(u)
        c = c - n * 0.00022
        bv = [bm.verts.new(c + d * half) for d in (u, v, -u, -v)]
        tv = [bm.verts.new(c + n * h + d * top) for d in (u, v, -u, -v)]
        bm.faces.new(bv[::-1])
        bm.faces.new(tv)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((bv[i], bv[j], tv[j], tv[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, None)


def _cr(p0, p1, p2, p3, t):
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


# ---------------------------------------------------------------------------- grip shape (shared by frame + sleeves)
# (t, front s, rear s, width, front radius, rear radius)
GRIP_KEYS = [
    (0.008, 0.0120, -0.0255, 0.0222, 0.004, 0.008),
    (0.020, 0.0172, -0.0282, 0.0230, 0.006, 0.010),
    (0.032, 0.0180, -0.0290, 0.0284, 0.008, 0.012),
    (0.050, 0.0226, -0.0297, 0.0312, 0.009, 0.013),
    (0.072, 0.0205, -0.0300, 0.0314, 0.009, 0.013),
    (0.092, 0.0213, -0.0292, 0.0300, 0.009, 0.012),
    (0.106, 0.0222, -0.0282, 0.0292, 0.009, 0.012),
]


def gsec(t, f, r, w, rf, rr):
    return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rb=rr)


def grip_sec(t, keys=GRIP_KEYS):
    """Cross-section of the grip at t, interpolated the same way b.loft does."""
    ks = keys
    i = 0
    while i < len(ks) - 2 and t > ks[i + 1][0]:
        i += 1
    k0, k1, k2, k3 = ks[max(0, i - 1)], ks[i], ks[i + 1], ks[min(len(ks) - 1, i + 2)]
    u = max(0.0, min(1.0, (t - k1[0]) / (k2[0] - k1[0])))
    v = [_cr(k0[j], k1[j], k2[j], k3[j], u) for j in range(1, 6)]
    return dict(f=v[0], r=v[1], w=v[2], rf=v[3], rr=v[4])


def grip_pt(t, p):
    """Point on the right half of the grip perimeter at t; p = arc length from the front centre.
    Returns (x, s, nx, ns) or None past the rear centre."""
    S = grip_sec(t)
    f, r, w2 = S['f'], S['r'], S['w'] / 2
    h2 = (f - r) / 2
    rf, rr = min(S['rf'], w2, h2), min(S['rr'], w2, h2)
    seg = w2 - rf
    if p <= seg:
        return (p, f, 0.0, 1.0)
    p -= seg
    if p <= rf * math.pi / 2:
        a = p / rf
        return (w2 - rf + rf * math.sin(a), f - rf + rf * math.cos(a), math.sin(a), math.cos(a))
    p -= rf * math.pi / 2
    side = (f - rf) - (r + rr)
    if p <= side:
        return (w2, f - rf - p, 1.0, 0.0)
    p -= side
    if p <= rr * math.pi / 2:
        a = p / rr
        return (w2 - rr + rr * math.cos(a), r + rr - rr * math.sin(a), math.cos(a), -math.sin(a))
    return None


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


def gvec(nx, ns):
    """Grip-space normal (x, s) to a world vector."""
    return (nx, ns * NRM[0], ns * NRM[1])


GU = (0.0, DIR[0], DIR[1])      # world tangent down the grip


# ============================================================================ FRAME
BASE = dict(damage=28, fireRate=420, recoil=1.4, spread=1.8, adsTime=0.14, mobility=1.10, range=20,
            velocity=360, loudness=1.0, modes=["semi"], caliber="9mm")

UPPER_PTS = [
    (0.0, FRAME_TOP), (-0.176, FRAME_TOP), (-0.181, -0.0128), (-0.1885, -0.0168), (-0.1895, -0.0200),
    (-0.1858, -0.0234), (-0.1765, -0.0263), (-0.1665, -0.0295), (-0.1585, -0.0340), (-0.1500, -0.0362),
    (-0.1050, -0.0322), (-0.0600, -0.0300), (-0.0520, -0.0302), (-0.0470, -0.0340), (-0.0050, -0.0340),
    (0.0, -0.0315)]


def _frame(b, tac=False):
    # --- upper frame / dust cover: pillowed sides, beavertail, nose chamfer
    up = b.profile("upper", UPPER_PTS, width=FRAME_W, bevel=0.0007, round=0.0040)
    b.cut(up, b.box("nose_ch", (0.03, 0.006, 0.006), (0, 0.0005, -0.0345), rot=(45, 0, 0), bevel=0))
    # dust-cover index grooves + slide-rail relief line just under the slide (layered upper/lower split)
    gr = []
    for sx in (1, -1):
        gr.append((stad_pts(0.034, 0.0022), 0.0016, (sx * FRAME_W / 2, -0.0255, -0.0272), (0, 0, 0)))
        gr.append((stad_pts(0.052, 0.0012), 0.0014, (sx * FRAME_W / 2, -0.083, -0.0165), (0, 0, 0)))
    b.cut(up, prisms(b, "dc_grooves", gr))

    # --- grip: lofted along the raked axis, undercut behind the guard, palm swell, rounded straps
    grip = b.loft("grip", [gsec(*k) for k in GRIP_KEYS], loc=(0, MAG[0], MAG[1]), rot=GRIP_ROT,
                  mat='primary', segs=6, interp=4)
    b.cut(grip, b.box("magwell", (0.0228, 0.0350, 0.026), G3(GRIP_BOT, 0.0), rot=(-18, 0, 0), bevel=0))
    # interchangeable backstrap: a separate layered panel wrapping the rear of the grip
    bk = []
    for (t, f, r, w, rf, rr) in GRIP_KEYS[1:]:
        tt = min(t, 0.1035)
        S = grip_sec(tt)
        bk.append(gsec(tt, S['r'] + 0.0135, S['r'] - 0.0009, S['w'] + 0.0014, 0.0008, S['rr'] + 0.0008))
    bs = b.loft("backstrap", bk, loc=(0, MAG[0], MAG[1]), rot=GRIP_ROT, mat='primary', segs=6, interp=3)
    b.cut(bs, b.box("magwell2", (0.0228, 0.0350, 0.026), G3(GRIP_BOT, 0.0), rot=(-18, 0, 0), bevel=0))
    b.cut(bs, boxes(b, "bs_grooves", [((0.040, 0.0013, 0.0016), G3(0.046 + k * 0.0055, -0.0305), (-18, 0, 0))
                                      for k in range(9)]))
    b.cyl("bs_pin", 0.0014, 0.0335, G3(0.097, -0.0235), axis='X', mat='bare', segs=12)

    # --- stippling: wrap-around field (front strap + both sides), stops at the backstrap
    st = []
    tmax = 0.088 if tac else 0.100
    step = 0.0027
    row = 0
    t = 0.0405
    while t <= tmax:
        S = grip_sec(t)
        p = step * (0.5 if row % 2 else 1.0) - step * 0.5 + 0.0012
        while True:
            q = grip_pt(t, p)
            if q is None or q[1] < S['r'] + 0.0150:
                break
            x, s, nx, ns = q
            for sx in (1, -1):
                y, z = G(t, s)
                st.append(((sx * x, y, z), (sx * nx, ns * NRM[0], ns * NRM[1]), GU))
            p += step
        t += step * 0.87
        row += 1
    studs(b, "stipple", st)

    # --- trigger guard: squared, serrated front, flows into the undercut front strap
    guard = b.profile("guard", [
        (-0.0500, -0.0290), (-0.0505, -0.0500), (-0.0525, -0.0572), (-0.0570, -0.0605), (-0.0980, -0.0605),
        (-0.1060, -0.0575), (-0.1135, -0.0522), (-0.1150, -0.0440), (-0.1130, -0.0290)],
        width=0.0125, bevel=0.0006, round=0.0030)
    b.cut(guard, b.profile("tg_hole", [
        (-0.0550, -0.0300), (-0.0550, -0.0498), (-0.0584, -0.0556), (-0.0960, -0.0556), (-0.1012, -0.0525),
        (-0.1040, -0.0450), (-0.1037, -0.0300)], width=0.03, bevel=0))
    b.cut(guard, boxes(b, "tg_serr", [((0.0095, 0.0016, 0.0011), (0, -0.0500, -0.0335 - k * 0.0027))
                                      for k in range(6)]))

    # --- trigger: curved blade with a hinged safety blade, pivot pin with bosses
    b.profile("trigger", [
        (-0.0715, -0.0300), (-0.0722, -0.0360), (-0.0745, -0.0430), (-0.0778, -0.0490), (-0.0805, -0.0502),
        (-0.0812, -0.0480), (-0.0792, -0.0420), (-0.0779, -0.0350), (-0.0776, -0.0300)],
        width=0.0062, mat='secondary', bevel=0.0003, round=0.0018)
    b.profile("trig_safety", [
        (-0.0730, -0.0365), (-0.0713, -0.0400), (-0.0731, -0.0462), (-0.0765, -0.0466), (-0.0748, -0.0400),
        (-0.0746, -0.0365)], width=0.0022, mat='metal', bevel=0.0003)

    # --- dust-cover picatinny section
    b.rail("rail", 0.031, (0, -0.032, DUST_BOT + 0.0005), rot=(0, 180, 0), mat='primary')

    # --- pins with raised bosses
    bosses, pins = [], []
    for (py, pz) in ((-0.0545, -0.0205), (-0.0855, -0.0235), (-0.1600, -0.0195)):
        for sx in (1, -1):
            bosses.append((0.0031, 0.0020, (sx * 0.01135, py, pz), 'X'))
        pins.append((0.0016, 0.0254, (0, py, pz), 'X'))
    cyls(b, "pin_bosses", bosses, mat='primary', segs=16, bevel=0.0004)
    cyls(b, "pins", pins, mat='bare', segs=12, bevel=0.0002)

    # --- slide stop (left): shaped lever with a ribbed thumb paddle
    ext = 0.0045 if tac else 0.0
    b.profile("slide_stop", [
        (-0.1130, -0.0156), (-0.0905, -0.0156), (-0.0885, -0.0178 - ext * 0.4), (-0.0925, -0.0222 - ext),
        (-0.1020, -0.0216 - ext), (-0.1080, -0.0188), (-0.1130, -0.0178)],
        width=0.0017, loc=(-0.0124, 0, 0), mat='metal', bevel=0.0002, round=0.0006)
    boxes(b, "ss_ribs", [((0.0007, 0.0008, 0.0040 + ext * 0.6), (-0.01345, -0.0915 - k * 0.0022, -0.0192 - ext * 0.5))
                         for k in range(4)], mat='metal', bevel=0.0002)
    b.cyl("slide_stop_pin", 0.0021, 0.0022, (-0.0125, -0.1095, -0.0167), axis='X', mat='bare', segs=14)

    # --- takedown lever tabs (both sides), serrated
    for sx in (1, -1):
        b.profile("takedown_%d" % sx, [(-0.0690, -0.0162), (-0.0598, -0.0162), (-0.0592, -0.0190), (-0.0612, -0.0207),
                                       (-0.0690, -0.0200)], width=0.0014, loc=(sx * 0.0122, 0, 0), mat='metal',
                  bevel=0.0002, round=0.0005)
        boxes(b, "td_ribs_%d" % sx, [((0.0005, 0.0007, 0.0030), (sx * 0.0130, -0.0675 + k * 0.0018, -0.0183))
                                     for k in range(4)], mat='metal')

    # --- magazine release: domed button inside a raised fence (tac: extended and ambidextrous)
    mt, ms = 0.0174, 0.0146
    _, my, mz = G3(mt, ms)
    xs = grip_x(mt, ms)
    sides = (-1, 1) if tac else (-1,)
    proud = 0.0034 if tac else 0.0018
    for sx in sides:
        fence = xloft(b, "mr_fence_%d" % sx, [dict(y=0.0, w=0.0130, h=0.0120, r=0.0035),
                                              dict(y=0.0018, w=0.0128, h=0.0118, r=0.0034),
                                              dict(y=0.0024, w=0.0122, h=0.0112, r=0.0031)],
                      (sx * (xs - 0.0012), my, mz), side=sx, mat='primary')
        b.cut(fence, xloft(b, "mr_hole_%d" % sx, [dict(y=0.0, w=0.0094, h=0.0084, r=0.0024),
                                                  dict(y=0.004, w=0.0094, h=0.0084, r=0.0024)],
                           (sx * (xs - 0.0002), my, mz), side=sx))
        btn = xloft(b, "mag_rel_%d" % sx, [dict(y=0.0, w=0.0086, h=0.0076, r=0.0022),
                                           dict(y=proud + 0.0008, w=0.0086, h=0.0076, r=0.0022),
                                           dict(y=proud + 0.0012, w=0.0078, h=0.0068, r=0.0019)],
                    (sx * (xs - 0.0010), my, mz), side=sx, mat='secondary')
        b.cut(btn, boxes(b, "mr_grv_%d" % sx, [((0.0016, 0.0090, 0.0007), (sx * (xs + proud + 0.0002), my, mz + dz))
                                               for dz in (-0.0018, 0.0, 0.0018)]))

    # --- tactical extras: flared magwell + thumb shelf
    if tac:
        fl = [gsec(0.088, 0.0214, -0.0293, 0.0302, 0.009, 0.012), gsec(0.098, 0.0228, -0.0303, 0.0318, 0.0095, 0.0125),
              gsec(0.108, 0.0250, -0.0318, 0.0338, 0.010, 0.013), gsec(0.1145, 0.0264, -0.0326, 0.0350, 0.0105, 0.0135)]
        flare = b.loft("flare", fl, loc=(0, MAG[0], MAG[1]), rot=GRIP_ROT, mat='secondary', segs=6, interp=2,
                       bevel=0.0006)
        fin = [gsec(0.0935, 0.0170, -0.0170, 0.0226, 0.003, 0.003), gsec(0.1035, 0.0234, -0.0293, 0.0302, 0.009, 0.012),
               gsec(0.1200, 0.0240, -0.0300, 0.0310, 0.009, 0.012)]
        b.cut(flare, b.loft("flare_in", fin, loc=(0, MAG[0], MAG[1]), rot=GRIP_ROT, segs=6, interp=2))
        b.cut(flare, prisms(b, "flare_slots", [(stad_pts(0.010, 0.0030), 0.0016, (sx * 0.0170,) + G(0.1055, s), (-18, 0, 0))
                                               for sx in (1, -1) for s in (-0.014, 0.004)]))
        for sx in (1, -1):
            b.loft("shelf_%d" % sx, [dict(y=-0.1440, w=0.0030, h=0.0030, r=0.0012, x=sx * 0.0118, z=-0.0262),
                                     dict(y=-0.1340, w=0.0042, h=0.0040, r=0.0016, x=sx * 0.0122, z=-0.0258),
                                     dict(y=-0.1220, w=0.0040, h=0.0038, r=0.0016, x=sx * 0.0122, z=-0.0252),
                                     dict(y=-0.1160, w=0.0020, h=0.0026, r=0.0009, x=sx * 0.0116, z=-0.0250)],
                   mat='primary', segs=4, interp=2)

    # --- markings: serial plate (right), calibre (left), model mark on the grip
    plate = xloft(b, "serial_plate", [dict(y=0.0, w=0.0180, h=0.0058, r=0.0012), dict(y=0.0009, w=0.0176, h=0.0054, r=0.0010)],
                  (FRAME_W / 2 - 0.0004, -0.0270, -0.0200), side=1, mat='metal')
    b.text("serial", "WP9-04217", 0.0021, (FRAME_W / 2 + 0.0005, -0.0270, -0.0200), side='right')
    b.text("cal", "9x19", 0.0024, (-FRAME_W / 2, -0.0280, -0.0200), side='left')
    lx = grip_x(0.0355, 0.0) + 0.0002
    b.text("model", "P9 TAC" if tac else "WARDEN P9", 0.0026 if tac else 0.0021,
           (lx,) + G(0.0355, 0.0), side='right')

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
def _slide(b, front=0.0, ported=False, optic_default=None, mark="WARDEN P9"):
    F, R, W, T, B = front, SLIDE_REAR, SLIDE_W, SLIDE_TOP, SLIDE_BOT
    L = F - R
    mid = (F + R) / 2
    body = b.profile("slide", [
        (F, 0.0080), (F - 0.0060, T), (R + 0.0016, T), (R, 0.0112), (R + 0.0010, B),
        (F - 0.0060, B), (F, -0.0100)], width=W, mat='metal', bevel=0.0005)
    # top chamfers (full length) + lower flats: the slide reads as a machined, faceted forging
    ch = []
    for sx in (1, -1):
        ch.append(((0.0066, L + 0.02, 0.0066), (sx * W / 2, mid, T), (0, 45, 0)))
        ch.append(((0.0030, L + 0.02, 0.0030), (sx * W / 2, mid, B), (0, 45, 0)))
    b.cut(body, boxes(b, "chamf", ch))
    # nose taper (plan view) so the muzzle end narrows like a carry-melted slide
    ang = math.degrees(math.atan2(0.0018, 0.016))
    tp = []
    for sx in (1, -1):
        n = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        px, py = W / 2 - 0.0018, F
        tp.append(((0.010, 0.040, 0.040), (sx * (px + n[0] * 0.005), py + n[1] * 0.005, 0), (0, 0, sx * ang)))
    b.cut(body, boxes(b, "nose_taper", tp))
    # lower side step (0.6 mm) along the bottom edge: layered side, breaks up the flank
    b.cut(body, boxes(b, "low_step", [((0.0024, L - 0.026, 0.0034), (sx * (W / 2 + 0.0006), mid - 0.004, B + 0.0028))
                                      for sx in (1, -1)]))
    # bore channel, barrel hood pocket, guide rod hole
    b.cut(body, b.cyl("chan", 0.0068, F + 0.072, (0, (F - 0.070) / 2, 0), segs=24, bevel=0))
    b.cut(body, b.box("hood_chan", (0.0176, 0.0440, 0.0194), (0, -0.0840, -0.0003), bevel=0))
    b.cut(body, b.cyl("rod_hole", 0.0034, 0.020, (0, F - 0.008, -0.0108), segs=16, bevel=0))
    # ejection port with a stepped, flared rim
    b.cut(body, b.box("port", (0.0215, 0.0320, 0.0200), (0.00525, -0.0820, 0.0110), bevel=0))
    b.cut(body, b.box("port_flare_s", (0.0030, 0.0350, 0.0215), (W / 2 + 0.0008, -0.0820, 0.0100), bevel=0))
    b.cut(body, b.box("port_flare_t", (0.0250, 0.0350, 0.0030), (0.0060, -0.0820, T + 0.0008), bevel=0))
    # front + rear cocking serrations: deep rounded slots, raked back
    ser = []
    for sx in (1, -1):
        for k in range(9):
            ser.append((stad_pts(0.0180, 0.0013), 0.0026, (sx * W / 2, R + 0.0058 + k * 0.0031, -0.0022), (100, 0, 0)))
        for k in range(6):
            ser.append((stad_pts(0.0160, 0.0013), 0.0026, (sx * W / 2, F - 0.0190 - k * 0.0031, -0.0012), (100, 0, 0)))
    b.cut(body, prisms(b, "serr", ser))
    # optic cut: rounded pocket, screw holes and recoil-boss holes
    b.cut(body, prisms(b, "optic_cut", [(rrect_pts(0.0440, 0.0205, 0.0030), 0.0080, (0, OPTIC_Y, OPTIC_Z + 0.0040), (0, 90, 0))]))
    b.cut(body, cyls(b, "optic_holes", [(0.0013, 0.006, (0, OPTIC_Y + dy, OPTIC_Z), 'Z') for dy in (-0.012, 0.012)] +
                     [(0.0016, 0.003, (sx * 0.0065, OPTIC_Y + dy, OPTIC_Z), 'Z') for sx in (1, -1) for dy in (-0.017, 0.017)]))
    if ported:
        win = []
        for yc in (-0.0590, -0.0470, -0.0350):
            win.append((stad_pts(0.0085, 0.0058), 0.014, (0, yc, 0.0100), (0, 90, 0)))
        for sx in (1, -1):
            win.append((stad_pts(0.0260, 0.0056), 0.008, (sx * 0.0105, -0.0470, 0.0005), (0, 0, 0)))
        b.cut(body, prisms(b, "windows", win))
    # extractor (right, behind the port) + loaded-chamber flag
    b.profile("extractor", [(-0.1120, 0.0028), (-0.0990, 0.0028), (-0.0986, 0.0062), (-0.1060, 0.0066),
                            (-0.1120, 0.0060)], width=0.0014, loc=(W / 2 + 0.0002, 0, 0), mat='bare',
              bevel=0.0002, round=0.0005)
    b.box("lci", (0.0008, 0.0030, 0.0016), (W / 2 + 0.0009, -0.1010, 0.0045), mat='accent', bevel=0.0002)
    # rear cover plate + striker indicator
    b.loft("rear_plate", [dict(y=R - 0.0010, w=0.0152, h=0.0167, z=-0.0020, r=0.0022),
                          dict(y=R + 0.0006, w=0.0160, h=0.0175, z=-0.0020, r=0.0025)],
           mat='secondary', segs=4, interp=1)
    b.cyl("striker", 0.0016, 0.0016, (0, R - 0.0008, -0.0005), mat='accent', segs=12)
    # rear sight: racking ledge, U notch, tritium dots
    rs = b.profile("rear_sight", [(-0.1755, T - 0.0008), (-0.1635, T - 0.0008), (-0.1638, 0.0190), (-0.1648, 0.0198),
                                  (-0.1755, 0.0198)], width=0.0172, mat='metal', bevel=0.0002, round=0.0016)
    b.cut(rs, prisms(b, "notch", [(stad_pts(0.010, 0.0032), 0.020, (0, -0.170, 0.0220), (90, 0, 90))]))
    b.cut(rs, boxes(b, "rs_serr", [((0.0180, 0.0005, 0.0005), (0, -0.1755, 0.0158 + k * 0.0010), (45, 0, 0))
                                   for k in range(4)]))
    cyls(b, "rs_dots", [(0.0008, 0.0008, (sx * 0.0048, -0.1757, 0.0172), 'Y') for sx in (1, -1)], mat='bare', segs=10)
    # front sight with high-visibility insert
    fy = F - 0.0085
    b.profile("front_sight", [(fy + 0.0045, T - 0.0008), (fy - 0.0045, T - 0.0008), (fy - 0.0035, 0.0195),
                              (fy + 0.0025, 0.0195)], width=0.0036, mat='metal', bevel=0.0002, round=0.0010)
    b.cyl("fs_dot", 0.0009, 0.0008, (0, fy - 0.0037, 0.0178), mat='accent', segs=10)
    # markings
    b.text("mark", mark, 0.0030, (-W / 2, -0.090, -0.0040), side='left')
    b.text("cal", "9x19", 0.0026, (W / 2, -0.0530, -0.0045), side='right')
    b.socket("optic", (0, OPTIC_Y, OPTIC_Z), slot="optic", tags=["micro"], default=optic_default)
    b.fx("sight", (0, (REAR_SIGHT_Y + fy + 0.0005) / 2, SIGHT_Z))


SLIDE_PROPS = dict(reciprocates=True, travel=0.035)


@part(id="pistol_slide_std", name="Duty Slide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      desc="Optic-cut duty slide with front and rear serrations and steel night-sight style irons.")
def pistol_slide_std(b):
    _slide(b, optic_default="opt_micro_dot")


@part(id="pistol_slide_ported", name="Ported Slide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      mods=dict(recoil=-0.06, adsTime=-0.04, spread=0.05),
      desc="Lightened slide with windows over the barrel: faster cycling, slightly less stable.")
def pistol_slide_ported(b):
    _slide(b, ported=True, mark="WARDEN P9 PT")


@part(id="pistol_slide_long", name="Longslide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      mods=dict(range=0.12, spread=-0.10, recoil=-0.04, adsTime=0.08, mobility=-0.04),
      desc="+30 mm longslide: longer sight radius and more forward weight.")
def pistol_slide_long(b):
    _slide(b, front=0.030, mark="WARDEN P9 LS")


# ============================================================================ BARRELS
def _barrel_base(b, tube_end):
    hood = b.loft("hood", [dict(y=0.0, w=0.0158, h=0.0150, z=0.0010, r=0.0018),
                           dict(y=0.0270, w=0.0158, h=0.0150, z=0.0010, r=0.0018),
                           dict(y=0.0300, w=0.0150, h=0.0142, z=0.0010, r=0.0016)], mat='bare', segs=3, interp=1)
    b.cut(hood, b.cyl("chamber", 0.0050, 0.008, (0, 0.0, 0), segs=16, bevel=0))
    b.cut(hood, b.box("ramp", (0.0060, 0.008, 0.008), (0, 0.0005, -0.0050), rot=(-35, 0, 0), bevel=0))
    b.cut(hood, prisms(b, "lci_notch", [(stad_pts(0.0050, 0.0014), 0.002, (0, 0.0040, 0.0085), (0, 90, 0))]))
    b.profile("lug", [(0.0040, -0.0060), (0.0300, -0.0060), (0.0350, -0.0095), (0.0300, -0.0160), (0.0160, -0.0160),
                      (0.0070, -0.0110)], width=0.0090, mat='metal', bevel=0.0003, round=0.0015)
    b.cyl("lug_pin", 0.0018, 0.0094, (0, 0.0245, -0.0125), axis='X', mat='bare', segs=12)
    b.lathe("tube", [(0.0290, 0.0066), (0.0300, 0.0066), (0.0306, 0.0061), (tube_end, 0.0059)], mat='metal', segs=24)


@part(id="pistol_barrel_std", name="Duty Barrel", slot="barrel", fits=["pistol"],
      desc="Flush 4-inch duty barrel.")
def pistol_barrel_std(b):
    L = -BREECH
    _barrel_base(b, L - 0.0015)
    crown = b.lathe("crown", [(L - 0.0016, 0.0059), (L - 0.0005, 0.0059), (L, 0.0054)], mat='metal', segs=24)
    b.cut(crown, b.lathe("bore", [(L - 0.006, 0.0045), (L - 0.0006, 0.0045), (L + 0.001, 0.0052)], segs=16))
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
    prot = [(L0 + 0.0042, 0.0063), (L0 + 0.0048, 0.00675)]
    y = L0 + 0.0055
    while y < L - 0.004:              # knurl rings on the protector
        prot += [(y, 0.00675), (y + 0.0004, 0.0063), (y + 0.0008, 0.00675)]
        y += 0.0012
    prot += [(L - 0.0018, 0.00675), (L - 0.0006, 0.0066), (L, 0.0059)]
    pr = b.lathe("protector", prot, mat='metal', segs=24)
    b.cut(pr, b.cyl("bore", 0.0045, 0.010, (0, L, 0), segs=16, bevel=0))
    b.cut(pr, boxes(b, "flats", [((0.004, 0.0040, 0.020), (sx * 0.0081, L - 0.0026, 0)) for sx in (1, -1)]))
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
    comp = b.lathe("comp", [(C0 + 0.0005, 0.0064), (C0 + 0.0030, 0.0084), (L - 0.0040, 0.0084), (L - 0.0010, 0.0078),
                            (L, 0.0068)], mat='metal', segs=32)
    b.cut(comp, b.cyl("bore", 0.0048, 0.034, (0, L - 0.016, 0), segs=16, bevel=0))
    b.cut(comp, boxes(b, "comp_flats", [((0.004, 0.034, 0.030), (sx * 0.0098, C0 + 0.017, 0)) for sx in (1, -1)]))
    b.cut(comp, prisms(b, "ports", [(stad_pts(0.0110, 0.0042), 0.012, (0, C0 + 0.0085 + k * 0.0078, 0.0070), (0, 90, 90))
                                    for k in range(3)]))
    b.cut(comp, prisms(b, "side_ports", [(stad_pts(0.0060, 0.0030), 0.006, (sx * 0.0070, C0 + 0.0125 + k * 0.0078, 0.0030), (0, 0, 0))
                                         for sx in (1, -1) for k in range(2)]))
    b.screw("set_screw", (0, C0 + 0.0060, -0.0082), axis='-Z', r=0.0018, height=0.0010, kind='hex')
    b.socket("muzzle", (0, L, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, L, 0))


# ============================================================================ MAGAZINES
MAG_ROT = (-90.0, 0, 0)      # loft stations run down local -Z; section z offset = forward (local +Y)


def _round(b, i, x, z):
    node = "round_%d" % i
    b.lathe("case%d" % i, [(-0.0150, 0.00475), (-0.0148, 0.00495), (-0.0142, 0.00495), (-0.0140, 0.0044),
                           (-0.0136, 0.0049), (0.0040, 0.00480)], loc=(x, 0, z), mat='brass', segs=14, node=node)
    b.lathe("bullet%d" % i, [(0.0039, 0.00452), (0.0078, 0.00445), (0.0108, 0.0034), (0.0126, 0.0016),
                             (0.0130, 0.0004)], loc=(x, 0, z), mat='copper', segs=14, node=node)


def _mag_body(b, L, holes, stick=False):
    """Steel double-stack tube from the feed lips (z=0) down to z=-L, local +Y = forward."""
    secs = [dict(y=0.0095, w=0.0192, h=0.0312, z=-0.0004, rt=0.0065, rb=0.0024),
            dict(y=0.0180, w=0.0220, h=0.0330, z=0.0, rt=0.0080, rb=0.0030),
            dict(y=0.0260, w=0.0220, h=0.0330, z=0.0, rt=0.0080, rb=0.0030),
            dict(y=L, w=0.0220, h=0.0330, z=0.0, rt=0.0080, rb=0.0030)]
    body = b.loft("mag_body", secs, rot=MAG_ROT, mat="metal", segs=5, interp=2)
    # witness holes with brass showing through + a deep pressed rib on each side
    hl, br = [], []
    for k in range(holes):
        z = -0.026 - k * 0.0068
        for sx in (1, -1):
            hl.append((0.0016, 0.0060, (sx * 0.0110, -0.0115, z), 'X'))
        br.append((0.0015, 0.0172, (0, -0.0115, z), 'X'))
    cuts = [(stad_pts(L - 0.036, 0.0026), 0.0016, (sx * 0.0110, 0.0040, -(L + 0.024) / 2), (90, 0, 0)) for sx in (1, -1)]
    b.cut(body, prisms(b, "ribs", cuts))
    if hl:
        b.cut(body, cyls(b, "witness", hl, segs=10))
        cyls(b, "witness_brass", br, mat='brass', segs=10)
    # front spine rib
    b.box("spine", (0.0070, 0.0018, L - 0.018), (0, 0.0168, -(L + 0.016) / 2), mat='metal', bevel=0.0006)
    if stick:   # raised stiffening ribs on the long tube
        for sx in (1, -1):
            for yy in (-0.0035, 0.0115):
                b.loft("stiff_%d_%d" % (sx, int(yy * 1e4)), [dict(y=0.050, w=0.0012, h=0.0030, r=0.0006),
                                                              dict(y=L - 0.012, w=0.0012, h=0.0030, r=0.0006)],
                       loc=(sx * 0.0112, yy, 0), rot=MAG_ROT, mat='metal', segs=3, interp=1)
    # feed lips curling over the top round
    for sx in (1, -1):
        b.profile("lip%d" % sx, [(-0.0150, -0.0102), (0.0098, -0.0102), (0.0098, -0.0062), (0.0040, -0.0012),
                                 (-0.0150, -0.0012)], width=0.0018, loc=(sx * 0.0100, 0, 0), mat='metal',
                  bevel=0.0002, round=0.0006)
    b.box("follower_tab", (0.0040, 0.0060, 0.0020), (0, 0.0130, -0.0110), mat='secondary', bevel=0.0004)
    _round(b, 0, 0.0042, -0.0042)
    _round(b, 1, -0.0045, -0.0088)


def _baseplate(b, L, y0=-0.0185, y1=0.0185, w=0.0245):
    bp = b.loft("baseplate", [dict(y=y0, w=w, h=0.0056, z=-L - 0.0022, r=0.0016),
                              dict(y=y1 - 0.004, w=w, h=0.0058, z=-L - 0.0023, r=0.0018),
                              dict(y=y1 + 0.0022, w=w - 0.0016, h=0.0068, z=-L - 0.0030, rt=0.0010, rb=0.0030)],
                mat='secondary', segs=4, interp=3)
    b.cut(bp, prisms(b, "bp_grips", [(stad_pts(0.0050, 0.0014), 0.006, (0, y1 + 0.0022, -L - 0.0012 - k * 0.0018), (0, 0, 90))
                                     for k in range(3)] +
                     [(stad_pts((y1 - y0) * 0.55, 0.0018), 0.0012, (sx * w / 2, (y0 + y1) / 2 - 0.002, -L - 0.0024), (0, 0, 0))
                      for sx in (1, -1)]))
    b.cyl("bp_button", 0.0026, 0.0012, (0, y0 + 0.008, -L - 0.0050), axis='Z', mat='metal', segs=16, bevel=0.0003)


def _sleeve(b, top, L):
    """Grip-matching polymer sleeve below the frame (continues the frame's grip section)."""
    S = grip_sec(GRIP_BOT)
    f, r, w = S['f'], S['r'], S['w']
    secs = [gsec(top, f, r, w, 0.009, 0.012), gsec(top + 0.010, f + 0.0012, r - 0.0002, w + 0.0004, 0.009, 0.012),
            gsec(top + 0.6 * (L - top), f - 0.0002, r + 0.0004, w - 0.0002, 0.009, 0.012),
            gsec(L, f - 0.0008, r + 0.0010, w - 0.0006, 0.009, 0.012)]
    sl = b.loft("sleeve", secs, rot=MAG_ROT, mat='secondary', segs=6, interp=3, bevel=0.0)
    n = int((L - top - 0.010) / 0.0042)
    if n > 0:   # horizontal grip grooves wrapping the sleeve sides
        b.cut(sl, prisms(b, "sleeve_grv", [(stad_pts(0.034, 0.0016), 0.0020, (sx * (w / 2 - 0.0002), -0.004, -top - 0.0075 - k * 0.0042), (0, 0, 0))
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
    drum = b.lathe("drum", [(-0.0220, R - 0.0030), (-0.0212, R - 0.0004), (-0.0200, R), (0.0200, R), (0.0212, R - 0.0004),
                            (0.0220, R - 0.0030)], loc=(0, cy, cz), axis='X', mat='secondary', segs=48)
    # circumferential grip grooves on the drum's rim
    b.cut(drum, b.tube("rim_grv", R + 0.002, R - 0.0008, 0.0016, (0, cy, cz), axis='X', segs=48, bevel=0))
    for sx in (1, -1):
        cover = b.lathe("cover%d" % sx, [(0.0, R - 0.0018), (0.0022, R - 0.0026), (0.0030, R - 0.0060),
                                         (0.0034, 0.0170), (0.0034, 0.0)], loc=(sx * 0.0215, cy, cz), axis='X',
                        rot=(0, 0 if sx > 0 else 180, 0), mat='metal', segs=48)
        rc = 0.027
        b.cut(cover, prisms(b, "cover_slots%d" % sx, [
            (stad_pts(0.0110, 0.0030), 0.004, (sx * 0.0250, cy - rc * math.sin(math.radians(a)), cz + rc * math.cos(math.radians(a))),
             (a + 90, 0, 0)) for a in range(0, 360, 45) if not (sx > 0 and a == 90)]))
        if sx > 0:   # round-count window through the right cover
            b.cut(cover, prisms(b, "win_cut", [(stad_pts(0.020, 0.0060), 0.008, (0.0240, cy - 0.025, cz), (0, 0, 0))]))
        b.cyl("hub%d" % sx, 0.0120, 0.0032, (sx * 0.0254, cy, cz), axis='X', mat='secondary', segs=32, bevel=0.0006)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            b.screw("cover_scr%d_%d" % (sx, k), (sx * 0.0249, cy + 0.0335 * math.cos(a), cz + 0.0335 * math.sin(a)),
                    axis='X' if sx > 0 else '-X', r=0.0018, height=0.0008, kind='torx')
    # winding key (left) and round-count window (right)
    b.cyl("key_shaft", 0.0040, 0.0060, (-0.0290, cy, cz), axis='X', mat='bare', segs=16)
    b.loft("key", [dict(y=-0.0130, w=0.0040, h=0.0060, r=0.0020), dict(y=-0.0090, w=0.0045, h=0.0075, r=0.0022),
                   dict(y=0.0090, w=0.0045, h=0.0075, r=0.0022), dict(y=0.0130, w=0.0040, h=0.0060, r=0.0020)],
           loc=(-0.0315, cy, cz), mat='metal', segs=4, interp=2, bevel=0.0003)
    prisms(b, "window", [(stad_pts(0.0196, 0.0058), 0.0012, (0.0226, cy - 0.025, cz), (0, 0, 0))], mat='window')
    cyls(b, "win_brass", [(0.0024, 0.0010, (0.0218, cy - 0.025 + dy, cz), 'X') for dy in (-0.006, 0.0, 0.006)],
         mat='brass', segs=12)
    # feed tower: lofted neck from the sleeve into the drum
    b.loft("feed_tower", [dict(y=L - 0.012, w=0.0250, h=0.0380, z=0.0, rt=0.008, rb=0.004),
                          dict(y=L + 0.002, w=0.0270, h=0.0420, z=0.0, rt=0.009, rb=0.006),
                          dict(y=L + 0.010, w=0.0300, h=0.0520, z=cy, rt=0.012, rb=0.010)],
           rot=MAG_ROT, mat='secondary', segs=5, interp=2, bevel=0.0)


# ============================================================================ COMPENSATED SLIDE (4th slide)
@part(id="pistol_slide_comp", name="Compensated Slide", slot="slide", fits=["pistol"], props=SLIDE_PROPS,
      mods=dict(recoil=-0.12, spread=-0.03, adsTime=0.06, mobility=-0.03, loudness=0.10),
      desc="+12 mm slide with an integral ported expansion chamber around the muzzle: flatter, louder, heavier.")
def pistol_slide_comp(b):
    # the nose stops 3 mm behind the threaded barrel's tip (+15 mm) so a mounted muzzle device sits clear of it
    F, W, T = 0.012, SLIDE_W, SLIDE_TOP
    n0 = len(b.objs)
    _slide(b, front=F, mark="WARDEN P9 CX")
    body = b.objs[n0]                      # the slide forging is the first primitive _slide creates
    # expansion chamber around / ahead of a flush muzzle, vented by a V of chamfer ports and one top port
    # (cutters that meet inside the chamber are cut one by one, never merged)
    b.cut(body, b.cyl("exp_chamber", 0.0085, 0.0160, (0, 0.0015, 0), segs=20, bevel=0))
    for sx in (1, -1):
        b.cut(body, prisms(b, "comp_ports_%d" % sx, [(stad_pts(0.0042, 0.0034, 4), 0.016, (sx * 0.0104, y, 0.0112), (0, -45 * sx, 0))
                                                     for y in (0.0010, 0.0066)]))
    b.cut(body, prisms(b, "comp_port_top", [(stad_pts(0.0100, 0.0036, 4), 0.014, (0, -0.0042, 0.0100), (0, 90, 90))]))
    # anti-glare serrations along the top flat between the ejection port and the comp
    b.cut(body, boxes(b, "glare", [((0.0124, 0.0011, 0.0010), (0, -0.0590 + k * 0.0044, T)) for k in range(11)]))
    # flank relief pockets with a row of lightening holes down to the barrel
    b.cut(body, prisms(b, "flank_pockets", [(rrect_pts(0.0320, 0.0060, 0.0020, 3), 0.0016, (sx * W / 2, -0.0440, 0.0040), (0, 0, 0))
                                            for sx in (1, -1)]))
    b.cut(body, cyls(b, "flank_holes", [(0.0017, 0.0160, (sx * 0.0105, -0.0530 + k * 0.0090, 0.0040), 'X')
                                        for sx in (1, -1) for k in range(3)], segs=8))
