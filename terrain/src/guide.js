// The way to go, for the views from where the user stands (look-around, first person): the line being followed as a
// band 1.4 m wide painted on the ground, with arrows painted on it that point where it goes, like the markings on a
// road. The arrows are part of the band itself, so they lie exactly on the ground wherever the band does. Far away,
// where a metre is less than a pixel, the band keeps a few pixels' width and is the plain line. One mesh in all.
import * as THREE from 'three';

const HALF = 0.7; // m: half the band's width on the ground
const STEP = 2; // m between cross-sections
const MAX = 8000; // cross-sections at most (a longer line gets longer steps)
const GAP = 9; // m from one arrow to the next
const LONG = 3.2; // m: how far an arrow's tip lies ahead of its two ends
const THICK = 2.4; // m: an arrow's thickness along the line (long, because from eye height the ground is seen squeezed)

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
  uniform float uReach, uTime;
  varying float vSide;
  varying float vAlong;
  varying float vDist;
  void main() {
    if (vAlong > uReach) discard; // the line is still drawing itself
    float a = abs(vSide);
    // Close by: dark glass with the line's colour along both edges and the arrows on it. Further off: the plain line
    // in its colour with a dark rim.
    float near = 1.0 - smoothstep(60.0, 160.0, vDist);
    float rail = smoothstep(0.84, 0.9, a);
    vec3 dark = vec3(0.04, 0.04, 0.045);
    // The arrows: a V across the band, its point on the middle of the line and ahead of its two ends. s is how many
    // metres ahead of an arrow's rear edge this spot lies.
    float s = mod(vAlong - (1.0 - a / 0.78) * ${LONG.toFixed(1)}, ${GAP.toFixed(1)});
    float soft = max(fwidth(s), 0.02);
    float arrow = smoothstep(0.0, soft, s) * (1.0 - smoothstep(${THICK.toFixed(1)} - soft, ${THICK.toFixed(1)}, s)) * (1.0 - smoothstep(0.72, 0.78, a));
    arrow *= 1.0 - smoothstep(70.0, 130.0, vDist);
    // A glow that runs forward along them, one every 120 m.
    float glow = smoothstep(0.75, 1.0, fract(vAlong / 120.0 - uTime * 0.5));
    vec3 ink = mix(uColor * 0.88, min(uColor * 1.2 + 0.1, vec3(1.0)), glow);
    vec3 col = mix(mix(uColor, dark, rail), mix(mix(dark, ink, arrow), uColor, rail), near);
    float alpha = mix(1.0, max(mix(0.46, 0.95, rail), arrow * 0.96), near) * smoothstep(2.0, 6.0, vDist); // not across the lens at one's feet
    gl_FragColor = vec4(col, alpha);
  }
`;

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
    this.reseat();
    this.scene.add(this.mesh);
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
  }

  clear() {
    if (!this.mesh) return;
    this.scene.remove(this.mesh);
    this.mesh.geometry.dispose();
    this.mesh = null;
    this.id = null;
  }

  // Returns true while the glow runs along the arrows (so the map keeps drawing).
  tick(dt, standing, reduced) {
    this.on = standing;
    if (!this.mesh) return false;
    if (this.mesh.visible !== standing) this.mesh.visible = standing;
    if (!standing || reduced) return false;
    this.material.uniforms.uTime.value = (this.material.uniforms.uTime.value + dt) % 3600;
    return true;
  }
}
