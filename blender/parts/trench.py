"""Trench platform (group `trench`): the "Hollis Vane TR-12", a chunky 12-gauge pump gun with walnut furniture.

Signature features: a humped steel receiver with a short rail and a protected ghost ring, a left-side shell carrier,
a long flat-sided heat shield with three slots and angled front vents, a grooved walnut pump forend with black collars,
stepped / ribbed muzzle and magazine caps, and a deep walnut thumbhole stock with a small device on the wrist.

Receiver datum (origin = bore axis at the FRONT face of the receiver):
    receiver   y [-0.225, 0]   z [-0.052, +0.034 hump]   width 36 mm; rear face z [-0.052, +0.014]
    hump       flat top z = +0.034 for y [-0.172, -0.095]; short rail y [-0.153, -0.083], rail top z = +0.0435
    ghost ring aperture (0, -0.163, +0.052)
    ejection   right side y [-0.100, -0.040]   loading port underneath y [-0.128, -0.038]
    mag tube   axis z = -0.036 (OD 23 mm), socket (0, 0, -0.036) rot (90, 0, 0)
    forend     socket (0, +0.095, 0); the whole forend slides back 0.09 (props.travel)
    stock      socket (0, -0.225, -0.019); the stock carries the pistol grip
    carrier    socket on the left face (-0.018, -0.098, -0.016); carrier parts extend to -X
    barrel lug ring around the mag tube at y [0.285, 0.300] (every barrel); forend front stops at 0.275
Shells: 12 ga, 70 mm long, 20 mm diameter, brass head + accent (red-brown) hull.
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


def dedupe(pts, tol=0.0004):
    """Drop polygon points closer than tol to the previous kept one (tiny fillet steps upset the exact boolean)."""
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1])) > tol:
            out.append(p)
    while len(out) > 3 and (abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1])) <= tol:
        out.pop()
    return out


def rrect(y0, y1, z0, z1, r):
    return fillet([(y0, z0), (y1, z0), (y1, z1), (y0, z1)], r)


def ellipse(cy, cz, a, bb, ang=0.0, n=40):
    """Ellipse polygon in the side plane: semi-axes a (along Y) and bb (along Z), rotated ang degrees."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    out = []
    for k in range(n):
        t = 2 * math.pi * k / n
        u, v = a * math.cos(t), bb * math.sin(t)
        out.append((cy + u * c - v * s, cz + u * s + v * c))
    return out


def side(b, name, pts, width, r=0.002, x=0.0, mat='primary', bevel=None, round=0.0, node=None, n=3):
    """Side-silhouette part with filleted corners, optionally pillowed."""
    if bevel is None:
        bevel = 0.0 if round > 0 else 0.0008
    return b.profile(name, dedupe(fillet(pts, r, n)), width, loc=(x, 0, 0), mat=mat, bevel=bevel, round=round, node=node)


def mslot(b, name, slots, mat='metal', bevel=0.0, node=None, segs=6):
    """Many stadium slots in one mesh. slot = (length, width, depth, loc[, rot]); local length along Y,
    width along Z, depth along X, then rotated by rot (degrees) and moved to loc. Slots must not overlap."""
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


