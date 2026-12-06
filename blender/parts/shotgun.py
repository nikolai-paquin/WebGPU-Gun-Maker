"""Shotgun platform (group `shotgun`): 12-gauge pump-action with a tube magazine under the barrel.

Receiver datum (origin = bore axis at the front face of the receiver):
    receiver   y [-0.215, 0]   z [-0.048, +0.017]   width 33 mm, top rail top at z = +0.0265
    ejection   right side y [-0.100, -0.035]   loading port underneath y [-0.1255, -0.0355]
    mag tube   axis z = -0.030 (tube OD 23 mm), socket (0, 0, -0.030) rot (90, 0, 0)
    forend     socket (0, +0.092, 0); the whole forend slides back 0.09 (props.travel) when pumped
    stock      socket (0, -0.215, -0.012)
    barrel lug ring around the mag tube at y [0.268, 0.283] (every barrel); forend front stops at 0.262
Shells: 12 ga, 70 mm long, 20 mm diameter, brass head + accent hull.
"""
import math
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


def rod(b, name, p0, p1, r, mat='bare', segs=14, bevel=0.0004, node=None):
    """Cylinder from point p0 to point p1."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    d.normalize()
    a = math.degrees(math.asin(max(-1.0, min(1.0, d.z))))
    c = math.degrees(math.atan2(-d.x, d.y))
    return b.cyl(name, r, L, tuple((p0 + p1) / 2), axis='Y', rot=(a, 0, c), mat=mat, segs=segs, bevel=bevel, node=node)


def hatch(b, target, center, ang, spacing, n, width=0.0009, depth=0.06, length=0.12):
    """Cut parallel grooves through `target` in the side plane, angle `ang` from +Y."""
    a = math.radians(ang)
    p = (-math.sin(a), math.cos(a))
    bx = []
    for k in range(-n, n + 1):
        bx.append(((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0)))
    return b.cut(target, mbox(b, 'hatch', bx, mat='secondary', bevel=0))


# ---------------------------------------------------------------- raked grips
def rk_pt(top, rake, s, f):
    """World (y, z) of the point s down a grip axis that starts at `top` and rakes back `rake` degrees,
    offset f forward (perpendicular to the axis)."""
    R = math.radians(rake)
    return (top[0] - s * math.sin(R) + f * math.cos(R), top[1] - s * math.cos(R) - f * math.sin(R))


def raked(b, name, top, rake, secs, mat='secondary', interp=3, bevel=0.0):
    """Grip-like loft down a raked axis. secs = [(s, front, back, w, r_front, r_back), ...]."""
    L = [dict(y=s, w=w, h=fr - bk, z=(fr + bk) / 2, rt=rt, rb=rb) for (s, fr, bk, w, rt, rb) in secs]
    return b.loft(name, L, loc=(0, top[0], top[1]), rot=(-(90 + rake), 0, 0), mat=mat, bevel=bevel, interp=interp, segs=6)


GRIP_RAKE = 17.0
GRIP_S = [(-0.010, 0.0210, -0.0215, 0.0300, 0.0120, 0.0100),
          (0.008, 0.0205, -0.0222, 0.0306, 0.0125, 0.0105),
          (0.022, 0.0172, -0.0238, 0.0318, 0.0125, 0.0115),
          (0.034, 0.0218, -0.0250, 0.0328, 0.0135, 0.0125),
          (0.046, 0.0178, -0.0258, 0.0334, 0.0135, 0.0130),
          (0.058, 0.0216, -0.0262, 0.0336, 0.0135, 0.0130),
          (0.070, 0.0180, -0.0262, 0.0334, 0.0135, 0.0130),
          (0.083, 0.0212, -0.0262, 0.0328, 0.0135, 0.0125),
          (0.096, 0.0232, -0.0272, 0.0330, 0.0135, 0.0120),
          (0.104, 0.0226, -0.0266, 0.0314, 0.0115, 0.0105)]


def pistol_grip(b, top, hand=True):
    """Polymer pistol grip with finger grooves, rubber stippled side panels and a flared base.
    `top` = (y, z) where the grip axis meets the underside it hangs from. Adds `fx hand_r`."""
    raked(b, 'grip', top, GRIP_RAKE, GRIP_S, interp=2)
    for sx in (1, -1):
        pts = [rk_pt(top, GRIP_RAKE, 0.030, 0.0030), rk_pt(top, GRIP_RAKE, 0.030, -0.0115),
               rk_pt(top, GRIP_RAKE, 0.090, -0.0115), rk_pt(top, GRIP_RAKE, 0.090, 0.0030)]
        pnl = b.profile('gpnl%d' % sx, fillet(pts, 0.004), 0.0060, loc=(sx * 0.0145, 0, 0), mat='rubber',
                        round=0.0012, bevel=0.0)
        c = rk_pt(top, GRIP_RAKE, 0.060, -0.004)
        hatch(b, pnl, c, 90 - GRIP_RAKE + 45, 0.0024, 16, width=0.0008)
        hatch(b, pnl, c, 90 - GRIP_RAKE - 45, 0.0024, 16, width=0.0008)
    raked(b, 'grip_base', top, GRIP_RAKE, [(0.100, 0.0236, -0.0278, 0.0330, 0.0130, 0.0120),
                                           (0.1055, 0.0242, -0.0284, 0.0338, 0.0130, 0.0122),
                                           (0.1090, 0.0226, -0.0268, 0.0318, 0.0115, 0.0105)], interp=1, bevel=0.0005)
    y, z = rk_pt(top, GRIP_RAKE, 0.1045, -0.0200)
    b.tube('lanyard', 0.0034, 0.0019, 0.0090, (0, y, z - 0.0010), axis='X', mat='metal', segs=14)
    if hand:
        y, z = rk_pt(top, GRIP_RAKE, 0.050, -0.0022)
        b.fx('hand_r', (0, y, z), rot=(-GRIP_RAKE, 0, 0))


def stock_collar(b, length=0.010, mat='secondary'):
    """Short collar matching the receiver's rear cross-section (stock frame: receiver z -0.036 .. +0.029)."""
    return b.loft('collar', [dict(y=0.0, w=0.0326, h=0.0646, z=-0.0035, rt=0.0068, rb=0.0040),
                             dict(y=-0.0015, w=0.0340, h=0.0660, z=-0.0035, rt=0.0074, rb=0.0045),
                             dict(y=-length, w=0.0340, h=0.0660, z=-0.0035, rt=0.0074, rb=0.0045)],
                  mat=mat, bevel=0.0006, interp=0)


# ---------------------------------------------------------------- 12 ga shell
SHELL_L = 0.070
BRASS = [(0.0, 0.0086), (0.0004, 0.0101), (0.0013, 0.0101), (0.0015, 0.0098), (0.0128, 0.0098), (0.0130, 0.0094)]
HULL = [(0.0120, 0.0096), (0.0680, 0.0097), (0.0694, 0.0090), (0.0700, 0.0070), (0.0697, 0.0030), (0.0694, 0.0001)]


def shell(b, i, y_head, z=0.0, segs=16, hull='accent'):
    """12 ga shell lying along +Y, head (rim) at y_head. Node round_<i>."""
    node = 'round_%d' % i
    b.lathe('sh_b%d' % i, BRASS, loc=(0, y_head, z), mat='brass', segs=segs, node=node)
    b.lathe('sh_h%d' % i, HULL, loc=(0, y_head, z), mat=hull, segs=segs, node=node)
    b.cyl('sh_p%d' % i, 0.0026, 0.0006, (0, y_head + 0.0001, z), mat='bare', segs=10, bevel=0, node=node)


# ---------------------------------------------------------------- platform constants
RX_LEN = 0.215
RX_TOP, RX_BOT = 0.017, -0.048
RX_W = 0.033
RAIL_TOP = RX_TOP + 0.0095
TUBE_Z = -0.030
TUBE_R = 0.0115
FE_Y = 0.092          # forend socket (rear face) in the closed position
FE_LEN = 0.170
TRAVEL = 0.09
LUG_Y = 0.268         # barrel lug (around the mag tube) y [LUG_Y, LUG_Y + 0.015]
STOCK_Z = -0.012
GRIP_TOP = (-0.022, -0.034)   # stock frame


# ============================================================================ receiver
@part(id="shotgun_receiver", name="Brannoc PX-12 Receiver", slot="receiver",
      base={"damage": 14, "fireRate": 75, "recoil": 3.2, "spread": 3.2, "adsTime": 0.25, "mobility": 0.92,
            "range": 15, "velocity": 400, "loudness": 1.3, "modes": ["semi"], "caliber": "12ga 70mm",
            "class": "shotgun", "action": "pump", "cycleTime": 0.5, "pellets": 8, "feed": "tube", "adsSpread": 0.7},
      props=dict(platform="SHOTGUN", boltTravel=TRAVEL),
      desc="Milled 12-gauge pump receiver: flat-top rail, loading port underneath, ejection port right, "
           "cross-bolt safety and action release in a polymer trigger group.")
