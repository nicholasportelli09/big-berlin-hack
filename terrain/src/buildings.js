// Buildings, read from the bundle (nothing from the network), drawn as one mesh in one draw call.
// - First choice, data/houses/ (data/build_houses.py): swisstopo's real 3D buildings (swissBUILDINGS3D 3.0: true roof
//   shapes, heights and overhangs), baked into one mesh, with every roof textured from the aerial photo (an atlas of
//   SWISSIMAGE cut-outs, about 0.3 m a pixel, so roofs show their real colour, snow, skylights and chimneys).
// - Fallback, data/buildings.json: OpenStreetMap outlines pushed up into houses with estimated heights and a ridge
//   along the long side, roofs coloured from the map photo.
// Walls are drawn in the shader: a stone plinth, a plastered ground floor and timber above (or all plaster for big
// houses and chapels, stone for mountain huts), framed windows with a cross and shutters, rows per storey. Walls
// reach a little below the ground so a slope never shows a gap.
import * as THREE from 'three';
import { ktxLoader } from './detail.js';

const vertexShader = /* glsl */ `
  // Walls: along the wall (m), height above the floor (m), tone 0..1, wall length (m).
  // Roofs: u, v in the roof photo atlas (< 0: none, use the map photo), tone, -1. Eave boards: -, -, tone, -2.
  attribute vec4 aInfo;
  varying vec3 vN;
  varying vec4 vInfo;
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
  uniform sampler2D uSat, uRoofs;
  uniform float uHasRoofs;
  uniform vec3 uSun, uFog;
  uniform float uFogNear, uFogFar, uTopoMix;
  varying vec3 vN;
  varying vec4 vInfo; // see the vertex shader
  varying vec2 vUv;
  varying float vDist;
  float h1(float n) { return fract(sin(n * 91.345) * 47453.5453); }
  void main() {
    vec3 n = normalize(vN);
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    vec3 col;
    float sky = 1.0;
    if (vInfo.w > -1.5 && vInfo.w < 0.0) {
      // The roof as photographed from the air (the roof atlas, about 0.3 m a pixel; else the map photo).
      col = vInfo.x >= 0.0 && uHasRoofs > 0.5 ? texture2D(uRoofs, vInfo.xy).rgb : texture2D(uSat, vUv).rgb;
      col *= 1.06;
    } else if (vInfo.w < 0.0) {
      col = vec3(0.24, 0.17, 0.11); // timber eave board
    } else {
      float u = vInfo.x, y = vInfo.y, tone = vInfo.z, len = vInfo.w;
      vec2 fw = fwidth(vec2(u, y));
      float px = max(fw.x, fw.y); // metres per pixel here
      float fine = 1.0 - smoothstep(0.08, 0.25, px); // small details fade out with distance
      float mid = 1.0 - smoothstep(0.25, 0.7, px);
      // Style per building: chalet (stone base, plaster floor, timber above), plastered house, or stone hut.
      bool stone = tone > 0.93;
      bool allPlaster = tone > 0.62 && !stone;
      vec3 plaster = mix(vec3(0.86, 0.83, 0.76), vec3(0.88, 0.8, 0.64), h1(tone * 13.0)) * (0.92 + 0.08 * h1(floor(u * 0.5) + floor(y * 0.5) * 7.0));
      vec3 timber = mix(vec3(0.27, 0.17, 0.1), vec3(0.42, 0.28, 0.17), h1(tone * 31.0));
      float plank = fract(y / 0.2);
      timber *= 0.86 + 0.14 * smoothstep(0.0, 0.15, plank) * (1.0 - smoothstep(0.85, 1.0, plank)) * fine + 0.07 * (1.0 - fine);
      timber *= 0.94 + 0.12 * h1(floor(y / 0.2) * 3.1 + floor(u / 3.7)); // boards of different age
      vec2 blk = vec2(u / 0.55 + 0.5 * floor(y / 0.32), y / 0.32);
      float mortar = max(1.0 - smoothstep(0.0, 0.1, fract(blk.x)) , 1.0 - smoothstep(0.0, 0.12, fract(blk.y)));
      vec3 rock = mix(vec3(0.5, 0.49, 0.46), vec3(0.62, 0.6, 0.56), h1(floor(blk.x) + floor(blk.y) * 17.0));
      rock = mix(rock, vec3(0.36, 0.35, 0.33), mortar * fine * 0.8);
      float base = 1.0 - smoothstep(0.85, 0.9, y);  // stone plinth
      float upper = smoothstep(2.9, 3.0, y);         // the timber storeys start above the ground floor
      col = stone ? rock : mix(plaster, allPlaster ? plaster : timber, upper);
      col = mix(col, rock * 0.92, base * (stone ? 0.0 : 1.0));
      // Windows: rows every storey, spaced along each wall and kept off its corners.
      float spacing = mix(2.6, 3.4, h1(tone * 7.0));
      float nWin = floor((len - 1.2) / spacing);
      float off = (len - nWin * spacing) * 0.5;
      float cu = (u - off) / spacing;
      float storey = floor((y - 0.9) / 2.9);
      float cy = fract((y - 0.9) / 2.9);
      float inRow = step(0.0, cu) * step(cu, nWin) * step(0.0, storey);
      float fx = (fract(cu) - 0.5) * spacing; // metres from the window's centre
      float fy = (cy - 0.5) * 2.9;
      float ww = stone ? 0.45 : 0.6, wh = stone ? 0.6 : 0.72; // half width / half height
      float aa = max(px, 0.02);
      float win = (1.0 - smoothstep(ww - aa, ww + aa, abs(fx))) * (1.0 - smoothstep(wh - aa, wh + aa, abs(fy))) * inRow;
      float glassIn = (1.0 - smoothstep(ww - 0.09 - aa, ww - 0.09 + aa, abs(fx))) * (1.0 - smoothstep(wh - 0.09 - aa, wh - 0.09 + aa, abs(fy)));
      float bars = max(1.0 - smoothstep(0.03, 0.03 + aa, abs(fx)), 1.0 - smoothstep(0.03, 0.03 + aa, abs(fy + 0.15))) * fine;
      float shut = (smoothstep(ww - aa, ww + aa, abs(fx)) * (1.0 - smoothstep(ww + 0.55 - aa, ww + 0.55 + aa, abs(fx)))) * (1.0 - smoothstep(wh - aa, wh + aa, abs(fy))) * inRow;
      float slats = 0.85 + 0.15 * step(0.5, fract(fy / 0.09)) * fine;
      vec3 shutterCol = h1(tone * 5.0) > 0.5 ? vec3(0.22, 0.36, 0.24) : vec3(0.36, 0.2, 0.12);
      bool shutters = !stone && h1(tone * 3.0) > 0.25;
      if (shutters) col = mix(col, shutterCol * slats, shut * mid);
      vec3 glass = mix(vec3(0.1, 0.13, 0.17), vec3(0.32, 0.38, 0.44), smoothstep(-0.7, 0.7, fy) * 0.6);
      col = mix(col, vec3(0.9, 0.88, 0.83), win * mid);                // light frame
      col = mix(col, glass, win * glassIn * mid * (1.0 - bars * 0.85)); // glass with a cross
      col = mix(col, mix(vec3(0.62, 0.6, 0.56), col, 0.4), win * (1.0 - mid) * 0.5); // far: a hint of a window
      // Dark under the eaves and at the foot, lighter up the wall: cheap ambient occlusion.
      sky = 0.82 + 0.18 * smoothstep(0.0, 2.0, y);
    }
    col = mix(col, vec3(0.42, 0.42, 0.41), uTopoMix * 0.8); // on the topo map: plain grey blocks
    col *= (0.58 + 0.55 * lambert) * sky;
    float f = smoothstep(uFogNear, uFogFar, vDist);
    gl_FragColor = vec4(mix(clamp(col, 0.0, 1.0), uFog, f * 0.8), 1.0);
  }
`;

