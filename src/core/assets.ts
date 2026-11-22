import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { ALL } from './manifest';
import { makeStudioEnvironment } from './environment';
import { adoptWearAttribute, applyDetail, cloneDetailed, WEAR } from './surface';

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
};
for (const [k, m] of Object.entries(MATERIALS)) m.name = k;

// surface detail per material type: grain size/height, and what shows through when the finish wears
applyDetail(MATERIALS.primary, { grain: 85, bump: 0.000028, wearable: 1, wearColor: 0xb4b6bb, wearMetal: 1, wearRough: 0.3, variation: 1 });      // anodised / cerakote over aluminium
applyDetail(MATERIALS.secondary, { grain: 42, bump: 0.00007, wearable: 0.5, wearColor: 0x202123, wearMetal: 0, wearRough: 0.3, variation: 1.2 }); // moulded polymer, scuffs shiny
applyDetail(MATERIALS.metal, { grain: 110, bump: 0.000022, wearable: 0.9, wearColor: 0x8e9095, wearMetal: 1, wearRough: 0.26, variation: 1.3 });   // phosphated steel
applyDetail(MATERIALS.bare, { grain: 140, bump: 0.000012, wearable: 0, wearColor: 0x9a9da3, wearMetal: 1, wearRough: 0.3, variation: 1.6 });
applyDetail(MATERIALS.rubber, { grain: 35, bump: 0.00008, wearable: 0.3, wearColor: 0x1c1c1e, wearMetal: 0, wearRough: 0.6, variation: 1 });
applyDetail(MATERIALS.brass, { grain: 150, bump: 0.000008, wearable: 0, wearColor: 0xc79a3a, wearMetal: 1, wearRough: 0.3, variation: 1.4 });
applyDetail(MATERIALS.accent, { grain: 85, bump: 0.00002, wearable: 0.8, wearColor: 0xb4b6bb, wearMetal: 1, wearRough: 0.3, variation: 0.8 });

applyDetail(MATERIALS.mark, { grain: 85, bump: 0.00001, wearable: 1, wearColor: 0x3a3b3e, wearMetal: 0.4, wearRough: 0.45, variation: 0.8 });   // paint rubs off

/** Weapon condition: 0 = factory new, 1 = battle worn. Updates every material live. */
export function setWear(v: number): void { WEAR.value = Math.min(1, Math.max(0, v)); }
export const getWear = () => WEAR.value;

let currentFinish = 'black';
export function setFinish(id: string): void {
  const f = FINISHES.find(x => x.id === id) ?? FINISHES[0];
  currentFinish = f.id;
  MATERIALS.primary.color.setHex(f.color);
  MATERIALS.primary.metalness = f.metal;
  MATERIALS.primary.roughness = f.rough;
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
const cache = new Map<string, THREE.Object3D>();

function prepare(scene: THREE.Object3D): void {
  scene.traverse(o => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const name = (mesh.material as THREE.Material)?.name?.replace(/\.\d+$/, '') ?? 'primary';
    mesh.material = MATERIALS[name] ?? MATERIALS.primary;
    mesh.userData.mat = MATERIALS[name] ? name : 'primary';
    adoptWearAttribute(mesh.geometry);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
  });
}

export async function preloadParts(onProgress?: (done: number, total: number) => void): Promise<void> {
  let done = 0;
  await Promise.all(ALL.map(async p => {
    if (!cache.has(p.id)) {
      try {
        const gltf = await loader.loadAsync('/' + p.file + '?v=3-' + p.tris);
        prepare(gltf.scene);
        cache.set(p.id, gltf.scene);
      } catch (e) {
        console.warn('failed to load part', p.id, e);
      }
    }
    onProgress?.(++done, ALL.length);
  }));
}

export function hasPart(id: string): boolean { return cache.has(id); }

/** Fresh clone of a part's scene graph (geometry and materials are shared). */
export function instantiate(id: string): THREE.Object3D | null {
  const src = cache.get(id);
  return src ? src.clone(true) : null;
}

export function makeEnvironment(renderer: THREE.WebGLRenderer): THREE.Texture {
  return makeStudioEnvironment(renderer);
}
