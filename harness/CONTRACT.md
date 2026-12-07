# Part contract

Single source of truth for how weapon parts are authored and how they plug together.
Read `blender/lib.py` (the API, ~350 lines) and `blender/parts/_example.py` before writing parts.

## Pipeline

- Parts are Python functions in `blender/parts/<group>.py`, registered with `@part(...)`.
- `bash blender/run.sh --group <group>` builds every part in that file to `public/parts/<id>.glb`,
  writes `public/parts/manifest.<group>.json`, merges `public/parts/manifest.json`, and renders
  `blender/previews/<id>.png` (side, muzzle to the right) and `<id>_q.png` (3/4 view).
- `bash blender/run.sh --group <group> --only <id>` rebuilds one part (repeat `--only` for several).
- `bash blender/run.sh --assemble <receiver_id> [--set <slot-or-socket>=<part_id|NONE>] --out <name>`
  assembles a whole gun from socket defaults and renders `blender/previews/asm_<name>.png`, `_q.png`, `_l.png`.
  Parts from other groups that do not exist yet are skipped with a message.

## Space and units

Metres, real-world scale. `+Y` = muzzle direction, `+Z` = up, `+X` = shooter's right.
The origin of every part is the point that lands on the parent's socket.

## Slots, origins and required markers

| slot | origin of the part | must provide |
|---|---|---|
| `receiver` | bore axis at the FRONT face of the receiver; body extends to -Y | sockets for every child slot, `fx eject` (ejection port, right side), `fx sight` (fallback aim point on top of the rail), mesh node `anim_bolt` (visible bolt/charging handle that slides back when firing) |
| `barrel` | bore axis at the breech (rear end); extends +Y | socket `muzzle` (slot `muzzle`, tags `["thread"]`) and `fx muzzle`, both at the tip |
| `handguard` | bore axis at its rear face; extends +Y; hollow, must clear the barrel | sockets `rail_bottom` (slot `rail`, tags `["mlok","bottom"]`, `rot=(0,180,0)`), `rail_left` (tags `["mlok","side"]`, `rot=(0,-90,0)`), `rail_right` (tags `["mlok","side"]`, `rot=(0,90,0)`), each ON the outer flat face, roughly mid-length. Optional `optic_front` (slot `optic`, tags `["pic"]`) if it has a top rail |
| `muzzle` | bore axis at its rear face; extends +Y | `fx muzzle` at the front tip |
| `stock` | centre of the interface on the receiver's rear face; extends -Y | — |
| `grip` | top-front corner where the grip meets the receiver underside; grip goes down and back | — |
| `magazine` | top centre (feed lips); body extends straight down -Z (the socket supplies any cant). Top 35 mm sits inside the magwell | mesh nodes `round_0`, `round_1`, ... (top first) for visible cartridges; `props.visibleRounds` |
| `optic` | bottom centre of the mount, resting on the rail's top surface, centred lengthwise | `fx sight` at the optical centre (middle of the window / rear lens; for irons the rear aperture) |
| `rail` | bottom centre, at its lengthwise middle; rail runs along Y, teeth facing +Z | socket `mount` (slot `accessory`, no tags) on the top surface (z = 0.0095) |
| `accessory` | centre of the clamp underside, resting on a rail's top surface. MODEL IT AS IF ON A TOP RAIL (body rising in +Z, pointing +Y); bottom/side rails rotate it | lasers and lights: `fx emit` at the front lens |
| `slide` (pistol) | defined by the pistol group | socket `optic` (slot `optic`, tags `["micro"]`) |

Animated / special mesh nodes are created by passing `node="anim_bolt"` or `node="round_3"` to a primitive.
A part with `props.reciprocates = true` moves as a whole when firing (pistol slide).

## Compatibility

A part fits a socket when `part.slot == socket.slot` and (`part.fits` is empty OR shares a tag with the socket).
Accessories mounted on a `rail` part also see the tags of the socket that rail sits in.

Tags in use: `smg`, `rifle`, `pistol` (platform-specific interfaces), `pic` (full-size top rail), `micro`
(pistol slide optic cut), `thread` (muzzle), `mlok`, `bottom`, `side`, `ar_grip`.

