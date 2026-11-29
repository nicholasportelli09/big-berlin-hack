// Trees: every tree swisstopo's lidar saw on the map (public/data/trees/, built by data/build_trees.py), standing
// where it stands, as tall as it is, with its crown as wide as it is and the colour the aerial photo gives it.
// Three kinds, the forest above Zermatt: spruce (narrow, dense, drooping branches), stone pine (Arve: a round,
// tufted, dark crown) and larch (light and airy, short tufts on long branches); build_trees.py guesses which from
// the photo colour, the crown shape and the elevation.
// Close up a tree is built like a real one: a trunk, whorls of branches, each branch a card with drawn needles
// (alpha-tested, soft-edged with alpha to coverage), lit as one volume. In the nearby forest each tree is three
// crossed cards with the kind's drawn silhouette. Far away a cone of the same size and colour, and only the taller
// trees of a tile (they are listed tallest first). The needle drawings are made once on a canvas at start-up:
// nothing extra is bundled. One instanced mesh per kind and 1 km tile (250 m cell close up). Read from the bundle.
import * as THREE from 'three';

const NEAR_M = 1300; // tiles closer than this are drawn cell by cell, as real tree shapes
const FULL_DETAIL_M = 200; // cells closer than this get the full trees (the rest of the near ones the crossed cards)
const FAR_M = 16000; // beyond this a tile's trees are not drawn (the photo shows the forest)
const FULL_M = 3500; // every tree of a tile is drawn up to this distance, then fewer and fewer
const KINDS = 3; // 0 spruce, 1 stone pine, 2 larch

// Small deterministic random numbers for the shapes and drawings.
function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}

// ---- the needle atlas: 1024 x 1024, grey needles on transparent, tinted per tree in the shader ----
// Regions (u0, v0, u1, v1 in 0..1, v down as drawn):
const ATLAS = {
  spruce: [0, 0, 0.5, 0.25], // one spruce branch, stem along x from the trunk (left) to the tip (right)
  larch: [0.5, 0, 1, 0.25], // one larch branch: a thin twig with tufts of short needles
  tuft: [0, 0.25, 0.25, 0.5], // a stone pine tuft: long needles bursting from a point
  tuft2: [0.25, 0.25, 0.5, 0.5],
  solid: [0.97, 0.47, 0.99, 0.49], // opaque white: trunks and cones
  // Whole-tree silhouettes for the crossed cards (trunk at the bottom centre).
  spruceTree: [0, 0.5, 1 / 3, 1],
  pineTree: [1 / 3, 0.5, 2 / 3, 1],
  larchTree: [2 / 3, 0.5, 1, 1],
};

