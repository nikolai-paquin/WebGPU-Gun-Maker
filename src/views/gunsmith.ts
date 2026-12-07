import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { ensureParts, FINISHES, FURNITURES, PATTERNS, hasPart, getFinish, getPattern, getFurniture, getWear, makeEnvironment } from '../core/assets';
import { addFinish, aoPass, bloomPass, makeComposer, RenderPass } from '../core/post';
import { BASE, compatible, computeStats, PARTS, receivers, setPart, SLOT_LABEL, STAT_ROWS, walk, type Visit } from '../core/manifest';
import {
  activeReceiver, applyFinish, applyFurniture, applyPattern, applyWear, currentBuild, deleteSaved, loadSaved, onChange, resetBuild, saveBuild, savedBuilds,
  selectReceiver, setBuild,
} from '../core/store';
import { Weapon } from '../core/weapon';
import type { PartDef, Stats } from '../core/types';
import { fill, go, group, h, kind, pct, row, stat, watchSize, type Shell } from '../ui';

const LOWER_BETTER = new Set(['recoil', 'spread', 'adsTime', 'loudness', 'cycleTime']);
const MOD_LABEL: Record<string, string> = {
  damage: 'Damage', fireRate: 'Rate', recoil: 'Recoil', spread: 'Spread', adsTime: 'ADS', mobility: 'Mobility',
  range: 'Range', velocity: 'Velocity', loudness: 'Noise', cycleTime: 'Cycle',
};

export function platformLabel(def: PartDef): string {
  return (def.props.platform as string) ?? def.id.split('_')[0].toUpperCase();
}

/** The platform as the list names it: "AMR", "Battle". */
export function platformName(def: PartDef): string {
  const n = platformLabel(def);
  return n.length <= 3 ? n : n[0] + n.slice(1).toLowerCase();
}

