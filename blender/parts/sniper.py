"""Sniper platform (group `sniper`): .308-class bolt-action precision rifle in an aluminium chassis.

Receiver datum (origin = bore axis at the front face of the action / chassis):
    action     round receiver r 17 mm, y [-0.222, 0], bore r 10.8 mm, ejection port right y [-0.110, -0.042]
    top rail   base z = +0.0205, top z = +0.030 (same as the rifle platform), y [-0.222, 0]
    chassis    y [-0.250, 0], z [-0.034, -0.002] (rear tang z -0.013 for y < -0.222), width 46 mm
    magwell    inner y [-0.1238, -0.0382] (mag centre y = -0.081), x +-13.75 mm, feed lips z = -0.016, mouth z = -0.056
    grip       socket (0, -0.188, -0.034), flat underside y [-0.250, -0.183]
    stock      socket (0, -0.250, 0); stocks keep z < -0.012 for the first 95 mm so the bolt can travel back over them
    bolt       anim_bolt: body, lugs, handle (right, swept down), knob, shroud; props.boltTravel 0.095
"""
import math
import bmesh
from mathutils import Vector
from lib import part, _xf

# ============================================================================ helpers


def mbox(b, name, boxes, mat='metal', bevel=0.0004, node=None):
    """Many boxes in ONE mesh object (serrations, slot cutters). boxes = [(size, loc[, rot]), ...]."""
    bm = bmesh.new()
    for bx in boxes:
        size, loc = bx[0], bx[1]
        rot = bx[2] if len(bx) > 2 else (0, 0, 0)
        res = bmesh.ops.create_cube(bm, size=1.0)
        vs = res['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def mcyl(b, name, cyls, mat='metal', segs=12, bevel=0.0, node=None, axis_rot=(0, 90, 0)):
    """Many cylinders in one mesh (default along X). cyls = [(r, length, loc), ...]."""
    bm = bmesh.new()
    for r, ln, loc in cyls:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r, radius2=r, depth=ln)
        vs = res['verts']
        bmesh.ops.transform(bm, matrix=_xf(loc, axis_rot), verts=vs)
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


def zloft(b, name, sections, yc, mat='primary', bevel=0.0008, segs=6, interp=3):
    """Loft running up the Z axis (sections keyed by world z), centred at world y = yc.
    Each section: dict(z=, w= (X width), d= (Y depth), r=, ry=0 (y offset))."""
    secs = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('ry', 0.0)) for s in sections]
    return b.loft(name, secs, loc=(0, yc, 0), rot=(90, 0, 0), mat=mat, bevel=bevel, segs=segs, interp=interp)


def qd_cup(b, name, loc, sx):
    """Flush QD sling cup on a side face (sx = +1 right, -1 left)."""
    ax = 'X'
    b.cyl(name, 0.0062, 0.0030, loc, axis=ax, mat='metal', segs=20, bevel=0.0005)
    b.cyl(name + '_in', 0.0030, 0.0034, (loc[0] + sx * 0.0003, loc[1], loc[2]), axis=ax, mat='secondary', segs=12)


def knurl_ring(b, name, y, r, length, n=24, x=0.0, z=0.0, mat='metal', axis='Y'):
    """Ring of small boxes around an axis (knurled knob edge)."""
    bx = []
    for i in range(n):
        a = 2 * math.pi * i / n
        if axis == 'Y':
            bx.append(((0.0012, length, 0.0010), (x + r * math.sin(a), y, z + r * math.cos(a)), (0, math.degrees(a), 0)))
        else:  # X axis
            bx.append(((length, 0.0012, 0.0010), (x, y + r * math.sin(a), z + r * math.cos(a)), (-math.degrees(a), 0, 0)))
    return mbox(b, name, bx, mat=mat, bevel=0)


# .308-class cartridge, axis along +Y from the case head (0) to the bullet tip (0.0712)
CASE = [(0.0, 0.0060), (0.0013, 0.0060), (0.0014, 0.0051), (0.0028, 0.0051), (0.0034, 0.0059),
        (0.0397, 0.0057), (0.0433, 0.00435), (0.0513, 0.00435)]
BULLET = [(0.0505, 0.0039), (0.0580, 0.0039), (0.0650, 0.0027), (0.0695, 0.0012), (0.0712, 0.0003)]
RND_LEN = 0.0712


def cartridge(b, i, base, segs=12):
    node = 'round_%d' % i
    b.lathe('case%d' % i, CASE, loc=base, mat='brass', segs=segs, node=node)
    b.lathe('bul%d' % i, BULLET, loc=base, mat='copper', segs=segs, node=node)


# ============================================================================ receiver / chassis
CH_W = 0.046       # chassis width
CH_BOT = -0.034    # chassis underside
MAG_Y = -0.081     # magazine centre
MAG_Z = -0.016     # feed lips
MW_IN_W, MW_IN_D = 0.0275, 0.0856
OPT_Y = -0.130


@part(id="sniper_receiver", name="Corvane CR-7 Heron", slot="receiver",
      base=dict(damage=95, fireRate=55, recoil=3.0, spread=2.5, adsTime=0.38, mobility=0.88, range=300,
                velocity=850, loudness=1.35, modes=["semi"], caliber="7.62x51",
                **{"class": "sniper"}, action="bolt", cycleTime=1.0, pellets=1, feed="mag", adsSpread=0.01),
      props=dict(platform="SNIPER", boltTravel=0.095),
      desc="Round bolt action bedded in a machined aluminium chassis with a 20 MOA top rail, AICS-pattern magwell "
           "and a folding-stock interface.")
