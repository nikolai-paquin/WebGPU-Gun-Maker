"""Laser rifle platform (group `laser`): the Helion LR-4 service laser (fictional), fed by MW-2 power cells.

A service rifle built around a beam generator: no barrel, an EMITTER assembly instead (slot `barrel`), a shroud /
radiator around it (slot `handguard`) and a power cell in a well ahead of the trigger guard (slot `magazine`).

Receiver layout (receiver space, origin = beam axis at the receiver front face, body to -Y):
    upper    y [-0.296, 0]  z [-0.022, 0.0265], 42 mm wide, rail top surface z = 0.036
    lower    y [-0.296, 0]  36 mm wide; flat grip seat z = -0.040 for y [-0.288, -0.152]
    well     cell centre y = -0.105, 31.6 x 71.6 mm opening, mouth at z = -0.058; cell socket (0, -0.105, -0.021)
    guard    y [-0.2115, -0.150], bottom z = -0.067;  ar_grip socket (0, -0.220, -0.040)
    stock    socket (0, -0.300, 0) on the steel end plate (43 mm wide, z [-0.034, 0.0265])
    front    collar 45 mm wide, z [-0.0295, 0.026]; shrouds are 46 mm wide, z [-0.030, 0.0265], cavity radius 19 mm
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

UW, UT, UB = 0.042, 0.0265, -0.022
UZ, UH = (UT + UB) / 2, UT - UB
RAIL_TOP = 0.036
BODY_L = 0.300
LW = 0.036
FLAT = -0.040
CELL_Y, CELL_Z = -0.105, -0.021
CELL_W, CELL_D = 0.0300, 0.0700
WELL_BOT = -0.058
GRIP = (0, -0.220, FLAT)
# stock interface
SI_W, SI_T, SI_B = 0.043, 0.0265, -0.034
SI_Z, SI_H = (SI_T + SI_B) / 2, SI_T - SI_B
# shroud envelope
HG_W, HG_T, HG_B = 0.046, 0.0265, -0.030
HG_L = 0.135
CAV_R = 0.019
RT = 0.010          # top corner radius shared by the housing, collar, end plate, stock bases and shrouds


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r=0.004, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def T(y, w, h, top, r=0.004, rt=None, rb=None):
    """Section whose TOP edge is at z = top."""
    return dict(y=y, w=w, h=h, r=r, z=top - h / 2, x=0.0, rt=rt, rb=rb)


def _vloft(b, name, secs, loc=(0, 0, 0), **kw):
    """Loft running along world Z (bottom to top). secs: (z, w, d, r[, yo])."""
    out = []
    for s in secs:
        z, w, d, r = s[:4]
        yo = s[4] if len(s) > 4 else 0.0
        out.append(dict(y=z, w=w, h=d, r=r, z=-yo))
    return b.loft(name, out, loc=loc, rot=(90, 0, 0), **kw)


def _fillet(pts, r, n=3):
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


def _rect(y0, y1, z0, z1, r=0.002):
    return _fillet([(y0, z0), (y1, z0), (y1, z1), (y0, z1)], r, 2)


def _boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Several boxes in ONE mesh. items = [(size, loc[, rot])]"""
    bm = bmesh.new()
    for it in items:
        size, loc = it[0], it[1]
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        vs = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _cyls(b, name, items, axis='X', mat='metal', segs=12, bevel=0.0, node=None):
    """Several cylinders in one mesh. items = [(r, length, loc[, rot])]"""
    bm = bmesh.new()
    for it in items:
        r, length, loc = it[0], it[1], it[2]
        rot = it[3] if len(it) > 3 else (0, 0, 0)
        vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                   radius1=r, radius2=r, depth=length)['verts']
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot) @ lib._AXIS[axis], verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


_AX = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}


def _slots(b, name, items, mat='primary', bevel=0.0, node=None, segs=5):
    """Several rounded-end slots in one mesh. items = [(length, width, depth, loc, long, deep[, rot])]"""
    bm = bmesh.new()
    for it in items:
        length, width, depth, loc, lng, deep = it[:6]
        rot = it[6] if len(it) > 6 else (0, 0, 0)
        r = width / 2
        half = max(0.0, length / 2 - r)
        pts = []
        for k in range(segs + 1):
            a = -math.pi / 2 + math.pi * k / segs
            pts.append((half + r * math.cos(a), r * math.sin(a)))
        for k in range(segs + 1):
            a = math.pi / 2 + math.pi * k / segs
            pts.append((-half + r * math.cos(a), r * math.sin(a)))
        u, w = _AX[lng], _AX[deep]
        v = w.cross(u)
        M = lib._xf(loc, rot) @ Matrix((u, v, w)).transposed().to_4x4()
        vb = [bm.verts.new(M @ Vector((p[0], p[1], -depth / 2))) for p in pts]
        vt = [bm.verts.new(M @ Vector((p[0], p[1], depth / 2))) for p in pts]
        n = len(pts)
        bm.faces.new(list(reversed(vb)))
        bm.faces.new(vt)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _rod(b, name, p0, p1, r, mat='metal', segs=20, bevel=0.0004):
    """Cylinder between two points in the YZ plane (x, y, z)."""
    a, c = Vector(p0), Vector(p1)
    d = c - a
    ang = math.degrees(math.atan2(d.z, d.y))
    return b.cyl(name, r, d.length, tuple((a + c) / 2), axis='Y', mat=mat, segs=segs, bevel=bevel, rot=(ang, 0, 0))


def _fins(y0, n, pitch, r0, r1, t=0.0022):
    """Lathe profile of a disc-fin stack."""
    pts = []
    for i in range(n):
        y = y0 + i * pitch
        pts += [(y, r0), (y + 0.0004, r1), (y + t, r1), (y + t + 0.0004, r0)]
    return pts


def _sx(s):
    return 'X' if s > 0 else '-X'


# ---------------------------------------------------------------------------- receiver
@part(id="laser_receiver", name="Helion LR-4 Generator Housing", slot="receiver",
      base={"class": "energy", "beam": "#ff3030", "damage": 26, "fireRate": 520, "recoil": 0.15, "spread": 0.4,
            "adsSpread": 0.05, "adsTime": 0.26, "mobility": 0.98, "range": 220, "velocity": 900, "loudness": 0.5,
            "modes": ["auto", "semi"], "caliber": "MW-2 CELL"},
      props=dict(platform="LASER", boltTravel=0.02),
      desc="Beam-generator housing with twin capacitor banks, a finned heat exchanger and a sliding vent shutter, "
           "fed from a power cell ahead of the trigger guard.")
