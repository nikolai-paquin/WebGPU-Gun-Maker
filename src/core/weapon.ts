import * as THREE from 'three';
import { PARTS, computeStats, walk } from './manifest';
import { emitMaterial, FURNITURE_SLOTS, highlightMaterial, instantiate, MATERIALS } from './assets';
import type { BuildNode, PartDef, SocketDef, Stats } from './types';

export interface MountedPart {
  key: string;                 // socket path, '' for the receiver
  def: PartDef;
  root: THREE.Object3D;        // the part's own root (child of the parent's socket)
  holder: THREE.Group;         // wrapper used for exploded-view / reload offsets
  meshes: THREE.Mesh[];        // meshes belonging to this part only
  sockets: Map<string, THREE.Object3D>;
  fx: Map<string, THREE.Object3D>;
  bolts: THREE.Object3D[];     // anim_bolt nodes
  levers: THREE.Object3D[];    // anim_lever nodes: swing about props.leverPivot
  spins: THREE.Object3D[];     // anim_spin nodes: turn about the part's bore axis
  rounds: THREE.Object3D[];    // round_N nodes, top first
  depth: number;
}

export interface SocketPoint {
  key: string;                 // path of the socket
  socket: SocketDef;
  parentKey: string;
  ctx: string[];
  obj: THREE.Object3D;
  filled: boolean;
}

// local offsets (three space: -Z forward, +Y up) used by the exploded view, per slot
const EXPLODE: Record<string, [number, number, number]> = {
  barrel: [0, 0, -0.10], handguard: [0, -0.075, -0.05], muzzle: [0, 0, -0.07], stock: [0, 0, 0.09],
  grip: [0, -0.06, 0.01], magazine: [0, -0.10, 0], optic: [0, 0.07, 0], rail: [0, 0.035, 0],
  accessory: [0, 0.045, 0], slide: [0, 0.055, 0],
  choke: [0, 0, -0.06], muzzle_heavy: [0, 0, -0.09], underbarrel: [0, -0.08, -0.02], jaw: [0.09, 0, 0], carrier: [-0.06, 0, 0],
  piggyback: [0, 0.05, 0], cover: [0, -0.05, 0], offset: [0.06, 0.03, 0], blade: [0, 0, -0.12], guard: [0, 0.05, 0], pommel: [0, 0, 0.06],
};

export class Weapon {
  root = new THREE.Group();
  parts = new Map<string, MountedPart>();
  sockets: SocketPoint[] = [];
  stats: Stats;
  receiver: PartDef;
  private explode = 0;

  constructor(public build: BuildNode) {
    this.receiver = PARTS.get(build.part)!;
    this.stats = computeStats(build);
    walk(build, v => {
      if (!v.def || !v.node) return;
      const obj = instantiate(v.def.id);
      if (!obj) return;
      const holder = new THREE.Group();
      holder.name = 'holder:' + v.key;
      holder.add(obj);
      const mp: MountedPart = { key: v.key, def: v.def, root: obj, holder, meshes: [], sockets: new Map(), fx: new Map(), bolts: [], levers: [], spins: [], rounds: [], depth: v.depth };
      obj.traverse(o => {
        if (o.name.startsWith('socket_')) mp.sockets.set(o.name.slice(7), o);
        else if (o.name.startsWith('fx_')) mp.fx.set(o.name.slice(3), o);
        else if (o.name.startsWith('anim_bolt')) mp.bolts.push(o);
        else if (o.name.startsWith('anim_lever')) mp.levers.push(o);
        else if (o.name.startsWith('anim_spin')) mp.spins.push(o);
        else if (/^round_\d+/.test(o.name)) mp.rounds.push(o);
        const m = o as THREE.Mesh;
        if (m.isMesh) {
          mp.meshes.push(m); m.userData.partKey = v.key;
          // polymer on stocks, grips and handguards follows the furniture finish
          if (m.userData.mat === 'secondary' && FURNITURE_SLOTS.has(v.def!.slot)) { m.userData.mat = 'furniture'; m.material = MATERIALS.furniture; }
          if (m.userData.mapped) m.userData.matOverride = m.material;   // per-part material carrying the baked maps
        }
      });
      mp.rounds.sort((a, b) => parseInt(a.name.slice(6)) - parseInt(b.name.slice(6)));
      // per-part emitter colours
      if (v.def.props.laserColor || v.def.props.lumens) {
        const mat = emitMaterial(v.def.props.laserColor ?? '#fff4dd');
        for (const m of mp.meshes) if (m.userData.mat === 'emit') { m.material = mat; m.userData.matOverride = mat; }
      }
      this.parts.set(v.key, mp);
      if (v.key === '') this.root.add(holder);
      else {
        const parentKey = v.path.slice(0, -1).join('/');
        const sock = this.parts.get(parentKey)?.sockets.get(v.path[v.path.length - 1]);
        (sock ?? this.root).add(holder);
      }
    });
    walk(build, v => {
      if (!v.socket) return;
      const parentKey = v.path.slice(0, -1).join('/');
      const obj = this.parts.get(parentKey)?.sockets.get(v.socket.name);
      if (obj) this.sockets.push({ key: v.key, socket: v.socket, parentKey, ctx: v.ctx, obj, filled: !!v.def && this.parts.has(v.key) });
    });
    this.root.updateMatrixWorld(true);
  }

