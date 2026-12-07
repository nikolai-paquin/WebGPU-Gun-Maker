"""Flamethrower platform (group `flamer`): the Kessler FT-9 "Salamander", a hand-held gelled-fuel projector (fictional).

A valve body with an integral pistol grip, a lance with a pilot igniter, a forward grip clamped round the lance jacket,
and the fuel / propellant tanks slung behind the grip under the stock, plumbed to the body with braided hoses.

Receiver layout (receiver space, origin = lance axis at the front face of the valve body, body to -Y):
    body      y [-0.300, -0.090]  46 x 54 mm rounded housing on the lance axis
    valve blk y [-0.094, -0.012]  56 x 68 mm, regulator and gauge hanging under it
    grip      integral, raked 14 deg, axis top (y, z) = (-0.178, -0.020)
    manifold  y [-0.300, -0.250]  z [-0.050, -0.014]; two hose fittings pointing down at (+-0.013, -0.262, -0.050)
    rib       carry / sight rib, rail top surface z = 0.066
    sockets   barrel (0,0,0)  handguard (0,0.030,0)  magazine (0,-0.286,-0.050)  stock (0,-0.300,0.010)

Tank space (magazine parts): origin on the manifold underside; the body's fittings are at (+-0.013, +0.024, 0) with
their nipples ending at z = -0.011.  Tanks hang from a spine at z [-0.016, -0.005] and run back to y = -0.27.
Lance space: union nut y [0, 0.016], grip jacket r = 15.6 mm for y [0.020, 0.200] (the forward grips clamp on it).
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

BODY_L = 0.300
RAIL_TOP = 0.066
HG_Y = 0.030
JACKET_R = 0.0156
JACKET_END = 0.200
GRIP_TOP = (-0.178, -0.020)
GRIP_RAKE = 14.0
TANK_SOCK = (0, -0.286, -0.050)
STOCK_SOCK = (0, -BODY_L, 0.010)
FIT_X, FIT_Y = 0.013, 0.024          # hose fittings, tank space


# ---------------------------------------------------------------------------- helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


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
    """Several boxes in ONE mesh. items = [(size, loc[, rot])]"""
    bm = bmesh.new()
    for it in items:
        size, loc = it[0], it[1]
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        vs = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _cyls(b, name, items, axis='X', mat='metal', segs=12, bevel=0.0, node=None):
    """Several cylinders in one mesh. items = [(r, length, loc[, rot])]"""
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
    """Several rounded-end slots in one mesh. items = [(length, width, depth, loc, long, deep[, rot])]"""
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
    """Tube swept along a polyline (hoses, pipes, straps). r = radius across (binormal), r2 = radius along the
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


def helix(cx, cz, R, y0, y1, turns, n_per=14):
    N = int(turns * n_per)
    return [(cx + R * math.cos(2 * math.pi * turns * k / N), y0 + (y1 - y0) * k / N, cz + R * math.sin(2 * math.pi * turns * k / N))
            for k in range(N + 1)]


def rk_pt(top, rake, s, f):
    """(y, z) of the point s down a grip axis starting at `top`, raked back `rake` degrees, offset f forward."""
    R = math.radians(rake)
    return (top[0] - s * math.sin(R) + f * math.cos(R), top[1] - s * math.cos(R) - f * math.sin(R))


def raked(b, name, top, rake, secs, mat='primary', interp=3, bevel=0.0):
    """Grip-like loft down a raked axis. secs = [(s, front, back, w, r_front, r_back), ...]."""
    L = [dict(y=s, w=w, h=fr - bk, z=(fr + bk) / 2, rt=rt, rb=rb) for (s, fr, bk, w, rt, rb) in secs]
    return b.loft(name, L, loc=(0, top[0], top[1]), rot=(-(90 + rake), 0, 0), mat=mat, bevel=bevel, interp=interp, segs=6)


def _gauge(b, nm, c, r, sx=1, depth=0.010, ang=40.0):
    """Pressure gauge whose dial faces +X (sx = 1) or -X.  c = centre of the case."""
    x, y, z = c
    f = x + sx * depth / 2
    b.cyl(nm + '_case', r, depth, c, axis='X', mat='metal', segs=28, bevel=0.0008)
    b.tube(nm + '_bez', r + 0.0012, r - 0.0020, 0.0032, (f + sx * 0.0004, y, z), axis='X', mat='bare', segs=28, bevel=0)
    b.cyl(nm + '_dial', r - 0.0019, 0.0010, (f, y, z), axis='X', mat='mark', segs=24, bevel=0)
    ticks = []
    for k in range(7):
        a = math.radians(-120 + k * 40)
        rr = r * 0.66
        ticks.append(((0.0006, 0.0009, r * 0.16), (f + sx * 0.0005, y - rr * math.sin(a), z + rr * math.cos(a)),
                      (math.degrees(a), 0, 0)))
    _boxes(b, nm + '_ticks', ticks, mat='secondary')
    a = math.radians(ang)
    rr = r * 0.30
    b.box(nm + '_needle', (0.0006, 0.0012, r * 0.80), (f + sx * 0.0009, y - rr * math.sin(a), z + rr * math.cos(a)),
          rot=(ang, 0, 0), mat='accent', bevel=0)
    b.cyl(nm + '_hub', 0.0018, 0.0016, (f + sx * 0.0010, y, z), axis='X', mat='metal', segs=10, bevel=0)
    b.cyl(nm + '_glass', r - 0.0020, 0.0006, (f + sx * 0.0020, y, z), axis='X', mat='lens', segs=24, bevel=0)


def _tank(b, name, r, y_rear, y_front, x, z, mat='primary', segs=44, seam=True):
    """Pressure vessel along Y with domed ends and weld seams."""
    d = r * 0.55
    pts = []
    for k in range(7):
        a = math.radians(90.0 * k / 6)
        pts.append((y_rear + d * (1 - math.cos(a)), max(0.004, r * math.sin(a))))
    if seam:
        ys = y_rear + d
        pts += [(ys + 0.0012, r), (ys + 0.0018, r + 0.0009), (ys + 0.0048, r + 0.0009), (ys + 0.0054, r)]
        yf = y_front - d
        pts += [(yf - 0.0054, r), (yf - 0.0048, r + 0.0009), (yf - 0.0018, r + 0.0009), (yf - 0.0012, r)]
    for k in range(6, -1, -1):
        a = math.radians(90.0 * k / 6)
        pts.append((y_front - d * (1 - math.cos(a)), max(0.004, r * math.sin(a))))
    return b.lathe(name, pts, loc=(x, 0, z), mat=mat, segs=segs)


def _hose(b, name, wp, r=0.0055, mat='bare', n=7):
    """Braided hose through waypoints, with crimped ferrules on both ends."""
    pts = spline(wp, n)
    sweep(b, name, pts, r, mat=mat, segs=12)
    for tag, (p0, p1) in (('a', (pts[0], pts[2])), ('b', (pts[-1], pts[-3]))):
        dvec = (p1 - p0).normalized()
        fp = [p0 - dvec * 0.0015, p0 + dvec * 0.0130]
        sweep(b, '%s_fer%s' % (name, tag), fp, r + 0.0018, mat='metal', segs=12)
        sweep(b, '%s_nut%s' % (name, tag), [p0 - dvec * 0.0020, p0 + dvec * 0.0045], r + 0.0034, mat='brass', segs=6)


# ============================================================================ receiver
@part(id="flamer_receiver", name="Kessler FT-9 Salamander Valve Body", slot="receiver",
      base={"class": "flame", "action": "auto", "projectile": "flame", "gravity": 0.1, "damage": 6, "fireRate": 900,
            "recoil": 0.12, "spread": 3.0, "adsSpread": 0.8, "adsTime": 0.3, "mobility": 0.82, "range": 20,
            "velocity": 28, "loudness": 0.6, "modes": ["auto"], "caliber": "GELLED FUEL"},
      props=dict(platform="FLAMER", boltTravel=0.012),
      desc="Valve body of a hand-held flame projector: trigger-operated main valve with a quarter-turn shut-off, "
           "pressure regulator and gauge, twin hose fittings behind the grip and a railed carry rib.")
