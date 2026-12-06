"""Anti-materiel platform (group `amr`): Verdun HM-12, a 12.7x99 recoil-operated semi-auto heavy rifle.

Receiver datum (origin = bore axis at the front face of the upper):
    upper       y [-0.400, 0]     z [-0.036, +0.038]   width 66 mm, top rail base z = 0.038, rail top z = 0.0475
    lower       y [-0.368, -0.028]  bottom flat z = -0.056 (grip flat y in [-0.330, -0.262])
    magwell     inner 42 x 154 mm, centred y = -0.120, mouth at z = -0.0715; feed lips (mag socket) z = -0.036
    grip        socket (0, -0.275, -0.056)  (ar_grip)
    stock       socket (0, -0.400, 0)
    optic       socket (0, -0.310, 0.0475)  -> 8x eyepiece lands at y ~ -0.48, eye at ~ -0.57
    handguard / barrel socket at the origin. Handguard top rail base level with the receiver rail (z = 0.038).
Barrels end in a threaded tenon; the `muzzle` socket (slot `muzzle_heavy`, tag `amr`) sits on the shoulder so the
heavy brakes thread over the tenon. All heavy muzzle devices have a rear bore of r = 14 mm.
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
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=ln)
        bmesh.ops.transform(bm, matrix=_xf(loc, (0, 90, 0)), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def mrad(b, name, holes, mat='metal', segs=12, node=None):
    """Many radial cylinders around the Y (bore) axis. holes = [(r, length, y, a_deg, dist), ...];
    a = angle around the bore (0 = +X, 90 = top), dist = distance of the cylinder centre from the axis."""
    bm = bmesh.new()
    for r, ln, y, a, dist in holes:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=ln)
        ar = math.radians(a)
        loc = (dist * math.cos(ar), y, dist * math.sin(ar))
        bmesh.ops.transform(bm, matrix=_xf(loc, (0, 90 - a, 0)), verts=res['verts'])
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def lite_rail(b, name, length, loc, rot=(0, 0, 0), mat='metal'):
    """Picatinny section with b.rail dimensions but unbevelled teeth (cheap, for quad rails)."""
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
    Each section: dict(z=, w= (X width), d= (Y depth), r=, ry=0 (y offset), x=0)."""
    secs = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('ry', 0.0), x=s.get('x', 0.0))
            for s in sections]
    return b.loft(name, secs, loc=(0, yc, 0), rot=(90, 0, 0), mat=mat, bevel=bevel, segs=segs, interp=interp)


# 12.7x99 cartridge, axis along +Y from the case head (0) to the bullet tip (0.138); 99 mm case, 13 mm bullet
CASE50 = [(0.0, 0.0099), (0.0010, 0.0102), (0.0030, 0.0102), (0.0036, 0.0086), (0.0062, 0.0086), (0.0070, 0.0101),
          (0.0760, 0.0094), (0.0800, 0.0090), (0.0870, 0.0074), (0.0985, 0.0072), (0.0990, 0.0068)]
BULLET50 = [(0.0960, 0.0065), (0.1130, 0.0065), (0.1240, 0.0052), (0.1320, 0.0031), (0.1368, 0.0012), (0.1380, 0.0003)]
RND50 = 0.138


def cartridge50(b, i, base, segs=14):
    node = 'round_%d' % i
    b.lathe('case%d' % i, CASE50, loc=base, mat='brass', segs=segs, node=node)
    b.lathe('bul%d' % i, BULLET50, loc=base, mat='copper', segs=segs, node=node)
    b.cyl('primer%d' % i, 0.0040, 0.0006, (base[0], base[1] - 0.0001, base[2]), mat='bare', segs=12, node=node)


RW = 0.066                 # receiver / shroud width
UZ0, UZ1 = -0.036, 0.038   # upper receiver bottom / top (rail base)
REAR = -0.400
MAG_Y, MAG_Z = -0.120, -0.036


# ============================================================================ receiver
@part(id="amr_receiver", name="Verdun HM-12 Receiver", slot="receiver",
      base=dict(damage=180, fireRate=90, recoil=5.0, spread=3.0, adsTime=0.5, mobility=0.7, range=600, velocity=900,
                loudness=1.6, modes=["semi"], caliber="12.7x99", **{"class": "amr"}, action="auto", adsSpread=0.01,
                feed="mag"),
      props=dict(platform="AMR", boltTravel=0.12),
      desc="Massive recoil-operated 12.7 mm semi-auto upper with a long top rail, offset carry handle and "
           "integrated front bipod lug.")
