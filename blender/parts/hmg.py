"""HMG platform (group `hmg`): the Korvath KH-50 "Anvil", a man-carried heavy machine gun in 13.2x92 mm (fictional).

Receiver datum (origin = bore axis at the front face of the receiver, body to -Y):
    body        y [-0.460, 0]   z [-0.044, +0.040]   70 mm wide; trunnion block y [-0.045, 0] is 76 mm wide
    feed cover  y [-0.335, -0.085]  z [+0.038, +0.062], hinged at the front; rail base z = 0.062, rail top z = 0.0715
    feed tray   left side, cartridges ride at z = +0.024, case heads at y = -0.249 (belt centred on y = -0.190)
    belt mount  socket (0, -0.190, -0.044) on the flat underside; containers hang below, offset to the left
    trigger     housing y [-0.456, -0.292] down to z = -0.060; ar_grip socket (0, -0.385, -0.060)
    stock       socket (0, -0.460, 0)
Barrel shrouds: 66 x 68 mm rounded section centred on the bore, 28 mm bore; barrels stay under r = 26 mm inside them.
`fx hand_l` lives on the two shrouds only (the app takes the first marker it finds, so the receiver has none).
"""
import math
import bmesh
from mathutils import Vector
from lib import part, _xf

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


def mcyl(b, name, cyls, mat='metal', segs=12, bevel=0.0, node=None, rot=(0, 90, 0)):
    """Many cylinders in one mesh (X axis by default; rot=(-90,0,0) for Y, (0,0,0) for Z). cyls = [(r, length, loc)]."""
    bm = bmesh.new()
    for r, ln, loc in cyls:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=ln)
        bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def heads(b, name, items, mat='metal', rot=(0, 90, 0)):
    """Cheap hex bolt heads / rivets: [(r, height, loc)], standing along X (rot=(0,0,0) for Z)."""
    return mcyl(b, name, items, mat=mat, segs=6, bevel=0.0, rot=rot)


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


def radial(a, r, y):
    """(loc, rot) for an mslot whose depth points radially out of the bore axis at angle a (0 = top, 90 = right)."""
    ra = math.radians(a)
    return (r * math.sin(ra), y, r * math.cos(ra)), (0, a + 90, 0)


def ycyl(b, name, r, p0, p1, mat='metal', segs=16, bevel=0.0005, node=None):
    """Cylinder between two points in the YZ plane (x taken from p0). p = (x, y, z)."""
    dy, dz = p1[1] - p0[1], p1[2] - p0[2]
    ln = math.hypot(dy, dz)
    a = math.degrees(math.atan2(dz, dy))
    c = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2)
    return b.cyl(name, r, ln, c, axis='Y', rot=(a, 0, 0), mat=mat, segs=segs, bevel=bevel, node=node)


def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


# ============================================================================ datum
RX_L = 0.460
HW = 0.035                       # half width of the receiver body
RX_BOT, RX_TOP = -0.044, 0.040
RX_ZC, RX_H = (RX_TOP + RX_BOT) / 2, RX_TOP - RX_BOT
YM = -0.190                      # centre of the feed port / belt mount
FEED_Z = 0.024                   # cartridge axis in the feed tray
COV_TOP = 0.062
RAIL_TOP = COV_TOP + 0.0095
GRIP = (0, -0.385, -0.060)

# 13.2x92 cartridge, axis along +Y from the case head (0) to the bullet tip (0.118)
CASE = [(0.0, 0.0098), (0.0020, 0.0098), (0.0022, 0.0082), (0.0042, 0.0082), (0.0050, 0.0100),
        (0.0700, 0.0094), (0.0780, 0.0068), (0.0900, 0.0068)]
BULLET = [(0.0890, 0.0061), (0.0990, 0.0061), (0.1090, 0.0043), (0.1160, 0.0018), (0.1180, 0.0005)]

# ---------------------------------------------------------------- belt geometry (container-local)
# Container origin = receiver socket (0, YM, RX_BOT). Cartridges lie along Y, case heads at local y = B_HEAD.
# The belt starts in the feed tray (x -0.008), leaves through the left feed port, arcs down the left side of the
# receiver and drops vertically (x = B_XV) into the container.
B_HEAD = -0.059
B_Z = FEED_Z - RX_BOT            # 0.068
B_ARC = 0.022
B_PITCH = 0.0210
B_S1 = 0.027                     # straight run from the tray to the receiver's left face
B_XV = -HW - B_ARC               # -0.057
BOX_PATH = [('line', B_S1), ('arc', B_ARC, 90.0), ('line', 0.140)]
CHUTE_PATH = [('line', B_S1), ('arc', B_ARC, 90.0), ('line', 0.052), ('arc', 0.075, -52.0), ('line', 0.046)]


def belt_path(segs, ds=0.0005):
    """Integrate a path in the XZ plane. Heading phi: 0 = toward -X, 90 = straight down. Returns [(x, z, phi)] per ds."""
    x, z, phi = -0.008, B_Z, 0.0
    out = [(x, z, phi)]
    for sg in segs:
        if sg[0] == 'line':
            n = max(1, int(round(sg[1] / ds))); step = sg[1] / n; k = 0.0
        else:
            ln = sg[1] * abs(math.radians(sg[2]))
            n = max(1, int(round(ln / ds))); step = ln / n; k = math.radians(sg[2]) / n
        for _ in range(n):
            pm = phi + k / 2
            x -= math.cos(pm) * step
            z -= math.sin(pm) * step
            phi += k
            out.append((x, z, phi))
    return out


def belt_at(path, s, ds=0.0005):
    x, z, phi = path[min(len(path) - 1, int(round(s / ds)))]
    return x, z, -math.cos(phi), -math.sin(phi)


def belt_rounds(b, n, segs=BOX_PATH):
    """Linked cartridges, round_0 in the feed tray. Each link travels with its round (same node)."""
    path = belt_path(segs)
    for i in range(n):
        node = 'round_%d' % i
        x, z, tx, tz = belt_at(path, i * B_PITCH)
        b.lathe('case%d' % i, CASE, loc=(x, B_HEAD, z), mat='brass', segs=12, node=node)
        b.lathe('bul%d' % i, BULLET, loc=(x, B_HEAD, z), mat='copper', segs=12, node=node)
        for k, yy in enumerate((0.020, 0.054)):
            b.tube('lk%d_%d' % (i, k), 0.0112, 0.0096, 0.0130, (x, B_HEAD + yy, z), mat='metal', segs=12, bevel=0,
                   node=node)
        ox, oz = tz, -tx                       # outer side of the belt (up in the tray, away from the gun on the drop)
        th = math.degrees(math.atan2(-tz, tx))
        b.box('lks%d' % i, (B_PITCH * 0.80, 0.047, 0.0016),
              (x + tx * B_PITCH * 0.5 + ox * 0.0100, B_HEAD + 0.037, z + tz * B_PITCH * 0.5 + oz * 0.0100),
              rot=(0, th, 0), mat='metal', bevel=0.0003, node=node)


def belt_adapter(b, mat='metal'):
    """Latch plate that slides between the receiver's mount rails (local z [-0.010, 0])."""
    ad = b.loft('adapter', [S(-0.070, 0.040, 0.010, 0.002, -0.005), S(0.070, 0.040, 0.010, 0.002, -0.005)], mat=mat,
                bevel=0.0006, interp=0)
    b.cut(ad, mbox(b, 'ad_gr', [((0.050, 0.0024, 0.0020), (0, -0.056 + i * 0.0070, 0.0)) for i in range(4)]))
    b.box('ad_latch', (0.018, 0.010, 0.012), (0, 0.072, -0.007), mat='metal', bevel=0.0010)
    b.box('ad_latch_t', (0.012, 0.005, 0.004), (0, 0.078, -0.0115), mat='bare', bevel=0.0008)


def belt_spout(b, ztop, zbot, mat='metal'):
    """Open-topped sleeve around the vertical belt run, with a roller on the gun side."""
    zc, h = (ztop + zbot) / 2, ztop - zbot
    walls = [((0.0030, 0.138, h), (B_XV - 0.0150, 0, zc)), ((0.0030, 0.138, h), (B_XV + 0.0150, 0, zc)),
             ((0.0330, 0.0030, h), (B_XV, 0.0690, zc)), ((0.0330, 0.0030, h), (B_XV, -0.0690, zc))]
    mbox(b, 'spout', walls, mat=mat, bevel=0.0008)
    b.cyl('spout_roll', 0.0030, 0.130, (B_XV + 0.0150, 0, ztop), axis='Y', mat='bare', segs=12, bevel=0.0004)


