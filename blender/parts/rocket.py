"""Rocket launcher platform (group `rocket`): the Kestrel RL-84 "Longbow", a reloadable 84 mm shoulder-fired launcher
(fictional).

Layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    tube      110 mm outer diameter (R = 0.055), bore radius RI = 0.0455, y [-0.380, 0]
    housing   trigger group under the tube, y [-0.190, -0.030], integral raked grip at y ~ -0.150
    pad       shoulder rest under the rear, y [-0.350, -0.245]
    rail      on a riser to the top-left: x = -0.032, top surface z = 0.074, y [-0.215, -0.065]
    fcu       fire-control / battery box on the right side, y [-0.290, -0.170]
    barrel    socket (0, 0, 0): the front tube section
    stock     socket (0, -0.380, 0): venturi / blast cone
    magazine  socket (0, 0, 0) rot (90, 0, 0): the loaded rocket. Rockets are modelled to the magazine convention
              (origin on the axis, body extending -Z = nose down); the socket turns -Z onto +Y so the rocket lies in the
              front tube nose-first. Its tail (motor, fins) reaches 0.125 m back into the hollow receiver.
    handguard socket (0, 0.040, 0): clamp-on forward grip module around the front tube (front tubes are plain
              R = 0.055 for y [0.035, 0.105]).
"""
import math
import bmesh
from mathutils import Vector, Matrix
import lib
from lib import part

R = 0.055          # tube outer radius
RI = 0.0455        # bore radius
RL = 0.380         # receiver length
RAIL_X = -0.032
RAIL_TOP = 0.074
GRIP_RAKE = 15.0
GRIP_LOC = (0, -0.142, -0.080)
HG_Y = 0.040       # handguard socket


# ---------------------------------------------------------------------------- local helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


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


def _radial(b, name, r, height, rad, y, angles, mat='metal', segs=6, bevel=0.0, node=None, axis='Y'):
    """Bolt heads standing radially on a tube around the bore. `rad` = radius of the head's base, angles in
    degrees from +Z toward +X. axis 'Z' puts the bore along Z (rockets)."""
    bm = bmesh.new()
    for a in angles:
        vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r,
                                   depth=height)['verts']
        M = Matrix.Translation((0, y, 0)) @ Matrix.Rotation(math.radians(a), 4, 'Y') @ \
            Matrix.Translation((0, 0, rad + height / 2))
        if axis == 'Z':
            M = Matrix.Rotation(math.radians(90), 4, 'X') @ M
        bmesh.ops.transform(bm, matrix=M, verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _revolve(b, name, poly, mat='metal', segs=48, bevel=0.0, node=None, axis='Y', loc=(0, 0, 0)):
    """Hollow solid of revolution about the bore: `poly` is a CLOSED outline [(along, radius), ...]."""
    segs = lib._round_segs(segs, max(p[1] for p in poly), node)
    bm = bmesh.new()
    rings = [[bm.verts.new((rad * math.cos(2 * math.pi * i / segs), rad * math.sin(2 * math.pi * i / segs), z))
              for i in range(segs)] for (z, rad) in poly]
    n = len(rings)
    for k in range(n):
        a, c = rings[k], rings[(k + 1) % n]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], c[j], c[i]))
    # chamfers are modelled in the outline; a bevel modifier on 56-segment rings costs thousands of triangles
    return b._add(name, bm, loc, (0, 0, 0), mat, 0.0, node, pre=lib._AXIS[axis])


def _band(b, name, y0, y1, r, mat='metal', ch=0.0012, r_in=None, **kw):
    """Strap / ring around the tube with chamfered shoulders."""
    ri = (R - 0.001) if r_in is None else r_in
    return _revolve(b, name, [(y0, ri), (y0, r - ch), (y0 + ch, r), (y1 - ch, r), (y1, r - ch), (y1, ri)], mat=mat, **kw)


