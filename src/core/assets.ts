import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { ALL, BASE } from './manifest';
import type { PartDef } from './types';
import { makeStudioEnvironment } from './environment';
import { adoptWearAttribute, applyDetail, assignScan, CAMO, cloneDetailed, FURNITURE_WOOD, WEAR } from './surface';

// ----------------------------------------------------------------------------- materials (shared, by role name)

export const FINISHES: { id: string; name: string; color: number; metal: number; rough: number }[] = [
  { id: 'black', name: 'Black', color: 0x1b1c1f, metal: 0.35, rough: 0.5 },
  { id: 'grey', name: 'Tungsten', color: 0x4a4d52, metal: 0.55, rough: 0.42 },
  { id: 'fde', name: 'Desert', color: 0x8a6f4c, metal: 0.15, rough: 0.62 },
  { id: 'od', name: 'Olive', color: 0x3d4630, metal: 0.15, rough: 0.62 },
  { id: 'white', name: 'Arctic', color: 0xc9cbcc, metal: 0.1, rough: 0.5 },
  { id: 'steel', name: 'Bare steel', color: 0x8f9296, metal: 1.0, rough: 0.3 },
];

const std = (o: THREE.MeshStandardMaterialParameters) => new THREE.MeshStandardMaterial(o);

export const MATERIALS: Record<string, THREE.MeshStandardMaterial> = {
  primary: std({ color: 0x1b1c1f, metalness: 0.35, roughness: 0.5 }),
  secondary: std({ color: 0x101113, metalness: 0.0, roughness: 0.72 }),
  metal: std({ color: 0x1d1e21, metalness: 0.9, roughness: 0.42 }),
  bare: std({ color: 0x9a9da3, metalness: 1.0, roughness: 0.28 }),
  accent: std({ color: 0xe2481a, metalness: 0.0, roughness: 0.5 }),
  brass: std({ color: 0xc79a3a, metalness: 1.0, roughness: 0.3 }),
  copper: std({ color: 0xb76a3c, metalness: 1.0, roughness: 0.35 }),
  rubber: std({ color: 0x0a0a0b, metalness: 0.0, roughness: 0.95 }),
  lens: std({ color: 0x7fb8cc, metalness: 0.2, roughness: 0.05, transparent: true, opacity: 0.2, depthWrite: false, envMapIntensity: 2.5 }),
  window: std({ color: 0x4a3d30, metalness: 0.0, roughness: 0.25, transparent: true, opacity: 0.42, depthWrite: false }),
  emit: std({ color: 0x111111, emissive: 0xff3322, emissiveIntensity: 1.6, roughness: 0.3 }),
  mark: std({ color: 0xc9c9c2, metalness: 0.0, roughness: 0.62 }),
  wood: std({ color: 0x5a3018, metalness: 0.0, roughness: 0.5 }),
  flesh: std({ color: 0x7a0c10, metalness: 0.0, roughness: 0.2 }),       // wet creature flesh
  bone: std({ color: 0xd9ccb0, metalness: 0.0, roughness: 0.4 }),        // teeth, horns
  lacquer: std({ color: 0xa30f14, metalness: 0.35, roughness: 0.28 }),   // glossy red painted metal
};
for (const [k, m] of Object.entries(MATERIALS)) m.name = k;