def shotgun_receiver(b):
    ZC, H = (RX_TOP + RX_BOT) / 2, RX_TOP - RX_BOT
    sec = dict(w=RX_W, h=H, z=ZC, rt=0.0070, rb=0.0040)
    body = b.loft('body', [dict(sec, y=-RX_LEN, w=RX_W - 0.002, h=H - 0.002),
                           dict(sec, y=-RX_LEN + 0.003),
                           dict(sec, y=-0.004),
                           dict(sec, y=0.0, w=RX_W - 0.002, h=H - 0.002)], bevel=0.0007, interp=0)
    # ejection port: machined surround, then the port pocket (right side)
    b.cut(body, b.profile('port_sur', rrect(-0.1040, -0.0310, -0.0135, 0.0150, 0.0040), 0.010,
                          loc=(RX_W / 2 + 0.005 - 0.0012, 0, 0)))
    b.cut(body, b.profile('port_cut', rrect(-0.1000, -0.0350, -0.0100, 0.0120, 0.0025), 0.030, loc=(0.019, 0, 0)))
    # loading port underneath (pocket with a chamfered mouth)
    b.cut(body, b.stadium('lport', 0.0900, 0.0235, 0.060, loc=(0, -0.0805, -0.0485), long='Y', deep='Z'))
    b.cut(body, b.stadium('lport_ch', 0.0960, 0.0285, 0.006, loc=(0, -0.0805, -0.0500), long='Y', deep='Z'))
    # marking panels (recessed) and long side flutes
    b.cut(body, b.profile('pnl_l', rrect(-0.1960, -0.1150, -0.0365, -0.0115, 0.0040), 0.010,
                          loc=(-(RX_W / 2 + 0.005 - 0.0008), 0, 0)))
    b.cut(body, b.profile('pnl_r', rrect(-0.1960, -0.1150, -0.0365, -0.0190, 0.0040), 0.010,
                          loc=(RX_W / 2 + 0.005 - 0.0008, 0, 0)))
    b.cut(body, mslot(b, 'flutes', [(0.090, 0.0016, 0.0016, (sx * RX_W / 2, -0.1580, 0.0060)) for sx in (1, -1)] +
                      [(0.060, 0.0016, 0.0016, (-RX_W / 2, -0.0700, 0.0060))]))
    # lower belt groove + front lower relief (both sides)
    b.cut(body, mslot(b, 'belt', [(0.196, 0.0018, 0.0016, (sx * RX_W / 2, -0.1110, -0.0425)) for sx in (1, -1)]))
    for sx in (1, -1):
        b.cut(body, b.profile('relief%d' % sx, fillet([(-0.0300, -0.0390), (-0.0080, -0.0390), (-0.0040, -0.0300),
                                                        (-0.0040, -0.0060), (-0.0300, -0.0060)], 0.0035), 0.010,
                                                       loc=(sx * (RX_W / 2 + 0.005 - 0.0010), 0, 0)))
    # panel screws
    for sx in (1, -1):
        zz = -0.0155 if sx < 0 else -0.0225
        for yy in (-0.1910, -0.1200):
            b.screw('psc%d_%d' % (sx, int(-yy * 1000)), (sx * (RX_W / 2 - 0.0008), yy, zz), axis='X' if sx > 0 else '-X',
                    r=0.0019, height=0.0008, kind='torx')
    # front: barrel-ring face and mag-tube ring
    b.tube('mag_ring', 0.0140, 0.0116, 0.0015, (0, 0.00075, TUBE_Z), mat='metal', segs=28)
    b.lathe('bbl_ring', [(0.0, 0.0158), (0.0010, 0.0162), (0.0015, 0.0150)], loc=(0, 0.0, 0), mat='metal', segs=32)
    # top rail + rail screws
    b.rail('rail', 0.196, (0, -0.206, RX_TOP))
    # interior wall seen through the open port, then the bolt (animated)
    b.box('port_wall', (0.0008, 0.064, 0.021), (0.0044, -0.0675, 0.0010), mat='metal', bevel=0.0)
    bolt = b.box('bolt', (0.0120, 0.0700, 0.0200), (0.0035, -0.0640, 0.0010), mat='bare', bevel=0.0010, node='anim_bolt')
    b.cut(bolt, mslot(b, 'bolt_gr', [(0.040, 0.0030, 0.0030, (0.0095, -0.0720, 0.0060)),
                                     (0.018, 0.0024, 0.0030, (0.0095, -0.0420, -0.0045))]))
    b.box('extractor', (0.0016, 0.0130, 0.0036), (0.0098, -0.0365, 0.0040), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ext_pin', 0.0011, 0.0022, (0.0100, -0.0415, 0.0040), axis='X', mat='bare', segs=8, node='anim_bolt')
    b.box('lock_blk', (0.0016, 0.0120, 0.0130), (0.0098, -0.0880, 0.0010), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('bolt_head', 0.0085, 0.0080, (0.0010, -0.0310, 0.0010), mat='bare', segs=24, bevel=0.0005, node='anim_bolt')
    b.box('bolt_rib', (0.0010, 0.0420, 0.0016), (0.0099, -0.0640, -0.0075), mat='metal', bevel=0.0002, node='anim_bolt')
    # shell lifter + shell latches inside the loading port
    lift = b.box('lifter', (0.0200, 0.0700, 0.0016), (0, -0.0870, -0.0193), mat='metal', bevel=0.0003)
    b.cut(lift, b.stadium('lift_sl', 0.040, 0.0070, 0.01, loc=(0, -0.0950, -0.0193), long='Y', deep='Z'))
    mbox(b, 'latches', [((0.0020, 0.0090, 0.0050), (sx * 0.0108, -0.0420, -0.0230)) for sx in (1, -1)], mat='bare')
    # trigger group: polymer housing + guard
    guard = side(b, 'guard', [(-0.1280, -0.0460, 0.0), (-0.2130, -0.0460, 0.0), (-0.2130, -0.0580, 0.004),
                              (-0.2040, -0.0650, 0.004), (-0.1960, -0.0775, 0.010), (-0.1420, -0.0775, 0.012),
                              (-0.1320, -0.0600, 0.008), (-0.1280, -0.0520, 0.002)],
                 0.0160, mat='secondary', round=0.0030)
    b.cut(guard, b.profile('guard_in', fillet([(-0.1950, -0.0520), (-0.1410, -0.0520), (-0.1440, -0.0705),
                                                (-0.1880, -0.0705)], 0.0060), 0.04))
    side(b, 'trigger', [(-0.1700, -0.0500), (-0.1712, -0.0580), (-0.1700, -0.0650), (-0.1680, -0.0682, 0.0008),
                        (-0.1722, -0.0692, 0.0008), (-0.1762, -0.0655), (-0.1770, -0.0580), (-0.1760, -0.0500)],
         0.0065, r=0.0012, mat='metal', round=0.0013, n=2)
    # cross-bolt safety behind the trigger (red band on the left = fire)
    b.cyl('safety', 0.0040, 0.0200, (0, -0.2005, -0.0545), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.tube('safety_band', 0.0044, 0.0030, 0.0014, (-0.0090, -0.2005, -0.0545), axis='X', mat='accent', segs=20)
    # action release lever (left, ahead of the guard)
    side(b, 'act_rel', [(-0.1440, -0.0490), (-0.1380, -0.0485), (-0.1215, -0.0570, 0.002), (-0.1235, -0.0615, 0.002),
                        (-0.1420, -0.0550)], 0.0030, r=0.0012, x=-0.0095, mat='metal', round=0.0008, n=2)
    b.screw('act_piv', (-0.0110, -0.1400, -0.0518), axis='-X', r=0.0020, height=0.0008, kind='slot')
    # trigger-group pins with bosses
    PINS = [(-0.1480, -0.0410), (-0.2010, -0.0410)]
    mcyl(b, 'pin_boss', [(0.0040, RX_W + 0.0006, (0, y, z)) for (y, z) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(0.0023, RX_W + 0.0016, (0, y, z)) for (y, z) in PINS], mat='bare', segs=14)
    # QD sling cup at the rear (left)
    b.cyl('qd', 0.0060, 0.0030, (-RX_W / 2, -0.2020, 0.0040), axis='X', mat='metal', segs=20, bevel=0.0004)
    b.cyl('qd_in', 0.0029, 0.0034, (-RX_W / 2 - 0.0003, -0.2020, 0.0040), axis='X', mat='secondary', segs=12)
    # markings
    b.text('t_model', 'BRANNOC PX-12', 0.0034, (-RX_W / 2 + 0.0007, -0.1555, -0.0205), side='left')
    b.text('t_cal', '12 GA  70 mm', 0.0022, (-RX_W / 2 + 0.0007, -0.1555, -0.0290), side='left')
    b.text('t_serial', 'BX-20417', 0.0024, (RX_W / 2 - 0.0007, -0.1555, -0.0280), side='right')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['shotgun'], default='shotgun_barrel_185')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', tags=['shotgun'], rot=(90, 0, 0), default='shotgun_mag_6')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['shotgun'], default='shotgun_fe_classic', label='Forend')
    b.socket('stock', (0, -RX_LEN, STOCK_Z), slot='stock', tags=['shotgun'], default='shotgun_stock_pg')
    b.socket('optic', (0, -0.1050, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.0170, -0.0675, 0.0010))
    b.fx('sight', (0, -0.1050, RAIL_TOP))


# ============================================================================ barrels
def make_barrel(b, L, kind):
    R = 0.0108
    pts = [(-0.030, 0.0138), (-0.0005, 0.0138), (0.0, 0.0150), (0.040, 0.0150), (0.075, R),
           (L - 0.004, R), (L - 0.0015, R - 0.0004), (L, R - 0.0010)]
    bar = b.lathe('barrel', pts, mat='metal', segs=32)
    b.cut(bar, b.cyl('bore', 0.0092, 0.06, (0, L - 0.020, 0), segs=28))
    b.text('t_ga', '12 GA  70', 0.0026, (-0.0151, 0.020, 0.0), side='left')
    # barrel lug: ring around the mag tube + web up to the barrel
    b.tube('lug_ring', 0.0160, 0.0117, 0.015, (0, LUG_Y + 0.0075, TUBE_Z), mat='metal', segs=28, bevel=0.0005)
    b.box('lug_web', (0.0100, 0.0150, 0.0100), (0, LUG_Y + 0.0075, -0.0115), mat='metal', bevel=0.0006)
    b.screw('lug_sc', (0.0050, LUG_Y + 0.0075, -0.0120), axis='X', r=0.0018, height=0.0008, kind='slot')
    if kind == 'shield':
        y0, y1 = 0.090, L - 0.050
        hs = b.tube('shield', 0.0148, 0.0134, y1 - y0, (0, (y0 + y1) / 2, 0), mat='secondary', segs=32)
        b.cut(hs, b.box('hs_cut', (0.05, y1 - y0 + 0.01, 0.03), (0, (y0 + y1) / 2, -0.0130)))
        holes = []
        y = y0 + 0.016
        k = 0
        while y < y1 - 0.012:
            for x in ((0.0,) if k % 2 == 0 else (-0.0080, 0.0080)):
                holes.append((0.0032, 0.03, (x, y, 0.012)))
            y += 0.0105
            k += 1
        b.cut(hs, mcyl(b, 'hs_holes', holes, axis='Z', segs=12))
        for yy in (y0 + 0.004, y1 - 0.004):
            b.tube('hs_band%d' % int(yy * 1000), 0.0156, 0.0109, 0.0070, (0, yy, 0), mat='metal', segs=32, bevel=0.0004)
            b.screw('hs_sc%d' % int(yy * 1000), (0.0, yy, -0.0156), axis='-Z', r=0.0018, height=0.0008)
        # ghost-ring-free breacher: front blade on the band
        side(b, 'fsight', [(L - 0.040, 0.010), (L - 0.024, 0.010), (L - 0.026, 0.0185, 0.001), (L - 0.034, 0.0185, 0.001)],
             0.0030, r=0.0008, mat='metal', round=0.0008, n=2)
        b.tube('fs_band', 0.0122, 0.0109, 0.016, (0, L - 0.032, 0), mat='metal', segs=28, bevel=0.0004)
        b.box('fs_dot', (0.0012, 0.0016, 0.0016), (0, L - 0.030, 0.0175), mat='accent', bevel=0)
    elif kind == 'bead':
        b.loft('bead_ramp', [dict(y=L - 0.030, w=0.0050, h=0.0012, z=R - 0.0002, r=0.0006),
                             dict(y=L - 0.016, w=0.0060, h=0.0040, z=R + 0.0010, r=0.0018),
                             dict(y=L - 0.010, w=0.0060, h=0.0040, z=R + 0.0010, r=0.0018)], mat='metal', bevel=0.0003)
        b.lathe('bead', [(0, 0.0001), (0.0006, 0.0016), (0.0018, 0.0021), (0.0030, 0.0016), (0.0036, 0.0001)],
                loc=(0, L - 0.0145, R + 0.0050), axis='Z', mat='bare', segs=14)
    elif kind == 'rib':
        y0, y1 = 0.085, L - 0.006
        posts = []
        y = y0
        while y < y1 - 0.005:
            posts.append(((0.0050, 0.0050, 0.0065), (0, y, R + 0.0022)))
            y += 0.034
        posts.append(((0.0050, 0.0050, 0.0065), (0, y1 - 0.0025, R + 0.0022)))
        mbox(b, 'rib_posts', posts, mat='metal', bevel=0.0004)
        rib = b.loft('rib', [dict(y=y0 - 0.006, w=0.0060, h=0.0010, z=R + 0.0050, r=0.0004),
                             dict(y=y0, w=0.0080, h=0.0022, z=R + 0.0060, r=0.0006),
                             dict(y=y1, w=0.0080, h=0.0022, z=R + 0.0060, r=0.0006)], mat='metal', bevel=0.0, interp=1)
        b.cut(rib, mslot(b, 'rib_gr', [(y1 - y0 - 0.006, 0.0007, 0.004, (x, (y0 + y1) / 2, R + 0.0072), (0, 90, 0))
                                       for x in (-0.0016, 0.0, 0.0016)]))
        b.lathe('bead', [(0, 0.0001), (0.0004, 0.0012), (0.0014, 0.0017), (0.0024, 0.0012), (0.0028, 0.0001)],
                loc=(0, L - 0.008, R + 0.0070), axis='Z', mat='bare', segs=12)
        b.lathe('mbead', [(0, 0.0001), (0.0003, 0.0009), (0.0010, 0.0011), (0.0017, 0.0001)],
                loc=(0, L * 0.55, R + 0.0070), axis='Z', mat='bare', segs=10)
    b.socket('choke', (0, L, 0), slot='choke', tags=['shotgun'])
    b.fx('muzzle', (0, L, 0))


@part(id="shotgun_barrel_14", name="14\" Breacher Barrel", slot="barrel", fits=["shotgun"],
      mods=dict(range=-0.20, spread=0.15, velocity=-0.05, recoil=0.05, loudness=0.10, mobility=0.07, adsTime=-0.06),
      desc="330 mm barrel with a perforated heat shield and a blade front sight. Fast, loud, wide pattern.")
def shotgun_barrel_14(b):
    make_barrel(b, 0.330, 'shield')
    b.sockets[-1]['default'] = 'shotgun_choke_breacher'


@part(id="shotgun_barrel_185", name="18.5\" Bead Barrel", slot="barrel", fits=["shotgun"], mods={},
      desc="445 mm plain barrel with a brass-style bead on a ramp. The balanced default.")
def shotgun_barrel_185(b):
    make_barrel(b, 0.445, 'bead')
    b.sockets[-1]['default'] = 'shotgun_choke_cyl'


@part(id="shotgun_barrel_24_rib", name="24\" Vent-Rib Barrel", slot="barrel", fits=["shotgun"],
      mods=dict(range=0.25, spread=-0.15, velocity=0.05, recoil=-0.04, mobility=-0.08, adsTime=0.08),
      desc="585 mm field barrel with a ventilated sighting rib and twin beads. Tight and reaching, but long.")
def shotgun_barrel_24_rib(b):
    make_barrel(b, 0.585, 'rib')
    b.sockets[-1]['default'] = 'shotgun_choke_ported'


# ============================================================================ chokes
def choke_tail(b):
    """Threaded tail that sits inside the barrel (hidden) so the choke never floats."""
    b.lathe('tail', [(-0.030, 0.0089), (0.0, 0.0091)], mat='metal', segs=20)


@part(id="shotgun_choke_cyl", name="Cylinder Bore Choke", slot="choke", fits=["shotgun"], mods={},
      props=dict(suppressed=False, flash=1.0),
      desc="Near-flush cylinder choke with a knurled rim. Open pattern, no penalties.")
def shotgun_choke_cyl(b):
    choke_tail(b)
    rim = b.lathe('rim', [(0.0, 0.0104), (0.0060, 0.0104), (0.0075, 0.0098), (0.0080, 0.0094)], mat='metal', segs=32)
    b.cut(rim, mslot(b, 'notch', [(0.0050, 0.0016, 0.0020, (0.0104 * math.sin(math.radians(a)), 0.0045,
                                                             0.0104 * math.cos(math.radians(a))), (0, a - 90, 0))
                                  for a in range(0, 360, 30)], segs=4))
    b.cut(rim, b.cyl('bore', 0.0088, 0.03, (0, 0.0, 0), segs=24))
    b.fx('muzzle', (0, 0.0080, 0))


@part(id="shotgun_choke_breacher", name="Breacher Stand-off", slot="choke", fits=["shotgun"],
      mods=dict(spread=0.18, range=-0.12, recoil=-0.03, mobility=-0.01),
      props=dict(suppressed=False, flash=1.2),
      desc="Crenellated stand-off choke with gas vents. Bites into doors; opens the pattern.")
def shotgun_choke_breacher(b):
    choke_tail(b)
    L = 0.050
    body = b.lathe('body', [(0.0, 0.0108), (0.0020, 0.0136), (0.0120, 0.0136), (0.0135, 0.0128), (0.0150, 0.0136),
                            (L - 0.004, 0.0136), (L, 0.0130)], mat='metal', segs=36)
    b.cut(body, mslot(b, 'vents', [(0.018, 0.0050, 0.012, (0.0136 * math.sin(math.radians(a)), 0.0290,
                                                          0.0136 * math.cos(math.radians(a))), (0, a - 90, 0))
                                   for a in range(30, 360, 60)]))
    for a in (0, 60, 120):   # crenellations: separate cuts (the slabs cross on the axis)
        b.cut(body, b.box('tooth%d' % a, (0.0080, 0.0140, 0.0300), (0, L, 0), rot=(0, a, 0), bevel=0))
    b.cut(body, b.cyl('bore', 0.0090, 0.08, (0, L / 2, 0), segs=28))
    b.cut(body, mbox(b, 'flats', [((0.0040, 0.0070, 0.0300), (0.0150 * math.sin(math.radians(a)), 0.0060,
                                                              0.0150 * math.cos(math.radians(a))), (0, a, 0))
                                  for a in (90, 270)], bevel=0))
    b.text('t_br', 'BRK', 0.0024, (0.0, 0.0300, 0.0137), side='top')
    b.fx('muzzle', (0, L, 0))


@part(id="shotgun_choke_ported", name="Extended Ported Choke", slot="choke", fits=["shotgun"],
      mods=dict(spread=-0.25, range=0.20, recoil=-0.10, loudness=0.10, adsTime=0.01),
      props=dict(suppressed=False, flash=1.3),
      desc="Extended full choke with top ports. Tight pattern and less muzzle rise, more blast.")
def shotgun_choke_ported(b):
    choke_tail(b)
    L = 0.056
    pts = [(0.0, 0.0110), (0.0020, 0.0126), (0.0040, 0.0126)]
    y = 0.0045
    while y < 0.0150:
        pts += [(y, 0.0122), (y + 0.0010, 0.0122), (y + 0.0015, 0.0126), (y + 0.0025, 0.0126)]
        y += 0.0025
    pts += [(0.0170, 0.0126), (0.0185, 0.0116), (L - 0.003, 0.0116), (L, 0.0108)]
    body = b.lathe('body', pts, mat='metal', segs=32)
    ports = []
    for k in range(4):
        yy = 0.0240 + k * 0.0080
        for a in (-35, 35):
            ports.append((0.0050, 0.0022, 0.010, (0.0116 * math.sin(math.radians(a)), yy,
                                                  0.0116 * math.cos(math.radians(a))), (0, a - 90, 0)))
    b.cut(body, mslot(b, 'ports', ports, segs=5))
    b.cut(body, b.cyl('bore', 0.0084, 0.08, (0, L / 2, 0), segs=24))
    b.box('band', (0.0012, 0.0020, 0.0012), (0, 0.0175, 0.0124), mat='accent', bevel=0)
    b.fx('muzzle', (0, L, 0))


# ============================================================================ magazine tubes
def tube_to_mag_frame(b):
    """Parts are authored in the gun frame (tube along +Y, origin at the receiver's front face on the tube axis).
    The contract wants magazine bodies to run down -Z from the origin, so rotate everything +Y -> -Z; the
    receiver's magazine socket (rot 90,0,0) turns it back."""
    R = Matrix.Rotation(math.radians(-90), 4, 'X')
    for ob in b.objs:
        ob.matrix_basis = R @ ob.matrix_basis
    for s in b.sockets:
        s['obj'].matrix_basis = R @ s['obj'].matrix_basis
    for f in b.fxs:
        f['obj'].matrix_basis = R @ f['obj'].matrix_basis


def mag_tube(b, n):
    head0 = -0.052                                     # round_0 rim, visible in the loading port
    end = head0 + SHELL_L * n + 0.057                  # tube end (spring + follower room)
    t = b.tube('tube', TUBE_R, 0.0104, end + 0.035, (0, (end - 0.035) / 2, 0), mat='metal', segs=28)
    if n > 4:
        # witness slots on the left of the exposed extension, one per round
        sl = []
        for k in range(5, n):
            sl.append((0.050, 0.0050, 0.008, (-TUBE_R, head0 + SHELL_L * k + 0.035, 0.0)))
        b.cut(t, mslot(b, 'witness', sl))
        b.tube('coupler', 0.0124, 0.0110, 0.0060, (0, LUG_Y + 0.0190, 0), mat='metal', segs=28, bevel=0.0004)
        # barrel clamp (just behind a 14" muzzle, so it always has a barrel to grab)
        yc = 0.299
        b.tube('cl_tube', 0.0152, 0.0116, 0.0140, (0, yc, 0), mat='metal', segs=28, bevel=0.0005)
        b.tube('cl_bbl', 0.0142, 0.0110, 0.0140, (0, yc, -TUBE_Z), mat='metal', segs=28, bevel=0.0005)
        b.box('cl_web', (0.0110, 0.0140, 0.0060), (0, yc, 0.0155), mat='metal', bevel=0.0006)
        b.screw('cl_sc', (0.0055, yc, 0.0155), axis='X', r=0.0021, height=0.0012)
        b.screw('cl_nut', (-0.0055, yc, 0.0155), axis='-X', r=0.0021, height=0.0012, kind='slot')
        for k in range(5, n):
            yy = head0 + SHELL_L * k + 0.035
            b.text('t_n%d' % k, str(k + 1), 0.0030, (-0.0090, yy - 0.031, -0.0072), side='left')
    # end cap: knurled, with a sling swivel stud underneath
    cap = b.lathe('cap', [(0.0, 0.0120), (0.0010, 0.0134), (0.0160, 0.0134), (0.0185, 0.0124), (0.0205, 0.0095),
                          (0.0212, 0.0001)], loc=(0, end, 0), mat='metal', segs=32)
    b.cut(cap, mslot(b, 'cap_kn', [(0.0110, 0.0016, 0.0020, (0.0134 * math.sin(math.radians(a)), end + 0.0085,
                                                              0.0134 * math.cos(math.radians(a))), (0, a - 90, 0))
                                   for a in range(0, 360, 20)], segs=4))
    b.cyl('stud', 0.0030, 0.0060, (0, end + 0.0110, -0.0150), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0062, 0.0042, 0.0030, (0, end + 0.0110, -0.0225), axis='X', mat='bare', segs=20)
    # follower + shells (head rearward)
    b.cyl('follower', 0.0100, 0.0120, (0, head0 + SHELL_L * n + 0.0065, 0), mat='secondary', segs=20)
    for k in range(n):
        shell(b, k, head0 + SHELL_L * k, segs=16 if k == 0 else 10)
    tube_to_mag_frame(b)


@part(id="shotgun_mag_4", name="4-Round Tube", slot="magazine", fits=["shotgun"],
      mods=dict(mobility=0.03, adsTime=-0.02), props=dict(magSize=4, reloadTime=0.5, visibleRounds=4),
      desc="Short factory tube capped at the barrel lug. Light, but few shells.")
def shotgun_mag_4(b):
    mag_tube(b, 4)


@part(id="shotgun_mag_6", name="6-Round Extended Tube", slot="magazine", fits=["shotgun"], mods={},
      props=dict(magSize=6, reloadTime=0.5, visibleRounds=6),
      desc="Extension tube with a barrel clamp and witness slots. Flush with an 18.5\" muzzle.")
def shotgun_mag_6(b):
    mag_tube(b, 6)


@part(id="shotgun_mag_8", name="8-Round Extended Tube", slot="magazine", fits=["shotgun"],
      mods=dict(mobility=-0.05, adsTime=0.04, recoil=-0.02), props=dict(magSize=8, reloadTime=0.5, visibleRounds=8),
      desc="Full-length extension, flush with a 24\" muzzle. Lots of shells, nose-heavy.")
def shotgun_mag_8(b):
    mag_tube(b, 8)


# ============================================================================ forends (pump)
def action_slide(b, L):
    """Action bars + slide sleeve: these move with the forend and run back into the receiver."""
    b.tube('sleeve', 0.0128, 0.0117, L + 0.002, (0, L / 2 - 0.001, TUBE_Z), mat='metal', segs=28)
    for sx in (1, -1):
        b.box('bar%d' % sx, (0.0025, 0.1120, 0.0070), (sx * 0.0105, -0.0460, -0.0215), mat='bare', bevel=0.0004)
    b.box('bar_yoke', (0.0236, 0.0040, 0.0050), (0, -0.0010, -0.0175), mat='metal', bevel=0.0004)


def fe_cut_core(b, body, L, tube_r=0.0130):
    b.cut(body, b.cyl('chan', 0.0165, L + 0.04, (0, L / 2, 0), segs=36))
    b.cut(body, b.cyl('thole', tube_r, L + 0.04, (0, L / 2, TUBE_Z), segs=28))


@part(id="shotgun_fe_classic", name="Ribbed Pump Forend", slot="handguard", fits=["shotgun"], mods={},
      props=dict(pumps=True, travel=TRAVEL),
      desc="Classic polymer slide forend with wrap-around grip ribs and flared hand stops.")
def shotgun_fe_classic(b):
    L = FE_LEN
    s = dict(w=0.0460, h=0.0520, z=-0.0320, rt=0.0060, rb=0.0230)
    fl = dict(w=0.0500, h=0.0580, z=-0.0330, rt=0.0070, rb=0.0250)
    body = b.loft('fe', [dict(s, y=0.0, w=0.0440, h=0.0500), dict(fl, y=0.0060), dict(s, y=0.0200),
                         dict(s, y=L - 0.0200), dict(fl, y=L - 0.0060), dict(s, y=L, w=0.0440, h=0.0500)],
                  mat='secondary', bevel=0.0006, interp=3)
    fe_cut_core(b, body, L)
    y = 0.030
    while y < L - 0.026:
        b.cut(body, b.tube('rib%d' % int(y * 1000), 0.034, 0.0212, 0.0030, (0, y, -0.0340), segs=40))
        y += 0.0105
    action_slide(b, L)
    b.fx('hand_l', (0, round(L / 2, 4), -0.0580))


@part(id="shotgun_fe_mlok", name="M-LOK Pump Forend", slot="handguard", fits=["shotgun"],
      mods=dict(mobility=-0.03, adsTime=0.02, recoil=-0.03, cycleTime=0.03),
      props=dict(pumps=True, travel=TRAVEL),
      desc="Aluminium slide forend with M-LOK slots on three faces for lights and grips. Slightly heavier stroke.")
def shotgun_fe_mlok(b):
    L = FE_LEN
    HW, BOT, TOP = 0.0250, -0.0620, -0.0040
    ZC, H = (TOP + BOT) / 2, TOP - BOT
    m = dict(w=2 * HW, h=H, z=ZC, rt=0.0060, rb=0.0120)
    body = b.loft('fe', [dict(m, y=0.0, w=2 * HW - 0.003, h=H - 0.003), dict(m, y=0.0025), dict(m, y=L - 0.0200),
                         dict(m, y=L - 0.0080, h=H + 0.0060, z=ZC - 0.0030),
                         dict(m, y=L, w=2 * HW - 0.003, h=H + 0.0030, z=ZC - 0.0015)],
                  mat='primary', bevel=0.0007, interp=2)
    fe_cut_core(b, body, L)
    # hollow shell (3 mm walls) so the slots read as real openings onto the slide sleeve
    cav = dict(w=2 * HW - 0.0060, h=(TOP - 0.0155) - (BOT + 0.0030), z=((TOP - 0.0155) + (BOT + 0.0030)) / 2,
               rt=0.0030, rb=0.0090)
    b.cut(body, b.loft('cavity', [dict(cav, y=0.0060), dict(cav, y=L - 0.0060)], interp=0))
    ys = [0.040, 0.085, 0.130]
    slots = []
    for yc in ys:
        slots += [(0.032, 0.0070, 0.010, (HW, yc, ZC)), (0.032, 0.0070, 0.010, (-HW, yc, ZC)),
                  (0.032, 0.0070, 0.010, (0, yc, BOT), (0, 90, 0))]
    b.cut(body, mslot(b, 'mlok', slots))
    vents = []
    for yc in (0.0625, 0.1075):
        vents += [(0.014, 0.0050, 0.010, (sx * 0.0215, yc, BOT + 0.0040), (0, sx * 45, 0)) for sx in (1, -1)]
        vents += [(0.010, 0.0040, 0.010, (sx * 0.0225, yc, TOP - 0.0030), (0, -sx * 45, 0)) for sx in (1, -1)]
    b.cut(body, mslot(b, 'vents', vents))
    b.cut(body, mslot(b, 'top_gr', [(L - 0.040, 0.0014, 0.0016, (sx * HW, L / 2, -0.0110)) for sx in (1, -1)]))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0100, L - 0.0110):
            b.screw('sc%d_%d' % (sx, int(yy * 1000)), (sx * HW, yy, ZC + 0.0080), axis=ax, r=0.0022, height=0.0010)
    b.text('t_fe', 'BRANNOC', 0.0026, (-HW - 0.0001, 0.0625, ZC + 0.0005), side='left')
    action_slide(b, L)
    mid = 0.085
    b.socket('rail_bottom', (0, mid, BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW, mid, ZC), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, ZC), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, mid, BOT))


