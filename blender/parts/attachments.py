"""Shared cross-platform attachments: optics, muzzle devices, M-LOK rails and rail accessories (v2 remodel).

Conventions (see harness/CONTRACT.md):
  optic      origin = bottom centre of the mount on the rail top surface, mount centred lengthwise
  muzzle     origin = bore axis at the rear face, extends +Y
  rail       origin = bottom centre at mid-length, teeth up (+Z); socket `mount` at z = 0.0095
  accessory  origin = centre of the clamp underside on the rail top; modelled on a TOP rail (+Z up)
"""
import math
import bmesh
import bpy
from lib import part, _AXIS, _xf


# =============================================================================== helpers
def S(y, w, h, r, z=0.0, x=0.0, rt=None, rb=None):
    """Loft section by centre."""
    return dict(y=y, w=w, h=h, r=r, z=z, x=x, rt=rt, rb=rb)


def B(y, w, bot, top, r, rt=None, rb=None, x=0.0):
    """Loft section by bottom / top z."""
    return dict(y=y, w=w, h=top - bot, r=r, z=(top + bot) / 2, x=x, rt=rt, rb=rb)


def vloft(b, name, secs, mat='primary', bevel=0.0, interp=3, segs=6):
    """Loft running up +Z. secs: dict(z=, w= (X width), d= (Y depth), r=, y= (Y offset), x=)."""
    out = [dict(y=s['z'], w=s['w'], h=s['d'], r=s.get('r', 0.002), z=-s.get('y', 0.0), x=s.get('x', 0.0),
                rt=s.get('rt'), rb=s.get('rb')) for s in secs]
    return b.loft(name, out, rot=(90, 0, 0), mat=mat, bevel=bevel, interp=interp, segs=segs)


def xsec(b, name, pts, length, y=0.0, mat='primary', bevel=0.0008, round=0.0, x=0.0, z=0.0):
    """Cross-section in the XZ plane, pts = [(x, z), ...], extruded along Y (centred on y)."""
    return b.profile(name, [(-px, pz) for (px, pz) in pts], length, loc=(x, y, z), rot=(0, 0, 90), mat=mat,
                     bevel=bevel, round=round)


def cut(b, target, cutter):
    """b.cut that keeps the target intact if the exact boolean collapses it (prints a warning)."""
    keep = target.data.copy()
    b.cut(target, cutter)
    if len(target.data.polygons) == 0:
        print('!! cut collapsed', target.name, '- reverted')
        bad = target.data
        target.data = keep
        bpy.data.meshes.remove(bad)
    else:
        bpy.data.meshes.remove(keep)
    return target


