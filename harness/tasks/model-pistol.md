# Task: model the pistol platform (group `pistol`)

Model a modern striker-fired polymer-frame 9 mm duty pistol in the tactical-realism style, with an accessory rail under the
dust cover, optic-cut slide, and room for long/threaded barrels and extended magazines. Do not copy any one real pistol.

Parts to deliver:

- `pistol_frame` (slot `receiver`): polymer frame with textured grip (the grip is part of the frame), trigger + guard,
  slide stop, mag release, takedown lever, under-barrel picatinny section. Sockets: `slide` (slot `slide`, tags `["pistol"]`),
  `barrel` (slot `barrel`, tags `["pistol"]`; the barrel is a child of the FRAME so it stays put while the slide cycles),
  `magazine` (tags `["pistol"]`, canted to match the grip angle), `accessory` (slot `accessory`, tags `["bottom","pistol_rail"]`,
  `rot=(0,180,0)`, on the underside of the dust-cover rail, default `acc_light_compact`).
  Also `fx eject` and `fx sight` (top of the slide between the iron sights).
  Receiver origin per the contract: bore axis at the front face of the frame/slide. `base.modes` = `["semi"]`.
- slides (slot `slide`, fits `["pistol"]`, `props.reciprocates = true`, `props.travel = 0.035`): `pistol_slide_std` (default,
  front and rear serrations, iron sights, ejection port, optic cut), `pistol_slide_ported` (lightening windows that show the barrel),
  `pistol_slide_long` (longslide, +30 mm). Each has socket `optic` (slot `optic`, tags `["micro"]`, default `opt_micro_dot` on the std slide,
  none on the others) on top just in front of the rear sight, and its own `fx sight` on the iron-sight line.
- barrels (slot `barrel`, fits `["pistol"]`): `pistol_barrel_std` (default, flush with the slide, no muzzle socket needed but still `fx muzzle`),
  `pistol_barrel_threaded` (protrudes ~15 mm with thread protector look; socket `muzzle`), `pistol_barrel_comp` (long, ported, socket `muzzle`)
- magazines (fits `["pistol"]`): `pistol_mag_15` (flush, default), `pistol_mag_21` (extended with sleeve), `pistol_mag_33` (long stick), 
  `pistol_mag_drum_50`. Witness holes and at least the top round visible as `round_N` nodes.
- a second frame variant `pistol_frame_tac` is optional if time allows (flared magwell, extended controls); same sockets.

The slide must fully enclose the standard barrel and line up with the frame rails; check assemblies with the slide in battery.
Also render an assembly with `--set barrel=pistol_barrel_threaded --set muzzle=mz_supp_compact` once the attachments group exists.

## Rules

- Read `harness/CONTRACT.md`, `blender/lib.py` and `blender/parts/_example.py` first. The contract is binding:
  origins, socket names, slots, tags, shared ids and interface dimensions must match it exactly.
- Write ONLY `blender/parts/pistol.py`. Do not edit `blender/lib.py`, `blender/build.py`, other groups, or anything in `src/`.
  If you need a helper, define it at the top of your own file. If the library has a bug you cannot work around, say so in your report.
- Other agents are building the other groups in parallel right now. Their parts may not exist yet; assemblies skip missing parts.
- Build with `bash blender/run.sh --group pistol` (run from the project root; the path contains a space, so quote it).
  Fix every `!! ERROR`.
- Review loop (mandatory, at least two passes): open the preview PNGs in `blender/previews/` with the Read tool
  (`<id>.png`, `<id>_q.png`, and assemblies via `--assemble ... --out pistol_<name>`), judge them critically against the
  quality bar in the contract, and fix proportions, gaps, floating geometry and missing detail.
- Real-world scale in metres. Fictional names only.

## Report

When done, reply with: the list of part ids with one line each, the receiver socket positions other groups depend on,
any deviation from the contract, and anything that still looks weak.