def sniper_receiver(b):
    # ================================================================ action (round receiver)
    act = b.lathe('action', [(-0.2220, 0.0148), (-0.2205, 0.0168), (-0.2190, 0.0170), (-0.0070, 0.0170),
                             (-0.0060, 0.0176), (-0.0008, 0.0176), (0.0, 0.0168)], mat='metal', segs=40)
    b.cut(act, b.cyl('act_bore', 0.0108, 0.200, (0, -0.1300, 0), segs=28))
    # ejection port (right) with a machined surround, bolt-handle notch
    b.cut(act, b.profile('port_cut', rrect(-0.1100, -0.0420, -0.0010, 0.0135, 0.0035), 0.022, loc=(0.0150, 0, 0)))
    b.cut(act, b.profile('handle_notch', rrect(-0.2060, -0.1860, -0.0070, 0.0070, 0.0025), 0.022, loc=(0.0150, 0, 0)))
    # 20 MOA scope base riser + top rail
    b.loft('rail_base', [dict(y=-0.2215, w=0.0150, h=0.0060, z=0.0175, r=0.0015),
                         dict(y=-0.2190, w=0.0190, h=0.0090, z=0.0160, r=0.0020),
                         dict(y=-0.0030, w=0.0190, h=0.0090, z=0.0160, r=0.0020),
                         dict(y=-0.0005, w=0.0160, h=0.0070, z=0.0170, r=0.0015)], mat='metal', bevel=0.0005, interp=1)
    b.rail('top_rail', 0.222, (0, -0.222, 0.0205))
    for k, yy in enumerate((-0.201, -0.131, -0.061, -0.011)):
        b.screw('rail_sc%d' % k, (0, yy, 0.0260), axis='Z', r=0.0019, height=0.0008, kind='torx', mat='bare')
    b.text('t_moa', '20 MOA', 0.0020, (0.0081, -0.1700, 0.0233), side='right')
    b.text('t_moa_l', '20 MOA', 0.0020, (-0.0081, -0.1700, 0.0233), side='left')
    # bolt release (left rear of the action)
    side(b, 'bolt_rel', [(-0.2140, 0.0020), (-0.1960, 0.0035, 0.002), (-0.1955, -0.0035, 0.002), (-0.2140, -0.0040)],
         0.0030, r=0.001, x=-0.0172, mat='bare', round=0.0008, n=2)
    b.screw('bolt_rel_pin', (-0.0185, -0.2110, 0.0), axis='-X', r=0.0018, height=0.0008, kind='slot', mat='metal')

    # ================================================================ chassis
    ch = side(b, 'chassis', [(0.0000, 0.0060, 0.0015), (0.0000, -0.0300, 0.0030), (-0.0060, CH_BOT, 0.0030),
                             (-0.2500, CH_BOT, 0.0030), (-0.2500, -0.0130, 0.0020), (-0.2240, -0.0130, 0.0020),
                             (-0.2200, -0.0020, 0.0015), (-0.0560, -0.0020, 0.0060), (-0.0400, 0.0060, 0.0040)],
              CH_W, r=0.002, mat='primary', round=0.0035)
    # bolt-handle relief (right rear), lightening pockets, magwell opening
    b.cut(ch, b.profile('relief', rrect(-0.2650, -0.1780, -0.0200, 0.0150, 0.0040), 0.030, loc=(0.0250, 0, 0)))
    for sx in (1, -1):
        b.cut(ch, b.profile('pk_f%d' % sx, rrect(-0.0340, -0.0080, -0.0280, 0.0004, 0.0030), 0.010,
                            loc=(sx * (CH_W / 2 + 0.0030), 0, 0)))
        b.cut(ch, b.profile('pk_p%d' % sx, rrect(-0.1220, -0.0480, -0.0285, -0.0080, 0.0030), 0.010,
                            loc=(sx * (CH_W / 2 + 0.0030), 0, 0)))
    b.cut(ch, b.profile('pk_m', rrect(-0.1720, -0.1330, -0.0285, -0.0090, 0.0030), 0.010,
                        loc=(-(CH_W / 2 + 0.0030), 0, 0)))
    b.cut(ch, b.profile('pk_r', rrect(-0.2440, -0.1950, -0.0290, -0.0170, 0.0030), 0.010,
                        loc=(-(CH_W / 2 + 0.0030), 0, 0)))
    b.cut(ch, mslot(b, 'pk_f_sl', [(0.016, 0.0050, 0.06, (0, -0.0210, -0.0130), (0, 0, 0))]))
    b.cut(ch, b.box('mw_cut1', (MW_IN_W, MW_IN_D, 0.060), (0, MAG_Y, -0.0400)))
    # ribs along the chassis top edge where the action beds
    for sx in (1, -1):
        b.loft('bed_rail%d' % sx, [dict(y=-0.2190, w=0.0040, h=0.0030, x=sx * 0.0195, z=-0.0010, r=0.0012),
                                   dict(y=-0.0030, w=0.0040, h=0.0030, x=sx * 0.0195, z=-0.0010, r=0.0012)],
               mat='primary', bevel=0.0004, interp=0)
    # flared magwell housing
    mw = zloft(b, 'magwell', [dict(z=-0.0565, w=0.0420, d=0.1000, r=0.0045),
                              dict(z=-0.0530, w=0.0400, d=0.0975, r=0.0040),
                              dict(z=-0.0460, w=0.0385, d=0.0960, r=0.0035),
                              dict(z=-0.0300, w=0.0385, d=0.0960, r=0.0035)], yc=MAG_Y, bevel=0.0008)
    b.cut(mw, b.box('mw_cut2', (MW_IN_W, MW_IN_D, 0.060), (0, MAG_Y, -0.0400)))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0620, w=0.0350, d=0.0940, r=0.004),
                                     dict(z=-0.0560, w=0.0320, d=0.0910, r=0.003),
                                     dict(z=-0.0490, w=MW_IN_W, d=MW_IN_D, r=0.001)], yc=MAG_Y, bevel=0, interp=1))
    for sx in (1, -1):
        b.cut(mw, b.profile('mw_pk%d' % sx, rrect(-0.1180, -0.0440, -0.0505, -0.0360, 0.0030), 0.012,
                            loc=(sx * 0.0222, 0, 0)))
    # trigger guard, trigger, trigger housing, magazine release paddle
    side(b, 'guard', [(-0.1280, -0.0480, 0.001), (-0.1280, -0.0625, 0.003), (-0.1650, -0.0625, 0.008),
                      (-0.1810, -0.0540, 0.006), (-0.1810, -0.0330, 0.0), (-0.1760, -0.0330, 0.0),
                      (-0.1760, -0.0495, 0.003), (-0.1665, -0.0575, 0.005), (-0.1385, -0.0575, 0.002),
                      (-0.1385, -0.0480, 0.001)], 0.0130, mat='primary', round=0.0030, bevel=0.0006)
    b.loft('trig_house', [dict(y=-0.1690, w=0.0150, h=0.0060, z=CH_BOT - 0.0020, r=0.0020),
                          dict(y=-0.1440, w=0.0150, h=0.0060, z=CH_BOT - 0.0020, r=0.0020)], mat='metal',
           bevel=0.0004, interp=0)
    side(b, 'trigger', [(-0.1535, -0.0365), (-0.1550, -0.0420), (-0.1560, -0.0480), (-0.1552, -0.0520),
                        (-0.1532, -0.0540, 0.0008), (-0.1575, -0.0548, 0.0008), (-0.1602, -0.0515),
                        (-0.1610, -0.0455), (-0.1605, -0.0400), (-0.1598, -0.0365)],
         0.0060, r=0.0012, mat='bare', round=0.0012, n=2)
    side(b, 'mag_paddle', [(-0.1390, -0.0360), (-0.1450, -0.0360), (-0.1440, -0.0470, 0.002), (-0.1398, -0.0485, 0.002)],
         0.0110, r=0.001, mat='metal', round=0.0015, n=2)
    # side safety (right, ahead of the bolt relief)
    b.cyl('safety_boss', 0.0045, 0.0016, (CH_W / 2 + 0.0004, -0.1690, -0.0110), axis='X', mat='metal', segs=20)
    side(b, 'safety', [(-0.1700, -0.0080), (-0.1600, -0.0060, 0.002), (-0.1590, -0.0100, 0.002), (-0.1700, -0.0140)],
         0.0022, r=0.001, x=CH_W / 2 + 0.0018, mat='metal', round=0.0007, n=2)
    b.cyl('safe_dot', 0.0011, 0.0006, (CH_W / 2 + 0.0002, -0.1640, -0.0170), axis='X', mat='accent', segs=10, bevel=0)
    b.text('t_s', 'S', 0.0020, (CH_W / 2 + 0.0001, -0.1600, -0.0170), side='right')
    b.text('t_f', 'F', 0.0020, (CH_W / 2 + 0.0001, -0.1745, -0.0170), side='right')
    # action screws on the underside, pins, QD cups, markings
    for yy in (-0.0140, -0.2150):
        b.screw('act_sc%d' % int(-yy * 1e4), (0, yy, CH_BOT), axis='-Z', r=0.0034, height=0.0012, kind='hex', mat='metal')
    mcyl(b, 'pins', [(0.0022, CH_W + 0.0012, (0, -0.1520, -0.0240)), (0.0022, CH_W + 0.0012, (0, -0.1220, -0.0240))],
         mat='bare', segs=12)
    qd_cup(b, 'qd_f', (-(CH_W / 2 + 0.0010), -0.0190, -0.0185), -1)
    qd_cup(b, 'qd_r', (-(CH_W / 2 + 0.0010), -0.2340, -0.0235), -1)
    b.screw('rear_sc', (CH_W / 2, -0.2440, -0.0270), axis='X', r=0.0024, height=0.0010, kind='hex')
    PKX = CH_W / 2 + 0.0030 - 0.0050 + 0.0001     # pocket floor
    b.text('t_model', 'CORVANE CR-7', 0.0034, (-PKX, -0.0850, -0.0182), side='left')
    b.text('t_name', 'HERON  PRECISION', 0.0030, (PKX, -0.0850, -0.0182), side='right')
    b.text('t_cal', '7.62x51', 0.0024, (0.0222 + 0.0002, -0.0810, -0.0430), side='right')
    b.text('t_serial', 'CV-20817', 0.0022, (-0.0222 - 0.0002, -0.0810, -0.0430), side='left')

    # ================================================================ bolt (animated)
    BN = 'anim_bolt'
    bolt = b.cyl('bolt_body', 0.0100, 0.1870, (0, -0.1285, 0), mat='bare', segs=28, bevel=0.0004, node=BN)
    fl = []
    for a in (35, 90, 145):
        fl.append((0.060, 0.0040, 0.0030, (0.0100 * math.sin(math.radians(a)), -0.0780,
                                          0.0100 * math.cos(math.radians(a))), (0, a - 90, 0)))
    b.cut(bolt, mslot(b, 'bolt_fl', fl, segs=5))
    b.cyl('bolt_head', 0.0092, 0.012, (0, -0.0410, 0), mat='bare', segs=24, node=BN)
    mbox(b, 'lugs', [((0.0070, 0.0100, 0.0050), (0, -0.0420, 0.0095)), ((0.0070, 0.0100, 0.0050), (0, -0.0420, -0.0095))],
         mat='bare', bevel=0.0004, node=BN)
    b.box('extractor', (0.0020, 0.0140, 0.0040), (0.0094, -0.0420, 0.0030), mat='metal', bevel=0.0003, node=BN)
    b.cyl('handle_root', 0.0115, 0.0160, (0, -0.1960, 0), mat='bare', segs=28, bevel=0.0005, node=BN)
    d = Vector((0.8013, -0.1703, -0.5736))
    p0 = Vector((0.0090, -0.1960, 0.0))
    HR = (0, 35, -12)
    b.cyl('handle', 0.0042, 0.044, tuple(p0 + d * 0.022), axis='X', rot=HR, mat='bare', segs=16, node=BN, r2=0.0036)
    kp = [(0.0, 0.0040), (0.0020, 0.0060), (0.0050, 0.0082)]
    s = 0.0060
    while s < 0.0190:
        kp += [(s, 0.0090), (s + 0.0010, 0.0094), (s + 0.0020, 0.0094), (s + 0.0030, 0.0090)]
        s += 0.0032
    kp += [(0.0205, 0.0090), (0.0225, 0.0080), (0.0240, 0.0055), (0.0246, 0.0001)]
    b.lathe('knob', kp, loc=tuple(p0 + d * 0.040), axis='X', rot=HR, mat='metal', segs=24, node=BN)
    b.lathe('shroud', [(-0.0300, 0.0050), (-0.0292, 0.0082), (-0.0250, 0.0102), (-0.0060, 0.0118),
                       (-0.0010, 0.0121), (0.0, 0.0115)], loc=(0, -0.2220, 0.0005), mat='metal', segs=32, node=BN)
    b.cyl('cock_ind', 0.0026, 0.0030, (0, -0.2525, 0.0005), mat='accent', segs=14, node=BN)
    mbox(b, 'shroud_gr', [((0.0010, 0.0140, 0.0016), (0.0118 * math.sin(math.radians(a)), -0.2360,
                                                      0.0005 + 0.0118 * math.cos(math.radians(a))), (0, a, 0))
                          for a in (-60, -30, 30, 60)], mat='metal', bevel=0, node=BN)

    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['sniper'], default='sniper_barrel_24')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['sniper'], default='sniper_fe_mlok')
    b.socket('stock', (0, -0.250, 0), slot='stock', tags=['sniper'], default='sniper_stock_fold')
    b.socket('grip', (0, -0.188, CH_BOT), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['sniper'], default='sniper_mag_10')
    b.socket('optic', (0, OPT_Y, 0.030), slot='optic', tags=['pic'], default='opt_scope_8x')
    b.fx('eject', (0.0170, -0.0760, 0.0060))
    b.fx('sight', (0, OPT_Y, 0.030))
    b.fx('hand_r', (0, -0.2234, -0.0728), rot=(-18.4, 0, 0))


