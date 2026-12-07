# Gunsmith — modular weapon proof of concept

Build a weapon from swappable parts, then fire it on a range. Three.js + TypeScript + Vite; every part is generated
from a Blender Python script.

```bash
npm install
npm run dev        # http://localhost:5173
```

## Screens (hash routes)

| Route | What it is |
|---|---|
| `#/gunsmith` | Customiser. Click a part or a `+` socket marker to swap or remove it. Hovering an option previews the stat change. `X` exploded view, `Del` remove, `Enter` test fire. Finishes, saved builds. |
| `#/range` | First-person firing range using the current build. LMB fire, `Q` toggles aim (or hold Option / RMB), `R` reload, `V` fire mode, `L` laser, `F` light, `N` night, `I` inspect, `E` melee, `J` force a malfunction (then `R` clears it), `H` hide hands, `G` holster and go back. Animations are keyframed clips in `src/range/anim.ts`; gloves and arms are in `src/range/hands.ts`. |
| `#/hands` | Hands harness. Both rigged hands gripping reference bars, with an open/close slider. `?a=0.024&b=0.024` sets the grip size, `?trigger` straightens the index finger. |
| `#/parts` | 3D-model harness. Every part in isolation with its sockets and fx markers, manifest data, and contract checks. Arrow keys step through parts; `#/parts?<id>` deep-links. |

## How weapons are put together

- A **part** is a GLB with named empties: `socket_<name>` (where a child part attaches) and `fx_<name>`
  (muzzle, eject, sight, emit). Its origin is the point that snaps onto the parent's socket.
- `public/parts/manifest.json` describes each part: slot, compatibility tags, stat modifiers, sockets.
- A **build** is a tree `{ part, children: { socketName: build | null } }` rooted at a receiver (`src/core/manifest.ts`).
- A part fits a socket when the slots match and the part's `fits` tags overlap the socket's tags.
  Rails pass their mounting position on, so a foregrip only fits a rail on the bottom.
- Stats = receiver base × every part's modifiers, with penalties for empty sockets (`computeStats`).

The full rules are in [harness/CONTRACT.md](harness/CONTRACT.md).

## Platforms

Thirty-one platforms, 453 parts. Firearms: pistol, magnum pistol, machine pistol, revolver, PDW, SMG, carbine, rifle,
bullpup, battle rifle, lever-action, marksman, scout and sniper rifles, anti-materiel rifle, LMG, HMG, minigun, and five
shotguns (pump, trench, breacher, double-barrel, automatic). Launchers: revolving grenade launcher and rocket launcher.
Energy: laser rifle, plasma rifle, railgun. Also a flamethrower, a crossbow and modular blades, plus shared attachments. A platform is one group file in `blender/parts/`; its receiver's `base` block
declares how it behaves (`class`, `action`, `pellets`, `feed`, `cycleTime`), and the range reads that to drive pump and
bolt cycling, round-by-round loading, cylinder rotation, sound and recoil scale. See "New weapon classes (v3)" in
[harness/CONTRACT.md](harness/CONTRACT.md). To add another, write `harness/tasks/model-<group>.md` and run it.

## Look

- **Surface detail** (`src/core/surface.ts`): parts carry a wear mask in their vertex colours, baked by `blender/lib.py`.
  A triplanar shader adds grain, roughness variation, edge wear and scuffs with no UVs or texture files. The Wear
  slider in the gunsmith runs from factory new to battle worn.
- **Furniture finish**: stocks, grips and handguards take their own finish (polymer colours or walnut), separate from the
  metal finish, so builds can be two-tone. Square swatches in the gunsmith.
- **Smoothness**: `BEVEL_SCALE`, `BEVEL_SEGS` and `MIN_ROUND_SEGS` at the top of `blender/lib.py` set how round every edge
  and curved part is across the whole catalogue; rebuild parts after changing them.
- **Scanned surfaces**: tiling CC0 normal and roughness maps (ambientCG, Poly Haven) are projected onto every part with
  no UVs, plus scratch, fingerprint and smear overlays that grow with wear. Sources are listed in
  [THIRD_PARTY_ASSETS.md](THIRD_PARTY_ASSETS.md).
- **Lighting** (`src/core/environment.ts`): Poly Haven HDRIs light the gunsmith (studio) and the range (real sky, with the
  sun and shadows aligned to it). Generated environments remain as the fallback if an HDRI fails to load.
- **Post-processing** (`src/core/post.ts`): ambient occlusion, bloom, tone mapping, vignette and grain. `P` toggles it on the range.

## Layout

```
blender/lib.py          part-authoring API (box, cyl, tube, profile, lathe, cut, rail, socket, fx)
blender/build.py        builds GLBs + manifest, renders previews, assembles whole guns for review
blender/parts/*.py      one file per group: smg, rifle, pistol, attachments
public/parts/           generated GLBs, thumbnails, manifest
src/core/               manifest + build tree + stats, asset cache + materials, Weapon assembly, store
src/views/              gunsmith, range, parts harness
src/range/              range world + targets, procedural audio
harness/                AI task router: routes.json, run.mjs, tasks/*.md, CONTRACT.md
```

## Hands

`blender/hands.py` builds one organic gloved hand mesh, an armature (hand, wrist stub, three joints per finger and thumb)
and skin weights, and writes `public/hands/hand.glb`. `src/range/hands.ts` mirrors it for the left hand, poses the
fingers to the size of what is gripped, and bends the wrist toward the elbow.

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P blender/hands.py
```

## Rebuilding parts

```bash
npm run parts                                             # every group, light meshes + baked AO + Draco
bash blender/run.sh --group smg --bake                    # one group
bash blender/run.sh --group smg --bake --only smg_mag_32  # one part
bash blender/run.sh --group smg                           # modelling mode: full-detail mesh, preview renders, no bake
bash blender/run.sh --assemble rifle_receiver --set optic=opt_lpvo --out test   # preview render of a whole gun
```

`--bake` is what ships: each part is built as a light mesh (single chamfers, shaded smooth), its main body is UV-unwrapped
and a Cycles ambient-occlusion map is baked to `public/parts/maps/<id>_ao.webp`. `--bake-normals` also bakes a
tangent-space normal map from a high-detail build; on the current parts it adds little, so it is off by default.
Geometry is Draco-compressed (`--no-draco` to disable). Build groups one at a time: a single `--group all --bake` run
has been seen to stop early without an error.

Previews land in `blender/previews/`. Set `BLENDER=/path/to/Blender` if it is not in `/Applications`.

## AI model router

`harness/routes.json` maps kinds of work to a model (modelling → Opus, app code → Fable, UI → Sonnet, checks → Haiku).
Each task is a brief in `harness/tasks/`; its filename prefix picks the route.

```bash
node harness/run.mjs list                                   # tasks and the model each would use
node harness/run.mjs model-smg                              # run a brief on its routed model
node harness/run.mjs model-smg --model claude-sonnet-5-5    # same brief, different model
node harness/run.mjs model-smg model-rifle --parallel
```

It shells out to the `claude` CLI (`CLAUDE_BIN` overrides the path). To add a platform: write a brief
`harness/tasks/model-<group>.md`, run it, and the new receiver appears as a tab in the gunsmith.