function drawAtlas() {
  const S = 1024;
  const cv = document.createElement('canvas');
  cv.width = cv.height = S;
  const g = cv.getContext('2d');
  const rand = rng(99);
  const px = (r) => [r[0] * S, r[1] * S, (r[2] - r[0]) * S, (r[3] - r[1]) * S];
  const needle = (x, y, a, len, w, shade) => {
    g.strokeStyle = `rgb(${shade},${shade},${shade})`;
    g.lineWidth = w;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len);
    g.stroke();
  };
  g.lineCap = 'round';

  // Spruce branch (a frond): a stem with side twigs sweeping towards the tip, each twig thick with short needles
  // all round it. Drawn in two passes: darker needles underneath, lighter ones on top (sky and sun reach those).
  const spruceBranch = (x0, y0, w, h) => {
    const k = w / 512;
    const mid = y0 + h * 0.5;
    const stem = (t) => [x0 + t * w * 0.97, mid + t * t * h * 0.06];
    const twigs = [];
    for (let i = 0; i < 52; i++) {
      const t = 0.04 + (i / 52) * 0.9 + (rand() - 0.5) * 0.02;
      const [sx, sy] = stem(t);
      const side = i % 2 ? -1 : 1;
      const span = h * 0.5 * (1 - t * 0.6) * (0.55 + 0.5 * rand());
      const ang = side * (0.5 + 0.6 * rand()) * (1 - 0.3 * t) + 0.12; // twigs hang a little
      twigs.push([sx, sy, sx + Math.cos(ang) * span * 0.75, sy + Math.sin(ang) * span * 0.85]);
    }
    twigs.push([x0, mid, x0 + w * 0.97, mid + h * 0.06]);
    for (let pass = 0; pass < 2; pass++) {
      for (const [ax, ay, bx, by] of twigs) {
        const len = Math.hypot(bx - ax, by - ay);
        const n = Math.max(8, Math.round(len / (2.2 * k)));
        const dir = Math.atan2(by - ay, bx - ax);
        for (let j = 0; j < n; j++) {
          const f = j / n;
          const x = ax + (bx - ax) * f;
          const y = ay + (by - ay) * f;
          const nl = (9 + 6 * rand()) * k * (1 - f * 0.45);
          for (const sd of [-1, 1]) {
            const a = dir + sd * (0.7 + 0.5 * rand()) + (rand() - 0.5) * 0.3;
            const shade = pass === 0 ? 45 + 35 * rand() : 110 + 110 * rand() * (1 - f * 0.3);
            needle(x, y, a, nl, (pass === 0 ? 3.2 : 2.0) * k * 1.6, shade);
          }
        }
      }
    }
    g.strokeStyle = 'rgb(75,58,46)';
    g.lineWidth = 4 * k;
    g.beginPath();
    for (let t = 0; t <= 1; t += 0.05) { const [x, y] = stem(t); t ? g.lineTo(x, y) : g.moveTo(x, y); }
    g.stroke();
  };

  // Larch branch: a long, thin twig with short side twigs; along them, knots each carrying a tuft of 20-40 soft
  // needles (larch needles grow in such rosettes).
  const larchBranch = (x0, y0, w, h) => {
    const k = w / 512;
    const mid = y0 + h * 0.5;
    const pts = [];
    g.strokeStyle = 'rgb(95,74,58)';
    g.lineWidth = 3 * k;
    g.beginPath();
    g.moveTo(x0, mid);
    g.quadraticCurveTo(x0 + w * 0.5, mid - h * 0.04, x0 + w * 0.98, mid + h * 0.1);
    g.stroke();
    // Side twigs at irregular places and angles, some long, some stubs, bending at random.
    for (let i = 0; i < 22; i++) {
      const t = 0.06 + 0.9 * rand();
      const sx = x0 + t * w;
      const sy = mid + t * t * h * 0.1;
      const side = rand() < 0.5 ? -1 : 1;
      const L = (0.25 + 0.75 * rand()) * (1 - t * 0.5);
      const ang = side * (0.35 + 0.9 * rand());
      const ex = sx + Math.cos(ang) * w * 0.16 * L;
      const ey = sy + Math.sin(ang) * h * 0.45 * L;
      g.lineWidth = 1.4 * k;
      g.beginPath(); g.moveTo(sx, sy); g.quadraticCurveTo((sx + ex) / 2 + (rand() - 0.5) * 10 * k, (sy + ey) / 2, ex, ey); g.stroke();
      const knots = 1 + Math.floor(rand() * 4);
      for (let j = 0; j < knots; j++) { const f = 0.3 + 0.7 * rand(); pts.push([sx + (ex - sx) * f, sy + (ey - sy) * f]); }
      if (rand() < 0.5) pts.push([sx, sy]);
    }
    for (const [x, y] of pts) {
      const n = 18 + 22 * rand();
      const sz = 0.7 + 0.6 * rand();
      for (let j = 0; j < n; j++) needle(x, y, rand() * Math.PI * 2, (8 + 9 * rand()) * k * sz, 2.2 * k * 1.4, 115 + 125 * rand());
    }
  };

  // Stone pine tuft: long needles (in fives) bursting forward and up from one point, dense, slightly curved.
  const tuft = (x0, y0, w, h, seed) => {
    const r2 = rng(seed);
    const cx = x0 + w / 2;
    const cy = y0 + h * 0.62;
    for (let k = 0; k < 2; k++) {
      for (let i = 0; i < 260; i++) {
        const a = -Math.PI / 2 + (r2() - 0.5) * 2.6;
        const len = (0.25 + 0.25 * r2()) * w;
        const shade = k === 0 ? 85 + 40 * r2() : 150 + 100 * r2();
        g.strokeStyle = `rgb(${shade},${shade},${shade})`;
        g.lineWidth = k === 0 ? 2.4 : 1.4;
        g.beginPath();
        g.moveTo(cx + (r2() - 0.5) * 8, cy + (r2() - 0.5) * 8);
        const bend = (r2() - 0.5) * 0.5;
        g.quadraticCurveTo(cx + Math.cos(a + bend) * len * 0.5, cy + Math.sin(a + bend) * len * 0.5, cx + Math.cos(a) * len, cy + Math.sin(a) * len);
        g.stroke();
      }
    }
  };

  let [x, y, w, h] = px(ATLAS.spruce);
  spruceBranch(x + 4, y + 6, w - 8, h - 12);
  [x, y, w, h] = px(ATLAS.larch);
  larchBranch(x + 4, y + 6, w - 8, h - 12);
  [x, y, w, h] = px(ATLAS.tuft);
  tuft(x, y, w, h, 3);
  [x, y, w, h] = px(ATLAS.tuft2);
  tuft(x, y, w, h, 8);
  [x, y, w, h] = px(ATLAS.solid);
  g.fillStyle = '#fff';
  g.fillRect(x, y, w, h);

  // Silhouettes, side view: a dark inner cone, then the branches drawn again at the tree's whorls (both sides and
  // a few pointing at the viewer, shorter), smaller towards the top.
  const sil = (r, kind) => {
    const [X, Y, W, H] = px(r);
    const cx = X + W / 2;
    const base = Y + H - 4;
    const tall = H - 10;
    g.strokeStyle = 'rgb(80,62,50)';
    g.lineWidth = 6;
    g.beginPath(); g.moveTo(cx, base); g.lineTo(cx, base - tall * 0.97); g.stroke();
    if (kind === 1) {
      // stone pine: a tall round crown of tufts over a dark core
      g.fillStyle = 'rgb(60,60,60)';
      g.beginPath(); g.ellipse(cx, base - tall * 0.6, W * 0.3, tall * 0.33, 0, 0, Math.PI * 2); g.fill();
      const t = px(ATLAS.tuft);
      for (let i = 0; i < 110; i++) {
        const f = 0.24 + 0.74 * rand();
        const wid = Math.sin(Math.min(1, (f - 0.2) / 0.8) * Math.PI) ** 0.6 * W * 0.42;
        const s = W * (0.17 + 0.1 * rand());
        g.drawImage(cv, t[0], t[1], t[2], t[3], cx + (rand() * 2 - 1) * wid - s / 2, base - f * tall - s * 0.6, s, s);
      }
      return;
    }
    g.fillStyle = kind === 2 ? 'rgba(0,0,0,0)' : 'rgb(55,55,55)';
    g.beginPath(); g.moveTo(cx, base - tall); g.lineTo(cx + W * 0.2, base - tall * 0.12); g.lineTo(cx - W * 0.2, base - tall * 0.12); g.fill();
    const src = px(kind === 2 ? ATLAS.larch : ATLAS.spruce);
    const whorls = kind === 2 ? 14 : 22;
    for (let i = 0; i < whorls; i++) {
      const f = 0.1 + 0.88 * (i / whorls);
      const reach = W * 0.49 * (1 - f) ** (kind === 2 ? 1.05 : 0.95) + W * 0.04;
      const yy = base - f * tall;
      for (const side of [-1, 1, -0.5, 0.5]) {
        g.save();
        g.translate(cx, yy + (Math.abs(side) < 1 ? -4 : 0));
        g.scale(side, 1);
        g.rotate(0.15 + (kind === 2 ? 0.2 : 0.08) * rand()); // drooping
        g.drawImage(cv, src[0], src[1], src[2], src[3], 0, -reach * 0.3, reach, reach * 0.6);
        g.restore();
      }
    }
  };
  sil(ATLAS.spruceTree, 0);
  sil(ATLAS.pineTree, 1);
  sil(ATLAS.larchTree, 2);

  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.NoColorSpace; // grey shades used as plain numbers
  tex.flipY = false; // v as drawn: 0 at the top of the canvas
  tex.anisotropy = 4;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  return tex;
}

