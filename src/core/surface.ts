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

export interface DetailParams {
  grain: number;       // triplanar scale of the fine grain, tiles per metre
  bump: number;        // grain height in metres
  wearable: number;    // 0..1 how much the finish can wear through
  wearColor: number;   // what shows underneath
  wearMetal: number;
  wearRough: number;
  variation: number;   // roughness / tone variation strength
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
varying vec3 vObjPos; varying vec3 vObjN; varying vec4 vWear;
`;
const VERT_MAIN = /* glsl */`
vObjPos = position; vObjN = normal; vWear = wear;
`;
const FRAG_DECL = /* glsl */`
uniform sampler2D uDetail;
uniform float uWear, uGrain, uBump, uWearable, uWearMetal, uWearRough, uVar;
uniform vec3 uWearColor;
varying vec3 vObjPos; varying vec3 vObjN; varying vec4 vWear;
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
      uVar: { value: p.variation },
    });
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\n' + VERT_DECL)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERT_MAIN);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\n' + FRAG_DECL)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + FRAG_MAIN);
  };
  mat.customProgramCacheKey = () => 'weapon-detail-v1';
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
