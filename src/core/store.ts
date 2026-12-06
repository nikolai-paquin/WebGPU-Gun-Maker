import { defaultNode, PARTS, receivers, sanitize } from './manifest';
import { getFinish, getFurniture, getPattern, getWear, setFinish, setFurniture, setPattern, setWear } from './assets';
import type { BuildNode } from './types';

const KEY = 'gunsmith.v1';

interface Saved { name: string; build: BuildNode; finish: string }
interface Persist { current: Record<string, BuildNode>; active: string; finish: string; wear?: number; furniture?: string; pattern?: string; saved: Saved[] }

let data: Persist = { current: {}, active: '', finish: 'black', saved: [] };
const listeners = new Set<() => void>();

export function initStore(): void {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) data = { ...data, ...JSON.parse(raw) };
  } catch { /* storage unavailable */ }
  for (const id of Object.keys(data.current)) {
    const clean = PARTS.has(id) ? sanitize(data.current[id]) : null;
    if (clean) data.current[id] = clean; else delete data.current[id];
  }
  data.saved = data.saved.filter(s => PARTS.has(s.build.part));
  if (!PARTS.has(data.active)) data.active = receivers()[0]?.id ?? '';
  setFinish(data.finish);
  setWear(data.wear ?? 0.35);
  setFurniture(data.furniture ?? 'black');
  setPattern(data.pattern ?? 'none');
}

function persist(): void {
  data.finish = getFinish();
  data.wear = getWear();
  data.furniture = getFurniture();
  data.pattern = getPattern();
  try { localStorage.setItem(KEY, JSON.stringify(data)); } catch { /* ignore */ }
  listeners.forEach(l => l());
}

export const onChange = (fn: () => void) => { listeners.add(fn); return () => listeners.delete(fn); };

export function activeReceiver(): string { return data.active; }

export function currentBuild(): BuildNode {
  const id = data.active;
  if (!data.current[id]) data.current[id] = defaultNode(id);
  return data.current[id];
}

export function setBuild(build: BuildNode): void {
  data.active = build.part;
  data.current[build.part] = build;
  persist();
}

export function selectReceiver(id: string): void { data.active = id; persist(); }
export function resetBuild(): void { data.current[data.active] = defaultNode(data.active); persist(); }
export function applyFinish(id: string): void { setFinish(id); persist(); }
export function applyFurniture(id: string): void { setFurniture(id); persist(); }
export function applyPattern(id: string): void { setPattern(id); persist(); }
/** Persists the condition without notifying listeners (the shader already updated live). */
export function applyWear(v: number): void { setWear(v); data.wear = getWear(); try { localStorage.setItem(KEY, JSON.stringify(data)); } catch { /* ignore */ } }

export function savedBuilds(): Saved[] { return data.saved; }
export function saveBuild(name: string): void {
  data.saved = data.saved.filter(s => s.name !== name);
  data.saved.unshift({ name, build: JSON.parse(JSON.stringify(currentBuild())), finish: getFinish() });
  persist();
}
export function loadSaved(name: string): void {
  const s = data.saved.find(x => x.name === name);
  if (!s) return;
  const clean = sanitize(JSON.parse(JSON.stringify(s.build)));
  if (!clean) return;
  setFinish(s.finish);
  setBuild(clean);
}
export function deleteSaved(name: string): void { data.saved = data.saved.filter(s => s.name !== name); persist(); }
