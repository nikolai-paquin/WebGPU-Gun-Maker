import * as THREE from 'three';
import { skyBackground } from '../core/environment';

export interface HitResult { label: string; steel: boolean; size: number; damageDealt: number; critical: boolean; down: boolean }

export interface Target {
  /** Meshes that can be hit; each has userData.target = this. */
  meshes: THREE.Mesh[];
  hit(mesh: THREE.Mesh, worldPoint: THREE.Vector3, damage: number): HitResult;
  update(dt: number, t: number): void;
}

function canvasTex(w: number, h: number, draw: (c: CanvasRenderingContext2D) => void): THREE.CanvasTexture {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  draw(cv.getContext('2d')!);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

const steelMat = new THREE.MeshStandardMaterial({ color: 0xe9e9e6, metalness: 0.5, roughness: 0.55 });
const gongMat = new THREE.MeshStandardMaterial({ color: 0xe2581f, metalness: 0.4, roughness: 0.55 });
const frameMat = new THREE.MeshStandardMaterial({ color: 0x22252a, metalness: 0.7, roughness: 0.5 });

function box(w: number, h: number, d: number, mat: THREE.Material, x = 0, y = 0, z = 0): THREE.Mesh {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

/** Hanging steel plate that rings and swings. */
class Gong implements Target {
  meshes: THREE.Mesh[] = [];
  private pivot = new THREE.Group();
  private angle = 0; private vel = 0; private flash = 0;
  private mat: THREE.MeshStandardMaterial;
  constructor(scene: THREE.Scene, x: number, z: number, private r: number, big = false) {
    const top = 1.25 + r + 0.25;
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.add(box(0.04, top, 0.04, frameMat, -r - 0.12, top / 2, 0), box(0.04, top, 0.04, frameMat, r + 0.12, top / 2, 0), box(2 * r + 0.3, 0.04, 0.04, frameMat, 0, top, 0));
    this.pivot.position.set(0, top, 0);
    this.mat = (big ? gongMat : steelMat).clone();
    const geo = new THREE.CylinderGeometry(r, r, 0.014, 40);
    geo.rotateX(Math.PI / 2);
    const plate = new THREE.Mesh(geo, this.mat);
    plate.position.y = -r - 0.22;
    plate.castShadow = true; plate.receiveShadow = true;
    plate.userData.target = this;
    this.pivot.add(plate, box(0.008, 0.24, 0.008, frameMat, -r * 0.5, -0.12, 0), box(0.008, 0.24, 0.008, frameMat, r * 0.5, -0.12, 0));
    g.add(this.pivot);
    scene.add(g);
    this.meshes.push(plate);
  }
  hit(_m: THREE.Mesh, _p: THREE.Vector3, damage: number): HitResult {
    this.vel -= 1.5 + damage * 0.06;
    this.flash = 1;
    return { label: 'Steel', steel: true, size: this.r / 0.15, damageDealt: damage, critical: false, down: false };
  }
  update(dt: number): void {
    this.vel += (-this.angle * 30 - this.vel * 1.2) * dt;
    this.angle += this.vel * dt;
    this.pivot.rotation.x = this.angle;
    this.flash = Math.max(0, this.flash - dt * 6);
    this.mat.emissive.setRGB(this.flash * 0.5, this.flash * 0.4, this.flash * 0.3);
  }
}

/** A rack of small plates that fall when hit and reset once all are down. */
class PlateRack implements Target {
  meshes: THREE.Mesh[] = [];
  private plates: { pivot: THREE.Group; down: boolean; a: number }[] = [];
  private resetIn = -1;
  constructor(scene: THREE.Scene, x: number, z: number, n = 6) {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    const w = n * 0.32;
    g.add(box(w + 0.2, 0.05, 0.08, frameMat, 0, 1.1, 0), box(0.05, 1.1, 0.05, frameMat, -w / 2, 0.55, 0), box(0.05, 1.1, 0.05, frameMat, w / 2, 0.55, 0));
    for (let i = 0; i < n; i++) {
      const pivot = new THREE.Group();
      pivot.position.set(-w / 2 + 0.16 + i * 0.32, 1.125, -0.02);
      const geo = new THREE.CylinderGeometry(0.1, 0.1, 0.012, 28);
      geo.rotateX(Math.PI / 2);
      const p = new THREE.Mesh(geo, steelMat);
      p.position.y = 0.16;
      p.castShadow = true;
      p.userData.target = this; p.userData.index = i;
      pivot.add(p, box(0.02, 0.08, 0.01, frameMat, 0, 0.03, 0));
      g.add(pivot);
      this.plates.push({ pivot, down: false, a: 0 });
      this.meshes.push(p);
    }
    scene.add(g);
  }
  hit(m: THREE.Mesh, _p: THREE.Vector3, damage: number): HitResult {
    const pl = this.plates[m.userData.index];
    const was = pl.down;
    pl.down = true;
    if (this.plates.every(p => p.down) && this.resetIn < 0) this.resetIn = 1.6;
    return { label: 'Plate', steel: true, size: 0.7, damageDealt: damage, critical: false, down: !was };
  }
  update(dt: number): void {
    if (this.resetIn >= 0) { this.resetIn -= dt; if (this.resetIn < 0) this.plates.forEach(p => { p.down = false; }); }
    for (const p of this.plates) {
      const goal = p.down ? -Math.PI / 2 : 0;
      p.a += (goal - p.a) * Math.min(1, dt * (p.down ? 14 : 5));
      p.pivot.rotation.x = p.a;
    }
  }
}

let boardTex: THREE.CanvasTexture | null = null;
function boardTexture(): THREE.CanvasTexture {
  boardTex ??= canvasTex(256, 512, c => {
    c.fillStyle = '#d9d4c7'; c.fillRect(0, 0, 256, 512);
    c.strokeStyle = '#3a3a3a'; c.lineWidth = 2;
    for (const r of [34, 68, 102, 150]) { c.beginPath(); c.ellipse(128, 250, r, r * 1.25, 0, 0, Math.PI * 2); c.stroke(); }
    c.fillStyle = '#e2581f'; c.beginPath(); c.ellipse(128, 250, 12, 15, 0, 0, Math.PI * 2); c.fill();
    c.fillStyle = '#3a3a3a'; c.font = '600 20px sans-serif'; c.textAlign = 'center';
    c.fillText('X', 128, 190); c.fillText('9', 128, 150); c.fillText('8', 128, 108);
  });
  return boardTex;
}

/** Silhouette board with hit points; falls when depleted, then resets. Optionally slides side to side. */
class Board implements Target {
  meshes: THREE.Mesh[] = [];
  private g = new THREE.Group();
  private hp = 100; private a = 0; private downFor = 0;
  private torso: THREE.Mesh; private head: THREE.Mesh;
  constructor(scene: THREE.Scene, private x: number, z: number, private move = 0, private speed = 0.5) {
    const mat = new THREE.MeshStandardMaterial({ map: boardTexture(), roughness: 0.9 });
    const plain = new THREE.MeshStandardMaterial({ color: 0xd9d4c7, roughness: 0.9 });
    this.torso = box(0.46, 0.78, 0.02, mat, 0, 1.12, 0);
    this.head = box(0.2, 0.24, 0.02, plain, 0, 1.63, 0);
    this.torso.userData.target = this; this.head.userData.target = this;
    this.g.add(this.torso, this.head, box(0.05, 0.75, 0.03, frameMat, 0, 0.37, -0.02));
    this.g.position.set(x, 0, z);
    scene.add(this.g);
    if (move) scene.add(box(move * 2 + 1, 0.04, 0.1, frameMat, x, 0.02, z));
    this.meshes.push(this.torso, this.head);
  }
  hit(m: THREE.Mesh, p: THREE.Vector3, damage: number): HitResult {
    if (this.downFor > 0) return { label: 'Board', steel: false, size: 1, damageDealt: 0, critical: false, down: false };
    const local = this.torso.worldToLocal(p.clone());
    const head = m === this.head;
    const bull = !head && Math.hypot(local.x, local.y) < 0.06;
    const dealt = damage * (head ? 2 : bull ? 1.5 : 1);
    this.hp -= dealt;
    const down = this.hp <= 0;
    if (down) this.downFor = 2.5;
    return { label: head ? 'Head' : bull ? 'Bullseye' : 'Board', steel: false, size: 1, damageDealt: dealt, critical: head || bull, down };
  }
  update(dt: number, t: number): void {
    if (this.move) this.g.position.x = this.x + Math.sin(t * this.speed) * this.move;
    if (this.downFor > 0) {
      this.downFor -= dt;
      if (this.downFor <= 0) {
        this.hp = 100;
        for (const m of this.meshes) for (const c of [...m.children]) if (c.userData.decal) { c.visible = false; c.removeFromParent(); }
      }
    }
    const goal = this.downFor > 0 ? -Math.PI / 2 + 0.05 : 0;
    this.a += (goal - this.a) * Math.min(1, dt * 9);
    this.g.rotation.x = this.a;
  }
}

function sign(scene: THREE.Scene, text: string, x: number, z: number): void {
  const tex = canvasTex(256, 128, c => {
    c.fillStyle = '#15171a'; c.fillRect(0, 0, 256, 128);
    c.fillStyle = '#e8e9eb'; c.font = '500 64px ui-sans-serif, -apple-system, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
    c.fillText(text, 128, 68);
  });
  const board = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.45), new THREE.MeshBasicMaterial({ map: tex }));
  board.position.set(x, 2.3, z);
  scene.add(board, box(0.05, 2.1, 0.05, frameMat, x, 1.05, z - 0.03));
}

