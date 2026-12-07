"""Railgun platform (group `railgun`): Kessler-Voss MR-8 "Lance", an 8 mm sabot electromagnetic anti-materiel rifle.

Receiver datum (origin = bore axis at the front face of the upper):
    upper       y [-0.420, 0]     z [-0.040, +0.040]   width 64 mm (front band 72 mm), rail base z = 0.040, top z = 0.0495
    capacitors  two per side, y [-0.392, -0.240], axes x = +-0.0335, z = +0.0185 / -0.0135, r = 14.5 mm
    bus bars    copper, both sides: upper z = +0.026 (runs over the front band to y = 0), lower z = -0.030
    lower       y [-0.388, -0.004]  bottom flat z = -0.058 (grip flat y in [-0.372, -0.185])
    front block y [-0.052, 0]  z [-0.064, -0.034], 72 mm wide: the forend butts against it
    magwell     inner 32 x 86 mm, centred y = -0.125, mouth z = -0.075; magazine socket z = -0.040
    grip        socket (0, -0.262, -0.058)  (ar_grip)
    stock       socket (0, -0.420, 0)
    optic       socket (0, -0.300, 0.0495)
Rail assembly (slot `barrel`): two conductor rails stacked ABOVE and BELOW the bore so the gap shows in side view.
    copper faces at z = +-0.008, steel backing out to z = +-0.029, 30 mm wide; breech housing 58 x 74 mm, y [0, 0.072];
    spacers 40 x 64 mm, bracing rings 58 x 74 mm (everything stays inside |x| < 0.030, z > -0.038).
Forend (slot `handguard`): a LOWER trough only: outer 74 mm wide, z [-0.064, -0.012], trough floor z = -0.040,
    inner half width 31 mm.
"""
import math
import bmesh
from mathutils import Vector
from lib import part, _xf

TAG = ['railgun']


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


def mcyl(b, name, cyls, mat='metal', segs=12, bevel=0.0, node=None):
    """Many X-axis cylinders in one mesh. cyls = [(r, length, loc), ...]."""
    bm = bmesh.new()
    for r, ln, loc in cyls:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=ln)
        bmesh.ops.transform(bm, matrix=_xf(loc, (0, 90, 0)), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def lite_rail(b, name, length, loc, rot=(0, 0, 0), mat='metal'):
    """Picatinny section with b.rail dimensions but unbevelled teeth (cheap)."""
    bm = bmesh.new()
    n = max(1, int(length / 0.010))
    y0 = (length - (n * 0.010 - 0.0048)) / 2
    res = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.0156, length, 0.0055), verts=res['verts'])
    bmesh.ops.translate(bm, vec=(0, length / 2, 0.00275), verts=res['verts'])
    for i in range(n):
        t = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.0212, 0.0052, 0.0042), verts=t['verts'])
        bmesh.ops.translate(bm, vec=(0, y0 + i * 0.010 + 0.0026, 0.0074), verts=t['verts'])
    return b._add(name, bm, loc, rot, mat, 0.0, None)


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


def zloft(b, name, sections, yc, mat='primary', bevel=0.0008, segs=6, interp=3):
    """Loft running up the Z axis (sections keyed by world z), centred at world y = yc.
    Each section: dict(z=, w= (X width), d= (Y depth), r=)."""
    secs = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('ry', 0.0), x=s.get('x', 0.0))
            for s in sections]
    return b.loft(name, secs, loc=(0, yc, 0), rot=(90, 0, 0), mat=mat, bevel=bevel, segs=segs, interp=interp)


