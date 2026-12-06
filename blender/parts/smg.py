"""SMG platform: 'Strix 9' compact 9 mm submachine gun / PCC family (fictional).  v2 remodel.

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    upper  y [-0.250, 0]   body z [-0.016, 0.016] 34 mm wide, top deck to z 0.0265 (30 mm wide),
           top rail top surface z = 0.036
    lower  y [-0.243, -0.006] z [-0.034, -0.0125], 32 mm wide, pillowed sides
    magwell centre y = -0.056 (mag socket z = -0.026 = magwell bottom + 35 mm), flared lip at z -0.0625
    trigger guard y [-0.079, -0.150], grip socket y = -0.150 on the flat underside z = -0.034
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    """Loft section shorthand."""
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def _vloft(b, name, secs, loc=(0, 0, 0), **kw):
    """Loft running along world Z (bottom to top). secs: (z, w, d, r[, yo]) with w = X width,
    d = Y depth, yo = Y offset of the section centre."""
    out = []
    for s in secs:
        z, w, d, r = s[:4]
        yo = s[4] if len(s) > 4 else 0.0
        out.append(dict(y=z, w=w, h=d, r=r, z=-yo))
    return b.loft(name, out, loc=loc, rot=(90, 0, 0), **kw)


def _fillet(pts, r, n=4):
    """Round the corners of a 2D polygon. r = radius or list of radii per vertex (0 = keep sharp)."""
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


def _boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Several boxes in ONE mesh (single boolean cutter or a row of ribs). items = [(size, loc[, rot])]"""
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
    """Several rounded-end slots in one mesh (cutter or raised ribs).
    items = [(length, width, depth, loc, long, deep[, rot])]"""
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
    """Cut a filleted side-silhouette pocket / window through `target`."""
    return b.cut(target, b.profile('pc', _fillet(pts, r), width, loc=(x, 0, 0), bevel=0))


# 9x19 cartridge, centred lengthwise, along +Y (bullet forward)
_CASE = [(-0.0149, 0.0049), (-0.0138, 0.0049), (-0.0134, 0.0041), (-0.0126, 0.0041), (-0.0122, 0.00495),
         (0.0043, 0.0048)]
_BULLET = [(0.0040, 0.00455), (0.0072, 0.00455), (0.0102, 0.0040), (0.0126, 0.0030), (0.0142, 0.0017),
           (0.0149, 0.0004)]


def _round(b, i, loc):
    nm = 'round_%d' % i
    b.lathe(nm + '_case', _CASE, loc=loc, mat='brass', segs=12, node=nm)
    b.lathe(nm + '_bullet', _BULLET, loc=loc, mat='copper', segs=12, node=nm)


def _stack(b, count, y=0.0, z0=-0.0045, pitch=0.0063, xoff=0.0038):
    """Double-stack column, top round first (round_0 sits under the right feed lip)."""
    for i in range(count):
        _round(b, i, (xoff if i % 2 == 0 else -xoff, y, z0 - i * pitch))


MAG_W = 0.0235     # outer width of a stick mag body (inside the magwell)
MAG_D = 0.036      # outer front-back depth


def _mag_top(b, body):
    """Open the top of a mag body, add shaped feed lips and the follower nose cut-out."""
    b.cut(body, b.box('cavity', (0.0175, 0.031, 0.030), (0, 0, -0.010)))
    b.cut(body, _slots(b, 'nose', [(0.012, 0.009, 0.010, (0, MAG_D / 2, -0.0030), 'X', 'Y')]))
    lip = [(-0.014, -0.0022), (0.010, -0.0022), (0.012, -0.0008), (0.010, 0.0004), (-0.013, 0.0004),
           (-0.0145, -0.0006)]
    for s in (1, -1):
        b.profile('lip%d' % s, _fillet(lip, 0.0006, 2), 0.0035, loc=(s * 0.0094, 0, -0.0008), mat='metal',
                  bevel=0.0004)


def _mag_body(b, L, wide=0.0012):
    """Polymer stick-mag shell: parallel inside the magwell, flaring and thickening below it."""
    D, W = MAG_D, MAG_W
    zb = -L + 0.008
    body = _vloft(b, 'body', [(zb, W + wide, D + 0.0014, 0.0045, 0.0003),
                              (zb + 0.03, W + wide, D + 0.0012, 0.0042, 0.0002),
                              (-0.042, W + 0.0006, D + 0.0004, 0.0038),
                              (-0.036, W, D, 0.0035),
                              (-0.0025, W, D, 0.0035)], mat='secondary', bevel=0.0008, segs=4, interp=2)
    _mag_top(b, body)
    b.cut(body, b.box('catch', (0.010, 0.005, 0.006), (0, -D / 2, -0.030)))      # mag catch notch
    return body


def _mag_floor(b, L):
    zf = -L + 0.004
    b.loft('floor', [S(-0.0215, 0.0255, 0.0075, 0.0025, zf), S(-0.0175, 0.0285, 0.0090, 0.003, zf),
                     S(0.0170, 0.0285, 0.0090, 0.003, zf), S(0.0215, 0.0265, 0.0085, 0.003, zf),
                     S(0.0270, 0.0190, 0.0055, 0.0022, zf + 0.0012)], mat='secondary', bevel=0.0006, segs=3)
    b.loft('floor_pad', [S(-0.019, 0.0245, 0.0018, 0.0008, zf - 0.0045), S(0.019, 0.0245, 0.0018, 0.0008,
                                                                             zf - 0.0045)],
           mat='rubber', segs=2)
    # floor plate retaining button
    b.cyl('floor_btn', 0.0032, 0.0016, (0, -0.006, zf - 0.0055), axis='Z', mat='secondary', segs=16)


def _mag_ribs(b, L, W):
    """Front/rear spines and deep horizontal grip ribs below the magwell line."""
    ribs = []
    span = L - 0.075
    for y in (0.0128, -0.0128):
        ribs.append((span, 0.0034, W + 0.0042, (0, y, -0.044 - span / 2), 'Z', 'X'))
    zg0 = -L + 0.027
    for k in range(5):
        ribs.append((0.0165, 0.0024, W + 0.0026, (0, 0.0, zg0 + k * 0.0058), 'Y', 'X'))
    _slots(b, 'ribs', ribs, mat='secondary', bevel=0.0006, segs=4)


def _stick_mag(b, L, rounds, window=False, holes=()):
    W = MAG_W
    body = _mag_body(b, L)
    if window:
        zt, zb = -0.020, -0.168
        b.cut(body, _slots(b, 'win', [(zt - zb, 0.020, W + 0.02, (0, 0, (zt + zb) / 2), 'Z', 'X')]))
        for s in (1, -1):
            b.box('pane%d' % s, (0.0012, 0.0215, zt - zb + 0.002), (s * (W / 2 - 0.0011), 0, (zt + zb) / 2),
                  mat='window', bevel=0.0)
        ticks = []
        for k in range(0, 33, 4):
            z = -0.0045 - k * 0.0063
            if z < zb:
                break
            ticks.append(((W + 0.0012, 0.002 if k % 8 else 0.0032, 0.0009), (0, -0.0136 if k % 8 else -0.0142, z)))
        _boxes(b, 'ticks', ticks, mat='accent')
    else:
        # recessed grip panel between the spines, both sides
        zt, zb = -0.046, -L + 0.020
        b.cut(body, _slots(b, 'gpanel', [(zt - zb, 0.0185, 0.0034, (s * (W / 2 + 0.0006), 0, (zt + zb) / 2), 'Z', 'X')
                                         for s in (1, -1)], segs=8))
    for z in holes:   # blind witness holes, both sides
        b.cut(body, _cyls(b, 'hole', [(0.0021, 0.004, (s * W / 2, 0.0, z)) for s in (1, -1)], segs=12))
    _mag_ribs(b, L, W)
    _mag_floor(b, L)
    _stack(b, rounds)
    return body


# ---------------------------------------------------------------------------- receiver
@part(id="smg_receiver", name="Strix 9 Receiver", slot="receiver",
      base=dict(damage=24, fireRate=900, recoil=0.8, spread=1.6, adsTime=0.20, mobility=1.0, range=30,
                velocity=380, loudness=1.0, modes=["auto", "semi"], caliber="9mm"),
      desc="Compact 9 mm blowback receiver: full-length top rail, flared magwell ahead of the guard, "
           "ambidextrous controls, left-side non-reciprocating charger.")