def _torus(b, name, y, rmaj, rmin, mat='rubber', segs=48, n=10, node=None, axis='Y'):
    poly = [(y + rmin * math.cos(2 * math.pi * k / n), rmaj + rmin * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return _revolve(b, name, poly, mat=mat, segs=segs, node=node, axis=axis)


def _arc_pipe(b, name, rmaj, r, a0, a1, y, mat='rubber', steps=14, segs=8, node=None):
    """Pipe following the tube's circumference at station y, from angle a0 to a1 (degrees, 0 = +X, 90 = +Z)."""
    bm = bmesh.new()
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        rd = Vector((math.cos(a), 0, math.sin(a)))
        c = rd * rmaj + Vector((0, y, 0))
        ring = [bm.verts.new(c + rd * (r * math.cos(2 * math.pi * k / segs)) + Vector((0, r * math.sin(2 * math.pi * k / segs), 0)))
                for k in range(segs)]
        if prev:
            for k in range(segs):
                j = (k + 1) % segs
                bm.faces.new((prev[k], prev[j], ring[j], ring[k]))
        else:
            bm.faces.new(ring)
        prev = ring
    bm.faces.new(list(reversed(prev)))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)


def _tube_cut(b, target, r=R - 0.002):
    """Remove whatever of `target` lies inside the tube wall, so add-ons sit on the tube without poking into the bore."""
    return b.cut(target, b.cyl('tc', r, 1.2, (0, 0, 0), axis='Y', segs=48, bevel=0))


def _collar(b, name, y0, y1, mat='metal', r=0.0605, bolts=8, off=0.0):
    _band(b, name, y0, y1, r, mat=mat, ch=0.0020, bevel=0.0004)
    if bolts:
        _radial(b, name + '_b', 0.0032, 0.0022, r - 0.0003, (y0 + y1) / 2,
                [off + 360.0 * k / bolts for k in range(bolts)], mat='bare', segs=6, bevel=0.0)


# ---------------------------------------------------------------------------- receiver
@part(id="rocket_receiver", name="Kestrel RL-84 Longbow Receiver", slot="receiver",
      base={"class": "launcher", "projectile": "rocket", "blast": 7, "gravity": 0.05, "damage": 320, "fireRate": 40,
            "recoil": 2.2, "spread": 0.8, "adsTime": 0.55, "mobility": 0.7, "range": 300, "velocity": 115,
            "loudness": 1.5, "modes": ["semi"], "caliber": "84 MM"},
      props=dict(platform="ROCKET", boltTravel=0.015),
      desc="Centre section of a reloadable 84 mm shoulder launcher: firing grip and trigger group under the tube, "
           "shoulder rest behind it, an offset sight rail and a side-mounted fire-control box.")
def rocket_receiver(b):
    # ================= tube and couplings
    b.tube('tube', R, RI, RL, (0, -RL / 2, 0), mat='primary', segs=56, bevel=0.0008)
    _collar(b, 'col_f', -0.030, 0.0, off=22.5)
    _collar(b, 'col_r', -RL, -RL + 0.030, off=22.5)
    _band(b, 'col_f_step', -0.040, -0.029, 0.0575, mat='primary', bevel=0.0003)
    _band(b, 'col_r_step', -RL + 0.029, -RL + 0.040, 0.0575, mat='primary', bevel=0.0003)
    # clamp straps: trigger housing (2), shoulder rest (2)
    for i, y in enumerate((-0.058, -0.168, -0.262, -0.338)):
        _band(b, 'strap%d' % i, y - 0.008, y + 0.008, 0.0568, mat='metal', ch=0.0008, bevel=0.0003)
    # strap tension bolts (left side, low)
    _cyls(b, 'strap_bolts', [(0.0030, 0.012, (-0.0500, y, -0.0300), (0, 0, 0)) for y in (-0.058, -0.168, -0.262, -0.338)],
          axis='Z', mat='bare', segs=6, bevel=0.0)
    _boxes(b, 'strap_lugs', [((0.010, 0.016, 0.014), (-0.0520, y, -0.0300), (0, 33, 0)) for y in (-0.058, -0.168, -0.262, -0.338)],
           mat='metal', bevel=0.0010)
    # painted warning band at the rear
    _band(b, 'warn_band', -0.318, -0.306, R + 0.0004, mat='accent', ch=0.0002, r_in=R - 0.0005)

    # ================= sight rail on a riser, top-left
    ris = b.loft('riser', [S(-0.2190, 0.0200, 0.040, 0.003, 0.0430, x=RAIL_X), S(-0.2090, 0.0280, 0.045, 0.004, 0.0425, x=RAIL_X),
                           S(-0.0710, 0.0280, 0.045, 0.004, 0.0425, x=RAIL_X), S(-0.0610, 0.0200, 0.040, 0.003, 0.0430, x=RAIL_X)],
                 bevel=0.0008, segs=4, interp=1)
    _tube_cut(b, ris)
    for y in (-0.176, -0.140, -0.104):
        b.cut(ris, b.stadium('ris_slot', 0.022, 0.0075, 0.080, (RAIL_X, y, 0.0500), long='Y', deep='X'))
    b.rail('top_rail', 0.150, (RAIL_X, -0.2150, RAIL_TOP - 0.0095))
    _cyls(b, 'ris_scr', [(0.0026, 0.0018, (RAIL_X - 0.0148, y, 0.0440)) for y in (-0.200, -0.080)], mat='bare', segs=6)
    # riser foot plates on the tube
    # low gusset feet either end of the riser, welded to the tube
    for y in (-0.2240, -0.0560):
        ft = b.loft('ris_foot', [S(y - 0.008, 0.0300, 0.030, 0.004, 0.0360, x=RAIL_X), S(y + 0.008, 0.0300, 0.030, 0.004, 0.0360, x=RAIL_X)],
                    mat='primary', bevel=0.0008, segs=3, interp=0)
        _tube_cut(b, ft, R - 0.001)

    # ================= trigger housing under the tube
    H = dict(r=0.006)
    hs = b.loft('housing', [S(-0.1920, 0.0300, 0.030, z=-0.0600, **H), S(-0.1800, 0.0400, 0.046, z=-0.0650, **H),
                            S(-0.1300, 0.0420, 0.048, z=-0.0660, **H), S(-0.0600, 0.0400, 0.046, z=-0.0650, **H),
                            S(-0.0420, 0.0360, 0.040, z=-0.0620, **H), S(-0.0280, 0.0280, 0.026, z=-0.0570, **H)],
                bevel=0.0008, segs=5, interp=2)
    _tube_cut(b, hs)
    # recessed side panels
    for s in (1, -1):
        b.cut(hs, b.profile('h_panel', _fillet([(-0.1700, -0.0810), (-0.0960, -0.0810), (-0.0960, -0.0600),
                                                 (-0.1700, -0.0600)], 0.003, 3), 0.004, loc=(s * 0.0215, 0, 0), bevel=0))
    # arming slider slot (right) + slider = anim_bolt
    b.cut(hs, b.stadium('arm_slot', 0.036, 0.0080, 0.006, (0.0205, -0.0700, -0.0680), long='Y', deep='X'))
    b.box('arm_slot_floor', (0.002, 0.034, 0.0070), (0.0178, -0.0700, -0.0680), mat='metal', bevel=0)
    knob = b.loft('arm_knob', [S(-0.0680, 0.0085, 0.0100, 0.0015, -0.0680, x=0.0222), S(-0.0640, 0.0100, 0.0125, 0.002, -0.0680, x=0.0228),
                               S(-0.0590, 0.0100, 0.0125, 0.002, -0.0680, x=0.0228), S(-0.0560, 0.0085, 0.0100, 0.0015, -0.0680, x=0.0222)],
                  mat='metal', bevel=0.0, node='anim_bolt', segs=3, interp=1)
    b.cut(knob, _boxes(b, 'arm_serr', [((0.003, 0.0010, 0.014), (0.0278, -0.0655 + i * 0.0022, -0.0680)) for i in range(4)]))
    b.box('arm_stem', (0.0050, 0.0050, 0.0050), (0.0195, -0.0620, -0.0680), mat='bare', bevel=0.0005, node='anim_bolt')
    b.cyl('arm_dot', 0.0016, 0.0008, (0.0206, -0.0500, -0.0680), axis='X', mat='accent', segs=10, bevel=0)
    b.text('m_arm', "ARM", 0.0030, (0.0204, -0.0590, -0.0600), side='right')
    b.text('m_safe', "SAFE", 0.0030, (0.0204, -0.0810, -0.0600), side='right')
    # housing pins and screws
    for (y, z) in ((-0.1780, -0.0560), (-0.0900, -0.0560), (-0.1100, -0.0850)):
        _cyls(b, 'h_pin', [(0.0026, 0.0440, (0, y, z))], mat='bare', segs=12, bevel=0.0)
    for s in (1, -1):
        b.screw('h_scr_a%d' % s, (s * 0.0196, -0.1630, -0.0705), axis='X' if s > 0 else '-X', r=0.0024, kind='torx')
        b.screw('h_scr_b%d' % s, (s * 0.0196, -0.1030, -0.0705), axis='X' if s > 0 else '-X', r=0.0024, kind='torx')
    b.text('m_cal', "84 MM", 0.0042, (0.0197, -0.1330, -0.0705), side='right')
    b.text('m_sn', "SN 00417", 0.0034, (-0.0197, -0.1330, -0.0705), side='left')

    # ================= integral firing grip (furniture), raked back
    grot = (-(90.0 + GRIP_RAKE), 0, 0)
    gk = [(-0.004, 0.0300, 0.0460, 0.008), (0.012, 0.0300, 0.0440, 0.010), (0.035, 0.0320, 0.0440, 0.012),
          (0.062, 0.0350, 0.0480, 0.014), (0.090, 0.0340, 0.0470, 0.014), (0.104, 0.0350, 0.0490, 0.012),
          (0.110, 0.0330, 0.0470, 0.008)]
    grip = b.loft('grip', [S(t, w, h, r) for (t, w, h, r) in gk], loc=GRIP_LOC, rot=grot, mat='secondary', segs=5, interp=2)
    gd = Vector((0, -math.sin(math.radians(GRIP_RAKE)), -math.cos(math.radians(GRIP_RAKE))))     # down the grip
    gf = Vector((0, math.cos(math.radians(GRIP_RAKE)), -math.sin(math.radians(GRIP_RAKE))))      # forward
    g0 = Vector(GRIP_LOC)
    # front-strap finger grooves and backstrap ribs
    b.cut(grip, _cyls(b, 'g_groove', [(0.0070, 0.050, tuple(g0 + gd * t + gf * 0.0285)) for t in (0.034, 0.058, 0.082)],
                      axis='X', segs=12))
    _boxes(b, 'g_ribs', [((0.0200, 0.0022, 0.0030), tuple(g0 + gd * (0.030 + i * 0.0075) - gf * 0.0228), (-GRIP_RAKE, 0, 0))
                         for i in range(9)], mat='rubber', bevel=0.0)
    b.cyl('g_cap', 0.0090, 0.0020, tuple(g0 + gd * 0.1105), axis='Z', mat='metal', segs=16, bevel=0.0006,
          rot=(-GRIP_RAKE, 0, 0))
    b.cyl('g_pin', 0.0020, 0.0356, tuple(g0 + gd * 0.094 - gf * 0.008), axis='X', mat='bare', segs=10, bevel=0)

    # oversized (gloved) trigger guard and trigger
    tg_out = [(-0.0440, -0.0800), (-0.0420, -0.1120), (-0.0580, -0.1340), (-0.1130, -0.1340), (-0.1330, -0.1220),
              (-0.1330, -0.0800)]
    guard = b.profile('guard', _fillet(tg_out, [0, 0.006, 0.010, 0.006, 0.002, 0]), 0.0130, round=0.0030, bevel=0.0007)
    b.cut(guard, b.profile('guard_in', _fillet([(-0.0520, -0.0700), (-0.0500, -0.1100), (-0.0620, -0.1270),
                                                (-0.1100, -0.1270), (-0.1400, -0.1100), (-0.1400, -0.0700)],
                                               0.006), 0.03, bevel=0))
    trig = [(-0.0880, -0.0850), (-0.1000, -0.0850), (-0.1030, -0.1000), (-0.1010, -0.1120), (-0.0950, -0.1200),
            (-0.0905, -0.1210), (-0.0935, -0.1130), (-0.0945, -0.1010), (-0.0915, -0.0900)]
    b.profile('trigger', _fillet(trig, 0.0015, 2), 0.0075, mat='metal', round=0.0012, bevel=0.0004)

    # ================= shoulder rest under the rear
    br = b.loft('pad_bracket', [S(-0.3500, 0.0340, 0.036, 0.004, -0.0620), S(-0.3400, 0.0440, 0.040, 0.005, -0.0640),
                                S(-0.2560, 0.0440, 0.040, 0.005, -0.0640), S(-0.2440, 0.0340, 0.036, 0.004, -0.0620)],
                bevel=0.0008, segs=4, interp=1)
    _tube_cut(b, br)
    for s in (1, -1):
        b.cut(br, b.stadium('br_slot', 0.050, 0.0090, 0.006, (s * 0.0220, -0.2980, -0.0660), long='Y', deep='X'))
    pad_top = [(-0.3560, -0.0800), (-0.2400, -0.0800), (-0.2360, -0.0930)]
    pad_bot = []
    for i in range(13):
        t = i / 12
        pad_bot.append((-0.2400 - 0.1150 * t, -0.1100 + 0.0150 * math.sin(math.pi * t)))
    pad = b.profile('pad', _fillet(pad_top, [0.004, 0.004, 0.006], 3) + pad_bot + [(-0.3600, -0.0930)], 0.0660,
                    mat='rubber', round=0.0140, bevel=0.0)
    _boxes(b, 'pad_ribs', [((0.0670, 0.0030, 0.0100), (0, -0.2600 - i * 0.0125, -0.0880)) for i in range(7)], mat='rubber',
           bevel=0.0)
    for s in (1, -1):
        _cyls(b, 'pad_scr', [(0.0028, 0.0018, (s * 0.0228, y, -0.0730)) for y in (-0.3300, -0.2660)], mat='bare', segs=6)

    # ================= fire-control / battery box (right)
    F = dict(r=0.006)
    fc = b.loft('fcu', [S(-0.2920, 0.0300, 0.044, z=0.0140, x=0.0660, **F), S(-0.2840, 0.0380, 0.054, z=0.0140, x=0.0680, **F),
                        S(-0.1780, 0.0380, 0.054, z=0.0140, x=0.0680, **F), S(-0.1700, 0.0300, 0.044, z=0.0140, x=0.0660, **F)],
                bevel=0.0008, segs=4, interp=1)
    _tube_cut(b, fc)
    b.cut(fc, b.profile('fc_panel', _fillet([(-0.2780, -0.0060), (-0.2100, -0.0060), (-0.2100, 0.0340), (-0.2780, 0.0340)],
                                            0.004, 3), 0.003, loc=(0.0870, 0, 0), bevel=0))
    b.text('m_fcu', "FCU-7", 0.0050, (0.0857, -0.2440, 0.0245), side='right')
    b.box('fc_led_bezel', (0.0014, 0.0220, 0.0060), (0.0858, -0.2440, 0.0120), mat='metal', bevel=0.0005)
    b.box('fc_led', (0.0010, 0.0180, 0.0030), (0.0864, -0.2440, 0.0120), mat='emit', bevel=0)
    _cyls(b, 'fc_btn', [(0.0036, 0.0030, (0.0862, y, 0.0000)) for y in (-0.2640, -0.2440, -0.2240)], mat='rubber', segs=10,
          bevel=0.0)
    _cyls(b, 'fc_scr', [(0.0022, 0.0016, (0.0872, y, z)) for (y, z) in ((-0.2800, -0.0080), (-0.2800, 0.0360),
                                                                        (-0.1830, -0.0080), (-0.1830, 0.0360))],
          mat='bare', segs=6)
    # battery cap on the box's forward right corner
    cap = b.cyl('batt_cap', 0.0125, 0.0060, (0.0885, -0.1940, 0.0140), axis='X', mat='metal', segs=20, bevel=0.0010)
    b.cut(cap, b.box('batt_slot', (0.004, 0.018, 0.0026), (0.0915, -0.1940, 0.0140), bevel=0))
    _cyls(b, 'batt_knurl', [(0.0012, 0.0050, (0.0885, -0.1940 + 0.0125 * math.cos(math.radians(a)),
                                              0.0140 + 0.0125 * math.sin(math.radians(a)))) for a in range(0, 360, 30)],
          mat='metal', segs=6)
    b.text('m_batt', "BATT", 0.0026, (0.0872, -0.1940, 0.0310), side='right')
    # top antenna stub / range-finder window on the box front
    b.cyl('fc_lens_rim', 0.0100, 0.0050, (0.0700, -0.1685, 0.0180), axis='Y', mat='metal', segs=20, bevel=0.0008)
    b.cyl('fc_lens', 0.0078, 0.0010, (0.0700, -0.1658, 0.0180), axis='Y', mat='lens', segs=20, bevel=0)
    # cable from the box down to the trigger housing
    _arc_pipe(b, 'cable', 0.0585, 0.0034, -10, -64, -0.1820)
    b.cyl('cable_gland', 0.0050, 0.0080, (0.0574, -0.1820, -0.0100), axis='Z', mat='metal', segs=10, bevel=0.0005)
    b.box('cable_plug', (0.0090, 0.0100, 0.0090), (0.0240, -0.1820, -0.0560), mat='metal', bevel=0.0012)

    # ================= sling points (left) and markings on the tube
    for y in (-0.0200, -0.3620):
        b.box('sling_base', (0.0060, 0.0200, 0.0120), (-0.0620, y, 0.0), mat='metal', bevel=0.0012)
        b.tube('sling_ring', 0.0105, 0.0078, 0.0036, (-0.0700, y, 0.0), axis='Y', mat='metal', segs=14, bevel=0.0)
    b.text('m_model', "KESTREL RL-84", 0.0072, (R + 0.0001, -0.1130, 0.0040), side='right')
    b.text('m_warn', "DANGER BACKBLAST", 0.0040, (-R - 0.0001, -0.2150, -0.0040), side='left')
    b.text('m_left', "LONGBOW", 0.0064, (-R - 0.0001, -0.1130, -0.0050), side='left')

    # ================= sockets and markers
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['rocket'], default='rocket_tube_short')
    b.socket('stock', (0, -RL, 0), slot='stock', tags=['rocket'], default='rocket_venturi_steel')
    b.socket('magazine', (0, 0, 0), slot='magazine', rot=(90, 0, 0), tags=['rocket'], default='rocket_heat')
    b.socket('handguard', (0, HG_Y, 0), slot='handguard', tags=['rocket'], default='rocket_grip_vertical')
    b.socket('optic', (RAIL_X, -0.1400, RAIL_TOP), slot='optic', tags=['pic'], default='opt_reflex')
    b.fx('sight', (RAIL_X, -0.1400, RAIL_TOP))
    b.fx('eject', (0.0880, -0.2300, 0.0140))
    b.fx('hand_r', tuple(g0 + gd * 0.055), rot=(-GRIP_RAKE, 0, 0))


