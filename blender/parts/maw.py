"""Maw platform (group `maw`): the "Maw-8 Gnasher", a stockless two-hand creature-jaw hand cannon (8 GA).

Built to the user's concept art (harness/refs/maw_concept.png): a glossy red lacquered upper shroud with a heat-rib rail
and a red-lens rear sight, a short black muzzle ring, a creature head whose fanged jaw wraps both flanks and sweeps into
two horns at the rear, a dark spiked mechanism strip, a chrome-black ribbed lower body (the tube magazine) and a raked
black skeletal grip.

Receiver datum (origin = bore axis at the FRONT face of the shroud, +Y = muzzle, +Z = up):
    shroud (lacquer)   y [-0.262, 0.000]  z [-0.035, +0.041]  54 mm wide; top rail base z = 0.0405, rail top 0.050
    front cheek block  y [-0.058, -0.004] z [-0.077, -0.027]
    frame (metal)      y [-0.352, -0.058] bottom flat z = -0.078; rear upper block to z = +0.034 (carries the sight)
    rear sight block   y [-0.326, -0.270] z [+0.033, +0.067], red lens at y -0.302
    jaw socket         (0, 0, 0): jaw parts are authored in receiver coordinates and wrap both flanks
    magazine socket    (0, -0.120, -0.078) top centre of the lower body
    grip socket        (0, -0.305, -0.078) top-front corner of the grip
    trigger guard      y [-0.302, -0.234] z down to -0.118
"""
import math
import random
import bmesh
import bpy
from mathutils import Vector
from lib import part, _xf

RAIL_BASE = 0.0405
RAIL_TOP = RAIL_BASE + 0.0095
FRAME_BOT = -0.078
MAG_SOCK = (0, -0.120, FRAME_BOT)
GRIP_SOCK = (0, -0.305, FRAME_BOT)


# ============================================================================ helpers
def S(y, w, h, r=0.004, z=0.0, x=0.0, rt=None, rb=None):
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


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


