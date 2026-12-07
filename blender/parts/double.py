"""Break-action double platform (group `double`): the Haldane & Rook No. 2 "Castlegate", a side-by-side 12 gauge
hammer gun (fictional), from a sawn-off coach gun to a long fowling piece.

Receiver layout (receiver space, origin = midway between the two bore axes at the standing breech face):
    bores      x = +/-BX, z = 0; barrels sit forward of y = 0 on the action bar (water table z = -0.0136)
    action     y [-0.055, 0], 54 -> 50 mm wide, top z = 0.010 -> 0.0055, bottom z = -0.035 -> -0.0365
    bar        y [0, 0.050] ending in the hinge knuckle (pin axis y = 0.050, z = -0.024, r = 9.8 mm)
    forend     socket (0, 0.060, 0): forend iron seats on the knuckle
    stock      socket (0, -0.055, -0.015); stock head 50 x 42 mm; top tang and guard tang run back over the wrist
    chambers   `magazine` socket at the breech, rot (90, 0, 0): the shell part's -Z is the gun's +Y
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

BX = 0.0128          # half the bore spacing
RB = 0.0138          # tube outer radius at the breech
ACT_L = 0.055
STOCK = (0, -ACT_L, -0.015)
KN_Y, KN_Z, KN_R = 0.050, -0.0240, 0.0098
FE_Y = 0.060
BAR_TOP = -0.0136


def tube_r(y):
    """Outer radius of each tube at distance y from the breech."""
    if y <= 0.070:
        return RB
    if y <= 0.200:
        return RB + (0.0120 - RB) * (y - 0.070) / 0.130
    return 0.0120 + (0.0110 - 0.0120) * (y - 0.200) / 0.510


# ---------------------------------------------------------------------------- local helpers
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


def _hatch(b, target, center, ang, spacing, n, width=0.0008, depth=0.08, length=0.14):
    """Cut parallel grooves through `target` in the side plane, angle `ang` from +Y (checkering)."""
    a = math.radians(ang)
    p = (-math.sin(a), math.cos(a))
    bx = [((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0))
          for k in range(-n, n + 1)]
    return b.cut(target, _boxes(b, 'hatch', bx))


def _checker(b, name, pts, width, center, r=0.005, n=11, spacing=0.0026, round=0.0016):
    pnl = b.profile(name, _fillet(pts, r, 3), width, mat='wood', round=round, bevel=0.0)
    _hatch(b, pnl, center, 32, spacing, n)
    _hatch(b, pnl, center, -32, spacing, n)
    return pnl


def _wood(b, name, keys, mat='wood', interp=3, segs=6, **kw):
    """Loft from (y, top, bottom, width, r_top, r_bottom) keys (any order)."""
    secs = [dict(y=y, w=w, h=t - bt, z=(t + bt) / 2, rt=rt, rb=rb) for (y, t, bt, w, rt, rb) in keys]
    secs.sort(key=lambda s: s['y'])
    return b.loft(name, secs, mat=mat, interp=interp, segs=segs, **kw)


def _key_at(keys, y):
    ks = sorted(keys, key=lambda k: k[0])
    for a, c in zip(ks, ks[1:]):
        if a[0] <= y <= c[0]:
            t = (y - a[0]) / (c[0] - a[0])
            return tuple(a[i] + (c[i] - a[i]) * t for i in range(6))
    return ks[0] if y < ks[0][0] else ks[-1]


def _sleeve(b, name, keys, y0, y1, center, grow=0.0014, top_in=0.004, n=15, spacing=0.0026, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Checkered band: the wood's own sections over [y0, y1] grown by grow/2 on the sides and belly, with the top
    pulled inside the wood by top_in (0 = wrap right round), then cross-cut. keys as for _wood."""
    g = grow / 2
    secs = []
    for (y, t, bt, w, rt, rb) in sorted(keys, key=lambda k: k[0]):
        if top_in > 0:
            t2, rt2 = t - top_in, max(0.003, rt - top_in * 0.7)
        else:
            t2, rt2 = t + g, rt + g
        secs.append(dict(y=y, w=w + grow, h=t2 - (bt - g), z=(t2 + bt - g) / 2, rt=rt2, rb=rb + g))
    sl = b.loft(name, secs, loc=loc, rot=rot, mat='wood', segs=4, interp=3)       # same stations as the wood itself
    M = lib._xf(loc, rot)
    for (ya, yb) in ((secs[0]['y'] - 0.05, y0), (y1, secs[-1]['y'] + 0.05)):
        if yb - ya > 1e-4:
            b.cut(sl, b.box('trim', (0.3, yb - ya, 0.6), tuple(M @ Vector((0, (ya + yb) / 2, 0))), rot=rot, bevel=0))
    _hatch(b, sl, center, 32, spacing, n)
    _hatch(b, sl, center, -32, spacing, n)
    return sl


