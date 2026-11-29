// The detail patch: 1 km tiles of 2 m heights and 0.5 m photos around the demo walk (public/data/detail/, see its
// README). They are drawn on top of the 10 m map only close up: in first person, in look-around, or when the map
// camera is within 3 km of the ground. At most the 3 x 3 tiles around the view are kept; the 10 m mesh steps aside
// where a tile is drawn. Everything is read from the bundle, nothing from the network.
import * as THREE from 'three';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';
import { vertexShader, fragmentShader } from './terrain.js';
import { setupKtx2, freeAfterUpload, P } from './lowmem.js';

const BASE = 'data/detail/';
const NEAR_M = 3000; // the map camera closer than this to the ground it looks at: detail on
const KEEP = 1; // tiles kept on each side of the centre tile (1 = 3 x 3)

// Shared by every tile: the grid of posts (column, row from the north-west corner), a rim that hangs down as a
// skirt, and two index buffers: every post (the tile under the camera) and every second post (its neighbours).
function buildGrid(n) {
  const rim = [];
  for (let c = 0; c < n; c++) rim.push([c, 0]);
  for (let r = 1; r < n; r++) rim.push([n - 1, r]);
  for (let c = n - 2; c >= 0; c--) rim.push([c, n - 1]);
  for (let r = n - 2; r >= 1; r--) rim.push([0, r]);
  const count = n * n + rim.length;
  const grid = new Uint16Array(count * 2);
  const skirt = new Uint8Array(count);
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) { grid[(r * n + c) * 2] = c; grid[(r * n + c) * 2 + 1] = r; }
  rim.forEach(([c, r], k) => { grid[(n * n + k) * 2] = c; grid[(n * n + k) * 2 + 1] = r; skirt[n * n + k] = 1; });

  // Index for a stride. With split = 2 the triangles come in four groups (west/east x north/south), so each
  // quarter can carry its own 0.24 m photo; with split = 4 in sixteen (the 10 cm pieces). The skirt is one more group.
  const index = (stride, split) => {
    const cells = (n - 1) / stride;
    const part = cells / (split || 1);
    const out = new Uint32Array(cells * cells * 6 + (rim.length / stride) * 6);
    const groups = [];
    let k = 0;
    const quad = (c0, c1, r0, r1) => {
      const start = k;
      for (let r = r0; r < r1; r++) {
        for (let c = c0; c < c1; c++) {
          const a = r * stride * n + c * stride;
          const b = a + stride;
          const d = a + stride * n;
          const e = d + stride;
          out[k++] = a; out[k++] = d; out[k++] = b;
          out[k++] = b; out[k++] = d; out[k++] = e;
        }
      }
      groups.push({ start, count: k - start });
    };
    if (split > 1) for (let i = 0; i < split; i++) for (let j = 0; j < split; j++) quad(i * part, (i + 1) * part, j * part, (j + 1) * part);
    else quad(0, cells, 0, cells);
    const start = k;
    for (let s = 0; s < rim.length; s += stride) {
      const [c0, r0] = rim[s];
      const [c1, r1] = rim[(s + stride) % rim.length];
      const a = r0 * n + c0;
      const b = r1 * n + c1;
      const a2 = n * n + s;
      const b2 = n * n + ((s + stride) % rim.length);
      out[k++] = a; out[k++] = a2; out[k++] = b;
      out[k++] = b; out[k++] = a2; out[k++] = b2;
    }
    groups.push({ start, count: k - start });
    return { attr: new THREE.BufferAttribute(out, 1), groups };
  };
  return {
    count, rim,
    grid: new THREE.BufferAttribute(grid, 2),
    skirt: new THREE.BufferAttribute(skirt, 1),
    full: index(1, 2),
    coarse: index(2, 1),
    coarseQ: index(2, 2),
    full16: index(1, 4), // 125 posts a piece: needs every post
  };
}

// One Basis transcoder for the whole page (detail photos, the horizon ring). It is a copy in public/basis/ (js +
// wasm), so nothing is fetched from a network.
let ktx = null;
export function ktxLoader(renderer) {
  ktx ??= setupKtx2(new KTX2Loader().setTranscoderPath('basis/').setWorkerLimit(2).detectSupport(renderer)); // src/lowmem.js
  return ktx;
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('could not load ' + url));
    img.src = url;
  });
}

export class Detail {
  constructor({ geo, renderer, scene, base, invalidate }) {
    Object.assign(this, { geo, renderer, scene, base, invalidate });
    this.ready = false;
    this.tiles = new Map(); // id -> tile state
    this.loading = 0;
    this.centre = null;
    this.stats = { tiles: 0, hi: 0 };
  }

