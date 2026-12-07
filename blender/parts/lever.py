"""Lever platform (group `lever`): the Harlan & Voss Model 9 "Drover", a lever-action rifle in .475 H&V (fictional).

Tube magazine under the barrel, walnut furniture, exposed hammer, side ejection, a short scout rail on top.

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    body    y [-0.160, 0]  z [-0.044, 0.0205], 32 mm wide; rear deck (hammer) y [-0.160, -0.131] at z = -0.010
    rail    y [-0.116, 0.014], top surface z = 0.030
    tube    magazine axis z = -0.0235 (socket rotated so the tube part's -Z runs forward)
    lever   pivot (0, -0.042, -0.0495); bar under the body, trigger bow, loop under the wrist back to y = -0.256
    wrist   stock socket (0, -0.160, -0.027); wrist top line WT(y), bottom line WB(y) (shared with the stocks)
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

RX_L = 0.160
RX_W = 0.032
TOP = 0.0205
BOT = -0.044
DECK = -0.010
RAIL_TOP = TOP + 0.0095
TUBE_Z = -0.0235
TUBE_R = 0.0090
PIVOT = (0.0, -0.042, -0.0495)
STOCK_Z = (DECK + BOT) / 2          # -0.027
CH_R = 0.0128                       # barrel channel radius in every forend
HANG_Y = 0.300                      # barrel band / tube hanger station


def WB(y):
    """Wrist bottom line (receiver space)."""
    return BOT - 0.17 * max(0.0, -RX_L - y)


def WT(y):
    """Wrist top line (receiver space)."""
    return DECK - 0.12 * max(0.0, -RX_L - y)


def LT(y):
    """Top edge of the lever where it lies under the body and the wrist."""
    return WB(y) - 0.0018


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def TB(y, w, top, bot, rt=0.004, rb=None, x=0.0):
    """Loft section given by its top and bottom z."""
    return dict(y=y, w=w, h=top - bot, z=(top + bot) / 2, r=rt, rt=rt, rb=rt if rb is None else rb, x=x)


def _fillet(pts, r, n=4):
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


def _rrect(y0, y1, z0, z1, r, n=3):
    return _fillet([(y0, z0), (y1, z0), (y1, z1), (y0, z1)], r, n)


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


def _slots(b, name, items, mat='primary', bevel=0.0, node=None, segs=6):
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


def _prof_cut(b, target, pts, width, x=0.0, r=0.003):
    return b.cut(target, b.profile('pc', _fillet(pts, r), width, loc=(x, 0, 0), bevel=0))


def _to_mag_frame(b):
    """Tubes are authored in the gun frame (axis +Y); turn +Y onto -Z as the magazine slot wants.
    The receiver's magazine socket (rot 90,0,0) turns it back."""
    R = Matrix.Rotation(math.radians(-90), 4, 'X')
    for ob in b.objs:
        ob.matrix_basis = R @ ob.matrix_basis
    for s in b.sockets:
        s['obj'].matrix_basis = R @ s['obj'].matrix_basis
    for f in b.fxs:
        f['obj'].matrix_basis = R @ f['obj'].matrix_basis


# .475 H&V rimmed straight-wall cartridge, rim at 0, bullet toward +Y
CART_L = 0.060
_CASE = [(0.0, 0.0068), (0.0004, 0.0074), (0.0018, 0.0074), (0.0022, 0.0064), (0.0450, 0.0062), (0.0462, 0.0058)]
_BULLET = [(0.0455, 0.0059), (0.0520, 0.0058), (0.0565, 0.0046), (0.0592, 0.0026), (0.0600, 0.0004)]


def _round(b, i, loc, segs=12):
    nm = 'round_%d' % i
    b.lathe(nm + '_case', _CASE, loc=loc, mat='brass', segs=segs, node=nm)
    b.lathe(nm + '_bullet', _BULLET, loc=loc, mat='copper', segs=segs, node=nm)


# ============================================================================ receiver
@part(id="lever_receiver", name="Harlan & Voss Model 9 Drover Receiver", slot="receiver",
      base={"class": "rifle", "action": "lever", "cycleTime": 0.45, "feed": "tube", "damage": 68, "fireRate": 110,
            "recoil": 2.4, "spread": 1.6, "adsSpread": 0.06, "adsTime": 0.26, "mobility": 0.98, "range": 110,
            "velocity": 620, "loudness": 1.25, "modes": ["semi"], "caliber": ".475 H&V"},
      props=dict(platform="LEVER", boltTravel=0.045, leverPivot=[PIVOT[0], PIVOT[1], PIVOT[2]], leverAngle=55),
      desc="Flat-sided steel lever action with side ejection, an exposed hammer, a loading gate and a short "
           "scout rail; the big loop under the wrist cycles a round bolt out of the rear.")
