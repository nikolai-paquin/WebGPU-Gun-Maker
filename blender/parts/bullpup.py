"""Bullpup platform (group `bullpup`): the Ostrander OB-6 "Lynx", a bullpup assault rifle in 5.9x41 mm (fictional).

The magazine and action sit behind the pistol grip, so a full-length barrel fits in a short weapon.

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    upper    y [-0.395, 0]  z [-0.016, 0.0305], 42 mm wide; rail top surface z = 0.040
    chassis  y [-0.395, 0]  z down to -0.036 (front) / -0.062 (magwell) / -0.086 (butt toe), 47 mm wide
    grip     integral, raked 15 deg, top centre (y, z) = (-0.108, -0.034)
    magwell  centred y = -0.235; feed-lip point (y, z) = (-0.235, -0.022); mouth z = -0.066
    butt     rear face y = -0.395, z [-0.0865, 0.031]; stock socket at its centre (0, -0.395, -0.02775)
Handguards continue the front section: 46 mm wide, top z = 0.0305 (rail on top), bottom z = -0.036.
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

RAKE = 15.0
_R = math.radians(RAKE)
DIR = (-math.sin(_R), -math.cos(_R))        # (y, z) down the grip axis
NRM = (math.cos(_R), -math.sin(_R))         # (y, z) forward, perpendicular to the axis
GP = (-0.108, -0.034)                       # grip top centre (y, z)
GRIP_ROT = (-(90.0 + RAKE), 0, 0)
BODY_L = 0.395
UP_TOP = 0.0305
RAIL_TOP = 0.040
UW = 0.040                                  # upper width
CW = 0.047                                  # chassis width
CT = -0.004                                 # chassis top line
MAG_Y, MAG_Z = -0.235, -0.022
MW_BOT = -0.062
STK_Z = -0.02775
BUTT_W, BUTT_H, BUTT_R = 0.0478, 0.1175, 0.010

HG_W, HG_TOP, HG_BOT = 0.046, 0.0305, -0.036

MAG_HALF = 0.030
MAG_W = 0.0215


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def T(y, top, bot, w, r=0.004, rt=None, rb=None):
    """Loft section given by its top and bottom z."""
    return dict(y=y, w=w, h=top - bot, r=r, z=(top + bot) / 2, x=0.0, rt=rt, rb=rb)


def G3(t, s, x=0.0):
    """Point on the grip: t down the axis from the grip top, s forward of the axis."""
    return (x, GP[0] + t * DIR[0] + s * NRM[0], GP[1] + t * DIR[1] + s * NRM[1])


def G2(t, s):
    return G3(t, s)[1:]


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


def _fillet(pts, r, n=4, min_turn=5.0):
    out = []
    N = len(pts)
    for i in range(N):
        p = Vector(pts[i])
        rr = r[i] if isinstance(r, (list, tuple)) else r
        a, c = Vector(pts[i - 1]), Vector(pts[(i + 1) % N])
        da, dc = a - p, c - p
        if rr <= 0 or da.length < 1e-7 or dc.length < 1e-7:
            out.append((p.x, p.y))
            continue
        if abs(math.pi - da.angle(dc)) < math.radians(min_turn):
            out.append((p.x, p.y))
            continue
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


def _heads(b, name, items, r=0.0019, h=0.0009, mat='metal', segs=8, node=None):
    """Cheap socket-head fasteners in one mesh. items = [(loc, axis)], axis in 'X','-X','Y','-Y','Z','-Z';
    loc = centre of the head's base."""
    bm = bmesh.new()
    prof = [(r, 0.0), (r, h * 0.65), (r * 0.82, h), (r * 0.50, h), (r * 0.42, h * 0.35)]
    for loc, axis in items:
        d = _AX[axis[-1]] * (-1 if axis.startswith('-') else 1)
        u = d.orthogonal().normalized()
        v = d.cross(u)
        o = Vector(loc)
        rings = [[bm.verts.new(o + d * z + (u * math.cos(2 * math.pi * k / segs) + v * math.sin(2 * math.pi * k / segs)) * rr)
                  for k in range(segs)] for (rr, z) in prof]
        for a, c in zip(rings, rings[1:]):
            for k in range(segs):
                j = (k + 1) % segs
                bm.faces.new((a[k], a[j], c[j], c[k]))
        bm.faces.new(rings[-1])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def _prof_cut(b, target, pts, width, x=0.0, r=0.003):
    return b.cut(target, b.profile('pc', _fillet(pts, r), width, loc=(x, 0, 0), bevel=0))


def _ring(a, r, y):
    """Point on a circle of radius r about the bore, angle a degrees from +Z toward +X."""
    ra = math.radians(a)
    return (r * math.sin(ra), y, r * math.cos(ra))


# 5.9x41 cartridge, axis along +Y from the case head (0) to the bullet tip
CASE_LO = [(0.0, 0.0050), (0.0330, 0.0048), (0.0362, 0.0034), (0.0416, 0.0034)]
BULLET_LO = [(0.0410, 0.0030), (0.0462, 0.0030), (0.0535, 0.0005)]
CASE = [(0.0, 0.0050), (0.0012, 0.0050), (0.0013, 0.0042), (0.0026, 0.0042), (0.0031, 0.0051),
        (0.0330, 0.0048), (0.0362, 0.0034), (0.0416, 0.0034)]
BULLET = [(0.0410, 0.0030), (0.0462, 0.0030), (0.0505, 0.0020), (0.0528, 0.0009), (0.0535, 0.0003)]
RND_LEN = 0.0535


def _cartridge(b, i, base, rot=(0, 0, 0), segs=12):
    node = 'round_%d' % i
    lo = segs < 10
    b.lathe('case%d' % i, CASE_LO if lo else CASE, loc=base, rot=rot, mat='brass', segs=segs, node=node)
    b.lathe('bul%d' % i, BULLET_LO if lo else BULLET, loc=base, rot=rot, mat='copper', segs=segs, node=node)


# ---------------------------------------------------------------------------- receiver
GRIP_KEYS = [   # (t, front s, rear s, width, front radius, rear radius)
    (-0.004, 0.0245, -0.0245, 0.0300, 0.006, 0.010),
    (0.012, 0.0225, -0.0235, 0.0300, 0.008, 0.012),
    (0.035, 0.0215, -0.0248, 0.0326, 0.010, 0.014),
    (0.065, 0.0215, -0.0252, 0.0330, 0.010, 0.014),
    (0.088, 0.0225, -0.0242, 0.0320, 0.009, 0.012),
    (0.098, 0.0232, -0.0242, 0.0326, 0.008, 0.011),
]


@part(id="bullpup_receiver", name="Ostrander OB-6 Lynx Receiver", slot="receiver",
      base={"class": "rifle", "action": "auto", "damage": 33, "fireRate": 760, "recoil": 1.05, "spread": 1.1,
            "adsTime": 0.24, "mobility": 1.02, "range": 75, "velocity": 900, "loudness": 1.0,
            "modes": ["auto", "semi"], "caliber": "5.9x41"},
      props=dict(platform="BULLPUP", boltTravel=0.045),
      desc="Bullpup rifle body with the action and magazine behind an integral pistol grip, a full-length top rail "
           "and a swappable butt module: rifle ballistics in a carbine-length package.")
