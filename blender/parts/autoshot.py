"""Auto-shotgun platform (group `autoshot`): the Vosk SG-20 "Mastiff", a magazine-fed, gas-operated, select-fire
12-gauge combat shotgun (fictional).

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    upper    y [-0.256, -0.020]  z [-0.018, 0.0265], 44 mm wide; steel trunnion y [-0.0215, 0]; rail top z = 0.036
    lower    y [-0.2555, -0.004] z [-0.042, -0.016], 40 mm wide, flat underside for the ar_grip at y [-0.25, -0.19]
    magwell  y [-0.129, -0.031], mouth z = -0.056; magazine socket (0, -0.080, -0.016), 40 mm of the magazine in the well
    guard    y [-0.191, -0.127], bottom z = -0.077
    stock    socket (0, -0.260, -0.008) on the steel end plate (44.5 x 69.5 mm)
    handguards are 60.5 mm tall: top z = 0.0265 (rail base), bottom z = -0.034, inner cavity clears the gas system
"""
import math
import bmesh
from mathutils import Vector
import lib
from lib import part, _xf

RX_L = 0.260
UP_W, UP_B, UP_T = 0.044, -0.018, 0.0265
RAIL_TOP = 0.036
LO_W, LO_B = 0.040, -0.042
MAG_Y, MAG_Z = -0.080, -0.016
MW_MOUTH = -0.056
GRIP_Y = -0.196
STOCK_Z = -0.008
TRAVEL = 0.075

MAG_W, MAG_D = 0.0280, 0.0800
MAG_IN = 0.040                    # length of the magazine inside the well

HG_TOP, HG_BOT = UP_T, -0.034
GAS_Y = 0.195                     # gas block y [GAS_Y, GAS_Y + 0.030]
GAS_Z = 0.0160


# ============================================================================ helpers
def mbox(b, name, boxes, mat='metal', bevel=0.0004, node=None):
    """Many boxes in ONE mesh object. boxes = [(size, loc[, rot]), ...]."""
    bm = bmesh.new()
    for bx in boxes:
        size, loc = bx[0], bx[1]
        rot = bx[2] if len(bx) > 2 else (0, 0, 0)
        vs = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


_AX_ROT = {'X': (0, 90, 0), 'Y': (-90, 0, 0), 'Z': (0, 0, 0)}


def mcyl(b, name, cyls, axis='X', mat='metal', segs=12, bevel=0.0, node=None):
    """Many cylinders along `axis` in one mesh. cyls = [(r, length, loc), ...]."""
    bm = bmesh.new()
    for r, ln, loc in cyls:
        vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                   radius1=r, radius2=r, depth=ln)['verts']
        bmesh.ops.transform(bm, matrix=_xf(loc, _AX_ROT[axis]), verts=vs)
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
    """Side-silhouette part with filleted corners (pts may carry per-corner radii), optionally pillowed."""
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


def zloft(b, name, sections, yc=0.0, mat='primary', bevel=0.0008, segs=6, interp=3):
    """Loft running up the Z axis (sections keyed by world z), centred at world y = yc.
    Each section: dict(z=, w= (X width), d= (Y depth), r=, ry=0 (y offset))."""
    secs = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('ry', 0.0)) for s in sections]
    return b.loft(name, secs, loc=(0, yc, 0), rot=(90, 0, 0), mat=mat, bevel=bevel, segs=segs, interp=interp)


def lite_rail(b, name, length, loc, mat='metal', bevel=0.0):
    """Picatinny section with b.rail's dimensions and a single light chamfer on the teeth."""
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
    return b._add(name, bm, loc, (0, 0, 0), mat, bevel, None)


def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def ring_pts(R, n, a0=0.0):
    return [(R * math.sin(math.radians(a0 + 360.0 * k / n)), R * math.cos(math.radians(a0 + 360.0 * k / n)),
             a0 + 360.0 * k / n) for k in range(n)]


# ---------------------------------------------------------------- 12 ga shell (same dimensions as the pump gun's)
BRASS = [(0.0, 0.0086), (0.0004, 0.0101), (0.0013, 0.0101), (0.0015, 0.0098), (0.0128, 0.0098), (0.0130, 0.0094)]
HULL = [(0.0120, 0.0096), (0.0680, 0.0097), (0.0694, 0.0090), (0.0700, 0.0070), (0.0697, 0.0030), (0.0694, 0.0001)]


def shell(b, i, y_head, z=0.0, x=0.0, segs=16):
    """12 ga shell lying along +Y, head (rim) at y_head. Node round_<i>."""
    node = 'round_%d' % i
    b.lathe('sh_b%d' % i, BRASS, loc=(x, y_head, z), mat='brass', segs=segs, node=node)
    b.lathe('sh_h%d' % i, HULL, loc=(x, y_head, z), mat='accent', segs=segs, node=node)
    b.cyl('sh_p%d' % i, 0.0026, 0.0006, (x, y_head + 0.0001, z), mat='bare', segs=10, bevel=0, node=node)


# ============================================================================ receiver
@part(id="autoshot_receiver", name="Vosk SG-20 Mastiff Receiver", slot="receiver",
      base={"class": "shotgun", "feed": "mag", "damage": 11, "pellets": 8, "fireRate": 300, "recoil": 3.4,
            "spread": 3.8, "adsSpread": 0.75, "adsTime": 0.30, "mobility": 0.85, "range": 14, "velocity": 380,
            "loudness": 1.35, "modes": ["auto", "semi"], "caliber": "12 GA"},
      props=dict(platform="AUTOSHOT", boltTravel=TRAVEL),
      desc="Chunky gas-operated 12-gauge receiver with a deep flared magwell, a right-side charging handle on the "
           "bolt, a long ejection port and a full-length top rail; fires 300 rpm from box or drum magazines.")
