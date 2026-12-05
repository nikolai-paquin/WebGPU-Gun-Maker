import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { FINISHES, FURNITURES, getFinish, getFurniture, getWear, makeEnvironment } from '../core/assets';
import { addFinish, aoPass, bloomPass, makeComposer, RenderPass } from '../core/post';
import { BASE, compatible, computeStats, PARTS, receivers, setPart, SLOT_LABEL, STAT_ROWS, walk, type Visit } from '../core/manifest';
import {
  activeReceiver, applyFinish, applyFurniture, applyWear, currentBuild, deleteSaved, loadSaved, onChange, resetBuild, saveBuild, savedBuilds,
  selectReceiver, setBuild,
} from '../core/store';
import { Weapon } from '../core/weapon';
import type { PartDef, Stats } from '../core/types';
import { go, h, pct } from '../ui';

const LOWER_BETTER = new Set(['recoil', 'spread', 'adsTime', 'loudness', 'cycleTime']);
const MOD_LABEL: Record<string, string> = {
  damage: 'Damage', fireRate: 'Rate', recoil: 'Recoil', spread: 'Spread', adsTime: 'ADS', mobility: 'Mobility',
  range: 'Range', velocity: 'Velocity', loudness: 'Noise', cycleTime: 'Cycle',
};

export function platformLabel(def: PartDef): string {
  return (def.props.platform as string) ?? def.id.split('_')[0].toUpperCase();
}