def flamer_receiver(b):
    # ================= main housing
    b.loft('body', [S(-0.300, 0.040, 0.046, 0.012, 0.002), S(-0.294, 0.046, 0.052, 0.015, 0.001),
                    S(-0.200, 0.046, 0.054, 0.016, 0.0), S(-0.090, 0.046, 0.054, 0.016, 0.0)],
           bevel=0.0008, segs=6, interp=1)
    b.loft('flange', [S(-0.106, 0.048, 0.056, 0.017), S(-0.103, 0.051, 0.059, 0.018), S(-0.097, 0.051, 0.059, 0.018),
                      S(-0.094, 0.048, 0.056, 0.017)], mat='metal', segs=6, interp=0)
    b.loft('band_r', [S(-0.2475, 0.0462, 0.0542, 0.016), S(-0.246, 0.0486, 0.0566, 0.017), S(-0.240, 0.0486, 0.0566, 0.017),
                      S(-0.2385, 0.0462, 0.0542, 0.016)], mat='metal', segs=6, interp=0)
    _cyls(b, 'plug', [(0.0062, 0.0030, (0.0240, -0.130, -0.0100))], mat='brass', segs=6, bevel=0.0005)
    # ================= main valve block
    vb = b.loft('vblock', [S(-0.094, 0.050, 0.060, 0.008, -0.004), S(-0.088, 0.056, 0.068, 0.009, -0.005),
                           S(-0.020, 0.056, 0.068, 0.009, -0.005), S(-0.012, 0.050, 0.058, 0.011, -0.002)],
                bevel=0.0008, segs=4, interp=1)
    for s in (1, -1):
        b.cut(vb, b.profile('vb_panel', _fillet([(-0.082, -0.031), (-0.026, -0.031), (-0.026, 0.021), (-0.082, 0.021)],
                                                0.004, 3), 0.003, loc=(s * 0.0285, 0, 0), bevel=0))
    _cyls(b, 'vb_bolts', [(0.0030, 0.0030, (s * 0.0285, y, z)) for s in (1, -1)
                          for (y, z) in ((-0.0845, 0.0245), (-0.0235, 0.0245), (-0.0845, -0.0345), (-0.0235, -0.0345))],
          mat='bare', segs=6)
    b.lathe('neck', [(-0.014, 0.0245), (-0.008, 0.0245), (-0.006, 0.0215), (-0.001, 0.0215), (0.0, 0.0200)],
            mat='metal', segs=36)
    # top cover plate on the block with the pilot push-button
    b.loft('vb_cap', [S(-0.020, 0.036, 0.004, 0.0015, 0.0300), S(-0.014, 0.030, 0.004, 0.0015, 0.0290)], mat='metal',
           segs=3, interp=0)

    # ================= rear manifold (hose fittings + tank hanger)
    man = b.loft('manifold', [S(-0.300, 0.044, 0.034, 0.006, -0.032), S(-0.296, 0.048, 0.037, 0.007, -0.0315),
                              S(-0.256, 0.048, 0.037, 0.007, -0.0315), S(-0.250, 0.044, 0.030, 0.007, -0.029)],
                 bevel=0.0008, segs=4, interp=1)
    b.cut(man, _slots(b, 'man_rec', [(0.030, 0.012, 0.003, (s * 0.024, -0.275, -0.030), 'Y', 'X') for s in (1, -1)]))
    _cyls(b, 'fit_hex', [(0.0090, 0.0065, (s * FIT_X, -0.262, -0.0530)) for s in (1, -1)], axis='Z', mat='brass',
          segs=6, bevel=0.0006)
    _cyls(b, 'fit_nip', [(0.0050, 0.0060, (s * FIT_X, -0.262, -0.0585)) for s in (1, -1)], axis='Z', mat='brass',
          segs=14)
    # hanger shoe for the tank yoke + release catch
    b.box('shoe', (0.030, 0.022, 0.003), (0, -0.287, -0.0495), mat='metal', bevel=0.0008)
    b.box('tank_rel', (0.0035, 0.016, 0.009), (-0.0250, -0.288, -0.041), mat='accent', bevel=0.0008)
    for s in (1, -1):
        b.screw('ms_a%d' % s, (s * 0.0240, -0.258, -0.040), axis='X' if s > 0 else '-X', r=0.0022, kind='torx')
    # side bosses the rigid lines leave from
    _cyls(b, 'man_boss', [(0.0075, 0.0060, (-0.0255, -0.262, -0.030)), (0.0055, 0.0050, (0.0250, -0.262, -0.027))],
          axis='X', mat='brass', segs=6, bevel=0.0005)

    # ================= rigid lines along the body
    fuel = spline([(-0.027, -0.262, -0.030), (-0.0325, -0.261, -0.026), (-0.0335, -0.256, -0.010), (-0.0320, -0.244, 0.002),
                   (-0.0305, -0.226, 0.004), (-0.0300, -0.150, 0.004), (-0.0300, -0.086, 0.004)], 6)
    sweep(b, 'fuel_pipe', fuel, 0.0042, mat='bare', segs=12)
    b.box('fuel_elbow', (0.011, 0.016, 0.015), (-0.0310, -0.080, 0.004), mat='brass', bevel=0.0012)
    _cyls(b, 'fuel_nut', [(0.0066, 0.008, (-0.0300, -0.092, 0.004))], axis='Y', mat='brass', segs=6, bevel=0.0005)
    _boxes(b, 'pclips', [((0.010, 0.008, 0.013), (-0.0275, y, 0.004)) for y in (-0.205, -0.135)], mat='metal',
           bevel=0.0008)
    pilot = spline([(0.0265, -0.262, -0.027), (0.0300, -0.260, -0.022), (0.0300, -0.253, -0.004), (0.0285, -0.242, 0.012),
                    (0.0268, -0.228, 0.017), (0.0262, -0.150, 0.017), (0.0262, -0.106, 0.017), (0.0285, -0.094, 0.0165),
                    (0.0300, -0.084, 0.016)], 6)
    sweep(b, 'pilot_line', pilot, 0.0022, mat='copper', segs=10)
    b.box('pilot_fit', (0.008, 0.010, 0.009), (0.0300, -0.079, 0.016), mat='brass', bevel=0.0010)
    _boxes(b, 'pl_clips', [((0.006, 0.005, 0.007), (0.0250, y, 0.017)) for y in (-0.215, -0.150)], mat='metal',
           bevel=0.0006)

    # ================= quarter-turn shut-off (right) and data plate (left)
    b.cyl('so_boss', 0.0105, 0.008, (0.0300, -0.052, 0.002), axis='X', mat='brass', segs=6, bevel=0.0008)
    lever = [(-0.044, -0.004), (-0.044, 0.008), (-0.060, 0.010), (-0.108, 0.0205), (-0.122, 0.0210), (-0.124, 0.0150),
             (-0.108, 0.0120), (-0.060, -0.004)]
    b.profile('so_lever', _fillet(lever, [0.003, 0.003, 0.004, 0.003, 0.003, 0.003, 0.004, 0.004], 3), 0.0042,
              loc=(0.0358, 0, 0), mat='lacquer', bevel=0.0008)
    b.screw('so_nut', (0.0378, -0.052, 0.002), axis='X', r=0.0042, height=0.0022, kind='hex')
    b.text('m_shut', "SHUT", 0.0030, (0.0271, -0.036, -0.022), side='right')
    b.box('plate', (0.0008, 0.046, 0.022), (-0.0273, -0.054, 0.004), mat='secondary', bevel=0)
    b.text('m_maker', "KESSLER", 0.0042, (-0.0277, -0.054, 0.0085), side='left')
    b.text('m_bar', "28 BAR", 0.0030, (-0.0277, -0.054, -0.0010), side='left')
    _cyls(b, 'plate_riv', [(0.0010, 0.0006, (-0.0279, y, z)) for y in (-0.074, -0.034) for z in (-0.004, 0.012)],
          mat='bare', segs=8)
    b.screw('bleed', (-0.0270, -0.054, -0.022), axis='-X', r=0.0036, height=0.0030, kind='slot', mat='brass')
    b.text('m_model', "FT-9 SALAMANDER", 0.0040, (0.0231, -0.190, -0.0040), side='right')

    # ================= regulator and gauge under the valve block
    ry = -0.050
    b.lathe('reg', [(-0.0800, 0.0080), (-0.0790, 0.0095), (-0.0765, 0.0095), (-0.0755, 0.0215), (-0.0610, 0.0215),
                    (-0.0595, 0.0190), (-0.0470, 0.0190), (-0.0455, 0.0225), (-0.0380, 0.0225)],
            loc=(0, ry, 0), axis='Z', mat='primary', segs=36)
    _cyls(b, 'reg_bolts', [(0.0020, 0.0020, (0.0180 * math.cos(math.radians(a)), ry + 0.0180 * math.sin(math.radians(a)),
                                              -0.0764)) for a in range(30, 360, 60)], axis='Z', mat='bare', segs=6)
    b.cyl('reg_stem', 0.0045, 0.012, (0, ry, -0.0850), axis='Z', mat='bare', segs=12, bevel=0)
    b.cyl('reg_knob', 0.0125, 0.0130, (0, ry, -0.0955), axis='Z', mat='secondary', segs=12, bevel=0.0010)
    _boxes(b, 'knurl', [((0.0022, 0.0022, 0.0100), (0.0122 * math.cos(math.radians(a)), ry + 0.0122 * math.sin(math.radians(a)),
                                                    -0.0955), (0, 0, a + 45)) for a in range(15, 360, 30)], mat='secondary')
    b.cyl('g_stem', 0.0045, 0.014, (0.0240, ry, -0.0540), axis='X', mat='brass', segs=12, bevel=0)
    _cyls(b, 'g_stem_nut', [(0.0070, 0.005, (0.0285, ry, -0.0540))], axis='X', mat='brass', segs=6, bevel=0.0004)
    _gauge(b, 'gauge', (0.0355, ry, -0.0540), 0.0165, sx=1, depth=0.010, ang=55)
    # relief valve on the left of the regulator
    b.cyl('relief', 0.0055, 0.016, (-0.0260, ry, -0.0540), axis='X', mat='brass', segs=6, bevel=0.0006)
    b.cyl('relief_cap', 0.0070, 0.005, (-0.0350, ry, -0.0540), axis='X', mat='lacquer', segs=12, bevel=0.0008)

    # ================= carry / sight rib with the short rail
    rib_o = [(-0.266, 0.022), (-0.266, 0.040), (-0.250, 0.0565), (-0.048, 0.0565), (-0.022, 0.036), (-0.022, 0.022)]
    rib = b.profile('rib', _fillet(rib_o, [0, 0.006, 0.008, 0.010, 0.006, 0]), 0.020, round=0.0045, bevel=0.0006)
    _prof_cut(b, rib, [(-0.232, 0.018), (-0.232, 0.038), (-0.224, 0.046), (-0.074, 0.046), (-0.060, 0.034),
                       (-0.060, 0.018)], 0.03, r=0.005)
    b.rail('top_rail', 0.160, (0, -0.235, 0.0565))
    for s in (1, -1):
        for y in (-0.250,):
            b.screw('ribs%d' % s, (s * 0.0100, y, 0.0335), axis='X' if s > 0 else '-X', r=0.0022, kind='torx')

    # ================= valve actuator slide under the rib (reciprocates with the trigger)
    b.box('guide', (0.012, 0.150, 0.0030), (0, -0.146, 0.0280), mat='metal', bevel=0.0006)
    b.cyl('spring_can', 0.0080, 0.040, (0, -0.212, 0.0370), axis='Y', mat='metal', segs=20, bevel=0.0008)
    sweep(b, 'spring', helix(0, 0.0370, 0.0052, -0.193, -0.128, 10, n_per=10), 0.0010, mat='bare', segs=5)
    b.cyl('spring_rod', 0.0024, 0.075, (0, -0.160, 0.0370), axis='Y', mat='metal', segs=10, bevel=0)
    sl = b.loft('slide', [S(-0.127, 0.020, 0.0130, 0.003, 0.0360), S(-0.124, 0.022, 0.0150, 0.004, 0.0365),
                          S(-0.100, 0.022, 0.0150, 0.004, 0.0365), S(-0.097, 0.020, 0.0130, 0.003, 0.0360)],
                mat='bare', node='anim_bolt', segs=3, interp=0)
    b.cut(sl, _boxes(b, 'sl_serr', [((0.030, 0.0012, 0.0030), (0, -0.104 - i * 0.0032, 0.0440)) for i in range(6)]))
    b.cyl('slide_rod', 0.0032, 0.050, (0, -0.073, 0.0370), axis='Y', mat='bare', segs=12, bevel=0, node='anim_bolt')
    b.cyl('slide_knob', 0.0050, 0.012, (0.0165, -0.112, 0.0370), axis='X', mat='metal', segs=12, bevel=0.0008,
          node='anim_bolt')
    b.cyl('slide_dot', 0.0024, 0.0008, (0.0228, -0.112, 0.0370), axis='X', mat='accent', segs=10, bevel=0,
          node='anim_bolt')

    # ================= integral pistol grip
    GS = [(-0.004, 0.0250, -0.0260, 0.0300, 0.008, 0.012),
          (0.020, 0.0238, -0.0255, 0.0310, 0.009, 0.013),
          (0.050, 0.0246, -0.0278, 0.0332, 0.010, 0.014),
          (0.085, 0.0240, -0.0272, 0.0322, 0.010, 0.014),
          (0.104, 0.0246, -0.0266, 0.0316, 0.009, 0.012)]
    grip = raked(b, 'grip', GRIP_TOP, GRIP_RAKE, GS, mat='secondary', interp=2)
    raked(b, 'grip_cap', GRIP_TOP, GRIP_RAKE, [(0.1020, 0.0252, -0.0272, 0.0326, 0.009, 0.012),
                                               (0.1050, 0.0262, -0.0282, 0.0338, 0.010, 0.013),
                                               (0.1100, 0.0262, -0.0282, 0.0338, 0.010, 0.013),
                                               (0.1125, 0.0245, -0.0265, 0.0318, 0.009, 0.012)], mat='metal', interp=1,
          bevel=0.0005)
    gp = [rk_pt(GRIP_TOP, GRIP_RAKE, 0.030, 0.0150), rk_pt(GRIP_TOP, GRIP_RAKE, 0.094, 0.0165),
          rk_pt(GRIP_TOP, GRIP_RAKE, 0.094, -0.0195), rk_pt(GRIP_TOP, GRIP_RAKE, 0.030, -0.0180)]
    b.profile('grip_panel', _fillet(gp, 0.005, 3), 0.0350, mat='rubber', round=0.0030, bevel=0.0)
    ribs = []
    for i in range(7):
        y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.036 + i * 0.0086, -0.0010)
        ribs.append(((0.0366, 0.0290, 0.0022), (0, y, z), (-GRIP_RAKE, 0, 0)))
    _boxes(b, 'grip_ribs', ribs, mat='rubber')
    fr = []
    for i in range(4):
        y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.060 + i * 0.0100, 0.0250)
        fr.append(((0.024, 0.0030, 0.0030), (0, y, z), (-GRIP_RAKE, 0, 0)))
    b.cut(grip, _boxes(b, 'g_front', fr))
    y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.1125, 0.0)
    b.tube('lanyard', 0.0075, 0.0050, 0.0040, (0, y - 0.004, z - 0.004), axis='X', mat='metal', segs=20, bevel=0)
    for s in (1, -1):
        y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.020, 0.0)
        b.screw('gs%d' % s, (s * 0.0153, y, z), axis='X' if s > 0 else '-X', r=0.0024, kind='hex')
    b.profile('tang', _fillet([(-0.240, -0.022), (-0.196, -0.022), (-0.203, -0.052), (-0.211, -0.050), (-0.218, -0.036),
                               (-0.228, -0.028)], [0.002, 0, 0, 0.003, 0.010, 0.006], 4), 0.0260, round=0.0045,
              bevel=0.0006)

    # ================= trigger housing, guard and the long two-finger trigger
    b.box('trig_house', (0.030, 0.074, 0.012), (0, -0.129, -0.0290), bevel=0.0018)
    g_out = [(-0.091, -0.030), (-0.091, -0.072), (-0.106, -0.089), (-0.150, -0.089), (-0.1645, -0.079),
             (-0.1645, -0.030)]
    guard = b.profile('guard', _fillet(g_out, [0, 0.004, 0.008, 0.006, 0.004, 0]), 0.0130, round=0.0028, bevel=0.0007)
    _prof_cut(b, guard, [(-0.099, -0.026), (-0.099, -0.069), (-0.110, -0.083), (-0.148, -0.083), (-0.157, -0.076),
                         (-0.157, -0.026)], 0.03, r=0.004)
    trig = [(-0.1180, -0.0330), (-0.1290, -0.0330), (-0.1320, -0.0480), (-0.1300, -0.0640), (-0.1240, -0.0760),
            (-0.1185, -0.0780), (-0.1215, -0.0680), (-0.1235, -0.0520), (-0.1205, -0.0380)]
    b.profile('trigger', _fillet(trig, 0.0014, 2), 0.0080, mat='metal', round=0.0014, bevel=0.0004)
    for s in (1, -1):
        b.cyl('tpin%d' % s, 0.0022, 0.0012, (s * 0.0153, -0.124, -0.0290), axis='X', mat='bare', segs=10, bevel=0)
        # trigger-lock crossbolt
        b.cyl('lock%d' % s, 0.0040, 0.0030, (s * 0.0160, -0.146, -0.0290), axis='X', mat='accent' if s > 0 else 'metal',
              segs=12, bevel=0)

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['flamer'], default='flamer_lance_std', label='Lance')
    b.socket('handguard', (0, HG_Y, 0), slot='handguard', tags=['flamer'], default='flamer_hg_vert', label='Forward Grip')
    b.socket('magazine', TANK_SOCK, slot='magazine', tags=['flamer'], default='flamer_tank_twin', label='Fuel Tank')
    b.socket('stock', STOCK_SOCK, slot='stock', tags=['flamer'], default='flamer_stock_tube')
    b.socket('optic', (0, -0.155, RAIL_TOP), slot='optic', tags=['pic'], default='opt_irons')
    b.fx('eject', (0.026, -0.112, 0.037))
    b.fx('sight', (0, -0.200, RAIL_TOP + 0.014))
    y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.058, 0.0)
    b.fx('hand_r', (0, y, z), rot=(-GRIP_RAKE, 0, 0))


