"""Rotary minigun platform (group `minigun`): the Hadrian Rotary Arms RM-6 "Thresher", a hand-carried six-barrel
electric rotary gun in 7.1x52 mm (fictional).

Receiver datum (origin = ROTATION AXIS of the barrel cluster at the receiver's front face, body to -Y):
    rotor housing   y [-0.152, 0]      round, r = 55 mm (front flange r 59, nose r 50.5)
    gearbox         y [-0.240, -0.146] 96 x 100 mm rounded block, rear plate to y = -0.247
    rear grip       tang y [-0.350, -0.244] at z ~ +0.016; raked pistol grip below it, knuckle bow back to the gearbox
    top pylon       y [-0.238, -0.142], top z = 0.130 with a short rail (top surface z = 0.1395); the carry handle
                    bar runs forward from it at z = 0.112 to a post on the housing
    feeder          left side, drum axis (x -0.076, z +0.008); belt mouth faces DOWN at x = -0.078, z = -0.035
    motor           upper right, axis (x +0.066, z +0.040); battery under the gearbox, cable on the right
    ammo mount      socket (0, -0.085, -0.063) on the shoe under the housing

Ammunition containers (origin = that socket) hang below, offset to the left; the exposed belt rises vertically at
local x = -0.078 into the feeder mouth (cartridges along Y, case heads at local y = -0.035).
Barrel clusters: everything is node `anim_spin`, centred on x = 0, z = 0. Rotating envelope r <= 45 mm.
Front guards: collar r_in 47 mm, everything forward of it stays outside r = 49 mm.
"""
import math
import bmesh
from mathutils import Vector
from lib import part, _xf


