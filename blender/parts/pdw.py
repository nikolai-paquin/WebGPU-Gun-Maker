"""PDW platform (group `pdw`): the Varga K5 "Wasp", a compact machine pistol in 5.1x27 mm (fictional).

Magazine in the pistol grip, telescoped bolt, very high rate of fire, full-length top rail.

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    upper   y [-0.270, 0]      z [-0.014, 0.0265], 36 mm wide, rail top surface z = 0.036
    lower   y [-0.266, -0.004] z [-0.032, -0.011], 34 mm wide; forend y [-0.100, -0.010] down to z = -0.050
    grip    integral, raked back 9 deg about the magazine axis; feed-lip point (y, z) = (-0.168, -0.012),
            grip base 124.5 mm down the axis.  Magazine socket carries the same rake.
    guard   y [-0.151, -0.092], bottom z = -0.064
    stock   socket (0, -0.270, 0) on the steel end plate
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

RAKE = 9.0
_R = math.radians(RAKE)
DIR = (-math.sin(_R), -math.cos(_R))        # (y, z) down the grip / magazine axis
NRM = (math.cos(_R), -math.sin(_R))         # (y, z) forward, perpendicular to that axis
MAGP = (-0.168, -0.012)                     # magazine feed-lip point (y, z)
GRIP_ROT = (-(90.0 + RAKE), 0, 0)           # turns a loft's +Y onto the grip axis (section z = forward)
GRIP_BOT = 0.1245
BODY_L = 0.270
RAIL_TOP = 0.036

MAG_W = 0.0200
MAG_D = 0.0410


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def G3(t, s, x=0.0):
    """Point on the grip: t down the axis from the feed lips, s forward of the axis."""
    return (x, MAGP[0] + t * DIR[0] + s * NRM[0], MAGP[1] + t * DIR[1] + s * NRM[1])


def gsec(t, f, r, w, rf, rr):
    return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rb=rr)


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


def _prof_cut(b, target, pts, width, x=0.0, r=0.003):
    return b.cut(target, b.profile('pc', _fillet(pts, r), width, loc=(x, 0, 0), bevel=0))


# 5.1x27 bottleneck cartridge, centred lengthwise, bullet toward +Y
_CASE = [(-0.0180, 0.0038), (-0.0170, 0.0038), (-0.0166, 0.0032), (-0.0160, 0.0032), (-0.0156, 0.0039),
         (0.0020, 0.0038), (0.0050, 0.0030), (0.0085, 0.0030)]
_BULLET = [(0.0080, 0.0027), (0.0110, 0.0027), (0.0140, 0.0022), (0.0165, 0.0013), (0.0180, 0.0003)]


def _round(b, i, loc):
    nm = 'round_%d' % i
    b.lathe(nm + '_case', _CASE, loc=loc, mat='brass', segs=12, node=nm)
    b.lathe(nm + '_bullet', _BULLET, loc=loc, mat='copper', segs=12, node=nm)


# grip section keys: (t, front s, rear s, width, front radius, rear radius)
GRIP_KEYS = [
    (0.010, 0.0268, -0.0285, 0.0300, 0.006, 0.010),
    (0.030, 0.0262, -0.0282, 0.0308, 0.008, 0.012),
    (0.055, 0.0268, -0.0305, 0.0330, 0.009, 0.014),
    (0.085, 0.0266, -0.0302, 0.0324, 0.009, 0.014),
    (0.108, 0.0270, -0.0292, 0.0318, 0.009, 0.012),
    (0.118, 0.0274, -0.0294, 0.0322, 0.008, 0.011),
]
LIP_F, LIP_R, LIP_W = 0.0290, -0.0305, 0.0346       # flared magwell lip at the grip base


# ---------------------------------------------------------------------------- receiver
@part(id="pdw_receiver", name="Varga K5 Wasp Receiver", slot="receiver",
      base={"class": "smg", "action": "auto", "damage": 22, "fireRate": 1100, "recoil": 0.9, "spread": 1.9,
            "adsTime": 0.16, "mobility": 1.08, "range": 22, "velocity": 370, "loudness": 1.0,
            "modes": ["auto", "semi"], "caliber": "5.1x27"},
      props=dict(platform="PDW", boltTravel=0.038),
      desc="Machine-pistol body with the magazine in a raked integral grip, a telescoped bolt cycling at "
           "1100 rpm, a full-length top rail and an accessory slot under the forend.")
def pdw_receiver(b):
    # ================= upper
    U = dict(r=0.002, rt=0.0075)
    up = b.loft('upper', [S(-0.2695, 0.0335, 0.0375, z=0.0060, **U), S(-0.2650, 0.0360, 0.0405, z=0.00625, **U),
                          S(-0.2600, 0.0360, 0.0405, z=0.00625, **U), S(-0.0260, 0.0360, 0.0405, z=0.00625, **U),
                          S(-0.0215, 0.0360, 0.0405, z=0.00625, **U)], bevel=0.0008, segs=4, interp=1)
    # tapered snout around the barrel seat
    b.loft('nose', [S(-0.0230, 0.0352, 0.0395, 0.003, 0.0060, rt=0.0075), S(-0.0170, 0.0344, 0.0372, 0.004, 0.0048, rt=0.008),
                    S(-0.0060, 0.0312, 0.0318, 0.006, 0.0012, rt=0.009), S(0.0, 0.0300, 0.0300, 0.007, 0.0, rt=0.009)],
           bevel=0.0008, segs=4, interp=2)
    col = b.loft('collar', [S(-0.0290, 0.0362, 0.0408, 0.003, 0.0062, rt=0.008),
                            S(-0.0270, 0.0376, 0.0416, 0.004, 0.0060, rt=0.0085),
                            S(-0.0205, 0.0376, 0.0416, 0.004, 0.0060, rt=0.0085),
                            S(-0.0185, 0.0362, 0.0400, 0.004, 0.0058, rt=0.0085)], bevel=0.0006, segs=4, interp=0)
    _cyls(b, 'col_bolts', [(0.0023, 0.0016, (s * 0.0190, -0.0238, z)) for s in (1, -1) for z in (0.0050, -0.0075)],
          mat='metal', segs=6, bevel=0.0003)
    b.loft('end_plate', [S(-0.2700, 0.0350, 0.0585, 0.006, -0.0028), S(-0.2685, 0.0366, 0.0602, 0.006, -0.0028),
                         S(-0.2640, 0.0366, 0.0602, 0.006, -0.0028)], mat='metal', bevel=0.0007, segs=4, interp=1)

    # ejection port (right) directly above the magazine: stepped surround + port
    b.cut(up, b.profile('port_sur', _fillet([(-0.1750, -0.0050), (-0.1190, -0.0050), (-0.1190, 0.0160),
                                              (-0.1750, 0.0160)], 0.0035, 2), 0.004, loc=(0.0195, 0, 0), bevel=0))
    b.cut(up, b.profile('port', _fillet([(-0.1710, -0.0020), (-0.1230, -0.0020), (-0.1230, 0.0130),
                                          (-0.1710, 0.0130)], 0.0025, 2), 0.016, loc=(0.0185, 0, 0), bevel=0))
    b.loft('deflector', [S(-0.1900, 0.002, 0.014, 0.0008, 0.0055, x=0.0182), S(-0.1825, 0.0055, 0.0175, 0.0018, 0.0055, x=0.0195),
                         S(-0.1770, 0.0055, 0.0175, 0.0018, 0.0055, x=0.0195)], bevel=0.0005, segs=3, interp=1)
    # charging-handle slot (left)
    b.cut(up, _slots(b, 'ch_slot', [(0.068, 0.0052, 0.010, (-0.0180, -0.1400, 0.0085), 'Y', 'X')]))
    # recessed side panels: rear (markings) and front (vent slashes)
    rear_p = [(-0.2580, -0.0085), (-0.1880, -0.0085), (-0.1820, 0.0150), (-0.2580, 0.0150)]
    front_p = [(-0.1040, -0.0085), (-0.0330, -0.0085), (-0.0330, 0.0150), (-0.1120, 0.0150)]
    for s in (1, -1):
        for pp in (rear_p, front_p):
            b.cut(up, b.profile('panel', _fillet(pp, 0.0028, 2), 0.003, loc=(s * 0.0188, 0, 0), bevel=0))
    b.cut(up, _slots(b, 'vents', [(0.0150, 0.0034, 0.008, (s * 0.0180, -0.0430 - i * 0.0115, 0.0033), 'Z', 'X', (-28, 0, 0))
                                  for s in (1, -1) for i in range(5)], segs=3))
    # dark liner behind the vents
    b.box('vent_liner', (0.0290, 0.066, 0.016), (0, -0.066, 0.0033), mat='metal', bevel=0)
    b.rail('top_rail', 0.240, (0, -0.2660, 0.0265))

    # status strip (left rear panel) and QD socket
    b.box('led_bezel', (0.0012, 0.0200, 0.0044), (-0.0176, -0.2080, 0.0112), mat='metal', bevel=0.0004)
    b.box('led', (0.0010, 0.0170, 0.0020), (-0.0181, -0.2080, 0.0112), mat='emit', bevel=0)
    qd = b.cyl('qd_boss', 0.0066, 0.0036, (-0.0178, -0.2330, -0.0010), axis='X', mat='primary', segs=14, bevel=0.0008)
    b.cut(qd, b.cyl('qd_hole', 0.0041, 0.008, (-0.0200, -0.2330, -0.0010), axis='X', segs=16))
    b.cyl('qd_pin', 0.0014, 0.004, (-0.0180, -0.2330, -0.0010), axis='X', mat='bare', segs=10, bevel=0)
    b.screw('ps_r', (0.0173, -0.1940, -0.0040), axis='X', r=0.0021, kind='torx')

    # bolt in the port + left charging handle (all reciprocate)
    bolt = b.loft('bolt', [S(-0.1705, 0.0085, 0.0138, 0.0015, 0.0055, x=0.0105),
                           S(-0.1235, 0.0085, 0.0138, 0.0015, 0.0055, x=0.0105)],
                  mat='bare', bevel=0.0, node='anim_bolt', segs=3, interp=0)
    b.cut(bolt, _boxes(b, 'bolt_serr', [((0.002, 0.0011, 0.0095), (0.0148, -0.1560 - i * 0.0026, 0.0055))
                                         for i in range(6)]))
    b.box('extractor', (0.0018, 0.012, 0.003), (0.0147, -0.1310, 0.0095), mat='metal', bevel=0.0004,
          node='anim_bolt')
    b.box('ch_arm', (0.0070, 0.010, 0.0042), (-0.0192, -0.1140, 0.0085), mat='metal', bevel=0.0006, node='anim_bolt')
    knob = b.profile('ch_knob', _fillet([(-0.1230, 0.0020), (-0.1075, 0.0020), (-0.1050, 0.0085),
                                         (-0.1075, 0.0150), (-0.1230, 0.0150)], [0.003, 0.002, 0.003, 0.002, 0.003], 2),
                     0.0085, loc=(-0.0262, 0, 0), mat='metal', round=0.0025, bevel=0.0, node='anim_bolt')
    b.cut(knob, _boxes(b, 'ch_grip', [((0.004, 0.0012, 0.015), (-0.0306, -0.1200 + i * 0.0030, 0.0085))
                                      for i in range(4)]))

    # ================= lower (pillowed) with the deep forend
    lo_pts = [(-0.016, -0.011), (-0.266, -0.011), (-0.266, -0.026), (-0.259, -0.032), (-0.104, -0.032),
              (-0.096, -0.050), (-0.034, -0.050), (-0.016, -0.031)]
    lo = b.profile('lower', _fillet(lo_pts, [0, 0, 0.003, 0.004, 0.004, 0.005, 0.009, 0.004]), 0.034,
                   round=0.003, bevel=0.0008)
    # recessed pocket behind the grip (right: calibre, left: serial)
    for sx in (1, -1):
        b.cut(lo, b.profile('lo_panel', _fillet([(-0.2560, -0.0290), (-0.2080, -0.0290), (-0.2040, -0.0175),
                                                 (-0.2560, -0.0175)], 0.002, 3), 0.002, loc=(sx * 0.0170, 0, 0),
                            bevel=0))
    # forend cheek pads (furniture) with grip grooves
    pad = b.profile('fore_pad', _fillet([(-0.0900, -0.0185), (-0.0240, -0.0185), (-0.0215, -0.0290),
                                         (-0.0370, -0.0478), (-0.0915, -0.0478), (-0.0965, -0.0360)],
                                        [0.003, 0.003, 0.004, 0.006, 0.004, 0.004], 2), 0.0376, mat='secondary',
                    round=0.0028, bevel=0.0)
    _slots(b, 'pad_ribs', [(0.052 - i * 0.005, 0.0024, 0.0392, (0, -0.0600 - i * 0.0025, -0.0245 - i * 0.0050), 'Y', 'X')
                           for i in range(4)], mat='secondary', bevel=0.0004, segs=3)
    for s in (1, -1):
        b.screw('fp_a%d' % s, (s * 0.0186, -0.0295, -0.0245), axis='X' if s > 0 else '-X', r=0.0020, kind='torx')
        b.screw('fp_b%d' % s, (s * 0.0186, -0.0880, -0.0400), axis='X' if s > 0 else '-X', r=0.0020, kind='torx')
    # accessory slot under the forend (the rail part mounts over it)
    b.cut(lo, _slots(b, 'acc_slot', [(0.032, 0.0074, 0.006, (0, -0.0580, -0.0500), 'Y', 'Z')]))

    # ================= integral grip, raked about the magazine axis
    gloc = (0, MAGP[0], MAGP[1])
    grip = b.loft('grip', [gsec(*k) for k in GRIP_KEYS], loc=gloc, rot=GRIP_ROT, segs=5, interp=2)
    lip = b.loft('grip_lip', [gsec(0.1150, 0.0270, -0.0290, 0.0318, 0.008, 0.011),
                              gsec(0.1190, LIP_F - 0.0006, LIP_R + 0.0006, LIP_W - 0.0012, 0.008, 0.011),
                              gsec(GRIP_BOT, LIP_F, LIP_R, LIP_W, 0.008, 0.011)], loc=gloc, rot=GRIP_ROT,
                 bevel=0.0006, segs=5, interp=1)
    for tg in (grip, lip):
        b.cut(tg, b.box('magwell', (0.0216, 0.0428, 0.090), G3(0.100, 0.0), rot=(-RAKE, 0, 0), bevel=0))
    # inset rubber side panels with ribs, finger shelf, front-strap grooves, backstrap ribs
    gp = [G3(0.0440, 0.0130)[1:], G3(0.0520, 0.0195)[1:], G3(0.1120, 0.0200)[1:], G3(0.1120, -0.0215)[1:],
          G3(0.0440, -0.0205)[1:]]
    b.profile('grip_panel', _fillet(gp, [0.003, 0.004, 0.005, 0.005, 0.005], 3), 0.0340, mat='rubber', round=0.0030,
              bevel=0.0)
    _boxes(b, 'grip_ribs', [((0.0356, 0.0300 if i else 0.0220, 0.0024), G3(0.0540 + i * 0.0088, -0.0010 if i else -0.0050),
                             (-RAKE, 0, 0)) for i in range(7)], mat='rubber', bevel=0.0004)
    sh = [G3(0.0560, 0.0250)[1:], G3(0.0625, 0.0310)[1:], G3(0.0690, 0.0310)[1:], G3(0.0790, 0.0250)[1:]]
    b.profile('finger_shelf', _fillet(sh, [0, 0.003, 0.003, 0], 3), 0.0220, round=0.0050, bevel=0.0005)
    b.cut(grip, _boxes(b, 'g_front', [((0.024, 0.0030, 0.0020), G3(0.0880 + i * 0.0085, 0.0270), (-RAKE, 0, 0))
                                      for i in range(3)]))
    _boxes(b, 'g_back', [((0.017, 0.0022, 0.0030), G3(0.048 + i * 0.0064, -0.0300), (-RAKE, 0, 0))
                         for i in range(10)], mat='rubber', bevel=0.0)
    # beavertail web between the body and the backstrap
    b.profile('tang', _fillet([(-0.2260, -0.0300), (-0.1950, -0.0300), (-0.1990, -0.0660), (-0.2058, -0.0640),
                               (-0.2085, -0.0450), (-0.2150, -0.0362)], [0.002, 0, 0, 0.002, 0.012, 0.006], 4),
              0.0240, round=0.0040, bevel=0.0006)
    b.cyl('grip_pin', 0.0016, 0.0336, G3(0.1080, -0.0250), axis='X', mat='bare', segs=12, bevel=0)

    # trigger guard, tied into the forend
    tg_out = [(-0.0920, -0.0300), (-0.0920, -0.0500), (-0.1060, -0.0640), (-0.1420, -0.0640), (-0.1510, -0.0570),
              (-0.1510, -0.0300)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.002, 0.006, 0.005, 0.004, 0]), 0.0115, round=0.0025,
                      bevel=0.0007)
    _prof_cut(b, guard, [(-0.1050, -0.0280), (-0.1005, -0.0490), (-0.1085, -0.0592), (-0.1400, -0.0592),
                         (-0.1455, -0.0550), (-0.1455, -0.0280)], 0.03, r=0.003)
    trig = [(-0.1200, -0.0315), (-0.1285, -0.0315), (-0.1305, -0.0400), (-0.1295, -0.0480), (-0.1245, -0.0545),
            (-0.1205, -0.0555), (-0.1225, -0.0500), (-0.1235, -0.0420), (-0.1205, -0.0345)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0055, mat='metal', round=0.0010, bevel=0.0004)

    # pins in raised bosses
    for (y, z, r) in ((-0.2500, -0.0150, 0.0024), (-0.1200, -0.0225, 0.0018),
                      (-0.1380, -0.0225, 0.0018)):
        _cyls(b, 'boss', [(r + 0.0022, 0.0012, (s * 0.0170, y, z)) for s in (1, -1)], mat='primary', segs=14,
              bevel=0.0004)
        _cyls(b, 'pin', [(r, 0.0366, (0, y, z))], mat='bare', segs=12, bevel=0.0)
    # ambi selector above the grip
    sel = [(-0.1800, -0.0248), (-0.1670, -0.0240), (-0.1625, -0.0215), (-0.1670, -0.0190), (-0.1800, -0.0192)]
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0054, 0.0030, (s * 0.0182, -0.1780, -0.0220), axis='X', mat='metal', segs=14,
              bevel=0.0005)
        b.profile('sel_lever%d' % s, _fillet(sel, 0.0012, 2), 0.0026, loc=(s * 0.0205, 0, 0), mat='metal',
                  bevel=0.0005)
    b.cyl('sel_dot', 0.0011, 0.0008, (-0.0174, -0.1575, -0.0162), axis='X', mat='accent', segs=10, bevel=0)
    b.text('m_safe', "S", 0.0030, (-0.0173, -0.1570, -0.0215), side='left')
    b.text('m_semi', "1", 0.0030, (-0.0173, -0.1660, -0.0287), side='left')
    b.text('m_auto', "A", 0.0030, (-0.0173, -0.1900, -0.0287), side='left')
    # magazine release (left, behind the guard) and bolt catch (left, above the trigger)
    mr = G3(0.0350, 0.0150)
    b.tube('mr_fence', 0.0062, 0.0048, 0.0030, (-0.0160, mr[1], mr[2]), axis='X', mat='primary', segs=14)
    b.cyl('mag_rel', 0.0041, 0.0040, (-0.0165, mr[1], mr[2]), axis='X', mat='metal', segs=14, bevel=0.0006)
    b.cyl('mag_rel_r', 0.0030, 0.0020, (0.0160, mr[1], mr[2]), axis='X', mat='metal', segs=16, bevel=0.0004)
    bc = b.profile('bolt_catch', _fillet([(-0.1090, -0.0275), (-0.1240, -0.0260), (-0.1250, -0.0185),
                                          (-0.1090, -0.0165)], 0.0018, 2), 0.0028, loc=(-0.0182, 0, 0),
                   mat='metal', bevel=0.0)
    b.cut(bc, _boxes(b, 'bc_serr', [((0.0012, 0.0010, 0.008), (-0.0197, -0.1125 - i * 0.0028, -0.0220))
                                    for i in range(4)]))
    # markings
    b.text('m_model', "VARGA K5", 0.0046, (0.0173, -0.2260, 0.0085), side='right')
    b.cut(up, _boxes(b, 'panel_line', [((0.0030, 0.0010, 0.0240), (0.0180, -0.2010, 0.0033)),
                                       ((0.0030, 0.0420, 0.0010), (0.0180, -0.2290, 0.0028))]))
    _slots(b, 'cover', [(0.0340, 0.0072, 0.0012, (0.0178, -0.2280, -0.0032), 'Y', 'X')], mat='metal', bevel=0.0004,
           segs=4)
    _cyls(b, 'cover_scr', [(0.0013, 0.0008, (0.0186, y, -0.0032)) for y in (-0.2405, -0.2155)], mat='bare', segs=8)
    b.box('cover_tab', (0.0010, 0.0080, 0.0022), (0.0186, -0.2280, -0.0032), mat='accent', bevel=0)
    b.text('r_safe', "S", 0.0030, (0.0173, -0.1570, -0.0215), side='right')
    b.text('r_semi', "1", 0.0030, (0.0173, -0.1660, -0.0287), side='right')
    b.text('r_auto', "A", 0.0030, (0.0173, -0.1900, -0.0287), side='right')
    b.text('m_name', "WASP", 0.0034, (-0.0173, -0.2090, 0.0030), side='left')
    b.text('m_cal', "5.1x27", 0.0030, (0.0160, -0.2310, -0.0232), side='right')
    b.text('m_serial', "VK20417", 0.0026, (-0.0160, -0.2310, -0.0232), side='left')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['pdw'], default='pdw_barrel_std')
    b.socket('magazine', (0, MAGP[0], MAGP[1]), slot='magazine', rot=(-RAKE, 0, 0), tags=['pdw'],
             default='pdw_mag_20')
    b.socket('stock', (0, -BODY_L, 0.0), slot='stock', tags=['pdw'], default='pdw_stock_wire')
    b.socket('optic', (0, -0.150, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.socket('rail_bottom', (0, -0.058, -0.050), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.fx('eject', (0.020, -0.147, 0.006))
    b.fx('sight', (0, -0.190, 0.050))
    b.fx('hand_r', G3(0.075, 0.0), rot=(-RAKE, 0, 0))
    b.fx('hand_l', (0, -0.058, -0.050))


# ---------------------------------------------------------------------------- barrels
def _barrel(b, L, body_r=0.0092):
    j0 = L - 0.0105                          # jam collar: a muzzle device's rear face seats against it
    pts = [(-0.002, 0.0122), (0.0, 0.0132), (0.0080, 0.0132), (0.0090, 0.0122), (0.0100, 0.0108),
           (0.0150, 0.0108), (0.0160, body_r), (j0 - 0.0010, body_r), (j0, 0.0104), (L - 0.0016, 0.0104),
           (L - 0.0010, 0.0096), (L - 0.0008, 0.0075), (L - 0.0003, 0.0075), (L, 0.0068)]
    bar = b.lathe('barrel', pts, mat='metal', segs=32)
    b.cut(bar, b.lathe('bore', [(L - 0.03, 0.0027), (L - 0.0006, 0.0027), (L + 0.001, 0.0040)], segs=16))
    b.cut(bar, _boxes(b, 'nut_notch', [((0.005, 0.0052, 0.004),
                                        (0.0132 * math.sin(math.radians(a)), 0.0050, 0.0132 * math.cos(math.radians(a))),
                                        (0, a, 0)) for a in range(0, 360, 45)]))
    b.cut(bar, _boxes(b, 'jam_flat', [((0.0050, 0.0045, 0.0030),
                                       (0.0112 * math.sin(math.radians(a)), L - 0.0066, 0.0112 * math.cos(math.radians(a))),
                                       (0, a, 0)) for a in range(0, 360, 60)]))
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))
    return bar


@part(id="pdw_barrel_std", name="K5 Stub Barrel", slot="barrel", fits=["pdw"], mods={},
      desc="120 mm barrel that sits almost entirely inside the body, with a threaded 15 mm tip.")
def pdw_barrel_std(b):
    _barrel(b, 0.036)


@part(id="pdw_barrel_shroud", name="K5 Shrouded Long Barrel", slot="barrel", fits=["pdw"],
      mods=dict(range=0.16, velocity=0.08, recoil=-0.05, mobility=-0.05, adsTime=0.07, loudness=-0.04),
      desc="Extended barrel inside a vented heat shroud: more velocity and reach, slower to swing.")
def pdw_barrel_shroud(b):
    L = 0.112
    _barrel(b, L, body_r=0.0086)
    y0, y1 = 0.0085, 0.0960
    sh = b.tube('shroud', 0.0150, 0.0122, y1 - y0, (0, (y0 + y1) / 2, 0), mat='primary', segs=40, bevel=0.0005)
    cuts = []
    for k in range(5):
        y = 0.0270 + k * 0.0138
        for a in range(0, 360, 45):
            if (a // 45 + k) % 2:
                continue
            ra = math.radians(a)
            cuts.append((0.0110, 0.0044, 0.008, (0.0138 * math.sin(ra), y, 0.0138 * math.cos(ra)), 'Y', 'Z', (0, a, 0)))
    b.cut(sh, _slots(b, 'sh_vents', cuts))
    b.lathe('sh_rear', [(0.0080, 0.0132), (0.0090, 0.0165), (0.0165, 0.0165), (0.0180, 0.0152)], mat='metal', segs=40)
    nose = b.lathe('sh_nose', [(y1 - 0.0080, 0.0152), (y1 - 0.0065, 0.0162), (y1 - 0.0010, 0.0162), (y1 + 0.0010, 0.0150),
                               (y1 + 0.0040, 0.0118), (y1 + 0.0050, 0.0100)], mat='metal', segs=40)
    b.cut(nose, _slots(b, 'nose_fl', [(0.0050, 0.0030, 0.004, (0.0162 * math.sin(math.radians(a)), y1 - 0.0038,
                                                              0.0162 * math.cos(math.radians(a))), 'Y', 'Z', (0, a, 0))
                                      for a in range(0, 360, 30)]))
    for a in (90, 270):
        ra = math.radians(a)
        b.screw('sh_scr%d' % a, (0.0164 * math.sin(ra), 0.0128, 0.0164 * math.cos(ra)),
                axis='X' if a == 90 else '-X', r=0.0020, kind='hex')


# ---------------------------------------------------------------------------- stocks
def _stock_base(b, mat='primary'):
    """Block that seats on the receiver's steel end plate."""
    base = b.loft('base', [S(0.0, 0.0350, 0.0580, 0.006, -0.0028), S(-0.0040, 0.0358, 0.0590, 0.0065, -0.0028),
                           S(-0.0150, 0.0344, 0.0550, 0.0080, -0.0020), S(-0.0215, 0.0300, 0.0470, 0.0100, -0.0010)],
                  mat=mat, bevel=0.0008, segs=5, interp=2)
    b.cut(base, _slots(b, 'base_rec', [(0.030, 0.0080, 0.0024, (s * 0.0178, -0.0095, -0.0030), 'Z', 'X') for s in (1, -1)],
                       segs=4))
    return base