  // Reads the index. Without the folder (an older bundle) the map simply stays as it was.
  async init() {
    let idx;
    try {
      idx = await (await fetch(BASE + 'index.json')).json();
      if (!Number.isFinite(idx.max_m) || !idx.tiles?.length) throw new Error('bad detail index');
    } catch (e) {
      console.warn('[summit] no detail patch:', e.message);
      return false;
    }
    this.idx = idx;
    const [e0, n0, e1, n1] = idx.bbox_lv95;
    this.n = idx.grid;
    this.cols = Math.round((e1 - e0) / idx.tile_m);
    this.rows = Math.round((n1 - n0) / idx.tile_m);
    const nw = this.geo.lv95ToScene(e0, n1);
    this.box = { x: nw.x, z: nw.z, w: e1 - e0, d: n1 - n0 };
    for (const t of idx.tiles) {
      const p = this.geo.lv95ToScene(t.bbox_lv95[0], t.bbox_lv95[3]);
      const col = Math.round((t.bbox_lv95[0] - e0) / idx.tile_m);
      const row = Math.round((n1 - t.bbox_lv95[3]) / idx.tile_m);
      this.tiles.set(`${col},${row}`, { id: t.id, hi: !!t.hi, xhi: !!t.xhi && !!idx.photo_xhi, col, row, x: p.x, z: p.z, state: 'none' });
    }
    this.shared = buildGrid(this.n);
    this.ktx = ktxLoader(this.renderer);
    this.aniso = this.renderer.capabilities.getMaxAnisotropy(); // 16 on an iPhone: the ground is seen edge-on
    this.mask = new THREE.DataTexture(new Uint8Array(this.cols * this.rows * 4), this.cols, this.rows, THREE.RGBAFormat);
    this.mask.magFilter = this.mask.minFilter = THREE.NearestFilter;
    this.mask.needsUpdate = true;
    const u = this.base.material.uniforms;
    u.uHoleMask.value = this.mask;
    u.uHoleBox.value.set(this.box.x, this.box.z, this.box.w, this.box.d);
    this.ready = true;
    return true;
  }

  tileAt(x, z) {
    if (!this.ready) return null;
    const col = Math.floor((x - this.box.x) / this.idx.tile_m);
    const row = Math.floor((z - this.box.z) / this.idx.tile_m);
    return this.tiles.get(`${col},${row}`) || null;
  }

  // Height (m) from the 2 m grid where its tile is on screen, else null. Bilinear between posts.
  heightAt(x, z) {
    const t = this.tileAt(x, z);
    if (!t || t.state !== 'shown') return null;
    const n = this.n;
    const c = Math.min(n - 1.001, Math.max(0, (x - t.x) / this.idx.cell_m));
    const r = Math.min(n - 1.001, Math.max(0, (z - t.z) / this.idx.cell_m));
    const c0 = Math.floor(c);
    const r0 = Math.floor(r);
    const fc = c - c0;
    const fr = r - r0;
    const h = t.heights;
    const i = r0 * n + c0;
    const v = (h[i] * (1 - fc) + h[i + 1] * fc) * (1 - fr) + (h[i + n] * (1 - fc) + h[i + n + 1] * fc) * fr;
    return this.idx.min_m + (v / 65535) * (this.idx.max_m - this.idx.min_m);
  }

  // Called every frame the view moved (and while tiles arrive). focus = { x, z } the tile to centre on;
  // on = whether the view is close enough; standing = the eye is on the ground (first person, look-around), which
  // is when the tile underfoot needs every post. Loads at most one tile's worth of work per call.
  update(focus, on, standing = false) {
    if (!this.ready) return false;
    const c = on ? this.tileAt(focus.x, focus.z) : null;
    const want = new Set();
    if (c) {
      for (let dc = -KEEP; dc <= KEEP; dc++) for (let dr = -KEEP; dr <= KEEP; dr++) {
        const t = this.tiles.get(`${c.col + dc},${c.row + dr}`);
        if (t) want.add(t);
      }
    }
    let changed = false;
    for (const t of this.tiles.values()) {
      if (t.state !== 'none' && !want.has(t)) { this.drop(t); changed = true; }
    }
    if (c !== this.centre || standing !== this.standing) {
      // The tile under the camera gets its sharper photos, and every post while standing on it; the one it
      // replaces goes back to every second post.
      if (this.centre?.state === 'shown') this.dress(this.centre, false);
      this.centre = c;
      this.standing = standing;
      if (c?.state === 'shown') this.dress(c, true);
      changed = true;
    }
    // One step a frame: put a finished tile on screen, else start the next load (nearest first).
    const done = [...want].find((t) => t.state === 'loaded');
    if (done) { this.show(done); changed = true; }
    else if (this.loading < 2) {
      const next = [...want].filter((t) => t.state === 'none')
        .sort((a, b) => Math.hypot(a.col - c.col, a.row - c.row) - Math.hypot(b.col - c.col, b.row - c.row))[0];
      if (next) this.load(next);
      else if (c?.hi && c.state === 'shown' && !c.hiState && (standing || !P.hiOnlyStanding)) this.loadHi(c);
    }
    if (c?.hiState === 'loaded') { c.hiState = 'shown'; this.dress(c, true); changed = true; }
    if (changed) this.refreshMask();
    return changed || this.loading > 0;
  }