## Fixed interface dimensions

- Picatinny rail (`b.rail`): 21.2 mm wide, top surface 9.5 mm above its base.
- Receiver top rail: optic socket sits ON the rail top surface. Rail top is 30 mm (rifle) / 36 mm (SMG) above the bore axis.
- Optic sight line: 30-40 mm above the optic's origin (micro dot on a pistol slide: 10-14 mm).
- Muzzle devices: rear bore/collar must swallow a barrel tip up to 18 mm OD (rear collar OD >= 24 mm).
  Barrel tips: SMG 15 mm OD, rifle 18 mm OD, pistol threaded barrel 13.5 mm OD.
- Handguards: inner radius >= 16 mm; outer width 40-50 mm; handguard top rail must be level with the receiver rail.
- `ar_grip` interface: grip origin on the flat receiver underside just behind the trigger guard. The grip's top face
  spans y in [-0.045, 0] and is 30 mm wide; grip is ~95 mm tall, raked back 15-20 degrees. The receiver underside
  must be flat for y in [-0.05, +0.005] around the socket.

## Shared part ids (so groups can reference each other in socket `default=`)

- optics (group `attachments`): `opt_irons`, `opt_micro_dot` (fits `micro`,`pic`), `opt_reflex`, `opt_holo`,
  `opt_tube_dot`, `opt_prism_3x`, `opt_lpvo`, `opt_scope_8x` (all others fit `pic`)
- muzzle: `mz_flash_hider`, `mz_compensator`, `mz_brake`, `mz_supp_compact`, `mz_supp_long`, `mz_supp_box`
- rails: `rail_short` (~50 mm), `rail_long` (~100 mm)
- accessories: `acc_laser_red`, `acc_laser_green`, `acc_laser_box`, `acc_light`, `acc_light_compact`,
  `acc_foregrip_vertical`, `acc_foregrip_stubby`, `acc_foregrip_angled`, `acc_handstop`, `acc_bipod`
  (foregrips, handstop and bipod fit `["bottom"]`)
- grips (group `rifle`, fit `["ar_grip"]`): `grip_std`, `grip_ergo`, `grip_skeleton`
- receivers: `smg_receiver`, `rifle_receiver`, `pistol_frame` (all slot `receiver`)

## Stats

Receiver `base`: `damage`, `fireRate` (rpm), `recoil` (degrees of muzzle climb per shot), `spread` (hip-fire cone
half-angle, degrees), `adsTime` (s), `mobility` (1.0 = normal), `range` (m before damage falloff),
`velocity` (m/s), `loudness` (1.0), `modes` (`["auto","semi"]`), `caliber`.

Reference values: SMG 24 dmg / 900 rpm / recoil 0.8 / spread 1.6 / ads 0.20 / range 30 / 380 m/s.
Rifle 34 / 720 / 1.2 / 1.0 / 0.27 / 70 / 880. Pistol 28 / 420 semi only / 1.4 / 1.8 / 0.14 / 20 / 360.

Part `mods` are fractional changes on the same keys (`{"recoil": -0.12, "adsTime": 0.06}` = -12 % recoil, +6 % ADS time).
Keep them believable: every benefit should cost something.

`props` by slot: magazine `magSize`, `reloadTime` (s), `visibleRounds`; optic `zoom` (1 = none), `reticle`
(`dot`, `circle`, `chevron`, `cross`, `mildot`, `irons`), `eyeRelief` (m, eye distance behind `fx sight`);
muzzle `suppressed` (bool), `flash` (0-1 flash size multiplier); laser `laserColor` (`"#ff2020"`);
light `lumens`; bipod/foregrip nothing special.

## Materials