def bullpup_receiver(b):
    # ================= upper (action housing)
    U = dict(r=0.004, rt=0.0090)
    up = b.loft('upper', [T(-0.3945, UP_TOP - 0.0010, -0.016, UW - 0.002, **U), T(-0.3900, UP_TOP, -0.016, UW, **U),
                          T(-0.3800, UP_TOP, -0.016, UW, **U), T(-0.0100, UP_TOP, -0.016, UW, **U),
                          T(-0.0005, UP_TOP, -0.016, UW, **U)], bevel=0.0008, segs=5, interp=0)

    # ejection port (rear right, over the magazine): stepped surround + pocket
    PY0, PY1, PZ0, PZ1 = -0.2640, -0.2060, 0.0005, 0.0175
    b.cut(up, b.profile('port_sur', _fillet([(PY0 - 0.004, PZ0 - 0.003), (PY1 + 0.004, PZ0 - 0.003),
                                              (PY1 + 0.004, PZ1 + 0.003), (PY0 - 0.004, PZ1 + 0.003)], 0.0035, 2),
                        0.003, loc=(UW / 2, 0, 0), bevel=0))
    b.cut(up, b.profile('port', _fillet([(PY0, PZ0), (PY1, PZ0), (PY1, PZ1), (PY0, PZ1)], 0.0028, 2), 0.018,
                        loc=(UW / 2 - 0.003, 0, 0), bevel=0))
    b.loft('deflector', [S(-0.2830, 0.002, 0.016, 0.0008, 0.009, x=0.0212), S(-0.2755, 0.0060, 0.0200, 0.0020, 0.009, x=0.0226),
                         S(-0.2695, 0.0060, 0.0200, 0.0020, 0.009, x=0.0226)], bevel=0.0005, segs=3, interp=1)
    # blanking cover on the left where the port can be swapped over
    _slots(b, 'l_cover', [(0.060, 0.0190, 0.0014, (-UW / 2 - 0.0002, (PY0 + PY1) / 2, 0.0090), 'Y', 'X')],
           mat='metal', bevel=0.0004, segs=5)
    _heads(b, 'lc_scr', [((-UW / 2 - 0.0008, y, 0.0090), '-X') for y in (PY0 + 0.007, PY1 - 0.007)])

    # charging-handle slot (left, forward) and a matching flute on the right
    b.cut(up, _slots(b, 'ch_slot', [(0.104, 0.0056, 0.010, (-UW / 2, -0.1020, 0.0125), 'Y', 'X')]))
    _slots(b, 'r_rib', [(0.1500, 0.0062, 0.0024, (UW / 2, -0.1100, 0.0125), 'Y', 'X')], bevel=0.0005, segs=4)
    _heads(b, 'rr_scr', [((UW / 2 + 0.0011, y, 0.0125), 'X') for y in (-0.1780, -0.0420)], r=0.0018)
    b.box('slot_liner', (0.006, 0.100, 0.0046), (-UW / 2 + 0.0055, -0.1020, 0.0125), mat='metal', bevel=0)
    # gas-vent slashes at the front of the upper
    b.cut(up, _slots(b, 'vents', [(0.0130, 0.0032, 0.006, (s * UW / 2, -0.0170 - i * 0.0085, 0.0130), 'Z', 'X', (-25, 0, 0))
                                  for s in (1, -1) for i in range(3)], segs=3))
    b.rail('top_rail', 0.250, (0, -0.2505, UP_TOP))

    # bolt in the port + forward left charging handle (reciprocate together)
    bolt = b.loft('bolt', [S(PY0 + 0.0005, 0.0090, PZ1 - PZ0 - 0.0010, 0.0018, (PZ0 + PZ1) / 2, x=0.0128),
                           S(PY1 - 0.0005, 0.0090, PZ1 - PZ0 - 0.0010, 0.0018, (PZ0 + PZ1) / 2, x=0.0128)],
                  mat='bare', bevel=0.0, node='anim_bolt', segs=3, interp=0)
    b.cut(bolt, _boxes(b, 'bolt_serr', [((0.002, 0.0012, 0.011), (0.0172, -0.2520 + i * 0.0028, (PZ0 + PZ1) / 2))
                                         for i in range(6)]))
    b.box('extractor', (0.0018, 0.014, 0.0032), (0.0171, -0.2160, 0.0125), mat='metal', bevel=0.0004, node='anim_bolt')
    b.box('ch_arm', (0.0080, 0.011, 0.0044), (-UW / 2 - 0.0020, -0.0600, 0.0125), mat='metal', bevel=0.0006,
          node='anim_bolt')
    knob = b.profile('ch_knob', _fillet([(-0.0680, 0.0050), (-0.0540, 0.0050), (-0.0510, 0.0125), (-0.0540, 0.0200),
                                         (-0.0680, 0.0200)], [0.003, 0.002, 0.003, 0.002, 0.003], 2),
                     0.0090, loc=(-UW / 2 - 0.0090, 0, 0), mat='metal', round=0.0026, bevel=0.0, node='anim_bolt')
    b.cut(knob, _boxes(b, 'ch_grip', [((0.004, 0.0012, 0.017), (-UW / 2 - 0.0138, -0.0650 + i * 0.0030, 0.0125))
                                      for i in range(4)]))

    # cheek cover over the action (the shooter's face rests here)
    ck = b.loft('cheek', [T(-0.3890, 0.0325, 0.0100, 0.0430, rt=0.0105), T(-0.3850, 0.0335, 0.0100, 0.0446, rt=0.0110),
                          T(-0.2820, 0.0335, 0.0100, 0.0446, rt=0.0110), T(-0.2740, 0.0322, 0.0100, 0.0430, rt=0.0100),
                          T(-0.2700, 0.0308, 0.0110, 0.0422, rt=0.0092)], mat='secondary', bevel=0.0006, segs=5,
                 interp=1)
    b.cut(ck, _slots(b, 'ck_gr', [(0.090, 0.0020, 0.0030, (s * 0.0223, -0.3300, 0.0150 + i * 0.0040), 'Y', 'X')
                                  for s in (1, -1) for i in range(2)], segs=3))
    _heads(b, 'ck_scr', [((s * 0.0222, y, 0.0125), 'X' if s > 0 else '-X') for s in (1, -1) for y in (-0.3800, -0.2850)],
           r=0.0020)

    # ================= chassis (pillowed shell: forend block, magwell, butt)
    ch_pts = [(0.0, CT), (0.0, -0.0360), (-0.1860, -0.0360), (-0.1960, MW_BOT), (-0.2740, MW_BOT),
              (-0.2820, -0.0540), (-0.3950, -0.0865), (-0.3950, CT)]
    ch = b.profile('chassis', _fillet(ch_pts, [0, 0.004, 0.006, 0.004, 0.004, 0.006, 0.007, 0]), CW, round=0.0050,
                   bevel=0.0008)
    b.cut(ch, b.box('magwell', (0.0246, 0.0660, 0.080), (0, MAG_Y, -0.0520), bevel=0))
    # recessed side panels on the butt (markings) and slashes ahead of the trigger
    for s in (1, -1):
        b.cut(ch, b.profile('panel', _fillet([(-0.3620, -0.0125), (-0.2900, -0.0125), (-0.2900, -0.0440),
                                              (-0.3620, -0.0640)], 0.0030, 3), 0.003, loc=(s * CW / 2, 0, 0), bevel=0))
    for s in (1, -1):
        b.cut(ch, b.profile('fpanel', _fillet([(-0.1880, -0.0095), (-0.0110, -0.0095), (-0.0110, -0.0250),
                                               (-0.0190, -0.0312), (-0.1800, -0.0312)], 0.0030, 3), 0.0024,
                            loc=(s * CW / 2, 0, 0), bevel=0))
    b.cut(ch, _slots(b, 'slashes', [(0.0135, 0.0034, 0.005, (s * CW / 2, -0.0330 - i * 0.0105, -0.0205), 'Z', 'X',
                                     (-28, 0, 0)) for s in (1, -1) for i in range(5)], segs=3))
    # sling slot through the butt
    b.cut(ch, _slots(b, 'sling', [(0.0220, 0.0062, 0.06, (0, -0.3790, -0.0520), 'Z', 'X')]))
    b.tube('sling_bar', 0.0030, 0.0001, 0.0400, (0, -0.3790, -0.0520), axis='X', mat='metal', segs=12, bevel=0)
    # trigger-linkage cover rib from the grip back to the magwell
    _slots(b, 'link', [(0.0850, 0.0064, 0.0024, (s * (CW / 2 + 0.0002), -0.1500, -0.0130), 'Y', 'X') for s in (1, -1)],
           bevel=0.0005, segs=4)
    _heads(b, 'lk_scr', [((s * (CW / 2 + 0.0013), y, -0.0130), 'X' if s > 0 else '-X') for s in (1, -1)
                         for y in (-0.1860, -0.1140)], r=0.0018)
    _heads(b, 'sh_scr', [((s * CW / 2, y, z), 'X' if s > 0 else '-X') for s in (1, -1)
                         for (y, z) in ((-0.2850, -0.0500), (-0.3800, -0.0740), (-0.1600, -0.0240 + 0.0)) if y < -0.2],
           r=0.0024, h=0.0010)
    # front band (the handguard seats against it) and steel butt end plate
    b.loft('trunnion', [T(-0.0090, UP_TOP + 0.0003, -0.0060, UW + 0.0006, r=0.003, rt=0.0092),
                        T(-0.0075, UP_TOP + 0.0006, -0.0060, UW + 0.0014, r=0.003, rt=0.0095),
                        T(-0.0004, UP_TOP + 0.0006, -0.0060, UW + 0.0014, r=0.003, rt=0.0095)], mat='metal', bevel=0.0005,
           segs=5, interp=0)
    b.loft('end_plate', [S(-0.3955, BUTT_W - 0.0016, BUTT_H - 0.0016, BUTT_R, STK_Z),
                         S(-0.3940, BUTT_W, BUTT_H, BUTT_R, STK_Z), S(-0.3885, BUTT_W, BUTT_H, BUTT_R, STK_Z),
                         S(-0.3870, BUTT_W - 0.0016, BUTT_H - 0.0016, BUTT_R, STK_Z)], mat='metal', bevel=0.0005,
           segs=5, interp=0)

    # magwell mouth collar
    col = _vloft(b, 'mw_collar', [(-0.0665, 0.0486, 0.0800, 0.0080), (-0.0640, 0.0512, 0.0840, 0.0090),
                                  (-0.0545, 0.0512, 0.0840, 0.0090), (-0.0510, 0.0476, 0.0800, 0.0080)],
                 loc=(0, MAG_Y, 0), mat='secondary', bevel=0.0006, segs=5, interp=0)
    b.cut(col, b.box('mw_cut', (0.0246, 0.0660, 0.04), (0, MAG_Y, -0.0600), bevel=0))
    b.cut(col, _slots(b, 'mw_gr', [(0.0500, 0.0022, 0.0030, (s * 0.0256, MAG_Y, -0.0592), 'Y', 'X') for s in (1, -1)],
                      segs=3))
    # magazine release paddle behind the magwell, bolt release on the left
    pad = b.profile('mag_rel', _fillet([(-0.2790, -0.0560), (-0.2790, -0.0690), (-0.3040, -0.0760), (-0.3075, -0.0715),
                                        (-0.2880, -0.0640), (-0.2880, -0.0560)], [0, 0.003, 0.002, 0.002, 0.004, 0], 3),
                    0.0170, mat='metal', round=0.0020, bevel=0.0)
    b.cut(pad, _boxes(b, 'mr_serr', [((0.020, 0.0011, 0.0030), (0, -0.2930 - i * 0.0030, -0.0735 - i * 0.00085),
                                      (16, 0, 0)) for i in range(4)]))
    b.tube('br_fence', 0.0066, 0.0050, 0.0030, (-CW / 2 + 0.0002, -0.2800, -0.0300), axis='X', mat='primary', segs=12, bevel=0)
    b.cyl('bolt_rel', 0.0043, 0.0044, (-CW / 2 - 0.0004, -0.2800, -0.0300), axis='X', mat='metal', segs=16, bevel=0.0006)

    # ================= integral grip
    gloc = (0, GP[0], GP[1])
    grip = b.loft('grip', [gsec(*k) for k in GRIP_KEYS], loc=gloc, rot=GRIP_ROT, segs=5, interp=2)
    b.loft('grip_cap', [gsec(0.0970, 0.0236, -0.0246, 0.0332, 0.008, 0.011), gsec(0.1000, 0.0236, -0.0246, 0.0332, 0.008, 0.011),
                        gsec(0.1025, 0.0220, -0.0230, 0.0308, 0.008, 0.011)], loc=gloc, rot=GRIP_ROT, mat='secondary',
           bevel=0.0005, segs=5, interp=0)
    gp = [G2(0.0240, 0.0090), G2(0.0320, 0.0160), G2(0.0880, 0.0170), G2(0.0880, -0.0185), G2(0.0240, -0.0175)]
    b.profile('grip_panel', _fillet(gp, [0.003, 0.004, 0.005, 0.005, 0.005], 3), 0.0346, mat='rubber', round=0.0032,
              bevel=0.0)
    _boxes(b, 'grip_ribs', [((0.0362, 0.0260 if i else 0.0180, 0.0022), G3(0.0340 + i * 0.0085, -0.0010 if i else -0.0050),
                             (-RAKE, 0, 0)) for i in range(7)], mat='rubber', bevel=0.0)
    b.cut(grip, _boxes(b, 'g_front', [((0.024, 0.0030, 0.0020), G3(0.0500 + i * 0.0090, 0.0218), (-RAKE, 0, 0))
                                      for i in range(4)]))
    _boxes(b, 'g_back', [((0.017, 0.0022, 0.0030), G3(0.030 + i * 0.0064, -0.0248), (-RAKE, 0, 0))
                         for i in range(9)], mat='rubber', bevel=0.0)
    b.profile('tang', _fillet([(-0.1640, -0.0350), (-0.1290, -0.0350), G2(0.0300, -0.0225), G2(0.0290, -0.0262),
                               (-0.1470, -0.0460), (-0.1540, -0.0385)], [0.002, 0, 0, 0.002, 0.010, 0.006], 4),
              0.0230, round=0.0040, bevel=0.0006)
    b.cyl('grip_pin', 0.0016, 0.0338, G3(0.0920, -0.0190), axis='X', mat='bare', segs=12, bevel=0)

    # trigger guard and trigger
    tg_out = [(-0.0240, -0.0340), (-0.0240, -0.0520), (-0.0380, -0.0700), (-0.1000, -0.0700), (-0.1000, -0.0340)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.004, 0.008, 0, 0]), 0.0125, round=0.0028, bevel=0.0007)
    _prof_cut(b, guard, [(-0.0295, -0.0300), (-0.0295, -0.0505), (-0.0405, -0.0652), (-0.1100, -0.0652),
                         (-0.1100, -0.0300)], 0.03, r=0.005)
    trig = [(-0.0580, -0.0350), (-0.0665, -0.0350), (-0.0685, -0.0440), (-0.0675, -0.0520), (-0.0625, -0.0585),
            (-0.0585, -0.0595), (-0.0605, -0.0540), (-0.0615, -0.0460), (-0.0585, -0.0385)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0058, mat='metal', round=0.0010, bevel=0.0004)

    # pins: front takedown (raised bosses), trigger-pack pins in the butt panels
    _cyls(b, 'boss', [(0.0048, 0.0030, (s * (CW / 2 - 0.0002), -0.0200, -0.0180)) for s in (1, -1)], mat='primary',
          segs=14, bevel=0.0004)
    _cyls(b, 'pins', [(0.0026, CW + 0.0022, (0, -0.0200, -0.0180)), (0.0024, CW - 0.0018, (0, -0.3010, -0.0370)),
                      (0.0024, CW - 0.0018, (0, -0.3480, -0.0500))], mat='bare', segs=12)
    # ambi selector above the grip
    sel = [(-0.1200, -0.0283), (-0.1070, -0.0275), (-0.1025, -0.0250), (-0.1070, -0.0225), (-0.1200, -0.0227)]
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0054, 0.0044, (s * (CW / 2 + 0.0003), -0.1180, -0.0255), axis='X', mat='metal',
              segs=12, bevel=0.0005)
        b.profile('sel_lever%d' % s, _fillet(sel, 0.0012, 2), 0.0026, loc=(s * (CW / 2 + 0.0034), 0, 0), mat='metal',
                  bevel=0.0005)
        sd = 'right' if s > 0 else 'left'
        x = s * (CW / 2 - 0.0012)
        b.text('m_safe%d' % s, "S", 0.0030, (x, -0.0965, -0.0255), side=sd)
        b.text('m_semi%d' % s, "1", 0.0030, (x, -0.1010, -0.0180), side=sd)
        b.text('m_auto%d' % s, "A", 0.0030, (x, -0.1360, -0.0262), side=sd)
    b.cyl('sel_dot', 0.0011, 0.0008, (-CW / 2 + 0.0010, -0.0965, -0.0200), axis='X', mat='accent', segs=10, bevel=0)

    # markings (panel floor is 1.5 mm below the shell)
    px = CW / 2 - 0.0015
    b.text('m_model', "OSTRANDER OB-6", 0.0042, (px, -0.3270, -0.0215), side='right')
    b.text('m_cal', "5.9x41", 0.0030, (px, -0.3300, -0.0315), side='right')
    b.text('m_name', "LYNX", 0.0052, (-px, -0.3270, -0.0225), side='left')
    b.text('m_serial', "OB61187", 0.0027, (-px, -0.3300, -0.0335), side='left')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['bullpup'], default='bullpup_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['bullpup'], default='bullpup_hg_std')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['bullpup'], default='bullpup_mag_30')
    b.socket('stock', (0, -BODY_L, STK_Z), slot='stock', tags=['bullpup'], default='bullpup_butt_slim')
    b.socket('optic', (0, -0.120, RAIL_TOP), slot='optic', tags=['pic'], default='opt_holo')
    b.fx('eject', (0.024, -0.235, 0.009))
    b.fx('sight', (0, -0.200, RAIL_TOP + 0.012))
    b.fx('hand_r', G3(0.052, 0.0), rot=(-RAKE, 0, 0))


