// window.summit.apply(cmd): runs one tool call on the map. CONTRACT section 2.
// Result = { ok: true, say?: string } | { ok: false, error: string }.
// Nothing here says "safe", "safely" or "safety" (BRIEF honesty rules).
import * as THREE from 'three';
import { ASPECT_WORDS, aspectName } from './geo.js';
import { LEVELS, coreZones } from './avalanche.js';
import { Planner, corridor, overlap } from './planner.js';

const LAYER_SAY = {
  slope: { on: 'Showing slopes steeper than thirty degrees.', off: 'Slope layer hidden.' },
  routes: { on: 'Showing hiking and ski-touring routes.', off: 'Routes hidden.' },
  satellite: { on: 'Showing the aerial photo.', off: 'Switched to the topographic map.' },
  topo: { on: 'Showing the topographic map.', off: 'Switched back to the aerial photo.' },
};

const DIST_BY_KIND = { peak: 2600, hut: 1500, village: 3800, lift: 1800, pass: 1700, lake: 1500 };

const round10 = (m) => Math.round(m / 10) * 10;
const fmtM = (m) => `${round10(m).toLocaleString('en-US')} metres`;

export function formatZurich(iso) {
  try {
    return new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Europe/Zurich', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export class Summit {
  constructor({ geo, layers, director, markers, places, routes, bulletin, ui }) {
    Object.assign(this, { geo, layers, director, markers, places, routes, bulletin, ui });
    // Default position until the app sends GPS (Schwarzsee, start of the Hörnli hut trail).
    const sw = places.find((p) => p.name === 'Schwarzsee');
    this.me = { lat: sw.lat, lon: sw.lon, heading: 225, accuracy_m: null, source: 'default' };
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
    return { ok: true };
  }

  meScene() {
    return this.geo.latLonToScene(this.me.lat, this.me.lon);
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

  // ---- the tool-call entry point ----

  async apply(cmd) {
    if (typeof cmd === 'string') cmd = JSON.parse(cmd);
    const name = cmd?.name;
    let args = cmd?.arguments ?? {};
    if (typeof args === 'string') args = args ? JSON.parse(args) : {};
    const fn = this.tools[name];
    let res;
    try {
      res = fn ? await fn.call(this, args) : { ok: false, error: `unknown tool: ${name}` };
    } catch (e) {
      console.error(e);
      res = { ok: false, error: String(e?.message || e) };
    }
    this.ui?.onResult?.(cmd, res);
    return res;
  }

  get tools() {
    return {
      fly_to: this.flyTo,
      set_layer: this.setLayer,
      set_view: this.setView,
      show_route: this.showRoute,
      trace_route: this.traceRoute,
      get_avalanche_forecast: this.avalancheForecast,
      get_terrain_info: this.terrainInfo,
      // page-only commands for the app (assess_hazards follow-up), not model tools:
      mark_hazard: this.markHazard,
      clear_hazards: this.clearHazards,
      clear_route: this.clearRoute,
      select_route: this.selectRoute,
    };
  }

  async flyTo({ place }) {
    const p = this.resolvePlace(place);
    if (!p) return { ok: false, error: `unknown place: ${place}` };
    const y = this.geo.heightAt(p.x, p.z);
    const dist = DIST_BY_KIND[p.kind] || 1800;
    this.director.flyToPoint(new THREE.Vector3(p.x, y, p.z), dist, { pitch: p.kind === 'peak' ? 28 : 38 });
    const elev = p.elevation_m ?? y;
    const say = p.kind === 'me' ? 'Here is your position.' : `Here is ${theName(p)}, ${fmtM(elev)}.`;
    return { ok: true, say };
  }

  async setLayer({ layer, visible = true }) {
    if (!['slope', 'avalanche', 'routes', 'satellite', 'topo'].includes(layer)) return { ok: false, error: `unknown layer: ${layer}` };
    await this.layers.set(layer, visible);
    this.ui?.onLayers?.(this.layers);
    if (layer === 'avalanche') {
      const b = this.bulletin;
      if (!visible) return { ok: true, say: 'Avalanche layer hidden.' };
      if (!b) return { ok: true, say: 'Showing the avalanche layer. No bulletin is stored on this phone.' };
      const lvl = LEVELS[b.dangerRatings?.[0]?.mainValue];
      const zones = coreZones(b);
      const zoneTxt = zones.length ? ` The highlighted slopes are where it applies: ${describeZone(zones[0])}.` : '';
      return { ok: true, say: `Showing the SLF avalanche bulletin as of ${formatZurich(b.publicationTime)}: danger ${lvl ? `level ${lvl.n}, ${lvl.word}` : 'unknown'}.${zoneTxt}${staleNote(b)}` };
    }
    return { ok: true, say: LAYER_SAY[layer][visible ? 'on' : 'off'] };
  }

  async setView({ mode }) {
    const d = this.director;
    switch (mode) {
      case 'overview': d.overview(); return { ok: true, say: 'Overview of the Zermatt area.' };
      case 'top_down': d.topDown(); return { ok: true, say: 'Top-down view.' };
      case 'zoom_in': d.zoom(0.5); return { ok: true };
      case 'zoom_out': d.zoom(2); return { ok: true };
      case 'first_person': d.firstPerson(this.meScene(), this.me.heading ?? 0); return { ok: true, say: 'View from your position.' };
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
    const pts = f.geometry.coordinates.map(([lon, lat, el]) => ({ ...this.geo.latLonToScene(lat, lon), y: el }));
    const box = this.markers.addRoute(pts, { id: 'route', color: 0xffd60a });
    this.director.fitBox(box);
    this.ui?.onRoute?.({ title: f.properties.name, lines: [f.properties.difficulty, f.properties.time].filter(Boolean) });
    return { ok: true, say: f.properties.spoken_summary || `Showing the ${f.properties.name}.` };
  }

  async traceRoute({ to, from = 'my_position', avoid_marked_hazards = false, max_slope_deg = null }) {
    const a = this.resolvePlace(from);
    const b = this.resolvePlace(to);
    if (!a) return { ok: false, error: `unknown place: ${from}` };
    if (!b) return { ok: false, error: `unknown place: ${to}` };
    this.ui?.busy?.('Working out routes…');
    await new Promise((r) => setTimeout(r, 30)); // let the busy text paint
    if (!this.planner) this.planner = new Planner(this.geo);
    const hazards = avoid_marked_hazards ? this.hazards : [];
    const opts = this.routeOptions(a, b, max_slope_deg, hazards);
    this.ui?.busy?.(null);
    const limitTxt = max_slope_deg ? ` on slopes under ${max_slope_deg} degrees` : '';
    const hzTxt = hazards.length ? ' around the marked hazards' : '';
    if (!opts.length) {
      return { ok: true, say: `I could not find a way from ${theName(a)} to ${theName(b)}${limitTxt}${hzTxt}.` };
    }
    this.traced = { a, b, opts, selected: 0 };
    this.drawTraced(true);
    const first = opts[0];
    const others = opts.length > 1 ? ` I found ${opts.length} options; the map shows them all.` : '';
    return {
      ok: true,
      say: `Here is ${opts.length > 1 ? 'the first line' : 'a line'} from ${theName(a)} to ${theName(b)}${limitTxt}${hzTxt}: ${first.label.toLowerCase()}, ${spokenStats(first)}.${others} The lines come from steepness only and do not know glaciers, crevasses or rockfall, so check them yourself.`,
      routes: opts.map(summary),
    };
  }

  // Up to three distinct lines: most direct, gentlest (<= 30 deg), and an alternative pushed away from the first.
  routeOptions(a, b, limit, hazards) {
    const P = this.planner;
    const out = [];
    const add = (res, label, why) => {
      if (!res) return;
      if (out.some((o) => overlap(P, res, o) > 0.75)) return;
      out.push({ ...res, label, why, zone_m: this.zoneMetres(res) });
    };
    const direct = P.plan(a, b, { maxSlopeDeg: limit ?? 45, hazards }) || (limit ? null : P.plan(a, b, { hazards }));
    add(direct, 'Most direct', limit ? `stays under ${limit}°` : 'shortest walking time');
    for (const g of [30, 35]) {
      if (limit && limit <= g) break;
      const gentle = P.plan(a, b, { maxSlopeDeg: g, hazards });
      if (gentle) { add(gentle, 'Gentlest', `stays under ${g}°`); break; }
    }
    if (direct) add(P.plan(a, b, { maxSlopeDeg: limit ?? 45, hazards, avoidCells: corridor(P, direct.cells, 8) }), 'Alternative', 'a different line');
    return out;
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

  drawTraced(fit = false) {
    const t = this.traced;
    if (!t) return;
    const colors = [0x30d5ff, 0xffd60a, 0xff7ad9];
    t.opts.forEach((o, i) => {
      const sel = i === t.selected;
      o.box = this.markers.addRoute(o.points, { id: `trace${i}`, color: colors[i], width: sel ? 22 : 14, opacity: sel ? 0.95 : 0.7, order: sel ? 9 : 8, tag: String(i + 1) });
    });
    for (let i = t.opts.length; i < 3; i++) this.markers.removeRoute(`trace${i}`);
    if (fit) {
      const box = t.opts[0].box.clone();
      t.opts.forEach((o) => box.union(o.box));
      this.director.fitBox(box);
    }
    this.ui?.onRoute?.({
      title: `${theName(t.a, true)} → ${theName(t.b, true)}`,
      options: t.opts.map((o, i) => ({ ...summary(o), color: '#' + colors[i].toString(16).padStart(6, '0'), selected: i === t.selected })),
      note: 'From terrain steepness only. Not a checked route.',
      onSelect: (i) => this.apply({ name: 'select_route', arguments: { option: i + 1 } }),
    });
  }

  // Page-only: pick one of the traced options (1-based), from a tap or from the app.
  async selectRoute({ option = 1 }) {
    const t = this.traced;
    if (!t || !t.opts[option - 1]) return { ok: false, error: 'no such route option' };
    t.selected = option - 1;
    this.drawTraced(false);
    const o = t.opts[t.selected];
    this.director.fitBox(o.box);
    return { ok: true, say: `Option ${option}, ${o.label.toLowerCase()}: ${spokenStats(o)}.` };
  }

  async avalancheForecast({ place = 'my_position' }) {
    const p = this.resolvePlace(place);
    if (!p) return { ok: false, error: `unknown place: ${place}` };
    const b = this.bulletin;
    if (!b) return { ok: true, say: 'No avalanche bulletin is stored on this phone. Check the SLF bulletin when you have signal.' };
    const lvl = LEVELS[b.dangerRatings?.[0]?.mainValue];
    const elev = this.geo.heightAt(p.x, p.z);
    const { aspect, slope } = this.geo.slopeAspectAt(p.x, p.z, 30);
    const asp = aspectName(aspect);
    const zones = coreZones(b);
    const inZone = zones.find((z) => z.aspects.includes(asp) && elev >= z.lower && elev <= z.upper);
    const where = p.kind === 'me' ? 'Where you are' : `At ${theName(p)}`;
    let here = `${where}, about ${fmtM(elev)}, the ground faces ${ASPECT_WORDS[asp]}`;
    here += inZone ? ', which is in the aspects and elevations the bulletin names.' : '. That is outside the aspects and elevations the bulletin names, which does not mean there is no danger.';
    here += slope < 30 ? ` The ground right there is about ${Math.round(slope)} degrees steep; the bulletin's danger is on steeper slopes nearby.` : ` The ground there is about ${Math.round(slope)} degrees steep.`;
    const zoneTxt = zones.length ? ` The bulletin names ${problemWords(zones)} on ${describeZone(zones[0])}.` : '';
    const say = `The SLF bulletin as of ${formatZurich(b.publicationTime)} rates the avalanche danger ${lvl ? `${lvl.word}, level ${lvl.n},` : 'unknown'} for ${b.regions?.[0]?.name || 'this region'}.${zoneTxt} ${here}${staleNote(b)}`;
    this.ui?.onBulletinFocus?.();
    return { ok: true, say, slope_deg: Math.round(slope) };
  }

  async terrainInfo({ place = 'my_position' }) {
    const p = this.resolvePlace(place);
    if (!p) return { ok: false, error: `unknown place: ${place}` };
    const elev = p.kind === 'me' ? this.geo.heightAt(p.x, p.z) : p.elevation_m ?? this.geo.heightAt(p.x, p.z);
    const { slope, aspect } = this.geo.slopeAspectAt(p.x, p.z, 30);
    const steep = slope >= 30 ? ' That is steep enough for avalanches.' : '';
    const name = p.kind === 'me' ? 'You are' : `${cap(theName(p))} is`;
    return {
      ok: true,
      say: `${name} at ${fmtM(elev)}. The ground there is about ${Math.round(slope)} degrees steep and faces ${ASPECT_WORDS[aspectName(aspect)]}.${steep}`,
      elevation_m: Math.round(elev), slope_deg: Math.round(slope), aspect: aspectName(aspect),
    };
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
    const text = label || `Possible ${hazard.replace(/_/g, ' ')}`;
    this.markers.addHazard({ x, z, radius: radius_m }, text);
    this.hazards.push({ x, z, radius: radius_m, hazard });
    return { ok: true };
  }

  async clearHazards() {
    this.markers.clearHazards();
    this.hazards = [];
    return { ok: true };
  }

  async clearRoute() {
    this.markers.removeRoute('route');
    for (let i = 0; i < 3; i++) this.markers.removeRoute(`trace${i}`);
    this.traced = null;
    this.ui?.onRoute?.(null);
    return { ok: true };
  }
}

function hoursText(h) {
  return h < 1 ? `${Math.max(10, Math.round(h * 6) * 10)} minutes` : `${Math.round(h * 2) / 2} hours`;
}

function spokenStats(o) {
  const zone = o.zone_m >= 50 ? `, with about ${round10(o.zone_m)} metres on slopes the avalanche bulletin names` : '';
  return `${(o.length_m / 1000).toFixed(1)} kilometres, about ${fmtM(o.ascent_m)} up, roughly ${hoursText(o.hours)}, steepest ${Math.round(o.max_slope_deg)} degrees${zone}`;
}

function summary(o) {
  return {
    label: o.label, why: o.why, length_m: Math.round(o.length_m), ascent_m: Math.round(o.ascent_m), descent_m: Math.round(o.descent_m),
    hours: Math.round(o.hours * 10) / 10, max_slope_deg: Math.round(o.max_slope_deg), bulletin_zone_m: Math.round(o.zone_m),
  };
}

function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

function theName(p, short = false) {
  if (p.kind === 'me') return short ? 'You' : 'your position';
  if (short) return p.name;
  return /hut|pass/i.test(p.name) && !/^the /i.test(p.name) ? `the ${p.name}` : p.name;
}

function describeZone(z) {
  const words = z.aspects.map((a) => ASPECT_WORDS[a]);
  const asp = words.length >= 7 ? 'all aspects' : `${words.join(', ')} facing slopes`;
  const el = z.lower > 0 ? ` above ${fmtM(z.lower)}` : '';
  return `${asp}${el}`;
}

function problemWords(zones) {
  const names = { wind_slab: 'wind slab', persistent_weak_layers: 'persistent weak layers', new_snow: 'new snow', wet_snow: 'wet snow', gliding_snow: 'gliding snow' };
  const list = [...new Set(zones.map((z) => names[z.problem] || String(z.problem).replace(/_/g, ' ')))];
  return list.join(' and ');
}

function staleNote(b) {
  const end = b?.validTime?.endTime;
  if (end && Date.now() > Date.parse(end)) return ` This bulletin was valid until ${formatZurich(end)} and is out of date.`;
  return '';
}
