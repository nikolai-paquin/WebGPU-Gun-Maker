import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { adoptWearAttribute, applyDetail } from '../core/surface';

/**
 * Rigged, skinned gloved hands for the first-person view.
 *
 * The mesh and armature come from blender/hands.py (public/hands/hand.glb, a right hand; the left is mirrored).
 * Each hand is exposed as a group in "grip space", the convention the range uses to place hands:
 *   the gripped object is a bar along local +Y through the origin, fingers wrap its front (-Z),
 *   the wrist leaves toward +Z, and the palm is on +X (right hand) or -X (left hand).
 * Finger bones are posed by curling about their local X axis; `setOpen` blends grip -> relaxed.
 * The wrist stub has its own bone, aimed at the elbow each frame so the wrist bends naturally into the sleeve.
 */
export interface HandShape { a: number; b: number; trigger?: boolean }   // half-width / half-depth of what is gripped

let template: THREE.Object3D | null = null;

const fabric = applyDetail(new THREE.MeshStandardMaterial({ color: 0x2a2d30, roughness: 0.93 }),
  { grain: 260, bump: 0.00011, wearable: 0, wearColor: 0x2a2d30, wearMetal: 0, wearRough: 0.9, variation: 1.4 });
const leather = applyDetail(new THREE.MeshStandardMaterial({ color: 0x151617, roughness: 0.58 }),
  { grain: 120, bump: 0.00006, wearable: 0.5, wearColor: 0x2b2a28, wearMetal: 0, wearRough: 0.42, variation: 1.8 });
const guard = applyDetail(new THREE.MeshStandardMaterial({ color: 0x0d0e0f, roughness: 0.36, metalness: 0.1 }),
  { grain: 90, bump: 0.00002, wearable: 0.6, wearColor: 0x3a3b3d, wearMetal: 0, wearRough: 0.3, variation: 1 });
const sleeveMat = applyDetail(new THREE.MeshStandardMaterial({ color: 0x4b5057, roughness: 0.97 }),
  { grain: 190, bump: 0.00016, wearable: 0, wearColor: 0x4b5057, wearMetal: 0, wearRough: 1, variation: 1.6 });
const MATS: Record<string, THREE.Material> = { glove_fabric: fabric, glove_leather: leather, glove_guard: guard };

export async function loadHands(): Promise<void> {
  if (template) return;
  const gltf = await new GLTFLoader().loadAsync(import.meta.env.BASE_URL + 'hands/hand.glb?v=2');
  gltf.scene.traverse(o => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.material = MATS[(m.material as THREE.Material).name] ?? fabric;
    adoptWearAttribute(m.geometry);
    m.frustumCulled = false;
    m.castShadow = true; m.receiveShadow = true;
  });
  template = gltf.scene;
}

const X = new THREE.Vector3(1, 0, 0), UP = new THREE.Vector3(0, 1, 0);
const lerp = THREE.MathUtils.lerp;

// [knuckle, middle joint, end joint] curl in radians
type Curl = [number, number, number];
const OPEN: Curl = [0.14, 0.2, 0.14];
const TRIGGER: Curl = [0.3, 0.28, 0.18];

class Hand {
  group = new THREE.Group();            // grip space
  private bones = new Map<string, THREE.Bone>();
  private rest = new Map<string, THREE.Quaternion>();
  private grip: Curl[] = [];
  private thumbGrip: Curl;
  private handBone!: THREE.Bone;
  private forearm!: THREE.Bone;
  private restDir = new THREE.Vector3();

  constructor(side: 1 | -1, shape: HandShape) {
    const model = SkeletonUtils.clone(template!);
    model.traverse(o => {
      const b = o as THREE.Bone;
      if (b.isBone) { this.bones.set(b.name, b); this.rest.set(b.name, b.quaternion.clone()); }
    });
    // the mesh is also called 'hand', so the loader may have suffixed the bone's name
    this.handBone = (this.bones.get('hand') ?? [...this.bones.values()].find(b => b.name.startsWith('hand')))!;
    this.forearm = this.bones.get('forearm')!;
    this.restDir.copy(UP).applyQuaternion(this.forearm.quaternion).normalize();   // forearm bone direction in hand-bone space

    // place the model so the gripped bar runs through the curl of the fingers
    const { a } = shape;
    const fit = new THREE.Group();
    const R = new THREE.Matrix4().makeBasis(new THREE.Vector3(0, -1, 0), new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 0, 1));
    fit.quaternion.setFromRotationMatrix(R);
    const c = new THREE.Vector3(-0.004, -(0.013 + a), -0.097);     // bar centre in hand space
    fit.position.copy(c).applyMatrix4(R).negate();
    fit.add(model);
    if (side === 1) this.group.add(fit);
    else { const mirror = new THREE.Group(); mirror.scale.x = -1; mirror.add(fit); this.group.add(mirror); }