def cut_each(b, target, cutters):
    """Subtract cutters one at a time (never merged), keeping the body if a cut would delete it."""
    for c in cutters:
        backup = target.data.copy()
        n0 = len(target.data.polygons)
        b.cut(target, c)
        if len(target.data.polygons) < max(8, n0 // 4):
            print('!! cut deleted most of', target.name, '- restored')
            old = target.data
            target.data = backup
            bpy.data.meshes.remove(old)
        else:
            bpy.data.meshes.remove(backup)
    return target


def turned(ob, loc, rot):
    """Re-orient a primitive (e.g. a stadium cutter) about its own centre."""
    ob.matrix_basis = _xf(loc, rot)
    return ob


def ball(b, name, r, loc, mat='metal', segs=20, n=10, node=None):
    pts = [(-r * math.cos(math.pi * i / n), r * math.sin(math.pi * i / n)) for i in range(n + 1)]
    return b.lathe(name, pts, loc=loc, axis='Y', mat=mat, segs=segs, node=node)


def screws(b, name, locs, axis='X', r=0.0022, kind='torx', mat='metal', height=0.0016):
    for i, l in enumerate(locs):
        b.screw('%s%d' % (name, i), l, axis=axis, r=r, kind=kind, mat=mat, height=height)


def both(b, ob):
    """Mirror a right-side object to the left side."""
    b.mirror_x(ob)
    return ob


# ============================================================================ receiver
@part(id="maw_receiver", name="Maw-8 Gnasher Receiver", slot="receiver",
      base=dict(damage=16, pellets=10, fireRate=110, recoil=4.2, spread=4.5, adsSpread=0.75, adsTime=0.2, mobility=1.0,
                range=10, velocity=360, loudness=1.4, modes=["semi"], caliber="8 GA MAW",
                **{'class': 'shotgun', 'action': 'auto', 'feed': 'tube'}),
      props=dict(platform="MAW", boltTravel=0.035),
      desc="Red-lacquered hand-cannon upper with a heat-rib rail and a red-lens rear sight. Feeds 8 gauge from the "
           "lower tube; a living jaw rides along both flanks.")
def maw_receiver(b):
    # ---- lacquered upper shroud: a long rounded box, its belly rising toward the rear where the jaw takes over
    shroud = b.loft('shroud', [S(-0.262, 0.046, 0.046, 0.006, 0.017, rt=0.012),
                               S(-0.252, 0.054, 0.052, 0.006, 0.0155, rt=0.016),
                               S(-0.150, 0.054, 0.062, 0.006, 0.0105, rt=0.016),
                               S(-0.060, 0.054, 0.076, 0.006, 0.003, rt=0.016),
                               S(-0.010, 0.054, 0.076, 0.007, 0.003, rt=0.016),
                               S(0.000, 0.048, 0.070, 0.009, 0.004, rt=0.015)],
                    mat='lacquer', bevel=0.0008, interp=2)
    # bore mouth in the front face (the muzzle ring sits over it)
    cut_each(b, shroud, [b.cyl('bore', 0.0140, 0.050, (0, -0.010, 0.0), axis='Y', segs=32, bevel=0)])
    # six slanted rounded vents near the muzzle, recessed into each flank, with dark floors
    for sx in (1, -1):
        cut_each(b, shroud, [turned(b.stadium('vent%d_%d' % (sx, i), 0.028, 0.0062, 0.012, (0, 0, 0), long='Z', deep='X'),
                                    (sx * 0.027, -0.112 + i * 0.0145, 0.016), (-16, 0, 0)) for i in range(6)])
        b.box('vent_floor%d' % sx, (0.0022, 0.096, 0.034), (sx * 0.0206, -0.076, 0.016), mat='metal', bevel=0)
        # long thin cut-lines
        cut_each(b, shroud, [b.stadium('cl_a%d' % sx, 0.110, 0.0016, 0.004, (sx * 0.027, -0.205, 0.024), long='Y', deep='X'),
                             b.stadium('cl_b%d' % sx, 0.070, 0.0016, 0.004, (sx * 0.027, -0.150, 0.004), long='Y', deep='X'),
                             b.stadium('cl_c%d' % sx, 0.030, 0.0016, 0.004, (sx * 0.027, -0.030, -0.006), long='Y', deep='X'),
                             turned(b.stadium('cl_d%d' % sx, 0.024, 0.0040, 0.004, (0, 0, 0), long='Y', deep='X'),
                                    (sx * 0.027, -0.034, -0.020), (0, 0, 0))])
        b.box('cl_d_floor%d' % sx, (0.0016, 0.026, 0.006), (sx * 0.0245, -0.034, -0.020), mat='metal', bevel=0)
    # bolt slot on the right flank with the reciprocating breech block behind it
    cut_each(b, shroud, [b.box('bolt_slot', (0.016, 0.062, 0.011), (0.025, -0.180, 0.016), bevel=0)])
    b.box('bolt_block', (0.012, 0.044, 0.0095), (0.0175, -0.187, 0.016), mat='bare', bevel=0.0010, node='anim_bolt')
    mbox(b, 'bolt_ribs', [((0.0012, 0.0024, 0.007), (0.0238, -0.205 + i * 0.006, 0.016)) for i in range(4)],
         mat='metal', bevel=0.0002, node='anim_bolt')
    b.box('bolt_nub', (0.012, 0.007, 0.006), (0.0280, -0.168, 0.016), mat='metal', bevel=0.0012, node='anim_bolt')

    # front cheek block below the bore, where the snout ends
    b.loft('cheek_block', [S(-0.058, 0.050, 0.048, 0.010, -0.052, rt=0.006), S(-0.010, 0.052, 0.050, 0.010, -0.052, rt=0.006),
                           S(-0.004, 0.046, 0.044, 0.012, -0.053, rt=0.006)], mat='lacquer', bevel=0.0006, interp=1)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        b.cyl('cb_boss%d' % sx, 0.0065, 0.004, (sx * 0.0270, -0.026, -0.060), axis='X', mat='metal', segs=24, bevel=0.0008)
        b.screw('cb_s%d' % sx, (sx * 0.0290, -0.026, -0.060), axis=ax, r=0.0035, kind='hex', mat='bare', height=0.0014)

    # ---- heat-rib rail strip on the flat top
    b.box('rail_seat', (0.026, 0.240, 0.004), (0, -0.124, RAIL_BASE - 0.0010), mat='metal', bevel=0.0008)
    b.rail('rail', 0.232, (0, -0.240, RAIL_BASE))
    mbox(b, 'rail_end', [((0.024, 0.006, 0.012), (0, -0.003, RAIL_BASE + 0.004)), ((0.024, 0.006, 0.010), (0, -0.244, RAIL_BASE + 0.003))],
         mat='metal', bevel=0.0012)

    # ---- internal frame: rear upper block (behind the head) and the dark mechanism seen inside the mouth
    b.profile('frame', [(-0.352, FRAME_BOT), (-0.352, 0.024), (-0.342, 0.034), (-0.262, 0.034), (-0.250, 0.022), (-0.250, -0.010),
                        (-0.060, -0.030), (-0.058, FRAME_BOT)], 0.042, mat='metal', round=0.004, bevel=0.0008)
    b.loft('rear_cap', [S(-0.358, 0.034, 0.096, 0.008, -0.024, rt=0.012), S(-0.351, 0.040, 0.104, 0.008, -0.022, rt=0.012)],
           mat='metal', bevel=0.0008, interp=0)
    for sx, ax in ((1, 'X'), (-1, '-X')):
        # rear frame flank detail behind the head: boss, hose and bolts
        b.cyl('rf_boss%d' % sx, 0.0075, 0.004, (sx * 0.0220, -0.338, -0.050), axis='X', mat='bare', segs=24, bevel=0.0008)
        b.screw('rf_bs%d' % sx, (sx * 0.0240, -0.338, -0.050), axis=ax, r=0.0040, kind='hex', mat='metal')
        b.cyl('rf_hose%d' % sx, 0.0028, 0.070, (sx * 0.0222, -0.320, 0.012), axis='Z', rot=(0, 0, 0), mat='rubber', segs=16, bevel=0.0003)
        screws(b, 'rf_s%d' % sx, [(sx * 0.0210, -0.346, z) for z in (-0.070, 0.026)], axis=ax, r=0.0020)
    for sx in (1, -1):
        mbox(b, 'mech_ribs%d' % sx, [((0.0024, 0.0045, 0.024), (sx * 0.0215, -0.230 + i * 0.0125, -0.050)) for i in range(14)],
             mat='metal', bevel=0.0005)
        b.cyl('piston%d' % sx, 0.0030, 0.150, (sx * 0.0222, -0.150, -0.034), axis='Y', mat='bare', segs=16, bevel=0.0004)
        b.cyl('piston_b%d' % sx, 0.0024, 0.120, (sx * 0.0222, -0.140, -0.064), axis='Y', mat='bare', segs=16, bevel=0.0004)
    # the spiked mechanism strip under the jaw
    b.box('spike_bar', (0.056, 0.196, 0.010), (0, -0.155, -0.0730), mat='metal', bevel=0.0012)
    rng = random.Random(7)
    for sx in (1, -1):
        for i in range(9):
            y = -0.238 + i * 0.021
            b.cyl('stud%d_%d' % (sx, i), 0.0036, 0.003, (sx * 0.0295, y, -0.0730), axis='X', mat='bare', segs=16, bevel=0.0005)
            for k, (dy, dz) in enumerate(((0.004, 0.006), (-0.002, -0.006))):
                b.fang('spk%d_%d_%d' % (sx, i, k), (sx * 0.0300, y, -0.0730),
                       (sx * (0.0370 + rng.uniform(0, 0.002)), y + dy + rng.uniform(-0.002, 0.002), -0.0730 + dz),
                       0.0016, mat='bare', segs=6, rings=3)

    # ---- rear sight block with the red lens
    sight = b.loft('sight', [S(-0.328, 0.028, 0.030, 0.004, 0.048, rt=0.008), S(-0.300, 0.030, 0.031, 0.004, 0.0485, rt=0.007),
                             S(-0.272, 0.026, 0.020, 0.004, 0.043, rt=0.006)], mat='metal', bevel=0.0008, interp=1)
    cut_each(b, sight, [b.box('notch', (0.005, 0.080, 0.010), (0, -0.300, 0.0645), bevel=0)])
    b.cyl('lens', 0.0062, 0.0315, (0, -0.304, 0.049), axis='X', mat='emit', segs=28, bevel=0)
    for sx in (1, -1):
        b.tube('lens_bezel%d' % sx, 0.0090, 0.0060, 0.0030, (sx * 0.0155, -0.304, 0.049), axis='X', mat='bare', segs=28, bevel=0.0004)
        b.box('sight_ear%d' % sx, (0.004, 0.020, 0.008), (sx * 0.0095, -0.316, 0.0635), mat='metal', bevel=0.001)
    screws(b, 'sight_s', [(0.0150, -0.284, 0.040)], axis='X', r=0.0020)
    screws(b, 'sight_sl', [(-0.0150, -0.284, 0.040)], axis='-X', r=0.0020)

    # ---- trigger and guard
    b.profile('guard', [(-0.302, FRAME_BOT + 0.002), (-0.302, -0.110), (-0.295, -0.118), (-0.244, -0.118), (-0.236, -0.110),
                        (-0.234, FRAME_BOT + 0.002), (-0.240, FRAME_BOT + 0.002), (-0.241, -0.108), (-0.246, -0.112),
                        (-0.292, -0.112), (-0.296, -0.108), (-0.296, FRAME_BOT + 0.002)], 0.012, mat='metal', bevel=0.0010)
    b.profile('trigger', [(-0.276, FRAME_BOT), (-0.268, FRAME_BOT), (-0.266, -0.090), (-0.262, -0.101), (-0.266, -0.103),
                          (-0.272, -0.093)], 0.006, mat='bare', bevel=0.0010)
    for sx in (1, -1):
        b.cyl('sel%d' % sx, 0.0050, 0.004, (sx * 0.0225, -0.322, -0.060), axis='X', mat='bare', segs=20, bevel=0.0008)
        b.box('sel_lever%d' % sx, (0.003, 0.016, 0.005), (sx * 0.0245, -0.328, -0.056), rot=(-25, 0, 0), mat='metal', bevel=0.0012)

    # ---- markings (fictional)
    b.text('t_name', 'MAW-8', 0.0050, (0.0272, -0.120, -0.014), side='right', mat='mark')
    b.text('t_cal', '8 GA', 0.0030, (-0.0272, -0.120, -0.014), side='left', mat='mark')

    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['maw'], default='maw_barrel_std')
    b.socket('jaw', (0, 0, 0), slot='jaw', tags=['maw'], default='maw_jaw_beast', label='Jaw')
    b.socket('magazine', MAG_SOCK, slot='magazine', tags=['maw'], default='maw_mag_5', label='Lower body')
    b.socket('grip', GRIP_SOCK, slot='grip', tags=['maw'], default='maw_grip_skeletal')
    b.socket('optic', (0, -0.120, RAIL_TOP), slot='optic', tags=['pic'])
    b.fx('eject', (0.028, -0.180, 0.016))
    b.fx('sight', (0, -0.300, 0.0640))


