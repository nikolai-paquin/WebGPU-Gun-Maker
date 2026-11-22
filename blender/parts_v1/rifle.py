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


def xsec(b, name, pts_xz, y0, y1, mat='primary', bevel=0.0012, node=None):
    """Cross-section prism: polygon in the (x, z) plane extruded along +Y from y0 to y1."""
    return b.profile(name, [(-x, z) for (x, z) in pts_xz], width=y1 - y0,
                     loc=(0, (y0 + y1) / 2, 0), rot=(0, 0, 90), mat=mat, bevel=bevel, node=node)


def oct_pts(hw, top, bot, ct, cb):
    """Octagon-ish cross-section: half width, top z, bottom z, top chamfer, bottom chamfer."""
    return [(-hw + ct, top), (hw - ct, top), (hw, top - ct), (hw, bot + cb),
            (hw - cb, bot), (-hw + cb, bot), (-hw, bot + cb), (-hw, top - ct)]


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
    mbox(b, 'lips', [((0.0032, 0.040, 0.007), (0.0090, -0.006, -0.0035)),
                     ((0.0032, 0.040, 0.007), (-0.0090, -0.006, -0.0035)),
                     ((MAG_W, 0.006, 0.007), (0, -0.0275, -0.0035))], mat='secondary', bevel=0.0006)


def stick_mag(b, L, s0, R, ribs=True, window=False):
    c = MagCurve(s0, R)
    body = b.profile('body', c.band(0.006, L - 0.008, -MAG_HALF, MAG_HALF), MAG_W, mat='secondary', bevel=0.0015)
    mag_feedlips(b)
    w_sa, w_sb = 0.042, 0.122
    if window:
        b.cut(body, b.profile('wcut', c.band(w_sa, w_sb, -0.024, -0.004), 0.05))
        b.profile('window', c.band(w_sa, w_sb, -0.024, -0.004), MAG_W - 0.001, mat='window', bevel=0.0004)
        # window frame lip
        b.profile('wframe_t', c.band(w_sa - 0.003, w_sa, -0.026, -0.002), MAG_W + 0.0012, mat='secondary', bevel=0.0004)
        b.profile('wframe_b', c.band(w_sb, w_sb + 0.003, -0.026, -0.002), MAG_W + 0.0012, mat='secondary', bevel=0.0004)
    if ribs:
        s = 0.046
        k = 0
        while s < L - 0.026:
            if window and w_sa - 0.004 < s < w_sb + 0.002:
                b.profile('rib%d' % k, c.band(s, s + 0.0032, 0.0005, 0.025), MAG_W + 0.002, mat='secondary', bevel=0.0006)
            else:
                b.profile('rib%d' % k, c.band(s, s + 0.0032, -0.025, 0.025), MAG_W + 0.002, mat='secondary', bevel=0.0006)
            s += 0.0115
            k += 1
    # front and rear spines
    b.profile('spine_f', c.band(0.040, L - 0.010, MAG_HALF - 0.002, MAG_HALF + 0.0015), 0.012, mat='secondary', bevel=0.0006)
    b.profile('spine_r', c.band(0.040, L - 0.010, -MAG_HALF - 0.0012, -MAG_HALF + 0.002), 0.010, mat='secondary', bevel=0.0006)
    # baseplate with a pull tab at the front
    b.profile('base', c.band(L - 0.011, L + 0.002, -MAG_HALF - 0.003, MAG_HALF + 0.004), MAG_W + 0.004,
              mat='secondary', bevel=0.0018)
    b.profile('base_tab', c.band(L - 0.004, L + 0.004, MAG_HALF - 0.004, MAG_HALF + 0.007), MAG_W - 0.004,
              mat='secondary', bevel=0.0012)
    # catch notch hint (left side), visible below the magwell
    return c


# ============================================================================ receiver
@part(id="rifle_receiver", name="Kestrel MR-5 Receiver", slot="receiver",
      base=dict(damage=34, fireRate=720, recoil=1.2, spread=1.0, adsTime=0.27, mobility=1.0, range=70,
                velocity=880, loudness=1.0, modes=["auto", "semi"], caliber="5.56x45"),
      desc="Flat-top modular carbine upper on a forged-style lower. Rail top 30 mm over the bore.")