def cable(b, name, pts, r, mat='rubber', segs=10, sub=6, node=None):
    """Round cable swept along a smooth curve through pts [(x, y, z), ...]."""
    P = [Vector(p) for p in pts]
    path = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for j in range(sub):
            t = j / sub
            path.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
                               (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    path.append(P[-1])
    bm = bmesh.new()
    prev = None
    nx = None
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if nx is None:
            up = Vector((0.31, 0.52, 0.8)).normalized()
            nx = d.cross(up).normalized()
        else:
            nx = (nx - d * nx.dot(d)).normalized()      # parallel transport: no twist
        ny = d.cross(nx).normalized()
        ring = [bm.verts.new(p + nx * (r * math.cos(2 * math.pi * k / segs)) + ny * (r * math.sin(2 * math.pi * k / segs)))
                for k in range(segs)]
        if prev:
            for k in range(segs):
                j = (k + 1) % segs
                bm.faces.new((prev[k], prev[j], ring[j], ring[k]))
        else:
            bm.faces.new(list(reversed(ring)))
        prev = ring
    bm.faces.new(prev)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


RW = 0.064                 # receiver width
HX = RW / 2
UZ0, UZ1 = -0.040, 0.040   # upper bottom / top (rail base)
RT = UZ1 + 0.0095          # rail top surface
REAR = -0.420
LW = 0.058                 # lower width
LOW_Z = -0.058             # lower bottom flat
MAG_Y, MAG_Z = -0.125, -0.040
GRIP_Y = -0.262
CAP_X, CAP_R = 0.0335, 0.0145
CAP_Y0, CAP_Y1 = -0.392, -0.240
CAP_Z = (0.0185, -0.0135)

FE_W, FE_BOT, FE_TOP = 0.074, -0.064, -0.012   # forend outer width / bottom / wall top
TR_HW, TR_Z = 0.031, -0.040                    # forend trough inner half width / floor


def capacitor(b, name, x, z):
    y0, y1 = CAP_Y0, CAP_Y1
    R = CAP_R
    ym = (y0 + y1) / 2 - 0.006
    b.lathe(name, [(y0, 0.0060), (y0, R - 0.0030), (y0 + 0.003, R - 0.0010), (y0 + 0.014, R - 0.0010),
                   (y0 + 0.015, R), (y1 - 0.015, R), (y1 - 0.014, R - 0.0010), (y1 - 0.003, R - 0.0010),
                   (y1, R - 0.0030), (y1, 0.0060)], loc=(x, 0, z), mat='metal', segs=28)
    b.tube(name + '_pol', R + 0.0005, R - 0.002, 0.008, (x, y1 - 0.024, z), mat='accent', segs=28, bevel=0)
    b.cyl(name + '_term', 0.0042, 0.012, (x, y1 + 0.004, z), mat='copper', segs=12, bevel=0)
    b.cyl(name + '_ins', 0.0068, 0.004, (x, y1 + 0.0015, z), mat='secondary', segs=14, bevel=0)
    b.cyl(name + '_gland', 0.0062, 0.006, (x, y0 - 0.002, z), mat='secondary', segs=14, bevel=0)


# ============================================================================ receiver
@part(id="railgun_receiver", name="Kessler-Voss MR-8 Lance Receiver", slot="receiver",
      base={"class": "energy", "beam": "#7fd0ff", "charge": 0.9, "damage": 260, "fireRate": 40, "recoil": 4.0,
            "spread": 2.4, "adsSpread": 0.005, "adsTime": 0.5, "mobility": 0.72, "range": 800, "velocity": 2500,
            "loudness": 1.4, "modes": ["semi"], "caliber": "8 MM SABOT"},
      props=dict(platform="RAILGUN", boltTravel=0.06),
      desc="Armoured breech and capacitor housing of an 8 mm electromagnetic rifle: four capacitors, copper bus bars "
           "and a sliding slug loader. Hold the trigger to charge, then one devastating shot.")
def railgun_receiver(b):
    H = UZ1 - UZ0
    up = b.loft('upper', [
        dict(y=REAR, w=RW - 0.006, h=H - 0.006, z=0, rt=0.014, rb=0.006),
        dict(y=REAR + 0.005, w=RW, h=H, z=0, rt=0.013, rb=0.005),
        dict(y=-0.050, w=RW, h=H, z=0, rt=0.013, rb=0.005),
        dict(y=-0.046, w=RW + 0.008, h=H + 0.004, z=0, rt=0.014, rb=0.006),
        dict(y=-0.004, w=RW + 0.008, h=H + 0.004, z=0, rt=0.014, rb=0.006),
        dict(y=0.0, w=RW + 0.004, h=H, z=0, rt=0.013, rb=0.005)], bevel=0.0008, interp=1)
    # ---- capacitor cradles (both sides), loader port (right), charge-strip recess (left)
    for sx in (1, -1):
        b.cut(up, b.profile('cradle%d' % sx, rrect(-0.402, -0.232, -0.033, 0.036, 0.008), 0.012,
                            loc=(sx * (HX + 0.002), 0, 0)))
    b.cut(up, b.profile('port_sur', rrect(-0.218, -0.082, -0.018, 0.020, 0.006), 0.010, loc=(HX + 0.0035, 0, 0)))
    b.cut(up, b.profile('port_cut', rrect(-0.210, -0.090, -0.013, 0.015, 0.004), 0.040, loc=(0.030, 0, 0)))
    b.cut(up, b.profile('chg_rec', rrect(-0.222, -0.078, -0.010, 0.012, 0.004), 0.010, loc=(-(HX + 0.003), 0, 0)))
    b.cut(up, mslot(b, 'top_gr', [(0.150, 0.0022, 0.0030, (sx * 0.019, -0.130, UZ1), (0, 90, 0)) for sx in (1, -1)]))
    b.rail('top_rail', 0.210, (0, -0.412, UZ1))
    lite_rail(b, 'top_rail_f', 0.170, (0, -0.202, UZ1))
    for yy in (-0.036, ):
        b.loft('rl_blk%d' % int(-yy * 1000), [dict(y=yy - 0.004, w=0.024, h=0.008, z=UZ1 + 0.001, r=0.002),
                                              dict(y=yy + 0.004, w=0.024, h=0.008, z=UZ1 + 0.001, r=0.002)],
               mat='metal', bevel=0.0005, interp=0)
    b.loft('endcap', [dict(y=REAR - 0.0005, w=RW - 0.012, h=H - 0.012, z=0, rt=0.010, rb=0.004),
                      dict(y=REAR + 0.010, w=RW - 0.012, h=H - 0.012, z=0, rt=0.010, rb=0.004)], mat='metal',
           bevel=0.0006, interp=0)
    # ---- capacitors, straps, terminals
    for sx in (1, -1):
        for k, z in enumerate(CAP_Z):
            capacitor(b, 'cap%d_%d' % (sx, k), sx * CAP_X, z)
        for yy in (-0.366, -0.288):
            b.stadium('strap%d_%d' % (sx, int(-yy * 1000)), 0.0635, 0.0320, 0.008, (sx * CAP_X, yy, 0.0025), long='Z',
                      deep='Y', mat='metal', bevel=0.0, segs=10)
    mcyl(b, 'strap_bolts', [(0.0030, 2 * (CAP_X + 0.0172), (0, yy, 0.0025)) for yy in (-0.366, -0.288)], mat='bare',
         segs=6)
    # ---- copper bus bars from the capacitor terminals forward to the rail breech
    BX = HX + 0.002
    bars, clips = [], []
    for sx in (1, -1):
        bars += [((0.004, 0.186, 0.008), (sx * BX, -0.143, 0.026)),          # upper, to the band
                 ((0.010, 0.006, 0.008), (sx * (BX + 0.003), -0.049, 0.026)),  # joggle onto the band
                 ((0.004, 0.047, 0.008), (sx * 0.040, -0.0255, 0.026)),        # over the band to the front face
                 ((0.004, 0.184, 0.007), (sx * BX, -0.144, -0.030)),         # lower, into the band
                 ((0.004, 0.006, 0.0135), (sx * BX, -0.2330, 0.0222)),       # risers from the terminals
                 ((0.004, 0.006, 0.0200), (sx * BX, -0.2330, -0.0235))]
        for yy in (-0.208, -0.150, -0.092):
            clips += [((0.0064, 0.009, 0.0125), (sx * (BX + 0.0002), yy, 0.026)),
                      ((0.0064, 0.009, 0.0115), (sx * (BX + 0.0002), yy, -0.030))]
        clips.append(((0.0064, 0.009, 0.0125), (sx * 0.0402, -0.024, 0.026)))
    mbox(b, 'bus', bars, mat='copper', bevel=0.0006)
    mbox(b, 'bus_clips', clips, mat='secondary', bevel=0)
    mbox(b, 'bus_term', [((0.009, 0.010, 0.011), (sx * (BX + 0.001), -0.053, -0.030)) for sx in (1, -1)], mat='metal',
         bevel=0.0008)
    # ---- applique armour plates on the front band, with cap screws
    PL = [(-0.044, -0.019, 0.002), (-0.006, -0.019, 0.002), (-0.006, 0.019, 0.002), (-0.032, 0.019, 0.002),
          (-0.044, 0.008, 0.002)]
    for sx, ax in ((1, 'X'), (-1, '-X')):
        side(b, 'arm%d' % sx, PL, 0.0034, r=0.002, x=sx * (0.036 + 0.0012), mat='primary', round=0.0010, n=2)
    mcyl(b, 'arm_bolts', [(0.0026, 2 * 0.0399, (0, yy, zz)) for yy, zz in ((-0.038, -0.013), (-0.012, -0.013),
                                                                          (-0.012, 0.013))], mat='bare', segs=6)
    # ---- charge indicator strips (emit): 8 segments on the left, 3 status lights on the right
    mbox(b, 'chg_back', [((0.0010, 0.134, 0.016), (-(HX - 0.0018), -0.150, 0.001))], mat='secondary', bevel=0)
    mbox(b, 'chg_seg', [((0.0012, 0.0125, 0.0090), (-(HX - 0.0012), -0.206 + i * 0.016, 0.001)) for i in range(8)],
         mat='emit', bevel=0)
    mbox(b, 'rdy_seg', [((0.0012, 0.0060, 0.0028), (HX + 0.0004, -0.070 + i * 0.008, -0.004)) for i in range(3)],
         mat='emit', bevel=0)
    # ---- rear takedown pins
    mcyl(b, 'rear_pins', [(0.0046, RW - 0.004, (0, -0.411, -0.030)), (0.0040, RW - 0.004, (0, -0.411, 0.026))],
         mat='bare', segs=16)

    # ---- slug loader / breech block seen through the port (animated) with its cocking handle
    blk = b.loft('breech', [dict(y=-0.152, w=0.016, h=0.024, x=0.018, z=0.001, r=0.004),
                            dict(y=-0.097, w=0.016, h=0.024, x=0.018, z=0.001, r=0.004),
                            dict(y=-0.092, w=0.012, h=0.018, x=0.018, z=0.001, r=0.005)], mat='bare', bevel=0.0,
                 interp=0, node='anim_bolt')
    b.cut(blk, mbox(b, 'blk_gr', [((0.006, 0.0020, 0.030), (0.026, -0.147 + i * 0.0045, 0.001)) for i in range(5)]))
    b.box('blk_shoe', (0.0030, 0.020, 0.0070), (0.0262, -0.110, 0.001), mat='copper', bevel=0.0005, node='anim_bolt')
    b.cyl('ch_stem', 0.0050, 0.030, (0.040, -0.134, 0.001), axis='X', mat='bare', segs=14, bevel=0,
          node='anim_bolt')
    b.lathe('ch_knob', [(0.0, 0.0060), (0.0015, 0.0100), (0.0120, 0.0100), (0.0140, 0.0070), (0.0145, 0.0001)],
            loc=(0.052, -0.134, 0.001), axis='X', mat='metal', segs=24, node='anim_bolt')
    mbox(b, 'tray', [((0.012, 0.116, 0.0018), (0.0165, -0.150, 0.0138)), ((0.012, 0.116, 0.0018), (0.0165, -0.150, -0.0118))],
         mat='copper', bevel=0.0003)

    # ================================================================ lower: trigger housing, magwell, forend block
    lower = side(b, 'lower', [(-0.004, -0.036, 0.0), (-0.388, -0.036, 0.0), (-0.388, -0.046, 0.006),
                              (-0.372, LOW_Z, 0.008), (-0.185, LOW_Z, 0.0), (-0.185, -0.052, 0.0),
                              (-0.004, -0.052, 0.003)], LW, round=0.004, bevel=0.0008)
    fb = b.loft('front_blk', [dict(y=-0.052, w=0.066, h=0.026, z=-0.049, r=0.005),
                         dict(y=-0.047, w=0.072, h=0.030, z=-0.049, r=0.006),
                         dict(y=-0.004, w=0.072, h=0.030, z=-0.049, r=0.006),
                         dict(y=0.0, w=0.068, h=0.028, z=-0.049, r=0.005)], bevel=0.0008,
                interp=0)
    mcyl(b, 'fb_bolt_hd', [(0.0052, 0.0740, (0, -0.026, -0.0500))], mat='metal', segs=14)
    mcyl(b, 'fb_bolt', [(0.0030, 0.0760, (0, -0.026, -0.0500))], mat='bare', segs=6)
    b.cut(fb, mslot(b, 'fb_sl', [(0.026, 0.0050, 0.008, (sx * 0.036, -0.026, -0.0590 + 0.0)) for sx in (1, -1)]))
    mw = zloft(b, 'magwell', [dict(z=-0.0750, w=0.0500, d=0.1120, r=0.0070),
                              dict(z=-0.0700, w=0.0460, d=0.1060, r=0.0060),
                              dict(z=-0.0600, w=0.0460, d=0.1060, r=0.0055),
                              dict(z=-0.0360, w=0.0460, d=0.1060, r=0.0055)], yc=MAG_Y, bevel=0.0008, interp=1, segs=4)
    b.cut(lower, b.box('mw_cut1', (0.032, 0.086, 0.080), (0, MAG_Y, -0.080), bevel=0))
    b.cut(mw, b.box('mw_cut2', (0.032, 0.086, 0.080), (0, MAG_Y, -0.080), bevel=0))
    for sx in (1, -1):
        b.cut(mw, b.profile('mw_pk%d' % sx, rrect(-0.168, -0.082, -0.066, -0.044, 0.004), 0.010,
                            loc=(sx * (0.023 + 0.0035), 0, 0)))
    b.cut(mw, mbox(b, 'mw_ser', [((0.040, 0.0030, 0.0014), (0, MAG_Y + 0.053, -0.044 - i * 0.0040)) for i in range(6)],
                   bevel=0))
    # trigger guard and trigger
    side(b, 'guard', [(-0.1800, -0.0570, 0.001), (-0.1800, -0.0860, 0.004), (-0.2330, -0.0890, 0.012),
                      (-0.2580, -0.0780, 0.008), (-0.2580, -0.0560, 0.0), (-0.2510, -0.0560, 0.0),
                      (-0.2510, -0.0730, 0.004), (-0.2330, -0.0820, 0.007), (-0.1880, -0.0800, 0.003),
                      (-0.1880, -0.0570, 0.001)], 0.016, mat='primary', round=0.0035, bevel=0.0006)
    dy, dz = -0.103, -0.0295
    side(b, 'trigger', [(y + dy, z + dz) for (y, z) in
                        [(-0.1145, -0.0285), (-0.1165, -0.0360), (-0.1180, -0.0425), (-0.1172, -0.0470),
                         (-0.1150, -0.0495), (-0.1192, -0.0502), (-0.1222, -0.0470), (-0.1232, -0.0410),
                         (-0.1222, -0.0350), (-0.1212, -0.0285)]], 0.0065, r=0.0012, mat='metal', round=0.0014, n=2)
    # pins, arming selector, magazine paddle
    PINS = [(-0.213, -0.0500, 0.0030, 0.0046), (-0.235, -0.0500, 0.0030, 0.0046), (-0.352, -0.0470, 0.0040, 0.0054)]
    mcyl(b, 'pin_boss', [(rb, LW + 0.0010, (0, y, z)) for (y, z, rp, rb) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(rp, LW + 0.0024, (0, y, z)) for (y, z, rp, rb) in PINS], mat='bare', segs=14)
    mcyl(b, 'sel_boss', [(0.0058, LW + 0.0020, (0, -0.280, -0.0500))], mat='metal', segs=20)
    for sx in (1, -1):
        side(b, 'sel%d' % sx, [(-0.282, -0.0455), (-0.264, -0.0470, 0.0022), (-0.2635, -0.0508, 0.0022),
                               (-0.282, -0.0545)], 0.0032, r=0.0014, x=sx * (LW / 2 + 0.0026), mat='metal',
             round=0.0010, n=2)
    b.cyl('arm_dot', 0.0016, 0.0008, (-LW / 2 - 0.0003, -0.256, -0.0530), axis='X', mat='accent', segs=12, bevel=0)
    side(b, 'mag_paddle', [(-0.1790, -0.0600), (-0.1790, -0.0760, 0.002), (-0.1880, -0.0775, 0.002),
                           (-0.1895, -0.0600)], 0.024, r=0.0015, mat='metal', round=0.0030, n=2)
    b.cyl('qd_r', 0.0070, 0.0040, (LW / 2 + 0.0005, -0.330, -0.047), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_r_in', 0.0034, 0.0044, (LW / 2 + 0.0010, -0.330, -0.047), axis='X', mat='secondary', segs=12, bevel=0)
    # ---- heavy power cable along the left side: capacitor bank -> forend block
    CX, CZ = -(HX + 0.0030), -0.0415
    cable(b, 'cable_l', [(-CAP_X, CAP_Y0 - 0.004, CAP_Z[1]), (-0.0370, -0.4090, -0.0190), (-0.0375, -0.4100, -0.0330),
                         (CX, -0.3960, CZ), (CX, -0.3000, CZ), (CX, -0.1800, CZ), (CX, -0.0760, CZ),
                         (-0.0365, -0.0600, -0.0440), (-0.0350, -0.0480, -0.0470)], 0.0046, segs=12)
    cable(b, 'cable_r', [(CAP_X, CAP_Y0 - 0.004, CAP_Z[1]), (0.0370, -0.4090, -0.0190), (0.0370, -0.4100, -0.0320),
                         (0.0315, -0.3960, -0.0440), (0.0300, -0.3800, -0.0470)], 0.0046, segs=12)
    mbox(b, 'cb_clip', [((0.0040, 0.0080, 0.0125), (CX - 0.0034, yy, CZ)) for yy in (-0.345, -0.240, -0.120)],
         mat='metal', bevel=0.0006)
    b.cyl('cb_plug', 0.0062, 0.010, (-0.0352, -0.0500, -0.0465), mat='metal', segs=14, bevel=0)
    # ---- markings
    b.text('t_model', 'MR-8', 0.0058, (-(0.036 + 0.0029), -0.022, 0.001), side='left')
    b.text('t_chg', 'CHARGE', 0.0026, (-HX - 0.0001, -0.150, -0.0180), side='left')
    b.text('t_warn', '40KV', 0.0030, (HX + 0.0001, -0.150, -0.0222), side='right')
    b.text('t_serial', 'KV-0047', 0.0030, (0.023 - 0.0015 + 0.0002, MAG_Y, -0.055), side='right')
    b.text('t_cal', '8MM SABOT', 0.0030, (-(0.023 - 0.0015 + 0.0002), MAG_Y, -0.055), side='left')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=TAG, default='railgun_rail_std', label='Rail Assembly')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=TAG, default='railgun_fe_shroud', label='Forend')
    b.socket('stock', (0, REAR, 0), slot='stock', tags=TAG, default='railgun_stock_fixed')
    b.socket('grip', (0, GRIP_Y, LOW_Z), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=TAG, default='railgun_mag_4')
    b.socket('optic', (0, -0.300, RT), slot='optic', tags=['pic'], default='opt_scope_8x')
    b.fx('eject', (0.034, -0.150, 0.002))
    b.fx('sight', (0, -0.300, RT))