// ---- geometry, in tree units: 1 tall, crown radius 1 at its widest, y = 0 the ground ----
// Attributes: normal (already bent towards "out of the crown", so the whole crown shades as one soft volume),
// uv (into the atlas), aPart = 0 trunk, else 1 + how far out from the stem (0 at the stem, 1 at the tips).
class Shape {
  constructor() { this.pos = []; this.span = []; this.nor = []; this.uv = []; this.part = []; this.idx = []; }
  // position: a point on the tree's frame (scaled by crown radius across, height up); span: the offset of a card's
  // corner from that point, in crown radii in every direction, so a card keeps its shape on a slim or a broad tree.
  v(x, y, z, n, u, vv, p, span = [0, 0, 0]) {
    const l = Math.hypot(n[0], n[1], n[2]) || 1;
    this.pos.push(x, y, z); this.span.push(...span); this.nor.push(n[0] / l, n[1] / l, n[2] / l); this.uv.push(u, vv); this.part.push(p);
    return this.pos.length / 3 - 1;
  }
  trunk(top, r = 0.045, sides = 6) {
    const [u0, v0, u1, v1] = ATLAS.solid;
    const u = (u0 + u1) / 2;
    const vv = (v0 + v1) / 2;
    for (let s = 0; s < sides; s++) {
      const a0 = (s / sides) * Math.PI * 2;
      const a1 = ((s + 1) / sides) * Math.PI * 2;
      const [c0, s0, c1, s1] = [Math.cos(a0), Math.sin(a0), Math.cos(a1), Math.sin(a1)];
      const a = this.v(c0 * r, -0.08, s0 * r, [c0, 0, s0], u, vv, 0);
      const b = this.v(c1 * r, -0.08, s1 * r, [c1, 0, s1], u, vv, 0);
      const c = this.v(c0 * r * 0.4, top, s0 * r * 0.4, [c0, 0, s0], u, vv, 0);
      const d = this.v(c1 * r * 0.4, top, s1 * r * 0.4, [c1, 0, s1], u, vv, 0);
      this.idx.push(a, c, b, b, c, d);
    }
  }
  // A dark cone inside the crown, wrapped in the needle drawing (so it has holes, like the inner shoots of a real
  // tree), so the gaps between branches show shade, not the sky.
  core(y0, y1, r, sides = 6, region = ATLAS.spruce) {
    const [u0, v0, u1, v1] = region;
    const rings = 3;
    const ids = [];
    for (let i = 0; i <= rings; i++) {
      const f = i / rings;
      const y = y0 + (y1 - y0) * f;
      const rr = r * (1 - f) + 0.01;
      for (let k = 0; k <= sides; k++) {
        const a = (k / sides) * Math.PI * 2;
        const n = [Math.cos(a), 0.5, Math.sin(a)];
        ids.push(this.v(Math.cos(a) * rr, y, Math.sin(a) * rr, n, u0 + (u1 - u0) * (1 - f), v0 + (v1 - v0) * (k % 2), 1.0));
      }
    }
    for (let i = 0; i < rings; i++) {
      for (let k = 0; k < sides; k++) {
        const a0 = i * (sides + 1) + k;
        const b0 = a0 + sides + 1;
        this.idx.push(a0, b0, a0 + 1, a0 + 1, b0, b0 + 1);
      }
    }
  }
  // A branch card: from the stem at (0, y) out along angle a to length len, drooping, `w` wide, textured with
  // atlas region r (stem along u). Bent in two segments so it arches. Tilted about its own axis by `roll`.
  card(y, a, len, w, droop, roll, r, crownC) {
    const [u0, v0, u1, v1] = r;
    const dx = Math.cos(a);
    const dz = Math.sin(a);
    // side vector (horizontal, across the branch), rolled about the branch
    const sx = -dz * Math.cos(roll);
    const sy = Math.sin(roll);
    const sz = dx * Math.cos(roll);
    const pts = [0, 0.5, 1].map((t) => [dx * len * t, y - droop * len * t * t, dz * len * t]);
    const ids = [];
    pts.forEach((p, k) => {
      const t = k / 2;
      const out = t;
      for (const side of [-1, 1]) {
        const off = [sx * w * 0.5 * side, sy * w * 0.5 * side, sz * w * 0.5 * side];
        // Normal: away from the crown's centre line, a little up (sky light).
        const n = [p[0] + off[0], (p[1] - crownC) * 0.6 + 0.35, p[2] + off[2]];
        ids.push(this.v(p[0], p[1], p[2], n, u0 + (u1 - u0) * t, side < 0 ? v0 : v1, 1 + Math.min(1, out * 0.9 + 0.1), off));
      }
    });
    for (let k = 0; k < 2; k++) {
      const a0 = ids[k * 2];
      const a1 = ids[k * 2 + 1];
      const b0 = ids[k * 2 + 2];
      const b1 = ids[k * 2 + 3];
      this.idx.push(a0, b0, a1, a1, b0, b1);
    }
  }
  // A free tuft card facing out of the crown at point c (stone pine), size s.
  tuftCard(c, s, r, crownC, rand) {
    const [u0, v0, u1, v1] = r;
    let nx = c[0];
    let ny = (c[1] - crownC) * 1.2 + 0.2;
    let nz = c[2];
    const l = Math.hypot(nx, ny, nz) || 1;
    nx /= l; ny /= l; nz /= l;
    // two axes across the normal, turned randomly
    const up = Math.abs(ny) > 0.9 ? [1, 0, 0] : [0, 1, 0];
    let ax = [up[1] * nz - up[2] * ny, up[2] * nx - up[0] * nz, up[0] * ny - up[1] * nx];
    let al = Math.hypot(...ax);
    ax = ax.map((q) => q / al);
    let bx = [ny * ax[2] - nz * ax[1], nz * ax[0] - nx * ax[2], nx * ax[1] - ny * ax[0]];
    const tw = rand() * Math.PI;
    const A = ax.map((q, i) => q * Math.cos(tw) + bx[i] * Math.sin(tw));
    const B = ax.map((q, i) => -q * Math.sin(tw) + bx[i] * Math.cos(tw));
    const out = Math.min(1, Math.hypot(c[0], c[2]));
    const ids = [[-1, -1, u0, v1], [1, -1, u1, v1], [-1, 1, u0, v0], [1, 1, u1, v0]].map(([p, q, u, vv]) =>
      this.v(c[0], c[1], c[2], [nx, ny, nz], u, vv, 1 + out, [(A[0] * p + B[0] * q) * s, (A[1] * p + B[1] * q) * s, (A[2] * p + B[2] * q) * s]));
    this.idx.push(ids[0], ids[1], ids[2], ids[2], ids[1], ids[3]);
  }
  // Three crossed vertical cards with a whole-tree silhouette (the nearby forest).
  crossed(r) {
    const [u0, v0, u1, v1] = r;
    for (let k = 0; k < 3; k++) {
      const a = (k / 3) * Math.PI;
      const dx = Math.cos(a);
      const dz = Math.sin(a);
      const ids = [[-1, 0, u0, v1], [1, 0, u1, v1], [-1, 1, u0, v0], [1, 1, u1, v0]].map(([p, y, u, vv]) =>
        this.v(dx * p, y, dz * p, [dx * p, 0.3 + y * 0.4, dz * p], u, vv, 1 + Math.abs(p) * 0.8 + y * 0.2));
      this.idx.push(ids[0], ids[1], ids[2], ids[2], ids[1], ids[3]);
    }
  }
  geometry() {
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3));
    g.setAttribute('aSpan', new THREE.Float32BufferAttribute(this.span, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    g.setAttribute('aPart', new THREE.Float32BufferAttribute(this.part, 1));
    g.setIndex(this.idx);
    return g;
  }
}

