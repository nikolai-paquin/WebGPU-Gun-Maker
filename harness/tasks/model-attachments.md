# Task: model the shared attachments (group `attachments`)

Model the cross-platform attachments in the tactical-realism style. Ids are fixed by the contract.

- optics (slot `optic`): `opt_irons` (flip-up front + rear sight as ONE part: rear at y=-0.05, front at y=+0.05, `fits ["pic"]`, reticle `irons`),
  `opt_micro_dot` (tiny open emitter sight for pistol slides, `fits ["micro","pic"]`, sight line ~12 mm above origin),
  `opt_reflex` (open-window reflex on a low mount), `opt_holo` (boxy holographic sight with hood, reticle `circle`),
  `opt_tube_dot` (30 mm tube red dot on a riser mount), `opt_prism_3x` (compact fixed 3x prism, reticle `chevron`, zoom 3),
  `opt_lpvo` (1-6x variable scope in a cantilever mount, zoom 4, reticle `cross`), `opt_scope_8x` (long-range scope with turrets and sunshade, zoom 8, reticle `mildot`).
  All except the micro dot `fits ["pic"]`. Scope/tube bodies MUST be hollow (`b.tube`) with thin `lens` discs so the shooter can look through; window frames open.
  `fx sight` at the optical centre; set `props.zoom`, `props.reticle`, `props.eyeRelief`.
- muzzle devices (slot `muzzle`, universal): `mz_flash_hider` (three-prong or birdcage), `mz_compensator`, `mz_brake` (multi-port),
  `mz_supp_compact` (~120 mm), `mz_supp_long` (~200 mm, with knurled collar), `mz_supp_box` (rectangular-section suppressor that hangs below the bore line, ~150 mm).
  Suppressors: `props.suppressed = true`, strong `loudness` reduction, `flash` near 0, with handling costs.
- rails (slot `rail`, fits `["mlok"]`): `rail_short` (~50 mm), `rail_long` (~100 mm)
- accessories (slot `accessory`): `acc_laser_red`, `acc_laser_green` (compact laser modules, `props.laserColor`), `acc_laser_box` (larger box unit with
  two apertures: laser + illuminator; `laserColor` green and `lumens` 200), `acc_light` (weapon light with large bezel, `lumens` 1000),
  `acc_light_compact` (pistol-style light that also fits long guns, `lumens` 500), `acc_foregrip_vertical`, `acc_foregrip_stubby`, `acc_foregrip_angled`,
  `acc_handstop`, `acc_bipod` (folded legs, deployed look optional). Foregrips, handstop and bipod `fits ["bottom"]`.
  Remember the accessory convention: model as if on a TOP rail, body rising in +Z; the app flips it for bottom rails.
  Lights and lasers need `fx emit` at the front aperture and a `lens`/`emit` face there.

There is no receiver in this group, so validate scale by reading sizes from the build log and by assembling onto other groups once they exist
(`bash blender/run.sh --assemble rifle_receiver --set optic=opt_lpvo --out attachments_lpvo`, etc.). Until then rely on the contract dimensions.

## Rules

- Read `harness/CONTRACT.md`, `blender/lib.py` and `blender/parts/_example.py` first. The contract is binding:
  origins, socket names, slots, tags, shared ids and interface dimensions must match it exactly.
- Write ONLY `blender/parts/attachments.py`. Do not edit `blender/lib.py`, `blender/build.py`, other groups, or anything in `src/`.
  If you need a helper, define it at the top of your own file. If the library has a bug you cannot work around, say so in your report.
- Other agents are building the other groups in parallel right now. Their parts may not exist yet; assemblies skip missing parts.
- Build with `bash blender/run.sh --group attachments` (run from the project root; the path contains a space, so quote it).
  Fix every `!! ERROR`.
- Review loop (mandatory, at least two passes): open the preview PNGs in `blender/previews/` with the Read tool
  (`<id>.png`, `<id>_q.png`, and assemblies via `--assemble ... --out attachments_<name>`), judge them critically against the
  quality bar in the contract, and fix proportions, gaps, floating geometry and missing detail.
- Real-world scale in metres. Fictional names only.

## Report

When done, reply with: the list of part ids with one line each, the receiver socket positions other groups depend on,
any deviation from the contract, and anything that still looks weak.