# ============================================================================ rail assemblies (slot `barrel`)
R_IN, R_CU, R_OUT, R_W = 0.0080, 0.0132, 0.0290, 0.030     # copper face, copper/steel joint, steel outer, width


def rail_asm(b, L, kind, label):
    """kind: 'short', 'std' (bracing rings + tie rods), 'long' (rings + muzzle arc-suppressor cage).
    L = breech face to the end of the steel backing; the copper conductors run 6 mm further."""
    hs = b.loft('house', [dict(y=0.0005, w=0.054, h=0.070, z=0, r=0.008),
                          dict(y=0.0040, w=0.058, h=0.074, z=0, r=0.009),
                          dict(y=0.0600, w=0.058, h=0.074, z=0, r=0.009),
                          dict(y=0.0720, w=0.046, h=0.066, z=0, r=0.007)], bevel=0.0008, interp=1)
    for sx in (1, -1):
        b.cut(hs, b.profile('hs_pk%d' % sx, rrect(0.012, 0.056, -0.010, 0.010, 0.004), 0.010,
                            loc=(sx * (0.029 + 0.003), 0, 0)))
    b.cut(hs, b.box('hs_bore', (0.016, 0.20, 2 * R_IN - 0.0004), (0, 0.04, 0), bevel=0))
    mbox(b, 'hs_led', [((0.0010, 0.034, 0.0036), (sx * 0.0275, 0.034, 0.0)) for sx in (1, -1)], mat='emit', bevel=0)
    # bus-bar landing lugs (meet the receiver's upper bus bars)
    mbox(b, 'lugs', [((0.014, 0.016, 0.0085), (sx * 0.035, 0.0085, 0.026)) for sx in (1, -1)], mat='copper',
         bevel=0.0008)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('lug_sc%d' % sx, (sx * 0.042, 0.0085, 0.026), axis=ax, r=0.0028, height=0.0014, kind='hex')
        for zz in (-0.026, ):
            b.screw('hs_sc%d' % sx, (sx * 0.029, 0.034, zz), axis=ax, r=0.0032, height=0.0014, kind='torx')
    # ---- the two rails: copper conductor on the bore side, steel containment backing outside
    ZB, HB = (R_CU + R_OUT) / 2, R_OUT - R_CU
    for s, nm in ((1, 'u'), (-1, 'l')):
        ro, ri = 0.0050, 0.0012
        kw = dict(rt=ro, rb=ri) if s > 0 else dict(rt=ri, rb=ro)
        b.loft('back_' + nm, [dict(y=0.062, w=R_W, h=HB, z=s * ZB, **kw),
                              dict(y=L - 0.016, w=R_W, h=HB, z=s * ZB, **kw),
                              dict(y=L, w=R_W - 0.006, h=HB - 0.007, z=s * (ZB - 0.0035), **kw)], mat='metal',
               bevel=0.0006, interp=0)
        b.box('cu_' + nm, (0.022, L + 0.006 - 0.060, R_CU - R_IN + 0.0006), (0, (L + 0.006 + 0.060) / 2,
                                                                           s * (R_IN + R_CU + 0.0006) / 2),
              mat='copper', bevel=0.0006)
    # ---- insulator spacers
    n = max(3, int(round((L - 0.10) / 0.095)))
    ys = [0.118 + (L - 0.034 - 0.118) * i / (n - 1) for i in range(n)]
    bolts = []
    for i, y in enumerate(ys):
        sp = b.loft('sp%d' % i, [dict(y=y - 0.0085, w=0.036, h=0.060, z=0, r=0.006),
                                 dict(y=y - 0.0065, w=0.040, h=0.064, z=0, r=0.007),
                                 dict(y=y + 0.0065, w=0.040, h=0.064, z=0, r=0.007),
                                 dict(y=y + 0.0085, w=0.036, h=0.060, z=0, r=0.006)], mat='secondary', bevel=0.0,
                    interp=0)
        b.cut(sp, b.box('sp_bore%d' % i, (0.016, 0.03, 2 * R_IN - 0.0004), (0, y, 0), bevel=0))
        b.cut(sp, mslot(b, 'sp_win%d' % i, [(0.011, 0.0070, 0.08, (0, y, 0))]))
        bolts += [(0.0030, 0.0430, (0, y, 0.0210)), (0.0030, 0.0430, (0, y, -0.0210))]
    mcyl(b, 'sp_bolts', bolts, mat='bare', segs=6)
    # ---- cooling fins on the backing between the spacers
    fins = []
    stops = [0.074] + ys
    for a, c in zip(stops, stops[1:]):
        y = a + 0.018
        while y < c - 0.016:
            for s in (1, -1):
                fins.append(((0.024, 0.0030, 0.0036), (0, y, s * (R_OUT + 0.0012))))
            y += 0.0075
    mbox(b, 'fins', fins, mat='metal', bevel=0)
    # ---- bracing rings and tie rods
    if kind in ('std', 'long'):
        ring_i = list(range(1, n, 2))
        if (n - 1) not in ring_i:
            ring_i.append(n - 1)
        for i in ring_i:
            y = ys[i]
            rg = b.loft('ring%d' % i, [dict(y=y - 0.0050, w=0.054, h=0.070, z=0, r=0.015),
                                       dict(y=y - 0.0035, w=0.058, h=0.074, z=0, r=0.016),
                                       dict(y=y + 0.0035, w=0.058, h=0.074, z=0, r=0.016),
                                       dict(y=y + 0.0050, w=0.054, h=0.070, z=0, r=0.015)], mat='primary', bevel=0.0,
                        interp=0)
            b.cut(rg, b.box('rg_bore%d' % i, (0.016, 0.03, 2 * R_IN - 0.0004), (0, y, 0), bevel=0))
            b.cut(rg, mslot(b, 'rg_win%d' % i, [(0.011, 0.0070, 0.08, (0, y, 0))]))
        y_end = ys[ring_i[-1]] + 0.004
        for sx in (1, -1):
            for sz in (1, -1):
                b.cyl('rod%d%d' % (sx, sz), 0.0027, y_end - 0.064, (sx * 0.0205, (y_end + 0.064) / 2, sz * 0.0312),
                      mat='bare', segs=12, bevel=0)
        nuts = []
        for i in ring_i:
            for sx in (1, -1):
                for sz in (1, -1):
                    nuts.append(((0.0080, 0.0200, 0.0080), (sx * 0.0205, ys[i], sz * 0.0312)))
        mbox(b, 'rod_nuts', nuts, mat='metal', bevel=0.0008)
    # ---- muzzle
    tip = L + 0.006
    if kind == 'long':
        C0, C1, RC = L - 0.020, L + 0.108, 0.0350
        b.loft('cage_mount', [dict(y=L - 0.046, w=0.050, h=0.070, z=0, r=0.014),
                              dict(y=L - 0.042, w=0.054, h=0.074, z=0, r=0.016),
                              dict(y=L - 0.026, w=0.054, h=0.074, z=0, r=0.016),
                              dict(y=L - 0.022, w=0.050, h=0.070, z=0, r=0.014)], mat='metal', bevel=0.0, interp=0)
        for k, yy in enumerate((C0 + 0.004, C0 + 0.044, C0 + 0.084)):
            b.tube('cage_r%d' % k, RC, RC - 0.0050, 0.008, (0, yy, 0), mat='metal', segs=36, bevel=0.0)
        b.tube('cage_nose', RC + 0.0015, 0.0190, 0.012, (0, C1 - 0.006, 0), mat='primary', segs=36, bevel=0.0010)
        bars = []
        for a in range(30, 360, 60):
            ar = math.radians(a)
            bars.append(((0.0050, C1 - C0 - 0.004, 0.0070), ((RC - 0.0030) * math.cos(ar), (C0 + C1) / 2,
                                                             (RC - 0.0030) * math.sin(ar)), (0, 90 - a, 0)))
        mbox(b, 'cage_bars', bars, mat='metal', bevel=0.0008)
        # arc-quench baffles inside the cage (copper discs with a rail-shaped slot)
        for k, yy in enumerate((L + 0.030, L + 0.064)):
            bf = b.tube('baffle%d' % k, RC - 0.0050, 0.0140, 0.0030, (0, yy, 0), mat='copper', segs=32, bevel=0.0)
        tip = C1
    else:
        # short flared arc horns: steel cheeks either side of the conductors at the tip
        for s in (1, -1):
            side(b, 'horn%d' % s, [(L - 0.030, s * R_CU), (L + 0.004, s * R_CU), (L + 0.004, s * (R_OUT - 0.004)),
                                   (L - 0.012, s * (R_OUT + 0.004), 0.003), (L - 0.030, s * (R_OUT + 0.004), 0.003)],
                 0.036, r=0.0015, mat='primary', round=0.003, n=2)
    b.text('t_rail', label, 0.0034, (0.029 - 0.0018 + 0.0002, 0.034, -0.0045), side='right')
    b.fx('muzzle', (0, tip, 0))