def amr_receiver(b):
    ZC, H = (UZ0 + UZ1) / 2, UZ1 - UZ0
    up = b.loft('upper', [
        dict(y=REAR, w=RW - 0.006, h=H - 0.006, z=ZC, rt=0.014, rb=0.005),
        dict(y=REAR + 0.005, w=RW, h=H, z=ZC, rt=0.013, rb=0.004),
        dict(y=-0.032, w=RW, h=H, z=ZC, rt=0.013, rb=0.004),
        dict(y=-0.028, w=RW + 0.005, h=H + 0.003, z=ZC - 0.0005, rt=0.014, rb=0.005),
        dict(y=-0.004, w=RW + 0.005, h=H + 0.003, z=ZC - 0.0005, rt=0.014, rb=0.005),
        dict(y=0.0, w=RW + 0.001, h=H, z=ZC, rt=0.013, rb=0.004)], bevel=0.0008, interp=1)
    HX = RW / 2
    # ---- big ejection port (right) with a machined surround
    b.cut(up, b.profile('port_sur', rrect(-0.222, -0.058, -0.022, 0.028, 0.007), 0.010, loc=(HX + 0.0035, 0, 0)))
    b.cut(up, b.profile('port_cut', rrect(-0.214, -0.065, -0.017, 0.023, 0.004), 0.040, loc=(0.024, 0, 0)))
    # ---- side panels, flutes and lightening pockets
    b.cut(up, b.profile('pk_l', rrect(-0.300, -0.060, -0.020, 0.020, 0.006), 0.010, loc=(-HX - 0.003, 0, 0)))
    b.cut(up, b.profile('pk_r', rrect(-0.388, -0.248, -0.018, 0.018, 0.006), 0.010, loc=(HX + 0.003, 0, 0)))
    b.cut(up, b.profile('pk_l2', rrect(-0.388, -0.318, -0.018, 0.018, 0.006), 0.010, loc=(-HX - 0.003, 0, 0)))
    b.cut(up, mslot(b, 'pk_r_sl', [(0.026, 0.0070, 0.010, (HX - 0.002, -0.268 - i * 0.030, 0.004), (90, 0, 0))
                                   for i in range(4)]))
    # slanted panel seams (layered-armour look)
    b.cut(up, mbox(b, 'seams', [((0.004, 0.0024, 0.090), (sx * HX, yy, 0.0), (-24, 0, 0))
                                for sx, yy in ((1, -0.040), (1, -0.236), (-1, -0.040), (-1, -0.310))], bevel=0))
    b.cut(up, mslot(b, 'pk_l_sl', [(0.034, 0.0050, 0.004, (-HX + 0.002, -0.110 - i * 0.042, 0.011)) for i in range(4)]))
    b.cut(up, mslot(b, 'belt', [(0.360, 0.0018, 0.0030, (sx * (HX - 0.0055), -0.212, 0.0310), (-35 * sx, 0, 0))
                                for sx in (1, -1)]))
    b.cut(up, mslot(b, 'lgroove', [(0.150, 0.0022, 0.0020, (-HX, -0.180, -0.026))]))
    b.rail('top_rail', 0.300, (0, -0.395, UZ1))
    # raised spine ribs along the lower edge of the upper, and the rear end cap
    for sx in (1, -1):
        b.loft('spine%d' % sx, [dict(y=-0.392, w=0.004, h=0.005, x=sx * (HX + 0.0008), z=-0.0285, r=0.0018),
                                dict(y=-0.036, w=0.004, h=0.005, x=sx * (HX + 0.0008), z=-0.0285, r=0.0018)],
               mat='primary', bevel=0.0, interp=0)
    b.loft('endcap', [dict(y=REAR - 0.0005, w=RW - 0.012, h=H - 0.012, z=ZC, rt=0.010, rb=0.004),
                      dict(y=REAR + 0.010, w=RW - 0.012, h=H - 0.012, z=ZC, rt=0.010, rb=0.004)], mat='metal',
           bevel=0.0006, interp=0)
    b.cyl('fire_dot', 0.0016, 0.0008, (-0.029 - 0.0011, -0.2845, -0.0510), axis='X', mat='accent', segs=12, bevel=0)
    # rail riser end blocks (pin the rail visually into the upper)
    for yy in (-0.392, -0.098):
        b.loft('rl_blk%d' % int(-yy * 1000), [dict(y=yy - 0.004, w=0.024, h=0.008, z=UZ1 + 0.001, r=0.002),
                                              dict(y=yy + 0.004, w=0.024, h=0.008, z=UZ1 + 0.001, r=0.002)],
               mat='metal', bevel=0.0005, interp=0)
    # front trunnion band: cross bolts with nuts
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for z in (0.017, -0.019):
            b.screw('tb%d_%d' % (sx, int(z * 1e4)), (sx * (HX + 0.0025), -0.016, z), axis=ax, r=0.0042, height=0.0018,
                    kind='hex')
    # rear takedown pins and recoil-spring guide caps (both sides)
    mcyl(b, 'rear_pins', [(0.0050, RW + 0.002, (0, -0.375, -0.020)), (0.0040, RW + 0.002, (0, -0.375, 0.016))],
         mat='bare', segs=16)
    mcyl(b, 'rear_pin_hd', [(0.0070, RW + 0.0008, (0, -0.375, -0.020))], mat='metal', segs=20)
    # ---- offset carry handle (left), clear of the scope objective
    b.loft('h_base', [dict(y=-0.093, w=0.040, h=0.008, z=UZ1 + 0.002, r=0.003),
                      dict(y=-0.004, w=0.040, h=0.008, z=UZ1 + 0.002, r=0.003)], mat='metal', bevel=0.0006, interp=0)
    for yc in (-0.080, -0.016):
        b.loft('h_post%d' % int(-yc * 1000), [
            dict(y=0.034, w=0.026, h=0.018, x=-0.012, r=0.004),
            dict(y=0.048, w=0.020, h=0.016, x=-0.024, r=0.005),
            dict(y=0.066, w=0.016, h=0.015, x=-0.038, r=0.006),
            dict(y=0.080, w=0.016, h=0.015, x=-0.043, r=0.006)], loc=(0, yc, 0), rot=(90, 0, 0), mat='primary',
            bevel=0.0, interp=2)
    b.loft('h_bar', [dict(y=-0.093, w=0.012, h=0.012, x=-0.043, z=0.0815, r=0.0058),
                     dict(y=-0.089, w=0.018, h=0.018, x=-0.043, z=0.0815, r=0.0085),
                     dict(y=-0.007, w=0.018, h=0.018, x=-0.043, z=0.0815, r=0.0085),
                     dict(y=-0.003, w=0.012, h=0.012, x=-0.043, z=0.0815, r=0.0058)], mat='primary', interp=1)
    sl = b.loft('h_sleeve', [dict(y=-0.071, w=0.0205, h=0.0205, x=-0.043, z=0.0815, r=0.0100),
                             dict(y=-0.025, w=0.0205, h=0.0205, x=-0.043, z=0.0815, r=0.0100)], mat='rubber', interp=0)
    b.cut(sl, mbox(b, 'h_sl_gr', [((0.03, 0.0016, 0.03), (-0.043, -0.066 + i * 0.0058, 0.0815)) for i in range(8)]))
    b.lathe('h_knob', [(0, 0.0075), (0.0010, 0.0085), (0.0070, 0.0085), (0.0080, 0.0070)], loc=(0.020, -0.048, UZ1 + 0.002),
            axis='X', mat='metal', segs=20)
    # ---- integrated front bipod lug under the trunnion
    lug = side(b, 'bp_lug', [(-0.030, -0.032), (-0.002, -0.032), (-0.002, -0.054, 0.004), (-0.010, -0.064, 0.006),
                             (-0.024, -0.064, 0.006), (-0.030, -0.054, 0.004)], 0.044, mat='primary', round=0.004)
    b.cut(lug, mslot(b, 'bp_lug_sl', [(0.016, 0.0060, 0.016, (0, -0.016, -0.060), (0, 90, 0))]))
    mcyl(b, 'bp_pin', [(0.0048, 0.050, (0, -0.016, -0.052))], mat='bare', segs=18)
    mcyl(b, 'bp_pin_hd', [(0.0068, 0.0470, (0, -0.016, -0.052))], mat='metal', segs=20)

    # ---- heavy bolt carrier seen through the port + big charging handle (animated)
    car = b.loft('carrier', [dict(y=-0.270, w=0.020, h=0.026, x=0.016, z=0.003, r=0.005),
                             dict(y=-0.085, w=0.020, h=0.026, x=0.016, z=0.003, r=0.005),
                             dict(y=-0.080, w=0.016, h=0.022, x=0.016, z=0.003, r=0.008)], mat='bare', bevel=0.0,
                 interp=0, node='anim_bolt')
    b.cut(car, mslot(b, 'car_cut', [(0.060, 0.0060, 0.006, (0.026, -0.160, -0.003)),
                                     (0.028, 0.0045, 0.006, (0.026, -0.118, 0.008))]))
    b.cut(car, mbox(b, 'car_gr', [((0.006, 0.0020, 0.030), (0.026, -0.205 + i * 0.0045, 0.003)) for i in range(6)]))
    b.cyl('bolt_head', 0.0105, 0.016, (0.012, -0.073, 0.003), mat='bare', segs=24, node='anim_bolt')
    for k in range(3):
        b.box('lug%d' % k, (0.004, 0.006, 0.006), (0.0215, -0.077, -0.006 + k * 0.009), mat='bare', bevel=0.0004,
              node='anim_bolt')
    b.box('extractor', (0.003, 0.020, 0.005), (0.0245, -0.0835, 0.0145), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('ch_stem', 0.0058, 0.036, (0.044, -0.090, 0.004), axis='X', mat='bare', segs=18, node='anim_bolt')
    knob = b.lathe('ch_knob', [(0.0, 0.0070), (0.0015, 0.0120), (0.0030, 0.0135), (0.0150, 0.0135), (0.0175, 0.0120),
                               (0.0190, 0.0080), (0.0195, 0.0001)], loc=(0.060, -0.090, 0.004), axis='X', mat='metal',
                   segs=28, node='anim_bolt')
    b.cut(knob, mrad_x(b, 'ch_kn', 0.0135, (0.0675, -0.090, 0.004), 18))

    # ================================================================ lower: trigger housing + magwell
    LW = 0.058
    lower = side(b, 'lower', [(-0.028, -0.030, 0.0), (-0.368, -0.030, 0.0), (-0.368, -0.042, 0.006),
                              (-0.352, -0.056, 0.008), (-0.200, -0.056, 0.0), (-0.200, -0.050, 0.0),
                              (-0.028, -0.050, 0.004)], LW, round=0.004, bevel=0.0008)
    mw = zloft(b, 'magwell', [dict(z=-0.0715, w=0.0600, d=0.1800, r=0.0070),
                              dict(z=-0.0665, w=0.0560, d=0.1740, r=0.0060),
                              dict(z=-0.0560, w=0.0530, d=0.1700, r=0.0050),
                              dict(z=-0.0320, w=0.0530, d=0.1700, r=0.0050)], yc=MAG_Y, bevel=0.0008)
    b.cut(lower, b.box('mw_cut1', (0.042, 0.154, 0.080), (0, MAG_Y, -0.070)))
    b.cut(mw, b.box('mw_cut2', (0.042, 0.154, 0.080), (0, MAG_Y, -0.070)))
    b.cut(mw, zloft(b, 'mw_funnel', [dict(z=-0.0800, w=0.0520, d=0.1720, r=0.005),
                                     dict(z=-0.0730, w=0.0490, d=0.1680, r=0.004),
                                     dict(z=-0.0640, w=0.0420, d=0.1540, r=0.001)], yc=MAG_Y, bevel=0, interp=1))
    for sx in (1, -1):
        b.cut(mw, b.profile('mw_pk%d' % sx, rrect(-0.190, -0.050, -0.062, -0.040, 0.004), 0.012,
                            loc=(sx * (0.0265 + 0.0045), 0, 0)))
    b.cut(mw, mbox(b, 'mw_ser', [((0.050, 0.0030, 0.0014), (0, -0.0355, -0.040 - i * 0.0040)) for i in range(6)]))
    # trigger guard (big, glove-friendly) and trigger
    side(b, 'guard', [(-0.199, -0.064, 0.002), (-0.199, -0.084, 0.004), (-0.246, -0.087, 0.012),
                      (-0.271, -0.076, 0.008), (-0.271, -0.054, 0.0), (-0.264, -0.054, 0.0),
                      (-0.264, -0.071, 0.004), (-0.246, -0.080, 0.007), (-0.207, -0.078, 0.003),
                      (-0.207, -0.064, 0.001)], 0.016, mat='primary', round=0.0035, bevel=0.0006)
    dy, dz = -0.116, -0.0275
    side(b, 'trigger', [(y + dy, z + dz) for (y, z) in
                        [(-0.1145, -0.0285), (-0.1165, -0.0360), (-0.1180, -0.0425), (-0.1172, -0.0470),
                         (-0.1150, -0.0495), (-0.1192, -0.0502), (-0.1222, -0.0470), (-0.1232, -0.0410),
                         (-0.1222, -0.0350), (-0.1212, -0.0285)]], 0.0065, r=0.0012, mat='metal', round=0.0014, n=2)
    # fire-control pins, selector, mag release, hold-open
    b.cut(lower, b.profile('fc_pk', rrect(-0.262, -0.214, -0.052, -0.036, 0.004), 0.010, loc=(LW / 2 + 0.003, 0, 0)))
    PINS = [(-0.034, -0.040, 0.0040, 0.0052), (-0.226, -0.044, 0.0030, 0.0046), (-0.248, -0.042, 0.0030, 0.0046),
            (-0.350, -0.040, 0.0040, 0.0054)]
    mcyl(b, 'pin_boss', [(rb, LW + 0.0010, (0, y, z)) for (y, z, rp, rb) in PINS], mat='primary', segs=18)
    mcyl(b, 'pins', [(rp, LW + 0.0024, (0, y, z)) for (y, z, rp, rb) in PINS], mat='bare', segs=14)
    mcyl(b, 'sel_boss', [(0.0060, LW + 0.0020, (0, -0.290, -0.043))], mat='metal', segs=20)
    for sx in (1, -1):
        side(b, 'sel%d' % sx, [(-0.292, -0.0385), (-0.274, -0.0400, 0.0022), (-0.2735, -0.0438, 0.0022), (-0.292, -0.0475)],
             0.0032, r=0.0014, x=sx * (LW / 2 + 0.0026), mat='metal', round=0.0010, n=2)
    b.tube('mr_fence', 0.0088, 0.0064, 0.0034, (LW / 2 - 0.0005, -0.216, -0.044), axis='X', mat='primary', segs=24)
    mr = b.cyl('mag_rel', 0.0058, 0.0050, (LW / 2 + 0.0003, -0.216, -0.044), axis='X', mat='metal', segs=20)
    b.cut(mr, mbox(b, 'mr_chk', [((0.0014, 0.014, 0.0008), (LW / 2 + 0.0028, -0.216, -0.044 + k * 0.0019))
                                 for k in range(-2, 3)]))
    side(b, 'mag_paddle', [(-0.2005, -0.0700), (-0.2005, -0.0790), (-0.2105, -0.0795, 0.002), (-0.2120, -0.0700)],
         0.020, r=0.0015, mat='metal', round=0.0030, n=2)
    bc = side(b, 'hold_open', [(-0.200, -0.036), (-0.178, -0.037), (-0.180, -0.050, 0.003), (-0.198, -0.049)],
              0.0030, r=0.0012, x=-(0.0265 + 0.0016), mat='metal', round=0.0009, n=2)
    b.cut(bc, mbox(b, 'bc_ser', [((0.0016, 0.016, 0.0008), (-0.0297, -0.190, -0.040 - i * 0.0025)) for i in range(4)]))
    # QD sockets: rear (left) and front lug
    b.cyl('qd_l', 0.0070, 0.0040, (-HX - 0.0005, -0.355, -0.002), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('qd_l_in', 0.0034, 0.0044, (-HX - 0.0010, -0.355, -0.002), axis='X', mat='secondary', segs=12)
    # markings
    b.text('t_model', 'VERDUN HM-12', 0.0050, (-HX + 0.0018, -0.130, -0.004), side='left')
    b.text('t_cal', 'CAL 12.7x99', 0.0032, (-HX + 0.0018, -0.130, -0.013), side='left')
    b.text('t_serial', 'VD-12-0391', 0.0028, (0.0265 + 0.0045 - 0.006 + 0.0002, -0.120, -0.051), side='right')
    b.text('t_safe', 'SAFE', 0.0024, (-LW / 2 - 0.0002, -0.300, -0.0335), side='left')
    b.text('t_fire', 'FIRE', 0.0024, (-LW / 2 - 0.0002, -0.300, -0.0510), side='left')
    b.text('t_warn', 'HEAVY RECOIL', 0.0026, (HX - 0.0018, -0.318, -0.0150), side='right')
    # ---------------------------------------------------------------- sockets / fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['amr'], default='amr_barrel_29_fluted')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['amr'], default='amr_hg_vented')
    b.socket('stock', (0, REAR, 0), slot='stock', tags=['amr'], default='amr_stock_fixed')
    b.socket('grip', (0, -0.275, -0.056), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['amr'], default='amr_mag_10')
    b.socket('optic', (0, -0.310, UZ1 + 0.0095), slot='optic', tags=['pic'], default='opt_scope_8x')
    b.fx('eject', (0.030, -0.140, 0.004))
    b.fx('sight', (0, -0.310, UZ1 + 0.0095))


def mrad_x(b, name, r, c, n, w=0.0012, depth=0.0016):
    """Knurl grooves (boxes) around an X-axis knob of radius r centred at c."""
    bx = []
    for i in range(n):
        a = 360.0 * i / n
        ar = math.radians(a)
        bx.append(((0.010, w, depth), (c[0], c[1] + r * math.cos(ar), c[2] + r * math.sin(ar)), (-a, 0, 0)))
    return mbox(b, name, bx, bevel=0)


# ============================================================================ barrels
TEN = 0.022   # threaded tenon length beyond the muzzle shoulder


def amr_barrel(b, L, kind, default):
    """kind: 'std' (tapered), 'fluted', 'heavy'. L = breech face to tenon tip."""
    S = L - TEN
    if kind == 'heavy':
        rb, rm = 0.0235, 0.0225
    elif kind == 'fluted':
        rb, rm = 0.0210, 0.0180
    else:
        rb, rm = 0.0205, 0.0172
    pts = [(0.0, 0.0215), (0.003, 0.0245), (0.046, 0.0245), (0.050, 0.0225), (0.056, rb)]
    if kind == 'fluted':
        pts += [(S - 0.070, rb), (S - 0.040, rm)]
    elif kind == 'heavy':
        pts += [(S - 0.020, rm)]
    else:
        pts += [(0.180, rb), (S - 0.020, rm)]
    pts += [(S - 0.003, rm), (S, rm - 0.0025), (S, 0.0140), (S + 0.0020, 0.0136)]
    y = S + 0.003
    while y < L - 0.003:
        pts += [(y, 0.0132), (y + 0.0008, 0.0138)]
        y += 0.0018
    pts += [(L - 0.0015, 0.0136), (L, 0.0122)]
    bar = b.lathe('barrel', pts, mat='metal', segs=36)
    if kind == 'fluted':
        fl = []
        y0, y1 = 0.090, S - 0.090
        for k in range(8):
            a = k * 45 + 22.5
            fl.append((y1 - y0, 0.0060, 0.0050, (rb * math.cos(math.radians(a)), (y0 + y1) / 2,
                                                 rb * math.sin(math.radians(a))), (0, -a, 0)))
        b.cut(bar, mslot(b, 'flutes', fl, segs=5))
    b.cut(bar, b.cyl('bore', 0.0068, 0.05, (0, L - 0.010, 0), segs=20))
    # barrel extension locking lugs / index ring at the breech
    ext = b.tube('ext_ring', 0.0252, 0.0200, 0.010, (0, 0.040, 0), mat='bare', segs=36)
    b.cut(ext, mbox(b, 'ext_notch', [((0.010, 0.012, 0.010), (0.0255 * math.cos(math.radians(a)), 0.040,
                                                                0.0255 * math.sin(math.radians(a))), (0, -a, 0))
                                     for a in range(0, 360, 60)]))
    if kind == 'heavy':
        # crown step + muzzle index flats
        b.tube('mz_ring', rm + 0.0008, rm - 0.002, 0.008, (0, S - 0.030, 0), mat='bare', segs=36)
    b.text('t_bar', '12.7x99  %s' % ('HVY' if kind == 'heavy' else ('FLT' if kind == 'fluted' else 'STD')), 0.0030,
           (rb - 0.0002, 0.075, 0.0), side='right')
    b.socket('muzzle', (0, S, 0), slot='muzzle_heavy', tags=['amr'], default=default)
    b.fx('muzzle', (0, L, 0))


@part(id="amr_barrel_20", name="20\" Assault Barrel", slot="barrel", fits=["amr"],
      mods=dict(range=-0.15, velocity=-0.07, recoil=0.08, loudness=0.10, mobility=0.08, adsTime=-0.08, spread=0.05),
      desc="Short 508 mm tapered barrel. Handier for urban use; louder and loses reach.")
def amr_barrel_20(b):
    amr_barrel(b, 0.470, 'std', 'amr_mz_multiport')


@part(id="amr_barrel_29_fluted", name="29\" Fluted Barrel", slot="barrel", fits=["amr"], mods={},
      desc="737 mm match barrel with eight deep flutes. The balanced default.")
def amr_barrel_29_fluted(b):
    amr_barrel(b, 0.680, 'fluted', 'amr_mz_arrow')


@part(id="amr_barrel_29_heavy", name="29\" Heavy Barrel", slot="barrel", fits=["amr"],
      mods=dict(spread=-0.12, range=0.10, velocity=0.02, recoil=-0.06, mobility=-0.08, adsTime=0.08),
      desc="737 mm bull-profile barrel. Holds zero under sustained fire, but very nose-heavy.")
def amr_barrel_29_heavy(b):
    amr_barrel(b, 0.680, 'heavy', 'amr_mz_arrow')


# ============================================================================ heavy muzzle devices
def heavy_collar(b, length=0.028, r=0.0250):
    col = b.lathe('collar', [(0.0, r - 0.002), (0.002, r), (length - 0.002, r), (length, r - 0.001)], mat='metal',
                  segs=36)
    for sx in (1, -1):
        b.cut(col, b.box('flat%d' % sx, (0.010, length * 0.7, 0.05), (sx * (r + 0.0015), length * 0.45, 0), bevel=0))
    return col


@part(id="amr_mz_arrow", name="Arrowhead Twin-Chamber Brake", slot="muzzle_heavy", fits=["amr"],
      mods=dict(recoil=-0.30, loudness=0.15, mobility=-0.02, spread=-0.02),
      props=dict(suppressed=False, flash=0.6),
      desc="Two big side chambers behind an arrowhead nose. Tames most of the recoil, brutal side blast.")
def amr_mz_arrow(b):
    heavy_collar(b)
    body = plate(b, 'body', [(0.020, -0.032, 0.004), (0.100, -0.042, 0.004), (0.110, -0.042, 0.002),
                             (0.145, -0.009, 0.003), (0.145, 0.009, 0.003), (0.110, 0.042, 0.002),
                             (0.100, 0.042, 0.004), (0.020, 0.032, 0.004)], 0.052, 0.0, r=0.003, mat='metal',
                 round=0.005)
    b.cut(body, side(b, 'ch1', rrect(0.032, 0.064, -0.0190, 0.0190, 0.007), 0.12))
    b.cut(body, side(b, 'ch2', rrect(0.075, 0.104, -0.0190, 0.0190, 0.007), 0.12))
    b.cut(body, b.cyl('bore', 0.0090, 0.20, (0, 0.08, 0), segs=24))
    b.cut(body, mslot(b, 'top_ports', [(0.018, 0.0060, 0.020, (0, y, 0.026), (0, 90, 0)) for y in (0.048, 0.0895)]))
    # chamfer the nose top and bottom so it reads as an arrowhead from the side too
    b.cut(body, b.box('nch_t', (0.12, 0.040, 0.030), (0, 0.142, 0.031), rot=(-34, 0, 0), bevel=0))
    b.cut(body, b.box('nch_b', (0.12, 0.040, 0.030), (0, 0.142, -0.031), rot=(34, 0, 0), bevel=0))
    for sx, ax in ((1, 'X'), (-1, '-X')):   # clamp screws on the collar flats
        b.screw('cl%d' % sx, (sx * 0.0215, 0.012, 0.0), axis=ax, r=0.0034, height=0.0012, kind='hex')
    b.text('t', 'HM-AB2', 0.0040, (0, 0.118, 0.0262), side='top')
    b.fx('muzzle', (0, 0.140, 0))


@part(id="amr_mz_multiport", name="Multi-Port Cylinder Brake", slot="muzzle_heavy", fits=["amr"],
      mods=dict(recoil=-0.22, loudness=0.10, spread=-0.04, mobility=-0.01),
      props=dict(suppressed=False, flash=0.45),
      desc="Cylindrical brake with 42 radial ports, top-biased to fight muzzle climb. No ground blast.")
def amr_mz_multiport(b):
    heavy_collar(b, 0.026, 0.0255)
    L = 0.128
    body = b.lathe('body', [(0.024, 0.0262), (0.027, 0.0275), (L - 0.010, 0.0275), (L - 0.004, 0.0255),
                            (L, 0.0220), (L, 0.0010)], mat='metal', segs=40)
    holes = []
    for i in range(6):
        y = 0.040 + i * 0.0145
        for a in (-15, 20, 55, 90, 125, 160, 195):
            holes.append((0.0048, 0.016, y, a + (8 if i % 2 else 0), 0.024))
    b.cut(body, mrad(b, 'ports', holes, segs=12))
    b.cut(body, b.cyl('bore', 0.0090, 0.30, (0, 0.06, 0), segs=24))
    b.tube('ring_r', 0.0285, 0.0260, 0.004, (0, 0.029, 0), mat='bare', segs=40)
    b.tube('ring_f', 0.0285, 0.0260, 0.004, (0, L - 0.014, 0), mat='bare', segs=40)
    b.text('t', 'MP42', 0.0030, (0.0255 + 0.0015 - 0.005 + 0.0002, 0.0115, 0), side='right')
    b.fx('muzzle', (0, L, 0))


@part(id="amr_mz_suppressor", name="Heavy Suppressor", slot="muzzle_heavy", fits=["amr"],
      mods=dict(recoil=-0.15, loudness=-0.55, velocity=0.02, mobility=-0.10, adsTime=0.07, spread=-0.03),
      props=dict(suppressed=True, flash=0.05),
      desc="310 mm, 70 mm-wide titanium can. Takes the crack off the .50, adds a lot of weight up front.")
def amr_mz_suppressor(b):
    heavy_collar(b, 0.030, 0.0265)
    L, R = 0.310, 0.0350
    can = b.lathe('can', [(0.028, 0.0280), (0.040, R), (L - 0.016, R), (L - 0.010, R - 0.0020), (L - 0.004, R - 0.004),
                          (L, R - 0.008), (L, 0.0010)], mat='primary', segs=48)
    fl = []
    for k in range(12):
        a = k * 30 + 15
        fl.append((0.200, 0.0060, 0.0040, (R * math.cos(math.radians(a)), 0.160, R * math.sin(math.radians(a))),
                   (0, -a, 0)))
    b.cut(can, mslot(b, 'flutes', fl, segs=5))
    b.cut(can, b.cyl('bore', 0.0085, 0.05, (0, L, 0), segs=24))
    # front cap: gas vents around the bore
    fc = b.lathe('fcap', [(L - 0.001, R - 0.0085), (L + 0.003, R - 0.0095), (L + 0.006, R - 0.012),
                          (L + 0.006, 0.0010)], mat='metal', segs=40)
    b.cut(fc, b.cyl('fc_bore', 0.0090, 0.03, (0, L, 0), segs=24))
    for k in range(6):
        a = math.radians(k * 60 + 30)
        b.cut(fc, b.cyl('fv%d' % k, 0.0030, 0.03, (0.0170 * math.cos(a), L, 0.0170 * math.sin(a)), segs=12))
    # rear mount: ratchet teeth ring and lock lever
    rk = b.tube('rlock', R + 0.0010, 0.024, 0.020, (0, 0.046, 0), mat='metal', segs=48)
    b.cut(rk, mbox(b, 'rk_t', [((0.004, 0.022, 0.0035), ((R + 0.0012) * math.cos(math.radians(a)), 0.046,
                                                         (R + 0.0012) * math.sin(math.radians(a))), (0, -a, 0))
                               for a in range(0, 360, 20)]))
    side(b, 'lever', [(0.030, 0.0335), (0.068, 0.0350), (0.072, 0.0400, 0.002), (0.034, 0.0405, 0.002)], 0.010,
         r=0.0015, mat='bare', round=0.0025, n=2)
    b.tube('band', R + 0.0008, R - 0.002, 0.010, (0, L - 0.040, 0), mat='metal', segs=48)
    b.text('t1', 'VERDUN', 0.0055, (R + 0.0002, 0.120, 0.0), side='right')
    b.text('t2', 'HM-S70  12.7', 0.0036, (R + 0.0002, 0.200, 0.0), side='right')
    b.fx('muzzle', (0, L + 0.006, 0))


# ============================================================================ handguards / shrouds
HHW, HTOP, HBOT = RW / 2, UZ1, -0.036
HZC, HH = (HTOP + HBOT) / 2, HTOP - HBOT
BORE_R = 0.0270


def shroud_shell(b, L, nose=True):
    main = dict(w=2 * HHW, h=HH, z=HZC, rt=0.012, rb=0.006)
    band = dict(w=2 * HHW + 0.004, h=HH + 0.003, z=HZC - 0.0005, rt=0.014, rb=0.0075)
    secs = [dict(band, y=0.0005), dict(band, y=0.030), dict(main, y=0.034)]
    if nose:
        secs += [dict(main, y=L - 0.020), dict(band, y=L - 0.016), dict(band, y=L - 0.004),
                 dict(main, y=L, w=2 * HHW - 0.004, h=HH - 0.004)]
    else:
        secs += [dict(main, y=L)]
    body = b.loft('hg', secs, bevel=0.0008, interp=1)
    b.cut(body, b.cyl('hg_bore', BORE_R, L + 0.02, (0, L / 2, 0), segs=40))
    # rear clamp screws and QD cup
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for yy in (0.009, 0.022):
            b.screw('hg_sc%d_%d' % (sx, int(yy * 1e4)), (sx * (HHW + 0.002), yy, -0.018), axis=ax, r=0.0030,
                    height=0.0014)
    b.cyl('hg_qd', 0.0070, 0.0040, (-HHW - 0.002, 0.016, 0.012), axis='X', mat='metal', segs=20, bevel=0.0005)
    b.cyl('hg_qd_in', 0.0034, 0.0044, (-HHW - 0.0025, 0.016, 0.012), axis='X', mat='secondary', segs=12)
    return body


def mlok_row(L, y0, y1, z=None, sides=True, bottom=True, step=0.042):
    ys = []
    y = y0
    while y + 0.016 <= y1:
        ys.append(y)
        y += step
    sl = []
    for yc in ys:
        if bottom:
            sl.append((0.032, 0.0075, 0.030, (0, yc, HBOT), (0, 90, 0)))
        if sides:
            for sx in (1, -1):
                sl.append((0.032, 0.0075, 0.030, (sx * HHW, yc, z)))
    return ys, sl


@part(id="amr_hg_vented", name="Vented Barrel Shroud", slot="handguard", fits=["amr"], mods={},
      desc="400 mm heat-vented steel shroud with a full top rail, M-LOK flanks and an integrated front bipod rail.")
def amr_hg_vented(b):
    L = 0.400
    body = shroud_shell(b, L)
    # two rows of staggered heat vents
    vents = []
    y = 0.066
    while y < L - 0.050:
        for sx in (1, -1):
            vents.append((0.044, 0.0160, 0.030, (sx * HHW, y, 0.0110)))
        y += 0.052
    b.cut(body, mslot(b, 'vents', vents, segs=8))
    ys, sl = mlok_row(L, 0.078, L - 0.090, z=-0.0190)
    b.cut(body, mslot(b, 'mlok', sl))
    # angled flank slots under the rail
    b.cut(body, mslot(b, 'flank', [(0.024, 0.0050, 0.012, (sx * (HHW - 0.0055), 0.066 + i * 0.052 + 0.026, 0.0310),
                                    (-38 * sx, 0, 0)) for i in range(6) for sx in (1, -1)]))
    b.rail('hg_rail', L - 0.004, (0, 0.002, HTOP))
    # integrated bipod picatinny under the nose
    b.loft('bp_pad', [dict(y=L - 0.070, w=0.030, h=0.006, z=HBOT - 0.001, r=0.002),
                      dict(y=L - 0.012, w=0.030, h=0.006, z=HBOT - 0.001, r=0.002)], mat='metal', bevel=0.0005,
           interp=0)
    b.rail('bp_rail', 0.054, (0, L - 0.068, HBOT - 0.003), rot=(0, 180, 0))
    # front bushing ring
    b.tube('bush', BORE_R + 0.0005, 0.0240, 0.010, (0, L - 0.006, 0), mat='bare', segs=40)
    b.text('t', 'HM-12', 0.0045, (HHW + 0.0002, 0.046, -0.0190), side='right')
    mid = round(ys[len(ys) // 2], 4)
    b.socket('rail_bottom', (0, mid, HBOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0), default='rail_long')
    b.socket('rail_left', (-HHW, mid, -0.0190), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HHW, mid, -0.0190), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('bipod', (0, round(L - 0.041, 4), HBOT - 0.003 - 0.0095), slot='accessory', tags=['bottom', 'pic'],
             rot=(0, 180, 0), default='acc_bipod', label='Bipod Rail')
    b.socket('optic_front', (0, round(L - 0.060, 4), HTOP + 0.0095), slot='optic', tags=['pic'])
    b.fx('hand_l', (0, 0.110, HBOT))


@part(id="amr_hg_skeleton", name="Skeleton Forend", slot="handguard", fits=["amr"],
      mods=dict(mobility=0.05, adsTime=-0.05, recoil=0.05, spread=0.03),
      desc="Short 250 mm truss forend. Saves a lot of weight; less to brace against.")
def amr_hg_skeleton(b):
    L = 0.250
    body = shroud_shell(b, L)
    # alternating triangular truss windows through both flanks
    for i in range(5):
        y0 = 0.042 + i * 0.038
        up = i % 2 == 0
        tri = [(y0, -0.016), (y0 + 0.034, -0.016), (y0 + 0.017, 0.020)] if up else \
              [(y0, 0.020), (y0 + 0.034, 0.020), (y0 + 0.017, -0.016)]
        b.cut(body, side(b, 'tw%d' % i, [(p[0], p[1], 0.005) for p in tri], 0.10, r=0.005))
    ys, sl = mlok_row(L, 0.062, L - 0.030, sides=False)
    b.cut(body, mslot(b, 'mlok', sl))
    b.rail('hg_rail', L - 0.004, (0, 0.002, HTOP))
    b.tube('bush', BORE_R + 0.0005, 0.0240, 0.010, (0, L - 0.006, 0), mat='bare', segs=40)
    mid = round(ys[len(ys) // 2], 4)
    b.socket('rail_bottom', (0, mid, HBOT), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HHW, 0.135, 0.002), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HHW, 0.135, 0.002), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, 0.100, HBOT))


@part(id="amr_hg_rail", name="Full Rail Shroud", slot="handguard", fits=["amr"],
      mods=dict(recoil=-0.05, spread=-0.05, mobility=-0.06, adsTime=0.05),
      desc="430 mm four-rail shroud. Rigid and heavy; Picatinny everywhere, bipod rail at the nose.")
def amr_hg_rail(b):
    L, HW, TOP, BOT = 0.430, 0.031, HTOP, -0.034
    ZC, H = (TOP + BOT) / 2, TOP - BOT
    main = dict(w=2 * HW, h=H, z=ZC, r=0.012)
    body = b.loft('hg', [dict(main, y=0.012), dict(main, y=L - 0.012)], bevel=0.0008, interp=0)
    b.cut(body, b.cyl('hg_bore', BORE_R, L + 0.02, (0, L / 2, 0), segs=40))
    vents = []
    y = 0.034
    while y < L - 0.030:
        for sx in (1, -1):
            vents.append((0.020, 0.0070, 0.014, (sx * 0.0255, y, -0.0235), (0, 90 - sx * 45, 0)))
            vents.append((0.020, 0.0070, 0.014, (sx * 0.0255, y, 0.0275), (0, -90 + sx * 45, 0)))
        y += 0.030
    b.cut(body, mslot(b, 'hg_vents', vents))
    ln = L - 0.030
    b.rail('rail_t', ln, (0, 0.015, TOP))
    lite_rail(b, 'rail_b', ln, (0, 0.015, BOT), rot=(0, 180, 0))
    lite_rail(b, 'rail_r', ln, (HW, 0.015, 0.002), rot=(0, 90, 0))
    lite_rail(b, 'rail_l', ln, (-HW, 0.015, 0.002), rot=(0, -90, 0))
    for nm, y0, y1 in (('cap_r', 0.0005, 0.0150), ('cap_f', L - 0.0150, L)):
        cap = b.loft(nm, [dict(y=y0, w=2 * HW + 0.002, h=H + 0.002, z=ZC, r=0.013),
                          dict(y=y0 + 0.002, w=2 * HW + 0.008, h=H + 0.008, z=ZC, r=0.015),
                          dict(y=y1 - 0.002, w=2 * HW + 0.008, h=H + 0.008, z=ZC, r=0.015),
                          dict(y=y1, w=2 * HW + 0.002, h=H + 0.002, z=ZC, r=0.013)], mat='metal', bevel=0.0005,
                     interp=1)
        b.cut(cap, b.cyl(nm + '_bore', BORE_R - 0.001, 0.04, (0, (y0 + y1) / 2, 0), segs=40))
        for sx, ax in ((1, 'X'), (-1, '-X')):
            b.screw(nm + '_sc%d' % sx, (sx * (HW + 0.004), (y0 + y1) / 2, -0.020), axis=ax, r=0.0030, height=0.0012)
    b.text('t', 'HM-12 QR', 0.0040, (0, 0.040, BOT - 0.0002), side='top')
    rt = 0.0095
    mid = round(L / 2, 4)
    b.socket('rail_bottom', (0, mid, BOT - rt), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW - rt, mid, 0.002), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW + rt, mid, 0.002), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.socket('bipod', (0, round(L - 0.050, 4), BOT - rt), slot='accessory', tags=['bottom', 'pic'], rot=(0, 180, 0),
             default='acc_bipod', label='Bipod Rail')
    b.socket('optic_front', (0, round(L - 0.070, 4), TOP + rt), slot='optic', tags=['pic'])
    b.fx('hand_l', (0, 0.110, BOT))


# ============================================================================ stocks
def stock_collar(b, w=0.060, h=0.070):
    """Receiver interface block at the stock's front face."""
    b.loft('collar', [dict(y=0.0, w=w, h=h, z=0.001, rt=0.012, rb=0.005),
                      dict(y=-0.012, w=w, h=h, z=0.001, rt=0.012, rb=0.005),
                      dict(y=-0.016, w=w - 0.004, h=h - 0.004, z=0.001, rt=0.011, rb=0.004)], mat='metal',
           bevel=0.0008, interp=0)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.screw('col_sc%d' % sx, (sx * w / 2, -0.006, -0.018), axis=ax, r=0.0034, height=0.0014)


def recoil_pad(b, y0, thick, ztop, zbot, width, grooves=True):
    pad = side(b, 'pad', [(y0, ztop), (y0 - thick * 0.85, ztop + 0.001, 0.008), (y0 - thick, ztop - 0.020, 0.010),
                          (y0 - thick, zbot + 0.020, 0.010), (y0 - thick * 0.85, zbot - 0.001, 0.008), (y0, zbot)],
               width, r=0.004, mat='rubber', round=min(0.010, width * 0.3))
    if grooves:
        n = int((ztop - zbot - 0.030) / 0.012)
        b.cut(pad, mbox(b, 'pad_gr', [((width + 0.01, 0.0034, 0.0022), (0, y0 - thick, ztop - 0.016 - i * 0.012))
                                      for i in range(n)]))
    return pad


@part(id="amr_stock_fixed", name="Fixed Stock with Monopod", slot="stock", fits=["amr"], mods={},
      desc="Heavy fixed stock: adjustable cheek riser, rear monopod and a 35 mm recoil-absorbing pad.")
def amr_stock_fixed(b):
    stock_collar(b)
    W = 0.054
    body = side(b, 'stock', [(-0.014, 0.034, 0.004), (-0.080, 0.038, 0.020), (-0.240, 0.046, 0.010),
                             (-0.252, 0.050, 0.004), (-0.252, -0.128, 0.004), (-0.232, -0.130, 0.010),
                             (-0.200, -0.110, 0.020), (-0.120, -0.070, 0.030), (-0.050, -0.040, 0.012),
                             (-0.014, -0.034, 0.004)], W, r=0.003, mat='secondary', round=0.012, n=4)
    b.cut(body, side(b, 'win', [(-0.085, -0.010, 0.010), (-0.205, 0.016, 0.010), (-0.205, -0.082, 0.010)], 0.08,
                     r=0.008))
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.230, -0.214, -0.100, 0.020, 0.005), 0.010,
                              loc=(sx * (W / 2 + 0.0035), 0, 0)))
    # adjustable cheek riser on two posts, knurled lock knob
    b.loft('riser', [dict(y=-0.236, w=0.034, h=0.014, z=0.063, r=0.005),
                     dict(y=-0.226, w=0.046, h=0.020, z=0.064, rt=0.009, rb=0.004),
                     dict(y=-0.120, w=0.046, h=0.019, z=0.0635, rt=0.009, rb=0.004),
                     dict(y=-0.090, w=0.032, h=0.010, z=0.060, r=0.004)], mat='secondary', bevel=0.0008)
    for py in (-0.130, -0.205):
        b.lathe('post%d' % int(-py * 1000), [(0, 0.0045), (0.016, 0.0045), (0.017, 0.0038)], loc=(0, py, 0.040),
                axis='Z', mat='bare', segs=16)
    b.lathe('knob', [(0, 0.0060), (0.0012, 0.0075), (0.0100, 0.0075), (0.0112, 0.0062), (0.0125, 0.0035)],
            loc=(W / 2 - 0.002, -0.168, 0.030), axis='X', mat='metal', segs=24)
    for sx in (1, -1):   # recessed panel along the upper strut
        b.cut(body, b.profile('pnu%d' % sx, fillet([(-0.090, 0.022), (-0.200, 0.034), (-0.200, 0.026), (-0.100, 0.012)],
                                                    0.003), 0.010, loc=(sx * (W / 2 + 0.0035), 0, 0)))
    b.cut(body, mslot(b, 'sling_sl', [(0.022, 0.0060, 0.08, (0, -0.236, -0.105), (90, 0, 0))]))
    b.loft('bag_rider', [dict(y=-0.250, w=0.030, h=0.010, z=-0.130, r=0.003),
                         dict(y=-0.226, w=0.030, h=0.010, z=-0.124, r=0.003)], mat='metal', bevel=0.0006, interp=0)
    # spacer + thick recoil pad
    side(b, 'spacer', [(-0.250, 0.050), (-0.258, 0.050), (-0.258, -0.129), (-0.250, -0.129)], W - 0.004, r=0.002,
         mat='metal', round=0.003)
    recoil_pad(b, -0.257, 0.035, 0.052, -0.131, W + 0.002)
    # rear monopod: clamp block, tube, knurled height wheel, leg and foot
    b.loft('mp_block', [dict(y=-0.222, w=0.034, h=0.022, z=-0.112, r=0.005),
                        dict(y=-0.190, w=0.034, h=0.022, z=-0.100, r=0.005)], mat='metal', bevel=0.0008, interp=0)
    MY = -0.207
    b.lathe('mp_tube', [(-0.150, 0.0105), (-0.148, 0.0115), (-0.112, 0.0115)], loc=(0, MY, 0), axis='Z', mat='metal',
            segs=28)
    wh = b.cyl('mp_wheel', 0.0175, 0.010, (0, MY, -0.138), axis='Z', mat='metal', segs=40, bevel=0.0006)
    b.cut(wh, mbox(b, 'mp_kn', [((0.0024, 0.0030, 0.014), (0.0178 * math.cos(math.radians(a)), MY + 0.0178 *
                                                           math.sin(math.radians(a)), -0.138), (0, 0, a))
                                for a in range(0, 360, 15)]))
    b.lathe('mp_leg', [(-0.178, 0.0072), (-0.149, 0.0072)], loc=(0, MY, 0), axis='Z', mat='bare', segs=20)
    b.lathe('mp_foot', [(-0.190, 0.0040), (-0.189, 0.0120), (-0.183, 0.0135), (-0.178, 0.0100), (-0.176, 0.0072)],
            loc=(0, MY, 0), axis='Z', mat='rubber', segs=28)
    # sling QD + bag rider
    mcyl(b, 'qd', [(0.0070, W + 0.002, (0, -0.236, 0.022))], mat='metal', segs=20)
    mcyl(b, 'qd_in', [(0.0034, W + 0.003, (0, -0.236, 0.022))], mat='secondary', segs=10)
    b.text('t', 'HM-12', 0.0050, (W / 2 + 0.0004, -0.150, -0.050), side='right')