def cut_each(b, target, cutters):
    """Subtract cutters one at a time (never merged), restoring the body if a cut would delete it."""
    for c in cutters:
        backup = target.data.copy()
        n0 = len(target.data.polygons)
        cname = c.name
        b.cut(target, c)
        if len(target.data.polygons) < max(8, n0 // 4):
            print('!! cut gutted', target.name, 'by', cname, n0, len(target.data.polygons), '- restored')
            old = target.data
            target.data = backup
            bpy.data.meshes.remove(old)
        else:
            bpy.data.meshes.remove(backup)
    return target


def hatch(b, target, center, ang, spacing, n, width=0.0009, depth=0.06, length=0.12):
    """Cut parallel grooves through `target` in the side plane, angle `ang` from +Y."""
    a = math.radians(ang)
    p = (-math.sin(a), math.cos(a))
    bx = []
    for k in range(-n, n + 1):
        bx.append(((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0)))
    return b.cut(target, mbox(b, 'hatch', bx, mat='wood', bevel=0))


def L(y, w, h, z=0.0, r=0.004, rt=None, rb=None, x=0.0):
    return dict(y=y, w=w, h=h, z=z, r=r, rt=rt, rb=rb, x=x)


# ---------------------------------------------------------------- 12 ga shell
SHELL_L = 0.070
BRASS = [(0.0, 0.0086), (0.0004, 0.0101), (0.0013, 0.0101), (0.0015, 0.0098), (0.0128, 0.0098), (0.0130, 0.0094)]
HULL = [(0.0120, 0.0096), (0.0680, 0.0097), (0.0694, 0.0090), (0.0700, 0.0070), (0.0697, 0.0030), (0.0694, 0.0001)]


def shell(b, name, loc, axis='Y', segs=16, node=None):
    """12 ga shell with its head (rim) at `loc`, pointing along +axis."""
    b.lathe(name + '_b', BRASS, loc=loc, axis=axis, mat='brass', segs=segs, node=node)
    b.lathe(name + '_h', HULL, loc=loc, axis=axis, mat='accent', segs=segs, node=node)
    d = {'Y': (0, 1, 0), 'Z': (0, 0, 1)}[axis]
    pl = tuple(loc[i] - d[i] * 0.0002 for i in range(3))
    b.cyl(name + '_p', 0.0026, 0.0006, pl, axis=axis, mat='bare', segs=10, bevel=0, node=node)


# ---------------------------------------------------------------- platform constants
RX_LEN = 0.225
RX_W = 0.036
RX_BOT = -0.052
RX_FRONT_TOP = 0.0200
RX_REAR_TOP = 0.0140
HUMP = 0.0340
RAIL_TOP = HUMP + 0.0095
OPTIC_Y = -0.118
GR_Y, GR_Z = -0.163, 0.052          # ghost ring aperture
TUBE_Z = -0.036
TUBE_R = 0.0115
FE_Y = 0.095
FE_LEN = 0.180
TRAVEL = 0.09
LUG_Y = 0.285
STOCK_Z = (RX_REAR_TOP + RX_BOT) / 2      # -0.019
CAR_Y, CAR_Z = -0.098, -0.016
STOCK_FITS = ['trench']


# ============================================================================ receiver
@part(id="trench_receiver", name="Hollis Vane TR-12 Receiver", slot="receiver",
      base={"damage": 14, "fireRate": 75, "recoil": 3.0, "spread": 3.0, "adsTime": 0.27, "mobility": 0.9,
            "range": 16, "velocity": 400, "loudness": 1.3, "modes": ["semi"], "caliber": "12 GA",
            "class": "shotgun", "action": "pump", "cycleTime": 0.5, "pellets": 8, "feed": "tube", "adsSpread": 0.7},
      props=dict(platform="TRENCH", boltTravel=TRAVEL),
      desc="Humped steel pump receiver: short top rail with a protected ghost ring, loading port underneath, "
           "ejection port right and a shell-carrier mount on the left.")
def trench_receiver(b):
    body = side(b, 'body', [(0.0, RX_FRONT_TOP, 0.0), (-0.048, RX_FRONT_TOP + 0.0005, 0.030), (-0.098, HUMP, 0.045),
                            (-0.165, HUMP, 0.045), (-0.225, RX_REAR_TOP, 0.016), (-0.225, RX_BOT, 0.003),
                            (0.0, RX_BOT, 0.0)], RX_W, r=0.003, mat='primary', round=0.0085, n=5)
    xs = RX_W / 2
    # ejection port: machined surround, then the pocket (right side)
    cut_each(b, body, [b.profile('port_sur', rrect(-0.1040, -0.0360, -0.0150, 0.0175, 0.0045), 0.010, loc=(xs + 0.005 - 0.0012, 0, 0))])
    cut_each(b, body, [b.profile('port_cut', rrect(-0.1000, -0.0400, -0.0110, 0.0140, 0.0028), 0.030, loc=(0.019, 0, 0))])
    # loading port underneath (pocket with a chamfered mouth)
    cut_each(b, body, [b.stadium('lport', 0.0900, 0.0235, 0.060, loc=(0, -0.0830, RX_BOT - 0.0005), long='Y', deep='Z')])
    cut_each(b, body, [b.stadium('lport_ch', 0.0960, 0.0285, 0.006, loc=(0, -0.0830, RX_BOT - 0.0020), long='Y', deep='Z')])
    # panel lines: trigger-group seam, front seam, and a groove following the hump
    cut_each(b, body, [mslot(b, 'hump_gr', [(0.070, 0.0014, 0.0016, (sx * xs, -0.1360, 0.0230)) for sx in (1, -1)])])
    cut_each(b, body, [mslot(b, 'front_gr', [(0.040, 0.0014, 0.0016, (sx * xs, -0.0200, -0.0400)) for sx in (1, -1)])])
    # front lower relief, both sides (where the action bars run)
    for sx in (1, -1):
        cut_each(b, body, [b.profile('relief%d' % sx, fillet([(-0.0300, -0.0440), (-0.0060, -0.0440), (-0.0020, -0.0350),
                                                                (-0.0020, -0.0150), (-0.0300, -0.0150)], 0.0040), 0.010,
                                     loc=(sx * (xs + 0.005 - 0.0010), 0, 0))])
    # trigger-group housing: a separate, slightly proud lower block (layered construction)
    tz0, tz1 = RX_BOT - 0.0008, -0.0295
    th = dict(w=RX_W + 0.0024, h=tz1 - tz0, z=(tz0 + tz1) / 2, rt=0.0016, rb=0.0040)
    tg = b.loft('tg_house', [dict(th, y=-0.2242, w=RX_W + 0.0010, h=tz1 - tz0 - 0.0012), dict(th, y=-0.2228), dict(th, y=-0.1330),
                             dict(th, y=-0.1300, w=RX_W + 0.0010, h=tz1 - tz0 - 0.0012)], mat='metal', bevel=0.0004, interp=0)
    cut_each(b, tg, [mslot(b, 'tg_gr', [(0.060, 0.0012, 0.0016, (sx * (xs + 0.0012), -0.1800, -0.0335)) for sx in (1, -1)])])
    # rear tang flare where the stock meets the receiver
    b.loft('tang', [L(-0.2235, RX_W + 0.0008, RX_REAR_TOP - RX_BOT + 0.0006, STOCK_Z, rt=0.0080, rb=0.0050),
                    L(-0.2250, RX_W + 0.0008, RX_REAR_TOP - RX_BOT + 0.0006, STOCK_Z, rt=0.0080, rb=0.0050)],
           mat='metal', bevel=0.0004, interp=0)
    # pivot pin (big, domed) + trigger-group pins with bosses
    mcyl(b, 'piv_boss', [(0.0058, RX_W + 0.0010, (0, -0.1990, 0.0040))], mat='metal', segs=24, bevel=0.0005)
    b.lathe('piv_r', [(0.0, 0.0040), (0.0008, 0.0040), (0.0016, 0.0030), (0.0020, 0.0001)], loc=(xs + 0.0005, -0.1990, 0.0040),
            axis='X', mat='bare', segs=20)
    b.lathe('piv_l', [(0.0, 0.0001), (0.0004, 0.0030), (0.0012, 0.0040), (0.0020, 0.0040)], loc=(-xs - 0.0025, -0.1990, 0.0040),
            axis='X', mat='bare', segs=20)
    PINS = [(-0.1380, -0.0420), (-0.2080, -0.0420)]
    mcyl(b, 'pin_boss', [(0.0036, RX_W + 0.0040, (0, y, z)) for (y, z) in PINS], mat='metal', segs=18)
    mcyl(b, 'pins', [(0.0021, RX_W + 0.0050, (0, y, z)) for (y, z) in PINS], mat='bare', segs=14)
    # carrier mount screws (hidden under a carrier, visible without one)
    for dy in (-0.022, 0.022):
        b.screw('car_sc%d' % int(dy * 1000), (-xs, CAR_Y + dy, CAR_Z), axis='-X', r=0.0019, height=0.0008, kind='torx')
    # front: barrel-ring face and mag-tube ring
    b.tube('mag_ring', 0.0140, 0.0116, 0.0015, (0, 0.00075, TUBE_Z), mat='metal', segs=28)
    b.lathe('bbl_ring', [(0.0, 0.0158), (0.0010, 0.0162), (0.0015, 0.0150)], loc=(0, 0.0, 0), mat='metal', segs=32)
    # short top rail on the hump, with a recoil lug block and screws
    b.rail('rail', 0.070, (0, -0.153, HUMP))
    for yy in (-0.146, -0.090):
        b.screw('rsc%d' % int(-yy * 1000), (0.0, yy, HUMP + 0.0055), axis='Z', r=0.0016, height=0.0006, kind='hex')
    # ghost-ring rear sight: base, protective ears, aperture
    gy = GR_Y
    b.loft('gr_base', [L(gy - 0.0090, 0.0240, 0.0060, HUMP + 0.0028, r=0.0018), L(gy + 0.0080, 0.0240, 0.0060, HUMP + 0.0028, r=0.0018)],
           mat='metal', bevel=0.0004, interp=0)
    for sx in (1, -1):
        side(b, 'gr_ear%d' % sx, [(gy - 0.0085, HUMP + 0.0050), (gy + 0.0075, HUMP + 0.0050), (gy + 0.0060, GR_Z + 0.0050, 0.003),
                                  (gy - 0.0010, GR_Z + 0.0085, 0.002), (gy - 0.0080, GR_Z + 0.0040, 0.003)],
             0.0030, r=0.0010, x=sx * 0.0100, mat='metal', round=0.0009, n=2)
    side(b, 'gr_post', [(gy - 0.0035, HUMP + 0.0050), (gy + 0.0035, HUMP + 0.0050), (gy + 0.0025, GR_Z - 0.0040),
                        (gy - 0.0025, GR_Z - 0.0040)], 0.0060, r=0.0008, mat='metal', round=0.0010, n=2)
    b.tube('gr_ring', 0.0060, 0.0030, 0.0040, (0, gy, GR_Z), mat='metal', segs=28, bevel=0.0004)
    b.screw('gr_elev', (0.0105 + 0.0015, gy - 0.004, HUMP + 0.0110), axis='X', r=0.0016, height=0.0007, kind='slot')
    # interior wall seen through the open port, then the bolt (animated)
    b.box('port_wall', (0.0008, 0.064, 0.024), (0.0044, -0.0700, 0.0015), mat='metal', bevel=0.0)
    bolt = b.box('bolt', (0.0120, 0.0680, 0.0210), (0.0035, -0.0690, 0.0015), mat='bare', bevel=0.0010, node='anim_bolt')
    cut_each(b, bolt, [mslot(b, 'bolt_gr', [(0.040, 0.0030, 0.0030, (0.0095, -0.0760, 0.0070)),
                                            (0.018, 0.0024, 0.0030, (0.0095, -0.0460, -0.0045))])])
    b.box('extractor', (0.0016, 0.0130, 0.0036), (0.0098, -0.0405, 0.0050), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ext_pin', 0.0011, 0.0022, (0.0100, -0.0455, 0.0050), axis='X', mat='bare', segs=8, node='anim_bolt')
    b.box('lock_blk', (0.0016, 0.0120, 0.0130), (0.0098, -0.0920, 0.0015), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('bolt_head', 0.0085, 0.0080, (0.0010, -0.0350, 0.0015), mat='bare', segs=24, bevel=0.0005, node='anim_bolt')
    # shell lifter + latches inside the loading port
    lift = b.box('lifter', (0.0200, 0.0700, 0.0016), (0, -0.0880, -0.0210), mat='metal', bevel=0.0003)
    cut_each(b, lift, [b.stadium('lift_sl', 0.040, 0.0070, 0.01, loc=(0, -0.0950, -0.0210), long='Y', deep='Z')])
    mbox(b, 'latches', [((0.0020, 0.0090, 0.0050), (sx * 0.0108, -0.0440, -0.0260)) for sx in (1, -1)], mat='bare')
    # squared trigger guard + red trigger
    guard = side(b, 'guard', [(-0.1320, RX_BOT + 0.0015, 0.0), (-0.2200, RX_BOT + 0.0015, 0.0), (-0.2200, -0.0640, 0.004),
                              (-0.2140, -0.0820, 0.006), (-0.1420, -0.0820, 0.006), (-0.1340, -0.0700, 0.008),
                              (-0.1320, -0.0580, 0.002)], 0.0150, mat='primary', round=0.0028)
    cut_each(b, guard, [b.profile('guard_in', rrect(-0.2090, -0.1440, -0.0760, -0.0500, 0.0040), 0.04)])
    side(b, 'trigger', [(-0.1770, -0.0510), (-0.1782, -0.0590), (-0.1770, -0.0660), (-0.1745, -0.0700, 0.0008),
                        (-0.1790, -0.0712, 0.0008), (-0.1832, -0.0670), (-0.1840, -0.0590), (-0.1830, -0.0510)],
         0.0065, r=0.0012, mat='accent', round=0.0013, n=2)
    # cross-bolt safety behind the trigger, action release ahead of the guard (left)
    b.cyl('safety', 0.0040, 0.0190, (0, -0.2120, -0.0565), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.tube('safety_band', 0.0044, 0.0030, 0.0014, (-0.0085, -0.2120, -0.0565), axis='X', mat='accent', segs=20)
    side(b, 'act_rel', [(-0.1300, -0.0505), (-0.1240, -0.0500), (-0.1090, -0.0585, 0.002), (-0.1110, -0.0630, 0.002),
                        (-0.1280, -0.0565)], 0.0030, r=0.0012, x=-xs - 0.0010, mat='metal', round=0.0008, n=2)
    # QD sling cup at the rear (left)
    b.cyl('qd', 0.0060, 0.0030, (-xs, -0.2080, -0.0120), axis='X', mat='metal', segs=20, bevel=0.0004)
    b.cyl('qd_in', 0.0029, 0.0034, (-xs - 0.0003, -0.2080, -0.0120), axis='X', mat='secondary', segs=12)
    # markings
    b.text('t_model', 'HOLLIS VANE', 0.0030, (-xs - 0.0012, -0.1720, -0.0405), side='left')
    b.text('t_cal', 'TR-12  12 GA', 0.0022, (-xs - 0.0012, -0.1720, -0.0465), side='left')
    b.text('t_r', 'TR-12', 0.0034, (xs + 0.0012, -0.1600, -0.0405), side='right')
    b.text('t_serial', 'HV 30981', 0.0020, (xs + 0.0012, -0.1600, -0.0465), side='right')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['trench'], default='trench_barrel_185')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', tags=['trench'], rot=(90, 0, 0), default='trench_mag_5')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['trench'], default='trench_fe_grooved', label='Forend')
    b.socket('stock', (0, -RX_LEN, STOCK_Z), slot='stock', tags=['trench'], default='trench_stock_thumbhole')
    b.socket('optic', (0, OPTIC_Y, RAIL_TOP), slot='optic', tags=['pic'], default=None)
    b.socket('side', (-xs, CAR_Y, CAR_Z), slot='carrier', tags=['trench'], default='trench_carrier_3', label='Shell Carrier')
    b.fx('eject', (0.0170, -0.0700, 0.0015))
    b.fx('sight', (0, GR_Y, GR_Z))


# ============================================================================ barrels
def shield_secs(y0, y1, dw=0.0, dt=0.0, db=0.0):
    """Heat-shield cross sections: flat sides, rounded top, sloped nose. dw/dt/db shrink width / lower top / lower bottom."""
    W, TOP, BOT = 0.0320, 0.0210, -0.0030
    def s(y, top, w=W):
        t, bt = top - dt, BOT - db
        return L(y, w - dw, t - bt, (t + bt) / 2, rt=max(0.002, 0.0090 - dw / 2), rb=0.0015)
    return [s(y0, TOP - 0.0030, W - 0.002), s(y0 + 0.0040, TOP), s(y1 - 0.0220, TOP), s(y1 - 0.0060, TOP - 0.0060),
            s(y1, TOP - 0.0080, W - 0.002)]


def heat_shield(b, y0, y1, full):
    sh = b.loft('shield', shield_secs(y0, y1), mat='primary', bevel=0.0005, interp=2)
    cut_each(b, sh, [b.loft('sh_in', shield_secs(y0 - 0.002, y1 + 0.002, dw=0.0050, dt=0.0025, db=0.0100), interp=2)])
    # three long side slots (through both flat sides)
    n = 3
    span = (y1 - 0.040) - (y0 + 0.030)
    sl = span / n
    cut_each(b, sh, [mslot(b, 'sh_slots', [(sl - 0.016, 0.0070, 0.05, (0, y0 + 0.030 + sl * (k + 0.5), 0.0085)) for k in range(n)])])
    # angled vent cuts near the front
    cut_each(b, sh, [mslot(b, 'sh_vents', [(0.0140, 0.0026, 0.05, (0, y1 - 0.034 + k * 0.0055, 0.0090), (-55, 0, 0))
                                           for k in range(4)])])
    if full:
        cut_each(b, sh, [mslot(b, 'sh_top', [(0.014, 0.0040, 0.03, (0, y0 + 0.040 + k * 0.024, 0.020), (0, 90, 0))
                                             for k in range(int((y1 - y0 - 0.090) / 0.024))])])
    # raised top rib along the cover
    rib = b.loft('sh_rib', [L(y0 + 0.006, 0.0060, 0.0016, 0.0213, r=0.0006), L(y0 + 0.012, 0.0080, 0.0026, 0.0218, r=0.0009),
                            L(y1 - 0.026, 0.0080, 0.0026, 0.0218, r=0.0009), L(y1 - 0.020, 0.0060, 0.0016, 0.0213, r=0.0006)],
                 mat='metal', bevel=0.0, interp=1)
    cut_each(b, rib, [mslot(b, 'rib_gr', [(y1 - y0 - 0.040, 0.0008, 0.004, (0, (y0 + y1) / 2 - 0.007, 0.0232), (0, 90, 0))])])
    # clamp bands under the cover + side screws
    for yy in (y0 + 0.010, y1 - 0.016):
        b.tube('sh_band%d' % int(yy * 1000), 0.0130, 0.0109, 0.0060, (0, yy, 0), mat='metal', segs=28, bevel=0.0003)
        for sx in (1, -1):
            b.screw('sh_sc%d_%d' % (sx, int(yy * 1000)), (sx * 0.0160, yy, 0.0040), axis='X' if sx > 0 else '-X',
                    r=0.0018, height=0.0007, kind='hex')
    b.text('t_sh', 'HOLLIS VANE', 0.0026, (-0.0161, y0 + 0.030 + sl * 1.5, 0.0005), side='left')


def make_barrel(b, Lb, shield):
    R = 0.0108
    ms = Lb - 0.066                  # start of the stepped muzzle section
    pts = [(-0.030, 0.0138), (-0.0005, 0.0138), (0.0, 0.0150), (0.040, 0.0150), (0.070, R), (ms - 0.002, R),
           (ms, 0.0128), (ms + 0.016, 0.0128), (ms + 0.017, 0.0136), (ms + 0.020, 0.0136)]
    y = ms + 0.021
    for k in range(5):
        pts += [(y, 0.0146), (y + 0.0040, 0.0146), (y + 0.0045, 0.0138), (y + 0.0065, 0.0138)]
        y += 0.0070
    pts += [(y, 0.0146), (y + 0.0040, 0.0146), (y + 0.0050, 0.0132), (Lb - 0.0025, 0.0132), (Lb, 0.0124)]
    bar = b.lathe('barrel', pts, mat='metal', segs=32)
    cut_each(b, bar, [b.cyl('bore', 0.0092, 0.06, (0, Lb - 0.020, 0), segs=28)])
    b.text('t_ga', '12 GA  76 mm', 0.0024, (-0.0151, 0.020, 0.0), side='left')
    # hooded front sight on the first muzzle step
    fy = ms + 0.0085
    b.loft('fs_base', [L(fy - 0.0080, 0.0080, 0.0040, 0.0130, r=0.0015), L(fy - 0.0050, 0.0100, 0.0100, 0.0160, r=0.0020),
                       L(fy + 0.0060, 0.0100, 0.0100, 0.0160, r=0.0020), L(fy + 0.0080, 0.0080, 0.0060, 0.0140, r=0.0018)],
           mat='metal', bevel=0.0003, interp=1)
    side(b, 'fs_post', [(fy - 0.0030, 0.0200), (fy + 0.0030, 0.0200), (fy + 0.0012, 0.0440, 0.0005), (fy - 0.0012, 0.0440, 0.0005)],
         0.0024, r=0.0005, mat='metal', round=0.0007, n=2)
    hood = b.tube('fs_hood', 0.0105, 0.0088, 0.0140, (0, fy, 0.0360), mat='metal', segs=32, bevel=0.0003)
    cut_each(b, hood, [b.box('hood_c', (0.03, 0.03, 0.02), (0, fy, 0.0250), bevel=0)])
    for sx in (1, -1):
        b.box('fs_leg%d' % sx, (0.0017, 0.0140, 0.0170), (sx * 0.0096, fy, 0.0300), mat='metal', bevel=0.0003)
    b.box('fs_dot', (0.0010, 0.0012, 0.0016), (0, fy - 0.0007, 0.0430), mat='accent', bevel=0)
    # barrel lug: ring around the mag tube + web up to the barrel
    b.tube('lug_ring', 0.0160, 0.0117, 0.015, (0, LUG_Y + 0.0075, TUBE_Z), mat='metal', segs=28, bevel=0.0005)
    b.box('lug_web', (0.0100, 0.0150, 0.0150), (0, LUG_Y + 0.0075, -0.0170), mat='metal', bevel=0.0006)
    b.screw('lug_sc', (0.0050, LUG_Y + 0.0075, -0.0180), axis='X', r=0.0018, height=0.0008, kind='slot')
    if shield:
        heat_shield(b, 0.030 if shield == 'std' else 0.012, ms - 0.004, shield == 'full')
    b.socket('choke', (0, Lb, 0), slot='choke', tags=['trench', 'shotgun'])
    b.fx('muzzle', (0, Lb, 0))


@part(id="trench_barrel_185", name="18.5\" Shielded Barrel", slot="barrel", fits=["trench"], mods={},
      desc="470 mm barrel under a slotted, flat-sided heat shield, with a ribbed muzzle and hooded front sight. The default.")
def trench_barrel_185(b):
    make_barrel(b, 0.470, 'std')
    b.sockets[-1]['default'] = 'shotgun_choke_cyl'


@part(id="trench_barrel_14", name="14\" Bare Barrel", slot="barrel", fits=["trench"],
      mods=dict(range=-0.20, spread=0.15, velocity=-0.05, recoil=0.05, loudness=0.10, mobility=0.07, adsTime=-0.06),
      desc="356 mm barrel with no heat shield. Quick and light; wide pattern, loud, and hot to grab.")
def trench_barrel_14(b):
    make_barrel(b, 0.356, None)
    b.sockets[-1]['default'] = 'shotgun_choke_cyl'


@part(id="trench_barrel_22", name="22\" Full-Shield Barrel", slot="barrel", fits=["trench"],
      mods=dict(range=0.22, spread=-0.12, velocity=0.04, recoil=-0.04, mobility=-0.07, adsTime=0.07),
      desc="560 mm barrel with a full-length ventilated shield. Tighter and reaching, but long and nose-heavy.")
def trench_barrel_22(b):
    make_barrel(b, 0.560, 'full')
    b.sockets[-1]['default'] = 'shotgun_choke_ported'


# ============================================================================ magazine tubes
def tube_to_mag_frame(b):
    """Authored in the gun frame (tube along +Y); rotate +Y -> -Z so the body runs down from the origin as the
    contract wants. The receiver's magazine socket (rot 90,0,0) turns it back."""
    R = Matrix.Rotation(math.radians(-90), 4, 'X')
    for ob in b.objs:
        ob.matrix_basis = R @ ob.matrix_basis
    for s in b.sockets:
        s['obj'].matrix_basis = R @ s['obj'].matrix_basis
    for f in b.fxs:
        f['obj'].matrix_basis = R @ f['obj'].matrix_basis


def mag_tube(b, n):
    head0 = -0.055                                     # round_0 rim, visible in the loading port
    end = max(head0 + SHELL_L * n + 0.050, LUG_Y + 0.018)
    t = b.tube('tube', TUBE_R, 0.0104, end + 0.035, (0, (end - 0.035) / 2, 0), mat='metal', segs=28)
    if n > 5:
        cut_each(b, t, [mslot(b, 'witness', [(0.040, 0.0050, 0.008, (-TUBE_R, head0 + SHELL_L * k + 0.035, 0.0))
                                             for k in range(5, n)])])
        b.tube('coupler', 0.0124, 0.0110, 0.0060, (0, LUG_Y + 0.0190, 0), mat='metal', segs=28, bevel=0.0004)
    # stepped, ribbed end cap with a sling stud
    pts = [(0.0, 0.0118), (0.0010, 0.0128), (0.0110, 0.0128), (0.0115, 0.0134), (0.0130, 0.0134)]
    y = 0.0135
    for k in range(4):
        pts += [(y, 0.0144), (y + 0.0035, 0.0144), (y + 0.0040, 0.0136), (y + 0.0055, 0.0136)]
        y += 0.0060
    pts += [(y, 0.0144), (y + 0.0035, 0.0144), (y + 0.0045, 0.0132), (y + 0.0080, 0.0128), (y + 0.0110, 0.0100),
            (y + 0.0120, 0.0001)]
    b.lathe('cap', pts, loc=(0, end, 0), mat='metal', segs=32)
    b.cyl('stud', 0.0030, 0.0060, (0, end + 0.0060, -0.0150), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0062, 0.0042, 0.0030, (0, end + 0.0060, -0.0225), axis='X', mat='bare', segs=20)
    # follower + shells (head rearward)
    b.cyl('follower', 0.0100, 0.0120, (0, head0 + SHELL_L * n + 0.0065, 0), mat='secondary', segs=20)
    for k in range(n):
        shell(b, 'sh%d' % k, (0, head0 + SHELL_L * k, 0), segs=16 if k == 0 else 10, node='round_%d' % k)
    tube_to_mag_frame(b)


@part(id="trench_mag_5", name="5-Round Tube", slot="magazine", fits=["trench"], mods={},
      props=dict(magSize=5, reloadTime=0.5, visibleRounds=5),
      desc="Standard tube ending in a ribbed cap just behind the muzzle section. The balanced default.")
def trench_mag_5(b):
    mag_tube(b, 5)


@part(id="trench_mag_7", name="7-Round Extended Tube", slot="magazine", fits=["trench"],
      mods=dict(mobility=-0.05, adsTime=0.04, recoil=-0.02), props=dict(magSize=7, reloadTime=0.5, visibleRounds=7),
      desc="Extension tube with witness slots; reaches the muzzle of a 22\" barrel. More shells, nose-heavy.")
def trench_mag_7(b):
    mag_tube(b, 7)


@part(id="trench_mag_4", name="4-Round Short Tube", slot="magazine", fits=["trench"],
      mods=dict(mobility=0.03, adsTime=-0.02), props=dict(magSize=4, reloadTime=0.48, visibleRounds=4),
      desc="Short tube capped right at the barrel lug. Light and handy, but few shells.")
def trench_mag_4(b):
    mag_tube(b, 4)


# ============================================================================ forends (pump)
def action_slide(b, Lf):
    """Action bars + slide sleeve: these move with the forend and run back into the receiver."""
    b.tube('sleeve', 0.0128, 0.0117, Lf + 0.002, (0, Lf / 2 - 0.001, TUBE_Z), mat='metal', segs=28)
    for sx in (1, -1):
        b.box('bar%d' % sx, (0.0025, 0.1120, 0.0070), (sx * 0.0105, -0.0460, -0.0220), mat='bare', bevel=0.0004)
    b.box('bar_yoke', (0.0236, 0.0040, 0.0050), (0, -0.0010, -0.0190), mat='metal', bevel=0.0004)


def fe_cut_core(b, body, Lf, tube_r=0.0130):
    cut_each(b, body, [b.cyl('chan', 0.0160, Lf + 0.04, (0, Lf / 2, 0), segs=36)])
    cut_each(b, body, [b.cyl('thole', tube_r, Lf + 0.04, (0, Lf / 2, TUBE_Z), segs=28)])


def collars(b, Lf, w, h, top, cl=0.012):
    """Black collar at each end of a wooden forend."""
    for nm, ya, yb in (('col_r', 0.0, cl), ('col_f', Lf - cl, Lf)):
        s = dict(w=w, h=h, z=top - h / 2, rt=0.0070, rb=0.0200)
        sm = dict(s, w=w - 0.003, h=h - 0.003, z=top - 0.0005 - (h - 0.003) / 2)
        if nm == 'col_r':
            secs = [dict(sm, y=ya), dict(s, y=ya + 0.0020), dict(s, y=yb - 0.0010), dict(sm, y=yb)]
        else:
            secs = [dict(sm, y=ya), dict(s, y=ya + 0.0010), dict(s, y=yb - 0.0020), dict(sm, y=yb)]
        c = b.loft(nm, secs, mat='secondary', bevel=0.0, interp=1)
        fe_cut_core(b, c, Lf)
        cut_each(b, c, [b.tube(nm + '_gr', 0.040, 0.0225, 0.0012, (0, (ya + yb) / 2, top - h / 2), segs=40)])


@part(id="trench_fe_grooved", name="Grooved Walnut Forend", slot="handguard", fits=["trench"], mods={},
      props=dict(pumps=True, travel=TRAVEL),
      desc="Chunky walnut slide forend with moulded finger grooves between black end collars.")
def trench_fe_grooved(b):
    Lf = FE_LEN
    TOP = -0.0090
    def s(y, w, h):
        return dict(y=y, w=w, h=h, z=TOP - h / 2, rt=0.0080, rb=0.0230)
    secs = [s(0.0110, 0.0460, 0.0500), s(0.0180, 0.0540, 0.0570), s(0.0300, 0.0520, 0.0550)]
    yy = 0.042
    k = 0
    while yy < Lf - 0.034:
        secs.append(s(yy, 0.0460, 0.0510) if k % 2 == 0 else s(yy, 0.0520, 0.0555))
        yy += 0.0115
        k += 1
    secs += [s(Lf - 0.0300, 0.0520, 0.0550), s(Lf - 0.0180, 0.0540, 0.0570), s(Lf - 0.0110, 0.0460, 0.0500)]
    body = b.loft('fe', secs, mat='wood', bevel=0.0, interp=3)
    fe_cut_core(b, body, Lf)
    # thin side flats with a maker's line along the top edge
    cut_each(b, body, [mslot(b, 'fe_line', [(Lf - 0.070, 0.0012, 0.0016, (sx * 0.0255, Lf / 2, -0.0175)) for sx in (1, -1)])])
    collars(b, Lf, 0.0480, 0.0520, TOP + 0.0005)
    action_slide(b, Lf)
    b.fx('hand_l', (0, round(Lf / 2, 4), TOP - 0.0560))


@part(id="trench_fe_corncob", name="Slim Corncob Forend", slot="handguard", fits=["trench"],
      mods=dict(mobility=0.03, cycleTime=-0.05, recoil=0.04, adsTime=-0.02),
      props=dict(pumps=True, travel=TRAVEL),
      desc="Slender walnut forend ringed with corncob grooves. Light, fast stroke, less to hold onto.")
def trench_fe_corncob(b):
    Lf = 0.170
    TOP = -0.0110
    s = dict(w=0.0420, h=0.0440, z=TOP - 0.0220, rt=0.0090, rb=0.0200)
    body = b.loft('fe', [dict(s, y=0.0100, w=0.0400, h=0.0420), dict(s, y=0.0150), dict(s, y=Lf - 0.0150),
                         dict(s, y=Lf - 0.0100, w=0.0400, h=0.0420)], mat='wood', bevel=0.0, interp=1)
    fe_cut_core(b, body, Lf)
    y = 0.024
    while y < Lf - 0.020:
        cut_each(b, body, [b.tube('rib%d' % int(y * 1000), 0.034, 0.0198, 0.0028, (0, y, TOP - 0.0220), segs=40)])
        y += 0.0078
    collars(b, Lf, 0.0410, 0.0430, TOP + 0.0005, cl=0.010)
    action_slide(b, Lf)
    b.fx('hand_l', (0, round(Lf / 2, 4), TOP - 0.0450))


@part(id="trench_fe_rail", name="Polymer Rail Forend", slot="handguard", fits=["trench"],
      mods=dict(mobility=-0.03, adsTime=0.02, recoil=-0.03, cycleTime=0.03),
      props=dict(pumps=True, travel=TRAVEL),
      desc="Square-sided polymer slide forend with M-LOK slots on three faces for lights and grips. Heavier stroke.")
def trench_fe_rail(b):
    Lf = FE_LEN
    HW, BOT, TOP = 0.0250, -0.0650, -0.0060
    ZC, H = (TOP + BOT) / 2, TOP - BOT
    m = dict(w=2 * HW, h=H, z=ZC, rt=0.0070, rb=0.0120)
    body = b.loft('fe', [dict(m, y=0.0, w=2 * HW - 0.003, h=H - 0.003), dict(m, y=0.0030), dict(m, y=0.0140, h=H + 0.0040, z=ZC - 0.002),
                         dict(m, y=0.0240), dict(m, y=Lf - 0.0200),
                         dict(m, y=Lf - 0.0080, h=H + 0.0060, z=ZC - 0.0030),
                         dict(m, y=Lf, w=2 * HW - 0.003, h=H + 0.0030, z=ZC - 0.0015)],
                  mat='secondary', bevel=0.0007, interp=2)
    fe_cut_core(b, body, Lf)
    cav = dict(w=2 * HW - 0.0060, h=(TOP - 0.0185) - (BOT + 0.0030), z=((TOP - 0.0185) + (BOT + 0.0030)) / 2,
               rt=0.0030, rb=0.0090)
    cut_each(b, body, [b.loft('cavity', [dict(cav, y=0.0060), dict(cav, y=Lf - 0.0060)], interp=0)])
    slots = []
    for yc in (0.045, 0.090, 0.135):
        slots += [(0.032, 0.0070, 0.010, (HW, yc, ZC)), (0.032, 0.0070, 0.010, (-HW, yc, ZC)),
                  (0.032, 0.0070, 0.010, (0, yc, BOT), (0, 90, 0))]
    cut_each(b, body, [mslot(b, 'mlok', slots)])
    cut_each(b, body, [mslot(b, 'top_gr', [(Lf - 0.040, 0.0014, 0.0016, (sx * HW, Lf / 2, -0.0130)) for sx in (1, -1)])])
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0100, Lf - 0.0110):
            b.screw('sc%d_%d' % (sx, int(yy * 1000)), (sx * HW, yy, ZC + 0.0090), axis=ax, r=0.0022, height=0.0010)
    b.text('t_fe', 'HOLLIS VANE', 0.0024, (-HW - 0.0001, 0.0675, ZC + 0.0005), side='left')
    action_slide(b, Lf)
    mid = 0.090
    b.socket('rail_bottom', (0, mid, BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW, mid, ZC), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, ZC), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, mid, BOT))


