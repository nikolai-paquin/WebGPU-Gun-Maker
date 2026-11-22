#!/usr/bin/env node
// Converts the JPG surface textures in public/textures to WebP (smaller downloads, same look).
//   node harness/compress-textures.mjs
import sharp from 'sharp';
import { readdirSync, statSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = join(dirname(dirname(fileURLToPath(import.meta.url))), 'public', 'textures');
let before = 0, after = 0;
for (const f of readdirSync(dir).filter(f => f.endsWith('.jpg'))) {
  const src = join(dir, f), out = src.replace(/\.jpg$/, '.webp');
  // normal maps need gentler compression than roughness / overlay maps
  const quality = /normal|nor_gl/.test(f) ? 90 : 82;
  await sharp(src).webp({ quality, effort: 5 }).toFile(out);
  before += statSync(src).size; after += statSync(out).size;
  console.log(f.padEnd(30), (statSync(src).size / 1024).toFixed(0).padStart(5), 'KB ->', (statSync(out).size / 1024).toFixed(0).padStart(5), 'KB');
}
console.log('total', (before / 1048576).toFixed(1), 'MB ->', (after / 1048576).toFixed(1), 'MB');