@part(id="shotgun_fe_vfg", name="Vertical-Grip Forend", slot="handguard", fits=["shotgun"],
      mods=dict(recoil=-0.08, spread=-0.04, mobility=-0.05, adsTime=0.05, cycleTime=-0.08),
      props=dict(pumps=True, travel=TRAVEL),
      desc="Slim forend with an integrated vertical grip. Fastest, most controlled stroke; bulky.")
def shotgun_fe_vfg(b):
    L = 0.150
    s = dict(w=0.0440, h=0.0500, z=-0.0310, rt=0.0060, rb=0.0200)
    body = b.loft('fe', [dict(s, y=0.0, w=0.0420, h=0.0480), dict(s, y=0.0040), dict(s, y=L - 0.0040),
                         dict(s, y=L, w=0.0420, h=0.0480)], mat='secondary', bevel=0.0007, interp=1)
    fe_cut_core(b, body, L)
    for sx in (1, -1):
        for nm, y0, y1 in (('pnl', 0.012, 0.050), ('pnlf', 0.104, 0.138)):
            pnl = b.profile('%s%d' % (nm, sx), rrect(y0, y1, -0.046, -0.018, 0.005), 0.006, loc=(sx * 0.0200, 0, 0),
                            mat='rubber', bevel=0.0004)
            hatch(b, pnl, ((y0 + y1) / 2, -0.032), 0, 0.0040, 3, width=0.0016)
    top = (0.077, -0.050)
    S = [(-0.004, 0.0200, -0.0200, 0.0310, 0.0110, 0.0110),
         (0.010, 0.0170, -0.0175, 0.0290, 0.0110, 0.0110),
         (0.024, 0.0140, -0.0170, 0.0280, 0.0105, 0.0110),
         (0.034, 0.0182, -0.0170, 0.0285, 0.0110, 0.0110),
         (0.046, 0.0140, -0.0172, 0.0288, 0.0105, 0.0110),
         (0.058, 0.0180, -0.0174, 0.0290, 0.0110, 0.0110),
         (0.070, 0.0142, -0.0176, 0.0290, 0.0105, 0.0110),
         (0.082, 0.0176, -0.0178, 0.0288, 0.0110, 0.0110),
         (0.092, 0.0180, -0.0182, 0.0290, 0.0110, 0.0110)]
    raked(b, 'vgrip', top, 0.0, S, interp=2, bevel=0.0)
    raked(b, 'vg_cap', top, 0.0, [(0.090, 0.0190, -0.0192, 0.0310, 0.0120, 0.0120),
                                  (0.0975, 0.0200, -0.0200, 0.0320, 0.0125, 0.0125),
                                  (0.1010, 0.0186, -0.0186, 0.0300, 0.0115, 0.0115)], interp=1, bevel=0.0005)
    b.cut(b.objs[-1], b.cyl('vg_hole', 0.0060, 0.0060, (0, top[0], top[1] - 0.1010), axis='Z', segs=16))
    action_slide(b, L)
    b.fx('hand_l', (0, top[0], top[1] - 0.046))