def lever_receiver(b):
    xs = RX_W / 2
    # ================= body silhouette (pillowed sides), with the lever hanger under the front
    pts = [(0.0, TOP), (-0.116, TOP), (-0.131, DECK), (-RX_L, DECK), (-RX_L, BOT), (-0.082, BOT), (-0.066, -0.0565),
           (-0.022, -0.0565), (-0.004, -0.0460), (0.0, -0.0440)]
    rad = [0.0015, 0.007, 0.009, 0.0015, 0.0015, 0.010, 0.008, 0.010, 0.002, 0.0]
    body = b.profile('body', _fillet(pts, rad, 5), RX_W, round=0.0045, bevel=0.0007)
    # bolt tunnel, hammer slot, lever slot through the hanger
    b.cut(body, b.cyl('tunnel', 0.0091, 0.130, (0, -0.0780, 0), segs=28, bevel=0))
    b.cut(body, b.box('ham_slot', (0.0086, 0.040, 0.034), (0, -0.1460, -0.0100), bevel=0))
    b.cut(body, b.box('lev_slot', (0.0112, 0.150, 0.020), (0, -0.0900, -0.0530), bevel=0))
    # ejection port (right): machined surround, then the pocket down to the bolt
    b.cut(body, b.profile('port_sur', _rrect(-0.0930, -0.0260, -0.0085, 0.0155, 0.0045), 0.004,
                          loc=(xs + 0.0008, 0, 0), bevel=0))
    b.cut(body, b.profile('port', _rrect(-0.0890, -0.0300, -0.0055, 0.0125, 0.0030), 0.016, loc=(0.0115, 0, 0),
                          bevel=0))
    # loading gate (right): recess + sprung steel gate
    b.cut(body, _slots(b, 'gate_rec', [(0.046, 0.0150, 0.0030, (xs, -0.0560, -0.0240), 'Y', 'X')], segs=8))
    gate = _slots(b, 'gate', [(0.042, 0.0112, 0.0014, (xs - 0.0010, -0.0560, -0.0240), 'Y', 'X')], mat='bare',
                  bevel=0.0004, segs=8)
    b.cut(gate, _slots(b, 'gate_dim', [(0.016, 0.0050, 0.0012, (xs, -0.0480, -0.0240), 'Y', 'X')], segs=6))
    b.screw('gate_sc', (xs - 0.0004, -0.0710, -0.0240), axis='X', r=0.0017, height=0.0008, kind='slot')
    # recessed calibre panel behind the port (right)
    b.cut(body, b.profile('rear_panel', _rrect(-0.1340, -0.0980, -0.0300, -0.0130, 0.003), 0.0020,
                          loc=(xs, 0, 0), bevel=0))
    # sight-line flute along the upper flats and a panel line above the trigger group
    b.cut(body, _slots(b, 'flutes', [(0.074, 0.0030, 0.0016, (s * xs, -0.0620, 0.0178), 'Y', 'X') for s in (-1,)],
                       segs=4))
    b.cut(body, _boxes(b, 'seams', [((0.0016, 0.0900, 0.0009), (s * xs, -0.1120, -0.0365)) for s in (1, -1)]))
    # left side plate (raised) with four slotted screws
    sp = [(-0.1080, -0.0330), (-0.0200, -0.0330), (-0.0140, -0.0200), (-0.0140, 0.0080), (-0.0260, 0.0125),
          (-0.1000, 0.0125), (-0.1120, 0.0020)]
    b.profile('side_plate', _fillet(sp, 0.005, 3), 0.0024, loc=(-xs, 0, 0), bevel=0.0005)
    xl = -xs - 0.0012
    for i, (y, z) in enumerate(((-0.0240, -0.0260), (-0.0240, 0.0060), (-0.1010, 0.0060), (-0.1010, -0.0270))):
        b.screw('sp_sc%d' % i, (xl, y, z), axis='-X', r=0.0020, height=0.0008, kind='slot')
    for i, (y, z) in enumerate(((-0.0140, 0.0080), (-0.0120, -0.0300), (-0.0950, -0.0390))):
        b.screw('rs_sc%d' % i, (xs, y, z), axis='X', r=0.0019, height=0.0008, kind='slot')
    b.screw('rs_hex', (xs, -0.1480, -0.0050), axis='X', r=0.0022, height=0.0009, kind='hex')
    # front face: barrel ring and magazine-tube ring
    b.lathe('bbl_ring', [(0.0, 0.0138), (0.0012, 0.0142), (0.0018, 0.0130)], mat='metal', segs=32)
    b.tube('mag_ring', 0.0112, 0.0091, 0.0016, (0, 0.0008, TUBE_Z), mat='metal', segs=28)

    # ================= scout rail on a low saddle, overhanging the barrel breech
    b.loft('rail_base', [S(-0.1170, 0.0180, 0.0030, 0.0012, TOP + 0.0006), S(-0.1130, 0.0200, 0.0036, 0.0014, TOP + 0.0006),
                         S(0.0100, 0.0200, 0.0036, 0.0014, TOP + 0.0006), S(0.0145, 0.0170, 0.0030, 0.0012, TOP + 0.0006)],
           mat='metal', bevel=0.0004, segs=3, interp=0)
    b.loft('rail_nose', [S(-0.0020, 0.0170, 0.0052, 0.0016, TOP - 0.0022), S(0.0090, 0.0160, 0.0046, 0.0016, TOP - 0.0019),
                         S(0.0140, 0.0130, 0.0030, 0.0012, TOP - 0.0011)], mat='metal', bevel=0.0004, segs=3, interp=1)
    b.rail('top_rail', 0.130, (0, -0.1160, TOP + 0.0018))
    for i, y in enumerate((-0.1010, -0.0510, -0.0010)):
        b.screw('rl_sc%d' % i, (0, y, TOP + 0.0018 + 0.0052), axis='Z', r=0.0017, height=0.0006, kind='hex')

    # ================= bolt (slides out of the rear over the hammer)
    bolt = b.cyl('bolt', 0.0086, 0.1070, (0, -0.0755, 0), mat='bare', segs=28, bevel=0.0006, node='anim_bolt')
    b.cut(bolt, _slots(b, 'bolt_fl', [(0.040, 0.0042, 0.0030, (0.0086, -0.0620, 0.0040), 'Y', 'X')], segs=5))
    b.cut(bolt, _boxes(b, 'bolt_fl2', [((0.0060, 0.0600, 0.0040), (0.0086, -0.0600, -0.0075), (0, 35, 0))]))
    b.box('extractor', (0.0016, 0.0200, 0.0034), (0.0084, -0.0400, 0.0040), mat='metal', bevel=0.0004,
          node='anim_bolt')
    b.cyl('ext_pin', 0.0010, 0.0022, (0.0088, -0.0480, 0.0040), axis='X', mat='metal', segs=8, bevel=0,
          node='anim_bolt')
    b.cyl('fpin', 0.0030, 0.0030, (0, -0.1300, 0.0010), mat='metal', segs=16, bevel=0.0004, node='anim_bolt')
    _cyls(b, 'bolt_rings', [(0.0088, 0.0012, (0, -0.1210 - i * 0.0026, 0)) for i in range(2)], axis='Y', mat='metal',
          segs=28, node='anim_bolt')
    b.box('port_floor', (0.0180, 0.0600, 0.0010), (0.0040, -0.0600, -0.0098), mat='metal', bevel=0)

    # ================= hammer (exposed), hammer screw
    hm = [(-0.1330, -0.0220), (-0.1318, 0.0105), (-0.1360, 0.0155), (-0.1460, 0.0150), (-0.1580, 0.0205),
          (-0.1700, 0.0235), (-0.1730, 0.0200), (-0.1610, 0.0140), (-0.1530, 0.0050), (-0.1505, -0.0220)]
    ham = b.profile('hammer', _fillet(hm, [0, 0.002, 0.003, 0.004, 0.004, 0.0015, 0.0015, 0.004, 0.005, 0], 3), 0.0076,
                    mat='metal', round=0.0014, bevel=0.0004)
    b.cut(ham, _boxes(b, 'ham_serr', [((0.012, 0.0010, 0.0030), (0, -0.1600 - i * 0.0024, 0.0222 + i * 0.0006), (-14, 0, 0))
                                      for i in range(5)]))
    for s in (1, -1):
        b.screw('ham_sc%d' % s, (s * xs, -0.1440, -0.0235), axis='X' if s > 0 else '-X', r=0.0026, height=0.0009,
                kind='slot')

    # ================= tangs (inlet into the stock wrist)
    ut = [(-0.1540, DECK + 0.0002), (-0.1600, DECK + 0.0012), (-0.2150, WT(-0.2150) + 0.0012),
          (-0.2200, WT(-0.2200) - 0.0010), (-0.2150, WT(-0.2150) - 0.0030), (-0.1540, DECK - 0.0030)]
    b.profile('tang_up', _fillet(ut, [0, 0.001, 0.002, 0.002, 0, 0], 3), 0.0130, round=0.0014, bevel=0.0004)
    b.screw('tang_sc', (0, -0.2020, WT(-0.2020) + 0.0010), axis='Z', r=0.0026, height=0.0008, kind='slot')
    lt = [(-0.1540, BOT + 0.0030), (-0.2220, WB(-0.2220) + 0.0030), (-0.2270, WB(-0.2270) + 0.0010),
          (-0.2220, WB(-0.2220) - 0.0011), (-0.1540, BOT - 0.0011)]
    b.profile('tang_lo', _fillet(lt, [0, 0.002, 0.002, 0.001, 0], 3), 0.0120, round=0.0010, bevel=0.0004)

    # ================= trigger, cross-bolt safety, saddle ring
    trig = [(-0.1080, -0.0430), (-0.1165, -0.0430), (-0.1188, -0.0550), (-0.1178, -0.0625), (-0.1130, -0.0685),
            (-0.1094, -0.0690), (-0.1114, -0.0625), (-0.1122, -0.0550)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0056, mat='metal', round=0.0011, bevel=0.0004)
    b.cyl('safety', 0.0036, RX_W + 0.0050, (0, -0.1440, -0.0355), axis='X', mat='metal', segs=20, bevel=0.0006)
    b.tube('safety_band', 0.0040, 0.0030, 0.0012, (-xs - 0.0012, -0.1440, -0.0355), axis='X', mat='accent', segs=20)
    b.cyl('ring_stud', 0.0034, 0.0050, (-xs - 0.0020, -0.1280, -0.0080), axis='X', mat='metal', segs=16,
          bevel=0.0006)
    b.cyl('ring_eye', 0.0020, 0.0052, (-xs - 0.0048, -0.1280, -0.0080), axis='Y', mat='metal', segs=12, bevel=0.0004)
    b.tube('saddle_ring', 0.0095, 0.0078, 0.0018, (-xs - 0.0058, -0.1280, -0.0160), axis='X', mat='bare', segs=28,
           bevel=0.0004)
    # lever pivot screw
    for s in (1, -1):
        b.screw('piv_sc%d' % s, (s * xs, PIVOT[1], PIVOT[2]), axis='X' if s > 0 else '-X', r=0.0034, height=0.0010,
                kind='slot')

    # ================= lever: bar under the body, trigger bow, loop under the wrist; link up into the body
    lo = [(-0.0340, -0.0458), (-RX_L, LT(-RX_L)), (-0.2440, LT(-0.2440)), (-0.2560, -0.0720), (-0.2560, -0.0960),
          (-0.2440, -0.1085), (-0.1620, -0.1045), (-0.1470, -0.0940), (-0.1390, -0.0820), (-0.1280, -0.0795),
          (-0.0930, -0.0795), (-0.0800, -0.0680), (-0.0740, -0.0535), (-0.0400, -0.0535), (-0.0330, -0.0500)]
    lr = [0.002, 0, 0.008, 0.010, 0.010, 0.012, 0.012, 0.010, 0.006, 0.004, 0.008, 0.008, 0.004, 0.002, 0.002]
    lev = b.profile('lever', _fillet(lo, lr, 4), 0.0104, mat='metal', bevel=0.0020, node='anim_lever')
    _prof_cut(b, lev, [(-0.0840, -0.0520), (-0.1330, -0.0520), (-0.1340, -0.0700), (-0.1270, -0.0740),
                       (-0.0950, -0.0740), (-0.0865, -0.0660)], 0.03, r=0.004)
    _prof_cut(b, lev, [(-0.1455, -0.0520), (-0.2420, LT(-0.2420) - 0.0058), (-0.2495, -0.0740), (-0.2495, -0.0940),
                       (-0.2410, -0.1020), (-0.1630, -0.0982), (-0.1520, -0.0900), (-0.1440, -0.0780),
                       (-0.1415, -0.0620)], 0.03, r=0.007)
    b.cyl('lev_boss', 0.0046, 0.0100, PIVOT, axis='X', mat='metal', segs=20, bevel=0.0004, node='anim_lever')
    b.profile('lev_link', _fillet([(-0.0660, -0.0480), (-0.0840, -0.0480), (-0.0810, -0.0340), (-0.0700, -0.0340)],
                                  0.002, 2), 0.0060, mat='bare', bevel=0.0004, node='anim_lever')

    # ================= markings
    b.text('m_maker', "HARLAN & VOSS", 0.0030, (xl - 0.0001, -0.0620, 0.0020), side='left')
    b.text('m_model', "MODEL 9 DROVER", 0.0024, (xl - 0.0001, -0.0620, -0.0050), side='left')
    b.text('m_cal', ".475 H&V", 0.0030, (xs - 0.0009, -0.1160, -0.0215), side='right')
    b.text('m_serial', "HV904417", 0.0022, (xs + 0.0001, -0.1200, -0.0390), side='right')
    b.text('m_safe', "S", 0.0026, (-xs - 0.0001, -0.1520, -0.0355), side='left')

    # ================= sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['lever'], default='lever_barrel_20')
    b.socket('magazine', (0, 0, TUBE_Z), slot='magazine', rot=(90, 0, 0), tags=['lever'], default='lever_mag_7',
             label='Magazine Tube')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['lever'], default='lever_fe_slim', label='Forend')
    b.socket('stock', (0, -RX_L, STOCK_Z), slot='stock', tags=['lever'], default='lever_stock_straight')
    b.socket('optic', (0, -0.0510, RAIL_TOP + 0.0018), slot='optic', tags=['pic'], default='opt_irons')
    b.fx('eject', (0.0170, -0.0600, 0.0040))
    b.fx('sight', (0, -0.1000, RAIL_TOP + 0.0158))
    b.fx('hand_r', (0, -0.2100, (WT(-0.2100) + WB(-0.2100)) / 2), rot=(-62, 0, 0))