# ============================================================================ receiver
@part(id="hmg_receiver", name="Korvath KH-50 Anvil Receiver", slot="receiver",
      base={"class": "lmg", "action": "auto", "feed": "belt", "damage": 46, "fireRate": 550, "recoil": 1.7,
            "spread": 2.6, "adsSpread": 0.14, "adsTime": 0.55, "mobility": 0.6, "range": 140, "velocity": 890,
            "loudness": 1.4, "modes": ["auto"], "caliber": "13.2x92"},
      props={"platform": "HMG", "boltTravel": 0.07},
      desc="Riveted heavy machine gun receiver with a hinged top feed cover, left-hand belt feed and a side "
           "charging handle: slow, loud and very hard to stop.")
def hmg_receiver(b):
    sec = dict(w=2 * HW, h=RX_H, z=RX_ZC, rt=0.0085, rb=0.0050)
    body = b.loft('body', [dict(sec, y=-0.4500, w=2 * HW - 0.004, h=RX_H - 0.004), dict(sec, y=-0.4465),
                           dict(sec, y=-0.2500), dict(sec, y=-0.0480), dict(sec, y=-0.0440, w=2 * HW - 0.003)],
                  bevel=0.0008, interp=1)
    # ---------------- trunnion block (front) and back plate (rear): heavier forgings pinned to the box
    TW, TH = 0.076, 0.092
    tsec = dict(w=TW, h=TH, z=RX_ZC, rt=0.0110, rb=0.0070)
    trun = b.loft('trunnion', [dict(tsec, y=-0.0500, w=TW - 0.005, h=TH - 0.005), dict(tsec, y=-0.0460),
                               dict(tsec, y=-0.0200), dict(tsec, y=-0.0200),
                               dict(y=-0.0090, w=0.0730, h=0.0760, z=0.0, rt=0.0225, rb=0.0225),
                               dict(y=0.0, w=0.0720, h=0.0740, z=0.0, rt=0.0230, rb=0.0230)],
                  bevel=0.0010, interp=0)
    b.loft('nose_band', [dict(y=-0.0165, w=0.0775, h=0.0810, z=-0.0003, r=0.0245),
                         dict(y=-0.0105, w=0.0765, h=0.0795, z=0.0, r=0.0245)], mat='metal', bevel=0.0, interp=0, segs=5)
    b.box('data_plate', (0.0016, 0.1100, 0.0160), (-HW - 0.0004, -0.3650, 0.0190), mat='metal', bevel=0.0008)
    heads(b, 'dp_riv', [(0.0016, 0.0030, (-HW - 0.0008, yy, 0.0190)) for yy in (-0.4140, -0.3160)])
    mbox(b, 'vent_dark', [((0.0020, 0.0200, 0.0056), (sx * (HW - 0.0062), -0.4150 + i * 0.0260, -0.0230))
                          for i in range(4) for sx in (1, -1)], mat='metal', bevel=0)
    b.loft('deck', [S(-0.0780, 0.0300, 0.0080, 0.0030, 0.0440), S(-0.0700, 0.0360, 0.0120, 0.0040, 0.0470),
                    S(-0.0260, 0.0360, 0.0120, 0.0040, 0.0470), S(-0.0200, 0.0300, 0.0080, 0.0030, 0.0450)],
           bevel=0.0006, interp=0)
    heads(b, 'deck_sc', [(0.0026, 0.0012, (sx * 0.0120, yy, 0.0534)) for sx in (1, -1) for yy in (-0.062, -0.034)],
          rot=(0, 0, 0))
    mbox(b, 'belly', [((0.0740, 0.1740, 0.0050), (0, -0.3610, -0.0425)), ((0.0740, 0.0560, 0.0050), (0, -0.0800, -0.0425))],
         mat='primary', bevel=0.0010)
    mbox(b, 'top_flange', [((0.0040, 0.1020, 0.0050), (sx * HW, -0.3920, 0.0365)) for sx in (1, -1)] +
         [((0.0030, 0.0070, 0.0640), (-HW - 0.0005, -0.2690, -0.0100))], mat='primary', bevel=0.0010)
    b.cut(trun, mslot(b, 'tr_rec', [(0.056, 0.022, 0.0030, (sx * TW / 2, -0.0330, -0.0060), (90, 0, 0)) for sx in (1, -1)]))
    bp = dict(w=0.074, h=0.088, z=RX_ZC, rt=0.0100, rb=0.0065)
    b.loft('backplate', [dict(bp, y=-0.4600, w=0.070, h=0.084), dict(bp, y=-0.4570), dict(bp, y=-0.4480),
                         dict(bp, y=-0.4450, w=0.070, h=0.084)], mat='metal', bevel=0.0008, interp=0)
    mcyl(b, 'bp_pins', [(0.0032, 0.0760, (0, -0.4525, z)) for z in (0.0260, -0.0300)], mat='bare', segs=14)

    # ---------------- left: feed port; right: link exit, ejection port, charging slot
    b.cut(body, b.box('feed_pk', (0.040, 0.144, 0.036), (-0.016, YM, 0.028), bevel=0))
    b.cut(body, b.profile('link_pk', rrect(-0.2150, -0.1650, 0.0120, 0.0340, 0.0030), 0.024, loc=(HW, 0, 0)))
    b.cut(body, b.profile('ej_pk', rrect(-0.2550, -0.1250, -0.0360, -0.0120, 0.0040), 0.020, loc=(HW, 0, 0)))
    CH_Y, CH_Z = -0.062, 0.0140
    b.cut(body, mslot(b, 'ch_slot', [(0.098, 0.0085, 0.014, (HW, -0.1010, CH_Z))]))
    # recessed rear side panels (both sides)
    b.cut(body, b.profile('pnl_r', rrect(-0.4360, -0.2800, -0.0330, 0.0290, 0.0050), 0.0026, loc=(HW, 0, 0)))
    b.cut(body, b.profile('pnl_l', rrect(-0.4360, -0.2760, -0.0330, 0.0060, 0.0050), 0.0026, loc=(-HW, 0, 0)))
    b.cut(body, mslot(b, 'pnl_vent', [(0.020, 0.0060, 0.012, (sx * (HW - 0.0012), -0.4150 + i * 0.0260, -0.0230), (0, 0, 0))
                                      for i in range(4) for sx in (1, -1)], segs=3))
    # long stamped grooves on the front half
    b.cut(body, mslot(b, 'grooves', [(0.058, 0.0024, 0.0024, (-HW, -0.0840, 0.0200)),
                                     (0.058, 0.0024, 0.0024, (-HW, -0.0840, -0.0060))]))
    # ---------------- feed tray, guides, feed roller (inside the left port)
    b.box('tray', (0.038, 0.140, 0.0030), (-0.0160, YM, 0.0108), mat='metal', bevel=0.0005)
    mbox(b, 'tray_guides', [((0.034, 0.0040, 0.0100), (-0.0170, YM - 0.0680, 0.0180)),
                            ((0.034, 0.0040, 0.0100), (-0.0170, YM + 0.0680, 0.0180)),
                            ((0.0040, 0.0500, 0.0180), (0.0020, YM, 0.0220))], mat='metal', bevel=0.0004)
    b.cyl('feed_roll', 0.0033, 0.1400, (-HW - 0.0008, YM, 0.0100), axis='Y', mat='bare', segs=14, bevel=0.0004)
    mbox(b, 'roll_ears', [((0.0060, 0.0040, 0.0100), (-HW - 0.0005, YM + sy * 0.0720, 0.0100)) for sy in (1, -1)],
         mat='metal', bevel=0.0008)
    # ---------------- feed cover (hinged at the front) with skirt, ribs, rail and rear latch
    cz, ch = (COV_TOP + 0.038) / 2, COV_TOP - 0.038
    cs = dict(w=0.0740, h=ch, z=cz, rt=0.0090, rb=0.0012)
    cov = b.loft('cover', [dict(cs, y=-0.3350, w=0.0680, h=ch - 0.004, z=cz - 0.001), dict(cs, y=-0.3300),
                           dict(cs, y=-0.0980), dict(cs, y=-0.0850, w=0.0640, h=ch - 0.006, z=cz - 0.003)],
                 bevel=0.0, interp=0, segs=5)
    mbox(b, 'cov_ribs_v', [((0.0030, 0.0080, 0.0150), (0.0372, yy, 0.0470)) for yy in (-0.290, -0.250, -0.130)],
         mat='primary', bevel=0.0010)
    b.cut(cov, mslot(b, 'cov_ribs', [(0.200, 0.0036, 0.0040, (sx * 0.0370, -0.2150, 0.0540)) for sx in (1, -1)]))
    b.cut(cov, mslot(b, 'cov_top', [(0.030, 0.0060, 0.0030, (sx * 0.0240, -0.3050 + i * 0.0400, COV_TOP), (0, 90, 0))
                                    for i in range(6) for sx in (1, -1)], segs=3))
    side(b, 'cov_skirt', [(-0.2680, 0.0440), (-0.1120, 0.0440), (-0.1160, 0.0368, 0.003), (-0.2640, 0.0368, 0.003)],
         0.0034, r=0.0015, x=-HW - 0.0022, mat='primary', round=0.0012)
    heads(b, 'sk', [(0.0024, 0.0020, (-HW - 0.0040, yy, 0.0405)) for yy in (-0.2560, -0.1240)])
    b.rail('rail', 0.230, (0, -0.3250, COV_TOP))
    b.cyl('hinge_pin', 0.0034, 0.0800, (0, -0.0810, 0.0450), axis='X', mat='bare', segs=14)
    for sx in (1, -1):
        b.cyl('hinge_k%d' % sx, 0.0064, 0.0120, (sx * 0.0300, -0.0810, 0.0450), axis='X', mat='primary', segs=12,
              bevel=0.0)
        b.box('hinge_f%d' % sx, (0.0120, 0.0140, 0.0080), (sx * 0.0300, -0.0740, 0.0415), mat='primary', bevel=0.0012)
        b.box('latch%d' % sx, (0.0060, 0.0180, 0.0110), (sx * 0.0375, -0.3200, 0.0460), mat='metal', bevel=0.0014)
    mbox(b, 'latch_ser', [((0.0070, 0.0014, 0.0110), (sx * 0.0385, -0.3140 - k * 0.0036, 0.0460))
                          for k in range(4) for sx in (1, -1)], mat='metal', bevel=0)
    # ---------------- rear top deck with folded rear-sight leaf
    b.loft('rear_top', [S(-0.4440, 0.0400, 0.0080, 0.0025, 0.0430), S(-0.3400, 0.0400, 0.0080, 0.0025, 0.0430)],
           bevel=0.0006, interp=0)
    b.loft('rs_base', [S(-0.4200, 0.0260, 0.0070, 0.0022, 0.0500), S(-0.3900, 0.0260, 0.0070, 0.0022, 0.0500)],
           mat='metal', bevel=0.0006, interp=0)
    rs = b.box('rs_leaf', (0.0200, 0.0440, 0.0034), (0, -0.3760, 0.0490), rot=(0, 0, 0), mat='metal', bevel=0.0007)
    b.cut(rs, mslot(b, 'rs_ap', [(0.020, 0.0050, 0.02, (0, -0.3700, 0.0490), (0, 90, 0))]))
    b.lathe('rs_knob', [(0, 0.0055), (0.0050, 0.0055), (0.0062, 0.0042)], loc=(0.0130, -0.4050, 0.0500), axis='X',
            mat='metal', segs=16)
    mcyl(b, 'rs_pin', [(0.0020, 0.0300, (0, -0.3950, 0.0520))], mat='bare', segs=10)
    # ---------------- right side: port surrounds, link chute, charging-handle guide
    sur = b.profile('ej_sur', rrect(-0.2600, -0.1200, -0.0400, -0.0080, 0.0055), 0.0030, loc=(HW + 0.0004, 0, 0),
                    bevel=0.0006)
    b.cut(sur, b.profile('ej_sur_c', rrect(-0.2550, -0.1250, -0.0360, -0.0120, 0.0040), 0.012, loc=(HW, 0, 0)))
    side(b, 'deflector', [(-0.2760, -0.0360), (-0.2610, -0.0390, 0.002), (-0.2610, -0.0090, 0.002),
                          (-0.2760, -0.0120)], 0.0070, r=0.0015, x=HW + 0.0030, mat='primary', round=0.0020)
    hood = side(b, 'chute', [(-0.2190, 0.0100), (-0.2190, 0.0360, 0.004), (-0.1610, 0.0360, 0.004), (-0.1610, 0.0100)],
                0.0120, r=0.0015, x=HW + 0.0050, mat='metal', round=0.0020)
    b.cut(hood, b.box('chute_in', (0.0110, 0.0500, 0.0300), (HW + 0.0040, -0.1900, 0.0170), bevel=0))
    heads(b, 'chs', [(0.0022, 0.0018, (HW + 0.0110, yy, 0.0310)) for yy in (-0.2130, -0.1670)])
    gp = b.profile('ch_guide', rrect(-0.1560, -0.0540, CH_Z - 0.0100, CH_Z + 0.0100, 0.0050), 0.0026,
                   loc=(HW + 0.0005, 0, 0), mat='metal', bevel=0.0005)
    b.cut(gp, mslot(b, 'ch_guide_c', [(0.098, 0.0085, 0.012, (HW, -0.1010, CH_Z))]))
    heads(b, 'chg', [(0.0017, 0.0016, (HW + 0.0018, yy, CH_Z + 0.0066)) for yy in (-0.1510, -0.0590)])
    # ---------------- riveted reinforcing plates on the lower front (both sides)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        side(b, 'rf%d' % sx, [(-0.1180, -0.0400), (-0.0540, -0.0400), (-0.0540, -0.0140), (-0.1060, -0.0140, 0.006),
                              (-0.1180, -0.0240, 0.004)], 0.0022, r=0.0030, x=sx * (HW + 0.0006), bevel=0.0005)
        for (yy, zz) in ((-0.1100, -0.0340), (-0.0620, -0.0340), (-0.0620, -0.0200), (-0.0980, -0.0200)):
            heads(b, 'rfs', [(0.0024, 0.0020, (sx * (HW + 0.0017), yy, zz))])
    # ---------------- belt-box mount rails + front latch under the receiver
    mbox(b, 'mount_rails', [((0.0050, 0.150, 0.0070), (sx * 0.0240, YM, RX_BOT - 0.0025)) for sx in (1, -1)],
         mat='metal', bevel=0.0009)
    b.box('mount_latch', (0.026, 0.0120, 0.0090), (0, YM + 0.0840, RX_BOT - 0.0030), mat='metal', bevel=0.0012)
    # ---------------- barrel lock lever (left of the trunnion), trunnion pins
    side(b, 'qc_lever', [(-0.0220, 0.0200, 0.004), (-0.0320, 0.0220, 0.004), (-0.0470, 0.0020, 0.004),
                         (-0.0480, -0.0180, 0.003), (-0.0400, -0.0200, 0.003), (-0.0360, 0.0000, 0.005),
                         (-0.0220, 0.0080, 0.003)], 0.0050, r=0.0018, x=-TW / 2 - 0.0026, mat='metal', round=0.0015)
    b.screw('qc_pivot', (-TW / 2 - 0.0050, -0.0290, 0.0140), axis='-X', r=0.0052, height=0.0018, mat='bare', kind='slot')
    mcyl(b, 'tr_pins', [(0.0034, TW + 0.0012, (0, yy, zz)) for (yy, zz) in ((-0.0330, -0.0360), (-0.0330, 0.0300))], mat='bare', segs=14)
    b.screw('tr_bolt', (TW / 2 - 0.0012, -0.0330, -0.0060), axis='X', r=0.0050, height=0.0018, kind='hex')
    # ---------------- rivet rows (riveted side-plate construction)
    top_ys = [-0.430, -0.400, -0.370, -0.340, -0.310, -0.285]
    bot_ys = [-0.430, -0.405, -0.380, -0.355, -0.330, -0.305, -0.280, -0.255, -0.230, -0.205, -0.180, -0.155, -0.130]
    mcyl(b, 'rivets', [(0.0023, 2 * HW + 0.0010, (0, y, 0.0335)) for y in top_ys] +
                      [(0.0023, 2 * HW + 0.0010, (0, y, -0.0395)) for y in bot_ys] +
                      [(0.0023, 2 * HW + 0.0010, (0, y, 0.0335)) for y in (-0.106, -0.080, -0.056)], mat='metal', segs=10)
    # ---------------- trigger housing (lower), guard, trigger, safety
    LW = 0.040
    hs = dict(w=LW, h=0.0200, z=-0.0500, rt=0.0010, rb=0.0045)
    th = b.loft('trig_house', [dict(hs, y=-0.4560, h=0.0120, z=-0.0460), dict(hs, y=-0.4480), dict(hs, y=-0.3060),
                               dict(hs, y=-0.2920, h=0.0100, z=-0.0450)], bevel=0.0, interp=0, segs=4)
    for sx in (1, -1):
        b.cut(th, b.profile('th_pk%d' % sx, rrect(-0.4460, -0.4000, -0.0570, -0.0460, 0.0030), 0.0024,
                            loc=(sx * LW / 2, 0, 0)))
    side(b, 'guard', [(-0.3840, -0.0580, 0.0), (-0.3840, -0.0900, 0.008), (-0.3300, -0.1010, 0.010),
                      (-0.3020, -0.0820, 0.006), (-0.3020, -0.0560, 0.0), (-0.3090, -0.0560, 0.0),
                      (-0.3090, -0.0790, 0.004), (-0.3310, -0.0935, 0.008), (-0.3770, -0.0840, 0.006),
                      (-0.3770, -0.0580, 0.0)], 0.0160, round=0.0030, bevel=0.0006)
    side(b, 'trigger', [(-0.3440, -0.0590), (-0.3460, -0.0680), (-0.3480, -0.0760), (-0.3465, -0.0810),
                        (-0.3440, -0.0830, 0.0008), (-0.3490, -0.0835, 0.0008), (-0.3525, -0.0790),
                        (-0.3530, -0.0720), (-0.3520, -0.0650), (-0.3510, -0.0590)],
         0.0070, r=0.0014, mat='metal', round=0.0014, n=2)
    mcyl(b, 'safety', [(0.0042, LW + 0.0070, (0, -0.3650, -0.0480))], mat='metal', segs=18)
    for sx in (1, -1):
        b.box('safety_tab%d' % sx, (0.0030, 0.0130, 0.0056), (sx * (LW / 2 + 0.0040), -0.3600, -0.0480),
              mat='metal', bevel=0.0012)
    b.tube('safety_ring', 0.0056, 0.0044, 0.0010, (-LW / 2 - 0.0008, -0.3650, -0.0480), axis='X', mat='accent', segs=16, bevel=0)
    mcyl(b, 'th_pins', [(0.0028, LW + 0.0012, (0, -0.3050, -0.0500)), (0.0028, LW + 0.0012, (0, -0.4400, -0.0500))],
         mat='bare', segs=12)
    # ---------------- sling loops, markings
    b.tube('sling', 0.0090, 0.0062, 0.0040, (-HW - 0.0060, -0.4520, 0.0160), axis='Y', mat='metal', segs=20, bevel=0)
    b.box('sling_base', (0.0060, 0.0100, 0.0120), (-HW - 0.0020, -0.4520, 0.0160), mat='metal', bevel=0.0012)
    b.text('t_model', 'KORVATH KH-50', 0.0052, (HW - 0.0013, -0.3600, 0.0150), side='right')
    b.text('t_name', 'ANVIL', 0.0040, (HW - 0.0013, -0.3600, 0.0040), side='right')
    b.text('t_cal', 'CAL 13.2x92 BELT', 0.0030, (HW - 0.0013, -0.3600, -0.0080), side='right')
    b.text('t_ser', 'KV 50-0448', 0.0036, (-HW - 0.0012, -0.3650, 0.0190), side='left')
    b.text('t_safe', 'S', 0.0028, (-LW / 2 - 0.0001, -0.3760, -0.0545), side='left')
    b.text('t_fire', 'F', 0.0028, (-LW / 2 - 0.0001, -0.3540, -0.0545), side='left', mat='accent')
    # ---------------- anim_bolt: bolt carrier (seen through the ejection port) + side charging handle
    bolt = b.box('bolt', (0.0220, 0.1120, 0.0200), (0.0200, -0.1900, -0.0240), mat='bare', bevel=0.0012, node='anim_bolt')
    b.cut(bolt, mslot(b, 'bolt_gr', [(0.070, 0.0040, 0.0040, (0.0310, -0.1950, -0.0290))]))
    b.box('extractor', (0.0034, 0.0200, 0.0050), (0.0305, -0.1450, -0.0190), mat='metal', bevel=0.0005,
          node='anim_bolt')
    b.box('ch_slide', (0.0030, 0.0300, 0.0140), (HW + 0.0030, CH_Y - 0.0040, CH_Z), mat='metal', bevel=0.0008,
          node='anim_bolt')
    b.cyl('ch_stem', 0.0042, 0.0240, (HW + 0.0130, CH_Y, CH_Z), axis='X', mat='metal', segs=14, node='anim_bolt')
    kn = b.lathe('ch_knob', [(0.0, 0.0070), (0.0030, 0.0098), (0.0150, 0.0105), (0.0180, 0.0090), (0.0190, 0.0060)],
                 loc=(HW + 0.0230, CH_Y, CH_Z), axis='X', mat='metal', segs=20, node='anim_bolt')
    b.cut(kn, mcyl(b, 'kn_gr', [(0.0120, 0.0016, (HW + 0.0270 + i * 0.0036, CH_Y, CH_Z)) for i in range(3)], segs=20))
    # ---------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['hmg'], default='hmg_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['hmg'], default='hmg_hg_shroud', label='Shroud')
    b.socket('magazine', (0, YM, RX_BOT), slot='magazine', tags=['hmg'], default='hmg_belt_100', label='Belt')
    b.socket('stock', (0, -RX_L, 0.0), slot='stock', tags=['hmg'], default='hmg_stock_tube')
    b.socket('grip', GRIP, slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('optic', (0, -0.210, RAIL_TOP), slot='optic', tags=['pic'], default='opt_irons')
    b.fx('eject', (HW, -0.190, -0.024))
    b.fx('sight', (0, -0.210, RAIL_TOP))


# ============================================================================ barrels
def barrel_core(b, L, r_body, tip_r=0.0170, tip_len=0.050):
    pts = [(0.0, 0.0240), (0.0030, 0.0258), (0.0200, 0.0258), (0.0225, 0.0235), (0.0260, 0.0215), (0.0580, 0.0215),
           (0.0640, r_body), (L - tip_len - 0.0050, r_body), (L - tip_len, tip_r), (L, tip_r)]
    bar = b.lathe('barrel', pts, mat='metal', segs=40)
    b.cut(bar, mbox(b, 'nut_notch', [((0.0070, 0.0100, 0.0060), radial(a, 0.0258, 0.0115)[0], (0, a, 0))
                                     for a in range(0, 360, 45)], bevel=0))
    b.cut(bar, b.cyl('bore', 0.0066, 0.060, (0, L - 0.020, 0), segs=16))
    return bar


@part(id="hmg_barrel_std", name="KH-50 Heavy Fluted Barrel 600", slot="barrel", fits=["hmg"], mods={},
      desc="600 mm heavy-profile barrel with eight deep flutes and a large four-prong flash hider.")
def hmg_barrel_std(b):
    L = 0.600
    bar = barrel_core(b, L, 0.0190)
    fl = []
    for a in range(0, 360, 45):
        loc, rot = radial(a + 22.5, 0.0200, 0.270)
        fl.append((0.360, 0.0085, 0.0070, loc, rot))
    b.cut(bar, mslot(b, 'flutes', fl))
    b.lathe('band', [(0.4640, 0.0190), (0.4660, 0.0215), (0.4800, 0.0215), (0.4820, 0.0190)], mat='metal', segs=40)
    # four-prong flash hider
    y0 = L - 0.052
    fh = b.lathe('hider', [(y0, 0.0170), (y0 + 0.0040, 0.0245), (y0 + 0.0240, 0.0245), (y0 + 0.0280, 0.0215),
                           (y0 + 0.1240, 0.0235), (y0 + 0.1290, 0.0220)], mat='metal', segs=40)
    b.cut(fh, b.lathe('fh_bore', [(y0 + 0.030, 0.0070), (y0 + 0.040, 0.0150), (y0 + 0.132, 0.0165)], segs=32))
    b.cut(fh, mslot(b, 'fh_slots', [(0.110, 0.0110, 0.060, (0, y0 + 0.094, 0), (0, a, 0)) for a in (0, 90)]))
    b.cut(fh, mbox(b, 'fh_flats', [((0.0060, 0.0120, 0.0090), radial(a, 0.0245, y0 + 0.014)[0], (0, a, 0))
                                   for a in range(0, 360, 60)], bevel=0))
    b.fx('muzzle', (0, y0 + 0.129, 0))


@part(id="hmg_barrel_long", name="KH-50 Finned Long Barrel 740", slot="barrel", fits=["hmg"],
      mods={"range": 0.16, "velocity": 0.07, "recoil": -0.07, "adsTime": 0.10, "mobility": -0.06},
      desc="740 mm sustained-fire barrel with radial cooling fins and a three-chamber slab brake: reaches further "
           "and climbs less, but swings like a fence post.")
def hmg_barrel_long(b):
    L = 0.740
    barrel_core(b, L, 0.0180)
    pts = [(0.0700, 0.0165)]
    y = 0.0720
    while y < 0.4000:
        pts += [(y, 0.0165), (y + 0.0008, 0.0252), (y + 0.0042, 0.0252), (y + 0.0050, 0.0165)]
        y += 0.0105
    pts.append((y, 0.0165))
    b.lathe('fins', pts, mat='metal', segs=28)
    b.lathe('fin_end', [(y - 0.0010, 0.0165), (y + 0.0010, 0.0225), (y + 0.0140, 0.0225), (y + 0.0190, 0.0165)],
            mat='metal', segs=40)
    # slab-sided three-chamber brake
    y0 = L - 0.040
    b.lathe('br_collar', [(y0, 0.0170), (y0 + 0.0030, 0.0230), (y0 + 0.0200, 0.0230), (y0 + 0.0230, 0.0200)],
            mat='metal', segs=40)
    br = b.loft('brake', [S(y0 + 0.0200, 0.0440, 0.0400, 0.0080), S(y0 + 0.0260, 0.0640, 0.0440, 0.0070),
                          S(y0 + 0.1280, 0.0640, 0.0440, 0.0070), S(y0 + 0.1340, 0.0560, 0.0380, 0.0070)],
                mat='metal', bevel=0.0010, interp=1)
    b.cut(br, b.cyl('br_bore', 0.0085, 0.16, (0, y0 + 0.075, 0), segs=20))
    b.cut(br, mslot(b, 'br_ports', [(0.0300, 0.0200, 0.090, (0, y0 + 0.046 + i * 0.0330, 0), (90, 0, 0))
                                    for i in range(3)]))
    b.cut(br, mslot(b, 'br_top', [(0.0200, 0.0080, 0.020, (0, y0 + 0.046 + i * 0.0330, 0.0220), (0, 90, 90))
                                  for i in range(3)]))
    b.fx('muzzle', (0, y0 + 0.134, 0))


@part(id="hmg_barrel_short", name="KH-50 Assault Barrel 430", slot="barrel", fits=["hmg"],
      mods={"adsTime": -0.08, "mobility": 0.05, "range": -0.16, "velocity": -0.07, "recoil": 0.08, "loudness": 0.10},
      desc="430 mm plain heavy barrel with a flared cone flash hider: handier in a doorway, louder and with less reach.")
def hmg_barrel_short(b):
    L = 0.430
    bar = barrel_core(b, L, 0.0205, tip_r=0.0180)
    b.cut(bar, mcyl(b, 'rings', [(0.0300, 0.0030, (0, 0.250 + i * 0.0090, 0)) for i in range(5)], segs=40,
                    rot=(-90, 0, 0)))
    b.cyl('ring_core', 0.0190, 0.0500, (0, 0.268, 0), mat='metal', segs=40, bevel=0)
    y0 = L - 0.048
    fh = b.lathe('cone', [(y0, 0.0180), (y0 + 0.0040, 0.0250), (y0 + 0.0220, 0.0250), (y0 + 0.0260, 0.0215),
                          (y0 + 0.0400, 0.0215), (y0 + 0.1100, 0.0370), (y0 + 0.1140, 0.0362)], mat='metal', segs=48)
    b.cut(fh, b.lathe('cone_in', [(y0 + 0.036, 0.0080), (y0 + 0.046, 0.0170), (y0 + 0.118, 0.0348)], segs=40))
    b.cut(fh, mbox(b, 'cone_flats', [((0.0060, 0.0120, 0.0090), radial(a, 0.0250, y0 + 0.013)[0], (0, a, 0))
                                     for a in range(0, 360, 60)], bevel=0))
    b.fx('muzzle', (0, y0 + 0.114, 0))


# ============================================================================ shrouds (handguard slot)
SH_W, SH_H, SH_R = 0.066, 0.068, 0.0200
SH_BOT = -SH_H / 2
SH_IN = 0.0280


def shroud_shell(b, y0, y1, mat='primary', grow=0.0, name='shell'):
    m = dict(w=SH_W + grow, h=SH_H + grow, z=0.0, r=SH_R + grow / 2)
    sh = b.loft(name, [dict(m, y=y0, w=SH_W + grow - 0.003, h=SH_H + grow - 0.003), dict(m, y=y0 + 0.003),
                       dict(m, y=y1 - 0.003), dict(m, y=y1, w=SH_W + grow - 0.003, h=SH_H + grow - 0.003)],
                mat=mat, bevel=0.0008, interp=0, segs=7)
    b.cut(sh, b.cyl(name + '_bore', SH_IN, (y1 - y0) + 0.02, (0, (y0 + y1) / 2, 0), segs=40))
    return sh


@part(id="hmg_hg_shroud", name="KH-50 Perforated Shroud with Carry Handle", slot="handguard", fits=["hmg"], mods={},
      desc="Full-length perforated steel barrel shroud with a fixed top carry handle and a bipod rail under the nose.")
def hmg_hg_shroud(b):
    L = 0.300
    sh = shroud_shell(b, 0.010, L - 0.010)
    holes = []
    for i in range(10):
        y = 0.046 + i * 0.0245
        for sx in (1, -1):
            for zz in (0.0115, -0.0115):
                holes.append((0.0165, 0.0095, 0.016, (sx * SH_W / 2, y + (0.0122 if zz < 0 else 0.0), zz)))
            loc, rot = radial(sx * 45, 0.0390, y + 0.0122)
            holes.append((0.0165, 0.0095, 0.024, loc, rot))
            loc, rot = radial(180 + sx * 45, 0.0390, y)
            holes.append((0.0165, 0.0095, 0.024, loc, rot))
    b.cut(sh, mslot(b, 'perf', holes, segs=5))
    b.cut(sh, mslot(b, 'mlok', [(0.032, 0.0070, 0.016, (0, y, SH_BOT), (0, 90, 0)) for y in (0.070, 0.120)]))
    sh['bevel'] = 0.0
    shroud_shell(b, 0.0, 0.016, mat='metal', grow=0.006, name='rear_ring')
    nose = shroud_shell(b, L - 0.018, L, mat='metal', grow=0.005, name='nose_ring')
    b.cut(nose, mslot(b, 'nose_n', [(0.008, 0.0050, 0.012, radial(a, 0.0370, L - 0.004)[0], radial(a, 0.0370, L)[1])
                                    for a in (0, 90, 180, 270)]))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('rr%d' % sx, (sx * (SH_W / 2 + 0.0030), 0.0080, 0.0), axis=ax, r=0.0030, height=0.0012)
        b.screw('nr%d' % sx, (sx * (SH_W / 2 + 0.0025), L - 0.0090, 0.0), axis=ax, r=0.0026, height=0.0012)
    # carry handle: steel arch with a ribbed rubber sleeve
    side(b, 'handle', [(0.0680, 0.0320, 0.0), (0.0760, 0.0700, 0.010), (0.0980, 0.0860, 0.010), (0.2020, 0.0860, 0.010),
                       (0.2240, 0.0700, 0.010), (0.2320, 0.0320, 0.0), (0.2160, 0.0320, 0.0), (0.2110, 0.0640, 0.008),
                       (0.1980, 0.0720, 0.006), (0.1020, 0.0720, 0.006), (0.0890, 0.0640, 0.008), (0.0840, 0.0320, 0.0)],
         0.0140, mat='metal', round=0.0040, n=4)
    pts = [(0.1080, 0.0118)]
    y = 0.1100
    while y < 0.1900:
        pts += [(y, 0.0118), (y + 0.0010, 0.0132), (y + 0.0050, 0.0132), (y + 0.0060, 0.0118)]
        y += 0.0090
    pts.append((0.1920, 0.0118))
    b.lathe('sleeve', pts, loc=(0, 0, 0.0790), mat='rubber', segs=24)
    for yy in (0.076, 0.224):
        b.loft('foot%d' % int(yy * 1e3), [S(yy - 0.0150, 0.0300, 0.0070, 0.0025, 0.0355),
                                          S(yy + 0.0150, 0.0300, 0.0070, 0.0025, 0.0355)], mat='metal', bevel=0.0007,
               interp=0)
        for sx in (1, -1):
            b.screw('fs%d_%d' % (int(yy * 1e3), sx), (sx * 0.0105, yy, 0.0388), axis='Z', r=0.0024, height=0.0010)
    # bipod rail seat under the nose
    b.loft('seat', [S(0.1750, 0.0260, 0.0050, 0.0015, SH_BOT - 0.0015), S(0.2650, 0.0260, 0.0050, 0.0015, SH_BOT - 0.0015)],
           mat='metal', bevel=0.0006, interp=0)
    b.text('t_hot', 'HOT BARREL', 0.0032, (SH_W / 2 + 0.0001, 0.270, 0.0), side='right')
    b.socket('rail_bottom', (0, 0.220, SH_BOT - 0.0040), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0),
             default='rail_long>acc_bipod')
    b.socket('rail_left', (-SH_W / 2, 0.150, 0.0), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (SH_W / 2, 0.150, 0.0), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, 0.095, SH_BOT))