# ============================================================================ stocks
@part(id="shotgun_stock_pg", name="Fixed Pistol-Grip Stock", slot="stock", fits=["shotgun"], mods={},
      desc="Fixed polymer stock with a pistol grip, thumbhole web, raised cheek riser and rubber pad.")
def shotgun_stock_pg(b):
    stock_collar(b)
    body = side(b, 'stock', [(0.0, 0.0285, 0.0), (-0.0400, 0.0285, 0.010), (-0.1100, 0.0240, 0.040),
                             (-0.3000, 0.0240, 0.004), (-0.3120, 0.0320, 0.004), (-0.3180, 0.0320, 0.002),
                             (-0.3180, -0.1080, 0.002), (-0.3050, -0.1150, 0.006), (-0.2000, -0.0860, 0.030),
                             (-0.1100, -0.0600, 0.020), (-0.0620, -0.0520, 0.008), (-0.0400, -0.0440, 0.004),
                             (0.0, -0.0360, 0.0)],
                0.0340, r=0.003, mat='secondary', round=0.0090, n=4)
    # one big skeleton window: comb strut over a lower strut that runs from the grip to the toe
    b.cut(body, b.profile('win', fillet([(-0.0680, -0.0040, 0.010), (-0.2700, -0.0040, 0.012),
                                         (-0.2700, -0.0860, 0.012), (-0.1100, -0.0430, 0.030),
                                         (-0.0720, -0.0370, 0.010)], 0.006), 0.06))
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.2600, -0.0900, 0.0030, 0.0180, 0.0050), 0.010,
                              loc=(sx * (0.0170 + 0.005 - 0.0008), 0, 0)))
        b.cut(body, b.profile('pnlb%d' % sx, rrect(-0.3040, -0.2820, -0.0900, 0.0150, 0.0060), 0.010,
                              loc=(sx * (0.0170 + 0.005 - 0.0008), 0, 0)))
        for (yy, zz) in ((-0.2580, 0.0105), (-0.0920, 0.0105)):
            b.screw('psc%d_%d' % (sx, int(-yy * 1000)), (sx * 0.0162, yy, zz), axis='X' if sx > 0 else '-X',
                    r=0.0020, height=0.0008, kind='torx')
    # adjustable cheek riser on two posts
    b.loft('riser', [dict(y=-0.2920, w=0.0280, h=0.0100, z=0.0330, r=0.0045),
                     dict(y=-0.2800, w=0.0340, h=0.0150, z=0.0335, rt=0.0070, rb=0.0035),
                     dict(y=-0.1500, w=0.0340, h=0.0140, z=0.0330, rt=0.0070, rb=0.0035),
                     dict(y=-0.1150, w=0.0220, h=0.0060, z=0.0290, r=0.0025)], mat='secondary', bevel=0.0007)
    b.lathe('knob', [(0, 0.0048), (0.0010, 0.0060), (0.0080, 0.0060), (0.0090, 0.0050), (0.0100, 0.0030)],
            loc=(0.0175, -0.2150, 0.0120), axis='X', mat='metal', segs=20)
    # rubber butt pad with grooves
    pad = side(b, 'pad', [(-0.3170, 0.0350), (-0.3330, 0.0365, 0.006), (-0.3350, -0.1110, 0.006),
                          (-0.3220, -0.1180, 0.004), (-0.3170, -0.1110)], 0.0400, r=0.003, mat='rubber', round=0.0060)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, -0.3350, 0.0260 - i * 0.0110)) for i in range(13)]))
    # sling: QD cups and a rear slot
    for sx in (1, -1):
        b.cyl('qd%d' % sx, 0.0060, 0.0030, (sx * 0.0172, -0.2950, -0.0950), axis='X', mat='metal', segs=20, bevel=0.0004)
        b.cyl('qdi%d' % sx, 0.0029, 0.0034, (sx * 0.0175, -0.2950, -0.0950), axis='X', mat='secondary', segs=12)
    b.text('t_st', 'BRANNOC', 0.0040, (-0.0163, -0.1750, 0.0105), side='left')
    pistol_grip(b, GRIP_TOP)