# ---------------------------------------------------------------------------- front tubes (slot barrel)
def _tube_base(b, L):
    b.tube('tube', R, RI, L, (0, L / 2, 0), mat='primary', segs=56, bevel=0.0008)
    # bayonet coupling: locking ring with lugs
    _band(b, 'lock_ring', 0.0005, 0.0300, 0.0595, mat='metal', ch=0.0018, bevel=0.0004)
    _boxes(b, 'lock_lugs', [((0.0140, 0.0200, 0.0050), (0.0605 * math.sin(math.radians(a)), 0.0160, 0.0605 * math.cos(math.radians(a))),
                             (0, a, 0)) for a in range(0, 360, 60)], mat='metal', bevel=0.0012)
    _band(b, 'lock_step', 0.0290, 0.0350, 0.0570, mat='primary', bevel=0.0003)


@part(id="rocket_tube_short", name="Short Tube, Blast Shield", slot="barrel", fits=["rocket"],
      mods={"adsTime": -0.08, "mobility": 0.05, "velocity": -0.06, "range": -0.12, "spread": 0.12},
      desc="Stubby 220 mm front tube with a perforated blast-shield ring; quick to swing, but the rocket leaves slower "
           "and less settled.")
def rocket_tube_short(b):
    L = 0.220
    _tube_base(b, L)
    # blast shield: dished, perforated ring with a rolled rim
    sh = _revolve(b, 'shield', [(0.1400, R - 0.001), (0.1400, 0.0600), (0.1480, 0.0640), (0.1560, 0.0860), (0.1570, 0.0900),
                                (0.1620, 0.0915), (0.1660, 0.0900), (0.1650, 0.0850), (0.1600, 0.0840), (0.1560, 0.0640),
                                (0.1700, 0.0600), (0.1700, R - 0.001)], mat='primary', segs=56, bevel=0.0004)
    b.cut(sh, _cyls(b, 'sh_holes', [(0.0062, 0.05, (0.0745 * math.sin(math.radians(a)), 0.1560, 0.0745 * math.cos(math.radians(a))))
                                    for a in range(15, 360, 30)], axis='Y', segs=12))
    _band(b, 'sh_hub_f', 0.1690, 0.1780, 0.0585, mat='metal', bevel=0.0003)
    _radial(b, 'sh_bolts', 0.0028, 0.0020, 0.0584, 0.1735, range(0, 360, 45), mat='bare', bevel=0.0003)
    # muzzle reinforce with a rubber bumper
    _revolve(b, 'mz_ring', [(0.1960, R - 0.001), (0.1960, 0.0575), (0.2000, 0.0600), (0.2140, 0.0600), (0.2140, R - 0.001)],
             mat='metal', bevel=0.0005)
    _revolve(b, 'mz_bumper', [(0.2135, RI + 0.0015), (0.2135, 0.0605), (0.2200, 0.0590), (0.2215, 0.0560), (0.2200, RI + 0.0015)],
             mat='rubber', bevel=0.0)
    _band(b, 'stripe', 0.1160, 0.1260, R + 0.0004, mat='accent', ch=0.0002, r_in=R - 0.0005)
    b.text('m_t', "FRONT >>", 0.0044, (R + 0.0001, 0.0760, 0.0), side='right')
    b.fx('muzzle', (0, L, 0))


