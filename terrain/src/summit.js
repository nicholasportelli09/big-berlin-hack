// window.summit.apply(cmd): runs one tool call on the map. CONTRACT section 2.
// Result = { ok: true, say?: string } | { ok: false, error: string }.
// Spoken text is short. Nothing here says "safe", "safely" or "safety" (BRIEF honesty rules).
import * as THREE from 'three';
import { ASPECTS, ASPECT_WORDS, aspectName, wgs84ToLv95 } from './geo.js';
import { LEVELS, coreZones } from './avalanche.js';
import { planVia, Planner, corridor, overlap } from './planner.js';

const DIST_BY_KIND = { peak: 2600, hut: 1500, village: 3800, lift: 1800, pass: 1700, lake: 1500 };
export const ROUTE_COLORS = ['#ffffff', '#4cc9ff', '#c86bff'];
// Stored routes: one colour each, so two of them are never mistaken for each other. No green (it would read
// as "safe"), and nothing from the danger scale.
export const KNOWN_COLORS = ['#ffffff', '#4cc9ff', '#c86bff', '#3d7bff']; // brand/README.md: none clashes with danger colours or the orange accent
const PROBLEMS = { wind_slab: 'wind slab', persistent_weak_layers: 'weak layers', new_snow: 'new snow', wet_snow: 'wet snow', gliding_snow: 'gliding snow', no_distinct_avalanche_problem: 'no distinct problem' };
export const HAZARD_WORDS = {
  crevasse: 'crevasse', cornice: 'cornice', icefall_serac: 'icefall or serac', avalanche: 'avalanche signs', rockfall: 'rockfall',
  wet_snow_glide: 'wet snow or glide cracks', loose_moraine: 'loose moraine', glacier_stream: 'glacier stream', whiteout_fog: 'whiteout or fog',
  slip_hard_snow_ice: 'hard snow or ice', other: 'hazard',
};
const ACTION_WORDS = { continue_with_care: 'Continue with care', go_around: 'Go around it', turn_back: 'Turn back', wait: 'Wait' };
const INCIDENT_WORDS = { fall: 'Fall', avalanche: 'Avalanche', injury: 'Injury', illness: 'Illness', lost: 'Lost', stuck: 'Stuck', weather: 'Weather', other: 'Emergency' };
const INJURY_WORDS = { head: 'head', back_or_neck: 'back or neck', arm: 'arm', leg: 'leg', chest: 'chest', bleeding: 'bleeding', hypothermia: 'hypothermia', buried: 'buried', altitude_sickness: 'altitude sickness', other: 'other' };
export const CAMERA_NOTE = 'The camera can miss things. Check it yourself.';
const TRACE_NOTE = 'From steepness only. Check it yourself.';

const round10 = (m) => Math.round(m / 10) * 10;
const fmtM = (m) => `${round10(m).toLocaleString('en-US')} metres`;
export const thin = (n) => Math.round(n).toLocaleString('en-US').replace(/,/g, ' '); // 2 618 468

export function formatZurich(iso, long = false) {
  try {
    return new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Europe/Zurich', weekday: long ? 'long' : 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
    }).format(new Date(iso)).replace(',', '');
  } catch {
    return iso;
  }
}
const spokenTime = (iso) => {
  try {
    return new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Zurich', weekday: 'long', hour: '2-digit', minute: '2-digit' }).format(new Date(iso));
  } catch {
    return iso;
  }
};

// ['N','NE','E','W','NW'] -> 'west to north to east'
export function aspectArc(aspects) {
  const has = ASPECTS.map((a) => aspects.includes(a));
  const n = has.filter(Boolean).length;
  if (n === 0) return '';
  if (n === 8) return 'all aspects';
  const starts = ASPECTS.map((_, i) => i).filter((i) => has[i] && !has[(i + 7) % 8]);
  if (starts.length !== 1) return aspects.map((a) => ASPECT_WORDS[a]).join(', ');
  const s = starts[0];
  const names = Array.from({ length: n }, (_, k) => ASPECT_WORDS[ASPECTS[(s + k) % 8]]);
  if (n === 1) return names[0];
  if (n === 2) return `${names[0]} and ${names[1]}`;
  return `${names[0]} to ${names[Math.floor((n - 1) / 2)]} to ${names[n - 1]}`;
}

const AVOID_RADIUS = 400; // m kept clear around a place the user wants to stay away from
const SNAP = 60; // m: a position this close to the line being followed stands on it in the ground views

