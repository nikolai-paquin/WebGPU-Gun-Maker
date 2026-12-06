"""Marksman platform (group `marksman`): the "Valdra M86 Kestrel", a wood-stocked bolt-action marksman rifle with a
heavy bright-steel barrel jacket, steel clamp bands and a long scope. About 1.25 m overall in the default build.

Receiver datum (origin = bore axis at the FRONT face of the receiver):
    receiver   y [-0.235, 0]   z [-0.033, +0.020]   40 mm wide, rounded top, gunmetal (`primary`)
    top rail   base z = +0.0205, top z = +0.030, y [-0.220, -0.006]
    windows    loading window LEFT y [-0.180, -0.040]; ejection port RIGHT y [-0.120, -0.045]
    bolt       anim_bolt: body r 10 mm on the bore axis, handle root y = -0.212 (right, swept down), round knob,
               shroud y [-0.255, -0.236]; props.boltTravel 0.09 (handle exits the open-ended slot at the rear)
    magwell    inner y [-0.1335, -0.0465] (mag centre y = -0.090), x +-15.75 mm, feed lips z = -0.018, mouth z = -0.056
    guard      y [-0.218, -0.138], loop bottom z = -0.064; trigger at y = -0.188
    stock      socket (0, -0.235, 0). The stock carries the pistol grip. Stocks keep z < -0.012 for the first
               ~110 mm so the bolt shroud can travel back over the wrist.
Barrels carry the forend (jacket rear shroud / wood sleeve), `fx hand_l`, `rail_bottom` and the muzzle.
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


def S(y, w, h, z=0.0, r=0.004, rt=None, rb=None, x=0.0):
    return dict(y=y, w=w, h=h, z=z, r=r, rt=rt, rb=rb, x=x)


def TB(y, top, bot, w, rt, rb):
    """Loft section from a top / bottom line."""
    return dict(y=y, w=w, h=top - bot, z=(top + bot) / 2, rt=rt, rb=rb)


def hatch(b, target, center, ang, spacing, n, width=0.0008, depth=0.06, length=0.12):
    """Cut parallel grooves through `target` in the side plane, angle `ang` from +Y (checkering)."""
    a = math.radians(ang)
    p = (-math.sin(a), math.cos(a))
    bx = []
    for k in range(-n, n + 1):
        bx.append(((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0)))
    return b.cut(target, mbox(b, 'hatch', bx, mat='secondary', bevel=0))


def rk_pt(top, rake, s, f):
    """World (y, z) of the point s down a grip axis from `top`, raked back `rake` degrees, offset f forward."""
    R = math.radians(rake)
    return (top[0] - s * math.sin(R) + f * math.cos(R), top[1] - s * math.cos(R) - f * math.sin(R))


def raked(b, name, top, rake, secs, mat='wood', interp=3, bevel=0.0):
    """Grip-like loft down a raked axis. secs = [(s, front, back, w, r_front, r_back), ...]."""
    L = [dict(y=s, w=w, h=fr - bk, z=(fr + bk) / 2, rt=rt, rb=rb) for (s, fr, bk, w, rt, rb) in secs]
    return b.loft(name, L, loc=(0, top[0], top[1]), rot=(-(90 + rake), 0, 0), mat=mat, bevel=bevel, interp=interp, segs=6)


def sphere_pts(r, n=10):
    return [(r - r * math.cos(math.pi * k / n), max(1e-5, r * math.sin(math.pi * k / n))) for k in range(n + 1)]


# 8.6 LR (fictional) cartridge, axis along +Y from the case head (0) to the bullet tip
CASE = [(0.0, 0.0065), (0.0014, 0.0065), (0.0015, 0.0055), (0.0030, 0.0055), (0.0036, 0.0063),
        (0.0440, 0.0061), (0.0480, 0.0047), (0.0565, 0.0047)]
BULLET = [(0.0555, 0.0043), (0.0640, 0.0043), (0.0715, 0.0030), (0.0765, 0.0013), (0.0780, 0.0003)]
RND_LEN = 0.0780


def cartridge(b, i, base, segs=12):
    node = 'round_%d' % i
    b.lathe('case%d' % i, CASE, loc=base, mat='brass', segs=segs, node=node)
    b.lathe('bul%d' % i, BULLET, loc=base, mat='copper', segs=segs, node=node)


# ============================================================================ receiver
RX_Y0 = -0.235
RX_TOP, RX_BOT = 0.020, -0.033
RX_W = 0.042
MAG_Y, MAG_Z = -0.090, -0.018
MW_IN_W, MW_IN_D = 0.0315, 0.0870
OPT_Y = -0.110
HANDLE_Y = -0.212


@part(id="marksman_receiver", name="Valdra M86 Kestrel", slot="receiver",
      base={"damage": 110, "fireRate": 55, "recoil": 3.4, "spread": 2.6, "adsTime": 0.4, "mobility": 0.86,
            "range": 350, "velocity": 870, "loudness": 1.4, "modes": ["semi"], "caliber": "8.6 LR",
            "class": "sniper", "action": "bolt", "cycleTime": 0.95, "pellets": 1, "feed": "mag", "adsSpread": 0.01},
      props=dict(platform="MARKSMAN", boltTravel=0.09),
      desc="Gunmetal turn-bolt action with a long loading window, ball-knob bolt handle, flush top rail and a "
           "chunky single-feed box magazine well. Wears a walnut stock and a heavy jacketed barrel.")
def marksman_receiver(b):
    ZC, H = (RX_TOP + RX_BOT) / 2, RX_TOP - RX_BOT
    # ================================================================ receiver body (rounded-top loft)
    rx = b.loft('rx', [S(RX_Y0, RX_W - 0.0030, H - 0.0030, ZC, rt=0.0110, rb=0.0035),
                       S(RX_Y0 + 0.0025, RX_W, H, ZC, rt=0.0125, rb=0.0040),
                       S(-0.0080, RX_W, H, ZC, rt=0.0125, rb=0.0040),
                       S(-0.0035, RX_W - 0.0010, H - 0.0010, ZC, rt=0.0120, rb=0.0038),
                       S(-0.0005, RX_W - 0.0040, H - 0.0040, ZC, rt=0.0110, rb=0.0030)], mat='primary', interp=1)
    # recessed bezel around the long left loading window, then the window itself
    b.cut(rx, b.profile('lw_bezel', rrect(-0.1860, -0.0340, -0.0125, 0.0170, 0.0145), 0.0040,
                        loc=(-(RX_W / 2 + 0.0010), 0, 0)))
    b.cut(rx, b.profile('lw_cut', rrect(-0.1800, -0.0400, -0.0090, 0.0135, 0.0110), 0.0240, loc=(-0.0150, 0, 0)))
    # right ejection port with bezel, bolt-handle slot open at the rear (so the handle can run back)
    b.cut(rx, b.profile('ep_bezel', rrect(-0.1240, -0.0410, -0.0080, 0.0160, 0.0090), 0.0040,
                        loc=(RX_W / 2 + 0.0010, 0, 0)))
    b.cut(rx, b.profile('ep_cut', rrect(-0.1200, -0.0450, -0.0045, 0.0125, 0.0070), 0.0240, loc=(0.0150, 0, 0)))
    b.cut(rx, b.profile('hslot', rrect(-0.2500, -0.2020, -0.0068, 0.0068, 0.0030), 0.0240, loc=(0.0150, 0, 0)))
    # bore for the bolt (open at both ends), magazine opening underneath
    b.cut(rx, b.cyl('rx_bore', 0.0108, 0.2440, (0, -0.1170, 0), segs=32))
    b.cut(rx, b.box('rx_mw', (MW_IN_W, MW_IN_D, 0.0300), (0, MAG_Y, -0.0330)))
    # lower frame: a separate, slightly proud layer carrying the trigger group and magwell
    lf = b.loft('lframe', [S(RX_Y0 + 0.0010, RX_W + 0.0005, 0.0170, -0.0262, rt=0.0010, rb=0.0035),
                           S(RX_Y0 + 0.0030, RX_W + 0.0020, 0.0190, -0.0262, rt=0.0012, rb=0.0040),
                           S(-0.0110, RX_W + 0.0020, 0.0190, -0.0262, rt=0.0012, rb=0.0040),
                           S(-0.0080, RX_W + 0.0005, 0.0170, -0.0262, rt=0.0010, rb=0.0035)], mat='primary', interp=0)
    b.cut(lf, b.box('lf_mw', (MW_IN_W, MW_IN_D, 0.0300), (0, MAG_Y, -0.0330)))
    # bolt-handle relief scallop on the right
    b.cut(rx, b.cyl('h_scallop', 0.0140, 0.0100, (RX_W / 2 + 0.0060, HANDLE_Y - 0.004, -0.0010), axis='X', segs=32))
    # barrel nut ring at the front face
    b.lathe('nut', [(-0.0090, 0.0170), (-0.0085, 0.0205), (-0.0010, 0.0205), (0.0, 0.0195)], mat='metal', segs=40)
    mbox(b, 'nut_flats', [((0.0060, 0.0050, 0.0030), (0.0200 * math.sin(math.radians(a)), -0.0050,
                                                      0.0200 * math.cos(math.radians(a))), (0, a, 0)) for a in (90, 270)],
         mat='metal', bevel=0.0003)
    # rail riser + top rail + rail screws, markings
    b.loft('rail_base', [S(-0.2215, 0.0150, 0.0060, 0.0175, r=0.0015), S(-0.2195, 0.0190, 0.0080, 0.0165, r=0.0020),
                         S(-0.0065, 0.0190, 0.0080, 0.0165, r=0.0020), S(-0.0045, 0.0150, 0.0060, 0.0175, r=0.0015)],
           mat='metal', bevel=0.0004, interp=0)
    b.rail('top_rail', 0.214, (0, -0.220, 0.0205))
    for k, yy in enumerate((-0.2040, -0.1440, -0.0740, -0.0140)):
        b.screw('rail_sc%d' % k, (0, yy, 0.0260), axis='Z', r=0.0018, height=0.0008, kind='torx', mat='bare')
    # side screws on the lower half (action screws) and pins
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (-0.2220, -0.1550, -0.0200):
            b.screw('rx_sc%d_%d' % (sx, int(-yy * 1e4)), (sx * (RX_W / 2 + 0.0010), yy, -0.0255), axis=ax, r=0.0024,
                    height=0.0010, kind='hex', mat='metal')
    mcyl(b, 'pins', [(0.0018, RX_W + 0.0034, (0, -0.1980, -0.0265)), (0.0018, RX_W + 0.0034, (0, -0.1720, -0.0265))],
         mat='bare', segs=12)
    # indicator dots (left rear): orange = loaded, red = cocked
    b.cyl('dot_o', 0.0017, 0.0010, (-(RX_W / 2 + 0.0012), -0.2050, 0.0090), axis='X', mat='accent', segs=14, bevel=0)
    b.cyl('dot_r', 0.0017, 0.0010, (-(RX_W / 2 + 0.0012), -0.2050, 0.0010), axis='X', mat='emit', segs=14, bevel=0)
    b.cyl('dot_o_ring', 0.0026, 0.0006, (-(RX_W / 2 + 0.0010), -0.2050, 0.0090), axis='X', mat='metal', segs=14, bevel=0)
    b.cyl('dot_r_ring', 0.0026, 0.0006, (-(RX_W / 2 + 0.0010), -0.2050, 0.0010), axis='X', mat='metal', segs=14, bevel=0)
    # left rear side plate carrying the indicator dots and the bolt release
    side(b, 'lplate', [(-0.2320, 0.0150), (-0.1920, 0.0150), (-0.1880, 0.0100), (-0.1880, -0.0140), (-0.2320, -0.0140)],
         0.0030, r=0.0025, x=-(RX_W / 2 - 0.0005), mat='metal', round=0.0009, n=3)
    for zz in (0.0110, -0.0100):
        b.screw('lp_sc%d' % int(zz * 1e4 + 500), (-(RX_W / 2 + 0.0010), -0.1930, zz), axis='-X', r=0.0017, height=0.0007,
                kind='torx', mat='bare')
    # bolt release lever (left rear)
    side(b, 'bolt_rel', [(-0.2300, 0.0040), (-0.2140, 0.0050, 0.002), (-0.2135, -0.0020, 0.002), (-0.2300, -0.0030)],
         0.0028, r=0.001, x=-(RX_W / 2 + 0.0022), mat='bare', round=0.0008, n=2)
    b.screw('bolt_rel_pin', (-(RX_W / 2 + 0.0036), -0.2265, 0.0010), axis='-X', r=0.0016, height=0.0007, kind='slot')
    # markings
    b.text('t_model', 'VALDRA  M86', 0.0034, (-(RX_W / 2 + 0.0011), -0.1100, -0.0262), side='left')
    b.text('t_cal', '8.6 LR', 0.0026, (-(RX_W / 2 + 0.0011), -0.0560, -0.0262), side='left')
    b.text('t_name', 'KESTREL', 0.0032, (RX_W / 2 + 0.0011, -0.0900, -0.0262), side='right')
    b.text('t_ser', 'VK-30416', 0.0022, (RX_W / 2 + 0.0001, -0.0270, 0.0120), side='right')
    # safety (right rear, behind the ejection port, below the handle slot)
    b.cyl('safety_boss', 0.0042, 0.0014, (RX_W / 2 + 0.0004, -0.2250, -0.0130), axis='X', mat='metal', segs=20)
    side(b, 'safety', [(-0.2270, -0.0105), (-0.2150, -0.0090, 0.002), (-0.2145, -0.0130, 0.002), (-0.2270, -0.0160)],
         0.0020, r=0.001, x=RX_W / 2 + 0.0016, mat='bare', round=0.0007, n=2)
    b.text('t_s', 'S', 0.0018, (RX_W / 2 + 0.0001, -0.2110, -0.0060), side='right')
    b.text('t_f', 'F', 0.0018, (RX_W / 2 + 0.0001, -0.2110, -0.0150), side='right')

    # ================================================================ magwell, trigger group
    mw = zloft(b, 'magwell', [dict(z=-0.0565, w=0.0420, d=0.0990, r=0.0040),
                              dict(z=-0.0535, w=0.0405, d=0.0970, r=0.0038),
                              dict(z=-0.0470, w=0.0390, d=0.0950, r=0.0035),
                              dict(z=-0.0300, w=0.0390, d=0.0950, r=0.0035)], yc=MAG_Y, bevel=0.0008)
    b.cut(mw, b.box('mw_in', (MW_IN_W, MW_IN_D, 0.0500), (0, MAG_Y, -0.0400)))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0620, w=0.0375, d=0.0930, r=0.004),
                                     dict(z=-0.0570, w=0.0345, d=0.0900, r=0.003),
                                     dict(z=-0.0500, w=MW_IN_W, d=MW_IN_D, r=0.001)], yc=MAG_Y, bevel=0, interp=1))
    for sx in (1, -1):
        b.cut(mw, b.profile('mw_pk%d' % sx, rrect(-0.1260, -0.0540, -0.0510, -0.0380, 0.0030), 0.0040,
                            loc=(sx * 0.0205, 0, 0)))
    # mag release paddle at the rear of the magwell
    side(b, 'mag_paddle', [(-0.1380, -0.0360), (-0.1440, -0.0360), (-0.1432, -0.0480, 0.002), (-0.1388, -0.0492, 0.002)],
         0.0120, r=0.001, mat='metal', round=0.0015, n=2)
    # trigger housing, guard, trigger
    b.loft('trig_house', [S(-0.2200, 0.0170, 0.0060, RX_BOT - 0.0020, r=0.0020),
                          S(-0.1470, 0.0170, 0.0060, RX_BOT - 0.0020, r=0.0020)], mat='metal', bevel=0.0004, interp=0)
    side(b, 'guard', [(-0.1460, -0.0360, 0.001), (-0.1460, -0.0640, 0.004), (-0.2000, -0.0640, 0.014),
                      (-0.2180, -0.0500, 0.010), (-0.2180, -0.0340, 0.0), (-0.2130, -0.0340, 0.0),
                      (-0.2130, -0.0490, 0.006), (-0.1990, -0.0590, 0.009), (-0.1525, -0.0590, 0.002),
                      (-0.1525, -0.0360, 0.001)], 0.0130, mat='primary', round=0.0030, bevel=0.0006)
    b.screw('guard_sc', (0, -0.1495, -0.0640), axis='-Z', r=0.0022, height=0.0008, kind='hex')
    side(b, 'trigger', [(-0.1840, -0.0370), (-0.1855, -0.0430), (-0.1865, -0.0490), (-0.1857, -0.0530),
                        (-0.1837, -0.0550, 0.0008), (-0.1880, -0.0556, 0.0008), (-0.1907, -0.0522),
                        (-0.1915, -0.0462), (-0.1910, -0.0405), (-0.1903, -0.0370)],
         0.0060, r=0.0012, mat='bare', round=0.0012, n=2)

    # ================================================================ bolt (animated)
    BN = 'anim_bolt'
    bolt = b.cyl('bolt_body', 0.0100, 0.2050, (0, -0.1345, 0), mat='bare', segs=28, bevel=0.0004, node=BN)
    fl = []
    for a in (40, 90, 140, 220, 270, 320):
        fl.append((0.070, 0.0036, 0.0030, (0.0100 * math.sin(math.radians(a)), -0.1000,
                                          0.0100 * math.cos(math.radians(a))), (0, a - 90, 0)))
    b.cut(bolt, mslot(b, 'bolt_fl', fl, segs=5))
    b.cyl('bolt_head', 0.0092, 0.012, (0, -0.0380, 0), mat='bare', segs=24, node=BN)
    mbox(b, 'lugs', [((0.0070, 0.0100, 0.0050), (0, -0.0390, 0.0095)), ((0.0070, 0.0100, 0.0050), (0, -0.0390, -0.0095))],
         mat='bare', bevel=0.0004, node=BN)
    b.box('extractor', (0.0020, 0.0160, 0.0040), (0.0094, -0.0400, 0.0030), mat='metal', bevel=0.0003, node=BN)
    b.cyl('handle_root', 0.0113, 0.0160, (0, HANDLE_Y, 0), mat='bare', segs=28, bevel=0.0005, node=BN)
    d = Vector((0.8013, -0.1703, -0.5736))
    p0 = Vector((0.0090, HANDLE_Y, 0.0))
    HR = (0, 35, -12)
    b.cyl('handle', 0.0040, 0.040, tuple(p0 + d * 0.020), axis='X', rot=HR, mat='bare', segs=16, node=BN, r2=0.0034)
    b.lathe('knob', sphere_pts(0.0090, 12), loc=tuple(p0 + d * 0.0365), axis='X', rot=HR, mat='metal', segs=28, node=BN)
    b.lathe('shroud', [(-0.0190, 0.0050), (-0.0182, 0.0085), (-0.0150, 0.0105), (-0.0030, 0.0115),
                       (0.0, 0.0110)], loc=(0, RX_Y0 - 0.0010, 0.0), mat='metal', segs=32, node=BN)
    b.cyl('cock_ind', 0.0026, 0.0030, (0, RX_Y0 - 0.0200, 0.0), mat='accent', segs=14, node=BN)
    mbox(b, 'shroud_gr', [((0.0010, 0.0100, 0.0014), (0.0113 * math.sin(math.radians(a)), RX_Y0 - 0.0090,
                                                      0.0113 * math.cos(math.radians(a))), (0, a, 0))
                          for a in (-60, -30, 30, 60)], mat='metal', bevel=0, node=BN)

    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['marksman'], default='marksman_barrel_jacket')
    b.socket('stock', (0, RX_Y0, 0), slot='stock', tags=['marksman'], default='marksman_stock_wood')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['marksman'], default='marksman_mag_5')
    b.socket('optic', (0, OPT_Y, 0.030), slot='optic', tags=['pic'], default='opt_scope_8x')
    b.fx('eject', (RX_W / 2, -0.0825, 0.0050))
    b.fx('sight', (0, OPT_Y, 0.030))


# ============================================================================ barrels
JR = 0.0215          # jacket radius
SH_W, SH_H, SH_Z = 0.0480, 0.0500, -0.0010     # rear shroud section (w, h, centre z)
SH_BOT = SH_Z - SH_H / 2


def threaded_tip(b, y0, L):
    """18 mm OD threaded tip from y0 to L with a crown and bore."""
    pts = [(y0, 0.0090)]
    y = y0 + 0.0015
    while y < L - 0.0025:
        pts += [(y, 0.0085), (y + 0.0005, 0.0090)]
        y += 0.0012
    pts += [(L - 0.0012, 0.0090), (L - 0.0004, 0.0087), (L, 0.0080)]
    tip = b.lathe('tip', pts, mat='metal', segs=32)
    b.cut(tip, b.cyl('bore', 0.0043, 0.02, (0, L - 0.006, 0), segs=16))
    return tip


def band(b, name, y, r=JR, width=0.016, lug=True):
    """Steel clamp band around the jacket, with a clamp lug and cross bolt underneath."""
    b.lathe(name, [(-width / 2, r + 0.0005), (-width / 2 + 0.0012, r + 0.0030), (width / 2 - 0.0012, r + 0.0030),
                   (width / 2, r + 0.0005)], loc=(0, y, 0), mat='metal', segs=48, bevel=0.0)
    # raised centre rib
    b.lathe(name + '_rib', [(-0.0022, r + 0.0028), (-0.0016, r + 0.0040), (0.0016, r + 0.0040), (0.0022, r + 0.0028)],
            loc=(0, y, 0), mat='metal', segs=48)
    if lug:
        side(b, name + '_lug', [(y - width / 2 + 0.0010, -r + 0.002), (y + width / 2 - 0.0010, -r + 0.002),
                                (y + width / 2 - 0.0020, -r - 0.0150, 0.003), (y - width / 2 + 0.0020, -r - 0.0150, 0.003)],
             0.0140, r=0.001, mat='metal', round=0.0030, bevel=0.0)
        b.cyl(name + '_bolt', 0.0022, 0.0190, (0, y, -r - 0.0045), axis='X', mat='bare', segs=12)
        b.screw(name + '_sc', (0.0070, y, -r - 0.0045), axis='X', r=0.0030, height=0.0014, kind='hex', mat='bare')
        b.cyl(name + '_nut', 0.0031, 0.0020, (-0.0080, y, -r - 0.0045), axis='X', mat='bare', segs=6)


def rear_shroud(b, L, wood=True, under_slots=True):
    """Boxy rear shroud of the jacket (y 0 .. L) with wood side panels set into it. Returns body."""
    jac = dict(w=2 * JR, h=2 * JR, z=0.0, r=JR)
    sh = dict(w=SH_W, h=SH_H, z=SH_Z, rt=0.0170, rb=0.0150)
    body = b.loft('shroud', [dict(sh, y=0.0005, w=SH_W - 0.0030, h=SH_H - 0.0030), dict(sh, y=0.0030),
                             dict(sh, y=L - 0.0200), dict(sh, y=L - 0.0110, w=SH_W - 0.0030, h=SH_H - 0.0030, z=SH_Z + 0.0008),
                             dict(jac, y=L - 0.0010, w=2 * JR + 0.0020, h=2 * JR + 0.0020, r=JR + 0.0010),
                             dict(jac, y=L + 0.0030)], mat='bare', interp=2)
    py0, py1 = 0.0200, L - 0.0330
    if wood:
        for sx in (1, -1):
            b.cut(body, b.profile('pk%d' % sx, rrect(py0, py1, -0.0140, 0.0110, 0.0060), 0.0060,
                                  loc=(sx * (SH_W / 2 + 0.0002), 0, 0)))
            pnl = b.profile('wood%d' % sx, rrect(py0 + 0.0008, py1 - 0.0008, -0.0132, 0.0102, 0.0054), 0.0046,
                            loc=(sx * (SH_W / 2 - 0.0010), 0, 0), mat='wood', round=0.0020)
            # escutcheon screws through the wood
            for yy in (py0 + 0.0120, py1 - 0.0120):
                b.screw('esc%d_%d' % (sx, int(yy * 1e4)), (sx * (SH_W / 2 + 0.0013), yy, -0.0015),
                        axis='X' if sx > 0 else '-X', r=0.0026, height=0.0009, kind='slot', mat='bare')
    if under_slots:
        ym = round((py0 + py1) / 2, 4)
        b.cut(body, mslot(b, 'ml', [(0.032, 0.0070, 0.010, (0, ym - 0.020, SH_BOT), (0, 90, 0)),
                                    (0.032, 0.0070, 0.010, (0, ym + 0.020, SH_BOT), (0, 90, 0))]))
    # QD cup low on the left, top vent slots
    b.cyl('qd', 0.0060, 0.0030, (-(SH_W / 2 - 0.0005), 0.0110, SH_Z - 0.0160), axis='X', mat='metal', segs=20, bevel=0.0004)
    b.cyl('qd_in', 0.0029, 0.0034, (-(SH_W / 2 - 0.0002), 0.0110, SH_Z - 0.0160), axis='X', mat='secondary', segs=12)
    b.cut(body, mslot(b, 'topv', [(0.0200, 0.0050, 0.010, (0, py0 + 0.025 + i * 0.030, SH_Z + SH_H / 2), (0, 90, 0))
                                  for i in range(int((py1 - py0 - 0.030) / 0.030) + 1)]))
    return body, (py0 + py1) / 2


def jacket_barrel(b, L, bands, rod=True, block=True, shroud_L=0.215, mark='VALDRA  ARMS'):
    """Heavy jacketed barrel: boxy rear shroud with wood side panels, smooth bright-steel jacket, clamp bands,
    optional under-rod with a front sling fitting and a muzzle block with a front sight tab."""
    body, ym = rear_shroud(b, shroud_L)
    jy1 = L - (0.055 if block else 0.030)
    jac = b.lathe('jacket', [(shroud_L - 0.004, JR), (jy1 - 0.0020, JR), (jy1, JR - 0.0015)] +
                  ([] if block else [(jy1 + 0.0010, 0.0120)]), mat='bare', segs=56)
    for k, yy in enumerate(bands):
        band(b, 'band%d' % k, yy, lug=rod)
    if rod:
        rz = -JR - 0.0105
        ry0, ry1 = shroud_L - 0.012, bands[-1] + 0.020
        b.cyl('rod', 0.0042, ry1 - ry0, (0, (ry0 + ry1) / 2, rz), mat='metal', segs=16)
        # rear rod anchor under the shroud nose
        side(b, 'rod_anchor', [(shroud_L - 0.030, SH_BOT + 0.004), (shroud_L - 0.008, SH_BOT + 0.004),
                               (shroud_L - 0.010, rz - 0.0060, 0.003), (shroud_L - 0.030, rz - 0.0060, 0.003)],
             0.0130, r=0.001, mat='metal', round=0.0030, bevel=0.0)
        # front fitting: hinge block + folded leg feet + sling loop
        fy = ry1
        side(b, 'fit', [(fy - 0.012, rz + 0.0070), (fy + 0.008, rz + 0.0070), (fy + 0.010, rz - 0.0070, 0.003),
                        (fy - 0.012, rz - 0.0090, 0.003)], 0.0180, r=0.001, mat='metal', round=0.0040, bevel=0.0)
        b.cyl('fit_pin', 0.0028, 0.0220, (0, fy, rz), axis='X', mat='bare', segs=14)
        b.tube('sling_loop', 0.0075, 0.0052, 0.0034, (0, fy - 0.002, rz - 0.0145), axis='X', mat='bare', segs=24)
        b.screw('fit_sc', (0.0090, fy - 0.006, rz), axis='X', r=0.0022, height=0.0009, kind='hex', mat='bare')
    if block:
        by0 = jy1 - 0.004
        blk = b.loft('mblock', [S(by0, 0.0320, 0.0380, -0.0010, rt=0.0070, rb=0.0080),
                                S(by0 + 0.0030, 0.0340, 0.0400, -0.0010, rt=0.0080, rb=0.0090),
                                S(L - 0.0120, 0.0340, 0.0400, -0.0010, rt=0.0080, rb=0.0090),
                                S(L - 0.0090, 0.0320, 0.0380, -0.0010, rt=0.0070, rb=0.0080)], mat='metal', interp=1)
        b.cut(blk, mslot(b, 'ports', [(0.0180, 0.0050, 0.060, (0, by0 + 0.020, 0.0060 - k * 0.0080)) for k in range(3)]))
        # front sight tab with protective ears
        side(b, 'fs_base', [(by0 + 0.010, 0.0170), (L - 0.0150, 0.0170), (L - 0.0170, 0.0230, 0.002), (by0 + 0.012, 0.0230, 0.002)],
             0.0160, r=0.001, mat='metal', round=0.0025, bevel=0.0)
        side(b, 'fs_blade', [(L - 0.0250, 0.0220), (L - 0.0185, 0.0220), (L - 0.0195, 0.0335, 0.001), (L - 0.0235, 0.0335, 0.001)],
             0.0030, r=0.0005, mat='metal', round=0.0008, n=2)
        for sx in (1, -1):
            side(b, 'fs_ear%d' % sx, [(by0 + 0.012, 0.0220), (L - 0.0160, 0.0220), (L - 0.0180, 0.0330, 0.003),
                                      (by0 + 0.018, 0.0300, 0.004)], 0.0024, r=0.001, x=sx * 0.0068, mat='metal',
                 round=0.0008, n=2)
        b.text('t_blk', '8.6 LR', 0.0026, (0.0171, L - 0.0280, -0.0110), side='right')
        b.lathe('crown', [(L - 0.0090, 0.0110), (L - 0.0020, 0.0110), (L, 0.0095)], mat='metal', segs=32)
        b.cut(b.objs[-1], b.cyl('bore', 0.0043, 0.02, (0, L - 0.004, 0), segs=16))
    else:
        threaded_tip(b, jy1 - 0.002, L)
    b.text('t_sh', mark, 0.0030, (0.0, shroud_L * 0.45, SH_Z + SH_H / 2 + 0.0001), side='top')
    b.text('t_sh2', 'M86', 0.0030, (0.0, shroud_L * 0.82, SH_Z + SH_H / 2 + 0.0001), side='top')
    return ym


@part(id="marksman_barrel_jacket", name="26\" Jacketed Heavy Barrel", slot="barrel", fits=["marksman"], mods={},
      desc="680 mm heavy barrel in a bright-steel cooling jacket, three clamp bands, walnut side panels, an under-rod "
           "with a front sling fitting and a ported muzzle block with a front sight. The balanced default.")
def marksman_barrel_jacket(b):
    L = 0.680
    ym = jacket_barrel(b, L, (0.2340, 0.4100, 0.5800), rod=True, block=True)
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))
    b.fx('hand_l', (0, round(ym, 4), SH_BOT))
    b.socket('rail_bottom', (0, round(ym, 4), SH_BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0), default=None)


@part(id="marksman_barrel_short", name="18\" Jacketed Carbine Barrel", slot="barrel", fits=["marksman"],
      mods=dict(range=-0.18, velocity=-0.07, spread=0.06, mobility=0.08, adsTime=-0.08, loudness=0.10, recoil=0.05),
      desc="460 mm barrel in a short jacket with two bands and a threaded muzzle. Handier in close terrain, "
           "louder and gives up reach.")
def marksman_barrel_short(b):
    L = 0.460
    ym = jacket_barrel(b, L, (0.2340, 0.4050), rod=False, block=False, mark='VALDRA')
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default='mz_compensator')
    b.fx('muzzle', (0, L, 0))
    b.fx('hand_l', (0, round(ym, 4), SH_BOT))
    b.socket('rail_bottom', (0, round(ym, 4), SH_BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0), default=None)


@part(id="marksman_barrel_fluted", name="24\" Fluted Sporter Barrel", slot="barrel", fits=["marksman"],
      mods=dict(mobility=0.05, adsTime=-0.05, recoil=0.06, spread=0.05, range=-0.04),
      desc="620 mm exposed fluted barrel under a slim free-floated walnut forend. Lighter and quicker to the eye, "
           "walks more as it heats.")
def marksman_barrel_fluted(b):
    L = 0.620
    pts = [(0.0, 0.0175), (0.0010, 0.0195), (0.0240, 0.0195), (0.0260, 0.0170), (0.0400, 0.0150),
           (0.1000, 0.0135), (0.3400, 0.0122), (L - 0.050, 0.0108), (L - 0.0300, 0.0105), (L - 0.0280, 0.0095)]
    bar = b.lathe('barrel', pts, mat='metal', segs=40)
    fl = []
    for k in range(6):
        a = k * 60 + 30
        fl.append((0.300, 0.0056, 0.0046, (0.0120 * math.sin(math.radians(a)), 0.4000,
                                           0.0120 * math.cos(math.radians(a))), (0, a - 90, 0)))
    b.cut(bar, mslot(b, 'flutes', fl, segs=5))
    threaded_tip(b, L - 0.0285, L)
    # barrel nut flats
    mbox(b, 'nutf', [((0.0050, 0.0180, 0.0040), (sx * 0.0185, 0.0120, 0.0)) for sx in (1, -1)], mat='metal', bevel=0.0003)
    # slim walnut forend sleeve, free floated (clears the barrel)
    FL = 0.270
    sec = dict(w=0.0400, h=0.0440, z=-0.0060, rt=0.0150, rb=0.0170)
    fe = b.loft('fe', [dict(sec, y=0.0040, w=0.0370, h=0.0410), dict(sec, y=0.0080), dict(sec, y=FL - 0.060),
                       dict(sec, y=FL - 0.0100, w=0.0360, h=0.0400, z=-0.0055),
                       dict(sec, y=FL, w=0.0320, h=0.0360, z=-0.0045)], mat='wood', interp=3)
    b.cut(fe, b.cyl('fe_bore', 0.0150, FL + 0.02, (0, FL / 2, 0), segs=36))
    FB = -0.0060 - 0.0220
    ym = 0.150
    b.cut(fe, mslot(b, 'fe_ml', [(0.032, 0.0070, 0.012, (0, ym - 0.020, FB), (0, 90, 0)),
                                 (0.032, 0.0070, 0.012, (0, ym + 0.020, FB), (0, 90, 0))]))
    for sx in (1, -1):
        pnl = b.profile('chk%d' % sx, fillet([(0.060, -0.0010), (0.200, -0.0010), (0.200, -0.0170), (0.060, -0.0170)], 0.006),
                        0.0030, loc=(sx * 0.0192, 0, 0), mat='wood', round=0.0010, bevel=0.0)
        hatch(b, pnl, (0.130, -0.009), 30, 0.0022, 20, width=0.0007, length=0.20)
        hatch(b, pnl, (0.130, -0.009), -30, 0.0022, 20, width=0.0007, length=0.20)
    b.lathe('fe_cap', [(FL - 0.0010, 0.0150), (FL, 0.0168), (FL + 0.0080, 0.0168), (FL + 0.0090, 0.0150)],
            loc=(0, 0, -0.0010), mat='metal', segs=40)
    b.lathe('fe_col', [(0.0, 0.0185), (0.0010, 0.0200), (0.0060, 0.0200), (0.0070, 0.0185)], mat='metal', segs=40)
    b.cyl('fe_stud', 0.0028, 0.0060, (0, FL - 0.030, FB - 0.0020), axis='Z', mat='metal', segs=12)
    b.tube('fe_swivel', 0.0070, 0.0048, 0.0030, (0, FL - 0.030, FB - 0.0085), axis='X', mat='bare', segs=20)
    b.text('t_fl', 'VALDRA  FLUTED', 0.0024, (0.0136, 0.400, 0.0), side='right')
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default='mz_brake')
    b.fx('muzzle', (0, L, 0))
    b.fx('hand_l', (0, ym, FB))
    b.socket('rail_bottom', (0, ym, FB), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0), default=None)


# ============================================================================ stocks
GRIP_RAKE = 18.0
GRIP_TOP = (-0.0300, -0.0420)      # stock frame
GRIP_S = [(-0.016, 0.0195, -0.0235, 0.0290, 0.0120, 0.0110),
          (0.010, 0.0200, -0.0250, 0.0300, 0.0130, 0.0120),
          (0.035, 0.0190, -0.0270, 0.0320, 0.0140, 0.0130),
          (0.060, 0.0190, -0.0272, 0.0322, 0.0140, 0.0130),
          (0.080, 0.0200, -0.0262, 0.0312, 0.0130, 0.0120),
          (0.088, 0.0190, -0.0245, 0.0295, 0.0120, 0.0110)]


def cap_band(b, top=-0.0125, bot=-0.0420, w=0.0420, L=0.0120):
    """Metal cap band where the stock meets the receiver."""
    zc, h = (top + bot) / 2, top - bot
    bd = b.loft('capband', [S(-L, w - 0.0010, h - 0.0010, zc, rt=0.0040, rb=0.0080),
                            S(-L + 0.0015, w + 0.0006, h + 0.0006, zc, rt=0.0045, rb=0.0085),
                            S(-0.0015, w + 0.0006, h + 0.0006, zc, rt=0.0045, rb=0.0085),
                            S(0.0, w - 0.0020, h - 0.0020, zc, rt=0.0040, rb=0.0075)], mat='metal', interp=0)
    b.cut(bd, mbox(b, 'cb_gr', [((w + 0.004, 0.0010, 0.0050), (0, -L / 2, top + 0.0005))]))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('cb_sc%d' % sx, (sx * (w / 2 + 0.0003), -L / 2, zc - 0.0030), axis=ax, r=0.0022, height=0.0009, kind='slot',
                mat='bare')
    return bd


def wood_grip(b, mat='wood', checker=True, cap_mat='metal'):
    g = raked(b, 'grip', GRIP_TOP, GRIP_RAKE, GRIP_S, mat=mat, interp=2)
    if checker:
        for sx in (1, -1):
            pts = [rk_pt(GRIP_TOP, GRIP_RAKE, 0.022, 0.0120), rk_pt(GRIP_TOP, GRIP_RAKE, 0.022, -0.0190),
                   rk_pt(GRIP_TOP, GRIP_RAKE, 0.074, -0.0190), rk_pt(GRIP_TOP, GRIP_RAKE, 0.074, 0.0120)]
            pnl = b.profile('gchk%d' % sx, fillet(pts, 0.005), 0.0040, loc=(sx * 0.0145, 0, 0), mat=mat, round=0.0012,
                            bevel=0.0)
            c = rk_pt(GRIP_TOP, GRIP_RAKE, 0.048, -0.0035)
            hatch(b, pnl, c, 90 - GRIP_RAKE + 35, 0.0021, 18, width=0.0007)
            hatch(b, pnl, c, 90 - GRIP_RAKE - 35, 0.0021, 18, width=0.0007)
    # grip cap with a spacer line
    raked(b, 'gcap', GRIP_TOP, GRIP_RAKE, [(0.0870, 0.0192, -0.0247, 0.0297, 0.0120, 0.0110),
                                           (0.0950, 0.0186, -0.0240, 0.0290, 0.0110, 0.0100),
                                           (0.0975, 0.0170, -0.0222, 0.0272, 0.0095, 0.0085)],
          mat=cap_mat, interp=1, bevel=0.0004)
    y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.0985, -0.0030)
    b.screw('gcap_sc', (0, y, z + 0.0012), axis='-Z', r=0.0030, height=0.0010, kind='slot', mat='bare')
    y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.045, -0.0030)
    b.fx('hand_r', (0, round(y, 4), round(z, 4)), rot=(-GRIP_RAKE, 0, 0))
    return g


def wood_butt(b, secs):
    """Main butt / wrist loft. secs = [(y, top, bottom, w, rt, rb), ...] ordered rear to front."""
    L = [TB(*s) for s in secs]
    return b.loft('butt', L, mat='wood', bevel=0.0, interp=3, segs=7)


def sling_stud(b, y, z):
    b.cyl('stud', 0.0028, 0.0080, (0, y, z - 0.0010), axis='Z', mat='metal', segs=12)
    b.tube('swivel', 0.0072, 0.0050, 0.0030, (0, y, z - 0.0090), axis='X', mat='bare', segs=20)


@part(id="marksman_stock_wood", name="Walnut Stock, Butt Housing", slot="stock", fits=["marksman"], mods={},
      desc="Walnut pistol-grip stock with a raised black cheek rest, a steel cap band and a boxy steel butt housing "
           "with a vented recoil pad.")
def marksman_stock_wood(b):
    cap_band(b)
    BY = -0.2820    # rear end of the wood (inside the housing)
    butt = wood_butt(b, [(BY, 0.0215, -0.1120, 0.0400, 0.0150, 0.0120),
                         (-0.2400, 0.0215, -0.1035, 0.0410, 0.0160, 0.0130),
                         (-0.1900, 0.0205, -0.0935, 0.0400, 0.0160, 0.0130),
                         (-0.1550, 0.0170, -0.0855, 0.0380, 0.0150, 0.0120),
                         (-0.1300, 0.0050, -0.0790, 0.0345, 0.0120, 0.0100),
                         (-0.1100, -0.0100, -0.0740, 0.0320, 0.0110, 0.0100),
                         (-0.0700, -0.0130, -0.0620, 0.0305, 0.0080, 0.0100),
                         (-0.0300, -0.0130, -0.0500, 0.0330, 0.0060, 0.0090),
                         (-0.0080, -0.0128, -0.0425, 0.0375, 0.0045, 0.0080)])
    wood_grip(b)
    # raised black cheek rest
    cr = b.loft('cheek', [S(-0.2640, 0.0280, 0.0180, 0.0230, rt=0.0080, rb=0.0040),
                          S(-0.2530, 0.0360, 0.0300, 0.0225, rt=0.0130, rb=0.0040),
                          S(-0.1700, 0.0360, 0.0300, 0.0220, rt=0.0130, rb=0.0040),
                          S(-0.1420, 0.0320, 0.0220, 0.0185, rt=0.0100, rb=0.0040),
                          S(-0.1280, 0.0240, 0.0100, 0.0130, rt=0.0045, rb=0.0030)], mat='secondary', interp=3)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (-0.2400, -0.1750):
            b.screw('cr_sc%d_%d' % (sx, int(-yy * 1e4)), (sx * 0.0178, yy, 0.0150), axis=ax, r=0.0022, height=0.0009,
                    kind='hex', mat='bare')
    # boxy steel butt housing with ribs + vented recoil pad
    HY0, HY1 = -0.3340, -0.2760
    ht, hb, hw = 0.0265, -0.1175, 0.0460
    hz, hh = (ht + hb) / 2, ht - hb
    hs = b.loft('housing', [S(HY0, hw - 0.0030, hh - 0.0030, hz, r=0.0060), S(HY0 + 0.0025, hw, hh, hz, r=0.0070),
                            S(HY1 - 0.0060, hw, hh, hz, r=0.0070), S(HY1 - 0.0030, hw - 0.0020, hh - 0.0020, hz, r=0.0065),
                            S(HY1, hw - 0.0050, hh - 0.0050, hz, r=0.0060)], mat='bare', interp=1)
    ribs = []
    for i in range(9):
        z = ht - 0.0200 - i * 0.0125
        for sx in (1, -1):
            ribs.append(((0.0030, 0.0400, 0.0040), (sx * hw / 2, (HY0 + HY1) / 2 - 0.0020, z)))
    b.cut(hs, mbox(b, 'h_ribs', ribs))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for zz in (ht - 0.0090, hb + 0.0090):
            b.screw('h_sc%d_%d' % (sx, int(-zz * 1e4)), (sx * hw / 2, (HY0 + HY1) / 2 - 0.0020, zz), axis=ax, r=0.0026,
                    height=0.0010, kind='hex', mat='bare')
    # recoil pad with through vents
    pt, pb, pw = 0.0250, -0.1160, 0.0440
    pz, ph = (pt + pb) / 2, pt - pb
    pad = b.loft('pad', [S(-0.3580, pw - 0.0060, ph - 0.0060, pz, r=0.0100), S(-0.3545, pw, ph, pz, r=0.0110),
                         S(-0.3360, pw, ph, pz, r=0.0110), S(-0.3335, pw - 0.0010, ph - 0.0010, pz, r=0.0100)],
                 mat='rubber', interp=1)
    b.cut(pad, mslot(b, 'pad_v', [(0.0110, 0.0050, 0.060, (0, -0.3460, pt - 0.0150 - k * 0.0140)) for k in range(9)]))
    b.cut(pad, mbox(b, 'pad_gr', [((pw + 0.01, 0.0030, 0.0020), (0, -0.3580, pt - 0.0080 - k * 0.0070)) for k in range(19)]))
    sling_stud(b, -0.2350, -0.1040)
    b.text('t_st', 'VALDRA', 0.0034, (-0.0201, -0.2000, -0.0420), side='left')


@part(id="marksman_stock_sporter", name="Plain Walnut Sporter Stock", slot="stock", fits=["marksman"],
      mods=dict(adsTime=-0.04, mobility=0.04, recoil=0.07, spread=0.03),
      desc="Classic walnut sporter stock with a straight comb, checkered grip and a thin rubber pad. Lighter and "
           "quicker to shoulder, kicks a little harder.")
def marksman_stock_sporter(b):
    cap_band(b)
    wood_butt(b, [(-0.3300, 0.0120, -0.1080, 0.0380, 0.0120, 0.0090),
                  (-0.2700, 0.0125, -0.1000, 0.0385, 0.0125, 0.0100),
                  (-0.2000, 0.0110, -0.0900, 0.0375, 0.0125, 0.0100),
                  (-0.1500, 0.0060, -0.0820, 0.0355, 0.0120, 0.0100),
                  (-0.1200, -0.0080, -0.0760, 0.0325, 0.0110, 0.0100),
                  (-0.0700, -0.0130, -0.0620, 0.0305, 0.0080, 0.0100),
                  (-0.0300, -0.0130, -0.0500, 0.0330, 0.0060, 0.0090),
                  (-0.0080, -0.0128, -0.0425, 0.0375, 0.0045, 0.0080)])
    wood_grip(b, cap_mat='secondary')
    # black spacer + rubber pad
    b.loft('spacer', [S(-0.3345, 0.0370, 0.1190, -0.0480, r=0.0110), S(-0.3295, 0.0380, 0.1200, -0.0480, r=0.0115)],
           mat='secondary', interp=0)
    pad = b.loft('pad', [S(-0.3500, 0.0340, 0.1150, -0.0480, r=0.0100), S(-0.3470, 0.0385, 0.1205, -0.0480, r=0.0115),
                         S(-0.3345, 0.0385, 0.1205, -0.0480, r=0.0115)], mat='rubber', interp=1)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, -0.3500, 0.0050 - k * 0.0080)) for k in range(14)]))
    sling_stud(b, -0.2700, -0.1000)
    b.text('t_sp', 'VALDRA', 0.0034, (0.0, -0.2400, 0.0127), side='top')


@part(id="marksman_stock_skeleton", name="Skeleton Steel Stock", slot="stock", fits=["marksman"],
      mods=dict(mobility=0.06, adsTime=-0.06, recoil=0.10, spread=0.05),
      desc="Machined steel skeleton stock with a polymer pistol grip, a pad on the comb and a rubber butt. Light and "
           "fast, but transmits more recoil.")
def marksman_stock_skeleton(b):
    cap_band(b, L=0.0100)
    fr = side(b, 'frame', [(-0.0080, -0.0128, 0.002), (-0.1150, -0.0128, 0.010), (-0.1350, 0.0180, 0.008),
                           (-0.3150, 0.0180, 0.004), (-0.3150, -0.1080, 0.004), (-0.2950, -0.1080, 0.008),
                           (-0.1100, -0.0700, 0.020), (-0.0600, -0.0560, 0.010), (-0.0080, -0.0420, 0.002)],
              0.0300, r=0.003, mat='primary', round=0.0060, n=4)
    b.cut(fr, b.profile('win1', fillet([(-0.1500, 0.0040, 0.008), (-0.2950, 0.0040, 0.008), (-0.2950, -0.0880, 0.008),
                                        (-0.1500, -0.0560, 0.010)], 0.006), 0.06))
    b.cut(fr, b.profile('win2', fillet([(-0.0850, -0.0250, 0.004), (-0.1300, -0.0250, 0.006), (-0.1300, -0.0520, 0.006)],
                                       0.004), 0.06))
    b.cut(fr, mslot(b, 'fr_sl', [(0.020, 0.0040, 0.06, (0, -0.170 - i * 0.030, 0.0110)) for i in range(4)]))
    for sx in (1, -1):
        b.screw('fr_sc%d' % sx, (sx * 0.0150, -0.0600, -0.0300), axis='X' if sx > 0 else '-X', r=0.0024,
                height=0.0010, kind='hex', mat='bare')
    # comb pad
    b.loft('comb', [S(-0.2950, 0.0260, 0.0090, 0.0220, rt=0.0060, rb=0.0020),
                    S(-0.2850, 0.0320, 0.0120, 0.0230, rt=0.0080, rb=0.0020),
                    S(-0.1600, 0.0320, 0.0120, 0.0230, rt=0.0080, rb=0.0020),
                    S(-0.1450, 0.0260, 0.0080, 0.0210, rt=0.0050, rb=0.0020)], mat='rubber', interp=1)
    # polymer grip
    raked(b, 'grip', GRIP_TOP, GRIP_RAKE, GRIP_S, mat='secondary', interp=2)
    for sx in (1, -1):
        pts = [rk_pt(GRIP_TOP, GRIP_RAKE, 0.022, 0.0100), rk_pt(GRIP_TOP, GRIP_RAKE, 0.022, -0.0190),
               rk_pt(GRIP_TOP, GRIP_RAKE, 0.078, -0.0190), rk_pt(GRIP_TOP, GRIP_RAKE, 0.078, 0.0100)]
        pnl = b.profile('gpnl%d' % sx, fillet(pts, 0.004), 0.0050, loc=(sx * 0.0145, 0, 0), mat='rubber', round=0.0012,
                        bevel=0.0)
        c = rk_pt(GRIP_TOP, GRIP_RAKE, 0.050, -0.004)
        hatch(b, pnl, c, 90 - GRIP_RAKE + 45, 0.0024, 16, width=0.0008)
        hatch(b, pnl, c, 90 - GRIP_RAKE - 45, 0.0024, 16, width=0.0008)
    raked(b, 'gbase', GRIP_TOP, GRIP_RAKE, [(0.0860, 0.0200, -0.0262, 0.0312, 0.0130, 0.0120),
                                            (0.0950, 0.0210, -0.0270, 0.0322, 0.0130, 0.0120),
                                            (0.0985, 0.0190, -0.0250, 0.0300, 0.0110, 0.0100)],
          mat='secondary', interp=1, bevel=0.0004)
    y, z = rk_pt(GRIP_TOP, GRIP_RAKE, 0.045, -0.0030)
    b.fx('hand_r', (0, round(y, 4), round(z, 4)), rot=(-GRIP_RAKE, 0, 0))
    # butt plate + pad
    side(b, 'bplate', [(-0.3140, 0.0200), (-0.3220, 0.0200), (-0.3220, -0.1100), (-0.3140, -0.1100)], 0.0380,
         r=0.003, mat='metal', round=0.0050)
    pad = side(b, 'pad', [(-0.3220, 0.0195), (-0.3380, 0.0205, 0.006), (-0.3400, -0.1050, 0.006),
                          (-0.3300, -0.1120, 0.004), (-0.3220, -0.1095)], 0.0400, r=0.003, mat='rubber', round=0.0060)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, -0.3400, 0.0100 - i * 0.0110)) for i in range(11)]))
    b.cyl('qd', 0.0062, 0.0310, (0, -0.2950, -0.0950), axis='X', mat='metal', segs=20)
    b.cyl('qd_in', 0.0030, 0.0316, (0, -0.2950, -0.0950), axis='X', mat='secondary', segs=10)
    b.text('t_sk', 'VALDRA', 0.0030, (0.0151, -0.2200, 0.0110), side='right')


# ============================================================================ magazines
MW = 0.0300     # body width (magwell inner 31.5 mm)
MD = 0.0420     # front/back half depth (inner 87 mm)


def box_mag(b, n, L):
    """Chunky double-stack box magazine with a flat front. Origin = top centre (feed lips), body down -Z for L."""
    body = b.profile('body', fillet([(-MD, -L, 0.004), (MD, -L, 0.0015), (MD, -0.0040, 0.0015), (-MD, -0.0040, 0.004)],
                                    0.003), MW, mat='metal', round=0.0030)
    b.cut(body, b.box('hollow', (MW - 0.0026, 2 * MD - 0.0034, L), (0, 0, -L / 2 + 0.0035)))
    for sx in (1, -1):
        side(b, 'lip%d' % sx, [(0.0220, -0.0090), (0.0220, -0.0040, 0.002), (0.0140, -0.0012, 0.003), (-0.0380, -0.0012, 0.001),
                               (-0.0400, -0.0090)], 0.0028, r=0.001, x=sx * 0.0122, mat='metal', round=0.0009, n=2)
    # stamped side ribs, a reinforcing plate on the flat front face, rear spine
    zs = [-0.0240 - i * 0.0200 for i in range(int((L - 0.030) / 0.020) + 1)]
    for k, z in enumerate(zs):
        if z < -L + 0.016:
            break
        side(b, 'rib%d' % k, rrect(-MD + 0.006, MD - 0.008, z - 0.0022, z + 0.0022, 0.0018), MW + 0.0016,
             round=0.0007, n=2, mat='metal')
    b.box('front_plate', (MW - 0.0060, 0.0016, L - 0.022), (0, MD + 0.0004, -L / 2 - 0.004), mat='metal', bevel=0.0004)
    side(b, 'spine_r', rrect(-MD - 0.0012, -MD + 0.0020, -L + 0.008, -0.010, 0.001), 0.0110, mat='metal', round=0.0012, n=2)
    # witness holes on the left
    holes = []
    for i in range(1, n + 1):
        z = -0.0072 - i * 0.0058
        if z > -L + 0.012:
            holes.append((0.0020, 0.0060, (-MW / 2, -0.0300, z)))
    if holes:
        b.cut(body, mcyl(b, 'witness', holes, segs=10))
    # baseplate (flared, grooved) with a pull tab at the rear
    bp = side(b, 'base', [(-MD - 0.0030, -L + 0.0030), (MD + 0.0025, -L + 0.0030), (MD + 0.0030, -L - 0.0070, 0.003),
                          (-MD - 0.0030, -L - 0.0070, 0.003)], MW + 0.0050, r=0.002, mat='secondary', round=0.0025)
    b.cut(bp, mbox(b, 'base_gr', [((MW + 0.010, 0.0016, 0.0035), (0, -0.024 + i * 0.008, -L - 0.0070)) for i in range(7)]))
    side(b, 'pull', [(-MD - 0.0010, -L - 0.0030), (-MD - 0.0110, -L - 0.0020, 0.003), (-MD - 0.0120, -L - 0.0085, 0.003),
                     (-MD - 0.0010, -L - 0.0085)], MW - 0.0040, r=0.002, mat='secondary', round=0.0020)
    b.text('t_cnt', str(n), 0.0050, (MW / 2 + 0.0008 + 0.0003, 0.020, -L + 0.0110), side='right')
    b.text('t_mcal', '8.6', 0.0026, (-(MW / 2 + 0.0008 + 0.0003), 0.018, -L + 0.0110), side='left')
    for i in range(n):
        x = 0.0054 if i % 2 == 0 else -0.0054
        z = -0.0072 - i * 0.0058
        cartridge(b, i, (x, -RND_LEN / 2, z), segs=12 if i < 4 else 10)


@part(id="marksman_mag_5", name="5-Round Magazine", slot="magazine", fits=["marksman"], mods={},
      props=dict(magSize=5, reloadTime=2.6, visibleRounds=5),
      desc="Steel 5-round box magazine with a flat front plate. Sits low for prone work.")
def marksman_mag_5(b):
    box_mag(b, 5, 0.0680)


@part(id="marksman_mag_8", name="8-Round Magazine", slot="magazine", fits=["marksman"],
      mods=dict(mobility=-0.03, adsTime=0.03), props=dict(magSize=8, reloadTime=2.9, visibleRounds=8),
      desc="Steel 8-round box magazine. A bit more weight hanging under the action.")
def marksman_mag_8(b):
    box_mag(b, 8, 0.0820)


@part(id="marksman_mag_12", name="12-Round Magazine", slot="magazine", fits=["marksman"],
      mods=dict(mobility=-0.06, adsTime=0.05), props=dict(magSize=12, reloadTime=3.3, visibleRounds=12),
      desc="Extended steel 12-round box. Fewer reloads, snags on rests and slows the rifle.")
def marksman_mag_12(b):
    box_mag(b, 12, 0.1020)


# ============================================================================ additional stock / magazine
def knurl(b, name, c, r, length, n=24, axis='X', mat='metal', node=None):
    """Ring of small ribs around a knob edge. c = knob centre, axis = the knob's axis ('X', 'Y' or 'Z')."""
    bx = []
    for i in range(n):
        a = 2 * math.pi * i / n
        s, co, d = r * math.sin(a), r * math.cos(a), math.degrees(a)
        if axis == 'X':
            bx.append(((length, 0.0012, 0.0010), (c[0], c[1] + s, c[2] + co), (-d, 0, 0)))
        elif axis == 'Y':
            bx.append(((0.0012, length, 0.0010), (c[0] + s, c[1], c[2] + co), (0, d, 0)))
        else:
            bx.append(((0.0012, 0.0010, length), (c[0] + s, c[1] + co, c[2]), (0, 0, -d)))
    return mbox(b, name, bx, mat=mat, bevel=0, node=node)


