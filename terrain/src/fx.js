// What the map does right after a spoken (or tapped) layer request, so the answer is seen, not just switched on:
//  - slope:     a scan whose bright front climbs from the lowest ground in view to the highest. Behind it the ground
//               shows its steepness as one smooth ramp that settles into the slope classes, and a readout counts the
//               hectares of each class as the front passes them.
//  - avalanche: the reveal ring runs out in the bulletin's danger colour, then the bulletin's zone throbs a few times
//               with bright edges; the readout gives the level, the slopes it names and how much ground that is.
//  - routes:    the white ring with a soft wake (Layers' own sweep).
//  - a tap on the map while an overlay is on sends a ripple from the finger, in the colour of what is under it.
// Everything runs in the terrain shader on uniforms (src/terrain.js): no new textures, one small DOM card.
// With reduced motion none of it runs and the layers simply appear.
import * as THREE from 'three';

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const num = (n) => Math.round(n).toLocaleString('en-US');
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const raw = (c, hex) => c.setHex(hex, THREE.LinearSRGBColorSpace); // the shader writes raw sRGB, like the textures
const hexOf = (css) => parseInt(css.replace('#', ''), 16);

// The slope layer's classes (data/fetch_terrain.py, slope_overlay) and their legend colours (src/ui/hud.js).
const CLASSES = [
  { lo: 30, hi: 35, label: '30–35°', color: '#f5e400' },
  { lo: 35, hi: 40, label: '35–40°', color: '#ff9800' },
  { lo: 40, hi: 45, label: '40–45°', color: '#f02020' },
  { lo: 45, hi: 90, label: '45°+', color: '#a020f0' },
];
const SLOPE_SECS = 4.2; // the front's climb
const AVAL_SECS = 5.2; // ring, then the zone's pulse
const BIN = 20; // metres of height per step of the slope readout

export class MapFx {
  constructor({ uniforms, geo, invalidate, top = () => 142, bulletin = () => null }) {
    Object.assign(this, { u: uniforms, geo, invalidate, top, bulletin });
    this.slope = null; // { t, lo, hi, hist }
    this.aval = null; // { t }
    this.tapFx = null; // { t }
    this.reduced = false;
    this.coreArea = 0; // m² of the bulletin's zone on the map (set by Layers once its texture is built)
  }

  // ---- the readout card (shares the route search's look, src/ui/app.css #search) ----
  card(color) {
    if (!this.box) {
      const b = (this.box = el('div'));
      b.id = 'scan';
      b.setAttribute('aria-hidden', 'true'); // the answer is spoken and shown in the panel; this is the picture of it
      b.append((this.head = el('div', 'h')), (this.call = el('div', 'call')), (this.rows = el('div', 'rows')), (this.bar = el('div', 'bar')));
      this.bar.append((this.fill = el('i')));
      document.body.append(b);
    }
    clearTimeout(this.hideAt);
    this.box.style.top = `${this.top()}px`;
    this.box.style.setProperty('--fx', color);
    this.rows.replaceChildren();
    this.fill.style.width = '0';
    this.box.classList.add('on');
    return this.box;
  }

  hideCard(after = 2200) {
    clearTimeout(this.hideAt);
    this.hideAt = setTimeout(() => this.box?.classList.remove('on'), after);
  }

  // Layers.startSweep calls this when an overlay is switched on. c = { x, z, dist }: where the view looks, how far.
  start(layer, c) {
    if (this.reduced) return false;
    if (layer === 'slope') return this.startSlope(c), true;
    raw(this.u.uRingCol.value, 0xffffff);
    this.u.uRingGlow.value = 1;
    if (layer === 'avalanche') this.startAval(c);
    return false; // the radial sweep still runs for avalanche and routes
  }

  stop(layer) {
    if (layer === 'slope' && this.slope) { this.slope = null; this.u.uSlopeWave.value = 1e6; this.u.uSlopeGlow.value = 0; this.hideCard(0); }
    if (layer === 'avalanche' && this.aval) { this.aval = null; this.u.uAvalPulse.value = 0; this.hideCard(0); }
    this.invalidate();
  }