# ============================================================================ lances
def _lance_base(b, pipe_end, line_end, line_z=0.0135):
    """Union nut, grip jacket, pilot valve block, the lance pipe to `pipe_end` and the pilot line to `line_end`."""
    b.cyl('union', 0.0200, 0.0150, (0, 0.0075, 0), mat='brass', segs=6, bevel=0.0012)
    b.lathe('jacket', [(0.0140, 0.0172), (0.0200, 0.0172), (0.0215, JACKET_R), (0.0560, JACKET_R), (0.0570, 0.0148),
                       (0.0590, 0.0148), (0.0600, JACKET_R), (0.1500, JACKET_R), (0.1510, 0.0148), (0.1530, 0.0148),
                       (0.1540, JACKET_R), (JACKET_END - 0.002, JACKET_R), (JACKET_END, 0.0140)], mat='metal', segs=36)
    b.lathe('j_stop', [(JACKET_END - 0.001, 0.0140), (JACKET_END, 0.0185), (JACKET_END + 0.008, 0.0185),
                       (JACKET_END + 0.012, 0.0120), (JACKET_END + 0.030, 0.0120), (JACKET_END + 0.033, 0.0090)],
            mat='bare', segs=36)
    b.cyl('pipe', 0.0090, pipe_end - JACKET_END - 0.030, (0, (pipe_end + JACKET_END + 0.030) / 2, 0), mat='metal',
          segs=28, bevel=0)
    # pilot valve block on top with a red needle-valve knob
    b.box('pv_block', (0.016, 0.018, 0.012), (0, JACKET_END + 0.020, 0.0150), mat='primary', bevel=0.0014)
    b.cyl('pv_stem', 0.0030, 0.010, (0.0110, JACKET_END + 0.020, 0.0160), axis='X', mat='bare', segs=10, bevel=0)
    kn = b.cyl('pv_knob', 0.0068, 0.0060, (0.0170, JACKET_END + 0.020, 0.0160), axis='X', mat='lacquer', segs=24,
               bevel=0.0008)
    b.cut(kn, _boxes(b, 'pv_kn', [((0.008, 0.0020, 0.0020), (0.0170, JACKET_END + 0.020 + 0.0072 * math.cos(math.radians(a)),
                                                           0.0160 + 0.0072 * math.sin(math.radians(a))), (a, 0, 0))
                                  for a in range(0, 360, 45)]))
    _cyls(b, 'pv_out', [(0.0040, 0.006, (0, JACKET_END + 0.031, line_z))], axis='Y', mat='brass', segs=6)
    y0 = JACKET_END + 0.033
    sweep(b, 'pilot', [(0, y0, line_z), (0, line_end, line_z)], 0.0022, mat='copper', segs=10)
    n = max(1, int((line_end - y0 - 0.03) / 0.085))
    clips = [(0.0128, 0.006, (0, y0 + 0.030 + k * 0.085, 0.0035)) for k in range(n + 1) if y0 + 0.030 + k * 0.085 < line_end - 0.02]
    if clips:
        # oval P-clips tying the pilot line to the pipe
        for k, (r, ln, loc) in enumerate(clips):
            b.loft('clip%d' % k, [S(loc[1] - ln / 2, 0.0200, 0.0285, 0.0098, 0.0038), S(loc[1] + ln / 2, 0.0200, 0.0285, 0.0098, 0.0038)],
                   mat='bare', segs=5, interp=0)