@part(id="hmg_hg_shield", name="KH-50 Short Heat Shield", slot="handguard", fits=["hmg"],
      mods={"mobility": 0.04, "adsTime": -0.05, "recoil": 0.05, "spread": 0.04},
      desc="Short slotted top shield over a polymer hand rest with a bipod lug at the nose: lighter and quicker, "
           "with less weight out front to hold the muzzle down.")
def hmg_hg_shield(b):
    L = 0.170
    sh = shroud_shell(b, 0.012, L - 0.008)
    b.cut(sh, b.box('lower_cut', (0.10, L, 0.060), (0, L / 2, -0.012 - 0.030), bevel=0))
    vents = [(0.030, 0.0060, 0.020, (0, 0.034 + i * 0.0155, SH_H / 2), (0, 90, 90)) for i in range(8)]
    vents += [(0.024, 0.0060, 0.012, (sx * SH_W / 2, 0.050 + i * 0.0350, 0.0030)) for i in range(3) for sx in (1, -1)]
    b.cut(sh, mslot(b, 'vents', vents, segs=5))
    side(b, 'edge_l', [(0.0140, -0.0140), (L - 0.0100, -0.0140), (L - 0.0100, -0.0100), (0.0140, -0.0100)], 0.0050,
         r=0.0012, x=-SH_W / 2 + 0.0020, mat='metal', bevel=0.0006)
    side(b, 'edge_r', [(0.0140, -0.0140), (L - 0.0100, -0.0140), (L - 0.0100, -0.0100), (0.0140, -0.0100)], 0.0050,
         r=0.0012, x=SH_W / 2 - 0.0020, mat='metal', bevel=0.0006)
    shroud_shell(b, 0.0, 0.018, mat='metal', grow=0.006, name='rear_ring')
    shroud_shell(b, L - 0.016, L, mat='metal', grow=0.005, name='nose_ring')
    # polymer hand rest below the barrel, between the two rings
    rest = b.loft('rest', [S(0.0160, 0.0480, 0.0160, 0.0060, -0.0375), S(0.0300, 0.0540, 0.0200, 0.0080, -0.0390),
                           S(0.1000, 0.0540, 0.0200, 0.0080, -0.0390), S(0.1180, 0.0440, 0.0150, 0.0060, -0.0370)],
                  mat='secondary', bevel=0.0, interp=2)
    b.cut(rest, b.cyl('rest_bore', SH_IN, 0.2, (0, 0.07, 0), segs=40))
    b.cut(rest, mbox(b, 'rest_gr', [((0.070, 0.0030, 0.0040), (0, 0.040 + i * 0.0100, -0.0490)) for i in range(6)],
                     bevel=0))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('rr%d' % sx, (sx * (SH_W / 2 + 0.0030), 0.0090, 0.0), axis=ax, r=0.0030, height=0.0012)
        b.screw('nr%d' % sx, (sx * (SH_W / 2 + 0.0025), L - 0.0080, 0.0), axis=ax, r=0.0026, height=0.0012)
        b.screw('rs%d' % sx, (sx * 0.0268, 0.0650, -0.0400), axis=ax, r=0.0024, height=0.0010, kind='torx')
    # bipod lug under the nose ring
    LZ = -0.0520
    lug = side(b, 'lug', [(L - 0.0600, -0.0330), (L, -0.0330), (L, LZ, 0.004), (L - 0.0500, LZ, 0.004),
                          (L - 0.0600, -0.0420, 0.004)], 0.0280, r=0.002, mat='metal', round=0.0030)
    b.cut(lug, b.cyl('lug_hole', 0.0045, 0.05, (0, L - 0.0120, -0.0410), axis='X', segs=16))
    mcyl(b, 'lug_pin', [(0.0030, 0.0320, (0, L - 0.0400, -0.0420))], mat='bare', segs=12)
    b.text('t_hot', 'HOT', 0.0034, (SH_W / 2 + 0.0001, 0.140, 0.0030), side='right')
    b.socket('rail_bottom', (0, L - 0.0280, LZ), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0),
             default='rail_short>acc_bipod')
    b.socket('rail_left', (-SH_W / 2, 0.085, 0.0020), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (SH_W / 2, 0.085, 0.0020), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, 0.065, -0.0490))


