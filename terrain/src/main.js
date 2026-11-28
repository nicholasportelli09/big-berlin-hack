// Summit app page: the 3D terrain is the screen, the UI floats on it. Driven by window.summit.apply(cmd)
// (CONTRACT section 2). Runs alone in the iOS web view, in a desktop browser, or inside simulator.html.
import './ui/app.css';
import * as THREE from 'three';
import { loadTerrain } from './geo.js';
import { buildTerrainMesh, Layers } from './terrain.js';
import { CameraDirector } from './camera.js';
import { Markers } from './markers.js';
import { Summit } from './summit.js';
import { icon } from './ui/icons.js';
import { makeHud, esc } from './ui/hud.js';
import { makeSheet } from './ui/sheet.js';
import { makeVoice } from './ui/voice.js';
import { makeEmergency } from './ui/emergency.js';
import { makeHazcam } from './ui/hazcam.js';

const $ = (id) => document.getElementById(id);
const native = window.webkit?.messageHandlers?.summit;
const params = new URLSearchParams(location.search);

// Page -> app events. Also mirrored to a parent frame (the simulator) and the console.
function post(msg) {
  if (native) native.postMessage(msg);
  else if (window.parent !== window) window.parent.postMessage({ summit: msg }, '*');
  else console.log('[summit event]', JSON.stringify(msg));
}

// Safe areas: env() on the phone; the simulator passes ?inset=top,bottom.
if (params.has('inset')) {
  const [t, b] = params.get('inset').split(',').map(Number);
  document.documentElement.style.setProperty('--sat', `${t || 0}px`);
  document.documentElement.style.setProperty('--sab', `${b || 0}px`);
}
const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
let forceReduced = params.get('reduced') === '1';
const reduced = () => forceReduced || motionQuery.matches;