@part(id="shotgun_stock_straight", name="Classic Field Stock", slot="stock", fits=["shotgun"],
      mods=dict(recoil=-0.06, spread=-0.04, adsTime=0.06, mobility=-0.04, cycleTime=-0.03),
      desc="Straight-grip field stock with a checkered wrist and a thick recoil pad. Smooth, slower to shoulder.")
def shotgun_stock_straight(b):
    stock_collar(b, 0.006)
    S = [(0.0, 0.0285, -0.0360, 0.0336, 0.0074, 0.0050),
         (-0.0300, 0.0215, -0.0400, 0.0320, 0.0120, 0.0110),
         (-0.0650, 0.0090, -0.0480, 0.0305, 0.0140, 0.0140),
         (-0.1050, 0.0140, -0.0600, 0.0330, 0.0150, 0.0150),
         (-0.1800, 0.0110, -0.0870, 0.0380, 0.0160, 0.0170),
         (-0.2600, 0.0070, -0.1120, 0.0410, 0.0170, 0.0170),
         (-0.3220, 0.0040, -0.1320, 0.0420, 0.0170, 0.0160),
         (-0.3260, 0.0030, -0.1320, 0.0400, 0.0150, 0.0140)]
    secs = [dict(y=y, w=w, h=t - bt, z=(t + bt) / 2, rt=rt, rb=rb) for (y, t, bt, w, rt, rb) in S]
    secs.reverse()
    b.loft('stock', secs, mat='secondary', bevel=0.0, interp=3, segs=6)
    # checkered panels at the wrist
    for sx in (1, -1):
        pts = [(-0.0200, 0.0120), (-0.0750, 0.0010), (-0.0820, -0.0300), (-0.0300, -0.0290)]
        pnl = b.profile('chk%d' % sx, fillet(pts, 0.006), 0.0040, loc=(sx * 0.0148, 0, 0), mat='secondary',
                        round=0.0012, bevel=0.0)
        hatch(b, pnl, (-0.050, -0.010), 30, 0.0021, 18, width=0.0008)
        hatch(b, pnl, (-0.050, -0.010), -30, 0.0021, 18, width=0.0008)
    pad = b.loft('pad', [dict(y=-0.3500, w=0.0380, h=0.1300, z=-0.0640, r=0.0130),
                         dict(y=-0.3450, w=0.0410, h=0.1360, z=-0.0640, r=0.0150),
                         dict(y=-0.3240, w=0.0400, h=0.1340, z=-0.0640, r=0.0145)], mat='rubber', bevel=0.0, interp=1)
    b.cut(pad, mslot(b, 'pad_vents', [(0.0120, 0.0045, 0.06, (0, -0.3360, -0.0640 + k * 0.0150), (0, 0, 90))
                                      for k in range(-3, 4)]))
    b.loft('spacer', [dict(y=-0.3250, w=0.0405, h=0.1350, z=-0.0640, r=0.0148),
                      dict(y=-0.3230, w=0.0405, h=0.1350, z=-0.0640, r=0.0148)], mat='bare', bevel=0.0, interp=0)
    b.cyl('stud', 0.0028, 0.0070, (0, -0.2700, -0.1150), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0070, 0.0048, 0.0030, (0, -0.2700, -0.1240), axis='X', mat='bare', segs=20)
    b.fx('hand_r', (0, -0.0560, -0.0180), rot=(-65, 0, 0))


