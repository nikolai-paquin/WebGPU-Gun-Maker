"""Battle rifle platform (group `battle`): the "Vane BR-48 Ironwood", a wood-stocked semi-automatic battle rifle
with a retro-futurist steel action. About 1.1 m long in the default build.

Receiver datum (origin = bore axis at the FRONT face of the receiver):
    action      steel, y [-0.250, 0]   z [-0.012, +0.020]   30 mm wide; barrel ring r 16.5 mm at y [-0.040, 0]
    bolt port   open top y [-0.172, -0.066] (also the ejection port), bolt + op rod + right-hand knob = anim_bolt
    rear sight  aperture on the heel at y = -0.222, z = +0.038 (= fx sight); front post on the barrel at the same height
    optic rail  short bridge rail on a left-side mount, y [-0.170, -0.090], top surface z = +0.0335, default empty
    floorplate  steel, y [-0.222, -0.058] z [-0.046, -0.041] under the wood, magwell y [-0.145, -0.065]
    magazine    socket (0, -0.105, -0.008), straight down
    trigger     y = -0.175, guard y [-0.214, -0.148] down to z = -0.075
    stock       socket (0, -0.250, 0). Stocks run FORWARD under the action (stock-local y [0, +0.250]) as the bedding,
                with the mag-well and trigger cut-outs, and back to the butt. They carry the wrist and fx hand_r.
    handguard   socket (0, 0, 0). Forends run from y = 0 (meeting the stock) to their nose cap; each offers an
                `underbarrel` socket under the nose cap for the folded spike bayonet / cleaning rod.
Cartridge: fictional 7.7 LR, 71 mm overall.
"""
import math
import bpy
import bmesh
from mathutils import Vector
from lib import part, _xf

# ============================================================================ helpers


