# Task: remodel the `attachments` group to tech-demo quality (v2)

The `attachments` parts in `blender/parts/attachments.py` work, plug together, and are wired into a running app, but they look like a
blockout: slab-sided bodies made of extruded outlines and boxes. Your job is to REMODEL THE GEOMETRY of every part in
this group so it reads as a believable, manufactured modern firearm component, using the new shaped-surface tools.

This group is the shared attachments: eight optics, six muzzle devices, two rails, ten accessories. Optics are looked at up close in first person, so they are the hero parts here: housings with real form, turrets with knurled caps and tick marks, proper mounts with cross-bolts. Scope and tube bodies must stay hollow with thin lens discs so the shooter can look through; `fx sight` stays at the optical centre.

## What must NOT change (other groups, saved builds and the app depend on it)

- Every part id, name, slot, `fits`, `mods`, `props`, `base` and description stays as it is.
- Every socket keeps its name, slot, tags, default AND its exact position and rotation. Mating faces stay where they are
  (receiver front face at y=0, rail top heights, stock / grip / magazine interfaces, handguard bore clearance).
- `fx` markers stay where they are (move one at most 3 mm, and only if the new geometry demands it).
- Special mesh nodes stay: `anim_bolt`, and the same number of `round_N` nodes per magazine.
- After every build run `python3 harness/check_compat.py attachments`. It must print `compat OK`.

## How to raise the quality

Read `harness/CONTRACT.md` (especially the last section) and the docstrings of `loft`, `profile(round=)`, `stadium`,
`screw`, `text` and `subd` in `blender/lib.py` first.

- **No slabs.** Main bodies come from `b.loft` (sections that change width, height and corner radius along the part) or
  `b.profile(..., round=)`. Tops round over, sides taper, forms flow into each other. A body should never be one flat-sided extrusion.
- **Layered construction.** Real parts are assemblies: split lines between upper and lower, raised bosses around pins,
  recessed panels, reinforcing ribs, stepped transitions, flared openings. Build depth with several overlapping forms and cuts.
- **Manufactured detail.** Rounded slots (`stadium`) instead of rectangular holes, real screws, knurling and serrations,
  grip texture, deep magazine ribs, sling points, controls with actual shape (paddles, fenced buttons, levers).
- **Markings.** A few short `b.text` labels where real guns have them: selector positions, a fictional model name and
  calibre, a serial number. Fictional names only, no real brands or logos. Text is triangle-heavy: 3-5 labels per receiver, none on small parts.
- **Edges.** Keep real bevels on edges (the app's wear shader keys off them); use larger rounds where a hand would touch.
- Look at the reference photos for form language and level of detail (do not copy any one design):
  `/private/tmp/claude-501/-Users-nikolai-Gun-maker-test/753ef931-dcf1-4c36-a8a7-a2f44ee6ff96/images/3.jpg`, `/private/tmp/claude-501/-Users-nikolai-Gun-maker-test/753ef931-dcf1-4c36-a8a7-a2f44ee6ff96/images/7.jpg`, `/private/tmp/claude-501/-Users-nikolai-Gun-maker-test/753ef931-dcf1-4c36-a8a7-a2f44ee6ff96/images/8.jpg`, `/private/tmp/claude-501/-Users-nikolai-Gun-maker-test/753ef931-dcf1-4c36-a8a7-a2f44ee6ff96/images/9.jpg`, `/private/tmp/claude-501/-Users-nikolai-Gun-maker-test/753ef931-dcf1-4c36-a8a7-a2f44ee6ff96/images/2.jpg`, `/private/tmp/claude-501/-Users-nikolai-Gun-maker-test/753ef931-dcf1-4c36-a8a7-a2f44ee6ff96/images/6.jpg`.
- Budget: typically 5-20k triangles per part, hard cap 40k.

## Rules

- Edit ONLY `blender/parts/attachments.py` (rewrite parts in place). Do not edit `blender/lib.py`, `blender/build.py`, other groups or `src/`.
  Helpers go at the top of your own file. The v1 file is backed up at `blender/parts_v1/attachments.py` for reference.
- Other agents are remodelling the other groups in parallel; their parts keep the same interfaces, so assemblies still work.
- Build: `bash blender/run.sh --group attachments` from the project root (the path contains a space; quote it). Fix every `!! ERROR`.
  Rebuild one part with `--only <id>`.
- Review loop (mandatory, at least three passes): open `blender/previews/<id>.png` and `<id>_q.png` with the Read tool, and
  assemblies via `bash blender/run.sh --assemble <receiver_id> [--set slot=part_id] --out attachments_<name>` (`asm_*.png`, `_q`, `_l`).
  Judge each part against the reference photos, not against v1. Fix slab sides, flat unbroken faces, floating or
  intersecting pieces, and anything that reads as "boxes stuck together".
- Spend your effort where the eye goes: receivers / frames first, then stocks, handguards, grips, then the rest.

## Report

Reply with: what changed per part in one line each, the output of `check_compat.py`, any deviation from the constraints,
and what still looks weakest.