Use only the names in `lib.MATS`: `primary` (main finish, recoloured by the app's finish presets), `secondary`
(black polymer), `metal`, `bare`, `accent`, `brass`, `copper`, `rubber`, `lens`, `window`, `emit`.

## Quality bar (tactical realism)

- Believable modern firearm proportions with light sci-fi touches. Fictional names only: no real brands, logos or model names.
- Build silhouettes with `b.profile`, then layer detail: panel breaks, pins, screws, selector, mag release, bolt catch,
  trigger + guard, serrations (loops of thin boxes), vents/slots (`b.cut`), sling points, raised ribs.
- Every part must read clearly on its own AND line up when assembled (no gaps, no floating pieces, no z-fighting slabs).
- Budget: typically 2-10k triangles per part, hard cap 25k.
- Look at your renders (`Read` the PNGs). Iterate until the assembly looks like a product shot, not a blockout.

## Modelling tools added for the v2 remodel (see docstrings in `blender/lib.py`)

- `b.loft(name, sections, ...)`: body skinned through rounded-rectangle sections along Y. The main tool for shaped,
  non-slab forms (receivers that taper and round over, stocks, grips with palm swell, handguards, housings).
- `b.profile(..., round=0.006)`: side-silhouette extrusion with pillowed side faces instead of flat ones.
- `b.stadium(...)`: rounded-end slot, mostly a cutter (M-LOK slots, vents, lightening cuts).
- `b.screw(...)`: fastener head with a recessed hex / torx / slot drive.
- `b.text(name, "SAFE", size, loc, side='right')`: raised markings in the off-white `mark` material.
- `b.subd(obj, levels)`: Catmull-Clark subdivision of one primitive for soft, organic forms.
- Triangle budget for v2: typically 5-20k per part, hard cap 40k.
- Edge wear, grain and scuffs are added by the app's shader from a mask the library bakes automatically: bevelled
  edges and small raised details wear first, so real bevels and layered detail directly improve the final look.

## New weapon classes (v3): shotgun, sniper, anti-materiel, LMG, revolver

Everything above still applies. A new platform is one group file `blender/parts/<group>.py` with its own receiver and
platform-specific parts; shared attachments (optics on `pic`, rails on `mlok`, accessories, `ar_grip` grips) keep working
wherever you provide the matching socket.

### Receiver `base` extras (all optional; defaults give the existing self-loading behaviour)

| key | values | meaning |
|---|---|---|
| `class` | `pistol` `smg` `rifle` `shotgun` `sniper` `amr` `lmg` `revolver` | drives sound, recoil character, smoke and how the weapon is held |
| `action` | `auto` (default), `pump`, `bolt`, `revolver` | `pump` / `bolt`: the shooter cycles the action after every shot (takes `cycleTime` seconds) |
| `cycleTime` | seconds | duration of one pump or bolt cycle |
| `pellets` | int, default 1 | projectiles per shot; `damage` is PER PELLET; `spread` is the pellet cone |
| `feed` | `mag` (default), `tube`, `cylinder`, `belt` | `tube`: loaded one round at a time, the magazine's `reloadTime` is seconds PER ROUND |
| `adsSpread` | multiplier, default 0.1 | fraction of `spread` left when aiming (precision rifles: 0.01) |

Also set `props.platform` on the receiver to the tab label (`"SHOTGUN"`, `"SNIPER"`, `"AMR"`, `"LMG"`, `"REVOLVER"`) and
`props.boltTravel` (metres) where the default 0.04 is wrong.

Reference stats. Shotgun: 14 dmg x 8 pellets / pump, cycleTime 0.5 / recoil 3.2 / spread 3.2 / ads 0.25 / range 15 / 400 m/s.
Sniper: 95 dmg / bolt, cycleTime 1.0 / recoil 3.0 / spread 2.5, adsSpread 0.01 / ads 0.38 / range 300 / 850 m/s.
Anti-materiel: 180 dmg / bolt or semi (fireRate 90) / recoil 5.0 / spread 3.0, adsSpread 0.01 / ads 0.5 / mobility 0.7 / range 600 / 900 m/s.
LMG: 32 dmg / auto 750 rpm / recoil 1.1 / spread 2.2 / ads 0.4 / mobility 0.75 / range 80 / 880 m/s; belt of 100-200, reloadTime ~5 s.
Revolver: 55 dmg / revolver, fireRate 180 / recoil 3.2 / spread 1.6 / ads 0.16 / range 30 / 420 m/s; 6 rounds, reloadTime ~2.6 s.
`modes` is `["semi"]` for pump, bolt and revolver actions.

### Moving parts the app animates

- **Pump**: the forend is a `handguard`-slot part with `props.pumps = true` and `props.travel` (m, ~0.09). The app slides the
  WHOLE part back toward the shooter and forward again each cycle, so the barrel and magazine tube must be separate parts.
- **Bolt**: the receiver's `anim_bolt` node (bolt body + handle) slides back by `props.boltTravel` during the cycle.
- **Revolver cylinder**: the cylinder is the `magazine`-slot part, with `props.cylinder = true`. Its ORIGIN must lie on the
  cylinder's axis (the frame's `magazine` socket sits on that axis), axis along Y. The app turns it one chamber
  (360 / magSize degrees) per shot. Its cartridges are `round_0..N` nodes as usual.