# ============================================================================ stocks
# stock frame: origin at the receiver's rear face centre; receiver section there is z [-0.033, +0.033], 36 mm wide
SK_H = RX_REAR_TOP - RX_BOT        # 0.066
BUTT_Y = -0.318
PAD_Y = BUTT_Y - 0.020
GRIP_RAKE = 26.0


def stock_neck(b, mat):
    return b.loft('neck', [L(0.0, RX_W, SK_H, 0.0, rt=0.0080, rb=0.0050), L(-0.0140, RX_W + 0.0020, SK_H + 0.0010, 0.0005, rt=0.0090, rb=0.0060)][::-1],
                  mat=mat, bevel=0.0, interp=0)


def thumbhole_outline():
    return [(0.000, 0.0330, 0.0), (-0.030, 0.0345, 0.012), (-0.150, 0.0380, 0.040), (BUTT_Y + 0.020, 0.0420, 0.010),
            (BUTT_Y + 0.004, 0.0460, 0.004), (BUTT_Y, 0.0460, 0.002), (BUTT_Y, -0.1280, 0.002), (BUTT_Y + 0.010, -0.1320, 0.008),
            (-0.250, -0.1120, 0.040), (-0.170, -0.0980, 0.050), (-0.128, -0.1020, 0.024), (-0.1120, -0.1410, 0.012),
            (-0.0680, -0.1470, 0.010), (-0.0420, -0.0800, 0.030), (-0.0200, -0.0400, 0.008), (0.000, -0.0330, 0.0)]