export class Summit {
  constructor({ geo, layers, director, markers, places, routes, bulletin, ui }) {
    Object.assign(this, { geo, layers, director, markers, places, routes, bulletin, ui });
    // Default position until the app sends GPS (Schwarzsee, start of the Hörnli hut trail).
    // The place itself is the middle of the lake, so the default stands on its shore, on the hut's side.
    const sw = places.find((p) => p.name === 'Schwarzsee');
    const hut = places.find((p) => p.name === 'Hörnli hut');
    const c = geo.latLonToScene(sw.lat, sw.lon);
    const h = geo.latLonToScene(hut.lat, hut.lon);
    const len = Math.hypot(h.x - c.x, h.z - c.z);
    const water = geo.heightAt(c.x, c.z);
    let d = 0;
    while (d < 300 && geo.heightAt(c.x + ((h.x - c.x) / len) * d, c.z + ((h.z - c.z) / len) * d) < water + 2) d += 5;
    const [lat, lon] = geo.sceneToLatLon(c.x + ((h.x - c.x) / len) * (d + 10), c.z + ((h.z - c.z) / len) * (d + 10));
    this.me = { lat, lon, heading: 245, accuracy_m: null, source: 'default' };
    this.hazards = [];
    this.planner = null;
    this.setPosition(this.me);
  }

  // ---- extensions the app may call (not tool calls) ----

  // Swift sends GPS + compass: summit.setPosition({ lat, lon, heading?, accuracy_m? })
  setPosition(p) {
    this.me = { ...this.me, ...p, source: p.source || 'gps' };
    const s = this.geo.latLonToScene(this.me.lat, this.me.lon);
    this.markers.setMe({ ...s, heading: this.me.heading });
    this.ui?.invalidate?.();
    return { ok: true };
  }

  meScene() {
    return this.geo.latLonToScene(this.me.lat, this.me.lon);
  }

  // The area around the user that is drawn in full (2 m tiles, src/detail.js), seen from above and behind along the
  // way they were facing, close enough that nothing outside it is on screen. Outside it the map fades into
  // haze (uFocus), so the reveal plays on ground that is all there. Cleared by clearFocus().
  async scanArea() {
    const d = this.director;
    const me = this.meScene();
    const heading = d.bearing();
    // A 2 km square centred on the user: always inside the 3 x 3 tiles loaded around the tile they stand on.
    const [e, n] = this.geo.sceneToLv95(me.x, me.z);
    const e0 = Math.max(this.geo.e0, e - 1000);
    const n0 = Math.max(this.geo.n0, n - 1000);
    const e1 = Math.min(this.geo.e1, e + 1000);
    const n1 = Math.min(this.geo.n1, n + 1000);
    const a = this.geo.lv95ToScene(e0, n1);
    const b = this.geo.lv95ToScene(e1, n0);
    let lo = Infinity;
    let hi = -Infinity;
    for (let x = a.x; x <= b.x; x += 100) for (let z = a.z; z <= b.z; z += 100) { const y = this.geo.heightAt(x, z); lo = Math.min(lo, y); hi = Math.max(hi, y); }
    const box = new THREE.Box3(new THREE.Vector3(a.x, lo, a.z), new THREE.Vector3(b.x, hi, b.z));
    this.focus = { x: (a.x + b.x) / 2, z: (a.z + b.z) / 2, box: [a.x, a.z, b.x, b.z] };
    const u = this.layers.u;
    u.uFocus.value.set(a.x, a.z, b.x, b.z);
    d.hold = true;
    this.fadeFocus(1);
    // As far back as the camera can go while every corner of the screen (and the middle of its top edge) still
    // lands inside the square: nothing outside it is in view. Each ray is marched over the real ground; 40 m margin.
    const T = new THREE.Vector3(this.focus.x, (lo + hi) / 2, this.focus.z);
    const pitch = 42; // low enough to see the relief in 3D
    const az = -heading; // stand behind, looking the way the user faced
    const cam = d.camera.clone();
    const m = 40;
    const hit = (P, v) => {
      for (let t = 10; t < 30000; t += Math.max(10, t * 0.01)) {
        const x = P.x + v.x * t;
        const z = P.z + v.z * t;
        if (P.y + v.y * t <= this.geo.heightAt(x, z)) return { x, z };
      }
      return null;
    };
    const inside = (P) => {
      cam.position.copy(P);
      cam.lookAt(T);
      cam.updateMatrixWorld();
      for (const [nx, ny] of [[-1, -1], [1, -1], [-1, 1], [1, 1], [0, 1]]) {
        const v = new THREE.Vector3(nx, ny, 0.5).unproject(cam).sub(P).normalize();
        const h = hit(P, v);
        if (!h || h.x < a.x + m || h.x > b.x - m || h.z < a.z + m || h.z > b.z - m) return false;
      }
      return true;
    };
    let D = 8000;
    while (D > 250 && !inside(d.poseFor(T, D, pitch, az))) D *= 0.95;
    await d.flyArc(d.poseFor(T, D, pitch, az), T);
    this.focus.dist = D;
  }

  clearFocus() {
    if (!this.focus) return;
    this.focus = null;
    this.director.hold = false;
    this.fadeFocus(0);
  }

  fadeFocus(to) {
    const u = this.layers.u.uFocusOp;
    const from = u.value;
    const t0 = performance.now();
    const secs = this.reduced?.() ? 0.001 : 0.7;
    cancelAnimationFrame(this.focusRaf);
    const step = () => {
      const t = Math.min(1, (performance.now() - t0) / (secs * 1000));
      u.value = from + (to - from) * (t * t * (3 - 2 * t));
      this.ui?.invalidate?.();
      if (t < 1) this.focusRaf = requestAnimationFrame(step);
    };
    this.focusRaf = requestAnimationFrame(step);
  }