def xform(ob, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Apply an extra transform on top of an object's own placement."""
    ob.matrix_basis = _xf(loc, rot) @ ob.matrix_basis
    return ob


class Frame:
    """Build in a local frame: every primitive created inside the block is moved by loc/rot on exit.
    Only cut objects that were created inside the same block."""
    def __init__(self, b, loc=(0, 0, 0), rot=(0, 0, 0)):
        self.b, self.M = b, _xf(loc, rot)

    def __enter__(self):
        self.before = set(o.name for o in self.b.objs)
        return self

    def __exit__(self, *a):
        for o in self.b.objs:
            if o.name not in self.before:
                o.matrix_basis = self.M @ o.matrix_basis


def shell(b, name, pts, loc=(0, 0, 0), axis='Y', mat='primary', segs=48, bevel=0.0003, rot=(0, 0, 0), node=None):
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


def knurl_y(b, name, y, length, r, n=36, cx=0.0, cz=0.0, mat='metal', depth=0.0007, core=True, a0=0.0):
    """Straight knurl band around the Y axis (outer radius r)."""
    if core:
        b.cyl(name + '_core', r - depth * 0.6, length, (cx, y, cz), axis='Y', mat=mat, segs=max(32, n), bevel=0.0002)
    w = 2 * math.pi * r / n * 0.48
    for i in range(n):
        radial_box(b, '%s%d' % (name, i), (w, length, depth), r - depth / 2, a0 + 360.0 * i / n, y, mat=mat, cx=cx, cz=cz)


def knurl_z(b, name, z0, z1, r, n, mat='metal', depth=0.0008):
    """Straight knurl around the local Z axis (used inside a Frame)."""
    zc, ln = (z0 + z1) / 2, z1 - z0
    if n <= 0:  # smooth cap
        b.cyl(name + '_core', r, ln, (0, 0, zc), axis='Z', mat=mat, segs=40, bevel=0.0003)
        return
    b.cyl(name + '_core', r - depth * 0.6, ln, (0, 0, zc), axis='Z', mat=mat, segs=max(32, n), bevel=0.0002)
    w = 2 * math.pi * r / n * 0.48
    for i in range(n):
        a = 360.0 * i / n
        ar = math.radians(a)
        b.box('%s%d' % (name, i), (depth, w, ln), ((r - depth / 2) * math.cos(ar), (r - depth / 2) * math.sin(ar), zc),
              rot=(0, 0, a), mat=mat, bevel=0)


def turret(b, name, loc, rot=(0, 0, 0), r=0.007, h=0.010, n=24, mat='metal', boss=True, boss_r=None, ticks=20,
           cap='slot', base_mat='primary'):
    """Adjustment turret / dial built along local +Z then placed with loc/rot (rot (0,90,0) = +X, (0,-90,0) = -X).
    Boss (blends into the housing), tick-marked skirt, knurled cap, drive or index on top."""
    with Frame(b, loc, rot):
        z = 0.0
        if boss:
            br = boss_r or r * 1.12
            bh = h * 0.24
            b.lathe(name + '_boss', [(-0.0025, br), (bh * 0.65, br), (bh, br * 0.93), (bh, r * 0.7)], axis='Z',
                    mat=base_mat, segs=40)
            z = bh
        sh = h * 0.22
        b.lathe(name + '_sk', [(z - 0.0002, r * 0.96), (z + sh, r * 0.96), (z + sh, r * 0.8)], axis='Z', mat=mat, segs=40)
        if ticks:
            for i in range(ticks):
                a = 360.0 * i / ticks
                ar = math.radians(a)
                ln = sh * (0.8 if i % 5 == 0 else 0.45)
                b.box('%s_t%d' % (name, i), (0.0004, 0.00042, ln),
                      (r * 0.96 * math.cos(ar), r * 0.96 * math.sin(ar), z + sh - ln / 2 - 0.0001),
                      rot=(0, 0, a), mat='mark', bevel=0)
        z += sh
        kz1 = h - max(0.0008, h * 0.1)
        knurl_z(b, name + '_kn', z, kz1, r, n, mat=mat, depth=min(0.0009, r * 0.12))
        b.lathe(name + '_top', [(kz1 - 0.0002, r * 0.9), (h - 0.0005, r * 0.9), (h, r * 0.78), (h, 0.0)], axis='Z',
                mat=mat, segs=40)
        if cap == 'slot':
            b.screw(name + '_scr', (0, 0, h), axis='Z', r=r * 0.45, height=0.0008, kind='slot', mat='bare')
        elif cap == 'hex':
            b.screw(name + '_scr', (0, 0, h), axis='Z', r=r * 0.42, height=0.0008, kind='hex', mat='bare')
        else:
            b.cyl(name + '_disc', r * 0.55, 0.0004, (0, 0, h + 0.0001), axis='Z', mat='bare', segs=28, bevel=0)
        b.box(name + '_ix', (r * 0.3, 0.0007, 0.0004), (r * 0.62, 0, h - 0.0001), mat='accent', bevel=0)


def clamp(b, length, y=0.0, top=0.005, bolts=(0.0,), mat='metal', name='clamp', lever=False, w=0.0288):
    """Picatinny clamp resting on the rail top (z = 0): chamfered base, hooked jaws, cross-bolts with torx heads,
    hex nuts on bosses, optional QD throw lever on the right."""
    L = length
    b.loft(name + '_base', [B(y - L / 2, w - 0.003, 0.0, top - 0.0008, 0.0008),
                            B(y - L / 2 + 0.0013, w, 0.0, top, 0.0012, rb=0.0003),
                            B(y + L / 2 - 0.0013, w, 0.0, top, 0.0012, rb=0.0003),
                            B(y + L / 2, w - 0.003, 0.0, top - 0.0008, 0.0008)], mat=mat, bevel=0.0004, interp=1)
    J = [(0.0106, 0.0006), (w / 2, 0.0006), (w / 2, -0.0046), (w / 2 - 0.0011, -0.0060), (0.0087, -0.0060),
         (0.0082, -0.0055), (0.0082, -0.0047), (0.0106, -0.0044)]
    for s in (-1, 1):
        xsec(b, '%s_jaw%d' % (name, s + 1), [(s * px, pz) for (px, pz) in J], L - 0.0008, y, mat=mat, bevel=0.0005)
    for k, by in enumerate(bolts):
        yy = y + by
        zb = -0.0026
        b.cyl('%s_bolt%d' % (name, k), 0.0020, w + 0.004, (0, yy, zb), axis='X', mat='bare', segs=12, bevel=0)
        for s in (-1, 1):
            b.cyl('%s_boss%d%d' % (name, k, s + 1), 0.0040, 0.0012, (s * (w / 2 + 0.0005), yy, zb), axis='X', mat=mat,
                  segs=24, bevel=0.0003)
        b.screw('%s_head%d' % (name, k), (-(w / 2 + 0.0011), yy, zb), axis='-X', r=0.0034, height=0.0018, kind='torx',
                mat='metal')
        if lever and k == 0:
            px = w / 2 + 0.0011
            b.cyl('%s_piv' % name, 0.0042, 0.0026, (px + 0.0013, yy, zb), axis='X', mat='metal', segs=24, bevel=0.0004)
            tail = min(0.026, L * 0.9)
            pts = []
            for i in range(13):
                a = math.radians(-110 + 220 * i / 12)
                pts.append((yy + 0.0052 * math.cos(a), zb + 0.0052 * math.sin(a)))
            pts += [(yy - tail + 0.004, zb + 0.0026), (yy - tail + 0.0008, zb + 0.0018), (yy - tail, zb + 0.0002),
                    (yy - tail + 0.0008, zb - 0.0014), (yy - tail + 0.004, zb - 0.0022)]
            b.profile('%s_lever' % name, pts, 0.0024, loc=(px + 0.0038, 0, 0), mat='metal', bevel=0.0004, round=0.0008)
            b.screw('%s_lnut' % name, (px + 0.0050, yy, zb), axis='X', r=0.0022, height=0.0010, kind='hex', mat='bare')
        else:
            b.cyl('%s_nut%d' % (name, k), 0.0046, 0.0034, (w / 2 + 0.0028, yy, zb), axis='X', mat='metal', segs=6,
                  bevel=0.0004)
            b.cyl('%s_tip%d' % (name, k), 0.0019, 0.0012, (w / 2 + 0.0050, yy, zb), axis='X', mat='bare', segs=12,
                  bevel=0.0002)


def ring(b, name, y, AX, R, wy, base_z, mat='metal', stanchion=True, lighten=True):
    """Scope ring around the Y axis at height AX: band, horizontally split cap with ears and torx screws, and a
    waisted stanchion down to base_z that is saddled to the tube."""
    ro = R + 0.0034
    band = b.tube(name, ro, R - 0.0001, wy, (0, y, AX), mat=mat, segs=48, bevel=0.0006)
    ez = AX + 0.0030
    ears = []
    for s in (-1, 1):
        ears.append(b.loft('%s_ear%d' % (name, s + 1),
                           [B(y - wy / 2, 0.0074, ez - 0.0046, ez + 0.0044, 0.0016, x=s * (ro + 0.0006)),
                            B(y + wy / 2, 0.0074, ez - 0.0046, ez + 0.0044, 0.0016, x=s * (ro + 0.0006))],
                           mat=mat, bevel=0.0004, interp=0))
        for j in ((-1, 1) if wy >= 0.0095 else (0,)):
            b.screw('%s_s%d%d' % (name, s + 1, j + 1), (s * (ro + 0.0009), y + j * wy * 0.25, ez + 0.0044), axis='Z',
                    r=0.0013, height=0.0010, kind='torx', mat='metal')
    for k, tgt in enumerate([band] + ears):
        cut(b, tgt, b.box('%s_gap%d' % (name, k), (2 * ro + 0.03, wy + 0.004, 0.00045), (0, y, ez), bevel=0))
    if stanchion:
        top = AX - R * 0.45
        hgt = top - base_z
        z3 = AX - R - 0.002
        secs = [dict(z=base_z, w=0.0225, d=wy, r=0.0015, y=y)]
        if z3 - base_z > 0.008:
            secs.append(dict(z=base_z + (z3 - base_z) * 0.45, w=0.0175, d=wy, r=0.0015, y=y))
        if z3 - base_z > 0.002:
            secs.append(dict(z=z3, w=0.0215, d=wy, r=0.0015, y=y))
        secs.append(dict(z=top, w=2 * ro * 0.96, d=wy, r=0.0015, y=y))
        st = vloft(b, name + '_st', secs, mat=mat, bevel=0.0005, interp=2)
        cut(b, st, b.cyl(name + '_stc', R + 0.0002, wy + 0.01, (0, y, AX), segs=48))
        if lighten and hgt > 0.012:
            cut(b, st, b.stadium(name + '_lh', hgt * 0.42, min(0.0055, wy * 0.45), 0.04,
                                (0, y, base_z + hgt * 0.42), long='Z', deep='X'))


def pig_pad(b, y, top, bot, cut_r, AX, mat='metal', cut_y=None, L=0.031, w=0.024):
    """Flat pad (30 x 22 mm clear) for a piggyback sight, saddled over a tube of radius cut_r around the optical
    axis. Adds socket `piggyback` at its top centre. cut_y = (y0, y1) limits the saddle cut along Y."""
    pad = b.loft('pig_pad', [B(y - L / 2, w - 0.002, bot, top - 0.0006, 0.0008), B(y - L / 2 + 0.0005, w, bot, top, 0.0010),
                             B(y + L / 2 - 0.0005, w, bot, top, 0.0010), B(y + L / 2, w - 0.002, bot, top - 0.0006, 0.0008)],
                 mat=mat, bevel=0.0004, interp=1)
    y0, y1 = cut_y or (y - L / 2 - 0.005, y + L / 2 + 0.005)
    cut(b, pad, b.cyl('pig_pad_c', cut_r, y1 - y0, (0, (y0 + y1) / 2, AX), segs=48))
    b.socket("piggyback", (0, y, top), "piggyback")


def off_pad(b, y, px, pz, root, L=0.030, w=0.021, th=0.0036, mat='metal'):
    """Flat pad (30 x 21 mm) for an offset sight on the shooter's right, canted 45 degrees: face centre (px, y, pz),
    face normal (+0.707, 0, +0.707). root = [(x, z), ...] closes the bracket section inboard, listed from under the
    pad round to above it. Adds socket `offset`, rolled 45 degrees so the sight's +Z is the face normal."""
    k = math.sqrt(0.5)
    c, d = (px - w / 2 * k, pz + w / 2 * k), (px + w / 2 * k, pz - w / 2 * k)
    br = xsec(b, 'off_pad', [c, d, (d[0] - th * k, d[1] - th * k)] + list(root), L, y=y, mat=mat, bevel=0.0006)
    for j, dy in enumerate((-1, 1)):  # index notches across the face ends
        cut(b, br, b.box('off_pad_n%d' % j, (w * 0.5, 0.0012, 0.0010), (px, y + dy * (L / 2 - 0.0022), pz), rot=(0, 45, 0),
                         bevel=0))
    b.socket("offset", (px, y, pz), "offset", rot=(0, 45, 0), label="Offset Sight")


def lens(b, name, r, y, z, x=0.0):
    b.cyl(name, r, 0.0008, (x, y, z), axis='Y', mat='lens', segs=40, bevel=0)


def fenced_button(b, name, x, y, z, side, w=0.0055, h=0.0042):
    """Rubber push button on a side face (side = +1 right / -1 left) with two guard ribs."""
    b.box(name, (0.0016, w, h), (x + side * 0.0006, y, z), mat='rubber', bevel=0.0006)
    for k, dy in enumerate((-1, 1)):
        b.box('%s_f%d' % (name, k), (0.0024, 0.0012, h + 0.0016), (x + side * 0.0008, y + dy * (w / 2 + 0.0009), z),
              mat='primary', bevel=0.0004)


def rounded_ridges(b, name, p0, p1, n, width, mat='rubber', h=0.0016, d=0.0024):
    """n soft ridges along the straight edge p0 -> p1 of a side profile (points (y, z), outward = up)."""
    dy, dz = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dy, dz)
    ang = math.degrees(math.atan2(dz, dy))
    ny, nz = -dz / ln, dy / ln
    if nz < 0:
        ny, nz = -ny, -nz
    for k in range(n):
        t = (k + 0.5) / n
        b.cyl('%s%d' % (name, k), d / 2, width, (0, p0[0] + dy * t + ny * h * 0.25, p0[1] + dz * t + nz * h * 0.25),
              axis='X', mat=mat, segs=14, bevel=0.0003)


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
    body = b.loft('r_body', [B(yr - 0.0115, 0.025, 0.003, 0.0118, 0.002, rt=0.0035),
                             B(yr - 0.0090, 0.0288, 0.003, 0.0148, 0.002, rt=0.0045),
                             B(yr + 0.0060, 0.0288, 0.003, 0.0142, 0.002, rt=0.0045),
                             B(yr + 0.0115, 0.025, 0.003, 0.0102, 0.002, rt=0.0035)], bevel=0.0006)
    cut(b, body, b.stadium('r_pocket', 0.013, 0.0045, 0.0018, (-0.0144, yr, 0.0085), long='Y', deep='X'))
    for s in (-1, 1):  # protective wings with lightening slots
        wing = b.profile('r_wing%d' % (s + 1), [(yr - 0.0095, 0.011), (yr + 0.0075, 0.011), (yr + 0.0045, 0.031),
                                                (yr - 0.0005, 0.0395), (yr - 0.0060, 0.0395), (yr - 0.0095, 0.031)],
                         0.0035, loc=(s * 0.0108, 0, 0), round=0.0011, bevel=0.0004)
        cut(b, wing, b.stadium('r_wl%d' % (s + 1), 0.011, 0.0034, 0.01, (s * 0.0108, yr - 0.0028, 0.0225),
                              long='Z', deep='X'))
        b.screw('r_hp%d' % (s + 1), (s * 0.01255, yr + 0.0005, 0.0130), axis='X' if s > 0 else '-X', r=0.0021,
                height=0.0007, kind='slot', mat='bare')
    pts = [(0.0062, 0.0125), (0.0062, SL)]
    pts += [(0.0062 * math.cos(math.pi * k / 12), SL + 0.0062 * math.sin(math.pi * k / 12)) for k in range(1, 12)]
    pts += [(-0.0062, SL), (-0.0062, 0.0125)]
    leaf = xsec(b, 'r_leaf', pts, 0.003, y=yr, mat='metal', bevel=0.0005)
    cut(b, leaf, b.cyl('r_ap_c', 0.0019, 0.01, (0, yr, SL), segs=20))
    cut(b, leaf, b.stadium('r_leaf_lh', 0.009, 0.0042, 0.01, (0, yr, 0.0205), long='Z', deep='Y'))
    b.tube('r_ap', 0.0039, 0.0019, 0.0046, (0, yr, SL), mat='metal', segs=28)
    b.cyl('r_hinge', 0.0024, 0.0218, (0, yr + 0.0005, 0.0130), axis='X', mat='bare', segs=16)
    turret(b, 'r_wind', (0.0144, yr - 0.004, 0.0085), rot=(0, 90, 0), r=0.0040, h=0.0042, n=16, boss=False, ticks=0,
           cap='slot')
    b.box('r_detent', (0.008, 0.0035, 0.0014), (0, yr - 0.0078, 0.0146), mat='metal', bevel=0.0004)
    # ---------------- front post (y = +0.05)
    yf = 0.05
    clamp(b, 0.022, y=yf, top=0.004, name='fc')
    b.loft('f_body', [B(yf - 0.0115, 0.025, 0.003, 0.0105, 0.002, rt=0.0035),
                      B(yf - 0.0060, 0.0288, 0.003, 0.0142, 0.002, rt=0.0045),
                      B(yf + 0.0090, 0.0288, 0.003, 0.0148, 0.002, rt=0.0045),
                      B(yf + 0.0115, 0.025, 0.003, 0.0118, 0.002, rt=0.0035)], bevel=0.0006)
    for s in (-1, 1):  # ears
        ear = b.profile('f_ear%d' % (s + 1), [(yf - 0.0045, 0.011), (yf + 0.0065, 0.011), (yf + 0.0050, 0.0365),
                                              (yf + 0.0025, 0.0395), (yf - 0.0020, 0.0390), (yf - 0.0045, 0.0350)],
                        0.003, loc=(s * 0.0085, 0, 0), mat='metal', round=0.0010, bevel=0.0004)
        cut(b, ear, b.stadium('f_el%d' % (s + 1), 0.008, 0.0028, 0.01, (s * 0.0085, yf + 0.0012, 0.0215),
                             long='Z', deep='X'))
        b.screw('f_hp%d' % (s + 1), (s * 0.0100, yf - 0.0015, 0.0135), axis='X' if s > 0 else '-X', r=0.0020,
                height=0.0007, kind='slot', mat='bare')
    xsec(b, 'f_leaf', [(-0.0070, 0.0115), (0.0070, 0.0115), (0.0070, 0.0175), (0.0045, 0.0205), (-0.0045, 0.0205),
                       (-0.0070, 0.0175)], 0.0050, y=yf + 0.001, mat='metal', bevel=0.0005)
    b.cyl('f_hinge', 0.0024, 0.0200, (0, yf - 0.0015, 0.0135), axis='X', mat='bare', segs=16)
    turret(b, 'f_drum', (0, yf + 0.001, 0.0200), r=0.0030, h=0.0040, n=14, boss=False, ticks=0, cap='plain')
    b.cyl('f_post_cone', 0.0016, 0.0050, (0, yf + 0.001, 0.0265), axis='Z', mat='metal', segs=10, r2=0.0010, bevel=0)
    b.box('f_post', (0.0018, 0.0018, 0.0048), (0, yf + 0.001, 0.0306), mat='metal', bevel=0.0002)
    b.box('f_dot', (0.0010, 0.0003, 0.0010), (0, yf + 0.001 - 0.00105, 0.0322), mat='accent', bevel=0)
    b.fx("sight", (0, yr, SL))


@part(id="opt_micro_dot", name="Micro Dot", slot="optic", fits=["micro", "pic"],
      mods={"adsTime": 0.02, "spread": -0.02},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.30},
      desc="Tiny open-emitter dot for slide cuts; sits low enough to co-witness.")