# ============================================================================ barrels
def _bore(b, target, L, r=0.0060):
    b.cut(target, b.lathe('bore', [(L - 0.040, r), (L - 0.0008, r), (L + 0.001, r + 0.0012)], segs=20))


def _front_sight(b, L, zt, back=0.022):
    """Ramp and brass-bead blade; its front edge is `back` behind the muzzle."""
    y1 = L - back
    ramp = [(y1 - 0.0420, zt - 0.0015), (y1, zt - 0.0015), (y1, zt + 0.0075), (y1 - 0.0120, zt + 0.0075)]
    rp = b.profile('fs_ramp', _fillet(ramp, [0, 0, 0.0015, 0.003], 3), 0.0070, mat='metal', round=0.0012, bevel=0.0004)
    b.cut(rp, _boxes(b, 'fs_serr', [((0.012, 0.0010, 0.0016), (0, y1 - 0.0180 - i * 0.0036, zt + 0.0050 - i * 0.00105),
                                     (16.7, 0, 0)) for i in range(6)]))
    blade = [(y1 - 0.0105, zt + 0.0070), (y1 - 0.0015, zt + 0.0070), (y1 - 0.0015, zt + 0.0150),
             (y1 - 0.0050, zt + 0.0150)]
    b.profile('fs_blade', _fillet(blade, [0, 0, 0.0008, 0.0015], 2), 0.0022, mat='metal', bevel=0.0003)
    b.cyl('fs_bead', 0.0013, 0.0020, (0, y1 - 0.0052, zt + 0.0142), mat='brass', segs=12, bevel=0)