    // thicker objects need a more open grip
    const t = THREE.MathUtils.clamp((a - 0.014) / 0.014, 0, 1);
    const base: Curl = [lerp(1.2, 0.72, t), lerp(1.5, 1.12, t), lerp(0.9, 0.62, t)];
    for (let i = 0; i < 4; i++) this.grip.push(i === 0 && shape.trigger ? TRIGGER : [base[0] + i * 0.05, base[1] + i * 0.04, base[2]]);
    this.thumbGrip = [lerp(0.5, 0.3, t), lerp(0.55, 0.4, t), lerp(0.5, 0.35, t)];
    this.setOpen(0);
  }

  private curl(name: string, angle: number): void {
    const b = this.bones.get(name);
    if (b) b.quaternion.copy(this.rest.get(name)!).multiply(q.setFromAxisAngle(X, -angle));
  }

  /** 0 = gripping, 1 = relaxed open hand. */
  setOpen(k: number): void {
    for (let f = 0; f < 4; f++) for (let j = 0; j < 3; j++) this.curl(`f${f}_${j}`, lerp(this.grip[f][j], OPEN[j], k));
    // thumb: swing the base across the palm (opposition), then curl the two end joints round the grip
    const T = ((globalThis as any).__thumb as number[] | undefined) ?? THUMB_POSE;
    const g = 1 - k;
    const t0 = this.bones.get('t_0');
    if (t0) t0.quaternion.copy(this.rest.get('t_0')!).multiply(q.setFromEuler(e.set(T[0] * g, T[1] * g, T[2] * g)));
    this.curl('t_1', lerp(this.thumbGrip[1] * T[3], 0.1, k));
    this.curl('t_2', lerp(this.thumbGrip[2] * T[4], 0.1, k));
  }

  wristWorld(out: THREE.Vector3): THREE.Vector3 { return this.handBone.getWorldPosition(out); }

  /** Bends the wrist stub toward the elbow (limited, so the wrist never folds). */
  aimForearm(elbow: THREE.Vector3): void {
    this.group.updateMatrixWorld(true);
    const d = this.handBone.worldToLocal(v.copy(elbow)).sub(this.forearm.position).normalize();
    const ang = this.restDir.angleTo(d);
    q.setFromUnitVectors(this.restDir, d);
    if (ang > 1.0) q.slerp(qI, 1 - 1.0 / ang);
    this.forearm.quaternion.copy(q).multiply(this.rest.get('forearm')!);
  }
}
const q = new THREE.Quaternion(), qI = new THREE.Quaternion(), v = new THREE.Vector3();
const e = new THREE.Euler();
const THUMB_POSE = [-0.45, 0, -0.95, 1.3, 1.3];   // t_0 euler x,y,z then multipliers for the two end joints

function buildSleeve(): THREE.Mesh {
  // jacket sleeve: a hem at the wrist, a few soft folds, widening toward the elbow
  const pts: [number, number][] = [[0.0, 0.0], [0.0355, 0.0], [0.038, 0.004], [0.0385, 0.012], [0.037, 0.02], [0.0395, 0.05], [0.039, 0.08], [0.043, 0.13],
    [0.0425, 0.17], [0.047, 0.25], [0.051, 0.38], [0.0, 0.38]];
  const geo = new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), 28);
  adoptWearAttribute(geo);
  const m = new THREE.Mesh(geo, sleeveMat);
  m.scale.set(1, 1, 0.86);   // forearms are slightly oval
  m.castShadow = true; m.receiveShadow = true;
  m.frustumCulled = false;
  return m;
}

export interface Hands {
  right: THREE.Group;
  left: THREE.Group;
  /** Show or hide the hands; `left = false` keeps the support hand away (a one-handed blade). */
  setVisible(v: boolean, left?: boolean): void;
  /** Relaxes the support hand's fingers (0 gripping .. 1 open), used while it travels between holds. */
  setLeftOpen(k: number): void;
  /** Call after both hand transforms are set; bends the wrists and points the sleeves at the (camera-space) elbows. */
  updateArms(): void;
}

export function createHands(scene: THREE.Scene, rightShape: HandShape, leftShape: HandShape): Hands {
  const R = new Hand(1, rightShape), L = new Hand(-1, leftShape);
  const armR = buildSleeve(), armL = buildSleeve();
  scene.add(R.group, L.group, armR, armL);

  const elbowR = new THREE.Vector3(0.3, -0.5, 0.12), elbowL = new THREE.Vector3(-0.36, -0.52, 0.02);
  const w = new THREE.Vector3(), dir = new THREE.Vector3();
  const aim = (arm: THREE.Mesh, hand: Hand, elbow: THREE.Vector3) => {
    hand.aimForearm(elbow);
    hand.group.updateMatrixWorld(true);
    hand.wristWorld(w);
    dir.copy(elbow).sub(w).normalize();
    arm.position.copy(w).addScaledVector(dir, 0.018);
    arm.quaternion.setFromUnitVectors(UP, dir);
  };

  return {
    right: R.group, left: L.group,
    setVisible(vis, left = true) { R.group.visible = armR.visible = vis; L.group.visible = armL.visible = vis && left; },
    setLeftOpen(k) { L.setOpen(k); },
    updateArms() { aim(armR, R, elbowR); aim(armL, L, elbowL); },
  };
}
