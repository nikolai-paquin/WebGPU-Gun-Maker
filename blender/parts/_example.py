"""Reference example (not built: files starting with _ are skipped). Copy the patterns."""
from lib import part

@part(id="ex_receiver", name="Example Receiver", slot="receiver",
      base=dict(damage=30, fireRate=750, recoil=1.0, spread=1.0, adsTime=0.22, mobility=1.0, range=40,
                velocity=400, loudness=1.0, modes=["auto", "semi"], caliber="9mm"),
      desc="Demonstrates profile bodies, cuts, rails, sockets and fx markers.")
def ex_receiver(b):
    # origin = bore axis at the FRONT face of the receiver. Receiver extends back along -Y.
    body = b.profile("body", [(0, 0.022), (-0.20, 0.022), (-0.20, -0.03), (-0.13, -0.03), (-0.12, -0.05),
                              (-0.06, -0.05), (-0.05, -0.02), (0, -0.02)], width=0.036, bevel=0.002)
    b.cut(body, b.box("port", (0.02, 0.045, 0.014), (0.012, -0.08, 0.008)))           # ejection port, right side
    b.box("bolt", (0.022, 0.05, 0.012), (0.002, -0.085, 0.008), mat="bare", bevel=0.001, node="anim_bolt")
    b.rail("top_rail", 0.20, (0, -0.20, 0.022))
    for i in range(3):                                                                 # detail: pins
        b.cyl("pin%d" % i, 0.003, 0.038, (0, -0.04 - i * 0.05, -0.008), axis="X", mat="bare")
    b.socket("barrel", (0, 0, 0), slot="barrel", tags=["smg"], default="ex_barrel")
    b.socket("optic", (0, -0.12, 0.0315), slot="optic", tags=["pic"])
    b.socket("magazine", (0, -0.09, -0.05), slot="magazine", tags=["smg"], rot=(-8, 0, 0))
    b.fx("eject", (0.02, -0.08, 0.008))
    b.fx("sight", (0, -0.12, 0.045))

@part(id="ex_barrel", name="Example Barrel", slot="barrel", fits=["smg"], mods=dict(range=0.1, mobility=-0.03))
def ex_barrel(b):
    b.lathe("barrel", [(0, 0.011), (0.03, 0.011), (0.032, 0.008), (0.19, 0.008), (0.19, 0.0075), (0.20, 0.0075)])
    b.cut(b.objs[-1], b.cyl("bore", 0.0045, 0.03, (0, 0.19, 0)))
    b.socket("muzzle", (0, 0.20, 0), slot="muzzle", tags=["thread"])
    b.fx("muzzle", (0, 0.20, 0))