def opt_micro_dot(b):
    SL = 0.0125
    b.loft('plate', [B(-0.0145, 0.020, 0.0, 0.003, 0.0008), B(-0.0132, 0.022, 0.0, 0.003, 0.0010),
                     B(0.0132, 0.022, 0.0, 0.003, 0.0010), B(0.0145, 0.020, 0.0, 0.003, 0.0008)],
           mat='metal', bevel=0.0004, interp=1)
    h = b.loft('housing', [B(-0.0140, 0.0200, 0.0025, 0.0112, 0.0025, rt=0.0045),
                           B(-0.0122, 0.0222, 0.0025, 0.0130, 0.0025, rt=0.0055),
                           B(-0.0030, 0.0222, 0.0025, 0.0138, 0.0025, rt=0.0055),
                           B(0.0050, 0.0222, 0.0025, 0.0192, 0.0025, rt=0.0065),
                           B(0.0110, 0.0221, 0.0025, 0.0219, 0.0025, rt=0.0070),
                           B(0.0138, 0.0204, 0.0025, 0.0210, 0.0025, rt=0.0065)], bevel=0.0006)
    cut(b, h, b.loft('win_c', [S(-0.0015, 0.0166, 0.0140, 0.0035, SL + 0.0005), S(0.020, 0.0166, 0.0140, 0.0035, SL + 0.0005)],
                    interp=0))
    for s in (-1, 1):  # recessed side panels on the cheeks
        cut(b, h, b.stadium('pocket%d' % (s + 1), 0.0085, 0.0034, 0.0012, (s * 0.0111, 0.0040, 0.0090), long='Y', deep='X'))
    cut(b, h, b.cyl('batt_c', 0.0046, 0.0024, (0, -0.0088, 0.0136), axis='Z', segs=32))
    b.screw('batt', (0, -0.0088, 0.0124), axis='Z', r=0.0042, height=0.0012, kind='slot', mat='bare')
    b.box('glass', (0.0166, 0.0008, 0.0140), (0, 0.0105, SL + 0.0005), rot=(6, 0, 0), mat='lens', bevel=0)
    b.loft('emitter', [B(-0.0036, 0.0080, 0.0056, 0.0108, 0.0012), B(-0.0012, 0.0074, 0.0056, 0.0102, 0.0012)],
           mat='secondary', bevel=0.0003, interp=0)
    b.cyl('led', 0.0007, 0.0006, (0, -0.0010, 0.0085), axis='Y', mat='emit', segs=12, bevel=0)
    b.screw('elev', (0.0058, -0.0062, 0.0134), axis='Z', r=0.0013, height=0.0006, kind='slot', mat='bare')
    b.screw('wind', (0.0111, -0.0064, 0.0072), axis='X', r=0.0013, height=0.0006, kind='slot', mat='bare')
    for s in (-1, 1):
        b.box("btn%d" % (s + 1), (0.0012, 0.0040, 0.0028), (s * 0.0114, -0.0100, 0.0072), mat="rubber", bevel=0.0004)
    b.fx("sight", (0, 0.0095, SL))


@part(id="opt_reflex", name="Open Reflex", slot="optic", fits=["pic"],
      mods={"adsTime": 0.03},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.25},
      desc="Open-window reflex on a low mount. Wide view, quick pickup.")
def opt_reflex(b):
    SL = 0.0315
    clamp(b, 0.036, top=0.005, bolts=(0.0,))
    base = b.loft('base', [B(-0.0260, 0.0230, 0.004, 0.0112, 0.002, rt=0.0035),
                           B(-0.0225, 0.0280, 0.004, 0.0145, 0.0025, rt=0.0040),
                           B(0.0190, 0.0280, 0.004, 0.0145, 0.0025, rt=0.0040),
                           B(0.0255, 0.0230, 0.004, 0.0100, 0.002, rt=0.0035)], bevel=0.0006)
    cut(b, base, b.stadium('pocket', 0.012, 0.0042, 0.0016, (-0.0140, 0.0030, 0.0092), long='Y', deep='X'))
    cut(b, base, b.stadium('rgroove', 0.016, 0.0016, 0.0012, (0.0140, 0.0060, 0.0072), long='Y', deep='X'))
    for s in (-1, 1):  # split line between the mount base and the sight body
        cut(b, base, b.box('split%d' % (s + 1), (0.0016, 0.060, 0.0006), (s * 0.0140, 0.0, 0.0058), bevel=0))
    b.box('hood_rib', (0.0180, 0.0040, 0.0014), (0, 0.0145, 0.0473), mat='primary', bevel=0.0005)
    hood = b.loft('hood', [S(0.0102, 0.0312, 0.0332, 0.0055, 0.0295, rb=0.003),
                           S(0.0145, 0.0325, 0.0345, 0.0062, 0.0296, rb=0.003),
                           S(0.0190, 0.0340, 0.0362, 0.0070, 0.0299, rb=0.003)], bevel=0.0007, interp=2)
    cut(b, hood, b.loft('hood_c', [S(0.0, 0.0260, 0.0235, 0.0040, SL), S(0.03, 0.0260, 0.0235, 0.0040, SL)], interp=0))
    for s in (-1, 1):  # gussets bracing the hood
        b.profile('gus%d' % (s + 1), [(0.0030, 0.0140), (0.0115, 0.0140), (0.0115, 0.0270)], 0.0030,
                  loc=(s * 0.0142, 0, 0), round=0.0010, bevel=0.0004)
    b.box('glass', (0.0260, 0.0009, 0.0235), (0, 0.0148, SL), rot=(7, 0, 0), mat='lens', bevel=0)
    b.loft('emit_house', [B(-0.0210, 0.0105, 0.0120, 0.0198, 0.0018, rt=0.0040),
                          B(-0.0170, 0.0115, 0.0120, 0.0215, 0.0020, rt=0.0045),
                          B(-0.0085, 0.0110, 0.0120, 0.0210, 0.0020, rt=0.0045)], mat='secondary', bevel=0.0004, interp=2)
    b.box('emit_win', (0.0060, 0.0006, 0.0040), (0, -0.0083, 0.0175), mat='secondary', bevel=0)
    b.cyl('led', 0.0008, 0.0006, (0, -0.0080, 0.0175), axis='Y', mat='emit', segs=12, bevel=0)
    b.screw('elev', (0, -0.0150, 0.0213), axis='Z', r=0.0021, height=0.0008, kind='slot', mat='bare')
    b.cyl('wind_boss', 0.0030, 0.0008, (0.0144, -0.0020, 0.0095), axis='X', mat='primary', segs=24, bevel=0.0002)
    b.screw('wind', (0.0148, -0.0020, 0.0095), axis='X', r=0.0021, height=0.0008, kind='slot', mat='bare')
    for k, yy in enumerate((-0.0185, -0.0110)):
        fenced_button(b, 'btn%d' % k, -0.0140, yy, 0.0094, -1, w=0.0050, h=0.0040)
    turret(b, 'batt', (0.0140, -0.0170, 0.0094), rot=(0, 90, 0), r=0.0042, h=0.0017, n=20, boss=False, ticks=0,
           cap='slot')
    b.fx("sight", (0, 0.0145, SL))


@part(id="opt_holo", name="Holo Sight", slot="optic", fits=["pic"],
      mods={"adsTime": 0.05, "mobility": -0.01},
      props={"zoom": 1, "reticle": "circle", "eyeRelief": 0.22},
      desc="Boxy holographic sight with a full hood. Circle-dot reticle for fast close work.")
def opt_holo(b):
    SL = 0.0365
    clamp(b, 0.05, y=0.004, top=0.005, bolts=(-0.012, 0.012), lever=True)
    base = b.loft('base', [B(-0.0480, 0.0260, 0.004, 0.0170, 0.002, rt=0.0035),
                           B(-0.0440, 0.0320, 0.004, 0.0205, 0.0025, rt=0.0045),
                           B(0.0400, 0.0320, 0.004, 0.0205, 0.0025, rt=0.0045),
                           B(0.0460, 0.0260, 0.004, 0.0150, 0.002, rt=0.0035)], bevel=0.0007)
    for s in (-1, 1):
        cut(b, base, b.stadium('bgrv%d' % (s + 1), 0.0560, 0.0022, 0.0014, (s * 0.0160, -0.0120, 0.0110), long='Y',
                               deep='X'))
    hood = b.loft('hood', [S(-0.0205, 0.0362, 0.0330, 0.0060, SL, rb=0.003),
                           S(-0.0175, 0.0380, 0.0345, 0.0070, SL, rb=0.003),
                           S(0.0385, 0.0380, 0.0345, 0.0070, SL, rb=0.003),
                           S(0.0425, 0.0396, 0.0365, 0.0078, SL + 0.0003, rb=0.003)], bevel=0.0008, interp=2)
    cut(b, hood, b.loft('hood_c', [S(-0.03, 0.0300, 0.0255, 0.0030, SL + 0.0005), S(0.05, 0.0300, 0.0255, 0.0030, SL + 0.0005)],
                       interp=0))
    cut(b, hood, b.stadium('lpanel', 0.036, 0.0130, 0.0016, (-0.0190, 0.0120, SL), long='Y', deep='X'))
    cut(b, hood, b.stadium('rpanel', 0.0190, 0.0130, 0.0016, (0.0190, 0.0285, SL), long='Y', deep='X'))
    for k, yy in enumerate((-0.0195, 0.0405)):  # window bezel lips
        lip = b.loft('lip%d' % k, [S(yy - 0.0012, 0.0322, 0.0277, 0.0040, SL + 0.0005),
                                   S(yy + 0.0012, 0.0322, 0.0277, 0.0040, SL + 0.0005)], mat='metal', interp=0)
        cut(b, lip, b.loft('lip_c%d' % k, [S(yy - 0.01, 0.0290, 0.0245, 0.0028, SL + 0.0005),
                                           S(yy + 0.01, 0.0290, 0.0245, 0.0028, SL + 0.0005)], interp=0))
    b.text('model', 'HX-2', 0.0034, (-0.01825, 0.0120, SL), side='left')
    for k in range(4):  # top grip ribs
        b.box('rib%d' % k, (0.0240, 0.0026, 0.0014), (0, -0.006 + k * 0.011, 0.0543), mat='primary', bevel=0.0005)
    for k, yy in enumerate((0.036, -0.016)):
        b.box('glass%d' % k, (0.0300, 0.0009, 0.0255), (0, yy, SL + 0.0005), mat='lens', bevel=0)
    # rear electronics housing + control panel
    rear = b.loft('rear', [B(-0.0505, 0.0270, 0.0060, 0.0225, 0.0030, rt=0.0045),
                           B(-0.0475, 0.0300, 0.0060, 0.0240, 0.0035, rt=0.0050),
                           B(-0.0195, 0.0300, 0.0060, 0.0240, 0.0035, rt=0.0050)], mat='secondary', bevel=0.0005,
                  interp=2)
    cut(b, rear, b.loft('panel_c', [B(-0.0525, 0.0220, 0.0095, 0.0185, 0.0015), B(-0.0495, 0.0220, 0.0095, 0.0185, 0.0015)],
                       interp=0))
    for k, xx in enumerate((-0.0068, 0.0, 0.0068)):
        b.box('btn%d' % k, (0.0050, 0.0022, 0.0045), (xx, -0.0500, 0.0140), mat='rubber' if k != 1 else 'accent',
              bevel=0.0006)
    # transverse battery compartment at the front
    b.cyl('batt', 0.0062, 0.0310, (0, 0.0300, 0.0128), axis='X', mat='secondary', segs=32, bevel=0.0004)
    turret(b, 'batt_cap', (0.0158, 0.0300, 0.0128), rot=(0, 90, 0), r=0.0064, h=0.0034, n=24, boss=False, ticks=0,
           cap='slot')
    # adjuster wing on the right
    b.loft('wing', [B(-0.0140, 0.0040, 0.0215, 0.0385, 0.0015, x=0.0202), B(0.0140, 0.0040, 0.0215, 0.0385, 0.0015, x=0.0202)],
           mat='primary', bevel=0.0005, interp=0)
    for k, yy in enumerate((-0.0065, 0.0065)):
        turret(b, 'adj%d' % k, (0.0222, yy, 0.0300), rot=(0, 90, 0), r=0.0038, h=0.0034, n=14, boss=False, ticks=10,
               cap='slot')
    for s in (-1, 1):
        b.screw('sc%d' % (s + 1), (s * 0.0105, 0.0410, 0.0203), axis='Z', r=0.0016, height=0.0008, kind='torx')
    b.fx("sight", (0, 0.011, SL))


