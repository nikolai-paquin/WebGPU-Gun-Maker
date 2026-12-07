import * as THREE from 'three';
import { makeSkyEnvironment } from '../core/environment';
import { addFinish, aoPass, bloomPass, makeComposer, RenderPass } from '../core/post';
import { currentBuild } from '../core/store';
import { Weapon } from '../core/weapon';
import { Animator, makeClips } from '../range/anim';
import { Sfx } from '../range/audio';
import { createHands } from '../range/hands';
import { Smoke, Spring } from '../range/smoke';
import { createWorld, type Target } from '../range/world';
import { fill, go, h, kind as heading, stat, watchSize, type Shell } from '../ui';

const rad = THREE.MathUtils.degToRad;
const lerp = THREE.MathUtils.lerp;
const smooth = (a: number, b: number, x: number) => THREE.MathUtils.smoothstep(x, a, b);
const BASE_FOV = 72, VM_FOV = 54;

function radialTexture(stops: [number, string][], spikes = 0): THREE.CanvasTexture {
  const cv = document.createElement('canvas'); cv.width = cv.height = 128;
  const c = cv.getContext('2d')!;
  const g = c.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [o, col] of stops) g.addColorStop(o, col);
  c.fillStyle = g; c.fillRect(0, 0, 128, 128);
  if (spikes) {
    c.globalCompositeOperation = 'destination-in';
    c.beginPath();
    for (let i = 0; i < spikes * 2; i++) {
      const a = (i / (spikes * 2)) * Math.PI * 2, r = i % 2 ? 22 + Math.random() * 10 : 64;
      c.lineTo(64 + Math.cos(a) * r, 64 + Math.sin(a) * r);
    }
    c.closePath(); c.fill();
  }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const RETICLES: Record<string, string> = {
  dot: '<svg width="40" height="40" viewBox="-20 -20 40 40"><circle r="2.2" fill="#ff2a1a"/><circle r="5" fill="#ff2a1a" opacity=".25"/></svg>',
  circle: '<svg width="80" height="80" viewBox="-40 -40 80 80"><circle r="1.8" fill="#ff2a1a"/><circle r="26" fill="none" stroke="#ff2a1a" stroke-width="1.6" opacity=".85"/><path d="M0-30V-22M0 30V22M-30 0H-22M30 0H22" stroke="#ff2a1a" stroke-width="1.6"/></svg>',
  chevron: '<svg width="40" height="40" viewBox="-20 -20 40 40"><path d="M-8 9 0 0 8 9" fill="none" stroke="#ff2a1a" stroke-width="2.4" stroke-linejoin="miter"/></svg>',
};
const SCOPES: Record<string, string> = {
  cross: '<path d="M-50 0H-6M6 0H50M0 6V50" stroke="#000" stroke-width=".45"/><path d="M-50 0H-22M22 0H50M0 22V50" stroke="#000" stroke-width="1.3"/><circle r=".7" fill="#ff2a1a"/>',
  mildot: '<path d="M-50 0H50M0-50V50" stroke="#000" stroke-width=".3"/><path d="M-50 0H-26M26 0H50M0 26V50" stroke="#000" stroke-width="1.4"/>' +
    [-20, -15, -10, -5, 5, 10, 15, 20].map(v => `<circle cx="${v}" r=".6"/><circle cy="${v}" r=".6"/>`).join(''),
  chevron: '<path d="M-5 6 0 0 5 6" fill="none" stroke="#ff2a1a" stroke-width=".9"/><path d="M0 8V40M-50 0H-14M14 0H50" stroke="#000" stroke-width=".5"/><path d="M-3 14H3M-4 20H4M-5 26H5" stroke="#000" stroke-width=".4"/>',
};

