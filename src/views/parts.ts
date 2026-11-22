import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { hasPart, instantiate, makeEnvironment } from '../core/assets';
import { ALL, fits, PARTS, SLOT_LABEL } from '../core/manifest';
import type { PartDef } from '../core/types';
import { h } from '../ui';

/** Static checks of every part against the contract. Returns issues per part id. */
export function validateParts(): Map<string, string[]> {
  const out = new Map<string, string[]>();
  const railTags = [...new Set(ALL.flatMap(p => p.sockets.filter(s => s.slot === 'rail').flatMap(s => s.tags)))];
  const contexts = ALL.flatMap(p => p.sockets.map(s => ({ s, ctx: p.slot === 'rail' ? [...s.tags, ...railTags] : s.tags })));
  for (const p of ALL) {
    const issues: string[] = [];
    const fx = new Set(p.fx.map(f => f.name));
    const sock = new Set(p.sockets.map(s => s.name));
    const need = (cond: boolean, msg: string) => { if (!cond) issues.push(msg); };
    need(hasPart(p.id), 'GLB failed to load');
    need(p.tris <= 60000, `over triangle budget (${p.tris})`);
    const size = p.bbox.max.map((v, i) => v - p.bbox.min[i]);
    need(Math.max(...size) < 1.3 && Math.max(...size) > 0.008, `suspicious size ${size.map(v => (v * 1000).toFixed(0)).join('×')} mm`);
    for (const s of p.sockets) {
      if (!s.default) continue;
      const d = PARTS.get(s.default.split('>')[0]);
      if (!d) issues.push(`socket ${s.name}: default "${s.default}" does not exist`);
      else if (!fits(d, s, p.slot === 'rail' ? [...s.tags, ...railTags] : s.tags)) issues.push(`socket ${s.name}: default "${s.default}" does not fit`);
    }
    switch (p.slot) {
      case 'receiver':
        need(!!p.base, 'missing base stats'); need(fx.has('eject'), 'missing fx eject'); need(fx.has('sight'), 'missing fx sight');
        need(sock.has('barrel'), 'missing barrel socket'); need(sock.has('magazine'), 'missing magazine socket');
        break;
      case 'barrel': need(fx.has('muzzle'), 'missing fx muzzle'); break;
      case 'muzzle': need(fx.has('muzzle'), 'missing fx muzzle'); break;
      case 'optic': need(fx.has('sight'), 'missing fx sight'); need(!!p.props.reticle, 'missing props.reticle'); break;
      case 'magazine':
        need(typeof p.props.magSize === 'number', 'missing props.magSize');
        need(p.nodes.some(n => n.startsWith('round_')), 'no visible round_N nodes');
        break;
      case 'rail': need(sock.has('mount'), 'missing mount socket'); break;
      case 'handguard': if (!p.props.pumps) need(['rail_bottom', 'rail_left', 'rail_right'].every(n => sock.has(n)), 'missing rail sockets'); break;   // pump forends hug the magazine tube
      case 'accessory': if (p.props.laserColor || p.props.lumens) need(fx.has('emit'), 'missing fx emit'); break;
    }
    if (p.slot !== 'receiver') need(contexts.some(c => fits(p, c.s, c.ctx)), 'orphan: no socket accepts this part');
    if (issues.length) out.set(p.id, issues);
  }
  return out;
}

