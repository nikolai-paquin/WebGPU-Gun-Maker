"""Add-ons that ride on other attachments: piggyback sights for magnified optics and suppressor covers.

Conventions (see harness/CONTRACT.md):
  piggyback  origin = bottom centre of the base plate, resting on the flat pad on top of a magnified optic
             (pad >= 22 x 30 mm); points +Y. No `fx sight`: the host optic stays the aiming sight.
  cover      origin = the suppressor's own origin (bore axis, rear face). Sleeves wrap mz_supp_long
             (can radius 19.6 mm from y = 0.041 to the 0.200 front cap) with 1.5 mm clearance, bore left open.
"""
import math
import bmesh
from lib import _AXIS
from lib import part
from parts.attachments import S, B, cut, xsec, clamp, Frame, radial_box, shell, _radial_cut


# =============================================================================== piggyback sights
@part(id="pig_mini_reflex", name="Wasp Piggyback Dot", slot="piggyback",
      mods={"adsTime": 0.02, "mobility": -0.005, "spread": -0.04},
      desc="Tiny open reflex dot on a low plate that rides the scope for snap shots up close.")
def pig_mini_reflex(b):
    SL = 0.0165
    plate = b.loft('plate', [B(-0.0150, 0.0215, 0.0, 0.0030, 0.0008), B(-0.0140, 0.0236, 0.0, 0.0035, 0.0010, rb=0.0003),
                             B(0.0140, 0.0236, 0.0, 0.0035, 0.0010, rb=0.0003), B(0.0150, 0.0215, 0.0, 0.0030, 0.0008)],
                   mat='metal', bevel=0.0004, interp=1)
    for s in (-1, 1):  # finger scallops along the plate edges
        cut(b, plate, b.stadium('pl_sc%d' % (s + 1), 0.0120, 0.0020, 0.0012, (s * 0.0118, 0.0, 0.0022), long='Y', deep='X'))
    h = b.loft('housing', [B(-0.0128, 0.0196, 0.0030, 0.0104, 0.0022, rt=0.0040),
                           B(-0.0108, 0.0216, 0.0030, 0.0120, 0.0025, rt=0.0050),
                           B(-0.0020, 0.0216, 0.0030, 0.0128, 0.0025, rt=0.0050),
                           B(0.0052, 0.0220, 0.0030, 0.0222, 0.0025, rt=0.0062),
                           B(0.0108, 0.0222, 0.0030, 0.0262, 0.0025, rt=0.0070),
                           B(0.0128, 0.0206, 0.0030, 0.0254, 0.0025, rt=0.0064)], bevel=0.0006)
    cut(b, h, b.loft('win_c', [S(0.0002, 0.0168, 0.0150, 0.0036, SL), S(0.020, 0.0168, 0.0150, 0.0036, SL)], interp=0))
    for s in (-1, 1):  # recessed cheek panels
        cut(b, h, b.stadium('pocket%d' % (s + 1), 0.0100, 0.0034, 0.0012, (s * 0.0109, -0.0040, 0.0078), long='Y', deep='X'))
    cut(b, h, b.cyl('batt_c', 0.0044, 0.0024, (0, -0.0078, 0.0128), axis='Z', segs=32))
    b.screw('batt', (0, -0.0078, 0.0116), axis='Z', r=0.0040, height=0.0012, kind='slot', mat='bare')
    b.box('glass', (0.0168, 0.0008, 0.0150), (0, 0.0100, SL), rot=(6, 0, 0), mat='lens', bevel=0)
    b.loft('emitter', [B(-0.0030, 0.0078, 0.0085, 0.0118, 0.0012), B(-0.0006, 0.0072, 0.0085, 0.0112, 0.0012)],
           mat='secondary', bevel=0.0003, interp=0)
    b.cyl('led', 0.0007, 0.0006, (0, -0.0004, 0.0102), axis='Y', mat='emit', segs=12, bevel=0)
    for s in (-1, 1):  # mounting screws in the window floor
        b.screw('mscr%d' % (s + 1), (s * 0.0056, 0.0048, 0.0088), axis='Z', r=0.0016, height=0.0008, kind='torx', mat='bare')
        b.box('btn%d' % (s + 1), (0.0012, 0.0040, 0.0026), (s * 0.0111, -0.0098, 0.0068), mat='rubber', bevel=0.0004)
    for k, yy in enumerate((0.0070, 0.0098)):  # hood ribs
        b.box('rib%d' % k, (0.0110, 0.0014, 0.0010), (0, yy, 0.0224 + (yy - 0.0052) * 0.71), mat='primary', bevel=0.0004)
    b.screw('wind', (0.0108, 0.0030, 0.0062), axis='X', r=0.0013, height=0.0006, kind='slot', mat='bare')
    b.text('model', 'W-1', 0.0022, (-0.01085, 0.0040, 0.0064), side='left')