def _pilot_tip(b, y, z, flame=0.016, r=0.0038):
    """Brass pilot jet ending at y with the standing pilot flame ahead of it."""
    b.lathe('jet', [(y - 0.014, 0.0030), (y - 0.012, 0.0042), (y - 0.004, 0.0042), (y - 0.002, 0.0032), (y, 0.0026)],
            loc=(0, 0, z), mat='brass', segs=14)
    b.lathe('flame', [(y + 0.0005, 0.0012), (y + flame * 0.22, r), (y + flame * 0.5, r * 0.82), (y + flame * 0.8, r * 0.40),
                      (y + flame, 0.0004)], loc=(0, 0, z), mat='emit', segs=12)
    # spark electrode beside the jet
    sweep(b, 'spark', [(0.0060, y - 0.016, z + 0.001), (0.0062, y - 0.002, z + 0.001), (0.0040, y + 0.003, z + 0.0005)], 0.0010,
          mat='bare', segs=6)
    b.cyl('spark_ins', 0.0022, 0.010, (0.0060, y - 0.012, z + 0.001), axis='Y', mat='mark', segs=10, bevel=0)


@part(id="flamer_lance_short", name="FT-9 Fan-Spray Stub Lance", slot="barrel", fits=["flamer"],
      mods=dict(range=-0.28, spread=0.35, damage=0.10, mobility=0.05, adsTime=-0.08, velocity=-0.10),
      desc="Short lance ending in a wide bell nozzle that throws a broad, hot fan of fuel over a much shorter reach.")
def flamer_lance_short(b):
    L = 0.310
    _lance_base(b, 0.262, 0.250)
    bell = b.lathe('bell', [(0.2500, 0.0100), (0.2530, 0.0125), (0.2640, 0.0125), (0.2670, 0.0150), (0.2730, 0.0150),
                            (0.2760, 0.0165), (0.2880, 0.0250), (0.3040, 0.0325), (0.3080, 0.0335), (L, 0.0335)],
                   mat='metal', segs=40)
    b.cut(bell, b.lathe('bell_in', [(0.2740, 0.0040), (0.2800, 0.0120), (0.2900, 0.0215), (0.3050, 0.0300),
                                    (L + 0.002, 0.0310)], segs=32))
    b.lathe('lip', [(L - 0.0045, 0.0338), (L - 0.0035, 0.0350), (L - 0.0005, 0.0350), (L + 0.0005, 0.0338),
                    (L + 0.0005, 0.0312), (L - 0.0045, 0.0312)], mat='bare', segs=40)
    # spreader cone and jet ring inside the bell
    b.lathe('spreader', [(0.2780, 0.0030), (0.2900, 0.0090), (0.2925, 0.0090), (0.2940, 0.0050)], mat='bare', segs=20)
    _cyls(b, 'bell_bolts', [(0.0020, 0.0030, (0.0158 * math.cos(math.radians(a)), 0.2700, 0.0158 * math.sin(math.radians(a))),
                             (0, 90 - a, 0)) for a in range(0, 360, 60)], axis='X', mat='bare', segs=6)
    # pilot line climbs over the bell
    sweep(b, 'pilot_up', spline([(0, 0.2495, 0.0135), (0, 0.2620, 0.0150), (0, 0.2760, 0.0215), (0, 0.2900, 0.0320),
                                 (0, 0.3000, 0.0385), (0, 0.3080, 0.0400)], 5), 0.0022, mat='copper', segs=10)
    b.box('pilot_brk', (0.006, 0.008, 0.008), (0, 0.3040, 0.0365), mat='metal', bevel=0.0008)
    _pilot_tip(b, L + 0.012, 0.0400)
    b.fx('muzzle', (0, L, 0))


@part(id="flamer_lance_std", name="FT-9 Service Lance", slot="barrel", fits=["flamer"], mods={},
      desc="Standard 450 mm lance: a steel pipe with a stepped jet nozzle and the pilot igniter inside a vented shroud.")