# ============================================================================ jaws (authored in receiver coordinates)
MOUTH_Y0, MOUTH_Y1 = -0.250, -0.054


def _t(y):
    return min(1.0, max(0.0, (y - MOUTH_Y0) / (MOUTH_Y1 - MOUTH_Y0)))


def mid_z(y):
    return -0.026 - 0.026 * _t(y)


def gap(y):
    """Almond-shaped mouth opening: closed at the corner, widest a third of the way along, narrower at the snout tip."""
    t = _t(y)
    return 0.036 * math.sin(math.pi * min(1.0, t / 0.6) / 2) ** 0.8 * (1 - 0.55 * max(0.0, (t - 0.3) / 0.7))


def ub(y):
    return mid_z(y) + gap(y) / 2


def lb(y):
    return mid_z(y) - gap(y) / 2


def up_r(y):
    return 0.0115 - 0.0050 * _t(y)


def lo_r(y):
    return 0.0110 - 0.0050 * _t(y)


def up_z(y):
    return ub(y) + up_r(y) * 0.75


def lo_z(y):
    return lb(y) - lo_r(y) * 0.75


def teeth(b, seed=11, mat='bone'):
    """Irregular fangs on the right side: about a dozen upper fangs (biggest at the front) and six lower ones."""
    rng = random.Random(seed)
    ys = []
    y = -0.232
    while y < -0.060:
        ys.append(y)
        y += 0.0120 + rng.uniform(-0.003, 0.004) + 0.005 * (y + 0.232) / 0.17
    roots = []
    for i, y in enumerate(ys):
        t = _t(y)
        L = 0.012 + 0.021 * t ** 1.2 + rng.uniform(-0.003, 0.004)
        if i % 3 == 1:
            L *= 0.70          # short ones between the big ones
        r = 0.0046 + 0.0040 * t + rng.uniform(-0.0006, 0.0008)
        zr = ub(y) + 0.0012
        base = (0.0330, y, zr)
        tip = (0.0390 + rng.uniform(0, 0.002), y + L * (0.16 + rng.uniform(-0.08, 0.16)), zr - L)
        bend = (0.0008, -L * (0.10 + rng.uniform(0, 0.08)), 0.0)
        b.fang('fang%d' % i, base, tip, r, bend=bend, mat=mat, segs=12, rings=8)
        roots.append((y, zr))
    lows = []
    for i in range(6):
        y = -0.214 + i * 0.026 + rng.uniform(-0.004, 0.004)
        L = 0.008 + rng.uniform(0, 0.007) - 0.003 * _t(y)
        zr = lb(y) - 0.0010
        b.fang('lfang%d' % i, (0.0300, y, zr), (0.0325 + rng.uniform(0, 0.0015), y - L * 0.3, zr + L), 0.0030 + rng.uniform(0, 0.0012),
               bend=(0.0005, L * 0.14, 0.0), mat=mat, segs=10, rings=6)
        lows.append((y, zr))
    return roots, lows