def _mini_bus(b, n, y, rear, face=1):
    """Compact fold-up sight on a rail whose top surface is z = 0 (built inside a Frame).
    face = -1 when the Frame is turned 180 degrees about Z, so shooter-facing details stay at the rear."""
    clamp(b, 0.012, y=y, top=0.0035, name=n + 'c')
    b.loft(n + '_body', [B(y - 0.0064, 0.0220, 0.0028, 0.0078, 0.0016, rt=0.0028),
                         B(y - 0.0046, 0.0256, 0.0028, 0.0098, 0.0018, rt=0.0034),
                         B(y + 0.0046, 0.0256, 0.0028, 0.0098, 0.0018, rt=0.0034),
                         B(y + 0.0064, 0.0220, 0.0028, 0.0078, 0.0016, rt=0.0028)], bevel=0.0005, interp=1)
    hz = 0.0108
    for s in (-1, 1):
        b.profile('%s_ear%d' % (n, s + 1), [(y - 0.0048, 0.0085), (y + 0.0048, 0.0085), (y + 0.0036, hz + 0.0030),
                                            (y - 0.0036, hz + 0.0030)], 0.0028, loc=(s * 0.0092, 0, 0), mat='primary',
                  round=0.0008, bevel=0.0004)
    b.cyl(n + '_hinge', 0.0018, 0.0224, (0, y, hz), axis='X', mat='bare', segs=14, bevel=0.0003)
    if rear:
        SL = 0.0225
        pts = [(0.0052, 0.0096), (0.0052, SL)]
        pts += [(0.0052 * math.cos(math.pi * k / 10), SL + 0.0052 * math.sin(math.pi * k / 10)) for k in range(1, 10)]
        pts += [(-0.0052, SL), (-0.0052, 0.0096)]
        leaf = xsec(b, n + '_leaf', pts, 0.0028, y=y, mat='metal', bevel=0.0004)
        cut(b, leaf, b.cyl(n + '_ap_c', 0.0017, 0.01, (0, y, SL), segs=20))
        cut(b, leaf, b.stadium(n + '_lh', 0.0050, 0.0030, 0.01, (0, y, 0.0150), long='Z', deep='Y'))
        b.tube(n + '_ap', 0.0034, 0.0017, 0.0040, (0, y, SL), mat='metal', segs=24, bevel=0)
        b.box(n + '_det', (0.0070, 0.0026, 0.0012), (0, y - face * 0.0056, 0.0098), mat='metal', bevel=0.0003)
    else:
        xsec(b, n + '_leaf', [(-0.0058, 0.0096), (0.0058, 0.0096), (0.0058, 0.0218), (0.0046, 0.0236), (0.0038, 0.0236),
                              (0.0030, 0.0168), (-0.0030, 0.0168), (-0.0038, 0.0236), (-0.0046, 0.0236),
                              (-0.0058, 0.0218)], 0.0036, y=y, mat='metal', bevel=0.0004)
        b.cyl(n + '_drum', 0.0024, 0.0016, (0, y, 0.0174), axis='Z', mat='bare', segs=16, bevel=0.0003)
        b.box(n + '_post', (0.0016, 0.0016, 0.0048), (0, y, 0.0204), mat='metal', bevel=0.0002)
        b.box(n + '_dot', (0.0009, 0.0003, 0.0009), (0, y - face * 0.00095, 0.0220), mat='accent', bevel=0)


@part(id="pig_offset_irons", name="Slant-45 Backup Irons", slot="piggyback",
      mods={"adsTime": 0.015, "mobility": -0.01, "spread": -0.03},
      desc="Folding aperture and post on a short rail stub canted 45 degrees: roll the rifle for a close shot.")