def _hanger(b, rbar):
    """Ring that carries the magazine tube, on a stud dovetailed into the barrel's underside."""
    b.tube('hang_ring', 0.0114, TUBE_R + 0.0001, 0.0110, (0, HANG_Y, TUBE_Z), mat='metal', segs=28, bevel=0.0005)
    b.box('hang_web', (0.0090, 0.0110, 0.0080), (0, HANG_Y, -rbar - 0.0020), mat='metal', bevel=0.0006)
    b.screw('hang_sc', (0.0045, HANG_Y, -rbar - 0.0022), axis='X', r=0.0016, height=0.0007, kind='slot')


def _round_barrel(b, L, r0, r1, thread):
    """Tapered round barrel; with `thread` the tip is an 18 mm threaded journal behind a jam collar."""
    def rad(y):
        return r0 + (r1 - r0) * max(0.0, y - 0.030) / (L - 0.030)
    pts = [(-0.0200, 0.0090), (-0.0004, 0.0090), (0.0, r0 + 0.0012), (0.0140, r0 + 0.0012), (0.0160, r0),
           (0.0300, r0)]
    if thread:
        pts += [(L - 0.0170, rad(L - 0.0170)), (L - 0.0160, 0.0106), (L - 0.0115, 0.0106), (L - 0.0105, 0.0090),
                (L - 0.0010, 0.0090), (L, 0.0082)]
    else:
        pts += [(L - 0.0100, rad(L - 0.0100)), (L - 0.0090, r1 + 0.0008), (L - 0.0020, r1 + 0.0008), (L, r1)]
    bar = b.lathe('barrel', pts, mat='metal', segs=32)
    _bore(b, bar, L)
    return rad


@part(id="lever_barrel_20", name="20\" Round Rifle Barrel", slot="barrel", fits=["lever"], mods={},
      desc="508 mm tapered round barrel with a ramp front sight and an 18 mm threaded muzzle. The balanced default.")
def lever_barrel_20(b):
    L = 0.508
    rad = _round_barrel(b, L, 0.0108, 0.0092, True)
    _hanger(b, rad(HANG_Y))
    _front_sight(b, L, rad(L - 0.040), back=0.024)
    b.text('t_cal', ".475 H&V", 0.0024, (-rad(0.060) - 0.0001, 0.2850 + 0.060, 0.0), side='left')
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))


