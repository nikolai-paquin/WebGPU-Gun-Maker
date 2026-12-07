import type { BuildNode, PartDef, SocketDef, Stats } from './types';

export const SLOT_LABEL: Record<string, string> = {
  receiver: 'Receiver', slide: 'Slide', barrel: 'Barrel', muzzle: 'Muzzle', handguard: 'Handguard',
  stock: 'Stock', grip: 'Grip', magazine: 'Magazine', optic: 'Optic', rail: 'Rail', accessory: 'Accessory',
  choke: 'Choke', muzzle_heavy: 'Muzzle', underbarrel: 'Under-barrel', jaw: 'Jaw', carrier: 'Shell carrier',
  piggyback: 'Top sight', cover: 'Suppressor cover', offset: 'Side sight', blade: 'Blade', guard: 'Guard', pommel: 'Pommel',
};

/** Where the site is served from: './' in a build, so it also works under a sub-path such as GitHub Pages. */
export const BASE = import.meta.env.BASE_URL;

export const PARTS = new Map<string, PartDef>();
export let ALL: PartDef[] = [];

export async function loadManifest(): Promise<void> {
  const res = await fetch(BASE + 'parts/manifest.json', { cache: 'no-store' });
  const data = await res.json();
  ALL = data.parts as PartDef[];
  PARTS.clear();
  for (const p of ALL) PARTS.set(p.id, p);
}

export const receivers = () => ALL.filter(p => p.slot === 'receiver');

/** Tags a socket offers, including tags inherited through a rail from the socket the rail sits in. */
export function contextTags(parent: PartDef, socket: SocketDef, parentCtx: string[]): string[] {
  return parent.slot === 'rail' ? [...socket.tags, ...parentCtx] : socket.tags;
}

export function fits(part: PartDef, socket: SocketDef, ctx: string[]): boolean {
  if (part.slot !== socket.slot) return false;
  return part.fits.length === 0 || part.fits.some(t => ctx.includes(t));
}

export function compatible(socket: SocketDef, ctx: string[]): PartDef[] {
  return ALL.filter(p => fits(p, socket, ctx));
}

// ----------------------------------------------------------------------------- build tree

/**
 * Default build of a part. A socket default may be a chain, "rail_long>acc_bipod": mount the first part, then put
 * the next one into the first socket of it that accepts that slot (so a platform can ship a rail with a bipod on it).
 */
export function defaultNode(spec: string, depth = 0): BuildNode {
  const [partId, ...chain] = spec.split('>');
  const def = PARTS.get(partId)!;
  const node: BuildNode = { part: partId, children: {} };
  if (depth > 6) return node;
  let pending = chain.join('>');
  for (const s of def.sockets) {
    let want = s.default ?? '';
    const next = pending ? PARTS.get(pending.split('>')[0]) : undefined;
    if (next && next.slot === s.slot) { want = pending; pending = ''; }
    const d = want ? PARTS.get(want.split('>')[0]) : undefined;
    node.children[s.name] = d && d.slot === s.slot ? defaultNode(want, depth + 1) : null;
  }
  return node;
}

export interface Visit {
  node: BuildNode | null;        // null = empty socket
  def: PartDef | null;
  path: string[];                // socket names from the root
  key: string;                   // path joined with '/', '' for root
  socket: SocketDef | null;      // socket this node sits in (null for root)
  parent: PartDef | null;
  ctx: string[];                 // context tags of that socket
  depth: number;
}

/** Depth-first walk over every part and every empty socket. */
export function walk(root: BuildNode, cb: (v: Visit) => void): void {
  const rec = (node: BuildNode, path: string[], socket: SocketDef | null, parent: PartDef | null, ctx: string[]) => {
    const def = PARTS.get(node.part);
    if (!def) return;
    cb({ node, def, path, key: path.join('/'), socket, parent, ctx, depth: path.length });
    for (const s of def.sockets) {
      const childCtx = contextTags(def, s, ctx);
      const child = node.children[s.name];
      const p = [...path, s.name];
      if (child && PARTS.has(child.part)) rec(child, p, s, def, childCtx);
      else cb({ node: null, def: null, path: p, key: p.join('/'), socket: s, parent: def, ctx: childCtx, depth: p.length });
    }
  };
  rec(root, [], null, null, []);
}

