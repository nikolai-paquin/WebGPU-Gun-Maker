"""Shared cross-platform attachments: optics, muzzle devices, M-LOK rails and rail accessories.

Conventions (see harness/CONTRACT.md):
  optic      origin = bottom centre of the mount on the rail top surface, mount centred lengthwise
  muzzle     origin = bore axis at the rear face, extends +Y
  rail       origin = bottom centre at mid-length, teeth up (+Z); socket `mount` at z = 0.0095
  accessory  origin = centre of the clamp underside on the rail top; modelled on a TOP rail (+Z up)
"""
import math
import bmesh
from lib import part, _AXIS


# =============================================================================== helpers
def shell(b, name, pts, loc=(0, 0, 0), axis='Y', mat='primary', segs=32, bevel=0.0003, rot=(0, 0, 0), node=None):
    """Hollow solid of revolution. pts = [(along, r_out, r_in), ...] ordered along the axis."""
    bm = bmesh.new()
    prof = [(z, ro) for (z, ro, ri) in pts] + [(z, ri) for (z, ro, ri) in reversed(pts)]
    rings = []
    for z, r in prof:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z))
                      for i in range(segs)])
    n = len(rings)
    for k in range(n):
        a, c = rings[k], rings[(k + 1) % n]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], c[j], c[i]))
    return b._add(name, bm, loc, rot, mat, bevel, node, pre=_AXIS[axis])


def radial_box(b, name, size, r, a_deg, y, mat='metal', cx=0.0, cz=0.0, bevel=0.0):
    """Box placed radially around the Y axis. size = (tangential, length along Y, radial)."""
    a = math.radians(a_deg)
    return b.box(name, size, (cx + r * math.cos(a), y, cz + r * math.sin(a)), rot=(0, 90 - a_deg, 0),
                 mat=mat, bevel=bevel)


def knurl_y(b, name, r, y, length, n=24, cz=0.0, mat='metal', depth=0.0010, width=0.0011):
    for i in range(n):
        radial_box(b, '%s%d' % (name, i), (width, length, depth), r, 360.0 * i / n + 7.5, y, mat=mat, cz=cz)


def turret(b, name, c, axis, r, h, out=1, n=18, mat='metal', cap_mat='bare'):
    """Knurled adjustment knob. axis 'Z' (top) or 'X' (side); `out` = +1/-1 direction of the cap."""
    b.cyl(name, r, h, c, axis=axis, mat=mat, segs=28, bevel=0.0006)
    for i in range(n):
        a = 360.0 * i / n
        ar = math.radians(a)
        if axis == 'Z':
            b.box('%s_k%d' % (name, i), (0.0012, 0.0013, h * 0.72),
                  (c[0] + r * math.cos(ar), c[1] + r * math.sin(ar), c[2] - h * 0.08), rot=(0, 0, a), mat=mat, bevel=0)
        else:
            b.box('%s_k%d' % (name, i), (h * 0.72, 0.0012, 0.0013),
                  (c[0] - out * h * 0.08, c[1] + r * math.cos(ar), c[2] + r * math.sin(ar)), rot=(a, 0, 0), mat=mat, bevel=0)
    if axis == 'Z':
        b.cyl(name + '_cap', r * 0.78, 0.0012, (c[0], c[1], c[2] + h / 2 + 0.0005), axis='Z', mat=cap_mat, segs=24, bevel=0)
        b.box(name + '_mark', (0.0008, r * 0.7, 0.0004), (c[0], c[1] + r * 0.35, c[2] + h / 2 + 0.0012), mat='accent', bevel=0)
    else:
        b.cyl(name + '_cap', r * 0.78, 0.0012, (c[0] + out * (h / 2 + 0.0005), c[1], c[2]), axis='X', mat=cap_mat, segs=24, bevel=0)


def clamp(b, length, y=0.0, top=0.005, bolts=(0.0,), mat='metal', name='clamp', nut_side=-1):
    """Picatinny clamp resting on the rail top (z = 0). Jaws hook under the rail teeth."""
    w = 0.0288
    b.box(name + '_base', (w, length, top), (0, y, top / 2), mat=mat, bevel=0.0008)
    for s in (-1, 1):
        b.box('%s_jaw%d' % (name, s + 1), (0.0035, length, 0.0060), (s * 0.01265, y, -0.0025), mat=mat, bevel=0.0005)
        b.box('%s_lip%d' % (name, s + 1), (0.0026, length, 0.0012), (s * 0.0098, y, -0.0048), mat=mat, bevel=0)
    for k, by in enumerate(bolts):
        yy = y + by
        b.cyl('%s_bolt%d' % (name, k), 0.0021, 0.034, (0, yy, -0.0022), axis='X', mat='bare', segs=12, bevel=0)
        b.cyl('%s_nut%d' % (name, k), 0.0050, 0.0045, (nut_side * 0.0166, yy, -0.0018), axis='X', mat='metal', segs=6,
              bevel=0.0004)
        b.cyl('%s_head%d' % (name, k), 0.0038, 0.0018, (-nut_side * 0.0153, yy, -0.0018), axis='X', mat='bare', segs=16,
              bevel=0.0003)


def ridges(b, name, p0, p1, n, width, mat='rubber', h=0.0016, d=0.0024):
    """n grip ridges sitting on the straight profile edge p0 -> p1 (points (y, z), outward = up)."""
    dy, dz = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dy, dz)
    ang = math.degrees(math.atan2(dz, dy))
    ny, nz = -dz / ln, dy / ln
    if nz < 0:
        ny, nz = -ny, -nz
    for k in range(n):
        t = (k + 0.5) / n
        b.box('%s%d' % (name, k), (width, d, h * 2), (0, p0[0] + dy * t + ny * h * 0.4, p0[1] + dz * t + nz * h * 0.4),
              rot=(ang, 0, 0), mat=mat, bevel=0.0005)


def lens(b, name, r, y, z, x=0.0):
    b.cyl(name, r, 0.0008, (x, y, z), axis='Y', mat='lens', segs=32, bevel=0)


def screw_z(b, name, x, y, z, r=0.0018):
    b.cyl(name, r, 0.0012, (x, y, z), axis='Z', mat='bare', segs=12, bevel=0.0002)


def screw_x(b, name, x, y, z, r=0.0018):
    b.cyl(name, r, 0.0012, (x, y, z), axis='X', mat='bare', segs=12, bevel=0.0002)


# =============================================================================== optics
@part(id="opt_irons", name="Fold-Up Iron Sights", slot="optic", fits=["pic"],
      mods={"adsTime": -0.06, "spread": 0.0},
      props={"zoom": 1, "reticle": "irons", "eyeRelief": 0.07},
      desc="Flip-up aperture rear and protected post front. Fastest sight picture, no magnification.")
