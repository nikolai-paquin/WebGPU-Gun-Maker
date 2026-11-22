"""SMG platform: 'Strix 9' compact 9 mm submachine gun / PCC family (fictional).

Receiver layout (receiver space, origin = bore axis at the receiver front face, body to -Y):
    upper  y [-0.250, 0]   z [-0.016, 0.0265], 34 mm wide, top rail top surface z = 0.036
    lower  y [-0.246, -0.006] z [-0.034, -0.012] (magwell down to -0.061), 32 mm wide
    magwell centre y = -0.056 (mag socket z = -0.026 = magwell bottom + 35 mm)
    trigger guard y [-0.083, -0.150], grip socket y = -0.150 on the flat underside z = -0.034
"""
import math
import bmesh
from mathutils import Vector
import lib
from lib import part


# ---------------------------------------------------------------------------- local helpers
def _boxes(b, name, items, mat='primary', bevel=0.0, node=None):
    """Several boxes in ONE mesh (good as a single boolean cutter or a row of ribs).
    items = [(size, loc) | (size, loc, rot)]"""
    bm = bmesh.new()
    for it in items:
        size, loc = it[0], it[1]
        rot = it[2] if len(it) > 2 else (0, 0, 0)
        r = bmesh.ops.create_cube(bm, size=1.0)
        vs = r['verts']
        bmesh.ops.scale(bm, vec=Vector(size), verts=vs)
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot), verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _cyls(b, name, items, axis='X', mat='metal', segs=12, bevel=0.0, node=None):
    """Several cylinders in one mesh. items = [(r, length, loc)]"""
    bm = bmesh.new()
    for it in items:
        r, length, loc = it[0], it[1], it[2]
        rot = it[3] if len(it) > 3 else (0, 0, 0)
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r, radius2=r, depth=length)
        vs = res['verts']
        bmesh.ops.transform(bm, matrix=lib._xf(loc, rot) @ lib._AXIS[axis], verts=vs)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