- **Belt**: the LMG's `magazine`-slot parts are belt boxes / drums; show the exposed belt running up to the feed tray as `round_N` nodes.

### Hand markers (optional `fx` markers the app uses to place the rigged hands)

- `fx hand_r`: on a receiver (or stock) where the firing hand wraps when there is no separate `grip` part. An unrotated
  marker means a vertical grip; rotate about X to rake it. Place it at the centre of the grip, mid-height.
- `fx hand_l`: on a forend / handguard / receiver, on the BORE-SIDE centre line of where the support hand cups the weapon
  from below. Without it the app guesses from the handguard's bounding box.

### New slots

- `choke`: shotgun muzzle devices (shotgun barrels offer socket `choke`, slot `choke`). Universal rifle muzzle devices do not fit.
- `muzzle_heavy`: anti-materiel muzzle brakes (socket `muzzle`, slot `muzzle_heavy`).
- All other slots as before. A platform may omit slots that make no sense for it (a revolver has no handguard or stock).

### Quality

Model to the v2 standard from the start: lofted / pillowed bodies (no slabs), layered construction, rounded slots,
screws, a few text markings with fictional names, real bevels. 5-20k triangles per part typically, 40k hard cap.

## Additions after v3

- Material `wood`: oiled walnut that stays wood whatever furniture finish the player picks. Use it for stocks, forends and
  handguards on designs that are wooden by nature. (`secondary` on those slots still follows the furniture finish.)
- Slot `underbarrel`: a module slung under a shroud (launcher tube, canister, rail adaptor). Origin = top centre, against the shroud's underside.
- The shipped build is `--bake` (light mesh + baked AO + Draco). Model and review WITHOUT `--bake`; the main session bakes afterwards.
- Organic tools: `b.organic(name, elements, wrinkle=...)` fuses balls and capsules into one smooth skin (flesh, gums,
  muscle, bulging casings); `b.fang(name, base, tip, r, bend=...)` makes curved teeth, horns and claws.
- Materials `flesh` (wet glossy red), `bone` (ivory teeth and horns) and `lacquer` (glossy red painted metal that stays red
  in the app and chips to steel with wear).

### Imported parts (scanned / AI-generated models)

A whole textured gun (one GLB, e.g. from Tripo) can be split into normal contract parts instead of being modelled:

1. Put the GLB in `blender/imports/` with a recipe `blender/imports/<name>.py`: `SOURCE`, `TO_GUN` (source space to gun
   space, including scale) and `classify(piece)`, which names the part each loose piece of the mesh belongs to.
2. `blender -b --factory-startup -P blender/scan_prep.py -- <name> --preview` writes `<name>.parts.blend` and colour-coded
   previews (`blender/previews/scan_<name>_*.png`) to check the split. `node harness/scan-textures.mjs` writes the web textures.
3. A parts file places the pieces with `b.scan(name, '<name>', '<piece>', origin=..., node=...)` and adds sockets / fx as usual.

Such parts keep the model's own UVs and use material `scan`. They are not bevelled or baked; the manifest lists their
shared textures as `maps.color` and `maps.orm` (roughness / metalness ESTIMATED from the colour map). Finish, furniture and
wear settings do not affect them. Only pieces that are already separate in the source can become separate parts.

## New platforms (v4): more firearms, launchers, energy weapons, rotary, flame, bow, melee