@part(id="opt_tube_dot", name="Tube Red Dot", slot="optic", fits=["pic"],
      mods={"adsTime": 0.05},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.22},
      desc="30 mm tube red dot on a co-witness riser.")
def opt_tube_dot(b):
    AX = 0.038
    clamp(b, 0.040, top=0.005, bolts=(-0.010, 0.010))
    riser = b.loft("riser", [B(-0.0240, 0.0180, 0.004, 0.0210, 0.0020, rt=0.0030),
                             B(-0.0210, 0.0220, 0.004, 0.0225, 0.0025, rt=0.0040),
                             B(0.0210, 0.0220, 0.004, 0.0225, 0.0025, rt=0.0040),
                             B(0.0240, 0.0180, 0.004, 0.0210, 0.0020, rt=0.0030)], mat='metal', bevel=0.0006)
    cut(b, riser, b.stadium('lh', 0.0200, 0.0065, 0.04, (0, 0, 0.0135), long='Y', deep='X'))
    for k, yy in enumerate((-0.0195, 0.0195)):
        ring(b, "ring%d" % k, yy, AX, 0.0151, 0.0090, 0.0200, lighten=False)
    shell(b, 'body', [(-0.0375, 0.0166, 0.0140), (-0.0365, 0.0171, 0.0140), (-0.0300, 0.0171, 0.0140),
                      (-0.0288, 0.0160, 0.0137), (-0.0278, 0.0151, 0.0137), (0.0278, 0.0151, 0.0137),
                      (0.0290, 0.0161, 0.0142), (0.0302, 0.0173, 0.0144), (0.0372, 0.0173, 0.0144),
                      (0.0380, 0.0167, 0.0144)], loc=(0, 0, AX), mat='primary', segs=48)
    shell(b, 'hood', [(0.0378, 0.0170, 0.0152), (0.0425, 0.0170, 0.0154), (0.0432, 0.0165, 0.0154)],
          loc=(0, 0, AX), mat='secondary', segs=48)
    knurl_y(b, 'eyek', -0.0333, 0.0050, 0.0176, n=40, cz=AX, mat='primary', core=False)
    sad = b.loft('saddle', [S(-0.0125, 0.0250, 0.0250, 0.0075, AX), S(-0.0100, 0.0280, 0.0285, 0.0085, AX),
                            S(0.0100, 0.0280, 0.0285, 0.0085, AX), S(0.0125, 0.0250, 0.0250, 0.0075, AX)],
                 bevel=0.0005, interp=2)
    cut(b, sad, b.cyl('sad_c', 0.0145, 0.04, (0, 0, AX), segs=48))
    turret(b, 'elev', (0, 0, AX + 0.0138), r=0.0062, h=0.0080, n=22, ticks=20)
    turret(b, 'wind', (0.0136, 0, AX), rot=(0, 90, 0), r=0.0062, h=0.0080, n=22, ticks=20)
    turret(b, 'bright', (-0.0136, 0, AX), rot=(0, -90, 0), r=0.0074, h=0.0095, n=26, ticks=12, cap='plain')
    lens(b, 'lens_r', 0.0138, -0.0345, AX)
    lens(b, 'lens_f', 0.0142, 0.0345, AX)
    b.fx("sight", (0, -0.0345, AX))


@part(id="opt_prism_3x", name="Prism 3x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.10, "mobility": -0.02},
      props={"zoom": 3, "reticle": "chevron", "eyeRelief": 0.07},
      desc="Compact fixed 3x prism with an etched chevron. Works without battery.")
def opt_prism_3x(b):
    AX = 0.036
    clamp(b, 0.050, top=0.005, bolts=(-0.013, 0.013), lever=True)
    m = b.loft('mount', [B(-0.0250, 0.0200, 0.004, 0.0170, 0.0020, rt=0.0030),
                         B(-0.0220, 0.0240, 0.004, 0.0210, 0.0025, rt=0.0035),
                         B(0.0220, 0.0240, 0.004, 0.0210, 0.0025, rt=0.0035),
                         B(0.0250, 0.0200, 0.004, 0.0170, 0.0020, rt=0.0030)], mat='metal', bevel=0.0006)
    for s in (-1, 1):
        cut(b, m, b.stadium('mp%d' % (s + 1), 0.0300, 0.0055, 0.0030, (s * 0.0120, 0, 0.0125), long='Y', deep='X'))
    body = b.loft('body', [S(-0.0215, 0.0300, 0.0300, 0.0060, AX, rt=0.0090),
                           S(-0.0185, 0.0340, 0.0340, 0.0070, AX, rt=0.0110),
                           S(0.0205, 0.0340, 0.0340, 0.0070, AX, rt=0.0110),
                           S(0.0250, 0.0310, 0.0310, 0.0060, AX, rt=0.0090)], bevel=0.0006, interp=2)
    cut(b, body, b.cyl('chan', 0.0125, 0.07, (0, 0.002, AX), segs=40))
    for s in (-1, 1):  # split line between upper housing and lower body
        cut(b, body, b.box('split%d' % (s + 1), (0.0016, 0.050, 0.0006), (s * 0.0170, 0.002, AX - 0.0085), bevel=0))
    b.text('model', 'P3X', 0.0030, (-0.01698, -0.0125, AX - 0.0020), side='left')
    shell(b, 'obj', [(0.0240, 0.0155, 0.0128), (0.0400, 0.0155, 0.0128), (0.0460, 0.0175, 0.0148),
                     (0.0480, 0.0184, 0.0152), (0.0585, 0.0184, 0.0152), (0.0600, 0.0178, 0.0152)],
          loc=(0, 0, AX), mat='primary', segs=48)
    shell(b, 'eye', [(-0.0460, 0.0172, 0.0143), (-0.0360, 0.0172, 0.0143), (-0.0310, 0.0162, 0.0130),
                     (-0.0200, 0.0160, 0.0128)], loc=(0, 0, AX), mat='primary', segs=48)
    shell(b, 'eyecup', [(-0.0548, 0.0182, 0.0152), (-0.0505, 0.0187, 0.0156), (-0.0458, 0.0178, 0.0148)],
          loc=(0, 0, AX), mat='rubber', segs=48)
    knurl_y(b, 'dio', -0.0410, 0.0080, 0.0179, n=40, cz=AX, mat='primary', core=False)
    turret(b, 'elev', (0, 0.002, AX + 0.0168), r=0.0068, h=0.0078, n=24, ticks=20)
    turret(b, 'wind', (0.0168, 0.002, AX), rot=(0, 90, 0), r=0.0068, h=0.0078, n=24, ticks=20)
    turret(b, 'illum', (-0.0168, 0.002, AX), rot=(0, -90, 0), r=0.0078, h=0.0078, n=26, ticks=11, cap='plain')
    lens(b, 'lens_r', 0.0145, -0.0525, AX)
    lens(b, 'lens_f', 0.0150, 0.0575, AX)
    lens(b, 'lens_i', 0.0128, 0.024, AX)
    b.fx("sight", (0, -0.0525, AX))
    # arched cowl over the eyepiece: carries the piggyback pad back from the housing instead of a bare shelf
    cowl = b.tube('pig_cowl', 0.0207, 0.0183, 0.0210, (0, -0.0270, AX), mat='primary', segs=48, bevel=0.0006)
    cut(b, cowl, b.box('pig_cowl_c', (0.06, 0.03, 0.03), (0, -0.0270, AX - 0.0190), bevel=0))
    for s in (-1, 1):
        b.screw('pig_cowl_s%d' % (s + 1), (s * 0.0206, -0.0235, AX + 0.0020), axis='X' if s > 0 else '-X', r=0.0018,
                height=0.0008, kind='torx', mat='bare')
    pig_pad(b, -0.0220, AX + 0.0205, AX + 0.0145, 0.0183, AX, mat='primary', cut_y=(-0.0600, -0.0200))
    off_pad(b, -0.0100, 0.0300, 0.0140, [(0.0210, 0.0052), (0.0100, 0.0052), (0.0100, 0.0200)])


def _throw_lever(b, name, y, AX, r0, a_deg, mat='metal'):
    """Shaped throw lever fin on a magnification ring (r0 = ring radius, a_deg = angle around the tube)."""
    with Frame(b, (0, y, AX), (0, 90 - a_deg, 0)):
        b.profile(name, [(-0.0050, r0 - 0.0012), (0.0050, r0 - 0.0012), (0.0034, r0 + 0.0090), (0.0014, r0 + 0.0104),
                         (-0.0014, r0 + 0.0104), (-0.0034, r0 + 0.0090)], 0.0042, mat=mat, round=0.0012, bevel=0.0004)


@part(id="opt_lpvo", name="LPVO 1-6x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.16, "mobility": -0.04},
      props={"zoom": 4, "reticle": "cross", "eyeRelief": 0.09},
      desc="Low-power variable scope (1-6x) in a one-piece cantilever mount.")
def opt_lpvo(b):
    AX = 0.040
    Y0 = 0.035  # scope centre (turrets) relative to the mount centre
    R = 0.0151
    clamp(b, 0.070, top=0.005, bolts=(-0.024, 0.0, 0.024))
    mnt = b.profile('mount', [(-0.0350, 0.0040), (0.0350, 0.0040), (0.0440, 0.0120), (0.0820, 0.0140),
                              (0.0860, 0.0170), (0.0860, 0.0225), (0.0830, 0.0250), (-0.0320, 0.0250),
                              (-0.0350, 0.0220)], 0.022, mat='metal', round=0.0035, bevel=0.0006)
    for k, (yy, zz, ln) in enumerate(((-0.030, 0.0145, 0.007), (0.008, 0.0145, 0.016), (0.032, 0.0150, 0.010),
                                      (0.055, 0.0195, 0.012))):
        cut(b, mnt, b.stadium('lh%d' % k, ln, 0.0062 if zz < 0.019 else 0.0045, 0.04, (0, yy, zz), long='Y', deep='X'))
    for k, yy in enumerate((Y0 - 0.050, Y0 + 0.040)):
        ring(b, 'ring%d' % k, yy, AX, R, 0.0120, 0.0230, lighten=False)
    shell(b, 'scope', [(-0.1350, 0.0205, 0.0180), (-0.1290, 0.0216, 0.0182), (-0.1010, 0.0216, 0.0182),
                       (-0.0990, 0.0205, 0.0175), (-0.0950, 0.0193, 0.0162), (-0.0840, 0.0193, 0.0162),
                       (-0.0800, 0.0172, 0.0140), (-0.0770, 0.0151, 0.0130), (0.0560, 0.0151, 0.0130),
                       (0.0620, 0.0158, 0.0134), (0.0820, 0.0193, 0.0168), (0.1180, 0.0197, 0.0172),
                       (0.1220, 0.0203, 0.0176), (0.1280, 0.0203, 0.0176)], loc=(0, Y0, AX), mat='primary', segs=48)
    shell(b, 'eyecup', [(-0.1405, 0.0210, 0.0184), (-0.1395, 0.0214, 0.0186), (-0.1345, 0.0212, 0.0184)],
          loc=(0, Y0, AX), mat='rubber', segs=48)
    b.text('model', 'LV-6  1-6x24', 0.0026, (-0.02158, Y0 - 0.1150, AX), side='left')
    # magnification ring + throw lever
    knurl_y(b, 'mag', Y0 - 0.0890, 0.0100, 0.0205, n=44, cz=AX, mat='secondary')
    _throw_lever(b, 'throw', Y0 - 0.0890, AX, 0.0205, 35)
    # turret saddle
    sad = b.loft('saddle', [S(Y0 - 0.0170, 0.0300, 0.0300, 0.0080, AX), S(Y0 - 0.0140, 0.0345, 0.0340, 0.0090, AX),
                            S(Y0 + 0.0140, 0.0345, 0.0340, 0.0090, AX), S(Y0 + 0.0170, 0.0300, 0.0300, 0.0080, AX)],
                 bevel=0.0006, interp=2)
    cut(b, sad, b.cyl('sad_c', 0.0145, 0.06, (0, Y0, AX), segs=48))
    turret(b, 'elev', (0, Y0, AX + 0.0168), r=0.0095, h=0.0120, n=32, ticks=20, cap='plain')
    turret(b, 'wind', (0.0170, Y0, AX), rot=(0, 90, 0), r=0.0095, h=0.0120, n=32, ticks=20, cap='plain')
    turret(b, 'illum', (-0.0170, Y0, AX), rot=(0, -90, 0), r=0.0085, h=0.0100, n=28, ticks=11, cap='slot')
    lens(b, 'lens_r', 0.0178, Y0 - 0.1335, AX)
    lens(b, 'lens_f', 0.0176, Y0 + 0.1245, AX)
    lens(b, 'lens_i', 0.0130, Y0 + 0.050, AX)
    b.fx("sight", (0, Y0 - 0.1335, AX))
    pig_pad(b, Y0 - 0.050, AX + 0.0205, AX + 0.0100, R + 0.0002, AX)
    off_pad(b, -0.0115, 0.0260, 0.0220, [(0.0160, 0.0075), (0.0095, 0.0090), (0.0095, 0.0240)])