def rifle_receiver(b):
    # ---------------------------------------------------------------- upper
    upper = b.profile('upper', [(0, 0.0165), (-0.180, 0.0165), (-0.180, -0.012), (-0.004, -0.012), (0, -0.008)],
                      0.030, bevel=0.0015)
    b.cut(upper, b.box('port_cut', (0.016, 0.054, 0.016), (0.016, -0.078, 0.002)))       # ejection port (right)
    b.cut(upper, mbox(b, 'up_pockets',
                      [((0.0016, 0.036, 0.013), (sx * 0.015, -0.027, 0.0025)) for sx in (1, -1)] +
                      [((0.0016, 0.040, 0.010), (-0.015, -0.080, 0.003))] +
                      [((0.0016, 0.026, 0.009), (sx * 0.015, -0.164, 0.002)) for sx in (1, -1)]))
    b.box('upper_cap', (0.024, 0.180, 0.006), (0, -0.090, 0.0175), bevel=0.0012)
    b.rail('top_rail', 0.176, (0, -0.178, 0.0205))
    # upper front ring (barrel-nut seat) and side ledges
    b.box('upper_rib_r', (0.002, 0.040, 0.004), (0.0155, -0.130, 0.012), bevel=0.0006)
    b.mirror_x(b.objs[-1])
    # forward assist housing + plunger (right, behind the port)
    b.lathe('fa_house', [(0, 0.0052), (0.004, 0.0064), (0.030, 0.0064), (0.032, 0.0058)],
            loc=(0.0125, -0.110, 0.009), rot=(0, 0, 180), mat='primary', segs=20)
    b.lathe('fa_btn', [(0, 0.0072), (0.006, 0.0072), (0.007, 0.0060)],
            loc=(0.0125, -0.140, 0.009), rot=(0, 0, 180), mat='metal', segs=20)
    for i in range(4):
        b.box('fa_ser%d' % i, (0.0150, 0.0008, 0.0015), (0.0125, -0.1425 - i * 0.0014, 0.0160), mat='metal', bevel=0)
    # brass deflector: wedge behind the port
    b.profile('deflector', [(-0.104, 0.010), (-0.120, 0.012), (-0.120, -0.004), (-0.106, -0.004)], 0.010,
              loc=(0.016, 0, 0), mat='primary', bevel=0.0012)
    # dust cover (open, hanging), hinge rod
    b.cyl('dc_hinge', 0.0016, 0.058, (0.0156, -0.078, -0.0085), mat='bare', segs=10)
    b.box('dust_cover', (0.0016, 0.056, 0.017), (0.0188, -0.078, -0.0163), rot=(0, -22, 0), mat='primary', bevel=0.0005)
    b.box('dc_detent', (0.0012, 0.006, 0.004), (0.0205, -0.060, -0.019), rot=(0, -22, 0), mat='metal', bevel=0.0003)
    for i in range(5):
        b.box('dc_rib%d' % i, (0.0010, 0.0016, 0.012), (0.0198, -0.096 + i * 0.0035, -0.0165), rot=(0, -22, 0),
              mat='primary', bevel=0)
    # bolt carrier group, visible through the port (animated)
    b.box('carrier', (0.019, 0.090, 0.014), (0.0015, -0.107, 0.002), mat='bare', bevel=0.001, node='anim_bolt')
    b.cyl('bolt_head', 0.0062, 0.020, (0.005, -0.052, 0.002), mat='bare', segs=16, node='anim_bolt')
    b.cyl('cam_pin', 0.0026, 0.006, (0.011, -0.075, 0.003), axis='X', mat='metal', segs=12, node='anim_bolt')
    b.box('carrier_cut', (0.0015, 0.030, 0.004), (0.0110, -0.090, -0.002), mat='metal', bevel=0, node='anim_bolt')
    # charging handle (T-handle behind the rail, latch on the left)
    mbox(b, 'charging', [((0.012, 0.012, 0.006), (0, -0.185, 0.0225)),
                         ((0.044, 0.007, 0.0065), (0, -0.1915, 0.0225)),
                         ((0.010, 0.011, 0.0055), (-0.017, -0.1880, 0.0225))], mat='metal', bevel=0.0012)
    # ---------------------------------------------------------------- lower
    lower = b.profile('lower', [(-0.018, -0.012), (-0.180, -0.012), (-0.180, 0.017), (-0.197, 0.017), (-0.200, 0.013),
                                (-0.200, -0.021), (-0.212, -0.024), (-0.212, -0.030), (-0.100, -0.030), (-0.100, -0.046),
                                (-0.103, -0.051), (-0.030, -0.051), (-0.031, -0.046), (-0.032, -0.024), (-0.025, -0.020),
                                (-0.018, -0.018)], 0.028, bevel=0.0014)
    flare = b.profile('magwell', [(-0.031, -0.021), (-0.101, -0.021), (-0.101, -0.046), (-0.104, -0.0525),
                                  (-0.029, -0.0525), (-0.0295, -0.046)], 0.031, bevel=0.0014)
    b.cut(lower, b.box('mw_cut1', (0.0234, 0.062, 0.050), (0, -0.066, -0.0365)))
    b.cut(flare, b.box('mw_cut2', (0.0234, 0.062, 0.050), (0, -0.066, -0.0365)))
    b.cut(flare, mbox(b, 'mw_pockets', [((0.0016, 0.054, 0.017), (sx * 0.0155, -0.066, -0.0345)) for sx in (1, -1)]))
    b.cut(lower, mbox(b, 'fc_pockets', [((0.0016, 0.068, 0.013), (sx * 0.014, -0.142, -0.0205)) for sx in (1, -1)]))
    # magwell front serrations
    mbox(b, 'mw_ser', [((0.024, 0.0016, 0.0014), (0, -0.0288, -0.026 - i * 0.0032)) for i in range(7)],
         mat='primary', bevel=0)
    # trigger guard
    b.profile('guard', [(-0.099, -0.049), (-0.099, -0.058), (-0.138, -0.058), (-0.146, -0.0555), (-0.151, -0.048),
                        (-0.151, -0.0295), (-0.146, -0.0295), (-0.146, -0.046), (-0.1435, -0.051), (-0.1375, -0.054),
                        (-0.104, -0.054), (-0.104, -0.049)], 0.013, mat='primary', bevel=0.0012)
    # trigger
    b.profile('trigger', [(-0.115, -0.028), (-0.1165, -0.036), (-0.1185, -0.042), (-0.1180, -0.0465), (-0.1150, -0.0495),
                          (-0.1185, -0.0505), (-0.1220, -0.0470), (-0.1230, -0.0410), (-0.1220, -0.0350),
                          (-0.1210, -0.028)], 0.0060, mat='metal', bevel=0.0008)
    # pins (front pivot, trigger, hammer, rear takedown) — heads proud on both sides
    mcyl(b, 'pins', [(0.0032, 0.0296, (0, -0.025, -0.0160)), (0.0024, 0.0292, (0, -0.116, -0.0220)),
                     (0.0024, 0.0292, (0, -0.134, -0.0190)), (0.0032, 0.0296, (0, -0.172, -0.0160))],
         mat='bare', segs=14)
    mcyl(b, 'pin_rims', [(0.0040, 0.0290, (0, -0.025, -0.0160)), (0.0040, 0.0290, (0, -0.172, -0.0160))],
         mat='metal', segs=14)
    # selector (ambi), with accent index marks on the left
    mcyl(b, 'sel_boss', [(0.0048, 0.0310, (0, -0.152, -0.0200))], mat='metal', segs=16)
    b.box('sel_lever_l', (0.0028, 0.018, 0.0045), (-0.0168, -0.145, -0.0185), rot=(-14, 0, 0), mat='metal', bevel=0.0008)
    b.box('sel_lever_r', (0.0028, 0.010, 0.0040), (0.0168, -0.157, -0.0200), rot=(10, 0, 0), mat='metal', bevel=0.0008)
    mcyl(b, 'sel_marks', [(0.0011, 0.0008, (-0.0142, -0.1405, -0.0135)), (0.0011, 0.0008, (-0.0142, -0.1390, -0.0230))],
         mat='accent', segs=8)
    # magazine release (right) with fence
    b.cyl('mag_rel', 0.0047, 0.0050, (0.0158, -0.1050, -0.0240), axis='X', mat='metal', segs=18)
    b.box('mr_fence_t', (0.0030, 0.016, 0.0030), (0.0150, -0.1050, -0.0170), mat='primary', bevel=0.0007)
    b.box('mr_fence_b', (0.0030, 0.010, 0.0025), (0.0150, -0.1080, -0.0305), mat='primary', bevel=0.0007)
    # bolt catch (left)
    b.box('bc_boss', (0.0030, 0.012, 0.010), (-0.0150, -0.0920, -0.0170), mat='primary', bevel=0.0008)
    b.box('bolt_catch', (0.0030, 0.010, 0.0085), (-0.0172, -0.0905, -0.0185), rot=(-8, 0, 0), mat='metal', bevel=0.0008)
    for i in range(3):
        b.box('bc_ser%d' % i, (0.0012, 0.0080, 0.0008), (-0.0189, -0.0905, -0.0160 - i * 0.0022), mat='metal', bevel=0)
    # rear QD sling socket on the tower (left) + takedown detent
    b.cyl('qd_l', 0.0060, 0.0040, (-0.0150, -0.191, 0.000), axis='X', mat='metal', segs=16)
    b.cyl('qd_l_in', 0.0030, 0.0042, (-0.0152, -0.191, 0.000), axis='X', mat='secondary', segs=12)
    # seam panel break line on the upper (raised lip at the bottom edge)
    b.box('upper_lip', (0.0312, 0.150, 0.002), (0, -0.105, -0.0110), bevel=0.0005)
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
    gb_r = 0.0160 if heavy else 0.0152
    pts = [(0, 0.0150), (0.020, 0.0150), (0.0205, 0.0128), (0.045, 0.0128), (0.060, r_body),
           (gas_y + 0.026, r_body), (gas_y + 0.030, r_front)]
    if heavy:
        pts += [(L - 0.040, r_front), (L - 0.022, 0.0105), (L - 0.015, 0.0105)]
    else:
        pts += [(L - 0.015, r_front)]
    pts += [(L - 0.0145, 0.0090), (L - 0.0005, 0.0090), (L, 0.0086)]
    bar = b.lathe('barrel', pts, mat='metal', segs=28)
    cutters = [((0.006, 0.006, 0.006), (0, 0.003, 0.0150))]     # barrel-nut wrench notch (top)
    if heavy:
        for (y0, y1) in ((0.070, gas_y - 0.010), (gas_y + 0.040, L - 0.048)):
            for k in range(6):
                ph = k * 60 + 30
                rc = r_body + 0.0004
                cutters.append(((0.0034, y1 - y0, 0.004),
                                (rc * math.sin(math.radians(ph)), (y0 + y1) / 2, rc * math.cos(math.radians(ph))),
                                (0, ph, 0)))
    b.cut(bar, mbox(b, 'bar_cut', cutters))
    b.cut(bar, b.cyl('bore', 0.0029, 0.03, (0, L - 0.010, 0)))
    # wrench flats / ribs on the barrel nut
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        b.box('nut_tooth%d' % k, (0.004, 0.006, 0.0024), (0.0152 * math.sin(a), 0.010, 0.0152 * math.cos(a)),
              rot=(0, k * 45 + 22.5, 0), mat='metal', bevel=0.0003)
    # gas block + set screws + gas tube
    b.lathe('gas_block', [(0, gb_r - 0.0012), (0.0015, gb_r), (0.020, gb_r), (0.022, gb_r - 0.0015)],
            loc=(0, gas_y, 0), mat='metal', segs=24)
    mbox(b, 'gb_flat', [((0.018, 0.022, 0.004), (0, gas_y + 0.011, -gb_r + 0.0012))], mat='metal', bevel=0.0004)
    b.cyl('gb_screw1', 0.0022, 0.003, (0, gas_y + 0.006, -gb_r - 0.0004), axis='Z', mat='bare', segs=10)
    b.cyl('gb_screw2', 0.0022, 0.003, (0, gas_y + 0.016, -gb_r - 0.0004), axis='Z', mat='bare', segs=10)
    b.cyl('gb_pin', 0.0012, 2 * gb_r - 0.004, (0, gas_y + 0.004, 0.0105), axis='X', mat='bare', segs=8)
    b.cyl('gas_tube', 0.0024, gas_y + 0.002, (0, gas_y / 2 + 0.003, 0.0125), mat='bare', segs=12)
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
    body = xsec(b, 'hg', oct_pts(HW, TOP, BOT, 0.0075, 0.0080), 0.0005, L, bevel=0.0012)
    b.cut(body, b.cyl('hg_bore', 0.0185, L + 0.02, (0, L / 2, 0)))
    slots = []
    ys = []
    y = 0.045
    while y + 0.016 < L - 0.012:
        ys.append(y)
        y += 0.040
    for yc in ys:
        slots += [((0.016, 0.032, 0.0070), (HW, yc, -0.0015)),
                  ((0.016, 0.032, 0.0070), (-HW, yc, -0.0015)),
                  ((0.0070, 0.032, 0.016), (0, yc, BOT))]
        if yc + 0.040 + 0.016 < L - 0.012:
            for sx in (1, -1):
                slots.append(((0.0045, 0.014, 0.012), (sx * 0.0180, yc + 0.020, -0.0200), (0, sx * 135, 0)))
                slots.append(((0.0040, 0.012, 0.012), (sx * 0.0180, yc + 0.020, 0.0167), (0, sx * 45, 0)))
    b.cut(body, mbox(b, 'hg_slots', slots))
    b.rail('hg_rail', L - 0.004, (0, 0.002, TOP))
    # clamp cross-bolts at the rear, QD cups, front lip ring
    mcyl(b, 'hg_bolts', [(0.0022, 2 * HW + 0.002, (0, 0.010, -0.0170)), (0.0022, 2 * HW + 0.002, (0, 0.024, -0.0170))],
         mat='bare', segs=10)
    mcyl(b, 'hg_qd', [(0.0062, 2 * HW + 0.003, (0, 0.017, 0.0040))], mat='metal', segs=16)
    mcyl(b, 'hg_qd_in', [(0.0030, 2 * HW + 0.0034, (0, 0.017, 0.0040))], mat='secondary', segs=10)
    xsec(b, 'hg_front', oct_pts(HW + 0.0008, TOP + 0.0004, BOT - 0.0008, 0.0080, 0.0085), L - 0.006, L, mat='primary',
         bevel=0.0015)
    b.cut(b.objs[-1], b.cyl('hg_fbore', 0.0170, 0.03, (0, L, 0)))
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
    body = xsec(b, 'hg', oct_pts(HW, TOP, BOT, 0.0060, 0.0060), 0.0005, L, bevel=0.0010)
    b.cut(body, b.cyl('hg_bore', 0.0168, L + 0.02, (0, L / 2, 0)))
    vents = []
    y = 0.030
    while y < L - 0.025:
        for sx in (1, -1):
            vents.append(((0.0040, 0.016, 0.012), (sx * 0.0170, y, -0.0170), (0, sx * 135, 0)))
            vents.append(((0.0040, 0.016, 0.012), (sx * 0.0170, y, 0.0175), (0, sx * 45, 0)))
        y += 0.026
    b.cut(body, mbox(b, 'hg_vents', vents))
    ln = L - 0.006
    b.rail('rail_t', ln, (0, 0.003, TOP))
    lite_rail(b, 'rail_b', ln, (0, 0.003, BOT), rot=(0, 180, 0))
    lite_rail(b, 'rail_r', ln, (HW, 0.003, 0.0), rot=(0, 90, 0))
    lite_rail(b, 'rail_l', ln, (-HW, 0.003, 0.0), rot=(0, -90, 0))
    # end caps front and rear
    for nm, y0, y1 in (('cap_r', 0.0005, 0.010), ('cap_f', L - 0.010, L)):
        xsec(b, nm, oct_pts(HW + 0.0015, TOP + 0.0006, BOT - 0.0015, 0.0075, 0.0075), y0, y1, mat='metal', bevel=0.0015)
        b.cut(b.objs[-1], b.cyl(nm + '_bore', 0.0160, 0.03, (0, (y0 + y1) / 2, 0)))
    mcyl(b, 'hg_bolts', [(0.0022, 2 * HW + 0.006, (0, 0.006, -0.0120))], mat='bare', segs=10)
    mid = round(L / 2, 4)
    rt = 0.0095
    b.socket('rail_bottom', (0, mid, BOT - rt), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW - rt, mid, 0), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW + rt, mid, 0), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('optic_front', (0, round(L - 0.060, 4), TOP + rt), slot='optic', tags=['pic'])


