"""Carbine platform (group `carbine`): the "Cinder ARC-7", a compact sci-fi carbine.

Signature features: a monolithic upper that runs forward over the barrel as a shroud, a window in the receiver
exposing a copper bolt carrier, a thumbhole skeleton stock with a ribbed strut, a forward-canted box magazine,
a large under-barrel tube module and a spiral-fluted muzzle device.

Receiver datum (origin = bore axis at the FRONT face of the shroud):
    upper rear   y [-0.400, -0.170]  z [-0.021, +0.037]   44 mm wide
    shroud       y [-0.178,  0.000]  z [-0.026, +0.038]   50 mm wide, hollow around the barrel
    top rail     y [-0.392, -0.008]  top surface z = +0.0460
    lower        y [-0.400, -0.150]  z [-0.060, -0.018]   36 mm wide; grip seat flat at z = -0.060
    magwell      canted 14 deg forward, socket (0, -0.205, -0.052)
    bolt window  right side, y [-0.262, -0.148]
    stock        socket (0, -0.400, 0); the stock carries the pistol grip under the receiver's rear
    underbarrel  socket (0, -0.070, -0.026) on the shroud's underside
"""
import math
import bmesh
from mathutils import Vector
from lib import part, _xf

CANT = 14.0          # magazine cant, degrees (bottom forward)
RAIL_TOP = 0.0460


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
        n0 = len(target.data.polygons)
        backup = target.data.copy()
        b.cut(target, c)
        if len(target.data.polygons) == 0:
            print('!! cut deleted', target.name, '- restored')
            old = target.data
            target.data = backup
            import bpy
            bpy.data.meshes.remove(old)
        else:
            import bpy
            bpy.data.meshes.remove(backup)
    return target


def vloft(b, name, secs, loc, rake=0.0, mat='secondary', bevel=0.0008, segs=5, interp=2, node=None):
    """Loft that runs DOWNWARD from `loc`: section y = distance down, w = width (X), h = depth (fore-aft),
    z = fore-aft offset (+ forward). rake > 0 leans the bottom BACK, rake < 0 leans it forward."""
    return b.loft(name, [S(*s) if not isinstance(s, dict) else s for s in secs], loc=loc, rot=(-90 - rake, 0, 0),
                  mat=mat, bevel=bevel, segs=segs, interp=interp, node=node)


def screws(b, name, locs, axis='X', r=0.0022, kind='torx', mat='metal'):
    for i, l in enumerate(locs):
        b.screw('%s%d' % (name, i), l, axis=axis, r=r, kind=kind, mat=mat)


def cartridge(b, i, loc, x=0.0):
    """6.8 mm cartridge lying along +Y, as node round_<i>. loc = centre of the case."""
    node = 'round_%d' % i
    b.cyl('case%d' % i, 0.0052, 0.036, (loc[0] + x, loc[1], loc[2]), axis='Y', mat='brass', segs=16, bevel=0.0003, node=node)
    b.lathe('bul%d' % i, [(0.0, 0.0036), (0.006, 0.0034), (0.013, 0.0016), (0.0145, 0.0006)],
            loc=(loc[0] + x, loc[1] + 0.018, loc[2]), axis='Y', mat='copper', segs=16, node=node)


# ============================================================================ receiver
@part(id="carbine_receiver", name="Cinder ARC-7 Receiver", slot="receiver",
      base=dict(damage=31, fireRate=780, recoil=1.05, spread=1.2, adsTime=0.24, mobility=0.95, range=55,
                velocity=820, loudness=1.0, modes=["auto", "semi"], caliber="6.8 CL",
                **{'class': 'rifle', 'action': 'auto', 'feed': 'mag'}),
      props=dict(platform="CARBINE", boltTravel=0.035),
      desc="Monolithic upper that shrouds the barrel, with a window onto its copper bolt carrier.")