@part(id="rocket_tube_long", name="Long Tube, Carry Handle", slot="barrel", fits=["rocket"],
      mods={"velocity": 0.08, "range": 0.15, "spread": -0.15, "adsTime": 0.10, "mobility": -0.05},
      desc="340 mm front tube with a flared muzzle and a top carry handle; steadier launch and more reach for extra "
           "bulk on the shoulder.")
def rocket_tube_long(b):
    L = 0.340
    _tube_base(b, L - 0.045)
    # flared muzzle bell
    _revolve(b, 'bell', [(0.2800, R - 0.001), (0.2800, 0.0580), (0.2900, 0.0585), (0.3100, 0.0620), (0.3280, 0.0700),
                         (0.3360, 0.0730), (0.3400, 0.0720), (0.3400, 0.0670), (0.3300, 0.0630), (0.3100, 0.0530),
                         (0.2940, RI), (0.2800, RI)], mat='primary', segs=56, bevel=0.0004)
    _torus(b, 'bell_bead', 0.3370, 0.0725, 0.0030, mat='metal', segs=56)
    _band(b, 'bell_band', 0.2760, 0.2880, 0.0600, mat='metal', bevel=0.0004)
    _radial(b, 'bell_bolts', 0.0028, 0.0020, 0.0598, 0.2820, range(0, 360, 45), mat='bare', bevel=0.0003)
    # carry handle on two clamp bands
    for i, y in enumerate((0.1380, 0.2520)):
        _band(b, 'ch_band%d' % i, y - 0.009, y + 0.009, 0.0575, mat='metal', ch=0.0010, bevel=0.0003)
        b.box('ch_lug%d' % i, (0.0200, 0.0140, 0.0100), (0, y, -0.0600), mat='metal', bevel=0.0015)
        b.cyl('ch_bolt%d' % i, 0.0030, 0.0240, (0, y, -0.0605), axis='X', mat='bare', segs=6, bevel=0.0004)
    arch_o = [(0.1260, 0.0520), (0.1330, 0.0880), (0.1560, 0.1060), (0.2340, 0.1060), (0.2570, 0.0880), (0.2640, 0.0520)]
    arch_i = [(0.2460, 0.0520), (0.2420, 0.0810), (0.2280, 0.0930), (0.1620, 0.0930), (0.1480, 0.0810), (0.1440, 0.0520)]
    b.profile('handle', _fillet(arch_o, [0, 0.008, 0.012, 0.012, 0.008, 0], 4) + _fillet(arch_i, [0, 0.006, 0.010, 0.010, 0.006, 0], 4),
              0.0180, mat='metal', round=0.0050, bevel=0.0006)
    b.loft('handle_grip', [S(0.1640, 0.0200, 0.0170, 0.008, 0.0995), S(0.1700, 0.0230, 0.0200, 0.010, 0.0995),
                           S(0.2200, 0.0230, 0.0200, 0.010, 0.0995), S(0.2260, 0.0200, 0.0170, 0.008, 0.0995)],
           mat='rubber', segs=5, interp=1)
    _boxes(b, 'handle_ribs', [((0.0240, 0.0024, 0.0210), (0, 0.1760 + i * 0.0076, 0.0995)) for i in range(6)], mat='rubber',
           bevel=0.0008)
    _band(b, 'stripe', 0.2000, 0.2100, R + 0.0004, mat='accent', ch=0.0002, r_in=R - 0.0005)
    b.text('m_t', "FRONT >>", 0.0044, (R + 0.0001, 0.0760, 0.0), side='right')
    # folding front post (left-top, in line with the sight rail)
    b.box('fs_base', (0.0140, 0.0180, 0.0120), (RAIL_X, 0.2700, 0.0480), mat='metal', bevel=0.0015)
    b.box('fs_post', (0.0030, 0.0040, 0.0200), (RAIL_X, 0.2700, 0.0630), mat='metal', bevel=0.0006)
    for s in (1, -1):
        b.box('fs_ear%d' % s, (0.0022, 0.0100, 0.0220), (RAIL_X + s * 0.0058, 0.2700, 0.0620), mat='metal', bevel=0.0008)
    b.fx('muzzle', (0, L, 0))


