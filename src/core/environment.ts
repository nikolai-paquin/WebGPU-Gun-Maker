import * as THREE from 'three';
import { BASE } from './manifest';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';

// CC0 HDRIs from Poly Haven. Loaded once at start-up; the generated environments below are the fallback.
const HDRI_FILES = { studio: BASE + 'hdri/studio_small_09_1k.hdr', sky: BASE + 'hdri/kloofendal_43d_clear_puresky_2k.hdr' };
const hdri: Partial<Record<keyof typeof HDRI_FILES, THREE.DataTexture>> = {};

export async function loadHDRIs(): Promise<void> {
  const loader = new RGBELoader();
  await Promise.all((Object.keys(HDRI_FILES) as (keyof typeof HDRI_FILES)[]).map(async k => {
    try {
      const t = await loader.loadAsync(HDRI_FILES[k]);
      t.mapping = THREE.EquirectangularReflectionMapping;
      hdri[k] = t;
    } catch (e) { console.warn('HDRI failed to load, using generated lighting', k, e); }
  }));
}

function fromHDRI(renderer: THREE.WebGLRenderer, t: THREE.DataTexture): THREE.Texture {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const tex = pmrem.fromEquirectangular(t).texture;
  pmrem.dispose();
  return tex;
}

export interface SkyInfo { background: THREE.DataTexture; sunDir: THREE.Vector3; horizon: THREE.Color }
let skyInfo: SkyInfo | null | undefined;
/** The sky HDRI as a visible background, with the sun's direction and the horizon colour read from its pixels. */
export function skyBackground(): SkyInfo | null {
  if (skyInfo !== undefined) return skyInfo;
  const t = hdri.sky;
  if (!t) return (skyInfo = null);
  const { width: w, height: h, data } = t.image as unknown as { width: number; height: number; data: Uint16Array | Float32Array };
  const half = data instanceof Uint16Array;
  const px = (i: number) => (half ? THREE.DataUtils.fromHalfFloat(data[i]) : data[i]);
  let best = -1, bu = 0.5, bv = 0.75;
  const hz = new THREE.Color(0, 0, 0); let hn = 0;
  for (let y = 0; y < h; y += 3) for (let x = 0; x < w; x += 3) {
    const i = (y * w + x) * 4;
    const r = px(i), g = px(i + 1), b = px(i + 2), l = r + g + b;
    const v = t.flipY ? 1 - (y + 0.5) / h : (y + 0.5) / h;
    if (l > best) { best = l; bu = (x + 0.5) / w; bv = v; }
    if (v > 0.5 && v < 0.54) { hz.r += Math.min(r, 4); hz.g += Math.min(g, 4); hz.b += Math.min(b, 4); hn++; }
  }
  const lat = (bv - 0.5) * Math.PI, lon = (bu - 0.5) * Math.PI * 2;
  const sunDir = new THREE.Vector3(Math.cos(lon) * Math.cos(lat), Math.sin(lat), Math.sin(lon) * Math.cos(lat)).normalize();
  if (hn) hz.multiplyScalar(1 / hn);
  return (skyInfo = { background: t, sunDir, horizon: hz });
}

const lit = (hex: number, intensity: number) => new THREE.MeshBasicMaterial({ color: new THREE.Color(hex).multiplyScalar(intensity), side: THREE.DoubleSide });

function panel(scene: THREE.Scene, w: number, h: number, pos: [number, number, number], look: [number, number, number], mat: THREE.Material): void {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
  m.position.set(...pos);
  m.lookAt(...look);
  scene.add(m);
}

function bake(renderer: THREE.WebGLRenderer, scene: THREE.Scene, blur: number): THREE.Texture {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const tex = pmrem.fromScene(scene, blur).texture;
  pmrem.dispose();
  scene.traverse(o => { const m = o as THREE.Mesh; if (m.isMesh) { m.geometry.dispose(); (m.material as THREE.Material).dispose(); } });
  return tex;
}

/**
 * Product-photography lighting as an environment map: a dark room with a large overhead softbox,
 * long strip lights either side (the streaks you see along barrels and rails) and a cool rim panel behind.
 */
export function makeStudioEnvironment(renderer: THREE.WebGLRenderer): THREE.Texture {
  if (hdri.studio) return fromHDRI(renderer, hdri.studio);
  const s = new THREE.Scene();
  const room = new THREE.Mesh(new THREE.BoxGeometry(14, 8, 14), new THREE.MeshBasicMaterial({ color: 0x090a0c, side: THREE.BackSide }));
  room.position.y = 2;
  s.add(room);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.MeshBasicMaterial({ color: 0x1a1b1e }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -1.9;
  s.add(floor);
  panel(s, 5.5, 2.4, [0.4, 4.6, 0.6], [0, 0, 0], lit(0xfff6ea, 9));          // overhead key softbox
  panel(s, 0.5, 6.5, [5.2, 1.6, 1.5], [0, 0.4, 0], lit(0xffffff, 14));       // right strip
  panel(s, 0.4, 6.5, [-5.4, 1.2, -1.0], [0, 0.4, 0], lit(0xdfe9ff, 9));      // left strip, cooler
  panel(s, 6, 1.2, [0, 2.2, -6.2], [0, 0.5, 0], lit(0xa9c4ff, 5));           // rim from behind
  panel(s, 3, 3, [1.5, 0.8, 6.4], [0, 0.4, 0], lit(0xffe8d2, 1.6));          // weak front fill
  return bake(renderer, s, 0.015);
}

/** Outdoor sky for the range and the first-person weapon: bright horizon, blue zenith, sun, grey ground. */
export function makeSkyEnvironment(renderer: THREE.WebGLRenderer): THREE.Texture {
  if (hdri.sky) return fromHDRI(renderer, hdri.sky);
  const s = new THREE.Scene();
  const geo = new THREE.SphereGeometry(50, 32, 16);
  const col: number[] = [];
  const p = geo.attributes.position;
  const horizon = new THREE.Color(0xcfdbe6).multiplyScalar(1.5), zenith = new THREE.Color(0x3f6fb0).multiplyScalar(1.1), ground = new THREE.Color(0x56544f).multiplyScalar(0.55);
  const c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i) / 50;
    if (y >= 0) c.copy(horizon).lerp(zenith, Math.pow(y, 0.5)); else c.copy(horizon).multiplyScalar(0.5).lerp(ground, Math.min(1, -y * 6));
    col.push(c.r, c.g, c.b);
  }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  s.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  const sun = new THREE.Mesh(new THREE.SphereGeometry(3.2, 16, 12), lit(0xfff0d8, 70));
  sun.position.set(-22, 36, 18);
  s.add(sun);
  return bake(renderer, s, 0.01);
}
