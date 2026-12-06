"""LMG platform (group `lmg`): belt-fed 5.56 light machine gun, the "Vargr LM-9".

Receiver datum (origin = bore axis at the front face of the receiver):
    body        y [-0.300, 0]   z [-0.032, +0.026]   width 52 mm
    feed cover  y [-0.207, -0.043]  z [+0.024, +0.042], hinged at the front; rail base z = 0.042, rail top z = 0.0515
    feed tray   left side, cartridges ride at z = +0.008, case heads at y = -0.138
    belt mount  socket (0, -0.110, -0.032) on the flat underside; containers hang below, offset to the left
    trigger     housing y [-0.300, -0.168] down to z = -0.046; grip socket (0, -0.245, -0.046)
    stock       socket (0, -0.300, -0.004)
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


def zloft(b, name, sections, yc, xc=0.0, mat='primary', bevel=0.0008, segs=6, interp=3):
    """Loft running up the Z axis (sections keyed by world z, ascending), centred at (xc, yc).
    Each section: dict(z=, w= (X width), d= (Y depth), r=, ry=0 (y offset))."""
    secs = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('ry', 0.0)) for s in sections]
    return b.loft(name, secs, loc=(xc, yc, 0), rot=(90, 0, 0), mat=mat, bevel=bevel, segs=segs, interp=interp)


def ycyl(b, name, r, p0, p1, mat='metal', segs=16, bevel=0.0005, node=None):
    """Cylinder between two points in the YZ plane (x taken from p0). p = (x, y, z)."""
    dy, dz = p1[1] - p0[1], p1[2] - p0[2]
    ln = math.hypot(dy, dz)
    a = math.degrees(math.atan2(dz, dy))
    c = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2)
    return b.cyl(name, r, ln, c, axis='Y', rot=(a, 0, 0), mat=mat, segs=segs, bevel=bevel, node=node)


# 5.56 cartridge, axis along +Y from the case head (0) to the bullet tip (0.0565)
CASE = [(0.0, 0.0047), (0.0012, 0.0047), (0.0013, 0.0039), (0.0026, 0.0039), (0.0031, 0.0048),
        (0.0360, 0.0045), (0.0392, 0.0031), (0.0446, 0.0031)]
BULLET = [(0.0440, 0.0028), (0.0492, 0.0028), (0.0535, 0.0019), (0.0558, 0.0008), (0.0565, 0.0003)]

# ---------------------------------------------------------------- belt geometry (container-local)
# Container origin = receiver socket (0, -0.110, -0.032). Cartridges lie along Y, case heads at local y = -0.028.
# The belt runs from the feed tray (x -0.006, z +0.040) out through the left feed port, arcs down the left
# side of the receiver and drops vertically into the container's spout at x = -0.042.
B_HEAD = -0.028
B_Z = 0.040
B_ARC = 0.016
B_PITCH = 0.0100
B_XV = -0.026 - B_ARC                         # x of the vertical run (-0.042)
S1, S2 = 0.020, B_ARC * math.pi / 2


def belt_pt(s):
    """(x, z, tx, tz): point and unit tangent along the belt at arc length s (s = 0 at the feed tray)."""
    if s <= S1:
        return (-0.006 - s, B_Z, -1.0, 0.0)
    if s <= S1 + S2:
        ph = (s - S1) / B_ARC
        return (-0.026 - B_ARC * math.sin(ph), B_Z - B_ARC + B_ARC * math.cos(ph), -math.cos(ph), -math.sin(ph))
    return (B_XV, B_Z - B_ARC - (s - S1 - S2), 0.0, -1.0)


def belt_rounds(b, n=8):
    """Linked cartridges, round_0 in the feed tray. Each link travels with its round (same node)."""
    for i in range(n):
        node = 'round_%d' % i
        x, z, tx, tz = belt_pt(i * B_PITCH)
        segs = 12 if i < 4 else 10
        b.lathe('case%d' % i, CASE, loc=(x, B_HEAD, z), mat='brass', segs=segs, node=node)
        b.lathe('bul%d' % i, BULLET, loc=(x, B_HEAD, z), mat='copper', segs=segs, node=node)
        # steel link: two loops around the case + a strap reaching back toward the next round
        for k, yy in enumerate((0.010, 0.030)):
            b.tube('lk%d_%d' % (i, k), 0.0055, 0.0046, 0.0060, (x, B_HEAD + yy, z), mat='metal', segs=12, bevel=0,
                   node=node)
        nx, nz = -tz, tx                       # normal (outer side of the bend)
        th = math.degrees(math.atan2(-tz, tx))
        b.box('lks%d' % i, (B_PITCH * 0.75, 0.028, 0.0012),
              (x + tx * B_PITCH * 0.5 + nx * 0.0048, B_HEAD + 0.020, z + tz * B_PITCH * 0.5 + nz * 0.0048),
              rot=(0, th, 0), mat='metal', bevel=0.0002, node=node)


def belt_adapter(b, mat='secondary'):
    """Top latch plate that slides between the receiver's mount rails (local z [-0.008, 0])."""
    ad = b.loft('adapter', [dict(y=-0.040, w=0.032, h=0.008, z=-0.004, r=0.0015),
                            dict(y=0.040, w=0.032, h=0.008, z=-0.004, r=0.0015)], mat=mat, bevel=0.0005, interp=0)
    b.cut(ad, mbox(b, 'ad_gr', [((0.040, 0.0020, 0.0016), (0, -0.030 + i * 0.0060, 0.0)) for i in range(4)]))
    b.box('ad_latch', (0.014, 0.008, 0.010), (0, 0.040, -0.006), mat='metal', bevel=0.0008)
    b.box('ad_latch_t', (0.010, 0.004, 0.003), (0, 0.045, -0.0095), mat='metal', bevel=0.0006)


def belt_spout(b, ztop=-0.002, zbot=-0.024, mat='secondary'):
    """Open-topped sleeve around the vertical belt run."""
    zc, h = (ztop + zbot) / 2, ztop - zbot
    walls = [((0.0030, 0.068, h), (B_XV - 0.0085, 0, zc)), ((0.0030, 0.068, h), (B_XV + 0.0085, 0, zc)),
             ((0.0200, 0.0030, h), (B_XV, 0.0335, zc)), ((0.0200, 0.0030, h), (B_XV, -0.0335, zc))]
    mbox(b, 'spout', walls, mat=mat, bevel=0.0006)
    b.box('spout_roll', (0.0040, 0.060, 0.0040), (B_XV + 0.0085, 0, ztop), mat='metal', bevel=0.0012)


# ============================================================================ receiver
RX_W = 0.052          # body width
RX_BOT, RX_TOP = -0.032, 0.026


@part(id="lmg_receiver", name="Vargr LM-9 Receiver", slot="receiver",
      base={"damage": 32, "fireRate": 750, "recoil": 1.1, "spread": 2.2, "adsTime": 0.40, "mobility": 0.75,
            "range": 80, "velocity": 880, "loudness": 1.15, "modes": ["auto"], "caliber": "5.56x45",
            "class": "lmg", "action": "auto", "feed": "belt", "adsSpread": 0.12},
      props={"platform": "LMG", "boltTravel": 0.06},
      desc="Belt-fed, open-bolt light machine gun receiver. Hinged feed cover with a full top rail, quick-change barrel trunnion.")