export function mountGunsmith(shell: Shell): () => void {
  // ------------------------------------------------------------------ three
  const stage = shell.stage;
  const renderer = new THREE.WebGLRenderer({ antialias: false });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  stage.append(renderer.domElement);

  const scene = new THREE.Scene();
  scene.environment = makeEnvironment(renderer);
  scene.environmentIntensity = 0.62;
  scene.background = new THREE.Color(0x0b0c0d);
  scene.fog = new THREE.Fog(0x0b0c0d, 1.8, 5.5);
  const camera = new THREE.PerspectiveCamera(28, 1, 0.02, 50);
  camera.position.set(1.4, 0.35, 0.9);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 0.25;
  controls.maxDistance = 4;
  controls.enablePan = false;

  const key = new THREE.DirectionalLight(0xfff4e8, 2.4);
  key.position.set(1.2, 2.2, 1.4);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.left = -0.8; key.shadow.camera.right = 0.8; key.shadow.camera.top = 0.8; key.shadow.camera.bottom = -0.8;
  key.shadow.camera.near = 0.5; key.shadow.camera.far = 6;
  key.shadow.bias = -0.0004; key.shadow.radius = 6;
  const rim = new THREE.DirectionalLight(0xa9c7ff, 0.9);
  rim.position.set(-1.5, 0.8, -1.6);
  const fillL = new THREE.DirectionalLight(0xffe2c8, 0.2);
  fillL.position.set(0.5, -0.6, 1.5);
  scene.add(key, rim, fillL);
  // dark studio sweep: picks up the key light's shadow and a soft reflection of the softboxes
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.MeshPhysicalMaterial({ color: 0x0d0d0f, roughness: 0.9, metalness: 0.0, envMapIntensity: 0.06, specularIntensity: 0.4 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const composer = makeComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(aoPass(scene, camera, 0.035, 1));
  composer.addPass(bloomPass(0.18, 0.5, 1.0));
  const finish = addFinish(composer, 0.3, 0.018);

  // ------------------------------------------------------------------ dom
  const dots = h('div', {});
  const topbar = h('div', { class: 'topbar' });
  const pop = h('div', { class: 'popover', hidden: true });
  const hint = h('p', { class: 'hint on' },
    h('span', {}, 'Click a part or ', h('kbd', {}, '+'), ' to swap'), h('span', {}, h('kbd', {}, 'X'), ' explode'),
    h('span', {}, h('kbd', {}, 'Del'), ' remove'), h('span', {}, h('kbd', {}, 'Enter'), ' test fire'));
  const lost = h('p', { class: 'none', hidden: true }, 'Some parts did not load. Reload the page to try again.');
  stage.append(dots, topbar, pop, hint, lost);
  const platformsEl = h('div', {}), treeEl = h('div', {});
  shell.list.append(platformsEl, treeEl);
  const gFinish = group('Finish'), gPart = group('Part');
  shell.panel.append(gFinish.el, gPart.el);

  // ------------------------------------------------------------------ state
  let alive = true;
  let weapon: Weapon | null = null;
  let selected: string | null = null;
  let hover: string | null = null;
  let explodeTarget = 0, explode = 0;
  let visits = new Map<string, Visit>();
  let lastReceiver = '';
  let preview: Stats | null = null;
  const focus = new THREE.Vector3();
  const center = new THREE.Vector3();

  let fetching = '';
  function rebuild(): void {
    const build = currentBuild();
    // a part just chosen may not be here yet: fetch it, then draw again
    const need: string[] = [];
    walk(build, v => { if (v.def && !hasPart(v.def.id)) need.push(v.def.id); });
    if (need.length && fetching !== need.join()) {
      const key = fetching = need.join();
      void ensureParts(need).then(() => { if (alive && fetching === key) rebuild(); });
    }
    weapon?.dispose();
    weapon = new Weapon(build);
    scene.add(weapon.root);
    visits = new Map();
    walk(build, v => visits.set(v.key, v));
    if (selected !== null && !visits.has(selected)) selected = null;
    weapon.setExplode(0);
    const box = weapon.bounds();
    if (box.isEmpty()) box.set(new THREE.Vector3(-0.05, -0.1, -0.3), new THREE.Vector3(0.05, 0.1, 0.3));   // nothing loaded: keep the camera sane
    lost.hidden = weapon.parts.size > 0 && box.max.z - box.min.z > 0 && [...visits.values()].every(v => !v.def || hasPart(v.def.id));
    box.getCenter(center);
    floor.position.y = box.min.y - 0.09;
    if (lastReceiver !== build.part) {
      if (!need.length) lastReceiver = build.part;   // still fetching parts: frame it again once the whole gun is here
      selected = null;
      fit(box);
    }
    weapon.setExplode(explode);
    weapon.highlight(hover, selected);
    preview = null;
    renderLeft(); renderRight(); renderStats(); renderActions(); renderFinish(); renderDots();
  }

  function fit(box: THREE.Box3): void {
    const size = box.getSize(new THREE.Vector3());
    const aspect = Math.max(0.6, stage.clientWidth / Math.max(1, stage.clientHeight));
    const half = Math.max(size.z / 2 / aspect, size.y / 2 + 0.04) * 1.25;
    const dist = half / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) + size.x;
    focus.copy(center);
    controls.target.copy(center);
    camera.position.copy(center).add(new THREE.Vector3(0.82, 0.2, 0.54).normalize().multiplyScalar(dist));
  }

  function select(key: string | null): void {
    selected = key;
    preview = null;
    weapon?.highlight(hover, selected);
    renderLeft(); renderRight(); renderStats(); renderDots();
  }

  function setHover(key: string | null): void {
    if (hover === key) return;
    hover = key;
    weapon?.highlight(hover, selected);
    treeEl.querySelectorAll('.item').forEach(r => r.classList.toggle('hover', (r as HTMLElement).dataset.key === key));
  }

  function mount(path: string[], partId: string | null): void {
    setBuild(setPart(currentBuild(), path, partId));
  }

  // ------------------------------------------------------------------ panels
  function renderLeft(): void {
    const rdef = PARTS.get(activeReceiver())!;
    const plats = receivers().filter((r, i, all) => all.findIndex(o => platformLabel(o) === platformLabel(r)) === i);
    platformsEl.replaceChildren(kind('Platform', plats.length), ...plats.map(r => h('button', {
      class: 'item', 'aria-current': String(platformLabel(r) === platformLabel(rdef)), title: r.name,
      onclick: () => { if (platformLabel(r) !== platformLabel(rdef)) selectReceiver(r.id); },
    }, platformName(r))));
    const rows: HTMLElement[] = [];
    for (const v of visits.values()) {
      const label = v.socket ? v.socket.label : SLOT_LABEL.receiver;
      rows.push(h('button', {
        class: 'item slot', 'aria-current': String(v.key === selected), 'data-key': v.key, title: `${label}: ${v.def ? v.def.name : 'empty'}`,
        style: { paddingLeft: 8 + Math.max(0, v.depth - 1) * 8 + 'px' },
        onclick: () => select(v.key === selected ? null : v.key),
        onmouseenter: () => setHover(v.def ? v.key : null), onmouseleave: () => setHover(null),
      }, h('span', { class: 'k' }, label), h('span', { class: 'v' + (v.def ? '' : ' none') }, v.def ? v.def.name : 'Empty')));
    }
    treeEl.replaceChildren(kind('Build', weapon?.stats.partCount ?? 0), ...rows);
  }

  function chips(def: PartDef): HTMLElement {
    const out: HTMLElement[] = [];
    if (def.props.magSize) out.push(h('span', {}, `${def.props.magSize} rds`));
    if (def.props.zoom && def.props.zoom > 1) out.push(h('span', {}, `${def.props.zoom}×`));
    if (def.props.suppressed) out.push(h('span', { class: 'good' }, 'Suppressed'));
    if (def.props.lumens) out.push(h('span', {}, `${def.props.lumens} lm`));
    if (def.props.laserColor) out.push(h('span', { style: { color: def.props.laserColor } }, 'Laser'));
    const mods = Object.entries(def.mods).filter(([k, v]) => MOD_LABEL[k] && Math.abs(v) >= 0.005).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 4);
    for (const [k, v] of mods) out.push(h('span', { class: (v < 0) === LOWER_BETTER.has(k) ? 'good' : 'bad' }, `${MOD_LABEL[k]} ${pct(v)}`));
    return h('div', { class: 'tags' }, out);
  }

  /** The inspector's Part group: what fits the selected slot. */
  function renderRight(): void {
    const v = selected !== null ? visits.get(selected) : undefined;
    if (!v) {
      gPart.summary.textContent = 'Part';
      gPart.body.replaceChildren(h('p', { class: 'note' }, 'Click a part on the weapon, a row of the build, or a + marker to see what fits there.'));
      return;
    }
    const build = currentBuild();
    const choice = (on: boolean, thumb: string | null, name: string, tags: HTMLElement, attrs: Record<string, any>) => h('button', { class: 'choice', role: 'radio', 'aria-checked': String(on), ...attrs },
      h('div', { class: 'thumb' }, thumb ? h('img', { src: BASE + thumb, alt: '', loading: 'lazy' }) : '∅'), h('div', {}, h('b', {}, name), tags));
    if (!v.socket) {
      gPart.summary.textContent = 'Receiver';
      gPart.body.replaceChildren(h('h2', {}, v.def!.name), h('p', { class: 'note' }, v.def!.desc || 'The core of the weapon. Every other part mounts to it.'),
        // only this platform's own receivers: changing platform is the list's job, not a part swap
        h('div', { class: 'choices', role: 'radiogroup' }, receivers().filter(r => platformLabel(r) === platformLabel(v.def!)).map(r => choice(r.id === v.def!.id, r.thumb, r.name,
          h('div', { class: 'tags' }, h('span', {}, r.base?.caliber ?? ''), h('span', {}, `${r.base?.fireRate ?? ''} rpm`)), { onclick: () => selectReceiver(r.id) }))));
      return;
    }
    const opts = compatible(v.socket, v.ctx);
    const hoverPreview = (id: string | null) => () => { preview = computeStats(setPart(build, v.path, id)); renderStats(); };
    const clear = () => { preview = null; renderStats(); };
    gPart.summary.textContent = v.socket.label;
    fill(gPart.body,
      v.def ? h('h2', {}, v.def.name) : null, v.def?.desc ? h('p', { class: 'note' }, v.def.desc) : null,
      h('div', { class: 'choices', role: 'radiogroup' },
        choice(!v.def, null, 'None', h('div', { class: 'tags' }, h('span', {}, 'Remove this part')), { onclick: () => mount(v.path, null), onmouseenter: hoverPreview(null), onmouseleave: clear }),
        opts.map(p => choice(v.def?.id === p.id, p.thumb, p.name, chips(p), { onclick: () => mount(v.path, p.id), onmouseenter: hoverPreview(p.id), onmouseleave: clear }))),
      opts.length === 0 ? h('p', { class: 'note' }, 'No compatible parts') : null,
    );
  }

  /** The label under the stage: the weapon's name, its facts, and how it handles. */
  function renderStats(): void {
    const s = weapon!.stats;
    const p = preview;
    const rdef = PARTS.get(activeReceiver())!;
    const rows = STAT_ROWS.map(r => {
      const a = Math.min(1, r.bar(s));
      const b = p ? Math.min(1, r.bar(p)) : a;
      const changed = p && Math.abs(b - a) > 0.002;
      const good = changed ? (b < a) === !!r.lowerBetter : false;
      const cls = changed ? (good ? 'good' : 'bad') : '';
      return h('div', { class: 'meter' },
        h('div', { class: 'top' }, h('span', {}, r.label), h('span', { class: 'val ' + cls }, r.fmt(p ?? s))),
        h('div', { class: 'track' },
          changed ? h('div', { class: 'ghost ' + cls, style: { left: Math.min(a, b) * 100 + '%', width: Math.abs(b - a) * 100 + '%' } }) : null,
          h('div', { class: 'fill', style: { width: Math.min(a, b) * 100 + '%' } })));
    });
    const t = p ?? s;
    shell.label.replaceChildren(
      h('div', { class: 'title' }, h('h1', {}, rdef.name), h('span', {}, platformName(rdef))),
      h('dl', { class: 'stats' },
        ...(t.weaponClass === 'melee' ? [stat('Reach', `${t.range.toFixed(1)} m`), stat('Swings', `${t.fireRate} / min`)]
          : [stat('Magazine', `${t.magSize} rds`), stat('Reload', `${t.reloadTime.toFixed(1)} s`), stat('Fire', t.modes.join(' / '))]),
        stat('Sight', t.zoom > 1 ? `${t.zoom}× optic` : t.reticle === 'irons' ? 'irons' : '1× optic'),
        t.suppressed ? stat('Muzzle', 'suppressed') : null,
        t.notes.map(n => h('div', { class: 'warn' }, n))),
      h('div', { class: 'meters' }, rows));
  }

  /** The chips over the stage. */
  function renderActions(): void {
    topbar.replaceChildren(
      h('button', { class: 'chip', 'aria-pressed': String(!!explodeTarget), onclick: toggleExplode }, 'Exploded', h('kbd', {}, 'X')),
      h('button', { class: 'chip', 'aria-expanded': String(!pop.hidden), onclick: () => { pop.hidden = !pop.hidden; renderPop(); renderActions(); } }, 'Builds'),
      h('button', { class: 'chip', onclick: () => resetBuild() }, 'Reset'),
      h('button', { class: 'chip primary', onclick: () => go('range') }, 'Test fire', h('kbd', {}, '↵')),
    );
  }

  /** The inspector's Finish group. */
  function renderFinish(): void {
    const hex = (c: number) => '#' + c.toString(16).padStart(6, '0');
    const wear = h('input', { type: 'range', min: '0', max: '1', step: '0.01', value: String(getWear()), 'aria-label': 'Wear' });
    const val = h('span', { class: 'val' });
    const sync = () => { wear.style.setProperty('--p', parseFloat(wear.value) * 100 + '%'); val.textContent = Math.round(parseFloat(wear.value) * 100) + '%'; };
    wear.addEventListener('input', () => { applyWear(parseFloat(wear.value)); sync(); });
    sync();
    gFinish.body.replaceChildren(
      row('Metal', h('div', { class: 'swatches' }, FINISHES.map(f => h('button', { class: 'swatch', 'aria-pressed': String(getFinish() === f.id), title: f.name, 'aria-label': f.name, style: { background: hex(f.color) }, onclick: () => applyFinish(f.id) })))),
      row('Furniture', h('div', { class: 'swatches', title: 'Stock, grip and handguard' }, FURNITURES.map(f => h('button', { class: 'swatch sq', 'aria-pressed': String(getFurniture() === f.id), title: f.name, 'aria-label': f.name, style: { background: hex(f.color) }, onclick: () => applyFurniture(f.id) })))),
      row('Pattern', h('div', { class: 'swatches', title: 'Camouflage over the metal and polymer' }, PATTERNS.map(p => h('button', { class: 'swatch sq', 'aria-pressed': String(getPattern() === p.id), title: p.name, 'aria-label': p.name,
        style: { background: p.type ? `conic-gradient(${hex(p.colors[0])} 0 30%, ${hex(p.colors[1])} 0 55%, ${hex(p.colors[2])} 0 80%, ${hex(p.colors[3])} 0)` : 'none' }, onclick: () => applyPattern(p.id) })))),
      h('div', { class: 'row', title: 'Condition: factory new to battle worn' }, h('label', {}, 'Wear'), h('div', { class: 'slider' }, wear, val)),
    );
  }

  function renderPop(): void {
    if (pop.hidden) return;
    const input = h('input', { class: 'filter', placeholder: 'Name this build, press Enter', maxlength: 40, 'aria-label': 'Name this build' });
    input.addEventListener('keydown', e => {
      e.stopPropagation();
      if (e.key === 'Enter' && input.value.trim()) { saveBuild(input.value.trim()); renderPop(); }
    });
    fill(pop, input,
      savedBuilds().length === 0 ? h('p', { class: 'hint-text' }, 'No saved builds yet') : null,
      h('div', {}, savedBuilds().map(s => h('div', { class: 'saved' },
        h('button', { onclick: () => { loadSaved(s.name); closePop(); } }, s.name, h('small', {}, platformName(PARTS.get(s.build.part)!))),
        h('button', { class: 'x', title: 'Delete', 'aria-label': 'Delete ' + s.name, onclick: () => { deleteSaved(s.name); renderPop(); } }, '×')))));
  }
  function closePop(): void { if (!pop.hidden) { pop.hidden = true; renderActions(); } }

  const dotEls = new Map<string, HTMLElement>();
  function renderDots(): void {
    dots.replaceChildren();
    dotEls.clear();
    for (const sp of weapon!.sockets) {
      if (sp.filled) continue;
      const d = h('button', { class: 'dot', 'aria-pressed': String(sp.key === selected), 'aria-label': sp.socket.label, onclick: () => select(sp.key === selected ? null : sp.key) }, '+', h('span', { class: 'tip' }, sp.socket.label));
      dots.append(d);
      dotEls.set(sp.key, d);
    }
  }

  function toggleExplode(): void {
    explodeTarget = explodeTarget ? 0 : 1;
    // pull the camera back so the spread-out parts stay in frame
    camera.position.sub(controls.target).multiplyScalar(explodeTarget ? 1.4 : 1 / 1.4).add(controls.target);
    renderActions();
  }

  // ------------------------------------------------------------------ picking
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  let downAt: [number, number] | null = null;
  function pick(e: PointerEvent): string | null {
    if (!weapon) return null;
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObject(weapon.root, true).find(i => (i.object as THREE.Mesh).isMesh && i.object.userData.partKey !== undefined);
    return hit ? hit.object.userData.partKey as string : null;
  }
  const onMove = (e: PointerEvent) => { if (e.buttons === 0) setHover(pick(e)); };
  const onDown = (e: PointerEvent) => { downAt = [e.clientX, e.clientY]; closePop(); };
  const onUp = (e: PointerEvent) => {
    if (!downAt) return;
    const moved = Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]);
    downAt = null;
    if (moved > 4) return;
    const k = pick(e);
    select(k === selected ? null : k);
  };
  renderer.domElement.addEventListener('pointermove', onMove);
  renderer.domElement.addEventListener('pointerdown', onDown);
  renderer.domElement.addEventListener('pointerup', onUp);

  const onKey = (e: KeyboardEvent) => {
    if ((e.target as HTMLElement).tagName === 'INPUT') return;
    if (e.key === 'x' || e.key === 'X') toggleExplode();
    else if (e.key === 'Escape') { select(null); closePop(); }
    else if (e.key === 'Enter') go('range');
    else if ((e.key === 'Delete' || e.key === 'Backspace') && selected) {
      const v = visits.get(selected);
      if (v?.socket && v.def) mount(v.path, null);
    }
  };
  window.addEventListener('keydown', onKey);

  // ------------------------------------------------------------------ loop
  const resize = () => {
    const w = stage.clientWidth, hgt = stage.clientHeight;
    renderer.setSize(w, hgt);
    composer.setSize(w, hgt);
    camera.aspect = w / hgt;
    camera.updateProjectionMatrix();
  };
  const unwatch = watchSize(stage, resize);
  resize();

  const off = onChange(rebuild);
  rebuild();

  const tmp = new THREE.Vector3();
  let raf = 0, last = performance.now();
  const tick = (now: number) => {
    raf = requestAnimationFrame(tick);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (!weapon) return;
    if (Math.abs(explode - explodeTarget) > 0.001) {
      explode += (explodeTarget - explode) * Math.min(1, dt * 9);
      weapon.setExplode(explode);
    }
    // ease the orbit target toward the selected part
    const sel = selected !== null ? weapon.parts.get(selected) : null;
    const sp = selected !== null && !sel ? weapon.sockets.find(s => s.key === selected) : null;
    if (sel && sel.key !== '') { new THREE.Box3().setFromObject(sel.root).getCenter(tmp); tmp.lerp(center, 0.45); }
    else if (sp) { sp.obj.getWorldPosition(tmp); tmp.lerp(center, 0.45); }
    else tmp.copy(center);
    focus.lerp(tmp, Math.min(1, dt * 5));
    controls.target.copy(focus);
    controls.update();
    finish.uniforms.uTime.value = now / 1000;
    composer.render();
    // project socket markers
    const w = stage.clientWidth, hgt = stage.clientHeight;
    for (const s of weapon.sockets) {
      const d = dotEls.get(s.key);
      if (!d) continue;
      s.obj.getWorldPosition(tmp).project(camera);
      d.style.left = ((tmp.x + 1) / 2) * w + 'px';
      d.style.top = ((1 - tmp.y) / 2) * hgt + 'px';
    }
  };
  raf = requestAnimationFrame(tick);

  return () => {
    alive = false;
    cancelAnimationFrame(raf);
    off();
    unwatch();
    window.removeEventListener('keydown', onKey);
    controls.dispose();
    weapon?.dispose();
    composer.dispose();
    renderer.dispose();
    renderer.forceContextLoss();   // release the GPU context now instead of whenever the browser collects it
    scene.environment?.dispose();
  };
}