export function getNode(root: BuildNode, path: string[]): BuildNode | null {
  let n: BuildNode | null = root;
  for (const s of path) { n = n?.children[s] ?? null; if (!n) return null; }
  return n;
}

/** Returns a new tree with `partId` (or nothing) mounted at `path`. Keeps existing grandchildren where they still fit. */
export function setPart(root: BuildNode, path: string[], partId: string | null): BuildNode {
  const copy: BuildNode = JSON.parse(JSON.stringify(root));
  if (path.length === 0) return partId ? defaultNode(partId) : copy;
  const parent = getNode(copy, path.slice(0, -1));
  if (!parent) return copy;
  const name = path[path.length - 1];
  if (!partId) { parent.children[name] = null; return copy; }
  const old = parent.children[name];
  const fresh = defaultNode(partId);
  if (old) {
    const def = PARTS.get(partId)!;
    for (const s of def.sockets) {
      if (!(s.name in old.children)) continue;
      const kept = old.children[s.name];
      if (kept === null) fresh.children[s.name] = null;
      else if (PARTS.get(kept.part)?.slot === s.slot && fits(PARTS.get(kept.part)!, s, [...s.tags, ...contextOf(copy, path)])) fresh.children[s.name] = kept;
    }
  }
  parent.children[name] = fresh;
  return copy;
}

function contextOf(root: BuildNode, path: string[]): string[] {
  let ctx: string[] = [];
  walk(root, v => { if (v.key === path.join('/')) ctx = v.ctx; });
  return ctx;
}

/** Drops parts that no longer exist or no longer fit (after manifest changes). */
export function sanitize(root: BuildNode): BuildNode | null {
  if (!PARTS.has(root.part)) return null;
  const rec = (node: BuildNode, ctx: string[]): BuildNode => {
    const def = PARTS.get(node.part)!;
    const out: BuildNode = { part: node.part, children: {} };
    for (const s of def.sockets) {
      const c = node.children?.[s.name];
      const cctx = contextTags(def, s, ctx);
      const cd = c ? PARTS.get(c.part) : undefined;
      out.children[s.name] = c && cd && fits(cd, s, cctx) ? rec(c, cctx) : null;
    }
    return out;
  };
  return rec(root, []);
}

// ----------------------------------------------------------------------------- stats

const MOD_KEYS = ['damage', 'fireRate', 'recoil', 'spread', 'adsTime', 'mobility', 'range', 'velocity', 'loudness', 'cycleTime'] as const;

const MISSING: Record<string, { mods: Record<string, number>; note: string }> = {
  stock: { mods: { recoil: 0.5, spread: 0.25, adsTime: -0.1, mobility: 0.06 }, note: 'No stock: heavy recoil' },
  barrel: { mods: { spread: 3, damage: -0.4, range: -0.7, velocity: -0.5, loudness: 0.2 }, note: 'No barrel: wildly inaccurate' },
  grip: { mods: { recoil: 0.25, adsTime: 0.1 }, note: 'No grip: poor control' },
  handguard: { mods: { recoil: 0.1, mobility: 0.03 }, note: 'No handguard' },
};

