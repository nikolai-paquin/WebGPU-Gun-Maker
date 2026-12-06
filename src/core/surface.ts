import * as THREE from 'three';

/**
 * Surface detail for weapon materials, with no UVs or texture files needed.
 *
 * Every part carries a wear mask in its vertex colours (baked in blender/lib.py): R = 1 on bevels, rail teeth
 * and small raised details. The shader combines that with a tiling noise texture, projected triplanar in the
 * part's own space, to add:
 *   - micro-surface grain (bump) per material type,
 *   - roughness and tone variation (handling marks, uneven finish),
 *   - finish worn through to bare metal on edges, plus scuffs on flats as condition drops.
 * `WEAR.value` (0 = factory new .. 1 = battle worn) is shared by all materials and can change live.
 */
export const WEAR = { value: 0.35 };
/** 1 = furniture (stocks, grips, handguards) is oiled wood instead of polymer. Shared, live. */
export const FURNITURE_WOOD = { value: 0 };

// ---- scanned CC0 surfaces (ambientCG, Poly Haven): tiling normal + roughness maps, projected triplanar.
// Uniform objects are shared per scan key, so swapping `.value` (texture loaded, furniture changed) updates every material.
function pixel(r: number, g: number, b: number): THREE.DataTexture {
  const t = new THREE.DataTexture(new Uint8Array([r, g, b, 255]), 1, 1, THREE.RGBAFormat);
  t.needsUpdate = true;
  return t;
}
const FLAT_N = pixel(128, 128, 255), MID = pixel(128, 128, 128), BLACK = pixel(0, 0, 0);
interface ScanUniforms { n: { value: THREE.Texture }; r: { value: THREE.Texture }; c: { value: THREE.Texture }; scale: { value: number } }
const SCANS: Record<string, ScanUniforms> = {};
function scan(key: string): ScanUniforms {
  return SCANS[key] ??= { n: { value: FLAT_N }, r: { value: MID }, c: { value: MID }, scale: { value: 5 } };
}
const OVERLAY = { value: BLACK as THREE.Texture };   // R scratches, G fingerprints, B smears

const texLoader = new THREE.TextureLoader();
function tile(url: string, srgb = false): Promise<THREE.Texture> {
  return texLoader.loadAsync(url).then(t => {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 8;
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    return t;
  });
}
const loaded = new Map<string, { n: THREE.Texture; r: THREE.Texture; c?: THREE.Texture }>();
async function loadScan(name: string, files: { n: string; r: string; c?: string }): Promise<void> {
  const [n, r, c] = await Promise.all([tile(files.n), tile(files.r), files.c ? tile(files.c, true) : Promise.resolve(undefined)]);
  loaded.set(name, { n, r, c });
}
/** Point a scan key at a loaded texture set (no-op until that set has loaded). */
export function assignScan(key: string, name: string, scale: number): void {
  const u = scan(key), t = loaded.get(name);
  u.scale.value = scale;
  if (!t) { pendingAssign.set(key, { name, scale }); return; }
  u.n.value = t.n; u.r.value = t.r; u.c.value = t.c ?? MID;
}
const pendingAssign = new Map<string, { name: string; scale: number }>();

/** Loads the scanned surface maps and grime overlays. The shader falls back to flat maps until they arrive. */
export async function loadSurfaceTextures(): Promise<void> {
  const T = import.meta.env.BASE_URL + 'textures/';
  const amb = (id: string) => loadScan(id, { n: `${T}${id}_normal.webp`, r: `${T}${id}_rough.webp` });
  await Promise.all([
    amb('Metal027'), amb('Metal009'), amb('Metal050A'), amb('Plastic012A'), amb('Rubber001'),
    loadScan('walnut', { n: `${T}walnut_veneer_nor_gl.webp`, r: `${T}walnut_veneer_rough.webp`, c: `${T}walnut_veneer_diff.webp` }),
  ].map(p => p.catch(e => console.warn('surface texture failed', e))));
  for (const [key, a] of [...pendingAssign]) { pendingAssign.delete(key); assignScan(key, a.name, a.scale); }
  // pack the three greyscale overlays into one texture
  try {
    const imgs = await Promise.all(['overlay_scratches', 'overlay_fingerprints', 'overlay_smear'].map(n => new Promise<HTMLImageElement>((res, rej) => {
      const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = `${T}${n}.webp`;
    })));
    const N = 1024, chan: Uint8ClampedArray[] = [];
    for (const im of imgs) {
      const cv = document.createElement('canvas'); cv.width = cv.height = N;
      const c = cv.getContext('2d', { willReadFrequently: true })!;
      c.drawImage(im, 0, 0, N, N);
      chan.push(c.getImageData(0, 0, N, N).data);
    }
    const data = new Uint8Array(N * N * 4);
    for (let i = 0; i < N * N; i++) { data[i * 4] = chan[0][i * 4]; data[i * 4 + 1] = chan[1][i * 4]; data[i * 4 + 2] = chan[2][i * 4]; data[i * 4 + 3] = 255; }
    const t = new THREE.DataTexture(data, N, N, THREE.RGBAFormat);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8;
    t.needsUpdate = true;
    OVERLAY.value = t;
  } catch (e) { console.warn('overlay textures failed', e); }
}