def _arc(cy, cz, r, a0, a1, n):
    return [(cy + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


# ---------------------------------------------------------------------------- receiver
HAMMER = [(-0.0310, -0.0040), (-0.0290, -0.0090), (-0.0220, -0.0098), (-0.0165, -0.0040), (-0.0125, 0.0060),
          (-0.0085, 0.0125), (-0.0085, 0.0185), (-0.0150, 0.0205), (-0.0220, 0.0215), (-0.0340, 0.0300),
          (-0.0415, 0.0345), (-0.0445, 0.0320), (-0.0370, 0.0250), (-0.0290, 0.0170), (-0.0255, 0.0100),
          (-0.0290, 0.0030)]
HAM_PIV = (-0.0235, -0.0030)


@part(id="double_receiver", name="Haldane & Rook No. 2 Castlegate Action", slot="receiver",
      base={"class": "shotgun", "feed": "mag", "damage": 15, "pellets": 9, "fireRate": 320, "recoil": 4.2,
            "spread": 4.0, "adsSpread": 0.8, "adsTime": 0.22, "mobility": 1.0, "range": 13, "velocity": 390,
            "loudness": 1.4, "modes": ["semi"], "caliber": "12 GA"},
      props=dict(platform="DOUBLE", boltTravel=0.006),
      desc="Bar-action sidelock for a side-by-side twelve bore: twin rebounding hammers, a top lever, two triggers "
           "and nothing to cycle, so both barrels go as fast as the fingers can find the second blade.")
def double_receiver(b):
    # ================= action body: standing breech back to the stock head
    b.loft('body', [S(-0.0550, 0.0500, 0.0420, 0.010, -0.0155), S(-0.0380, 0.0520, 0.0445, 0.010, -0.0138),
                    S(-0.0200, 0.0535, 0.0455, 0.008, -0.0128), S(-0.0030, 0.0540, 0.0450, 0.006, -0.0125),
                    S(0.0, 0.0540, 0.0450, 0.006, -0.0125)], bevel=0.0008, segs=5, interp=2)
    # fences: a ball behind each barrel
    for s in (1, -1):
        b.lathe('fence%d' % s, [(-0.0272, 0.0005), (-0.0256, 0.0050), (-0.0220, 0.0092), (-0.0150, 0.0128),
                                (-0.0070, 0.0143), (-0.0008, 0.0146), (0.0, 0.0142)], loc=(s * BX, 0, 0),
                mat='primary', segs=32)
        # beaded border where the fence meets the breech face
        b.tube('fence_bead%d' % s, 0.0150, 0.0138, 0.0016, (s * BX, -0.0030, 0), mat='primary', segs=32, bevel=0.0004)
        # firing-pin bushing on the fence shoulder
        b.cyl('nipple%d' % s, 0.0034, 0.0070, (s * 0.0215, -0.0125, 0.0120), axis='Z', mat='bare', segs=14,
              bevel=0.0005, rot=(0, s * 14, 0))
    # breech face plate between and below the fences
    b.box('face', (0.0530, 0.0012, 0.0230), (0, -0.0004, -0.0020), mat='bare', bevel=0.0)

    # ================= action bar and hinge knuckle
    bar = [(-0.0040, BAR_TOP), (KN_Y, BAR_TOP)] + _arc(KN_Y, KN_Z, KN_R, 88, -88, 12) + [(KN_Y, -0.0338), (-0.0040, -0.0345)]
    b.profile('bar', bar, 0.0520, round=0.0030, bevel=0.0006)
    b.cyl('hinge_pin', 0.0044, 0.0536, (0, KN_Y, KN_Z), axis='X', mat='bare', segs=20, bevel=0.0005)
    for s in (1, -1):
        b.screw('hinge_scr%d' % s, (s * 0.0266, KN_Y, KN_Z), axis='X' if s > 0 else '-X', r=0.0036, height=0.0012,
                kind='slot')
    # cocking-rod / extractor cam slot on the knuckle
    b.box('cam', (0.0080, 0.0050, 0.0080), (0, KN_Y + 0.0070, KN_Z + 0.0040), mat='metal', bevel=0.0008)

    # ================= sidelock plates (one profile through the action, proud 1.5 mm each side)
    plate = [(-0.0540, -0.0140), (-0.0460, -0.0010), (-0.0300, 0.0060), (-0.0060, 0.0060), (-0.0020, -0.0150),
             (0.0360, -0.0165), (0.0425, -0.0240), (0.0360, -0.0315), (-0.0300, -0.0328), (-0.0480, -0.0275)]
    b.profile('lockplates', _fillet(plate, [0.006, 0.008, 0.006, 0.003, 0.004, 0.004, 0.004, 0.004, 0.010, 0.008]),
              0.0570, round=0.0022, bevel=0.0)
    for s in (1, -1):
        ax = 'X' if s > 0 else '-X'
        b.screw('lk_a%d' % s, (s * 0.0285, -0.0455, -0.0120), axis=ax, r=0.0022, height=0.0010, kind='slot')
        b.screw('lk_b%d' % s, (s * 0.0285, 0.0345, -0.0240), axis=ax, r=0.0022, height=0.0010, kind='slot')
        b.screw('lk_c%d' % s, (s * 0.0285, -0.0080, -0.0270), axis=ax, r=0.0018, height=0.0010, kind='slot')
        # tumbler boss under the hammer
        b.cyl('boss%d' % s, 0.0078, 0.0014, (s * 0.0290, HAM_PIV[0], HAM_PIV[1]), axis='X', mat='primary', segs=24,
              bevel=0.0004)
    # hammers (anim_bolt): cranked noses over the firing pins, checkered spurs
    for s in (1, -1):
        ham = b.profile('hammer%d' % s, _fillet(HAMMER, 0.0022, 3), 0.0052, loc=(s * 0.0324, 0, 0), mat='metal',
                        round=0.0016, bevel=0.0, node='anim_bolt')
        b.box('ham_nose%d' % s, (0.0125, 0.0068, 0.0058), (s * 0.0262, -0.0122, 0.0172), mat='metal', bevel=0.0012,
              node='anim_bolt')
        b.box('ham_spur%d' % s, (0.0105, 0.0100, 0.0030), (s * 0.0324, -0.0392, 0.0318), rot=(-32, 0, 0), mat='metal',
              bevel=0.0010, node='anim_bolt')
        b.screw('ham_scr%d' % s, (s * 0.0350, HAM_PIV[0], HAM_PIV[1]), axis='X' if s > 0 else '-X', r=0.0030,
                height=0.0012, kind='slot', node='anim_bolt')

    # ================= top lever on the strap, top tang
    b.loft('tang', [S(-0.0990, 0.0110, 0.0040, 0.002, -0.0022), S(-0.0900, 0.0150, 0.0040, 0.002, -0.0010),
                    S(-0.0550, 0.0170, 0.0040, 0.002, 0.0045), S(-0.0480, 0.0170, 0.0040, 0.002, 0.0055)],
           mat='primary', bevel=0.0006, segs=3, interp=1)
    b.screw('tang_scr', (0, -0.0880, 0.0012), axis='Z', r=0.0030, height=0.0010, kind='slot')
    b.cyl('lever_boss', 0.0068, 0.0050, (0, -0.0300, 0.0120), axis='Z', mat='metal', segs=24, bevel=0.0008)
    b.screw('lever_scr', (0, -0.0300, 0.0145), axis='Z', r=0.0034, height=0.0010, kind='slot')
    b.loft('lever', [S(-0.0790, 0.0100, 0.0040, 0.0018, 0.0058, x=0.0078), S(-0.0760, 0.0128, 0.0052, 0.0022, 0.0064, x=0.0074),
                     S(-0.0660, 0.0112, 0.0050, 0.0022, 0.0078, x=0.0056), S(-0.0500, 0.0070, 0.0046, 0.0020, 0.0100, x=0.0018),
                     S(-0.0340, 0.0078, 0.0046, 0.0020, 0.0122, x=0.0)], mat='metal', bevel=0.0, segs=4, interp=3)
    _boxes(b, 'lever_serr', [((0.0100, 0.0009, 0.0008), (0.0073 - 0.0004 * i, -0.0780 + i * 0.0024, 0.0088 + i * 0.0003))
                             for i in range(4)], mat='metal')

    # ================= trigger plate, guard, twin triggers
    b.loft('trig_plate', [S(-0.1040, 0.0120, 0.0040, 0.0015, -0.0395), S(-0.0550, 0.0140, 0.0040, 0.0015, -0.0372),
                          S(-0.0040, 0.0140, 0.0040, 0.0015, -0.0355)], mat='primary', bevel=0.0005, segs=3, interp=1)
    g_out = [(-0.0060, -0.0360), (-0.0120, -0.0500), (-0.0240, -0.0640), (-0.0580, -0.0700), (-0.0800, -0.0630),
             (-0.0910, -0.0480), (-0.1140, -0.0430), (-0.1140, -0.0385), (-0.0900, -0.0360)]
    guard = b.profile('guard', _fillet(g_out, [0, 0.006, 0.010, 0.012, 0.010, 0.008, 0.002, 0.001, 0]), 0.0120,
                      mat='metal', round=0.0034, bevel=0.0)
    g_in = [(-0.0180, -0.0395), (-0.0205, -0.0500), (-0.0290, -0.0598), (-0.0570, -0.0655), (-0.0760, -0.0590),
            (-0.0850, -0.0460), (-0.0860, -0.0395)]
    b.cut(guard, b.profile('g_in', _fillet(g_in, [0, 0.006, 0.008, 0.010, 0.008, 0.006, 0]), 0.03, bevel=0))
    trig = [(0.0, -0.0380), (-0.0070, -0.0380), (-0.0086, -0.0450), (-0.0076, -0.0520), (-0.0034, -0.0572),
            (0.0006, -0.0580), (-0.0018, -0.0525), (-0.0030, -0.0460), (0.0, -0.0410)]
    for (i, y0, x0) in ((0, -0.0400, 0.0034), (1, -0.0610, -0.0034)):
        b.profile('trigger%d' % i, _fillet([(y + y0, z) for (y, z) in trig], 0.0012, 2), 0.0046, loc=(x0, 0, 0),
                  mat='bare', round=0.0012, bevel=0.0)
    b.screw('guard_scr', (0, -0.1060, -0.0432), axis='-Z', r=0.0026, height=0.0010, kind='slot')
    b.screw('plate_scr', (0, -0.0100, -0.0375), axis='-Z', r=0.0028, height=0.0010, kind='slot')

    # ================= markings
    b.text('m_maker', "HALDANE & ROOK", 0.0024, (0.0286, 0.0130, -0.0240), side='right')
    b.text('m_model', "CASTLEGATE", 0.0024, (-0.0286, 0.0130, -0.0240), side='left')
    b.text('m_cal', "12 GA", 0.0026, (0.0286, -0.0330, -0.0215), side='right')
    b.text('m_ser', "No 2714", 0.0024, (-0.0286, -0.0330, -0.0215), side='left')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['double'], default='double_barrel_std', label='Barrels')
    b.socket('magazine', (0, 0, 0), slot='magazine', rot=(90, 0, 0), tags=['double'], default='double_shells_buck',
             label='Chamber Load')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['double'], default='double_fe_splinter', label='Forend')
    b.socket('stock', STOCK, slot='stock', tags=['double'], default='double_stock_english')
    b.fx('eject', (0.0300, 0.0040, 0.0040))
    b.fx('sight', (0, -0.0040, 0.0180))