  async load(t) {
    t.state = 'loading';
    this.loading++;
    try {
      const [buf, ao, photo] = await Promise.all([
        fetch(`${BASE}height/${t.id}.bin`).then((r) => { if (!r.ok) throw new Error('height ' + t.id); return r.arrayBuffer(); }),
        loadImage(`${BASE}ao/${t.id}.png`),
        this.ktx.loadAsync(`${BASE}photo/${t.id}.ktx2`),
      ]);
      if (t.state !== 'loading') { photo.dispose(); return; } // dropped meanwhile
      t.heights = new Uint16Array(buf);
      t.ao = ao;
      t.photo = this.photoTex(photo);
      t.state = 'loaded';
    } catch (e) {
      console.warn('[summit] detail tile failed:', t.id, e.message);
      if (t.state === 'loading') t.state = 'failed';
    } finally {
      this.loading--;
      this.invalidate();
    }
  }

  async loadHi(t) {
    t.hiState = 'loading';
    this.loading++;
    try {
      // 10 cm tiles: 4 x 4 pieces of 250 m; else 2 x 2 quarters at 0.24 m. Same order as the index groups.
      const split = t.xhi ? 4 : 2;
      const names = [];
      for (let i = 0; i < split; i++) for (let j = 0; j < split; j++) names.push(`${BASE}${t.xhi ? 'photo_xhi' : 'photo_hi'}/${t.id}_${i}_${j}.ktx2`);
      const texs = await Promise.all(names.map((u) => this.ktx.loadAsync(u)));
      if (t.hiState !== 'loading' || t !== this.centre) { texs.forEach((x) => x.dispose()); t.hiState = null; return; }
      t.hiTex = texs.map((x) => this.photoTex(x));
      t.hiState = 'loaded';
      this.stats.hi++;
    } catch (e) {
      console.warn('[summit] sharper photo failed:', t.id, e.message);
      t.hiState = 'failed';
    } finally {
      this.loading--;
      this.invalidate();
    }
  }

  photoTex(tex) {
    tex.colorSpace = THREE.NoColorSpace; // the terrain shader works on raw sRGB values, like texture.jpg
    tex.anisotropy = this.aniso;
    tex.needsUpdate = true;
    return tex;
  }

