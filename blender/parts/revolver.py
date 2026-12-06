"""Revolver platform (group `revolver`): large-frame double-action .44-class revolver, light tactical styling.

Frame space (metres): bore axis on z = 0, frame front face (barrel socket) at y = 0, +Y = muzzle.
  cylinder   axis at z = CZ = -0.0145 (one chamber in line with the bore), spans y in [-0.0545, -0.0105]
             radius 21.5 mm; the `magazine` socket sits ON the cylinder axis at its middle (y = CY)
  window     y in [-0.0545, -0.0095]   top strap underside z = +0.008, top strap top z = +0.0175
  hammer     node `anim_bolt`, pivot (y=-0.086, z=-0.006), spur kept below the sight line
  grip       raked 28 deg; grip space t = distance down the grip axis from A, s = forward of the axis.
             The grip socket is the top-front corner GS = G(0, +0.019); the frame/grip seam is the line t = 0.
Barrels: origin = breech end at the frame front face; extend +Y.
Cylinders: origin on the cylinder axis at mid-length; axis along Y; cartridges are nodes round_0.. (top first).
"""
import math
import bmesh
from mathutils import Vector, Matrix, Euler
from lib import part, _AXIS

# ---------------------------------------------------------------------------- shared dimensions
CZ = -0.0145                 # cylinder axis height (bore axis is z = 0)
CLEN = 0.044                 # cylinder length
CY = -0.0325                 # cylinder mid point (socket)
CR = 0.0215                  # cylinder radius
BC = 0.0145                  # chamber bolt circle (top chamber lines up with the bore)
TS_BOT, TS_TOP = 0.0080, 0.0175
FW = 0.030                   # frame width
TSW = 0.022                  # top strap width
WIN_F, WIN_R = -0.0095, -0.0545
FR_BOT = -0.046              # frame underside
SIGHT_Z = 0.0222             # rear-notch / front-sight line

TH = math.radians(28.0)
DIR = (-math.sin(TH), -math.cos(TH))       # down the grip axis (y, z)
NRM = (math.cos(TH), -math.sin(TH))        # forward, perpendicular to the grip axis
A = (-0.100, -0.022)                       # grip axis datum (t = 0)
GRIP_ROT = (-118.0, 0, 0)                  # loft +Y -> grip axis, loft z -> s
GSF, GSR = 0.019, -0.021                   # grip front / rear at the seam


def G(t, s):
    return (A[0] + t * DIR[0] + s * NRM[0], A[1] + t * DIR[1] + s * NRM[1])


GS = G(0.0, GSF)                           # grip socket (top-front corner of the grip)
RB = G(0.0, GSR)                           # rear end of the frame/grip seam


def GL(t, s):
    """Grip-part local (y, z) of grip-space point (t, s)."""
    y, z = G(t, s)
    return (y - GS[0], z - GS[1])


# ---------------------------------------------------------------------------- local helpers
def _xfm(loc, rot):
    return Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()


def boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Many boxes in ONE mesh object (non-overlapping cutters, ribs). items: (size, loc[, rot])."""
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
    """Many extruded outlines in one mesh. items: (pts, depth, loc, rot); outline a -> local Y, c -> local Z,
    extruded along local X (side-face slot rot=(0,0,0); top slot rot=(0,90,0))."""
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


def capsule(b, name, r, length, loc, mat='metal', segs=16, rings=4):
    """Rounded-end rod along Y (flute cutter)."""
    h = length / 2 - r
    pts = []
    for k in range(rings + 1):
        a = math.pi / 2 * (1 - k / rings)
        pts.append((-h - r * math.sin(a), max(1e-5, r * math.cos(a))))
    for k in range(rings + 1):
        a = math.pi / 2 * k / rings
        pts.append((h + r * math.sin(a), max(1e-5, r * math.cos(a))))
    return b.lathe(name, pts, loc=loc, mat=mat, segs=segs)


def smooth(pts, iters=2, keep=()):
    """Chaikin corner cutting of a closed polygon; indices in `keep` stay sharp."""
    P = [(tuple(p), i in keep) for i, p in enumerate(pts)]
    for _ in range(iters):
        out = []
        n = len(P)
        for i in range(n):
            p, k = P[i]
            q, kq = P[(i + 1) % n]
            if k:
                out.append((p, True))
            else:
                pr = P[i - 1][0]
                out.append(((0.75 * p[0] + 0.25 * pr[0], 0.75 * p[1] + 0.25 * pr[1]), False))
                out.append(((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]), False))
        P = out
    return [p for p, _ in P]


def studs(b, name, pts, half=0.0009, top=0.0003, h=0.0006, mat='secondary'):
    """Diamond checkering pyramids. pts: (centre, normal, u) with u a tangent along the surface."""
    bm = bmesh.new()
    for c, n, u in pts:
        c, n, u = Vector(c), Vector(n).normalized(), Vector(u).normalized()
        v = n.cross(u)
        c = c - n * 0.0002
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


def gsec(t, f, r, w, rf, rr):
    return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rb=rr)


def key_sec(keys, t):
    """Grip section (f, r, w) at t, interpolated like b.loft."""
    i = 0
    while i < len(keys) - 2 and t > keys[i + 1][0]:
        i += 1
    k0, k1, k2, k3 = keys[max(0, i - 1)], keys[i], keys[i + 1], keys[min(len(keys) - 1, i + 2)]
    u = max(0.0, min(1.0, (t - k1[0]) / (k2[0] - k1[0])))
    return [_cr(k0[j], k1[j], k2[j], k3[j], u) for j in range(1, 6)]


# ============================================================================ FRAME
BASE = dict(damage=55, fireRate=180, recoil=3.2, spread=1.6, adsTime=0.16, mobility=1.05, range=30,
            velocity=420, loudness=1.25, modes=["semi"], caliber=".44",
            **{"class": "revolver"}, action="revolver", feed="cylinder", adsSpread=0.1)

FRAME_PTS = [
    (-0.0003, 0.0120), (-0.0003, -0.0290), (-0.0018, -0.0365), (-0.0055, -0.0425), (-0.0115, FR_BOT),
    G(0.0172, GSF), GS, RB,
    (-0.1162, -0.0060), (-0.1112, 0.0010), (-0.1040, 0.0066), (-0.0960, 0.0106), (-0.0870, 0.0138),
    (-0.0790, 0.0150), (-0.0730, 0.0128), (-0.0640, 0.0120)]


def _frame(b, tac=False):
    # --- main frame: pillowed side silhouette, cylinder window cut through
    fr = b.profile("frame", FRAME_PTS, width=FW, bevel=0.0007, round=0.0040)
    b.cut(fr, prisms(b, "window", [(rrect_pts(WIN_F - WIN_R, 0.0575, 0.0032), 0.05, (0, (WIN_F + WIN_R) / 2, -0.00875), (0, 0, 0))]))
    # barrel boss / crane block narrower than the frame body
    b.cut(fr, boxes(b, "boss_sides", [((0.010, 0.0110, 0.080), (sx * (0.0122 + 0.005), -0.0040, -0.010)) for sx in (1, -1)]))
    b.cut(fr, b.box("hammer_slot", (0.0088, 0.032, 0.041), (0, -0.0885, 0.0045), bevel=0))
    # front-corner chamfer under the barrel boss

    # --- top strap bridging the window (narrower than the frame: the frame shoulders read as a layer)
    rt = 0.003 if tac else 0.0042
    ts = b.loft("top_strap", [dict(y=-0.0805, w=0.016, h=0.0050, z=0.0128, rt=0.002, rb=0.001),
                              dict(y=-0.0765, w=0.0212, h=0.0088, z=0.0131, rt=rt, rb=0.001),
                              dict(y=-0.0720, w=TSW, h=0.0095, z=0.01275, rt=rt, rb=0.001),
                              dict(y=-0.0020, w=TSW, h=0.0095, z=0.01275, rt=rt, rb=0.001),
                              dict(y=0.0, w=TSW - 0.0008, h=0.0090, z=0.01275, rt=rt - 0.0004, rb=0.001)],
                mat='primary', segs=5, interp=2)
    b.cut(ts, b.box("hammer_slot2", (0.0088, 0.032, 0.041), (0, -0.0885, 0.0045), bevel=0))
    # anti-glare serrations on the strap in front of the optic zone
    b.cut(ts, boxes(b, "ts_serr", [((0.0140, 0.0008, 0.0012), (0, -0.0170 + k * 0.0022, TS_TOP)) for k in range(7)]))

    # --- recoil shield: round boss behind the cylinder, bulging past the frame sides
    b.lathe("shield", [(-0.0068, 0.0150), (-0.0040, 0.0188), (-0.0012, 0.0203), (0.0, 0.0204)],
            loc=(0, WIN_R - 0.0003, CZ), mat='primary', segs=48, bevel=0.0)
    # breech end of the barrel shank (forcing cone) poking into the window
    fc = b.cyl("forcing", 0.0082, 0.0100, (0, -0.0052, 0), mat='metal', segs=24, bevel=0.0004)
    b.cut(fc, b.cyl("fc_bore", 0.0056, 0.006, (0, -0.0100, 0), segs=20, bevel=0))
    # firing-pin bushing on the shield face (visible through the gap)
    b.cyl("fp_bush", 0.0030, 0.0008, (0, WIN_R - 0.0001, 0), mat='bare', segs=16)

    # --- crane (left): panel break lines + yoke screw
    b.cut(fr, b.stadium("crane_v", 0.0300, 0.0008, 0.0024, (-FW / 2, -0.0055, -0.0265), long='Z', deep='X'))
    b.cut(fr, b.stadium("crane_h", 0.0460, 0.0008, 0.0024, (-FW / 2, -0.0300, -0.0412), long='Y', deep='X'))
    b.screw("crane_scr", (-FW / 2 + 0.0002, -0.0165, -0.0420 + 0.0002), axis='-X', r=0.0021, height=0.0007, kind='slot')
    b.screw("crane_scr2", (-FW / 2 + 0.0002, -0.0030 - 0.0005, -0.0335), axis='-X', r=0.0016, height=0.0006, kind='hex')

    # --- right side plate (raised) with screws
    plate = [(-0.0645, 0.0072), (-0.0645, -0.0395), (-0.0805, -0.0395), (-0.0800, -0.0290), (-0.0880, -0.0250),
             (-0.1080, -0.0135), (-0.1085, -0.0040), (-0.1040, 0.0018), (-0.0950, 0.0062), (-0.0850, 0.0090),
             (-0.0740, 0.0084)]
    b.profile("side_plate", plate, width=0.0009, loc=(FW / 2 - 0.0002, 0, 0), mat='primary', bevel=0.0003)
    for (py, pz) in ((-0.0700, -0.0340), (-0.1000, -0.0120), (-0.0700, 0.0030)):
        b.screw("sp_scr_%d" % int(-py * 1e4 + pz * 1e3), (FW / 2 + 0.0007, py, pz), axis='X', r=0.0021, height=0.0007,
                kind='slot' if not tac else 'torx')

    # --- pins: hammer pivot + trigger pivot with bosses
    cyls(b, "pins", [(0.0018, FW + 0.0030, (0, -0.0860, -0.0060), 'X'),
                     (0.0017, FW + 0.0024, (0, -0.0575, -0.0405), 'X')], mat='bare', segs=14, bevel=0.0002)
    cyls(b, "pin_boss", [(0.0034, 0.0012, (-FW / 2 - 0.0002, -0.0575, -0.0405), 'X')], mat='primary', segs=18, bevel=0.0003)

    # --- trigger guard: rounded DA guard; rear bar runs into the grip's front strap
    guard = b.profile("guard", smooth([
        (-0.0340, FR_BOT + 0.0010), (-0.0372, -0.0600), (-0.0430, -0.0700), (-0.0540, -0.0768), (-0.0700, -0.0782),
        (-0.0855, -0.0745), (-0.0955, -0.0665), (-0.0995, -0.0580), (-0.0960, FR_BOT + 0.0010)], 3, keep=(0, 8)),
        width=0.0105, bevel=0.0006, round=0.0030)
    b.cut(guard, b.profile("guard_hole", smooth([
        (-0.0420, FR_BOT + 0.0005), (-0.0438, -0.0590), (-0.0482, -0.0662), (-0.0565, -0.0712), (-0.0700, -0.0725),
        (-0.0822, -0.0695), (-0.0892, -0.0636), (-0.0914, -0.0560), (-0.0900, FR_BOT + 0.0005)], 3, keep=(0, 8)),
        width=0.03, bevel=0))

    # --- trigger: wide smooth double-action blade
    b.profile("trigger", smooth([(-0.0530, -0.0420), (-0.0538, -0.0520), (-0.0565, -0.0600), (-0.0610, -0.0662),
                          (-0.0655, -0.0688), (-0.0670, -0.0672), (-0.0648, -0.0615), (-0.0622, -0.0535),
                          (-0.0612, -0.0420)], 2, keep=(0, 8)), width=0.0092, mat='metal', bevel=0.0003, round=0.0028)
    # trigger slot in the frame underside
    b.cut(fr, b.box("trig_slot", (0.0100, 0.0110, 0.006), (0, -0.0571, FR_BOT), bevel=0))

    # --- cylinder latch (left), serrated thumb piece
    b.profile("latch", [(-0.0612, -0.0068), (-0.0715, -0.0068), (-0.0740, -0.0040), (-0.0738, 0.0012),
                        (-0.0712, 0.0028), (-0.0612, 0.0028), (-0.0600, -0.0020)],
              width=0.0032, loc=(-FW / 2 - 0.0012, 0, 0), mat='metal', bevel=0.0003, round=0.0010)
    boxes(b, "latch_ribs", [((0.0010, 0.0008, 0.0070), (-FW / 2 - 0.0030, -0.0640 - k * 0.0022, -0.0020))
                            for k in range(4)], mat='metal', bevel=0.0002)
    b.screw("latch_scr", (-FW / 2, -0.0790, -0.0170), axis='-X', r=0.0020, height=0.0007, kind='slot')

    # --- hammer (anim_bolt): body + wide checkered spur (bobbed on the tac frame)
    if tac:
        hp = [(-0.0735, -0.0060), (-0.0735, 0.0105), (-0.0765, 0.0150), (-0.0830, 0.0172), (-0.0890, 0.0170),
              (-0.0920, 0.0130), (-0.0925, 0.0000), (-0.0915, -0.0085), (-0.0860, -0.0125), (-0.0790, -0.0110)]
    else:
        hp = [(-0.0735, -0.0060), (-0.0735, 0.0105), (-0.0765, 0.0160), (-0.0815, 0.0190), (-0.0890, 0.0203),
              (-0.0970, 0.0205), (-0.1030, 0.0195), (-0.1042, 0.0172), (-0.0975, 0.0166), (-0.0915, 0.0150),
              (-0.0905, 0.0080), (-0.0925, 0.0000), (-0.0915, -0.0085), (-0.0860, -0.0125), (-0.0790, -0.0110)]
    b.profile("hammer", smooth(hp, 2, keep=(0, 1)), width=0.0080, mat='metal', bevel=0.0003, round=0.0020, node='anim_bolt')
    if not tac:
        pad = b.profile("spur", [(-0.0885, 0.0199), (-0.0975, 0.0209), (-0.1036, 0.0199), (-0.1046, 0.0174),
                                 (-0.0975, 0.0170), (-0.0890, 0.0180)], width=0.0124, mat='metal', bevel=0.0002,
                        round=0.0012, node='anim_bolt')
        b.cut(pad, boxes(b, "spur_chk", [((0.016, 0.0007, 0.0012), (0, -0.0915 - k * 0.0021, 0.0207 + (0.0004 if k < 3 else -0.0003 * (k - 2))))
                                         for k in range(6)]))
    else:
        b.cut(b.objs[-1], boxes(b, "bob_chk", [((0.010, 0.0006, 0.0012), (0, -0.0830 - k * 0.0018, 0.0172))
                                                for k in range(4)]))
    b.box("hammer_nose", (0.0030, 0.0020, 0.0030), (0, -0.0727, 0.0), mat='bare', bevel=0.0003, node='anim_bolt')

    # --- grip frame stub (inside the grip; visible as a bare grip frame when no grip is fitted)
    stub = [gsec(-0.004, 0.0130, -0.0170, 0.0150, 0.003, 0.005), gsec(0.050, 0.0125, -0.0160, 0.0140, 0.003, 0.005),
            gsec(0.058, 0.0110, -0.0145, 0.0120, 0.003, 0.004)]
    gst = b.loft("grip_stub", stub, loc=(0,) + A, rot=GRIP_ROT, mat='primary', segs=4, interp=2)
    b.cut(gst, cyls(b, "stub_hole", [(0.0022, 0.03, (0,) + G(0.035, -0.002), 'X')], segs=16))

    # --- sights / optic zone
    if tac:
        # integrated top-strap picatinny section with a low rear notch at its rear
        b.rail("strap_rail", 0.050, (0, -0.0575, TS_TOP - 0.0003), mat='metal')
        rs = b.profile("rear_notch", [(-0.0745, TS_TOP - 0.0005), (-0.0590, TS_TOP - 0.0005), (-0.0590, 0.0285),
                                      (-0.0700, 0.0292), (-0.0745, 0.0280)], width=0.0130, mat='metal', bevel=0.0002,
                       round=0.0014)
        b.cut(rs, b.box("notch_c", (0.0030, 0.030, 0.0050), (0, -0.0660, 0.0292), bevel=0))
        sight_z, optic_loc, optic_tags = 0.0270, (0, -0.0325, TS_TOP - 0.0003 + 0.0095), ["micro", "pic"]
        # lightening pockets on the frame flanks behind the shield
        for sx in (1, -1):
            if sx > 0:
                continue
            b.cut(fr, prisms(b, "pocket_%d" % sx, [(stad_pts(0.020, 0.0060), 0.0016, (sx * FW / 2, -0.0920, -0.0060), (-30, 0, 0))]))
    else:
        rs = b.profile("rear_sight", [(-0.0745, TS_TOP - 0.0005), (-0.0570, TS_TOP - 0.0005), (-0.0578, 0.0200),
                                      (-0.0620, 0.0228), (-0.0745, 0.0234)], width=0.0130, mat='metal', bevel=0.0002,
                       round=0.0014)
        b.cut(rs, b.box("notch_c", (0.0030, 0.030, 0.0050), (0, -0.0660, SIGHT_Z + 0.0025), bevel=0))
        b.cut(rs, boxes(b, "rs_serr", [((0.016, 0.0005, 0.0007), (0, -0.0745, 0.0190 + k * 0.0012), (45, 0, 0))
                                       for k in range(3)]))
        b.screw("windage", (0.0065, -0.0690, 0.0205), axis='X', r=0.0012, height=0.0005, kind='slot', mat='bare')
        b.box("rs_line", (0.0008, 0.0004, 0.0024), (0, -0.0746, 0.0215), mat='mark', bevel=0)
        sight_z, optic_loc, optic_tags = SIGHT_Z, (0, -0.0360, TS_TOP), ["micro"]
        # optic plate screw plugs on the strap
        for dy in (-0.0100, 0.0100):
            b.screw("plug_%d" % (dy > 0), (0, -0.0360 + dy, TS_TOP - 0.0003), axis='Z', r=0.0016, height=0.0005, kind='hex')

    # --- markings
    b.text("maker", "ORIN ARMS", 0.0026, (FW / 2 + 0.0008, -0.0860, -0.0030), side='right')
    b.text("model", "HALBERD R6" if not tac else "HALBERD R6-T", 0.0021, (FW / 2 + 0.0008, -0.0860, -0.0080), side='right')
    b.text("serial", "HR-60418", 0.0018, (-FW / 2 - 0.0001, -0.0300, -0.0440 + 0.0004), side='left')
    b.text("cal", ".44 HV", 0.0024, (-FW / 2 - 0.0001, -0.0960, -0.0030), side='left')

    # --- sockets & fx
    b.socket("barrel", (0, 0, 0), slot="barrel", tags=["revolver"],
             default="revolver_barrel_7" if tac else "revolver_barrel_5")
    b.socket("magazine", (0, CY, CZ), slot="magazine", tags=["revolver"], default="revolver_cyl_6")
    b.socket("grip", (0, GS[0], GS[1]), slot="grip", tags=["revolver"],
             default="revolver_grip_target" if not tac else "revolver_grip_boot")
    b.socket("optic", optic_loc, slot="optic", tags=optic_tags, default="opt_micro_dot" if tac else None)
    b.fx("eject", (0.032, CY, CZ))
    b.fx("sight", (0, -0.0640, sight_z))


@part(id="revolver_frame", name="Halberd R6 Frame", slot="receiver", base=BASE,
      props=dict(platform="REVOLVER", boltTravel=0.006),
      desc="Large-frame double-action revolver: full top strap, exposed hammer, adjustable rear sight.")
def revolver_frame(b):
    _frame(b)


@part(id="revolver_frame_tac", name="Halberd R6-T Frame", slot="receiver",
      base=dict(BASE, recoil=3.1, adsTime=0.165, mobility=1.02),
      props=dict(platform="REVOLVER", boltTravel=0.005),
      desc="Tactical frame: top-strap picatinny section, bobbed snag-free hammer, lightening cut.")
def revolver_frame_tac(b):
    _frame(b, tac=True)


# ============================================================================ BARRELS
def _crown(b, L, r=0.0105, bore=0.0056):
    cr = b.lathe("crown", [(L - 0.004, r), (L - 0.0006, r), (L, r - 0.0012), (L, bore + 0.0016)], mat='metal', segs=32)
    b.cut(cr, b.lathe("bore", [(L - 0.010, bore), (L - 0.0012, bore), (L + 0.001, bore + 0.0018)], segs=20))


def _front_sight(b, yf, base_z, top=0.0228, w=0.0034, ramp=False):
    if ramp:
        pts = [(yf + 0.004, base_z - 0.0005), (yf - 0.016, base_z - 0.0005), (yf - 0.004, top - 0.0004),
               (yf + 0.001, top), (yf + 0.004, top - 0.001)]
    else:
        pts = [(yf + 0.0045, base_z - 0.0005), (yf - 0.0090, base_z - 0.0005), (yf - 0.0040, top),
               (yf + 0.0040, top)]
    fs = b.profile("front_sight", pts, width=w, mat='metal', bevel=0.0002, round=min(0.0010, w * 0.3))
    if ramp:
        b.cut(fs, boxes(b, "fs_serr", [((w + 0.002, 0.0005, 0.0010), (0, yf - 0.012 + k * 0.0024, base_z + 0.0012 + k * 0.0016), (-35, 0, 0))
                                       for k in range(4)]))
    b.box("fs_insert", (w + 0.0002, 0.0012, 0.0030), (0, yf - 0.0030, top - 0.0028), rot=(-20, 0, 0), mat='accent', bevel=0.0002)


@part(id="revolver_barrel_3", name="3\" Snub Barrel", slot="barrel", fits=["revolver"],
      mods=dict(range=-0.30, velocity=-0.12, spread=0.15, recoil=0.10, loudness=0.08, adsTime=-0.12, mobility=0.08),
      desc="Short round barrel with a half-length ejector shroud and serrated ramp front sight.")
def revolver_barrel_3(b):
    L = 0.0655
    b.lathe("tube", [(0.0, 0.0108), (0.0035, 0.0108), (0.0050, 0.0104), (L - 0.004, 0.0104)], mat='primary', segs=32)
    _crown(b, L, r=0.0104)
    # top rib (low) carrying the ramp sight
    b.loft("rib", [dict(y=0.0, w=0.0100, h=0.0090, z=0.0130, rt=0.0025, rb=0.001),
                   dict(y=L - 0.004, w=0.0086, h=0.0070, z=0.0120, rt=0.0022, rb=0.001)], mat='primary', segs=4, interp=1)
    _front_sight(b, L - 0.0040, 0.0155, top=0.0218, w=0.0040, ramp=True)
    # half-length ejector shroud, swept down into the barrel
    lug = b.loft("shroud", [dict(y=0.0, w=0.0160, h=0.0215, z=-0.0130, rt=0.004, rb=0.0075),
                            dict(y=0.032, w=0.0160, h=0.0215, z=-0.0130, rt=0.004, rb=0.0075),
                            dict(y=0.046, w=0.0150, h=0.0190, z=-0.0118, rt=0.004, rb=0.0070),
                            dict(y=0.0505, w=0.0130, h=0.0140, z=-0.0098, rt=0.004, rb=0.0060)],
                 mat='primary', segs=5, interp=2)
    b.cut(lug, b.cyl("rod_hole", 0.0034, 0.010, (0, 0.0505, CZ), segs=16, bevel=0))
    # exposed ejector rod tip, knurled
    knurl = [(0.0470, 0.0026)]
    y = 0.0505
    while y < 0.0575:
        knurl += [(y, 0.0030), (y + 0.0004, 0.0027)]
        y += 0.0009
    knurl += [(0.0585, 0.0029), (0.0592, 0.0020)]
    b.lathe("rod_tip", knurl, loc=(0, 0, CZ), mat='bare', segs=16)
    b.cut(lug, prisms(b, "shroud_flats", [(stad_pts(0.030, 0.0060), 0.0016, (sx * 0.0080, 0.0200, -0.0150), (0, 0, 0))
                                          for sx in (1, -1)]))
    b.text("mark", "HALBERD .44", 0.0020, (-0.0108, 0.0280, 0.0008), side='left')
    b.fx("muzzle", (0, L, 0))


@part(id="revolver_barrel_5", name="5\" Vent-Rib Barrel", slot="barrel", fits=["revolver"],
      desc="Full-underlug 5-inch barrel with a ventilated sight rib and red-insert blade sight.")
def revolver_barrel_5(b):
    L = 0.1165
    b.lathe("tube", [(0.0, 0.0108), (0.0035, 0.0108), (0.0050, 0.0105), (L - 0.004, 0.0105)], mat='primary', segs=32)
    _crown(b, L)
    # full underlug: flat sides, rounded belly, chamfered nose
    lug = b.loft("lug", [dict(y=0.0, w=0.0180, h=0.0245, z=-0.0128, rt=0.003, rb=0.0080),
                         dict(y=L - 0.012, w=0.0180, h=0.0245, z=-0.0128, rt=0.003, rb=0.0080),
                         dict(y=L - 0.003, w=0.0172, h=0.0225, z=-0.0120, rt=0.003, rb=0.0076),
                         dict(y=L - 0.0005, w=0.0160, h=0.0200, z=-0.0110, rt=0.003, rb=0.0070)],
                 mat='primary', segs=5, interp=2)
    b.cut(lug, prisms(b, "lug_flute", [(stad_pts(L - 0.030, 0.0042), 0.0014, (sx * 0.0090, L / 2 + 0.002, -0.0175), (0, 0, 0))
                                       for sx in (1, -1)]))
    b.cyl("rod_plunger", 0.0022, 0.0010, (0, L - 0.0003, CZ), mat='bare', segs=16)
    # ventilated rib
    rib = b.loft("rib", [dict(y=0.0, w=0.0112, h=0.0085, z=0.01325, rt=0.0016, rb=0.001),
                         dict(y=L - 0.0025, w=0.0112, h=0.0085, z=0.01325, rt=0.0016, rb=0.001),
                         dict(y=L, w=0.0104, h=0.0075, z=0.0128, rt=0.0014, rb=0.001)], mat='primary', segs=3, interp=1)
    vents = [(stad_pts(0.0100, 0.0036), 0.016, (0, 0.012 + k * 0.0145, 0.0122), (0, 0, 0)) for k in range(7)]
    b.cut(rib, prisms(b, "vents", vents))
    b.cut(rib, boxes(b, "rib_serr", [((0.0090, 0.0006, 0.0008), (0, 0.004 + k * 0.0026, TS_TOP)) for k in range(40)]))
    _front_sight(b, L - 0.0060, TS_TOP, top=0.0228, w=0.0034)
    b.screw("fs_pin", (0.0017, L - 0.0090, 0.0195), axis='X', r=0.0008, height=0.0003, kind='slot', mat='bare')
    b.text("mark", "HALBERD R6  .44 HV", 0.0021, (-0.0091, 0.056, -0.0110), side='left')
    b.text("mark_r", "ORIN ARMS", 0.0021, (0.0091, 0.056, -0.0110), side='right')
    b.fx("muzzle", (0, L, 0))


@part(id="revolver_barrel_7", name="7\" Slab Shroud", slot="barrel", fits=["revolver"],
      mods=dict(range=0.25, velocity=0.08, spread=-0.12, recoil=-0.10, adsTime=0.12, mobility=-0.08),
      desc="Slab-sided full shroud with a top picatinny section, under-rail and threaded muzzle.")
def revolver_barrel_7(b):
    L = 0.1675
    BOT = -0.0262
    RAIL0, RAILL = 0.040, 0.070
    sh = b.loft("shroud", [dict(y=0.0, w=0.0222, h=TS_TOP - BOT, z=(TS_TOP + BOT) / 2, rt=0.0030, rb=0.0030),
                           dict(y=L - 0.008, w=0.0222, h=TS_TOP - BOT, z=(TS_TOP + BOT) / 2, rt=0.0030, rb=0.0030),
                           dict(y=L - 0.002, w=0.0216, h=TS_TOP - BOT - 0.0012, z=(TS_TOP + BOT) / 2, rt=0.0030, rb=0.0030),
                           dict(y=L, w=0.0204, h=TS_TOP - BOT - 0.0030, z=(TS_TOP + BOT) / 2, rt=0.0028, rb=0.0028)],
                mat='primary', segs=4, interp=2)
    # top chamfers along the full length (faceted slab look)
    b.cut(sh, boxes(b, "ch_top", [((0.0060, L + 0.01, 0.0060), (sx * 0.0111, L / 2, TS_TOP), (0, 45, 0)) for sx in (1, -1)]))
    # step-down for the top rail section
    b.cut(sh, b.box("rail_step", (0.030, RAILL + 0.002, 0.020), (0, RAIL0 + RAILL / 2, 0.0100 + 0.0100), bevel=0))
    # bore exit
    b.cut(sh, b.cyl("sh_bore", 0.0090, 0.012, (0, L, 0), segs=24, bevel=0))
    # angled panel breaks + emitter windows on both flanks (separate cutters, never merged when they could overlap)
    for sx in (1, -1):
        b.cut(sh, boxes(b, "breaks_%d" % sx, [((0.0016, 0.0009, 0.040), (sx * 0.0111, 0.020 + k * 0.046, -0.0040), (-28, 0, 0))
                                               for k in range(4)]))
        b.cut(sh, prisms(b, "emit_cut_%d" % sx, [(stad_pts(0.0200, 0.0042), 0.0024, (sx * 0.0111, 0.044 + k * 0.046, -0.0175), (0, 0, 0))
                                                 for k in range(2)]))
        prisms(b, "emit_%d" % sx, [(stad_pts(0.0196, 0.0038), 0.0010, (sx * 0.0103, 0.044 + k * 0.046, -0.0175), (0, 0, 0))
                                   for k in range(2)], mat='emit')
        for k in range(4):
            b.screw("scr_%d_%d" % (sx, k), (sx * 0.0111, 0.006 + k * 0.046, 0.0070), axis='X' if sx > 0 else '-X',
                    r=0.0016, height=0.0006, kind='torx')
    # ejector-rod channel slot underneath + lower lightening grooves
    b.cut(sh, prisms(b, "belly_grv", [(stad_pts(0.090, 0.0040), 0.0016, (0, 0.070, BOT), (0, 90, 0))]))
    # top pic rail section + under rail
    b.rail("top_rail", RAILL - 0.002, (0, RAIL0 + 0.001, 0.0100), mat='metal')
    b.rail("under_rail", 0.040, (0, L - 0.052, BOT + 0.0003), rot=(0, 180, 0), mat='metal')
    # front sight on the shroud nose, behind the threaded tip
    _front_sight(b, L - 0.0060, TS_TOP, top=0.0232, w=0.0036)
    # threaded muzzle with knurled protector cap
    T0 = L - 0.002
    pts = [(T0, 0.0084)]
    y = T0 + 0.001
    while y < T0 + 0.0040:
        pts += [(y, 0.0080), (y + 0.0004, 0.0086)]
        y += 0.0008
    b.lathe("threads", pts, mat='bare', segs=24)
    cap = [(T0 + 0.0040, 0.0086), (T0 + 0.0046, 0.0100)]
    y = T0 + 0.0054
    while y < T0 + 0.0115:
        cap += [(y, 0.0100), (y + 0.0004, 0.0094), (y + 0.0008, 0.0100)]
        y += 0.0012
    TIP = T0 + 0.0135
    cap += [(TIP - 0.0012, 0.0100), (TIP, 0.0090)]
    c = b.lathe("thread_cap", cap, mat='metal', segs=32)
    b.cut(c, b.cyl("cap_bore", 0.0056, 0.010, (0, TIP, 0), segs=20, bevel=0))
    b.text("mark", "HALBERD R6  LR", 0.0024, (-0.0112, 0.110, 0.0045), side='left')
    b.socket("optic_front", (0, RAIL0 + RAILL / 2, 0.0100 + 0.0095), slot="optic", tags=["micro", "pic"])
    b.socket("accessory", (0, L - 0.032, BOT + 0.0003 - 0.0095), slot="accessory", tags=["pistol_rail"],
             rot=(0, 180, 0))
    b.socket("muzzle", (0, TIP, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, TIP, 0))


# ============================================================================ CYLINDERS
def _cylinder(b, n, fluted=True, mat='metal', cal=44, mark=None):
    h = CLEN / 2
    R = CR
    body = b.lathe("cyl", [(-h, R - 0.0010), (-h + 0.0010, R), (h - 0.0030, R), (h - 0.0004, R - 0.0018), (h, R - 0.0030)],
                   mat=mat, segs=72)
    if cal == 44:
        r_ch, r_rim, r_case, r_bul, rim_t = 0.0059, 0.0064, 0.0057, 0.0055, 0.0014
    else:
        r_ch, r_rim, r_case, r_bul, rim_t = 0.0050, 0.0054, 0.0048, 0.0045, 0.0012
    angs = [math.radians(90 + k * 360.0 / n) for k in range(n)]
    pos = [(BC * math.cos(a), BC * math.sin(a)) for a in angs]
    # chambers (non-overlapping, one cutter object)
    b.cut(body, cyls(b, "chambers", [(r_ch, CLEN + 0.004, (x, 0, z), 'Y') for x, z in pos], segs=20))
    if cal == 44:   # individual rim counterbores
        b.cut(body, cyls(b, "rims", [(r_rim + 0.0002, 0.0036, (x, -h, z), 'Y') for x, z in pos], segs=20))
    else:           # moon-clip recess
        b.cut(body, b.tube("moon", BC + r_rim + 0.0004, BC - r_rim - 0.0004, 0.0028, (0, -h, 0), segs=64, bevel=0))
    # extractor star recess + star
    b.cut(body, b.cyl("star_rec", 0.0082 if cal == 44 else 0.0088, 0.0030, (0, -h, 0), segs=32, bevel=0))
    star = b.cyl("star", 0.0080 if cal == 44 else 0.0086, 0.0014, (0, -h + 0.0008, 0), mat='bare', segs=32, bevel=0.0002)
    b.cut(star, cyls(b, "star_notch", [(r_case + 0.0002, 0.004, (x, -h, z), 'Y') for x, z in pos], segs=16))
    b.cyl("center_pin", 0.0024, 0.0012, (0, -h + 0.0012, 0), mat='metal', segs=16)
    # front: yoke bore with the ejector-rod collar
    b.cut(body, b.cyl("yoke", 0.0042, 0.006, (0, h, 0), segs=24, bevel=0))
    b.tube("collar", 0.0040, 0.0026, 0.0050, (0, h - 0.0028, 0), mat='bare', segs=20)
    # cylinder-stop notches with lead-in grooves (over each chamber)
    notches = []
    for a in angs:
        d = math.degrees(a)
        notches.append(((0.0034, 0.0050, 0.0020), ((R + 0.0002) * math.cos(a), -h + 0.0080, (R + 0.0002) * math.sin(a)), (0, 90 - d, 0)))
    b.cut(body, boxes(b, "stops", notches))
    leads = []
    for a in angs:
        a2 = a - math.radians(14)
        d = math.degrees(a2)
        leads.append(((0.0080, 0.0016, 0.0012), (R * math.cos(a2), -h + 0.0080, R * math.sin(a2)), (0, 90 - d, 0)))
    b.cut(body, boxes(b, "leads", leads))
    if fluted:
        fr = 0.0045 if n == 6 else 0.0034
        rad = R + (0.0010 if n == 6 else 0.0016)
        for k, a in enumerate(angs):
            a2 = a + math.pi / n
            b.cut(body, capsule(b, "flute%d" % k, fr, 0.027, (rad * math.cos(a2), 0.0045, rad * math.sin(a2))))
    else:
        # heavy cylinder: two shallow relief bands
        b.cut(body, b.tube("band_f", R + 0.002, R - 0.0006, 0.0018, (0, h - 0.0075, 0), segs=72, bevel=0))
        b.cut(body, b.tube("band_r", R + 0.002, R - 0.0006, 0.0018, (0, -h + 0.0140, 0), segs=72, bevel=0))
    if mark:
        b.text("mark", mark, 0.0020, (R * math.cos(angs[0] + math.pi / n) + 0.0001, 0.003,
                                      R * math.sin(angs[0] + math.pi / n)), side='right')
    # cartridges: case heads flush at the rear face, bullet noses visible 3 mm inside the chamber mouths
    for i, (x, z) in enumerate(pos):
        node = "round_%d" % i
        b.lathe("case%d" % i, [(-h + 0.0002, r_rim - 0.0003), (-h + 0.0004, r_rim), (-h + 0.0002 + rim_t, r_rim),
                               (-h + 0.0004 + rim_t, r_case - 0.0004), (-h + 0.0010 + rim_t, r_case), (h - 0.0110, r_case)],
                loc=(x, 0, z), mat='brass', segs=14, node=node)
        b.lathe("bullet%d" % i, [(h - 0.0111, r_bul), (h - 0.0080, r_bul), (h - 0.0050, r_bul * 0.78),
                                 (h - 0.0032, r_bul * 0.45), (h - 0.0030, 0.0004)], loc=(x, 0, z), mat='copper', segs=14,
                node=node)
        b.cyl("primer%d" % i, 0.0021 if cal == 44 else 0.0019, 0.0005, (x, -h + 0.00035, z), mat='bare', segs=12,
              bevel=0.0001, node=node)


CYL_DESC = "Origin on the cylinder axis; the app indexes it one chamber per shot."


@part(id="revolver_cyl_6", name="6rd Fluted Cylinder", slot="magazine", fits=["revolver"],
      props=dict(magSize=6, reloadTime=2.6, visibleRounds=6, cylinder=True),
      desc="Six-shot fluted .44 cylinder. " + CYL_DESC)
def revolver_cyl_6(b):
    _cylinder(b, 6, fluted=True, mat='metal')


@part(id="revolver_cyl_6_heavy", name="6rd Heavy Cylinder", slot="magazine", fits=["revolver"],
      props=dict(magSize=6, reloadTime=2.75, visibleRounds=6, cylinder=True),
      mods=dict(recoil=-0.06, mobility=-0.03, adsTime=0.03),
      desc="Unfluted heavy six-shot cylinder: extra mass soaks recoil, slower to swing. " + CYL_DESC)
def revolver_cyl_6_heavy(b):
    _cylinder(b, 6, fluted=False, mat='primary', mark="+P RATED")


@part(id="revolver_cyl_8", name="8rd .357 Cylinder", slot="magazine", fits=["revolver"],
      props=dict(magSize=8, reloadTime=2.9, visibleRounds=8, cylinder=True, caliber=".357"),
      mods=dict(damage=-0.18, recoil=-0.15, velocity=0.05),
      desc="Eight-shot .357 cylinder with a moon-clip recess: more shots, lighter hits. " + CYL_DESC)
def revolver_cyl_8(b):
    _cylinder(b, 8, fluted=True, mat='bare', cal=357)


# ============================================================================ GRIPS
def _grip_loft(b, name, keys, mat, segs=6, interp=3):
    loc = (0, A[0] - GS[0], A[1] - GS[1])
    return b.loft(name, [gsec(*k) for k in keys], loc=loc, rot=GRIP_ROT, mat=mat, segs=segs, interp=interp)


def _grip_x(keys, t, s):
    f, r, w, rf, rr = key_sec(keys, t)
    w2 = w / 2
    rf, rr = min(rf, w2), min(rr, w2)
    if s > f - rf:
        d = min(rf, s - (f - rf))
        return w2 - rf + math.sqrt(max(0.0, rf * rf - d * d))
    if s < r + rr:
        d = min(rr, (r + rr) - s)
        return w2 - rr + math.sqrt(max(0.0, rr * rr - d * d))
    return w2


def _side_grooves(b, target, keys, t0, t1, step, s_lo, s_hi, name, width=0.0018, depth=0.0034):
    """Horizontal (perpendicular to the grip axis) texture grooves on both flanks."""
    items = []
    t = t0
    while t <= t1 + 1e-9:
        f, r, w, rf, rr = key_sec(keys, t)
        a, c = max(s_lo, r + rr + 0.001), min(s_hi, f - rf - 0.001)
        if c - a > 0.006:
            x = _grip_x(keys, t, (a + c) / 2)
            for sx in (1, -1):
                y, z = GL(t, (a + c) / 2)
                items.append((stad_pts(c - a, width), depth, (sx * x, y, z), (-28.0, 0, 0)))
        t += step
    b.cut(target, prisms(b, name, items))


def _stipple(b, keys, t0, t1, s_lo, s_hi, name, step=0.0024, avoid=(), mat='rubber'):
    """Diamond stipple field on both flanks (flat zone of the grip section)."""
    st = []
    u = Vector((0.0, DIR[0], DIR[1]))
    t = t0
    row = 0
    while t <= t1:
        f, r, w, rf, rr = key_sec(keys, t)
        a, c = max(s_lo, r + rr * 0.6), min(s_hi, f - rf * 0.8)
        s0 = a + (step * 0.5 if row % 2 else 0.0)
        while s0 <= c:
            if all((t - at) ** 2 + (s0 - as_) ** 2 > ar ** 2 for at, as_, ar in avoid):
                x = _grip_x(keys, t, s0)
                y, z = GL(t, s0)
                for sx in (1, -1):
                    st.append(((sx * x, y, z), (sx, 0, 0), u))
            s0 += step
        t += step * 0.87
        row += 1
    return studs(b, name, st, mat=mat)


def _hand(b, keys):
    tm = keys[-1][0] * 0.48
    f, r, w, rf, rr = key_sec(keys, tm)
    y, z = GL(tm, (f + r) / 2)
    b.fx("hand_r", (0, y, z), rot=(-28.0, 0, 0))


_TK = [
    (0.000, 0.0190, -0.0210, 0.0310, 0.004, 0.010),
    (0.012, 0.0196, -0.0226, 0.0330, 0.006, 0.011),
    (0.025, 0.0168, -0.0236, 0.0335, 0.007, 0.012),
    (0.038, 0.0218, -0.0246, 0.0342, 0.008, 0.013),
    (0.052, 0.0178, -0.0252, 0.0345, 0.008, 0.013),
    (0.065, 0.0226, -0.0255, 0.0345, 0.008, 0.013),
    (0.078, 0.0182, -0.0254, 0.0340, 0.008, 0.013),
    (0.091, 0.0226, -0.0250, 0.0335, 0.008, 0.013),
    (0.103, 0.0222, -0.0240, 0.0328, 0.008, 0.012),
    (0.110, 0.0200, -0.0222, 0.0300, 0.007, 0.010),
    (0.1135, 0.0170, -0.0190, 0.0250, 0.006, 0.008),
]
TARGET_KEYS = [(k[0] * 0.90,) + k[1:] for k in _TK]


@part(id="revolver_grip_target", name="Target Grip", slot="grip", fits=["revolver"],
      mods=dict(recoil=-0.12, spread=-0.08, adsTime=0.06, mobility=-0.04),
      desc="Full-length target grip with finger grooves, palm swell and textured rubber flanks.")
def revolver_grip_target(b):
    g = _grip_loft(b, "grip", TARGET_KEYS, 'secondary', segs=6, interp=4)
    _stipple(b, TARGET_KEYS, 0.016, 0.094, -0.0125, 0.0115, "stipple", avoid=((0.031, -0.002, 0.0060),))
    # rubber backstrap pad (layered over the polymer shell)
    pad = []
    for (t, f, r, w, rf, rr) in TARGET_KEYS[1:-1]:
        pad.append(gsec(t, r + 0.0120, r - 0.0010, w - 0.0040, 0.001, rr + 0.0006))
    b.loft("pad", pad, loc=(0, A[0] - GS[0], A[1] - GS[1]), rot=GRIP_ROT, mat='rubber', segs=5, interp=3)
    # accent stripe along each flank + grip screw escutcheon
    for sx in (1, -1):
        items = []
        for k in range(10):
            t = 0.018 + k * 0.0080
            s = -0.0150
            x = _grip_x(TARGET_KEYS, t, s)
            y, z = GL(t, s)
            items.append(((0.0008, 0.0016, 0.0090), (sx * (x + 0.0001), y, z), (-28.0, 0, 0)))
        boxes(b, "stripe_%d" % sx, items, mat='accent', bevel=0.0002)
    y, z = GL(0.031, -0.002)
    x = _grip_x(TARGET_KEYS, 0.031, -0.002)
    for sx in (1, -1):
        b.cyl("escut_%d" % sx, 0.0040, 0.0010, (sx * (x - 0.0001), y, z), axis='X', mat='metal', segs=20, bevel=0.0003)
    b.screw("grip_scr", (x + 0.0004, y, z), axis='X', r=0.0024, height=0.0008, kind='slot', mat='bare')
    b.text("logo", "ORIN", 0.0020, (_grip_x(TARGET_KEYS, 0.0985, -0.001) + 0.0001,) + GL(0.0985, -0.001), side='right')
    _hand(b, TARGET_KEYS)


BOOT_KEYS = [
    (0.000, 0.0190, -0.0210, 0.0315, 0.005, 0.010),
    (0.012, 0.0186, -0.0226, 0.0330, 0.007, 0.011),
    (0.026, 0.0168, -0.0232, 0.0336, 0.008, 0.012),
    (0.040, 0.0200, -0.0234, 0.0336, 0.009, 0.012),
    (0.054, 0.0186, -0.0226, 0.0322, 0.009, 0.012),
    (0.064, 0.0164, -0.0204, 0.0296, 0.009, 0.011),
    (0.0700, 0.0124, -0.0160, 0.0236, 0.009, 0.009),
]


@part(id="revolver_grip_boot", name="Compact Boot Grip", slot="grip", fits=["revolver"],
      mods=dict(recoil=0.08, spread=0.05, adsTime=-0.05, mobility=0.04),
      desc="Short round-butt rubber boot grip: quick and snag-free, harder to control.")
def revolver_grip_boot(b):
    g = _grip_loft(b, "grip", BOOT_KEYS, 'rubber', segs=6, interp=4)
    _stipple(b, BOOT_KEYS, 0.008, 0.060, -0.0150, 0.0130, "pebble", step=0.0022, avoid=((0.036, 0.0, 0.0050),))
    # finger-groove front strap rib (secondary polymer insert)
    y, z = GL(0.036, 0.0)
    for sx in (1, -1):
        b.cyl("boot_core_%d" % sx, 0.0040, 0.0010, (sx * (_grip_x(BOOT_KEYS, 0.036, 0.0) - 0.0001), y, z), axis='X',
              mat='secondary', segs=20, bevel=0.0003)
    b.screw("boot_scr", (_grip_x(BOOT_KEYS, 0.036, 0.0) + 0.0004, y, z), axis='X', r=0.0022, height=0.0007, kind='slot', mat='bare')
    y, z = GL(0.0703, -0.002)
    b.cyl("lanyard", 0.0030, 0.0008, (0, y, z), axis='Z', mat='metal', segs=16, rot=(-28.0, 0, 0))
    _hand(b, BOOT_KEYS)


PANEL_CORE = [
    (0.000, 0.0190, -0.0210, 0.0240, 0.003, 0.007),
    (0.020, 0.0188, -0.0226, 0.0240, 0.003, 0.008),
    (0.050, 0.0192, -0.0236, 0.0240, 0.003, 0.008),
    (0.080, 0.0198, -0.0240, 0.0240, 0.003, 0.008),
    (0.098, 0.0202, -0.0240, 0.0240, 0.003, 0.007),
    (0.1020, 0.0198, -0.0236, 0.0225, 0.0025, 0.006),
]


@part(id="revolver_grip_panel", name="Slim Panel Grip", slot="grip", fits=["revolver"],
      mods=dict(recoil=0.04, adsTime=-0.03, mobility=0.02, spread=0.02),
      desc="Classic square-butt grip frame with slim checkered side panels: fast and flat, more felt recoil.")
def revolver_grip_panel(b):
    core = _grip_loft(b, "core", PANEL_CORE, 'primary', segs=5, interp=3)
    b.cut(core, b.box("butt_ch", (0.04, 0.004, 0.004), (0,) + GL(0.1020, 0.0198), rot=(-28 + 45, 0, 0), bevel=0))
    for sx in (1, -1):
        pk = []
        for (t, f, r, w, rf, rr) in [(0.004, 0.0160, -0.0180, 0, 0, 0), (0.020, 0.0160, -0.0196, 0, 0, 0),
                                     (0.050, 0.0164, -0.0206, 0, 0, 0), (0.080, 0.0170, -0.0210, 0, 0, 0),
                                     (0.094, 0.0172, -0.0210, 0, 0, 0)]:
            pk.append(dict(y=t, w=0.0034, h=f - r, z=(f + r) / 2, r=0.0016))
        pnl = b.loft("panel_%d" % sx, pk, loc=(sx * 0.0124, A[0] - GS[0], A[1] - GS[1]), rot=GRIP_ROT,
                     mat='secondary', segs=4, interp=3, bevel=0.0004)
        # diamond checkering field on the flat of the panel
        st = []
        u = Vector((0.0, DIR[0], DIR[1]))
        t = 0.012
        row = 0
        while t <= 0.086:
            s0 = -0.0150 + (0.0012 if row % 2 else 0.0)
            while s0 <= 0.0110:
                if (t - 0.045) ** 2 + (s0 + 0.002) ** 2 > 0.0062 ** 2:
                    y, z = GL(t, s0)
                    st.append(((sx * 0.0141, y, z), (sx, 0, 0), u))
                s0 += 0.0024
            t += 0.0021
            row += 1
        studs(b, "chk_%d" % sx, st)
        # border: smooth un-checkered rim is restored by a thin frame around the panel
        y, z = GL(0.045, -0.002)
        b.cyl("medal_%d" % sx, 0.0045, 0.0010, (sx * 0.0141, y, z), axis='X', mat='metal', segs=24, bevel=0.0003)
    b.screw("panel_scr", (0.0146, y, z), axis='X', r=0.0026, height=0.0007, kind='slot', mat='bare')
    _hand(b, PANEL_CORE)


# ============================================================================ PORTED BULL BARREL (4th barrel)
@part(id="revolver_barrel_6_ported", name="6\" Ported Bull Barrel", slot="barrel", fits=["revolver"],
      mods=dict(range=0.14, velocity=0.05, spread=-0.08, recoil=-0.16, loudness=0.14, adsTime=0.10, mobility=-0.06),
      desc="Fluted 6-inch bull barrel with a swept underlug, solid sight rib and an integral six-port compensator.")
def revolver_barrel_6_ported(b):
    L = 0.1500
    C0 = L - 0.0320                     # start of the compensator
    RBULL, RC = 0.0118, 0.0130
    tube = b.lathe("tube", [(0.0, 0.0108), (0.0035, 0.0108), (0.0050, RBULL), (C0 + 0.002, RBULL)], mat='primary', segs=32)
    for k, a in enumerate((22.0, -22.0, 158.0, 202.0)):
        ra = math.radians(a)
        rad = RBULL + 0.0010
        b.cut(tube, capsule(b, "flute%d" % k, 0.0024, 0.0800, (rad * math.cos(ra), 0.0620, rad * math.sin(ra))))
    # underlug: full height over the ejector rod, then swept up into the barrel
    lug = b.loft("lug", [dict(y=0.0, w=0.0180, h=0.0245, z=-0.0128, rt=0.003, rb=0.0080),
                         dict(y=0.0460, w=0.0180, h=0.0245, z=-0.0128, rt=0.003, rb=0.0080),
                         dict(y=0.0750, w=0.0172, h=0.0190, z=-0.0100, rt=0.003, rb=0.0076),
                         dict(y=0.1000, w=0.0150, h=0.0125, z=-0.0068, rt=0.003, rb=0.0066),
                         dict(y=C0 - 0.0020, w=0.0100, h=0.0060, z=-0.0040, rt=0.002, rb=0.0030)],
                 mat='primary', segs=5, interp=3)
    b.cut(lug, prisms(b, "lug_flute", [(stad_pts(0.0400, 0.0042), 0.0014, (sx * 0.0090, 0.0280, -0.0185), (0, 0, 0))
                                       for sx in (1, -1)]))
    for sx in (1, -1):
        b.screw("lug_scr_%d" % sx, (sx * 0.0089, 0.0560, -0.0150), axis='X' if sx > 0 else '-X', r=0.0015,
                height=0.0006, kind='hex')
    # solid sight rib, ramped down into the compensator, with grooved flanks
    rib = b.loft("rib", [dict(y=0.0, w=0.0112, h=0.0085, z=0.01325, rt=0.0016, rb=0.001),
                         dict(y=C0 - 0.0140, w=0.0112, h=0.0085, z=0.01325, rt=0.0016, rb=0.001),
                         dict(y=C0 - 0.0040, w=0.0104, h=0.0060, z=0.0120, rt=0.0014, rb=0.001),
                         dict(y=C0 + 0.0050, w=0.0090, h=0.0030, z=0.0111, rt=0.0010, rb=0.001)],
                 mat='primary', segs=3, interp=1)
    b.cut(rib, boxes(b, "rib_serr", [((0.0090, 0.0006, 0.0008), (0, 0.004 + k * 0.0026, TS_TOP)) for k in range(37)]))
    b.cut(rib, prisms(b, "rib_grv", [(stad_pts(C0 - 0.0300, 0.0018), 0.0012, (sx * 0.0056, (C0 - 0.0160) / 2 + 0.002, 0.0142), (0, 0, 0))
                                     for sx in (1, -1)]))
    # compensator: flat-sided block, expansion chamber, V of three ports each side of the sight
    comp = b.lathe("comp", [(C0, RBULL - 0.0004), (C0 + 0.0025, RC), (L - 0.0016, RC), (L, RC - 0.0014), (L, 0.0074)],
                   mat='primary', segs=40)
    b.cut(comp, boxes(b, "comp_flats", [((0.0040, 0.0240, 0.0200), (sx * (RC + 0.0008), C0 + 0.0170, 0)) for sx in (1, -1)]))
    b.cut(comp, b.cyl("chamber", 0.0080, 0.0220, (0, L - 0.0160, 0), segs=24, bevel=0))
    b.cut(comp, b.lathe("bore", [(C0 - 0.002, 0.0056), (L - 0.0012, 0.0056), (L + 0.001, 0.0074)], segs=20))
    ports = []
    for sx in (1, -1):
        a = sx * 40.0
        ra = math.radians(a)
        for k in range(3):
            ports.append((stad_pts(0.0085, 0.0032), 0.0120, (RC * math.sin(ra), L - 0.0235 + k * 0.0070, RC * math.cos(ra)),
                          (90, a - 90, 0)))
    b.cut(comp, prisms(b, "ports", ports))
    b.screw("comp_scr", (0, C0 + 0.0080, -RC + 0.0002), axis='-Z', r=0.0018, height=0.0008, kind='hex')
    _front_sight(b, L - 0.0060, RC, top=0.0228, w=0.0034)
    b.text("mark", "HALBERD R6  MATCH", 0.0020, (-0.0091, 0.0270, -0.0095), side='left')
    b.text("mark_r", "PORTED", 0.0020, (RC - 0.0012, C0 + 0.0170, 0.0), side='right')
    b.fx("muzzle", (0, L, 0))


# ============================================================================ BIRD'S-HEAD GRIP (4th grip)
BIRD_KEYS = [
    (0.000, 0.0190, -0.0210, 0.0300, 0.004, 0.009),
    (0.012, 0.0186, -0.0226, 0.0316, 0.006, 0.011),
    (0.028, 0.0168, -0.0222, 0.0322, 0.008, 0.012),
    (0.044, 0.0176, -0.0198, 0.0318, 0.009, 0.012),
    (0.058, 0.0212, -0.0165, 0.0308, 0.010, 0.013),
    (0.069, 0.0256, -0.0075, 0.0290, 0.011, 0.013),
    (0.077, 0.0280, 0.0030, 0.0250, 0.010, 0.011),
    (0.082, 0.0276, 0.0115, 0.0200, 0.007, 0.007),
]


@part(id="revolver_grip_birdshead", name="Bird's-Head Walnut Grip", slot="grip", fits=["revolver"],
      mods=dict(adsTime=-0.07, mobility=0.05, spread=0.08, recoil=0.03),
      desc="Slim walnut bird's-head grip with a steel butt ferrule: rolls in the hand and points fast, vague on target.")
def revolver_grip_birdshead(b):
    K = BIRD_KEYS
    g = _grip_loft(b, "grip", K, 'wood', segs=6, interp=4)
    # chequered panel with a cut border line above and below
    _stipple(b, K, 0.0150, 0.0560, -0.0120, 0.0100, "chequer", step=0.0021, avoid=((0.0300, -0.0020, 0.0058),), mat='wood')
    for i, t in enumerate((0.0115, 0.0600)):
        _side_grooves(b, g, K, t, t, 1.0, -0.0135, 0.0115, "border%d" % i, width=0.0018, depth=0.0044)
    # brass wire inlaid in the border grooves so the panel outline reads against the walnut
    inlay = []
    for t in (0.0115, 0.0600):
        f, r, w, rf, rr = key_sec(K, t)
        a, c = max(-0.0135, r + rr + 0.001), min(0.0115, f - rf - 0.001)
        x = _grip_x(K, t, (a + c) / 2)
        y, z = GL(t, (a + c) / 2)
        for sx in (1, -1):
            inlay.append((stad_pts(c - a - 0.0006, 0.0012), 0.0010, (sx * (x - 0.0012), y, z), (-28.0, 0, 0)))
    prisms(b, "inlay", inlay, mat='brass')
    # medallion + grip screw
    y, z = GL(0.0300, -0.0020)
    x = _grip_x(K, 0.0300, -0.0020)
    for sx in (1, -1):
        b.cyl("medal_%d" % sx, 0.0042, 0.0010, (sx * (x - 0.0001), y, z), axis='X', mat='metal', segs=24, bevel=0.0003)
    b.screw("grip_scr", (x + 0.0004, y, z), axis='X', r=0.0024, height=0.0008, kind='slot', mat='bare')
    # steel butt ferrule wrapping the beak, with a lanyard ring
    cap = []
    for t in (0.0735, 0.0770, 0.0805):
        f, r, w, rf, rr = key_sec(K, t)
        cap.append((t, f + 0.0007, r - 0.0007, w + 0.0014, rf + 0.0007, rr + 0.0007))
    f, r, w, rf, rr = key_sec(K, 0.0820)
    cap.append((0.0832, f + 0.0002, r - 0.0002, w + 0.0004, rf + 0.0006, rr + 0.0006))
    cap.append((0.0850, f - 0.0022, r + 0.0022, w - 0.0050, rf, rr))
    _grip_loft(b, "ferrule", cap, 'metal', segs=6, interp=2)
    y, z = GL(0.0862, (f + r) / 2)
    b.tube("lanyard", 0.0042, 0.0028, 0.0022, (0, y, z), axis='X', mat='bare', segs=20)
    _hand(b, K)