# ============================================================================ barrels
def sn_barrel(b, L, r0, r1, flute=None, muzzle_default='mz_brake'):
    """Breech at y=0. r0 = shank radius after the taper start, r1 = muzzle radius. flute = (y0, y1, r_flat)."""
    pts = [(0.0, 0.0150), (0.0010, 0.0175), (0.0090, 0.0175), (0.0100, 0.0160), (0.0400, 0.0160)]
    if flute:
        y0, y1, rf = flute
        pts += [(0.0900, r0), (y0 - 0.020, rf), (y1 + 0.015, rf), (L - 0.050, r1)]
    else:
        pts += [(0.0900, r0), (L * 0.55, (r0 + r1) / 2 + 0.0004), (L - 0.050, r1)]
    pts += [(L - 0.0170, r1), (L - 0.0160, r1 - 0.0010), (L - 0.0155, 0.0094), (L - 0.0145, 0.0090)]
    y = L - 0.0140
    while y < L - 0.0020:
        pts += [(y, 0.0085), (y + 0.0005, 0.0090)]
        y += 0.0012
    pts += [(L - 0.0012, 0.0090), (L - 0.0004, 0.0087), (L, 0.0080)]
    bar = b.lathe('barrel', pts, mat='metal', segs=36)
    if flute:
        y0, y1, rf = flute
        fl = []
        for k in range(6):
            a = k * 60 + 30
            fl.append((y1 - y0, 0.0064, 0.0052, (rf * math.sin(math.radians(a)), (y0 + y1) / 2,
                                                 rf * math.cos(math.radians(a))), (0, a - 90, 0)))
        b.cut(bar, mslot(b, 'flutes', fl, segs=5))
    b.cut(bar, b.cyl('bore', 0.0039, 0.03, (0, L - 0.010, 0), segs=16))
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=muzzle_default)
    b.fx('muzzle', (0, L, 0))


@part(id="sniper_barrel_20", name="20\" Sporter Barrel", slot="barrel", fits=["sniper"],
      mods=dict(range=-0.10, velocity=-0.05, mobility=0.06, adsTime=-0.05, recoil=0.05, loudness=0.05),
      desc="508 mm medium sporter contour. Handy and suppressor-friendly, gives up some velocity.")
def sniper_barrel_20(b):
    sn_barrel(b, 0.508, 0.0148, 0.0105, muzzle_default='mz_supp_long')


@part(id="sniper_barrel_24", name="24\" Fluted Barrel", slot="barrel", fits=["sniper"], mods={},
      desc="610 mm medium-heavy barrel with six straight flutes. The balanced default.")
def sniper_barrel_24(b):
    sn_barrel(b, 0.610, 0.0152, 0.0115, flute=(0.150, 0.510, 0.0135), muzzle_default='mz_brake')


@part(id="sniper_barrel_26_heavy", name="26\" Heavy Barrel", slot="barrel", fits=["sniper"],
      mods=dict(range=0.15, velocity=0.04, spread=-0.12, recoil=-0.08, mobility=-0.09, adsTime=0.08),
      desc="660 mm bull-contour barrel. Most velocity and the steadiest string of shots, but heavy.")
def sniper_barrel_26_heavy(b):
    sn_barrel(b, 0.660, 0.0160, 0.0140, muzzle_default='mz_brake')


# ============================================================================ forends
FE_TOP = 0.0205


def forend(b, L, HW, BOT, kind):
    """Chassis forend tube. Rear face at y=0 (bore axis), hollow (bore r 19 mm), top surface at FE_TOP."""
    ZC, H = (FE_TOP + BOT) / 2, FE_TOP - BOT
    rt, rb = 0.0085, 0.0110
    collar = dict(w=2 * HW + 0.0020, h=H + 0.0016, z=ZC - 0.0008, rt=rt + 0.0010, rb=rb + 0.0010)
    main = dict(w=2 * HW, h=H, z=ZC, rt=rt, rb=rb)
    body = b.loft('fe', [dict(collar, y=0.0005, w=2 * HW, h=H), dict(collar, y=0.0030), dict(collar, y=0.0320),
                         dict(main, y=0.0360), dict(main, y=L - 0.0110),
                         dict(main, y=L - 0.0035, w=2 * HW - 0.0016, h=H - 0.0010, z=ZC + 0.0005),
                         dict(main, y=L, w=2 * HW - 0.0050, h=H - 0.0040, z=ZC + 0.0020)], bevel=0.0008)
    b.cut(body, b.cyl('fe_bore', 0.0190, L + 0.02, (0, L / 2, 0), segs=36))
    ZS = ZC - 0.0010                      # side slot / socket height
    ys = []
    y = 0.050
    while y + 0.016 < L - 0.014:
        ys.append(y)
        y += 0.040
    mid_i = len(ys) // 2
    slots = []
    if kind == 'arca':
        # skeleton windows (both sides) except at the M-LOK station mid-length, M-LOK slot there
        for i, yc in enumerate(ys):
            if i == mid_i:
                slots += [(0.032, 0.0070, 0.016, (HW, yc, ZS)), (0.032, 0.0070, 0.016, (-HW, yc, ZS))]
            else:
                slots += [(0.0360, 0.0220, 0.060, (0, yc, ZS + 0.0012))]
            if i + 1 < len(ys):
                slots += [(0.010, 0.0040, 0.008, (HW - 0.0030, yc + 0.020, FE_TOP - 0.0030), (0, -45, 0)),
                          (0.010, 0.0040, 0.008, (-HW + 0.0030, yc + 0.020, FE_TOP - 0.0030), (0, -135, 0))]
    else:
        for i, yc in enumerate(ys):
            slots += [(0.032, 0.0070, 0.016, (HW, yc, ZS)), (0.032, 0.0070, 0.016, (-HW, yc, ZS)),
                      (0.032, 0.0070, 0.016, (0, yc, BOT), (0, 90, 0))]
            if kind == 'mlok' and yc > 0.090:
                slots += [(0.032, 0.0070, 0.010, (0, yc, FE_TOP), (0, 90, 0))]
            if i + 1 < len(ys):
                yv = yc + 0.020
                slots += [(0.016, 0.0052, 0.010, (HW - 0.0035, yv, BOT + 0.0045), (0, 45, 0)),
                          (0.016, 0.0052, 0.010, (-HW + 0.0035, yv, BOT + 0.0045), (0, 135, 0))]
                if kind == 'rail':
                    slots += [(0.012, 0.0042, 0.008, (HW - 0.0030, yv, FE_TOP - 0.0030), (0, -45, 0)),
                              (0.012, 0.0042, 0.008, (-HW + 0.0030, yv, FE_TOP - 0.0030), (0, -135, 0))]
    b.cut(body, mslot(b, 'fe_slots', slots))
    # rear clamp: two cap screws per side, index lug
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0090, 0.0240):
            b.screw('fe_sc%d_%d' % (sx, int(yy * 1e4)), (sx * (HW + 0.0010), yy, ZC - 0.0040), axis=ax, r=0.0024,
                    height=0.0012)
    qd_cup(b, 'fe_qd', (-(HW + 0.0012), 0.0170, ZC + 0.0080), -1)
    qd_cup(b, 'fe_qd_f', (-(HW + 0.0000), L - 0.0220, ZC), -1)
    BF = BOT
    if kind == 'arca':
        # arca-swiss dovetail rail under the full length, with M-LOK slots and end stops
        AY0, AY1 = 0.006, L - 0.006
        sec_t = dict(w=0.0320, h=0.0050, z=BOT - 0.0015, r=0.0010)
        sec_b = dict(w=0.0380, h=0.0045, z=BOT - 0.00575, rt=0.0005, rb=0.0012)
        a1 = b.loft('arca_t', [dict(sec_t, y=AY0), dict(sec_t, y=AY1)], mat='metal', bevel=0.0004, interp=0)
        a2 = b.loft('arca_b', [dict(sec_b, y=AY0 + 0.001), dict(sec_b, y=AY1 - 0.001)], mat='metal', bevel=0.0006,
                    interp=0)
        BF = BOT - 0.0080
        aslots = [(0.032, 0.0070, 0.020, (0, yc, BF), (0, 90, 0)) for yc in ys]
        b.cut(a2, mslot(b, 'arca_sl', aslots))
        b.cut(a1, mslot(b, 'arca_sl2', aslots))
        for yy in (AY0 + 0.004, AY1 - 0.004):
            b.screw('arca_stop%d' % int(yy * 1e4), (0, yy, BF), axis='-Z', r=0.0030, height=0.0014, kind='hex',
                    mat='bare')
        b.text('t_arca', 'ARCA', 0.0024, (0.0191, 0.035, BOT - 0.00575), side='right')
    # top rail
    if kind == 'mlok':
        b.rail('fe_rail', 0.080, (0, 0.002, FE_TOP))
    else:
        b.rail('fe_rail', L - 0.004, (0, 0.002, FE_TOP))
        b.socket('optic_front', (0, round(L - 0.050, 4), FE_TOP + 0.0095), slot='optic', tags=['pic'])
    # front end cap ring
    b.tube('fe_cap', 0.0205, 0.0172, 0.0040, (0, L - 0.0015, 0), mat='metal', segs=36)
    mid = round(ys[mid_i], 4)
    yb = round(ys[min(len(ys) - 1, mid_i + 1)], 4)
    b.socket('rail_bottom', (0, yb, BF), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0), default='rail_long>acc_bipod')
    b.socket('rail_left', (-HW, mid, ZS), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, ZS), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, round(ys[0] + 0.030, 4), BF))
    return body