// surface detail per material type: grain size/height, and what shows through when the finish wears
applyDetail(MATERIALS.primary, { grain: 85, bump: 0.000028, wearable: 1, wearColor: 0xb4b6bb, wearMetal: 1, wearRough: 0.3, variation: 1, streak: 0.12, scan: 'primary', scanK: [0.55, 0.7], grime: 1 , camo: true});      // anodised / cerakote over aluminium
applyDetail(MATERIALS.secondary, { grain: 42, bump: 0.00004, wearable: 0.5, wearColor: 0x202123, wearMetal: 0, wearRough: 0.3, variation: 1.2, scan: 'polymer', scanK: [0.8, 0.7], grime: 0.8 }); // moulded polymer, scuffs shiny
applyDetail(MATERIALS.metal, { grain: 110, bump: 0.000022, wearable: 0.9, wearColor: 0x8e9095, wearMetal: 1, wearRough: 0.26, variation: 1.3, streak: 0.2, scan: 'steel', scanK: [0.5, 0.65], grime: 1 });   // phosphated steel
applyDetail(MATERIALS.bare, { grain: 140, bump: 0.000012, wearable: 0, wearColor: 0x9a9da3, wearMetal: 1, wearRough: 0.3, variation: 1.6, streak: 0.4, scan: 'bare', scanK: [0.45, 0.6], grime: 0.9 });
applyDetail(MATERIALS.rubber, { grain: 35, bump: 0.00005, wearable: 0.3, wearColor: 0x1c1c1e, wearMetal: 0, wearRough: 0.6, variation: 1, scan: 'rubber', scanK: [1.0, 0.6], grime: 0.3 });
applyDetail(MATERIALS.brass, { grain: 150, bump: 0.000008, wearable: 0, wearColor: 0xc79a3a, wearMetal: 1, wearRough: 0.3, variation: 1.4 });
applyDetail(MATERIALS.accent, { grain: 85, bump: 0.00002, wearable: 0.8, wearColor: 0xb4b6bb, wearMetal: 1, wearRough: 0.3, variation: 0.8 });

applyDetail(MATERIALS.mark, { grain: 85, bump: 0.00001, wearable: 1, wearColor: 0x3a3b3e, wearMetal: 0.4, wearRough: 0.45, variation: 0.8 });   // paint rubs off

// furniture = the polymer of stocks, grips and handguards; it has its own finish so guns can be two-tone or wood
MATERIALS.furniture = MATERIALS.secondary.clone();
MATERIALS.furniture.name = 'furniture';
applyDetail(MATERIALS.furniture, { grain: 42, bump: 0.00007, wearable: 0.5, wearColor: 0x202123, wearMetal: 0, wearRough: 0.3, variation: 1.2, furniture: true, scan: 'furniture', scanK: [0.8, 0.7], grime: 0.7 , camo: true});
// scanned CC0 surfaces behind each material role (tiles per metre)
assignScan('primary', 'Metal027', 6);
assignScan('steel', 'Metal009', 5);
assignScan('bare', 'Metal050A', 5);
assignScan('polymer', 'Plastic012A', 7);
assignScan('rubber', 'Rubber001', 9);
assignScan('furniture', 'Plastic012A', 7);
assignScan('wood', 'walnut', 3.2);
// organic and painted materials for creature-styled weapons: no finish wear on flesh or bone, chips on the lacquer
applyDetail(MATERIALS.flesh, { grain: 55, bump: 0.00012, wearable: 0, wearColor: 0x7a0c10, wearMetal: 0, wearRough: 0.2, variation: 2.2, grime: 0.2 });
applyDetail(MATERIALS.bone, { grain: 90, bump: 0.00004, wearable: 0, wearColor: 0xd9ccb0, wearMetal: 0, wearRough: 0.4, variation: 2.0, grime: 0.5 });
applyDetail(MATERIALS.lacquer, { grain: 85, bump: 0.000012, wearable: 0.9, wearColor: 0x8e9095, wearMetal: 1, wearRough: 0.3, variation: 1.0, scan: 'primary', scanK: [0.25, 0.4], grime: 1 });
applyDetail(MATERIALS.wood, { grain: 60, bump: 0.00003, wearable: 0.35, wearColor: 0x8a6a4a, wearMetal: 0, wearRough: 0.7, variation: 1.2, wood: true, scan: 'wood', scanK: [0.8, 0.7], grime: 0.6 });
export const FURNITURE_SLOTS = new Set(['stock', 'grip', 'handguard']);
export const FURNITURES: { id: string; name: string; color: number; rough: number; wood?: boolean }[] = [
  { id: 'black', name: 'Black polymer', color: 0x101113, rough: 0.72 },
  { id: 'fde', name: 'Desert polymer', color: 0x7a664a, rough: 0.74 },
  { id: 'od', name: 'Olive polymer', color: 0x363d2c, rough: 0.74 },
  { id: 'grey', name: 'Grey polymer', color: 0x45484c, rough: 0.7 },
  { id: 'wood', name: 'Walnut', color: 0x5a3018, rough: 0.5, wood: true },
];
let currentFurniture = 'black';
export function setFurniture(id: string): void {
  const f = FURNITURES.find(x => x.id === id) ?? FURNITURES[0];
  currentFurniture = f.id;
  MATERIALS.furniture.color.setHex(f.color);
  MATERIALS.furniture.roughness = f.rough;
  syncPartMaterials();
  FURNITURE_WOOD.value = f.wood ? 1 : 0;
  if (f.wood) assignScan('furniture', 'walnut', 3.2); else assignScan('furniture', 'Plastic012A', 7);
}
export const getFurniture = () => currentFurniture;

