// Buildings: OpenStreetMap footprints (public/data/buildings.json: ring in LV95, base_m, height_m) pushed up into
// houses and merged into one mesh. Most get a ridged roof along their long side. Roofs take their colour from the
// aerial photo (it already shows each roof), walls are plaster and timber with rows of windows. They stand on the ground as drawn, with the walls reaching a little
// below it so a slope never shows a gap. Read from the bundle, nothing from the network.
import * as THREE from 'three';

const vertexShader = /* glsl */ `
  attribute vec3 aInfo; // along the wall (m), height above the foot (m), tone 0..1; x < 0 marks a roof
  varying vec3 vN;
  varying vec3 vInfo;
  varying vec2 vUv;
  varying float vDist;
  uniform vec4 uMap; // the whole map: half width, half depth, width, depth
  void main() {
    vN = normal;
    vInfo = aInfo;
    vUv = vec2((position.x + uMap.x) / uMap.z, 1.0 - (position.z + uMap.y) / uMap.w);
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vDist = -mv.z;
    gl_Position = projectionMatrix * mv;
  }
`;

const fragmentShader = /* glsl */ `
  uniform sampler2D uSat;
  uniform vec3 uSun, uFog;
  uniform float uFogNear, uFogFar, uTopoMix;
  varying vec3 vN;
  varying vec3 vInfo;
  varying vec2 vUv;
  varying float vDist;
  void main() {
    vec3 n = normalize(vN);
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    vec3 col;
    if (vInfo.x < 0.0) {
      col = texture2D(uSat, vUv).rgb * 1.05; // the roof as photographed
    } else {
      // A Valais house: a pale plastered ground floor, sun-darkened timber above it (some all plaster), planks,
      // and a small window with a light frame in every 2.8 m by 2.9 m of wall.
      vec3 plaster = vec3(0.8, 0.77, 0.7) * (0.9 + 0.14 * fract(vInfo.z * 7.3));
      vec3 timber = mix(vec3(0.3, 0.2, 0.13), vec3(0.45, 0.32, 0.21), fract(vInfo.z * 3.7));
      timber *= 0.9 + 0.1 * step(0.5, fract(vInfo.y / 0.22)); // planks
      float upper = smoothstep(2.7, 2.9, vInfo.y) * step(vInfo.z, 0.72);
      col = mix(plaster, timber, upper);
      vec2 cell = vec2(fract(vInfo.x / 2.8), fract((vInfo.y - 0.2) / 2.9));
      vec2 fw = fwidth(vec2(vInfo.x / 2.8, vInfo.y / 2.9));
      float tiny = 1.0 - smoothstep(0.2, 0.5, max(fw.x, fw.y)); // too small to see: plain wall
      float frame = smoothstep(0.3, 0.32, cell.x) * (1.0 - smoothstep(0.7, 0.72, cell.x)) * smoothstep(0.36, 0.38, cell.y) * (1.0 - smoothstep(0.78, 0.8, cell.y));
      float glass = smoothstep(0.34, 0.36, cell.x) * (1.0 - smoothstep(0.66, 0.68, cell.x)) * smoothstep(0.4, 0.42, cell.y) * (1.0 - smoothstep(0.74, 0.76, cell.y));
      col = mix(col, vec3(0.86, 0.84, 0.8), frame * tiny);
      col = mix(col, vec3(0.15, 0.19, 0.24), glass * tiny);
    }
    col = mix(col, vec3(0.42, 0.42, 0.41), uTopoMix * 0.8); // on the topo map: plain grey blocks
    col *= 0.6 + 0.55 * lambert;
    float f = smoothstep(uFogNear, uFogFar, vDist);
    gl_FragColor = vec4(mix(clamp(col, 0.0, 1.0), uFog, f * 0.8), 1.0);
  }
`;

export class Buildings {
  constructor({ geo, scene, base, invalidate }) {
    Object.assign(this, { geo, scene, base, invalidate });
    this.count = 0;
  }

