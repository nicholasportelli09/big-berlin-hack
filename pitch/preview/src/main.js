// SUMMIT pitch preview: real Zermatt terrain + SLF bulletin, scripted voice -> tool call -> map sequence.
import * as THREE from 'three';
import { buildTerrain, buildBeam, decodeHeights, wgs84ToLv95, UNIT, BASE, EXAG } from './terrain.js';
import * as ui from './ui.js';
import { createDirector } from './director.js';

const DATA = JSON.parse(document.getElementById('summit-data').textContent);
const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 2, 30000);

// ---- camera rig: orbit around a target; the director tweens these numbers ----
export const rig = { tx: 0, ty: 0, tz: 0, dist: 3200, az: 2.3, pol: 0.95 };
function applyRig() {
  const s = Math.sin(rig.pol);
  camera.position.set(rig.tx + rig.dist * s * Math.sin(rig.az), rig.ty + rig.dist * Math.cos(rig.pol), rig.tz + rig.dist * s * Math.cos(rig.az));
  camera.lookAt(rig.tx, rig.ty, rig.tz);
}

function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.fov = w < h ? 55 : 38;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

// ---- user orbit: drag to rotate, wheel / pinch to zoom; idle drift resumes on its own ----
let drag = null, userUntil = 0;
canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', (e) => {
  if (!drag) return;
  rig.az -= (e.clientX - drag.x) * 0.005;
  rig.pol = THREE.MathUtils.clamp(rig.pol - (e.clientY - drag.y) * 0.004, 0.25, 1.35);
  drag = { x: e.clientX, y: e.clientY };
  userUntil = performance.now() + 4000;
});
canvas.addEventListener('pointerup', () => { drag = null; });
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  rig.dist = THREE.MathUtils.clamp(rig.dist * Math.exp(e.deltaY * 0.001), 120, 5000);
  userUntil = performance.now() + 4000;
}, { passive: false });

async function start() {
  const [raw, texture] = await Promise.all([
    decodeHeights(DATA.heights),
    new THREE.TextureLoader().loadAsync(DATA.texture),
  ]);
  texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  texture.generateMipmaps = true;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  const terrain = buildTerrain(DATA.terrain, raw, texture, DATA.slf);
  scene.add(terrain.group);
  const beam = buildBeam();
  scene.add(beam);

  const labels = ui.makeLabels(DATA.places.filter((p) => SHOWN.includes(p.name)))
    .map((p) => ({ ...p, pos: terrain.toWorld(p.lat, p.lon) }));
  const ctx = { rig, terrain, beam, labels, data: DATA, lv95: wgs84ToLv95, UNIT, BASE, EXAG, userBusy: () => performance.now() < userUntil };
  const director = createDirector(ctx);

  let last = performance.now(), elapsed = 0;
  const tmp = new THREE.Vector3();
  renderer.setAnimationLoop(() => {
    const now = performance.now(), dt = Math.min((now - last) / 1000, 0.05);
    last = now; elapsed += dt;
    director.tick(dt);
    const t = elapsed;
    terrain.uniforms.uTime.value = t;
    beam.material.uniforms.uTime.value = t;
    ui.tickWave(t);
    applyRig();
    renderer.render(scene, camera);
    placeLabels(labels, terrain, tmp);
  });
  director.run(0);
}

const SHOWN = ['Matterhorn', 'Hörnli hut', 'Zermatt', 'Gornergrat', 'Breithorn', 'Monte Rosa hut', 'Schwarzsee', 'Riffelsee'];

// Project labels to the screen; hide those behind terrain (march along the view ray).
function placeLabels(labels, terrain, v) {
  const w = window.innerWidth, h = window.innerHeight, taken = [];
  for (const l of labels) {
    v.copy(l.pos).project(camera);
    let vis = l.on !== false && v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1;
    if (vis) {
      const cx = camera.position.x, cy = camera.position.y, cz = camera.position.z;
      for (let s = 1; s < 25 && vis; s++) { // ignore the last stretch: the slope right at the place
        const f = s / 28, x = cx + (l.pos.x - cx) * f, z = cz + (l.pos.z - cz) * f, y = cy + (l.pos.y + 4 - cy) * f;
        if (terrain.inside(x, z) && terrain.heightAt(x, z) > y + 1.5) vis = false;
      }
    }
    const sx = (v.x + 1) / 2 * w, sy = (1 - v.y) / 2 * h, lw = l.el.offsetWidth || 120;
    if (vis && taken.some((r) => Math.abs(r.x - sx) < (r.w + lw) / 2 + 6 && Math.abs(r.y - sy) < 30)) vis = false;
    if (vis) taken.push({ x: sx, y: sy, w: lw });
    if (vis !== l.visible) { l.el.style.opacity = vis ? 1 : 0; l.visible = vis; }
    if (vis) l.el.style.transform = `translate(${sx.toFixed(1)}px, ${sy.toFixed(1)}px) translate(-50%, -100%)`;
  }
}

start().catch((e) => {
  console.error(e);
  document.getElementById('hero').classList.add('on');
  document.querySelector('#hero p').textContent = `Could not start WebGL: ${e.message}`;
});