# ============================================================================ helpers
def mbox(b, name, boxes, mat='metal', bevel=0.0004, node=None):
    """Many boxes in ONE mesh object. boxes = [(size, loc[, rot]), ...]."""
    bm = bmesh.new()
    for bx in boxes:
        size, loc = bx[0], bx[1]
        rot = bx[2] if len(bx) > 2 else (0, 0, 0)
        res = bmesh.ops.create_cube(bm, size=1.0)
        vs = res['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def mcyl(b, name, cyls, mat='metal', segs=12, bevel=0.0, node=None, axis='X'):
    """Many cylinders in one mesh. cyls = [(r, length, loc), ...]; axis 'X', 'Y' or 'Z'."""
    rot = {'X': (0, 90, 0), 'Y': (-90, 0, 0), 'Z': (0, 0, 0)}[axis]
    bm = bmesh.new()
    for r, ln, loc in cyls:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=ln)
        bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def mtube(b, name, tubes, mat='metal', segs=18, node=None):
    """Many hollow tubes along Y in one mesh. tubes = [(r, r_in, y0, y1, x, z), ...]."""
    bm = bmesh.new()
    for r, ri, y0, y1, x, z in tubes:
        rings = []
        for rad, y in ((r, y0), (r, y1), (ri, y1), (ri, y0)):
            rings.append([bm.verts.new((x + rad * math.cos(2 * math.pi * i / segs), y,
                                        z + rad * math.sin(2 * math.pi * i / segs))) for i in range(segs)])
        for k in range(4):
            a, c = rings[k], rings[(k + 1) % 4]
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((a[i], a[j], c[j], c[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def sweep(b, name, pts, r, mat='metal', segs=10, node=None, closed=False, smooth=2):
    """Round bar along a 3D polyline (corners rounded by `smooth` Chaikin passes)."""
    P = [Vector(p) for p in pts]
    for _ in range(smooth):
        Q = []
        n = len(P)
        if closed:
            for i in range(n):
                a, c = P[i], P[(i + 1) % n]
                Q += [a * 0.75 + c * 0.25, a * 0.25 + c * 0.75]
        else:
            Q.append(P[0])
            for i in range(n - 1):
                a, c = P[i], P[i + 1]
                Q += [a * 0.75 + c * 0.25, a * 0.25 + c * 0.75]
            Q.append(P[-1])
        P = Q
    n = len(P)
    T = []
    for i in range(n):
        if closed:
            t = P[(i + 1) % n] - P[i - 1]
        else:
            t = P[min(n - 1, i + 1)] - P[max(0, i - 1)]
        T.append(t.normalized())
    ref = Vector((1, 0, 0)) if abs(T[0].x) < 0.9 else Vector((0, 0, 1))
    N = (ref - T[0] * ref.dot(T[0])).normalized()
    bm = bmesh.new()
    rings = []
    for i in range(n):
        N = (N - T[i] * N.dot(T[i])).normalized()
        B = T[i].cross(N)
        rings.append([bm.verts.new(P[i] + N * (r * math.cos(2 * math.pi * k / segs)) + B * (r * math.sin(2 * math.pi * k / segs)))
                      for k in range(segs)])
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
    for a, c in pairs:
        for k in range(segs):
            j = (k + 1) % segs
            bm.faces.new((a[k], a[j], c[j], c[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def fillet(pts, r=0.002, n=3, min_turn=6.0):
    """Round the corners of a 2D polygon. pts = [(u, v) or (u, v, r_corner), ...]."""
    P = [Vector((p[0], p[1])) for p in pts]
    R = [(p[2] if len(p) > 2 else r) for p in pts]
    out = []
    N = len(P)
    for i in range(N):
        p, a, c = P[i], P[i - 1], P[(i + 1) % N]
        u, v = a - p, c - p
        lu, lv = u.length, v.length
        if R[i] <= 0 or lu < 1e-9 or lv < 1e-9:
            out.append((p.x, p.y)); continue
        u, v = u / lu, v / lv
        ang = math.acos(max(-1.0, min(1.0, u.dot(v))))
        if math.pi - ang < math.radians(min_turn):
            out.append((p.x, p.y)); continue
        t = min(R[i] / math.tan(ang / 2), 0.45 * lu, 0.45 * lv)
        p0, p2 = p + u * t, p + v * t
        for k in range(n + 1):
            s = k / n
            q = (1 - s) ** 2 * p0 + 2 * (1 - s) * s * p + s * s * p2
            out.append((q.x, q.y))
    return out


def rrect(y0, y1, z0, z1, r):
    return fillet([(y0, z0), (y1, z0), (y1, z1), (y0, z1)], r)


def side(b, name, pts, width, r=0.002, x=0.0, mat='primary', bevel=None, round=0.0, node=None, n=3):
    """Side-silhouette part with filleted corners, optionally pillowed."""
    if bevel is None:
        bevel = 0.0 if round > 0 else 0.0008
    return b.profile(name, fillet(pts, r, n), width, loc=(x, 0, 0), mat=mat, bevel=bevel, round=round, node=node)


def mslot(b, name, slots, mat='metal', bevel=0.0, node=None, segs=6):
    """Many stadium slots in one mesh. slot = (length, width, depth, loc[, rot]); local length along Y,
    width along Z, depth along X, then rotated by rot (degrees) and moved to loc."""
    bm = bmesh.new()
    for sl in slots:
        L, W, D, loc = sl[:4]
        rot = sl[4] if len(sl) > 4 else (0, 0, 0)
        r = W / 2
        half = max(0.0, L / 2 - r)
        pts = [(half + r * math.cos(-math.pi / 2 + math.pi * k / segs), r * math.sin(-math.pi / 2 + math.pi * k / segs))
               for k in range(segs + 1)]
        pts2 = [(-half + r * math.cos(math.pi / 2 + math.pi * k / segs), r * math.sin(math.pi / 2 + math.pi * k / segs))
                for k in range(segs + 1)]
        if half < 1e-7:
            pts2 = pts2[1:-1]
        pts += pts2
        v0 = [bm.verts.new((-D / 2, y, z)) for (y, z) in pts]
        v1 = [bm.verts.new((D / 2, y, z)) for (y, z) in pts]
        n = len(pts)
        bm.faces.new(v0)
        bm.faces.new(list(reversed(v1)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
        bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=v0 + v1)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def zloft(b, name, sections, yc, xc=0.0, mat='primary', bevel=0.0008, segs=6, interp=3, node=None):
    """Loft running up the Z axis (sections keyed by world z, ascending), centred at (xc, yc).
    Each section: dict(z=, w= (X width), d= (Y depth), r=, ry=0 (y offset))."""
    secs = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('ry', 0.0)) for s in sections]
    return b.loft(name, secs, loc=(xc, yc, 0), rot=(90, 0, 0), mat=mat, bevel=bevel, segs=segs, interp=interp, node=node)


def strap(b, name, path, th, width, mat='metal', round=0.002, node=None):
    """Flat bar bent along a (y, z) path: thickness th in the YZ plane, `width` across X."""
    P = [Vector(p) for p in path]
    n = len(P)
    L, Rr = [], []
    for i in range(n):
        t = (P[min(n - 1, i + 1)] - P[max(0, i - 1)]).normalized()
        nr = Vector((-t.y, t.x))
        L.append(P[i] + nr * th / 2)
        Rr.append(P[i] - nr * th / 2)
    pts = [(p.x, p.y) for p in L] + [(p.x, p.y) for p in reversed(Rr)]
    return b.profile(name, pts, width, mat=mat, bevel=0.0, round=round, node=node)


def arc_path(pts, n=5):
    """Chaikin-smoothed 2D path (keeps the end points)."""
    P = [Vector(p) for p in pts]
    for _ in range(1):
        Q = [P[0]]
        for i in range(len(P) - 1):
            a, c = P[i], P[i + 1]
            Q += [a * 0.75 + c * 0.25, a * 0.25 + c * 0.75]
        Q.append(P[-1])
        P = Q
    return [(p.x, p.y) for p in P]


def radial(R, a_deg):
    """(x, z) at radius R, angle measured from +Z toward +X."""
    a = math.radians(a_deg)
    return R * math.sin(a), R * math.cos(a)


# ============================================================================ belt (container-local)
# Container origin = receiver socket (0, -0.085, -0.063). The belt rises vertically into the feeder mouth.
BX = -0.078                 # x of the belt column
B_HEAD = -0.035             # case heads (cartridges along +Y)
B_TOP = 0.034               # z of round_0 (inside the feeder mouth)
B_PITCH = 0.0125
_S = 1.25
CASE = [(y * _S, r * _S) for (y, r) in [(0.0, 0.0047), (0.0012, 0.0047), (0.0013, 0.0039), (0.0026, 0.0039),
                                        (0.0031, 0.0048), (0.0360, 0.0045), (0.0392, 0.0031), (0.0446, 0.0031)]]
BULLET = [(y * _S, r * _S) for (y, r) in [(0.0440, 0.0028), (0.0492, 0.0028), (0.0535, 0.0019), (0.0558, 0.0008),
                                          (0.0565, 0.0003)]]


def belt_rounds(b, n=6):
    """Linked cartridges, round_0 at the top (in the feeder mouth). Each link travels with its round."""
    for i in range(n):
        node = 'round_%d' % i
        z = B_TOP - i * B_PITCH
        b.lathe('case%d' % i, CASE, loc=(BX, B_HEAD, z), mat='brass', segs=12, node=node)
        b.lathe('bul%d' % i, BULLET, loc=(BX, B_HEAD, z), mat='copper', segs=12, node=node)
        for k, yy in enumerate((0.014, 0.040)):
            b.tube('lk%d_%d' % (i, k), 0.0070, 0.0058, 0.0075, (BX, B_HEAD + yy, z), mat='metal', segs=12, bevel=0,
                   node=node)
        b.box('lks%d' % i, (0.0014, 0.034, B_PITCH * 0.8), (BX - 0.0063, B_HEAD + 0.027, z - B_PITCH * 0.5),
              mat='metal', bevel=0.0002, node=node)


def belt_adapter(b, mat='metal'):
    """Latch plate that locks onto the shoe under the rotor housing (local z [-0.008, 0])."""
    ad = b.loft('adapter', [dict(y=-0.052, w=0.046, h=0.008, z=-0.004, r=0.0018),
                            dict(y=0.052, w=0.046, h=0.008, z=-0.004, r=0.0018)], mat=mat, bevel=0.0005, interp=0)
    b.cut(ad, mbox(b, 'ad_gr', [((0.060, 0.0022, 0.0016), (0, -0.040 + i * 0.0070, -0.008)) for i in range(4)]))
    mbox(b, 'ad_lips', [((0.0040, 0.100, 0.0050), (sx * 0.0250, 0, -0.0035)) for sx in (1, -1)], mat=mat, bevel=0.0008)
    b.box('ad_latch', (0.016, 0.008, 0.011), (0, 0.054, -0.0065), mat='bare', bevel=0.0010)
    b.box('ad_latch_t', (0.011, 0.005, 0.003), (0, 0.059, -0.0110), mat='bare', bevel=0.0006)


def belt_spout(b, ztop=-0.002, zbot=-0.028, mat='metal'):
    """Open-topped sleeve round the vertical belt run, with a roller on each long lip."""
    zc, h = (ztop + zbot) / 2, ztop - zbot
    walls = [((0.0030, 0.086, h), (BX - 0.0105, 0, zc)), ((0.0030, 0.086, h), (BX + 0.0105, 0, zc)),
             ((0.0240, 0.0030, h), (BX, 0.0425, zc)), ((0.0240, 0.0030, h), (BX, -0.0425, zc))]
    mbox(b, 'spout', walls, mat=mat, bevel=0.0006)
    mcyl(b, 'spout_roll', [(0.0024, 0.078, (BX + sx * 0.0105, 0, ztop)) for sx in (1, -1)], mat='bare', segs=10, axis='Y')


# ============================================================================ receiver
HR = 0.055                  # rotor housing radius
GB_HW, GB_TOP, GB_BOT = 0.048, 0.048, -0.052
MAG_SOCKET = (0, -0.085, -0.063)
RAIL_TOP = 0.1395
FEED_X, FEED_Z = -0.076, 0.008
MOT_X, MOT_Z = 0.066, 0.040


@part(id="minigun_receiver", name="Hadrian RM-6 Thresher Gun Housing", slot="receiver",
      base={"damage": 22, "fireRate": 2400, "recoil": 0.5, "spread": 2.6, "adsSpread": 0.5, "adsTime": 0.6,
            "mobility": 0.6, "range": 90, "velocity": 850, "loudness": 1.3, "modes": ["auto"],
            "caliber": "7.1x52", "class": "minigun", "spinUp": 0.7, "feed": "belt"},
      props={"platform": "MINIGUN", "boltTravel": 0.01},
      desc="Electric six-barrel rotary gun housing: rotor bearing, side delinking feeder, 28 V drive motor, "
           "a rear control grip and a top carry handle with a short optic rail.")
def minigun_receiver(b):
    # ---------------- rotor housing (round, banded) with the bearing recess in the nose
    hs = b.lathe('housing', [(-0.152, 0.0500), (-0.150, 0.0535), (-0.148, HR), (-0.118, HR), (-0.117, 0.0572),
                             (-0.107, 0.0572), (-0.106, HR), (-0.046, HR), (-0.045, 0.0572), (-0.035, 0.0572),
                             (-0.034, HR), (-0.022, HR), (-0.021, 0.0590), (-0.009, 0.0590), (-0.008, 0.0505),
                             (-0.001, 0.0505), (0.0, 0.0495)], mat='primary', segs=48)
    b.cut(hs, b.cyl('brg_rec', 0.0390, 0.008, (0, 0, 0), segs=40, bevel=0))
    vents = []
    for a in (-32, -16, 16, 32):
        x, z = radial(HR, a)
        vents.append((0.044, 0.0050, 0.0070, (x, -0.076, z), (0, a - 90, 0)))
    for a in (148, 164, 196, 212):
        x, z = radial(HR, a)
        vents.append((0.020, 0.0050, 0.0070, (x, -0.133, z), (0, a - 90, 0)))
    b.cut(hs, mslot(b, 'h_vents', vents))
    b.tube('bearing', 0.0390, 0.0364, 0.0030, (0, -0.0025, 0), mat='bare', segs=40, bevel=0)
    mcyl(b, 'fl_sc', [(0.0028, 0.0030, (*radial(0.0548, k * 45 + 22.5)[:1], -0.0085, radial(0.0548, k * 45 + 22.5)[1]))
                      for k in range(8)], mat='bare', segs=6, axis='Y')
    # clamp lugs on the two bands (top left), with cross bolts
    for k, yy in enumerate((-0.112, -0.040)):
        x, z = radial(0.0590, -52)
        b.box('band_lug%d' % k, (0.012, 0.012, 0.016), (x, yy, z), rot=(0, -52, 0), mat='primary', bevel=0.0020)
        b.cyl('band_bolt%d' % k, 0.0024, 0.020, (x, yy, z), axis='X', rot=(0, -52 + 90, 0), mat='bare', segs=10, bevel=0.0003)
    # ---------------- gearbox block behind the housing
    gsec = dict(w=2 * GB_HW, h=GB_TOP - GB_BOT, z=(GB_TOP + GB_BOT) / 2, rt=0.020, rb=0.016)
    gb = b.loft('gearbox', [dict(gsec, y=-0.240, w=0.090, h=0.094, rt=0.018, rb=0.014), dict(gsec, y=-0.236),
                            dict(gsec, y=-0.146)], mat='primary', bevel=0.0008, interp=0)
    for sx in (1, -1):
        b.cut(gb, b.profile('gb_pk%d' % sx, rrect(-0.228, -0.160, -0.034, 0.028, 0.006), 0.0030,
                            loc=(sx * GB_HW, 0, 0)))
    for k, (yy, zz) in enumerate(((-0.222, 0.022), (-0.166, 0.022), (-0.222, -0.028), (-0.166, -0.028))):
        b.screw('gb_sc%d' % k, (-GB_HW + 0.0015, yy, zz), axis='-X', r=0.0024, height=0.0012)
    b.cut(gb, mslot(b, 'gb_top_sl', [(0.050, 0.0040, 0.0040, (sx * 0.034, -0.196, GB_TOP), (0, 90, 0)) for sx in (1, -1)]))
    b.loft('rear_plate', [dict(y=-0.247, w=0.084, h=0.088, z=-0.002, r=0.014),
                          dict(y=-0.240, w=0.086, h=0.090, z=-0.002, r=0.015)], mat='metal', bevel=0.0008, interp=0)
    mcyl(b, 'rp_sc', [(0.0030, 0.0030, (xx, -0.2470, zz)) for (xx, zz) in ((0.032, 0.030), (-0.032, 0.030), (0.032, -0.034),
                                                                          (-0.032, -0.034))], mat='bare', segs=6, axis='Y')
    # ---------------- rear control grip: tang, raked grip, trigger, knuckle bow
    b.loft('tang', [dict(y=-0.352, w=0.028, h=0.024, z=0.016, r=0.010), dict(y=-0.342, w=0.034, h=0.032, z=0.016, r=0.012),
                    dict(y=-0.270, w=0.036, h=0.034, z=0.016, r=0.010), dict(y=-0.244, w=0.046, h=0.042, z=0.014, r=0.010)],
           mat='primary', bevel=0.0006, interp=2)
    GY = -0.332
    grip = zloft(b, 'grip', [dict(z=-0.122, w=0.030, d=0.040, r=0.012, ry=-0.034),
                             dict(z=-0.114, w=0.035, d=0.046, r=0.015, ry=-0.032),
                             dict(z=-0.070, w=0.037, d=0.048, r=0.016, ry=-0.019),
                             dict(z=-0.028, w=0.034, d=0.045, r=0.015, ry=-0.007),
                             dict(z=0.008, w=0.032, d=0.042, r=0.012, ry=0.0)], GY, mat='secondary', bevel=0.0)
    gr = []
    for k in range(9):
        zz = -0.104 + k * 0.0095
        yy = GY - 0.034 * (0.008 - zz) / 0.130
        for sx in (1, -1):
            gr.append(((0.0050, 0.030, 0.0020), (sx * 0.0185, yy, zz)))
    b.cut(grip, mbox(b, 'grip_gr', gr, bevel=0))
    zloft(b, 'grip_cap', [dict(z=-0.127, w=0.032, d=0.042, r=0.012, ry=-0.035),
                          dict(z=-0.121, w=0.033, d=0.043, r=0.013, ry=-0.034)], GY, mat='metal', bevel=0.0008, interp=0)
    b.screw('grip_sc', (0, GY - 0.035, -0.127), axis='-Z', r=0.0035, height=0.0012, kind='slot')
    b.loft('trig_blk', [dict(y=-0.322, w=0.024, h=0.016, z=-0.008, r=0.004),
                        dict(y=-0.258, w=0.030, h=0.020, z=-0.008, r=0.005)], mat='primary', bevel=0.0006, interp=0)
    side(b, 'trigger', [(-0.2990, -0.0140), (-0.2965, -0.0300), (-0.2985, -0.0430), (-0.3020, -0.0500, 0.001),
                        (-0.3065, -0.0490, 0.001), (-0.3050, -0.0400), (-0.3040, -0.0280), (-0.3080, -0.0140)],
         0.0075, r=0.0012, mat='metal', round=0.0012, n=2)
    strap(b, 'bow', arc_path([(-0.362, -0.116), (-0.352, -0.124), (-0.318, -0.121), (-0.262, -0.092),
                              (-0.238, -0.079), (-0.226, -0.078)]), 0.0070, 0.0200, mat='primary')
    b.box('bow_foot', (0.026, 0.014, 0.014), (0, -0.2400, -0.0780), mat='metal', bevel=0.0030)
    mcyl(b, 'tang_pins', [(0.0024, 0.0370, (0, -0.300, 0.012)), (0.0024, 0.0370, (0, -0.270, 0.020))], mat='bare', segs=12)
    # safety catch on the tang (left)
    b.cyl('saf', 0.0050, 0.0030, (-0.0185, -0.286, 0.018), axis='X', mat='metal', segs=14, bevel=0.0004)
    b.box('saf_lv', (0.0030, 0.014, 0.0050), (-0.0200, -0.292, 0.020), rot=(20, 0, 0), mat='accent', bevel=0.0010)
    # ---------------- battery under the gearbox
    bt = b.loft('battery', [dict(y=-0.236, w=0.066, h=0.032, z=-0.068, r=0.007), dict(y=-0.233, w=0.070, h=0.036, z=-0.068, r=0.008),
                            dict(y=-0.179, w=0.070, h=0.036, z=-0.068, r=0.008), dict(y=-0.176, w=0.066, h=0.032, z=-0.068, r=0.007)],
                mat='secondary', bevel=0.0006, interp=0)
    b.cut(bt, mbox(b, 'bat_gr', [((0.080, 0.0030, 0.0020), (0, -0.222 + k * 0.012, -0.086)) for k in range(3)], bevel=0))
    b.box('bat_latch', (0.018, 0.006, 0.014), (0, -0.2385, -0.066), mat='metal', bevel=0.0015)
    mcyl(b, 'bat_leds', [(0.0014, 0.0012, (-0.035, -0.222 + k * 0.007, -0.060)) for k in range(4)], mat='emit', segs=8)
    # ---------------- top pylon with the rail, carry handle bar, front post
    py = side(b, 'pylon', [(-0.238, 0.044, 0.0), (-0.238, 0.112, 0.006), (-0.231, 0.130, 0.005), (-0.150, 0.130, 0.005),
                           (-0.140, 0.122, 0.004), (-0.146, 0.098, 0.006), (-0.170, 0.084, 0.012), (-0.178, 0.044, 0.0)],
              0.032, mat='primary', round=0.0060)
    b.cut(py, b.stadium('py_win', 0.040, 0.020, 0.06, (0, -0.203, 0.078), long='Y', deep='X'))
    b.rail('rail', 0.080, (0, -0.234, 0.130))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('py_sc%d' % sx, (sx * 0.0160, -0.160, 0.112), axis=ax, r=0.0030, height=0.0012)
    b.loft('py_foot', [dict(y=-0.242, w=0.044, h=0.008, z=0.050, r=0.003), dict(y=-0.172, w=0.044, h=0.008, z=0.050, r=0.003)],
           mat='primary', bevel=0.0010, interp=0)
    HZ = 0.112
    sweep(b, 'handle', [(0, -0.150, HZ), (0, -0.100, HZ), (0, -0.056, HZ), (0, -0.036, HZ), (0, -0.021, HZ - 0.006),
                        (0, -0.016, HZ - 0.022), (0, -0.018, 0.074), (0, -0.022, 0.052)], 0.0105, mat='metal', segs=16)
    gp = [(-0.134, 0.0120), (-0.132, 0.0148)]
    y = -0.132
    while y < -0.058:
        gp += [(y + 0.0080, 0.0148), (y + 0.0088, 0.0132), (y + 0.0112, 0.0132), (y + 0.0120, 0.0148)]
        y += 0.0120
    gp += [(y + 0.0040, 0.0148), (y + 0.0060, 0.0120)]
    b.lathe('handle_grip', gp, loc=(0, 0, HZ), mat='rubber', segs=15)
    b.loft('post_foot', [dict(y=-0.034, w=0.034, h=0.016, z=0.056, r=0.006), dict(y=-0.010, w=0.034, h=0.016, z=0.056, r=0.006)],
           mat='primary', bevel=0.0010, interp=0)
    b.cyl('post_col', 0.0130, 0.010, (0, -0.022, 0.066), axis='Z', mat='metal', segs=15, bevel=0.0008)
    b.cyl('qd', 0.0062, 0.0030, (-0.0165, -0.226, 0.100), axis='X', mat='metal', segs=14, bevel=0.0004)
    b.cyl('qd_in', 0.0030, 0.0036, (-0.0168, -0.226, 0.100), axis='X', mat='secondary', segs=10, bevel=0)
    # ---------------- feeder / delinker (left) with the belt mouth facing down
    b.lathe('feeder', [(-0.138, 0.0280), (-0.136, 0.0330), (-0.126, 0.0330), (-0.125, 0.0350), (-0.045, 0.0350),
                       (-0.044, 0.0330), (-0.034, 0.0330), (-0.032, 0.0280)], loc=(FEED_X, 0, FEED_Z), mat='primary', segs=40)
    th = b.loft('throat', [dict(y=-0.132, w=0.034, h=0.046, x=-0.078, z=-0.012, r=0.005),
                           dict(y=-0.038, w=0.034, h=0.046, x=-0.078, z=-0.012, r=0.005)], mat='primary', bevel=0.0008, interp=0)
    b.cut(th, b.box('mouth', (0.022, 0.084, 0.032), (-0.078, -0.085, -0.035), bevel=0))
    mcyl(b, 'mouth_roll', [(0.0026, 0.080, (-0.078 + sx * 0.0125, -0.085, -0.0350)) for sx in (1, -1)], mat='bare',
         segs=10, axis='Y')
    mcyl(b, 'fd_hubs', [(0.0090, 0.1100, (FEED_X, -0.085, FEED_Z)), ], mat='metal', segs=6, axis='Y')
    mcyl(b, 'fd_hub_caps', [(0.0050, 0.1130, (FEED_X, -0.085, FEED_Z)), ], mat='bare', segs=12, axis='Y')
    mcyl(b, 'fd_sc', [(0.0022, 0.0024, (FEED_X + radial(0.0240, k * 60)[0], -0.0320, FEED_Z + radial(0.0240, k * 60)[1]))
                      for k in range(6)], mat='bare', segs=6, axis='Y')
    b.loft('fd_drive', [dict(y=-0.152, w=0.044, h=0.040, x=-0.062, z=0.008, r=0.012),
                        dict(y=-0.134, w=0.040, h=0.036, x=-0.066, z=0.008, r=0.012)], mat='metal', bevel=0.0008, interp=0)
    b.loft('fd_cover', [dict(y=-0.124, w=0.034, h=0.010, x=FEED_X, z=0.0430, r=0.003),
                        dict(y=-0.046, w=0.034, h=0.010, x=FEED_X, z=0.0430, r=0.003)], mat='metal', bevel=0.0008, interp=0)
    b.cyl('fd_hinge', 0.0028, 0.070, (FEED_X + 0.0175, -0.085, 0.0420), mat='bare', segs=12, bevel=0.0003)
    # anim_bolt: feeder safety / clearing lever on the cover
    b.box('lever', (0.0100, 0.0240, 0.0050), (FEED_X - 0.004, -0.066, 0.0500), mat='bare', bevel=0.0012, node='anim_bolt')
    b.cyl('lever_knob', 0.0050, 0.0080, (FEED_X - 0.004, -0.057, 0.0560), axis='Z', mat='accent', segs=14, bevel=0.0008,
          node='anim_bolt')
    # ---------------- drive motor (upper right), gear case, straps
    mp = [(-0.2060, 0.0150), (-0.2040, 0.0210), (-0.1960, 0.0210), (-0.1950, 0.0230)]
    y = -0.190
    while y < -0.118:
        mp += [(y, 0.0230), (y + 0.0008, 0.0200), (y + 0.0052, 0.0200), (y + 0.0060, 0.0230)]
        y += 0.0120
    mp += [(-0.1120, 0.0230), (-0.1110, 0.0210), (-0.1000, 0.0210), (-0.0980, 0.0160), (-0.0860, 0.0160), (-0.0840, 0.0100)]
    b.lathe('motor', mp, loc=(MOT_X, 0, MOT_Z), mat='metal', segs=32)
    b.loft('gearcase', [dict(y=-0.243, w=0.050, h=0.050, x=0.058, z=0.036, r=0.018),
                        dict(y=-0.240, w=0.054, h=0.054, x=0.058, z=0.036, r=0.020),
                        dict(y=-0.204, w=0.054, h=0.054, x=0.058, z=0.036, r=0.020),
                        dict(y=-0.200, w=0.050, h=0.050, x=0.058, z=0.036, r=0.018)], mat='primary', bevel=0.0006, interp=0)
    mcyl(b, 'gc_sc', [(0.0026, 0.0026, (xx, -0.2430, zz)) for (xx, zz) in ((0.074, 0.052), (0.074, 0.020), (0.042, 0.052))],
         mat='bare', segs=6, axis='Y')
    for k, yy in enumerate((-0.104,)):
        b.tube('mot_strap%d' % k, 0.0228, 0.0200, 0.0090, (MOT_X, yy, MOT_Z), mat='primary', segs=28, bevel=0)
        b.box('mot_brk%d' % k, (0.022, 0.012, 0.016), (0.050, yy, 0.030), rot=(0, -35, 0), mat='primary', bevel=0.0020)
    # power cable: motor terminal -> battery (right side)
    b.cyl('cab_c0', 0.0070, 0.0100, (MOT_X + 0.0250, -0.150, 0.036), axis='X', mat='metal', segs=14, bevel=0.0008)
    b.cyl('cab_c1', 0.0070, 0.0080, (0.0380, -0.196, -0.068), axis='X', mat='metal', segs=14, bevel=0.0008)
    sweep(b, 'cable', [(MOT_X + 0.026, -0.150, 0.036), (MOT_X + 0.040, -0.152, 0.032), (MOT_X + 0.044, -0.162, 0.006),
                       (0.100, -0.184, -0.036), (0.078, -0.196, -0.064), (0.056, -0.196, -0.068), (0.040, -0.196, -0.068)],
          0.0038, mat='rubber', segs=10)
    # ---------------- case / link ejection chute (lower right)
    ED = (math.cos(math.radians(30)), -math.sin(math.radians(30)))        # chute direction in (x, z)
    ch = b.box('ej_chute', (0.034, 0.064, 0.026), (0.056, -0.085, -0.034), rot=(0, 30, 0), mat='metal', bevel=0.0020)
    b.cut(ch, b.box('ej_in', (0.034, 0.056, 0.018), (0.056 + 0.006 * ED[0], -0.085, -0.034 + 0.006 * ED[1]),
                    rot=(0, 30, 0), bevel=0))
    # ---------------- ammunition mount shoe under the housing
    b.box('shoe', (0.050, 0.112, 0.010), (0, -0.085, -0.058), mat='metal', bevel=0.0015)
    b.box('shoe_stop', (0.030, 0.006, 0.006), (0, -0.144, -0.064), mat='metal', bevel=0.0010)
    for k, yy in enumerate((-0.125, -0.045)):
        mcyl(b, 'shoe_pin%d' % k, [(0.0024, 0.052, (0, yy, -0.057))], mat='bare', segs=10)
    # ---------------- markings
    FX = -GB_HW + 0.0015
    b.text('t_model', 'THRESHER RM-6', 0.0045, (FX, -0.194, 0.012), side='left')
    b.text('t_cal', 'CAL 7.1x52 ROTARY', 0.0024, (FX, -0.194, 0.002), side='left')
    b.text('t_ser', 'HRA 06-4471', 0.0024, (FX, -0.194, -0.010), side='left')
    b.text('t_volt', '28V', 0.0050, (0.0351, -0.220, -0.068), side='right')
    b.text('t_pyl', 'RM-6', 0.0050, (0.0161, -0.206, 0.108), side='right')
    # ---------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['minigun'], default='minigun_barrel_std', label='Barrel Cluster')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['minigun'], default='minigun_guard_hoop', label='Front Guard')
    b.socket('magazine', MAG_SOCKET, slot='magazine', tags=['minigun'], default='minigun_box_300', label='Ammunition')
    b.socket('optic', (0, -0.194, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.056 + 0.019 * ED[0], -0.085, -0.034 + 0.019 * ED[1]))
    b.fx('sight', (0, -0.194, RAIL_TOP))
    b.fx('hand_r', (0, GY - 0.018, -0.058), rot=(-15, 0, 0))
    b.fx('hand_l', (0, -0.094, HZ))


# ============================================================================ barrel clusters (all anim_spin)
RB = 0.026                  # barrel circle radius
SPIN = 'anim_spin'


def cluster(b, L, discs, flash=False):
    """Six-barrel rotating cluster. Everything is node anim_spin, centred on the part's Y axis."""
    shaft_end = L - (0.030 if flash else 0.040)
    rot = b.lathe('rotor', [(0.0, 0.0330), (0.0015, 0.0360), (0.0120, 0.0360), (0.0130, 0.0342), (0.0170, 0.0342),
                            (0.0180, 0.0360), (0.0400, 0.0360), (0.0440, 0.0320), (0.0520, 0.0320), (0.0560, 0.0120),
                            (shaft_end - 0.006, 0.0120), (shaft_end, 0.0060)], mat='primary', segs=48, node=SPIN)
    fl = []
    for k in range(6):
        x, z = radial(0.0360, k * 60 + 30)
        fl.append((0.016, 0.0080, 0.0050, (x, 0.029, z), (0, k * 60 + 30 - 90, 0)))
    b.cut(rot, mslot(b, 'rotor_fl', fl, node=SPIN))
    tubes, thick, nuts = [], [], []
    for k in range(6):
        x, z = radial(RB, k * 60)
        tubes.append((0.0085, 0.0042, 0.050, L, x, z))
        thick.append((0.0108, 0.056, (x, 0.076, z)))
        nuts.append((0.0122, 0.008, (x, 0.056, z)))
    mtube(b, 'barrels', tubes, mat='metal', segs=18, node=SPIN)
    mcyl(b, 'chambers', thick, mat='metal', segs=18, axis='Y', node=SPIN)
    mcyl(b, 'bar_nuts', nuts, mat='bare', segs=6, axis='Y', node=SPIN)
    for i, yd in enumerate(discs):
        d = b.lathe('disc%d' % i, [(yd - 0.0060, 0.0380), (yd - 0.0045, 0.0410), (yd + 0.0045, 0.0410),
                                   (yd + 0.0060, 0.0380)], mat='bare', segs=48, node=SPIN)
        cs = []
        for k in range(6):
            x, z = radial(0.0490, k * 60 + 30)
            cs.append((0.0115, 0.03, (x, yd, z)))
        b.cut(d, mcyl(b, 'disc_c%d' % i, cs, segs=16, axis='Y', node=SPIN))
        # clamp collars round each barrel where it passes the disc
        mtube(b, 'disc_col%d' % i, [(0.0105, 0.0084, yd - 0.0090, yd + 0.0090, *radial(RB, k * 60)) for k in range(6)],
              mat='metal', segs=18, node=SPIN)
    if flash:
        y0, y1 = L - 0.064, L - 0.006
        fd = b.lathe('flash', [(y0, 0.0340), (y0 + 0.006, 0.0430), (y1 - 0.004, 0.0430), (y1, 0.0400)], mat='metal',
                     segs=48, node=SPIN)
        sl = []
        for k in range(12):
            x, z = radial(0.0430, k * 30 + 15)
            sl.append((0.036, 0.0050, 0.0100, (x, (y0 + y1) / 2 + 0.002, z), (0, k * 30 + 15 - 90, 0)))
        b.cut(fd, mslot(b, 'flash_sl', sl, node=SPIN))
        cb = [(0.0118, 0.020, (*radial(RB, k * 60)[:1], y1, radial(RB, k * 60)[1])) for k in range(6)]
        cb.append((0.0100, 0.020, (0, y1, 0)))
        b.cut(fd, mcyl(b, 'flash_cb', cb, segs=16, axis='Y', node=SPIN))
    else:
        b.lathe('nose', [(shaft_end - 0.010, 0.0150), (shaft_end - 0.008, 0.0165), (shaft_end - 0.002, 0.0165),
                         (shaft_end + 0.004, 0.0080), (shaft_end + 0.006, 0.0020)], mat='bare', segs=24, node=SPIN)
    b.fx('muzzle', (0, L, 0))


@part(id="minigun_barrel_std", name="Six-Barrel Cluster 400", slot="barrel", fits=["minigun"], mods={},
      desc="Standard 400 mm six-barrel cluster held by two clamp discs.")
def minigun_barrel_std(b):
    cluster(b, 0.400, [0.170, 0.362])


@part(id="minigun_barrel_short", name="Six-Barrel Cluster 300 Stub", slot="barrel", fits=["minigun"],
      mods={"mobility": 0.08, "adsTime": -0.10, "range": -0.20, "velocity": -0.07, "spread": 0.12, "loudness": 0.06},
      desc="Cut-down 300 mm cluster with a single clamp disc. Swings faster, sprays wider and barks louder.")
def minigun_barrel_short(b):
    cluster(b, 0.300, [0.262])


@part(id="minigun_barrel_long", name="Six-Barrel Cluster 520 with Flash Disc", slot="barrel", fits=["minigun"],
      mods={"range": 0.18, "velocity": 0.05, "spread": -0.12, "recoil": -0.04, "loudness": -0.05, "mobility": -0.08,
            "adsTime": 0.10},
      desc="Long 520 mm cluster ending in a slotted flash-suppressor disc. Tighter cone and more reach for a lot of "
           "rotating weight out front.")
def minigun_barrel_long(b):
    cluster(b, 0.520, [0.200], flash=True)


# ============================================================================ ammunition
@part(id="minigun_box_300", name="300-Round Belt Box", slot="magazine", fits=["minigun"], mods={},
      props={"magSize": 300, "reloadTime": 7.0, "visibleRounds": 6},
      desc="Ribbed steel-framed belt box slung under the housing: the standard 300-round load.")
def minigun_box_300(b):
    belt_adapter(b)
    XC, W, D, H = -0.036, 0.112, 0.170, 0.160
    ZT = -0.008
    sec = dict(w=W, h=H, x=XC, z=ZT - H / 2, rt=0.006, rb=0.012)
    body = b.loft('box', [dict(sec, y=-D / 2, w=W - 0.005, h=H - 0.005, rt=0.005, rb=0.010), dict(sec, y=-D / 2 + 0.004),
                          dict(sec, y=D / 2 - 0.004), dict(sec, y=D / 2, w=W - 0.005, h=H - 0.005, rt=0.005, rb=0.010)],
                  mat='primary', bevel=0.0008, interp=0)
    for sx in (1, -1):
        b.cut(body, b.profile('pk%d' % sx, rrect(-0.070, 0.070, ZT - 0.146, ZT - 0.030, 0.008), 0.0036,
                              loc=(XC + sx * W / 2, 0, 0)))
        mbox(b, 'ribs%d' % sx, [((0.0034, 0.132, 0.0050), (XC + sx * (W / 2 - 0.0008), 0, ZT - 0.048 - k * 0.020))
                               for k in range(5)], mat='primary', bevel=0.0010)
    for sy in (1, -1):
        b.cut(body, b.box('pkf%d' % sy, (W - 0.030, 0.0036, 0.110), (XC, sy * D / 2, ZT - 0.090), bevel=0))
    b.loft('lid', [dict(y=-D / 2 - 0.002, w=W + 0.004, h=0.014, x=XC, z=ZT - 0.007, r=0.004),
                   dict(y=D / 2 + 0.002, w=W + 0.004, h=0.014, x=XC, z=ZT - 0.007, r=0.004)], mat='metal', bevel=0.0008,
           interp=0)
    b.cyl('hinge', 0.0032, D - 0.014, (XC + W / 2 + 0.0015, 0, ZT - 0.014), mat='bare', segs=12, bevel=0.0003)
    for k, yy in enumerate((-0.050, 0.050)):
        b.box('latch%d' % k, (0.0050, 0.022, 0.032), (XC - W / 2 - 0.0020, yy, ZT - 0.024), mat='metal', bevel=0.0012)
        b.box('latch_b%d' % k, (0.0070, 0.026, 0.006), (XC - W / 2 - 0.0020, yy, ZT - 0.042), mat='bare', bevel=0.0010)
    # folding carry handle on the front face
    for xx in (-0.030, 0.030):
        b.cyl('hdl_lug%d' % int(xx * 1e3), 0.0045, 0.0080, (XC + xx, D / 2 + 0.0030, ZT - 0.050), axis='Y', mat='metal',
              segs=14, bevel=0.0005)
    sweep(b, 'hdl', [(XC - 0.030, D / 2 + 0.006, ZT - 0.050), (XC - 0.030, D / 2 + 0.008, ZT - 0.076),
                     (XC - 0.022, D / 2 + 0.008, ZT - 0.084), (XC + 0.022, D / 2 + 0.008, ZT - 0.084),
                     (XC + 0.030, D / 2 + 0.008, ZT - 0.076), (XC + 0.030, D / 2 + 0.006, ZT - 0.050)], 0.0030,
          mat='metal', segs=8, smooth=1)
    # corner guards and feet
    mbox(b, 'feet', [((0.020, 0.020, 0.006), (XC + sx * 0.038, sy * 0.064, ZT - H - 0.0015)) for sx in (1, -1)
                     for sy in (1, -1)], mat='rubber', bevel=0.0015)
    b.text('t_cnt', '300 RDS 7.1x52', 0.0060, (XC + W / 2 - 0.0034, 0.0, ZT - 0.134), side='right')
    b.text('t_cnt_l', '300', 0.0100, (XC - W / 2 + 0.0034, 0.0, ZT - 0.134), side='left')
    belt_spout(b, ztop=-0.0020, zbot=-0.0300)
    belt_rounds(b, 6)


def chute_pt(s, drop=0.030, R=0.080, th=68.0):
    """(y, z, ty, tz) along the flexible chute centre line; s = 0 at the top (local z = -0.022)."""
    z0 = -0.022
    T = math.radians(th)
    if s <= drop:
        return (0.0, z0 - s, 0.0, -1.0)
    s2 = s - drop
    if s2 <= R * T:
        a = s2 / R
        return (-R * (1 - math.cos(a)), z0 - drop - R * math.sin(a), -math.sin(a), -math.cos(a))
    s3 = s2 - R * T
    return (-R * (1 - math.cos(T)) - s3 * math.sin(T), z0 - drop - R * math.sin(T) - s3 * math.cos(T),
            -math.sin(T), -math.cos(T))


@part(id="minigun_chute_500", name="500-Round Backpack Feed Chute", slot="magazine", fits=["minigun"],
      mods={"mobility": -0.10, "adsTime": 0.08},
      props={"magSize": 500, "reloadTime": 8.0, "visibleRounds": 6},
      desc="Flexible segmented feed chute that runs back to a 500-round backpack hopper. The longest burst on the "
           "gun, and the most weight to haul around.")
def minigun_chute_500(b):
    belt_adapter(b)
    # bracket from the latch plate out to the chute head, gussets
    b.loft('bracket', [dict(y=-0.040, w=0.062, h=0.010, x=-0.050, z=-0.013, r=0.003),
                       dict(y=0.040, w=0.062, h=0.010, x=-0.050, z=-0.013, r=0.003)], mat='metal', bevel=0.0008, interp=0)
    for k, yy in enumerate((-0.030, 0.030)):
        b.screw('br_sc%d' % k, (-0.036, yy, -0.018), axis='-Z', r=0.0030, height=0.0014)
    head = b.loft('head', [dict(y=-0.048, w=0.032, h=0.030, x=BX, z=-0.017, r=0.004),
                           dict(y=0.048, w=0.032, h=0.030, x=BX, z=-0.017, r=0.004)], mat='primary', bevel=0.0010, interp=0)
    b.cut(head, b.box('head_in', (0.019, 0.084, 0.040), (BX, 0, -0.012), bevel=0))
    mcyl(b, 'head_roll', [(0.0024, 0.080, (BX + sx * 0.0105, 0, -0.0020)) for sx in (1, -1)], mat='bare', segs=10, axis='Y')
    for k, yy in enumerate((-0.036, 0.036)):
        b.screw('head_sc%d' % k, (BX - 0.016, yy, -0.017), axis='-X', r=0.0026, height=0.0012)
    b.text('t_cnt', '500', 0.0070, (BX - 0.0161, 0.0, -0.017), side='left')
    # segmented flexible chute
    total = 0.030 + 0.080 * math.radians(68.0) + 0.120
    pitch = 0.0150
    n = int(total / pitch)
    segs, inner, clips = [], [], []
    for i in range(1, n + 1):
        y, z, ty, tz = chute_pt(i * pitch)
        a = math.degrees(math.atan2(-ty, tz))
        segs.append(((0.0290, 0.0900, 0.0100), (BX, y, z), (a, 0, 0)))
        inner.append(((0.0225, 0.0830, 0.0170), (BX, y, z), (a, 0, 0)))
        clips.append(((0.0320, 0.0100, 0.0125), (BX, y, z), (a, 0, 0)))
    mbox(b, 'chute_links', segs, mat='metal', bevel=0.0016)
    mbox(b, 'chute_inner', inner, mat='secondary', bevel=0.0)
    mbox(b, 'chute_clips', clips, mat='bare', bevel=0.0008)
    # end coupling toward the backpack
    y, z, ty, tz = chute_pt(total + 0.012)
    a = math.degrees(math.atan2(-ty, tz))
    mbox(b, 'coupling', [((0.0350, 0.0980, 0.0240), (BX, y, z), (a, 0, 0))], mat='primary', bevel=0.0024)
    y2, z2 = y + ty * 0.014, z + tz * 0.014
    mbox(b, 'coupling_in', [((0.0240, 0.0850, 0.0060), (BX, y2, z2), (a, 0, 0))], mat='secondary', bevel=0.0)
    mbox(b, 'coupling_tabs', [((0.0400, 0.0160, 0.0120), (BX, y - tz * sy * 0.030, z + ty * sy * 0.030), (a, 0, 0))
                              for sy in (1, -1)], mat='bare', bevel=0.0016)
    belt_rounds(b, 6)


@part(id="minigun_drum_200", name="200-Round Compact Drum", slot="magazine", fits=["minigun"],
      mods={"mobility": 0.06, "adsTime": -0.06},
      props={"magSize": 200, "reloadTime": 6.0, "visibleRounds": 6},
      desc="Compact spring-wound belt drum. Light and quick to swap; five seconds of trigger and it is empty.")
def minigun_drum_200(b):
    belt_adapter(b)
    XC, R, D = -0.040, 0.070, 0.092
    DZ = -0.014 - R
    y0 = -D / 2
    prof = [(0.0, R - 0.008), (0.003, R - 0.002), (0.006, R), (0.018, R), (0.0185, R + 0.002), (0.0245, R + 0.002),
            (0.025, R), (D - 0.025, R), (D - 0.0245, R + 0.002), (D - 0.0185, R + 0.002), (D - 0.018, R), (D - 0.006, R),
            (D - 0.003, R - 0.002), (D, R - 0.008)]
    b.lathe('drum', prof, loc=(XC, y0, DZ), mat='primary', segs=56)
    # neck up to the latch plate and out to the belt column
    b.loft('neck', [dict(y=-0.040, w=0.074, h=0.024, x=-0.046, z=-0.020, r=0.005),
                    dict(y=0.040, w=0.074, h=0.024, x=-0.046, z=-0.020, r=0.005)], mat='primary', bevel=0.0008, interp=0)
    # face caps: stepped hub with radial ribs, winding key on the front
    for sy, nm in ((1, 'f'), (-1, 'r')):
        yy = sy * D / 2
        pts = [(0.0, R - 0.010), (0.0020, R - 0.014), (0.0030, 0.0300), (0.0050, 0.0260), (0.0060, 0.0001)]
        if sy < 0:
            pts = [(-a, r) for (a, r) in reversed(pts)]
        b.lathe('cap_' + nm, pts, loc=(XC, yy, DZ), mat='primary', segs=48)
        ribs = []
        for k in range(8):
            x, z = radial(0.0420, k * 45 + 22.5)
            ribs.append(((0.0050, 0.0030, 0.0240), (XC + x, yy + sy * 0.0030, DZ + z), (0, k * 45 + 22.5, 0)))
        mbox(b, 'cap_ribs_' + nm, ribs, mat='primary', bevel=0.0010)
    b.lathe('key_hub', [(0, 0.0140), (0.0050, 0.0140), (0.0062, 0.0115), (0.0068, 0.0001)], loc=(XC, D / 2 + 0.0055, DZ),
            mat='metal', segs=24)
    b.box('key_wing', (0.0440, 0.0070, 0.0090), (XC, D / 2 + 0.0150, DZ), rot=(0, 25, 0), mat='bare', bevel=0.0030)
    for k in range(10):
        x, z = radial(0.0500, k * 22 + 190)
        b.cyl('dot%d' % k, 0.0016, 0.0010, (XC + x, -D / 2 - 0.0026, DZ + z), axis='Y',
              mat='accent' if k == 0 else 'mark', segs=8, bevel=0)
    b.loft('foot', [dict(y=-0.030, w=0.050, h=0.010, x=XC, z=DZ - R + 0.0020, r=0.004),
                    dict(y=0.030, w=0.050, h=0.010, x=XC, z=DZ - R + 0.0020, r=0.004)], mat='rubber', bevel=0.0010, interp=0)
    b.text('t_cnt', '200', 0.0090, (XC, -D / 2 - 0.0058, DZ), side='rear')
    belt_spout(b, ztop=-0.0020, zbot=-0.0340)
    belt_rounds(b, 6)


# ============================================================================ front guards (do not rotate)
COL_R, COL_RI = 0.0590, 0.0470


def guard_collar(b, mat='primary'):
    """Clamp collar that seats on the housing nose."""
    b.tube('collar', COL_R, COL_RI, 0.0220, (0, 0.0110, 0), mat=mat, segs=48, bevel=0.0008)
    b.tube('collar_lip', COL_R + 0.0015, COL_R - 0.0030, 0.0050, (0, 0.0030, 0), mat='metal', segs=48, bevel=0.0006)
    x, z = radial(COL_R + 0.0030, 45)
    b.box('col_lug', (0.016, 0.014, 0.012), (x, 0.0130, z), rot=(0, 45, 0), mat=mat, bevel=0.0020)
    b.cyl('col_bolt', 0.0026, 0.022, (x, 0.0130, z), axis='X', rot=(0, 45 + 90, 0), mat='bare', segs=10, bevel=0.0003)
    for k in range(3):
        x, z = radial(COL_R - 0.0005, k * 120 + 180)
        b.box('col_tab%d' % k, (0.014, 0.008, 0.004), (x, 0.0160, z), rot=(0, k * 120 + 180, 0), mat='metal', bevel=0.0010)


@part(id="minigun_guard_hoop", name="Muzzle Hoop Guard", slot="handguard", fits=["minigun"], mods={},
      desc="Four steel struts carrying a rubber-faced hoop round the cluster: keeps the spinning barrels off walls, "
           "webbing and legs.")
def minigun_guard_hoop(b):
    L = 0.340
    guard_collar(b)
    SR = 0.0555
    rods = []
    for a in (45, 135, 225, 315):
        x, z = radial(SR, a)
        rods.append((0.0045, L - 0.024, (x, 0.012 + (L - 0.024) / 2, z)))
    mcyl(b, 'struts', rods, mat='metal', segs=12, axis='Y')
    # mid ring with flat accessory pads (bottom and both sides)
    YM = 0.125
    b.tube('mid_ring', 0.0600, 0.0510, 0.0340, (0, YM, 0), mat='primary', segs=48, bevel=0.0008)
    PF = 0.0640
    pads = [((0.024, 0.044, 0.008), (0, YM, -PF + 0.004)), ((0.008, 0.044, 0.024), (PF - 0.004, YM, 0)),
            ((0.008, 0.044, 0.024), (-PF + 0.004, YM, 0))]
    pd = mbox(b, 'pads', pads, mat='primary', bevel=0.0012)
    b.cut(pd, mslot(b, 'pad_sl', [(0.032, 0.0070, 0.006, (PF, YM, 0)), (0.032, 0.0070, 0.006, (-PF, YM, 0)),
                                  (0.032, 0.0070, 0.006, (0, YM, -PF), (0, 90, 0))]))
    # strut bosses on the mid ring and the hoop
    boss = []
    for a in (45, 135, 225, 315):
        x, z = radial(SR, a)
        boss += [(0.0068, 0.040, (x, YM, z)), (0.0068, 0.010, (x, 0.024, z))]
    mcyl(b, 'bosses', boss, mat='metal', segs=12, axis='Y')
    # front hoop: steel ring with a rubber bumper face
    b.lathe('hoop_o', [(L - 0.026, 0.0585), (L - 0.022, 0.0625), (L - 0.004, 0.0625), (L - 0.002, 0.0600)],
            mat='primary', segs=56)
    hp = b.objs[-1]
    b.cut(hp, b.cyl('hoop_c', 0.0505, 0.06, (0, L - 0.014, 0), segs=48, bevel=0))
    b.tube('bumper', 0.0640, 0.0500, 0.0070, (0, L + 0.0010, 0), mat='rubber', segs=48, bevel=0.0020)
    for k, a in enumerate((0, 90, 180, 270)):
        x, z = radial(0.0625, a)
        ax = {0: 'Z', 90: 'X', 180: '-Z', 270: '-X'}[a]
        b.screw('hoop_sc%d' % k, (x, L - 0.013, z), axis=ax, r=0.0028, height=0.0012)
    b.socket('rail_bottom', (0, YM, -PF), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-PF, YM, 0), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (PF, YM, 0), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))


@part(id="minigun_guard_skid", name="Underslung Skid Frame", slot="handguard", fits=["minigun"],
      mods={"recoil": -0.10, "spread": -0.06, "adsTime": 0.06, "mobility": -0.04},
      desc="Tubular skid frame under the cluster with a forward handle: a second point to wrestle the gun with, and "
           "something to rest it on. Steadier, slower to bring round.")
def minigun_guard_skid(b):
    guard_collar(b)
    SX, SZ = 0.034, -0.074
    half = [(SX, 0.010, -0.046), (SX, 0.030, -0.062), (SX, 0.052, SZ), (SX, 0.120, SZ), (SX, 0.236, SZ),
            (SX, 0.268, SZ + 0.004), (SX - 0.002, 0.292, SZ + 0.014), (SX - 0.012, 0.302, SZ + 0.018)]
    pts = [(-x, y, z) for (x, y, z) in half] + [(x, y, z) for (x, y, z) in reversed(half)]
    sweep(b, 'skid', pts, 0.0060, mat='metal', segs=12)
    # braces from the collar sides down to the longerons
    for sx in (1, -1):
        sweep(b, 'brace%d' % sx, [(sx * 0.056, 0.014, 0.0), (sx * 0.054, 0.050, -0.030), (sx * SX, 0.096, SZ)], 0.0042,
              mat='metal', segs=10, smooth=1)
        b.cyl('brace_b%d' % sx, 0.0070, 0.0100, (sx * 0.0585, 0.014, 0.0), axis='X', mat='metal', segs=14, bevel=0.0010)
    # cross plates and the skid plate
    b.box('cross_r', (2 * SX + 0.010, 0.026, 0.0060), (0, 0.084, SZ), mat='primary', bevel=0.0016)
    b.box('cross_f', (2 * SX + 0.010, 0.040, 0.0060), (0, 0.206, SZ), mat='primary', bevel=0.0016)
    pl = b.loft('plate', [dict(y=0.092, w=0.040, h=0.0050, z=SZ - 0.0015, r=0.0015),
                          dict(y=0.190, w=0.040, h=0.0050, z=SZ - 0.0015, r=0.0015)], mat='primary', bevel=0.0006, interp=0)
    PB = SZ - 0.0040
    b.cut(pl, mslot(b, 'plate_sl', [(0.032, 0.0070, 0.02, (0, 0.118, PB), (0, 90, 0)),
                                    (0.032, 0.0070, 0.02, (0, 0.162, PB), (0, 90, 0))]))
    # side gusset plates (accessory mounts)
    GX = SX + 0.0070
    for sx, ax in ((1, 'X'), (-1, '-X')):
        g = b.profile('gusset%d' % sx, fillet([(0.100, SZ - 0.006), (0.176, SZ - 0.006), (0.176, SZ + 0.012),
                                               (0.160, SZ + 0.022), (0.116, SZ + 0.022), (0.100, SZ + 0.012)], 0.004),
                      0.0040, loc=(sx * (GX - 0.0020), 0, 0), mat='primary', bevel=0.0008)
        b.cut(g, mslot(b, 'gus_sl%d' % sx, [(0.032, 0.0070, 0.02, (sx * GX, 0.138, SZ + 0.008))]))
        for yy in (0.106, 0.170):
            b.screw('gus_sc%d_%d' % (sx, int(yy * 1e3)), (sx * GX, yy, SZ), axis=ax, r=0.0024, height=0.0010)
    # forward handle under the front cross plate
    HY = 0.206
    g = zloft(b, 'fgrip', [dict(z=SZ - 0.098, w=0.030, d=0.032, r=0.013), dict(z=SZ - 0.090, w=0.037, d=0.039, r=0.017),
                           dict(z=SZ - 0.052, w=0.033, d=0.035, r=0.015), dict(z=SZ - 0.016, w=0.035, d=0.037, r=0.016),
                           dict(z=SZ - 0.002, w=0.040, d=0.042, r=0.012)], HY, mat='secondary', bevel=0.0)
    gr = []
    for k in range(7):
        zz = SZ - 0.082 + k * 0.0100
        gr += [((0.050, 0.0050, 0.0020), (0, HY + 0.0190, zz)), ((0.050, 0.0050, 0.0020), (0, HY - 0.0190, zz))]
    b.cut(g, mbox(b, 'fgrip_gr', gr, bevel=0))
    zloft(b, 'fgrip_cap', [dict(z=SZ - 0.103, w=0.031, d=0.033, r=0.013), dict(z=SZ - 0.097, w=0.032, d=0.034, r=0.014)],
          HY, mat='metal', bevel=0.0008, interp=0)
    b.screw('fgrip_sc', (0, HY, SZ - 0.103), axis='-Z', r=0.0040, height=0.0012, kind='slot')
    # rubber skid shoes at the front bend
    for sx in (1, -1):
        b.box('shoe%d' % sx, (0.016, 0.040, 0.006), (sx * SX, 0.250, SZ - 0.0070), rot=(4, 0, 0), mat='rubber', bevel=0.0020)
    b.text('t_skid', 'HRA', 0.0050, (GX + 0.0001, 0.138, SZ + 0.0165), side='right')
    b.socket('rail_bottom', (0, 0.140, PB), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-GX, 0.138, SZ + 0.008), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (GX, 0.138, SZ + 0.008), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