def mirror_all(b, obs):
    for ob in obs:
        b.mirror_x(ob)


HORNS = [  # base, tip, root radius, bend (control-point offset), segs, rings
    ((0.031, -0.300, 0.016), (0.052, -0.432, -0.070), 0.0155, (0.0040, -0.039, 0.047), 18, 16),
    ((0.030, -0.298, -0.032), (0.045, -0.405, -0.078), 0.0125, (0.0030, -0.0265, 0.029), 16, 14),
    ((0.032, -0.300, -0.062), (0.040, -0.335, -0.088), 0.0055, (0.0020, -0.006, 0.008), 10, 7),
]


def horns(b, mat='flesh', scale=1.0):
    out = []
    for k, (base, tip, r, bend, segs, rings) in enumerate(HORNS):
        tip = tuple(base[i] + (tip[i] - base[i]) * scale for i in range(3))
        out.append(b.fang('horn%d' % k, base, tip, r, bend=tuple(v * scale for v in bend), mat=mat, segs=segs, rings=rings))
    return out


def mouth_cutter(b, name, shrink=0.0010):
    top, bot = [], []
    n = 16
    for i in range(n + 1):
        y = MOUTH_Y0 + 0.006 + (MOUTH_Y1 - MOUTH_Y0 - 0.008) * i / n
        g = max(0.0006, gap(y) / 2 - shrink)
        top.append((y, mid_z(y) + g))
        bot.append((y, mid_z(y) - g))
    pts = top + list(reversed(bot))
    return b.profile(name, pts, 0.034, loc=(0.036, 0, 0), mat='metal', bevel=0)


def chain(E, f, y0, y1, n, r_of, x_of, jitter=None):
    ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
    for a, c in zip(ys, ys[1:]):
        j = jitter.uniform(0.86, 1.10) if jitter else 1.0
        E.append(('capsule', (x_of(a), a, f(a)), (x_of(c), c, f(c)), r_of(a) * j))


@part(id="maw_jaw_beast", name="Beast Maw", slot="jaw", fits=["maw"], mods={},
      props=dict(creature=True),
      desc="The full creature: brow and deep-set eyes, a long snout, peeled lips over a dozen ivory fangs a side and two "
           "horns sweeping back past the grip.")
def maw_jaw_beast(b):
    rng = random.Random(3)
    E = []
    # upper lip, snout band and a ridge above it
    chain(E, up_z, -0.252, -0.052, 18, up_r, lambda y: 0.0315 - 0.002 * _t(y), rng)
    chain(E, lambda y: ub(y) + up_r(y) * 1.6 + 0.006, -0.246, -0.058, 14, lambda y: 0.0095 - 0.0035 * _t(y), lambda y: 0.0285, rng)
    chain(E, lambda y: ub(y) + up_r(y) * 1.6 + 0.017, -0.240, -0.110, 10, lambda y: 0.0052 - 0.002 * _t(y), lambda y: 0.0275, rng)
    chain(E, lambda y: ub(y) + up_r(y) * 1.1 + 0.002, -0.200, -0.080, 8, lambda y: 0.0034, lambda y: 0.0395 - 0.004 * _t(y), rng)
    # lower lip and jaw
    chain(E, lo_z, -0.252, -0.054, 16, lo_r, lambda y: 0.0262, rng)
    chain(E, lambda y: lo_z(y) - lo_r(y) * 0.9, -0.250, -0.150, 7, lambda y: 0.0085 - 0.004 * _t(y), lambda y: 0.0250, rng)
    # head, cheek, mouth corner, horn roots, neck folds
    for c, r in (((0.027, -0.296, -0.006), 0.023), ((0.028, -0.318, 0.008), 0.015), ((0.029, -0.322, -0.032), 0.014),
                 ((0.030, -0.280, 0.012), 0.014), ((0.031, -0.268, -0.046), 0.020), ((0.030, -0.295, -0.052), 0.020),
                 ((0.031, -0.245, -0.054), 0.014), ((0.030, -0.215, -0.058), 0.011), ((0.0335, -0.252, -0.024), 0.0105),
                 ((0.033, -0.304, 0.014), 0.0150), ((0.032, -0.300, -0.030), 0.0125), ((0.033, -0.300, -0.062), 0.0075),
                 ((0.0350, -0.266, 0.002), 0.0110)):
        E.append(('ball', c, r * rng.uniform(0.95, 1.05)))
    E.append(('capsule', (0.030, -0.326, -0.046), (0.028, -0.310, -0.068), 0.0095))
    # upper snout band and lower jaw run straight back into the horn roots
    E.append(('capsule', (0.0345, -0.262, 0.010), (0.0320, -0.312, 0.014), 0.0120))
    E.append(('capsule', (0.0330, -0.250, -0.040), (0.0310, -0.306, -0.032), 0.0120))
    # brow ridge over the eye, cheekbone under it
    E.append(('capsule', (0.0360, -0.308, 0.021), (0.0420, -0.270, 0.0175), 0.0115))
    E.append(('capsule', (0.0420, -0.270, 0.0175), (0.0370, -0.232, 0.0090), 0.0085))
    E.append(('capsule', (0.0380, -0.294, -0.0150), (0.0410, -0.252, -0.0125), 0.0080))
    # skull top behind the brow, up against the sight block
    E.append(('capsule', (0.0240, -0.316, 0.026), (0.0250, -0.262, 0.027), 0.0085))
    # skin folds across the snout band (short, slanted, uneven)
    for k in range(9):
        y = -0.226 + k * 0.019 + rng.uniform(-0.004, 0.004)
        zc = ub(y) + up_r(y) * 1.6 + 0.006
        E.append(('capsule', (0.0355, y - 0.004, zc + 0.006), (0.0360, y + 0.005, zc - 0.006), 0.0026 * rng.uniform(0.8, 1.2)))
    # gums at every fang root (the same seed places the teeth)
    roots, lows = teeth(b, seed=11)
    for y, zr in roots:
        E.append(('ball', (0.0320, y, zr + 0.0012), 0.0046 * rng.uniform(0.85, 1.15)))
    for y, zr in lows:
        E.append(('ball', (0.0285, y, zr + 0.0006), 0.0038))
    # veins over the cheek and along the snout
    for a, c, r in (((0.046, -0.300, -0.040), (0.047, -0.270, -0.030), 0.0019), ((0.048, -0.286, -0.056), (0.044, -0.252, -0.050), 0.0017),
                    ((0.040, -0.200, 0.000), (0.039, -0.150, -0.012), 0.0018), ((0.046, -0.322, 0.002), (0.046, -0.304, -0.016), 0.0020),
                    ((0.044, -0.236, -0.068), (0.040, -0.200, -0.070), 0.0018)):
        E.append(('capsule', a, c, r))
    flesh = b.organic('flesh', E, mat='flesh', res=0.0026, smooth=2, wrinkle=0.0015, wrinkle_scale=95.0)
    cut_each(b, flesh, [mouth_cutter(b, 'mouth')])
    cut_each(b, flesh, [ball(b, 'eye_cut', 0.0092, (0.0490, -0.267, 0.0000), segs=20, n=10)])
    eye = ball(b, 'eye', 0.0066, (0.0375, -0.267, -0.0005), mat='metal', segs=20, n=10)
    glint = ball(b, 'eye_glint', 0.0018, (0.0432, -0.2650, 0.0015), mat='emit', segs=12, n=6)
    obs = [flesh, eye, glint] + [o for o in b.objs if o.name.startswith(('fang', 'lfang'))]
    obs += horns(b, mat='flesh')
    mirror_all(b, obs)