  partsBySlot(slot: string): MountedPart[] {
    return [...this.parts.values()].filter(p => p.def.slot === slot);
  }

  /** Position of a marker in weapon-root space. */
  private local(obj: THREE.Object3D): THREE.Vector3 {
    this.root.updateWorldMatrix(true, true);
    const p = obj.getWorldPosition(new THREE.Vector3());
    return this.root.worldToLocal(p);
  }

  /** The forward-most muzzle marker (muzzle device, else barrel, else the barrel socket). */
  muzzle(): THREE.Object3D {
    let best: THREE.Object3D | null = null, bz = Infinity;
    for (const p of this.parts.values()) {
      const m = p.fx.get('muzzle');
      if (!m) continue;
      const z = this.local(m).z;
      if (z < bz) { bz = z; best = m; }
    }
    return best ?? this.parts.get('')!.sockets.get('barrel') ?? this.root;
  }

  /** Aim point: the rear-most optic's sight marker, else the slide's, else the receiver's. */
  sight(): THREE.Object3D {
    let best: THREE.Object3D | null = null, bd = 99;
    for (const p of this.parts.values()) {
      if (p.def.slot !== 'optic') continue;
      const m = p.fx.get('sight');
      if (m && p.depth < bd) { bd = p.depth; best = m; }
    }
    if (best) return best;
    for (const p of this.parts.values()) if (p.def.slot === 'slide' && p.fx.get('sight')) return p.fx.get('sight')!;
    return this.parts.get('')!.fx.get('sight') ?? this.root;
  }

  /** A 1x sight on an offset mount beside the main optic: where it is, how far it leans (radians, + = to the right) and its reticle. */
  sideSight(): { pos: THREE.Vector3; roll: number; reticle: string } | null {
    for (const p of this.parts.values()) {
      const m = p.def.slot === 'offset' ? p.fx.get('sight') : undefined;
      if (!m) continue;
      this.root.updateWorldMatrix(true, true);
      const q = this.root.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(m.getWorldQuaternion(new THREE.Quaternion()));
      const up = new THREE.Vector3(0, 1, 0).applyQuaternion(q);
      return { pos: this.local(m), roll: Math.atan2(up.x, up.y), reticle: (p.def.props.reticle as string) ?? 'dot' };
    }
    return null;
  }

  sightLocal(): THREE.Vector3 {
    const s = this.sight();
    if (s === this.root) {
      const bb = this.receiver.bbox;
      return new THREE.Vector3(0, bb.max[1] + 0.02, (bb.min[2] + bb.max[2]) / 2);
    }
    return this.local(s);
  }
  muzzleLocal(): THREE.Vector3 { return this.local(this.muzzle()); }

  eject(): THREE.Object3D | null {
    for (const p of this.parts.values()) { const e = p.fx.get('eject'); if (e) return e; }
    return null;
  }

  emitters(): { obj: THREE.Object3D; part: MountedPart }[] {
    const out: { obj: THREE.Object3D; part: MountedPart }[] = [];
    for (const p of this.parts.values()) {
      const e = p.fx.get('emit');
      if (e && (p.def.props.laserColor || p.def.props.lumens)) out.push({ obj: e, part: p });
    }
    return out;
  }

  /** 0 = assembled, 1 = fully exploded. */
  setExplode(t: number): void {
    this.explode = t;
    for (const p of this.parts.values()) {
      const e = EXPLODE[p.def.slot];
      if (e) p.holder.position.set(e[0] * t, e[1] * t, e[2] * t);
    }
  }