// Full trees. Spruce: whorls of 5-6 drooping branches, longest low down, a leader at the top.
function spruce() {
  const s = new Shape();
  const rand = rng(11);
  s.trunk(0.97, 0.045);
  s.core(0.12, 0.92, 0.3);
  const whorls = 12;
  for (let i = 0; i < whorls; i++) {
    const f = i / whorls;
    const y = 0.1 + 0.86 * f;
    const len = (1 - f) ** 0.95 * (0.88 + 0.12 * rand()) + 0.05;
    const n = f > 0.8 ? 4 : 5;
    for (let b = 0; b < n; b++) {
      const a = (b / n) * Math.PI * 2 + i * 0.9 + (rand() - 0.5) * 0.4;
      const w = 0.14 + 0.3 * len;
      const droop = 0.05 + 0.05 * rand();
      // Each branch twice: flat (seen from above) and on edge (seen from the side), so it is full from anywhere.
      s.card(y, a, len, w, droop, (rand() - 0.5) * 0.3, ATLAS.spruce, 0.45);
      s.card(y + 0.01, a, len * 0.95, w * 0.8, droop, Math.PI / 2, ATLAS.spruce, 0.45);
    }
  }
  s.card(0.94, 0.3, 0.06, 0.05, -1.2, Math.PI / 2, ATLAS.spruce, 0.45); // the leader
  return s.geometry();
}