# ---------------------------------------------------------------------------- barrels
def _barrels(b, L, rib='plain', sawn=False):
    rm = tube_r(L)
    for s in (1, -1):
        ys = [0.0, 0.0100, 0.0700, 0.2000] if L > 0.21 else [0.0, 0.0100, 0.0700]
        pts = [(y, tube_r(y)) for y in ys if y < L - 0.02]
        if sawn:
            pts += [(L - 0.0004, rm), (L, rm - 0.0003)]
        else:
            pts += [(L - 0.0200, tube_r(L - 0.02)), (L - 0.0190, rm + 0.0007), (L - 0.0012, rm + 0.0007), (L, rm)]
        tb = b.lathe('tube%d' % s, pts, loc=(s * BX, 0, 0), mat='metal', segs=36)
        b.cut(tb, b.cyl('bore', 0.0093, 0.050, (s * BX, L - 0.0200, 0), segs=24, bevel=0))
        b.cut(tb, b.cyl('chamber', 0.0104, 0.0780, (s * BX, 0.0380, 0), segs=24, bevel=0))
        # loading notch: shows the shell head at the breech
        b.cut(tb, b.box('notch', (0.0220, 0.0064, 0.0100), (s * (BX + 0.0050), 0.0030, 0.0122), bevel=0))
        # wedding bands at the breech
        for (k, y) in enumerate((0.0125, 0.0150, 0.0640)):
            b.tube('band%d_%d' % (s, k), RB + 0.0004, RB - 0.0006, 0.0011, (s * BX, y, 0), mat='bare', segs=36, bevel=0)
        if sawn:
            b.tube('cut_face%d' % s, rm - 0.0002, 0.0094, 0.0006, (s * BX, L - 0.0001, 0), mat='bare', segs=36, bevel=0)
    # ribs filling the valleys between the tubes
    top0 = RB - 0.0008
    top1 = rm - 0.0006
    low = rib == 'vent'
    b.loft('rib_top', [S(0.0090 if not low else 0.0004, 0.0120, top0 - 0.0020, 0.0008, (top0 + 0.0020) / 2),
                       S(L * 0.5, 0.0100, (top0 + top1) / 2 - 0.0010, 0.0008, ((top0 + top1) / 2 + 0.0010) / 2),
                       S(L - 0.0008, 0.0086, top1, 0.0008, top1 / 2)], mat='metal', bevel=0.0004, segs=2, interp=1)
    b.loft('rib_bot', [S(0.0004, 0.0120, top0 - 0.0020, 0.0008, -(top0 + 0.0020) / 2),
                       S(L * 0.5, 0.0100, (top0 + top1) / 2 - 0.0010, 0.0008, -((top0 + top1) / 2 + 0.0010) / 2),
                       S(L - 0.0008, 0.0086, top1, 0.0008, -top1 / 2)], mat='metal', bevel=0.0004, segs=2, interp=1)
    # rib extension (doll's head) that locks into the top of the standing breech
    if not low:
        b.loft('doll', [S(0.0004, 0.0130, 0.0050, 0.0015, top0 - 0.0020), S(0.0100, 0.0124, 0.0046, 0.0015, top0 - 0.0019),
                        S(0.0200, 0.0118, 0.0030, 0.0012, top0 - 0.0014)], mat='metal', bevel=0.0004, segs=3, interp=1)
    b.text('m_proof', "12 GA  70 MM", 0.0022, (BX + RB + 0.0001, 0.0400, 0.0), side='right')
    b.fx('muzzle', (0, L, 0))
    return top0, top1