  async init(url = 'data/buildings.json') {
    let list;
    try {
      list = (await (await fetch(url)).json()).buildings;
      if (!list?.length) throw new Error('empty');
    } catch (e) {
      console.warn('[summit] no buildings:', e.message);
      return false;
    }
    const { geo } = this;
    const pos = [];
    const nor = [];
    const info = [];
    const idx = [];
    const push = (x, y, z, nx, ny, nz, a, b, c) => { pos.push(x, y, z); nor.push(nx, ny, nz); info.push(a, b, c); return pos.length / 3 - 1; };
    // Which outlines become houses. The outlines are real mapped buildings (OpenStreetMap), but the data also holds
    // sheds, shelters, pylon bases and other small structures, and it has no measured heights. So: only buildings of
    // 30 m2 or more that are not an outbuilding; a wall height that fits the footprint (no towers on a small
    // base); and outlines that touch count as one building, with one wall height and one colour, not a stack of bits.
    const SKIP = new Set(['roof', 'shed', 'garage', 'garages', 'carport', 'farm_auxiliary', 'greenhouse', 'ruins', 'construction', 'toilets', 'kiosk', 'hut_ruins', 'bunker', 'collapsed']);
    const houses = [];
    for (const b of list) {
      let ring = b.ring.map(([e, n]) => geo.lv95ToScene(e, n));
      if (ring.length > 3 && ring[0].x === ring[ring.length - 1].x && ring[0].z === ring[ring.length - 1].z) ring = ring.slice(0, -1);
      if (ring.length < 3 || !ring.every((p) => geo.inside(p.x, p.z))) continue;
      if (SKIP.has(b.kind)) continue;
      const area = Math.abs(THREE.ShapeUtils.area(ring.map((p) => new THREE.Vector2(p.x, p.z))));
      if (area < 30) continue;
      let lo = Infinity;
      let hi = -Infinity;
      for (const p of ring) { const g = geo.heightAt(p.x, p.z); lo = Math.min(lo, g); hi = Math.max(hi, g); }
      // The height that came with the outline has the drop of the ground under it added in: take that out again.
      const tagged = (b.height_m || 7) - (hi - lo);
      const h = Math.max(3, Math.min(tagged, 2.2 + 0.55 * Math.sqrt(area)));
      houses.push({ ring, area, lo, hi, h, group: houses.length });
    }
    // Outlines that share a corner (within a metre) are one building.
    const find = (k) => { while (houses[k].group !== k) k = houses[k].group = houses[houses[k].group].group; return k; };
    const corner = new Map();
    houses.forEach((hs, k) => {
      for (const p of hs.ring) {
        const key = `${Math.round(p.x)}_${Math.round(p.z)}`;
        const other = corner.get(key);
        if (other == null) corner.set(key, k);
        else if (find(other) !== find(k)) houses[find(k)].group = find(other);
      }
    });
    const groups = new Map();
    houses.forEach((hs, k) => {
      const g = find(k);
      const t = groups.get(g) || { area: 0, top: 0, lo: Infinity };
      t.area += hs.area;
      t.top += (hs.hi + hs.h) * hs.area;
      t.lo = Math.min(t.lo, hs.lo);
      groups.set(g, t);
    });
    for (let k = 0; k < houses.length; k++) {
      const { ring, lo, hi, h } = houses[k];
      const g = groups.get(find(k));
      // One eave line for the whole building, unless the ground steps so much that a part would tower or drown.
      const shared = g.top / g.area;
      const top = shared - hi >= 3 && shared - lo <= 20 ? shared : hi + h;
      const foot = lo;
      const bottom = lo - 3;
      const lead = houses[find(k)].ring[0];
      const tone = (Math.abs(Math.sin(lead.x * 12.9898 + lead.z * 78.233) * 43758.5453)) % 1;
      // Roof: a ridge along the house's long side (taken from its longest wall) where the outline allows it, which
      // is nearly every house; wide halls and odd shapes keep a flat roof.
      let L = 0;
      let ux = 1;
      let uz = 0;
      for (let i = 0; i < ring.length; i++) {
        const p = ring[i];
        const q = ring[(i + 1) % ring.length];
        const l = Math.hypot(q.x - p.x, q.z - p.z);
        if (l > L) { L = l; ux = (q.x - p.x) / l; uz = (q.z - p.z) / l; }
      }
      const across = (p) => -p.x * uz + p.z * ux; // distance from a line along the long side
      let d0 = Infinity;
      let d1 = -Infinity;
      for (const p of ring) { const d = across(p); d0 = Math.min(d0, d); d1 = Math.max(d1, d); }
      const mid = (d0 + d1) / 2;
      const hw = (d1 - d0) / 2;
      let rise = hw >= 1.5 && hw <= 9 && top - foot < 22 ? Math.min(hw * 0.55, 4.5) : 0;
      // The outline with the two points where the ridge meets it.
      let out = [];
      const cuts = [];
      if (rise) {
        for (let i = 0; i < ring.length; i++) {
          const p = ring[i];
          const q = ring[(i + 1) % ring.length];
          out.push(p);
          const a = across(p) - mid;
          const c = across(q) - mid;
          if ((a < 0) !== (c < 0)) {
            const t = a / (a - c);
            cuts.push(out.length);
            out.push({ x: p.x + (q.x - p.x) * t, z: p.z + (q.z - p.z) * t });
          }
        }
        if (cuts.length !== 2) { rise = 0; out = ring; }
      } else out = ring;
      const roofY = (p) => top + rise * Math.max(0, 1 - Math.abs(across(p) - mid) / hw);
      const halves = rise ? [out.slice(cuts[0], cuts[1] + 1), [...out.slice(cuts[1]), ...out.slice(0, cuts[0] + 1)]] : [out];
      for (const half of halves) {
        if (half.length < 3) continue;
        const tris = THREE.ShapeUtils.triangulateShape(half.map((p) => new THREE.Vector2(p.x, p.z)), []);
        for (const t of tris) {
          const [A, B, C] = t.map((k) => ({ x: half[k].x, y: roofY(half[k]), z: half[k].z }));
          let nx = (B.y - A.y) * (C.z - A.z) - (B.z - A.z) * (C.y - A.y);
          let ny = (B.z - A.z) * (C.x - A.x) - (B.x - A.x) * (C.z - A.z);
          let nz = (B.x - A.x) * (C.y - A.y) - (B.y - A.y) * (C.x - A.x);
          const nl = Math.hypot(nx, ny, nz) || 1;
          const sgn = ny < 0 ? -1 : 1;
          nx = (nx / nl) * sgn; ny = (ny / nl) * sgn; nz = (nz / nl) * sgn;
          idx.push(push(A.x, A.y, A.z, nx, ny, nz, -1, 0, tone), push(B.x, B.y, B.z, nx, ny, nz, -1, 0, tone), push(C.x, C.y, C.z, nx, ny, nz, -1, 0, tone));
        }
      }
      // Walls: one piece per edge, facing out, up to the roof (so a gable end comes to a point). Rings run
      // counter-clockwise seen from above (east right, north up).
      const ccw = THREE.ShapeUtils.area(out.map((p) => new THREE.Vector2(p.x, p.z))) < 0; // in x / z (z = south) the sign flips
      let run = 0;
      for (let i = 0; i < out.length; i++) {
        const p = out[i];
        const q = out[(i + 1) % out.length];
        const dx = q.x - p.x;
        const dz = q.z - p.z;
        const len = Math.hypot(dx, dz);
        if (len < 0.05) continue;
        const s = ccw ? 1 : -1;
        const nx = (-dz / len) * s;
        const nz = (dx / len) * s;
        const yp = roofY(p);
        const yq = roofY(q);
        const a = push(p.x, bottom, p.z, nx, 0, nz, run, 0, tone);
        const c = push(q.x, bottom, q.z, nx, 0, nz, run + len, 0, tone);
        const d = push(q.x, yq, q.z, nx, 0, nz, run + len, yq - bottom, tone);
        const e = push(p.x, yp, p.z, nx, 0, nz, run, yp - bottom, tone);
        idx.push(a, c, d, a, d, e);
        run += len;
      }
      this.count++;
    }
    if (!this.count) return false;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute('aInfo', new THREE.Float32BufferAttribute(info, 3));
    g.setIndex(idx);
    g.computeBoundingSphere();
    const u = this.base.material.uniforms; // the photo, the sun, the fog and the topo fade are the map's own
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({
      vertexShader, fragmentShader, side: THREE.DoubleSide,
      uniforms: {
        uSat: u.uSat, uSun: u.uSun, uFog: u.uFog, uFogNear: u.uFogNear, uFogFar: u.uFogFar, uTopoMix: u.uTopoMix,
        uMap: { value: new THREE.Vector4(geo.sizeX / 2, geo.sizeZ / 2, geo.sizeX, geo.sizeZ) },
      },
    }));
    this.mesh.name = 'buildings';
    this.triangles = idx.length / 3;
    this.scene.add(this.mesh);
    this.invalidate();
    return true;
  }
}