// Stone pine: a short trunk, a tall dense crown of tufts that stays wide almost to the top.
function stonePine() {
  const s = new Shape();
  const rand = rng(23);
  s.trunk(0.8, 0.05, 6);
  s.core(0.28, 0.9, 0.45, 7, ATLAS.tuft);
  for (let i = 0; i < 64; i++) {
    const f = 0.25 + 0.72 * rand();
    const wid = Math.sin(Math.min(1, (f - 0.2) / 0.8) * Math.PI) ** 0.6;
    const a = rand() * Math.PI * 2;
    const rr = (0.55 + 0.45 * Math.sqrt(rand())) * wid * 0.85;
    s.tuftCard([Math.cos(a) * rr, f, Math.sin(a) * rr], 0.17 + 0.1 * rand(), rand() < 0.5 ? ATLAS.tuft : ATLAS.tuft2, 0.6, rand);
  }
  return s.geometry();
}

// Larch: a straight stem to the top, fewer, longer, more horizontal branches with gaps between whorls.
function larch() {
  const s = new Shape();
  const rand = rng(37);
  s.trunk(0.98, 0.04);
  s.core(0.2, 0.85, 0.16, 5, ATLAS.larch);
  const whorls = 10;
  for (let i = 0; i < whorls; i++) {
    const f = i / whorls;
    const y = 0.16 + 0.8 * f;
    const len = (1 - f) ** 1.05 * (0.8 + 0.2 * rand()) + 0.04;
    const n = 4;
    for (let b = 0; b < n; b++) {
      const a = (b / n) * Math.PI * 2 + i * 1.3 + (rand() - 0.5) * 0.6;
      const yy = y + (rand() - 0.5) * 0.03;
      const w = 0.14 + 0.3 * len;
      s.card(yy, a, len, w, 0.08, (rand() - 0.5) * 0.4, ATLAS.larch, 0.5);
      s.card(yy + 0.01, a + 0.2, len * 0.9, w * 0.8, 0.08, Math.PI / 2, ATLAS.larch, 0.5);
    }
  }
  return s.geometry();
}

function crossed(kind) {
  const s = new Shape();
  s.crossed([ATLAS.spruceTree, ATLAS.pineTree, ATLAS.larchTree][kind]);
  return s.geometry();
}

// Far: a cone (6 sides), the same for every kind.
function cone() {
  const s = new Shape();
  const [u0, v0, u1, v1] = ATLAS.solid;
  const u = (u0 + u1) / 2;
  const vv = (v0 + v1) / 2;
  const top = s.v(0, 1, 0, [0, 1, 0], u, vv, 1.6);
  const rim = [];
  for (let k = 0; k < 6; k++) {
    const a = (k / 6) * Math.PI * 2;
    rim.push(s.v(Math.cos(a), 0.12, Math.sin(a), [Math.cos(a), 0.6, Math.sin(a)], u, vv, 1.9));
  }
  for (let k = 0; k < 6; k++) s.idx.push(top, rim[(k + 1) % 6], rim[k]);
  return s.geometry();
}

