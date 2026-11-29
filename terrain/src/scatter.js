// What stands on the ground around the user in the views from where they stand (look-around, first person): tufts
// of grass and loose stones as real 3D shapes, so the ground is more than a painted surface. Placed once per
// standing point (the eye does not walk in these views) from the same clues the ground materials use: the aerial
// photo's colour there and how steep it is. Green and gentle grows grass; grey and bare gets stones; snow, water and
// rock walls get nothing. Two instanced meshes; nothing is fetched (the photo and the rock material are already in).
import * as THREE from 'three';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { LOW, P, scatterPhoto } from './lowmem.js';

const R_GRASS = 34; // m around the eye
const R_STONE = 60;
const TUFTS = Math.round(12000 * P.scatter); // half of each in the low-memory profile (src/lowmem.js)
const STONES = Math.round(600 * P.scatter);

// Deterministic scatter: the same place always grows the same tufts.
function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => {
    s ^= s << 13; s >>>= 0;
    s ^= s >>> 17;
    s ^= s << 5; s >>>= 0;
    return s / 4294967296;
  };
}

// One tuft: eleven thin blades leaning outwards, each two quads tapering to a point. 1 unit = the tuft's height.
function tuftGeometry() {
  const rand = rng(7);
  const pos = [];
  const t = [];
  const idx = [];
  for (let b = 0; b < 11; b++) {
    const yaw = rand() * Math.PI * 2;
    const lean = 0.1 + rand() * 0.7;
    const h = 0.4 + rand() * 0.6;
    const w = 0.022 + rand() * 0.02;
    const ox = (rand() - 0.5) * 0.5;
    const oz = (rand() - 0.5) * 0.5;
    const base = pos.length / 3;
    const steps = [0, 0.5, 1];
    steps.forEach((f, k) => {
      const out = lean * f * f * h; // bends over more towards the tip
      const half = w * (1 - f * 0.55) * (k === 2 ? 0.12 : 1);
      const cx = ox + Math.sin(yaw) * out;
      const cz = oz + Math.cos(yaw) * out;
      const px = Math.cos(yaw) * half;
      const pz = -Math.sin(yaw) * half;
      pos.push(cx - px, f * h, cz - pz, cx + px, f * h, cz + pz);
      t.push(f, f);
    });
    for (let k = 0; k < 2; k++) {
      const a = base + k * 2;
      idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('aT', new THREE.Float32BufferAttribute(t, 1));
  g.setIndex(idx);
  return g;
}

// One stone: a lumpy ball, a little flat, corners knocked off.
function stoneGeometry() {
  let g = new THREE.IcosahedronGeometry(1, 1);
  g.deleteAttribute('normal');
  g.deleteAttribute('uv');
  g = mergeVertices(g, 1e-4); // shared corners, so the stone shades round instead of in facets
  const p = g.attributes.position;
  const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    // Each corner pushed in or out a little by its own amount: angular, like broken rock, not a potato.
    const n = Math.sin(v.x * 12.9898 + v.y * 78.233 + v.z * 37.719) * 43758.5453;
    v.multiplyScalar(0.86 + 0.3 * (n - Math.floor(n)));
    v.y *= 0.62;
    p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  return g;
}

const grassVertex = /* glsl */ `
  attribute float aT;
  attribute vec3 aTint;
  uniform float uTime, uRadius;
  uniform vec3 uEye;
  varying vec3 vCol;
  varying float vT;
  void main() {
    vec4 wp = modelMatrix * instanceMatrix * vec4(position, 1.0);
    vec3 root = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
    float d = distance(root.xz, uEye.xz);
    // A light wind: the tips move, the roots stay.
    float gust = sin(uTime * 1.7 + root.x * 0.35 + root.z * 0.27) + 0.5 * sin(uTime * 3.1 + root.x * 1.3);
    wp.xz += vec2(0.035, 0.02) * gust * aT * aT;
    // Thinning out towards the edge of the patch instead of ending at a line.
    wp.y -= (wp.y - root.y) * smoothstep(uRadius * 0.72, uRadius, d);
    vT = aT;
    vCol = aTint;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;
const grassFragment = /* glsl */ `
  uniform vec3 uSun;
  varying vec3 vCol;
  varying float vT;
  void main() {
    // Dark in the tuft's heart, the colour of the ground's photo along the blade, a dry tip.
    vec3 col = vCol * mix(0.4, 1.06, smoothstep(0.0, 0.85, vT));
    col = mix(col, col * vec3(1.16, 1.06, 0.72), smoothstep(0.55, 1.0, vT) * 0.7);
    col *= 0.86 + 0.2 * clamp(normalize(uSun).y, 0.0, 1.0);
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }
`;

const stoneVertex = /* glsl */ `
  attribute vec3 aTint;
  varying vec3 vCol;
  varying vec3 vN;
  varying vec3 vP;
  varying vec3 vL;
  void main() {
    vec4 wp = modelMatrix * instanceMatrix * vec4(position, 1.0);
    vN = normalize(mat3(modelMatrix) * mat3(instanceMatrix) * normal);
    vP = wp.xyz;
    vL = position;
    vCol = aTint;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;
const stoneFragment = /* glsl */ `
  precision highp sampler2DArray;
  uniform sampler2DArray uMatD;
  uniform vec3 uMatMean[4];
  uniform float uMatOn;
  uniform vec3 uSun;
  varying vec3 vCol;
  varying vec3 vN;
  varying vec3 vP;
  varying vec3 vL;
  void main() {
    vec3 n = normalize(vN);
    vec3 col = vCol;
    if (uMatOn > 0.5) {
      // The photographed rock (layer 2), laid on from three sides so it does not smear round the stone.
      vec3 w = abs(n); w /= (w.x + w.y + w.z);
      vec3 rock = texture(uMatD, vec3(vP.zy * 0.9, 2.0)).rgb * w.x + texture(uMatD, vec3(vP.xz * 0.9, 2.0)).rgb * w.y + texture(uMatD, vec3(vP.xy * 0.9, 2.0)).rgb * w.z;
      // Only the rock photo's light and dark: the stone keeps the grey of the ground it lies on.
      float l = dot(rock, vec3(0.3, 0.5, 0.2)) / dot(uMatMean[2], vec3(0.3, 0.5, 0.2));
      col *= (l - 1.0) * 1.3 + 1.0;
    }
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    col *= 0.5 + 0.72 * lambert;
    col *= mix(0.55, 1.0, smoothstep(-0.25, 0.35, vL.y)); // darker where it sits in the ground
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }
`;

export class Scatter {
  constructor({ geo, scene, base, invalidate }) {
    Object.assign(this, { geo, scene, base, invalidate });
    this.group = new THREE.Group();
    this.group.name = 'scatter';
    this.group.visible = false;
    scene.add(this.group);
    this.at = null; // where the current patch was planted
    this.stale = false;
    this.count = { tufts: 0, stones: 0 };
  }

  // The aerial photo, small, to read a colour from: about 9 m a pixel, enough to tell meadow from scree.
  photo() {
    if (this.px) return this.px;
    // Low-memory profile: a small copy of the photo (the compressed one on the GPU cannot be read back).
    const img = LOW ? scatterPhoto() : this.base.material.uniforms.uSat.value?.image;
    if (!img || !img.width || img.width < 8) return null;
    const w = P.scatterPhotoW;
    const h = Math.round((w * img.height) / img.width);
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, w, h);
    this.px = { w, h, data: ctx.getImageData(0, 0, w, h).data };
    return this.px;
  }

  colourAt(x, z, out) {
    const { w, h, data } = this.px;
    const c = Math.max(0, Math.min(w - 1, Math.floor(((x + this.geo.sizeX / 2) / this.geo.sizeX) * w)));
    const r = Math.max(0, Math.min(h - 1, Math.floor(((z + this.geo.sizeZ / 2) / this.geo.sizeZ) * h)));
    const i = (r * w + c) * 4;
    out[0] = data[i] / 255; out[1] = data[i + 1] / 255; out[2] = data[i + 2] / 255;
    return out;
  }

  ground(x, z) {
    return this.geo.fine?.(x, z) ?? this.geo.meshAt(x, z);
  }

  build() {
    const u = this.base.material.uniforms;
    const tufts = new THREE.InstancedMesh(tuftGeometry(), new THREE.ShaderMaterial({
      vertexShader: grassVertex, fragmentShader: grassFragment, side: THREE.DoubleSide,
      uniforms: { uTime: { value: 0 }, uRadius: { value: R_GRASS }, uEye: { value: new THREE.Vector3() }, uSun: u.uSun },
    }), TUFTS);
    tufts.geometry.setAttribute('aTint', new THREE.InstancedBufferAttribute(new Float32Array(TUFTS * 3), 3));
    const stones = new THREE.InstancedMesh(stoneGeometry(), new THREE.ShaderMaterial({
      vertexShader: stoneVertex, fragmentShader: stoneFragment,
      uniforms: { uMatD: u.uMatD, uMatMean: u.uMatMean, uMatOn: u.uMatOn, uSun: u.uSun },
    }), STONES);
    stones.geometry.setAttribute('aTint', new THREE.InstancedBufferAttribute(new Float32Array(STONES * 3), 3));
    for (const m of [tufts, stones]) { m.frustumCulled = false; m.count = 0; this.group.add(m); }
    this.tufts = tufts;
    this.stones = stones;
  }

  // Plant the patch around `eye`. Cheap enough to run again when the fine ground under it arrives.
  plant(eye) {
    if (!this.photo()) return false;
    if (!this.tufts) this.build();
    const rand = rng(Math.round(eye.x) * 73856093 ^ Math.round(eye.z) * 19349663);
    const o = new THREE.Object3D();
    const c = [0, 0, 0];
    const slopeAt = (x, z) => {
      const d = 1.5;
      const gx = (this.ground(x + d, z) - this.ground(x - d, z)) / (2 * d);
      const gz = (this.ground(x, z + d) - this.ground(x, z - d)) / (2 * d);
      return { gx, gz, deg: (Math.atan(Math.hypot(gx, gz)) * 180) / Math.PI };
    };
    const kind = (col, deg) => {
      const lum = (col[0] + col[1] + col[2]) / 3;
      const chroma = Math.max(...col) - Math.min(...col);
      if (lum > 0.78 && chroma < 0.12) return { grass: 0, stone: 0 }; // snow
      if (deg < 1.2 && lum < 0.3) return { grass: 0, stone: 0 }; // dark and dead flat: still water
      const green = Math.max(0, Math.min(1, (col[1] - Math.max(col[0], col[2]) * 0.94) * 9 + 0.35));
      const steep = Math.max(0, Math.min(1, (deg - 32) / 14));
      return { grass: green * (1 - steep), stone: (1 - green * 0.75) * (1 - Math.max(0, (deg - 42) / 10)) };
    };

    // Grass: thick at one's feet, thinner and taller-drawn further out (fewer blades fill the same view there).
    let n = 0;
    const tint = this.tufts.geometry.attributes.aTint;
    for (let i = 0; i < TUFTS * 2 && n < TUFTS; i++) {
      const r = R_GRASS * Math.pow(rand(), 0.85);
      const a = rand() * Math.PI * 2;
      const x = eye.x + Math.cos(a) * r;
      const z = eye.z + Math.sin(a) * r;
      const pick = rand();
      const size = rand();
      const yaw = rand();
      const shade = rand();
      if (r < 0.5 || !this.geo.inside(x, z)) continue;
      const s = slopeAt(x, z);
      this.colourAt(x, z, c);
      if (pick > kind(c, s.deg).grass) continue;
      const hgt = (0.1 + 0.22 * size * size) * (1 + r / 22);
      o.position.set(x, this.ground(x, z) - 0.02, z);
      o.rotation.set(0, yaw * Math.PI * 2, 0);
      o.scale.set(hgt * (1.3 + r / 14), hgt, hgt * (1.3 + r / 14));
      o.updateMatrix();
      this.tufts.setMatrixAt(n, o.matrix);
      // The photo's colour there, pulled a little towards a living green and varied tuft by tuft.
      const k = 0.82 + 0.34 * shade;
      tint.setXYZ(n, (c[0] * 0.86 + 0.02) * k, (c[1] * 0.9 + 0.04) * k, (c[2] * 0.68 + 0.01) * k);
      n++;
    }
    this.tufts.count = n;
    this.tufts.instanceMatrix.needsUpdate = true;
    tint.needsUpdate = true;
    this.tufts.material.uniforms.uEye.value.copy(eye);
    this.count.tufts = n;

    // Stones: many small ones, a few boulders, sunk a little into the ground and lying with the slope.
    let m = 0;
    const st = this.stones.geometry.attributes.aTint;
    const up = new THREE.Vector3(0, 1, 0);
    const nrm = new THREE.Vector3();
    const q = new THREE.Quaternion();
    const spin = new THREE.Quaternion();
    for (let i = 0; i < STONES * 3 && m < STONES; i++) {
      const r = R_STONE * Math.pow(rand(), 0.7);
      const a = rand() * Math.PI * 2;
      const x = eye.x + Math.cos(a) * r;
      const z = eye.z + Math.sin(a) * r;
      const pick = rand();
      const big = rand();
      const yaw = rand();
      const sq = rand();
      const shade = rand();
      if (r < 1.2 || !this.geo.inside(x, z)) continue;
      const s = slopeAt(x, z);
      this.colourAt(x, z, c);
      if (pick > kind(c, s.deg).stone * 0.8) continue;
      const size = (0.07 + 0.75 * big * big * big * big) * (1 + r / 45);
      nrm.set(-s.gx, 1, -s.gz).normalize();
      q.setFromUnitVectors(up, nrm);
      spin.setFromAxisAngle(up, yaw * Math.PI * 2);
      o.quaternion.copy(q).multiply(spin);
      o.position.set(x, this.ground(x, z) + size * 0.12, z);
      o.scale.set(size * (0.8 + 0.5 * sq), size * (0.7 + 0.4 * yaw), size * (1.25 - 0.5 * sq));
      o.updateMatrix();
      this.stones.setMatrixAt(m, o.matrix);
      const lum = (c[0] + c[1] + c[2]) / 3;
      const g = (0.4 + lum * 0.45) * (0.85 + 0.3 * shade);
      st.setXYZ(m, g + (c[0] - lum) * 0.15, g * 0.99 + (c[1] - lum) * 0.1, g * 0.97 + (c[2] - lum) * 0.15);
      m++;
    }
    this.stones.count = m;
    this.stones.instanceMatrix.needsUpdate = true;
    st.needsUpdate = true;
    this.count.stones = m;
    this.at = eye.clone();
    this.stale = false;
    return true;
  }

  // Called every frame. `eye`: where the user stands (null above the map). Returns true if something changed.
  update(dt, standing, eye) {
    if (!standing || !eye) {
      if (!this.group.visible) return false;
      this.group.visible = false;
      return true;
    }
    let changed = false;
    if (!this.at || this.stale || Math.hypot(eye.x - this.at.x, eye.z - this.at.z) > 2) changed = this.plant(eye);
    if (this.tufts) this.tufts.material.uniforms.uTime.value = (this.tufts.material.uniforms.uTime.value + dt) % 3600;
    if (!this.group.visible && this.at) { this.group.visible = true; changed = true; }
    return changed;
  }
}