def smg_receiver(b):
    # ================= upper: main body + narrower top deck (stepped shoulder) + front collar + end plate
    up = b.loft('upper', [S(-0.2445, 0.0325, 0.030, 0.004, -0.0005), S(-0.2405, 0.034, 0.032, 0.003),
                          S(-0.2365, 0.034, 0.032, 0.003), S(-0.0165, 0.034, 0.032, 0.003),
                          S(-0.0125, 0.034, 0.032, 0.003), S(-0.0095, 0.0335, 0.031, 0.0035)], bevel=0.0008, segs=4,
                interp=2)
    deck = b.loft('deck', [S(-0.2495, 0.025, 0.0125, 0.003, 0.0195, rt=0.0045),
                           S(-0.2445, 0.028, 0.0165, 0.001, 0.01825, rt=0.005),
                           S(-0.2405, 0.028, 0.0165, 0.001, 0.01825, rt=0.005),
                           S(-0.0100, 0.028, 0.0165, 0.001, 0.01825, rt=0.005),
                           S(-0.0060, 0.028, 0.0165, 0.001, 0.01825, rt=0.005),
                           S(-0.0020, 0.0272, 0.0160, 0.001, 0.0180, rt=0.0055)], bevel=0.0007, segs=4)
    # split-line belt: a proud ledge along the bottom of the upper
    b.loft('belt', [S(-0.2440, 0.0335, 0.0065, 0.0015, -0.0128), S(-0.2400, 0.0356, 0.0076, 0.0016, -0.0125),
                    S(-0.0170, 0.0356, 0.0076, 0.0016, -0.0125), S(-0.0130, 0.0340, 0.0065, 0.0015, -0.0128)],
           bevel=0.0005, segs=2, interp=1)
    col = b.loft('collar', [S(-0.0125, 0.0345, 0.0405, 0.004, 0.0052), S(-0.0095, 0.0362, 0.0422, 0.0055, 0.0051),
                            S(0.0, 0.0362, 0.0422, 0.0055, 0.0051)], bevel=0.0008, segs=4, interp=1)
    b.loft('end_plate', [S(-0.2500, 0.0330, 0.0570, 0.006, -0.0045), S(-0.2485, 0.0340, 0.0590, 0.006, -0.0045),
                         S(-0.2445, 0.0340, 0.0590, 0.006, -0.0045)], mat='metal', bevel=0.0007, segs=4, interp=1)
    # collar: barrel-nut window slots and cross-bolt screws
    b.cut(col, _slots(b, 'col_sl', [(0.016, 0.004, 0.006, (s * 0.018, -0.006, 0.019), 'Z', 'X') for s in (1, -1)]))
    for s in (1, -1):
        for z in (0.010, -0.007):
            b.screw('hg_scr%d%d' % (s, int(z * 1000)), (s * 0.0181, -0.0058, z), axis='X' if s > 0 else '-X',
                    r=0.0024, kind='hex')

    # ejection port (right): stepped surround pocket + port
    b.cut(up, b.profile('port_sur', _fillet([(-0.0895, -0.0085), (-0.0345, -0.0085), (-0.0345, 0.0125),
                                              (-0.0895, 0.0125)], 0.0035), 0.004, loc=(0.0185, 0, 0), bevel=0))
    b.cut(up, b.profile('port', _fillet([(-0.085, -0.0055), (-0.039, -0.0055), (-0.039, 0.0095),
                                          (-0.085, 0.0095)], 0.0025), 0.016, loc=(0.0175, 0, 0), bevel=0))
    b.cyl('dc_rod', 0.0012, 0.056, (0.0170, -0.062, -0.0068), axis='Y', mat='bare', segs=10)
    # brass deflector wedge behind the port
    b.loft('deflector', [S(-0.1035, 0.002, 0.014, 0.0008, 0.0035, x=0.0172), S(-0.0960, 0.0055, 0.0175, 0.0018, 0.0035, x=0.0185),
                         S(-0.0905, 0.0055, 0.0175, 0.0018, 0.0035, x=0.0185)], bevel=0.0005, segs=3, interp=1)
    # charger slot (left) through body + deck
    for tg in (up, deck):
        b.cut(tg, _slots(b, 'ch_slot', [(0.078, 0.0052, 0.010, (-0.0170, -0.0500, 0.0112), 'Y', 'X')]))
    # recessed side panels with a raked front edge (right one carries the model name)
    panel = [(-0.2365, -0.0058), (-0.1230, -0.0058), (-0.1080, 0.0108), (-0.2365, 0.0108)]
    for s in (1, -1):
        b.cut(up, b.profile('panel', _fillet(panel, [0.002, 0.003, 0.003, 0.002], 3), 0.003, loc=(s * 0.0172, 0, 0),
                            bevel=0))
    # slanted grip serrations in the rear of the panels, raked slashes ahead of the port
    b.cut(up, _boxes(b, 'serr', [((0.0026, 0.0017, 0.0125), (s * 0.0157, -0.2010 - i * 0.0042, 0.0025), (-22, 0, 0))
                                 for s in (1, -1) for i in range(5)]))
    b.cut(up, _slots(b, 'slash', [(0.0115 if s > 0 else 0.0095, 0.0026, 0.004,
                                   (s * 0.0172, -0.0170 - i * 0.0056, 0.0015 if s > 0 else -0.0005), 'Z', 'X', (-28, 0, 0))
                                  for s in (1, -1) for i in range(3)]))
    # lightening flutes on the deck flanks ahead of the optic zone
    b.cut(deck, _slots(b, 'dflute', [(0.034, 0.0032, 0.0022, (s * 0.0140, -0.0300, 0.0205), 'Y', 'X') for s in (1, -1)]))
    # QD sling socket (left rear) on a raised boss in the panel
    qd = b.cyl('qd_boss', 0.0068, 0.0040, (-0.0170, -0.2290, 0.0020), axis='X', mat='primary', segs=24, bevel=0.0008)
    b.cut(qd, b.cyl('qd_hole', 0.0042, 0.008, (-0.0195, -0.2290, 0.0020), axis='X', segs=16))
    b.cyl('qd_pin', 0.0014, 0.004, (-0.0175, -0.2290, 0.0020), axis='X', mat='bare', segs=10)
    # panel screws
    b.screw('ps_l', (-0.0157, -0.1290, 0.0025), axis='-X', r=0.0021, kind='torx')
    b.screw('ps_r', (0.0157, -0.2290, 0.0025), axis='X', r=0.0021, kind='torx')
    b.screw('ps_r2', (0.0157, -0.1290, 0.0025), axis='X', r=0.0021, kind='torx')
    b.rail('top_rail', 0.245, (0, -0.2475, 0.0265))

    # bolt visible in the port (reciprocates)
    bolt = b.loft('bolt', [S(-0.0840, 0.0085, 0.0125, 0.0015, 0.002, x=0.0095),
                           S(-0.0400, 0.0085, 0.0125, 0.0015, 0.002, x=0.0095)],
                  mat='bare', bevel=0.0004, node='anim_bolt', segs=3, interp=0)
    b.cut(bolt, _boxes(b, 'bolt_serr', [((0.002, 0.0011, 0.0085), (0.0138, -0.0700 - i * 0.0026, 0.002))
                                         for i in range(6)]))
    b.box('extractor', (0.0018, 0.012, 0.003), (0.0137, -0.0470, 0.0060), mat='metal', bevel=0.0004,
          node='anim_bolt')
    b.cyl('extractor_pin', 0.0009, 0.002, (0.0142, -0.0440, 0.0060), axis='X', mat='bare', segs=8, node='anim_bolt')

    # left-side charging handle: arm in the slot + shaped folding knob with grip grooves
    b.box('ch_arm', (0.0065, 0.010, 0.0042), (-0.0180, -0.0205, 0.0112), mat='metal', bevel=0.0006)
    knob = b.profile('ch_knob', _fillet([(-0.0285, 0.0055), (-0.0130, 0.0055), (-0.0110, 0.0115),
                                         (-0.0135, 0.0175), (-0.0285, 0.0175)], [0.003, 0.002, 0.003, 0.002, 0.003]),
                     0.0085, loc=(-0.0245, 0, 0), mat='secondary', round=0.0025, bevel=0.0006)
    b.cut(knob, _boxes(b, 'ch_grip', [((0.004, 0.0012, 0.014), (-0.0290, -0.0255 + i * 0.0030, 0.0115))
                                      for i in range(4)]))

    # ================= lower receiver (pillowed sides) + flared magwell + guard
    lo_pts = [(-0.006, -0.0125), (-0.243, -0.0125), (-0.243, -0.028), (-0.236, -0.034), (-0.084, -0.034),
              (-0.084, -0.042), (-0.030, -0.042), (-0.018, -0.027), (-0.006, -0.019)]
    lo = b.profile('lower', _fillet(lo_pts, [0, 0, 0.003, 0.004, 0, 0, 0, 0.006, 0.003]), 0.032,
                   round=0.003, bevel=0.0008)
    for sx in (1, -1):
        b.cut(lo, b.profile('lo_panel', _fillet([(-0.2345, -0.0300), (-0.1880, -0.0300), (-0.1810, -0.0170),
                                                 (-0.2345, -0.0170)], 0.002, 3), 0.002, loc=(sx * 0.0160, 0, 0),
                            bevel=0))
    mw = _vloft(b, 'magwell', [(-0.0625, 0.0352, 0.0565, 0.0050), (-0.0598, 0.0346, 0.0555, 0.0048),
                               (-0.0560, 0.0316, 0.0515, 0.0042), (-0.0320, 0.0312, 0.0500, 0.0040),
                               (-0.0170, 0.0312, 0.0520, 0.0040, 0.001)], loc=(0, -0.056, 0), bevel=0.0008,
                segs=4, interp=2)
    for tg in (mw, lo):
        b.cut(tg, b.box('mw_cav', (0.0245, 0.0375, 0.058), (0, -0.056, -0.035)))
    b.cut(mw, _vloft(b, 'mw_flare', [(-0.0660, 0.0300, 0.0450, 0.004), (-0.0575, 0.0245, 0.0375, 0.002),
                                     (-0.0520, 0.0245, 0.0375, 0.002)], loc=(0, -0.056, 0), segs=3, interp=1))
    # magwell grip texture: front horizontal grooves + side grooves
    b.cut(mw, _boxes(b, 'mw_front', [((0.026, 0.003, 0.0016), (0, -0.0305, -0.0505 + i * 0.0036)) for i in range(5)]))
    b.cut(mw, _slots(b, 'mw_side', [(0.028, 0.0018, 0.003, (s * 0.0156, -0.0560, -0.0505 + i * 0.0040), 'Y', 'X')
                                    for s in (1, -1) for i in range(4)]))
    # trigger guard
    tg_out = [(-0.0790, -0.0330), (-0.0790, -0.0620), (-0.0830, -0.0655), (-0.1380, -0.0655), (-0.1500, -0.0520),
              (-0.1500, -0.0330)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.003, 0.004, 0.006, 0.004, 0]), 0.011, round=0.0025,
                      bevel=0.0007)
    _prof_cut(b, guard, [(-0.0875, -0.028), (-0.0875, -0.0605), (-0.1365, -0.0605), (-0.1460, -0.0500),
                         (-0.1460, -0.028)], 0.03, r=0.003)
    # curved trigger blade
    trig = [(-0.1080, -0.0335), (-0.1165, -0.0335), (-0.1185, -0.0420), (-0.1175, -0.0500), (-0.1125, -0.0565),
            (-0.1085, -0.0575), (-0.1105, -0.0520), (-0.1115, -0.0440), (-0.1085, -0.0365)]
    b.profile('trigger', _fillet(trig, 0.0012, 2), 0.0055, mat='metal', round=0.0010, bevel=0.0004)
    # pins in raised bosses
    for (y, z, r) in ((-0.0140, -0.0200, 0.0026), (-0.2320, -0.0220, 0.0026), (-0.1100, -0.0240, 0.0018),
                      (-0.1280, -0.0240, 0.0018)):
        _cyls(b, 'boss', [(r + 0.0022, 0.0012, (s * 0.0160, y, z)) for s in (1, -1)], mat='primary', segs=18,
              bevel=0.0004)
        _cyls(b, 'pin', [(r, 0.0346, (0, y, z))], mat='bare', segs=14, bevel=0.0003)
    # ambi selector: hub + forward paddle; markings on the left
    sel = [(-0.1720, -0.0248), (-0.1590, -0.0240), (-0.1545, -0.0215), (-0.1590, -0.0190), (-0.1720, -0.0192)]
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0056, 0.0030, (s * 0.0172, -0.170, -0.022), axis='X', mat='metal', segs=20,
              bevel=0.0005)
        pad = sel if s < 0 else [(y + 0.005, z) for (y, z) in sel]
        b.profile('sel_lever%d' % s, _fillet(pad, 0.0012, 2), 0.0026, loc=(s * 0.0195, 0, 0), mat='metal',
                  bevel=0.0005)
    b.cyl('sel_dot', 0.0011, 0.0008, (-0.0164, -0.1830, -0.0150), axis='X', mat='accent', segs=10)
    b.text('m_safe', "S", 0.0032, (-0.0163, -0.1500, -0.0218), side='left')
    b.text('m_fire', "F", 0.0032, (-0.0163, -0.1780, -0.0292), side='left')
    # fenced mag release (right) and paddle bolt catch (left)
    b.tube('mr_fence', 0.0064, 0.0049, 0.0024, (0.0168, -0.0900, -0.0235), axis='X', mat='primary', segs=20)
    b.cyl('mag_rel', 0.0042, 0.0034, (0.0172, -0.0900, -0.0235), axis='X', mat='metal', segs=18, bevel=0.0006)
    bc = b.profile('bolt_catch', _fillet([(-0.0860, -0.0270), (-0.1000, -0.0255), (-0.1010, -0.0185),
                                          (-0.0860, -0.0165)], 0.0018, 2), 0.0028, loc=(-0.0172, 0, 0),
                   mat='metal', bevel=0.0005)
    b.cut(bc, _boxes(b, 'bc_serr', [((0.0012, 0.0010, 0.008), (-0.0187, -0.0885 - i * 0.0028, -0.0218))
                                    for i in range(4)]))
    # markings
    b.text('m_model', "STRIX 9", 0.0046, (0.0157, -0.1650, 0.0026), side='right')
    b.text('m_cal', "9x19", 0.0032, (0.0151, -0.2100, -0.0235), side='right')
    b.text('m_serial', "SX0417", 0.0028, (-0.0151, -0.2110, -0.0235), side='left')

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['smg'], default='smg_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['smg'], default='smg_hg_mlok')
    b.socket('stock', (0, -0.250, 0.0), slot='stock', tags=['smg'], default='smg_stock_fold')
    b.socket('grip', (0, -0.150, -0.034), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, -0.056, -0.026), slot='magazine', tags=['smg'], default='smg_mag_32')
    b.socket('optic', (0, -0.140, 0.036), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.019, -0.062, 0.004))
    b.fx('sight', (0, -0.170, 0.050))