# ============================================================================ stocks
def buffer_tube(b, length, holes=True):
    b.cyl('tube', 0.0148, length, (0, -length / 2 - 0.002, 0), mat='metal', segs=32)
    b.cyl('endplate', 0.0200, 0.0030, (0, -0.0015, 0), mat='metal', segs=32)
    b.box('ep_qd', (0.008, 0.010, 0.012), (-0.019, -0.005, -0.003), mat='metal', bevel=0.0012)
    b.cyl('ep_qd_in', 0.0032, 0.0084, (-0.019, -0.005, -0.003), axis='X', mat='secondary', segs=10)
    nut = b.cyl('castle', 0.0174, 0.0080, (0, -0.0070, 0), mat='metal', segs=32)
    notch = []
    for k in range(6):
        ph = k * 60 + 30
        notch.append(((0.0040, 0.0040, 0.0060),
                      (0.0174 * math.sin(math.radians(ph)), -0.0110, 0.0174 * math.cos(math.radians(ph))), (0, ph, 0)))
    b.cut(nut, mbox(b, 'nut_notch', notch))
    rib = b.box('tube_rib', (0.0075, length - 0.028, 0.0040), (0, -0.014 - (length - 0.028) / 2, -0.0150),
                mat='metal', bevel=0.0006)
    if holes:
        hs = []
        y = -0.030
        while y > -length + 0.012:
            hs.append(((0.0032, 0.0040, 0.006), (0, y, -0.0172)))
            y -= 0.016
        b.cut(rib, mbox(b, 'rib_holes', hs))


