// Coordinates: WGS84 <-> LV95 (swisstopo approximate formulas, ~1 m) and LV95 <-> scene.
// Scene: 1 unit = 1 m. x = east, y = up (elevation, m), z = south. Origin = bbox centre, elevation 0.

export function wgs84ToLv95(lat, lon) {
  const p = (lat * 3600 - 169028.66) / 10000;
  const l = (lon * 3600 - 26782.5) / 10000;
  const e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l ** 3;
  const n = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p ** 3;
  return [e, n];
}

export function lv95ToWgs84(e, n) {
  const y = (e - 2600000) / 1e6;
  const x = (n - 1200000) / 1e6;
  const l = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3;
  const p = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.014 * x ** 3;
  return [(p * 100) / 36, (l * 100) / 36]; // [lat, lon]
}

// Built once the terrain meta + heights are loaded.
export class Geo {
  constructor(meta, heights) {
    this.meta = meta;
    this.h = heights; // Float32Array, width x height, row 0 = north, metres
    const [e0, n0, e1, n1] = meta.bbox_lv95;
    Object.assign(this, { e0, n0, e1, n1, w: meta.width, hgt: meta.height, cell: meta.cell_m });
    this.ec = (e0 + e1) / 2;
    this.nc = (n0 + n1) / 2;
    this.sizeX = e1 - e0;
    this.sizeZ = n1 - n0;
  }

  lv95ToScene(e, n) {
    return { x: e - this.ec, z: this.nc - n };
  }
  sceneToLv95(x, z) {
    return [x + this.ec, this.nc - z];
  }
  latLonToScene(lat, lon) {
    const [e, n] = wgs84ToLv95(lat, lon);
    return this.lv95ToScene(e, n);
  }
  sceneToLatLon(x, z) {
    const [e, n] = this.sceneToLv95(x, z);
    return lv95ToWgs84(e, n);
  }
  inside(x, z) {
    return Math.abs(x) <= this.sizeX / 2 && Math.abs(z) <= this.sizeZ / 2;
  }

  // Bilinear elevation (m) at scene x/z. Grid cell centres are at (i + 0.5) * cell.
  heightAt(x, z) {
    const c = (x + this.sizeX / 2) / this.cell - 0.5;
    const r = (z + this.sizeZ / 2) / this.cell - 0.5;
    const c0 = Math.max(0, Math.min(this.w - 2, Math.floor(c)));
    const r0 = Math.max(0, Math.min(this.hgt - 2, Math.floor(r)));
    const fc = Math.max(0, Math.min(1, c - c0));
    const fr = Math.max(0, Math.min(1, r - r0));
    const i = r0 * this.w + c0;
    const h = this.h;
    const top = h[i] * (1 - fc) + h[i + 1] * fc;
    const bot = h[i + this.w] * (1 - fc) + h[i + this.w + 1] * fc;
    return top * (1 - fr) + bot * fr;
  }

  // Height of the map's own mesh at x/z: every `meshStride`-th post, two flat triangles per square (split from the
  // north-east to the south-west corner, as buildTerrainMesh does). Lines drawn on the map sit on this, not on
  // the finer grid the mesh only approximates.
  meshAt(x, z) {
    const s = this.meshStride || 1;
    const W = Math.floor((this.w - 1) / s);
    const H = Math.floor((this.hgt - 1) / s);
    const c = Math.max(0, Math.min(W - 1e-6, ((x + this.sizeX / 2) / this.cell - 0.5) / s));
    const r = Math.max(0, Math.min(H - 1e-6, ((z + this.sizeZ / 2) / this.cell - 0.5) / s));
    const c0 = Math.floor(c);
    const r0 = Math.floor(r);
    const u = c - c0;
    const v = r - r0;
    const at = (cc, rr) => this.h[rr * s * this.w + cc * s];
    const a = at(c0, r0);
    const b = at(c0 + 1, r0);
    const d = at(c0, r0 + 1);
    const e = at(c0 + 1, r0 + 1);
    return u + v <= 1 ? a + u * (b - a) + v * (d - a) : e + (1 - u) * (d - e) + (1 - v) * (b - e);
  }

  // The ground as drawn: the 2 m detail grid where one of its tiles is on screen (set by main.js), else the 10 m grid.
  groundAt(x, z) {
    return this.fine?.(x, z) ?? this.heightAt(x, z);
  }

  // Slope (deg) and aspect (deg, 0 = N, clockwise) from a central difference over `d` metres.
  slopeAspectAt(x, z, d = 30) {
    const dzdx = (this.heightAt(x + d, z) - this.heightAt(x - d, z)) / (2 * d); // east
    const dzdn = (this.heightAt(x, z - d) - this.heightAt(x, z + d)) / (2 * d); // north
    const slope = (Math.atan(Math.hypot(dzdx, dzdn)) * 180) / Math.PI;
    // Aspect = direction the slope faces = downhill direction.
    let aspect = (Math.atan2(-dzdx, -dzdn) * 180) / Math.PI;
    if (aspect < 0) aspect += 360;
    return { slope, aspect };
  }
}

export const ASPECTS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
export const ASPECT_WORDS = {
  N: 'north', NE: 'north-east', E: 'east', SE: 'south-east', S: 'south', SW: 'south-west', W: 'west', NW: 'north-west',
};
export function aspectName(deg) {
  return ASPECTS[Math.round(deg / 45) % 8];
}

export async function loadTerrain(base = 'data/') {
  const meta = await (await fetch(base + 'terrain.json')).json();
  const buf = await (await fetch(base + 'heightmap_u16.bin')).arrayBuffer();
  const u16 = new Uint16Array(buf);
  const scale = (meta.max_m - meta.min_m) / 65535;
  const heights = new Float32Array(u16.length);
  for (let i = 0; i < u16.length; i++) heights[i] = meta.min_m + u16[i] * scale;
  return new Geo(meta, heights);
}