@part(id="opt_scope_8x", name="Marksman 8x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.28, "mobility": -0.07, "spread": 0.05},
      props={"zoom": 8, "reticle": "mildot", "eyeRelief": 0.09},
      desc="Long-range scope with exposed target turrets, parallax wheel and sunshade.")
def opt_scope_8x(b):
    AX = 0.040
    Y0 = 0.0125
    R = 0.0151
    # two independent ring mounts
    for k, yy in enumerate((-0.0525, 0.0525)):
        clamp(b, 0.022, y=yy, top=0.005, bolts=(0.0,), name='cl%d' % k)
        ring(b, 'ring%d' % k, yy, AX, R, 0.0140, 0.0040)
    shell(b, 'scope', [(-0.1800, 0.0215, 0.0186), (-0.1720, 0.0226, 0.0190), (-0.1300, 0.0226, 0.0190),
                       (-0.1270, 0.0212, 0.0180), (-0.1230, 0.0197, 0.0166), (-0.1050, 0.0197, 0.0166),
                       (-0.1010, 0.0175, 0.0140), (-0.0980, 0.0151, 0.0130), (0.0600, 0.0151, 0.0130),
                       (0.0660, 0.0160, 0.0136), (0.1000, 0.0255, 0.0226), (0.1380, 0.0260, 0.0231),
                       (0.1430, 0.0266, 0.0234), (0.1460, 0.0266, 0.0234)], loc=(0, Y0, AX), mat="primary", segs=40)
    shell(b, 'shade', [(0.1450, 0.0262, 0.0242), (0.1960, 0.0262, 0.0242), (0.1975, 0.0270, 0.0242),
                       (0.2020, 0.0270, 0.0242)], loc=(0, Y0, AX), mat="primary", segs=40)
    b.text('model', 'MK-8  8x40', 0.0030, (-0.02575, Y0 + 0.1200, AX), side='left')
    shell(b, 'eyecup', [(-0.1860, 0.0218, 0.0190), (-0.1850, 0.0222, 0.0192), (-0.1795, 0.0219, 0.0189)],
          loc=(0, Y0, AX), mat='rubber', segs=40)
    knurl_y(b, 'eyek', Y0 - 0.1500, 0.0100, 0.0230, n=36, cz=AX, mat='primary', core=False)
    # power ring with fins + throw lever
    b.tube('power', 0.0204, 0.0192, 0.012, (0, Y0 - 0.114, AX), mat='secondary', segs=48)
    for i in range(10):
        radial_box(b, 'fin%d' % i, (0.0024, 0.0100, 0.0030), 0.0215, 18 + 36 * i, Y0 - 0.114, mat="secondary", cz=AX)
    _throw_lever(b, 'throw', Y0 - 0.114, AX, 0.0204, 0)
    # saddle and target turrets
    sad = b.loft('saddle', [S(Y0 - 0.0220, 0.0320, 0.0320, 0.0090, AX), S(Y0 - 0.0190, 0.0370, 0.0360, 0.0100, AX),
                            S(Y0 + 0.0190, 0.0370, 0.0360, 0.0100, AX), S(Y0 + 0.0220, 0.0320, 0.0320, 0.0090, AX)],
                 bevel=0.0006, interp=2)
    cut(b, sad, b.cyl('sad_c', 0.0145, 0.07, (0, Y0, AX), segs=48))
    turret(b, 'elev', (0, Y0, AX + 0.0178), r=0.0118, h=0.0190, n=36, ticks=30, boss_r=0.0112, cap='hex')
    b.tube('zstop', 0.0122, 0.0108, 0.0012, (0, Y0, AX + 0.0178 + 0.0058), axis='Z', mat='accent', segs=48)
    turret(b, 'wind', (0.0183, Y0, AX), rot=(0, 90, 0), r=0.0110, h=0.0160, n=36, ticks=30, boss_r=0.0105, cap='hex')
    turret(b, 'parallax', (-0.0183, Y0, AX), rot=(0, -90, 0), r=0.0100, h=0.0100, n=0, ticks=0, cap='plain')
    with Frame(b, (-0.0270, Y0, AX), (0, -90, 0)):  # side-focus wheel
        wh = b.cyl('wheel', 0.0235, 0.0030, (0, 0, 0.0020), axis='Z', mat='metal', segs=56, bevel=0.0004)
        for i in range(5):
            a = math.radians(90 + 72 * i)
            cut(b, wh, b.cyl('wh_h%d' % i, 0.0050, 0.01, (0.0140 * math.cos(a), 0.0140 * math.sin(a), 0.002),
                            axis='Z', segs=24))
        b.tube('wheel_rim', 0.0245, 0.0212, 0.0050, (0, 0, 0.0020), axis='Z', mat='metal', segs=56)
        for i in range(36):
            a = 360.0 * i / 36
            ar = math.radians(a)
            b.box('wr%d' % i, (0.0008, 0.0011, 0.0046), (0.0247 * math.cos(ar), 0.0247 * math.sin(ar), 0.002),
                  rot=(0, 0, a), mat='metal', bevel=0)
        b.cyl('wheel_hub', 0.0062, 0.0050, (0, 0, 0.0025), axis='Z', mat='bare', segs=28, bevel=0.0004)
        b.screw('wheel_scr', (0, 0, 0.0050), axis='Z', r=0.0030, height=0.0008, kind='hex', mat='metal')
    lens(b, 'lens_r', 0.0187, Y0 - 0.1785, AX)
    lens(b, 'lens_f', 0.0231, Y0 + 0.1385, AX)
    lens(b, 'lens_i', 0.0130, Y0 + 0.059, AX)
    b.fx("sight", (0, Y0 - 0.1785, AX))
    pig_pad(b, -0.0525, AX + 0.0205, AX + 0.0100, R + 0.0002, AX)
    off_pad(b, -0.0525, 0.0260, 0.0220, [(0.0160, 0.0075), (0.0070, 0.0090), (0.0070, 0.0235)])


# =============================================================================== muzzle devices
def _flats(b, body, y0, y1, half=0.0122):
    for s in (-1, 1):
        cut(b, body, b.box('flat%d' % (s + 1), (0.006, y1 - y0, 0.04), (s * (half + 0.003), (y0 + y1) / 2, 0), bevel=0))


def _radial_cut(b, body, cutter, a_deg):
    """Rotate a cutter built on +Z around the bore (Y axis) to angle a_deg (0 = +X, 90 = top) and cut."""
    xform(cutter, rot=(0, 90 - a_deg, 0))
    return cut(b, body, cutter)


@part(id="mz_flash_hider", name="Three-Prong Flash Hider", slot="muzzle",
      mods={"recoil": -0.03, "mobility": -0.01},
      props={"suppressed": False, "flash": 0.35},
      desc="Open three-prong hider. Kills most of the muzzle flash.")
def mz_flash_hider(b):
    L = 0.060
    body = shell(b, 'body', [(0.0, 0.0128, 0.0094), (0.0060, 0.0128, 0.0094), (0.0075, 0.0128, 0.0058),
                             (0.0150, 0.0128, 0.0058), (0.0158, 0.0121, 0.0058), (0.0176, 0.0121, 0.0058),
                             (0.0184, 0.0128, 0.0058), (0.0215, 0.0128, 0.0058), (0.0245, 0.0116, 0.0066),
                             (0.0570, 0.0116, 0.0084), (L, 0.0107, 0.0088)], mat='metal', segs=48)
    _flats(b, body, 0.0010, 0.0140)
    for k, a in enumerate((30, 150, 270)):
        _radial_cut(b, body, b.stadium('slot%d' % k, 0.0400, 0.0070, 0.0100, (0, 0.0475, 0.0110), long='Y', deep='Z'), a)
    for k, a in enumerate((90, 210, 330)):  # relief scallops on the prong backs
        _radial_cut(b, body, b.stadium('rel%d' % k, 0.0140, 0.0040, 0.0016, (0, 0.0380, 0.0118), long='Y', deep='Z'), a)
    b.fx("muzzle", (0, L, 0))


@part(id="mz_compensator", name="Port Compensator", slot="muzzle",
      mods={"recoil": -0.10, "spread": -0.03, "loudness": 0.10, "mobility": -0.015},
      props={"suppressed": False, "flash": 0.8},
      desc="Top-ported compensator that pushes the muzzle down. Louder for the shooter.")
def mz_compensator(b):
    L = 0.056
    body = shell(b, 'body', [(0.0, 0.0128, 0.0094), (0.0060, 0.0128, 0.0094), (0.0075, 0.0128, 0.0058),
                             (0.0125, 0.0128, 0.0058), (0.0133, 0.0121, 0.0058), (0.0150, 0.0121, 0.0058),
                             (0.0160, 0.0131, 0.0058), (0.0505, 0.0131, 0.0058), (0.0535, 0.0124, 0.0058),
                             (L, 0.0118, 0.0058)], mat='metal', segs=48)
    _flats(b, body, 0.0010, 0.0118, half=0.0121)
    for k, yy in enumerate((0.0235, 0.0345, 0.0455)):
        cut(b, body, b.stadium('port%d' % k, 0.0105, 0.0042, 0.0100, (0, yy, 0.0105), long='X', deep='Z'))
    for k, yy in enumerate((0.0290, 0.0400)):
        cut(b, body, b.stadium('side%d' % k, 0.0130, 0.0056, 0.0400, (0, yy, 0.0018), long='Z', deep='X'))
    crown = b.tube('crown', 0.0119, 0.0060, 0.0020, (0, L - 0.0006, 0), mat='bare', segs=48)
    for i in range(6):
        _radial_cut(b, crown, b.box('notch%d' % i, (0.0020, 0.0016, 0.0050), (0, L + 0.0002, 0.0105), bevel=0),
                    30 + 60 * i)
    b.fx("muzzle", (0, L, 0))


@part(id="mz_brake", name="Tactical Brake", slot="muzzle",
      mods={"recoil": -0.18, "loudness": 0.25, "adsTime": 0.02, "mobility": -0.02},
      props={"suppressed": False, "flash": 1.1},
      desc="Blocky multi-port brake. Big recoil reduction, very loud and flashy.")