# ============================================================================ stocks
def stock_plate(b, depth=0.010, mat='metal'):
    b.loft('if_plate', [dict(y=-depth, w=0.0660, h=0.0800, z=RX_ZC, rt=0.0090, rb=0.0060),
                        dict(y=-depth + 0.003, w=0.0700, h=0.0840, z=RX_ZC, rt=0.0095, rb=0.0060),
                        dict(y=0.0, w=0.0700, h=0.0840, z=RX_ZC, rt=0.0095, rb=0.0060)], mat=mat, bevel=0.0008,
           interp=0)
    for sx in (1, -1):
        for zz in (0.0270, -0.0310):
            b.screw('ip%d_%d' % (sx, int(zz * 1e3)), (sx * 0.0240, -depth, zz), axis='-Y', r=0.0030, height=0.0012)


def butt_pad(b, y0, ztop, zbot, width, depth=0.016):
    pad = side(b, 'pad', [(y0 + 0.002, ztop), (y0 - depth, ztop + 0.002, 0.007), (y0 - depth - 0.002, zbot + 0.003, 0.007),
                          (y0 - 0.002, zbot - 0.003, 0.004), (y0 + 0.002, zbot)], width, r=0.003, mat='rubber',
               round=min(0.007, width * 0.3))
    n = int((ztop - zbot) / 0.012)
    b.cut(pad, mbox(b, 'pad_gr', [((width + 0.01, 0.0034, 0.0020), (0, y0 - depth - 0.002, ztop - 0.009 - i * 0.012))
                                  for i in range(n)], bevel=0))