def lmg_receiver(b):
    HW = RX_W / 2
    ZC, H = (RX_TOP + RX_BOT) / 2, RX_TOP - RX_BOT
    sec = dict(w=RX_W, h=H, z=ZC, rt=0.0070, rb=0.0040)
    body = b.loft('body', [dict(y=-0.3000, w=RX_W - 0.004, h=H - 0.004, z=ZC, rt=0.0060, rb=0.0030),
                           dict(sec, y=-0.2965), dict(sec, y=-0.1500), dict(sec, y=-0.0035),
                           dict(y=0.0000, w=RX_W - 0.003, h=H - 0.003, z=ZC, rt=0.0065, rb=0.0035)], bevel=0.0008)
    # ---------------- left: feed port (pocket for the feed tray)
    b.cut(body, b.box('feed_pk', (0.034, 0.067, 0.030), (-0.014, -0.1095, 0.013), bevel=0))
    # ---------------- right: link exit port, ejection port, charging slot
    b.cut(body, b.profile('link_pk', rrect(-0.1300, -0.0960, 0.0040, 0.0220, 0.0025), 0.020, loc=(HW, 0, 0)))
    b.cut(body, b.profile('ej_pk', rrect(-0.1380, -0.0880, -0.0290, -0.0110, 0.0030), 0.016, loc=(HW, 0, 0)))
    b.cut(body, mslot(b, 'ch_slot', [(0.078, 0.0070, 0.010, (HW, -0.0500, -0.0040))]))
    # ---------------- recessed stamped side panels at the rear, both sides
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.2920, -0.2150, -0.0220, 0.0140, 0.0040), 0.0024,
                              loc=(sx * HW, 0, 0)))
    b.cut(body, mslot(b, 'pnl_vent', [(0.016, 0.0040, 0.004, (sx * (HW - 0.0010), -0.2780 + i * 0.0200, -0.0140))
                                      for i in range(3) for sx in (1, -1)]))
    # long stamped stiffening grooves (both sides, clear of the ports)
    b.cut(body, mslot(b, 'grooves', [(0.140, 0.0016, 0.0020, (HW, -0.2150, -0.0070)),
                                     (0.060, 0.0016, 0.0020, (-HW, -0.2400, -0.0070)),
                                     (0.050, 0.0016, 0.0020, (-HW, -0.1700, -0.0070)),
                                     (0.050, 0.0016, 0.0020, (-HW, -0.0450, -0.0070))]))
    # ---------------- feed tray, guides and belt guide lip (inside the left port)
    b.box('tray', (0.033, 0.064, 0.0050), (-0.0140, -0.1095, 0.0005), mat='metal', bevel=0.0004)
    mbox(b, 'tray_guides', [((0.030, 0.0030, 0.0050), (-0.0150, -0.1400, 0.0045)),
                            ((0.030, 0.0030, 0.0050), (-0.0150, -0.0790, 0.0045))], mat='metal', bevel=0.0003)
    side(b, 'feed_lip', [(-0.1440, -0.0060), (-0.0750, -0.0060), (-0.0750, -0.0020), (-0.1440, -0.0020)], 0.0040,
         r=0.0010, x=-HW - 0.0005, mat='metal', round=0.0012)
    # ---------------- feed cover (hinged at the front), with skirt over the feed port and rail
    cz = 0.033
    cov = b.loft('cover', [dict(y=-0.2070, w=0.0530, h=0.0160, z=cz, rt=0.0050, rb=0.0010),
                           dict(y=-0.2040, w=0.0560, h=0.0180, z=cz, rt=0.0060, rb=0.0010),
                           dict(y=-0.0520, w=0.0560, h=0.0180, z=cz, rt=0.0060, rb=0.0010),
                           dict(y=-0.0430, w=0.0500, h=0.0140, z=cz - 0.0010, rt=0.0050, rb=0.0010)], bevel=0.0008)
    b.cut(cov, mslot(b, 'cov_ribs', [(0.120, 0.0030, 0.0040, (sx * 0.0280, -0.1260, 0.0335)) for sx in (1, -1)]))
    side(b, 'cov_skirt', [(-0.1500, 0.0300), (-0.0700, 0.0300), (-0.0720, 0.0190, 0.003), (-0.1480, 0.0190, 0.003)],
         0.0030, r=0.0015, x=-0.0290, mat='primary', round=0.0010)
    b.rail('rail', 0.150, (0, -0.2000, 0.0420))
    # front hinge: knuckles on the body + pin
    b.cyl('hinge_pin', 0.0030, 0.0600, (0, -0.0470, 0.0300), axis='X', mat='bare', segs=14)
    for sx in (1, -1):
        b.cyl('hinge_k%d' % sx, 0.0052, 0.0080, (sx * 0.0230, -0.0470, 0.0300), axis='X', mat='primary', segs=20,
              bevel=0.0006)
    # rear latch buttons
    for sx in (1, -1):
        b.box('latch%d' % sx, (0.0050, 0.0100, 0.0080), (sx * 0.0290, -0.2010, 0.0320), mat='metal', bevel=0.0012)
    mbox(b, 'latch_ser', [((0.0060, 0.0012, 0.0080), (sx * 0.0300, -0.1990 - k * 0.0030, 0.0320))
                          for k in range(3) for sx in (1, -1)], mat='metal', bevel=0.0002)
    # rear top plate behind the cover (low rear-sight base)
    b.loft('rear_top', [dict(y=-0.2900, w=0.0300, h=0.0060, z=0.0280, r=0.0020),
                        dict(y=-0.2120, w=0.0300, h=0.0060, z=0.0280, r=0.0020)], mat='primary', bevel=0.0005, interp=0)
    # raised surrounds around the ejection port and the charging slot (right)
    sur = b.profile('ej_sur', rrect(-0.1420, -0.0840, -0.0315, -0.0075, 0.0040), 0.0024, loc=(HW + 0.0004, 0, 0),
                    mat='primary', bevel=0.0005)
    b.cut(sur, b.profile('ej_sur_c', rrect(-0.1380, -0.0880, -0.0290, -0.0110, 0.0030), 0.010, loc=(HW, 0, 0)))
    gp = b.profile('ch_guide', rrect(-0.0930, -0.0070, -0.0100, 0.0020, 0.0040), 0.0020, loc=(HW + 0.0004, 0, 0),
                   mat='metal', bevel=0.0004)
    b.cut(gp, mslot(b, 'ch_guide_c', [(0.078, 0.0070, 0.010, (HW, -0.0500, -0.0040))]))
    for yy in (-0.0890, -0.0110):
        b.screw('chg_sc%d' % int(-yy * 1e4), (HW + 0.0014, yy, 0.0000), axis='X', r=0.0013, height=0.0006)
    # folding rear sight on the rear top plate (leaf folded forward)
    b.loft('rs_base', [dict(y=-0.2420, w=0.0200, h=0.0060, z=0.0335, r=0.0020),
                       dict(y=-0.2200, w=0.0200, h=0.0060, z=0.0335, r=0.0020)], mat='metal', bevel=0.0005, interp=0)
    rs = b.box('rs_leaf', (0.0160, 0.0180, 0.0030), (0, -0.2290, 0.0380), rot=(-6, 0, 0), mat='metal', bevel=0.0006)
    b.cut(rs, b.cyl('rs_ap', 0.0018, 0.01, (0, -0.2330, 0.0380), axis='Z', segs=10))
    b.lathe('rs_knob', [(0, 0.0045), (0.0040, 0.0045), (0.0050, 0.0035)], loc=(0.0100, -0.2350, 0.0335), axis='X',
            mat='metal', segs=16)
    # ---------------- link chute (right)
    hood = side(b, 'chute', [(-0.1340, -0.0020), (-0.1340, 0.0230, 0.003), (-0.0920, 0.0230, 0.003), (-0.0920, -0.0020)],
                0.0100, r=0.0015, x=HW + 0.0040, mat='metal', round=0.0015)
    b.cut(hood, b.box('chute_in', (0.0090, 0.0360, 0.0230), (HW + 0.0030, -0.1130, 0.0080), bevel=0))
    b.screw('chute_sc', (HW + 0.0090, -0.0990, 0.0170), axis='X', r=0.0018, height=0.0008)
    # ---------------- belt container mount rails + front latch under the receiver
    mbox(b, 'mount_rails', [((0.0050, 0.110, 0.0060), (sx * 0.0190, -0.1100, RX_BOT - 0.0020)) for sx in (1, -1)],
         mat='metal', bevel=0.0008)
    b.box('mount_latch', (0.020, 0.0100, 0.0080), (0, -0.0560, RX_BOT - 0.0020), mat='metal', bevel=0.0010)
    # ---------------- front trunnion: barrel latch lever (left), trunnion pins
    side(b, 'qc_lever', [(-0.0120, 0.0080, 0.004), (-0.0260, 0.0090, 0.003), (-0.0560, -0.0110, 0.004),
                         (-0.0600, -0.0190, 0.003), (-0.0520, -0.0200, 0.003), (-0.0240, -0.0040, 0.004),
                         (-0.0120, -0.0020, 0.003)], 0.0040, r=0.0015, x=-HW - 0.0018, mat='metal', round=0.0012)
    b.screw('qc_pivot', (-HW - 0.0038, -0.0180, 0.0030), axis='-X', r=0.0040, height=0.0016, mat='bare', kind='slot')
    mcyl(b, 'tr_pins', [(0.0026, RX_W + 0.0010, (0, -0.0110, -0.0220)), (0.0026, RX_W + 0.0010, (0, -0.0300, -0.0220))],
         mat='bare', segs=14)
    # ---------------- rivets (stamped construction)
    top_ys = [-0.285, -0.265, -0.245, -0.225, -0.160, -0.065]
    bot_ys = [-0.285, -0.265, -0.245, -0.225, -0.205, -0.185, -0.160, -0.075, -0.058, -0.042]
    mcyl(b, 'rivets', [(0.0019, RX_W + 0.0008, (0, y, 0.0190)) for y in top_ys] +
                      [(0.0019, RX_W + 0.0008, (0, y, -0.0270)) for y in bot_ys], mat='metal', segs=10)
    # ---------------- trigger housing (lower), guard, trigger, safety
    LW = 0.034
    th = side(b, 'trig_house', [(-0.1680, -0.0300, 0.0), (-0.2990, -0.0300, 0.0), (-0.2990, -0.0380, 0.0040),
                                (-0.2930, -0.0460, 0.0030), (-0.1800, -0.0460, 0.0030), (-0.1700, -0.0400, 0.0040)],
              LW, mat='primary', round=0.0030, bevel=0.0008)
    for sx in (1, -1):
        b.cut(th, b.profile('th_pk%d' % sx, rrect(-0.2850, -0.2500, -0.0430, -0.0340, 0.0025), 0.0020,
                            loc=(sx * LW / 2, 0, 0)))
    side(b, 'guard', [(-0.1820, -0.0440, 0.001), (-0.1820, -0.0600, 0.003), (-0.2200, -0.0750, 0.008),
                      (-0.2370, -0.0700, 0.006), (-0.2370, -0.0450, 0.0), (-0.2320, -0.0450, 0.0),
                      (-0.2320, -0.0660, 0.003), (-0.2200, -0.0700, 0.005), (-0.1870, -0.0570, 0.002),
                      (-0.1870, -0.0440, 0.001)], 0.0130, mat='primary', round=0.0028, bevel=0.0006)
    side(b, 'trigger', [(-0.1990, -0.0450), (-0.2010, -0.0540), (-0.2030, -0.0610), (-0.2020, -0.0650),
                        (-0.1995, -0.0670, 0.0008), (-0.2040, -0.0675, 0.0008), (-0.2075, -0.0640),
                        (-0.2080, -0.0580), (-0.2070, -0.0510), (-0.2060, -0.0450)],
         0.0060, r=0.0012, mat='metal', round=0.0012, n=2)
    mcyl(b, 'safety', [(0.0040, LW + 0.0060, (0, -0.2180, -0.0380))], mat='metal', segs=18)
    b.tube('safety_ring', 0.0042, 0.0030, 0.0010, (-LW / 2 - 0.0028, -0.2180, -0.0380), axis='X', mat='accent', segs=16)
    mcyl(b, 'th_pins', [(0.0022, LW + 0.0010, (0, -0.1800, -0.0360)), (0.0022, LW + 0.0010, (0, -0.2900, -0.0350))],
         mat='bare', segs=12)
    # ---------------- sling QD (rear left), markings
    b.cyl('qd', 0.0062, 0.0040, (-HW - 0.0010, -0.2800, -0.0150), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_in', 0.0030, 0.0044, (-HW - 0.0014, -0.2800, -0.0150), axis='X', mat='secondary', segs=12)
    b.text('t_model', 'VARGR LM-9', 0.0040, (-HW + 0.0011, -0.2500, 0.0060), side='left')
    b.text('t_cal', 'CAL 5.56x45 BELT', 0.0022, (-HW + 0.0011, -0.2500, -0.0010), side='left')
    b.text('t_ser', 'VG 09-1173', 0.0026, (HW - 0.0011, -0.2550, 0.0040), side='right')
    b.text('t_safe', 'S', 0.0030, (-LW / 2 - 0.0001, -0.2260, -0.0400), side='left')
    b.text('t_fire', 'F', 0.0030, (-LW / 2 - 0.0001, -0.2100, -0.0400), side='left', mat='accent')
    # ---------------- anim_bolt: bolt carrier (seen through the ejection port) + charging handle
    bolt = b.box('bolt', (0.0200, 0.0800, 0.0160), (0.0098, -0.1120, -0.0200), mat='bare', bevel=0.0010, node='anim_bolt')
    b.cut(bolt, mslot(b, 'bolt_gr', [(0.050, 0.0030, 0.0030, (0.0198, -0.1150, -0.0240))]))
    b.box('extractor', (0.0030, 0.0120, 0.0040), (0.0200, -0.0800, -0.0160), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('ch_stem', 0.0030, 0.0180, (HW + 0.0010, -0.0200, -0.0040), axis='X', mat='metal', segs=14, node='anim_bolt')
    b.loft('ch_knob', [dict(y=-0.0270, w=0.0080, h=0.0110, x=HW + 0.0120, z=-0.0040, r=0.0035),
                       dict(y=-0.0200, w=0.0100, h=0.0150, x=HW + 0.0130, z=-0.0040, r=0.0045),
                       dict(y=-0.0130, w=0.0080, h=0.0110, x=HW + 0.0120, z=-0.0040, r=0.0035)],
           mat='metal', bevel=0.0004, node='anim_bolt')
    # ---------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['lmg'], default='lmg_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['lmg'], default='lmg_hg_heatshield')
    b.socket('stock', (0, -0.300, -0.004), slot='stock', tags=['lmg'], default='lmg_stock_polymer')
    b.socket('grip', (0, -0.245, -0.046), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, -0.110, RX_BOT), slot='magazine', tags=['lmg'], default='lmg_belt_100', label='Belt')
    b.socket('optic', (0, -0.125, 0.0515), slot='optic', tags=['pic'], default='opt_holo')
    b.fx('eject', (HW, -0.112, -0.020))
    b.fx('sight', (0, -0.125, 0.0515))
    b.fx('hand_r', (0, -0.2805, -0.085), rot=(-18, 0, 0))


# ============================================================================ barrels
def lmg_barrel(b, L, gas_y, r_body=0.0125, handle=True, fluted=False):
    r_rear, r_front = r_body + 0.0015, r_body - 0.0010
    # quick-change collar with locking lugs (inside the handguard)
    b.lathe('collar', [(0.0, 0.0140), (0.0015, 0.0155), (0.0280, 0.0155), (0.0300, 0.0140)], mat='metal', segs=32)
    mbox(b, 'lugs', [((0.0060, 0.0120, 0.0040), (0.0155 * math.sin(math.radians(a)), 0.0150,
                                                  0.0155 * math.cos(math.radians(a))), (0, a, 0)) for a in (45, 135, 225, 315)],
         mat='metal', bevel=0.0005)
    pts = [(0.0300, r_rear), (0.0600, r_rear), (0.0750, r_body), (gas_y - 0.0100, r_body), (gas_y + 0.0200, r_front),
           (L - 0.0170, r_front), (L - 0.0160, 0.0094), (L - 0.0150, 0.0090)]
    y = L - 0.0145
    while y < L - 0.0020:
        pts += [(y, 0.0085), (y + 0.0005, 0.0090)]
        y += 0.0012
    pts += [(L - 0.0012, 0.0090), (L - 0.0004, 0.0087), (L, 0.0080)]
    bar = b.lathe('barrel', pts, mat='metal', segs=28)
    if fluted:
        fl = []
        for (y0, y1) in ((0.080, gas_y - 0.020), (gas_y + 0.035, L - 0.040)):
            if y1 - y0 < 0.03:
                continue
            for k in range(6):
                a = k * 60 + 30
                rr = r_body if y1 < gas_y else r_front
                fl.append((y1 - y0, 0.0048, 0.0040, (rr * math.sin(math.radians(a)), (y0 + y1) / 2,
                                                     rr * math.cos(math.radians(a))), (0, a - 90, 0)))
        b.cut(bar, mslot(b, 'flutes', fl, segs=5))
    b.cut(bar, b.cyl('bore', 0.0029, 0.03, (0, L - 0.010, 0)))
    # gas block + gas cylinder (below the barrel) with a 3-position regulator
    gz = -0.0200
    gb = b.loft('gas_block', [dict(y=gas_y - 0.016, w=0.0260, h=0.0400, z=-0.0070, rt=0.0110, rb=0.0090),
                              dict(y=gas_y - 0.014, w=0.0290, h=0.0440, z=-0.0070, rt=0.0130, rb=0.0110),
                              dict(y=gas_y + 0.014, w=0.0290, h=0.0440, z=-0.0070, rt=0.0130, rb=0.0110),
                              dict(y=gas_y + 0.016, w=0.0260, h=0.0400, z=-0.0070, rt=0.0110, rb=0.0090)],
                  mat='metal', bevel=0.0005, interp=1)
    b.cut(gb, mslot(b, 'gb_sl', [(0.016, 0.0040, 0.004, (sx * 0.0145, gas_y, 0.0020)) for sx in (1, -1)]))
    b.cyl('gb_pin', 0.0016, 0.0310, (0, gas_y - 0.0080, -0.0040), axis='X', mat='bare', segs=10)
    b.lathe('gas_cyl', [(gas_y + 0.010, 0.0085), (gas_y + 0.030, 0.0085), (gas_y + 0.032, 0.0075)], loc=(0, 0, gz),
            mat='metal', segs=20)
    reg = b.lathe('regulator', [(gas_y + 0.032, 0.0095), (gas_y + 0.034, 0.0105), (gas_y + 0.042, 0.0105),
                                (gas_y + 0.044, 0.0090), (gas_y + 0.046, 0.0040)], loc=(0, 0, gz), mat='bare', segs=20)
    b.cut(reg, mbox(b, 'reg_fl', [((0.0040, 0.0100, 0.0300), (0.0115 * math.cos(math.radians(a)), gas_y + 0.039,
                                                               gz + 0.0115 * math.sin(math.radians(a))), (0, -a, 0))
                                  for a in (0, 120, 240)], bevel=0))
    b.cyl('gas_tube', 0.0055, gas_y - 0.016 - 0.004, (0, (gas_y - 0.016 + 0.004) / 2, gz), mat='metal', segs=16)
    # folding front sight on the gas block
    b.loft('fs_base', [dict(y=gas_y - 0.010, w=0.0140, h=0.0060, z=0.0160, r=0.0020),
                       dict(y=gas_y + 0.010, w=0.0140, h=0.0060, z=0.0160, r=0.0020)], mat='metal', bevel=0.0004, interp=0)
    for sx in (1, -1):
        b.box('fs_ear%d' % sx, (0.0025, 0.0100, 0.0120), (sx * 0.0058, gas_y + 0.0020, 0.0240), mat='metal', bevel=0.0005)
    b.box('fs_post', (0.0020, 0.0030, 0.0110), (0, gas_y + 0.0020, 0.0230), mat='metal', bevel=0.0003)
    if handle:
        carry_handle(b, 0.225, r_body)
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'])
    b.fx('muzzle', (0, L, 0))


def carry_handle(b, yc, r_bar, tilt=-28):
    """Clamp ring on the barrel with a folding carry handle, shown tilted toward the left."""
    ring = b.tube('ch_ring', 0.0190, r_bar - 0.0004, 0.0360, (0, yc, 0), mat='metal', segs=32, bevel=0.0006)
    mcyl(b, 'ch_ring_sc', [(0.0030, 0.0420, (0, yc + sy, -0.0120)) for sy in (-0.0100, 0.0100)], mat='bare', segs=12)
    b.box('ch_clamp', (0.0420, 0.0300, 0.0080), (0, yc, -0.0150), mat='metal', bevel=0.0012)
    a = math.radians(tilt)
    ux, uz = math.sin(a), math.cos(a)            # tilted "up" direction
    def at(r):
        return (ux * r, uz * r)
    x0, z0 = at(0.0320)
    b.box('ch_arm', (0.0110, 0.0240, 0.0340), (x0, yc, z0), rot=(0, tilt, 0), mat='metal', bevel=0.0018)
    hx, hz = at(0.0510)
    b.loft('ch_bar', [dict(y=-0.060, w=0.0140, h=0.0120, r=0.0050), dict(y=-0.052, w=0.0160, h=0.0150, r=0.0060),
                      dict(y=0.052, w=0.0160, h=0.0150, r=0.0060), dict(y=0.060, w=0.0140, h=0.0120, r=0.0050)],
           loc=(hx, yc, hz), rot=(0, tilt, 0), mat='metal', bevel=0.0006, interp=1)
    gx, gz = at(0.0525)
    grip = b.loft('ch_grip', [dict(y=-0.044, w=0.0190, h=0.0170, r=0.0080), dict(y=0.044, w=0.0190, h=0.0170, r=0.0080)],
                  loc=(gx, yc, gz), rot=(0, tilt, 0), mat='rubber', bevel=0.0, interp=0)
    gr = []
    for k in range(9):
        yy = yc - 0.036 + k * 0.009
        gr.append(((0.030, 0.0022, 0.0030), (gx + ux * 0.0090, yy, gz + uz * 0.0090), (0, tilt, 0)))
    b.cut(grip, mbox(b, 'ch_gr', gr, bevel=0))
    px, pz = at(0.0190)
    b.cyl('ch_pivot', 0.0040, 0.0400, (px - 0.0020, yc, pz), mat='bare', segs=14)


@part(id="lmg_barrel_std", name="Quick-Change Barrel 465", slot="barrel", fits=["lmg"], mods={},
      desc="465 mm quick-change barrel with folding carry handle, gas regulator and front sight.")
def lmg_barrel_std(b):
    lmg_barrel(b, 0.465, 0.300)
    b.sockets[-1]['default'] = 'mz_flash_hider'


@part(id="lmg_barrel_short", name="Assault Barrel 349", slot="barrel", fits=["lmg"],
      mods={"range": -0.18, "velocity": -0.08, "spread": 0.10, "recoil": 0.08, "loudness": 0.08,
            "mobility": 0.08, "adsTime": -0.08},
      desc="349 mm short barrel without carry handle. Handy for room work, loses reach and gets loud.")
def lmg_barrel_short(b):
    lmg_barrel(b, 0.349, 0.240, r_body=0.0118, handle=False)
    b.sockets[-1]['default'] = 'mz_compensator'


@part(id="lmg_barrel_heavy", name="Heavy Fluted Barrel 520", slot="barrel", fits=["lmg"],
      mods={"range": 0.15, "velocity": 0.05, "spread": -0.15, "recoil": -0.06, "mobility": -0.08, "adsTime": 0.08},
      desc="520 mm heavy fluted profile for sustained fire. Tight groups, a lot of weight up front.")
def lmg_barrel_heavy(b):
    lmg_barrel(b, 0.520, 0.335, r_body=0.0145, fluted=True)
    b.sockets[-1]['default'] = 'mz_brake'


# ============================================================================ handguards
HG_HW, HG_TOP, HG_BOT = 0.024, 0.022, -0.038
HG_ZC, HG_H = (HG_TOP + HG_BOT) / 2, HG_TOP - HG_BOT


def hg_shell(b, L, mat, rt=0.0120, rb=0.0100, flare=True):
    main = dict(w=2 * HG_HW, h=HG_H, z=HG_ZC, rt=rt, rb=rb)
    secs = [dict(main, y=0.0005, w=2 * HG_HW - 0.002, h=HG_H - 0.002), dict(main, y=0.0030)]
    y = 0.025
    while y < L - 0.030:
        secs.append(dict(main, y=y))
        y += 0.025
    secs.append(dict(main, y=L - 0.0030))
    if flare:
        secs[-1] = dict(main, y=L - 0.0180)
        secs = [sc for sc in secs if sc['y'] <= L - 0.018]
        secs += [dict(main, y=L - 0.0100, h=HG_H + 0.0080, z=HG_ZC - 0.0040, rb=rb + 0.003),
                 dict(main, y=L - 0.0020, h=HG_H + 0.0100, z=HG_ZC - 0.0050, rb=rb + 0.004)]
    secs.append(dict(main, y=L, w=2 * HG_HW - 0.003, h=secs[-1]['h'] - 0.003, z=secs[-1]['z'], rb=secs[-1]['rb']))
    body = b.loft('hg', secs, mat=mat, bevel=0.0008)
    b.cut(body, b.cyl('hg_bore', 0.0180, L + 0.02, (0, L / 2, 0), segs=32))
    b.cut(body, b.box('hg_gas', (0.0200, L + 0.02, 0.0260), (0, L / 2, -0.0170), bevel=0))
    return body


def hg_sockets(b, y_side, y_bot, bottom_default=None):
    b.socket('rail_bottom', (0, y_bot, HG_BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0),
             default=bottom_default)
    b.socket('rail_left', (-HG_HW, y_side, -0.0090), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HG_HW, y_side, -0.0090), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))


