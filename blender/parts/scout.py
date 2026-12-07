"""Scout rifle platform (group `scout`): the Tarn Arms TS-6 "Kestrel", a short, light bolt-action rifle in
6.8x47 mm Tarn (fictional short-action calibre) with a forward-mounted optic rail on the barrel.

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    action    round, r 15.5 mm, y [-0.172, 0], front ring r 16.8 mm for y > -0.034; port right y [-0.108, -0.040]
    top rail  y [-0.166, -0.006], top surface z = 0.030
    housing   bottom metal 30 mm wide, y [-0.170, -0.012], z down to -0.050; magwell inner 25.6 x 69 mm centred
              y = -0.074, feed lips z = -0.012; trigger guard y [-0.170, -0.110] down to z = -0.080
    bolt      anim_bolt: body, handle (right), knob, shroud; travel 72 mm
    stock     socket (0, -0.172, 0).  The STOCK is the whole furniture: butt, grip, bedding and forend (to y = +0.22).
              Stocks are authored in receiver space and shifted by +0.172 at the end (see _shift).
Barrels carry the scout rail: rail top z = 0.030, socket `optic_front`.
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

ACT_L = 0.172
ACT_R = 0.0155
RING_R = 0.0168
RAIL_Z = 0.0205
RAIL_TOP = 0.030
BOLT_R = 0.0088
TRAVEL = 0.072
MAG_Y, MAG_Z = -0.074, -0.012
MW_W, MW_D = 0.0256, 0.0690
MAG_W, MAG_D = 0.0244, 0.0676
BOT_Z = -0.050
CH_R = 0.0160            # barrel / action channel radius in the stocks
BN = 'anim_bolt'


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def T(y, w, top, bot, rt=0.006, rb=0.006, x=0.0):
    """Loft section given by its top and bottom z."""
    return dict(y=y, w=w, h=top - bot, r=min(rt, rb), z=(top + bot) / 2, x=x, rt=rt, rb=rb)


def _vloft(b, name, secs, loc=(0, 0, 0), **kw):
    """Loft running along world Z (bottom to top). secs: (z, w, d, r[, yo])."""
    out = []
    for s in secs:
        z, w, d, r = s[:4]
        yo = s[4] if len(s) > 4 else 0.0
        out.append(dict(y=z, w=w, h=d, r=r, z=-yo))
    return b.loft(name, out, loc=loc, rot=(90, 0, 0), **kw)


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


def _radial(r, a):
    """Point at radius r, angle a (degrees from +Z toward +X) in the XZ plane -> (x, z)."""
    return r * math.sin(math.radians(a)), r * math.cos(math.radians(a))


def _shift(b, dy):
    """Move everything built so far by dy along Y (stocks are authored in receiver space)."""
    M = Matrix.Translation((0, dy, 0))
    for ob in b.objs:
        ob.matrix_basis = M @ ob.matrix_basis
    for s in b.sockets:
        s['obj'].matrix_basis = M @ s['obj'].matrix_basis
    for f in b.fxs:
        f['obj'].matrix_basis = M @ f['obj'].matrix_basis


# 6.8x47 cartridge, centred lengthwise, bullet toward +Y (60 mm overall)
_CASE = [(-0.0300, 0.0054), (-0.0290, 0.0059), (-0.0287, 0.0050), (-0.0277, 0.0050), (-0.0271, 0.0059),
         (0.0080, 0.0057), (0.0122, 0.0040), (0.0186, 0.0040)]
_BULLET = [(0.0180, 0.0034), (0.0215, 0.0034), (0.0258, 0.0027), (0.0288, 0.0013), (0.0300, 0.0003)]


def _round(b, i, loc):
    nm = 'round_%d' % i
    b.lathe(nm + '_case', _CASE, loc=loc, mat='brass', segs=14, node=nm)
    b.lathe(nm + '_bullet', _BULLET, loc=loc, mat='copper', segs=14, node=nm)


# ---------------------------------------------------------------------------- receiver
@part(id="scout_receiver", name="Tarn TS-6 Kestrel Action", slot="receiver",
      base={"class": "sniper", "action": "bolt", "cycleTime": 0.7, "damage": 72, "fireRate": 70, "recoil": 2.6,
            "spread": 2.0, "adsSpread": 0.02, "adsTime": 0.27, "mobility": 1.02, "range": 200, "velocity": 800,
            "loudness": 1.3, "modes": ["semi"], "caliber": "6.8x47 Tarn"},
      props=dict(platform="SCOUT", boltTravel=TRAVEL),
      desc="Compact short-throw bolt action with a short optic rail over the bridge, steel bottom metal with a "
           "paddle magazine release, and a barrel seat that takes forward-railed scout barrels.")
def scout_receiver(b):
    # ================= action tube
    act = b.lathe('action', [(-ACT_L, 0.0138), (-ACT_L + 0.0016, ACT_R), (-0.0348, ACT_R), (-0.0336, RING_R),
                             (-0.0016, RING_R), (0.0, 0.0156)], mat='primary', segs=44)
    b.cut(act, b.cyl('act_bore', 0.0092, 0.150, (0, -0.105, 0), segs=28, bevel=0))
    # ejection port (right) with a stepped surround, handle notch, flats for the markings
    b.cut(act, b.profile('port_sur', _rrect(-0.1115, -0.0365, -0.0045, 0.0125, 0.0035), 0.004,
                         loc=(0.0160, 0, 0), bevel=0))
    b.cut(act, b.profile('port', _rrect(-0.1080, -0.0400, -0.0020, 0.0125, 0.0030), 0.022, loc=(0.0150, 0, 0),
                         bevel=0))
    b.cut(act, b.profile('notch', _rrect(-0.1665, -0.1495, -0.0090, 0.0060, 0.0022), 0.022, loc=(0.0150, 0, 0),
                         bevel=0))
    b.cut(act, b.box('flat_l', (0.004, 0.104, 0.03), (-0.0166, -0.092, 0.0), bevel=0))
    for s in (1, -1):
        b.cut(act, b.box('ring_flat', (0.004, 0.024, 0.03), (s * 0.0180, -0.0176, 0.0), bevel=0))
    b.cut(act, b.box('feed', (MW_W, MW_D, 0.020), (0, MAG_Y, -0.014), bevel=0))
    # gas vent and scallop cuts on the bridge
    b.cut(act, _cyls(b, 'vent', [(0.0016, 0.01, (-0.0150, -0.0420, 0.0075))], axis='X', segs=12))
    b.cut(act, _slots(b, 'thumb', [(0.030, 0.0100, 0.008, (-0.0125, -0.1350, 0.0125), 'Y', 'X', (0, 40, 0))]))
    # front ring lock collar with spanner notches
    col = b.lathe('lock_ring', [(-0.0060, RING_R), (-0.0054, RING_R + 0.0010), (-0.0006, RING_R + 0.0010),
                                (0.0, RING_R)], mat='metal', segs=44)
    b.cut(col, _boxes(b, 'lr_notch', [((0.0040, 0.0030, 0.0030), (_radial(RING_R + 0.001, a)[0], -0.0015,
                                                                   _radial(RING_R + 0.001, a)[1]), (0, a, 0))
                                      for a in range(15, 360, 30)]))

    # ================= rail riser + top rail
    b.loft('riser', [S(-0.1690, 0.0150, 0.0060, 0.0015, 0.0170), S(-0.1660, 0.0190, 0.0095, 0.0020, 0.01575),
                     S(-0.0060, 0.0190, 0.0095, 0.0020, 0.01575), S(-0.0030, 0.0150, 0.0060, 0.0015, 0.0170)],
           mat='metal', bevel=0.0005, segs=3, interp=0)
    b.rail('top_rail', 0.160, (0, -0.166, RAIL_Z))
    for k, yy in enumerate((-0.1510, -0.1210, -0.0310, -0.0110)):
        b.screw('rail_sc%d' % k, (0, yy, 0.0260), axis='Z', r=0.0019, height=0.0008, kind='torx', mat='bare')
    b.text('m_scout', "SCOUT", 0.0020, (0.0096, -0.1380, 0.0170), side='right')

    # ================= bottom metal: housing, magwell, guard
    hs = b.profile('housing', _fillet([(-0.170, BOT_Z), (-0.012, BOT_Z), (-0.012, -0.008), (-0.170, -0.008)],
                                      [0.003, 0.004, 0, 0]), 0.0300, mat='metal', round=0.0018, bevel=0.0006)
    b.cut(hs, b.box('well', (MW_W, MW_D, 0.070), (0, MAG_Y, -0.030), bevel=0))
    for s in (1, -1):
        b.cut(hs, b.profile('hs_pk', _rrect(-0.1040, -0.0440, -0.0440, -0.0200, 0.003), 0.003, loc=(s * 0.0150, 0, 0),
                            bevel=0))
    b.cut(hs, _boxes(b, 'hs_line', [((0.0012, 0.150, 0.0010), (s * 0.0150, -0.0910, -0.0462)) for s in (1, -1)]))
    for s in (1, -1):
        b.screw('hs_sc%d' % s, (s * 0.0150, -0.0220, -0.0360), axis='X' if s > 0 else '-X', r=0.0022, height=0.0008,
                kind='torx', mat='bare')
    b.cut(hs, _slots(b, 'well_mouth', [(MW_D + 0.004, MW_W + 0.003, 0.004, (0, MAG_Y, BOT_Z), 'Y', 'Z')], segs=3))
    g_out = [(-0.1700, -0.0490), (-0.1715, -0.0660), (-0.1610, -0.0800), (-0.1260, -0.0800), (-0.1100, -0.0630),
             (-0.1100, -0.0490)]
    guard = b.profile('guard', _fillet(g_out, [0, 0.004, 0.008, 0.008, 0.003, 0]), 0.0120, mat='metal',
                      round=0.0026, bevel=0.0006)
    b.cut(guard, b.profile('g_in', _fillet([(-0.1655, -0.0470), (-0.1665, -0.0650), (-0.1590, -0.0758),
                                            (-0.1275, -0.0758), (-0.1150, -0.0615), (-0.1150, -0.0470)],
                                           [0, 0.004, 0.007, 0.007, 0.003, 0]), 0.03, bevel=0))
    trig = [(-0.1380, -0.0490), (-0.1455, -0.0490), (-0.1470, -0.0570), (-0.1455, -0.0650), (-0.1410, -0.0705),
            (-0.1375, -0.0712), (-0.1392, -0.0655), (-0.1402, -0.0580), (-0.1385, -0.0520)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0056, mat='bare', round=0.0010, bevel=0.0004)
    b.profile('mag_paddle', _fillet([(-0.1190, -0.0495), (-0.1140, -0.0495), (-0.1152, -0.0640), (-0.1205, -0.0665)],
                                    0.0012, 2), 0.0086, mat='bare', round=0.0012, bevel=0.0004)
    # cross-bolt safety in the rear web of the guard
    b.cyl('safety', 0.0030, 0.0160, (0, -0.1672, -0.0575), axis='X', mat='bare', segs=16, bevel=0.0005)
    b.cyl('safety_red', 0.0031, 0.0016, (-0.0066, -0.1672, -0.0575), axis='X', mat='accent', segs=16, bevel=0)
    b.screw('act_sc_f', (0, -0.0250, BOT_Z), axis='-Z', r=0.0034, height=0.0012, kind='slot', mat='bare')
    b.screw('act_sc_r', (0, -0.1640, -0.0800), axis='-Z', r=0.0026, height=0.0010, kind='slot', mat='bare')
    _cyls(b, 'pins', [(0.0018, 0.0306, (0, -0.1400, -0.0300)), (0.0018, 0.0306, (0, -0.1560, -0.0260))],
          mat='bare', segs=12)

    # ================= bolt stop (left rear) and markings
    b.profile('bolt_stop', _fillet([(-0.1700, 0.0040), (-0.1540, 0.0052), (-0.1530, -0.0020), (-0.1700, -0.0045)],
                                   0.0012, 2), 0.0030, loc=(-0.0160, 0, 0), mat='metal', round=0.0008, bevel=0.0)
    b.cut(b.objs[-1], _boxes(b, 'bs_serr', [((0.002, 0.0010, 0.006), (-0.0176, -0.1660 + i * 0.0024, 0.0005))
                                             for i in range(4)]))
    b.screw('bs_pin', (-0.0175, -0.1570, 0.0015), axis='-X', r=0.0015, height=0.0006, kind='slot', mat='bare')
    b.text('m_maker', "TARN ARMS", 0.0030, (-0.0146, -0.1080, 0.0015), side='left')
    b.text('m_model', "TS-6 KESTREL", 0.0026, (-0.0146, -0.0660, 0.0015), side='left')
    b.text('m_cal', "6.8x47", 0.0026, (0.0160, -0.0176, 0.0), side='right')
    b.text('m_serial', "TK04417", 0.0022, (-0.0160, -0.0176, 0.0), side='left')

    # ================= bolt (animated): body, extractor, handle, knob, shroud
    bolt = b.cyl('bolt_body', BOLT_R, 0.134, (0, -0.105, 0), mat='bare', segs=28, bevel=0.0004, node=BN)
    b.cut(bolt, _slots(b, 'bolt_fl', [(0.052, 0.0034, 0.0030, (_radial(BOLT_R, a)[0], -0.0760, _radial(BOLT_R, a)[1]),
                                       'Y', 'Z', (0, a, 0)) for a in (40, 90, 140)], segs=4))
    b.box('extractor', (0.0016, 0.0150, 0.0034), (BOLT_R - 0.0002, -0.0475, 0.0030), mat='metal', bevel=0.0003,
          node=BN)
    p0 = Vector((0.0060, -0.1580, 0.0))
    d = Vector((0.9389, -0.1698, -0.2996))
    HR = (0, 17.43, -10.25)
    b.cyl('handle_root', 0.0058, 0.0100, tuple(p0 + d * 0.0070), axis='X', rot=HR, mat='bare', segs=18,
          bevel=0.0005, node=BN)
    b.cyl('handle', 0.0043, 0.0340, tuple(p0 + d * 0.0170), axis='X', rot=HR, mat='bare', segs=18, node=BN,
          r2=0.0036, bevel=0.0003)
    kp = [(0.0, 0.0038), (0.0018, 0.0058), (0.0045, 0.0080)]
    s = 0.0055
    while s < 0.0170:
        kp += [(s, 0.0084), (s + 0.0009, 0.0089), (s + 0.0018, 0.0089), (s + 0.0027, 0.0084)]
        s += 0.0030
    kp += [(0.0180, 0.0084), (0.0200, 0.0074), (0.0214, 0.0050), (0.0220, 0.0001)]
    b.lathe('knob', kp, loc=tuple(p0 + d * 0.0300), axis='X', rot=HR, mat='metal', segs=24, node=BN)
    b.lathe('shroud', [(-0.0300, 0.0046), (-0.0290, 0.0076), (-0.0240, 0.0098), (-0.0060, 0.0112),
                       (-0.0010, 0.0115), (0.0, 0.0108)], loc=(0, -ACT_L, 0), mat='metal', segs=32, node=BN)
    b.cyl('cock_ind', 0.0024, 0.0030, (0, -ACT_L - 0.0305, 0), mat='accent', segs=14, node=BN)
    _boxes(b, 'shroud_gr', [((0.0010, 0.0130, 0.0014), (_radial(0.0108, a)[0], -ACT_L - 0.0130,
                                                        _radial(0.0108, a)[1]), (0, a, 0))
                            for a in (-70, -40, 40, 70, 110, -110)], mat='metal', bevel=0, node=BN)

    # wing safety on the shroud and a tang that carries the sear
    b.profile('wing', _fillet([(-0.1960, 0.0090), (-0.1780, 0.0100), (-0.1770, 0.0150), (-0.1880, 0.0185),
                               (-0.1960, 0.0150)], 0.0015, 2), 0.0030, loc=(0.0060, 0, 0), rot=(0, 28, 0), mat='metal',
              round=0.0008, bevel=0.0, node=BN)
    b.cyl('wing_dot', 0.0012, 0.0034, (0.0100, -0.1830, 0.0130), axis='X', rot=(0, 28, 0), mat='accent', segs=10,
          bevel=0, node=BN)
    b.loft('tang', [S(-0.1960, 0.0110, 0.0040, 0.0015, -0.0128), S(-0.1900, 0.0140, 0.0050, 0.0020, -0.0125),
                    S(-0.1700, 0.0150, 0.0060, 0.0020, -0.0120)], mat='primary', bevel=0.0005, segs=3, interp=1)

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['scout'], default='scout_barrel_18')
    b.socket('stock', (0, -ACT_L, 0), slot='stock', tags=['scout'], default='scout_stock_synth')
    b.socket('magazine', (0, MAG_Y, MAG_Z), slot='magazine', tags=['scout'], default='scout_mag_5')
    b.socket('optic', (0, -0.086, RAIL_TOP), slot='optic', tags=['pic'], default=None)   # the sight rides forward, on the barrel's scout rail
    b.fx('eject', (0.0175, -0.074, 0.005))
    b.fx('sight', (0, -0.086, RAIL_TOP))


# ---------------------------------------------------------------------------- barrels
def _barrel(b, L, mid, r1, mz, flutes=None):
    """Breech at y = 0. mid = contour points between the shank and the muzzle, r1 = radius behind the thread."""
    pts = [(0.0, 0.0128), (0.0008, 0.0135), (0.0260, 0.0135), (0.0280, 0.0128)] + list(mid)
    sh = max(r1 + 0.0012, 0.0102)
    pts += [(L - 0.0215, r1), (L - 0.0200, sh), (L - 0.0168, sh), (L - 0.0160, 0.0090)]
    y = L - 0.0150
    while y < L - 0.0020:
        pts += [(y, 0.0085), (y + 0.0005, 0.0090)]
        y += 0.0012
    pts += [(L - 0.0012, 0.0090), (L - 0.0004, 0.0087), (L, 0.0080)]
    bar = b.lathe('barrel', pts, mat='metal', segs=36)
    if flutes:
        y0, y1, rf = flutes
        b.cut(bar, _slots(b, 'flutes', [(y1 - y0, 0.0050, 0.0040, (_radial(rf, a)[0], (y0 + y1) / 2, _radial(rf, a)[1]),
                                         'Y', 'Z', (0, a, 0)) for a in range(30, 360, 60)], segs=5))
    b.cut(bar, b.lathe('bore', [(L - 0.03, 0.0034), (L - 0.0008, 0.0034), (L + 0.001, 0.0048)], segs=16))
    b.cut(bar, _boxes(b, 'sh_flat', [((0.0060, 0.0024, 0.0030), (_radial(sh + 0.0006, a)[0], L - 0.0184,
                                                                 _radial(sh + 0.0006, a)[1]), (0, a, 0))
                                     for a in (0, 180)]))
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=mz)
    b.fx('muzzle', (0, L, 0))
    return bar


def _scout_rail(b, y0, y1, rings=True):
    """Clamp-on rail segment on top of the barrel; rail top surface at z = 0.030."""
    b.loft('rail_base', [S(y0 - 0.002, 0.0160, 0.0080, 0.0015, 0.0165), S(y0 + 0.003, 0.0206, 0.0125, 0.0025, 0.01425),
                         S(y1 - 0.003, 0.0206, 0.0125, 0.0025, 0.01425), S(y1 + 0.002, 0.0160, 0.0080, 0.0015, 0.0165)],
           mat='metal', bevel=0.0005, segs=3, interp=0)
    b.rail('scout_rail', y1 - y0, (0, y0, RAIL_Z))
    if rings:
        for k, yr in enumerate((y0 + 0.014, y1 - 0.014)):
            b.lathe('ring%d' % k, [(-0.0070, 0.0140), (-0.0060, 0.0152), (0.0060, 0.0152), (0.0070, 0.0140)],
                    loc=(0, yr, 0), mat='metal', segs=36)
            b.box('ring_lug%d' % k, (0.0240, 0.0110, 0.0070), (0, yr, 0.0120), mat='metal', bevel=0.0008)
            for s in (1, -1):
                b.screw('ring_sc%d%d' % (k, s), (s * 0.0120, yr, 0.0120), axis='X' if s > 0 else '-X', r=0.0022,
                        height=0.0010, kind='hex', mat='bare')
    n = max(2, int((y1 - y0) / 0.045))
    for k in range(n):
        yy = y0 + 0.012 + (y1 - y0 - 0.024) * k / (n - 1)
        b.screw('rb_sc%d' % k, (0, yy, 0.0260), axis='Z', r=0.0018, height=0.0008, kind='torx', mat='bare')
    b.socket('optic_front', (0, (y0 + y1) / 2, RAIL_TOP), slot='optic', tags=['pic'], default='opt_prism_3x',
             label='Scout Optic')


@part(id="scout_barrel_16", name="16\" Pencil Barrel", slot="barrel", fits=["scout"],
      mods=dict(mobility=0.05, adsTime=-0.06, velocity=-0.05, range=-0.10, recoil=0.08, loudness=0.05),
      desc="406 mm featherweight contour with a short clamp-on scout rail: the handiest barrel, but it kicks "
           "harder and gives up velocity.")
def scout_barrel_16(b):
    L = 0.406
    _barrel(b, L, [(0.040, 0.0116), (0.150, 0.0100), (L - 0.050, 0.0086)], 0.0086, None)
    _scout_rail(b, 0.036, 0.136)
    # thread protector look: knurled band behind the thread shoulder
    _boxes(b, 'knurl', [((0.0010, 0.0026, 0.0008), (_radial(0.0102, a)[0], L - 0.0184, _radial(0.0102, a)[1]),
                         (0, a, 0)) for a in range(15, 360, 30) if a not in (0, 180)], mat='metal')


@part(id="scout_barrel_18", name="18\" Fluted Barrel", slot="barrel", fits=["scout"], mods={},
      desc="457 mm medium contour with six flutes and a clamp-on scout rail: the balanced standard barrel.")
def scout_barrel_18(b):
    L = 0.457
    _barrel(b, L, [(0.045, 0.0122), (0.150, 0.0112), (L - 0.035, 0.0106)], 0.0106, 'mz_flash_hider',
            flutes=(0.168, L - 0.052, 0.0114))
    _scout_rail(b, 0.032, 0.152)


@part(id="scout_barrel_20", name="20\" Rib-Rail Barrel", slot="barrel", fits=["scout"],
      mods=dict(range=0.10, velocity=0.05, recoil=-0.06, spread=-0.05, mobility=-0.05, adsTime=0.07),
      desc="508 mm heavy barrel with a long vented rib machined in one piece with the forward optic rail: more "
           "reach and a steadier muzzle, slower to bring up.")
def scout_barrel_20(b):
    L = 0.508
    _barrel(b, L, [(0.040, 0.0130), (0.205, 0.0126), (0.222, 0.0114), (L - 0.035, 0.0110)], 0.0110, 'mz_brake')
    y0, y1 = 0.016, 0.206
    rib = b.loft('rib', [S(y0 - 0.004, 0.0100, 0.0060, 0.0015, 0.0100), S(y0 + 0.004, 0.0150, 0.0145, 0.0020, 0.01325),
                         S(y1 - 0.006, 0.0150, 0.0145, 0.0020, 0.01325), S(y1 + 0.012, 0.0080, 0.0050, 0.0015, 0.0100)],
                 mat='metal', bevel=0.0005, segs=3, interp=0)
    b.cut(rib, _slots(b, 'rib_vents', [(0.0200, 0.0042, 0.03, (0, y0 + 0.021 + k * 0.0296, 0.0164), 'Y', 'X')
                                       for k in range(6)], segs=5))
    b.loft('rail_seat', [S(y0, 0.0180, 0.0030, 0.0010, 0.0192), S(y1, 0.0180, 0.0030, 0.0010, 0.0192)],
           mat='metal', bevel=0.0004, segs=2, interp=0)
    b.rail('scout_rail', 0.190, (0, y0, RAIL_Z))
    for k in range(4):
        b.screw('rb_sc%d' % k, (0, y0 + 0.015 + k * 0.0533, 0.0260), axis='Z', r=0.0018, height=0.0008,
                kind='torx', mat='bare')
    # barrel band at the front of the rib
    b.lathe('band', [(-0.0050, 0.0122), (-0.0040, 0.0136), (0.0040, 0.0136), (0.0050, 0.0122)], loc=(0, y1 + 0.022, 0),
            mat='metal', segs=36)
    b.text('m_bar', "6.8x47 TARN", 0.0020, (0.0076, 0.0900, 0.0105), side='right')
    b.socket('optic_front', (0, (y0 + y1) / 2, RAIL_TOP), slot='optic', tags=['pic'], default='opt_prism_3x',
             label='Scout Optic')


# ---------------------------------------------------------------------------- stocks (receiver space, then shifted)
def _inlet(b, body, raceway=True):
    """Action / barrel channel, bottom-metal slot and the bolt-handle trough."""
    b.cut(body, b.cyl('ch_act', CH_R, 0.178, (0, -0.0870, 0), segs=32, bevel=0))
    b.cut(body, b.cyl('ch_bar', CH_R, 0.300, (0, 0.1480, 0), segs=32, bevel=0))
    b.cut(body, b.box('slot', (0.0306, 0.1593, 0.130), (0, -0.09115, -0.045), bevel=0))
    if raceway:
        b.cut(body, b.cyl('ch_bolt', 0.0126, 0.125, (0, -0.2300, 0), segs=28, bevel=0))
    b.cut(body, b.box('trough', (0.030, 0.100, 0.022), (0.0270, -0.1960, 0.0), bevel=0))
    return body


def _pad(b, y, w, top, bot, rt, rb, thick=0.018):
    """Spacer and ribbed rubber recoil pad behind a butt face at y."""
    b.loft('spacer', [T(y - 0.004, w + 0.0006, top + 0.0003, bot - 0.0003, rt, rb), T(y + 0.0005, w + 0.0006, top + 0.0003,
                                                                                 bot - 0.0003, rt, rb)],
           mat='secondary', bevel=0.0003, segs=5, interp=0)
    pad = b.loft('pad', [T(y - 0.004 - thick, w - 0.004, top - 0.004, bot + 0.004, rt, rb),
                         T(y - thick + 0.003, w, top, bot, rt, rb), T(y - 0.0035, w, top, bot, rt, rb)],
                 mat='rubber', bevel=0.0, segs=5, interp=1)
    n = int((top - bot - 0.03) / 0.008)
    b.cut(pad, _boxes(b, 'pad_gr', [((w - 0.012, 0.0030, 0.0020), (0, y - 0.004 - thick, top - 0.017 - i * 0.008))
                                    for i in range(n)]))
    b.cut(pad, _slots(b, 'pad_side', [(top - bot - 0.03, 0.0030, 0.004, (s * w / 2, y - 0.004 - thick / 2, (top + bot) / 2),
                                       'Z', 'X') for s in (1, -1)], segs=3))


def _stud(b, y, z, name='stud'):
    b.cyl(name + '_base', 0.0055, 0.0026, (0, y, z - 0.0010), axis='Z', mat='metal', segs=18, bevel=0.0005)
    b.cyl(name, 0.0032, 0.0090, (0, y, z - 0.0055), axis='Z', mat='bare', segs=14, bevel=0.0004)
    b.cut(b.objs[-1], _cyls(b, name + '_h', [(0.0014, 0.02, (0, y, z - 0.0072))], axis='X', segs=10))


@part(id="scout_stock_synth", name="Kestrel Polymer Stock with Bipod", slot="stock", fits=["scout"], mods={},
      desc="One-piece polymer stock with a raised comb and two bipod legs that fold flush into the forend, "
           "shown stowed.")
def scout_stock_synth(b):
    secs = [T(-0.500, 0.0380, 0.0050, -0.1260, 0.008, 0.006), T(-0.400, 0.0400, 0.0070, -0.1100, 0.010, 0.007),
            T(-0.322, 0.0400, 0.0070, -0.0930, 0.010, 0.008), T(-0.298, 0.0385, 0.0030, -0.0870, 0.009, 0.009),
            T(-0.277, 0.0365, -0.0150, -0.0870, 0.009, 0.011), T(-0.248, 0.0365, -0.0180, -0.1030, 0.010, 0.012),
            T(-0.224, 0.0372, -0.0180, -0.0990, 0.010, 0.012), T(-0.203, 0.0395, -0.0160, -0.0680, 0.009, 0.012),
            T(-0.183, 0.0440, -0.0110, -0.0510, 0.006, 0.009), T(-0.150, 0.0460, -0.0050, -0.0480, 0.003, 0.007),
            T(-0.020, 0.0460, -0.0050, -0.0480, 0.003, 0.007), T(0.060, 0.0480, -0.0040, -0.0460, 0.003, 0.006),
            T(0.190, 0.0470, -0.0040, -0.0430, 0.003, 0.006), T(0.222, 0.0400, -0.0050, -0.0360, 0.003, 0.008)]
    body = b.loft('stock', secs, mat='secondary', bevel=0.0008, segs=6, interp=3)
    _inlet(b, body)
    # sculpted pockets in the butt, grooves for the bipod legs
    for s in (1, -1):
        b.cut(body, b.profile('butt_pk', _fillet([(-0.4700, -0.0260), (-0.3350, -0.0260), (-0.3500, -0.0720),
                                                  (-0.4700, -0.1000)], [0.008, 0.008, 0.012, 0.010]), 0.0080,
                              loc=(s * 0.0222, 0, 0), bevel=0))
    LZ = -0.0300
    b.cut(body, _cyls(b, 'leg_rec', [(0.0062, 0.176, (s * 0.0262, 0.1080, LZ)) for s in (1, -1)], axis='Y', segs=16))
    b.cut(body, _slots(b, 'fore_fl', [(0.150, 0.0060, 0.004, (s * 0.0240, 0.1100, -0.0130), 'Y', 'X') for s in (1, -1)],
                       segs=5))
    # forend tip
    b.loft('tip', [T(0.2215, 0.0404, -0.0048, -0.0362, 0.003, 0.008), T(0.2290, 0.0380, -0.0056, -0.0340, 0.004, 0.009),
                   T(0.2340, 0.0320, -0.0075, -0.0300, 0.006, 0.010)], mat='secondary', bevel=0.0, segs=5, interp=1)
    # bipod: steel yoke at the front, two tubular legs folded back along the forend, rubber feet at the rear
    b.loft('yoke', [T(0.1880, 0.0560, LZ + 0.0085, LZ - 0.0085, 0.004, 0.004), T(0.1920, 0.0590, LZ + 0.0095, LZ - 0.0095, 0.005, 0.005),
                    T(0.2060, 0.0590, LZ + 0.0095, LZ - 0.0095, 0.005, 0.005), T(0.2100, 0.0540, LZ + 0.0080, LZ - 0.0080, 0.004, 0.004)],
           mat='metal', bevel=0.0005, segs=4, interp=0)
    for s in (1, -1):
        X = s * 0.0262
        b.lathe('leg%d' % s, [(0.0420, 0.0040), (0.0440, 0.0050), (0.0800, 0.0050), (0.0810, 0.0044), (0.0830, 0.0044),
                              (0.0840, 0.0050), (0.1180, 0.0050), (0.1190, 0.0058), (0.1310, 0.0058), (0.1320, 0.0050),
                              (0.1920, 0.0050)], loc=(X, 0, LZ), mat='metal', segs=20)
        _cyls(b, 'leg_lock%d' % s, [(0.0061, 0.0016, (X, 0.1215 + k * 0.0030, LZ)) for k in range(3)], axis='Y',
              mat='bare', segs=20)
        b.lathe('foot%d' % s, [(0.0200, 0.0030), (0.0215, 0.0062), (0.0300, 0.0068), (0.0400, 0.0064), (0.0430, 0.0048)],
                loc=(X, 0, LZ), mat='rubber', segs=20)
        b.screw('hinge_sc%d' % s, (s * 0.0295, 0.1990, LZ), axis='X' if s > 0 else '-X', r=0.0034,
                height=0.0012, kind='hex', mat='bare')
        b.box('leg_latch%d' % s, (0.0030, 0.0100, 0.0050), (s * 0.0240, 0.1750, -0.0180), mat='accent', bevel=0.0008)
        # grip texture: raised rubber ribs
        _boxes(b, 'grip_ribs%d' % s, [((0.0030, 0.0200, 0.0022), (s * 0.0178, -0.2330 + i * 0.0012, -0.0500 - i * 0.0062),
                                       (20, 0, 0)) for i in range(7)], mat='rubber', bevel=0.0005)
        b.screw('xbolt%d' % s, (s * 0.0228, -0.0200, -0.0260), axis='X' if s > 0 else '-X', r=0.0030, height=0.0010,
                kind='hex', mat='metal')
        b.screw('xbolt_r%d' % s, (s * 0.0226, -0.1560, -0.0280), axis='X' if s > 0 else '-X', r=0.0030, height=0.0010,
                kind='hex', mat='metal')
        b.cyl('qd%d' % s, 0.0060, 0.0016, (s * 0.0170, -0.4850, -0.0150), axis='X', mat='metal', segs=18,
              bevel=0.0004)
    b.cut(body, _boxes(b, 'fore_gr', [((0.06, 0.0020, 0.0016), (0, 0.0500 + i * 0.0060, -0.0462)) for i in range(4)]))
    _pad(b, -0.500, 0.0380, 0.0050, -0.1260, 0.008, 0.006)
    b.text('m_st', "KESTREL", 0.0040, (0.0183, -0.4000, -0.0400), side='right')
    b.text('m_st_l', "TS-6", 0.0040, (-0.0183, -0.4000, -0.0400), side='left')
    _stud(b, 0.2150, -0.0370, name='stud_f')
    _stud(b, -0.4500, -0.1180)
    b.fx('hand_r', (0, -0.2300, -0.0640), rot=(-22, 0, 0))
    b.fx('hand_l', (0, 0.0950, -0.0450))
    _shift(b, ACT_L)


@part(id="scout_stock_walnut", name="Walnut Sporter Stock", slot="stock", fits=["scout"],
      mods=dict(recoil=-0.07, spread=-0.03, mobility=-0.04, adsTime=0.04),
      desc="Oiled walnut sporter stock with a slim wrist, chequered grip and forend and a steel tip cap: heavier, "
           "and it soaks up more of the kick.")
def scout_stock_walnut(b):
    secs = [T(-0.500, 0.0400, -0.0140, -0.1360, 0.013, 0.010), T(-0.420, 0.0420, -0.0080, -0.1180, 0.014, 0.011),
            T(-0.335, 0.0410, -0.0050, -0.0980, 0.014, 0.012), T(-0.298, 0.0390, -0.0085, -0.0880, 0.013, 0.013),
            T(-0.272, 0.0372, -0.0160, -0.0860, 0.012, 0.014), T(-0.242, 0.0370, -0.0190, -0.0990, 0.012, 0.014),
            T(-0.221, 0.0378, -0.0180, -0.0900, 0.012, 0.014), T(-0.201, 0.0400, -0.0160, -0.0660, 0.010, 0.014),
            T(-0.182, 0.0440, -0.0110, -0.0510, 0.007, 0.012), T(-0.150, 0.0460, -0.0050, -0.0480, 0.005, 0.012),
            T(-0.020, 0.0460, -0.0050, -0.0480, 0.005, 0.012), T(0.080, 0.0450, -0.0040, -0.0440, 0.005, 0.014),
            T(0.185, 0.0400, -0.0040, -0.0370, 0.005, 0.014), T(0.212, 0.0370, -0.0050, -0.0340, 0.005, 0.013)]
    body = b.loft('stock', secs, mat='wood', bevel=0.0, segs=6, interp=3)
    _inlet(b, body)
    # chequering: crossed grooves on the grip and the forend
    for ga, fa in ((38, 40), (-22, -40)):
        chk = []
        for s in (1, -1):
            for k in range(6):
                chk.append(((0.0050, 0.0012, 0.034), (s * 0.0186, -0.2400 + k * 0.0060, -0.0600), (ga, 0, 0)))
            for k in range(10):
                chk.append(((0.0050, 0.0012, 0.024), (s * 0.0222, 0.0500 + k * 0.0090, -0.0260), (fa, 0, 0)))
        b.cut(body, _boxes(b, 'chk', chk))
    # steel forend tip, grip cap, cross bolts
    b.loft('tip', [T(0.2110, 0.0376, -0.0048, -0.0344, 0.005, 0.013), T(0.2270, 0.0350, -0.0056, -0.0320, 0.006, 0.013),
                   T(0.2340, 0.0290, -0.0075, -0.0280, 0.007, 0.011)], mat='metal', bevel=0.0, segs=6, interp=1)
    for s in (1, -1):
        b.cyl('xb%d' % s, 0.0046, 0.0010, (s * 0.0228, -0.0220, -0.0270), axis='X', mat='metal', segs=18,
              bevel=0.0003)
        b.screw('xb_s%d' % s, (s * 0.0232, -0.0220, -0.0270), axis='X' if s > 0 else '-X', r=0.0026, height=0.0007,
                kind='slot', mat='bare')
    # inlaid steel plate on the right of the butt
    b.loft('inlay', [S(-0.4300, 0.0016, 0.0160, 0.0007, -0.0500, x=0.0204),
                     S(-0.3900, 0.0016, 0.0160, 0.0007, -0.0480, x=0.0200)], mat='bare', bevel=0.0, segs=2, interp=0)
    b.text('m_inlay', "TS-6", 0.0032, (0.0211, -0.4100, -0.0490), side='right')
    for k, y in enumerate((-0.4260, -0.3940)):
        b.screw('inl_sc%d' % k, (0.0209, y, -0.0490), axis='X', r=0.0011, height=0.0004, kind='slot', mat='metal')
    _pad(b, -0.500, 0.0400, -0.0140, -0.1360, 0.013, 0.010, thick=0.014)
    _stud(b, -0.4400, -0.1225)
    _stud(b, 0.1500, -0.0395, name='stud_f')
    b.fx('hand_r', (0, -0.2280, -0.0600), rot=(-35, 0, 0))
    b.fx('hand_l', (0, 0.0900, -0.0440))
    _shift(b, ACT_L)


@part(id="scout_stock_chassis", name="Skeleton Alloy Chassis", slot="stock", fits=["scout"],
      mods=dict(adsTime=-0.05, spread=-0.05, recoil=0.05, mobility=-0.03, loudness=0.02),
      desc="Machined alloy chassis with a slotted forend, vertical grip, skeleton butt and an accessory slot "
           "under the forend: rigid and quick to the eye, but the bare metal passes on more recoil.")
def scout_stock_chassis(b):
    F = dict(rt=0.0035, rb=0.0060)
    bed = b.loft('bed', [T(-0.2340, 0.0300, -0.0170, -0.0430, **F), T(-0.2240, 0.0400, -0.0160, -0.0480, **F),
                         T(-0.1800, 0.0440, -0.0130, -0.0500, **F), T(-0.1620, 0.0440, -0.0050, -0.0500, **F),
                         T(-0.0120, 0.0440, -0.0050, -0.0500, **F), T(0.0100, 0.0420, -0.0040, -0.0400, **F),
                         T(0.2300, 0.0420, -0.0040, -0.0400, **F), T(0.2400, 0.0370, -0.0055, -0.0370, **F)],
                 mat='primary', bevel=0.0008, segs=4, interp=0)
    _inlet(b, bed, raceway=False)
    # skeleton slots: sides and underside of the forend, pockets beside the action
    b.cut(bed, _slots(b, 'side_sl', [(0.0340, 0.0090, 0.08, (0, 0.0420 + k * 0.0460, -0.0240), 'Y', 'X')
                                     for k in range(5)], segs=6))
    b.cut(bed, _slots(b, 'bot_sl', [(0.0320, 0.0070, 0.02, (0, 0.0650 + k * 0.0550, -0.0400), 'Y', 'Z')
                                    for k in range(3)], segs=5))
    for s in (1, -1):
        b.cut(bed, b.profile('pk%d' % s, _rrect(-0.1500, -0.0300, -0.0420, -0.0130, 0.003), 0.004,
                             loc=(s * 0.0225, 0, 0), bevel=0))
    b.cut(bed, _slots(b, 'act_sl', [(0.0300, 0.0090, 0.08, (0, -0.1300 + k * 0.0380, -0.0345), 'Y', 'X')
                                    for k in range(3)], segs=6))
    b.text('m_ch', "TS-6 CHASSIS", 0.0030, (0.0206, -0.0900, -0.0200), side='right')
    b.text('m_ch_l', "TARN ARMS", 0.0030, (-0.0206, -0.0900, -0.0200), side='left')
    for s in (1, -1):
        for y in (-0.0200, -0.1580):
            b.screw('bed_sc%d' % s, (s * 0.0220, y, -0.0100 if y > -0.1 else -0.0200), axis='X' if s > 0 else '-X',
                    r=0.0026, height=0.0010, kind='hex', mat='bare')
        b.cyl('qd%d' % s, 0.0060, 0.0016, (s * 0.0212, 0.2200, -0.0220), axis='X', mat='metal', segs=18, bevel=0.0004)
    # vertical grip (rubber over-mould), raked 15 degrees
    RK = 15.0
    gl = (0, -0.2000, -0.0470)
    grot = (-(90.0 + RK), 0, 0)

    def gs(t, f, r, w, rf=0.008, rr=0.011):
        return dict(y=t, w=w, h=f - r, z=(f + r) / 2, rt=rf, rr=rr, rb=rr, r=rf)
    b.loft('grip', [gs(-0.004, 0.0200, -0.0220, 0.0270), gs(0.012, 0.0190, -0.0225, 0.0290),
                    gs(0.040, 0.0200, -0.0250, 0.0320), gs(0.070, 0.0195, -0.0245, 0.0315),
                    gs(0.092, 0.0200, -0.0235, 0.0305), gs(0.098, 0.0180, -0.0215, 0.0280)],
           loc=gl, rot=grot, mat='rubber', bevel=0.0, segs=5, interp=2)
    c15, s15 = math.cos(math.radians(RK)), math.sin(math.radians(RK))

    def G(t, f, x=0.0):
        return (x, gl[1] - t * s15 + f * c15, gl[2] - t * c15 - f * s15)
    _boxes(b, 'grip_gr', [((0.0340, 0.0300, 0.0016), G(0.030 + i * 0.0085, -0.002), (-RK, 0, 0)) for i in range(7)],
           mat='rubber', bevel=0.0004)
    b.screw('grip_sc', G(0.0985, 0.0), axis='-Z', r=0.0030, height=0.0010, kind='hex', mat='metal')
    # skeleton butt
    bo = [(-0.2260, -0.0180), (-0.2880, -0.0180), (-0.3130, -0.0040), (-0.4800, -0.0040), (-0.4800, -0.1280),
          (-0.4550, -0.1280), (-0.3000, -0.0460), (-0.2260, -0.0460)]
    butt = b.profile('butt', _fillet(bo, [0, 0.006, 0.008, 0.004, 0.004, 0.008, 0.012, 0]), 0.0260, mat='primary',
                     round=0.0040, bevel=0.0006)
    b.cut(butt, b.profile('butt_win', _fillet([(-0.3300, -0.0190), (-0.4620, -0.0190), (-0.4620, -0.1060),
                                               (-0.3450, -0.0440)], [0.006, 0.006, 0.008, 0.006]), 0.05, bevel=0))
    b.cut(butt, _slots(b, 'neck_sl', [(0.0440, 0.0090, 0.05, (0, -0.2680, -0.0320), 'Y', 'X')], segs=6))
    # cheek rest on two posts, butt pad, hardware
    b.loft('cheek', [T(-0.4600, 0.0300, 0.0080, -0.0090, 0.007, 0.002), T(-0.4480, 0.0340, 0.0100, -0.0100, 0.008, 0.002),
                     T(-0.3450, 0.0340, 0.0100, -0.0100, 0.008, 0.002), T(-0.3300, 0.0290, 0.0060, -0.0090, 0.006, 0.002)],
           mat='secondary', bevel=0.0, segs=5, interp=1)
    for k, y in enumerate((-0.4350, -0.3600)):
        b.cyl('cheek_knob%d' % k, 0.0060, 0.0040, (0.0150, y, -0.0110), axis='X', mat='metal', segs=10, bevel=0.0006)
    _pad(b, -0.4800, 0.0290, -0.0040, -0.1280, 0.005, 0.005, thick=0.016)
    for s in (1, -1):
        b.screw('butt_sc%d' % s, (s * 0.0130, -0.2400, -0.0320), axis='X' if s > 0 else '-X', r=0.0028,
                height=0.0010, kind='hex', mat='bare')
        b.cyl('qd_r%d' % s, 0.0060, 0.0016, (s * 0.0132, -0.4680, -0.0600), axis='X', mat='metal', segs=18,
              bevel=0.0004)
    b.socket('rail_bottom', (0, 0.1200, -0.0400), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.fx('hand_r', G(0.050, -0.002), rot=(-RK, 0, 0))
    b.fx('hand_l', (0, 0.1000, -0.0400))
    _shift(b, ACT_L)


# ---------------------------------------------------------------------------- magazines
def _mag(b, L, mat='metal', rounds=3):
    """Staggered box magazine from the feed lips (z = 0) straight down to z = -L."""
    W, D = MAG_W, MAG_D
    body = _vloft(b, 'body', [(-L, W, D, 0.0035), (-0.0070, W, D, 0.0035), (-0.0015, W - 0.0012, D - 0.0006, 0.0030)],
                  mat=mat, bevel=0.0006, segs=4, interp=0)
    b.cut(body, b.box('cavity', (W - 0.0040, D - 0.0050, 0.040), (0, 0.0002, -0.0150), bevel=0))
    b.cut(body, _slots(b, 'nose', [(0.0130, 0.0100, 0.010, (0, D / 2, -0.0030), 'X', 'Y')]))
    b.cut(body, b.box('lip_gap', (0.0110, 0.0500, 0.010), (0, 0.0100, -0.0010), bevel=0))
    lipp = [(-0.0330, -0.0034), (0.0080, -0.0034), (0.0130, -0.0012), (0.0080, 0.0006), (-0.0315, 0.0006),
            (-0.0335, -0.0008)]
    for s in (1, -1):
        b.profile('lip%d' % s, _fillet(lipp, 0.0006, 2), 0.0040, loc=(s * (W / 2 - 0.0034), 0, -0.0004), mat=mat,
                  bevel=0.0004)
    b.cut(body, b.box('catch', (0.0100, 0.0040, 0.0050), (0, -D / 2, -0.0300), bevel=0))
    b.box('follower', (W - 0.0050, D - 0.0070, 0.0030), (0, 0, -0.0078 - (rounds - 1) * 0.0087 - 0.0078),
          mat='accent', bevel=0.0005)
    for i in range(rounds):
        _round(b, i, (0.0040 if i % 2 == 0 else -0.0040, 0.0008, -0.0078 - i * 0.0087))
    return body


def _floor(b, z, w, d, h=0.0045, mat='metal'):
    """Floor plate whose top face is at z."""
    _vloft(b, 'floor', [(z - h, w - 0.0020, d - 0.0020, 0.0040), (z - h + 0.0015, w, d, 0.0045), (z, w, d, 0.0045)],
           mat=mat, bevel=0.0005, segs=4, interp=0)
    b.cyl('floor_btn', 0.0030, 0.0012, (0, -d * 0.25, z - h - 0.0004), axis='Z', mat='bare', segs=14, bevel=0.0003)


@part(id="scout_mag_3", name="3-Round Flush Magazine", slot="magazine", fits=["scout"],
      mods=dict(mobility=0.03, adsTime=-0.03),
      props=dict(magSize=3, reloadTime=1.7, visibleRounds=3),
      desc="Steel three-round box that sits flush with the bottom metal: nothing to snag, and very little to shoot.")
def scout_mag_3(b):
    L = 0.0375
    _mag(b, L)
    _floor(b, -L, 0.0290, 0.0720, h=0.0040)
    b.cut(b.objs[-2], _boxes(b, 'fl_gr', [((0.020, 0.0016, 0.0020), (0, 0.0100 + i * 0.0050, -L - 0.0040))
                                          for i in range(4)]))


@part(id="scout_mag_5", name="5-Round Magazine", slot="magazine", fits=["scout"], mods={},
      props=dict(magSize=5, reloadTime=1.9, visibleRounds=3),
      desc="Standard steel five-round box with pressed ribs and a removable floor plate.")
def scout_mag_5(b):
    L = 0.0600
    W, D = MAG_W, MAG_D
    body = _mag(b, L)
    b.cut(body, _slots(b, 'ribs', [(D - 0.022, 0.0036, 0.0016, (s * W / 2, 0.0, -0.0445 - k * 0.0065), 'Y', 'X')
                                   for s in (1, -1) for k in range(2)], segs=4))
    b.cut(body, _cyls(b, 'witness', [(0.0018, 0.004, (0, -D / 2, -0.0430 - k * 0.0080))
                                     for k in range(2)], axis='Y', segs=12))
    _floor(b, -L, W + 0.0040, D + 0.0040)
    b.text('m_5', "5", 0.0034, (W / 2 + 0.0001, -0.0240, -0.0480), side='right')


@part(id="scout_mag_10", name="10-Round Polymer Magazine", slot="magazine", fits=["scout"],
      mods=dict(mobility=-0.04, adsTime=0.05),
      props=dict(magSize=10, reloadTime=2.2, visibleRounds=3),
      desc="Long ten-round polymer box with a round-count window: twice the shots, slower to swap and it hangs "
           "low under the rifle.")
def scout_mag_10(b):
    L = 0.1060
    W, D = MAG_W, MAG_D
    body = _mag(b, L, mat='secondary')
    # reinforcing ribs on the exposed part, window strip on the left and right
    _slots(b, 'ribs', [(D * 0.56, 0.0030, W + 0.0020, (0, 0.0135, -0.0440 - k * 0.0098), 'Y', 'X') for k in range(6)],
           mat='secondary', bevel=0.0006, segs=4)
    b.cut(body, _slots(b, 'win_cut', [(0.0560, 0.0060, 0.0016, (s * W / 2, -0.0200, -0.0680), 'Z', 'X')
                                      for s in (1, -1)], segs=4))
    _slots(b, 'window', [(0.0550, 0.0054, W - 0.0010, (0, -0.0200, -0.0680), 'Z', 'X')], mat='window', segs=4)
    _boxes(b, 'spine', [((0.0100, 0.0016, L - 0.046), (0, D / 2 + 0.0002, -(L + 0.042) / 2))], mat='secondary',
           bevel=0.0005)
    _vloft(b, 'floor', [(-L - 0.0085, W + 0.0020, D + 0.0040, 0.0050), (-L - 0.0055, W + 0.0056, D + 0.0070, 0.0060),
                        (-L - 0.0010, W + 0.0056, D + 0.0070, 0.0060), (-L + 0.0010, W + 0.0030, D + 0.0040, 0.0050)],
           mat='secondary', bevel=0.0005, segs=4, interp=1)
    b.cyl('floor_btn', 0.0030, 0.0012, (0, -D * 0.25, -L - 0.0088), axis='Z', mat='metal', segs=14, bevel=0.0003)
    b.text('m_10', "10", 0.0036, (W / 2 + 0.0011, 0.0200, -0.0780), side='right')
