# Third-party assets

Everything here is CC0 1.0 (public domain dedication): free for commercial use, no attribution required, and the
files may ship inside the game. Downloaded 21 November 2026. Credit is given anyway as a courtesy.

## HDRIs — Poly Haven (https://polyhaven.com/license)

| File | Asset | Use |
|---|---|---|
| `public/hdri/studio_small_09_1k.hdr` | [studio_small_09](https://polyhaven.com/a/studio_small_09) | gunsmith and parts-view lighting |
| `public/hdri/kloofendal_43d_clear_puresky_2k.hdr` | [kloofendal_43d_clear_puresky](https://polyhaven.com/a/kloofendal_43d_clear_puresky) | range sky, lighting and reflections |

## Surfaces — ambientCG (https://docs.ambientcg.com/license/)

1K normal (OpenGL) and roughness maps, converted from the source JPGs to WebP by `node harness/compress-textures.mjs`, in `public/textures/`.

| Files | Asset | Used for |
|---|---|---|
| `Metal027_*` | [Metal027](https://ambientcg.com/a/Metal027) | coated receiver finish (`primary`) |
| `Metal009_*` | [Metal009](https://ambientcg.com/a/Metal009) | dark steel (`metal`) |
| `Metal050A_*` | [Metal050A](https://ambientcg.com/a/Metal050A) | bare steel and aluminium (`bare`) |
| `Plastic012A_*` | [Plastic012A](https://ambientcg.com/a/Plastic012A) | polymer (`secondary`, `furniture`) |
| `Rubber001_*` | [Rubber001](https://ambientcg.com/a/Rubber001) | rubber pads |
| `overlay_scratches.webp` | [Scratches004](https://ambientcg.com/a/Scratches004) (opacity) | fine scratches |
| `overlay_fingerprints.webp` | [Fingerprints002](https://ambientcg.com/a/Fingerprints002) (opacity) | fingerprints |
| `overlay_smear.webp` | [Smear003](https://ambientcg.com/a/Smear003) (roughness) | wiped smears |

## Wood — Poly Haven

| Files | Asset | Used for |
|---|---|---|
| `walnut_veneer_diff.webp`, `_nor_gl.webp`, `_rough.webp` | [walnut_veneer](https://polyhaven.com/a/walnut_veneer) | walnut furniture finish |

To add a surface: drop its normal and roughness maps in `public/textures/`, load it in `loadSurfaceTextures()` and
point a material role at it with `assignScan()` (both in `src/core/surface.ts` / `src/core/assets.ts`).
