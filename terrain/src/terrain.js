// Terrain mesh + one shader that blends the base map (satellite / topo) with the overlays.
import * as THREE from 'three';
import { buildAvalancheTextures } from './avalanche.js';

const loader = new THREE.TextureLoader();

function loadTex(url) {
  return new Promise((resolve, reject) => {
    loader.load(
      url,
      (t) => {
        t.anisotropy = 4;
        t.generateMipmaps = true;
        t.minFilter = THREE.LinearMipmapLinearFilter;
        resolve(t);
      },
      undefined,
      () => reject(new Error('could not load ' + url)),
    );
  });
}

const EMPTY = new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1);
EMPTY.needsUpdate = true;

const vertexShader = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying float vDist;
  varying float vElev;
  varying vec2 vXZ;
  void main() {
    vUv = uv;
    vXZ = position.xz;
    vNormal = normal;
    vElev = position.y;
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vDist = -mv.z;
    gl_Position = projectionMatrix * mv;
  }
`;

// Textures are sampled and written as raw sRGB values (no colour-space chunks), which keeps the photo colours.
const fragmentShader = /* glsl */ `
  uniform sampler2D uSat, uTopo, uSlope, uTrails, uSki, uAval, uAvalCore;
  uniform float uTopoMix, uSlopeOp, uRoutesOp, uAvalOp, uContourOp;
  uniform vec2 uSweepC;
  uniform float uSlopeR, uRoutesR, uAvalR, uRingR, uRingOp;
  uniform vec3 uSun;
  uniform vec3 uFog;
  uniform float uFogNear, uFogFar;
  varying vec2 vUv;
  varying vec3 vNormal;
  varying float vDist;
  varying float vElev;
  varying vec2 vXZ;

  vec3 over(vec3 c, vec4 o, float op) { return mix(c, o.rgb, clamp(o.a * op, 0.0, 1.0)); }

  // Anti-aliased contour line every "interval" metres, "width" px wide; fades out where lines would crowd.
  float contour(float interval, float width) {
    float f = vElev / interval;
    float df = fwidth(f);
    float d = abs(fract(f - 0.5) - 0.5) / max(df, 1e-5);
    float line = 1.0 - smoothstep(width - 0.6, width + 0.6, d);
    return line * (1.0 - smoothstep(0.18, 0.4, df));
  }

  // A layer that was just switched on spreads out from uSweepC: 1 inside its radius, 0 outside.
  float reveal(float r, float d) { return 1.0 - smoothstep(r - 260.0, r, d); }

  void main() {
    vec3 n = normalize(vNormal);
    float sd = distance(vXZ, uSweepC);
    vec3 sat = texture2D(uSat, vUv).rgb;
    vec3 topo = texture2D(uTopo, vUv).rgb;
    vec3 col = mix(sat, topo, uTopoMix);
    // The orthophoto already has real shadows; add a soft hillshade so relief reads on the topo map too.
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    col *= mix(0.78 + 0.32 * lambert, 0.55 + 0.6 * lambert, uTopoMix);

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
    float c = max(contour(100.0, 0.45) * 0.42, contour(500.0, 0.75) * 0.85);
    col = mix(col, vec3(0.05, 0.07, 0.09), c * uContourOp * (1.0 - 0.8 * uTopoMix) * 0.55);

    // The sweep's leading edge: a thin ring in the accent colour, about two pixels wide at any zoom.
    float ring = 1.0 - smoothstep(0.7, 2.0, abs(sd - uRingR) / max(fwidth(sd), 1e-3));
    col = mix(col, vec3(0.5, 0.89, 1.0), ring * uRingOp);

    float f = smoothstep(uFogNear, uFogFar, vDist);
    col = mix(col, uFog, f * 0.85);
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
  g.computeVertexNormals();
  g.computeBoundingSphere();

  const uniforms = {
    uSat: { value: EMPTY }, uTopo: { value: EMPTY }, uSlope: { value: EMPTY }, uTrails: { value: EMPTY },
    uSki: { value: EMPTY }, uAval: { value: EMPTY }, uAvalCore: { value: EMPTY },
    uTopoMix: { value: 0 }, uSlopeOp: { value: 0 }, uRoutesOp: { value: 0 }, uAvalOp: { value: 0 }, uContourOp: { value: 0 },
    uSweepC: { value: new THREE.Vector2() }, uSlopeR: { value: 1e6 }, uRoutesR: { value: 1e6 }, uAvalR: { value: 1e6 },
    uRingR: { value: 0 }, uRingOp: { value: 0 },
    uSun: { value: new THREE.Vector3(-0.5, 0.8, -0.35) },
    uFog: { value: new THREE.Color(0xc9d6e3) },
    uFogNear: { value: 9000 }, uFogFar: { value: 42000 },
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
