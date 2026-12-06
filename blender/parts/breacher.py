"""Breacher platform (group `breacher`): the "Oskard HB-10", a stockless heavy sci-fi pump shotgun.

Signature features: two fat tubes stacked vertically (a slab-topped barrel shroud over a magazine tube almost as
thick), exposed gas / feed hoses looping from a manifold on the magazine tube up into the receiver, a short cast
hump-backed receiver with orange warning triangles, a deep raked sculpted pistol grip and a rounded rear cap.

Receiver datum (origin = bore axis at the FRONT face of the receiver):
    receiver   y [-0.210, 0]   z [-0.082, +0.050] (hump)   58 mm wide
    top rail   recessed in the hump, y [-0.148, -0.052], top surface z = RAIL_TOP (+0.0505)
    rear notch y -0.179, notch bottom z = SIGHT_Z (+0.052); front blade on the barrel's muzzle band, same height
    ejection   right side y [-0.118, -0.050]; loading port underneath y [-0.086, -0.008]
    mag tube   axis z = TUBE_Z (-0.056), OD 39 mm; socket (0, 0, TUBE_Z) rot (90, 0, 0)
    forend     socket (0, FE_Y, 0); rides the mag tube, y [0.150, 0.280] closed, slides back TRAVEL (0.08)
    clamp      every mag tube carries its barrel clamp band at y [0.280, 0.304] (barrels are all >= 0.36 long)
    hoses      live on the mag tube between y 0 and 0.066 (always behind the retracted forend)
    grip       socket (0, GRIP_Y, RX_BOT) = (0, -0.150, -0.082)
    rear cap   socket (0, -0.210, STOCK_Z) on the receiver's flat rear face (z -0.064 .. +0.026)
Shells: 10 GA, 64 mm long, hull r 11.2 mm, rim r 12.2 mm.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix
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


_AX_ROT = {'X': (0, 90, 0), 'Y': (-90, 0, 0), 'Z': (0, 0, 0)}


def mcyl(b, name, cyls, axis='X', mat='metal', segs=12, bevel=0.0, node=None):
    """Many cylinders along one axis in one mesh. cyls = [(r, length, loc), ...]."""
    bm = bmesh.new()
    for r, ln, loc in cyls:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=ln)
        bmesh.ops.transform(bm, matrix=_xf(loc, _AX_ROT[axis]), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def cut_each(b, target, cutters):
    """Subtract cutters one at a time (never merged), restoring the body if a cut would delete it."""
    for c in cutters:
        backup = target.data.copy()
        b.cut(target, c)
        if len(target.data.polygons) == 0:
            print('!! cut deleted', target.name, '- restored')
            old = target.data
            target.data = backup
            bpy.data.meshes.remove(old)
        else:
            bpy.data.meshes.remove(backup)
    return target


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


def hatch(b, target, center, ang, spacing, n, width=0.0009, depth=0.08, length=0.14):
    """Cut parallel grooves through `target` in the side plane, angle `ang` from +Y."""
    a = math.radians(ang)
    p = (-math.sin(a), math.cos(a))
    bx = []
    for k in range(-n, n + 1):
        bx.append(((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0)))
    return b.cut(target, mbox(b, 'hatch', bx, mat='secondary', bevel=0))


def spline(wp, n=6):
    """Catmull-Rom curve through waypoints, n samples per span."""
    P = [Vector(p) for p in wp]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(n):
            t = j / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return out


def sweep(b, name, pts, r, mat='metal', segs=12, node=None, r2=None, up=(0, 0, 1)):
    """Tube swept along a polyline (hoses, wires, straps). r = radius across (binormal), r2 = radius along the
    normal (which starts as `up` projected off the path and is parallel-transported)."""
    pts = [Vector(p) for p in pts]
    r2 = r if r2 is None else r2
    bm = bmesh.new()
    rings = []
    N = len(pts)
    upv = Vector(up)
    nrm = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, N - 1)] - pts[max(i - 1, 0)]).normalized()
        if nrm is None:
            ref = upv if abs(t.dot(upv)) < 0.95 else Vector((1, 0, 0))
            nrm = (ref - t * ref.dot(t)).normalized()
        else:
            nrm = (nrm - t * nrm.dot(t)).normalized()
        bi = t.cross(nrm)
        rings.append([bm.verts.new(p + nrm * (r2 * math.cos(2 * math.pi * k / segs)) + bi * (r * math.sin(2 * math.pi * k / segs)))
                      for k in range(segs)])
    for a, c in zip(rings, rings[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            bm.faces.new((a[k], a[j], c[j], c[k]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def helix(cx, cz, R, y0, y1, turns, n_per=18):
    """Points of a coil wound round an axis parallel to Y at (cx, cz)."""
    N = int(turns * n_per)
    return [(cx + R * math.cos(2 * math.pi * turns * k / N), y0 + (y1 - y0) * k / N, cz + R * math.sin(2 * math.pi * turns * k / N))
            for k in range(N + 1)]


def warn_tri(b, name, c, size, sx, x):
    """Orange warning triangle (outlined) on a side face at x, centred at c=(y,z)."""
    y, z = c
    h = size * 0.87
    b.profile(name, [(y - size / 2, z - h / 2), (y + size / 2, z - h / 2), (y, z + h / 2)], 0.0006,
              loc=(sx * (x + 0.0003), 0, 0), mat='accent', bevel=0.0)
    s2 = size * 0.42
    h2 = s2 * 0.87
    b.profile(name + '_i', [(y - s2 / 2, z - h / 2 + 0.0014), (y + s2 / 2, z - h / 2 + 0.0014), (y, z - h / 2 + 0.0014 + h2)], 0.0006,
              loc=(sx * (x + 0.0007), 0, 0), mat='secondary', bevel=0.0)


# ---------------------------------------------------------------- raked grips
def rk_pt(top, rake, s, f):
    """World (y, z) of the point s down a grip axis starting at `top`, raked back `rake` degrees, offset f forward."""
    R = math.radians(rake)
    return (top[0] - s * math.sin(R) + f * math.cos(R), top[1] - s * math.cos(R) - f * math.sin(R))


def raked(b, name, top, rake, secs, mat='primary', interp=3, bevel=0.0):
    """Grip-like loft down a raked axis. secs = [(s, front, back, w, r_front, r_back), ...]."""
    L = [dict(y=s, w=w, h=fr - bk, z=(fr + bk) / 2, rt=rt, rb=rb) for (s, fr, bk, w, rt, rb) in secs]
    return b.loft(name, L, loc=(0, top[0], top[1]), rot=(-(90 + rake), 0, 0), mat=mat, bevel=bevel, interp=interp, segs=6)


# ---------------------------------------------------------------- 10 ga shell
SHELL_L = 0.064
BRASS = [(0.0, 0.0108), (0.0004, 0.0122), (0.0016, 0.0122), (0.0018, 0.0113), (0.0150, 0.0113), (0.0153, 0.0110)]
HULL = [(0.0140, 0.0111), (0.0615, 0.0112), (0.0630, 0.0104), (0.0640, 0.0080), (0.0637, 0.0030), (0.0634, 0.0001)]


def shell(b, i, y_head, z=0.0, segs=16):
    node = 'round_%d' % i
    b.lathe('sh_b%d' % i, BRASS, loc=(0, y_head, z), mat='brass', segs=segs, node=node)
    b.lathe('sh_h%d' % i, HULL, loc=(0, y_head, z), mat='accent', segs=segs, node=node)
    b.cyl('sh_p%d' % i, 0.0030, 0.0006, (0, y_head + 0.0001, z), mat='bare', segs=10, bevel=0, node=node)


# ---------------------------------------------------------------- platform constants
RX_Y0 = -0.210
RX_BOT = -0.082
RX_W = 0.058
RAIL_TOP = 0.0535
SIGHT_Z = 0.055
TUBE_Z = -0.0565
TUBE_R = 0.0225
TUBE_RI = 0.0150
SH_TOP, SH_BOT, SH_W = 0.032, -0.028, 0.054      # barrel shroud
RIB_TOP = 0.037
FE_Y = 0.165
FE_LEN = 0.130
TRAVEL = 0.08
CLAMP_Y = 0.310
GRIP_Y = -0.150
STOCK_Z = -0.019
HEAD0 = -0.058                                   # round_0 rim (visible in the loading port)

# receiver side silhouette: (y, top, bottom, width, r_top, r_bottom)
RX_S = [(-0.210, 0.026, -0.064, 0.050, 0.016, 0.012),
        (-0.206, 0.032, -0.070, 0.055, 0.019, 0.012),
        (-0.194, 0.040, -0.077, 0.058, 0.021, 0.010),
        (-0.165, 0.050, -0.082, 0.058, 0.023, 0.009),
        (-0.115, 0.055, -0.082, 0.058, 0.024, 0.009),
        (-0.065, 0.051, -0.082, 0.058, 0.023, 0.009),
        (-0.025, 0.042, -0.082, 0.058, 0.019, 0.010),
        (-0.005, 0.038, -0.081, 0.058, 0.017, 0.011),
        (0.000, 0.037, -0.080, 0.057, 0.016, 0.011)]


# ============================================================================ receiver
@part(id="breacher_receiver", name="Oskard HB-10 Receiver", slot="receiver",
      base={"damage": 15, "fireRate": 70, "recoil": 3.8, "spread": 4.0, "adsSpread": 0.75, "adsTime": 0.22,
            "mobility": 1.0, "range": 12, "velocity": 380, "loudness": 1.35, "modes": ["semi"], "caliber": "10 GA 64mm",
            "class": "shotgun", "action": "pump", "cycleTime": 0.55, "pellets": 9, "feed": "tube"},
      props=dict(platform="BREACHER", boltTravel=0.06),
      desc="Short cast hump-backed pump receiver for the twin-tube HB-10: loading port underneath, ejection port right, "
           "recessed optic rail and low fixed notch sight.")
def breacher_receiver(b):
    secs = [dict(y=y, w=w, h=t - bt, z=(t + bt) / 2, rt=rt, rb=rb) for (y, t, bt, w, rt, rb) in RX_S]
    body = b.loft('body', secs, bevel=0.0, interp=2, segs=6)
    # recessed rail channel in the hump
    cut_each(b, body, [b.box('rail_ch', (0.0250, 0.1000, 0.030), (0, -0.100, RAIL_TOP - 0.0095 + 0.015), bevel=0)])
    # ejection port: machined surround, then the port pocket (right side)
    cut_each(b, body, [b.profile('port_sur', rrect(-0.1220, -0.0460, -0.0140, 0.0300, 0.0060), 0.010,
                                 loc=(RX_W / 2 + 0.005 - 0.0012, 0, 0))])
    cut_each(b, body, [b.profile('port_cut', rrect(-0.1180, -0.0500, -0.0100, 0.0260, 0.0040), 0.030, loc=(0.028, 0, 0))])
    # loading port underneath
    cut_each(b, body, [b.stadium('lport', 0.0780, 0.0320, 0.080, loc=(0, -0.047, RX_BOT), long='Y', deep='Z')])
    cut_each(b, body, [b.stadium('lport_ch', 0.0850, 0.0380, 0.006, loc=(0, -0.047, RX_BOT), long='Y', deep='Z')])
    # side flutes low on both sides and a parting groove up on the hump
    cut_each(b, body, [mslot(b, 'flute%d' % sx, [(0.050, 0.0022, 0.0030, (sx * RX_W / 2, -0.030, -0.066)),
                                                 (0.050, 0.0022, 0.0030, (sx * RX_W / 2, -0.030, -0.058))])
                       for sx in (1, -1)])
    # front face: flange round the shroud, ring round the mag tube, hose bosses
    b.loft('flange', [dict(y=-0.003, w=0.0585, h=0.0660, z=0.0020, rt=0.0090, rb=0.0130),
                      dict(y=0.0025, w=0.0585, h=0.0660, z=0.0020, rt=0.0090, rb=0.0130)], mat='metal', bevel=0.0007, interp=0)
    b.tube('mag_ring', TUBE_R + 0.0035, TUBE_R + 0.0002, 0.0050, (0, 0.0020, TUBE_Z), mat='metal', segs=40, bevel=0.0005)
    for sx in (1, -1):
        b.cyl('hboss%d' % sx, 0.0058, 0.0040, (sx * 0.0255, 0.0010, TUBE_Z + 0.022), mat='metal', segs=20, bevel=0.0006)
        b.cyl('pboss%d' % sx, 0.0034, 0.0030, (sx * 0.0072, 0.0010, TUBE_Z + 0.0255), mat='metal', segs=16, bevel=0.0005)
    # top rail in its channel, rail screws
    b.rail('rail', 0.096, (0, -0.148, RAIL_TOP - 0.0095))
    # rear notch sight block
    rs = b.loft('rs_blk', [dict(y=-0.191, w=0.024, h=0.018, z=SIGHT_Z - 0.006, rt=0.003, rb=0.001),
                           dict(y=-0.186, w=0.030, h=0.020, z=SIGHT_Z - 0.006, rt=0.004, rb=0.001),
                           dict(y=-0.170, w=0.030, h=0.020, z=SIGHT_Z - 0.006, rt=0.004, rb=0.001),
                           dict(y=-0.166, w=0.024, h=0.016, z=SIGHT_Z - 0.007, rt=0.003, rb=0.001)], mat='metal', bevel=0.0005, interp=0)
    cut_each(b, rs, [b.box('notch', (0.0050, 0.040, 0.010), (0, -0.178, SIGHT_Z + 0.005), bevel=0)])
    b.box('rs_dot_l', (0.0016, 0.0008, 0.0016), (-0.0060, -0.1658, SIGHT_Z + 0.0005), mat='accent', bevel=0)
    b.box('rs_dot_r', (0.0016, 0.0008, 0.0016), (0.0060, -0.1658, SIGHT_Z + 0.0005), mat='accent', bevel=0)
    b.screw('rs_sc', (0.0150, -0.178, SIGHT_Z - 0.0070), axis='X', r=0.0018, height=0.0008, kind='slot')
    # bolted side armour plates
    PL_X = RX_W / 2 + 0.0008
    rp = [(-0.198, -0.060), (-0.198, 0.012), (-0.186, 0.022), (-0.132, 0.022), (-0.126, 0.012), (-0.126, -0.050),
          (-0.140, -0.068), (-0.186, -0.068)]
    lp = [(-0.198, -0.060), (-0.198, 0.012), (-0.186, 0.022), (-0.042, 0.022), (-0.030, 0.012), (-0.030, -0.040),
          (-0.050, -0.068), (-0.186, -0.068)]
    for sx, pts, yf in ((1, rp, -0.132), (-1, lp, -0.040)):
        b.profile('plate%d' % sx, fillet(pts, 0.004), 0.0035, loc=(sx * PL_X, 0, 0), mat='primary', bevel=0.0,
                  round=0.0011)
        face = PL_X + 0.00175
        for (yy, zz) in ((-0.191, 0.014), (-0.191, -0.060), (yf, 0.014), (yf, -0.044)):
            b.screw('psc%d_%d_%d' % (sx, int(-yy * 1000), int(zz * 1000 + 100)), (sx * face, yy, zz),
                    axis='X' if sx > 0 else '-X', r=0.0021, height=0.0009, kind='torx')
        warn_tri(b, 'warn%d' % sx, (-0.176, -0.006), 0.012, sx, face)
    warn_tri(b, 'warn_f', (-0.052, -0.006), 0.009, -1, PL_X + 0.00175)
    # right front plate under the ejection port, with two rounded vents and a warning mark
    fp = b.profile('fplate', fillet([(-0.120, -0.064), (-0.120, -0.022), (-0.112, -0.016), (-0.036, -0.016),
                                     (-0.028, -0.024), (-0.028, -0.064)], 0.004), 0.0035, loc=(PL_X, 0, 0), mat='primary',
                   bevel=0.0, round=0.0011)
    cut_each(b, fp, [b.stadium('fpv%d' % k, 0.030, 0.0060, 0.010, (PL_X, -0.082, -0.031 - k * 0.011), long='Y', deep='X')
                     for k in range(2)])
    for (yy, zz) in ((-0.114, -0.022), (-0.114, -0.058), (-0.034, -0.030), (-0.034, -0.058)):
        b.screw('fps%d_%d' % (int(-yy * 1000), int(-zz * 1000)), (PL_X + 0.00175, yy, zz), axis='X', r=0.0019,
                height=0.0008, kind='torx')
    warn_tri(b, 'warn_p', (-0.048, -0.036), 0.009, 1, PL_X + 0.00175)
    b.text('t_rga', '10 GA', 0.0028, (PL_X + 0.00175, -0.048, -0.053), side='right')
    # bolt (animated), seen through the port
    bolt = b.box('bolt', (0.0140, 0.0740, 0.0300), (0.0130, -0.0840, 0.0080), mat='bare', bevel=0.0010, node='anim_bolt')
    cut_each(b, bolt, [mslot(b, 'bolt_gr', [(0.044, 0.0034, 0.0030, (0.0200, -0.0920, 0.0150)),
                                            (0.044, 0.0034, 0.0030, (0.0200, -0.0920, 0.0010))])])
    b.box('extractor', (0.0016, 0.0140, 0.0040), (0.0204, -0.0545, 0.0170), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ext_pin', 0.0012, 0.0022, (0.0206, -0.0590, 0.0170), axis='X', mat='bare', segs=8, node='anim_bolt')
    b.box('lock_blk', (0.0018, 0.0120, 0.0200), (0.0204, -0.1100, 0.0080), mat='metal', bevel=0.0004, node='anim_bolt')
    # shell lifter + latches inside the loading port
    lift = b.box('lifter', (0.0280, 0.0720, 0.0016), (0, -0.0480, -0.0430), mat='metal', bevel=0.0003)
    cut_each(b, lift, [b.stadium('lift_sl', 0.040, 0.0080, 0.01, loc=(0, -0.0560, -0.0430), long='Y', deep='Z')])
    mbox(b, 'latches', [((0.0024, 0.0100, 0.0060), (sx * 0.0150, -0.0140, -0.0480)) for sx in (1, -1)], mat='bare')
    # trigger guard (round) and trigger
    GC = (-0.1210, -0.0880)
    arc = lambda r, a0, a1, n: [(GC[0] + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
                                 GC[1] + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
    guard = b.profile('guard', [(-0.0890, -0.0790)] + arc(0.0320, 0, -180, 24) + [(-0.1530, -0.0790)], 0.0120,
                      mat='primary', round=0.0035, bevel=0.0)
    cut_each(b, guard, [b.profile('guard_in', [(-0.0970, -0.0835)] + arc(0.0240, 0, -180, 24) + [(-0.1450, -0.0835)], 0.04)])
    side(b, 'trigger', [(-0.1180, -0.0820), (-0.1200, -0.0920), (-0.1170, -0.1010), (-0.1140, -0.1060, 0.0010),
                        (-0.1190, -0.1075, 0.0010), (-0.1250, -0.1000), (-0.1270, -0.0900), (-0.1260, -0.0820)],
         0.0070, r=0.0014, mat='metal', round=0.0014, n=2)
    # cross-bolt safety (red band on the left = fire) and action release on the left
    b.cyl('safety', 0.0042, 0.0620, (0, -0.1380, -0.0700), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.tube('safety_band', 0.0046, 0.0030, 0.0016, (-0.0296, -0.1380, -0.0700), axis='X', mat='accent', segs=20)
    side(b, 'act_rel', [(-0.0940, -0.0720), (-0.0880, -0.0715), (-0.0740, -0.0790, 0.002), (-0.0760, -0.0830, 0.002),
                        (-0.0920, -0.0780)], 0.0030, r=0.0012, x=-(RX_W / 2 + 0.0010), mat='metal', round=0.0008, n=2)
    b.screw('act_piv', (-(RX_W / 2 + 0.0024), -0.0920, -0.0740), axis='-X', r=0.0022, height=0.0008, kind='slot')
    # trigger-group pins with bosses
    PINS = [(-0.1010, -0.0730), (-0.1720, -0.0720)]
    mcyl(b, 'pin_boss', [(0.0042, RX_W + 0.0008, (0, y, z)) for (y, z) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(0.0024, RX_W + 0.0018, (0, y, z)) for (y, z) in PINS], mat='bare', segs=14)
    # flat rear interface plate (the integral cap face the rear-cap parts mount on)
    b.loft('rear_plate', [dict(y=-0.2130, w=0.0470, h=0.0870, z=STOCK_Z, r=0.0140),
                          dict(y=-0.2085, w=0.0490, h=0.0890, z=STOCK_Z, r=0.0150)], mat='metal', bevel=0.0006, interp=0)
    # markings
    b.text('t_model', 'OSKARD  HB-10', 0.0046, (-(PL_X + 0.00175), -0.1020, 0.0010), side='left')
    b.text('t_cal', '10 GA  64 mm  PUMP', 0.0024, (-(PL_X + 0.00175), -0.1020, -0.0100), side='left')
    b.text('t_brc', 'BREACHER', 0.0030, (-(PL_X + 0.00175), -0.1020, -0.0520), side='left')
    b.text('t_serial', 'HB-07331', 0.0026, (PL_X + 0.00175, -0.1620, -0.0560), side='right')
    b.text('t_safe', 'F', 0.0030, (-(RX_W / 2 + 0.0001), -0.1380, -0.0610), side='left', mat='accent')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['breacher'], default='breacher_barrel_std')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', tags=['breacher'], rot=(90, 0, 0), default='breacher_mag_5',
             label='Magazine Tube')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['breacher'], default='breacher_fe_ribbed', label='Forend')
    b.socket('grip', (0, GRIP_Y, RX_BOT), slot='grip', tags=['breacher'], default='breacher_grip_sculpt')
    b.socket('stock', (0, RX_Y0, STOCK_Z), slot='stock', tags=['breacher'], default='breacher_cap_round', label='Rear Cap')
    b.socket('optic', (0, -0.100, RAIL_TOP), slot='optic', tags=['pic'], default=None)
    b.fx('eject', (0.0220, -0.0840, 0.0080))
    b.fx('sight', (0, -0.1780, SIGHT_Z))


# ============================================================================ barrels
def make_barrel(b, L, kind):
    tip = L + 0.006
    bar = b.lathe('barrel', [(-0.012, 0.0150), (0.0, 0.0150), (0.004, 0.0130), (tip - 0.0015, 0.0130), (tip, 0.0124)],
                  mat='metal', segs=32)
    cut_each(b, bar, [b.cyl('bore', 0.0092, 0.06, (0, tip - 0.02, 0), segs=28, bevel=0)])
    ZC, H = (SH_TOP + SH_BOT) / 2, SH_TOP - SH_BOT
    s = dict(w=SH_W, h=H, z=ZC, rt=0.006, rb=0.010)
    band = dict(w=0.061, h=0.068, z=ZC - 0.0005, rt=0.010, rb=0.015)
    brc = dict(w=0.058, h=0.064, z=ZC, rt=0.008, rb=0.013)
    shroud = b.loft('shroud', [dict(brc, y=0.0, w=0.056, h=0.062), dict(brc, y=0.002), dict(brc, y=0.020), dict(s, y=0.024),
                               dict(s, y=L - 0.030), dict(band, y=L - 0.026), dict(band, y=L - 0.004),
                               dict(band, y=L, w=0.057, h=0.064)], bevel=0.0, interp=0, segs=6)
    cut_each(b, shroud, [b.cyl('hollow', 0.0165, L + 0.02, (0, L / 2, 0), segs=36, bevel=0)])
    # rounded slots through the upper sides
    slots = []
    y = 0.074
    step = 0.046
    while y < L - 0.060:
        slots.append(b.stadium('slot%d' % int(y * 1000), 0.034, 0.0115, 0.08, (0, y, 0.0135), long='Y', deep='X'))
        y += step
    cut_each(b, shroud, slots)
    # bolted side plates along the lower half: a rear breech plate, then segmented plates, each with a rounded slot
    y0, y1 = 0.028, L - 0.034
    nseg = max(2, int(round((y1 - y0) / 0.140)))
    seg = (y1 - y0) / nseg
    for sx in (1, -1):
        x = sx * (SH_W / 2 + 0.0012)
        f = abs(x) + 0.0016
        ax = 'X' if sx > 0 else '-X'
        for k in range(nseg):
            a, c = y0 + k * seg + 0.003, y0 + (k + 1) * seg - 0.003
            pl = b.profile('bplate%d_%d' % (sx, k), fillet([(a, -0.0175), (c, -0.0175), (c, 0.0010), (c - 0.008, 0.0040),
                                                         (a + 0.008, 0.0040), (a, 0.0010)], 0.0025), 0.0032,
                           loc=(x, 0, 0), mat='primary', bevel=0.0, round=0.0010)
            m = (a + c) / 2
            cut_each(b, pl, [b.stadium('pslot%d_%d' % (sx, k), min(0.060, seg * 0.45), 0.0070, 0.02,
                                       (x, m, -0.0070), long='Y', deep='X')])
            for yy, zz in ((a + 0.006, -0.0130), (c - 0.006, -0.0130), (a + 0.010, 0.0000), (c - 0.010, 0.0000)):
                b.screw('bps%d_%d_%d' % (sx, k, int(yy * 1e4)), (sx * f, yy, zz), axis=ax, r=0.0018, height=0.0008, kind='hex')
        # breech block plate on the upper rear of the shroud
        b.profile('brplate%d' % sx, fillet([(0.026, 0.0060), (0.046, 0.0060), (0.046, 0.0200), (0.040, 0.0260),
                                           (0.026, 0.0260)], 0.0025), 0.0032, loc=(x, 0, 0), mat='metal', bevel=0.0,
                  round=0.0010)
        for yy in (0.031, 0.041):
            b.screw('brs%d_%d' % (sx, int(yy * 1e4)), (sx * f, yy, 0.0110), axis=ax, r=0.0017, height=0.0008, kind='torx')
    # flat top rib with three lengthwise grooves
    rib = b.loft('rib', [dict(y=0.024, w=0.014, h=0.0030, z=SH_TOP + 0.0005, r=0.0010),
                         dict(y=0.030, w=0.018, h=0.0060, z=RIB_TOP - 0.0030, r=0.0014),
                         dict(y=L - 0.030, w=0.018, h=0.0060, z=RIB_TOP - 0.0030, r=0.0014),
                         dict(y=L - 0.026, w=0.014, h=0.0030, z=SH_TOP + 0.0005, r=0.0010)], mat='metal', bevel=0.0, interp=0)
    cut_each(b, rib, [mslot(b, 'rib_gr', [(L - 0.070, 0.0008, 0.0016, (xx, L / 2, RIB_TOP), (0, 90, 0))
                                          for xx in (-0.0045, 0.0, 0.0045)])])
    # muzzle band detail: crown ring and a front blade sight
    b.lathe('crown', [(L - 0.002, 0.0200), (L + 0.0015, 0.0200), (L + 0.0030, 0.0180), (L + 0.0030, 0.0140)], mat='metal',
            segs=40)
    btop = ZC - 0.0005 + 0.034
    b.loft('fs_base', [dict(y=L - 0.024, w=0.012, h=0.0040, z=btop + 0.0005, r=0.0015),
                       dict(y=L - 0.006, w=0.012, h=0.0040, z=btop + 0.0005, r=0.0015)], mat='metal', bevel=0.0005, interp=0)
    side(b, 'fsight', [(L - 0.021, btop), (L - 0.007, btop), (L - 0.009, SIGHT_Z, 0.0008), (L - 0.017, SIGHT_Z, 0.0008)],
         0.0032, r=0.0008, mat='metal', round=0.0009, n=2)
    b.box('fs_dot', (0.0034, 0.0012, 0.0020), (0, L - 0.0090, SIGHT_Z - 0.0018), mat='accent', bevel=0)
    b.screw('fs_sc', (0.0060, L - 0.015, btop + 0.0010), axis='Z', r=0.0016, height=0.0008, kind='slot')
    b.text('t_bbl', '10 GA', 0.0028, (SH_W / 2 + 0.0001, 0.064, 0.0225), side='right')
    if kind == 'short':
        b.text('t_entry', 'ENTRY', 0.0028, (-(SH_W / 2 + 0.0001), 0.066, 0.0225), side='left')
    if kind == 'long':
        b.text('t_long', 'HB-10  L', 0.0028, (-(SH_W / 2 + 0.0001), 0.066, 0.0225), side='left')
    b.socket('choke', (0, tip, 0), slot='choke', tags=['shotgun', 'breacher'])
    b.fx('muzzle', (0, tip, 0))


@part(id="breacher_barrel_std", name="HB-10 Shrouded Barrel", slot="barrel", fits=["breacher"], mods={},
      desc="460 mm barrel inside the heavy slab-topped shroud with side slots, bolted plates and a flat sighting rib.")
def breacher_barrel_std(b):
    make_barrel(b, 0.460, 'std')
    b.sockets[-1]['default'] = 'shotgun_choke_cyl'


@part(id="breacher_barrel_short", name="HB-10 Entry Barrel", slot="barrel", fits=["breacher"],
      mods=dict(range=-0.20, spread=0.15, velocity=-0.05, recoil=0.06, loudness=0.10, mobility=0.08, adsTime=-0.07),
      desc="360 mm entry-length shroud, barely past the tube clamp. Quick to swing through doorways, loud and wide.")
def breacher_barrel_short(b):
    make_barrel(b, 0.360, 'short')
    b.sockets[-1]['default'] = 'breacher_choke_crown'


@part(id="breacher_barrel_long", name="HB-10 Long Barrel", slot="barrel", fits=["breacher"],
      mods=dict(range=0.25, spread=-0.15, velocity=0.06, recoil=-0.04, mobility=-0.09, adsTime=0.08),
      desc="560 mm shrouded barrel. Tighter, further-reaching pattern; nose-heavy.")
def breacher_barrel_long(b):
    make_barrel(b, 0.560, 'long')
    b.sockets[-1]['default'] = 'shotgun_choke_ported'


# ============================================================================ chokes
@part(id="breacher_choke_crown", name="Crown Stand-off Choke", slot="choke", fits=["breacher"],
      mods=dict(spread=0.15, range=-0.10, recoil=-0.04, mobility=-0.02),
      props=dict(suppressed=False, flash=1.25),
      desc="Thick toothed stand-off ring sized to the HB-10 shroud. Bites into doors, vents gas sideways.")
def breacher_choke_crown(b):
    b.lathe('tail', [(-0.030, 0.0089), (0.0, 0.0091)], mat='metal', segs=20)
    L = 0.046
    body = b.lathe('body', [(0.0, 0.0126), (0.0030, 0.0180), (0.0140, 0.0180), (0.0155, 0.0170), (0.0185, 0.0170),
                            (0.0200, 0.0180), (L - 0.004, 0.0180), (L, 0.0172)], mat='metal', segs=40)
    vents = []
    for a in range(30, 360, 60):
        ra = math.radians(a)
        vents.append(mslot(b, 'vent%d' % a, [(0.016, 0.0055, 0.014, (0.0180 * math.sin(ra), 0.0300, 0.0180 * math.cos(ra)),
                                              (0, a - 90, 0))]))
    cut_each(b, body, vents)
    cut_each(b, body, [b.box('tooth%d' % a, (0.0090, 0.0160, 0.0400), (0, L, 0), rot=(0, a, 0), bevel=0) for a in (0, 60, 120)])
    cut_each(b, body, [b.cyl('bore', 0.0094, 0.08, (0, L / 2, 0), segs=28, bevel=0)])
    knurl = [(0.0090, 0.0014, 0.0020, (0.0180 * math.sin(math.radians(a)), 0.0085, 0.0180 * math.cos(math.radians(a))),
              (0, a - 90, 0)) for a in range(0, 360, 15)]
    cut_each(b, body, [mslot(b, 'knurl', knurl, segs=3)])
    b.text('t_cr', 'CRN', 0.0026, (0.0, 0.0300, 0.0181), side='top')
    b.fx('muzzle', (0, L, 0))


# ============================================================================ magazine tubes
def tube_to_mag_frame(b):
    """Parts are authored in the gun frame (tube along +Y, origin at the receiver's front face on the tube axis).
    The contract wants magazine bodies to run down -Z from the origin, so rotate +Y -> -Z; the receiver's magazine
    socket (rot 90,0,0) turns it back."""
    R = Matrix.Rotation(math.radians(-90), 4, 'X')
    for ob in b.objs:
        ob.matrix_basis = R @ ob.matrix_basis
    for s in b.sockets:
        s['obj'].matrix_basis = R @ s['obj'].matrix_basis
    for f in b.fxs:
        f['obj'].matrix_basis = R @ f['obj'].matrix_basis


MAN_R = TUBE_R + 0.0045          # manifold collar radius


def hoses(b):
    """Manifold collar on the tube and the looped gas / feed hoses running up into the receiver face.
    Local frame: tube axis z = 0, receiver front face y = 0 (receiver z = local z + TUBE_Z)."""
    b.lathe('manifold', [(0.024, TUBE_R + 0.0010), (0.0255, MAN_R), (0.0545, MAN_R), (0.056, TUBE_R + 0.0010)], mat='metal',
            segs=44)
    b.tube('man_ring', MAN_R + 0.0012, MAN_R - 0.001, 0.0030, (0, 0.0270, 0), mat='bare', segs=44)
    for sx in (1, -1):
        # side ports with hex nuts
        b.cyl('port%d' % sx, 0.0064, 0.0060, (sx * (MAN_R + 0.0010), 0.0460, 0.0), axis='X', mat='metal', segs=20, bevel=0.0005)
        b.cyl('nut%d' % sx, 0.0068, 0.0040, (sx * (MAN_R + 0.0055), 0.0460, 0.0), axis='X', mat='bare', segs=6, bevel=0.0004)
        # the big looped hose
        wp = [(sx * 0.0350, 0.0460, 0.0), (sx * 0.0450, 0.0540, 0.0010), (sx * 0.0530, 0.0690, 0.0140),
              (sx * 0.0520, 0.0680, 0.0330), (sx * 0.0450, 0.0500, 0.0450), (sx * 0.0350, 0.0280, 0.0400),
              (sx * 0.0280, 0.0120, 0.0250), (sx * 0.0255, 0.0050, 0.0222), (sx * 0.0255, 0.0030, 0.0220)]
        sweep(b, 'hose%d' % sx, spline(wp, 7), 0.0050, mat='bare', segs=16)
        b.cyl('hend%d' % sx, 0.0062, 0.0060, (sx * 0.0255, 0.0060, 0.0220), axis='Y', mat='bare', segs=6, bevel=0.0004)
        b.cyl('fer%d' % sx, 0.0058, 0.0070, (sx * 0.0385, 0.0470, 0.0002), axis='X', mat='metal', segs=16, bevel=0.0004)
        # thin rigid pipe between the tubes, from the manifold shoulder up into the receiver
        wp2 = [(sx * 0.0185, 0.0500, 0.0195), (sx * 0.0150, 0.0440, 0.0240), (sx * 0.0090, 0.0320, 0.0258),
               (sx * 0.0074, 0.0150, 0.0258), (sx * 0.0072, 0.0030, 0.0255)]
        sweep(b, 'pipe%d' % sx, spline(wp2, 5), 0.0022, mat='bare', segs=10)
        b.cyl('pnut%d' % sx, 0.0036, 0.0030, (sx * 0.0192, 0.0500, 0.0188), axis='Y', mat='metal', segs=6, bevel=0.0003)
    # copper wiring: a coil round the manifold and two wires following the right hose
    sweep(b, 'coil', helix(0.0, 0.0, MAN_R + 0.0008, 0.0320, 0.0400, 3.0, 20), 0.0008, mat='copper', segs=6)
    for k, dz in enumerate((0.0060, -0.0055)):
        wp = [(MAN_R + 0.0008, 0.0360, dz * 0.6), (0.0400, 0.0380, dz), (0.0590, 0.0640, 0.0140 + dz * 0.5),
              (0.0575, 0.0620, 0.0360), (0.0480, 0.0440, 0.0520 + dz * 0.2), (0.0380, 0.0200, 0.0470),
              (0.0330, 0.0090, 0.0380 + dz * 0.3), (0.0320, 0.0030, 0.0360 + dz * 0.3)]
        sweep(b, 'wire%d' % k, spline(wp, 6), 0.0008, mat='copper', segs=6)
    # wire clip on the hose
    b.cyl('clip', 0.0064, 0.0030, (0.0530, 0.0680, 0.0230), axis='Z', mat='metal', segs=16, bevel=0.0003)


def clamp_band(b):
    """Wide clamp band tying the tube to the barrel shroud (just ahead of the closed forend)."""
    y = CLAMP_Y
    R1 = TUBE_R + 0.0045
    b.lathe('cl_band', [(y - 0.015, TUBE_R + 0.0010), (y - 0.0140, R1), (y - 0.0045, R1), (y - 0.0040, R1 - 0.0010),
                        (y + 0.0040, R1 - 0.0010), (y + 0.0045, R1), (y + 0.0140, R1), (y + 0.015, TUBE_R + 0.0010)],
            mat='metal', segs=44)
    top = SH_BOT - TUBE_Z + 0.0005
    b.loft('cl_saddle', [dict(y=y - 0.015, w=0.028, h=top - TUBE_R + 0.002, z=(top + TUBE_R - 0.002) / 2, rt=0.003, rb=0.002),
                         dict(y=y + 0.015, w=0.028, h=top - TUBE_R + 0.002, z=(top + TUBE_R - 0.002) / 2, rt=0.003, rb=0.002)],
           mat='metal', bevel=0.0007, interp=0)
    b.loft('cl_ear', [dict(y=y - 0.012, w=0.022, h=0.014, z=-(TUBE_R + 0.0050), rt=0.002, rb=0.005),
                      dict(y=y + 0.012, w=0.022, h=0.014, z=-(TUBE_R + 0.0050), rt=0.002, rb=0.005)], mat='metal',
           bevel=0.0007, interp=0)
    zb = -(TUBE_R + 0.0065)
    b.cyl('cl_bolt', 0.0026, 0.0300, (0, y, zb), axis='X', mat='bare', segs=12)
    b.screw('cl_hd', (0.0110, y, zb), axis='X', r=0.0038, height=0.0022, kind='hex')
    b.cyl('cl_nut', 0.0038, 0.0032, (-0.0126, y, zb), axis='X', mat='metal', segs=6, bevel=0.0004)
    for sx in (1, -1):
        b.screw('cl_s%d' % sx, (sx * 0.0140, y, (top + TUBE_R) / 2), axis='X' if sx > 0 else '-X', r=0.0018, height=0.0008,
                kind='torx')


def end_cap(b, y0, flat=False):
    """Stepped, knurled end cap with a thick ring."""
    R0, R1, R2 = TUBE_R + 0.0010, TUBE_R + 0.0038, TUBE_R - 0.0010
    if flat:
        cap = b.lathe('cap', [(y0, R0), (y0 + 0.0015, R1), (y0 + 0.0110, R1), (y0 + 0.0130, R1 - 0.0025),
                              (y0 + 0.0150, R2 - 0.006), (y0 + 0.0155, 0.0001)], mat='metal', segs=44)
        k_y, k_len = y0 + 0.0060, 0.0070
    else:
        cap = b.lathe('cap', [(y0, R0), (y0 + 0.0020, R1), (y0 + 0.0180, R1), (y0 + 0.0195, R1 - 0.0016),
                              (y0 + 0.0210, R2), (y0 + 0.0300, R2), (y0 + 0.0315, R2 - 0.0016), (y0 + 0.0325, R2 - 0.0046),
                              (y0 + 0.0340, R2 - 0.0110), (y0 + 0.0345, 0.0001)], mat='metal', segs=44)
        k_y, k_len = y0 + 0.0100, 0.0120
    kn = [(k_len, 0.0016, 0.0024, (R1 * math.sin(math.radians(a)), k_y, R1 * math.cos(math.radians(a))), (0, a - 90, 0))
          for a in range(0, 360, 10)]
    cut_each(b, cap, [mslot(b, 'cap_kn', kn, segs=3)])
    tipy = y0 + (0.0155 if flat else 0.0345)
    b.cyl('cap_hex', 0.0052, 0.0020, (0, tipy - 0.0006, 0), axis='Y', mat='bare', segs=6, bevel=0.0003)
    return cap


def mag_tube(b, n):
    end = HEAD0 + SHELL_L * n + 0.070
    short = end < CLAMP_Y + 0.012
    tube_end = CLAMP_Y + 0.012 if short else end
    t = b.tube('tube', TUBE_R, TUBE_RI, tube_end + 0.012, (0, (tube_end - 0.012) / 2, 0), mat='primary', segs=40)
    # witness slots (left) where the tube is exposed, numbered
    sl = []
    for k in range(n):
        yy = HEAD0 + SHELL_L * k + 0.034
        if 0.072 < yy < 0.158 or yy > CLAMP_Y + 0.032:
            sl.append((0.034, 0.0070, 0.012, (-TUBE_R, yy, 0.0)))
            b.text('t_n%d' % k, str(k + 1), 0.0030, (-(TUBE_R + 0.0001), yy, -0.0080), side='left')
    if sl:
        cut_each(b, t, [mslot(b, 'witness', sl)])
    # follower + spring end + shells (head rearward)
    b.cyl('follower', 0.0125, 0.0120, (0, HEAD0 + SHELL_L * n + 0.0065, 0), mat='secondary', segs=24)
    for k in range(n):
        shell(b, k, HEAD0 + SHELL_L * k, segs=18 if k == 0 else 12)
    if short:
        # 3-round: the tube ends in a plug inside the forend; a slotted guide sleeve carries the forend to the clamp
        b.lathe('plug', [(end - 0.004, 0.0134), (end + 0.006, 0.0134)], mat='bare', segs=24)
        gs = []
        y = 0.180
        while y < CLAMP_Y - 0.030:
            gs.append(b.stadium('gs%d' % int(y * 1000), 0.028, 0.010, 0.05, (0, y, 0), long='Y', deep='X'))
            y += 0.036
        cut_each(b, t, gs)
        end_cap(b, tube_end, flat=True)
    else:
        b.tube('coupler', 0.0212, 0.0190, 0.0060, (0, 0.250, 0), mat='metal', segs=40, bevel=0.0004)
        end_cap(b, tube_end)
    clamp_band(b)
    hoses(b)
    tube_to_mag_frame(b)


@part(id="breacher_mag_5", name="5-Round Fat Tube", slot="magazine", fits=["breacher"], mods={},
      props=dict(magSize=5, reloadTime=0.55, visibleRounds=5),
      desc="Standard 39 mm magazine tube with its hose manifold, clamp band and stepped knurled end cap.")
def breacher_mag_5(b):
    mag_tube(b, 5)


@part(id="breacher_mag_7", name="7-Round Extended Tube", slot="magazine", fits=["breacher"],
      mods=dict(mobility=-0.05, adsTime=0.04, recoil=-0.02),
      props=dict(magSize=7, reloadTime=0.55, visibleRounds=7),
      desc="Extended tube that runs out to the standard muzzle. Two more shells, nose-heavy.")
def breacher_mag_7(b):
    mag_tube(b, 7)


@part(id="breacher_mag_3", name="3-Round Stub Tube", slot="magazine", fits=["breacher"],
      mods=dict(mobility=0.04, adsTime=-0.03, recoil=0.02),
      props=dict(magSize=3, reloadTime=0.55, visibleRounds=3),
      desc="Short tube plugged inside the forend, with a slotted guide sleeve out to the clamp. Light and quick.")
def breacher_mag_3(b):
    mag_tube(b, 3)


# ============================================================================ forends (pump)
def action_bars(b):
    """Twin action bars under the tube: they move with the forend and run back into the receiver."""
    mbox(b, 'bars', [((0.0030, 0.1800, 0.0050), (sx * 0.0225, -FE_Y / 2 - 0.0025, TUBE_Z - 0.0200)) for sx in (1, -1)],
         mat='bare', bevel=0.0004)


FE_ZC = TUBE_Z - 0.002


def fe_sleeve(b, L, w=0.064, h=0.059, flare=0.005):
    s = dict(w=w, h=h, z=FE_ZC, rt=0.018, rb=0.029)
    fl = dict(w=w + flare, h=h + flare / 2, z=FE_ZC - flare / 4, rt=0.019, rb=0.030)
    body = b.loft('fe', [dict(s, y=0.0, w=w - 0.004, h=h - 0.003), dict(fl, y=0.008), dict(s, y=0.022), dict(s, y=L - 0.022),
                         dict(fl, y=L - 0.008), dict(s, y=L, w=w - 0.004, h=h - 0.003)], mat='primary', bevel=0.0, interp=2)
    cut_each(b, body, [b.cyl('thole', TUBE_R + 0.0010, L + 0.04, (0, L / 2, TUBE_Z), segs=44, bevel=0)])
    b.tube('sleeve', TUBE_R + 0.0020, TUBE_R + 0.0003, L + 0.002, (0, L / 2, TUBE_Z), mat='metal', segs=44)
    return body


@part(id="breacher_fe_ribbed", name="Ribbed Pump Sleeve", slot="handguard", fits=["breacher"], mods={},
      props=dict(pumps=True, travel=TRAVEL),
      desc="Heavy wrap-around pump sleeve with deep grip ribs and flared stops, riding the fat magazine tube.")
def breacher_fe_ribbed(b):
    L = FE_LEN
    body = fe_sleeve(b, L)
    ribs = []
    y = 0.030
    while y < L - 0.026:
        ribs.append(b.tube('rib%d' % int(y * 1000), 0.050, 0.0295, 0.0034, (0, y, TUBE_Z + 0.002), segs=48))
        y += 0.0100
    cut_each(b, body, ribs)
    for sx in (1, -1):
        for yy in (0.0120, L - 0.0120):
            b.screw('sc%d_%d' % (sx, int(yy * 1000)), (sx * 0.0332, yy, TUBE_Z + 0.002), axis='X' if sx > 0 else '-X',
                    r=0.0020, height=0.0008, kind='torx')
    warn_tri(b, 'fwarn', (0.0125, TUBE_Z - 0.013), 0.008, 1, 0.0322)
    action_bars(b)
    b.fx('hand_l', (0, round(L / 2, 4), TUBE_Z - 0.030))


@part(id="breacher_fe_strap", name="Strap-Loop Pump Sleeve", slot="handguard", fits=["breacher"],
      mods=dict(cycleTime=-0.06, recoil=-0.03, mobility=-0.02, adsTime=0.03),
      props=dict(pumps=True, travel=TRAVEL),
      desc="Smooth pump sleeve with a rubberised strap loop on the left; the hand cannot slip off a hard stroke.")
def breacher_fe_strap(b):
    L = FE_LEN
    body = fe_sleeve(b, L, flare=0.006)
    grooves = [b.tube('gr%d' % k, 0.050, 0.0300, 0.0060, (0, y, TUBE_Z + 0.002), segs=48)
               for k, y in enumerate((0.040, 0.065, 0.090))]
    cut_each(b, body, grooves)
    # strap anchors and the loop itself
    for yy in (0.016, L - 0.016):
        b.loft('anc%d' % int(yy * 1000), [dict(y=yy - 0.008, w=0.010, h=0.020, x=-0.0325, z=TUBE_Z - 0.004, r=0.003),
                                          dict(y=yy + 0.008, w=0.010, h=0.020, x=-0.0325, z=TUBE_Z - 0.004, r=0.003)],
               mat='metal', bevel=0.0006, interp=0)
        b.screw('ancs%d' % int(yy * 1000), (-0.0375, yy, TUBE_Z - 0.004), axis='-X', r=0.0022, height=0.0009, kind='hex')
    wp = [(-0.0360, 0.016, TUBE_Z - 0.004), (-0.0460, 0.024, TUBE_Z - 0.006), (-0.0520, 0.045, TUBE_Z - 0.008),
          (-0.0530, 0.065, TUBE_Z - 0.008), (-0.0520, 0.085, TUBE_Z - 0.008), (-0.0460, L - 0.024, TUBE_Z - 0.006),
          (-0.0360, L - 0.016, TUBE_Z - 0.004)]
    sweep(b, 'strap', spline(wp, 6), 0.0016, r2=0.0080, mat='rubber', segs=12)
    b.box('strap_pad', (0.0040, 0.030, 0.014), (-0.0535, 0.065, TUBE_Z - 0.008), mat='secondary', bevel=0.0012)
    action_bars(b)
    b.fx('hand_l', (0, round(L / 2, 4), TUBE_Z - 0.030))


@part(id="breacher_fe_vgrip", name="Vertical-Grip Pump Sleeve", slot="handguard", fits=["breacher"],
      mods=dict(recoil=-0.09, spread=-0.05, cycleTime=-0.05, mobility=-0.05, adsTime=0.06),
      props=dict(pumps=True, travel=TRAVEL),
      desc="Shorter pump sleeve with an integral vertical grip. Most control over the heavy stroke; bulky.")
def breacher_fe_vgrip(b):
    L = 0.120
    body = fe_sleeve(b, L, w=0.062, h=0.058)
    cut_each(b, body, [b.tube('gr%d' % k, 0.050, 0.0292, 0.0030, (0, y, TUBE_Z + 0.002), segs=48)
                       for k, y in enumerate((0.026, 0.034, 0.086, 0.094))])
    top = (0.064, TUBE_Z - 0.030)
    S = [(-0.006, 0.0190, -0.0190, 0.0300, 0.0110, 0.0110),
         (0.010, 0.0170, -0.0175, 0.0290, 0.0110, 0.0110),
         (0.024, 0.0140, -0.0172, 0.0282, 0.0105, 0.0110),
         (0.035, 0.0180, -0.0172, 0.0286, 0.0110, 0.0110),
         (0.047, 0.0140, -0.0174, 0.0288, 0.0105, 0.0110),
         (0.059, 0.0178, -0.0176, 0.0290, 0.0110, 0.0110),
         (0.071, 0.0142, -0.0178, 0.0290, 0.0105, 0.0110),
         (0.083, 0.0176, -0.0180, 0.0288, 0.0110, 0.0110),
         (0.092, 0.0182, -0.0186, 0.0292, 0.0110, 0.0110)]
    raked(b, 'vgrip', top, 0.0, S, mat='primary', interp=2)
    cap = raked(b, 'vg_cap', top, 0.0, [(0.090, 0.0196, -0.0196, 0.0316, 0.0120, 0.0120),
                                        (0.0975, 0.0206, -0.0206, 0.0326, 0.0125, 0.0125),
                                        (0.1010, 0.0190, -0.0190, 0.0306, 0.0115, 0.0115)], mat='metal', interp=1, bevel=0.0005)
    cut_each(b, cap, [b.cyl('vg_hole', 0.0060, 0.0080, (0, top[0], top[1] - 0.1010), axis='Z', segs=16, bevel=0)])
    for sx in (1, -1):
        pnl = b.profile('vpnl%d' % sx, rrect(top[0] - 0.012, top[0] + 0.012, top[1] - 0.080, top[1] - 0.020, 0.006), 0.0060,
                        loc=(sx * 0.0128, 0, 0), mat='rubber', bevel=0.0, round=0.0012)
        hatch(b, pnl, (top[0], top[1] - 0.050), 0, 0.0040, 7, width=0.0016)
    action_bars(b)
    b.fx('hand_l', (0, top[0], top[1] - 0.046))


# ============================================================================ grips
GRIP_RAKE = 22.0
# (s down the axis, front offset, back offset, width, r_front, r_back)
SCULPT = [(-0.008, 0.0230, -0.0250, 0.0340, 0.0120, 0.0130),
          (0.006, 0.0225, -0.0262, 0.0346, 0.0120, 0.0140),
          (0.020, 0.0188, -0.0272, 0.0354, 0.0115, 0.0148),
          (0.034, 0.0228, -0.0284, 0.0364, 0.0125, 0.0155),
          (0.050, 0.0190, -0.0292, 0.0372, 0.0115, 0.0160),
          (0.066, 0.0228, -0.0292, 0.0372, 0.0125, 0.0160),
          (0.082, 0.0196, -0.0294, 0.0366, 0.0115, 0.0158),
          (0.096, 0.0228, -0.0320, 0.0362, 0.0125, 0.0158),
          (0.106, 0.0240, -0.0400, 0.0380, 0.0128, 0.0175),
          (0.113, 0.0236, -0.0440, 0.0372, 0.0124, 0.0170)]


def grip_top(secs):
    return (-secs[1][1], 0.0)


def check_panel(b, top, rake, s0, s1, f0, f1, x, th=0.0070, pitch=0.0024):
    for sx in (1, -1):
        pts = [rk_pt(top, rake, s0, f0), rk_pt(top, rake, s0, f1), rk_pt(top, rake, s1, f1), rk_pt(top, rake, s1, f0)]
        pnl = b.profile('chk%d' % sx, fillet(pts, 0.005), th, loc=(sx * x, 0, 0), mat='rubber', round=0.0014, bevel=0.0)
        c = rk_pt(top, rake, (s0 + s1) / 2, (f0 + f1) / 2)
        hatch(b, pnl, c, 90 - rake + 45, pitch, 18, width=0.0008)
        hatch(b, pnl, c, 90 - rake - 45, pitch, 18, width=0.0008)


def grip_saddle(b, top):
    """Short tang that seats the grip against the receiver underside."""
    b.loft('saddle', [dict(y=-0.050, w=0.030, h=0.008, z=-0.0010, rt=0.002, rb=0.004),
                      dict(y=-0.044, w=0.036, h=0.010, z=-0.0020, rt=0.002, rb=0.004),
                      dict(y=-0.004, w=0.036, h=0.010, z=-0.0020, rt=0.002, rb=0.004),
                      dict(y=0.000, w=0.032, h=0.008, z=-0.0010, rt=0.002, rb=0.004)], mat='primary', bevel=0.0, interp=1)


@part(id="breacher_grip_sculpt", name="Sculpted Checkered Grip", slot="grip", fits=["breacher"], mods={},
      desc="Deep, raked cast grip with finger swells, a checkered rubber insert and a flared heel.")
def breacher_grip_sculpt(b):
    top = grip_top(SCULPT)
    raked(b, 'grip', top, GRIP_RAKE, SCULPT, interp=2)
    grip_saddle(b, top)
    check_panel(b, top, GRIP_RAKE, 0.024, 0.092, 0.0110, -0.0200, 0.0150)
    # flared heel base plate
    base = raked(b, 'heel', top, GRIP_RAKE, [(0.110, 0.0244, -0.0450, 0.0384, 0.0130, 0.0180),
                                            (0.116, 0.0250, -0.0465, 0.0396, 0.0132, 0.0185),
                                            (0.1195, 0.0236, -0.0445, 0.0374, 0.0122, 0.0170)], mat='metal', interp=1,
                 bevel=0.0005)
    y, z = rk_pt(top, GRIP_RAKE, 0.1195, -0.0300)
    b.tube('lanyard', 0.0040, 0.0024, 0.0100, (0, y, z - 0.0020), axis='X', mat='bare', segs=16)
    # backstrap screw + medallion
    y, z = rk_pt(top, GRIP_RAKE, 0.0100, -0.0040)
    for sx in (1, -1):
        b.screw('gs%d' % sx, (sx * 0.0172, y, z), axis='X' if sx > 0 else '-X', r=0.0020, height=0.0008, kind='hex')
    y, z = rk_pt(top, GRIP_RAKE, 0.060, -0.0300)
    b.text('t_g', 'OSK', 0.0026, (0, y - 0.0005, z), side='rear')
    y, z = rk_pt(top, GRIP_RAKE, 0.058, -0.0040)
    b.fx('hand_r', (0, y, z), rot=(-GRIP_RAKE, 0, 0))


SLIM = [(-0.008, 0.0200, -0.0220, 0.0290, 0.0105, 0.0115),
        (0.008, 0.0196, -0.0228, 0.0292, 0.0105, 0.0118),
        (0.030, 0.0190, -0.0236, 0.0296, 0.0105, 0.0122),
        (0.060, 0.0190, -0.0240, 0.0298, 0.0105, 0.0124),
        (0.090, 0.0192, -0.0240, 0.0296, 0.0105, 0.0122),
        (0.104, 0.0200, -0.0260, 0.0300, 0.0108, 0.0124),
        (0.108, 0.0194, -0.0256, 0.0290, 0.0102, 0.0118)]


@part(id="breacher_grip_slim", name="Slim Ribbed Grip", slot="grip", fits=["breacher"],
      mods=dict(adsTime=-0.04, mobility=0.02, recoil=0.05),
      desc="Straight, slimmer grip with a ribbed rubber backstrap. Quicker to point, less to hold on to.")
def breacher_grip_slim(b):
    rake = 18.0
    top = grip_top(SLIM)
    g = raked(b, 'grip', top, rake, SLIM, interp=2)
    grip_saddle(b, top)
    # horizontal ribs across the front strap
    ribs = []
    for k in range(6):
        y, z = rk_pt(top, rake, 0.026 + k * 0.012, 0.0196)
        ribs.append(b.box('frib%d' % k, (0.040, 0.0040, 0.0022), (0, y, z), rot=(-rake, 0, 0), bevel=0))
    cut_each(b, g, ribs)
    # rubber backstrap insert
    bs = raked(b, 'bstrap', top, rake, [(0.016, -0.0150, -0.0250, 0.0230, 0.004, 0.009),
                                        (0.094, -0.0150, -0.0252, 0.0230, 0.004, 0.009)], mat='rubber', interp=0)
    cut_each(b, bs, [b.box('bsr%d' % k, (0.040, 0.0018, 0.0040),
                           (0, *rk_pt(top, rake, 0.022 + k * 0.0060, -0.0255)), rot=(-rake, 0, 0), bevel=0) for k in range(12)])
    for sx in (1, -1):
        y, z = rk_pt(top, rake, 0.060, -0.0010)
        b.screw('gs%d' % sx, (sx * 0.0146, y, z), axis='X' if sx > 0 else '-X', r=0.0022, height=0.0008, kind='torx')
    y, z = rk_pt(top, rake, 0.108, -0.0030)
    b.cyl('cap', 0.0050, 0.0030, (0, y, z - 0.0005), axis='Z', mat='metal', segs=16, bevel=0.0004)
    y, z = rk_pt(top, rake, 0.056, -0.0020)
    b.fx('hand_r', (0, y, z), rot=(-rake, 0, 0))


@part(id="breacher_grip_brace", name="Wrist-Brace Grip", slot="grip", fits=["breacher"],
      mods=dict(recoil=-0.12, spread=-0.06, adsTime=0.07, mobility=-0.04),
      desc="Sculpted grip with an integral steel wrist brace and padded cuff that locks the forearm against the kick.")
def breacher_grip_brace(b):
    top = grip_top(SCULPT)
    raked(b, 'grip', top, GRIP_RAKE, SCULPT, interp=2)
    grip_saddle(b, top)
    check_panel(b, top, GRIP_RAKE, 0.024, 0.088, 0.0110, -0.0200, 0.0150)
    raked(b, 'heel', top, GRIP_RAKE, [(0.110, 0.0244, -0.0450, 0.0384, 0.0130, 0.0180),
                                     (0.116, 0.0250, -0.0465, 0.0396, 0.0132, 0.0185),
                                     (0.1195, 0.0236, -0.0445, 0.0374, 0.0122, 0.0170)], mat='metal', interp=1,
          bevel=0.0005)
    # brace arms: from the heel, back and slightly down to the cuff
    hy, hz = rk_pt(top, GRIP_RAKE, 0.108, -0.0400)
    cy, cz = hy - 0.098, hz - 0.010
    for sx in (1, -1):
        wp = [(sx * 0.0120, hy + 0.006, hz + 0.004), (sx * 0.0140, hy - 0.020, hz - 0.004), (sx * 0.0170, hy - 0.060, hz - 0.012),
              (sx * 0.0200, cy + 0.008, cz - 0.004)]
        sweep(b, 'arm%d' % sx, spline(wp, 6), 0.0036, r2=0.0050, mat='metal', segs=12)
    # half-round cuff, open on top, rubber lined
    cuff = b.tube('cuff', 0.0300, 0.0262, 0.034, (0, cy, cz + 0.026), axis='Y', mat='primary', segs=44, bevel=0.0006)
    cut_each(b, cuff, [b.box('cuff_open', (0.080, 0.050, 0.050), (0, cy, cz + 0.026 + 0.033), bevel=0)])
    lin = b.tube('liner', 0.0264, 0.0240, 0.030, (0, cy, cz + 0.026), axis='Y', mat='rubber', segs=44)
    cut_each(b, lin, [b.box('lin_open', (0.080, 0.050, 0.050), (0, cy, cz + 0.026 + 0.031), bevel=0)])
    b.loft('cuff_blk', [dict(y=cy - 0.012, w=0.044, h=0.010, z=cz - 0.002, r=0.003),
                        dict(y=cy + 0.012, w=0.044, h=0.010, z=cz - 0.002, r=0.003)], mat='metal', bevel=0.0006, interp=0)
    for sx in (1, -1):
        b.screw('cfs%d' % sx, (sx * 0.0220, cy, cz - 0.002), axis='X' if sx > 0 else '-X', r=0.0022, height=0.0010, kind='hex')
    warn_tri(b, 'bwarn', (cy, cz + 0.010), 0.008, 1, 0.0302)
    y, z = rk_pt(top, GRIP_RAKE, 0.058, -0.0040)
    b.fx('hand_r', (0, y, z), rot=(-GRIP_RAKE, 0, 0))


# ============================================================================ rear caps (stock slot)
REAR = dict(w=0.050, h=0.090, z=0.0, rt=0.016, rb=0.012)   # matches the receiver's rear face (local frame)


@part(id="breacher_cap_round", name="Rounded Rear Cap", slot="stock", fits=["breacher"], mods={},
      desc="Domed cast end cap with a rubber bumper ring, QD cups and a sling loop. No shoulder stock.")
def breacher_cap_round(b):
    cap = b.loft('cap', [dict(REAR, y=-0.048, w=0.018, h=0.034, z=0.002, r=0.008),
                         dict(REAR, y=-0.043, w=0.034, h=0.062, z=0.001, rt=0.014, rb=0.012),
                         dict(REAR, y=-0.032, w=0.046, h=0.082, rt=0.017, rb=0.014),
                         dict(REAR, y=-0.016, w=0.052, h=0.092, rt=0.018, rb=0.014),
                         dict(REAR, y=-0.004, w=0.0515, h=0.0915),
                         dict(REAR, y=0.0, w=0.049, h=0.089)], mat='primary', bevel=0.0, interp=3)
    # bumper ring
    b.loft('bumper', [dict(REAR, y=-0.0300, w=0.0490, h=0.0860, rt=0.0175, rb=0.0145),
                      dict(REAR, y=-0.0240, w=0.0520, h=0.0920, rt=0.0185, rb=0.0150),
                      dict(REAR, y=-0.0180, w=0.0520, h=0.0920, rt=0.0185, rb=0.0150),
                      dict(REAR, y=-0.0120, w=0.0510, h=0.0910, rt=0.0180, rb=0.0145)][::-1], mat='rubber', bevel=0.0,
           interp=1)
    # sling slot through the lower rear and a steel loop
    cut_each(b, cap, [mslot(b, 'sling', [(0.020, 0.0060, 0.08, (0, -0.0360, -0.0200), (0, 0, 90))])])
    b.tube('loop', 0.0080, 0.0052, 0.0060, (0, -0.0420, -0.0380), axis='X', mat='bare', segs=24)
    b.loft('loop_lug', [dict(y=-0.044, w=0.010, h=0.012, z=-0.031, r=0.003),
                        dict(y=-0.034, w=0.010, h=0.012, z=-0.031, r=0.003)], mat='metal', bevel=0.0005, interp=0)
    for sx in (1, -1):
        b.cyl('qd%d' % sx, 0.0060, 0.0030, (sx * 0.0255, -0.0080, 0.0100), axis='X', mat='metal', segs=20, bevel=0.0004)
        b.cyl('qdi%d' % sx, 0.0029, 0.0034, (sx * 0.0258, -0.0080, 0.0100), axis='X', mat='secondary', segs=12)
        b.screw('cs%d' % sx, (sx * 0.0258, -0.0060, -0.0280), axis='X' if sx > 0 else '-X', r=0.0020, height=0.0008,
                kind='torx')
    b.text('t_cap', 'HB', 0.0040, (0, -0.0485, 0.0020), side='rear')


@part(id="breacher_cap_wire", name="Folding Wire Brace", slot="stock", fits=["breacher"],
      mods=dict(recoil=-0.15, spread=-0.08, adsTime=0.08, mobility=-0.06),
      desc="Minimal steel-wire brace on a right-side hinge, shown deployed. Takes the edge off; adds bulk.")
def breacher_cap_wire(b):
    b.loft('house', [dict(REAR, y=-0.026, w=0.040, h=0.070, rt=0.012, rb=0.010),
                     dict(REAR, y=-0.016, w=0.050, h=0.088, rt=0.016, rb=0.012),
                     dict(REAR, y=-0.003, w=0.0515, h=0.0915),
                     dict(REAR, y=0.0, w=0.049, h=0.089)], mat='primary', bevel=0.0, interp=2)
    # hinge block + knuckles (right side)
    b.loft('hblock', [dict(y=-0.034, w=0.036, h=0.056, z=0.0, r=0.006),
                      dict(y=-0.024, w=0.036, h=0.056, z=0.0, r=0.006)], mat='metal', bevel=0.0006, interp=0)
    for z in (0.016, -0.016):
        b.cyl('knuckle%d' % int(z * 1e4), 0.0058, 0.0120, (0.0175, -0.0300, z), axis='Z', mat='metal', segs=20, bevel=0.0005)
    b.cyl('hpin', 0.0024, 0.0480, (0.0175, -0.0300, 0.0), axis='Z', mat='bare', segs=12)
    b.cyl('latch', 0.0048, 0.0040, (-0.0200, -0.0290, 0.0), axis='X', mat='bare', segs=16, bevel=0.0005)
    # single bent wire loop and a narrow curved butt plate
    BY = -0.240
    wp_top = [(0.0120, -0.032, 0.020), (0.0120, -0.080, 0.026), (0.0120, -0.180, 0.030), (0.0100, BY + 0.012, 0.032),
              (0.0000, BY, 0.034), (-0.0100, BY + 0.012, 0.032), (-0.0120, -0.180, 0.030), (-0.0120, -0.080, 0.026),
              (-0.0120, -0.032, 0.020)]
    sweep(b, 'wire_t', spline(wp_top, 5), 0.0040, mat='bare', segs=12)
    wp_bot = [(0.0120, -0.032, -0.020), (0.0120, -0.090, -0.034), (0.0120, BY + 0.020, -0.064), (0.0, BY + 0.006, -0.066),
              (-0.0120, BY + 0.020, -0.064), (-0.0120, -0.090, -0.034), (-0.0120, -0.032, -0.020)]
    sweep(b, 'wire_b', spline(wp_bot, 5), 0.0040, mat='bare', segs=12)
    b.loft('bplate', [dict(y=BY - 0.004, w=0.034, h=0.104, z=-0.016, r=0.010),
                      dict(y=BY + 0.004, w=0.034, h=0.104, z=-0.016, r=0.010)], mat='metal', bevel=0.0008, interp=0)
    pad = b.loft('bpad', [dict(y=BY - 0.016, w=0.034, h=0.100, z=-0.016, r=0.012),
                          dict(y=BY - 0.012, w=0.040, h=0.110, z=-0.016, r=0.014),
                          dict(y=BY - 0.004, w=0.040, h=0.110, z=-0.016, r=0.014)], mat='rubber', bevel=0.0, interp=1)
    cut_each(b, pad, [mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, BY - 0.016, 0.026 - i * 0.0105)) for i in range(9)])])
    b.cyl('cross', 0.0034, 0.0260, (0, -0.120, -0.008), axis='X', mat='bare', segs=12)
    for sx in (1, -1):
        sweep(b, 'strut%d' % sx, [(sx * 0.0120, -0.120, 0.0275), (sx * 0.0120, -0.120, -0.045)], 0.0030, mat='bare', segs=10)


# ============================================================================ second receiver: lightened fast pump
# billet receiver stations, straight facets between them: (y, top, bottom, width, r_top, r_bottom)
RXL_S = [(-0.210, 0.0260, -0.0640, 0.0490, 0.0120, 0.0120),
         (-0.197, 0.0366, -0.0820, 0.0540, 0.0070, 0.0075),
         (-0.188, 0.0440, -0.0820, 0.0540, 0.0060, 0.0070),
         (-0.048, 0.0440, -0.0820, 0.0540, 0.0060, 0.0070),
         (-0.006, 0.0375, -0.0820, 0.0570, 0.0080, 0.0100),
         (0.000, 0.0370, -0.0800, 0.0570, 0.0090, 0.0110)]


@part(id="breacher_receiver_lite", name="Oskard LB-10 Wasp Receiver", slot="receiver",
      base={"damage": 13, "fireRate": 85, "recoil": 4.5, "spread": 4.6, "adsSpread": 0.8, "adsTime": 0.17,
            "mobility": 1.08, "range": 10, "velocity": 365, "loudness": 1.4, "modes": ["semi"], "caliber": "10 GA 64mm",
            "class": "shotgun", "action": "pump", "cycleTime": 0.42, "pellets": 9, "feed": "tube"},
      props=dict(platform="BREACHER", boltTravel=0.06),
      desc="Skeletonised flat-top billet receiver for the twin-tube 10-gauge: pocketed sides over steel liners, a slick "
           "short-stroke pump and a lever safety. Faster in the hands, harder on the wrists.")
def breacher_receiver_lite(b):
    XS = 0.0270                                  # half width of the straight mid-section
    DECK = RAIL_TOP - 0.0095                     # flat top deck = rail base
    secs = [dict(y=y, w=w, h=t - bt, z=(t + bt) / 2, rt=rt, rb=rb) for (y, t, bt, w, rt, rb) in RXL_S]
    body = b.loft('body', secs, bevel=0.0008, interp=0, segs=6)
    # ejection port: machined surround, then the port pocket (right side)
    cut_each(b, body, [b.profile('port_sur', rrect(-0.1220, -0.0460, -0.0140, 0.0300, 0.0060), 0.010,
                                 loc=(XS + 0.005 - 0.0012, 0, 0))])
    cut_each(b, body, [b.profile('port_cut', rrect(-0.1180, -0.0500, -0.0100, 0.0260, 0.0040), 0.030, loc=(0.028, 0, 0))])
    # loading port underneath
    cut_each(b, body, [b.stadium('lport', 0.0780, 0.0320, 0.080, loc=(0, -0.047, RX_BOT), long='Y', deep='Z')])
    cut_each(b, body, [b.stadium('lport_ch', 0.0850, 0.0380, 0.006, loc=(0, -0.047, RX_BOT), long='Y', deep='Z')])
    # raked lightening pockets in the upper sides, each floored with a steel liner plate
    def para(y0, ln, zb=-0.0060, zt=0.0300, sk=0.0120):
        return fillet([(y0, zb), (y0 + ln, zb), (y0 + ln + sk, zt), (y0 + sk, zt)], 0.0035)
    D = 0.0030
    POCK = {1: [para(-0.1880, 0.0360), para(-0.0400, 0.0160, zt=0.0260, sk=0.0100)],
            -1: [para(-0.1880, 0.0360), para(-0.1380, 0.0360), para(-0.0880, 0.0360), para(-0.0400, 0.0160, zt=0.0260, sk=0.0100)]}
    for sx in (1, -1):
        for k, pts in enumerate(POCK[sx]):
            cut_each(b, body, [b.profile('pk%d_%d' % (sx, k), pts, 0.010, loc=(sx * (XS + 0.005 - D), 0, 0), bevel=0)])
            b.profile('liner%d_%d' % (sx, k), pts, 0.0010, loc=(sx * (XS - D + 0.0002), 0, 0), mat='metal', bevel=0.0)
            cy = sum(p[0] for p in pts) / len(pts)
            b.screw('lsc%d_%d' % (sx, k), (sx * (XS - D + 0.0007), cy, 0.0120), axis='X' if sx > 0 else '-X', r=0.0024,
                    height=0.0009, kind='hex')
    # right side: stepped relief panel round the trigger group with a raised steel strake
    cut_each(b, body, [b.profile('relief', fillet([(-0.1920, -0.0640), (-0.1920, -0.0300), (-0.1860, -0.0240), (-0.1040, -0.0240),
                                                   (-0.0980, -0.0300), (-0.0980, -0.0560), (-0.1060, -0.0640)], 0.0030), 0.010,
                                 loc=(XS + 0.005 - 0.0014, 0, 0), bevel=0)])
    b.stadium('strake', 0.0560, 0.0056, 0.0030, loc=(XS - 0.0012, -0.1340, -0.0530), long='Y', deep='X', mat='metal', bevel=0.0006)
    for yy in (-0.1540, -0.1140):
        b.screw('stk_sc%d' % int(-yy * 1000), (XS + 0.0003, yy, -0.0530), axis='X', r=0.0017, height=0.0007, kind='hex')
    # parting line under the pockets and a row of lightening holes low at the front (both sides)
    cut_each(b, body, [mslot(b, 'part%d' % sx, [(0.1600, 0.0018, 0.0024, (sx * XS, -0.1050, -0.0180))]) for sx in (1, -1)])
    lp = para(-0.0760, 0.0520, zb=-0.0690, zt=-0.0510, sk=0.0060)
    for sx in (1, -1):
        cut_each(b, body, [b.profile('lpk%d' % sx, lp, 0.010, loc=(sx * (XS + 0.005 - D), 0, 0), bevel=0)])
        ln = b.profile('lliner%d' % sx, lp, 0.0010, loc=(sx * (XS - D + 0.0002), 0, 0), mat='metal', bevel=0.0)
        cut_each(b, ln, [mslot(b, 'lholes%d' % sx, [(0.0076, 0.0076, 0.0060, (sx * (XS - D), yy, -0.0600))
                                                    for yy in (-0.0640, -0.0520, -0.0400, -0.0280)], segs=8)])
    # front face: flange round the shroud, ring round the mag tube, hose bosses
    b.loft('flange', [dict(y=-0.003, w=0.0585, h=0.0660, z=0.0020, rt=0.0090, rb=0.0130),
                      dict(y=0.0025, w=0.0585, h=0.0660, z=0.0020, rt=0.0090, rb=0.0130)], mat='metal', bevel=0.0007, interp=0)
    b.tube('mag_ring', TUBE_R + 0.0035, TUBE_R + 0.0002, 0.0050, (0, 0.0020, TUBE_Z), mat='metal', segs=40, bevel=0.0005)
    for sx in (1, -1):
        b.cyl('hboss%d' % sx, 0.0058, 0.0040, (sx * 0.0255, 0.0010, TUBE_Z + 0.022), mat='metal', segs=20, bevel=0.0006)
        b.cyl('pboss%d' % sx, 0.0034, 0.0030, (sx * 0.0072, 0.0010, TUBE_Z + 0.0255), mat='metal', segs=16, bevel=0.0005)
    # top rail standing proud on the flat deck, rail screws
    b.rail('rail', 0.096, (0, -0.148, DECK))
    for yy in (-0.1382, -0.0618):
        b.screw('rsc%d' % int(-yy * 1000), (0.0, yy, DECK + 0.0055), axis='Z', r=0.0016, height=0.0006, kind='hex')
    # low winged rear notch sight
    rs = b.loft('rs_blk', [dict(y=-0.190, w=0.030, h=0.014, z=SIGHT_Z - 0.004, rt=0.002, rb=0.001),
                           dict(y=-0.186, w=0.034, h=0.018, z=SIGHT_Z - 0.004, rt=0.003, rb=0.001),
                           dict(y=-0.172, w=0.034, h=0.018, z=SIGHT_Z - 0.004, rt=0.003, rb=0.001),
                           dict(y=-0.164, w=0.026, h=0.010, z=SIGHT_Z - 0.008, rt=0.002, rb=0.001)], mat='metal', bevel=0.0005, interp=0)
    cut_each(b, rs, [b.box('notch', (0.0180, 0.040, 0.012), (0, -0.178, SIGHT_Z + 0.006), bevel=0)])
    b.box('rs_leaf', (0.0140, 0.0020, 0.0050), (0, -0.1780, SIGHT_Z - 0.0010), mat='metal', bevel=0.0003)
    cut_each(b, b.objs[-1], [b.box('rs_u', (0.0044, 0.010, 0.0040), (0, -0.1780, SIGHT_Z + 0.0020), bevel=0)])
    b.box('rs_dot_l', (0.0016, 0.0008, 0.0016), (-0.0045, -0.1792, SIGHT_Z - 0.0002), mat='accent', bevel=0)
    b.box('rs_dot_r', (0.0016, 0.0008, 0.0016), (0.0045, -0.1792, SIGHT_Z - 0.0002), mat='accent', bevel=0)
    b.screw('rs_sc', (0.0170, -0.178, SIGHT_Z - 0.0070), axis='X', r=0.0018, height=0.0008, kind='slot')
    # bolt (animated), seen through the port: fluted and drilled
    bolt = b.box('bolt', (0.0140, 0.0740, 0.0300), (0.0130, -0.0840, 0.0080), mat='bare', bevel=0.0010, node='anim_bolt')
    cut_each(b, bolt, [mslot(b, 'bolt_gr', [(0.0080, 0.0080, 0.0040, (0.0200, -0.1080 + k * 0.0125, 0.0080)) for k in range(4)], segs=8)])
    b.box('extractor', (0.0016, 0.0140, 0.0040), (0.0204, -0.0545, 0.0170), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ext_pin', 0.0012, 0.0022, (0.0206, -0.0590, 0.0170), axis='X', mat='bare', segs=8, node='anim_bolt')
    mbox(b, 'bolt_rails', [((0.0012, 0.0600, 0.0022), (0.0203, -0.0900, zz)) for zz in (0.0195, -0.0035)], mat='metal',
         bevel=0.0003, node='anim_bolt')
    # shell lifter + latches inside the loading port
    lift = b.box('lifter', (0.0280, 0.0720, 0.0016), (0, -0.0480, -0.0430), mat='metal', bevel=0.0003)
    cut_each(b, lift, [b.stadium('lift_sl', 0.040, 0.0080, 0.01, loc=(0, -0.0560, -0.0430), long='Y', deep='Z')])
    mbox(b, 'latches', [((0.0024, 0.0100, 0.0060), (sx * 0.0150, -0.0140, -0.0480)) for sx in (1, -1)], mat='bare')
    # angular steel trigger guard and a drilled flat trigger
    guard = side(b, 'guard', [(-0.0860, -0.0790, 0.0), (-0.0860, -0.0990, 0.004), (-0.0990, -0.1170, 0.008),
                              (-0.1660, -0.1170, 0.006), (-0.1520, -0.0790, 0.0)], 0.0110, mat='metal', round=0.0025)
    cut_each(b, guard, [b.profile('guard_in', fillet([(-0.0925, -0.0830), (-0.0925, -0.0975), (-0.1015, -0.1110),
                                                      (-0.1555, -0.1110), (-0.1440, -0.0830)], 0.0040), 0.04)])
    trig = side(b, 'trigger', [(-0.1160, -0.0820), (-0.1175, -0.1040, 0.0012), (-0.1225, -0.1065, 0.0012),
                               (-0.1265, -0.0940), (-0.1270, -0.0820)], 0.0070, r=0.0014, mat='bare', round=0.0014, n=2)
    cut_each(b, trig, [mslot(b, 'trig_h', [(0.0042, 0.0042, 0.02, (0, -0.1218, -0.0900 - k * 0.0065)) for k in range(2)], segs=6)])
    # lever safety (left) on a through-axle, action-release button through the frame ahead of the guard
    b.cyl('saf_axle', 0.0040, 2 * XS + 0.0030, (0, -0.1700, -0.0520), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('saf_disc', 0.0064, 0.0026, (-(XS + 0.0013), -0.1700, -0.0520), axis='X', mat='metal', segs=24, bevel=0.0006)
    mbox(b, 'saf_lev', [((0.0024, 0.0180, 0.0054), (-(XS + 0.0034), -0.1630, -0.0492, ), (22, 0, 0))], mat='metal', bevel=0.0008)
    b.text('t_s', 'S', 0.0026, (-(XS + 0.0001), -0.1490, -0.0440), side='left')
    b.text('t_f', 'F', 0.0026, (-(XS + 0.0001), -0.1500, -0.0570), side='left', mat='accent')
    b.cyl('act_rel', 0.0044, 2 * XS + 0.0040, (0, -0.0860, -0.0690), axis='X', mat='bare', segs=20, bevel=0.0006)
    mcyl(b, 'act_ring', [(0.0058, 0.0010, (sx * (XS + 0.0004), -0.0860, -0.0690)) for sx in (1, -1)], mat='accent', segs=24)
    # trigger-group pins
    PINS = [(-0.1010, -0.0730), (-0.1720, -0.0720)]
    mcyl(b, 'pin_boss', [(0.0042, 2 * XS + 0.0008, (0, y, z)) for (y, z) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(0.0024, 2 * XS + 0.0018, (0, y, z)) for (y, z) in PINS], mat='bare', segs=14)
    # flat rear interface plate (the integral cap face the rear-cap parts mount on)
    b.loft('rear_plate', [dict(y=-0.2130, w=0.0470, h=0.0870, z=STOCK_Z, r=0.0140),
                          dict(y=-0.2085, w=0.0490, h=0.0890, z=STOCK_Z, r=0.0150)], mat='metal', bevel=0.0006, interp=0)
    # markings and one small hazard mark per side
    b.text('t_model', 'OSKARD  LB-10', 0.0046, (-(XS + 0.0001), -0.1050, -0.0300), side='left')
    b.text('t_cal', '10 GA  64 mm  PUMP', 0.0024, (-(XS + 0.0001), -0.1050, -0.0400), side='left')
    b.text('t_wasp', 'WASP', 0.0040, (XS - 0.0013, -0.1340, -0.0360), side='right')
    b.text('t_serial', 'LB-01893', 0.0024, (XS + 0.0001, -0.0700, -0.0330), side='right')
    warn_tri(b, 'warn1', (-0.1760, -0.0340), 0.010, 1, XS - 0.0014)
    warn_tri(b, 'warn-1', (-0.1640, -0.0300), 0.010, -1, XS)
    # ---------------------------------------------------------------- sockets / fx (identical to breacher_receiver)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['breacher'], default='breacher_barrel_std')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', tags=['breacher'], rot=(90, 0, 0), default='breacher_mag_5',
             label='Magazine Tube')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['breacher'], default='breacher_fe_ribbed', label='Forend')
    b.socket('grip', (0, GRIP_Y, RX_BOT), slot='grip', tags=['breacher'], default='breacher_grip_sculpt')
    b.socket('stock', (0, RX_Y0, STOCK_Z), slot='stock', tags=['breacher'], default='breacher_cap_round', label='Rear Cap')
    b.socket('optic', (0, -0.100, RAIL_TOP), slot='optic', tags=['pic'], default=None)
    b.fx('eject', (0.0220, -0.0840, 0.0080))
    b.fx('sight', (0, -0.1780, SIGHT_Z))
