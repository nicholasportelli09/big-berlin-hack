import './style.css';
import * as THREE from 'three';
import { loadTerrain } from './geo.js';
import { buildTerrainMesh, Layers } from './terrain.js';
import { CameraDirector } from './camera.js';
import { Markers } from './markers.js';
import { Summit, formatZurich } from './summit.js';
import { LEVELS } from './avalanche.js';
import { DEMO, parseShorthand } from './fake.js';

const $ = (id) => document.getElementById(id);
const native = window.webkit?.messageHandlers?.summit;
const params = new URLSearchParams(location.search);

function post(msg) {
  if (native) native.postMessage(msg);
  else console.log('[summit event]', JSON.stringify(msg));
}

async function main() {
  const [geo, places, routes, slf] = await Promise.all([
    loadTerrain('data/'),
    fetch('data/places.json').then((r) => r.json()),
    fetch('data/routes.geojson').then((r) => r.json()),
    fetch('data/slf_zermatt.json').then((r) => r.json()).catch(() => null),
  ]);
  const bulletin = slf?.bulletin ?? null;
  if (params.has('bare')) document.body.classList.add('bare');

  // Renderer
  const canvas = $('map');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: params.has('shot') });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0xc9d6e3);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(50, 1, 20, 90000);
  const resize = () => {
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
  };
  window.addEventListener('resize', resize);
  resize();

  // Sky gradient: a big inverted sphere
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(80000, 32, 16),
    new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false,
      vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: 'varying vec3 vP; void main(){ float h = clamp(normalize(vP).y * 2.5, 0.0, 1.0); gl_FragColor = vec4(mix(vec3(0.79,0.84,0.89), vec3(0.36,0.56,0.80), h), 1.0); }',
    }),
  );
  scene.add(sky);

  const mesh = buildTerrainMesh(geo, 2);
  scene.add(mesh);
  const layers = new Layers(mesh, geo, bulletin);
  await layers.init();

  const director = new CameraDirector(camera, canvas, geo);
  director.controls.setLookAt(6000, 13200, 12800, 0, 2600, 0, false);
  const markers = new Markers(scene, geo);
  markers.addPlaces(places);

  const ui = makeUi(bulletin);
  const summit = new Summit({ geo, layers, director, markers, places, routes, bulletin, ui });

  // Public API for Swift (CONTRACT section 2) and the debug box.
  window.summit = {
    apply: async (cmd) => {
      const res = await summit.apply(cmd);
      post({ type: 'result', ok: res.ok, say: res.say, error: res.error });
      return res;
    },
    // Several calls in order (a specialist may answer with two).
    applyAll: async (cmds) => {
      const out = [];
      for (const c of cmds) out.push(await window.summit.apply(c));
      return out;
    },
    setPosition: (p) => summit.setPosition(p),
    get state() {
      const { p, t } = director.pose();
      return { camera: p.toArray(), target: t.toArray(), me: summit.me, hazards: summit.hazards.length };
    },
  };

  // On-screen zoom (pinch and wheel work too)
  $('zoom-in').onclick = () => director.zoom(0.5);
  $('zoom-out').onclick = () => director.zoom(2);

  // Tap on the terrain -> "picked"
  const ray = new THREE.Raycaster();
  let down = null;
  canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
  canvas.addEventListener('pointerup', (e) => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6 || performance.now() - down.t > 400) return;
    const ndc = new THREE.Vector2((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObject(mesh, false)[0];
    if (!hit) return;
    const [lat, lon] = geo.sceneToLatLon(hit.point.x, hit.point.z);
    post({ type: 'picked', lat: +lat.toFixed(6), lon: +lon.toFixed(6), elevation_m: Math.round(geo.heightAt(hit.point.x, hit.point.z)) });
  });

  // Render loop
  const clock = new THREE.Clock();
  const tmp = new THREE.Vector3();
  renderer.setAnimationLoop(() => {
    const dt = Math.min(clock.getDelta(), 0.1);
    director.update(dt);
    layers.tick(dt);
    if (markers.me) {
      const d = camera.position.distanceTo(markers.me.position);
      markers.me.scale.setScalar(Math.max(4, d * 0.012));
    }
    sky.position.copy(camera.position);
    tmp.set(0, 0, 0);
    renderer.render(scene, camera);
  });

  // Debug box (desktop browser, or ?debug=1 inside the app)
  if ((!native && !params.has('nodebug')) || params.has('debug')) setupDebug();

  $('loading').style.opacity = 0;
  setTimeout(() => $('loading').remove(), 500);
  post({ type: 'ready' });

  if (params.has('demo')) runDemo();
  if (params.has('cmd')) {
    for (const c of params.getAll('cmd')) await window.summit.apply(parseShorthand(c));
  }
}

