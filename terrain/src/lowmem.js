// Low-memory profile. On the iPhone the map shares the phone with the on-device models (llama.cpp, Whisper, the
// photo describer), and the whole app has to stay well under ~3 GB. The profile keeps the look and drops what the
// phone pays for without seeing it: pixels beyond a 2x screen, uncompressed photos, copies of textures that are
// already on the GPU, layers nobody is looking at, half the grass.
//
// On by default inside the iOS app (the page sees the app's message handler), off in a desktop browser.
// URL: ?mem=low turns it on anywhere, ?mem=full turns it off in the app. ?aa=0|1 overrides antialiasing.
// window.summit._mem() reports what the map holds (textures, geometry, drawing buffer) in MB.
import * as THREE from 'three';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';

const params = new URLSearchParams(location.search);
const inApp = !!window.webkit?.messageHandlers?.summit;
export const LOW = params.get('mem') === 'low' || (inApp && params.get('mem') !== 'full');

// The iOS simulator is an "iPhone" with the Mac's cores (no iPhone has more than 6; WebKit reports up to 8). There,
// WebKit's GPU process crashes uploading ETC2 textures (ANGLE emulates ETC2 in the simulator), and each crash takes
// the whole simulator down. ASTC uploads work, so photos are transcoded to ASTC there. ?sim=1 / ?sim=0 overrides.
export const SIMULATOR = params.get('sim') === '1'
  || (params.get('sim') !== '0' && /^(iPhone|iPod|iPad)/.test(navigator.platform) && navigator.hardwareConcurrency >= 8);

const aa = params.get('aa');
export const P = Object.freeze({
  prStill: LOW ? 2 : 3, // a still picture: 2x on a 3x screen (a third of the pixels of 3x, and of its 4x MSAA buffers)
  prMoving: 1.5, // moving map, as before
  prLooking: 2, // look-around, as before
  antialias: aa === '0' ? false : aa === '1' ? true : true,
  lookFps: LOW ? 30 : 60, // look-around draws every frame (the phone is never still); 30 a second leaves the GPU to the models
  ktx2Copies: LOW, // the photo, topo, trails and ski touring pictures as KTX2 (ASTC on the phone, ~17 MB each with mips
  // instead of 66 MB as RGBA, and no decoded copy in the web process); the JPEG/PNG when the bundle has no copy
  groundScale: LOW ? 0.5 : 1, // photographed ground materials at half size (512 px, 256 px normals)
  scatter: LOW ? 0.5 : 1, // share of the grass tufts and stones planted around the user
  scatterPhotoW: LOW ? 1024 : 2048, // the photo the scatter reads colours from (px wide)
  hiOnlyStanding: LOW, // the 0.24 m photo quarters only in look-around and first person, not on the map
  releaseLayers: LOW, // topo, slope and routes textures go once their layer has faded out (reloaded when asked for)
  freeCopies: LOW, // the JS-side copy of a texture goes once it is on the GPU
  ktxWorkers: LOW ? 1 : 2, // Basis transcoder workers (each keeps its own wasm heap; stopped when idle in the profile)
});

// ---- textures: drop the JS-side copy once the GPU has it ----

// For textures that are uploaded once and never changed in place. three calls onUpdate right after the upload.
export function freeAfterUpload(tex) {
  if (!P.freeCopies || !tex) return tex;
  tex.onUpdate = () => {
    tex.onUpdate = null;
    const img = tex.image || {};
    tex.userData.size = [img.width || 0, img.height || 0, img.depth || 1]; // for memReport, once the image is gone
    if (tex.isCompressedTexture) tex.mipmaps = [];
    else if (tex.image?.data) tex.image.data = null; // DataTexture, DataArrayTexture
    else if (tex.image instanceof ImageBitmap) { tex.image.close(); tex.image = null; }
    else if (tex.image instanceof HTMLImageElement) tex.image = null; // lets WebKit drop the decoded bitmap
  };
  return tex;
}

// ---- KTX2: one setup for every loader on the page ----