# ---------------------------------------------------------------------------- barrels
def _barrel(b, L, gas_y, heavy=False, default=None):
    r_body = 0.0122 if heavy else 0.0094
    r_front = 0.0122 if heavy else 0.0102
    nut = b.lathe('nut', [(0.0, 0.0140), (0.0012, 0.0154), (0.0188, 0.0154), (0.0200, 0.0142)], mat='metal', segs=32)
    b.cut(nut, _slots(b, 'nut_fl', [(0.014, 0.0040, 0.0030, _ring(a, 0.0154, 0.010), 'Y', 'Z', (0, a, 0))
                                    for a in range(0, 360, 45)]))
    pts = [(0.0, 0.0124), (0.0200, 0.0130), (0.0420, 0.0130), (0.0540, r_body), (gas_y + 0.0255, r_body),
           (gas_y + 0.0270, r_front)]
    if heavy:
        pts += [(L - 0.046, r_front), (L - 0.030, 0.0108), (L - 0.0165, 0.0108)]
    else:
        pts += [(L - 0.0165, r_front)]
    pts += [(L - 0.0155, 0.0094), (L - 0.0145, 0.0090)]
    y = L - 0.0140
    while y < L - 0.0020:                       # thread crests
        pts += [(y, 0.0085), (y + 0.0005, 0.0090)]
        y += 0.0012
    pts += [(L - 0.0012, 0.0090), (L - 0.0004, 0.0087), (L, 0.0080)]
    bar = b.lathe('barrel', pts, mat='metal', segs=28)
    if heavy:
        fl = []
        for (y0, y1) in ((0.064, gas_y - 0.012), (gas_y + 0.040, L - 0.056)):
            for k in range(6):
                a = k * 60 + 30
                fl.append((y1 - y0, 0.0044, 0.0036, _ring(a, r_body, (y0 + y1) / 2), 'Y', 'Z', (0, a, 0)))
        b.cut(bar, _slots(b, 'flutes', fl, segs=5))
    b.cut(bar, b.cyl('bore', 0.0031, 0.03, (0, L - 0.010, 0)))
    # gas block with its piston tube running back into the receiver
    gw = 2 * r_body + 0.0064
    zb, zt = -r_body - 0.0032, 0.0166
    gh, gz = zt - zb, (zt + zb) / 2
    gb = b.loft('gas_block', [dict(y=gas_y, w=gw - 0.003, h=gh - 0.003, z=gz, rt=0.006, rb=gw / 2 - 0.002),
                              dict(y=gas_y + 0.0018, w=gw, h=gh, z=gz, rt=0.0065, rb=gw / 2 - 0.0005),
                              dict(y=gas_y + 0.0202, w=gw, h=gh, z=gz, rt=0.0065, rb=gw / 2 - 0.0005),
                              dict(y=gas_y + 0.0220, w=gw - 0.003, h=gh - 0.003, z=gz, rt=0.006, rb=gw / 2 - 0.002)],
                  mat='metal', bevel=0.0004, interp=1)
    b.cut(gb, _slots(b, 'gb_sl', [(0.012, 0.0040, 0.004, (sx * gw / 2, gas_y + 0.011, 0.0088), 'Y', 'X')
                                  for sx in (1, -1)]))
    for yy in (gas_y + 0.0060, gas_y + 0.0160):
        b.screw('gb_sc%d' % int(yy * 1e4), (0, yy, zb), axis='-Z', r=0.0021, height=0.0010, mat='bare')
    b.cyl('gb_pin', 0.0012, gw + 0.0006, (0, gas_y + 0.0045, 0.0122), axis='X', mat='bare', segs=10)
    b.cyl('gas_tube', 0.0036, gas_y + 0.004, (0, gas_y / 2, 0.0122), mat='bare', segs=14, bevel=0)
    b.cyl('gas_plug', 0.0046, 0.0050, (0, gas_y + 0.0235, 0.0122), mat='metal', segs=6, bevel=0.0004)
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=default)
    b.fx('muzzle', (0, L, 0))
    return bar