def opt_irons(b):
    SL = 0.033
    # ---------------- rear aperture (y = -0.05)
    yr = -0.05
    clamp(b, 0.022, y=yr, top=0.004, name='rc')
    b.profile('r_body', [(yr - 0.011, 0.004), (yr + 0.011, 0.004), (yr + 0.011, 0.010), (yr + 0.006, 0.014),
                         (yr - 0.011, 0.014)], 0.0288, bevel=0.0012)
    for s in (-1, 1):  # protective wings
        b.profile('r_wing%d' % (s + 1), [(yr - 0.009, 0.012), (yr + 0.007, 0.012), (yr + 0.004, 0.031), (yr - 0.001, 0.0395),
                                        (yr - 0.006, 0.0395), (yr - 0.009, 0.031)], 0.0035,
                  loc=(s * 0.0108, 0, 0), bevel=0.0008)
    leaf = b.box('r_leaf', (0.014, 0.0035, 0.025), (0, yr, 0.0255), mat='metal', bevel=0.0008)
    b.cut(leaf, b.cyl('r_ap_c', 0.0019, 0.01, (0, yr, SL)))
    b.tube('r_ap', 0.0042, 0.0019, 0.005, (0, yr, SL), mat='metal', segs=20)
    b.cyl('r_hinge', 0.0024, 0.0215, (0, yr + 0.002, 0.0135), axis='X', mat='bare', segs=14)
    turret(b, 'r_wind', (0.0165, yr - 0.003, 0.0085), 'X', 0.0042, 0.004, out=1, n=12)
    b.box('r_detent', (0.008, 0.004, 0.0015), (0, yr - 0.008, 0.0147), mat='metal', bevel=0.0003)
    # ---------------- front post (y = +0.05)
    yf = 0.05
    clamp(b, 0.022, y=yf, top=0.004, name='fc')
    b.profile('f_body', [(yf - 0.011, 0.004), (yf + 0.011, 0.004), (yf + 0.011, 0.011), (yf + 0.004, 0.0145),
                         (yf - 0.011, 0.0135)], 0.0288, bevel=0.0012)
    b.box('f_leaf', (0.020, 0.0045, 0.007), (0, yf + 0.001, 0.0155), mat='metal', bevel=0.0008)
    for s in (-1, 1):  # ears
        b.profile('f_ear%d' % (s + 1), [(yf - 0.0035, 0.012), (yf + 0.0055, 0.012), (yf + 0.0045, 0.0365),
                                       (yf + 0.002, 0.039), (yf - 0.002, 0.0385), (yf - 0.0035, 0.035)], 0.003,
                  loc=(s * 0.0085, 0, 0), mat='metal', bevel=0.0007)
    b.box('f_post_base', (0.0042, 0.0042, 0.012), (0, yf + 0.001, 0.024), mat='metal', bevel=0.0006)
    b.cyl('f_post', 0.0011, 0.0035 + 0.0055, (0, yf + 0.001, 0.0285), axis='Z', mat='metal', segs=10, bevel=0)
    b.cyl('f_hinge', 0.0024, 0.0215, (0, yf - 0.002, 0.0135), axis='X', mat='bare', segs=14)
    b.box('f_dot', (0.0012, 0.0004, 0.0012), (0, yf - 0.0002, 0.0325), mat='accent', bevel=0)
    b.fx("sight", (0, yr, SL))


@part(id="opt_micro_dot", name="Micro Dot", slot="optic", fits=["micro", "pic"],
      mods={"adsTime": 0.02, "spread": -0.02},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.30},
      desc="Tiny open-emitter dot for slide cuts; sits low enough to co-witness.")
def opt_micro_dot(b):
    SL = 0.0125
    b.box('plate', (0.022, 0.028, 0.003), (0, 0, 0.0015), mat='metal', bevel=0.0006)
    # emitter housing at the rear
    b.profile('housing', [(-0.014, 0.003), (-0.002, 0.003), (-0.002, 0.009), (-0.005, 0.0115), (-0.012, 0.0125),
                          (-0.014, 0.011)], 0.022, bevel=0.0012)
    b.box('emitter', (0.006, 0.0015, 0.004), (0, -0.0013, 0.0082), mat='secondary', bevel=0.0003)
    b.cyl('led', 0.0007, 0.0006, (0, -0.0004, 0.0085), axis='Y', mat='emit', segs=10, bevel=0)
    # side rails of the window hood
    for s in (-1, 1):
        b.profile('cheek%d' % (s + 1), [(-0.0045, 0.003), (0.0095, 0.003), (0.0095, 0.0215), (0.0060, 0.0218),
                                         (-0.0045, 0.0105)], 0.0028, loc=(s * 0.0096, 0, 0), mat='primary', bevel=0.0007)
    fr = b.box('frame', (0.022, 0.0045, 0.020), (0, 0.0095, 0.012), mat='primary', bevel=0.0012)
    b.cut(fr, b.box('win', (0.0165, 0.02, 0.0135), (0, 0.0095, SL + 0.0005)))
    b.box('glass', (0.0165, 0.0008, 0.0135), (0, 0.0098, SL + 0.0005), rot=(6, 0, 0), mat='lens', bevel=0)
    for k, yy in enumerate((-0.0105, 0.0105)):
        screw_z(b, 'scr%d' % k, 0.0072, yy, 0.0031, r=0.0014)
        screw_z(b, 'scl%d' % k, -0.0072, yy, 0.0031, r=0.0014)
    b.box('btn', (0.0012, 0.004, 0.003), (0.0115, -0.009, 0.0075), mat='rubber', bevel=0.0003)
    b.box('btn2', (0.0012, 0.004, 0.003), (-0.0115, -0.009, 0.0075), mat='rubber', bevel=0.0003)
    b.cyl('batt', 0.004, 0.0008, (0, -0.008, 0.0127), axis='Z', mat='bare', segs=20, bevel=0)
    b.fx("sight", (0, 0.0095, SL))


@part(id="opt_reflex", name="Open Reflex", slot="optic", fits=["pic"],
      mods={"adsTime": 0.03},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.25},
      desc="Open-window reflex on a low mount. Wide view, quick pickup.")
def opt_reflex(b):
    SL = 0.0315
    clamp(b, 0.036, top=0.005, bolts=(0.0,))
    b.profile('base', [(-0.025, 0.005), (0.020, 0.005), (0.025, 0.009), (0.025, 0.0145), (-0.022, 0.0145),
                       (-0.025, 0.012)], 0.028, bevel=0.0015)
    fr = b.box('frame', (0.032, 0.0075, 0.0345), (0, 0.0145, 0.0295), mat='primary', bevel=0.0015)
    b.cut(fr, b.box('win', (0.026, 0.03, 0.0235), (0, 0.0145, SL)))
    for s in (-1, 1):  # gussets
        b.profile('gus%d' % (s + 1), [(0.0035, 0.0145), (0.0115, 0.0145), (0.0115, 0.026)], 0.003,
                  loc=(s * 0.0145, 0, 0), bevel=0.0006)
    b.box('glass', (0.026, 0.0009, 0.0235), (0, 0.0148, SL), rot=(7, 0, 0), mat='lens', bevel=0)
    # emitter turret at the rear
    b.profile('emit_house', [(-0.020, 0.0145), (-0.009, 0.0145), (-0.009, 0.019), (-0.012, 0.0215), (-0.020, 0.0215)],
              0.010, mat='secondary', bevel=0.0008)
    b.cyl('led', 0.0008, 0.0006, (0, -0.0087, 0.0185), axis='Y', mat='emit', segs=10, bevel=0)
    screw_z(b, 'elev', 0, -0.016, 0.0218, r=0.0022)
    screw_x(b, 'wind', 0.0144, -0.004, 0.010, r=0.0022)
    for k, yy in enumerate((-0.017, -0.009)):
        b.box('btn%d' % k, (0.0016, 0.006, 0.0045), (-0.0145, yy, 0.0098), mat='rubber', bevel=0.0005)
    b.cyl('batt', 0.0045, 0.0015, (0.0143, -0.016, 0.0098), axis='X', mat='bare', segs=20, bevel=0.0003)
    b.box('hood_rib', (0.020, 0.0045, 0.0016), (0, 0.0145, 0.0473), mat='primary', bevel=0.0005)
    b.fx("sight", (0, 0.0145, SL))