  resolvePlace(name) {
    if (name === 'my_position' || name == null) {
      const s = this.meScene();
      return { name: 'your position', kind: 'me', x: s.x, z: s.z, elevation_m: this.geo.heightAt(s.x, s.z), lat: this.me.lat, lon: this.me.lon };
    }
    const key = String(name).toLowerCase();
    const p = this.places.find((q) => q.name.toLowerCase() === key || (q.aliases || []).some((a) => a.toLowerCase() === key));
    if (!p) return null;
    const s = this.geo.latLonToScene(p.lat, p.lon);
    return { ...p, x: s.x, z: s.z };
  }

  nearestPlace(x, z) {
    let best = null;
    for (const p of this.places) {
      const s = this.geo.latLonToScene(p.lat, p.lon);
      const d = Math.hypot(s.x - x, s.z - z);
      if (!best || d < best.d) best = { p, d };
    }
    return best;
  }

  // What the crosshair / a point sits on: elevation, slope, aspect, and whether the bulletin names it.
  pointInfo(x, z) {
    const elev = this.geo.heightAt(x, z);
    const { slope, aspect } = this.geo.slopeAspectAt(x, z, 30);
    const asp = aspectName(aspect);
    const zone = coreZones(this.bulletin).find((zn) => zn.aspects.includes(asp) && elev >= zn.lower && elev <= zn.upper);
    const [e, n] = this.geo.sceneToLv95(x, z);
    const near = this.nearestPlace(x, z);
    return { elev, slope, aspect: asp, inZone: !!zone, steepInZone: !!zone && slope >= 30, e, n, near: near && near.d < 450 ? near.p.name : null };
  }

  // Everything the bulletin pane and the top badge show.
  bulletinInfo() {
    const b = this.bulletin;
    if (!b) return null;
    const lvl = LEVELS[b.dangerRatings?.[0]?.mainValue] || null;
    const zones = coreZones(b);
    const z = zones[0];
    const end = b.validTime?.endTime;
    return {
      level: lvl, sub: b.dangerRatings?.[0]?.customData?.CH?.subdivision || null,
      region: b.regions?.[0]?.name || '', issued: b.publicationTime, validUntil: end, stale: !!end && Date.now() > Date.parse(end),
      aspects: z?.aspects || [], lower: z?.lower || 0, arc: z ? aspectArc(z.aspects) : '',
      problems: [...new Set(zones.map((q) => PROBLEMS[q.problem] || String(q.problem).replace(/_/g, ' ')))],
      comment: b.avalancheProblems?.[0]?.comment || '',
    };
  }

  // ---- the tool-call entry point ----

  async apply(cmd) {
    if (typeof cmd === 'string') cmd = JSON.parse(cmd);
    const name = cmd?.name;
    let args = cmd?.arguments ?? {};
    if (typeof args === 'string') args = args ? JSON.parse(args) : {};
    const fn = this.tools[name];
    let res;
    try {
      res = fn ? await fn.call(this, args, cmd) : { ok: false, error: `unknown tool: ${name}` };
    } catch (e) {
      console.error(e);
      res = { ok: false, error: String(e?.message || e) };
    }
    this.ui?.onResult?.(cmd, res);
    return res;
  }

  get tools() {
    return {
      // controller
      fly_to: this.flyTo,
      set_layer: this.setLayer,
      set_view: this.setView,
      show_route: this.showRoute,
      trace_route: this.traceRoute,
      // knowledge (the two the map can answer)
      get_avalanche_forecast: this.avalancheForecast,
      get_terrain_info: this.terrainInfo,
      // emergency + vision: the page shows their screens
      create_emergency_report: this.emergencyReport,
      assess_hazards: this.assessHazards,
      analyze_camera: this.openCamera,
      // page-only commands for the app, not model tools
      mark_hazard: this.markHazard,
      clear_hazards: this.clearHazards,
      clear_route: this.clearRoute,
      select_route: this.selectRoute,
      // everything else a finger can do, so it can also be said (see ui/phrases.js and main.js)
      ui_action: this.uiAction,
    };
  }

  async flyTo({ place }) {
    const p = this.resolvePlace(place);
    if (!p) return { ok: false, error: `unknown place: ${place}` };
    const y = this.geo.heightAt(p.x, p.z);
    const dist = DIST_BY_KIND[p.kind] || 1800;
    this.director.flyToPoint(new THREE.Vector3(p.x, y, p.z), dist, { pitch: p.kind === 'peak' ? 28 : 38 });
    const elev = p.elevation_m ?? y;
    return { ok: true, say: `${p.kind === 'me' ? 'Your position' : p.name}, ${fmtM(elev)}.`, acts: [`Flew to ${p.kind === 'me' ? 'you' : p.name}`] };
  }