async function main() {
  const [geo, places, routes, slf] = await Promise.all([
    loadTerrain('data/'),
    fetch('data/places.json').then((r) => r.json()),
    fetch('data/routes.geojson').then((r) => r.json()),
    fetch('data/slf_zermatt.json').then((r) => r.json()).catch(() => null),
  ]);
  const bulletin = slf?.bulletin ?? null;

  // ---- renderer: draws only when something changed (steady, cool phone) ----
  const canvas = $('map');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: params.has('shot') });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0xc9d6e3);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(50, 1, 20, 90000);
  let dirty = true;
  const invalidate = () => { dirty = true; };

  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(80000, 24, 12),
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
  const markers = new Markers(scene, geo);
  markers.addPlaces(places);
  layers.sweepFrom = () => director.probe() || summit.meScene();
  const applyMotion = () => {
    director.reduced = markers.reduced = layers.reduced = reduced();
    document.body.classList.toggle('reduced', reduced());
  };
  applyMotion();
  motionQuery.addEventListener?.('change', applyMotion);

  const resize = () => {
    const w = window.innerWidth;
    const h = window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    director.setSize(w, h);
    camera.updateProjectionMatrix();
    invalidate();
  };
  window.addEventListener('resize', resize);
  resize();

  // ---- UI ----
  let pendingSaid = '';
  let speakTimer = 0;
  let muted = false;
  let tts = params.get('tts') === '1'; // desktop only: read answers with the browser's own voice
  const speak = (text) => {
    if (native || !tts || muted || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  };

  const ui = {
    invalidate,
    busy: (text) => { $('busy').textContent = text || ''; $('busy').classList.toggle('hidden', !text); },
    onLayers: () => { hud.legend(); sheet.refresh(); invalidate(); },
    onRoute: (r) => {
      sheet.setRoute(r);
      if (r && document.body.dataset.mode === 'map') sheet.open('routes', 'half');
    },
    onBulletin: (h) => { sheet.setHere(h); sheet.open('bulletin', 'half'); },
    onEmergency: (v) => emergency.open(v),
    onHazard: (h) => hazcam.result(h),
    onCamera: () => hazcam.open(),
    onResult: (cmd, res) => {
      const said = pendingSaid;
      pendingSaid = '';
      voice.idle();
      const quietTool = ['select_route', 'clear_route', 'clear_hazards', 'mark_hazard'].includes(cmd?.name);
      if (res.ok && !res.say && !res.show && quietTool) return invalidate();
      const text = res.ok ? res.show || res.say || 'Done.' : `That did not work (${res.error}).`;
      sheet.setAnswer({ said, text, call: callText(cmd), acts: res.acts, speaking: res.ok && !!res.say });
      // Plain commands fold the sheet away so the map shows; bulletin and routes open their pane themselves.
      if (!['get_avalanche_forecast', 'trace_route', 'show_route', 'select_route', 'set_layer'].includes(cmd?.name) && sheet.state !== 'peek') sheet.set('peek');
      if (res.ok && res.say) {
        speak(res.say);
        clearTimeout(speakTimer);
        speakTimer = setTimeout(() => sheet.quiet(), Math.min(12000, 900 + res.say.length * 55));
      }
      invalidate();
    },
  };

  const summit = new Summit({ geo, layers, director, markers, places, routes, bulletin, ui });

  // Runs tool calls in order and reports each to the app; `said` is the transcript they answer.
  const apply = async (cmd) => {
    const res = await summit.apply(cmd);
    post({ type: 'result', ok: res.ok, say: res.say, error: res.error });
    return res;
  };
  const run = async (cmds, said = '') => {
    summit.lastTranscript = said || summit.lastTranscript;
    const out = [];
    for (let i = 0; i < cmds.length; i++) {
      pendingSaid = said;
      muted = i < cmds.length - 1; // only the last answer of a multi-call turn is spoken
      out.push(await apply(cmds[i]));
    }
    muted = false;
    return out;
  };

  const sheet = makeSheet({
    summit, layers,
    on: { apply, invalidate, cover: (top, bottom) => { director.setCover(top, bottom); invalidate(); } },
  });
  const goHome = () => {
    const s = summit.meScene();
    const y = geo.heightAt(s.x, s.z);
    return director.flyToPoint(new THREE.Vector3(s.x, y, s.z), 2600, { pitch: 34 });
  };
  const hud = makeHud({
    summit, director, layers, camera,
    on: {
      bulletin: () => { sheet.setHere({ place: 'Where you are', ...summit.pointInfo(summit.meScene().x, summit.meScene().z) }); sheet.open('bulletin', sheet.state === 'full' ? 'full' : 'half'); },
      sos: () => { post({ type: 'sos' }); run([{ name: 'create_emergency_report', arguments: { incident_type: 'other' } }]); },
      locate: goHome,
      // Toggle: stand at my position and look around, or back to the view from above.
      pov: () => (director.fp ? goHome() : apply({ name: 'set_view', arguments: { mode: 'first_person' } })),
    },
  });
  director.onMode = (mode) => {
    document.body.dataset.view = mode;
    $('pov').setAttribute('aria-pressed', String(mode === 'fp'));
    invalidate();
  };
  const voice = makeVoice({ native, post, run, reduced });
  const emergency = makeEmergency({ post, speak, on: { closed: invalidate } });
  const hazcam = makeHazcam({ native, post, run, reduced, on: { closed: invalidate } });

  $('dock-layers').innerHTML = `${icon.layers}<span>Layers</span>`;
  $('dock-camera').innerHTML = `${icon.camera}<span>Camera</span>`;
  $('dock-layers').onclick = () => (sheet.state !== 'peek' && sheet.tab === 'layers' ? sheet.set('peek') : sheet.open('layers', 'half'));
  $('dock-camera').onclick = () => hazcam.open();

  // First view: the user's position with the Matterhorn behind it.
  const homePose = () => {
    const s = summit.meScene();
    const T = new THREE.Vector3(s.x - 1700, geo.heightAt(s.x, s.z) + 420, s.z + 650);
    return { P: director.poseFor(T, 7600, 21, 108), T };
  };
  {
    const { P, T } = homePose();
    director.controls.setLookAt(P.x, P.y, P.z, T.x, T.y, T.z, false);
  }
  sheet.open('bulletin', 'peek');

  // ---- public API (CONTRACT section 2, plus the page-side extras listed in terrain/README.md) ----
  window.summit = {
    apply,
    applyAll: (cmds) => run(cmds),
    setPosition: (p) => summit.setPosition(p),
    // Swift drives the listening screen: { state: 'listening' | 'thinking' | 'idle', transcript?, level? }
    voice: (v) => { if (v?.transcript != null) { pendingSaid = v.transcript; summit.lastTranscript = v.transcript; } return voice.set(v); },
    ui: {
      // Jump straight to a screen (simulator buttons, screenshots, demos).
      show: (name) => showScreen(name),
      sheet: (state, tab) => (tab ? sheet.open(tab, state) : sheet.set(state)),
      photo: (url) => hazcam.setPhoto(url),
      reducedMotion: (on) => { forceReduced = !!on; applyMotion(); },
      speech: (on) => { tts = !!on; if (!on) window.speechSynthesis?.cancel(); },
    },
    get state() {
      const { p, t } = director.pose();
      return { camera: p.toArray(), target: t.toArray(), me: summit.me, hazards: summit.hazards.length, sheet: sheet.state, voice: document.body.dataset.voice, mode: document.body.dataset.mode, frames };
    },
  };

  async function showScreen(name) {
    emergency.close();
    hazcam.close();
    voice.idle();
    const reset = async () => {
      await summit.apply({ name: 'clear_route', arguments: {} });
      await summit.apply({ name: 'clear_hazards', arguments: {} });
      for (const l of ['slope', 'avalanche', 'routes']) await layers.set(l, false);
      await layers.set('satellite', true);
      ui.onLayers();
    };
    switch (name) {
      case 'home': { await reset(); sheet.setAnswer({ hint: true }); sheet.set('peek'); const { P, T } = homePose(); return director.flyArc(P, T); }
      case 'listening': sheet.set('peek'); return voice.fake('What is the avalanche danger', false);
      case 'answer': await reset(); return run([{ name: 'fly_to', arguments: { place: 'Hörnli hut' } }], 'Fly to the Hörnli hut');
      case 'bulletin': await reset(); return run([{ name: 'get_avalanche_forecast', arguments: { place: 'my_position' } }], 'What is the avalanche danger here?');
      case 'routes': await reset(); return run([{ name: 'trace_route', arguments: { to: 'Hörnli hut' } }], 'Trace a route to the Hörnli hut');
      case 'emergency': return run([{ name: 'create_emergency_report', arguments: { incident_type: 'fall', casualties: 1, group_size: 2, injury: 'leg', conscious: true } }], 'Emergency. My friend fell, his leg is broken, he is conscious. There are two of us.');
      case 'first-person': await reset(); sheet.set('peek'); return run([{ name: 'set_view', arguments: { mode: 'first_person' } }], 'Show me the view from where I stand');
      case 'camera': return hazcam.open();
      case 'camera-result': hazcam.open(); return run([{ name: 'assess_hazards', arguments: { hazard: 'crevasse', level: 'avoid', action: 'go_around', reroute_to: 'Hörnli hut' } }]);
      default: return { ok: false, error: `unknown screen: ${name}` };
    }
  }

  // Tap on the terrain -> "picked"
  const ray = new THREE.Raycaster();
  let down = null;
  canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
  canvas.addEventListener('pointerup', (e) => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6 || performance.now() - down.t > 400) return;
    ray.setFromCamera(new THREE.Vector2((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1), camera);
    const hit = ray.intersectObject(mesh, false)[0];
    if (!hit) return;
    const [lat, lon] = geo.sceneToLatLon(hit.point.x, hit.point.z);
    post({ type: 'picked', lat: +lat.toFixed(6), lon: +lon.toFixed(6), elevation_m: Math.round(geo.heightAt(hit.point.x, hit.point.z)) });
  });

  // ---- frame loop ----
  const clock = new THREE.Clock();
  let hudAt = 0;
  let hudDue = true;
  let frames = 0; // frames actually drawn (render on demand)
  renderer.setAnimationLoop((now) => {
    const dt = Math.min(clock.getDelta(), 0.1);
    const moved = director.update(dt);
    const fading = layers.tick(dt);
    const drawing = markers.tick(dt);
    if (moved) hudDue = true;
    if (!(moved || fading || drawing || dirty)) return;
    dirty = false;
    if (markers.me) markers.me.scale.setScalar(Math.max(4, camera.position.distanceTo(markers.me.position) * 0.012));
    sky.position.copy(camera.position);
    if (hudDue && now - hudAt > 90) {
      hudAt = now;
      hudDue = false;
      hud.tick();
      markers.declutter(camera, director.size.w, director.size.h);
    } else if (hudDue) dirty = true; // come back for the HUD once the throttle allows
    frames++;
    renderer.render(scene, camera);
  });

  $('loading').style.opacity = 0;
  setTimeout(() => $('loading').remove(), 500);
  post({ type: 'ready' });
  if (params.has('screen')) showScreen(params.get('screen'));
}

// fly_to(place: "Hörnli hut") as a small syntax-coloured chip: shows what the on-device model asked for.
function callText(cmd) {
  if (!cmd?.name) return '';
  let args = cmd.arguments ?? {};
  if (typeof args === 'string') { try { args = JSON.parse(args || '{}'); } catch { args = {}; } }
  const parts = Object.entries(args).map(([k, v]) => `${esc(k)}: ${typeof v === 'string' ? `<span class="s">"${esc(v)}"</span>` : `<span class="n">${esc(v)}</span>`}`);
  return `<span class="fn">${esc(cmd.name)}</span>(${parts.join(', ')})`;
}

main().catch((e) => {
  console.error(e);
  $('loading').innerHTML = `<div><b>SUMMIT</b>Could not load the terrain.<br><small>${esc(e.message)}</small></div>`;
});
