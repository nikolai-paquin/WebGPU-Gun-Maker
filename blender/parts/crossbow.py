"""Crossbow platform (group `crossbow`): the Arden Bowworks "Strix-4", a tactical crossbow for 20 in bolts (fictional).

Receiver layout (receiver space, origin = bolt axis at the FRONT face of the flight rail, body to -Y):
    flight rail   y [-0.415, 0]  32 mm wide, deck z = -0.004 (steel flight strips to z = -0.0027), bottom z = -0.040,
                  centre groove 7 mm wide down to z = -0.016, cable slot through the sides y [-0.105, -0.045] z [-0.021, -0.011]
    latch line    y = -0.398 (LY): the drawn string and the bolt's nock sit here; latch tower front face y = -0.403
    tower         y [-0.510, -0.403] up to z = 0.0345; scope bridge cantilevers forward to y = -0.300; rail top z = 0.044
    lower / grip  trigger box under the tower, integral grip raked 16 deg, guard y [-0.467, -0.385]
    stock         socket (0, -0.512, -0.012) on the steel end plate (38 x 74 mm)
    forend        socket (0, -0.300, 0); the forend hangs on the rail's lower half, y [-0.300, -0.130]

Magazine socket: (0, LY, 0) with rot (0, 0, 0). Bolt parts are modelled ALONG THEIR OWN AXIS (+Y), origin = the point of
the nock where the string sits, so they lie in the flight groove pointing at the target with no socket rotation.

Limb assemblies (slot `barrel`) carry riser, limbs, cams, cables, string (drawn back to LY) and stirrup. Cables of the
compound assemblies must cross the rail inside the cable slot (y about -0.08, z about -0.016).
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

LY = -0.398            # latch / string line
DECK = -0.004
RAIL_W = 0.032
RAIL_BOT = -0.040
BODY_R = -0.510
STOCK_Z = -0.012
BR_TOP = 0.0345
OPT_Z = 0.044
FORE_Y = -0.300
FORE_L = 0.170
RAKE = 16.0
_R = math.radians(RAKE)
DIR = (-math.sin(_R), -math.cos(_R))
NRM = (math.cos(_R), -math.sin(_R))
GP = (-0.478, -0.048)
GRIP_ROT = (-(90.0 + RAKE), 0, 0)
BOLT_L = 0.508
SHAFT_R = 0.0044
CAB_Z = -0.016


# ---------------------------------------------------------------------------- helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def G3(t, s, x=0.0):
    return (x, GP[0] + t * DIR[0] + s * NRM[0], GP[1] + t * DIR[1] + s * NRM[1])


def gsec(t, f, r, w, rf, rr):
    return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rb=rr)


def _fillet(pts, r, n=4):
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


def _boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    bm = bmesh.new()
    for it in items:
        size, loc = it[0], it[1]
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        vs = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _cyls(b, name, items, axis='X', mat='metal', segs=12, bevel=0.0, node=None):
    bm = bmesh.new()
    for it in items:
        r, length, loc = it[0], it[1], it[2]
        rot = it[3] if len(it) > 3 else (0, 0, 0)
        vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                   radius1=r, radius2=r, depth=length)['verts']
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot) @ lib._AXIS[axis], verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


_AX = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}


def _slots(b, name, items, mat='primary', bevel=0.0, node=None, segs=6):
    """Rounded-end slots in one mesh. items = [(length, width, depth, loc, long, deep[, rot])]"""
    bm = bmesh.new()
    for it in items:
        length, width, depth, loc, lng, deep = it[:6]
        rot = it[6] if len(it) > 6 else (0, 0, 0)
        r = width / 2
        half = max(0.0, length / 2 - r)
        pts = []
        for k in range(segs + 1):
            a = -math.pi / 2 + math.pi * k / segs
            pts.append((half + r * math.cos(a), r * math.sin(a)))
        for k in range(segs + 1):
            a = math.pi / 2 + math.pi * k / segs
            pts.append((-half + r * math.cos(a), r * math.sin(a)))
        u, w = _AX[lng], _AX[deep]
        v = w.cross(u)
        M = lib._xf(loc, rot) @ Matrix((u, v, w)).transposed().to_4x4()
        vb = [bm.verts.new(M @ Vector((p[0], p[1], -depth / 2))) for p in pts]
        vt = [bm.verts.new(M @ Vector((p[0], p[1], depth / 2))) for p in pts]
        n = len(pts)
        bm.faces.new(list(reversed(vb)))
        bm.faces.new(vt)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _prof_cut(b, target, pts, width, x=0.0, r=0.003):
    return b.cut(target, b.profile('pc', _fillet(pts, r), width, loc=(x, 0, 0), bevel=0))


def _plate(b, name, xy, z0, z1, mat='primary', bevel=0.0008, node=None, mirror=False):
    """Polygon in the XY plane extruded along Z from z0 to z1 (limbs, riser arms, wings)."""
    bm = bmesh.new()
    sx = -1 if mirror else 1
    vs = [bm.verts.new((sx * x, y, z0)) for (x, y) in xy]
    face = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, 0, z1 - z0), verts=[e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _sweep(b, name, pts, r, segs=8, mat='metal', node=None, closed=False):
    """Round tube along a 3D polyline."""
    P = [Vector(p) for p in pts]
    n = len(P)
    bm = bmesh.new()
    rings = []
    for i in range(n):
        if closed:
            tan = P[(i + 1) % n] - P[i - 1]
        else:
            tan = P[min(n - 1, i + 1)] - P[max(0, i - 1)]
        tan.normalize()
        ref = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
        n1 = tan.cross(ref).normalized()
        n2 = tan.cross(n1).normalized()
        rings.append([bm.verts.new(P[i] + n1 * (r * math.cos(2 * math.pi * k / segs)) + n2 * (r * math.sin(2 * math.pi * k / segs)))
                      for k in range(segs)])
    m = n if closed else n - 1
    for i in range(m):
        a, c = rings[i], rings[(i + 1) % n]
        for k in range(segs):
            j = (k + 1) % segs
            bm.faces.new((a[k], a[j], c[j], c[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def _spline(pts, n=8):
    """Catmull-Rom through 2D points."""
    P = [Vector(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for j in range(n):
            t = j / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return out


def _limb(b, name, pts, t0, t1, z0, z1, mat='secondary', mirror=False, bevel=0.0012):
    """Leaf-spring limb: centre line through `pts` (XY), thickness t0 at the root tapering to t1, between z0 and z1."""
    C = _spline(pts, 7)
    n = len(C)
    L, Rr = [], []
    for i, p in enumerate(C):
        tan = (C[min(n - 1, i + 1)] - C[max(0, i - 1)]).normalized()
        nr = Vector((-tan.y, tan.x))
        t = (t0 + (t1 - t0) * i / (n - 1)) / 2
        L.append(tuple(p + nr * t))
        Rr.append(tuple(p - nr * t))
    return _plate(b, name, L + list(reversed(Rr)), z0, z1, mat=mat, bevel=bevel, mirror=mirror)


def _tangent(P, C, r, outer=True):
    """Tangent point on circle (C, r) seen from P; outer = the one with the larger x."""
    P, C = Vector(P), Vector(C)
    v = P - C
    d = v.length
    a = math.acos(min(1.0, r / d))
    phi = math.atan2(v.y, v.x)
    c1 = C + Vector((math.cos(phi + a), math.sin(phi + a))) * r
    c2 = C + Vector((math.cos(phi - a), math.sin(phi - a))) * r
    if outer:
        return c1 if c1.x > c2.x else c2
    return c1 if c1.x < c2.x else c2


# ---------------------------------------------------------------------------- receiver
@part(id="crossbow_receiver", name="Arden Strix-4 Trigger Frame", slot="receiver",
      base={"class": "bow", "projectile": "bolt", "gravity": 0.6, "damage": 120, "fireRate": 60, "recoil": 0.6,
            "spread": 0.5, "adsSpread": 0.05, "adsTime": 0.3, "mobility": 0.95, "range": 60, "velocity": 95,
            "loudness": 0.1, "modes": ["semi"], "caliber": "20 IN BOLT"},
      props=dict(platform="CROSSBOW", boltTravel=0.01),
      desc="Trigger box with an anti-dry-fire latch, integral pistol grip, a grooved flight rail and a scope bridge "
           "cantilevered over the string.")
def crossbow_receiver(b):
    # ================= flight rail
    rail = b.loft('rail', [S(-0.415, RAIL_W, 0.036, 0.0012, -0.022, rb=0.009), S(-0.130, RAIL_W, 0.036, 0.0012, -0.022, rb=0.009),
                           S(-0.110, RAIL_W, 0.036, 0.0012, -0.022, rb=0.009), S(-0.030, RAIL_W, 0.034, 0.0012, -0.021, rb=0.010),
                           S(0.0, RAIL_W, 0.034, 0.0012, -0.021, rb=0.010)], bevel=0.0006, segs=5, interp=1)
    b.cut(rail, b.box('groove', (0.0070, 0.430, 0.012), (0, -0.205, -0.010), bevel=0))
    # cable slot (compound cables cross here), side pockets above the forend, flutes ahead of the trigger box
    b.cut(rail, _slots(b, 'cable_slot', [(0.060, 0.010, 0.05, (0, -0.075, CAB_Z), 'Y', 'X')]))
    b.cut(rail, _slots(b, 'pockets', [(0.022, 0.0068, 0.0036, (s * RAIL_W / 2, -0.285 + i * 0.030, -0.0128), 'Y', 'X')
                                      for s in (1, -1) for i in range(6)], segs=3))
    b.cut(rail, _slots(b, 'flutes', [(0.050, 0.0090, 0.0036, (s * RAIL_W / 2, -0.338, -0.0275), 'Y', 'X') for s in (1, -1)], segs=4))
    b.cut(rail, _slots(b, 'nose_fl', [(0.026, 0.0070, 0.0036, (s * RAIL_W / 2, -0.024, -0.0270), 'Y', 'X') for s in (1, -1)], segs=4))
    # polished steel flight strips either side of the groove
    _boxes(b, 'deck', [((0.0115, 0.400, 0.0016), (s * 0.00925, -0.2005, -0.0035)) for s in (1, -1)], mat='bare', bevel=0.0003)
    # forend dovetail under the rail and a sling stud near the nose
    b.profile('dovetail', [(-0.296, -0.039), (-0.134, -0.039), (-0.138, -0.0445), (-0.292, -0.0445)], 0.014, mat='metal',
              bevel=0.0005)
    b.cyl('stud', 0.0032, 0.008, (0, -0.118, -0.0425), axis='Z', mat='metal', segs=12, bevel=0.0005)
    b.tube('stud_ring', 0.0068, 0.0046, 0.003, (0, -0.118, -0.0500), axis='X', mat='metal', segs=14)
    for s in (1, -1):
        b.screw('nose_scr%d' % s, (s * 0.0160, -0.0080, -0.0130), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')

    # ================= trigger box (lower) and latch tower
    L = dict(r=0.006, rt=0.003)
    lo = b.loft('lower', [S(-0.510, 0.0370, 0.042, z=-0.027, **L), S(-0.502, 0.0400, 0.044, z=-0.028, **L),
                          S(-0.470, 0.0400, 0.044, z=-0.028, **L), S(-0.400, 0.0400, 0.044, z=-0.028, **L),
                          S(-0.372, 0.0390, 0.042, z=-0.027, **L), S(-0.348, 0.0350, 0.036, z=-0.0245, **L),
                          S(-0.336, 0.0330, 0.033, z=-0.0235, **L)], bevel=0.0006, segs=5, interp=2)
    T = dict(r=0.003, rt=0.0055)
    tw = b.loft('tower', [S(-0.510, 0.0330, 0.034, z=0.0070, **T), S(-0.500, 0.0360, 0.0400, z=0.0100, **T),
                          S(-0.490, 0.0360, 0.0445, z=0.01225, **T), S(-0.412, 0.0360, 0.0445, z=0.01225, **T),
                          S(-0.403, 0.0340, 0.0445, z=0.01225, **T)], bevel=0.0007, segs=5, interp=1)
    # latch mouth in the tower's front face
    b.cut(tw, b.box('mouth', (0.0200, 0.012, 0.0150), (0, -0.403, 0.0020), bevel=0))
    b.box('mouth_liner', (0.0190, 0.004, 0.0140), (0, -0.4105, 0.0020), mat='metal', bevel=0)
    # recessed side panels (tower: markings; lower: grip-frame pocket)
    for s in (1, -1):
        b.cut(tw, b.profile('tpanel', _fillet([(-0.488, 0.0010), (-0.418, 0.0010), (-0.418, 0.0260), (-0.482, 0.0260),
                                               (-0.488, 0.0200)], 0.0025, 2), 0.003, loc=(s * 0.0180, 0, 0), bevel=0))
        b.cut(lo, b.profile('lpanel', _fillet([(-0.440, -0.0420), (-0.368, -0.0390), (-0.360, -0.0180), (-0.440, -0.0180)],
                                              0.0025, 2), 0.003, loc=(s * 0.0200, 0, 0), bevel=0))
        for k, (y, z) in enumerate(((-0.4830, 0.0045), (-0.4225, 0.0225))):
            b.screw('ts%d%d' % (s, k), (s * 0.0165, y, z), axis='X' if s > 0 else '-X', r=0.0019, height=0.0013, kind='torx')
    # steel end plate for the stock
    b.loft('end_plate', [S(-0.5125, 0.0370, 0.0730, 0.008, STOCK_Z), S(-0.5105, 0.0384, 0.0745, 0.008, STOCK_Z),
                         S(-0.5060, 0.0384, 0.0745, 0.008, STOCK_Z)], mat='metal', bevel=0.0006, segs=4, interp=0)

    # ================= scope bridge, cantilevered forward over the string
    b.loft('bridge', [S(-0.420, 0.0250, 0.0125, 0.003, 0.02825), S(-0.345, 0.0250, 0.0125, 0.003, 0.02825),
                      S(-0.318, 0.0240, 0.0095, 0.003, 0.02975), S(-0.300, 0.0220, 0.0070, 0.0025, 0.0310)],
           bevel=0.0006, segs=4, interp=1)
    b.profile('gusset', _fillet([(-0.404, 0.0225), (-0.404, 0.0130), (-0.396, 0.0130), (-0.372, 0.0225)], [0, 0, 0.002, 0], 2),
              0.016, bevel=0.0006, round=0.002)
    b.rail('top_rail', 0.190, (0, -0.495, BR_TOP))
    _cyls(b, 'br_scr', [(0.0021, 0.0014, (sx * 0.0128, y, 0.0285)) for sx in (1, -1) for y in (-0.385, -0.335)], mat='bare',
          segs=6, bevel=0.0003)
    # bolt-retention spring under the bridge
    b.profile('ret_spring', [(-0.350, 0.0222), (-0.350, 0.0212), (-0.330, 0.0150), (-0.314, 0.0052), (-0.309, 0.0050),
                             (-0.303, 0.0080), (-0.304, 0.0088), (-0.309, 0.0060), (-0.313, 0.0062), (-0.329, 0.0158)],
              0.0056, mat='bare', bevel=0.0)
    b.screw('ret_scr', (0, -0.345, 0.0220), axis='-Z', r=0.0020, height=0.0012, kind='slot')

    # ================= latch (slides back on firing): claw over the string + anti-dry-fire arm
    _boxes(b, 'claw', [((0.0170, 0.0110, 0.0040), (0, -0.4005, 0.0062)),
                       ((0.0032, 0.0030, 0.0070), (0.0069, -0.3945, 0.0015)),
                       ((0.0032, 0.0030, 0.0070), (-0.0069, -0.3945, 0.0015)),
                       ((0.0170, 0.0030, 0.0090), (0, -0.4045, 0.0010))], mat='bare', bevel=0.0005, node='anim_bolt')
    b.box('adf_arm', (0.0034, 0.0200, 0.0024), (0, -0.3900, 0.0094), rot=(-6, 0, 0), mat='metal', bevel=0.0005,
          node='anim_bolt')
    b.box('adf_tip', (0.0034, 0.0030, 0.0040), (0, -0.3810, 0.0072), mat='accent', bevel=0.0005, node='anim_bolt')

    # ================= integral pistol grip
    gloc = (0, GP[0], GP[1])
    keys = [(-0.012, 0.0215, -0.0240, 0.0300, 0.007, 0.011), (0.006, 0.0205, -0.0235, 0.0300, 0.008, 0.012),
            (0.030, 0.0200, -0.0250, 0.0320, 0.009, 0.014), (0.058, 0.0205, -0.0265, 0.0332, 0.010, 0.015),
            (0.082, 0.0215, -0.0255, 0.0326, 0.010, 0.014), (0.094, 0.0225, -0.0250, 0.0320, 0.009, 0.012)]
    grip = b.loft('grip', [gsec(*k) for k in keys], loc=gloc, rot=GRIP_ROT, segs=5, interp=2)
    b.loft('grip_cap', [gsec(0.0925, 0.0228, -0.0252, 0.0322, 0.009, 0.012), gsec(0.0950, 0.0242, -0.0262, 0.0340, 0.010, 0.013),
                        gsec(0.0990, 0.0240, -0.0260, 0.0336, 0.010, 0.013)], loc=gloc, rot=GRIP_ROT, mat='secondary',
           bevel=0.0006, segs=5, interp=0)
    gp = [G3(0.020, 0.0120)[1:], G3(0.030, 0.0165)[1:], G3(0.086, 0.0170)[1:], G3(0.086, -0.0190)[1:], G3(0.020, -0.0170)[1:]]
    b.profile('grip_panel', _fillet(gp, [0.003, 0.004, 0.005, 0.005, 0.005], 3), 0.0348, mat='rubber', round=0.0030, bevel=0.0)
    _boxes(b, 'grip_ribs', [((0.0362, 0.0260, 0.0022), G3(0.0300 + i * 0.0085, -0.0010), (-RAKE, 0, 0)) for i in range(7)],
           mat='rubber', bevel=0.0004)
    b.cut(grip, _boxes(b, 'g_front', [((0.024, 0.0030, 0.0020), G3(0.0420 + i * 0.0100, 0.0205), (-RAKE, 0, 0))
                                      for i in range(4)]))
    _boxes(b, 'g_back', [((0.016, 0.0022, 0.0030), G3(0.030 + i * 0.0064, -0.0252), (-RAKE, 0, 0)) for i in range(9)],
           mat='rubber', bevel=0.0)
    # beavertail under the end plate
    b.profile('tang', _fillet([(-0.510, -0.046), (-0.488, -0.046), (-0.4975, -0.070), (-0.5065, -0.064), (-0.512, -0.054)],
                              [0.002, 0, 0, 0.004, 0.004], 3), 0.0240, round=0.0040, bevel=0.0006)

    # trigger guard and trigger
    tg_out = [(-0.3800, -0.0440), (-0.3800, -0.0720), (-0.3920, -0.0850), (-0.4520, -0.0850), (-0.4680, -0.0770),
              (-0.4680, -0.0440)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.004, 0.006, 0.006, 0.004, 0]), 0.0130, round=0.0028, bevel=0.0007)
    _prof_cut(b, guard, [(-0.3850, -0.0420), (-0.3850, -0.0705), (-0.3945, -0.0802), (-0.4500, -0.0802),
                         (-0.4630, -0.0745), (-0.4630, -0.0420)], 0.03, r=0.004)
    trig = [(-0.4180, -0.0480), (-0.4275, -0.0480), (-0.4300, -0.0570), (-0.4290, -0.0660), (-0.4240, -0.0730),
            (-0.4195, -0.0745), (-0.4215, -0.0680), (-0.4225, -0.0590), (-0.4190, -0.0515)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0062, mat='metal', round=0.0010, bevel=0.0004)

    # pins in raised bosses
    for (y, z, r) in ((-0.5000, -0.0400, 0.0024), (-0.4520, -0.0120, 0.0020), (-0.3520, -0.0300, 0.0020)):
        _cyls(b, 'boss', [(r + 0.0022, 0.0012, (s * (0.0200 if y < -0.36 else 0.0176), y, z)) for s in (1, -1)],
              mat='primary', segs=14, bevel=0.0004)
        _cyls(b, 'pin', [(r, 0.0428 if y < -0.36 else 0.0380, (0, y, z))], mat='bare', segs=12)
    # ambi safety above the grip
    sel = [(-0.4760, -0.0300), (-0.4630, -0.0296), (-0.4585, -0.0270), (-0.4630, -0.0244), (-0.4760, -0.0240)]
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0056, 0.0030, (s * 0.0212, -0.4740, -0.0270), axis='X', mat='metal', segs=14, bevel=0.0005)
        b.profile('sel_lever%d' % s, _fillet(sel, 0.0012, 2), 0.0026, loc=(s * 0.0236, 0, 0), mat='metal', bevel=0.0005)
        sd = 'right' if s > 0 else 'left'
        b.text('m_fire%d' % s, "F", 0.0030, (s * 0.0201, -0.4520, -0.0268), side=sd)
        b.text('m_safe%d' % s, "S", 0.0030, (s * 0.0201, -0.4925, -0.0268), side=sd)
    b.cyl('fire_dot', 0.0011, 0.0008, (-0.0201, -0.4520, -0.0222), axis='X', mat='accent', segs=10, bevel=0)
    # cocked indicator pin (left) and a QD sling cup (right) on the tower
    b.cyl('cock_pin', 0.0022, 0.0030, (-0.0180, -0.4960, 0.0120), axis='X', mat='accent', segs=12, bevel=0.0004)
    qd = b.cyl('qd_boss', 0.0062, 0.0030, (0.0180, -0.4985, 0.0100), axis='X', mat='primary', segs=14, bevel=0.0008)
    b.cut(qd, b.cyl('qd_hole', 0.0038, 0.008, (0.0200, -0.4985, 0.0100), axis='X', segs=16))

    # markings
    b.text('m_model', "STRIX-4", 0.0052, (0.0166, -0.4530, 0.0155), side='right')
    b.text('m_warn', "NO DRY FIRE", 0.0024, (0.0166, -0.4530, 0.0072), side='right')
    b.text('m_maker', "ARDEN", 0.0040, (-0.0166, -0.4530, 0.0160), side='left')
    b.text('m_serial', "AB-04117", 0.0026, (-0.0166, -0.4530, 0.0080), side='left')
    b.text('m_cal', "20 IN BOLT", 0.0030, (0.0186, -0.4020, -0.0290), side='right')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['crossbow'], default='crossbow_limbs_compound', label='Limbs')
    b.socket('magazine', (0, LY, 0), slot='magazine', tags=['crossbow'], default='crossbow_bolt_broadhead', label='Bolt')
    b.socket('stock', (0, -0.5125, STOCK_Z), slot='stock', tags=['crossbow'], default='crossbow_stock_skeleton')
    b.socket('handguard', (0, FORE_Y, 0), slot='handguard', tags=['crossbow'], default='crossbow_forend_wing',
             label='Forend')
    b.socket('optic', (0, -0.400, OPT_Z), slot='optic', tags=['pic'], default='opt_prism_3x')
    b.fx('eject', (0.020, -0.400, 0.004))
    b.fx('sight', (0, -0.440, OPT_Z + 0.014))
    b.fx('hand_r', G3(0.052, -0.002), rot=(-RAKE, 0, 0))


# ---------------------------------------------------------------------------- limb assemblies
def _riser_core(b, w=0.046, front=0.050):
    """Centre block bolted to the rail nose, with a U collar wrapping the rail and the flight groove carried through."""
    core = b.loft('core', [S(0.0, w, 0.044, 0.004, -0.026, rb=0.010), S(0.012, w + 0.002, 0.046, 0.004, -0.027, rb=0.011),
                           S(front - 0.012, w, 0.044, 0.004, -0.026, rb=0.011), S(front, w - 0.010, 0.034, 0.004, -0.022, rb=0.010)],
                  bevel=0.0007, segs=5, interp=2)
    b.cut(core, b.box('groove', (0.0070, front + 0.02, 0.012), (0, front / 2, -0.010), bevel=0))
    col = b.loft('collar', [S(-0.034, 0.0400, 0.0420, 0.004, -0.0255, rb=0.011), S(-0.028, 0.0420, 0.0450, 0.004, -0.0270, rb=0.012),
                            S(0.002, 0.0420, 0.0450, 0.004, -0.0270, rb=0.012)], bevel=0.0007, segs=5, interp=1)
    b.cut(col, b.box('col_cav', (RAIL_W + 0.0006, 0.05, 0.060), (0, -0.016, -0.0103), bevel=0))
    for s in (1, -1):
        for y in (-0.024, -0.008):
            b.screw('cs%d%d' % (s, int(-y * 1000)), (s * 0.0208, y, -0.0300), axis='X' if s > 0 else '-X', r=0.0024, kind='hex')
    _boxes(b, 'deck', [((0.0115, front - 0.004, 0.0016), (s * 0.00925, front / 2 - 0.001, -0.0035)) for s in (1, -1)],
           mat='bare', bevel=0.0003)
    return core


def _riser_arms(b, keys, fork=None, win=True):
    """Riser arms lofted outward along X from the core to the limb roots.
    keys = [(x, depth_y, height, y_centre, z_centre)] for the RIGHT arm (mirrored for the left);
    fork = (x0, x1, z, gap): slot cut front-to-back that splits the arm's end into an upper and a lower tine."""
    for s in (1, -1):
        arm = b.loft('arm%d' % s, [dict(y=x, w=d, h=h, z=z, x=-s * yc, r=min(d, h) * 0.28) for (x, d, h, yc, z) in keys],
                     rot=(0, 0, -90 * s), bevel=0.0, segs=5, interp=2)
        if fork:
            x0, x1, z, gap = fork
            b.cut(arm, _slots(b, 'fork', [(x1 - x0 + 0.04, gap, 0.2, (s * ((x0 + x1) / 2 + 0.02), 0.03, z), 'X', 'Y')], segs=6))
        if win:
            k0, k1 = keys[0], keys[1]
            xm = (k0[0] + k1[0]) / 2 + 0.004
            b.cut(arm, _slots(b, 'win', [(k0[1] * 0.50, (k1[0] - k0[0]) * 0.55, 0.2, (s * xm, (k0[3] + k1[3]) / 2, 0), 'Y', 'Z')], segs=6))


