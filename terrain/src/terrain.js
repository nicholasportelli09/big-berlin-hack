// Terrain mesh + one shader that blends the base map (satellite / topo) with the overlays.
import * as THREE from 'three';
import { buildAvalancheTextures } from './avalanche.js';

const loader = new THREE.TextureLoader();

function loadTex(url) {
  return new Promise((resolve, reject) => {
    loader.load(
      url,
      (t) => {
        t.anisotropy = 8;
        t.generateMipmaps = true;
        t.minFilter = THREE.LinearMipmapLinearFilter;
        resolve(t);
      },
      undefined,
      () => reject(new Error('could not load ' + url)),
    );
  });
}

// Relief texture from the full 10 m grid: rgb = surface normal, a = curvature (ridges above 0.5, gullies below).
// The mesh itself is 20 m, so this is what gives rock bands, ridges and gullies their definition.
export function buildReliefTexture(geo) {
  const { w, hgt: H, h, cell } = geo;
  const data = new Uint8Array(w * H * 4);
  const at = (c, r) => h[Math.max(0, Math.min(H - 1, r)) * w + Math.max(0, Math.min(w - 1, c))];
  for (let r = 0; r < H; r++) {
    const o = (H - 1 - r) * w * 4; // texture row 0 is the south edge
    for (let c = 0; c < w; c++) {
      const e = h[r * w + c];
      const dx = (at(c + 1, r) - at(c - 1, r)) / (2 * cell);
      const dz = (at(c, r + 1) - at(c, r - 1)) / (2 * cell);
      const inv = 1 / Math.hypot(dx, 1, dz);
      // Two scales: 20 m picks out rock bands, 60 m the ridges and valleys.
      const fine = e - (at(c - 2, r) + at(c + 2, r) + at(c, r - 2) + at(c, r + 2)) / 4;
      const wide = e - (at(c - 6, r) + at(c + 6, r) + at(c, r - 6) + at(c, r + 6)) / 4;
      const curv = Math.max(-1, Math.min(1, fine / 14 + wide / 55));
      const i = o + c * 4;
      data[i] = (-dx * inv * 0.5 + 0.5) * 255;
      data[i + 1] = (inv * 0.5 + 0.5) * 255;
      data[i + 2] = (-dz * inv * 0.5 + 0.5) * 255;
      data[i + 3] = (curv * 0.5 + 0.5) * 255;
    }
  }
  const t = new THREE.DataTexture(data, w, H, THREE.RGBAFormat);
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

const EMPTY = new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1);
EMPTY.needsUpdate = true;

// DETAIL: a 1 km tile of the 2 m patch (src/detail.js). Its vertices are a shared grid (aGrid = column, row from the
// north-west corner; aSkirt = 1 on the rim that hangs down to hide cracks) plus one height per vertex.
export const vertexShader = /* glsl */ `
  varying vec2 vUv;
  varying float vDist;
  varying float vElev;
  varying vec2 vXZ;
  #ifdef DETAIL
    attribute vec2 aGrid;
    attribute float aSkirt;
    attribute float aH;
    uniform vec4 uTile;    // x of the west edge, z of the north edge, metres per post, posts per side - 1
    uniform vec2 uHRange;  // lowest height, span
    uniform vec4 uMap;     // the whole map: half width, half depth, width, depth
    varying vec2 vG;       // 0..1 across the tile, from its north-west corner
  #endif
  void main() {
    #ifdef DETAIL
      vec3 p = vec3(uTile.x + aGrid.x * uTile.z, uHRange.x + aH * uHRange.y, uTile.y + aGrid.y * uTile.z);
      vG = aGrid / uTile.w;
      vUv = vec2((p.x + uMap.x) / uMap.z, 1.0 - (p.z + uMap.y) / uMap.w);
      vElev = p.y;
      p.y -= aSkirt * 6.0;
    #else
      vec3 p = position;
      vUv = uv;
      vElev = p.y;
    #endif
    vXZ = p.xz;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vDist = -mv.z;
    gl_Position = projectionMatrix * mv;
  }
`;