def mz_brake(b):
    L = 0.072
    shell(b, 'collar', [(0.0, 0.0128, 0.0094), (0.0060, 0.0128, 0.0094), (0.0075, 0.0128, 0.0058),
                        (0.0175, 0.0128, 0.0058)], mat='metal', segs=48)
    body = b.loft('body', [S(0.0160, 0.0250, 0.0200, 0.0060), S(0.0190, 0.0280, 0.0225, 0.0072),
                           S(0.0630, 0.0280, 0.0225, 0.0072), S(0.0685, 0.0262, 0.0210, 0.0066),
                           S(L, 0.0236, 0.0186, 0.0056)], mat='metal', bevel=0.0006, interp=2)
    cut(b, body, b.cyl('bore', 0.0060, 0.08, (0, 0.044, 0), segs=32))
    for k, yy in enumerate((0.0265, 0.0395, 0.0525)):
        cut(b, body, b.stadium('port%d' % k, 0.0150, 0.0074, 0.0400, (0, yy, 0), long='Z', deep='X'))
    for k, yy in enumerate((0.0330, 0.0460, 0.0600)):
        for xx in (-0.0058, 0.0058):
            cut(b, body, b.cyl('top%d_%d' % (k, int(xx > 0)), 0.0018, 0.012, (xx, yy, 0.0090), axis='Z', segs=16))
    for s in (-1, 1):  # side relief grooves along the top edge
        cut(b, body, b.stadium('grv%d' % (s + 1), 0.0400, 0.0016, 0.0016, (s * 0.0140, 0.0440, 0.0072), long='Y', deep='X'))
    nut = b.cyl('jam', 0.0150, 0.0042, (0, 0.0142, 0), axis='Y', mat='metal', segs=6, bevel=0.0005)
    xform(nut, rot=(0, 30, 0))
    b.fx("muzzle", (0, L, 0))


def _supp_cap(b, y0, L, r, fr):
    """Front end cap: stepped, bored, with spanner holes."""
    cap = b.lathe('cap', [(y0, r + 0.0001), (L - 0.0040, r + 0.0001), (L - 0.0015, r - 0.0010), (L, r - 0.0025),
                          (L, 0.0)], mat='metal', segs=48)
    cut(b, cap, b.cyl('fbore', 0.0060, 0.03, (0, L, 0), segs=32))
    cut(b, cap, b.cyl('fcham', 0.0060, 0.0030, (0, L - 0.0002, 0), axis='Y', segs=32, r2=0.0080))
    for i in range(6):
        a = math.radians(30 + 60 * i)
        cut(b, cap, b.cyl('wh%d' % i, 0.0013, 0.0040, (fr * math.cos(a), L, fr * math.sin(a)), axis='Y', segs=12))


@part(id="mz_supp_compact", name="Compact Suppressor", slot="muzzle",
      mods={"loudness": -0.55, "recoil": -0.06, "range": 0.03, "adsTime": 0.06, "mobility": -0.04},
      props={"suppressed": True, "flash": 0.05},
      desc="Short 120 mm can. Quiet enough, light enough.")
def mz_supp_compact(b):
    L = 0.120
    pts = [(0.0, 0.0132), (0.0105, 0.0132), (0.0112, 0.0146)]
    y = 0.0115
    while y < 0.0235:
        pts += [(y, 0.0148), (y + 0.0006, 0.0155), (y + 0.0012, 0.0155), (y + 0.0018, 0.0148)]
        y += 0.0020
    pts += [(0.0250, 0.0150), (0.0275, 0.0178), (0.0300, 0.0186), (0.0495, 0.0186), (0.0500, 0.0181),
            (0.0525, 0.0181), (0.0530, 0.0186), (0.0875, 0.0186), (0.0880, 0.0181), (0.0905, 0.0181),
            (0.0910, 0.0186), (0.1130, 0.0186)]
    can = b.lathe('can', pts, mat='primary', segs=48)
    cut(b, can, b.cyl('cbore', 0.0094, 0.012, (0, 0.004, 0), segs=32))
    cut(b, can, b.cyl('ibore', 0.0060, 0.25, (0, 0.06, 0), segs=24))
    knurl_y(b, 'kn', 0.0175, 0.0110, 0.0156, n=36, mat='primary', core=False)
    _flats(b, can, 0.0010, 0.0100, half=0.0124)
    _supp_cap(b, 0.1120, L, 0.0186, 0.0112)
    b.text('model', 'VX-120', 0.0040, (0.01852, 0.0700, 0.0), side='right')
    b.text('cal', 'MULTI-CAL', 0.0026, (-0.01852, 0.0700, 0.0), side='left')
    b.fx("muzzle", (0, L + 0.001, 0))


@part(id="mz_supp_long", name="Long Suppressor", slot="muzzle",
      mods={"loudness": -0.70, "recoil": -0.10, "range": 0.06, "velocity": 0.03, "adsTime": 0.11, "mobility": -0.08},
      props={"suppressed": True, "flash": 0.02},
      desc="200 mm full-size can with a knurled mounting collar. Very quiet, front heavy.")
def mz_supp_long(b):
    L = 0.200
    # knurled collar (y 0..0.030)
    pts = [(0.0, 0.0140), (0.0020, 0.0150)]
    y = 0.003
    while y < 0.027:
        pts += [(y, 0.0150), (y + 0.0010, 0.0158), (y + 0.0020, 0.0158), (y + 0.0030, 0.0150)]
        y += 0.0040
    pts += [(0.0290, 0.0150), (0.0310, 0.0142)]
    col = b.lathe('collar', pts, mat='metal', segs=48)
    cut(b, col, b.cyl('cbore', 0.0094, 0.012, (0, 0.004, 0), segs=32))
    knurl_y(b, 'kn', 0.0150, 0.0230, 0.0159, n=36, mat='metal', core=False)
    # ratchet ring
    b.tube('ratchet', 0.0186, 0.0140, 0.0060, (0, 0.0335, 0), mat='metal', segs=48)
    for i in range(16):
        radial_box(b, 'rt%d' % i, (0.0032, 0.0060, 0.0016), 0.0190, i * 22.5, 0.0335, mat='metal', bevel=0.0002)
    can = b.lathe('can', [(0.0360, 0.0150), (0.0380, 0.0180), (0.0410, 0.0196), (0.0480, 0.0196), (0.0485, 0.0190),
                          (0.0515, 0.0190), (0.0520, 0.0196), (0.1765, 0.0196), (0.1770, 0.0190), (0.1800, 0.0190),
                          (0.1805, 0.0196), (0.1895, 0.0196)], mat='primary', segs=48)
    cut(b, can, b.cyl('ibore', 0.0060, 0.25, (0, 0.11, 0), segs=24))
    _supp_cap(b, 0.1890, L, 0.0196, 0.0118)
    b.text('model', 'VX-200', 0.0045, (0.01952, 0.1100, 0.0), side='right')
    b.text('cal', 'CAL 7.62', 0.0030, (-0.01952, 0.1100, 0.0), side='left')
    b.fx("muzzle", (0, L + 0.001, 0))
    b.socket("cover", (0, 0, 0), "cover", tags=["supp_long"])


@part(id="mz_supp_box", name="Box Suppressor", slot="muzzle",
      mods={"loudness": -0.65, "recoil": -0.12, "range": 0.04, "adsTime": 0.10, "mobility": -0.07},
      props={"suppressed": True, "flash": 0.04},
      desc="Rectangular-section can that hangs below the bore. Quiet and stubby, but bulky.")
def mz_supp_box(b):
    L = 0.152
    shell(b, 'collar', [(0.0, 0.0128, 0.0094), (0.0060, 0.0128, 0.0094), (0.0075, 0.0128, 0.0058),
                        (0.0240, 0.0128, 0.0058)], mat='metal', segs=48)
    for s in (-1, 1):
        b.box('cflat%d' % (s + 1), (0.0030, 0.0090, 0.0140), (s * 0.0125, 0.0080, 0), mat='metal', bevel=0.0004)
    body = b.loft('body', [B(0.0180, 0.0330, -0.0385, 0.0100, 0.0045), B(0.0225, 0.0380, -0.0430, 0.0145, 0.0060),
                           B(0.1380, 0.0380, -0.0430, 0.0145, 0.0060), B(0.1450, 0.0365, -0.0395, 0.0135, 0.0058),
                           B(0.1480, 0.0345, -0.0355, 0.0115, 0.0052)], mat='primary', bevel=0.0008, interp=2)
    cut(b, body, b.cyl('rbore', 0.0130, 0.012, (0, 0.019, 0), segs=40))
    for s in (-1, 1):
        cut(b, body, b.box('split%d' % (s + 1), (0.003, 0.112, 0.0007), (s * 0.0190, 0.0820, -0.0140), bevel=0))
        cut(b, body, b.stadium('flute%d' % (s + 1), 0.0900, 0.0060, 0.0024, (s * 0.0085, 0.0820, -0.0430), long='Y',
                              deep='Z'))
        for yy in (0.0280, 0.1360):
            for zz in (0.0070, -0.0350):
                b.screw('sc%d_%d_%d' % (s + 1, int(yy * 1000), int(-zz * 1000)), (s * 0.0190, yy, zz),
                        axis='X' if s > 0 else '-X', r=0.0018, height=0.0008, kind='torx', mat='metal')
    plate = b.loft('plate', [B(0.1475, 0.0330, -0.0340, 0.0105, 0.0045), B(0.1520, 0.0322, -0.0332, 0.0097, 0.0042)],
                   mat='metal', bevel=0.0006, interp=0)
    cut(b, plate, b.cyl('fbore', 0.0062, 0.02, (0, 0.150, 0), segs=32))
    for k in range(3):
        cut(b, plate, b.stadium('vent%d' % k, 0.0200, 0.0028, 0.02, (0, 0.150, -0.0165 - k * 0.0065), long='X', deep='Y'))
    b.text('model', 'NB-152', 0.0050, (0.01902, 0.0820, -0.0050), side='right')
    b.text('cal', 'CAL 9MM', 0.0030, (0.01902, 0.0820, -0.0250), side='right')
    b.text('serial', 'SN 0472-118', 0.0026, (-0.01902, 0.0820, -0.0260), side='left')
    b.fx("muzzle", (0, 0.152, 0))


