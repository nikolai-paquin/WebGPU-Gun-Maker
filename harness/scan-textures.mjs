// Web textures for imported (scanned / AI-generated) guns.
//   node harness/scan-textures.mjs            every blender/imports/*_color.jpg written by blender/scan_prep.py
// These models come with ONE colour texture that has lighting painted into it and no surface data. This rebuilds it
// into a physically based set, public/parts/maps/<name>_{color,orm,normal}.webp:
//   colour   each pixel is sorted into wood, accent paint, or metal/polymer. Metal loses its colour cast and most of
//            its painted light and shade (the renderer supplies real ones), wood is pushed to an oiled walnut.
//   ORM      G = roughness, B = metalness (glTF layout). Grey = steel, near-black = painted/polymer, brown = wood.
//   normal   the painted panel lines, screws and grain turned into relief (green = +v of the glTF UVs, so the app
//            needs no tangents).
import sharp from 'sharp';
import { readdirSync, mkdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const src = join(root, 'blender', 'imports'), out = join(root, 'public', 'parts', 'maps');
mkdirSync(out, { recursive: true });
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => a + (b - a) * t;
const u8 = x => Math.max(0, Math.min(255, Math.round(x * 255)));

for (const f of readdirSync(src).filter(f => f.endsWith('_color.jpg'))) {
  const name = f.replace('_color.jpg', '');
  const { data, info } = await sharp(join(src, f)).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const W = info.width, H = info.height, n = W * H;
  const col = Buffer.alloc(n * 3), orm = Buffer.alloc(n * 3), height = Buffer.alloc(n);
  for (let i = 0; i < n; i++) {
    const r = data[i * 3] / 255, g = data[i * 3 + 1] / 255, b = data[i * 3 + 2] / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, sat = mx > 0.02 ? d / mx : 0, lum = 0.3 * r + 0.59 * g + 0.11 * b;
    let hue = 0;
    if (d > 1e-4) { hue = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; hue *= 60; if (hue < 0) hue += 360; }
    const warm = hue < 48 || hue > 345 ? 1 : 0;
    // bright saturated red / orange = accent paint and lens glow; duller warm tones = wood
    const accent = warm * smooth(0.55, 0.72, sat) * smooth(0.42, 0.6, mx);
    const wood = warm * smooth(0.2, 0.34, sat) * smooth(0.05, 0.12, lum) * (1 - accent);
    const other = 1 - Math.max(wood, accent);

    // metal / polymer: neutral gunmetal, painted highlights and shadows pulled towards a mid tone
    const lm = Math.min(0.46, 0.2 + (lum - 0.27) * (lum > 0.27 ? 0.42 : 0.6));
    const mr = lm * 1.02, mg = lm, mb = lm * 0.99;   // slightly warm: outdoors the sky already tints metal blue
    // wood: warmer, darker, more contrast
    const lw = Math.max(0, 0.17 + (lum - 0.2) * 1.3);
    const k = lum > 0.01 ? lw / lum : 0;
    const wr = Math.min(1, r * k * 0.92), wg = Math.min(1, g * k * 0.74), wb = Math.min(1, b * k * 0.58);
    col[i * 3] = u8(other * mr + wood * wr + accent * r);
    col[i * 3 + 1] = u8(other * mg + wood * wg + accent * g);
    col[i * 3 + 2] = u8(other * mb + wood * wb + accent * b);

    const metal = other * smooth(0.07, 0.17, lum) * 0.72;   // blued / parkerised steel, not bare: full metal just mirrors the sky            // near-black = painted or polymer
    const rMetal = mix(0.62, 0.54 - 0.17 * smooth(0.22, 0.6, lum), smooth(0.07, 0.17, lum));
    const rough = other * rMetal + wood * (0.5 - 0.12 * smooth(0.15, 0.4, lum)) + accent * 0.35;
    orm[i * 3] = 255; orm[i * 3 + 1] = u8(rough); orm[i * 3 + 2] = u8(metal);
    height[i] = u8(lum);
  }
  await sharp(col, { raw: { width: W, height: H, channels: 3 } }).webp({ quality: 88 }).toFile(join(out, name + '_color.webp'));
  await sharp(orm, { raw: { width: W, height: H, channels: 3 } }).resize(1024, 1024).webp({ quality: 86 }).toFile(join(out, name + '_orm.webp'));

  // relief: band-passed luminance (fine detail only, so painted shading across a part does not tilt it) -> slopes
  const N = 2048;
  const fine = await sharp(height, { raw: { width: W, height: H, channels: 1 } }).resize(N, N).blur(0.7).extractChannel(0).raw().toBuffer();
  const wide = await sharp(height, { raw: { width: W, height: H, channels: 1 } }).resize(N, N).blur(7).extractChannel(0).raw().toBuffer();
  const hp = new Float32Array(N * N);
  for (let i = 0; i < N * N; i++) hp[i] = Math.max(-0.12, Math.min(0.12, (fine[i] - wide[i]) / 255));   // clamp: island borders
  const nrm = Buffer.alloc(N * N * 3), K = 2.6;
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const xa = Math.max(0, x - 1), xb = Math.min(N - 1, x + 1), ya = Math.max(0, y - 1), yb = Math.min(N - 1, y + 1);
    const dx = (hp[y * N + xb] - hp[y * N + xa]) * K, dy = (hp[yb * N + x] - hp[ya * N + x]) * K;
    const l = Math.hypot(dx, dy, 1), i = (y * N + x) * 3;
    nrm[i] = u8(0.5 - 0.5 * dx / l); nrm[i + 1] = u8(0.5 - 0.5 * dy / l); nrm[i + 2] = u8(0.5 + 0.5 / l);
  }
  await sharp(nrm, { raw: { width: N, height: N, channels: 3 } }).webp({ quality: 90 }).toFile(join(out, name + '_normal.webp'));
  console.log('wrote', name + '_color.webp', name + '_orm.webp', name + '_normal.webp');
}