# ---------------------------------------------------------------------------- rear sections (slot stock)
@part(id="rocket_venturi_steel", name="Steel Venturi", slot="stock", fits=["rocket"],
      mods={"recoil": -0.12, "mobility": -0.04, "adsTime": 0.04},
      desc="Ribbed steel venturi with a hinged breech lock; its mass and long expansion cone soak up launch kick.")
def rocket_venturi_steel(b):
    _collar(b, 'collar', -0.0300, -0.0005, r=0.0595, bolts=0)
    _boxes(b, 'lugs', [((0.0140, 0.0200, 0.0050), (0.0605 * math.sin(math.radians(a)), -0.0160, 0.0605 * math.cos(math.radians(a))),
                        (0, a, 0)) for a in range(30, 360, 60)], mat='metal', bevel=0.0012)
    _revolve(b, 'cone', [(0.0, RI), (0.0, R), (-0.0340, R), (-0.0640, 0.0500), (-0.0940, 0.0480), (-0.1200, 0.0510),
                         (-0.2850, 0.0880), (-0.3000, 0.0900), (-0.3000, 0.0860), (-0.2850, 0.0840), (-0.1200, 0.0440),
                         (-0.0940, 0.0400), (-0.0640, 0.0420), (-0.0340, RI)], mat='primary', segs=56, bevel=0.0004)
    # throat band, lip ring
    _revolve(b, 'throat', [(-0.0700, 0.0480), (-0.0700, 0.0530), (-0.0730, 0.0545), (-0.0890, 0.0545), (-0.0920, 0.0530),
                           (-0.0920, 0.0470)], mat='metal', bevel=0.0003)
    _radial(b, 'throat_b', 0.0028, 0.0020, 0.0543, -0.0810, range(0, 360, 45), mat='bare', bevel=0.0003)
    _revolve(b, 'lip', [(-0.2860, 0.0870), (-0.2860, 0.0920), (-0.2900, 0.0945), (-0.3010, 0.0945), (-0.3040, 0.0920),
                        (-0.3040, 0.0850), (-0.2990, 0.0850)], mat='metal', bevel=0.0004)
    _revolve(b, 'mid_ring', [(-0.1900, 0.0660), (-0.1900, 0.0705), (-0.1980, 0.0725), (-0.1980, 0.0680)], mat='metal',
             bevel=0.0003)
    # stiffening ribs along the cone
    for k in range(8):
        b.profile('rib%d' % k, [(-0.1220, 0.0500), (-0.1320, 0.0580), (-0.2760, 0.0900), (-0.2860, 0.0870)], 0.0060,
                  rot=(0, 22.5 + 45 * k, 0), mat='primary', bevel=0.0008)
    # hinge (bottom) and breech lock lever (right)
    b.box('hinge_blk', (0.0300, 0.0240, 0.0120), (0, -0.0200, -0.0640), mat='metal', bevel=0.0015)
    b.cyl('hinge_pin', 0.0042, 0.0380, (0, -0.0200, -0.0670), axis='X', mat='bare', segs=12, bevel=0.0005)
    b.box('lock_base', (0.0100, 0.0240, 0.0240), (0.0620, -0.0200, 0.0), mat='metal', bevel=0.0015)
    b.cyl('lock_pivot', 0.0070, 0.0050, (0.0690, -0.0200, 0.0), axis='X', mat='bare', segs=14, bevel=0.0008)
    b.profile('lock_lever', _fillet([(-0.0120, -0.0070), (-0.0280, -0.0070), (-0.0800, -0.0040), (-0.0880, 0.0020),
                                     (-0.0800, 0.0070), (-0.0280, 0.0070), (-0.0120, 0.0070)], 0.003, 3), 0.0050,
              loc=(0.0730, 0, 0), mat='metal', round=0.0015, bevel=0.0005)
    b.loft('lock_knob', [S(-0.0920, 0.0110, 0.0140, 0.004, 0.0015, x=0.0750), S(-0.0860, 0.0130, 0.0170, 0.005, 0.0015, x=0.0750),
                         S(-0.0700, 0.0130, 0.0170, 0.005, 0.0015, x=0.0750), S(-0.0640, 0.0110, 0.0140, 0.004, 0.0015, x=0.0750)],
           mat='secondary', segs=4, interp=1)