def mlok_slots(ys, bottom_ys=None):
    s = []
    for yc in ys:
        s += [(0.032, 0.0070, 0.016, (HG_HW, yc, -0.0090)), (0.032, 0.0070, 0.016, (-HG_HW, yc, -0.0090))]
    for yc in (bottom_ys if bottom_ys is not None else ys):
        s.append((0.032, 0.0070, 0.016, (0, yc, HG_BOT), (0, 90, 0)))
    return s


@part(id="lmg_hg_heatshield", name="Polymer Heat-Shield Forend", slot="handguard", fits=["lmg"], mods={},
      desc="Vented polymer forend with an integral bipod folded into its lower corners.")
def lmg_hg_heatshield(b):
    L = 0.200
    body = hg_shell(b, L, 'secondary')
    # top heat vents: transverse slots along the crown and angled rows on the shoulders
    vents = [(0.020, 0.0050, 0.010, (0, 0.030 + i * 0.016, HG_TOP), (0, 90, 90)) for i in range(9)]
    vents += [(0.012, 0.0045, 0.008, (sx * 0.0185, 0.038 + i * 0.016, 0.0150), (0, -sx * 45, 0))
              for i in range(8) for sx in (1, -1)]
    b.cut(body, mslot(b, 'vents', vents))
    b.cut(body, mslot(b, 'mlok', mlok_slots([0.070, 0.110], [0.075, 0.115])))
    # bipod leg channels in the lower corners (separate cutters)
    for sx in (1, -1):
        b.cut(body, b.cyl('chan%d' % sx, 0.0058, 0.150, (sx * 0.0200, 0.1080, -0.0335), segs=16))
    # metal heat liner visible through the vents
    b.tube('liner', 0.0182, 0.0172, L - 0.010, (0, L / 2, 0), mat='metal', segs=28, bevel=0)
    # folded bipod: pivot block at the front, two telescoping legs, rubber feet at the rear
    pv = b.loft('bp_pivot', [dict(y=L - 0.0160, w=0.0500, h=0.0140, z=-0.0380, r=0.0050),
                             dict(y=L + 0.0040, w=0.0500, h=0.0140, z=-0.0380, r=0.0050)], mat='metal', bevel=0.0008,
                interp=0)
    b.cut(pv, b.cyl('pv_bore', 0.0180, 0.03, (0, L - 0.006, 0), segs=24))
    b.cyl('bp_pin', 0.0026, 0.0540, (0, L - 0.0060, -0.0360), axis='X', mat='bare', segs=12)
    for sx in (1, -1):
        x = sx * 0.0200
        b.cyl('leg%d' % sx, 0.0044, 0.1100, (x, 0.1350, -0.0335), mat='metal', segs=14)
        b.cyl('leg_in%d' % sx, 0.0036, 0.0500, (x, 0.0600, -0.0335), mat='bare', segs=12)
        b.lathe('leg_cl%d' % sx, [(0, 0.0052), (0.0080, 0.0052)], loc=(x, 0.0780, -0.0335), mat='metal', segs=14)
        b.lathe('foot%d' % sx, [(0.0, 0.0030), (0.0020, 0.0052), (0.0110, 0.0052), (0.0140, 0.0030)],
                loc=(x, 0.0260, -0.0335), mat='rubber', segs=14)
    b.text('t_hg', 'VARGR', 0.0035, (HG_HW + 0.0001, 0.150, -0.0090), side='right')
    hg_sockets(b, 0.090, 0.095)
    b.fx('hand_l', (0, 0.110, HG_BOT))