def _bead(b, name, y, z, r=0.0019, mat='brass'):
    b.lathe(name, [(-0.0006, r * 0.55), (0.0, r * 0.62), (0.0012, r), (0.0026, r * 0.9), (0.0035, r * 0.45)],
            loc=(0, y, z), axis='Z', mat=mat, segs=12)


@part(id="double_barrel_sawn", name="250 mm Sawn-Off Barrels", slot="barrel", fits=["double"],
      mods=dict(spread=0.35, range=-0.30, velocity=-0.08, recoil=0.12, loudness=0.12, mobility=0.10, adsTime=-0.14),
      desc="Both tubes hacksawed off just ahead of the forend: a door-wide pattern and a gun that swings like a pistol, "
           "at the cost of reach, velocity and your wrists.")
def double_barrel_sawn(b):
    L = 0.250
    _barrels(b, L, sawn=True)
    # file marks: a rough bevel ring behind each cut
    for s in (1, -1):
        b.tube('rough%d' % s, tube_r(L) + 0.0002, tube_r(L) - 0.0006, 0.0030, (s * BX, L - 0.0050, 0), mat='bare',
               segs=36, bevel=0)


@part(id="double_barrel_std", name="500 mm Game Barrels", slot="barrel", fits=["double"], mods={},
      desc="Twenty-inch chopper-lump tubes under a swamped game rib with a brass bead: the all-round length.")