@part(id="amr_stock_skeleton", name="Adjustable Skeleton Stock", slot="stock", fits=["amr"],
      mods=dict(adsTime=-0.05, mobility=0.04, recoil=0.07, spread=0.03),
      desc="Open-frame aluminium stock with length-of-pull and comb adjustment. Lighter, kicks harder.")
def amr_stock_skeleton(b):
    stock_collar(b)
    # front housing with length-of-pull lock
    hs = b.loft('house', [dict(y=-0.012, w=0.056, h=0.066, z=0.001, rt=0.012, rb=0.006),
                          dict(y=-0.060, w=0.054, h=0.062, z=0.000, rt=0.012, rb=0.006),
                          dict(y=-0.070, w=0.048, h=0.054, z=0.000, rt=0.010, rb=0.006)], mat='primary', bevel=0.0008,
                interp=1)
    for sx in (1, -1):
        b.cut(hs, b.profile('hp%d' % sx, rrect(-0.056, -0.022, -0.016, 0.018, 0.005), 0.010,
                            loc=(sx * (0.028 + 0.002), 0, 0)))
    # twin guide rods (length of pull)
    for z in (0.020, -0.022):
        b.cyl('rod%d' % int(z * 1000), 0.0075, 0.100, (0, -0.110, z), mat='bare', segs=20, bevel=0.0005)
    # skeleton frame
    W = 0.040
    fr = side(b, 'frame', [(-0.150, 0.032, 0.006), (-0.236, 0.042, 0.006), (-0.248, 0.046, 0.004),
                           (-0.248, -0.124, 0.004), (-0.230, -0.126, 0.008), (-0.150, -0.050, 0.010)],
              W, r=0.003, mat='primary', round=0.008, n=3)
    b.cut(fr, side(b, 'fw1', [(-0.164, 0.016, 0.006), (-0.226, 0.026, 0.006), (-0.226, -0.040, 0.008)], 0.08, r=0.005))
    b.cut(fr, side(b, 'fw2', [(-0.168, -0.030, 0.006), (-0.226, -0.062, 0.006), (-0.226, -0.106, 0.006)], 0.08, r=0.005))
    b.loft('rod_block', [dict(y=-0.164, w=0.046, h=0.062, z=-0.001, r=0.010),
                         dict(y=-0.150, w=0.046, h=0.062, z=-0.001, r=0.010)], mat='metal', bevel=0.0008, interp=0)
    side(b, 'lock_lever', [(-0.018, -0.029), (-0.060, -0.034, 0.004), (-0.062, -0.040, 0.002), (-0.020, -0.037)], 0.018,
         r=0.002, mat='metal', round=0.004)
    # comb (cheek) saddle on a slotted post with thumbwheel
    b.loft('comb', [dict(y=-0.236, w=0.030, h=0.012, z=0.060, r=0.005),
                    dict(y=-0.226, w=0.038, h=0.016, z=0.061, rt=0.008, rb=0.004),
                    dict(y=-0.150, w=0.038, h=0.016, z=0.060, rt=0.008, rb=0.004),
                    dict(y=-0.130, w=0.026, h=0.008, z=0.057, r=0.003)], mat='secondary', bevel=0.0008)
    pst = side(b, 'comb_post', [(-0.205, 0.038), (-0.170, 0.036), (-0.170, 0.054), (-0.205, 0.054)], 0.012, r=0.002,
               mat='metal', round=0.003)
    b.cut(pst, mslot(b, 'cp_sl', [(0.026, 0.0040, 0.03, (0, -0.1875, 0.045))]))
    b.cyl('comb_wheel', 0.0090, 0.0060, (0.010, -0.1875, 0.045), axis='X', mat='metal', segs=24, bevel=0.0005)
    # butt plate with vertical adjustment slots
    bp = side(b, 'buttplate', [(-0.246, 0.050), (-0.254, 0.050), (-0.254, -0.128), (-0.246, -0.128)], 0.046, r=0.002,
              mat='metal', round=0.003)
    for zz in (0.020, -0.090):
        b.screw('bp_sc%d' % int(zz * 1000), (0.0230, -0.250, zz), axis='X', r=0.0030, height=0.0012)
    recoil_pad(b, -0.253, 0.024, 0.052, -0.130, 0.048)
    b.text('t', 'ADJ', 0.0040, (0.028 + 0.0004 - 0.0022, -0.039, 0.001), side='right')