def S(y, w, h, r=0.004, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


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


def cut_each(b, target, cutters):
    """Subtract cutters one at a time (never merged), keeping the body if a cut would delete it."""
    for c in cutters:
        backup = target.data.copy()
        n0 = len(target.data.polygons)
        b.cut(target, c)
        if len(target.data.polygons) < max(8, n0 // 4):
            print('!! cut deleted most of', target.name, '- restored')
            old = target.data
            target.data = backup
            bpy.data.meshes.remove(old)
        else:
            bpy.data.meshes.remove(backup)
    return target


def vloft(b, name, secs, loc, rake=0.0, mat='secondary', bevel=0.0008, segs=5, interp=2, node=None):
    """Loft that runs DOWNWARD from `loc`: section y = distance down, w = width (X), h = depth (fore-aft),
    z = fore-aft offset (+ forward). rake > 0 leans the bottom BACK."""
    return b.loft(name, [S(*s) if not isinstance(s, dict) else s for s in secs], loc=loc, rot=(-90 - rake, 0, 0),
                  mat=mat, bevel=bevel, segs=segs, interp=interp, node=node)


def screws(b, name, locs, axis='X', r=0.0022, kind='slot', mat='metal', height=0.0010):
    for i, l in enumerate(locs):
        b.screw('%s%d' % (name, i), l, axis=axis, r=r, height=height, kind=kind, mat=mat)


def ring_ribs(b, name, y0, n, pitch, r, w=0.0012, mat='metal', x=0.0, z=0.0, segs=24):
    """Raised rings around a Y axis (knurled bands, ribbed spike)."""
    for i in range(n):
        b.tube('%s%d' % (name, i), r, r - 0.0012, w, (x, y0 + i * pitch, z), axis='Y', mat=mat, segs=segs, bevel=0.0002)


# 7.7 LR cartridge, axis along +Y from the case head (0) to the bullet tip (0.071)
CASE = [(0.0, 0.0059), (0.0012, 0.0059), (0.0014, 0.0050), (0.0027, 0.0050), (0.0033, 0.0058),
        (0.0395, 0.0056), (0.0430, 0.0043), (0.0510, 0.0043)]
BULLET = [(0.0500, 0.0039), (0.0575, 0.0039), (0.0645, 0.0027), (0.0692, 0.0011), (0.0710, 0.0003)]
RND_LEN = 0.0710


def cartridge(b, i, base, segs=14):
    node = 'round_%d' % i
    b.lathe('case%d' % i, CASE, loc=base, mat='brass', segs=segs, node=node)
    b.lathe('bul%d' % i, BULLET, loc=base, mat='copper', segs=segs, node=node)


# ============================================================================ receiver
R_TOP = 0.020        # receiver top
SIGHT_Z = 0.038      # iron sight line
RAIL_Z = 0.0240      # optic rail base (top surface = 0.0335)
MAG_Y, MAG_Z = -0.105, -0.008
MW_Y0, MW_Y1 = -0.145, -0.065   # magwell opening
PLATE_Z0, PLATE_Z1 = -0.046, -0.041
TRIG_Y = -0.175


@part(id="battle_receiver", name="Vane BR-48 Ironwood", slot="receiver",
      base=dict(damage=48, fireRate=600, recoil=1.9, spread=1.1, adsTime=0.3, mobility=0.88, range=110,
                velocity=850, loudness=1.2, modes=["semi", "auto"], caliber="7.7 LR",
                **{"class": "rifle"}, action="auto", feed="mag", pellets=1, adsSpread=0.1),
      props=dict(platform="BATTLE", boltTravel=0.075),
      desc="Long, low forged-steel action with an exposed operating rod, aperture rear sight and a stripper-clip "
           "guide, bedded in a one-piece wooden stock.")
def battle_receiver(b):
    # ================================================================ main action body
    body = b.loft('rcv', [S(-0.2500, 0.0220, 0.0220, 0.008, 0.0040),
                          S(-0.2440, 0.0280, 0.0300, 0.009, 0.0040, rt=0.010, rb=0.004),
                          S(-0.2300, 0.0300, 0.0320, 0.009, 0.0040, rt=0.011, rb=0.004),
                          S(-0.0460, 0.0300, 0.0320, 0.009, 0.0040, rt=0.011, rb=0.004),
                          S(-0.0380, 0.0300, 0.0300, 0.009, 0.0030, rt=0.012, rb=0.004)], mat='bare', bevel=0.0008,
                  interp=1)
    # open top: bolt raceway / ejection port, with a stepped rear wall
    cut_each(b, body, [b.box('port', (0.0175, 0.106, 0.024), (0, -0.119, 0.0215), bevel=0)])
    cut_each(b, body, [b.box('port_step', (0.0235, 0.030, 0.010), (0, -0.081, 0.0225), bevel=0)])
    # right-side raceway for the operating rod
    cut_each(b, body, [b.box('oprod_race', (0.006, 0.150, 0.008), (0.0160, -0.100, 0.0020), bevel=0)])
    # front barrel ring with a stepped collar and the chamber ribs on top
    b.lathe('ring', [(-0.0420, 0.0150), (-0.0400, 0.0165), (-0.0070, 0.0165), (-0.0060, 0.0158), (-0.0015, 0.0158),
                     (0.0, 0.0150)], mat='bare', segs=40, bevel=0.0)
    mbox(b, 'ch_ribs', [((0.0150, 0.0026, 0.0030), (0, -0.0360 + i * 0.0062, 0.0166)) for i in range(5)],
         mat='bare', bevel=0.0005)
    b.loft('ch_spine', [S(-0.0390, 0.0080, 0.0030, 0.0012, 0.0160), S(-0.0080, 0.0080, 0.0030, 0.0012, 0.0160)],
           mat='metal', bevel=0.0003, interp=0)
    # stripper-clip guide bridge just behind the ring
    for sx in (1, -1):
        side(b, 'clip_ear%d' % sx, [(-0.0640, 0.0150), (-0.0470, 0.0150), (-0.0480, 0.0255, 0.002), (-0.0620, 0.0255, 0.002)],
             0.0035, x=sx * 0.0115, mat='bare', round=0.0010, r=0.001)
    b.box('clip_bar', (0.0265, 0.0100, 0.0030), (0, -0.0555, 0.0262), mat='metal', bevel=0.0006)

    # layered machined covers: left cover plate, right rear guard plate, heel cap
    side(b, 'cov_l', [(-0.2380, -0.0040), (-0.1900, -0.0040), (-0.1840, 0.0020, 0.003), (-0.1840, 0.0140, 0.002),
                      (-0.2380, 0.0140, 0.003)], 0.0026, x=-0.0155, mat='bare', round=0.0008, r=0.0015)
    side(b, 'cov_r', [(-0.2380, -0.0040), (-0.1960, -0.0040), (-0.1960, 0.0140, 0.002), (-0.2380, 0.0140, 0.003)],
         0.0026, x=0.0155, mat='bare', round=0.0008, r=0.0015)
    screws(b, 'cov_ls', [(-0.0168, -0.2300, 0.0050), (-0.0168, -0.1920, 0.0050)], axis='-X', r=0.0020)
    screws(b, 'cov_rs', [(0.0168, -0.2300, 0.0050), (0.0168, -0.2020, 0.0050)], axis='X', r=0.0020)
    # front side plates around the chamber
    for sx in (1, -1):
        side(b, 'chp%d' % sx, [(-0.0600, -0.0060), (-0.0420, -0.0060), (-0.0420, 0.0120, 0.002), (-0.0600, 0.0120, 0.002)],
             0.0024, x=sx * 0.0155, mat='bare', round=0.0007, r=0.0012)
        b.cyl('chp_pin%d' % sx, 0.0017, 0.0010, (sx * 0.0170, -0.0510, 0.0030), axis='X', mat='bare', segs=12, bevel=0.0002)
    # operating-rod guide clip at the front right, rear spring clip over the cover
    gd = b.loft('rod_guide', [S(-0.0300, 0.0090, 0.0110, 0.0030, 0.0020, x=0.0175), S(-0.0160, 0.0090, 0.0110, 0.0030, 0.0020, x=0.0175)],
                mat='metal', bevel=0.0004, interp=0)
    cut_each(b, gd, [b.cyl('rod_guide_c', 0.0039, 0.03, (0.0190, -0.0230, 0.0020), segs=20, bevel=0)])
    b.screw('rod_guide_s', (0.0220, -0.0230, -0.0020), axis='X', r=0.0016, height=0.0007, kind='slot', mat='bare')
    side(b, 'spring_clip', [(-0.2340, 0.0100), (-0.2000, 0.0100), (-0.1980, 0.0140, 0.002), (-0.2340, 0.0140, 0.001)],
         0.0016, x=0.0176, mat='metal', round=0.0005, r=0.001)
    # bolt hold-open lever (left)
    side(b, 'hold_open', [(-0.0800, 0.0020), (-0.0640, 0.0045, 0.002), (-0.0620, -0.0010, 0.002), (-0.0800, -0.0020)],
         0.0022, x=-0.0164, mat='metal', round=0.0007, r=0.0010)

    # ================================================================ rear aperture sight on the heel
    YS = -0.2220
    b.loft('rs_base', [S(YS - 0.0170, 0.0230, 0.0060, 0.0020, R_TOP + 0.0010), S(YS + 0.0140, 0.0230, 0.0060, 0.0020, R_TOP + 0.0010)],
           mat='metal', bevel=0.0005, interp=0)
    for sx in (1, -1):
        ear = side(b, 'rs_ear%d' % sx, [(YS - 0.0150, R_TOP + 0.003), (YS + 0.0120, R_TOP + 0.003),
                                       (YS + 0.0060, SIGHT_Z + 0.0060, 0.003), (YS - 0.0110, SIGHT_Z + 0.0060, 0.003)],
                   0.0028, x=sx * 0.0098, mat='metal', round=0.0009, r=0.0015)
        cut_each(b, ear, [b.stadium('rs_el%d' % sx, 0.010, 0.0035, 0.01, (sx * 0.0098, YS - 0.0030, R_TOP + 0.0120),
                                    long='Y', deep='X')])
    leaf = side(b, 'rs_leaf', [(YS - 0.0018, R_TOP + 0.0030), (YS + 0.0018, R_TOP + 0.0030), (YS + 0.0018, SIGHT_Z + 0.0045, 0.002),
                               (YS - 0.0018, SIGHT_Z + 0.0045, 0.002)], 0.0150, mat='metal', round=0.0008, r=0.001)
    cut_each(b, leaf, [b.cyl('rs_hole', 0.0016, 0.02, (0, YS, SIGHT_Z), segs=16, bevel=0)])
    b.tube('rs_ap', 0.0040, 0.0016, 0.0050, (0, YS - 0.0015, SIGHT_Z), mat='bare', segs=24)
    # windage knob (right) and elevation drum (left)
    b.cyl('rs_wind', 0.0055, 0.0040, (0.0135, YS + 0.0020, R_TOP + 0.0080), axis='X', mat='bare', segs=24, bevel=0.0004)
    mbox(b, 'rs_wind_k', [((0.0042, 0.0010, 0.0012), (0.0135, YS + 0.0020 + 0.0055 * math.sin(a * math.pi / 6),
                                                       R_TOP + 0.0080 + 0.0055 * math.cos(a * math.pi / 6)), (-a * 30, 0, 0))
                          for a in range(12)], mat='bare', bevel=0)
    b.cyl('rs_elev', 0.0068, 0.0045, (-0.0140, YS + 0.0020, R_TOP + 0.0080), axis='X', mat='bare', segs=28, bevel=0.0005)
    b.cyl('rs_elev_c', 0.0030, 0.0010, (-0.0167, YS + 0.0020, R_TOP + 0.0080), axis='X', mat='metal', segs=16)
    mbox(b, 'rs_elev_k', [((0.0045, 0.0010, 0.0012), (-0.0140, YS + 0.0020 + 0.0068 * math.sin(a * math.pi / 8),
                                                        R_TOP + 0.0080 + 0.0068 * math.cos(a * math.pi / 8)), (-a * 22.5, 0, 0))
                          for a in range(16)], mat='bare', bevel=0)

    # ================================================================ left-side optic mount with a short bridge rail
    mp = side(b, 'mount_plate', [(-0.1760, -0.0050), (-0.0880, -0.0050), (-0.0860, 0.0100, 0.004), (-0.0900, RAIL_Z, 0.003),
                                 (-0.1720, RAIL_Z, 0.003), (-0.1760, 0.0100, 0.004)], 0.0040, x=-0.0185, mat='bare',
              round=0.0012, r=0.002)
    cut_each(b, mp, [mslot(b, 'mp_win', [(0.040, 0.0070, 0.010, (-0.0185, -0.1320, 0.0070))])])
    b.loft('bridge', [S(-0.1720, 0.0290, 0.0050, 0.0015, RAIL_Z - 0.0025, x=-0.0040),
                      S(-0.0900, 0.0290, 0.0050, 0.0015, RAIL_Z - 0.0025, x=-0.0040)], mat='metal', bevel=0.0005, interp=0)
    b.rail('rail', 0.080, (0, -0.1700, RAIL_Z))
    screws(b, 'mount_s', [(-0.0205, -0.1640, 0.0040), (-0.0205, -0.1000, 0.0040)], axis='-X', r=0.0028, kind='hex',
           mat='bare', height=0.0014)
    b.cyl('mount_knob', 0.0060, 0.0050, (-0.0230, -0.1320, 0.0170), axis='X', mat='bare', segs=24, bevel=0.0005)
    b.text('t_mount', 'VANE', 0.0024, (-0.0206, -0.1320, 0.0005), side='left')

    # ================================================================ floorplate, magwell, trigger guard, controls
    plate = b.loft('floor', [S(-0.2240, 0.0240, 0.0050, 0.0020, (PLATE_Z0 + PLATE_Z1) / 2),
                             S(-0.2180, 0.0300, 0.0050, 0.0022, (PLATE_Z0 + PLATE_Z1) / 2),
                             S(-0.0620, 0.0320, 0.0050, 0.0022, (PLATE_Z0 + PLATE_Z1) / 2),
                             S(-0.0560, 0.0260, 0.0050, 0.0020, (PLATE_Z0 + PLATE_Z1) / 2)], mat='metal', bevel=0.0005, interp=0)
    cut_each(b, plate, [b.box('mw_cut', (0.0272, MW_Y1 - MW_Y0, 0.03), (0, (MW_Y0 + MW_Y1) / 2, -0.044), bevel=0)])
    # magwell lip (steel collar standing a little proud of the plate)
    lip = b.loft('mw_lip', [S(MW_Y0 - 0.0040, 0.0340, 0.0070, 0.0025, -0.0475), S(MW_Y1 + 0.0040, 0.0340, 0.0070, 0.0025, -0.0475)],
                 mat='bare', bevel=0.0006, interp=0)
    cut_each(b, lip, [b.box('mw_cut2', (0.0272, MW_Y1 - MW_Y0, 0.03), (0, (MW_Y0 + MW_Y1) / 2, -0.044), bevel=0)])
    # curved trigger guard
    side(b, 'guard', [(-0.2140, -0.0440), (-0.2120, -0.0640, 0.010), (-0.1950, -0.0755, 0.012), (-0.1560, -0.0750, 0.010),
                      (-0.1470, -0.0600, 0.006), (-0.1470, -0.0440), (-0.1530, -0.0440), (-0.1530, -0.0580, 0.004),
                      (-0.1600, -0.0690, 0.008), (-0.1930, -0.0695, 0.010), (-0.2060, -0.0610, 0.008), (-0.2080, -0.0440)],
         0.0110, mat='bare', round=0.0028, r=0.001, n=4)
    b.cyl('guard_pin', 0.0020, 0.0130, (0, -0.2110, -0.0460), axis='X', mat='metal', segs=12)
    # trigger
    side(b, 'trigger', [(-0.1725, -0.0430), (-0.1735, -0.0520), (-0.1745, -0.0600), (-0.1735, -0.0640),
                        (-0.1712, -0.0655, 0.0008), (-0.1765, -0.0660, 0.0008), (-0.1792, -0.0625),
                        (-0.1795, -0.0560), (-0.1788, -0.0490), (-0.1778, -0.0430)], 0.0058, r=0.0010, mat='metal',
         round=0.0012, n=2)
    # safety tab in the front of the guard, magazine catch paddle behind the magwell
    side(b, 'safety', [(-0.1500, -0.0440), (-0.1440, -0.0440), (-0.1420, -0.0530, 0.002), (-0.1475, -0.0545, 0.002)],
         0.0080, mat='metal', round=0.0016, r=0.001, n=2)
    side(b, 'mag_catch', [(-0.1500, -0.0465), (-0.1462, -0.0465), (-0.1462, -0.0510, 0.001), (-0.1500, -0.0510, 0.001)],
         0.0150, mat='bare', round=0.0010, r=0.0008, n=2)
    b.cyl('safe_dot', 0.0010, 0.0006, (0.0041, -0.1450, -0.0500), axis='X', mat='accent', segs=10, bevel=0)

    # ================================================================ markings
    b.text('t_name', 'VANE  BR-48', 0.0032, (-0.0156, -0.2110, 0.0080), side='left')
    b.text('t_sub', 'IRONWOOD', 0.0022, (-0.0156, -0.2110, 0.0020), side='left')
    b.text('t_cal', '7.7 LR', 0.0024, (-0.0168, -0.0510, -0.0030), side='left')
    b.text('t_sn', 'No 04817', 0.0020, (0.0156, -0.2170, 0.0060), side='right')
    b.text('t_heel', 'VANE ARMORY', 0.0021, (0, -0.2470, R_TOP - 0.0050), side='top')

    # ================================================================ bolt + operating rod (animated)
    BN = 'anim_bolt'
    bolt = b.cyl('bolt', 0.0088, 0.1000, (0, -0.1180, 0.0030), mat='bare', segs=28, bevel=0.0004, node=BN)
    cut_each(b, bolt, [mslot(b, 'bolt_fl', [(0.050, 0.0030, 0.004, (0, -0.1230, 0.0118), (0, 90, 0))])])
    b.cyl('bolt_head', 0.0080, 0.0080, (0, -0.0640, 0.0030), mat='bare', segs=24, node=BN)
    mbox(b, 'bolt_lug', [((0.0060, 0.0120, 0.0050), (-0.0075, -0.0740, 0.0080)),
                         ((0.0050, 0.0060, 0.0040), (0.0085, -0.0900, 0.0060))], mat='metal', bevel=0.0005, node=BN)
    b.cyl('bolt_roller', 0.0032, 0.0060, (0.0105, -0.0900, 0.0040), axis='X', mat='metal', segs=16, node=BN)
    b.cyl('firing_pin', 0.0030, 0.0060, (0, -0.1710, 0.0030), mat='metal', segs=14, node=BN)
    # operating rod along the right side
    b.cyl('oprod', 0.0034, 0.1300, (0.0190, -0.0450, 0.0020), mat='bare', segs=18, bevel=0.0003, node=BN)
    b.cyl('oprod_tip', 0.0040, 0.0100, (0.0190, 0.0230, 0.0020), mat='metal', segs=18, node=BN)
    hump = side(b, 'oprod_hump', [(-0.1300, -0.0045), (-0.0900, -0.0045), (-0.0820, 0.0000, 0.004), (-0.0820, 0.0050, 0.002),
                                  (-0.0880, 0.0110, 0.003), (-0.1240, 0.0110, 0.003), (-0.1300, 0.0060, 0.002)],
                0.0060, x=0.0200, mat='bare', round=0.0016, r=0.0015, node=BN)
    cut_each(b, hump, [mslot(b, 'hump_win', [(0.020, 0.0045, 0.010, (0.0200, -0.1050, 0.0035))])])
    # handle stem + round knob with grip rings
    b.cyl('handle', 0.0032, 0.0140, (0.0290, -0.1210, 0.0040), axis='X', mat='bare', segs=16, node=BN)
    knob = [(0.0, 0.0040), (0.0015, 0.0058), (0.0040, 0.0070)]
    s = 0.0050
    while s < 0.0100:
        knob += [(s, 0.0072), (s + 0.0006, 0.0075), (s + 0.0012, 0.0075), (s + 0.0018, 0.0072)]
        s += 0.0022
    knob += [(0.0115, 0.0070), (0.0130, 0.0056), (0.0140, 0.0030), (0.0143, 0.0001)]
    b.lathe('knob', knob, loc=(0.0340, -0.1210, 0.0040), axis='X', mat='bare', segs=28, node=BN)

    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['battle'], default='battle_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['battle'], default='battle_fe_wood', label='Forend')
    b.socket('stock', (0, -0.250, 0), slot='stock', tags=['battle'], default='battle_stock_wood')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['battle'], default='battle_mag_20')
    b.socket('optic', (0, -0.130, RAIL_Z + 0.0095), slot='optic', tags=['pic'], default=None)
    b.fx('eject', (0.0100, -0.0950, 0.0160))
    b.fx('sight', (0, YS, SIGHT_Z))


# ============================================================================ barrels
def make_barrel(b, L, heavy=False):
    """Breech at y=0. Stepped contour, front sight base near the muzzle, integral slotted muzzle."""
    rb = 0.0125 if heavy else 0.0120
    rm = 0.0112 if heavy else 0.0098
    rf = 0.0104 if heavy else 0.0090
    YS = min(0.4050, L - 0.1000)     # visible step just ahead of the nose cap
    pts = [(0.0, 0.0115), (0.0010, rb), (0.0500, rb), (0.0540, rb - 0.0010), (0.0700, rm + 0.0008),
           (0.2400, rm), (0.2440, rm - 0.0004), (YS - 0.0020, rm - 0.0004), (YS, rf + 0.0006), (L - 0.0820, rf + 0.0002),
           (L - 0.0800, rf), (L - 0.0420, rf),
           (L - 0.0410, 0.0088), (L - 0.0345, 0.0088), (L - 0.0345, 0.0040)]
    bar = b.lathe('barrel', pts, mat='metal', segs=36)
    b.tube('step_ring', rm + 0.0006, rm - 0.0010, 0.0030, (0, YS - 0.0035, 0), mat='bare', segs=36)
    # slotted muzzle: open prongs except on the bottom (no dust kick-up)
    mz = b.tube('mz_cage', 0.0089, 0.0058, 0.0350, (0, L - 0.0175, 0), mat='metal', segs=36, bevel=0.0003)
    for k, a in enumerate((90, 30, -30, -90, 150, -150)):
        if a == -90:
            continue
        ra = math.radians(a)
        cut_each(b, mz, [mslot(b, 'mz_sl%d' % k, [(0.0220, 0.0034, 0.010, (0.0085 * math.cos(ra), L - 0.0150, 0.0085 * math.sin(ra)),
                                                   (0, -a, 0))])])
    b.tube('mz_ring', 0.0092, 0.0058, 0.0030, (0, L - 0.0370, 0), mat='bare', segs=36)
    # front sight: clamp band, tall base, protective hood over the post
    FY = L - 0.0560
    b.tube('fs_band', rf + 0.0030, rf - 0.0002, 0.0200, (0, FY, 0), mat='metal', segs=36, bevel=0.0005)
    base = side(b, 'fs_base', [(FY - 0.0100, 0.0040), (FY + 0.0100, 0.0040), (FY + 0.0080, 0.0200, 0.003),
                               (FY + 0.0040, 0.0260, 0.002), (FY - 0.0060, 0.0260, 0.002), (FY - 0.0090, 0.0160, 0.003)],
                0.0110, mat='metal', round=0.0025, r=0.0015)
    cut_each(b, base, [b.cyl('fs_bore', rf, 0.05, (0, FY, 0), segs=28, bevel=0)])
    b.box('fs_post', (0.0022, 0.0024, 0.0140), (0, FY, 0.0310), mat='bare', bevel=0.0003)
    hood = b.tube('fs_hood', 0.0082, 0.0068, 0.0150, (0, FY, SIGHT_Z), mat='metal', segs=32, bevel=0.0003)
    cut_each(b, hood, [b.box('hood_cut', (0.030, 0.03, 0.0150), (0, FY, SIGHT_Z - 0.0085), bevel=0)])
    for sx in (1, -1):
        side(b, 'fs_wing%d' % sx, [(FY - 0.0075, 0.0230), (FY + 0.0075, 0.0230), (FY + 0.0075, SIGHT_Z), (FY - 0.0075, SIGHT_Z)],
             0.0016, x=sx * 0.0075, mat='metal', round=0.0005, r=0.001)
    b.screw('fs_screw', (0.0055, FY - 0.0040, 0.0120), axis='X', r=0.0018, height=0.0008, kind='slot', mat='bare')
    b.cyl('fs_pin', 0.0012, 0.0120, (0, FY + 0.0045, 0.0090), axis='X', mat='bare', segs=10)
    b.text('t_bar', '7.7 LR', 0.0022, (0, 0.0300, rb), side='top')
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))


