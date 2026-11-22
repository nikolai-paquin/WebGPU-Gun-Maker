"""Huntsman platform (group `hunt`): a bolt-action sniper rifle IMPORTED from an AI-generated model (Tripo), not built
from primitives. blender/scan_prep.py sorts the model's loose pieces into parts using the recipe blender/imports/sniper.py;
each part below places one of those pieces with `b.scan()` and adds the sockets and markers the app needs.

Gun space after the recipe (origin = bore axis at the front face of the action):
    receiver   y [-0.273, 0.003], top rail z = +0.0334, y [-0.162, 0.003]
    barrel     y [0, 0.598], shroud r 25 mm        handguard  y [-0.022, 0.265], underside z = -0.069
    stock      y [-0.551, -0.237]                  magazine   y [-0.147, -0.031], z [-0.111, -0.031]
    scope      mount centre y = -0.080 on the rail, tube axis 31.6 mm above the rail, eyepiece ends y = -0.232
"""
from lib import part

SRC = 'sniper'
RAIL_Z = 0.0334
STOCK_O = (0, -0.240, 0)
MAG_O = (0, -0.089, -0.030)
OPT_O = (0, -0.080, RAIL_Z)
SIDE_O = (-0.022, -0.080, -0.007)
BIPOD_O = (0, 0.120, -0.062)


@part(id="hunt_receiver", name="Huntsman Action", slot="receiver",
      base=dict(damage=105, fireRate=50, recoil=3.3, spread=2.4, adsTime=0.40, mobility=0.86, range=340,
                velocity=880, loudness=1.4, modes=["semi"], caliber="8.6x70",
                **{"class": "sniper"}, action="bolt", cycleTime=1.1, pellets=1, feed="mag", adsSpread=0.01),
      props=dict(platform="HUNTSMAN", boltTravel=0.070),
      desc="Bolt action with a short top rail and a side accessory mount. Imported from an AI-generated model.")
def hunt_receiver(b):
    b.scan('action', SRC, 'receiver')
    b.scan('bolt_knob', SRC, 'bolt', node='anim_bolt')
    b.socket('barrel', (0, 0, 0), slot='barrel', tags=['hunt'], default='hunt_barrel')
    b.socket('handguard', (0, 0, 0), slot='handguard', tags=['hunt'], default='hunt_handguard')
    b.socket('stock', STOCK_O, slot='stock', tags=['hunt'], default='hunt_stock')
    b.socket('magazine', MAG_O, slot='magazine', tags=['hunt'], default='hunt_mag')
    b.socket('optic', OPT_O, slot='optic', tags=['pic'], default='hunt_scope')
    b.socket('side', SIDE_O, slot='accessory', tags=['hunt_side'], default='hunt_sidecar', label='Side mount')
    b.fx('eject', (0.024, -0.085, 0.012))
    b.fx('sight', OPT_O)
    b.fx('hand_r', (0, -0.275, -0.050), rot=(-50, 0, 0))


@part(id="hunt_barrel", name="Shrouded Heavy Barrel", slot="barrel", fits=["hunt"],
      desc="Heavy barrel in a full-length shroud with a built-in muzzle brake.")
def hunt_barrel(b):
    b.scan('barrel', SRC, 'barrel')
    b.socket('muzzle', (0, 0.598, 0), slot='muzzle', tags=['thread'])
    b.fx('muzzle', (0, 0.598, 0))


@part(id="hunt_handguard", name="Walnut Forend", slot="handguard", fits=["hunt"],
      desc="Slab-sided forend with wood panels and a bipod mount underneath.")
def hunt_handguard(b):
    b.scan('forend', SRC, 'handguard')
    b.socket('bipod', BIPOD_O, slot='accessory', tags=['hunt_bipod'], default='hunt_bipod', label='Bipod')
    b.fx('hand_l', (0, 0.070, -0.069))


@part(id="hunt_stock", name="Walnut Sporter Stock", slot="stock", fits=["hunt"],
      desc="One-piece wood stock with a cheek rest, cartridge pouch and adjustable butt pad.")
def hunt_stock(b):
    b.scan('stock', SRC, 'stock', origin=STOCK_O)


@part(id="hunt_mag", name="5-Round Box Magazine", slot="magazine", fits=["hunt"],
      props={"magSize": 5, "reloadTime": 2.6},
      desc="Detachable steel box magazine.")
def hunt_mag(b):
    b.scan('mag', SRC, 'magazine', origin=MAG_O)


@part(id="hunt_scope", name="Huntsman 10x Scope", slot="optic", fits=["pic"],
      mods={"adsTime": 0.30, "mobility": -0.08, "spread": 0.05},
      props={"zoom": 10, "reticle": "mildot", "eyeRelief": 0.09},
      desc="Long scope on a one-piece mount with a boxed objective housing. Fits any top rail.")
def hunt_scope(b):
    b.scan('scope', SRC, 'scope', origin=OPT_O)
    b.fx('sight', (0, -0.150, 0.0316))


@part(id="hunt_bipod", name="Underslung Bipod", slot="accessory", fits=["hunt_bipod"],
      mods={"recoil": -0.08, "spread": -0.05, "mobility": -0.08, "adsTime": 0.06},
      desc="Bipod folded forward under the barrel. Steadier, heavy to swing.")
def hunt_bipod(b):
    b.scan('bipod', SRC, 'bipod', origin=BIPOD_O)


@part(id="hunt_sidecar", name="Side Rangefinder", slot="accessory", fits=["hunt_side"],
      mods={"spread": -0.04, "adsTime": 0.04, "mobility": -0.02},
      desc="Offset rangefinder tube on the left of the action.")
def hunt_sidecar(b):
    b.scan('sidecar', SRC, 'sidecar', origin=SIDE_O)