@part(id="amr_stock_compact", name="Compact Folding Stock", slot="stock", fits=["amr"],
      mods=dict(adsTime=-0.12, mobility=0.10, recoil=0.16, spread=0.10),
      desc="Short side-folding stock for vehicle crews. Quick to shoulder; you will feel every shot.")
def amr_stock_compact(b):
    stock_collar(b)
    # hinge knuckles (right side)
    b.cyl('hinge', 0.0080, 0.074, (0.026, -0.022, 0.001), axis='Z', mat='metal', segs=24, bevel=0.0006)
    b.cyl('hinge_cap', 0.0090, 0.004, (0.026, -0.022, 0.038), axis='Z', mat='bare', segs=24, bevel=0.0005)
    W = 0.050
    body = b.loft('stock', [dict(y=-0.016, w=W + 0.006, h=0.068, z=0.001, rt=0.012, rb=0.008),
                            dict(y=-0.050, w=W, h=0.072, z=-0.002, rt=0.012, rb=0.010),
                            dict(y=-0.110, w=W, h=0.120, z=-0.022, rt=0.014, rb=0.012),
                            dict(y=-0.150, w=W + 0.002, h=0.150, z=-0.034, rt=0.012, rb=0.012),
                            dict(y=-0.160, w=W + 0.002, h=0.152, z=-0.034, rt=0.010, rb=0.010)], mat='secondary',
                  bevel=0.0010)
    b.cut(body, side(b, 'win', [(-0.068, -0.022, 0.006), (-0.140, -0.036, 0.008), (-0.140, -0.088, 0.008),
                                (-0.122, -0.078, 0.010)], 0.08, r=0.006))
    for sx in (1, -1):
        b.cut(body, b.profile('pnl%d' % sx, rrect(-0.140, -0.040, -0.004, 0.024, 0.006), 0.010,
                              loc=(sx * (W / 2 + 0.0035), 0, 0)))
    b.loft('cheek', [dict(y=-0.150, w=0.036, h=0.010, z=0.0425, r=0.004),
                     dict(y=-0.070, w=0.036, h=0.010, z=0.0385, r=0.004),
                     dict(y=-0.040, w=0.020, h=0.004, z=0.035, r=0.0018)], mat='secondary', bevel=0.0006)
    recoil_pad(b, -0.158, 0.026, 0.043, -0.110, W + 0.004)
    b.tube('sling_loop', 0.0060, 0.0032, 0.012, (0, -0.135, -0.100), axis='X', mat='metal', segs=16)
    b.text('t', 'FOLD', 0.0036, (-W / 2 - 0.0004 + 0.0035 + 0.0, -0.090, 0.010), side='left')