@part(id="sniper_fe_mlok", name="13\" Slim M-LOK Forend", slot="handguard", fits=["sniper"], mods={},
      desc="330 mm slim free-float tube, M-LOK on five faces, short top rail to extend the action rail.")
def sniper_fe_mlok(b):
    forend(b, 0.330, 0.0215, -0.0250, 'mlok')
    b.text('t_fe', 'CORVANE', 0.0030, (0.0216, 0.250, 0.0090), side='right')


@part(id="sniper_fe_rail", name="15\" Full-Rail Forend", slot="handguard", fits=["sniper"],
      mods=dict(recoil=-0.04, spread=-0.04, mobility=-0.05, adsTime=0.04),
      desc="380 mm forend with a full-length top rail for clip-on optics. Stiffer and steadier, heavier.")
def sniper_fe_rail(b):
    forend(b, 0.380, 0.0240, -0.0270, 'rail')


@part(id="sniper_fe_arca", name="12\" Skeleton Arca Forend", slot="handguard", fits=["sniper"],
      mods=dict(spread=-0.05, mobility=0.02, adsTime=-0.02, recoil=0.05),
      desc="300 mm skeletonised forend on a full-length arca-swiss rail for tripods and barricades. "
           "Light, but less mass to soak recoil.")
def sniper_fe_arca(b):
    forend(b, 0.300, 0.0230, -0.0260, 'arca')


# ============================================================================ stocks
def stock_pad(b, y0, z_top, z_bot, w, depth=0.0170, grooves=True):
    """Rubber butt pad whose front face is at y0 (local), toe rounded."""
    pad = side(b, 'pad', [(y0, z_top), (y0 - depth + 0.0010, z_top + 0.0010, 0.006), (y0 - depth, z_bot + 0.0050, 0.006),
                          (y0 - depth + 0.0040, z_bot - 0.0010, 0.004), (y0, z_bot)], w, r=0.003, mat='rubber',
               round=min(0.0060, w * 0.45))
    if grooves:
        n = int((z_top - z_bot - 0.016) / 0.011)
        b.cut(pad, mbox(b, 'pad_gr', [((w + 0.01, 0.0030, 0.0018), (0, y0 - depth, z_top - 0.010 - i * 0.011))
                                      for i in range(n)]))
    return pad


def stock_adapter(b, hinge):
    """Interface block matching the chassis rear face (z -0.034..-0.013, 46 mm wide)."""
    blk = b.loft('adapter', [dict(y=-0.0005, w=0.0440, h=0.0200, z=-0.0235, r=0.0040),
                             dict(y=-0.0040, w=0.0460, h=0.0210, z=-0.0235, r=0.0045),
                             dict(y=-0.0300, w=0.0460, h=0.0210, z=-0.0235, r=0.0045),
                             dict(y=-0.0380, w=0.0380, h=0.0200, z=-0.0235, r=0.0040)], mat='primary', bevel=0.0008,
                 interp=1)
    if hinge:
        b.cut(blk, b.box('hinge_split', (0.050, 0.0012, 0.030), (0, -0.0160, -0.0235), bevel=0))
        b.cyl('hinge_barrel', 0.0052, 0.0230, (-0.0232, -0.0160, -0.0235), axis='Z', mat='metal', segs=20)
        b.cyl('hinge_ring', 0.0055, 0.0016, (-0.0232, -0.0160, -0.0235), axis='Z', mat='bare', segs=20)
        b.screw('hinge_pin', (-0.0232, -0.0160, -0.0120), axis='Z', r=0.0034, height=0.0010, kind='slot', mat='bare')
        b.cyl('fold_btn_boss', 0.0062, 0.0014, (0.0235, -0.0080, -0.0235), axis='X', mat='metal', segs=20)
        b.cyl('fold_btn', 0.0045, 0.0030, (0.0250, -0.0080, -0.0235), axis='X', mat='bare', segs=18)
    else:
        for sx, ax in ((1, 'X'), (-1, '-X')):
            b.screw('ad_sc%d' % sx, (sx * 0.0230, -0.0190, -0.0235), axis=ax, r=0.0026, height=0.0010, kind='hex')
    return blk


@part(id="sniper_stock_fold", name="Folding Precision Stock", slot="stock", fits=["sniper"], mods={},
      desc="Side-folding skeleton stock with a tool-less adjustable cheek riser and height-adjustable butt plate.")
def sniper_stock_fold(b):
    stock_adapter(b, hinge=True)
    frame = side(b, 'frame', [(-0.0340, -0.0130, 0.002), (-0.2360, -0.0130, 0.004), (-0.2360, -0.1040, 0.004),
                              (-0.2140, -0.1040, 0.006), (-0.0360, -0.0345, 0.004)], 0.0300, r=0.003,
                 mat='secondary', round=0.0060)
    b.cut(frame, b.profile('win', fillet([(-0.0600, -0.0225), (-0.2220, -0.0225), (-0.2220, -0.0890)], 0.006), 0.06))
    b.cut(frame, mslot(b, 'top_sl', [(0.026, 0.0040, 0.06, (0, -0.075 - i * 0.034, -0.0178)) for i in range(4)]))
    # butt plate with height-adjust slots + rubber pad
    bp = side(b, 'butt_plate', [(-0.2320, 0.0400, 0.004), (-0.2470, 0.0400, 0.003), (-0.2470, -0.1120, 0.003),
                                (-0.2320, -0.1120, 0.004)], 0.0400, r=0.003, mat='primary', round=0.0060)
    b.cut(bp, mslot(b, 'bp_sl', [(0.050, 0.0050, 0.006, (sx * 0.0200, -0.2395, -0.0350), (90, 0, 0)) for sx in (1, -1)]))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('bp_sc%d' % sx, (sx * 0.0180, -0.2395, -0.0180), axis=ax, r=0.0028, height=0.0012, kind='hex', mat='bare')
    stock_pad(b, -0.2470, 0.0395, -0.1110, 0.0420)
    # cheek riser on two posts with a knurled lock knob
    b.loft('riser', [dict(y=-0.0980, w=0.0220, h=0.0080, z=0.0220, r=0.0035),
                     dict(y=-0.1120, w=0.0340, h=0.0160, z=0.0240, rt=0.0075, rb=0.0035),
                     dict(y=-0.2120, w=0.0360, h=0.0170, z=0.0245, rt=0.0080, rb=0.0035),
                     dict(y=-0.2260, w=0.0320, h=0.0150, z=0.0245, rt=0.0065, rb=0.0035)], mat='secondary',
           bevel=0.0008)
    for py in (-0.1250, -0.2000):
        b.lathe('post%d' % int(-py * 1000), [(0, 0.0040), (0.0300, 0.0040)], loc=(0, py, -0.0140), axis='Z',
                mat='bare', segs=16)
        b.tube('post_col%d' % int(-py * 1000), 0.0060, 0.0039, 0.0040, (0, py, -0.0110), axis='Z', mat='metal', segs=20)
    b.cyl('riser_knob', 0.0070, 0.0060, (-0.0180, -0.1620, -0.0180), axis='X', mat='metal', segs=24, bevel=0.0005)
    knurl_ring(b, 'riser_knurl', -0.1620, 0.0070, 0.0050, n=20, x=-0.0180, z=-0.0180, axis='X')
    b.cyl('riser_knob_l', 0.0035, 0.0040, (-0.0225, -0.1620, -0.0180), axis='X', mat='bare', segs=16)
    # QD cups, bag-rider pad, markings
    qd_cup(b, 'qd_b', (-0.0205, -0.2395, 0.0200), -1)
    qd_cup(b, 'qd_b2', (0.0205, -0.2395, 0.0200), 1)
    b.loft('bag_pad', [dict(y=-0.2340, w=0.0260, h=0.0050, z=-0.1060, r=0.0020),
                       dict(y=-0.2100, w=0.0240, h=0.0040, z=-0.1010, r=0.0018)], mat='rubber', bevel=0.0004, interp=0)