  async setLayer({ layer, visible = true }) {
    if (!['slope', 'avalanche', 'routes', 'satellite', 'topo'].includes(layer)) return { ok: false, error: `unknown layer: ${layer}` };
    // Standing in the view from the ground (look-around, first person) an overlay's reveal can't be seen: step back
    // to above the area around you first, so it plays out there.
    const d = this.director;
    if (visible && ['slope', 'avalanche', 'routes'].includes(layer) && (d.looking || d.fp)) await this.scanArea();
    if (!visible && this.focus && !['slope', 'avalanche', 'routes'].some((k) => k !== layer && this.layers.isOn(k))) this.clearFocus();
    await this.layers.set(layer, visible);
    this.ui?.onLayers?.(this.layers);
    const acts = [`${cap(layer)} ${visible ? 'on' : 'off'}`];
    if (layer === 'avalanche') {
      const b = this.bulletinInfo();
      if (!visible) return { ok: true, say: 'Avalanche layer off.', acts };
      if (!b) return { ok: true, say: 'No avalanche bulletin is stored on this phone.', acts };
      return { ok: true, say: `SLF bulletin from ${spokenTime(b.issued)}: level ${b.level?.n ?? '?'}, ${b.level?.word ?? 'unknown'}. Marked: steep ${b.arc} slopes${b.lower ? ` above ${fmtM(b.lower)}` : ''}.${b.stale ? ' This bulletin is out of date.' : ''}`, acts };
    }
    const say = {
      slope: visible ? 'Slopes over 30 degrees are coloured.' : 'Slope layer off.',
      routes: visible ? 'Showing trails and ski-touring routes.' : 'Routes off.',
      satellite: visible ? 'Aerial photo.' : 'Topographic map.',
      topo: visible ? 'Topographic map.' : 'Aerial photo.',
    }[layer];
    return { ok: true, say, acts };
  }

  async setView({ mode }) {
    const d = this.director;
    switch (mode) {
      case 'overview': d.overview(); return { ok: true, say: 'Overview of the Zermatt area.' };
      case 'top_down': d.topDown(); return { ok: true, say: 'Top-down view.' };
      case 'zoom_in': d.zoom(0.5); return { ok: true, show: 'Zoomed in.' };
      case 'zoom_out': d.zoom(2); return { ok: true, show: 'Zoomed out.' };
      case 'first_person': { const s = this.stand(); d.firstPerson(s, s.heading); return { ok: true, say: 'View from your position. Drag to look around.' }; }
      case 'follow_me': {
        const s = this.meScene();
        await d.flyToPoint(new THREE.Vector3(s.x, this.geo.heightAt(s.x, s.z), s.z), 1500);
        d.follow = () => this.meScene();
        return { ok: true, say: 'Following your position.' };
      }
      default: return { ok: false, error: `unknown view: ${mode}` };
    }
  }

  async showRoute({ route }) {
    const key = String(route || '').toLowerCase();
    const f = this.routes.features.find((q) => q.properties.name.toLowerCase() === key || (q.properties.aliases || []).some((a) => a.toLowerCase() === key));
    if (!f) return { ok: false, error: `unknown route: ${route}` };
    await this.clearRoute();
    const p = f.properties;
    const pts = f.geometry.coordinates.map(([lon, lat, el]) => ({ ...this.geo.latLonToScene(lat, lon), y: el }));
    const color = KNOWN_COLORS[this.routes.features.indexOf(f) % KNOWN_COLORS.length];
    const box = this.markers.addRoute(pts, { id: 'route', color: new THREE.Color(color).getHex(), main: true });
    this.shown = pts;
    this.ui?.onRoute?.({ kind: 'known', title: p.name, color, difficulty: p.difficulty, time: p.time, length_km: p.length_km, ascent_m: p.ascent_m, descent_m: p.descent_m, requires: p.requires || [], dangers: p.dangers || [] });
    // From a low angle, looking from the start along to the end, so the relief the route climbs is seen in 3D.
    const [s0, s1] = [pts[0], pts[pts.length - 1]];
    this.director.fitBox(box, { pitch: 33, towards: (Math.atan2(s1.x - s0.x, s0.z - s1.z) * 180) / Math.PI, ahead: 0.2, strict: true });
    return { ok: true, say: p.spoken_summary || `Showing the ${p.name}.`, show: `${p.name}, ${p.length_km} km. Check conditions yourself.`, acts: ['Route shown'] };
  }

