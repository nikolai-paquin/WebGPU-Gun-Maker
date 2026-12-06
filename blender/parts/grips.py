"""Shared `ar_grip` pistol grips, second set (group `grips`).

Interface (same as grip_std / grip_ergo / grip_skeleton in rifle.py): origin = top-front corner on the flat receiver
underside; the top face spans y in [-0.046, 0], 30 mm wide, at z = 0; a short beavertail runs back to y = -0.0505.
Every grip is a loft down a raked axis (station `s` along the axis, `f` forward of it), trimmed flat at z = 0 and
capped by the common 30 mm top flange.
"""
import math
import bmesh
from mathutils import Vector
from lib import part, _xf

GF = 0.0213  # front offset of the grip axis (front strap meets the origin)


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
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r, radius2=r, depth=ln)
        bmesh.ops.transform(bm, matrix=_xf(loc, (0, 90, 0)), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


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


class Rig:
    """Raked grip axis. s = station down the axis, f = offset forward of it."""

    def __init__(self, rake):
        self.rake = rake
        self.a = math.radians(rake)
        self.axis = 90 - rake      # hatch angle parallel to the grip axis
        self.perp = -rake          # hatch angle across the grip

    def pt(self, s, f):
        c, sn = math.cos(self.a), math.sin(self.a)
        return (-GF * c - s * sn + f * c, GF * sn - s * c - f * sn)

    def loft(self, b, name, secs, mat='secondary', interp=3, bevel=0.0):
        """secs = [(s, front, back, w, r_front, r_back[, x]), ...]"""
        L = [dict(y=q[0], w=q[3], h=q[1] - q[2], z=(q[1] + q[2]) / 2, rt=q[4], rb=q[5],
                  x=(q[6] if len(q) > 6 else 0.0)) for q in secs]
        return b.loft(name, L, loc=(0, -GF * math.cos(self.a), GF * math.sin(self.a)),
                      rot=(-(90 + self.rake), 0, 0), mat=mat, bevel=bevel, interp=interp, segs=6)

    def panel(self, b, name, s0, s1, f0, f1, width, x, mat='secondary', round=0.0010, r=0.004):
        pts = [self.pt(s0, f1), self.pt(s0, f0), self.pt(s1, f0), self.pt(s1, f1)]
        p = b.profile(name, fillet(pts, r), width, mat=mat, round=round, bevel=0.0)
        p.location.x = x
        return p

    @staticmethod
    def strap(S, s, front=False):
        k = 1 if front else 2
        for q0, q1 in zip(S, S[1:]):
            if q0[0] <= s <= q1[0]:
                return q0[k] + (q1[k] - q0[k]) * (s - q0[0]) / (q1[0] - q0[0])
        return S[-1][k]

    def grooves(self, b, target, S, s0, s1, pitch, front=False, width=0.0016, depth=0.0040, span=0.022):
        """Cut grooves across the back (or front) strap, perpendicular to the grip axis."""
        bx = []
        s = s0
        while s <= s1 + 1e-6:
            y, z = self.pt(s, self.strap(S, s, front))
            bx.append(((span, depth, width), (0, y, z), (-self.rake, 0, 0)))
            s += pitch
        return b.cut(target, mbox(b, 'gr', bx, mat='secondary', bevel=0))

    def rot(self):
        return (-self.rake, 0, 0)


def hatch(b, target, center, ang, spacing, n, width=0.0009, depth=0.05, length=0.12):
    """Cut parallel grooves through `target` (in the side plane), angle `ang` from +Y."""
    a = math.radians(ang)
    p = (-math.sin(a), math.cos(a))
    bx = []
    for k in range(-n, n + 1):
        bx.append(((depth, length, width), (0, center[0] + k * spacing * p[0], center[1] + k * spacing * p[1]), (ang, 0, 0)))
    return b.cut(target, mbox(b, 'hatch', bx, mat='secondary', bevel=0))


def grip_top(b, body, mat='secondary', collar=False):
    """Trim the body flat at the receiver interface and add the 30 mm wide top flange with a beavertail.
    collar=True: a deeper, flat-sided band for flanges in a different material than the body (the body is
    trimmed 1 mm lower so it cannot show through the top face)."""
    b.cut(body, b.box('top_cut', (0.09, 0.16, 0.04), (0, -0.030, 0.019 if collar else 0.020)))
    if collar:
        pts = [(0.0, 0.0, 0.0), (-0.0460, 0.0, 0.0), (-0.0505, -0.0040, 0.003), (-0.0505, -0.0110, 0.003),
               (-0.0470, -0.0165, 0.004), (-0.0300, -0.0125, 0.008), (-0.0042, -0.0105, 0.002),
               (-0.0006, -0.0020, 0.001)]
        return b.profile('flange', fillet(pts, 0.002, 3), 0.0310, mat=mat, bevel=0.0, round=0.0014)
    pts = [(0.0, 0.0, 0.0), (-0.0460, 0.0, 0.0), (-0.0505, -0.0040, 0.003), (-0.0505, -0.0095, 0.003),
           (-0.0470, -0.0150, 0.004), (-0.0300, -0.0095, 0.008), (-0.0045, -0.0068, 0.003),
           (-0.0006, -0.0020, 0.001)]
    return b.profile('flange', fillet(pts, 0.002, 3), 0.0300, mat=mat, bevel=0.0, round=0.0042)


# ============================================================================ 1. vertical
@part(id="grip_vertical", name="Plumb Compact Grip", slot="grip", fits=["ar_grip"],
      mods=dict(adsTime=-0.04, mobility=0.02, recoil=0.05),
      desc="Slim, near-vertical grip that keeps the wrist straight on short weapons: quick to point, less leverage against recoil.")
def grip_vertical(b):
    R = Rig(6.5)
    S = [(-0.006, 0.0213, -0.0215, 0.0284, 0.0125, 0.0090),
         (0.010, 0.0207, -0.0204, 0.0278, 0.0125, 0.0100),
         (0.026, 0.0188, -0.0180, 0.0270, 0.0125, 0.0115),
         (0.050, 0.0184, -0.0172, 0.0272, 0.0125, 0.0115),
         (0.074, 0.0186, -0.0176, 0.0276, 0.0125, 0.0115),
         (0.088, 0.0210, -0.0186, 0.0284, 0.0125, 0.0115),
         (0.096, 0.0204, -0.0182, 0.0276, 0.0110, 0.0100)]
    body = R.loft(b, 'grip', S)
    grip_top(b, body)
    # ribbed side panels
    for sx in (1, -1):
        pnl = R.panel(b, 'rib%d' % sx, 0.022, 0.084, -0.0100, 0.0082, 0.0150, sx * 0.0068, round=0.0010, r=0.0045)
        hatch(b, pnl, R.pt(0.053, -0.001), R.perp, 0.0034, 10, width=0.0013)
        b.screw('scr%d' % sx, (sx * 0.0136, *R.pt(0.0125, 0.001)), axis='X' if sx > 0 else '-X', r=0.0024,
                height=0.0012, kind='torx')
    R.grooves(b, body, S, 0.030, 0.078, 0.0048, front=True, width=0.0014, depth=0.0030, span=0.020)
    R.grooves(b, body, S, 0.024, 0.084, 0.0060, width=0.0018, depth=0.0034, span=0.020)
    # steel butt cap, slightly proud
    R.loft(b, 'cap', [(0.0945, 0.0214, -0.0192, 0.0292, 0.0120, 0.0110),
                      (0.0995, 0.0214, -0.0192, 0.0292, 0.0120, 0.0110),
                      (0.1020, 0.0196, -0.0174, 0.0262, 0.0100, 0.0090)], mat='metal', interp=0, bevel=0.0006)
    y, z = R.pt(0.0970, 0.0010)
    b.cyl('lanyard_pin', 0.0019, 0.0298, (0, y, z), axis='X', mat='bare', segs=12, bevel=0.0003)


# ============================================================================ 2. target
@part(id="grip_target", name="Meridian Target Grip", slot="grip", fits=["ar_grip"],
      mods=dict(recoil=-0.06, spread=-0.05, adsTime=0.06, mobility=-0.02),
      desc="Oversized match grip with an adjustable palm shelf and thumb rest: locks the hand in place at the cost of handling speed.")
def grip_target(b):
    R = Rig(18.4)
    S = [(-0.006, 0.0213, -0.0216, 0.0292, 0.0140, 0.0090),
         (0.010, 0.0208, -0.0232, 0.0316, 0.0140, 0.0110),
         (0.026, 0.0196, -0.0262, 0.0350, 0.0150, 0.0140),
         (0.046, 0.0200, -0.0292, 0.0368, 0.0160, 0.0160),
         (0.066, 0.0202, -0.0302, 0.0374, 0.0160, 0.0160),
         (0.086, 0.0206, -0.0298, 0.0370, 0.0160, 0.0150),
         (0.100, 0.0212, -0.0292, 0.0366, 0.0140, 0.0130)]
    body = R.loft(b, 'grip', S)
    grip_top(b, body)
    # stippled palm panel (right) and finger panel (left, below the thumb rest)
    for sx, s0, s1 in ((1, 0.030, 0.090), (-1, 0.052, 0.076)):
        pnl = R.panel(b, 'stip%d' % sx, s0, s1, -0.0200, 0.0050, 0.0180, sx * 0.0106, round=0.0012, r=0.006)
        c = R.pt((s0 + s1) / 2, -0.0075)
        hatch(b, pnl, c, R.axis + 35, 0.0024, 18, width=0.0008)
        hatch(b, pnl, c, R.axis - 35, 0.0024, 18, width=0.0008)
    R.grooves(b, body, S, 0.030, 0.090, 0.0060, front=True, width=0.0016, depth=0.0030, span=0.020)
    # thumb rest: flat ledge on the left side, fairing into the body below
    R.loft(b, 'thumb', [(0.0240, 0.0135, -0.0215, 0.0190, 0.0060, 0.0060, -0.0170),
                        (0.0285, 0.0135, -0.0215, 0.0190, 0.0060, 0.0060, -0.0170),
                        (0.0400, 0.0085, -0.0165, 0.0090, 0.0040, 0.0040, -0.0150),
                        (0.0480, 0.0040, -0.0120, 0.0030, 0.0014, 0.0014, -0.0150)], interp=2, bevel=0.0005)
    # palm shelf: wide dish under the heel of the hand, offset to the right and rear
    R.loft(b, 'shelf', [(0.0970, 0.0222, -0.0304, 0.0380, 0.0140, 0.0130, 0.0),
                        (0.1005, 0.0236, -0.0400, 0.0500, 0.0140, 0.0160, 0.0050),
                        (0.1060, 0.0240, -0.0420, 0.0540, 0.0140, 0.0180, 0.0060),
                        (0.1085, 0.0226, -0.0400, 0.0510, 0.0120, 0.0160, 0.0055)], interp=2, bevel=0.0005)
    # adjuster: slotted steel bracket on the left side with two clamp screws
    br = R.panel(b, 'bracket', 0.078, 0.1035, -0.0125, 0.0060, 0.0044, -0.0187, mat='metal', round=0.0008, r=0.003)
    y, z = R.pt(0.0895, -0.0032)
    b.cut(br, mslot(b, 'adj', [(0.0170, 0.0034, 0.0030, (-0.0209, y, z), (R.axis, 0, 0))]))
    for i, s in enumerate((0.0835, 0.0955)):
        y, z = R.pt(s, -0.0032)
        b.screw('adj_scr%d' % i, (-0.0207, y, z), axis='-X', r=0.0027, height=0.0014, kind='hex', mat='bare')
    # index marks beside the slot
    mk = []
    for k in range(5):
        y, z = R.pt(0.0835 + k * 0.003, 0.0030)
        mk.append(((0.0006, 0.0030, 0.0005), (-0.0209, y, z), R.rot()))
    mbox(b, 'index', mk, mat='mark', bevel=0)


# ============================================================================ 3. rubber
@part(id="grip_rubber", name="Tacklite Overmould Grip", slot="grip", fits=["ar_grip"],
      mods=dict(recoil=-0.06, adsTime=0.03, mobility=-0.01),
      desc="Soft rubber over-moulded grip with deep finger grooves and a flared base: soaks up recoil, a touch slower to shift in the hand.")
def grip_rubber(b):
    R = Rig(18.4)
    S = [(-0.006, 0.0213, -0.0216, 0.0292, 0.0140, 0.0090),
         (0.012, 0.0208, -0.0236, 0.0312, 0.0145, 0.0110),
         (0.026, 0.0180, -0.0258, 0.0330, 0.0150, 0.0130),
         (0.037, 0.0228, -0.0270, 0.0340, 0.0150, 0.0135),
         (0.048, 0.0182, -0.0278, 0.0346, 0.0150, 0.0140),
         (0.059, 0.0228, -0.0282, 0.0348, 0.0150, 0.0140),
         (0.070, 0.0182, -0.0282, 0.0346, 0.0150, 0.0140),
         (0.081, 0.0226, -0.0282, 0.0344, 0.0150, 0.0140),
         (0.090, 0.0222, -0.0288, 0.0350, 0.0150, 0.0140),
         (0.098, 0.0262, -0.0322, 0.0394, 0.0160, 0.0150),
         (0.103, 0.0280, -0.0338, 0.0414, 0.0160, 0.0150),
         (0.1055, 0.0268, -0.0326, 0.0398, 0.0140, 0.0130)]
    body = R.loft(b, 'grip', S, mat='rubber', interp=2)
    grip_top(b, body)
    # pebbled palm pads
    for sx in (1, -1):
        R.panel(b, 'pad%d' % sx, 0.022, 0.088, -0.0185, 0.0040, 0.0180, sx * 0.0092, mat='rubber', round=0.0014, r=0.007)
        nubs = []
        row = 0
        s = 0.0285
        while s <= 0.0820:
            f = -0.0150 + (0.0020 if row % 2 else 0.0)
            while f <= 0.0012:
                y, z = R.pt(s, f)
                nubs.append((0.0013, 0.0022, (sx * 0.0182, y, z)))
                f += 0.0040
            s += 0.0036
            row += 1
        mcyl(b, 'nubs%d' % sx, nubs, mat='rubber', segs=8, bevel=0.0)
    R.grooves(b, body, S, 0.030, 0.086, 0.0056, width=0.0018, depth=0.0036, span=0.022)
    # polymer core showing at the base, with a lanyard slot
    base = R.loft(b, 'core', [(0.1040, 0.0246, -0.0304, 0.0364, 0.0130, 0.0120),
                              (0.1080, 0.0246, -0.0304, 0.0364, 0.0130, 0.0120),
                              (0.1100, 0.0232, -0.0290, 0.0340, 0.0115, 0.0105)], interp=0, bevel=0.0006)
    y, z = R.pt(0.1075, -0.0235)
    b.cut(base, mslot(b, 'lanyard', [(0.0100, 0.0036, 0.06, (0, y, z), R.rot())]))


# ============================================================================ 4. wood
@part(id="grip_wood", name="Heritage Walnut Grip", slot="grip", fits=["ar_grip"],
      mods=dict(recoil=-0.03, spread=-0.03, adsTime=0.04),
      desc="Hand-checkered walnut grip with a blued steel collar and butt cap: dense and steady, heavier in the swing.")
def grip_wood(b):
    R = Rig(18.4)
    S = [(-0.006, 0.0213, -0.0215, 0.0282, 0.0140, 0.0100),
         (0.012, 0.0200, -0.0218, 0.0294, 0.0145, 0.0125),
         (0.030, 0.0186, -0.0226, 0.0316, 0.0155, 0.0145),
         (0.055, 0.0198, -0.0262, 0.0330, 0.0165, 0.0165),
         (0.078, 0.0218, -0.0290, 0.0344, 0.0172, 0.0172),
         (0.094, 0.0226, -0.0296, 0.0346, 0.0173, 0.0173)]
    body = R.loft(b, 'grip', S, mat='wood')
    grip_top(b, body, mat='metal', collar=True)
    # checkered panels with a plain border
    for sx in (1, -1):
        pnl = R.panel(b, 'chk%d' % sx, 0.027, 0.072, -0.0165, 0.0050, 0.0172, sx * 0.0086, mat='wood', round=0.0012, r=0.008)
        c = R.pt(0.046, -0.0058)
        hatch(b, pnl, c, R.axis + 28, 0.0023, 18, width=0.0008)
        hatch(b, pnl, c, R.axis - 28, 0.0023, 18, width=0.0008)
        # escutcheon and grip screw
        y, z = R.pt(0.0815, -0.0040)
        b.cyl('esc%d' % sx, 0.0048, 0.0012, (sx * 0.0170, y, z), axis='X', mat='metal', segs=20, bevel=0.0003)
        b.screw('scr%d' % sx, (sx * 0.0175, y, z), axis='X' if sx > 0 else '-X', r=0.0030, height=0.0011,
                kind='slot', mat='bare')
    # steel butt cap, domed
    R.loft(b, 'cap', [(0.0925, 0.0231, -0.0301, 0.0354, 0.0175, 0.0175),
                      (0.0985, 0.0233, -0.0303, 0.0356, 0.0175, 0.0175),
                      (0.1035, 0.0208, -0.0278, 0.0312, 0.0150, 0.0150),
                      (0.1060, 0.0150, -0.0220, 0.0216, 0.0105, 0.0105)], mat='metal', interp=2)
    y, z = R.pt(0.0955, 0.0)
    b.cyl('cap_pin', 0.0016, 0.0362, (0, y, z - 0.0), axis='X', mat='bare', segs=12, bevel=0.0003)


# ============================================================================ 5. storage
@part(id="grip_storage", name="Cache Utility Grip", slot="grip", fits=["ar_grip"],
      mods=dict(recoil=-0.03, adsTime=0.02, mobility=-0.01),
      desc="Square-shouldered polymer grip with a hinged base door over a spare-cell compartment: useful weight low in the hand.")
def grip_storage(b):
    R = Rig(18.4)
    S = [(-0.006, 0.0213, -0.0215, 0.0290, 0.0100, 0.0080),
         (0.012, 0.0206, -0.0226, 0.0300, 0.0090, 0.0080),
         (0.024, 0.0188, -0.0240, 0.0308, 0.0080, 0.0080),
         (0.034, 0.0230, -0.0252, 0.0312, 0.0080, 0.0080),
         (0.046, 0.0196, -0.0262, 0.0316, 0.0080, 0.0080),
         (0.075, 0.0204, -0.0276, 0.0322, 0.0080, 0.0080),
         (0.0985, 0.0212, -0.0288, 0.0328, 0.0080, 0.0080)]
    body = R.loft(b, 'grip', S)
    grip_top(b, body)
    # cell window through the lower body, with the spare cell showing
    y, z = R.pt(0.079, -0.0040)
    b.cut(body, mbox(b, 'win', [((0.06, 0.0080, 0.0220), (0, y, z), R.rot())], bevel=0))
    b.cyl('cell', 0.0118, 0.0290, (0, y, z), axis='Z', rot=R.rot(), mat='bare', segs=24, bevel=0.0004)
    y2, z2 = R.pt(0.072, -0.0040)
    b.cyl('cell_band', 0.0121, 0.0040, (0, y2, z2), axis='Z', rot=R.rot(), mat='accent', segs=24, bevel=0.0)
    # square-grid stippled panels
    for sx in (1, -1):
        pnl = R.panel(b, 'stip%d' % sx, 0.018, 0.060, -0.0180, 0.0040, 0.0170, sx * 0.0080, round=0.0009, r=0.003)
        c = R.pt(0.039, -0.0070)
        hatch(b, pnl, c, R.axis, 0.0022, 6, width=0.0008)
        hatch(b, pnl, c, R.perp, 0.0022, 11, width=0.0008)
    R.grooves(b, body, S, 0.030, 0.092, 0.0062, width=0.0018, depth=0.0036, span=0.020)
    # gasket, door, hinge and latch
    R.loft(b, 'gasket', [(0.0975, 0.0198, -0.0274, 0.0300, 0.0070, 0.0070),
                         (0.1010, 0.0198, -0.0274, 0.0300, 0.0070, 0.0070)], mat='rubber', interp=0)
    R.loft(b, 'door', [(0.0995, 0.0213, -0.0289, 0.0330, 0.0080, 0.0080),
                       (0.1040, 0.0213, -0.0289, 0.0330, 0.0080, 0.0080),
                       (0.1056, 0.0200, -0.0276, 0.0312, 0.0070, 0.0070)], interp=0, bevel=0.0005)
    y, z = R.pt(0.1000, -0.0286)
    b.cyl('hinge_c', 0.0031, 0.0110, (0, y, z), axis='X', mat='secondary', segs=16, bevel=0.0004)
    for sx in (1, -1):
        b.cyl('hinge%d' % sx, 0.0031, 0.0070, (sx * 0.0096, y, z), axis='X', mat='secondary', segs=16, bevel=0.0004)
    b.cyl('hinge_pin', 0.0012, 0.0280, (0, y, z), axis='X', mat='bare', segs=12, bevel=0.0002)
    y, z = R.pt(0.0990, 0.0222)
    mbox(b, 'latch', [((0.0120, 0.0034, 0.0100), (0, y, z), R.rot())], mat='metal', bevel=0.0006)
    lg = []
    for k in range(3):
        y, z = R.pt(0.0965 + k * 0.0022, 0.0241)
        lg.append(((0.0090, 0.0010, 0.0008), (0, y, z), R.rot()))
    mbox(b, 'latch_ribs', lg, mat='metal', bevel=0.0002)


# ============================================================================ 6. aluminium
@part(id="grip_aluminium", name="Vector Billet Grip", slot="grip", fits=["ar_grip"],
      mods=dict(adsTime=-0.02, spread=-0.03, recoil=0.04),
      desc="Machined alloy skeleton frame with slim bolted side panels: rigid and light, but it passes every bit of recoil to the hand.")
def grip_aluminium(b):
    R = Rig(18.4)
    S = [(-0.006, 0.0213, -0.0215, 0.0240, 0.0040, 0.0040),
         (0.014, 0.0204, -0.0212, 0.0228, 0.0040, 0.0040),
         (0.030, 0.0186, -0.0214, 0.0224, 0.0040, 0.0040),
         (0.070, 0.0186, -0.0240, 0.0224, 0.0040, 0.0040),
         (0.094, 0.0202, -0.0262, 0.0230, 0.0040, 0.0040),
         (0.101, 0.0190, -0.0250, 0.0212, 0.0030, 0.0030)]
    body = R.loft(b, 'grip', S, mat='primary', interp=1)
    grip_top(b, body, mat='primary')
    # lightening: through window below the panels, pockets down the front strap
    y, z = R.pt(0.0840, -0.0030)
    b.cut(body, mslot(b, 'win', [(0.0270, 0.0110, 0.06, (0, y, z), R.rot())], segs=8))
    pk = []
    for s in (0.030, 0.041, 0.052, 0.063):
        y, z = R.pt(s, R.strap(S, s, True))
        pk.append(((0.0090, 0.0050, 0.0075), (0, y, z), R.rot()))
    b.cut(body, mbox(b, 'pockets', pk, bevel=0))
    R.grooves(b, body, S, 0.022, 0.070, 0.0060, width=0.0020, depth=0.0030, span=0.0120)
    # slim bolted side panels with angled slots
    for sx in (1, -1):
        pnl = R.panel(b, 'scale%d' % sx, 0.013, 0.071, -0.0170, 0.0125, 0.0050, sx * 0.0132, mat='metal',
                      round=0.0012, r=0.005)
        sl = []
        for s in (0.029, 0.042, 0.055):
            y, z = R.pt(s, -0.0025)
            sl.append((0.0170, 0.0042, 0.06, (0, y, z), (R.perp + 28, 0, 0)))
        b.cut(pnl, mslot(b, 'sl', sl, segs=6))
        if sx > 0:
            b.cut(body, mslot(b, 'sl_f', sl, segs=6))
        for i, (s, f) in enumerate(((0.0185, 0.0075), (0.0655, -0.0120))):
            y, z = R.pt(s, f)
            b.screw('scr%d_%d' % (sx, i), (sx * 0.0156, y, z), axis='X' if sx > 0 else '-X', r=0.0022,
                    height=0.0010, kind='torx', mat='bare')
    y, z = R.pt(0.0960, -0.0190)
    b.cyl('frame_pin', 0.0020, 0.0236, (0, y, z), axis='X', mat='bare', segs=12, bevel=0.0003)