def double_barrel_std(b):
    L = 0.500
    top0, top1 = _barrels(b, L)
    _bead(b, 'bead', L - 0.0100, top1 - 0.0002)
    # sling eye on the bottom rib
    b.box('eye_base', (0.0070, 0.0140, 0.0040), (0, 0.3600, -0.0128), mat='metal', bevel=0.0010)
    b.tube('eye', 0.0058, 0.0036, 0.0030, (0, 0.3600, -0.0190), axis='X', mat='metal', segs=20)


@part(id="double_barrel_long", name="710 mm Fowling Barrels, Vent Rib", slot="barrel", fits=["double"],
      mods=dict(spread=-0.22, range=0.30, velocity=0.06, recoil=-0.08, mobility=-0.09, adsTime=0.12, loudness=-0.04),
      desc="Twenty-eight-inch tubes under a raised ventilated rib with a short accessory rail at the breech: tight "
           "patterns a long way out, slow through doorways.")
def double_barrel_long(b):
    L = 0.710
    top0, top1 = _barrels(b, L, rib='vent')
    rz0, rz1 = 0.0213, tube_r(L) + 0.0062            # top of the raised rib, breech / muzzle
    y0 = 0.0940

    def rz(y):
        return rz0 + (rz1 - rz0) * (y - y0) / (L - 0.004 - y0)
    # rail block at the breech
    b.loft('rail_base', [S(0.0030, 0.0150, 0.0100, 0.0012, 0.0070), S(0.0940, 0.0150, 0.0100, 0.0012, 0.0070),
                         S(0.1040, 0.0100, 0.0060, 0.0012, 0.0080)], mat='metal', bevel=0.0005, segs=3, interp=0)
    b.rail('rib_rail', 0.0800, (0, 0.0120, rz0 - 0.0095))
    b.loft('rib', [S(y0, 0.0090, 0.0026, 0.0006, rz(y0) - 0.0013), S(L * 0.5, 0.0084, 0.0026, 0.0006, rz(L * 0.5) - 0.0013),
                   S(L - 0.0040, 0.0076, 0.0026, 0.0006, rz(L - 0.004) - 0.0013)], mat='metal', bevel=0.0004, segs=2, interp=1)
    posts = []
    n = 14
    for i in range(n):
        y = y0 + 0.0080 + (L - 0.012 - y0 - 0.0160) * i / (n - 1)
        zb = tube_r(y) * 0.45
        zt = rz(y) - 0.0020
        posts.append(((0.0042, 0.0130, zt - zb), (0, y, (zt + zb) / 2)))
    _boxes(b, 'posts', posts, mat='metal', bevel=0.0006)
    # matting lines across the rib
    _boxes(b, 'matting', [((0.0070, 0.0010, 0.0005), (0, y0 + 0.012 + i * 0.0200, rz(y0 + 0.012 + i * 0.0200) + 0.0001))
                          for i in range(30)], mat='metal')
    _bead(b, 'bead_mid', y0 + (L - y0) * 0.5, rz(y0 + (L - y0) * 0.5) - 0.0002, r=0.0013, mat='bare')
    _bead(b, 'bead', L - 0.0110, rz(L - 0.011) - 0.0002, r=0.0020)
    b.socket('optic', (0, 0.0520, rz0), slot='optic', tags=['pic'], default=None, label='Rib Optic')
    b.box('eye_base', (0.0070, 0.0140, 0.0040), (0, 0.5200, -0.0124), mat='metal', bevel=0.0010)
    b.tube('eye', 0.0058, 0.0036, 0.0030, (0, 0.5200, -0.0186), axis='X', mat='metal', segs=20)


# ---------------------------------------------------------------------------- chamber loads ("magazines")
# Part space: origin between the two chamber mouths, shells extend -Z (the socket turns that onto the bore, +Y).
def _zl(pts):
    return [(-a, r) for (a, r) in reversed(pts)]


def _shell(b, i, x, hull, head, head_len=0.0128, nose=None):
    nm = 'round_%d' % i
    brass = [(0.0, 0.0086), (0.0004, 0.0101), (0.0013, 0.0101), (0.0015, 0.0098), (head_len, 0.0098),
             (head_len + 0.0002, 0.0094)]
    b.lathe(nm + '_head', _zl(brass), loc=(x, 0, 0), axis='Z', mat=head, segs=24, node=nm)
    if nose:
        hp = [(head_len - 0.0008, 0.0096), (0.0600, 0.0097), (0.0612, 0.0090), (0.0614, 0.0078)]
        b.lathe(nm + '_slug', _zl([(0.0590, 0.0080), (0.0640, 0.0080), (0.0670, 0.0070), (0.0690, 0.0050), (0.0698, 0.0020)]),
                loc=(x, 0, 0), axis='Z', mat=nose, segs=20, node=nm)
    else:
        hp = [(head_len - 0.0008, 0.0096), (0.0680, 0.0097), (0.0694, 0.0090), (0.0700, 0.0070), (0.0697, 0.0030),
              (0.0694, 0.0001)]
    b.lathe(nm + '_hull', _zl(hp), loc=(x, 0, 0), axis='Z', mat=hull, segs=24, node=nm)
    # hull ribs
    b.lathe(nm + '_ribs', _zl([(0.0200, 0.0098), (0.0204, 0.0099), (0.0216, 0.0099), (0.0220, 0.0098)]), loc=(x, 0, 0),
            axis='Z', mat=hull, segs=24, node=nm)
    b.cyl(nm + '_primer', 0.0030, 0.0006, (x, 0, 0.0001), axis='Z', mat='copper' if head == 'brass' else 'brass',
          segs=16, bevel=0, node=nm)
    b.tube(nm + '_pring', 0.0052, 0.0044, 0.0004, (x, 0, 0.0001), axis='Z', mat=head, segs=20, bevel=0, node=nm)