@part(id="lever_barrel_16", name="16\" Carbine Barrel", slot="barrel", fits=["lever"],
      mods=dict(mobility=0.05, adsTime=-0.07, range=-0.15, velocity=-0.07, loudness=0.08, recoil=0.06),
      desc="406 mm saddle-carbine barrel with a full barrel band and a plain crowned muzzle: quick in the hands, "
           "louder and shorter-ranged.")
def lever_barrel_16(b):
    L = 0.406
    rad = _round_barrel(b, L, 0.0106, 0.0086, False)
    # full band around barrel and magazine tube
    rb = rad(HANG_Y)
    top, bot = rb + 0.0022, TUBE_Z - TUBE_R - 0.0022
    w = 2 * (rb + 0.0024)
    band = b.loft('band', [TB(HANG_Y - 0.0070, w - 0.0012, top - 0.0006, bot + 0.0006, w / 2),
                           TB(HANG_Y - 0.0058, w, top, bot, w / 2), TB(HANG_Y + 0.0058, w, top, bot, w / 2),
                           TB(HANG_Y + 0.0070, w - 0.0012, top - 0.0006, bot + 0.0006, w / 2)],
                  mat='metal', segs=8, interp=0)
    b.cut(band, b.cyl('band_b', rb + 0.0001, 0.03, (0, HANG_Y, 0), segs=32, bevel=0))
    b.cut(band, b.cyl('band_t', TUBE_R + 0.0001, 0.03, (0, HANG_Y, TUBE_Z), segs=28, bevel=0))
    b.cyl('band_pin', 0.0019, w + 0.0016, (0, HANG_Y, -0.0122), axis='X', mat='bare', segs=12, bevel=0.0003)
    _front_sight(b, L, rad(L - 0.030), back=0.012)
    b.fx('muzzle', (0, L, 0))


@part(id="lever_barrel_24", name="24\" Octagonal Heavy Barrel", slot="barrel", fits=["lever"],
      mods=dict(range=0.18, velocity=0.07, recoil=-0.10, spread=-0.10, mobility=-0.07, adsTime=0.10),
      desc="610 mm full-octagon heavy barrel turned down to an 18 mm threaded muzzle: flatter and steadier, "
           "long and nose-heavy.")
def lever_barrel_24(b):
    L = 0.610
    RO = 0.0119                                  # across corners; 22 mm across the flats
    flat = RO * math.cos(math.radians(22.5))
    y_oct = L - 0.0360
    b.lathe('shank', [(-0.0200, 0.0090), (-0.0004, 0.0090), (0.0, 0.0122), (0.0100, 0.0122), (0.0112, 0.0112)],
            mat='metal', segs=32)
    b.lathe('oct', [(0.0100, RO), (y_oct - 0.0030, RO), (y_oct, RO - 0.0016)], rot=(0, 22.5, 0), mat='metal', segs=8,
            bevel=0.0005)
    nose = b.lathe('nose', [(y_oct - 0.0010, 0.0100), (L - 0.0170, 0.0100), (L - 0.0160, 0.0106), (L - 0.0115, 0.0106),
                            (L - 0.0105, 0.0090), (L - 0.0010, 0.0090), (L, 0.0082)], mat='metal', segs=32)
    _bore(b, nose, L)
    _hanger(b, flat)
    _front_sight(b, L, flat, back=0.040)
    b.text('t_cal', ".475 H&V", 0.0026, (-flat - 0.0001, 0.3450, 0.0), side='left')
    b.text('t_maker', "HARLAN & VOSS", 0.0022, (0.0, 0.3450, flat + 0.0001), side='top')
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))


# ============================================================================ magazine tubes
def _mag_tube(b, n, end, slots=()):
    """Tube in the gun frame relative to the magazine socket (axis +Y at z = 0). `slots` = cartridge indices
    (counted from the receiver) that get a witness slot; those cartridges become round_0.. (the rest stay hidden
    inside the steel tube and are not modelled)."""
    y0 = -0.0100
    t = b.tube('tube', TUBE_R, 0.0079, end - y0, (0, (end + y0) / 2, 0), mat='metal', segs=28, bevel=0.0004)
    head0 = -0.0350
    if slots:
        b.cut(t, _slots(b, 'witness', [(0.034, 0.0052, 0.030, (0, head0 + CART_L * k + 0.0240, 0.0), 'Y', 'X')
                                       for k in slots], segs=6))
        for i, k in enumerate(reversed(list(slots))):
            _round(b, i, (0, head0 + CART_L * k, 0))
        b.cyl('spring_liner', 0.0070, 0.0300, (0, head0 + CART_L * (max(slots) + 1) + 0.0160, 0), mat='accent',
              segs=16, bevel=0.0006)
    # knurled end cap with a cross screw
    cap = b.lathe('cap', [(-0.0040, 0.0094), (0.0, 0.0098), (0.0100, 0.0098), (0.0118, 0.0090), (0.0138, 0.0064),
                          (0.0145, 0.0002)], loc=(0, end, 0), mat='metal', segs=32)
    b.cut(cap, _boxes(b, 'cap_kn', [((0.0016, 0.0085, 0.0030),
                                     (0.0098 * math.sin(math.radians(a)), end + 0.0050, 0.0098 * math.cos(math.radians(a))),
                                     (0, a, 0)) for a in range(0, 360, 20)]))
    b.cyl('cap_pin', 0.0016, 0.0204, (0, end + 0.0050, 0), axis='X', mat='bare', segs=10, bevel=0.0003)
    b.cyl('stud', 0.0026, 0.0060, (0, end - 0.0300, -0.0110), axis='Z', mat='metal', segs=12, bevel=0.0004)
    b.tube('swivel', 0.0064, 0.0046, 0.0026, (0, end - 0.0300, -0.0180), axis='X', mat='bare', segs=20, bevel=0.0003)
    _to_mag_frame(b)


