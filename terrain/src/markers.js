// Things drawn on top of the terrain: place labels, my position, hazard markers, route lines.
import * as THREE from 'three';
import { Line2 } from 'three/addons/lines/Line2.js';
import { LineGeometry } from 'three/addons/lines/LineGeometry.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { Guide } from './guide.js';

const SANS = '-apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif';
const MONO = 'ui-monospace, "SF Mono", Menlo, Consolas, monospace';
const PX = 0.00037; // sprite scale per canvas pixel (canvases are drawn at 2x)
const PRIORITY = { peak: 0, hut: 1, village: 2, pass: 3, lake: 4, lift: 5 };

function spriteFrom(canvas, anchorX, anchorY) {
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true, sizeAttenuation: false }));
  s.scale.set(canvas.width * PX, canvas.height * PX, 1);
  s.center.set(anchorX / canvas.width, 1 - anchorY / canvas.height);
  s.renderOrder = 10;
  return s;
}

function symbol(ctx, kind, cx, cy) {
  ctx.lineWidth = 5;
  ctx.strokeStyle = 'rgba(8,12,16,0.9)';
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  if (kind === 'peak') { ctx.moveTo(cx, cy - 13); ctx.lineTo(cx + 13, cy + 10); ctx.lineTo(cx - 13, cy + 10); ctx.closePath(); }
  else if (kind === 'hut') { ctx.moveTo(cx, cy - 13); ctx.lineTo(cx + 13, cy - 1); ctx.lineTo(cx + 10, cy - 1); ctx.lineTo(cx + 10, cy + 11); ctx.lineTo(cx - 10, cy + 11); ctx.lineTo(cx - 10, cy - 1); ctx.lineTo(cx - 13, cy - 1); ctx.closePath(); }
  else if (kind === 'pass') { ctx.moveTo(cx - 13, cy - 10); ctx.quadraticCurveTo(cx, cy + 4, cx + 13, cy - 10); ctx.lineTo(cx + 13, cy + 10); ctx.quadraticCurveTo(cx, cy - 4, cx - 13, cy + 10); ctx.closePath(); }
  else if (kind === 'lift') { ctx.rect(cx - 9, cy - 9, 18, 18); }
  else { ctx.arc(cx, cy, 10, 0, Math.PI * 2); }
  ctx.stroke();
  ctx.fill();
}

// Map-style label: symbol on the spot, name with a dark halo, elevation in thin mono type.
function placeLabel(p) {
  const big = p.kind === 'peak';
  const nameFont = `500 ${big ? 44 : 36}px ${SANS}`;
  const elevFont = `400 30px ${MONO}`;
  const elev = `${Math.round(p.elevation_m)}`;
  const c = document.createElement('canvas');
  const ctx = c.getContext('2d');
  ctx.font = nameFont;
  const wName = ctx.measureText(p.name).width;
  ctx.font = elevFont;
  const wElev = ctx.measureText(elev).width;
  c.width = Math.ceil(44 + Math.max(wName, wElev) + 12);
  c.height = 104;
  symbol(ctx, p.kind, 18, 34);
  ctx.lineJoin = 'round';
  ctx.textBaseline = 'middle';
  ctx.strokeStyle = 'rgba(8,12,16,0.88)';
  ctx.font = nameFont;
  ctx.lineWidth = 9;
  ctx.strokeText(p.name, 42, 34);
  ctx.fillStyle = '#ffffff';
  ctx.fillText(p.name, 42, 34);
  ctx.font = elevFont;
  ctx.lineWidth = 7;
  ctx.strokeText(elev, 42, 78);
  ctx.fillStyle = '#d5dde4';
  ctx.fillText(elev, 42, 78);
  return spriteFrom(c, 18, 34);
}

