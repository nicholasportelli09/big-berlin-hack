// Summit app page: the 3D terrain is the screen, the UI floats on it. Driven by window.summit.apply(cmd)
// (CONTRACT section 2). Runs alone in the iOS web view, in a desktop browser, or inside simulator.html.
import './ui/app.css';
import './ui/intro.js'; // the opening animation; it covers the page while the map loads
import * as THREE from 'three';
import { loadTerrain } from './geo.js';
import { buildTerrainMesh, Layers } from './terrain.js';
import { CameraDirector } from './camera.js';
import { Detail, ktxLoader } from './detail.js';
import { Horizon } from './horizon.js';
import { loadGround } from './ground.js';
import { Buildings } from './buildings.js';
import { Scatter } from './scatter.js';
import { Trees } from './trees.js';
import { SearchView } from './search.js';
import { MapFx, SLOPE_CLASSES } from './fx.js';
import { Markers } from './markers.js';
import { Summit } from './summit.js';
import { icon } from './ui/icons.js';
import { fill, html, raw } from './ui/dom.js';
import { makeHud } from './ui/hud.js';
import { makeSheet } from './ui/sheet.js';
import { makeVoice } from './ui/voice.js';
import { makeEmergency } from './ui/emergency.js';
import { makeHazcam } from './ui/hazcam.js';
import { matchPhrase } from './phrases.js';
import { LOW, P, loadCompressed, scatterPhoto, releaseLayers, memReport } from './lowmem.js';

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
// ?chrome=0: the SwiftUI app draws every control itself. The page is then only the map, and tells the app what
// its native buttons, cards and screens need to show (CONTRACT section 2, "map-only mode").
const bare = params.get('chrome') === '0';
if (bare) document.body.classList.add('bare');
const tell = (what, data) => { if (bare) post({ type: 'ui', what, data: JSON.parse(JSON.stringify(data ?? null)) }); };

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
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: P.antialias, powerPreference: 'high-performance', preserveDrawingBuffer: params.has('shot') });
  // A lost GL context cannot be rebuilt here: the low-memory profile dropped the texture copies three.js would upload
  // again, so reload the page instead of showing an empty map (review F11; the app reads the page's state on 'ready').
  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    // At most three reloads per session (review F14): a context that keeps getting lost is not fixed by reloading.
    let n = 0;
    try { n = Number(sessionStorage.getItem('summitGlReloads') || 0); sessionStorage.setItem('summitGlReloads', String(n + 1)); } catch { /* no storage */ }
    if (n < 3) setTimeout(() => location.reload(), 300);
  });
  // Full sharpness when still, fewer pixels while the map moves (the phone's own 3x is never needed).
  // A still picture is drawn once, so it gets every pixel the screen has. Looking around is always in motion
  // (the phone is never quite still) and close to the ground, so it keeps more than the map does.
  // In the iOS app the low-memory profile (src/lowmem.js) stops at 2x: less than half the pixels of 3x and of its
  // multisample buffers, for a picture that is only a little softer on the phone's screen.
  const PR_STILL = Math.min(window.devicePixelRatio, P.prStill);
  const PR_MOVING = Math.min(window.devicePixelRatio, P.prMoving);
  const PR_LOOKING = Math.min(window.devicePixelRatio, P.prLooking);
  let pr = PR_STILL;
  renderer.setPixelRatio(pr);
  renderer.setClearColor(0xccdef0);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(50, 1, 20, 140000); // far enough for the horizon ring's corners
  let dirty = true;
  let wake = () => {}; // restarts the frame loop when it has gone to sleep (set below)
  const invalidate = () => { dirty = true; wake(); };

  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(80000, 24, 12),
    new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false,
      vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: 'varying vec3 vP; void main(){ float h = clamp(normalize(vP).y * 2.5, 0.0, 1.0); gl_FragColor = vec4(mix(vec3(0.80,0.87,0.94), vec3(0.30,0.52,0.82), pow(h, 0.7)), 1.0); }',
    }),
  );
  sky.renderOrder = -2; // first: it writes no depth, so ranges further away than its shell still draw over it
  scene.add(sky);
  const mesh = buildTerrainMesh(geo, 3); // 30 m mesh; the 10 m relief texture carries the detail
  scene.add(mesh);
  const layers = new Layers(mesh, geo, bulletin);
  // Low-memory profile: the photo and the big layers compressed for the GPU (data/*.ktx2), else the JPEG/PNG as before.
  if (P.ktx2Copies) layers.loadCompressed = (url) => loadCompressed(ktxLoader(renderer), url);
  await layers.init();
  // Close up, 1 km tiles of 2 m heights and 0.5 m photos replace the 10 m map around the view (data/detail/).
  const detail = new Detail({ geo, renderer, scene, base: mesh, invalidate });
  if (params.get('detail') !== '0' && (await detail.init())) geo.fine = (x, z) => detail.heightAt(x, z);

  // Beyond the map's edge: 100 x 100 km of coarse terrain for the skyline (data/horizon/). It arrives after the
  // first frame; the fog reaches a little further so the far ranges are still there.
  const horizon = new Horizon({ geo, renderer, scene, base: mesh, invalidate });
  if (params.get('horizon') !== '0') {
    mesh.material.uniforms.uFogFar.value = 60000;
    horizon.init();
  }

  // Zermatt, the hamlets and the huts: swisstopo's 3D buildings with photographed roofs (data/houses/), or the
  // OpenStreetMap outlines as simple houses (data/buildings.json, also with ?houses=osm). After the first frame.
  const buildings = new Buildings({ geo, renderer, scene, base: mesh, invalidate });
  const scatter = new Scatter({ geo, scene, base: mesh, invalidate }); // grass and stones around the user, from the ground
  if (LOW) scatterPhoto(invalidate); // low-memory profile: the scatter's small colour photo (the KTX2 one cannot be read back)
  if (params.get('buildings') !== '0') buildings.init({ baked: params.get('houses') !== 'osm' });
  // Every tree the lidar saw (data/trees/), at its real place and size. Arrives after the first frame.
  const trees = new Trees({ geo, scene, base: mesh, invalidate });
  if (params.get('trees') !== '0') trees.init();

  const director = new CameraDirector(camera, canvas, geo);
  director.wake = () => wake();
  const markers = new Markers(scene, geo);
  markers.arrows = params.get('arrows') !== '0'; // the band with arrowheads on the line being followed, from the ground
  markers.guide.setStyle(+params.get('arrowstyle') || 1); // which arrows, while the look is being chosen
  detail.onChange = () => { markers.reseat(); scatter.stale = true; trees.reseat(); }; // route lines, grass and stones sit on the fine ground
  markers.addPlaces(places);
  layers.sweepFrom = () => summit.focus || director.probe() || summit.meScene(); // a framed scan area (Summit.scanArea) first
  const applyMotion = () => {
    director.reduced = markers.reduced = layers.reduced = reduced();
    if (layers.fx) layers.fx.reduced = reduced();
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
    onLayers: () => { hud.legend(); sheet.refresh(); tell('layers', layerState()); invalidate(); },
    onRoute: (r) => {
      if (bare) return tell('route', r);
      $('nav').setAttribute('aria-pressed', String(!!r));
      sheet.setRoute(r);
      // Traced lines show as numbered buttons on the map (the map stays in view); a stored route opens its notes.
      if (r?.kind === 'traced') { if (sheet.state !== 'peek' && !sheet.editing) sheet.set('peek'); }
      else if (r && document.body.dataset.mode === 'map') sheet.open('routes', 'half');
    },
    onBulletin: (h) => { if (bare) return tell('bulletin', { here: h, bulletin: summit.bulletinInfo() }); sheet.setHere(h); sheet.open('bulletin', 'half'); },
    onEmergency: (v) => (bare ? tell('emergency', v) : emergency.open(v)),
    onHazard: (h) => (bare ? tell('hazard', h) : hazcam.result(h)),
    onCamera: () => (bare ? tell('camera', null) : hazcam.open()),
    // ui_action: what a finger could do, said aloud. Map actions run here in every mode; the screens the SwiftUI
    // app draws itself (panels, emergency, camera) are passed on to it in map-only mode.
    onAction: (action, option) => uiAction(action, option),
    onResult: (cmd, res) => {
      const said = pendingSaid;
      pendingSaid = '';
      voice.idle();
      if (bare) return invalidate(); // the app shows and speaks the result itself
      const quietTool = ['select_route', 'clear_route', 'clear_hazards', 'mark_hazard', 'ui_action'].includes(cmd?.name);
      if (res.ok && !res.say && !res.show && quietTool) return invalidate();
      const text = res.ok ? res.show || res.say || 'Done.' : `That did not work (${res.error}).`;
      sheet.setAnswer({ said, text, speaking: res.ok && !!res.say });
      // Plain commands fold the sheet away so the map shows; bulletin and routes open their pane themselves.
      if (!['get_avalanche_forecast', 'trace_route', 'show_route', 'select_route', 'set_layer', 'ui_action'].includes(cmd?.name) && sheet.state !== 'peek') sheet.set('peek');
      if (res.ok && res.say) {
        speak(res.say);
        clearTimeout(speakTimer);
        speakTimer = setTimeout(() => sheet.quiet(), Math.min(12000, 900 + res.say.length * 55));
      }
      invalidate();
    },
  };

  const layerState = () => ({ satellite: layers.isOn('satellite'), topo: layers.isOn('topo'), slope: layers.isOn('slope'), routes: layers.isOn('routes'), avalanche: layers.isOn('avalanche'), contours: layers.target.contours > 0.5 });
  const summit = new Summit({ geo, layers, director, markers, places, routes, bulletin, ui });
  // The route search, replayed on the map while it is worked out (src/search.js).
  if (params.get('search') !== '0') {
    summit.search = new SearchView({ uniforms: mesh.material.uniforms, invalidate, top: () => (bare ? director.cover.top + 10 : 142) });
    summit.reduced = reduced;
  }
  // Each overlay's own reveal when it is asked for, and a ripple where the map is tapped (src/fx.js).
  if (params.get('fx') !== '0') {
    layers.fx = new MapFx({ uniforms: mesh.material.uniforms, geo, invalidate, top: () => (bare ? director.cover.top + 10 : 142), bulletin: () => summit.bulletinInfo() });
    layers.fx.reduced = reduced();
  }

  // Runs tool calls in order and reports each to the app; `said` is the transcript they answer.
  const apply = async (cmd) => {
    const res = await summit.apply(cmd);
    post({ type: 'result', ok: res.ok, say: res.say, show: res.show, error: res.error });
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
    on: { apply, invalidate, cover: (top, bottom) => { if (bare) return; director.setCover(top, bottom); invalidate(); } },
  });
  const goHome = () => {
    const s = summit.meScene();
    const y = geo.heightAt(s.x, s.z);
    return director.flyToPoint(new THREE.Vector3(s.x, y, s.z), 2600, { pitch: 34 });
  };
  const hud = makeHud({
    summit, director, layers, camera, markers,
    on: {
      invalidate,
      view: bare ? (v) => post({ type: 'view', ...v }) : null,
      mode: () => (director.looking ? 'look_around' : director.fp ? 'first_person' : 'map'),
      bulletin: () => { sheet.setHere({ place: 'Where you are', ...summit.pointInfo(summit.meScene().x, summit.meScene().z) }); sheet.open('bulletin', sheet.state === 'full' ? 'full' : 'half'); },
      sos: () => { post({ type: 'sos' }); run([{ name: 'create_emergency_report', arguments: { incident_type: 'other' } }]); },
      // Navigation: the route panel with "Where to?", or the lines already traced.
      nav: () => (sheet.state !== 'peek' && sheet.tab === 'routes' ? sheet.set('peek') : sheet.open('routes', 'half')),
      look: () => lookAround(!director.looking),
    },
  });
  director.onMode = (mode) => {
    if (mode !== 'map') summit.clearFocus(); // back on the ground: the whole map again
    document.body.dataset.view = mode;
    $('look').setAttribute('aria-pressed', String(mode === 'look'));
    hud.tick(); // tells the app the new mode
    invalidate();
  };
  // Look around: stand at my position; the view turns with the phone (ui.orient), like looking through it.
  const lookAround = (on) => {
    if (!on) return director.looking ? goHome() : Promise.resolve(true);
    if (director.looking) return Promise.resolve(true);
    if (!bare) {
      sheet.setAnswer({ text: 'Looking around from where you stand. Turn and tilt the phone. Possible view only: check the real terrain yourself.' });
      if (sheet.state !== 'peek') sheet.set('peek');
    }
    const at = summit.stand(); // on the line being followed, facing along it, when the position is close to it
    return director.lookAround(at, at.heading);
  };
  const RESCUE = { 144: 'rescue in Valais', 1414: 'Rega air rescue', 112: 'the emergency number' };
  async function uiAction(action, option) {
    const ok = (show, say) => ({ ok: true, ...(say ? { say } : { show }) });
    const standing = 'You are standing at your position. Say “back to the map” first.';
    // In map-only mode the app owns these screens: it gets the action and does it.
    if (action === 'route_started') { if (bare) tell('action', { action: 'start_route', option: null }); else sheet.set('peek'); return { ok: true }; }
    const appOwns = ['open_layers', 'open_routes', 'expand_panel', 'close', 'call_rescue', 'read_report', 'text_report', 'open_camera', 'take_photo', 'retake_photo', 'stop_speaking'];
    if (bare && appOwns.includes(action)) {
      if (action === 'close') { hud.pin(null); if (director.looking || director.fp) goHome(); }
      tell('action', { action, option: option ?? null });
      return { ok: true };
    }
    switch (action) {
      case 'north_up': director.northUp(); return ok('North is up.');
      case 'look_around': lookAround(true); return ok(null, 'Looking around from where you stand. Turn the phone.');
      case 'map_view': goHome(); return ok('Back to the map.');
      case 'turn_left': director.nudge(-45, 0); return ok('Turned left.');
      case 'turn_right': director.nudge(45, 0); return ok('Turned right.');
      case 'tilt_up': director.nudge(0, 15); return ok('Looking up.');
      case 'tilt_down': director.nudge(0, -15); return ok('Looking down.');
      case 'move_left': return director.slide(-1, 0) ? ok('Moved left.') : ok(standing);
      case 'move_right': return director.slide(1, 0) ? ok('Moved right.') : ok(standing);
      case 'move_forward': return director.slide(0, 1) ? ok('Moved forward.') : ok(standing);
      case 'move_back': return director.slide(0, -1) ? ok('Moved back.') : ok(standing);
      case 'contours_on': case 'contours_off':
        layers.target.contours = action === 'contours_on' ? 1 : 0;
        ui.onLayers();
        return ok(action === 'contours_on' ? 'Contour lines on.' : 'Contour lines off.');
      case 'open_layers': sheet.open('layers', 'half'); return ok('Layers.');
      case 'open_routes': sheet.open('routes', 'half'); return ok(summit.traced ? 'Routes.' : 'Where to? Pick a place or say it.');
      case 'expand_panel': sheet.set(sheet.state === 'peek' ? 'half' : 'full'); return { ok: true };
      case 'close':
        // Whatever is on top goes away: a screen, then the panel, then the tapped point, then standing views.
        if (emergency.isOpen) emergency.close();
        else if (hazcam.isOpen) hazcam.close();
        else if (sheet.state !== 'peek') sheet.set('peek');
        else if (hud.pinned()) hud.pin(null);
        else if (director.looking || director.fp) goHome();
        return { ok: true };
      case 'call_rescue': {
        const n = RESCUE[option] ? option : 144;
        emergency.call(n);
        return ok(null, `Calling ${String(n).split('').join(' ')}, ${RESCUE[n]}. Confirm on the screen.`);
      }
      case 'read_report': return emergency.read() ? { ok: true } : ok('There is no emergency report open. Say what happened first.');
      case 'text_report': return emergency.sms() ? ok('Text message draft ready.') : ok('There is no emergency report open. Say what happened first.');
      case 'open_camera': hazcam.open(); return { ok: true };
      case 'take_photo':
        if (!hazcam.isOpen) hazcam.open();
        if (hazcam.canShoot) hazcam.shoot();
        return { ok: true };
      case 'retake_photo': hazcam.open(); return { ok: true };
      case 'stop_speaking': window.speechSynthesis?.cancel(); clearTimeout(speakTimer); sheet.quiet(); post({ type: 'speak', text: '' }); return { ok: true };
      default: return { ok: false, error: `unknown action: ${action}` };
    }
  }

  const voice = makeVoice({ native, post, run, reduced });
  const emergency = makeEmergency({ post, speak, on: { closed: invalidate } });
  const hazcam = makeHazcam({ native, post, run, reduced, on: { closed: invalidate } });

  fill($('dock-layers'), raw(icon.layers));
  fill($('dock-camera'), raw(icon.camera));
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
    _detail: detail, _horizon: horizon, _buildings: buildings, _director: director, _scatter: scatter, _trees: trees, _gl: renderer, _core: summit, // for tests: which detail tiles are in, what a frame costs, the line being followed
    // What the map holds in memory, in MB (textures, geometry, drawing buffer): src/lowmem.js.
    _mem: () => memReport({ renderer, scene, extra: { detail: { ...detail.stats }, scatter: { ...scatter.count }, trees: { count: trees.count, drawn: trees.drawn }, frames, view: document.body.dataset.view || 'map' } }),
    apply,
    applyAll: (cmds) => run(cmds),
    // A transcript that is one of the fixed spoken commands (ui/phrases.js) runs at once and returns its call
    // and result; anything else returns null and belongs to the router and the specialists.
    say: async (text) => { const cmd = matchPhrase(text); return cmd ? { call: cmd, result: (await run([cmd], text))[0] } : null; },
    match: (text) => matchPhrase(text),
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
      // Map-only mode (the SwiftUI app): what the native controls cover, and the map buttons they draw themselves.
      cover: (top, bottom) => { director.setCover(top, bottom); invalidate(); },
      northUp: () => director.northUp(),
      home: () => goHome(),
      zoom: (factor) => director.zoom(factor),
      pin: (on) => { if (!on) hud.pin(null); invalidate(); },
      // Look-around mode: on/off, and the phone's orientation in degrees ({ heading, pitch, roll }).
      look: (on) => lookAround(on !== false),
      // The app covers the map with a full-screen screen (true) or shows it again (false). See "out of sight" below.
      away: (on) => { appAway = !!on; setAway(document.hidden || appAway); },
      orient: (o) => director.orient(o),
    },
    get state() {
      const { p, t } = director.pose();
      return { camera: p.toArray(), target: t.toArray(), me: summit.me, hazards: summit.hazards.length, view: document.body.dataset.view || 'map', orientation: director.lastOrient, sheet: sheet.state, voice: document.body.dataset.voice, mode: document.body.dataset.mode, frames };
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
      case 'look-around': await reset(); return lookAround(true);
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
    hud.pin({ x: hit.point.x, z: hit.point.z });
    invalidate();
    const [lat, lon] = geo.sceneToLatLon(hit.point.x, hit.point.z);
    const pi = summit.pointInfo(hit.point.x, hit.point.z);
    // The ripple says what is under the finger: the bulletin's colour inside its zone, else the slope class, else white.
    const cls = SLOPE_CLASSES.find((k) => pi.slope >= k.lo && pi.slope < k.hi);
    const lvl = summit.bulletinInfo()?.level;
    const tint = layers.isOn('avalanche') && pi.steepInZone && lvl ? lvl.color : layers.isOn('slope') && cls ? cls.color : '#ffffff';
    layers.fx?.tap(hit.point.x, hit.point.z, parseInt(tint.slice(1), 16), hit.distance);
    post({ type: 'picked', lat: +lat.toFixed(6), lon: +lon.toFixed(6), elevation_m: Math.round(pi.elev), slope_deg: Math.round(pi.slope), aspect: pi.aspect, lv95: [Math.round(pi.e), Math.round(pi.n)], near: pi.near, in_bulletin_zone: pi.steepInZone });
  });

  // ---- out of sight ----
  // The app's camera and emergency screens are full-screen covers that do not hide the page, so the app says so:
  // summit.ui.away(true | false). While away (or hidden) the map does not draw and loads no close-up tiles; the
  // low-memory profile also lets go of its drawing buffer and close-up tiles, so the photo model has the room. Both
  // come back when the map shows again.
  let away = document.hidden;
  let appAway = false;
  function setAway(on) {
    if (on === away) return;
    away = on;
    if (LOW && on) { renderer.setSize(1, 1, false); detail.update(director.detailFocus(), false); }
    if (LOW && !on) resize();
    if (!on) invalidate();
  }
  summit.hidden = () => away; // no route search replay while nothing can see it

  // ---- frame loop ----
  const clock = new THREE.Clock();
  let hudAt = 0;
  let hudDue = true;
  let frames = 0; // frames actually drawn (render on demand)
  let lastDraw = 0;
  let idle = 0;
  let asleep = false;
  const hidden = () => away || document.body.dataset.mode !== 'map'; // emergency and camera screens cover the map
  const tick = (now) => {
    // Flights and fades run at 30 frames a second; only a finger on the map (or looking around) gets every frame.
    // (Low-memory profile: looking around also draws 30 a second, P.lookFps, so the models keep the GPU.)
    if (!director.touching && (!director.lookLive || P.lookFps <= 30) && now - lastDraw < 30) return;
    const dt = Math.min(clock.getDelta(), 0.1);
    const moved = director.update(dt);
    if (detail.ready && !away && detail.update(director.detailFocus(), director.detailOn(), director.looking || director.fp)) dirty = true;
    layers.standing = director.looking || director.fp;
    // Photographed ground for the last metres: fetched the first time the view comes down to it.
    if (params.get('ground') !== '0' && (layers.standing || director.detailOn())) loadGround(renderer, mesh.material.uniforms, invalidate);
    const fading = layers.tick(dt);
    releaseLayers(layers); // low-memory profile: a layer's texture goes once it has faded out
    markers.setStanding(layers.standing);
    if (scatter.update(dt, layers.standing && params.get('scatter') !== '0', layers.standing ? director.detailFocus() : null)) dirty = true;
    const drawing = markers.tick(dt); // also true while the arrowheads on the line being followed are moving
    if (moved) hudDue = true;
    const prMove = director.lookLive ? PR_LOOKING : PR_MOVING;
    if (moved && pr !== prMove) renderer.setPixelRatio((pr = prMove));
    if (!moved && !director.touching && pr !== PR_STILL) { renderer.setPixelRatio((pr = PR_STILL)); dirty = true; }
    if (!(moved || fading || drawing || dirty) || hidden()) {
      // Nothing to draw: after a moment the loop stops completely, so a still map costs no CPU at all.
      if (++idle > 20 && !director.touching) { asleep = true; renderer.setAnimationLoop(null); }
      return;
    }
    idle = 0;
    dirty = false;
    lastDraw = now;
    if (markers.me) markers.me.visible = !director.lookLive; // standing on it
    if (markers.me) markers.me.scale.setScalar(Math.max(4, camera.position.distanceTo(markers.me.position) * 0.012));
    sky.position.copy(camera.position);
    if (hudDue && now - hudAt > 90) {
      hudAt = now;
      hudDue = false;
      hud.tick();
      markers.declutter(camera, director.size.w, director.size.h, director.lookLive || director.fp ? (p) => director.blocked(camera.position, p) : null);
    } else if (hudDue) dirty = true; // come back for the HUD once the throttle allows
    frames++;
    trees.update(camera);
    renderer.render(scene, camera);
  };
  wake = () => {
    idle = 0;
    if (!asleep) return;
    asleep = false;
    clock.getDelta();
    renderer.setAnimationLoop(tick);
  };
  renderer.setAnimationLoop(tick);
  document.addEventListener('visibilitychange', () => setAway(document.hidden || appAway));

  $('loading').style.opacity = 0;
  setTimeout(() => $('loading').remove(), 500);
  post({ type: 'ready', ...(bare && { bulletin: summit.bulletinInfo(), layers: layerState(), me: summit.me, places: places.map((p) => p.name), routes: routes.features.map((f) => f.properties.name) }) });
  if (params.has('screen')) showScreen(params.get('screen'));
}

main().catch((e) => {
  console.error(e);
  fill($('loading'), html`<div><b>SUMMIT</b>Could not load the terrain.<br><small>${e.message}</small></div>`);
});