# =============================================================================== rails
def _mlok_rail(b, L):
    base = xsec(b, 'base', [(-0.0078, 0.0007), (-0.0071, 0.0), (0.0071, 0.0), (0.0078, 0.0007), (0.0078, 0.0060),
                            (-0.0078, 0.0060)], L, mat='metal', bevel=0.0004)
    for s in (-1, 1):
        cut(b, base, b.box('grv%d' % (s + 1), (0.0012, L + 0.01, 0.0008), (s * 0.0078, 0, 0.0028), bevel=0))
    n = max(1, int(L / 0.010))
    used = n * 0.010 - 0.0048
    y0 = -L / 2 + (L - used) / 2
    tooth = [(-0.0106, 0.0055), (0.0106, 0.0055), (0.0106, 0.0077), (0.0088, 0.0095), (-0.0088, 0.0095),
             (-0.0106, 0.0077)]
    for i in range(n):
        xsec(b, 't%d' % i, tooth, 0.0052, y=y0 + i * 0.010 + 0.0026, mat='metal', bevel=0.0003)
    gaps = [y0 + i * 0.010 + 0.0052 + 0.0024 for i in range(n - 1)]
    pick = [gaps[0], gaps[-1]] if L < 0.07 else [gaps[1], gaps[len(gaps) // 2], gaps[-2]]
    for k, yy in enumerate(pick):
        b.screw('screw%d' % k, (0, yy, 0.0058), axis='Z', r=0.0021, height=0.0010, kind='hex', mat='bare')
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
    body = b.loft('body', [B(-0.0265, 0.0235, 0.0045, 0.0300, 0.0035, rt=0.0050),
                           B(-0.0230, 0.0280, 0.0035, 0.0335, 0.0040, rt=0.0065),
                           B(0.0170, 0.0280, 0.0035, 0.0335, 0.0040, rt=0.0065),
                           B(0.0215, 0.0240, 0.0055, 0.0315, 0.0035, rt=0.0055)], bevel=0.0007)
    for s in (-1, 1):
        cut(b, body, b.box('split%d' % (s + 1), (0.0016, 0.060, 0.0006), (s * 0.0140, 0, 0.0110), bevel=0))
    cut(b, body, b.stadium('panel', 0.0170, 0.0080, 0.0016, (0.0140, -0.0115, 0.0215), long='Y', deep='X'))
    b.lathe('bezel', [(0.0195, 0.0068), (0.0240, 0.0068), (0.0246, 0.0072), (0.0266, 0.0072), (0.0272, 0.0066),
                      (0.0272, 0.0046), (0.0262, 0.0044)], loc=(0, 0, Z), mat='metal', segs=40)
    knurl_y(b, 'bzk', 0.0220, 0.0040, 0.0072, n=28, cz=Z, mat='metal', core=False, depth=0.0005)
    lens(b, 'lens', 0.0044, 0.0262, Z)
    b.cyl('diode', 0.0016, 0.0006, (0, 0.0259, Z), axis='Y', mat='emit', segs=14, bevel=0)
    b.cyl('elev_boss', 0.0040, 0.0012, (0, 0.0060, 0.0337), axis='Z', mat='primary', segs=28, bevel=0.0003)
    b.screw('elev', (0, 0.0060, 0.0343), axis='Z', r=0.0025, height=0.0008, kind='slot', mat='bare')
    b.cyl('wind_boss', 0.0040, 0.0012, (0.0142, 0.0060, Z), axis='X', mat='primary', segs=28, bevel=0.0003)
    b.screw('wind', (0.0148, 0.0060, Z), axis='X', r=0.0025, height=0.0008, kind='slot', mat='bare')
    # rear pressure pad in a raised fence
    b.loft('pad_fence', [B(-0.0285, 0.0190, 0.0100, 0.0280, 0.0025), B(-0.0262, 0.0200, 0.0095, 0.0285, 0.0025)],
           mat='primary', bevel=0.0004, interp=0)
    b.box('pad', (0.0150, 0.0016, 0.0130), (0, -0.0290, 0.0190), mat='rubber', bevel=0.0006)
    turret(b, 'batt', (-0.0140, -0.0100, Z), rot=(0, -90, 0), r=0.0062, h=0.0022, n=24, boss=False, ticks=0,
           cap='slot')
    if finned:
        for k in range(5):
            b.box('fin%d' % k, (0.0150, 0.0018, 0.0028), (0, -0.0200 + k * 0.0052, 0.0345), mat='primary',
                  bevel=0.0005)
    else:
        b.loft('switch', [B(-0.0215, 0.0110, 0.0320, 0.0350, 0.0015), B(-0.0095, 0.0110, 0.0320, 0.0350, 0.0015)],
               mat='secondary', bevel=0.0004, interp=0)
        for k in range(3):
            b.box('sw_r%d' % k, (0.0090, 0.0010, 0.0006), (0, -0.0185 + k * 0.0030, 0.0352), mat='secondary', bevel=0)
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
    clamp(b, 0.040, top=0.004, bolts=(-0.010, 0.010), lever=True)
    body = b.loft('body', [B(-0.0400, 0.0360, 0.0045, 0.0350, 0.0040, rt=0.0060),
                           B(-0.0370, 0.0400, 0.0035, 0.0385, 0.0045, rt=0.0070),
                           B(0.0310, 0.0400, 0.0035, 0.0385, 0.0045, rt=0.0070),
                           B(0.0345, 0.0370, 0.0050, 0.0365, 0.0040, rt=0.0060)], bevel=0.0008)
    for k in range(3):  # heat-sink grooves on the right
        cut(b, body, b.stadium('grv%d' % k, 0.0440, 0.0016, 0.0016, (0.0200, -0.0040, 0.0120 + k * 0.0060), long='Y',
                              deep='X'))
    cut(b, body, b.stadium('lpanel', 0.0300, 0.0100, 0.0016, (-0.0200, 0.0080, 0.0200), long='Y', deep='X'))
    b.loft('face', [B(0.0338, 0.0330, 0.0075, 0.0340, 0.0030), B(0.0352, 0.0330, 0.0075, 0.0340, 0.0030)],
           mat='secondary', bevel=0.0004, interp=0)
    # laser aperture
    LX, LZ = -0.0105, 0.024
    b.lathe('l_bezel', [(0.0330, 0.0058), (0.0365, 0.0058), (0.0372, 0.0052), (0.0372, 0.0036), (0.0366, 0.0035)],
            loc=(LX, 0, LZ), mat='metal', segs=32)
    lens(b, 'l_lens', 0.0035, 0.0368, LZ, x=LX)
    b.cyl('l_diode', 0.0014, 0.0006, (LX, 0.0364, LZ), axis='Y', mat='emit', segs=12, bevel=0)
    # illuminator
    IX, IZ = 0.0075, 0.0215
    b.lathe('i_bezel', [(0.0330, 0.0098), (0.0385, 0.0098), (0.0392, 0.0092), (0.0392, 0.0079), (0.0386, 0.0077)],
            loc=(IX, 0, IZ), mat='metal', segs=40)
    b.cyl('i_refl', 0.0030, 0.0034, (IX, 0.0368, IZ), axis='Y', mat='bare', segs=28, r2=0.0076, bevel=0)
    b.cyl('i_led', 0.0028, 0.0006, (IX, 0.0352, IZ), axis='Y', mat='emit', segs=16, bevel=0)
    lens(b, 'i_lens', 0.0077, 0.0386, IZ, x=IX)
    # adjusters
    for k, xx in enumerate((LX, IX)):
        b.cyl('top_boss%d' % k, 0.0040, 0.0012, (xx, 0.0160, 0.0387), axis='Z', mat='primary', segs=28, bevel=0.0003)
        b.screw('top%d' % k, (xx, 0.0160, 0.0393), axis='Z', r=0.0026, height=0.0008, kind='slot', mat='bare')
    b.cyl('wind_boss', 0.0040, 0.0012, (0.0202, 0.0240, LZ), axis='X', mat='primary', segs=28, bevel=0.0003)
    b.screw('wind', (0.0208, 0.0240, LZ), axis='X', r=0.0026, height=0.0008, kind='slot', mat='bare')
    # rear: mode dial, fenced pressure buttons
    turret(b, 'mode', (0, -0.0400, 0.0220), rot=(90, 0, 0), r=0.0080, h=0.0055, n=28, ticks=6, cap='plain')
    b.box('mode_tab', (0.0028, 0.0035, 0.0140), (0, -0.0450, 0.0220), mat='metal', bevel=0.0006)
    b.box('mode_dot', (0.0012, 0.0004, 0.0012), (0, -0.0469, 0.0275), mat='accent', bevel=0)
    for s in (-1, 1):
        b.box('btn%d' % (s + 1), (0.0060, 0.0030, 0.0090), (s * 0.0135, -0.0405, 0.0180), mat='rubber', bevel=0.0008)
        b.box('bfence%d' % (s + 1), (0.0012, 0.0036, 0.0120), (s * 0.0172, -0.0402, 0.0180), mat='primary', bevel=0.0004)
    turret(b, 'batt', (-0.0200, -0.0220, 0.0220), rot=(0, -90, 0), r=0.0080, h=0.0030, n=28, boss=False, ticks=0,
           cap='slot')
    for s in (-1, 1):
        b.screw('sc%d' % (s + 1), (s * 0.0115, -0.0330, 0.0385), axis='Z', r=0.0016, height=0.0008, kind='torx')
    b.fx("emit", (LX, 0.0378, LZ))


@part(id="acc_light", name="Weapon Light", slot="accessory",
      mods={"mobility": -0.02, "adsTime": 0.02},
      props={"lumens": 1000},
      desc="Long-gun weapon light with a large crenellated bezel. 1000 lm.")
def acc_light(b):
    AX = 0.0265
    clamp(b, 0.028, top=0.004, bolts=(0.0,))
    ring(b, 'mring', 0.0, AX, 0.0126, 0.0120, 0.0030, lighten=False)
    pts = [(-0.0600, 0.0110), (-0.0592, 0.0126), (-0.0480, 0.0126)]
    y = -0.0475
    while y < -0.0110:
        pts += [(y, 0.0124), (y + 0.0006, 0.0131), (y + 0.0012, 0.0131), (y + 0.0018, 0.0124)]
        y += 0.0024
    pts += [(-0.0100, 0.0126), (0.0270, 0.0126), (0.0300, 0.0135), (0.0420, 0.0178), (0.0450, 0.0182)]
    b.lathe('body', pts, loc=(0, 0, AX), mat='primary', segs=48)
    knurl_y(b, 'bk', -0.0290, 0.0350, 0.0132, n=36, cz=AX, mat='primary', core=False, depth=0.0006)
    bez = shell(b, 'bezel', [(0.0440, 0.0196, 0.0150), (0.0600, 0.0196, 0.0166), (0.0665, 0.0192, 0.0166)],
                loc=(0, 0, AX), mat='metal', segs=48)
    for i in range(6):
        c = b.box('cren%d' % i, (0.0060, 0.0040, 0.0060), (0, 0.0670, 0.0180), bevel=0)
        xform(c, rot=(0, 60 - 60 * i, 0))
        xform(c, loc=(0, 0, AX))
        cut(b, bez, c)
    knurl_y(b, 'bzk', 0.0520, 0.0110, 0.0200, n=30, cz=AX, mat='metal', core=False, depth=0.0006)
    b.cyl('refl', 0.0050, 0.0120, (0, 0.0535, AX), axis='Y', mat='bare', segs=40, r2=0.0164, bevel=0)
    b.cyl('led', 0.0045, 0.0008, (0, 0.0480, AX), axis='Y', mat='emit', segs=20, bevel=0)
    lens(b, 'lens', 0.0166, 0.0610, AX)
    b.lathe('tailcap', [(-0.0700, 0.0098), (-0.0692, 0.0118), (-0.0605, 0.0118), (-0.0598, 0.0112)],
            loc=(0, 0, AX), mat='metal', segs=48)
    knurl_y(b, 'tk', -0.0650, 0.0070, 0.0122, n=30, cz=AX, mat='metal', core=False, depth=0.0005)
    b.lathe('tail', [(-0.0745, 0.0), (-0.0742, 0.0058), (-0.0730, 0.0068), (-0.0700, 0.0072), (-0.0690, 0.0072)],
            loc=(0, 0, AX), mat='rubber', segs=32)
    b.fx("emit", (0, 0.0665, AX))


@part(id="acc_light_compact", name="Compact Light", slot="accessory",
      mods={"mobility": -0.01, "adsTime": 0.01},
      props={"lumens": 500},
      desc="Pistol-style rail light with ambidextrous paddles. Fits long guns too.")
def acc_light_compact(b):
    Z = 0.0185
    clamp(b, 0.022, top=0.004, bolts=(0.0,))
    body = b.loft('body', [B(-0.0300, 0.0260, 0.0050, 0.0280, 0.0040, rt=0.0060),
                           B(-0.0260, 0.0300, 0.0035, 0.0335, 0.0045, rt=0.0080),
                           B(0.0200, 0.0300, 0.0035, 0.0335, 0.0045, rt=0.0080),
                           B(0.0255, 0.0290, 0.0040, 0.0330, 0.0045, rt=0.0080)], mat='secondary', bevel=0.0008)
    for s in (-1, 1):
        for k in range(3):
            cut(b, body, b.stadium('vent%d%d' % (s + 1, k), 0.0140, 0.0016, 0.0016, (s * 0.0150, 0.0040, 0.0120 + k * 0.0060),
                                  long='Y', deep='X'))
    b.lathe('head', [(0.0230, 0.0135), (0.0300, 0.0135), (0.0308, 0.0128), (0.0308, 0.0104), (0.0300, 0.0102)],
            loc=(0, 0, Z), mat='metal', segs=48)
    b.cyl('refl', 0.0035, 0.0060, (0, 0.0270, Z), axis='Y', mat='bare', segs=32, r2=0.0100, bevel=0)
    b.cyl('led', 0.0030, 0.0006, (0, 0.0242, Z), axis='Y', mat='emit', segs=16, bevel=0)
    lens(b, 'lens', 0.0102, 0.0302, Z)
    b.cyl('pivot', 0.0020, 0.0360, (0, -0.0190, 0.0100), axis='X', mat='bare', segs=14, bevel=0.0002)
    for s in (-1, 1):
        b.profile('paddle%d' % (s + 1), [(-0.0360, 0.0075), (-0.0200, 0.0075), (-0.0170, 0.0110), (-0.0200, 0.0210),
                                         (-0.0300, 0.0225), (-0.0360, 0.0190)], 0.0026, loc=(s * 0.0157, 0, 0),
                  mat='rubber', round=0.0011, bevel=0.0004)
        for k in range(3):
            b.cyl('pr%d%d' % (s + 1, k), 0.0008, 0.0085, (s * 0.0170, -0.0320 + k * 0.0035, 0.0150), axis='Z',
                  mat='rubber', segs=10, bevel=0.0002)
    b.box('key', (0.0040, 0.0040, 0.0040), (0, 0.0, 0.0020), mat='metal', bevel=0.0004)
    b.fx("emit", (0, 0.0310, Z))


def _grip_secs(z0, z1, w0, d0, flare, step=0.003, groove=0.0011, rib=0.0004):
    """Vertical grip sections with finger grooves and fine horizontal ribs."""
    secs = []
    z = z0
    i = 0
    while z <= z1 + 1e-9:
        t = (z - z0) / max(1e-6, z1 - z0)
        g = -groove * (0.5 + 0.5 * math.cos(2 * math.pi * t * 3.5))
        rr = rib if i % 2 else 0.0
        w = w0 + flare * t ** 3 + g + rr
        d = d0 + flare * t ** 3 + g + rr
        secs.append(dict(z=z, w=w, d=d, r=min(w, d) / 2 * 0.9, y=-0.0006 * t))
        z += step
        i += 1
    return secs


@part(id="acc_foregrip_vertical", name="Vertical Foregrip", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.06, "adsTime": 0.03, "mobility": -0.01},
      desc="Full-length vertical grip with finger ridges. Best recoil control.")
def acc_foregrip_vertical(b):
    clamp(b, 0.040, top=0.004, bolts=(-0.012, 0.012), mat='secondary')
    b.loft('cap', [B(-0.0205, 0.0250, 0.0030, 0.0110, 0.0030, rt=0.0035),
                   B(-0.0180, 0.0288, 0.0030, 0.0130, 0.0040, rt=0.0050),
                   B(0.0180, 0.0288, 0.0030, 0.0130, 0.0040, rt=0.0050),
                   B(0.0205, 0.0250, 0.0030, 0.0110, 0.0030, rt=0.0035)], mat='secondary', bevel=0.0006)
    vloft(b, 'neck', [dict(z=0.0090, w=0.0270, d=0.0330, r=0.0110), dict(z=0.0160, w=0.0285, d=0.0318, r=0.0125),
                      dict(z=0.0230, w=0.0290, d=0.0318, r=0.0130)], mat='secondary', interp=3, segs=7)
    vloft(b, 'grip', _grip_secs(0.0220, 0.0980, 0.0292, 0.0320, 0.0030), mat='secondary', interp=1, segs=7)
    b.lathe('end', [(0.0975, 0.0168), (0.1030, 0.0170), (0.1058, 0.0140), (0.1068, 0.0)], loc=(0, 0.0, 0), axis='Z',
            mat='rubber', segs=48)
    b.screw('plug', (0, 0, 0.1062), axis='Z', r=0.0055, height=0.0010, kind='slot', mat='metal')


@part(id="acc_foregrip_stubby", name="Stubby Grip", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.03, "spread": -0.03, "adsTime": 0.01},
      desc="Short flared hand stop / grip. Light and quick.")
