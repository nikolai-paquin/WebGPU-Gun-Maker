import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { makeEnvironment } from '../core/assets';
import { createHands } from '../range/hands';
import { h } from '../ui';

/** Harness for the rigged hands: both hands gripping reference bars, with an open/close slider. */
export function mountHandsView(el: HTMLElement): () => void {
  const stage = h('div', { class: 'stage' });
  el.append(stage);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.3;
  stage.append(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x2a2c30);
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
  const slider = h('input', { type: 'range', min: '0', max: '1', step: '0.01', value: String(open), style: { position: 'absolute', left: '24px', top: '70px', zIndex: '9' },
    oninput: (e: Event) => { open = parseFloat((e.target as HTMLInputElement).value); } });
  el.append(slider);

  const resize = () => { renderer.setSize(stage.clientWidth, stage.clientHeight); camera.aspect = stage.clientWidth / stage.clientHeight; camera.updateProjectionMatrix(); };
  window.addEventListener('resize', resize); resize();
  let raf = 0;
  const tick = () => {
    raf = requestAnimationFrame(tick);
    controls.update();
    hands.setLeftOpen(open);
    hands.updateArms();
    renderer.render(scene, camera);
  };
  tick();
  return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); controls.dispose(); renderer.dispose(); renderer.forceContextLoss(); };
}