@part(id="marksman_stock_precision", name="Adjustable Precision Stock", slot="stock", fits=["marksman"],
      mods=dict(recoil=-0.08, spread=-0.06, adsTime=0.06, mobility=-0.05),
      desc="Alloy chassis stock with a cheek riser on locking posts, a butt plate on guide rods with a length-of-pull "
           "wheel and a rear monopod. Fits the shooter exactly and steadies the rifle, but it is heavy and slow to mount.")
def marksman_stock_precision(b):
    cap_band(b)
    body = b.loft('butt', [TB(*s) for s in [(-0.2900, 0.0070, -0.1040, 0.0350, 0.0080, 0.0080),
                                            (-0.2850, 0.0090, -0.1060, 0.0380, 0.0100, 0.0100),
                                            (-0.2300, 0.0090, -0.0990, 0.0380, 0.0100, 0.0100),
                                            (-0.1700, 0.0080, -0.0870, 0.0370, 0.0100, 0.0100),
                                            (-0.1380, 0.0010, -0.0790, 0.0345, 0.0100, 0.0100),
                                            (-0.1150, -0.0120, -0.0730, 0.0320, 0.0090, 0.0100),
                                            (-0.0700, -0.0130, -0.0620, 0.0305, 0.0080, 0.0100),
                                            (-0.0300, -0.0130, -0.0500, 0.0330, 0.0060, 0.0090),
                                            (-0.0080, -0.0128, -0.0425, 0.0375, 0.0045, 0.0080)]],
                  mat='primary', bevel=0.0, interp=2, segs=6)
    # machined side pockets with three raked lightening slots through the web
    PKX = 0.0165
    for sx in (1, -1):
        b.cut(body, b.profile('pk%d' % sx, fillet([(-0.1500, -0.0240), (-0.2720, -0.0240), (-0.2720, -0.0900),
                                                   (-0.1500, -0.0700)], 0.008), 0.0060, loc=(sx * (PKX + 0.0030), 0, 0)))
    b.cut(body, mslot(b, 'web_sl', [(0.0300, 0.0100, 0.060, (0, -0.2000 - i * 0.0260, -0.0590), (60, 0, 0))
                                    for i in range(3)]))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy, zz in ((-0.0600, -0.0300), (-0.1000, -0.0420)):
            b.screw('ch_sc%d_%d' % (sx, int(-yy * 1e4)), (sx * 0.0146, yy, zz), axis=ax, r=0.0024, height=0.0016,
                    kind='hex', mat='bare')
    b.text('t_pr', 'VALDRA  PRC', 0.0030, (PKX + 0.0001, -0.2050, -0.0330), side='right')
    wood_grip(b, mat='secondary', cap_mat='metal')
    # cheek riser on two locking posts
    b.loft('cheek', [S(-0.2760, 0.0260, 0.0120, 0.0320, rt=0.0060, rb=0.0030),
                     S(-0.2650, 0.0350, 0.0180, 0.0315, rt=0.0110, rb=0.0040),
                     S(-0.1650, 0.0350, 0.0180, 0.0310, rt=0.0110, rb=0.0040),
                     S(-0.1450, 0.0300, 0.0130, 0.0285, rt=0.0080, rb=0.0030),
                     S(-0.1350, 0.0220, 0.0070, 0.0255, rt=0.0030, rb=0.0030)], mat='secondary', interp=2)
    for k, py in enumerate((-0.1850, -0.2500)):
        b.cyl('post%d' % k, 0.0045, 0.0230, (0, py, 0.0135), axis='Z', mat='bare', segs=16)
        b.tube('post_col%d' % k, 0.0078, 0.0044, 0.0050, (0, py, 0.0105), axis='Z', mat='metal', segs=20)
        for sx, ax in ((1, 'X'), (-1, '-X')):
            b.screw('cr_sc%d_%d' % (sx, k), (sx * 0.0173, py, 0.0265), axis=ax, r=0.0022, height=0.0010, kind='hex',
                    mat='bare')
    KC = (0.0215, -0.2175, -0.0110)
    b.cyl('riser_knob', 0.0080, 0.0070, KC, axis='X', mat='metal', segs=24, bevel=0.0005)
    knurl(b, 'riser_knurl', KC, 0.0080, 0.0056, n=16, axis='X')
    b.cyl('riser_knob_cap', 0.0036, 0.0020, (0.0255, KC[1], KC[2]), axis='X', mat='bare', segs=16)
    b.cyl('qd', 0.0062, 0.0030, (-0.0185, -0.2175, -0.0110), axis='X', mat='metal', segs=20, bevel=0.0004)
    b.cyl('qd_in', 0.0030, 0.0034, (-0.0188, -0.2175, -0.0110), axis='X', mat='secondary', segs=12)
    # butt plate on two guide rods, length-of-pull wheel on a centre screw
    for k, zz in enumerate((-0.0120, -0.0860)):
        b.cyl('rod%d' % k, 0.0040, 0.0320, (0, -0.3000, zz), mat='bare', segs=16)
        b.cyl('rod_boss%d' % k, 0.0070, 0.0050, (0, -0.3100, zz), mat='metal', segs=20, bevel=0.0005)
        b.cyl('rod_bush%d' % k, 0.0064, 0.0040, (0, -0.2905, zz), mat='metal', segs=20, bevel=0.0005)
    b.cyl('lop_screw', 0.0030, 0.0320, (0, -0.3000, -0.0490), mat='metal', segs=14)
    WC = (0, -0.3010, -0.0490)
    b.cyl('lop_wheel', 0.0130, 0.0064, WC, mat='metal', segs=28, bevel=0.0005)
    knurl(b, 'lop_knurl', WC, 0.0130, 0.0052, n=22, axis='Y')
    side(b, 'bplate', [(-0.3120, 0.0220), (-0.3200, 0.0220), (-0.3200, -0.1100), (-0.3120, -0.1100)], 0.0380,
         r=0.003, mat='metal', round=0.0050)
    pad = side(b, 'pad', [(-0.3200, 0.0215), (-0.3360, 0.0225, 0.006), (-0.3380, -0.1050, 0.006),
                          (-0.3280, -0.1120, 0.004), (-0.3200, -0.1095)], 0.0400, r=0.003, mat='rubber', round=0.0060)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, -0.3380, 0.0120 - i * 0.0110)) for i in range(11)]))
    # rear monopod (retracted): housing, knurled lock ring, leg and rubber foot
    MY = -0.2640
    b.lathe('mono_house', [(0.0, 0.0090), (0.0170, 0.0090), (0.0190, 0.0075)], loc=(0, MY, -0.1020), axis='Z',
            rot=(180, 0, 0), mat='primary', segs=24)
    b.cyl('mono_ring', 0.0112, 0.0054, (0, MY, -0.1240), axis='Z', mat='metal', segs=24, bevel=0.0005)
    knurl(b, 'mono_knurl', (0, MY, -0.1240), 0.0112, 0.0042, n=18, axis='Z')
    b.cyl('mono_leg', 0.0050, 0.0160, (0, MY, -0.1340), axis='Z', mat='bare', segs=16)
    b.lathe('mono_foot', [(0.0, 0.0060), (0.0020, 0.0092), (0.0060, 0.0092), (0.0080, 0.0070)], loc=(0, MY, -0.1400),
            axis='Z', rot=(180, 0, 0), mat='rubber', segs=24)