@part(id="maw_jaw_skull", name="Bone Maw", slot="jaw", fits=["maw"], mods=dict(mobility=0.02, loudness=-0.03),
      props=dict(creature=True),
      desc="The same jaw picked clean: a bare ivory skull with empty orbits, open fenestrae and the full set of fangs.")
def maw_jaw_skull(b):
    rng = random.Random(5)
    E = []
    n = 14
    pts = [-0.247 + 0.197 * i / n for i in range(n + 1)]
    for a, c in zip(pts, pts[1:]):
        E.append(('capsule', (0.0300, a, up_z(a) + 0.001), (0.0300, c, up_z(c) + 0.001), up_r(a) * 0.62))
    ys = [-0.236 + 0.182 * i / 10 for i in range(11)]
    for a, c in zip(ys, ys[1:]):
        E.append(('capsule', (0.0280, a, lo_z(a) - 0.001), (0.0280, c, lo_z(c) - 0.001), lo_r(a) * 0.58))
    # nasal ridge, brow, zygomatic arch, cranium, mandible ramus
    E.append(('capsule', (0.0290, -0.226, up_z(-0.226) + 0.012), (0.0290, -0.100, up_z(-0.100) + 0.009), 0.0032))
    E.append(('capsule', (0.0330, -0.300, 0.014), (0.0360, -0.262, 0.013), 0.0062))
    E.append(('capsule', (0.0360, -0.262, 0.013), (0.0320, -0.226, 0.003), 0.0050))
    E.append(('capsule', (0.0345, -0.292, -0.016), (0.0355, -0.238, -0.020), 0.0048))
    E.append(('ball', (0.0270, -0.302, -0.002), 0.0165))
    E.append(('ball', (0.0280, -0.322, 0.011), 0.0120))
    E.append(('capsule', (0.0290, -0.246, -0.036), (0.0300, -0.290, -0.058), 0.0060))
    E.append(('ball', (0.0300, -0.292, -0.060), 0.0080))
    # horn sockets and the struts that tie them into the skull and the mandible
    E.append(('ball', (0.0310, -0.300, 0.016), 0.0150))
    E.append(('ball', (0.0300, -0.298, -0.032), 0.0125))
    E.append(('ball', (0.0320, -0.300, -0.062), 0.0070))
    E.append(('capsule', (0.0290, -0.244, -0.038), (0.0300, -0.298, -0.032), 0.0062))
    E.append(('capsule', (0.0300, -0.298, -0.032), (0.0310, -0.300, 0.012), 0.0055))
    # orbit ring
    for k in range(12):
        a = 2 * math.pi * k / 12
        E.append(('ball', (0.0345, -0.263 + 0.0105 * math.cos(a), -0.001 + 0.0105 * math.sin(a)), 0.0036))
    roots, lows = teeth(b, seed=11, mat='bone')
    for y, zr in roots:
        E.append(('ball', (0.0310, y, zr + 0.0018), 0.0036 * rng.uniform(0.9, 1.1)))
    skull = b.organic('skull', E, mat='bone', res=0.0024, smooth=2, wrinkle=0.0004, wrinkle_scale=160.0)
    cut_each(b, skull, [mouth_cutter(b, 'mouth', shrink=0.0008)])
    cut_each(b, skull, [ball(b, 'orbit_cut', 0.0082, (0.0405, -0.263, -0.001), segs=20, n=10)])
    cut_each(b, skull, [turned(b.stadium('fen_a', 0.020, 0.0075, 0.020, (0, 0, 0), long='Y', deep='X'), (0.040, -0.304, -0.012), (12, 0, 0))])
    cut_each(b, skull, [turned(b.stadium('fen_b', 0.016, 0.0055, 0.020, (0, 0, 0), long='Y', deep='X'), (0.037, -0.209, up_z(-0.209) + 0.010), (0, 0, 0))])
    cut_each(b, skull, [turned(b.stadium('fen_c', 0.014, 0.0050, 0.020, (0, 0, 0), long='Y', deep='X'), (0.037, -0.180, up_z(-0.180) + 0.009), (0, 0, 0))])
    eye = ball(b, 'orbit_dark', 0.0068, (0.0290, -0.263, -0.001), mat='rubber', segs=20, n=10)
    obs = [skull, eye] + [o for o in b.objs if o.name.startswith(('fang', 'lfang'))]
    obs += horns(b, mat='bone', scale=0.85)
    mirror_all(b, obs)


