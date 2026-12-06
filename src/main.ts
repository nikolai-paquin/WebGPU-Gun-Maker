import './style.css';
import { loadManifest, ALL, walk } from './core/manifest';
import { ensureParts, hasPart } from './core/assets';
import { loadHDRIs } from './core/environment';
import { loadSurfaceTextures } from './core/surface';
import { loadHands } from './range/hands';
import { currentBuild, initStore } from './core/store';
import { mountGunsmith } from './views/gunsmith';
import { mountRange } from './views/range';
import { mountParts } from './views/parts';
import { mountHandsView } from './views/handsview';
import { h, type Shell } from './ui';

type Mount = (shell: Shell) => () => void;
// (bare: a view with nothing to inspect, so the stage takes the inspector's room)
const ROUTES: Record<string, { label: string; mount: Mount; bare?: boolean }> = {
  gunsmith: { label: 'Gunsmith', mount: mountGunsmith },
  range: { label: 'Range', mount: mountRange, bare: true },
  parts: { label: 'Parts', mount: mountParts },
  hands: { label: 'Hands', mount: mountHandsView },
};

const $ = (id: string) => document.getElementById(id)!;
const shell: Shell = { list: $('list'), stage: $('stage'), label: $('label'), panel: $('panel') };
const views = $('views');
$('sheet').addEventListener('click', () => $('sheet').setAttribute('aria-expanded', String(document.body.classList.toggle('sheet-open'))));

let unmount: (() => void) | null = null;
let ready = false;

/** The parts of the weapon being built: all a view needs before it can draw. */
function buildParts(): string[] {
  const ids: string[] = [];
  walk(currentBuild(), v => { if (v.def) ids.push(v.def.id); });
  return ids;
}

let turn = 0;
async function render(): Promise<void> {
  if (!ready) return;
  const name = location.hash.replace(/^#\/?/, '').split('?')[0] || 'gunsmith';
  const route = ROUTES[name] ?? ROUTES.gunsmith;
  const mine = ++turn;
  unmount?.(); unmount = null;
  for (const el of Object.values(shell)) el.replaceChildren();
  document.body.classList.remove('immersed');
  document.body.classList.toggle('bare', !!route.bare);
  views.replaceChildren(...Object.entries(ROUTES).map(([k, r]) => h('a', { href: '#/' + k, 'aria-current': r === route ? 'page' : null }, r.label)));
  // fetch what this view draws: the current build, or the whole catalogue for the parts view
  const ids = route === ROUTES.parts ? ALL.map(p => p.id) : buildParts();
  if (ids.some(id => !hasPart(id))) {
    const fill = h('i', {});
    shell.stage.append(h('p', { class: 'none' }, 'Loading parts', h('span', { class: 'bar' }, fill)));
    await ensureParts(ids, (d, t) => { fill.style.width = (100 * d / t) + '%'; });
    if (mine !== turn) return;   // the user moved on while it loaded
    shell.stage.replaceChildren();
  }
  unmount = route.mount(shell);
}

async function boot(): Promise<void> {
  const fill = h('i', {});
  const loading = h('p', { class: 'none' }, 'Loading parts', h('span', { class: 'bar' }, fill));
  shell.stage.append(loading);
  try {
    await loadManifest();
    await loadHands().catch(e => console.warn('hands failed to load', e));
    await loadHDRIs();
    void loadSurfaceTextures();   // surfaces sharpen in when they arrive; the shader has flat fallbacks
  } catch (e) {
    loading.textContent = 'No parts found. Run: npm run parts';
    console.error(e);
    return;
  }
  if (ALL.length === 0) { loading.textContent = 'No parts found. Run: npm run parts'; return; }
  initStore();
  await ensureParts(buildParts(), (d, t) => { fill.style.width = (100 * d / t) + '%'; });
  ready = true;
  void render();
}

window.addEventListener('hashchange', () => void render());
boot();