@part(id="lmg_hg_mlok", name="M-LOK Alloy Forend", slot="handguard", fits=["lmg"],
      mods={"recoil": -0.03, "spread": -0.04, "mobility": -0.03, "adsTime": 0.03},
      desc="Machined alloy forend with M-LOK slots on three faces; ships with a bottom rail section.")
def lmg_hg_mlok(b):
    L = 0.200
    body = hg_shell(b, L, 'primary', rt=0.0100, rb=0.0080, flare=False)
    ys = [0.050, 0.100, 0.150]
    b.cut(body, mslot(b, 'mlok', mlok_slots(ys)))
    vents = []
    for yc in (0.075, 0.125):
        for sx in (1, -1):
            vents.append((0.018, 0.0055, 0.010, (sx * 0.0195, yc, -0.0335), (0, 90 - sx * 45, 0)))
            vents.append((0.014, 0.0050, 0.010, (sx * 0.0195, yc, 0.0175), (0, -90 + sx * 45, 0)))
    b.cut(body, mslot(b, 'vents', vents))
    b.cut(body, mslot(b, 'top_sl', [(0.024, 0.0050, 0.010, (0, 0.030 + i * 0.035, HG_TOP), (0, 90, 0)) for i in range(5)]))
    # rear clamp: cap screws, front lip
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0090, 0.0230):
            b.screw('sc%d_%d' % (sx, int(yy * 1e4)), (sx * HG_HW, yy, -0.0240), axis=ax, r=0.0024, height=0.0012)
    lip = b.loft('lip', [dict(y=L - 0.0060, w=0.0500, h=HG_H + 0.002, z=HG_ZC, rt=0.0110, rb=0.0090),
                         dict(y=L, w=0.0490, h=HG_H + 0.001, z=HG_ZC, rt=0.0105, rb=0.0085)], mat='primary',
                 bevel=0.0006, interp=0)
    b.cut(lip, b.cyl('lip_bore', 0.0180, 0.02, (0, L - 0.003, 0), segs=28))
    b.cut(lip, b.box('lip_gas', (0.0200, 0.02, 0.0260), (0, L - 0.003, -0.0170), bevel=0))
    b.cyl('qd', 0.0060, 0.0034, (-HG_HW - 0.0010, 0.0180, 0.0060), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_in', 0.0029, 0.0036, (-HG_HW - 0.0014, 0.0180, 0.0060), axis='X', mat='secondary', segs=12)
    hg_sockets(b, 0.100, 0.100, bottom_default='rail_long>acc_bipod')
    b.fx('hand_l', (0, 0.085, HG_BOT))


@part(id="lmg_hg_short_vfg", name="Short Forend with Grip", slot="handguard", fits=["lmg"],
      mods={"recoil": -0.08, "adsTime": -0.04, "spread": 0.06, "loudness": 0.03},
      desc="Stubby polymer forend with a moulded vertical grip. Controls climb, but the short heat shield lets the hand drift.")
def lmg_hg_short_vfg(b):
    L = 0.140
    body = hg_shell(b, L, 'secondary', flare=False)
    gr = [((0.0500, 0.0030, 0.0018), (0, 0.020 + i * 0.008, HG_TOP)) for i in range(12)]
    b.cut(body, mbox(b, 'top_gr', gr, bevel=0))
    b.cut(body, mslot(b, 'mlok', mlok_slots([0.035, 0.075], [0.035])))
    # vertical grip, front, with finger ridges and a flared cap
    yc = 0.100
    g = zloft(b, 'vgrip', [dict(z=HG_BOT - 0.0850, w=0.0300, d=0.0320, r=0.0120),
                           dict(z=HG_BOT - 0.0700, w=0.0290, d=0.0300, r=0.0120),
                           dict(z=HG_BOT - 0.0520, w=0.0300, d=0.0320, r=0.0130),
                           dict(z=HG_BOT - 0.0300, w=0.0280, d=0.0300, r=0.0120),
                           dict(z=HG_BOT - 0.0080, w=0.0300, d=0.0340, r=0.0120),
                           dict(z=HG_BOT + 0.0060, w=0.0340, d=0.0420, r=0.0100)], yc=yc, mat='secondary', bevel=0.0)
    b.cut(g, mbox(b, 'vg_gr', [((0.0400, 0.0020, 0.0018), (0, yc + 0.0160, HG_BOT - 0.012 - i * 0.0060))
                               for i in range(10)], bevel=0))
    b.cut(g, mbox(b, 'vg_gr2', [((0.0400, 0.0020, 0.0018), (0, yc - 0.0160, HG_BOT - 0.012 - i * 0.0060))
                                for i in range(10)], bevel=0))
    b.lathe('vg_cap', [(0.0, 0.0150), (0.0040, 0.0175), (0.0080, 0.0165), (0.0095, 0.0001)],
            loc=(0, yc, HG_BOT - 0.0840), axis='Z', rot=(180, 0, 0), mat='rubber', segs=28)
    b.text('t_hg', 'VARGR', 0.0030, (HG_HW + 0.0001, 0.110, -0.0090), side='right')
    hg_sockets(b, 0.055, 0.035)
    b.fx('hand_l', (0, yc, HG_BOT - 0.045))


# ============================================================================ stocks
# Stock-local: origin at the receiver's rear face, 4 mm below the bore. Receiver body spans z [-0.028, +0.030].

def stock_plate(b, depth=0.008, mat='metal'):
    b.loft('if_plate', [dict(y=-depth, w=0.0460, h=0.0520, z=0.0010, rt=0.0060, rb=0.0040),
                        dict(y=0.0, w=0.0480, h=0.0540, z=0.0010, rt=0.0065, rb=0.0040)], mat=mat, bevel=0.0007,
           interp=0)


def butt_pad(b, y0, ztop, zbot, width, mat='rubber', depth=0.014):
    pad = side(b, 'pad', [(y0 + 0.002, ztop), (y0 - depth, ztop + 0.002, 0.006), (y0 - depth - 0.0015, zbot + 0.003, 0.006),
                          (y0 - 0.002, zbot - 0.003, 0.004), (y0 + 0.002, zbot)], width, r=0.003, mat=mat,
               round=min(0.006, width * 0.3))
    n = int((ztop - zbot) / 0.011)
    b.cut(pad, mbox(b, 'pad_gr', [((width + 0.01, 0.0030, 0.0018), (0, y0 - depth - 0.0015, ztop - 0.008 - i * 0.011))
                                  for i in range(n)], bevel=0))


@part(id="lmg_stock_polymer", name="Buffered Polymer Stock", slot="stock", fits=["lmg"], mods={},
      desc="Solid polymer stock on an exposed hydraulic recoil buffer. The steady default.")
def lmg_stock_polymer(b):
    stock_plate(b)
    # hydraulic buffer: housing, rubber bellows, collar entering the stock
    b.lathe('buf_house', [(0.0, 0.0175), (0.0120, 0.0175), (0.0135, 0.0160)], loc=(0, -0.0080, 0.0080),
            rot=(0, 0, 180), mat='metal', segs=28)
    pts = [(0.0, 0.0150)]
    y = 0.0005
    for k in range(6):
        pts += [(y + 0.0010, 0.0152), (y + 0.0025, 0.0170), (y + 0.0035, 0.0170), (y + 0.0050, 0.0152)]
        y += 0.0050
    pts += [(y + 0.0010, 0.0150)]
    b.lathe('bellows', pts, loc=(0, -0.0210, 0.0080), rot=(0, 0, 180), mat='rubber', segs=28)
    b.lathe('buf_collar', [(0.0, 0.0175), (0.0200, 0.0175)], loc=(0, -0.0210 - y - 0.0005, 0.0080), rot=(0, 0, 180),
            mat='metal', segs=28)
    b.cyl('buf_rod', 0.0060, 0.0360, (0, -0.0300, -0.0170), mat='bare', segs=16)
    side(b, 'web', [(-0.0060, -0.0240), (-0.0060, -0.0100), (-0.0300, -0.0080), (-0.0620, -0.0110),
                    (-0.0620, -0.0300), (-0.0300, -0.0270)], 0.0300, r=0.003, mat='secondary', round=0.0060)
    body = side(b, 'stock', [(-0.0560, 0.0270, 0.004), (-0.1500, 0.0300, 0.030), (-0.2480, 0.0340, 0.008),
                             (-0.2640, 0.0380, 0.004), (-0.2640, -0.1000, 0.004), (-0.2480, -0.1040, 0.006),
                             (-0.1900, -0.0880, 0.030), (-0.1100, -0.0560, 0.030), (-0.0560, -0.0320, 0.004)],
                0.0440, r=0.003, mat='secondary', round=0.0120, n=4)
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, fillet([(-0.0800, 0.0120), (-0.2200, 0.0170), (-0.2300, -0.0700),
                                                    (-0.1700, -0.0640), (-0.1000, -0.0300)], 0.008), 0.0040,
                              loc=(sx * 0.0215, 0, 0)))
    # moulded cheek riser along the comb
    b.loft('cheek', [dict(y=-0.2500, w=0.0360, h=0.0080, z=0.0350, r=0.0035),
                     dict(y=-0.2300, w=0.0380, h=0.0100, z=0.0360, r=0.0045),
                     dict(y=-0.1500, w=0.0360, h=0.0090, z=0.0320, r=0.0040),
                     dict(y=-0.1000, w=0.0200, h=0.0040, z=0.0290, r=0.0018)], mat='secondary', bevel=0.0)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('sc%d' % sx, (sx * 0.0195, -0.0700, 0.0000), axis=ax, r=0.0028, height=0.0012)
    b.cut(body, mslot(b, 'sling', [(0.0200, 0.0060, 0.06, (0, -0.2420, -0.0820), (90, 0, 0))]))
    butt_pad(b, -0.2640, 0.0385, -0.1000, 0.0450)


@part(id="lmg_stock_skeleton", name="Skeleton Stock", slot="stock", fits=["lmg"],
      mods={"mobility": 0.04, "adsTime": -0.04, "recoil": 0.06},
      desc="Fixed alloy skeleton stock with a fold-up shoulder rest. Lighter, kicks a little more.")