def autoshot_receiver(b):
    # ================================================================ upper
    ZC, H = (UP_T + UP_B) / 2, UP_T - UP_B
    U = dict(r=0.0025, rt=0.0090)
    up = b.loft('upper', [S(-0.2560, UP_W - 0.0016, H - 0.0012, z=ZC, **U), S(-0.2530, UP_W, H, z=ZC, **U),
                          S(-0.1400, UP_W, H, z=ZC, **U), S(-0.0230, UP_W, H, z=ZC, **U),
                          S(-0.0200, UP_W - 0.0010, H - 0.0008, z=ZC, **U)], bevel=0.0008, interp=0)
    # steel trunnion / barrel seat, slightly proud of the upper
    tr = b.loft('trunnion', [S(-0.0215, 0.0452, 0.0457, 0.003, ZC, rt=0.0092), S(-0.0195, 0.0462, 0.0467, 0.003, ZC, rt=0.0095),
                             S(-0.0050, 0.0462, 0.0467, 0.003, ZC, rt=0.0095), S(0.0, 0.0436, 0.0440, 0.004, ZC, rt=0.0095)],
                mat='metal', bevel=0.0007, interp=1)
    b.cut(tr, mslot(b, 'tr_flats', [(0.0100, 0.0200, 0.0030, (sx * 0.0231, -0.0120, 0.0030)) for sx in (1, -1)], segs=4))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for z in (0.0095, -0.0040):
            b.screw('tr_sc%d_%d' % (sx, int(z * 1e4)), (sx * 0.0214, -0.0120, z), axis=ax, r=0.0026, height=0.0012)
    # steel end plate the stock seats on
    b.loft('end_plate', [S(-0.2600, 0.0432, 0.0682, 0.005, -0.00775, rt=0.0090), S(-0.2585, 0.0448, 0.0698, 0.005, -0.00775, rt=0.0092),
                         S(-0.2550, 0.0448, 0.0698, 0.005, -0.00775, rt=0.0092)], mat='metal', bevel=0.0007, interp=0)

    # ejection port (right): machined surround, then the port; the charging-handle track runs on behind it
    b.cut(up, b.profile('port_sur', rrect(-0.1315, -0.0345, -0.0125, 0.0160, 0.0045), 0.004, loc=(UP_W / 2, 0, 0), bevel=0))
    b.cut(up, b.profile('port', rrect(-0.1275, -0.0385, -0.0095, 0.0130, 0.0030), 0.026, loc=(UP_W / 2, 0, 0), bevel=0))
    b.cut(up, mslot(b, 'ch_track', [(0.0460, 0.0068, 0.0120, (0.0200, -0.1470, 0.0020))]))
    # recessed panels: long left panel (markings), right rear panel
    b.cut(up, b.profile('pnl_l', fillet([(-0.2460, -0.0105), (-0.0400, -0.0105), (-0.0330, -0.0030), (-0.0330, 0.0145),
                                         (-0.2460, 0.0145)], 0.0035), 0.0024, loc=(-UP_W / 2, 0, 0), bevel=0))
    b.cut(up, b.profile('pnl_r', fillet([(-0.2460, -0.0105), (-0.1790, -0.0105), (-0.1720, -0.0030), (-0.1720, 0.0145),
                                         (-0.2460, 0.0145)], 0.0035), 0.0024, loc=(UP_W / 2, 0, 0), bevel=0))
    # slanted vent slashes at the front of the left panel and behind the port track on the right
    b.cut(up, mslot(b, 'vents_l', [(0.0150, 0.0036, 0.0060, (-0.0205, -0.0560 - i * 0.0110, 0.0020), (62, 0, 0))
                                   for i in range(5)], segs=3))
    b.cut(up, mslot(b, 'vents_r', [(0.0150, 0.0036, 0.0060, (0.0205, -0.1920 - i * 0.0110, 0.0020), (62, 0, 0))
                                   for i in range(4)], segs=3))
    mbox(b, 'vent_liner', [((0.0370, 0.0620, 0.0160), (0, -0.0780, 0.0020)), ((0.0370, 0.0500, 0.0160), (0, -0.2090, 0.0020))],
         mat='metal', bevel=0)
    # raised reinforcing rib along the top shoulder (both sides)
    for sx in (1, -1):
        b.loft('rib%d' % sx, [S(-0.2480, 0.0030, 0.0030, 0.0012, 0.0190, sx * 0.0212), S(-0.2440, 0.0030, 0.0046, 0.0015, 0.0190, sx * 0.0218),
                              S(-0.0320, 0.0030, 0.0046, 0.0015, 0.0190, sx * 0.0218), S(-0.0270, 0.0030, 0.0030, 0.0012, 0.0190, sx * 0.0212)],
               bevel=0.0, segs=3, interp=0)
    lite_rail(b, 'top_rail', 0.250, (0, -0.2560, UP_T))
    mcyl(b, 'rail_sc', [(0.0022, 0.0012, (0, y, UP_T + 0.0056)) for y in (-0.2310, -0.1310, -0.0310)], axis='Z',
         mat='bare', segs=6)

    # interior seen through the port, then the bolt with its charging handle (all reciprocate)
    b.box('port_wall', (0.0010, 0.0880, 0.0220), (0.0085, -0.0830, 0.0018), mat='metal', bevel=0.0)
    bolt = b.loft('bolt', [S(-0.1250, 0.0100, 0.0196, 0.0030, 0.0018, x=0.0142), S(-0.0440, 0.0100, 0.0196, 0.0030, 0.0018, x=0.0142)],
                  mat='bare', bevel=0.0006, node='anim_bolt', segs=3, interp=0)
    b.cut(bolt, mslot(b, 'bolt_gr', [(0.0420, 0.0036, 0.0030, (0.0192, -0.0980, 0.0075)),
                                     (0.0200, 0.0030, 0.0030, (0.0192, -0.0600, -0.0045))]))
    b.cut(bolt, mbox(b, 'bolt_ser', [((0.0020, 0.0012, 0.0100), (0.0192, -0.1120 - i * 0.0028, -0.0030)) for i in range(4)]))
    b.box('extractor', (0.0018, 0.0160, 0.0040), (0.0192, -0.0500, 0.0068), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('ext_pin', 0.0012, 0.0024, (0.0195, -0.0560, 0.0068), axis='X', mat='bare', segs=8, node='anim_bolt')
    b.box('ch_root', (0.0060, 0.0130, 0.0080), (0.0215, -0.0620, 0.0020), mat='metal', bevel=0.0008, node='anim_bolt')
    b.lathe('ch_knob', [(0.0, 0.0044), (0.0030, 0.0044), (0.0042, 0.0064), (0.0068, 0.0064), (0.0076, 0.0052), (0.0086, 0.0064),
                        (0.0112, 0.0064), (0.0120, 0.0052), (0.0130, 0.0064), (0.0170, 0.0068), (0.0184, 0.0060), (0.0190, 0.0040)],
            loc=(0.0240, -0.0620, 0.0020), axis='X', mat='metal', segs=20, node='anim_bolt')
    # case deflector lump behind the port, above the handle track
    b.loft('deflector', [S(-0.1500, 0.0020, 0.0070, 0.0010, 0.0115, x=0.0218), S(-0.1410, 0.0056, 0.0096, 0.0022, 0.0115, x=0.0232),
                         S(-0.1345, 0.0056, 0.0096, 0.0022, 0.0115, x=0.0232)], bevel=0.0005, segs=3, interp=1)

    # ================================================================ lower (pillowed)
    lo = side(b, 'lower', [(-0.0040, -0.0160, 0.0), (-0.2555, -0.0160, 0.0), (-0.2555, -0.0385, 0.002),
                           (-0.2520, LO_B, 0.002), (-0.0340, LO_B, 0.0), (-0.0340, -0.0500, 0.002),
                           (-0.0250, -0.0500, 0.005), (-0.0040, -0.0340, 0.004)], LO_W, round=0.0030, bevel=0.0008)
    mw = zloft(b, 'magwell', [dict(z=MW_MOUTH, w=0.0500, d=0.1040, r=0.0075), dict(z=-0.0520, w=0.0476, d=0.1010, r=0.0065),
                              dict(z=-0.0440, w=0.0444, d=0.0980, r=0.0045), dict(z=-0.0175, w=0.0444, d=0.0980, r=0.0045)],
               yc=MAG_Y, bevel=0.0008)
    for sx in (1, -1):   # flat machined panels on the magwell for the markings
        b.cut(mw, b.profile('mw_pk%d' % sx, rrect(-0.1200, -0.0400, -0.0425, -0.0225, 0.0035), 0.0024,
                            loc=(sx * 0.0222, 0, 0), bevel=0))
    b.cut(mw, mbox(b, 'mw_ser', [((0.0300, 0.0030, 0.0012), (0, -0.0310, -0.0230 - i * 0.0032)) for i in range(8)], bevel=0))
    b.cut(mw, mslot(b, 'mw_belt', [(0.0900, 0.0020, 0.0020, (sx * 0.0238, MAG_Y, -0.0485)) for sx in (1, -1)]))
    b.cut(lo, b.box('mw_cut', (0.0300, 0.0840, 0.0700), (0, MAG_Y, -0.0360), bevel=0))
    b.cut(mw, b.box('mw_cut', (0.0300, 0.0840, 0.0900), (0, MAG_Y, -0.0360), bevel=0))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0640, w=0.0430, d=0.0970, r=0.005), dict(z=-0.0560, w=0.0390, d=0.0925, r=0.004),
                                     dict(z=-0.0480, w=0.0296, d=0.0836, r=0.001)], yc=MAG_Y, bevel=0, interp=1))
    # raised guide ribs framing the magwell panels
    mbox(b, 'mw_ribs', [((0.0026, 0.0040, 0.0250), (sx * 0.0226, y, -0.0310)) for sx in (1, -1) for y in (-0.1238, -0.0362)],
         mat='primary', bevel=0.0009)
    # front web pocket (both sides)
    for sx in (1, -1):
        b.cut(lo, b.profile('web_pk%d' % sx, fillet([(-0.0280, -0.0450), (-0.0090, -0.0320), (-0.0090, -0.0215),
                                                      (-0.0280, -0.0215)], 0.0025), 0.0024, loc=(sx * LO_W / 2, 0, 0), bevel=0))
        b.cut(lo, b.profile('fc_pk%d' % sx, rrect(-0.1900, -0.1360, -0.0375, -0.0215, 0.0030), 0.0020,
                            loc=(sx * LO_W / 2, 0, 0), bevel=0))
    # trigger guard, trigger, magazine paddle
    guard = side(b, 'guard', [(-0.1270, -0.0400, 0.0), (-0.1270, -0.0660, 0.004), (-0.1370, -0.0770, 0.008),
                              (-0.1780, -0.0770, 0.010), (-0.1910, -0.0640, 0.006), (-0.1910, -0.0400, 0.0)],
                 0.0150, round=0.0032)
    b.cut(guard, b.profile('guard_in', fillet([(-0.1330, -0.0340), (-0.1330, -0.0640), (-0.1395, -0.0722), (-0.1760, -0.0722),
                                               (-0.1860, -0.0620), (-0.1860, -0.0340)], 0.0045), 0.04, bevel=0))
    side(b, 'trigger', [(-0.1565, -0.0405), (-0.1585, -0.0480), (-0.1600, -0.0545), (-0.1592, -0.0590),
                        (-0.1570, -0.0615, 0.0008), (-0.1612, -0.0622, 0.0008), (-0.1642, -0.0590),
                        (-0.1652, -0.0530), (-0.1642, -0.0470), (-0.1632, -0.0405)],
         0.0060, r=0.0012, mat='metal', round=0.0013, n=2)
    pad = side(b, 'mag_paddle', [(-0.1338, -0.0410), (-0.1385, -0.0410), (-0.1392, -0.0540, 0.002), (-0.1368, -0.0600, 0.002),
                                 (-0.1340, -0.0585, 0.001)], 0.0110, r=0.001, mat='metal', round=0.0015, n=2)
    b.cut(pad, mbox(b, 'pad_ser', [((0.0130, 0.0016, 0.0010), (0, -0.1402, -0.0470 - i * 0.0030)) for i in range(3)]))
    # pins in raised bosses
    PINS = [(-0.0180, -0.0270, 0.0032, 0.0052), (-0.1580, -0.0300, 0.0024, 0.0042), (-0.1760, -0.0275, 0.0024, 0.0042),
            (-0.2400, -0.0270, 0.0032, 0.0050)]
    mcyl(b, 'pin_boss', [(rb, LO_W + 0.0010, (0, y, z)) for (y, z, rp, rb) in PINS], mat='primary', segs=18, bevel=0.0004)
    mcyl(b, 'pins', [(rp, LO_W + 0.0022, (0, y, z)) for (y, z, rp, rb) in PINS], mat='bare', segs=14)
    mcyl(b, 'pin_dimple', [(rp * 0.45, LO_W + 0.0026, (0, y, z)) for (y, z, rp, rb) in PINS], mat='metal', segs=8)
    # ambi selector above the grip: hub + lever, S / 1 / A
    mcyl(b, 'sel_hub', [(0.0056, LO_W + 0.0030, (0, -0.2100, -0.0285))], mat='metal', segs=20, bevel=0.0005)
    for sx in (1, -1):
        side(b, 'sel_lv%d' % sx, [(-0.2110, -0.0252), (-0.1970, -0.0262, 0.0018), (-0.1958, -0.0290, 0.0018),
                                  (-0.2110, -0.0318)], 0.0028, r=0.0012, x=sx * 0.0225, mat='metal', round=0.0008, n=2)
        b.text('t_s%d' % sx, 'S', 0.0026, (sx * (LO_W / 2 + 0.0001), -0.1925, -0.0275), side='right' if sx > 0 else 'left')
        b.text('t_1%d' % sx, '1', 0.0026, (sx * (LO_W / 2 + 0.0001), -0.2100, -0.0200), side='right' if sx > 0 else 'left')
        b.text('t_a%d' % sx, 'A', 0.0026, (sx * (LO_W / 2 + 0.0001), -0.2270, -0.0275), side='right' if sx > 0 else 'left')
    b.cyl('sel_dot', 0.0010, 0.0008, (0.0240, -0.1990, -0.0276), axis='X', mat='accent', segs=10, bevel=0)
    # bolt release (left, above the guard) on a boss
    side(b, 'bc_boss', [(-0.1500, -0.0185), (-0.1340, -0.0185), (-0.1340, -0.0280), (-0.1500, -0.0280)], 0.0024,
         r=0.0018, x=-0.0205, mat='primary', round=0.0006, n=2)
    bc = side(b, 'bolt_rel', [(-0.1485, -0.0195), (-0.1355, -0.0200), (-0.1365, -0.0330, 0.002), (-0.1475, -0.0325)],
              0.0028, r=0.0010, x=-0.0226, mat='metal', round=0.0007, n=2)
    b.cut(bc, mbox(b, 'bc_ser', [((0.0012, 0.0110, 0.0008), (-0.0241, -0.1420, -0.0240 - i * 0.0022)) for i in range(4)]))
    # rear QD sling cup (left) and a cover plate with screws (right)
    b.cyl('qd', 0.0064, 0.0034, (-UP_W / 2 + 0.0008, -0.2330, 0.0030), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_in', 0.0031, 0.0040, (-UP_W / 2 + 0.0004, -0.2330, 0.0030), axis='X', mat='secondary', segs=12)
    for (y, z) in ((-0.2400, 0.0100), (-0.1800, 0.0100), (-0.2400, -0.0065)):
        b.screw('pr_sc%d_%d' % (int(-y * 1e3), int((z + 1) * 1e4)), (UP_W / 2 - 0.0012, y, z), axis='X', r=0.0019,
                height=0.0009, kind='torx')
    # markings
    b.text('t_model', 'VOSK SG-20', 0.0048, (-UP_W / 2 + 0.0012, -0.1700, 0.0050), side='left')
    b.text('t_name', 'MASTIFF', 0.0028, (-UP_W / 2 + 0.0012, -0.1700, -0.0045), side='left')
    b.text('t_cal', '12 GA', 0.0050, (0.0211, -0.0800, -0.0325), side='right')
    b.text('t_serial', 'VA-31077', 0.0028, (-0.0211, -0.0800, -0.0325), side='left')
    b.text('t_arms', 'VOSK ARMS', 0.0026, (UP_W / 2 - 0.0012, -0.2120, 0.0100), side='right')

    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['autoshot'], default='autoshot_barrel_18')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['autoshot'], default='autoshot_hg_poly')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['autoshot'], default='autoshot_mag_10')
    b.socket('stock', (0, -RX_L, STOCK_Z), slot='stock', tags=['autoshot'], default='autoshot_stock_fixed')
    b.socket('grip', (0, GRIP_Y, LO_B), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('optic', (0, -0.1200, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.0230, -0.0830, 0.0020))
    b.fx('sight', (0, -0.1200, RAIL_TOP))


# ============================================================================ barrels
def make_barrel(b, L, kind):
    R = 0.0108
    pts = [(-0.0140, 0.0132), (-0.0005, 0.0132), (0.0, 0.0158), (0.0100, 0.0158), (0.0112, 0.0138), (0.0600, 0.0138),
           (0.0800, 0.0130), (GAS_Y + 0.0360, 0.0130), (GAS_Y + 0.0420, 0.0123), (L - 0.0300, 0.0123), (L - 0.0240, R),
           (L - 0.0015, R), (L, R - 0.0008)]
    bar = b.lathe('barrel', pts, mat='metal', segs=32)
    b.cut(bar, b.cyl('bore', 0.0092, 0.06, (0, L - 0.020, 0), segs=28))
    b.cut(bar, mbox(b, 'nut_notch', [((0.0050, 0.0060, 0.0040), (x, 0.0050, z), (0, a, 0)) for (x, z, a) in ring_pts(0.0158, 10)],
                    bevel=0))
    # gas block with the piston housing on top, piston tube back to the trunnion, regulator knob in front
    b.lathe('gas_ring', [(0.0, 0.0145), (0.0020, 0.0166), (0.0280, 0.0166), (0.0300, 0.0145)], loc=(0, GAS_Y, 0),
            mat='metal', segs=32)
    b.loft('gas_house', [S(GAS_Y, 0.0120, 0.0090, 0.0040, GAS_Z - 0.0008), S(GAS_Y + 0.0030, 0.0136, 0.0104, 0.0048, GAS_Z - 0.0008),
                         S(GAS_Y + 0.0270, 0.0136, 0.0104, 0.0048, GAS_Z - 0.0008), S(GAS_Y + 0.0300, 0.0120, 0.0090, 0.0040, GAS_Z - 0.0008)],
           mat='metal', bevel=0.0, segs=4, interp=0)
    b.cyl('gas_tube', 0.0041, GAS_Y - 0.0080, (0, (GAS_Y + 0.0100) / 2, GAS_Z), mat='bare', segs=16, bevel=0.0)
    b.lathe('gas_nut', [(0.0100, 0.0052), (0.0180, 0.0052), (0.0190, 0.0044)], loc=(0, 0, GAS_Z), mat='metal', segs=6)
    knob = b.lathe('gas_knob', [(0.0, 0.0040), (0.0050, 0.0040), (0.0058, 0.0050), (0.0130, 0.0050), (0.0140, 0.0036)],
                   loc=(0, GAS_Y + 0.0300, GAS_Z - 0.0008), mat='metal', segs=16)
    b.cut(knob, mbox(b, 'knob_fl', [((0.0030, 0.0060, 0.0030), (x, GAS_Y + 0.0395, GAS_Z - 0.0008 + z), (0, a, 0))
                                    for (x, z, a) in ring_pts(0.0055, 6)], bevel=0))
    mcyl(b, 'gas_pins', [(0.0015, 0.0330, (0, GAS_Y + yy, -0.0060)) for yy in (0.0080, 0.0220)], mat='bare', segs=10)
    b.text('t_ga', '12 GA  76', 0.0024, (-0.0139, 0.0380, 0.0), side='left')
    if kind == 'short':
        # heavy muzzle section: cooling rings and a low protected front post
        b.lathe('rings', [(0.0, 0.0122), (0.0012, 0.0142), (0.0052, 0.0142), (0.0064, 0.0127), (0.0090, 0.0127), (0.0102, 0.0142),
                          (0.0142, 0.0142), (0.0154, 0.0127), (0.0180, 0.0127), (0.0192, 0.0142), (0.0232, 0.0142), (0.0244, 0.0122)],
                loc=(0, L - 0.0540, 0), mat='metal', segs=32)
    elif kind == 'std':
        # barrel band with a sling loop, bead on a ramp
        b.lathe('band', [(0.0, 0.0125), (0.0015, 0.0146), (0.0125, 0.0146), (0.0140, 0.0125)], loc=(0, 0.3450, 0), mat='metal', segs=32)
        b.box('band_lug', (0.0080, 0.0120, 0.0090), (0, 0.3520, -0.0166), mat='metal', bevel=0.0012)
        b.tube('sling_loop', 0.0085, 0.0062, 0.0036, (0, 0.3520, -0.0262), axis='X', mat='metal', segs=24)
        b.screw('band_sc', (0.0040, 0.3520, -0.0170), axis='X', r=0.0020, height=0.0010, kind='slot')
        b.loft('bead_ramp', [S(L - 0.0420, 0.0050, 0.0012, 0.0006, R - 0.0002), S(L - 0.0200, 0.0064, 0.0050, 0.0018, R + 0.0014),
                             S(L - 0.0120, 0.0064, 0.0050, 0.0018, R + 0.0014)], mat='metal', bevel=0.0003)
        b.lathe('bead', [(0, 0.0001), (0.0006, 0.0017), (0.0020, 0.0022), (0.0034, 0.0017), (0.0040, 0.0001)],
                loc=(0, L - 0.0165, R + 0.0062), axis='Z', mat='accent', segs=14)
    elif kind == 'long':
        # perforated heat shield over the exposed barrel, standing off on two bands
        y0, y1 = 0.3050, L - 0.0500
        hs = b.tube('shield', 0.0182, 0.0169, y1 - y0, (0, (y0 + y1) / 2, 0), mat='primary', segs=36, bevel=0.0)
        b.cut(hs, b.box('hs_cut', (0.06, y1 - y0 + 0.01, 0.030), (0, (y0 + y1) / 2, -0.0200), bevel=0))
        holes, sides = [], []
        y = y0 + 0.0150
        k = 0
        while y < y1 - 0.0100:
            for x in ((0.0,) if k % 2 == 0 else (-0.0085, 0.0085)):
                holes.append((0.0034, 0.03, (x, y, 0.0150)))
            if k % 2 == 0:
                sides.append((0.0030, 0.06, (0, y, 0.0030)))
            y += 0.0105
            k += 1
        b.cut(hs, mcyl(b, 'hs_holes', holes, axis='Z', segs=10))
        b.cut(hs, mcyl(b, 'hs_sides', sides, axis='X', segs=10))
        for yy in (y0 + 0.0050, y1 - 0.0050):
            b.tube('hs_band%d' % int(yy * 1000), 0.0192, 0.0120, 0.0080, (0, yy, 0), mat='metal', segs=36, bevel=0.0005)
            b.screw('hs_sc%d' % int(yy * 1000), (0.0, yy, -0.0191), axis='-Z', r=0.0020, height=0.0009)
        side(b, 'fsight', [(L - 0.0420, 0.0100), (L - 0.0220, 0.0100), (L - 0.0250, 0.0215, 0.001), (L - 0.0340, 0.0215, 0.001)],
             0.0034, r=0.0008, mat='metal', round=0.0009, n=2)
        b.tube('fs_band', 0.0126, 0.0109, 0.0200, (0, L - 0.0320, 0), mat='metal', segs=28, bevel=0.0004)
        b.box('fs_dot', (0.0014, 0.0018, 0.0018), (0, L - 0.0300, 0.0205), mat='accent', bevel=0)
    b.socket('choke', (0, L, 0), slot='choke', tags=['shotgun', 'autoshot'])
    b.fx('muzzle', (0, L, 0))


@part(id="autoshot_barrel_12", name="SG-20 12\" Entry Barrel", slot="barrel", fits=["autoshot"],
      mods=dict(range=-0.22, spread=0.18, velocity=-0.06, recoil=0.07, loudness=0.10, mobility=0.07, adsTime=-0.07),
      desc="305 mm barrel with a ringed heavy muzzle section: quick through doorways, wide pattern, sharp blast.")
def autoshot_barrel_12(b):
    make_barrel(b, 0.305, 'short')
    b.sockets[-1]['default'] = 'shotgun_choke_breacher'


@part(id="autoshot_barrel_18", name="SG-20 18\" Service Barrel", slot="barrel", fits=["autoshot"], mods={},
      desc="457 mm service barrel with a sling band and a bead on a ramp; the balanced default.")
def autoshot_barrel_18(b):
    make_barrel(b, 0.457, 'std')
    b.sockets[-1]['default'] = 'shotgun_choke_cyl'


@part(id="autoshot_barrel_22", name="SG-20 22\" Shielded Barrel", slot="barrel", fits=["autoshot"],
      mods=dict(range=0.22, spread=-0.14, velocity=0.05, recoil=-0.06, mobility=-0.08, adsTime=0.09),
      desc="559 mm barrel under a perforated heat shield with a blade front sight: tighter and further, slow to swing.")
def autoshot_barrel_22(b):
    make_barrel(b, 0.559, 'long')
    b.sockets[-1]['default'] = 'shotgun_choke_ported'


# ============================================================================ handguards
HG_ZC, HG_H = (HG_TOP + HG_BOT) / 2, HG_TOP - HG_BOT
CAV = dict(w=0.0376, h=0.0516, z=-0.0027, r=0.0165)      # inner cavity: z [-0.0285, 0.0231], clears r 16 mm + gas system


def hg_cavity(b, body, L):
    b.cut(body, b.loft('cav', [dict(CAV, y=-0.01), dict(CAV, y=L + 0.02)], bevel=0, interp=0))


@part(id="autoshot_hg_poly", name="SG-20 Polymer Handguard", slot="handguard", fits=["autoshot"], mods={},
      desc="Deep-bellied polymer handguard over a steel heat shield, with grip grooves and one accessory slot per face.")
def autoshot_hg_poly(b):
    L = 0.255
    HW = 0.0240
    main = dict(w=2 * HW, h=HG_H, z=HG_ZC, rt=0.0120, rb=0.0100)
    body = b.loft('hg', [dict(main, y=0.0005, w=0.0452, h=HG_H - 0.0010), dict(main, y=0.0040), dict(main, y=0.0600),
                         dict(main, y=0.1450, w=2 * HW + 0.0020, h=HG_H + 0.0030, z=HG_ZC - 0.0015),
                         dict(main, y=L - 0.0300, w=2 * HW, h=HG_H), dict(main, y=L - 0.0080, w=2 * HW - 0.0010, h=HG_H - 0.0010),
                         dict(main, y=L, w=2 * HW - 0.0050, h=HG_H - 0.0060, rt=0.0130, rb=0.0120)],
                  mat='secondary', bevel=0.0008, interp=2)
    hg_cavity(b, body, L)
    # vents along both top shoulders showing the steel liner; accessory slots; grip grooves
    cuts = []
    for i in range(7):
        y = 0.0340 + i * 0.0310
        for sx in (1, -1):
            cuts.append((0.0220, 0.0062, 0.0140, (sx * 0.0196, y, 0.0226), (0, -sx * 45, 0)))
    mid = 0.1300
    cuts += [(0.0320, 0.0070, 0.0120, (sx * HW, mid, 0.0030)) for sx in (1, -1)]
    cuts += [(0.0320, 0.0070, 0.0120, (0, mid, HG_BOT), (0, 90, 0))]
    b.cut(body, mslot(b, 'hg_cuts', cuts))
    grooves = []
    for sx in (1, -1):
        for k in range(3):
            grooves.append((0.1900 - k * 0.0120, 0.0032, 0.0030, (sx * (HW + 0.0008), 0.1300, -0.0100 - k * 0.0066)))
    b.cut(body, mslot(b, 'hg_grooves', grooves, segs=4))
    # steel liner (the heat shield) inside
    liner = b.loft('liner', [dict(CAV, y=0.0060), dict(CAV, y=L - 0.0040)], mat='metal', bevel=0, interp=0)
    b.cut(liner, b.loft('liner_in', [dict(CAV, y=-0.01, w=CAV['w'] - 0.0022, h=CAV['h'] - 0.0022, r=0.0155),
                                     dict(CAV, y=L + 0.02, w=CAV['w'] - 0.0022, h=CAV['h'] - 0.0022, r=0.0155)], bevel=0, interp=0))
    # steel nose cap and rear retaining band with screws
    cap = b.loft('cap', [dict(main, y=L - 0.0020, w=2 * HW - 0.0052, h=HG_H - 0.0062, rt=0.0130, rb=0.0120),
                         dict(main, y=L + 0.0030, w=2 * HW - 0.0070, h=HG_H - 0.0080, rt=0.0130, rb=0.0120),
                         dict(main, y=L + 0.0050, w=2 * HW - 0.0100, h=HG_H - 0.0110, rt=0.0130, rb=0.0120)],
                 mat='metal', bevel=0.0005, interp=0)
    b.cut(cap, b.cyl('cap_bore', 0.0168, 0.03, (0, L, 0), segs=32))
    b.cut(cap, b.box('cap_gas', (0.0170, 0.03, 0.0200), (0, L, 0.0140), bevel=0))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0120, L - 0.0180):
            b.screw('hg_sc%d_%d' % (sx, int(yy * 1e4)), (sx * (HW - 0.0002), yy, -0.0180), axis=ax, r=0.0024, height=0.0012)
    # hand stop lip under the nose
    b.loft('lip', [S(L - 0.0340, 0.0240, 0.0030, 0.0015, HG_BOT - 0.0005), S(L - 0.0200, 0.0260, 0.0090, 0.0040, HG_BOT - 0.0030),
                   S(L - 0.0100, 0.0260, 0.0100, 0.0045, HG_BOT - 0.0034), S(L - 0.0060, 0.0240, 0.0070, 0.0030, HG_BOT - 0.0020)],
           mat='secondary', bevel=0.0, segs=4, interp=2)
    b.text('t_hot', 'HOT', 0.0026, (HW + 0.0001, 0.0260, 0.0100), side='right')
    b.socket('rail_bottom', (0, mid, HG_BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW, mid, 0.0030), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, 0.0030), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, 0.1400, HG_BOT))