def butt_loft(b, mat, w=0.0470, bot=-0.1280):
    """Swelled butt over the stock web: rounded cheeks either side, so the butt is not a slab."""
    def s(y, ww, top, bt, r=0.0150):
        return L(y, ww, top - bt, (top + bt) / 2, rt=r, rb=r * 0.8)
    return b.loft('butt', [s(-0.2280, 0.0300, 0.0395, -0.1060, 0.010), s(-0.2450, 0.0420, 0.0405, -0.1110),
                           s(-0.2800, w, 0.0415, bot + 0.0100), s(BUTT_Y + 0.0060, w, 0.0455, bot - 0.0010),
                           s(BUTT_Y, w - 0.0020, 0.0450, bot - 0.0020)], mat=mat, bevel=0.0, interp=3)


def butt_pad(b, top=0.0470, bot=-0.1265, slim=False):
    pad = b.profile('pad', rrect(PAD_Y, BUTT_Y + 0.002, bot, top, 0.008), 0.0440, mat='rubber', round=0.0070, bevel=0.0)
    cut_each(b, pad, [mbox(b, 'pad_gr', [((0.06, 0.0030, 0.0018), (0, PAD_Y, top - 0.012 - i * 0.0105))
                                         for i in range(int((top - bot - 0.020) / 0.0105) + 1)], bevel=0)])
    b.profile('spacer', rrect(BUTT_Y - 0.0010, BUTT_Y + 0.0025, bot + 0.0008, top - 0.0008, 0.007), 0.0425,
              mat='mark' if slim else 'secondary', round=0.0065, bevel=0.0)
    for zz in (top - 0.022, bot + 0.022):
        b.screw('pad_sc%d' % int(abs(zz) * 1000), (0, PAD_Y, zz), axis='-Y', r=0.0024, height=0.0006, kind='slot')