@part(id="rocket_cone_composite", name="Composite Blast Cone", slot="stock", fits=["rocket"],
      mods={"mobility": 0.05, "adsTime": -0.06, "recoil": 0.10},
      desc="Filament-wound composite cone with a rubber bumper ring; much lighter on the shoulder, but it damps "
           "less of the launch.")
def rocket_cone_composite(b):
    _collar(b, 'collar', -0.0300, -0.0005, r=0.0595, bolts=0)
    _boxes(b, 'lugs', [((0.0140, 0.0200, 0.0050), (0.0605 * math.sin(math.radians(a)), -0.0160, 0.0605 * math.cos(math.radians(a))),
                        (0, a, 0)) for a in range(30, 360, 60)], mat='metal', bevel=0.0012)
    _revolve(b, 'cone', [(0.0, RI), (0.0, R), (-0.0340, R), (-0.0500, 0.0570), (-0.0900, 0.0580), (-0.3300, 0.0800),
                         (-0.3400, 0.0800), (-0.3400, 0.0740), (-0.0900, 0.0500), (-0.0500, 0.0470), (-0.0340, RI)],
             mat='secondary', segs=56, bevel=0.0004)
    # winding bands (finish colour) following the cone
    def cr(y):
        return 0.0580 + (0.0800 - 0.0580) * (-y - 0.090) / 0.240
    for i, y in enumerate((-0.1100, -0.1700, -0.2300, -0.2900)):
        _revolve(b, 'wind%d' % i, [(y + 0.010, cr(y + 0.010) - 0.001), (y + 0.010, cr(y + 0.010) + 0.0012),
                                   (y - 0.010, cr(y - 0.010) + 0.0012), (y - 0.010, cr(y - 0.010) - 0.001)], mat='primary',
                 segs=56, bevel=0.0003)
    _band(b, 'neck', -0.0520, -0.0880, 0.0600, mat='metal', ch=0.0015, r_in=0.0560, bevel=0.0003)
    _radial(b, 'neck_b', 0.0028, 0.0020, 0.0598, -0.0700, range(0, 360, 60), mat='bare', bevel=0.0003)
    # bumper ring: rubber torus with a retaining band and notches
    bump = _torus(b, 'bumper', -0.3320, 0.0850, 0.0125, mat='rubber', segs=56, n=12)
    b.cut(bump, _boxes(b, 'bump_notch', [((0.0080, 0.040, 0.0100), (0.0975 * math.sin(math.radians(a)), -0.3320,
                                                                 0.0975 * math.cos(math.radians(a))), (0, a, 0))
                                         for a in range(0, 360, 30)]))
    _revolve(b, 'bump_band', [(-0.3150, 0.0780), (-0.3150, 0.0830), (-0.3220, 0.0840), (-0.3220, 0.0780)], mat='metal',
             bevel=0.0003)
    # sling loop (left) and a data plate (right)
    b.box('sling_base', (0.0060, 0.0200, 0.0120), (-0.0630, -0.0700, 0.0), mat='metal', bevel=0.0012)
    b.tube('sling_ring', 0.0105, 0.0078, 0.0036, (-0.0710, -0.0700, 0.0), axis='Y', mat='metal', segs=16, bevel=0.0005)
    b.text('m_c', "CFRP-2", 0.0040, (0.0603, -0.0700, 0.0), side='right')


# ---------------------------------------------------------------------------- rockets (slot magazine)
# Modelled nose DOWN (-Z) per the magazine convention; `s` below is the distance toward the nose from the origin.
def _rk(b, name, pts, mat, segs=32, node='round_0'):
    zs = [(-s, r) for (s, r) in reversed(pts)]
    return b.lathe(name, zs, axis='Z', mat=mat, segs=segs, node=node)


def _rk_band(b, name, s0, s1, r, mat, node='round_0'):
    return _revolve(b, name, [(-s1, r - 0.0012), (-s1, r), (-s0, r), (-s0, r - 0.0012)], mat=mat, segs=32, node=node,
                    axis='Z')


