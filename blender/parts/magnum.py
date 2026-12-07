"""Magnum platform (group `magnum`): the Korvus Talon M50, a gas-operated heavy magnum pistol in .50 KM (fictional).

Fixed barrel assembly with a triangular profile, a big slide whose front half is a low tray running under the
barrel, single-stack magazine in a long grip, exposed hammer, separate grip panels.

Layout (frame space, metres): bore axis on z = 0, frame / slide front face at y = 0.
  slide   origin = frame origin (socket `slide` at 0,0,0). Rear block y [-0.242, -0.137], z [-0.021, +0.019];
          front tray y [-0.139, 0], z [-0.021, -0.0085]. Reciprocates as a whole.
  barrel  origin = breech face at y = -0.137 (socket `barrel`); bottom z = -0.0088 (rests on the slide tray),
          top flat z = +0.0185. The 6" barrel ends 15 mm ahead of the frame. A gas block continues the slide line
          under the muzzle end, ahead of y = 0.
  mag     origin = (y -0.162, z -0.022), raked 15 deg: socket `magazine` and socket `grip` share this frame.
  rail    under the dust cover, top surface z = -0.049, y [-0.078, -0.008]

Grip space: t = distance down the grip axis from the magazine point, s = offset forward of that axis.
The magazine's and the grip panels' local frames are exactly grip space (local y = s, local -z = t).
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

# ---------------------------------------------------------------------------- shared dimensions
RAKE = 15.0
_R = math.radians(RAKE)
DIR = (-math.sin(_R), -math.cos(_R))        # (y, z) down the grip axis
NRM = (math.cos(_R), -math.sin(_R))         # (y, z) forward, perpendicular to the grip axis
BREECH = -0.137
MAGP = (-0.162, -0.022)
GRIP_ROT = (-(90.0 + RAKE), 0, 0)           # frame space: turns a loft's +Y onto the grip axis (section z = s)
LOC_ROT = (-90.0, 0, 0)                     # grip-local space: loft stations run down local -Z (section z = s)
GRIP_BOT = 0.1340

SL_W, SL_WT, SL_TOP, SL_BOT, SL_SH, SL_REAR = 0.0320, 0.0190, 0.0190, -0.0210, 0.0040, -0.2250
TRAY_TOP = -0.0085
FR_TOP, FR_W, DUST_BOT = -0.0215, 0.0300, -0.0400
B_ZB, B_ZT, B_W = -0.0088, 0.0185, 0.0300
SIGHT_TOP = 0.0263
SIGHT_Z = 0.0250
OPTIC_Y, OPTIC_Z = -0.1960, 0.0165
REAR_SIGHT_Y = SL_REAR + 0.0075
FRONT = -BREECH                             # frame front face in barrel space

BASE = {"class": "pistol", "damage": 62, "fireRate": 240, "recoil": 3.6, "spread": 1.7, "adsTime": 0.2,
        "mobility": 0.96, "range": 45, "velocity": 450, "loudness": 1.5, "modes": ["semi"], "caliber": ".50 KM"}


def G(t, s):
    return (MAGP[0] + t * DIR[0] + s * NRM[0], MAGP[1] + t * DIR[1] + s * NRM[1])


def G3(t, s, x=0.0):
    y, z = G(t, s)
    return (x, y, z)


def gsec(t, f, r, w, rf, rr):
    return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rb=rr)


# ---------------------------------------------------------------------------- local helpers
def boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Many boxes in ONE mesh object. items: (size, loc[, rot])."""
    bm = bmesh.new()
    for it in items:
        size, loc = it[0], it[1]
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        M = lib._xf(loc, rot) @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def cyls(b, name, items, mat='metal', segs=12, bevel=0.0, node=None):
    """Many cylinders in one mesh object. items: (r, length, loc, axis)."""
    bm = bmesh.new()
    for r, ln, loc, axis in items:
        M = Matrix.Translation(Vector(loc)) @ lib._AXIS[axis]
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r,
                              depth=ln, matrix=M)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def stad_pts(length, width, segs=6):
    r = width / 2
    half = max(0.0, length / 2 - r)
    pts = []
    for k in range(segs + 1):
        a = -math.pi / 2 + math.pi * k / segs
        pts.append((half + r * math.cos(a), r * math.sin(a)))
    for k in range(segs + 1):
        a = math.pi / 2 + math.pi * k / segs
        pts.append((-half + r * math.cos(a), r * math.sin(a)))
    return pts


def rrect_pts(length, width, r, segs=4):
    r = min(r, length / 2 - 1e-5, width / 2 - 1e-5)
    pts = []
    for (sa, sc, a0) in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
        ca, cc = sa * (length / 2 - r), sc * (width / 2 - r)
        for k in range(segs + 1):
            a = math.radians(a0 + 90.0 * k / segs)
            pts.append((ca + r * math.cos(a), cc + r * math.sin(a)))
    return pts


def prisms(b, name, items, mat='metal', bevel=0.0, node=None):
    """Many extruded outlines in one mesh. items: (pts, depth, loc, rot). Base frame: outline a -> local Y,
    c -> local Z, extruded along local X (a side-face slot needs rot=(0,0,0); a top slot rot=(0,90,0))."""
    bm = bmesh.new()
    for pts, depth, loc, rot in items:
        M = lib._xf(loc, rot)
        h = depth / 2
        lo = [bm.verts.new(M @ Vector((-h, a, c))) for a, c in pts]
        hi = [bm.verts.new(M @ Vector((h, a, c))) for a, c in pts]
        bm.faces.new(lo)
        bm.faces.new(hi[::-1])
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def xloft(b, name, secs, loc, side=1, mat='primary', bevel=0.0, node=None, segs=4):
    """Loft whose stations run outwards along +X (side=1) or -X (side=-1); section w spans Y, h spans Z."""
    return b.loft(name, secs, loc=loc, rot=(0, 0, -90 if side > 0 else 90), mat=mat, bevel=bevel, node=node,
                  segs=segs, interp=1)