def lmg_stock_skeleton(b):
    stock_plate(b)
    fr = side(b, 'frame', [(-0.0040, 0.0280, 0.004), (-0.2500, 0.0300, 0.006), (-0.2580, 0.0360, 0.004),
                           (-0.2580, -0.1000, 0.004), (-0.2460, -0.1020, 0.006), (-0.0400, -0.0300, 0.012),
                           (-0.0040, -0.0260, 0.004)], 0.0300, r=0.003, mat='primary', round=0.0060, n=4)
    b.cut(fr, b.profile('win1', fillet([(-0.0300, 0.0170), (-0.1150, 0.0190), (-0.1150, -0.0430), (-0.0450, -0.0190)],
                                       0.006), 0.06))
    b.cut(fr, b.profile('win2', fillet([(-0.1300, 0.0190), (-0.2350, 0.0215), (-0.2350, -0.0830), (-0.1300, -0.0490)],
                                       0.006), 0.06))
    # cheek pad on the top strut
    b.loft('cheek', [dict(y=-0.2300, w=0.0340, h=0.0100, z=0.0310, r=0.0045),
                     dict(y=-0.1700, w=0.0360, h=0.0110, z=0.0315, r=0.0050),
                     dict(y=-0.1100, w=0.0320, h=0.0090, z=0.0305, r=0.0040)], mat='rubber', bevel=0.0)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy, zz in ((-0.0150, 0.0080), (-0.0150, -0.0150), (-0.1225, -0.0150)):
            b.screw('cs%d_%d' % (sx, int(-yy * 1e4 + zz * 1e3)), (sx * 0.0150, yy, zz), axis=ax, r=0.0024, height=0.0010)
    butt_pad(b, -0.2580, 0.0370, -0.1000, 0.0360)
    # shoulder rest: hinged plate standing up and back from the butt top
    b.loft('sr_block', [dict(y=-0.2560, w=0.0300, h=0.0100, z=0.0340, r=0.0030),
                        dict(y=-0.2380, w=0.0300, h=0.0080, z=0.0330, r=0.0030)], mat='primary', bevel=0.0006, interp=0)
    b.cyl('sr_hinge', 0.0035, 0.0340, (0, -0.2560, 0.0380), axis='X', mat='bare', segs=14)
    side(b, 'sr_plate', [(-0.2540, 0.0345), (-0.2540, 0.0415, 0.002), (-0.2950, 0.0480, 0.006), (-0.3000, 0.0440, 0.003),
                         (-0.2620, 0.0345)], 0.0320, r=0.0015, mat='primary', round=0.0030)
    b.tube('sling', 0.0050, 0.0026, 0.0100, (0, -0.2400, -0.0880), axis='X', mat='metal', segs=16)


@part(id="lmg_stock_collapsible", name="Collapsible Stock", slot="stock", fits=["lmg"],
      mods={"adsTime": -0.06, "mobility": 0.05, "recoil": 0.08, "spread": 0.04},
      desc="Six-position polymer stock on a buffer tube adapter. Adjustable and lighter than the buffered stock.")
def lmg_stock_collapsible(b):
    stock_plate(b)
    b.loft('adapt', [dict(y=-0.0300, w=0.0360, h=0.0380, z=0.0050, r=0.0090),
                     dict(y=-0.0080, w=0.0440, h=0.0500, z=0.0020, rt=0.0060, rb=0.0050)], mat='primary', bevel=0.0007,
           interp=1)
    b.lathe('tube', [(0.0, 0.0148), (0.1800, 0.0148), (0.1830, 0.0138), (0.1850, 0.0120)], loc=(0, -0.0280, 0.0080),
            rot=(0, 0, 180), mat='metal', segs=32)
    b.lathe('castle', [(0.0, 0.0160), (0.0006, 0.0175), (0.0070, 0.0175), (0.0076, 0.0160)], loc=(0, -0.0300, 0.0080),
            rot=(0, 0, 180), mat='metal', segs=32)
    b.loft('rib', [dict(y=-0.2000, w=0.0076, h=0.0050, z=-0.0068, r=0.0016),
                   dict(y=-0.0400, w=0.0076, h=0.0050, z=-0.0068, r=0.0016)], mat='metal', bevel=0.0005, interp=0)
    body = b.loft('stock', [dict(y=-0.2560, w=0.0420, h=0.1300, z=-0.0300, rt=0.0100, rb=0.0070),
                            dict(y=-0.2340, w=0.0430, h=0.1220, z=-0.0330, rt=0.0110, rb=0.0080),
                            dict(y=-0.1950, w=0.0420, h=0.0820, z=-0.0130, rt=0.0130, rb=0.0100),
                            dict(y=-0.1550, w=0.0390, h=0.0480, z=0.0040, rt=0.0150, rb=0.0120),
                            dict(y=-0.1200, w=0.0370, h=0.0400, z=0.0080, rt=0.0170, rb=0.0130)],
                  mat='secondary', bevel=0.0012)
    b.cut(body, b.profile('win', fillet([(-0.1700, -0.0230), (-0.2240, -0.0230, 0.006), (-0.2240, -0.0780, 0.004)], 0.004),
                          0.06))
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.2200, -0.1400, 0.0000, 0.0160, 0.0050), 0.010, loc=(sx * 0.0240, 0, 0)))
    b.loft('cheek', [dict(y=-0.2520, w=0.0330, h=0.0090, z=0.0330, r=0.0040),
                     dict(y=-0.2300, w=0.0340, h=0.0105, z=0.0310, r=0.0045),
                     dict(y=-0.1800, w=0.0320, h=0.0090, z=0.0270, r=0.0042),
                     dict(y=-0.1500, w=0.0200, h=0.0040, z=0.0250, r=0.0018)], mat='secondary', bevel=0.0006)
    butt_pad(b, -0.2550, 0.0350, -0.0950, 0.0430)
    side(b, 'adj_lever', [(-0.1230, -0.0120), (-0.1600, -0.0170, 0.004), (-0.1605, -0.0220, 0.002),
                          (-0.1245, -0.0185, 0.002)], 0.0110, mat='secondary', round=0.0030)
    mcyl(b, 'qd', [(0.0062, 0.0440, (0, -0.2380, 0.0120))], mat='metal', segs=20)
    mcyl(b, 'qd_in', [(0.0030, 0.0446, (0, -0.2380, 0.0120))], mat='secondary', segs=10)


@part(id="lmg_stock_para", name="Para Folding Stock", slot="stock", fits=["lmg"],
      mods={"adsTime": -0.10, "mobility": 0.08, "recoil": 0.15, "spread": 0.10},
      desc="Compact tubular side-folding stock for vehicle and airborne crews. Fast, but a poor shoulder weld.")
def lmg_stock_para(b):
    stock_plate(b)
    hb = b.loft('hinge_blk', [dict(y=-0.0380, w=0.0300, h=0.0440, z=-0.0020, rt=0.0080, rb=0.0060),
                              dict(y=-0.0080, w=0.0420, h=0.0500, z=0.0000, rt=0.0060, rb=0.0050)],
                mat='primary', bevel=0.0008, interp=1)
    b.cut(hb, mslot(b, 'hb_sl', [(0.016, 0.0050, 0.06, (0, -0.0220, 0.0000), (90, 0, 0))]))
    for k, z in enumerate((-0.0160, 0.0, 0.0160)):
        b.cyl('knuckle%d' % k, 0.0050, 0.0120, (0.0170, -0.0300, z), axis='Z', mat='metal', segs=16, bevel=0.0005)
    b.cyl('hinge_pin', 0.0020, 0.0440, (0.0170, -0.0300, 0.0), axis='Z', mat='bare', segs=10)
    b.box('lock_btn', (0.0060, 0.0080, 0.0100), (-0.0165, -0.0250, 0.0080), mat='bare', bevel=0.0012)
    # tubes
    for sx in (1, -1):
        ycyl(b, 'tube_t%d' % sx, 0.0055, (sx * 0.0100, -0.0350, 0.0140), (sx * 0.0100, -0.1900, 0.0180))
        ycyl(b, 'tube_b%d' % sx, 0.0055, (sx * 0.0100, -0.0350, -0.0170), (sx * 0.0100, -0.1840, -0.0720))
    ycyl(b, 'brace', 0.0040, (0, -0.1100, 0.0150), (0, -0.1100, -0.0440), mat='metal')
    mcyl(b, 'brace_x', [(0.0045, 0.0300, (0, -0.1100, 0.0160)), (0.0045, 0.0300, (0, -0.1100, -0.0440))], segs=14)
    # curved butt plate with rubber pad
    side(b, 'butt', [(-0.1820, 0.0300), (-0.1960, 0.0310, 0.004), (-0.1990, -0.0400, 0.030), (-0.1950, -0.0880, 0.004),
                     (-0.1810, -0.0860), (-0.1850, -0.0400, 0.030)], 0.0360, r=0.003, mat='primary', round=0.0050)
    butt_pad(b, -0.1980, 0.0300, -0.0880, 0.0380, depth=0.008)


# ============================================================================ belt containers
@part(id="lmg_belt_100", name="100-Round Soft Pouch", slot="magazine", fits=["lmg"], mods={},
      props={"magSize": 100, "reloadTime": 5.0, "visibleRounds": 8},
      desc="Nylon belt pouch on a rigid frame. Light and quiet, the standard load.")
def lmg_belt_100(b):
    belt_adapter(b)
    XC, W, D = -0.0160, 0.0780, 0.1000
    b.loft('frame', [dict(y=-D / 2, w=W, h=0.0060, x=XC, z=-0.0100, r=0.0020),
                     dict(y=D / 2, w=W, h=0.0060, x=XC, z=-0.0100, r=0.0020)], mat='secondary', bevel=0.0006, interp=0)
    # puffy fabric body (bulges at mid height)
    ZT = -0.0130
    body = b.loft('pouch', [dict(y=-D / 2 + 0.001, w=W - 0.016, h=0.092, x=XC, z=ZT - 0.047, rt=0.010, rb=0.020),
                            dict(y=-D / 2 + 0.008, w=W, h=0.103, x=XC, z=ZT - 0.0525, rt=0.014, rb=0.026),
                            dict(y=-0.020, w=W + 0.006, h=0.107, x=XC, z=ZT - 0.0545, rt=0.016, rb=0.030),
                            dict(y=0.020, w=W + 0.006, h=0.107, x=XC, z=ZT - 0.0545, rt=0.016, rb=0.030),
                            dict(y=D / 2 - 0.008, w=W, h=0.103, x=XC, z=ZT - 0.0525, rt=0.014, rb=0.026),
                            dict(y=D / 2 - 0.001, w=W - 0.016, h=0.092, x=XC, z=ZT - 0.047, rt=0.010, rb=0.020)],
                  mat='secondary', bevel=0.0, segs=6, interp=2)
    # piped seams round the front and back faces
    for sy in (1, -1):
        b.loft('seam%d' % sy, [dict(y=sy * (D / 2 - 0.006) - 0.0015, w=W + 0.002, h=0.1045, x=XC, z=ZT - 0.0530, rt=0.0145, rb=0.027),
                               dict(y=sy * (D / 2 - 0.006) + 0.0015, w=W + 0.002, h=0.1045, x=XC, z=ZT - 0.0530, rt=0.0145, rb=0.027)],
               mat='rubber', bevel=0.0, segs=6, interp=0)
    # webbing: two vertical straps round the pouch, MOLLE rows on the front face, buckle
    for k, yy in enumerate((-0.026, 0.026)):
        b.loft('strap%d' % k, [dict(y=yy - 0.0125, w=W + 0.009, h=0.109, x=XC, z=ZT - 0.0555, rt=0.017, rb=0.031),
                               dict(y=yy + 0.0125, w=W + 0.009, h=0.109, x=XC, z=ZT - 0.0555, rt=0.017, rb=0.031)],
               mat='rubber', bevel=0.0, segs=5, interp=0)
    for k in range(3):
        b.box('molle%d' % k, (0.060, 0.0030, 0.0110), (XC, D / 2 - 0.0002, ZT - 0.030 - k * 0.022), mat='rubber',
              bevel=0.0008)
        mbox(b, 'tack%d' % k, [((0.0040, 0.0020, 0.0120), (XC + dx, D / 2 + 0.0012, ZT - 0.030 - k * 0.022))
                               for dx in (-0.020, 0.0, 0.020)], mat='secondary', bevel=0.0003)
    b.box('buckle', (0.0040, 0.0200, 0.0180), (XC + W / 2 + 0.0060, 0.026, ZT - 0.060), mat='metal', bevel=0.0012)
    b.box('buckle_f', (0.0040, 0.0200, 0.0180), (XC + W / 2 + 0.0060, -0.026, ZT - 0.060), mat='metal', bevel=0.0012)
    # top flap with a pull tab
    b.loft('flap', [dict(y=-D / 2, w=W - 0.030, h=0.0040, x=XC + 0.015, z=-0.0150, r=0.0018),
                    dict(y=D / 2 + 0.004, w=W - 0.030, h=0.0040, x=XC + 0.015, z=-0.0150, r=0.0018)],
           mat='secondary', bevel=0.0004, interp=0)
    b.box('tab', (0.0200, 0.0060, 0.0180), (XC + 0.015, D / 2 + 0.0055, -0.0240), mat='rubber', bevel=0.0010)
    b.text('t_cnt', '100', 0.0080, (XC + W / 2 + 0.0035, -0.004, ZT - 0.080), side='right')
    belt_spout(b, ztop=-0.0020, zbot=-0.0260)
    belt_rounds(b, 8)