export function mountGunsmith(el: HTMLElement): () => void {
  // ------------------------------------------------------------------ three
  const stage = h('div', { class: 'stage' });
  el.append(stage);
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
  scene.background = new THREE.Color(0x101113);
  scene.fog = new THREE.Fog(0x101113, 1.8, 5.5);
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
  const left = h('div', { class: 'panel gs-left' });
  const right = h('div', { class: 'panel gs-right' });
  const statsEl = h('div', { class: 'panel gs-stats' });
  const actions = h('div', { class: 'gs-actions' });
  const pop = h('div', { class: 'panel pop' });
  const hint = h('div', { class: 'hint' },
    h('span', {}, 'Click a part or ', h('kbd', {}, '+'), ' to swap'), h('span', {}, h('kbd', {}, 'X'), ' explode'),
    h('span', {}, h('kbd', {}, 'Del'), ' remove'), h('span', {}, h('kbd', {}, 'Enter'), ' test fire'));
  el.append(dots, left, right, statsEl, actions, pop, hint);

  // ------------------------------------------------------------------ state
  let weapon: Weapon | null = null;
  let selected: string | null = null;
  let hover: string | null = null;
  let explodeTarget = 0, explode = 0;
  let visits = new Map<string, Visit>();
  let lastReceiver = '';
  let preview: Stats | null = null;
  const focus = new THREE.Vector3();
  const center = new THREE.Vector3();

  function rebuild(): void {
    const build = currentBuild();
    weapon?.dispose();
    weapon = new Weapon(build);
    scene.add(weapon.root);
    visits = new Map();
    walk(build, v => visits.set(v.key, v));
    if (selected !== null && !visits.has(selected)) selected = null;
    weapon.setExplode(0);
    const box = weapon.bounds();
    box.getCenter(center);
    floor.position.y = box.min.y - 0.09;
    if (lastReceiver !== build.part) {
      lastReceiver = build.part;
      selected = null;
      fit(box);
    }
    weapon.setExplode(explode);
    weapon.highlight(hover, selected);
    preview = null;
    renderLeft(); renderRight(); renderStats(); renderActions(); renderDots();
  }

  function fit(box: THREE.Box3): void {
    const size = box.getSize(new THREE.Vector3());
    const aspect = Math.max(0.6, (stage.clientWidth - 600) / stage.clientHeight);
    const half = Math.max(size.z / 2 / aspect, size.y / 2 + 0.04) * 1.08;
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
    left.querySelectorAll('.row').forEach(r => r.classList.toggle('hover', (r as HTMLElement).dataset.key === key));
  }

  function mount(path: string[], partId: string | null): void {
    setBuild(setPart(currentBuild(), path, partId));
  }

  // ------------------------------------------------------------------ panels
  function renderLeft(): void {
    const rdef = PARTS.get(activeReceiver())!;
    const rows: HTMLElement[] = [];
    for (const v of visits.values()) {
      const label = v.socket ? v.socket.label : SLOT_LABEL.receiver;
      rows.push(h('button', {
        class: 'row' + (v.key === selected ? ' on' : ''), 'data-key': v.key, style: { paddingLeft: 8 + Math.max(0, v.depth - 1) * 12 + 'px' },
        onclick: () => select(v.key === selected ? null : v.key),
        onmouseenter: () => setHover(v.def ? v.key : null), onmouseleave: () => setHover(null),
      }, h('span', { class: 'slot' }, label), h('span', { class: 'name' + (v.def ? '' : ' empty') }, v.def ? v.def.name : 'Empty')));
    }
    left.replaceChildren(
      h('div', { class: 'platforms' }, receivers().filter((r, i, all) => all.findIndex(o => platformLabel(o) === platformLabel(r)) === i).map(r => h('button', { class: platformLabel(r) === platformLabel(rdef) ? 'on' : '', onclick: () => { if (platformLabel(r) !== platformLabel(rdef)) selectReceiver(r.id); } }, platformLabel(r)))),
      h('div', { class: 'gs-title' }, h('div', { class: 'label' }, `${weapon?.stats.partCount ?? 0} parts`), h('h1', {}, rdef.name)),
      h('div', { class: 'tree' }, rows),
    );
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
    return h('div', { class: 'chips' }, out);
  }

  function renderRight(): void {
    const v = selected !== null ? visits.get(selected) : undefined;
    if (!v) { right.style.display = 'none'; return; }
    right.style.display = '';
    const build = currentBuild();
    if (!v.socket) {
      right.replaceChildren(h('header', {}, h('div', { class: 'label' }, 'Receiver'), h('h2', {}, v.def!.name), h('p', {}, v.def!.desc || 'The core of the weapon. Every other part mounts to it.')),
        h('div', { class: 'options' }, receivers().map(r => h('button', { class: 'opt' + (r.id === v.def!.id ? ' on' : ''), onclick: () => selectReceiver(r.id) },
          h('div', { class: 'thumb' }, h('img', { src: BASE + r.thumb, alt: '' })), h('div', { class: 'meta' }, h('b', {}, r.name), h('div', { class: 'chips' }, h('span', {}, r.base?.caliber ?? ''), h('span', {}, `${r.base?.fireRate ?? ''} rpm`)))))));
      return;
    }
    const opts = compatible(v.socket, v.ctx);
    const hoverPreview = (id: string | null) => () => { preview = computeStats(setPart(build, v.path, id)); renderStats(); };
    const clear = () => { preview = null; renderStats(); };
    right.replaceChildren(
      h('header', {}, h('div', { class: 'label' }, SLOT_LABEL[v.socket.slot] ?? v.socket.slot), h('h2', {}, v.socket.label),
        v.def?.desc ? h('p', {}, v.def.desc) : null),
      h('div', { class: 'options' },
        h('button', { class: 'opt' + (!v.def ? ' on' : ''), onclick: () => mount(v.path, null), onmouseenter: hoverPreview(null), onmouseleave: clear },
          h('div', { class: 'thumb none' }, '∅'), h('div', { class: 'meta' }, h('b', {}, 'None'), h('div', { class: 'chips' }, h('span', {}, 'Remove this part')))),
        opts.map(p => h('button', { class: 'opt' + (v.def?.id === p.id ? ' on' : ''), onclick: () => mount(v.path, p.id), onmouseenter: hoverPreview(p.id), onmouseleave: clear },
          h('div', { class: 'thumb' }, h('img', { src: BASE + p.thumb, alt: '', loading: 'lazy' })), h('div', { class: 'meta' }, h('b', {}, p.name), chips(p)))),
        opts.length === 0 ? h('div', { class: 'chips', style: { padding: '8px' } }, 'No compatible parts') : null),
    );
  }

  function renderStats(): void {
    const s = weapon!.stats;
    const p = preview;
    const rows = STAT_ROWS.map(r => {
      const a = Math.min(1, r.bar(s));
      const b = p ? Math.min(1, r.bar(p)) : a;
      const changed = p && Math.abs(b - a) > 0.002;
      const good = changed ? (b < a) === !!r.lowerBetter : false;
      const cls = changed ? (good ? 'good' : 'bad') : '';
      return h('div', { class: 'stat' },
        h('div', { class: 'top' }, h('span', { class: 'label' }, r.label), h('span', { class: 'val ' + cls }, r.fmt(p ?? s))),
        h('div', { class: 'track' },
          changed ? h('div', { class: 'ghost ' + cls, style: { left: Math.min(a, b) * 100 + '%', width: Math.abs(b - a) * 100 + '%' } }) : null,
          h('div', { class: 'fill', style: { width: Math.min(a, b) * 100 + '%' } })));
    });
    const t = p ?? s;
    statsEl.replaceChildren(h('div', { class: 'statgrid' }, rows),
      h('div', { class: 'statfoot' },
        h('span', {}, `${t.magSize} rds`), h('span', {}, `${t.reloadTime.toFixed(1)} s reload`), h('span', {}, t.modes.join(' / ')),
        h('span', {}, t.zoom > 1 ? `${t.zoom}× optic` : t.reticle === 'irons' ? 'iron sights' : '1× optic'),
        t.suppressed ? h('span', {}, 'suppressed') : null,
        t.notes.map(n => h('span', { class: 'warn' }, n))));
  }

  function renderActions(): void {
    actions.replaceChildren(
      h('div', { class: 'swatches' }, FINISHES.map(f => h('button', { class: 'swatch' + (getFinish() === f.id ? ' on' : ''), title: f.name, style: { background: '#' + f.color.toString(16).padStart(6, '0') }, onclick: () => applyFinish(f.id) }))),
      h('div', { class: 'swatches', title: 'Furniture: stock, grip and handguard' }, FURNITURES.map(f => h('button', { class: 'swatch sq' + (getFurniture() === f.id ? ' on' : ''), title: f.name, style: { background: '#' + f.color.toString(16).padStart(6, '0') }, onclick: () => applyFurniture(f.id) }))),
      h('label', { class: 'cond', title: 'Condition: factory new to battle worn' }, h('span', { class: 'label' }, 'Wear'),
        h('input', { type: 'range', min: '0', max: '1', step: '0.01', value: String(getWear()), oninput: (e: Event) => applyWear(parseFloat((e.target as HTMLInputElement).value)) })),
      h('button', { class: 'btn' + (explodeTarget ? ' on' : ''), onclick: toggleExplode }, 'Exploded'),
      h('button', { class: 'btn', onclick: () => { pop.classList.toggle('open'); renderPop(); } }, 'Builds'),
      h('button', { class: 'btn', onclick: () => resetBuild() }, 'Reset'),
      h('button', { class: 'btn primary', onclick: () => go('range') }, 'Test fire'),
    );
  }

  function renderPop(): void {
    const input = h('input', { placeholder: 'Name this build, press Enter', maxlength: 40 });
    input.addEventListener('keydown', e => {
      e.stopPropagation();
      if (e.key === 'Enter' && input.value.trim()) { saveBuild(input.value.trim()); renderPop(); }
    });
    pop.replaceChildren(input, h('div', { style: { marginTop: '8px' } },
      savedBuilds().length === 0 ? h('div', { class: 'chips', style: { padding: '4px' } }, 'No saved builds yet') : null,
      savedBuilds().map(s => h('div', { class: 'saved' },
        h('button', { onclick: () => { loadSaved(s.name); pop.classList.remove('open'); } }, s.name, ' ', h('span', { class: 'label' }, platformLabel(PARTS.get(s.build.part)!))),
        h('button', { class: 'x', title: 'Delete', onclick: () => { deleteSaved(s.name); renderPop(); } }, '×')))));
  }

  const dotEls = new Map<string, HTMLElement>();
  function renderDots(): void {
    dots.replaceChildren();
    dotEls.clear();
    for (const sp of weapon!.sockets) {
      if (sp.filled) continue;
      const d = h('button', { class: 'dot' + (sp.key === selected ? ' on' : ''), onclick: () => select(sp.key === selected ? null : sp.key) }, '+', h('span', { class: 'tip' }, sp.socket.label));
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
  const onDown = (e: PointerEvent) => { downAt = [e.clientX, e.clientY]; pop.classList.remove('open'); };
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
    else if (e.key === 'Escape') { select(null); pop.classList.remove('open'); }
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
  window.addEventListener('resize', resize);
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
    cancelAnimationFrame(raf);
    off();
    window.removeEventListener('resize', resize);
    window.removeEventListener('keydown', onKey);
    controls.dispose();
    weapon?.dispose();
    composer.dispose();
    renderer.dispose();
    renderer.forceContextLoss();   // release the GPU context now instead of whenever the browser collects it
    scene.environment?.dispose();
  };
}