@part(id="hmg_stock_tube", name="KH-50 Tubular Buffer Stock", slot="stock", fits=["hmg"], mods={},
      desc="Fixed stock on a fat recoil-buffer tube with a steel brace and a butt plate whose top horn hooks "
           "over the shoulder.")
def hmg_stock_tube(b):
    stock_plate(b)
    TZ = 0.0080
    pts = [(0.0, 0.0260), (0.0180, 0.0260), (0.0210, 0.0215), (0.0240, 0.0215)]
    y = 0.0260
    for k in range(5):
        pts += [(y, 0.0215), (y + 0.0012, 0.0240), (y + 0.0050, 0.0240), (y + 0.0062, 0.0215)]
        y += 0.0100
    pts += [(0.2050, 0.0215), (0.2080, 0.0245), (0.2300, 0.0245)]
    b.lathe('tube', pts, loc=(0, -0.0100, TZ), rot=(0, 0, 180), mat='primary', segs=40)
    ycyl(b, 'brace', 0.0085, (0, -0.0140, -0.0300), (0, -0.2300, -0.0900), mat='metal', segs=20)
    b.loft('brace_ft', [S(-0.0400, 0.0300, 0.0200, 0.0070, -0.0330), S(-0.0100, 0.0340, 0.0240, 0.0070, -0.0300)],
           mat='metal', bevel=0.0008, interp=1)
    ycyl(b, 'tie', 0.0060, (0, -0.1250, -0.0080), (0, -0.1250, -0.0600), mat='metal', segs=16)
    # butt: steel plate with an over-the-shoulder horn
    butt = side(b, 'butt', [(-0.2180, 0.0380, 0.006), (-0.2500, 0.0440, 0.012), (-0.2900, 0.0660, 0.008),
                            (-0.3020, 0.0640, 0.005), (-0.2990, 0.0540, 0.006), (-0.2640, 0.0300, 0.014),
                            (-0.2580, -0.1040, 0.005), (-0.2380, -0.1080, 0.006), (-0.2200, -0.0900, 0.010),
                            (-0.2280, -0.0250, 0.020)], 0.0440, r=0.004, round=0.0090, n=4)
    b.cut(butt, mslot(b, 'butt_sl', [(0.030, 0.0080, 0.08, (0, -0.2400, -0.0550), (90, 0, 0))]))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('bs%d' % sx, (sx * 0.0215, -0.2360, 0.0100), axis=ax, r=0.0034, height=0.0012)
        b.screw('bb%d' % sx, (sx * 0.0215, -0.2360, -0.0880), axis=ax, r=0.0028, height=0.0012)
    butt_pad(b, -0.2600, 0.0300, -0.1040, 0.0460, depth=0.014)
    side(b, 'horn_pad', [(-0.2560, 0.0345), (-0.2920, 0.0560, 0.004), (-0.2990, 0.0535, 0.003), (-0.2660, 0.0290, 0.006)],
         0.0380, r=0.002, mat='rubber', round=0.0060)
    b.tube('sling', 0.0090, 0.0060, 0.0050, (0, -0.1250, -0.0700), axis='X', mat='metal', segs=20)


