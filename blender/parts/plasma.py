"""Plasma platform (group `plasma`): the Helion Forge PX-9 "Kiln", a heavy short plasma rifle (fictional).

A magnetic accelerator with coil rings around an open bore throws glowing bolts out of an armoured chamber housing; the
fuel canister screws in from below, ahead of the trigger guard.

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    chamber  y [-0.142, 0]      66 mm wide, z [-0.040, 0.040]; side armour plates, chamber window, heat vents
    rear     y [-0.300, -0.125] 50 mm wide, z [-0.030, 0.040]; injector block (anim_bolt) on the right
    rail     top surface z = 0.0495
    lower    y [-0.282, -0.118] z [-0.050, -0.024], 38 mm wide, flat underside for the ar_grip socket at y = -0.212
    well     y [-0.134, 0]      z [-0.072, -0.034], 60 mm wide; canister axis at y = -0.085, socket z = -0.037,
             lock ring down to z = -0.076 (canister neck is 39 mm long, 22.5 mm radius)
    front    accelerator seat ring r = 36 mm; forend cradle clears r = 39 mm around the bore
    stock    socket (0, -0.300, 0.005); interface 50 x 70 mm
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

W_R, W_C = 0.050, 0.066
RAIL_TOP = 0.0495
BODY_L = 0.300
WELL_Y, WELL_Z = -0.085, -0.037
NECK = 0.039            # canister neck length (socket to shoulder)
NECK_R = 0.0225
SEAT_R = 0.0362         # accelerator breech ring
CHAN_R = 0.0390         # forend channel radius
FORE_L = 0.130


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


def _rev(b, name, loops, axis='Y', loc=(0, 0, 0), mat='metal', segs=40, bevel=0.0, node=None):
    """Hollow solids of revolution in one mesh: each loop is a closed polygon [(along_axis, radius), ...].
    Segment count is used as given (the library would raise it), so rings stay cheap."""
    bm = bmesh.new()
    for pts in loops:
        rings = [[bm.verts.new((rad * math.cos(2 * math.pi * i / segs), rad * math.sin(2 * math.pi * i / segs), z))
                  for i in range(segs)] for (z, rad) in pts]
        n = len(rings)
        for k in range(n):
            a, c = rings[k], rings[(k + 1) % n]
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((a[i], a[j], c[j], c[i]))
    return b._add(name, bm, loc, (0, 0, 0), mat, bevel, node, pre=lib._AXIS[axis])


def _rr(a0, a1, r0, r1, c=0.0008):
    """Ring cross-section from radius r0 to r1 between a0 and a1, outer corners chamfered by c."""
    return [(a0, r0), (a0, r1 - c), (a0 + c, r1), (a1 - c, r1), (a1, r1 - c), (a1, r0)]


def _radial(R, a, y):
    """Point at radius R around the bore, angle a degrees from +Z toward +X."""
    ra = math.radians(a)
    return (R * math.sin(ra), y, R * math.cos(ra))


def _hex(b, name, locs, axis='X', r=0.0024, h=0.0014, mat='metal'):
    """Cheap hex bolt heads standing on a +/-axis face. locs = centres of the head bases."""
    neg = axis.startswith('-')
    d = _AX[axis[-1]] * (-1 if neg else 1)
    return _cyls(b, name, [(r, h, tuple(Vector(p) + d * (h / 2))) for p in locs], axis=axis[-1], mat=mat, segs=6,
                 bevel=0.0)


# ---------------------------------------------------------------------------- receiver
@part(id="plasma_receiver", name="Helion PX-9 Kiln Receiver", slot="receiver",
      base={"class": "energy", "action": "auto", "projectile": "plasma", "blast": 1.2, "gravity": 0,
            "damage": 60, "fireRate": 300, "recoil": 1.6, "spread": 1.0, "adsTime": 0.32, "mobility": 0.86,
            "range": 120, "velocity": 160, "loudness": 0.9, "modes": ["auto", "semi"],
            "caliber": "PLASMA CANISTER"},
      props=dict(platform="PLASMA", boltTravel=0.025),
      desc="Armoured plasma chamber housing with louvred heat vents, a glowing chamber window, coolant lines and a "
           "sliding injector block; the fuel canister screws in from below ahead of the trigger guard.")
def plasma_receiver(b):
    # ================= rear body and chamber shell
    b.loft('rear', [S(-0.2940, 0.0460, 0.0660, 0.004, 0.005, rt=0.009), S(-0.2880, W_R, 0.0700, 0.004, 0.005, rt=0.010),
                    S(-0.2000, W_R, 0.0700, 0.004, 0.005, rt=0.010), S(-0.1250, W_R, 0.0700, 0.004, 0.005, rt=0.010)],
           bevel=0.0008, segs=5, interp=1)
    rear = b.objs[-1]
    shell = b.loft('chamber', [S(-0.1420, W_R, 0.0700, 0.006, 0.005, rt=0.010), S(-0.1290, W_C, 0.0800, 0.012),
                               S(-0.1220, W_C, 0.0800, 0.012), S(-0.0700, W_C, 0.0800, 0.012),
                               S(-0.0140, W_C, 0.0800, 0.012), S(-0.0080, W_C, 0.0800, 0.012),
                               S(0.0, 0.0600, 0.0740, 0.014)], bevel=0.0008, segs=5, interp=1)
    b.loft('end_plate', [S(-0.3000, 0.0470, 0.0670, 0.005, 0.005, rt=0.009), S(-0.2985, W_R, 0.0700, 0.005, 0.005, rt=0.010),
                         S(-0.2925, W_R + 0.0012, 0.0712, 0.005, 0.005, rt=0.010)], mat='metal', bevel=0.0006,
           segs=5, interp=0)

    # bolted side armour (one profile through the body, proud of both sides)
    plate_o = [(-0.1250, -0.0310), (-0.0180, -0.0310), (-0.0095, -0.0225), (-0.0095, 0.0225), (-0.0180, 0.0310),
               (-0.1250, 0.0310), (-0.1310, 0.0250), (-0.1310, -0.0250)]
    plate = b.profile('armour', _fillet(plate_o, 0.0015, 2), W_C + 0.0050, round=0.0016, bevel=0.0007)
    PX = W_C / 2 + 0.0025                       # armour outer face

    def side_cuts():
        items = []
        for s in (1, -1):
            items.append((0.0360, 0.0180, 0.0230, (s * 0.0365, -0.1010, 0.0060), 'Y', 'X'))        # chamber window
            for i in range(4):                                                                       # heat vents
                items.append((0.0440, 0.0078, 0.0230, (s * 0.0365, -0.0660 + i * 0.0146, 0.0040), 'Z', 'X', (-22, 0, 0)))
        return _slots(b, 'side_cuts', items, segs=4)
    for tg in (shell, plate):
        b.cut(tg, side_cuts())
    # dark liner, copper heat-exchanger fins behind the vents
    b.box('liner', (0.0505, 0.1100, 0.0520), (0, -0.0680, 0.0040), mat='metal', bevel=0)
    _boxes(b, 'fins', [((0.0550, 0.0640, 0.0016), (0, -0.0440, -0.0200 + i * 0.0080)) for i in range(7)], mat='copper',
           bevel=0.0)
    # glowing plasma chamber behind each window, wrapped in pinch coils, under a barred bezel
    _cyls(b, 'plasma', [(0.0080, 0.0330, (s * 0.0240, -0.1010, 0.0060)) for s in (1, -1)], axis='Y', mat='emit', segs=20)
    _cyls(b, 'pinch', [(0.0092, 0.0030, (s * 0.0240, -0.1010 + k * 0.0115, 0.0060)) for s in (1, -1) for k in (-1, 0, 1)],
          axis='Y', mat='copper', segs=18, bevel=0.0)
    for s in (1, -1):
        bz = b.stadium('bezel%d' % s, 0.0430, 0.0250, 0.0018, (s * (PX + 0.0006), -0.1010, 0.0060), 'Y', 'X', mat='metal',
                       bevel=0.0005)
        b.cut(bz, b.stadium('bz_in', 0.0360, 0.0180, 0.01, (s * PX, -0.1010, 0.0060), 'Y', 'X'))
    _boxes(b, 'win_bars', [((0.0016, 0.0022, 0.0200), (s * (PX + 0.0004), -0.1010 + k * 0.0090, 0.0060))
                           for s in (1, -1) for k in (-1, 1)], mat='metal', bevel=0.0)
    for s in (1, -1):
        ax = 'X' if s > 0 else '-X'
        _hex(b, 'arm_bolts%d' % s, [(s * PX, y, z) for (y, z) in ((-0.1240, 0.0255), (-0.1240, -0.0255), (-0.0195, 0.0255),
                                                                   (-0.0195, -0.0255), (-0.0780, 0.0265), (-0.0780, -0.0265))],
             axis=ax, r=0.0026, h=0.0015)
    # louvre lips above each vent (raised, catch the wear mask)
    _boxes(b, 'louvres', [((0.0018, 0.0030, 0.0440), (s * (PX + 0.0002), -0.0660 + i * 0.0146 - 0.0056, 0.0040), (-22, 0, 0))
                          for s in (1, -1) for i in range(4)], bevel=0.0005)

    # accelerator seat ring at the front face
    seat = _rev(b, 'seat', [_rr(-0.0120, 0.0, 0.0285, SEAT_R, 0.0010)], segs=48)
    b.cut(seat, _boxes(b, 'seat_n', [((0.0060, 0.0050, 0.0050), _radial(SEAT_R, a, -0.0060), (0, a, 0))
                                     for a in range(30, 360, 60)]))
    b.cyl('breech_face', 0.0290, 0.0020, (0, -0.0012, 0), mat='metal', segs=32, bevel=0)

    b.rail('top_rail', 0.280, (0, -0.2900, 0.0400))
    # raised strakes under the rail on the rear body, relief panels in the trigger housing
    for s in (1, -1):
        b.loft('strake%d' % s, [S(-0.2860, 0.0030, 0.0050, 0.0012, 0.0318, x=s * 0.0246),
                                S(-0.2780, 0.0046, 0.0064, 0.0016, 0.0318, x=s * 0.0252),
                                S(-0.1560, 0.0046, 0.0064, 0.0016, 0.0318, x=s * 0.0252),
                                S(-0.1480, 0.0030, 0.0050, 0.0012, 0.0318, x=s * 0.0246)], bevel=0.0005, segs=3, interp=0)

    # ================= injector block (right): slides in a pocket behind the chamber
    b.cut(rear, b.profile('inj_pocket', _fillet([(-0.2180, -0.0010), (-0.1445, -0.0010), (-0.1445, 0.0250),
                                                 (-0.2180, 0.0250)], 0.003, 3), 0.016, loc=(0.0250, 0, 0), bevel=0))
    b.box('pocket_liner', (0.0010, 0.0730, 0.0250), (0.0172, -0.1812, 0.0120), mat='metal', bevel=0)
    _cyls(b, 'inj_rods', [(0.0024, 0.0730, (0.0205, -0.1812, z)) for z in (0.0055, 0.0185)], axis='Y', mat='bare',
          segs=12)
    inj = b.loft('injector', [S(-0.1830, 0.0090, 0.0220, 0.0022, 0.0120, x=0.0222),
                              S(-0.1800, 0.0096, 0.0230, 0.0022, 0.0120, x=0.0222),
                              S(-0.1470, 0.0096, 0.0230, 0.0022, 0.0120, x=0.0222)],
                 mat='bare', bevel=0.0, node='anim_bolt', segs=3, interp=0)
    b.cut(inj, _boxes(b, 'inj_serr', [((0.0030, 0.0014, 0.0180), (0.0270, -0.1560 - i * 0.0034, 0.0120))
                                       for i in range(6)]))
    b.box('inj_lug', (0.0070, 0.0100, 0.0090), (0.0292, -0.1740, 0.0120), mat='metal', bevel=0.0012, node='anim_bolt')
    b.box('inj_mark', (0.0006, 0.0030, 0.0200), (0.0271, -0.1500, 0.0120), mat='accent', bevel=0, node='anim_bolt')

    # ================= coolant lines
    # left: twin copper lines from a rear manifold into the chamber shell
    _cyls(b, 'cool_l', [(0.0030, 0.1220, (-0.0282, -0.1940, z)) for z in (0.0225, 0.0100)], axis='Y', mat='copper',
          segs=14)
    _cyls(b, 'cool_fit', [(0.0050, 0.0080, (-0.0282, y, z)) for z in (0.0225, 0.0100) for y in (-0.1375, -0.2500)],
          axis='Y', mat='metal', segs=6, bevel=0.0)
    b.loft('manifold', [S(-0.2740, 0.0070, 0.0240, 0.002, 0.0162, x=-0.0262), S(-0.2700, 0.0090, 0.0270, 0.003, 0.0162, x=-0.0270),
                        S(-0.2540, 0.0090, 0.0270, 0.003, 0.0162, x=-0.0270)], bevel=0.0006, segs=3, interp=0)
    b.box('cool_clamp', (0.0086, 0.0080, 0.0240), (-0.0270, -0.1950, 0.0162), mat='metal', bevel=0.0010)
    _hex(b, 'cool_scr', [(-0.0313, -0.1950, 0.0162), (-0.0315, -0.2640, 0.0162)], axis='-X', r=0.0020)
    # right: ribbed return hose under the injector pocket
    _cyls(b, 'hose', [(0.0036, 0.1180, (0.0282, -0.1960, -0.0130))], axis='Y', mat='rubber', segs=14)
    _cyls(b, 'hose_ribs', [(0.0041, 0.0020, (0.0282, -0.2420 + i * 0.0115, -0.0130)) for i in range(9)], axis='Y',
          mat='rubber', segs=12, bevel=0.0)
    _cyls(b, 'hose_fit', [(0.0052, 0.0090, (0.0282, y, -0.0130)) for y in (-0.1380, -0.2540)], axis='Y', mat='bare',
          segs=6, bevel=0.0005)
    b.loft('hose_block', [S(-0.2740, 0.0070, 0.0130, 0.002, -0.0130, x=0.0262), S(-0.2700, 0.0090, 0.0150, 0.003, -0.0130, x=0.0270),
                          S(-0.2560, 0.0090, 0.0150, 0.003, -0.0130, x=0.0270)], bevel=0.0006, segs=3, interp=0)

    # charge read-out (left rear): bezel with four pips
    b.box('led_bezel', (0.0014, 0.0300, 0.0080), (-0.0252, -0.2200, -0.0120), mat='metal', bevel=0.0005)
    _boxes(b, 'led', [((0.0010, 0.0050, 0.0040), (-0.0259, -0.2305 + i * 0.0070, -0.0120)) for i in range(4)], mat='emit')

    # ================= lower: trigger housing with a flat underside for the grip
    lo_pts = [(-0.1180, -0.0240), (-0.2820, -0.0240), (-0.2820, -0.0400), (-0.2740, -0.0500), (-0.1180, -0.0500)]
    lower = b.profile('lower', _fillet(lo_pts, [0, 0, 0.003, 0.003, 0]), 0.0380, round=0.0030, bevel=0.0008)
    b.cut(lower, _slots(b, 'lo_relief', [(0.0420, 0.0100, 0.0020, (s * 0.0190, -0.1700, -0.0437), 'Y', 'X') for s in (1, -1)],
                        segs=4))
    guard = b.profile('guard', _fillet([(-0.1380, -0.0480), (-0.1380, -0.0770), (-0.1500, -0.0890), (-0.1960, -0.0890),
                                        (-0.2100, -0.0640), (-0.2100, -0.0480)], [0, 0.003, 0.006, 0.006, 0.004, 0]),
                      0.0130, round=0.0028, bevel=0.0007)
    b.cut(guard, b.profile('guard_in', _fillet([(-0.1440, -0.0460), (-0.1440, -0.0750), (-0.1525, -0.0838),
                                                (-0.1935, -0.0838), (-0.2040, -0.0630), (-0.2040, -0.0460)], 0.004),
                           0.03, bevel=0))
    trig = [(-0.1720, -0.0490), (-0.1810, -0.0490), (-0.1830, -0.0580), (-0.1815, -0.0670), (-0.1765, -0.0740),
            (-0.1725, -0.0750), (-0.1748, -0.0690), (-0.1758, -0.0600), (-0.1728, -0.0520)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0060, mat='metal', round=0.0010, bevel=0.0004)
    # ambi selector above the grip, pins
    sel = [(-0.2440, -0.0398), (-0.2290, -0.0390), (-0.2245, -0.0365), (-0.2290, -0.0340), (-0.2440, -0.0342)]
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0056, 0.0030, (s * 0.0202, -0.2400, -0.0370), axis='X', mat='metal', segs=14,
              bevel=0.0005)
        b.profile('sel_lever%d' % s, _fillet(sel, 0.0012, 2), 0.0026, loc=(s * 0.0226, 0, 0), mat='metal', bevel=0.0005)
    b.cyl('sel_dot', 0.0012, 0.0008, (0.0192, -0.2180, -0.0370), axis='X', mat='accent', segs=10, bevel=0)
    for (y, z, r) in ((-0.1300, -0.0340, 0.0024), (-0.1700, -0.0340, 0.0020), (-0.2700, -0.0340, 0.0024)):
        _cyls(b, 'boss', [(r + 0.0022, 0.0012, (s * 0.0190, y, z)) for s in (1, -1)], mat='primary', segs=14, bevel=0.0)
        _cyls(b, 'pin', [(r, 0.0406, (0, y, z))], mat='bare', segs=12)
    # sling loop under the tail
    _rev(b, 'sling', [_rr(-0.0025, 0.0025, 0.0058, 0.0085, 0.0008)], axis='X', loc=(0, -0.2890, -0.0300), segs=20)

    # ================= canister well
    well = b.loft('well', [S(-0.1340, 0.0440, 0.0160, 0.005, -0.0400), S(-0.1240, 0.0600, 0.0380, 0.008, -0.0530),
                           S(-0.1180, 0.0600, 0.0380, 0.008, -0.0530), S(-0.0120, 0.0600, 0.0380, 0.008, -0.0530),
                           S(-0.0060, 0.0600, 0.0380, 0.008, -0.0530), S(0.0, 0.0560, 0.0340, 0.008, -0.0520)],
                  bevel=0.0008, segs=5, interp=1)
    b.cut(well, b.cyl('well_bore', 0.0236, 0.0400, (0, WELL_Y, -0.0560), axis='Z', segs=40, bevel=0))
    for s in (1, -1):
        b.cut(well, b.profile('well_panel', _fillet([(-0.1140, -0.0625), (-0.0560, -0.0625), (-0.0560, -0.0440),
                                                     (-0.1140, -0.0440)], 0.0025, 2), 0.003, loc=(s * 0.0300, 0, 0), bevel=0))
    ring = _rev(b, 'lock_ring', [[(0.0025, 0.0236), (0.0025, 0.0292), (-0.0017, 0.0292), (-0.0025, 0.0284), (-0.0025, 0.0236)]],
                axis='Z', loc=(0, WELL_Y, -0.0735), segs=48)
    b.cut(ring, _boxes(b, 'ring_n', [((0.0050, 0.0050, 0.0030), (0.0292 * math.sin(math.radians(a)), WELL_Y + 0.0292 * math.cos(math.radians(a)), -0.0745),
                                      (0, 0, -a)) for a in range(0, 360, 30)]))
    # canister release lever (left) and feed-line elbow (right front)
    rl = b.profile('can_rel', _fillet([(-0.0500, -0.0480), (-0.0240, -0.0465), (-0.0200, -0.0530), (-0.0240, -0.0600),
                                       (-0.0500, -0.0580)], 0.002, 2), 0.0030, loc=(-0.0312, 0, 0), mat='metal', bevel=0.0005)
    b.cut(rl, _boxes(b, 'rel_serr', [((0.0012, 0.0012, 0.0110), (-0.0328, -0.0270 - i * 0.0030, -0.0530)) for i in range(4)]))
    b.cyl('rel_pivot', 0.0034, 0.0050, (-0.0312, -0.0460, -0.0530), axis='X', mat='bare', segs=14, bevel=0.0005)
    _cyls(b, 'feed', [(0.0028, 0.0300, (0.0318, -0.0400, -0.0530))], axis='Y', mat='copper', segs=12)
    _cyls(b, 'feed_fit', [(0.0046, 0.0070, (0.0318, y, -0.0530)) for y in (-0.0520, -0.0260)], axis='Y', mat='metal',
          segs=6, bevel=0.0004)
    for s in (1, -1):
        _hex(b, 'well_scr%d' % s, [(s * 0.0300, -0.1200, -0.0470), (s * 0.0300, -0.0100, -0.0470)],
             axis='X' if s > 0 else '-X', r=0.0022)

    # ================= markings
    b.text('m_model', "HELION PX-9", 0.0046, (W_R / 2, -0.2530, 0.0130), side='right')
    b.text('m_name', "KILN", 0.0050, (-W_R / 2, -0.2250, 0.0020), side='left')
    b.text('m_fuel', "PLASMA CANISTER", 0.0030, (0.0286, WELL_Y, -0.0532), side='right')
    b.text('m_serial', "HF 09317", 0.0030, (-0.0286, -0.0900, -0.0532), side='left')
    b.text('m_hot', "HOT", 0.0030, (PX, -0.1130, -0.0245), side='right')
    b.text('m_safe', "S", 0.0028, (0.0192, -0.2180, -0.0430), side='right')
    b.text('m_fire', "F", 0.0028, (0.0192, -0.2570, -0.0370), side='right')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['plasma'], default='plasma_accel_std', label='Accelerator')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['plasma'], default='plasma_fore_guard', label='Forend')
    b.socket('magazine', (0, WELL_Y, WELL_Z), slot='magazine', tags=['plasma'], default='plasma_can_24',
             label='Canister')
    b.socket('stock', (0, -BODY_L, 0.005), slot='stock', tags=['plasma'], default='plasma_stock_fixed')
    b.socket('grip', (0, -0.2120, -0.0500), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('optic', (0, -0.1700, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.0280, -0.1650, 0.0120))
    b.fx('sight', (0, -0.2700, RAIL_TOP + 0.0165))
    b.fx('hand_l', (0, 0.0550, -0.0720))


# ---------------------------------------------------------------------------- accelerators
def _accel(b, L, bore, coil, coils, core_end=None, glow_slots=True):
    """Open-bore accelerator: breech ring, core tube with a glowing liner, coil packs, power bus on top.
    Core wall is 8 mm; the liner shows through slots cut between the coils."""
    tube = bore + 0.008
    ce = core_end if core_end is not None else L
    core = _rev(b, 'core', [[(0.010, bore), (0.010, tube), (ce - 0.001, tube), (ce, tube - 0.001), (ce, bore)]], segs=40)
    br = _rev(b, 'breech', [_rr(0.0, 0.0130, bore, SEAT_R, 0.0012)], segs=48)
    b.cut(br, _boxes(b, 'br_n', [((0.0060, 0.0060, 0.0050), _radial(SEAT_R, a, 0.0065), (0, a, 0))
                                 for a in range(0, 360, 60)]))
    rs = (SEAT_R + tube) / 2 + 0.001
    _rev(b, 'breech_step', [[(0.0125, tube - 0.001), (0.0125, rs), (0.0175, rs), (0.0200, tube + 0.0015), (0.0200, tube - 0.001)]],
         mat='primary', segs=40)
    # glow: liner inside the wall and a plug at the breech so the bore is not see-through
    _rev(b, 'glow', [[(0.012, bore - 0.0008), (0.012, bore + 0.0020), (ce - 0.022, bore + 0.0020), (ce - 0.022, bore - 0.0008)]],
         mat='emit', segs=32)
    b.cyl('glow_plug', bore, 0.0030, (0, 0.0115, 0), mat='emit', segs=12, bevel=0)
    if glow_slots:
        edges = [0.019] + list(coils) + [ce - 0.006]
        items = []
        for y0, y1 in zip(edges, edges[1:]):
            a0 = y0 + (0.0125 if y0 in coils else 0.004)
            a1 = y1 - (0.0125 if y1 in coils else 0.004)
            if a1 - a0 < 0.012:
                continue
            for a in (55, 125, 235, 305):
                items.append((a1 - a0, 0.0064, 0.0140, _radial(tube, a, (a0 + a1) / 2), 'Y', 'Z', (0, a, 0)))
        if items:
            b.cut(core, _slots(b, 'core_slots', items, segs=3))
    if coils:
        _rev(b, 'windings', [_rr(y - 0.0080, y + 0.0080, tube - 0.0005, coil - 0.0016, 0.0014) for y in coils], mat='copper', segs=40)
        _rev(b, 'flanges', [_rr(y + s * 0.0095 - 0.0015, y + s * 0.0095 + 0.0015, tube - 0.0005, coil, 0.0007)
                            for y in coils for s in (-1, 1)], segs=40)
        _boxes(b, 'wind_breaks', [((0.0030, 0.0164, 0.0020), _radial(coil - 0.0014, a, y), (0, a, 0))
                                  for y in coils for a in (60, 180, 300)], mat='metal')
        for i, y in enumerate(coils):
            b.box('term%d' % i, (0.0150, 0.0150, 0.0070), (0, y, coil + 0.0010), mat='secondary', bevel=0.0012)
        _hex(b, 'term_s', [(s * 0.0045, y, coil + 0.0045) for y in coils for s in (1, -1)], axis='Z', r=0.0018, mat='bare')
        y0, y1 = 0.004, coils[-1]
        b.box('bus', (0.0080, y1 - y0, 0.0048), (0, (y0 + y1) / 2, coil + 0.0012), mat='secondary', bevel=0.0010)
        _cyls(b, 'bus_wire', [(0.0014, y1 - y0 - 0.004, (s * 0.0058, (y0 + y1) / 2, coil - 0.0004)) for s in (1, -1)],
              axis='Y', mat='accent', segs=8)
    b.fx('muzzle', (0, L, 0))
    return core, tube


@part(id="plasma_accel_std", name="PX Tri-Coil Accelerator", slot="barrel", fits=["plasma"], mods={},
      desc="Standard 190 mm accelerator: three coil packs around a 32 mm open bore with a four-prong emitter crown.")
def plasma_accel_std(b):
    L = 0.190
    core, tube = _accel(b, L, 0.016, 0.0340, [0.0440, 0.0900, 0.1360], core_end=L - 0.010)
    y = L - 0.010
    _rev(b, 'crown', [_rr(y - 0.0140, y, 0.0165, tube + 0.0050, 0.0012)], mat='primary', segs=40)
    _rev(b, 'crown_lip', [_rr(y - 0.0005, y + 0.0025, 0.0175, tube + 0.0020, 0.0006)], mat='bare', segs=40)
    _boxes(b, 'prongs', [((0.0070, 0.0240, 0.0050), _radial(tube + 0.0028, a, y - 0.0020), (0, a, 0))
                         for a in (45, 135, 225, 315)], mat='metal', bevel=0.0012)
    _boxes(b, 'prong_tips', [((0.0040, 0.0030, 0.0030), _radial(tube + 0.0010, a, L - 0.0015), (0, a, 0))
                             for a in (45, 135, 225, 315)], mat='emit')


@part(id="plasma_accel_short", name="PX Scattermouth Accelerator", slot="barrel", fits=["plasma"],
      mods=dict(spread=0.28, range=-0.28, velocity=-0.14, adsTime=-0.09, mobility=0.05, recoil=0.06),
      desc="Stubby two-coil accelerator with a 42 mm bore and a castellated bell mouth: quick to point, sloppy at range.")
def plasma_accel_short(b):
    L = 0.130
    bore = 0.0210
    core, tube = _accel(b, L, bore, 0.0368, [0.0450, 0.0860], core_end=L - 0.004)
    _rev(b, 'bell_a', [_rr(L - 0.0250, L - 0.0130, bore + 0.0005, tube + 0.0040, 0.0012)], mat='primary', segs=48)
    bell = _rev(b, 'bell_b', [_rr(L - 0.0130, L, bore + 0.0020, tube + 0.0072, 0.0012)], segs=48)
    b.cut(bell, _boxes(b, 'bell_n', [((0.0070, 0.0080, 0.0200), _radial(tube + 0.0040, a, L - 0.0010), (0, a, 0))
                                     for a in range(0, 360, 45)]))
    _rev(b, 'bell_glow', [[(L - 0.0120, bore + 0.0004), (L - 0.0120, bore + 0.0022), (L - 0.0080, bore + 0.0022), (L - 0.0080, bore + 0.0004)]],
         mat='emit', segs=32)


@part(id="plasma_accel_long", name="PX Lance Focused Accelerator", slot="barrel", fits=["plasma"],
      mods=dict(range=0.32, velocity=0.22, spread=-0.26, adsTime=0.13, mobility=-0.07, recoil=0.05),
      desc="Long 280 mm accelerator that squeezes the bolt through a narrow finned throat and a stand-off containment "
           "ring: flat, fast and tight, and noticeably nose-heavy.")
def plasma_accel_long(b):
    L = 0.280
    bore = 0.0120
    core, tube = _accel(b, L, bore, 0.0310, [0.0420, 0.0840, 0.1260], core_end=L - 0.020)
    # cooling fins on the throat
    _rev(b, 'fins', [_rr(0.1488 + i * 0.0085, 0.1512 + i * 0.0085, tube - 0.0005, tube + 0.0062 - 0.0004 * i, 0.0006)
                     for i in range(7)], segs=32)
    ye = L - 0.020
    _rev(b, 'tip', [_rr(ye - 0.0120, ye, bore + 0.0005, tube + 0.0030, 0.0010)], mat='primary', segs=40)
    _rev(b, 'tip_lip', [_rr(ye - 0.0005, ye + 0.0025, bore + 0.0015, tube, 0.0006)], mat='bare', segs=40)
    # containment ring on four struts
    yr = L - 0.0120
    _rev(b, 'ring', [[(yr - 0.0080, 0.0338), (yr - 0.0080, 0.0386), (yr - 0.0066, 0.0400), (yr + 0.0066, 0.0400),
                      (yr + 0.0080, 0.0386), (yr + 0.0080, 0.0338), (yr + 0.0072, 0.0330), (yr - 0.0072, 0.0330)]],
         mat='primary', segs=48)
    _rev(b, 'ring_glow', [[(yr - 0.0030, 0.0322), (yr - 0.0030, 0.0334), (yr + 0.0030, 0.0334), (yr + 0.0030, 0.0322)]],
         mat='emit', segs=48)
    _rev(b, 'ring_bands', [_rr(yr + s * 0.0058 - 0.0013, yr + s * 0.0058 + 0.0013, 0.0340, 0.0408, 0.0006) for s in (-1, 1)],
         segs=48)
    r0, r1 = tube + 0.0010, 0.0345
    _boxes(b, 'struts', [((0.0050, 0.0260, r1 - r0), _radial((r0 + r1) / 2, a, yr - 0.0100), (0, a, 0))
                         for a in (45, 135, 225, 315)], mat='metal', bevel=0.0010)
    _boxes(b, 'ring_caps', [((0.0100, 0.0120, 0.0030), _radial(0.0408, a, yr), (0, a, 0)) for a in (45, 135, 225, 315)],
           mat='secondary', bevel=0.0010)


# ---------------------------------------------------------------------------- forends
def _forend(b, mat, r=0.012):
    body = b.loft('body', [S(0.0, 0.0580, 0.0400, r, -0.0490, rt=0.002), S(0.0060, 0.0660, 0.0460, r, -0.0490, rt=0.002),
                           S(0.0120, 0.0660, 0.0460, r, -0.0490, rt=0.002), S(0.0900, 0.0660, 0.0460, r, -0.0490, rt=0.002),
                           S(0.1180, 0.0620, 0.0320, r * 0.8, -0.0420, rt=0.002),
                           S(FORE_L, 0.0560, 0.0240, r * 0.6, -0.0380, rt=0.002)], mat=mat, bevel=0.0008, segs=6, interp=1)
    b.cut(body, b.cyl('chan', CHAN_R, 0.2, (0, 0.06, 0), axis='Y', segs=56, bevel=0))
    # heat shield lining the cradle
    sh = b.tube('shield', CHAN_R + 0.0002, CHAN_R - 0.0012, FORE_L - 0.008, (0, FORE_L / 2, 0), mat='bare', segs=56, bevel=0)
    b.cut(sh, b.box('sh_cut', (0.2, 0.3, 0.1), (0, 0.06, 0.0255), bevel=0))
    b.cut(sh, _slots(b, 'sh_holes', [(0.0200, 0.0060, 0.0200, (x, 0.0200 + i * 0.0300, -CHAN_R), 'Y', 'Z')
                                     for x in (-0.0090, 0.0090) for i in range(4)], segs=4))
    # rear seat band against the canister well
    b.loft('seat', [S(0.0, 0.0600, 0.0200, 0.006, -0.0600, rt=0.002), S(0.0080, 0.0676, 0.0220, 0.007, -0.0605, rt=0.002),
                    S(0.0140, 0.0676, 0.0220, 0.007, -0.0605, rt=0.002)], mat='metal', bevel=0.0006, segs=4, interp=0)
    return body


@part(id="plasma_fore_guard", name="PX Ribbed Heat Guard", slot="handguard", fits=["plasma"],
      mods=dict(recoil=-0.05, adsTime=0.02),
      desc="Insulated cradle under the accelerator with deep grip ribs and a hooked hand stop to pull the gun in.")
def plasma_fore_guard(b):
    body = _forend(b, 'secondary')
    _slots(b, 'ribs', [(0.0800 - i * 0.0060, 0.0044, 0.0040, (s * 0.0326, 0.0560 - i * 0.0030, -0.0350 - i * 0.0085), 'Y', 'X')
                       for s in (1, -1) for i in range(4)], mat='secondary', bevel=0.0008, segs=4)
    # hand stop
    hs = [(0.0760, -0.0700), (0.1120, -0.0600), (0.1220, -0.0900), (0.1150, -0.0990), (0.1040, -0.0960), (0.0940, -0.0780)]
    b.profile('stop', _fillet(hs, [0, 0, 0.005, 0.004, 0.004, 0.010]), 0.0300, mat='secondary', round=0.0070, bevel=0.0)
    b.profile('stop_core', _fillet([(0.1090, -0.0640), (0.1170, -0.0640), (0.1215, -0.0880), (0.1160, -0.0900)], 0.002, 2),
              0.0318, mat='metal', round=0.0020, bevel=0.0005)
    # underside vents with a steel insert
    b.cut(body, _slots(b, 'vents', [(0.0260, 0.0050, 0.0080, (0, 0.0240 + i * 0.0110, -0.0720), 'X', 'Z') for i in range(4)]))
    for s in (1, -1):
        _hex(b, 'scr%d' % s, [(s * 0.0338, 0.0110, -0.0605), (s * 0.0330, 0.1000, -0.0400)], axis='X' if s > 0 else '-X',
             r=0.0022)
    b.fx('hand_l', (0, 0.0500, -0.0720))


@part(id="plasma_fore_rail", name="PX Slotted Accessory Forend", slot="handguard", fits=["plasma"],
      mods=dict(mobility=-0.02, adsTime=0.03, spread=-0.03),
      desc="Square alloy cradle with slotted flats underneath and on both sides for rails and accessories.")
def plasma_fore_rail(b):
    body = _forend(b, 'primary', r=0.005)
    cuts = [(0.0320, 0.0072, 0.0060, (0, 0.0300 + i * 0.0420, -0.0720), 'Y', 'Z') for i in range(2)]
    cuts += [(0.0320, 0.0072, 0.0100, (s * 0.0330, 0.0300 + i * 0.0420, -0.0500), 'Y', 'X') for s in (1, -1) for i in range(2)]
    # shallow relief panel around the side slots, then the slots themselves over a dark liner
    b.cut(body, _slots(b, 'relief', [(0.0860, 0.0170, 0.0024, (s * 0.0330, 0.0510, -0.0500), 'Y', 'X') for s in (1, -1)]))
    b.cut(body, _slots(b, 'mlok', cuts))
    b.box('liner', (0.0568, 0.0800, 0.0254), (0, 0.0510, -0.0567), mat='metal', bevel=0)
    # raised stiffening strakes along the upper edges and lightening scallops
    for s in (1, -1):
        b.loft('strake%d' % s, [S(0.0160, 0.0030, 0.0070, 0.0012, -0.0320, x=s * 0.0332),
                                S(0.0220, 0.0044, 0.0080, 0.0015, -0.0320, x=s * 0.0336),
                                S(0.0900, 0.0044, 0.0080, 0.0015, -0.0320, x=s * 0.0336),
                                S(0.1000, 0.0030, 0.0060, 0.0012, -0.0320, x=s * 0.0326)], bevel=0.0005, segs=3, interp=0)
        _hex(b, 'scr%d' % s, [(s * 0.0338, 0.0110, -0.0605), (s * 0.0330, 0.0100 + 0.0420 + 0.0090, -0.0640),
                              (s * 0.0318, 0.1080, -0.0420)], axis='X' if s > 0 else '-X', r=0.0022)
    b.loft('nose', [S(FORE_L - 0.0100, 0.0570, 0.0100, 0.003, -0.0470, rt=0.001), S(FORE_L - 0.0020, 0.0570, 0.0100, 0.003, -0.0440, rt=0.001),
                    S(FORE_L + 0.0020, 0.0520, 0.0080, 0.003, -0.0440, rt=0.001)], mat='metal', bevel=0.0006, segs=3, interp=0)
    b.socket('rail_bottom', (0, 0.0510, -0.0720), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.socket('rail_left', (-0.0330, 0.0510, -0.0500), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (0.0330, 0.0510, -0.0500), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.fx('hand_l', (0, 0.0550, -0.0720))


# ---------------------------------------------------------------------------- canisters
def _canister(b, R, Lb, label, win):
    """Fuel canister hanging straight down from the socket: 39 mm neck inside the well, shoulder, body of radius R and
    length Lb, glowing level windows on both sides. win = (z_top, z_bottom) of the windows relative to the shoulder."""
    z0 = -NECK                                  # shoulder plane (underside of the lock ring)
    neck = b.cyl('neck', NECK_R, NECK + 0.004, (0, 0, -(NECK + 0.004) / 2), axis='Z', mat='metal', segs=40, bevel=0.0012)
    b.cut(neck, b.cyl('port', 0.0090, 0.010, (0, 0, 0), axis='Z', segs=24, bevel=0))
    b.cyl('valve', 0.0050, 0.0060, (0, 0, -0.0045), axis='Z', mat='brass', segs=16, bevel=0.0006)
    _boxes(b, 'lugs', [((0.0060, 0.0030, 0.0050), (0.0222 * math.sin(math.radians(a)), 0.0222 * math.cos(math.radians(a)), -0.0120),
                        (0, 0, -a)) for a in (0, 120, 240)], mat='bare', bevel=0.0006)
    _rev(b, 'seal', [_rr(-0.0295, -0.0265, NECK_R - 0.001, NECK_R + 0.0006, 0.0005)], axis='Z', mat='accent', segs=36)
    # shoulder collar and body
    b.lathe('shoulder', [(z0 - 0.0170, R - 0.0005), (z0 - 0.0160, R + 0.0012), (z0 - 0.0090, R + 0.0012),
                         (z0 - 0.0020, 0.0290), (z0 - 0.0002, 0.0275)], axis='Z', mat='metal', segs=48, bevel=0.0)
    zb = z0 - Lb
    body = b.lathe('body', [(zb, R - 0.0080), (zb + 0.0030, R - 0.0025), (zb + 0.0080, R), (z0 - 0.0150, R)], axis='Z',
                   mat='primary', segs=56, bevel=0.0)
    wt, wb = z0 - win[0], z0 - win[1]
    wl, wc = wt - wb, (wt + wb) / 2
    b.cut(body, _slots(b, 'win', [(wl, 0.0110, 0.0120, (s * R, 0, wc), 'Z', 'X') for s in (1, -1)]))
    b.cyl('fuel', R - 0.0046, wl - 0.002, (0, 0, wc), axis='Z', mat='emit', segs=40, bevel=0)
    for s in (1, -1):
        fr = b.stadium('win_fr%d' % s, wl + 0.0070, 0.0180, 0.0050, (s * (R - 0.0018), 0, wc), 'Z', 'X', mat='metal',
                       bevel=0.0006)
        b.cut(fr, b.stadium('fr_in', wl, 0.0110, 0.02, (s * R, 0, wc), 'Z', 'X'))
    n = max(2, int(wl / 0.008))
    _boxes(b, 'ticks', [((0.0008, 0.0040 if i % 2 == 0 else 0.0026, 0.0008), (s * (R + 0.0002), -0.0125, wb + 0.004 + i * (wl - 0.008) / n))
                        for s in (1, -1) for i in range(n + 1)], mat='mark')
    # hoop bands, base bumper, drain plug
    _rev(b, 'bands', [_rr(z - 0.0025, z + 0.0025, R - 0.001, R + 0.0014, 0.0007) for z in (z0 - 0.0230, zb + 0.0160)],
         axis='Z', segs=48)
    b.lathe('bumper', [(zb - 0.0050, R - 0.0100), (zb - 0.0030, R - 0.0050), (zb + 0.0020, R - 0.0020), (zb + 0.0060, R + 0.0006),
                       (zb + 0.0090, R + 0.0006)], axis='Z', mat='rubber', segs=48)
    b.cyl('drain', 0.0060, 0.0030, (0, 0, zb - 0.0060), axis='Z', mat='metal', segs=6, bevel=0.0005)
    b.text('m_cap', label, 0.0050, (0, -R - 0.0001, zb + 0.0370), side='rear')
    return zb


@part(id="plasma_can_24", name="PX 24-Shot Fuel Canister", slot="magazine", fits=["plasma"], mods={},
      props=dict(magSize=24, reloadTime=2.4, visibleRounds=0),
      desc="Standard twist-lock canister of pressurised plasma fuel, good for 24 bolts, with a level window each side.")
def plasma_can_24(b):
    R = 0.0300
    zb = _canister(b, R, 0.0900, "24", (0.0310, 0.0600))
    # accent hazard band
    _rev(b, 'hazard', [_rr(zb + 0.0215, zb + 0.0250, R - 0.001, R + 0.0004, 0.0002)], axis='Z', mat='accent', segs=48)


@part(id="plasma_can_40", name="PX 40-Shot Pressure Canister", slot="magazine", fits=["plasma"],
      mods=dict(mobility=-0.06, adsTime=0.07, recoil=-0.03),
      props=dict(magSize=40, reloadTime=3.1, visibleRounds=0),
      desc="Fat high-pressure canister with a gauge and a guard cage: 40 bolts, heavier to swing and slower to swap.")
def plasma_can_40(b):
    R = 0.0340
    zb = _canister(b, R, 0.1120, "40", (0.0300, 0.0700))
    _rev(b, 'hazard', [_rr(zb + 0.0225, zb + 0.0265, R - 0.001, R + 0.0004, 0.0002)], axis='Z', mat='accent', segs=48)
    # pressure gauge on the right, below the level window
    zg = zb + 0.0260
    b.cyl('g_stem', 0.0045, 0.0060, (R + 0.0010, 0, zg), axis='X', mat='brass', segs=6, bevel=0.0005)
    b.cyl('g_body', 0.0120, 0.0070, (R + 0.0065, 0, zg), axis='X', mat='metal', segs=32, bevel=0.0010)
    _rev(b, 'g_rim', [_rr(R + 0.0094, R + 0.0118, 0.0100, 0.0124, 0.0006)], axis='X', loc=(0, 0, zg), mat='bare', segs=32)
    b.cyl('g_face', 0.0100, 0.0010, (R + 0.0100, 0, zg), axis='X', mat='mark', segs=32, bevel=0)
    _boxes(b, 'g_ticks', [((0.0006, 0.0008, 0.0024), (R + 0.0106, 0.0078 * math.sin(math.radians(a)), zg + 0.0078 * math.cos(math.radians(a))),
                           (-a, 0, 0)) for a in range(-120, 121, 40)], mat='metal')
    b.box('g_zone', (0.0006, 0.0050, 0.0016), (R + 0.0106, 0.0052, zg + 0.0052), rot=(-45, 0, 0), mat='accent', bevel=0)
    b.box('g_needle', (0.0008, 0.0010, 0.0080), (R + 0.0110, 0.0018, zg + 0.0022), rot=(-38, 0, 0), mat='accent', bevel=0)
    b.cyl('g_hub', 0.0016, 0.0012, (R + 0.0110, 0, zg), axis='X', mat='metal', segs=10, bevel=0)
    # guard cage: three bare rods between the hoop bands on the front/rear/left
    z1, z2 = -NECK - 0.0230, zb + 0.0160
    _cyls(b, 'cage', [(0.0022, z1 - z2, ((R + 0.0030) * math.sin(math.radians(a)), (R + 0.0030) * math.cos(math.radians(a)), (z1 + z2) / 2))
                      for a in (30, 150, 210, 330)], axis='Z', mat='bare', segs=10)
    _boxes(b, 'cage_lugs', [((0.0070, 0.0060, 0.0056), ((R + 0.0022) * math.sin(math.radians(a)), (R + 0.0022) * math.cos(math.radians(a)), z),
                             (0, 0, -a)) for a in (30, 150, 210, 330) for z in (z1, z2)], mat='metal', bevel=0.0)


# ---------------------------------------------------------------------------- stocks
def _stock_base(b):
    """Block that seats on the receiver's steel end plate (50 x 70 mm, centred on the socket)."""
    base = b.loft('base', [S(0.0, W_R, 0.0700, 0.005, rt=0.010), S(-0.0060, W_R + 0.0010, 0.0710, 0.005, rt=0.010),
                           S(-0.0180, 0.0480, 0.0660, 0.008, rt=0.011), S(-0.0260, 0.0420, 0.0560, 0.011)],
                  bevel=0.0008, segs=5, interp=2)
    b.cut(base, _slots(b, 'base_rec', [(0.0380, 0.0080, 0.0024, (s * 0.0250, -0.0100, -0.0040), 'Z', 'X') for s in (1, -1)],
                       segs=4))
    for s in (1, -1):
        _hex(b, 'base_scr%d' % s, [(s * 0.0238, -0.0100, z) for z in (-0.0140, 0.0060)], axis='X' if s > 0 else '-X',
             r=0.0022)
    return base