const vertexShader = /* glsl */ `
  attribute float aPart;
  attribute vec3 aSpan;  // a card corner's offset from the frame, in crown radii
  attribute vec3 aAt;    // x, ground y, z (scene metres)
  attribute vec4 aTree;  // height m, crown radius m, turn (rad), seed 0..1
  attribute vec3 aCol;   // photo colour 0..1 (sRGB as stored)
  varying vec3 vN;
  varying vec3 vCol;
  varying vec2 vUv;
  varying float vPart;
  varying float vY;
  varying float vSeed;
  varying float vDist;
  varying vec2 vWXZ;
  void main() {
    float h = aTree.x;
    float r = aTree.y;
    float c = cos(aTree.z), s = sin(aTree.z);
    vec3 p = position;
    p.xz = mat2(c, -s, s, c) * p.xz;
    float trunk = step(aPart, 0.5);
    float tw = max(0.12, h / 60.0) / 0.045; // the trunk follows the height, not the crown
    vec3 scale = mix(vec3(r, h, r), vec3(tw, h, tw), trunk);
    vec3 sp = aSpan;
    sp.xz = mat2(c, -s, s, c) * sp.xz;
    vec3 local = p * scale + sp * r;
    // A slight lean of each tree (still: the map draws on demand).
    local.xz += vec2(sin(aTree.w * 40.0), cos(aTree.w * 31.0)) * 0.01 * h * position.y * position.y;
    vec3 n = normal;
    n.xz = mat2(c, -s, s, c) * n.xz;
    vN = normalize(n / scale);
    vCol = aCol;
    vUv = uv;
    vPart = aPart;
    vY = position.y;
    vSeed = aTree.w;
    vWXZ = aAt.xz;
    vec4 mv = modelViewMatrix * vec4(aAt + local, 1.0);
    vDist = -mv.z;
    gl_Position = projectionMatrix * mv;
  }
`;

const fragmentShader = /* glsl */ `
  uniform vec3 uSun, uFog;
  uniform float uFogNear, uFogFar, uTopoMix, uKind;
  uniform sampler2D uNeedles;
  uniform vec4 uFocus;
  uniform float uFocusOp;
  varying vec2 vWXZ;
  varying vec3 vN;
  varying vec3 vCol;
  varying vec2 vUv;
  varying float vPart;
  varying float vY;
  varying float vSeed;
  varying float vDist;
  void main() {
    vec4 t = texture2D(uNeedles, vUv);
    // Smaller mip levels average the needles with the gaps, so the alpha fades and a cut-out thins with distance;
    // lift it by the mip level so a tree keeps its fullness as it gets smaller.
    vec2 dx = dFdx(vUv * 1024.0), dy = dFdy(vUv * 1024.0);
    float lod = max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy))));
    if (t.a * (1.0 + 0.45 * lod) < 0.42) discard;
    vec3 n = normalize(vN); // crown normals: the same on both sides of a card, the crown is lit as a volume
    vec3 sun = normalize(uSun);
    vec3 col;
    float sunK;
    if (vPart < 0.5) {
      col = mix(vec3(0.3, 0.22, 0.16), vec3(0.22, 0.17, 0.14), uKind == 1.0 ? 0.7 : 0.0);
      sunK = max(dot(n, sun), 0.0);
    } else {
      float out_ = clamp(vPart - 1.0, 0.0, 1.0);
      // The photo sees the crown from above, sunlit and shaded sides together: its colour is the crown's
      // average. The drawn needles carry their own light and dark; deep inside and low down the crown is darker.
      float inner = mix(0.5, 1.08, out_) * mix(0.78, 1.06, vY) * (uKind == 1.0 ? 1.18 : 1.0); // stone pines: tufts catch light
      // A little variety from tree to tree, as in a real stand.
      vec3 tint = vCol * (0.92 + 0.16 * vSeed) * vec3(1.0, 1.0 + 0.04 * (vSeed - 0.5), 1.0);
      col = tint * 1.42 * inner * mix(0.72, 1.06, t.r) * (vPart < 1.01 ? 0.62 : 1.0); // the inner cone: in shade
      // Wrapped sun (light passes through the needles) and a touch of back light at the rim.
      sunK = max((dot(n, sun) + 0.45) / 1.45, 0.0) * mix(0.6, 1.0, out_);
    }
    float sky = 0.5 + 0.5 * n.y;
    vec3 amb = mix(vec3(0.33, 0.31, 0.27), vec3(0.48, 0.55, 0.66), sky);
    col *= amb + vec3(1.0, 0.95, 0.86) * 0.7 * sunK;
    col = mix(col, vec3(0.55, 0.66, 0.5), uTopoMix * 0.85); // on the topo map: plain wood green
    if (uFocusOp > 0.0) { // outside a framed scan area: haze, like the ground (src/terrain.js)
      vec2 o = max(uFocus.xy - vWXZ, vWXZ - uFocus.zw);
      float l = dot(col, vec3(0.299, 0.587, 0.114));
      col = mix(col, mix(vec3(l), uFog, 0.75), smoothstep(0.0, 140.0, max(o.x, o.y)) * uFocusOp * 0.9);
    }
    float f = smoothstep(uFogNear, uFogFar, vDist);
    gl_FragColor = vec4(mix(clamp(col, 0.0, 1.0), uFog, f * 0.8), 1.0);
  }
`;

// Cells: each 1 km tile is cut into CELLS x CELLS squares for the nearby levels of detail.
const CELLS = 4; // 250 m
const CELL_M = 1000 / CELLS;

