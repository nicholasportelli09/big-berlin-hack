// The way to go, for the views from where the user stands (look-around, first person): the line being followed as a
// narrow band of dark glass on the ground, and on it a row of separate arrows that point where it goes. The arrows
// are drawn on the same strip of ground as the band, so they lie flat on it wherever it goes, never in the air, and
// they move. Far away, where a metre is less than a pixel, the strip keeps a few pixels' width and is the plain
// line. One mesh in all.
import * as THREE from 'three';

const HALF = 0.85; // m: half the width of the strip of ground that is drawn on (the arrows need the room)
const BAND = 0.4; // m: half the width of the glass band in its middle
const STEP = 2; // m between cross-sections
const MAX = 8000; // cross-sections at most (a longer line gets longer steps)
const GAP = 7; // m from one arrow to the next
const TILT = 0.18; // m: how far an edge of the strip may sit above or below its middle

const vertexShader = /* glsl */ `
  attribute vec2 aAcross; // unit vector across the line (x, z)
  attribute vec2 aSA; // side (-1 or 1), metres along the line
  uniform float uPx;
  varying float vX; // metres from the middle of the line
  varying float vAlong;
  varying float vDist;
  void main() {
    vec3 p = position;
    float d = distance(cameraPosition, p);
    float wider = max(0.0, d * uPx - ${HALF.toFixed(2)}); // never thinner than a few pixels
    p.xz += aAcross * aSA.x * wider;
    p.y += min(d * 0.004, 5.0); // and a little higher the further away, clear of the coarser ground there
    vX = aSA.x * (${HALF.toFixed(2)} + wider);
    vAlong = aSA.y;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vDist = -mv.z;
    // Drawn in the same place on screen but 3 % nearer in depth, so a fold of the ground does not cut into it.
    gl_Position = projectionMatrix * vec4(mv.xyz * 0.97, 1.0);
  }
`;