def flamer_lance_std(b):
    L = 0.450
    _lance_base(b, 0.388, 0.424)
    nz = b.lathe('nozzle', [(0.3800, 0.0105), (0.3840, 0.0132), (0.3980, 0.0132), (0.4020, 0.0108), (0.4280, 0.0095),
                            (0.4360, 0.0078), (0.4400, 0.0078)], mat='bare', segs=28)
    b.cut(nz, b.lathe('nz_bore', [(0.4200, 0.0040), (0.4380, 0.0040), (0.4410, 0.0052)], segs=16))
    b.cut(nz, _boxes(b, 'nz_flats', [((0.006, 0.010, 0.004), (0.0135 * math.sin(math.radians(a)), 0.3910,
                                                            0.0135 * math.cos(math.radians(a))), (0, a, 0))
                                     for a in range(0, 360, 60)]))
    sh = b.tube('shroud', 0.0260, 0.0236, 0.060, (0, 0.420, 0), mat='metal', segs=40, bevel=0.0005)
    cuts = []
    for a in range(0, 360, 45):
        ra = math.radians(a)
        cuts.append((0.026, 0.0062, 0.010, (0.0248 * math.sin(ra), 0.4240, 0.0248 * math.cos(ra)), 'Y', 'Z', (0, a, 0)))
    b.cut(sh, _slots(b, 'sh_vents', cuts))
    b.lathe('sh_lip', [(L - 0.0050, 0.0262), (L - 0.0040, 0.0274), (L - 0.0005, 0.0274), (L + 0.0005, 0.0262),
                       (L + 0.0005, 0.0238), (L - 0.0050, 0.0238)], mat='bare', segs=40)
    # rear spider that carries the shroud on the nozzle
    sp = b.tube('spider', 0.0262, 0.0128, 0.0050, (0, 0.3925, 0), mat='metal', segs=40, bevel=0.0004)
    b.cut(sp, _cyls(b, 'sp_holes', [(0.0042, 0.012, (0.0188 * math.sin(math.radians(a)), 0.3925, 0.0188 * math.cos(math.radians(a))))
                                    for a in range(30, 360, 60)], axis='Y', segs=12))
    b.lathe('sh_rear', [(0.3890, 0.0240), (0.3900, 0.0272), (0.3960, 0.0272), (0.3970, 0.0260)], mat='bare', segs=40)
    _pilot_tip(b, 0.4300, 0.0135, flame=0.017, r=0.0042)
    for a in (90, 270):
        ra = math.radians(a)
        b.screw('sh_scr%d' % a, (0.0270 * math.sin(ra), 0.3930, 0.0), axis='X' if a == 90 else '-X', r=0.0022, kind='hex')
    b.fx('muzzle', (0, L, 0))


@part(id="flamer_lance_long", name="FT-9 Reach Lance", slot="barrel", fits=["flamer"],
      mods=dict(range=0.26, velocity=0.14, spread=-0.22, mobility=-0.07, adsTime=0.12),
      desc="Long lance with a narrow rod-jet nozzle and a perforated heat shield: more reach and a tighter stream, "
           "clumsy in close quarters.")
def flamer_lance_long(b):
    L = 0.610
    _lance_base(b, 0.552, 0.596)
    y0, y1 = 0.262, 0.512
    sh = b.tube('shield', 0.0225, 0.0207, y1 - y0, (0, (y0 + y1) / 2, 0), mat='primary', segs=36, bevel=0)
    holes = []
    for k in range(11):
        y = y0 + 0.020 + k * 0.021
        for j in range(6):
            a = math.radians(j * 60 + (30 if k % 2 else 0))
            holes.append((0.0048, 0.008, (0.0216 * math.sin(a), y, 0.0216 * math.cos(a)), (0, math.degrees(a), 0)))
    b.cut(sh, _cyls(b, 'sh_holes', holes, axis='Z', segs=8))
    for k, y in enumerate((y0 + 0.004, (y0 + y1) / 2, y1 - 0.004)):
        b.lathe('stand%d' % k, [(y - 0.0045, 0.0100), (y - 0.0035, 0.0238), (y + 0.0035, 0.0238), (y + 0.0045, 0.0100)],
                mat='bare', segs=40)
    nz = b.lathe('nozzle', [(0.5440, 0.0105), (0.5480, 0.0130), (0.5600, 0.0130), (0.5640, 0.0105), (0.5960, 0.0078),
                            (0.6000, 0.0078), (0.6030, 0.0095), (L, 0.0095)], mat='bare', segs=28)
    b.cut(nz, b.lathe('nz_bore', [(0.5800, 0.0034), (0.6040, 0.0034), (L + 0.001, 0.0062)], segs=16))
    b.cut(nz, _boxes(b, 'nz_flats', [((0.006, 0.009, 0.004), (0.0133 * math.sin(math.radians(a)), 0.5540,
                                                            0.0133 * math.cos(math.radians(a))), (0, a, 0))
                                     for a in range(0, 360, 60)]))
    # wind guard over the pilot jet
    wg = b.tube('wind_guard', 0.0082, 0.0066, 0.022, (0, 0.6020, 0.0150), mat='metal', segs=20, bevel=0.0003)
    b.cut(wg, _slots(b, 'wg_slot', [(0.012, 0.0040, 0.03, (0, 0.6020, 0.0150), 'Y', 'X')]))
    b.box('wg_foot', (0.006, 0.010, 0.006), (0, 0.5990, 0.0085), mat='metal', bevel=0.0008)
    _pilot_tip(b, 0.6020, 0.0150, flame=0.015, r=0.0036)
    b.fx('muzzle', (0, L, 0))


# ============================================================================ forward grips (handguard slot)
# handguard space: origin on the lance axis 30 mm ahead of the valve body; the jacket spans y [-0.010, 0.170]
@part(id="flamer_hg_vert", name="FT-9 Post Grip with Heat Shield", slot="handguard", fits=["flamer"],
      mods=dict(spread=-0.10, recoil=-0.06, adsTime=0.05, mobility=-0.03),
      desc="Vertical post grip clamped to the lance jacket behind a dished steel plate that keeps radiant heat off "
           "the support hand.")
def flamer_hg_vert(b):
    cl = b.loft('clamp', [S(0.036, 0.040, 0.046, 0.018, -0.003, rb=0.008), S(0.040, 0.046, 0.058, 0.020, -0.007, rb=0.008),
                          S(0.096, 0.046, 0.058, 0.020, -0.007, rb=0.008), S(0.100, 0.040, 0.046, 0.018, -0.003, rb=0.008)],
                bevel=0.0007, segs=6, interp=1)
    b.cut(cl, b.cyl('bore', 0.0160, 0.09, (0, 0.068, 0), segs=40, bevel=0))
    b.cut(cl, b.box('split', (0.0024, 0.09, 0.014), (0, 0.068, 0.0190), bevel=0))
    for y in (0.050, 0.086):
        b.cyl('cl_bolt', 0.0030, 0.050, (0, y, -0.0250), axis='X', mat='bare', segs=10, bevel=0)
        for s in (1, -1):
            b.screw('cl_scr%d' % s, (s * 0.0228, y, -0.0250), axis='X' if s > 0 else '-X', r=0.0036, height=0.0024,
                    kind='hex')
    top = (0.068, -0.034)
    GS = [(-0.004, 0.0190, -0.0190, 0.0300, 0.0110, 0.0110),
          (0.010, 0.0172, -0.0176, 0.0292, 0.0110, 0.0110),
          (0.026, 0.0150, -0.0172, 0.0286, 0.0105, 0.0110),
          (0.040, 0.0182, -0.0174, 0.0292, 0.0110, 0.0110),
          (0.054, 0.0150, -0.0176, 0.0294, 0.0105, 0.0110),
          (0.068, 0.0180, -0.0178, 0.0296, 0.0110, 0.0110),
          (0.082, 0.0152, -0.0180, 0.0296, 0.0105, 0.0110),
          (0.094, 0.0186, -0.0186, 0.0300, 0.0110, 0.0110)]
    raked(b, 'vgrip', top, 0.0, GS, mat='secondary', interp=2)
    raked(b, 'vg_cap', top, 0.0, [(0.0920, 0.0196, -0.0196, 0.0316, 0.0120, 0.0120),
                                  (0.0985, 0.0208, -0.0208, 0.0330, 0.0125, 0.0125),
                                  (0.1020, 0.0190, -0.0190, 0.0306, 0.0115, 0.0115)], mat='metal', interp=1, bevel=0.0005)
    _boxes(b, 'vg_ribs', [((0.0312, 0.0240, 0.0020), (0, top[0] - 0.002, top[1] - 0.030 - i * 0.0075)) for i in range(7)],
           mat='rubber', bevel=0.0004)
    # dished heat-shield plate ahead of the hand
    pz = -0.046
    pl = b.loft('plate', [S(0.1200, 0.084, 0.122, 0.024, pz), S(0.1235, 0.094, 0.134, 0.027, pz),
                          S(0.1260, 0.098, 0.138, 0.028, pz), S(0.1275, 0.098, 0.138, 0.028, pz)],
                mat='metal', bevel=0.0005, segs=6, interp=1)
    b.cut(pl, b.loft('dish', [S(0.1180, 0.078, 0.116, 0.022, pz), S(0.1225, 0.088, 0.128, 0.025, pz),
                              S(0.1255, 0.092, 0.132, 0.026, pz)], segs=6, interp=0))
    b.cut(pl, b.cyl('pl_bore', 0.0162, 0.03, (0, 0.124, 0), segs=32, bevel=0))
    b.cut(pl, _slots(b, 'louvres', [(0.060 - abs(i - 2) * 0.006, 0.0050, 0.02, (0, 0.126, -0.052 - i * 0.0115), 'X', 'Y')
                                    for i in range(5)]))
    b.lathe('pl_hub', [(0.1150, 0.0180), (0.1170, 0.0215), (0.1290, 0.0215), (0.1310, 0.0180)], mat='bare', segs=36)
    hub = b.objs[-1]
    b.cut(hub, b.cyl('hub_bore', 0.0160, 0.03, (0, 0.123, 0), segs=36, bevel=0))
    b.loft('pl_edge', [S(0.1268, 0.101, 0.141, 0.0295, pz), S(0.1284, 0.101, 0.141, 0.0295, pz)], mat='bare', segs=6, interp=0)
    edge = b.objs[-1]
    b.cut(edge, b.loft('edge_in', [S(0.1250, 0.0935, 0.1335, 0.0260, pz), S(0.1300, 0.0935, 0.1335, 0.0260, pz)], segs=6,
                       interp=0))
    # pressed stiffening ribs either side of the louvres
    _slots(b, 'pl_ribs', [(0.070, 0.0050, 0.0030, (s * 0.0400, 0.1215, -0.070), 'Z', 'Y') for s in (1, -1)], mat='metal',
           bevel=0.0006, segs=4)
    for s in (1, -1):
        b.cyl('pl_rod%d' % s, 0.0032, 0.030, (s * 0.0150, 0.1110, -0.0180), axis='Y', mat='bare', segs=10, bevel=0)
        b.screw('pl_scr%d' % s, (s * 0.0150, 0.1275, -0.0180), axis='Y', r=0.0032, kind='hex')
        b.screw('pl_low%d' % s, (s * 0.0330, 0.1275, -0.0960), axis='Y', r=0.0026, kind='slot')
    # lower stay from the grip cap to the plate
    sweep(b, 'stay', [(0, 0.084, -0.128), (0, 0.105, -0.112), (0, 0.1245, -0.100)], 0.0030, mat='bare', segs=8)
    b.fx('hand_l', (0, top[0], top[1] - 0.046))