@part(id="plasma_stock_fixed", name="PX Armoured Buffer Stock", slot="stock", fits=["plasma"],
      mods=dict(recoil=-0.18, spread=-0.08, adsTime=0.06, mobility=-0.04),
      desc="Fixed armoured butt riding on a sprung recoil buffer: soaks up the kick of each bolt at the cost of bulk.")
def plasma_stock_fixed(b):
    _stock_base(b)
    # recoil buffer: housing, bare piston, rubber bellows; lower guide rod
    zb = 0.0100
    b.lathe('buf_house', [(-0.0700, 0.0150), (-0.0685, 0.0172), (-0.0300, 0.0172), (-0.0270, 0.0190), (-0.0200, 0.0190)],
            mat='metal', segs=36)
    b.objs[-1].location.z = zb
    _rev(b, 'buf_ribs', [_rr(-0.0371 - i * 0.0070, -0.0349 - i * 0.0070, 0.0165, 0.0182, 0.0005) for i in range(4)],
         loc=(0, 0, zb), segs=32)
    b.cyl('buf_rod', 0.0085, 0.0420, (0, -0.0880, zb), axis='Y', mat='bare', segs=28)
    bel = [(-0.1000, 0.0100)]
    for i in range(7):
        bel += [(-0.0985 + i * 0.0042, 0.0130), (-0.0964 + i * 0.0042, 0.0106)]
    b.lathe('bellows', bel + [(-0.0690, 0.0130)], mat='rubber', segs=28)
    b.objs[-1].location.z = zb
    b.cyl('guide', 0.0050, 0.0900, (0, -0.0640, -0.0220), axis='Y', mat='bare', segs=20)
    b.cyl('guide_bush', 0.0076, 0.0120, (0, -0.0300, -0.0220), axis='Y', mat='metal', segs=6, bevel=0.0006)
    # butt body
    bo = [(-0.1000, 0.0350), (-0.2380, 0.0350), (-0.2380, -0.0920), (-0.2120, -0.0920), (-0.1000, -0.0340)]
    butt = b.profile('butt', _fillet(bo, [0.006, 0.004, 0.004, 0.010, 0.008]), 0.0460, round=0.0060, bevel=0.0008)
    b.cut(butt, b.profile('butt_hole', _fillet([(-0.1500, -0.0120), (-0.2160, -0.0120), (-0.2160, -0.0620), (-0.2060, -0.0680),
                                                (-0.1500, -0.0390)], 0.006), 0.08, bevel=0))
    # bolted armour plates over the upper half, cheek pad on top
    ap = [(-0.1080, 0.0290), (-0.2300, 0.0290), (-0.2300, 0.0020), (-0.1180, 0.0020), (-0.1080, 0.0100)]
    b.profile('butt_armour', _fillet(ap, 0.003, 2), 0.0500, round=0.0016, bevel=0.0007)
    for s in (1, -1):
        _hex(b, 'ap_scr%d' % s, [(s * 0.0250, y, z) for (y, z) in ((-0.1160, 0.0230), (-0.2230, 0.0230), (-0.2230, 0.0080),
                                                                   (-0.1700, 0.0080))], axis='X' if s > 0 else '-X', r=0.0024)
    b.loft('cheek', [S(-0.2260, 0.0340, 0.0080, 0.004, 0.0370), S(-0.2180, 0.0380, 0.0110, 0.005, 0.0380),
                     S(-0.1240, 0.0380, 0.0110, 0.005, 0.0380), S(-0.1120, 0.0320, 0.0070, 0.003, 0.0365)],
           mat='secondary', bevel=0.0, segs=4, interp=1)
    # buffer socket boss on the butt's front face
    b.lathe('buf_boss', [(-0.1090, 0.0130), (-0.1075, 0.0150), (-0.0990, 0.0150), (-0.0975, 0.0125)], mat='metal', segs=32)
    b.objs[-1].location.z = zb
    b.cyl('guide_boss', 0.0080, 0.0120, (0, -0.1040, -0.0220), axis='Y', mat='metal', segs=20, bevel=0.0008)
    # rubber butt pad with grooves, sling slot
    pad = b.profile('pad', _fillet([(-0.2380, 0.0360), (-0.2520, 0.0320), (-0.2540, -0.0300), (-0.2520, -0.0900),
                                    (-0.2380, -0.0930)], [0, 0.006, 0.02, 0.006, 0]), 0.0440, mat='rubber', round=0.0060,
                    bevel=0.0)
    b.cut(pad, _boxes(b, 'pad_gr', [((0.06, 0.0080, 0.0016), (0, -0.2540, -0.0750 + i * 0.0120)) for i in range(9)]))
    b.box('pad_plate', (0.0440, 0.0030, 0.1250), (0, -0.2385, -0.0285), mat='metal', bevel=0.0008)
    b.cut(butt, _slots(b, 'sling', [(0.0240, 0.0060, 0.08, (0, -0.2280, -0.0760), 'Z', 'X')]))
    b.text('m_buf', "BUFFER", 0.0030, (0.0251, -0.1500, 0.0235), side='right')


