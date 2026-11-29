// The horizon ring: a coarse 100 x 100 km terrain around the map (public/data/horizon/, see its README), so that a
// view from the ground ends in the real skyline instead of at the map's edge. One 200 m grid in 25 pieces (so the
// ones behind the camera are skipped), painted colour, a normal texture built here, the earth's curvature, haze.
// It steps aside inside the map itself. Read from the bundle, nothing from the network.
import * as THREE from 'three';
import { ktxLoader } from './detail.js';
import { freeAfterUpload } from './lowmem.js';

const BASE = 'data/horizon/';
const STRIDE = 2; // every second 100 m post
const PIECE = 100; // quads per piece and side
const INSET = 40; // m: the ring reaches this far into the map, under its rim

const vertexShader = /* glsl */ `
  uniform float uHalf;
  varying vec2 vUv;
  varying vec2 vXZ;
  varying float vDist;
  void main() {
    vec3 p = position;
    vXZ = p.xz;
    vUv = (p.xz + uHalf) / (2.0 * uHalf);
    // The earth curves away: 125 m at 40 km (0.87 allows for refraction).
    float d = distance(p.xz, cameraPosition.xz);
    p.y -= d * d / (2.0 * 6371000.0) * 0.87;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vDist = -mv.z;
    gl_Position = projectionMatrix * mv;
  }
`;

const fragmentShader = /* glsl */ `
  uniform sampler2D uColor, uNormal;
  uniform vec2 uHole;
  uniform vec3 uSun, uFog;
  uniform float uFogNear, uFogFar, uTopoMix;
  varying vec2 vUv;
  varying vec2 vXZ;
  varying float vDist;
  void main() {
    if (abs(vXZ.x) < uHole.x && abs(vXZ.y) < uHole.y) discard;
    vec3 n = normalize(texture2D(uNormal, vUv).xyz * 2.0 - 1.0);
    vec3 col = texture2D(uColor, vUv).rgb;
    // With the topo map on, the ring turns to pale paper so it does not pass for map.
    col = mix(col, vec3(0.86, 0.87, 0.84), uTopoMix * 0.85);
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    col *= mix(0.66 + 0.5 * lambert, 0.5 + 0.68 * lambert, uTopoMix);
    col = (col - 0.5) * 1.1 + 0.5;
    // Far ranges go blue before they fade into the sky.
    col = mix(col, vec3(0.56, 0.68, 0.84), 0.45 * smoothstep(22000.0, 70000.0, vDist));
    col = clamp(col, 0.0, 1.0);
    float f = smoothstep(uFogNear, uFogFar, vDist);
    gl_FragColor = vec4(mix(col, uFog, f * 0.8), 1.0);
  }
`;

export class Horizon {
  constructor({ geo, renderer, scene, base, invalidate }) {
    Object.assign(this, { geo, renderer, scene, base, invalidate });
    this.group = new THREE.Group();
    this.group.name = 'horizon';
    this.triangles = 0;
  }