def poly_mag(b, n, L):
    """Polymer double-stack magazine: slim upper body inside the magwell, thicker over-moulded lower body with a
    stop shoulder, grip pockets, a round-count window on the right and a rubber bumper base."""
    LW, LD = MW + 0.0030, 2 * MD + 0.0020        # lower body (below the magwell mouth)
    body = zloft(b, 'body', [dict(z=-L, w=LW - 0.0010, d=LD - 0.0010, r=0.0050),
                             dict(z=-L + 0.0030, w=LW, d=LD, r=0.0055),
                             dict(z=-0.0445, w=LW, d=LD, r=0.0055),
                             dict(z=-0.0415, w=MW, d=2 * MD, r=0.0040),
                             dict(z=-0.0040, w=MW, d=2 * MD, r=0.0040)], yc=0.0, mat='secondary', bevel=0.0006, interp=0)
    b.cut(body, b.box('hollow', (MW - 0.0030, 2 * MD - 0.0040, L), (0, 0, -L / 2 + 0.0035)))
    b.cut(body, b.box('catch', (0.0120, 0.0040, 0.0050), (0, -MD, -0.0300), bevel=0))
    for sx in (1, -1):
        side(b, 'lip%d' % sx, [(0.0220, -0.0090), (0.0220, -0.0040, 0.002), (0.0140, -0.0012, 0.003), (-0.0380, -0.0012, 0.001),
                               (-0.0400, -0.0090)], 0.0028, r=0.001, x=sx * 0.0122, mat='metal', round=0.0009, n=2)
    # grip pockets on the lower body (right side leaves room for the window)
    zs = []
    z = -0.0530
    while z > -L + 0.0100:
        zs.append(z)
        z -= 0.0105
    pk = []
    for z in zs:
        pk += [(0.0125, 0.0070, 0.0020, (-LW / 2, y, z)) for y in (-0.0300, -0.0150, 0.0, 0.0150, 0.0300)]
        pk += [(0.0125, 0.0070, 0.0020, (LW / 2, y, z)) for y in (-0.0080, 0.0070, 0.0220)]
    b.cut(body, mslot(b, 'pockets', pk, segs=4))
    # round-count window (right, over the case heads) with a smoked pane and index ticks
    WZ0, WZ1 = -0.0480, -L + 0.0100
    wz, wl = (WZ0 + WZ1) / 2, WZ0 - WZ1
    b.cut(body, mslot(b, 'wcut', [(wl, 0.0070, 0.0100, (LW / 2, -0.0290, wz), (90, 0, 0))]))
    mslot(b, 'window', [(wl + 0.0010, 0.0080, 0.0010, (LW / 2 - 0.0020, -0.0290, wz), (90, 0, 0))], mat='window')
    mbox(b, 'ticks', [((0.0006, 0.0030, 0.0008), (LW / 2 + 0.0002, -0.0225, WZ0 - 0.0040 - k * 0.0116))
                      for k in range(int((wl - 0.006) / 0.0116) + 1)], mat='mark', bevel=0)
    # front and rear spines, stop shoulder ribs
    side(b, 'spine_f', rrect(LD / 2 - 0.0012, LD / 2 + 0.0012, -L + 0.0080, -0.0480, 0.001), 0.0120, mat='secondary',
         round=0.0012, n=2)
    side(b, 'spine_r', rrect(-LD / 2 - 0.0012, -LD / 2 + 0.0012, -L + 0.0080, -0.0480, 0.001), 0.0120, mat='secondary',
         round=0.0012, n=2)
    # rubber bumper base, steel lock plate with a release button, pull tab
    bp = side(b, 'base', [(-MD - 0.0040, -L + 0.0020), (MD + 0.0040, -L + 0.0020), (MD + 0.0045, -L - 0.0090, 0.004),
                          (-MD - 0.0040, -L - 0.0090, 0.004)], LW + 0.0050, r=0.002, mat='rubber', round=0.0030)
    b.cut(bp, mbox(b, 'base_gr', [((LW + 0.010, 0.0016, 0.0035), (0, -0.032 + i * 0.008, -L - 0.0090)) for i in range(9)]))
    b.loft('lock_plate', [dict(y=-MD - 0.0030, w=LW + 0.0020, h=0.0026, z=-L + 0.0030, r=0.0010),
                          dict(y=MD + 0.0030, w=LW + 0.0020, h=0.0026, z=-L + 0.0030, r=0.0010)], mat='metal',
           bevel=0.0004, interp=0)
    b.cyl('base_btn', 0.0030, 0.0016, (0, 0.0, -L - 0.0092), axis='Z', mat='bare', segs=14)
    side(b, 'pull', [(-MD - 0.0020, -L - 0.0020), (-MD - 0.0120, -L - 0.0010, 0.003), (-MD - 0.0130, -L - 0.0085, 0.003),
                     (-MD - 0.0020, -L - 0.0085)], MW - 0.0040, r=0.002, mat='rubber', round=0.0020)
    b.text('t_cnt', str(n), 0.0050, (LW / 2 + 0.0003, 0.0330, -0.0500), side='right')
    b.text('t_mcal', '8.6 LR', 0.0024, (-(MW / 2 + 0.0003), 0.0150, -0.0340), side='left')
    for i in range(n):
        x = 0.0054 if i % 2 == 0 else -0.0054
        z = -0.0072 - i * 0.0058
        cartridge(b, i, (x, -RND_LEN / 2, z), segs=12 if i < 4 else 10)


@part(id="marksman_mag_10_poly", name="10-Round Polymer Magazine", slot="magazine", fits=["marksman"],
      mods=dict(mobility=-0.04, adsTime=0.04), props=dict(magSize=10, reloadTime=3.1, visibleRounds=10),
      desc="Polymer 10-round magazine with a round-count window, grip pockets and a rubber bumper base. Two more "
           "rounds than the steel eight for a little more bulk and a slower change.")
def marksman_mag_10_poly(b):
    poly_mag(b, 10, 0.0880)