def pig_offset_irons(b):
    b.loft('plate', [B(-0.0150, 0.0215, 0.0, 0.0030, 0.0008), B(-0.0140, 0.0236, 0.0, 0.0035, 0.0010, rb=0.0003),
                     B(0.0140, 0.0236, 0.0, 0.0035, 0.0010, rb=0.0003), B(0.0150, 0.0215, 0.0, 0.0030, 0.0008)],
           mat='metal', bevel=0.0004, interp=1)
    # wedge riser: its upper-right face is canted 45 degrees and carries the rail stub
    wedge = xsec(b, 'wedge', [(-0.0112, 0.0028), (0.0112, 0.0028), (0.0112, 0.0058), (-0.0040, 0.0210),
                              (-0.0112, 0.0210)], 0.0270, y=0.0, mat='primary', bevel=0.0007)
    cut(b, wedge, b.stadium('w_lh', 0.0150, 0.0050, 0.0030, (-0.0112, 0.0, 0.0105), long='Y', deep='X'))
    cut(b, wedge, b.stadium('w_hole', 0.0070, 0.0046, 0.06, (-0.0030, 0.0, 0.0105), long='X', deep='Y'))
    for k, yy in enumerate((-0.0085, 0.0085)):
        b.screw('w_scr%d' % k, (-0.0078, yy, 0.0210), axis='Z', r=0.0019, height=0.0009, kind='torx', mat='bare')
    b.text('model', 'S45', 0.0024, (-0.01125, 0.0, 0.0172), side='left')
    with Frame(b, (0.0036, 0.0, 0.0134), (0, 45, 0)):
        b.rail('stub', 0.050, loc=(0, -0.025, -0.0004))
        # turned 180 degrees so the clamp nuts sit on the upper-left side, clear of the scope and the base plane
        with Frame(b, (0, 0, 0.0091), (0, 0, 180)):
            _mini_bus(b, 'rs', 0.0160, True, face=-1)
            _mini_bus(b, 'fs', -0.0160, False, face=-1)


# =============================================================================== suppressor covers
SUPP_R = 0.0196      # mz_supp_long can radius
COVER_RI = SUPP_R + 0.0015


def _sleeve(b, name, outer, r_in, mat, segs=48, quilt=None):
    """Hollow sleeve around the bore: shaped outer profile [(y, r), ...], plain bore of radius r_in.
    quilt(y, r, angle_deg) -> r lets the outer skin be pinched into seams."""
    bm = bmesh.new()
    prof = [(z, r, True) for z, r in outer] + [(outer[-1][0], r_in, False), (outer[0][0], r_in, False)]
    rings = []
    for z, r, skin in prof:
        ring = []
        for i in range(segs):
            rr = quilt(z, r, 360.0 * i / segs) if (quilt and skin) else r
            ring.append(bm.verts.new((rr * math.cos(2 * math.pi * i / segs), rr * math.sin(2 * math.pi * i / segs), z)))
        rings.append(ring)
    n = len(rings)
    for k in range(n):
        a, c = rings[k], rings[(k + 1) % n]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], c[j], c[i]))
    return b._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, None, pre=_AXIS['Y'])


@part(id="cov_heat_wrap", name="Kiln Heat Wrap", slot="cover", fits=["supp_long"],
      mods={"loudness": -0.03, "mobility": -0.01, "adsTime": 0.015},
      desc="Padded fabric wrap, strapped and laced over the long can to kill mirage and muffle the ring.")