# ============================================================================ magazines
MAG_D = 0.076    # half depth (Y)
MAG_W = 0.040    # body width (X); magwell inner 42 mm
PITCH = 0.0131   # vertical round pitch in the staggered stack
DX = 0.0078      # stagger offset


def box_mag(b, n, L, label):
    body = side(b, 'body', [(-MAG_D, -0.004), (MAG_D, -0.004), (MAG_D, -L), (-MAG_D, -L)], MAG_W, r=0.004,
                mat='metal', round=0.003)
    b.cut(body, b.box('inner', (MAG_W - 0.0036, 2 * MAG_D - 0.0036, L + 0.004), (0, 0, -L / 2 + 0.006)))
    # witness slots (both sides) and a rear slot to see the brass
    WY = 0.042
    b.cut(body, mslot(b, 'wit', [(L - 0.052, 0.0090, 0.008, (sx * MAG_W / 2, WY, -0.026 - (L - 0.052) / 2), (90, 0, 0))
                                 for sx in (1, -1)]))
    # pressed stiffening panels (raised) with a crease, clear of the witness slot
    for sx in (1, -1):
        side(b, 'pnl%d' % sx, rrect(-0.064, 0.026, -L + 0.016, -0.040, 0.006), 0.0016,
             x=sx * (MAG_W / 2 + 0.0002), mat='metal', round=0.0007, n=3)
        side(b, 'rib%d' % sx, rrect(-0.064, 0.030, -0.0345, -0.0315, 0.0012), 0.0014,
             x=sx * (MAG_W / 2 + 0.0002), mat='metal', round=0.0006, n=2)
    for k in range(4 if L > 0.12 else 2):   # witness numbers' tick marks
        b.box('tick%d' % k, (0.0006, 0.0050, 0.0010), (MAG_W / 2 + 0.0003, WY + 0.0085, -0.050 - k * 0.026),
              mat='mark', bevel=0)
    # feed lips (curl inward)
    for sx in (1, -1):
        side(b, 'lip%d' % sx, [(-0.062, -0.0060), (0.030, -0.0060), (0.042, -0.0035, 0.004), (0.042, -0.0015),
                               (-0.062, -0.0010)], 0.0060, r=0.0010, x=sx * 0.0165, mat='metal', round=0.0012, n=2)
    # follower nose visible at the front, rear catch plate
    b.box('catch', (0.022, 0.0030, 0.012), (0, -MAG_D - 0.0012, -0.026), mat='metal', bevel=0.0005)
    # floor plate with release button
    side(b, 'floor', [(-MAG_D - 0.004, -L + 0.006), (MAG_D + 0.006, -L + 0.006), (MAG_D + 0.006, -L - 0.006, 0.004),
                      (-MAG_D - 0.004, -L - 0.006, 0.004)], MAG_W + 0.006, r=0.002, mat='secondary', round=0.003)
    b.cyl('fl_btn', 0.0050, 0.0020, (0, 0.020, -L - 0.0068), axis='Z', mat='bare', segs=16)
    b.text('t_n', label, 0.0070, (MAG_W / 2 + 0.0012, -0.040, -L + 0.032), side='right')
    b.text('t_c', '12.7x99', 0.0040, (-MAG_W / 2 - 0.0012, -0.020, -L + 0.030), side='left')
    # cartridges, round_0 at the lips
    for i in range(n):
        x = DX if i % 2 == 0 else -DX
        cartridge50(b, i, (x, -RND50 / 2 + 0.001, -0.0140 - i * PITCH), segs=14 if i < 3 else 12)