// Small filled tag with a pointer: route numbers and hazard marks.
function tag(text, { bg = '#0e1419', fg = '#fff', warn = false } = {}) {
  const c = document.createElement('canvas');
  const ctx = c.getContext('2d');
  const font = `500 38px ${SANS}`;
  ctx.font = font;
  const pad = 22;
  const iconW = warn ? 50 : 0;
  const w = Math.ceil(ctx.measureText(text).width) + pad * 2 + iconW;
  const h = 68;
  c.width = Math.max(w, h);
  c.height = h + 20;
  ctx.fillStyle = bg;
  ctx.beginPath();
  ctx.roundRect(3, 3, c.width - 6, h - 6, h / 2);
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = 'rgba(10,10,11,0.85)';
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(c.width / 2 - 13, h - 1);
  ctx.lineTo(c.width / 2, h + 19);
  ctx.lineTo(c.width / 2 + 13, h - 1);
  ctx.fill();
  if (warn) {
    ctx.strokeStyle = fg;
    ctx.lineWidth = 5;
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(pad + 18, 16); ctx.lineTo(pad + 38, 50); ctx.lineTo(pad - 2, 50); ctx.closePath();
    ctx.stroke();
    ctx.fillStyle = fg;
    ctx.fillRect(pad + 16, 28, 4, 12);
    ctx.fillRect(pad + 16, 43, 4, 4);
  }
  ctx.font = font;
  ctx.fillStyle = fg;
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';
  ctx.fillText(text, (c.width + iconW) / 2, h / 2 + 2);
  return spriteFrom(c, c.width / 2, c.height);
}

// A soft round light, shared by every comet (64 px, white; each sprite tints it).
let glowTex = null;
function glow() {
  if (glowTex) return glowTex;
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d');
  const g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.18, 'rgba(255,255,255,0.9)');
  g.addColorStop(0.45, 'rgba(255,255,255,0.25)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 64, 64);
  return (glowTex = new THREE.CanvasTexture(c));
}

export class Markers {
  constructor(scene, geo) {
    this.scene = scene;
    this.geo = geo;
    this.places = new THREE.Group();
    this.hazards = new THREE.Group();
    this.routes = new THREE.Group();
    scene.add(this.places, this.hazards, this.routes);
    this.me = null;
    this.drawing = []; // route tubes that are still drawing themselves
    this.comets = []; // lights running once along a line that has just finished drawing
    this.reduced = false;
    this.guide = new Guide(scene, geo); // the band with arrowheads along the main line, seen from the ground
    this.standing = false; // look-around or first person
    this.arrows = true;
  }

  addPlaces(places) {
    for (const p of places) {
      const { x, z } = this.geo.latLonToScene(p.lat, p.lon);
      if (!this.geo.inside(x, z)) continue;
      const s = placeLabel(p);
      s.position.set(x, this.geo.heightAt(x, z) + 12, z);
      s.userData = { place: p, w: s.material.map.image.width / 2 };
      this.places.add(s);
    }
    this.places.children.sort((a, b) => (PRIORITY[a.userData.place.kind] ?? 9) - (PRIORITY[b.userData.place.kind] ?? 9) || b.userData.place.elevation_m - a.userData.place.elevation_m);
  }

  // Hide labels that would overlap a more important one. Cheap: 18 labels, run a few times a second.
  // `hidden(position)`: optional test for labels behind a ridge (used when standing on the ground).
  declutter(camera, w, h, hidden = null) {
    const kept = [];
    const v = new THREE.Vector3();
    let changed = false;
    const k = h / 852; // sprites scale with the viewport height
    for (const s of this.places.children) {
      v.copy(s.position).project(camera);
      let show = v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.05;
      const x = (v.x * 0.5 + 0.5) * w;
      const y = (-v.y * 0.5 + 0.5) * h;
      const box = { x0: x - 12 * k, y0: y - 14 * k, x1: x + s.userData.w * 0.7 * k, y1: y + 28 * k };
      if (show && hidden) show = !hidden(s.position);
      if (show) show = !kept.some((b) => box.x0 < b.x1 && box.x1 > b.x0 && box.y0 < b.y1 && box.y1 > b.y0);
      if (show) kept.push(box);
      if (s.visible !== show) { s.visible = show; changed = true; }
    }
    return changed;
  }

