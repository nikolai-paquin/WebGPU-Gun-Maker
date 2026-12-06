"""Offset sights (group `offsets`): small 1x sights for the 45-degree pad beside a magnified optic.

Conventions (see harness/CONTRACT.md):
  offset     origin = bottom centre of the base, resting on the host's canted pad (pad >= 18 x 28 mm). MODELLED UPRIGHT
             (body rising +Z, looking along +Y); the host's `offset` socket supplies the 45-degree roll to the right.
             `fx sight` (unrotated) at the optical centre, 22-30 mm above the origin: the shooter rolls the weapon
             to look through it.
"""
import math
from lib import part
from parts.attachments import S, B, cut, xsec, turret, lens


def _plate(b, L=0.0280, w=0.0196, top=0.0036):
    """Low base plate that sits on the pad, with four corner screws."""
    b.loft('plate', [B(-L / 2, w - 0.0022, 0.0, top - 0.0006, 0.0008), B(-L / 2 + 0.0010, w, 0.0, top, 0.0010, rb=0.0003),
                     B(L / 2 - 0.0010, w, 0.0, top, 0.0010, rb=0.0003), B(L / 2, w - 0.0022, 0.0, top - 0.0006, 0.0008)],
           mat='metal', bevel=0.0004, interp=1)
    for s in (-1, 1):
        for j in (-1, 1):
            b.screw('pl_s%d%d' % (s + 1, j + 1), (s * 0.0074, j * (L / 2 - 0.0034), top - 0.0001), axis='Z', r=0.0015,
                    height=0.0008, kind='torx', mat='bare')


# =============================================================================== enclosed micro dot
@part(id="off_micro_dot", name="Sidecar Micro Dot", slot="offset",
      mods={"adsTime": 0.02, "mobility": -0.008},
      props={"zoom": 1, "reticle": "dot", "eyeRelief": 0.18},
      desc="Sealed micro red dot on a low plate for the 45-degree pad: roll the rifle and the dot is already there.")
def off_micro_dot(b):
    SL = 0.0250
    HW = 0.0106
    _plate(b)
    neck = b.loft('neck', [B(-0.0112, 0.0110, 0.0030, 0.0160, 0.0015), B(-0.0096, 0.0134, 0.0030, 0.0160, 0.0018),
                           B(0.0096, 0.0134, 0.0030, 0.0160, 0.0018), B(0.0112, 0.0110, 0.0030, 0.0160, 0.0015)],
                  mat='metal', bevel=0.0005, interp=1)
    cut(b, neck, b.stadium('neck_lh', 0.0110, 0.0036, 0.03, (0, 0, 0.0090), long='Y', deep='X'))
    h = b.loft('housing', [S(-0.0168, 0.0192, 0.0192, 0.0056, SL), S(-0.0152, 0.0212, 0.0212, 0.0062, SL),
                           S(0.0152, 0.0212, 0.0212, 0.0062, SL), S(0.0168, 0.0192, 0.0192, 0.0056, SL)],
               bevel=0.0006, interp=2)
    cut(b, h, b.cyl('bore', 0.0080, 0.05, (0, 0, SL), segs=40))
    cut(b, h, b.stadium('lpanel', 0.0180, 0.0090, 0.0012, (-HW, 0.0, SL), long='Y', deep='X'))
    for k, yy in enumerate((-0.0167, 0.0167)):  # bezel lips
        b.tube('lip%d' % k, 0.0091, 0.0079, 0.0014, (0, yy, SL), mat='metal', segs=40, bevel=0.0003)
    lens(b, 'lens_r', 0.0081, -0.0140, SL)
    lens(b, 'lens_f', 0.0081, 0.0140, SL)
    b.cyl('led', 0.0007, 0.0006, (0, -0.0100, SL - 0.0074), axis='Y', mat='emit', segs=12, bevel=0)
    turret(b, 'elev', (0, -0.0030, SL + HW - 0.0002), r=0.0040, h=0.0034, n=16, boss=False, ticks=0, cap='slot')
    turret(b, 'wind', (HW - 0.0002, -0.0058, SL), rot=(0, 90, 0), r=0.0036, h=0.0030, n=14, boss=False, ticks=0,
           cap='slot')
    turret(b, 'batt', (HW - 0.0002, 0.0072, SL - 0.0010), rot=(0, 90, 0), r=0.0056, h=0.0040, n=22, boss=False, ticks=0,
           cap='slot')
    for k, yy in enumerate((-0.0042, 0.0042)):  # brightness pads in the left panel
        b.box('btn%d' % k, (0.0012, 0.0056, 0.0050), (-HW + 0.0004, yy, SL), mat='rubber', bevel=0.0005)
    for k, yy in enumerate((0.0060, 0.0088, 0.0116)):  # top grip ribs
        b.box('rib%d' % k, (0.0090, 0.0013, 0.0009), (0, yy, SL + HW + 0.0002), mat='primary', bevel=0.0003)
    b.text('model', 'SC-1', 0.0018, (-0.0067, 0.0, 0.0090 + 0.0046), side='left')
    b.fx("sight", (0, -0.0140, SL))