def grip_grooves(b, body, w):
    """Panel of horizontal grooves on both sides of the raked grip."""
    bx = []
    for i in range(10):
        z = -0.0640 - i * 0.0060
        yc = -0.0700 + (z + 0.0900) * 0.49
        for sx in (1, -1):
            bx.append(((0.0060, 0.0270, 0.0018), (sx * (w / 2), yc, z)))
    cut_each(b, body, [mbox(b, 'grip_gr', bx, bevel=0)])


def comb_loft(b, mat, w=0.0410):
    """Rounded comb over the upper web, from the wrist back into the butt: makes the top of the stock a round beam."""
    def s(y, ww, top, bt, rt=0.0150, rb=0.0070):
        return L(y, ww, top - bt, (top + bt) / 2, rt=rt, rb=rb)
    return b.loft('comb', [s(-0.0100, RX_W, 0.0330, -0.0050, 0.0080, 0.0050), s(-0.0300, w - 0.002, 0.0350, -0.0020),
                           s(-0.1200, w, 0.0375, 0.0000), s(-0.2100, w, 0.0400, -0.0040), s(-0.2500, w, 0.0410, -0.0080)],
                  mat=mat, bevel=0.0, interp=3)


def thumbhole(b, body):
    cut_each(b, body, [b.profile('thole', ellipse(-0.1600, -0.0450, 0.0700, 0.0300, ang=-9.0), 0.08)])


@part(id="trench_stock_thumbhole", name="Walnut Thumbhole Stock", slot="stock", fits=STOCK_FITS, mods={},
      desc="Deep walnut thumbhole stock with a grooved pistol grip, inlaid butt, rubber pad and a compact wrist device.")