@part(id="maw_jaw_plain", name="Plain Flank Armour", slot="jaw", fits=["maw"], mods=dict(mobility=0.04, loudness=-0.05),
      desc="No creature: bolted red armour plates close the flanks over the mechanism for a clean hand-cannon look.")
def maw_jaw_plain(b):
    for sx, ax in ((1, 'X'), (-1, '-X')):
        side = 'right' if sx > 0 else 'left'
        # rear plate over the frame behind the shroud
        b.profile('rear_pl%d' % sx, [(-0.352, -0.074), (-0.352, 0.022), (-0.340, 0.032), (-0.262, 0.032), (-0.250, 0.018),
                                     (-0.236, -0.020), (-0.236, -0.060), (-0.252, -0.074)], 0.0060, loc=(sx * 0.0236, 0, 0),
                  mat='lacquer', round=0.0024, bevel=0.0006)
        # long lower plate closing the mouth
        b.profile('low_pl%d' % sx, [(-0.240, -0.022), (-0.150, -0.030), (-0.058, -0.040), (-0.058, -0.066), (-0.240, -0.066)],
                  0.0060, loc=(sx * 0.0236, 0, 0), mat='lacquer', round=0.0024, bevel=0.0006)
        mbox(b, 'seam%d' % sx, [((0.0030, 0.004, 0.040), (sx * 0.0262, -0.236, -0.044))], mat='metal', bevel=0.0006)
        b.profile('trim%d' % sx, [(-0.232, -0.058), (-0.064, -0.058), (-0.064, -0.062), (-0.232, -0.062)], 0.0020,
                  loc=(sx * 0.0272, 0, 0), mat='bare', bevel=0.0003)
        screws(b, 'pl_s%d' % sx, [(sx * 0.0266, y, z) for y, z in ((-0.340, 0.020), (-0.340, -0.062), (-0.262, -0.060),
                                                                   (-0.222, -0.048), (-0.150, -0.048), (-0.076, -0.052))],
               axis=ax, r=0.0026, kind='hex')
        for i in range(4):
            b.box('louver%d_%d' % (sx, i), (0.0024, 0.020, 0.0030), (sx * 0.0268, -0.315, -0.010 - i * 0.008), rot=(0, 0, 0),
                  mat='metal', bevel=0.0006)
        b.text('t_pl%d' % sx, 'MAW', 0.0055, (sx * 0.0267, -0.150, -0.039), side=side, mat='mark')


# ============================================================================ barrels
def front_face(b):
    """Front-face plate below the muzzle ring with stacked bosses, bolts and the small chrome hook."""
    b.loft('ff_plate', [S(0.000, 0.040, 0.070, 0.008, -0.056), S(0.007, 0.036, 0.066, 0.008, -0.056)], mat='metal',
           bevel=0.0010, interp=0)
    for z, r in ((-0.036, 0.0105), (-0.060, 0.0095)):
        b.lathe('boss%d' % int(-z * 1000), [(0.006, r), (0.012, r), (0.014, r * 0.82), (0.0145, r * 0.55)], loc=(0, 0, z),
                axis='Y', mat='metal', segs=32)
        b.tube('boss_ring%d' % int(-z * 1000), r + 0.0012, r - 0.0012, 0.003, (0, 0.009, z), axis='Y', mat='bare', segs=32)
        b.screw('boss_s%d' % int(-z * 1000), (0, 0.0145, z), axis='Y', r=r * 0.42, kind='hex', mat='bare')
    screws(b, 'ff_s', [(sx * 0.0135, 0.007, z) for sx in (1, -1) for z in (-0.026, -0.084)], axis='Y', r=0.0024, kind='torx')
    b.box('hook_mount', (0.012, 0.012, 0.010), (0, 0.010, -0.086), mat='metal', bevel=0.002)
    b.fang('hook', (0, 0.012, -0.090), (0, 0.026, -0.086), 0.0042, bend=(0, 0.004, -0.010), mat='bare', segs=12, rings=8)


@part(id="maw_barrel_std", name="Gnasher Muzzle Ring", slot="barrel", fits=["maw"], mods={},
      desc="Short, thick blackened muzzle ring with the stacked front-face bosses and the chrome sling hook.")
def maw_barrel_std(b):
    ring = b.lathe('ring', [(-0.002, 0.0200), (0.002, 0.0225), (0.004, 0.0238), (0.026, 0.0238), (0.029, 0.0228),
                            (0.0335, 0.0220), (0.0345, 0.0200)], mat='metal', segs=48, bevel=0.0)
    cut_each(b, ring, [b.cyl('bore', 0.0150, 0.060, (0, 0.010, 0), axis='Y', segs=40, bevel=0)])
    b.tube('collar', 0.0215, 0.0150, 0.006, (0, 0.003, 0), axis='Y', mat='bare', segs=48, bevel=0.0003)
    b.tube('band', 0.0244, 0.0225, 0.004, (0, 0.016, 0), axis='Y', mat='bare', segs=48, bevel=0.0003)
    b.tube('liner', 0.0150, 0.0130, 0.060, (0, 0.002, 0), axis='Y', mat='metal', segs=40)
    b.cyl('breech', 0.0132, 0.002, (0, -0.026, 0), axis='Y', mat='rubber', segs=32)
    front_face(b)
    b.fx('muzzle', (0, 0.0345, 0))


@part(id="maw_barrel_flared", name="Blunderbuss Flare", slot="barrel", fits=["maw"],
      mods=dict(spread=0.20, range=-0.20, damage=0.06, adsTime=0.04, mobility=-0.02),
      desc="Wide flared bell mouth: a fatter close-range pattern that hits harder up close but falls off sooner.")