/** The camouflage pattern painted over the finish: type 0 none, 1 blobs, 2 digital, 3 stripes; four colours. Shared by every material. */
export const CAMO = { type: { value: 0 }, a: { value: new THREE.Color() }, b: { value: new THREE.Color() }, c: { value: new THREE.Color() }, d: { value: new THREE.Color() } };
const NO_CAMO = { value: 0 };

export interface DetailParams {
  grain: number;       // triplanar scale of the fine grain, tiles per metre
  bump: number;        // grain height in metres
  wearable: number;    // 0..1 how much the finish can wear through
  wearColor: number;   // what shows underneath
  wearMetal: number;
  wearRough: number;
  variation: number;   // roughness / tone variation strength
  streak?: number;     // machining / brushing streaks along the bore (metals)
  furniture?: boolean; // follows the furniture finish (can turn to wood)
  wood?: boolean;      // always oiled walnut
  scan?: string;       // scan key (see assignScan) supplying tiling normal + roughness
  scanK?: [number, number];   // strength of the scanned normal and roughness
  grime?: number;      // fingerprints, scratches and smears (0 = none)
  camo?: boolean;      // takes the camouflage pattern when one is chosen
}

// ---- tiling noise: R fine grain, G medium blotches, B scratches + scuffs, A large-scale variation
function lattice(n: number): (x: number, y: number) => number {
  const g = new Float32Array(n * n).map(() => Math.random());
  const s = (t: number) => t * t * (3 - 2 * t);
  return (x, y) => {
    const fx = x * n, fy = y * n;
    const x0 = Math.floor(fx) % n, y0 = Math.floor(fy) % n, x1 = (x0 + 1) % n, y1 = (y0 + 1) % n;
    const tx = s(fx - Math.floor(fx)), ty = s(fy - Math.floor(fy));
    const a = g[y0 * n + x0], b = g[y0 * n + x1], c = g[y1 * n + x0], d = g[y1 * n + x1];
    return a + (b - a) * tx + (c - a + (a - b + d - c) * tx) * ty;
  };
}

let detailTex: THREE.DataTexture | null = null;
function detailTexture(): THREE.DataTexture {
  if (detailTex) return detailTex;
  const N = 256;
  const fine = [lattice(128), lattice(64)], mid = [lattice(8), lattice(16), lattice(32)], big = [lattice(3), lattice(6)], scuff = [lattice(5), lattice(11)];
  // scratches drawn on a canvas so they are thin, straight and tile (drawn 9 times with wrap offsets)
  const cv = document.createElement('canvas'); cv.width = cv.height = N;
  const c = cv.getContext('2d')!;
  c.fillStyle = '#000'; c.fillRect(0, 0, N, N);
  for (let i = 0; i < 90; i++) {
    const x = Math.random() * N, y = Math.random() * N, a = Math.random() * Math.PI, l = 6 + Math.random() * 60;
    c.strokeStyle = `rgba(255,255,255,${0.25 + Math.random() * 0.75})`;
    c.lineWidth = 0.6 + Math.random() * 0.9;
    for (const ox of [-N, 0, N]) for (const oy of [-N, 0, N]) {
      c.beginPath(); c.moveTo(x + ox, y + oy); c.lineTo(x + ox + Math.cos(a) * l, y + oy + Math.sin(a) * l); c.stroke();
    }
  }
  const scratch = c.getImageData(0, 0, N, N).data;
  const data = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N, i = (y * N + x) * 4;
    data[i] = 255 * (0.35 * Math.random() + 0.4 * fine[0](u, v) + 0.25 * fine[1](u, v));
    data[i + 1] = 255 * (0.5 * mid[0](u, v) + 0.3 * mid[1](u, v) + 0.2 * mid[2](u, v));
    data[i + 2] = Math.min(255, scratch[i] * 0.8 + 255 * Math.pow(0.6 * scuff[0](u, v) + 0.4 * scuff[1](u, v), 3) * 0.9);
    data[i + 3] = 255 * (0.6 * big[0](u, v) + 0.4 * big[1](u, v));
  }
  const t = new THREE.DataTexture(data, N, N, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true; t.anisotropy = 8;
  t.needsUpdate = true;
  detailTex = t;
  return t;
}