@part(id="opt_holo", name="Holo Sight", slot="optic", fits=["pic"],
      mods={"adsTime": 0.05, "mobility": -0.01},
      props={"zoom": 1, "reticle": "circle", "eyeRelief": 0.22},
      desc="Boxy holographic sight with a full hood. Circle-dot reticle for fast close work.")
def opt_holo(b):
    SL = 0.0365
    clamp(b, 0.05, y=0.004, top=0.005, bolts=(-0.012, 0.012))
    b.profile('base', [(-0.048, 0.005), (0.040, 0.005), (0.046, 0.010), (0.046, 0.0205), (-0.046, 0.0205),
                       (-0.048, 0.018)], 0.032, bevel=0.0016)
    hood = b.box('hood', (0.038, 0.062, 0.0345), (0, 0.011, 0.0365), mat='primary', bevel=0.0025)
    b.cut(hood, b.box('hwin', (0.030, 0.09, 0.0255), (0, 0.011, SL + 0.0005)))
    for k, yy in enumerate((0.036, -0.016)):
        b.box('glass%d' % k, (0.030, 0.0009, 0.0255), (0, yy, SL + 0.0005), mat='lens', bevel=0)
    for k in range(4):  # top grip ribs
        b.box('rib%d' % k, (0.026, 0.003, 0.0014), (0, -0.008 + k * 0.012, 0.0545), mat='primary', bevel=0.0004)
    # rear control panel
    b.box('panel', (0.026, 0.004, 0.011), (0, -0.0485, 0.0125), mat='secondary', bevel=0.0008)
    for k, xx in enumerate((-0.007, 0.0, 0.007)):
        b.box('btn%d' % k, (0.005, 0.0016, 0.004), (xx, -0.051, 0.013), mat='rubber' if k != 1 else 'accent', bevel=0.0004)
    b.cyl('batt', 0.0062, 0.005, (0.0175, 0.030, 0.0128), axis='X', mat='metal', segs=24)
    turret(b, 'wind', (0.0205, -0.006, 0.030), 'X', 0.0038, 0.003, out=1, n=10)
    turret(b, 'elev', (0.0205, 0.006, 0.030), 'X', 0.0038, 0.003, out=1, n=10)
    b.box('wing', (0.003, 0.03, 0.012), (0.0198, 0.0, 0.030), mat='primary', bevel=0.0008)
    screw_z(b, 'sc0', 0.012, -0.040, 0.0206)
    screw_z(b, 'sc1', -0.012, -0.040, 0.0206)
    b.fx("sight", (0, 0.011, SL))


@part(id="opt_tube_dot", name="Tube Red Dot", slot="optic", fits=["pic"],
      mods={"adsTime": 0.05},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.22},
      desc="30 mm tube red dot on a co-witness riser.")
def opt_tube_dot(b):
    AX = 0.038
    clamp(b, 0.040, top=0.005, bolts=(-0.010, 0.010))
    riser = b.profile('riser', [(-0.020, 0.005), (0.020, 0.005), (0.020, 0.016), (0.015, 0.0232), (-0.015, 0.0232),
                                (-0.020, 0.016)], 0.020, mat='metal', bevel=0.0012)
    b.cut(riser, b.cyl('lh', 0.0035, 0.03, (0, 0, 0.0125), axis='X'))
    for k, yy in enumerate((-0.012, 0.012)):
        b.tube('ring%d' % k, 0.0178, 0.0150, 0.009, (0, yy, AX), mat='metal', segs=32)
        for s in (-1, 1):
            b.box('rb%d%d' % (k, s + 1), (0.0045, 0.009, 0.005), (s * 0.0186, yy, AX + 0.004), mat='metal', bevel=0.0006)
            screw_z(b, 'rs%d%d' % (k, s + 1), s * 0.0186, yy, AX + 0.0067, r=0.0016)
    shell(b, 'body', [(-0.0365, 0.0168, 0.0138), (-0.0300, 0.0168, 0.0138), (-0.0285, 0.0151, 0.0136),
                      (0.0285, 0.0151, 0.0136), (0.0300, 0.0170, 0.0142), (0.0370, 0.0170, 0.0142)],
          loc=(0, 0, AX), mat='primary', segs=36)
    shell(b, 'hood', [(0.037, 0.0168, 0.0150), (0.042, 0.0168, 0.0150)], loc=(0, 0, AX), mat='secondary', segs=36)
    sad = b.box('saddle', (0.024, 0.016, 0.024), (0, 0, AX), mat='primary', bevel=0.003)
    b.cut(sad, b.cyl('sad_c', 0.0137, 0.03, (0, 0, AX), segs=32))
    turret(b, 'elev', (0, 0, AX + 0.0155), 'Z', 0.0062, 0.007)
    turret(b, 'wind', (0.0155, 0, AX), 'X', 0.0062, 0.007, out=1)
    turret(b, 'bright', (-0.0165, 0, AX), 'X', 0.0072, 0.009, out=-1, n=20)
    lens(b, 'lens_r', 0.0138, -0.0345, AX)
    lens(b, 'lens_f', 0.0142, 0.0345, AX)
    b.fx("sight", (0, -0.0345, AX))


@part(id="opt_prism_3x", name="Prism 3x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.10, "mobility": -0.02},
      props={"zoom": 3, "reticle": "chevron", "eyeRelief": 0.07},
      desc="Compact fixed 3x prism with an etched chevron. Works without battery.")
def opt_prism_3x(b):
    AX = 0.036
    clamp(b, 0.050, top=0.005, bolts=(-0.013, 0.013))
    b.profile('mount', [(-0.025, 0.005), (0.025, 0.005), (0.022, 0.0205), (-0.022, 0.0205)], 0.024, mat='metal',
              bevel=0.0012)
    body = b.box('body', (0.034, 0.046, 0.034), (0, 0.002, AX), mat='primary', bevel=0.003)
    b.cut(body, b.box('chamf', (0.05, 0.02, 0.02), (0, 0.0285, AX + 0.0225), rot=(45, 0, 0)))
    b.cut(body, b.box('chamr', (0.05, 0.02, 0.02), (0, -0.0245, AX + 0.0235), rot=(45, 0, 0)))
    b.cut(body, b.cyl('chan', 0.0125, 0.07, (0, 0.002, AX), segs=32))
    shell(b, 'obj', [(0.024, 0.0155, 0.0128), (0.042, 0.0155, 0.0128), (0.048, 0.0182, 0.0150), (0.060, 0.0182, 0.0150)],
          loc=(0, 0, AX), mat='primary', segs=36)
    shell(b, 'eye', [(-0.046, 0.0172, 0.0143), (-0.036, 0.0172, 0.0143), (-0.030, 0.0160, 0.0128),
                     (-0.020, 0.0160, 0.0128)], loc=(0, 0, AX), mat='primary', segs=36)
    shell(b, 'eyecup', [(-0.0545, 0.0180, 0.0150), (-0.0460, 0.0176, 0.0146)], loc=(0, 0, AX), mat='rubber', segs=36)
    knurl_y(b, 'dio', 0.0172, -0.041, 0.008, n=20, cz=AX, mat='primary')
    turret(b, 'elev', (0, 0.002, AX + 0.0205), 'Z', 0.0068, 0.007)
    turret(b, 'wind', (0.0205, 0.002, AX), 'X', 0.0068, 0.007, out=1)
    turret(b, 'illum', (-0.0205, 0.002, AX), 'X', 0.0078, 0.007, out=-1, n=20)
    lens(b, 'lens_r', 0.0145, -0.0525, AX)
    lens(b, 'lens_f', 0.0150, 0.0575, AX)
    lens(b, 'lens_i', 0.0128, 0.024, AX)
    b.fx("sight", (0, -0.0525, AX))