@part(id="rifle_stock_collapsible", name="Six-Position Carbine Stock", slot="stock", fits=["rifle"], mods={},
      desc="Collapsible polymer stock on a carbine buffer tube. Shown two clicks out.")
def rifle_stock_collapsible(b):
    buffer_tube(b, 0.180)
    b.lathe('housing', [(0, 0.0175), (0.004, 0.0195), (0.116, 0.0195), (0.120, 0.0180)],
            loc=(0, -0.205, 0), mat='secondary', segs=28)
    body = b.profile('stock', [(-0.092, 0.006), (-0.205, 0.0215), (-0.222, 0.0255), (-0.222, -0.098), (-0.211, -0.102),
                               (-0.192, -0.090), (-0.150, -0.054), (-0.118, -0.031), (-0.094, -0.017)], 0.034,
                     mat='secondary', bevel=0.0030)
    b.cut(body, b.profile('stock_win', [(-0.140, -0.031), (-0.199, -0.031), (-0.199, -0.071)], 0.05))
    b.profile('pad', [(-0.221, 0.0285), (-0.236, 0.0300), (-0.237, -0.100), (-0.224, -0.106), (-0.221, -0.100)],
              0.038, mat='rubber', bevel=0.0030)
    for i in range(6):
        b.box('pad_ser%d' % i, (0.039, 0.0016, 0.0020), (0, -0.2305, -0.004 - i * 0.012), mat='rubber', bevel=0)
    # adjustment lever and its guard
    b.box('adj_lever', (0.010, 0.026, 0.0045), (0, -0.104, -0.0215), rot=(-6, 0, 0), mat='secondary', bevel=0.0015)
    b.box('adj_pin', (0.0040, 0.006, 0.006), (0, -0.095, -0.0175), mat='metal', bevel=0.0008)
    # QD sling cups and a slot
    mcyl(b, 'stock_qd', [(0.0062, 0.0360, (0, -0.208, 0.008))], mat='metal', segs=16)
    mcyl(b, 'stock_qd_in', [(0.0030, 0.0364, (0, -0.208, 0.008))], mat='secondary', segs=10)