def maw_barrel_flared(b):
    bell = b.lathe('bell', [(-0.002, 0.0200), (0.003, 0.0238), (0.020, 0.0238), (0.030, 0.0250), (0.044, 0.0292),
                            (0.056, 0.0350), (0.061, 0.0362), (0.064, 0.0350)], mat='metal', segs=56, bevel=0.0)
    cut_each(b, bell, [b.lathe('bell_bore', [(-0.010, 0.0150), (0.020, 0.0150), (0.040, 0.0200), (0.058, 0.0300), (0.075, 0.0320)],
                               axis='Y', segs=48)])
    b.tube('collar', 0.0215, 0.0150, 0.006, (0, 0.003, 0), axis='Y', mat='bare', segs=48, bevel=0.0003)
    for y in (0.014, 0.030):
        b.tube('band%d' % int(y * 1000), 0.0250 + (y - 0.014) * 0.06, 0.0228, 0.004, (0, y, 0), axis='Y', mat='bare', segs=48, bevel=0.0003)
    b.tube('liner', 0.0150, 0.0130, 0.050, (0, -0.004, 0), axis='Y', mat='metal', segs=40)
    b.cyl('breech', 0.0132, 0.002, (0, -0.026, 0), axis='Y', mat='rubber', segs=32)
    for k in range(6):
        a = math.radians(30 + k * 60)
        b.screw('bell_s%d' % k, (0.0252 * math.cos(a), 0.022, 0.0252 * math.sin(a)), axis='Y', r=0.0018, kind='hex', mat='bare')
    front_face(b)
    b.fx('muzzle', (0, 0.064, 0))


# ============================================================================ lower bodies (tube magazines)
def shell(b, i, y_head, z, L=0.034):
    node = 'round_%d' % i
    b.cyl('hull%d' % i, 0.0104, L - 0.006, (0, y_head + 0.006 + (L - 0.006) / 2, z), axis='Y', mat='lacquer', segs=24, bevel=0.0004, node=node)
    b.cyl('head%d' % i, 0.0108, 0.006, (0, y_head + 0.003, z), axis='Y', mat='brass', segs=24, bevel=0.0005, node=node)


def lower_body(b, deep=False):
    """Chrome-black ribbed lower body. Local origin = top centre (receiver magazine socket); extends -Z."""
    bot = -0.090 if deep else -0.066
    front = 0.130 if deep else 0.118
    # outline: rounded nose, flat belly, then a raked heel that drops below the trigger guard, with a square notch
    # between the heel and the receiver
    body = b.profile('lower', [(-0.112, 0.0), (front - 0.018, 0.0), (front - 0.006, -0.006), (front, -0.020), (front, bot + 0.016),
                               (front - 0.008, bot + 0.004), (front - 0.020, bot), (-0.096, bot), (-0.150, bot - 0.014),
                               (-0.178, bot - 0.020), (-0.192, bot - 0.014), (-0.166, -0.046), (-0.122, -0.046), (-0.122, -0.010),
                               (-0.112, 0.0)], 0.046, mat='metal', round=0.010, bevel=0.0008)
    tubes = [-0.030] + ([-0.060] if deep else [])
    for z in tubes:
        cut_each(b, body, [b.cyl('tube_bore%d' % int(-z * 1000), 0.0114, 0.170, (0, 0.022, z), axis='Y', segs=32, bevel=0)])
        for sx in (1, -1):
            cut_each(b, body, [b.stadium('win%d_%d' % (int(-z * 1000), sx), 0.140, 0.0120, 0.021, (sx * 0.0195, 0.020, z),
                                         long='Y', deep='X')])
    # chrome upper band and trim
    b.loft('band', [S(-0.104, 0.048, 0.019, 0.006, -0.0105), S(front - 0.022, 0.048, 0.019, 0.006, -0.0105),
                    S(front - 0.012, 0.042, 0.016, 0.006, -0.0105)], mat='bare', bevel=0.0006, interp=1)
    b.profile('heel_trim', [(-0.120, -0.046), (-0.164, -0.046), (-0.188, bot - 0.012), (-0.180, bot - 0.016), (-0.158, -0.050),
                            (-0.120, -0.050)], 0.048, mat='bare', bevel=0.0005)
    # ribbed lower flanks
    rib_z = (bot + (tubes[-1] - 0.012)) / 2
    rib_h = (tubes[-1] - 0.013) - (bot + 0.006)
    for sx in (1, -1):
        mbox(b, 'ribs%d' % sx, [((0.0030, 0.0055, rib_h), (sx * 0.0236, -0.066 + i * 0.0105, rib_z)) for i in range(int((front - 0.012 + 0.066) / 0.0105) + 1)],
             mat='metal', bevel=0.0006)
        b.box('rib_rail%d' % sx, (0.0020, front + 0.060, 0.0030), (sx * 0.0236, (front - 0.090) / 2 - 0.006, bot + 0.0045), mat='bare', bevel=0.0004)
        screws(b, 'ls%d' % sx, [(sx * 0.0236, -0.150, bot - 0.004), (sx * 0.0236, -0.100, -0.010)], axis='X' if sx > 0 else '-X', r=0.0024, kind='hex')
    # rounded front end with bolted caps
    for z in tubes:
        b.lathe('cap%d' % int(-z * 1000), [(0.0, 0.0150), (0.006, 0.0150), (0.008, 0.0125), (0.009, 0.0080)], loc=(0, front - 0.002, z),
                axis='Y', mat='bare', segs=36)
        b.screw('cap_s%d' % int(-z * 1000), (0, front + 0.007, z), axis='Y', r=0.0050, kind='hex', mat='metal')
    b.lathe('cap_low', [(0.0, 0.0090), (0.005, 0.0090), (0.007, 0.0060)], loc=(0, front - 0.004, bot + 0.012), axis='Y', mat='metal', segs=28)
    # shells, rearmost first (round_0 feeds next)
    k = 0
    for z in tubes:
        for j in range(5 if not deep else 4):
            shell(b, k, -0.060 + j * 0.035, z)
            k += 1
    b.fx('hand_l', (0, 0.030, bot))
    return k