def laser_receiver(b):
    # ================= upper: generator housing
    U = dict(r=0.003, rt=RT)
    up = b.loft('upper', [S(-0.2970, 0.0390, UH - 0.003, z=UZ, **U), S(-0.2930, UW, UH, z=UZ, **U),
                          S(-0.0140, UW, UH, z=UZ, **U), S(-0.0090, UW, UH, z=UZ, **U)],
                bevel=0.0008, segs=4, interp=0)
    # heat exchanger recess (both sides), capacitor bays (both sides), shutter window (right), status window (left)
    for s in (1, -1):
        b.cut(up, b.profile('hx_rec', _rect(-0.1120, -0.0200, -0.0120, 0.0180, 0.003), 0.006, loc=(s * 0.0210, 0, 0),
                            bevel=0))
        b.cut(up, b.profile('cap_rec', _rect(-0.2880, -0.2220, -0.0150, 0.0205, 0.004), 0.008, loc=(s * 0.0210, 0, 0),
                            bevel=0))
    b.cut(up, b.profile('sh_rec', _rect(-0.2050, -0.1300, -0.0080, 0.0140, 0.0025), 0.006, loc=(0.0210, 0, 0), bevel=0))
    b.cut(up, b.profile('st_rec', _rect(-0.2000, -0.1400, -0.0010, 0.0120, 0.002), 0.004, loc=(-0.0210, 0, 0), bevel=0))
    # panel lines
    b.cut(up, _boxes(b, 'seams', [((0.060, 0.0010, 0.0016), (0, -0.1210, 0.0258)),
                                  ((0.0020, 0.0010, 0.050), (0.0210, -0.2130, 0.002)),
                                  ((0.0020, 0.0010, 0.050), (-0.0210, -0.2130, 0.002)),
                                  ((0.0020, 0.0010, 0.050), (0.0210, -0.1210, 0.002)),
                                  ((0.0020, 0.0010, 0.050), (-0.0210, -0.1210, 0.002))]))

    # belt flange along the upper / lower seam, collar bolts
    b.loft('belt', [S(-0.2920, UW + 0.0010, 0.0030, 0.0010, -0.0200), S(-0.2900, UW + 0.0024, 0.0032, 0.0012, -0.0200),
                    S(-0.0160, UW + 0.0024, 0.0032, 0.0012, -0.0200), S(-0.0140, UW + 0.0010, 0.0030, 0.0010, -0.0200)],
           bevel=0.0, segs=2, interp=0)
    for s in (1, -1):
        for z in (0.0120, -0.0140):
            b.screw('col%d%d' % (s, int(z * 1e4) + 200), (s * 0.0225, -0.0058, z), axis=_sx(s), r=0.0022, height=0.0012,
                    kind='hex')
    # ---- heat exchanger: plate fins through the housing and a copper heat pipe each side
    _boxes(b, 'hx_fins', [((0.0450, 0.0022, 0.0270), (0, -0.1070 + i * 0.0060, 0.0030)) for i in range(15)],
           mat='metal', bevel=0.0)
    _cyls(b, 'hx_pipe', [(0.0021, 0.0900, (s * 0.0216, -0.0660, 0.0030)) for s in (1, -1)], axis='Y', mat='copper',
          segs=10)
    _cyls(b, 'hx_pipe2', [(0.0016, 0.0900, (s * 0.0218, -0.0660, z)) for s in (1, -1) for z in (0.0120, -0.0060)],
          axis='Y', mat='copper', segs=8)

    # ---- capacitor banks: two cells stacked each side, copper terminals, clamp band
    for s in (1, -1):
        _cyls(b, 'cap%d' % s, [(0.0068, 0.0560, (s * 0.0176, -0.2550, z)) for z in (0.0115, -0.0060)], axis='Y',
              mat='metal', segs=20, bevel=0.0008)
        _cyls(b, 'cap_end%d' % s, [(0.0050, 0.0620, (s * 0.0176, -0.2550, z)) for z in (0.0115, -0.0060)], axis='Y',
              mat='copper', segs=14, bevel=0.0004)
        _cyls(b, 'cap_ring%d' % s, [(0.0071, 0.0030, (s * 0.0176, y, z)) for z in (0.0115, -0.0060)
                                    for y in (-0.2740, -0.2360)], axis='Y', mat='accent', segs=20)
        b.box('cap_clamp%d' % s, (0.0030, 0.0080, 0.0350), (s * 0.0236, -0.2550, 0.00275), mat='primary', bevel=0.0010)
        b.cyl('cap_scr%d' % s, 0.0020, 0.0012, (s * 0.0256, -0.2550, 0.00275), axis='X', mat='bare', segs=6, bevel=0)

    # ---- vent shutter (right): hot grid behind, louvred plate + charging tab reciprocate
    b.box('grid_back', (0.0008, 0.0710, 0.0190), (0.0178, -0.1675, 0.0030), mat='metal', bevel=0)
    _boxes(b, 'grid_glow', [((0.0008, 0.0700, 0.0018), (0.0183, -0.1675, z)) for z in (-0.0030, 0.0030, 0.0090)],
           mat='emit')
    _boxes(b, 'grid_bars', [((0.0012, 0.0016, 0.0200), (0.0186, -0.2000 + i * 0.0090, 0.0030)) for i in range(8)],
           mat='metal')
    sh = b.box('shutter', (0.0020, 0.0460, 0.0200), (0.0200, -0.1545, 0.0030), mat='bare', bevel=0.0005,
               node='anim_bolt')
    b.cut(sh, _slots(b, 'sh_louv', [(0.0140, 0.0026, 0.006, (0.0200, -0.1380 - i * 0.0068, 0.0030), 'Z', 'X', (-18, 0, 0))
                                    for i in range(5)], segs=3))
    tab = b.loft('sh_tab', [S(-0.1765, 0.0030, 0.0150, 0.001, 0.0030, x=0.0222),
                            S(-0.1740, 0.0070, 0.0170, 0.002, 0.0030, x=0.0240),
                            S(-0.1700, 0.0070, 0.0170, 0.002, 0.0030, x=0.0240),
                            S(-0.1670, 0.0030, 0.0150, 0.001, 0.0030, x=0.0222)],
                 mat='metal', bevel=0.0004, segs=3, interp=0, node='anim_bolt')
    b.cut(tab, _boxes(b, 'tab_serr', [((0.003, 0.012, 0.0011), (0.0275, -0.1720, -0.0030 + i * 0.0030))
                                      for i in range(5)]))

    # ---- status window (left): charge bars under a smoked cover
    b.box('st_back', (0.0006, 0.0580, 0.0110), (-0.0192, -0.1700, 0.0055), mat='metal', bevel=0)
    _boxes(b, 'st_bars', [((0.0008, 0.0085, 0.0062), (-0.0196, -0.1930 + i * 0.0115, 0.0055)) for i in range(5)],
           mat='emit')
    b.box('st_glass', (0.0008, 0.0590, 0.0122), (-0.0205, -0.1700, 0.0055), mat='window', bevel=0)

    # ---- front collar (emitter seat) and steel end plate
    b.loft('collar', [T(-0.0125, 0.0436, 0.0520, 0.0262, r=0.005, rt=RT), T(-0.0100, 0.0450, 0.0555, 0.0260, r=0.006, rt=RT),
                      T(-0.0010, 0.0450, 0.0555, 0.0260, r=0.006, rt=RT), T(0.0, 0.0440, 0.0545, 0.0255, r=0.006, rt=RT)],
           mat='metal', bevel=0.0006, segs=4, interp=0)
    b.loft('end_plate', [S(-0.3000, SI_W - 0.0016, SI_H - 0.0016, 0.004, SI_Z, rt=RT),
                         S(-0.2985, SI_W, SI_H, 0.004, SI_Z, rt=RT),
                         S(-0.2940, SI_W, SI_H, 0.004, SI_Z, rt=RT)], mat='metal', bevel=0.0006, segs=4, interp=0)
    b.rail('top_rail', 0.276, (0, -0.2900, UT))
    seat = b.tube('seat', 0.0185, 0.0166, 0.0030, (0, -0.0013, 0), mat='bare', segs=28, bevel=0)

    # ================= lower: trigger housing, cell well, nose
    lo_pts = [(-0.003, -0.016), (-0.296, -0.016), (-0.296, -0.032), (-0.288, FLAT), (-0.152, FLAT),
              (-0.152, -0.056), (-0.058, -0.056), (-0.050, -0.034), (-0.012, -0.030), (-0.003, -0.030)]
    lo = b.profile('lower', _fillet(lo_pts, [0, 0, 0.003, 0.004, 0, 0.003, 0.004, 0.008, 0.004, 0.002]), LW,
                   round=0.003, bevel=0.0008)
    well_cut = dict(size=(CELL_W + 0.0016, CELL_D + 0.0016, 0.060), loc=(0, CELL_Y, -0.050))
    b.cut(lo, b.box('well1', well_cut['size'], well_cut['loc'], bevel=0))
    lip = _vloft(b, 'well_lip', [(WELL_BOT, 0.0400, 0.0920, 0.006), (WELL_BOT + 0.0020, 0.0412, 0.0940, 0.007),
                                 (-0.0500, 0.0412, 0.0940, 0.007), (-0.0470, 0.0370, 0.0900, 0.005)],
                 loc=(0, CELL_Y, 0), bevel=0.0006, segs=4, interp=0)
    b.cut(lip, b.box('well2', well_cut['size'], well_cut['loc'], bevel=0))
    # recessed marking panels on the well
    for s in (1, -1):
        b.cut(lo, b.profile('well_pk', _rect(-0.1420, -0.0680, -0.0445, -0.0245, 0.003), 0.002, loc=(s * 0.0180, 0, 0),
                            bevel=0))
    # nose grooves (support-hand index) under the collar
    b.cut(lo, _boxes(b, 'nose_gr', [((0.05, 0.0020, 0.0016), (0, -0.0180 - i * 0.0070, -0.0302 - i * 0.0007))
                                    for i in range(4)]))

    # trigger guard and trigger
    tg_out = [(-0.2115, -0.0390), (-0.2115, -0.0560), (-0.2000, -0.0670), (-0.1650, -0.0670), (-0.1500, -0.0540),
              (-0.1500, -0.0390)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.004, 0.006, 0.006, 0.003, 0]), 0.0120, round=0.0026, bevel=0.0006)
    b.cut(guard, b.profile('guard_in', _fillet([(-0.2065, -0.0370), (-0.2065, -0.0545), (-0.1985, -0.0622),
                                                (-0.1670, -0.0622), (-0.1560, -0.0525), (-0.1560, -0.0370)],
                                               0.004), 0.03, bevel=0))
    trig = [(-0.1755, -0.0385), (-0.1775, -0.0460), (-0.1790, -0.0525), (-0.1782, -0.0570), (-0.1760, -0.0595),
            (-0.1802, -0.0602), (-0.1832, -0.0570), (-0.1842, -0.0510), (-0.1832, -0.0450), (-0.1822, -0.0385)]
    b.profile('trigger', _fillet(trig, 0.0010, 2), 0.0055, mat='metal', round=0.0010, bevel=0.0)

    # pins
    for (y, z, r) in ((-0.2740, -0.0290, 0.0024), (-0.1900, -0.0350, 0.0018), (-0.1660, -0.0350, 0.0018),
                      (-0.0300, -0.0235, 0.0024)):
        _cyls(b, 'pin', [(r, LW + 0.0012, (0, y, z))], mat='bare', segs=12)
    # selector (left) with labels
    b.cyl('sel_hub', 0.0050, 0.0030, (-0.0190, -0.2300, -0.0300), axis='X', mat='metal', segs=16, bevel=0.0005)
    b.profile('sel_lever', _fillet([(-0.2310, -0.0275), (-0.2160, -0.0285), (-0.2140, -0.0300), (-0.2160, -0.0315),
                                    (-0.2310, -0.0325)], 0.0012, 2), 0.0026, loc=(-0.0212, 0, 0), mat='metal',
              bevel=0.0005)
    b.text('t_s', "S", 0.0026, (-0.0180, -0.2090, -0.0300), side='left')
    b.text('t_1', "1", 0.0026, (-0.0180, -0.2420, -0.0260), side='left')
    b.text('t_a', "A", 0.0026, (-0.0180, -0.2420, -0.0345), side='left')
    # cell release: fenced button (right) + paddle at the rear of the well
    b.tube('rel_fence', 0.0064, 0.0048, 0.0028, (0.0186, -0.1440, -0.0500), axis='X', mat='primary', segs=16)
    b.cyl('rel_btn', 0.0042, 0.0040, (0.0190, -0.1440, -0.0500), axis='X', mat='accent', segs=16, bevel=0.0006)
    # coolant line (right) from the capacitor bay to the heat exchanger, with unions
    b.cyl('cool_line', 0.0026, 0.0860, (0.0200, -0.1750, -0.0270), axis='Y', mat='copper', segs=12, bevel=0)
    _cyls(b, 'cool_nut', [(0.0042, 0.0090, (0.0200, y, -0.0270)) for y in (-0.2180, -0.1320)], axis='Y', mat='metal',
          segs=6, bevel=0.0004)
    _boxes(b, 'cool_clip', [((0.0030, 0.0060, 0.0090), (0.0196, -0.1750, -0.0262))], mat='metal', bevel=0.0006)

    # screws on the housing seams
    for s in (1, -1):
        for (y, z) in ((-0.2130, 0.0170), (-0.1210, 0.0180)):
            b.screw('scr%d_%d_%d' % (s, int(-y * 1e4), int(z * 1e4) + 500), (s * 0.0210, y - 0.0045, z), axis=_sx(s),
                    r=0.0019, height=0.0012, kind='torx')
    # sling loop under the nose
    b.tube('sling', 0.0070, 0.0045, 0.0050, (0, -0.0420, -0.0375), axis='X', mat='metal', segs=20)

    # markings
    b.text('m_model', "HELION LR-4", 0.0036, (0.0170, -0.1050, -0.0305), side='right')
    b.text('m_cal', "MW-2 CELL", 0.0024, (0.0170, -0.1050, -0.0395), side='right')
    b.text('m_serial', "HL-20931", 0.0028, (-0.0170, -0.1050, -0.0345), side='left')
    b.text('m_hot', "CAUTION HOT", 0.0022, (0.0210, -0.0660, -0.0160), side='right')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['laser'], default='laser_emitter_twin', label='Emitter')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['laser'], default='laser_shroud_vent', label='Shroud')
    b.socket('magazine', (0, CELL_Y, CELL_Z), slot='magazine', tags=['laser'], default='laser_cell_50',
             label='Power Cell')
    b.socket('stock', (0, -BODY_L, 0), slot='stock', tags=['laser'], default='laser_stock_fixed')
    b.socket('grip', GRIP, slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('optic', (0, -0.150, RAIL_TOP), slot='optic', tags=['pic'], default='opt_holo')
    b.fx('eject', (0.0225, -0.168, 0.003))
    b.fx('sight', (0, -0.250, RAIL_TOP + 0.014))
    b.fx('hand_l', (0, -0.030, -0.031))


# ---------------------------------------------------------------------------- emitters (slot barrel)
def _breech(b):
    br = b.lathe('breech', [(0.0, 0.0150), (0.0006, 0.0165), (0.0070, 0.0165), (0.0085, 0.0150), (0.0160, 0.0150),
                            (0.0175, 0.0125), (0.0200, 0.0110)], mat='metal', segs=32)
    b.cut(br, _boxes(b, 'br_notch', [((0.005, 0.0045, 0.004),
                                      (0.0165 * math.sin(math.radians(a)), 0.0036, 0.0165 * math.cos(math.radians(a))),
                                      (0, a, 0)) for a in range(0, 360, 45)]))


def _aperture(b, y, r, depth=0.010, core=0.004):
    """Lens, glow ring and pumped core in a recess of radius r whose mouth is at y."""
    b.cyl('ap_back', r, 0.0010, (0, y - depth + 0.0005, 0), mat='metal', segs=24, bevel=0)
    b.cyl('ap_core', core, 0.0016, (0, y - depth + 0.0016, 0), mat='emit', segs=20, bevel=0)
    b.tube('ap_iris', r * 0.72, core + 0.0012, 0.0012, (0, y - depth + 0.0030, 0), mat='copper', segs=24, bevel=0)
    b.lathe('ap_lens', [(y - depth + 0.0045, r - 0.0002), (y - depth + 0.0060, r - 0.0002),
                        (y - depth + 0.0075, r * 0.72), (y - depth + 0.0084, r * 0.36), (y - depth + 0.0087, 0.0)],
            mat='lens', segs=28)
    b.tube('ap_glow', r - 0.0001, r - 0.0016, 0.0010, (0, y - depth + 0.0066, 0), mat='emit', segs=28, bevel=0)


@part(id="laser_emitter_compact", name="LR-4 Compact Single-Lens Emitter", slot="barrel", fits=["laser"],
      mods=dict(range=-0.25, spread=0.15, adsTime=-0.08, mobility=0.04, damage=-0.04),
      desc="Short finned beam tube with one fixed lens: handy and quick to the eye, but the beam spreads sooner.")
def laser_emitter_compact(b):
    L = 0.172
    _breech(b)
    b.lathe('tube', [(0.018, 0.0105)] + _fins(0.026, 17, 0.0064, 0.0105, 0.0168) + [(0.139, 0.0105)], mat='metal', segs=24)
    hd = b.lathe('head', [(0.1360, 0.0120), (0.1380, 0.0200), (0.1420, 0.0218), (0.1500, 0.0218), (0.1508, 0.0202),
                          (0.1530, 0.0202), (0.1538, 0.0218), (0.1640, 0.0218), (0.1690, 0.0205), (L, 0.0185)],
                 mat='primary', segs=36)
    b.cut(hd, b.lathe('head_c', [(L - 0.0100, 0.0150), (L - 0.0010, 0.0150), (L + 0.0010, 0.0172)], segs=28))
    b.cut(hd, _slots(b, 'head_fl', [(0.0070, 0.0030, 0.004, (0.0218 * math.sin(math.radians(a)), 0.1590,
                                                             0.0218 * math.cos(math.radians(a))), 'Y', 'Z', (0, a, 0))
                                    for a in range(15, 360, 30)], segs=3))
    _aperture(b, L, 0.0150)
    # sensor lug on top of the head and clamp screws
    b.loft('lug', [S(0.1410, 0.0100, 0.0050, 0.0015, 0.0228), S(0.1440, 0.0120, 0.0070, 0.002, 0.0232),
                   S(0.1620, 0.0120, 0.0070, 0.002, 0.0232), S(0.1650, 0.0100, 0.0050, 0.0015, 0.0228)],
           mat='metal', bevel=0.0004, segs=3, interp=0)
    for s in (1, -1):
        b.screw('hs%d' % s, (s * 0.0216, 0.1460, 0), axis=_sx(s), r=0.0020, kind='hex')
    b.fx('muzzle', (0, L, 0))


@part(id="laser_emitter_twin", name="LR-4 Twin-Rail Focusing Emitter", slot="barrel", fits=["laser"], mods={},
      desc="Service emitter: two focusing stages ride a pair of ground steel rails ahead of the lens block.")
def laser_emitter_twin(b):
    L = 0.300
    RZ = 0.0145
    _breech(b)
    b.lathe('tube', [(0.018, 0.0098), (0.060, 0.0098), (0.0610, 0.0108), (0.0680, 0.0108), (0.0690, 0.0098),
                     (0.1440, 0.0098)], mat='metal', segs=24)
    _cyls(b, 'rails', [(0.0034, 0.2700, (0, 0.1390, s * RZ)) for s in (1, -1)], axis='Y', mat='bare', segs=16)
    # mid clamp just ahead of the shroud
    b.loft('clamp', [S(0.1400, 0.0260, 0.0420, 0.006), S(0.1425, 0.0290, 0.0450, 0.007), S(0.1575, 0.0290, 0.0450, 0.007),
                     S(0.1600, 0.0260, 0.0420, 0.006)], bevel=0.0006, segs=4, interp=0)
    for s in (1, -1):
        for z in (RZ, -RZ):
            b.screw('cs%d%d' % (s, int(z * 1e4) + 200), (s * 0.0145, 0.1500, z), axis=_sx(s), r=0.0019, kind='hex')
    # crystal rod with pumped core between the stages
    b.cyl('rod', 0.0050, 0.1040, (0, 0.2110, 0), mat='lens', segs=20, bevel=0)
    b.cyl('rod_core', 0.0017, 0.1040, (0, 0.2110, 0), mat='emit', segs=10, bevel=0)
    # two focusing stages
    for k, y in enumerate((0.1880, 0.2260)):
        b.tube('stg%d' % k, 0.0132, 0.0052, 0.0100, (0, y, 0), mat='metal', segs=28, bevel=0.0006)
        b.tube('stg_r%d' % k, 0.0100, 0.0054, 0.0116, (0, y, 0), mat='copper', segs=24, bevel=0)
        _boxes(b, 'stg_car%d' % k, [((0.0120, 0.0130, 0.0100), (0, y, s * RZ)) for s in (1, -1)], mat='primary',
               bevel=0.0010)
        b.cyl('stg_knob%d' % k, 0.0034, 0.0050, (0.0078, y, RZ), axis='X', mat='metal', segs=8, bevel=0.0004)
    # lens block
    hd = b.loft('head', [S(0.2560, 0.0300, 0.0440, 0.009), S(0.2600, 0.0390, 0.0500, 0.012), S(0.2900, 0.0390, 0.0500, 0.012),
                         S(0.2960, 0.0370, 0.0480, 0.012), S(L, 0.0340, 0.0450, 0.011)], bevel=0.0007, segs=5, interp=1)
    b.cut(hd, b.lathe('head_c', [(L - 0.0110, 0.0152), (L - 0.0010, 0.0152), (L + 0.0010, 0.0172)], segs=28))
    b.cut(hd, _slots(b, 'head_v', [(0.0140, 0.0030, 0.05, (0, 0.2660 + i * 0.0070, 0.0), 'Z', 'X', (-20, 0, 0))
                                   for i in range(3)], segs=3))
    b.cyl('head_core', 0.0120, 0.0240, (0, 0.2740, 0), mat='metal', segs=20, bevel=0)
    _aperture(b, L, 0.0152, depth=0.011)
    b.loft('brow', [S(0.2640, 0.0160, 0.0040, 0.0015, 0.0262), S(0.2680, 0.0180, 0.0050, 0.002, 0.0266),
                    S(0.2960, 0.0180, 0.0050, 0.002, 0.0266), S(0.3030, 0.0150, 0.0030, 0.001, 0.0262)],
           mat='metal', bevel=0.0004, segs=3, interp=0)
    b.fx('muzzle', (0, L, 0))


@part(id="laser_emitter_long", name="LR-4 Long Collimator", slot="barrel", fits=["laser"],
      mods=dict(range=0.30, damage=0.06, spread=-0.20, adsTime=0.12, mobility=-0.06, recoil=0.05),
      desc="Long finned beam tube opening into a 56 mm collimating lens: a tighter, harder-hitting beam on a "
           "front-heavy rifle.")
def laser_emitter_long(b):
    L = 0.430
    _breech(b)
    b.lathe('tube', [(0.018, 0.0115), (0.1420, 0.0115), (0.1430, 0.0135), (0.1480, 0.0135), (0.1490, 0.0115)]
            + _fins(0.1540, 17, 0.0080, 0.0115, 0.0195, t=0.0030) + [(0.2960, 0.0115)], mat='metal', segs=24)
    _cyls(b, 'ties', [(0.0030, 0.3260, (0, 0.1670, s * 0.0150)) for s in (1, -1)], axis='Y', mat='bare', segs=14)
    bell = b.lathe('bell', [(0.2920, 0.0125), (0.2960, 0.0152), (0.3000, 0.0160), (0.3660, 0.0305), (0.3720, 0.0335),
                            (0.3800, 0.0335), (0.3810, 0.0322), (0.4040, 0.0322), (0.4050, 0.0335), (0.4240, 0.0335),
                            (0.4280, 0.0322), (L, 0.0300)], mat='primary', segs=48)
    b.cut(bell, b.lathe('bell_c', [(L - 0.0140, 0.0280), (L - 0.0010, 0.0280), (L + 0.0010, 0.0300)], segs=40))
    # knurled focus ring
    ring = b.lathe('focus', [(0.3830, 0.0335), (0.3840, 0.0348), (0.4020, 0.0348), (0.4030, 0.0335)], mat='metal', segs=48)
    b.cut(ring, _boxes(b, 'knurl', [((0.0030, 0.0150, 0.0030),
                                     (0.0350 * math.sin(math.radians(a)), 0.3930, 0.0350 * math.cos(math.radians(a))),
                                     (0, a, 0)) for a in range(0, 360, 15)]))
    b.box('focus_idx', (0.0020, 0.0060, 0.0010), (0, 0.4100, 0.0336), mat='accent', bevel=0)
    # gusset fins on the bell
    for a in (45, 135, 225, 315):
        ra = math.radians(a)
        b.box('gus%d' % a, (0.0030, 0.0560, 0.0100), (0.0210 * math.sin(ra), 0.3340, 0.0210 * math.cos(ra)),
              rot=(0, a, 0), mat='primary', bevel=0.0008)
    _aperture(b, L, 0.0280, depth=0.014, core=0.006)
    b.fx('muzzle', (0, L, 0))


# ---------------------------------------------------------------------------- shrouds (slot handguard)
def _hg_sockets(b, L, front_rail=True):
    mid = round(L / 2, 4)
    b.socket('rail_bottom', (0, mid, HG_B), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.socket('rail_left', (-HG_W / 2, mid, -0.0150), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (HG_W / 2, mid, -0.0150), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    if front_rail:
        b.socket('optic_front', (0, round(L - 0.040, 4), RAIL_TOP), slot='optic', tags=['pic'], label='Front Sight')
    b.fx('hand_l', (0, mid, HG_B))


def _cavity(b, y0, y1):
    return b.loft('cav', [S(y0, 2 * CAV_R, 2 * CAV_R + 0.003, CAV_R), S(y1, 2 * CAV_R, 2 * CAV_R + 0.003, CAV_R)],
                  segs=8, interp=0)


@part(id="laser_shroud_vent", name="LR-4 Vented Radiator Shroud", slot="handguard", fits=["laser"], mods={},
      desc="Alloy radiator shroud with slanted vents over the emitter, accessory slots on three faces and a top rail.")
def laser_shroud_vent(b):
    L = HG_L
    H = HG_T - HG_B
    K = dict(r=0.007, rt=RT)
    body = b.loft('shroud', [T(0.0004, HG_W - 0.0012, H - 0.0008, HG_T, **K), T(0.0030, HG_W, H, HG_T, **K),
                             T(L - 0.0140, HG_W, H, HG_T, **K), T(L - 0.0040, HG_W - 0.0020, H - 0.0050, HG_T, **K),
                             T(L, HG_W - 0.0050, H - 0.0100, HG_T, **K)], bevel=0.0008, segs=5, interp=1)
    b.cut(body, _cavity(b, -0.01, L + 0.01))
    # slanted radiator vents through both walls, upper band
    b.cut(body, _slots(b, 'vents', [(0.0200, 0.0050, 0.08, (0, 0.0210 + i * 0.0125, 0.0075), 'Z', 'X', (-24, 0, 0))
                                    for i in range(8)], segs=4))
    # accessory slots: sides and bottom
    b.cut(body, _slots(b, 'mlok', [(0.0320, 0.0070, 0.006, (s * HG_W / 2, y, -0.0150), 'Y', 'X')
                                   for s in (1, -1) for y in (0.0290, 0.0675, 0.1060)]
                       + [(0.0320, 0.0070, 0.006, (0, y, HG_B), 'Y', 'Z') for y in (0.0290, 0.0675, 0.1060)]))
    # long flute between the vents and the slots
    b.cut(body, _slots(b, 'flute', [(0.1000, 0.0026, 0.0020, (s * HG_W / 2, 0.0660, -0.0050), 'Y', 'X') for s in (1, -1)],
                       segs=3))
    b.rail('rail', L - 0.006, (0, 0.003, HG_T))
    # steel nose ring and clamp screws
    nose = b.loft('nose', [T(L - 0.0030, HG_W - 0.0060, H - 0.0120, HG_T - 0.0006, **K),
                           T(L + 0.0020, HG_W - 0.0080, H - 0.0150, HG_T - 0.0012, **K)], mat='metal', bevel=0.0005,
                  segs=5, interp=0)
    b.cut(nose, _cavity(b, L - 0.02, L + 0.02))
    for s in (1, -1):
        for y in (0.0080, 0.1230):
            b.screw('sc%d%d' % (s, int(y * 1e3)), (s * HG_W / 2, y, -0.0050 if y < 0.05 else -0.0100), axis=_sx(s),
                    r=0.0021, height=0.0012, kind='torx')
    _hg_sockets(b, L)


@part(id="laser_shroud_cage", name="LR-4 Skeleton Cage", slot="handguard", fits=["laser"],
      mods=dict(mobility=0.03, adsTime=-0.04, recoil=0.06, spread=0.04),
      desc="Open frame of two rings and four bars with a carry-strap bar on the left: light and cool-running, "
           "but no top rail and less to hold on to.")
def laser_shroud_cage(b):
    L = HG_L
    H = HG_T - HG_B
    K = dict(r=0.007, rt=RT)
    for nm, y0, y1 in (('ring_r', 0.0004, 0.0160), ('ring_f', L - 0.0150, L)):
        ring = b.loft(nm, [T(y0, HG_W - 0.0016, H - 0.0016, HG_T - 0.0006, **K), T(y0 + 0.0020, HG_W, H, HG_T, **K),
                           T(y1 - 0.0020, HG_W, H, HG_T, **K), T(y1, HG_W - 0.0016, H - 0.0016, HG_T - 0.0006, **K)],
                      bevel=0.0007, segs=5, interp=0)
        b.cut(ring, _cavity(b, y0 - 0.01, y1 + 0.01))
    # bottom plate and side bars carry the accessory slots
    bot = b.loft('bottom', [S(0.0100, 0.0300, 0.0060, 0.002, HG_B + 0.0030), S(L - 0.0100, 0.0300, 0.0060, 0.002, HG_B + 0.0030)],
                 bevel=0.0007, segs=3, interp=0)
    b.cut(bot, _slots(b, 'b_slots', [(0.0320, 0.0070, 0.02, (0, y, HG_B + 0.003), 'Y', 'Z') for y in (0.0400, 0.0950)]))
    for s in (1, -1):
        bar = b.loft('side%d' % s, [S(0.0100, 0.0042, 0.0170, 0.0015, -0.0150, x=s * (HG_W / 2 - 0.0021)),
                                    S(L - 0.0100, 0.0042, 0.0170, 0.0015, -0.0150, x=s * (HG_W / 2 - 0.0021))],
                     bevel=0.0006, segs=3, interp=0)
        b.cut(bar, _slots(b, 'sd_slots', [(0.0320, 0.0070, 0.02, (s * HG_W / 2, y, -0.0150), 'Y', 'X')
                                          for y in (0.0400, 0.0950)]))
        b.cyl('top%d' % s, 0.0042, L - 0.020, (s * 0.0165, L / 2, 0.0205), axis='Y', mat='metal', segs=16, bevel=0.0005)
        for y in (0.0080, L - 0.0075):
            b.screw('sc%d%d' % (s, int(y * 1e3)), (s * HG_W / 2, y, -0.0020), axis=_sx(s), r=0.0021, height=0.0012,
                    kind='torx')
    # carry-strap bar on the left, on two posts
    for y in (0.0080, L - 0.0075):
        b.loft('post%d' % int(y * 1e3), [S(y - 0.0045, 0.0110, 0.0090, 0.003, 0.0100, x=-0.0270),
                                         S(y + 0.0045, 0.0110, 0.0090, 0.003, 0.0100, x=-0.0270)], mat='metal',
               bevel=0.0006, segs=3, interp=0)
    b.cyl('strap_bar', 0.0030, L - 0.0100, (-0.0300, L / 2, 0.0100), axis='Y', mat='bare', segs=16, bevel=0.0004)
    _hg_sockets(b, L, front_rail=False)


# ---------------------------------------------------------------------------- power cells (slot magazine)
def _cell(b, L, jw=0.0360, jd=0.0780, base_h=0.0080):
    """Cell core from the contacts (z = 0) down to z = -L, with an outer jacket below the well mouth."""
    W, D = CELL_W, CELL_D
    core = _vloft(b, 'core', [(-L + 0.004, W, D, 0.005), (-0.0050, W, D, 0.005), (0.0, W - 0.0024, D - 0.0024, 0.004)],
                  mat='secondary', bevel=0.0006, segs=4, interp=0)
    b.cut(core, b.box('latch', (0.004, 0.012, 0.005), (W / 2, -0.0200, -0.0280), bevel=0))
    b.cut(core, _slots(b, 'guide', [(0.0300, 0.0040, 0.0024, (s * W / 2, 0.0, -0.0180), 'Z', 'X') for s in (1, -1)], segs=3))
    # contacts on top
    _boxes(b, 'contacts', [((0.0050, 0.0120, 0.0016), (x, 0.0120, 0.0002)) for x in (-0.0080, 0.0, 0.0080)],
           mat='copper', bevel=0.0003)
    b.box('key', (0.0100, 0.0080, 0.0016), (0, -0.0200, 0.0002), mat='metal', bevel=0.0004)
    zt = WELL_BOT - CELL_Z - 0.0012            # jacket top, just under the well mouth
    jk = _vloft(b, 'jacket', [(-L + base_h - 0.001, jw, jd, 0.008), (zt - 0.0030, jw, jd, 0.008),
                              (zt, jw - 0.0040, jd - 0.0040, 0.007)], bevel=0.0007, segs=5, interp=0)
    # base plate with rubber bumper
    _vloft(b, 'base', [(-L, jw - 0.0030, jd - 0.0030, 0.007), (-L + 0.0025, jw + 0.0016, jd + 0.0016, 0.009),
                       (-L + base_h - 0.0015, jw + 0.0016, jd + 0.0016, 0.009), (-L + base_h, jw, jd, 0.008)],
           mat='metal', bevel=0.0005, segs=5, interp=0)
    _vloft(b, 'bumper', [(-L - 0.0020, jw - 0.0100, jd - 0.0120, 0.006), (-L + 0.0005, jw - 0.0080, jd - 0.0100, 0.006)],
           mat='rubber', segs=4, interp=0)
    return jk, zt


def _charge_window(b, jk, jw, z0, z1, n, y=0.0, wy=0.0200, horiz=False):
    """Glowing charge window on both jacket sides: pocket, emit segments, smoked cover.
    horiz: segments run along Y instead of being stacked in Z."""
    zc, h = (z0 + z1) / 2, z1 - z0
    for s in (1, -1):
        if horiz:
            b.cut(jk, _slots(b, 'cw_pk', [(wy + 0.004, h + 0.004, 0.0040, (s * jw / 2, y, zc), 'Y', 'X')], segs=4))
        else:
            b.cut(jk, _slots(b, 'cw_pk', [(h + 0.004, wy + 0.004, 0.0040, (s * jw / 2, y, zc), 'Z', 'X')], segs=4))
    if horiz:
        seg = wy / n
        items = [((0.0008, seg - 0.0016, h), (s * (jw / 2 - 0.0016), y - wy / 2 + seg * (i + 0.5), zc))
                 for s in (1, -1) for i in range(n)]
    else:
        seg = h / n
        items = [((0.0008, wy, seg - 0.0014), (s * (jw / 2 - 0.0016), y, z0 + seg * (i + 0.5)))
                 for s in (1, -1) for i in range(n)]
    _boxes(b, 'cw_seg', items, mat='emit')
    _boxes(b, 'cw_cover', [((0.0006, wy + 0.0030, h + 0.0030), (s * (jw / 2 - 0.0006), y, zc)) for s in (1, -1)],
           mat='window')


@part(id="laser_cell_30", name="MW-2 Compact Cell (30)", slot="magazine", fits=["laser"],
      mods=dict(mobility=0.03, adsTime=-0.03),
      props=dict(magSize=30, reloadTime=1.5, visibleRounds=0),
      desc="Stubby 30-shot cell that barely clears the well: light and fast to swap, empty in three and a half seconds.")
def laser_cell_30(b):
    L = 0.066
    jw, jd = 0.0360, 0.0780
    jk, zt = _cell(b, L, jw, jd, base_h=0.0070)
    # horizontal charge strip each side
    zc = (zt + (-L + 0.0070)) / 2 - 0.0005
    for s in (1, -1):
        b.cut(jk, _slots(b, 'cw_pk', [(0.0440, 0.0075, 0.0040, (s * jw / 2, 0.0, zc), 'Y', 'X')], segs=4))
    _boxes(b, 'cw_seg', [((0.0008, 0.0110, 0.0040), (s * (jw / 2 - 0.0016), -0.0135 + i * 0.0135, zc))
                         for s in (1, -1) for i in range(3)], mat='emit')
    _boxes(b, 'cw_cover', [((0.0006, 0.0420, 0.0060), (s * (jw / 2 - 0.0006), 0.0, zc)) for s in (1, -1)], mat='window')
    b.text('n', "30", 0.0030, (0, -jd / 2, zc), side='rear')


@part(id="laser_cell_50", name="MW-2 Service Cell (50)", slot="magazine", fits=["laser"], mods={},
      props=dict(magSize=50, reloadTime=1.8, visibleRounds=0),
      desc="Standard-issue 50-shot cell with a five-bar charge window on each side.")
def laser_cell_50(b):
    L = 0.100
    jw, jd = 0.0360, 0.0780
    jk, zt = _cell(b, L, jw, jd)
    _charge_window(b, jk, jw, -L + 0.0160, zt - 0.0090, 5)
    # grip grooves front and rear, pull lip at the base
    b.cut(jk, _boxes(b, 'grooves', [((0.0240, 0.0030, 0.0018), (0, s * jd / 2, -L + 0.0200 + i * 0.0060))
                                    for s in (1, -1) for i in range(5)]))
    for s in (1, -1):
        b.screw('sc%d' % s, (s * jw / 2, 0.0270, -L + 0.0160), axis=_sx(s), r=0.0018, height=0.0010, kind='torx')
        b.screw('sd%d' % s, (s * jw / 2, -0.0270, -L + 0.0160), axis=_sx(s), r=0.0018, height=0.0010, kind='torx')
    b.text('n', "50", 0.0034, (jw / 2, 0.0260, zt - 0.0130), side='right')
    b.text('m', "MW-2", 0.0024, (-jw / 2, -0.0240, zt - 0.0130), side='left')


@part(id="laser_cell_90", name="MW-2 High-Capacity Cell (90)", slot="magazine", fits=["laser"],
      mods=dict(mobility=-0.05, adsTime=0.06, recoil=-0.03),
      props=dict(magSize=90, reloadTime=2.5, visibleRounds=0),
      desc="Long 90-shot cell with a ribbed cooling jacket: over ten seconds of beam, heavy under the rifle and slow to seat.")
def laser_cell_90(b):
    L = 0.140
    jw, jd = 0.0360, 0.0780
    jk, zt = _cell(b, L, jw, jd, base_h=0.0090)
    _charge_window(b, jk, jw, -L + 0.0760, zt - 0.0100, 6, y=-0.0040, wy=0.0480, horiz=True)
    # cooling jacket on the lower half: wider ribbed sleeve with copper core visible between ribs
    z0, z1 = -L + 0.0110, -L + 0.0620
    _vloft(b, 'sleeve', [(z0, jw + 0.0020, jd + 0.0020, 0.009), (z1, jw + 0.0020, jd + 0.0020, 0.009)], mat='copper',
           segs=5, interp=0)
    n = 7
    for i in range(n):
        z = z0 + 0.0020 + i * (z1 - z0 - 0.0040) / (n - 1)
        _vloft(b, 'rib%d' % i, [(z - 0.0018, jw + 0.0040, jd + 0.0040, 0.010), (z - 0.0010, jw + 0.0084, jd + 0.0084, 0.012),
                                (z + 0.0010, jw + 0.0084, jd + 0.0084, 0.012), (z + 0.0018, jw + 0.0040, jd + 0.0040, 0.010)],
               mat='metal', segs=5, interp=0)
    # tie bolts down the corners of the rib stack
    _cyls(b, 'ties', [(0.0016, z1 - z0 + 0.004, (sx * (jw / 2 + 0.0012), sy * (jd / 2 - 0.0080), (z0 + z1) / 2))
                      for sx in (1, -1) for sy in (1, -1)], axis='Z', mat='bare', segs=8)
    b.text('n', "90", 0.0034, (jw / 2, 0.0270, zt - 0.0120), side='right')
    b.text('m', "MW-2 HC", 0.0022, (-jw / 2, -0.0250, zt - 0.0120), side='left')


# ---------------------------------------------------------------------------- stocks
def _stock_base(b, length=0.012, mat='primary'):
    return b.loft('base', [S(0.0, SI_W - 0.0010, SI_H - 0.0010, 0.004, SI_Z, rt=RT),
                           S(-0.0015, SI_W, SI_H, 0.004, SI_Z, rt=RT),
                           S(-length + 0.003, SI_W, SI_H, 0.004, SI_Z, rt=RT),
                           S(-length, SI_W - 0.004, SI_H - 0.004, 0.005, SI_Z, rt=RT)], mat=mat, bevel=0.0007,
                  segs=4, interp=0)


@part(id="laser_stock_fixed", name="LR-4 Fixed Stock with Coolant Tank", slot="stock", fits=["laser"],
      mods=dict(recoil=-0.10, spread=-0.10, adsTime=0.05, mobility=-0.04),
      desc="Rigid polymer stock carrying a coolant reservoir under the comb: steadier on target, more weight behind the grip.")
def laser_stock_fixed(b):
    _stock_base(b, 0.014)
    pts = [(-0.004, 0.0255), (-0.200, 0.0200), (-0.2320, 0.0200), (-0.2320, -0.0920), (-0.2050, -0.0920),
           (-0.1900, -0.0170), (-0.0420, -0.0130), (-0.0260, -0.0330), (-0.004, -0.0330)]
    body = b.profile('body', _fillet(pts, [0, 0.02, 0.006, 0.006, 0.006, 0.014, 0.008, 0.006, 0]), 0.0360, mat='secondary',
                     round=0.0070, bevel=0.0)
    b.cut(body, _slots(b, 'sling', [(0.0220, 0.0060, 0.05, (0, -0.2180, -0.0450), 'Z', 'X')]))
    b.cut(body, _slots(b, 'comb_gr', [(0.1100, 0.0030, 0.0030, (s * 0.0180, -0.1100, 0.0100), 'Y', 'X') for s in (1, -1)],
                       segs=3))
    b.loft('pad', [S(-0.2310, 0.0340, 0.1100, 0.008, -0.0360), S(-0.2350, 0.0360, 0.1140, 0.009, -0.0360),
                   S(-0.2420, 0.0360, 0.1140, 0.009, -0.0360), S(-0.2450, 0.0320, 0.1080, 0.009, -0.0360)],
           mat='rubber', segs=5, interp=0)
    # lower strut closing the frame under the tank
    b.profile('strut', _fillet([(-0.0120, -0.0290), (-0.2100, -0.0830), (-0.2100, -0.0915), (-0.0120, -0.0385)], 0.002, 2),
              0.0150, mat='secondary', round=0.0035, bevel=0.0)
    # coolant tank: steel bottle slung under the comb on two bands
    TZ, TR = -0.0345, 0.0170
    b.lathe('tank', [(-0.1800, 0.0050), (-0.1785, 0.0100), (-0.1750, 0.0140), (-0.1690, TR), (-0.0640, TR),
                     (-0.0580, 0.0140), (-0.0545, 0.0100), (-0.0530, 0.0065)], loc=(0, 0, TZ), mat='bare', segs=32)
    for y in (-0.0820, -0.1510):
        b.tube('band%d' % int(-y * 1e3), TR + 0.0014, TR - 0.0004, 0.0090, (0, y, TZ), mat='metal', segs=32, bevel=0.0004)
        b.box('hang%d' % int(-y * 1e3), (0.0140, 0.0090, 0.0060), (0, y, TZ + TR + 0.0020), mat='metal', bevel=0.0010)
    b.tube('stripe', TR + 0.0003, TR - 0.0004, 0.0060, (0, -0.1160, TZ), mat='accent', segs=32, bevel=0)
    # valve and hose into the base
    b.cyl('valve', 0.0050, 0.0120, (0, -0.0480, TZ), mat='metal', segs=6, bevel=0.0005)
    b.cyl('valve_n', 0.0036, 0.0080, (0, -0.0390, TZ), mat='copper', segs=12, bevel=0.0003)
    _rod(b, 'hose', (0, -0.0370, TZ), (0, -0.0100, -0.0240), 0.0028, mat='rubber', segs=10, bevel=0)
    # sight glass (left) and label (right)
    b.box('gauge', (0.0010, 0.0340, 0.0050), (-TR - 0.0002, -0.1180, TZ), mat='lens', bevel=0)
    b.text('t_cool', "COOLANT", 0.0028, (TR, -0.1180, TZ), side='right')
    for s in (1, -1):
        b.screw('bs%d' % s, (s * SI_W / 2, -0.0070, 0.0100), axis=_sx(s), r=0.0022, kind='hex')
        b.screw('bt%d' % s, (s * SI_W / 2, -0.0070, -0.0200), axis=_sx(s), r=0.0022, kind='hex')


@part(id="laser_stock_fold", name="LR-4 Folding Skeleton Stock", slot="stock", fits=["laser"],
      mods=dict(recoil=0.10, spread=0.08, adsTime=-0.05, mobility=0.05),
      desc="Side-folding steel tube stock with a small cheek saddle: light and compact, less steady when the beam is held.")
def laser_stock_fold(b):
    _stock_base(b, 0.020, mat='metal')
    # hinge knuckles on the right, latch button on the left
    _cyls(b, 'knuckle', [(0.0062, 0.0150, (0.0200, -0.0170, z)) for z in (0.0120, -0.0060, -0.0240)], axis='Z',
          mat='metal', segs=16, bevel=0.0006)
    b.cyl('hinge_pin', 0.0026, 0.0600, (0.0200, -0.0170, -0.0060), axis='Z', mat='bare', segs=12, bevel=0.0003)
    b.cyl('latch', 0.0045, 0.0040, (-0.0225, -0.0110, 0.0040), axis='X', mat='accent', segs=16, bevel=0.0006)
    # tube frame
    b.cyl('upper', 0.0065, 0.1960, (0, -0.1180, 0.0100), axis='Y', mat='metal', segs=24, bevel=0.0006)
    _rod(b, 'lower', (0, -0.2140, -0.0760), (0, -0.0180, -0.0220), 0.0055, mat='metal', segs=20, bevel=0.0006)
    b.loft('yoke', [S(-0.0340, 0.0240, 0.0500, 0.008, -0.0050), S(-0.0200, 0.0340, 0.0560, 0.008, -0.0045)],
           mat='metal', bevel=0.0007, segs=4, interp=0)
    # cheek saddle
    sad = b.loft('saddle', [S(-0.1650, 0.0200, 0.0160, 0.007, 0.0130), S(-0.1580, 0.0260, 0.0220, 0.010, 0.0135),
                            S(-0.0800, 0.0260, 0.0220, 0.010, 0.0135), S(-0.0720, 0.0200, 0.0160, 0.007, 0.0130)],
                 mat='secondary', segs=5, interp=1)
    b.cut(sad, _slots(b, 'sad_gr', [(0.0600, 0.0024, 0.0020, (s * 0.0130, -0.1190, 0.0140), 'Y', 'X') for s in (1, -1)],
                      segs=3))
    # butt plate: open steel frame with a rubber face
    plate = b.profile('butt', _fillet([(-0.2080, 0.0220), (-0.2260, 0.0220), (-0.2260, -0.0920), (-0.2080, -0.0920)],
                                      [0.004, 0.006, 0.006, 0.004]), 0.0320, mat='metal', round=0.0050, bevel=0.0)
    b.cut(plate, _slots(b, 'butt_win', [(0.0440, 0.0140, 0.05, (0, -0.2170, -0.0330), 'Z', 'Y')]))
    pad = b.loft('pad', [S(-0.2255, 0.0300, 0.1120, 0.008, -0.0350), S(-0.2290, 0.0320, 0.1160, 0.009, -0.0350),
                         S(-0.2350, 0.0320, 0.1160, 0.009, -0.0350), S(-0.2380, 0.0280, 0.1100, 0.009, -0.0350)],
                 mat='rubber', segs=5, interp=0)
    b.cut(pad, _boxes(b, 'pad_gr', [((0.05, 0.0030, 0.0016), (0, -0.2380, -0.0800 + i * 0.0100)) for i in range(10)]))
    for s in (1, -1):
        b.screw('bs%d' % s, (s * SI_W / 2, -0.0080, -0.0200), axis=_sx(s), r=0.0022, kind='hex')
        b.screw('ps%d' % s, (s * 0.0160, -0.2170, 0.0100), axis=_sx(s), r=0.0020, kind='torx')
        b.screw('pt%d' % s, (s * 0.0160, -0.2170, -0.0760), axis=_sx(s), r=0.0020, kind='torx')