# ---------------------------------------------------------------------------- barrels
def _barrel(b, L, flutes=0):
    thr0 = L - 0.013
    pts = [(0, 0.0128), (0.0008, 0.0135), (0.0150, 0.0135), (0.0158, 0.0128), (0.0170, 0.0114), (0.0230, 0.0114),
           (0.0240, 0.0106), (0.0260, 0.0099), (0.0400, 0.0098), (thr0 - 0.014, 0.0088), (thr0 - 0.012, 0.0088),
           (thr0 - 0.0112, 0.0080), (thr0 - 0.0015, 0.0080), (thr0 - 0.0010, 0.0071), (thr0, 0.0071)]
    z = thr0
    while z < L - 0.0012:                    # 1/2-28 style thread teeth on a 15 mm tip
        pts += [(z + 0.0004, 0.0071), (z + 0.0008, 0.0075), (z + 0.0012, 0.0075)]
        z += 0.0012
    pts += [(L - 0.0004, 0.0072), (L, 0.0066)]
    bar = b.lathe('barrel', pts, mat='metal', segs=32)
    b.cut(bar, b.lathe('bore', [(L - 0.06, 0.0045), (L - 0.0006, 0.0045), (L + 0.001, 0.0060)], segs=16))
    # barrel extension wrench notches
    b.cut(bar, _boxes(b, 'nut_notch', [((0.005, 0.010, 0.004),
                                        (0.0135 * math.sin(math.radians(a)), 0.008, 0.0135 * math.cos(math.radians(a))),
                                        (0, a, 0)) for a in range(30, 360, 60)]))
    # extractor cut at the breech
    b.cut(bar, b.box('ext_cut', (0.004, 0.006, 0.004), (0.0125, 0.002, 0.0)))
    if flutes:
        y0, y1 = 0.048, thr0 - 0.020
        b.cut(bar, _slots(b, 'flutes', [(y1 - y0, 0.0026, 0.004,
                                         (0.0094 * math.sin(math.radians(a)), (y0 + y1) / 2,
                                          0.0094 * math.cos(math.radians(a))), 'Y', 'Z', (0, a, 0))
                                        for a in range(0, 360, 360 // flutes)]))
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default=None)
    b.fx('muzzle', (0, L, 0))
    return bar


@part(id="smg_barrel_short", name="Strix 115 mm Barrel", slot="barrel", fits=["smg"],
      mods=dict(range=-0.15, velocity=-0.08, mobility=0.04, adsTime=-0.04, loudness=0.08, recoil=0.04),
      desc="4.5 in stub barrel for the shortest builds. Handy, loud, loses reach.")
def smg_barrel_short(b):
    _barrel(b, 0.115)


@part(id="smg_barrel_std", name="Strix 200 mm Barrel", slot="barrel", fits=["smg"], mods={},
      desc="Fluted 8 in standard barrel with a threaded 15 mm tip.")
def smg_barrel_std(b):
    _barrel(b, 0.200, flutes=6)
    b.sockets[-1]['default'] = 'mz_flash_hider'


@part(id="smg_barrel_long", name="Strix 260 mm Barrel", slot="barrel", fits=["smg"],
      mods=dict(range=0.15, velocity=0.07, recoil=-0.04, mobility=-0.04, adsTime=0.05),
      desc="10 in carbine-length fluted barrel for more velocity and reach.")
def smg_barrel_long(b):
    _barrel(b, 0.260, flutes=6)


# ---------------------------------------------------------------------------- handguards
def _hg_shell(b, L, w=0.046, zb=-0.026, zt=0.0265, rt=0.011, rb=0.009, bore_r=0.0175):
    """Shaped handguard: rear clamp collar, flat-sided mid section (sockets sit on it) and a stepped nose."""
    h, zc = zt - zb, (zt + zb) / 2
    body = b.loft('hg', [S(0.0080, w, h, 0.0, zc, rt=rt, rb=rb), S(L - 0.0090, w, h, 0.0, zc, rt=rt, rb=rb)],
                  bevel=0.0007, segs=1, interp=0)
    collar = b.loft('hg_collar', [S(0.0, w + 0.0010, h + 0.0012, 0.0, zc - 0.0006, rt=rt, rb=rb + 0.001),
                                  S(0.0095, w + 0.0010, h + 0.0012, 0.0, zc - 0.0006, rt=rt, rb=rb + 0.001)],
                    bevel=0.0008, segs=1, interp=0)
    nose = b.loft('hg_nose', [S(L - 0.0100, w - 0.0030, h - 0.0030, 0.0, zc - 0.0010, rt=rt + 0.002, rb=rb + 0.002),
                              S(L - 0.0015, w - 0.0040, h - 0.0040, 0.0, zc - 0.0015, rt=rt + 0.003, rb=rb + 0.003),
                              S(L, w - 0.0060, h - 0.0060, 0.0, zc - 0.0020, rt=rt + 0.003, rb=rb + 0.003)],
                  bevel=0.0007, segs=1, interp=1)
    for tg in (body, collar, nose):
        b.cut(tg, b.cyl('bore', bore_r, L + 0.02, (0, L / 2, 0), segs=32))
    # collar split + clamp screws (bottom), nose screws
    b.cut(collar, b.box('split', (0.0016, 0.012, 0.010), (0, 0.0048, zb - 0.002)))
    b.cut(collar, _slots(b, 'c_groove', [(0.002, 0.0012, 0.004, (s * (w / 2 + 0.0005), 0.0048, zc), 'Z', 'X')
                                          for s in (1, -1)]))
    for s in (1, -1):
        b.screw('clamp%d' % s, (s * 0.0060, 0.0048, zb - 0.0006), axis='-Z', r=0.0022, kind='hex')
        b.screw('nose%d' % s, (s * (w / 2 - 0.0015), L - 0.0055, zc - 0.006), axis='X' if s > 0 else '-X',
                r=0.0018, kind='torx')
    return body, collar, nose


def _facet(w, zt, zb, rt, rb, top, s):
    """Centre (x, z) and Y-rotation of the 45-degree chamfer of a segs=1 loft corner."""
    r = rt if top else rb
    sz = 1 if top else -1
    cxc, czc = w / 2 - r, (zt - r) if top else (zb + r)
    x, z = cxc + r / 2, czc + sz * r / 2
    return s * x, z, -45 * s * sz


def _hg_slots(b, body, centres, slot_len, w=0.046, zb=-0.026, zt=0.0265, rt=0.011, rb=0.009, vents=True):
    cut = []
    for y in centres:
        cut.append((slot_len, 0.0074, 0.07, (0, y, 0.0), 'Y', 'X'))                 # both side walls
        cut.append((slot_len, 0.0074, 0.012, (0, y, zb + 0.003), 'Y', 'Z'))         # bottom wall
    b.cut(body, _slots(b, 'mlok', cut))
    if vents:
        vc = []
        for y in centres:
            for s in (1, -1):
                x, z, a = _facet(w, zt, zb, rt, rb, True, s)
                vc.append((slot_len * 0.62, 0.0042, 0.0045, (x, y, z), 'Y', 'X', (0, a, 0)))
                x, z, a = _facet(w, zt, zb, rt, rb, False, s)
                vc.append((slot_len * 0.45, 0.0036, 0.0045, (x, y, z), 'Y', 'X', (0, a, 0)))
        b.cut(body, _slots(b, 'vents', vc))


def _hg_sockets(b, L, side_x, bottom_z, bottom_default=None):
    m = L / 2
    b.socket('rail_bottom', (0, m, bottom_z), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'],
             default=bottom_default)
    b.socket('rail_left', (-side_x, m, 0), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (side_x, m, 0), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.socket('optic_front', (0, L * 0.55, 0.036), slot='optic', tags=['pic'])


@part(id="smg_hg_short", name="Strix Short M-LOK Handguard", slot="handguard", fits=["smg"],
      mods=dict(mobility=0.03, adsTime=-0.02, recoil=0.03),
      desc="105 mm slotted handguard for stub-barrel builds.")
def smg_hg_short(b):
    L = 0.105
    body, collar, nose = _hg_shell(b, L)
    _hg_slots(b, body, [L / 2 - 0.028, L / 2, L / 2 + 0.028], 0.020)
    b.rail('top_rail', L - 0.004, (0, 0.002, 0.0265))
    _hg_sockets(b, L, 0.023, -0.026)


@part(id="smg_hg_mlok", name="Strix M-LOK Handguard", slot="handguard", fits=["smg"], mods={},
      desc="190 mm free-float octagonal handguard, M-LOK slots at 3, 6 and 9 o'clock, continuous top rail.")
def smg_hg_mlok(b):
    L = 0.190
    body, collar, nose = _hg_shell(b, L)
    _hg_slots(b, body, [L / 2 + k * 0.034 for k in (-2, -1, 0, 1, 2)], 0.026)
    b.rail('top_rail', L - 0.004, (0, 0.002, 0.0265))
    # QD sling cup at the front left, on a stadium boss
    boss = _slots(b, 'qd_boss', [(0.020, 0.013, 0.003, (-0.0235, L - 0.024, -0.0090), 'Y', 'X')], bevel=0.0008,
                  segs=8)
    b.cut(boss, b.cyl('qd_hole', 0.0042, 0.01, (-0.0262, L - 0.024, -0.0090), axis='X', segs=16))
    b.cyl('qd_pin', 0.0014, 0.004, (-0.0240, L - 0.024, -0.0090), axis='X', mat='bare', segs=10)
    _hg_sockets(b, L, 0.023, -0.026, bottom_default='rail_short')


@part(id="smg_hg_quad", name="Strix Quad-Rail Handguard", slot="handguard", fits=["smg"],
      mods=dict(mobility=-0.04, adsTime=0.03, recoil=-0.04),
      desc="170 mm handguard with four picatinny rails machined in. Heavy, but everything clamps on.")
def smg_hg_quad(b):
    L = 0.170
    w, zb, zt = 0.040, -0.022, 0.0265
    body, collar, nose = _hg_shell(b, L, w=w, zb=zb, zt=zt, rt=0.010, rb=0.010, bore_r=0.0165)
    # stadium vents on the chamfer facets
    vc = []
    for i in range(6):
        y = 0.032 + i * 0.021
        for s in (1, -1):
            for top in (True, False):
                x, z, a = _facet(w, zt, zb, 0.010, 0.010, top, s)
                vc.append((0.013, 0.0040, 0.0045, (x, y, z), 'Y', 'X', (0, a, 0)))
    b.cut(body, _slots(b, 'vents', vc))
    b.rail('top_rail', L - 0.004, (0, 0.002, zt))
    rl = 0.130
    y0 = (L - rl) / 2 + 0.006
    b.rail('rail_b', rl, (0, y0, zb), rot=(0, 180, 0))
    b.rail('rail_r', rl, (w / 2, y0, 0.0), rot=(0, 90, 0))
    b.rail('rail_l', rl, (-w / 2, y0, 0.0), rot=(0, -90, 0))
    # sculpted rail-section end stops
    for yy in (y0 - 0.002, y0 + rl + 0.002):
        b.loft('cap_b%d' % int(yy * 1000), [S(yy - 0.002, 0.020, 0.0062, 0.0018, zb - 0.0028),
                                            S(yy + 0.002, 0.020, 0.0062, 0.0018, zb - 0.0028)],
               bevel=0.0005, segs=3, interp=0)
        for s in (1, -1):
            b.loft('cap_%d_%d' % (s, int(yy * 1000)), [S(yy - 0.002, 0.0062, 0.020, 0.0018, 0.0, x=s * (w / 2 + 0.0028)),
                                                       S(yy + 0.002, 0.0062, 0.020, 0.0018, 0.0, x=s * (w / 2 + 0.0028))],
                   bevel=0.0005, segs=3, interp=0)
    m = y0 + rl / 2
    b.socket('rail_bottom', (0, m, -0.022 - 0.0095), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.socket('rail_left', (-0.020 - 0.0095, m, 0), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (0.020 + 0.0095, m, 0), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.socket('optic_front', (0, L * 0.55, 0.036), slot='optic', tags=['pic'])


# ---------------------------------------------------------------------------- stocks
def _butt_pad(b, y_front, z_top, z_bot, width, thick=0.010):
    """Rubber recoil pad: lofted, slightly crowned, with horizontal grip grooves on the rear face."""
    h, zc = z_top - z_bot, (z_top + z_bot) / 2
    pad = b.loft('pad', [S(y_front, width, h, 0.006, zc), S(y_front - thick * 0.6, width + 0.001, h + 0.001, 0.0065, zc),
                         S(y_front - thick, width - 0.003, h - 0.003, 0.0065, zc)], mat='rubber', bevel=0.0006,
                 segs=4, interp=1)
    yb = y_front - thick
    b.cut(pad, _slots(b, 'pad_gr', [(width - 0.006, 0.0018, 0.003, (0, yb, z_bot + 0.010 + i * 0.008), 'X', 'Y')
                                    for i in range(int((h - 0.016) / 0.008))]))
    return pad


@part(id="smg_stock_fold", name="Strix Folding Skeleton Stock", slot="stock", fits=["smg"],
      mods=dict(recoil=-0.15, spread=-0.06, adsTime=0.04, mobility=-0.03),
      desc="Side-folding skeleton stock on a steel hinge. Folds right, clear of the ejection port.")
def smg_stock_fold(b):
    # hinge block on the receiver face + knuckle on the right
    hb = b.loft('hinge_block', [S(0.0, 0.034, 0.046, 0.006, 0.0025), S(-0.0035, 0.0345, 0.0465, 0.0065, 0.0025),
                                S(-0.0165, 0.0310, 0.0420, 0.0075, 0.0030)], bevel=0.0008, segs=4, interp=1)
    b.cut(hb, _slots(b, 'hb_gr', [(0.030, 0.0018, 0.003, (s * 0.0168, -0.0045, 0.0025), 'Z', 'X') for s in (1, -1)]))
    b.cyl('knuckle', 0.0062, 0.044, (0.0135, -0.016, 0.003), axis='Z', mat='metal', segs=24, bevel=0.0008)
    b.cyl('knuckle_cap', 0.0034, 0.048, (0.0135, -0.016, 0.003), axis='Z', mat='bare', segs=14, bevel=0.0004)
    b.tube('rel_fence', 0.0060, 0.0047, 0.0022, (-0.0170, -0.0080, 0.0050), axis='X', mat='primary', segs=20)
    b.cyl('release', 0.0042, 0.0034, (-0.0178, -0.0080, 0.0050), axis='X', mat='metal', segs=18, bevel=0.0006)

    def ztop(y):   # inner edge of the top strut
        return 0.010 + (y + 0.030) * (0.006 / -0.160)

    def zbot(y):   # inner edge of the lower strut
        return -0.012 + (y + 0.040) * 0.42

    outer = [(-0.012, 0.019), (-0.050, 0.022), (-0.200, 0.026), (-0.212, 0.031), (-0.222, 0.030),
             (-0.224, -0.082), (-0.214, -0.089), (-0.198, -0.084), (-0.060, -0.026), (-0.012, -0.018)]
    frame = b.profile('frame', _fillet(outer, [0.002, 0.03, 0.01, 0.004, 0.002, 0.004, 0.004, 0.012, 0.02, 0.002], 4),
                      0.022, mat="secondary", round=0.003, bevel=0.0007)
    for (ya, yb) in ((-0.030, -0.108), (-0.120, -0.204)):
        win = [(ya, ztop(ya)), (yb, ztop(yb)), (yb, max(zbot(yb), -0.064)), (ya, zbot(ya))]
        if yb < -0.2:
            win = [(ya, ztop(ya)), (yb + 0.006, ztop(yb)), (yb, ztop(yb) - 0.006), (yb, -0.060),
                   (yb + 0.008, zbot(yb + 0.008)), (ya, zbot(ya))]
        _prof_cut(b, frame, win, 0.05, r=0.006)
    # moulded channels along both struts (both sides)
    for s in (1, -1):
        b.cut(frame, _slots(b, 'ch_top', [(0.150, 0.0036, 0.0024, (s * 0.011, -0.117, 0.0175), 'Y', 'X', (-1.6, 0, 0))]))
    # cheek riser on the top strut
    b.loft('cheek', [S(-0.088, 0.016, 0.0040, 0.0018, 0.0228), S(-0.100, 0.0255, 0.0075, 0.0033, 0.0250),
                     S(-0.190, 0.0255, 0.0085, 0.0035, 0.0283), S(-0.205, 0.0220, 0.0065, 0.0030, 0.0290)],
           mat='rubber', bevel=0.0004, segs=4, interp=2)
    # butt plate
    bp = b.loft('buttplate', [S(-0.2110, 0.0240, 0.1140, 0.0060, -0.0290), S(-0.2160, 0.0300, 0.1220, 0.0080, -0.0290),
                              S(-0.2240, 0.0310, 0.1240, 0.0085, -0.0290)], mat='secondary', bevel=0.0007, segs=4,
                interp=1)
    b.cut(bp, _slots(b, 'sling', [(0.016, 0.0048, 0.05, (0, -0.2185, -0.0730), 'Z', 'X')]))
    _butt_pad(b, -0.224, 0.033, -0.091, 0.031)
    for (y, z) in ((-0.110, 0.0165), (-0.214, -0.020), (-0.214, 0.015)):
        b.screw('scr%d' % int(-z * 1000 + -y * 10000), (0.0110 if y > -0.2 else 0.0155, y, z), axis='X', r=0.0021,
                kind='torx')


@part(id="smg_stock_pdw", name="Strix PDW Twin-Rod Stock", slot="stock", fits=["smg"],
      mods=dict(recoil=-0.10, spread=-0.04, adsTime=0.02, mobility=-0.01),
      desc="Collapsing twin-rod PDW stock, shown extended. Short and light, a little less stable.")
def smg_stock_pdw(b):
    hs = b.loft('housing', [S(0.0, 0.040, 0.044, 0.007, 0.002), S(-0.004, 0.046, 0.040, 0.009, 0.0005),
                            S(-0.026, 0.046, 0.038, 0.009, 0.0), S(-0.032, 0.042, 0.033, 0.010, -0.001)],
                bevel=0.0008, segs=5, interp=2)
    b.cut(hs, _slots(b, 'hs_gr', [(0.030, 0.0022, 0.004, (0, -0.010 - i * 0.0055, 0.0195), 'X', 'Z') for i in range(4)]))
    for s in (1, -1):
        lat = b.profile('latch%d' % s, _fillet([(-0.010, -0.0105), (-0.029, -0.0095), (-0.031, 0.0005),
                                                (-0.012, 0.0015)], 0.0025, 3), 0.0035, loc=(s * 0.0240, 0, 0),
                        mat='metal', round=0.0012, bevel=0.0004)
        b.cut(lat, _boxes(b, 'lat_serr', [((0.003, 0.0011, 0.009), (s * 0.0258, -0.019 - i * 0.0026, -0.0045))
                                          for i in range(4)]))
    _cyls(b, 'rods', [(0.0042, 0.160, (s * 0.0155, -0.095, -0.006)) for s in (1, -1)], axis='Y', mat='bare', segs=20,
          bevel=0.0003)
    _cyls(b, 'rod_bush', [(0.0064, 0.004, (s * 0.0155, -0.0335, -0.006)) for s in (1, -1)], axis='Y',
          mat='metal', segs=20, bevel=0.0006)
    # rear yoke tying the rods to the butt plate
    b.loft('rod_block', [S(-0.158, 0.040, 0.013, 0.006, -0.006), S(-0.164, 0.046, 0.017, 0.0075, -0.006),
                         S(-0.170, 0.046, 0.019, 0.008, -0.007)], bevel=0.0007, segs=4, interp=1)
    plate = b.loft('plate', [S(-0.1660, 0.0420, 0.0880, 0.0060, -0.0230), S(-0.1700, 0.0460, 0.0950, 0.0085, -0.0240),
                             S(-0.1840, 0.0460, 0.0960, 0.0085, -0.0240)], mat='secondary', bevel=0.0007, segs=4,
                   interp=1)
    b.cut(plate, _slots(b, 'plate_win', [(0.026, 0.0085, 0.06, (0, -0.1745, -0.046), 'Z', 'X')]))
    _butt_pad(b, -0.184, 0.024, -0.072, 0.044, thick=0.009)
    for s in (1, -1):
        b.screw('ps%d' % s, (s * 0.0228, -0.176, 0.010), axis='X' if s > 0 else '-X', r=0.0020, kind='torx')


@part(id="smg_stock_fixed", name="Strix Fixed Polymer Stock", slot="stock", fits=["smg"],
      mods=dict(recoil=-0.20, spread=-0.08, adsTime=0.07, mobility=-0.06),
      desc="Solid polymer fixed stock with a raised comb and storage compartment. Most stable, heaviest.")
def smg_stock_fixed(b):
    pts = [(0, 0.022), (-0.020, 0.023), (-0.080, 0.026), (-0.205, 0.030), (-0.222, 0.032), (-0.222, -0.088),
           (-0.200, -0.094), (-0.150, -0.066), (-0.070, -0.040), (-0.030, -0.032), (0, -0.032)]
    body = b.profile('stock', _fillet(pts, [0.0, 0.02, 0.05, 0.01, 0.004, 0.005, 0.010, 0.04, 0.04, 0.01, 0.0], 4),
                     0.034, mat='secondary', round=0.008, bevel=0.0008)
    # lightening pockets both sides, split by a moulded web
    pockets = ([(-0.040, 0.012), (-0.107, 0.0138), (-0.107, -0.0350), (-0.060, -0.022)],
               [(-0.119, 0.0142), (-0.190, 0.016), (-0.200, -0.060), (-0.150, -0.050), (-0.119, -0.0405)])
    for s in (1, -1):
        for pk in pockets:
            _prof_cut(b, body, pk, 0.012, x=s * 0.0175, r=0.007)
    b.cut(body, _slots(b, 'sling', [(0.016, 0.0055, 0.05, (0, -0.2075, -0.0760), 'Z', 'X')]))
    # storage door (left rear pocket floor): raised panel with a finger notch
    door = _slots(b, 'door', [(0.050, 0.022, 0.0016, (-0.0122, -0.156, -0.012), 'Y', 'X')], mat='secondary',
                  bevel=0.0005, segs=8)
    b.cut(door, _slots(b, 'door_n', [(0.008, 0.004, 0.004, (-0.0130, -0.1335, -0.012), 'Z', 'X')]))
    # QD sling cup at the toe (both sides)
    for s in (1, -1):
        qd = b.cyl('qd%d' % s, 0.0058, 0.0030, (s * 0.0160, -0.1760, -0.0680), axis='X', mat='metal', segs=24,
                   bevel=0.0006)
        b.cut(qd, b.cyl('qdh', 0.0036, 0.006, (s * 0.0180, -0.1760, -0.0680), axis='X', segs=16))
    # comb pad and receiver adapter
    b.loft('comb', [S(-0.068, 0.016, 0.0040, 0.0018, 0.0255), S(-0.082, 0.029, 0.0080, 0.0038, 0.0272),
                    S(-0.195, 0.029, 0.0095, 0.0040, 0.0318), S(-0.212, 0.026, 0.0075, 0.0035, 0.0328)],
           mat='rubber', bevel=0.0004, segs=4, interp=2)
    b.loft('adapter', [S(0.0, 0.036, 0.048, 0.006, -0.004), S(-0.004, 0.0365, 0.0485, 0.0065, -0.004),
                       S(-0.012, 0.0340, 0.0450, 0.0080, -0.004)], bevel=0.0008, segs=4, interp=1)
    _butt_pad(b, -0.222, 0.032, -0.092, 0.036, thick=0.012)
    for z in (0.008, -0.016):
        for s in (1, -1):
            b.screw('scr%d%d' % (s, int(z * 1000)), (s * 0.0181, -0.0060, z), axis='X' if s > 0 else '-X', r=0.0022,
                    kind='hex')


@part(id="smg_stock_cap", name="Strix Receiver End Cap", slot="stock", fits=["smg"],
      mods=dict(recoil=0.20, spread=0.15, adsTime=-0.12, mobility=0.08),
      desc="Stockless end cap with a sling loop for the most compact pistol-style build.")
def smg_stock_cap(b):
    cap = b.loft('cap', [S(0.0, 0.034, 0.054, 0.006, -0.003), S(-0.004, 0.0345, 0.0545, 0.0065, -0.003),
                         S(-0.014, 0.0320, 0.0500, 0.0090, -0.0035), S(-0.020, 0.0270, 0.0400, 0.0100, -0.0040)],
                 mat='secondary', bevel=0.0008, segs=5, interp=2)
    b.cut(cap, _slots(b, 'cap_gr', [(0.022, 0.0018, 0.006, (0, -0.0045 - i * 0.0042, 0.0240), 'X', 'Z')
                                    for i in range(3)]))
    b.cut(cap, b.box('seam', (0.040, 0.0010, 0.060), (0, -0.0035, -0.003)))
    boss = b.loft('loop_boss', [S(-0.016, 0.016, 0.014, 0.004, -0.006), S(-0.025, 0.013, 0.011, 0.004, -0.006)],
                  mat='metal', bevel=0.0006, segs=4, interp=1)
    b.tube('loop', 0.0115, 0.0075, 0.005, (0, -0.0325, -0.006), axis='X', mat='metal', segs=28)
    _cyls(b, 'loop_pin', [(0.0020, 0.018, (0, -0.0225, -0.006))], mat='bare', segs=12)
    for s in (1, -1):
        qd = b.cyl('qd%d' % s, 0.0066, 0.0036, (s * 0.0168, -0.0105, 0.002), axis='X', mat='metal', segs=24,
                   bevel=0.0006)
        b.cut(qd, b.cyl('qdh', 0.0041, 0.006, (s * 0.0190, -0.0105, 0.002), axis='X', segs=16))


# ---------------------------------------------------------------------------- magazines
@part(id="smg_mag_20", name="Strix 20-Round Magazine", slot="magazine", fits=["smg"],
      mods=dict(mobility=0.03, adsTime=-0.02),
      props=dict(magSize=20, reloadTime=1.6, visibleRounds=3),
      desc="Short 20-round double-stack polymer magazine. Quick to stow and swap.")
def smg_mag_20(b):
    _stick_mag(b, 0.150, 3, holes=(-0.060, -0.085))


@part(id="smg_mag_32", name="Strix 32-Round Magazine", slot="magazine", fits=["smg"], mods={},
      props=dict(magSize=32, reloadTime=1.9, visibleRounds=3),
      desc="Standard 32-round double-stack polymer magazine with witness holes.")
def smg_mag_32(b):
    _stick_mag(b, 0.215, 3, holes=(-0.060, -0.095, -0.130, -0.165))


@part(id="smg_mag_32_window", name="Strix 32-Round Window Magazine", slot="magazine", fits=["smg"],
      mods=dict(reloadTime=-0.03),
      props=dict(magSize=32, reloadTime=1.85, visibleRounds=26),
      desc="32-round magazine with smoked side windows showing the cartridge stack.")
def smg_mag_32_window(b):
    _stick_mag(b, 0.215, 26, window=True)


@part(id="smg_mag_drum_50", name="Strix 50-Round Drum", slot="magazine", fits=["smg"],
      mods=dict(mobility=-0.08, adsTime=0.08, spread=0.04),
      props=dict(magSize=50, reloadTime=2.8, visibleRounds=3),
      desc="50-round drum on a stick neck. Long sustained fire, slow and heavy.")
def smg_mag_drum_50(b):
    D, W = MAG_D, MAG_W
    neck = _vloft(b, 'neck', [(-0.064, W + 0.004, D + 0.006, 0.005), (-0.050, W + 0.0012, D + 0.0016, 0.0042),
                              (-0.040, W, D, 0.0035), (-0.0025, W, D, 0.0035)], mat='secondary', bevel=0.0008,
                  segs=4, interp=2)
    _mag_top(b, neck)
    b.cut(neck, b.box('catch', (0.010, 0.005, 0.006), (0, -D / 2, -0.030)))
    _slots(b, 'neck_ribs', [(0.016, 0.0034, W + 0.0034, (0, y, -0.048), 'Z', 'X') for y in (0.0128, -0.0128)],
           mat='secondary', bevel=0.0005, segs=4)
    cy, cz, R = 0.004, -0.099, 0.056
    n_drum = len(b.objs)
    # drum shell with rolled rims
    b.lathe('shell', [(-0.0215, R - 0.010), (-0.0220, R - 0.004), (-0.0200, R - 0.0005), (-0.0170, R),
                      (0.0170, R), (0.0200, R - 0.0005), (0.0220, R - 0.004), (0.0215, R - 0.010)],
            loc=(0, cy, cz), axis='X', mat='secondary', segs=56)
    shell = b.objs[-1]
    for sx in (-0.0105, 0.0, 0.0105):
        b.cut(shell, b.tube('shell_gr', R + 0.002, R - 0.0009, 0.0022, (sx, cy, cz), axis='X', segs=56))
    for s in (1, -1):
        cov = b.lathe('cover%d' % s, [(-0.003, R - 0.006), (0.0015, R - 0.006), (0.003, R - 0.012),
                                      (0.0035, 0.020), (0.0035, 0.0001)],
                      loc=(s * 0.0215, cy, cz), axis='X', mat='secondary', segs=56,
                      rot=(0, 0 if s > 0 else 180, 0))
        # radial stiffening ribs
        _boxes(b, 'cov_rib%d' % s, [((0.0024, 0.0040, R - 0.036), (s * 0.0255,
                                     cy + math.cos(math.radians(a)) * (R + 0.012) / 2 * 0.95,
                                     cz + math.sin(math.radians(a)) * (R + 0.012) / 2 * 0.95), (a - 90, 0, 0))
                                    for a in range(0, 360, 45)], mat='secondary', bevel=0.0007)
        for a in range(22, 360, 45):
            ra = math.radians(a)
            b.screw('dscr%d_%d' % (s, a), (s * 0.0245, cy + (R - 0.010) * math.cos(ra), cz + (R - 0.010) * math.sin(ra)),
                    axis='X' if s > 0 else '-X', r=0.0021, kind='torx')
    # winding key on the left (folding wing), latch on the right
    b.cyl('hub', 0.014, 0.004, (-0.0270, cy, cz), axis='X', mat='metal', segs=32, bevel=0.0006)
    b.profile('key', _fillet([(cy - 0.019, cz - 0.004), (cy + 0.019, cz - 0.004), (cy + 0.021, cz + 0.000),
                              (cy + 0.019, cz + 0.004), (cy - 0.019, cz + 0.004), (cy - 0.021, cz)], 0.002, 3),
              0.006, loc=(-0.0315, 0, 0), mat='metal', round=0.002, bevel=0.0004)
    b.cyl('latch', 0.009, 0.004, (0.0270, cy, cz), axis='X', mat='metal', segs=24, bevel=0.0006)
    b.loft('latch_tab', [S(cy - 0.003, 0.0045, 0.018, 0.0018, cz + 0.004, x=0.0305),
                         S(cy + 0.003, 0.0045, 0.018, 0.0018, cz + 0.004, x=0.0305)], mat='accent', bevel=0.0004,
           segs=3, interp=0)
    # The drum is modelled with its axis across the gun, then turned 90 degrees about the vertical so its round
    # faces point forward and back (seen edge-on from the side), winding key on the front face.
    from mathutils import Matrix, Vector
    turn = Matrix.Translation(Vector((0, cy, cz))) @ Matrix.Rotation(math.radians(-90), 4, 'Z') @ Matrix.Translation(Vector((0, -cy, -cz)))
    for ob in b.objs[n_drum:]:
        ob.matrix_basis = turn @ ob.matrix_basis
    # neck-to-drum saddle
    _vloft(b, 'collar', [(-0.062, W + 0.016, D + 0.020, 0.008), (-0.052, W + 0.010, D + 0.012, 0.006),
                         (-0.046, W + 0.004, D + 0.006, 0.0045)], mat='secondary', bevel=0.0006, segs=4, interp=1)
    _stack(b, 3)


# ---------------------------------------------------------------------------- polymer grip handguard (4th handguard)
@part(id="smg_hg_poly", name="Strix Polymer Grip Handguard", slot="handguard", fits=["smg"],
      mods=dict(recoil=-0.04, mobility=0.02, spread=0.05),
      desc="160 mm rounded polymer handguard with ribbed grip corners, alloy M-LOK inserts and a moulded hand stop.")
def smg_hg_poly(b):
    L = 0.160
    w, zb, zt = 0.046, -0.027, 0.0265
    h = zt - zb
    rt, rb = 0.008, 0.014
    m = L / 2

    def sec(y, dw=0.0, dh=0.0, drt=0.0, drb=0.0):
        return S(y, w + dw, h + dh, 0.0, zt - (h + dh) / 2, rt=rt + drt, rb=rb + drb)

    body = b.loft('hg', [sec(0.0085, -0.001, -0.001), sec(0.0180), sec(0.1240), sec(0.1370, -0.0025, -0.0025),
                         sec(L - 0.0110, -0.0060, -0.0060)],
                  mat='secondary', segs=5, interp=2)
    collar = b.loft('hg_collar', [S(0.0, w + 0.0010, h + 0.0012, 0.0, zt - h / 2 - 0.0006, rt=rt + 0.0005, rb=rb + 0.0005),
                                  S(0.0095, w + 0.0010, h + 0.0012, 0.0, zt - h / 2 - 0.0006, rt=rt + 0.0005, rb=rb + 0.0005)],
                    bevel=0.0008, segs=5, interp=0)
    nose = b.loft('hg_nose', [sec(L - 0.0120, -0.0046, -0.0046), sec(L - 0.0020, -0.0060, -0.0060),
                              sec(L, -0.0090, -0.0090, 0.001, 0.001)], bevel=0.0007, segs=5, interp=1)
    # alloy M-LOK insert plates on the flats (3, 6 and 9 o'clock)
    pads = [_slots(b, 'pad_%d' % s, [(0.084, 0.018, 0.003, (s * 0.0225, m, 0.0), 'Y', 'X')], bevel=0.0006, segs=8)
            for s in (1, -1)]
    pads.append(_slots(b, 'pad_b', [(0.084, 0.016, 0.003, (0, m, zb + 0.0005), 'Y', 'Z')], bevel=0.0006, segs=8))
    for tg in (body, collar, nose):
        b.cut(tg, b.cyl('bore', 0.0175, L + 0.02, (0, L / 2, 0), segs=32))
    for tg in [body] + pads:
        b.cut(tg, _slots(b, 'mlok', [it for y in (m - 0.020, m + 0.020) for it in
                                     ((0.028, 0.0074, 0.07, (0, y, 0.0), 'Y', 'X'),
                                      (0.028, 0.0074, 0.016, (0, y, zb + 0.003), 'Y', 'Z'))]))
    for i, y in enumerate((m - 0.0375, m + 0.0375)):
        for s in (1, -1):
            b.screw('pad_scr%d_%d' % (s, i), (s * 0.0239, y, 0.0), axis='X' if s > 0 else '-X', r=0.0019, height=0.0008,
                    kind='torx')
        b.screw('pad_scrb_%d' % i, (0, y, zb - 0.0009), axis='-Z', r=0.0019, height=0.0008, kind='torx')
    # ribbed grip texture across the rounded lower corners, vent pockets along the top shoulders
    k45 = math.sqrt(0.5)
    ribs, vents, liner = [], [], []
    for s in (1, -1):
        xb, zbb = w / 2 - rb + rb * k45, zb + rb - rb * k45
        xt, ztt = w / 2 - rt + rt * k45, zt - rt + rt * k45
        for i in range(18):
            ribs.append((0.0150, 0.0030, 0.0036, (s * xb, 0.0200 + i * 0.0060, zbb), 'Z', 'X', (0, 45 * s, 0)))
        for i in range(6):
            vents.append((0.0150, 0.0050, 0.0090, (s * xt, 0.0300 + i * 0.0180, ztt), 'Y', 'X', (0, -45 * s, 0)))
            liner.append((0.0140, 0.0040, 0.0010, (s * (xt - 0.0040 * k45), 0.0300 + i * 0.0180, ztt - 0.0040 * k45), 'Y', 'X',
                          (0, -45 * s, 0)))
    b.cut(body, _slots(b, 'grip_ribs', ribs, segs=4))
    # thumb channel along each flank between the vents and the insert plate
    b.cut(body, _slots(b, 'thumb_ch', [(0.094, 0.0040, 0.0070, (s * w / 2, 0.0670, 0.0134), 'Y', 'X') for s in (1, -1)],
                       segs=8))
    # bright heat-shield liner showing at the bottom of the vents and the thumb channels
    _slots(b, 'liner', liner + [(0.0920, 0.0030, 0.0010, (s * (w / 2 - 0.0032), 0.0670, 0.0134), 'Y', 'X') for s in (1, -1)],
           mat='bare', segs=6)
    b.cut(body, _slots(b, 'vents', vents))
    # collar split + clamp screws, nose screws
    b.cut(collar, b.box('split', (0.0016, 0.012, 0.010), (0, 0.0048, zb - 0.002)))
    for s in (1, -1):
        b.screw('clamp%d' % s, (s * 0.0050, 0.0048, zb - 0.0010), axis='-Z', r=0.0022, kind='hex')
        b.screw('nose%d' % s, (s * (w / 2 - 0.0034), L - 0.0065, 0.0040), axis='X' if s > 0 else '-X', r=0.0018,
                kind='torx')
    # moulded hand stop under the nose
    stop = [(L - 0.0265, zb + 0.0080), (L - 0.0225, zb - 0.0100), (L - 0.0185, zb - 0.0150), (L - 0.0080, zb - 0.0150),
            (L - 0.0040, zb - 0.0090), (L - 0.0040, zb + 0.0080)]
    hs = b.profile('hand_stop', _fillet(stop, [0, 0.004, 0.004, 0.004, 0.003, 0], 4), 0.0170, mat='secondary',
                   round=0.0045, bevel=0.0006)
    b.cut(hs, _slots(b, 'hs_gr', [(0.0120, 0.0016, 0.0030, (0, L - 0.0252 + i * 0.0011, zb - 0.0030 - i * 0.0030), 'X', 'Y')
                                  for i in range(3)], segs=4))
    b.rail('top_rail', L - 0.004, (0, 0.002, zt))
    b.text('m_hg', "STRIX GRP", 0.0030, (w / 2, L - 0.0300, 0.0115), side='right')
    _hg_sockets(b, L, 0.024, zb - 0.001)


# ---------------------------------------------------------------------------- second receiver: tube-gun variant
@part(id="smg_receiver_hornet", name="Strix 9R Hornet Receiver", slot="receiver",
      base=dict(damage=22, fireRate=1150, recoil=0.92, spread=1.9, adsTime=0.18, mobility=1.06, range=26,
                velocity=370, loudness=1.05, modes=["auto", "semi"], caliber="9mm"),
      desc="Lightweight tube receiver with a bridged rail, vented jacket and a light bolt on a polymer grip frame: "
           "a very high rate of fire that is harder to hold on target.")
def smg_receiver_hornet(b):
    TR = 0.0165                                   # tube radius (bore axis = tube axis)
    # ================= upper: steel tube between a front trunnion block and a rear cap, rail on pedestals
    tube = b.tube('tube', TR, TR - 0.0022, 0.216, (0, -0.134, 0), axis='Y', mat='primary', segs=40, bevel=0.0)
    # cooling / lightening holes through the rear half, a smaller upper row, the port and the bolt-handle track
    b.cut(tube, _cyls(b, 'vent', [(0.0038, 0.05, (0, -0.2240 + i * 0.0165, 0.0030)) for i in range(7)], segs=14))
    b.cut(tube, _cyls(b, 'vent2', [(0.0022, 0.05, (0, -0.2158 + i * 0.0165, 0.0112)) for i in range(6)], segs=10))
    b.cut(tube, b.profile('port', _fillet([(-0.0870, -0.0060), (-0.0380, -0.0060), (-0.0380, 0.0095),
                                           (-0.0870, 0.0095)], 0.0028), 0.016, loc=(0.0150, 0, 0), bevel=0))
    b.cut(tube, _slots(b, 'ch_slot', [(0.0800, 0.0056, 0.012, (-0.0160, -0.0700, 0.0045), 'Y', 'X')]))
    # reinforcing bands shrunk onto the tube
    for k, y in enumerate((-0.1030, -0.1960)):
        b.tube('band%d' % k, TR + 0.0011, TR - 0.0002, 0.0070, (0, y, 0), axis='Y', mat='metal', segs=40, bevel=0.0)
    # front trunnion block (handguard seat) and rear cap (stock seat)
    col = b.loft('trunnion', [S(-0.0380, 0.0330, 0.0400, 0.0100, 0.0050, rt=0.0080), S(-0.0340, 0.0362, 0.0425, 0.0060, 0.00525),
                              S(0.0, 0.0362, 0.0425, 0.0060, 0.00525)], bevel=0.0008, segs=4, interp=1)
    b.cut(col, _slots(b, 'col_sl', [(0.0200, 0.0050, 0.006, (s * 0.0181, -0.0170, 0.0165), 'Y', 'X') for s in (1, -1)]))
    for s in (1, -1):
        for y in (-0.0270, -0.0075):
            b.screw('tr_scr%d%d' % (s, int(-y * 1000)), (s * 0.0181, y, -0.0040), axis='X' if s > 0 else '-X',
                    r=0.0026, kind='hex')
    cap = b.loft('rear_cap', [S(-0.2500, 0.0320, 0.0590, 0.0060, -0.0030, rt=0.0120), S(-0.2480, 0.0340, 0.0605, 0.0060, -0.00375, rt=0.0120),
                              S(-0.2400, 0.0340, 0.0605, 0.0060, -0.00375, rt=0.0120),
                              S(-0.2360, 0.0320, 0.0570, 0.0060, -0.0040, rt=0.0120)], mat='metal', bevel=0.0007, segs=4, interp=1)
    b.cut(cap, _slots(b, 'cap_gr', [(0.0300, 0.0016, 0.004, (s * 0.0170, -0.2440, 0.0020), 'Z', 'X') for s in (1, -1)]))
    _cyls(b, 'cap_pin', [(0.0024, 0.0352, (0, -0.2440, -0.0245))], mat='bare', segs=12)
    # rail spine carried on three raked pedestals: daylight between the tube and the rail
    b.loft('spine', [S(-0.2400, 0.0170, 0.0042, 0.0012, 0.0246), S(-0.0340, 0.0170, 0.0042, 0.0012, 0.0246)],
           mat='metal', bevel=0.0004, segs=2, interp=0)
    for k, (y0, y1) in enumerate(((-0.2380, -0.2120), (-0.1720, -0.1400), (-0.0960, -0.0340))):
        b.profile('ped%d' % k, _fillet([(y0 - 0.0060, 0.0128), (y1 + 0.0060, 0.0128), (y1, 0.0240), (y0, 0.0240)],
                                       [0.0, 0.0, 0.002, 0.002], 2), 0.0205, round=0.0030, bevel=0.0005)
        ym = (y0 + y1) / 2
        _cyls(b, 'ped_pin%d' % k, [(0.0019, 0.0217, (0, ym, 0.0186))], mat='bare', segs=12)
    b.rail('top_rail', 0.245, (0, -0.2475, 0.0265))
    # brass deflector tab behind the port
    b.loft('deflector', [S(-0.1010, 0.0020, 0.0120, 0.0008, 0.0030, x=0.0158), S(-0.0945, 0.0052, 0.0150, 0.0018, 0.0030, x=0.0172),
                         S(-0.0895, 0.0052, 0.0150, 0.0018, 0.0030, x=0.0172)], bevel=0.0005, segs=3, interp=1)

    # ================= inside the tube: light bolt (animated, handle on the left) and the recoil spring
    BN = 'anim_bolt'
    bolt = b.cyl('bolt', 0.0139, 0.112, (0, -0.094, 0), axis='Y', mat='bare', segs=28, bevel=0.0006, node=BN)
    b.cut(bolt, _slots(b, 'bolt_fl', [(0.0340, 0.0040, 0.004, (0.0139, -0.0650, -0.0020), 'Y', 'X'),
                                      (0.0340, 0.0040, 0.004, (0.0139, -0.0650, 0.0060), 'Y', 'X')]))
    b.box('extractor', (0.0018, 0.012, 0.003), (0.0128, -0.0445, 0.0020), mat='metal', bevel=0.0004, node=BN)
    b.cyl('ch_stem', 0.0026, 0.0130, (-0.0185, -0.0500, 0.0045), axis='X', mat='metal', segs=14, node=BN)
    b.lathe('ch_knob', [(0.0, 0.0030), (0.0010, 0.0052), (0.0030, 0.0058), (0.0040, 0.0050), (0.0050, 0.0058), (0.0060, 0.0050),
                        (0.0070, 0.0058), (0.0085, 0.0052), (0.0095, 0.0036), (0.0098, 0.0001)],
            loc=(-0.0240, -0.0500, 0.0045), axis='X', rot=(0, 0, 180), mat='metal', segs=20, node=BN)
    spring = [(-0.2400, 0.0040)]
    y = -0.2360
    while y < -0.1520:
        spring += [(y, 0.0078), (y + 0.0011, 0.0096), (y + 0.0022, 0.0078)]
        y += 0.0058
    spring += [(-0.1500, 0.0040)]
    b.lathe('spring', spring, mat='bare', segs=12)

    # ================= polymer grip frame: skeleton tail, straight magwell with a front hook, strap guard
    lo_pts = [(-0.010, -0.0060), (-0.243, -0.0060), (-0.243, -0.028), (-0.236, -0.034), (-0.084, -0.034),
              (-0.084, -0.042), (-0.030, -0.042), (-0.018, -0.027), (-0.010, -0.019)]
    lo = b.profile('lower', _fillet(lo_pts, [0, 0, 0.003, 0.004, 0, 0, 0, 0.006, 0.003]), 0.032, mat='secondary',
                   round=0.0035, bevel=0.0008)
    _prof_cut(b, lo, [(-0.2300, -0.0290), (-0.2030, -0.0290), (-0.2090, -0.0195), (-0.2300, -0.0195)], 0.05, r=0.0025)
    for sx in (1, -1):
        b.cut(lo, b.profile('lo_panel', _fillet([(-0.1960, -0.0305), (-0.1560, -0.0305), (-0.1560, -0.0150),
                                                 (-0.1960, -0.0150)], 0.002, 3), 0.002, loc=(sx * 0.0160, 0, 0), bevel=0))
    b.cut(lo, _slots(b, 'lo_gr', [(0.0500, 0.0022, 0.003, (s * 0.0160, -0.0570, -0.0110), 'Y', 'X') for s in (1, -1)]))
    mw = _vloft(b, 'magwell', [(-0.0625, 0.0340, 0.0540, 0.0030), (-0.0580, 0.0340, 0.0540, 0.0030),
                               (-0.0560, 0.0314, 0.0506, 0.0026), (-0.0170, 0.0314, 0.0506, 0.0026)],
                loc=(0, -0.056, 0), mat='secondary', bevel=0.0008, segs=3, interp=1)
    for tg in (mw, lo):
        b.cut(tg, b.box('mw_cav', (0.0245, 0.0375, 0.058), (0, -0.056, -0.035)))
    b.cut(mw, _vloft(b, 'mw_flare', [(-0.0660, 0.0300, 0.0450, 0.004), (-0.0575, 0.0245, 0.0375, 0.002),
                                     (-0.0520, 0.0245, 0.0375, 0.002)], loc=(0, -0.056, 0), segs=3, interp=1))
    # vertical flutes on the magwell flanks, hooked hand stop on its front
    b.cut(mw, _boxes(b, 'mw_flute', [((0.003, 0.0032, 0.0190), (s * 0.0157, -0.0695 + i * 0.0090, -0.0435))
                                     for s in (1, -1) for i in range(4)]))
    b.profile('hook', _fillet([(-0.0320, -0.0400), (-0.0225, -0.0470), (-0.0135, -0.0600), (-0.0150, -0.0660),
                               (-0.0320, -0.0625)], [0.0, 0.006, 0.003, 0.003, 0.0], 4), 0.0250, mat='secondary',
              round=0.0050, bevel=0.0006)
    # steel strap trigger guard, squared
    guard = b.profile('guard', _fillet([(-0.0800, -0.0400), (-0.0800, -0.0670), (-0.1460, -0.0670), (-0.1500, -0.0630),
                                        (-0.1500, -0.0330), (-0.0800, -0.0330)], [0, 0.004, 0.003, 0.003, 0, 0]), 0.0120,
                      mat='metal', round=0.0022, bevel=0.0005)
    _prof_cut(b, guard, [(-0.0850, -0.0200), (-0.0850, -0.0630), (-0.1455, -0.0630), (-0.1455, -0.0200)], 0.03, r=0.0022)
    # straight trigger blade, paddle magazine release hanging behind the magwell
    b.profile('trigger', _fillet([(-0.1085, -0.0335), (-0.1160, -0.0335), (-0.1182, -0.0560), (-0.1140, -0.0580),
                                  (-0.1120, -0.0450)], 0.0010, 2), 0.0058, mat='metal', round=0.0010, bevel=0.0004)
    b.profile('mag_paddle', _fillet([(-0.0835, -0.0400), (-0.0875, -0.0400), (-0.0935, -0.0590), (-0.0905, -0.0612),
                                     (-0.0850, -0.0560)], 0.0012, 2), 0.0160, mat='metal', bevel=0.0005)
    _cyls(b, 'paddle_pin', [(0.0016, 0.0190, (0, -0.0858, -0.0440))], mat='bare', segs=10)
    # push-through cross-bolt safety above the grip, takedown pins
    for s in (1, -1):
        b.tube('sf_fence%d' % s, 0.0060, 0.0044, 0.0022, (s * 0.0166, -0.1420, -0.0180), axis='X', mat='secondary', segs=14, bevel=0.0003)
        b.cyl('sf_btn%d' % s, 0.0040, 0.0040 if s > 0 else 0.0016, (s * 0.0170, -0.1420, -0.0180), axis='X',
              mat='accent' if s < 0 else 'metal', segs=18, bevel=0.0005)
    for (y, z, r) in ((-0.0170, -0.0165, 0.0026), (-0.2365, -0.0130, 0.0026), (-0.1100, -0.0240, 0.0018),
                      (-0.1280, -0.0240, 0.0018)):
        _cyls(b, 'boss', [(r + 0.0020, 0.0010, (s * 0.0160, y, z)) for s in (1, -1)], mat='secondary', segs=18)
        _cyls(b, 'pin', [(r, 0.0340, (0, y, z))], mat='bare', segs=14, bevel=0.0003)
    # bolt catch (left)
    b.profile('bolt_catch', _fillet([(-0.0880, -0.0270), (-0.1010, -0.0270), (-0.1010, -0.0150), (-0.0880, -0.0190)],
                                    0.0018, 2), 0.0026, loc=(-0.0170, 0, 0), mat='metal', bevel=0.0005)
    # markings
    b.text('m_model', "STRIX 9R", 0.0040, (0.0151, -0.1760, -0.0205), side='right')
    b.text('m_name', "HORNET", 0.0024, (0.0151, -0.1760, -0.0272), side='right')
    b.text('m_cal', "9x19", 0.0030, (0.0158, -0.0560, -0.0280), side='right')
    b.text('m_serial', "SR2291", 0.0028, (-0.0151, -0.1760, -0.0272), side='left')
    b.text('m_safe', "S", 0.0026, (0.0161, -0.1420, -0.0275), side='right')
    # raised rails along the frame: thumb shelf over the trigger and a rib tying the magwell to the trunnion
    for s in (1, -1):
        b.loft('shelf%d' % s, [S(-0.1560, 0.0022, 0.0030, 0.0010, -0.0100, x=s * 0.0162), S(-0.0900, 0.0022, 0.0030, 0.0010, -0.0100, x=s * 0.0162)],
               mat='secondary', bevel=0.0003, segs=2, interp=0)

    # ---- sockets & fx
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['smg'], default='smg_barrel_std')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['smg'], default='smg_hg_mlok')
    b.socket('stock', (0, -0.250, 0.0), slot='stock', tags=['smg'], default='smg_stock_fold')
    b.socket('grip', (0, -0.150, -0.034), slot='grip', tags=['ar_grip'], default='grip_std')
    b.socket('magazine', (0, -0.056, -0.026), slot='magazine', tags=['smg'], default='smg_mag_32')
    b.socket('optic', (0, -0.140, 0.036), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('eject', (0.019, -0.062, 0.004))
    b.fx('sight', (0, -0.170, 0.050))