def studs(b, name, pts, half=0.0010, top=0.00035, h=0.0006, mat='primary'):
    """Diamond checkering pyramids. pts: (centre, normal, u) with u a tangent along the surface."""
    bm = bmesh.new()
    for c, n, u in pts:
        c, n, u = Vector(c), Vector(n).normalized(), Vector(u).normalized()
        v = n.cross(u)
        c = c - n * 0.00022
        bv = [bm.verts.new(c + d * half) for d in (u, v, -u, -v)]
        tv = [bm.verts.new(c + n * h + d * top) for d in (u, v, -u, -v)]
        bm.faces.new(bv[::-1])
        bm.faces.new(tv)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((bv[i], bv[j], tv[j], tv[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, None)


def fillet(pts, r, n=4):
    out = []
    N = len(pts)
    for i in range(N):
        p = Vector(pts[i])
        rr = r[i] if isinstance(r, (list, tuple)) else r
        if rr <= 0:
            out.append((p.x, p.y))
            continue
        a, c = Vector(pts[i - 1]), Vector(pts[(i + 1) % N])
        da, dc = a - p, c - p
        d = min(rr, da.length * 0.45, dc.length * 0.45)
        p0 = p + da.normalized() * d
        p1 = p + dc.normalized() * d
        for k in range(n + 1):
            t = k / n
            q = p0 * (1 - t) ** 2 + p * (2 * (1 - t) * t) + p1 * (t * t)
            out.append((q.x, q.y))
    return out


def ploft(b, name, stations, mat='metal', bevel=0.0006, node=None):
    """Body skinned through arbitrary polygon sections along Y. stations: [(y, [(x, z), ...]), ...] with the
    same number of points in every section."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for (x, z) in pts] for (y, pts) in stations]
    n = len(rings[0])
    for a, c in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], c[j], c[i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def tsec(wb, wt, zb, zs, zt, c=0.0015):
    """Trapezoid-topped section (the 'triangular' magnum profile): vertical lower flanks up to the shoulder
    zs, then slanted faces up to a top flat of width wt."""
    hb, ht = wb / 2, wt / 2
    return [(-hb + c, zb), (hb - c, zb), (hb, zb + c), (hb, zs), (ht, zt), (-ht, zt), (-hb, zs), (-hb, zb + c)]


def slant(wb, wt, zs, zt):
    """Mid point (x, z) and tilt angle (degrees above +X) of the right slanted face of a tsec section."""
    return ((wb + wt) / 4, (zs + zt) / 2), math.degrees(math.atan2((wb - wt) / 2, zt - zs))


# ---------------------------------------------------------------------------- grip core shape (frame)
# (t, front s, rear s, width, front radius, rear radius)
GRIP_KEYS = [
    (0.006, 0.0240, -0.0300, 0.0225, 0.003, 0.006),
    (0.025, 0.0268, -0.0328, 0.0226, 0.004, 0.008),
    (0.060, 0.0270, -0.0335, 0.0228, 0.005, 0.009),
    (0.110, 0.0272, -0.0332, 0.0228, 0.005, 0.009),
    (0.1295, 0.0274, -0.0328, 0.0228, 0.005, 0.008),
]
PANEL_W = 0.0345


# ============================================================================ FRAME
@part(id="magnum_frame", name="Korvus Talon M50 Frame", slot="receiver", base=BASE,
      props=dict(platform="MAGNUM", boltTravel=0.045),
      desc="Massive gas-operated magnum frame with a long single-stack grip, squared trigger guard, exposed "
           "hammer and a dust-cover rail.")
def magnum_frame(b):
    W = FR_W
    # --- upper frame: pillowed sides, beavertail, dust cover
    up_pts = [(0.0, FR_TOP), (-0.2265, FR_TOP), (-0.2370, -0.0228), (-0.2440, -0.0258), (-0.2450, -0.0292),
              (-0.2370, -0.0338), (-0.2200, -0.0385), (-0.2100, -0.0440), (-0.2050, -0.0500), (-0.2000, -0.0570),
              (-0.1480, -0.0570), (-0.1440, -0.0460), (-0.0860, -0.0460), (-0.0800, DUST_BOT), (-0.0040, DUST_BOT),
              (0.0, -0.0360)]
    up = b.profile("upper", fillet(up_pts, [0, 0, 0.004, 0.003, 0.003, 0.006, 0.010, 0.008, 0.004, 0, 0, 0.003,
                                           0.003, 0.003, 0.002, 0.002], 3), width=W, bevel=0.0007, round=0.0038)
    # recessed flats on the dust cover (markings sit in them) and a pocket behind the trigger
    pk = []
    for sx in (1, -1):
        pk.append((rrect_pts(0.058, 0.0090, 0.0020), 0.0014, (sx * W / 2, -0.0360, -0.0300), (0, 0, 0)))
    b.cut(up, prisms(b, "dc_pockets", pk))
    # bolt-carrier trough along the top (seen when the slide is back)
    b.cut(up, prisms(b, "trough", [(rrect_pts(0.2080, 0.0170, 0.0030), 0.0070, (0, -0.1100, FR_TOP), (0, 90, 0))]))
    # hammer slot in the tang
    b.cut(up, b.box("ham_slot", (0.0100, 0.0200, 0.0120), (0, -0.2340, -0.0200), bevel=0))

    # --- grip core (the panels wrap it): lofted along the raked axis
    gloc = (0, MAGP[0], MAGP[1])
    grip = b.loft("grip", [gsec(*k) for k in GRIP_KEYS], loc=gloc, rot=GRIP_ROT, mat='primary', segs=5, interp=3)
    lip = b.loft("grip_lip", [gsec(0.1265, 0.0274, -0.0329, 0.0230, 0.005, 0.008),
                              gsec(0.1300, 0.0284, -0.0338, 0.0252, 0.006, 0.009),
                              gsec(GRIP_BOT, 0.0288, -0.0342, 0.0262, 0.006, 0.009)], loc=gloc, rot=GRIP_ROT,
                 mat='primary', bevel=0.0006, segs=5, interp=1)
    for tg in (grip, lip):
        b.cut(tg, b.box("magwell", (0.0186, 0.0478, 0.090), G3(0.100, 0.0005), rot=(-RAKE, 0, 0), bevel=0))
    # front-strap and back-strap serrations
    b.cut(grip, boxes(b, "fs_serr", [((0.030, 0.0030, 0.0013), G3(0.064 + k * 0.0040, 0.0276), (-RAKE, 0, 0))
                                     for k in range(16)]))
    b.cut(grip, boxes(b, "bs_serr", [((0.030, 0.0030, 0.0013), G3(0.050 + k * 0.0040, -0.0340), (-RAKE, 0, 0))
                                     for k in range(19)]))
    b.cyl("grip_pin", 0.0015, 0.0234, G3(0.120, -0.0285), axis='X', mat='bare', segs=12, bevel=0)
    # lanyard staple at the heel
    b.tube("lanyard", 0.0042, 0.0026, 0.0030, G3(0.1320, -0.0360), axis='X', mat='metal', segs=16, bevel=0.0004)

    # --- trigger guard: squared, hooked front, serrated
    g_out = [(-0.0820, -0.0420), (-0.0820, -0.0790), (-0.0890, -0.0870), (-0.1460, -0.0870), (-0.1540, -0.0800),
             (-0.1500, -0.0420)]
    guard = b.profile("guard", fillet(g_out, [0, 0.003, 0.004, 0.004, 0.003, 0], 3), width=0.0160, bevel=0.0006,
                      round=0.0036)
    g_in = [(-0.0885, -0.0380), (-0.0885, -0.0770), (-0.0925, -0.0815), (-0.1420, -0.0815), (-0.1452, -0.0745),
            (-0.1395, -0.0380)]
    b.cut(guard, b.profile("tg_hole", fillet(g_in, [0, 0.003, 0.004, 0.005, 0.004, 0], 3), width=0.03, bevel=0))
    b.cut(guard, boxes(b, "tg_serr", [((0.0100, 0.0016, 0.0012), (0, -0.0820, -0.0500 - k * 0.0030))
                                      for k in range(9)]))
    # trigger: wide curved blade with an over-travel screw
    trig = [(-0.1080, -0.0440), (-0.1090, -0.0540), (-0.1120, -0.0620), (-0.1155, -0.0690), (-0.1185, -0.0705),
            (-0.1196, -0.0680), (-0.1173, -0.0610), (-0.1160, -0.0530), (-0.1157, -0.0440)]
    tr = b.profile("trigger", fillet(trig, 0.0010, 2), width=0.0074, mat='metal', bevel=0.0003, round=0.0020)
    b.cut(tr, boxes(b, "trig_grv", [((0.0012, 0.004, 0.022), (dx, -0.1095, -0.0580), (12, 0, 0))
                                    for dx in (-0.0018, 0.0, 0.0018)]))

    # --- dust-cover picatinny rail
    b.rail("rail", 0.070, (0, -0.0780, DUST_BOT + 0.0005), rot=(0, 180, 0), mat='primary')

    # --- hammer: exposed, serrated spur (static; the slide is the moving part)
    ham = [(-0.2262, -0.0300), (-0.2262, 0.0040), (-0.2290, 0.0085), (-0.2400, 0.0110), (-0.2470, 0.0085),
           (-0.2460, 0.0050), (-0.2400, 0.0030), (-0.2378, -0.0030), (-0.2378, -0.0300)]
    hm = b.profile("hammer", fillet(ham, [0, 0.002, 0.002, 0.002, 0.0012, 0.0012, 0.004, 0.003, 0], 3),
                   width=0.0094, mat='metal', bevel=0.0004, round=0.0012)
    b.cut(hm, boxes(b, "ham_serr", [((0.012, 0.0009, 0.0012), (0, -0.2310 - k * 0.0021, 0.0091 + k * 0.00047),
                                     (-13, 0, 0)) for k in range(6)]))
    b.cut(hm, cyls(b, "ham_hole", [(0.0022, 0.012, (0, -0.2303, -0.0050), 'X')], segs=14))

    # --- pins in raised bosses
    bosses, pins = [], []
    for (py, pz) in ((-0.1120, -0.0395), (-0.2300, -0.0285), (-0.1800, -0.0400), (-0.0900, -0.0300)):
        for sx in (1, -1):
            bosses.append((0.0034, 0.0016, (sx * (W / 2 - 0.0002), py, pz), 'X'))
        pins.append((0.0017, W + 0.0022, (0, py, pz), 'X'))
    cyls(b, "pin_bosses", bosses, mat='primary', segs=16, bevel=0.0004)
    cyls(b, "pins", pins, mat='bare', segs=12, bevel=0.0002)

    # --- safety lever (ambidextrous) on the frame above the grip
    for sx in (1, -1):
        b.cyl("saf_hub%d" % sx, 0.0050, 0.0030, (sx * (W / 2 + 0.0008), -0.2120, -0.0295), axis='X', mat='metal',
              segs=16, bevel=0.0005)
        sl = b.profile("safety%d" % sx, fillet([(-0.2170, -0.0333), (-0.1950, -0.0325), (-0.1900, -0.0295),
                                                (-0.1950, -0.0263), (-0.2170, -0.0257)], 0.0014, 2),
                       width=0.0030, loc=(sx * (W / 2 + 0.0026), 0, 0), mat='metal', bevel=0.0003, round=0.0008)
        b.cut(sl, boxes(b, "saf_ribs%d" % sx, [((0.0016, 0.0009, 0.010), (sx * (W / 2 + 0.0043), -0.1935 - k * 0.0022,
                                                                         -0.0295)) for k in range(5)]))
    b.cyl("saf_dot", 0.0012, 0.0008, (-W / 2 + 0.0002, -0.2010, -0.0240), axis='X', mat='accent', segs=10, bevel=0)
    b.text("m_safe", "S", 0.0024, (-W / 2 + 0.0004, -0.1850, -0.0262), side='left')
    b.text("m_fire", "F", 0.0024, (-W / 2 + 0.0004, -0.1850, -0.0322), side='left')

    # --- slide stop (left): long lever with a ribbed thumb pad
    ss = b.profile("slide_stop", fillet([(-0.1560, -0.0262), (-0.1200, -0.0262), (-0.1150, -0.0292),
                                         (-0.1200, -0.0338), (-0.1340, -0.0326), (-0.1560, -0.0300)], 0.0012, 2),
                   width=0.0024, loc=(-W / 2 - 0.0008, 0, 0), mat='metal', bevel=0.0003, round=0.0007)
    boxes(b, "ss_ribs", [((0.0010, 0.0009, 0.0052), (-W / 2 - 0.0022, -0.1195 - k * 0.0023, -0.0298))
                         for k in range(5)], mat='metal', bevel=0.0002)
    b.cyl("ss_pin", 0.0024, 0.0026, (-W / 2 - 0.0010, -0.1520, -0.0281), axis='X', mat='bare', segs=14)

    # --- takedown lever (left) and its latch button (right)
    b.profile("takedown", fillet([(-0.0790, -0.0272), (-0.0640, -0.0272), (-0.0612, -0.0308), (-0.0640, -0.0346),
                                  (-0.0790, -0.0346)], 0.0012, 2), width=0.0024, loc=(-W / 2 - 0.0006, 0, 0),
              mat='metal', bevel=0.0003, round=0.0007)
    boxes(b, "td_ribs", [((0.0008, 0.0008, 0.0056), (-W / 2 - 0.0020, -0.0655 - k * 0.0021, -0.0309))
                         for k in range(4)], mat='metal', bevel=0.0002)
    b.tube("td_fence", 0.0052, 0.0036, 0.0016, (W / 2, -0.0715, -0.0309), axis='X', mat='primary', segs=16)
    b.cyl("td_button", 0.0032, 0.0026, (W / 2 + 0.0002, -0.0715, -0.0309), axis='X', mat='metal', segs=16,
          bevel=0.0005)

    # --- magazine release: knurled button in a fence, left, behind the trigger guard
    mr = G3(0.0215, 0.0125)
    b.tube("mr_fence", 0.0060, 0.0046, 0.0024, (-W / 2 - 0.0002, mr[1], mr[2]), axis='X', mat='primary', segs=16)
    mb = b.cyl("mag_rel", 0.0042, 0.0038, (-W / 2 - 0.0008, mr[1], mr[2]), axis='X', mat='metal', segs=16,
               bevel=0.0005)
    b.cut(mb, boxes(b, "mr_grv", [((0.0014, 0.0100, 0.0007), (-W / 2 - 0.0027, mr[1], mr[2] + dz))
                                  for dz in (-0.0020, 0.0, 0.0020)]))
    b.cyl("mag_rel_r", 0.0028, 0.0012, (W / 2 - 0.0001, mr[1], mr[2]), axis='X', mat='bare', segs=14, bevel=0.0003)

    # --- grip-panel bushings (visible when no panels are fitted) and frame screws
    cyls(b, "bushings", [(0.0030, 0.0252, G3(t, -0.0020), 'X') for t in (0.0520, 0.1180)], mat='bare', segs=12)
    for sx in (1, -1):
        b.screw("fr_scr%d" % sx, (sx * (W / 2 - 0.0001), -0.0160, -0.0300), axis='X' if sx > 0 else '-X',
                r=0.0020, height=0.0010, kind='hex')

    # --- markings
    b.text("maker", "KORVUS ARMS", 0.0034, (W / 2 - 0.0005, -0.0400, -0.0300), side='right')
    b.text("model", "TALON M50", 0.0036, (-W / 2 + 0.0005, -0.0370, -0.0300), side='left')
    xloft(b, "serial_plate", [dict(y=0.0, w=0.0250, h=0.0056, r=0.0012), dict(y=0.0008, w=0.0246, h=0.0052, r=0.0010)],
          (W / 2 - 0.0003, -0.1240, -0.0335), side=1, mat='metal')
    b.text("serial", "KT50-02719", 0.0021, (W / 2 + 0.0005, -0.1240, -0.0335), side='right')
    b.text("cal", ".50 KM", 0.0026, (W / 2 - 0.0001, -0.1650, -0.0290), side='right')

    # hidden firing-pin block = anim_bolt (the slide itself is the moving part)
    b.box("striker_blk", (0.0060, 0.0120, 0.0030), (0, -0.2000, -0.0240), mat='metal', node='anim_bolt')

    # --- sockets & fx
    b.socket("slide", (0, 0, 0), slot="slide", tags=["magnum"], default="magnum_slide_std")
    b.socket("barrel", (0, BREECH, 0), slot="barrel", tags=["magnum"], default="magnum_barrel_6")
    b.socket("magazine", (0, MAGP[0], MAGP[1]), slot="magazine", tags=["magnum"], rot=(-RAKE, 0, 0),
             default="magnum_mag_7")
    b.socket("grip", (0, MAGP[0], MAGP[1]), slot="grip", tags=["magnum"], rot=(-RAKE, 0, 0),
             default="magnum_grip_rubber")
    b.socket("accessory", (0, -0.0400, DUST_BOT - 0.0090), slot="accessory", tags=["pistol_rail"],
             rot=(0, 180, 0), default="acc_light_compact")
    b.fx("eject", (0.0170, BREECH - 0.0220, 0.0080))
    b.fx("sight", (0, (REAR_SIGHT_Y + 0.0) / 2, SIGHT_Z))
    b.fx("hand_r", G3(0.0830, -0.0030), rot=(-RAKE, 0, 0))
    b.fx("hand_l", G3(0.0850, 0.0300))


# ============================================================================ SLIDES
SLIDE_PROPS = dict(reciprocates=True, travel=0.045)


def _slide(b, light=False, optic_default=None, mark="TALON M50"):
    R, T, B, W = SL_REAR, SL_TOP, SL_BOT, SL_W
    BF = BREECH - 0.0004
    full = tsec(W, SL_WT, B, SL_SH, T, c=0.0018)
    body = ploft(b, "slide", [(R, tsec(W - 0.0030, SL_WT - 0.0024, B + 0.0010, SL_SH, T - 0.0014, c=0.0018)),
                              (R + 0.0032, full), (BF, full)], mat='metal', bevel=0.0006)
    # front tray: runs under the fixed barrel to the muzzle end of the frame
    def rsec(w, zb, zt, c=0.0018):
        h = w / 2
        return [(-h + c, zb), (h - c, zb), (h, zb + c), (h, zt - c * 0.5), (h - c * 0.5, zt), (-h + c * 0.5, zt),
                (-h, zt - c * 0.5), (-h, zb + c)]
    tray = ploft(b, "tray", [(BF - 0.0020, rsec(W, B, TRAY_TOP)), (-0.0090, rsec(W, B, TRAY_TOP)),
                             (-0.0015, rsec(W - 0.0016, B + 0.0006, TRAY_TOP, 0.0024)),
                             (0.0, rsec(W - 0.0050, B + 0.0020, TRAY_TOP - 0.0006, 0.0030))], mat='metal', bevel=0.0006)
    # long relief step along the tray flanks
    b.cut(tray, prisms(b, "tray_step", [(stad_pts(0.112, 0.0020), 0.0014, (sx * W / 2, -0.0700, B + 0.0034), (0, 0, 0))
                                        for sx in (1, -1)]))
    # twin recoil-spring guide rods showing at the nose
    cyls(b, "rod_ends", [(0.0027, 0.0030, (sx * 0.0078, -0.0012, -0.0150), 'Y') for sx in (1, -1)], mat='bare',
         segs=14, bevel=0.0004)
    b.cut(tray, cyls(b, "rod_holes", [(0.0036, 0.0060, (sx * 0.0078, 0.0, -0.0150), 'Y') for sx in (1, -1)], segs=14))

    # ejection port: open to the top right and forward to the breech, with the rotary bolt in it
    PL = 0.0400
    b.cut(body, b.box("port", (0.0240, PL + 0.010, 0.0320), (0.0090, BREECH - PL / 2 + 0.005, 0.0150), bevel=0))
    bolt = b.lathe("bolt", [(BREECH - PL - 0.004, 0.0084), (BREECH - 0.0100, 0.0084), (BREECH - 0.0092, 0.0076),
                            (BREECH - 0.0070, 0.0076), (BREECH - 0.0062, 0.0088), (BREECH - 0.0012, 0.0088),
                            (BREECH - 0.0006, 0.0080)], mat='bare', segs=24)
    b.cut(bolt, boxes(b, "lug_gaps", [((0.0050, 0.0064, 0.0050), (0.0088 * math.cos(a), BREECH - 0.0034,
                                                                  0.0088 * math.sin(a)), (0, -math.degrees(a), 0))
                                      for a in [math.radians(d) for d in (30, 90, 150, 210, 270, 330)]]))
    b.box("extractor", (0.0020, 0.0150, 0.0034), (0.0084, BREECH - 0.0190, 0.0030), mat='metal', bevel=0.0005)
    b.box("bolt_floor", (0.0200, PL, 0.0020), (0.0050, BREECH - PL / 2, -0.0088), mat='metal', bevel=0)

    # rear cocking serrations: deep raked slots on the flanks
    ser = []
    for sx in (1, -1):
        for k in range(10):
            ser.append((stad_pts(0.0205, 0.0015, 3), 0.0030, (sx * W / 2, R + 0.0080 + k * 0.0034, -0.0085), (100, 0, 0)))
    b.cut(body, prisms(b, "serr", ser))
    # lower flank step under the port / along the rear block
    b.cut(body, prisms(b, "blk_step", [(stad_pts(0.034, 0.0020, 3), 0.0014, (sx * W / 2, BREECH - 0.0190, B + 0.0034),
                                        (0, 0, 0)) for sx in (1, -1)]))

    (mx, mz), ang = slant(W, SL_WT, SL_SH, T)
    if not light:
        # optic cut: milled deck with screw and recoil-boss holes
        b.cut(body, prisms(b, "optic_cut", [(rrect_pts(0.0325, 0.0230, 0.0030), 0.0080, (0, OPTIC_Y, OPTIC_Z + 0.0040),
                                             (0, 90, 0))]))
        b.cut(body, cyls(b, "optic_holes", [(0.0013, 0.006, (0, OPTIC_Y + dy, OPTIC_Z), 'Z') for dy in (-0.010, 0.010)]
                         + [(0.0016, 0.003, (sx * 0.0060, OPTIC_Y + dy, OPTIC_Z), 'Z') for sx in (1, -1)
                            for dy in (-0.0135, 0.0135)]))
        optic_z = OPTIC_Z
    else:
        # raised serrated rib along the top, ports through the slanted faces, windows in the tray flanks
        rib = b.loft("rib", [dict(y=R + 0.0140, w=0.0130, h=0.0030, z=T + 0.0006, r=0.0006),
                             dict(y=R + 0.0165, w=0.0158, h=0.0044, z=T + 0.0003, r=0.0008),
                             dict(y=BREECH - PL - 0.0050, w=0.0158, h=0.0044, z=T + 0.0003, r=0.0008),
                             dict(y=BREECH - PL - 0.0020, w=0.0130, h=0.0030, z=T + 0.0006, r=0.0006)],
                     mat='metal', segs=2, interp=0, bevel=0.0003)
        b.cut(rib, boxes(b, "rib_serr", [((0.0180, 0.0010, 0.0010), (0, R + 0.0200 + k * 0.0026, T + 0.0025))
                                         for k in range(10)]))
        b.cut(body, prisms(b, "top_ports", [(stad_pts(0.0082, 0.0044), 0.0080, (sx * mx, R + 0.0190 + k * 0.0105, mz),
                                             (0, -sx * ang, 0)) for sx in (1, -1) for k in range(3)]))
        b.cut(tray, prisms(b, "windows", [(stad_pts(0.0200, 0.0050, 4), 0.0070, (sx * W / 2, -0.1150 + k * 0.0265, -0.0142),
                                           (0, 0, 0)) for sx in (1, -1) for k in range(4)]))
        cyls(b, "springs", [(0.0030, 0.1150, (sx * 0.0078, -0.0700, -0.0150), 'Y') for sx in (1, -1)], mat='bare',
             segs=10)
        optic_z = T + 0.0025

    # firing-pin retainer plate at the rear and the firing pin
    b.loft("rear_plate", [dict(y=R - 0.0008, w=0.0130, h=0.0150, z=0.0040, r=0.0022),
                          dict(y=R + 0.0006, w=0.0138, h=0.0158, z=0.0040, r=0.0025)], mat='metal', segs=4, interp=1)
    b.cyl("fpin", 0.0019, 0.0016, (0, R - 0.0010, 0.0010), mat='bare', segs=12)
    # rear sight: dovetailed blade, U notch, serrated face, twin dots
    rs = b.profile("rear_sight", [(R + 0.0020, T - 0.0008), (R + 0.0130, T - 0.0008), (R + 0.0124, SIGHT_TOP - 0.0010),
                                  (R + 0.0112, SIGHT_TOP), (R + 0.0020, SIGHT_TOP)], width=0.0178, mat='metal',
                   bevel=0.0002, round=0.0016)
    b.cut(rs, prisms(b, "notch", [(stad_pts(0.010, 0.0034), 0.030, (0, R + 0.0075, SIGHT_TOP + 0.0025), (90, 0, 90))]))
    b.cut(rs, boxes(b, "rs_serr", [((0.0190, 0.0005, 0.0005), (0, R + 0.0020, T + 0.0018 + k * 0.0011), (45, 0, 0))
                                   for k in range(4)]))
    cyls(b, "rs_dots", [(0.0008, 0.0008, (sx * 0.0050, R + 0.0018, SIGHT_TOP - 0.0022), 'Y') for sx in (1, -1)],
         mat='bare', segs=10)
    # markings
    b.text("mark", mark, 0.0036, (-W / 2, BREECH - 0.0230, -0.0070), side='left')
    if not light:
        b.text("cal", ".50 KM MAGNUM", 0.0030, (W / 2, -0.0620, -0.0128), side='right')
        b.text("maker", "KORVUS", 0.0030, (-W / 2, -0.0620, -0.0128), side='left')
    b.socket("optic", (0, OPTIC_Y, optic_z), slot="optic", tags=["micro"], default=optic_default)
    b.fx("sight", (0, (REAR_SIGHT_Y + 0.0) / 2, SIGHT_Z))


@part(id="magnum_slide_std", name="Talon Heavy Slide", slot="slide", fits=["magnum"], props=SLIDE_PROPS,
      desc="Full-weight steel slide with an optic cut, deep cocking serrations and a rotary bolt.")
def magnum_slide_std(b):
    _slide(b, optic_default="opt_micro_dot")


@part(id="magnum_slide_light", name="Talon Vented Slide", slot="slide", fits=["magnum"], props=SLIDE_PROPS,
      mods=dict(fireRate=0.08, adsTime=-0.06, mobility=0.02, recoil=0.07, spread=0.05),
      desc="Lightened slide with top ports, flank windows and a serrated rib: cycles faster, kicks harder.")
def magnum_slide_light(b):
    _slide(b, light=True, mark="TALON M50 V")


# ============================================================================ BARRELS
def _barrel(b, L, wt=0.0125, mark=".50 KM", glare=True, flutes=False, rail=None, brake=False):
    ZB, ZT, W = B_ZB, B_ZT, B_W
    ZS = 0.0005
    s_ch = tsec(W, SL_WT - 0.0006, ZB, SL_SH, ZT + 0.0003)
    s_mn = tsec(W, wt, ZB, ZS, ZT)
    body = ploft(b, "barrel", [(0.0, s_ch), (0.0340, s_ch), (0.0400, s_mn), (L - 0.0050, s_mn),
                               (L, tsec(W - 0.0024, wt - 0.0016, ZB + 0.0010, ZS + 0.0004, ZT - 0.0010, c=0.0022))],
                 mat='metal', bevel=0.0006)
    b.cut(body, b.cyl("crown", 0.0098, 0.0030, (0, L, 0), segs=24, bevel=0))
    b.cut(body, b.cyl("bore", 0.0064, 0.0500, (0, L - 0.020, 0), segs=20, bevel=0))
    b.cut(body, b.cyl("chamber", 0.0071, 0.0300, (0, 0.0, 0), segs=20, bevel=0))
    b.tube("liner", 0.0082, 0.0064, 0.0020, (0, L - 0.0024, 0), mat='bare', segs=24, bevel=0.0003)
    (mx, mz), ang = slant(W, wt, ZS, ZT)
    if glare:   # anti-glare serrations across the top flat
        n = int((L - 0.070) / 0.0030)
        b.cut(body, boxes(b, "glare", [((wt + 0.004, 0.0012, 0.0012), (0, 0.0460 + k * 0.0030, ZT)) for k in range(n)]))
    if flutes:  # long flutes down both slanted faces
        b.cut(body, prisms(b, "flutes", [(stad_pts(L - 0.090, 0.0056), 0.0034, (sx * mx, (L + 0.030) / 2, mz),
                                          (0, -sx * ang, 0)) for sx in (1, -1)]))
        b.cut(body, prisms(b, "flank_grv", [(stad_pts(L - FRONT - 0.014, 0.0020), 0.0016,
                                             (sx * W / 2, (L + FRONT) / 2 - 0.001, -0.0040), (0, 0, 0))
                                            for sx in (1, -1)]))
    if brake:   # integral brake: transverse ports through the slanted faces behind the muzzle
        for sx in (1, -1):
            b.cut(body, prisms(b, "brake%d" % sx, [(rrect_pts(0.0042, 0.0120, 0.0016, 3), 0.0110,
                                                     (sx * mx, L - 0.0260 - k * 0.0074, mz), (0, -sx * ang, 0))
                                                    for k in range(4)]))
    # chamber cross-pin, gas port plug
    b.cyl("ch_pin", 0.0019, W + 0.0012, (0, 0.0170, -0.0030), axis='X', mat='bare', segs=12, bevel=0.0002)
    # gas block: continues the slide line under the muzzle end, ahead of the frame
    G0 = FRONT + 0.0008

    def rsec(w, zb, zt, c=0.0020):
        h = w / 2
        return [(-h + c, zb), (h - c, zb), (h, zb + c), (h, zt), (-h, zt), (-h, zb + c)]
    gb = ploft(b, "gas_block", [(G0, rsec(W - 0.0006, SL_BOT + 0.0003, ZB + 0.0020)),
                                (L - 0.0075, rsec(W - 0.0006, SL_BOT + 0.0003, ZB + 0.0020)),
                                (L - 0.0040, rsec(W - 0.0040, SL_BOT + 0.0022, ZB + 0.0020, 0.0030))],
               mat='metal', bevel=0.0005)
    b.cyl("gas_plug", 0.0040, 0.0024, (0, L - 0.0036, -0.0150), mat='bare', segs=6, bevel=0.0004)
    if L - G0 > 0.040:    # long gas block: lightening slots and a clamp screw
        n = int((L - G0 - 0.020) / 0.0170)
        b.cut(gb, prisms(b, "gb_slots", [(stad_pts(0.0120, 0.0040), 0.0060, (sx * (W / 2 - 0.0003), G0 + 0.0130 + k * 0.0170,
                                                                          -0.0150), (0, 0, 0))
                                         for sx in (1, -1) for k in range(n)]))
    b.screw("gb_scr", (W / 2 - 0.0004, L - 0.0105, -0.0096 if L - G0 > 0.040 else -0.0150), axis='X', r=0.0017,
            height=0.0008, kind='hex')
    # front sight: ramped blade with a high-visibility insert
    fy = L - 0.0120
    b.profile("front_sight", [(fy - 0.0085, ZT - 0.0006), (fy + 0.0050, ZT - 0.0006), (fy + 0.0032, SIGHT_TOP),
                              (fy - 0.0030, SIGHT_TOP)], width=0.0040, mat='metal', bevel=0.0002, round=0.0010)
    b.cyl("fs_dot", 0.0010, 0.0008, (0, fy - 0.0040, SIGHT_TOP - 0.0020), mat='accent', segs=10, rot=(0, 0, 0))
    if rail:
        y0, ln = rail
        b.loft("rail_seat", [dict(y=y0 - 0.006, w=wt - 0.002, h=0.0020, z=ZT + 0.0006, r=0.0006),
                             dict(y=y0 - 0.001, w=wt + 0.0020, h=0.0036, z=ZT + 0.0002, r=0.0008),
                             dict(y=y0 + ln + 0.001, w=wt + 0.0020, h=0.0036, z=ZT + 0.0002, r=0.0008),
                             dict(y=y0 + ln + 0.006, w=wt - 0.002, h=0.0020, z=ZT + 0.0006, r=0.0006)],
               mat='metal', segs=2, interp=0, bevel=0.0003)
        b.rail("top_rail", ln, (0, y0, ZT - 0.0005))
        for k in range(3):
            b.screw("rail_scr%d" % k, (0, y0 + 0.0152 + k * (ln - 0.030) / 2, ZT + 0.0050), axis='Z', r=0.0020,
                    height=0.0005, kind='torx')
        b.socket("optic_front", (0, y0 + ln * 0.42, ZT + 0.0090), slot="optic", tags=["pic"], default=None)
    b.text("mark", mark, 0.0030, (W / 2, 0.0900, -0.0040), side='right')
    b.text("proof", "KA", 0.0026, (-W / 2, 0.0500, -0.0040), side='left')
    b.fx("muzzle", (0, L, 0))


@part(id="magnum_barrel_6", name='6" Talon Barrel', slot="barrel", fits=["magnum"],
      desc="Standard six-inch fixed barrel with the triangular Talon profile and a ramped front sight.")
def magnum_barrel_6(b):
    _barrel(b, 0.152, mark=".50 KM")


@part(id="magnum_barrel_8", name='8" Long Barrel', slot="barrel", fits=["magnum"],
      mods=dict(range=0.12, velocity=0.06, spread=-0.08, recoil=-0.03, adsTime=0.09, mobility=-0.03),
      desc="Fluted eight-inch barrel with an extended gas block: more reach, slower to bring up.")
def magnum_barrel_8(b):
    _barrel(b, 0.203, mark=".50 KM  L8", flutes=True)


@part(id="magnum_barrel_10", name='10" Hunter Barrel', slot="barrel", fits=["magnum"],
      mods=dict(range=0.24, velocity=0.10, spread=-0.14, recoil=-0.08, adsTime=0.17, mobility=-0.07, loudness=0.08),
      desc="Ten-inch hunting barrel with an integral scope rail and a ported muzzle: carbine reach, nose-heavy.")
def magnum_barrel_10(b):
    _barrel(b, 0.254, wt=0.0150, mark=".50 KM  HUNTER", glare=False, rail=(0.0520, 0.150), brake=True)


# ============================================================================ MAGAZINES
_CASE = [(-0.0205, 0.0064), (-0.0200, 0.0067), (-0.0194, 0.0067), (-0.0191, 0.0058), (-0.0184, 0.0058),
         (-0.0178, 0.0068), (0.0110, 0.0067), (0.0125, 0.0066)]
_BULLET = [(0.0124, 0.0063), (0.0150, 0.0062), (0.0180, 0.0052), (0.0198, 0.0040), (0.0205, 0.0036), (0.0205, 0.0022)]
MAG_W, MAG_D = 0.0176, 0.0456


def _round(b, i, t):
    nm = "round_%d" % i
    loc = (0, 0.0005, -t)
    b.lathe("case%d" % i, _CASE, loc=loc, rot=(RAKE, 0, 0), mat='brass', segs=14, node=nm)
    b.lathe("bullet%d" % i, _BULLET, loc=loc, rot=(RAKE, 0, 0), mat='copper', segs=14, node=nm)


def _mag_body(b, L, holes):
    """Single-stack steel tube from the feed lips down to z = -L; local +Y = forward (grip space)."""
    body = b.loft("mag_body", [dict(y=0.0150, w=MAG_W - 0.0010, h=MAG_D - 0.0016, z=0.0005, rt=0.0040, rb=0.0028),
                               dict(y=0.0240, w=MAG_W, h=MAG_D, z=0.0005, rt=0.0045, rb=0.0030),
                               dict(y=L, w=MAG_W, h=MAG_D, z=0.0005, rt=0.0045, rb=0.0030)],
                  rot=LOC_ROT, mat='metal', segs=5, interp=1)
    # pressed side ribs and witness holes with brass showing through
    cuts = [(stad_pts(L - 0.050, 0.0028), 0.0014, (sx * MAG_W / 2, 0.0070, -(L + 0.034) / 2), (90, 0, 0))
            for sx in (1, -1)]
    b.cut(body, prisms(b, "ribs", cuts))
    hl, br = [], []
    for k in range(holes):
        z = -0.0370 - k * 0.0135
        for sx in (1, -1):
            hl.append((0.0019, 0.0050, (sx * MAG_W / 2, -0.0125, z), 'X'))
        br.append((0.0018, MAG_W - 0.0016, (0, -0.0125, z), 'X'))
    b.cut(body, cyls(b, "witness", hl, segs=10))
    cyls(b, "witness_brass", br, mat='brass', segs=10)
    # back-spine seam and front rib
    b.box("spine", (0.0060, 0.0016, L - 0.030), (0, -MAG_D / 2 + 0.0002, -(L + 0.026) / 2), mat='metal', bevel=0.0005)
    # feed lips: slanted to hold the rounds level with the bore
    tn = math.tan(_R)
    for sx in (1, -1):
        b.profile("lip%d" % sx, [(-0.0220, -0.0200), (0.0226, -0.0200), (0.0226, -0.0080), (0.0100, 0.0010 + 0.010 * tn),
                                 (-0.0220, 0.0010 - 0.022 * tn)], width=0.0016, loc=(sx * (MAG_W / 2 - 0.0012), 0, 0),
                  mat='metal', bevel=0.0002, round=0.0005)
    b.box("lip_back", (MAG_W - 0.0020, 0.0016, 0.0170), (0, -0.0215, -0.0120), mat='metal', bevel=0.0003)
    b.box("follower", (0.0100, 0.0340, 0.0030), (0, 0.0, -0.0270), rot=(RAKE, 0, 0), mat='secondary', bevel=0.0006)
    _round(b, 0, 0.0055)
    _round(b, 1, 0.0190)


def _baseplate(b, L, y0, y1, w, h=0.0070, mat='metal'):
    bp = b.loft("baseplate", [dict(y=y0, w=w - 0.0020, h=h - 0.0010, z=-L - h / 2 + 0.0010, r=0.0020),
                              dict(y=y0 + 0.0040, w=w, h=h, z=-L - h / 2 + 0.0010, r=0.0022),
                              dict(y=y1 - 0.0050, w=w, h=h, z=-L - h / 2 + 0.0010, r=0.0022),
                              dict(y=y1 + 0.0030, w=w - 0.0030, h=h + 0.0014, z=-L - h / 2 + 0.0004, rt=0.0012,
                                   rb=0.0034)], mat=mat, segs=4, interp=2)
    b.cut(bp, prisms(b, "bp_grv", [(stad_pts((y1 - y0) * 0.6, 0.0018), 0.0014, (sx * w / 2, (y0 + y1) / 2,
                                                                                -L - h / 2 + 0.0010), (0, 0, 0))
                                   for sx in (1, -1)]))
    b.cyl("bp_button", 0.0030, 0.0012, (0, y0 + 0.0120, -L - h + 0.0006), axis='Z', mat='bare', segs=16, bevel=0.0003)
    b.text("bp_mark", ".50", 0.0030, (w / 2, (y0 + y1) / 2 + 0.014, -L - h / 2 + 0.0010), side='right')
    return bp


MAG_L = GRIP_BOT + 0.0010


@part(id="magnum_mag_7", name="7rd Magazine", slot="magazine", fits=["magnum"],
      props=dict(magSize=7, reloadTime=1.7, visibleRounds=2),
      desc="Flush single-stack steel magazine holding seven .50 KM rounds.")
def magnum_mag_7(b):
    _mag_body(b, MAG_L, 5)
    _baseplate(b, MAG_L, -0.0345, 0.0295, 0.0262)


@part(id="magnum_mag_9", name="9rd Extended Magazine", slot="magazine", fits=["magnum"],
      props=dict(magSize=9, reloadTime=1.85, visibleRounds=2), mods=dict(adsTime=0.04, mobility=-0.02),
      desc="Nine-round magazine with a grooved polymer extension that lengthens the grip.")
def magnum_mag_9(b):
    L = MAG_L + 0.0290
    _mag_body(b, L, 7)
    sl = b.loft("sleeve", [gsec(GRIP_BOT + 0.0002, 0.0288, -0.0342, 0.0262, 0.006, 0.009),
                           gsec(MAG_L + 0.0050, 0.0296, -0.0348, 0.0300, 0.008, 0.011),
                           gsec(MAG_L + 0.0180, 0.0296, -0.0346, 0.0304, 0.008, 0.011),
                           gsec(L, 0.0290, -0.0340, 0.0296, 0.008, 0.011)], rot=LOC_ROT, mat='secondary', segs=6,
                interp=2)
    b.cut(sl, prisms(b, "sleeve_grv", [(stad_pts(0.044, 0.0018), 0.0024, (sx * 0.0150, -0.0030, -MAG_L - 0.0080 - k * 0.0046),
                                        (0, 0, 0)) for k in range(4) for sx in (1, -1)]))
    b.cut(sl, boxes(b, "sleeve_fr", [((0.020, 0.0030, 0.0014), (0, 0.0296, -MAG_L - 0.0080 - k * 0.0046))
                                     for k in range(4)]))
    _baseplate(b, L, -0.0362, 0.0302, 0.0296, h=0.0080, mat='rubber')


# ============================================================================ GRIP PANELS
# grip-local space: y = s (forward of the grip axis), z = -t (down the axis). Both panels are one pillowed
# profile through the frame's grip core; the core's front and back straps stay exposed.
P_T0R, P_T0F, P_T1 = 0.0395, 0.0283, 0.1285
P_SR, P_SF = -0.0240, 0.0190


def _panel_blank(b, mat, round_=0.0048, w=PANEL_W):
    pts = [(P_SR, -P_T0R), (P_SF, -P_T0F), (P_SF + 0.0006, -P_T1), (P_SR - 0.0006, -P_T1)]
    pn = b.profile("panels", fillet(pts, [0.004, 0.004, 0.006, 0.006], 4), width=w, mat=mat, bevel=0.0,
                   round=round_)
    return pn


def _split(b, pn):
    """Remove the middle of a through-profile so it becomes a left and a right panel lying on the grip core."""
    return b.cut(pn, b.box("core_gap", (0.0224, 0.080, 0.140), (0, 0.0, -0.080), bevel=0))


def _panel_screws(b, w, kind, esc=True):
    for sx in (1, -1):
        for t in (0.0520, 0.1180):
            if esc:
                b.cyl("esc%d_%d" % (sx, int(t * 1e3)), 0.0042, 0.0012, (sx * (w / 2 - 0.0002), -0.0020, -t), axis='X',
                      mat='bare', segs=16, bevel=0.0004)
            b.screw("scr%d_%d" % (sx, int(t * 1e3)), (sx * (w / 2 + (0.0003 if esc else -0.0002)), -0.0020, -t),
                    axis='X' if sx > 0 else '-X', r=0.0030, height=0.0010, kind=kind)


@part(id="magnum_grip_rubber", name="Finger-Groove Rubber Grip", slot="grip", fits=["magnum"],
      desc="Wrap-around rubber grip with finger grooves and a ribbed palm swell; the factory fit.")
def magnum_grip_rubber(b):
    W = 0.0356
    # one wrap-around sleeve: sides and back strap from under the frame, front strap with three finger
    # grooves from below the trigger guard
    wk = [(0.0385, 0.0188, -0.0346, 0.0320, 0.004, 0.011), (0.0450, 0.0192, -0.0352, 0.0344, 0.005, 0.012),
          (0.0575, 0.0196, -0.0358, 0.0356, 0.005, 0.013), (0.0635, 0.0292, -0.0361, 0.0360, 0.010, 0.013),
          (0.0715, 0.0286, -0.0362, 0.0362, 0.011, 0.013), (0.0810, 0.0312, -0.0362, 0.0360, 0.011, 0.013),
          (0.0915, 0.0286, -0.0360, 0.0358, 0.011, 0.013), (0.1020, 0.0312, -0.0358, 0.0356, 0.011, 0.013),
          (0.1125, 0.0288, -0.0354, 0.0354, 0.011, 0.012), (0.1230, 0.0310, -0.0350, 0.0350, 0.011, 0.012),
          (0.1305, 0.0298, -0.0344, 0.0326, 0.009, 0.011)]
    wrap = b.loft("wrap", [gsec(*k) for k in wk], rot=LOC_ROT, mat='rubber', segs=6, interp=3)
    # horizontal ribs on the palm swell, a recessed medallion, back-strap grooves
    b.cut(wrap, prisms(b, "ribs", [(stad_pts(0.0300, 0.0016), 0.0030, (sx * (W / 2 + 0.0002), -0.0075, -0.0585 - k * 0.0040),
                                    (0, 0, 0)) for sx in (1, -1) for k in range(16) if not 4 <= k <= 6]))
    b.cut(wrap, b.box("core_gap", (0.0224, 0.0590, 0.140), (0, -0.0030, -0.080), bevel=0))
    b.cut(wrap, boxes(b, "back_grv", [((0.0200, 0.0030, 0.0013), (0, -0.0362, -0.0520 - k * 0.0042))
                                      for k in range(18)]))
    for sx in (1, -1):
        b.cyl("medal%d" % sx, 0.0056, 0.0014, (sx * (W / 2 + 0.0006), -0.0075, -0.0785), axis='X', mat='bare',
              segs=20, bevel=0.0004)
        b.text("medal_k%d" % sx, "K", 0.0044, (sx * (W / 2 + 0.0013), -0.0075, -0.0785),
               side='right' if sx > 0 else 'left')
        b.screw("scr%d" % sx, (sx * (W / 2 + 0.0002), -0.0020, -0.1210), axis='X' if sx > 0 else '-X', r=0.0026,
                height=0.0010, kind='hex')


@part(id="magnum_grip_walnut", name="Checkered Walnut Panels", slot="grip", fits=["magnum"],
      mods=dict(adsTime=-0.03, mobility=0.01, recoil=0.04),
      desc="Slim oiled-walnut panels with hand-cut checkering: quick in the hand, harder on it.")
def magnum_grip_walnut(b):
    W = PANEL_W - 0.0010
    _split(b, _panel_blank(b, 'wood', w=W))
    st = []
    step = 0.0026
    row = 0
    t = 0.0580
    while t <= 0.1140:
        s = -0.0180 + (step / 2 if row % 2 else 0.0)
        while s <= 0.0135:
            # diamond-shaped field: clipped corners
            u, v = (s + 0.0022) / 0.0170, (t - 0.0860) / 0.0310
            if abs(u) * 0.55 + abs(v) * 0.75 <= 0.95:
                for sx in (1, -1):
                    st.append(((sx * W / 2, s, -t), (sx, 0, 0), (0, 1, 1)))
            s += step
        t += step / 2
        row += 1
    studs(b, "checker", st, half=0.0011, top=0.0003, h=0.0007, mat='wood')
    _panel_screws(b, W, 'slot', esc=True)


@part(id="magnum_grip_g10", name="Machined Alloy Panels", slot="grip", fits=["magnum"],
      mods=dict(spread=-0.04, recoil=-0.02, adsTime=0.03, mobility=-0.01),
      desc="Thick machined-alloy panels with a crosshatch texture and thumb scallops: a locked-in, heavier hold.")
def magnum_grip_g10(b):
    W = PANEL_W + 0.0012
    pn = _panel_blank(b, 'primary', round_=0.0034, w=W)
    # crosshatch: two groove directions, cut one after the other
    for d, ang in enumerate((38, -38)):
        b.cut(pn, boxes(b, "hatch%d" % d, [((0.0026, 0.0014, 0.120), (sx * W / 2, -0.0850 + k * 0.0060, -0.0850),
                                           (ang, 0, 0)) for sx in (1, -1) for k in range(29)]))
    _split(b, pn)
    # smooth border pads around the screws
    for sx in (1, -1):
        for t in (0.0520, 0.1180):
            b.cyl("pad%d_%d" % (sx, int(t * 1e3)), 0.0052, 0.0016, (sx * (W / 2 - 0.0006), -0.0020, -t), axis='X',
                  mat='primary', segs=20, bevel=0.0005)
    _panel_screws(b, W + 0.0004, 'torx', esc=False)
    for sx in (1, -1):
        b.box("inlay%d" % sx, (0.0010, 0.0140, 0.0022), (sx * (W / 2 - 0.0002), -0.0020, -0.0850), mat='accent',
              bevel=0.0003)