  // via: a place (or a list) the line must pass, in order. avoid: a place (or a list) it keeps away from.
  async traceRoute({ to, from = 'my_position', via = [], avoid = [], avoid_marked_hazards = false, max_slope_deg = null }) {
    const list = (v) => (v == null || v === '' ? [] : Array.isArray(v) ? v : [v]);
    const a = this.resolvePlace(from);
    const b = this.resolvePlace(to);
    if (!a) return { ok: false, error: `unknown place: ${from}` };
    if (!b) return { ok: false, error: `unknown place: ${to}` };
    const vias = list(via).map((n) => this.resolvePlace(n) || n);
    const avoids = list(avoid).map((n) => this.resolvePlace(n) || n);
    const bad = [...vias, ...avoids].find((p) => typeof p === 'string');
    if (bad) return { ok: false, error: `unknown place: ${bad}` };
    this.ui?.busy?.('Working out routes…');
    await new Promise((r) => setTimeout(r, 40)); // let the busy text paint
    if (!this.planner) this.planner = new Planner(this.geo);
    const marked = avoid_marked_hazards ? this.hazards : [];
    const hazards = [...marked, ...avoids.map((p) => ({ x: p.x, z: p.z, radius: AVOID_RADIUS }))];
    const searches = []; // what the planner did, for the live view
    const opts = this.routeOptions(a, b, max_slope_deg, hazards, vias, searches);
    this.ui?.busy?.(null);
    // The planner works on 20 m cells; the line itself starts and ends exactly at the two places, so a line from
    // my position leaves from under my feet, not from the middle of the nearest cell.
    for (const o of opts) {
      o.points[0] = { x: a.x, z: a.z, y: this.geo.heightAt(a.x, a.z) };
      o.points[o.points.length - 1] = { x: b.x, z: b.z, y: this.geo.heightAt(b.x, b.z) };
    }
    // Show the search itself before its result: the map turns to the ground in question, then the planner's own
    // steps are replayed on it (src/search.js). Skipped with reduced motion, and while the map is out of sight (the
    // app's camera screen covers it: a photo's reroute would otherwise wait ~7 s for a replay nobody sees).
    if (this.search && searches.length && !this.reduced?.() && !this.hidden?.()) {
      const box = new THREE.Box3();
      for (const p of [a, b, ...vias]) box.expandByPoint(new THREE.Vector3(p.x, this.geo.heightAt(p.x, p.z), p.z));
      for (const o of opts) for (let k = 0; k < o.points.length; k += 8) box.expandByPoint(new THREE.Vector3(o.points[k].x, o.points[k].y, o.points[k].z));
      this.markers.removeRoute('route');
      for (let i = 0; i < 3; i++) this.markers.removeRoute(`trace${i}`);
      // The view for it: close on that ground, from an angle, looking from the start towards the goal, so the search
      // rolls away across the screen. Nothing else is on the screen meanwhile, so the whole screen is used.
      const towards = (Math.atan2(b.x - a.x, a.z - b.z) * 180) / Math.PI;
      // Turned that way first (also out of look-around or first person), then the search starts.
      await this.director.fitBox(box, { pitch: 30, towards, full: true, max: 14000, ahead: 0.3, strict: true });
      const args = { to, ...(from !== 'my_position' && { from }), ...(list(via).length && { via }), ...(list(avoid).length && { avoid }), ...(avoid_marked_hazards && { avoid_marked_hazards }), ...(max_slope_deg && { max_slope_deg }) };
      await this.search.play(searches, this.planner, { call: `trace_route ${JSON.stringify(args)}`, found: opts.length });
    }
    const names = (ps) => ps.map((p) => theName(p)).join(' and ');
    const viaTxt = vias.length ? ` through ${names(vias)}` : '';
    const limitTxt = max_slope_deg ? ` under ${max_slope_deg} degrees` : '';
    const avoidTxt = avoids.length ? `, keeping away from ${names(avoids)}` : '';
    const hzTxt = marked.length ? ' around the marked hazards' : '';
    const how = `${viaTxt}${limitTxt}${avoidTxt}${hzTxt}`;
    if (!opts.length) return { ok: true, say: `No line found to ${theName(b)}${how}.` };
    this.markers.removeRoute('route');
    this.shown = null;
    this.traced = { a, b, opts, selected: 0, vias, avoids, going: false };
    this.drawTraced(true, true);
    const first = opts[0];
    const count = opts.length > 1 ? `${opts.length} possible lines` : 'One possible line';
    return {
      ok: true,
      say: `${count} to ${theName(b)}${how}. ${opts.length > 1 ? 'First: ' : ''}${spokenStats(first)}. ${TRACE_NOTE}`,
      show: `${count} to ${theName(b)}${how}. Check ${opts.length > 1 ? 'them' : 'it'} yourself.`,
      acts: [`${opts.length} route${opts.length > 1 ? 's' : ''} traced`],
      routes: opts.map(summary),
    };
  }

  // Up to three distinct lines: most direct, gentlest (<= 30 or 35 deg), and an alternative pushed away from the first.
  routeOptions(a, b, limit, hazards, vias = [], trace = null) {
    const P = this.planner;
    const stops = [a, ...vias, b];
    const plan = (o, label) => planVia(P, stops, { ...o, trace, label });
    const out = [];
    const add = (res, label, why) => {
      if (!res) return;
      if (out.some((o) => overlap(P, res, o) > 0.75)) return;
      out.push({ ...res, label, why, zone_m: this.zoneMetres(res) });
    };
    const direct = plan({ maxSlopeDeg: limit ?? 45, hazards }, 'Most direct') || (limit ? null : plan({ hazards }, 'Most direct, any slope'));
    add(direct, 'Most direct', limit ? `under ${limit}°` : 'shortest time');
    for (const g of [30, 35]) {
      if (limit && limit <= g) break;
      const gentle = plan({ maxSlopeDeg: g, hazards }, 'Gentlest');
      if (gentle) { add(gentle, 'Gentlest', `under ${g}°`); break; }
    }
    if (direct) add(plan({ maxSlopeDeg: limit ?? 45, hazards, avoidCells: corridor(P, direct.cells, 8) }, 'Alternative'), 'Alternative', 'a different line');
    return out;
  }