def carbine_receiver(b):
    # ---- upper, rear half (holds the bolt) and the wider shroud
    rear = b.loft('upper', [S(-0.400, 0.042, 0.054, 0.006, 0.010, rt=0.011), S(-0.385, 0.044, 0.058, 0.006, 0.008, rt=0.012),
                            S(-0.172, 0.044, 0.058, 0.006, 0.008, rt=0.012)], bevel=0.0008, interp=0)
    shroud = b.loft('shroud', [S(-0.178, 0.050, 0.064, 0.005, 0.006, rt=0.013), S(-0.040, 0.050, 0.064, 0.005, 0.006, rt=0.013),
                               S(-0.012, 0.046, 0.058, 0.006, 0.006, rt=0.014), S(0.000, 0.040, 0.050, 0.008, 0.006, rt=0.014)],
                    bevel=0.0008, interp=0)
    # hollow the shroud around the barrel and vent it
    cut_each(b, shroud, [b.cyl('bore', 0.0165, 0.21, (0, -0.075, 0.0), axis='Y', segs=24, bevel=0)])
    cut_each(b, shroud, [b.stadium('vent%d' % i, 0.024, 0.0075, 0.08, (0, -0.150 + i * 0.034, 0.020), long='Y', deep='X')
                         for i in range(4)])
    cut_each(b, shroud, [b.stadium('ventb%d' % i, 0.016, 0.006, 0.08, (0, -0.133 + i * 0.034, -0.012), long='Y', deep='X')
                         for i in range(3)])
    # bolt window: a deep pocket in the right side
    cut_each(b, rear, [b.box('win', (0.040, 0.114, 0.030), (0.016, -0.205, 0.008), bevel=0)])
    mbox(b, 'win_rim', [((0.0030, 0.122, 0.0035), (0.0225, -0.205, 0.0245)), ((0.0030, 0.122, 0.0035), (0.0225, -0.205, -0.0085)),
                        ((0.0030, 0.0035, 0.033), (0.0225, -0.2635, 0.008)), ((0.0030, 0.0035, 0.033), (0.0225, -0.1465, 0.008))],
         mat='metal', bevel=0.0006)
    # the copper carrier and steel bolt, visible through the window (reciprocates)
    b.cyl('carrier', 0.0125, 0.070, (0.007, -0.222, 0.008), axis='Y', mat='copper', segs=28, bevel=0.0012, node='anim_bolt')
    for i in range(3):
        b.tube('carrier_ring%d' % i, 0.0134, 0.0120, 0.004, (0.007, -0.246 + i * 0.022, 0.008), axis='Y', mat='brass', segs=28,
               bevel=0.0004, node='anim_bolt')
    b.cyl('bolt', 0.0085, 0.030, (0.007, -0.172, 0.008), axis='Y', mat='bare', segs=20, bevel=0.0008, node='anim_bolt')
    b.cyl('bolt_neck', 0.0060, 0.012, (0.007, -0.153, 0.008), axis='Y', mat='bare', segs=16, bevel=0.0005, node='anim_bolt')
    b.box('charge', (0.012, 0.012, 0.007), (0.0245, -0.232, 0.008), mat='metal', bevel=0.0015, node='anim_bolt')

    # ---- top rail with fixed low sights at each end
    b.rail('top_rail', 0.384, (0, -0.392, RAIL_TOP - 0.0095))
    for tag, y in (('rs', -0.376), ('fs', -0.028)):
        b.loft(tag + '_base', [S(y - 0.013, 0.026, 0.008, 0.002, RAIL_TOP + 0.004), S(y + 0.013, 0.026, 0.008, 0.002, RAIL_TOP + 0.004)],
               mat='metal', bevel=0.0006, interp=0)
        mbox(b, tag + '_ears', [((0.004, 0.016, 0.014), (sx * 0.0095, y, RAIL_TOP + 0.014)) for sx in (-1, 1)], mat='metal', bevel=0.001)
        if tag == 'rs':
            ap = b.box('rs_ap', (0.013, 0.004, 0.012), (0, y, RAIL_TOP + 0.014), mat='metal', bevel=0.0008)
            cut_each(b, ap, [b.cyl('rs_hole', 0.0022, 0.02, (0, y, RAIL_TOP + 0.0165), axis='Y', segs=12, bevel=0)])
        else:
            b.box('fs_post', (0.0024, 0.0024, 0.012), (0, y, RAIL_TOP + 0.014), mat='metal', bevel=0.0004)
        screws(b, tag + '_s', [(0.0131, y, RAIL_TOP + 0.004)], axis='X', r=0.0022)

    # ---- layered armour plates and bolt-on panels
    b.profile('plate_l', [(-0.392, -0.012), (-0.392, 0.026), (-0.300, 0.030), (-0.190, 0.030), (-0.180, 0.020), (-0.180, -0.012)],
              0.0030, loc=(-0.0228, 0, 0), mat='primary', bevel=0.0007)
    b.profile('plate_r1', [(-0.392, -0.012), (-0.392, 0.026), (-0.340, 0.030), (-0.275, 0.030), (-0.275, -0.012)],
              0.0030, loc=(0.0228, 0, 0), mat='primary', bevel=0.0007)
    for sx in (-1, 1):
        b.profile('sh_plate%d' % sx, [(-0.172, -0.020), (-0.172, 0.006), (-0.150, 0.006), (-0.142, -0.002), (-0.050, -0.002),
                                      (-0.040, -0.012), (-0.040, -0.020)], 0.0030, loc=(sx * 0.0258, 0, 0), mat='primary', bevel=0.0007)
        b.profile('sh_strip%d' % sx, [(-0.170, 0.024), (-0.170, 0.031), (-0.046, 0.031), (-0.052, 0.024)], 0.0026,
                  loc=(sx * 0.0256, 0, 0), mat='metal', bevel=0.0006)
        screws(b, 'sh_s%d' % sx, [(sx * 0.0272, -0.164, -0.012)], axis='X' if sx > 0 else '-X')
        b.box('nose_block%d' % sx, (0.006, 0.030, 0.020), (sx * 0.0225, -0.024, 0.016), mat='metal', bevel=0.002)
    screws(b, 'pl_l', [(-0.0243, y, z) for y, z in ((-0.384, 0.020), (-0.188, -0.006))], axis='-X')
    screws(b, 'pl_r', [(0.0243, y, z) for y, z in ((-0.384, 0.020), (-0.282, -0.006))], axis='X')
    b.box('badge', (0.0012, 0.030, 0.012), (0.0249, -0.330, 0.012), mat='bare', bevel=0.0004)
    b.box('deflector', (0.007, 0.016, 0.012), (0.0240, -0.136, 0.014), rot=(0, 0, 18), mat='metal', bevel=0.002)
    b.loft('rear_cap', [S(-0.406, 0.036, 0.046, 0.008, 0.010), S(-0.399, 0.042, 0.054, 0.008, 0.010)], mat='metal', bevel=0.0008, interp=0)

    # ---- lower: grip seat, trigger housing and the forward-canted magwell
    lower = b.profile('lower', [(-0.400, -0.018), (-0.400, -0.060), (-0.252, -0.060), (-0.246, -0.094), (-0.153, -0.094),
                                (-0.163, -0.050), (-0.148, -0.030), (-0.148, -0.018)], 0.036, round=0.004, bevel=0.0008)
    ax = Vector((0, math.sin(math.radians(CANT)), -math.cos(math.radians(CANT))))
    wc = Vector((0, -0.205, -0.052)) + ax * 0.022
    cut_each(b, lower, [b.box('well', (0.0285, 0.0650, 0.090), tuple(wc), rot=(CANT, 0, 0), bevel=0)])
    # flared magwell mouth
    mouth = b.loft('mouth', [S(0.000, 0.040, 0.076, 0.005), S(0.010, 0.043, 0.080, 0.006)],
                   loc=tuple(Vector((0, -0.205, -0.052)) + ax * 0.034), rot=(-90 + CANT, 0, 0), mat='primary', bevel=0.0008, interp=0)
    cut_each(b, mouth, [b.box('well2', (0.0285, 0.0650, 0.090), tuple(wc), rot=(CANT, 0, 0), bevel=0)])
    for sx in (-1, 1):
        b.profile('lw_panel%d' % sx, [(-0.392, -0.026), (-0.392, -0.054), (-0.262, -0.054), (-0.262, -0.040), (-0.300, -0.026)],
                  0.0024, loc=(sx * 0.0185, 0, 0), mat='metal', bevel=0.0006)
        mbox(b, 'well_ribs%d' % sx, [((0.0020, 0.0040, 0.030), (sx * 0.0186, -0.232 + i * 0.012 + 0.006, -0.074), (CANT, 0, 0))
                                      for i in range(6)], mat='primary', bevel=0.0006)
    # trigger guard and trigger
    b.profile('guard', [(-0.332, -0.060), (-0.332, -0.096), (-0.326, -0.101), (-0.262, -0.101), (-0.247, -0.082), (-0.252, -0.078),
                        (-0.265, -0.095), (-0.322, -0.095), (-0.326, -0.091), (-0.326, -0.060)], 0.015, mat='primary', bevel=0.0012)
    b.profile('trigger', [(-0.296, -0.060), (-0.290, -0.060), (-0.287, -0.074), (-0.283, -0.086), (-0.287, -0.087), (-0.292, -0.076)],
              0.006, mat='bare', bevel=0.0010)
    # controls
    for sx in (-1, 1):
        b.cyl('sel_hub%d' % sx, 0.0055, 0.004, (sx * 0.0198, -0.318, -0.036), axis='X', mat='metal', segs=20, bevel=0.0008)
        b.box('sel_lever%d' % sx, (0.003, 0.018, 0.005), (sx * 0.0218, -0.326, -0.034), rot=(-22, 0, 0), mat='metal', bevel=0.0012)
        b.cyl('pin_a%d' % sx, 0.0030, 0.003, (sx * 0.0190, -0.272, -0.030), axis='X', mat='bare', segs=14, bevel=0.0005)
        b.cyl('pin_b%d' % sx, 0.0030, 0.003, (sx * 0.0190, -0.170, -0.026), axis='X', mat='bare', segs=14, bevel=0.0005)
    b.box('sel_mark_s', (0.0008, 0.0026, 0.0026), (0.0183, -0.336, -0.026), mat='mark', bevel=0)
    b.box('sel_mark_f', (0.0008, 0.0026, 0.0026), (0.0183, -0.304, -0.026), mat='accent', bevel=0)
    b.box('rel_fence', (0.0030, 0.020, 0.016), (0.0190, -0.256, -0.046), mat='primary', bevel=0.0012)
    b.cyl('rel_btn', 0.0048, 0.004, (0.0212, -0.256, -0.046), axis='X', mat='metal', segs=16, bevel=0.001)
    b.box('bolt_catch', (0.0030, 0.010, 0.020), (-0.0192, -0.250, -0.040), mat='metal', bevel=0.0012)
    cut_each(b, lower, [b.cyl('qd', 0.0055, 0.012, (0.018, -0.386, -0.040), axis='X', segs=16, bevel=0)])

    # ---- markings (fictional)
    b.text('t_name', 'CINDER ARC-7', 0.0052, (-0.0244, -0.292, 0.012), side='left')
    b.text('t_sn', '6.8 CL  07-419', 0.0026, (0.0256, -0.330, 0.012), side='right', mat='secondary')
    b.text('t_sh', 'ARC-7', 0.0040, (0.0274, -0.128, -0.011), side='right')

    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['carbine'], default='carbine_barrel_short')
    b.socket('stock', (0, -0.400, 0), slot='stock', tags=['carbine'], default='carbine_stock_thumbhole')
    b.socket('magazine', (0, -0.205, -0.052), slot='magazine', rot=(CANT, 0, 0), tags=['carbine'], default='carbine_mag_30')
    b.socket('underbarrel', (0, -0.070, -0.026), slot='underbarrel', tags=['carbine'], default='carbine_ub_launcher',
             label='Under-barrel')
    b.socket('optic', (0, -0.215, RAIL_TOP), slot='optic', tags=['pic'], default='opt_tube_dot')
    b.socket('rail_left', (-0.0273, -0.095, -0.011), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (0.0273, -0.095, -0.011), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.fx('eject', (0.024, -0.170, 0.012))
    b.fx('sight', (0, -0.376, RAIL_TOP + 0.0165))
    b.fx('hand_l', (0, -0.070, -0.054))


# ============================================================================ barrels
def make_barrel(b, L, r=0.0095, heavy=False):
    b.lathe('barrel', [(-0.060, 0.0115), (0.004, 0.0115), (0.006, 0.0132), (0.018, 0.0132), (0.020, r), (L - 0.018, r),
                       (L - 0.016, 0.0085), (L, 0.0085)], axis='Y', mat='metal', segs=28, bevel=0.0004)
    body = b.objs[-1]
    cut_each(b, body, [b.cyl('crown', 0.0036, 0.02, (0, L, 0), axis='Y', segs=14, bevel=0)])
    # barrel nut with wrench flats
    nut = b.cyl('nut', 0.0150, 0.010, (0, 0.012, 0), axis='Y', mat='bare', segs=12, bevel=0.0008)
    if heavy:
        cut_each(b, body, [b.box('flute%d' % i, (0.0045, L - 0.052, 0.006),
                                 (math.cos(math.radians(a)) * (r + 0.0012), 0.020 + (L - 0.038) / 2, -math.sin(math.radians(a)) * (r + 0.0012)),
                                 rot=(0, a, 0), bevel=0) for i, a in enumerate(range(0, 360, 60))])
    else:
        for i in range(2):
            b.tube('band%d' % i, r + 0.0012, r - 0.0002, 0.004, (0, 0.028 + i * 0.008, 0), axis='Y', mat='bare', segs=28, bevel=0.0004)
    b.socket('muzzle', (0, L, 0), slot='muzzle', tags=['thread'], default='carbine_mz_helix' if not heavy else 'carbine_mz_block')
    b.fx('muzzle', (0, L, 0))


@part(id="carbine_barrel_short", name="Short Barrel", slot="barrel", fits=["carbine"], mods={},
      desc="Stub barrel that barely clears the shroud. The baseline.")
def carbine_barrel_short(b):
    make_barrel(b, 0.038)


@part(id="carbine_barrel_long", name="Long Barrel", slot="barrel", fits=["carbine"],
      mods=dict(range=0.22, velocity=0.08, spread=-0.10, mobility=-0.05, adsTime=0.06),
      desc="Adds reach and velocity at a cost in handling.")
def carbine_barrel_long(b):
    make_barrel(b, 0.160)


@part(id="carbine_barrel_heavy", name="Heavy Fluted Barrel", slot="barrel", fits=["carbine"],
      mods=dict(range=0.12, recoil=-0.08, spread=-0.14, mobility=-0.08, adsTime=0.08),
      desc="Thick fluted profile that soaks up heat and recoil.")
def carbine_barrel_heavy(b):
    make_barrel(b, 0.115, r=0.0122, heavy=True)


# ============================================================================ muzzle devices
@part(id="carbine_mz_helix", name="Helix Flash Suppressor", slot="muzzle", fits=["thread"],
      mods=dict(recoil=-0.05, loudness=0.04, mobility=-0.01), props=dict(suppressed=False, flash=0.5),
      desc="Spiral-fluted device that twists the blast and breaks up the flash.")
def carbine_mz_helix(b):
    L = 0.082
    b.lathe('body', [(0.0, 0.0125), (0.011, 0.0125), (0.013, 0.0112), (0.016, 0.0112), (0.018, 0.0122), (L - 0.010, 0.0122),
                     (L - 0.008, 0.0112), (L - 0.004, 0.0112), (L - 0.002, 0.0125), (L, 0.0118)], axis='Y', mat='bare', segs=30, bevel=0.0003)
    body = b.objs[-1]
    cut_each(b, body, [b.cyl('bore', 0.0048, L + 0.02, (0, L / 2, 0), axis='Y', segs=16, bevel=0)])
    # six helical flutes: slots tilted across the axis, stepped round the circumference
    cuts = []
    for h in range(4):
        for k in range(8):
            a = h * 90 + k * 22.0
            ra = math.radians(a)
            cuts.append(b.box('fl%d_%d' % (h, k), (0.0062, 0.0115, 0.0042),
                              (math.cos(ra) * 0.0128, 0.022 + k * 0.0064, -math.sin(ra) * 0.0128), rot=(-37, a, 0), bevel=0))
    cut_each(b, body, cuts)
    b.tube('collar', 0.0134, 0.0118, 0.006, (0, 0.006, 0), axis='Y', mat='metal', segs=12, bevel=0.0005)
    b.fx('muzzle', (0, L, 0))


@part(id="carbine_mz_block", name="Block Compensator", slot="muzzle", fits=["thread"],
      mods=dict(recoil=-0.14, loudness=0.18, adsTime=0.02), props=dict(suppressed=False, flash=0.85),
      desc="Slab-sided brake with twin side ports. Tames climb, loud for everyone nearby.")
def carbine_mz_block(b):
    L = 0.068
    body = b.loft('body', [S(0.000, 0.025, 0.025, 0.012), S(0.012, 0.025, 0.025, 0.012), S(0.016, 0.030, 0.027, 0.005),
                           S(L - 0.006, 0.030, 0.027, 0.005), S(L, 0.026, 0.023, 0.005)], mat='metal', bevel=0.0006, interp=0)
    cut_each(b, body, [b.cyl('bore', 0.0050, L + 0.02, (0, L / 2, 0), axis='Y', segs=16, bevel=0)])
    cut_each(b, body, [b.stadium('port%d' % i, 0.016, 0.0085, 0.05, (0, 0.027 + i * 0.019, 0.0), long='Z', deep='X') for i in range(2)])
    cut_each(b, body, [b.stadium('top%d' % i, 0.010, 0.0045, 0.02, (0, 0.027 + i * 0.019, 0.012), long='X', deep='Z') for i in range(2)])
    b.screw('set', (0, 0.006, 0.0125), axis='Z', r=0.0022, kind='hex')
    b.fx('muzzle', (0, L, 0))


# ============================================================================ stocks (carry the pistol grip)
GRIP_TOP = Vector((0, 0.040, -0.060))    # stock-local: centre of the grip's top, under the receiver's rear
GRIP_RAKE = 17.0


def grip(b, slim=False):
    """Pistol grip hanging from the receiver's grip seat, raked back."""
    w = 0.027 if slim else 0.030
    g = vloft(b, 'grip', [(0.000, w + 0.002, 0.050, 0.008), (0.012, w, 0.044, 0.010), (0.045, w + 0.003, 0.046, 0.012),
                          (0.080, w + 0.001, 0.047, 0.011), (0.098, w + 0.004, 0.052, 0.009)],
              tuple(GRIP_TOP), rake=GRIP_RAKE, mat='secondary')
    # finger shelf and palm ribs
    d = Vector((0, -math.sin(math.radians(GRIP_RAKE)), -math.cos(math.radians(GRIP_RAKE))))
    f = Vector((0, math.cos(math.radians(GRIP_RAKE)), -math.sin(math.radians(GRIP_RAKE))))
    for sx in (-1, 1):
        mbox(b, 'grip_ribs%d' % sx, [((0.0022, 0.030, 0.0036), tuple(GRIP_TOP + d * (0.026 + i * 0.0085) + Vector((sx * (w / 2 + 0.0012), 0, 0))),
                                      (-GRIP_RAKE, 0, 0)) for i in range(8)], mat='rubber', bevel=0.0008)
    b.box('grip_cap', (w + 0.006, 0.054, 0.006), tuple(GRIP_TOP + d * 0.100), rot=(-GRIP_RAKE, 0, 0), mat='metal', bevel=0.002)
    b.fx('hand_r', tuple(GRIP_TOP + d * 0.050), rot=(-GRIP_RAKE, 0, 0))
    return GRIP_TOP + d * 0.100, d, f


def neck(b, mat='primary'):
    """Block that joins the stock to the receiver's rear face."""
    b.loft('neck', [S(0.000, 0.040, 0.050, 0.008, 0.010), S(-0.014, 0.038, 0.050, 0.008, 0.008), S(-0.030, 0.034, 0.046, 0.009, 0.004)],
           mat=mat, bevel=0.0008, interp=1)
    screws(b, 'neck_s', [(0.0192, -0.010, 0.020), (0.0192, -0.010, -0.006)], axis='X')
    screws(b, 'neck_sl', [(-0.0192, -0.010, 0.020), (-0.0192, -0.010, -0.006)], axis='-X')


@part(id="carbine_stock_thumbhole", name="Thumbhole Strut Stock", slot="stock", fits=["carbine"], mods={},
      desc="Skeleton stock whose grip is tied to the butt by a ribbed diagonal strut.")
def carbine_stock_thumbhole(b):
    neck(b)
    heel, d, f = grip(b)
    # deep stock body with a cheek rest, a boxy rear housing, and the butt
    b.loft('beam', [S(-0.020, 0.036, 0.048, 0.009, 0.006), S(-0.080, 0.034, 0.044, 0.010, 0.010), S(-0.186, 0.036, 0.052, 0.010, 0.006)],
           mat='primary', bevel=0.0008, interp=2)
    b.loft('cheek', [S(-0.046, 0.032, 0.010, 0.004, 0.036), S(-0.172, 0.032, 0.010, 0.004, 0.036)], mat='rubber', bevel=0.0006, interp=0)
    b.loft('housing', [S(-0.120, 0.040, 0.040, 0.005, -0.004), S(-0.186, 0.040, 0.044, 0.005, -0.006)], mat='metal', bevel=0.0008, interp=0)
    for sx in (-1, 1):
        b.profile('hs_plate%d' % sx, [(-0.126, -0.018), (-0.126, 0.008), (-0.150, 0.008), (-0.158, 0.000), (-0.180, 0.000), (-0.180, -0.018)],
                  0.0024, loc=(sx * 0.0206, 0, 0), mat='primary', bevel=0.0006)
        b.cyl('hs_qd%d' % sx, 0.0050, 0.003, (sx * 0.0205, -0.168, 0.010), axis='X', mat='bare', segs=16, bevel=0.0006)
        mbox(b, 'beam_slots%d' % sx, [((0.0020, 0.012, 0.0040), (sx * 0.0178, -0.050 - i * 0.018, 0.004)) for i in range(4)],
             mat='metal', bevel=0.0008)
    b.profile('butt', [(-0.186, 0.038), (-0.186, -0.078), (-0.196, -0.084), (-0.208, -0.084), (-0.208, 0.040), (-0.196, 0.042)],
              0.040, mat='primary', round=0.005, bevel=0.0008)
    b.profile('pad', [(-0.206, 0.038), (-0.206, -0.082), (-0.216, -0.078), (-0.216, 0.034)], 0.038, mat='rubber', round=0.005, bevel=0.0008)
    mbox(b, 'pad_grooves', [((0.040, 0.0016, 0.0030), (0, -0.2165, -0.070 + i * 0.012)) for i in range(9)], mat='rubber', bevel=0.0005)
    # web from the grip's rear up to the body (closes the thumbhole at the front)
    b.profile('web', [(0.016, -0.060), (-0.006, -0.060), (-0.034, -0.016), (-0.034, 0.000), (0.000, 0.000), (0.000, -0.020)], 0.028,
              mat='primary', round=0.004, bevel=0.0008)
    # the ribbed strut: from the grip's heel UP to the lower butt
    a = Vector((0, heel.y - 0.004, heel.z + 0.014)); c = Vector((0, -0.192, -0.062))
    u = (c - a).normalized()
    ln = (c - a).length
    mid = (a + c) / 2
    tilt = math.degrees(math.atan2(u.z, u.y))                      # rotation about X taking +Y onto the strut direction
    b.box('strut', (0.026, ln + 0.016, 0.030), tuple(mid), rot=(tilt, 0, 0), mat='primary', bevel=0.004)
    nrm = Vector((0, -u.z, u.y))
    if nrm.z > 0:
        nrm = -nrm                                                 # outward = below / behind the strut
    mbox(b, 'strut_ribs', [((0.030, 0.0050, 0.012), tuple(a + u * (0.020 + i * 0.0105) + nrm * 0.015), (tilt, 0, 0))
                           for i in range(int((ln - 0.034) / 0.0105))], mat='secondary', bevel=0.0012)
    b.cyl('strut_pin', 0.0048, 0.032, tuple(a + u * 0.004), axis='X', mat='bare', segs=16, bevel=0.0008)
    b.cyl('butt_pin', 0.0048, 0.044, (0, -0.196, -0.064), axis='X', mat='bare', segs=16, bevel=0.0008)
    cut_each(b, [o for o in b.objs if o.name == 'butt'][0],
             [b.stadium('sling', 0.020, 0.006, 0.06, (0, -0.197, 0.014), long='Z', deep='X')])
    b.text('t', 'ARC', 0.0040, (0.0212, -0.150, -0.009), side='right', mat='secondary')


@part(id="carbine_stock_skeleton", name="Open Frame Stock", slot="stock", fits=["carbine"],
      mods=dict(recoil=0.08, mobility=0.04, adsTime=-0.05),
      desc="Two slim rails and a butt plate. Lighter and quicker, kicks more.")
def carbine_stock_skeleton(b):
    neck(b, mat='metal')
    grip(b, slim=True)
    for z, x in ((0.022, 0.0), (-0.012, 0.0)):
        b.cyl('rod%d' % int(z * 1000), 0.0075, 0.168, (x, -0.108, z), axis='Y', mat='metal', segs=20, bevel=0.0008)
    for y in (-0.070, -0.130):
        b.loft('brace%d' % int(-y * 1000), [S(y - 0.006, 0.018, 0.050, 0.006, 0.005), S(y + 0.006, 0.018, 0.050, 0.006, 0.005)],
               mat='primary', bevel=0.0008, interp=0)
    b.profile('butt', [(-0.186, 0.036), (-0.186, -0.080), (-0.194, -0.086), (-0.204, -0.086), (-0.204, 0.038), (-0.194, 0.040)],
              0.034, mat='primary', round=0.005, bevel=0.0008)
    cut_each(b, b.objs[-1], [b.stadium('win', 0.060, 0.016, 0.06, (0, -0.195, -0.044), long='Z', deep='X')])
    b.profile('pad', [(-0.202, 0.036), (-0.202, -0.084), (-0.212, -0.080), (-0.212, 0.032)], 0.032, mat='rubber', round=0.005, bevel=0.0008)
    b.loft('cheek', [S(-0.060, 0.028, 0.008, 0.003, 0.033), S(-0.160, 0.028, 0.008, 0.003, 0.033)], mat='rubber', bevel=0.0006, interp=0)
    b.profile('web', [(0.014, -0.060), (-0.002, -0.060), (-0.026, -0.022), (-0.026, -0.004), (0.000, -0.004), (0.000, -0.020)], 0.022,
              mat='primary', round=0.003, bevel=0.0008)


@part(id="carbine_stock_compact", name="Compact Brace", slot="stock", fits=["carbine"],
      mods=dict(recoil=0.18, spread=0.08, mobility=0.08, adsTime=-0.10),
      desc="Stubby brace for tight spaces. Fastest handling, least control.")
def carbine_stock_compact(b):
    neck(b)
    grip(b)
    b.loft('stub', [S(-0.020, 0.034, 0.044, 0.010, 0.006), S(-0.080, 0.032, 0.040, 0.011, 0.006)], mat='primary', bevel=0.0008, interp=1)
    b.profile('butt', [(-0.080, 0.034), (-0.080, -0.050), (-0.088, -0.056), (-0.098, -0.056), (-0.098, 0.036), (-0.088, 0.038)],
              0.038, mat='primary', round=0.005, bevel=0.0008)
    b.profile('pad', [(-0.096, 0.034), (-0.096, -0.054), (-0.106, -0.050), (-0.106, 0.030)], 0.036, mat='rubber', round=0.005, bevel=0.0008)
    b.profile('web', [(0.014, -0.060), (-0.004, -0.060), (-0.030, -0.018), (-0.030, 0.000), (0.000, 0.000), (0.000, -0.020)], 0.026,
              mat='primary', round=0.004, bevel=0.0008)
    b.cyl('qd', 0.0060, 0.040, (0, -0.060, -0.004), axis='X', mat='bare', segs=16, bevel=0.0008)


# ============================================================================ magazines
def make_mag(b, L, n_vis=2):
    """Boxy polymer magazine. Origin = top centre; body runs straight down (the socket supplies the forward cant)."""
    body = vloft(b, 'body', [(0.000, 0.0245, 0.058, 0.003), (0.044, 0.0245, 0.058, 0.003), (0.048, 0.0300, 0.068, 0.004),
                             (L - 0.022, 0.0300, 0.070, 0.004)], (0, 0, 0), mat='secondary', interp=0)
    cut_each(b, body, [b.box('feed', (0.0185, 0.050, 0.020), (0, 0.002, -0.004), bevel=0)])
    vloft(b, 'base', [(0.000, 0.0320, 0.072, 0.004), (0.006, 0.0380, 0.082, 0.005), (0.022, 0.0390, 0.084, 0.006)],
          (0, 0.001, -(L - 0.024)), mat='primary', interp=0)
    b.box('base_pad', (0.033, 0.076, 0.004), (0, 0.001, -(L - 0.002)), mat='rubber', bevel=0.0015)
    # stiffening ribs and a recessed side panel
    for sx in (-1, 1):
        mbox(b, 'ribs%d' % sx, [((0.0016, 0.052, 0.0040), (sx * 0.0153, 0.006, -(0.060 + i * 0.016))) for i in range(int((L - 0.090) / 0.016) + 1)],
             mat='secondary', bevel=0.0007)
        # hazard stripes down the rear edge
        mbox(b, 'haz%d' % sx, [((0.0012, 0.0100, 0.0046), (sx * 0.0153, -0.026, -(0.058 + i * 0.0085)), (38, 0, 0))
                               for i in range(int((L - 0.088) / 0.0085))], mat='accent', bevel=0.0)
    b.box('spine', (0.016, 0.004, L - 0.075), (0, 0.0365, -(0.048 + (L - 0.075) / 2)), mat='secondary', bevel=0.0012)
    b.box('lip_l', (0.0030, 0.046, 0.004), (-0.0080, 0.002, 0.0005), mat='metal', bevel=0.0008)
    b.box('lip_r', (0.0030, 0.046, 0.004), (0.0080, 0.002, 0.0005), mat='metal', bevel=0.0008)
    for i in range(n_vis):
        cartridge(b, i, (0, -0.004, -0.0035 - i * 0.0085), x=(0.0028 if i % 2 else -0.0028) if i else 0.0)


@part(id="carbine_mag_30", name="30-Round Box Magazine", slot="magazine", fits=["carbine"], mods={},
      props=dict(magSize=30, reloadTime=2.1, visibleRounds=2), desc="Standard polymer box magazine with a flared base.")
def carbine_mag_30(b):
    make_mag(b, 0.150)


@part(id="carbine_mag_20", name="20-Round Short Magazine", slot="magazine", fits=["carbine"],
      mods=dict(mobility=0.03, adsTime=-0.03), props=dict(magSize=20, reloadTime=1.9, visibleRounds=2),
      desc="Short magazine that keeps the carbine compact.")
def carbine_mag_20(b):
    make_mag(b, 0.112)


@part(id="carbine_mag_45", name="45-Round Extended Magazine", slot="magazine", fits=["carbine"],
      mods=dict(mobility=-0.05, adsTime=0.05), props=dict(magSize=45, reloadTime=2.5, visibleRounds=2),
      desc="Long magazine for sustained fire. Heavier and slower to swap.")
def carbine_mag_45(b):
    make_mag(b, 0.198)


# ============================================================================ under-barrel modules
# Origin = top centre, on the shroud's underside. The support hand wraps the module (receiver fx hand_l sits at
# the module's centre line, 28 mm below the origin).
def ub_saddle(b, length=0.110):
    b.loft('saddle', [S(-length / 2, 0.030, 0.010, 0.003, -0.004), S(length / 2, 0.030, 0.010, 0.003, -0.004)], mat='metal', bevel=0.0008, interp=0)
    screws(b, 'sad_s', [(0.0150, y, -0.004) for y in (-length / 2 + 0.010, length / 2 - 0.010)], axis='X')
    screws(b, 'sad_sl', [(-0.0150, y, -0.004) for y in (-length / 2 + 0.010, length / 2 - 0.010)], axis='-X')


@part(id="carbine_ub_launcher", name="Launcher Tube Housing", slot="underbarrel", fits=["carbine"],
      mods=dict(mobility=-0.05, adsTime=0.05, recoil=-0.04),
      desc="Large-bore tube slung under the shroud. Inert housing: adds front weight that steadies the muzzle.")
def carbine_ub_launcher(b):
    ub_saddle(b)
    ZC = -0.030
    b.tube('tube', 0.0240, 0.0195, 0.176, (0, 0.006, ZC), axis='Y', mat='primary', segs=36, bevel=0.0008)
    b.cyl('plug', 0.0196, 0.110, (0, -0.026, ZC), axis='Y', mat='metal', segs=28, bevel=0)          # closes the tube behind the bore
    b.tube('lip', 0.0262, 0.0200, 0.012, (0, 0.089, ZC), axis='Y', mat='metal', segs=36, bevel=0.0012)
    for i, y in enumerate((-0.040, 0.040)):
        b.tube('band%d' % i, 0.0256, 0.0236, 0.014, (0, y, ZC), axis='Y', mat='metal', segs=36, bevel=0.0008)
        b.box('band_lug%d' % i, (0.014, 0.014, 0.010), (0, y, ZC + 0.0245), mat='metal', bevel=0.002)
    # breech block with latch
    b.loft('breech', [S(-0.106, 0.044, 0.046, 0.012, ZC), S(-0.086, 0.050, 0.050, 0.014, ZC), S(-0.078, 0.050, 0.050, 0.014, ZC)],
           mat='primary', bevel=0.0008, interp=0)
    b.box('latch', (0.008, 0.022, 0.012), (0.0255, -0.092, ZC + 0.006), mat='metal', bevel=0.002)
    b.cyl('hinge', 0.0040, 0.040, (0, -0.100, ZC - 0.024), axis='X', mat='bare', segs=14, bevel=0.0008)
    mbox(b, 'flutes', [((0.0020, 0.050, 0.004), (math.sin(math.radians(a)) * 0.0242, 0.000, ZC + math.cos(math.radians(a)) * 0.0242), (0, -a if False else 0, 0))
                       for a in ()], mat='metal')
    b.box('tab', (0.0020, 0.030, 0.012), (0.0245, 0.000, ZC), mat='bare', bevel=0.0006)
    b.text('t', 'UB-40', 0.0040, (0.0256, 0.000, ZC), side='right', mat='secondary')
    b.box('haz', (0.0010, 0.010, 0.006), (0.0242, 0.062, ZC + 0.004), mat='accent', bevel=0)


@part(id="carbine_ub_canister", name="Coolant Canister", slot="underbarrel", fits=["carbine"],
      mods=dict(mobility=-0.03, adsTime=0.03, recoil=-0.02),
      desc="Ribbed canister plumbed into the shroud. Lighter than the launcher housing.")
def carbine_ub_canister(b):
    ub_saddle(b, 0.090)
    ZC = -0.030
    pts = [(-0.076, 0.012), (-0.072, 0.0205), (-0.060, 0.0225)]
    for i in range(7):
        y = -0.056 + i * 0.016
        pts += [(y, 0.0225), (y + 0.002, 0.0245), (y + 0.008, 0.0245), (y + 0.010, 0.0225)]
    pts += [(0.060, 0.0225), (0.070, 0.0205), (0.074, 0.012)]
    b.lathe('can', pts, loc=(0, 0, ZC), axis='Y', mat='primary', segs=32, bevel=0.0004)
    b.cyl('cap_f', 0.0130, 0.010, (0, 0.078, ZC), axis='Y', mat='bare', segs=12, bevel=0.0012)
    b.cyl('cap_r', 0.0150, 0.008, (0, -0.079, ZC), axis='Y', mat='metal', segs=24, bevel=0.0012)
    b.tube('ring', 0.0250, 0.0228, 0.006, (0, 0.063, ZC), axis='Y', mat='accent', segs=32, bevel=0.0006)
    # feed line up into the shroud
    b.cyl('hose_a', 0.0038, 0.030, (0.014, -0.070, ZC + 0.016), axis='Z', mat='rubber', segs=12, bevel=0.0008)
    b.cyl('hose_b', 0.0052, 0.008, (0.014, -0.070, -0.004), axis='Z', mat='bare', segs=12, bevel=0.0008)
    b.box('gauge', (0.003, 0.012, 0.008), (0.0240, 0.030, ZC + 0.004), mat='emit', bevel=0.0008)
    b.box('gauge_fr', (0.002, 0.016, 0.012), (0.0232, 0.030, ZC + 0.004), mat='metal', bevel=0.001)


@part(id="carbine_ub_rail", name="Rail Adaptor Block", slot="underbarrel", fits=["carbine"],
      mods=dict(mobility=-0.01),
      desc="Slim handguard block with a bottom accessory slot for a rail, grip or bipod.")
def carbine_ub_rail(b):
    ZC = -0.016      # top face sits 3 mm into the shroud's rounded underside, so there is no gap
    body = b.loft('body', [S(-0.082, 0.034, 0.030, 0.006, ZC + 0.003), S(-0.070, 0.040, 0.038, 0.008, ZC), S(0.060, 0.040, 0.038, 0.008, ZC),
                           S(0.078, 0.034, 0.030, 0.006, ZC + 0.003)], mat='primary', bevel=0.0008, interp=0)
    cut_each(b, body, [b.stadium('ms%d' % i, 0.030, 0.007, 0.06, (0, -0.045 + i * 0.045, ZC), long='Y', deep='X') for i in range(3)])
    cut_each(b, body, [b.stadium('mb%d' % i, 0.030, 0.007, 0.02, (0, -0.045 + i * 0.045, ZC - 0.019), long='Y', deep='Z') for i in range(3)])
    screws(b, 'ad_s', [(0.0200, y, ZC + 0.012) for y in (-0.060, 0.050)], axis='X')
    screws(b, 'ad_sl', [(-0.0200, y, ZC + 0.012) for y in (-0.060, 0.050)], axis='-X')
    b.socket('rail_bottom', (0, 0.000, ZC - 0.019), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