// Textures are sampled and written as raw sRGB values (no colour-space chunks), which keeps the photo colours.
export const fragmentShader = /* glsl */ `
  uniform sampler2D uSat, uTopo, uSlope, uTrails, uSki, uAval, uAvalCore, uRelief;
  uniform float uTopoMix, uSlopeOp, uRoutesOp, uAvalOp, uContourOp;
  uniform vec2 uSweepC;
  uniform float uSlopeR, uRoutesR, uAvalR, uRingR, uRingOp;
  uniform vec3 uSun;
  uniform vec3 uFog;
  uniform float uFogNear, uFogFar;
  varying vec2 vUv;
  varying float vDist;
  varying float vElev;
  varying vec2 vXZ;
  #ifdef DETAIL
    uniform sampler2D uPhoto, uRel;  // the tile's 0.5 m photo; rgb = 2 m surface normal, a = baked ambient occlusion
    uniform vec4 uPhotoST;           // scale and offset into the photo (a quarter tile for the 0.24 m photos)
    uniform float uPosts;
    varying vec2 vG;
  #else
    uniform sampler2D uHoleMask;     // one texel per detail tile: 1 where that tile is drawn instead of this mesh
    uniform vec4 uHoleBox;           // the detail patch: x of the west edge, z of the north edge, width, depth
    uniform float uHoleOn;
    float holeAt(vec2 xz) { return texture2D(uHoleMask, (xz - uHoleBox.xy) / uHoleBox.zw).r; }
  #endif

  vec3 over(vec3 c, vec4 o, float op) { return mix(c, o.rgb, clamp(o.a * op, 0.0, 1.0)); }

  // Anti-aliased contour line every "interval" metres, "width" px wide; fades out where lines would crowd.
  float contour(float interval, float width) {
    float f = vElev / interval;
    float df = fwidth(f);
    float d = abs(fract(f - 0.5) - 0.5) / max(df, 1e-5);
    float line = 1.0 - smoothstep(width - 0.6, width + 0.6, d);
    return line * (1.0 - smoothstep(0.18, 0.4, df));
  }

  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float grain(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
  }

  // Grain around zero that fades to nothing where one cell of it is smaller than about a pixel.
  float fgrain(vec2 p) {
    float w = max(length(dFdx(p)), length(dFdy(p)));
    return (grain(p) - 0.5) * (1.0 - smoothstep(0.3, 0.9, w));
  }

  // A layer that was just switched on spreads out from uSweepC: 1 inside its radius, 0 outside.
  float reveal(float r, float d) { return 1.0 - smoothstep(r - 260.0, r, d); }

  void main() {
    vec4 rel = texture2D(uRelief, vUv);
    float curv = rel.a * 2.0 - 1.0;
    float sd = distance(vXZ, uSweepC);
    #ifdef DETAIL
      vec4 fine = texture2D(uRel, (vG * uPosts + 0.5) / (uPosts + 1.0));
      vec3 n = normalize(fine.xyz * 2.0 - 1.0);
      vec2 puv = vG * uPhotoST.xy + uPhotoST.zw;
      vec3 sat = texture2D(uPhoto, puv, -0.5).rgb;
      sat += (sat - texture2D(uPhoto, puv, 2.0).rgb) * 0.3;
    #else
      // Where a detail tile is drawn this mesh steps aside, except for a 4 m rim that closes the seam.
      if (uHoleOn > 0.5) {
        vec2 hb = (vXZ - uHoleBox.xy) / uHoleBox.zw;
        if (hb.x > 0.0 && hb.x < 1.0 && hb.y > 0.0 && hb.y < 1.0) {
          float m = min(min(holeAt(vXZ + vec2(4.0, 0.0)), holeAt(vXZ - vec2(4.0, 0.0))), min(holeAt(vXZ + vec2(0.0, 4.0)), holeAt(vXZ - vec2(0.0, 4.0))));
          if (m > 0.5) discard;
        }
      }
      vec3 n = normalize(rel.xyz * 2.0 - 1.0);
      // Unsharp mask from the mip chain: the photo minus a blurred copy of itself, added back.
      vec3 sat = texture2D(uSat, vUv, -0.5).rgb;
      sat += (sat - texture2D(uSat, vUv, 2.0).rgb) * 0.55;
    #endif
    vec3 topo = texture2D(uTopo, vUv, -0.5).rgb;
    vec3 col = mix(sat, topo, uTopoMix);
    // The orthophoto has its own shadows; a hillshade from the 10 m normals makes the relief read at any zoom.
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    col *= mix(0.66 + 0.5 * lambert, 0.5 + 0.68 * lambert, uTopoMix);
    // Ridges a little lighter, gullies and the foot of rock bands darker.
    col *= 1.0 + curv * mix(0.55, 0.3, uTopoMix);
    // A touch more contrast and colour.
    col = (col - 0.5) * 1.1 + 0.5;
    col = mix(vec3(dot(col, vec3(0.299, 0.587, 0.114))), col, 1.12);
    #ifdef DETAIL
      col *= mix(1.0, fine.a, 0.5 * (1.0 - uTopoMix));
    #endif
    col = clamp(col, 0.0, 1.0);

    #ifdef DETAIL
      // Right at the feet even the 0.25 m photo runs out. Grain in five sizes, from stones to grit; each size fades
      // out by itself where it would be smaller than a pixel, so it never shimmers.
      if (vDist < 400.0 && uTopoMix < 0.99) {
        float g = fgrain(vXZ * 0.4) * 0.16 + fgrain(vXZ * 1.6) * 0.26 + fgrain(vXZ * 6.0) * 0.36 + fgrain(vXZ * 24.0) * 0.38 + fgrain(vXZ * 80.0) * 0.3;
        col *= 1.0 + g * 0.34 * (1.0 - uTopoMix);
      }
    #else
      // Close up the 4.5 m photo turns to mush: a little grain keeps the ground reading as ground.
      float nearK = (1.0 - smoothstep(80.0, 800.0, vDist)) * (1.0 - uTopoMix);
      if (nearK > 0.0) {
        float g = grain(vXZ * 0.8) * 0.5 + grain(vXZ * 0.19) * 0.32 + grain(vXZ * 0.045) * 0.18;
        col *= 1.0 + (g - 0.5) * 0.34 * nearK;
      }
    #endif

    vec4 aval = texture2D(uAval, vUv);
    float ra = reveal(uAvalR, sd);
    col = over(col, aval, uAvalOp * 0.22 * ra);
    vec4 core = texture2D(uAvalCore, vUv);
    col = over(col, core, uAvalOp * 0.8 * ra);
    col = over(col, texture2D(uSlope, vUv), uSlopeOp * 0.85 * reveal(uSlopeR, sd));
    float rr = reveal(uRoutesR, sd);
    col = over(col, texture2D(uTrails, vUv), uRoutesOp * rr);
    col = over(col, texture2D(uSki, vUv), uRoutesOp * rr);

    // Contours: 100 m lines, heavier 500 m index lines. The topo map has its own, so they fade with it.
    // 20 m lines join in close up.
    float c = max(max(contour(100.0, 0.45) * 0.5, contour(500.0, 0.8) * 0.9), contour(20.0, 0.35) * 0.22);
    col = mix(col, vec3(0.03, 0.05, 0.07), c * uContourOp * (1.0 - 0.8 * uTopoMix) * 0.6);

    // The sweep's leading edge: a thin white ring, about two pixels wide at any zoom.
    float ring = 1.0 - smoothstep(0.7, 2.0, abs(sd - uRingR) / max(fwidth(sd), 1e-3));
    col = mix(col, vec3(1.0), ring * uRingOp);

    float f = smoothstep(uFogNear, uFogFar, vDist);
    col = mix(col, uFog, f * 0.8);
    gl_FragColor = vec4(col, 1.0);
  }
`;

