# Common brief for a v4 platform agent

You are adding a NEW WEAPON PLATFORM to a modular sci-fi FPS weapon maker in `/Users/nikolai/Gun maker test` (the path has a
space; quote it). Parts are Python functions built by headless Blender into GLBs that snap together by named sockets in a
running app, where the player assembles the gun and fires it on a range.

READ FIRST: `harness/CONTRACT.md` in full (slots, origins, sockets, fx markers, stats, materials, quality bar; the LAST
section "New platforms (v4)" defines the keys your platform may use), the docstrings in `blender/lib.py`, and
`blender/parts/pdw.py` (the most recently added platform: your structure, helper and quality reference). Skim the existing
group closest to yours as well (named in your task).

DELIVER: one new group file `blender/parts/<group>.py`. All part ids start with `<group>_`; platform-specific parts use
`fits=["<group>"]` and the receiver's sockets for them are tagged `["<group>"]`.
- ONE receiver (slot `receiver`, `props.platform` as given, a `base` block with the stats given, `fx eject`, `fx sight`,
  an `anim_bolt` node, hand markers `fx hand_r` if the grip is part of the receiver and `fx hand_l` where the support hand
  goes) with a socket for each slot listed, each socket's `default` set so the default build looks complete.
- The parts listed, each a clearly different option, with believable `mods` (every benefit costs something), the slot's
  required props and markers, a one-sentence `desc`, and fictional maker / model names (no real brands).
- Where the list says the receiver takes shared parts (optics on `pic`, `ar_grip` grips, `thread` muzzle devices, `mlok`
  rails), provide the standard socket for them exactly as the contract describes, with a sensible existing default id.
- v2 quality: lofted / pillowed bodies (no slabs), layered construction, screws, 3-5 `b.text` markings on the receiver, real
  bevels. Receiver under 40k triangles in the non-bake build (aim for 25-35k), other parts 5-20k.

RULES
- Write ONLY `blender/parts/<group>.py`. Do not edit lib.py, build.py, other group files, `src/`, package.json or the
  contract. Do not commit.
- Build: `bash blender/run.sh --group <group>` from the project root. NEVER pass `--bake`; never build another group. Fix
  every `!! ERROR`. Rebuild single parts with `--only <id>`.
- Up to eight other agents are building other new groups at the same time: ignore unrelated files changing, and expect
  Blender to be slow.
- Review loop (mandatory, three passes on the receiver, two on the rest): Read `blender/previews/<id>.png` and
  `<id>_q.png` for every part, then assemblies: `bash blender/run.sh --assemble <group>_receiver --out <group>_default`
  (renders `blender/previews/asm_<group>_default.png`, `_q`, `_l`) and at least two alternate builds with
  `--set <slot-or-socket>=<part_id>` that between them use every part you made. Each pass, name the three biggest problems
  (proportion, gaps, floating or intersecting pieces, slab sides, unreadable silhouette) and fix them. The assembled gun
  must read at a glance as what it is.

REPORT (short): every id with its slot and triangle count; the receiver's base stats, sockets (name, slot, tags, default,
position) and fx markers; any `!! ERROR` left; what still looks weakest. Mark clearly what you verified by looking at
renders versus what you did not.