  // ---- slope: the climbing scan ----
  startSlope(c) {
    const { lo, hi, hist, total } = this.slopeStats(c);
    this.slope = { t: 0, lo, hi, hist, total };
    this.u.uSlopeWave.value = lo - 10;
    this.u.uSlopeGlow.value = 1;
    this.card('#4cc9ff');
    this.head.textContent = `SLOPE SCAN · ${this.geo.cell} m GRID`;
    this.call.textContent = `${num(lo)} → ${num(hi)} m · ${num(total / 1e4)} ha in view`;
    this.slope.rows = CLASSES.map((k) => {
      const row = el('div', 'row cls');
      const name = el('b');
      name.append(el('i', null), document.createTextNode(k.label));
      name.firstChild.style.background = k.color;
      const meter = el('em');
      const bar = el('u');
      bar.style.background = k.color;
      meter.append(bar);
      const stat = el('span', null, '0 ha');
      row.append(name, meter, stat);
      this.rows.append(row);
      return { bar, stat };
    });
    this.slope.front = el('div', 'row sum');
    this.rows.append(this.slope.front);
  }

  // The ground the scan covers: around the view's centre, about as far as the camera is from it. For each slope class,
  // how much of it lies below each height, so the readout can count as the front climbs.
  slopeStats(c) {
    const g = this.geo;
    // A scan framed on an area (Summit.scanArea, c.box = [x0, z0, x1, z1]) counts that area only.
    const R = c.box ? Math.hypot(c.box[2] - c.box[0], c.box[3] - c.box[1]) / 2 : Math.min(Math.max((c.dist || 4000) * 1.25, 1500), 14000);
    const halfX = g.sizeX / 2;
    const halfZ = g.sizeZ / 2;
    const c0 = Math.max(1, Math.floor((c.x - R + halfX) / g.cell));
    const c1 = Math.min(g.w - 2, Math.ceil((c.x + R + halfX) / g.cell));
    const r0 = Math.max(1, Math.floor((c.z - R + halfZ) / g.cell));
    const r1 = Math.min(g.hgt - 2, Math.ceil((c.z + R + halfZ) / g.cell));
    const n = Math.max(1, (c1 - c0) * (r1 - r0));
    const s = Math.max(1, Math.round(Math.sqrt(n / 160000))); // at most about 160,000 samples
    const h = g.h;
    let lo = Infinity;
    let hi = -Infinity;
    const samples = [];
    for (let r = r0; r <= r1; r += s) {
      const z = -halfZ + (r + 0.5) * g.cell;
      for (let col = c0; col <= c1; col += s) {
        const x = -halfX + (col + 0.5) * g.cell;
        if (c.box ? x < c.box[0] || z < c.box[1] || x > c.box[2] || z > c.box[3] : (x - c.x) ** 2 + (z - c.z) ** 2 > R * R) continue;
        const i = r * g.w + col;
        const e = h[i];
        if (e < lo) lo = e;
        if (e > hi) hi = e;
        const dx = (h[i + 1] - h[i - 1]) / (2 * g.cell);
        const dz = (h[i + g.w] - h[i - g.w]) / (2 * g.cell);
        samples.push(e, (Math.atan(Math.hypot(dx, dz)) * 180) / Math.PI);
      }
    }
    if (!Number.isFinite(lo)) { lo = g.meta?.min_m ?? 1500; hi = g.meta?.max_m ?? 4500; }
    const bins = Math.max(1, Math.ceil((hi - lo) / BIN) + 1);
    const hist = CLASSES.map(() => new Float32Array(bins));
    const cellArea = (s * g.cell) ** 2;
    for (let k = 0; k < samples.length; k += 2) {
      const deg = samples[k + 1];
      if (deg < 30) continue;
      const ci = deg < 35 ? 0 : deg < 40 ? 1 : deg < 45 ? 2 : 3;
      hist[ci][Math.floor((samples[k] - lo) / BIN)] += cellArea;
    }
    for (const a of hist) for (let b = 1; b < bins; b++) a[b] += a[b - 1]; // cumulative: area below each height
    return { lo, hi, hist, total: (samples.length / 2) * cellArea };
  }

