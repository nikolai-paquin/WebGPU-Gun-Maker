import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { makeEnvironment } from '../core/assets';
import { createHands } from '../range/hands';
import { group, h, kind, row, stat, watchSize, type Shell } from '../ui';

/** Harness for the rigged hands: both hands gripping reference bars, with an open/close slider. */
export function mountHandsView(shell: Shell): () => void {
  const stage = shell.stage;
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.3;
  stage.append(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x16171a);
  scene.environment = makeEnvironment(renderer);
  const key = new THREE.DirectionalLight(0xffffff, 2); key.position.set(0.5, 1, 0.8);
  scene.add(key);
  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 10);
  const params = new URLSearchParams(location.hash.split('?')[1] ?? '');
  const view = (params.get('v') ?? '0.45,0.25,0.5').split(',').map(Number);
  camera.position.set(view[0], view[1], view[2]);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 0, 0.02);

  const a = parseFloat(params.get('a') ?? '0.016'), b = parseFloat(params.get('b') ?? '0.022');
  const hands = createHands(scene, { a, b, trigger: params.has('trigger') }, { a, b });
  const barMat = new THREE.MeshStandardMaterial({ color: 0x884422, roughness: 0.6 });
  const mkBar = (x: number) => { const m = new THREE.Mesh(new THREE.BoxGeometry(a * 2, 0.24, b * 2), barMat); m.position.x = x; scene.add(m); return m; };
  mkBar(0.1); mkBar(-0.1);
  hands.right.position.x = 0.1;
  hands.left.position.x = -0.1;
  scene.add(new THREE.AxesHelper(0.06));
  let open = parseFloat(params.get('open') ?? '0');
  const slider = h('input', { type: 'range', min: '0', max: '1', step: '0.01', value: String(open) });
  const val = h('span', { class: 'val' });
  const sync = () => { slider.style.setProperty('--p', open * 100 + '%'); val.textContent = Math.round(open * 100) + '%'; };
  slider.addEventListener('input', () => { open = parseFloat(slider.value); sync(); });
  sync();
  const pose = group('Pose');
  pose.body.append(row('Open', h('div', { class: 'slider' }, slider, val)));
  shell.panel.append(pose.el);
  shell.list.append(kind('Rig check'), h('p', { class: 'empty' }, 'Both hands grip a reference bar the size of a weapon grip. Drag to turn them.'));
  shell.label.append(h('div', { class: 'title' }, h('h1', {}, 'Hands'), h('span', {}, 'Rig check')),
    h('dl', { class: 'stats' }, stat('Grip', `${(a * 2000).toFixed(0)} × ${(b * 2000).toFixed(0)} mm`)));

  const resize = () => { renderer.setSize(stage.clientWidth, stage.clientHeight); camera.aspect = stage.clientWidth / stage.clientHeight; camera.updateProjectionMatrix(); };
  const unwatch = watchSize(stage, resize); resize();
  let raf = 0;
  const tick = () => {
    raf = requestAnimationFrame(tick);
    controls.update();
    hands.setLeftOpen(open);
    hands.updateArms();
    renderer.render(scene, camera);
  };
  tick();
  return () => { cancelAnimationFrame(raf); unwatch(); controls.dispose(); renderer.dispose(); renderer.forceContextLoss(); };
}