@part(id="opt_lpvo", name="LPVO 1-6x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.16, "mobility": -0.04},
      props={"zoom": 4, "reticle": "cross", "eyeRelief": 0.09},
      desc="Low-power variable scope (1-6x) in a one-piece cantilever mount.")
def opt_lpvo(b):
    AX = 0.040
    Y0 = 0.035  # scope centre (turrets) relative to the mount centre
    clamp(b, 0.070, top=0.005, bolts=(-0.024, 0.0, 0.024))
    mnt = b.profile('mount', [(-0.035, 0.005), (0.035, 0.005), (0.046, 0.0145), (0.083, 0.0150), (0.083, 0.0244),
                              (-0.035, 0.0244)], 0.022, mat='metal', bevel=0.0014)
    for k, yy in enumerate((-0.020, 0.005, 0.030)):
        b.cut(mnt, b.box('lh%d' % k, (0.03, 0.012, 0.0085), (0, yy, 0.0148), bevel=0))
    shell(b, 'scope', [(-0.1350, 0.0205, 0.0178), (-0.1290, 0.0215, 0.0180), (-0.1000, 0.0215, 0.0180),
                       (-0.0950, 0.0192, 0.0160), (-0.0840, 0.0192, 0.0160), (-0.0770, 0.0151, 0.0130),
                       (0.0560, 0.0151, 0.0130), (0.0820, 0.0192, 0.0168), (0.1180, 0.0196, 0.0172),
                       (0.1240, 0.0203, 0.0176), (0.1280, 0.0203, 0.0176)],
          loc=(0, Y0, AX), mat='primary', segs=40)
    shell(b, 'eyecup', [(-0.1400, 0.0208, 0.0182), (-0.1345, 0.0208, 0.0182)], loc=(0, Y0, AX), mat='rubber', segs=40)
    # magnification ring + throw lever
    b.tube('magring', 0.0201, 0.0188, 0.010, (0, Y0 - 0.089, AX), mat='secondary', segs=40)
    knurl_y(b, 'mag', 0.0201, Y0 - 0.089, 0.009, n=24, cz=AX, mat='secondary')
    radial_box(b, 'throw', (0.005, 0.007, 0.010), 0.024, 35, Y0 - 0.089, mat='metal', cz=AX, bevel=0.001)
    # turret saddle
    sad = b.box('saddle', (0.034, 0.032, 0.034), (0, Y0, AX), mat='primary', bevel=0.004)
    b.cut(sad, b.cyl('sad_c', 0.0131, 0.05, (0, Y0, AX), segs=36))
    turret(b, 'elev', (0, Y0, AX + 0.0225), 'Z', 0.0095, 0.012, n=22)
    turret(b, 'wind', (0.0225, Y0, AX), 'X', 0.0095, 0.012, out=1, n=22)
    turret(b, 'illum', (-0.0215, Y0, AX), 'X', 0.0085, 0.010, out=-1, n=20)
    # rings
    for k, yy in enumerate((Y0 - 0.050, Y0 + 0.040)):
        b.tube('ring%d' % k, 0.0186, 0.0151, 0.012, (0, yy, AX), mat='metal', segs=36)
        for s in (-1, 1):
            b.box('rb%d%d' % (k, s + 1), (0.0050, 0.012, 0.006), (s * 0.0190, yy, AX + 0.004), mat='metal', bevel=0.0007)
            for j in (-1, 1):
                screw_x(b, 'rs%d%d%d' % (k, s + 1, j + 1), s * 0.0218, yy + j * 0.0032, AX + 0.004, r=0.0014)
    lens(b, 'lens_r', 0.0178, Y0 - 0.1335, AX)
    lens(b, 'lens_f', 0.0176, Y0 + 0.1245, AX)
    lens(b, 'lens_i', 0.0130, Y0 + 0.050, AX)
    b.fx("sight", (0, Y0 - 0.1335, AX))


@part(id="opt_scope_8x", name="Marksman 8x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.28, "mobility": -0.07, "spread": 0.05},
      props={"zoom": 8, "reticle": "mildot", "eyeRelief": 0.09},
      desc="Long-range scope with exposed target turrets, parallax wheel and sunshade.")
def opt_scope_8x(b):
    AX = 0.040
    Y0 = 0.0125
    # two independent ring mounts
    for k, yy in enumerate((-0.0525, 0.0525)):
        clamp(b, 0.022, y=yy, top=0.005, bolts=(0.0,), name='cl%d' % k)
        b.profile('tower%d' % k, [(yy - 0.011, 0.005), (yy + 0.011, 0.005), (yy + 0.008, 0.0245), (yy - 0.008, 0.0245)],
                  0.022, mat='metal', bevel=0.0012)
        b.tube('ring%d' % k, 0.0188, 0.0151, 0.014, (0, yy, AX), mat='metal', segs=36)
        for s in (-1, 1):
            b.box('rb%d%d' % (k, s + 1), (0.0052, 0.014, 0.006), (s * 0.0192, yy, AX + 0.004), mat='metal', bevel=0.0007)
            for j in (-1, 1):
                screw_x(b, 'rs%d%d%d' % (k, s + 1, j + 1), s * 0.0221, yy + j * 0.0038, AX + 0.004, r=0.0014)
    shell(b, 'scope', [(-0.1800, 0.0215, 0.0186), (-0.1720, 0.0226, 0.0190), (-0.1300, 0.0226, 0.0190),
                       (-0.1230, 0.0196, 0.0166), (-0.1050, 0.0196, 0.0166), (-0.0980, 0.0151, 0.0130),
                       (0.0600, 0.0151, 0.0130), (0.1000, 0.0255, 0.0226), (0.1380, 0.0260, 0.0231),
                       (0.1430, 0.0266, 0.0234), (0.1460, 0.0266, 0.0234)],
          loc=(0, Y0, AX), mat='primary', segs=40)
    shell(b, 'shade', [(0.1450, 0.0262, 0.0242), (0.1960, 0.0262, 0.0242), (0.1975, 0.0270, 0.0242),
                       (0.2020, 0.0270, 0.0242)], loc=(0, Y0, AX), mat='primary', segs=40)
    shell(b, 'eyecup', [(-0.1860, 0.0218, 0.0190), (-0.1795, 0.0216, 0.0188)], loc=(0, Y0, AX), mat='rubber', segs=40)
    # power ring with fins
    b.tube('power', 0.0204, 0.0192, 0.012, (0, Y0 - 0.114, AX), mat='secondary', segs=40)
    for i in range(10):
        radial_box(b, 'fin%d' % i, (0.0024, 0.010, 0.0030), 0.0215, 18 + 36 * i, Y0 - 0.114, mat='secondary', cz=AX)
    # saddle and target turrets
    sad = b.box('saddle', (0.036, 0.044, 0.036), (0, Y0, AX), mat='primary', bevel=0.0045)
    b.cut(sad, b.cyl('sad_c', 0.0131, 0.06, (0, Y0, AX), segs=36))
    b.cyl('elev_base', 0.0105, 0.004, (0, Y0, AX + 0.020), axis='Z', mat='primary', segs=28)
    turret(b, 'elev', (0, Y0, AX + 0.0305), 'Z', 0.0118, 0.017, n=26)
    b.cyl('wind_base', 0.0105, 0.004, (0.020, Y0, AX), axis='X', mat='primary', segs=28)
    turret(b, 'wind', (0.0295, Y0, AX), 'X', 0.0110, 0.015, out=1, n=26)
    turret(b, 'parallax', (-0.0255, Y0, AX), 'X', 0.0105, 0.011, out=-1, n=22)
    b.cyl('wheel', 0.024, 0.0028, (-0.0335, Y0, AX), axis='X', mat='metal', segs=40, bevel=0.0005)
    b.cyl('wheel_hub', 0.006, 0.003, (-0.0362, Y0, AX), axis='X', mat='bare', segs=20, bevel=0.0003)
    lens(b, 'lens_r', 0.0187, Y0 - 0.1785, AX)
    lens(b, 'lens_f', 0.0231, Y0 + 0.1385, AX)
    lens(b, 'lens_i', 0.0130, Y0 + 0.059, AX)
    b.fx("sight", (0, Y0 - 0.1785, AX))