@part(id="battle_barrel_std", name="22\" Service Barrel", slot="barrel", fits=["battle"], mods={},
      desc="580 mm stepped service barrel with a hooded front post and a slotted muzzle. The balanced default.")
def battle_barrel_std(b):
    make_barrel(b, 0.580)


@part(id="battle_barrel_short", name="18\" Scout Barrel", slot="barrel", fits=["battle"],
      mods=dict(range=-0.18, velocity=-0.07, mobility=0.06, adsTime=-0.06, recoil=0.08, loudness=0.08),
      desc="460 mm scout barrel. Quicker on target, but louder, snappier and shorter-ranged.")
def battle_barrel_short(b):
    make_barrel(b, 0.460)


@part(id="battle_barrel_heavy", name="26\" Heavy Match Barrel", slot="barrel", fits=["battle"],
      mods=dict(range=0.18, velocity=0.05, spread=-0.12, recoil=-0.06, mobility=-0.08, adsTime=0.08),
      desc="660 mm heavy-contour match barrel. Tighter groups and more reach; noticeably muzzle-heavy.")
def battle_barrel_heavy(b):
    make_barrel(b, 0.660, heavy=True)


# ============================================================================ forends
FE_BORE = 0.0160


def nose_cap(b, y0):
    """Steel nose cap over the front of the wood, starting at y0. Returns (y_socket, z_bottom)."""
    cap = b.loft('cap', [S(y0, 0.0420, 0.0500, 0.012, -0.0060, rt=0.016, rb=0.008),
                         S(y0 + 0.0260, 0.0420, 0.0500, 0.012, -0.0060, rt=0.016, rb=0.008),
                         S(y0 + 0.0340, 0.0360, 0.0440, 0.012, -0.0050, rt=0.014, rb=0.008),
                         S(y0 + 0.0400, 0.0300, 0.0360, 0.012, -0.0040, rt=0.013, rb=0.008)], mat='metal',
                  bevel=0.0008, interp=1)
    cut_each(b, cap, [b.cyl('cap_bore', 0.0128, 0.10, (0, y0 + 0.02, 0), segs=32, bevel=0)])
    # cap band groove and a cross screw
    b.loft('cap_band', [S(y0 + 0.0060, 0.0432, 0.0512, 0.012, -0.0060, rt=0.016, rb=0.008),
                        S(y0 + 0.0110, 0.0432, 0.0512, 0.012, -0.0060, rt=0.016, rb=0.008)], mat='bare', bevel=0.0004,
           interp=0)
    screws(b, 'cap_s', [(0.0216, y0 + 0.0185, -0.0080)], axis='X', r=0.0022)
    screws(b, 'cap_sl', [(-0.0216, y0 + 0.0185, -0.0080)], axis='-X', r=0.0022)
    # gas plug under the bore at the front of the cap
    b.cyl('gas_cyl', 0.0070, 0.0160, (0, y0 + 0.0460, -0.0150), mat='metal', segs=24, bevel=0.0005)
    b.lathe('gas_plug', [(0.0, 0.0062), (0.0040, 0.0062), (0.0045, 0.0050), (0.0070, 0.0050), (0.0075, 0.0030)],
            loc=(0, y0 + 0.0540, -0.0150), mat='bare', segs=6)
    b.text('t_cap', 'BR-48', 0.0020, (0.0211, y0 + 0.0185, 0.0040), side='right')
    zb = -0.0060 - 0.0250
    return y0 + 0.0180, zb