def cov_heat_wrap(b):
    RI = COVER_RI
    Y0, Y1 = 0.0395, 0.1965
    straps = (0.0620, 0.0990, 0.1370, 0.1740)
    PW = 0.0058     # half width of the pinch under a strap
    BASE, PUFF = RI + 0.0023, 0.0024
    SEAM, NQ, QD = 60.0, 12, 0.0015   # lacing seam angle, quilt channels around, seam depth

    def rout(y):
        bounds = [Y0 + 0.0055] + [v for s in straps for v in (s - PW, s + PW)] + [Y1 - 0.0055]
        for i in range(0, len(bounds), 2):
            a, c = bounds[i], bounds[i + 1]
            if a <= y <= c:
                return BASE + PUFF * math.sin(math.pi * (y - a) / (c - a)) ** 0.6
        return BASE

    def quilt(y, r, a):
        """Longitudinal stitched seams: each puff between two straps becomes a ring of pillows."""
        if r <= BASE or y < Y0 + 0.0055 or y > Y1 - 0.0055:
            return r
        pitch = 360.0 / NQ
        u = abs(((a - SEAM) / pitch + 0.5) % 1.0 - 0.5) * 2.0      # 0 on a seam, 1 on a pillow crest
        return r - min(QD, (r - BASE) * 0.8) * (1.0 - u) ** 2.2

    pts = [(Y0, RI + 0.0016), (Y0 + 0.0010, RI + 0.0034), (Y0 + 0.0042, RI + 0.0034), (Y0 + 0.0055, BASE)]
    edges = [Y0 + 0.0055] + [v for s in straps for v in (s - PW, s + PW)] + [Y1 - 0.0055]
    for i in range(0, len(edges), 2):
        a, c = edges[i], edges[i + 1]
        n = 8
        for k in range(1, n):
            y = a + (c - a) * k / n
            pts.append((y, rout(y)))
        pts.append((c, BASE))
        if i + 2 < len(edges):
            pts.append((edges[i + 2], BASE))
    pts += [(Y1 - 0.0042, RI + 0.0034), (Y1 - 0.0010, RI + 0.0034), (Y1, RI + 0.0016)]
    _sleeve(b, 'wrap', pts, RI, 'rubber', segs=72, quilt=quilt)
    for k, e in enumerate((Y0 + 0.0026, Y1 - 0.0026)):  # bound hems
        b.tube('hem%d' % k, RI + 0.0038, RI + 0.0030, 0.0030, (0, e, 0), mat='primary', segs=48, bevel=0)
    # webbing straps with ladder buckles
    for k, sy in enumerate(straps):
        b.tube('strap%d' % k, BASE + 0.0011, BASE - 0.0004, 0.0086, (0, sy, 0), mat='primary', segs=48, bevel=0)
        for j, e in enumerate((-1, 1)):  # stitched edges
            b.tube('stitch%d%d' % (k, j), BASE + 0.0013, BASE + 0.0006, 0.0006, (0, sy + e * 0.0030, 0), mat='rubber',
                   segs=48, bevel=0)
        a0 = 18.0
        rb = BASE + 0.0019
        for j, da in enumerate((-13, 13)):
            radial_box(b, 'bk%d_s%d' % (k, j), (0.0014, 0.0116, 0.0020), rb, a0 + da, sy, mat='metal', bevel=0.0004)
        for j, dy in enumerate((-0.0051, 0.0, 0.0051)):
            radial_box(b, 'bk%d_c%d' % (k, j), (0.0120, 0.0014, 0.0018), rb + (0.0004 if j == 1 else 0.0), a0, sy + dy,
                       mat='metal', bevel=0.0004)
        radial_box(b, 'tail%d' % k, (0.0075, 0.0080, 0.0012), BASE + 0.0015, a0 - 30, sy, mat='primary', bevel=0.0003)
        radial_box(b, 'keep%d' % k, (0.0022, 0.0098, 0.0018), BASE + 0.0017, a0 - 31, sy, mat='metal', bevel=0.0004)
    # laced seam along the upper right
    with Frame(b, rot=(0, 90 - SEAM, 0)):
        ex = 0.0052
        rows = []
        for i in range(0, len(edges), 2):
            a, c = edges[i] + 0.0045, edges[i + 1] - 0.0045
            n = max(2, int(round((c - a) / 0.0085)) + 1)
            seg = [a + (c - a) * k / (n - 1) for k in range(n)]
            rows.append(seg)
        k = 0
        for seg in rows:
            for j, y in enumerate(seg):
                ze = math.sqrt(rout(y) ** 2 - ex ** 2)
                for s in (-1, 1):
                    b.tube('eye%d' % k, 0.0017, 0.0008, 0.0012, (s * ex, y, ze), axis='Z', mat='bare', segs=10,
                           bevel=0)
                    k += 1
                if j + 1 < len(seg):
                    y2 = seg[j + 1]
                    z2 = math.sqrt(rout(y2) ** 2 - ex ** 2)
                    zc = (ze + z2) / 2 + 0.0010
                    ln = math.hypot(2 * ex, y2 - y)
                    for s in (-1, 1):
                        th = math.degrees(math.atan2(-s * 2 * ex, y2 - y))
                        b.cyl('cord%d' % k, 0.00065, ln, (0, (y + y2) / 2, zc + (0.0004 if s > 0 else 0.0)), axis='Y',
                              rot=(0, 0, th), mat='accent', segs=6, bevel=0)
                        k += 1
                else:   # tie-off across the last pair of eyelets
                    b.cyl('tie%d' % k, 0.00065, 2 * ex, (0, y, ze + 0.0008), axis='X', mat='accent', segs=6, bevel=0)
                    k += 1
        yl = rows[-1][-1]
        b.cyl('lock', 0.0020, 0.0052, (0, yl + 0.0050, rout(yl) + 0.0014), axis='Y', mat='metal', segs=14, bevel=0.0005)
        b.cyl('lock_btn', 0.0012, 0.0016, (0, yl + 0.0050, rout(yl) + 0.0034), axis='Z', mat='bare', segs=12, bevel=0.0003)
    # label patch on the right side
    yp = (straps[1] + straps[2]) / 2
    rp = rout(yp)
    radial_box(b, 'patch', (0.0105, 0.0200, 0.0018), rp - 0.0005, -15, yp, mat='primary', bevel=0.0004)
    with Frame(b, rot=(0, 15, 0)):
        b.text('label', 'KILN 200', 0.0026, (rp + 0.00042, yp, 0.0), side='right')