@part(id="autoshot_hg_alloy", name="SG-20 Alloy M-LOK Handguard", slot="handguard", fits=["autoshot"],
      mods=dict(recoil=-0.05, spread=-0.03, adsTime=0.05, mobility=-0.03),
      desc="Long extruded alloy handguard with M-LOK slots on three faces and a full top rail; adds weight out front.")
def autoshot_hg_alloy(b):
    L = 0.290
    HW, BOT = 0.0225, -0.0320
    ZC, H = (HG_TOP + BOT) / 2, HG_TOP - BOT
    main = dict(w=2 * HW, h=H, z=ZC, rt=0.0115, rb=0.0100)
    band = dict(w=2 * HW + 0.0022, h=H + 0.0024, z=ZC - 0.0012, rt=0.0120, rb=0.0105)
    body = b.loft('hg', [dict(main, y=0.0005, w=2 * HW), dict(band, y=0.0030), dict(band, y=0.0300), dict(main, y=0.0340),
                         dict(main, y=L - 0.0120), dict(main, y=L - 0.0040, w=2 * HW - 0.0010, h=H - 0.0008),
                         dict(main, y=L, w=2 * HW - 0.0036, h=H - 0.0040, z=ZC + 0.0010)], bevel=0.0008, interp=0)
    b.cut(body, b.loft('cav', [dict(CAV, y=-0.01, h=0.0506, z=-0.0022), dict(CAV, y=L + 0.02, h=0.0506, z=-0.0022)],
                       bevel=0, interp=0))
    ys = []
    y = 0.0580
    while y + 0.0160 < L - 0.0100:
        ys.append(y)
        y += 0.0420
    slots = []
    for i, yc in enumerate(ys):
        slots += [(0.0320, 0.0070, 0.0120, (sx * HW, yc, -0.0030)) for sx in (1, -1)]
        slots += [(0.0320, 0.0070, 0.0120, (0, yc, BOT), (0, 90, 0))]
        if i + 1 < len(ys):
            yv = yc + 0.0210
            slots += [(0.0180, 0.0060, 0.0120, (0.0188, yv, -0.0284), (0, 45, 0)),
                      (0.0180, 0.0060, 0.0120, (-0.0188, yv, -0.0284), (0, 135, 0)),
                      (0.0130, 0.0046, 0.0100, (0.0186, yv, 0.0222), (0, -45, 0)),
                      (0.0130, 0.0046, 0.0100, (-0.0186, yv, 0.0222), (0, -135, 0))]
    b.cut(body, mslot(b, 'hg_slots', slots))
    fl = L - 0.0600
    b.cut(body, mslot(b, 'hg_flute', [(fl, 0.0030, 0.0018, (sx * HW, 0.0420 + fl / 2, 0.0090)) for sx in (1, -1)]))
    lite_rail(b, 'hg_rail', L - 0.0060, (0, 0.0030, HG_TOP))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0090, 0.0240):
            b.screw('hg_sc%d_%d' % (sx, int(yy * 1e4)), (sx * (HW + 0.0009), yy, -0.0120), axis=ax, r=0.0025, height=0.0012)
    b.cyl('hg_qd', 0.0062, 0.0034, (-(HW + 0.0010), 0.0165, 0.0050), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('hg_qd_in', 0.0030, 0.0038, (-(HW + 0.0014), 0.0165, 0.0050), axis='X', mat='secondary', segs=12)
    b.text('t_hg', 'SG-20 M', 0.0024, (HW + 0.0011, 0.0165, 0.0050), side='right')
    mid = round(ys[len(ys) // 2], 4)
    b.socket('rail_bottom', (0, mid, BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW, mid, -0.0030), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, -0.0030), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('optic_front', (0, round(L - 0.0500, 4), RAIL_TOP), slot='optic', tags=['pic'])
    b.fx('hand_l', (0, mid, BOT))


# ============================================================================ magazines
def mag_top(b, depth, curve=0.0, mat='secondary'):
    """Single-stack 12 ga box body from the feed lips (z = 0) straight down to z = -depth, two shells at the lips.
    Below the well the body swells and may lean forward (`curve`, metres of offset per metre squared)."""
    W, D = MAG_W, MAG_D

    def ry(z):
        t = max(0.0, -z - 0.0500)
        return curve * t * t
    secs = [dict(z=-depth, w=W + 0.0030, d=D + 0.0030, r=0.0050, ry=ry(-depth))]
    z = -depth + 0.0300
    while z < -MAG_IN - 0.0150:
        secs.append(dict(z=z, w=W + 0.0030, d=D + 0.0030, r=0.0050, ry=ry(z)))
        z += 0.0300
    secs += [dict(z=-MAG_IN - 0.0080, w=W + 0.0030, d=D + 0.0030, r=0.0050), dict(z=-MAG_IN - 0.0030, w=W, d=D, r=0.0040),
             dict(z=-0.0050, w=W, d=D, r=0.0040), dict(z=0.0, w=W - 0.0014, d=D - 0.0010, r=0.0036)]
    body = zloft(b, 'body', secs, mat=mat, bevel=0.0007, interp=1)
    b.cut(body, b.box('cavity', (0.0226, 0.0744, 0.0600), (0, 0, -0.0120), bevel=0))
    b.cut(body, b.stadium('nose', 0.0320, 0.0170, 0.0120, loc=(0, D / 2, 0.0), long='Z', deep='Y'))
    b.cut(body, b.box('catch', (0.0120, 0.0050, 0.0060), (0, -D / 2, -0.0300), bevel=0))
    lip = [(-0.0372, -0.0050), (0.0180, -0.0050), (0.0250, -0.0020, 0.001), (0.0180, 0.0006), (-0.0360, 0.0006), (-0.0384, -0.0020, 0.001)]
    for sx in (1, -1):
        b.profile('lip%d' % sx, fillet(lip, 0.0008, 2), 0.0044, loc=(sx * 0.0108, 0, 0), mat='metal', bevel=0.0004)
    b.box('follower', (0.0210, 0.0700, 0.0040), (0, 0, -0.0410), mat='accent', bevel=0.0006)
    for i in range(2):
        shell(b, i, -0.0350, z=-0.0106 - i * 0.0205)
    return body, ry


def mag_ribs(b, z0, z1, ry, mat='secondary'):
    """Horizontal reinforcing ribs, one per shell position, on the exposed body between z0 (top) and z1."""
    W, D = MAG_W + 0.0030, MAG_D + 0.0030
    ribs = []
    z = z0
    while z > z1:
        ribs.append((D - 0.0200, 0.0052, W + 0.0024, (0, ry(z), z)))
        z -= 0.0205
    if ribs:
        mslot(b, 'ribs', ribs, mat=mat, bevel=0.0005, segs=4)
    return len(ribs)


def mag_floor(b, z, yo, w=MAG_W + 0.0090, d=MAG_D + 0.0090, h=0.0100):
    """Floor plate whose top face is at z."""
    fl = zloft(b, 'floor', [dict(z=z - h, w=w - 0.0030, d=d - 0.0040, r=0.0060, ry=yo), dict(z=z - h + 0.0030, w=w, d=d, r=0.0075, ry=yo),
                            dict(z=z - 0.0015, w=w, d=d, r=0.0075, ry=yo), dict(z=z, w=w - 0.0020, d=d - 0.0020, r=0.0065, ry=yo)],
               mat='secondary', bevel=0.0006, interp=1)
    b.cut(fl, mslot(b, 'fl_gr', [(d * 0.55, 0.0020, 0.0030, (sx * w / 2, yo, z - h * 0.5)) for sx in (1, -1)]))
    zloft(b, 'floor_pad', [dict(z=z - h - 0.0018, w=w - 0.0080, d=d - 0.0100, r=0.0050, ry=yo),
                           dict(z=z - h + 0.0004, w=w - 0.0066, d=d - 0.0086, r=0.0050, ry=yo)], mat='rubber', bevel=0.0, interp=0)
    b.cyl('floor_btn', 0.0034, 0.0018, (0, yo - d * 0.25, z - h - 0.0024), axis='Z', mat='metal', segs=16)


@part(id="autoshot_mag_5", name="SG-20 5-Round Box Magazine", slot="magazine", fits=["autoshot"],
      mods=dict(mobility=0.04, adsTime=-0.04),
      props=dict(magSize=5, reloadTime=1.9, visibleRounds=2),
      desc="Short straight five-round box that barely clears the magwell: handy and quick to swap, empty in a second.")
def autoshot_mag_5(b):
    L = 0.130
    body, ry = mag_top(b, L)
    mag_ribs(b, -MAG_IN - 0.0240, -L + 0.0100, ry)
    b.text('t_5', '5', 0.0050, (MAG_W / 2 + 0.0016, -0.0280, -0.0575), side='right')
    mag_floor(b, -L + 0.0030, 0.0)


@part(id="autoshot_mag_10", name="SG-20 10-Round Box Magazine", slot="magazine", fits=["autoshot"], mods={},
      props=dict(magSize=10, reloadTime=2.3, visibleRounds=2),
      desc="Long ten-round box with a forward sweep to stack the rimmed shells; the standard load.")
def autoshot_mag_10(b):
    L = 0.218
    body, ry = mag_top(b, L, curve=0.62)
    mag_ribs(b, -MAG_IN - 0.0240, -L + 0.0100, ry)
    b.text('t_10', '10', 0.0050, (MAG_W / 2 + 0.0016, -0.0280, -0.0575), side='right')
    # steel reinforcing strap up the rear spine
    b.cut(body, mcyl(b, 'witness', [(0.0024, 0.0060, (0, ry(-0.0750 - k * 0.0410) - (MAG_D + 0.0030) / 2, -0.0750 - k * 0.0410))
                                    for k in range(4)], axis='Y', segs=12))
    mag_floor(b, -L + 0.0030, ry(-L))


@part(id="autoshot_mag_drum20", name="SG-20 20-Round Drum", slot="magazine", fits=["autoshot"],
      mods=dict(mobility=-0.10, adsTime=0.12, recoil=-0.05),
      props=dict(magSize=20, reloadTime=3.4, visibleRounds=2),
      desc="Twenty-round clockwork drum on a box tower: four seconds of automatic fire, heavy, wide and slow to change.")
def autoshot_mag_drum20(b):
    body, ry = mag_top(b, 0.0900)
    DZ, DR, DH = -0.1500, 0.0820, 0.0430
    # neck flaring from the tower into the drum
    zloft(b, 'neck', [dict(z=-0.1000, w=0.0640, d=0.0860, r=0.0080), dict(z=-0.0760, w=0.0420, d=0.0850, r=0.0060),
                      dict(z=-0.0560, w=MAG_W + 0.0040, d=MAG_D + 0.0040, r=0.0050)], mat='secondary', bevel=0.0007, interp=2)
    shellb = b.lathe('drum', [(-DH, DR - 0.0100), (-DH + 0.0030, DR - 0.0030), (-DH + 0.0090, DR), (-0.0140, DR), (-0.0125, DR + 0.0016),
                              (-0.0040, DR + 0.0016), (-0.0025, DR), (0.0025, DR), (0.0040, DR + 0.0016), (0.0125, DR + 0.0016),
                              (0.0140, DR), (DH - 0.0090, DR), (DH - 0.0030, DR - 0.0030), (DH, DR - 0.0100)],
                     loc=(0, 0, DZ), mat='secondary', segs=48)
    # grip notches around the two raised bands
    b.cut(shellb, mbox(b, 'drum_notch', [((0.0050, 0.0320, 0.0060), (x, 0.0, DZ + z), (0, a, 0)) for (x, z, a) in ring_pts(DR + 0.0016, 24)
                                         if abs(((a + 180) % 360) - 180) > 32], bevel=0))
    # front cover: pressed steel plate with radial ribs, winding hub and key, rim screws
    b.lathe('front', [(0.0, DR - 0.0120), (0.0020, DR - 0.0130), (0.0026, DR - 0.0200), (0.0010, DR - 0.0240), (0.0010, 0.0300),
                      (0.0040, 0.0260), (0.0040, 0.0001)], loc=(0, DH - 0.0004, DZ), mat='metal', segs=48)
    mbox(b, 'spokes', [((0.0050, 0.0020, 0.0270), (x, DH + 0.0012, DZ + z), (0, a, 0)) for (x, z, a) in ring_pts(0.0440, 8, 22.5)],
         mat='metal', bevel=0.0008)
    b.lathe('hub', [(0.0, 0.0180), (0.0050, 0.0180), (0.0065, 0.0150), (0.0100, 0.0150), (0.0110, 0.0120)], loc=(0, DH + 0.0030, DZ),
            mat='metal', segs=10)
    b.box('key', (0.0380, 0.0050, 0.0080), (0, DH + 0.0160, DZ), rot=(0, 30, 0), mat='metal', bevel=0.0015)
    b.cyl('key_pin', 0.0030, 0.0080, (0, DH + 0.0140, DZ), mat='bare', segs=12)
    for (x, z, a) in ring_pts(DR - 0.0165, 8):
        b.screw('fs%d' % int(a), (x, DH + 0.0016, DZ + z), axis='Y', r=0.0024, height=0.0012, kind='hex')
    # rear cover with witness holes over the brass and the capacity mark
    rear = b.lathe('rear', [(0.0, 0.0001), (0.0, DR - 0.0240), (0.0016, DR - 0.0200), (0.0022, DR - 0.0130), (0.0040, DR - 0.0120)],
                   loc=(0, -DH - 0.0036, DZ), mat='metal', segs=48)
    b.cut(rear, mcyl(b, 'r_holes', [(0.0036, 0.0100, (x, -DH - 0.0020, DZ + z)) for (x, z, a) in ring_pts(0.0560, 10, 18)
                                    if abs(((a + 180) % 360) - 180) > 30], axis='Y', segs=12))
    mcyl(b, 'r_brass', [(0.0033, 0.0010, (x, -DH - 0.0026, DZ + z)) for (x, z, a) in ring_pts(0.0560, 10, 18)
                        if abs(((a + 180) % 360) - 180) > 30], axis='Y', mat='brass', segs=12)
    for (x, z, a) in ring_pts(DR - 0.0165, 8, 22.5):
        b.screw('rs%d' % int(a), (x, -DH - 0.0016, DZ + z), axis='-Y', r=0.0024, height=0.0012, kind='hex')
    b.text('t_20', '20', 0.0110, (0, -DH - 0.0037, DZ), side='rear')
    b.text('t_d', '12 GA', 0.0036, (0, -DH - 0.0037, DZ - 0.0220), side='rear')


# ============================================================================ stocks
FACE = dict(w=0.0448, h=0.0698, r=0.005, rt=0.0092)       # receiver end plate, centred on the stock origin


@part(id="autoshot_stock_fixed", name="SG-20 Fixed Polymer Stock", slot="stock", fits=["autoshot"], mods={},
      desc="Solid fixed polymer stock with a raised cheek rest, sling slot and a thick recoil pad.")
def autoshot_stock_fixed(b):
    body = b.loft('stock', [dict(FACE, y=0.0, z=0.0), dict(FACE, y=-0.0120, z=0.0),
                            S(-0.0450, 0.0370, 0.0540, 0.0130, -0.0030), S(-0.1100, 0.0350, 0.0640, 0.0130, -0.0130),
                            S(-0.1700, 0.0375, 0.0880, 0.0125, -0.0260), S(-0.2080, 0.0400, 0.1120, 0.0100, -0.0380),
                            S(-0.2120, 0.0400, 0.1120, 0.0100, -0.0380)], mat='secondary', bevel=0.0008, interp=3)
    # recessed side panels, sling slot, grip grooves under the wrist
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, fillet([(-0.1100, 0.0050), (-0.1980, 0.0050), (-0.1980, -0.0780, 0.008),
                                                    (-0.1700, -0.0600, 0.010), (-0.1100, -0.0300, 0.006)], 0.005), 0.0030,
                              loc=(sx * 0.0196, 0, 0), bevel=0))
    b.cut(body, mslot(b, 'sling', [(0.0240, 0.0064, 0.08, (0, -0.1880, -0.0520), (78, 0, 0))]))
    b.cut(body, mslot(b, 'wrist_gr', [(0.0500, 0.0026, 0.0030, (sx * 0.0180, -0.0700, -0.0180 - k * 0.0060), (-9, 0, 0))
                                      for sx in (1, -1) for k in range(3)], segs=4))
    # cheek rest
    b.loft('cheek', [S(-0.0600, 0.0200, 0.0040, 0.0020, 0.0200), S(-0.0780, 0.0300, 0.0130, 0.0060, 0.0215),
                     S(-0.1400, 0.0310, 0.0150, 0.0065, 0.0205), S(-0.1800, 0.0300, 0.0130, 0.0060, 0.0190),
                     S(-0.1960, 0.0220, 0.0050, 0.0025, 0.0165)], mat='rubber', bevel=0.0, segs=5, interp=2)
    # recoil pad on a steel spacer
    b.loft('spacer', [S(-0.2110, 0.0392, 0.1110, 0.0100, -0.0380), S(-0.2150, 0.0392, 0.1110, 0.0100, -0.0380)],
           mat='metal', bevel=0.0005, interp=0)
    padr = b.loft('pad', [S(-0.2145, 0.0400, 0.1122, 0.0100, -0.0380), S(-0.2240, 0.0400, 0.1130, 0.0110, -0.0380),
                          S(-0.2310, 0.0370, 0.1090, 0.0140, -0.0380), S(-0.2340, 0.0310, 0.1010, 0.0150, -0.0380)],
                  mat='rubber', bevel=0.0, segs=6, interp=2)
    b.cut(padr, mslot(b, 'pad_gr', [(0.0800, 0.0020, 0.0030, (sx * 0.0200, yy, -0.0380), (90, 0, 0))
                                    for sx in (1, -1) for yy in (-0.2195, -0.2245)], segs=3))
    # collar screws, QD cup
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('col_sc%d' % sx, (sx * 0.0222, -0.0065, -0.0150), axis=ax, r=0.0024, height=0.0011)
        b.screw('col_sd%d' % sx, (sx * 0.0222, -0.0065, 0.0130), axis=ax, r=0.0024, height=0.0011)
    b.cyl('qd', 0.0062, 0.0030, (-0.0180, -0.1880, -0.0080), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_in', 0.0030, 0.0036, (-0.0184, -0.1880, -0.0080), axis='X', mat='secondary', segs=12)
    b.text('t_st', 'SG-20', 0.0034, (0.0182, -0.1500, -0.0060), side='right')


@part(id="autoshot_stock_fold", name="SG-20 Folding Skeleton Stock", slot="stock", fits=["autoshot"],
      mods=dict(mobility=0.05, adsTime=-0.05, recoil=0.10, spread=0.05),
      desc="Side-folding steel skeleton stock on a hinge block, shown locked open: lighter and handier, kicks harder.")
def autoshot_stock_fold(b):
    b.loft('block', [dict(FACE, y=0.0, z=0.0), dict(FACE, y=-0.0080, z=0.0), S(-0.0160, 0.0420, 0.0620, 0.0080, 0.0),
                     S(-0.0260, 0.0340, 0.0540, 0.0100, 0.0)], mat='metal', bevel=0.0008, interp=2)
    # hinge on the left: three knuckles and a pin; latch button on the right
    mcyl(b, 'knuckles', [(0.0064, 0.0150, (-0.0190, -0.0280, z)) for z in (-0.0180, 0.0, 0.0180)], axis='Z', mat='metal',
         segs=18, bevel=0.0006)
    b.cyl('hinge_pin', 0.0030, 0.0580, (-0.0190, -0.0280, 0.0), axis='Z', mat='bare', segs=12)
    b.tube('btn_fence', 0.0066, 0.0050, 0.0028, (0.0210, -0.0150, 0.0100), axis='X', mat='metal', segs=20)
    b.cyl('btn', 0.0044, 0.0050, (0.0215, -0.0150, 0.0100), axis='X', mat='accent', segs=16, bevel=0.0006)
    b.screw('blk_sc', (0.0212, -0.0100, -0.0150), axis='X', r=0.0024, height=0.0011)
    # skeleton frame
    outer = [(-0.0220, 0.0240, 0.004), (-0.2120, 0.0240, 0.008), (-0.2200, 0.0160, 0.004), (-0.2200, -0.0860, 0.006),
             (-0.2100, -0.0940, 0.006), (-0.1880, -0.0940, 0.010), (-0.0220, -0.0240, 0.004)]
    fr = side(b, 'frame', outer, 0.0160, r=0.004, mat='primary', round=0.0045)
    b.cut(fr, b.profile('window', fillet([(-0.0520, 0.0100), (-0.2050, 0.0100), (-0.2050, -0.0770), (-0.1930, -0.0800),
                                          (-0.0520, -0.0220)], 0.008, 4), 0.06, bevel=0))
    b.cut(fr, mslot(b, 'fr_slots', [(0.0240, 0.0060, 0.06, (0, -0.0800 - i * 0.0370, 0.0170)) for i in range(4)]))
    # cheek pad, butt pad, sling loop
    b.loft('cheek', [S(-0.0700, 0.0180, 0.0040, 0.0020, 0.0245), S(-0.0850, 0.0240, 0.0110, 0.0050, 0.0265),
                     S(-0.1800, 0.0240, 0.0110, 0.0050, 0.0265), S(-0.1950, 0.0180, 0.0040, 0.0020, 0.0245)],
           mat='rubber', bevel=0.0, segs=5, interp=1)
    padr = b.loft('pad', [S(-0.2180, 0.0260, 0.1120, 0.0080, -0.0350), S(-0.2240, 0.0320, 0.1160, 0.0100, -0.0350),
                          S(-0.2300, 0.0320, 0.1160, 0.0120, -0.0350), S(-0.2340, 0.0260, 0.1080, 0.0130, -0.0350)],
                  mat='rubber', bevel=0.0, segs=6, interp=2)
    b.cut(padr, mslot(b, 'pad_gr', [(0.0800, 0.0020, 0.0030, (sx * 0.0160, -0.2270, -0.0350), (90, 0, 0)) for sx in (1, -1)], segs=3))
    b.tube('sling', 0.0090, 0.0064, 0.0040, (0, -0.1750, -0.0950), axis='X', mat='metal', segs=24)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('fr_sc%d' % sx, (sx * 0.0078, -0.0370, 0.0), axis=ax, r=0.0024, height=0.0011, kind='torx')
        b.screw('pad_sc%d' % sx, (sx * 0.0078, -0.2120, -0.0350), axis=ax, r=0.0022, height=0.0010, kind='torx')