def trench_stock_thumbhole(b):
    stock_neck(b, 'wood')
    body = side(b, 'stock', thumbhole_outline(), 0.0380, r=0.003, mat='wood', round=0.0130, n=3)
    thumbhole(b, body)
    grip_grooves(b, body, 0.0380)
    butt = butt_loft(b, 'wood')
    comb_loft(b, 'wood')
    # pale inlay slot on both sides of the butt
    for sx in (1, -1):
        cut_each(b, butt, [b.stadium('inl_c%d' % sx, 0.0560, 0.0110, 0.0060, loc=(sx * 0.0235, -0.2800, -0.0350), long='Y', deep='X')])
        b.stadium('inlay%d' % sx, 0.0530, 0.0080, 0.0030, loc=(sx * 0.0218, -0.2800, -0.0350), long='Y', deep='X', mat='mark')
    # sling stud under the toe, QD cup in the grip heel
    b.cyl('stud', 0.0028, 0.0070, (0, BUTT_Y + 0.030, -0.1280), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0068, 0.0046, 0.0030, (0, BUTT_Y + 0.030, -0.1360), axis='X', mat='bare', segs=20)
    b.lathe('gcap', [(0.0, 0.0150), (0.0010, 0.0160), (0.0035, 0.0150), (0.0040, 0.0001)], loc=(0, -0.0900, -0.1470),
            axis='Z', rot=(0, 0, 0), mat='secondary', segs=24)
    butt_pad(b)
    # compact device on a bracket on top of the wrist (light / cheek-rest adjuster)
    dz = 0.0365
    dy0, dy1 = -0.115, -0.065
    b.loft('dv_base', [L(dy0 + 0.004, 0.0140, 0.0040, dz + 0.0010, r=0.0015), L(dy1 - 0.004, 0.0140, 0.0040, dz + 0.0010, r=0.0015)],
           mat='metal', bevel=0.0003, interp=0)
    for yy in (dy0 + 0.010, dy1 - 0.010):
        side(b, 'dv_up%d' % int(-yy * 1000), [(yy - 0.004, dz), (yy + 0.004, dz), (yy + 0.003, dz + 0.0130), (yy - 0.003, dz + 0.0130)],
             0.0090, r=0.0010, mat='metal', round=0.0012, n=2)
    cz = dz + 0.0150
    b.lathe('dv_body', [(0.0, 0.0072), (0.0020, 0.0080), (0.0400, 0.0080), (0.0420, 0.0076)], loc=(0, dy0, cz), axis='Y',
            mat='primary', segs=28)
    b.lathe('dv_cap', [(0.0, 0.0001), (0.0010, 0.0060), (0.0030, 0.0078), (0.0070, 0.0078), (0.0075, 0.0072)],
            loc=(0, dy0 - 0.0070, cz), axis='Y', mat='mark', segs=28)
    b.lathe('dv_ring', [(0.0, 0.0084), (0.0080, 0.0084)], loc=(0, dy1 - 0.0110, cz), axis='Y', mat='metal', segs=28)
    for k in range(3):
        b.tube('dv_kn%d' % k, 0.0087, 0.0079, 0.0012, (0, dy1 - 0.0095 + k * 0.0022, cz), mat='metal', segs=28)
    b.lathe('dv_front', [(0.0, 0.0076), (0.0020, 0.0070), (0.0030, 0.0001)], loc=(0, dy1 - 0.0030, cz), axis='Y', mat='metal', segs=28)
    b.screw('dv_sc', (0.0070, (dy0 + dy1) / 2, dz + 0.0010), axis='X', r=0.0018, height=0.0008, kind='slot')
    b.text('t_st', 'HOLLIS VANE', 0.0034, (-0.0210, -0.2050, 0.0150), side='left')
    b.fx('hand_r', (0, -0.0560, -0.0880), rot=(-GRIP_RAKE, 0, 0))


@part(id="trench_stock_field", name="Walnut Field Stock", slot="stock", fits=STOCK_FITS,
      mods=dict(recoil=-0.05, spread=-0.03, adsTime=0.05, mobility=-0.03),
      desc="Plain closed walnut field stock with a checkered semi-pistol grip and white-line pad. Steady, slower to shoulder.")
def trench_stock_field(b):
    stock_neck(b, 'wood')
    pts = [(0.000, 0.0330, 0.0), (-0.030, 0.0340, 0.012), (-0.150, 0.0360, 0.040), (BUTT_Y + 0.020, 0.0400, 0.010),
           (BUTT_Y + 0.004, 0.0440, 0.004), (BUTT_Y, 0.0440, 0.002), (BUTT_Y, -0.1120, 0.002), (BUTT_Y + 0.010, -0.1160, 0.008),
           (-0.200, -0.0930, 0.060), (-0.120, -0.0880, 0.030), (-0.0950, -0.1230, 0.012), (-0.0700, -0.1270, 0.010),
           (-0.0420, -0.0760, 0.030), (-0.0200, -0.0400, 0.008), (0.000, -0.0330, 0.0)]
    side(b, 'stock', pts, 0.0380, r=0.003, mat='wood', round=0.0130, n=3)
    def s(y, ww, top, bt, r=0.0150):
        return L(y, ww, top - bt, (top + bt) / 2, rt=r, rb=r * 0.8)
    b.loft('butt', [s(-0.1300, 0.0300, 0.0350, -0.0800, 0.010), s(-0.1600, 0.0420, 0.0365, -0.0900),
                    s(-0.2300, 0.0450, 0.0385, -0.0990), s(BUTT_Y + 0.0060, 0.0450, 0.0435, -0.1150),
                    s(BUTT_Y, 0.0430, 0.0430, -0.1145)], mat='wood', bevel=0.0, interp=3)
    for sx in (1, -1):
        pp = [(-0.0300, -0.0420), (-0.0880, -0.0480), (-0.0960, -0.1050), (-0.0700, -0.1100), (-0.0480, -0.0700)]
        pnl = b.profile('chk%d' % sx, fillet(pp, 0.006), 0.0040, loc=(sx * 0.0186, 0, 0), mat='wood', round=0.0012, bevel=0.0)
        hatch(b, pnl, (-0.065, -0.075), 30, 0.0021, 20, width=0.0008)
        hatch(b, pnl, (-0.065, -0.075), -30, 0.0021, 20, width=0.0008)
    b.lathe('gcap', [(0.0, 0.0145), (0.0010, 0.0155), (0.0035, 0.0145), (0.0040, 0.0001)], loc=(0, -0.0830, -0.1250),
            axis='Z', mat='secondary', segs=24)
    b.cyl('stud', 0.0028, 0.0070, (0, BUTT_Y + 0.040, -0.1130), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0068, 0.0046, 0.0030, (0, BUTT_Y + 0.040, -0.1210), axis='X', mat='bare', segs=20)
    butt_pad(b, top=0.0450, bot=-0.1165, slim=True)
    b.text('t_st', 'HOLLIS VANE', 0.0034, (-0.0200, -0.2050, 0.0100), side='left')
    b.fx('hand_r', (0, -0.0560, -0.0800), rot=(-GRIP_RAKE, 0, 0))


@part(id="trench_stock_polymer", name="Polymer Thumbhole Stock", slot="stock", fits=STOCK_FITS,
      mods=dict(mobility=0.04, adsTime=-0.03, recoil=0.05),
      desc="Black moulded thumbhole stock with rubber grip panels and cored-out butt. Lighter, kicks a little harder.")
def trench_stock_polymer(b):
    stock_neck(b, 'secondary')
    body = side(b, 'stock', thumbhole_outline(), 0.0380, r=0.003, mat='secondary', round=0.0110, n=3)
    thumbhole(b, body)
    butt = butt_loft(b, 'secondary', w=0.0440)
    comb = comb_loft(b, 'secondary', w=0.0400)
    for sx in (1, -1):
        cut_each(b, butt, [b.profile('core%d' % sx, rrect(BUTT_Y + 0.016, -0.258, -0.0950, 0.0250, 0.010), 0.010,
                                     loc=(sx * (0.0220 + 0.005 - 0.0018), 0, 0))])
        cut_each(b, comb, [b.profile('comb_pnl%d' % sx, rrect(-0.2050, -0.0500, 0.0070, 0.0230, 0.005), 0.010,
                                     loc=(sx * (0.0200 + 0.005 - 0.0014), 0, 0))])
        # rubber grip panels with horizontal grooves
        top = (-0.0200, -0.0400)
        pp = [(-0.0300, -0.0560), (-0.0800, -0.0560), (-0.0960, -0.1240), (-0.0680, -0.1300)]
        pnl = b.profile('gp%d' % sx, fillet(pp, 0.005), 0.0050, loc=(sx * 0.0180, 0, 0), mat='rubber', round=0.0014, bevel=0.0)
        bx = [((0.0080, 0.040, 0.0014), (sx * 0.0200, -0.0700 + (z + 0.0900) * 0.49, z)) for z in
              [-0.0620 - i * 0.0055 for i in range(12)]]
        cut_each(b, pnl, [mbox(b, 'gpg%d' % sx, bx, bevel=0)])
        for (yy, zz) in ((BUTT_Y + 0.030, -0.0350), (-0.2700, -0.0350)):
            b.screw('psc%d_%d' % (sx, int(-yy * 1000)), (sx * 0.0202, yy, zz), axis='X' if sx > 0 else '-X',
                    r=0.0020, height=0.0008, kind='torx')
    for sx in (1, -1):
        b.cyl('qd%d' % sx, 0.0060, 0.0030, (sx * 0.0215, -0.2500, -0.0950), axis='X', mat='metal', segs=20, bevel=0.0004)
        b.cyl('qdi%d' % sx, 0.0029, 0.0034, (sx * 0.0218, -0.2500, -0.0950), axis='X', mat='secondary', segs=12)
    butt_pad(b)
    b.text('t_st', 'TR-12', 0.0040, (-0.0200, -0.1500, 0.0150), side='left')
    b.fx('hand_r', (0, -0.0560, -0.0880), rot=(-GRIP_RAKE, 0, 0))