@part(id="shotgun_stock_folding", name="Side-Folding Wire Stock", slot="stock", fits=["shotgun"],
      mods=dict(recoil=0.10, spread=0.05, mobility=0.06, adsTime=-0.06),
      desc="Steel wire stock on a right-side hinge, behind a polymer pistol-grip module. Shown deployed.")
def shotgun_stock_folding(b):
    house = b.loft('house', [dict(y=0.0, w=0.0326, h=0.0646, z=-0.0035, rt=0.0068, rb=0.0040),
                             dict(y=-0.0020, w=0.0340, h=0.0660, z=-0.0035, rt=0.0074, rb=0.0045),
                             dict(y=-0.0380, w=0.0340, h=0.0640, z=-0.0045, rt=0.0074, rb=0.0045),
                             dict(y=-0.0500, w=0.0320, h=0.0560, z=-0.0055, rt=0.0060, rb=0.0040)][::-1],
                    mat='secondary', bevel=0.0007, interp=1)
    for sx in (1, -1):
        b.cut(house, b.profile('hp%d' % sx, rrect(-0.0400, -0.0080, -0.0200, 0.0180, 0.0040), 0.010,
                               loc=(sx * 0.0215, 0, 0)))
    # hinge block + knuckles (right side) and latch button (left)
    b.loft('hblock', [dict(y=-0.0480, w=0.0360, h=0.0520, z=-0.0050, r=0.0050),
                      dict(y=-0.0600, w=0.0360, h=0.0520, z=-0.0050, r=0.0050)][::-1], mat='metal', bevel=0.0006,
           interp=0)
    for z in (0.0110, -0.0210):
        b.cyl('knuckle%d' % int(z * 1e4), 0.0055, 0.0120, (0.0170, -0.0600, z), axis='Z', mat='metal', segs=20,
              bevel=0.0005)
    b.cyl('hpin', 0.0022, 0.0480, (0.0170, -0.0600, -0.0050), axis='Z', mat='bare', segs=12)
    b.cyl('latch', 0.0045, 0.0040, (-0.0195, -0.0540, -0.0050), axis='X', mat='bare', segs=16, bevel=0.0005)
    # wire frame (doubled rods), yoke and butt
    BY = -0.2800
    for sx in (1, -1):
        x = sx * 0.0120
        rod(b, 'rt%d' % sx, (x, -0.0590, 0.0140), (x, BY, 0.0200), 0.0042)
        rod(b, 'rb%d' % sx, (x, -0.0590, -0.0240), (x, BY, -0.0880), 0.0042)
        rod(b, 'rs%d' % sx, (x, BY + 0.0040, 0.0200), (x, BY + 0.0040, -0.0880), 0.0042)
    b.box('yoke', (0.0300, 0.0080, 0.0500), (0, -0.0630, -0.0050), mat='metal', bevel=0.0008)
    b.cyl('cross', 0.0036, 0.0280, (0, -0.1700, -0.0560 + 0.0), axis='X', mat='bare', segs=12)
    b.cyl('cross_t', 0.0036, 0.0280, (0, BY + 0.0040, 0.0200), axis='X', mat='bare', segs=12)
    b.cyl('cross_b', 0.0036, 0.0280, (0, BY + 0.0040, -0.0880), axis='X', mat='bare', segs=12)
    b.loft('cheek', [dict(y=BY + 0.0100, w=0.0280, h=0.0080, z=0.0230, r=0.0035),
                     dict(y=-0.1600, w=0.0280, h=0.0080, z=0.0180, r=0.0035),
                     dict(y=-0.1300, w=0.0180, h=0.0050, z=0.0170, r=0.0022)][::-1], mat='rubber', bevel=0.0, interp=1)
    pad = side(b, 'pad', [(BY - 0.0010, 0.0310), (BY - 0.0150, 0.0330, 0.006), (BY - 0.0170, -0.0990, 0.006),
                          (BY - 0.0040, -0.1030, 0.004), (BY - 0.0010, -0.0960)], 0.0400, r=0.003, mat='rubber',
               round=0.0060)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0028, 0.0016), (0, BY - 0.0170, 0.0220 - i * 0.0110)) for i in range(12)]))
    b.box('pad_plate', (0.0300, 0.0040, 0.1240), (0, BY - 0.0005, -0.0340), mat='metal', bevel=0.0008)
    pistol_grip(b, GRIP_TOP)