@part(id="lever_mag_7", name="7-Round Rifle Tube", slot="magazine", fits=["lever"], mods={},
      props=dict(magSize=7, reloadTime=0.55, visibleRounds=1),
      desc="Seven-round tube that stops just short of a 20-inch muzzle, with one witness slot near the cap.")
def lever_mag_7(b):
    _mag_tube(b, 7, 0.465, slots=(6,))


@part(id="lever_mag_5", name="5-Round Carbine Tube", slot="magazine", fits=["lever"],
      mods=dict(mobility=0.03, adsTime=-0.03),
      props=dict(magSize=5, reloadTime=0.52, visibleRounds=0),
      desc="Short five-round tube sized for the carbine barrel: light at the muzzle, empties quickly.")
def lever_mag_5(b):
    _mag_tube(b, 5, 0.365)


@part(id="lever_mag_10", name="10-Round Full-Length Tube", slot="magazine", fits=["lever"],
      mods=dict(mobility=-0.04, adsTime=0.05, recoil=-0.03),
      props=dict(magSize=10, reloadTime=0.58, visibleRounds=4),
      desc="Ten-round tube the length of a 24-inch barrel with four witness slots: a lot of rounds, a lot of "
           "weight out front.")
def lever_mag_10(b):
    _mag_tube(b, 10, 0.585, slots=(6, 7, 8, 9))


# ============================================================================ forends
def _fe_core(b, body, Lf, tube=True):
    b.cut(body, b.cyl('chan', CH_R, Lf + 0.06, (0, Lf / 2, 0), segs=36, bevel=0))
    if tube:
        b.cut(body, b.cyl('thole', TUBE_R + 0.0005, Lf + 0.06, (0, Lf / 2, TUBE_Z), segs=28, bevel=0))


@part(id="lever_fe_slim", name="Slim Walnut Forend", slot="handguard", fits=["lever"], mods={},
      desc="Slender oiled-walnut forend around the tube, finished with a blued steel nose cap.")
def lever_fe_slim(b):
    Lf = 0.215
    T = 0.0030
    body = b.loft('fe', [TB(0.0, 0.0330, T, -0.0425, 0.002, 0.012), TB(0.0100, 0.0346, T, -0.0432, 0.002, 0.015),
                         TB(0.0700, 0.0372, T, -0.0445, 0.002, 0.017), TB(0.1400, 0.0368, T, -0.0440, 0.002, 0.017),
                         TB(Lf - 0.0100, 0.0332, T, -0.0405, 0.002, 0.015), TB(Lf, 0.0326, T, -0.0400, 0.002, 0.015)],
                  mat='wood', interp=3)
    _fe_core(b, body, Lf)
    b.cut(body, _slots(b, 'fe_groove', [(0.130, 0.0050, 0.0030, (s * 0.0186, 0.1050, -0.0080), 'Y', 'X')
                                        for s in (1, -1)], segs=5))
    cap = b.loft('cap', [TB(Lf - 0.0020, 0.0340, T + 0.0006, -0.0408, 0.002, 0.0155),
                         TB(Lf, 0.0344, T + 0.0006, -0.0410, 0.002, 0.0155),
                         TB(Lf + 0.0110, 0.0338, T + 0.0004, -0.0404, 0.002, 0.0155),
                         TB(Lf + 0.0160, 0.0290, T - 0.0020, -0.0366, 0.002, 0.0135)], mat='metal', bevel=0.0005,
                 segs=6, interp=1)
    _fe_core(b, cap, Lf + 0.02)
    for s in (1, -1):
        b.screw('cap_sc%d' % s, (s * 0.0171, Lf + 0.0060, -0.0120), axis='X' if s > 0 else '-X', r=0.0020,
                height=0.0008, kind='slot')
    b.fx('hand_l', (0, 0.1100, -0.0445))


@part(id="lever_fe_beaver", name="Beavertail Walnut Forend", slot="handguard", fits=["lever"],
      mods=dict(recoil=-0.05, spread=-0.04, adsTime=0.03, mobility=-0.02),
      desc="Broad flat-bottomed walnut forend clamped by a steel barrel band: fills the hand and steadies the "
           "muzzle at the cost of some bulk.")
def lever_fe_beaver(b):
    Lf = 0.235
    T = 0.0040
    body = b.loft('fe', [TB(0.0, 0.0330, T, -0.0428, 0.002, 0.010), TB(0.0120, 0.0380, T, -0.0445, 0.003, 0.012),
                         TB(0.0500, 0.0465, T, -0.0470, 0.004, 0.014), TB(0.1500, 0.0475, T, -0.0475, 0.004, 0.014),
                         TB(Lf - 0.0250, 0.0430, T, -0.0450, 0.004, 0.014), TB(Lf - 0.0060, 0.0380, T, -0.0420, 0.004, 0.014),
                         TB(Lf, 0.0330, T - 0.0015, -0.0390, 0.004, 0.013)], mat='wood', interp=3)
    _fe_core(b, body, Lf)
    # finger rails along the upper edge, and a row of grip flutes on the belly
    b.cut(body, _slots(b, 'fe_groove', [(0.140, 0.0070, 0.0040, (s * 0.0240, 0.1050, -0.0060), 'Y', 'X')
                                        for s in (1, -1)], segs=5))
    b.cut(body, _slots(b, 'fe_flutes', [(0.022, 0.0034, 0.0030, (s * 0.0236, 0.0600 + i * 0.0085, -0.0290), 'Z', 'X',
                                         (0, s * 14.0, 0)) for s in (1, -1) for i in range(11)], segs=3))
    # steel barrel band over wood and barrel
    yb = 0.1900
    bw, btop, bbot = 0.0492, 0.0150, -0.0485
    band = b.loft('band', [TB(yb - 0.0080, bw - 0.0014, btop - 0.0007, bbot + 0.0007, 0.014, 0.0145),
                           TB(yb - 0.0066, bw, btop, bbot, 0.014, 0.0145), TB(yb + 0.0066, bw, btop, bbot, 0.014, 0.0145),
                           TB(yb + 0.0080, bw - 0.0014, btop - 0.0007, bbot + 0.0007, 0.014, 0.0145)],
                  mat='metal', segs=6, interp=0)
    _fe_core(b, band, Lf)
    for s in (1, -1):
        b.screw('band_sc%d' % s, (s * bw / 2, yb, -0.0100), axis='X' if s > 0 else '-X', r=0.0024, height=0.0009,
                kind='slot')
    b.cyl('stud', 0.0028, 0.0060, (0, yb, bbot - 0.0025), axis='Z', mat='metal', segs=12, bevel=0.0004)
    b.tube('swivel', 0.0066, 0.0048, 0.0026, (0, yb, bbot - 0.0095), axis='X', mat='bare', segs=20, bevel=0.0003)
    b.fx('hand_l', (0, 0.1050, -0.0475))