@part(id="lmg_belt_200", name="200-Round Hard Box", slot="magazine", fits=["lmg"],
      mods={"mobility": -0.08, "adsTime": 0.06},
      props={"magSize": 200, "reloadTime": 6.0, "visibleRounds": 8},
      desc="Ribbed polymer ammo box for sustained fire. Twice the belt, noticeably heavier.")
def lmg_belt_200(b):
    belt_adapter(b, mat='metal')
    XC, W, D, H = -0.0170, 0.0880, 0.1180, 0.1300
    ZT = -0.0080
    body = b.loft('box', [dict(y=-D / 2, w=W - 0.004, h=H - 0.004, x=XC, z=ZT - H / 2, rt=0.004, rb=0.008),
                          dict(y=-D / 2 + 0.003, w=W, h=H, x=XC, z=ZT - H / 2, rt=0.005, rb=0.010),
                          dict(y=D / 2 - 0.003, w=W, h=H, x=XC, z=ZT - H / 2, rt=0.005, rb=0.010),
                          dict(y=D / 2, w=W - 0.004, h=H - 0.004, x=XC, z=ZT - H / 2, rt=0.004, rb=0.008)],
                  mat='secondary', bevel=0.0008, interp=0)
    # recessed panels on the sides and the front/back
    for sx in (1, -1):
        b.cut(body, b.profile('pk%d' % sx, rrect(-0.046, 0.046, ZT - 0.118, ZT - 0.024, 0.006), 0.0030,
                              loc=(XC + sx * W / 2, 0, 0)))
    for sy in (1, -1):
        b.cut(body, b.box('pkf%d' % sy, (W - 0.024, 0.0030, 0.090), (XC, sy * D / 2, ZT - 0.072), bevel=0))
    # horizontal ribs in the side panels
    for sx in (1, -1):
        mbox(b, 'ribs%d' % sx, [((0.0030, 0.088, 0.0040), (XC + sx * (W / 2 - 0.0005), 0, ZT - 0.040 - k * 0.018))
                               for k in range(5)], mat='secondary', bevel=0.0008)
    # lid with hinge and a spring latch on the front, folding carry handle on the right
    b.loft('lid', [dict(y=-D / 2 - 0.002, w=W + 0.003, h=0.0120, x=XC, z=ZT - 0.006, r=0.0030),
                   dict(y=D / 2 + 0.002, w=W + 0.003, h=0.0120, x=XC, z=ZT - 0.006, r=0.0030)],
           mat='secondary', bevel=0.0008, interp=0)
    b.cyl('hinge', 0.0030, D - 0.010, (XC + W / 2 + 0.0010, 0, ZT - 0.0120), mat='metal', segs=12)
    b.box('latch', (0.0240, 0.0060, 0.0300), (XC + 0.012, D / 2 + 0.0030, ZT - 0.022), mat='metal', bevel=0.0012)
    b.box('latch_b', (0.0300, 0.0040, 0.0080), (XC + 0.012, D / 2 + 0.0035, ZT - 0.040), mat='metal', bevel=0.0008)
    for sy in (-0.032, 0.032):
        b.cyl('hdl_lug%d' % int(sy * 1e3), 0.0040, 0.0080, (XC + W / 2 + 0.0030, sy, ZT - 0.0700), axis='X',
              mat='metal', segs=14)
    b.box('hdl', (0.0050, 0.0720, 0.0060), (XC + W / 2 + 0.0055, 0, ZT - 0.0800), mat='metal', bevel=0.0018)
    # translucent round-count strip on the left
    b.cut(body, b.box('win_cut', (0.0080, 0.0120, 0.080), (XC - W / 2, -0.030, ZT - 0.072), bevel=0))
    b.box('win', (0.0040, 0.0120, 0.080), (XC - W / 2 + 0.0010, -0.030, ZT - 0.072), mat='window', bevel=0.0004)
    mbox(b, 'win_marks', [((0.0010, 0.0050, 0.0010), (XC - W / 2 - 0.0012, -0.0215, ZT - 0.040 - k * 0.016))
                          for k in range(4)], mat='mark', bevel=0)
    b.text('t_cnt', '200 RDS 5.56', 0.0050, (XC + W / 2 + 0.0002, 0.0, ZT - 0.112), side='right')
    belt_spout(b, ztop=-0.0010, zbot=-0.0180, mat='metal')
    belt_rounds(b, 8)


@part(id="lmg_belt_60", name="60-Round Belt Drum", slot="magazine", fits=["lmg"],
      mods={"mobility": 0.05, "adsTime": -0.04},
      props={"magSize": 60, "reloadTime": 4.5, "visibleRounds": 8},
      desc="Compact belt drum for assault use. Quick to swap and light, runs dry fast.")
def lmg_belt_60(b):
    belt_adapter(b)
    XC, R, W = -0.0170, 0.0470, 0.0680
    DZ = -0.0140 - R
    x0 = XC - W / 2
    drum = [(0.0, 0.0420), (0.0020, 0.0455), (0.0045, R), (0.0130, R), (0.0135, R + 0.0015), (0.0175, R + 0.0015),
            (0.0180, R), (W - 0.0180, R), (W - 0.0175, R + 0.0015), (W - 0.0135, R + 0.0015), (W - 0.0130, R),
            (W - 0.0045, R), (W - 0.0020, 0.0455), (W, 0.0420)]
    b.lathe('drum', drum, loc=(x0, 0, DZ), axis='X', mat='secondary', segs=48)
    # neck joining the drum to the frame
    b.loft('neck', [dict(y=-0.0380, w=W - 0.004, h=0.0200, x=XC, z=-0.0170, r=0.0040),
                    dict(y=0.0380, w=W - 0.004, h=0.0200, x=XC, z=-0.0170, r=0.0040)], mat='secondary', bevel=0.0008,
           interp=0)
    b.loft('frame', [dict(y=-0.0420, w=W, h=0.0060, x=XC, z=-0.0100, r=0.0020),
                     dict(y=0.0420, w=W, h=0.0060, x=XC, z=-0.0100, r=0.0020)], mat='secondary', bevel=0.0006, interp=0)
    # face caps with winding key (right) and count dimples (left)
    b.lathe('cap_r', [(0.0, 0.0420), (0.0020, 0.0400), (0.0030, 0.0300), (0.0034, 0.0001)], loc=(x0 + W, 0, DZ),
            axis='X', mat='secondary', segs=40)
    b.lathe('cap_l', [(-0.0034, 0.0001), (-0.0030, 0.0300), (-0.0020, 0.0400), (0.0, 0.0420)], loc=(x0, 0, DZ),
            axis='X', mat='secondary', segs=40)
    b.lathe('key_hub', [(0, 0.0120), (0.0040, 0.0120), (0.0050, 0.0100), (0.0055, 0.0001)], loc=(x0 + W + 0.0030, 0, DZ),
            axis='X', mat='metal', segs=24)
    b.loft('key_wing', [dict(y=-0.0200, w=0.0060, h=0.0060, x=x0 + W + 0.0090, z=DZ, r=0.0028),
                        dict(y=-0.0150, w=0.0060, h=0.0090, x=x0 + W + 0.0090, z=DZ, r=0.0030),
                        dict(y=0.0150, w=0.0060, h=0.0090, x=x0 + W + 0.0090, z=DZ, r=0.0030),
                        dict(y=0.0200, w=0.0060, h=0.0060, x=x0 + W + 0.0090, z=DZ, r=0.0028)], mat='metal',
           bevel=0.0004, interp=1)
    for k in range(10):
        a = math.radians(k * 25 + 110)
        b.cyl('dot%d' % k, 0.0013, 0.0008, (x0 - 0.0034, 0.033 * math.cos(a), DZ + 0.033 * math.sin(a)), axis='X',
              mat='accent' if k == 0 else 'secondary', segs=8, bevel=0)
    # feet and a front latch strap
    b.loft('foot', [dict(y=-0.0260, w=W - 0.010, h=0.0100, x=XC, z=DZ - R + 0.0030, r=0.0035),
                    dict(y=0.0260, w=W - 0.010, h=0.0100, x=XC, z=DZ - R + 0.0030, r=0.0035)], mat='secondary',
           bevel=0.0010, interp=0)
    b.text('t_cnt', '60', 0.0070, (x0 + W + 0.0035, 0.0, DZ - 0.026), side='right')
    belt_spout(b, ztop=-0.0020, zbot=-0.0220)
    belt_rounds(b, 8)


# ============================================================================ walnut forend with steel heat shield
@part(id="lmg_hg_walnut", name="Walnut Forend, Steel Heat Shield", slot="handguard", fits=["lmg"],
      mods={"recoil": -0.05, "spread": -0.02, "mobility": -0.05, "adsTime": 0.04},
      desc="Oiled walnut lower with finger grooves and steel M-LOK inlays under a slotted steel heat shield. "
           "Dense and steady in long bursts, the heaviest forend on the gun.")