export function buildTerrainMesh(geo, stride = 2) {
  const W = Math.floor((geo.w - 1) / stride) + 1;
  const H = Math.floor((geo.hgt - 1) / stride) + 1;
  const pos = new Float32Array(W * H * 3);
  const uv = new Float32Array(W * H * 2);
  const halfX = geo.sizeX / 2;
  const halfZ = geo.sizeZ / 2;
  for (let r = 0; r < H; r++) {
    for (let c = 0; c < W; c++) {
      const gi = r * stride * geo.w + c * stride;
      const i = r * W + c;
      const x = -halfX + (c * stride + 0.5) * geo.cell;
      const z = -halfZ + (r * stride + 0.5) * geo.cell;
      pos[i * 3] = x;
      pos[i * 3 + 1] = geo.h[gi];
      pos[i * 3 + 2] = z;
      uv[i * 2] = (x + halfX) / geo.sizeX;
      uv[i * 2 + 1] = 1 - (z + halfZ) / geo.sizeZ;
    }
  }
  const idx = new Uint32Array((W - 1) * (H - 1) * 6);
  let k = 0;
  for (let r = 0; r < H - 1; r++) {
    for (let c = 0; c < W - 1; c++) {
      const a = r * W + c;
      const b = a + 1;
      const d = a + W;
      const e = d + 1;
      idx[k++] = a; idx[k++] = d; idx[k++] = b;
      idx[k++] = b; idx[k++] = d; idx[k++] = e;
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.computeBoundingSphere();

  const uniforms = {
    uSat: { value: EMPTY }, uTopo: { value: EMPTY }, uSlope: { value: EMPTY }, uTrails: { value: EMPTY },
    uSki: { value: EMPTY }, uAval: { value: EMPTY }, uAvalCore: { value: EMPTY }, uRelief: { value: buildReliefTexture(geo) },
    uTopoMix: { value: 0 }, uSlopeOp: { value: 0 }, uRoutesOp: { value: 0 }, uAvalOp: { value: 0 }, uContourOp: { value: 0 },
    uSweepC: { value: new THREE.Vector2() }, uSlopeR: { value: 1e6 }, uRoutesR: { value: 1e6 }, uAvalR: { value: 1e6 },
    uRingR: { value: 0 }, uRingOp: { value: 0 },
    uSun: { value: new THREE.Vector3(-0.55, 0.62, -0.45) },
    uFog: { value: new THREE.Color(0xccdef0) },
    uFogNear: { value: 12000 }, uFogFar: { value: 46000 },
    uHoleMask: { value: EMPTY }, uHoleBox: { value: new THREE.Vector4(0, 0, 1, 1) }, uHoleOn: { value: 0 },
  };
  const mat = new THREE.ShaderMaterial({ uniforms, vertexShader, fragmentShader });
  const mesh = new THREE.Mesh(g, mat);
  mesh.name = 'terrain';
  return mesh;
}

// Layer state: each layer animates its opacity uniform toward its target.
export class Layers {
  constructor(mesh, geo, bulletin) {
    this.u = mesh.material.uniforms;
    this.geo = geo;
    this.bulletin = bulletin;
    this.target = { satellite: 1, topo: 0, slope: 0, routes: 0, avalanche: 0, contours: 1 };
    this.loaded = {};
    this.sweep = null; // { uni, t } while a layer spreads across the map
    this.sweepFrom = null; // () => { x, z }: where a sweep starts (main.js: the crosshair)
    this.reduced = false;
  }

  async init() {
    this.u.uSat.value = await loadTex('data/texture.jpg');
  }

  async ensure(layer) {
    if (this.loaded[layer]) return this.loaded[layer];
    const u = this.u;
    const jobs = {
      topo: async () => { u.uTopo.value = await loadTex('data/topo.jpg'); },
      slope: async () => { u.uSlope.value = await loadTex('data/slope.png'); },
      routes: async () => {
        const [t, s] = await Promise.all([loadTex('data/trails.png'), loadTex('data/skitouring.png')]);
        u.uTrails.value = t;
        u.uSki.value = s;
      },
      avalanche: async () => {
        const { regions, core } = await buildAvalancheTextures(this.geo, this.bulletin);
        u.uAval.value = regions;
        u.uAvalCore.value = core;
      },
      satellite: async () => {},
    };
    this.loaded[layer] = (jobs[layer] || (async () => {}))();
    return this.loaded[layer];
  }

  async set(layer, visible) {
    await this.ensure(layer);
    if (layer === 'satellite') {
      this.target.topo = visible ? 0 : 1;
      if (!visible) await this.ensure('topo');
    } else if (layer === 'topo') {
      this.target.topo = visible ? 1 : 0;
    } else {
      const was = this.target[layer];
      this.target[layer] = visible ? 1 : 0;
      if (visible && !was) this.startSweep(layer);
    }
  }

  // Overlays do not just appear: they spread out from where the user is looking, behind a thin ring.
  startSweep(layer) {
    const uni = { slope: this.u.uSlopeR, routes: this.u.uRoutesR, avalanche: this.u.uAvalR }[layer];
    if (!uni || this.reduced) return;
    if (this.sweep) this.sweep.uni.value = 1e6; // finish the one still running
    const c = this.sweepFrom?.() || { x: 0, z: 0 };
    this.u.uSweepC.value.set(c.x, c.z);
    uni.value = 0;
    this.sweep = { uni, t: 0, near: c.dist || 4000 }; // near = how far the camera is: the sweep paces itself to the view
  }

  isOn(layer) {
    if (layer === 'satellite') return this.target.topo < 0.5;
    return this.target[layer] > 0.5;
  }

  tick(dt) {
    const k = Math.min(1, dt * 4);
    let moving = false;
    const step = (uni, t) => {
      if (Math.abs(t - uni.value) < 0.002) { uni.value = t; return; }
      uni.value += (t - uni.value) * k;
      moving = true;
    };
    step(this.u.uTopoMix, this.target.topo);
    step(this.u.uSlopeOp, this.target.slope);
    step(this.u.uRoutesOp, this.target.routes);
    step(this.u.uAvalOp, this.target.avalanche);
    step(this.u.uContourOp, this.target.contours);
    if (this.sweep) {
      const sw = this.sweep;
      sw.t = Math.min(1, sw.t + dt / 2.6);
      // Steady across what is on screen, then racing off to the horizon.
      const r = sw.near * 0.6 * sw.t + 26000 * sw.t ** 5;
      sw.uni.value = sw.t >= 1 ? 1e6 : r;
      this.u.uRingR.value = r;
      this.u.uRingOp.value = 0.95 * Math.min(1, (1 - sw.t) * 3);
      if (sw.t >= 1) { this.sweep = null; this.u.uRingOp.value = 0; }
      moving = true;
    }
    return moving;
  }
}