@part(id="plasma_stock_rod", name="PX Twin-Rod Collapsing Stock", slot="stock", fits=["plasma"],
      mods=dict(recoil=-0.07, spread=0.04, mobility=0.03, adsTime=-0.03),
      desc="Two steel rods and a padded shoulder block, shown extended: lighter and handier, with less to brace against.")
def plasma_stock_rod(b):
    _stock_base(b)
    rx, rz = 0.0150, 0.0160
    _cyls(b, 'sleeves', [(0.0082, 0.0340, (s * rx, -0.0330, rz)) for s in (1, -1)], axis='Y', mat='metal', segs=24,
          bevel=0.0008)
    _cyls(b, 'sleeve_lip', [(0.0096, 0.0050, (s * rx, -0.0500, rz)) for s in (1, -1)], axis='Y', mat='metal', segs=6,
          bevel=0.0006)
    _cyls(b, 'rods', [(0.0050, 0.1500, (s * rx, -0.1100, rz)) for s in (1, -1)], axis='Y', mat='bare', segs=20)
    _cyls(b, 'detents', [(0.0054, 0.0018, (s * rx, -0.0720 - i * 0.0240, rz)) for s in (1, -1) for i in range(4)],
          axis='Y', mat='metal', segs=20)
    # latch on top of the base
    lat = b.loft('latch', [S(-0.0060, 0.0200, 0.0050, 0.0018, 0.0362), S(-0.0200, 0.0200, 0.0056, 0.0020, 0.0340),
                           S(-0.0270, 0.0160, 0.0040, 0.0015, 0.0300)], mat='metal', bevel=0.0004, segs=3, interp=1)
    b.cut(lat, _boxes(b, 'lat_serr', [((0.022, 0.0012, 0.002), (0, -0.0090 - i * 0.0028, 0.0388 - i * 0.0004)) for i in range(4)]))
    # shoulder block: yoke around the rods, drop strut, padded plate
    bo = [(-0.1720, 0.0340), (-0.2000, 0.0360), (-0.2000, -0.0780), (-0.1860, -0.0780), (-0.1780, -0.0200), (-0.1720, -0.0060)]
    blk = b.profile('block', _fillet(bo, [0.004, 0.004, 0.004, 0.005, 0.012, 0.004]), 0.0460, round=0.0060, bevel=0.0008)
    b.cut(blk, _slots(b, 'blk_slot', [(0.0320, 0.0070, 0.08, (0, -0.1900, -0.0420), 'Z', 'X')]))
    b.loft('yoke', [S(-0.1560, 0.0420, 0.0150, 0.006, rz), S(-0.1640, 0.0460, 0.0200, 0.008, rz), S(-0.1760, 0.0460, 0.0220, 0.008, rz)],
           bevel=0.0007, segs=4, interp=1)
    # gusset under the yoke
    b.profile('gusset', _fillet([(-0.1500, 0.0100), (-0.1760, 0.0100), (-0.1830, -0.0300), (-0.1760, -0.0300)],
                                [0.002, 0, 0, 0.006], 3), 0.0140, round=0.0030, bevel=0.0006)
    pad = b.profile('pad', _fillet([(-0.2000, 0.0370), (-0.2130, 0.0330), (-0.2150, -0.0200), (-0.2130, -0.0760),
                                    (-0.2000, -0.0790)], [0, 0.006, 0.02, 0.006, 0]), 0.0440, mat='rubber', round=0.0060,
                    bevel=0.0)
    b.cut(pad, _boxes(b, 'pad_gr', [((0.06, 0.0080, 0.0016), (0, -0.2150, -0.0620 + i * 0.0120)) for i in range(8)]))
    for s in (1, -1):
        _hex(b, 'yk%d' % s, [(s * 0.0230, -0.1680, rz)], axis='X' if s > 0 else '-X', r=0.0024)