export function mountRange(shell: Shell): () => void {
  const el = shell.stage;
  // ------------------------------------------------------------------ renderer / scenes
  const renderer = new THREE.WebGLRenderer({ antialias: false });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.autoClear = false;
  el.append(renderer.domElement);
  const canvas = renderer.domElement;

  const scene = new THREE.Scene();
  const world = createWorld(scene);
  const camera = new THREE.PerspectiveCamera(BASE_FOV, 1, 0.05, 600);
  camera.rotation.order = 'YXZ';
  scene.add(camera);

  const vmScene = new THREE.Scene();
  const env = makeSkyEnvironment(renderer);
  vmScene.environment = env;
  vmScene.environmentIntensity = 1.0;
  scene.environment = env;
  scene.environmentIntensity = 0.3;
  const vmCam = new THREE.PerspectiveCamera(VM_FOV, 1, 0.01, 10);
  const vmKey = new THREE.DirectionalLight(0xfff1dd, 2.6); vmKey.position.set(-0.6, 1.2, 0.6);
  // the weapon and hands shadow themselves (optic on the rail, hand on the handguard)
  vmKey.castShadow = true;
  vmKey.shadow.mapSize.set(2048, 2048);
  Object.assign(vmKey.shadow.camera, { left: -0.6, right: 0.6, top: 0.6, bottom: -0.6, near: 0.2, far: 4 });
  vmKey.shadow.bias = -0.0006; vmKey.shadow.normalBias = 0.004; vmKey.shadow.radius = 3;
  const vmFill = new THREE.DirectionalLight(0xbdd4ff, 0.7); vmFill.position.set(0.8, 0.2, 0.5);
  const flashLight = new THREE.PointLight(0xffc27a, 0, 3); flashLight.position.set(0.1, 0, -0.5);
  vmScene.add(vmKey, vmFill, flashLight);
  const vmRoot = new THREE.Group();
  vmScene.add(vmRoot);

  // ------------------------------------------------------------------ weapon
  const weapon = new Weapon(currentBuild());
  // (testing: window.__rangeStats overrides stats before the range reads them, e.g. to try a mechanic on any gun)
  const stats = Object.assign(weapon.stats, (window as any).__rangeStats ?? {});
  vmRoot.add(weapon.root);
  const recv = weapon.receiver;
  const cls = stats.weaponClass;
  const isMelee = cls === 'melee';
  const isPistol = cls === 'pistol' || cls === 'revolver' || isMelee;                       // one-handed frame, held out front
  const kind: 'pistol' | 'smg' | 'rifle' = isPistol ? 'pistol' : cls === 'smg' ? 'smg' : 'rifle';
  const snd = ({ pistol: 'pistol', revolver: 'magnum', smg: 'smg', rifle: 'rifle', lmg: 'rifle', sniper: 'sniper', shotgun: 'shotgun', amr: 'heavy' } as Record<string, string>)[cls] ?? 'rifle';
  const power = ({ shotgun: 1.7, sniper: 1.5, amr: 2.4, lmg: 1.1, revolver: 1.35 } as Record<string, number>)[cls] ?? 1;   // blast, smoke and shake scale
  const manual = stats.action === 'pump' || stats.action === 'bolt' || stats.action === 'lever';
  // v4: weapons that throw no brass and make no powder flash
  const caseless = !!stats.beam || !!stats.projectile || isMelee;
  const quiet = !!stats.beam || ['bolt', 'flame', 'plasma'].includes(stats.projectile) || isMelee;
  const special = isMelee ? 'swing' : stats.beam ? (stats.charge > 0 ? 'rail' : 'energy')
    : ({ grenade: 'launcher', rocket: 'rocket', bolt: 'bow', plasma: 'plasma', flame: 'flame' } as Record<string, string>)[stats.projectile] ?? '';             // shooter cycles the action after each shot
  const isRevolver = stats.action === 'revolver';
  const adsK = stats.pellets > 1 ? Math.max(stats.adsSpread, 0.75) : stats.adsSpread;
  const S = weapon.sightLocal();
  const M = weapon.muzzleLocal();
  const eyeD = isPistol ? 0.36 : THREE.MathUtils.clamp(stats.eyeRelief, 0.13, 0.22);
  // (a launcher rides on the shoulder, a rotary gun is slung low at the hip)
  const hipAt = cls === 'launcher' ? [0.1, -0.04, -0.2] : cls === 'minigun' ? [0.13, -0.17, -0.3] : isPistol ? [0.07, -0.075, -0.38] : [0.085, -0.082, -0.27];
  const hipPos = new THREE.Vector3(hipAt[0], hipAt[1], hipAt[2]).sub(S);   // closer and larger in view
  const adsPos = new THREE.Vector3(0, 0, -eyeD).sub(S);
  const scoped = stats.zoom >= 1.5;
  // a side sight on an offset mount: C rolls the weapon over to look through it instead of the main optic
  const side = weapon.sideSight();
  const ubLauncher = [...weapon.parts.values()].find(p => p.def.slot === 'underbarrel' && (p.def.props.launcher || /launcher/.test(p.def.id)));
  const sideRot = side ? new THREE.Vector3(side.pos.x, side.pos.y, 0).applyAxisAngle(new THREE.Vector3(0, 0, 1), side.roll) : null;
  const adsSide = side && sideRot ? new THREE.Vector3(-sideRot.x, -sideRot.y, -0.15 - side.pos.z) : adsPos;
  let canted = false, cantE = 0;
  const zoomEff = scoped ? stats.zoom : 1.25;
  const fireInterval = manual ? 0.05 : 60 / stats.fireRate;
  let mode = stats.modes[0];
  let jam: null | 'stovepipe' | 'doublefeed' = null;
  let ammo = stats.magSize;
  weapon.setAmmo(ammo);
  const mags = weapon.partsBySlot('magazine');

  // muzzle flash (in viewmodel space)
  const flashTex = radialTexture([[0, 'rgba(255,250,235,1)'], [0.25, 'rgba(255,200,110,.9)'], [0.6, 'rgba(255,120,30,.35)'], [1, 'rgba(255,90,0,0)']], 7);
  const flashMat = new THREE.MeshBasicMaterial({ map: flashTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
  const flash = new THREE.Group();
  const fScale = (kind === 'rifle' ? 0.2 : 0.14) * stats.flash * (0.6 + 0.4 * power);
  const fFace = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), flashMat);
  const fA = new THREE.Mesh(new THREE.PlaneGeometry(1, 1.8), flashMat); fA.rotation.set(-Math.PI / 2, 0, 0); fA.position.z = -0.7;
  const fB = fA.clone(); fB.rotation.set(-Math.PI / 2, Math.PI / 2, 0);
  flash.add(fFace, fA, fB);
  flash.position.copy(M);
  flash.visible = false;
  vmRoot.add(flash);

  // lasers and lights
  const dotTex = radialTexture([[0, 'rgba(255,255,255,1)'], [0.3, 'rgba(255,255,255,.8)'], [1, 'rgba(255,255,255,0)']]);
  const lasers = weapon.emitters().filter(e => e.part.def.props.laserColor).map(e => {
    const color = new THREE.Color(e.part.def.props.laserColor);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.0012, 0.0012, 1, 6, 1, true).rotateX(Math.PI / 2).translate(0, 0, 0.5),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.28, blending: THREE.AdditiveBlending, depthWrite: false }));
    const dot = new THREE.Sprite(new THREE.SpriteMaterial({ map: dotTex, color, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false }));
    scene.add(beam, dot);
    return { obj: e.obj, beam, dot };
  });
  const lights = weapon.emitters().filter(e => e.part.def.props.lumens).map(e => {
    const l = new THREE.SpotLight(0xfff2dc, 0, 90, 0.34, 0.55, 1.1);
    l.userData.power = e.part.def.props.lumens as number;
    scene.add(l, l.target);
    return { obj: e.part.fx.get('light') ?? e.obj, light: l };   // a combined unit has its lamp below the laser
  });
  let laserOn = true, lightOn = false, night = false;

  // ------------------------------------------------------------------ pooled world fx
  const decalMat = new THREE.MeshBasicMaterial({ color: 0x0b0b0b, polygonOffset: true, polygonOffsetFactor: -4 });
  const decalSteelMat = new THREE.MeshBasicMaterial({ color: 0x55585c, polygonOffset: true, polygonOffsetFactor: -4 });
  const decalGeo = new THREE.CircleGeometry(kind === 'rifle' ? 0.008 : 0.011, 10);
  const decals: THREE.Mesh[] = []; let decalI = 0;
  for (let i = 0; i < 220; i++) { const d = new THREE.Mesh(decalGeo, decalMat); d.userData.decal = true; d.visible = false; decals.push(d); }

  const puffTex = radialTexture([[0, 'rgba(255,255,255,.9)'], [1, 'rgba(255,255,255,0)']]);
  const puffs = Array.from({ length: 16 }, () => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puffTex, transparent: true, depthWrite: false }));
    s.visible = false; scene.add(s);
    return { s, life: 0, max: 1, spark: false };
  });
  let puffI = 0;
  const tracerGeo = new THREE.BoxGeometry(1, 1, 1).translate(0, 0, 0.5);
  const tracers = Array.from({ length: 8 }, () => {
    const m = new THREE.Mesh(tracerGeo, new THREE.MeshBasicMaterial({ color: 0xffd9a0, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    m.visible = false; scene.add(m);
    return { m, life: 0 };
  });
  let tracerI = 0;
  const caseDim = ({ shotgun: [0.0102, 0.068], amr: [0.0102, 0.099], sniper: [0.0059, 0.051], revolver: [0.0058, 0.033], lmg: [0.0048, 0.044] } as Record<string, number[]>)[cls]
    ?? (kind === 'rifle' ? [0.0048, 0.044] : [0.005, 0.019]);
  const caseGeo = new THREE.CylinderGeometry(caseDim[0], caseDim[0], caseDim[1], 10);
  const caseMat = cls === 'shotgun' ? new THREE.MeshStandardMaterial({ color: 0xa3261c, metalness: 0.1, roughness: 0.55 }) : new THREE.MeshStandardMaterial({ color: 0xc79a3a, metalness: 1, roughness: 0.3 });
  const casings = Array.from({ length: 28 }, () => {
    const m = new THREE.Mesh(caseGeo, caseMat); m.visible = false; m.castShadow = true; scene.add(m);
    return { m, v: new THREE.Vector3(), w: new THREE.Vector3(), life: 0 };
  });
  let caseI = 0;
  const muzzleLight = new THREE.PointLight(0xffc27a, 0, 14, 1.5);
  scene.add(muzzleLight);
  // a spent case caught in the ejection port (stovepipe malfunction)
  const stoveCase = new THREE.Mesh(caseGeo, caseMat);
  stoveCase.rotation.z = -0.5; stoveCase.position.set(0.004, 0.008, 0); stoveCase.visible = false;
  weapon.eject()?.add(stoveCase);

  // ------------------------------------------------------------------ hands
  weapon.root.updateWorldMatrix(true, true);
  const inRoot = (o: THREE.Object3D, x = 0, y = 0, z = 0) => weapon.root.worldToLocal(o.localToWorld(new THREE.Vector3(x, y, z)));
  const recvPart = weapon.parts.get('')!;
  const qId = new THREE.Quaternion();
  const basis = (x: number[], y: number[], z: number[]) => new THREE.Quaternion().setFromRotationMatrix(
    new THREE.Matrix4().makeBasis(new THREE.Vector3(...x), new THREE.Vector3(...y), new THREE.Vector3(...z)));
  const qUnder = basis([0, 1, 0], [0, 0, -1], [-1, 0, 0]);   // palm under a fore-aft bar, fingers up the far side
  const qOver = basis([0, -1, 0], [0, 0, -1], [1, 0, 0]);    // palm on top (racking)
  // firing hand
  let rOff: THREE.Vector3, rRot: THREE.Quaternion;
  const magSock = recvPart.sockets.get('magazine');
  const findFx = (name: string) => { for (const p of weapon.parts.values()) { const m = p.fx.get(name); if (m) return m; } return null; };
  const handR = findFx('hand_r'), handL = findFx('hand_l');
  if (handR) {
    rOff = inRoot(handR); rRot = handR.getWorldQuaternion(new THREE.Quaternion());
    // the rigged hand is posed for a pistol grip: on a straight stock wrist (raked 60 degrees and more) it would turn
    // inside out, so take no more than 35 degrees of the marker's rake
    const base = weapon.root.getWorldQuaternion(new THREE.Quaternion()), rel = base.clone().invert().multiply(rRot);
    const ang = 2 * Math.acos(Math.min(1, Math.abs(rel.w)));
    if (ang > 0.61 && !isMelee) rRot = base.clone().multiply(new THREE.Quaternion().slerp(rel, 0.61 / ang));
  }
  else if (isPistol && magSock) { rOff = inRoot(magSock, 0, -0.055, 0); rRot = magSock.getWorldQuaternion(new THREE.Quaternion()); }
  else {
    const g = weapon.partsBySlot('grip')[0]?.root ?? recvPart.sockets.get('grip');
    rOff = g ? inRoot(g, 0, -0.05, 0.036) : new THREE.Vector3(0, -0.08, 0.16);
    rRot = new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.3, 0, 0));
  }
  // A grip well behind the sight (a shotgun wrist, a rifle stock) would put the firing hand against the lens:
  // hold such a weapon further out, at the hip and when aiming.
  if (!isPistol) {
    const hz = hipPos.z + rOff.z, az = adsPos.z + rOff.z;
    if (hz > -0.2) hipPos.z -= hz + 0.2;
    if (az > -0.1) adsPos.z -= az + 0.1;
  }
  // support hand anchors, in weapon-root space
  const anchors: Record<string, { off: THREE.Vector3; rot: THREE.Quaternion; obj?: THREE.Object3D }> = {};
  let leftA = 0.02;   // half-width of whatever the support hand wraps
  const foregrip = [...weapon.parts.values()].find(p => /foregrip|handstop/.test(p.def.id));
  const hg = weapon.partsBySlot('handguard')[0];
  if (isPistol) anchors.support = { off: rOff.clone().add(new THREE.Vector3(-0.004, -0.014, -0.004)), rot: rRot };
  else if (foregrip) anchors.support = { off: inRoot(foregrip.root, 0, /handstop/.test(foregrip.def.id) ? 0.02 : 0.055, /handstop/.test(foregrip.def.id) ? 0.03 : 0), rot: /vertical|stubby/.test(foregrip.def.id) ? qId : qUnder };
  else if (handL) { leftA = 0.024; anchors.support = { off: new THREE.Vector3(), rot: qUnder, obj: handL }; }   // follows a pumping forend
  else if (hg) { const bb = hg.def.bbox; leftA = Math.min(0.028, Math.max(0.018, -bb.min[1] - 0.002)); anchors.support = { off: inRoot(hg.root, 0, 0, (bb.min[2] + bb.max[2]) / 2), rot: qUnder }; }
  else anchors.support = { off: magSock ? inRoot(magSock, 0, -0.03, -0.04) : new THREE.Vector3(0, -0.05, 0.02), rot: qId };
  const ejM = weapon.eject();
  const ejP = ejM ? inRoot(ejM) : new THREE.Vector3(0.02, 0, 0.08);
  anchors.bolt = { off: new THREE.Vector3(-Math.abs(ejP.x) - 0.018, ejP.y - 0.01, ejP.z), rot: qId };
  anchors.rack = isPistol ? { off: S.clone().add(new THREE.Vector3(0, 0.012, 0.03)), rot: qOver }
    : { off: new THREE.Vector3(0, recv.bbox.max[1] - 0.005, recv.bbox.max[2] - 0.05), rot: qOver };
  anchors.boltR = { off: new THREE.Vector3(Math.abs(ejP.x) + 0.035, ejP.y + 0.012, ejP.z + 0.035), rot: rRot };   // bolt handle, right side
  anchors.grip = { off: rOff, rot: rRot };
  anchors.port = stats.feed === 'tube'
    ? { off: new THREE.Vector3(0, recv.bbox.min[1] + 0.012, (recv.bbox.min[2] + recv.bbox.max[2]) / 2 - 0.02), rot: qUnder }
    : { off: magSock ? inRoot(magSock, 0, -0.02, 0) : new THREE.Vector3(0, -0.05, 0.05), rot: qUnder };   // loading port under the receiver
  anchors.magFallback = { off: magSock ? inRoot(magSock, 0, -0.06, 0) : new THREE.Vector3(0, -0.08, 0.05), rot: qId };
  const hands = createHands(vmScene, { a: isPistol ? 0.014 : 0.015, b: isPistol ? 0.024 : 0.021, trigger: true }, { a: isPistol ? 0.03 : leftA, b: isPistol ? 0.032 : leftA });
  const pouch = new THREE.Vector3(-0.2, -0.52, -0.12);
  const gunQ = new THREE.Quaternion(), lpA = new THREE.Vector3(), lpB = new THREE.Vector3(), lqA = new THREE.Quaternion(), lqB = new THREE.Quaternion();
  /** Position and orientation of a support-hand anchor in viewmodel space, this frame. */
  function anchor(name: string, p: THREE.Vector3, q: THREE.Quaternion): void {
    if (name === 'pouch') { p.copy(pouch); q.copy(gunQ); return; }
    if (name === 'mag' && mags[0]) { mags[0].holder.localToWorld(p.set(0, -0.075, 0)); mags[0].holder.getWorldQuaternion(q); return; }
    const a = anchors[name === 'mag' ? 'magFallback' : name] ?? anchors.support;
    if (a.obj) a.obj.localToWorld(p.copy(a.off)); else weapon.root.localToWorld(p.copy(a.off));
    q.copy(gunQ).multiply(a.rot);
  }

  // ------------------------------------------------------------------ HUD
  const cross = h('div', { class: 'cross' }, h('i', { class: 'l' }), h('i', { class: 'r' }), h('i', { class: 'u' }), h('i', { class: 'd' }), h('i', { class: 'c' }));
  const hitmark = h('div', { class: 'hitmark' });
  const reticle = h('div', { class: 'reticle' });
  const retFor = (r: string) => RETICLES[r] ?? (r === 'irons' ? '' : RETICLES.dot);
  let reticleSide = false;
  reticle.innerHTML = retFor(stats.reticle);
  const scope = h('div', { class: 'scope' });
  scope.innerHTML = `<svg viewBox="-50 -50 100 100">${SCOPES[stats.reticle] ?? SCOPES.cross}</svg>`;
  const ammoN = h('div', { class: 'n' });
  const ammoSub = h('div', { class: 'sub' });
  const readout = h('div', { class: 'readout' });
  const toast = h('div', { class: 'toast' });
  const K = (k: string, t: string) => h('span', {}, h('kbd', {}, k), ' ', t);
  const keys = h('div', { class: 'hudkeys' }, K('LMB', 'fire'), K('Q', 'aim'), K('R', 'reload'), stats.modes.length > 1 ? K('V', 'fire mode') : null,
    lasers.length ? K('L', 'laser') : null, lights.length ? K('F', 'light') : null, K('I', 'inspect'), K('E', 'melee'), K('J', 'jam'), K('N', 'night'), K('G', 'gunsmith'));
  const chargeBar = h('div', { class: 'chargebar' }, h('i', {}));
  const hud = h('div', { class: 'hud' }, chargeBar, scope, cross, reticle, hitmark, keys, readout, toast, h('div', { class: 'ammo' }, ammoN, ammoSub));
  const gate = h('div', { class: 'gate' }, h('div', { class: 'card' },
    h('p', { class: 'cap' }, 'Firing range'), h('h2', {}, recv.name), h('p', {}, 'Move the mouse to look. If it runs out of room, hold it near the edge of the view or use the arrow keys to keep turning.'),
    h('div', { class: 'actions' }, h('button', { class: 'button quiet', onclick: () => go('gunsmith') }, 'Back to gunsmith'), h('button', { class: 'button primary', onclick: () => start() }, 'Enter range'))));
  const key = (k: string, t: string) => h('div', {}, h('dt', {}, k), h('dd', {}, t));
  shell.list.append(heading('Controls'), h('dl', { class: 'keys' },
    key('W A S D', 'move'), key('Shift', 'sprint'), key('LMB', 'fire'), key('← →', 'turn'), key('Q', 'aim (toggle)'), key('⌥ / RMB', 'aim (hold)'), side ? key('C', 'side sight') : null, ubLauncher ? key('B', 'under-barrel launcher') : null, key('R', 'reload'), key('V', 'fire mode'),
    key('L', 'laser'), key('F', 'light'), key('N', 'night'), key('I', 'inspect'), key('E', 'melee'), key('J', 'force a jam'), key('H', 'hands'), key('G', 'holster'), key('P', 'post-processing'), key('Esc', 'pause')));
  fill(shell.label, h('div', { class: 'title' }, h('h1', {}, recv.name), h('span', {}, 'Firing range')),
    h('dl', { class: 'stats' }, stat('Parts', String(stats.partCount)), stat('Magazine', `${stats.magSize} rds`), stat('Rate', `${stats.fireRate} rpm`), stats.suppressed ? stat('Muzzle', 'suppressed') : null));
  el.append(hud, gate);

  let shots = 0, hits = 0, lastHit = '—';
  let toastT = 0;
  const say = (s: string) => { toast.textContent = s; toast.style.opacity = '1'; toastT = 1.2; };
  function drawHud(): void {
    if (isMelee) ammoN.replaceChildren('—'); else ammoN.replaceChildren(String(ammo), h('small', {}, '/ ' + stats.magSize));
    ammoN.classList.toggle('low', ammo <= Math.max(1, stats.magSize * 0.2));
    ammoSub.textContent = [jam ? 'malfunction' : '', manual ? stats.action : isRevolver ? 'double action' : mode, stats.suppressed ? 'supp' : '', laserOn && lasers.length ? 'laser' : '', lightOn && lights.length ? 'light' : ''].filter(Boolean).join(' · ');
    readout.replaceChildren(h('div', {}, 'last hit ', h('b', {}, lastHit)), h('div', {}, 'shots ', h('b', {}, String(shots)), '  hits ', h('b', {}, String(hits)),
      '  acc ', h('b', {}, shots ? Math.round(100 * hits / shots) + '%' : '—')));
  }
  drawHud();

  // ------------------------------------------------------------------ input / player
  const sfx = new Sfx();
  const keysDown = new Set<string>();
  let active = false, forced = false;
  let yaw = 0, pitch = 0;
  const pos = new THREE.Vector3(0, 0, -1);
  let vy = 0;
  let trigger = false, triggerFresh = false, aiming = false;
  // aim sources: right mouse (hold), Option/Alt (hold), Q (toggle), and the automation hook
  let aimMouse = false, aimHold = false, aimToggle = false, aimHook = false;
  let ads = 0, cooldown = 0, bolt = 0, bloom = 0;
  let recoilP = 0, recoilY = 0, recoilTP = 0, recoilTY = 0;
  let kickZ = 0, kickR = 0, bobT = 0, moveAmt = 0;
  // spring-driven weapon and camera motion: everything overshoots and settles instead of easing linearly
  const sGunZ = new Spring(190, 15), sGunPitch = new Spring(165, 12.5), sGunRoll = new Spring(150, 10), sGunYaw = new Spring(150, 12), sGunY = new Spring(170, 13);
  const sCamPunch = new Spring(130, 15), sCamRoll = new Spring(210, 13), sFov = new Spring(260, 22);
  const sLookX = new Spring(95, 11), sLookY = new Spring(95, 11), sHop = new Spring(120, 10.5), sCamDip = new Spring(140, 14);
  let spin = 0, spinAngle = 0, chargeT = 0, chargeSpent = false;
  let needCycle = false, cycleDelay = 0, loading = false, stopLoad = false, loadFromEmpty = false, cylAngle = 0, cylTarget = 0;
  let strafeT = 0, fwdT = 0, sinceShot = 9, burst = 0, heat = 0, wispAcc = 0, wasAiming = false;
  const anim = new Animator();
  const clips = makeClips(isPistol);
  let forceJam = false, holdOpen = false;
  let sprintT = 0, landKick = 0, wasAir = false, handsOn = true;
  const blocked = () => anim.busy && !anim.clip!.cancelable;
  let flashT = 0, hitT = 0;

  function setActive(on: boolean): void {
    active = on;
    gate.style.display = on ? 'none' : '';
    document.body.classList.toggle('immersed', on);
    if (!on) { edgeX = edgeY = 0; vel.set(0, 0, 0); trigger = false; aiming = aimMouse = aimHold = aimToggle = false; keysDown.clear(); }
  }
  function start(): void {
    sfx.unlock();
    // Enter immediately; pointer lock is an upgrade. Where the browser refuses it (embedded previews do),
    // the range still works with free mouse-look.
    forced = true;
    setActive(true);
    anim.play(clips.equip);
    canvas.style.cursor = 'none';
    try { const p = canvas.requestPointerLock() as unknown as Promise<void> | undefined; p?.catch?.(() => {}); } catch { /* not available */ }
  }
  function pause(): void {
    forced = false;
    canvas.style.cursor = '';
    if (document.pointerLockElement === canvas) document.exitPointerLock();
    setActive(false);
  }
  let hadLock = false;
  const onLock = () => {
    const locked = document.pointerLockElement === canvas;
    if (locked) { hadLock = true; edgeX = edgeY = 0; }
    else if (hadLock) { hadLock = false; pause(); }   // Esc released the lock
  };
  let edgeX = 0, edgeY = 0, thermalOn = false;
  let dbgView: [number, number, number, number] | null = null;
  const onLeave = () => { edgeX = edgeY = 0; };
  const vel = new THREE.Vector3();
  const onMouseMove = (e: MouseEvent) => {
    if (!active) return;
    const sens = 0.0022 * (camera.fov / BASE_FOV);
    const locked = document.pointerLockElement === canvas;
    const cap = locked ? 400 : 80;   // a fast flick is real when the pointer is locked; without the lock a big step is the cursor jumping
    const dx = THREE.MathUtils.clamp(e.movementX, -cap, cap), dy = THREE.MathUtils.clamp(e.movementY, -cap, cap);
    // where the cursor is on the stage, -1..1: without the lock it runs out of room, so the edges keep the view turning (see the loop)
    const r = el.getBoundingClientRect();
    edgeX = locked ? 0 : THREE.MathUtils.clamp(((e.clientX - r.left) / r.width) * 2 - 1, -1, 1);
    edgeY = locked ? 0 : THREE.MathUtils.clamp(((e.clientY - r.top) / r.height) * 2 - 1, -1, 1);
    yaw -= dx * sens;
    pitch = THREE.MathUtils.clamp(pitch - dy * sens, -1.5, 1.5);
    // the weapon trails the view when you turn, then swings back
    sLookX.x = THREE.MathUtils.clamp(sLookX.x - dx * 0.00042, -0.085, 0.085);
    sLookY.x = THREE.MathUtils.clamp(sLookY.x - dy * 0.00042, -0.07, 0.07);
  };
  const onMouseDown = (e: MouseEvent) => {
    if (!active) return;
    if (document.pointerLockElement !== canvas && e.target === canvas) {
      try { const p = canvas.requestPointerLock() as unknown as Promise<void> | undefined; p?.catch?.(() => {}); } catch { /* not available */ }
    }
    if (e.button === 0) { trigger = true; triggerFresh = true; }
    if (e.button === 2) aimMouse = true;
  };
  const onMouseUp = (e: MouseEvent) => {
    if (e.button === 0) trigger = false;
    if (e.button === 2) aimMouse = false;
  };
  const onCtx = (e: Event) => e.preventDefault();
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.code === 'KeyG') { if (active && !anim.is('holster')) anim.play(clips.holster); else if (!active) go('gunsmith'); return; }
    if (!active) { if (e.code === 'Enter') start(); return; }
    if (e.code === 'Escape') { pause(); return; }
    keysDown.add(e.code);
    if (e.code === 'KeyQ') { aimToggle = !aimToggle; return; }
    if (e.code === 'KeyB' && ubLauncher) { fireUnderbarrel(); return; }
    if (e.code === 'KeyC' && side) { canted = !canted; say(canted ? 'side sight' : 'main sight'); return; }
    if (e.code === 'AltLeft' || e.code === 'AltRight') { aimHold = true; e.preventDefault(); return; }
    if (e.code === 'ShiftLeft') aimToggle = false;   // sprinting drops the sights
    if (e.code === 'KeyR') reload();
    else if (e.code === 'KeyV' && stats.modes.length > 1 && !blocked()) { mode = stats.modes[(stats.modes.indexOf(mode) + 1) % stats.modes.length]; anim.play(clips.modeSwitch); say(mode); drawHud(); }
    else if (e.code === 'KeyI' && !anim.busy) anim.play(clips.inspect);
    else if (e.code === 'KeyE' && !blocked()) anim.play(clips.melee);
    else if (e.code === 'KeyJ') { forceJam = true; say('next shot will malfunction'); }
    else if (e.code === 'KeyH') { handsOn = !handsOn; }
    else if (e.code === 'KeyP') { fx = !fx; say(fx ? 'post fx on' : 'post fx off'); }
    else if (e.code === 'KeyL' && lasers.length) { laserOn = !laserOn; sfx.click(); drawHud(); }
    else if (e.code === 'KeyF' && lights.length) { lightOn = !lightOn; sfx.click(); drawHud(); }
    else if (e.code === 'KeyN') { night = !night; world.setNight(night); vmScene.environmentIntensity = night ? 0.1 : 1.0; scene.environmentIntensity = night ? 0.02 : 0.3; vmKey.intensity = night ? 0.15 : 2.6; vmFill.intensity = night ? 0.08 : 0.5; }
    else if (e.code === 'Space' && pos.y <= 0.001) { vy = 5.2; sHop.kick(-0.55); }
    if (e.code === 'Tab' || e.code === 'Space') e.preventDefault();
  };
  const onKeyUp = (e: KeyboardEvent) => { keysDown.delete(e.code); if (e.code === 'AltLeft' || e.code === 'AltRight') aimHold = false; };
  document.addEventListener('pointerlockchange', onLock);
  document.addEventListener('mousemove', onMouseMove);
  document.documentElement.addEventListener('mouseleave', onLeave);
  document.addEventListener('mousedown', onMouseDown);
  document.addEventListener('mouseup', onMouseUp);
  canvas.addEventListener('contextmenu', onCtx);
  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('keyup', onKeyUp);

  // ------------------------------------------------------------------ smoke and gas
  const smoke = new Smoke(scene);
  const muzzleId = weapon.partsBySlot('muzzle')[0]?.def.id ?? '';
  const hasBrake = /brake|comp/.test(muzzleId);
  const gasUp = new THREE.Vector3(), gasRight = new THREE.Vector3(), gasV = new THREE.Vector3(), gasP = new THREE.Vector3();
  const jitter = (v: THREE.Vector3, a: number) => v.set(v.x + (Math.random() - 0.5) * a, v.y + (Math.random() - 0.5) * a, v.z + (Math.random() - 0.5) * a);
  /** Everything that leaves the gun besides the bullet: blast, lingering smoke, brake jets, port venting. */
  function emitShotGas(mw: THREE.Vector3, dir: THREE.Vector3): void {
    gasUp.set(0, 1, 0).applyQuaternion(camera.quaternion); gasRight.set(1, 0, 0).applyQuaternion(camera.quaternion);
    const big = (kind === 'rifle' ? 1.35 : kind === 'smg' ? 0.95 : 1.0) * (0.6 + 0.4 * power), sup = stats.suppressed;
    // pressure wave: a fast, faint cone that is gone in a tenth of a second
    if (!sup) for (let i = 0; i < 3; i++) smoke.emit(mw, jitter(gasV.copy(dir).multiplyScalar(7 + i * 4), 1.6), { size: 0.05 * big, grow: 2.6 * big, life: 0.13 + i * 0.03, alpha: 0.24, drag: 9, rise: 0 });
    // smoke that hangs and drifts; a suppressor turns the blast into a slower, denser cloud of gas
    const n = sup ? 5 : 4;
    for (let i = 0; i < n; i++) {
      const sp = sup ? 0.8 + Math.random() * 1.6 : 1.4 + Math.random() * 3.8;
      smoke.emit(gasP.copy(mw).addScaledVector(dir, 0.02 + Math.random() * 0.05), jitter(gasV.copy(dir).multiplyScalar(sp), sup ? 0.5 : 0.9),
        { size: (0.035 + Math.random() * 0.03) * big, grow: (0.45 + Math.random() * 0.5) * big, life: (sup ? 1.6 : 1.0) + Math.random() * 0.9, alpha: sup ? 0.3 : 0.24, drag: sup ? 3.5 : 4.5, rise: 0.3, shade: 0.9 + Math.random() * 0.1 });
    }
    // brakes and compensators throw gas out sideways and up
    if (hasBrake) for (const side of [-1, 1]) for (let i = 0; i < 2; i++)
      smoke.emit(mw, jitter(gasV.copy(gasRight).multiplyScalar(side * (5 + i * 3)).addScaledVector(gasUp, /comp/.test(muzzleId) ? 4 : 1.2).addScaledVector(dir, 0.8), 0.8),
        { size: 0.04, grow: 1.9, life: 0.2 + i * 0.06, alpha: 0.26, drag: 8, rise: 0 });
    // gas leaking from the ejection port
    const ej = weapon.eject();
    if (ej) smoke.emit(vmToWorld(ej.getWorldPosition(tmpV2), gasP), jitter(gasV.copy(gasRight).multiplyScalar(0.9).addScaledVector(gasUp, 0.5), 0.3),
      { size: 0.022, grow: 0.38, life: 0.45 + Math.random() * 0.25, alpha: sup ? 0.16 : 0.1, drag: 4, rise: 0.5 });
    heat = Math.min(40, heat + (kind === 'rifle' ? 1.3 : 1) * power);
    // big cartridges lift dust off the ground under the muzzle
    if (power > 1.4 && !sup) for (let i = 0; i < Math.round(power * 3); i++) {
      const a = Math.random() * Math.PI * 2, d = 0.4 + Math.random() * 1.4;
      smoke.emit(gasP.set(mw.x + dir.x * d + Math.cos(a) * 0.4, 0.04, mw.z + dir.z * d + Math.sin(a) * 0.4), gasV.set(Math.cos(a) * 1.4, 0.5 + Math.random() * 0.6, Math.sin(a) * 1.4),
        { size: 0.12, grow: 0.9, life: 1.2 + Math.random() * 0.8, alpha: 0.16, drag: 3, rise: 0.12, shade: 0.72 });
    }
  }

  // ------------------------------------------------------------------ actions
  function reload(): void {
    if (blocked() || isMelee) return;
    if (jam) { anim.play(jam === 'stovepipe' ? clips.clearStovepipe : clips.clearDoubleFeed); return; }
    if (ammo >= stats.magSize) return;
    if (stats.feed === 'tube' && mags.length) { loading = true; stopLoad = false; loadFromEmpty = ammo === 0 && !needCycle; anim.play(clips.loadStart); return; }
    if (isRevolver && mags.length) { anim.play(clips.revolverReload, clips.revolverReload.dur * stats.reloadTime / 2.6); return; }
    if (!mags.length) { anim.play(clips.reloadSingle); return; }
    const c = ammo === 0 && !manual ? clips.reloadEmpty : clips.reloadTactical;   // empty: bolt is locked back and gets released
    if (manual && ammo === 0) loadFromEmpty = true;
    anim.play(c, c.dur * stats.reloadTime / (isPistol ? 1.6 : 2.2));
  }

  function spawnCasing(): void {
    const ej = weapon.eject();
    if (!ej) return;
    const c = casings[caseI++ % casings.length];
    vmToWorld(ej.getWorldPosition(tmpV2), c.m.position);
    c.v.set(2.2 + Math.random() * 0.8, 1.4 + Math.random() * 0.6, 0.3 + Math.random() * 0.5).applyQuaternion(camera.quaternion);
    c.w.set(Math.random() * 30, Math.random() * 30, Math.random() * 30);
    c.m.rotation.set(Math.random() * 3, Math.random() * 3, Math.random() * 3);
    c.m.visible = true; c.life = 2.5;
  }

  function melee(): void {
    camera.getWorldDirection(tmpV);
    ray.set(camera.getWorldPosition(tmpV2), tmpV); ray.far = isMelee ? Math.max(1.2, stats.range) : 2.2;   // a blade reaches as far as it is long
    const hit = ray.intersectObjects(world.hittables, false)[0];
    if (!isMelee || hit) sfx.thud();
    recoilTP -= rad(1.2);
    const target = hit?.object.userData.target as Target | undefined;
    if (hit && target) {
      const res = target.hit(hit.object as THREE.Mesh, hit.point, isMelee ? stats.damage : 60);
      hitT = 0.18; if (isMelee) hits++;
      lastHit = `Melee · ${res.label}` + (isMelee && !res.steel ? ` · ${res.damageDealt.toFixed(0)} dmg` : '') + (res.down ? ' · down' : '');
      if (res.steel) sfx.ding(res.size);
      drawHud();
    }
  }

  anim.onEvent = (e) => {
    switch (e) {
      case 'magOut': sfx.magOut(); break;
      case 'swap': weapon.setAmmo(stats.magSize); break;                 // the fresh magazine comes up full
      case 'magIn': sfx.magIn(); kickZ -= 0.004; if (anim.is('reload')) { ammo = stats.magSize; drawHud(); } break;
      case 'boltRelease': sfx.rack(); holdOpen = false; kickZ += 0.008; kickR += 0.02; break;
      case 'rack': sfx.rack(); break;
      case 'chamber': ammo = 1; weapon.setAmmo(1); drawHud(); break;
      case 'rackClear': sfx.rack(); spawnCasing(); stoveCase.visible = false; if (jam === 'doublefeed') { ammo = Math.max(0, ammo - 1); weapon.setAmmo(ammo); drawHud(); } break;
      case 'tap': sfx.thud(); kickR += 0.015; break;
      case 'click': sfx.click(); break;
      case 'handling': sfx.thud(); break;
      case 'melee': melee(); break;
      case 'eject': spawnCasing(); break;
      case 'pumpBack': sfx.pump(true); kickZ += 0.006; break;
      case 'pumpFwd': sfx.pump(false); kickZ -= 0.006; break;
      case 'boltOpen': sfx.boltAction(true); break;
      case 'boltClose': sfx.boltAction(false); kickZ -= 0.004; break;
      case 'shellIn': ammo = Math.min(stats.magSize, ammo + 1); weapon.setAmmo(ammo); sfx.shell(); drawHud(); break;
      case 'cylOpen': sfx.click(); break;
      case 'cylClose': sfx.magIn(); break;
      case 'dump': for (let i = 0, n = stats.magSize - ammo; i < n; i++) spawnCasing(); sfx.magOut(); weapon.setAmmo(0); break;
    }
  };
  anim.onEnd = (c) => {
    if (c.name === 'clear') { jam = null; holdOpen = ammo === 0 && mags.length > 0; drawHud(); }
    else if (c.name === 'reload') { holdOpen = false; if (manual && loadFromEmpty) { loadFromEmpty = false; needCycle = true; cycleDelay = 0.05; } }
    else if (c.name === 'cycle') needCycle = false;
    else if (c.name === 'loadStart') anim.play(clips.loadShell, Math.max(0.3, stats.reloadTime));
    else if (c.name === 'loadShell') { if (ammo < stats.magSize && !stopLoad) anim.play(clips.loadShell, Math.max(0.3, stats.reloadTime)); else anim.play(clips.loadEnd); }
    else if (c.name === 'loadEnd') { loading = false; if (holdOpen) { holdOpen = false; sfx.rack(); }   // self-loaders close the action after topping up
      if (loadFromEmpty) { loadFromEmpty = false; needCycle = true; cycleDelay = 0.05; } }
    else if (c.name === 'holster') go('gunsmith');
  };

  const ray = new THREE.Raycaster();
  const tmpV = new THREE.Vector3(), tmpV2 = new THREE.Vector3(), tmpQ = new THREE.Quaternion();
  const Z = new THREE.Vector3(0, 0, 1);

  /** Maps a point in viewmodel camera space to the world point that appears at the same place on screen. */
  function vmToWorld(p: THREE.Vector3, out: THREE.Vector3): THREE.Vector3 {
    const k = Math.tan(rad(camera.fov / 2)) / Math.tan(rad(vmCam.fov / 2));
    return camera.localToWorld(out.set(p.x * k, p.y * k, p.z));
  }

  function spawnPuff(p: THREE.Vector3, spark: boolean, size: number): void {
    const f = puffs[puffI++ % puffs.length];
    f.s.position.copy(p); f.s.visible = true; f.spark = spark; f.max = f.life = spark ? 0.1 : 0.55;
    f.s.material.blending = spark ? THREE.AdditiveBlending : THREE.NormalBlending;
    f.s.material.color.set(spark ? 0xffc880 : 0x8d8a84);
    f.s.userData.size = size;
  }

  // ------------------------------------------------------------------ v4: projectiles, explosions, beams
  interface Proj { m: THREE.Object3D; v: THREE.Vector3; life: number; kind: string; dmg: number; blast: number; g: number; age: number; from: THREE.Vector3 }
  const projs: Proj[] = [];
  const stuck: THREE.Object3D[] = [];
  const projGeo: Record<string, THREE.BufferGeometry> = {
    grenade: new THREE.SphereGeometry(0.024, 10, 8), rocket: new THREE.CylinderGeometry(0.032, 0.022, 0.46, 10).rotateX(Math.PI / 2),
    bolt: new THREE.CylinderGeometry(0.0045, 0.0045, 0.44, 6).rotateX(Math.PI / 2), plasma: new THREE.SphereGeometry(0.055, 12, 8),
  };
  const projMat: Record<string, THREE.Material> = {
    grenade: new THREE.MeshStandardMaterial({ color: 0x4a5236, metalness: 0.6, roughness: 0.5 }), rocket: new THREE.MeshStandardMaterial({ color: 0x4d5258, metalness: 0.7, roughness: 0.45 }),
    bolt: new THREE.MeshStandardMaterial({ color: 0x18191b, metalness: 0.3, roughness: 0.6 }),
    plasma: new THREE.MeshBasicMaterial({ color: 0x8ff4ff, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending, depthWrite: false }),
  };
  const fireTex = radialTexture([[0, 'rgba(255,244,210,1)'], [0.3, 'rgba(255,170,60,.85)'], [0.7, 'rgba(230,70,10,.35)'], [1, 'rgba(120,20,0,0)']]);
  const blasts = Array.from({ length: 4 }, () => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: fireTex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    s.visible = false; scene.add(s);
    return { s, life: 0, size: 1 };
  });
  let blastI = 0;
  // (flame puffs are pooled: one sprite per tick of the stream)
  const flames = Array.from({ length: 28 }, () => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: fireTex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    s.visible = false; scene.add(s);
    return s;
  });
  let flameI = 0;
  const blastLight = new THREE.PointLight(0xffb060, 0, 40, 1.6);
  scene.add(blastLight);
  const beams = Array.from({ length: 3 }, () => {
    const m = new THREE.Mesh(tracerGeo, new THREE.MeshBasicMaterial({ color: stats.beam || '#ffffff', transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    m.visible = false; scene.add(m);
    return { m, life: 0, max: 0.07 };
  });
  let beamI = 0;
  function showBeam(from: THREE.Vector3, to: THREE.Vector3): void {
    const b = beams[beamI++ % beams.length], w = stats.charge > 0 ? 0.05 : 0.014;
    b.m.position.copy(from); b.m.lookAt(to); b.m.scale.set(w, w, from.distanceTo(to));
    b.m.visible = true; b.life = b.max = stats.charge > 0 ? 0.3 : 0.07;
  }

  /** Send a projectile from the muzzle towards where the weapon points. */
  function launch(kind: string, from: THREE.Vector3, eye: THREE.Vector3, dir: THREE.Vector3, spreadDeg: number, dmg: number, blast: number, speed: number, g: number): void {
    const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * Math.tan(rad(spreadDeg * 0.5));
    const aim = new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r, -1).normalize().applyQuaternion(camera.quaternion);
    ray.set(eye, aim); ray.far = 300;
    const hit = ray.intersectObjects(world.hittables, false)[0];
    const at = hit && hit.distance > 3 ? hit.point : eye.clone().addScaledVector(aim, 80);
    let m: THREE.Object3D;
    if (kind === 'flame') {
      m = flames[flameI++ % flames.length];
      const old = projs.findIndex(q => q.m === m);
      if (old >= 0) projs.splice(old, 1);
      m.visible = true; m.scale.setScalar(0.3);
    } else m = new THREE.Mesh(projGeo[kind] ?? projGeo.grenade, projMat[kind] ?? projMat.grenade);
    m.position.copy(from);
    if (kind !== 'flame') scene.add(m);
    const v = at.clone().sub(from).normalize().multiplyScalar(Math.max(5, speed));
    if (kind === 'flame') v.add(new THREE.Vector3((Math.random() - 0.5) * 2.4, (Math.random() - 0.5) * 2.4, (Math.random() - 0.5) * 2.4));
    projs.push({ m, v, kind, dmg, blast, g, age: 0, from: from.clone(), life: kind === 'flame' ? Math.max(0.2, stats.range / Math.max(5, speed)) : 6 });
  }

  function noteHit(text: string): void { hits++; hitT = 0.18; lastHit = text; drawHud(); }

  /** A blast at `p`: fireball, smoke, shake, and damage to every target within `radius`. */
  function explode(p: THREE.Vector3, radius: number, dmg: number): void {
    const b = blasts[blastI++ % blasts.length];
    b.s.position.copy(p); b.s.visible = true; b.life = 0.32; b.size = radius * 1.5;
    blastLight.position.copy(p).setY(p.y + 0.5); blastLight.intensity = 260 * radius;
    for (let i = 0; i < 7; i++) spawnPuff(p.clone().add(new THREE.Vector3((Math.random() - 0.5) * radius * 0.7, Math.random() * radius * 0.5, (Math.random() - 0.5) * radius * 0.7)), i < 2, radius * (i < 2 ? 0.5 : 0.7));
    const dcam = camera.getWorldPosition(new THREE.Vector3()).distanceTo(p), near = Math.max(0, 1 - dcam / (radius * 6));
    sCamPunch.kick(2.2 * near); sCamRoll.kick((Math.random() - 0.5) * 2 * near); sFov.kick(60 * near);
    sfx.boom(Math.min(1.4, radius / 5), dcam);
    let n = 0, total = 0, downs = 0;
    const c = new THREE.Vector3();
    for (const t of world.targets) {
      let best: THREE.Mesh | null = null, bd = 1e9;
      for (const mesh of t.meshes) {
        if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
        const d = mesh.localToWorld(c.copy(mesh.geometry.boundingSphere!.center)).distanceTo(p) - mesh.geometry.boundingSphere!.radius * 0.5;
        if (d < bd) { bd = d; best = mesh; }
      }
      if (!best || bd > radius) continue;
      const res = t.hit(best, best.localToWorld(c.copy(best.geometry.boundingSphere!.center)).clone(), dmg * Math.max(0.15, 1 - Math.max(0, bd) / radius));
      n++; total += res.damageDealt; if (res.down) downs++;
    }
    if (n) noteHit(`Blast · ${n} target${n > 1 ? 's' : ''} · ${total.toFixed(0)} dmg` + (downs ? ` · ${downs} down` : ''));
  }

  function updateProjectiles(dt: number): void {
    for (let i = projs.length - 1; i >= 0; i--) {
      const p = projs[i];
      const prev = p.m.position.clone();
      p.v.y -= 9.81 * p.g * dt;
      p.m.position.addScaledVector(p.v, dt);
      p.age += dt; p.life -= dt;
      const step = p.m.position.clone().sub(prev), len = step.length();
      if (p.kind === 'flame') {
        const k = p.age / (p.age + p.life);
        p.m.scale.setScalar(0.3 + 1.6 * k); ((p.m as THREE.Sprite).material as THREE.SpriteMaterial).opacity = 0.9 * (1 - k * k);
        p.v.multiplyScalar(1 - 1.2 * dt); p.v.y += 2.2 * dt;
      } else { p.m.lookAt(p.m.position.clone().add(p.v)); if (p.kind === 'rocket' && Math.random() < 0.6) spawnPuff(prev, false, 0.5); }
      let done = p.life <= 0, hitP: THREE.Vector3 | null = null;
      if (len > 1e-5) {
        ray.set(prev, step.clone().divideScalar(len)); ray.far = len + 0.02;
        const hit = ray.intersectObjects(world.hittables, false)[0];
        if (hit) {
          done = true; hitP = hit.point;
          const obj = hit.object as THREE.Mesh, target = obj.userData.target as Target | undefined;
          if (p.blast > 0) explode(hit.point.clone().addScaledVector(step, -0.05 / len), p.blast, p.dmg);
          else {
            if (target) {
              const res = target.hit(obj, hit.point, p.dmg);
              noteHit(`${res.label} · ${p.from.distanceTo(hit.point).toFixed(0)} m` + (res.steel ? '' : ` · ${res.damageDealt.toFixed(0)} dmg`) + (res.down ? ' · down' : ''));
              if (p.kind !== 'flame') { if (res.steel) sfx.ding(res.size); else sfx.thud(); }
            }
            if (p.kind === 'bolt') {   // the bolt stays where it struck
              p.m.position.copy(hit.point).addScaledVector(step, -0.16 / len);
              obj.attach(p.m); stuck.push(p.m);
              if (stuck.length > 14) stuck.shift()!.removeFromParent();
              projs.splice(i, 1);
              continue;
            }
            if (p.kind === 'flame' && Math.random() < 0.25) spawnPuff(hit.point, false, 0.5);
          }
        }
      }
      if (done) {
        if (!hitP && p.blast > 0 && p.kind !== 'plasma') explode(p.m.position.clone(), p.blast, p.dmg);   // the fuse runs out in the air
        if (p.kind === 'flame') p.m.visible = false; else p.m.removeFromParent();
        projs.splice(i, 1);
      }
    }
    for (const b of blasts) {
      if (b.life <= 0) continue;
      b.life -= dt;
      const k = 1 - b.life / 0.32;
      b.s.scale.setScalar(b.size * (0.35 + 0.9 * k)); b.s.material.opacity = 1 - k * k;
      if (b.life <= 0) b.s.visible = false;
    }
    blastLight.intensity = Math.max(0, blastLight.intensity * (1 - dt * 9) - dt * 40);
    for (const b of beams) { if (b.life > 0) { b.life -= dt; (b.m.material as THREE.MeshBasicMaterial).opacity = Math.max(0, b.life / b.max); if (b.life <= 0) b.m.visible = false; } }
  }

  // the launcher slung under a barrel (B): one grenade, then a short reload
  let ubReady = 0;
  function fireUnderbarrel(): void {
    if (!ubLauncher || blocked()) return;
    if (ubReady > 0) { sfx.click(); say('launcher reloading'); return; }
    camera.updateMatrixWorld();
    const eye = camera.getWorldPosition(new THREE.Vector3()), dir = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    const from = vmToWorld(vmRoot.localToWorld(tmpV2.copy(M).add(new THREE.Vector3(0, -0.07, 0.12))), new THREE.Vector3());
    launch('grenade', from, eye, dir, 1, 150, 5, 75, 1);
    sfx.special('launcher'); sGunZ.kick(1.4); sGunPitch.kick(1.6); sCamPunch.kick(0.4);
    ubReady = 2.6; say('launcher fired');
  }

  function fire(): void {
    if (isMelee) {   // a blade: swing
      if (anim.busy) return;
      anim.play(clips.melee); sfx.special('swing'); shots++;
      cooldown = 60 / Math.max(30, stats.fireRate);
      // (the swing's strike, partway through the clip, does the cutting)
      sCamRoll.kick(0.5); sGunYaw.kick(0.8);
      drawHud();
      return;
    }
    if (!stats.canFire) { sfx.click(); say('cannot fire'); return; }
    if (jam) { sfx.click(); say('malfunction · R to clear'); if (!anim.busy) anim.play(clips.dryFire); return; }
    if (ammo <= 0) { sfx.click(); say('empty · R to reload'); if (!anim.busy) anim.play(clips.dryFire); return; }
    if (needCycle) return;
    ammo--; shots++;
    weapon.setAmmo(isRevolver ? stats.magSize : ammo);   // a revolver keeps its (spent) cases until reloaded
    cooldown = fireInterval;
    bolt = 1; flashT = quiet ? 0 : 0.045;
    if (special) sfx.special(special, stats.loudness); else sfx.shot(snd, stats.suppressed, stats.loudness);

    const adsE = smooth(0, 1, ads);
    const spreadDeg = (stats.spread * lerp(1, adsK, adsE) + bloom) * (1 + moveAmt * 0.6) * (pos.y > 0.01 ? 2 : 1);
    camera.updateMatrixWorld();
    const origin = camera.getWorldPosition(new THREE.Vector3());
    const dir = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);   // where the weapon points; pellets scatter around it
    weapon.root.updateWorldMatrix(true, false);
    const mw = vmToWorld(vmRoot.localToWorld(tmpV2.copy(M)), new THREE.Vector3());
    muzzleLight.position.copy(mw);
    muzzleLight.intensity = quiet ? (stats.beam ? 8 : 0) : 30 * stats.flash * power;

    let anyHit = false, dealt = 0, pelletsOn = 0, label = '', hitDist = 0, down = false, crit = false, steelSize = 0;
    if (stats.projectile) launch(stats.projectile, mw, origin, dir, spreadDeg, stats.damage, stats.blast, stats.velocity, stats.gravity);
    for (let pi = 0; pi < (stats.projectile ? 0 : stats.pellets); pi++) {
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * Math.tan(rad(spreadDeg));
      const pd = tmpV.set(Math.cos(a) * r, Math.sin(a) * r, -1).normalize().applyQuaternion(camera.quaternion).clone();
      ray.set(origin, pd); ray.far = 700;
      const hit = ray.intersectObjects(world.hittables, false)[0];
      const end = hit ? hit.point.clone() : origin.clone().addScaledVector(pd, 300);
      const dist = origin.distanceTo(end);
      if (stats.beam) showBeam(mw, end);
      else if (dist > 4 && pi < 4) {   // tracer from the muzzle
        const t = tracers[tracerI++ % tracers.length];
        t.m.position.copy(mw); t.m.lookAt(end);
        t.m.scale.set(0.012, 0.012, mw.distanceTo(end));
        t.m.visible = true; t.life = 0.06;
      }
      if (!hit) continue;
      const obj = hit.object as THREE.Mesh;
      const n = hit.face ? hit.face.normal.clone().transformDirection(obj.matrixWorld) : pd.clone().negate();
      const target = obj.userData.target as Target | undefined;
      let steel = false;
      if (target) {
        const falloff = dist <= stats.range ? 1 : Math.max(0.4, 1 - ((dist - stats.range) / (stats.range * 2)) * 0.6);
        const res = target.hit(obj, hit.point, stats.damage * falloff);
        steel = res.steel;
        anyHit = true; pelletsOn++; dealt += res.damageDealt; hitDist = dist; label = res.label;
        down = down || res.down; crit = crit || res.critical;
        if (res.steel) steelSize = res.size;
      }
      const d = decals[decalI++ % decals.length];
      d.removeFromParent();
      d.material = steel ? decalSteelMat : decalMat;
      d.position.copy(hit.point).addScaledVector(n, 0.002);
      d.quaternion.setFromUnitVectors(Z, n);
      d.scale.setScalar((steel ? 1.8 : 1) * (cls === 'amr' ? 2.2 : cls === 'shotgun' ? 0.7 : 1));
      d.visible = true;
      scene.add(d);
      obj.attach(d);
      if (pi < 3) spawnPuff(hit.point.clone().addScaledVector(n, 0.03), steel, (steel ? 0.25 : 0.35) * (0.7 + 0.3 * power));
    }
    if (anyHit) {
      hits++; hitT = 0.18;
      hitmark.style.filter = crit || down ? 'drop-shadow(0 0 3px #ff6a2a)' : '';
      lastHit = `${label} · ${hitDist.toFixed(0)} m` + (steelSize ? '' : ` · ${dealt.toFixed(0)} dmg`) + (stats.pellets > 1 ? ` · ${pelletsOn}/${stats.pellets} pellets` : '') + (down ? ' · down' : '');
      // sound arrives after the bullet's flight time
      const delay = Math.min(900, (hitDist / stats.velocity) * 1000 + (hitDist / 343) * 1000);
      if (steelSize) setTimeout(() => sfx.ding(steelSize), delay); else setTimeout(() => sfx.thud(), delay);
    }

    // malfunction roll (J forces one), otherwise eject normally; the last round locks the action open
    if (manual) { needCycle = true; cycleDelay = stats.action === 'pump' ? 0.1 : 0.16; }
    else if (isRevolver) cylTarget += (Math.PI * 2) / Math.max(1, stats.magSize);
    else if (!caseless && ammo > 0 && (forceJam || Math.random() < 0.005)) {
      forceJam = false;
      jam = Math.random() < 0.4 ? 'doublefeed' : 'stovepipe';
      stoveCase.visible = jam === 'stovepipe';
      if (jam === 'doublefeed') spawnCasing();
      say(jam === 'stovepipe' ? 'stovepipe · R to clear' : 'double feed · R to clear');
    } else if (!caseless) spawnCasing();
    if (ammo === 0 && mags.length && !caseless && stats.action === 'auto' && cls !== 'lmg') holdOpen = true;

    // recoil
    const k = stats.recoil * lerp(1, 0.75, adsE);
    const rc = Math.min(stats.recoil, 3.4), af = lerp(1, 0.62, adsE), snap = isPistol ? 1.7 : kind === 'rifle' ? 1.1 : 0.85, pw = 0.7 + 0.3 * power;
    burst = sinceShot < 0.25 ? burst + 1 : 0;
    sinceShot = 0;
    // aim climb: builds through a burst, wanders sideways in a loose pattern
    recoilTP += rad(k * 1.45);
    recoilTY += rad(k * (Math.sin(burst * 0.85 + 0.6) * 0.5 + (Math.random() - 0.5) * 0.7));
    // visual kick: the weapon drives back and flips up, twists, then springs home past its rest pose
    sGunZ.kick((0.5 + 0.42 * rc) * af * (isPistol ? 0.8 : 1) * pw);
    sGunPitch.kick((0.75 + 0.7 * rc) * af * snap);
    sGunRoll.kick((Math.random() - 0.5) * (0.9 + 0.5 * rc) * af);
    sGunYaw.kick((Math.random() - 0.5) * (0.5 + 0.3 * rc) * af);
    sGunY.kick((0.1 + 0.06 * rc) * af);
    sCamPunch.kick((0.1 + 0.11 * rc) * af * power);
    sCamRoll.kick((Math.random() - 0.5) * (0.16 + 0.08 * rc) * power);
    sFov.kick(34 * af * (kind === 'rifle' ? 1.2 : 1) * power);
    if (!quiet) emitShotGas(mw, dir);
    bloom = Math.min(stats.spread * 1.5, bloom + stats.spread * 0.18);
    fFace.rotation.z = Math.random() * 6.28;
    flash.rotation.z = Math.random() * 6.28;
    flash.scale.setScalar(fScale * (0.8 + Math.random() * 0.5));
    drawHud();
  }

  // debug / automation hook
  (window as any).__range = {
    start() { forced = true; sfx.unlock(); setActive(true); }, pause,
    fire(n = 1) { for (let i = 0; i < n; i++) fire(); },
    ads(on: boolean) { aimHook = on; },
    hold(on: boolean) { trigger = on; triggerFresh = on; },
    look(y: number, p: number) { yaw = y; pitch = p; },
    move(x: number, z: number) { pos.x = x; pos.z = z; },
    key(code: string) { onKeyDown(new KeyboardEvent('keydown', { code })); },
    /** Renders n frames back to back and returns milliseconds per frame (works even when the tab is throttled). */
    bench(n = 30) {
      const gl = renderer.getContext();
      composer.render(); gl.finish();
      const t0 = performance.now();
      for (let i = 0; i < n; i++) composer.render();
      gl.finish();
      const px = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
      return (performance.now() - t0) / n;
    },
    /** Show / hide the first-person weapon and hands, to measure what they cost. */
    vm(on: boolean) { vmScene.traverse(o => { if ((o as THREE.Mesh).isMesh) o.visible = on; }); },
    /** Draw calls, triangles and GPU resources for one full frame (deterministic, unlike timings in a hidden tab). */
    info() {
      renderer.info.autoReset = false; renderer.info.reset();
      composer.render();
      const r = { ...renderer.info.render, ...renderer.info.memory, programs: renderer.info.programs?.length ?? 0 };
      renderer.info.autoReset = true;
      return r;
    },
    /** Hold the weapon still at a position and yaw in front of the camera, to look at it and the hands from outside. */
    view(x?: number, y?: number, z?: number, ry?: number) { dbgView = x === undefined ? null : [x, y ?? 0, z ?? -0.6, ry ?? 0]; },
    reload, night() { onKeyDown(new KeyboardEvent('keydown', { code: 'KeyN' })); },
    state: () => ({ ammo, shots, hits, lastHit, ads, mode, active, stats, jam, clip: anim.clip?.name ?? null, u: anim.u, holdOpen }),
  };

  // ------------------------------------------------------------------ loop
  // world -> world AO -> weapon (fresh depth) -> weapon AO -> bloom -> tone map, vignette, grain
  const composer = makeComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(aoPass(scene, camera, 0.6, 0.9));
  const vmPass = new RenderPass(vmScene, vmCam);
  vmPass.clear = false; vmPass.clearDepth = true;
  const vmAo = aoPass(vmScene, vmCam, 0.035, 1);
  composer.addPass(vmPass);
  composer.addPass(vmAo);
  composer.addPass(bloomPass(0.3, 0.6, 1.0));
  const finish = addFinish(composer, 0.26, 0.02);
  let fx = true;

  const resize = () => {
    const w = el.clientWidth, hgt = el.clientHeight;
    renderer.setSize(w, hgt);
    composer.setSize(w, hgt);
    camera.aspect = vmCam.aspect = w / hgt;
    camera.updateProjectionMatrix(); vmCam.updateProjectionMatrix();
  };
  const unwatch = watchSize(el, resize);
  resize();

  let raf = 0, last = performance.now(), time = 0;
  const fwd = new THREE.Vector3(), right = new THREE.Vector3();
  const tick = (now: number) => {
    raf = requestAnimationFrame(tick);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now; time += dt;
    aiming = aimMouse || aimHold || aimToggle || aimHook;

    // --- movement
    let mx = 0, mz = 0;
    if (active) {
      if (keysDown.has('KeyW')) mz -= 1; if (keysDown.has('KeyS')) mz += 1;
      if (keysDown.has('KeyA')) mx -= 1; if (keysDown.has('KeyD')) mx += 1;
    }
    if (active) {   // turning without the mouse: the arrow keys, and (with no pointer lock) the outer part of the stage
      const k = camera.fov / BASE_FOV;
      const turn = 2.6 * dt * k;
      if (keysDown.has('ArrowLeft')) yaw += turn; if (keysDown.has('ArrowRight')) yaw -= turn;
      if (keysDown.has('ArrowUp')) pitch = Math.min(1.5, pitch + turn); if (keysDown.has('ArrowDown')) pitch = Math.max(-1.5, pitch - turn);
      const push = (v: number, from: number) => Math.sign(v) * Math.max(0, (Math.abs(v) - from) / (1 - from)) ** 1.5;
      yaw -= push(edgeX, 0.55) * 3.2 * dt * k;
      pitch = THREE.MathUtils.clamp(pitch - push(edgeY, 0.7) * 1.6 * dt * k, -1.5, 1.5);
    }
    const moving = mx !== 0 || mz !== 0;
    const sprint = moving && (keysDown.has('ShiftLeft') || keysDown.has('ShiftRight')) && !aiming && mz <= 0;
    // (a heavy weapon slows you, but never to a crawl; the pace eases in and out instead of snapping)
    const speed = (sprint ? 7.2 : 4.6) * Math.max(0.8, stats.mobility) * (aiming ? 0.6 : 1);
    fwd.set(-Math.sin(yaw), 0, -Math.cos(yaw)); right.set(Math.cos(yaw), 0, -Math.sin(yaw));
    const l = Math.hypot(mx, mz) || 1;
    const want = fwd.multiplyScalar((-mz / l) * speed).addScaledVector(right, (mx / l) * speed);
    vel.lerp(want, Math.min(1, dt * (moving ? 12 : 9)));
    if (vel.lengthSq() > 1e-4) {
      pos.addScaledVector(vel, dt);
      pos.x = THREE.MathUtils.clamp(pos.x, -16.5, 16.5); pos.z = THREE.MathUtils.clamp(pos.z, -112, 11);
    }
    if (moving) bobT += dt * (sprint ? 13 : 9);
    moveAmt = lerp(moveAmt, moving ? (sprint ? 1.6 : 1) : 0, Math.min(1, dt * 8));
    vy -= 16 * dt; pos.y = Math.max(0, pos.y + vy * dt); if (pos.y === 0) vy = 0;

    // --- weapon state
    if (anim.busy && anim.clip!.cancelable && anim.is('inspect') && (aiming || trigger)) anim.stop();
    ads = THREE.MathUtils.clamp(ads + (aiming && (!blocked() || anim.is('cycle')) && !sprint ? 1 : -1) * dt / Math.max(0.05, stats.adsTime), 0, 1);
    const adsE = smooth(0, 1, ads);
    cooldown -= dt;
    if (loading && triggerFresh) stopLoad = true;                      // a trigger pull interrupts round-by-round loading
    if (needCycle && !anim.busy) { cycleDelay -= dt; if (cycleDelay <= 0) anim.play(stats.action === 'pump' ? clips.pump : clips.boltCycle, stats.cycleTime); }
    const wantFire = active && trigger && !blocked() && !needCycle && !sprint;
    if (stats.spinUp > 0) {   // rotary: the barrels come up to speed before the first round goes
      const was = spin;
      spin = THREE.MathUtils.clamp(spin + (wantFire && ammo > 0 ? dt / stats.spinUp : -dt / (stats.spinUp * 1.8)), 0, 1);
      if (was === 0 && spin > 0) sfx.charge(stats.spinUp);
      spinAngle += dt * spin * 52;
    }
    if (stats.charge > 0) {   // charged shot: hold the trigger until it releases
      if (wantFire && cooldown <= 0 && ammo > 0 && !jam && !chargeSpent) {
        if (chargeT === 0) sfx.charge(stats.charge);
        chargeT += dt;
        if (chargeT >= stats.charge) { chargeT = 0; chargeSpent = true; fire(); }
      } else {
        chargeT = Math.max(0, chargeT - dt * 2.5);
        if (!trigger) chargeSpent = false;
        if (wantFire && triggerFresh && (ammo <= 0 || jam)) fire();
      }
    } else if (wantFire && cooldown <= 0 && (mode === 'auto' || triggerFresh) && (stats.spinUp === 0 || spin >= 1 || ammo <= 0)) fire();
    triggerFresh = false;
    ubReady = Math.max(0, ubReady - dt);
    updateProjectiles(dt);
    const held = stats.charge > 0 ? chargeT / stats.charge : stats.spinUp > 0 ? spin : 0;
    chargeBar.style.opacity = held > 0.01 ? '1' : '0';
    (chargeBar.firstChild as HTMLElement).style.width = Math.min(1, held) * 100 + '%';
    bloom = Math.max(0, bloom - dt * stats.spread * 2.2);
    bolt = Math.max(0, bolt - dt / Math.min(0.09, fireInterval * 0.8));
    anim.update(dt);
    const magOff = anim.get('mag');
    for (const m of mags) if (!m.def.props.cylinder) { m.holder.position.y = -0.34 * magOff * magOff; m.holder.position.x = -0.05 * magOff; m.holder.visible = magOff < 0.985; }
    weapon.setBolt(anim.has('bolt') ? anim.get('bolt') : jam ? (jam === 'stovepipe' ? 0.45 : 0.6) : holdOpen ? 1 : manual ? 0 : Math.sin(Math.PI * bolt));
    weapon.setPump(anim.get('pump'));
    if (stats.action === 'lever') weapon.setLever(anim.has('bolt') ? anim.get('bolt') : 0);
    if (stats.spinUp > 0) weapon.setSpin(spinAngle);
    if (isRevolver) {
      cylAngle = lerp(cylAngle, cylTarget, Math.min(1, dt * 22));
      weapon.setCylinder(cylAngle);
      const co = anim.get('cyl');
      for (const m of mags) if (m.def.props.cylinder) { m.holder.position.set(-0.032 * co, -0.01 * co, 0); m.holder.visible = true; }
    }
    sprintT = lerp(sprintT, sprint && !blocked() ? 1 : 0, Math.min(1, dt * 9));
    const air = pos.y > 0.001;
    if (wasAir && !air) { landKick = 0.02; sHop.kick(-1.1); sCamDip.kick(-0.55); }
    if (aiming !== wasAiming) { wasAiming = aiming; sGunRoll.kick(aiming ? 0.35 : -0.3); sGunY.kick(-0.12); }
    wasAir = air;
    landKick = lerp(landKick, 0, Math.min(1, dt * 9));

    // --- camera
    recoilP = lerp(recoilP, recoilTP, Math.min(1, dt * 28)); recoilY = lerp(recoilY, recoilTY, Math.min(1, dt * 28));
    sinceShot += dt;
    const settle = sinceShot > 0.14 ? 3.4 : 0.6;   // hold the climb during a burst, recover after it
    recoilTP = lerp(recoilTP, 0, Math.min(1, dt * settle)); recoilTY = lerp(recoilTY, 0, Math.min(1, dt * settle));
    for (const sp_ of [sGunZ, sGunPitch, sGunRoll, sGunYaw, sGunY, sCamPunch, sCamRoll, sFov, sLookX, sLookY, sHop, sCamDip]) sp_.step(dt);
    strafeT = lerp(strafeT, active ? mx : 0, Math.min(1, dt * 7)); fwdT = lerp(fwdT, active ? -mz : 0, Math.min(1, dt * 7));
    camera.position.set(pos.x, pos.y + 1.65 + Math.sin(bobT * 2) * 0.014 * moveAmt + sCamDip.x, pos.z);
    camera.rotation.set(pitch + recoilP + sCamPunch.x, yaw + recoilY, sCamRoll.x - strafeT * 0.008 + Math.sin(bobT) * 0.0025 * moveAmt);
    cantE = lerp(cantE, canted && aiming ? 1 : 0, Math.min(1, dt * 9));
    const fov = lerp(BASE_FOV, BASE_FOV / lerp(zoomEff, 1.25, cantE), adsE) + sFov.x * (camera.fov / BASE_FOV);
    if (Math.abs(camera.fov - fov) > 0.01) { camera.fov = fov; camera.updateProjectionMatrix(); }
    camera.updateMatrixWorld();
    world.update(dt, time);

    // --- viewmodel pose
    kickZ = lerp(kickZ, 0, Math.min(1, dt * 13)); kickR = lerp(kickR, 0, Math.min(1, dt * 11));
    const bobA = moveAmt * lerp(1, 0.18, adsE);
    const calm = 1 - adsE * 0.72;
    const lookK = lerp(1, 0.3, adsE);
    // carry pose while sprinting: long guns swing across the body, pistols drop muzzle-down
    const sp = isPistol ? { px: -0.03, py: -0.11, rx: -0.75, ry: 0.15, rz: 0.1 } : { px: -0.1, py: -0.06, rx: -0.2, ry: 0.6, rz: 0.28 };
    // idle life: slow breathing plus a little irregular drift
    const idleY = (Math.sin(time * 1.7) * 0.0016 + Math.sin(time * 0.63 + 1.3) * 0.0009) * calm;
    const idleRx = (Math.sin(time * 1.15) * 0.0042 + Math.sin(time * 2.3 + 0.7) * 0.0012) * calm;
    const idleRy = Math.sin(time * 0.83 + 2.1) * 0.0034 * calm;
    vmRoot.position.lerpVectors(hipPos, tmpV.lerpVectors(adsPos, adsSide, cantE), adsE);
    vmRoot.position.x += sLookX.x * 0.13 * lookK + Math.sin(bobT) * 0.0075 * bobA - strafeT * 0.009 * calm + anim.get('px') + sp.px * sprintT;
    vmRoot.position.y += -sLookY.x * 0.1 * lookK + Math.sin(bobT * 2) * 0.0052 * bobA + sGunY.x + sHop.x * 0.05 + anim.get('py') + sp.py * sprintT - landKick + idleY;
    vmRoot.position.z += kickZ + sGunZ.x + fwdT * 0.007 * calm + anim.get('pz');
    vmRoot.rotation.set(
      (isMelee ? 1.0 : 0) + kickR + sGunPitch.x + sLookY.x * lookK + sHop.x * 0.13 + Math.cos(bobT * 2) * 0.006 * bobA + anim.get('rx') + sp.rx * sprintT + idleRx - landKick * 1.5,
      (1 - adsE) * 0.035 + sGunYaw.x + sLookX.x * lookK + idleRy + anim.get('ry') + sp.ry * sprintT,
      (side ? side.roll * cantE * adsE : 0) + sGunRoll.x + sLookX.x * 0.75 * lookK - strafeT * 0.055 * calm + Math.sin(bobT) * 0.016 * bobA + anim.get('rz') + sp.rz * sprintT);
    if (dbgView) { vmRoot.position.set(dbgView[0], dbgView[1], dbgView[2]); vmRoot.rotation.set(0, dbgView[3], 0); }
    vmRoot.updateMatrixWorld(true);

    // --- hands
    hands.setVisible(handsOn, !isMelee);
    if (handsOn) {
      weapon.root.getWorldQuaternion(gunQ);
      const rh = anim.lh('rh');   // the firing hand leaves the grip to work a bolt
      anchor(rh.a, lpB, lqB);
      if (rh.b !== rh.a) { anchor(rh.b, lpA, lqA); lpB.lerp(lpA, rh.k); lqB.slerp(lqA, rh.k); lpB.y += Math.sin(Math.PI * rh.k) * 0.015; }
      hands.right.position.copy(lpB);
      hands.right.quaternion.copy(lqB);
      const l = anim.lh();
      anchor(l.a, lpA, lqA);
      const travel = l.b !== l.a ? Math.sin(Math.PI * l.k) : 0;   // the hand opens while it moves between holds
      if (l.b !== l.a) { anchor(l.b, lpB, lqB); lpA.lerp(lpB, l.k); lqA.slerp(lqB, l.k); lpA.y += travel * 0.02; }
      hands.setLeftOpen(Math.max(travel, l.a === 'pouch' && l.b === 'pouch' ? 1 : 0, l.a === 'bolt' && l.b === 'bolt' ? 0.9 : 0));
      hands.left.position.copy(lpA);
      hands.left.quaternion.copy(lqA);
      hands.updateArms();
    }

    // --- smoke: a hot barrel keeps smoking for a few seconds after a string of fire
    heat = Math.max(0, heat - dt * 1.6);
    if (heat > 4 && sinceShot > 0.18) {
      wispAcc += dt * Math.min(16, heat * 1.3);
      vmToWorld(vmRoot.localToWorld(tmpV2.copy(M)), tmpV);
      while (wispAcc > 1) {
        wispAcc -= 1;
        smoke.emit(tmpV, gasV.set((Math.random() - 0.5) * 0.08, 0.18 + Math.random() * 0.14, (Math.random() - 0.5) * 0.08), { size: 0.012, grow: 0.11, life: 1.5 + Math.random(), alpha: 0.17, drag: 1.2, rise: 0.22 });
        const ej = Math.random() < 0.3 ? weapon.eject() : null;
        if (ej) smoke.emit(vmToWorld(ej.getWorldPosition(tmpV2), gasP), gasV.set(0, 0.15, 0), { size: 0.01, grow: 0.09, life: 1.2, alpha: 0.08, drag: 1.2, rise: 0.22 });
      }
    }
    smoke.update(dt, renderer.domElement.height / (2 * Math.tan(rad(camera.fov / 2))), night ? 0.16 : 0.82);

    // --- flash, lasers, lights
    flashT -= dt;
    flash.visible = flashT > 0 && stats.flash > 0.05;
    flashLight.intensity = flashT > 0 ? 4 * stats.flash : 0;
    muzzleLight.intensity = Math.max(0, muzzleLight.intensity - dt * 600);
    if (lasers.length || lights.length) {
      camera.getWorldDirection(fwd);
      ray.set(camera.getWorldPosition(tmpV), fwd); ray.far = 400;
      const aimHit = ray.intersectObjects(world.hittables, false)[0];
      const aimPt = aimHit ? aimHit.point : tmpV.clone().addScaledVector(fwd, 300);
      for (const l of lasers) {
        const on = laserOn;
        l.dot.visible = on;
        l.beam.visible = on && !(scoped && ads > 0.8);
        if (!on) continue;
        vmToWorld(l.obj.getWorldPosition(tmpV2), l.beam.position);
        l.beam.lookAt(aimPt);
        const d = l.beam.position.distanceTo(aimPt);
        l.beam.scale.set(1 + d * 0.02, 1 + d * 0.02, d);
        l.dot.position.copy(aimPt).addScaledVector(fwd, -0.02);
        l.dot.scale.setScalar(0.02 + d * 0.006);
        (l.beam.material as THREE.MeshBasicMaterial).opacity = night ? 0.5 : 0.22;
      }
      for (const l of lights) {
        vmToWorld(l.obj.getWorldPosition(tmpV2), l.light.position);
        l.light.target.position.copy(aimPt);
        l.light.intensity = lightOn ? l.light.userData.power * (night ? 0.5 : 0.12) : 0;
      }
    }

    // --- pooled fx
    for (const f of puffs) {
      if (f.life <= 0) continue;
      f.life -= dt;
      const k = 1 - f.life / f.max;
      f.s.scale.setScalar(f.s.userData.size * (f.spark ? 1 - k * 0.5 : 0.4 + k));
      f.s.material.opacity = (1 - k) * (f.spark ? 1 : 0.5);
      if (f.life <= 0) f.s.visible = false;
    }
    for (const t of tracers) { if (t.life > 0) { t.life -= dt; (t.m.material as THREE.MeshBasicMaterial).opacity = Math.max(0, t.life / 0.06) * 0.8; if (t.life <= 0) t.m.visible = false; } }
    for (const c of casings) {
      if (c.life <= 0) continue;
      c.life -= dt;
      c.v.y -= 9.8 * dt;
      c.m.position.addScaledVector(c.v, dt);
      if (c.m.position.y < 0.006) { c.m.position.y = 0.006; c.v.y = Math.abs(c.v.y) * 0.35; c.v.x *= 0.5; c.v.z *= 0.5; c.w.multiplyScalar(0.4); }
      c.m.rotation.x += c.w.x * dt; c.m.rotation.y += c.w.y * dt; c.m.rotation.z += c.w.z * dt;
      if (c.life <= 0) c.m.visible = false;
    }

    // --- HUD
    const hgt = el.clientHeight;
    const spreadNow = (stats.spread * lerp(1, adsK, adsE) + bloom) * (1 + moveAmt * 0.6);
    const gap = 3 + (Math.tan(rad(spreadNow)) / Math.tan(rad(camera.fov / 2))) * (hgt / 2);
    const [cl, cr, cu, cd] = cross.children as unknown as HTMLElement[];
    cl.style.left = -gap - 7 + 'px'; cr.style.left = gap + 'px'; cu.style.top = -gap - 7 + 'px'; cd.style.top = gap + 'px';
    cross.style.opacity = String((1 - smooth(0.3, 0.8, ads)) * (sprint ? 0.3 : 1));
    const scopeA = scoped ? smooth(0.8, 1, ads) * (1 - smooth(0.2, 0.6, cantE)) : 0;
    scope.style.opacity = String(scopeA);
    // a thermal sight shows the scene white-hot while you look through it
    const hot = stats.thermal && ads > 0.8 && cantE < 0.5;
    if (hot !== thermalOn) { thermalOn = hot; canvas.style.filter = hot ? 'grayscale(1) contrast(1.7) brightness(1.25)' : ''; }
    const onSide = !!side && cantE > 0.5;
    if (onSide !== reticleSide) { reticleSide = onSide; reticle.innerHTML = retFor(onSide ? side!.reticle : stats.reticle); }
    if (scoped && !onSide) reticle.style.opacity = '0';
    if ((!scoped || onSide) && reticle.firstChild) {
      if (onSide) tmpV.copy(side!.pos).setZ(side!.pos.z - 60); else tmpV.copy(S).setZ(S.z - 60);
      vmRoot.localToWorld(tmpV).project(vmCam);
      reticle.style.left = ((tmpV.x + 1) / 2) * el.clientWidth + 'px';
      reticle.style.top = ((1 - tmpV.y) / 2) * hgt + 'px';
      reticle.style.opacity = String(smooth(0.8, 1, ads) * (onSide ? smooth(0.7, 1, cantE) : 1) * (blocked() ? 0 : 1));
    }
    hitT = Math.max(0, hitT - dt);
    hitmark.style.opacity = String(Math.min(1, hitT / 0.1));
    if (toastT > 0) { toastT -= dt; if (toastT <= 0) toast.style.opacity = '0'; }

    // --- render
    vmScene.environmentRotation.setFromQuaternion(tmpQ.copy(camera.quaternion).invert());   // sky reflections follow where you face
    if (fx) {
      vmPass.enabled = vmAo.enabled = scopeA < 0.98;
      finish.uniforms.uTime.value = time;
      composer.render();
    } else {
      renderer.clear();
      renderer.render(scene, camera);
      if (scopeA < 0.98) { renderer.clearDepth(); renderer.render(vmScene, vmCam); }
    }
  };
  raf = requestAnimationFrame(tick);

  return () => {
    cancelAnimationFrame(raf);
    if (document.pointerLockElement === canvas) document.exitPointerLock();
    document.body.classList.remove('immersed');
    document.removeEventListener('pointerlockchange', onLock);
    document.documentElement.removeEventListener('mouseleave', onLeave);
    document.removeEventListener('mousemove', onMouseMove);
    document.removeEventListener('mousedown', onMouseDown);
    document.removeEventListener('mouseup', onMouseUp);
    window.removeEventListener('keydown', onKeyDown);
    window.removeEventListener('keyup', onKeyUp);
    unwatch();
    delete (window as any).__range;
    weapon.dispose();
    smoke.dispose();
    composer.dispose();
    env.dispose();
    renderer.dispose();
    renderer.forceContextLoss();   // release the GPU context now instead of whenever the browser collects it
  };
}