def wood_forend(b, L):
    """Lower wood forend with the long finger groove on each side + upper wood handguard. Rear face at y=0."""
    lower = b.loft('fe_lower', [S(0.0000, 0.0430, 0.0360, 0.006, -0.0145, rt=0.004, rb=0.012),
                                S(0.0400, 0.0450, 0.0365, 0.006, -0.0145, rt=0.004, rb=0.013),
                                S(L * 0.55, 0.0440, 0.0350, 0.006, -0.0140, rt=0.004, rb=0.013),
                                S(L - 0.0100, 0.0400, 0.0310, 0.006, -0.0125, rt=0.004, rb=0.012),
                                S(L, 0.0390, 0.0300, 0.006, -0.0120, rt=0.004, rb=0.012)], mat='wood', bevel=0.0, interp=3)
    cut_each(b, lower, [b.cyl('fe_bore', FE_BORE, L + 0.04, (0, L / 2, 0), segs=36, bevel=0)])
    # long shallow finger grooves (separate cutters per side)
    gl = L - 0.110
    for sx in (1, -1):
        cut_each(b, lower, [b.lathe('groove%d' % sx, [(0.0, 0.0010), (0.0050, 0.0050), (0.0140, 0.0068), (gl - 0.0140, 0.0068),
                                                      (gl - 0.0050, 0.0050), (gl, 0.0010)],
                                    loc=(sx * 0.0258, 0.030, -0.0105), mat='metal', segs=32)])
    # op-rod relief at the rear right
    cut_each(b, lower, [b.box('oprod_relief', (0.0090, 0.040, 0.0110), (0.0190, 0.0100, 0.0010), bevel=0)])
    # upper handguard: rounded wood cover over the barrel, held by a rear ring and a band
    UL = L - 0.0120
    upper = b.loft('fe_upper', [S(0.0080, 0.0300, 0.0200, 0.006, 0.0080, rt=0.0140, rb=0.002),
                                S(0.0160, 0.0340, 0.0225, 0.006, 0.0072, rt=0.0165, rb=0.002),
                                S(UL - 0.0080, 0.0340, 0.0220, 0.006, 0.0070, rt=0.0165, rb=0.002),
                                S(UL, 0.0330, 0.0210, 0.006, 0.0070, rt=0.0160, rb=0.002)], mat='wood', bevel=0.0, interp=2)
    cut_each(b, upper, [b.cyl('fe_bore2', FE_BORE, L + 0.04, (0, L / 2, 0), segs=36, bevel=0)])
    # small vent holes in the top cover
    for i in range(4):
        cut_each(b, upper, [b.stadium('uv%d' % i, 0.014, 0.0045, 0.02, (0, 0.060 + i * 0.026, 0.0185), long='Y', deep='Z')])
    # rear ring where the cover meets the receiver
    rr = b.loft('rear_ring', [S(0.0010, 0.0340, 0.0170, 0.004, 0.0100, rt=0.0150, rb=0.002),
                              S(0.0110, 0.0380, 0.0210, 0.004, 0.0100, rt=0.0170, rb=0.002)], mat='metal', bevel=0.0004, interp=0)
    cut_each(b, rr, [b.cyl('rr_bore', FE_BORE - 0.0010, 0.04, (0, 0.006, 0), segs=32, bevel=0)])
    # barrel band with swivel lug
    BY = L * 0.50
    band = b.loft('band', [S(BY - 0.0060, 0.0472, 0.0550, 0.010, -0.0070, rt=0.0180, rb=0.012),
                           S(BY + 0.0060, 0.0472, 0.0550, 0.010, -0.0070, rt=0.0180, rb=0.012)], mat='metal', bevel=0.0006, interp=0)
    b.cyl('swivel_lug', 0.0030, 0.0080, (0, BY, -0.0360), axis='Z', mat='metal', segs=14)
    b.tube('swivel', 0.0080, 0.0058, 0.0035, (0, BY, -0.0440), axis='X', mat='bare', segs=24)
    cut_each(b, band, [b.cyl('band_bore', FE_BORE, 0.04, (0, BY, 0), segs=32, bevel=0)])
    screws(b, 'band_s', [(0.0235, BY, -0.0060)], axis='X', r=0.0020)
    b.cyl('band_pin', 0.0016, 0.0490, (0, BY, 0.0060), axis='X', mat='bare', segs=10)
    # small steel escutcheons + cross pin through the lower wood
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.cyl('esc%d' % sx, 0.0040, 0.0010, (sx * 0.0222, 0.0300, -0.0180), axis='X', mat='metal', segs=20, bevel=0.0002)
        b.screw('esc_s%d' % sx, (sx * 0.0226, 0.0300, -0.0180), axis=ax, r=0.0022, height=0.0007, kind='slot', mat='bare')
    y_s, z_b = nose_cap(b, L - 0.0110)
    b.socket('underbarrel', (0, round(y_s, 4), round(z_b, 4)), slot='underbarrel', tags=['battle'], default='battle_ub_spike',
             label='Under-barrel')
    b.fx('hand_l', (0, round(L * 0.42, 4), -0.0330))


@part(id="battle_fe_wood", name="Service Wood Forend", slot="handguard", fits=["battle"], mods={},
      desc="Long walnut forend and upper handguard with deep finger grooves, a mid barrel band and a steel nose cap.")
def battle_fe_wood(b):
    wood_forend(b, 0.360)


@part(id="battle_fe_carbine", name="Carbine Wood Forend", slot="handguard", fits=["battle"],
      mods=dict(mobility=0.06, adsTime=-0.05, recoil=0.06, spread=0.05),
      desc="Cut-down walnut forend. Lighter and quicker to swing, less to hold onto under recoil.")
def battle_fe_carbine(b):
    wood_forend(b, 0.270)


@part(id="battle_fe_vent", name="Ventilated Steel Handguard", slot="handguard", fits=["battle"],
      mods=dict(recoil=-0.03, spread=-0.02, mobility=-0.04, adsTime=0.03),
      desc="Pressed-steel cooling shroud with vent rows and M-LOK side and bottom slots. Steadier, heavier.")