@part(id="railgun_rail_short", name="400 mm Carbine Rails", slot="barrel", fits=TAG,
      mods=dict(range=-0.18, velocity=-0.10, damage=-0.05, mobility=0.08, adsTime=-0.08, spread=0.06, loudness=0.06),
      desc="Short 400 mm rail pair. Much handier, but the slug leaves early: less velocity and reach, more arc flash.")
def railgun_rail_short(b):
    rail_asm(b, 0.400, 'short', 'R-400')


@part(id="railgun_rail_std", name="560 mm Braced Rails", slot="barrel", fits=TAG, mods={},
      desc="Standard 560 mm rail pair held against the firing load by steel bracing rings and four tie rods.")
def railgun_rail_std(b):
    rail_asm(b, 0.560, 'std', 'R-560')


@part(id="railgun_rail_long", name="740 mm Reach Rails + Arc Cage", slot="barrel", fits=TAG,
      mods=dict(range=0.15, velocity=0.08, spread=-0.08, loudness=-0.14, mobility=-0.10, adsTime=0.10, recoil=0.04),
      props=dict(flash=0.4),
      desc="Long 740 mm rails ending in a caged arc suppressor that quenches the muzzle arc. Faster, flatter, "
           "quieter, and a great deal of weight out front.")
def railgun_rail_long(b):
    rail_asm(b, 0.740, 'long', 'R-740')


