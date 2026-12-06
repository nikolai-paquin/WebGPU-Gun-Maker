"""Rifle platform (group `rifle`): 5.56-class modular carbine + the shared `ar_grip` pistol grips.

Receiver datum (origin = bore axis at the front face of the upper):
    upper      y [-0.180, 0]   z [-0.012, +0.0205]   width 30 mm, top rail top at z = +0.030
    lower      y [-0.212, -0.018]  seam at z = -0.012, grip flat at z = -0.030
    magwell    inner y [-0.097, -0.035]  (mag centre y = -0.066), feed lips at z = -0.012
    grip       socket (0, -0.160, -0.030)   flat underside y in [-0.212, -0.100]
    stock      socket (0, -0.200, 0)        buffer-tube axis = bore axis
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


def mcyl(b, name, cyls, mat='metal', segs=12, bevel=0.0, node=None):
    """Many X-axis cylinders in one mesh. cyls = [(r, length, loc), ...]."""
    bm = bmesh.new()
    for r, ln, loc in cyls:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r, radius2=r, depth=ln)
        vs = res['verts']
        bmesh.ops.transform(bm, matrix=_xf(loc, (0, 90, 0)), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def lite_rail(b, name, length, loc, rot=(0, 0, 0), mat='metal'):
    """Picatinny section with the same dimensions as b.rail but unbevelled teeth (cheap, for quad rails)."""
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
    """Round the corners of a 2D polygon. pts = [(u, v) or (u, v, r_corner), ...]; r = default corner radius.
    Each corner becomes a quadratic-Bezier arc (n segments); nearly straight vertices are kept as they are."""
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
    """Side-silhouette part with filleted corners (pts may carry per-corner radii), optionally pillowed.
    Pillowed parts skip the export bevel (their edges are already rounded)."""
    if bevel is None:
        bevel = 0.0 if round > 0 else 0.0008
    return b.profile(name, fillet(pts, r, n), width, loc=(x, 0, 0), mat=mat, bevel=bevel, round=round, node=node)


def plate(b, name, pts_yx, thick, zc, r=0.002, mat='primary', bevel=None, round=0.0, node=None, n=3):
    """Top-view outline [(y, x), ...] extruded along Z (thickness `thick`, centred at z = zc)."""
    if bevel is None:
        bevel = 0.0 if round > 0 else 0.0008
    return b.profile(name, fillet(pts_yx, r, n), thick, loc=(0, 0, zc), rot=(0, 90, 0), mat=mat, bevel=bevel,
                     round=round, node=node)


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


# 5.56 cartridge, axis along +Y from the case head (0) to the bullet tip (0.0565)
CASE = [(0.0, 0.0047), (0.0012, 0.0047), (0.0013, 0.0039), (0.0026, 0.0039), (0.0031, 0.0048),
        (0.0360, 0.0045), (0.0392, 0.0031), (0.0446, 0.0031)]
BULLET = [(0.0440, 0.0028), (0.0492, 0.0028), (0.0535, 0.0019), (0.0558, 0.0008), (0.0565, 0.0003)]
RND_LEN = 0.0565


def cartridge(b, i, base, rot=(0, 0, 0), segs=12):
    node = 'round_%d' % i
    b.lathe('case%d' % i, CASE, loc=base, rot=rot, mat='brass', segs=segs, node=node)
    b.lathe('bul%d' % i, BULLET, loc=base, rot=rot, mat='copper', segs=segs, node=node)


# ---------------------------------------------------------------- magazine geometry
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


MAG_HALF = 0.030     # front-back half depth
MAG_W = 0.0215       # body width (magwell inner 23.4 mm)


def mag_rounds(b, curve, n, x_off=0.0025, s_first=0.0018, pitch=0.0050, segs=12):
    """Double-stack cartridges following the mag curve, round_0 at the feed lips."""
    for i in range(n):
        s = s_first + i * pitch
        th = curve.theta(s)
        cy, cz = curve.pt(s, 0.0)
        half = RND_LEN / 2 - 0.0005
        by, bz = cy - half * math.cos(th), cz - half * math.sin(th)
        x = x_off if i % 2 == 0 else -x_off
        cartridge(b, i, (x, by, bz), rot=(math.degrees(th), 0, 0), segs=segs if i < 2 else 10)


def mag_feedlips(b):
    for sx in (1, -1):
        side(b, 'lip%d' % sx, [(0.0140, -0.0070), (0.0140, -0.0030, 0.002), (0.0060, 0.0, 0.003), (-0.0260, 0.0, 0.001),
                               (-0.0275, -0.0070)], 0.0032, r=0.001, x=sx * 0.0090, mat='secondary', round=0.0010, n=2)
    side(b, 'lip_r', [(-0.0300, -0.0070), (-0.0300, -0.0010), (-0.0255, -0.0010), (-0.0255, -0.0070)], MAG_W,
         r=0.001, mat='secondary', round=0.0020, n=2)


def stick_mag(b, L, s0, R, ribs=True, window=False):
    c = MagCurve(s0, R)
    band = lambda sa, sb, da, db, r=0.0012: fillet(c.band(sa, sb, da, db), r)
    body = b.profile('body', band(0.006, L - 0.008, -MAG_HALF, MAG_HALF, 0.003), MAG_W, mat='secondary', round=0.0040)
    mag_feedlips(b)
    w_sa, w_sb = 0.042, 0.122
    if window:
        b.cut(body, b.profile('wcut', band(w_sa, w_sb, -0.024, -0.004, 0.003), 0.05))
        b.profile('window', band(w_sa, w_sb, -0.024, -0.004, 0.003), MAG_W - 0.0024, mat='window')
        b.profile('wframe_t', band(w_sa - 0.0035, w_sa, -0.0265, -0.0015), MAG_W + 0.0016, mat='secondary', round=0.0007)
        b.profile('wframe_b', band(w_sb, w_sb + 0.0035, -0.0265, -0.0015), MAG_W + 0.0016, mat='secondary', round=0.0007)
    if ribs:
        s = 0.046
        k = 0
        while s < L - 0.068:
            lo = 0.0005 if (window and w_sa - 0.004 < s < w_sb + 0.002) else -0.0255
            b.profile('rib%d' % k, band(s, s + 0.0048, lo, 0.0255, 0.0018), MAG_W + 0.0040, mat='secondary', round=0.0016)
            s += 0.0115
            k += 1
        # waffle grip pads above the baseplate
        for i in range(3):
            sa = L - 0.0610 + i * 0.0150
            for (da, db) in ((-0.0250, -0.0025), (0.0015, 0.0250)):
                b.profile('pad%d_%d' % (i, int(da * 1e4)), band(sa, sa + 0.0125, da, db, 0.0025), MAG_W + 0.0034,
                          mat='secondary', round=0.0013)
    # front and rear spines
    b.profile('spine_f', band(0.040, L - 0.010, MAG_HALF - 0.002, MAG_HALF + 0.0016), 0.0120, mat='secondary', round=0.0016)
    b.profile('spine_r', band(0.040, L - 0.010, -MAG_HALF - 0.0013, -MAG_HALF + 0.002), 0.0100, mat='secondary', round=0.0014)
    # flared baseplate with a pull tab, grooved
    bp = b.profile('base', band(L - 0.0115, L + 0.0020, -MAG_HALF - 0.0035, MAG_HALF + 0.0045, 0.003), MAG_W + 0.0050,
                   mat='secondary', round=0.0030)
    b.profile('base_tab', band(L - 0.0045, L + 0.0045, MAG_HALF - 0.004, MAG_HALF + 0.0075, 0.002), MAG_W - 0.0040,
              mat='secondary', round=0.0015)
    sb = L - 0.0045
    th = c.theta(sb)
    gr = []
    for i in range(5):
        y, z = c.pt(sb, -0.018 + i * 0.008)
        gr.append(((MAG_W + 0.010, 0.0016, 0.0040), (0, y, z), (math.degrees(th), 0, 0)))
    b.cut(bp, mbox(b, 'base_gr', gr))
    return c


# ============================================================================ receiver
@part(id="rifle_receiver", name="Kestrel MR-5 Receiver", slot="receiver",
      base=dict(damage=34, fireRate=720, recoil=1.2, spread=1.0, adsTime=0.27, mobility=1.0, range=70,
                velocity=880, loudness=1.0, modes=["auto", "semi"], caliber="5.56x45"),
      desc="Flat-top modular carbine upper on a forged-style lower. Rail top 30 mm over the bore.")
def rifle_receiver(b):
    # ================================================================ upper: billet flat-top, wider barrel-nut band
    ZC, H = 0.00425, 0.0325                     # z -0.012 .. +0.0205 (rail base)
    up = b.loft('upper', [
        dict(y=-0.1800, w=0.0272, h=H, z=ZC, rt=0.0085, rb=0.0015),
        dict(y=-0.1765, w=0.0296, h=H, z=ZC, rt=0.0068, rb=0.0015),
        dict(y=-0.1000, w=0.0296, h=H, z=ZC, rt=0.0068, rb=0.0015),
        dict(y=-0.0235, w=0.0296, h=H, z=ZC, rt=0.0068, rb=0.0015),
        dict(y=-0.0195, w=0.0318, h=H, z=ZC, rt=0.0076, rb=0.0016),
        dict(y=0.0000, w=0.0318, h=H, z=ZC, rt=0.0076, rb=0.0016)], bevel=0.0007)
    # ejection port + machined surround (right)
    b.cut(up, b.profile('port_sur', rrect(-0.1080, -0.0480, -0.0100, 0.0135, 0.0040), 0.010, loc=(0.0192, 0, 0)))
    b.cut(up, b.profile('port_cut', rrect(-0.1045, -0.0515, -0.0068, 0.0106, 0.0022), 0.016, loc=(0.0135, 0, 0)))
    # recessed side panels and a long belt groove (both sides)
    for sx in (1, -1):
        b.cut(up, b.profile('pk_f%d' % sx, rrect(-0.0470, -0.0270, -0.0065, 0.0115, 0.0030), 0.010,
                            loc=(sx * 0.0188, 0, 0)))
        b.cut(up, b.profile('pk_r%d' % sx, rrect(-0.1720, -0.1500, -0.0060, 0.0110, 0.0030), 0.010,
                            loc=(sx * 0.0188, 0, 0)))
    b.cut(up, b.profile('pk_l', rrect(-0.1120, -0.0560, -0.0060, 0.0110, 0.0030), 0.010, loc=(-0.0188, 0, 0)))
    b.cut(up, mslot(b, 'pk_l_vents', [(0.0130, 0.0030, 0.0018, (-0.0138, -0.1010 + i * 0.0062, 0.0025), (55, 0, 0))
                                      for i in range(5)]))
    b.cut(up, mslot(b, 'pk_r_vents', [(0.0110, 0.0028, 0.0018, (sx * 0.0138, -0.1610 + i * 0.0060, 0.0025), (90, 0, 0))
                                      for i in range(3) for sx in (1, -1)]))
    b.cut(up, mslot(b, 'belt', [(0.150, 0.0013, 0.0016, (sx * 0.0148, -0.098, 0.0148)) for sx in (1, -1)]))
    b.rail('top_rail', 0.176, (0, -0.178, 0.0205))
    # barrel-nut band clamp screws
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for z in (0.0080, -0.0050):
            b.screw('band_sc%d_%d' % (sx, int(z * 1e4)), (sx * 0.0158, -0.0098, z), axis=ax, r=0.0023, height=0.0010)
    # forward assist: faired housing + knurled plunger
    b.loft('fa_fair', [dict(y=-0.1405, w=0.0124, h=0.0136, x=0.0130, z=0.0090, r=0.0060),
                       dict(y=-0.1300, w=0.0122, h=0.0134, x=0.0130, z=0.0090, r=0.0060),
                       dict(y=-0.1180, w=0.0090, h=0.0110, x=0.0136, z=0.0086, r=0.0045),
                       dict(y=-0.1100, w=0.0030, h=0.0050, x=0.0146, z=0.0080, r=0.0015)], mat='primary', bevel=0.0005)
    b.lathe('fa_btn', [(0, 0.0050), (0.0010, 0.0054), (0.0016, 0.0050), (0.0026, 0.0054), (0.0032, 0.0050),
                       (0.0042, 0.0054), (0.0048, 0.0050), (0.0062, 0.0050), (0.0070, 0.0040), (0.0072, 0.0001)],
            loc=(0.0130, -0.1405, 0.0090), rot=(0, 0, 180), mat='metal', segs=20)
    # brass deflector wedge
    side(b, 'deflector', [(-0.1045, 0.0120), (-0.1050, 0.0172), (-0.1215, 0.0178, 0.004), (-0.1195, 0.0130)],
         0.0070, r=0.0012, x=0.0150, mat='primary', round=0.0015, n=2)
    # dust cover (open, hanging) + hinge rod
    b.cyl('dc_hinge', 0.0015, 0.060, (0.0156, -0.078, -0.0086), mat='bare', segs=10)
    b.profile('dust_cover', rrect(-0.1040, -0.0520, -0.0085, 0.0085, 0.0020), 0.0014, loc=(0.0188, 0, -0.0163),
              rot=(0, -22, 0), mat='primary', bevel=0.0004)
    b.profile('dc_rim', rrect(-0.0990, -0.0570, -0.0055, 0.0055, 0.0015), 0.0010, loc=(0.0198, 0, -0.0167),
              rot=(0, -22, 0), mat='primary', bevel=0.0003)
    b.box('dc_detent', (0.0012, 0.006, 0.0035), (0.0206, -0.0620, -0.0190), rot=(0, -22, 0), mat='metal', bevel=0.0003)
    # bolt carrier group, seen through the port (animated)
    car = b.box('carrier', (0.019, 0.090, 0.014), (0.0015, -0.107, 0.002), mat='bare', bevel=0.0010, node='anim_bolt')
    b.cut(car, mslot(b, 'car_cut', [(0.032, 0.0042, 0.0030, (0.0110, -0.0905, -0.0010)),
                                     (0.014, 0.0030, 0.0030, (0.0110, -0.0660, 0.0055))]))
    b.cyl('bolt_head', 0.0062, 0.020, (0.0040, -0.052, 0.002), mat='bare', segs=18, node='anim_bolt')
    b.cyl('cam_pin', 0.0026, 0.006, (0.0108, -0.075, 0.0030), axis='X', mat='metal', segs=12, node='anim_bolt')
    b.box('extractor', (0.0020, 0.012, 0.0030), (0.0095, -0.0500, 0.0060), mat='metal', bevel=0.0003, node='anim_bolt')
    # charging handle (T, sculpted wings) with left latch
    ch = plate(b, 'charging', [(-0.1760, -0.0050), (-0.1760, 0.0050), (-0.1860, 0.0058, 0.003), (-0.1880, 0.0185, 0.003),
                          (-0.1915, 0.0228, 0.003), (-0.1980, 0.0205, 0.004), (-0.1990, 0.0, 0.0),
                          (-0.1980, -0.0205, 0.004), (-0.1915, -0.0228, 0.003), (-0.1880, -0.0185, 0.003),
                          (-0.1860, -0.0058, 0.003)], 0.0058, 0.0226, r=0.001, mat='metal', round=0.0016)
    plate(b, 'ch_latch', [(-0.1880, -0.0190), (-0.1885, -0.0300, 0.004), (-0.1960, -0.0305, 0.003), (-0.1975, -0.0205)],
          0.0050, 0.0228, r=0.001, mat='metal', round=0.0014, n=2)
    b.cut(ch, mslot(b, 'ch_ser', [(0.0050, 0.0009, 0.0012, (sx * (0.0130 + i * 0.0022), -0.1935, 0.0255), (0, 90, 0))
                                  for i in range(4) for sx in (1, -1)]))

    # ================================================================ lower: forged-look, pillowed sides
    LW = 0.028
    lower = side(b, 'lower', [(-0.018, -0.012, 0.0), (-0.180, -0.012, 0.0), (-0.180, 0.0165, 0.0015),
                              (-0.1955, 0.0165, 0.0050), (-0.200, 0.0100, 0.0030), (-0.200, -0.0190, 0.0040),
                              (-0.212, -0.0235, 0.0030), (-0.212, -0.030, 0.0012), (-0.100, -0.030, 0.0),
                              (-0.100, -0.040, 0.0), (-0.031, -0.040, 0.0), (-0.031, -0.024, 0.0040),
                              (-0.024, -0.0195, 0.0030), (-0.018, -0.0175, 0.0020)],
                 LW, round=0.0025, bevel=0.0008)
    # flared magwell housing (wider at the mouth)
    mw = zloft(b, 'magwell', [dict(z=-0.0530, w=0.0346, d=0.0800, r=0.0042),
                              dict(z=-0.0490, w=0.0328, d=0.0772, r=0.0036),
                              dict(z=-0.0410, w=0.0310, d=0.0748, r=0.0030),
                              dict(z=-0.0200, w=0.0306, d=0.0742, r=0.0030)], yc=-0.066, bevel=0.0008)
    b.cut(lower, b.box('mw_cut1', (0.0234, 0.062, 0.060), (0, -0.066, -0.040)))
    b.cut(mw, b.box('mw_cut2', (0.0234, 0.062, 0.060), (0, -0.066, -0.040)))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0600, w=0.0310, d=0.0710, r=0.004),
                                     dict(z=-0.0535, w=0.0290, d=0.0690, r=0.003),
                                     dict(z=-0.0465, w=0.0234, d=0.0620, r=0.001)], yc=-0.066, bevel=0, interp=1))
    for sx in (1, -1):   # flat machined panels on the magwell for the markings
        b.cut(mw, b.profile('mw_pk%d' % sx, rrect(-0.0960, -0.0360, -0.0472, -0.0252, 0.0030), 0.012,
                            loc=(sx * 0.0210, 0, 0)))
    b.cut(mw, mbox(b, 'mw_ser', [((0.0270, 0.0026, 0.0011), (0, -0.0279, -0.0250 - i * 0.0030)) for i in range(7)]))
    # trigger guard (flared, rounded)
    side(b, 'guard', [(-0.0990, -0.0480, 0.001), (-0.0990, -0.0585, 0.003), (-0.1380, -0.0585, 0.008),
                      (-0.1515, -0.0500, 0.006), (-0.1515, -0.0295, 0.0), (-0.1465, -0.0295, 0.0),
                      (-0.1465, -0.0455, 0.003), (-0.1385, -0.0535, 0.005), (-0.1040, -0.0535, 0.002),
                      (-0.1040, -0.0480, 0.001)], 0.0120, mat='primary', round=0.0028, bevel=0.0006)
    # trigger: curved blade
    side(b, 'trigger', [(-0.1145, -0.0285), (-0.1165, -0.0360), (-0.1180, -0.0425), (-0.1172, -0.0470),
                        (-0.1150, -0.0495, 0.0008), (-0.1192, -0.0502, 0.0008), (-0.1222, -0.0470),
                        (-0.1232, -0.0410), (-0.1222, -0.0350), (-0.1212, -0.0285)],
         0.0055, r=0.0012, mat='metal', round=0.0012, n=2)
    # fire-control pocket (right) and pins with raised bosses
    b.cut(lower, b.profile('fc_pk', rrect(-0.1450, -0.1180, -0.0272, -0.0148, 0.0030), 0.010, loc=(0.0184, 0, 0)))
    PINS = [(-0.0250, -0.0160, 0.0032, 0.0040), (-0.1230, -0.0220, 0.0024, 0.0042), (-0.1370, -0.0195, 0.0024, 0.0042),
            (-0.1720, -0.0165, 0.0032, 0.0046)]
    mcyl(b, 'pin_boss', [(rb, LW + 0.0008, (0, y, z)) for (y, z, rp, rb) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(rp, LW + 0.0020, (0, y, z)) for (y, z, rp, rb) in PINS], mat='bare', segs=14)
    mcyl(b, 'pin_dimple', [(rp * 0.45, LW + 0.0024, (0, y, z)) for (y, z, rp, rb) in PINS], mat='metal', segs=8)
    # ambi selector: boss + sculpted paddles
    mcyl(b, 'sel_boss', [(0.0050, LW + 0.0016, (0, -0.1520, -0.0200))], mat='metal', segs=20)
    side(b, 'sel_l', [(-0.1525, -0.0168), (-0.1398, -0.0178, 0.0018), (-0.1388, -0.0204, 0.0018), (-0.1525, -0.0232)],
         0.0026, r=0.0012, x=-0.0162, mat='metal', round=0.0008, n=2)
    side(b, 'sel_r', [(-0.1515, -0.0180), (-0.1600, -0.0186, 0.0012), (-0.1605, -0.0210, 0.0012), (-0.1515, -0.0220)],
         0.0024, r=0.0010, x=0.0160, mat='metal', round=0.0008, n=2)
    # magazine release (right): checkered button inside a fence ring
    b.tube('mr_fence', 0.0074, 0.0054, 0.0030, (0.0150, -0.1110, -0.0235), axis='X', mat='primary', segs=24)
    mr = b.cyl('mag_rel', 0.0048, 0.0046, (0.0157, -0.1110, -0.0235), axis='X', mat='metal', segs=20)
    b.cut(mr, mbox(b, 'mr_chk', [((0.0012, 0.0110, 0.0007), (0.0180, -0.1110, -0.0235 + k * 0.0016)) for k in range(-2, 3)]))
    # bolt catch (left): serrated paddle on a boss
    side(b, 'bc_boss', [(-0.0975, -0.0130), (-0.0865, -0.0130), (-0.0865, -0.0200), (-0.0975, -0.0200)], 0.0024,
         r=0.0015, x=-0.0158, mat='primary', round=0.0006, n=2)
    bc = side(b, 'bolt_catch', [(-0.0960, -0.0140), (-0.0870, -0.0145), (-0.0880, -0.0245, 0.002), (-0.0955, -0.0240)],
              0.0026, r=0.0010, x=-0.0178, mat='metal', round=0.0007, n=2)
    b.cut(bc, mbox(b, 'bc_ser', [((0.0012, 0.0100, 0.0007), (-0.0192, -0.0915, -0.0175 - i * 0.0020)) for i in range(4)]))
    # rear QD sling socket on the tower (left)
    b.cyl('qd_l', 0.0062, 0.0036, (-0.0150, -0.1905, 0.0000), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_l_in', 0.0030, 0.0040, (-0.0154, -0.1905, 0.0000), axis='X', mat='secondary', segs=12)
    # markings
    b.text('t_model', 'KESTREL MR-5', 0.0030, (0.0211 - 0.0059, -0.0660, -0.0318), side='right')
    b.text('t_cal', 'CAL 5.56x45', 0.0021, (0.0211 - 0.0059, -0.0660, -0.0398), side='right')
    b.text('t_serial', 'KS-04172', 0.0024, (-0.0211 + 0.0059, -0.0660, -0.0360), side='left')
    b.text('t_safe', 'SAFE', 0.0020, (-LW / 2 - 0.0001, -0.1290, -0.0148), side='left')
    b.text('t_auto', 'AUTO', 0.0018, (-LW / 2 - 0.0001, -0.1520, -0.0268), side='left')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['rifle'], default='rifle_barrel_145')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['rifle'], default='rifle_hg_13')
    b.socket('stock', (0, -0.200, 0), slot='stock', tags=['rifle'], default='rifle_stock_collapsible')
    b.socket('grip', (0, -0.160, -0.030), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, -0.066, -0.012), slot='magazine', tags=['rifle'], default='rifle_mag_30')
    b.socket('optic', (0, -0.090, 0.030), slot='optic', tags=['pic'], default='opt_holo')
    b.fx('eject', (0.016, -0.078, 0.002))
    b.fx('sight', (0, -0.090, 0.030))


# ============================================================================ barrels
def make_barrel(b, L, gas_y, heavy=False):
    r_body = 0.0125 if heavy else 0.0095
    r_front = 0.0125 if heavy else 0.0104
    # barrel nut (fluted, mostly hidden by the handguard clamp)
    nut = b.lathe('nut', [(0.0, 0.0138), (0.0012, 0.0152), (0.0188, 0.0152), (0.0200, 0.0140)], mat='metal', segs=32)
    b.cut(nut, mslot(b, 'nut_fl', [(0.014, 0.0040, 0.0030, (0.0152 * math.sin(math.radians(a)), 0.010,
                                                            0.0152 * math.cos(math.radians(a))), (0, a - 90, 0))
                                   for a in range(0, 360, 45)]))
    pts = [(0.0, 0.0122), (0.0200, 0.0128), (0.0450, 0.0128), (0.0600, r_body), (gas_y + 0.0255, r_body),
           (gas_y + 0.0270, r_front)]
    if heavy:
        pts += [(L - 0.040, r_front), (L - 0.022, 0.0105), (L - 0.0165, 0.0105)]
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
        for (y0, y1) in ((0.072, gas_y - 0.012), (gas_y + 0.040, L - 0.050)):
            for k in range(6):
                a = k * 60 + 30
                fl.append((y1 - y0, 0.0042, 0.0036, (r_body * math.sin(math.radians(a)), (y0 + y1) / 2,
                                                     r_body * math.cos(math.radians(a))), (0, a - 90, 0)))
        b.cut(bar, mslot(b, 'flutes', fl, segs=5))
    b.cut(bar, b.cyl('bore', 0.0029, 0.03, (0, L - 0.010, 0)))
    # low-profile gas block: rounded body, set screws, cross pin, lightening slots
    gw = 2 * r_body + 0.0070
    zb, zt = -r_body - 0.0035, 0.0168
    gh, gz = zt - zb, (zt + zb) / 2
    gb = b.loft('gas_block', [dict(y=gas_y, w=gw - 0.003, h=gh - 0.003, z=gz, rt=0.006, rb=gw / 2 - 0.002),
                              dict(y=gas_y + 0.0018, w=gw, h=gh, z=gz, rt=0.0065, rb=gw / 2 - 0.0005),
                              dict(y=gas_y + 0.0202, w=gw, h=gh, z=gz, rt=0.0065, rb=gw / 2 - 0.0005),
                              dict(y=gas_y + 0.0220, w=gw - 0.003, h=gh - 0.003, z=gz, rt=0.006, rb=gw / 2 - 0.002)],
                  mat='metal', bevel=0.0004, interp=1)
    b.cut(gb, mslot(b, 'gb_sl', [(0.012, 0.0040, 0.004, (sx * gw / 2, gas_y + 0.011, 0.0090)) for sx in (1, -1)]))
    for yy in (gas_y + 0.0060, gas_y + 0.0160):
        b.screw('gb_sc%d' % int(yy * 1e4), (0, yy, zb), axis='-Z', r=0.0021, height=0.0010, mat='bare')
    b.cyl('gb_pin', 0.0012, gw + 0.0006, (0, gas_y + 0.0045, 0.0125), axis='X', mat='bare', segs=10)
    b.cyl('gas_tube', 0.0024, gas_y + 0.006, (0, gas_y / 2 + 0.0010, 0.0125), mat='bare', segs=12)
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'])
    b.fx('muzzle', (0, L, 0))


@part(id="rifle_barrel_105", name="10.5\" Carbine Barrel", slot="barrel", fits=["rifle"],
      mods=dict(range=-0.15, velocity=-0.07, recoil=0.06, loudness=0.08, mobility=0.05, adsTime=-0.04),
      desc="Short-barrelled 267 mm profile with carbine gas. Handy, loud, loses velocity.")
def rifle_barrel_105(b):
    make_barrel(b, 0.267, 0.150)
    b.sockets[-1]['default'] = 'mz_flash_hider'


@part(id="rifle_barrel_145", name="14.5\" Mid-Length Barrel", slot="barrel", fits=["rifle"], mods={},
      desc="368 mm mid-length gas barrel. The balanced default.")
def rifle_barrel_145(b):
    make_barrel(b, 0.368, 0.205)
    b.sockets[-1]['default'] = 'mz_brake'


@part(id="rifle_barrel_18_heavy", name="18\" Fluted Heavy Barrel", slot="barrel", fits=["rifle"],
      mods=dict(range=0.18, velocity=0.06, spread=-0.12, recoil=-0.05, mobility=-0.07, adsTime=0.07),
      desc="457 mm fluted heavy profile, rifle-length gas. Accurate and steady, but front-heavy.")
def rifle_barrel_18_heavy(b):
    make_barrel(b, 0.457, 0.300, heavy=True)
    b.sockets[-1]['default'] = 'mz_compensator'


# ============================================================================ handguards
def slim_handguard(b, L, bottom_default):
    HW, TOP, BOT = 0.022, 0.0205, -0.024
    ZC, H = (TOP + BOT) / 2, TOP - BOT
    band = dict(w=0.0464, h=H + 0.0016, z=ZC - 0.0008, rt=0.0105, rb=0.0122)
    main = dict(w=2 * HW, h=H, z=ZC, rt=0.0100, rb=0.0110)
    body = b.loft('hg', [dict(y=0.0005, w=0.0446, h=H + 0.0004, z=ZC - 0.0002, rt=0.0098, rb=0.0115),
                         dict(band, y=0.0030), dict(band, y=0.0300),
                         dict(main, y=0.0345), dict(main, y=L - 0.0120),
                         dict(main, y=L - 0.0040, w=0.0436, h=H - 0.0006, z=ZC + 0.0003),
                         dict(y=L, w=0.0418, h=H - 0.0030, z=ZC + 0.0015, rt=0.0092, rb=0.0100)],
                  bevel=0.0008)
    b.cut(body, b.cyl('hg_bore', 0.0185, L + 0.02, (0, L / 2, 0), segs=32))
    ys = []
    y = 0.045
    while y + 0.016 < L - 0.012:
        ys.append(y)
        y += 0.040
    slots = []
    for i, yc in enumerate(ys):
        slots += [(0.032, 0.0070, 0.012, (HW, yc, -0.0015)), (0.032, 0.0070, 0.012, (-HW, yc, -0.0015)),
                  (0.032, 0.0070, 0.012, (0, yc, BOT), (0, 90, 0))]
        if i + 1 < len(ys):
            yv = yc + 0.020
            slots += [(0.016, 0.0056, 0.010, (0.0188, yv, -0.0208), (0, 45, 0)),
                      (0.016, 0.0056, 0.010, (-0.0188, yv, -0.0208), (0, 135, 0)),
                      (0.011, 0.0042, 0.008, (0.0191, yv, 0.0176), (0, -45, 0)),
                      (0.011, 0.0042, 0.008, (-0.0191, yv, 0.0176), (0, -135, 0))]
    b.cut(body, mslot(b, 'hg_slots', slots))
    fl = (L - 0.016) - 0.040
    b.cut(body, mslot(b, 'hg_flute', [(fl, 0.0030, 0.0018, (sx * HW, 0.040 + fl / 2, 0.0062)) for sx in (1, -1)]))
    b.rail('hg_rail', L - 0.004, (0, 0.002, TOP))
    # rear clamp: two cap screws per side, QD cup on the left, index tab on top
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.0090, 0.0240):
            b.screw('hg_sc%d_%d' % (sx, int(yy * 1e4)), (sx * 0.0232, yy, -0.0080), axis=ax, r=0.0024, height=0.0012)
    b.cyl('hg_qd', 0.0060, 0.0034, (-0.0240, 0.0165, 0.0045), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('hg_qd_in', 0.0029, 0.0036, (-0.0244, 0.0165, 0.0045), axis='X', mat='secondary', segs=12)
    b.box('hg_tab', (0.0060, 0.0080, 0.0030), (0, -0.0030, 0.0175), mat='primary', bevel=0.0008)
    mid = round(ys[len(ys) // 2], 4) if ys else L / 2
    b.socket('rail_bottom', (0, mid, BOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0), default=bottom_default)
    b.socket('rail_left', (-HW, mid, -0.0015), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, -0.0015), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('optic_front', (0, round(L - 0.050, 4), TOP + 0.0095), slot='optic', tags=['pic'])


@part(id="rifle_hg_9", name="9\" Slim Handguard", slot="handguard", fits=["rifle"],
      mods=dict(mobility=0.03, adsTime=-0.03, recoil=0.04),
      desc="230 mm slotted free-float tube. Light and quick, less to hold onto.")
def rifle_hg_9(b):
    slim_handguard(b, 0.230, None)


@part(id="rifle_hg_13", name="13\" Slim Handguard", slot="handguard", fits=["rifle"], mods={},
      desc="330 mm slim slotted free-float handguard with a full-length top rail.")
def rifle_hg_13(b):
    slim_handguard(b, 0.330, 'rail_long')


@part(id="rifle_hg_15_quad", name="15\" Quad Rail", slot="handguard", fits=["rifle"],
      mods=dict(recoil=-0.04, spread=-0.05, mobility=-0.05, adsTime=0.05),
      desc="380 mm free-float quad rail. Stable and heavy; accessory rails stack on the moulded ones.")
def rifle_hg_15_quad(b):
    L, HW, TOP, BOT = 0.380, 0.020, 0.0205, -0.020
    ZC, H = (TOP + BOT) / 2, TOP - BOT
    main = dict(w=2 * HW, h=H, z=ZC, r=0.0085)
    body = b.loft('hg', [dict(main, y=0.0080), dict(main, y=L - 0.0080)], bevel=0.0008, interp=0)
    b.cut(body, b.cyl('hg_bore', 0.0168, L + 0.02, (0, L / 2, 0), segs=32))
    vents = []
    y = 0.030
    while y < L - 0.025:
        for sx in (1, -1):
            vents.append((0.016, 0.0058, 0.010, (sx * 0.0175, y, -0.0175), (0, 90 - sx * 45, 0)))
            vents.append((0.016, 0.0058, 0.010, (sx * 0.0175, y, 0.0180), (0, -90 + sx * 45, 0)))
        y += 0.026
    b.cut(body, mslot(b, 'hg_vents', vents))
    ln = L - 0.006
    b.rail('rail_t', ln, (0, 0.003, TOP))
    lite_rail(b, 'rail_b', ln, (0, 0.003, BOT), rot=(0, 180, 0))
    lite_rail(b, 'rail_r', ln, (HW, 0.003, 0.0), rot=(0, 90, 0))
    lite_rail(b, 'rail_l', ln, (-HW, 0.003, 0.0), rot=(0, -90, 0))
    # machined end caps (rounded, chamfered) with cap screws
    for nm, y0, y1 in (('cap_r', 0.0005, 0.0110), ('cap_f', L - 0.0110, L)):
        cap = b.loft(nm, [dict(y=y0, w=0.0420, h=H + 0.0016, z=ZC, r=0.0105),
                          dict(y=y0 + 0.0015, w=0.0450, h=H + 0.0046, z=ZC, r=0.0120),
                          dict(y=y1 - 0.0015, w=0.0450, h=H + 0.0046, z=ZC, r=0.0120),
                          dict(y=y1, w=0.0420, h=H + 0.0016, z=ZC, r=0.0105)], mat='metal', bevel=0.0005, interp=1)
        b.cut(cap, b.cyl(nm + '_bore', 0.0160, 0.03, (0, (y0 + y1) / 2, 0), segs=32))
        for sx, ax in ((1, 'X'), (-1, '-X')):
            b.screw(nm + '_sc%d' % sx, (sx * 0.0225, (y0 + y1) / 2, -0.0105), axis=ax, r=0.0022, height=0.0010)
    mid = round(L / 2, 4)
    rt = 0.0095
    b.socket('rail_bottom', (0, mid, BOT - rt), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW - rt, mid, 0), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW + rt, mid, 0), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('optic_front', (0, round(L - 0.060, 4), TOP + rt), slot='optic', tags=['pic'])


# ============================================================================ stocks
def buffer_tube(b, length, holes=True):
    b.lathe('tube', [(0.0, 0.0148), (length - 0.004, 0.0148), (length - 0.0015, 0.0140), (length, 0.0122)],
            loc=(0, -0.002, 0), rot=(0, 0, 180), mat='metal', segs=32)
    b.lathe('endplate', [(0.0, 0.0150), (0.0004, 0.0196), (0.0026, 0.0200), (0.0032, 0.0160)],
            loc=(0, 0, 0), rot=(0, 0, 180), mat='metal', segs=32)
    # QD lug on the end plate (left)
    b.loft('ep_qd', [dict(y=-0.0002, w=0.0070, h=0.0130, x=-0.0190, z=-0.0030, r=0.0030),
                     dict(y=-0.0098, w=0.0070, h=0.0130, x=-0.0190, z=-0.0030, r=0.0030)][::-1], mat='metal',
           bevel=0.0006, interp=0)
    b.cyl('ep_qd_in', 0.0031, 0.0074, (-0.0192, -0.0050, -0.0030), axis='X', mat='secondary', segs=12)
    nut = b.lathe('castle', [(0.0, 0.0160), (0.0006, 0.0176), (0.0074, 0.0176), (0.0080, 0.0162)],
                  loc=(0, -0.0030, 0), rot=(0, 0, 180), mat='metal', segs=36)
    b.cut(nut, mbox(b, 'nut_notch', [((0.0040, 0.0040, 0.0060),
                                      (0.0176 * math.sin(math.radians(k * 60 + 30)), -0.0108,
                                       0.0176 * math.cos(math.radians(k * 60 + 30))), (0, k * 60 + 30, 0))
                                     for k in range(6)]))
    rib = b.loft('tube_rib', [dict(y=-0.014 - (length - 0.028), w=0.0076, h=0.0050, z=-0.0148, r=0.0016),
                              dict(y=-0.014, w=0.0076, h=0.0050, z=-0.0148, r=0.0016)], mat='metal', bevel=0.0005,
                  interp=0)
    if holes:
        hs = []
        y = -0.030
        while y > -length + 0.012:
            hs.append((0.0050, 0.0034, 0.008, (0, y, -0.0172), (0, 90, 0)))
            y -= 0.016
        b.cut(rib, mslot(b, 'rib_holes', hs))


@part(id="rifle_stock_collapsible", name="Six-Position Carbine Stock", slot="stock", fits=["rifle"], mods={},
      desc="Collapsible polymer stock on a carbine buffer tube. Shown two clicks out.")
def rifle_stock_collapsible(b):
    buffer_tube(b, 0.180)
    body = b.loft('stock', [dict(y=-0.2220, w=0.0400, h=0.1240, z=-0.0370, rt=0.0100, rb=0.0070),
                            dict(y=-0.2000, w=0.0410, h=0.1150, z=-0.0400, rt=0.0110, rb=0.0080),
                            dict(y=-0.1650, w=0.0400, h=0.0780, z=-0.0225, rt=0.0130, rb=0.0100),
                            dict(y=-0.1250, w=0.0380, h=0.0480, z=-0.0070, rt=0.0150, rb=0.0120),
                            dict(y=-0.0920, w=0.0362, h=0.0400, z=-0.0020, rt=0.0170, rb=0.0130)],
                  mat='secondary', bevel=0.0012)
    b.cut(body, b.profile('win', fillet([(-0.1400, -0.0300), (-0.1920, -0.0300, 0.006), (-0.1920, -0.0800, 0.004)], 0.004),
                          0.06))
    for sx in (1, -1):   # recessed side panels on the upper strut and the butt
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.1900, -0.1080, -0.0070, 0.0080, 0.0050), 0.010,
                              loc=(sx * 0.0237, 0, 0)))
        b.cut(body, b.profile('pnlr%d' % sx, rrect(-0.2170, -0.2000, -0.0880, -0.0120, 0.0045), 0.010,
                              loc=(sx * 0.0242, 0, 0)))
    b.cut(body, mslot(b, 'sling_slot', [(0.0170, 0.0052, 0.06, (0, -0.2120, -0.0880))]))
    # cheek weld riser
    b.loft('cheek', [dict(y=-0.2190, w=0.0330, h=0.0090, z=0.0215, r=0.0040),
                     dict(y=-0.2000, w=0.0340, h=0.0105, z=0.0190, r=0.0045),
                     dict(y=-0.1500, w=0.0320, h=0.0090, z=0.0175, r=0.0042),
                     dict(y=-0.1220, w=0.0200, h=0.0040, z=0.0160, r=0.0018)], mat='secondary', bevel=0.0006)
    # rubber butt pad with horizontal grooves
    pad = side(b, 'pad', [(-0.2210, 0.0280), (-0.2365, 0.0300, 0.006), (-0.2378, -0.0995, 0.006),
                          (-0.2240, -0.1045, 0.004), (-0.2210, -0.0985)], 0.0425, r=0.003, mat='rubber', round=0.0060)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, -0.2378, 0.0200 - i * 0.0110)) for i in range(11)]))
    # adjustment lever and pin, QD cups
    side(b, 'adj_lever', [(-0.0950, -0.0205), (-0.1320, -0.0255, 0.004), (-0.1325, -0.0310, 0.002),
                          (-0.0965, -0.0272, 0.002)], 0.0110, mat='secondary', round=0.0030)
    b.cyl('adj_pin', 0.0022, 0.0130, (0, -0.0985, -0.0240), axis='X', mat='bare', segs=10)
    mcyl(b, 'stock_qd', [(0.0062, 0.0430, (0, -0.2080, 0.0060))], mat='metal', segs=20)
    mcyl(b, 'stock_qd_in', [(0.0030, 0.0436, (0, -0.2080, 0.0060))], mat='secondary', segs=10)


@part(id="rifle_stock_precision", name="Fixed Precision Stock", slot="stock", fits=["rifle"],
      mods=dict(recoil=-0.15, spread=-0.10, adsTime=0.08, mobility=-0.06),
      desc="Fixed rifle-length stock with an adjustable cheek riser and rear bag hook.")
def rifle_stock_precision(b):
    buffer_tube(b, 0.060, holes=False)
    b.lathe('sleeve', [(0.0, 0.0175), (0.003, 0.0205), (0.060, 0.0205)], loc=(0, -0.072, 0), mat='secondary', segs=32)
    body = side(b, 'stock', [(-0.0140, 0.0180, 0.004), (-0.2400, 0.0180, 0.006), (-0.2480, 0.0420, 0.004),
                             (-0.2620, 0.0460, 0.003), (-0.2620, -0.1120, 0.003), (-0.2420, -0.1140, 0.006),
                             (-0.2260, -0.0970, 0.010), (-0.2040, -0.0740, 0.006), (-0.1900, -0.0780, 0.004),
                             (-0.1780, -0.0680, 0.010), (-0.1500, -0.0440, 0.020), (-0.0900, -0.0310, 0.020),
                             (-0.0400, -0.0230, 0.010), (-0.0140, -0.0185, 0.004)],
                0.0400, r=0.003, mat='secondary', round=0.0110, n=4)
    b.cut(body, b.profile('win', fillet([(-0.1500, -0.0200, 0.004), (-0.2180, -0.0200, 0.005), (-0.2180, -0.0640, 0.006),
                                         (-0.1960, -0.0600, 0.008)], 0.004), 0.06))
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.1350, -0.0300, -0.0120, 0.0080, 0.0060), 0.010,
                              loc=(sx * 0.0245, 0, 0)))
    # adjustable cheek riser on two posts, knurled lock knob
    b.loft('riser', [dict(y=-0.2320, w=0.0300, h=0.0130, z=0.0345, r=0.0050),
                     dict(y=-0.2200, w=0.0360, h=0.0180, z=0.0350, rt=0.0080, rb=0.0040),
                     dict(y=-0.1200, w=0.0360, h=0.0170, z=0.0345, rt=0.0080, rb=0.0040),
                     dict(y=-0.0850, w=0.0240, h=0.0080, z=0.0300, r=0.0035)], mat='secondary', bevel=0.0008)
    for py in (-0.110, -0.195):
        b.lathe('post%d' % int(-py * 1000), [(0, 0.0036), (0.0080, 0.0036), (0.0090, 0.0030)], loc=(0, py, 0.0175),
                axis='Z', mat='bare', segs=16)
    b.lathe('knob', [(0, 0.0050), (0.0010, 0.0062), (0.0090, 0.0062), (0.0100, 0.0052), (0.0115, 0.0030)],
            loc=(0.0200, -0.1520, 0.0060), axis='X', mat='metal', segs=24)
    knurl = []
    for i in range(12):
        a = i * 30
        knurl.append(((0.0080, 0.0010, 0.0012), (0.0250, -0.1520 + 0.0063 * math.sin(math.radians(a)),
                                                  0.0060 + 0.0063 * math.cos(math.radians(a))), (a, 0, 0)))
    mbox(b, 'knurl', knurl, mat='metal', bevel=0)
    b.cyl('knob_l', 0.0045, 0.0030, (-0.0210, -0.1520, 0.0060), axis='X', mat='metal', segs=20, bevel=0.0005)
    # length-of-pull spacers + rubber pad
    side(b, 'spacer', [(-0.2610, 0.0460), (-0.2670, 0.0460), (-0.2670, -0.1120), (-0.2610, -0.1120)], 0.0390,
         r=0.002, mat='metal', round=0.0030)
    pad = side(b, 'pad', [(-0.2660, 0.0470), (-0.2810, 0.0485, 0.006), (-0.2830, -0.1100, 0.006),
                          (-0.2700, -0.1165, 0.004), (-0.2660, -0.1120)], 0.0420, r=0.003, mat='rubber', round=0.0065)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0030, 0.0018), (0, -0.2830, 0.0380 - i * 0.0120)) for i in range(13)]))
    # bag-rider rail under the butt + QD
    rr = b.loft('bag_rail', [dict(y=-0.2560, w=0.0200, h=0.0080, z=-0.1160, r=0.0030),
                             dict(y=-0.2280, w=0.0180, h=0.0080, z=-0.1050, r=0.0030)], mat='secondary', bevel=0.0006,
                interp=0)
    mcyl(b, 'stock_qd', [(0.0062, 0.0420, (0, -0.2450, 0.0200))], mat='metal', segs=20)
    mcyl(b, 'stock_qd_in', [(0.0030, 0.0426, (0, -0.2450, 0.0200))], mat='secondary', segs=10)


@part(id="rifle_stock_pdw", name="Twin-Rod PDW Stock", slot="stock", fits=["rifle"],
      mods=dict(adsTime=-0.08, mobility=0.06, recoil=0.10, spread=0.05),
      desc="Minimal twin-rod stock over a compact buffer housing.")
def rifle_stock_pdw(b):
    b.lathe('endplate', [(0.0, 0.0150), (0.0004, 0.0196), (0.0026, 0.0200), (0.0032, 0.0160)],
            rot=(0, 0, 180), mat='metal', segs=32)
    house = b.loft('house', [dict(y=-0.0030, w=0.0400, h=0.0380, z=-0.0030, rt=0.0100, rb=0.0060),
                             dict(y=-0.0400, w=0.0410, h=0.0390, z=-0.0030, rt=0.0110, rb=0.0060),
                             dict(y=-0.0520, w=0.0380, h=0.0320, z=-0.0040, rt=0.0100, rb=0.0060),
                             dict(y=-0.0570, w=0.0340, h=0.0260, z=-0.0040, rt=0.0080, rb=0.0050)],
                   mat='metal', bevel=0.0008)
    for sx in (1, -1):
        b.cut(house, b.profile('hp%d' % sx, rrect(-0.0480, -0.0080, -0.0160, 0.0080, 0.0040), 0.010,
                               loc=(sx * 0.0245, 0, 0)))
    b.cut(house, mslot(b, 'h_vent', [(0.0140, 0.0040, 0.06, (0, -0.0160 - i * 0.0080, 0.0030), (90, 0, 0))
                                     for i in range(3)]))
    side(b, 'lock_btn', [(-0.0240, -0.0205), (-0.0360, -0.0205), (-0.0370, -0.0255), (-0.0230, -0.0255)], 0.0140,
         r=0.002, mat='bare', round=0.0025)
    for sx in (1, -1):
        b.cyl('rod%d' % sx, 0.0045, 0.142, (sx * 0.0145, -0.1210, -0.0020), mat='bare', segs=18, bevel=0.0004)
        b.lathe('rod_cap%d' % sx, [(0, 0.0058), (0.0060, 0.0058), (0.0075, 0.0045)], loc=(sx * 0.0145, -0.0560, -0.0020),
                rot=(0, 0, 180), mat='metal', segs=18)
    butt = side(b, 'butt', [(-0.1780, 0.0230, 0.004), (-0.1920, 0.0250, 0.004), (-0.1920, -0.0700, 0.004),
                            (-0.1820, -0.0740, 0.004), (-0.1790, -0.0140, 0.010), (-0.1840, 0.0000, 0.004)],
                0.0440, r=0.003, mat='secondary', round=0.0070)
    b.cut(butt, mslot(b, 'butt_sl', [(0.0280, 0.0060, 0.06, (0, -0.1855, -0.0450), (90, 0, 0))]))
    b.loft('butt_block', [dict(y=-0.1890, w=0.0420, h=0.0200, z=-0.0020, r=0.0060),
                          dict(y=-0.1760, w=0.0400, h=0.0180, z=-0.0020, r=0.0055),
                          dict(y=-0.1700, w=0.0360, h=0.0140, z=-0.0020, r=0.0045)], mat='secondary', bevel=0.0008,
           interp=1)
    pad = side(b, 'pad', [(-0.1910, 0.0255), (-0.2000, 0.0265, 0.004), (-0.2000, -0.0715, 0.004),
                          (-0.1910, -0.0745)], 0.0460, r=0.003, mat='rubber', round=0.0045)
    b.cut(pad, mbox(b, 'pad_gr', [((0.05, 0.0026, 0.0016), (0, -0.2000, 0.0180 - i * 0.0100)) for i in range(9)]))
    b.tube('sling_loop', 0.0050, 0.0026, 0.0100, (0, -0.1860, -0.0620), axis='X', mat='metal', segs=16)


@part(id="rifle_stock_tube", name="Bare Buffer Tube", slot="stock", fits=["rifle"],
      mods=dict(adsTime=-0.12, mobility=0.10, recoil=0.25, spread=0.25),
      desc="Stockless build: carbine buffer tube with a rubber end cap.")
def rifle_stock_tube(b):
    buffer_tube(b, 0.180)
    pts = [(0, 0.0152), (0.002, 0.0164)]
    for i in range(4):
        y0 = 0.003 + i * 0.0030
        pts += [(y0, 0.0164), (y0 + 0.0008, 0.0158), (y0 + 0.0016, 0.0158), (y0 + 0.0024, 0.0164)]
    pts += [(0.0160, 0.0164), (0.0185, 0.0140), (0.0200, 0.0090), (0.0205, 0.0001)]
    b.lathe('cap', pts, loc=(0, -0.1790, 0), rot=(0, 0, 180), mat='rubber', segs=32)


# ============================================================================ grips (ar_grip)
RAKE = 18.4  # degrees
GR = math.radians(RAKE)
GF = 0.0213  # front offset of the grip axis


def grip_pt(s, f):
    """World (y, z) of the point at station s down the raked grip axis, f forward of the axis."""
    return (-GF * math.cos(GR) - s * math.sin(GR) + f * math.cos(GR),
            GF * math.sin(GR) - s * math.cos(GR) - f * math.sin(GR))


def grip_loft(b, name, secs, mat='secondary', interp=3, bevel=0.0):
    """Raked grip body. secs = [(s, front, back, w, r_front, r_back), ...] along the grip axis."""
    L = [dict(y=s, w=w, h=fr - bk, z=(fr + bk) / 2, rt=rt, rb=rb) for (s, fr, bk, w, rt, rb) in secs]
    return b.loft(name, L, loc=(0, -GF * math.cos(GR), GF * math.sin(GR)), rot=(-(90 + RAKE), 0, 0), mat=mat,
                  bevel=bevel, interp=interp, segs=6)


def grip_top(b, body):
    """Trim the body flat at the receiver interface and add the 30 mm wide top flange with a beavertail."""
    b.cut(body, b.box('top_cut', (0.07, 0.14, 0.04), (0, -0.030, 0.020)))
    side(b, 'flange', [(0.0, 0.0, 0.0), (-0.0460, 0.0, 0.0), (-0.0505, -0.0040, 0.003), (-0.0505, -0.0095, 0.003),
                       (-0.0470, -0.0150, 0.004), (-0.0300, -0.0095, 0.008), (-0.0045, -0.0068, 0.003),
                       (-0.0006, -0.0020, 0.001)], 0.0300, mat='secondary', round=0.0042, n=3)


def grip_panel(b, name, s0, s1, f0, f1, width, mat='secondary', round=0.0010, r=0.004):
    pts = [grip_pt(s0, f1), grip_pt(s0, f0), grip_pt(s1, f0), grip_pt(s1, f1)]
    return b.profile(name, fillet(pts, r), width, mat=mat, round=round, bevel=0.0)


def back_at(S, s):
    """Back-strap offset of a grip section list at station s (linear)."""
    for (s0, f0, b0, *_), (s1, f1, b1, *_) in zip(S, S[1:]):
        if s0 <= s <= s1:
            return b0 + (b1 - b0) * (s - s0) / (s1 - s0)
    return S[-1][2]


def back_grooves(b, target, S, s0, s1, pitch, width=0.0016, depth=0.0040, span=0.022):
    """Cut grooves across the back strap, perpendicular to the grip axis."""
    bx = []
    s = s0
    while s <= s1 + 1e-6:
        y, z = grip_pt(s, back_at(S, s))
        bx.append(((span, depth, width), (0, y, z), (-RAKE, 0, 0)))
        s += pitch
    return b.cut(target, mbox(b, 'bgr', bx, mat='secondary', bevel=0))


def hatch(b, target, center, ang, spacing, n, width=0.0009, depth=0.05, length=0.12):
    """Cut a set of parallel grooves through `target` (in the side plane), angle `ang` from +Y."""
    a = math.radians(ang)
    d, p = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    bx = []
    for k in range(-n, n + 1):
        bx.append(((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0)))
    return b.cut(target, mbox(b, 'hatch', bx, mat='secondary', bevel=0))


@part(id="grip_std", name="Standard Grip", slot="grip", fits=["ar_grip"], mods={},
      desc="Classic polymer pistol grip with a single finger rest.")
def grip_std(b):
    S = [(-0.006, 0.0213, -0.0215, 0.0290, 0.0140, 0.0090),
         (0.012, 0.0208, -0.0222, 0.0296, 0.0140, 0.0095),
         (0.030, 0.0194, -0.0240, 0.0306, 0.0140, 0.0110),
         (0.042, 0.0238, -0.0250, 0.0312, 0.0140, 0.0115),
         (0.054, 0.0194, -0.0258, 0.0316, 0.0140, 0.0120),
         (0.078, 0.0200, -0.0262, 0.0312, 0.0140, 0.0120),
         (0.093, 0.0224, -0.0274, 0.0318, 0.0140, 0.0118),
         (0.101, 0.0218, -0.0268, 0.0300, 0.0115, 0.0100)]
    body = grip_loft(b, 'grip', S)
    grip_top(b, body)
    # stippled side panels (raised, cross-hatched)
    for sx in (1, -1):
        pnl = grip_panel(b, 'stip%d' % sx, 0.018, 0.086, -0.0135, 0.0040, 0.0160, round=0.0009)
        pnl.location.x = sx * 0.0080
        c = grip_pt(0.052, -0.0048)
        hatch(b, pnl, c, 90 - RAKE + 40, 0.0026, 18)
        hatch(b, pnl, c, 90 - RAKE - 40, 0.0026, 18)
    # backstrap serrations (cut)
    back_grooves(b, body, S, 0.028, 0.082, 0.0060)
    # bottom plug
    grip_loft(b, 'plug', [(0.099, 0.0170, -0.0220, 0.0240, 0.0100, 0.0080),
                          (0.1035, 0.0165, -0.0215, 0.0228, 0.0095, 0.0075)], interp=0, bevel=0.0006)


@part(id="grip_ergo", name="Ergo Grip", slot="grip", fits=["ar_grip"], mods=dict(recoil=-0.04, adsTime=0.02),
      desc="Palm-swell grip with finger grooves and rubber side inserts.")
def grip_ergo(b):
    S = [(-0.006, 0.0213, -0.0216, 0.0290, 0.0140, 0.0090),
         (0.010, 0.0206, -0.0228, 0.0300, 0.0140, 0.0100),
         (0.024, 0.0178, -0.0250, 0.0318, 0.0140, 0.0120),
         (0.035, 0.0216, -0.0266, 0.0332, 0.0150, 0.0130),
         (0.047, 0.0176, -0.0276, 0.0340, 0.0150, 0.0135),
         (0.058, 0.0214, -0.0282, 0.0344, 0.0150, 0.0135),
         (0.070, 0.0174, -0.0282, 0.0340, 0.0150, 0.0135),
         (0.083, 0.0206, -0.0280, 0.0332, 0.0150, 0.0130),
         (0.097, 0.0230, -0.0290, 0.0334, 0.0150, 0.0125),
         (0.105, 0.0224, -0.0284, 0.0316, 0.0125, 0.0110)]
    body = grip_loft(b, 'grip', S, interp=2)
    grip_top(b, body)
    # rubber overmould: side inserts (grooved) and a front-strap strip that follows the finger grooves
    for sx in (1, -1):
        ins = grip_panel(b, 'ins%d' % sx, 0.020, 0.090, -0.0165, 0.0035, 0.0180, mat='rubber', round=0.0012, r=0.006)
        ins.location.x = sx * 0.0090
        hatch(b, ins, grip_pt(0.055, -0.0065), -RAKE, 0.0042, 9, width=0.0012)
    fs = [(s, fr + 0.0004, fr - 0.0110, 0.0230, 0.0105, 0.0040) for (s, fr, bk, w, rt, rb) in S[2:8]]
    grip_loft(b, 'front_ins', fs, mat='rubber', interp=2)
    # flared base with a lanyard slot
    base = grip_loft(b, 'base', [(0.0985, 0.0226, -0.0288, 0.0330, 0.0145, 0.0122),
                                 (0.1040, 0.0230, -0.0292, 0.0338, 0.0145, 0.0124),
                                 (0.1075, 0.0214, -0.0274, 0.0316, 0.0125, 0.0110)], interp=1, bevel=0.0006)
    y, z = grip_pt(0.1035, -0.0215)
    b.cut(base, mslot(b, 'lanyard', [(0.0100, 0.0040, 0.06, (0, y, z), (-RAKE, 0, 0))]))


@part(id="grip_skeleton", name="Skeleton Grip", slot="grip", fits=["ar_grip"],
      mods=dict(adsTime=-0.03, recoil=0.03, mobility=0.01),
      desc="Lightened open-frame grip. Fast handling, a little less control.")
def grip_skeleton(b):
    S = [(-0.006, 0.0213, -0.0215, 0.0270, 0.0110, 0.0080),
         (0.020, 0.0200, -0.0235, 0.0262, 0.0110, 0.0090),
         (0.060, 0.0195, -0.0265, 0.0262, 0.0110, 0.0090),
         (0.092, 0.0210, -0.0280, 0.0268, 0.0110, 0.0090),
         (0.100, 0.0205, -0.0275, 0.0250, 0.0100, 0.0080)]
    body = grip_loft(b, 'grip', S, interp=3, bevel=0.0010)
    grip_top(b, body)
    holes = []
    for s, ln in ((0.028, 0.0290), (0.054, 0.0300), (0.080, 0.0300)):
        y, z = grip_pt(s, -0.0030)
        holes.append((ln, 0.0140, 0.06, (0, y, z), (-RAKE, 0, 0)))
    b.cut(body, mslot(b, 'holes', holes, segs=8))
    # backstrap grooves and frame pin
    back_grooves(b, body, S, 0.020, 0.086, 0.0066, width=0.0020)
    y, z = grip_pt(0.092, -0.0180)
    b.cyl('frame_pin', 0.0022, 0.0285, (0, y, z), axis='X', mat='bare', segs=12)


# ============================================================================ magazines
@part(id="rifle_mag_20", name="20-Round Magazine", slot="magazine", fits=["rifle"],
      mods=dict(adsTime=-0.02, mobility=0.02), props=dict(magSize=20, reloadTime=2.0, visibleRounds=2),
      desc="Short ribbed polymer magazine. Low profile for prone.")
def rifle_mag_20(b):
    c = stick_mag(b, 0.125, 0.060, 0.80)
    mag_rounds(b, c, 2)


@part(id="rifle_mag_30", name="30-Round Magazine", slot="magazine", fits=["rifle"], mods={},
      props=dict(magSize=30, reloadTime=2.3, visibleRounds=2),
      desc="Curved ribbed polymer 30-rounder.")
def rifle_mag_30(b):
    c = stick_mag(b, 0.185, 0.050, 0.40)
    mag_rounds(b, c, 2)


@part(id="rifle_mag_30_window", name="30-Round Window Magazine", slot="magazine", fits=["rifle"],
      mods=dict(mobility=-0.01), props=dict(magSize=30, reloadTime=2.3, visibleRounds=24),
      desc="30-rounder with a smoked window strip showing the cartridge stack.")
def rifle_mag_30_window(b):
    c = stick_mag(b, 0.185, 0.050, 0.40, window=True)
    mag_rounds(b, c, 24)


@part(id="rifle_mag_drum_60", name="60-Round Twin Drum", slot="magazine", fits=["rifle"],
      mods=dict(mobility=-0.10, adsTime=0.10), props=dict(magSize=60, reloadTime=3.4, visibleRounds=2),
      desc="Twin-drum 60-round magazine. Heavy and slow to reload.")
def rifle_mag_drum_60(b):
    c = MagCurve(1.0, 1.0)
    b.profile('tower', fillet(c.band(0.006, 0.084, -MAG_HALF, MAG_HALF), 0.003), MAG_W, mat='secondary', bevel=0.0,
              round=0.0035)
    mag_feedlips(b)
    b.profile('spine_f', fillet(c.band(0.040, 0.078, MAG_HALF - 0.002, MAG_HALF + 0.0016), 0.0012), 0.012,
              mat='secondary', round=0.0015)
    for k in range(3):
        b.profile('trib%d' % k, fillet(c.band(0.042 + k * 0.011, 0.0454 + k * 0.011, -0.0255, 0.0255), 0.0012),
                  MAG_W + 0.0034, mat='secondary', round=0.0012)
    DY, DZ, R = -0.003, -0.114, 0.050
    # central hub joining the drums, with a reinforcing collar
    b.cyl('hub', 0.0455, 0.0260, (0, DY, DZ), axis='X', mat='secondary', segs=48, bevel=0.0010)
    drum = [(0.0, 0.0440), (0.0015, 0.0480), (0.0040, 0.0500), (0.0085, 0.0500), (0.0090, 0.0512), (0.0115, 0.0512),
            (0.0120, 0.0500), (0.0200, 0.0500), (0.0205, 0.0512), (0.0230, 0.0512), (0.0235, 0.0500), (0.0280, 0.0500),
            (0.0305, 0.0480), (0.0320, 0.0440)]
    cap = [(0.0, 0.0440), (0.0020, 0.0436), (0.0030, 0.0380), (0.0034, 0.0200), (0.0040, 0.0001)]
    for sx in (1, -1):
        x0 = 0.012 if sx > 0 else -0.044
        b.lathe('drum%d' % sx, drum, loc=(x0, DY, DZ), axis='X', mat='secondary', segs=48)
        xc = 0.044 if sx > 0 else -0.044
        b.lathe('cap%d' % sx, cap if sx > 0 else [(-a, r) for (a, r) in cap][::-1], loc=(xc, DY, DZ), axis='X',
                mat='secondary', segs=40)
        b.lathe('knob%d' % sx, [(0, 0.0105), (0.0050, 0.0105), (0.0065, 0.0090), (0.0068, 0.0001)] if sx > 0 else
                [(-0.0068, 0.0001), (-0.0065, 0.0090), (-0.0050, 0.0105), (0, 0.0105)],
                loc=(sx * 0.0465, DY, DZ), axis='X', mat='metal', segs=24)
        b.loft('wing%d' % sx, [dict(y=DY - 0.0140, w=0.0050, h=0.0050, x=sx * 0.0535, z=DZ, r=0.0024),
                               dict(y=DY - 0.0100, w=0.0056, h=0.0072, x=sx * 0.0535, z=DZ, r=0.0028),
                               dict(y=DY + 0.0100, w=0.0056, h=0.0072, x=sx * 0.0535, z=DZ, r=0.0028),
                               dict(y=DY + 0.0140, w=0.0050, h=0.0050, x=sx * 0.0535, z=DZ, r=0.0024)],
               mat='metal', bevel=0.0004, interp=1)
        for k in range(8):   # loading-count dimples on the cap face
            a = math.radians(k * 22.5 + 100)
            b.cyl('dot%d_%d' % (sx, k), 0.0012, 0.0008, (sx * 0.0472, DY + 0.034 * math.cos(a), DZ + 0.034 * math.sin(a)),
                  axis='X', mat='accent' if k == 0 else 'secondary', segs=8, bevel=0)
    b.loft('drum_foot', [dict(y=DY - 0.024, w=0.046, h=0.010, z=DZ - R + 0.003, r=0.0035),
                         dict(y=DY + 0.024, w=0.046, h=0.010, z=DZ - R + 0.003, r=0.0035)], mat='secondary',
           bevel=0.0010, interp=0)
    mag_rounds(b, c, 2)


# ============================================================================ second receiver: heavy support variant
def bar(b, name, y0, y1, z0, z1, x, w, mat='primary', r=None, bevel=0.0004):
    """Cheap raised bar / pad on a side face: a short loft from y0 to y1 spanning z0..z1, w thick, centred at x."""
    h = z1 - z0
    r = min(w, h) * 0.42 if r is None else r
    sec = dict(w=w, h=h, x=x, z=(z0 + z1) / 2, r=r)
    return b.loft(name, [dict(sec, y=y0), dict(sec, y=y1)], mat=mat, bevel=bevel, segs=2, interp=0)


@part(id="rifle_receiver_bulwark", name="Kestrel SR-5H Bulwark Receiver", slot="receiver",
      base=dict(damage=35, fireRate=600, recoil=0.95, spread=0.9, adsTime=0.32, mobility=0.92, range=80,
                velocity=890, loudness=1.0, modes=["auto", "semi"], caliber="5.56x45"),
      desc="Heavy-profile support receiver with a bolted trunnion, braced magwell and a bolt-mounted charging "
           "handle: slower, steadier fire at the cost of weight.")
def rifle_receiver_bulwark(b):
    # ================================================================ upper: square-shouldered, full length to the
    # buffer face (no rear charging handle), heavy bolted trunnion block at the front
    ZC, H = 0.00425, 0.0325                     # z -0.012 .. +0.0205 (rail base)
    UX = 0.0156                                 # half width of the main section
    up = b.loft('upper', [
        dict(y=-0.2000, w=0.0292, h=H, z=ZC, rt=0.0052, rb=0.0015),
        dict(y=-0.1960, w=0.0312, h=H, z=ZC, rt=0.0036, rb=0.0015),
        dict(y=-0.1200, w=0.0312, h=H, z=ZC, rt=0.0036, rb=0.0015),
        dict(y=-0.0520, w=0.0312, h=H, z=ZC, rt=0.0036, rb=0.0015),
        dict(y=-0.0470, w=0.0342, h=H, z=ZC, rt=0.0046, rb=0.0016),
        dict(y=0.0000, w=0.0342, h=H, z=ZC, rt=0.0046, rb=0.0016)], bevel=0.0007)
    # long ejection port with a machined surround (right)
    b.cut(up, b.profile('port_sur', fillet([(-0.1150, -0.0100), (-0.0470, -0.0100), (-0.0470, 0.0128),
                                            (-0.1080, 0.0128), (-0.1150, 0.0060)], 0.0030), 0.010, loc=(0.0200, 0, 0)))
    b.cut(up, b.profile('port_cut', fillet([(-0.1110, -0.0068), (-0.0505, -0.0068), (-0.0505, 0.0100),
                                            (-0.1060, 0.0100), (-0.1110, 0.0050)], 0.0022), 0.016, loc=(0.0140, 0, 0)))
    # milled lightening pockets (left: one long panel; right: rear panel behind the deflector)
    b.cut(up, b.profile('pk_l', fillet([(-0.1880, -0.0070), (-0.0600, -0.0070), (-0.0540, -0.0010), (-0.0540, 0.0085),
                                        (-0.1880, 0.0085)], 0.0028), 0.010, loc=(-0.0191, 0, 0)))
    b.cut(up, b.profile('pk_r', fillet([(-0.1880, -0.0070), (-0.1400, -0.0070), (-0.1340, -0.0010), (-0.1340, 0.0085),
                                        (-0.1880, 0.0085)], 0.0028), 0.010, loc=(0.0191, 0, 0)))
    b.cut(up, mbox(b, 'pk_vents', [((0.0030, 0.0024, 0.0100), (-0.0142, -0.1790 + i * 0.0068, 0.0008), (-28, 0, 0))
                                   for i in range(3)]))
    # raised stiffening ribs under the rail (both sides) and along the left pocket
    for sx in (1, -1):
        bar(b, 'rib_t%d' % sx, -0.1920, -0.0540, 0.0118, 0.0162, sx * (UX + 0.0004), 0.0026)
    bar(b, 'rib_l', -0.1500, -0.0700, -0.0030, 0.0010, -(UX - 0.0010), 0.0022)
    b.rail('top_rail', 0.196, (0, -0.198, 0.0205))
    # trunnion block: four cross bolts per side and a witness groove
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for (y, z) in ((-0.0370, 0.0100), (-0.0115, -0.0050)):
            b.screw('tr_sc%d_%d' % (sx, int(-y * 1e4)), (sx * 0.0170, y, z), axis=ax, r=0.0030, height=0.0012)
        mcyl(b, 'tr_pin%d' % sx, [(0.0022, 0.0010, (sx * 0.0173, y, z)) for (y, z) in ((-0.0370, -0.0050), (-0.0115, 0.0100))],
             mat='bare', segs=12)
    b.cut(up, mslot(b, 'tr_groove', [(0.0200, 0.0014, 0.0016, (sx * 0.0171, -0.0242, 0.0025), (90, 0, 0)) for sx in (1, -1)]))
    # blocky brass deflector behind the port and a shell guide ledge under it
    side(b, 'deflector', [(-0.1130, -0.0060), (-0.1130, 0.0118), (-0.1250, 0.0118, 0.004), (-0.1330, 0.0040, 0.004),
                          (-0.1330, -0.0060)], 0.0080, r=0.0015, x=0.0160, mat='primary', round=0.0020, n=2)
    bar(b, 'port_ledge', -0.1100, -0.0510, -0.0098, -0.0078, 0.0160, 0.0036, mat='metal', r=0.0007)
    # bolt carrier with the charging handle riding in the port (all animated)
    car = b.box('carrier', (0.019, 0.090, 0.014), (0.0015, -0.107, 0.002), mat='bare', bevel=0.0010, node='anim_bolt')
    b.cut(car, mslot(b, 'car_cut', [(0.030, 0.0036, 0.0030, (0.0110, -0.1000, -0.0015)),
                                     (0.030, 0.0036, 0.0030, (0.0110, -0.1000, 0.0055))]))
    b.cyl('bolt_head', 0.0062, 0.020, (0.0040, -0.052, 0.002), mat='bare', segs=18, node='anim_bolt')
    b.box('extractor', (0.0020, 0.012, 0.0030), (0.0095, -0.0500, 0.0060), mat='metal', bevel=0.0003, node='anim_bolt')
    b.cyl('ch_stem', 0.0034, 0.0150, (0.0165, -0.0720, 0.0020), axis='X', mat='metal', segs=16, node='anim_bolt')
    knob = [(0.0, 0.0036), (0.0012, 0.0050), (0.0030, 0.0058)]
    s = 0.0036
    while s < 0.0100:
        knob += [(s, 0.0060), (s + 0.0005, 0.0064), (s + 0.0013, 0.0064), (s + 0.0018, 0.0060)]
        s += 0.0022
    knob += [(0.0108, 0.0058), (0.0122, 0.0044), (0.0128, 0.0001)]
    b.lathe('ch_knob', knob, loc=(0.0225, -0.0720, 0.0020), axis='X', mat='metal', segs=24, node='anim_bolt')
    # rear bridge: sling plate (left), take-down latch on top of the buffer face
    b.cyl('qd_l', 0.0062, 0.0030, (-0.0152, -0.1905, 0.0030), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_l_in', 0.0030, 0.0034, (-0.0156, -0.1905, 0.0030), axis='X', mat='secondary', segs=12)
    b.screw('br_sc', (0.0150, -0.1905, 0.0030), axis='X', r=0.0030, height=0.0012, kind='torx')
    # inspection plate in the right rear pocket (carries the name), riveted at both ends
    bar(b, 'insp_plate', -0.1800, -0.1400, -0.0052, 0.0068, 0.0150, 0.0016, r=0.0007)
    mcyl(b, 'insp_riv', [(0.0013, 0.0008, (0.0160, y, 0.0008)) for y in (-0.1770, -0.1430)], mat='bare', segs=10)

    # ================================================================ lower: billet, magwell braced to the trunnion
    LW = 0.029
    lower = side(b, 'lower', [(-0.004, -0.012, 0.0), (-0.200, -0.012, 0.0), (-0.200, -0.0190, 0.0030),
                              (-0.212, -0.0235, 0.0030), (-0.212, -0.030, 0.0012), (-0.100, -0.030, 0.0),
                              (-0.100, -0.044, 0.0), (-0.034, -0.044, 0.0), (-0.0075, -0.0200, 0.0040),
                              (-0.004, -0.0165, 0.0020)],
                 LW, round=0.0025, bevel=0.0008)
    mw = side(b, 'magwell', [(-0.1040, -0.0150, 0.0015), (-0.1040, -0.0500, 0.0030), (-0.0995, -0.0555, 0.0030),
                             (-0.0290, -0.0555, 0.0040), (-0.0245, -0.0490, 0.0040), (-0.0060, -0.0215, 0.0040),
                             (-0.0060, -0.0150, 0.0015)], 0.0336, round=0.0030, bevel=0.0008)
    for tg in (lower, mw):
        b.cut(tg, b.box('mw_cut', (0.0234, 0.062, 0.060), (0, -0.066, -0.040)))
        # open triangle between the magwell front wall and the brace strut
        b.cut(tg, b.profile('brace_win', fillet([(-0.0295, -0.0265), (-0.0295, -0.0445), (-0.0188, -0.0265)], 0.0022),
                            0.06))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0620, w=0.0300, d=0.0700, r=0.004),
                                     dict(z=-0.0560, w=0.0286, d=0.0680, r=0.003),
                                     dict(z=-0.0490, w=0.0234, d=0.0620, r=0.001)], yc=-0.066, bevel=0, interp=1))
    # raised lip around the magwell mouth and a rib along the brace strut
    lip = bar(b, 'mw_lip', -0.1052, -0.0272, -0.0568, -0.0518, 0.0, 0.0362, r=0.0016, bevel=0.0005)
    b.cut(lip, b.box('lip_cut', (0.0286, 0.0680, 0.02), (0, -0.066, -0.055)))
    for sx in (1, -1):
        b.loft('brace_rib%d' % sx, [dict(y=0.0, w=0.0020, h=0.0030, x=sx * 0.0170, r=0.0009),
                                    dict(y=0.0240, w=0.0020, h=0.0030, x=sx * 0.0170, r=0.0009)],
               loc=(0, -0.0262, -0.0468), rot=(56.0, 0, 0), bevel=0.0003, segs=2, interp=0)
    # raked grip grooves on the magwell flanks
    for sx in (1, -1):   # recessed flank panels (markings) above a row of raked grip cuts
        b.cut(mw, b.profile('mw_pk%d' % sx, fillet([(-0.0990, -0.0290), (-0.0370, -0.0290), (-0.0370, -0.0190),
                                                   (-0.0990, -0.0190)], 0.0025, 2), 0.012, loc=(sx * 0.0212, 0, 0)))
    b.cut(mw, mbox(b, 'mw_gr', [((0.0044, 0.0034, 0.0170), (sx * 0.0168, -0.0900 + i * 0.0130, -0.0415), (-31, 0, 0))
                                for i in range(4) for sx in (1, -1)]))
    # serrated front strap on the brace
    b.cut(mw, mbox(b, 'brace_ser', [((0.0220, 0.0030, 0.0012), (0, -0.0228 + i * 0.0030, -0.0468 + i * 0.0050), (-31, 0, 0))
                                    for i in range(5)]))
    # winter trigger guard: squared, deep, flat-bottomed
    side(b, 'guard', [(-0.1000, -0.0460, 0.0), (-0.1000, -0.0665, 0.0040), (-0.1440, -0.0665, 0.0070),
                      (-0.1535, -0.0540, 0.0050), (-0.1535, -0.0295, 0.0), (-0.1485, -0.0295, 0.0),
                      (-0.1485, -0.0520, 0.0040), (-0.1420, -0.0615, 0.0050), (-0.1050, -0.0615, 0.0030),
                      (-0.1050, -0.0460, 0.0)], 0.0130, mat='primary', round=0.0028, bevel=0.0006)
    # straight flat-faced trigger
    side(b, 'trigger', [(-0.1140, -0.0285), (-0.1156, -0.0370), (-0.1166, -0.0440), (-0.1152, -0.0500, 0.0008),
                        (-0.1140, -0.0528, 0.0008), (-0.1186, -0.0532, 0.0010), (-0.1226, -0.0480), (-0.1238, -0.0400),
                        (-0.1236, -0.0285)], 0.0068, r=0.0012, mat='metal', round=0.0014, n=2)
    # pins: big hex-headed take-down bolts front and rear, small fire-control pins
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('td_f%d' % sx, (sx * 0.0168, -0.0170, -0.0215), axis=ax, r=0.0034, height=0.0012, mat='bare')
        b.screw('td_r%d' % sx, (sx * LW / 2, -0.1880, -0.0190), axis=ax, r=0.0038, height=0.0014, mat='bare')
    PINS = [(-0.1230, -0.0220, 0.0024, 0.0042), (-0.1370, -0.0195, 0.0024, 0.0042)]
    mcyl(b, 'pin_boss', [(rb, LW + 0.0008, (0, y, z)) for (y, z, rp, rb) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(rp, LW + 0.0020, (0, y, z)) for (y, z, rp, rb) in PINS], mat='bare', segs=14)
    # selector: long 3-position lever on the left, stub on the right
    mcyl(b, 'sel_boss', [(0.0052, LW + 0.0018, (0, -0.1560, -0.0200))], mat='metal', segs=20)
    side(b, 'sel_l', [(-0.1570, -0.0165), (-0.1360, -0.0182, 0.0018), (-0.1350, -0.0210, 0.0018), (-0.1570, -0.0235)],
         0.0028, r=0.0012, x=-0.0166, mat='metal', round=0.0008, n=2)
    side(b, 'sel_r', [(-0.1548, -0.0178), (-0.1660, -0.0186, 0.0012), (-0.1665, -0.0214, 0.0012), (-0.1548, -0.0222)],
         0.0024, r=0.0010, x=0.0164, mat='metal', round=0.0008, n=2)
    mcyl(b, 'sel_dots', [(0.0009, 0.0006, (-LW / 2 - 0.0002, y, z)) for (y, z) in ((-0.1300, -0.0150), (-0.1290, -0.0200),
                                                                               (-0.1310, -0.0250))], mat='accent', segs=8)
    # magazine release (right): rectangular serrated pad in a fence
    bar(b, 'mr_fence', -0.1195, -0.1045, -0.0285, -0.0165, 0.0150, 0.0022, r=0.0010)
    mr = side(b, 'mag_rel', rrect(-0.1175, -0.1065, -0.0268, -0.0182, 0.0016), 0.0030, x=0.0162, mat='metal', round=0.0008, n=2)
    b.cut(mr, mbox(b, 'mr_ser', [((0.0014, 0.0008, 0.0100), (0.0178, -0.1158 + k * 0.0019, -0.0225)) for k in range(5)]))
    # bolt catch (left): big paddle
    bar(b, 'bc_boss', -0.0990, -0.0850, -0.0215, -0.0130, -0.0160, 0.0024, r=0.0010)
    bc = side(b, 'bolt_catch', [(-0.0975, -0.0140), (-0.0860, -0.0140, 0.002), (-0.0850, -0.0285, 0.004), (-0.0985, -0.0285, 0.004)],
              0.0028, r=0.0010, x=-0.0182, mat='metal', round=0.0008, n=2)
    b.cut(bc, mbox(b, 'bc_ser', [((0.0012, 0.0110, 0.0007), (-0.0197, -0.0917, -0.0205 - i * 0.0020)) for i in range(4)]))
    # markings
    b.text('t_model', 'KESTREL SR-5H', 0.0027, (0.0154, -0.0680, -0.0240), side='right')
    b.text('t_name', 'BULWARK', 0.0026, (0.0158, -0.1600, 0.0010), side='right')
    b.text('t_cal', 'CAL 5.56x45', 0.0021, (-0.0154, -0.0680, -0.0240), side='left')
    b.text('t_serial', 'KB-22061', 0.0024, (-0.0146, -0.1200, 0.0055), side='left')
    b.text('t_auto', 'S  1  A', 0.0018, (-LW / 2 - 0.0001, -0.1180, -0.0200), side='left')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['rifle'], default='rifle_barrel_145')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['rifle'], default='rifle_hg_13')
    b.socket('stock', (0, -0.200, 0), slot='stock', tags=['rifle'], default='rifle_stock_collapsible')
    b.socket('grip', (0, -0.160, -0.030), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, -0.066, -0.012), slot='magazine', tags=['rifle'], default='rifle_mag_30')
    b.socket('optic', (0, -0.090, 0.030), slot='optic', tags=['pic'], default='opt_holo')
    b.fx('eject', (0.016, -0.078, 0.002))
    b.fx('sight', (0, -0.090, 0.030))