const VERT_DECL = /* glsl */`
attribute vec4 wear;
varying vec3 vObjPos; varying vec3 vObjN; varying vec4 vWear; varying mat3 vObjToView;
`;
const VERT_MAIN = /* glsl */`
vObjPos = position; vObjN = normal; vWear = wear; vObjToView = mat3(modelViewMatrix);
`;
const FRAG_DECL = /* glsl */`
uniform sampler2D uDetail, uScanN, uScanR, uScanC, uOverlay;
uniform float uScanScale, uGrime; uniform vec2 uScanK; varying mat3 vObjToView;
uniform float uWear, uGrain, uBump, uWearable, uWearMetal, uWearRough, uVar, uStreak, uWood;
uniform vec3 uWearColor;
uniform float uCamo; uniform vec3 uCamoA, uCamoB, uCamoC, uCamoD;
varying vec3 vObjPos; varying vec3 vObjN; varying vec4 vWear;
vec4 triD2(sampler2D t, vec3 p, vec3 w, float s) {
  return texture2D(t, p.yz * s) * w.x + texture2D(t, p.xz * s) * w.y + texture2D(t, p.xy * s) * w.z;
}
vec4 triD(vec3 p, vec3 w, float s) {
  return texture2D(uDetail, p.yz * s) * w.x + texture2D(uDetail, p.xz * s) * w.y + texture2D(uDetail, p.xy * s) * w.z;
}
`;
const FRAG_MAIN = /* glsl */`
{
  vec3 tw = pow(abs(normalize(vObjN)), vec3(4.0)); tw /= (tw.x + tw.y + tw.z);
  vec4 dFine = triD(vObjPos, tw, uGrain);
  vec4 dMid = triD(vObjPos + vWear.b * 0.37, tw, 7.0);
  vec4 dBig = triD(vObjPos + vWear.b * 0.61, tw, 2.3);

  // scanned surface. u runs along the bore on side and top faces, so brushing and wood grain follow the part
  vec3 N0 = normalize(vObjN);
  vec3 sp3 = vObjPos * uScanScale + vWear.b * 3.1;
  vec2 uvX = sp3.zy, uvY = sp3.zx, uvZ = sp3.xy;
  float scanR = texture2D(uScanR, uvX).g * tw.x + texture2D(uScanR, uvY).g * tw.y + texture2D(uScanR, uvZ).g * tw.z;
  vec3 tX = texture2D(uScanN, uvX).xyz * 2.0 - 1.0, tY = texture2D(uScanN, uvY).xyz * 2.0 - 1.0, tZ = texture2D(uScanN, uvZ).xyz * 2.0 - 1.0;
  tX.xy *= uScanK.x; tY.xy *= uScanK.x; tZ.xy *= uScanK.x;
  vec3 nX = vec3(tX.xy + N0.zy, abs(tX.z) * N0.x), nY = vec3(tY.xy + N0.zx, abs(tY.z) * N0.y), nZ = vec3(tZ.xy + N0.xy, abs(tZ.z) * N0.z);
  vec3 scanN = normalize(nX.zyx * tw.x + vec3(nY.y, nY.z, nY.x) * tw.y + nZ * tw.z);
  normal = normalize(normal + vObjToView * (scanN - N0));
  roughnessFactor *= mix(1.0, 0.5 + 1.0 * scanR, uScanK.y);

  // oiled walnut from a scanned veneer when the furniture finish is wood
  if (uWood > 0.5) {
    vec3 wc = texture2D(uScanC, uvX).rgb * tw.x + texture2D(uScanC, uvY).rgb * tw.y + texture2D(uScanC, uvZ).rgb * tw.z;
    diffuseColor.rgb = wc * vec3(0.4, 0.33, 0.28);
    roughnessFactor = mix(0.32, 0.7, scanR);
    metalnessFactor = 0.0;
  }
  if (false) {
    vec3 q = vObjPos + vWear.b * 0.3;
    float g1 = texture2D(uDetail, vec2(q.z * 2.4, q.y * 24.0 + q.x * 9.0)).g;
    float g2 = texture2D(uDetail, vec2(q.z * 8.0, q.y * 95.0 + q.x * 41.0)).r;
    float figure = texture2D(uDetail, vec2(q.z * 0.9, q.y * 3.0 + q.x * 2.0)).a;
    float grain = clamp(g1 * 0.7 + g2 * 0.3 + (figure - 0.5) * 0.35, 0.0, 1.0);
    diffuseColor.rgb = mix(vec3(0.045, 0.02, 0.011), vec3(0.2, 0.092, 0.038), smoothstep(0.25, 0.85, grain));
    roughnessFactor = 0.36 + 0.3 * g2;
    metalnessFactor = 0.0;
  }

  // camouflage paint: a pattern in the part's own space, under the wear so edges still chip to metal
  if (uCamo > 0.5 && uWood < 0.5) {
    vec3 cp = vObjPos + vWear.b * 0.9;
    float n1, n2;
    if (uCamo < 1.5) { n1 = triD(cp, tw, 7.0).a; n2 = triD(cp.zxy + 0.41, tw, 8.6).a; }
    else if (uCamo < 2.5) { vec3 cq = floor(cp * 260.0) / 260.0; n1 = triD(cq, tw, 8.0).a; n2 = triD(cq.zxy + 0.41, tw, 9.6).a; }
    else { float wv = triD(cp, tw, 1.3).a; n1 = 0.5 + 0.5 * sin((cp.y * 1.0 + cp.x * 0.6 + cp.z * 0.22) * 170.0 + wv * 14.0) * (0.55 + 0.9 * triD(cp + 0.2, tw, 2.4).a); n2 = triD(cp + 0.41, tw, 2.0).a; }
    float e = uCamo > 1.5 && uCamo < 2.5 ? 0.001 : 0.012;
    vec3 cc = uCamoA;
    cc = mix(cc, uCamoB, smoothstep(0.5 - e, 0.5 + e, n1));
    cc = mix(cc, uCamoC, smoothstep(0.57 - e, 0.57 + e, n2));
    cc = mix(cc, uCamoD, smoothstep(0.6 - e, 0.6 + e, n1) * smoothstep(0.45 - e, 0.45 + e, n2));
    diffuseColor.rgb = cc;
    metalnessFactor = 0.0;
    roughnessFactor = max(roughnessFactor, 0.58);
  }

  // finish worn through on edges first, then scuffs and scratches across flats
  float edge = smoothstep(1.02 - uWear * 1.1, 1.3 - uWear * 1.1, vWear.r * (0.5 + 0.75 * dMid.g + 0.35 * dFine.r));
  float flat_ = smoothstep(1.04 - uWear * 0.5, 1.14 - uWear * 0.42, dMid.b * (0.55 + 0.6 * dBig.a) + dFine.b * 0.35 * uWear);
  float w = clamp(max(edge, flat_ * 0.85), 0.0, 1.0) * uWearable;

  // uneven finish: tone and roughness drift, darker / glossier where it has been handled
  float tone = 1.0 + (dBig.a - 0.5) * 0.22 * uVar + (dMid.g - 0.5) * 0.12 * uVar + (vWear.b - 0.5) * 0.06;
  diffuseColor.rgb = mix(diffuseColor.rgb * tone, uWearColor * (0.85 + 0.3 * dFine.r), w);
  metalnessFactor = mix(metalnessFactor, uWearMetal, w);
  float handled = smoothstep(0.45, 0.8, dBig.g) * (0.25 + 0.75 * uWear);
  roughnessFactor = mix(roughnessFactor * (1.0 + (dMid.g - 0.5) * 0.5 * uVar - handled * 0.22 * uVar), uWearRough * (0.8 + 0.5 * dMid.g), w);
  // machined / brushed metal: fine streaks running along the bore break up the highlight
  float streak = texture2D(uDetail, vec2(vObjPos.z * 3.0 + vWear.b, (vObjPos.x + vObjPos.y) * 150.0)).g
               + texture2D(uDetail, vec2(vObjPos.z * 9.0, (vObjPos.x - vObjPos.y) * 420.0)).r - 1.0;
  roughnessFactor *= 1.0 + streak * uStreak;
  // edges and tight curves are burnished by handling: they catch the light before the flats do.
  // curvature = change of normal per metre, so it is the same at any distance.
  float curv = length(fwidth(normalize(vObjN))) / max(1e-5, length(fwidth(vObjPos)));
  float edgeK = smoothstep(90.0, 520.0, curv);
  roughnessFactor *= 1.0 - edgeK * (0.22 + 0.25 * uWear);
  diffuseColor.rgb *= 1.0 + edgeK * 0.22 * (1.0 - w);
  // grime from scanned overlays: fine scratches, fingerprints where the weapon is handled, wiped smears
  if (uGrime > 0.0) {
    vec4 ovA = triD2(uOverlay, vObjPos + vWear.b * 0.7, tw, 5.0);
    vec4 ovB = triD2(uOverlay, vObjPos + vWear.b * 1.3, tw, 2.6);
    float used = 0.25 + 0.75 * uWear;
    float prints = smoothstep(0.42, 0.9, ovA.g) * smoothstep(0.4, 0.75, dBig.g) * used * uGrime * (1.0 - w);
    float scr = ovA.r * smoothstep(0.05, 0.7, uWear) * uGrime;
    float smear = (ovB.b - 0.25) * used * uGrime;
    roughnessFactor = mix(roughnessFactor, 0.2, prints * 0.6);
    diffuseColor.rgb *= 1.0 - prints * 0.14;
    roughnessFactor *= 1.0 - scr * 0.5;
    diffuseColor.rgb += scr * 0.035;
    roughnessFactor *= 1.0 + smear * 0.55;
  }
  roughnessFactor = clamp(roughnessFactor, 0.05, 1.0);

  // micro-surface bump from the fine grain (3 taps, like a height map)
  vec3 sp = -vViewPosition;
  vec3 dpx = dFdx(vObjPos), dpy = dFdy(vObjPos);
  float h0 = dFine.r;
  float hx = triD(vObjPos + dpx, tw, uGrain).r, hy = triD(vObjPos + dpy, tw, uGrain).r;
  vec3 dsx = dFdx(sp), dsy = dFdy(sp);
  vec3 r1 = cross(dsy, normal), r2 = cross(normal, dsx);
  float det = dot(dsx, r1);
  float amp = uBump * (1.0 - 0.7 * w);
  vec3 grad = sign(det) * ((hx - h0) * amp * r1 + (hy - h0) * amp * r2);
  normal = normalize(abs(det) * normal - grad);
}
`;