@part(id="lever_fe_mlok", name="Alloy M-LOK Forend", slot="handguard", fits=["lever"],
      mods=dict(mobility=-0.03, adsTime=0.04, recoil=-0.03),
      desc="Machined alloy sleeve around barrel and tube with M-LOK slots on three faces for lights, lasers and "
           "grips; stiffer and heavier than walnut.")
def lever_fe_mlok(b):
    Lf = 0.270
    W, T, B = 0.0400, 0.0152, -0.0400
    HW = W / 2
    body = b.loft('fe', [TB(0.0, 0.0330, T - 0.0010, B - 0.0020, 0.010, 0.008), TB(0.0060, 0.0345, T, B - 0.0015, 0.011, 0.009),
                         TB(0.0240, W, T, B, 0.012, 0.010), TB(Lf - 0.0260, W, T, B, 0.012, 0.010),
                         TB(Lf - 0.0050, W - 0.0030, T - 0.0010, B + 0.0020, 0.012, 0.010),
                         TB(Lf, W - 0.0060, T - 0.0025, B + 0.0040, 0.012, 0.010)], bevel=0.0006, segs=5, interp=1)
    b.cut(body, b.loft('cavity', [TB(0.0050, W - 0.0064, T - 0.0026, B + 0.0052, 0.010, 0.008),
                                  TB(Lf - 0.0050, W - 0.0064, T - 0.0026, B + 0.0052, 0.010, 0.008)], segs=5, interp=0))
    _fe_core(b, body, Lf)
    ZS = -0.0125
    sl = []
    for yc in (0.0600, 0.1350, 0.2100):
        sl += [(0.032, 0.0070, 0.010, (s * HW, yc, ZS), 'Y', 'X') for s in (1, -1)]
        sl += [(0.032, 0.0070, 0.010, (0, yc, B), 'Y', 'Z')]
    b.cut(body, _slots(b, 'mlok', sl, segs=6))
    # upper vents (45 degree shoulders) and a scallop line
    vents = []
    for i in range(7):
        y = 0.0500 + i * 0.0300
        for s in (1, -1):
            vents.append((0.0150, 0.0050, 0.012, (s * (HW - 0.0040), y, T - 0.0040), 'Y', 'X', (0, -s * 45, 0)))
    b.cut(body, _slots(b, 'vents', vents, segs=5))
    b.cut(body, _boxes(b, 'lines', [((0.0016, Lf - 0.060, 0.0010), (s * HW, Lf / 2, -0.0300)) for s in (1, -1)]))
    # liner (dark) so slots do not show daylight, clamp screws, front lip
    b.tube('liner_b', CH_R + 0.0008, CH_R + 0.0001, Lf - 0.020, (0, Lf / 2, 0), mat='metal', segs=28, bevel=0)
    for s in (1, -1):
        for y in (0.0130, Lf - 0.0130):
            b.screw('sc%d_%d' % (s, int(y * 1000)), (s * (HW - (0.0015 if y < 0.02 else 0.0008)), y, ZS),
                    axis='X' if s > 0 else '-X', r=0.0022, height=0.0010, kind='torx')
    b.text('t_fe', "HARLAN & VOSS", 0.0024, (-HW - 0.0001, 0.0975, ZS), side='left')
    b.text('t_fe2', "M-9 ALLOY", 0.0024, (HW + 0.0001, 0.0975, ZS), side='right')
    mid = 0.1350
    b.socket('rail_bottom', (0, mid, B), slot='rail', tags=['mlok', 'bottom'], rot=(0, 180, 0))
    b.socket('rail_left', (-HW, mid, ZS), slot='rail', tags=['mlok', 'side'], rot=(0, -90, 0))
    b.socket('rail_right', (HW, mid, ZS), slot='rail', tags=['mlok', 'side'], rot=(0, 90, 0))
    b.fx('hand_l', (0, 0.1000, B))


# ============================================================================ stocks
# stock space: origin (0, -0.160, STOCK_Z) of the receiver; butt face at y = BUTT
BUTT = -0.300
HEEL, TOE = -0.0200, -0.1400


def _st(y):
    """Wrist top / bottom in stock space at stock-space y (valid back to the end of the loop)."""
    return WT(y - RX_L) - STOCK_Z, WB(y - RX_L) - STOCK_Z


def _wrist_secs():
    t0, b0 = _st(0.0)
    t1, b1 = _st(-0.012)
    t2, b2 = _st(-0.050)
    t3, b3 = _st(-0.100)
    return [TB(0.0, 0.0320, t0, b0, 0.0045, 0.0045), TB(-0.0120, 0.0326, t1, b1, 0.010, 0.010),
            TB(-0.0500, 0.0340, t2, b2, 0.0160, 0.0150), TB(-0.1000, 0.0360, t3, b3, 0.0170, 0.0160)]


def _stud(b, y, z):
    b.cyl('stud', 0.0028, 0.0070, (0, y, z - 0.0020), axis='Z', mat='metal', segs=12, bevel=0.0004)
    b.tube('swivel', 0.0068, 0.0048, 0.0028, (0, y, z - 0.0100), axis='X', mat='bare', segs=20, bevel=0.0003)