@part(id="sniper_stock_skeleton", name="Fixed Skeleton Stock", slot="stock", fits=["sniper"],
      mods=dict(recoil=-0.06, spread=-0.04, mobility=-0.03, adsTime=0.03),
      desc="Fixed machined skeleton stock with an integral raised comb. Rigid, no fold.")
def sniper_stock_skeleton(b):
    stock_adapter(b, hinge=False)
    body = side(b, 'stock', [(-0.0200, -0.0130, 0.002), (-0.1000, -0.0130, 0.010), (-0.1200, 0.0260, 0.012),
                             (-0.2280, 0.0320, 0.006), (-0.2380, 0.0340, 0.003), (-0.2380, -0.1040, 0.003),
                             (-0.2220, -0.1080, 0.008), (-0.1500, -0.0840, 0.025), (-0.0700, -0.0500, 0.020),
                             (-0.0200, -0.0345, 0.004)], 0.0380, r=0.003, mat='primary', round=0.0080, n=4)
    b.cut(body, b.profile('win_r', fillet([(-0.1300, 0.0130, 0.008), (-0.2240, 0.0185, 0.006), (-0.2240, -0.0880, 0.006),
                                           (-0.1720, -0.0720, 0.010)], 0.006), 0.06))
    b.cut(body, b.profile('win_f', fillet([(-0.0600, -0.0220, 0.004), (-0.1060, -0.0220, 0.005), (-0.1060, -0.0520, 0.005)],
                                          0.004), 0.06))
    for sx in (1, -1):
        b.cut(body, b.profile('rib%d' % sx, rrect(-0.2300, -0.1320, 0.0225, 0.0265, 0.0015), 0.006,
                              loc=(sx * 0.0195, 0, 0)))
    side(b, 'spacer', [(-0.2380, 0.0340), (-0.2440, 0.0340), (-0.2440, -0.1040), (-0.2380, -0.1040)], 0.0370,
         r=0.002, mat='metal', round=0.0040)
    stock_pad(b, -0.2440, 0.0335, -0.1035, 0.0400)
    b.loft('bag_rider', [dict(y=-0.2300, w=0.0220, h=0.0080, z=-0.1070, r=0.0025),
                         dict(y=-0.1800, w=0.0200, h=0.0070, z=-0.0920, r=0.0025)], mat='secondary', bevel=0.0005,
           interp=0)
    mcyl(b, 'qd', [(0.0062, 0.0396, (0, -0.2300, 0.0050))], mat='metal', segs=20)
    mcyl(b, 'qd_in', [(0.0030, 0.0402, (0, -0.2300, 0.0050))], mat='secondary', segs=10)
    b.text('t_st', 'CORVANE', 0.0026, (0.0191, -0.1760, 0.0245), side='right')


@part(id="sniper_stock_thumbhole", name="Thumbhole Polymer Stock", slot="stock", fits=["sniper"],
      mods=dict(recoil=-0.10, spread=-0.06, adsTime=0.06, mobility=-0.06),
      desc="Full polymer thumbhole-style stock with a high comb and a forward toe. Soaks recoil, heavy.")
def sniper_stock_thumbhole(b):
    stock_adapter(b, hinge=False)
    body = side(b, 'stock', [(-0.0200, -0.0130, 0.002), (-0.0980, -0.0130, 0.010), (-0.1200, 0.0270, 0.014),
                             (-0.2300, 0.0330, 0.006), (-0.2400, 0.0360, 0.003), (-0.2400, -0.1080, 0.004),
                             (-0.2220, -0.1140, 0.008), (-0.1200, -0.1100, 0.020), (-0.0500, -0.1140, 0.010),
                             (-0.0300, -0.1100, 0.008), (-0.0260, -0.0920, 0.008), (-0.0340, -0.0500, 0.010),
                             (-0.0200, -0.0345, 0.004)], 0.0440, r=0.003, mat='secondary', round=0.0080, n=4)
    b.cut(body, b.profile('thumb', fillet([(-0.0460, -0.0300), (-0.0900, -0.0280), (-0.1100, -0.0500),
                                           (-0.1000, -0.0940), (-0.0480, -0.0960), (-0.0420, -0.0600)], 0.010, n=4),
                          0.07))
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, fillet([(-0.1300, 0.0150), (-0.2250, 0.0200), (-0.2250, -0.0950),
                                                    (-0.1300, -0.0900)], 0.008), 0.010, loc=(sx * 0.0250, 0, 0)))
        b.cut(body, b.profile('cheek_rim%d' % sx, rrect(-0.2280, -0.1300, 0.0245, 0.0275, 0.0012), 0.006,
                              loc=(sx * 0.0222, 0, 0)))
    b.cut(body, mslot(b, 'sling', [(0.0200, 0.0060, 0.08, (0, -0.2250, -0.1000), (90, 0, 0))]))
    # stippled grip pads beside the thumbhole
    for sx in (1, -1):
        mbox(b, 'stip%d' % sx, [((0.0016, 0.0036, 0.0036), (sx * 0.0219, -0.112 - i * 0.0075, -0.050 - j * 0.0075))
                                for i in range(4) for j in range(5)], mat='secondary', bevel=0.0004)
    side(b, 'spacer', [(-0.2400, 0.0360), (-0.2450, 0.0360), (-0.2450, -0.1080), (-0.2400, -0.1080)], 0.0420,
         r=0.002, mat='rubber', round=0.0040)
    stock_pad(b, -0.2450, 0.0355, -0.1075, 0.0440, depth=0.0190)
    mcyl(b, 'qd', [(0.0062, 0.0450, (0, -0.2150, 0.0040))], mat='metal', segs=20)
    mcyl(b, 'qd_in', [(0.0030, 0.0456, (0, -0.2150, 0.0040))], mat='secondary', segs=10)


@part(id="sniper_stock_minimal", name="Lightweight Minimal Stock", slot="stock", fits=["sniper"],
      mods=dict(adsTime=-0.08, mobility=0.08, recoil=0.15, spread=0.10),
      desc="Single carbon-tube stock with a clamp-on cheek pad and a slim butt. Fast and light, kicks harder.")
def sniper_stock_minimal(b):
    stock_adapter(b, hinge=True)
    b.lathe('tube', [(0.0, 0.0115), (0.1990, 0.0115), (0.2010, 0.0105)], loc=(0, -0.0300, -0.0245),
            rot=(0, 0, 180), mat='secondary', segs=32)
    b.lathe('tube_col', [(0.0, 0.0135), (0.0080, 0.0135), (0.0100, 0.0120)], loc=(0, -0.0320, -0.0245),
            rot=(0, 0, 180), mat='metal', segs=32)
    # thin lower strut from the adapter to the butt
    b.cyl('strut', 0.0050, 0.1960, (0, -0.1300, -0.0540), rot=(10.6, 0, 0), mat='secondary', segs=16)
    # cheek clamp + pad
    cl = b.loft('cheek_clamp', [dict(y=-0.1380, w=0.0300, h=0.0320, z=-0.0080, r=0.0060),
                                dict(y=-0.1620, w=0.0300, h=0.0320, z=-0.0080, r=0.0060)], mat='metal',
                bevel=0.0006, interp=0)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('cl_sc%d' % sx, (sx * 0.0150, -0.1500, -0.0180), axis=ax, r=0.0026, height=0.0010, kind='hex', mat='bare')
    b.loft('cheek', [dict(y=-0.1050, w=0.0200, h=0.0070, z=0.0145, r=0.0030),
                     dict(y=-0.1180, w=0.0300, h=0.0130, z=0.0165, rt=0.0060, rb=0.0030),
                     dict(y=-0.1950, w=0.0300, h=0.0130, z=0.0165, rt=0.0060, rb=0.0030),
                     dict(y=-0.2050, w=0.0240, h=0.0080, z=0.0160, r=0.0035)], mat='rubber', bevel=0.0006)
    # slim butt
    butt = side(b, 'butt', [(-0.2200, 0.0250, 0.004), (-0.2340, 0.0270, 0.004), (-0.2340, -0.0800, 0.004),
                            (-0.2200, -0.0760, 0.006), (-0.2150, -0.0400, 0.010), (-0.2160, -0.0100, 0.004)],
                0.0340, r=0.003, mat='primary', round=0.0055)
    b.cut(butt, mslot(b, 'butt_sl', [(0.0280, 0.0060, 0.06, (0, -0.2250, -0.0520), (90, 0, 0))]))
    stock_pad(b, -0.2340, 0.0265, -0.0795, 0.0360, depth=0.0120)


# ============================================================================ magazines
MW = 0.0262    # body width (magwell inner 27.5 mm)
MD = 0.0410    # front/back half depth


