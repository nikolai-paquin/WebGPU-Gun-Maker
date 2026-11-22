import * as THREE from 'three';

/**
 * Pooled smoke / gas particles for muzzle blast, lingering smoke, port venting and barrel heat wisps.
 * One THREE.Points draw call; each particle is a soft, noise-broken puff that expands, slows, rises and fades.
 * Rendered in the world scene so smoke stays where it was made while the shooter moves on.
 */
export interface Puff {
  size: number;     // starting diameter, metres
  grow: number;     // diameter growth, metres per second (eases off over the particle's life)
  life: number;     // seconds
  alpha: number;    // peak opacity
  drag?: number;    // velocity damping per second (default 3)
  rise?: number;    // upward acceleration, m/s^2 (default 0.35)
  shade?: number;   // 0 dark .. 1 light (default 1)
}

function noiseTexture(): THREE.CanvasTexture {
  const n = 128;
  const cv = document.createElement('canvas'); cv.width = cv.height = n;
  const c = cv.getContext('2d')!;
  c.fillStyle = '#000'; c.fillRect(0, 0, n, n);
  // overlapping soft blobs give a wispy, uneven puff once masked by the radial falloff
  for (let i = 0; i < 46; i++) {
    const x = n * (0.18 + Math.random() * 0.64), y = n * (0.18 + Math.random() * 0.64), r = n * (0.07 + Math.random() * 0.2);
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    const a = 0.1 + Math.random() * 0.25;
    g.addColorStop(0, `rgba(255,255,255,${a})`); g.addColorStop(1, 'rgba(255,255,255,0)');
    c.fillStyle = g; c.fillRect(0, 0, n, n);
  }
  const t = new THREE.CanvasTexture(cv);
  t.minFilter = THREE.LinearFilter;
  return t;
}

export class Smoke {
  points: THREE.Points;
  private max: number;
  private pos: Float32Array; private data: Float32Array;   // data: size, alpha, rotation, shade
  private vel: Float32Array; private life: Float32Array; private maxLife: Float32Array;
  private grow: Float32Array; private peak: Float32Array; private drag: Float32Array; private rise: Float32Array;
  private next = 0;
  private geo = new THREE.BufferGeometry();
  private mat: THREE.ShaderMaterial;
  wind = new THREE.Vector3(0.35, 0, 0.12);

  constructor(scene: THREE.Scene, max = 600) {
    this.max = max;
    this.pos = new Float32Array(max * 3); this.data = new Float32Array(max * 4);
    this.vel = new Float32Array(max * 3); this.life = new Float32Array(max); this.maxLife = new Float32Array(max).fill(1);
    this.grow = new Float32Array(max); this.peak = new Float32Array(max); this.drag = new Float32Array(max); this.rise = new Float32Array(max);
    this.geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    this.geo.setAttribute('data', new THREE.BufferAttribute(this.data, 4));
    this.mat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false,
      uniforms: { uTex: { value: noiseTexture() }, uScale: { value: 600 }, uLight: { value: new THREE.Color(0.8, 0.8, 0.8) } },
      vertexShader: /* glsl */`
        attribute vec4 data; uniform float uScale; varying float vAlpha; varying float vRot; varying float vShade;
        void main() {
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          gl_Position = projectionMatrix * mv;
          gl_PointSize = data.x * uScale / max(0.05, -mv.z);
          // fade out when a puff is right against the camera so it never fills the screen
          vAlpha = data.y * smoothstep(0.05, 0.45, -mv.z); vRot = data.z; vShade = data.w;
        }`,
      fragmentShader: /* glsl */`
        uniform sampler2D uTex; uniform vec3 uLight; varying float vAlpha; varying float vRot; varying float vShade;
        void main() {
          vec2 p = gl_PointCoord - 0.5;
          float c = cos(vRot), s = sin(vRot);
          vec2 uv = vec2(c * p.x - s * p.y, s * p.x + c * p.y) + 0.5;
          float soft = smoothstep(0.5, 0.08, length(p));
          float a = soft * (0.35 + 1.5 * texture2D(uTex, uv).r) * vAlpha;
          if (a < 0.003) discard;
          gl_FragColor = vec4(uLight * vShade, a);
        }`,
    });
    this.points = new THREE.Points(this.geo, this.mat);
    this.points.frustumCulled = false;
    this.points.renderOrder = 5;
    scene.add(this.points);
  }

  emit(p: THREE.Vector3, v: THREE.Vector3, o: Puff): void {
    const i = this.next; this.next = (this.next + 1) % this.max;
    this.pos.set([p.x, p.y, p.z], i * 3);
    this.vel.set([v.x, v.y, v.z], i * 3);
    this.life[i] = this.maxLife[i] = o.life;
    this.grow[i] = o.grow; this.peak[i] = o.alpha; this.drag[i] = o.drag ?? 3; this.rise[i] = o.rise ?? 0.35;
    this.data.set([o.size, 0, Math.random() * 6.283, o.shade ?? 1], i * 4);
  }

  /** `scale` = viewport height in device pixels / (2 tan(fov/2)), so sizes stay in metres. */
  update(dt: number, scale: number, light: number): void {
    this.mat.uniforms.uScale.value = scale;
    (this.mat.uniforms.uLight.value as THREE.Color).setScalar(light);
    for (let i = 0; i < this.max; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt;
      const j = i * 3, k = i * 4;
      if (this.life[i] <= 0) { this.data[k + 1] = 0; continue; }
      const t = 1 - this.life[i] / this.maxLife[i];
      const d = Math.exp(-this.drag[i] * dt);
      // blast slows quickly, then the puff drifts with the wind and rises
      this.vel[j] = this.vel[j] * d + this.wind.x * (1 - d);
      this.vel[j + 1] = this.vel[j + 1] * d + this.rise[i] * dt;
      this.vel[j + 2] = this.vel[j + 2] * d + this.wind.z * (1 - d);
      this.pos[j] += this.vel[j] * dt; this.pos[j + 1] += this.vel[j + 1] * dt; this.pos[j + 2] += this.vel[j + 2] * dt;
      this.data[k] += this.grow[i] * dt * (1 - 0.6 * t);
      this.data[k + 1] = this.peak[i] * Math.min(1, t * 14) * Math.pow(1 - t, 1.4);
      this.data[k + 2] += dt * 0.25;
    }
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.data.needsUpdate = true;
  }

  dispose(): void { this.points.removeFromParent(); this.geo.dispose(); this.mat.dispose(); }
}

/** Damped spring: kick it with an impulse and it overshoots and settles. The basis of non-stiff weapon motion. */
export class Spring {
  x = 0; v = 0;
  constructor(public k: number, public c: number) {}
  kick(impulse: number): void { this.v += impulse; }
  step(dt: number): number {
    const n = dt > 0.012 ? 2 : 1, h = dt / n;
    for (let i = 0; i < n; i++) { this.v += (-this.k * this.x - this.c * this.v) * h; this.x += this.v * h; }
    return this.x;
  }
}