export class Buildings {
  constructor({ geo, renderer, scene, base, invalidate }) {
    Object.assign(this, { geo, renderer, scene, base, invalidate });
    this.count = 0;
    this.source = null; // 'swissBUILDINGS3D' or 'OpenStreetMap'
  }

  async init({ baked = true } = {}) {
    if (baked && (await this.loadBaked())) return true;
    return this.fromOutlines();
  }

  // The baked swissBUILDINGS3D mesh and its roof photo atlas (layout in data/houses/houses.json).
  async loadBaked(base = 'data/houses/') {
    const { geo } = this;
    let meta;
    let buf;
    try {
      meta = await (await fetch(base + 'houses.json')).json();
      const [ec, nc] = meta.scene_centre_lv95;
      if (Math.abs(ec - geo.ec) > 0.01 || Math.abs(nc - geo.nc) > 0.01) throw new Error('baked for another map');
      buf = await (await fetch(base + 'houses.bin')).arrayBuffer();
    } catch (e) {
      console.warn('[summit] no baked houses:', e.message);
      return false;
    }
    const L = meta.layout;
    const n = meta.vertices;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(buf, L.position[0], n * 3), 3));
    g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(buf, L.normal[0], n * 4), 4, true));
    g.setAttribute('aInfo', new THREE.BufferAttribute(new Float32Array(buf, L.data[0], n * 4), 4));
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(buf, L.index[0], meta.indices), 1));
    g.computeBoundingSphere();
    // Once on the GPU the arrays are not needed on the CPU (nothing raycasts the houses): free them.
    for (const a of [...Object.values(g.attributes), g.index]) a.onUpload(function () { this.array = null; });
    this.count = meta.houses;
    this.source = 'swissBUILDINGS3D';
    this.finish(g, meta.indices / 3);
    if (this.renderer && meta.atlas) {
      ktxLoader(this.renderer).loadAsync(base + meta.atlas).then((tex) => {
        tex.colorSpace = THREE.NoColorSpace; // raw sRGB values, like the map photo the rest of the shader uses
        tex.anisotropy = 4;
        tex.needsUpdate = true;
        const u = this.mesh.material.uniforms;
        u.uRoofs.value = tex;
        u.uHasRoofs.value = 1;
        this.invalidate();
      }).catch((e) => console.warn('[summit] no roof photos:', e.message));
    }
    return true;
  }

  async fromOutlines(url = 'data/buildings.json') {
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
    const push = (x, y, z, nx, ny, nz, i0, i1, i2, i3) => { pos.push(x, y, z); nor.push(nx, ny, nz); info.push(i0, i1, i2, i3); return pos.length / 3 - 1; };
    // Which outlines become houses. The outlines are real mapped buildings (OpenStreetMap), but the data also holds
    // sheds, shelters, pylon bases and other small structures, and it has no measured heights. So: only buildings of
    // 30 m2 or more that are not an outbuilding; a wall height that fits the footprint (no towers on a small
    // base); and outlines that touch count as one building, with one wall height and one colour, not a stack of bits.
    const SKIP = new Set(['roof', 'shed', 'garage', 'garages', 'carport', 'farm_auxiliary', 'greenhouse', 'ruins', 'construction', 'toilets', 'kiosk', 'hut_ruins', 'bunker', 'collapsed']);
    const STONE = new Set(['alpine_hut', 'hut', 'cabin', 'chapel', 'church']);
    const houses = [];
    list.forEach((b, k) => {
      let ring = b.ring.map(([e, n]) => geo.lv95ToScene(e, n));
      if (ring.length > 3 && ring[0].x === ring[ring.length - 1].x && ring[0].z === ring[ring.length - 1].z) ring = ring.slice(0, -1);
      if (ring.length < 3 || !ring.every((p) => geo.inside(p.x, p.z))) return;
      if (SKIP.has(b.kind)) return;
      const area = Math.abs(THREE.ShapeUtils.area(ring.map((p) => new THREE.Vector2(p.x, p.z))));
      if (area < 30) return;
      let lo = Infinity;
      let hi = -Infinity;
      for (const p of ring) { const g = geo.heightAt(p.x, p.z); lo = Math.min(lo, g); hi = Math.max(hi, g); }
      // The height that came with the outline has the drop of the ground under it added in: take that out again.
      const tagged = (b.height_m || 7) - (hi - lo);
      const h = Math.max(3, Math.min(tagged, 2.2 + 0.55 * Math.sqrt(area)));
      houses.push({ b, ring, area, lo, hi, h, group: houses.length });
    });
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
    const ccwOf = (r) => THREE.ShapeUtils.area(r.map((p) => new THREE.Vector2(p.x, p.z))) < 0; // x / z: z = south
    // The ring pushed out by d metres (corners mitred, capped on sharp ones): the roof overhangs the walls.
    const grow = (r, d) => {
      const s = ccwOf(r) ? 1 : -1;
      return r.map((p, i) => {
        const a = r[(i + r.length - 1) % r.length];
        const c = r[(i + 1) % r.length];
        let ax = p.x - a.x; let az = p.z - a.z; const al = Math.hypot(ax, az) || 1; ax /= al; az /= al;
        let cx = c.x - p.x; let cz = c.z - p.z; const cl = Math.hypot(cx, cz) || 1; cx /= cl; cz /= cl;
        // Outward normals of the two edges, then the mitre between them.
        const n1x = -az * s; const n1z = ax * s; const n2x = -cz * s; const n2z = cx * s;
        let mx = n1x + n2x; let mz = n1z + n2z; const ml = Math.hypot(mx, mz);
        if (ml < 1e-3) return { x: p.x + n1x * d, z: p.z + n1z * d };
        mx /= ml; mz /= ml;
        const k = Math.min(2, 1 / Math.max(0.5, mx * n1x + mz * n1z));
        return { x: p.x + mx * d * k, z: p.z + mz * d * k };
      });
    };
    for (let k = 0; k < houses.length; k++) {
      const { b, ring, lo, hi, h } = houses[k];
      const g = groups.get(find(k));
      // One eave line for the whole building, unless the ground steps so much that a part would tower or drown.
      const shared = g.top / g.area;
      const top = shared - hi >= 3 && shared - lo <= 20 ? shared : hi + h;
      const foot = lo;
      const bottom = lo - 3;
      const lead = houses[find(k)].ring[0];
      let tone = (Math.abs(Math.sin(lead.x * 12.9898 + lead.z * 78.233) * 43758.5453)) % 1;
      if (STONE.has(b.kind)) tone = b.kind === 'church' || b.kind === 'chapel' ? 0.8 : 0.97; // huts: stone walls
      if (b.kind === 'hotel' || b.kind === 'apartments' || h > 13) tone = Math.min(tone, 0.6) * 0.5 + (tone > 0.5 ? 0.63 : 0); // big houses: often all plaster
      // Roof: a ridge along the house's long side (taken from its longest wall), or the direction the roof photo
      // shows (b.ridge, degrees east of north) where the photo is clear; wide halls and odd shapes keep a flat roof.
      let L = 0;
      let ux = 1;
      let uz = 0;
      for (let i = 0; i < ring.length; i++) {
        const p = ring[i];
        const q = ring[(i + 1) % ring.length];
        const l = Math.hypot(q.x - p.x, q.z - p.z);
        if (l > L) { L = l; ux = (q.x - p.x) / l; uz = (q.z - p.z) / l; }
      }
      if (typeof b.ridge === 'number') { const r = (b.ridge * Math.PI) / 180; ux = Math.sin(r); uz = -Math.cos(r); }
      const across = (p) => -p.x * uz + p.z * ux; // distance from a line along the ridge
      let d0 = Infinity;
      let d1 = -Infinity;
      for (const p of ring) { const d = across(p); d0 = Math.min(d0, d); d1 = Math.max(d1, d); }
      const mid = (d0 + d1) / 2;
      const hw = (d1 - d0) / 2;
      let rise = b.ridge !== 'flat' && hw >= 1.5 && hw <= 9 && top - foot < 22 ? Math.min(hw * 0.55, 4.5) : 0;
      // A ring with the two points where the ridge line crosses it (or null if it crosses more often).
      const withCuts = (r) => {
        const out = [];
        const cuts = [];
        for (let i = 0; i < r.length; i++) {
          const p = r[i];
          const q = r[(i + 1) % r.length];
          out.push(p);
          const a = across(p) - mid;
          const c = across(q) - mid;
          if ((a < 0) !== (c < 0)) {
            const t = a / (a - c);
            cuts.push(out.length);
            out.push({ x: p.x + (q.x - p.x) * t, z: p.z + (q.z - p.z) * t });
          }
        }
        return cuts.length === 2 ? { out, cuts } : null;
      };
      const eave = rise ? 0.7 : 0.25;
      let wall = ring;
      let roof = grow(ring, eave);
      let roofCuts = null;
      if (rise) {
        const w = withCuts(ring);
        const r = withCuts(roof);
        if (w && r) { wall = w.out; roof = r.out; roofCuts = r.cuts; } else rise = 0;
      }
      const roofY = (p) => top + rise * (1 - Math.abs(across(p) - mid) / hw);
      // Roof photo: b.roof = [e0, n0, e1, n1, u0, v0, u1, v1], the outline's box in the atlas (v down from the top).
      const rp = b.roof;
      const roofUv = (p) => {
        if (!rp || !this.atlas) return [-1, -1];
        const [e, n] = geo.sceneToLv95(p.x, p.z);
        return [rp[4] + ((e - rp[0]) / (rp[2] - rp[0])) * (rp[6] - rp[4]), rp[5] + ((rp[3] - n) / (rp[3] - rp[1])) * (rp[7] - rp[5])];
      };
      const halves = rise ? [roof.slice(roofCuts[0], roofCuts[1] + 1), [...roof.slice(roofCuts[1]), ...roof.slice(0, roofCuts[0] + 1)]] : [roof];
      for (const half of halves) {
        if (half.length < 3) continue;
        const tris = THREE.ShapeUtils.triangulateShape(half.map((p) => new THREE.Vector2(p.x, p.z)), []);
        for (const t of tris) {
          const [A, B, C] = t.map((j) => ({ x: half[j].x, y: roofY(half[j]), z: half[j].z, uv: roofUv(half[j]) }));
          let nx = (B.y - A.y) * (C.z - A.z) - (B.z - A.z) * (C.y - A.y);
          let ny = (B.z - A.z) * (C.x - A.x) - (B.x - A.x) * (C.z - A.z);
          let nz = (B.x - A.x) * (C.y - A.y) - (B.y - A.y) * (C.x - A.x);
          const nl = Math.hypot(nx, ny, nz) || 1;
          const sgn = ny < 0 ? -1 : 1;
          nx = (nx / nl) * sgn; ny = (ny / nl) * sgn; nz = (nz / nl) * sgn;
          for (const V of [A, B, C]) idx.push(push(V.x, V.y, V.z, nx, ny, nz, V.uv[0], V.uv[1], tone, -1));
        }
      }
      // Walls (and the eave board under the roof's edge): one piece per edge, facing out, up to the roof (so a
      // gable end comes to a point).
      const sides = (r, kindOf, low) => {
        const s = ccwOf(r) ? 1 : -1;
        for (let i = 0; i < r.length; i++) {
          const p = r[i];
          const q = r[(i + 1) % r.length];
          const dx = q.x - p.x;
          const dz = q.z - p.z;
          const len = Math.hypot(dx, dz);
          if (len < 0.05) continue;
          const nx = (-dz / len) * s;
          const nz = (dx / len) * s;
          const yp = roofY(p);
          const yq = roofY(q);
          const bp = low(yp);
          const bq = low(yq);
          const a = push(p.x, bp, p.z, nx, 0, nz, 0, bp - foot, tone, kindOf ? -2 : len);
          const c = push(q.x, bq, q.z, nx, 0, nz, len, bq - foot, tone, kindOf ? -2 : len);
          const d = push(q.x, yq, q.z, nx, 0, nz, len, yq - foot, tone, kindOf ? -2 : len);
          const e = push(p.x, yp, p.z, nx, 0, nz, 0, yp - foot, tone, kindOf ? -2 : len);
          idx.push(a, c, d, a, d, e);
        }
      };
      sides(wall, 0, () => bottom);
      sides(roof, 2, (y) => y - 0.22);
      this.count++;
    }
    if (!this.count) return false;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute('aInfo', new THREE.Float32BufferAttribute(info, 4));
    g.setIndex(idx);
    g.computeBoundingSphere();
    this.source = 'OpenStreetMap';
    this.finish(g, idx.length / 3);
    return true;
  }

  finish(g, triangles) {
    const { geo } = this;
    const u = this.base.material.uniforms; // the photo, the sun, the fog and the topo fade are the map's own
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({
      vertexShader, fragmentShader, side: THREE.DoubleSide,
      uniforms: {
        uRoofs: { value: null }, uHasRoofs: { value: 0 },
        uSat: u.uSat, uSun: u.uSun, uFog: u.uFog, uFogNear: u.uFogNear, uFogFar: u.uFogFar, uTopoMix: u.uTopoMix,
        uMap: { value: new THREE.Vector4(geo.sizeX / 2, geo.sizeZ / 2, geo.sizeX, geo.sizeZ) },
      },
    }));
    this.mesh.name = 'buildings';
    this.triangles = triangles;
    this.scene.add(this.mesh);
    this.invalidate();
  }
}