@part(id="shotgun_stock_pgo", name="Pistol-Grip End Cap", slot="stock", fits=["shotgun"],
      mods=dict(recoil=0.35, spread=0.25, mobility=0.12, adsTime=-0.15, cycleTime=0.06),
      desc="Stockless: a rounded end cap with a pistol grip and sling loop. Compact and brutal to shoot.")
def shotgun_stock_pgo(b):
    cap = b.loft('cap', [dict(y=0.0, w=0.0326, h=0.0646, z=-0.0035, rt=0.0068, rb=0.0040),
                         dict(y=-0.0020, w=0.0340, h=0.0660, z=-0.0035, rt=0.0074, rb=0.0045),
                         dict(y=-0.0160, w=0.0340, h=0.0650, z=-0.0040, rt=0.0090, rb=0.0050),
                         dict(y=-0.0300, w=0.0300, h=0.0560, z=-0.0060, rt=0.0120, rb=0.0060),
                         dict(y=-0.0370, w=0.0200, h=0.0380, z=-0.0080, rt=0.0090, rb=0.0060)][::-1],
                  mat='secondary', bevel=0.0006, interp=2)
    side(b, 'tang', [(-0.0120, -0.0260), (-0.0360, -0.0240, 0.006), (-0.0470, -0.0320, 0.005), (-0.0460, -0.0380, 0.003),
                     (-0.0300, -0.0400), (-0.0120, -0.0400)], 0.0280, r=0.003, mat='secondary', round=0.0055)
    b.cut(cap, mslot(b, 'sling', [(0.0160, 0.0050, 0.06, (0, -0.0260, 0.0100), (90, 0, 0))]))
    for sx in (1, -1):
        b.cyl('qd%d' % sx, 0.0058, 0.0030, (sx * 0.0165, -0.0120, -0.0060), axis='X', mat='metal', segs=20, bevel=0.0004)
        b.cyl('qdi%d' % sx, 0.0028, 0.0034, (sx * 0.0168, -0.0120, -0.0060), axis='X', mat='secondary', segs=12)
    b.tube('loop', 0.0072, 0.0046, 0.0050, (0, -0.0385, -0.0090), axis='X', mat='bare', segs=20)
    pistol_grip(b, GRIP_TOP)


# ============================================================================ second receiver: gas-operated self-loader
@part(id="shotgun_receiver_gas", name="Brannoc AX-12 Gas Receiver", slot="receiver",
      base={"damage": 12, "fireRate": 260, "recoil": 3.7, "spread": 3.6, "adsTime": 0.28, "mobility": 0.88,
            "range": 14, "velocity": 385, "loudness": 1.3, "modes": ["semi"], "caliber": "12ga 70mm",
            "class": "shotgun", "pellets": 8, "feed": "tube", "adsSpread": 0.7},
      props=dict(platform="SHOTGUN", boltTravel=0.045),
      desc="Gas-operated self-loading 12-gauge receiver: swelled alloy upper on a polymer trigger pack, a short optic "
           "rail between two ramps and a reciprocating charging handle.")
