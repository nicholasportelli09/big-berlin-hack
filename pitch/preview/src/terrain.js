// Terrain from the real swissALTI3D grid (10 m), with a shader that draws the layers the tool calls switch on.
// Detail comes from a one-off GPU bake of the full 10 m grid: surface normals, ambient occlusion and soft sun
// shadows. The mesh itself can be coarser (20 m on phones) without losing the 10 m shading or slope layer.
import * as THREE from 'three';

export const UNIT = 10;   // metres per world unit
export const BASE = 1400; // elevation (m) at y = 0
export const EXAG = 1.3;  // vertical exaggeration for the view only; slope and elevation maths undo it

// Low morning sun from the south-east: lights the faces seen from Zermatt, casts shadows to the north-west.
const SUN_AZIMUTH = 135; // degrees from north, clockwise
const SUN_ELEVATION = 33;

// swisstopo's approximate WGS84 -> LV95 formulas (about 1 m accuracy)
export function wgs84ToLv95(lat, lon) {
  const p = (lat * 3600 - 169028.66) / 10000;
  const l = (lon * 3600 - 26782.5) / 10000;
  const e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l * l * l;
  const n = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p * p * p;
  return [e, n];
}

// The build stores each row as deltas (wrapping uint16) before gzip; undo with a running sum per row.
export async function decodeHeights(b64, width) {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  const h = new Uint16Array(await new Response(stream).arrayBuffer());
  for (let r = 0; r < h.length; r += width) {
    for (let j = 1; j < width; j++) h[r + j] = (h[r + j] + h[r + j - 1]) & 0xffff;
  }
  return h;
}

const nextTurn = () => new Promise((r) => setTimeout(r, 0));

// ---------- GPU bake: normals (true scale), ambient occlusion, soft sun visibility ----------
const BAKE_FRAG = /* glsl */`
precision highp float;
uniform sampler2D uH;
uniform vec2 uSize;
uniform float uMin, uK, uCell, uExag, uSunTan;
uniform vec2 uSunDir; // toward the sun, in grid cells (x east, y south)

float H(ivec2 p) {
  p = clamp(p, ivec2(0), ivec2(uSize) - 1);
  vec4 t = texelFetch(uH, p, 0);
  return uMin + (t.r * 65280.0 + t.g * 255.0) * uK;
}

void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float h = H(p);
  float dx = (H(p + ivec2(1, 0)) - H(p - ivec2(1, 0))) / (2.0 * uCell);
  float dz = (H(p + ivec2(0, 1)) - H(p - ivec2(0, 1))) / (2.0 * uCell);
  vec3 n = normalize(vec3(-dx, 1.0, -dz));

  // ambient occlusion: highest horizon in 8 directions, out to about 600 m
  float occ = 0.0;
  for (int d = 0; d < 8; d++) {
    float a = float(d) * 0.7853982 + 0.39;
    vec2 dir = vec2(cos(a), sin(a));
    float mx = 0.0;
    for (int s = 1; s <= 7; s++) {
      float r = pow(1.8, float(s));
      float hh = H(p + ivec2(round(dir * r)));
      mx = max(mx, (hh - h) * uExag / (r * uCell));
    }
    occ += mx / sqrt(1.0 + mx * mx);
  }
  float ao = clamp(1.0 - occ / 8.0, 0.0, 1.0);

  // soft shadow: march toward the sun, keep the smallest clearance angle
  float vis = 1.0, t = 1.5;
  for (int s = 0; s < 44; s++) {
    vec2 q = vec2(p) + uSunDir * t;
    if (q.x < 0.0 || q.y < 0.0 || q.x > uSize.x - 1.0 || q.y > uSize.y - 1.0) break;
    float ray = h * uExag + t * uCell * uSunTan;
    float th = H(ivec2(q)) * uExag;
    vis = min(vis, clamp(7.0 * (ray - th) / (t * uCell) + 0.5, 0.0, 1.0));
    t *= 1.15;
  }
  gl_FragColor = vec4(n.x * 0.5 + 0.5, n.z * 0.5 + 0.5, ao, vis);
}`;

