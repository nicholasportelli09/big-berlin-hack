// trace_route: A* walking path over the height grid (CONTRACT section 1, ARCHITECTURE "The two new tools").
// The model only picks goal + limits; this computes the line. It knows steepness and marked hazards only:
// not glaciers, crevasses, rockfall or trails. The UI and the spoken answer say so.

const CELL = 20; // metres per planner cell (the 10 m grid, halved)

export class Planner {
  constructor(geo) {
    this.geo = geo;
    const s = CELL / geo.cell;
    this.W = Math.floor(geo.w / s);
    this.H = Math.floor(geo.hgt / s);
    const n = this.W * this.H;
    this.elev = new Float32Array(n);
    this.slope = new Float32Array(n);
    for (let r = 0; r < this.H; r++) {
      for (let c = 0; c < this.W; c++) {
        const { x, z } = this.cellToScene(c, r);
        const i = r * this.W + c;
        this.elev[i] = geo.heightAt(x, z);
        this.slope[i] = geo.slopeAspectAt(x, z, CELL).slope;
      }
    }
  }

  cellToScene(c, r) {
    return { x: -this.geo.sizeX / 2 + (c + 0.5) * CELL, z: -this.geo.sizeZ / 2 + (r + 0.5) * CELL };
  }
  sceneToCell(x, z) {
    const c = Math.max(0, Math.min(this.W - 1, Math.floor((x + this.geo.sizeX / 2) / CELL)));
    const r = Math.max(0, Math.min(this.H - 1, Math.floor((z + this.geo.sizeZ / 2) / CELL)));
    return [c, r];
  }

  // from/to: {x, z}. hazards: [{x, z, radius}]. Returns null when no path exists under the limits.
  // trace: an array that gets one record per search, for the live view (src/search.js): the order in which cells
  // were examined, and the cells the search met and had to leave out.
  plan(from, to, { maxSlopeDeg = null, hazards = [], avoidCells = null, trace = null, label = '' } = {}) {
    const { W, H, elev, slope } = this;
    const n = W * H;
    const limit = maxSlopeDeg ?? 60;
    const [sc, sr] = this.sceneToCell(from.x, from.z);
    const [gc, gr] = this.sceneToCell(to.x, to.z);
    const start = sr * W + sc;
    const goal = gr * W + gc;

    // Cells near the start and goal are always allowed (a hut on a steep ridge must still be reachable).
    const freeR = 4;
    const blocked = new Uint8Array(n);
    for (let i = 0; i < n; i++) if (slope[i] > limit) blocked[i] = 1;
    for (const hz of hazards) {
      const [hc, hr] = this.sceneToCell(hz.x, hz.z);
      const rr = Math.ceil((hz.radius || 150) / CELL);
      for (let r = hr - rr; r <= hr + rr; r++)
        for (let c = hc - rr; c <= hc + rr; c++)
          if (r >= 0 && r < H && c >= 0 && c < W && (r - hr) ** 2 + (c - hc) ** 2 <= rr * rr) blocked[r * W + c] = 1;
    }
    for (const [cc, cr] of [[sc, sr], [gc, gr]])
      for (let r = cr - freeR; r <= cr + freeR; r++)
        for (let c = cc - freeR; c <= cc + freeR; c++)
          if (r >= 0 && r < H && c >= 0 && c < W) blocked[r * W + c] = 0;

    const g = new Float32Array(n).fill(Infinity);
    const came = new Int32Array(n).fill(-1);
    const closed = new Uint8Array(n);
    const heap = new MinHeap(1 << 16);
    const vmax = 6 * Math.exp(-3.5 * 0.0) / 3.6; // m/s, Tobler peak (slight downhill)
    const h = (i) => (Math.hypot((i % W) - gc, ((i / W) | 0) - gr) * CELL) / vmax;

    g[start] = 0;
    heap.push(start, h(start));
    const DC = [1, -1, 0, 0, 1, 1, -1, -1];
    const DR = [0, 0, 1, -1, 1, -1, 1, -1];
    let found = false;
    const rec = trace ? { label, limit, seen: new Uint32Array(n), out: new Uint32Array(n), examined: 0, ruledOut: 0, start: from, goal: to } : null;
    while (heap.size) {
      const cur = heap.pop();
      if (closed[cur]) continue;
      if (cur === goal) { found = true; break; }
      closed[cur] = 1;
      if (rec) rec.seen[cur] = ++rec.examined;
      const cc = cur % W;
      const cr = (cur / W) | 0;
      for (let k = 0; k < 8; k++) {
        const c = cc + DC[k];
        const r = cr + DR[k];
        if (c < 0 || r < 0 || c >= W || r >= H) continue;
        const j = r * W + c;
        if (rec && blocked[j] && !rec.out[j]) { rec.out[j] = rec.examined; rec.ruledOut++; }
        if (closed[j] || blocked[j]) continue;
        const dist = k < 4 ? CELL : CELL * Math.SQRT2;
        const dh = elev[j] - elev[cur];
        const v = (6 * Math.exp(-3.5 * Math.abs(dh / dist + 0.05))) / 3.6; // Tobler, m/s
        const side = 1 + 0.6 * (slope[j] / 45) ** 3; // prefer gentler ground, not only gentler lines
        const alt = avoidCells && avoidCells[j] ? 2.5 : 1; // push an alternative away from an earlier line
        const ng = g[cur] + (dist / v) * side * alt;
        if (ng < g[j]) {
          g[j] = ng;
          came[j] = cur;
          heap.push(j, ng + h(j));
        }
      }
    }
    if (rec) { rec.found = found; trace.push(rec); }
    if (!found) return null;

    const cells = [];
    for (let i = goal; i !== -1; i = came[i]) cells.push(i);
    cells.reverse();
    let length = 0, ascent = 0, descent = 0, maxSlope = 0, seconds = 0;
    const pts = cells.map((i) => {
      const p = this.cellToScene(i % W, (i / W) | 0);
      return { x: p.x, z: p.z, y: elev[i] };
    });
    for (let k = 1; k < cells.length; k++) {
      const a = cells[k - 1];
      const b = cells[k];
      const d = Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z);
      const dh = elev[b] - elev[a];
      length += d;
      if (dh > 0) ascent += dh; else descent -= dh;
      maxSlope = Math.max(maxSlope, slope[b]);
      seconds += d / ((6 * Math.exp(-3.5 * Math.abs(dh / d + 0.05))) / 3.6);
    }
    if (rec) Object.assign(rec, { length_m: length, ascent_m: ascent, hours: seconds / 3600, steps: cells.length });
    return { cells, points: smooth(pts), length_m: length, ascent_m: ascent, descent_m: descent, max_slope_deg: maxSlope, hours: seconds / 3600 };
  }
}