/** Weapon condition: 0 = factory new, 1 = battle worn. Updates every material live. */
export function setWear(v: number): void { WEAR.value = Math.min(1, Math.max(0, v)); }
export const getWear = () => WEAR.value;

/** Camouflage painted over the metal finish and the polymer furniture (wood stays wood). */
export const PATTERNS: { id: string; name: string; type: number; colors: [number, number, number, number] }[] = [
  { id: 'none', name: 'No pattern', type: 0, colors: [0, 0, 0, 0] },
  { id: 'woodland', name: 'Woodland', type: 1, colors: [0x6b5d3f, 0x33421f, 0x3b2817, 0x0e0f0c] },
  { id: 'desert', name: 'Desert', type: 1, colors: [0xa08a63, 0x7c6644, 0xc2ae88, 0x54432c] },
  { id: 'arctic', name: 'Arctic', type: 1, colors: [0xd4d7da, 0x8f969d, 0xeef0f1, 0x4b5057] },
  { id: 'digital', name: 'Urban digital', type: 2, colors: [0x4e5257, 0x2b2e31, 0x7d8186, 0x121314] },
  { id: 'tiger', name: 'Tiger stripe', type: 3, colors: [0x5e5a34, 0x14150f, 0x3c4a26, 0x14150f] },
];
let currentPattern = 'none';
export function setPattern(id: string): void {
  const p = PATTERNS.find(x => x.id === id) ?? PATTERNS[0];
  currentPattern = p.id;
  CAMO.type.value = p.type;
  CAMO.a.value.setHex(p.colors[0]); CAMO.b.value.setHex(p.colors[1]); CAMO.c.value.setHex(p.colors[2]); CAMO.d.value.setHex(p.colors[3]);
}
export const getPattern = () => currentPattern;

let currentFinish = 'black';
export function setFinish(id: string): void {
  const f = FINISHES.find(x => x.id === id) ?? FINISHES[0];
  currentFinish = f.id;
  MATERIALS.primary.color.setHex(f.color);
  MATERIALS.primary.metalness = f.metal;
  MATERIALS.primary.roughness = f.rough;
  syncPartMaterials();
}
export const getFinish = () => currentFinish;

const emitCache = new Map<string, THREE.MeshStandardMaterial>();
export function emitMaterial(color: string): THREE.MeshStandardMaterial {
  let m = emitCache.get(color);
  if (!m) {
    m = MATERIALS.emit.clone();
    m.emissive.set(color);
    emitCache.set(color, m);
  }
  return m;
}

const hlCache = new Map<THREE.Material, THREE.MeshStandardMaterial>();
/** Highlighted variant of a shared material (hover / selection). */
export function highlightMaterial(base: THREE.MeshStandardMaterial, strength = 1): THREE.MeshStandardMaterial {
  let m = hlCache.get(base);
  if (!m) {
    m = cloneDetailed(base);
    m.emissive = new THREE.Color(0xff6a2a);
    m.emissiveIntensity = 0.04;
    hlCache.set(base, m);
  }
  // keep colour in sync with finish changes
  m.color.copy(base.color); m.metalness = base.metalness; m.roughness = base.roughness;
  m.emissiveIntensity = 0.04 * strength;
  return m;
}