function bake(renderer, meta, raw) {
  const W = meta.width, H = meta.height;
  const rgba = new Uint8Array(W * H * 4);
  for (let i = 0; i < W * H; i++) { rgba[i * 4] = raw[i] >> 8; rgba[i * 4 + 1] = raw[i] & 255; }
  const htex = new THREE.DataTexture(rgba, W, H, THREE.RGBAFormat, THREE.UnsignedByteType);
  htex.minFilter = htex.magFilter = THREE.NearestFilter;
  htex.needsUpdate = true;

  const az = SUN_AZIMUTH * Math.PI / 180, el = SUN_ELEVATION * Math.PI / 180;
  const mat = new THREE.ShaderMaterial({
    vertexShader: 'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: BAKE_FRAG,
    uniforms: {
      uH: { value: htex }, uSize: { value: new THREE.Vector2(W, H) },
      uMin: { value: meta.min_m }, uK: { value: (meta.max_m - meta.min_m) / 65535 },
      uCell: { value: meta.cell_m }, uExag: { value: EXAG }, uSunTan: { value: Math.tan(el) },
      uSunDir: { value: new THREE.Vector2(Math.sin(az), -Math.cos(az)) },
    },
    depthTest: false, depthWrite: false,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat);
  const scene = new THREE.Scene();
  scene.add(quad);
  const rt = new THREE.WebGLRenderTarget(W, H, {
    depthBuffer: false, generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter,
  });
  const prev = renderer.getRenderTarget();
  renderer.setRenderTarget(rt);
  renderer.render(scene, new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1));
  renderer.setRenderTarget(prev);
  htex.dispose(); mat.dispose(); quad.geometry.dispose();
  rt.texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return rt.texture;
}

// ---------- terrain shader (linear colour; three adds tone mapping and sRGB output) ----------
const VERT = /* glsl */`
uniform vec2 uSize;
varying vec2 vUv; varying vec3 vWorld;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0); vWorld = wp.xyz;
  vUv = vec2(wp.x / uSize.x + 0.5, 0.5 - wp.z / uSize.y);
  gl_Position = projectionMatrix * viewMatrix * wp;
}`;