export function computeStats(root: BuildNode): Stats {
  const rdef = PARTS.get(root.part)!;
  const b = rdef.base ?? { damage: 25, fireRate: 600, recoil: 1, spread: 1.5, adsTime: 0.2, mobility: 1, range: 30, velocity: 400, loudness: 1, modes: ['semi'] };
  const s: Stats = {
    damage: b.damage, fireRate: b.fireRate, recoil: b.recoil, spread: b.spread, adsTime: b.adsTime, mobility: b.mobility,
    range: b.range, velocity: b.velocity, loudness: b.loudness ?? 1,
    magSize: 1, reloadTime: 1.2, modes: b.modes?.length ? b.modes : ['semi'],
    zoom: 1, reticle: 'irons', eyeRelief: 0.16, thermal: false, suppressed: false, flash: 1, canFire: true, notes: [], partCount: 0,
    weaponClass: b.class ?? (rdef.sockets.some(x => x.slot === 'slide') ? 'pistol' : rdef.id.startsWith('rifle') ? 'rifle' : 'smg'),
    action: b.action ?? 'auto', cycleTime: b.cycleTime ?? 0.6, pellets: b.pellets ?? 1, feed: b.feed ?? 'mag', adsSpread: b.adsSpread ?? 0.1,
    projectile: (b as any).projectile ?? '', gravity: (b as any).gravity ?? 1, blast: (b as any).blast ?? 0, beam: (b as any).beam ?? '', charge: (b as any).charge ?? 0, spinUp: (b as any).spinUp ?? 0,
  };
  const mult: Record<string, number> = {};
  for (const k of MOD_KEYS) mult[k] = 1;
  let hasMag = false, bestOpticDepth = 99;
  walk(root, v => {
    if (!v.def) {
      // empty socket
      if (v.depth === 1 && v.socket) {
        const m = MISSING[v.socket.slot];
        if (m) { for (const k in m.mods) mult[k] *= 1 + m.mods[k]; s.notes.push(m.note); }
        if (v.socket.slot === 'slide') { s.canFire = false; s.notes.push('No slide: cannot fire'); }
      }
      return;
    }
    s.partCount++;
    const d = v.def;
    for (const k of MOD_KEYS) if (typeof d.mods[k] === 'number') mult[k] *= 1 + d.mods[k];
    if (d.slot === 'magazine') {
      hasMag = true;
      s.magSize = d.props.magSize ?? 30;
      s.reloadTime = d.props.reloadTime ?? 2.0;
    }
    if (d.slot === 'optic' && v.depth < bestOpticDepth) {
      bestOpticDepth = v.depth;
      s.zoom = d.props.zoom ?? 1;
      s.thermal = !!d.props.thermal;
      s.reticle = d.props.reticle ?? 'dot';
      s.eyeRelief = d.props.eyeRelief ?? 0.16;
    }
    // (a barrel counts too: an integrally suppressed one carries the same flags as a suppressor)
    if (d.slot === 'muzzle' || d.slot === 'muzzle_heavy' || d.slot === 'choke' || d.slot === 'barrel') {
      if (d.props.suppressed) s.suppressed = true;
      if (typeof d.props.flash === 'number') s.flash = d.props.flash;
    }
  });
  if (!hasMag && s.weaponClass !== 'melee') s.notes.push('No magazine: single shot');
  for (const k of MOD_KEYS) (s as any)[k] = Math.max(0.01, (s as any)[k] * mult[k]);
  s.fireRate = Math.round(s.fireRate);
  return s;
}

/** 0..1 bars for the UI. `better` says which direction is good. */
export const STAT_ROWS: { key: string; label: string; fmt: (s: Stats) => string; bar: (s: Stats) => number; lowerBetter?: boolean }[] = [
  { key: 'damage', label: 'Damage', fmt: s => s.damage.toFixed(0) + (s.pellets > 1 ? ' × ' + s.pellets : ''), bar: s => (s.damage * s.pellets) / 200 },
  { key: 'fireRate', label: 'Fire rate', fmt: s => (s.action === 'pump' || s.action === 'bolt' ? `${s.action} · ${s.cycleTime.toFixed(1)} s` : `${s.fireRate} rpm`), bar: s => (s.action === 'pump' || s.action === 'bolt' ? 60 / s.cycleTime : s.fireRate) / 1100 },
  { key: 'recoil', label: 'Recoil', fmt: s => s.recoil.toFixed(2) + '°', bar: s => s.recoil / 6, lowerBetter: true },
  { key: 'spread', label: 'Spread', fmt: s => s.spread.toFixed(2) + '°', bar: s => s.spread / 3.5, lowerBetter: true },
  { key: 'range', label: 'Range', fmt: s => s.range.toFixed(0) + ' m', bar: s => s.range / 600 },
  { key: 'adsTime', label: 'ADS time', fmt: s => (s.adsTime * 1000).toFixed(0) + ' ms', bar: s => s.adsTime / 0.5, lowerBetter: true },
  { key: 'mobility', label: 'Mobility', fmt: s => (s.mobility * 100).toFixed(0) + '%', bar: s => s.mobility / 1.3 },
  { key: 'loudness', label: 'Noise', fmt: s => (s.loudness * 100).toFixed(0) + '%', bar: s => s.loudness / 1.3, lowerBetter: true },
];