// The arrows are shapes worked out per pixel from two numbers: metres across the line (x) and metres along it from
// the arrow's middle (z, forwards). uStyle picks the look:
//   1  a chevron with a dark rim, as the arrows were when they stood in the air; a swell runs forward through them
//   2  two slim chevrons, one behind the other, sliding forward along the line
//   3  a road arrow with a shaft, sliding forward
//   4  the chevron of 1 without the glass band: arrows only, sliding forward
const fragmentShader = /* glsl */ `
  uniform vec3 uColor;
  uniform float uReach, uTime, uPx, uStyle;
  varying float vX;
  varying float vAlong;
  varying float vDist;

  // 1 inside a chevron (tip on the middle of the line, lead metres ahead of its two ends), 0 outside. grow widens it.
  float chevron(vec2 q, float halfWide, float lead, float thick, float grow, float soft) {
    float mid = lead * (0.5 - abs(q.x) / halfWide); // where the chevron's middle line is at this distance from the centre
    float along = abs(q.y - mid) - (thick * 0.5 + grow * 2.2);
    float across = abs(q.x) - (halfWide + grow);
    return (1.0 - smoothstep(-soft, soft, along)) * (1.0 - smoothstep(-soft * 0.5, soft * 0.5, across));
  }
  // 1 inside an arrow with a head and a shaft.
  float roadArrow(vec2 q, float grow, float soft) {
    float head = max(abs(q.x) - (1.6 - q.y) * 0.5 - grow, max(0.3 - grow - q.y, q.y - 1.6 - grow * 2.2));
    float shaft = max(abs(q.x) - 0.2 - grow, abs(q.y + 0.6) - 0.95 - grow);
    return 1.0 - smoothstep(-soft, soft, min(head, shaft));
  }

  void main() {
    if (vAlong > uReach) discard; // the line is still drawing itself
    float near = 1.0 - smoothstep(60.0, 160.0, vDist);
    vec3 dark = vec3(0.04, 0.04, 0.045);

    // Far off: the plain line in its colour with a dark rim, a few pixels wide.
    float farHalf = max(0.45, vDist * uPx);
    float fa = abs(vX) / farHalf;
    vec3 farCol = mix(uColor, dark, smoothstep(0.76, 0.84, fa));
    float farAlpha = 1.0 - step(1.0, fa);

    // Close by: the glass band with the line's colour along both edges.
    float ba = abs(vX) / ${BAND.toFixed(2)};
    float rail = smoothstep(0.76, 0.84, ba);
    float glass = (1.0 - smoothstep(0.98, 1.04, ba)) * (uStyle > 3.5 ? 0.0 : 1.0);
    vec3 col = mix(dark, uColor, rail);
    float alpha = glass * mix(0.46, 0.95, rail);
    if (uStyle > 3.5) { // arrows only: a thin thread of the line's colour holds them together
      float thread = 1.0 - smoothstep(0.04, 0.07, abs(vX));
      col = uColor; alpha = thread * 0.7;
    }

    // The arrows. Sliding ones move forward at walking pace; the others stay and a swell runs through them.
    float slide = uStyle > 1.5 ? uTime * 1.4 : 0.0;
    float s = vAlong - slide;
    float cell = floor(s / ${GAP.toFixed(1)});
    vec2 q = vec2(vX, s - (cell + 0.5) * ${GAP.toFixed(1)});
    float swell = smoothstep(0.8, 1.0, fract((cell + 0.5) * ${GAP.toFixed(1)} / 120.0 - uTime * 0.5));
    // Flat on the ground an arrow is seen squeezed, the more the further off: it is drawn longer there to make up.
    q.y /= clamp(vDist / 8.0, 1.0, 1.8);
    if (uStyle < 1.5 || uStyle > 3.5) q /= 1.0 + 0.22 * swell;
    float soft = max(fwidth(q.y), 0.015);
    float ink;
    float rim;
    if (uStyle < 1.5 || uStyle > 3.5) {
      ink = chevron(q, 0.66, 1.5, 0.8, 0.0, soft);
      rim = chevron(q, 0.66, 1.5, 0.8, 0.1, soft);
    } else if (uStyle < 2.5) {
      ink = max(chevron(q - vec2(0.0, 0.6), 0.64, 1.2, 0.42, 0.0, soft), chevron(q + vec2(0.0, 0.6), 0.64, 1.2, 0.42, 0.0, soft));
      rim = max(chevron(q - vec2(0.0, 0.6), 0.64, 1.2, 0.42, 0.08, soft), chevron(q + vec2(0.0, 0.6), 0.64, 1.2, 0.42, 0.08, soft));
    } else {
      ink = roadArrow(q, 0.0, soft);
      rim = roadArrow(q, 0.1, soft);
    }
    float fade = (1.0 - smoothstep(70.0, 130.0, vDist)) * smoothstep(3.0, 6.5, vDist);
    vec3 bright = min(uColor * (0.92 + 0.14 * swell) + 0.04 * swell, vec3(1.0));
    col = mix(col, dark, rim * fade);
    alpha = max(alpha, rim * fade * 0.9);
    col = mix(col, bright, ink * fade);
    alpha = max(alpha, ink * fade);

    col = mix(farCol, col, near);
    alpha = mix(farAlpha, alpha, near) * smoothstep(2.0, 6.0, vDist); // not across the lens at one's feet
    if (alpha < 0.004) discard;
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
      uniforms: { uColor: { value: new THREE.Color(0xffffff) }, uTime: { value: 0 }, uReach: { value: 1e9 }, uPx: { value: 0.0045 }, uStyle: { value: 1 } },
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

  // Which arrows: 1 to 4, see the shader.
  setStyle(n) {
    this.material.uniforms.uStyle.value = n >= 1 && n <= 4 ? n : 1;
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
    const ground = (x, z) => { const fine = this.geo.fine?.(x, z); return fine != null ? fine + 0.3 : this.geo.meshAt(x, z) + 0.9; };
    // The two edges of a cross-section (left, right) sit on the ground under the middle of the line and lean with
    // the slope across it by a hand's width at most: like a path, nearly level from side to side, so an arrow on
    // it keeps its shape on a steep hillside.
    for (let k = 0; k < a.length; k += 6) {
      const mid = ground((a[k] + a[k + 3]) / 2, (a[k + 2] + a[k + 5]) / 2);
      a[k + 1] = mid + Math.max(-TILT, Math.min(TILT, ground(a[k], a[k + 2]) - mid));
      a[k + 4] = mid + Math.max(-TILT, Math.min(TILT, ground(a[k + 3], a[k + 5]) - mid));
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

  // Returns true while the arrows move (so the map keeps drawing).
  tick(dt, standing, reduced) {
    this.on = standing;
    if (!this.mesh) return false;
    if (this.mesh.visible !== standing) this.mesh.visible = standing;
    if (!standing || reduced) return false;
    this.material.uniforms.uTime.value = (this.material.uniforms.uTime.value + dt) % 3600;
    return true;
  }
}