/** Adds the detail layer to a standard material. Safe to call on clones (parameters live in userData). */
export function applyDetail<T extends THREE.MeshStandardMaterial>(mat: T, p: DetailParams): T {
  mat.userData.detail = p;
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, {
      uDetail: { value: detailTexture() }, uWear: WEAR,
      uGrain: { value: p.grain }, uBump: { value: p.bump }, uWearable: { value: p.wearable },
      uWearColor: { value: new THREE.Color(p.wearColor) }, uWearMetal: { value: p.wearMetal }, uWearRough: { value: p.wearRough },
      uScanN: scan(p.scan ?? 'none').n, uScanR: scan(p.scan ?? 'none').r, uScanC: scan(p.scan ?? 'none').c, uScanScale: scan(p.scan ?? 'none').scale,
      uScanK: { value: new THREE.Vector2(...(p.scan ? p.scanK ?? [0.6, 0.6] : [0, 0])) }, uOverlay: OVERLAY, uGrime: { value: p.grime ?? 0 },
      uCamo: p.camo ? CAMO.type : NO_CAMO, uCamoA: CAMO.a, uCamoB: CAMO.b, uCamoC: CAMO.c, uCamoD: CAMO.d,
      uVar: { value: p.variation }, uStreak: { value: p.streak ?? 0 }, uWood: p.wood ? { value: 1 } : p.furniture ? FURNITURE_WOOD : { value: 0 },
    });
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\n' + VERT_DECL)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERT_MAIN);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\n' + FRAG_DECL)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + FRAG_MAIN);
  };
  mat.customProgramCacheKey = () => 'weapon-detail-v6';
  mat.needsUpdate = true;
  return mat;
}

/** Clone that keeps the detail layer (Material.clone drops onBeforeCompile). */
export function cloneDetailed<T extends THREE.MeshStandardMaterial>(base: T): T {
  const c = base.clone() as T;
  if (base.userData.detail) applyDetail(c, base.userData.detail as DetailParams);
  return c;
}

/** Moves a geometry's baked COLOR_0 into the `wear` attribute the shader reads. */
export function adoptWearAttribute(geo: THREE.BufferGeometry): void {
  const col = geo.getAttribute('color');
  if (col) { geo.setAttribute('wear', col); geo.deleteAttribute('color'); }
  else if (!geo.getAttribute('wear')) {
    const n = geo.getAttribute('position').count;
    geo.setAttribute('wear', new THREE.BufferAttribute(new Float32Array(n * 4).fill(0).map((_, i) => (i % 4 === 2 ? 0.5 : i % 4 === 3 ? 1 : 0)), 4));
  }
}