@part(id="rifle_stock_precision", name="Fixed Precision Stock", slot="stock", fits=["rifle"],
      mods=dict(recoil=-0.15, spread=-0.10, adsTime=0.08, mobility=-0.06),
      desc="Fixed rifle-length stock with an adjustable cheek riser and rear bag hook.")
def rifle_stock_precision(b):
    buffer_tube(b, 0.060, holes=False)
    b.lathe('sleeve', [(0, 0.0185), (0.003, 0.0205), (0.060, 0.0205)], loc=(0, -0.072, 0), rot=(0, 0, 0),
            mat='secondary', segs=28)
    body = b.profile('stock', [(-0.014, 0.0180), (-0.240, 0.0180), (-0.248, 0.0420), (-0.262, 0.0460), (-0.262, -0.112),
                               (-0.242, -0.114), (-0.226, -0.097), (-0.204, -0.074), (-0.190, -0.078), (-0.178, -0.068),
                               (-0.150, -0.044), (-0.090, -0.031), (-0.040, -0.023), (-0.014, -0.0185)], 0.040,
                     mat='secondary', bevel=0.0030)
    b.cut(body, b.profile('stock_win', [(-0.150, -0.020), (-0.218, -0.020), (-0.218, -0.064), (-0.196, -0.060)], 0.06))
    # cheek riser on two posts
    b.profile('riser', [(-0.082, 0.0255), (-0.226, 0.0255), (-0.232, 0.0360), (-0.222, 0.0440), (-0.098, 0.0430),
                        (-0.082, 0.0360)], 0.036, mat='secondary', bevel=0.0035)
    for py in (-0.110, -0.195):
        b.cyl('post%d' % int(-py * 1000), 0.0035, 0.010, (0, py, 0.0215), axis='Z', mat='bare', segs=14)
    b.cyl('riser_knob', 0.0060, 0.0480, (0, -0.152, 0.0080), axis='X', mat='metal', segs=20)
    for i in range(8):
        a = math.radians(i * 45)
        b.box('knurl%d' % i, (0.0490, 0.0012, 0.0012), (0, -0.152 + 0.0062 * math.sin(a), 0.0080 + 0.0062 * math.cos(a)),
              rot=(i * 45, 0, 0), mat='metal', bevel=0)
    # buttpad + spacers
    b.profile('spacer', [(-0.261, 0.046), (-0.267, 0.046), (-0.267, -0.112), (-0.261, -0.112)], 0.039, mat='metal',
              bevel=0.0012)
    b.profile('pad', [(-0.266, 0.0470), (-0.282, 0.0480), (-0.283, -0.110), (-0.270, -0.116), (-0.266, -0.112)],
              0.042, mat='rubber', bevel=0.0035)
    # bottom bag-rider rail and QD
    mcyl(b, 'stock_qd', [(0.0062, 0.0420, (0, -0.245, 0.020))], mat='metal', segs=16)
    mcyl(b, 'stock_qd_in', [(0.0030, 0.0424, (0, -0.245, 0.020))], mat='secondary', segs=10)