export class Trees {
  constructor({ geo, scene, base, invalidate }) {
    Object.assign(this, { geo, scene, base, invalidate });
    this.group = new THREE.Group();
    this.group.name = 'trees';
    this.chunks = [];
    this.count = 0;
    this.drawn = 0;
    this.kinds = [0, 0, 0];
  }

  async init(base = 'data/trees/') {
    let idx;
    let buf;
    try {
      idx = await (await fetch(base + 'index.json')).json();
      buf = await (await fetch(base + 'trees.bin')).arrayBuffer();
      if (!idx.chunks?.length || buf.byteLength < idx.count * idx.stride) throw new Error('bad tree data');
    } catch (e) {
      console.warn('[summit] no trees:', e.message);
      return false;
    }
    this.geos = [[spruce(), stonePine(), larch()], [crossed(0), crossed(1), crossed(2)]];
    this.cone = cone();
    this.tris = this.geos.map((g) => g.map((x) => x.index.count / 3));
    this.needles = drawAtlas();
    const u = this.base.material.uniforms;
    this.materials = [0, 1, 2].map((k) => new THREE.ShaderMaterial({
      vertexShader, fragmentShader, side: THREE.DoubleSide,
      uniforms: { uSun: u.uSun, uFog: u.uFog, uFogNear: u.uFogNear, uFogFar: u.uFogFar, uTopoMix: u.uTopoMix, uKind: { value: k }, uNeedles: { value: this.needles }, uFocus: u.uFocus, uFocusOp: u.uFocusOp },
    }));
    const dv = new DataView(buf);
    const { geo } = this;
    for (const ch of idx.chunks) {
      const [e0, , , n1] = ch.bbox_lv95;
      const nw = geo.lv95ToScene(e0, n1);
      const c = { id: ch.id, x: nw.x + 500, z: nw.z + 500, nw, parts: [], cells: null, seated: '' };
      // Per kind: one buffer for the tile, tallest first, so a far tile drawn thin keeps its big trees.
      const lists = [[], [], []];
      for (let i = 0; i < ch.count; i++) {
        const o = (ch.offset + i) * idx.stride;
        lists[Math.min(KINDS - 1, dv.getUint8(o + 9))].push(o);
      }
      lists.forEach((list, kind) => {
        if (!list.length) return;
        list.sort((a, b) => dv.getUint8(b + 4) - dv.getUint8(a + 4));
        const p = this.pack(list, dv, nw);
        p.kind = kind;
        p.far = this.mesh(this.cone, p, kind);
        c.parts.push(p);
        this.kinds[kind] += p.n;
        this.count += p.n;
      });
      this.chunks.push(c);
    }
    this.chunks.forEach((c) => this.seat(c));
    this.scene.add(this.group);
    this.sphere = new THREE.Sphere();
    this.frustum = new THREE.Frustum();
    this.m4 = new THREE.Matrix4();
    this.invalidate();
    return true;
  }