# ============================================================================ forends (slot `handguard`)
def fe_collar_secs(y0, y1):
    main = dict(w=FE_W, h=FE_TOP - FE_BOT, z=(FE_TOP + FE_BOT) / 2, rt=0.003, rb=0.010)
    band = dict(w=FE_W + 0.004, h=FE_TOP - FE_BOT + 0.002, z=(FE_TOP + FE_BOT) / 2, rt=0.004, rb=0.011)
    return main, band


@part(id="railgun_fe_shroud", name="Armoured Lower Shroud", slot="handguard", fits=TAG, mods={},
      desc="300 mm armoured trough under the rails with applique plates, cooling vents, M-LOK flanks and a bipod "
           "rail at the nose.")
def railgun_fe_shroud(b):
    L = 0.300
    main, band = fe_collar_secs(0, L)
    body = b.loft('hg', [dict(band, y=0.0005), dict(band, y=0.022), dict(main, y=0.026), dict(main, y=L - 0.040),
                         dict(y=L - 0.012, w=FE_W - 0.004, h=0.046, z=-0.035, rt=0.003, rb=0.010),
                         dict(y=L, w=FE_W - 0.010, h=0.040, z=-0.032, rt=0.003, rb=0.009)], bevel=0.0008, interp=1)
    b.cut(body, b.box('trough', (2 * TR_HW, L + 0.02, 0.060), (0, L / 2, TR_Z + 0.030), bevel=0))
    # cooling vents through both walls in the front half; M-LOK along the bottom and lower flanks
    b.cut(body, mslot(b, 'vents', [(0.030, 0.0090, 0.10, (0, 0.176 + i * 0.040, -0.0250)) for i in range(3)], segs=8))
    MY = (0.060, 0.105, 0.150)
    sl = [(0.032, 0.0075, 0.030, (0, yc, FE_BOT), (0, 90, 0)) for yc in MY]
    for yc in (0.060, 0.105, 0.150, 0.195, 0.240):
        for sx in (1, -1):
            sl.append((0.032, 0.0075, 0.010, (sx * FE_W / 2, yc, -0.0490)))
    b.cut(body, mslot(b, 'mlok', sl))
    # applique armour plates over the rear half of each wall
    PL = [(0.032, -0.0365, 0.002), (0.150, -0.0365, 0.002), (0.160, -0.0260, 0.003), (0.160, -0.0150, 0.002),
          (0.046, -0.0150, 0.002), (0.032, -0.0240, 0.003)]
    for sx, ax in ((1, 'X'), (-1, '-X')):
        side(b, 'arm%d' % sx, PL, 0.0040, r=0.002, x=sx * (FE_W / 2 + 0.0012), mat='primary', round=0.0012, n=2)
        mcyl(b, 'arm_bolts%d' % sx, [(0.0026, 0.0030, (sx * (FE_W / 2 + 0.0030), yy, zz)) for yy, zz in
                                     ((0.042, -0.031), (0.150, -0.031), (0.060, -0.020), (0.152, -0.020))],
             mat='bare', segs=6)
        # rear clamp screws on the band
        b.screw('hg_sc%d' % sx, (sx * (FE_W / 2 + 0.002), 0.011, -0.050), axis=ax, r=0.0032, height=0.0014,
                kind='torx')
        # wall-top wear strips
        b.loft('lip%d' % sx, [dict(y=0.028, w=0.0070, h=0.0040, x=sx * (FE_W / 2 - 0.0030), z=FE_TOP + 0.0005, r=0.0018),
                              dict(y=L - 0.044, w=0.0070, h=0.0040, x=sx * (FE_W / 2 - 0.0030), z=FE_TOP + 0.0005,
                                   r=0.0018)], mat='secondary', bevel=0.0, interp=0)
    # rail cradle pads on the trough floor
    mbox(b, 'pads', [((0.036, 0.020, 0.0030), (0, yy, TR_Z + 0.0012)) for yy in (0.090, 0.270)], mat='rubber',
         bevel=0.0008)
    for sx in (1, -1):
        b.loft('strake%d' % sx, [dict(y=0.030, w=0.0050, h=0.0060, x=sx * (FE_W / 2 - 0.0005), z=-0.0575, r=0.0022),
                                 dict(y=L - 0.046, w=0.0050, h=0.0060, x=sx * (FE_W / 2 - 0.0005), z=-0.0575,
                                      r=0.0022)], mat='primary', bevel=0.0, interp=0)
    b.loft('nose_cap', [dict(y=L - 0.010, w=FE_W - 0.006, h=0.012, z=-0.0500, r=0.004),
                        dict(y=L + 0.003, w=FE_W - 0.014, h=0.010, z=-0.0490, r=0.004)], mat='rubber', bevel=0.0,
           interp=0)
    # bipod picatinny under the nose
    b.loft('bp_pad', [dict(y=L - 0.134, w=0.030, h=0.006, z=FE_BOT - 0.001, r=0.002),
                      dict(y=L - 0.070, w=0.030, h=0.006, z=FE_BOT - 0.001, r=0.002)], mat='metal', bevel=0.0005,
           interp=0)
    b.rail('bp_rail', 0.054, (0, L - 0.129, FE_BOT - 0.003), rot=(0, 180, 0))
    b.text('t', 'KV-FS', 0.0036, (FE_W / 2 + 0.0002, 0.218, -0.0400), side='right')
    b.socket('rail_bottom', (0, MY[1], FE_BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-FE_W / 2, MY[1], -0.0490), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (FE_W / 2, MY[1], -0.0490), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('bipod', (0, round(L - 0.102, 4), FE_BOT - 0.003 - 0.0095), slot='accessory', tags=['bottom', 'pic'],
             rot=(0, 180, 0), default='acc_bipod', label='Bipod Rail')
    b.fx('hand_l', (0, 0.120, FE_BOT))


@part(id="railgun_fe_brace", name="Skeletal Brace Forend", slot="handguard", fits=TAG,
      mods=dict(mobility=0.05, adsTime=-0.06, recoil=0.05, spread=0.04),
      desc="Open truss brace with a hand stop. Sheds most of the shroud's weight and all of its armour; no bipod rail.")
def railgun_fe_brace(b):
    L = 0.225
    main, band = fe_collar_secs(0, L)
    col = b.loft('collar', [dict(band, y=0.0005), dict(band, y=0.026), dict(main, y=0.030, w=FE_W - 0.002)],
                 bevel=0.0008, interp=0)
    b.cut(col, b.box('trough', (2 * TR_HW, 0.10, 0.060), (0, 0.02, TR_Z + 0.030), bevel=0))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('hg_sc%d' % sx, (sx * (FE_W / 2 + 0.002), 0.013, -0.050), axis=ax, r=0.0032, height=0.0014,
                kind='torx')
    # floor plate with lightening slots
    fl = b.loft('floor', [dict(y=0.028, w=0.070, h=0.0075, z=FE_BOT + 0.00375, r=0.003),
                          dict(y=L - 0.004, w=0.070, h=0.0075, z=FE_BOT + 0.00375, r=0.003),
                          dict(y=L, w=0.064, h=0.0060, z=FE_BOT + 0.0040, r=0.0028)], bevel=0.0006, interp=0)
    b.cut(fl, mslot(b, 'fl_sl', [(0.032, 0.0075, 0.030, (0, 0.075, FE_BOT), (0, 90, 0)),
                                 (0.034, 0.0200, 0.030, (0, 0.196, FE_BOT), (0, 90, 0)),
                                 (0.022, 0.0100, 0.030, (0.020, 0.118, FE_BOT), (0, 90, 0)),
                                 (0.022, 0.0100, 0.030, (-0.020, 0.118, FE_BOT), (0, 90, 0))]))
    # truss side plates
    OUT = [(0.026, -0.0130, 0.002), (0.058, -0.0130, 0.006), (0.221, -0.0480, 0.005), (0.221, FE_BOT, 0.003),
           (0.026, FE_BOT, 0.002)]
    WINS = [[(0.036, -0.0215), (0.070, -0.0240), (0.046, -0.0530), (0.036, -0.0530)],
            [(0.082, -0.0285), (0.128, -0.0385), (0.128, -0.0530), (0.060, -0.0530)],
            [(0.140, -0.0410), (0.206, -0.0530), (0.140, -0.0530)]]
    for sx in (1, -1):
        pl = side(b, 'truss%d' % sx, OUT, 0.0055, r=0.003, x=sx * (FE_W / 2 - 0.00275), mat='primary', round=0.0016,
                  n=3)
        for k, w in enumerate(WINS):
            b.cut(pl, side(b, 'tw%d_%d' % (sx, k), [(p[0], p[1], 0.004) for p in w], 0.02, r=0.004,
                           x=sx * (FE_W / 2 - 0.00275), bevel=0))
        b.loft('top_tube%d' % sx, [dict(y=0.052, w=0.0085, h=0.0085, x=sx * (FE_W / 2 - 0.00275), z=-0.0125, r=0.004),
                                   dict(y=0.222, w=0.0085, h=0.0085, x=sx * (FE_W / 2 - 0.00275), z=-0.0490, r=0.004)],
               mat='metal', bevel=0.0, interp=0)
    # cross members and the front yoke with a rail pad
    for k, (yy, zz) in enumerate(((0.086, -0.0255), (0.150, -0.0395))):
        mcyl(b, 'cross%d' % k, [(0.0040, FE_W - 0.004, (0, yy + 0.048, FE_BOT + 0.0040))], mat='bare', segs=14)
    b.loft('yoke', [dict(y=0.201, w=0.068, h=0.018, z=-0.0535, r=0.004),
                    dict(y=0.221, w=0.068, h=0.018, z=-0.0535, r=0.004)], mat='metal', bevel=0.0008, interp=0)
    b.box('yoke_pad', (0.036, 0.016, 0.0050), (0, 0.211, -0.0425), mat='rubber', bevel=0.0010)
    # hand stop
    side(b, 'handstop', [(0.126, FE_BOT + 0.001), (0.170, FE_BOT + 0.001), (0.173, -0.0720, 0.003),
                              (0.160, -0.0960, 0.006), (0.146, -0.0960, 0.006), (0.134, -0.0760, 0.008)], 0.028,
              r=0.002, mat='secondary', round=0.008, n=3)
    mcyl(b, 'hs_ribs', [(0.0014, 0.0220, (0, 0.1372 + i * 0.0031, -0.0795 - i * 0.0050)) for i in range(4)],
         mat='secondary', segs=8)
    b.screw('hs_sc', (0.014, 0.160, -0.0680), axis='X', r=0.0028, height=0.0012)
    b.text('t', 'KV-SB', 0.0032, (FE_W / 2 + 0.004 / 2 + 0.0002, 0.013, -0.0300), side='right')
    b.socket('rail_bottom', (0, 0.075, FE_BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-FE_W / 2, 0.090, -0.0585), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (FE_W / 2, 0.090, -0.0585), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, 0.105, FE_BOT))


