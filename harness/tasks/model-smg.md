# Task: model the SMG platform (group `smg`)

Model a compact 9 mm submachine gun family in the tactical-realism style: a modern PCC/SMG with a full-length top rail,
side-folding or collapsing stocks, and a straight or slightly canted stick magazine in front of the trigger guard
(magwell separate from the pistol grip). Think of the layout of contemporary 9 mm carbines, without copying any one of them.

Parts to deliver (ids are fixed where the contract lists them):

- `smg_receiver` (slot `receiver`): sockets `barrel` (tags `["smg"]`), `handguard` (`["smg"]`), `stock` (`["smg"]`),
  `grip` (slot `grip`, tags `["ar_grip"]`, default `grip_std`), `magazine` (`["smg"]`), `optic` (slot `optic`, tags `["pic"]`,
  default `opt_reflex`). Include trigger, trigger guard, selector, mag release, ejection port with `anim_bolt`, charging handle, top rail.
- barrels: `smg_barrel_short` (~115 mm), `smg_barrel_std` (~200 mm, default), `smg_barrel_long` (~260 mm)
- handguards: `smg_hg_short`, `smg_hg_mlok` (default, ~190 mm, slotted), `smg_hg_quad` (four picatinny rails moulded in; still provide the rail sockets on top of them)
- stocks: `smg_stock_fold` (side-folding skeleton, default), `smg_stock_pdw` (twin-rod collapsing), `smg_stock_fixed` (solid polymer), `smg_stock_cap` (end cap with sling loop, for a stockless build)
- magazines: `smg_mag_20`, `smg_mag_32` (default), `smg_mag_32_window` (translucent `window` body showing the cartridge stack), `smg_mag_drum_50`
  Each needs visible 9 mm cartridges (`brass` case, `copper` bullet) as `round_N` nodes: at least the top 2 rounds at the feed lips; the windowed mag shows 10+.

Default sockets on the handguard: leave rail sockets empty except `rail_bottom` default `rail_short` on `smg_hg_mlok`.
Default muzzle on barrels: `mz_flash_hider` on `smg_barrel_std`, none on the others.

## Rules

- Read `harness/CONTRACT.md`, `blender/lib.py` and `blender/parts/_example.py` first. The contract is binding:
  origins, socket names, slots, tags, shared ids and interface dimensions must match it exactly.
- Write ONLY `blender/parts/smg.py`. Do not edit `blender/lib.py`, `blender/build.py`, other groups, or anything in `src/`.
  If you need a helper, define it at the top of your own file. If the library has a bug you cannot work around, say so in your report.
- Other agents are building the other groups in parallel right now. Their parts may not exist yet; assemblies skip missing parts.
- Build with `bash blender/run.sh --group smg` (run from the project root; the path contains a space, so quote it).
  Fix every `!! ERROR`.
- Review loop (mandatory, at least two passes): open the preview PNGs in `blender/previews/` with the Read tool
  (`<id>.png`, `<id>_q.png`, and assemblies via `--assemble ... --out smg_<name>`), judge them critically against the
  quality bar in the contract, and fix proportions, gaps, floating geometry and missing detail.
- Real-world scale in metres. Fictional names only.

## Report

When done, reply with: the list of part ids with one line each, the receiver socket positions other groups depend on,
any deviation from the contract, and anything that still looks weak.