def acc_foregrip_stubby(b):
    clamp(b, 0.036, top=0.004, bolts=(0.0,), mat='secondary')
    b.loft('cap', [B(-0.0185, 0.0250, 0.0030, 0.0105, 0.0030, rt=0.0035),
                   B(-0.0160, 0.0288, 0.0030, 0.0120, 0.0040, rt=0.0050),
                   B(0.0160, 0.0288, 0.0030, 0.0120, 0.0040, rt=0.0050),
                   B(0.0185, 0.0250, 0.0030, 0.0105, 0.0030, rt=0.0035)], mat='secondary', bevel=0.0006)
    secs = [dict(z=0.0090, w=0.0265, d=0.0310, r=0.0110), dict(z=0.0150, w=0.0270, d=0.0285, r=0.0120)]
    z = 0.0180
    i = 0
    while z < 0.0400:
        rr = 0.0005 if i % 2 else 0.0
        t = (z - 0.018) / 0.022
        secs.append(dict(z=z, w=0.0272 + 0.0020 * t + rr, d=0.0285 + 0.0020 * t + rr, r=0.0125))
        z += 0.0028
        i += 1
    secs += [dict(z=0.0440, w=0.0330, d=0.0340, r=0.0150), dict(z=0.0480, w=0.0365, d=0.0370, r=0.0170),
             dict(z=0.0500, w=0.0368, d=0.0372, r=0.0172)]
    vloft(b, 'grip', secs, mat='secondary', interp=1, segs=7)
    b.lathe('end', [(0.0495, 0.0182), (0.0530, 0.0183), (0.0546, 0.0150), (0.0552, 0.0)], loc=(0, 0.0, 0), axis='Z',
            mat='rubber', segs=48)


@part(id="acc_foregrip_angled", name="Angled Foregrip", slot="accessory", fits=["bottom"],
      mods={"adsTime": -0.04, "recoil": -0.02, "mobility": -0.01},
      desc="Low-profile angled grip. Faster to shoulder, less leverage than a vertical grip.")
def acc_foregrip_angled(b):
    clamp(b, 0.050, top=0.004, bolts=(-0.016, 0.016), mat='secondary')
    pts = [(0.048, 0.004), (-0.038, 0.004), (-0.044, 0.010), (-0.046, 0.030), (-0.041, 0.043), (-0.031, 0.048),
           (-0.022, 0.0465), (-0.012, 0.035), (0.006, 0.021), (0.030, 0.0125), (0.048, 0.0085)]
    body = b.profile('body', pts, 0.026, mat='secondary', round=0.0050, bevel=0.0010)
    cut(b, body, b.stadium('lh', 0.0180, 0.0060, 0.04, (0, -0.0300, 0.0260), long='Z', deep='X'))
    inset = [(0.026, 0.0075), (-0.030, 0.0075), (-0.036, 0.0125), (-0.0375, 0.0275), (-0.0335, 0.0370),
             (-0.0270, 0.0400), (-0.0160, 0.0320), (0.0030, 0.0175), (0.026, 0.0105)]
    for s in (-1, 1):
        pad = b.profile('inset%d' % (s + 1), inset, 0.0014, loc=(s * 0.0128, 0, 0), mat='rubber', round=0.0006,
                        bevel=0.0002)
        cut(b, pad, b.stadium('pad_lh%d' % (s + 1), 0.0200, 0.0080, 0.01, (s * 0.0128, -0.0300, 0.0260), long='Z',
                             deep='X'))
    rounded_ridges(b, 'ridge', (-0.012, 0.035), (0.006, 0.021), 4, 0.022)


@part(id="acc_handstop", name="Hand Stop", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.03, "mobility": -0.005},
      desc="Small ramped hand stop for a consistent support-hand index.")
def acc_handstop(b):
    clamp(b, 0.036, top=0.004, bolts=(0.0,), mat='secondary')
    body = b.profile('body', [(-0.024, 0.004), (0.020, 0.004), (0.022, 0.008), (0.0185, 0.026), (0.0125, 0.030),
                              (0.0065, 0.0285), (-0.024, 0.0100)], 0.024, mat='secondary', round=0.0045, bevel=0.0008)
    cut(b, body, b.stadium('lh', 0.0120, 0.0050, 0.04, (0, 0.0060, 0.0110), long='Y', deep='X'))
    rounded_ridges(b, 'ridge', (-0.024, 0.010), (0.0065, 0.0285), 5, 0.020)


@part(id="acc_bipod", name="Folding Bipod", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.08, "spread": -0.05, "mobility": -0.08, "adsTime": 0.06},
      desc="Rail-mount bipod shown folded forward. Steadier, heavy to swing.")
def acc_bipod(b):
    Z = 0.0185
    clamp(b, 0.030, top=0.004, bolts=(0.0,), lever=True)
    b.loft('house', [B(-0.0220, 0.0220, 0.0035, 0.0225, 0.0030, rt=0.0055),
                     B(-0.0185, 0.0260, 0.0035, 0.0270, 0.0035, rt=0.0070),
                     B(0.0180, 0.0260, 0.0035, 0.0270, 0.0035, rt=0.0070),
                     B(0.0235, 0.0240, 0.0035, 0.0225, 0.0030, rt=0.0060)], bevel=0.0007)
    b.cyl('pivot', 0.0045, 0.0440, (0, 0.0140, Z), axis='X', mat='bare', segs=20)
    for s in (-1, 1):
        b.screw('pv%d' % (s + 1), (s * 0.0220, 0.0140, Z), axis='X' if s > 0 else '-X', r=0.0040, height=0.0012,
                kind='hex', mat='metal')
    turret(b, 'tension', (0, -0.0060, 0.0262), r=0.0065, h=0.0075, n=20, ticks=0, cap='plain')
    for s in (-1, 1):
        x = s * 0.0165
        b.loft('yoke%d' % (s + 1), [S(0.0060, 0.0080, 0.0130, 0.0030, Z, x=x), S(0.0140, 0.0085, 0.0150, 0.0035, Z, x=x),
                                    S(0.0230, 0.0080, 0.0130, 0.0030, Z, x=x)], mat='metal', bevel=0.0005, interp=2)
        b.tube('upper%d' % (s + 1), 0.0056, 0.0046, 0.0960, (x, 0.0700, Z), mat='metal', segs=24)
        cut(b, b.objs[-1], b.box('ufl%d' % (s + 1), (0.004, 0.06, 0.03), (x + s * 0.0072, 0.0700, Z), bevel=0))
        pts = [(0.1100, 0.0043)]
        y = 0.1200
        while y < 0.1660:
            pts += [(y, 0.0043), (y + 0.0006, 0.0039), (y + 0.0024, 0.0039), (y + 0.0030, 0.0043)]
            y += 0.0090
        pts += [(0.1720, 0.0043)]
        b.lathe('lower%d' % (s + 1), pts, loc=(x, 0, Z), mat='bare', segs=20)
        b.tube('collar%d' % (s + 1), 0.0068, 0.0055, 0.0100, (x, 0.1150, Z), mat='metal', segs=24)
        b.cyl('btn%d' % (s + 1), 0.0022, 0.0030, (x + s * 0.0068, 0.1150, Z), axis='X', mat='bare', segs=14,
              bevel=0.0003)
        b.lathe('foot%d' % (s + 1), [(0.1720, 0.0048), (0.1760, 0.0070), (0.1840, 0.0068), (0.1880, 0.0040),
                                     (0.1890, 0.0)], loc=(x, 0, Z), mat='rubber', segs=24)
    b.box('spring', (0.0300, 0.0040, 0.0020), (0, 0.0230, Z - 0.0060), mat='bare', bevel=0.0004)