@part(id="amr_mag_5", name="5-Round Box Magazine", slot="magazine", fits=["amr"],
      mods=dict(adsTime=-0.03, mobility=0.03), props=dict(magSize=5, reloadTime=3.0, visibleRounds=5),
      desc="Short steel 5-rounder. Low for prone, lighter, reloads sooner.")
def amr_mag_5(b):
    box_mag(b, 5, 0.092, '5')


@part(id="amr_mag_10", name="10-Round Box Magazine", slot="magazine", fits=["amr"], mods={},
      props=dict(magSize=10, reloadTime=3.6, visibleRounds=10),
      desc="Staggered steel 10-round box with witness slots.")
def amr_mag_10(b):
    box_mag(b, 10, 0.157, '10')


# ============================================================================ second receiver: manual bolt action
@part(id="amr_receiver_bolt", name="Verdun BR-7 Bolt Receiver", slot="receiver",
      base=dict(damage=215, fireRate=45, recoil=5.6, spread=2.6, adsTime=0.46, mobility=0.74, range=750, velocity=940,
                loudness=1.6, modes=["semi"], caliber="12.7x99", **{"class": "amr"}, action="bolt", cycleTime=1.3,
                adsSpread=0.006, feed="mag"),
      props=dict(platform="AMR", boltTravel=0.12),
      desc="Manually operated 12.7 mm bolt action: an octagonal steel action tube on a skeletonised chassis that hits "
           "harder and reaches further than the semi-auto, one slow bolt throw per shot.")
