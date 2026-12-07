"""Launcher platform (group `launcher`): the Torval RL6 "Drumfire", a six-shot 40 mm revolving grenade launcher.

Receiver space (metres): bore axis on z = 0, frame front face (barrel + forend sockets) at y = 0, +Y = muzzle.
    front block   y [-0.032, 0]        holds the barrel; z [-0.064, 0.040]
    cylinder      axis at z = CZ = -0.045 (the TOP chamber is in line with the bore), spans y [-0.139, -0.034],
                  radius 69 mm; the `magazine` socket sits ON the axis at its middle (y = CY)
    top strap     bridges the cylinder window, z [0.026, 0.040]; picatinny rail on top, top surface z = 0.0495
    recoil shield disc behind the cylinder, y [-0.156, -0.141]
    rear housing  y [-0.290, -0.150], z [-0.060, 0.040], 52 mm wide; flat underside for the ar_grip at y = GY
    stock         socket (0, -0.290, 0)
Barrels: origin = breech at the frame front face, 40 mm bore, extend +Y. Outer radius <= 26.2 mm for y < 0.098 so
         the forend bands clear every barrel.
Cylinders: origin on the axis at mid-length; axis along Y; grenades are nodes round_0.. (top first).
Forends (slot `handguard`): origin on the bore axis at the rear face; they hang under the barrel on two bands.
Stocks: origin = centre of the interface on the housing's rear face.
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

BC = 0.045                   # chamber bolt circle
CZ = -BC                     # cylinder axis height
CR = 0.069                   # cylinder radius
CLEN = 0.105
CY = -0.0865                 # cylinder mid point (socket)
CH_R = 0.0206                # chamber radius
BORE = 0.0203
WIN_F, WIN_R = -0.032, -0.141
H_F, H_R = -0.150, -0.290    # rear housing
HB, HT, HW = -0.060, 0.040, 0.052
LW = 0.044                   # width of the fire-control lower
RAIL_TOP = 0.0495
GY = -0.222                  # grip socket y (on the housing underside)
BAR_R = 0.0255               # barrel outer radius under the forend


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r=0.002, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def _vloft(b, name, secs, loc=(0, 0, 0), **kw):
    """Loft running along world Z (bottom to top). secs: (z, w, d, r[, yo])."""
    out = []
    for s in secs:
        z, w, d, r = s[:4]
        yo = s[4] if len(s) > 4 else 0.0
        out.append(dict(y=z, w=w, h=d, r=r, z=-yo))
    return b.loft(name, out, loc=loc, rot=(90, 0, 0), **kw)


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


def _radial(a, r, y, cz=0.0):
    """(loc, rot): point at angle a (radians, from +X toward +Z) and radius r about the Y axis; rot turns local Z
    onto the outward radial direction."""
    return (r * math.cos(a), y, cz + r * math.sin(a)), (0, 90.0 - math.degrees(a), 0)


def _sx(s):
    return 'X' if s > 0 else '-X'


# ============================================================================ RECEIVER
@part(id="launcher_receiver", name="Torval RL6 Drumfire Frame", slot="receiver",
      base={"class": "launcher", "action": "revolver", "feed": "cylinder", "projectile": "grenade", "blast": 5,
            "gravity": 1, "damage": 150, "fireRate": 140, "recoil": 3.4, "spread": 1.2, "adsTime": 0.34,
            "mobility": 0.82, "range": 150, "velocity": 75, "loudness": 0.9, "modes": ["semi"],
            "caliber": "40 MM"},
      props=dict(platform="LAUNCHER", boltTravel=0.012),
      desc="Six-shot revolving launcher frame: a spring-wound cylinder hangs under a bridging top strap between "
           "the barrel block and the fire-control housing, with a full-length top rail.")
def launcher_receiver(b):
    UB = -0.012                                  # underside of the wide upper body
    uh, uz = HT - UB, (HT + UB) / 2
    U = dict(rt=0.014, rb=0.004)
    hs = b.loft('housing', [S(H_R, HW - 0.004, uh - 0.004, z=uz, **U), S(H_R + 0.006, HW, uh, z=uz, **U),
                            S(-0.2000, HW, uh, z=uz, **U), S(H_F - 0.006, HW, uh, z=uz, **U),
                            S(H_F + 0.002, HW - 0.002, uh, z=uz, **U)], bevel=0.0008, segs=5, interp=1)
    # narrower fire-control lower: flat underside for the grip, swept up behind it
    lh, lz = (UB + 0.004) - HB, (UB + 0.004 + HB) / 2
    lo = b.loft('lower', [S(H_R + 0.002, LW - 0.006, lh - 0.016, 0.006, lz + 0.008),
                          S(-0.2740, LW, lh, 0.006, lz), S(-0.2720, LW, lh, 0.006, lz), S(-0.2000, LW, lh, 0.006, lz),
                          S(H_F - 0.004, LW, lh, 0.006, lz)], bevel=0.0008, segs=4, interp=1)
    b.loft('end_plate', [S(H_R - 0.0005, HW - 0.002, 0.074, z=0.0025, rt=0.013, rb=0.007),
                         S(H_R + 0.0015, HW + 0.002, 0.078, z=0.0025, rt=0.015, rb=0.008),
                         S(H_R + 0.0065, HW + 0.002, 0.078, z=0.0025, rt=0.015, rb=0.008)],
           mat='metal', bevel=0.0006, segs=5, interp=0)
    # recessed side panels on the lower (markings)
    lp = [(-0.2700, -0.0520), (-0.1640, -0.0520), (-0.1640, -0.0170), (-0.2700, -0.0170)]
    for s in (1, -1):
        b.cut(lo, b.profile('panel', _fillet(lp, 0.004, 3), 0.003, loc=(s * (LW / 2 + 0.0002), 0, 0), bevel=0))
    # raised spring-drive bulge on the upper flanks (layered over the body)
    for s in (1, -1):
        b.loft('drive%d' % s, [S(-0.2740, 0.006, 0.018, 0.003, 0.0150, x=s * 0.0245),
                               S(-0.2660, 0.010, 0.024, 0.005, 0.0150, x=s * 0.0250),
                               S(-0.2150, 0.010, 0.024, 0.005, 0.0150, x=s * 0.0250),
                               S(-0.2050, 0.006, 0.018, 0.003, 0.0150, x=s * 0.0245)], bevel=0.0005, segs=4, interp=1)
        for y in (-0.2630, -0.2180):
            b.screw('drv_scr%d_%d' % (s, int(-y * 1000)), (s * 0.0298, y, 0.0150), axis=_sx(s), r=0.0022,
                    height=0.0010, kind='torx')
    b.cut(hs, _slots(b, 'cock_slot', [(0.032, 0.0066, 0.010, (HW / 2, -0.1800, 0.0180), 'Y', 'X')]))
    b.box('slot_liner', (0.002, 0.030, 0.0056), (HW / 2 - 0.0045, -0.1800, 0.0180), mat='metal', bevel=0)

    # ================= cocking / indexing lever (anim_bolt), right side
    b.box('cock_arm', (0.012, 0.0070, 0.0050), (HW / 2 + 0.0020, -0.1700, 0.0180), mat='bare', bevel=0.0006,
          node='anim_bolt')
    kn = b.lathe('cock_knob', [(0.0, 0.0040), (0.0015, 0.0062), (0.0100, 0.0068), (0.0125, 0.0058), (0.0135, 0.0040)],
                 loc=(HW / 2 + 0.0065, -0.1700, 0.0180), axis='X', mat='metal', segs=20, node='anim_bolt')
    b.cut(kn, b.tube('knob_grv_t', 0.0080, 0.0062, 0.0012, (HW / 2 + 0.0120, -0.1700, 0.0180), axis='X', segs=20,
                     bevel=0))

    # ================= recoil shield
    sh = b.lathe('shield', [(-0.1560, 0.0400), (-0.1525, 0.0600), (-0.1495, 0.0665), (-0.1420, 0.0665),
                            (WIN_R, 0.0655)], loc=(0, 0, CZ), mat='primary', segs=72)
    b.cut(sh, b.tube('sh_groove', 0.0680, 0.0655, 0.0014, (0, -0.1458, CZ), segs=72, bevel=0))
    b.cyl('fp_bush', 0.0050, 0.0010, (0, WIN_R + 0.0003, 0), mat='bare', segs=16, bevel=0.0002)
    b.cyl('ratchet', 0.0140, 0.0016, (0, WIN_R + 0.0006, CZ), mat='bare', segs=24, bevel=0.0003)

    # ================= top strap + front block
    b.loft('strap', [S(H_F - 0.004, 0.046, 0.014, z=0.033, rt=0.006, rb=0.002),
                     S(WIN_F + 0.002, 0.046, 0.014, z=0.033, rt=0.006, rb=0.002)], bevel=0.0006, segs=4, interp=0)
    b.cut(b.objs[-1], _slots(b, 'strap_cuts', [(0.020, 0.0050, 0.060, (0, -0.1150 + i * 0.0290, 0.0320), 'Y', 'X')
                                               for i in range(3)]))
    BU = dict(rt=0.014, rb=0.022)
    blk = b.loft('block', [S(WIN_F, 0.060, 0.100, z=-0.012, **BU), S(WIN_F + 0.004, 0.064, 0.104, z=-0.012, **BU),
                           S(-0.004, 0.064, 0.104, z=-0.012, **BU), S(0.0, 0.060, 0.100, z=-0.012, **BU)],
                 bevel=0.0008, segs=6, interp=0)
    b.cut(blk, b.cyl('blk_bore', BORE + 0.0006, 0.05, (0, -0.016, 0), segs=40, bevel=0))
    for s in (1, -1):
        b.cut(blk, b.profile('blk_panel', _fillet([(-0.0265, -0.0420), (-0.0055, -0.0420), (-0.0055, 0.0180),
                                                   (-0.0265, 0.0180)], 0.003, 3), 0.003, loc=(s * 0.0322, 0, 0),
                             bevel=0))
        b.screw('blk_scr_a%d' % s, (s * 0.0306, -0.0160, 0.0120), axis=_sx(s), r=0.0026, height=0.0012, kind='hex')
        b.screw('blk_scr_b%d' % s, (s * 0.0306, -0.0160, -0.0360), axis=_sx(s), r=0.0026, height=0.0012, kind='hex')
    b.cyl('axis_pin', 0.0065, 0.130, (0, -0.0900, CZ), mat='bare', segs=20, bevel=0)
    # cylinder release latch (left side of the block)
    b.profile('latch', _fillet([(-0.0250, -0.0180), (-0.0070, -0.0180), (-0.0070, -0.0060), (-0.0200, -0.0040),
                                (-0.0250, -0.0080)], 0.002, 3), 0.0040, loc=(-0.0325, 0, 0), mat='metal',
              round=0.0012, bevel=0.0)
    _boxes(b, 'latch_ribs', [((0.0012, 0.0010, 0.0090), (-0.0348, -0.0100 - i * 0.0026, -0.0120)) for i in range(5)],
           mat='metal', bevel=0.0002)
    b.rail('top_rail', 0.280, (0, -0.2850, HT))

    # ================= trigger guard + trigger
    g_out = [(-0.1540, -0.0580), (-0.1540, -0.0940), (-0.1660, -0.1040), (-0.1960, -0.1040), (-0.2210, -0.0680),
             (-0.2210, -0.0580)]
    guard = b.profile('guard', _fillet(g_out, [0, 0.003, 0.008, 0.010, 0.004, 0]), 0.0140, round=0.0030, bevel=0.0006)
    g_in = [(-0.1620, -0.0540), (-0.1620, -0.0900), (-0.1690, -0.0980), (-0.1930, -0.0980), (-0.2140, -0.0670),
            (-0.2140, -0.0540)]
    b.cut(guard, b.profile('guard_hole', _fillet(g_in, [0, 0.003, 0.006, 0.008, 0.003, 0]), 0.03, bevel=0))
    trig = [(-0.1850, -0.0570), (-0.1940, -0.0570), (-0.1960, -0.0700), (-0.1940, -0.0800), (-0.1890, -0.0880),
            (-0.1855, -0.0885), (-0.1880, -0.0790), (-0.1890, -0.0690)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0070, mat='metal', round=0.0015, bevel=0.0004)

    # ================= pins, selector, sling point
    for (y, z, r) in ((-0.1760, -0.0300, 0.0020), (-0.2620, -0.0440, 0.0022)):
        _cyls(b, 'boss', [(r + 0.0022, 0.0012, (s * (LW / 2 - 0.0010), y, z)) for s in (1, -1)], mat='primary',
              segs=14, bevel=0.0004)
        _cyls(b, 'pin', [(r, LW - 0.0006, (0, y, z))], mat='bare', segs=12)
    _cyls(b, 'boss_u', [(0.0046, 0.0012, (s * HW / 2, -0.1620, 0.0020)) for s in (1, -1)], mat='primary', segs=14,
          bevel=0.0004)
    _cyls(b, 'pin_u', [(0.0024, HW + 0.0016, (0, -0.1620, 0.0020))], mat='bare', segs=12)
    sel = [(-0.2540, -0.0090), (-0.2360, -0.0080), (-0.2320, -0.0050), (-0.2360, -0.0020), (-0.2540, -0.0020)]
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0056, 0.0030, (s * (HW / 2 + 0.0012), -0.2500, -0.0055), axis='X', mat='metal',
              segs=16, bevel=0.0005)
        b.profile('sel_lever%d' % s, _fillet(sel, 0.0012, 2), 0.0026, loc=(s * (HW / 2 + 0.0036), 0, 0), mat='metal',
                  bevel=0.0005)
    b.cyl('sel_dot', 0.0012, 0.0008, (-HW / 2, -0.2285, -0.0055), axis='X', mat='accent', segs=10, bevel=0)
    b.tube('sling', 0.0075, 0.0048, 0.0040, (-0.0340, -0.0160, 0.0300), axis='X', mat='bare', segs=18,
                  bevel=0.0008)

    # ================= markings
    px = LW / 2 - 0.0013
    b.text('m_model', "TORVAL RL6", 0.0050, (px, -0.2300, -0.0290), side='right')
    b.text('m_cal', "40 MM  6 RD", 0.0030, (px, -0.2300, -0.0410), side='right')
    b.text('m_name', "DRUMFIRE", 0.0042, (-px, -0.2220, -0.0290), side='left')
    b.text('m_serial', "RL6-04417", 0.0026, (-px, -0.2220, -0.0410), side='left')
    b.text('m_safe', "S", 0.0030, (-HW / 2, -0.2220, -0.0055), side='left')
    b.text('m_wind', "WIND", 0.0024, (HW / 2 + 0.0050, -0.2400, 0.0150), side='right')

    # ================= sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['launcher'], default='launcher_barrel_std')
    b.socket('magazine', (0, CY, CZ), slot='magazine', tags=['launcher'], default='launcher_cyl_steel')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['launcher'], default='launcher_fg_vertical')
    b.socket('stock', (0, H_R, 0), slot='stock', tags=['launcher'], default='launcher_stock_fold')
    b.socket('grip', (0, GY, HB), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('optic', (0, -0.2150, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (CR + 0.004, CY, CZ))
    b.fx('sight', (0, -0.2150, RAIL_TOP + 0.014))
    b.fx('hand_l', (0, 0.050, -0.064))


# ============================================================================ BARRELS
def _barrel(b, L, tail, bore_tail=None, mat='metal', land_y=None):
    """Breech collar + tube to where `tail` (lathe points) takes over; open 40 mm bore with rifling lands."""
    pts = [(0.0, 0.0284), (0.0012, 0.0292), (0.0082, 0.0292), (0.0098, 0.0262), (0.0110, BAR_R)] + tail
    bar = b.lathe('barrel', pts, mat=mat, segs=48)
    bt = bore_tail or [(L + 0.002, BORE)]
    b.cut(bar, b.lathe('bore', [(-0.002, BORE)] + bt, segs=40))
    lands = []
    for k in range(12):
        loc, rot = _radial(math.radians(k * 30.0), BORE - 0.0001, land_y or L - 0.024)
        lands.append(((0.0030, 0.036, 0.0010), loc, rot))
    _boxes(b, 'lands', lands, mat='metal', bevel=0)
    return bar


def _grooves(b, target, ys, r, depth=0.0010, width=0.0014):
    for i, y in enumerate(ys):
        b.cut(target, b.tube('grv%d' % i, r + 0.003, r - depth, width, (0, y, 0), segs=48, bevel=0))


def _front_sight(b, y, base_r, h=0.016):
    fs = b.profile('fs', _fillet([(y - 0.012, base_r - 0.001), (y + 0.008, base_r - 0.001), (y + 0.005, base_r + h),
                                  (y - 0.003, base_r + h)], [0, 0, 0.0015, 0.0015], 2), 0.0050, mat='metal',
                   round=0.0012, bevel=0.0)
    b.box('fs_dot', (0.0052, 0.0010, 0.0030), (0, y - 0.0033, base_r + h - 0.0040), rot=(18, 0, 0), mat='accent',
          bevel=0.0002)
    return fs


@part(id="launcher_barrel_stub", name="RL6 Stub Barrel 4\"", slot="barrel", fits=["launcher"],
      mods=dict(velocity=-0.10, range=-0.20, spread=0.16, adsTime=-0.08, mobility=0.04, loudness=0.06),
      desc="Stubby smooth-walled tube with a reinforced muzzle ring: handy and quick, but the grenade leaves "
           "slower and scatters wider.")
def launcher_barrel_stub(b):
    L = 0.105
    bar = _barrel(b, L, [(L - 0.0200, BAR_R), (L - 0.0180, 0.0286), (L - 0.0020, 0.0286), (L, 0.0270)])
    _grooves(b, bar, [L - 0.0135, L - 0.0085], 0.0286)
    _front_sight(b, L - 0.0100, 0.0286, h=0.0100)
    b.text('mark', "40x46 LV", 0.0032, (BAR_R, 0.050, 0.0), side='right')
    b.fx('muzzle', (0, L, 0))


@part(id="launcher_barrel_std", name="RL6 Rifled Barrel 7\"", slot="barrel", fits=["launcher"],
      desc="Standard rifled tube with a flared, bell-mouth muzzle and a blade front sight.")
def launcher_barrel_std(b):
    L = 0.185
    bar = _barrel(b, L, [(0.1000, BAR_R), (0.1020, 0.0274), (0.1160, 0.0274), (0.1180, BAR_R), (L - 0.0400, BAR_R),
                         (L - 0.0260, 0.0272), (L - 0.0120, 0.0312), (L - 0.0030, 0.0338), (L, 0.0328)],
                  bore_tail=[(L - 0.0200, BORE), (L - 0.0060, 0.0240), (L + 0.002, 0.0290)], land_y=L - 0.0390)
    _grooves(b, bar, [0.1060, 0.1120], 0.0274)
    _grooves(b, bar, [0.1300 + i * 0.0050 for i in range(3)], BAR_R, depth=0.0008)
    _front_sight(b, 0.1090, 0.0274, h=0.0150)
    b.text('mark', "RL6  40x46", 0.0032, (BAR_R, 0.060, 0.0), side='right')
    b.fx('muzzle', (0, L, 0))


@part(id="launcher_barrel_long", name="RL6 Long Barrel 10\" Heat Sleeve", slot="barrel", fits=["launcher"],
      mods=dict(velocity=0.10, range=0.22, spread=-0.14, recoil=-0.05, adsTime=0.10, mobility=-0.05),
      desc="Long rifled tube under a perforated heat sleeve: flatter, tighter shots at the price of a "
           "nose-heavy swing.")
def launcher_barrel_long(b):
    L = 0.265
    bar = _barrel(b, L, [(L - 0.0180, BAR_R), (L - 0.0160, 0.0280), (L - 0.0020, 0.0280), (L, 0.0266)])
    _grooves(b, bar, [L - 0.0110, L - 0.0065], 0.0280)
    Y0, Y1, RS = 0.1040, 0.2380, 0.0320
    sl = b.tube('sleeve', RS, RS - 0.0022, Y1 - Y0, (0, (Y0 + Y1) / 2, 0), mat='primary', segs=56, bevel=0.0004)
    holes = []
    for k in range(8):
        a = math.radians(22.5 + k * 45.0)
        for i in range(4):
            loc, rot = _radial(a, RS - 0.001, Y0 + 0.0220 + i * 0.0300)
            holes.append((0.0220, 0.0085, 0.010, loc, 'Y', 'Z', rot))
    b.cut(sl, _slots(b, 'holes', holes, segs=5))
    for i, y in enumerate((Y0, Y1)):
        b.lathe('cap%d' % i, [(y - 0.0050, BAR_R + 0.0002), (y - 0.0030, RS + 0.0012), (y + 0.0030, RS + 0.0012),
                              (y + 0.0050, BAR_R + 0.0002)], mat='metal', segs=48)
    _front_sight(b, Y1 - 0.004, RS + 0.0010, h=0.0110)
    b.text('mark', "RL6-L", 0.0032, (BAR_R, 0.055, 0.0), side='right')
    b.fx('muzzle', (0, L, 0))


# ============================================================================ CYLINDERS
def _grenades(b, pos):
    h = CLEN / 2
    for i, (x, z) in enumerate(pos):
        node = 'round_%d' % i
        b.lathe('case%d' % i, [(-h + 0.0004, 0.0196), (-h + 0.0012, 0.0203), (-h + 0.0040, 0.0203),
                               (-h + 0.0046, 0.0197), (h - 0.0500, 0.0197)], loc=(x, 0, z), mat='bare', segs=20,
                node=node)
        b.lathe('band%d' % i, [(h - 0.0502, 0.0201), (h - 0.0440, 0.0201)], loc=(x, 0, z), mat='accent', segs=20,
                node=node)
        b.lathe('nose%d' % i, [(h - 0.0442, 0.0198), (h - 0.0380, 0.0198), (h - 0.0290, 0.0186), (h - 0.0200, 0.0152),
                               (h - 0.0130, 0.0100), (h - 0.0090, 0.0050), (h - 0.0075, 0.0006)], loc=(x, 0, z),
                mat='brass', segs=20, node=node)
        b.cyl('primer%d' % i, 0.0045, 0.0006, (x, -h + 0.0003, z), mat='brass', segs=12, bevel=0.0001, node=node)


def _cylinder(b, alloy=False):
    h = CLEN / 2
    R = CR
    mat = 'bare' if alloy else 'metal'
    body = b.lathe('cyl', [(-h, R - 0.0020), (-h + 0.0020, R), (h - 0.0050, R), (h - 0.0010, R - 0.0030),
                           (h, R - 0.0060)], mat=mat, segs=72)
    angs = [math.radians(90 + k * 60.0) for k in range(6)]
    pos = [(BC * math.cos(a), BC * math.sin(a)) for a in angs]
    b.cut(body, _cyls(b, 'chambers', [(CH_R, CLEN + 0.004, (x, 0, z)) for x, z in pos], axis='Y', segs=36))
    b.cut(body, b.cyl('axis_hole', 0.0072, CLEN + 0.004, (0, 0, 0), segs=24, bevel=0))
    # front hub recess with a bright bushing
    b.cut(body, b.cyl('hub_rec', 0.0150, 0.0040, (0, h, 0), segs=32, bevel=0))
    b.tube('bushing', 0.0140, 0.0070, 0.0030, (0, h - 0.0025, 0), mat='bare' if not alloy else 'metal', segs=24)
    # index notches between the chambers (rear band)
    notch = []
    for a in angs:
        loc, rot = _radial(a + math.pi / 6, R + 0.0002, -h + 0.0075)
        notch.append(((0.0050, 0.0060, 0.0050), loc, rot))
    b.cut(body, _boxes(b, 'notches', notch))
    b.cut(body, b.tube('band_grv', R + 0.002, R - 0.0009, 0.0014, (0, -h + 0.0150, 0), segs=72, bevel=0))
    if not alloy:
        for k, a in enumerate(angs):
            a2 = a + math.pi / 6
            rad = R + 0.0040
            pts = []
            rr, half = 0.0140, 0.0375 - 0.0140
            for j in range(5):
                t = math.pi / 2 * (1 - j / 4)
                pts.append((-half - rr * math.sin(t), max(1e-5, rr * math.cos(t))))
            for j in range(5):
                t = math.pi / 2 * j / 4
                pts.append((half + rr * math.sin(t), max(1e-5, rr * math.cos(t))))
            b.cut(body, b.lathe('flute%d' % k, pts, loc=(rad * math.cos(a2), 0.0090, rad * math.sin(a2)), segs=20))
        b.text('mark', "40x46", 0.0028, (R, -0.0440 + 0.0090, 0.0), side='right')
    else:
        wins, pockets = [], []
        for a in angs:
            loc, rot = _radial(a, R, 0.0040)
            wins.append((0.0520, 0.0130, 0.012, loc, 'Y', 'Z', rot))
            for y in (-0.0240, 0.0040, 0.0320):
                loc, rot = _radial(a + math.pi / 6, R, y)
                pockets.append((0.0080, 0.012, loc, rot))
        b.cut(body, _slots(b, 'windows', wins, segs=6))
        b.cut(body, _cyls(b, 'pockets', pockets, axis='Z', segs=16))
    _grenades(b, pos)


CYL_DESC = " Origin on the cylinder axis; the app indexes it one chamber per shot."


@part(id="launcher_cyl_steel", name="RL6 Fluted Steel Cylinder", slot="magazine", fits=["launcher"],
      props=dict(magSize=6, reloadTime=4.5, visibleRounds=6, cylinder=True),
      desc="Six-chamber fluted steel cylinder: heavy, and it soaks up the launcher's shove." + CYL_DESC)
def launcher_cyl_steel(b):
    _cylinder(b, alloy=False)


@part(id="launcher_cyl_alloy", name="RL6 Windowed Alloy Cylinder", slot="magazine", fits=["launcher"],
      props=dict(magSize=6, reloadTime=4.1, visibleRounds=6, cylinder=True),
      mods=dict(mobility=0.05, adsTime=-0.06, recoil=0.08, spread=0.04),
      desc="Lightened alloy cylinder with witness windows over every chamber: quicker to swing and reload, "
           "kicks harder." + CYL_DESC)
def launcher_cyl_alloy(b):
    _cylinder(b, alloy=True)


# ============================================================================ FORENDS (slot handguard)
def _forend_body(b, L, bot, mat='primary'):
    zt = -0.0300
    hh = zt - bot
    zc = (zt + bot) / 2
    body = b.loft('body', [S(0.0, 0.044, hh - 0.002, 0.005, zc - 0.001), S(0.004, 0.048, hh, 0.006, zc),
                           S(L - 0.012, 0.048, hh, 0.006, zc), S(L - 0.003, 0.044, hh - 0.004, 0.006, zc + 0.002),
                           S(L, 0.040, hh - 0.008, 0.005, zc + 0.004)], mat=mat, bevel=0.0006, segs=5, interp=1)
    # two barrel bands with clamp ears and cross bolts
    for i, y in enumerate((0.0220, L - 0.0200)):
        b.tube('band%d' % i, 0.0302, BAR_R + 0.0003, 0.0130, (0, y, 0), mat='metal', segs=48, bevel=0.0006)
        b.loft('ear%d' % i, [S(y - 0.0065, 0.058, 0.010, 0.003, -0.0320), S(y + 0.0065, 0.058, 0.010, 0.003, -0.0320)],
               mat='metal', bevel=0.0006, segs=3, interp=0)
        for s in (1, -1):
            b.screw('clamp%d_%d' % (i, s), (s * 0.0290, y, -0.0320), axis=_sx(s), r=0.0028, height=0.0014, kind='hex')
    # grip grooves along the flanks
    b.cut(body, _slots(b, 'flank', [(L - 0.050, 0.0030, 0.004, (s * 0.024, L / 2, zc - 0.002 + j * 0.0075), 'Y', 'X')
                                    for s in (1, -1) for j in range(2)], segs=4))
    return body


@part(id="launcher_fg_vertical", name="RL6 Vertical Foregrip Block", slot="handguard", fits=["launcher"],
      mods=dict(recoil=-0.10, spread=-0.06, adsTime=0.05, mobility=-0.02),
      desc="Clamp-on forend block with a ribbed vertical foregrip: the firmest hold on the launcher, a little "
           "slower to bring up.")
def launcher_fg_vertical(b):
    L, BOT = 0.096, -0.0620
    _forend_body(b, L, BOT)
    YG = 0.048
    b.loft('collar', [S(YG - 0.026, 0.040, 0.008, 0.003, BOT - 0.002), S(YG + 0.026, 0.040, 0.008, 0.003, BOT - 0.002)],
           mat='metal', bevel=0.0008, segs=3, interp=0)
    g = _vloft(b, 'grip', [(-0.1500, 0.030, 0.036, 0.012), (-0.1460, 0.0345, 0.0410, 0.014),
                           (-0.1150, 0.0325, 0.0390, 0.013), (-0.0850, 0.0340, 0.0410, 0.013),
                           (-0.0640, 0.0370, 0.0460, 0.012)], loc=(0, YG, 0), mat='secondary', segs=6, interp=3)
    b.cut(g, _boxes(b, 'g_grv', [((0.060, 0.060, 0.0022), (0, YG, -0.0820 - i * 0.0085)) for i in range(7)]))
    _vloft(b, 'core', [(-0.1440, 0.0310, 0.0375, 0.012), (-0.0700, 0.0310, 0.0380, 0.012)], loc=(0, YG, 0),
           mat='rubber', segs=6, interp=0)
    b.lathe('cap', [(-0.1535, 0.0100), (-0.1520, 0.0135), (-0.1490, 0.0140)], loc=(0, YG, 0), axis='Z', mat='metal',
            segs=24)
    b.text('mark', "RL6 VFG", 0.0030, (0.0240, 0.050, -0.0520), side='right')
    b.fx('hand_l', (0, YG, -0.1050))


@part(id="launcher_fg_handstop", name="RL6 Angled Hand Stop", slot="handguard", fits=["launcher"],
      mods=dict(adsTime=-0.05, mobility=0.02, recoil=0.04, spread=0.03),
      desc="Slim forend with a raked hand stop and an accessory slot underneath: fast to point, less leverage "
           "against the kick.")
def launcher_fg_handstop(b):
    L, BOT = 0.110, -0.0560
    body = _forend_body(b, L, BOT)
    stop = [(0.0020, -0.0500), (0.0020, -0.0800), (0.0080, -0.0900), (0.0170, -0.0900), (0.0460, -0.0540),
            (0.0460, -0.0500)]
    st = b.profile('stop', _fillet(stop, [0, 0.004, 0.006, 0.006, 0.003, 0]), 0.0340, mat='secondary', round=0.0060,
                   bevel=0.0)
    ang = math.degrees(math.atan2(0.036, 0.029))
    b.cut(st, _boxes(b, 'stop_grv', [((0.05, 0.0020, 0.0040), (0, 0.0210 + i * 0.0047, -0.0850 + i * 0.0058),
                                      (-(90 - ang), 0, 0)) for i in range(5)]))
    b.cut(body, _slots(b, 'mlok', [(0.0320, 0.0072, 0.006, (0, 0.0800, BOT), 'Y', 'Z')]))
    b.text('mark', "RL6 AHS", 0.0030, (0.0240, 0.066, -0.0490), side='right')
    b.socket('rail_bottom', (0, 0.0800, BOT), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.fx('hand_l', (0, 0.0600, BOT))


# ============================================================================ STOCKS
def _stock_base(b, mat='metal'):
    return b.loft('base', [S(-0.0200, 0.044, 0.060, 0.008, 0.0), S(-0.0160, 0.048, 0.066, 0.009, 0.0),
                           S(-0.0020, 0.048, 0.066, 0.009, 0.0), S(0.0, 0.046, 0.062, 0.008, 0.0)],
                  mat=mat, bevel=0.0006, segs=4, interp=0)


@part(id="launcher_stock_fold", name="RL6 Folding Skeleton Stock", slot="stock", fits=["launcher"],
      mods=dict(adsTime=-0.06, mobility=0.04, recoil=0.08, spread=0.04),
      desc="Side-folding skeleton stock on a steel hinge with a thin rubber butt: light and compact, it passes "
           "more of the kick to the shoulder.")
def launcher_stock_fold(b):
    _stock_base(b)
    # hinge: knuckles on the left rear corner + latch button on the right
    b.cyl('hinge', 0.0065, 0.058, (-0.0235, -0.0230, 0.0), axis='Z', mat='metal', segs=18, bevel=0.0008)
    b.cyl('hinge_pin', 0.0030, 0.064, (-0.0235, -0.0230, 0.0), axis='Z', mat='bare', segs=12, bevel=0.0005)
    b.cyl('latch', 0.0050, 0.0050, (0.0245, -0.0120, 0.0100), axis='X', mat='accent', segs=16, bevel=0.0008)
    out = [(-0.0180, 0.0260), (-0.0180, -0.0260), (-0.0600, -0.0340), (-0.2300, -0.1020), (-0.2500, -0.1020),
           (-0.2500, 0.0300), (-0.0700, 0.0300)]
    fr = b.profile('frame', _fillet(out, [0.003, 0.003, 0.010, 0.006, 0.004, 0.006, 0.010]), 0.0200, round=0.0060,
                   bevel=0.0)
    cut = [(-0.0700, 0.0120), (-0.0700, -0.0180), (-0.2300, -0.0820), (-0.2300, 0.0120)]
    b.cut(fr, b.profile('frame_hole', _fillet(cut, [0.008, 0.010, 0.010, 0.008]), 0.05, bevel=0))
    b.cut(fr, _slots(b, 'sling_slot', [(0.0200, 0.0060, 0.05, (0, -0.2410, -0.0500), 'Z', 'X')]))
    # cheek tube on the top bar
    b.loft('cheek', [S(-0.2200, 0.026, 0.010, 0.005, 0.0300), S(-0.2100, 0.030, 0.016, 0.007, 0.0300),
                     S(-0.1000, 0.030, 0.016, 0.007, 0.0300), S(-0.0900, 0.026, 0.010, 0.005, 0.0300)],
           mat='rubber', segs=4, interp=1)
    pad = b.loft('pad', [S(-0.2620, 0.028, 0.128, 0.008, -0.0370), S(-0.2590, 0.034, 0.136, 0.010, -0.0370),
                         S(-0.2490, 0.034, 0.136, 0.010, -0.0370)], mat='rubber', segs=4, interp=1)
    b.cut(pad, _boxes(b, 'pad_grv', [((0.05, 0.0030, 0.0020), (0, -0.2620, -0.0900 + i * 0.0120)) for i in range(10)]))
    for z in (0.0150, -0.0850):
        b.screw('pad_scr%d' % int(z * 1000 + 100), (0.0100, -0.2400, z), axis='X', r=0.0024, height=0.0012,
                kind='torx')
    b.text('mark', "FOLD", 0.0028, (0.0240, -0.0100, -0.0120), side='right')


@part(id="launcher_stock_fixed", name="RL6 Fixed Padded Stock", slot="stock", fits=["launcher"],
      mods=dict(recoil=-0.14, spread=-0.05, adsTime=0.08, mobility=-0.05),
      desc="Solid polymer stock with a raised cheek rest and a thick ribbed recoil pad: the softest shoulder "
           "the RL6 offers, and the bulkiest.")
def launcher_stock_fixed(b):
    _stock_base(b)
    R = dict(rt=0.014, rb=0.010)
    body = b.loft('body', [S(-0.2500, 0.040, 0.132, z=-0.0340, **R), S(-0.2400, 0.042, 0.130, z=-0.0330, **R),
                           S(-0.1900, 0.042, 0.108, z=-0.0220, **R), S(-0.1200, 0.042, 0.078, z=-0.0080, **R),
                           S(-0.0600, 0.044, 0.062, z=-0.0010, **R), S(-0.0180, 0.046, 0.060, z=0.0, **R)],
                  mat='secondary', segs=6, interp=3)
    b.cut(body, b.profile('thru', _fillet([(-0.2250, -0.0300), (-0.2250, -0.0750), (-0.1500, -0.0400),
                                           (-0.1500, -0.0180)], 0.008, 4), 0.08, bevel=0))
    for s in (1, -1):
        b.cut(body, _slots(b, 'flank%d' % s, [(0.080 - j * 0.020, 0.0030, 0.004, (s * 0.021, -0.0900 + j * 0.010,
                                                                                 -0.0100 - j * 0.0085), 'Y', 'X')
                                              for j in range(3)], segs=4))
    b.loft('cheek', [S(-0.2300, 0.030, 0.016, 0.007, 0.0340), S(-0.2150, 0.036, 0.026, 0.011, 0.0350),
                     S(-0.1200, 0.036, 0.026, 0.011, 0.0350), S(-0.0950, 0.030, 0.014, 0.006, 0.0300)],
           mat='rubber', segs=5, interp=2)
    b.loft('plate', [S(-0.2540, 0.042, 0.134, z=-0.0340, **R), S(-0.2490, 0.042, 0.134, z=-0.0340, **R)],
           mat='metal', bevel=0.0005, segs=6, interp=0)
    pad = b.loft('pad', [S(-0.2800, 0.032, 0.122, 0.012, -0.0340), S(-0.2750, 0.040, 0.132, 0.013, -0.0340),
                         S(-0.2540, 0.042, 0.136, 0.013, -0.0340)], mat='rubber', segs=6, interp=2)
    b.cut(pad, _slots(b, 'pad_vents', [(0.0140, 0.0050, 0.06, (0, -0.2650, -0.0840 + i * 0.0125), 'Y', 'X')
                                       for i in range(9)], segs=4))
    for s in (1, -1):
        b.screw('scr%d' % s, (s * 0.0210, -0.2350, -0.0900), axis=_sx(s), r=0.0026, height=0.0012, kind='torx')
    b.text('mark', "TORVAL", 0.0036, (0.0210, -0.1900, -0.0050), side='right')