@part(id="hmg_stock_skeleton", name="KH-50 Skeleton Stock, Hinged Plate", slot="stock", fits=["hmg"],
      mods={"mobility": 0.04, "adsTime": -0.05, "recoil": 0.07},
      desc="Open alloy skeleton stock with a flip-up hinged shoulder plate: sheds weight, soaks up less of the hammering.")
def hmg_stock_skeleton(b):
    stock_plate(b)
    fr = side(b, 'frame', [(-0.0060, 0.0360, 0.004), (-0.2300, 0.0360, 0.006), (-0.2400, 0.0420, 0.004),
                           (-0.2400, -0.1040, 0.005), (-0.2240, -0.1060, 0.008), (-0.0500, -0.0440, 0.014),
                           (-0.0060, -0.0420, 0.004)], 0.0340, r=0.003, round=0.0070, n=4)
    b.cut(fr, b.profile('win1', fillet([(-0.0300, 0.0220), (-0.1050, 0.0220), (-0.1050, -0.0500), (-0.0550, -0.0320),
                                        (-0.0300, -0.0300)], 0.007), 0.08))
    b.cut(fr, b.profile('win2', fillet([(-0.1220, 0.0220), (-0.2180, 0.0240), (-0.2180, -0.0900), (-0.1220, -0.0560)],
                                       0.007), 0.08))
    b.cut(fr, mslot(b, 'fr_holes', [(0.0100, 0.0100, 0.08, (0, -0.0180 - i * 0.0230, 0.0290)) for i in range(9)],
                    segs=6))
    b.loft('cheek', [S(-0.2150, 0.0380, 0.0110, 0.0050, 0.0400), S(-0.1500, 0.0400, 0.0120, 0.0055, 0.0405),
                     S(-0.0800, 0.0360, 0.0100, 0.0045, 0.0395)], mat='rubber', bevel=0.0, interp=2)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy, zz in ((-0.0180, -0.0360), (-0.1135, -0.0200), (-0.1135, 0.0080)):
            b.screw('cs%d_%d_%d' % (sx, int(-yy * 1e3), int(zz * 1e3)), (sx * 0.0170, yy, zz), axis=ax, r=0.0028,
                    height=0.0012)
    butt_pad(b, -0.2400, 0.0420, -0.1040, 0.0400, depth=0.012)
    # hinged shoulder plate, flipped up and back over the shoulder
    HY, HZ = -0.2440, 0.0500
    b.loft('sp_block', [S(-0.2460, 0.0340, 0.0120, 0.0035, 0.0440), S(-0.2200, 0.0340, 0.0090, 0.0030, 0.0430)],
           bevel=0.0007, interp=0)
    mcyl(b, 'sp_knuckles', [(0.0058, 0.0100, (x, HY, HZ)) for x in (-0.0130, 0.0, 0.0130)], mat='metal', segs=16)
    mcyl(b, 'sp_pin', [(0.0024, 0.0420, (0, HY, HZ))], mat='bare', segs=10)
    pl = side(b, 'sp_plate', [(HY + 0.0030, HZ - 0.0040), (HY + 0.0020, HZ + 0.0040, 0.003), (-0.2960, 0.0700, 0.006),
                              (-0.3060, 0.0680, 0.004), (-0.3040, 0.0610, 0.004), (-0.2560, HZ - 0.0040, 0.006)],
              0.0400, r=0.002, mat='metal', round=0.0040)
    b.cut(pl, mslot(b, 'sp_sl', [(0.026, 0.0060, 0.03, (sx * 0.0090, -0.2780, 0.0600), (0, 90, 0)) for sx in (1, -1)]))
    b.tube('sling', 0.0085, 0.0056, 0.0050, (0, -0.2180, -0.1080), axis='X', mat='metal', segs=20)