  // Heights -> vertex attribute, normals + ambient occlusion -> one texture, then the mesh goes into the scene.
  show(t) {
    const n = this.n;
    const { count, rim, grid, skirt } = this.shared;
    const h = t.heights;
    const aH = new Uint16Array(count);
    aH.set(h.subarray(0, n * n));
    rim.forEach(([c, r], k) => { aH[n * n + k] = h[r * n + c]; });

    const cv = document.createElement('canvas');
    cv.width = cv.height = n;
    const ctx = cv.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(t.ao, 0, 0, n, n);
    const ao = ctx.getImageData(0, 0, n, n).data;
    const rel = new Uint8Array(n * n * 4);
    const k = (this.idx.max_m - this.idx.min_m) / 65535 / (2 * this.idx.cell_m);
    for (let r = 0; r < n; r++) {
      const ru = Math.max(0, r - 1) * n;
      const rd = Math.min(n - 1, r + 1) * n;
      const fr = r === 0 || r === n - 1 ? 2 : 1; // one-sided at the rim
      for (let c = 0; c < n; c++) {
        const cl = Math.max(0, c - 1);
        const cr = Math.min(n - 1, c + 1);
        const fc = c === 0 || c === n - 1 ? 2 : 1;
        const dx = (h[r * n + cr] - h[r * n + cl]) * k * fc;
        const dz = (h[rd + c] - h[ru + c]) * k * fr;
        const inv = 1 / Math.hypot(dx, 1, dz);
        const i = (r * n + c) * 4;
        rel[i] = (-dx * inv * 0.5 + 0.5) * 255;
        rel[i + 1] = (inv * 0.5 + 0.5) * 255;
        rel[i + 2] = (-dz * inv * 0.5 + 0.5) * 255;
        rel[i + 3] = ao[i];
      }
    }
    t.ao = null;
    t.rel = new THREE.DataTexture(rel, n, n, THREE.RGBAFormat);
    t.rel.magFilter = THREE.LinearFilter;
    t.rel.minFilter = THREE.LinearMipmapLinearFilter;
    t.rel.generateMipmaps = true;
    t.rel.needsUpdate = true;
    freeAfterUpload(t.rel);

    const g = new THREE.BufferGeometry();
    g.setAttribute('aGrid', grid);
    g.setAttribute('aSkirt', skirt);
    g.setAttribute('aH', new THREE.BufferAttribute(aH, 1, true));
    let lo = 65535;
    let hi = 0;
    for (let i = 0; i < n * n; i += 7) { if (h[i] < lo) lo = h[i]; if (h[i] > hi) hi = h[i]; }
    const span = this.idx.max_m - this.idx.min_m;
    const y0 = this.idx.min_m + (lo / 65535) * span;
    const y1 = this.idx.min_m + (hi / 65535) * span;
    const m = this.idx.tile_m;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(t.x + m / 2, (y0 + y1) / 2, t.z + m / 2), Math.hypot(m, m, y1 - y0 + 40) / 2);
    t.geometry = g;
    t.material = this.material(t.photo, t.rel, t, [1, 1, 0, 0]);
    t.mesh = new THREE.Mesh(g, t.material);
    t.mesh.name = 'detail ' + t.id;
    t.state = 'shown';
    this.dress(t, t === this.centre);
    this.scene.add(t.mesh);
    this.stats.tiles++;
  }

  material(photo, rel, t, st) {
    const b = this.base.material.uniforms; // the layer uniforms are shared, so overlays fade on both meshes together
    const g = this.geo;
    return new THREE.ShaderMaterial({
      defines: { DETAIL: 1 },
      vertexShader, fragmentShader,
      uniforms: {
        ...b,
        uPhoto: { value: photo }, uRel: { value: rel }, uPhotoST: { value: new THREE.Vector4(...st) },
        uPosts: { value: this.n - 1 },
        uTile: { value: new THREE.Vector4(t.x, t.z, this.idx.cell_m, this.n - 1) },
        uHRange: { value: new THREE.Vector2(this.idx.min_m, this.idx.max_m - this.idx.min_m) },
        uMap: { value: new THREE.Vector4(g.sizeX / 2, g.sizeZ / 2, g.sizeX, g.sizeZ) },
      },
    });
  }

  // near = this tile is under the camera: its four 0.24 m photos (or sixteen 10 cm ones) once they are in, and
  // every post while standing (always, with the sixteen).
  dress(t, near) {
    const g = t.geometry;
    const sharp = near && t.hiState === 'shown';
    const set = sharp && t.xhi ? this.shared.full16 : near && this.standing ? this.shared.full : sharp ? this.shared.coarseQ : this.shared.coarse;
    g.setIndex(set.attr);
    g.clearGroups();
    if (sharp) {
      set.groups.forEach((gr, i) => g.addGroup(gr.start, gr.count, i));
      if (!t.hiMats) {
        const k = t.xhi ? 4 : 2;
        t.hiMats = t.hiTex.map((tex, q) => this.material(tex, t.rel, t, [k, k, -Math.floor(q / k), -(q % k)]));
      }
      t.mesh.material = [...t.hiMats, t.material];
    } else if (t.mesh) {
      t.mesh.material = t.material;
    }
    if (!near && t.hiState) this.dropHi(t);
  }

  dropHi(t) {
    t.hiTex?.forEach((x) => x.dispose());
    t.hiMats?.forEach((x) => x.dispose());
    if (t.hiTex) this.stats.hi--;
    t.hiTex = t.hiMats = null;
    t.hiState = null;
  }

  drop(t) {
    if (t.mesh) {
      this.scene.remove(t.mesh);
      // The grid and index buffers are shared: only this tile's own height attribute goes.
      t.geometry.deleteAttribute('aGrid');
      t.geometry.deleteAttribute('aSkirt');
      t.geometry.setIndex(null);
      t.geometry.dispose();
      t.material.dispose();
      t.rel.dispose();
      this.stats.tiles--;
    }
    this.dropHi(t);
    t.photo?.dispose();
    t.mesh = t.geometry = t.material = t.rel = t.photo = t.heights = t.ao = null;
    t.state = 'none';
    if (this.centre === t) this.centre = null;
  }

  refreshMask() {
    const d = this.mask.image.data;
    let any = false;
    for (const t of this.tiles.values()) {
      const on = t.state === 'shown';
      d[(t.row * this.cols + t.col) * 4] = on ? 255 : 0;
      any = any || on;
    }
    this.mask.needsUpdate = true;
    this.base.material.uniforms.uHoleOn.value = any ? 1 : 0;
    this.onChange?.();
    this.invalidate();
  }
}