export function mountParts(el: HTMLElement): () => void {
  const stage = h('div', { class: 'stage' });
  el.append(stage);
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.25;
  stage.append(renderer.domElement);
  const scene = new THREE.Scene();
  scene.environment = makeEnvironment(renderer);
  const key = new THREE.DirectionalLight(0xffffff, 2); key.position.set(1, 2, 1.5);
  const rim = new THREE.DirectionalLight(0xa9c7ff, 1.4); rim.position.set(-1.5, 0.8, -1.6);
  scene.add(key, rim);
  const grid = new THREE.GridHelper(1, 100, 0x55585e, 0x2c2f34);
  (grid.material as THREE.Material).transparent = true; (grid.material as THREE.Material).opacity = 0.5;
  const axes = new THREE.AxesHelper(0.05);
  scene.add(grid, axes);
  const camera = new THREE.PerspectiveCamera(30, 1, 0.005, 20);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  const issues = validateParts();
  const tags = h('div', {});
  const left = h('div', { class: 'panel ph-left' });
  const right = h('div', { class: 'panel ph-right' });
  const warnCount = [...issues.values()].reduce((a, b) => a + b.length, 0);
  const summary = h('div', { class: 'ph-summary' }, `${ALL.length} parts · ${ALL.reduce((a, p) => a + p.tris, 0).toLocaleString()} tris · `,
    warnCount ? h('span', { style: { color: '#e8b04a' } }, `${warnCount} contract issues in ${issues.size} parts`) : h('span', { style: { color: 'var(--good)' } }, 'all contract checks pass'),
    '  ·  grid 1 cm');
  el.append(tags, left, right, summary);

  let current: THREE.Object3D | null = null;
  let markers: { obj: THREE.Object3D; el: HTMLElement }[] = [];
  let selected = (location.hash.split('?')[1] ?? '') || ALL[0]?.id;
  let filter = '';
  let wire = false;

  const search = h('input', { placeholder: 'Filter parts' });
  search.addEventListener('input', () => { filter = search.value.toLowerCase(); renderList(); });
  search.addEventListener('keydown', e => e.stopPropagation());
  const list = h('div', { class: 'ph-list' });
  left.append(search, list);

  function renderList(): void {
    const bySlot = new Map<string, PartDef[]>();
    for (const p of ALL) {
      if (filter && !(p.id + p.name + p.slot).toLowerCase().includes(filter)) continue;
      (bySlot.get(p.slot) ?? bySlot.set(p.slot, []).get(p.slot)!).push(p);
    }
    list.replaceChildren(...[...bySlot.entries()].flatMap(([slot, ps]) => [
      h('h4', { class: 'label' }, `${SLOT_LABEL[slot] ?? slot} · ${ps.length}`),
      ...ps.map(p => h('button', { class: 'ph-item' + (p.id === selected ? ' on' : ''), onclick: () => show(p.id) }, p.name,
        issues.has(p.id) ? h('span', { class: 'w' }, '! ' + issues.get(p.id)!.length) : h('span', {}, (p.tris / 1000).toFixed(1) + 'k'))),
    ]));
  }

  function show(id: string): void {
    const def = PARTS.get(id);
    if (!def) return;
    selected = id;
    history.replaceState(null, '', '#/parts?' + id);
    current?.removeFromParent();
    tags.replaceChildren();
    markers = [];
    current = instantiate(id);
    if (current) {
      scene.add(current);
      current.traverse(o => {
        const isSock = o.name.startsWith('socket_'), isFx = o.name.startsWith('fx_');
        if (!isSock && !isFx) return;
        const ball = new THREE.Mesh(new THREE.SphereGeometry(0.0025, 12, 8), new THREE.MeshBasicMaterial({ color: isSock ? 0xff6a2a : 0x7cc4ff, depthTest: false }));
        ball.renderOrder = 10;
        o.add(ball);
        if (isSock) { const a = new THREE.AxesHelper(0.02); (a.material as THREE.Material).depthTest = false; a.renderOrder = 9; o.add(a); }
        const tag = h('div', { class: 'tag3d ' + (isSock ? 'sock' : 'fx') }, o.name);
        tags.append(tag);
        markers.push({ obj: o, el: tag });
      });
      applyWire();
      const box = new THREE.Box3().setFromObject(current);
      const c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
      grid.position.y = Math.min(0, box.min.y);
      controls.target.copy(c);
      const d = Math.max(s.x, s.y, s.z) * 1.6 / Math.tan(THREE.MathUtils.degToRad(15)) / 2 + 0.05;
      camera.position.copy(c).add(new THREE.Vector3(0.8, 0.35, 0.6).normalize().multiplyScalar(d));
    }
    renderList();
    const size = def.bbox.max.map((v, i) => ((v - def.bbox.min[i]) * 1000).toFixed(0));
    const row = (k: string, v: string) => h('tr', {}, h('td', {}, k), h('td', {}, v));
    const iss = issues.get(id);
    right.replaceChildren(
      h('div', { class: 'label' }, SLOT_LABEL[def.slot] ?? def.slot), h('h2', {}, def.name),
      ...(iss ? iss.map(i => h('div', { class: 'issue' }, '! ' + i)) : [h('div', { class: 'ok' }, 'contract checks pass')]),
      h('table', {}, row('id', def.id), row('group', def.group), row('file', def.file), row('triangles', String(def.tris)),
        row('size W×H×L mm', `${size[0]}×${size[1]}×${size[2]}`), row('fits', def.fits.join(', ') || 'universal'), row('nodes', def.nodes.join(', '))),
      h('div', { class: 'label' }, 'Sockets'),
      h('table', {}, def.sockets.length ? def.sockets.map(s => row(`${s.name} → ${s.slot}`, `${s.tags.join(',') || 'any'}${s.default ? ' · ' + s.default : ''}`)) : row('none', '')),
      h('div', { class: 'label' }, 'FX markers'),
      h('table', {}, def.fx.length ? def.fx.map(f => row(f.name, f.pos.map(v => v.toFixed(3)).join(', '))) : row('none', '')),
      h('div', { class: 'label' }, 'Mods / props'),
      h('table', {}, ...Object.entries(def.mods).map(([k, v]) => row(k, (v > 0 ? '+' : '') + Math.round(v * 100) + '%')),
        ...Object.entries(def.props).map(([k, v]) => row(k, String(v))), def.base ? Object.entries(def.base).map(([k, v]) => row('base.' + k, String(v))) : []),
      h('button', { class: 'btn' + (wire ? ' on' : ''), onclick: () => { wire = !wire; applyWire(); show(id); } }, 'Wireframe'),
    );
  }

  const wireMat = new THREE.MeshBasicMaterial({ color: 0x9aa0a8, wireframe: true });
  function applyWire(): void {
    current?.traverse(o => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || m.geometry.type === 'SphereGeometry') return;
      m.userData.orig ??= m.material;
      m.material = wire ? wireMat : m.userData.orig;
    });
  }

  const onKey = (e: KeyboardEvent) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const i = ALL.findIndex(p => p.id === selected);
    const n = ALL[(i + (e.key === 'ArrowDown' ? 1 : ALL.length - 1)) % ALL.length];
    if (n) show(n.id);
    e.preventDefault();
  };
  window.addEventListener('keydown', onKey);
  const resize = () => {
    renderer.setSize(stage.clientWidth, stage.clientHeight);
    camera.aspect = stage.clientWidth / stage.clientHeight;
    camera.updateProjectionMatrix();
  };
  window.addEventListener('resize', resize);
  resize();
  if (selected) show(selected);

  const v = new THREE.Vector3();
  let raf = 0;
  const tick = () => {
    raf = requestAnimationFrame(tick);
    controls.update();
    renderer.render(scene, camera);
    for (const m of markers) {
      m.obj.getWorldPosition(v).project(camera);
      m.el.style.left = ((v.x + 1) / 2) * stage.clientWidth + 'px';
      m.el.style.top = ((1 - v.y) / 2) * stage.clientHeight + 'px';
    }
  };
  raf = requestAnimationFrame(tick);

  return () => {
    cancelAnimationFrame(raf);
    window.removeEventListener('keydown', onKey);
    window.removeEventListener('resize', resize);
    controls.dispose();
    renderer.dispose();
    renderer.forceContextLoss();   // release the GPU context now instead of whenever the browser collects it
    scene.environment?.dispose();
  };
}