def lmg_hg_walnut(b):
    L = 0.200
    ZS = 0.0030                                   # split line between the walnut lower and the steel shield
    body = hg_shell(b, L, 'wood', rt=0.0100, rb=0.0140, flare=False)
    b.cut(body, b.box('top_off', (0.060, L + 0.02, 0.040), (0, L / 2, ZS + 0.020), bevel=0))
    # finger grooves along both sides, pockets for the steel inlays, M-LOK slots
    b.cut(body, mslot(b, 'fgr', [(0.150, 0.0075, 0.0050, (sx * HG_HW, 0.100, -0.0265)) for sx in (1, -1)]))
    for sx in (1, -1):
        b.cut(body, b.profile('ipk%d' % sx, rrect(0.0440, 0.1360, -0.0170, -0.0010, 0.0040), 0.0024,
                              loc=(sx * HG_HW, 0, 0)))
    b.cut(body, b.stadium('ipk_b', 0.1000, 0.0170, 0.0024, (0, 0.0950, HG_BOT), long='Y', deep='Z'))
    b.cut(body, mslot(b, 'mlok', mlok_slots([0.070, 0.110], [0.075, 0.115])))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        pl = b.profile('inlay%d' % sx, rrect(0.0443, 0.1357, -0.0167, -0.0013, 0.0037), 0.0012,
                       loc=(sx * (HG_HW - 0.0006), 0, 0), mat='metal', bevel=0.0003)
        b.cut(pl, mslot(b, 'inlay_sl%d' % sx, [(0.032, 0.0070, 0.016, (sx * HG_HW, yc, -0.0090)) for yc in (0.070, 0.110)]))
        for yy in (0.0490, 0.1310):
            b.screw('in_sc%d_%d' % (sx, int(yy * 1e4)), (sx * (HG_HW - 0.0002), yy, -0.0090), axis=ax, r=0.0021,
                    height=0.0009, kind='slot', mat='bare')
    pb = b.stadium('inlay_b', 0.0994, 0.0164, 0.0012, (0, 0.0950, HG_BOT + 0.0006), long='Y', deep='Z', mat='metal',
                   bevel=0.0003)
    b.cut(pb, mslot(b, 'inlay_b_sl', [(0.032, 0.0070, 0.016, (0, yc, HG_BOT), (0, 90, 0)) for yc in (0.075, 0.115)]))
    for yy in (0.0520, 0.1380):
        b.screw('inb_sc%d' % int(yy * 1e4), (0, yy, HG_BOT + 0.0002), axis='-Z', r=0.0021, height=0.0009, kind='slot',
                mat='bare')
    # steel ferrule at the rear and nose cap at the front of the walnut
    wsec = dict(w=2 * HG_HW + 0.0020, h=ZS - HG_BOT + 0.0010, z=(ZS + HG_BOT - 0.0010) / 2, rt=0.0008, rb=0.0150)
    for nm, y0, y1 in (('ferrule', 0.0005, 0.0080), ('nose', L - 0.0100, L + 0.0008)):
        bd = b.loft(nm, [dict(wsec, y=y0), dict(wsec, y=y1)], mat='metal', bevel=0.0006, interp=0)
        b.cut(bd, b.cyl(nm + '_bore', 0.0183, 0.03, (0, (y0 + y1) / 2, 0), segs=32))
        b.cut(bd, b.box(nm + '_gas', (0.0206, 0.03, 0.0266), (0, (y0 + y1) / 2, -0.0170), bevel=0))
    b.tube('sling', 0.0070, 0.0048, 0.0030, (0, L - 0.0050, HG_BOT - 0.0070), axis='X', mat='bare', segs=20)
    b.cyl('sling_stud', 0.0028, 0.0050, (0, L - 0.0050, HG_BOT - 0.0020), axis='Z', mat='metal', segs=12)
    # slotted steel heat shield over the barrel, rolled beads at both ends
    SW, ST = 2 * HG_HW + 0.0020, HG_TOP + 0.0010
    ssec = dict(w=SW, h=ST - ZS, z=(ST + ZS) / 2, rt=0.0100, rb=0.0008)
    bead = dict(w=SW + 0.0020, h=ST - ZS + 0.0010, z=(ST + ZS) / 2 + 0.0005, rt=0.0100, rb=0.0008)
    sh = b.loft('shield', [dict(ssec, y=0.0110), dict(ssec, y=L - 0.0110)], mat='metal', bevel=0.0005, interp=0)
    inner = dict(w=SW - 0.0040, h=ST - 0.0020 - (ZS - 0.0060), z=(ST - 0.0020 + ZS - 0.0060) / 2, rt=0.0082, rb=0.0008)
    b.cut(sh, b.loft('sh_in', [dict(inner, y=0.0), dict(inner, y=L)], bevel=0, interp=0))
    vents = [(0.0170, 0.0055, 0.014, (0, 0.030 + i * 0.028, ST), (0, 90, 0)) for i in range(6)]
    vents += [(0.0170, 0.0055, 0.030, (sx * 0.0220, 0.044 + i * 0.028, 0.0200), (0, -sx * 45, 0))
              for i in range(5) for sx in (1, -1)]
    b.cut(sh, mslot(b, 'sh_vents', vents))
    for nm, y0, y1 in (('bead_r', 0.0030, 0.0110), ('bead_f', L - 0.0110, L - 0.0030)):
        bd = b.loft(nm, [dict(bead, y=y0), dict(bead, y=y1)], mat='metal', bevel=0.0008, interp=0)
        b.cut(bd, b.loft(nm + '_in', [dict(inner, y=y0 - 0.01), dict(inner, y=y1 + 0.01)], bevel=0, interp=0))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0220, 0.1000, 0.1780):
            b.screw('sh_sc%d_%d' % (sx, int(yy * 1e4)), (sx * (SW / 2 - 0.0002), yy, 0.0080), axis=ax, r=0.0022,
                    height=0.0010, kind='slot', mat='bare')
    b.text('t_hg', 'VARGR', 0.0028, (SW / 2 + 0.0001, 0.0600, 0.0080), side='right')
    hg_sockets(b, 0.090, 0.095)
    b.fx('hand_l', (0, 0.110, HG_BOT))


# ============================================================================ second receiver: lightened assault variant
@part(id="lmg_receiver_raider", name="Vargr LM-7 Raider Receiver", slot="receiver",
      base={"damage": 30, "fireRate": 880, "recoil": 1.3, "spread": 2.6, "adsTime": 0.33, "mobility": 0.84,
            "range": 65, "velocity": 860, "loudness": 1.2, "modes": ["auto", "semi"], "caliber": "5.56x45",
            "class": "lmg", "action": "auto", "feed": "belt", "adsSpread": 0.14},
      props={"platform": "LMG", "boltTravel": 0.06},
      desc="Lightened machined-alloy assault receiver with a wedge-nosed feed cover and a faster cyclic rate: quicker to "
           "shoulder and move with than the LM-9, but it climbs and scatters more in long bursts.")
