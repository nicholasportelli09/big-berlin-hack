// Terrain mesh from the real swissALTI3D grid, with a shader that draws the layers the tool calls switch on.
import * as THREE from 'three';

export const UNIT = 10;   // metres per world unit
export const BASE = 1400; // elevation (m) at y = 0
export const EXAG = 1.3;  // vertical exaggeration for the view only; slope and elevation maths undo it

// swisstopo's approximate WGS84 -> LV95 formulas (about 1 m accuracy)
export function wgs84ToLv95(lat, lon) {
  const p = (lat * 3600 - 169028.66) / 10000;
  const l = (lon * 3600 - 26782.5) / 10000;
  const e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l * l * l;
  const n = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p * p * p;
  return [e, n];
}

export async function decodeHeights(b64) {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint16Array(await new Response(stream).arrayBuffer());
}

const VERT = /* glsl */`
varying vec2 vUv; varying vec3 vWorld; varying vec3 vN;
void main() {
  vUv = uv; vN = normal;
  vec4 wp = modelMatrix * vec4(position, 1.0); vWorld = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}`;

const FRAG = /* glsl */`
uniform sampler2D uMap;
uniform float uTime, uReveal, uSlope, uSlopeR, uAval, uAvalR, uBeaconOn, uFog;
uniform vec2 uRevealC, uSlopeC, uAvalC;
uniform vec3 uBeacon, uSun, uFogCol;
uniform float uAspLo, uAspHi, uAvalMinM, uExag;
varying vec2 vUv; varying vec3 vWorld; varying vec3 vN;

float ring(float d, float r, float w) { return exp(-pow((d - r) / w, 2.0)); }
float sweepOn(float r) { return step(1.0, r) * (1.0 - step(4000.0, r)); }

vec4 slopeCol(float s) {
  vec3 c = s < 35.0 ? vec3(1.0, .82, .25) : s < 40.0 ? vec3(1.0, .54, .12) : s < 45.0 ? vec3(.95, .19, .17) : vec3(.64, .29, .95);
  return vec4(c, smoothstep(29.0, 31.0, s));
}

void main() {
  vec3 n = normalize(vN);
  float sl = degrees(atan(length(n.xz) / max(n.y, 1e-4) / uExag)); // true slope
  float elev = vWorld.y * 10.0 / uExag + 1400.0;
  vec3 alb = texture2D(uMap, vUv).rgb;
  float dif = max(dot(n, uSun), 0.0);
  vec3 col = alb * (0.66 + 0.58 * dif);

  // contour "hologram" shown before the imagery sweeps in
  float hc = elev / 50.0; float cl = 1.0 - smoothstep(0.0, fwidth(hc) * 1.4, abs(fract(hc + .5) - .5));
  float hm = elev / 250.0; float cm = 1.0 - smoothstep(0.0, fwidth(hm) * 1.6, abs(fract(hm + .5) - .5));
  vec3 holo = vec3(.02, .045, .07) * (0.6 + dif) + vec3(.3, .8, 1.0) * (cl * .28 + cm * .85);
  float dr = length(vWorld.xz - uRevealC);
  col = mix(holo, col, 1.0 - smoothstep(uReveal - 60.0, uReveal, dr));
  col += vec3(.55, .92, 1.0) * ring(dr, uReveal, 7.0) * sweepOn(uReveal);

  // slope layer (set_layer slope)
  vec4 sc = slopeCol(sl);
  float ds = length(vWorld.xz - uSlopeC);
  float sw = 1.0 - smoothstep(uSlopeR - 30.0, uSlopeR, ds);
  col = mix(col, sc.rgb, sc.a * uSlope * sw * .58);
  col += vec3(1.0, .82, .35) * ring(ds, uSlopeR, 6.0) * sweepOn(uSlopeR) * step(.01, uSlope) * .8;

  // bulletin layer: steep slopes on the SLF critical aspects above the critical elevation
  float asp = degrees(atan(n.x, -n.z)); if (asp < 0.0) asp += 360.0;
  float crit = uAspLo > uAspHi ? float(asp >= uAspLo || asp < uAspHi) : float(asp >= uAspLo && asp < uAspHi);
  float am = crit * smoothstep(uAvalMinM - 50.0, uAvalMinM + 50.0, elev) * smoothstep(28.0, 32.0, sl);
  float da = length(vWorld.xz - uAvalC);
  float aw = 1.0 - smoothstep(uAvalR - 30.0, uAvalR, da);
  float hatch = .8 + .2 * smoothstep(.35, .65, abs(fract((vWorld.x - vWorld.z) * .2) - .5) * 2.0);
  col = mix(col, vec3(1.0, .6, .0) * hatch, am * uAval * aw * .55);
  col += vec3(1.0, .65, .2) * ring(da, uAvalR, 6.0) * sweepOn(uAvalR) * step(.01, uAval) * .8;

  // rescue beacon pulses
  float db = length(vWorld.xz - uBeacon.xz);
  for (int i = 0; i < 3; i++) {
    float t = fract(uTime * .42 + float(i) / 3.0);
    col += vec3(1.0, .24, .18) * ring(db, t * 150.0, 3.5) * (1.0 - t) * uBeaconOn * 1.3;
  }
  col += vec3(1.0, .3, .22) * exp(-db * db / 24.0) * uBeaconOn;

  float dist = length(vWorld - cameraPosition);
  col = mix(col, uFogCol, 1.0 - exp(-pow(dist * uFog, 2.0)));
  gl_FragColor = vec4(col, 1.0);
}`;