# ============================================================================ belt containers
def box_body(b, XC, W, D, H, ZT, mat, rt=0.006, rb=0.010):
    m = dict(w=W, h=H, x=XC, z=ZT - H / 2, rt=rt, rb=rb)
    body = b.loft('box', [dict(m, y=-D / 2, w=W - 0.005, h=H - 0.005), dict(m, y=-D / 2 + 0.004),
                          dict(m, y=D / 2 - 0.004), dict(m, y=D / 2, w=W - 0.005, h=H - 0.005)], mat=mat,
                  bevel=0.0010, interp=0)
    # mouth for the belt
    b.cut(body, b.box('mouth', (0.027, 0.135, 0.070), (B_XV, 0, ZT), bevel=0))
    return body


@part(id="hmg_belt_100", name="KH-50 100-Round Assault Box", slot="magazine", fits=["hmg"], mods={},
      props={"magSize": 100, "reloadTime": 5.2, "visibleRounds": 7},
      desc="Ribbed polymer belt box that clips under the receiver, with a count window: the standard carried load.")
def hmg_belt_100(b):
    belt_adapter(b)
    XC, W, D, H, ZT = -0.0320, 0.1120, 0.1440, 0.1400, -0.0100
    body = box_body(b, XC, W, D, H, ZT, 'secondary')
    xr = XC + W / 2
    b.cut(body, b.profile('pk_r', rrect(-0.058, 0.058, ZT - 0.126, ZT - 0.030, 0.008), 0.0040, loc=(xr, 0, 0)))
    for sy in (1, -1):
        b.cut(body, b.box('pkf%d' % sy, (W - 0.030, 0.0040, 0.092), (XC, sy * D / 2, ZT - 0.078), bevel=0))
    mbox(b, 'ribs', [((0.0034, 0.108, 0.0050), (xr - 0.0008, 0, ZT - 0.046 - k * 0.020)) for k in range(3)],
         mat='secondary', bevel=0.0010)
    for sy in (1, -1):
        mbox(b, 'ribf%d' % sy, [((0.0050, 0.0034, 0.086), (XC - 0.030 + k * 0.020, sy * (D / 2 - 0.0008), ZT - 0.078))
                               for k in range(4)], mat='secondary', bevel=0.0010)
    # lid frame, hinge and front latch
    lid = b.loft('lid', [S(-D / 2 - 0.002, W + 0.004, 0.0140, 0.0040, ZT - 0.0070, x=XC),
                         S(D / 2 + 0.002, W + 0.004, 0.0140, 0.0040, ZT - 0.0070, x=XC)], mat='secondary',
                 bevel=0.0010, interp=0)
    b.cut(lid, b.box('lid_mouth', (0.027, 0.135, 0.050), (B_XV, 0, ZT), bevel=0))
    b.cyl('hinge', 0.0035, D - 0.020, (xr + 0.0015, 0, ZT - 0.0140), mat='metal', segs=12)
    b.box('latch', (0.0300, 0.0070, 0.0360), (XC + 0.020, D / 2 + 0.0035, ZT - 0.026), mat='metal', bevel=0.0014)
    b.box('latch_b', (0.0360, 0.0050, 0.0090), (XC + 0.020, D / 2 + 0.0040, ZT - 0.047), mat='metal', bevel=0.0010)
    # count window on the left
    b.cut(body, b.box('win_cut', (0.0080, 0.0140, 0.086), (XC - W / 2, -0.040, ZT - 0.078), bevel=0))
    b.box('win', (0.0040, 0.0140, 0.086), (XC - W / 2 + 0.0012, -0.040, ZT - 0.078), mat='window', bevel=0.0004)
    mbox(b, 'win_marks', [((0.0010, 0.0060, 0.0012), (XC - W / 2 - 0.0004, -0.0290, ZT - 0.046 - k * 0.020))
                          for k in range(4)], mat='mark', bevel=0)
    b.text('t_cnt', '100', 0.0110, (xr - 0.0019, 0.0, ZT - 0.1130), side='right')
    b.text('t_cal', '13.2x92 LINKED', 0.0034, (XC, -D / 2 + 0.0019, ZT - 0.078), side='rear')
    belt_spout(b, ztop=-0.0020, zbot=-0.0260)
    belt_rounds(b, 7)