  // The line being followed: the chosen traced line, else the known route on show. Null without one.
  guideLine() {
    const t = this.traced;
    return t ? t.opts[t.selected].points : this.shown || null;
  }

  // Where the ground views (look-around, first person) stand and face first: { x, z, heading }. GPS wanders by more
  // than a path is wide, so within SNAP metres of the line being followed the eye stands on the line itself, at the
  // nearest point, and looks along it the way it runs. Otherwise: the position as it is, and its own heading.
  stand() {
    const me = this.meScene();
    const free = { x: me.x, z: me.z, heading: this.me.heading ?? 0, onLine: false };
    const pts = this.guideLine();
    if (!pts || pts.length < 2) return free;
    let best = null;
    for (let k = 1; k < pts.length; k++) {
      const a = pts[k - 1];
      const b = pts[k];
      const dx = b.x - a.x;
      const dz = b.z - a.z;
      const l2 = dx * dx + dz * dz || 1;
      const t = Math.max(0, Math.min(1, ((me.x - a.x) * dx + (me.z - a.z) * dz) / l2));
      const x = a.x + dx * t;
      const z = a.z + dz * t;
      const d = Math.hypot(me.x - x, me.z - z);
      if (!best || d < best.d) best = { d, x, z, k, t };
    }
    if (best.d > SNAP) return free;
    // Face the point 80 m further along the line (at its end: the way the last stretch runs).
    let left = 80;
    let p = { x: best.x, z: best.z };
    let q = p;
    for (let k = best.k; k < pts.length && left > 0; k++) {
      const step = Math.hypot(pts[k].x - q.x, pts[k].z - q.z);
      q = step > left ? { x: q.x + ((pts[k].x - q.x) * left) / step, z: q.z + ((pts[k].z - q.z) * left) / step } : pts[k];
      left -= step;
    }
    if (Math.hypot(q.x - p.x, q.z - p.z) < 5) { p = pts[pts.length - 2]; q = pts[pts.length - 1]; }
    return { x: best.x, z: best.z, heading: ((Math.atan2(q.x - p.x, -(q.z - p.z)) * 180) / Math.PI + 360) % 360, onLine: true };
  }

  // "Go": keep the chosen line and drop the others. The line stays on the map in every view, look-around too.
  async startRoute() {
    const t = this.traced;
    if (!t) return { ok: true, show: 'There is no route yet. Say where you want to go.' };
    const o = t.opts[t.selected];
    t.opts = [o];
    t.selected = 0;
    t.going = true;
    this.drawTraced(false);
    return {
      ok: true,
      say: `Going to ${theName(t.b)}: ${spokenStats(o)}. ${TRACE_NOTE}`,
      show: `On the way to ${theName(t.b)}. Possible line from steepness only. Check it yourself.`,
    };
  }

  // Metres of a line on slopes the bulletin's core zone names (>= 30 deg, named aspect and elevation).
  zoneMetres(res) {
    const zones = coreZones(this.bulletin);
    if (!zones.length) return 0;
    let m = 0;
    for (let k = 1; k < res.points.length; k++) {
      const p = res.points[k];
      const { slope, aspect } = this.geo.slopeAspectAt(p.x, p.z, 20);
      if (slope < 30) continue;
      const asp = aspectName(aspect);
      if (zones.some((z) => z.aspects.includes(asp) && p.y >= z.lower && p.y <= z.upper))
        m += Math.hypot(p.x - res.points[k - 1].x, p.z - res.points[k - 1].z);
    }
    return m;
  }

  drawTraced(fit = false, animate = false) {
    const t = this.traced;
    if (!t) return;
    t.opts.forEach((o, i) => {
      const sel = i === t.selected;
      o.box = this.markers.addRoute(o.points, { id: `trace${i}`, color: new THREE.Color(ROUTE_COLORS[i]).getHex(), main: sel, order: sel ? 8.6 : 7, tag: String(i + 1), animate });
    });
    for (let i = t.opts.length; i < 3; i++) this.markers.removeRoute(`trace${i}`);
    this.ui?.onRoute?.({
      kind: 'traced', going: !!t.going,
      title: `${theName(t.a, true)} to ${theName(t.b, true)}${t.vias?.length ? ` · through ${t.vias.map((p) => theName(p, true)).join(', ')}` : ''}`,
      options: t.opts.map((o, i) => ({ ...summary(o), color: ROUTE_COLORS[i], selected: i === t.selected })),
      onSelect: (i) => this.apply({ name: 'select_route', arguments: { option: i + 1 } }),
    });
    if (fit) {
      const box = t.opts[0].box.clone();
      t.opts.forEach((o) => box.union(o.box));
      // The lines from a low angle, start to goal, so the ground they cross stands up in 3D.
      const towards = (Math.atan2(t.b.x - t.a.x, t.a.z - t.b.z) * 180) / Math.PI;
      this.director.fitBox(box, { pitch: 33, towards, ahead: 0.2, strict: true });
    }
  }