const FRAG = /* glsl */`
uniform sampler2D uMap, uBake;
uniform float uTime, uReveal, uSlope, uSlopeR, uAval, uAvalR, uBeaconOn, uFog, uShade;
uniform vec2 uRevealC, uSlopeC, uAvalC;
uniform vec3 uBeacon, uSun, uFogCol;
uniform float uAspLo, uAspHi, uAvalMinM, uExag;
varying vec2 vUv; varying vec3 vWorld;

vec3 S(vec3 c) { return pow(c, vec3(2.2)); } // sRGB-ish constant -> linear
float ring(float d, float r, float w) { return exp(-pow((d - r) / w, 2.0)); }
float sweepOn(float r) { return step(1.0, r) * (1.0 - step(4000.0, r)); }

vec4 slopeCol(float s) {
  vec3 c = s < 35.0 ? vec3(1.0, .82, .25) : s < 40.0 ? vec3(1.0, .54, .12) : s < 45.0 ? vec3(.95, .19, .17) : vec3(.64, .29, .95);
  return vec4(S(c), smoothstep(29.5, 30.5, s));
}

void main() {
  vec4 bk = texture2D(uBake, vec2(vUv.x, 1.0 - vUv.y));
  vec2 nxz = bk.rg * 2.0 - 1.0;
  vec3 nT = vec3(nxz.x, sqrt(max(1.0 - dot(nxz, nxz), 1e-4)), nxz.y);    // true surface normal (10 m)
  vec3 nE = normalize(vec3(nT.x * uExag, nT.y, nT.z * uExag));            // as drawn (relief x1.3)
  float sl = degrees(acos(clamp(nT.y, 0.0, 1.0)));                          // true slope
  float elev = vWorld.y * 10.0 / uExag + 1400.0;
  float ao = bk.b, vis = bk.a;

  // imagery lit gently: the aerial photo already carries some shading of its own
  vec3 alb = texture2D(uMap, vUv).rgb;
  float lam = max(dot(nE, uSun), 0.0);
  vec3 sky = vec3(.60, .70, .88) * (0.5 + 0.5 * nE.y) * mix(0.45, 1.0, ao);
  vec3 sun = vec3(1.0, .92, .80) * lam * vis;
  vec3 lit = alb * (sky * 0.95 + sun * 1.25);
  float lum = dot(alb, vec3(.2126, .7152, .0722));
  float sat = max(alb.r, max(alb.g, alb.b)) - min(alb.r, min(alb.g, alb.b));
  float snow = smoothstep(.32, .6, lum) * (1.0 - smoothstep(.06, .18, sat));
  vec3 V = normalize(cameraPosition - vWorld);
  float spec = pow(max(dot(nE, normalize(uSun + V)), 0.0), 60.0) * vis;
  lit += vec3(1.0, .97, .92) * snow * (spec * .45 + pow(1.0 - max(dot(nE, V), 0.0), 5.0) * .05);
  vec3 col = mix(alb, lit, uShade);

  // contour "hologram" shown before the imagery sweeps in
  float hc = elev / 50.0; float cl = 1.0 - smoothstep(0.0, fwidth(hc) * 1.3, abs(fract(hc + .5) - .5));
  float hm = elev / 250.0; float cm = 1.0 - smoothstep(0.0, fwidth(hm) * 1.5, abs(fract(hm + .5) - .5));
  vec3 holo = S(vec3(.02, .045, .07)) * (0.5 + 1.6 * lam * vis) + S(vec3(.3, .8, 1.0)) * (cl * .22 + cm * .9);
  float dr = length(vWorld.xz - uRevealC);
  col = mix(holo, col, 1.0 - smoothstep(uReveal - 60.0, uReveal, dr));
  col += S(vec3(.55, .92, 1.0)) * ring(dr, uReveal, 7.0) * sweepOn(uReveal) * 1.4;

  // slope layer (set_layer slope), per 10 m pixel
  vec4 sc = slopeCol(sl);
  float ds = length(vWorld.xz - uSlopeC);
  float sw = 1.0 - smoothstep(uSlopeR - 30.0, uSlopeR, ds);
  col = mix(col, sc.rgb * (0.55 + 0.6 * lam * vis + 0.25 * ao), sc.a * uSlope * sw * .62);
  col += S(vec3(1.0, .82, .35)) * ring(ds, uSlopeR, 6.0) * sweepOn(uSlopeR) * step(.01, uSlope) * 1.1;

  // bulletin layer: steep slopes on the SLF critical aspects above the critical elevation
  float asp = degrees(atan(nT.x, -nT.z)); if (asp < 0.0) asp += 360.0;
  float crit = uAspLo > uAspHi ? float(asp >= uAspLo || asp < uAspHi) : float(asp >= uAspLo && asp < uAspHi);
  float am = crit * smoothstep(uAvalMinM - 50.0, uAvalMinM + 50.0, elev) * smoothstep(29.0, 31.0, sl);
  float da = length(vWorld.xz - uAvalC);
  float aw = 1.0 - smoothstep(uAvalR - 30.0, uAvalR, da);
  float hatch = .78 + .22 * smoothstep(.35, .65, abs(fract((vWorld.x - vWorld.z) * .2) - .5) * 2.0);
  col = mix(col, S(vec3(1.0, .6, .0)) * hatch * (0.6 + 0.55 * lam * vis), am * uAval * aw * .6);
  col += S(vec3(1.0, .65, .2)) * ring(da, uAvalR, 6.0) * sweepOn(uAvalR) * step(.01, uAval) * 1.1;

  // rescue beacon pulses
  float db = length(vWorld.xz - uBeacon.xz);
  for (int i = 0; i < 3; i++) {
    float t = fract(uTime * .42 + float(i) / 3.0);
    col += S(vec3(1.0, .24, .18)) * ring(db, t * 150.0, 3.5) * (1.0 - t) * uBeaconOn * 1.6;
  }
  col += S(vec3(1.0, .3, .22)) * exp(-db * db / 24.0) * uBeaconOn * 1.5;

  // aerial perspective
  float dist = length(vWorld - cameraPosition);
  col = mix(col, uFogCol, 1.0 - exp(-pow(dist * uFog, 2.0)));
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// Critical aspects as one contiguous compass arc [lo, hi) in degrees (wraps through north).
function aspectArc(aspects) {
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  const on = dirs.map((d) => aspects.includes(d));
  const start = on.findIndex((v, i) => v && !on[(i + 7) % 8]);
  if (start < 0) return [0, 360];
  let len = 0;
  while (len < 8 && on[(start + len) % 8]) len++;
  const lo = (start * 45 - 22.5 + 360) % 360;
  return [lo, (lo + len * 45) % 360];
}

/** Heights in world units at `step` x the grid cell (step 2 = 20 m mesh), mean of each block. */
function meshHeights(meta, raw, step) {
  const W = Math.floor(meta.width / step), H = Math.floor(meta.height / step), w0 = meta.width;
  const k = (meta.max_m - meta.min_m) / 65535, y = new Float32Array(W * H);
  for (let i = 0; i < H; i++) for (let j = 0; j < W; j++) {
    let sum = 0;
    for (let a = 0; a < step; a++) for (let b = 0; b < step; b++) sum += raw[(i * step + a) * w0 + j * step + b];
    y[i * W + j] = (meta.min_m + (sum / (step * step)) * k - BASE) / UNIT * EXAG;
  }
  return { W, H, y };
}

/**
 * @param {object} o { renderer, meta, raw (Uint16 10 m grid), texture, slf, meshStep (1 = 10 m, 2 = 20 m) }
 */
export async function buildTerrain({ renderer, meta, raw, texture, slf, meshStep = 2 }) {
  const bakeTex = bake(renderer, meta, raw);
  await nextTurn();

  const { W, H, y } = meshHeights(meta, raw, meshStep);
  const CELL = meta.cell_m * meshStep / UNIT;
  const SX = meta.width * meta.cell_m / UNIT, SZ = meta.height * meta.cell_m / UNIT;
  const at = (j, i) => y[Math.min(H - 1, Math.max(0, i)) * W + Math.min(W - 1, Math.max(0, j))];

  const pos = new Float32Array(W * H * 3);
  for (let i = 0; i < H; i++) for (let j = 0; j < W; j++) {
    const v = (i * W + j) * 3;
    pos[v] = (j + .5) * CELL - SX / 2; pos[v + 1] = y[i * W + j]; pos[v + 2] = (i + .5) * CELL - SZ / 2;
  }
  const idx = new Uint32Array((W - 1) * (H - 1) * 6);
  let p = 0;
  for (let i = 0; i < H - 1; i++) for (let j = 0; j < W - 1; j++) {
    const a = i * W + j, b = a + 1, c = a + W, d = c + 1;
    idx[p++] = a; idx[p++] = c; idx[p++] = b; idx[p++] = b; idx[p++] = c; idx[p++] = d;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setIndex(new THREE.BufferAttribute(idx, 1));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 100, 0), Math.hypot(SX, SZ) / 2 + 400);
  await nextTurn();

  const az = SUN_AZIMUTH * Math.PI / 180, el = SUN_ELEVATION * Math.PI / 180;
  const [aspLo, aspHi] = aspectArc(slf.aspects);
  const uniforms = {
    uMap: { value: texture }, uBake: { value: bakeTex }, uSize: { value: new THREE.Vector2(SX, SZ) },
    uTime: { value: 0 }, uFog: { value: 0.00014 }, uFogCol: { value: new THREE.Color('#0b1622').convertSRGBToLinear() },
    uSun: { value: new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)) },
    uShade: { value: 1 },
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
  const elevationAt = (x, z) => heightAt(x, z) * UNIT / EXAG + BASE;
  return { group, uniforms, heightAt, elevationAt, toWorld, inside, SX, SZ };
}

// Cut-face walls under the map edge (rock-dark, faint 100 m strata) plus a glowing rim: a physical tile.
const WALL_FRAG = /* glsl */`
varying vec3 vW; varying float vTop;
uniform float uExag;
void main() {
  float elev = vW.y * 10.0 / uExag + 1400.0;
  float k = elev / 100.0;
  float line = 1.0 - smoothstep(0.0, fwidth(k) * 1.2, abs(fract(k + .5) - .5));
  float depth = clamp((vTop - vW.y) / 60.0, 0.0, 1.0);
  vec3 c = mix(vec3(.030, .055, .080), vec3(.006, .010, .016), depth);
  c += vec3(.12, .30, .40) * line * (1.0 - depth) * .35;
  c += vec3(.25, .55, .70) * exp(-(vTop - vW.y) * 0.9) * .5;
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

function buildSkirt(W, H, pos) {
  const ring = [];
  for (let j = 0; j < W; j++) ring.push(j);
  for (let i = 1; i < H; i++) ring.push(i * W + W - 1);
  for (let j = W - 2; j >= 0; j--) ring.push((H - 1) * W + j);
  for (let i = H - 2; i > 0; i--) ring.push(i * W);
  const bottom = -30, verts = [], tops = [], rim = [];
  for (const v of ring) {
    const x = pos[v * 3], yy = pos[v * 3 + 1], z = pos[v * 3 + 2];
    verts.push(x, yy, z, x, bottom, z);
    tops.push(yy, yy);
    rim.push(x, yy + .3, z);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
  g.setAttribute('top', new THREE.Float32BufferAttribute(tops, 1));
  const index = [];
  for (let s = 0; s < ring.length; s++) {
    const a = s * 2, b = ((s + 1) % ring.length) * 2;
    index.push(a, a + 1, b, b, a + 1, b + 1);
  }
  g.setIndex(index);
  const walls = new THREE.Mesh(g, new THREE.ShaderMaterial({
    side: THREE.DoubleSide, uniforms: { uExag: { value: EXAG } },
    vertexShader: `attribute float top; varying vec3 vW; varying float vTop;
      void main(){ vTop = top; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: WALL_FRAG,
  }));
  const rg = new THREE.BufferGeometry();
  rg.setAttribute('position', new THREE.Float32BufferAttribute(rim, 3));
  const line = new THREE.LineLoop(rg, new THREE.LineBasicMaterial({ color: '#7fe3ff', transparent: true, opacity: .45 }));
  const out = new THREE.Group();
  out.add(walls, line);
  return out;
}

// Vertical light beam marking the rescue position.
export function buildBeam() {
  const geo = new THREE.CylinderGeometry(2.2, 2.2, 260, 24, 1, true);
  geo.translate(0, 130, 0);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false,
    uniforms: { uOn: { value: 0 }, uTime: { value: 0 } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
    fragmentShader: `uniform float uOn, uTime; varying vec2 vUv;
      void main(){ float a = pow(1. - vUv.y, 1.6) * (.75 + .25 * sin(uTime * 6.)) * uOn;
      gl_FragColor = vec4(vec3(1., .28, .2) * a, a); }`,
  });
  return new THREE.Mesh(geo, mat);
}

/** Renderer settings shared by both pages: linear workflow, neutral tone mapping, sRGB output. */
export function setupRenderer(renderer) {
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
}

/** Loads the aerial photo as an sRGB texture with full mip chain and maximum anisotropy. */
export async function loadImagery(renderer, url) {
  const tex = await new THREE.TextureLoader().loadAsync(url);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true;
  return tex;
}