@part(id="rifle_stock_pdw", name="Twin-Rod PDW Stock", slot="stock", fits=["rifle"],
      mods=dict(adsTime=-0.08, mobility=0.06, recoil=0.10, spread=0.05),
      desc="Minimal twin-rod stock over a compact buffer housing.")
def rifle_stock_pdw(b):
    b.cyl('endplate', 0.0200, 0.0030, (0, -0.0015, 0), mat='metal', segs=32)
    house = b.profile('house', [(-0.003, 0.016), (-0.050, 0.016), (-0.056, 0.010), (-0.056, -0.018), (-0.044, -0.022),
                                (-0.003, -0.022)], 0.040, mat='metal', bevel=0.0025)
    b.cut(house, mbox(b, 'house_cut', [((0.050, 0.030, 0.006), (0, -0.026, -0.006))]))
    b.box('lock_btn', (0.012, 0.010, 0.004), (0, -0.030, -0.0235), mat='bare', bevel=0.0012)
    for sx in (1, -1):
        b.cyl('rod%d' % sx, 0.0045, 0.140, (sx * 0.0145, -0.120, -0.002), mat='bare', segs=16)
    b.profile('butt', [(-0.180, 0.022), (-0.192, 0.024), (-0.192, -0.070), (-0.182, -0.074), (-0.180, -0.015),
                       (-0.186, -0.004)], 0.044, mat='secondary', bevel=0.0025)
    b.box('butt_block', (0.040, 0.016, 0.018), (0, -0.182, -0.002), mat='secondary', bevel=0.0025)
    b.profile('pad', [(-0.191, 0.025), (-0.200, 0.026), (-0.200, -0.071), (-0.191, -0.074)], 0.046, mat='rubber',
              bevel=0.0025)
    b.cyl('sling_loop', 0.0045, 0.010, (0, -0.186, -0.060), axis='X', mat='metal', segs=12)


