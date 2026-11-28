// The way to go, for the views from where the user stands (look-around, first person): the line being followed as a
// band a metre wide painted on the ground, and above it a row of arrows that point where it goes. Far away, where a
// metre is less than a pixel, the band keeps a few pixels' width. Two meshes in all.
import * as THREE from 'three';

const HALF = 0.4; // m: half the band's width on the ground
const STEP = 2; // m between cross-sections
const MAX = 8000; // cross-sections at most (a longer line gets longer steps)

const vertexShader = /* glsl */ `
  attribute vec2 aAcross; // unit vector across the line (x, z)
  attribute vec2 aSA; // side (-1 or 1), metres along the line
  uniform float uPx;
  varying float vSide;
  varying float vAlong;
  varying float vDist;
  void main() {
    vec3 p = position;
    float d = distance(cameraPosition, p);
    p.xz += aAcross * aSA.x * max(0.0, d * uPx - ${HALF.toFixed(1)}); // never thinner than a few pixels
    p.y += min(d * 0.004, 5.0); // and a little higher the further away, clear of the coarser ground there
    vSide = aSA.x;
    vAlong = aSA.y;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vDist = -mv.z;
    // Drawn in the same place on screen but 3 % nearer in depth, so a fold of the ground does not cut into it.
    gl_Position = projectionMatrix * vec4(mv.xyz * 0.97, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform vec3 uColor;
  uniform float uReach;
  varying float vSide;
  varying float vAlong;
  varying float vDist;
  void main() {
    if (vAlong > uReach) discard; // the line is still drawing itself
    float a = abs(vSide);
    // Close by: dark glass with the line's colour along both edges, so the arrows above it stand out. Further
    // off: the plain line in its colour with a dark rim.
    float near = 1.0 - smoothstep(60.0, 160.0, vDist);
    float rail = smoothstep(0.76, 0.84, a);
    vec3 dark = vec3(0.04, 0.04, 0.045);
    vec3 col = mix(mix(uColor, dark, rail), mix(dark, uColor, rail), near);
    float alpha = mix(1.0, mix(0.46, 0.95, rail), near) * smoothstep(2.0, 9.0, vDist); // not across the lens at one's feet
    gl_FragColor = vec4(col, alpha);
  }
`;

// The arrows: one every GAP metres, standing a metre above the line and leaning forward, tip towards where the line
// goes. One instanced mesh; the shader keeps them a readable size further off, fades them out beyond 200 m, where the line alone shows the way, and lets
// a swell run forward along them.
const GAP = 10;
const arrowVertex = /* glsl */ `
  attribute float aAlong;
  attribute float aInk; // 0 = dark rim, 1 = the line's colour
  uniform float uTime, uReach, uPx;
  varying float vInk;
  varying float vFade;
  void main() {
    vec3 at = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
    float d = distance(cameraPosition, at);
    float swell = smoothstep(0.8, 1.0, fract(aAlong / 120.0 - uTime * 0.5)) ;
    float size = clamp(d * uPx * 5.0, 1.0, 1.7) * (1.0 + 0.22 * swell);
    vec4 mv = viewMatrix * modelMatrix * instanceMatrix * vec4(position * size, 1.0);
    vInk = aInk;
    vFade = (1.0 - smoothstep(110.0, 210.0, d)) * smoothstep(2.5, 7.0, d) * (aAlong > uReach ? 0.0 : 1.0) * (0.82 + 0.18 * swell);
    gl_Position = projectionMatrix * vec4(mv.xyz * 0.97, 1.0);
  }
`;
const arrowFragment = /* glsl */ `
  uniform vec3 uColor;
  varying float vInk;
  varying float vFade;
  void main() {
    if (vFade < 0.01) discard;
    gl_FragColor = vec4(mix(vec3(0.04, 0.04, 0.045), uColor, step(0.5, vInk)), vFade);
  }
`;

// A chevron pointing up, 1.5 m wide, with a dark rim behind it, leaning 50 degrees forward (towards +z).
function arrowGeometry() {
  const outline = (k, z, ink) => {
    const pts = [[0, 0.55], [0.75, -0.1], [0.75, -0.5], [0, 0.12], [-0.75, -0.5], [-0.75, -0.1]].map(([x, y]) => new THREE.Vector2(x * k, (y - 0.02) * k + 0.02));
    const g = new THREE.ShapeGeometry(new THREE.Shape(pts));
    g.translate(0, 0, z);
    g.setAttribute('aInk', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(ink), 1));
    return g;
  };
  const parts = [outline(1.28, 0.02, 0), outline(1, 0, 1)]; // seen from behind (-z): the rim lies further away
  const pos = [];
  const ink = [];
  const idx = [];
  let base = 0;
  for (const g of parts) {
    pos.push(...g.attributes.position.array);
    ink.push(...g.attributes.aInk.array);
    idx.push(...Array.from(g.index.array, (i) => i + base));
    base += g.attributes.position.count;
    g.dispose();
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  out.setAttribute('aInk', new THREE.Float32BufferAttribute(ink, 1));
  out.setIndex(idx);
  out.rotateX((50 * Math.PI) / 180);
  return out;
}