// Critical aspects as one contiguous compass arc [lo, hi) in degrees (wraps through north).
function aspectArc(aspects) {
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  const on = dirs.map((d) => aspects.includes(d));
  let start = on.findIndex((v, i) => v && !on[(i + 7) % 8]);
  if (start < 0) return [0, 360];
  let len = 0;
  while (len < 8 && on[(start + len) % 8]) len++;
  const lo = (start * 45 - 22.5 + 360) % 360;
  return [lo, (lo + len * 45) % 360];
}

export function buildTerrain(meta, raw, texture, slf) {
  const W = meta.width, H = meta.height, CELL = meta.cell_m / UNIT;
  const SX = W * CELL, SZ = H * CELL;
  const k = (meta.max_m - meta.min_m) / 65535;
  const y = new Float32Array(W * H);
  for (let i = 0; i < y.length; i++) y[i] = (meta.min_m + raw[i] * k - BASE) / UNIT * EXAG;
  const at = (j, i) => y[Math.min(H - 1, Math.max(0, i)) * W + Math.min(W - 1, Math.max(0, j))];

  const pos = new Float32Array(W * H * 3), nor = new Float32Array(W * H * 3), uv = new Float32Array(W * H * 2);
  for (let i = 0; i < H; i++) for (let j = 0; j < W; j++) {
    const v = i * W + j, x = (j + .5) * CELL - SX / 2, z = (i + .5) * CELL - SZ / 2;
    pos.set([x, y[v], z], v * 3);
    const dx = (at(j + 1, i) - at(j - 1, i)) / (2 * CELL), dz = (at(j, i + 1) - at(j, i - 1)) / (2 * CELL);
    const l = Math.hypot(dx, 1, dz);
    nor.set([-dx / l, 1 / l, -dz / l], v * 3);
    uv.set([(x + SX / 2) / SX, 1 - (z + SZ / 2) / SZ], v * 2);
  }
  const idx = new Uint32Array((W - 1) * (H - 1) * 6);
  let p = 0;
  for (let i = 0; i < H - 1; i++) for (let j = 0; j < W - 1; j++) {
    const a = i * W + j, b = a + 1, c = a + W, d = c + 1;
    idx[p++] = a; idx[p++] = c; idx[p++] = b; idx[p++] = b; idx[p++] = c; idx[p++] = d;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  geo.setIndex(new THREE.BufferAttribute(idx, 1));

  const [aspLo, aspHi] = aspectArc(slf.aspects);
  const uniforms = {
    uMap: { value: texture }, uTime: { value: 0 }, uFog: { value: 0.00016 }, uFogCol: { value: new THREE.Vector3(.043, .086, .133) },
    uSun: { value: new THREE.Vector3(-.35, .8, .45).normalize() },
    uReveal: { value: 0 }, uRevealC: { value: new THREE.Vector2() },
    uSlope: { value: 0 }, uSlopeR: { value: 0 }, uSlopeC: { value: new THREE.Vector2() },
    uAval: { value: 0 }, uAvalR: { value: 0 }, uAvalC: { value: new THREE.Vector2() },
    uAspLo: { value: aspLo }, uAspHi: { value: aspHi }, uAvalMinM: { value: slf.lower_m ?? 2400 },
    uBeacon: { value: new THREE.Vector3() }, uBeaconOn: { value: 0 }, uExag: { value: EXAG },
  };
  const mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms }));

  const group = new THREE.Group();
  group.add(mesh, buildSkirt(W, H, pos));

  function heightAt(x, z) {
    const fj = (x + SX / 2) / CELL - .5, fi = (z + SZ / 2) / CELL - .5;
    const j = Math.floor(fj), i = Math.floor(fi), tx = fj - j, tz = fi - i;
    const top = at(j, i) * (1 - tx) + at(j + 1, i) * tx, bot = at(j, i + 1) * (1 - tx) + at(j + 1, i + 1) * tx;
    return top * (1 - tz) + bot * tz;
  }
  function toWorld(lat, lon) {
    const [e, n] = wgs84ToLv95(lat, lon);
    const x = (e - meta.bbox_lv95[0]) / UNIT - SX / 2, z = (meta.bbox_lv95[3] - n) / UNIT - SZ / 2;
    return new THREE.Vector3(x, heightAt(x, z), z);
  }
  const inside = (x, z) => Math.abs(x) < SX / 2 && Math.abs(z) < SZ / 2;
  return { group, uniforms, heightAt, toWorld, inside, SX, SZ };
}