def _rocket_common(b, body_end):
    N = 'round_0'
    # launch charge base that stays in the tube
    b.cyl('base_plate', 0.0440, 0.0050, (0, 0, 0.1290), axis='Z', mat='metal', segs=32, bevel=0.0008)
    b.cyl('base_primer', 0.0080, 0.0012, (0, 0, 0.1320), axis='Z', mat='brass', segs=14, bevel=0.0003)
    # motor with nozzle, six folded fins
    _rk(b, 'motor', [(-0.1240, 0.0200), (-0.1180, 0.0130), (-0.1080, 0.0215), (-0.0300, 0.0215), (-0.0140, 0.0300),
                     (0.0, 0.0400)], 'metal')
    _rk(b, 'nozzle', [(-0.1262, 0.0180), (-0.1240, 0.0205), (-0.1215, 0.0180)], 'bare', segs=24)
    _rk_band(b, 'fin_hub', -0.1060, -0.0940, 0.0240, 'bare')
    for k in range(6):
        a = math.radians(60 * k)
        b.box('fin%d' % k, (0.0022, 0.0180, 0.0780), (-math.sin(a) * 0.0300, math.cos(a) * 0.0300, 0.0620),
              rot=(0, 0, 60 * k), mat='metal', bevel=0.0006, node=N)
    # body with obturating band
    _rk(b, 'body', [(0.0, 0.0400), (0.0040, 0.0420), (body_end, 0.0420)], 'primary')
    _rk_band(b, 'drive_band', 0.0180, 0.0300, 0.0432, 'copper')
    _rk_band(b, 'drive_band2', 0.0380, 0.0420, 0.0428, 'copper')


@part(id="rocket_heat", name="84 mm HEAT Rocket", slot="magazine", fits=["rocket"], mods={},
      props=dict(magSize=1, reloadTime=3.6, visibleRounds=1),
      desc="Shaped-charge anti-armour round with a stand-off probe: the all-round baseline.")
def rocket_heat(b):
    _rocket_common(b, 0.1700)
    _rk(b, 'ogive', [(0.1700, 0.0420), (0.1760, 0.0420), (0.2300, 0.0300), (0.2850, 0.0160), (0.2900, 0.0140)], 'primary')
    _rk_band(b, 'mark_a', 0.1500, 0.1620, 0.0424, 'accent')
    _rk_band(b, 'mark_b', 0.1050, 0.1100, 0.0424, 'mark')
    _rk(b, 'fuze_collar', [(0.2840, 0.0165), (0.2880, 0.0180), (0.2980, 0.0180), (0.3020, 0.0120)], 'metal', segs=24)
    _rk(b, 'probe', [(0.3000, 0.0085), (0.3600, 0.0085), (0.3640, 0.0105), (0.3700, 0.0105), (0.3730, 0.0080),
                     (0.3740, 0.0010)], 'bare', segs=20)


@part(id="rocket_he", name="84 mm HE Rocket", slot="magazine", fits=["rocket"],
      mods={"damage": -0.14, "velocity": 0.12, "range": 0.10},
      props=dict(magSize=1, reloadTime=3.4, visibleRounds=1),
      desc="Blunt-nosed high-explosive round: lighter, faster and quicker to load, with less punch at the centre.")
def rocket_he(b):
    D = 0.050
    _rocket_common(b, 0.2000 + D)
    _rk(b, 'nose', [(0.2000 + D, 0.0420), (0.2300 + D, 0.0415), (0.2550 + D, 0.0385), (0.2750 + D, 0.0330),
                    (0.2880 + D, 0.0260), (0.2940 + D, 0.0200)], 'primary')
    _rk(b, 'fuze', [(0.2930 + D, 0.0205), (0.2960 + D, 0.0215), (0.3020 + D, 0.0215), (0.3060 + D, 0.0170),
                    (0.3085 + D, 0.0100), (0.3090 + D, 0.0010)], 'bare', segs=24)
    _radial(b, 'fuze_flats', 0.0030, 0.0016, 0.0208, -(0.2990 + D), (0, 180), mat='metal', axis='Z', node='round_0')
    _rk_band(b, 'mark_a', 0.1750 + D, 0.1900 + D, 0.0424, 'mark')
    _rk_band(b, 'mark_b', 0.1050, 0.1100, 0.0424, 'mark')


@part(id="rocket_tandem", name="84 mm Tandem Rocket", slot="magazine", fits=["rocket"],
      mods={"damage": 0.20, "velocity": -0.12, "range": -0.10, "mobility": -0.04},
      props=dict(magSize=1, reloadTime=4.0, visibleRounds=1),
      desc="Tandem-charge round with a long precursor nose: hits hardest, but it is heavy, slow and awkward to load.")
def rocket_tandem(b):
    _rocket_common(b, 0.1700)
    _rk(b, 'ogive', [(0.1700, 0.0420), (0.1760, 0.0420), (0.2200, 0.0330), (0.2550, 0.0240), (0.2600, 0.0230)], 'primary')
    _rk(b, 'neck_ring', [(0.2560, 0.0245), (0.2600, 0.0262), (0.2700, 0.0262), (0.2740, 0.0225)], 'metal', segs=24)
    _rk(b, 'precursor', [(0.2720, 0.0215), (0.3800, 0.0215), (0.3950, 0.0190), (0.4100, 0.0130), (0.4180, 0.0070),
                         (0.4200, 0.0010)], 'primary', segs=24)
    _rk_band(b, 'pre_band', 0.3050, 0.3130, 0.0219, 'accent')
    _rk(b, 'tip', [(0.4080, 0.0142), (0.4110, 0.0128), (0.4185, 0.0068), (0.4210, 0.0010)], 'bare', segs=20)
    _rk_band(b, 'mark_a', 0.1500, 0.1620, 0.0424, 'accent')
    _rk_band(b, 'mark_c', 0.1380, 0.1440, 0.0424, 'accent')
    _rk_band(b, 'mark_b', 0.1050, 0.1100, 0.0424, 'mark')