@part(id="double_shells_buck", name="Two 00 Buckshot Shells", slot="magazine", fits=["double"], mods={},
      props=dict(magSize=2, reloadTime=2.3, visibleRounds=2),
      desc="A pair of red paper-hull 00 buck shells, nine pellets apiece, dropped straight into the chambers.")
def double_shells_buck(b):
    _shell(b, 0, BX, 'lacquer', 'brass')
    _shell(b, 1, -BX, 'lacquer', 'brass')


@part(id="double_shells_slug", name="Two Cupped Long-Range Shells", slot="magazine", fits=["double"],
      mods=dict(spread=-0.45, range=0.45, velocity=0.10, recoil=0.14, loudness=0.05, adsTime=0.03),
      props=dict(magSize=2, reloadTime=2.5, visibleRounds=2),
      desc="High-brass magnum loads with the shot held in a slug-like cup: the pattern stays tight far past normal "
           "buckshot range, and the gun kicks accordingly.")
def double_shells_slug(b):
    _shell(b, 0, BX, 'secondary', 'bare', head_len=0.0230, nose='metal')
    _shell(b, 1, -BX, 'secondary', 'bare', head_len=0.0230, nose='metal')


# ---------------------------------------------------------------------------- forends
# Forend space: origin on the bore plane at the knuckle face (gun y = FE_Y).
def _channels(b, target, y0=-0.012, y1=0.250):
    for s in (1, -1):
        b.cut(target, b.cyl('chan', 0.0141, y1 - y0, (s * BX, (y0 + y1) / 2, 0), axis='Y', r2=0.0122, segs=32, bevel=0))
    return target


def _iron(b, w0, w1, bot0, bot1, top=-0.0105):
    """Steel forend iron: concave seat on the action knuckle, barrel channels on top."""
    iron = b.loft('iron', [S(-0.0070, w0, top - bot0, 0.004, (top + bot0) / 2, rt=0.001),
                           S(0.0100, w0, top - bot0, 0.004, (top + bot0) / 2, rt=0.001),
                           S(0.0240, w1, top - bot1, 0.006, (top + bot1) / 2, rt=0.001)], mat='metal', bevel=0.0006,
                  segs=4, interp=1)
    b.cut(iron, b.cyl('seat', KN_R + 0.0003, 0.08, (0, KN_Y - FE_Y, KN_Z), axis='X', segs=32, bevel=0))
    _channels(b, iron)
    return iron


@part(id="double_fe_splinter", name="Walnut Splinter Forend", slot="handguard", fits=["double"], mods={},
      desc="Slim English splinter of oiled walnut with a push-rod latch at the tip: just enough wood to keep "
           "fingers off hot steel.")
def double_fe_splinter(b):
    _iron(b, 0.0480, 0.0400, -0.0335, -0.0310)
    SPL = [(0.0200, -0.0105, -0.0318, 0.0410, 0.001, 0.009), (0.0600, -0.0100, -0.0300, 0.0410, 0.001, 0.010),
           (0.1150, -0.0095, -0.0265, 0.0370, 0.001, 0.009), (0.1550, -0.0095, -0.0215, 0.0310, 0.001, 0.007),
           (0.1690, -0.0095, -0.0170, 0.0240, 0.001, 0.004)]
    wood = _wood(b, 'wood', SPL)
    _channels(b, wood)
    _sleeve(b, 'chk', SPL, 0.0400, 0.1300, (0.085, -0.020), top_in=0.0030, n=20)
    # push-rod latch at the tip
    b.loft('tip', [S(0.1660, 0.0200, 0.0090, 0.003, -0.0150), S(0.1730, 0.0170, 0.0080, 0.003, -0.0145)], mat='metal',
           bevel=0.0006, segs=3, interp=0)
    b.cyl('rod', 0.0030, 0.0060, (0, 0.1760, -0.0148), axis='Y', mat='bare', segs=16, bevel=0.0006)
    # oval escutcheon under the belly
    b.cyl('escut', 0.0062, 0.0010, (0, 0.0900, -0.0283), axis='Z', mat='brass', segs=20, bevel=0.0003)
    b.screw('iron_scr', (0, 0.0100, -0.0335), axis='-Z', r=0.0028, height=0.0010, kind='slot')
    b.fx('hand_l', (0, 0.0850, -0.0290))


@part(id="double_fe_beaver", name="Walnut Beavertail Forend", slot="handguard", fits=["double"],
      mods=dict(recoil=-0.06, spread=-0.04, mobility=-0.03, adsTime=0.04),
      desc="Wide beavertail that wraps up both tubes and fills the hand, with a lever latch in the belly: steadier "
           "on the second barrel, bulkier to carry.")