def _limb_bolts(b, x, y, zs, r=0.0046):
    """Hex limb bolts on the riser's front face."""
    _cyls(b, 'limb_bolts', [(r, 0.0040, (s * x, y, z)) for s in (1, -1) for z in zs], axis='Y', mat='bare', segs=6, bevel=0.0006)
    _cyls(b, 'limb_wash', [(r + 0.0018, 0.0012, (s * x, y - 0.0020, z)) for s in (1, -1) for z in zs], axis='Y', mat='metal', segs=16)


def _stirrup(b, hw, y0, y1, z, r=0.0045, cr=0.022, mat='metal', tread=False):
    """Foot stirrup: a U of round bar in the XY plane, legs entering the riser at y0."""
    pts = [(hw, y0, z)]
    for k in range(7):
        a = math.radians(90.0 * k / 6)
        pts.append((hw - cr + cr * math.cos(a), y1 - cr + cr * math.sin(a), z))
    for k in range(7):
        a = math.radians(90 + 90.0 * k / 6)
        pts.append((-hw + cr + cr * math.cos(a), y1 - cr + cr * math.sin(a), z))
    pts.append((-hw, y0, z))
    _sweep(b, 'stirrup', pts, r, segs=10, mat=mat)
    if tread:
        b.cyl('tread', r + 0.0022, 2 * (hw - cr) - 0.004, (0, y1, z), axis='X', mat='rubber', segs=16, bevel=0.0008)
        _cyls(b, 'tread_ribs', [(r + 0.0030, 0.0030, (x * 0.012, y1, z)) for x in range(-int((hw - cr) / 0.012) + 0, int((hw - cr) / 0.012) + 1)],
              axis='X', mat='rubber', segs=12)


