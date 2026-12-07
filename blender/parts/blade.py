"""Modular melee platform (group `blade`): the Corvane MK4 hilt system (fictional).

One hilt takes different blades, guards and pommels. The weapon points along +Y like a gun.

Hilt layout (receiver space, origin = centre of the hilt's FRONT face, grip to -Y):
    neck      steel block  y [-0.012, 0]       16 mm wide (X), 27 mm tall (Z): guards slide over it
    ferrule   steel collar y [-0.030, -0.010]  ~27 x 34.5 mm, carries the markings and the lock screw
    grip      y [-L, -0.030]; L = 0.115 (blade_hilt) or 0.190 (blade_hilt_long); rear face 25.2 x 32.8 mm
Blade plane = YZ: thin in X, SPINE up (+Z), EDGE down (-Z). A knuckle bow therefore hangs on the -Z side.

Interfaces
    blade    origin = centre of the tang shoulder; everything at y >= 0
    guard    origin = same point; a plate y [-0.0097, -0.0003] with a 16.8 x 27.8 mm slot around the neck
    pommel   origin = centre of its front face on the grip's rear end; body to -Y
"""
import math
import bpy
import bmesh
from mathutils import Vector
import lib
from lib import part, _xf

NECK_W, NECK_H, NECK_L = 0.0160, 0.0270, 0.0120
GUARD_Y, GUARD_T = -0.0050, 0.0094
L_SHORT, L_LONG = 0.115, 0.190
REAR_W, REAR_H = 0.0252, 0.0328
TAGS = ["blade"]


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def _boxes(b, name, items, mat='metal', bevel=0.0, node=None):
    """Many boxes in ONE mesh. items = [(size, loc[, rot]), ...]."""
    bm = bmesh.new()
    for it in items:
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        vs = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.scale(bm, vec=Vector(it[0]), verts=vs)
        bmesh.ops.transform(bm, matrix=_xf(it[1], rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _cyls(b, name, items, mat='metal', segs=12, bevel=0.0, node=None):
    """Many cylinders in one mesh. items = [(r, length, loc, axis[, r2]), ...]; axis 'X' | 'Y' | 'Z'."""
    rots = {'X': (0, 90, 0), 'Y': (-90, 0, 0), 'Z': (0, 0, 0)}
    bm = bmesh.new()
    for it in items:
        r, ln, loc, ax = it[:4]
        r2 = it[4] if len(it) > 4 else r
        vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r2, depth=ln)['verts']
        bmesh.ops.transform(bm, matrix=_xf(loc, rots[ax]), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _slots(b, name, items, mat='metal', bevel=0.0, node=None, segs=6):
    """Many stadium slots in one mesh. item = (length, width, depth, loc[, rot]); local length along Y,
    width along Z, depth along X, then rotated by rot (degrees) and moved to loc."""
    bm = bmesh.new()
    for sl in items:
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


def _hatch(y0, y1, z0, z1, ang, spacing, x, width=0.0009, depth=0.0018):
    """Box items for parallel grooves at `ang` degrees from +Y, clipped to the rectangle, centred on plane x."""
    a = math.radians(ang)
    d = (math.cos(a), math.sin(a))
    p = (-math.sin(a), math.cos(a))
    c = ((y0 + y1) / 2, (z0 + z1) / 2)
    n = int(math.hypot(y1 - y0, z1 - z0) / spacing) + 2
    out = []
    for k in range(-n, n + 1):
        o = (c[0] + p[0] * k * spacing, c[1] + p[1] * k * spacing)
        t0, t1 = -1e9, 1e9
        ok = True
        for oc, dc, lo, hi in ((o[0], d[0], y0, y1), (o[1], d[1], z0, z1)):
            if abs(dc) < 1e-9:
                if oc < lo or oc > hi:
                    ok = False
                continue
            a0, a1 = (lo - oc) / dc, (hi - oc) / dc
            t0, t1 = max(t0, min(a0, a1)), min(t1, max(a0, a1))
        if not ok or t1 - t0 < 0.002:
            continue
        m = (t0 + t1) / 2
        out.append(((depth, t1 - t0, width), (x, o[0] + d[0] * m, o[1] + d[1] * m), (ang, 0, 0)))
    return out


def _cr(p0, p1, p2, p3, t):
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


def _curve(pts, n=6):
    """Catmull-Rom through 2D points, n samples per span."""
    P = [Vector(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        p1, p2 = P[i], P[i + 1]
        p0 = P[i - 1] if i > 0 else p1 - (p2 - p1)
        p3 = P[i + 2] if i + 2 < len(P) else p2 + (p2 - p1)
        for j in range(n):
            out.append(_cr(p0, p1, p2, p3, j / n))
    out.append(P[-1])
    return out


def _ribbon(pts, thick, n=6):
    """Closed (y, z) polygon: the curve through pts given constant thickness (or a list, one per key point)."""
    C = _curve(pts, n)
    if isinstance(thick, (int, float)):
        T = [thick] * len(C)
    else:
        T = [v.x for v in _curve([(t, 0.0) for t in thick], n)]
    L, R = [], []
    for i, c in enumerate(C):
        t = C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]
        t.normalize()
        nn = Vector((-t.y, t.x))
        L.append(tuple(c + nn * T[i] / 2))
        R.append(tuple(c - nn * T[i] / 2))
    return L + R[::-1]


def _cut(b, target, cutter):
    """Boolean difference like b.cut, but checked: the exact solver sometimes returns an (almost) empty mesh on
    these thin bodies, so fall back to the other solvers until the result keeps the target's size."""
    def size(me):
        xs = [v.co for v in me.vertices]
        if not xs:
            return 0.0
        return sum(max(c[i] for c in xs) - min(c[i] for c in xs) for i in range(3))
    s0, n0 = size(target.data), len(target.data.polygons)
    best = None
    for solver, use_self in (('EXACT', False), ('EXACT', True), ('MANIFOLD', False), ('FLOAT', False), ('FAST', False)):
        mod = target.modifiers.new('cut', 'BOOLEAN')
        try:
            mod.operation = 'DIFFERENCE'
            mod.object = cutter
            mod.solver = solver
            if use_self:
                mod.use_self = True
        except Exception:
            target.modifiers.clear()
            continue
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        new = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
        target.modifiers.clear()
        if len(new.polygons) >= n0 and size(new) > 0.9 * s0:
            best = new
            break
        bpy.data.meshes.remove(new)
    if best is None:
        print('!! ERROR %s: cut %s -= %s failed with every solver (left uncut)' % (b.id, target.name, cutter.name))
    else:
        old = target.data
        target.data = best
        bpy.data.meshes.remove(old)
        if len(target.data.materials) == 0:
            target.data.materials.append(lib._mat('primary'))
        if solver != 'EXACT' or use_self:
            print('cut %s %s -= %s used %s%s' % (b.id, target.name, cutter.name, solver, ' self' if use_self else ''))
    b.objs.remove(cutter)
    cm = cutter.data
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(cm)
    return target


# ---------------------------------------------------------------------------- blade builder
def K(T, B, th, bb=0.0, tb=0.0, n=4, ct=False, cb=False):
    """Blade key station. T / B = (y, z) of the top (spine) and bottom (edge) outline, th = thickness,
    bb / tb = width of the bottom / top edge bevel (0 = unsharpened), n = stations to the next key,
    ct / cb = the top / bottom outline has a hard corner here."""
    return dict(T=T, B=B, th=th, bb=bb, tb=tb, n=n, ct=ct, cb=cb)


def _stations(keys):
    out = []
    N = len(keys)
    for i in range(N - 1):
        k1, k2 = keys[i], keys[i + 1]
        for j in range(k1['n']):
            t = j / k1['n']
            st = {}
            for f, cf in (('T', 'ct'), ('B', 'cb')):
                p1, p2 = Vector(k1[f]), Vector(k2[f])
                p0 = Vector(keys[i - 1][f]) if (i > 0 and not k1[cf]) else p1 - (p2 - p1)
                p3 = Vector(keys[i + 2][f]) if (i + 2 < N and not k2[cf]) else p2 + (p2 - p1)
                st[f] = _cr(p0, p1, p2, p3, t)
            for f in ('th', 'bb', 'tb'):
                st[f] = k1[f] + (k2[f] - k1[f]) * t
            out.append(st)
    k = keys[-1]
    out.append(dict(T=Vector(k['T']), B=Vector(k['B']), th=k['th'], bb=k['bb'], tb=k['tb']))
    return out


def _skin(b, name, rings, mat, bevel):
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    m = len(rings[0])
    for a, c in zip(vr, vr[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((a[i], a[j], c[j], c[i]))
    bm.faces.new(vr[0])
    bm.faces.new(list(reversed(vr[-1])))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.dissolve_degenerate(bm, dist=2e-6, edges=bm.edges)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, None)


def _blade(b, keys, mat='primary', edge='bare', bevel=0.00022, step=0.00015, e=0.00006):
    """Blade from key stations: a coated core (spine to grind line) and separate bright edge wedges.
    Returns the core object (closed, so fullers and holes can be cut into it)."""
    st = _stations(keys)
    n = len(st)
    T = [s['T'] for s in st]
    B = [s['B'] for s in st]

    def normals(P, Q):
        out = []
        for i in range(n):
            t = P[min(n - 1, i + 1)] - P[max(0, i - 1)]
            if t.length < 1e-9:
                t = Vector((1, 0))
            t.normalize()
            nn = Vector((-t.y, t.x))
            d = Q[i] - P[i]
            if d.length < 1e-7:
                d = Q[max(0, i - 1)] - P[max(0, i - 1)]
            out.append(-nn if nn.dot(d) < 0 else nn)
        return out
    nb, nt = normals(B, T), normals(T, B)
    core, bw, tw = [], [], []
    bbs, tbs = [], []
    for i, s in enumerate(st):
        d = (T[i] - B[i]).length
        both = s['tb'] > 1e-6
        bb = min(s['bb'], (0.47 if both else 0.80) * d)
        tb = min(s['tb'], 0.47 * d)
        Bc, Tc = B[i] + nb[i] * bb, T[i] + nt[i] * tb
        hw = s['th'] / 2
        hs = max(hw - step, hw * 0.5)
        core.append([(-hw, Tc.x, Tc.y), (hw, Tc.x, Tc.y), (hw, Bc.x, Bc.y), (-hw, Bc.x, Bc.y)])
        bw.append([(-hs, Bc.x, Bc.y), (hs, Bc.x, Bc.y), (e, B[i].x, B[i].y), (-e, B[i].x, B[i].y)])
        tw.append([(hs, Tc.x, Tc.y), (-hs, Tc.x, Tc.y), (-e, T[i].x, T[i].y), (e, T[i].x, T[i].y)])
        bbs.append(bb)
        tbs.append(tb)
    c = _skin(b, 'core', core, mat, bevel)
    for nm, rings, ws in (('edge', bw, bbs), ('swedge', tw, tbs)):
        i = 0
        run = 0
        while i < n - 1:
            if max(ws[i], ws[i + 1]) > 1e-6:
                j = i
                while j < n - 1 and max(ws[j], ws[j + 1]) > 1e-6:
                    j += 1
                _skin(b, '%s%d' % (nm, run), rings[i:j + 1], edge, 0.0)
                run += 1
                i = j
            else:
                i += 1
    return c


def _shoulder(b, h, z=0.0):
    """Steel tang shoulder every blade carries at its base: seats on the hilt neck / guard face."""
    b.loft('shoulder', [S(0.0, 0.0164, h + 0.0034, 0.003, z), S(0.0042, 0.0156, h + 0.0030, 0.003, z),
                        S(0.0080, 0.0088, h + 0.0014, 0.002, z)], mat='metal', interp=1, bevel=0.0)
    b.box('shoulder_band', (0.0170, 0.0012, h + 0.0040), (0, 0.0022, z), mat='bare', bevel=0.0004)


# ============================================================================ hilts
def _hilt_front(b, right, left, w=0.0272, h=0.0346):
    """Neck, ferrule, lock screw and markings shared by both hilts."""
    b.box('neck', (NECK_W, NECK_L, NECK_H), (0, -NECK_L / 2, 0), mat='metal', bevel=0.0008)
    b.box('neck_face', (NECK_W - 0.004, 0.0008, NECK_H - 0.004), (0, 0.0, 0), mat='bare', bevel=0.0002)
    b.loft('ferrule', [S(-0.0300, w - 0.0012, h - 0.0020, 0.0075), S(-0.0262, w, h - 0.0006, 0.0075),
                       S(-0.0140, w, h, 0.0075, -0.0004), S(-0.0100, w - 0.0006, h + 0.0014, 0.0070, -0.0012)],
           mat='metal', interp=2)
    # machined groove ring behind the lip
    b.loft('ferrule_band', [S(-0.0125, w + 0.0010, h + 0.0014, 0.0078, -0.0008),
                            S(-0.0108, w + 0.0010, h + 0.0022, 0.0078, -0.0012)], mat='bare', interp=0, bevel=0.0004)
    x = w / 2
    for sx, lines in ((1, right), (-1, left)):
        side = 'right' if sx > 0 else 'left'
        b.text('t%d_a' % sx, lines[0], 0.0023, (sx * x, -0.0205, 0.0062), side=side)
        b.text('t%d_b' % sx, lines[1], 0.0018, (sx * x, -0.0205, 0.0020), side=side)
        b.screw('lock%d' % sx, (sx * x, -0.0222, -0.0056), axis='X' if sx > 0 else '-X', r=0.0030, height=0.0013,
                kind='torx' if sx > 0 else 'hex', mat='bare')
    b.cyl('lock_dot', 0.0010, 0.0006, (x, -0.0160, -0.0056), axis='X', mat='accent', segs=12, bevel=0.0)
    _boxes(b, 'lock_arrow', [((0.0005, 0.0034, 0.0006), (x, -0.0160, -0.0080))], mat='mark')


HILT_BASE = dict(recoil=0.1, spread=0.1, adsTime=0.1, velocity=1, loudness=0.1, modes=["semi"], caliber="EDGED")
HILT_BASE["class"] = "melee"


@part(id="blade_hilt", name="Corvane MK4 Field Hilt", slot="receiver",
      props=dict(platform="BLADE"),
      base=dict(HILT_BASE, damage=80, fireRate=100, range=1.7, mobility=1.15),
      desc="One-hand full-tang hilt with checkered polymer scales and a locking steel ferrule that takes any MK4 blade, guard and pommel.")
def blade_hilt(b):
    L = L_SHORT
    _hilt_front(b, ("CORVANE", "MK4 HILT"), ("MODULAR", "SN 20417"))
    rows = [(-L, 0.0320, 0.0), (-0.1050, 0.0306, 0.0), (-0.0850, 0.0326, -0.0004), (-0.0620, 0.0310, 0.0),
            (-0.0440, 0.0288, 0.0007), (-0.0300, 0.0314, 0.0)]
    W = 0.0255
    scales = b.loft('scales', [S(y, W, h, 0.0086, z) for (y, h, z) in rows], mat='secondary')
    tang = b.loft('tang', [S(y, 0.0052, h + 0.0015, 0.0010, z) for (y, h, z) in rows], mat='metal', bevel=0.0)
    # checkering: two zones per side, grooves cut 0.8 mm into the flat of the scale
    for sx in (1, -1):
        for ang in (38, -38):
            cuts = []
            for (y0, y1) in ((-0.0995, -0.0770), (-0.0670, -0.0425)):
                cuts += _hatch(y0, y1, -0.0098, 0.0098, ang, 0.0034, sx * (W / 2 + 0.0002), width=0.0013, depth=0.0026)
            _cut(b, scales, _boxes(b, 'chk', cuts))
    # thumb-ramp jimping on the exposed tang
    _cut(b, tang, _boxes(b, 'jimp', [((0.02, 0.0012, 0.0030), (0, -0.0335 - k * 0.0027, 0.0170)) for k in range(6)]))
    for sx in (1, -1):
        ax = 'X' if sx > 0 else '-X'
        for i, y in enumerate((-0.0362, -0.0720, -0.1075)):
            b.cyl('cup%d_%d' % (sx, i), 0.0044, 0.0010, (sx * (W / 2 + 0.0002), y, 0), axis='X', mat='metal', segs=20, bevel=0.0003)
            b.screw('scr%d_%d' % (sx, i), (sx * (W / 2 + 0.0006), y, 0), axis=ax, r=0.0030, height=0.0011, kind='torx', mat='bare')
    b.text('t_grip', "K4", 0.0026, (W / 2, -0.1075, 0.0085), side='right')
    # exposed tang end
    b.box('tang_end', (0.0052, 0.0010, 0.0300), (0, -L + 0.0002, 0), mat='bare', bevel=0.0003)
    b.socket('blade', (0, 0, 0), 'blade', tags=TAGS, default='blade_knife')
    b.socket('guard', (0, 0, 0), 'guard', tags=TAGS, default='blade_guard_cross')
    b.socket('pommel', (0, -L, 0), 'pommel', tags=TAGS, default='blade_pommel_cap')
    b.fx('hand_r', (0, -0.0700, 0), rot=(-90, 0, 0))
    b.fx('sight', (0, -0.0450, 0.0160))
    b.fx('eject', (0.0130, -0.0600, 0))


@part(id="blade_hilt_long", name="Corvane MK4 Long Hilt", slot="receiver",
      props=dict(platform="BLADE"),
      base=dict(HILT_BASE, damage=95, fireRate=80, range=2.0, mobility=1.08),
      desc="Hand-and-a-half hilt with a cross-laid cord wrap over a coated core: room for a second hand behind the longer blades.")
def blade_hilt_long(b):
    L = L_LONG
    _hilt_front(b, ("CORVANE", "MK4-L HILT"), ("MODULAR", "SN 31102"))
    w, h, r = 0.0225, 0.0300, 0.0105
    y0, y1 = -0.1760, -0.0300
    b.loft('core', [S(y0 - 0.002, w, h, r), S(y1 + 0.002, w, h, r)], mat='primary', interp=0)
    # stippled under-wrap showing in the diamond windows
    n = 8
    p = (y1 - y0) / n
    t = p / h
    for k in range(n):
        yk = y1 - p / 2 - k * p
        for fam, sg in enumerate((1, -1)):
            d = 0.0010 if (k + fam) % 2 == 0 else 0.0017
            ob = b.loft('cord%d_%d' % (k, fam), [S(yk - 0.0036, w + 2 * d, h + 2 * d, r + d),
                                                  S(yk + 0.0036, w + 2 * d, h + 2 * d, r + d)],
                        mat='secondary', interp=0, bevel=0.0006)
            for v in ob.data.vertices:
                v.co.y += (v.co.z * t * sg)
    for sx in (1, -1):
        for m in (2, 6):
            b.screw('peg%d_%d' % (sx, m), (sx * w / 2, y1 - m * p, 0), axis='X' if sx > 0 else '-X', r=0.0026, height=0.0012,
                    kind='slot', mat='bare')
        for m in (1, 3, 4, 5, 7):
            b.cyl('stud%d_%d' % (sx, m), 0.0014, 0.0008, (sx * (w / 2 + 0.0003), y1 - m * p, 0), axis='X', mat='metal', segs=10, bevel=0.0002)
    # rear collar
    b.loft('collar', [S(-L, REAR_W, REAR_H, 0.0100), S(-L + 0.0040, 0.0266, 0.0342, 0.0102),
                      S(y0 - 0.0020, 0.0266, 0.0342, 0.0102), S(y0 + 0.0010, 0.0254, 0.0330, 0.0100)], mat='metal', interp=1)
    b.loft('collar_band', [S(-L + 0.0058, 0.0274, 0.0350, 0.0106), S(-L + 0.0074, 0.0274, 0.0350, 0.0106)],
           mat='bare', interp=0, bevel=0.0004)
    b.text('t_collar', "L", 0.0024, (0.0133, -L + 0.0110, 0.0040), side='right')
    b.socket('blade', (0, 0, 0), 'blade', tags=TAGS, default='blade_sword')
    b.socket('guard', (0, 0, 0), 'guard', tags=TAGS, default='blade_guard_cross')
    b.socket('pommel', (0, -L, 0), 'pommel', tags=TAGS, default='blade_pommel_cap')
    b.fx('hand_r', (0, -0.1000, 0), rot=(-90, 0, 0))
    b.fx('sight', (0, -0.0450, 0.0170))
    b.fx('eject', (0.0130, -0.0800, 0))


# ============================================================================ blades
@part(id="blade_knife", name="Corvane K17 Clip-Point Blade", slot="blade", fits=TAGS,
      mods=dict(fireRate=0.06, mobility=0.03, damage=-0.08, range=-0.04),
      desc="170 mm clip-point combat blade with a fuller and a sharpened swedge: fast and handy, short on reach.")
def blade_knife(b):
    th = 0.0048
    keys = [K((0.000, 0.0150), (0.000, -0.0150), th, n=1),
            K((0.0240, 0.0150), (0.0240, -0.0150), th, n=2, cb=True),
            K((0.0320, 0.0150), (0.0320, -0.0156), th, bb=0.0095, n=8),
            K((0.1000, 0.0150), (0.1020, -0.0166), 0.0046, bb=0.0100, n=7, ct=True),
            K((0.1400, 0.0076), (0.1460, -0.0108), 0.0034, bb=0.0085, tb=0.0040, n=7),
            K((0.1700, 0.0030), (0.1700, 0.0030), 0.0009)]
    core = _blade(b, keys)
    hw = th / 2
    _cut(b, core, _slots(b, 'fuller', [(0.060, 0.0050, 0.004, (sx * (hw + 0.0020 - 0.0008), 0.0640, 0.0074)) for sx in (1, -1)], segs=8))
    _cut(b, core, _boxes(b, 'jimp', [((0.02, 0.0011, 0.0022), (0, 0.0110 + k * 0.0028, 0.0150)) for k in range(6)]))
    _shoulder(b, 0.030)
    b.text('mk', "K17", 0.0030, (hw, 0.0165, -0.0030), side='right')
    b.text('mk2', "CORVANE", 0.0016, (-hw, 0.0165, -0.0030), side='left')


@part(id="blade_tanto", name="Corvane T20 Tanto Blade", slot="blade", fits=TAGS,
      mods=dict(damage=0.05, fireRate=-0.03, mobility=-0.01),
      desc="200 mm angular tanto with a reinforced point and three lightening slots: punches hard, a little slower to recover.")
def blade_tanto(b):
    th = 0.0055
    keys = [K((0.000, 0.0160), (0.000, -0.0160), th, n=1),
            K((0.0220, 0.0160), (0.0220, -0.0160), th, n=2, cb=True),
            K((0.0300, 0.0160), (0.0300, -0.0162), th, bb=0.0090, n=10),
            K((0.1640, 0.0156), (0.1560, -0.0162), 0.0050, bb=0.0090, n=8, cb=True),
            K((0.2000, 0.0128), (0.2000, 0.0128), 0.0014)]
    core = _blade(b, keys)
    hw = th / 2
    _cut(b, core, _slots(b, 'slots', [(0.0260, 0.0046, 0.02, (0, y, 0.0062)) for y in (0.0520, 0.0860, 0.1200)], segs=8))
    _cut(b, core, _boxes(b, 'jimp', [((0.02, 0.0011, 0.0022), (0, 0.0110 + k * 0.0028, 0.0160)) for k in range(5)]))
    # milled chamfer line under the slots
    _cut(b, core, _slots(b, 'line', [(0.094, 0.0012, 0.004, (sx * (hw + 0.0020 - 0.0005), 0.0860, 0.0002)) for sx in (1, -1)], segs=4))
    _shoulder(b, 0.032)
    b.text('mk', "T20", 0.0030, (hw, 0.0165, -0.0040), side='right')
    b.text('mk2', "CORVANE", 0.0016, (-hw, 0.0165, -0.0040), side='left')


@part(id="blade_karambit", name="Corvane C14 Hawkbill Blade", slot="blade", fits=TAGS,
      mods=dict(fireRate=0.10, mobility=0.05, damage=-0.04, range=-0.06),
      desc="140 mm hawkbill claw sharpened on the inside curve with a swedged back: the quickest cutter, and the shortest.")
def blade_karambit(b):
    th = 0.0045
    keys = [K((0.000, 0.0140), (0.000, -0.0140), th, n=1),
            K((0.0200, 0.0162), (0.0200, -0.0140), th, n=3, cb=True),
            K((0.0400, 0.0168), (0.0300, -0.0148), th, bb=0.0075, n=6),
            K((0.0680, 0.0105), (0.0520, -0.0180), th, bb=0.0085, n=6),
            K((0.0930, -0.0060), (0.0740, -0.0255), 0.0042, bb=0.0085, tb=0.0030, n=6),
            K((0.1100, -0.0310), (0.0930, -0.0395), 0.0034, bb=0.0075, tb=0.0030, n=6),
            K((0.1190, -0.0600), (0.1190, -0.0600), 0.0009)]
    core = _blade(b, keys)
    hw = th / 2
    _cut(b, core, _cyls(b, 'holes', [(0.0046, 0.02, (0, 0.0400, 0.0040), 'X'), (0.0030, 0.02, (0, 0.0560, -0.0010), 'X'),
                                   (0.0020, 0.02, (0, 0.0680, -0.0075), 'X')], segs=20))
    _cut(b, core, _boxes(b, 'jimp', [((0.02, 0.0011, 0.0022), (0, 0.0108 + k * 0.0028, 0.0150 + k * 0.0003)) for k in range(4)]))
    _shoulder(b, 0.028)
    b.text('mk', "C14", 0.0028, (hw, 0.0175, -0.0050), side='right')
    b.text('mk2', "CORVANE", 0.0016, (-hw, 0.0175, -0.0050), side='left')


@part(id="blade_machete", name="Corvane M38 Brush Blade", slot="blade", fits=TAGS,
      mods=dict(damage=0.22, range=0.10, fireRate=-0.08, mobility=-0.05),
      desc="380 mm broad chopper, weight-forward with a saw back and drilled spine: heavy cuts at the cost of speed.")
def blade_machete(b):
    th = 0.0036
    keys = [K((0.000, 0.0160), (0.000, -0.0180), th, n=1),
            K((0.0320, 0.0165), (0.0320, -0.0180), th, n=3, cb=True),
            K((0.0460, 0.0170), (0.0440, -0.0200), th, bb=0.0100, n=8),
            K((0.1500, 0.0190), (0.1500, -0.0270), th, bb=0.0115, n=8),
            K((0.2700, 0.0210), (0.2700, -0.0370), 0.0034, bb=0.0125, n=6),
            K((0.3380, 0.0195), (0.3340, -0.0365), 0.0032, bb=0.0120, n=6, ct=True),
            K((0.3620, 0.0020), (0.3620, -0.0300), 0.0028, bb=0.0100, tb=0.0030, n=6),
            K((0.3800, -0.0120), (0.3800, -0.0120), 0.0012)]
    core = _blade(b, keys)
    hw = th / 2
    _cut(b, core, _cyls(b, 'holes', [(0.0052, 0.02, (0, y, 0.0050), 'X') for y in (0.2200, 0.2500, 0.2800)] +
                      [(0.0032, 0.02, (0, 0.3050, 0.0050), 'X')], segs=24))
    _cut(b, core, _slots(b, 'fuller', [(0.130, 0.0056, 0.004, (sx * (hw + 0.0020 - 0.0006), 0.1250, 0.0060)) for sx in (1, -1)], segs=8))
    saw = []
    for k in range(16):
        y = 0.0640 + k * 0.0078
        z = 0.0174 + (y - 0.046) / 0.104 * 0.0020
        saw.append(((0.02, 0.0046, 0.0046), (0, y, z + 0.0006), (45, 0, 0)))
    _cut(b, core, _boxes(b, 'saw', saw))
    _shoulder(b, 0.034, -0.0010)
    b.text('mk', "M38", 0.0034, (hw, 0.0210, -0.0030), side='right')
    b.text('mk2', "CORVANE", 0.0018, (-hw, 0.0210, -0.0030), side='left')


@part(id="blade_sword", name="Corvane S56 Short Sword Blade", slot="blade", fits=TAGS,
      mods=dict(damage=0.35, range=0.20, fireRate=-0.11, mobility=-0.08),
      desc="560 mm straight double-edged blade with a long central fuller: real reach and authority, slow in a one-hand grip.")
def blade_sword(b):
    th = 0.0056
    keys = [K((0.000, 0.0200), (0.000, -0.0200), th, n=1),
            K((0.0380, 0.0200), (0.0380, -0.0200), th, n=3, ct=True, cb=True),
            K((0.0520, 0.0208), (0.0520, -0.0208), th, bb=0.0085, tb=0.0085, n=10, ct=True, cb=True),
            K((0.3000, 0.0172), (0.3000, -0.0172), 0.0048, bb=0.0078, tb=0.0078, n=8),
            K((0.4900, 0.0128), (0.4900, -0.0128), 0.0036, bb=0.0064, tb=0.0064, n=7),
            K((0.5400, 0.0076), (0.5400, -0.0076), 0.0026, bb=0.0040, tb=0.0040, n=6),
            K((0.5600, 0.0), (0.5600, 0.0), 0.0010)]
    core = _blade(b, keys)
    hw = th / 2
    _cut(b, core, _slots(b, 'fuller', [(0.330, 0.0090, 0.004, (sx * (hw + 0.0020 - 0.0011), 0.2100, 0.0)) for sx in (1, -1)], segs=8))
    _cut(b, core, _slots(b, 'ric', [(0.0190, 0.0050, 0.02, (0, 0.0235, sz * 0.0105)) for sz in (1, -1)], segs=8))
    _shoulder(b, 0.040)
    b.text('mk', "S56", 0.0034, (hw, 0.0235, 0.0), side='right')
    b.text('mk2', "CORVANE", 0.0018, (-hw, 0.0235, 0.0), side='left')


@part(id="blade_katana", name="Corvane K68 Long Sabre Blade", slot="blade", fits=TAGS,
      mods=dict(damage=0.45, range=0.28, fireRate=-0.13, mobility=-0.11),
      desc="680 mm single-edged curved blade with a wide polished grind and a brass collar: the longest reach, the slowest swing.")
def blade_katana(b):
    Lb, rise = 0.680, 0.040

    def zc(y):
        return rise * (y / Lb) ** 2

    def hh(y):
        return 0.0150 - 0.0036 * (y / Lb)
    keys = [K((0.0, 0.0150), (0.0, -0.0150), 0.0066, n=2),
            K((0.0320, zc(0.032) + 0.0150), (0.0320, zc(0.032) - 0.0150), 0.0066, n=2, cb=True)]
    ys = (0.046, 0.130, 0.220, 0.310, 0.400, 0.490, 0.570, 0.642)
    for i, y in enumerate(ys):
        last = i == len(ys) - 1
        keys.append(K((y, zc(y) + hh(y)), (y - (0.012 if last else 0), zc(y) - hh(y) + (0.0012 if last else 0)), 0.0066 - 0.0018 * y / Lb,
                      bb=0.0125 - 0.003 * y / Lb, n=8 if last else 6))
    tip = (Lb, zc(Lb) + hh(Lb) - 0.0008)
    keys.append(K(tip, tip, 0.0012))
    _blade(b, keys)
    # blade collar
    b.loft('collar', [S(0.0070, 0.0100, 0.0328, 0.0022), S(0.0290, 0.0094, 0.0318, 0.0022, zc(0.029))], mat='brass', interp=1)
    _cut(b, b.objs[-1], _boxes(b, 'collar_cut', [((0.02, 0.0010, 0.05), (0, 0.0112 + k * 0.0022, 0)) for k in range(0)] +
                             [((0.0008, 0.0180, 0.0240), (sx * 0.0050, 0.0180, 0.0)) for sx in (1, -1)]))
    _shoulder(b, 0.030)
    hw = 0.0033
    b.text('mk', "K68", 0.0030, (hw - 0.0001, 0.0460, 0.0064), side='right')
    b.text('mk2', "CORVANE", 0.0018, (-hw + 0.0001, 0.0480, 0.0064), side='left')


# ============================================================================ guards
def _guard_slot(b, target):
    return _cut(b, target, b.box('slot', (NECK_W + 0.0008, 0.03, NECK_H + 0.0008), (0, GUARD_Y, 0), bevel=0))


@part(id="blade_guard_cross", name="Corvane Straight Crossguard", slot="guard", fits=TAGS,
      mods=dict(damage=0.03, fireRate=-0.02),
      desc="Straight steel crossguard with a longer lower quillon: stops a hand sliding onto the edge, adds a little weight up front.")
def blade_guard_cross(b):
    T = GUARD_T
    g = b.loft('guard', [S(-0.0500, 0.0080, 0.0056, 0.0027), S(-0.0465, 0.0118, 0.0074, 0.0034), S(-0.0400, 0.0112, 0.0070, 0.0032),
                         S(-0.0250, 0.0128, 0.0074, 0.0030), S(-0.0180, 0.0252, T, 0.0026), S(0.0180, 0.0252, T, 0.0026),
                         S(0.0250, 0.0128, 0.0074, 0.0030), S(0.0340, 0.0112, 0.0070, 0.0032), S(0.0395, 0.0118, 0.0074, 0.0034),
                         S(0.0430, 0.0080, 0.0056, 0.0027)],
               loc=(0, GUARD_Y, 0), rot=(90, 0, 0), mat='metal', interp=2)
    _guard_slot(b, g)
    for sx in (1, -1):
        ax = 'X' if sx > 0 else '-X'
        for sz in (1, -1):
            b.screw('pin%d_%d' % (sx, sz), (sx * 0.0126, GUARD_Y, sz * 0.0095), axis=ax, r=0.0022, height=0.0010, kind='hex', mat='bare')
    # grip grooves on the quillon tips
    _boxes(b, 'rings', [((0.0124, 0.0080, 0.0012), (0, GUARD_Y, z)) for z in (-0.0372, -0.0340, 0.0312, 0.0280)], mat='bare', bevel=0.0004)


@part(id="blade_guard_disc", name="Corvane Disc Guard", slot="guard", fits=TAGS,
      mods=dict(fireRate=0.02, damage=-0.02, mobility=-0.01),
      desc="Round pierced disc guard with a raised rim: covers the whole hand from any angle and balances the blade back toward the grip.")
def blade_guard_disc(b):
    plate = b.cyl('plate', 0.0325, 0.0052, (0, GUARD_Y, 0), axis='Y', mat='metal', segs=48, bevel=0.0006)
    _guard_slot(b, plate)
    _cut(b, plate, _slots(b, 'kid', [(0.0220, 0.0074, 0.03, (sx * 0.0195, GUARD_Y, 0), (0, 0, 90)) for sx in (1, -1)], segs=8))
    holes = []
    for a in (62, 90, 118, 242, 270, 298):
        ra = math.radians(a)
        holes.append((0.0024, 0.03, (0.0240 * math.cos(ra), GUARD_Y, 0.0240 * math.sin(ra)), 'Y'))
    _cut(b, plate, _cyls(b, 'holes', holes, segs=16))
    rim = b.tube('rim', 0.0348, 0.0304, 0.0084, (0, GUARD_Y, 0), axis='Y', mat='metal', segs=48, bevel=0.0010)
    notch = []
    for k in range(12):
        a = 15 + k * 30
        ra = math.radians(a)
        notch.append(((0.0040, 0.03, 0.0030), (0.0352 * math.sin(ra), GUARD_Y, 0.0352 * math.cos(ra)), (0, a, 0)))
    _cut(b, rim, _boxes(b, 'notch', notch))
    sep = b.loft('seppa', [S(GUARD_Y - 0.0034, 0.0236, 0.0350, 0.0090), S(GUARD_Y + 0.0034, 0.0236, 0.0350, 0.0090)],
                 mat='bare', interp=0, bevel=0.0005)
    _guard_slot(b, sep)


@part(id="blade_guard_knuckle", name="Corvane Knuckle Bow", slot="guard", fits=TAGS,
      mods=dict(damage=0.06, fireRate=-0.03, mobility=-0.02),
      desc="Studded D-shaped knuckle bow that closes back to the butt of the field hilt; on the long hilt it guards the leading hand only.")
def blade_guard_knuckle(b):
    T = GUARD_T
    g = b.loft('plate', [S(-0.0330, 0.0136, 0.0066, 0.0030), S(-0.0260, 0.0200, 0.0086, 0.0030), S(-0.0180, 0.0252, T, 0.0026),
                         S(0.0180, 0.0252, T, 0.0026), S(0.0225, 0.0160, 0.0074, 0.0030), S(0.0262, 0.0104, 0.0056, 0.0026)],
               loc=(0, GUARD_Y, 0), rot=(90, 0, 0), mat='metal', interp=2)
    _guard_slot(b, g)
    line = [(-0.0050, -0.0250), (-0.0058, -0.0360), (-0.0130, -0.0455), (-0.0320, -0.0505), (-0.0700, -0.0505),
            (-0.0930, -0.0455), (-0.1050, -0.0360), (-0.1095, -0.0260), (-0.1095, -0.0150)]
    thick = [0.0066, 0.0060, 0.0056, 0.0056, 0.0056, 0.0056, 0.0054, 0.0052, 0.0052]
    b.profile('bow', _ribbon(line, thick, 6), 0.0136, mat='metal', bevel=0.0, round=0.0026)
    # saddle that seats under the butt of the grip
    b.loft('foot', [S(-0.1150, 0.0150, 0.0050, 0.0020, -0.0182), S(-0.1100, 0.0190, 0.0056, 0.0022, -0.0186),
                    S(-0.1040, 0.0150, 0.0050, 0.0020, -0.0182)], mat='metal', interp=1)
    b.screw('foot_scr', (0, -0.1095, -0.0212), axis='-Z', r=0.0026, height=0.0010, kind='hex', mat='bare')
    _cyls(b, 'studs', [(0.0012, 0.0062, (0, y, -0.0560), 'Z', 0.0046) for y in (-0.0380, -0.0510, -0.0640, -0.0770)],
          mat='bare', segs=6, bevel=0.0)
    for sx in (1, -1):
        ax = 'X' if sx > 0 else '-X'
        for sz in (1, -1):
            b.screw('pin%d_%d' % (sx, sz), (sx * 0.0126, GUARD_Y, sz * 0.0095), axis=ax, r=0.0022, height=0.0010, kind='hex', mat='bare')


# ============================================================================ pommels
@part(id="blade_pommel_cap", name="Corvane Flat Butt Cap", slot="pommel", fits=TAGS,
      mods=dict(mobility=0.02, damage=-0.02),
      desc="Low steel butt cap with a lanyard hole: keeps the hilt short and light in the hand.")
def blade_pommel_cap(b):
    cap = b.loft('cap', [S(-0.0150, 0.0200, 0.0276, 0.0085), S(-0.0125, 0.0246, 0.0322, 0.0100), S(-0.0040, 0.0262, 0.0338, 0.0102),
                         S(0.0, REAR_W, REAR_H, 0.0100)], mat='metal', interp=2)
    _cut(b, cap, _cyls(b, 'lan', [(0.0031, 0.05, (0, -0.0066, -0.0088), 'X')], segs=20))
    b.tube('lan_bush', 0.0040, 0.0030, 0.0262, (0, -0.0066, -0.0088), axis='X', mat='bare', segs=20, bevel=0.0003)
    _cut(b, cap, _boxes(b, 'grooves', [((0.05, 0.0010, 0.0012), (0, -0.0052, sz * 0.0169)) for sz in (1, -1)]))
    b.screw('nut', (0, -0.0150, 0.0030), axis='-Y', r=0.0046, height=0.0016, kind='hex', mat='bare')
    b.text('mk', "MK4", 0.0020, (0.0130, -0.0080, 0.0050), side='right')


@part(id="blade_pommel_spike", name="Corvane Breaker Spike", slot="pommel", fits=TAGS,
      mods=dict(damage=0.04, mobility=-0.02, fireRate=-0.01),
      desc="Hardened glass-breaker point on a knurled steel collar: a second striking end that adds weight behind the hand.")
def blade_pommel_spike(b):
    col = b.loft('collar', [S(-0.0180, 0.0196, 0.0196, 0.0098), S(-0.0130, 0.0226, 0.0270, 0.0105), S(-0.0040, 0.0262, 0.0338, 0.0102),
                            S(0.0, REAR_W, REAR_H, 0.0100)], mat='metal', interp=2)
    _cut(b, col, _cyls(b, 'lan', [(0.0028, 0.05, (0, -0.0058, -0.0080), 'X')], segs=20))
    hold = b.lathe('holder', [(-0.0320, 0.0052), (-0.0300, 0.0064), (-0.0250, 0.0090), (-0.0225, 0.0100), (-0.0170, 0.0100)],
                   axis='Y', mat='metal', segs=32, bevel=0.0004)
    kn = []
    for k in range(18):
        a = k * 20
        ra = math.radians(a)
        kn.append(((0.0012, 0.0052, 0.0020), (0.0100 * math.sin(ra), -0.0197, 0.0100 * math.cos(ra)), (0, a, 0)))
    _cut(b, hold, _boxes(b, 'knurl', kn))
    b.lathe('tip', [(-0.0440, 0.0003), (-0.0425, 0.0014), (-0.0360, 0.0040), (-0.0318, 0.0046)], axis='Y', mat='bare', segs=24)
    b.cyl('tip_ring', 0.0056, 0.0012, (0, -0.0322, 0), axis='Y', mat='bare', segs=24, bevel=0.0003)
