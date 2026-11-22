# Task: model the rifle platform and the shared grips (group `rifle`)

Model a modern 5.56-class modular carbine in the tactical-realism style: flat-top upper with full rail, separate lower with
magwell in front of the trigger guard, buffer-tube style stock interface, free-float handguard. Contemporary modular-carbine
layout, without copying any one real rifle.

Parts to deliver:

- `rifle_receiver` (slot `receiver`): sockets `barrel` (tags `["rifle"]`), `handguard` (`["rifle"]`), `stock` (`["rifle"]`),
  `grip` (slot `grip`, tags `["ar_grip"]`, default `grip_std`), `magazine` (`["rifle"]`), `optic` (slot `optic`, tags `["pic"]`,
  default `opt_holo`). Include trigger + guard, selector, mag release, bolt catch, forward assist or brass deflector,
  ejection port with dust cover and `anim_bolt`, charging handle, takedown pins, top rail.
- barrels: `rifle_barrel_105` (~267 mm), `rifle_barrel_145` (~368 mm, default, with gas block), `rifle_barrel_18_heavy` (~457 mm, fluted heavy profile)
- handguards: `rifle_hg_9` (~230 mm), `rifle_hg_13` (~330 mm, default, slim slotted free-float with top rail), `rifle_hg_15_quad` (~380 mm, quad rail)
- stocks: `rifle_stock_collapsible` (default, on a buffer tube), `rifle_stock_precision` (fixed, adjustable cheek riser), `rifle_stock_pdw` (minimal twin-rod), `rifle_stock_tube` (bare buffer tube with end cap, stockless build)
- magazines: `rifle_mag_20`, `rifle_mag_30` (default, ribbed polymer, curved), `rifle_mag_30_window` (`window` strip showing rounds), `rifle_mag_drum_60`
  Visible 5.56 cartridges (`brass` case with shoulder, `copper` bullet) as `round_N` nodes: at least the top 2; windowed mag 8+.
- grips shared with the SMG (slot `grip`, fits `["ar_grip"]`): `grip_std`, `grip_ergo` (palm swell, finger grooves, `rubber` inserts), `grip_skeleton` (lightened/skeletonised). Follow the `ar_grip` interface in the contract exactly.

Default sockets on the default handguard: `rail_bottom` default `rail_long` (which itself defaults to nothing), sides empty.
Default muzzle on `rifle_barrel_145`: `mz_brake`.

## Rules

- Read `harness/CONTRACT.md`, `blender/lib.py` and `blender/parts/_example.py` first. The contract is binding:
  origins, socket names, slots, tags, shared ids and interface dimensions must match it exactly.
- Write ONLY `blender/parts/rifle.py`. Do not edit `blender/lib.py`, `blender/build.py`, other groups, or anything in `src/`.
  If you need a helper, define it at the top of your own file. If the library has a bug you cannot work around, say so in your report.
- Other agents are building the other groups in parallel right now. Their parts may not exist yet; assemblies skip missing parts.
- Build with `bash blender/run.sh --group rifle` (run from the project root; the path contains a space, so quote it).
  Fix every `!! ERROR`.
- Review loop (mandatory, at least two passes): open the preview PNGs in `blender/previews/` with the Read tool
  (`<id>.png`, `<id>_q.png`, and assemblies via `--assemble ... --out rifle_<name>`), judge them critically against the
  quality bar in the contract, and fix proportions, gaps, floating geometry and missing detail.
- Real-world scale in metres. Fictional names only.

## Report

When done, reply with: the list of part ids with one line each, the receiver socket positions other groups depend on,
any deviation from the contract, and anything that still looks weak.