@part(id="pdw_stock_wire", name="K5 Telescoping Wire Stock", slot="stock", fits=["pdw"],
      mods=dict(recoil=-0.13, spread=-0.06, adsTime=0.03, mobility=-0.02),
      desc="Twin steel rods and an open shoulder loop, shown extended; steadies bursts for very little weight.")
def pdw_stock_wire(b):
    _stock_base(b)
    rx, rz = 0.0118, 0.0090
    _cyls(b, 'guides', [(0.0060, 0.0200, (s * rx, -0.0260, rz)) for s in (1, -1)], axis='Y', mat='metal', segs=24,
          bevel=0.0006)
    _cyls(b, 'bushings', [(0.0080, 0.0040, (s * rx, -0.0225, rz)) for s in (1, -1)], axis='Y', mat='metal', segs=6,
          bevel=0.0005)
    _cyls(b, 'rod_stops', [(0.0048, 0.0030, (s * rx, -0.1435, rz)) for s in (1, -1)], axis='Y', mat='metal', segs=14,
          bevel=0.0004)
    # cross-bolt latch button (left) with its fence, pin end on the right
    b.tube('btn_fence', 0.0062, 0.0047, 0.0026, (-0.0176, -0.0100, 0.0185), axis='X', mat='primary', segs=14)
    b.cyl('btn', 0.0041, 0.0044, (-0.0182, -0.0100, 0.0185), axis='X', mat='accent', segs=14, bevel=0.0006)
    b.cyl('btn_pin', 0.0024, 0.0014, (0.0176, -0.0100, 0.0185), axis='X', mat='bare', segs=12, bevel=0)
    _cyls(b, 'guide_lip', [(0.0068, 0.0030, (s * rx, -0.0355, rz)) for s in (1, -1)], axis='Y', mat='metal', segs=24,
          bevel=0.0005)
    _cyls(b, 'rods', [(0.0036, 0.1300, (s * rx, -0.0950, rz)) for s in (1, -1)], axis='Y', mat='bare', segs=20,
          bevel=0.0003)
    # detent notches along the rods
    _cyls(b, 'detents', [(0.0039, 0.0016, (s * rx, -0.058 - i * 0.022, rz)) for s in (1, -1) for i in range(4)],
          axis='Y', mat='metal', segs=20)
    # release latch on top of the base
    lat = b.loft('latch', [S(-0.0050, 0.0150, 0.0040, 0.0015, 0.0275), S(-0.0170, 0.0150, 0.0048, 0.0018, 0.0262),
                           S(-0.0215, 0.0120, 0.0036, 0.0015, 0.0245)], mat='metal', bevel=0.0004, segs=3, interp=1)
    b.cut(lat, _boxes(b, 'lat_serr', [((0.016, 0.0011, 0.002), (0, -0.0080 - i * 0.0026, 0.0296)) for i in range(4)]))
    # yoke tying the rods into the shoulder loop
    b.loft('yoke', [S(-0.1450, 0.0300, 0.0110, 0.0050, rz), S(-0.1510, 0.0330, 0.0150, 0.0065, rz - 0.0010),
                    S(-0.1650, 0.0330, 0.0170, 0.0070, rz - 0.0020)], bevel=0.0007, segs=4, interp=1)
    # shoulder loop: bent 7 mm wire, a rounded rectangle whose top and toe hook back around the shoulder
    zt, zb, hw, wr = 0.0200, -0.0800, 0.0135, 0.0034

    def yoff(z):
        return -0.0075 * ((z + 0.030) / 0.050) ** 2
    cr = 0.0090
    path = []
    for (cx, cz, a0) in ((hw - cr, zt - cr, 0), (-(hw - cr), zt - cr, 90), (-(hw - cr), zb + cr, 180), (hw - cr, zb + cr, 270)):
        for k in range(7):
            a = math.radians(a0 + 90.0 * k / 6)
            path.append((cx + cr * math.cos(a), cz + cr * math.sin(a)))
    bm = bmesh.new()
    rings = []
    n = len(path)
    dense = []
    for i in range(len(path)):                      # subdivide the straights so the uprights follow the curve
        a, c = Vector(path[i]), Vector(path[(i + 1) % len(path)])
        m = max(1, int((c - a).length / 0.008))
        dense += [tuple(a.lerp(c, k / m)) for k in range(m)]
    path = dense
    n = len(path)
    P3 = [Vector((x, yoff(z), z)) for (x, z) in path]
    for i in range(n):
        p = P3[i]
        tan = (P3[(i + 1) % n] - P3[i - 1]).normalized()
        n1 = tan.cross(Vector((0, 1, 0))).normalized()
        n2 = tan.cross(n1).normalized()
        rings.append([bm.verts.new(p + n1 * (wr * math.cos(2 * math.pi * k / 10)) + n2 * (wr * math.sin(2 * math.pi * k / 10)))
                      for k in range(10)])
    for i in range(n):
        a, c = rings[i], rings[(i + 1) % n]
        for k in range(10):
            j = (k + 1) % 10
            bm.faces.new((a[k], a[j], c[j], c[k]))
    b._add('loop', bm, (0, -0.1580, 0), (0, 0, 0), 'bare', 0.0, None)
    # rubber sleeves on the two uprights and a cross tie
    for s in (1, -1):
        b.cyl('pad%d' % s, 0.0056, 0.0460, (s * hw, -0.1588, -0.0300), axis='Z', mat='rubber', segs=20, bevel=0.0010)
    b.cyl('tie', 0.0026, 2 * hw, (0, -0.1580 + yoff(-0.0720), -0.0720), axis='X', mat='metal', segs=14)
    for s in (1, -1):
        b.screw('yk%d' % s, (s * 0.0165, -0.1550, rz - 0.0015), axis='X' if s > 0 else '-X', r=0.0020, kind='torx')
        b.screw('bs%d' % s, (s * 0.0166, -0.0095, -0.0100), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')


@part(id="pdw_stock_brace", name="K5 Arm Brace Cap", slot="stock", fits=["pdw"],
      mods=dict(recoil=0.12, spread=0.09, adsTime=-0.07, mobility=0.06),
      desc="Stockless end cap with a short padded forearm brace and sling loop: quickest to handle, hardest to hold down.")
def pdw_stock_brace(b):
    base = _stock_base(b, mat='secondary')
    b.cut(base, _slots(b, 'cap_gr', [(0.022, 0.0018, 0.006, (0, -0.0075 - i * 0.0040, 0.0262 - i * 0.0012), 'X', 'Z')
                                     for i in range(3)]))
    # blade
    blade_o = [(-0.0100, 0.0200), (-0.0860, 0.0235), (-0.0930, 0.0170), (-0.0930, -0.0350), (-0.0850, -0.0420),
               (-0.0480, -0.0300), (-0.0100, -0.0160)]
    blade = b.profile('blade', _fillet(blade_o, [0, 0.006, 0.005, 0.006, 0.008, 0.02, 0]), 0.0110, round=0.0030,
                      bevel=0.0007)
    pad_o = [(-0.0500, 0.0185), (-0.0845, 0.0200), (-0.0895, 0.0150), (-0.0895, -0.0325), (-0.0835, -0.0375),
             (-0.0560, -0.0285), (-0.0500, -0.0200)]
    pad = b.profile('pad', _fillet(pad_o, [0.004, 0.005, 0.004, 0.005, 0.007, 0.008, 0.004]), 0.0190, mat='rubber',
                    round=0.0040, bevel=0.0)
    for tg in (blade, pad):
        b.cut(tg, _slots(b, 'strap', [(0.036, 0.0056, 0.05, (0, -0.0790, -0.0060), 'Z', 'X')]))
    b.cut(pad, _slots(b, 'pad_gr', [(0.030, 0.0020, 0.0030, (s * 0.0095, -0.0560 - i * 0.0052, -0.0040), 'Z', 'X',
                                     (-8, 0, 0)) for s in (1, -1) for i in range(3)], segs=3))
    # lightening slot through the neck of the blade
    b.cut(blade, _slots(b, 'neck_sl', [(0.020, 0.0070, 0.05, (0, -0.0340, 0.0020), 'Y', 'X')]))
    # sling loop under the cap
    b.loft('loop_boss', [S(-0.0170, 0.0120, 0.0100, 0.0030, -0.0290), S(-0.0060, 0.0120, 0.0100, 0.0030, -0.0290)],
           mat='metal', bevel=0.0006, segs=3, interp=0)
    b.tube('loop', 0.0100, 0.0070, 0.0045, (0, -0.0115, -0.0400), axis='X', mat='metal', segs=28)
    for s in (1, -1):
        b.screw('bs%d' % s, (s * 0.0166, -0.0095, -0.0100), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')
        b.screw('st%d' % s, (s * 0.0055, -0.0450, 0.0140), axis='X' if s > 0 else '-X', r=0.0019, kind='torx')


# ---------------------------------------------------------------------------- magazines
def _mag(b, L, rounds=3):
    """Polymer double-stack stick body from the feed lips (z = 0) straight down to z = -L."""
    W, D = MAG_W, MAG_D
    body = _vloft(b, 'body', [(-L, W, D, 0.0040), (-0.0060, W, D, 0.0040), (-0.0020, W - 0.0010, D - 0.0006, 0.0036)],
                  mat='secondary', bevel=0.0007, segs=4, interp=1)
    b.cut(body, b.box('cavity', (0.0152, 0.0372, 0.030), (0, 0, -0.0100)))
    b.cut(body, _slots(b, 'nose', [(0.0100, 0.0080, 0.010, (0, D / 2, -0.0030), 'X', 'Y')]))
    lipp = [(-0.0186, -0.0024), (0.0125, -0.0024), (0.0150, -0.0008), (0.0125, 0.0006), (-0.0176, 0.0006),
            (-0.0192, -0.0006)]
    for s in (1, -1):
        b.profile('lip%d' % s, _fillet(lipp, 0.0006, 2), 0.0034, loc=(s * 0.0082, 0, -0.0010), mat='metal',
                  bevel=0.0004)
    b.cut(body, b.box('catch', (0.004, 0.008, 0.005), (-W / 2, 0.0150, -0.0350)))
    # pressed side grooves and rear witness holes
    gl = L - 0.056
    b.cut(body, _slots(b, 'grooves', [(gl, 0.0032, 0.0018, (s * W / 2, y, -0.044 - gl / 2), 'Z', 'X')
                                      for s in (1, -1) for y in (-0.0095, 0.0095)]))
    nh = int((L - 0.060) / 0.0200)
    if nh > 0:
        b.cut(body, _cyls(b, 'witness', [(0.0020, 0.004, (0, -D / 2, -0.045 - k * 0.0200)) for k in range(nh)],
                          axis='Y', segs=12))
    b.box('spine', (0.0080, 0.0016, L - 0.050), (0, D / 2 + 0.0002, -(L + 0.046) / 2), mat='secondary', bevel=0.0006)
    b.box('follower', (0.0140, 0.0340, 0.0030), (0, 0, -0.0050 - rounds * 0.0050 - 0.0030), mat='accent', bevel=0.0005)
    for i in range(rounds):
        _round(b, i, (0.0030 if i % 2 == 0 else -0.0030, 0.0002, -0.0050 - i * 0.0050))
    return body


def _floor(b, z, w, d, yo, h=0.0085):
    """Floor plate whose top face is at z."""
    _vloft(b, 'floor', [(z - h, w - 0.0030, d - 0.0040, 0.0060, yo), (z - h + 0.0030, w, d, 0.0080, yo),
                        (z - 0.0012, w, d, 0.0080, yo), (z, w - 0.0012, d - 0.0012, 0.0075, yo)],
           mat='secondary', bevel=0.0006, segs=5, interp=1)
    _vloft(b, 'floor_pad', [(z - h - 0.0016, w - 0.0070, d - 0.0090, 0.0050, yo), (z - h + 0.0004, w - 0.0060, d - 0.0080, 0.0050, yo)],
           mat='rubber', segs=4, interp=0)
    b.cyl('floor_btn', 0.0030, 0.0016, (0, yo - d * 0.22, z - h - 0.0022), axis='Z', mat='metal', segs=16)
    b.cut(b.objs[-3], _slots(b, 'fl_gr', [(d * 0.5, 0.0018, 0.0030, (s * w / 2, yo, z - h * 0.48), 'Y', 'X')
                                                              for s in (1, -1)]))


GRIP_YO = (LIP_F + LIP_R) / 2


@part(id="pdw_mag_20", name="K5 20-Round Flush Magazine", slot="magazine", fits=["pdw"], mods={},
      props=dict(magSize=20, reloadTime=1.45, visibleRounds=3),
      desc="Flush-fitting 20-round stick whose floor plate closes the grip; a second and a bit of fire at 1100 rpm.")
def pdw_mag_20(b):
    _mag(b, GRIP_BOT + 0.0010)
    _floor(b, -GRIP_BOT - 0.0003, LIP_W, LIP_F - LIP_R, GRIP_YO)


@part(id="pdw_mag_33", name="K5 33-Round Extended Magazine", slot="magazine", fits=["pdw"],
      mods=dict(mobility=-0.04, adsTime=0.05, recoil=-0.02),
      props=dict(magSize=33, reloadTime=1.75, visibleRounds=3),
      desc="Extended 33-round stick that hangs below the grip: more trigger time, slower to swap and to point.")
def pdw_mag_33(b):
    L = 0.192
    W, D = MAG_W, MAG_D
    _mag(b, L)
    # bumper collar that meets the grip base
    zt = -GRIP_BOT - 0.0003
    _vloft(b, 'bumper', [(zt - 0.0110, W + 0.0040, D + 0.0050, 0.0050, 0.0), (zt - 0.0070, LIP_W - 0.0040, LIP_F - LIP_R - 0.0050, 0.0075, GRIP_YO),
                         (zt - 0.0012, LIP_W, LIP_F - LIP_R, 0.0080, GRIP_YO), (zt, LIP_W - 0.0012, LIP_F - LIP_R - 0.0012, 0.0075, GRIP_YO)],
           mat='secondary', bevel=0.0006, segs=5, interp=1)
    # grip ribs on the exposed section
    z0 = zt - 0.0170
    _slots(b, 'ribs', [(0.0300, 0.0024, W + 0.0024, (0, 0, z0 - i * 0.0062), 'Y', 'X') for i in range(6)],
           mat='secondary', bevel=0.0006, segs=4)
    b.text('m_33', "33", 0.0036, (W / 2 + 0.0001, 0.0, z0 - 0.0390), side='right')
    _floor(b, -L + 0.0040, W + 0.0060, D + 0.0070, 0.0010, h=0.0090)


# ============================================================================ second wave: K5-C carbine and kit
HN_F = 0.040        # the carbine body is this much longer ahead of the K5 layout


@part(id="pdw_receiver_hornet", name="Varga K5-C Hornet Carbine Receiver", slot="receiver",
      base={"class": "smg", "action": "auto", "damage": 24, "fireRate": 760, "recoil": 0.68, "spread": 1.35,
            "adsTime": 0.21, "mobility": 0.98, "range": 34, "velocity": 405, "loudness": 1.0,
            "modes": ["semi", "auto"], "caliber": "5.1x27"},
      props=dict(platform="PDW", boltTravel=0.040),
      desc="Closed-bolt carbine body with a longer slab-sided upper, a forward cocking handle and a railed forend: "
           "slower and far steadier than the Wasp, a little heavier in the hand.")
def pdw_receiver_hornet(b):
    # Modelled in the K5 frame (magazine, grip and end plate where the Wasp has them) with the front face at
    # y = +HN_F; everything is slid back by HN_F at the end so the origin is the new front face.
    F = HN_F
    # ================= upper: flat sides, chamfered shoulders
    U = dict(r=0.0022, rt=0.0100)
    up = b.loft('upper', [S(-0.2695, 0.0335, 0.0375, z=0.0060, **U), S(-0.2650, 0.0360, 0.0405, z=0.00625, **U),
                          S(0.0120, 0.0360, 0.0405, z=0.00625, **U), S(0.0160, 0.0360, 0.0405, z=0.00625, **U)],
                bevel=0.0008, segs=1, interp=0)
    T = dict(r=0.0030, rt=0.0110)
    b.loft('trunnion', [S(0.0140, 0.0366, 0.0420, z=0.0060, **T), S(0.0165, 0.0384, 0.0440, z=0.0058, **T),
                        S(0.0310, 0.0384, 0.0440, z=0.0058, **T), S(0.0335, 0.0366, 0.0420, z=0.0050, **T)],
           bevel=0.0007, segs=1, interp=0)
    b.loft('nose', [S(0.0320, 0.0362, 0.0410, 0.004, 0.0048, rt=0.0100), S(0.0365, 0.0344, 0.0370, 0.005, 0.0020, rt=0.0095),
                    S(F, 0.0330, 0.0340, 0.006, 0.0, rt=0.0090)], bevel=0.0008, segs=2, interp=1)
    _cyls(b, 'tr_bolts', [(0.0026, 0.0016, (s * 0.0194, 0.0238, z)) for s in (1, -1) for z in (0.0065, -0.0085)],
          mat='metal', segs=6, bevel=0.0003)
    b.loft('end_plate', [S(-0.2700, 0.0350, 0.0585, 0.006, -0.0028), S(-0.2685, 0.0366, 0.0602, 0.006, -0.0028),
                         S(-0.2640, 0.0366, 0.0602, 0.006, -0.0028)], mat='metal', bevel=0.0007, segs=4, interp=1)

    # ejection port (right) above the magazine, with a dust cover folded down under it
    b.cut(up, b.profile('port', _fillet([(-0.1720, -0.0020), (-0.1220, -0.0020), (-0.1220, 0.0135),
                                          (-0.1720, 0.0135)], 0.0030, 2), 0.016, loc=(0.0185, 0, 0), bevel=0))
    b.cyl('dc_hinge', 0.0017, 0.0540, (0.0186, -0.1470, -0.0042), axis='Y', mat='metal', segs=10, bevel=0)
    dc = b.box('dc_plate', (0.0014, 0.0500, 0.0072), (0.0188, -0.1470, -0.0083), mat='metal', bevel=0.0004)
    b.cut(dc, _boxes(b, 'dc_gr', [((0.0010, 0.0380, 0.0010), (0.0196, -0.1470, -0.0070 - i * 0.0022)) for i in range(2)]))
    b.loft('deflector', [S(-0.1930, 0.002, 0.016, 0.0008, 0.0058, x=0.0182), S(-0.1840, 0.0062, 0.0190, 0.0018, 0.0058, x=0.0197),
                         S(-0.1775, 0.0062, 0.0190, 0.0018, 0.0058, x=0.0197)], bevel=0.0005, segs=3, interp=1)
    # forward cocking slot (left) and two long cooling slots per side
    b.cut(up, _slots(b, 'ch_slot', [(0.074, 0.0054, 0.010, (-0.0180, -0.0320, 0.0098), 'Y', 'X')]))
    b.cut(up, _slots(b, 'vents', [(0.0300, 0.0046, 0.008, (s * 0.0180, y, -0.0030), 'Y', 'X')
                                  for s in (1, -1) for y in (-0.0660, -0.0260)], segs=4))
    b.box('vent_liner', (0.0290, 0.0900, 0.0240), (0, -0.0340, 0.0030), mat='metal', bevel=0)
    b.cyl('ch_tube', 0.0030, 0.0740, (-0.0150, -0.0320, 0.0098), axis='Y', mat='bare', segs=10, bevel=0)
    b.box('ch_arm', (0.0080, 0.0090, 0.0044), (-0.0196, 0.0000, 0.0098), mat='metal', bevel=0.0006)
    b.lathe('ch_knob', [(-0.0080, 0.0038), (-0.0068, 0.0056), (-0.0040, 0.0056), (-0.0030, 0.0046), (0.0000, 0.0046),
                        (0.0010, 0.0056), (0.0038, 0.0056), (0.0050, 0.0042)], loc=(-0.0285, 0.0000, 0.0098), axis='X',
            mat='metal', segs=16)
    # recessed marking panels (rear) and a raised stiffening rib along the right shoulder
    rear_p = [(-0.2580, -0.0090), (-0.1900, -0.0090), (-0.1960, 0.0150), (-0.2580, 0.0150)]
    for s in (1, -1):
        b.cut(up, b.profile('panel', _fillet(rear_p, 0.0028, 2), 0.003, loc=(s * 0.0188, 0, 0), bevel=0))
    for s in (1, -1):
        _slots(b, 'rib%d' % s, [(0.0780, 0.0036, 0.0016, (s * 0.0182, -0.0560 if s > 0 else -0.1500, 0.0122), 'Y', 'X')],
               mat='primary', bevel=0.0004, segs=3)
    b.rail('top_rail', 0.280, (0, -0.2660, 0.0265))

    qd = b.cyl('qd_boss', 0.0066, 0.0036, (-0.0178, -0.2330, -0.0010), axis='X', mat='primary', segs=14, bevel=0.0008)
    b.cut(qd, b.cyl('qd_hole', 0.0041, 0.008, (-0.0200, -0.2330, -0.0010), axis='X', segs=16))
    b.cyl('qd_pin', 0.0014, 0.004, (-0.0180, -0.2330, -0.0010), axis='X', mat='bare', segs=10, bevel=0)
    b.screw('ps_r', (0.0173, -0.2050, -0.0050), axis='X', r=0.0021, kind='torx')
    b.screw('ps_f', (0.0180, -0.1000, 0.0030), axis='X', r=0.0024, kind='hex')
    b.screw('ps_fl', (-0.0180, -0.0900, -0.0030), axis='-X', r=0.0024, kind='hex')

    # bolt in the port (reciprocates); the cocking handle stays forward
    bolt = b.loft('bolt', [S(-0.1715, 0.0085, 0.0143, 0.0015, 0.0057, x=0.0105),
                           S(-0.1225, 0.0085, 0.0143, 0.0015, 0.0057, x=0.0105)],
                  mat='bare', bevel=0.0, node='anim_bolt', segs=3, interp=0)
    b.cut(bolt, _slots(b, 'bolt_flute', [(0.0260, 0.0030, 0.002, (0.0148, -0.1540, 0.0057), 'Y', 'X')], segs=4))
    b.box('extractor', (0.0018, 0.012, 0.003), (0.0147, -0.1300, 0.0100), mat='metal', bevel=0.0004,
          node='anim_bolt')

    # ================= lower: straight railed forend ending in a hand-stop hook
    lo_pts = [(0.032, -0.011), (-0.266, -0.011), (-0.266, -0.026), (-0.259, -0.032), (-0.098, -0.032),
              (-0.092, -0.044), (0.006, -0.044), (0.010, -0.054), (0.019, -0.054), (0.032, -0.024)]
    lo = b.profile('lower', _fillet(lo_pts, [0, 0, 0.003, 0.004, 0.004, 0.004, 0.003, 0.003, 0.004, 0.004]), 0.034,
                   round=0.003, bevel=0.0008)
    for sx in (1, -1):
        b.cut(lo, b.profile('lo_panel', _fillet([(-0.2560, -0.0290), (-0.2080, -0.0290), (-0.2040, -0.0175),
                                                 (-0.2560, -0.0175)], 0.002, 3), 0.002, loc=(sx * 0.0170, 0, 0),
                            bevel=0))
    shell = b.profile('fore_shell', _fillet([(-0.0880, -0.0165), (0.0250, -0.0165), (0.0290, -0.0240), (0.0215, -0.0415),
                                             (-0.0900, -0.0415), (-0.0950, -0.0300)],
                                            [0.003, 0.003, 0.004, 0.005, 0.004, 0.004], 2), 0.0384, mat='secondary',
                      round=0.0028, bevel=0.0)
    b.cut(shell, _slots(b, 'sh_slots', [(0.0300, 0.0064, 0.0064, (s * 0.0192, y, -0.0300), 'Y', 'X')
                                        for s in (1, -1) for y in (-0.0640, -0.0260, 0.0080)], segs=5))
    b.cut(shell, _slots(b, 'sh_line', [(0.1040, 0.0014, 0.0024, (s * 0.0192, -0.0320, -0.0208), 'Y', 'X')
                                       for s in (1, -1)], segs=3))
    for s in (1, -1):
        b.screw('fs_a%d' % s, (s * 0.0190, -0.0845, -0.0370), axis='X' if s > 0 else '-X', r=0.0019, kind='torx')
        b.screw('fs_b%d' % s, (s * 0.0190, -0.0450, -0.0372), axis='X' if s > 0 else '-X', r=0.0019, kind='torx')
    b.cut(lo, _slots(b, 'acc_slot', [(0.032, 0.0074, 0.006, (0, -0.0430, -0.0440), 'Y', 'Z')]))
    b.cut(lo, _boxes(b, 'hook_gr', [((0.024, 0.0012, 0.0030), (0, 0.0105 - i * 0.0008, -0.0468 - i * 0.0030), (20, 0, 0))
                                    for i in range(3)]))

    # ================= integral grip (same magwell as the Wasp), stippled polymer panels
    gloc = (0, MAGP[0], MAGP[1])
    grip = b.loft('grip', [gsec(*k) for k in GRIP_KEYS], loc=gloc, rot=GRIP_ROT, segs=5, interp=2)
    lip = b.loft('grip_lip', [gsec(0.1150, 0.0270, -0.0290, 0.0318, 0.008, 0.011),
                              gsec(0.1190, LIP_F - 0.0006, LIP_R + 0.0006, LIP_W - 0.0012, 0.008, 0.011),
                              gsec(GRIP_BOT, LIP_F, LIP_R, LIP_W, 0.008, 0.011)], loc=gloc, rot=GRIP_ROT,
                 bevel=0.0006, segs=5, interp=1)
    for tg in (grip, lip):
        b.cut(tg, b.box('magwell', (0.0216, 0.0428, 0.090), G3(0.100, 0.0), rot=(-RAKE, 0, 0), bevel=0))
    gp = [G3(0.0440, 0.0130)[1:], G3(0.0520, 0.0195)[1:], G3(0.1120, 0.0200)[1:], G3(0.1120, -0.0215)[1:],
          G3(0.0440, -0.0205)[1:]]
    b.profile('grip_panel', _fillet(gp, [0.003, 0.004, 0.005, 0.005, 0.005], 3), 0.0340, mat='secondary', round=0.0030,
              bevel=0.0)
    _boxes(b, 'stipple', [((0.0364, 0.0030, 0.0030), G3(0.0550 + i * 0.0078, -0.0150 + j * 0.0072 + (i % 2) * 0.0036),
                           (45 - RAKE, 0, 0)) for i in range(7) for j in range(5)], mat='secondary', bevel=0.0)
    b.cut(grip, _boxes(b, 'g_front', [((0.024, 0.0026, 0.0020), G3(0.0560 + i * 0.0075, 0.0268), (-RAKE, 0, 0))
                                      for i in range(7)]))
    b.cut(grip, _boxes(b, 'g_back', [((0.018, 0.0026, 0.0020), G3(0.0520 + i * 0.0075, -0.0300), (-RAKE, 0, 0))
                                     for i in range(8)]))
    b.profile('tang', _fillet([(-0.2260, -0.0300), (-0.1950, -0.0300), (-0.1990, -0.0660), (-0.2058, -0.0640),
                               (-0.2085, -0.0450), (-0.2150, -0.0362)], [0.002, 0, 0, 0.002, 0.012, 0.006], 4),
              0.0240, round=0.0040, bevel=0.0006)
    b.cyl('grip_pin', 0.0016, 0.0336, G3(0.1080, -0.0250), axis='X', mat='bare', segs=12, bevel=0)

    # squared winter trigger guard and a flat-faced trigger
    tg_out = [(-0.0920, -0.0300), (-0.0920, -0.0570), (-0.1000, -0.0690), (-0.1440, -0.0690), (-0.1510, -0.0610),
              (-0.1510, -0.0300)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.002, 0.004, 0.004, 0.004, 0]), 0.0120, round=0.0025,
                      bevel=0.0007)
    _prof_cut(b, guard, [(-0.1050, -0.0280), (-0.0975, -0.0545), (-0.1030, -0.0640), (-0.1410, -0.0640),
                         (-0.1455, -0.0590), (-0.1455, -0.0280)], 0.03, r=0.003)
    trig = [(-0.1215, -0.0315), (-0.1295, -0.0315), (-0.1295, -0.0420), (-0.1268, -0.0565), (-0.1228, -0.0565),
            (-0.1242, -0.0420)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0062, mat='metal', round=0.0010, bevel=0.0004)
    b.box('trig_blade', (0.0020, 0.0016, 0.0170), (0, -0.1226, -0.0470), rot=(5, 0, 0), mat='accent', bevel=0.0003)

    for (y, z, r) in ((-0.2500, -0.0150, 0.0024), (-0.1200, -0.0225, 0.0018), (-0.1380, -0.0225, 0.0018),
                      (-0.0200, -0.0135, 0.0022)):
        _cyls(b, 'boss', [(r + 0.0022, 0.0012, (s * 0.0170, y, z)) for s in (1, -1)], mat='primary', segs=14,
              bevel=0.0004)
        _cyls(b, 'pin', [(r, 0.0366, (0, y, z))], mat='bare', segs=12, bevel=0.0)
    # ambi selector dial with a pointer bar
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0060, 0.0030, (s * 0.0182, -0.1780, -0.0220), axis='X', mat='metal', segs=16,
              bevel=0.0005)
        b.box('sel_ptr%d' % s, (0.0024, 0.0150, 0.0036), (s * 0.0206, -0.1745, -0.0220), mat='metal', bevel=0.0007)
        sd = 'right' if s > 0 else 'left'
        b.text('m_safe%d' % s, "S", 0.0030, (s * 0.0173, -0.1570, -0.0215), side=sd)
        b.text('m_semi%d' % s, "1", 0.0030, (s * 0.0173, -0.1660, -0.0287), side=sd)
        b.text('m_auto%d' % s, "A", 0.0030, (s * 0.0173, -0.1900, -0.0287), side=sd)
    b.cyl('sel_dot', 0.0011, 0.0008, (-0.0174, -0.1575, -0.0162), axis='X', mat='accent', segs=10, bevel=0)
    mr = G3(0.0350, 0.0150)
    b.tube('mr_fence', 0.0062, 0.0048, 0.0030, (-0.0160, mr[1], mr[2]), axis='X', mat='primary', segs=14)
    b.cyl('mag_rel', 0.0041, 0.0040, (-0.0165, mr[1], mr[2]), axis='X', mat='metal', segs=14, bevel=0.0006)
    b.cyl('mag_rel_r', 0.0030, 0.0020, (0.0160, mr[1], mr[2]), axis='X', mat='metal', segs=16, bevel=0.0004)
    b.profile('bolt_rel', _fillet([(-0.1080, -0.0270), (-0.1260, -0.0270), (-0.1260, -0.0200), (-0.1150, -0.0165),
                                   (-0.1080, -0.0180)], 0.0016, 2), 0.0028, loc=(-0.0182, 0, 0), mat='metal',
              bevel=0.0005)
    # markings
    b.text('m_model', "VARGA K5-C", 0.0044, (0.0173, -0.2270, 0.0060), side='right')
    b.text('m_name', "HORNET", 0.0040, (-0.0173, -0.2180, 0.0090), side='left')
    b.text('m_cal', "5.1x27", 0.0030, (0.0160, -0.2310, -0.0232), side='right')
    b.text('m_serial', "VC31186", 0.0026, (-0.0160, -0.2310, -0.0232), side='left')
    b.box('led_bezel', (0.0012, 0.0110, 0.0044), (0.0176, -0.2440, -0.0040), mat='metal', bevel=0.0004)
    b.box('led', (0.0010, 0.0080, 0.0020), (0.0181, -0.2440, -0.0040), mat='emit', bevel=0)

    # slide the whole body back so the origin is the front face
    sh = Matrix.Translation((0, -F, 0))
    for ob in b.objs:
        ob.matrix_basis = sh @ ob.matrix_basis

    # ---- sockets & fx (final coordinates)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['pdw'], default='pdw_barrel_std')
    b.socket('magazine', (0, MAGP[0] - F, MAGP[1]), slot='magazine', rot=(-RAKE, 0, 0), tags=['pdw'],
             default='pdw_mag_20')
    b.socket('stock', (0, -BODY_L - F, 0.0), slot='stock', tags=['pdw'], default='pdw_stock_wire')
    b.socket('optic', (0, -0.180, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.socket('rail_bottom', (0, -0.043 - F, -0.044), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.fx('eject', (0.020, -0.147 - F, 0.006))
    b.fx('sight', (0, -0.225, 0.050))
    hr = G3(0.075, 0.0)
    b.fx('hand_r', (hr[0], hr[1] - F, hr[2]), rot=(-RAKE, 0, 0))
    b.fx('hand_l', (0, -0.043 - F, -0.044))


def _ring(r, y, a):
    ra = math.radians(a)
    return (r * math.sin(ra), y, r * math.cos(ra))


@part(id="pdw_barrel_sd", name="K5-SD Hush Integral Barrel", slot="barrel", fits=["pdw"],
      mods=dict(loudness=-0.45, velocity=-0.07, range=-0.06, recoil=-0.08, mobility=-0.06, adsTime=0.08),
      props=dict(suppressed=True, flash=0.15),
      desc="Ported barrel sealed inside a fluted expansion can: very quiet and soft-shooting, but it bleeds velocity "
           "and adds length.")
def pdw_barrel_sd(b):
    L = 0.152
    _barrel(b, L, body_r=0.0086)
    y0, y1 = 0.0085, L - 0.0160
    b.lathe('sd_mount', [(y0, 0.0132), (y0 + 0.0010, 0.0166), (y0 + 0.0125, 0.0166), (y0 + 0.0140, 0.0156),
                         (y0 + 0.0160, 0.0156)], mat='metal', segs=40)
    b.cut(b.objs[-1], _slots(b, 'mount_fl', [(0.0070, 0.0034, 0.004, _ring(0.0166, y0 + 0.0065, a), 'Y', 'Z', (0, a, 0))
                                             for a in range(0, 360, 30)]))
    c0, c1 = y0 + 0.0150, y1 - 0.0130
    can = b.lathe('sd_can', [(c0, 0.0150), (c0 + 0.0012, 0.0174), (c0 + 0.0330, 0.0174), (c0 + 0.0338, 0.0166),
                             (c0 + 0.0352, 0.0166), (c0 + 0.0360, 0.0174), (c1 - 0.0012, 0.0174), (c1, 0.0162)],
                  mat='primary', segs=48)
    b.cut(can, _slots(b, 'can_fl', [(c1 - c0 - 0.050, 0.0052, 0.0030, _ring(0.0174, (c0 + 0.038 + c1 - 0.004) / 2, a),
                                     'Y', 'Z', (0, a, 0)) for a in (22.5 + 45 * k for k in range(8)) if abs(a - 90) > 30]))
    cap = b.lathe('sd_cap', [(c1 - 0.0005, 0.0158), (c1 + 0.0010, 0.0168), (y1 - 0.0020, 0.0168), (y1, 0.0156),
                             (y1 + 0.0030, 0.0120), (y1 + 0.0040, 0.0100)], mat='metal', segs=40)
    b.cut(cap, _slots(b, 'cap_fl', [(0.0060, 0.0036, 0.004, _ring(0.0168, c1 + 0.0062, a), 'Y', 'Z', (0, a, 0))
                                    for a in range(0, 360, 45)]))
    _cyls(b, 'cap_ports', [(0.0013, 0.0020, _ring(0.0130, y1 + 0.0018, a)) for a in range(30, 360, 60)], axis='Y',
          mat='rubber', segs=8)
    b.text('m_sd', "5.1 SD", 0.0030, (0.0173, c0 + 0.0170, 0.0), side='right')
    b.text('m_sdl', "HUSH", 0.0030, (-0.0173, c0 + 0.0170, 0.0), side='left')
    for a in (0, 180):
        ra = math.radians(a)
        b.screw('sd_scr%d' % a, (0, c0 + 0.0345, 0.0165 * math.cos(ra)), axis='Z' if a == 0 else '-Z', r=0.0019,
                kind='hex')


@part(id="pdw_barrel_match", name="K5 Match Barrel with Integral Compensator", slot="barrel", fits=["pdw"],
      mods=dict(range=0.24, velocity=0.11, recoil=-0.11, spread=-0.08, mobility=-0.08, adsTime=0.10, loudness=0.08),
      desc="Long fluted heavy barrel with gas ports and a compensator sleeve machined into the tip: flattest and "
           "farthest-reaching, loud and nose-heavy.")
def pdw_barrel_match(b):
    L = 0.170
    bar = _barrel(b, L, body_r=0.0098)
    f0, f1 = 0.0300, L - 0.0660
    b.cut(bar, _slots(b, 'flutes', [(f1 - f0, 0.0044, 0.0036, _ring(0.0098, (f0 + f1) / 2, a), 'Y', 'Z', (0, a, 0))
                                    for a in range(0, 360, 60)]))
    # locking collar ahead of the barrel nut
    col = b.lathe('lock_col', [(0.0150, 0.0108), (0.0160, 0.0126), (0.0235, 0.0126), (0.0250, 0.0112), (0.0262, 0.0098)],
                  mat='primary', segs=32)
    b.cut(col, _slots(b, 'col_fl', [(0.0050, 0.0030, 0.003, _ring(0.0126, 0.0198, a), 'Y', 'Z', (0, a, 0))
                                    for a in range(0, 360, 36)]))
    # compensator sleeve
    c0, c1 = L - 0.0600, L - 0.0125
    comp = b.lathe('comp', [(c0, 0.0100), (c0 + 0.0050, 0.0134), (c0 + 0.0090, 0.0134), (c0 + 0.0100, 0.0128),
                            (c0 + 0.0120, 0.0128), (c0 + 0.0130, 0.0134), (c1 - 0.0020, 0.0134), (c1, 0.0116)],
                   mat='metal', segs=40)
    py = [c0 + 0.0185 + i * 0.0085 for i in range(3)]
    b.cut(comp, _slots(b, 'ports_top', [(0.0130, 0.0048, 0.0080, (0, y, 0.0134), 'X', 'Z') for y in py]))
    b.cut(comp, _slots(b, 'ports_side', [(0.0090, 0.0042, 0.0080, (s * 0.0134, y + 0.0042, -0.0010), 'Z', 'X', (18, 0, 0))
                                         for s in (1, -1) for y in py[:2]]))
    b.cut(comp, _boxes(b, 'comp_flat', [((0.008, 0.0200, 0.0030), (0, c0 + 0.0290, -0.0142))]))
    b.screw('comp_scr', (0, c0 + 0.0110, -0.0126), axis='-Z', r=0.0019, kind='hex')


@part(id="pdw_stock_fold", name="K5 Side-Folding Polymer Stock", slot="stock", fits=["pdw"],
      mods=dict(recoil=-0.19, spread=-0.10, adsTime=0.06, mobility=-0.04),
      desc="Full-length skeleton stock on a steel side hinge with a rubber butt pad: the steadiest shoulder the K5 "
           "takes, at the cost of bulk.")
def pdw_stock_fold(b):
    _stock_base(b)
    # hinge on the left rear corner: two steel knuckles on the block, one on the stock
    hx, hy = -0.0135, -0.0245
    _cyls(b, 'knuckles', [(0.0062, 0.0130, (hx, hy, z)) for z in (0.0135, -0.0185)], axis='Z', mat='metal', segs=16,
          bevel=0.0006)
    b.cyl('knuckle_mid', 0.0060, 0.0180, (hx, hy, -0.0025), axis='Z', mat='secondary', segs=16, bevel=0.0006)
    b.cyl('hinge_pin', 0.0024, 0.0500, (hx, hy, -0.0025), axis='Z', mat='bare', segs=12, bevel=0.0004)
    # lock button (right) and its fence
    b.tube('lk_fence', 0.0062, 0.0047, 0.0026, (0.0176, -0.0100, 0.0150), axis='X', mat='primary', segs=14)
    b.cyl('lk_btn', 0.0041, 0.0044, (0.0182, -0.0100, 0.0150), axis='X', mat='accent', segs=14, bevel=0.0006)
    # neck
    b.loft('neck', [S(-0.0180, 0.0300, 0.0460, 0.0090, -0.0015), S(-0.0300, 0.0270, 0.0455, 0.0090, -0.0015),
                    S(-0.0460, 0.0235, 0.0450, 0.0080, -0.0015)], mat='secondary', bevel=0.0006, segs=4, interp=1)
    # skeleton body
    out = [(-0.0340, 0.0212), (-0.2000, 0.0230), (-0.2110, 0.0170), (-0.2110, -0.0830), (-0.2020, -0.0900),
           (-0.1800, -0.0900), (-0.0520, -0.0240), (-0.0340, -0.0240)]
    body = b.profile('body', _fillet(out, [0.003, 0.006, 0.004, 0.005, 0.004, 0.012, 0.010, 0.003]), 0.0235,
                     mat='secondary', round=0.0055, bevel=0.0)
    _prof_cut(b, body, [(-0.0820, 0.0075), (-0.1900, 0.0090), (-0.1900, -0.0655), (-0.1760, -0.0725),
                        (-0.0820, -0.0245)], 0.05, r=0.006)
    b.cut(body, _slots(b, 'sling', [(0.0240, 0.0052, 0.05, (0, -0.2005, -0.0200), 'Z', 'X')]))
    b.cut(body, _slots(b, 'body_gr', [(0.0600, 0.0020, 0.0020, (s * 0.01175, -0.1100 - i * 0.012, -0.0470 - i * 0.0061),
                                       'Y', 'X', (-27, 0, 0)) for s in (1, -1) for i in range(1)], segs=3))
    # cheek rest and butt pad
    b.loft('cheek', [S(-0.1880, 0.0250, 0.0100, 0.0045, 0.0218), S(-0.1750, 0.0275, 0.0120, 0.0055, 0.0222),
                     S(-0.1000, 0.0275, 0.0120, 0.0055, 0.0214), S(-0.0860, 0.0250, 0.0100, 0.0045, 0.0208)],
           mat='rubber', segs=4, interp=1)
    pad = b.profile('butt', _fillet([(-0.2085, 0.0225), (-0.2170, 0.0190), (-0.2195, -0.0300), (-0.2170, -0.0870),
                                     (-0.2085, -0.0925)], [0.002, 0.004, 0.02, 0.004, 0.002], 3), 0.0275, mat='rubber',
                    round=0.0050, bevel=0.0)
    b.cut(pad, _boxes(b, 'butt_gr', [((0.040, 0.0030, 0.0016), (0, -0.2190, 0.0100 - i * 0.0085)) for i in range(11)]))
    for s in (1, -1):
        b.screw('bs%d' % s, (s * 0.0166, -0.0095, -0.0100), axis='X' if s > 0 else '-X', r=0.0022, kind='hex')
        b.screw('pd%d' % s, (s * 0.0116, -0.2030, 0.0080), axis='X' if s > 0 else '-X', r=0.0020, kind='torx')
        b.screw('pe%d' % s, (s * 0.0116, -0.2030, -0.0700), axis='X' if s > 0 else '-X', r=0.0020, kind='torx')
    b.text('m_fold', "K5", 0.0040, (0.0118, -0.0620, -0.0020), side='right')


# ---------------------------------------------------------------------------- more magazines
def _bumper(b, zt):
    """Collar that closes the grip base around a magazine that carries on below it. zt = its top face."""
    W, D = MAG_W, MAG_D
    return _vloft(b, 'bumper', [(zt - 0.0110, W + 0.0040, D + 0.0050, 0.0050, 0.0),
                                (zt - 0.0070, LIP_W - 0.0040, LIP_F - LIP_R - 0.0050, 0.0075, GRIP_YO),
                                (zt - 0.0012, LIP_W, LIP_F - LIP_R, 0.0080, GRIP_YO),
                                (zt, LIP_W - 0.0012, LIP_F - LIP_R - 0.0012, 0.0075, GRIP_YO)],
                  mat='secondary', bevel=0.0006, segs=5, interp=1)


@part(id="pdw_mag_drum", name="K5 50-Round Drum Magazine", slot="magazine", fits=["pdw"],
      mods=dict(mobility=-0.10, adsTime=0.12, recoil=-0.05),
      props=dict(magSize=50, reloadTime=2.7, visibleRounds=3),
      desc="Spring-wound 50-round drum on a stick tower: long bursts without a reload, but heavy, slow to seat and "
           "awkward under the grip.")
def pdw_mag_drum(b):
    W, D = MAG_W, MAG_D
    L = GRIP_BOT + 0.0200
    _mag(b, L)
    zt = -GRIP_BOT - 0.0003
    _bumper(b, zt)
    R, T = 0.0470, 0.0400
    yc, zc = 0.0030, -L - R + 0.0150
    # throat between the tower and the drum
    _vloft(b, 'throat', [(zc + 0.0300, T - 0.0040, 0.0700, 0.0060, yc), (zc + 0.0400, W + 0.0090, D + 0.0140, 0.0060, yc * 0.5),
                         (zt - 0.0090, W + 0.0050, D + 0.0060, 0.0050, 0.0)], mat='secondary', bevel=0.0006, segs=4,
           interp=1)
    drum = b.lathe('drum', [(-T / 2, R - 0.0080), (-T / 2 + 0.0012, R - 0.0030), (-T / 2 + 0.0040, R),
                            (T / 2 - 0.0040, R), (T / 2 - 0.0012, R - 0.0030), (T / 2, R - 0.0080)],
                   loc=(0, yc, zc), axis='X', mat='secondary', segs=64)
    # grip lugs round the rim (not under the throat)
    lugs = []
    for k in range(18):
        th = 20.0 * k
        if 55 < th < 125:
            continue
        rt = math.radians(th)
        lugs.append(((T - 0.0090, 0.0090, 0.0030), (0, yc + (R + 0.0003) * math.cos(rt), zc + (R + 0.0003) * math.sin(rt)),
                     (th - 90, 0, 0)))
    _boxes(b, 'lugs', lugs, mat='secondary', bevel=0.0006)
    # face plates, hub and winder
    for s in (1, -1):
        fp = b.lathe('face%d' % s, [(0.0, 0.0360), (0.0012, 0.0350), (0.0016, 0.0200), (0.0030, 0.0180), (0.0034, 0.0100)],
                     loc=(s * (T / 2 - 0.0004), yc, zc), axis='X', rot=(0, 0 if s > 0 else 180, 0), mat='primary', segs=56)
        b.cut(fp, _slots(b, 'spokes', [(0.0110, 0.0040, 0.0030, (s * (T / 2 + 0.0008), yc + 0.0275 * math.cos(math.radians(a)),
                                                               zc + 0.0275 * math.sin(math.radians(a))), 'Z', 'X', (a - 90, 0, 0))
                                       for a in range(0, 360, 45)], segs=4))
        _cyls(b, 'face_scr%d' % s, [(0.0015, 0.0012, (s * (T / 2 + 0.0010), yc + 0.0325 * math.cos(math.radians(a)),
                                                     zc + 0.0325 * math.sin(math.radians(a)))) for a in range(22, 360, 45)],
              mat='bare', segs=8)
    b.cyl('hub', 0.0085, T + 0.0100, (0, yc, zc), axis='X', mat='metal', segs=6, bevel=0.0006)
    b.box('winder', (0.0030, 0.0300, 0.0070), (-(T / 2 + 0.0062), yc, zc), rot=(35, 0, 0), mat='metal', bevel=0.0010)
    b.cyl('winder_knob', 0.0032, 0.0070, (-(T / 2 + 0.0105), yc + 0.0115 * math.cos(math.radians(35)),
                                           zc + 0.0115 * math.sin(math.radians(35))), axis='X', mat='rubber', segs=12,
          bevel=0.0006)
    b.cyl('hub_cap', 0.0050, 0.0016, (T / 2 + 0.0056, yc, zc), axis='X', mat='accent', segs=16, bevel=0.0004)
    b.text('m_50', "50", 0.0050, (T / 2 + 0.0012, yc, zc - 0.0275), side='right')


@part(id="pdw_mag_28c", name="K5 28-Round Clear-Base Magazine", slot="magazine", fits=["pdw"],
      mods=dict(mobility=-0.02, adsTime=0.03),
      props=dict(magSize=28, reloadTime=1.6, visibleRounds=9),
      desc="28-round stick whose exposed lower half is smoked clear polymer, so the remaining stack shows at a glance; "
           "a touch more to swing than the flush magazine.")
def pdw_mag_28c(b):
    W, D = MAG_W, MAG_D
    L = 0.176
    _mag(b, GRIP_BOT + 0.0060)
    zt = -GRIP_BOT - 0.0003
    _bumper(b, zt)
    z0, z1 = zt - 0.0090, -L + 0.0050           # clear section
    _vloft(b, 'clear', [(z1, W + 0.0030, D + 0.0040, 0.0045), (z0, W + 0.0030, D + 0.0040, 0.0045)], mat='window',
           bevel=0.0006, segs=4, interp=0)
    # polymer cage: corner rails front and rear, and a mid band
    for (y, dd) in ((D / 2 + 0.0016, 0.0030), (-D / 2 - 0.0016, 0.0030)):
        b.box('rail%d' % (y > 0), (0.0110, dd, z0 - z1 + 0.004), (0, y, (z0 + z1) / 2), mat='secondary', bevel=0.0008)
    _vloft(b, 'band', [((z0 + z1) / 2 - 0.0020, W + 0.0044, D + 0.0054, 0.0050), ((z0 + z1) / 2 + 0.0020, W + 0.0044, D + 0.0054, 0.0050)],
           mat='secondary', bevel=0.0005, segs=4, interp=0)
    # the stack seen through the base, the follower and its spring
    n = 6
    for i in range(n):
        _round(b, 3 + i, (0.0030 if i % 2 == 0 else -0.0030, 0.0002, z0 - 0.0045 - i * 0.0050))
    zf = z0 - 0.0045 - n * 0.0050 - 0.0010
    b.box('follower2', (0.0140, 0.0340, 0.0032), (0, 0, zf), mat='accent', bevel=0.0005)
    ns = max(2, int((zf - z1 - 0.004) / 0.0042))
    _boxes(b, 'spring', [((0.0120, 0.0330, 0.0011), (0, 0, zf - 0.0035 - k * 0.0042), (0, 9 if k % 2 else -9, 0))
                         for k in range(ns)], mat='bare', bevel=0.0)
    b.text('m_28', "28", 0.0034, (W / 2 + 0.0023, 0.0, (z0 + z1) / 2), side='right')
    _floor(b, -L + 0.0060, W + 0.0070, D + 0.0080, 0.0, h=0.0090)