function makeUi(bulletin) {
  // Bulletin badge: always on screen, with its issue time (BRIEF honesty rules).
  const lvl = bulletin ? LEVELS[bulletin.dangerRatings?.[0]?.mainValue] : null;
  const badge = $('bulletin');
  if (lvl) {
    $('b-lvl').textContent = lvl.n;
    $('b-lvl').style.background = lvl.color;
    $('b-title').textContent = `Avalanche danger ${lvl.n} · ${lvl.word}`;
    const stale = bulletin.validTime?.endTime && Date.now() > Date.parse(bulletin.validTime.endTime);
    $('b-sub').textContent = `SLF ${bulletin.regions?.[0]?.name || ''}, as of ${formatZurich(bulletin.publicationTime)}${stale ? ' · out of date' : ''}`;
    badge.classList.toggle('stale', !!stale);
    const det = $('bulletin-detail');
    const probs = (bulletin.avalancheProblems || []).map((p) => {
      const core = p.customData?.CH?.coreZoneText;
      return `<p><b>${String(p.problemType).replace(/_/g, ' ')}</b>${core ? ': ' + esc(core) : ''}</p>`;
    });
    const first = bulletin.avalancheProblems?.[0]?.comment;
    det.innerHTML = `<h3>SLF avalanche bulletin · ${esc(bulletin.regions?.[0]?.name || '')}</h3>
      <div class="meta">Issued ${formatZurich(bulletin.publicationTime)} · valid until ${formatZurich(bulletin.validTime?.endTime)}</div>
      ${probs.join('')}${first ? `<p>${esc(first).replace(/&lt;br\s*\/?&gt;/g, '<br>')}</p>` : ''}
      <div class="meta">Official bulletin stored on the phone. Summit is an aid, not a replacement for training, a guide or the bulletin.</div>`;
    badge.addEventListener('click', () => det.classList.toggle('hidden'));
  } else {
    $('b-title').textContent = 'No avalanche bulletin stored';
    $('b-sub').textContent = 'Check slf.ch when you have signal';
  }

  let toastTimer;
  const chips = ['slope', 'avalanche', 'routes', 'topo'];
  const chipsEl = $('chips');
  chipsEl.innerHTML = chips.map((c) => `<span data-layer="${c}">${c}</span>`).join('');
  chipsEl.addEventListener('click', (e) => {
    const l = e.target.dataset?.layer;
    if (!l) return;
    const on = e.target.classList.contains('on');
    window.summit.apply({ name: 'set_layer', arguments: { layer: l, visible: !on } });
  });

  return {
    onResult(cmd, res) {
      const t = $('toast');
      const text = res.ok ? res.say : `Sorry, I couldn't do that (${res.error}).`;
      if (!text) return;
      t.textContent = text;
      t.classList.remove('hidden', 'fade');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => t.classList.add('fade'), Math.max(4000, text.length * 70));
      log(`${JSON.stringify(cmd)}\n→ ${JSON.stringify(res)}`);
    },
    onLayers(layers) {
      for (const el of chipsEl.children) el.classList.toggle('on', layers.isOn(el.dataset.layer));
      $('legend').classList.toggle('hidden', !layers.isOn('slope'));
    },
    onRoute(r) {
      const el = $('route-card');
      if (!r) return el.classList.add('hidden');
      if (r.options) {
        el.innerHTML = `<strong>${esc(r.title)}</strong>` + r.options.map((o, i) => `
          <button class="opt${o.selected ? ' sel' : ''}" data-i="${i}">
            <i style="background:${o.color}">${i + 1}</i>
            <span><b>${esc(o.label)}</b> <small>${esc(o.why)}</small><br>
            <small>${(o.length_m / 1000).toFixed(1)} km · ↑${Math.round(o.ascent_m / 10) * 10} m · ~${o.hours < 1 ? Math.max(10, Math.round(o.hours * 6) * 10) + ' min' : o.hours.toFixed(1) + ' h'} · max ${o.max_slope_deg}°${o.bulletin_zone_m >= 50 ? ` · ${Math.round(o.bulletin_zone_m / 10) * 10} m bulletin zone` : ''}</small></span>
          </button>`).join('') + `<div class="note">${esc(r.note)}</div>`;
        el.querySelectorAll('button.opt').forEach((b) => (b.onclick = () => r.onSelect(+b.dataset.i)));
      } else {
        el.innerHTML = `<strong>${esc(r.title)}</strong>${r.lines.map((l) => `<div>${esc(l)}</div>`).join('')}`;
      }
      el.classList.remove('hidden');
    },
    busy(text) {
      const el = $('busy');
      el.textContent = text || '';
      el.classList.toggle('hidden', !text);
    },
    onBulletinFocus() {
      const b = $('bulletin');
      b.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.06)' }, { transform: 'scale(1)' }], { duration: 600 });
    },
  };
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

function log(line) {
  const el = $('log');
  if (!el) return;
  el.textContent = (line + '\n' + el.textContent).slice(0, 4000);
}

function setupDebug() {
  $('debug').classList.remove('hidden');
  const run = async (cmd) => (Array.isArray(cmd) ? window.summit.applyAll(cmd) : window.summit.apply(cmd));
  const box = $('demo-buttons');
  for (const d of DEMO) {
    const b = document.createElement('button');
    b.textContent = d.label;
    b.onclick = () => run(d.cmd);
    box.appendChild(b);
  }
  $('cmd-form').addEventListener('submit', (e) => {
    e.preventDefault();
    try { run(parseShorthand($('cmd').value)); } catch (err) { log('parse error: ' + err.message); }
  });
}

async function runDemo() {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  await wait(1500);
  for (const d of DEMO.slice(0, 6)) {
    await (Array.isArray(d.cmd) ? window.summit.applyAll(d.cmd) : window.summit.apply(d.cmd));
    await wait(5000);
  }
}

main().catch((e) => {
  console.error(e);
  const l = $('loading');
  if (l) l.innerHTML = `<span>Could not load the map: ${esc(e.message)}</span>`;
  post({ type: 'result', ok: false, error: 'page failed to load: ' + e.message });
});