@part(id="flamer_hg_sleeve", name="FT-9 Insulated Grip Sleeve", slot="handguard", fits=["flamer"],
      mods=dict(mobility=0.03, adsTime=-0.04, spread=0.07, recoil=0.05),
      desc="Ribbed insulating sleeve wrapped round the lance jacket with a hand-stop flange at the hot end: light and "
           "quick, less leverage on the lance.")
def flamer_hg_sleeve(b):
    R = 0.0270
    sl = b.loft('sleeve', [S(0.006, 0.044, 0.044, 0.022), S(0.012, 2 * R, 2 * R, R), S(0.150, 2 * R, 2 * R, R),
                           S(0.158, 0.046, 0.046, 0.023)], mat='secondary', segs=9, interp=1)
    b.cut(sl, b.cyl('bore', 0.0160, 0.17, (0, 0.082, 0), segs=40, bevel=0))
    for k in range(9):
        y = 0.036 + k * 0.0115
        b.cut(sl, b.tube('gr', 0.040, R - 0.0016, 0.0042, (0, y, 0), segs=36, bevel=0))
    # stitched seam along the top and lacing bosses
    b.box('seam', (0.0050, 0.126, 0.0020), (0, 0.082, R - 0.0002), mat='rubber', bevel=0.0006)
    _cyls(b, 'eyelets', [(0.0020, 0.0016, (s * 0.0052, 0.0305 + k * 0.0115, R - 0.0012)) for s in (1, -1) for k in range(10)],
          axis='Z', mat='bare', segs=8)
    for k, y in enumerate((0.020, 0.143)):
        b.tube('band%d' % k, R + 0.0014, R - 0.002, 0.0090, (0, y, 0), mat='bare', segs=40, bevel=0.0003)
        b.box('band_lug%d' % k, (0.010, 0.0090, 0.0070), (0.0, y, -R - 0.0030), mat='metal', bevel=0.0010)
        b.screw('band_scr%d' % k, (0.0050, y, -R - 0.0030), axis='X', r=0.0026, kind='slot')
    # end collars hugging the jacket
    b.tube('rear_col', 0.0215, 0.0158, 0.0070, (0, 0.0040, 0), mat='metal', segs=36, bevel=0.0006)
    fl = b.lathe('flange', [(0.1570, 0.0200), (0.1590, 0.0240), (0.1620, 0.0400), (0.1650, 0.0415), (0.1670, 0.0400),
                            (0.1680, 0.0200)], mat='metal', segs=44)
    b.cut(fl, b.cyl('fl_bore', 0.0158, 0.03, (0, 0.162, 0), segs=36, bevel=0))
    b.cut(fl, _cyls(b, 'fl_holes', [(0.0045, 0.03, (0.0310 * math.sin(math.radians(a)), 0.162, 0.0310 * math.cos(math.radians(a))))
                                    for a in range(0, 360, 45)], axis='Y', segs=12))
    b.fx('hand_l', (0, 0.082, -R))


# ============================================================================ tank assemblies (magazine slot)
def _yoke(b, spine_end=-0.250):
    """Hanger yoke that latches under the manifold and the spine the tanks hang from."""
    yk = b.loft('yoke', [S(-0.0125, 0.030, 0.014, 0.004, -0.0080), S(-0.0095, 0.034, 0.016, 0.004, -0.0080),
                         S(0.0075, 0.034, 0.016, 0.004, -0.0080), S(0.0105, 0.030, 0.014, 0.004, -0.0080)],
                bevel=0.0006, segs=3, interp=0)
    for s in (1, -1):
        b.screw('yk%d' % s, (s * 0.0170, -0.001, -0.0080), axis='X' if s > 0 else '-X', r=0.0026, kind='hex')
    sp = b.box('spine', (0.018, -spine_end, 0.011), (0, spine_end / 2, -0.0105), mat='metal', bevel=0.0012)
    n = int((-spine_end - 0.04) / 0.034)
    b.cut(sp, _slots(b, 'sp_slots', [(0.022, 0.0050, 0.03, (0, -0.034 - k * 0.034, -0.0105), 'Y', 'X') for k in range(n)]))
    return yk


def _valve(b, name, x, z, y0=-0.050, y1=-0.020):
    """Brass outlet valve on a tank's front dome: hex body y0..y0+0.016, hose tail to y1."""
    _cyls(b, name + '_hex', [(0.0092, 0.016, (x, y0 + 0.008, z))], axis='Y', mat='brass', segs=6, bevel=0.0006)
    b.cyl(name + '_tail', 0.0060, y1 - y0 - 0.014, (x, (y0 + 0.014 + y1) / 2, z), axis='Y', mat='brass', segs=14, bevel=0)


def _placard(b, name, x, y, z, text=None, sx=1, w=0.052, h=0.016, size=0.0062):
    b.box(name, (0.0012, w, h), (x, y, z), mat='secondary', bevel=0)
    _boxes(b, name + '_bar', [((0.0006, 0.004, h - 0.004), (x + sx * 0.0007, y - sx * (w / 2 - 0.005), z))], mat='accent')
    if text:
        b.text(name + '_t', text, size, (x + sx * 0.0007, y + sx * 0.004, z), side='right' if sx > 0 else 'left')


@part(id="flamer_tank_twin", name="FT-9 Twin 150 Tank Set", slot="magazine", fits=["flamer"], mods={},
      props=dict(magSize=150, reloadTime=4.2, visibleRounds=0),
      desc="Two slim fuel tanks side by side with a small propellant bottle in the valley between them: about ten "
           "seconds of fire, and the quicker of the two sets to swap.")