# ============================================================================ shell carriers
def carrier(b, n):
    """Side-saddle on the receiver's left face. Origin = centre of the plate's inner face; it extends to -X.
    Shells stand upright, brass heads down, in elastic loops."""
    P = 0.0225
    half = n * P / 2 + 0.004
    plate = b.profile('plate', rrect(-half, half, -0.0240, 0.0220, 0.0060), 0.0040, loc=(-0.0020, 0, 0), mat='secondary',
                      round=0.0012, bevel=0.0)
    cut_each(b, plate, [mslot(b, 'pl_gr', [(2 * half - 0.016, 0.0014, 0.0016, (-0.0040, 0.0, -0.0190))])])
    xs = -(0.0040 + 0.0103)
    for k in range(n):
        y = -half + 0.004 + P * (k + 0.5)
        shell(b, 'cs%d' % k, (xs, y, -0.0400), axis='Z', segs=14)
        for zz in (-0.0130, 0.0120):
            lp = b.tube('loop%d_%d' % (k, int(zz * 1e4)), 0.0116, 0.0101, 0.0090, (xs, y, zz), axis='Z', mat='rubber', segs=24,
                        bevel=0.0003)
    # cross straps the loops are moulded onto
    for zz in (-0.0130, 0.0120):
        b.box('strap%d' % int(zz * 1e4), (0.0030, 2 * half - 0.004, 0.0090), (-0.0050, 0, zz), mat='rubber', bevel=0.0006)
    for dy in (-0.022, 0.022):
        b.screw('sc%d' % int(dy * 1000), (-0.0040, dy, -0.0195 + 0.0), axis='-X', r=0.0020, height=0.0009, kind='hex')
    b.text('t_c', '12 GA', 0.0024, (-0.0041, half - 0.012, 0.0185), side='left')


@part(id="trench_carrier_3", name="3-Shell Side Saddle", slot="carrier", fits=["trench"],
      mods=dict(mobility=-0.01),
      desc="Moulded side saddle holding three spare shells on the left of the receiver.")
def trench_carrier_3(b):
    carrier(b, 3)


@part(id="trench_carrier_6", name="6-Shell Side Saddle", slot="carrier", fits=["trench"],
      mods=dict(mobility=-0.03, adsTime=0.02),
      desc="Full-length side saddle with six spare shells. More on hand, more weight on the left.")
def trench_carrier_6(b):
    carrier(b, 6)


# ============================================================================ second receiver: heavy long-range pump
@part(id="trench_receiver_slug", name="Hollis Vane HS-12 Stalker Receiver", slot="receiver",
      base={"damage": 17, "fireRate": 65, "recoil": 3.5, "spread": 1.8, "adsTime": 0.31, "mobility": 0.86,
            "range": 28, "velocity": 450, "loudness": 1.35, "modes": ["semi"], "caliber": "12 GA MAG",
            "class": "shotgun", "action": "pump", "cycleTime": 0.58, "pellets": 6, "feed": "tube", "adsSpread": 0.5},
      props=dict(platform="TRENCH", boltTravel=TRAVEL),
      desc="Heavy flat-backed magnum pump receiver with bolted steel bolsters, a long rail, a hooded aperture and a tang "
           "safety: six heavy pellets in a tight pattern that carry twice as far.")