@part(id="maw_mag_5", name="5-Shell Lower", slot="magazine", fits=["maw"], mods={},
      props=dict(magSize=5, reloadTime=0.6, visibleRounds=5),
      desc="Chrome-black ribbed lower body over a single 5-shell tube, shells visible through the side windows.")
def maw_mag_5(b):
    lower_body(b)


@part(id="maw_mag_8", name="8-Shell Deep Lower", slot="magazine", fits=["maw"], mods=dict(mobility=-0.05, adsTime=0.05),
      props=dict(magSize=8, reloadTime=0.6, visibleRounds=8),
      desc="Deeper, longer lower with twin 4-shell tubes. More shells between reloads, more weight up front.")
def maw_mag_8(b):
    lower_body(b, deep=True)


# ============================================================================ grips
RAKE = 16.0
GRIP_OUT = [(0.000, 0.000), (0.007, -0.003), (0.010, -0.012), (0.003, -0.019), (-0.003, -0.034), (-0.009, -0.058),
            (-0.015, -0.082), (-0.019, -0.098), (-0.017, -0.108), (-0.026, -0.118), (-0.068, -0.118), (-0.088, -0.106),
            (-0.082, -0.096), (-0.070, -0.072), (-0.060, -0.042), (-0.055, -0.020), (-0.060, -0.007), (-0.066, 0.000)]
GRIP_WIN = [(-0.011, -0.026), (-0.022, -0.094), (-0.058, -0.094), (-0.050, -0.026)]


EXTRA_RAKE = 6.0


def grip_hand(b):
    """Lean every primitive back by EXTRA_RAKE about the socket point, then place the hand marker on the grip axis."""
    M = _xf((0, 0, 0), (-EXTRA_RAKE, 0, 0))
    for ob in b.objs:
        ob.matrix_basis = M @ ob.matrix_basis
    p = M @ Vector((0, -0.034, -0.058))
    b.fx('hand_r', tuple(p), rot=(-(RAKE + EXTRA_RAKE), 0, 0))


@part(id="maw_grip_skeletal", name="Skeletal Grip", slot="grip", fits=["maw"], mods={},
      desc="Black skeletal grip with deep horizontal rubber ribs, a red inlay line and a flared angular heel.")
def maw_grip_skeletal(b):
    frame = b.profile('gframe', GRIP_OUT, 0.030, mat='metal', round=0.005, bevel=0.0008)
    cut_each(b, frame, [b.profile('gwin', GRIP_WIN, 0.06, bevel=0)])
    b.profile('gcore', [(-0.012, -0.024), (-0.024, -0.096), (-0.056, -0.096), (-0.048, -0.024)], 0.017, mat='rubber', bevel=0.0006)
    ribs = []
    for i in range(9):
        z = -0.031 + -i * 0.0072
        t = (z + 0.026) / -0.068
        yf = -0.011 - 0.011 * t + 0.001
        yb = -0.050 - 0.008 * t - 0.001
        ribs.append(((0.024, yf - yb, 0.0040), (0, (yf + yb) / 2, z)))
    mbox(b, 'gribs', ribs, mat='rubber', bevel=0.0010)
    for sx in (1, -1):
        b.profile('inlay%d' % sx, [(0.004, -0.008), (-0.002, -0.022), (-0.008, -0.046), (-0.014, -0.074), (-0.018, -0.094),
                                   (-0.0155, -0.095), (-0.0115, -0.074), (-0.0055, -0.046), (0.0005, -0.022), (0.0065, -0.009)],
                  0.0020, loc=(sx * 0.0146, 0, 0), mat='lacquer', bevel=0.0003)
        b.screw('gs%d' % sx, (sx * 0.0150, -0.070, -0.106), axis='X' if sx > 0 else '-X', r=0.0028, kind='hex')
        b.screw('gs_t%d' % sx, (sx * 0.0150, -0.044, -0.010), axis='X' if sx > 0 else '-X', r=0.0024, kind='torx')
    b.box('heel_plate', (0.032, 0.050, 0.004), (0, -0.050, -0.1185), rot=(0, 0, 0), mat='bare', bevel=0.0010)
    grip_hand(b)


@part(id="maw_grip_bone", name="Ossuary Grip", slot="grip", fits=["maw"], mods=dict(recoil=-0.05, adsTime=0.03),
      desc="The same frame wrapped in overlapping bone plates, with a hooked claw spur under the little finger.")
def maw_grip_bone(b):
    b.profile('gframe', GRIP_OUT, 0.026, mat='metal', round=0.004, bevel=0.0008)
    plates = [[(0.006, -0.004), (0.002, -0.020), (-0.008, -0.040), (-0.054, -0.036), (-0.056, -0.010), (-0.050, -0.002)],
              [(-0.004, -0.034), (-0.010, -0.062), (-0.064, -0.064), (-0.058, -0.032)],
              [(-0.010, -0.058), (-0.016, -0.086), (-0.072, -0.090), (-0.064, -0.056)],
              [(-0.016, -0.082), (-0.020, -0.104), (-0.030, -0.114), (-0.066, -0.114), (-0.082, -0.104), (-0.072, -0.082)]]
    for sx in (1, -1):
        for k, pl in enumerate(plates):
            b.profile('bp%d_%d' % (sx, k), pl, 0.0050, loc=(sx * (0.0140 + 0.0006 * k), 0, 0), mat='bone', round=0.0022, bevel=0.0004)
        b.screw('bs%d' % sx, (sx * 0.0175, -0.030, -0.022), axis='X' if sx > 0 else '-X', r=0.0022, kind='slot', mat='bare')
    b.fang('claw', (0, -0.020, -0.104), (0, 0.004, -0.128), 0.0060, bend=(0, -0.006, -0.010), mat='bone', segs=14, rings=10)
    b.fang('spur', (0, 0.006, -0.010), (0, 0.020, -0.020), 0.0040, bend=(0, 0.002, 0.004), mat='bone', segs=12, rings=8)
    b.fang('heel_claw', (0, -0.080, -0.104), (0, -0.098, -0.118), 0.0045, bend=(0, 0.0, 0.006), mat='bone', segs=12, rings=8)
    grip_hand(b)