# ---------------------------------------------------------------------------- forward grips (slot handguard)
def _clamp(b, L=0.060):
    """Clamp band around the front tube with a split lug underneath. Origin = bore axis at the rear face."""
    _revolve(b, 'clamp', [(0.0, R + 0.0002), (0.0, 0.0590), (0.0020, 0.0605), (L - 0.0020, 0.0605), (L, 0.0590),
                          (L, R + 0.0002)], mat='metal', segs=56, bevel=0.0004)
    lug = b.loft('clamp_lug', [S(0.0030, 0.0340, 0.0240, 0.004, -0.0640), S(0.0100, 0.0400, 0.0280, 0.005, -0.0650),
                               S(L - 0.0100, 0.0400, 0.0280, 0.005, -0.0650), S(L - 0.0030, 0.0340, 0.0240, 0.004, -0.0640)],
                 mat='metal', bevel=0.0006, segs=4, interp=1)
    _tube_cut(b, lug, R + 0.0002)
    b.cut(lug, b.box('lug_split', (0.0030, L + 0.02, 0.0140), (0, L / 2, -0.0590), bevel=0))
    # hinge barrel on the top of the band and index bolts around it
    b.box('clamp_hinge', (0.0160, L - 0.012, 0.0070), (0, L / 2, 0.0625), mat='metal', bevel=0.0015)
    b.cyl('clamp_hinge_pin', 0.0030, L - 0.004, (0, L / 2, 0.0640), axis='Y', mat='bare', segs=10, bevel=0.0)
    _radial(b, 'clamp_idx', 0.0030, 0.0018, 0.0603, L / 2, (60, 120, 240, 300), mat='bare')
    for y in (0.0150, L - 0.0150):
        b.cyl('clamp_bolt', 0.0026, 0.0440, (0, y, -0.0665), axis='X', mat='bare', segs=10, bevel=0.0003)
        for s in (1, -1):
            b.cyl('clamp_head', 0.0048, 0.0030, (s * 0.0212, y, -0.0665), axis='X', mat='bare', segs=6, bevel=0.0006)


@part(id="rocket_grip_vertical", name="Vertical Forward Grip", slot="handguard", fits=["rocket"],
      mods={"recoil": -0.06, "adsTime": 0.02},
      desc="Clamp-on vertical grip under the front tube: a firm second hold for a little extra weight up front.")
def rocket_grip_vertical(b):
    L = 0.060
    _clamp(b, L)
    gk = [(0.0, 0.0360, 0.0440, 0.010), (0.010, 0.0310, 0.0370, 0.012), (0.030, 0.0320, 0.0370, 0.014),
          (0.060, 0.0345, 0.0400, 0.015), (0.088, 0.0330, 0.0385, 0.015), (0.100, 0.0360, 0.0420, 0.012),
          (0.106, 0.0340, 0.0400, 0.008)]
    grip = b.loft('grip', [S(t, w, h, r) for (t, w, h, r) in gk], loc=(0, L / 2, -0.0760), rot=(-90, 0, 0), mat='secondary',
                  segs=5, interp=2)
    b.cut(grip, _cyls(b, 'grooves', [(0.0065, 0.050, (0, L / 2 + 0.0245, -0.0760 - t)) for t in (0.030, 0.052, 0.074)],
                      axis='X', segs=12))
    _boxes(b, 'ribs', [((0.0200, 0.0030, 0.0022), (0, L / 2 - 0.0195, -0.1000 - i * 0.0070)) for i in range(9)],
           mat='rubber', bevel=0.0)
    b.cyl('cap', 0.0100, 0.0022, (0, L / 2, -0.1830), axis='Z', mat='metal', segs=16, bevel=0.0006)
    b.fx('hand_l', (0, L / 2, -0.1300))


@part(id="rocket_grip_monopod", name="Folding Monopod Grip", slot="handguard", fits=["rocket"],
      mods={"recoil": -0.10, "spread": -0.15, "adsTime": 0.08, "mobility": -0.05},
      desc="Forward grip on a folding knuckle with a spring-out monopod leg: steadier aim when braced, slower to "
           "bring up.")
def rocket_grip_monopod(b):
    L = 0.060
    _clamp(b, L)
    # folding knuckle
    b.loft('knuckle', [S(0.0080, 0.0300, 0.0200, 0.006, -0.0830), S(0.0160, 0.0340, 0.0240, 0.008, -0.0840),
                       S(L - 0.0160, 0.0340, 0.0240, 0.008, -0.0840), S(L - 0.0080, 0.0300, 0.0200, 0.006, -0.0830)],
           mat='metal', bevel=0.0006, segs=4, interp=1)
    b.cyl('pivot', 0.0058, 0.0420, (0, L / 2, -0.0850), axis='X', mat='bare', segs=14, bevel=0.0006)
    for s in (1, -1):
        b.screw('pivot_head%d' % s, (s * 0.0210, L / 2, -0.0850), axis='X' if s > 0 else '-X', r=0.0046, kind='hex')
    b.box('latch', (0.0100, 0.0080, 0.0120), (0, L - 0.0060, -0.0880), mat='accent', bevel=0.0015)
    gk = [(0.0, 0.0330, 0.0380, 0.010), (0.012, 0.0360, 0.0410, 0.014), (0.045, 0.0370, 0.0420, 0.016),
          (0.078, 0.0350, 0.0400, 0.015), (0.086, 0.0380, 0.0430, 0.010), (0.092, 0.0380, 0.0430, 0.008)]
    grip = b.loft('grip', [S(t, w, h, r) for (t, w, h, r) in gk], loc=(0, L / 2, -0.0950), rot=(-90, 0, 0), mat='secondary',
                  segs=5, interp=2)
    b.cut(grip, _boxes(b, 'checker', [((0.050, 0.0020, 0.0030), (0, L / 2 + 0.0210, -0.1100 - i * 0.0075)) for i in range(8)]))
    _boxes(b, 'ribs', [((0.0220, 0.0030, 0.0022), (0, L / 2 - 0.0205, -0.1100 - i * 0.0075)) for i in range(8)],
           mat='rubber', bevel=0.0)
    b.cyl('release', 0.0050, 0.0050, (0.0185, L / 2, -0.1680), axis='X', mat='accent', segs=12, bevel=0.0008)
    # telescoping leg and foot
    b.tube('leg_collar', 0.0125, 0.0080, 0.0120, (0, L / 2, -0.1920), axis='Z', mat='metal', segs=20, bevel=0.0008)
    b.cyl('leg', 0.0080, 0.0560, (0, L / 2, -0.2240), axis='Z', mat='bare', segs=16, bevel=0.0004)
    _cyls(b, 'leg_notch', [(0.0086, 0.0020, (0, L / 2, -0.2060 - i * 0.0090)) for i in range(4)], axis='Z', mat='metal',
          segs=16)
    b.lathe('foot', [(-0.2640, 0.0190), (-0.2600, 0.0210), (-0.2560, 0.0200), (-0.2500, 0.0110), (-0.2460, 0.0095)],
            loc=(0, L / 2, 0), axis='Z', mat='rubber', segs=20)
    b.fx('hand_l', (0, L / 2, -0.1400))