  setMe(pos) {
    if (!this.me) {
      // "You are here": a small hiker standing on the ground, and a soft heading beam lying on the ground.
      const g = new THREE.Group();
      const c = document.createElement('canvas');
      c.width = c.height = 256;
      const ctx = c.getContext('2d');
      const beam = ctx.createRadialGradient(128, 128, 20, 128, 128, 126);
      beam.addColorStop(0, 'rgba(30,136,255,0.55)');
      beam.addColorStop(1, 'rgba(30,136,255,0)');
      ctx.fillStyle = beam;
      ctx.beginPath();
      ctx.moveTo(128, 128);
      ctx.arc(128, 128, 126, -Math.PI / 2 - 0.5, -Math.PI / 2 + 0.5);
      ctx.closePath();
      ctx.fill();
      const tex = new THREE.CanvasTexture(c);
      tex.colorSpace = THREE.SRGBColorSpace;
      const head = new THREE.Mesh(
        new THREE.PlaneGeometry(6, 6),
        new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false }),
      );
      head.rotation.x = -Math.PI / 2; // canvas top = north (-z)
      head.position.y = 0.05;
      head.renderOrder = 10;
      const headGroup = new THREE.Group();
      headGroup.add(head);

      // The person: a hiker standing on the ground, facing the heading (blue jacket, dark trousers, a pack).
      // 1 unit = 1 m at the closest zoom; main.js scales the whole marker with the distance, so it stays readable.
      // Drawn twice: solid where it is in view, and faintly through the ground where a ridge hides it.
      const person = new THREE.Group();
      const parts = [
        [new THREE.CapsuleGeometry(0.13, 0.72, 4, 10), 0x2b2f38, -0.13, 0.5, 0],   // legs
        [new THREE.CapsuleGeometry(0.13, 0.72, 4, 10), 0x2b2f38, 0.13, 0.5, 0],
        [new THREE.CapsuleGeometry(0.27, 0.5, 4, 12), 0x1e88ff, 0, 1.3, 0],         // jacket
        [new THREE.CapsuleGeometry(0.085, 0.55, 4, 8), 0x1e88ff, -0.36, 1.28, 0],   // arms
        [new THREE.CapsuleGeometry(0.085, 0.55, 4, 8), 0x1e88ff, 0.36, 1.28, 0],
        [new THREE.SphereGeometry(0.17, 14, 10), 0xf0c8a8, 0, 1.86, 0],             // head
        [new THREE.SphereGeometry(0.185, 14, 8, 0, Math.PI * 2, 0, Math.PI / 2), 0xff6a1a, 0, 1.9, 0], // cap
        [new THREE.BoxGeometry(0.44, 0.56, 0.24), 0xff6a1a, 0, 1.36, 0.27],         // pack, on the back
      ];
      const shade = (hex, xray) => new THREE.ShaderMaterial({
        // The x-ray copy draws only where the ground is in front of it.
        // Both copies are in the transparent pass so renderOrder holds: the x-ray copy first (against the ground
        // only), then the solid one over it.
        transparent: true, depthTest: true, depthWrite: !xray, depthFunc: xray ? THREE.GreaterDepth : THREE.LessEqualDepth,
        uniforms: { uCol: { value: new THREE.Color(hex) }, uA: { value: xray ? 0.35 : 1 } },
        vertexShader: 'varying vec3 vN; void main(){ vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
        fragmentShader: 'uniform vec3 uCol; uniform float uA; varying vec3 vN; void main(){ float l = max(dot(normalize(vN), normalize(vec3(-0.55,0.62,-0.45))), 0.0); vec3 c = uCol * (0.55 + 0.6 * l); gl_FragColor = vec4(pow(c, vec3(1.0/2.2)), uA); }',
      });
      for (const xray of [false, true]) {
        for (const [geo, hex, x, y, z] of parts) {
          const m = new THREE.Mesh(geo, shade(hex, xray));
          m.position.set(x, y, z);
          m.renderOrder = xray ? 12 : 13;
          m.raycast = () => {};
          person.add(m);
        }
      }
      // A soft round shadow at the feet, so it reads as standing on the ground.
      const sh = document.createElement('canvas');
      sh.width = sh.height = 64;
      const sc = sh.getContext('2d');
      const sg = sc.createRadialGradient(32, 32, 4, 32, 32, 31);
      sg.addColorStop(0, 'rgba(0,0,0,0.45)');
      sg.addColorStop(1, 'rgba(0,0,0,0)');
      sc.fillStyle = sg;
      sc.fillRect(0, 0, 64, 64);
      const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 1.4), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sh), transparent: true, depthWrite: false }));
      shadow.rotation.x = -Math.PI / 2;
      shadow.position.y = 0.03;
      person.add(shadow);
      headGroup.add(person); // turns with the heading
      // The model faces -z (north) when the heading is 0: its pack is on +z, its back.
      g.add(headGroup);
      g.userData.head = headGroup;
      this.me = g;
      this.scene.add(g);
    }
    this.mePos = pos;
    this.me.position.set(pos.x, this.geo.groundAt(pos.x, pos.z), pos.z); // feet on the ground as drawn
    this.me.userData.head.rotation.y = -((pos.heading ?? 0) * Math.PI) / 180;
  }

  // The point the user tapped: a small ring on the ground (null removes it).
  setPin(pos) {
    if (this.pin) { this.scene.remove(this.pin); this.pin.material.map.dispose(); this.pin.material.dispose(); this.pin = null; }
    if (!pos) return;
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const ctx = c.getContext('2d');
    ctx.lineWidth = 9; ctx.strokeStyle = 'rgba(10,10,11,0.85)';
    ctx.beginPath(); ctx.arc(32, 32, 20, 0, Math.PI * 2); ctx.stroke();
    ctx.lineWidth = 5; ctx.strokeStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(32, 32, 20, 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = '#ff5a1f';
    ctx.beginPath(); ctx.arc(32, 32, 7, 0, Math.PI * 2); ctx.fill();
    this.pin = spriteFrom(c, 32, 32);
    this.pin.position.set(pos.x, this.geo.heightAt(pos.x, pos.z) + 4, pos.z);
    this.scene.add(this.pin);
  }

  addHazard(pos, label) {
    const g = new THREE.Group();
    const y = this.geo.heightAt(pos.x, pos.z);
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(pos.radius * 0.9, pos.radius, 48),
      new THREE.MeshBasicMaterial({ color: 0xff3b30, transparent: true, opacity: 0.9, side: THREE.DoubleSide, depthTest: false }),
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(pos.x, y + 12, pos.z);
    ring.renderOrder = 9;
    const s = tag(label, { bg: '#c81e14', warn: true });
    s.position.set(pos.x, y + 30, pos.z);
    g.add(ring, s);
    g.userData = { ...pos, label };
    this.hazards.add(g);
    return g;
  }

  clearHazards() {
    this.hazards.clear();
  }

  // points: [{x, y?, z}] (y = elevation if known). A real 3D line that follows the ground and draws itself.
  // main = the possible hike: solid, with a dark casing, and a faint ghost where a ridge hides it.
  // Alternatives are thinner and dashed, so the two are told apart by more than colour.
  addRoute(points, { color = 0xffffff, id = 'route', main = true, order = 8, tag: label = null, animate = true } = {}) {
    this.removeRoute(id);
    const v = points.map((p) => new THREE.Vector3(p.x, this.geo.heightAt(p.x, p.z), p.z));
    // A point every 6 m or so along the smoothed line, each one seated on the ground as it is drawn (seat()):
    // close enough that the line follows every fold instead of cutting across it through the air.
    const flat = new THREE.CatmullRomCurve3(v.map((p) => new THREE.Vector3(p.x, 0, p.z)), false, 'centripetal');
    const pts = flat.getSpacedPoints(Math.min(4000, Math.max(64, Math.round(flat.getLength() / 6))));
    const coarse = new Float32Array(pts.length * 3);
    pts.forEach((p, k) => { coarse[k * 3] = p.x; coarse[k * 3 + 2] = p.z; });
    const geom = new LineGeometry();
    const low = main && this.arrows && this.standing; // the band is on show: the line lies in its middle
    geom.setPositions(this.seat(coarse, low));
    const g = new THREE.Group();
    const line = (opts, o) => {
      const l = new Line2(geom, new LineMaterial({ transparent: true, depthWrite: false, ...opts }));
      l.computeLineDistances();
      l.renderOrder = o;
      l.frustumCulled = false;
      l.userData.solid = opts.depthTest !== false; // the band replaces these from the ground; the see-through one stays
      l.visible = !(low && l.userData.solid);
      g.add(l);
    };
    const dash = main ? {} : { dashed: true, dashSize: 120, gapSize: 45 };
    const w = main ? 4.5 : 3.2; // wide enough for the colour of an alternative to read
    line({ color, linewidth: w, opacity: main ? 0.3 : 0.2, depthTest: false, ...dash }, order - 1); // seen through the terrain
    line({ color: 0x0a0a0b, linewidth: w + 2.5, opacity: main ? 0.9 : 0.75, ...dash }, order); // casing
    line({ color, linewidth: w, opacity: 1, ...dash }, order + 0.5);
    if (label) {
      const mid = v[Math.floor(v.length * (0.35 + 0.15 * (Number(label) - 1)))];
      const s = tag(label, { bg: '#' + new THREE.Color(color).getHexString(), fg: '#0a0a0b' });
      s.position.copy(mid).add(new THREE.Vector3(0, 10, 0));
      s.userData.at = (0.35 + 0.15 * (Number(label) - 1)); // appears when the drawn line reaches it
      g.add(s);
    }
    g.name = id;
    g.userData.geom = geom;
    g.userData.coarse = coarse;
    g.userData.main = main;
    this.routes.add(g);
    if (main && this.arrows) this.guide.set(flat, color, id);
    const total = pts.length - 1;
    geom.instanceCount = total;
    if (animate && !this.reduced) {
      geom.instanceCount = 0;
      // From the start to the finish at a walking line's pace: longer lines take longer, within 1.4 to 3.2 s.
      const secs = Math.min(3.2, Math.max(1.4, flat.getLength() / 2600));
      const tags = g.children.filter((o) => o.userData.at != null);
      tags.forEach((o) => { o.visible = false; });
      this.drawing.push({ geom, total, t: 0, secs, tags, guide: main && this.arrows, comet: { coarse, color, id, delay: label ? (Number(label) - 1) * 0.35 : 0 } });
      if (main && this.arrows) this.guide.reach(0);
    }
    return new THREE.Box3().setFromPoints(v);
  }

  // Heights for a line's points: just above the ground as it is drawn there. On a 2 m detail tile that is 1 m up;
  // on the 10 m map 2.5 m above its mesh of 30 m triangles (not above the finer grid, which the mesh cuts through).
  // `low`: the main line while its band of arrowheads is on show, lying in the band's middle.
  seat(coarse, low = false) {
    const out = new Float32Array(coarse);
    for (let k = 0; k < out.length; k += 3) {
      const fine = this.geo.fine?.(out[k], out[k + 2]);
      out[k + 1] = fine != null ? fine + (low ? 0.35 : 1) : this.geo.meshAt(out[k], out[k + 2]) + (low ? 1 : 2.5);
    }
    return out;
  }

  // Standing on the ground or back above the map: from the ground the main line is the band with arrowheads.
  setStanding(on) {
    if (this.standing === on) return;
    this.standing = on;
    this.reseat();
  }

  // The set of detail tiles on screen changed: seat every route line again.
  reseat() {
    if (this.me && this.mePos) this.me.position.y = this.geo.groundAt(this.mePos.x, this.mePos.z); // the hiker too
    for (const g of this.routes.children) {
      const { geom, coarse } = g.userData;
      if (!geom || !coarse) continue;
      const low = g.userData.main && this.arrows && this.standing;
      for (const l of g.children) if (l.userData.solid != null) l.visible = !(low && l.userData.solid);
      // Only the heights change, so they are written into the line's own buffer (start, end per segment).
      const y = this.seat(coarse, low);
      const data = geom.attributes.instanceStart.data;
      for (let i = 0, n = y.length / 3 - 1; i < n; i++) {
        data.array[i * 6 + 1] = y[i * 3 + 1];
        data.array[i * 6 + 4] = y[i * 3 + 4];
      }
      data.needsUpdate = true;
    }
    this.guide.reseat();
  }

  removeRoute(id) {
    const old = this.routes.getObjectByName(id);
    if (!old) return;
    this.drawing = this.drawing.filter((d) => d.geom !== old.userData.geom);
    old.traverse((o) => { o.material?.map?.dispose(); o.material?.dispose?.(); });
    old.userData.geom?.dispose();
    this.routes.remove(old);
    if (this.guide.id === id) this.guide.clear();
    for (const c of this.comets.filter((q) => q.id === id)) this.scene.remove(c.group);
    this.comets = this.comets.filter((q) => q.id !== id);
  }

  // Once a line has drawn itself, a light runs along it from start to finish with a short tail, and flares at the
  // goal: the eye follows the way the line goes. A few sprites, no new geometry.
  comet({ coarse, color, id, delay }) {
    const pos = this.seat(coarse);
    const group = new THREE.Group();
    const tint = new THREE.Color(color).lerp(new THREE.Color(0xffffff), 0.35);
    const sprites = [0.042, 0.03, 0.024, 0.018, 0.013].map((size, k) => {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow(), color: k ? tint : 0xffffff, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: false }));
      s.scale.setScalar(size);
      s.renderOrder = 12;
      s.userData.size = size;
      group.add(s);
      return s;
    });
    group.visible = false;
    this.scene.add(group);
    const n = pos.length / 3;
    const len = Math.hypot(pos[0] - pos[pos.length - 3], pos[2] - pos[pos.length - 1]);
    this.comets.push({ id, group, sprites, pos, n, t: -delay, secs: Math.min(2.4, Math.max(1.3, len / 3000)) });
  }

  tickComets(dt) {
    if (!this.comets.length) return false;
    for (const c of this.comets) {
      c.t += dt / c.secs;
      if (c.t < 0) continue;
      c.group.visible = !this.standing;
      const p = Math.min(1, c.t);
      const head = p < 1 ? 1 - (1 - p) ** 2 : 1;
      c.sprites.forEach((s, k) => {
        const f = Math.max(0, head - k * 0.012);
        const i = Math.min(c.n - 1, Math.round(f * (c.n - 1))) * 3;
        s.position.set(c.pos[i], c.pos[i + 1], c.pos[i + 2]);
        s.material.opacity = Math.min(1, c.t * 8) * (k ? 0.8 - k * 0.12 : 1);
      });
      // At the goal the head flares and fades.
      if (c.t > 1) {
        const q = Math.min(1, (c.t - 1) / 0.35);
        const s = c.sprites[0];
        s.scale.setScalar(s.userData.size * (1 + q * 2.2));
        for (const o of c.sprites) o.material.opacity = (1 - q) * (o === s ? 1 : 0.5);
      }
    }
    for (const c of this.comets.filter((q) => q.t >= 1.35)) {
      this.scene.remove(c.group);
      c.sprites.forEach((s) => s.material.dispose());
    }
    this.comets = this.comets.filter((q) => q.t < 1.35);
    return true;
  }

  // Advance the self-drawing route lines. Returns true while something is still moving.
  tick(dt) {
    const flowing = this.tickComets(dt) | this.guide.tick(dt, this.standing, this.reduced);
    if (!this.drawing.length) return !!flowing;
    for (const d of this.drawing) {
      d.t = Math.min(1, d.t + dt / (d.secs || 1.1));
      const k = d.t * d.t * (3 - 2 * d.t); // eases away from the start and into the finish
      d.geom.instanceCount = d.t >= 1 ? d.total : Math.floor(d.total * k);
      if (d.guide) this.guide.reach(k);
      d.tags?.forEach((o) => { if (k >= o.userData.at) o.visible = true; });
    }
    for (const d of this.drawing) if (d.t >= 1 && d.comet && !this.reduced) this.comet(d.comet);
    this.drawing = this.drawing.filter((d) => d.t < 1);
    return true;
  }
}
