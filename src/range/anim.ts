/**
 * Procedural first-person weapon animation clips.
 *
 * A clip is a set of keyframed tracks over normalised time u (0..1):
 *   px py pz   additive gun offset in metres (camera space: +x right, +y up, +z toward the shooter)
 *   rx ry rz   additive gun rotation in radians (rx + = muzzle up, ry + = muzzle left, rz - = top rolls right)
 *   mag        0 = seated, 1 = fully out (and out of frame)
 *   bolt       0 = in battery, 1 = locked back (overrides the firing cycle while present)
 * plus `lh`, the support hand's anchor over time (support, mag, pouch, bolt, rack),
 * and `events` fired once when u passes them (sounds, ammo changes, hit checks).
 */
export type Key = [number, number];
export interface Clip {
  name: string;
  dur: number;
  tracks: Record<string, Key[]>;
  lh?: [number, string][];
  /** Firing hand anchor over time (grip, boltR). Defaults to staying on the grip. */
  rh?: [number, string][];
  events?: [number, string][];
  /** May be interrupted by firing or aiming (inspect). */
  cancelable?: boolean;
}

const ease = (x: number) => x * x * (3 - 2 * x);

function sample(keys: Key[], u: number): number {
  if (u <= keys[0][0]) return keys[0][1];
  for (let i = 0; i < keys.length - 1; i++) {
    const [u0, v0] = keys[i], [u1, v1] = keys[i + 1];
    if (u <= u1) return v0 + (v1 - v0) * ease((u - u0) / Math.max(1e-6, u1 - u0));
  }
  return keys[keys.length - 1][1];
}

export class Animator {
  clip: Clip | null = null;
  u = 0;
  private dur = 1;
  onEvent: (name: string) => void = () => {};
  onEnd: (clip: Clip) => void = () => {};

  get busy(): boolean { return this.clip !== null; }
  is(name: string): boolean { return this.clip?.name === name; }

  play(clip: Clip, dur?: number): void {
    this.clip = clip;
    this.dur = dur ?? clip.dur;
    this.u = 0;
  }
  stop(): void { this.clip = null; }

  update(dt: number): void {
    const c = this.clip;
    if (!c) return;
    const before = this.u;
    this.u = Math.min(1, this.u + dt / this.dur);
    for (const [at, name] of c.events ?? []) if (before <= at && this.u > at) this.onEvent(name);
    if (this.u >= 1) { this.clip = null; this.onEnd(c); }
  }

  has(track: string): boolean { return !!this.clip?.tracks[track]; }
  get(track: string, fallback = 0): number {
    const k = this.clip?.tracks[track];
    return k ? sample(k, this.u) : fallback;
  }

  /** Hand anchors to blend between right now ('lh' support hand, 'rh' firing hand). */
  lh(which: 'lh' | 'rh' = 'lh'): { a: string; b: string; k: number } {
    const keys = this.clip?.[which];
    const rest = which === 'lh' ? 'support' : 'grip';
    if (!keys) return { a: rest, b: rest, k: 0 };
    if (this.u <= keys[0][0]) return { a: keys[0][1], b: keys[0][1], k: 0 };
    for (let i = 0; i < keys.length - 1; i++) {
      if (this.u <= keys[i + 1][0]) return { a: keys[i][1], b: keys[i + 1][1], k: ease((this.u - keys[i][0]) / Math.max(1e-6, keys[i + 1][0] - keys[i][0])) };
    }
    const last = keys[keys.length - 1][1];
    return { a: last, b: last, k: 0 };
  }
}

/** Builds a track that eases into `v` by u=a, holds, and returns to 0 between b and 1. */
const hold = (v: number, a: number, b: number): Key[] => [[0, 0], [a, v], [b, v], [1, 0]];