@part(id="bullpup_barrel_short", name="OB-6 390 mm Carbine Barrel", slot="barrel", fits=["bullpup"],
      mods=dict(range=-0.14, velocity=-0.06, recoil=0.05, loudness=0.07, mobility=0.04, adsTime=-0.04),
      desc="Cut-down barrel that barely clears the forend: very handy indoors, louder and softer-hitting at range.")
def bullpup_barrel_short(b):
    _barrel(b, 0.200, 0.085, default='mz_compensator')


@part(id="bullpup_barrel_std", name="OB-6 470 mm Service Barrel", slot="barrel", fits=["bullpup"], mods={},
      desc="Full rifle-length chrome-lined barrel with a short-stroke gas block: the balanced default.")
def bullpup_barrel_std(b):
    _barrel(b, 0.280, 0.112, default='mz_flash_hider')
    # bayonet / grenade ring behind the threads
    b.lathe('ring', [(0.2260, 0.0102), (0.2270, 0.0116), (0.2330, 0.0116), (0.2340, 0.0102)], mat='metal', segs=28)


@part(id="bullpup_barrel_long", name="OB-6 555 mm Fluted Heavy Barrel", slot="barrel", fits=["bullpup"],
      mods=dict(range=0.18, velocity=0.06, spread=-0.10, recoil=-0.05, mobility=-0.06, adsTime=0.07),
      desc="Long fluted heavy-profile barrel for the marksman role: flatter and steadier, noticeably nose-heavy.")