  // Without the folder (an older bundle) the map simply ends at its edge, as before.
  async init() {
    let meta, buf, color;
    try {
      meta = await (await fetch(BASE + 'horizon.json')).json();
      [buf, color] = await Promise.all([
        fetch(BASE + 'horizon_u16.bin').then((r) => { if (!r.ok) throw new Error('heights'); return r.arrayBuffer(); }),
        ktxLoader(this.renderer).loadAsync(BASE + (meta.color || 'horizon.ktx2')),
      ]);
    } catch (e) {
      console.warn('[summit] no horizon ring:', e.message);
      return false;
    }
    const { geo } = this;
    const W = meta.width;
    const H = meta.height;
    const cell = meta.cell_m;
    const [e0, n0, e1, n1] = meta.bbox_lv95;
    const u16 = new Uint16Array(buf);
    const scale = (meta.max_m - meta.min_m) / 65535;
    const hAt = (c, r) => meta.min_m + u16[Math.max(0, Math.min(H - 1, r)) * W + Math.max(0, Math.min(W - 1, c))] * scale;
    const nw = geo.lv95ToScene(e0, n1); // the ring is centred on the map, so this is (-half, -half)
    const half = (e1 - e0) / 2;

    // Normals at every 100 m post: finer than the 200 m mesh, so ridges and valleys still read.
    const nrm = new Uint8Array(W * H * 4);
    for (let r = 0; r < H; r++) {
      for (let c = 0; c < W; c++) {
        const dx = (hAt(c + 1, r) - hAt(c - 1, r)) / (2 * cell);
        const dz = (hAt(c, r + 1) - hAt(c, r - 1)) / (2 * cell);
        const inv = 1 / Math.hypot(dx, 1, dz);
        const i = (r * W + c) * 4;
        nrm[i] = (-dx * inv * 0.5 + 0.5) * 255;
        nrm[i + 1] = (inv * 0.5 + 0.5) * 255;
        nrm[i + 2] = (-dz * inv * 0.5 + 0.5) * 255;
        nrm[i + 3] = 255;
      }
    }
    const normal = new THREE.DataTexture(nrm, W, H, THREE.RGBAFormat);
    normal.magFilter = THREE.LinearFilter;
    normal.minFilter = THREE.LinearMipmapLinearFilter;
    normal.generateMipmaps = true;
    normal.needsUpdate = true;
    freeAfterUpload(normal);
    color.colorSpace = THREE.NoColorSpace; // raw sRGB values, like the map's own photo
    color.anisotropy = 4;
    color.needsUpdate = true;

    const b = this.base.material.uniforms; // sun, fog and the topo fade are the map's own
    const hx = geo.sizeX / 2;
    const hz = geo.sizeZ / 2;
    this.material = new THREE.ShaderMaterial({
      vertexShader, fragmentShader,
      uniforms: {
        uColor: { value: color }, uNormal: { value: normal }, uHalf: { value: half },
        uHole: { value: new THREE.Vector2(hx - INSET, hz - INSET) },
        uSun: b.uSun, uFog: b.uFog, uFogNear: b.uFogNear, uFogFar: b.uFogFar, uTopoMix: b.uTopoMix,
      },
    });

    // Posts: every second one. Inside the map they take the map's own height, so the two meet at the rim.
    const N = Math.floor((W - 1) / STRIDE) + 1;
    const px = (c) => nw.x + (c * STRIDE + 0.5) * cell;
    const pz = (r) => nw.z + (r * STRIDE + 0.5) * cell;
    const y = new Float32Array(N * N);
    for (let r = 0; r < N; r++) {
      for (let c = 0; c < N; c++) {
        const x = px(c);
        const z = pz(r);
        y[r * N + c] = Math.abs(x) < hx && Math.abs(z) < hz ? geo.heightAt(x, z) : hAt(c * STRIDE, r * STRIDE);
      }
    }
    // A quad wholly under the map (well inside its rim) is never seen: leave it out.
    const hidden = (c, r) => Math.max(Math.abs(px(c)), Math.abs(px(c + 1))) < hx - 300 && Math.max(Math.abs(pz(r)), Math.abs(pz(r + 1))) < hz - 300;
    for (let r0 = 0; r0 < N - 1; r0 += PIECE) {
      for (let c0 = 0; c0 < N - 1; c0 += PIECE) {
        const cols = Math.min(PIECE, N - 1 - c0) + 1;
        const rows = Math.min(PIECE, N - 1 - r0) + 1;
        const pos = new Float32Array(cols * rows * 3);
        let lo = Infinity;
        let hi = -Infinity;
        for (let r = 0; r < rows; r++) {
          for (let c = 0; c < cols; c++) {
            const i = (r * cols + c) * 3;
            const h = y[(r0 + r) * N + c0 + c];
            pos[i] = px(c0 + c);
            pos[i + 1] = h;
            pos[i + 2] = pz(r0 + r);
            if (h < lo) lo = h;
            if (h > hi) hi = h;
          }
        }
        const idx = new Uint16Array((cols - 1) * (rows - 1) * 6);
        let k = 0;
        for (let r = 0; r < rows - 1; r++) {
          for (let c = 0; c < cols - 1; c++) {
            if (hidden(c0 + c, r0 + r)) continue;
            const a = r * cols + c;
            const d = a + cols;
            idx[k++] = a; idx[k++] = d; idx[k++] = a + 1;
            idx[k++] = a + 1; idx[k++] = d; idx[k++] = d + 1;
          }
        }
        if (!k) continue;
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
        g.setIndex(new THREE.BufferAttribute(idx.subarray(0, k), 1));
        // Room for the curvature drop (up to about 500 m at the far corners).
        const cx = (px(c0) + px(c0 + cols - 1)) / 2;
        const cz = (pz(r0) + pz(r0 + rows - 1)) / 2;
        const sx = px(c0 + cols - 1) - px(c0);
        const sz = pz(r0 + rows - 1) - pz(r0);
        g.boundingSphere = new THREE.Sphere(new THREE.Vector3(cx, (lo + hi) / 2 - 250, cz), Math.hypot(sx, sz, hi - lo + 500) / 2);
        const m = new THREE.Mesh(g, this.material);
        m.matrixAutoUpdate = false;
        m.renderOrder = -1; // before the map, after the sky
        this.group.add(m);
        this.triangles += k / 3;
      }
    }
    this.scene.add(this.group);
    this.ready = true;
    this.invalidate();
    return true;
  }
}
