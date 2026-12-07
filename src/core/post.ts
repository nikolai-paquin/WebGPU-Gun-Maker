import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';

export { RenderPass };

/** HDR, multisampled composer. */
export function makeComposer(renderer: THREE.WebGLRenderer): EffectComposer {
  const size = renderer.getDrawingBufferSize(new THREE.Vector2());
  const target = new THREE.WebGLRenderTarget(size.x, size.y, { type: THREE.HalfFloatType, samples: 4 });
  return new EffectComposer(renderer, target);
}

/** Ground-truth ambient occlusion: contact shadows where parts meet and inside recesses. `radius` in metres. */
export function aoPass(scene: THREE.Scene, camera: THREE.Camera, radius: number, intensity = 1): GTAOPass {
  const p = new GTAOPass(scene, camera, 256, 256);
  p.updateGtaoMaterial({ radius, distanceExponent: 1.2, thickness: 1.2, scale: 1.15, samples: 12, distanceFallOff: 1 });
  p.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, rings: 2, samples: 8 });
  p.blendIntensity = intensity;
  // The pass draws every object with a normal material to find occlusion. Sprites (smoke, fire, blasts) have no surface:
  // drawn that way they come out as dark squares against the sky, so hide them for that draw like points and lines are.
  const hide = p.overrideVisibility.bind(p);
  p.overrideVisibility = () => {
    hide();
    const cache = (p as unknown as { _visibilityCache: Map<THREE.Object3D, boolean> })._visibilityCache;
    scene.traverse(o => { if ((o as THREE.Sprite).isSprite) { cache.set(o, o.visible); o.visible = false; } });
  };
  return p;
}

export function bloomPass(strength = 0.22, radius = 0.55, threshold = 1.0): UnrealBloomPass {
  return new UnrealBloomPass(new THREE.Vector2(256, 256), strength, radius, threshold);
}

const FinishShader = {
  uniforms: { tDiffuse: { value: null }, uTime: { value: 0 }, uVignette: { value: 0.32 }, uGrain: { value: 0.022 } },
  vertexShader: /* glsl */`varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse; uniform float uTime, uVignette, uGrain; varying vec2 vUv;
    void main() {
      vec4 c = texture2D(tDiffuse, vUv);
      vec2 d = (vUv - 0.5) * vec2(1.0, 0.85);
      c.rgb *= mix(1.0 - uVignette, 1.0, smoothstep(0.78, 0.28, length(d)));
      float n = fract(sin(dot(gl_FragCoord.xy + fract(uTime) * 61.0, vec2(12.9898, 78.233))) * 43758.5453);
      c.rgb += (n - 0.5) * uGrain;
      gl_FragColor = c;
    }`,
};

/** Tone mapping + colour space, then vignette and film grain. Returns the grain pass so `uTime` can be advanced. */
export function addFinish(composer: EffectComposer, vignette = 0.32, grain = 0.022): ShaderPass {
  composer.addPass(new OutputPass());
  const f = new ShaderPass(FinishShader);
  f.uniforms.uVignette.value = vignette;
  f.uniforms.uGrain.value = grain;
  composer.addPass(f);
  return f;
}