def shotgun_receiver_gas(b):
    XS = RX_W / 2
    HT = 0.0268                                # sight hump behind the rail (level with the rail top)
    GB = -0.0560                               # underside of the gas housing at the front
    # side silhouette: humped, sloped back; relieved belly over the loading port; deep gas housing at the front
    body = side(b, 'body', [(0.0, RX_TOP, 0.0), (-0.1660, RX_TOP, 0.0020), (-0.1710, HT, 0.0030), (-0.1930, HT, 0.0070),
                            (-0.2150, RX_TOP + 0.0002, 0.0030), (-0.2150, RX_BOT, 0.0030), (-0.1280, RX_BOT, 0.0020),
                            (-0.1200, -0.0430, 0.0040), (-0.0470, -0.0430, 0.0040), (-0.0380, GB, 0.0050), (0.0, GB, 0.0)],
                RX_W, r=0.002, mat='primary', round=0.0045, n=3)
    b.cut(body, b.box('notch', (0.0050, 0.040, 0.0080), (0, -0.1820, HT + 0.0010), bevel=0))
    # ejection port: machined surround, then the port pocket (right side)
    b.cut(body, b.profile('port_sur', rrect(-0.1040, -0.0310, -0.0135, 0.0150, 0.0040), 0.010,
                          loc=(XS + 0.005 - 0.0012, 0, 0)))
    b.cut(body, b.profile('port_cut', rrect(-0.1000, -0.0350, -0.0100, 0.0120, 0.0025), 0.030, loc=(0.019, 0, 0)))
    # loading port underneath (pocket with a chamfered mouth)
    b.cut(body, b.stadium('lport', 0.0700, 0.0235, 0.060, loc=(0, -0.0840, -0.0485), long='Y', deep='Z'))
    b.cut(body, b.stadium('lport_ch', 0.0740, 0.0275, 0.004, loc=(0, -0.0840, -0.0430), long='Y', deep='Z'))
    # raked lightening cuts behind the port (both sides), marking panel on the left, belt line under the port
    b.cut(body, mslot(b, 'speed', [(0.0270, 0.0056, 0.0050, (sx * XS, yy, 0.0005), (55, 0, 0))
                                   for sx in (1, -1) for yy in (-0.1800, -0.1620, -0.1440, -0.1260)]))
    b.cut(body, b.profile('pnl_l', rrect(-0.1120, -0.0340, -0.0300, -0.0050, 0.0040), 0.010,
                          loc=(-(XS + 0.005 - 0.0008), 0, 0)))
    # gas-piston housing: a proud steel block low at the front, drilled vents, a gas plug under the magazine tube
    gb = side(b, 'gas_blk', [(-0.0440, -0.0260, 0.0050), (-0.0020, -0.0260, 0.0020), (-0.0020, GB - 0.0015, 0.0040),
                             (-0.0360, GB - 0.0015, 0.0060), (-0.0460, -0.0440, 0.0030)], RX_W + 0.0040, mat='metal', round=0.0028)
    b.cut(gb, mslot(b, 'gas_v', [(0.0040, 0.0040, 0.0080, (sx * (XS + 0.0020), yy, -0.0495)) for sx in (1, -1)
                                 for yy in (-0.0300, -0.0210, -0.0120)]))
    for sx in (1, -1):
        b.screw('gb_sc%d' % sx, (sx * (XS + 0.0019), -0.0360, -0.0330), axis='X' if sx > 0 else '-X', r=0.0020,
                height=0.0008, kind='hex')
    b.cyl('gas_plug', 0.0050, 0.0100, (0, 0.0030, -0.0505), mat='metal', segs=20, bevel=0.0006)
    b.cyl('gas_nut', 0.0036, 0.0030, (0, 0.0090, -0.0505), mat='bare', segs=6, bevel=0.0003)
    # front: barrel-ring face and mag-tube ring
    b.tube('mag_ring', 0.0140, 0.0116, 0.0015, (0, 0.00075, TUBE_Z), mat='metal', segs=28)
    b.lathe('bbl_ring', [(0.0, 0.0158), (0.0010, 0.0162), (0.0015, 0.0150)], loc=(0, 0.0, 0), mat='metal', segs=32)
    # short optic rail between two faired ramps
    b.rail('rail', 0.120, (0, -0.165, RX_TOP))
    side(b, 'ramp_f', [(-0.0455, RX_TOP - 0.0010, 0.0), (-0.0455, 0.0228, 0.0015), (-0.0370, 0.0228, 0.0040),
                       (-0.0130, RX_TOP + 0.0006, 0.0010), (-0.0130, RX_TOP - 0.0010, 0.0)], 0.0190, r=0.001,
         mat='primary', round=0.0025)
    b.screw('ramp_sc_f', (0, -0.0410, 0.0227), axis='Z', r=0.0019, height=0.0006, kind='hex')
    mbox(b, 'hump_dots', [((0.0014, 0.0008, 0.0014), (sx * 0.0045, -0.1932, HT - 0.0020), (-24, 0, 0)) for sx in (1, -1)],
         mat='accent', bevel=0)
    # interior wall seen through the open port, then the bolt with its charging handle (animated)
    b.box('port_wall', (0.0008, 0.064, 0.021), (0.0044, -0.0675, 0.0010), mat='metal', bevel=0.0)
    bolt = b.box('bolt', (0.0120, 0.0700, 0.0200), (0.0035, -0.0640, 0.0010), mat='bare', bevel=0.0010, node='anim_bolt')
    b.cut(bolt, mslot(b, 'bolt_gr', [(0.0300, 0.0026, 0.0030, (0.0095, -0.0790, 0.0065)),
                                     (0.0300, 0.0026, 0.0030, (0.0095, -0.0790, -0.0045))]))
    b.box('extractor', (0.0016, 0.0120, 0.0036), (0.0098, -0.0360, 0.0065), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ext_pin', 0.0011, 0.0022, (0.0100, -0.0405, 0.0065), axis='X', mat='bare', segs=8, node='anim_bolt')
    b.cyl('bolt_head', 0.0085, 0.0080, (0.0010, -0.0310, 0.0010), mat='bare', segs=24, bevel=0.0005, node='anim_bolt')
    b.cyl('ch_stem', 0.0030, 0.0160, (0.0165, -0.0480, 0.0000), axis='X', mat='bare', segs=14, bevel=0.0004, node='anim_bolt')
    b.lathe('ch_knob', [(0.0, 0.0034), (0.0010, 0.0050), (0.0030, 0.0054), (0.0035, 0.0047), (0.0045, 0.0047),
                        (0.0050, 0.0055), (0.0070, 0.0056), (0.0075, 0.0049), (0.0085, 0.0049), (0.0090, 0.0056),
                        (0.0115, 0.0054), (0.0130, 0.0036)], loc=(0.0220, -0.0480, 0.0000), axis='X', mat='metal', segs=18,
            node='anim_bolt')
    # shell lifter + shell latches inside the loading port
    lift = b.box('lifter', (0.0200, 0.0700, 0.0016), (0, -0.0870, -0.0193), mat='metal', bevel=0.0003)
    b.cut(lift, b.stadium('lift_sl', 0.040, 0.0070, 0.01, loc=(0, -0.0950, -0.0193), long='Y', deep='Z'))
    mbox(b, 'latches', [((0.0020, 0.0090, 0.0050), (sx * 0.0108, -0.0420, -0.0230)) for sx in (1, -1)], mat='bare')
    # bolt release button (right, under the port)
    brel = b.stadium('bolt_rel', 0.0170, 0.0085, 0.0030, loc=(XS + 0.0008, -0.0660, -0.0255), long='Y', deep='X',
                     mat='metal', bevel=0.0005)
    b.cut(brel, mbox(b, 'brel_gr', [((0.0020, 0.0009, 0.02), (XS + 0.0023, -0.0660 + k * 0.0026, -0.0255)) for k in (-2, -1, 0, 1, 2)],
                     bevel=0))
    # polymer trigger pack: proud lower housing with a raked front, angular guard, flat trigger
    side(b, 'lower', [(-0.2150, -0.0215, 0.0), (-0.1600, -0.0215, 0.0050), (-0.1290, -0.0470, 0.0040),
                      (-0.1340, -0.0565, 0.0040), (-0.2020, -0.0565, 0.0060), (-0.2150, -0.0485, 0.0)],
         2 * XS + 0.0020, mat='secondary', round=0.0030)
    guard = side(b, 'guard', [(-0.1330, -0.0520, 0.0), (-0.2100, -0.0520, 0.0), (-0.2100, -0.0640, 0.004),
                              (-0.2010, -0.0730, 0.005), (-0.1930, -0.0850, 0.008), (-0.1440, -0.0850, 0.010),
                              (-0.1330, -0.0700, 0.006)], 0.0150, mat='secondary', round=0.0030)
    b.cut(guard, b.profile('guard_in', fillet([(-0.1950, -0.0585), (-0.1410, -0.0585), (-0.1470, -0.0805),
                                                (-0.1870, -0.0805)], 0.0060), 0.04))
    side(b, 'trigger', [(-0.1670, -0.0540), (-0.1684, -0.0640), (-0.1668, -0.0725), (-0.1640, -0.0765, 0.0008),
                        (-0.1690, -0.0778, 0.0008), (-0.1742, -0.0730), (-0.1756, -0.0640), (-0.1746, -0.0540)], 0.0080, r=0.0012, mat='metal', round=0.0013, n=2)
    # ambidextrous rotary safety on the trigger pack
    b.cyl('saf_axle', 0.0038, 2 * XS + 0.0050, (0, -0.2000, -0.0310), axis='X', mat='metal', segs=20, bevel=0.0005)
    mbox(b, 'saf_lev', [((0.0022, 0.0170, 0.0052), (sx * (XS + 0.0030), -0.1925, -0.0310)) for sx in (1, -1)],
         mat='metal', bevel=0.0008)
    b.text('t_s', 'S', 0.0024, (-(XS + 0.0010), -0.1790, -0.0290), side='left')
    b.text('t_f', 'F', 0.0024, (-(XS + 0.0010), -0.1810, -0.0385), side='left', mat='accent')
    # trigger-pack pins
    PINS = [(-0.1500, -0.0405), (-0.2060, -0.0440)]
    mcyl(b, 'pins', [(0.0023, 2 * XS + 0.0030, (0, y, z)) for (y, z) in PINS], mat='bare', segs=14)
    # QD sling cup at the rear (left)
    b.cyl('qd', 0.0060, 0.0030, (-RX_W / 2, -0.2040, -0.0080), axis='X', mat='metal', segs=20, bevel=0.0004)
    b.cyl('qd_in', 0.0029, 0.0034, (-RX_W / 2 - 0.0003, -0.2040, -0.0080), axis='X', mat='secondary', segs=12)
    # markings
    b.text('t_model', 'BRANNOC AX-12', 0.0034, (-XS + 0.0007, -0.0730, -0.0135), side='left')
    b.text('t_cal', '12 GA 70 mm  GAS SEMI', 0.0021, (-XS + 0.0007, -0.0730, -0.0230), side='left')
    b.text('t_r', 'AX-12', 0.0040, (XS + 0.0010, -0.1770, -0.0400), side='right')
    b.text('t_serial', 'AX-06158', 0.0022, (XS, -0.0830, -0.0340), side='right')
    # ---------------------------------------------------------------- sockets / fx (identical to shotgun_receiver)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['shotgun'], default='shotgun_barrel_185')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', tags=['shotgun'], rot=(90, 0, 0), default='shotgun_mag_6')
    b.socket('handguard', (0, FE_Y, 0), slot='handguard', tags=['shotgun'], default='shotgun_fe_classic', label='Forend')
    b.socket('stock', (0, -RX_LEN, STOCK_Z), slot='stock', tags=['shotgun'], default='shotgun_stock_pg')
    b.socket('optic', (0, -0.1050, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.0170, -0.0675, 0.0010))
    b.fx('sight', (0, -0.1050, RAIL_TOP))