// A line through several stops in order (start, via ..., goal): the legs joined. Null if any leg has no path.
export function planVia(planner, stops, opts) {
  if (stops.length === 2) return planner.plan(stops[0], stops[1], opts);
  const out = { cells: [], points: [], length_m: 0, ascent_m: 0, descent_m: 0, max_slope_deg: 0, hours: 0 };
  for (let i = 1; i < stops.length; i++) {
    const leg = planner.plan(stops[i - 1], stops[i], opts);
    if (!leg) return null;
    out.cells.push(...(i > 1 ? leg.cells.slice(1) : leg.cells));
    out.points.push(...(i > 1 ? leg.points.slice(1) : leg.points));
    out.length_m += leg.length_m;
    out.ascent_m += leg.ascent_m;
    out.descent_m += leg.descent_m;
    out.hours += leg.hours;
    out.max_slope_deg = Math.max(out.max_slope_deg, leg.max_slope_deg);
  }
  return out;
}

// Mark cells within `radius` cells of a path (to push an alternative away from it).
export function corridor(planner, cells, radius = 6) {
  const { W, H } = planner;
  const out = new Uint8Array(W * H);
  for (const i of cells) {
    const c0 = i % W;
    const r0 = (i / W) | 0;
    for (let r = r0 - radius; r <= r0 + radius; r++)
      for (let c = c0 - radius; c <= c0 + radius; c++)
        if (r >= 0 && r < H && c >= 0 && c < W) out[r * W + c] = 1;
  }
  return out;
}

// Share of path a's cells that lie in b's corridor.
export function overlap(planner, a, b) {
  const corr = corridor(planner, b.cells, 3);
  let n = 0;
  for (const i of a.cells) if (corr[i]) n++;
  return n / a.cells.length;
}

function smooth(pts, passes = 2) {
  let p = pts;
  for (let s = 0; s < passes; s++) {
    p = p.map((q, i) => {
      if (i === 0 || i === p.length - 1) return q;
      const a = p[i - 1];
      const b = p[i + 1];
      return { x: (a.x + 2 * q.x + b.x) / 4, z: (a.z + 2 * q.z + b.z) / 4, y: q.y };
    });
  }
  return p;
}

class MinHeap {
  constructor(cap) {
    this.ids = new Int32Array(cap);
    this.keys = new Float32Array(cap);
    this.size = 0;
  }
  push(id, key) {
    if (this.size === this.ids.length) {
      const ids = new Int32Array(this.size * 2); ids.set(this.ids); this.ids = ids;
      const keys = new Float32Array(this.size * 2); keys.set(this.keys); this.keys = keys;
    }
    let i = this.size++;
    const { ids, keys } = this;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (keys[p] <= key) break;
      ids[i] = ids[p]; keys[i] = keys[p]; i = p;
    }
    ids[i] = id; keys[i] = key;
  }
  pop() {
    const { ids, keys } = this;
    const top = ids[0];
    const lastId = ids[--this.size];
    const lastKey = keys[this.size];
    let i = 0;
    for (;;) {
      let c = 2 * i + 1;
      if (c >= this.size) break;
      if (c + 1 < this.size && keys[c + 1] < keys[c]) c++;
      if (keys[c] >= lastKey) break;
      ids[i] = ids[c]; keys[i] = keys[c]; i = c;
    }
    ids[i] = lastId; keys[i] = lastKey;
    return top;
  }
}