Everything above still applies. Each platform is one new group file with ONE receiver and its own parts, using a tag equal
to the group name. Use the existing slot names wherever a part plays that role, so the shared attachments keep working.

### Receiver `base` extras added for v4 (all optional)

| key | values | meaning |
|---|---|---|
| `action` | adds `lever` | cycled by the shooter after every shot like `pump` / `bolt` (uses `cycleTime`) |
| `projectile` | `grenade`, `rocket`, `bolt`, `plasma`, `flame` | the shot is a visible projectile instead of an instant hit. `velocity` is its launch speed in m/s |
| `gravity` | multiplier, default 1 | how much the projectile drops (grenade 1, crossbow bolt 0.6, rocket 0.05, plasma 0, flame 0.1) |
| `blast` | metres, default 0 | explosion radius on impact; `damage` is the damage at the centre (grenade 5, rocket 7, plasma 1.2) |
| `beam` | CSS colour, e.g. `"#ff3030"` | instant-hit weapon that draws a beam of this colour instead of a tracer; no cases are ejected |
| `charge` | seconds | the trigger must be held this long before the shot releases (railgun 0.9) |
| `spinUp` | seconds | rotary gun: the barrels must spin up this long before it fires |
| `class` | adds `launcher`, `energy`, `minigun`, `flame`, `bow`, `melee` | `launcher` is carried on the shoulder; `melee` has no ammunition and swings on the trigger |

Reference stats. Grenade launcher: 150 dmg, blast 5, velocity 75, 6-shot cylinder (`action "revolver"`, `feed "cylinder"`), fireRate 140.
Rocket launcher: 320 dmg, blast 7, velocity 115, single shot, reloadTime ~3.6 s, mobility 0.7. Crossbow: 120 dmg, velocity 95,
loudness 0.1, single shot, reloadTime ~1.9 s. Laser rifle: 26 dmg, 520 rpm, recoil 0.15, spread 0.4, range 220, loudness 0.5.
Plasma rifle: 60 dmg, blast 1.2, 300 rpm, velocity 160. Railgun: 260 dmg, charge 0.9, recoil 4, range 800, 4 shots.
Minigun: 22 dmg, 2400 rpm, spinUp 0.7, recoil 0.5, spread 2.6, mobility 0.6, belt of 300-500. Flamethrower: 6 dmg per tick,
fireRate 900, velocity 28, range 20 (reach), tank of 150-300. Melee: damage 60-140, fireRate = swings per minute (70-110),
range = reach in metres (1.6-2.6).

### Moving parts the app animates (v4)

- **Lever**: the receiver has a mesh node `anim_lever` (the lever loop and its link) plus `props.leverPivot = [x, y, z]` (part
  space, metres: the hinge pin) and `props.leverAngle` (degrees, about 55). Each cycle the app swings that node down and
  forward about the X axis through the pivot and back. `anim_bolt` is still required and slides back as usual.
- **Rotary barrels**: every mesh node named `anim_spin` turns about the Y axis THROUGH ITS PART'S ORIGIN while the gun spins
  (so put it in a barrel-slot part, whose origin is on the bore, and centre the barrel cluster on x = 0, z = 0).
- **Projectile weapons** still need `fx muzzle` (where the projectile appears) and `fx eject` (unused but required).

### Magazines without cartridges

Energy cells, fuel tanks and belts hidden in a box set `props.visibleRounds = 0` and need no `round_N` nodes. A magazine
whose rounds ARE the visible ammunition (a loaded rocket, a crossbow bolt, grenades in a cylinder) uses `round_N` as usual.

### Melee (`class "melee"`, group `blade`)

The receiver is the grip / hilt: slot `receiver`, with `fx hand_r` (required), `fx sight` and `fx eject` (both unused but
required: put them on the grip), NO barrel or magazine socket, and sockets `blade` (slot `blade`), `guard` (slot `guard`),
`pommel` (slot `pommel`), each tagged `["blade"]`. The weapon points along +Y like a gun: the blade extends +Y from the
receiver's front face at y = 0, the grip extends -Y. Origins: blade = centre of its base (tang shoulder) at the receiver
front face; guard = centre, at the same face; pommel = centre of its front face on the grip's rear end.
