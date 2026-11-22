import './style.css';
import { loadManifest, ALL } from './core/manifest';
import { preloadParts } from './core/assets';
import { loadHDRIs } from './core/environment';
import { loadSurfaceTextures } from './core/surface';
import { loadHands } from './range/hands';
import { initStore } from './core/store';
import { mountGunsmith } from './views/gunsmith';
import { mountRange } from './views/range';
import { mountParts } from './views/parts';
import { mountHandsView } from './views/handsview';
import { h } from './ui';

type Mount = (el: HTMLElement) => () => void;
const ROUTES: Record<string, { label: string; mount: Mount }> = {
  gunsmith: { label: 'Gunsmith', mount: mountGunsmith },
  range: { label: 'Range', mount: mountRange },
  parts: { label: 'Parts', mount: mountParts },
  hands: { label: 'Hands', mount: mountHandsView },
};

const app = document.getElementById('app')!;
const view = h('div', { id: 'view' });
const nav = h('nav', { class: 'nav' });
const topbar = h('div', { class: 'topbar' }, h('div', { class: 'brand' }, 'GUN', h('span', {}, 'SMITH')), nav);
app.append(view, topbar);

let unmount: (() => void) | null = null;
let ready = false;

function render(): void {
  if (!ready) return;
  const name = location.hash.replace(/^#\/?/, '').split('?')[0] || 'gunsmith';
  const route = ROUTES[name] ?? ROUTES.gunsmith;
  unmount?.();
  view.replaceChildren();
  document.body.classList.remove('immersed');
  nav.replaceChildren(...Object.entries(ROUTES).map(([k, r]) => h('a', { href: '#/' + k, class: r === route ? 'on' : '' }, r.label)));
  unmount = route.mount(view);
}

async function boot(): Promise<void> {
  const fill = h('div', { class: 'barfill' });
  const loading = h('div', { class: 'loading' }, h('div', {}, 'Loading parts', h('div', { class: 'barwrap' }, fill)));
  view.append(loading);
  try {
    await loadManifest();
    await preloadParts((d, t) => { fill.style.width = (100 * d / t) + '%'; });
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
  ready = true;
  render();
}

window.addEventListener('hashchange', render);
boot();