def trench_receiver_slug(b):
    xs = RX_W / 2
    FT0, FT1 = -0.190, -0.044                  # the long flat top
    body = side(b, 'body', [(0.0, RX_FRONT_TOP, 0.0), (-0.026, RX_FRONT_TOP + 0.0005, 0.008), (FT1, HUMP, 0.010),
                            (FT0, HUMP, 0.014), (-0.225, RX_REAR_TOP, 0.012), (-0.225, RX_BOT, 0.003),
                            (0.0, RX_BOT, 0.0)], RX_W, r=0.003, mat='primary', round=0.0050, n=4)
    # ejection port: machined surround, then the pocket (right side)
    cut_each(b, body, [b.profile('port_sur', rrect(-0.1040, -0.0360, -0.0150, 0.0175, 0.0045), 0.010, loc=(xs + 0.005 - 0.0012, 0, 0))])
    cut_each(b, body, [b.profile('port_cut', rrect(-0.1000, -0.0400, -0.0110, 0.0140, 0.0028), 0.030, loc=(0.019, 0, 0))])
    # loading port underneath (pocket with a chamfered mouth)
    cut_each(b, body, [b.stadium('lport', 0.0900, 0.0235, 0.060, loc=(0, -0.0830, RX_BOT - 0.0005), long='Y', deep='Z')])
    cut_each(b, body, [b.stadium('lport_ch', 0.0960, 0.0285, 0.006, loc=(0, -0.0830, RX_BOT - 0.0020), long='Y', deep='Z')])
    # seam along the flat-top section and a trigger-plate seam low down
    cut_each(b, body, [mslot(b, 'top_gr', [(0.1300, 0.0014, 0.0016, (sx * xs, -0.1170, 0.0245)) for sx in (1, -1)])])
    cut_each(b, body, [mslot(b, 'low_gr', [(0.0700, 0.0014, 0.0016, (sx * xs, -0.0660, -0.0420)) for sx in (1, -1)])])
    # heavy barrel collar round the front, with clamp screws
    fz, fh = (RX_FRONT_TOP + RX_BOT) / 2, RX_FRONT_TOP - RX_BOT
    b.loft('f_collar', [L(-0.0185, RX_W + 0.0004, fh + 0.0004, fz, rt=0.0060, rb=0.0050),
                        L(-0.0170, RX_W + 0.0044, fh + 0.0040, fz, rt=0.0110, rb=0.0100),
                        L(-0.0105, RX_W + 0.0044, fh + 0.0040, fz, rt=0.0110, rb=0.0100),
                        L(-0.0090, RX_W + 0.0018, fh + 0.0016, fz, rt=0.0095, rb=0.0085),
                        L(-0.0020, RX_W + 0.0018, fh + 0.0016, fz, rt=0.0095, rb=0.0085),
                        L(-0.0005, RX_W + 0.0004, fh + 0.0004, fz, rt=0.0060, rb=0.0050)], mat='metal', bevel=0.0004, interp=0)
    cut_each(b, b.objs[-1], [mslot(b, 'fc_split', [(0.0050, 0.0013, 0.0040, (sx * (xs + 0.0022), -0.0138, -0.0160)) for sx in (1, -1)])])
    for sx in (1, -1):
        for zz in (0.0085, -0.0400):
            b.screw('fc_sc%d_%d' % (sx, int(zz * 1e4 + 500)), (sx * (xs + 0.0021), -0.0138, zz), axis='X' if sx > 0 else '-X',
                    r=0.0022, height=0.0009, kind='hex')
    # bolted steel bolsters over the rear half (both sides), each with a milled fuller
    BP = [(-0.2140, -0.0440), (-0.2140, 0.0020), (-0.2000, 0.0160), (-0.1180, 0.0160), (-0.1100, 0.0080), (-0.1100, -0.0440)]
    FX = xs + 0.0018                           # outer face of the bolsters
    for sx in (1, -1):
        pl = b.profile('bolster%d' % sx, dedupe(fillet(BP, 0.0040)), 0.0030, loc=(sx * (xs + 0.0003), 0, 0), mat='metal',
                       bevel=0.0, round=0.0010)
        cut_each(b, pl, [b.stadium('fuller%d' % sx, 0.0660, 0.0080, 0.0200, loc=(sx * FX, -0.1590, 0.0050), long='Y', deep='X')])
        for (yy, zz) in ((-0.2085, -0.0050), (-0.1975, 0.0095), (-0.1160, 0.0090), (-0.1160, -0.0385), (-0.2085, -0.0385)):
            b.screw('bs%d_%d_%d' % (sx, int(-yy * 1e4), int(zz * 1e4 + 500)), (sx * FX, yy, zz), axis='X' if sx > 0 else '-X',
                    r=0.0021, height=0.0009, kind='torx')
    # recoil cross-bolts through the flat-top section (domed heads both sides)
    for yy in (-0.0580, -0.1320):
        mcyl(b, 'xb_boss%d' % int(-yy * 1000), [(0.0054, RX_W + 0.0010, (0, yy, 0.0245))], mat='metal', segs=24, bevel=0.0005)
        b.lathe('xb_r%d' % int(-yy * 1000), [(0.0, 0.0038), (0.0008, 0.0038), (0.0015, 0.0028), (0.0019, 0.0001)],
                loc=(xs + 0.0005, yy, 0.0245), axis='X', mat='bare', segs=20)
        b.lathe('xb_l%d' % int(-yy * 1000), [(0.0, 0.0001), (0.0004, 0.0028), (0.0011, 0.0038), (0.0019, 0.0038)],
                loc=(-xs - 0.0024, yy, 0.0245), axis='X', mat='bare', segs=20)
    # trigger-group pins through the bolsters
    PINS = [(-0.1450, -0.0340), (-0.1850, -0.0340)]
    mcyl(b, 'pins', [(0.0022, 2 * FX + 0.0010, (0, y, z)) for (y, z) in PINS], mat='bare', segs=14)
    # rear tang flare where the stock meets the receiver
    b.loft('tang', [L(-0.2235, RX_W + 0.0008, RX_REAR_TOP - RX_BOT + 0.0006, STOCK_Z, rt=0.0080, rb=0.0050),
                    L(-0.2250, RX_W + 0.0008, RX_REAR_TOP - RX_BOT + 0.0006, STOCK_Z, rt=0.0080, rb=0.0050)],
           mat='metal', bevel=0.0004, interp=0)
    # tang safety on the rear slope: track plate, ribbed slider, red dot
    th = math.degrees(math.atan2(HUMP - RX_REAR_TOP, FT0 + 0.225))
    al = Vector((0, math.cos(math.radians(th)), math.sin(math.radians(th))))
    nr = Vector((0, -math.sin(math.radians(th)), math.cos(math.radians(th))))
    mid = Vector((0, -0.2070, HUMP - (FT0 + 0.2070) * math.tan(math.radians(th))))
    b.box('saf_track', (0.0120, 0.0210, 0.0016), tuple(mid + nr * 0.0003), rot=(th, 0, 0), mat='metal', bevel=0.0004)
    b.box('saf_slide', (0.0085, 0.0080, 0.0036), tuple(mid - al * 0.0035 + nr * 0.0022), rot=(th, 0, 0), mat='metal', bevel=0.0008)
    mbox(b, 'saf_ribs', [((0.0070, 0.0008, 0.0008), tuple(mid - al * (0.0035 + k * 0.0020) + nr * 0.0042), (th, 0, 0)) for k in (-1, 0, 1)],
         mat='metal', bevel=0.0002)
    b.box('saf_dot', (0.0034, 0.0034, 0.0006), tuple(mid + al * 0.0060 + nr * 0.0012), rot=(th, 0, 0), mat='accent', bevel=0.0)
    # carrier mount screws (hidden under a carrier, visible without one)
    b.screw('car_sc_f', (-xs, CAR_Y + 0.022, CAR_Z), axis='-X', r=0.0019, height=0.0008, kind='torx')
    b.screw('car_sc_r', (-FX, CAR_Y - 0.022, CAR_Z), axis='-X', r=0.0019, height=0.0008, kind='torx')
    # front: barrel-ring face and mag-tube ring
    b.tube('mag_ring', 0.0140, 0.0116, 0.0015, (0, 0.00075, TUBE_Z), mat='metal', segs=28)
    b.lathe('bbl_ring', [(0.0, 0.0158), (0.0010, 0.0162), (0.0015, 0.0150)], loc=(0, 0.0, 0), mat='metal', segs=32)
    # long top rail on the flat top, rail screws
    b.rail('rail', 0.100, (0, -0.153, HUMP))
    for yy in (-0.1432, -0.0632):
        b.screw('rsc%d' % int(-yy * 1000), (0.0, yy, HUMP + 0.0055), axis='Z', r=0.0016, height=0.0006, kind='hex')
    # hooded aperture rear sight: base, windowed hood, aperture ring on a post, windage drum
    gy = GR_Y
    b.loft('gr_base', [L(gy - 0.0100, 0.0260, 0.0066, HUMP + 0.0031, r=0.0018), L(gy + 0.0085, 0.0260, 0.0066, HUMP + 0.0031, r=0.0018)],
           mat='metal', bevel=0.0004, interp=0)
    hood = b.tube('gr_hood', 0.0118, 0.0100, 0.0150, (0, gy, GR_Z), mat='metal', segs=32, bevel=0.0004)
    cut_each(b, hood, [b.stadium('hood_w', 0.0085, 0.0055, 0.04, loc=(0, gy, GR_Z + 0.0010), long='Y', deep='X')])
    b.box('gr_post', (0.0040, 0.0040, 0.0064), (0, gy, GR_Z - 0.0086), mat='metal', bevel=0.0005)
    b.tube('gr_ring', 0.0058, 0.0028, 0.0040, (0, gy, GR_Z), mat='metal', segs=28, bevel=0.0004)
    b.lathe('gr_wind', [(0.0, 0.0020), (0.0005, 0.0036), (0.0035, 0.0036), (0.0040, 0.0026)], loc=(0.0112, gy + 0.0045, GR_Z - 0.0075),
            axis='X', mat='bare', segs=18)
    b.screw('gr_elev', (-0.0130, gy - 0.001, HUMP + 0.0034), axis='-X', r=0.0016, height=0.0007, kind='slot')
    # interior wall seen through the open port, then the bolt (animated)
    b.box('port_wall', (0.0008, 0.064, 0.024), (0.0044, -0.0700, 0.0015), mat='metal', bevel=0.0)
    bolt = b.box('bolt', (0.0120, 0.0680, 0.0210), (0.0035, -0.0690, 0.0015), mat='bare', bevel=0.0010, node='anim_bolt')
    cut_each(b, bolt, [mslot(b, 'bolt_gr', [(0.040, 0.0030, 0.0030, (0.0095, -0.0760, 0.0070)),
                                            (0.018, 0.0024, 0.0030, (0.0095, -0.0460, -0.0045))])])
    b.box('extractor', (0.0016, 0.0130, 0.0036), (0.0098, -0.0405, 0.0050), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ext_pin', 0.0011, 0.0022, (0.0100, -0.0455, 0.0050), axis='X', mat='bare', segs=8, node='anim_bolt')
    b.box('lock_blk', (0.0016, 0.0120, 0.0130), (0.0098, -0.0920, 0.0015), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('bolt_head', 0.0085, 0.0080, (0.0010, -0.0350, 0.0015), mat='bare', segs=24, bevel=0.0005, node='anim_bolt')
    # shell lifter + latches inside the loading port
    lift = b.box('lifter', (0.0200, 0.0700, 0.0016), (0, -0.0880, -0.0210), mat='metal', bevel=0.0003)
    cut_each(b, lift, [b.stadium('lift_sl', 0.040, 0.0070, 0.01, loc=(0, -0.0950, -0.0210), long='Y', deep='Z')])
    mbox(b, 'latches', [((0.0020, 0.0090, 0.0050), (sx * 0.0108, -0.0440, -0.0260)) for sx in (1, -1)], mat='bare')
    # deep rounded steel trigger bow, wide steel trigger, push-button action release in the bow's front root
    GC = (-0.1760, RX_BOT + 0.0010)
    def bow(a, bz, n=22):
        return [(GC[0] + a * math.cos(-math.pi * k / n), GC[1] + bz * math.sin(-math.pi * k / n)) for k in range(n + 1)]
    guard = b.profile('guard', [(GC[0] + 0.0360, RX_BOT + 0.0040)] + bow(0.0360, 0.0300) + [(GC[0] - 0.0360, RX_BOT + 0.0040)],
                      0.0140, mat='metal', round=0.0022, bevel=0.0)
    cut_each(b, guard, [b.profile('guard_in', [(GC[0] + 0.0297, GC[1] + 0.0021)] + bow(0.0297, 0.0243, 18) + [(GC[0] - 0.0297, GC[1] + 0.0021)], 0.04)])
    side(b, 'trigger', [(-0.1740, -0.0510), (-0.1752, -0.0590), (-0.1740, -0.0660), (-0.1715, -0.0700, 0.0008),
                        (-0.1760, -0.0712, 0.0008), (-0.1802, -0.0670), (-0.1810, -0.0590), (-0.1800, -0.0510)],
         0.0080, r=0.0012, mat='bare', round=0.0013, n=2)
    b.cyl('act_rel', 0.0034, 0.0200, (0, -0.1441, -0.0580), axis='X', mat='bare', segs=18, bevel=0.0005)
    # QD sling cup at the rear (left), on the bolster
    b.cyl('qd', 0.0056, 0.0030, (-FX, -0.2030, -0.0200), axis='X', mat='metal', segs=20, bevel=0.0004)
    b.cyl('qd_in', 0.0027, 0.0034, (-FX - 0.0003, -0.2030, -0.0200), axis='X', mat='secondary', segs=12)
    # markings
    b.text('t_model', 'HOLLIS VANE', 0.0030, (-FX, -0.1580, -0.0090), side='left')
    b.text('t_name', 'HS-12 STALKER', 0.0026, (-FX, -0.1580, -0.0170), side='left')
    b.text('t_cal', '12 GA 76 mm MAG', 0.0020, (-FX, -0.1580, -0.0240), side='left')
    b.text('t_r', 'HS-12', 0.0042, (FX, -0.1620, -0.0110), side='right')
    b.text('t_serial', 'HV 51206', 0.0020, (FX, -0.1620, -0.0210), side='right')
    # ---------------------------------------------------------------- sockets / fx (identical to trench_receiver)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['trench'], default='trench_barrel_185')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', tags=['trench'], rot=(90, 0, 0), default='trench_mag_5')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['trench'], default='trench_fe_grooved', label='Forend')
    b.socket('stock', (0, -RX_LEN, STOCK_Z), slot='stock', tags=['trench'], default='trench_stock_thumbhole')
    b.socket('optic', (0, OPTIC_Y, RAIL_TOP), slot='optic', tags=['pic'], default=None)
    b.socket('side', (-xs, CAR_Y, CAR_Z), slot='carrier', tags=['trench'], default='trench_carrier_3', label='Shell Carrier')
    b.fx('eject', (0.0170, -0.0700, 0.0015))
    b.fx('sight', (0, GR_Y, GR_Z))