# =============================================================================== open mini reflex
@part(id="off_reflex", name="Sidecar Open Reflex", slot="offset",
      mods={"adsTime": 0.015, "mobility": -0.006},
      props={"zoom": 1, "reticle": "circle", "eyeRelief": 0.18},
      desc="Open-window mini reflex on a slotted riser for the 45-degree pad; wide circle-dot view for close work.")
def off_reflex(b):
    SL = 0.0245
    FL = SL - 0.0080      # window floor = top of the rear deck
    _plate(b)
    riser = b.loft('riser', [B(-0.0124, 0.0126, 0.0030, 0.0100, 0.0015), B(-0.0108, 0.0150, 0.0030, 0.0100, 0.0018),
                             B(0.0108, 0.0150, 0.0030, 0.0100, 0.0018), B(0.0124, 0.0126, 0.0030, 0.0100, 0.0015)],
                   mat='metal', bevel=0.0005, interp=1)
    cut(b, riser, b.stadium('riser_lh', 0.0120, 0.0030, 0.03, (0, 0, 0.0066), long='Y', deep='X'))
    h = b.loft('housing', [B(-0.0140, 0.0190, 0.0092, FL - 0.0022, 0.0022, rt=0.0036),
                           B(-0.0120, 0.0212, 0.0092, FL, 0.0025, rt=0.0045),
                           B(-0.0020, 0.0212, 0.0092, FL + 0.0006, 0.0025, rt=0.0045),
                           B(0.0052, 0.0216, 0.0092, 0.0296, 0.0025, rt=0.0062),
                           B(0.0112, 0.0218, 0.0092, 0.0346, 0.0025, rt=0.0070),
                           B(0.0134, 0.0202, 0.0092, 0.0338, 0.0025, rt=0.0064)], bevel=0.0006)
    cut(b, h, b.loft('win_c', [S(0.0002, 0.0168, 0.0160, 0.0036, SL), S(0.020, 0.0168, 0.0160, 0.0036, SL)], interp=0))
    for s in (-1, 1):  # recessed cheek panels
        cut(b, h, b.stadium('pocket%d' % (s + 1), 0.0100, 0.0032, 0.0012, (s * 0.0106, -0.0050, 0.0128), long='Y',
                            deep='X'))
    cut(b, h, b.cyl('batt_c', 0.0046, 0.0024, (0, -0.0078, FL), axis='Z', segs=32))
    b.screw('batt', (0, -0.0078, FL - 0.0012), axis='Z', r=0.0042, height=0.0012, kind='slot', mat='bare')
    b.box('glass', (0.0168, 0.0008, 0.0160), (0, 0.0100, SL), rot=(6, 0, 0), mat='lens', bevel=0)
    b.loft('emitter', [B(-0.0018, 0.0078, FL - 0.0004, FL + 0.0034, 0.0012), B(0.0004, 0.0072, FL - 0.0004, FL + 0.0028, 0.0012)],
           mat='secondary', bevel=0.0003, interp=0)
    b.cyl('led', 0.0007, 0.0006, (0, 0.0006, FL + 0.0016), axis='Y', mat='emit', segs=12, bevel=0)
    for s in (-1, 1):
        b.screw('mscr%d' % (s + 1), (s * 0.0056, 0.0050, FL - 0.0002), axis='Z', r=0.0016, height=0.0008, kind='torx',
                mat='bare')
        b.box('btn%d' % (s + 1), (0.0012, 0.0042, 0.0028), (s * 0.0107, -0.0102, 0.0128), mat='rubber', bevel=0.0004)
        # gussets bracing the hood back to the deck
        b.profile('gus%d' % (s + 1), [(-0.0040, FL - 0.0004), (0.0050, FL - 0.0004), (0.0050, FL + 0.0080)], 0.0022,
                  loc=(s * 0.0095, 0, 0), round=0.0007, bevel=0.0003)
    b.screw('wind', (0.0106, 0.0030, 0.0128), axis='X', r=0.0014, height=0.0006, kind='slot', mat='bare')
    b.text('model', 'SC-2', 0.0018, (-0.00755, 0.0, 0.0066 + 0.0026), side='left')
    b.fx("sight", (0, 0.0100, SL))


# =============================================================================== fixed offset irons
@part(id="off_irons", name="Sidecar Fixed Irons", slot="offset",
      mods={"adsTime": 0.01, "mobility": -0.004},
      props={"zoom": 1, "reticle": "irons", "eyeRelief": 0.2},
      desc="Fixed rear aperture and winged front post on one short bridge for the 45-degree pad; nothing to switch on.")