def bullpup_barrel_long(b):
    _barrel(b, 0.365, 0.130, heavy=True, default='mz_brake')


# ---------------------------------------------------------------------------- handguards
# Two tiers that carry on the receiver's lines: a narrow upper housing under the rail and a wider lower shell.
HU_W = 0.0410
HL_W = 0.0474
HL_X = HL_W / 2
HL_Z = -0.0190        # height of the side accessory slots on the lower shell


def _hg_upper(b, L, mat='primary', y0=0.0005, bot=-0.010):
    return b.loft('hg_up', [T(y0, HG_TOP, bot, HU_W - 0.0010, r=0.003, rt=0.0090), T(y0 + 0.0025, HG_TOP, bot, HU_W, r=0.003, rt=0.0090),
                            T(L - 0.0040, HG_TOP, bot, HU_W, r=0.003, rt=0.0090),
                            T(L, HG_TOP - 0.0010, bot, HU_W - 0.0024, r=0.003, rt=0.0085)], mat=mat, bevel=0.0007,
                  segs=5, interp=0)


def _hg_cavity(b, bodies, L, w=0.0364, top=0.0195, bot=-0.0270, nose=None):
    for body in bodies:
        secs = [T(-0.01, top, bot, w, r=0.013), T(L - 0.050, top, bot, w, r=0.013),
                T(L + 0.01, top, bot if nose is None else nose, w, r=0.013)]
        b.cut(body, b.loft('cav', secs, interp=0, segs=6))


def _hg_clamp(b, mat='metal'):
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('hg_sa%d' % sx, (sx * HL_X, 0.0100, -0.0120), axis=ax, r=0.0024, height=0.0012, mat=mat)
    _heads(b, 'hg_hd', [((sx * HL_X, 0.0100, -0.0270), ax) for sx, ax in ((1, 'X'), (-1, '-X'))] +
           [((sx * HU_W / 2, 0.0100, 0.0120), ax) for sx, ax in ((1, 'X'), (-1, '-X'))], r=0.0022, h=0.0011, mat=mat)


def _hg_shield(b, L, y0=0.004, bot=-0.0255):
    """Thin steel heat shield inside the shell so the accessory slots do not show daylight."""
    sh = b.loft('shield', [T(y0, 0.0170, bot, 0.0352, r=0.012), T(L, 0.0170, bot, 0.0352, r=0.012)], mat='metal',
                segs=4, interp=0)
    b.cut(sh, b.loft('shc', [T(y0 - 0.01, 0.0162, bot + 0.0010, 0.0336, r=0.0112), T(L + 0.01, 0.0162, bot + 0.0010, 0.0336, r=0.0112)],
                     segs=4, interp=0))
    return sh


def _hg_sockets(b, mid, bot, side_x=HL_X, side_z=HL_Z, optic_y=None):
    b.socket('rail_bottom', (0, mid, bot), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-side_x, mid, side_z), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (side_x, mid, side_z), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    if optic_y is not None:
        b.socket('optic_front', (0, optic_y, HG_TOP + 0.0095), slot='optic', tags=['pic'])


@part(id="bullpup_hg_std", name="OB-6 Slotted Alloy Forend", slot="handguard", fits=["bullpup"], mods={},
      desc="185 mm alloy forend with accessory slots on three faces and a top rail level with the receiver's.")