def lmg_receiver_raider(b):
    HW = RX_W / 2
    ZC, H = (RX_TOP + RX_BOT) / 2, RX_TOP - RX_BOT
    sec = dict(w=RX_W, h=H, z=ZC, rt=0.0090, rb=0.0040)
    body = b.loft('body', [dict(y=-0.3000, w=0.0440, h=H - 0.008, z=ZC, rt=0.0080, rb=0.0030),
                           dict(y=-0.2965, w=0.0480, h=H - 0.004, z=ZC, rt=0.0090, rb=0.0040),
                           dict(sec, y=-0.2050), dict(sec, y=-0.1000), dict(sec, y=-0.0035),
                           dict(y=0.0000, w=RX_W - 0.003, h=H - 0.003, z=ZC, rt=0.0085, rb=0.0035)], bevel=0.0008,
                  interp=1)
    FX = 0.0225                                   # floor of the milled rear pockets (body tapers behind y = -0.205)
    # ---------------- left: feed port (same pocket as the LM-9, the belt containers depend on it)
    b.cut(body, b.box('feed_pk', (0.034, 0.067, 0.030), (-0.014, -0.1095, 0.013), bevel=0))
    # ---------------- right: link exit port, ejection port, high rear charging slot
    b.cut(body, b.profile('link_pk', rrect(-0.1300, -0.0960, 0.0040, 0.0220, 0.0040), 0.020, loc=(HW, 0, 0)))
    b.cut(body, b.profile('ej_pk', rrect(-0.1380, -0.0880, -0.0290, -0.0110, 0.0030), 0.016, loc=(HW, 0, 0)))
    b.cut(body, mslot(b, 'ch_slot', [(0.088, 0.0070, 0.012, (HW, -0.1920, 0.0120))]))
    # ---------------- milled lightening pockets: rear flanks (both sides) and front right
    for sx in (1, -1):
        b.cut(body, b.profile('pk_r%d' % sx, fillet([(-0.2900, -0.0240), (-0.1600, -0.0240), (-0.1760, 0.0020),
                                                     (-0.2900, 0.0020)], 0.0040), 0.010, loc=(sx * (FX + 0.005), 0, 0)))
    b.cut(body, mslot(b, 'pk_sl', [(0.026, 0.0055, 0.006, (sx * FX, -0.2700 + i * 0.0340, -0.0160))
                                   for i in range(3) for sx in (1, -1)], segs=5))
    b.cut(body, b.profile('pk_f', rrect(-0.0800, -0.0300, -0.0200, 0.0170, 0.0040), 0.010, loc=(HW + 0.0035, 0, 0)))
    b.cut(body, b.profile('pk_fl', rrect(-0.0660, -0.0300, -0.0260, -0.0120, 0.0035), 0.010, loc=(-HW - 0.0035, 0, 0)))
    # ---------------- feed tray, guides and belt guide lip (interface, as on the LM-9)
    b.box('tray', (0.033, 0.064, 0.0050), (-0.0140, -0.1095, 0.0005), mat='metal', bevel=0.0004)
    mbox(b, 'tray_guides', [((0.030, 0.0030, 0.0050), (-0.0150, -0.1400, 0.0045)),
                            ((0.030, 0.0030, 0.0050), (-0.0150, -0.0790, 0.0045))], mat='metal', bevel=0.0003)
    side(b, 'feed_lip', [(-0.1440, -0.0060), (-0.0750, -0.0060), (-0.0750, -0.0020), (-0.1440, -0.0020)], 0.0040,
         r=0.0010, x=-HW - 0.0005, mat='metal', round=0.0012)
    # ---------------- feed cover: faceted, cross-slotted shoulders, rail on top
    cz = 0.033
    cov = b.loft('cover', [dict(y=-0.2070, w=0.0500, h=0.0150, z=cz - 0.0005, rt=0.0060, rb=0.0010),
                           dict(y=-0.2030, w=0.0560, h=0.0180, z=cz, rt=0.0080, rb=0.0010),
                           dict(y=-0.0860, w=0.0560, h=0.0180, z=cz, rt=0.0080, rb=0.0010),
                           dict(y=-0.0800, w=0.0560, h=0.0180, z=cz, rt=0.0080, rb=0.0010),
                           dict(y=-0.0430, w=0.0460, h=0.0070, z=0.0275, rt=0.0030, rb=0.0010)], bevel=0.0008,
                 interp=1)
    b.cut(cov, mslot(b, 'cov_sl', [(0.014, 0.0040, 0.008, (sx * 0.0255, -0.1820 + i * 0.0290, 0.0385), (0, -sx * 45, 0))
                                   for i in range(4) for sx in (1, -1)], segs=4))
    side(b, 'cov_skirt', [(-0.1500, 0.0300), (-0.0700, 0.0300), (-0.0760, 0.0180, 0.004), (-0.1440, 0.0180, 0.004)],
         0.0030, r=0.0015, x=-0.0290, mat='primary', round=0.0010)
    b.rail('rail', 0.120, (0, -0.2000, 0.0420))
    b.cyl('hinge_pin', 0.0030, 0.0600, (0, -0.0470, 0.0285), axis='X', mat='bare', segs=14)
    for sx in (1, -1):
        b.box('hinge_k%d' % sx, (0.0080, 0.0120, 0.0110), (sx * 0.0225, -0.0465, 0.0275), mat='primary', bevel=0.0020)
        b.cyl('latch%d' % sx, 0.0039, 0.0050, (sx * 0.0290, -0.1990, 0.0310), axis='X', mat='bare', segs=14, bevel=0.0006)
    # ---------------- fixed rear bridge carrying the rail on to the back of the receiver
    brg = b.loft('bridge', [dict(y=-0.2965, w=0.0320, h=0.0060, z=0.0250, r=0.0025),
                            dict(y=-0.2740, w=0.0360, h=0.0200, z=0.0320, r=0.0050),
                            dict(y=-0.2130, w=0.0360, h=0.0200, z=0.0320, r=0.0050),
                            dict(y=-0.2095, w=0.0320, h=0.0180, z=0.0320, r=0.0040)], bevel=0.0006, interp=0)
    b.cut(brg, mslot(b, 'brg_win', [(0.026, 0.0060, 0.060, (0, yy, 0.0330)) for yy in (-0.2400,)]))
    b.rail('rail_rear', 0.060, (0, -0.2700, 0.0420))
    mcyl(b, 'brg_pin', [(0.0020, 0.0376, (0, -0.2640, 0.0320))], mat='bare', segs=8)
    # ---------------- steel trunnion collar with cross bolts, rotary barrel latch (left)
    tsec = dict(w=RX_W + 0.003, h=H + 0.003, z=ZC, rt=0.0130, rb=0.0090)
    tr = b.loft('trunnion', [dict(y=-0.0300, w=RX_W + 0.0005, h=H + 0.0005, z=ZC, rt=0.0115, rb=0.0075),
                             dict(tsec, y=-0.0270), dict(tsec, y=-0.0070),
                             dict(y=-0.0050, w=RX_W + 0.0005, h=H + 0.0005, z=ZC, rt=0.0115, rb=0.0075)],
                mat='primary', bevel=0.0, interp=0)
    b.cut(tr, mbox(b, 'tr_fl', [((0.0044, 0.0036, 0.0240), (sx * (HW + 0.0015), -0.0235 + k * 0.0065, -0.0010))
                                for k in range(3) for sx in (1, -1)], bevel=0))
    b.loft('lock_ring', [dict(y=-0.0048, w=RX_W + 0.0016, h=H + 0.0016, z=ZC, rt=0.0120, rb=0.0080),
                         dict(y=-0.0004, w=RX_W + 0.0016, h=H + 0.0016, z=ZC, rt=0.0120, rb=0.0080)], mat='bare',
           bevel=0.0005, interp=0)
    blk = side(b, 'front_blk', [(-0.0400, 0.0220, 0.0), (-0.0010, 0.0220, 0.0), (-0.0010, 0.0380, 0.003),
                                (-0.0230, 0.0380, 0.005), (-0.0400, 0.0290, 0.003)], 0.0300, mat='primary',
               round=0.0040, bevel=0.0006)
    b.cut(blk, mslot(b, 'blk_win', [(0.0130, 0.0050, 0.050, (0, -0.0140, 0.0315))], segs=5))
    mcyl(b, 'blk_pin', [(0.0022, 0.0316, (0, -0.0300, 0.0265))], mat='bare', segs=8)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('tr_sc%d' % sx, (sx * (HW + 0.0014), -0.0170, -0.0210), axis=ax, r=0.0030, height=0.0014, kind='torx',
                mat='bare')
    b.lathe('qc_knob', [(0.0, 0.0085), (0.0010, 0.0095), (0.0050, 0.0095), (0.0062, 0.0080), (0.0066, 0.0001)],
            loc=(-HW - 0.0012, -0.0450, 0.0060), axis='X', rot=(0, 0, 180), mat='metal', segs=20)
    side(b, 'qc_lever', [(-0.0490, 0.0100), (-0.0410, 0.0100), (-0.0395, -0.0140, 0.002), (-0.0505, -0.0140, 0.002)],
         0.0036, r=0.0015, x=-HW - 0.0088, mat='bare', round=0.0012)
    # ---------------- raised frames: link port deflector, ejection port lip, charging-slot guide
    fr = b.profile('link_fr', rrect(-0.1350, -0.0910, 0.0000, 0.0240, 0.0050), 0.0030, loc=(HW + 0.0008, 0, 0),
                   mat='metal', bevel=0.0005)
    b.cut(fr, b.profile('link_fr_c', rrect(-0.1300, -0.0960, 0.0040, 0.0220, 0.0040), 0.010, loc=(HW, 0, 0)))
    side(b, 'deflector', [(-0.1520, -0.0300), (-0.1400, -0.0300), (-0.1400, -0.0100), (-0.1470, -0.0100, 0.003)],
         0.0070, r=0.0012, x=HW + 0.0020, mat='metal', round=0.0025)
    gp = b.profile('ch_guide', rrect(-0.2420, -0.1440, 0.0060, 0.0180, 0.0050), 0.0020, loc=(HW + 0.0003, 0, 0),
                   mat='metal', bevel=0.0004)
    b.cut(gp, mslot(b, 'ch_guide_c', [(0.088, 0.0070, 0.012, (HW, -0.1920, 0.0120))]))
    # ---------------- belt container mount rails + front latch (interface, as on the LM-9)
    mbox(b, 'mount_rails', [((0.0050, 0.110, 0.0060), (sx * 0.0190, -0.1100, RX_BOT - 0.0020)) for sx in (1, -1)],
         mat='metal', bevel=0.0008)
    b.box('mount_latch', (0.020, 0.0100, 0.0080), (0, -0.0560, RX_BOT - 0.0020), mat='metal', bevel=0.0010)
    # ---------------- front sling lug bridging the step down to the handguard
    lug = side(b, 'front_lug', [(-0.0400, -0.0300, 0.0), (-0.0020, -0.0300, 0.0), (-0.0020, -0.0520, 0.005),
                                (-0.0180, -0.0540, 0.006), (-0.0400, -0.0350, 0.003)], 0.0260, mat='primary',
               round=0.0030, bevel=0.0006)
    b.cut(lug, mslot(b, 'lug_sl', [(0.0120, 0.0060, 0.050, (0, -0.0130, -0.0440))], segs=5))
    # ---------------- body cross bolts (machined construction, no rivets)
    mcyl(b, 'xbolts', [(0.0024, RX_W + 0.0014, (0, y, z)) for y, z in ((-0.1500, 0.0200), (-0.0620, 0.0210),
                                                                     (-0.1850, -0.0270), (-0.0700, -0.0270))],
         mat='bare', segs=6)
    # ---------------- polymer trigger housing, squared guard, trigger, three-position selector
    LW = 0.036
    th = side(b, 'trig_house', [(-0.1760, -0.0280, 0.0), (-0.2990, -0.0280, 0.0), (-0.2990, -0.0390, 0.0040),
                                (-0.2930, -0.0460, 0.0030), (-0.2395, -0.0460, 0.0015), (-0.2360, -0.0570, 0.0030),
                                (-0.1920, -0.0570, 0.0050), (-0.1780, -0.0440, 0.0050)],
              LW, mat='secondary', round=0.0030, bevel=0.0008)
    b.cut(th, mbox(b, 'th_gr', [((0.0030, 0.0026, 0.0120), (sx * LW / 2, -0.2560 - i * 0.0080, -0.0385))
                                for i in range(3) for sx in (1, -1)], bevel=0))
    side(b, 'guard', [(-0.1840, -0.0520, 0.001), (-0.1840, -0.0840, 0.005), (-0.2270, -0.0910, 0.009),
                      (-0.2375, -0.0800, 0.005), (-0.2375, -0.0500, 0.0), (-0.2320, -0.0500, 0.0),
                      (-0.2320, -0.0780, 0.003), (-0.2250, -0.0855, 0.005), (-0.1895, -0.0790, 0.003),
                      (-0.1895, -0.0520, 0.001)], 0.0140, mat='secondary', round=0.0030, bevel=0.0006)
    side(b, 'trigger', [(-0.2040, -0.0560), (-0.2055, -0.0650), (-0.2062, -0.0750, 0.0010), (-0.2108, -0.0756, 0.0010),
                        (-0.2116, -0.0650), (-0.2110, -0.0560)], 0.0060, r=0.0010, mat='bare', round=0.0012, n=2)
    mcyl(b, 'sel_boss', [(0.0039, LW + 0.0050, (0, -0.2180, -0.0370))], mat='metal', segs=14)
    for sx in (1, -1):
        side(b, 'sel%d' % sx, [(-0.2200, -0.0345), (-0.2050, -0.0358, 0.0015), (-0.2050, -0.0382, 0.0015),
                               (-0.2200, -0.0395)], 0.0026, r=0.0012, x=sx * (LW / 2 + 0.0030), mat='metal',
             round=0.0008, n=2)
    mcyl(b, 'th_pins', [(0.0022, LW + 0.0010, (0, -0.1840, -0.0360)), (0.0022, LW + 0.0010, (0, -0.2900, -0.0350))],
         mat='bare', segs=12)
    # ---------------- sling loop (rear left), markings
    b.tube('sling', 0.0058, 0.0034, 0.0030, (-0.0255, -0.2830, 0.0110), axis='X', mat='bare', segs=14, bevel=0)
    b.text('t_model', 'VARGR LM-7', 0.0036, (HW - 0.0015, -0.0550, 0.0060), side='right')
    b.text('t_name', 'RAIDER', 0.0026, (HW - 0.0015, -0.0550, -0.0020), side='right')
    b.text('t_cal', '5.56 BELT', 0.0020, (HW - 0.0015, -0.0550, -0.0110), side='right')
    b.text('t_ser', 'VG 07-2260', 0.0026, (-FX, -0.2400, -0.0050), side='left')
    b.text('t_sel', 'S', 0.0026, (-LW / 2 - 0.0001, -0.2290, -0.0370), side='left')
    b.text('t_sel1', '1', 0.0026, (-LW / 2 - 0.0001, -0.2010, -0.0325), side='left')
    b.text('t_selA', 'A', 0.0026, (-LW / 2 - 0.0001, -0.2010, -0.0420), side='left', mat='accent')
    # ---------------- anim_bolt: bolt carrier (seen through the ejection port) + folding charging paddle
    bolt = b.box('bolt', (0.0200, 0.0800, 0.0160), (0.0098, -0.1120, -0.0200), mat='bare', bevel=0.0010, node='anim_bolt')
    b.cut(bolt, mbox(b, 'bolt_gr', [((0.0030, 0.0022, 0.0200), (0.0198, -0.1340 + i * 0.0050, -0.0200)) for i in range(5)],
                     bevel=0))
    b.box('extractor', (0.0030, 0.0120, 0.0040), (0.0200, -0.0800, -0.0160), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('ch_stem', 0.0030, 0.0160, (HW + 0.0030, -0.1580, 0.0120), axis='X', mat='metal', segs=14, node='anim_bolt')
    b.loft('ch_paddle', [dict(y=-0.1800, w=0.0036, h=0.0100, x=HW + 0.0100, z=0.0120, r=0.0016),
                         dict(y=-0.1720, w=0.0044, h=0.0170, x=HW + 0.0102, z=0.0120, r=0.0020),
                         dict(y=-0.1560, w=0.0050, h=0.0170, x=HW + 0.0105, z=0.0120, r=0.0022),
                         dict(y=-0.1500, w=0.0090, h=0.0130, x=HW + 0.0125, z=0.0120, r=0.0030)],
           mat='metal', bevel=0.0004, node='anim_bolt', interp=2)
    # ---------------- sockets / fx (identical to lmg_receiver)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['lmg'], default='lmg_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['lmg'], default='lmg_hg_heatshield')
    b.socket('stock', (0, -0.300, -0.004), slot='stock', tags=['lmg'], default='lmg_stock_polymer')
    b.socket('grip', (0, -0.245, -0.046), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, -0.110, RX_BOT), slot='magazine', tags=['lmg'], default='lmg_belt_100', label='Belt')
    b.socket('optic', (0, -0.125, 0.0515), slot='optic', tags=['pic'], default='opt_holo')
    b.fx('eject', (HW, -0.112, -0.020))
    b.fx('sight', (0, -0.125, 0.0515))
    b.fx('hand_r', (0, -0.2805, -0.085), rot=(-18, 0, 0))