# =============================================================================== muzzle devices
REAR = [(0.0, 0.0128, 0.0094), (0.0055, 0.0128, 0.0094), (0.0075, 0.0128, 0.0058)]   # counterbore swallowing a 18 mm tip


@part(id="mz_flash_hider", name="Three-Prong Flash Hider", slot="muzzle",
      mods={"recoil": -0.03, "mobility": -0.01},
      props={"suppressed": False, "flash": 0.35},
      desc="Open three-prong hider. Kills most of the muzzle flash.")
def mz_flash_hider(b):
    L = 0.060
    body = shell(b, 'body', REAR + [(0.0210, 0.0128, 0.0058), (0.0245, 0.0114, 0.0080), (0.0585, 0.0114, 0.0080),
                                    (L, 0.0106, 0.0080)], mat='metal', segs=36)
    for k, a in enumerate((30, 150, 270)):
        b.cut(body, radial_box(b, 'slot%d' % k, (0.0088, 0.040, 0.010), 0.009, a, 0.046))
    for s in (-1, 1):
        b.cut(body, b.box('flat%d' % (s + 1), (0.004, 0.012, 0.03), (s * 0.0138, 0.012, 0)))
    b.fx("muzzle", (0, L, 0))


@part(id="mz_compensator", name="Port Compensator", slot="muzzle",
      mods={"recoil": -0.10, "spread": -0.03, "loudness": 0.10, "mobility": -0.015},
      props={"suppressed": False, "flash": 0.8},
      desc="Top-ported compensator that pushes the muzzle down. Louder for the shooter.")
def mz_compensator(b):
    L = 0.056
    body = shell(b, 'body', REAR + [(0.0500, 0.0128, 0.0058), (0.0530, 0.0120, 0.0058), (L, 0.0116, 0.0058)],
                 mat='metal', segs=36)
    for k, yy in enumerate((0.027, 0.037, 0.047)):
        b.cut(body, b.cyl('port%d' % k, 0.0026, 0.012, (0, yy, 0.0085), axis='Z', segs=16))
    for k, yy in enumerate((0.031, 0.043)):
        b.cut(body, b.box('side%d' % k, (0.04, 0.0060, 0.0085), (0, yy, -0.0015)))
    for s in (-1, 1):
        b.cut(body, b.box('flat%d' % (s + 1), (0.004, 0.012, 0.03), (s * 0.0140, 0.012, 0)))
    b.tube('crown', 0.0122, 0.0060, 0.002, (0, L - 0.0006, 0), mat='bare', segs=36)
    b.fx("muzzle", (0, L, 0))


@part(id="mz_brake", name="Tactical Brake", slot="muzzle",
      mods={"recoil": -0.18, "loudness": 0.25, "adsTime": 0.02, "mobility": -0.02},
      props={"suppressed": False, "flash": 1.1},
      desc="Blocky multi-port brake. Big recoil reduction, very loud and flashy.")
def mz_brake(b):
    L = 0.072
    shell(b, 'collar', REAR + [(0.0180, 0.0128, 0.0058)], mat='metal', segs=36)
    body = b.box('body', (0.028, 0.0565, 0.0225), (0, 0.04375, 0), mat='metal', bevel=0.0022)
    b.cut(body, b.cyl('bore', 0.0060, 0.08, (0, 0.044, 0), segs=24))
    for k, yy in enumerate((0.0255, 0.0395, 0.0535)):
        b.cut(body, b.box('port%d' % k, (0.04, 0.0080, 0.0150), (0, yy, 0), bevel=0))
    for k, xx in enumerate((-0.006, 0.006)):
        b.cut(body, b.cyl('top%d' % k, 0.0020, 0.02, (xx, 0.0645, 0.008), axis='Z', segs=12))
    for s in (-1, 1):
        b.cut(body, b.box('cham%d' % (s + 1), (0.012, 0.012, 0.04), (s * 0.017, L + 0.002, 0), rot=(0, 0, s * 30)))
    b.box('jam', (0.0265, 0.003, 0.0135), (0, 0.0145, 0), mat='metal', bevel=0.0006)
    b.fx("muzzle", (0, L, 0))


def _supp_end(b, L, r_face):
    """Front cap details: bore exit, wrench holes."""
    b.tube('cap', r_face - 0.0004, 0.0062, 0.002, (0, L - 0.0006, 0), mat='bare', segs=36)
    for i in range(6):
        a = math.radians(30 + 60 * i)
        b.cyl('wh%d' % i, 0.0014, 0.0012, (0.0105 * math.cos(a), L + 0.0005, 0.0105 * math.sin(a)), axis='Y',
              mat='secondary', segs=10, bevel=0)


@part(id="mz_supp_compact", name="Compact Suppressor", slot="muzzle",
      mods={"loudness": -0.55, "recoil": -0.06, "range": 0.03, "adsTime": 0.06, "mobility": -0.04},
      props={"suppressed": True, "flash": 0.05},
      desc="Short 120 mm can. Quiet enough, light enough.")
def mz_supp_compact(b):
    L = 0.120
    can = b.lathe('can', [(0.0, 0.0130), (0.0110, 0.0130), (0.0140, 0.0176), (0.0175, 0.0186), (0.1130, 0.0186),
                          (0.1170, 0.0176), (L, 0.0150)], mat='primary', segs=40)
    b.cut(can, b.cyl('cbore', 0.0094, 0.012, (0, 0.004, 0), segs=32))
    b.cut(can, b.cyl('fbore', 0.0060, 0.03, (0, L, 0), segs=24))
    for s in (-1, 1):
        b.cut(can, b.box('flat%d' % (s + 1), (0.004, 0.009, 0.03), (s * 0.0143, 0.0055, 0)))
    for k, yy in enumerate((0.030, 0.090)):
        b.tube('band%d' % k, 0.0190, 0.0184, 0.003, (0, yy, 0), mat='metal', segs=40)
    for k in range(5):
        b.tube('groove%d' % k, 0.0189, 0.0184, 0.0012, (0, 0.045 + k * 0.008, 0), mat='secondary', segs=40)
    _supp_end(b, L, 0.0150)
    b.fx("muzzle", (0, L + 0.001, 0))


@part(id="mz_supp_long", name="Long Suppressor", slot="muzzle",
      mods={"loudness": -0.70, "recoil": -0.10, "range": 0.06, "velocity": 0.03, "adsTime": 0.11, "mobility": -0.08},
      props={"suppressed": True, "flash": 0.02},
      desc="200 mm full-size can with a knurled mounting collar. Very quiet, front heavy.")