@part(id="cov_mirage_cage", name="Lattice Mirage Cage", slot="cover", fits=["supp_long"],
      mods={"spread": -0.02, "mobility": -0.015, "adsTime": 0.02},
      desc="Vented steel heat shield that stands off the long can so heat shimmer stays out of the sight line.")
def cov_mirage_cage(b):
    RI = COVER_RI
    RO, RB = RI + 0.0017, RI + 0.0036
    Y0, Y1 = 0.0400, 0.1970
    cage = shell(b, 'cage', [(Y0, RB - 0.0008, RI), (Y0 + 0.0010, RB, RI), (0.0590, RB, RI), (0.0606, RO, RI),
                             (0.1850, RO, RI), (0.1866, RB, RI), (Y1 - 0.0010, RB, RI), (Y1, RB - 0.0008, RI)],
                 mat='primary', segs=48, bevel=0.0003)
    rows = (0.0768, 0.1066, 0.1364, 0.1662)
    for i, yy in enumerate(rows):  # staggered rounded vents; each cut goes through both walls
        for j in range(4):
            _radial_cut(b, cage, b.stadium('v%d_%d' % (i, j), 0.0250, 0.0074, 0.06, (0, yy, 0), long='Y', deep='Z', segs=7),
                        45.0 * j + (22.5 if i % 2 else 0.0))
    for k, yy in enumerate((0.0918, 0.1216, 0.1514)):  # hoop ribs on the webs between vent rows
        b.tube('hoop%d' % k, RO + 0.0007, RO - 0.0002, 0.0022, (0, yy, 0), mat='primary', segs=48, bevel=0)
    for k, (yy, ln) in enumerate(((0.0497, 0.0100), (0.1918, 0.0064))):  # clamp lugs under each band
        lug = b.loft('lug%d' % k, [B(yy - ln / 2, 0.0110, -RB - 0.0062, -RB + 0.0012, 0.0016),
                                   B(yy + ln / 2, 0.0110, -RB - 0.0062, -RB + 0.0012, 0.0016)], mat='primary',
                     bevel=0.0005, interp=0)
        cut(b, lug, b.box('lug_gap%d' % k, (0.0011, ln + 0.004, 0.0100), (0, yy, -RB - 0.0040), bevel=0))
        b.screw('lug_scr%d' % k, (0.0055, yy, -RB - 0.0028), axis='X', r=0.0022, height=0.0014, kind='torx', mat='bare')
        b.cyl('lug_nut%d' % k, 0.0026, 0.0014, (-0.0062, yy, -RB - 0.0028), axis='X', mat='metal', segs=6, bevel=0.0003)
    for k, (yy, angs) in enumerate(((0.0445, (30, 150)), (0.1918, (30, 90, 150)))):  # stand-off set screws
        for a in angs:
            with Frame(b, rot=(0, 90 - a, 0)):
                b.screw('set%d_%d' % (k, a), (0, yy, RB - 0.0001), axis='Z', r=0.0018, height=0.0008, kind='hex', mat='bare')
    for k in range(3):  # index grooves on the rear band
        b.tube('grv%d' % k, RB + 0.0002, RB - 0.0003, 0.0007, (0, 0.0560 + k * 0.0014, 0), mat='metal', segs=48, bevel=0)
    b.text('model', 'LMC-200', 0.0026, (RB + 0.00002, 0.0480, 0.0), side='right')
    b.text('warn', 'HOT', 0.0022, (-(RB + 0.00002), 0.0492, 0.0), side='left')