/** The clip set for a weapon. Long guns and pistols move differently, as in the reference footage. */
export function makeClips(pistol: boolean): Record<string, Clip> {
  // "workspace" pose: weapon pulled in, muzzle up and left, rolled so the magwell faces the support hand
  const tilt = (a: number, b: number, s = 1): Record<string, Key[]> => pistol
    ? { rx: hold(0.4 * s, a, b), ry: hold(0.22 * s, a, b), rz: hold(-0.45 * s, a, b), px: hold(-0.04 * s, a, b), py: hold(0.05 * s, a, b), pz: hold(0.1 * s, a, b) }
    : { rx: hold(0.34 * s, a, b), ry: hold(0.3 * s, a, b), rz: hold(-0.62 * s, a, b), px: hold(-0.07 * s, a, b), py: hold(0.05 * s, a, b), pz: hold(0.03 * s, a, b) };

  const reloadTactical: Clip = pistol ? {
    name: 'reload', dur: 1.6,
    tracks: { ...tilt(0.12, 0.8), mag: [[0, 0], [0.1, 0], [0.24, 1], [0.44, 1], [0.66, 0], [1, 0]] },
    lh: [[0, 'support'], [0.08, 'support'], [0.26, 'pouch'], [0.4, 'pouch'], [0.46, 'mag'], [0.68, 'mag'], [0.86, 'support'], [1, 'support']],
    events: [[0.11, 'magOut'], [0.36, 'swap'], [0.66, 'magIn']],
  } : {
    name: 'reload', dur: 2.2,
    tracks: { ...tilt(0.12, 0.82), mag: [[0, 0], [0.16, 0], [0.34, 1], [0.5, 1], [0.7, 0], [1, 0]] },
    lh: [[0, 'support'], [0.05, 'support'], [0.16, 'mag'], [0.72, 'mag'], [0.9, 'support'], [1, 'support']],
    events: [[0.17, 'magOut'], [0.42, 'swap'], [0.7, 'magIn']],
  };

  const reloadEmpty: Clip = pistol ? {
    name: 'reload', dur: 1.9,
    tracks: { ...tilt(0.1, 0.84), mag: [[0, 0], [0.08, 0], [0.2, 1], [0.38, 1], [0.58, 0], [1, 0]], bolt: [[0, 1], [0.72, 1], [0.76, 0], [1, 0]] },
    lh: [[0, 'support'], [0.06, 'support'], [0.22, 'pouch'], [0.34, 'pouch'], [0.4, 'mag'], [0.6, 'mag'], [0.8, 'support'], [1, 'support']],
    events: [[0.09, 'magOut'], [0.3, 'swap'], [0.58, 'magIn'], [0.72, 'boltRelease']],
  } : {
    name: 'reload', dur: 2.7,
    tracks: { ...tilt(0.1, 0.84), mag: [[0, 0], [0.12, 0], [0.26, 1], [0.4, 1], [0.56, 0], [1, 0]], bolt: [[0, 1], [0.745, 1], [0.775, 0], [1, 0]] },
    lh: [[0, 'support'], [0.04, 'support'], [0.12, 'mag'], [0.58, 'mag'], [0.68, 'bolt'], [0.78, 'bolt'], [0.93, 'support'], [1, 'support']],
    events: [[0.13, 'magOut'], [0.33, 'swap'], [0.56, 'magIn'], [0.745, 'boltRelease']],
  };

  const loadPose = (v: number): Record<string, Key[]> => ({ rz: [[0, -0.3 * v], [1, -0.3 * v]], rx: [[0, 0.16 * v], [1, 0.16 * v]], py: [[0, 0.03 * v], [1, 0.03 * v]], px: [[0, -0.03 * v], [1, -0.03 * v]] });
  return {
    reloadTactical, reloadEmpty,
    // pump action: forend back (ejects), forward (chambers)
    pump: {
      name: 'cycle', dur: 0.5,
      tracks: { pump: [[0, 0], [0.4, 1], [0.52, 1], [0.92, 0], [1, 0]], pz: [[0, 0], [0.38, 0.014], [0.9, -0.008], [1, 0]], rx: [[0, 0], [0.38, 0.035], [0.9, -0.01], [1, 0]], rz: [[0, 0], [0.4, -0.03], [1, 0]] },
      events: [[0.3, 'pumpBack'], [0.36, 'eject'], [0.86, 'pumpFwd']],
    },
    // bolt action: firing hand lifts the handle, draws the bolt back (ejects), drives it home
    boltCycle: {
      name: 'cycle', dur: 1.0,
      tracks: { bolt: [[0, 0], [0.2, 0], [0.42, 1], [0.56, 1], [0.82, 0], [1, 0]], rz: hold(-0.1, 0.18, 0.84), rx: hold(0.03, 0.18, 0.84), pz: [[0, 0], [0.4, 0.012], [0.82, -0.006], [1, 0]] },
      rh: [[0, 'grip'], [0.17, 'boltR'], [0.84, 'boltR'], [1, 'grip']],
      events: [[0.2, 'boltOpen'], [0.4, 'eject'], [0.8, 'boltClose']],
    },
    // tube magazines load one round at a time: ease into the loading pose, repeat loadShell, ease out
    loadStart: { name: 'loadStart', dur: 0.28, tracks: { rz: [[0, 0], [1, -0.3]], rx: [[0, 0], [1, 0.16]], py: [[0, 0], [1, 0.03]], px: [[0, 0], [1, -0.03]] }, lh: [[0, 'support'], [1, 'pouch']] },
    loadShell: {
      name: 'loadShell', dur: 0.5, tracks: { ...loadPose(1), pz: [[0, 0], [0.62, 0], [0.7, 0.006], [1, 0]] },
      lh: [[0, 'pouch'], [0.12, 'pouch'], [0.55, 'port'], [0.72, 'port'], [1, 'pouch']],
      events: [[0.64, 'shellIn']],
    },
    loadEnd: { name: 'loadEnd', dur: 0.3, tracks: { rz: [[0, -0.3], [1, 0]], rx: [[0, 0.16], [1, 0]], py: [[0, 0.03], [1, 0]], px: [[0, -0.03], [1, 0]] }, lh: [[0, 'pouch'], [1, 'support']] },
    // revolver: swing the cylinder out, dump the empties, drop in a speed-loader, close
    revolverReload: {
      name: 'reload', dur: 2.6,
      tracks: { ...tilt(0.1, 0.86), cyl: [[0, 0], [0.1, 0], [0.2, 1], [0.74, 1], [0.84, 0], [1, 0]], rx: [[0, 0], [0.12, 0.4], [0.24, 0.95], [0.36, 0.4], [0.86, 0.4], [1, 0]] },
      lh: [[0, 'support'], [0.1, 'mag'], [0.22, 'mag'], [0.4, 'pouch'], [0.52, 'pouch'], [0.62, 'mag'], [0.84, 'mag'], [0.95, 'support'], [1, 'support']],
      events: [[0.12, 'cylOpen'], [0.26, 'dump'], [0.6, 'swap'], [0.66, 'magIn'], [0.82, 'cylClose']],
    },
    // no magazine fitted: single-load and rack
    reloadSingle: {
      name: 'reload', dur: 1.1, tracks: { ...tilt(0.2, 0.75, 0.6), bolt: [[0, 0], [0.3, 0], [0.45, 1], [0.6, 1], [0.7, 0], [1, 0]] },
      lh: [[0, 'support'], [0.3, 'rack'], [0.7, 'rack'], [0.92, 'support'], [1, 'support']],
      events: [[0.45, 'rack'], [0.6, 'chamber']],
    },
    equip: {
      name: 'equip', dur: 0.55,
      tracks: { py: [[0, -0.4], [1, 0]], rx: [[0, -0.95], [0.75, 0.05], [1, 0]], rz: [[0, 0.35], [1, 0]], ry: [[0, 0.3], [1, 0]] },
      events: [[0.55, 'handling']],
    },
    holster: {
      name: 'holster', dur: 0.32,
      tracks: { py: [[0, 0], [1, -0.45]], rx: [[0, 0], [1, -1.0]], rz: [[0, 0], [1, 0.35]] },
      events: [[0.1, 'handling']],
    },
    inspect: {
      name: 'inspect', dur: 3.6, cancelable: true,
      tracks: {
        rz: [[0, 0], [0.14, -0.95], [0.42, -1.0], [0.58, 0.75], [0.84, 0.8], [1, 0]],
        ry: [[0, 0], [0.14, 0.45], [0.42, 0.52], [0.58, -0.3], [0.84, -0.36], [1, 0]],
        rx: [[0, 0], [0.14, 0.26], [0.84, 0.2], [1, 0]],
        px: [[0, 0], [0.14, -0.06], [0.42, -0.06], [0.58, -0.02], [0.84, -0.02], [1, 0]],
        py: [[0, 0], [0.14, 0.045], [0.84, 0.045], [1, 0]],
        pz: [[0, 0], [0.14, 0.03], [0.84, 0.03], [1, 0]],
      },
      lh: [[0, 'support'], [0.08, 'support'], [0.2, 'pouch'], [0.86, 'pouch'], [0.97, 'support'], [1, 'support']],
      events: [[0.12, 'handling'], [0.52, 'handling']],
    },
    melee: {
      name: 'melee', dur: 0.5,
      tracks: {
        pz: [[0, 0], [0.26, 0.09], [0.46, -0.24], [0.7, -0.1], [1, 0]],
        ry: [[0, 0], [0.26, 0.55], [0.46, 0.2], [1, 0]],
        rx: [[0, 0], [0.26, 0.12], [0.46, -0.16], [1, 0]],
        rz: [[0, 0], [0.3, -0.5], [1, 0]],
        px: [[0, 0], [0.3, -0.07], [1, 0]],
      },
      events: [[0.43, 'melee']],
    },
    modeSwitch: {
      name: 'modeSwitch', dur: 0.28, cancelable: true,
      tracks: { rz: [[0, 0], [0.4, -0.16], [1, 0]], rx: [[0, 0], [0.4, 0.04], [1, 0]] },
      events: [[0.36, 'click']],
    },
    dryFire: { name: 'dryFire', dur: 0.16, cancelable: true, tracks: { rx: [[0, 0], [0.3, -0.014], [1, 0]], pz: [[0, 0], [0.3, -0.003], [1, 0]] } },
    // stovepipe: tap the magazine, roll the port down, rack the case out
    clearStovepipe: {
      name: 'clear', dur: 1.3,
      tracks: {
        rz: hold(-0.75, 0.24, 0.74), rx: hold(0.16, 0.24, 0.74), py: hold(0.02, 0.24, 0.74), pz: hold(0.04, 0.24, 0.74),
        bolt: [[0, 0.45], [0.36, 0.45], [0.47, 1], [0.58, 1], [0.64, 0], [1, 0]],
      },
      lh: [[0, 'support'], [0.06, 'mag'], [0.16, 'mag'], [0.34, 'rack'], [0.62, 'rack'], [0.88, 'support'], [1, 'support']],
      events: [[0.12, 'tap'], [0.46, 'rackClear']],
    },
    // double feed: lock back, strip the magazine, rack twice, reseat, release
    clearDoubleFeed: {
      name: 'clear', dur: 3.3,
      tracks: {
        ...tilt(0.08, 0.88),
        bolt: [[0, 0.6], [0.07, 0.6], [0.12, 1], [0.34, 1], [0.38, 0.25], [0.43, 1], [0.48, 0.25], [0.53, 1], [0.82, 1], [0.87, 0], [1, 0]],
        mag: [[0, 0], [0.16, 0], [0.28, 1], [0.6, 1], [0.76, 0], [1, 0]],
      },
      lh: [[0, 'support'], [0.04, 'rack'], [0.13, 'rack'], [0.17, 'mag'], [0.29, 'mag'], [0.34, 'rack'], [0.54, 'rack'], [0.6, 'mag'], [0.77, 'mag'], [0.82, 'rack'], [0.88, 'rack'], [0.96, 'support'], [1, 'support']],
      events: [[0.11, 'rack'], [0.17, 'magOut'], [0.37, 'rackClear'], [0.47, 'rackClear'], [0.76, 'magIn'], [0.83, 'boltRelease']],
    },
  };
}