def mz_supp_long(b):
    L = 0.200
    # knurled collar (y 0..0.030)
    pts = [(0.0, 0.0140)]
    y = 0.003
    while y < 0.027:
        pts += [(y, 0.0150), (y + 0.0012, 0.0158), (y + 0.0024, 0.0150)]
        y += 0.0030
    pts += [(0.0290, 0.0150), (0.0310, 0.0140)]
    col = b.lathe('collar', pts, mat='metal', segs=36)
    b.cut(col, b.cyl('cbore', 0.0094, 0.012, (0, 0.004, 0), segs=32))
    for i in range(24):
        radial_box(b, 'kn%d' % i, (0.0010, 0.022, 0.0012), 0.0157, i * 15, 0.015, mat='metal')
    can = b.lathe('can', [(0.0300, 0.0140), (0.0330, 0.0178), (0.0370, 0.0196), (0.1920, 0.0196), (0.1970, 0.0182),
                          (L, 0.0160)], mat='primary', segs=40)
    b.cut(can, b.cyl('fbore', 0.0060, 0.03, (0, L, 0), segs=24))
    for k, yy in enumerate((0.045, 0.180)):
        b.tube('band%d' % k, 0.0200, 0.0194, 0.004, (0, yy, 0), mat='metal', segs=40)
    for k in range(4):
        b.tube('groove%d' % k, 0.0199, 0.0194, 0.0015, (0, 0.100 + k * 0.010, 0), mat='secondary', segs=40)
    _supp_end(b, L, 0.0160)
    b.fx("muzzle", (0, L + 0.001, 0))


@part(id="mz_supp_box", name="Box Suppressor", slot="muzzle",
      mods={"loudness": -0.65, "recoil": -0.12, "range": 0.04, "adsTime": 0.10, "mobility": -0.07},
      props={"suppressed": True, "flash": 0.04},
      desc="Rectangular-section can that hangs below the bore. Quiet and stubby, but bulky.")
def mz_supp_box(b):
    L = 0.152
    shell(b, 'collar', REAR + [(0.0240, 0.0128, 0.0058)], mat='metal', segs=36)
    for s in (-1, 1):
        b.box('cflat%d' % (s + 1), (0.003, 0.009, 0.014), (s * 0.0125, 0.008, 0), mat='metal', bevel=0.0004)
    body = b.profile('body', [(0.018, 0.0145), (0.144, 0.0145), (0.148, 0.0105), (0.148, -0.0370), (0.142, -0.0430),
                              (0.026, -0.0430), (0.018, -0.0350)], 0.038, mat='primary', bevel=0.0025)
    b.cut(body, b.cyl('rbore', 0.0130, 0.012, (0, 0.019, 0), segs=32))
    plate = b.box('plate', (0.034, 0.004, 0.050), (0, 0.150, -0.0135), mat='metal', bevel=0.0012)
    b.cut(plate, b.cyl('fbore', 0.0062, 0.02, (0, 0.150, 0), segs=24))
    for k in range(3):
        b.cut(plate, b.box('vent%d' % k, (0.022, 0.01, 0.0028), (0, 0.150, -0.016 - k * 0.0065)))
    for s in (-1, 1):
        for k, zz in enumerate((0.003, -0.012, -0.027)):
            b.box('rib%d%d' % (s + 1, k), (0.0016, 0.108, 0.0035), (s * 0.0195, 0.083, zz), mat='secondary', bevel=0.0004)
        for yy in (0.024, 0.140):
            for zz in (0.009, -0.037):
                screw_x(b, 'sc%d_%d_%d' % (s + 1, int(yy * 1000), int(zz * 1000)), s * 0.0193, yy, zz, r=0.0017)
    b.box('belly', (0.020, 0.10, 0.002), (0, 0.083, -0.0438), mat='secondary', bevel=0.0004)
    b.fx("muzzle", (0, 0.152, 0))