def box_mag(b, n, L, poly=False, window=False):
    """AICS-pattern double-stack box magazine. Origin = top centre (feed lips), body down -Z for L."""
    mat = 'secondary' if poly else 'metal'
    body = b.profile('body', rrect(-MD, MD, -L, -0.0040, 0.0030), MW, mat=mat, round=0.0030)
    b.cut(body, b.box('hollow', (MW - 0.0024, 2 * MD - 0.0030, L), (0, 0, -L / 2 + 0.0035)))
    # feed lips (curled in), rear wall cap
    for sx in (1, -1):
        side(b, 'lip%d' % sx, [(0.0200, -0.0080), (0.0200, -0.0040, 0.002), (0.0120, -0.0012, 0.003), (-0.0360, -0.0012, 0.001),
                               (-0.0380, -0.0080)], 0.0026, r=0.001, x=sx * 0.0112, mat=mat, round=0.0009, n=2)
    # stamped side ribs (horizontal) and front/rear spines
    spans = [(-MD + 0.006, -0.0150), (0.0270, MD - 0.006)] if window else [(-MD + 0.006, MD - 0.006)]
    for k, z in enumerate([-0.020 - i * 0.022 for i in range(int((L - 0.030) / 0.022) + 1)]):
        if z < -L + 0.024:
            break
        for j, (ya, yb) in enumerate(spans):
            side(b, 'rib%d_%d' % (k, j), rrect(ya, yb, z - 0.0022, z + 0.0022, 0.0018), MW + 0.0016, mat=mat,
                 round=0.0007, n=2)
    side(b, 'spine_f', rrect(MD - 0.0020, MD + 0.0012, -L + 0.008, -0.010, 0.001), 0.0100, mat=mat, round=0.0012, n=2)
    side(b, 'spine_r', rrect(-MD - 0.0012, -MD + 0.0020, -L + 0.008, -0.010, 0.001), 0.0100, mat=mat, round=0.0012, n=2)
    # witness holes (left) / window (right)
    holes = []
    for i in range(1, n):
        z = -0.0060 - i * 0.0060
        if i % (2 if n > 10 else 1) == 0 and z > -L + 0.012:
            holes.append((0.0020, 0.0060, (-MW / 2, -0.0280, z)))
    if holes:
        b.cut(body, mcyl(b, 'witness', holes, segs=10))
    if window:
        b.cut(body, b.profile('wcut', rrect(-0.010, 0.022, -L + 0.020, -0.030, 0.003), 0.010, loc=(MW / 2, 0, 0)))
        b.profile('window', rrect(-0.010, 0.022, -L + 0.020, -0.030, 0.003), MW - 0.0020, mat='window')
    # baseplate (polymer, flared, with pull loop and grooves)
    bp = side(b, 'base', [(-MD - 0.0030, -L + 0.0030), (MD + 0.0040, -L + 0.0030), (MD + 0.0045, -L - 0.0060, 0.003),
                          (-MD - 0.0030, -L - 0.0060, 0.003)], MW + 0.0050, r=0.002, mat='secondary', round=0.0025)
    b.cut(bp, mbox(b, 'base_gr', [((MW + 0.010, 0.0016, 0.0035), (0, -0.024 + i * 0.008, -L - 0.0060)) for i in range(7)]))
    side(b, 'pull', [(-MD - 0.0010, -L - 0.0030), (-MD - 0.0110, -L - 0.0020, 0.003), (-MD - 0.0120, -L - 0.0080, 0.003),
                     (-MD - 0.0010, -L - 0.0080)], MW - 0.0040, r=0.002, mat='secondary', round=0.0020)
    b.text('t_cnt', str(n), 0.0050, (MW / 2 + 0.0003, 0.030 if window else 0.022, -L + 0.0115), side='right')
    b.text('t_mcal', '7.62', 0.0026, (-(MW / 2 + 0.0003), 0.022, -L + 0.0115), side='left')
    # cartridges, staggered double stack, round_0 at the lips
    for i in range(n):
        x = 0.0052 if i % 2 == 0 else -0.0052
        z = -0.0060 - i * 0.0060
        cartridge(b, i, (x, -RND_LEN / 2, z), segs=12 if i < 4 else 10)


@part(id="sniper_mag_5", name="5-Round Magazine", slot="magazine", fits=["sniper"],
      mods=dict(mobility=0.03, adsTime=-0.02), props=dict(magSize=5, reloadTime=2.4, visibleRounds=5),
      desc="Near-flush steel 5-rounder. Low profile for prone and bags.")
def sniper_mag_5(b):
    box_mag(b, 5, 0.0520)


@part(id="sniper_mag_10", name="10-Round Magazine", slot="magazine", fits=["sniper"], mods={},
      props=dict(magSize=10, reloadTime=2.7, visibleRounds=10),
      desc="Steel double-stack 10-rounder with witness holes.")
def sniper_mag_10(b):
    box_mag(b, 10, 0.0800)


@part(id="sniper_mag_20", name="20-Round Magazine", slot="magazine", fits=["sniper"],
      mods=dict(mobility=-0.06, adsTime=0.05), props=dict(magSize=20, reloadTime=3.2, visibleRounds=20),
      desc="Long polymer 20-rounder with a smoked window. Snags on bags and slows handling.")
def sniper_mag_20(b):
    box_mag(b, 20, 0.1400, poly=True, window=True)


# ============================================================================ integrally suppressed barrel
@part(id="sniper_barrel_sd", name="16\" Integrally Suppressed Barrel", slot="barrel", fits=["sniper"],
      mods=dict(loudness=-0.50, velocity=-0.10, range=-0.15, recoil=-0.08, mobility=-0.04, adsTime=0.05),
      props=dict(suppressed=True, flash=0.04),
      desc="406 mm ported barrel inside a full-length expansion sleeve and a fluted reflex can. Hearing-safe out of "
           "the box, at the cost of velocity, reach and a nose-heavy balance.")
def sniper_barrel_sd(b):
    L = 0.560
    Y1 = 0.396          # the fat reflex can starts ahead of the longest forend (380 mm)
    RS, RC = 0.0165, 0.0200
    # breech, shank and the slim expansion sleeve that runs inside the forend (clears its 17.2 mm end ring)
    pts = [(0.0, 0.0150), (0.0010, 0.0175), (0.0090, 0.0175), (0.0100, 0.0160), (0.0400, 0.0160), (0.0850, 0.0148),
           (0.0950, 0.0148), (0.0965, RS)]
    y = 0.1150
    while y < Y1 - 0.030:
        pts += [(y, RS), (y + 0.0008, RS - 0.0010), (y + 0.0032, RS - 0.0010), (y + 0.0040, RS)]
        y += 0.0370
    pts += [(Y1 - 0.0060, RS), (Y1 - 0.0050, RS - 0.0010), (Y1 + 0.0050, RS - 0.0010)]
    b.lathe('barrel', pts, mat='metal', segs=36)
    b.lathe('sleeve_nut', [(0.0950, 0.0158), (0.0958, 0.0172), (0.1040, 0.0172), (0.1048, 0.0158)], mat='metal', segs=36)
    mbox(b, 'sleeve_flats', [((0.0050, 0.0070, 0.0030), (0.0166 * math.sin(math.radians(a)), 0.0999,
                                                         0.0166 * math.cos(math.radians(a))), (0, a, 0))
                             for a in (0, 90, 180, 270)], mat='metal', bevel=0.0003)
    # knurled lock collar where the can screws onto the sleeve
    b.lathe('lock_collar', [(Y1 - 0.0045, 0.0172), (Y1 - 0.0035, 0.0206), (Y1 + 0.0105, 0.0206), (Y1 + 0.0115, 0.0192)],
            mat='primary', segs=40)
    knurl_ring(b, 'collar_knurl', Y1 + 0.0035, 0.0206, 0.0110, n=40, mat='primary')
    # reflex can: fluted body, groove ahead of the collar, front cap with spanner holes
    can = b.lathe('can', [(Y1 + 0.0100, 0.0186), (Y1 + 0.0150, 0.0186), (Y1 + 0.0160, RC), (L - 0.0320, RC),
                          (L - 0.0312, RC - 0.0010), (L - 0.0292, RC - 0.0010), (L - 0.0284, RC), (L - 0.0125, RC),
                          (L - 0.0108, RC - 0.0012), (L - 0.0100, RC - 0.0025)], mat='metal', segs=48)
    fy0, fy1 = Y1 + 0.0300, L - 0.0440
    fl = []
    for k in range(8):
        a = k * 45 + 22.5
        fl.append((fy1 - fy0, 0.0062, 0.0032, (RC * math.sin(math.radians(a)), (fy0 + fy1) / 2,
                                               RC * math.cos(math.radians(a))), (0, a - 90, 0)))
    b.cut(can, mslot(b, 'can_fl', fl, segs=5))
    b.cut(can, mcyl(b, 'cap_holes', [(0.0017, 0.0060, (0.0135 * math.sin(math.radians(a)), L - 0.0100,
                                                       0.0135 * math.cos(math.radians(a)))) for a in (0, 120, 240)],
                    segs=10, axis_rot=(-90, 0, 0)))
    # 18 mm threaded boss at the tip so muzzle devices seat as on any other barrel
    tp = [(L - 0.0110, 0.0110), (L - 0.0096, 0.0110), (L - 0.0090, 0.0090)]
    y = L - 0.0085
    while y < L - 0.0020:
        tp += [(y, 0.0085), (y + 0.0005, 0.0090)]
        y += 0.0012
    tp += [(L - 0.0012, 0.0090), (L - 0.0004, 0.0087), (L, 0.0080)]
    tip = b.lathe('tip', tp, mat='bare', segs=32)
    b.cut(tip, b.cyl('bore', 0.0039, 0.03, (0, L - 0.010, 0), segs=16))
    b.text('t_sd', 'CORVANE  SD-7', 0.0026, (RC + 0.0001, Y1 + 0.0750, 0.0), side='right')
    b.text('t_sd_l', '7.62  SUBSONIC', 0.0024, (-(RC + 0.0001), Y1 + 0.0750, 0.0), side='left')
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))