# ============================================================================ slug magazines
MAG_D = 0.042    # half depth (Y)
MAG_W = 0.030    # body width (X); magwell inner 32 mm
PITCH = 0.0185   # vertical slug pitch (single stack)
SLUG_L = 0.072


def slug(b, i, base, segs=16):
    """8 mm sabot slug along +Y: copper armature at the rear, bright sabot, dark tungsten dart."""
    node = 'round_%d' % i
    b.lathe('arm%d' % i, [(0.0, 0.0066), (0.0010, 0.0080), (0.0120, 0.0080), (0.0130, 0.0072)], loc=base, mat='copper',
            segs=segs, node=node)
    b.lathe('sab%d' % i, [(0.0128, 0.0078), (0.0140, 0.0088), (0.0390, 0.0088), (0.0470, 0.0062), (0.0500, 0.0036)],
            loc=base, mat='bare', segs=segs, node=node)
    b.lathe('dart%d' % i, [(0.0460, 0.0032), (0.0640, 0.0032), (0.0700, 0.0014), (0.0720, 0.0003)], loc=base,
            mat='metal', segs=12, node=node)


def slug_mag(b, n, L, label):
    body = side(b, 'body', [(-MAG_D, -0.003), (MAG_D, -0.003), (MAG_D, -L), (-MAG_D, -L)], MAG_W, r=0.004,
                mat='metal', round=0.003)
    b.cut(body, b.box('inner', (MAG_W - 0.0036, 2 * MAG_D - 0.0036, L + 0.004), (0, 0, -L / 2 + 0.006), bevel=0))
    # witness slots (both sides) over the sabots
    SL = L - 0.060
    b.cut(body, mslot(b, 'wit', [(SL, 0.0090, 0.008, (sx * MAG_W / 2, -0.010, -0.044 - SL / 2), (90, 0, 0))
                                 for sx in (1, -1)]))
    for sx in (1, -1):
        side(b, 'pnl%d' % sx, rrect(0.004, 0.034, -L + 0.014, -0.046, 0.005), 0.0016,
             x=sx * (MAG_W / 2 + 0.0002), mat='metal', round=0.0007, n=3)
        side(b, 'rib%d' % sx, rrect(-0.036, 0.036, -0.0405, -0.0380, 0.0010), 0.0014,
             x=sx * (MAG_W / 2 + 0.0002), mat='metal', round=0.0006, n=2)
        side(b, 'lip%d' % sx, [(-0.038, -0.0052), (0.024, -0.0052), (0.034, -0.0032, 0.003), (0.034, -0.0012),
                               (-0.038, -0.0006)], 0.0050, r=0.0010, x=sx * 0.0112, mat='metal', round=0.0010, n=2)
    for k in range(n):       # round-count ticks beside the witness slot
        b.box('tick%d' % k, (0.0006, 0.0050, 0.0010), (MAG_W / 2 + 0.0003, -0.0010, -0.011 - k * PITCH), mat='mark',
              bevel=0)
    # armature contact strip up the spine, rear catch
    b.box('contact', (0.010, 0.0016, L - 0.020), (0, -MAG_D - 0.0004, -L / 2 - 0.004), mat='copper', bevel=0.0005)
    b.box('catch', (0.018, 0.0030, 0.010), (0, MAG_D + 0.0010, -0.052), mat='metal', bevel=0.0005)
    # floor plate
    side(b, 'floor', [(-MAG_D - 0.004, -L + 0.006), (MAG_D + 0.006, -L + 0.006), (MAG_D + 0.006, -L - 0.006, 0.004),
                      (-MAG_D - 0.004, -L - 0.006, 0.004)], MAG_W + 0.006, r=0.002, mat='secondary', round=0.003)
    b.cyl('fl_btn', 0.0045, 0.0020, (0, 0.016, -L - 0.0068), axis='Z', mat='bare', segs=16)
    b.text('t_n', label, 0.0070, (MAG_W / 2 + 0.0012, 0.019, -L + 0.026), side='right')
    b.text('t_c', '8MM', 0.0040, (-MAG_W / 2 - 0.0012, -0.019, -L + 0.024), side='left')
    for i in range(n):
        slug(b, i, (0, -SLUG_L / 2 - 0.002, -0.0112 - i * PITCH), segs=16 if i < 2 else 12)