@part(id="rifle_stock_tube", name="Bare Buffer Tube", slot="stock", fits=["rifle"],
      mods=dict(adsTime=-0.12, mobility=0.10, recoil=0.25, spread=0.25),
      desc="Stockless build: carbine buffer tube with a rubber end cap.")
def rifle_stock_tube(b):
    buffer_tube(b, 0.180)
    b.lathe('cap', [(0, 0.0150), (0.002, 0.0162), (0.012, 0.0162), (0.016, 0.0130), (0.017, 0.0080)],
            loc=(0, -0.180, 0), rot=(0, 0, 180), mat='rubber', segs=28)
    for i in range(3):
        b.tube('cap_ring%d' % i, 0.0165, 0.0158, 0.0014, (0, -0.1855 - i * 0.003, 0), mat='rubber', segs=28)


# ============================================================================ grips (ar_grip)
RAKE = 18.4  # degrees


def y_front(z):
    return math.tan(math.radians(RAKE)) * z          # front line through the origin


def grip_back_pts():
    return [(-0.045, 0.000), (-0.0495, -0.0035), (-0.0500, -0.0095), (-0.0470, -0.0150), (-0.0565, -0.0500),
            (-0.0680, -0.0880), (-0.0672, -0.0930)]


@part(id="grip_std", name="Standard Grip", slot="grip", fits=["ar_grip"], mods={},
      desc="Classic polymer pistol grip with a single finger rest.")
def grip_std(b):
    pts = [(0.0, 0.0)] + grip_back_pts() + [(-0.0625, -0.0965), (-0.0365, -0.0965), (-0.0315, -0.0935),
                                            (-0.0270, -0.0800), (-0.0255, -0.0680), (-0.0190, -0.0580),
                                            (-0.0135, -0.0500), (-0.0135, -0.0440), (-0.0145, -0.0350),
                                            (-0.0095, -0.0220), (-0.0040, -0.0100), (-0.0008, -0.0035)]
    b.profile('grip', pts, 0.030, mat='secondary', bevel=0.0035)
    # side stipple panels
    panel = [(-0.018, -0.021), (-0.040, -0.023), (-0.056, -0.074), (-0.033, -0.078)]
    b.profile('panel', panel, 0.0312, mat='secondary', bevel=0.0010)
    # backstrap serrations
    ser = []
    for i in range(9):
        z = -0.024 - i * 0.0068
        yb = -0.0470 + (z + 0.015) * (0.0210 / 0.073)
        ser.append(((0.020, 0.0030, 0.0016), (0, yb - 0.0002, z), (-RAKE, 0, 0)))
    mbox(b, 'back_ser', ser, mat='secondary', bevel=0)
    # bottom plug with screw
    b.profile('plug', [(-0.0380, -0.0955), (-0.0610, -0.0955), (-0.0615, -0.0990), (-0.0375, -0.0990)], 0.024,
              mat='secondary', bevel=0.0012)
    b.cyl('screw', 0.0030, 0.0012, (0, -0.0495, -0.0995), axis='Z', mat='metal', segs=12)


@part(id="grip_ergo", name="Ergo Grip", slot="grip", fits=["ar_grip"], mods=dict(recoil=-0.04, adsTime=0.02),
      desc="Palm-swell grip with finger grooves and rubber side inserts.")
def grip_ergo(b):
    front = []
    for k in range(23):
        z = -0.090 + k * 0.0030
        y = y_front(z) - 0.0030 + 0.0026 * math.cos(2 * math.pi * (z + 0.078) / 0.020)
        if z > -0.026:
            y = y_front(z) - 0.0010
        front.append((y, z))
    back = [(-0.045, 0.000), (-0.0510, -0.0030), (-0.0520, -0.0095), (-0.0490, -0.0160), (-0.0580, -0.0380),
            (-0.0640, -0.0560), (-0.0705, -0.0800), (-0.0730, -0.0920), (-0.0715, -0.0975)]
    bottom = [(-0.0640, -0.1000), (-0.0370, -0.1000), (-0.0325, -0.0960)]
    pts = [(0.0, 0.0)] + back + bottom + front + [(-0.0045, -0.0110), (-0.0008, -0.0035)]
    b.profile('grip', pts, 0.030, mat='secondary', bevel=0.0035)
    # palm swell (rear half bulges out to 36 mm)
    b.profile('swell', [(-0.026, -0.024), (-0.050, -0.020), (-0.060, -0.046), (-0.067, -0.078), (-0.040, -0.084),
                        (-0.030, -0.060)], 0.0355, mat='secondary', bevel=0.0050)
    b.profile('insert', [(-0.032, -0.032), (-0.049, -0.030), (-0.057, -0.050), (-0.061, -0.072), (-0.043, -0.075),
                         (-0.035, -0.056)], 0.0362, mat='rubber', bevel=0.0012)
    for i in range(5):
        z = -0.036 - i * 0.0085
        b.box('ins_rib%d' % i, (0.0368, 0.016, 0.0014), (0, -0.046 + (z + 0.036) * 0.3, z), rot=(-RAKE, 0, 0),
              mat='rubber', bevel=0)
    # front strap rubber
    b.profile('front_ins', [(y - 0.0003, z) for (y, z) in front[3:18]] +
              [(y - 0.006, z) for (y, z) in reversed(front[3:18])], 0.020, mat='rubber', bevel=0.0010)
    # flared base
    b.profile('base', [(-0.0330, -0.0955), (-0.0730, -0.0955), (-0.0760, -0.1030), (-0.0300, -0.1030)], 0.032,
              mat='secondary', bevel=0.0018)