export interface World {
  hittables: THREE.Object3D[];
  targets: Target[];
  update(dt: number, t: number): void;
  setNight(on: boolean): void;
}

export function createWorld(scene: THREE.Scene): World {
  const day = new THREE.Color(0xa9b7c2), night = new THREE.Color(0x07090c);
  scene.background = day.clone();
  scene.fog = new THREE.Fog(day.clone(), 60, 260);

  // sky dome: horizon matches the fog colour, deepening toward the zenith
  const skyGeo = new THREE.SphereGeometry(520, 24, 12);
  const cols: number[] = [];
  const zen = new THREE.Color(0x4f6f93), tmpC = new THREE.Color();
  const sp = skyGeo.attributes.position;
  for (let i = 0; i < sp.count; i++) {
    tmpC.copy(day).lerp(zen, Math.pow(Math.max(0, sp.getY(i) / 520), 0.55));
    cols.push(tmpC.r, tmpC.g, tmpC.b);
  }
  skyGeo.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  const skyMat = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false });
  const sky = new THREE.Mesh(skyGeo, skyMat);
  sky.renderOrder = -1;
  scene.add(sky);

  const hemi = new THREE.HemisphereLight(0xdfe8f0, 0x5a554d, 1.3);
  const sun = new THREE.DirectionalLight(0xfff1dd, 2.4);
  sun.position.set(-30, 50, 25);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  const sc = sun.shadow.camera;
  sc.left = -40; sc.right = 40; sc.top = 20; sc.bottom = -110; sc.near = 1; sc.far = 200;
  sun.target.position.set(0, 0, -20);
  sun.shadow.bias = -0.0005;
  scene.add(hemi, sun, sun.target);

  const groundTex = canvasTex(512, 512, c => {
    c.fillStyle = '#7d7f80'; c.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 9000; i++) {
      const v = 105 + Math.random() * 50;
      c.fillStyle = `rgba(${v},${v},${v + 2},${0.12 + Math.random() * 0.2})`;
      c.fillRect(Math.random() * 512, Math.random() * 512, 1 + Math.random() * 2.5, 1 + Math.random() * 2.5);
    }
    c.strokeStyle = 'rgba(40,40,42,0.55)'; c.lineWidth = 2; c.strokeRect(0, 0, 512, 512);
  });
  groundTex.wrapS = groundTex.wrapT = THREE.RepeatWrapping;
  groundTex.repeat.set(100, 100);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ map: groundTex, roughness: 0.95 }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);

  const hittables: THREE.Object3D[] = [ground];
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x55585c, roughness: 0.9 });
  const berm = new THREE.MeshStandardMaterial({ color: 0x5d5446, roughness: 1 });
  for (const m of [
    box(44, 9, 6, berm, 0, 4.5, -118), box(1, 3.2, 130, wallMat, -18, 1.6, -52), box(1, 3.2, 130, wallMat, 18, 1.6, -52),
    box(37, 3.2, 1, wallMat, 0, 1.6, 12.5),
  ]) { scene.add(m); hittables.push(m); }

  // firing line: paint, lane dividers, bench
  const paint = new THREE.MeshStandardMaterial({ color: 0xe2581f, roughness: 0.8 });
  const line = box(34, 0.004, 0.12, paint, 0, 0.003, 0); line.castShadow = false; scene.add(line);
  const laneMat = new THREE.MeshStandardMaterial({ color: 0xd8d8d4, roughness: 0.8 });
  for (let x = -12; x <= 12; x += 6) { const l = box(0.06, 0.004, 104, laneMat, x, 0.003, -52); l.castShadow = false; scene.add(l); }
  const benchMat = new THREE.MeshStandardMaterial({ color: 0x2a2d31, roughness: 0.7, metalness: 0.3 });
  for (const x of [-9, -3, 3, 9]) {
    const top = box(1.6, 0.05, 0.6, benchMat, x, 0.95, 0.7);
    scene.add(top, box(0.05, 0.95, 0.5, benchMat, x - 0.7, 0.475, 0.7), box(0.05, 0.95, 0.5, benchMat, x + 0.7, 0.475, 0.7));
    hittables.push(top);
  }
  for (const d of [10, 25, 50, 75, 100]) { sign(scene, d + ' m', -16.5, -d); sign(scene, d + ' m', 16.5, -d); }

  const targets: Target[] = [
    new Board(scene, -3, -10), new Board(scene, 0, -10), new Board(scene, 3, -10),
    new PlateRack(scene, 8, -15),
    new Gong(scene, -9, -15, 0.15), new Gong(scene, -7.5, -15, 0.1),
    new Board(scene, -6, -25), new Board(scene, 6, -25), new Gong(scene, -2, -25, 0.15), new Gong(scene, 2, -25, 0.2),
    new Board(scene, 0, -35, 7, 0.45),
    new Gong(scene, -8, -50, 0.2), new Gong(scene, -3, -50, 0.25), new Board(scene, 3, -50), new Gong(scene, 8, -50, 0.15),
    new Board(scene, 0, -62, 9, 0.7),
    new Gong(scene, -5, -75, 0.25), new Gong(scene, 0, -75, 0.3), new Gong(scene, 5, -75, 0.2),
    new Gong(scene, -6, -100, 0.3), new Gong(scene, 0, -100, 0.45, true), new Gong(scene, 6, -100, 0.3),
  ];
  for (const t of targets) hittables.push(...t.meshes);

  // real sky: use the HDRI as the visible background and line the sun (and its shadows) up with the sun in it
  const real = skyBackground();
  if (real) {
    sky.visible = false;
    scene.background = real.background;
    scene.backgroundIntensity = 1;
    const hc = real.horizon.clone().multiplyScalar(0.8);
    (scene.fog as THREE.Fog).color.copy(hc);
    (scene.fog as THREE.Fog).near = 120; (scene.fog as THREE.Fog).far = 520;
    sun.position.copy(real.sunDir).multiplyScalar(90).add(new THREE.Vector3(0, 0, -40));
    sun.target.position.set(0, 0, -40);
    const c = sun.shadow.camera;
    c.left = -70; c.right = 70; c.top = 70; c.bottom = -70; c.near = 1; c.far = 260;
    c.updateProjectionMatrix();
    sun.intensity = 2.0;
    hemi.intensity = 0.35;
  }
  const dayFog = (scene.fog as THREE.Fog).color.clone();

  return {
    hittables, targets,
    update(dt, t) { for (const tg of targets) tg.update(dt, t); },
    setNight(on) {
      if (real) scene.backgroundIntensity = on ? 0.02 : 1; else (scene.background as THREE.Color).copy(on ? night : day);
      (scene.fog as THREE.Fog).color.copy(on ? night : dayFog);
      skyMat.color.setScalar(on ? 0.05 : 1);
      hemi.intensity = on ? 0.07 : real ? 0.35 : 1.3;
      sun.intensity = on ? 0.05 : real ? 2.0 : 2.4;
    },
  };
}