@part(id="railgun_mag_4", name="4-Slug Magazine", slot="magazine", fits=TAG, mods={},
      props=dict(magSize=4, reloadTime=3.0, visibleRounds=4),
      desc="Short steel box holding four 8 mm sabot slugs in a single column.")
def railgun_mag_4(b):
    slug_mag(b, 4, 0.098, '4')


@part(id="railgun_mag_7", name="7-Slug Magazine", slot="magazine", fits=TAG,
      mods=dict(mobility=-0.04, adsTime=0.04),
      props=dict(magSize=7, reloadTime=3.5, visibleRounds=7),
      desc="Long seven-slug box. Three more shots between reloads; hangs low and is slower to seat.")
def railgun_mag_7(b):
    slug_mag(b, 7, 0.154, '7')


# ============================================================================ stocks
def stock_collar(b, w=0.060, h=0.074):
    b.loft('collar', [dict(y=0.0, w=w, h=h, z=0.0, rt=0.012, rb=0.005),
                      dict(y=-0.012, w=w, h=h, z=0.0, rt=0.012, rb=0.005),
                      dict(y=-0.016, w=w - 0.004, h=h - 0.004, z=0.0, rt=0.011, rb=0.004)], mat='metal',
           bevel=0.0008, interp=0)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('col_sc%d' % sx, (sx * w / 2, -0.006, -0.022), axis=ax, r=0.0034, height=0.0014)


def recoil_pad(b, y0, thick, ztop, zbot, width):
    pad = side(b, 'pad', [(y0, ztop), (y0 - thick * 0.85, ztop + 0.001, 0.008), (y0 - thick, ztop - 0.020, 0.010),
                          (y0 - thick, zbot + 0.020, 0.010), (y0 - thick * 0.85, zbot - 0.001, 0.008), (y0, zbot)],
               width, r=0.004, mat='rubber', round=min(0.010, width * 0.3))
    n = int((ztop - zbot - 0.030) / 0.012)
    b.cut(pad, mbox(b, 'pad_gr', [((width + 0.01, 0.0034, 0.0022), (0, y0 - thick, ztop - 0.016 - i * 0.012))
                                  for i in range(n)], bevel=0))
    return pad


@part(id="railgun_stock_fixed", name="Fixed Stock with Power Cell", slot="stock", fits=TAG, mods={},
      desc="Fixed stock carrying the main power cell under the comb, with an adjustable cheek riser and rear monopod.")
def railgun_stock_fixed(b):
    stock_collar(b)
    W = 0.052
    body = side(b, 'stock', [(-0.014, 0.036, 0.004), (-0.080, 0.040, 0.020), (-0.240, 0.046, 0.010),
                      (-0.252, 0.050, 0.004), (-0.252, -0.124, 0.004), (-0.232, -0.126, 0.008),
                      (-0.212, -0.108, 0.008), (-0.212, -0.014, 0.006), (-0.050, -0.014, 0.008),
                      (-0.014, -0.036, 0.004)], W, r=0.003, mat='secondary', round=0.012, n=4)
    for sx in (1, -1):
        b.cut(body, b.profile('pnu%d' % sx, fillet([(-0.092, 0.002), (-0.200, 0.004), (-0.200, 0.030), (-0.092, 0.024)],
                                                    0.004), 0.010, loc=(sx * (W / 2 + 0.0035), 0, 0)))
        b.cut(body, b.profile('pnb%d' % sx, rrect(-0.244, -0.222, -0.104, -0.004, 0.005), 0.010,
                              loc=(sx * (W / 2 + 0.0035), 0, 0)))
    b.cut(body, mslot(b, 'sling_sl', [(0.022, 0.0060, 0.08, (0, -0.233, 0.004), (90, 0, 0))]))
    # ---- power cell slung under the comb
    BZ = -0.053
    b.loft('cell', [dict(y=-0.206, w=0.054, h=0.070, z=BZ, r=0.008), dict(y=-0.200, w=0.060, h=0.078, z=BZ, r=0.010),
                    dict(y=-0.058, w=0.060, h=0.078, z=BZ, r=0.010), dict(y=-0.050, w=0.052, h=0.068, z=BZ, r=0.008)],
           mat='primary', bevel=0.0008, interp=1)
    for k, yy in enumerate((-0.188, -0.070)):
        b.loft('cell_band%d' % k, [dict(y=yy - 0.004, w=0.062, h=0.080, z=BZ, r=0.011),
                                   dict(y=yy + 0.004, w=0.062, h=0.080, z=BZ, r=0.011)], mat='metal', bevel=0.0006,
               interp=0)
    for sx in (1, -1):
        mbox(b, 'cell_rib%d' % sx, [((0.0020, 0.0040, 0.050), (sx * 0.0303, -0.170 + i * 0.012, BZ - 0.004))
                                    for i in range(3)], mat='primary', bevel=0.0006)
    b.profile('cell_bez', rrect(-0.130, -0.082, BZ + 0.004, BZ + 0.022, 0.003), 0.0016, loc=(0.0302, 0, 0),
              mat='secondary', bevel=0.0003)
    mbox(b, 'cell_led', [((0.0010, 0.0080, 0.0100), (0.0312, -0.1235 + i * 0.0115, BZ + 0.013)) for i in range(4)],
         mat='emit', bevel=0)
    b.cyl('cell_latch', 0.0070, 0.0040, (0.0302, -0.100, BZ - 0.020), axis='X', mat='metal', segs=20, bevel=0.0006)
    b.box('cell_lever', (0.0030, 0.022, 0.0060), (0.0330, -0.108, BZ - 0.020), mat='bare', bevel=0.0010)
    # power cable from the cell up into the receiver collar
    b.cyl('cb_plug', 0.0080, 0.010, (0.016, -0.047, BZ + 0.004), mat='metal', segs=18, bevel=0.0008)
    cable(b, 'cable', [(0.016, -0.046, BZ + 0.004), (0.017, -0.032, BZ + 0.004), (0.019, -0.023, BZ + 0.014),
                       (0.018, -0.016, -0.027), (0.016, -0.008, -0.022)], 0.0058, segs=12)
    b.cyl('cb_plug2', 0.0075, 0.008, (0.017, -0.019, -0.031), axis='Z', mat='metal', segs=18, bevel=0.0008)
    # ---- cheek riser on two posts
    b.loft('riser', [dict(y=-0.236, w=0.034, h=0.014, z=0.063, r=0.005),
                     dict(y=-0.226, w=0.046, h=0.020, z=0.064, rt=0.009, rb=0.004),
                     dict(y=-0.120, w=0.046, h=0.019, z=0.0635, rt=0.009, rb=0.004),
                     dict(y=-0.090, w=0.032, h=0.010, z=0.060, r=0.004)], mat='secondary', bevel=0.0008)
    for py in (-0.130, -0.205):
        b.lathe('post%d' % int(-py * 1000), [(0, 0.0045), (0.016, 0.0045), (0.017, 0.0038)], loc=(0, py, 0.040),
                axis='Z', mat='bare', segs=16)
    b.lathe('knob', [(0, 0.0060), (0.0012, 0.0075), (0.0100, 0.0075), (0.0112, 0.0062), (0.0125, 0.0035)],
            loc=(W / 2 - 0.002, -0.168, 0.016), axis='X', mat='metal', segs=24)
    # ---- butt: spacer, pad, QD
    side(b, 'spacer', [(-0.250, 0.050), (-0.258, 0.050), (-0.258, -0.125), (-0.250, -0.125)], W - 0.004, r=0.002,
         mat='metal', round=0.003)
    recoil_pad(b, -0.257, 0.032, 0.052, -0.127, W + 0.002)
    mcyl(b, 'qd', [(0.0070, W + 0.002, (0, -0.232, 0.022))], mat='metal', segs=20)
    mcyl(b, 'qd_in', [(0.0034, W + 0.003, (0, -0.232, 0.022))], mat='secondary', segs=10)
    # ---- rear monopod
    MY = -0.231
    b.loft('mp_block', [dict(y=-0.250, w=0.036, h=0.020, z=-0.119, r=0.005),
                        dict(y=-0.212, w=0.036, h=0.020, z=-0.113, r=0.005)], mat='metal', bevel=0.0008, interp=0)
    b.lathe('mp_tube', [(-0.150, 0.0105), (-0.148, 0.0115), (-0.112, 0.0115)], loc=(0, MY, 0), axis='Z', mat='metal',
            segs=28)
    wh = b.cyl('mp_wheel', 0.0175, 0.010, (0, MY, -0.138), axis='Z', mat='metal', segs=40, bevel=0.0006)
    b.cut(wh, mbox(b, 'mp_kn', [((0.0024, 0.0030, 0.014), (0.0178 * math.cos(math.radians(a)), MY + 0.0178 *
                                                           math.sin(math.radians(a)), -0.138), (0, 0, a))
                                for a in range(0, 360, 15)], bevel=0))
    b.lathe('mp_leg', [(-0.178, 0.0072), (-0.149, 0.0072)], loc=(0, MY, 0), axis='Z', mat='bare', segs=20)
    b.lathe('mp_foot', [(-0.190, 0.0040), (-0.189, 0.0120), (-0.183, 0.0135), (-0.178, 0.0100), (-0.176, 0.0072)],
            loc=(0, MY, 0), axis='Z', mat='rubber', segs=28)
    b.text('t', 'KV-CELL', 0.0040, (-0.0301, -0.128, BZ + 0.004), side='left')