def _prism(b, name, pts_xz, y0, y1, mat='primary', bevel=0.0012, node=None):
    """Cross-section polygon [(x, z), ...] extruded along +Y from y0 to y1 (tubes, handguards)."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
    f = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    ev = [e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, y1 - y0, 0), verts=ev)
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, bevel, node)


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


MAG_W = 0.0235     # outer width of a stick mag body
MAG_D = 0.036      # outer front-back depth


def _mag_top(b, body):
    """Open the top of a mag body, add feed lips and the follower-side nose cut-out."""
    b.cut(body, b.box('cavity', (0.0175, 0.031, 0.030), (0, 0, -0.010)))
    b.cut(body, b.box('nose', (0.012, 0.008, 0.009), (0, MAG_D / 2, -0.0035)))
    b.box('lip_r', (0.0035, 0.024, 0.0022), (0.0094, -0.002, -0.0012), mat='metal', bevel=0.0006)
    b.box('lip_l', (0.0035, 0.024, 0.0022), (-0.0094, -0.002, -0.0012), mat='metal', bevel=0.0006)


def _stick_mag(b, L, rounds, window=False, holes=()):
    D, W = MAG_D, MAG_W
    pts = [(-D / 2, -0.0025), (D / 2, -0.0025), (D / 2 + 0.0012, -L + 0.012), (D / 2 + 0.0018, -L + 0.007),
           (-D / 2 - 0.0018, -L + 0.007), (-D / 2 - 0.0012, -L + 0.012)]
    body = b.profile('body', pts, W, mat='secondary', bevel=0.0015)
    _mag_top(b, body)
    if window:
        zt, zb = -0.020, -0.168
        b.cut(body, b.box('win', (W + 0.01, 0.021, zt - zb), (0, 0, (zt + zb) / 2)))
        for s in (1, -1):
            b.box('pane%d' % s, (0.0012, 0.0225, zt - zb + 0.002), (s * (W / 2 - 0.0011), 0, (zt + zb) / 2),
                  mat='window', bevel=0.0)
        # round-count ticks beside the window
        ticks = []
        for k in range(0, 33, 4):
            z = -0.0045 - k * 0.0063
            if z < zb:
                break
            ticks.append(((W + 0.0006, 0.002 if k % 8 else 0.0032, 0.0009), (0, -0.0158 if k % 8 else -0.0164, z)))
        _boxes(b, 'ticks', ticks, mat='accent')
    for z in holes:
        b.cut(body, b.cyl('hole', 0.0022, W + 0.01, (0, -0.010, z), axis='X', segs=12))
    # raised side ribs (front/rear spines) and a grip band
    ribs = []
    for y in (0.0125, -0.0125):
        ribs.append(((W + 0.0016, 0.0035, L - 0.07), (0, y, -0.040 - (L - 0.07) / 2)))
    b.cut(body, b.box('catch', (0.010, 0.005, 0.006), (0, -D / 2, -0.030)))      # mag catch notch
    _boxes(b, 'ribs', ribs, mat='secondary', bevel=0.0006)
    # floor plate with finger tab
    b.box('floor', (W + 0.004, D + 0.007, 0.008), (0, 0, -L + 0.004), mat='secondary', bevel=0.002)
    b.box('tab', (W - 0.004, 0.008, 0.006), (0, D / 2 + 0.006, -L + 0.005), mat='secondary', bevel=0.0015)
    b.box('floor_pad', (W - 0.002, D - 0.004, 0.0015), (0, 0, -L - 0.0002), mat='rubber', bevel=0.0005)
    _stack(b, rounds)
    return body


# ---------------------------------------------------------------------------- receiver
@part(id="smg_receiver", name="Strix 9 Receiver", slot="receiver",
      base=dict(damage=24, fireRate=900, recoil=0.8, spread=1.6, adsTime=0.20, mobility=1.0, range=30,
                velocity=380, loudness=1.0, modes=["auto", "semi"], caliber="9mm"),
      desc="Compact 9 mm blowback receiver: full-length top rail, flared magwell ahead of the guard, "
           "ambidextrous controls, left-side non-reciprocating charger.")
def smg_receiver(b):
    # ---- upper receiver
    up = _prism(b, 'upper', [(-0.017, -0.016), (0.017, -0.016), (0.017, 0.019), (0.0115, 0.0265),
                             (-0.0115, 0.0265), (-0.017, 0.019)], -0.250, 0.0, bevel=0.0015)
    # dust-cover hinge rod under the port
    b.cyl('dc_rod', 0.0014, 0.052, (0.0172, -0.062, -0.0055), axis='Y', mat='bare', segs=10)
    b.cut(up, b.box('port', (0.010, 0.046, 0.016), (0.017, -0.062, 0.004)))          # ejection port (right)
    b.cut(up, b.box('ch_slot', (0.006, 0.072, 0.005), (-0.017, -0.050, 0.013)))       # charger slot (left)
    b.cut(up, _boxes(b, 'flutes', [((0.003, 0.092, 0.004), (0.017, -0.146, 0.013)),
                                   ((0.003, 0.092, 0.004), (0.017, -0.146, 0.003)),
                                   ((0.003, 0.092, 0.004), (-0.017, -0.146, 0.013)),
                                   ((0.003, 0.092, 0.004), (-0.017, -0.146, 0.003))]))
    b.cut(up, _boxes(b, 'serr', [((0.002, 0.0018, 0.020), (s * 0.017, -0.205 - i * 0.0045, 0.008))
                                 for s in (1, -1) for i in range(8)]))
    b.rail('top_rail', 0.245, (0, -0.2475, 0.0265))
    # bolt visible in the port (reciprocates)
    b.box('bolt', (0.008, 0.044, 0.013), (0.0095, -0.062, 0.004), mat='bare', bevel=0.0008, node='anim_bolt')
    b.box('extractor', (0.0022, 0.012, 0.003), (0.0137, -0.046, 0.0075), mat='metal', bevel=0.0004,
          node='anim_bolt')
    _boxes(b, 'bolt_serr', [((0.001, 0.0012, 0.009), (0.0138, -0.070 - i * 0.003, 0.003)) for i in range(5)],
           mat='metal', node='anim_bolt')
    # brass deflector behind the port + forward assist-style bump
    b.profile('deflector', [(-0.086, -0.004), (-0.100, -0.004), (-0.100, 0.020), (-0.090, 0.020)], 0.006,
              loc=(0.018, 0, 0), bevel=0.001)
    # left-side charging handle: arm in the slot + folding knob
    b.box('ch_arm', (0.006, 0.010, 0.0045), (-0.0175, -0.020, 0.013), mat='secondary', bevel=0.0008)
    b.box('ch_knob', (0.010, 0.012, 0.011), (-0.024, -0.020, 0.013), mat='secondary', bevel=0.002)
    _boxes(b, 'ch_grip', [((0.0012, 0.0016, 0.010), (-0.0293, -0.0245 + i * 0.003, 0.013)) for i in range(4)],
           mat='secondary')
    # front handguard locking screws + upper panel line
    _cyls(b, 'hg_screws', [(0.0026, 0.0352, (0, -0.008, 0.017)), (0.0026, 0.0352, (0, -0.008, -0.006))],
          mat='metal')
    b.box('panel_line', (0.0345, 0.0012, 0.040), (0, -0.030, 0.006), mat='metal', bevel=0.0)
    # rear end plate + QD sling cup (left) + stock interface block
    b.box('end_plate', (0.036, 0.005, 0.044), (0, -0.2475, 0.005), mat='metal', bevel=0.0012)
    qd = b.cyl('qd', 0.0068, 0.005, (-0.0185, -0.226, -0.004), axis='X', mat='metal', segs=20)
    b.cut(qd, b.cyl('qd_hole', 0.0042, 0.01, (-0.021, -0.226, -0.004), axis='X', segs=16))

    # ---- lower receiver with integrated flared magwell
    lo = b.profile('lower', [(-0.006, -0.012), (-0.244, -0.012), (-0.244, -0.029), (-0.238, -0.034),
                             (-0.083, -0.034), (-0.083, -0.058), (-0.0855, -0.0615), (-0.022, -0.0615),
                             (-0.0245, -0.056), (-0.030, -0.040), (-0.018, -0.024), (-0.006, -0.016)],
                   0.032, bevel=0.0016)
    b.cut(lo, b.box('mw', (0.0245, 0.0375, 0.060), (0, -0.056, -0.032)))               # magwell cavity
    b.cut(lo, _boxes(b, 'mw_grip', [((0.002, 0.030, 0.0016), (sx * 0.016, -0.050, -0.040 - i * 0.0045))
                                    for sx in (1, -1) for i in range(4)]))             # magwell grip grooves
    # magwell flare lip
    b.box('mw_lip', (0.034, 0.068, 0.004), (0, -0.054, -0.0595), mat='primary', bevel=0.0012)
    # trigger guard
    tg = b.profile('guard', [(-0.0835, -0.033), (-0.0835, -0.0645), (-0.138, -0.0645), (-0.150, -0.052),
                             (-0.150, -0.033)], 0.011, bevel=0.0015)
    b.cut(tg, b.profile('guard_in', [(-0.0870, -0.030), (-0.0870, -0.0600), (-0.1365, -0.0600),
                                     (-0.1465, -0.0505), (-0.1465, -0.030)], 0.02))
    # trigger blade
    b.profile('trigger', [(-0.108, -0.033), (-0.1165, -0.033), (-0.1185, -0.042), (-0.1175, -0.050),
                          (-0.1125, -0.0565), (-0.1085, -0.0575), (-0.1105, -0.052), (-0.1115, -0.044),
                          (-0.1085, -0.036)], 0.0055, mat='metal', bevel=0.0007)
    # pins
    _cyls(b, 'pins', [(0.0026, 0.0335, (0, -0.014, -0.020)), (0.0026, 0.0335, (0, -0.232, -0.022)),
                      (0.0018, 0.0332, (0, -0.110, -0.024)), (0.0018, 0.0332, (0, -0.128, -0.024))],
          mat='bare', segs=14)
    # selector (ambi): hub + lever, accent markings on the left
    for s in (1, -1):
        b.cyl('sel_hub%d' % s, 0.0055, 0.0035, (s * 0.0175, -0.170, -0.022), axis='X', mat='metal', segs=18)
        b.box('sel_lever%d' % s, (0.003, 0.016 if s < 0 else 0.010, 0.0045),
              (s * 0.0192, -0.162 if s < 0 else -0.166, -0.022), mat='metal', bevel=0.0008)
    _cyls(b, 'sel_marks', [(0.0012, 0.0007, (-0.0163, -0.160, -0.0145)),
                           (0.0012, 0.0007, (-0.0163, -0.170, -0.0145))], mat='accent', segs=10)
    # mag release (right) with fence, bolt catch (left)
    b.cyl('mag_rel', 0.0045, 0.004, (0.0175, -0.089, -0.024), axis='X', mat='metal', segs=18)
    b.box('mag_fence', (0.003, 0.004, 0.014), (0.0165, -0.0965, -0.024), mat='primary', bevel=0.001)
    b.box('bolt_catch', (0.0035, 0.013, 0.008), (-0.0175, -0.088, -0.021), mat='metal', bevel=0.0008)
    _boxes(b, 'catch_serr', [((0.001, 0.0012, 0.007), (-0.0195, -0.084 - i * 0.0028, -0.021)) for i in range(4)],
           mat='metal')
    # lower panel break + screws near the grip
    b.box('lower_rib', (0.0325, 0.050, 0.003), (0, -0.207, -0.0145), mat='primary', bevel=0.0008)
    _cyls(b, 'rear_screws', [(0.0022, 0.0335, (0, -0.215, -0.026))], mat='metal', segs=12)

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
    pts = [(0, 0.0135), (0.016, 0.0135), (0.017, 0.0112), (0.024, 0.0112), (0.025, 0.0098), (0.040, 0.0098),
           (thr0 - 0.012, 0.0088), (thr0 - 0.011, 0.0080), (thr0, 0.0080)]
    z = thr0
    while z < L - 0.0012:                    # 1/2-28 style thread teeth on a 15 mm tip
        pts += [(z + 0.0004, 0.0071), (z + 0.0008, 0.0075), (z + 0.0012, 0.0075)]
        z += 0.0012
    pts += [(L, 0.0072)]
    bar = b.lathe('barrel', pts, mat='metal', segs=28)
    b.cut(bar, b.cyl('bore', 0.0045, 0.04, (0, L, 0), segs=16))
    # barrel nut notches
    b.cut(bar, _boxes(b, 'nut_notch', [((0.005, 0.010, 0.004),
                                        (0.0135 * math.sin(math.radians(a)), 0.008, 0.0135 * math.cos(math.radians(a))),
                                        (0, a, 0)) for a in range(30, 360, 60)]))
    if flutes:
        y0, y1 = 0.050, thr0 - 0.020
        b.cut(bar, _boxes(b, 'flutes', [((0.0022, y1 - y0, 0.003),
                                          (0.0094 * math.sin(math.radians(a)), (y0 + y1) / 2,
                                           0.0094 * math.cos(math.radians(a))), (0, a, 0))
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
HG_SEC = [(-0.023, 0.018), (-0.016, 0.0265), (0.016, 0.0265), (0.023, 0.018), (0.023, -0.017),
          (0.015, -0.026), (-0.015, -0.026), (-0.023, -0.017)]


def _hg_common(b, L, sec, bore_r=0.0175):
    body = _prism(b, 'hg', sec, 0, L, mat='primary', bevel=0.0015)
    b.cut(body, b.cyl('hg_bore', bore_r, L + 0.01, (0, L / 2, 0), segs=32))
    return body


def _mlok_slots(b, body, L, centres, slot_len):
    cut = []
    for y in centres:
        for s in (1, -1):
            cut.append(((0.012, slot_len, 0.0072), (s * 0.023, y, 0.0)))
        cut.append(((0.0072, slot_len, 0.012), (0, y, -0.026)))
    # small round-ended vent slots on the upper chamfers
    for y in centres:
        for s in (1, -1):
            cut.append(((0.012, slot_len * 0.6, 0.0055), (s * 0.0195, y, 0.0222), (0, -s * 50, 0)))
    b.cut(body, _boxes(b, 'slots', cut))


def _hg_sockets(b, L, side_x, bottom_z, bottom_default=None):
    m = L / 2
    b.socket('rail_bottom', (0, m, bottom_z), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'],
             default=bottom_default)
    b.socket('rail_left', (-side_x, m, 0), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (side_x, m, 0), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.socket('optic_front', (0, L * 0.55, 0.036), slot='optic', tags=['pic'])


def _hg_ends(b, L, sec):
    # rear indexing collar (sits against the receiver face) and front end band
    b.box('rear_band', (0.0465, 0.006, 0.050), (0, 0.003, -0.0005), mat='primary', bevel=0.0015)
    _cyls(b, 'clamp_screws', [(0.0022, 0.0475, (0, 0.009, -0.020))], mat='metal')
    front = _prism(b, 'front_band', [(x * 1.03, z * 1.03 if z < 0 else z) for (x, z) in sec], L - 0.008, L,
                   mat='primary', bevel=0.0015)
    b.cut(front, b.cyl('fb_bore', 0.0175, 0.02, (0, L - 0.004, 0), segs=32))


@part(id="smg_hg_short", name="Strix Short M-LOK Handguard", slot="handguard", fits=["smg"],
      mods=dict(mobility=0.03, adsTime=-0.02, recoil=0.03),
      desc="105 mm slotted handguard for stub-barrel builds.")
def smg_hg_short(b):
    L = 0.105
    body = _hg_common(b, L, HG_SEC)
    _mlok_slots(b, body, L, [L / 2 - 0.030, L / 2, L / 2 + 0.030], 0.022)
    _hg_ends(b, L, HG_SEC)
    b.rail('top_rail', L - 0.004, (0, 0.002, 0.0265))
    _hg_sockets(b, L, 0.023, -0.026)


@part(id="smg_hg_mlok", name="Strix M-LOK Handguard", slot="handguard", fits=["smg"], mods={},
      desc="190 mm free-float octagonal handguard, M-LOK slots at 3, 6 and 9 o'clock, continuous top rail.")
def smg_hg_mlok(b):
    L = 0.190
    body = _hg_common(b, L, HG_SEC)
    _mlok_slots(b, body, L, [L / 2 + k * 0.036 for k in (-2, -1, 0, 1, 2)], 0.027)
    _hg_ends(b, L, HG_SEC)
    b.rail('top_rail', L - 0.004, (0, 0.002, 0.0265))
    # QD sling cup at the front left
    qd = b.cyl('qd', 0.0065, 0.006, (-0.0235, L - 0.022, -0.009), axis='X', mat='metal', segs=20)
    b.cut(qd, b.cyl('qd_hole', 0.004, 0.01, (-0.027, L - 0.022, -0.009), axis='X', segs=16))
    _hg_sockets(b, L, 0.023, -0.026, bottom_default='rail_short')


QUAD_SEC = [(-0.020, 0.020), (-0.0135, 0.0265), (0.0135, 0.0265), (0.020, 0.020), (0.020, -0.0155),
            (0.0135, -0.022), (-0.0135, -0.022), (-0.020, -0.0155)]


@part(id="smg_hg_quad", name="Strix Quad-Rail Handguard", slot="handguard", fits=["smg"],
      mods=dict(mobility=-0.04, adsTime=0.03, recoil=-0.04),
      desc="170 mm handguard with four picatinny rails machined in. Heavy, but everything clamps on.")
def smg_hg_quad(b):
    L = 0.170
    body = _hg_common(b, L, QUAD_SEC, bore_r=0.0165)
    # round vents on the four chamfers
    vents = []
    for i in range(6):
        y = 0.030 + i * 0.022
        for sx, zc, ang in ((1, 0.0232, 45), (-1, 0.0232, -45), (1, -0.0188, 135), (-1, -0.0188, -135)):
            vents.append((0.0026, 0.012, (sx * 0.0168, y, zc), (0, ang, 0)))
    vcut = _cyls(b, 'vents', vents, axis='Z', segs=12)
    b.cut(body, vcut)
    b.box('rear_band', (0.042, 0.006, 0.050), (0, 0.003, 0.002), mat='primary', bevel=0.0015)
    _cyls(b, 'clamp_screws', [(0.0022, 0.0435, (0, 0.009, -0.016))], mat='metal')
    b.rail('top_rail', L - 0.004, (0, 0.002, 0.0265))
    rl = 0.130
    y0 = (L - rl) / 2 + 0.006
    b.rail('rail_b', rl, (0, y0, -0.022), rot=(0, 180, 0))
    b.rail('rail_r', rl, (0.020, y0, 0.0), rot=(0, 90, 0))
    b.rail('rail_l', rl, (-0.020, y0, 0.0), rot=(0, -90, 0))
    # rail-section end caps
    for nm, size, loc in (('cap_b', (0.022, 0.004, 0.006), (0, y0 - 0.002, -0.025)),
                          ('cap_r', (0.006, 0.004, 0.022), (0.023, y0 - 0.002, 0)),
                          ('cap_l', (0.006, 0.004, 0.022), (-0.023, y0 - 0.002, 0))):
        b.box(nm, size, loc, mat='primary', bevel=0.001)
    m = y0 + rl / 2
    b.socket('rail_bottom', (0, m, -0.022 - 0.0095), slot='rail', rot=(0, 180, 0), tags=['mlok', 'bottom'])
    b.socket('rail_left', (-0.020 - 0.0095, m, 0), slot='rail', rot=(0, -90, 0), tags=['mlok', 'side'])
    b.socket('rail_right', (0.020 + 0.0095, m, 0), slot='rail', rot=(0, 90, 0), tags=['mlok', 'side'])
    b.socket('optic_front', (0, L * 0.55, 0.036), slot='optic', tags=['pic'])


# ---------------------------------------------------------------------------- stocks
def _butt_pad(b, y_front, z_top, z_bot, width, thick=0.010):
    yb = y_front - thick
    pad = b.profile('pad', [(y_front, z_top), (yb + 0.002, z_top), (yb, z_top - 0.006), (yb, z_bot + 0.006),
                            (yb + 0.002, z_bot), (y_front, z_bot)], width, mat='rubber', bevel=0.0015)
    b.cut(pad, _boxes(b, 'pad_grooves', [((width + 0.01, 0.003, 0.0018), (0, yb, z_bot + 0.010 + i * 0.008))
                                         for i in range(int((z_top - z_bot - 0.016) / 0.008))]))
    return pad


@part(id="smg_stock_fold", name="Strix Folding Skeleton Stock", slot="stock", fits=["smg"],
      mods=dict(recoil=-0.15, spread=-0.06, adsTime=0.04, mobility=-0.03),
      desc="Side-folding skeleton stock on a steel hinge. Folds right, clear of the ejection port.")
def smg_stock_fold(b):
    # hinge block on the receiver face + knuckle on the right
    b.box('hinge_block', (0.034, 0.014, 0.040), (0, -0.007, 0.003), mat='primary', bevel=0.0018)
    b.cyl('knuckle', 0.0062, 0.044, (0.0135, -0.016, 0.003), axis='Z', mat='metal', segs=20)
    _cyls(b, 'knuckle_caps', [(0.0035, 0.048, (0.0135, -0.016, 0.003))], axis='Z', mat='bare', segs=14)
    b.cyl('release', 0.0045, 0.004, (-0.0185, -0.008, 0.005), axis='X', mat='metal', segs=16)

    def ztop(y):   # inner edge of the top strut
        return 0.010 + (y + 0.030) * (0.006 / -0.160)

    def zbot(y):   # inner edge of the lower strut
        return -0.012 + (y + 0.040) * 0.42

    outer = [(-0.012, 0.019), (-0.050, 0.022), (-0.200, 0.026), (-0.212, 0.031), (-0.222, 0.030),
             (-0.224, -0.082), (-0.214, -0.089), (-0.198, -0.084), (-0.060, -0.026), (-0.012, -0.018)]
    frame = b.profile('frame', outer, 0.022, mat='secondary', bevel=0.0022)
    for (ya, yb) in ((-0.030, -0.108), (-0.120, -0.204)):
        win = [(ya, ztop(ya)), (yb, ztop(yb)), (yb, max(zbot(yb), -0.064)), (ya, zbot(ya))]
        if yb < -0.2:
            win = [(ya, ztop(ya)), (yb + 0.006, ztop(yb)), (yb, ztop(yb) - 0.006), (yb, -0.060),
                   (yb + 0.008, zbot(yb + 0.008)), (ya, zbot(ya))]
        b.cut(frame, b.profile('win', win, 0.05))
    # cheek pad on top strut, butt plate, rubber pad, sling slot
    b.profile('cheek', [(-0.090, 0.0225), (-0.200, 0.0255), (-0.206, 0.0315), (-0.096, 0.0285)], 0.026,
              mat='rubber', bevel=0.0012)
    bp = b.profile('buttplate', [(-0.216, 0.032), (-0.224, 0.032), (-0.224, -0.088), (-0.216, -0.090)], 0.030,
                   mat='secondary', bevel=0.0015)
    b.cut(bp, b.box('sling', (0.04, 0.004, 0.012), (0, -0.219, -0.072)))
    _butt_pad(b, -0.224, 0.032, -0.090, 0.030)
    # moulded ribs on the lower strut, screws
    _cyls(b, 'screws', [(0.0022, 0.0235, (0, -0.110, 0.016)), (0.0022, 0.0235, (0, -0.210, -0.030))],
          mat='metal', segs=12)


@part(id="smg_stock_pdw", name="Strix PDW Twin-Rod Stock", slot="stock", fits=["smg"],
      mods=dict(recoil=-0.10, spread=-0.04, adsTime=0.02, mobility=-0.01),
      desc="Collapsing twin-rod PDW stock, shown extended. Short and light, a little less stable.")
def smg_stock_pdw(b):
    b.box('housing', (0.046, 0.030, 0.036), (0, -0.015, 0.000), mat='primary', bevel=0.002)
    b.cut(b.objs[-1], _boxes(b, 'hs_cut', [((0.05, 0.004, 0.002), (0, -0.008 - i * 0.005, 0.018))
                                           for i in range(4)]))
    for s in (1, -1):
        b.box('latch%d' % s, (0.004, 0.012, 0.010), (s * 0.0245, -0.020, -0.004), mat='metal', bevel=0.001)
    rods = [(0.0042, 0.160, (s * 0.0155, -0.095, -0.006)) for s in (1, -1)]
    _cyls(b, 'rods', rods, axis='Y', mat='bare', segs=18)
    _cyls(b, 'rod_bush', [(0.0062, 0.004, (s * 0.0155, -0.031, -0.006)) for s in (1, -1)], axis='Y',
          mat='metal', segs=18)
    plate = b.profile('plate', [(-0.168, 0.024), (-0.184, 0.024), (-0.184, -0.068), (-0.176, -0.072),
                                (-0.168, -0.066)], 0.046, mat='secondary', bevel=0.002)
    b.cut(plate, b.box('plate_win', (0.05, 0.008, 0.024), (0, -0.172, -0.046)))
    b.box('rod_block', (0.044, 0.014, 0.016), (0, -0.166, -0.006), mat='primary', bevel=0.0015)
    _butt_pad(b, -0.184, 0.024, -0.072, 0.044, thick=0.009)


@part(id="smg_stock_fixed", name="Strix Fixed Polymer Stock", slot="stock", fits=["smg"],
      mods=dict(recoil=-0.20, spread=-0.08, adsTime=0.07, mobility=-0.06),
      desc="Solid polymer fixed stock with a raised comb and storage compartment. Most stable, heaviest.")
def smg_stock_fixed(b):
    pts = [(0, 0.022), (-0.020, 0.023), (-0.080, 0.026), (-0.205, 0.030), (-0.222, 0.032), (-0.222, -0.088),
           (-0.200, -0.094), (-0.150, -0.066), (-0.070, -0.040), (-0.030, -0.032), (0, -0.032)]
    body = b.profile('stock', pts, 0.034, mat='secondary', bevel=0.003)
    # shallow lightening pockets on both sides
    pocket = [(-0.040, 0.012), (-0.190, 0.016), (-0.200, -0.060), (-0.150, -0.050), (-0.060, -0.022)]
    for s in (1, -1):
        b.cut(body, b.profile('pocket', pocket, 0.006, loc=(s * 0.017, 0, 0)))
    b.cut(body, b.box('sling', (0.05, 0.005, 0.014), (0, -0.205, -0.070)))
    _boxes(b, 'pocket_ribs', [((0.030, 0.004, 0.070), (0, -0.090, -0.008), (-12, 0, 0)),
                              ((0.030, 0.004, 0.074), (0, -0.150, -0.020), (12, 0, 0))],
           mat='secondary', bevel=0.0008)
    # storage door line on the left pocket floor, comb pad
    b.box('door', (0.0016, 0.060, 0.026), (-0.0135, -0.120, -0.008), mat='secondary', bevel=0.0006)
    b.profile('comb', [(-0.070, 0.0255), (-0.205, 0.0300), (-0.210, 0.035), (-0.075, 0.0305)], 0.030,
              mat='rubber', bevel=0.0012)
    b.box('adapter', (0.036, 0.010, 0.046), (0, -0.005, -0.004), mat='primary', bevel=0.0018)
    _butt_pad(b, -0.222, 0.032, -0.092, 0.036, thick=0.012)
    _cyls(b, 'screws', [(0.0023, 0.0355, (0, -0.030, 0.010)), (0.0023, 0.0355, (0, -0.030, -0.018))],
          mat='metal', segs=12)


@part(id="smg_stock_cap", name="Strix Receiver End Cap", slot="stock", fits=["smg"],
      mods=dict(recoil=0.20, spread=0.15, adsTime=-0.12, mobility=0.08),
      desc="Stockless end cap with a sling loop for the most compact pistol-style build.")
def smg_stock_cap(b):
    b.profile('cap', [(0, 0.024), (-0.012, 0.024), (-0.020, 0.016), (-0.020, -0.024), (-0.012, -0.030),
                      (0, -0.030)], 0.034, mat='secondary', bevel=0.002)
    b.cut(b.objs[-1], _boxes(b, 'cap_grooves', [((0.04, 0.0016, 0.003), (0, -0.004 - i * 0.004, 0.024))
                                               for i in range(3)]))
    b.box('loop_boss', (0.014, 0.010, 0.012), (0, -0.022, -0.006), mat='metal', bevel=0.0015)
    b.tube('loop', 0.0115, 0.0075, 0.005, (0, -0.0325, -0.006), axis='X', mat='metal', segs=24)
    _cyls(b, 'loop_pin', [(0.0022, 0.018, (0, -0.022, -0.006))], mat='bare', segs=12)
    b.box('cap_seam', (0.0345, 0.0012, 0.0545), (0, -0.003, -0.003), mat='metal', bevel=0.0)
    for s in (1, -1):
        qd = b.cyl('qd%d' % s, 0.0065, 0.004, (s * 0.0175, -0.011, 0.002), axis='X', mat='metal', segs=20)
        b.cut(qd, b.cyl('qdh', 0.004, 0.006, (s * 0.0195, -0.011, 0.002), axis='X', segs=16))


# ---------------------------------------------------------------------------- magazines
@part(id="smg_mag_20", name="Strix 20-Round Magazine", slot="magazine", fits=["smg"],
      mods=dict(mobility=0.03, adsTime=-0.02),
      props=dict(magSize=20, reloadTime=1.6, visibleRounds=3),
      desc="Short 20-round double-stack polymer magazine. Quick to stow and swap.")
def smg_mag_20(b):
    _stick_mag(b, 0.150, 3, holes=(-0.070, -0.100, -0.130))


@part(id="smg_mag_32", name="Strix 32-Round Magazine", slot="magazine", fits=["smg"], mods={},
      props=dict(magSize=32, reloadTime=1.9, visibleRounds=3),
      desc="Standard 32-round double-stack polymer magazine with witness holes.")
def smg_mag_32(b):
    _stick_mag(b, 0.215, 3, holes=(-0.070, -0.110, -0.150, -0.190))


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
    neck = b.profile('neck', [(-D / 2, -0.0025), (D / 2, -0.0025), (D / 2 + 0.002, -0.060),
                              (-D / 2 - 0.002, -0.060)], W, mat='secondary', bevel=0.0015)
    _mag_top(b, neck)
    _boxes(b, 'neck_ribs', [((W + 0.0016, 0.0035, 0.024), (0, y, -0.048)) for y in (0.0125, -0.0125)],
           mat='secondary', bevel=0.0006)
    cy, cz, R = 0.004, -0.099, 0.056
    b.cyl('shell', R, 0.044, (0, cy, cz), axis='X', mat='secondary', segs=48, bevel=0.0015)
    for s in (1, -1):
        b.cyl('cover%d' % s, R - 0.004, 0.006, (s * 0.024, cy, cz), axis='X', mat='secondary', segs=48,
              bevel=0.0015)
        b.tube('ring%d' % s, R - 0.012, R - 0.016, 0.006, (s * 0.0265, cy, cz), axis='X', mat='secondary',
               segs=40)
        _cyls(b, 'screws%d' % s, [(0.0025, 0.003, (s * 0.0275, cy + (R - 0.009) * math.cos(a),
                                                  cz + (R - 0.009) * math.sin(a)))
                                  for a in [math.radians(d) for d in range(30, 360, 60)]], mat='metal', segs=10)
    # winding key on the left, latch on the right
    b.cyl('hub', 0.014, 0.006, (-0.030, cy, cz), axis='X', mat='metal', segs=24)
    b.box('key', (0.006, 0.034, 0.008), (-0.034, cy, cz), mat='metal', bevel=0.002)
    b.cyl('latch', 0.009, 0.005, (0.029, cy, cz), axis='X', mat='metal', segs=20)
    b.box('latch_tab', (0.004, 0.006, 0.016), (0.031, cy, cz + 0.004), mat='accent', bevel=0.0008)
    # neck-to-drum fillet block and a round-count window strip
    b.box('collar', (W + 0.008, D + 0.012, 0.012), (0, 0.0, -0.050), mat='secondary', bevel=0.003)
    _stack(b, 3)
