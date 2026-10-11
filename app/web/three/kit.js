// Shared helpers for the 3D scenes.
// Performance rules: static scenery is merged into one mesh per material (Batcher),
// repeated props use InstancedMesh, phones render at a lower pixel ratio and 30 fps,
// and the loop stops entirely while the scene is hidden (tab switched / app backgrounded).
import * as THREE from '../vendor/three.module.min.js';
import { mergeGeometries } from '../vendor/BufferGeometryUtils.js';

export const FID = new URLSearchParams(location.search).get('fid') || '';
export const send = m => parent.postMessage({ ...m, fid: FID }, '*');
export const IS_MOBILE = matchMedia('(pointer: coarse)').matches || Math.min(screen.width, screen.height) < 700;

export function createRenderer() {
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, IS_MOBILE ? 1.5 : 1.75));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  document.body.appendChild(renderer.domElement);
  return renderer;
}

/** Runs `frame(t, dt)` at up to 60 fps (30 on phones). Paused while hidden. */
export function startLoop(renderer, frame) {
  const minDt = IS_MOBILE ? 1 / 31 : 0;
  let active = true, last = performance.now(), acc = 0;
  const clock = { t: 0 };
  const tick = now => {
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    acc += dt;
    if (acc < minDt) return;
    clock.t += acc;
    frame(clock.t, acc);
    acc = 0;
  };
  const apply = () => {
    const on = active && document.visibilityState === 'visible';
    renderer.setAnimationLoop(on ? tick : null);
    last = performance.now();
  };
  addEventListener('message', e => {
    if (e.data && e.data.type === 'active') { active = !!e.data.value; apply(); }
  });
  document.addEventListener('visibilitychange', apply);
  apply();
}

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _e = new THREE.Euler(), _s = new THREE.Vector3(), _p = new THREE.Vector3();
export function matrixOf(x, y, z, ry = 0, sx = 1, sy = 1, sz = 1, rx = 0, rz = 0) {
  _e.set(rx, ry, rz);
  return new THREE.Matrix4().compose(_p.set(x, y, z), _q.setFromEuler(_e), _s.set(sx, sy, sz));
}

/** Collects static geometry and merges it into one mesh per material. */
export class Batcher {
  constructor(scene) { this.scene = scene; this.groups = new Map(); }

  add(geometry, color, matrix, opts = {}) {
    const { cast = true, receive = true, emissive = 0, emissiveIntensity = 0, roughness = 0.85, metalness = 0,
            transparent = false, opacity = 1, map = null, flat = false } = opts;
    const key = [color, cast, receive, emissive, emissiveIntensity, roughness, metalness, transparent, opacity, map?.uuid, flat].join('|');
    let g = this.groups.get(key);
    if (!g) {
      g = { geos: [], cast, receive, mat: new THREE.MeshStandardMaterial({ color, emissive, emissiveIntensity, roughness,
        metalness, transparent, opacity, map, flatShading: flat }) };
      this.groups.set(key, g);
    }
    const geo = geometry.clone();
    geo.applyMatrix4(matrix);
    g.geos.push(geo);
  }

  box(w, h, d, color, x, y, z, opts = {}) {
    this.add(new THREE.BoxGeometry(w, h, d), color, matrixOf(x, y, z, opts.ry || 0), opts);
  }

  cyl(rt, rb, h, color, x, y, z, opts = {}) {
    this.add(new THREE.CylinderGeometry(rt, rb, h, opts.seg || 12), color, matrixOf(x, y, z, 0, 1, 1, 1, opts.rx || 0, opts.rz || 0), opts);
  }

  flush() {
    for (const g of this.groups.values()) {
      const merged = mergeGeometries(g.geos, false);
      g.geos.forEach(x => x.dispose());
      const mesh = new THREE.Mesh(merged, g.mat);
      mesh.castShadow = g.cast;
      mesh.receiveShadow = g.receive;
      mesh.matrixAutoUpdate = false;
      this.scene.add(mesh);
    }
    this.groups.clear();
  }
}

/** One InstancedMesh from a list of matrices (and optional per-instance colours). */
export function instanced(scene, geometry, material, matrices, colors = null, { cast = true, receive = false } = {}) {
  const mesh = new THREE.InstancedMesh(geometry, material, matrices.length);
  matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
  if (colors) colors.forEach((c, i) => mesh.setColorAt(i, new THREE.Color(c)));
  mesh.castShadow = cast;
  mesh.receiveShadow = receive;
  mesh.instanceMatrix.needsUpdate = true;
  scene.add(mesh);
  return mesh;
}

export function canvasTexture(w, h, draw, { repeat = null, srgb = true } = {}) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}

export function label(scene, text, x, y, z, size = 4, { color = '#0f172a', bg = 'rgba(255,255,255,.9)' } = {}) {
  const font = '700 44px system-ui, -apple-system, "Segoe UI", sans-serif';
  const c = document.createElement('canvas');
  const g = c.getContext('2d');
  g.font = font;
  c.width = Math.ceil(g.measureText(text).width) + 44; c.height = 72;
  g.font = font;
  g.fillStyle = bg;
  g.beginPath(); g.roundRect(0, 0, c.width, c.height, 24); g.fill();
  g.fillStyle = color; g.textBaseline = 'middle'; g.textAlign = 'center';
  g.fillText(text, c.width / 2, 38);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false }));
  s.scale.set(size * c.width / c.height, size, 1);
  s.position.set(x, y, z);
  s.renderOrder = 10;
  scene.add(s);
  return s;
}

/** Soft radial "light pool" decal: fakes a lamp lighting the floor without shadow maps. */
export function glowDecal(scene, x, y, z, radius, color = 0xffc87a) {
  const tex = canvasTexture(128, 128, (g, w) => {
    const r = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    r.addColorStop(0, 'rgba(255,255,255,1)');
    r.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = r; g.fillRect(0, 0, w, w);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(radius * 2, radius * 2),
    new THREE.MeshBasicMaterial({ map: tex, color, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
  m.rotation.x = -Math.PI / 2;
  m.position.set(x, y, z);
  m.renderOrder = 2;
  scene.add(m);
  return m;
}

/** Distinguishes a tap from an orbit drag. */
export function onTap(el, cb) {
  let down = null;
  el.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY, performance.now()]; });
  el.addEventListener('pointerup', e => {
    if (!down) return;
    const moved = Math.hypot(e.clientX - down[0], e.clientY - down[1]);
    if (moved < 8 && performance.now() - down[2] < 600) cb(e);
    down = null;
  });
}

export function pointerNdc(el, e, out = new THREE.Vector2()) {
  const r = el.getBoundingClientRect();
  return out.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
}

export const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