def amr_receiver_bolt(b):
    AR = 0.032                      # action tube: 64 mm across the flats
    CW = 0.056                      # chassis width
    blk_r = dict(w=RW, h=0.074, z=0.001, rt=0.013, rb=0.004)
    blk_f = dict(w=RW + 0.005, h=0.077, z=0.0005, rt=0.014, rb=0.005)
    tube = dict(w=2 * AR, h=2 * AR, z=0.0, rt=0.022, rb=0.022)
    act = b.loft('action', [
        dict(y=REAR, w=RW - 0.006, h=0.068, z=0.001, rt=0.014, rb=0.005),
        dict(blk_r, y=REAR + 0.005), dict(blk_r, y=-0.368),
        dict(tube, y=-0.356), dict(tube, y=-0.210), dict(tube, y=-0.074),
        dict(blk_f, y=-0.062), dict(blk_f, y=-0.004),
        dict(y=0.0, w=RW + 0.001, h=0.074, z=0.001, rt=0.013, rb=0.004)], bevel=0.0008, interp=1)
    b.cut(act, b.cyl('act_bore', 0.0185, 0.352, (0, -0.216, 0), segs=32, bevel=0))
    # loading / ejection port (right) with a machined surround
    b.cut(act, b.profile('port_sur', rrect(-0.210, -0.066, -0.0165, 0.0175, 0.007), 0.010, loc=(AR + 0.0037, 0, 0)))
    b.cut(act, b.profile('port_cut', rrect(-0.202, -0.074, -0.0120, 0.0135, 0.005), 0.040, loc=(0.030, 0, 0)))
    # bolt-handle raceway: from the locked position back through the rear bridge
    A = 6.0
    ca, sa = math.cos(math.radians(A)), math.sin(math.radians(A))
    b.cut(act, b.box('race', (0.030, 0.136, 0.0130), (0.027 * ca, -0.330, -0.027 * sa), rot=(0, A, 0), bevel=0))
    # left flank: lightening flutes, gas relief holes, recessed trunnion panels
    b.cut(act, mslot(b, 'l_flutes', [(0.030, 0.0055, 0.004, (-AR, -0.286 - i * 0.030, 0.0)) for i in range(3)], segs=5))
    b.cut(act, mslot(b, 'r_flutes', [(0.022, 0.0050, 0.004, (AR, -0.232, 0.0), (90, 0, 0))]))
    b.cut(act, mcyl(b, 'gas_holes', [(0.0028, 0.012, (-AR, -0.092 - i * 0.016, 0.004)) for i in range(2)], segs=8))
    BX = (RW + 0.005) / 2
    for sx in (1, -1):
        b.cut(act, b.profile('tr_pk%d' % sx, rrect(-0.054, -0.010, -0.027, 0.027, 0.006), 0.010,
                             loc=(sx * (BX + 0.0035), 0, 0)))
    for sx, ax in ((1, 'X'), (-1, '-X')):
        for z in (0.016, -0.016):
            b.screw('tb%d_%d' % (sx, int(z * 1e4)), (sx * (BX - 0.0015), -0.032, z), axis=ax, r=0.0039, height=0.0020,
                    kind='torx')
    # ---- rail bridge on pillars, full-length top rail
    br = b.loft('bridge', [dict(y=-0.372, w=0.030, h=0.013, z=0.0320, r=0.003),
                           dict(y=-0.058, w=0.030, h=0.013, z=0.0320, r=0.003)], mat='metal', bevel=0.0, interp=0)
    b.cut(br, mslot(b, 'br_win', [(0.030, 0.0050, 0.050, (0, -0.330 + i * 0.045, 0.0345)) for i in range(6)]))
    b.rail('top_rail', 0.300, (0, -0.395, UZ1))
    lite_rail(b, 'top_rail_f', 0.090, (0, -0.095, UZ1))
    mcyl(b, 'br_pins', [(0.0018, 0.0316, (0, yy, 0.0292)) for yy in (-0.352, -0.262, -0.172, -0.082)], mat='bare', segs=8)
    # ---- rear bridge: takedown pin, safety lever (left), bolt release
    mcyl(b, 'rear_pin', [(0.0046, RW + 0.002, (0, -0.384, -0.027))], mat='bare', segs=16)
    mcyl(b, 'rear_pin_hd', [(0.0066, RW + 0.0008, (0, -0.384, -0.027))], mat='metal', segs=20)
    b.cyl('saf_boss', 0.0070, 0.0030, (-RW / 2 - 0.0010, -0.384, 0.018), axis='X', mat='metal', segs=20, bevel=0.0005)
    side(b, 'saf_lever', [(-0.3890, 0.0215), (-0.3690, 0.0200, 0.002), (-0.3680, 0.0160, 0.002), (-0.3890, 0.0145)],
         0.0034, r=0.0014, x=-(RW / 2 + 0.0038), mat='metal', round=0.0010, n=2)
    b.cyl('fire_dot', 0.0015, 0.0008, (-RW / 2 - 0.0003, -0.3740, 0.0060), axis='X', mat='accent', segs=12, bevel=0)
    br_l = side(b, 'bolt_stop', [(-0.262, 0.0060), (-0.238, 0.0050, 0.002), (-0.238, -0.0040, 0.002), (-0.262, -0.0060)],
                0.0032, r=0.0012, x=-(AR + 0.0014), mat='metal', round=0.0009, n=2)
    b.cut(br_l, mbox(b, 'bs_ser', [((0.0016, 0.0012, 0.012), (-AR - 0.003, -0.243 - i * 0.0028, 0.0)) for i in range(4)]))

    rf = b.profile('race_fr', rrect(-0.3975, -0.2560, -0.0125, 0.0060, 0.0040), 0.0026, loc=(0.0331, 0, 0),
                   mat='metal', bevel=0.0004)
    b.cut(rf, b.box('race_fr_c', (0.030, 0.136, 0.0130), (0.027 * ca, -0.330, -0.027 * sa), rot=(0, A, 0), bevel=0))
    # ---- bolt (animated): fluted body, head, extractor, long handle with knurled knob
    bolt = b.cyl('bolt', 0.0172, 0.236, (0, -0.172, 0), mat='bare', segs=32, bevel=0.0, node='anim_bolt')
    fl = []
    for k in range(6):
        a = math.radians(k * 60)
        fl.append((0.120, 0.0056, 0.0044, (0.0172 * math.cos(a), -0.136, 0.0172 * math.sin(a)), (0, -k * 60, 0)))
    b.cut(bolt, mslot(b, 'bolt_fl', fl, segs=5))
    b.cyl('bolt_head', 0.0130, 0.016, (0, -0.048, 0), mat='bare', segs=24, bevel=0, node='anim_bolt')
    b.box('extractor', (0.0030, 0.022, 0.0050), (0.0168, -0.066, 0.0), mat='metal', bevel=0.0004, node='anim_bolt')
    b.cyl('bh_root', 0.0060, 0.012, (0.0180 * ca, -0.2695, -0.0180 * sa), axis='X', rot=(0, A, 0), mat='bare', segs=20,
          bevel=0, node='anim_bolt')
    b.cyl('bh_stem', 0.0058, 0.046, (0.039 * ca, -0.2695, -0.039 * sa), axis='X', rot=(0, A, 0), r2=0.0048, mat='bare',
          segs=18, bevel=0, node='anim_bolt')
    knob = b.lathe('bh_knob', [(0.0, 0.0060), (0.0020, 0.0110), (0.0050, 0.0135), (0.0200, 0.0135), (0.0235, 0.0110),
                               (0.0255, 0.0060), (0.0260, 0.0001)], loc=(0, 0, 0), axis='X', mat='metal', segs=28,
                   node='anim_bolt')
    b.cut(knob, mrad_x(b, 'bh_kn', 0.0135, (0.0125, 0, 0), 18))
    knob.matrix_basis = _xf((0.060 * ca, -0.2695, -0.060 * sa), (0, A, 0))

    # ================================================================ chassis: bedding block, magwell, trigger group
    ch = side(b, 'chassis', [(-0.004, -0.019, 0.0), (-0.398, -0.019, 0.0), (-0.398, -0.042, 0.005),
                             (-0.384, -0.056, 0.008), (-0.208, -0.056, 0.0), (-0.208, -0.0715, 0.004),
                             (-0.040, -0.0715, 0.006), (-0.016, -0.047, 0.010), (-0.004, -0.047, 0.004)],
              CW, mat='metal', round=0.004, bevel=0.0008)
    b.cut(ch, b.box('mw_cut', (0.042, 0.154, 0.080), (0, MAG_Y, -0.070)))
    b.cut(ch, zloft(b, 'mw_funnel', [dict(z=-0.0800, w=0.0500, d=0.1700, r=0.005),
                                     dict(z=-0.0730, w=0.0480, d=0.1660, r=0.004),
                                     dict(z=-0.0640, w=0.0420, d=0.1540, r=0.001)], yc=MAG_Y, bevel=0, interp=1))
    for sx in (1, -1):
        b.cut(ch, b.profile('mw_pk%d' % sx, rrect(-0.192, -0.056, -0.066, -0.044, 0.004), 0.010,
                            loc=(sx * (CW / 2 + 0.0035), 0, 0)))
        b.cut(ch, b.profile('rr_pk%d' % sx, fillet([(-0.386, -0.026), (-0.292, -0.026), (-0.292, -0.050),
                                                    (-0.378, -0.050), (-0.390, -0.040)], 0.004), 0.010,
                            loc=(sx * (CW / 2 + 0.0035), 0, 0)))
    b.cut(ch, mslot(b, 'ch_sl', [(0.018, 0.0050, 0.008, (sx * (CW / 2 - 0.0015), -0.368 + i * 0.022, -0.038), (-32, 0, 0))
                                 for i in range(3) for sx in (1, -1)], segs=5))
    b.cut(ch, mslot(b, 'fl_sl', [(0.026, 0.0070, 0.006, (sx * CW / 2, -0.166 + i * 0.042, -0.0350))
                                 for i in range(3) for sx in (1, -1)], segs=5))
    b.cut(ch, mbox(b, 'mw_ser', [((0.046, 0.0030, 0.0014), (0, -0.0395 + i * 0.0036, -0.068 + i * 0.0038), (-44, 0, 0))
                                 for i in range(5)]))
    # action screws / cross bolts
    mcyl(b, 'as_boss', [(0.0056, CW + 0.0016, (0, yy, zz)) for yy, zz in ((-0.200, -0.034), (-0.290, -0.032))],
         mat='metal', segs=18)
    mcyl(b, 'as_bolt', [(0.0034, CW + 0.0034, (0, yy, zz)) for yy, zz in ((-0.200, -0.034), (-0.290, -0.032))],
         mat='bare', segs=6)
    # flared magwell collar and bedding ribs where the action sits in the chassis
    mwc = zloft(b, 'mw_collar', [dict(z=-0.0725, w=0.0600, d=0.1760, r=0.0070), dict(z=-0.0690, w=0.0620, d=0.1790, r=0.0075),
                                 dict(z=-0.0610, w=0.0600, d=0.1760, r=0.0070), dict(z=-0.0570, w=0.0550, d=0.1700, r=0.0050)],
                yc=MAG_Y, mat='metal', bevel=0.0, interp=1)
    b.cut(mwc, b.box('mwc_cut', (0.0440, 0.1560, 0.080), (0, MAG_Y, -0.070), bevel=0))
    for sx in (1, -1):
        b.loft('bed%d' % sx, [dict(y=-0.364, w=0.0045, h=0.0060, x=sx * (CW / 2 + 0.0004), z=-0.0245, r=0.0020),
                              dict(y=-0.070, w=0.0045, h=0.0060, x=sx * (CW / 2 + 0.0004), z=-0.0245, r=0.0020)],
               mat='metal', bevel=0.0, interp=0)
    mcyl(b, 'fc_pins', [(0.0028, CW + 0.0020, (0, -0.226, -0.040)), (0.0028, CW + 0.0020, (0, -0.250, -0.038))],
         mat='bare', segs=14)
    # squared winter trigger guard, straight match trigger, ambidextrous magazine paddle
    side(b, 'guard', [(-0.206, -0.066, 0.001), (-0.206, -0.093, 0.005), (-0.262, -0.093, 0.011),
                      (-0.2725, -0.080, 0.005), (-0.2725, -0.054, 0.0), (-0.2655, -0.054, 0.0),
                      (-0.2655, -0.078, 0.003), (-0.2580, -0.0865, 0.006), (-0.2125, -0.0865, 0.003),
                      (-0.2125, -0.066, 0.001)], 0.016, mat='metal', round=0.0035, bevel=0.0006)
    side(b, 'trigger', [(-0.2350, -0.0550), (-0.2368, -0.0680), (-0.2374, -0.0775, 0.0012), (-0.2420, -0.0782, 0.0012),
                        (-0.2428, -0.0680), (-0.2424, -0.0550)], 0.0065, r=0.0010, mat='bare', round=0.0014, n=2)
    side(b, 'mag_paddle', [(-0.2135, -0.0570), (-0.2135, -0.0790, 0.002), (-0.2185, -0.0815, 0.002),
                           (-0.2235, -0.0600)], 0.022, r=0.0015, mat='primary', round=0.0030, n=2)
    b.cyl('qd_l', 0.0070, 0.0040, (-CW / 2 - 0.0005, -0.240, -0.030), axis='X', mat='primary', segs=14, bevel=0.0005)
    b.cyl('qd_l_in', 0.0034, 0.0044, (-CW / 2 - 0.0010, -0.240, -0.030), axis='X', mat='secondary', segs=12, bevel=0)
    # markings
    b.text('t_model', 'VERDUN BR-7', 0.0048, (-AR, -0.170, 0.0035), side='left')
    b.text('t_cal', 'CAL 12.7x99', 0.0028, (-AR, -0.170, -0.0045), side='left')
    b.text('t_serial', 'VD-B7-0158', 0.0028, (CW / 2 - 0.0013, -0.124, -0.055), side='right')
    b.text('t_safe', 'S', 0.0030, (-RW / 2, -0.3930, 0.0060), side='left')
    b.text('t_fire', 'F', 0.0030, (-RW / 2, -0.3800, 0.0060), side='left')
    # ---------------------------------------------------------------- sockets / fx (identical to amr_receiver)
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['amr'], default='amr_barrel_29_fluted')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['amr'], default='amr_hg_vented')
    b.socket('stock', (0, REAR, 0), slot='stock', tags=['amr'], default='amr_stock_fixed')
    b.socket('grip', (0, -0.275, -0.056), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['amr'], default='amr_mag_10')
    b.socket('optic', (0, -0.310, UZ1 + 0.0095), slot='optic', tags=['pic'], default='opt_scope_8x')
    b.fx('eject', (0.030, -0.140, 0.004))
    b.fx('sight', (0, -0.310, UZ1 + 0.0095))