# ============================================================================ second receiver: straight-pull light action
@part(id="sniper_receiver_shrike", name="Corvane CR-5 Shrike", slot="receiver",
      base=dict(damage=88, fireRate=80, recoil=3.3, spread=2.3, adsTime=0.32, mobility=0.96, range=270,
                velocity=840, loudness=1.35, modes=["semi"], caliber="7.62x51",
                **{"class": "sniper"}, action="bolt", cycleTime=0.62, pellets=1, feed="mag", adsSpread=0.012),
      props=dict(platform="SNIPER", boltTravel=0.085),
      desc="Lightweight straight-pull action with flat fluted flanks and a skeleton rail in a slotted alloy chassis: "
           "much faster to cycle and carry than the CR-7, but it hits a little softer and kicks harder.")
def sniper_receiver_shrike(b):
    AW = 0.0340                                     # flat-sided action, 34 mm across the flats
    # ================================================================ action (square section, round front ring)
    sq = dict(w=AW, h=AW, z=0.0, r=0.0085)
    act = b.loft('action', [dict(sq, y=-0.2220, w=AW - 0.0030, h=AW - 0.0030), dict(sq, y=-0.2195),
                            dict(sq, y=-0.0120), dict(sq, y=-0.0095, w=AW - 0.0020, h=AW - 0.0020)],
                 mat='metal', bevel=0.0, interp=0, segs=8)
    b.cut(act, b.cyl('act_bore', 0.0108, 0.2200, (0, -0.1300, 0), segs=28))          # open at the rear
    b.cut(act, b.profile('port_cut', rrect(-0.1100, -0.0420, -0.0010, 0.0135, 0.0035), 0.022, loc=(0.0150, 0, 0)))
    b.cut(act, b.profile('handle_slot', rrect(-0.2400, -0.1860, -0.0062, 0.0062, 0.0025), 0.022, loc=(0.0150, 0, 0)))
    # open top between the two rail bridges: the bolt runs exposed under the rail
    b.cut(act, b.box('top_cut', (0.0500, 0.1040, 0.0200), (0, -0.1160, 0.0195), bevel=0))
    # lightening flutes: through to the raceway on the left, shallow on the upper flats
    b.cut(act, mslot(b, 'act_fl', [(0.0500, 0.0050, 0.0200, (-AW / 2, -0.0600, 0.0030)),
                                   (0.0500, 0.0050, 0.0200, (-AW / 2, -0.1600, 0.0030))]))
    b.lathe('ring', [(-0.0125, 0.0160), (-0.0110, 0.0176), (-0.0008, 0.0176), (0.0, 0.0168)], mat='metal', segs=40)
    # short bridge rail: two bridges with daylight between them over the open action, raked nose ahead of it
    for k, (ya, yb) in enumerate(((-0.2140, -0.1700), (-0.0620, -0.0380))):
        b.loft('bridge%d' % k, [dict(y=ya, w=0.0260, h=0.0070, z=0.0170, r=0.0020),
                                dict(y=ya + 0.0030, w=0.0300, h=0.0080, z=0.0167, r=0.0028),
                                dict(y=yb - 0.0030, w=0.0300, h=0.0080, z=0.0167, r=0.0028),
                                dict(y=yb, w=0.0260, h=0.0070, z=0.0170, r=0.0020)], mat='metal', bevel=0.0004, interp=0)
        for sx, ax in ((1, 'X'), (-1, '-X')):
            b.screw('br_sc%d_%d' % (k, sx), (sx * 0.0150, (ya + yb) / 2, 0.0172), axis=ax, r=0.0018, height=0.0008,
                    kind='torx', mat='bare')
    b.rail('top_rail', 0.172, (0, -0.212, 0.0205))
    for k, yy in enumerate((-0.196, -0.056)):
        b.screw('rail_sc%d' % k, (0, yy, 0.0260), axis='Z', r=0.0019, height=0.0008, kind='torx', mat='bare')
    side(b, 'nose', [(-0.0400, 0.0140), (-0.0400, 0.0258, 0.002), (-0.0340, 0.0258, 0.004), (-0.0060, 0.0185, 0.003),
                     (-0.0030, 0.0140)], 0.0200, r=0.001, mat='metal', round=0.0035, n=3)
    b.cut(b.objs[-1], mbox(b, 'nose_gr', [((0.0300, 0.0012, 0.0030), (0, -0.0300 + k * 0.0050, 0.0252 - k * 0.0013),
                                           (-14.6, 0, 0)) for k in range(5)], bevel=0))
    # bolt release (left rear of the action), markings on the flats
    side(b, 'bolt_rel', [(-0.2140, 0.0020), (-0.1960, 0.0035, 0.002), (-0.1955, -0.0035, 0.002), (-0.2140, -0.0040)],
         0.0030, r=0.001, x=-(AW / 2 + 0.0002), mat='bare', round=0.0008, n=2)
    b.screw('bolt_rel_pin', (-(AW / 2 + 0.0015), -0.2110, 0.0), axis='-X', r=0.0018, height=0.0008, kind='slot', mat='metal')
    b.text('t_cal', '7.62x51', 0.0024, (-(AW / 2 + 0.0001), -0.1100, 0.0030), side='left')
    b.text('t_serial', 'CV-51142', 0.0022, (AW / 2 + 0.0001, -0.1480, 0.0040), side='right')

    # ================================================================ chassis: low-walled, slotted
    CT = -0.0075                                    # chassis top line along the action
    ch = side(b, 'chassis', [(0.0000, 0.0060, 0.0015), (0.0000, -0.0300, 0.0030), (-0.0060, CH_BOT, 0.0030),
                             (-0.2500, CH_BOT, 0.0030), (-0.2500, -0.0130, 0.0020), (-0.2270, -0.0130, 0.0030),
                             (-0.2190, CT, 0.0030), (-0.0520, CT, 0.0060), (-0.0370, 0.0060, 0.0040)],
              CH_W, r=0.002, mat='primary', round=0.0035)
    b.cut(ch, b.box('mw_cut1', (MW_IN_W, MW_IN_D, 0.060), (0, MAG_Y, -0.0400)))
    # left tang fence beside the cocking piece (the right side stays open for the bolt handle)
    side(b, 'tang_ear', [(-0.2490, -0.0135), (-0.2200, -0.0135), (-0.2200, 0.0050, 0.003), (-0.2290, 0.0050, 0.004),
                         (-0.2490, -0.0100, 0.003)], 0.0070, r=0.001, x=-0.0195, mat='primary', round=0.0020, n=3)
    # raked barricade stop under the front bridge, running into the magwell
    side(b, 'stop', [(-0.0360, -0.0330), (-0.0040, -0.0330), (-0.0060, -0.0400, 0.003), (-0.0300, -0.0600, 0.004),
                     (-0.0360, -0.0600)], 0.0300, r=0.001, mat='primary', round=0.0040, n=3)
    b.cut(b.objs[-1], mbox(b, 'stop_gr', [((0.0400, 0.0014, 0.0030), (0, -0.0100 - k * 0.0050, -0.0430 - k * 0.0042),
                                           (39.8, 0, 0)) for k in range(4)], bevel=0))
    # raked lightening slots through the front bridge, an open window through the rear tang
    b.cut(ch, mslot(b, 'ch_sl', [(0.0170, 0.0052, 0.0600, (0, -0.0105 - i * 0.0085, -0.0165), (55, 0, 0))
                                 for i in range(3)]))
    b.cut(ch, b.profile('tang_win', fillet([(-0.2420, -0.0290), (-0.1990, -0.0290), (-0.1990, -0.0200),
                                            (-0.2130, -0.0180), (-0.2420, -0.0180)], 0.0030), 0.060))
    # raked side pockets beside the magazine (both sides), shallow pocket over the trigger (left)
    for sx in (1, -1):
        b.cut(ch, b.profile('pk_p%d' % sx, fillet([(-0.1200, -0.0290), (-0.0500, -0.0290), (-0.0440, -0.0125),
                                                   (-0.1140, -0.0125)], 0.0030), 0.010,
                            loc=(sx * (CH_W / 2 + 0.0030), 0, 0)))
    b.cut(ch, b.profile('pk_m', fillet([(-0.1720, -0.0290), (-0.1330, -0.0290), (-0.1270, -0.0125), (-0.1660, -0.0125)],
                                       0.0030), 0.010, loc=(-(CH_W / 2 + 0.0030), 0, 0)))
    # magwell housing: same interface as the CR-7, grooved flanks instead of pockets
    mw = zloft(b, 'magwell', [dict(z=-0.0605, w=0.0420, d=0.1000, r=0.0045),
                              dict(z=-0.0570, w=0.0400, d=0.0975, r=0.0040),
                              dict(z=-0.0500, w=0.0385, d=0.0960, r=0.0035),
                              dict(z=-0.0300, w=0.0385, d=0.0960, r=0.0035)], yc=MAG_Y, bevel=0.0008)
    b.cut(mw, b.box('mw_cut2', (MW_IN_W, MW_IN_D, 0.060), (0, MAG_Y, -0.0400)))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0660, w=0.0350, d=0.0940, r=0.004),
                                     dict(z=-0.0600, w=0.0320, d=0.0910, r=0.003),
                                     dict(z=-0.0530, w=MW_IN_W, d=MW_IN_D, r=0.001)], yc=MAG_Y, bevel=0, interp=1))
    b.cut(mw, mbox(b, 'mw_gr', [((0.0030, 0.0720, 0.0016), (sx * 0.01975, MAG_Y, -0.0372 - k * 0.0033))
                                for sx in (1, -1) for k in range(3)], bevel=0))
    # squared winter trigger guard, trigger, trigger housing, magazine release paddle
    side(b, 'guard', [(-0.1280, -0.0480, 0.001), (-0.1280, -0.0700, 0.004), (-0.1500, -0.0700, 0.006),
                      (-0.1810, -0.0480, 0.006), (-0.1810, -0.0330, 0.0), (-0.1760, -0.0330, 0.0),
                      (-0.1760, -0.0460, 0.004), (-0.1490, -0.0650, 0.005), (-0.1385, -0.0650, 0.002),
                      (-0.1385, -0.0480, 0.001)], 0.0140, mat='primary', round=0.0030, bevel=0.0006)
    b.loft('trig_house', [dict(y=-0.1690, w=0.0150, h=0.0060, z=CH_BOT - 0.0020, r=0.0020),
                          dict(y=-0.1440, w=0.0150, h=0.0060, z=CH_BOT - 0.0020, r=0.0020)], mat='metal',
           bevel=0.0004, interp=0)
    side(b, 'trigger', [(-0.1535, -0.0365), (-0.1550, -0.0420), (-0.1560, -0.0480), (-0.1552, -0.0520),
                        (-0.1532, -0.0540, 0.0008), (-0.1575, -0.0548, 0.0008), (-0.1602, -0.0515),
                        (-0.1610, -0.0455), (-0.1605, -0.0400), (-0.1598, -0.0365)],
         0.0060, r=0.0012, mat='accent', round=0.0012, n=2)
    side(b, 'mag_paddle', [(-0.1390, -0.0360), (-0.1450, -0.0360), (-0.1440, -0.0470, 0.002), (-0.1398, -0.0485, 0.002)],
         0.0180, r=0.001, mat='metal', round=0.0015, n=2)
    # side safety (right), action screws, pins, QD cups, markings
    b.cyl('safety_boss', 0.0045, 0.0016, (CH_W / 2 + 0.0004, -0.1850, -0.0180), axis='X', mat='metal', segs=20)
    side(b, 'safety', [(-0.1860, -0.0150), (-0.1760, -0.0130, 0.002), (-0.1750, -0.0170, 0.002), (-0.1860, -0.0210)],
         0.0022, r=0.001, x=CH_W / 2 + 0.0018, mat='metal', round=0.0007, n=2)
    b.cyl('safe_dot', 0.0011, 0.0006, (CH_W / 2 + 0.0002, -0.1690, -0.0245), axis='X', mat='accent', segs=10, bevel=0)
    b.text('t_s', 'S', 0.0020, (CH_W / 2 + 0.0001, -0.1650, -0.0245), side='right')
    b.text('t_f', 'F', 0.0020, (CH_W / 2 + 0.0001, -0.1740, -0.0245), side='right')
    for yy in (-0.2150,):
        b.screw('act_sc%d' % int(-yy * 1e4), (0, yy, CH_BOT), axis='-Z', r=0.0034, height=0.0012, kind='hex', mat='metal')
    mcyl(b, 'pins', [(0.0022, CH_W + 0.0012, (0, -0.1520, -0.0310)), (0.0022, CH_W + 0.0012, (0, -0.1250, -0.0310))],
         mat='bare', segs=12)
    qd_cup(b, 'qd_f', (-(CH_W / 2 + 0.0010), -0.0420, -0.0040), -1)
    qd_cup(b, 'qd_r', (-(CH_W / 2 + 0.0010), -0.1860, -0.0180), -1)
    PKX = CH_W / 2 + 0.0030 - 0.0050 + 0.0001     # pocket floor
    b.text('t_model', 'CORVANE CR-5', 0.0032, (-PKX, -0.0820, -0.0208), side='left')
    b.text('t_name', 'SHRIKE  LIGHT', 0.0030, (PKX, -0.0820, -0.0208), side='right')

    # ================================================================ straight-pull bolt (animated)
    BN = 'anim_bolt'
    bolt = b.cyl('bolt_body', 0.0100, 0.1870, (0, -0.1285, 0), mat='bare', segs=28, bevel=0.0004, node=BN)
    fl = []
    for k in range(5):                              # spiral-look flutes: short raked cuts down the visible flank
        fl.append((0.0220, 0.0036, 0.0030, (0.0100 * math.sin(math.radians(62)), -0.0540 - k * 0.0125,
                                           0.0100 * math.cos(math.radians(62))), (35, 62 - 90, 0)))
    b.cut(bolt, mslot(b, 'bolt_fl', fl, segs=5))
    b.cyl('bolt_head', 0.0092, 0.012, (0, -0.0410, 0), mat='bare', segs=24, node=BN)
    b.box('extractor', (0.0020, 0.0140, 0.0040), (0.0094, -0.0420, 0.0030), mat='metal', bevel=0.0003, node=BN)
    HY = -0.1960
    b.box('handle_root', (0.0140, 0.0170, 0.0100), (0.0150, HY, 0.0), mat='bare', bevel=0.0008, node=BN)
    b.cyl('handle_pivot', 0.0068, 0.0130, (0.0235, HY, 0.0), axis='Z', mat='metal', segs=24, bevel=0.0006, node=BN)
    b.screw('handle_pin', (0.0235, HY, 0.0065), axis='Z', r=0.0030, height=0.0010, kind='slot', mat='bare', node=BN)
    d = Vector((math.cos(math.radians(14)), -math.sin(math.radians(14)), 0.0))
    p0 = Vector((0.0260, HY, 0.0))
    HR = (0, 0, -14)
    b.cyl('handle', 0.0042, 0.0200, tuple(p0 + d * 0.0100), axis='X', rot=HR, mat='bare', segs=16, node=BN, r2=0.0036)
    b.lathe('knob', [(0.0, 0.0038), (0.0025, 0.0072), (0.0050, 0.0088), (0.0090, 0.0088), (0.0096, 0.0080),
                     (0.0114, 0.0080), (0.0120, 0.0088), (0.0160, 0.0088), (0.0166, 0.0080), (0.0184, 0.0080),
                     (0.0190, 0.0088), (0.0225, 0.0088), (0.0250, 0.0072), (0.0262, 0.0001)],
            loc=tuple(p0 + d * 0.0170), axis='X', rot=HR, mat='secondary', segs=24, node=BN)
    b.loft('shroud', [dict(y=-0.2500, w=0.0180, h=0.0180, z=0.0010, r=0.0060),
                      dict(y=-0.2470, w=0.0230, h=0.0235, z=0.0010, r=0.0080),
                      dict(y=-0.2240, w=0.0240, h=0.0240, z=0.0010, r=0.0085),
                      dict(y=-0.2215, w=0.0220, h=0.0220, z=0.0010, r=0.0080)], mat='metal', interp=1, node=BN)
    spur = side(b, 'spur', [(-0.2330, 0.0090), (-0.2500, 0.0090), (-0.2590, 0.0270, 0.003), (-0.2520, 0.0295, 0.003),
                            (-0.2400, 0.0170, 0.005)], 0.0100, r=0.001, mat='metal', round=0.0025, n=3, node=BN)
    mbox(b, 'spur_gr', [((0.0104, 0.0010, 0.0012), (0, -0.2548 - k * 0.0011, 0.0200 + k * 0.0024), (26.6, 0, 0))
                        for k in range(4)], mat='bare', bevel=0, node=BN)
    b.cyl('cock_ind', 0.0026, 0.0030, (0, -0.2510, 0.0010), mat='accent', segs=14, node=BN)

    # ---------------------------------------------------------------- sockets / fx (identical to sniper_receiver)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['sniper'], default='sniper_barrel_24')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['sniper'], default='sniper_fe_mlok')
    b.socket('stock', (0, -0.250, 0), slot='stock', tags=['sniper'], default='sniper_stock_fold')
    b.socket('grip', (0, -0.188, CH_BOT), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['sniper'], default='sniper_mag_10')
    b.socket('optic', (0, OPT_Y, 0.030), slot='optic', tags=['pic'], default='opt_scope_8x')
    b.fx('eject', (0.0170, -0.0760, 0.0060))
    b.fx('sight', (0, OPT_Y, 0.030))
    b.fx('hand_r', (0, -0.2234, -0.0728), rot=(-18.4, 0, 0))