  tickSlope(dt) {
    const S = this.slope;
    S.t += dt / SLOPE_SECS;
    const p = Math.min(1, S.t);
    const front = S.lo - 10 + (S.hi - S.lo + 40) * (0.5 - Math.cos(Math.PI * p) / 2); // even, with soft ends
    this.u.uSlopeWave.value = front;
    // The ramp holds while the front climbs, then the ground settles into the classes over the last stretch.
    this.u.uSlopeGlow.value = S.t < 1 ? 1 : Math.max(0, 1 - (S.t - 1) * (SLOPE_SECS / 0.9));
    const bin = Math.max(0, Math.min(S.hist[0].length - 1, Math.floor((front - S.lo) / BIN)));
    const ends = S.hist.map((a) => a[a.length - 1]);
    const most = Math.max(...ends, 1);
    S.rows.forEach((r, k) => {
      const v = S.hist[k][bin];
      r.bar.style.width = `${(v / most) * 100}%`;
      r.stat.textContent = `${num(v / 1e4)} ha`;
    });
    this.fill.style.width = `${p * 100}%`;
    if (S.t < 1) S.front.textContent = `front at ${num(Math.min(front, S.hi))} m`;
    else if (!S.said) {
      S.said = true;
      const steep = ends.reduce((a, b) => a + b, 0);
      S.front.textContent = `${num(steep / 1e4)} ha over 30° · ${Math.round((steep / Math.max(S.total, 1)) * 100)} % of the ground in view`;
      this.hideCard(2600);
    }
    if (this.u.uSlopeGlow.value <= 0) {
      this.u.uSlopeWave.value = 1e6;
      this.slope = null;
    }
  }

  // ---- avalanche: the coloured ring, then the zone's pulse ----
  startAval() {
    const b = this.bulletin();
    const color = b?.level?.color || '#ff9900';
    raw(this.u.uRingCol.value, hexOf(color));
    this.u.uRingGlow.value = 1.6;
    this.aval = { t: 0 };
    this.u.uAvalPulse.value = 0;
    this.card(color);
    this.head.textContent = b?.level ? `AVALANCHE · LEVEL ${b.level.n} · ${b.level.word.toUpperCase()}` : 'AVALANCHE · NO BULLETIN';
    this.call.textContent = b ? `SLF ${b.region || 'bulletin'}${b.stale ? ' · OUT OF DATE' : ''}` : '';
    if (!b) return;
    const named = el('div', 'row');
    named.append(el('b', null, 'Named slopes'), el('span', null, `steep ${b.arc || 'all aspects'}${b.lower ? ` above ${num(b.lower)} m` : ''}`));
    const probs = el('div', 'row');
    probs.append(el('b', null, 'Problem'), el('span', null, b.problems.join(' · ') || '—'));
    this.aval.area = el('div', 'row sum');
    this.rows.append(named, probs, this.aval.area);
  }

  tickAval(dt) {
    const A = this.aval;
    A.t += dt / AVAL_SECS;
    // Rises while the ring is out, throbs, then fades.
    this.u.uAvalPulse.value = Math.min(1, A.t * 3) * (1 - Math.max(0, (A.t - 0.75) / 0.25));
    this.u.uFxT.value += dt;
    const p = Math.min(1, A.t / 0.5);
    this.fill.style.width = `${Math.min(1, A.t) * 100}%`;
    if (A.area && this.coreArea) A.area.textContent = `${num((this.coreArea * ease(p)) / 1e4)} ha of ground in that zone`;
    if (A.t >= 1) {
      this.u.uAvalPulse.value = 0;
      this.aval = null;
      this.hideCard(1800);
    }
  }

  // ---- a tap on an overlay ----
  // what: a hex colour for what is under the finger (or null: nothing to say there, no ripple).
  tap(x, z, color, dist = 4000) {
    if (this.reduced || color == null) return;
    this.u.uTapC.value.set(x, z);
    raw(this.u.uTapCol.value, color);
    this.tapFx = { t: 0, size: Math.min(Math.max(dist * 0.12, 120), 1600) };
    this.invalidate();
  }

  tickTap(dt) {
    const T = this.tapFx;
    T.t += dt / 1.1;
    const p = Math.min(1, T.t);
    this.u.uTapR.value = T.size * (1 - (1 - p) ** 3);
    this.u.uTapOp.value = 0.9 * (1 - p);
    if (p >= 1) { this.u.uTapOp.value = 0; this.tapFx = null; }
  }

  // Returns true while something is moving (the frame loop keeps drawing).
  tick(dt) {
    if (!this.slope && !this.aval && !this.tapFx) return false;
    if (this.slope) this.tickSlope(dt);
    if (this.aval) this.tickAval(dt);
    if (this.tapFx) this.tickTap(dt);
    return true;
  }
}

export const SLOPE_CLASSES = CLASSES;