def double_fe_beaver(b):
    _iron(b, 0.0500, 0.0500, -0.0340, -0.0345, top=-0.0090)
    BVT = [(0.0200, -0.0080, -0.0345, 0.0540, 0.003, 0.012), (0.0500, -0.0045, -0.0368, 0.0620, 0.003, 0.015),
           (0.1100, -0.0040, -0.0350, 0.0620, 0.003, 0.015), (0.1520, -0.0060, -0.0300, 0.0560, 0.003, 0.013),
           (0.1700, -0.0085, -0.0230, 0.0460, 0.002, 0.009)]
    wood = _wood(b, 'wood', BVT)
    _channels(b, wood)
    _sleeve(b, 'chk', BVT, 0.0420, 0.1360, (0.089, -0.021), top_in=0.0060, n=22)
    # finger groove along the top edge of each cheek
    for s in (1, -1):
        b.cut(wood, b.stadium('groove', 0.1100, 0.0046, 0.0030, (s * 0.0312, 0.0880, -0.0072), long='Y', deep='X'))
    # ebony tip
    tip = _wood(b, 'tip', [(0.1685, -0.0083, -0.0236, 0.0470, 0.002, 0.009), (0.1760, -0.0090, -0.0200, 0.0420, 0.002, 0.008),
                            (0.1820, -0.0095, -0.0165, 0.0340, 0.002, 0.005)], mat='secondary', interp=1)
    _channels(b, tip)
    # lever latch let into the belly
    b.loft('latch_plate', [S(0.0500, 0.0120, 0.0020, 0.0006, -0.0362), S(0.0580, 0.0150, 0.0020, 0.0006, -0.0360),
                           S(0.1020, 0.0150, 0.0020, 0.0006, -0.0349), S(0.1100, 0.0110, 0.0020, 0.0006, -0.0344)],
           mat='metal', bevel=0.0004, segs=3, interp=1)
    b.loft('latch', [S(0.0640, 0.0080, 0.0030, 0.0012, -0.0370), S(0.0920, 0.0070, 0.0026, 0.0012, -0.0362),
                     S(0.0980, 0.0060, 0.0022, 0.0010, -0.0357)], mat='bare', bevel=0.0, segs=3, interp=1)
    b.screw('iron_scr', (0, 0.0100, -0.0345), axis='-Z', r=0.0028, height=0.0010, kind='slot')
    b.fx('hand_l', (0, 0.0880, -0.0360))


# ---------------------------------------------------------------------------- stocks
# Stock space: origin at the centre of the stock head (gun (0, -0.055, -0.015)).
HEAD = [(0.0, 0.0205, -0.0215, 0.0500, 0.010, 0.010), (-0.0200, 0.0175, -0.0228, 0.0440, 0.012, 0.012)]


def _swivel(b, y, z):
    b.cyl('stud', 0.0028, 0.0080, (0, y, z + 0.0020), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0072, 0.0050, 0.0030, (0, y, z - 0.0060), axis='X', mat='metal', segs=20)


@part(id="double_stock_english", name="Straight English Walnut Stock", slot="stock", fits=["double"], mods={},
      desc="Straight-hand walnut stock with a checkered wrist and a thin horn butt plate, built to slide the hand "
           "between two triggers.")
def double_stock_english(b):
    keys = HEAD + [(-0.0450, 0.0135, -0.0240, 0.0370, 0.014, 0.014), (-0.0900, 0.0050, -0.0300, 0.0340, 0.015, 0.015),
                   (-0.1400, -0.0040, -0.0440, 0.0370, 0.014, 0.016), (-0.2300, -0.0120, -0.0780, 0.0420, 0.014, 0.018),
                   (-0.3300, -0.0210, -0.1180, 0.0440, 0.015, 0.018), (-0.3650, -0.0240, -0.1320, 0.0440, 0.014, 0.016)]
    _wood(b, 'stock', keys)
    _sleeve(b, 'chk', keys, -0.1150, -0.0560, (-0.085, -0.012), top_in=0.0050)
    b.loft('butt', [S(-0.3700, 0.0410, 0.1040, 0.014, -0.0780), S(-0.3680, 0.0436, 0.1076, 0.015, -0.0780),
                    S(-0.3645, 0.0440, 0.1080, 0.015, -0.0780)], mat='secondary', bevel=0.0, segs=5, interp=0)
    for z in (-0.0440, -0.1120):
        b.screw('butt_scr%d' % int(-z * 1e4), (0, -0.3700, z), axis='-Y', r=0.0030, height=0.0008, kind='slot')
    # silver initial oval let into the belly
    b.cyl('oval', 0.0060, 0.0012, (0, -0.2500, -0.0868), axis='Z', mat='bare', segs=20, bevel=0.0003, rot=(22, 0, 0))
    _swivel(b, -0.3000, -0.1070)
    b.fx('hand_r', (0, -0.0740, -0.0080), rot=(-68, 0, 0))


PG_RAKE = 32.0
_PGR = math.radians(PG_RAKE)
PG_TOP = (-0.0760, -0.0150)


def _pg(t, s=0.0, x=0.0):
    """Point on the pistol grip: t down its axis, s forward of the axis (stock space)."""
    return (x, PG_TOP[0] - t * math.sin(_PGR) + s * math.cos(_PGR), PG_TOP[1] - t * math.cos(_PGR) - s * math.sin(_PGR))