# =============================================================================== rails
def _mlok_rail(b, L):
    b.rail('rail', L, (0, -L / 2, 0), mat='metal')
    n = max(1, int(L / 0.010))
    used = n * 0.010 - 0.0048
    y0 = -L / 2 + (L - used) / 2
    gaps = [y0 + i * 0.010 + 0.0052 + 0.0024 for i in range(n - 1)]
    pick = [gaps[0], gaps[-1]] if L < 0.07 else [gaps[1], gaps[len(gaps) // 2], gaps[-2]]
    for k, yy in enumerate(pick):
        b.cyl('screw%d' % k, 0.0021, 0.0010, (0, yy, 0.0060), axis='Z', mat='bare', segs=16, bevel=0.0002)
        b.cyl('hex%d' % k, 0.0009, 0.0004, (0, yy, 0.0066), axis='Z', mat='secondary', segs=6, bevel=0)
        b.box('tnut%d' % k, (0.0075, 0.012, 0.0025), (0, yy, -0.00125), mat='metal', bevel=0.0004)
    b.socket("mount", (0, 0, 0.0095), slot="accessory", label="Accessory")


@part(id="rail_short", name="M-LOK Rail 50 mm", slot="rail", fits=["mlok"], mods={"mobility": -0.003},
      desc="Short Picatinny section for an M-LOK slot.")
def rail_short(b):
    _mlok_rail(b, 0.050)


@part(id="rail_long", name="M-LOK Rail 100 mm", slot="rail", fits=["mlok"], mods={"mobility": -0.006},
      desc="Long Picatinny section for an M-LOK slot.")
def rail_long(b):
    _mlok_rail(b, 0.100)


# =============================================================================== accessories
def _laser(b, finned):
    clamp(b, 0.026, top=0.004, bolts=(0.0,))
    Z = 0.019
    b.profile('body', [(-0.026, 0.004), (0.018, 0.004), (0.022, 0.008), (0.022, 0.030), (0.017, 0.0335),
                       (-0.022, 0.0335), (-0.026, 0.0295)], 0.028, mat='primary', bevel=0.0018)
    b.cyl('bezel', 0.0062, 0.004, (0, 0.024, Z), axis='Y', mat='metal', segs=28, bevel=0.0005)
    b.tube('bezel_r', 0.0062, 0.0042, 0.0015, (0, 0.0265, Z), mat='metal', segs=28)
    lens(b, 'lens', 0.0042, 0.0262, Z)
    b.cyl('diode', 0.0016, 0.0006, (0, 0.0259, Z), axis='Y', mat='emit', segs=12, bevel=0)
    screw_z(b, 'elev', 0.0, 0.008, 0.0338, r=0.0025)
    screw_x(b, 'wind', 0.0143, 0.008, Z, r=0.0025)
    b.box('pad', (0.018, 0.003, 0.016), (0, -0.0265, 0.0185), mat='rubber', bevel=0.0008)
    b.cyl('batt', 0.0065, 0.0025, (-0.0148, -0.010, Z), axis='X', mat='metal', segs=24, bevel=0.0004)
    b.box('batt_slot', (0.0008, 0.008, 0.0012), (-0.0164, -0.010, Z), mat='secondary', bevel=0)
    if finned:
        for k in range(4):
            b.box('fin%d' % k, (0.022, 0.0022, 0.0028), (0, -0.016 + k * 0.006, 0.0348), mat='primary', bevel=0.0004)
    else:
        b.box('ridge', (0.020, 0.010, 0.0014), (0, -0.012, 0.0340), mat='primary', bevel=0.0004)
    b.fx("emit", (0, 0.0270, Z))


@part(id="acc_laser_red", name="Red Laser Module", slot="accessory",
      mods={"spread": -0.12, "adsTime": 0.01, "mobility": -0.005},
      props={"laserColor": "#ff2020"},
      desc="Compact visible red laser. Tightens hip fire.")
def acc_laser_red(b):
    _laser(b, False)


@part(id="acc_laser_green", name="Green Laser Module", slot="accessory",
      mods={"spread": -0.14, "adsTime": 0.01, "mobility": -0.008},
      props={"laserColor": "#20ff40"},
      desc="Compact green laser with a finned heat sink. Brighter dot in daylight.")
def acc_laser_green(b):
    _laser(b, True)


@part(id="acc_laser_box", name="Laser/Illuminator Box", slot="accessory",
      mods={"spread": -0.16, "adsTime": 0.03, "mobility": -0.02},
      props={"laserColor": "#20ff40", "lumens": 200},
      desc="Full-size box unit with a green laser and a flood illuminator.")
def acc_laser_box(b):
    clamp(b, 0.040, top=0.004, bolts=(-0.010, 0.010))
    b.profile('body', [(-0.040, 0.004), (0.030, 0.004), (0.034, 0.008), (0.034, 0.0345), (0.028, 0.0385),
                       (-0.036, 0.0385), (-0.040, 0.0345)], 0.040, mat='primary', bevel=0.0022)
    b.box('face', (0.036, 0.0015, 0.028), (0, 0.0345, 0.022), mat='secondary', bevel=0.0004)
    # laser aperture
    LX, LZ = -0.0105, 0.024
    b.tube('l_bezel', 0.0058, 0.0035, 0.004, (LX, 0.0365, LZ), mat='metal', segs=24)
    lens(b, 'l_lens', 0.0035, 0.0372, LZ, x=LX)
    b.cyl('l_diode', 0.0014, 0.0006, (LX, 0.0360, LZ), axis='Y', mat='emit', segs=12, bevel=0)
    # illuminator
    IX, IZ = 0.0075, 0.0215
    b.tube('i_bezel', 0.0098, 0.0076, 0.005, (IX, 0.0370, IZ), mat='metal', segs=32)
    b.cyl('i_refl', 0.0030, 0.004, (IX, 0.0370, IZ), axis='Y', mat='bare', segs=24, r2=0.0074, bevel=0)
    b.cyl('i_led', 0.0028, 0.0006, (IX, 0.0352, IZ), axis='Y', mat='emit', segs=16, bevel=0)
    lens(b, 'i_lens', 0.0076, 0.0390, IZ, x=IX)
    # adjusters, controls
    for k, xx in enumerate((LX, IX)):
        screw_z(b, 'top%d' % k, xx, 0.016, 0.0389, r=0.0026)
    screw_x(b, 'wind', 0.0203, 0.016, LZ, r=0.0026)
    b.cyl('mode', 0.0075, 0.005, (0, -0.0425, 0.024), axis='Y', mat='metal', segs=24, bevel=0.0006)
    b.box('mode_tab', (0.0025, 0.004, 0.014), (0, -0.045, 0.024), mat='metal', bevel=0.0005)
    b.box('mode_dot', (0.0012, 0.0004, 0.0012), (0.004, -0.0451, 0.030), mat='accent', bevel=0)
    for s in (-1, 1):
        b.box('btn%d' % (s + 1), (0.006, 0.003, 0.009), (s * 0.013, -0.0405, 0.020), mat='rubber', bevel=0.0007)
        for k in range(3):
            b.box('groove%d%d' % (s + 1, k), (0.0008, 0.040, 0.0016), (s * 0.0201, -0.006, 0.014 + k * 0.006),
                  mat='secondary', bevel=0)
    b.cyl('batt', 0.0080, 0.003, (-0.0205, -0.022, 0.024), axis='X', mat='metal', segs=24, bevel=0.0005)
    b.box('port', (0.006, 0.004, 0.004), (0.011, -0.0405, 0.032), mat='secondary', bevel=0.0005)
    b.fx("emit", (LX, 0.0378, LZ))


@part(id="acc_light", name="Weapon Light", slot="accessory",
      mods={"mobility": -0.02, "adsTime": 0.02},
      props={"lumens": 1000},
      desc="Long-gun weapon light with a large crenellated bezel. 1000 lm.")
def acc_light(b):
    AX = 0.0265
    clamp(b, 0.028, top=0.004, bolts=(0.0,))
    b.profile('arm', [(-0.016, 0.004), (0.016, 0.004), (0.012, 0.016), (-0.012, 0.016)], 0.018, mat='metal',
              bevel=0.0012)
    b.lathe('body', [(-0.0680, 0.0098), (-0.0660, 0.0114), (-0.0590, 0.0114), (-0.0575, 0.0126), (0.0280, 0.0126),
                     (0.0430, 0.0178), (0.0450, 0.0182)], loc=(0, 0, AX), mat='primary', segs=36, bevel=0)
    shell(b, 'bezel', [(0.0440, 0.0196, 0.0150), (0.0600, 0.0196, 0.0166), (0.0660, 0.0190, 0.0166)],
          loc=(0, 0, AX), mat='metal', segs=40)
    for i in range(6):
        radial_box(b, 'cren%d' % i, (0.0060, 0.0030, 0.0026), 0.0178, 30 + 60 * i, 0.0672, mat='metal', cz=AX)
    b.cyl('refl', 0.0050, 0.012, (0, 0.0535, AX), axis='Y', mat='bare', segs=32, r2=0.0164, bevel=0)
    b.cyl('led', 0.0045, 0.0008, (0, 0.0480, AX), axis='Y', mat='emit', segs=20, bevel=0)
    lens(b, 'lens', 0.0166, 0.0610, AX)
    for k in range(5):  # body grip rings
        b.tube('grip%d' % k, 0.0130, 0.0124, 0.0025, (0, -0.040 + k * 0.006, AX), mat='secondary', segs=36)
    b.lathe('tail', [(-0.0740, 0.0), (-0.0735, 0.0062), (-0.0700, 0.0070), (-0.0670, 0.0070)],
            loc=(0, 0, AX), mat='rubber', segs=28)
    b.tube('tailring', 0.0117, 0.0098, 0.003, (0, -0.0675, AX), mat='metal', segs=36)
    b.fx("emit", (0, 0.0665, AX))


@part(id="acc_light_compact", name="Compact Light", slot="accessory",
      mods={"mobility": -0.01, "adsTime": 0.01},
      props={"lumens": 500},
      desc="Pistol-style rail light with ambidextrous paddles. Fits long guns too.")
def acc_light_compact(b):
    Z = 0.0185
    clamp(b, 0.022, top=0.004, bolts=(0.0,))
    b.profile('body', [(-0.030, 0.004), (0.022, 0.004), (0.026, 0.007), (0.026, 0.031), (0.021, 0.0335),
                       (-0.024, 0.0335), (-0.030, 0.027)], 0.030, mat='secondary', bevel=0.0022)
    b.tube('bezel', 0.0128, 0.0102, 0.006, (0, 0.028, Z), mat='metal', segs=36)
    b.cyl('refl', 0.0035, 0.006, (0, 0.0285, Z), axis='Y', mat='bare', segs=28, r2=0.0100, bevel=0)
    b.cyl('led', 0.0030, 0.0006, (0, 0.0262, Z), axis='Y', mat='emit', segs=16, bevel=0)
    lens(b, 'lens', 0.0102, 0.0305, Z)
    for s in (-1, 1):
        b.profile('paddle%d' % (s + 1), [(-0.034, 0.008), (-0.018, 0.008), (-0.022, 0.020), (-0.035, 0.021)], 0.0028,
                  loc=(s * 0.0164, 0, 0), mat='rubber', bevel=0.0006)
        for k in range(3):
            b.box('vent%d%d' % (s + 1, k), (0.0008, 0.012, 0.0015), (s * 0.0151, 0.004, 0.012 + k * 0.006),
                  mat='primary', bevel=0)
    b.box('key', (0.004, 0.004, 0.004), (0, 0.0, 0.002), mat='metal', bevel=0)
    b.fx("emit", (0, 0.0310, Z))


@part(id="acc_foregrip_vertical", name="Vertical Foregrip", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.06, "adsTime": 0.03, "mobility": -0.01},
      desc="Full-length vertical grip with finger ridges. Best recoil control.")
def acc_foregrip_vertical(b):
    clamp(b, 0.040, top=0.004, bolts=(-0.012, 0.012), mat='secondary')
    b.box('cap', (0.0288, 0.040, 0.008), (0, 0, 0.008), mat='secondary', bevel=0.002)
    b.lathe('grip', [(0.0100, 0.0148), (0.0200, 0.0158), (0.0300, 0.0150), (0.0400, 0.0160), (0.0500, 0.0150),
                     (0.0600, 0.0160), (0.0700, 0.0152), (0.0800, 0.0161), (0.0960, 0.0163), (0.0980, 0.0160)],
            loc=(0, 0.002, 0), axis='Z', mat='secondary', segs=32, bevel=0)
    b.lathe('end', [(0.0970, 0.0166), (0.1030, 0.0166), (0.1060, 0.0120), (0.1070, 0.0)], loc=(0, 0.002, 0), axis='Z',
            mat='rubber', segs=32)
    for k in range(4):
        b.tube('band%d' % k, 0.0162, 0.0150, 0.002, (0, 0.002, 0.024 + k * 0.020), axis='Z', mat='rubber', segs=32)


@part(id="acc_foregrip_stubby", name="Stubby Grip", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.03, "spread": -0.03, "adsTime": 0.01},
      desc="Short flared hand stop / grip. Light and quick.")