def _string(b, ends, r=0.0019, serve=0.11):
    """Drawn string from the two take-off points (right one given as an XY point; mirrored) back to the latch."""
    E = Vector(ends)
    Lp = Vector((0.0, LY))
    pts = [(-E.x, E.y, 0), (-0.0035, LY, 0), (0.0035, LY, 0), (E.x, E.y, 0)]
    _sweep(b, 'string', pts, r, segs=8, mat='accent')
    q = Lp.lerp(E, serve)
    _sweep(b, 'serving', [(-q.x, q.y, 0), (-0.0035, LY, 0), (0.0035, LY, 0), (q.x, q.y, 0)], r + 0.0007, segs=8, mat='secondary')
    for s in (1, -1):
        a, c = Lp.lerp(E, 0.90), Lp.lerp(E, 0.995)
        _sweep(b, 'end_serve', [(s * a.x, a.y, 0), (s * c.x, c.y, 0)], r + 0.0006, segs=8, mat='secondary')


def _cam(b, axle, r, ecc, zt, zb, s, holes=5):
    """Eccentric cam on a vertical axle at XY `axle` (right side; s = -1 mirrors). Returns the string take-off point."""
    cx, cy = axle[0] + ecc[0], axle[1] + ecc[1]
    g = 0.0026
    cam = b.lathe('cam', [(-0.0042, r - 0.0016), (-0.0036, r), (-0.0014, r), (-0.0008, r - g), (0.0008, r - g),
                          (0.0014, r), (0.0036, r), (0.0042, r - 0.0016)], loc=(s * cx, cy, 0), axis='Z', mat='metal', segs=36)
    hr = r * 0.26
    b.cut(cam, _cyls(b, 'cam_holes', [(hr, 0.02, (s * cx + r * 0.58 * math.cos(math.radians(a + 20)),
                                                  cy + r * 0.58 * math.sin(math.radians(a + 20)), 0))
                                      for a in range(0, 360, 360 // holes)
                                      if (Vector((s * cx + r * 0.58 * math.cos(math.radians(a + 20)),
                                                  cy + r * 0.58 * math.sin(math.radians(a + 20)))) - Vector((s * axle[0], axle[1]))).length > hr + 0.007],
                     axis='Z', segs=14))
    b.lathe('cam_mod', [(-0.0040, 0.0100), (-0.0034, 0.0118), (-0.0010, 0.0118), (-0.0006, 0.0100), (0.0006, 0.0100),
                        (0.0010, 0.0118), (0.0034, 0.0118), (0.0040, 0.0100)], loc=(s * axle[0], axle[1], CAB_Z), axis='Z',
            mat='bare', segs=24)
    b.cyl('cam_hub', 0.0068, CAB_Z * -1 + 0.004, (s * axle[0], axle[1], CAB_Z / 2 + 0.002), axis='Z', mat='metal', segs=16,
          bevel=0.0005)
    b.cyl('axle', 0.0030, zt - zb + 0.008, (s * axle[0], axle[1], (zt + zb) / 2), axis='Z', mat='bare', segs=12, bevel=0.0005)
    _cyls(b, 'eclips', [(0.0052, 0.0012, (s * axle[0], axle[1], z)) for z in (zt + 0.0016, zb - 0.0016)], axis='Z',
          mat='metal', segs=12)
    T = _tangent((0.0, LY), (cx, cy), r - g + 0.0019, outer=True)
    return T


def _cables(b, axle, r=0.0016):
    """Two crossing cables between the cam modules, running through the rail's cable slot."""
    ax, ay = axle
    for s, dz in ((1, 0.0016), (-1, -0.0016)):
        _sweep(b, 'cable%d' % s, [(s * ax, ay - 0.0108, CAB_Z + dz), (-s * ax, ay + 0.0040, CAB_Z + dz)], r, segs=8, mat='accent')
        _sweep(b, 'cable_srv%d' % s, [(s * 0.030, ay - 0.0108 + (0.0148 * (ax - 0.030) / (2 * ax)), CAB_Z + dz),
                                      (-s * 0.030, ay - 0.0108 + (0.0148 * (ax + 0.030) / (2 * ax)), CAB_Z + dz)],
               r + 0.0006, segs=8, mat='secondary')


@part(id="crossbow_limbs_recurve", name="Strix Compact Recurve Prod", slot="barrel", fits=["crossbow"],
      mods=dict(velocity=-0.12, damage=-0.08, range=-0.12, mobility=0.06, adsTime=-0.08, recoil=-0.10),
      desc="Short one-piece recurve limbs with no cams or cables: light, quick to shoulder and simple, but slower bolts.")
def crossbow_limbs_recurve(b):
    _riser_core(b, w=0.044, front=0.046)
    z0, z1 = -0.016, 0.016
    _riser_arms(b, [(0.019, 0.040, 0.040, 0.024, -0.006), (0.040, 0.036, 0.046, 0.029, -0.001), (0.062, 0.026, 0.042, 0.034, 0.0),
                    (0.080, 0.021, 0.040, 0.0335, 0.0)])
    cl = [(0.052, 0.0355), (0.105, 0.0300), (0.160, 0.0050), (0.198, -0.0400), (0.218, -0.0740), (0.238, -0.0880)]
    for m in (False, True):
        _limb(b, 'limb', cl, 0.0125, 0.0058, z0, z1, mirror=m)
    _limb_bolts(b, 0.068, 0.0465, (-0.009, 0.009))
    # limb tips: steel string nocks
    for s in (1, -1):
        b.box('tip%d' % s, (0.0090, 0.0170, z1 - z0 + 0.003), (s * 0.2330, -0.0850, 0), rot=(0, 0, -s * 52), mat='metal',
              bevel=0.0012)
        b.cyl('tip_pin%d' % s, 0.0032, z1 - z0 + 0.010, (s * 0.2385, -0.0895, 0), axis='Z', mat='bare', segs=12, bevel=0.0005)
        # limb dampers
        b.cyl('damp%d' % s, 0.0080, 0.0100, (s * 0.1500, 0.0000, 0), axis='Y', mat='rubber', segs=16, bevel=0.0015,
              rot=(0, 0, -s * 32))
    _string(b, (0.2390, -0.0935))
    _stirrup(b, 0.040, 0.040, 0.118, -0.026, r=0.0040, cr=0.020)
    b.text('m_lb', "150 LB", 0.0040, (0.0, 0.0240, 0.0241), side='top')
    b.fx('muzzle', (0, 0.046, 0))


@part(id="crossbow_limbs_compound", name="Strix Compound Limb Set", slot="barrel", fits=["crossbow"], mods={},
      desc="Split-limb compound assembly with eccentric cams and crossing cables: the balanced standard draw.")
def crossbow_limbs_compound(b):
    _riser_core(b)
    zt0, zt1, zb0, zb1 = 0.010, 0.027, -0.039, -0.022
    _riser_arms(b, [(0.019, 0.044, 0.042, 0.025, -0.008), (0.042, 0.038, 0.058, 0.029, -0.006), (0.064, 0.027, 0.073, 0.0325, -0.006),
                    (0.084, 0.021, 0.074, 0.0285, -0.006)], fork=(0.050, 0.090, -0.006, 0.022))
    axle = (0.188, -0.0720)
    cl = [(0.056, 0.0330), (0.110, 0.0180), (0.158, -0.0220), (axle[0] + 0.002, axle[1] - 0.004)]
    for m in (False, True):
        _limb(b, 'limb_t', cl, 0.0105, 0.0070, zt0, zt1, mirror=m)
        _limb(b, 'limb_b', cl, 0.0105, 0.0070, zb0, zb1, mirror=m)
    _limb_bolts(b, 0.070, 0.0445, ((zt0 + zt1) / 2, (zb0 + zb1) / 2))
    for s in (1, -1):
        T = _cam(b, axle, 0.0270, (0.0070, -0.0050), zt1, zb0, s)
    _string(b, T)
    _cables(b, axle)
    _stirrup(b, 0.046, 0.042, 0.130, -0.028, r=0.0045)
    b.text('m_lb', "185 LB", 0.0040, (0.0, 0.0260, 0.0311), side='top')
    b.fx('muzzle', (0, 0.050, 0))


@part(id="crossbow_limbs_heavy", name="Strix Magnum Wide Compound", slot="barrel", fits=["crossbow"],
      mods=dict(velocity=0.15, damage=0.14, range=0.22, mobility=-0.09, adsTime=0.14, recoil=0.18, loudness=0.25),
      desc="Wide heavy-draw compound limbs with big cams, a treaded foot stirrup and string dampers: hits hardest, "
           "handles like a gate.")
def crossbow_limbs_heavy(b):
    _riser_core(b, w=0.050, front=0.056)
    zt0, zt1, zb0, zb1 = 0.010, 0.030, -0.042, -0.022
    _riser_arms(b, [(0.021, 0.050, 0.044, 0.028, -0.008), (0.050, 0.044, 0.062, 0.034, -0.006), (0.080, 0.031, 0.079, 0.0395, -0.006),
                    (0.104, 0.024, 0.080, 0.0385, -0.006)], fork=(0.064, 0.110, -0.006, 0.024))
    axle = (0.262, -0.0700)
    cl = [(0.072, 0.0400), (0.150, 0.0300), (0.222, -0.0120), (axle[0] + 0.002, axle[1] - 0.004)]
    for m in (False, True):
        _limb(b, 'limb_t', cl, 0.0125, 0.0080, zt0, zt1, mirror=m)
        _limb(b, 'limb_b', cl, 0.0125, 0.0080, zb0, zb1, mirror=m)
    _limb_bolts(b, 0.088, 0.0545, ((zt0 + zt1) / 2, (zb0 + zb1) / 2), r=0.0052)
    for s in (1, -1):
        T = _cam(b, axle, 0.0330, (0.0090, -0.0060), zt1, zb0, s, holes=6)
        # limb-tip braces tying each split pair together
        b.box('brace%d' % s, (0.0200, 0.0085, zt1 - zb0), (s * 0.205, -0.0010, (zt1 + zb0) / 2), rot=(0, 0, -s * 30),
              mat='metal', bevel=0.0012)
        # string dampers: rod back from the riser with a rubber bumper where the string comes to rest
        b.cyl('damp_rod%d' % s, 0.0030, 0.078, (s * 0.0400, -0.0300, 0.0), axis='Y', mat='bare', segs=12, bevel=0.0004)
        b.lathe('damp_cup%d' % s, [(-0.0880, 0.0040), (-0.0860, 0.0085), (-0.0760, 0.0095), (-0.0700, 0.0070), (-0.0660, 0.0045)],
                loc=(s * 0.0400, 0, 0), mat='rubber', segs=18)
        b.cyl('damp_nut%d' % s, 0.0055, 0.0050, (s * 0.0400, 0.0030, 0.0), axis='Y', mat='metal', segs=6, bevel=0.0006)
    _string(b, T, r=0.0021)
    _cables(b, axle, r=0.0018)
    _stirrup(b, 0.058, 0.046, 0.150, -0.030, r=0.0052, cr=0.026, tread=True)
    b.text('m_lb', "225 LB", 0.0044, (0.0, 0.0290, 0.0341), side='top')
    b.fx('muzzle', (0, 0.056, 0))


# ---------------------------------------------------------------------------- bolts (slot magazine)
def _vane(b, ang, y0, L, h, mat, node, x=0.0, z=0.0, name='vane'):
    """Fletching vane on the shaft, standing out at `ang` degrees from +Z about the shaft axis."""
    pts = [(y0, SHAFT_R - 0.0008), (y0 + L, SHAFT_R - 0.0008), (y0 + L * 0.86, SHAFT_R + h * 0.55),
           (y0 + L * 0.40, SHAFT_R + h), (y0 + L * 0.10, SHAFT_R + h * 0.92)]
    return b.profile(name, pts, 0.0011, loc=(x, 0, z), rot=(0, ang, 0), mat=mat, bevel=0.0, node=node)


def _bolt(b, node, head='broad', x=0.0, z=0.0, y=0.0, vane_mat='accent', L=BOLT_L, segs=12):
    """A 20 in bolt along +Y. (x, y, z) = position of the nock's string seat."""
    loc = (x, y, z)
    hl = 0.036 if head == 'broad' else 0.026
    b.lathe('shaft', [(0.009, SHAFT_R), (0.105, SHAFT_R), (0.1055, SHAFT_R + 0.0003), (0.112, SHAFT_R + 0.0003),
                      (0.1125, SHAFT_R), (L - hl - 0.012, SHAFT_R)], loc=loc, mat='secondary', segs=segs, node=node)
    # nock (half-moon, the string sits at y = 0)
    b.lathe('nock', [(-0.0030, SHAFT_R - 0.0008), (-0.0022, SHAFT_R + 0.0002), (0.0090, SHAFT_R + 0.0002), (0.0100, SHAFT_R)],
            loc=loc, mat='accent', segs=segs, node=node)
    # crest wrap and insert
    b.lathe('wrap', [(0.0720, SHAFT_R + 0.0002), (0.0980, SHAFT_R + 0.0002)], loc=loc, mat='mark', segs=segs, node=node)
    b.lathe('insert', [(L - hl - 0.014, SHAFT_R + 0.0003), (L - hl - 0.002, SHAFT_R + 0.0003), (L - hl, SHAFT_R - 0.0006)],
            loc=loc, mat='bare', segs=segs, node=node)
    for a in (180, 60, -60):
        _vane(b, a, 0.014, 0.056, 0.0088, vane_mat if a == 180 else 'secondary', node, x, z).location.y += y
    y0 = L - hl
    if head == 'broad':
        b.lathe('ferrule', [(y0 - 0.001, 0.0036), (y0 + 0.006, 0.0036), (y0 + 0.010, 0.0030), (y0 + 0.030, 0.0018),
                            (y0 + 0.036, 0.0002)], loc=loc, mat='metal', segs=segs, node=node)
        blade = [(y0 + 0.004, 0.0020), (y0 + 0.004, 0.0100), (y0 + 0.009, 0.0138), (y0 + 0.0345, 0.0008), (y0 + 0.030, 0.0004)]
        for a in (0, 120, 240):
            b.profile('blade', blade, 0.0007, loc=loc, rot=(0, a, 0), mat='bare', bevel=0.0, node=node)
    else:
        b.lathe('point', [(y0 - 0.001, 0.0040), (y0 + 0.004, 0.0046), (y0 + 0.012, 0.0046), (y0 + 0.018, 0.0036),
                          (y0 + 0.0235, 0.0018), (y0 + 0.026, 0.0002)], loc=loc, mat='bare', segs=segs, node=node)


@part(id="crossbow_bolt_broadhead", name="Arden Reaver Broadhead Bolt", slot="magazine", fits=["crossbow"],
      mods=dict(damage=0.12, velocity=-0.06, range=-0.10),
      props=dict(magSize=1, reloadTime=1.9, visibleRounds=1),
      desc="Single carbon bolt with a fixed three-blade broadhead: the hardest hit, a little slower and shorter-ranged.")
def crossbow_bolt_broadhead(b):
    _bolt(b, 'round_0', head='broad', vane_mat='accent', segs=16)


@part(id="crossbow_bolt_field", name="Arden Dart Field-Point Bolt", slot="magazine", fits=["crossbow"],
      mods=dict(damage=-0.08, velocity=0.08, range=0.12),
      props=dict(magSize=1, reloadTime=1.7, visibleRounds=1),
      desc="Single lighter bolt with a streamlined field point: flies faster and flatter and nocks quicker, for less damage.")
def crossbow_bolt_field(b):
    _bolt(b, 'round_0', head='field', vane_mat='mark', segs=16)


@part(id="crossbow_mag_repeater", name="Strix R5 Repeating Magazine", slot="magazine", fits=["crossbow"],
      mods=dict(damage=-0.06, velocity=-0.04, mobility=-0.07, adsTime=0.10),
      props=dict(magSize=5, reloadTime=2.6, visibleRounds=1),
      desc="Top-mounted gravity-fed box holding five field-point bolts above the rail: no reload between shots, "
           "at the cost of weight over the bow and slightly softer bolts.")
def crossbow_mag_repeater(b):
    _bolt(b, 'round_0', head='field', vane_mat='mark', segs=12)
    # box above the string path: receiver y [-0.296, +0.030] -> local y0..y1
    y0, y1 = 0.102, 0.428
    zb, zt = 0.0150, 0.0640
    W = 0.0300
    zc, H = (zb + zt) / 2, zt - zb
    box = b.loft('box', [S(y0, W - 0.004, H - 0.008, 0.004, zc), S(y0 + 0.008, W, H, 0.005, zc, rt=0.008),
                         S(y1 - 0.030, W, H, 0.005, zc, rt=0.008), S(y1 - 0.008, W - 0.002, H - 0.010, 0.005, zc - 0.004, rt=0.008),
                         S(y1, W - 0.008, H - 0.022, 0.004, zc - 0.009)], mat='secondary', bevel=0.0007, segs=5, interp=1)
    # side windows showing the stacked shafts
    b.cut(box, _slots(b, 'windows', [(0.070, 0.030, 0.05, (0, y0 + 0.062 + i * 0.090, zc - 0.002), 'Y', 'X') for i in range(3)], segs=5))
    b.box('liner', (0.0040, y1 - y0 - 0.030, H - 0.012), (0, (y0 + y1) / 2 - 0.004, zc), mat='metal', bevel=0)
    for k in range(4):
        z = zb + 0.0085 + k * 0.0100
        for s in (1, -1):
            b.cyl('spare%d%d' % (k, s), SHAFT_R, y1 - y0 - 0.030, (s * 0.0064, (y0 + y1) / 2 - 0.004, z), axis='Y',
                  mat='secondary' if k % 2 else 'metal', segs=10, bevel=0)
    _boxes(b, 'win_bars', [((W + 0.0010, 0.0040, H - 0.004), (0, y0 + 0.107 + i * 0.090, zc)) for i in range(2)],
           mat='secondary', bevel=0.0008)
    # follower slot + thumb tab on top, feed lips underneath
    b.cut(box, _slots(b, 'top_slot', [(0.200, 0.0050, 0.012, (0, (y0 + y1) / 2 - 0.010, zt), 'Y', 'Z')]))
    b.box('tab', (0.0120, 0.0140, 0.0060), (0, y0 + 0.060, zt + 0.0020), mat='accent', bevel=0.0012)
    _boxes(b, 'lips', [((0.0030, y1 - y0 - 0.060, 0.0050), (s * 0.0085, (y0 + y1) / 2, zb - 0.0020)) for s in (1, -1)],
           mat='metal', bevel=0.0006)
    # rear saddle clamping the scope bridge nose, front yoke clamping the rail
    for s in (1, -1):
        b.profile('saddle%d' % s, _fillet([(y0 - 0.040, 0.0200), (y0 + 0.012, 0.0170), (y0 + 0.012, 0.0440), (y0 - 0.040, 0.0420)],
                                          0.004, 3), 0.0040, loc=(s * 0.0150, 0, 0), mat='metal', bevel=0.0007)
        b.screw('sad_scr%d' % s, (s * 0.0170, y0 - 0.022, 0.0300), axis='X' if s > 0 else '-X', r=0.0026, kind='hex')
        b.profile('yoke%d' % s, _fillet([(y1 - 0.062, 0.0200), (y1 - 0.030, 0.0200), (y1 - 0.036, -0.0300), (y1 - 0.056, -0.0300)],
                                        0.004, 3), 0.0045, loc=(s * 0.01835, 0, 0), mat='metal', bevel=0.0007)
        b.screw('yoke_scr%d' % s, (s * 0.0206, y1 - 0.046, -0.0200), axis='X' if s > 0 else '-X', r=0.0026, kind='hex')
        b.box('yoke_sh%d' % s, (0.0070, 0.0300, 0.0050), (s * 0.0170, y1 - 0.046, 0.0185), mat='metal', bevel=0.0010)
    b.text('m_r5', "R5", 0.0070, (W / 2 + 0.0001, y1 - 0.020, zc + 0.004), side='right')
    b.text('m_r5l', "R5", 0.0070, (-W / 2 - 0.0001, y1 - 0.020, zc + 0.004), side='left')


# ---------------------------------------------------------------------------- stocks
def _stock_base(b, mat='primary'):
    base = b.loft('base', [S(0.0, 0.0370, 0.0730, 0.008, 0.0), S(-0.0050, 0.0384, 0.0745, 0.008, 0.0),
                           S(-0.0160, 0.0370, 0.0700, 0.010, -0.0010), S(-0.0260, 0.0300, 0.0580, 0.011, -0.0030)],
                  mat=mat, bevel=0.0008, segs=5, interp=2)
    for s in (1, -1):
        b.screw('bs_t%d' % s, (s * 0.0186, -0.0100, 0.0200), axis='X' if s > 0 else '-X', r=0.0023, kind='hex')
        b.screw('bs_b%d' % s, (s * 0.0186, -0.0100, -0.0220), axis='X' if s > 0 else '-X', r=0.0023, kind='hex')
    return base


@part(id="crossbow_stock_skeleton", name="Strix Skeleton Alloy Stock", slot="stock", fits=["crossbow"],
      mods=dict(mobility=0.03, adsTime=-0.05, recoil=0.06, spread=0.04),
      desc="Open alloy frame with a thin rubber butt plate: light and fast to the shoulder, less planted.")
def crossbow_stock_skeleton(b):
    _stock_base(b)
    W = 0.0220
    out = [(-0.014, 0.0330), (-0.262, 0.0300), (-0.270, 0.0220), (-0.270, -0.0960), (-0.262, -0.1040), (-0.240, -0.1040),
           (-0.060, -0.0330), (-0.014, -0.0330)]
    fr = b.profile('frame', _fillet(out, [0, 0.006, 0.006, 0.006, 0.006, 0.010, 0.02, 0]), W, round=0.0050, bevel=0.0008)
    _prof_cut(b, fr, [(-0.050, 0.0190), (-0.250, 0.0170), (-0.250, -0.0850), (-0.238, -0.0870), (-0.072, -0.0215),
                      (-0.050, -0.0180)], 0.05, r=0.008)
    # lightening slots in the top bar, strut holes
    b.cut(fr, _slots(b, 'top_sl', [(0.040, 0.0090, 0.012, (0, -0.075 - i * 0.056, 0.0260), 'Y', 'Z') for i in range(4)]))
    b.cut(fr, _cyls(b, 'strut_holes', [(0.0036, 0.05, (0, -0.100 - i * 0.034, -0.0398 - i * 0.0133)) for i in range(5)],
                    axis='X', segs=14))
    # cheek tube on the top bar
    b.loft('comb', [S(-0.215, 0.0250, 0.0100, 0.005, 0.0345), S(-0.205, 0.0300, 0.0150, 0.007, 0.0365),
                    S(-0.085, 0.0300, 0.0150, 0.007, 0.0380), S(-0.072, 0.0250, 0.0100, 0.005, 0.0355)], mat='rubber',
           segs=5, interp=1)
    # butt plate
    b.loft('butt_plate', [S(-0.2700, 0.0260, 0.1380, 0.006, -0.0370), S(-0.2730, 0.0300, 0.1420, 0.008, -0.0370),
                          S(-0.2760, 0.0300, 0.1420, 0.008, -0.0370)], mat='metal', bevel=0.0006, segs=4, interp=0)
    pad = b.loft('butt_pad', [S(-0.2880, 0.0250, 0.1340, 0.010, -0.0370), S(-0.2840, 0.0310, 0.1430, 0.010, -0.0370),
                              S(-0.2760, 0.0310, 0.1430, 0.008, -0.0370)], mat='rubber', segs=5, interp=1)
    b.cut(pad, _slots(b, 'pad_gr', [(0.026, 0.0022, 0.004, (0, -0.2880, 0.020 - i * 0.0115), 'X', 'Y') for i in range(11)], segs=3))
    # QD cup and screws
    for s in (1, -1):
        qd = b.cyl('qd%d' % s, 0.0064, 0.0024, (s * (W / 2 + 0.0004), -0.2500, -0.0940), axis='X', mat='metal', segs=16, bevel=0.0006)
        b.cut(qd, b.cyl('qdh', 0.0040, 0.01, (s * (W / 2 + 0.001), -0.2500, -0.0940), axis='X', segs=14))
        b.screw('fs%d' % s, (s * W / 2, -0.2600, 0.0240), axis='X' if s > 0 else '-X', r=0.0022, kind='torx')
        b.screw('fs2%d' % s, (s * W / 2, -0.0400, -0.0250), axis='X' if s > 0 else '-X', r=0.0022, kind='torx')
    b.text('m_sk', "STRIX", 0.0036, (W / 2 + 0.0001, -0.0320, 0.0255), side='right')


@part(id="crossbow_stock_padded", name="Strix Padded Polymer Stock", slot="stock", fits=["crossbow"],
      mods=dict(recoil=-0.12, spread=-0.08, adsTime=0.06, mobility=-0.03),
      desc="Full polymer thumbhole stock with a raised cheek rest and a thick recoil pad: steadier, heavier, slower up.")
def crossbow_stock_padded(b):
    _stock_base(b, mat='secondary')
    P = dict(mat='secondary')
    body = b.loft('body', [S(-0.016, 0.0360, 0.0680, 0.010, -0.0010), S(-0.050, 0.0340, 0.0640, 0.012, -0.0060),
                           S(-0.110, 0.0350, 0.0860, 0.013, -0.0180), S(-0.190, 0.0380, 0.1160, 0.014, -0.0300),
                           S(-0.262, 0.0400, 0.1340, 0.012, -0.0370)], segs=6, interp=3, bevel=0.0, **P)
    # thumbhole and a lightening window
    b.cut(body, _slots(b, 'thumb', [(0.050, 0.030, 0.08, (0, -0.062, -0.0150), 'Y', 'X', (20, 0, 0))], segs=8))
    b.cut(body, b.profile('win', _fillet([(-0.130, -0.0300), (-0.236, -0.0380), (-0.236, -0.0800), (-0.150, -0.0560)], 0.008, 4),
                          0.08, bevel=0))
    # scalloped side panels
    for s in (1, -1):
        b.cut(body, _slots(b, 'scallop', [(0.090, 0.016, 0.004, (s * 0.0198, -0.185, -0.0020), 'Y', 'X', (4, 0, 0))], segs=6))
    # cheek rest (raised, on two posts)
    b.loft('cheek', [S(-0.232, 0.0300, 0.0180, 0.008, 0.0440, rt=0.012), S(-0.218, 0.0400, 0.0260, 0.010, 0.0430, rt=0.016),
                     S(-0.110, 0.0400, 0.0260, 0.010, 0.0445, rt=0.016), S(-0.092, 0.0300, 0.0170, 0.008, 0.0440, rt=0.012)],
           mat='rubber', segs=6, interp=2)
    _cyls(b, 'cheek_posts', [(0.0040, 0.030, (0, y, 0.0240)) for y in (-0.130, -0.200)], axis='Z', mat='bare', segs=12)
    for s in (1, -1):
        for y in (-0.130, -0.200):
            b.cyl('cheek_knob%d' % s, 0.0060, 0.0040, (s * 0.0195, y, 0.0170), axis='X', mat='metal', segs=8, bevel=0.0008)
    # recoil pad with spacer
    b.loft('spacer', [S(-0.2660, 0.0400, 0.1340, 0.012, -0.0370), S(-0.2620, 0.0400, 0.1340, 0.012, -0.0370)], mat='metal',
           segs=5, interp=0, bevel=0.0004)
    pad = b.loft('pad', [S(-0.2900, 0.0320, 0.1220, 0.014, -0.0370), S(-0.2840, 0.0400, 0.1340, 0.013, -0.0370),
                         S(-0.2660, 0.0410, 0.1350, 0.012, -0.0370)], mat='rubber', segs=6, interp=2)
    b.cut(pad, _slots(b, 'pad_gr', [(0.060, 0.0030, 0.004, (s * 0.0205, -0.2760, -0.0370 + i * 0.030), 'Z', 'X')
                                    for s in (1, -1) for i in (-1, 0, 1)][:0] +
                      [(0.030, 0.0024, 0.005, (0, -0.2900, 0.012 - i * 0.0125), 'X', 'Y') for i in range(9)], segs=3))
    # sling slot + stud
    b.cut(body, _slots(b, 'sling', [(0.026, 0.0060, 0.08, (0, -0.246, -0.0890), 'Z', 'X', (0, 0, 0))]))
    b.cyl('stud', 0.0032, 0.008, (0, -0.180, -0.0900), axis='Z', mat='metal', segs=12, bevel=0.0005)
    for s in (1, -1):
        b.screw('ps%d' % s, (s * 0.0190, -0.2480, 0.0100), axis='X' if s > 0 else '-X', r=0.0024, kind='torx')
    b.text('m_pd', "ARDEN", 0.0044, (0.0181, -0.180, -0.0020), side='right')


# ---------------------------------------------------------------------------- forends (slot handguard)
def _forend_body(b, L, bot=-0.060, mat='secondary'):
    """Channel that hangs on the rail's lower half. Local y 0..L."""
    zc, h = (bot - 0.0200) / 2, -0.0200 - bot
    body = b.loft('body', [S(0.0, 0.0400, h - 0.008, 0.004, zc + 0.004, rb=0.010), S(0.012, 0.0460, h, 0.004, zc, rb=0.015),
                           S(L - 0.030, 0.0460, h, 0.004, zc, rb=0.015), S(L - 0.008, 0.0430, h - 0.008, 0.004, zc + 0.004, rb=0.012),
                           S(L, 0.0400, h - 0.014, 0.004, zc + 0.007, rb=0.010)], mat=mat, bevel=0.0006, segs=6, interp=2)
    b.cut(body, b.box('channel', (RAIL_W + 0.0006, L + 0.02, 0.040), (0, L / 2, RAIL_BOT - 0.0003 + 0.020), bevel=0))
    return body


@part(id="crossbow_forend_wing", name="Strix Slim Wing Forend", slot="handguard", fits=["crossbow"],
      mods=dict(adsTime=-0.04, mobility=0.02, recoil=0.05),
      desc="Slim forend with flared wing guards that keep fingers below the string, and one accessory slot underneath.")
def crossbow_forend_wing(b):
    L = FORE_L
    body = _forend_body(b, L, bot=-0.058)
    # wing guards
    for s in (1, -1):
        b.loft('wing%d' % s, [S(0.006, 0.0080, 0.0050, 0.002, -0.0210, x=s * 0.0220), S(0.030, 0.0280, 0.0075, 0.003, -0.0200, x=s * 0.0320),
                              S(0.085, 0.0320, 0.0080, 0.0035, -0.0195, x=s * 0.0340), S(0.140, 0.0280, 0.0075, 0.003, -0.0200, x=s * 0.0320),
                              S(L - 0.006, 0.0080, 0.0050, 0.002, -0.0210, x=s * 0.0220)], mat='secondary', segs=4, interp=3)
        # wing ribs underneath and the grip panel
        _boxes(b, 'wing_ribs%d' % s, [((0.0040, 0.0030, 0.0120), (s * 0.0260, 0.040 + i * 0.030, -0.0285), (0, s * 32, 0))
                                      for i in range(4)], mat='secondary', bevel=0.0006)
        pan = b.profile('panel%d' % s, _fillet([(0.026, -0.0520), (0.144, -0.0520), (0.150, -0.0340), (0.020, -0.0340)], 0.004, 3),
                        0.0030, loc=(s * 0.0226, 0, 0), mat='rubber', bevel=0.0005)
        b.cut(pan, _slots(b, 'pan_gr', [(0.022, 0.0026, 0.006, (s * 0.0240, 0.038 + i * 0.0095, -0.0430), 'Z', 'X', (-25, 0, 0))
                                        for i in range(11)], segs=3))
        b.screw('fs_a%d' % s, (s * 0.0228, 0.0120, -0.0300), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')
        b.screw('fs_b%d' % s, (s * 0.0228, L - 0.0140, -0.0300), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')
    # accessory slots underneath
    b.cut(body, _slots(b, 'mlok', [(0.032, 0.0070, 0.006, (0, y, -0.058), 'Y', 'Z') for y in (0.045, 0.085, 0.125)]))
    b.socket('rail_bottom', (0, 0.085, -0.058), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.fx('hand_l', (0, 0.085, -0.058))


def _spare_bolt(b, x, z, y, tip='field'):
    _bolt(b, None, head=tip, x=x, z=z, y=y, vane_mat='mark', segs=10)


@part(id="crossbow_forend_grip", name="Strix Vertical Grip Forend with Quiver", slot="handguard", fits=["crossbow"],
      mods=dict(recoil=-0.10, spread=-0.08, adsTime=0.07, mobility=-0.05),
      desc="Vertical foregrip under a finger shelf, with a side quiver bracket carrying three spare bolts: steadier "
           "hold, more weight and bulk.")
def crossbow_forend_grip(b):
    L = 0.130
    bot = -0.056
    body = _forend_body(b, L, bot=bot)
    # finger shelf (wide flange between hand and string)
    shelf = b.loft('shelf', [S(0.010, 0.0440, 0.0050, 0.002, -0.0215), S(0.030, 0.0800, 0.0070, 0.003, -0.0205),
                             S(0.095, 0.0800, 0.0070, 0.003, -0.0205), S(L - 0.008, 0.0440, 0.0050, 0.002, -0.0215)],
                   mat='secondary', segs=4, interp=3)
    b.cut(shelf, b.box('sh_ch', (RAIL_W + 0.0006, L, 0.03), (0, L / 2, -0.012), bevel=0))
    # vertical grip (loft along -Z)
    yc = 0.062
    gk = [(0.000, 0.0330, 0.0400, 0.010), (0.012, 0.0300, 0.0340, 0.012), (0.040, 0.0320, 0.0360, 0.014),
          (0.070, 0.0330, 0.0370, 0.014), (0.090, 0.0340, 0.0390, 0.013), (0.098, 0.0300, 0.0340, 0.012)]
    grip = b.loft('vgrip', [dict(y=t, w=w, h=d, r=r, z=0.0) for (t, w, d, r) in gk], loc=(0, yc, bot + 0.004),
                  rot=(-90, 0, 0), mat='secondary', segs=6, interp=2)
    _slots(b, 'vg_ribs', [(0.0385, 0.0030, 0.0345, (0, yc, bot - 0.030 - i * 0.0090), 'Y', 'X') for i in range(6)],
           mat='rubber', bevel=0.0005, segs=4)
    b.cyl('vg_cap', 0.0120, 0.0030, (0, yc, bot - 0.0950), axis='Z', mat='metal', segs=20, bevel=0.0008)
    b.loft('vg_collar', [dict(y=0.0, w=0.0380, h=0.0460, r=0.012, z=0.0), dict(y=0.008, w=0.0350, h=0.0420, r=0.012, z=0.0)],
           loc=(0, yc, bot + 0.001), rot=(-90, 0, 0), mat='metal', segs=6, interp=0, bevel=0.0006)
    for s in (1, -1):
        b.screw('fs_a%d' % s, (s * 0.0228, 0.0140, -0.0340), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')
        b.screw('fs_b%d' % s, (s * 0.0228, L - 0.0160, -0.0340), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')
    # ---- quiver on the left: bracket arm, spine rod, rubber gripper, hood over the points
    qx = -0.0500
    zs = (-0.0640, -0.0760, -0.0880)
    yn = -0.060                                   # nocks (local y); points end at yn + BOLT_L
    b.profile('q_arm', _fillet([(0.030, -0.0300), (0.058, -0.0300), (0.058, -0.0560), (0.030, -0.0560)], 0.004, 3),
              0.0300, loc=(-0.0370, 0, 0), mat='metal', bevel=0.0008)
    b.screw('q_scr', (-0.0520, 0.044, -0.0400), axis='-X', r=0.0030, kind='hex')
    _sweep(b, 'q_spine', [(qx - 0.006, 0.036, -0.0520), (qx - 0.006, yn + BOLT_L - 0.050, -0.0520)], 0.0032, segs=10, mat='metal')
    grp = b.profile('q_grip', _fillet([(0.030, -0.0520), (0.058, -0.0520), (0.058, -0.0950), (0.030, -0.0950)], 0.004, 3),
                    0.0200, loc=(qx - 0.001, 0, 0), mat='rubber', bevel=0.0008)
    b.cut(grp, _cyls(b, 'q_notch', [(SHAFT_R + 0.0002, 0.05, (qx, 0.044, z)) for z in zs], axis='Y', segs=12))
    yh = yn + BOLT_L
    hood = b.loft('q_hood', [S(yh - 0.058, 0.0200, 0.0440, 0.006, -0.0700, x=qx - 0.002), S(yh - 0.050, 0.0300, 0.0560, 0.008, -0.0740, x=qx),
                             S(yh - 0.004, 0.0300, 0.0560, 0.008, -0.0740, x=qx), S(yh + 0.004, 0.0240, 0.0480, 0.008, -0.0740, x=qx)],
                  mat='secondary', bevel=0.0006, segs=5, interp=1)
    b.cut(hood, _slots(b, 'hood_sl', [(0.030, 0.0050, 0.05, (qx, yh - 0.026, z + 0.006), 'Y', 'X') for z in zs]))
    b.box('hood_foam', (0.0240, 0.0300, 0.0440), (qx, yh - 0.026, -0.0760), mat='rubber', bevel=0)
    for z in zs:
        _spare_bolt(b, qx, z, yn)
    b.fx('hand_l', (0, yc, bot - 0.045))