def bullpup_hg_std(b):
    L = 0.185
    up = _hg_upper(b, L)
    lo = b.loft('hg_lo', [T(0.0005, CT, HG_BOT, HL_W - 0.0010, r=0.0080, rt=0.0050), T(0.0030, CT, HG_BOT - 0.0005, HL_W, r=0.0085, rt=0.0050),
                          T(L - 0.0460, CT, HG_BOT - 0.0005, HL_W, r=0.0085, rt=0.0050),
                          T(L - 0.0200, CT, -0.0300, HL_W - 0.0008, r=0.0085, rt=0.0050),
                          T(L - 0.0050, CT, -0.0235, HL_W - 0.0030, r=0.0080, rt=0.0050),
                          T(L, CT - 0.0010, -0.0215, HL_W - 0.0060, r=0.0075, rt=0.0045)], bevel=0.0008, segs=5, interp=1)
    _hg_cavity(b, (up, lo), L, nose=-0.0150)
    ys = [0.046, 0.088, 0.130]
    sl = []
    for i, yc in enumerate(ys):
        sl += [(0.032, 0.0070, 0.012, (s * HL_X, yc, HL_Z), 'Y', 'X') for s in (1, -1)]
        sl += [(0.032, 0.0070, 0.022, (0, yc, HG_BOT), 'Y', 'Z')]
    b.cut(lo, _slots(b, 'hg_slots', sl, segs=4))
    # thumb groove along the shoulder of the shell, cooling slots through the upper housing
    b.cut(lo, _slots(b, 'hg_flute', [(0.1100, 0.0030, 0.0020, (s * HL_X, 0.0880, -0.0095), 'Y', 'X') for s in (1, -1)],
                     segs=3))
    b.cut(up, _slots(b, 'hg_vents', [(0.0200, 0.0052, 0.012, (s * HU_W / 2, 0.0340 + k * 0.0290, 0.0090), 'Y', 'X')
                                     for s in (1, -1) for k in range(5)], segs=3))
    _hg_shield(b, L - 0.030)
    b.rail('hg_rail', 0.180, (0, 0.0003, HG_TOP))
    _hg_clamp(b)
    b.cyl('hg_qd', 0.0062, 0.0030, (-HL_X - 0.0004, 0.1640, -0.0130), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('hg_qd_in', 0.0031, 0.0034, (-HL_X - 0.0006, 0.1640, -0.0130), axis='X', mat='secondary', segs=12)
    _hg_sockets(b, ys[1], HG_BOT - 0.0005, optic_y=0.120)
    b.fx('hand_l', (0, 0.085, HG_BOT - 0.0005))


@part(id="bullpup_hg_short", name="OB-6 Compact Polymer Forend", slot="handguard", fits=["bullpup"],
      mods=dict(mobility=0.03, adsTime=-0.03, recoil=0.04),
      desc="130 mm moulded forend with a hand-stop lip under a slashed steel heat shield: light and fast, with less "
           "to hold onto.")
def bullpup_hg_short(b):
    L = 0.130
    BEL = -0.0385
    up = _hg_upper(b, L - 0.006, mat='metal')
    lo = b.loft('hg_lo', [T(0.0005, CT, HG_BOT, HL_W - 0.0010, r=0.0080, rt=0.0050), T(0.0040, CT, -0.0368, HL_W, r=0.0090, rt=0.0050),
                          T(0.0200, CT + 0.0010, BEL, HL_W + 0.0010, r=0.0105, rt=0.0055),
                          T(0.0840, CT + 0.0010, BEL, HL_W + 0.0010, r=0.0105, rt=0.0055),
                          T(0.0980, CT + 0.0006, -0.0450, HL_W, r=0.0105, rt=0.0055),
                          T(0.1100, CT, -0.0520, HL_W - 0.0016, r=0.0105, rt=0.0050),
                          T(0.1180, CT, -0.0505, HL_W - 0.0030, r=0.0100, rt=0.0050),
                          T(0.1250, CT - 0.0010, -0.0330, HL_W - 0.0050, r=0.0095, rt=0.0045),
                          T(L, CT - 0.0020, -0.0260, HL_W - 0.0080, r=0.0090, rt=0.0040)], mat='secondary', bevel=0.0008,
                 segs=5, interp=1)
    _hg_cavity(b, (up, lo), L, bot=-0.0240, nose=-0.0200)
    sl = [(0.032, 0.0070, 0.012, (s * (HL_X + 0.0005), 0.052, -0.0150), 'Y', 'X') for s in (1, -1)]
    sl += [(0.032, 0.0070, 0.032, (0, 0.052, BEL), 'Y', 'Z')]
    b.cut(lo, _slots(b, 'hg_slots', sl, segs=4))
    b.cut(up, _slots(b, 'hg_vents', [(0.0150, 0.0042, 0.012, (s * HU_W / 2, 0.0260 + k * 0.0150, 0.0100), 'Z', 'X', (-28, 0, 0))
                                     for s in (1, -1) for k in range(6)], segs=3))
    _hg_shield(b, L - 0.030, bot=-0.0228)
    # finger ribs on the belly, rubber face on the hand stop
    _slots(b, 'ribs', [(0.0560, 0.0026, HL_W + 0.0026, (0, 0.0500, -0.0245 - k * 0.0046), 'Y', 'X') for k in range(3)],
           mat='secondary', bevel=0.0005, segs=3)
    _slots(b, 'lip_pad', [(0.0300, 0.0120, 0.0030, (0, 0.0990, -0.0462), 'X', 'Z', (-27, 0, 0))], mat='rubber',
           bevel=0.0006, segs=4)
    b.rail('hg_rail', 0.110, (0, 0.0003, HG_TOP))
    _hg_clamp(b)
    _hg_sockets(b, 0.052, BEL, side_x=HL_X + 0.0005, side_z=-0.0150, optic_y=0.070)
    b.fx('hand_l', (0, 0.058, BEL))


@part(id="bullpup_hg_long", name="OB-6 Extended Vented Forend", slot="handguard", fits=["bullpup"],
      mods=dict(recoil=-0.04, spread=-0.04, mobility=-0.04, adsTime=0.04),
      desc="250 mm stepped forend that necks down to a vented tube: a longer support grip and sight base, more weight "
           "out front.")
def bullpup_hg_long(b):
    L = 0.250
    SW, SB = 0.0440, -0.0275                     # slim tube width / bottom
    HW = SW / 2
    up = _hg_upper(b, 0.0700)
    lo = b.loft('hg_lo', [T(0.0005, CT, HG_BOT, HL_W - 0.0010, r=0.0080, rt=0.0050), T(0.0030, CT, HG_BOT - 0.0005, HL_W, r=0.0085, rt=0.0050),
                          T(0.0520, CT, HG_BOT - 0.0005, HL_W, r=0.0085, rt=0.0050),
                          T(0.0700, CT, -0.0300, HL_W - 0.0010, r=0.0085, rt=0.0050),
                          T(0.0860, CT - 0.0040, -0.0240, HL_W - 0.0050, r=0.0080, rt=0.0050)], bevel=0.0008, segs=5, interp=1)
    slim = dict(top=HG_TOP, bot=SB, w=SW, r=0.0125)
    tube = b.loft('hg_tube', [T(0.0560, HG_TOP, SB + 0.0020, SW - 0.0030, r=0.0120), T(0.0600, **slim), T(L - 0.0120, **slim),
                              T(L - 0.0030, HG_TOP, SB + 0.0015, SW - 0.0020, r=0.0120),
                              T(L, HG_TOP - 0.0008, SB + 0.0035, SW - 0.0050, r=0.0110)], bevel=0.0008, segs=6, interp=0)
    _hg_cavity(b, (up, lo, tube), L, bot=-0.0225)
    ys = [0.112, 0.154, 0.196]
    sl = []
    for yc in ys:
        sl += [(0.032, 0.0070, 0.012, (s * HW, yc, -0.0040), 'Y', 'X') for s in (1, -1)]
        sl += [(0.032, 0.0070, 0.014, (0, yc, SB), 'Y', 'Z')]
    sl += [(0.0160, 0.0050, 0.012, (s * HW, 0.0910 + k * 0.0210, 0.0140), 'Y', 'X') for s in (1, -1) for k in range(7)]
    b.cut(tube, _slots(b, 'hg_slots', sl, segs=3))
    _hg_shield(b, L - 0.020, bot=-0.0212)
    b.cut(lo, _slots(b, 'hg_win', [(0.0300, 0.0080, 0.012, (s * HL_X, 0.0380, -0.0200), 'Y', 'X') for s in (1, -1)]))
    b.cut(up, _slots(b, 'hg_vents', [(0.0160, 0.0050, 0.012, (s * HU_W / 2, 0.0280 + k * 0.0210, 0.0140), 'Y', 'X')
                                     for s in (1, -1) for k in range(2)], segs=3))
    b.rail('hg_rail', 0.240, (0, 0.0003, HG_TOP))
    # front cap ring
    cap = b.loft('cap', [T(L - 0.0100, HG_TOP + 0.0004, SB - 0.0006, SW + 0.0012, r=0.0130),
                         T(L - 0.0085, HG_TOP + 0.0010, SB - 0.0014, SW + 0.0026, r=0.0135),
                         T(L - 0.0030, HG_TOP + 0.0010, SB - 0.0014, SW + 0.0026, r=0.0135),
                         T(L - 0.0015, HG_TOP + 0.0004, SB - 0.0006, SW + 0.0012, r=0.0130)], mat='metal', bevel=0.0005,
                 segs=5, interp=0)
    b.cut(cap, b.loft('capc', [T(L - 0.02, 0.0195, -0.0225, 0.0364, r=0.013), T(L + 0.01, 0.0195, -0.0225, 0.0364, r=0.013)],
                      interp=0))
    _hg_clamp(b)
    _heads(b, 'cap_hd', [((s * (SW / 2 + 0.0013), L - 0.0058, -0.0180), 'X' if s > 0 else '-X') for s in (1, -1)],
           r=0.0021, h=0.0010)
    _hg_sockets(b, ys[1], SB, side_x=HW, side_z=-0.0040, optic_y=0.190)
    b.fx('hand_l', (0, 0.140, SB))


# ---------------------------------------------------------------------------- butt modules (slot `stock`)
def _butt_plate(b, t=0.0050, mat='primary'):
    """Mounting plate that seats on the receiver's steel end plate; front face at y = 0."""
    pl = b.loft('plate', [S(-t, BUTT_W + 0.0010, BUTT_H + 0.0010, BUTT_R + 0.0005), S(-t + 0.0012, BUTT_W + 0.0016, BUTT_H + 0.0016, BUTT_R + 0.0008),
                          S(-0.0012, BUTT_W + 0.0016, BUTT_H + 0.0016, BUTT_R + 0.0008), S(0.0, BUTT_W, BUTT_H, BUTT_R)],
                mat=mat, bevel=0.0005, segs=5, interp=0)
    return pl


@part(id="bullpup_butt_slim", name="OB-6 Slim Butt Pad", slot="stock", fits=["bullpup"], mods={},
      desc="Thin ribbed rubber pad on a flat plate: keeps the rifle as short as it can be.")
def bullpup_butt_slim(b):
    _butt_plate(b, 0.0050)
    pad = b.loft('pad', [S(-0.0160, BUTT_W - 0.0080, BUTT_H - 0.0080, BUTT_R), S(-0.0135, BUTT_W - 0.0010, BUTT_H - 0.0010, BUTT_R + 0.0010),
                         S(-0.0070, BUTT_W + 0.0008, BUTT_H + 0.0008, BUTT_R + 0.0008), S(-0.0045, BUTT_W, BUTT_H, BUTT_R)],
                 mat='rubber', bevel=0.0, segs=5, interp=1)
    b.cut(pad, _boxes(b, 'pad_gr', [((0.060, 0.0030, 0.0022), (0, -0.0160, -0.0440 + i * 0.0080)) for i in range(12)]))
    b.cut(pad, _slots(b, 'pad_side', [(0.0700, 0.0020, 0.0020, (s * (BUTT_W / 2 + 0.0004), -0.0090, 0.0), 'Z', 'X')
                                      for s in (1, -1)], segs=3))
    for z in (0.0330, -0.0330):
        b.cut(pad, b.cyl('scr_hole', 0.0042, 0.010, (0, -0.0150, z), axis='Y', segs=16))
        b.screw('scr%d' % int(z * 1e3), (0, -0.0120, z), axis='-Y', r=0.0030, height=0.0014, kind='hex')


@part(id="bullpup_butt_riser", name="OB-6 Adjustable Cheek Riser Butt", slot="stock", fits=["bullpup"],
      mods=dict(recoil=-0.08, spread=-0.05, adsTime=0.04, mobility=-0.03),
      desc="Thick recoil pad with a hooked toe and a height-adjustable cheek riser over the action: locks the rifle "
           "into the shoulder for magnified optics, at the cost of length and weight.")
def bullpup_butt_riser(b):
    _butt_plate(b, 0.0050)
    # spacer block with lightening slots
    sp = b.loft('spacer', [S(-0.0180, BUTT_W - 0.0030, BUTT_H - 0.0010, BUTT_R), S(-0.0160, BUTT_W, BUTT_H + 0.0010, BUTT_R),
                           S(-0.0060, BUTT_W, BUTT_H + 0.0010, BUTT_R), S(-0.0045, BUTT_W - 0.0030, BUTT_H - 0.0020, BUTT_R)],
                mat='primary', bevel=0.0006, segs=5, interp=0)
    b.cut(sp, _slots(b, 'sp_sl', [(0.0260, 0.0056, 0.0040, (s * BUTT_W / 2, -0.0110, z), 'Z', 'X')
                                  for s in (1, -1) for z in (0.0300, -0.0060, -0.0380)], segs=4))
    # thick pad, toe hooked down and back
    pad = b.loft('pad', [S(-0.0450, BUTT_W - 0.0100, BUTT_H - 0.0020, 0.0120, -0.0060),
                         S(-0.0410, BUTT_W - 0.0010, BUTT_H + 0.0090, 0.0115, -0.0060),
                         S(-0.0300, BUTT_W + 0.0016, BUTT_H + 0.0100, 0.0110, -0.0050),
                         S(-0.0210, BUTT_W + 0.0016, BUTT_H + 0.0040, 0.0105, -0.0020),
                         S(-0.0175, BUTT_W - 0.0010, BUTT_H, BUTT_R, 0.0)], mat='rubber', bevel=0.0, segs=5, interp=1)
    b.cut(pad, _boxes(b, 'pad_gr', [((0.060, 0.0050, 0.0024), (0, -0.0450, -0.0560 + i * 0.0090)) for i in range(12)]))
    b.cut(pad, _slots(b, 'pad_vent', [(0.0180, 0.0060, 0.06, (0, -0.0310, z), 'Z', 'X') for z in (0.0330, 0.0, -0.0330)],
                      segs=5))
    for s in (1, -1):
        b.screw('sp_sc%d' % s, (s * BUTT_W / 2, -0.0110, 0.0120), axis='X' if s > 0 else '-X', r=0.0024, kind='hex')
        b.screw('sp_sd%d' % s, (s * BUTT_W / 2, -0.0110, -0.0220), axis='X' if s > 0 else '-X', r=0.0024, kind='hex')
    # cheek riser saddle over the receiver top (receiver top is at z = 0.0583 here)
    zr = -STK_Z                                  # receiver bore height in this part's space
    top, bot = zr + 0.0500, zr + 0.0030
    sad = b.loft('saddle', [T(-0.0020, top - 0.0040, bot, 0.0520, r=0.003, rt=0.0150), T(0.0060, top, bot, 0.0546, r=0.003, rt=0.0170),
                            T(0.0950, top, bot, 0.0546, r=0.003, rt=0.0170), T(0.1100, top - 0.0030, bot + 0.0040, 0.0536, r=0.003, rt=0.0160),
                            T(0.1200, top - 0.0100, bot + 0.0100, 0.0516, r=0.003, rt=0.0140)], mat='secondary',
                 bevel=0.0006, segs=6, interp=1)
    b.cut(sad, b.loft('sad_cav', [T(-0.02, zr + 0.0348, zr - 0.02, 0.0458, r=0.001, rt=0.0112),
                                  T(0.14, zr + 0.0348, zr - 0.02, 0.0458, r=0.001, rt=0.0112)], interp=0, segs=5))
    b.cut(sad, _slots(b, 'sad_sl', [(0.0200, 0.0052, 0.0080, (s * 0.0273, y, zr + 0.0180), 'Z', 'X')
                                    for s in (1, -1) for y in (0.0280, 0.0820)], segs=5))
    # height-lock thumbwheels in the slots, rubber comb on top
    for s in (1, -1):
        for y in (0.0280, 0.0820):
            b.cyl('knob%d_%d' % (s, int(y * 1e3)), 0.0068, 0.0046, (s * 0.0285, y, zr + 0.0150), axis='X', mat='metal',
                  segs=10, bevel=0.0006)
            b.cyl('stud%d_%d' % (s, int(y * 1e3)), 0.0022, 0.0080, (s * 0.0260, y, zr + 0.0150), axis='X', mat='bare',
                  segs=10, bevel=0)
    comb = b.loft('comb', [T(0.0100, top + 0.0022, top - 0.0100, 0.0440, r=0.002, rt=0.0150),
                           T(0.0160, top + 0.0030, top - 0.0100, 0.0470, r=0.002, rt=0.0160),
                           T(0.0900, top + 0.0030, top - 0.0100, 0.0470, r=0.002, rt=0.0160),
                           T(0.1000, top + 0.0016, top - 0.0100, 0.0440, r=0.002, rt=0.0150)], mat='rubber', bevel=0.0,
                  segs=6, interp=1)
    b.text('m_h', "1 2 3 4", 0.0026, (0.0274, 0.0550, zr + 0.0180), side='right')


# ---------------------------------------------------------------------------- magazines
class MagCurve:
    """Centreline straight for s0, then a circular arc of radius R curving forward (+Y)."""
    def __init__(self, s0, R):
        self.s0, self.R = s0, R

    def theta(self, s):
        return max(0.0, (s - self.s0) / self.R)

    def pt(self, s, d):
        if s <= self.s0:
            return (d, -s)
        th = (s - self.s0) / self.R
        cy, cz = self.R - self.R * math.cos(th), -self.s0 - self.R * math.sin(th)
        return (cy + d * math.cos(th), cz + d * math.sin(th))

    def band(self, sa, sb, da, db, step=0.008):
        n = max(1, int(math.ceil((sb - sa) / step)))
        ss = [sa + (sb - sa) * k / n for k in range(n + 1)]
        return [self.pt(s, db) for s in ss] + [self.pt(s, da) for s in reversed(ss)]


def _mag_rounds(b, c, n, x_off=0.0026, s_first=0.0016, pitch=0.0052):
    for i in range(n):
        s = s_first + i * pitch
        th = c.theta(s)
        cy, cz = c.pt(s, 0.0)
        half = RND_LEN / 2 - 0.0005
        by, bz = cy - half * math.cos(th), cz - half * math.sin(th)
        x = x_off if i % 2 == 0 else -x_off
        _cartridge(b, i, (x, by, bz), rot=(math.degrees(th), 0, 0), segs=12 if i < 2 else 6)


def _mag(b, L, s0, R, style='ribs', window=None, mat='secondary', rib_pitch=0.0115, pad_rows=3):
    """Double-stack box magazine from the feed lips (z = 0) down a curve of length L."""
    c = MagCurve(s0, R)

    def band(sa, sb, da, db, r=0.0012):
        return _fillet(c.band(sa, sb, da, db), r, 3)
    body = b.profile('body', band(0.006, L - 0.008, -MAG_HALF, MAG_HALF, 0.003), MAG_W, mat=mat, round=0.0040)
    lip = [(0.0140, -0.0070), (0.0140, -0.0030), (0.0060, 0.0), (-0.0260, 0.0), (-0.0275, -0.0070)]
    for sx in (1, -1):
        b.profile('lip%d' % sx, _fillet(lip, [0, 0.002, 0.003, 0.001, 0], 2), 0.0032, loc=(sx * 0.0090, 0, 0), mat=mat,
                  round=0.0010)
    b.profile('lip_r', [(-0.0300, -0.0070), (-0.0300, -0.0010), (-0.0255, -0.0010), (-0.0255, -0.0070)], MAG_W, mat=mat,
              round=0.0020)
    if window:
        w_sa, w_sb = window
        b.cut(body, b.profile('wcut', band(w_sa, w_sb, -0.024, -0.002, 0.003), 0.05))
        b.profile('window', band(w_sa, w_sb, -0.024, -0.002, 0.003), MAG_W - 0.0024, mat='window')
        b.profile('wfr_t', band(w_sa - 0.0035, w_sa, -0.0265, 0.0005), MAG_W + 0.0016, mat=mat, round=0.0007)
        b.profile('wfr_b', band(w_sb, w_sb + 0.0035, -0.0265, 0.0005), MAG_W + 0.0016, mat=mat, round=0.0007)
    if style == 'ribs':
        s, k = 0.050, 0
        while s < L - 0.021 - pad_rows * 0.0150:
            lo = 0.0030 if (window and window[0] - 0.004 < s < window[1] + 0.002) else -0.0255
            b.profile('rib%d' % k, band(s, s + 0.0048, lo, 0.0255, 0.0018), MAG_W + 0.0040, mat=mat, round=0.0016)
            s += rib_pitch
            k += 1
        for i in range(pad_rows):                # waffle pads above the base plate
            sa = L - 0.0160 - (pad_rows - i) * 0.0150
            for (da, db) in ((-0.0250, -0.0025), (0.0015, 0.0250)):
                b.profile('pad%d_%d' % (i, int(da * 1e4)), band(sa, sa + 0.0125, da, db, 0.0025), MAG_W + 0.0034,
                          mat=mat, round=0.0013)
    elif style == 'steel':                       # pressed steel body: long stiffening grooves
        for (da, db) in ((-0.0200, -0.0150), (-0.0025, 0.0025), (0.0150, 0.0200)):
            b.profile('press%d' % int(da * 1e4), band(0.048, L - 0.018, da, db, 0.0022), MAG_W + 0.0022, mat=mat,
                      round=0.0010)
    b.profile('spine_f', band(0.044, L - 0.010, MAG_HALF - 0.002, MAG_HALF + 0.0016), 0.0120, mat=mat, round=0.0016)
    b.profile('spine_r', band(0.044, L - 0.010, -MAG_HALF - 0.0013, -MAG_HALF + 0.002), 0.0100, mat=mat, round=0.0014)
    return c


def _mag_base(b, c, L, mat='secondary', deep=0.0, tab=True):
    def band(sa, sb, da, db, r=0.0012):
        return _fillet(c.band(sa, sb, da, db), r, 3)
    bp = b.profile('base', band(L - 0.0115, L + 0.0020 + deep, -MAG_HALF - 0.0035, MAG_HALF + 0.0045, 0.003),
                   MAG_W + 0.0050, mat=mat, round=0.0030)
    if tab:
        b.profile('base_tab', band(L - 0.0045, L + 0.0045 + deep, MAG_HALF - 0.004, MAG_HALF + 0.0075, 0.002),
                  MAG_W - 0.0040, mat=mat, round=0.0015)
    sb = L - 0.0045 + deep / 2
    th = c.theta(sb)
    gr = []
    for i in range(5):
        y, z = c.pt(sb, -0.018 + i * 0.008)
        gr.append(((MAG_W + 0.010, 0.0016, 0.0040 + deep), (0, y, z), (math.degrees(th), 0, 0)))
    b.cut(bp, _boxes(b, 'base_gr', gr))
    return bp


@part(id="bullpup_mag_20", name="OB-6 20-Round Steel Magazine", slot="magazine", fits=["bullpup"],
      mods=dict(adsTime=-0.03, mobility=0.02),
      props=dict(magSize=20, reloadTime=2.2, visibleRounds=2),
      desc="Short straight pressed-steel box that barely clears the magwell: nothing to snag when shouldered or prone.")
def bullpup_mag_20(b):
    L = 0.112
    c = _mag(b, L, 1.0, 1.0, style='steel', mat='metal')
    _mag_base(b, c, L, mat='metal', tab=False)
    b.text('m_20', "20", 0.0040, (MAG_W / 2 + 0.0011, 0.0, -0.0900), side='right')
    _mag_rounds(b, c, 2)


@part(id="bullpup_mag_30", name="OB-6 30-Round Polymer Magazine", slot="magazine", fits=["bullpup"], mods={},
      props=dict(magSize=30, reloadTime=2.5, visibleRounds=2),
      desc="Curved ribbed polymer 30-rounder, the standard load.")
def bullpup_mag_30(b):
    L = 0.178
    c = _mag(b, L, 0.060, 0.42)
    _mag_base(b, c, L)
    _mag_rounds(b, c, 2)


@part(id="bullpup_mag_45", name="OB-6 45-Round Window Magazine", slot="magazine", fits=["bullpup"],
      mods=dict(mobility=-0.04, adsTime=0.05, recoil=-0.02),
      props=dict(magSize=45, reloadTime=2.9, visibleRounds=24),
      desc="Long curved 45-rounder with a smoked window down the rear: half again the fire, awkward under the arm and "
           "slower to change.")
def bullpup_mag_45(b):
    L = 0.246
    c = _mag(b, L, 0.060, 0.46, window=(0.048, 0.132), rib_pitch=0.0165, pad_rows=2)
    _mag_base(b, c, L)
    # rubber bumper under the base plate
    th = c.theta(L + 0.003)
    y, z = c.pt(L + 0.0030, 0.0005)
    b.box('bumper', (MAG_W + 0.0010, 0.0580, 0.0036), (0, y, z), rot=(math.degrees(th), 0, 0), mat='rubber', bevel=0.0012)
    _mag_rounds(b, c, 24)