def acc_foregrip_stubby(b):
    clamp(b, 0.036, top=0.004, bolts=(0.0,), mat='secondary')
    b.box('cap', (0.0288, 0.036, 0.007), (0, 0, 0.0075), mat='secondary', bevel=0.002)
    b.lathe('grip', [(0.0090, 0.0136), (0.0250, 0.0138), (0.0380, 0.0158), (0.0460, 0.0180), (0.0490, 0.0182)],
            loc=(0, 0.001, 0), axis='Z', mat='secondary', segs=32, bevel=0)
    b.lathe('end', [(0.0485, 0.0184), (0.0530, 0.0184), (0.0545, 0.0140), (0.0550, 0.0)], loc=(0, 0.001, 0), axis='Z',
            mat='rubber', segs=32)
    for k in range(3):
        b.tube('band%d' % k, 0.0141, 0.0132, 0.0018, (0, 0.001, 0.016 + k * 0.007), axis='Z', mat='rubber', segs=32)


@part(id="acc_foregrip_angled", name="Angled Foregrip", slot="accessory", fits=["bottom"],
      mods={"adsTime": -0.04, "recoil": -0.02, "mobility": -0.01},
      desc="Low-profile angled grip. Faster to shoulder, less leverage than a vertical grip.")
def acc_foregrip_angled(b):
    clamp(b, 0.050, top=0.004, bolts=(-0.016, 0.016), mat='secondary')
    pts = [(0.048, 0.004), (-0.038, 0.004), (-0.044, 0.010), (-0.046, 0.030), (-0.041, 0.043), (-0.031, 0.048),
           (-0.022, 0.0465), (-0.012, 0.035), (0.006, 0.021), (0.030, 0.0125), (0.048, 0.0085)]
    b.profile('body', pts, 0.026, mat='secondary', bevel=0.0025)
    inset = [(0.030, 0.007), (-0.034, 0.007), (-0.040, 0.013), (-0.041, 0.028), (-0.036, 0.038), (-0.028, 0.041),
             (-0.016, 0.032), (0.004, 0.017), (0.030, 0.0102)]
    for s in (-1, 1):
        b.profile('inset%d' % (s + 1), inset, 0.0012, loc=(s * 0.0131, 0, 0), mat='rubber', bevel=0.0003)
    ridges(b, 'ridge', (-0.012, 0.035), (0.006, 0.021), 4, 0.022)



@part(id="acc_handstop", name="Hand Stop", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.03, "mobility": -0.005},
      desc="Small ramped hand stop for a consistent support-hand index.")
def acc_handstop(b):
    clamp(b, 0.036, top=0.004, bolts=(0.0,), mat='secondary')
    b.profile('body', [(-0.024, 0.004), (0.020, 0.004), (0.022, 0.008), (0.0185, 0.026), (0.0125, 0.030),
                       (0.0065, 0.0285), (-0.024, 0.0100)], 0.024, mat='secondary', bevel=0.0018)
    ridges(b, 'ridge', (-0.024, 0.010), (0.0065, 0.0285), 4, 0.020)



@part(id="acc_bipod", name="Folding Bipod", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.08, "spread": -0.05, "mobility": -0.08, "adsTime": 0.06},
      desc="Rail-mount bipod shown folded forward. Steadier, heavy to swing.")
def acc_bipod(b):
    Z = 0.0185
    clamp(b, 0.030, top=0.004, bolts=(0.0,))
    b.cyl('lever', 0.0028, 0.016, (-0.0195, 0.006, -0.0018), axis='Y', mat='metal', segs=12, bevel=0.0005)
    b.profile('house', [(-0.022, 0.004), (0.020, 0.004), (0.024, 0.010), (0.024, 0.0215), (0.016, 0.027),
                        (-0.018, 0.027), (-0.022, 0.022)], 0.026, mat='primary', bevel=0.0018)
    b.cyl('pivot', 0.0045, 0.044, (0, 0.014, Z), axis='X', mat='bare', segs=16)
    turret(b, 'tension', (0, -0.006, 0.0305), 'Z', 0.0065, 0.007, n=14)
    for s in (-1, 1):
        x = s * 0.0165
        b.box('yoke%d' % (s + 1), (0.008, 0.016, 0.014), (x, 0.014, Z), mat='metal', bevel=0.0012)
        b.cyl('upper%d' % (s + 1), 0.0056, 0.100, (x, 0.068, Z), axis='Y', mat='metal', segs=20)
        b.cyl('lower%d' % (s + 1), 0.0043, 0.060, (x, 0.145, Z), axis='Y', mat='bare', segs=16)
        for k in range(5):
            b.tube('notch%d%d' % (s + 1, k), 0.0046, 0.0043, 0.0012, (x, 0.124 + k * 0.009, Z), mat='metal', segs=16)
        b.cyl('btn%d' % (s + 1), 0.0022, 0.003, (x + s * 0.0058, 0.112, Z), axis='X', mat='bare', segs=12)
        b.tube('collar%d' % (s + 1), 0.0066, 0.0055, 0.008, (x, 0.114, Z), mat='metal', segs=20)
        b.lathe('foot%d' % (s + 1), [(0.172, 0.0048), (0.176, 0.0070), (0.184, 0.0068), (0.188, 0.0040), (0.189, 0.0)],
                loc=(x, 0, Z), mat='rubber', segs=20)