  // Page-only: pick one of the traced options (1-based), from a tap or from the app.
  async selectRoute({ option = 1 }) {
    const t = this.traced;
    if (!t || !t.opts[option - 1]) return { ok: false, error: 'no such route option' };
    t.selected = option - 1;
    this.drawTraced(false);
    const o = t.opts[t.selected];
    return { ok: true, say: `Line ${option}: ${spokenStats(o)}. ${TRACE_NOTE}`, show: `Line ${option}, ${o.label.toLowerCase()}. ${TRACE_NOTE}` };
  }

  async avalancheForecast({ place = 'my_position' }) {
    const p = this.resolvePlace(place);
    if (!p) return { ok: false, error: `unknown place: ${place}` };
    const b = this.bulletinInfo();
    if (!b) return { ok: true, say: 'No avalanche bulletin is stored on this phone. Check the SLF bulletin when you have signal.' };
    const info = this.pointInfo(p.x, p.z);
    const where = p.kind === 'me' ? 'Here' : cap(theName(p));
    const here = `${where}: ${fmtM(info.elev)}, facing ${ASPECT_WORDS[info.aspect]}, ${info.inZone ? 'in that zone' : 'outside that zone, which does not rule out danger'}.`;
    const say = `Avalanche danger ${b.level?.n ?? '?'}, ${b.level?.word ?? 'unknown'}. SLF bulletin from ${spokenTime(b.issued)}. ${cap(b.problems.join(' and '))} on ${b.arc} slopes${b.lower ? ` above ${fmtM(b.lower)}` : ''}. ${here}${b.stale ? ' This bulletin is out of date.' : ''}`;
    this.ui?.onBulletin?.({ place: p.kind === 'me' ? 'Where you are' : p.name, ...info });
    return { ok: true, say, show: `Danger ${b.level?.n ?? '?'}, ${b.level?.word ?? 'unknown'}. SLF bulletin from ${spokenTime(b.issued)}.${b.stale ? ' Out of date.' : ''}`, slope_deg: Math.round(info.slope) };
  }

  async terrainInfo({ place = 'my_position' }) {
    const p = this.resolvePlace(place);
    if (!p) return { ok: false, error: `unknown place: ${place}` };
    const info = this.pointInfo(p.x, p.z);
    const elev = p.kind === 'me' ? info.elev : p.elevation_m ?? info.elev;
    const steep = info.slope >= 30 ? ' Steep enough for avalanches.' : '';
    return {
      ok: true,
      say: `${p.kind === 'me' ? 'Your position' : p.name}: ${fmtM(elev)}. About ${Math.round(info.slope)} degrees steep, facing ${ASPECT_WORDS[info.aspect]}.${steep}`,
      elevation_m: Math.round(elev), slope_deg: Math.round(info.slope), aspect: info.aspect,
    };
  }

  // Builds the RescueReport of CONTRACT section 4 from the call + GPS and shows the emergency screen.
  async emergencyReport(args) {
    const { lat, lon } = this.me;
    const s = this.meScene();
    const [e, n] = wgs84ToLv95(lat, lon);
    const near = this.nearestPlace(s.x, s.z);
    const report = {
      created_at: new Date().toISOString(),
      lat, lon, elevation_m: this.geo.inside(s.x, s.z) ? Math.round(this.geo.heightAt(s.x, s.z)) : null, accuracy_m: this.me.accuracy_m ?? null,
      lv95: [Math.round(e), Math.round(n)],
      incident_type: args.incident_type || 'other',
      ...(args.casualties != null && { casualties: args.casualties }),
      ...(args.group_size != null && { group_size: args.group_size }),
      ...(args.injury && { injury: args.injury }),
      ...(args.conscious != null && { conscious: args.conscious }),
      ...(args.breathing != null && { breathing: args.breathing }),
      transcript: this.lastTranscript || '',
    };
    const view = {
      report, near: near ? near.p.name : null,
      incident: INCIDENT_WORDS[report.incident_type] || 'Emergency', injury: report.injury ? INJURY_WORDS[report.injury] : null,
      positionSource: this.me.source,
    };
    view.readout = emergencyReadout(view);
    this.ui?.onEmergency?.(view);
    return { ok: true, say: 'Emergency report ready. Call 1414, 144 or 112.', report };
  }

  // The vision interpreter's call: mark the hazard ahead, and reroute on go_around / turn_back (ARCHITECTURE).
  async assessHazards({ hazard = 'none', level = 'none_seen', action = 'continue_with_care', reroute_to }) {
    const none = hazard === 'none' || level === 'none_seen';
    if (none) {
      const say = `No hazard recognised in this photo. ${CAMERA_NOTE}`;
      this.ui?.onHazard?.({ none: true, level: 'none_seen', title: 'No hazard recognised', say });
      return { ok: true, say };
    }
    const word = HAZARD_WORDS[hazard] || 'hazard';
    await this.markHazard({ hazard });
    let rerouted = null;
    if ((action === 'go_around' || action === 'turn_back') && reroute_to && this.resolvePlace(reroute_to)) {
      const r = await this.traceRoute({ to: reroute_to, avoid_marked_hazards: true });
      if (r.ok && r.routes) rerouted = reroute_to;
    }
    const title = `Possible ${word} ahead`;
    const say = `${title}. ${ACTION_WORDS[action] || 'Take care'}. ${CAMERA_NOTE}`;
    this.ui?.onHazard?.({ none: false, level, hazard, title, action: ACTION_WORDS[action] || 'Take care', rerouted, say });
    return { ok: true, say, acts: ['Marked on map', ...(rerouted ? ['New route traced'] : [])] };
  }