@part(id="railgun_stock_skeleton", name="Skeleton Stock with Recoil Dampers", slot="stock", fits=TAG,
      mods=dict(recoil=-0.14, mobility=0.03, spread=0.06, adsTime=0.03),
      desc="Open butt frame riding on twin sprung hydraulic dampers. Soaks up the launch impulse; the moving butt "
           "makes a less steady rest.")
def railgun_stock_skeleton(b):
    stock_collar(b)
    # ---- twin dampers: cylinder, bright rod, coil spring
    for k, z in enumerate((0.019, -0.019)):
        b.lathe('dmp%d' % k, [(-0.084, 0.0090), (-0.082, 0.0125), (-0.070, 0.0125), (-0.069, 0.0115), (-0.030, 0.0115),
                              (-0.029, 0.0130), (-0.014, 0.0130)], loc=(0, 0, z), mat='primary', segs=28)
        b.tube('dmp_ring%d' % k, 0.0122, 0.010, 0.006, (0, -0.050, z), mat='accent', segs=28, bevel=0)
        b.cyl('rod%d' % k, 0.0058, 0.108, (0, -0.136, z), mat='bare', segs=20, bevel=0.0)
        pts = []
        y = -0.186
        while y < -0.0865:
            pts += [(y, 0.0074), (y + 0.0012, 0.0102), (y + 0.0030, 0.0102), (y + 0.0042, 0.0074)]
            y += 0.0066
        b.lathe('spring%d' % k, pts, loc=(0, 0, z), mat='metal', segs=14)
        b.cyl('dmp_valve%d' % k, 0.0034, 0.008, (0.0125, -0.022, z), axis='X', mat='bare', segs=12, bevel=0.0004)
    # ---- butt frame
    b.loft('rod_block', [dict(y=-0.204, w=0.042, h=0.070, z=0.0, r=0.010),
                         dict(y=-0.200, w=0.046, h=0.074, z=0.0, r=0.011),
                         dict(y=-0.190, w=0.046, h=0.074, z=0.0, r=0.011),
                         dict(y=-0.186, w=0.042, h=0.070, z=0.0, r=0.010)], mat='metal', bevel=0.0, interp=0)
    W = 0.040
    fr = side(b, 'frame', [(-0.192, 0.036, 0.006), (-0.236, 0.042, 0.006), (-0.248, 0.046, 0.004),
                           (-0.248, -0.124, 0.004), (-0.230, -0.126, 0.008), (-0.192, -0.046, 0.010)],
              W, r=0.003, mat='primary', round=0.008, n=3)
    b.cut(fr, side(b, 'fw1', [(-0.210, 0.024, 0.005), (-0.234, 0.028, 0.005), (-0.234, -0.034, 0.005),
                              (-0.210, -0.030, 0.005)], 0.08, r=0.005, bevel=0))
    b.cut(fr, side(b, 'fw2', [(-0.212, -0.052, 0.005), (-0.234, -0.052, 0.005), (-0.234, -0.106, 0.005)], 0.08,
                   r=0.005, bevel=0))
    # lower stay from the collar to the toe of the butt
    b.loft('stay', [dict(y=-0.196, w=0.012, h=0.012, z=0.0, r=0.0058), dict(y=-0.012, w=0.012, h=0.012, z=0.0, r=0.0058)],
           loc=(0, 0, -0.0330), rot=(0, 0, 0), mat='metal', bevel=0.0, interp=0)
    # ---- comb on a slotted post
    b.loft('comb', [dict(y=-0.240, w=0.030, h=0.012, z=0.062, r=0.005),
                    dict(y=-0.230, w=0.038, h=0.016, z=0.063, rt=0.008, rb=0.004),
                    dict(y=-0.150, w=0.038, h=0.016, z=0.062, rt=0.008, rb=0.004),
                    dict(y=-0.128, w=0.026, h=0.008, z=0.059, r=0.003)], mat='secondary', bevel=0.0008)
    pst = side(b, 'comb_post', [(-0.232, 0.038), (-0.196, 0.034), (-0.196, 0.056), (-0.232, 0.056)], 0.012, r=0.002,
               mat='metal', round=0.003)
    b.cut(pst, mslot(b, 'cp_sl', [(0.022, 0.0040, 0.03, (0, -0.214, 0.047))]))
    b.cyl('comb_wheel', 0.0090, 0.0060, (0.010, -0.214, 0.047), axis='X', mat='metal', segs=24, bevel=0.0005)
    # ---- butt plate and pad
    side(b, 'buttplate', [(-0.246, 0.050), (-0.254, 0.050), (-0.254, -0.128), (-0.246, -0.128)], 0.046, r=0.002,
         mat='metal', round=0.003)
    for zz in (0.020, -0.090):
        b.screw('bp_sc%d' % int(zz * 1000 + 100), (0.0230, -0.250, zz), axis='X', r=0.0030, height=0.0012)
    recoil_pad(b, -0.253, 0.024, 0.052, -0.130, 0.048)
    b.text('t', 'DAMP', 0.0036, (0.023 + 0.0002, -0.195, 0.0), side='right')