export class Guide {
  constructor(scene, geo) {
    this.scene = scene;
    this.geo = geo;
    this.mesh = null;
    this.id = null;
    this.length = 0;
    this.on = false; // standing on the ground
    this.material = new THREE.ShaderMaterial({
      vertexShader, fragmentShader, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
      // 0.0045 m per metre of distance is about three pixels either side on a phone held upright.
      uniforms: { uColor: { value: new THREE.Color(0xffffff) }, uTime: { value: 0 }, uReach: { value: 1e9 }, uPx: { value: 0.0045 } },
    });
    const u = this.material.uniforms;
    this.arrowMaterial = new THREE.ShaderMaterial({
      vertexShader: arrowVertex, fragmentShader: arrowFragment, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      uniforms: { uColor: u.uColor, uTime: u.uTime, uReach: u.uReach, uPx: u.uPx },
    });
    this.arrowShape = arrowGeometry();
    this.arrows = null;
  }

  // curve: the line, flat (y = 0). The band's two edges are seated on the ground one by one, so it lies on a slope.
  set(curve, color, id) {
    this.clear();
    const length = curve.getLength();
    const n = Math.min(MAX, Math.max(8, Math.round(length / STEP)));
    const pts = curve.getSpacedPoints(n);
    const pos = new Float32Array(pts.length * 6);
    const across = new Float32Array(pts.length * 4);
    const sa = new Float32Array(pts.length * 4);
    for (let i = 0; i < pts.length; i++) {
      const a = pts[Math.max(0, i - 1)];
      const b = pts[Math.min(pts.length - 1, i + 1)];
      const l = Math.hypot(b.x - a.x, b.z - a.z) || 1;
      const ax = -(b.z - a.z) / l;
      const az = (b.x - a.x) / l;
      for (let k = 0; k < 2; k++) {
        const side = k ? 1 : -1;
        const j = i * 2 + k;
        pos[j * 3] = pts[i].x + ax * side * HALF;
        pos[j * 3 + 2] = pts[i].z + az * side * HALF;
        across[j * 2] = ax;
        across[j * 2 + 1] = az;
        sa[j * 2] = side;
        sa[j * 2 + 1] = (i / n) * length;
      }
    }
    const idx = new Uint32Array((pts.length - 1) * 6);
    for (let i = 0; i < pts.length - 1; i++) idx.set([i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2], i * 6);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aAcross', new THREE.BufferAttribute(across, 2));
    g.setAttribute('aSA', new THREE.BufferAttribute(sa, 2));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    this.mesh = new THREE.Mesh(g, this.material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 8.8;
    this.mesh.visible = this.on;
    this.material.uniforms.uColor.value.set(color);
    this.material.uniforms.uReach.value = 1e9;
    this.id = id;
    this.length = length;
    // The arrows: where each stands and which way the line runs there.
    const m = Math.min(1500, Math.max(2, Math.round(length / GAP)));
    const stops = curve.getSpacedPoints(m);
    const shape = this.arrowShape.clone();
    const along = new Float32Array(m);
    this.posts = [];
    for (let i = 1; i <= m; i++) {
      const a = stops[i - 1];
      const b = stops[Math.min(m, i + 1)];
      this.posts.push({ x: stops[i].x, z: stops[i].z, yaw: Math.atan2(b.x - a.x, b.z - a.z) });
      along[i - 1] = (i / m) * length;
    }
    shape.setAttribute('aAlong', new THREE.InstancedBufferAttribute(along, 1));
    this.arrows = new THREE.InstancedMesh(shape, this.arrowMaterial, m);
    this.arrows.frustumCulled = false;
    this.arrows.renderOrder = 8.9;
    this.arrows.visible = this.on;
    this.reseat();
    this.scene.add(this.mesh, this.arrows);
  }

  // How much of the band is drawn yet (0 to 1), while the line draws itself.
  reach(k) {
    this.material.uniforms.uReach.value = k >= 1 ? 1e9 : k * this.length;
  }

  // Heights again: on a 2 m detail tile just above the ground, on the 10 m map just above its mesh.
  reseat() {
    if (!this.mesh) return;
    const p = this.mesh.geometry.attributes.position;
    const a = p.array;
    for (let k = 0; k < a.length; k += 3) {
      const fine = this.geo.fine?.(a[k], a[k + 2]);
      a[k + 1] = fine != null ? fine + 0.3 : this.geo.meshAt(a[k], a[k + 2]) + 0.9;
    }
    p.needsUpdate = true;
    const o = new THREE.Object3D();
    this.posts.forEach((q, i) => {
      o.position.set(q.x, (this.geo.fine?.(q.x, q.z) ?? this.geo.meshAt(q.x, q.z) + 0.6) + 1.15, q.z);
      o.rotation.set(0, q.yaw, 0);
      o.updateMatrix();
      this.arrows.setMatrixAt(i, o.matrix);
    });
    this.arrows.instanceMatrix.needsUpdate = true;
  }

  clear() {
    if (!this.mesh) return;
    this.scene.remove(this.mesh, this.arrows);
    this.mesh.geometry.dispose();
    this.arrows.geometry.dispose();
    this.arrows.dispose();
    this.arrows = null;
    this.mesh = null;
    this.id = null;
  }

  // Returns true while the arrowheads are moving (so the map keeps drawing).
  tick(dt, standing, reduced) {
    this.on = standing;
    if (!this.mesh) return false;
    if (this.mesh.visible !== standing) this.mesh.visible = this.arrows.visible = standing;
    if (!standing || reduced) return false;
    this.material.uniforms.uTime.value = (this.material.uniforms.uTime.value + dt) % 3600;
    return true;
  }
}