def battle_fe_vent(b):
    L = 0.340
    HW = 0.0225
    body = b.loft('hg', [S(0.0000, 0.0420, 0.0480, 0.006, -0.0040, rt=0.0170, rb=0.008),
                         S(0.0120, 0.0450, 0.0520, 0.006, -0.0045, rt=0.0190, rb=0.009),
                         S(L - 0.0200, 0.0450, 0.0520, 0.006, -0.0045, rt=0.0190, rb=0.009),
                         S(L - 0.0110, 0.0420, 0.0480, 0.006, -0.0040, rt=0.0170, rb=0.008)], mat='primary', bevel=0.0006,
                  interp=1)
    cut_each(b, body, [b.cyl('hg_bore', 0.0175, L + 0.04, (0, L / 2, 0), segs=36, bevel=0)])
    # vent rows on the top shoulders, M-LOK slots on the flats
    for i in range(7):
        y = 0.040 + i * 0.038
        for sx in (1, -1):
            cut_each(b, body, [mslot(b, 'v%d_%d' % (i, sx), [(0.024, 0.0060, 0.012, (sx * 0.0140, y, 0.0150), (0, sx * -45, 0))])])
    for i in range(3):
        y = 0.080 + i * 0.090
        for sx in (1, -1):
            cut_each(b, body, [mslot(b, 'ml%d_%d' % (i, sx), [(0.032, 0.0070, 0.010, (sx * HW, y, -0.0050))])])
        cut_each(b, body, [mslot(b, 'mb%d' % i, [(0.032, 0.0070, 0.010, (0, y, -0.0305), (0, 90, 0))])])
    # stamped stiffening rib along each side, clamp screws at the rear
    for sx in (1, -1):
        b.loft('rib%d' % sx, [S(0.0200, 0.0030, 0.0030, 0.0012, 0.0070, x=sx * 0.0220),
                              S(L - 0.0300, 0.0030, 0.0030, 0.0012, 0.0070, x=sx * 0.0220)], mat='primary', bevel=0.0003, interp=0)
    screws(b, 'hg_s', [(0.0226, 0.0060, -0.0150), (0.0226, 0.0060, 0.0040)], axis='X', r=0.0020, kind='hex')
    screws(b, 'hg_sl', [(-0.0226, 0.0060, -0.0150), (-0.0226, 0.0060, 0.0040)], axis='-X', r=0.0020, kind='hex')
    b.text('t_hg', 'VANE  COOLING SHROUD', 0.0022, (0.0226, 0.1750, 0.0120), side='right')
    y_s, z_b = nose_cap(b, L - 0.0110)
    b.socket('underbarrel', (0, round(y_s, 4), round(z_b, 4)), slot='underbarrel', tags=['battle'], default='battle_ub_spike',
             label='Under-barrel')
    b.socket('rail_bottom', (0, 0.170, -0.0305), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.socket('rail_left', (-HW, 0.170, -0.0050), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (HW, 0.170, -0.0050), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.fx('hand_l', (0, 0.140, -0.0305))


# ============================================================================ under-barrel (origin = top centre under the nose cap)
def ub_hinge(b):
    """Hinge block clamped under the nose cap; the rod/blade folds back under the forend."""
    blk = b.loft('hinge_blk', [S(-0.0140, 0.0160, 0.0110, 0.0030, -0.0050), S(0.0140, 0.0160, 0.0110, 0.0030, -0.0050)],
                 mat='metal', bevel=0.0006, interp=0)
    b.cyl('hinge_pin', 0.0026, 0.0190, (0, 0.0030, -0.0080), axis='X', mat='bare', segs=16)
    b.screw('hinge_s', (0.0096, 0.0030, -0.0080), axis='X', r=0.0020, height=0.0007, kind='slot', mat='bare')
    return blk


def ub_clip(b, y, zr):
    """Spring clip that holds the folded rod against the forend underside."""
    b.loft('clip_%d' % int(-y * 1000), [S(y - 0.0050, 0.0130, 0.0060, 0.0020, -0.0015), S(y + 0.0050, 0.0130, 0.0060, 0.0020, -0.0015)],
           mat='metal', bevel=0.0004, interp=0)
    cl = b.tube('clip_r%d' % int(-y * 1000), 0.0058, 0.0038, 0.0090, (0, y, zr), mat='bare', segs=24)
    cut_each(b, cl, [b.box('clip_open%d' % int(-y * 1000), (0.006, 0.02, 0.006), (0, y, zr - 0.0060), bevel=0)])


@part(id="battle_ub_spike", name="Folding Spike Bayonet", slot="underbarrel", fits=["battle"],
      mods=dict(mobility=-0.02, adsTime=0.02, recoil=-0.02),
      desc="Ribbed steel spike bayonet that folds back under the forend. A little front weight steadies the muzzle.")
def battle_ub_spike(b):
    ub_hinge(b)
    ZR = -0.0095
    b.cyl('stem', 0.0042, 0.0300, (0, -0.0080, ZR), mat='metal', segs=20, bevel=0.0004)
    b.cyl('rod', 0.0034, 0.1600, (0, -0.1000, ZR), mat='bare', segs=20, bevel=0.0003)
    b.tube('ferrule', 0.0048, 0.0030, 0.0080, (0, -0.1800, ZR), mat='metal', segs=24)
    # ribbed spike pointing rearward
    spk = [(0.0, 0.0001), (0.0200, 0.0018), (0.0450, 0.0034), (0.0600, 0.0040), (0.0650, 0.0036)]
    b.lathe('spike', [(p[0], p[1]) for p in spk], loc=(0, -0.2490, ZR), mat='bare', segs=4, rot=(0, 45, 0))
    ring_ribs(b, 'spk_rib', -0.2050, 5, 0.0055, 0.0046, w=0.0018, mat='metal', z=ZR, segs=20)
    ub_clip(b, -0.1350, ZR)
    b.text('t_ub', 'VANE', 0.0018, (0.0081, 0.0, -0.0060), side='right')


@part(id="battle_ub_rod", name="Cleaning Rod", slot="underbarrel", fits=["battle"],
      mods=dict(mobility=-0.01),
      desc="Plain steel cleaning rod stowed under the forend. Almost weightless, no bayonet.")
def battle_ub_rod(b):
    ub_hinge(b)
    ZR = -0.0090
    b.cyl('rod', 0.0026, 0.2400, (0, -0.1150, ZR), mat='bare', segs=18, bevel=0.0003)
    b.lathe('tip', [(0.0, 0.0020), (0.0020, 0.0035), (0.0120, 0.0035), (0.0140, 0.0026)], loc=(0, -0.2490, ZR), mat='metal', segs=18)
    cut_each(b, b.objs[-1], [b.box('tip_slot', (0.0080, 0.0080, 0.0012), (0, -0.2440, ZR), bevel=0)])
    ub_clip(b, -0.1350, ZR)


# ============================================================================ stocks (stock-local: origin at the receiver's
# rear face, y = +0.250 is the receiver's front face; the bedding runs forward under the action)
MW_L0, MW_L1 = MW_Y0 + 0.250, MW_Y1 + 0.250
TRIG_L = TRIG_Y + 0.250


def bedding_cuts(b, body):
    """Magwell and trigger openings through the bedding under the action."""
    cut_each(b, body, [b.box('mw_hole', (0.0276, MW_L1 - MW_L0, 0.05), (0, (MW_L0 + MW_L1) / 2, -0.030), bevel=0)])
    cut_each(b, body, [b.stadium('trig_slot', 0.016, 0.0070, 0.06, (0, TRIG_L, -0.040), long='Y', deep='Z')])
    # receiver inletting: the action sits IN the wood up to the top line
    cut_each(b, body, [b.box('inlet', (0.0306, 0.244, 0.030), (0, 0.126, 0.0080), bevel=0)])


def wood_stock(b, cheek=False):
    secs = [S(-0.2620, 0.0420, 0.1340, 0.008, -0.0590, rt=0.014, rb=0.009),
            S(-0.2000, 0.0410, 0.1140, 0.008, -0.0500, rt=0.014, rb=0.010),
            S(-0.1200, 0.0370, 0.0800, 0.008, -0.0360, rt=0.013, rb=0.012),
            S(-0.0700, 0.0340, 0.0820, 0.008, -0.0390, rt=0.013, rb=0.014),
            S(-0.0300, 0.0330, 0.0700, 0.008, -0.0340, rt=0.013, rb=0.013),
            S(0.0050, 0.0390, 0.0500, 0.008, -0.0250, rt=0.010, rb=0.012),
            S(0.0400, 0.0440, 0.0400, 0.008, -0.0235, rt=0.005, rb=0.012),
            S(0.1950, 0.0450, 0.0390, 0.008, -0.0235, rt=0.005, rb=0.012),
            S(0.2500, 0.0430, 0.0290, 0.008, -0.0185, rt=0.005, rb=0.012)]
    body = b.loft('stock', secs, mat='wood', bevel=0.0, interp=4, segs=6)
    bedding_cuts(b, body)
    if cheek:
        # Monte-Carlo comb and a raised cheek piece on the left
        b.loft('comb', [S(-0.2560, 0.0300, 0.0140, 0.007, 0.0105, rt=0.007, rb=0.003),
                        S(-0.2200, 0.0320, 0.0180, 0.008, 0.0120, rt=0.008, rb=0.003),
                        S(-0.1300, 0.0300, 0.0160, 0.008, 0.0090, rt=0.008, rb=0.003),
                        S(-0.0950, 0.0200, 0.0060, 0.003, 0.0030, rt=0.003, rb=0.002)], mat='wood', bevel=0.0, interp=3)
        b.loft('cheekpc', [S(-0.2400, 0.0080, 0.0420, 0.004, -0.0150, x=-0.0195),
                           S(-0.2200, 0.0110, 0.0500, 0.005, -0.0130, x=-0.0205),
                           S(-0.1500, 0.0100, 0.0440, 0.005, -0.0120, x=-0.0195),
                           S(-0.1200, 0.0040, 0.0300, 0.002, -0.0110, x=-0.0180)], mat='wood', bevel=0.0, interp=3)
        # rubber recoil pad with a black spacer
        b.loft('spacer', [S(-0.2660, 0.0420, 0.1340, 0.008, -0.0590, rt=0.014, rb=0.009),
                          S(-0.2600, 0.0420, 0.1340, 0.008, -0.0590, rt=0.014, rb=0.009)], mat='secondary', bevel=0.0003, interp=0)
        pad = b.loft('pad', [S(-0.2860, 0.0400, 0.1300, 0.008, -0.0590, rt=0.014, rb=0.010),
                             S(-0.2780, 0.0430, 0.1360, 0.009, -0.0590, rt=0.015, rb=0.010),
                             S(-0.2650, 0.0430, 0.1360, 0.009, -0.0590, rt=0.015, rb=0.010)], mat='rubber', bevel=0.0, interp=1)
        cut_each(b, pad, [mbox(b, 'pad_gr', [((0.06, 0.0030, 0.0018), (0, -0.2860, 0.0000 - i * 0.0100)) for i in range(11)], bevel=0)])
    else:
        # steel butt plate with a trap door outline, screws and checkering
        bp = b.loft('buttplate', [S(-0.2760, 0.0400, 0.1320, 0.008, -0.0590, rt=0.014, rb=0.009),
                                  S(-0.2720, 0.0436, 0.1370, 0.009, -0.0590, rt=0.015, rb=0.010),
                                  S(-0.2640, 0.0436, 0.1370, 0.009, -0.0590, rt=0.015, rb=0.010),
                                  S(-0.2590, 0.0426, 0.1360, 0.009, -0.0590, rt=0.015, rb=0.010)], mat='metal', bevel=0.0,
                      interp=1)
        cut_each(b, bp, [b.stadium('trap_line', 0.046, 0.0190, 0.0016, (0, -0.2760, -0.0700), long='Z', deep='Y')])
        b.stadium('trap_door', 0.043, 0.0160, 0.0018, (0, -0.2757, -0.0700), long='Z', deep='Y', mat='bare', bevel=0.0003)
        b.cyl('trap_hinge', 0.0018, 0.0150, (0, -0.2768, -0.0480), axis='X', mat='metal', segs=12)
        mbox(b, 'bp_check', [((0.0300, 0.0010, 0.0012), (0, -0.2762, -0.0020 - i * 0.0045)) for i in range(7)] +
             [((0.0260, 0.0010, 0.0012), (0, -0.2762, -0.1000 - i * 0.0045)) for i in range(5)], mat='metal', bevel=0)
        screws(b, 'bp_s', [(0, -0.2760, 0.0035), (0, -0.2760, -0.1180)], axis='-Y', r=0.0026, kind='slot', mat='bare')
        # heel and toe tangs wrapping onto the wood
        b.loft('heel_tang', [S(-0.2620, 0.0200, 0.0040, 0.0015, 0.0090), S(-0.2380, 0.0140, 0.0030, 0.0012, 0.0085)],
               mat='metal', bevel=0.0003, interp=0)
    # steel inlay plate on the right of the butt with markings
    b.loft('inlay', [S(-0.2100, 0.0016, 0.0180, 0.0007, -0.0480, x=0.0206),
                     S(-0.1700, 0.0016, 0.0180, 0.0007, -0.0460, x=0.0198)], mat='bare', bevel=0.0, interp=0)
    b.text('t_inlay', 'BR-48', 0.0030, (0.0215, -0.1900, -0.0470), side='right')
    screws(b, 'inl_s', [(0.0210, -0.2050, -0.0480), (0.0202, -0.1750, -0.0460)], axis='X', r=0.0010, height=0.0004, mat='metal')
    # sling stud under the butt and a cross bolt through the wrist
    toe_z = -0.1090
    b.cyl('stud_base', 0.0060, 0.0030, (0, -0.1950, toe_z + 0.0030), axis='Z', mat='metal', segs=20)
    b.cyl('stud', 0.0040, 0.0100, (0, -0.1950, toe_z - 0.0010), axis='Z', mat='bare', segs=16)
    b.tube('stud_ring', 0.0095, 0.0068, 0.0040, (0, -0.1950, toe_z - 0.0120), axis='X', mat='bare', segs=28)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.cyl('xb%d' % sx, 0.0045, 0.0010, (sx * 0.0178, 0.0080, -0.0290), axis='X', mat='metal', segs=20, bevel=0.0002)
        b.screw('xb_s%d' % sx, (sx * 0.0183, 0.0080, -0.0290), axis=ax, r=0.0026, height=0.0007, kind='slot', mat='bare')
    # wrist checkering panels (shallow grooves)
    for sx in (1, -1):
        for k in range(6):
            cut_each(b, body, [b.box('chk%d_%d' % (sx, k), (0.0030, 0.0009, 0.040),
                                     (sx * 0.0172, -0.0600 + k * 0.0060, -0.0480), rot=(35, 0, 0), bevel=0)])
    b.fx('hand_r', (0, -0.0350, -0.0420), rot=(-55, 0, 0))


@part(id="battle_stock_wood", name="Service Walnut Stock", slot="stock", fits=["battle"], mods={},
      desc="One-piece oiled walnut stock with a semi-pistol-grip wrist, steel butt plate with trap door and a sling stud.")
def battle_stock_wood(b):
    wood_stock(b)


@part(id="battle_stock_cheek", name="Match Cheek-Piece Stock", slot="stock", fits=["battle"],
      mods=dict(recoil=-0.07, spread=-0.04, adsTime=0.04, mobility=-0.03),
      desc="Walnut match stock with a raised Monte-Carlo comb, a left cheek piece and a rubber recoil pad.")
def battle_stock_cheek(b):
    wood_stock(b, cheek=True)


@part(id="battle_stock_chassis", name="Polymer Chassis Stock", slot="stock", fits=["battle"],
      mods=dict(recoil=-0.09, adsTime=-0.04, mobility=-0.06, loudness=0.0, spread=0.03),
      desc="Modern polymer chassis with a vertical pistol grip and a skeleton butt. Controls recoil and points fast, "
           "but it is bulkier and the grip rakes the hold off the bore line.")
def battle_stock_chassis(b):
    # bedding block under the action
    bed = b.loft('bed', [S(0.0000, 0.0420, 0.0440, 0.004, -0.0210, rt=0.003, rb=0.006),
                         S(0.2400, 0.0440, 0.0420, 0.004, -0.0200, rt=0.003, rb=0.006),
                         S(0.2500, 0.0400, 0.0380, 0.004, -0.0190, rt=0.003, rb=0.005)], mat='secondary', bevel=0.0008,
                 interp=0)
    bedding_cuts(b, bed)
    for sx in (1, -1):
        cut_each(b, bed, [mslot(b, 'bed_pk%d' % sx, [(0.050, 0.0110, 0.006, (sx * 0.0222, 0.2050, -0.0260))])])
        cut_each(b, bed, [mslot(b, 'bed_pk2%d' % sx, [(0.032, 0.0110, 0.006, (sx * 0.0222, 0.0300, -0.0260))])])
    # pistol grip
    GT = Vector((0, 0.0150, -0.0420))
    RAKE = 18.0
    vloft(b, 'grip', [(0.000, 0.0300, 0.050, 0.008), (0.012, 0.0280, 0.044, 0.010), (0.045, 0.0310, 0.046, 0.012),
                      (0.080, 0.0300, 0.047, 0.011), (0.096, 0.0330, 0.052, 0.009)], tuple(GT), rake=RAKE, mat='secondary')
    d = Vector((0, -math.sin(math.radians(RAKE)), -math.cos(math.radians(RAKE))))
    for sx in (-1, 1):
        mbox(b, 'grip_tex%d' % sx, [((0.0016, 0.026, 0.0030), tuple(GT + d * (0.028 + i * 0.008) + Vector((sx * 0.0155, 0, 0))),
                                     (-RAKE, 0, 0)) for i in range(7)], mat='rubber', bevel=0.0005)
    b.box('grip_cap', (0.035, 0.055, 0.005), tuple(GT + d * 0.098), rot=(-RAKE, 0, 0), mat='metal', bevel=0.0015)
    b.fx('hand_r', tuple(GT + d * 0.050), rot=(-RAKE, 0, 0))
    # skeleton butt: upper beam, lower strut, butt plate, cheek riser
    frame = side(b, 'frame', [(0.0300, -0.0420), (0.0000, -0.0020, 0.004), (-0.2350, 0.0020, 0.006), (-0.2350, -0.1150, 0.006),
                              (-0.2100, -0.1150, 0.010), (-0.0200, -0.0560, 0.010)], 0.0340, r=0.003, mat='secondary', round=0.0070, n=4)
    cut_each(b, frame, [b.profile('win', fillet([(-0.0450, -0.0160), (-0.2150, -0.0130), (-0.2150, -0.0970), (-0.1950, -0.0980)], 0.008, n=4), 0.06)])
    b.loft('riser', [S(-0.2250, 0.0300, 0.0140, 0.006, 0.0080, rt=0.0065, rb=0.002),
                     S(-0.1000, 0.0300, 0.0140, 0.006, 0.0070, rt=0.0065, rb=0.002),
                     S(-0.0800, 0.0200, 0.0060, 0.003, 0.0020)], mat='secondary', bevel=0.0006)
    b.cyl('riser_knob', 0.0060, 0.0050, (0.0195, -0.1600, -0.0070), axis='X', mat='metal', segs=24, bevel=0.0005)
    side(b, 'bplate', [(-0.2350, 0.0080), (-0.2440, 0.0080), (-0.2440, -0.1180), (-0.2350, -0.1180)], 0.0380, r=0.003,
         mat='metal', round=0.0050)
    pad = side(b, 'pad', [(-0.2440, 0.0075), (-0.2600, 0.0085, 0.006), (-0.2600, -0.1130, 0.006), (-0.2440, -0.1175)], 0.0400,
               r=0.003, mat='rubber', round=0.0060)
    cut_each(b, pad, [mbox(b, 'pad_gr', [((0.06, 0.0030, 0.0018), (0, -0.2600, -0.0050 - i * 0.0100)) for i in range(10)], bevel=0)])
    b.cyl('qd', 0.0060, 0.0360, (0, -0.2250, -0.1000), axis='X', mat='metal', segs=20)
    b.text('t_ch', 'VANE  CH-2', 0.0026, (0.0171, -0.1300, -0.0060), side='right')


# ============================================================================ magazines
MAG_W = 0.0260
MAG_D = 0.0390     # half depth (front/back)


def box_mag(b, n, L):
    """Steel double-stack box magazine. Origin = feed lips (top centre); body straight down -Z for L."""
    body = b.profile('body', rrect(-MAG_D, MAG_D, -L, -0.0040, 0.0035), MAG_W, mat='metal', round=0.0030)
    cut_each(b, body, [b.box('hollow', (MAG_W - 0.0020, 2 * MAG_D - 0.0030, 0.030), (0, 0, -0.0130), bevel=0)])
    for sx in (1, -1):
        side(b, 'lip%d' % sx, [(0.0200, -0.0085), (0.0200, -0.0045, 0.002), (0.0120, -0.0012, 0.003), (-0.0360, -0.0012, 0.001),
                               (-0.0380, -0.0085)], 0.0024, r=0.001, x=sx * 0.0115, mat='metal', round=0.0008, n=2)
    # pressed side panel (raised), front spine, rear catch lug
    for sx in (1, -1):
        side(b, 'panel%d' % sx, rrect(-0.0300, 0.0300, -L + 0.012, -0.040, 0.004), 0.0016, x=sx * (MAG_W / 2), mat='metal',
             round=0.0006, n=3)
    for k, zr in enumerate([-0.0300] + ([-L + 0.0200] if L > 0.08 else [])):
        side(b, 'band%d' % k, rrect(-MAG_D - 0.0006, MAG_D + 0.0006, zr - 0.0025, zr + 0.0025, 0.0018), MAG_W + 0.0012,
             mat='metal', round=0.0008, n=2)
    side(b, 'spine', rrect(MAG_D - 0.0020, MAG_D + 0.0015, -L + 0.008, -0.036, 0.0012), 0.0100, mat='metal', round=0.0012, n=2)
    side(b, 'catch_lug', rrect(-MAG_D - 0.0025, -MAG_D + 0.0010, -0.0450, -0.0380, 0.0010), 0.0120, mat='bare', round=0.0010, n=2)
    # floorplate with tabs
    fp = side(b, 'floor', [(-MAG_D - 0.0030, -L + 0.0030), (MAG_D + 0.0040, -L + 0.0030), (MAG_D + 0.0050, -L - 0.0050, 0.002),
                           (-MAG_D - 0.0030, -L - 0.0050, 0.002)], MAG_W + 0.0040, r=0.0015, mat='metal', round=0.0020)
    cut_each(b, fp, [b.stadium('fp_hole', 0.012, 0.0050, 0.02, (0, -0.0150, -L - 0.0050), long='Y', deep='Z')])
    b.cyl('fp_btn', 0.0022, 0.0020, (0, -0.0150, -L - 0.0040), axis='Z', mat='bare', segs=14)
    b.text('t_cnt', str(n), 0.0045, (MAG_W / 2 + 0.0010, 0.0, -L + 0.020), side='right')
    b.text('t_mk', 'VANE 7.7', 0.0024, (-(MAG_W / 2 + 0.0010), 0.0, -L + 0.020), side='left')
    # visible top rounds (double stack), round_0 at the lips
    for i in range(3):
        x = 0.0050 if i % 2 == 0 else -0.0050
        cartridge(b, i, (x, -RND_LEN / 2 + 0.0010, -0.0060 - i * 0.0058))


@part(id="battle_mag_10", name="10-Round Box", slot="magazine", fits=["battle"],
      mods=dict(mobility=0.03, adsTime=-0.03), props=dict(magSize=10, reloadTime=2.2, visibleRounds=3),
      desc="Short steel 10-rounder that sits almost flush with the stock.")
def battle_mag_10(b):
    box_mag(b, 10, 0.0640)


@part(id="battle_mag_20", name="20-Round Box", slot="magazine", fits=["battle"], mods={},
      props=dict(magSize=20, reloadTime=2.6, visibleRounds=3),
      desc="Standard pressed-steel 20-round box magazine.")
def battle_mag_20(b):
    box_mag(b, 20, 0.0980)


@part(id="battle_mag_30", name="30-Round Box", slot="magazine", fits=["battle"],
      mods=dict(mobility=-0.05, adsTime=0.05), props=dict(magSize=30, reloadTime=3.0, visibleRounds=3),
      desc="Long steel 30-rounder. More to shoot, heavier and slower to change.")
def battle_mag_30(b):
    box_mag(b, 30, 0.1380)


# ============================================================================ second receiver: designated-marksman variant
@part(id="battle_receiver_longwatch", name="Vane DM-52 Longwatch", slot="receiver",
      base=dict(damage=54, fireRate=360, recoil=2.1, spread=0.9, adsTime=0.34, mobility=0.84, range=145,
                velocity=890, loudness=1.2, modes=["semi"], caliber="7.7 LR",
                **{"class": "rifle"}, action="auto", feed="mag", pellets=1, adsSpread=0.05),
      props=dict(platform="BATTLE", boltTravel=0.075),
      desc="Closed-top milled marksman action with a full-length scope rail, side ejection and a drum rear sight: "
           "semi-automatic only, harder hitting and more precise, slower to handle.")
def battle_receiver_longwatch(b):
    TOP = 0.0180                                   # milled body top; the ribbed cover carries the rail base up to RAIL_Z
    # ================================================================ milled body, square shouldered, closed top
    body = b.loft('rcv', [S(-0.2500, 0.0230, 0.0230, 0.006, 0.0040),
                          S(-0.2440, 0.0290, 0.0290, 0.005, 0.0035, rt=0.006, rb=0.003),
                          S(-0.2300, 0.0300, 0.0300, 0.004, 0.0030, rt=0.0045, rb=0.003),
                          S(-0.0500, 0.0300, 0.0300, 0.004, 0.0030, rt=0.0045, rb=0.003),
                          S(-0.0460, 0.0300, 0.0300, 0.004, 0.0030, rt=0.0045, rb=0.003)], mat='primary', bevel=0.0008,
                  interp=1)
    # side ejection port (right): deep pocket the bolt carrier runs in
    cut_each(b, body, [b.profile('port', fillet([(-0.1790, 0.0000), (-0.0780, 0.0000), (-0.0780, 0.0135),
                                                 (-0.1730, 0.0135), (-0.1790, 0.0080)], 0.0028), 0.0170, loc=(0.0118, 0, 0))])
    # milled panels: long one on the left for the markings, short one behind the port on the right
    cut_each(b, body, [b.profile('pk_l', fillet([(-0.2360, -0.0030), (-0.0700, -0.0030), (-0.0640, 0.0030), (-0.0640, 0.0125),
                                                 (-0.2360, 0.0125)], 0.0030), 0.010, loc=(-0.0188, 0, 0))])
    cut_each(b, body, [b.profile('pk_r', fillet([(-0.2360, -0.0030), (-0.1980, -0.0030), (-0.1930, 0.0030), (-0.1930, 0.0125),
                                                 (-0.2360, 0.0125)], 0.0030), 0.010, loc=(0.0188, 0, 0))])
    # barrel trunnion: rounded-square block with a clamp slot and cross bolts
    tr = b.loft('trunnion', [S(-0.0480, 0.0300, 0.0300, 0.006, 0.0030, rt=0.008), S(-0.0440, 0.0336, 0.0340, 0.008, 0.0030, rt=0.012),
                             S(-0.0030, 0.0336, 0.0340, 0.008, 0.0030, rt=0.012), S(0.0000, 0.0316, 0.0320, 0.008, 0.0030, rt=0.012)],
                mat='primary', bevel=0.0006, interp=1)
    cut_each(b, tr, [mslot(b, 'tr_slot', [(0.0200, 0.0016, 0.0030, (-0.0168, -0.0230, 0.0120))])])
    screws(b, 'tr_s', [(0.0166, -0.0350, 0.0120), (0.0166, -0.0110, 0.0120)], axis='X', r=0.0024, kind='hex', mat='bare', height=0.0012)
    screws(b, 'tr_sl', [(-0.0168, -0.0350, 0.0070)], axis='-X', r=0.0026, kind='hex', mat='bare', height=0.0012)
    # two shrunk-on bands and a flat sighting rib on top of the trunnion
    for k, y in enumerate((-0.0420, -0.0080)):
        b.loft('tr_band%d' % k, [S(y - 0.0030, 0.0350, 0.0354, 0.0085, 0.0030, rt=0.0125), S(y + 0.0030, 0.0350, 0.0354, 0.0085, 0.0030, rt=0.0125)],
               mat='metal', bevel=0.0004, interp=0, segs=5)
    b.loft('tr_rib', [S(-0.0390, 0.0090, 0.0024, 0.0010, 0.0204), S(-0.0110, 0.0090, 0.0024, 0.0010, 0.0204)],
           mat='metal', bevel=0.0003, interp=0, segs=2)
    # ribbed top cover with the full-length rail
    cov = b.loft('cover', [S(-0.2060, 0.0240, 0.0060, 0.002, 0.0200, rt=0.0050), S(-0.2000, 0.0270, 0.0080, 0.002, 0.0200, rt=0.0070),
                           S(-0.0540, 0.0270, 0.0080, 0.002, 0.0200, rt=0.0070), S(-0.0480, 0.0240, 0.0060, 0.002, 0.0200, rt=0.0050)],
                 mat='metal', bevel=0.0005, interp=1)
    cut_each(b, cov, [mbox(b, 'cov_gr', [((0.0400, 0.0030, 0.0030), (0, -0.1900 + i * 0.0145, 0.0235)) for i in range(10)], bevel=0)])
    b.rail('rail', 0.150, (0, -0.2020, RAIL_Z))
    screws(b, 'cov_s', [(0.0135, -0.1950, 0.0205), (0.0135, -0.0590, 0.0205)], axis='X', r=0.0018, kind='slot', height=0.0008)
    screws(b, 'cov_sl', [(-0.0135, -0.1950, 0.0205), (-0.0135, -0.0590, 0.0205)], axis='-X', r=0.0018, kind='slot', height=0.0008)
    # case deflector behind the port
    side(b, 'deflector', [(-0.1810, 0.0010), (-0.1810, 0.0130), (-0.1880, 0.0120, 0.003), (-0.1910, 0.0050, 0.003), (-0.1895, 0.0010)],
         0.0060, x=0.0160, mat='primary', round=0.0015, r=0.0012, n=2)
    # fixed gas tube stub along the right of the trunnion (fills the forend's relief), with its bracket
    b.cyl('gas_tube', 0.0036, 0.0700, (0.0190, -0.0100, 0.0020), mat='metal', segs=18, bevel=0.0003)
    b.cyl('gas_tip', 0.0042, 0.0080, (0.0190, 0.0240, 0.0020), mat='bare', segs=18, bevel=0.0004)
    gd = b.loft('gas_brkt', [S(-0.0460, 0.0100, 0.0120, 0.0030, 0.0020, x=0.0180), S(-0.0340, 0.0100, 0.0120, 0.0030, 0.0020, x=0.0180)],
                mat='primary', bevel=0.0004, interp=0)
    # bolt hold-open (left) and rotary safety (right rear) with its markings
    side(b, 'hold_open', [(-0.0640, 0.0060), (-0.0500, 0.0080, 0.002), (-0.0490, 0.0020, 0.002), (-0.0640, 0.0000)],
         0.0024, x=-0.0162, mat='metal', round=0.0007, r=0.0010)
    b.cyl('sf_hub', 0.0050, 0.0024, (0.0156, -0.2200, 0.0050), axis='X', mat='metal', segs=20, bevel=0.0004)
    side(b, 'sf_lever', [(-0.2215, 0.0025), (-0.2185, 0.0025), (-0.2020, 0.0075, 0.0015), (-0.2030, 0.0105, 0.0015),
                         (-0.2215, 0.0075)], 0.0022, x=0.0176, mat='metal', round=0.0007, r=0.0008, n=2)
    b.cyl('sf_dot', 0.0010, 0.0006, (0.0146, -0.1990, 0.0020), axis='X', mat='accent', segs=10, bevel=0)

    # ================================================================ rear sight: hooded rotary drum on the heel
    YS = -0.2220
    b.loft('rs_base', [S(YS - 0.0170, 0.0230, 0.0050, 0.0018, TOP + 0.0015), S(YS + 0.0140, 0.0230, 0.0050, 0.0018, TOP + 0.0015)],
           mat='metal', bevel=0.0005, interp=0)
    drum = b.cyl('rs_drum', 0.0080, 0.0230, (0, YS, 0.0325), axis='Z', mat='metal', segs=28, bevel=0.0006)
    cut_each(b, drum, [b.cyl('rs_hole', 0.0019, 0.03, (0, YS, SIGHT_Z), segs=16, bevel=0)])
    cut_each(b, drum, [mbox(b, 'rs_notch', [((0.0050, 0.0030, 0.0040), (0.0, YS - 0.0080 * math.cos(a), SIGHT_Z + 0.0060))
                                            for a in (0, math.pi)], bevel=0)])
    b.tube('rs_knurl', 0.0092, 0.0078, 0.0040, (0, YS, 0.0250), axis='Z', mat='bare', segs=28, bevel=0.0003)
    b.cyl('rs_cap', 0.0066, 0.0016, (0, YS, 0.0448), axis='Z', mat='bare', segs=24, bevel=0.0004)
    b.cyl('rs_wind', 0.0048, 0.0050, (0.0148, YS + 0.0050, 0.0255), axis='X', mat='bare', segs=20, bevel=0.0004)
    mbox(b, 'rs_wind_k', [((0.0050, 0.0010, 0.0010), (0.0148, YS + 0.0050 + 0.0048 * math.sin(a * math.pi / 5),
                                                       0.0255 + 0.0048 * math.cos(a * math.pi / 5)), (-a * 36, 0, 0))
                          for a in range(10)], mat='bare', bevel=0)
    mbox(b, 'rs_knurl_k', [((0.0012, 0.0012, 0.0040), (0.0092 * math.sin(a * math.pi / 8), YS + 0.0092 * math.cos(a * math.pi / 8), 0.0250),
                            (0, 0, -a * 22.5)) for a in range(16)], mat='bare', bevel=0)
    for sx in (1, -1):
        side(b, 'rs_wing%d' % sx, [(YS - 0.0160, TOP + 0.0030), (YS + 0.0130, TOP + 0.0030), (YS + 0.0100, 0.0300, 0.002),
                                  (YS - 0.0020, 0.0335, 0.003), (YS - 0.0120, 0.0335, 0.003)], 0.0022, x=sx * 0.0112, mat='metal',
             round=0.0007, r=0.0012)

    # ================================================================ floorplate, flared magwell, squared guard, controls
    plate = b.loft('floor', [S(-0.2240, 0.0240, 0.0050, 0.0020, (PLATE_Z0 + PLATE_Z1) / 2),
                             S(-0.2180, 0.0300, 0.0050, 0.0022, (PLATE_Z0 + PLATE_Z1) / 2),
                             S(-0.0620, 0.0320, 0.0050, 0.0022, (PLATE_Z0 + PLATE_Z1) / 2),
                             S(-0.0560, 0.0260, 0.0050, 0.0020, (PLATE_Z0 + PLATE_Z1) / 2)], mat='metal', bevel=0.0005, interp=0)
    cut_each(b, plate, [b.box('mw_cut', (0.0272, MW_Y1 - MW_Y0, 0.03), (0, (MW_Y0 + MW_Y1) / 2, -0.044), bevel=0)])
    fun = vloft(b, 'mw_funnel', [(0.0000, 0.0340, MW_Y1 - MW_Y0 + 0.0090, 0.0030), (0.0060, 0.0350, MW_Y1 - MW_Y0 + 0.0100, 0.0032),
                                 (0.0120, 0.0390, MW_Y1 - MW_Y0 + 0.0150, 0.0040)], (0, (MW_Y0 + MW_Y1) / 2, -0.0445),
                mat='primary', bevel=0.0006, segs=4, interp=1)
    cut_each(b, fun, [b.box('mw_cut2', (0.0272, MW_Y1 - MW_Y0, 0.04), (0, (MW_Y0 + MW_Y1) / 2, -0.050), bevel=0)])
    cut_each(b, fun, [b.box('lug_cut', (0.0140, 0.0080, 0.03), (0, MW_Y0 - 0.0030, -0.052), bevel=0)])
    side(b, 'guard', [(-0.2140, -0.0440), (-0.2140, -0.0780, 0.007), (-0.1590, -0.0780, 0.005), (-0.1540, -0.0650, 0.004),
                      (-0.1540, -0.0440), (-0.1600, -0.0440), (-0.1600, -0.0640, 0.003), (-0.1630, -0.0725, 0.004),
                      (-0.2085, -0.0725, 0.005), (-0.2085, -0.0440)], 0.0120, mat='metal', round=0.0028, r=0.001, n=3)
    b.cyl('guard_pin', 0.0020, 0.0140, (0, -0.2110, -0.0460), axis='X', mat='bare', segs=12)
    # straight match trigger with a set screw
    side(b, 'trigger', [(-0.1725, -0.0430), (-0.1730, -0.0640, 0.0008), (-0.1755, -0.0672, 0.0012), (-0.1795, -0.0655, 0.0012),
                        (-0.1790, -0.0430)], 0.0064, r=0.0008, mat='bare', round=0.0012, n=2)
    # long paddle magazine release between the magwell and the guard
    pad = side(b, 'mag_catch', [(-0.1525, -0.0465), (-0.1480, -0.0465), (-0.1455, -0.0700, 0.002), (-0.1505, -0.0715, 0.002)],
               0.0150, mat='bare', round=0.0012, r=0.0008, n=2)

    # ================================================================ markings
    b.text('t_name', 'VANE  DM-52', 0.0032, (-0.0140, -0.1400, 0.0075), side='left')
    b.text('t_sub', 'LONGWATCH', 0.0022, (-0.0140, -0.1400, 0.0015), side='left')
    b.text('t_cal', '7.7 LR', 0.0024, (-0.0170, -0.0180, 0.0030), side='left')
    b.text('t_sn', 'No 11362', 0.0020, (-0.0140, -0.2150, 0.0045), side='left')
    b.text('t_sf', 'S   F', 0.0018, (0.0140, -0.2100, -0.0005), side='right')

    # ================================================================ bolt carrier with a paddle handle (animated)
    BN = 'anim_bolt'
    car = b.cyl('carrier', 0.0084, 0.0940, (0.0018, -0.1250, 0.0068), mat='bare', segs=28, bevel=0.0004, node=BN)
    cut_each(b, car, [mslot(b, 'car_fl', [(0.0500, 0.0030, 0.004, (0.0102, -0.1350, 0.0068))])])
    b.cyl('bolt_head', 0.0070, 0.0100, (0.0018, -0.0810, 0.0068), mat='bare', segs=24, node=BN)
    b.box('extractor', (0.0020, 0.0120, 0.0030), (0.0088, -0.0840, 0.0105), mat='metal', bevel=0.0003, node=BN)
    b.cyl('handle', 0.0032, 0.0140, (0.0165, -0.0900, 0.0068), axis='X', mat='bare', segs=16, node=BN)
    hk = side(b, 'handle_pad', [(-0.1010, 0.0018), (-0.0850, 0.0018, 0.002), (-0.0820, 0.0068, 0.003), (-0.0850, 0.0118, 0.002),
                                (-0.1010, 0.0118)], 0.0140, x=0.0290, mat='bare', round=0.0026, r=0.0018, node=BN)
    cut_each(b, hk, [mbox(b, 'hk_ser', [((0.0200, 0.0014, 0.0014), (0.0290, -0.0985 + i * 0.0030, 0.0118)) for i in range(4)], bevel=0)])

    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['battle'], default='battle_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['battle'], default='battle_fe_wood', label='Forend')
    b.socket('stock', (0, -0.250, 0), slot='stock', tags=['battle'], default='battle_stock_wood')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['battle'], default='battle_mag_20')
    b.socket('optic', (0, -0.130, RAIL_Z + 0.0095), slot='optic', tags=['pic'], default=None)
    b.fx('eject', (0.0100, -0.0950, 0.0160))
    b.fx('sight', (0, YS, SIGHT_Z))