// ----------------------------------------------------------------------------- GLB cache

const loader = new GLTFLoader();
loader.setDRACOLoader(new DRACOLoader().setDecoderPath(BASE + 'draco/'));   // parts are Draco-compressed by blender/build.py
const cache = new Map<string, THREE.Object3D>();

// ---- per-part materials: a part with baked maps needs its own material instances (same look, its own AO / normal map)
const mapLoader = new THREE.TextureLoader();
const partMats = new Map<string, { role: string; mat: THREE.MeshStandardMaterial }>();
const USE_NORMAL = !location.search.includes('nonormal') && !location.hash.includes('nonormal');
function bakedMap(url: string): THREE.Texture {
  // (a busy host sometimes refuses a file once; ask again rather than leave the part without its map)
  const again = (n: number) => () => { if (n < 4) setTimeout(() => mapLoader.load(BASE + url, r => { t.image = r.image; t.needsUpdate = true; }, undefined, again(n + 1)), 500 * n); };
  const t = mapLoader.load(BASE + url, undefined, undefined, again(1));
  t.flipY = false;                       // glTF UV convention
  t.colorSpace = THREE.NoColorSpace;
  t.anisotropy = 4;
  return t;
}
function partMaterial(role: string, def: PartDef): THREE.MeshStandardMaterial {
  const base = MATERIALS[role];
  if (!def.maps || base.transparent || role === 'emit') return base;
  const key = role + '|' + def.id;
  let e = partMats.get(key);
  if (!e) {
    const mat = cloneDetailed(base);
    mat.color = base.color;              // shared, so finish changes reach every part
    if (def.maps.ao) { mat.aoMap = bakedMap(def.maps.ao); mat.aoMapIntensity = 1.15; }
    if (def.maps.normal && USE_NORMAL) mat.normalMap = bakedMap(def.maps.normal);
    e = { role, mat };
    partMats.set(key, e);
  }
  return e.mat;
}
// ---- imported (scanned / AI-generated) parts: fully textured, one material per texture set, not affected by finish or wear
const scanMats = new Map<string, THREE.MeshStandardMaterial>();
function scanMaterial(maps: NonNullable<PartDef['maps']>): THREE.MeshStandardMaterial {
  let m = scanMats.get(maps.color!);
  if (!m) {
    const color = bakedMap(maps.color! + '?v=6');
    color.colorSpace = THREE.SRGBColorSpace;
    color.anisotropy = 8;
    m = new THREE.MeshStandardMaterial({ map: color, metalness: 0.5, roughness: 0.55 });
    m.envMapIntensity = 0.75;
    if (maps.orm) { const orm = bakedMap(maps.orm + '?v=6'); m.roughnessMap = orm; m.metalnessMap = orm; m.metalness = 1; m.roughness = 1; }
    if (maps.relief && USE_NORMAL) { m.normalMap = bakedMap(maps.relief + '?v=6'); m.normalMap.anisotropy = 8; m.normalScale.set(0.9, 0.9); }
    // same micro-surface as the built parts (grain, tone drift, burnished edges, scuffs, fingerprints): the imported
    // texture is soft up close, this keeps the surface crisp. Wear only scuffs lightly, it cannot tell wood from steel.
    applyDetail(m, { grain: 100, bump: 0.00002, wearable: 0.3, wearColor: 0x8e9095, wearMetal: 1, wearRough: 0.3, variation: 1.2, streak: 0.15, grime: 0.9 });
    m.name = 'scan';
    scanMats.set(maps.color!, m);
  }
  return m;
}
function syncPartMaterials(): void {
  for (const { role, mat } of partMats.values()) { mat.metalness = MATERIALS[role].metalness; mat.roughness = MATERIALS[role].roughness; }
}