def flamer_tank_twin(b):
    R, TX, TZ = 0.0340, 0.0360, -0.0530
    Y1, Y0 = -0.045, -0.285
    _yoke(b)
    for s in (1, -1):
        _tank(b, 'tank%d' % s, R, Y0, Y1, s * TX, TZ)
        _valve(b, 'ov%d' % s, s * TX, TZ)
        _hose(b, 'hose%d' % s, [(s * FIT_X, FIT_Y, -0.0100), (s * FIT_X, FIT_Y + 0.0005, -0.0290), (s * 0.0190, 0.0210, -0.0440),
                                (s * 0.0290, 0.0080, -0.0510), (s * TX, -0.0080, TZ), (s * TX, -0.0230, TZ)])
        for y in (-0.090, -0.245):
            b.tube('band%d' % s, R + 0.0014, R - 0.001, 0.012, (s * TX, y, TZ), mat='metal', segs=44, bevel=0)
            b.box('band_lug%d' % s, (0.007, 0.012, 0.008), (s * (TX + R + 0.0030), y, TZ - 0.012), mat='metal', bevel=0.0010)
            b.screw('band_scr%d' % s, (s * (TX + R + 0.0030), y, TZ - 0.008), axis='Z', r=0.0024, kind='slot')
        # filler cap on the rear dome
        b.cyl('fill%d' % s, 0.0110, 0.010, (s * TX, Y0 - 0.003, TZ), mat='brass', segs=12, bevel=0.0010)
        b.cyl('fill_neck%d' % s, 0.0080, 0.006, (s * TX, Y0 + 0.002, TZ), mat='bare', segs=14, bevel=0)
    for y in (-0.090, -0.245):
        b.box('saddle', (0.088, 0.014, 0.010), (0, y, -0.0190), mat='metal', bevel=0.0012)
    # balance pipe and T-piece between the outlet valves
    b.cyl('balance', 0.0032, 2 * TX, (0, -0.0300, TZ), axis='X', mat='bare', segs=10, bevel=0)
    b.box('tee', (0.013, 0.012, 0.013), (0, -0.0300, TZ), mat='brass', bevel=0.0012)
    # propellant bottle in the lower valley
    BR = 0.0160
    BZ = TZ - math.sqrt((R + BR) ** 2 - TX ** 2)
    d = BR * 0.55
    b.lathe('bottle', [(-0.235, 0.004), (-0.235 + d * 0.3, BR * 0.72), (-0.235 + d, BR), (-0.098, BR), (-0.090, BR * 0.86),
                       (-0.084, 0.0070), (-0.076, 0.0070)], loc=(0, 0, BZ), mat='lacquer', segs=28)
    _cyls(b, 'bv_hex', [(0.0080, 0.014, (0, -0.070, BZ))], axis='Y', mat='brass', segs=6, bevel=0.0006)
    b.cyl('bv_wheel', 0.0085, 0.0045, (0, -0.070, BZ - 0.0105), axis='Z', mat='secondary', segs=10, bevel=0.0008)
    b.cyl('bv_stem', 0.0024, 0.006, (0, -0.070, BZ - 0.0070), axis='Z', mat='bare', segs=8, bevel=0)
    sweep(b, 'prop_line', spline([(0, -0.0630, BZ), (0, -0.0480, BZ), (0, -0.0360, BZ + 0.0080), (0, -0.0310, BZ + 0.0200),
                                  (0, -0.0300, TZ - 0.0050)], 5), 0.0022, mat='copper', segs=10)
    b.tube('b_band', BR + 0.0012, BR - 0.001, 0.008, (0, -0.150, BZ), mat='metal', segs=28, bevel=0)
    # tank pressure gauge on the right outlet valve
    b.cyl('g_stem', 0.0035, 0.016, (TX, -0.0380, TZ + 0.0150), axis='Z', mat='brass', segs=10, bevel=0)
    _gauge(b, 'tg', (TX + 0.0085, -0.0380, TZ + 0.0330), 0.0125, sx=1, depth=0.009, ang=20)
    _placard(b, 'plc_r', TX + R + 0.0002, -0.150, TZ, "FUEL 150", sx=1)
    _placard(b, 'plc_l', -(TX + R + 0.0002), -0.150, TZ, None, sx=-1)


@part(id="flamer_tank_single", name="FT-9 Single 300 Tank with Bottle", slot="magazine", fits=["flamer"],
      mods=dict(mobility=-0.08, adsTime=0.10, recoil=-0.04),
      props=dict(magSize=300, reloadTime=5.6, visibleRounds=0),
      desc="One large fuel tank with a separate red propellant bottle strapped to its side: twice the burn time, "
           "heavy on the wrist and slow to change.")
def flamer_tank_single(b):
    R, TZ = 0.0440, -0.0620
    Y1, Y0 = -0.045, -0.300
    _yoke(b)
    _tank(b, 'tank', R, Y0, Y1, 0.0, TZ, segs=56)
    for y in (-0.095, -0.255):
        b.tube('band', R + 0.0015, R - 0.001, 0.014, (0, y, TZ), mat='metal', segs=56, bevel=0)
        b.box('saddle', (0.034, 0.016, 0.009), (0, y, -0.0180), mat='metal', bevel=0.0012)
        b.box('band_lug', (0.008, 0.014, 0.009), (-(R + 0.0035), y, TZ - 0.010), mat='metal', bevel=0.0010)
        b.screw('band_scr', (-(R + 0.0035), y, TZ - 0.0055), axis='Z', r=0.0026, kind='slot')
    VX = -FIT_X
    _valve(b, 'ov', VX, TZ, y0=-0.052)
    _hose(b, 'hose_f', [(VX, FIT_Y, -0.0100), (VX, FIT_Y + 0.0005, -0.0300), (VX, 0.0200, -0.0490), (VX, 0.0060, -0.0605),
                        (VX, -0.0080, TZ), (VX, -0.0230, TZ)])
    # filler cap, drain plug, lifting eye
    b.cyl('fill', 0.0130, 0.011, (0, Y0 - 0.003, TZ), mat='brass', segs=12, bevel=0.0010)
    b.cyl('fill_neck', 0.0095, 0.006, (0, Y0 + 0.002, TZ), mat='bare', segs=14, bevel=0)
    b.cyl('drain', 0.0060, 0.006, (0, -0.120, TZ - R - 0.0015), axis='Z', mat='brass', segs=6, bevel=0.0005)
    # propellant bottle on the right side
    BX, BZ, BR = R + 0.0185, -0.0560, 0.0180
    d = BR * 0.55
    b.lathe('bottle', [(-0.172, 0.004), (-0.172 + d * 0.3, BR * 0.72), (-0.172 + d, BR), (-0.076, BR), (-0.067, BR * 0.86),
                       (-0.061, 0.0080), (-0.052, 0.0080)], loc=(BX, 0, BZ), mat='lacquer', segs=32)
    _cyls(b, 'bv_hex', [(0.0090, 0.016, (BX, -0.045, BZ))], axis='Y', mat='brass', segs=6, bevel=0.0006)
    b.cyl('bv_wheel', 0.0100, 0.0050, (BX, -0.045, BZ - 0.0120), axis='Z', mat='secondary', segs=10, bevel=0.0008)
    b.cyl('bv_stem', 0.0026, 0.007, (BX, -0.045, BZ - 0.0080), axis='Z', mat='bare', segs=8, bevel=0)
    _hose(b, 'hose_p', [(FIT_X, FIT_Y, -0.0100), (FIT_X, FIT_Y + 0.0005, -0.0270), (0.0200, 0.0210, -0.0410),
                        (0.0420, 0.0080, -0.0520), (0.0580, -0.0080, BZ), (BX, -0.0200, BZ), (BX, -0.0340, BZ)], r=0.0045)
    for y in (-0.090, -0.150):
        b.tube('b_band', BR + 0.0013, BR - 0.001, 0.009, (BX, y, BZ), mat='metal', segs=32, bevel=0)
        b.box('b_brk', (0.012, 0.009, 0.022), (R + 0.0010, y, BZ), mat='metal', bevel=0.0010)
    # bottle gauge above its valve
    b.cyl('g_stem', 0.0035, 0.016, (BX, -0.045, BZ + 0.0140), axis='Z', mat='brass', segs=10, bevel=0)
    _gauge(b, 'bg', (BX + 0.0060, -0.045, BZ + 0.0340), 0.0140, sx=1, depth=0.009, ang=-30)
    # fuel level sight glass on the left
    b.box('sg_frame', (0.004, 0.090, 0.012), (-(R + 0.0010), -0.150, TZ + 0.004), mat='metal', bevel=0.0012)
    b.box('sg_glass', (0.0030, 0.078, 0.0055), (-(R + 0.0022), -0.150, TZ + 0.004), mat='window', bevel=0)
    b.box('sg_level', (0.0032, 0.050, 0.0045), (-(R + 0.0022), -0.164, TZ + 0.004), mat='accent', bevel=0)
    _placard(b, 'plc_r', R + 0.0002, -0.2285, TZ, "FUEL 300", sx=1, w=0.042, size=0.0050)
    _placard(b, 'plc_l', -(R + 0.0002), -0.060, TZ + 0.004, None, sx=-1, w=0.030)


# ============================================================================ stocks
# stock space: origin on the body's rear face 10 mm above the lance axis.  The tank spine runs under it at
# z [-0.076, -0.065]; tanks reach back to y = -0.26, so nothing may hang below z = -0.05 ahead of y = -0.27.
def _stock_base(b, mat='primary'):
    base = b.loft('base', [S(0.0, 0.040, 0.046, 0.012, -0.008), S(-0.005, 0.043, 0.049, 0.013, -0.008),
                           S(-0.016, 0.040, 0.044, 0.014, -0.006), S(-0.030, 0.032, 0.032, 0.016, -0.001)],
                  mat=mat, bevel=0.0008, segs=6, interp=2)
    for s in (1, -1):
        b.screw('bs%d' % s, (s * 0.0205, -0.0090, -0.0080), axis='X' if s > 0 else '-X', r=0.0026, kind='hex')
    return base


