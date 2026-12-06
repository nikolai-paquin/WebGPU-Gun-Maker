"""Extra shared attachments (group `extras`): thermal / 12x / holo+magnifier optics, hex suppressor, linear
compensator, laser-light unit and grip-pod. Helpers are copied from attachments.py (same conventions).

  optic      origin = bottom centre of the mount on the rail top surface, mount centred lengthwise
  muzzle     origin = bore axis at the rear face, extends +Y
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
    b.socket('offset', (px, y, pz), slot='offset', rot=(0, 45, 0), label='Offset Sight')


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



def _throw_lever(b, name, y, AX, r0, a_deg, mat='metal'):
    """Shaped throw lever fin on a magnification ring (r0 = ring radius, a_deg = angle around the tube)."""
    with Frame(b, (0, y, AX), (0, 90 - a_deg, 0)):
        b.profile(name, [(-0.0050, r0 - 0.0012), (0.0050, r0 - 0.0012), (0.0034, r0 + 0.0090), (0.0014, r0 + 0.0104),
                         (-0.0014, r0 + 0.0104), (-0.0034, r0 + 0.0090)], 0.0042, mat=mat, round=0.0012, bevel=0.0004)


def _flats(b, body, y0, y1, half=0.0122):
    for s in (-1, 1):
        cut(b, body, b.box('flat%d' % (s + 1), (0.006, y1 - y0, 0.04), (s * (half + 0.003), (y0 + y1) / 2, 0), bevel=0))


def _radial_cut(b, body, cutter, a_deg):
    """Rotate a cutter built on +Z around the bore (Y axis) to angle a_deg (0 = +X, 90 = top) and cut."""
    xform(cutter, rot=(0, 90 - a_deg, 0))
    return cut(b, body, cutter)


def _supp_cap(b, y0, L, r, fr):
    """Front end cap: stepped, bored, with spanner holes."""
    cap = b.lathe('cap', [(y0, r + 0.0001), (L - 0.0040, r + 0.0001), (L - 0.0015, r - 0.0010), (L, r - 0.0025),
                          (L, 0.0)], mat='metal', segs=48)
    cut(b, cap, b.cyl('fbore', 0.0060, 0.03, (0, L, 0), segs=32))
    cut(b, cap, b.cyl('fcham', 0.0060, 0.0030, (0, L - 0.0002, 0), axis='Y', segs=32, r2=0.0080))
    for i in range(6):
        a = math.radians(30 + 60 * i)
        cut(b, cap, b.cyl('wh%d' % i, 0.0013, 0.0040, (fr * math.cos(a), L, fr * math.sin(a)), axis='Y', segs=12))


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


# =============================================================================== optics
@part(id="opt_thermal", name="Thermal Sight 2.5x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.22, "mobility": -0.06, "spread": 0.03},
      props={"zoom": 2.5, "reticle": "cross", "eyeRelief": 0.05, "thermal": True},
      desc="Boxy uncooled thermal weapon sight with a rubber eyecup. Sees heat through smoke, slow and heavy to bring up.")
def opt_thermal(b):
    AX = 0.038
    HW = 0.025
    clamp(b, 0.060, top=0.005, bolts=(-0.018, 0.018), lever=True)
    b.loft('riser', [B(-0.0340, 0.0240, 0.004, 0.0120, 0.0020), B(-0.0310, 0.0300, 0.004, 0.0135, 0.0025),
                     B(0.0310, 0.0300, 0.004, 0.0135, 0.0025), B(0.0340, 0.0240, 0.004, 0.0120, 0.0020)],
           mat='metal', bevel=0.0006)
    body = b.loft('body', [B(-0.0600, 0.0430, 0.0150, 0.0610, 0.0060, rt=0.0080),
                           B(-0.0550, 0.0500, 0.0110, 0.0650, 0.0070, rt=0.0100),
                           B(0.0400, 0.0500, 0.0110, 0.0650, 0.0070, rt=0.0100),
                           B(0.0470, 0.0450, 0.0135, 0.0625, 0.0060, rt=0.0085)], bevel=0.0008)
    cut(b, body, b.cyl('chan', 0.0128, 0.14, (0, -0.006, AX), segs=40))
    cut(b, body, b.stadium('lpanel', 0.0520, 0.0200, 0.0016, (-HW, -0.0080, AX + 0.0030), long='Y', deep='X'))
    # heat-sink pocket with raised fins on the right
    cut(b, body, b.stadium('hs_pocket', 0.0540, 0.0300, 0.0030, (HW, 0.0100, AX - 0.0020), long='Y', deep='X'))
    for k in range(5):
        b.box('hs_fin%d' % k, (0.0026, 0.0420 if k in (0, 4) else 0.0490, 0.0026), (HW - 0.0002, 0.0100, AX - 0.0020 + (k - 2) * 0.0055),
              mat='primary', bevel=0.0006)
    for s in (-1, 1):  # housing split line
        cut(b, body, b.box('split%d' % (s + 1), (0.0044, 0.0940, 0.0032), (s * HW, -0.0065, 0.0170), bevel=0))
        b.box('gasket%d' % (s + 1), (0.0012, 0.0930, 0.0014), (s * (HW - 0.0012), -0.0065, 0.0170), mat='rubber', bevel=0)
        for yy in (-0.0490, 0.0350):
            for zz in (0.0210, 0.0535):
                b.screw('sc%d_%d_%d' % (s + 1, int(yy * 1000 + 60), int(zz * 1000)), (s * HW, yy, zz),
                        axis='X' if s > 0 else '-X', r=0.0017, height=0.0008, kind='torx', mat='metal')
    b.text('model', 'TS-25', 0.0050, (-HW + 0.0008, -0.0080, AX + 0.0055), side='left')
    b.text('sub', 'THERMAL 2.5x', 0.0022, (-HW + 0.0008, -0.0080, AX - 0.0020), side='left')
    # top control pad
    b.loft('pad', [B(-0.0420, 0.0270, 0.0640, 0.0668, 0.0020), B(-0.0400, 0.0290, 0.0640, 0.0672, 0.0025),
                   B(0.0200, 0.0290, 0.0640, 0.0672, 0.0025), B(0.0220, 0.0270, 0.0640, 0.0668, 0.0020)],
           mat='secondary', bevel=0.0004, interp=1)
    for k, yy in enumerate((-0.0320, -0.0200, -0.0080)):
        for s in (-1, 1):
            b.box('btn%d%d' % (k, s + 1), (0.0092, 0.0086, 0.0024), (s * 0.0064, yy, 0.0679), mat='rubber', bevel=0.0009)
    b.cyl('pwr_ring', 0.0056, 0.0016, (0, 0.0090, 0.0676), axis='Z', mat='metal', segs=28, bevel=0.0003)
    b.cyl('pwr', 0.0042, 0.0026, (0, 0.0090, 0.0683), axis='Z', mat='accent', segs=24, bevel=0.0007)
    for k in range(3):  # grip ribs ahead of the pad
        b.box('rib%d' % k, (0.0260, 0.0024, 0.0014), (0, 0.0285 + k * 0.0055, 0.0653), mat='primary', bevel=0.0005)
    # battery compartment on the right
    turret(b, 'batt', (HW, -0.0360, AX + 0.0020), rot=(0, 90, 0), r=0.0098, h=0.0065, n=30, ticks=0, cap='slot')
    b.box('tether', (0.0012, 0.0030, 0.0120), (HW + 0.0004, -0.0360, AX - 0.0125), mat='rubber', bevel=0.0004)
    # eyepiece + bellows eyecup
    shell(b, 'eye', [(-0.0920, 0.0178, 0.0142), (-0.0800, 0.0178, 0.0142), (-0.0760, 0.0165, 0.0135),
                     (-0.0560, 0.0165, 0.0135)], loc=(0, 0, AX), mat='primary', segs=48)
    b.tube('eye_flange', 0.0200, 0.0160, 0.0030, (0, -0.0605, AX), mat='metal', segs=48)
    knurl_y(b, 'dio', -0.0860, 0.0090, 0.0185, n=40, cz=AX, mat='primary', core=False)
    shell(b, 'eyecup', [(-0.1230, 0.0228, 0.0200), (-0.1190, 0.0236, 0.0190), (-0.1120, 0.0222, 0.0172),
                        (-0.1060, 0.0230, 0.0165), (-0.1000, 0.0206, 0.0152), (-0.0950, 0.0212, 0.0150),
                        (-0.0900, 0.0190, 0.0148)], loc=(0, 0, AX), mat='rubber', segs=48)
    # objective, focus ring and hood
    shell(b, 'obj', [(0.0440, 0.0215, 0.0175), (0.0610, 0.0215, 0.0175), (0.0635, 0.0236, 0.0190),
                     (0.0830, 0.0236, 0.0190), (0.0845, 0.0229, 0.0190)], loc=(0, 0, AX), mat='primary', segs=48)
    knurl_y(b, 'focus', 0.0730, 0.0130, 0.0243, n=44, cz=AX, mat='primary', core=False)
    b.tube('obj_flange', 0.0228, 0.0200, 0.0030, (0, 0.0480, AX), mat='metal', segs=48)
    shell(b, 'hood', [(0.0835, 0.0246, 0.0208), (0.1060, 0.0246, 0.0214), (0.1075, 0.0240, 0.0214)],
          loc=(0, 0, AX), mat='rubber', segs=48)
    lens(b, 'lens_r', 0.0141, -0.0820, AX)
    lens(b, 'lens_f', 0.0189, 0.0790, AX)
    b.fx("sight", (0, -0.0820, AX))
    off_pad(b, 0.0080, 0.0370, 0.0200, [(0.0300, 0.0070), (0.0130, 0.0070), (0.0130, 0.0130), (0.0240, 0.0200)])


@part(id="opt_scope_12x", name="Longshot 12x", slot="optic", fits=["pic"],
      mods={"adsTime": 0.36, "mobility": -0.10, "spread": 0.08},
      props={"zoom": 12, "reticle": "mildot", "eyeRelief": 0.09},
      desc="Heavy 34 mm long-range scope with a 56 mm objective, side focus and a one-piece mount with a piggyback pad.")
def opt_scope_12x(b):
    AX = 0.040
    Y0 = 0.010
    R = 0.0171
    RO = R + 0.0034
    # one-piece mount
    clamp(b, 0.120, top=0.005, bolts=(-0.045, 0.0, 0.045))
    mnt = b.profile('mount', [(-0.0600, 0.0040), (0.0600, 0.0040), (0.0600, 0.0125), (0.0560, 0.0160),
                              (-0.0560, 0.0160), (-0.0600, 0.0125)], 0.0240, mat='metal', round=0.0035, bevel=0.0006)
    for k, yy in enumerate((-0.0180, 0.0180)):
        cut(b, mnt, b.stadium('lh%d' % k, 0.0260, 0.0052, 0.04, (0, yy, 0.0102), long='Y', deep='X'))
    b.text('mnt_t', '34MM  20 MOA', 0.0020, (-0.0120, 0.0, 0.0140), side='left')
    RY = (-0.0450, 0.0450)
    for k, yy in enumerate(RY):
        ring(b, 'ring%d' % k, yy, AX, R, 0.0160, 0.0150, lighten=False)
    # piggyback pad on the rear ring cap
    PT = AX + RO + 0.0085
    pad = b.loft('pb_pad', [B(RY[0] - 0.0170, 0.0260, AX + 0.0100, PT, 0.0012),
                            B(RY[0] + 0.0170, 0.0260, AX + 0.0100, PT, 0.0012)], mat='metal', bevel=0.0005, interp=0)
    cut(b, pad, b.cyl('pb_c', RO - 0.0006, 0.06, (0, RY[0], AX), segs=48))
    cut(b, pad, b.stadium('pb_lh', 0.0130, 0.0030, 0.04, (0, RY[0], AX + 0.0252), long='Y', deep='X'))
    for s in (-1, 1):
        for j in (-1, 1):
            b.screw('pb_s%d%d' % (s + 1, j + 1), (s * 0.0130, RY[0] + j * 0.0125, AX + 0.0252), axis='X' if s > 0 else '-X',
                    r=0.0014, height=0.0007, kind='torx', mat='bare')
    b.socket('piggyback', (0, RY[0], PT), slot='piggyback', label='Piggyback Sight')
    # scope body
    shell(b, 'scope', [(-0.1950, 0.0225, 0.0195), (-0.1870, 0.0238, 0.0200), (-0.1400, 0.0238, 0.0200),
                       (-0.1370, 0.0224, 0.0190), (-0.1330, 0.0210, 0.0176), (-0.1130, 0.0210, 0.0176),
                       (-0.1090, 0.0190, 0.0155), (-0.1050, 0.0171, 0.0148), (0.0620, 0.0171, 0.0148),
                       (0.0680, 0.0180, 0.0155), (0.1100, 0.0300, 0.0270), (0.1500, 0.0306, 0.0276),
                       (0.1560, 0.0314, 0.0280), (0.1600, 0.0314, 0.0280)], loc=(0, Y0, AX), mat='primary', segs=48)
    shell(b, 'shade', [(0.1590, 0.0308, 0.0288), (0.2150, 0.0308, 0.0288), (0.2165, 0.0316, 0.0288),
                       (0.2220, 0.0316, 0.0288)], loc=(0, Y0, AX), mat='primary', segs=48)
    knurl_y(b, 'shk', Y0 + 0.1640, 0.0060, 0.0314, n=56, cz=AX, mat='primary', core=False, depth=0.0006)
    b.text('model', 'LR-12  3-12x56', 0.0032, (-0.03035, Y0 + 0.1320, AX), side='left')
    shell(b, 'eyecup', [(-0.2010, 0.0228, 0.0199), (-0.2000, 0.0233, 0.0201), (-0.1945, 0.0229, 0.0198)],
          loc=(0, Y0, AX), mat='rubber', segs=48)
    knurl_y(b, 'eyek', Y0 - 0.1640, 0.0110, 0.0242, n=40, cz=AX, mat='primary', core=False)
    # power ring with fins + throw lever
    b.tube('power', 0.0218, 0.0204, 0.0130, (0, Y0 - 0.1230, AX), mat='secondary', segs=48)
    for i in range(12):
        radial_box(b, 'fin%d' % i, (0.0024, 0.0110, 0.0030), 0.0229, 15 + 30 * i, Y0 - 0.1230, mat='secondary', cz=AX)
    _throw_lever(b, 'throw', Y0 - 0.1230, AX, 0.0218, 30)
    # saddle and turrets
    sad = b.loft('saddle', [S(Y0 - 0.0260, 0.0360, 0.0360, 0.0100, AX), S(Y0 - 0.0220, 0.0420, 0.0410, 0.0112, AX),
                            S(Y0 + 0.0220, 0.0420, 0.0410, 0.0112, AX), S(Y0 + 0.0260, 0.0360, 0.0360, 0.0100, AX)],
                 bevel=0.0006, interp=2)
    cut(b, sad, b.cyl('sad_c', 0.0165, 0.08, (0, Y0, AX), segs=48))
    turret(b, 'elev', (0, Y0, AX + 0.0202), r=0.0128, h=0.0150, n=40, ticks=30, boss_r=0.0122, cap='hex')
    b.tube('zstop', 0.0132, 0.0116, 0.0012, (0, Y0, AX + 0.0202 + 0.0047), axis='Z', mat='accent', segs=48)
    turret(b, 'wind', (0.0207, Y0, AX), rot=(0, 90, 0), r=0.0108, h=0.0120, n=0, ticks=0, boss_r=0.0112, cap='plain')
    # side focus (parallax) with the illumination knob stacked on it
    turret(b, 'focus', (-0.0207, Y0, AX), rot=(0, -90, 0), r=0.0140, h=0.0150, n=44, ticks=24, boss_r=0.0132, cap='plain')
    turret(b, 'illum', (-0.0207 - 0.0150, Y0, AX), rot=(0, -90, 0), r=0.0088, h=0.0075, n=26, ticks=11, boss=False,
           cap='slot')
    lens(b, 'lens_r', 0.0198, Y0 - 0.1860, AX)
    lens(b, 'lens_f', 0.0276, Y0 + 0.1520, AX)
    lens(b, 'lens_i', 0.0148, Y0 + 0.0600, AX)
    b.fx("sight", (0, Y0 - 0.1860, AX))
    off_pad(b, RY[0], 0.0270, 0.0205, [(0.0170, 0.0070), (0.0100, 0.0080), (0.0100, 0.0155)])


@part(id="opt_holo_mag", name="Holo + 3x Magnifier", slot="optic", fits=["pic"],
      mods={"adsTime": 0.13, "mobility": -0.045, "spread": 0.02},
      props={"zoom": 3, "reticle": "circle", "eyeRelief": 0.06},
      desc="Holographic sight with a 3x flip magnifier on one shared base. Reach of a prism, bulk of two optics.")
def opt_holo_mag(b):
    SL = 0.0375
    H = 0.0330   # holo centre
    clamp(b, 0.150, top=0.005, bolts=(-0.055, 0.0, 0.055), lever=True)
    b.loft('plate', [B(-0.0780, 0.0260, 0.004, 0.0085, 0.0020), B(-0.0745, 0.0310, 0.004, 0.0100, 0.0025),
                     B(0.0745, 0.0310, 0.004, 0.0100, 0.0025), B(0.0780, 0.0260, 0.004, 0.0085, 0.0020)],
           mat='metal', bevel=0.0006, interp=1)
    # ---------------- holographic sight (front)
    base = b.loft('base', [B(H - 0.0400, 0.0260, 0.006, 0.0170, 0.002, rt=0.0035),
                           B(H - 0.0360, 0.0320, 0.006, 0.0205, 0.0025, rt=0.0045),
                           B(H + 0.0380, 0.0320, 0.006, 0.0205, 0.0025, rt=0.0045),
                           B(H + 0.0440, 0.0260, 0.006, 0.0150, 0.002, rt=0.0035)], bevel=0.0007)
    for s in (-1, 1):
        cut(b, base, b.stadium('bgrv%d' % (s + 1), 0.0460, 0.0022, 0.0014, (s * 0.0160, H - 0.0080, 0.0125), long='Y',
                               deep='X'))
    hood = b.loft('hood', [S(H - 0.0205, 0.0362, 0.0330, 0.0060, SL, rb=0.003),
                           S(H - 0.0175, 0.0380, 0.0345, 0.0070, SL, rb=0.003),
                           S(H + 0.0385, 0.0380, 0.0345, 0.0070, SL, rb=0.003),
                           S(H + 0.0425, 0.0396, 0.0365, 0.0078, SL + 0.0003, rb=0.003)], bevel=0.0008, interp=2)
    cut(b, hood, b.loft('hood_c', [S(H - 0.03, 0.0300, 0.0255, 0.0030, SL + 0.0005),
                                   S(H + 0.05, 0.0300, 0.0255, 0.0030, SL + 0.0005)], interp=0))
    cut(b, hood, b.stadium('lpanel', 0.0360, 0.0130, 0.0016, (-0.0190, H + 0.0120, SL), long='Y', deep='X'))
    cut(b, hood, b.stadium('rpanel', 0.0190, 0.0130, 0.0016, (0.0190, H + 0.0285, SL), long='Y', deep='X'))
    for k, yy in enumerate((H - 0.0195, H + 0.0405)):  # window bezel lips
        lip = b.loft('lip%d' % k, [S(yy - 0.0012, 0.0322, 0.0277, 0.0040, SL + 0.0005),
                                   S(yy + 0.0012, 0.0322, 0.0277, 0.0040, SL + 0.0005)], mat='metal', interp=0)
        cut(b, lip, b.loft('lip_c%d' % k, [S(yy - 0.01, 0.0290, 0.0245, 0.0028, SL + 0.0005),
                                           S(yy + 0.01, 0.0290, 0.0245, 0.0028, SL + 0.0005)], interp=0))
    b.text('model', 'HX-3M', 0.0034, (-0.01825, H + 0.0120, SL), side='left')
    for k in range(4):  # top grip ribs
        b.box('rib%d' % k, (0.0240, 0.0026, 0.0014), (0, H - 0.006 + k * 0.011, SL + 0.0178), mat='primary', bevel=0.0005)
    for k, yy in enumerate((H + 0.036, H - 0.016)):
        b.box('glass%d' % k, (0.0300, 0.0009, 0.0255), (0, yy, SL + 0.0005), mat='lens', bevel=0)
    rear = b.loft('rear', [B(H - 0.0420, 0.0270, 0.0070, 0.0225, 0.0030, rt=0.0045),
                           B(H - 0.0390, 0.0300, 0.0070, 0.0240, 0.0035, rt=0.0050),
                           B(H - 0.0195, 0.0300, 0.0070, 0.0240, 0.0035, rt=0.0050)], mat='secondary', bevel=0.0005,
                  interp=2)
    cut(b, rear, b.loft('panel_c', [B(H - 0.0440, 0.0220, 0.0105, 0.0195, 0.0015), B(H - 0.0410, 0.0220, 0.0105, 0.0195, 0.0015)],
                       interp=0))
    for k, xx in enumerate((-0.0068, 0.0, 0.0068)):
        b.box('btn%d' % k, (0.0050, 0.0022, 0.0045), (xx, H - 0.0415, 0.0150), mat='rubber' if k != 1 else 'accent',
              bevel=0.0006)
    b.cyl('batt', 0.0062, 0.0310, (0, H + 0.0300, 0.0138), axis='X', mat='secondary', segs=32, bevel=0.0004)
    turret(b, 'batt_cap', (0.0158, H + 0.0300, 0.0138), rot=(0, 90, 0), r=0.0064, h=0.0034, n=24, boss=False, ticks=0,
           cap='slot')
    b.loft('wing', [B(H - 0.0140, 0.0040, 0.0225, 0.0395, 0.0015, x=0.0202), B(H + 0.0140, 0.0040, 0.0225, 0.0395, 0.0015, x=0.0202)],
           mat='primary', bevel=0.0005, interp=0)
    for k, yy in enumerate((H - 0.0065, H + 0.0065)):
        turret(b, 'adj%d' % k, (0.0222, yy, 0.0310), rot=(0, 90, 0), r=0.0038, h=0.0034, n=14, boss=False, ticks=10,
               cap='slot')
    # ---------------- 3x magnifier on a flip-to-side mount (rear)
    MY = -0.0530
    mm = b.loft('mag_mount', [B(MY - 0.0200, 0.0260, 0.0080, 0.0165, 0.0020, rt=0.0030),
                              B(MY - 0.0170, 0.0300, 0.0080, 0.0185, 0.0025, rt=0.0035),
                              B(MY + 0.0170, 0.0300, 0.0080, 0.0185, 0.0025, rt=0.0035),
                              B(MY + 0.0200, 0.0260, 0.0080, 0.0165, 0.0020, rt=0.0030)], mat='metal', bevel=0.0006)
    cut(b, mm, b.stadium('mm_p', 0.0220, 0.0045, 0.0016, (-0.0150, MY, 0.0130), long='Y', deep='X'))
    # hinge along the right edge
    HX, HZ = 0.0160, 0.0185
    b.cyl('hinge_pin', 0.0026, 0.0420, (HX, MY, HZ), axis='Y', mat='bare', segs=16, bevel=0.0003)
    for k, dy in enumerate((-0.0140, 0.0, 0.0140)):
        b.tube('knuckle%d' % k, 0.0054, 0.0025, 0.0115, (HX, MY + dy, HZ), mat='metal' if k != 1 else 'primary', segs=28)
    fenced_button(b, 'flip', -0.0150, MY + 0.0100, 0.0145, -1, w=0.0070, h=0.0050)
    ring(b, 'mring', MY, SL, 0.0162, 0.0220, 0.0180, mat='primary', lighten=False)
    shell(b, 'mag', [(-0.0940, 0.0176, 0.0148), (-0.0800, 0.0176, 0.0148), (-0.0770, 0.0162, 0.0140),
                     (-0.0300, 0.0162, 0.0140), (-0.0270, 0.0178, 0.0152), (-0.0160, 0.0178, 0.0152),
                     (-0.0145, 0.0172, 0.0152)], loc=(0, 0, SL), mat='primary', segs=48)
    shell(b, 'eyecup', [(-0.1040, 0.0198, 0.0166), (-0.1000, 0.0202, 0.0160), (-0.0930, 0.0185, 0.0150)],
          loc=(0, 0, SL), mat='rubber', segs=48)
    knurl_y(b, 'dio', -0.0870, 0.0080, 0.0183, n=40, cz=SL, mat='primary', core=False)
    turret(b, 'm_elev', (0, -0.0340, SL + 0.0160), r=0.0040, h=0.0036, n=14, boss=False, ticks=0, cap='slot')
    turret(b, 'm_wind', (0.0160, -0.0340, SL), rot=(0, 90, 0), r=0.0040, h=0.0036, n=14, boss=False, ticks=0, cap='slot')
    b.text('mag_t', '3X', 0.0030, (-0.01625, -0.0345, SL), side='left')
    lens(b, 'lens_r', 0.0147, -0.0910, SL)
    lens(b, 'lens_f', 0.0151, -0.0180, SL)
    b.fx("sight", (0, -0.0910, SL))
    off_pad(b, -0.0170, 0.0300, 0.0140, [(0.0220, 0.0045), (0.0130, 0.0045), (0.0130, 0.0095)])


# =============================================================================== muzzle devices
@part(id="mz_supp_hex", name="Hex Modular Suppressor", slot="muzzle", fits=["thread"],
      mods={"loudness": -0.60, "recoil": -0.08, "range": 0.02, "adsTime": 0.08, "mobility": -0.055},
      props={"suppressed": True, "flash": 0.04},
      desc="Short, fat hexagonal can built from three stackable baffle modules. Quiet for its length, wide under the sights.")
def mz_supp_hex(b):
    L = 0.115
    RH = 0.0262                      # corner radius of the hexagon
    RF = RH * math.cos(math.pi / 6)  # centre to flat
    col = shell(b, 'collar', [(0.0, 0.0132, 0.0094), (0.0065, 0.0132, 0.0094), (0.0080, 0.0132, 0.0060),
                              (0.0160, 0.0132, 0.0060)], mat='metal', segs=48)
    _flats(b, col, 0.0010, 0.0095, half=0.0124)
    rc = RH - 0.0004
    b.lathe('rear_cap', [(0.0110, 0.0150), (0.0122, 0.0236), (0.0140, rc), (0.0214, rc)], mat='metal', segs=6, bevel=0.0008)
    for i in range(6):  # torx screws on the rear cap flats
        sc = b.screw('rs%d' % i, (0, 0.0172, rc * math.cos(math.pi / 6) - 0.0002), axis='Z', r=0.0023, height=0.0012, kind='torx',
                     mat='bare')
        xform(sc, rot=(0, 90 - (30 + 60 * i), 0))
    M0 = 0.0225
    pts = [(0.0200, RH - 0.0024)]
    mods_y = []
    y = M0
    for k in range(3):
        pts += [(y, RH), (y + 0.0265, RH)]
        mods_y.append(y + 0.01325)
        if k < 2:
            pts += [(y + 0.0269, RH - 0.0024), (y + 0.0291, RH - 0.0024)]
        y += 0.0295
    pts += [(M0 + 0.0880, RH - 0.0030)]
    can = b.lathe('can', pts, mat='primary', segs=6, bevel=0.0011)
    cut(b, can, b.cyl('ibore', 0.0062, 0.25, (0, 0.06, 0), segs=24))
    for k, yy in enumerate(mods_y):
        for a in (30, 90, 150, 210, 270, 330):
            if k == 1 and a == 90:
                continue
            _radial_cut(b, can, b.stadium('pk%d_%d' % (k, a), 0.0190, 0.0080, 0.0030, (0, yy, RF), long='Y', deep='Z'), a)
    for k in range(2):  # bright index rings in the module joints
        b.tube('joint%d' % k, RF - 0.0012, 0.0100, 0.0016, (0, M0 + 0.0280 + k * 0.0295, 0), mat='bare', segs=48)
    b.text('model', 'HX-6 MOD', 0.0034, (0, mods_y[1], RF), side='top')
    _supp_cap(b, L - 0.0080, L, 0.0200, 0.0128)
    b.fx("muzzle", (0, L + 0.001, 0))


@part(id="mz_linear_comp", name="Linear Compensator", slot="muzzle", fits=["thread"],
      mods={"recoil": -0.04, "spread": -0.02, "loudness": 0.06, "range": 0.01, "adsTime": 0.015, "mobility": -0.012},
      props={"suppressed": False, "flash": 0.9},
      desc="Forward-venting blast cone that throws noise and concussion downrange instead of sideways. Barely tames recoil.")
def mz_linear_comp(b):
    L = 0.068
    RO = 0.0162

    def rin(y):
        return 0.0058 if y < 0.0270 else min(0.0140, 0.0058 + (y - 0.0270) * (0.0082 / 0.0370))

    pts = [(0.0, 0.0128, 0.0094), (0.0060, 0.0128, 0.0094), (0.0075, 0.0128, 0.0058), (0.0125, 0.0128, 0.0058),
           (0.0133, 0.0121, 0.0058), (0.0150, 0.0121, 0.0058), (0.0165, 0.0140, 0.0058), (0.0195, RO, 0.0058)]
    for g in (0.0215, 0.0255):  # grip grooves behind the cone
        pts += [(g, RO, rin(g)), (g + 0.0005, RO - 0.0009, rin(g)), (g + 0.0019, RO - 0.0009, rin(g)), (g + 0.0024, RO, rin(g))]
    pts += [(0.0300, RO, rin(0.0300)), (0.0640, RO, rin(0.0640)), (0.0665, 0.0156, 0.0143), (L, 0.0151, 0.0146)]
    body = shell(b, 'body', pts, mat='metal', segs=48)
    _flats(b, body, 0.0010, 0.0118, half=0.0121)
    for i in range(6):  # open windows through the sleeve onto the ported core
        _radial_cut(b, body, b.stadium('win%d' % i, 0.0250, 0.0056, 0.0170, (0, 0.0465, RO), long='Y', deep='Z'), 30 + 60 * i)
    for i in range(6):  # crown notches
        _radial_cut(b, body, b.box('nt%d' % i, (0.0030, 0.0030, 0.0060), (0, L, 0.0150), bevel=0), 60 * i)
    core = b.tube('core', 0.0088, 0.0058, 0.0350, (0, 0.0435, 0), mat='bare', segs=40)
    for k, yy in enumerate((0.0380, 0.0465, 0.0550)):
        for a in (30, 90, 150):
            _radial_cut(b, core, b.cyl('cp%d_%d' % (k, a), 0.0019, 0.03, (0, yy, 0), axis='Z', segs=14), a)
    b.tube('core_lip', 0.0096, 0.0058, 0.0016, (0, 0.0606, 0), mat='bare', segs=40)
    b.fx("muzzle", (0, L, 0))


# =============================================================================== accessories
@part(id="acc_laser_light", name="Laser-Light Combo", slot="accessory",
      mods={"spread": -0.12, "adsTime": 0.035, "mobility": -0.025},
      props={"laserColor": "#ff2020", "lumens": 800},
      desc="One housing with an 800 lm weapon light and a red aiming laser above it. Two tools, one chunky box.")
def acc_laser_light(b):
    LZ = 0.0190    # light axis
    ZL = 0.0420    # laser axis
    HW = 0.0185
    clamp(b, 0.036, top=0.004, bolts=(-0.009, 0.009), lever=True)
    body = b.loft('body', [B(-0.0380, 0.0320, 0.0050, 0.0340, 0.0040, rt=0.0060),
                           B(-0.0340, 0.0370, 0.0035, 0.0375, 0.0045, rt=0.0080),
                           B(0.0140, 0.0370, 0.0035, 0.0375, 0.0045, rt=0.0080),
                           B(0.0200, 0.0340, 0.0045, 0.0360, 0.0045, rt=0.0080)], bevel=0.0008)
    for k in range(3):  # heat-sink grooves on the right
        cut(b, body, b.stadium('grv%d' % k, 0.0340, 0.0016, 0.0016, (HW, -0.0080, 0.0130 + k * 0.0060), long='Y', deep='X'))
    cut(b, body, b.stadium('lpanel', 0.0300, 0.0110, 0.0016, (-HW, -0.0080, 0.0200), long='Y', deep='X'))
    b.text('model', 'LL-800', 0.0034, (-HW + 0.0008, -0.0080, 0.0200), side='left')
    # light head
    head = shell(b, 'head', [(0.0150, 0.0142, 0.0100), (0.0245, 0.0142, 0.0110), (0.0265, 0.0160, 0.0126),
                             (0.0420, 0.0160, 0.0132), (0.0440, 0.0154, 0.0132)], loc=(0, 0, LZ), mat='metal', segs=48)
    for i in range(6):
        c = b.box('cren%d' % i, (0.0052, 0.0036, 0.0060), (0, 0.0442, 0.0150), bevel=0)
        xform(c, rot=(0, 60 - 60 * i, 0))
        xform(c, loc=(0, 0, LZ))
        cut(b, head, c)
    knurl_y(b, 'hk', 0.0330, 0.0080, 0.0164, n=32, cz=LZ, mat='metal', core=False, depth=0.0006)
    b.cyl('refl', 0.0040, 0.0100, (0, 0.0340, LZ), axis='Y', mat='bare', segs=40, r2=0.0128, bevel=0)
    b.cyl('led', 0.0036, 0.0008, (0, 0.0296, LZ), axis='Y', mat='mark', segs=20, bevel=0)
    lens(b, 'lens', 0.0130, 0.0400, LZ)
    # laser tower on top
    b.loft('lz_house', [B(-0.0200, 0.0160, 0.0340, 0.0465, 0.0030, rt=0.0045),
                        B(-0.0160, 0.0190, 0.0340, 0.0490, 0.0035, rt=0.0060),
                        B(0.0190, 0.0190, 0.0340, 0.0490, 0.0035, rt=0.0060),
                        B(0.0230, 0.0170, 0.0350, 0.0475, 0.0030, rt=0.0050)], bevel=0.0006)
    b.lathe('l_bezel', [(0.0210, 0.0060), (0.0262, 0.0060), (0.0270, 0.0054), (0.0270, 0.0037), (0.0264, 0.0036)],
            loc=(0, 0, ZL), mat='metal', segs=32)
    lens(b, 'l_lens', 0.0036, 0.0266, ZL)
    b.cyl('l_diode', 0.0015, 0.0006, (0, 0.0262, ZL), axis='Y', mat='emit', segs=12, bevel=0)
    b.cyl('elev_boss', 0.0038, 0.0012, (0, 0.0060, 0.0492), axis='Z', mat='primary', segs=28, bevel=0.0003)
    b.screw('elev', (0, 0.0060, 0.0498), axis='Z', r=0.0024, height=0.0008, kind='slot', mat='bare')
    b.cyl('wind_boss', 0.0038, 0.0012, (0.0096, 0.0060, ZL), axis='X', mat='primary', segs=28, bevel=0.0003)
    b.screw('wind', (0.0102, 0.0060, ZL), axis='X', r=0.0024, height=0.0008, kind='slot', mat='bare')
    for k in range(3):
        b.box('lfin%d' % k, (0.0130, 0.0016, 0.0014), (0, -0.0120 + k * 0.0042, 0.0493), mat='primary', bevel=0.0004)
    # mode slider on the top deck, left of the tower
    b.loft('mode_bed', [B(-0.0240, 0.0070, 0.0368, 0.0384, 0.0010, x=-0.0135), B(-0.0040, 0.0070, 0.0368, 0.0384, 0.0010, x=-0.0135)],
           mat='secondary', bevel=0.0003, interp=0)
    b.box('mode_sw', (0.0050, 0.0060, 0.0022), (-0.0135, -0.0170, 0.0392), mat='accent', bevel=0.0006)
    # rear: battery cap + ambidextrous rocker paddles
    turret(b, 'batt', (0, -0.0375, 0.0200), rot=(90, 0, 0), r=0.0100, h=0.0050, n=30, boss=False, ticks=0, cap='slot')
    b.cyl('pivot', 0.0018, 0.0420, (0, -0.0280, 0.0110), axis='X', mat='bare', segs=14, bevel=0.0002)
    for s in (-1, 1):
        px = s * HW
        b.loft('paddle%d' % (s + 1), [B(-0.0490, 0.0030, 0.0115, 0.0235, 0.0014, x=px + s * 0.0032),
                                      B(-0.0460, 0.0056, 0.0090, 0.0265, 0.0024, x=px + s * 0.0030),
                                      B(-0.0400, 0.0046, 0.0082, 0.0288, 0.0020, x=px + s * 0.0024),
                                      B(-0.0330, 0.0034, 0.0086, 0.0282, 0.0016, x=px + s * 0.0017),
                                      B(-0.0262, 0.0026, 0.0100, 0.0180, 0.0012, x=px + s * 0.0012)],
               mat='rubber', bevel=0.0, interp=3)
        for k in range(4):  # thumb ribs on the flared rear pad
            b.cyl('pr%d%d' % (s + 1, k), 0.0009, 0.0125, (px + s * (0.0056 - k * 0.0003), -0.0470 + k * 0.0030, 0.0178),
                  axis='Z', mat='rubber', segs=10, bevel=0.0002)
        b.cyl('pboss%d' % (s + 1), 0.0034, 0.0030, (px + s * 0.0014, -0.0280, 0.0110), axis='X', mat='metal', segs=24,
              bevel=0.0004)
        b.screw('pscr%d' % (s + 1), (px + s * 0.0029, -0.0280, 0.0110), axis='X' if s > 0 else '-X', r=0.0020, height=0.0007,
                kind='torx', mat='bare')
        b.screw('sc%d' % (s + 1), (s * 0.0135, 0.0100, 0.0375), axis='Z', r=0.0016, height=0.0008, kind='torx')
    b.fx("emit", (0, 0.0275, ZL))
    b.fx("light", (0, 0.0400, LZ))


@part(id="acc_grip_pod", name="Grip-Pod", slot="accessory", fits=["bottom"],
      mods={"recoil": -0.07, "spread": -0.03, "adsTime": 0.05, "mobility": -0.04},
      desc="Vertical foregrip with two spring-out bipod legs in its base. A rest when prone, extra weight the rest of the time.")
def acc_grip_pod(b):
    clamp(b, 0.040, top=0.004, bolts=(-0.012, 0.012), mat='secondary')
    b.loft('cap', [B(-0.0205, 0.0250, 0.0030, 0.0110, 0.0030, rt=0.0035),
                   B(-0.0180, 0.0288, 0.0030, 0.0130, 0.0040, rt=0.0050),
                   B(0.0180, 0.0288, 0.0030, 0.0130, 0.0040, rt=0.0050),
                   B(0.0205, 0.0250, 0.0030, 0.0110, 0.0030, rt=0.0035)], mat='secondary', bevel=0.0006)
    vloft(b, 'neck', [dict(z=0.0090, w=0.0275, d=0.0335, r=0.0110), dict(z=0.0160, w=0.0295, d=0.0325, r=0.0128),
                      dict(z=0.0230, w=0.0305, d=0.0332, r=0.0135)], mat='secondary', interp=3, segs=7)
    vloft(b, 'grip', _grip_secs(0.0220, 0.0910, 0.0305, 0.0332, 0.0036), mat='secondary', interp=1, segs=7)
    # leg housing in the base
    HZ = 0.1010
    house = b.lathe('house', [(0.0895, 0.0176), (0.0925, 0.0196), (0.1070, 0.0196), (0.1095, 0.0182), (0.1095, 0.0)],
                    axis='Z', mat='metal', segs=48)
    for s in (-1, 1):
        cut(b, house, b.box('slot%d' % (s + 1), (0.0140, 0.0150, 0.0150), (s * 0.0170, 0, HZ + 0.0030), bevel=0))
    knurl_z(b, 'hk', 0.0928, 0.0968, 0.0204, 40)
    b.screw('plug', (0, 0, 0.1095), axis='Z', r=0.0060, height=0.0010, kind='slot', mat='bare')
    # release latch (front): fenced push button on a boss
    b.cyl('rel_boss', 0.0064, 0.0024, (0, 0.0198, HZ + 0.0030), axis='Y', mat='metal', segs=28, bevel=0.0005)
    b.cyl('rel', 0.0044, 0.0034, (0, 0.0222, HZ + 0.0030), axis='Y', mat='accent', segs=24, bevel=0.0009)
    for k, dx in enumerate((-1, 1)):
        b.box('rel_f%d' % k, (0.0016, 0.0046, 0.0120), (dx * 0.0076, 0.0200, HZ + 0.0030), mat='metal', bevel=0.0005)
    b.screw('rear_pin', (0, -0.0196, HZ + 0.0030), axis='-Y', r=0.0030, height=0.0010, kind='hex', mat='bare')
    # deployed legs: clevis lugs on the base, hinge pins, fluted upper legs, locking collars, extensions, swivel feet
    A = 38.0
    for s in (-1, 1):
        for k, dy in enumerate((-1, 1)):
            b.loft('lug%d%d' % (s + 1, k), [B(dy * 0.0092 - 0.0016, 0.0130, HZ - 0.0062, HZ + 0.0072, 0.0030, x=s * 0.0160),
                                            B(dy * 0.0092 + 0.0016, 0.0130, HZ - 0.0062, HZ + 0.0072, 0.0030, x=s * 0.0160)],
                   mat='metal', bevel=0.0005, interp=0)
            b.screw('lugs%d%d' % (s + 1, k), (s * 0.0165, dy * 0.0108, HZ), axis='Y' if dy > 0 else '-Y', r=0.0026,
                    height=0.0009, kind='hex', mat='bare')
        with Frame(b, (s * 0.0165, 0, HZ), (0, s * A, 0)):
            b.cyl('knuckle%d' % (s + 1), 0.0058, 0.0150, (0, 0, 0), axis='Y', mat='metal', segs=24, bevel=0.0005)
            b.cyl('kpin%d' % (s + 1), 0.0022, 0.0210, (0, 0, 0), axis='Y', mat='bare', segs=12, bevel=0.0002)
            leg = vloft(b, 'leg%d' % (s + 1), [dict(z=0.0010, w=0.0104, d=0.0142, r=0.0028),
                                               dict(z=0.0250, w=0.0098, d=0.0134, r=0.0028),
                                               dict(z=0.0500, w=0.0092, d=0.0126, r=0.0028)], mat='metal', interp=2)
            for k, dy in enumerate((-1, 1)):  # flutes front and back (I-beam section)
                cut(b, leg, b.stadium('lg%d%d' % (s + 1, k), 0.0330, 0.0044, 0.0044, (0, dy * 0.0066, 0.0275), long='Z', deep='Y'))
            b.loft('collar%d' % (s + 1), [B(0.0470, 0.0116, -0.0076, 0.0076, 0.0030), B(0.0490, 0.0128, -0.0082, 0.0082, 0.0034),
                                          B(0.0545, 0.0128, -0.0082, 0.0082, 0.0034), B(0.0565, 0.0112, -0.0074, 0.0074, 0.0030)],
                   rot=(90, 0, 0), mat='secondary', bevel=0.0, interp=1)
            b.cyl('lockbtn%d' % (s + 1), 0.0020, 0.0030, (s * 0.0064, 0, 0.0518), axis='X', mat='bare', segs=14, bevel=0.0004)
            pts = [(0.0540, 0.0040)]
            z = 0.0600
            while z < 0.0760:
                pts += [(z, 0.0040), (z + 0.0005, 0.0035), (z + 0.0017, 0.0035), (z + 0.0022, 0.0040)]
                z += 0.0052
            pts += [(0.0820, 0.0040)]
            b.lathe('ext%d' % (s + 1), pts, axis='Z', mat='bare', segs=20)
            b.cyl('ankle%d' % (s + 1), 0.0042, 0.0130, (0, 0, 0.0830), axis='Y', mat='metal', segs=20, bevel=0.0005)
            with Frame(b, (0, 0, 0.0830), (0, -s * A, 0)):  # level swivel foot
                for k, dy in enumerate((-1, 1)):
                    b.box('fyoke%d%d' % (s + 1, k), (0.0070, 0.0020, 0.0090), (0, dy * 0.0058, 0.0026), mat='metal', bevel=0.0005)
                b.loft('shoe%d' % (s + 1), [B(-0.0125, 0.0150, 0.0058, 0.0090, 0.0020), B(-0.0105, 0.0190, 0.0050, 0.0105, 0.0030),
                                            B(0.0105, 0.0190, 0.0050, 0.0105, 0.0030), B(0.0125, 0.0150, 0.0058, 0.0090, 0.0020)],
                       mat='rubber', bevel=0.0, interp=1)
                for k in range(4):
                    b.box('tread%d%d' % (s + 1, k), (0.0170, 0.0022, 0.0012), (0, -0.0078 + k * 0.0052, 0.0108), mat='rubber',
                          bevel=0.0004)
    # spreader spring between the legs
    sx = 0.0165 + 0.0200 * math.sin(math.radians(A))
    sz = HZ + 0.0200 * math.cos(math.radians(A))
    b.cyl('spring', 0.0016, 2 * sx, (0, 0, sz), axis='X', mat='bare', segs=12, bevel=0)
    for k in range(9):
        b.cyl('coil%d' % k, 0.0024, 0.0010, ((k - 4) * 0.0026, 0, sz), axis='X', mat='bare', segs=12, bevel=0)