  /** Slide / bolt reciprocation. t: 0 = in battery, 1 = fully back. */
  /** Turn a node about an axis through a point of its part (all in the part's own space), from its rest pose. */
  private static turn(o: THREE.Object3D, part: THREE.Object3D, pivot: THREE.Vector3, axis: THREE.Vector3, angle: number): void {
    if (!o.userData.rest) o.userData.rest = { p: o.position.clone(), q: o.quaternion.clone() };
    const rest = o.userData.rest as { p: THREE.Vector3; q: THREE.Quaternion };
    o.position.copy(rest.p); o.quaternion.copy(rest.q);
    if (!angle || !o.parent) return;
    part.updateWorldMatrix(true, false); o.parent.updateWorldMatrix(true, false);
    const c = o.parent.worldToLocal(part.localToWorld(pivot.clone()));
    const a = o.parent.worldToLocal(part.localToWorld(pivot.clone().add(axis))).sub(c).normalize();
    const q = new THREE.Quaternion().setFromAxisAngle(a, angle);
    o.position.sub(c).applyQuaternion(q).add(c);
    o.quaternion.premultiply(q);
  }

  /** Lever actions: 0 = closed, 1 = swung fully open (props.leverAngle degrees about props.leverPivot, given in Blender part space). */
  setLever(t: number): void {
    for (const p of this.parts.values()) {
      if (!p.levers.length) continue;
      const lp = (p.def.props.leverPivot as number[] | undefined) ?? [0, 0, 0];
      const pivot = new THREE.Vector3(lp[0], lp[2], -lp[1]);   // Blender (x, y, z) -> three (x, z, -y)
      const angle = THREE.MathUtils.degToRad((p.def.props.leverAngle as number | undefined) ?? 55) * t;
      for (const o of p.levers) Weapon.turn(o, p.root, pivot, new THREE.Vector3(1, 0, 0), angle);
    }
  }

  /** Rotary barrels: turn every anim_spin node about its part's bore axis. */
  setSpin(angle: number): void {
    for (const p of this.parts.values()) for (const o of p.spins) Weapon.turn(o, p.root, new THREE.Vector3(), new THREE.Vector3(0, 0, 1), angle);
  }

  setBolt(t: number): void {
    for (const p of this.parts.values()) {
      const travel = p.def.props.boltTravel ?? p.def.props.travel ?? 0.04;
      if (p.def.props.reciprocates) {
        const e = EXPLODE[p.def.slot];
        p.holder.position.z = (e ? e[2] * this.explode : 0) + travel * t;
      }
      for (const b of p.bolts) {
        if (b.userData.z0 === undefined) b.userData.z0 = b.position.z;
        b.position.z = b.userData.z0 + travel * t;
      }
    }
  }

  /** Pump-action forend: slides the whole `props.pumps` part back (t = 1) and forward (t = 0). */
  setPump(t: number): void {
    for (const p of this.parts.values()) if (p.def.props.pumps) p.holder.position.z = (p.def.props.travel ?? 0.09) * t;
  }

  /** Revolver cylinder: turns `props.cylinder` parts about the bore axis. */
  setCylinder(angle: number): void {
    for (const p of this.parts.values()) if (p.def.props.cylinder) p.root.rotation.z = angle;
  }

  /** Show only as many visible cartridges as there are rounds left. */
  setAmmo(n: number): void {
    for (const p of this.partsBySlot('magazine')) p.rounds.forEach((r, i) => { r.visible = i < n; });
  }

  highlight(key: string | null, selected: string | null): void {
    for (const p of this.parts.values()) {
      const on = p.key === key || p.key === selected;
      for (const m of p.meshes) {
        const base = (m.userData.matOverride as THREE.MeshStandardMaterial) ?? MATERIALS[m.userData.mat as string];
        m.material = on && !base.transparent ? highlightMaterial(base, p.key === key ? 1 : 0.55) : base;
      }
    }
  }

  bounds(): THREE.Box3 {
    const box = new THREE.Box3();
    this.root.updateWorldMatrix(true, true);
    for (const p of this.parts.values()) for (const m of p.meshes) box.expandByObject(m);
    return box;
  }

  dispose(): void {
    this.root.removeFromParent();
  }
}