@part(id="flamer_stock_tube", name="FT-9 Tubular Shoulder Stock", slot="stock", fits=["flamer"], mods={},
      desc="Single steel tube with a braced butt plate and a rubber cheek sleeve; clears either tank set.")
def flamer_stock_tube(b):
    _stock_base(b)
    b.cyl('tube', 0.0130, 0.297, (0, -0.1715, 0), mat='metal', segs=28, bevel=0.0006)
    b.cyl('collar', 0.0178, 0.014, (0, -0.036, 0), mat='bare', segs=12, bevel=0.0012)
    b.tube('cheek', 0.0168, 0.0128, 0.086, (0, -0.247, 0), mat='rubber', segs=28, bevel=0.0012)
    _cyls(b, 'cheek_ribs', [(0.0174, 0.0030, (0, -0.215 - k * 0.0130, 0)) for k in range(6)], axis='Y', mat='rubber', segs=24)
    # brace from the tube down to the toe of the butt
    b.tube('br_clamp', 0.0172, 0.0128, 0.016, (0, -0.150, 0), mat='primary', segs=28, bevel=0.0008)
    b.box('br_lug', (0.014, 0.016, 0.012), (0, -0.152, -0.0180), bevel=0.0014)
    sweep(b, 'brace', [(0, -0.150, -0.0200), (0, -0.325, -0.0800)], 0.0075, mat='metal', segs=16)
    b.screw('br_scr', (0.0070, -0.152, -0.0180), axis='X', r=0.0026, kind='hex')
    butt = [(-0.3140, 0.0330), (-0.3350, 0.0370), (-0.3390, 0.0200), (-0.3350, -0.0400), (-0.3400, -0.0950), (-0.3240, -0.0970),
            (-0.3180, -0.0600), (-0.3160, -0.0200)]
    b.profile('butt', _fillet(butt, [0.004, 0.004, 0.006, 0.02, 0.004, 0.005, 0.02, 0.01], 3), 0.036, round=0.0060,
              bevel=0.0006)
    pad = [(-0.3340, 0.0385), (-0.3460, 0.0360), (-0.3490, 0.0100), (-0.3460, -0.0420), (-0.3520, -0.0940), (-0.3410, -0.0985),
           (-0.3350, -0.0400), (-0.3385, 0.0200)]
    p = b.profile('pad', _fillet(pad, [0.003, 0.005, 0.02, 0.02, 0.005, 0.003, 0.02, 0.006], 3), 0.038, mat='rubber',
                  round=0.0065, bevel=0.0)
    b.cut(p, _boxes(b, 'pad_gr', [((0.05, 0.0030, 0.0022), (0, -0.3500, 0.020 - i * 0.0125)) for i in range(9)]))
    for s in (1, -1):
        b.screw('bt%d' % s, (s * 0.0180, -0.3270, 0.0), axis='X' if s > 0 else '-X', r=0.0026, kind='torx')
    b.tube('sling', 0.0085, 0.0058, 0.0040, (0, -0.3230, 0.0440), axis='X', mat='metal', segs=20)


@part(id="flamer_stock_frame", name="FT-9 Skeleton Frame with Tank Cradle", slot="stock", fits=["flamer"],
      mods=dict(spread=-0.08, recoil=-0.06, mobility=-0.04, adsTime=0.05),
      desc="Pierced plate frame with a webbing cradle that hangs under it and takes the weight of the tanks onto the "
           "shoulder: steadier stream, more to swing.")
def flamer_stock_frame(b):
    _stock_base(b)
    fo = [(-0.020, 0.0180), (-0.2970, 0.0300), (-0.3330, 0.0300), (-0.3370, 0.0200), (-0.3370, -0.0880), (-0.3270, -0.0950),
          (-0.3110, -0.0950), (-0.3030, -0.0450), (-0.2790, -0.0220), (-0.020, -0.0180)]
    fr = b.profile('frame', _fillet(fo, [0, 0.01, 0.006, 0.004, 0.006, 0.004, 0.004, 0.012, 0.012, 0]), 0.016, round=0.0040,
                   bevel=0.0006)
    wins = []
    for k in range(5):
        y = -0.052 - k * 0.050
        wins.append((0.034, 0.016 + k * 0.0022, 0.03, (0, y, 0.0010 + k * 0.0010), 'Y', 'X'))
    b.cut(fr, _slots(b, 'wins', wins))
    _prof_cut(b, fr, [(-0.3100, 0.0180), (-0.3250, 0.0180), (-0.3260, -0.0760), (-0.3190, -0.0760), (-0.3140, -0.0400),
                      (-0.2990, -0.0080), (-0.2990, 0.0100)], 0.03, r=0.004)
    # top comb rail and a rubber cheek strip
    b.loft('comb', [S(-0.110, 0.020, 0.008, 0.004, 0.0260), S(-0.125, 0.026, 0.010, 0.005, 0.0290),
                    S(-0.2850, 0.026, 0.010, 0.005, 0.0330), S(-0.2970, 0.020, 0.008, 0.004, 0.0330)], mat='rubber', segs=4,
           interp=1)
    pad = [(-0.3360, 0.0320), (-0.3470, 0.0300), (-0.3500, 0.0100), (-0.3470, -0.0420), (-0.3500, -0.0860), (-0.3400, -0.0960),
           (-0.3360, -0.0880)]
    p = b.profile('pad', _fillet(pad, [0.003, 0.005, 0.02, 0.02, 0.005, 0.004, 0.003], 3), 0.030, mat='rubber',
                  round=0.0060, bevel=0.0)
    b.cut(p, _boxes(b, 'pad_gr', [((0.05, 0.0030, 0.0022), (0, -0.3505, 0.018 - i * 0.0125)) for i in range(8)]))
    for s in (1, -1):
        for (y, z) in ((-0.036, 0.0), (-0.3310, 0.022), (-0.3310, -0.082)):
            b.screw('fs%d' % s, (s * 0.0080, y, z), axis='X' if s > 0 else '-X', r=0.0024, kind='torx')
    # ---- tank cradle: hanger bracket + webbing loop round the tank set + buckle
    CY = -0.185
    HW, ZT, ZB, CR = 0.0745, -0.0240, -0.1727, 0.0260
    b.box('hanger', (0.050, 0.026, 0.007), (0, CY, -0.0215), mat='metal', bevel=0.0012)
    for s in (1, -1):
        b.screw('hg%d' % s, (s * 0.0170, CY, -0.0250), axis='-Z', r=0.0026, kind='hex')
    path = [(0.0, CY, ZT), (HW - CR, CY, ZT)]
    for (cx, cz, a0) in ((HW - CR, ZT - CR, 90), (HW - CR, ZB + CR, 0), (-(HW - CR), ZB + CR, -90), (-(HW - CR), ZT - CR, -180)):
        for k in range(1, 8):
            a = math.radians(a0 - 90.0 * k / 7)
            path.append((cx + CR * math.cos(a), CY, cz + CR * math.sin(a)))
    path.append((0.0, CY, ZT))
    dense = []
    for i in range(len(path) - 1):
        a, c = Vector(path[i]), Vector(path[i + 1])
        m = max(1, int((c - a).length / 0.012))
        dense += [tuple(a.lerp(c, k / m)) for k in range(m)]
    dense.append(path[-1])
    sweep(b, 'strap', dense, 0.0016, mat='secondary', segs=8, r2=0.0110, up=(0, 1, 0))
    for s in (1, -1):       # stitched edge beads
        sweep(b, 'strap_e%d' % s, [(p[0], p[1] + s * 0.0095, p[2]) for p in dense], 0.0021, mat='rubber', segs=6,
              r2=0.0012, up=(0, 1, 0))
    b.box('cr_pad', (0.060, 0.030, 0.0045), (0, CY, ZB + 0.0039), mat='rubber', bevel=0.0014)
    # ladder buckle and tail on the right
    b.box('buckle', (0.0045, 0.030, 0.022), (HW + 0.0030, CY, -0.070), mat='bare', bevel=0.0012)
    b.box('buckle_bar', (0.0050, 0.024, 0.0040), (HW + 0.0050, CY, -0.070), mat='metal', bevel=0.0008)
    b.box('tail', (0.0022, 0.020, 0.030), (HW + 0.0048, CY, -0.094), mat='secondary', bevel=0.0006)
    b.box('tail_tip', (0.0030, 0.021, 0.005), (HW + 0.0048, CY, -0.1100), mat='accent', bevel=0.0006)
    b.tube('sling', 0.0085, 0.0058, 0.0040, (0, -0.3210, 0.0400), axis='X', mat='metal', segs=20)