  async openCamera() {
    this.ui?.onCamera?.(true);
    return { ok: true, say: 'Camera open. Point it at the terrain ahead.' };
  }

  // { hazard, label?, lat?, lon?, distance_m? (default 150), heading_deg? (default my heading), radius_m? (default 120) }
  async markHazard({ hazard = 'other', label, lat, lon, distance_m = 150, heading_deg, radius_m = 120 }) {
    let x, z;
    if (lat != null && lon != null) ({ x, z } = this.geo.latLonToScene(lat, lon));
    else {
      const me = this.meScene();
      const a = (((heading_deg ?? this.me.heading ?? 0) * Math.PI) / 180);
      x = me.x + Math.sin(a) * distance_m;
      z = me.z - Math.cos(a) * distance_m;
    }
    const text = label || `Possible ${HAZARD_WORDS[hazard] || hazard.replace(/_/g, ' ')}`;
    this.markers.addHazard({ x, z, radius: radius_m }, text);
    this.hazards.push({ x, z, radius: radius_m, hazard });
    this.ui?.invalidate?.();
    return { ok: true, acts: ['Marked on map'] };
  }

  async clearHazards() {
    this.markers.clearHazards();
    this.hazards = [];
    this.ui?.invalidate?.();
    return { ok: true };
  }

  // { action, option? }: the page's own screens answer in main.js; a few belong to the map and are done here.
  async uiAction({ action, option } = {}) {
    if (action === 'select_route') return this.selectRoute({ option: option ?? 1 });
    if (action === 'start_route') { const r = await this.startRoute(); await this.ui?.onAction?.(this.traced ? 'route_started' : 'open_routes'); return r; }
    if (action === 'clear_route') { await this.clearRoute(); return { ok: true, show: 'Routes cleared.' }; }
    const res = await this.ui?.onAction?.(action, option);
    return res || { ok: false, error: `unknown action: ${action}` };
  }

  async clearRoute() {
    this.markers.removeRoute('route');
    for (let i = 0; i < 3; i++) this.markers.removeRoute(`trace${i}`);
    this.traced = null;
    this.shown = null;
    this.ui?.onRoute?.(null);
    return { ok: true };
  }
}

export function hoursText(h, short = false) {
  if (h < 1) { const m = Math.max(10, Math.round(h * 6) * 10); return short ? `${m} min` : `${m} minutes`; }
  const v = Math.round(h * 2) / 2;
  return short ? `${v} h` : `${v} hour${v === 1 ? '' : 's'}`;
}

function spokenStats(o) {
  return `${(o.length_m / 1000).toFixed(1)} kilometres, ${fmtM(o.ascent_m)} up, about ${hoursText(o.hours)}`;
}

function summary(o) {
  return {
    label: o.label, why: o.why, length_m: Math.round(o.length_m), ascent_m: Math.round(o.ascent_m), descent_m: Math.round(o.descent_m),
    hours: Math.round(o.hours * 10) / 10, max_slope_deg: Math.round(o.max_slope_deg), bulletin_zone_m: Math.round(o.zone_m),
  };
}

function emergencyReadout(v) {
  const r = v.report;
  const parts = [`Emergency. ${v.incident}.`];
  if (r.casualties != null) parts.push(`${r.casualties} ${r.casualties === 1 ? 'person' : 'people'} hurt.`);
  if (v.injury) parts.push(`Injury: ${v.injury}.`);
  if (r.conscious != null) parts.push(r.conscious ? 'Conscious.' : 'Not conscious.');
  if (r.breathing != null) parts.push(r.breathing ? 'Breathing.' : 'Not breathing.');
  if (r.group_size != null) parts.push(`Group of ${r.group_size}.`);
  // Without a GPS fix the map stands at its demo spot: say so, so nobody reads a made-up place to rescuers.
  if (v.positionSource !== 'gps') parts.push('Demo position, not a GPS fix:');
  parts.push(`Swiss coordinates ${thin(r.lv95[0])}, ${thin(r.lv95[1])}.`);
  if (r.elevation_m != null) parts.push(`${r.elevation_m} metres.`);
  if (v.near) parts.push(`Near ${v.near}.`);
  return parts.join(' ');
}

function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

function theName(p, short = false) {
  if (p.kind === 'me') return short ? 'You' : 'your position';
  if (short) return p.name;
  return /hut|pass/i.test(p.name) && !/^the /i.test(p.name) ? `the ${p.name}` : p.name;
}