// three's KTX2Loader never transcodes ETC1S to ASTC (it prefers ETC2, and ASTC only for UASTC files). The Basis
// transcoder can, so the worker's format table gets ASTC as a choice for ETC1S after ETC2/ETC1/BC7/S3TC/PVRTC: on
// the phone nothing changes (ETC2 is first), in the simulator, with ETC2 switched off, ASTC is used instead of
// uncompressed RGBA. The worker source is a string (KTX2Loader.init reads BasisWorker.toString()).
let patched = false;
function patchWorker() {
  if (patched) return;
  patched = true;
  const src = KTX2Loader.BasisWorker.toString();
  const out = src
    .replace(/(basisFormat\s*:\s*\[\s*)(\w+)(\.UASTC\s*\]\s*,\s*transcoderFormat\s*:\s*\[\s*\w+\.ASTC_4x4)/, '$1$2.ETC1S, $2$3')
    .replace(/priorityETC1S\s*:\s*(?:Infinity|1\s*\/\s*0)/, 'priorityETC1S: 6');
  if (out === src || !/\.ETC1S, \w+\.UASTC/.test(out)) {
    console.warn('[summit] lowmem: KTX2 worker not patched (three changed?); ETC1S stays off ASTC');
    return;
  }
  KTX2Loader.BasisWorker = { toString: () => out };
}

// Call right after detectSupport(renderer).
export function setupKtx2(loader) {
  patchWorker();
  if (SIMULATOR && loader.workerConfig) {
    loader.workerConfig.etc1Supported = false;
    loader.workerConfig.etc2Supported = false;
  }
  loader.setWorkerLimit(P.ktxWorkers);
  if (!LOW) return loader;
  // An idle transcoder worker keeps its wasm heap (tens of MB after the 4000 px photo): it is stopped once nothing is
  // being decoded, and the pool starts a new one from the same code for the next tile.
  let pending = 0;
  let idle = 0;
  const load = loader.loadAsync.bind(loader);
  loader.loadAsync = async (...a) => {
    pending++;
    clearTimeout(idle);
    try {
      return freeAfterUpload(await load(...a));
    } finally {
      if (--pending === 0) idle = setTimeout(() => { if (!pending) loader.workerPool.dispose(); }, 2000);
    }
  };
  return loader;
}

// A big map picture's KTX2 copy (data/ktx2/encode_base.mjs: UASTC, full mip chain, rows stored south first so it lies
// like the JPEG/PNG through TextureLoader). Rejects when there is no copy; the caller then loads the original.
const KTX2_COPIES = { 'data/texture.jpg': 'data/texture.ktx2', 'data/topo.jpg': 'data/topo.ktx2', 'data/trails.png': 'data/trails.ktx2', 'data/skitouring.png': 'data/skitouring.ktx2' };
export async function loadCompressed(ktx, url) {
  if (!KTX2_COPIES[url]) throw new Error('no compressed copy of ' + url);
  const t = await ktx.loadAsync(KTX2_COPIES[url]);
  t.colorSpace = THREE.NoColorSpace; // the terrain shader works on raw sRGB values, like the originals
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

// The small photo the grass and stones read their colours from (the KTX2 photo cannot be read back on the CPU).
let small = null;
export function scatterPhoto(onload) {
  if (!small) {
    small = new Image();
    small.onload = () => onload?.();
    small.src = 'data/texture_px.jpg';
  }
  return small.complete && small.naturalWidth ? small : null;
}

// ---- layers: textures of layers that are off and faded out go away ----

const BLANK = new THREE.DataTexture(new Uint8Array(4), 1, 1); // transparent, like terrain.js's EMPTY
BLANK.needsUpdate = true;
const LAYER_TEX = { topo: ['uTopo'], slope: ['uSlope'], routes: ['uTrails', 'uSki'] };
const LAYER_OP = { topo: 'uTopoMix', slope: 'uSlopeOp', routes: 'uRoutesOp' };

// Called every frame after layers.tick(). Cheap: three comparisons per layer.
export function releaseLayers(layers) {
  if (!P.releaseLayers) return;
  const u = layers.u;
  for (const [layer, names] of Object.entries(LAYER_TEX)) {
    if (!layers.loaded[layer] || layers.target[layer] !== 0 || u[LAYER_OP[layer]].value !== 0) continue;
    // Still loading: a placeholder (1 x 1) is in the slot. A loaded texture has its image, or none once freed.
    const texs = names.map((n) => u[n].value);
    if (texs.some((t) => !t?.isTexture || t === BLANK || (t.image != null && (t.image.width ?? 0) <= 1))) continue;
    for (const n of names) { u[n].value.dispose(); u[n].value = BLANK; }
    delete layers.loaded[layer]; // Layers.ensure() loads it again when asked for
  }
}

// ---- what the map holds, for measuring (window.summit._mem()) ----

export function memReport({ renderer, scene, extra = {} }) {
  const MB = (b) => Math.round((b / 1048576) * 10) / 10;
  const gl = renderer.getContext();
  const texs = new Map();
  const geos = new Map();
  const addTex = (t, where) => { if (t?.isTexture && !texs.has(t)) texs.set(t, where); };
  const addMat = (m, where) => {
    for (const mm of [m].flat()) {
      if (!mm) continue;
      if (mm.map) addTex(mm.map, where + '.map');
      for (const [k, v] of Object.entries(mm.uniforms || {})) addTex(v?.value, where + '.' + k);
    }
  };
  scene.traverse((o) => {
    if (o.geometry && !geos.has(o.geometry)) geos.set(o.geometry, o);
    if (o.material) addMat(o.material, o.name || o.type);
  });
  const rows = [];
  let gpu = 0;
  let cpu = 0;
  for (const [t, where] of texs) {
    const img = t.image || {};
    const [w, h, d] = t.userData.size || [img.width || 0, img.height || 0, img.depth || 1];
    let g = 0;
    let c = 0;
    if (t.isCompressedTexture) {
      c = t.mipmaps?.reduce((s, m) => s + (m.data?.byteLength || 0), 0) || 0;
      // Bytes per 4x4 block: 8 for ETC1/ETC2 RGB and S3TC DXT1, 16 for ASTC 4x4, BC7, ETC2 RGBA and DXT5.
      const bpb = [THREE.RGB_ETC1_Format, THREE.RGB_ETC2_Format, THREE.RGB_S3TC_DXT1_Format, THREE.RGBA_S3TC_DXT1_Format].includes(t.format) ? 8 : 16;
      const mips = t.minFilter !== THREE.NearestFilter && t.minFilter !== THREE.LinearFilter;
      g = Math.ceil(w / 4) * Math.ceil(h / 4) * bpb * (mips ? 4 / 3 : 1);
    } else {
      const base = w * h * d * 4;
      const mips = t.generateMipmaps && t.minFilter !== THREE.NearestFilter && t.minFilter !== THREE.LinearFilter;
      g = mips ? base * 4 / 3 : base;
      c = img.data ? img.data.byteLength : img instanceof HTMLImageElement || img instanceof HTMLCanvasElement ? base : 0;
    }
    if (w * h <= 1) continue;
    if (Number.isFinite(g)) gpu += g;
    cpu += c;
    const fmt = { [THREE.RGB_ETC2_Format]: 'ETC2', [THREE.RGB_ETC1_Format]: 'ETC1', [THREE.RGBA_ASTC_4x4_Format]: 'ASTC 4x4', [THREE.RGBA_BPTC_Format]: 'BC7' }[t.format];
    const kind = t.isCompressedTexture ? `compressed ${fmt || t.format}` : t.isDataArrayTexture ? 'data array' : t.isDataTexture ? 'data' : t.isCanvasTexture ? 'canvas' : 'image';
    rows.push({ where, kind, size: `${w}x${h}${d > 1 ? 'x' + d : ''}`, gpuMB: MB(g), cpuMB: MB(c) });
  }
  rows.sort((a, b) => (b.gpuMB || 0) - (a.gpuMB || 0));
  let geoBytes = 0; // on the GPU
  let geoJs = 0; // still held in JS too
  let tris = 0;
  const seen = new Set();
  for (const [g, o] of geos) {
    const arrs = [...Object.values(g.attributes), g.index, o.instanceMatrix, o.instanceColor].filter(Boolean);
    for (const a of arrs) {
      if (a.array) { if (!seen.has(a.array)) { seen.add(a.array); geoBytes += a.array.byteLength; geoJs += a.array.byteLength; } }
      else if (a.count) geoBytes += a.count * a.itemSize * (a.normalized ? 1 : 4); // array freed after upload (the houses)
    }
    if (o.visible) tris += ((g.index ? g.index.count : g.attributes.position?.count || 0) / 3) * (o.isInstancedMesh ? o.count : 1);
  }
  const attrs = gl.getContextAttributes();
  const W = gl.drawingBufferWidth;
  const H = gl.drawingBufferHeight;
  const samples = attrs.antialias ? gl.getParameter(gl.SAMPLES) || 4 : 1;
  // Colour + depth/stencil per sample, the resolved colour, and two display buffers.
  const fb = W * H * 8 * samples + (attrs.antialias ? W * H * 4 : 0) + 2 * W * H * 4;
  return {
    profile: LOW ? 'low' : 'full', simulator: SIMULATOR, buffer: `${W}x${H}`, antialias: attrs.antialias,
    frameBufferMB: MB(fb), textureGpuMB: MB(gpu), textureJsMB: MB(cpu), geometryMB: MB(geoBytes), geometryJsMB: MB(geoJs),
    trianglesInScene: Math.round(tris), three: renderer.info.memory, lastFrame: { triangles: renderer.info.render.triangles, calls: renderer.info.render.calls },
    ...extra, textures: rows,
  };
}