@part(id="lever_stock_straight", name="Straight-Grip Walnut Stock", slot="stock", fits=["lever"], mods={},
      desc="Classic straight-wrist walnut buttstock with a curved steel butt plate and an inlaid maker's disc.")
def lever_stock_straight(b):
    t3, b3 = _st(-0.100)
    secs = _wrist_secs() + [TB(-0.1600, 0.0400, -0.0025, -0.0660, 0.013, 0.014),
                            TB(-0.2300, 0.0425, -0.0115, -0.1030, 0.012, 0.014),
                            TB(BUTT + 0.0060, 0.0415, HEEL + 0.0005, TOE + 0.0030, 0.010, 0.012),
                            TB(BUTT, 0.0405, HEEL, TOE, 0.009, 0.011)]
    body = b.loft('stock', list(reversed(secs)), mat='wood', interp=3)
    # crescent steel butt plate
    bp = [(BUTT + 0.0015, HEEL + 0.0015), (BUTT - 0.0100, HEEL + 0.0030), (BUTT - 0.0045, -0.0500),
          (BUTT - 0.0040, -0.1000), (BUTT - 0.0095, TOE - 0.0020), (BUTT + 0.0015, TOE - 0.0012)]
    b.profile('butt_plate', _fillet(bp, [0, 0.004, 0.03, 0.03, 0.004, 0], 5), 0.0412, mat='metal', round=0.0090,
              bevel=0.0)
    for z in (HEEL - 0.0220, TOE + 0.0220):
        b.screw('bp_sc%d' % int(-z * 1000), (0, BUTT - 0.0052, z), axis='-Y', r=0.0026, height=0.0007, kind='slot')
    # maker's disc inlaid on both sides, sling stud
    for s in (1, -1):
        b.cut(body, b.cyl('disc_rec%d' % s, 0.0092, 0.0040, (s * 0.0212, -0.2300, -0.0560), axis='X', segs=28, bevel=0))
        b.cyl('disc%d' % s, 0.0086, 0.0020, (s * 0.0196, -0.2300, -0.0560), axis='X', mat='bare', segs=28, bevel=0.0005)
        b.cyl('disc_dot%d' % s, 0.0030, 0.0022, (s * 0.0197, -0.2300, -0.0560), axis='X', mat='accent', segs=16,
              bevel=0.0004)
    _stud(b, -0.2450, -0.1105)


@part(id="lever_stock_pistol", name="Pistol-Grip Walnut Stock with Cheek Piece", slot="stock", fits=["lever"],
      mods=dict(recoil=-0.08, spread=-0.05, adsTime=0.05, mobility=-0.03),
      desc="Walnut stock with a capped pistol grip behind the loop, a raised cheek piece and a rubber recoil pad: "
           "steadier on target, slower to shoulder.")
def lever_stock_pistol(b):
    secs = _wrist_secs() + [TB(-0.1500, 0.0400, 0.0040, -0.0640, 0.013, 0.014),
                            TB(-0.2200, 0.0430, -0.0020, -0.1000, 0.012, 0.014),
                            TB(BUTT + 0.0060, 0.0425, -0.0075, TOE + 0.0030, 0.010, 0.012),
                            TB(BUTT, 0.0415, -0.0080, TOE, 0.009, 0.011)]
    b.loft('stock', list(reversed(secs)), mat='wood', interp=3)
    # pistol grip dropping behind the lever loop
    gp = [(-0.0960, -0.0200), (-0.1010, -0.0400), (-0.1060, -0.0840), (-0.1100, -0.0920), (-0.1420, -0.0990),
          (-0.1520, -0.0900), (-0.1850, -0.0780), (-0.1900, -0.0300)]
    b.profile('grip', _fillet(gp, [0, 0.01, 0.006, 0.004, 0.006, 0.012, 0.02, 0], 4), 0.0350, mat='wood',
              round=0.0130, bevel=0.0)
    b.profile('grip_cap', _fillet([(-0.1125, -0.0915), (-0.1395, -0.0974), (-0.1402, -0.1000), (-0.1120, -0.0940)],
                                  0.0008, 2), 0.0300, mat='metal', round=0.0050, bevel=0.0)
    # Monte Carlo cheek piece rolled over the comb, running out at the butt
    b.loft('cheek', [TB(BUTT, 0.0420, 0.0060, -0.0300, 0.016, 0.006), TB(-0.2700, 0.0452, 0.0105, -0.0320, 0.019, 0.010),
                     TB(-0.2000, 0.0456, 0.0140, -0.0260, 0.020, 0.012), TB(-0.1550, 0.0430, 0.0130, -0.0150, 0.018, 0.010),
                     TB(-0.1300, 0.0360, 0.0060, -0.0060, 0.014, 0.006)], mat='wood', interp=3)
    # rubber recoil pad on a black spacer
    b.profile('spacer', _rrect(BUTT - 0.0030, BUTT + 0.0015, TOE + 0.0006, 0.0054, 0.008), 0.0408, mat='secondary',
              round=0.0085, bevel=0.0)
    pad = b.profile('pad', _fillet([(BUTT - 0.0020, 0.0058), (BUTT - 0.0200, 0.0040), (BUTT - 0.0170, -0.0700),
                                    (BUTT - 0.0200, TOE + 0.0010), (BUTT - 0.0020, TOE)], [0, 0.006, 0.05, 0.006, 0], 4),
                    0.0412, mat='rubber', round=0.0090, bevel=0.0)
    b.cut(pad, _boxes(b, 'pad_gr', [((0.06, 0.0200, 0.0016), (0, BUTT - 0.0220, -0.0080 - i * 0.0098))
                                    for i in range(13)]))
    b.text('t_st', "H&V", 0.0050, (-0.0216, -0.2350, -0.0800), side='left')
    _stud(b, -0.2450, -0.1105)