  // Instance attributes for a list of record offsets.
  pack(list, dv, nw) {
    const n = list.length;
    const at = new Float32Array(n * 3);
    const tree = new Float32Array(n * 4);
    const col = new Float32Array(n * 3);
    list.forEach((o, k) => {
      const x = nw.x + (dv.getUint16(o, true) / 65535) * 1000;
      const z = nw.z + (dv.getUint16(o + 2, true) / 65535) * 1000;
      const seed = ((Math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1 + 1) % 1;
      at[k * 3] = x;
      at[k * 3 + 2] = z;
      tree[k * 4] = dv.getUint8(o + 4) * 0.2;
      tree[k * 4 + 1] = dv.getUint8(o + 5) * 0.05;
      tree[k * 4 + 2] = seed * Math.PI * 2;
      tree[k * 4 + 3] = seed;
      for (let j = 0; j < 3; j++) col[k * 3 + j] = dv.getUint8(o + 6 + j) / 255;
    });
    return {
      n, at,
      attrs: {
        aAt: new THREE.InstancedBufferAttribute(at, 3),
        aTree: new THREE.InstancedBufferAttribute(tree, 4),
        aCol: new THREE.InstancedBufferAttribute(col, 3),
      },
    };
  }

  mesh(g, p, kind) {
    const geom = g.clone();
    for (const [k, a] of Object.entries(p.attrs)) geom.setAttribute(k, a);
    geom.instanceCount = p.n;
    const m = new THREE.Mesh(geom, this.materials[kind]);
    m.frustumCulled = false; // culled per tile and cell below (the instances are not in the geometry's bounds)
    m.raycast = () => {};
    m.visible = false;
    this.group.add(m);
    return m;
  }

  // The cells of a tile, made the first time the camera comes near it: the same trees, grouped by 250 m square,
  // each with a full and a light mesh. They stay (a tile's worth is small).
  cellsOf(c) {
    if (c.cells) return c.cells;
    c.cells = [];
    for (let j = 0; j < CELLS; j++) {
      for (let i = 0; i < CELLS; i++) {
        const cell = { x: c.nw.x + (i + 0.5) * CELL_M, z: c.nw.z + (j + 0.5) * CELL_M, parts: [] };
        for (const p of c.parts) {
          const idxs = [];
          for (let k = 0; k < p.n; k++) {
            const ci = Math.min(CELLS - 1, Math.floor((p.at[k * 3] - c.nw.x) / CELL_M));
            const cj = Math.min(CELLS - 1, Math.floor((p.at[k * 3 + 2] - c.nw.z) / CELL_M));
            if (ci === i && cj === j) idxs.push(k);
          }
          if (!idxs.length) continue;
          const sub = { n: idxs.length, kind: p.kind, attrs: {} };
          for (const [name, a] of Object.entries(p.attrs)) {
            const w = a.itemSize;
            const arr = new Float32Array(idxs.length * w);
            idxs.forEach((k, q) => { for (let t = 0; t < w; t++) arr[q * w + t] = a.array[k * w + t]; });
            sub.attrs[name] = new THREE.InstancedBufferAttribute(arr, w);
          }
          sub.at = sub.attrs.aAt.array;
          sub.full = this.mesh(this.geos[0][p.kind], sub, p.kind);
          sub.light = this.mesh(this.geos[1][p.kind], sub, p.kind);
          cell.parts.push(sub);
        }
        c.cells.push(cell);
      }
    }
    c.seated = ''; // the cells' copies need their ground too
    this.seat(c);
    return c.cells;
  }

  // Each tree stands on the ground as drawn: the 2 m detail tile where it is shown, else the map's own mesh.
  // `seated` records which, so a tile is only redone when its ground changes.
  seat(c) {
    const { geo } = this;
    const fine = geo.fine?.(c.x, c.z) != null;
    const key = fine ? 'fine' : 'mesh';
    if (c.seated === key) return false;
    let lo = Infinity;
    let hi = -Infinity;
    const place = (p) => {
      const a = p.at;
      for (let k = 0; k < p.n; k++) {
        const y = (fine ? geo.fine(a[k * 3], a[k * 3 + 2]) : null) ?? geo.meshAt(a[k * 3], a[k * 3 + 2]);
        a[k * 3 + 1] = y - 0.4;
        if (y < lo) lo = y;
        if (y > hi) hi = y;
      }
      p.attrs.aAt.needsUpdate = true;
    };
    c.parts.forEach(place);
    c.cells?.forEach((cell) => {
      const l0 = lo;
      const h0 = hi;
      lo = Infinity; hi = -Infinity;
      cell.parts.forEach(place);
      cell.y = (lo + hi + 40) / 2;
      cell.radius = Math.hypot(CELL_M * 0.71, (hi + 40 - lo) / 2);
      lo = Math.min(lo, l0); hi = Math.max(hi, h0);
    });
    c.y = (lo + hi + 40) / 2;
    c.radius = Math.hypot(710, (hi + 40 - lo) / 2);
    c.seated = key;
    return true;
  }

  // The detail tiles changed: re-seat the tiles of trees whose ground is now drawn differently.
  reseat() {
    let any = false;
    for (const c of this.chunks) any = this.seat(c) || any;
    if (any) this.invalidate();
  }

  // Before each frame: which tiles and cells to draw, at which detail, and how many of a far tile's trees.
  update(camera) {
    if (!this.chunks.length) return;
    camera.updateMatrixWorld();
    this.m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    this.frustum.setFromProjectionMatrix(this.m4);
    const cam = camera.position;
    let drawn = 0;
    let full = 0;
    let tris = 0;
    const seen = (x, y, z, r) => { this.sphere.center.set(x, y, z); this.sphere.radius = r; return this.frustum.intersectsSphere(this.sphere); };
    for (const c of this.chunks) {
      const d = Math.max(0, Math.hypot(cam.x - c.x, cam.y - c.y, cam.z - c.z) - 710);
      const show = d < FAR_M && seen(c.x, c.y, c.z, c.radius);
      const close = show && d < NEAR_M;
      for (const p of c.parts) {
        p.far.visible = show && !close;
        if (p.far.visible) {
          const k = d < FULL_M ? p.n : Math.max(1, Math.round(p.n * (FULL_M / d) ** 2));
          p.far.geometry.instanceCount = k;
          drawn += k;
          tris += k * this.cone.index.count / 3;
        }
      }
      if (!close && !c.cells) continue;
      for (const cell of close ? this.cellsOf(c) : c.cells) {
        const dc = Math.max(0, Math.hypot(cam.x - cell.x, cam.y - cell.y, cam.z - cell.z) - CELL_M * 0.71);
        const on = close && seen(cell.x, cell.y, cell.z, cell.radius);
        for (const p of cell.parts) {
          p.full.visible = on && dc < FULL_DETAIL_M;
          p.light.visible = on && !p.full.visible;
          if (!on) continue;
          drawn += p.n;
          if (p.full.visible) full += p.n;
          tris += p.n * this.tris[p.full.visible ? 0 : 1][p.kind];
        }
      }
    }
    this.drawn = drawn;
    this.full = full;
    this.frameTris = tris;
  }
}