def off_irons(b):
    SL = 0.0240
    W = 0.0196
    yr, yf = -0.0180, 0.0180
    base = b.loft('base', [B(-0.0250, W - 0.0026, 0.0, 0.0040, 0.0008), B(-0.0238, W, 0.0, 0.0054, 0.0012, rb=0.0003),
                           B(-0.0108, W, 0.0, 0.0054, 0.0012, rb=0.0003), B(-0.0070, W, 0.0, 0.0040, 0.0012, rb=0.0003),
                           B(0.0070, W, 0.0, 0.0040, 0.0012, rb=0.0003), B(0.0108, W, 0.0, 0.0054, 0.0012, rb=0.0003),
                           B(0.0238, W, 0.0, 0.0054, 0.0012, rb=0.0003), B(0.0250, W - 0.0026, 0.0, 0.0040, 0.0008)],
                  mat='metal', bevel=0.0004, interp=1)
    for s in (-1, 1):
        cut(b, base, b.stadium('b_grv%d' % (s + 1), 0.0110, 0.0016, 0.0010, (s * W / 2, 0.0, 0.0021), long='Y', deep='X'))
    for k, yy in enumerate((-0.0038, 0.0038)):
        b.screw('b_scr%d' % k, (0, yy, 0.0040), axis='Z', r=0.0021, height=0.0009, kind='torx', mat='bare')
    # ---------------- rear aperture
    b.loft('r_body', [B(yr - 0.0056, 0.0150, 0.0050, 0.0098, 0.0014, rt=0.0024),
                      B(yr - 0.0040, 0.0176, 0.0050, 0.0116, 0.0016, rt=0.0030),
                      B(yr + 0.0040, 0.0176, 0.0050, 0.0116, 0.0016, rt=0.0030),
                      B(yr + 0.0056, 0.0150, 0.0050, 0.0098, 0.0014, rt=0.0024)], bevel=0.0005, interp=1)
    for s in (-1, 1):  # protective wings
        wing = b.profile('r_wing%d' % (s + 1), [(yr - 0.0046, 0.0100), (yr + 0.0046, 0.0100), (yr + 0.0034, 0.0282),
                                                (yr + 0.0008, 0.0312), (yr - 0.0026, 0.0312), (yr - 0.0046, 0.0284)],
                         0.0026, loc=(s * 0.0080, 0, 0), round=0.0008, bevel=0.0004)
        cut(b, wing, b.stadium('r_wl%d' % (s + 1), 0.0080, 0.0028, 0.01, (s * 0.0080, yr - 0.0004, 0.0224), long='Z',
                              deep='X'))
    pts = [(0.0048, 0.0108), (0.0048, SL)]
    pts += [(0.0048 * math.cos(math.pi * k / 10), SL + 0.0048 * math.sin(math.pi * k / 10)) for k in range(1, 10)]
    pts += [(-0.0048, SL), (-0.0048, 0.0108)]
    leaf = xsec(b, 'r_leaf', pts, 0.0028, y=yr, mat='metal', bevel=0.0004)
    cut(b, leaf, b.cyl('r_ap_c', 0.0016, 0.01, (0, yr, SL), segs=20))
    b.tube('r_ap', 0.0033, 0.0016, 0.0040, (0, yr, SL), mat='metal', segs=24, bevel=0)
    b.cyl('r_wscrew', 0.0013, 0.0190, (0, yr, 0.0150), axis='X', mat='bare', segs=12, bevel=0)
    turret(b, 'r_wind', (0.0093, yr, 0.0150), rot=(0, 90, 0), r=0.0034, h=0.0030, n=14, boss=False, ticks=0, cap='slot')
    # ---------------- front post
    b.loft('f_body', [B(yf - 0.0056, 0.0150, 0.0050, 0.0098, 0.0014, rt=0.0024),
                      B(yf - 0.0040, 0.0176, 0.0050, 0.0116, 0.0016, rt=0.0030),
                      B(yf + 0.0040, 0.0176, 0.0050, 0.0116, 0.0016, rt=0.0030),
                      B(yf + 0.0056, 0.0150, 0.0050, 0.0098, 0.0014, rt=0.0024)], bevel=0.0005, interp=1)
    for s in (-1, 1):  # ears, swept forward
        b.profile('f_ear%d' % (s + 1), [(yf - 0.0040, 0.0100), (yf + 0.0046, 0.0100), (yf + 0.0042, 0.0268),
                                        (yf + 0.0020, 0.0296), (yf - 0.0014, 0.0292), (yf - 0.0040, 0.0252)],
                  0.0024, loc=(s * 0.0066, 0, 0), mat='metal', round=0.0008, bevel=0.0004)
    b.cyl('f_drum', 0.0028, 0.0020, (0, yf, 0.0124), axis='Z', mat='bare', segs=16, bevel=0.0003)
    b.cyl('f_cone', 0.0015, 0.0056, (0, yf, 0.0162), axis='Z', mat='metal', segs=10, r2=0.0009, bevel=0)
    b.box('f_post', (0.0015, 0.0015, 0.0054), (0, yf, 0.0215), mat='metal', bevel=0.0002)
    b.box('f_dot', (0.0008, 0.0003, 0.0008), (0, yf - 0.0009, 0.0232), mat='accent', bevel=0)
    b.text('model', 'SC-3', 0.0018, (0.00883, yr, 0.0084), side='right')
    b.fx("sight", (0, yr, SL))