// Dark walls under the map edge plus a faint glowing rim: the map reads as a physical tile.
function buildSkirt(W, H, pos) {
  const ring = [];
  for (let j = 0; j < W; j++) ring.push(j);
  for (let i = 1; i < H; i++) ring.push(i * W + W - 1);
  for (let j = W - 2; j >= 0; j--) ring.push((H - 1) * W + j);
  for (let i = H - 2; i > 0; i--) ring.push(i * W);
  const bottom = -30, verts = [], cols = [], rim = [];
  for (const v of ring) {
    const x = pos[v * 3], yy = pos[v * 3 + 1], z = pos[v * 3 + 2];
    verts.push(x, yy, z, x, bottom, z);
    cols.push(.012, .022, .034, .001, .002, .004); // linear (three converts vertex colours to sRGB)
    rim.push(x, yy + .3, z);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  const index = [];
  for (let s = 0; s < ring.length; s++) {
    const a = s * 2, b = ((s + 1) % ring.length) * 2;
    index.push(a, a + 1, b, b, a + 1, b + 1);
  }
  g.setIndex(index);
  const walls = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }));
  const rg = new THREE.BufferGeometry();
  rg.setAttribute('position', new THREE.Float32BufferAttribute(rim, 3));
  const line = new THREE.LineLoop(rg, new THREE.LineBasicMaterial({ color: '#7fe3ff', transparent: true, opacity: .35 }));
  const out = new THREE.Group();
  out.add(walls, line);
  return out;
}

// Vertical light beam marking the rescue position.
export function buildBeam() {
  const geo = new THREE.CylinderGeometry(2.2, 2.2, 260, 24, 1, true);
  geo.translate(0, 130, 0);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    uniforms: { uOn: { value: 0 }, uTime: { value: 0 } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
    fragmentShader: `uniform float uOn, uTime; varying vec2 vUv;
      void main(){ float a = pow(1. - vUv.y, 1.6) * (.75 + .25 * sin(uTime * 6.)) * uOn;
      gl_FragColor = vec4(vec3(1., .28, .2) * a, a); }`,
  });
  return new THREE.Mesh(geo, mat);
}