@part(id="grip_skeleton", name="Skeleton Grip", slot="grip", fits=["ar_grip"],
      mods=dict(adsTime=-0.03, recoil=0.03, mobility=0.01),
      desc="Lightened open-frame grip. Fast handling, a little less control.")
def grip_skeleton(b):
    pts = [(0.0, 0.0), (-0.045, 0.0), (-0.0490, -0.0040), (-0.0480, -0.0140), (-0.0600, -0.0500), (-0.0700, -0.0870),
           (-0.0690, -0.0930), (-0.0640, -0.0955), (-0.0370, -0.0955), (-0.0320, -0.0925), (-0.0290, -0.0870),
           (-0.0110, -0.0330), (-0.0040, -0.0100), (-0.0008, -0.0035)]
    g = b.profile('grip', pts, 0.026, mat='secondary', bevel=0.0028)
    # top pad: full 30 mm interface width
    b.profile('top_pad', [(0.0, 0.0), (-0.045, 0.0), (-0.0485, -0.0040), (-0.0475, -0.0080), (-0.0025, -0.0080)],
              0.030, mat='secondary', bevel=0.0015)
    t = math.tan(math.radians(RAKE))
    holes = []
    for zc, h in ((-0.026, 0.016), (-0.050, 0.018), (-0.075, 0.016)):
        yc = t * zc - 0.0245
        holes.append(((0.040, 0.0135, h), (0, yc, zc), (-RAKE, 0, 0)))
    b.cut(g, mbox(b, 'holes', holes))
    # backstrap ribs and a bottom cross-bar
    ribs = []
    for i in range(7):
        z = -0.020 - i * 0.010
        yb = -0.048 + (z + 0.014) * (0.022 / 0.073)
        ribs.append(((0.022, 0.0028, 0.0030), (0, yb - 0.0004, z), (-RAKE, 0, 0)))
    mbox(b, 'back_ribs', ribs, mat='secondary', bevel=0.0004)
    b.cyl('frame_pin', 0.0022, 0.0275, (0, -0.0470, -0.0870), axis='X', mat='bare', segs=10)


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
    b.profile('tower', c.band(0.006, 0.082, -MAG_HALF, MAG_HALF), MAG_W, mat='secondary', bevel=0.0015)
    mag_feedlips(b)
    b.profile('spine_f', c.band(0.040, 0.075, MAG_HALF - 0.002, MAG_HALF + 0.0015), 0.012, mat='secondary', bevel=0.0006)
    DY, DZ, R = -0.003, -0.114, 0.050
    b.cyl('hub', 0.044, 0.026, (0, DY, DZ), axis='X', mat='secondary', segs=32)
    for sx in (1, -1):
        b.cyl('drum%d' % sx, R, 0.032, (sx * 0.028, DY, DZ), axis='X', mat='secondary', segs=40, bevel=0.0025)
        b.cyl('cap%d' % sx, 0.044, 0.004, (sx * 0.0455, DY, DZ), axis='X', mat='secondary', segs=36, bevel=0.0012)
        b.cyl('knob%d' % sx, 0.010, 0.006, (sx * 0.0505, DY, DZ), axis='X', mat='metal', segs=20)
        b.box('wing%d' % sx, (0.005, 0.026, 0.006), (sx * 0.0548, DY, DZ), mat='metal', bevel=0.0015)
        for xr in (0.019, 0.037):
            b.tube('ring%d_%d' % (sx, int(xr * 1000)), R + 0.0011, R - 0.001, 0.0026, (sx * xr, DY, DZ), axis='X',
                   mat='secondary', segs=40)
        b.cyl('wind_dot%d' % sx, 0.0018, 0.001, (sx * 0.0475, DY + 0.030, DZ + 0.020), axis='X', mat='accent', segs=8)
    b.box('drum_foot', (0.050, 0.040, 0.008), (0, DY, DZ - R + 0.002), mat='secondary', bevel=0.0025)
    mag_rounds(b, c, 2)