@part(id="hmg_belt_200", name="KH-50 200-Round Steel Can", slot="magazine", fits=["hmg"],
      mods={"mobility": -0.08, "adsTime": 0.07},
      props={"magSize": 200, "reloadTime": 6.2, "visibleRounds": 7},
      desc="Stamped steel ammunition can on a hanger bracket with a bail handle: twice the belt and a lot more to carry.")
def hmg_belt_200(b):
    belt_adapter(b)
    XC, W, D, H, ZT = -0.0300, 0.1500, 0.1500, 0.1850, -0.0120
    body = box_body(b, XC, W, D, H, ZT, 'primary', rt=0.004, rb=0.006)
    xr = XC + W / 2
    for sx in (1, -1):
        b.cut(body, b.profile('pk%d' % sx, rrect(-0.060, 0.060, ZT - 0.170, ZT - 0.036, 0.010), 0.0036,
                              loc=(XC + sx * W / 2, 0, 0)))
    for sy in (1, -1):
        b.cut(body, b.profile('pkf%d' % sy, rrect(-(XC + W / 2 - 0.015), -(XC - W / 2 + 0.015), ZT - 0.170, ZT - 0.036, 0.010),
                              0.0036, loc=(0, sy * D / 2, 0), rot=(0, 0, 90)))
    # pressed X stiffeners in the right panel
    for k, ang in enumerate((48, -48)):
        b.box('xr%d' % k, (0.0030, 0.150, 0.0080), (xr - 0.0012, 0, ZT - 0.103), rot=(ang, 0, 0), mat='primary',
              bevel=0.0012)
    # hanger bracket tying the can to the latch plate
    b.loft('hanger', [S(-0.060, 0.0460, 0.0050, 0.0015, -0.0110), S(0.060, 0.0460, 0.0050, 0.0015, -0.0110)],
           mat='metal', bevel=0.0006, interp=0)
    # lid with rolled edge, hinge, over-centre latch
    lid = b.loft('lid', [S(-D / 2 - 0.003, W + 0.006, 0.0180, 0.0050, ZT - 0.0080, x=XC),
                         S(D / 2 + 0.003, W + 0.006, 0.0180, 0.0050, ZT - 0.0080, x=XC)], mat='primary',
                 bevel=0.0012, interp=0)
    b.cut(lid, b.box('lid_mouth', (0.027, 0.135, 0.050), (B_XV, 0, ZT), bevel=0))
    b.cyl('hinge', 0.0040, D - 0.016, (xr + 0.0030, 0, ZT - 0.0170), mat='metal', segs=12)
    b.box('latch', (0.0340, 0.0070, 0.0460), (XC + 0.030, D / 2 + 0.0040, ZT - 0.030), mat='metal', bevel=0.0016)
    b.cyl('latch_bar', 0.0030, 0.0420, (XC + 0.030, D / 2 + 0.0060, ZT - 0.056), axis='X', mat='bare', segs=12)
    # bail carry handle folded against the right side
    for sy in (-0.045, 0.045):
        b.cyl('hl%d' % int(sy * 1e3), 0.0050, 0.0080, (xr + 0.0040, sy, ZT - 0.0300), axis='X', mat='metal', segs=14)
        b.cyl('hw%d' % int(sy * 1e3), 0.0028, 0.0420, (xr + 0.0065, sy, ZT - 0.0500), axis='Z', mat='bare', segs=10)
    b.cyl('hbar', 0.0060, 0.0960, (xr + 0.0065, 0, ZT - 0.0720), axis='Y', mat='rubber', segs=16, bevel=0.0012)
    b.text('t_cnt', '200', 0.0130, (xr - 0.0017, 0.0, ZT - 0.1500), side='right')
    b.text('t_cal', '13.2x92 4B1T LINKED', 0.0036, (XC, -D / 2 + 0.0017, ZT - 0.060), side='rear')
    belt_spout(b, ztop=-0.0020, zbot=-0.0300)
    belt_rounds(b, 7)


@part(id="hmg_belt_chute", name="KH-50 300-Round Backpack Feed Chute", slot="magazine", fits=["hmg"],
      mods={"mobility": -0.14, "adsTime": 0.10, "recoil": -0.03},
      props={"magSize": 300, "reloadTime": 7.0, "visibleRounds": 10},
      desc="Articulated steel feed chute from a 300-round backpack frame, clamped under the receiver: no box to "
           "swap for a long time, and a long time to re-thread when it finally runs dry.")
def hmg_belt_chute(b):
    belt_adapter(b)
    path = belt_path(CHUTE_PATH)
    total = (len(path) - 1) * 0.0005
    n = 10
    SL, DY, TH = 0.0165, 0.1400, 0.0300      # segment length along the path, span along the cartridges, thickness
    inner, outer, caps = [], [], []
    for i in range(2, n + 1):
        s = min(i * B_PITCH, total - 0.004)
        x, z, tx, tz = belt_at(path, s)
        ox, oz = tz, -tx
        th = math.degrees(math.atan2(-tz, tx))
        rot = (0, th, 0)
        inner.append(((SL, DY, 0.0022), (x - ox * TH / 2, 0, z - oz * TH / 2), rot))
        for sy in (1, -1):
            outer.append(((SL, 0.0260, 0.0022), (x + ox * TH / 2, sy * (DY / 2 - 0.0130), z + oz * TH / 2), rot))
            caps.append(((SL, 0.0022, TH + 0.0022), (x, sy * DY / 2, z), rot))
    mbox(b, 'ch_inner', inner, mat='metal', bevel=0.0006)
    mbox(b, 'ch_outer', outer, mat='metal', bevel=0.0006)
    mbox(b, 'ch_caps', caps, mat='primary', bevel=0)
    # hinge rivets between segments
    riv = []
    for i in range(2, n):
        x, z, tx, tz = belt_at(path, (i + 0.5) * B_PITCH)
        riv.append((0.0030, DY + 0.0070, (x, 0, z)))
    mcyl(b, 'ch_rivets', riv, mat='bare', segs=8, rot=(-90, 0, 0))
    # quick-coupling collar at the free end (the backpack hose locks on here)
    x, z, tx, tz = belt_at(path, total)
    th = math.degrees(math.atan2(-tz, tx))
    ox, oz = tz, -tx
    col = [((0.0140, DY + 0.0120, 0.0050), (x - ox * (TH / 2 + 0.003), 0, z - oz * (TH / 2 + 0.003)), (0, th, 0)),
           ((0.0140, DY + 0.0120, 0.0050), (x + ox * (TH / 2 + 0.003), 0, z + oz * (TH / 2 + 0.003)), (0, th, 0))]
    col += [((0.0140, 0.0050, TH + 0.0110), (x, sy * (DY / 2 + 0.0035), z), (0, th, 0)) for sy in (1, -1)]
    mbox(b, 'collar', col, mat='metal', bevel=0.0012)
    mbox(b, 'collar_tabs', [((0.0200, 0.0180, 0.0040), (x + ox * (TH / 2 + 0.0070), sy * 0.040, z + oz * (TH / 2 + 0.0070)),
                             (0, th, 0)) for sy in (1, -1)], mat='accent', bevel=0.0010)
    # clamp bracket from the latch plate to the vertical run
    b.box('arm', (0.0440, 0.0400, 0.0080), (-0.0220, 0, -0.0060), mat='metal', bevel=0.0012)
    bx = B_XV + TH / 2 + 0.0035
    side(b, 'bracket', [(-0.0500, -0.0100), (0.0500, -0.0100), (0.0620, 0.0100, 0.006), (0.0620, 0.0400, 0.006),
                        (-0.0620, 0.0400, 0.006), (-0.0620, 0.0100, 0.006)], 0.0040, r=0.003, x=bx, mat='metal',
         bevel=0.0008)
    for sy in (1, -1):
        b.screw('bk%d' % sy, (bx + 0.0020, sy * 0.050, 0.0280), axis='X', r=0.0028, height=0.0012)
    b.text('t_cnt', '300', 0.0055, (B_XV, -DY / 2 - 0.0012, 0.0236), side='rear')
    belt_rounds(b, n, CHUTE_PATH)