@part(id="double_stock_pistol", name="Pistol-Grip Walnut Stock, Recoil Pad", slot="stock", fits=["double"],
      mods=dict(recoil=-0.12, spread=-0.05, adsTime=0.05, mobility=-0.03),
      desc="Full pistol-grip stock with a raised comb, a steel grip cap and a thick ventilated rubber pad that takes "
           "the sting out of two quick barrels.")
def double_stock_pistol(b):
    keys = HEAD + [(-0.0450, 0.0135, -0.0250, 0.0375, 0.014, 0.014), (-0.0900, 0.0050, -0.0400, 0.0350, 0.015, 0.015),
                   (-0.1250, 0.0020, -0.0620, 0.0370, 0.013, 0.016), (-0.1600, 0.0065, -0.0640, 0.0400, 0.014, 0.017),
                   (-0.2500, 0.0050, -0.0880, 0.0440, 0.015, 0.018), (-0.3250, 0.0030, -0.1160, 0.0450, 0.015, 0.018),
                   (-0.3400, 0.0020, -0.1220, 0.0450, 0.015, 0.017)]
    _wood(b, 'stock', keys)
    rot = (-(90.0 + PG_RAKE), 0, 0)
    loc = (0, PG_TOP[0], PG_TOP[1])
    GK = [(0.0, 0.0200, -0.0200, 0.0330, 0.014, 0.014), (0.0300, 0.0215, -0.0195, 0.0345, 0.015, 0.015),
          (0.0600, 0.0220, -0.0200, 0.0370, 0.016, 0.016), (0.0840, 0.0243, -0.0203, 0.0385, 0.015, 0.015)]
    _wood(b, 'grip', GK, loc=loc, rot=rot)
    b.loft('grip_cap', [S(0.0835, 0.0390, 0.0450, 0.015, 0.0020), S(0.0868, 0.0380, 0.0440, 0.015, 0.0020),
                        S(0.0880, 0.0350, 0.0410, 0.014, 0.0020)], loc=loc, rot=rot, mat='metal', segs=6, interp=0)
    c = _pg(0.058, 0.0)
    _sleeve(b, 'chk', GK, 0.0360, 0.0790, (c[1], c[2]), top_in=0, n=12, loc=loc, rot=rot)
    # cheek swell on the left of the comb
    b.loft('cheek', [S(-0.3000, 0.0100, 0.0380, 0.005, -0.0200, x=-0.0195), S(-0.2300, 0.0150, 0.0440, 0.007, -0.0220, x=-0.0190),
                     S(-0.1700, 0.0100, 0.0340, 0.005, -0.0180, x=-0.0180)], mat='wood', segs=5, interp=3)
    # white-line spacer and ventilated pad
    b.loft('spacer', [S(-0.3425, 0.0452, 0.1242, 0.016, -0.0600), S(-0.3398, 0.0452, 0.1242, 0.016, -0.0600)], mat='bare',
           segs=5, interp=0)
    pad = b.loft('pad', [S(-0.3660, 0.0400, 0.1180, 0.014, -0.0600), S(-0.3620, 0.0440, 0.1230, 0.016, -0.0600),
                         S(-0.3420, 0.0450, 0.1240, 0.016, -0.0600)], mat='rubber', segs=5, interp=1)
    for k in range(-3, 4):
        b.cut(pad, b.stadium('vent', 0.0120, 0.0046, 0.06, (0, -0.3520, -0.0600 + k * 0.0150), long='Y', deep='X'))
    _swivel(b, -0.2800, -0.0990)
    b.fx('hand_r', _pg(0.046, 0.0), rot=(-PG_RAKE, 0, 0))


@part(id="double_stock_birdshead", name="Sawn Bird's-Head Grip", slot="stock", fits=["double"],
      mods=dict(recoil=0.35, spread=0.25, mobility=0.12, adsTime=-0.15),
      desc="The stock cut off behind the wrist and rasped into a bird's-head knob: hides under a coat, and every "
           "shot tries to leave your hand.")
def double_stock_birdshead(b):
    keys = HEAD + [(-0.0450, 0.0135, -0.0250, 0.0380, 0.014, 0.014), (-0.0750, 0.0060, -0.0340, 0.0360, 0.016, 0.016),
                   (-0.1000, -0.0080, -0.0560, 0.0370, 0.017, 0.017), (-0.1200, -0.0280, -0.0850, 0.0380, 0.018, 0.018),
                   (-0.1340, -0.0520, -0.1000, 0.0360, 0.017, 0.017), (-0.1410, -0.0720, -0.1020, 0.0280, 0.013, 0.013),
                   (-0.1440, -0.0810, -0.0990, 0.0180, 0.008, 0.008)]
    _wood(b, 'stock', keys)
    _sleeve(b, 'chk', keys, -0.1220, -0.0600, (-0.092, -0.035), top_in=0.0060, n=20)
    # lanyard ring through the knob
    b.cyl('ring_stud', 0.0032, 0.0090, (0, -0.1300, -0.0990), axis='Z', mat='metal', segs=14, bevel=0.0006)
    b.tube('ring', 0.0085, 0.0064, 0.0024, (0, -0.1300, -0.1100), axis='X', mat='bare', segs=24)
    b.fx('hand_r', (0, -0.0950, -0.0380), rot=(-45, 0, 0))