function prepare(scene: THREE.Object3D, def: PartDef): void {
  scene.traverse(o => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const name = (mesh.material as THREE.Material)?.name?.replace(/\.\d+$/, '') ?? 'primary';
    if (name === 'scan' && def.maps?.color) {
      mesh.material = scanMaterial(def.maps);
      mesh.userData.mat = 'scan';
      mesh.userData.mapped = true;      // weapon.ts keeps this material instead of looking the role up
      adoptWearAttribute(mesh.geometry);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      return;
    }
    let role = MATERIALS[name] ? name : 'primary';
    if (role === 'secondary' && FURNITURE_SLOTS.has(def.slot)) role = 'furniture';
    // baked maps cover the part's main body only (other nodes have no UVs)
    let body = false;
    for (let p: THREE.Object3D | null = mesh; p; p = p.parent) if (p.name.endsWith('_body')) { body = true; break; }
    const mapped = !!def.maps && body && !!mesh.geometry.getAttribute('uv');
    mesh.material = mapped ? partMaterial(role, def) : MATERIALS[role];
    mesh.userData.mat = role;
    mesh.userData.mapped = mapped && mesh.material !== MATERIALS[role];
    adoptWearAttribute(mesh.geometry);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
  });
}

// Parts are fetched when a build needs them, a few at a time, and a failed file is asked for again: hundreds of requests
// at once make a static host (GitHub Pages) answer some with 503, and a gun missing its receiver draws nothing at all.
const inflight = new Map<string, Promise<void>>();
const wait = (ms: number) => new Promise(r => setTimeout(r, ms));
let active = 0;
const queue: (() => void)[] = [];
async function slot<T>(fn: () => Promise<T>): Promise<T> {
  if (active >= 10) await new Promise<void>(r => queue.push(r));
  active++;
  try { return await fn(); } finally { active--; queue.shift()?.(); }
}
function loadPart(p: PartDef): Promise<void> {
  if (cache.has(p.id)) return Promise.resolve();
  let job = inflight.get(p.id);
  if (!job) {
    job = slot(async () => {
      for (let attempt = 1; !cache.has(p.id); attempt++) {
        try {
          const gltf = await loader.loadAsync(BASE + p.file + '?v=5-' + p.tris + (attempt > 1 ? '&r=' + attempt : ''));
          prepare(gltf.scene, p);
          cache.set(p.id, gltf.scene);
        } catch (e) {
          if (attempt >= 4) { console.warn('failed to load part', p.id, e); break; }
          await wait(400 * attempt);
        }
      }
    }).finally(() => inflight.delete(p.id));
    inflight.set(p.id, job);
  }
  return job;
}

/** Fetch these parts if they are not here yet (the parts of a build, a part about to be shown). */
export async function ensureParts(ids: Iterable<string>, onProgress?: (done: number, total: number) => void): Promise<void> {
  const defs = [...new Set(ids)].map(id => ALL.find(p => p.id === id)).filter((p): p is PartDef => !!p && !cache.has(p.id));
  let done = 0;
  await Promise.all(defs.map(p => loadPart(p).then(() => onProgress?.(++done, defs.length))));
}

/** Fetch the whole catalogue (the parts view checks every part). */
export function preloadParts(onProgress?: (done: number, total: number) => void): Promise<void> {
  return ensureParts(ALL.map(p => p.id), onProgress);
}

/** Parts of the catalogue that could not be fetched. */
export function missingParts(): string[] { return ALL.filter(p => !cache.has(p.id)).map(p => p.id); }

export function hasPart(id: string): boolean { return cache.has(id); }

/** Fresh clone of a part's scene graph (geometry and materials are shared). */
export function instantiate(id: string): THREE.Object3D | null {
  const src = cache.get(id);
  return src ? src.clone(true) : null;
}

export function makeEnvironment(renderer: THREE.WebGLRenderer): THREE.Texture {
  return makeStudioEnvironment(renderer);
}
