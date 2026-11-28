// Things drawn on top of the terrain: place labels, my position, hazard markers, route lines.
import * as THREE from 'three';
import { Line2 } from 'three/addons/lines/Line2.js';
import { LineGeometry } from 'three/addons/lines/LineGeometry.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';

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

// Map-style label, holo glass: a glowing ring on the ground, a thin leader line up, then the symbol and the name
// with a dark halo, elevation in thin mono type. The sprite is anchored at the ring, so the tag floats above its spot.
const LEAD = 44; // leader length in canvas px (2x)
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
  c.height = 104 + LEAD;
  const gy = c.height - 14; // ground ring centre
  // leader + ground ring, white with a cold glow
  ctx.save();
  ctx.shadowColor = 'rgba(190, 232, 255, 0.95)';
  ctx.shadowBlur = 10;
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.95)';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(18, gy, 15, 6, 0, 0, Math.PI * 2);
  ctx.stroke();
  const grad = ctx.createLinearGradient(0, 50, 0, gy);
  grad.addColorStop(0, 'rgba(255, 255, 255, 0.95)');
  grad.addColorStop(1, 'rgba(255, 255, 255, 0.35)');
  ctx.strokeStyle = grad;
  ctx.beginPath();
  ctx.moveTo(18, 50);
  ctx.lineTo(18, gy - 6);
  ctx.stroke();
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.ellipse(18, gy, 4, 2, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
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
  return spriteFrom(c, 18, gy);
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
    this.reduced = false;
  }

  addPlaces(places) {
    for (const p of places) {
      const { x, z } = this.geo.latLonToScene(p.lat, p.lon);
      if (!this.geo.inside(x, z)) continue;
      const s = placeLabel(p);
      s.position.set(x, this.geo.heightAt(x, z) + 12, z);
      s.userData = { place: p, w: s.material.map.image.width / 2, up: (s.material.map.image.height - 14 - 34) / 2 };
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
      const up = s.userData.up * k; // the name floats above the ground ring on its leader line
      const box = { x0: x - 12 * k, y0: y - up - 14 * k, x1: x + s.userData.w * 0.7 * k, y1: y - up + 28 * k };
      if (show && hidden) show = !hidden(s.position);
      if (show) show = !kept.some((b) => box.x0 < b.x1 && box.x1 > b.x0 && box.y0 < b.y1 && box.y1 > b.y0);
      if (show) kept.push(box);
      if (s.visible !== show) { s.visible = show; changed = true; }
    }
    return changed;
  }

  setMe(pos) {
    if (!this.me) {
      // "You are here": a blue dot with a white rim and a soft heading beam lying on the ground.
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
      head.renderOrder = 10;
      const headGroup = new THREE.Group();
      headGroup.add(head);

      const d = document.createElement('canvas');
      d.width = d.height = 96;
      const dc = d.getContext('2d');
      dc.fillStyle = '#ffffff';
      dc.beginPath(); dc.arc(48, 48, 34, 0, Math.PI * 2); dc.fill();
      dc.fillStyle = '#1e88ff';
      dc.beginPath(); dc.arc(48, 48, 25, 0, Math.PI * 2); dc.fill();
      const dtex = new THREE.CanvasTexture(d);
      dtex.colorSpace = THREE.SRGBColorSpace;
      const dot = new THREE.Sprite(new THREE.SpriteMaterial({ map: dtex, depthTest: false, transparent: true }));
      dot.scale.set(1.6, 1.6, 1);
      dot.renderOrder = 11;
      g.add(headGroup, dot);
      g.userData.head = headGroup;
      this.me = g;
      this.scene.add(g);
    }
    this.me.position.set(pos.x, this.geo.heightAt(pos.x, pos.z) + 6, pos.z);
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
    const lift = (p) => Math.max(p.y ?? 0, this.geo.heightAt(p.x, p.z)) + 9;
    const v = points.map((p) => new THREE.Vector3(p.x, lift(p), p.z));
    const curve = new THREE.CatmullRomCurve3(v, false, 'centripetal');
    const pts = curve.getPoints(Math.min(1500, Math.max(64, v.length * 2)));
    const flat = new Float32Array(pts.length * 3);
    pts.forEach((p, k) => { flat[k * 3] = p.x; flat[k * 3 + 1] = Math.max(p.y, this.geo.heightAt(p.x, p.z) + 9); flat[k * 3 + 2] = p.z; });
    const geom = new LineGeometry();
    geom.setPositions(flat);
    const g = new THREE.Group();
    const line = (opts, o) => {
      const l = new Line2(geom, new LineMaterial({ transparent: true, depthWrite: false, ...opts }));
      l.computeLineDistances();
      l.renderOrder = o;
      l.frustumCulled = false;
      g.add(l);
    };
    const dash = main ? {} : { dashed: true, dashSize: 120, gapSize: 45 };
    const w = main ? 4.5 : 3.2; // wide enough for the colour of an alternative to read
    line({ color, linewidth: w, opacity: main ? 0.3 : 0.2, depthTest: false, ...dash }, order - 1); // seen through the terrain
    // holo glow: soft passes of the route's own colour under the casing, wide and faint to narrow and brighter
    const glow = main ? 1 : 0.7;
    line({ color, linewidth: w + 14, opacity: 0.06 * glow }, order - 0.7);
    line({ color, linewidth: w + 9, opacity: 0.1 * glow }, order - 0.6);
    line({ color, linewidth: w + 5, opacity: 0.18 * glow }, order - 0.5);
    line({ color: 0x0a0a0b, linewidth: w + 2.5, opacity: main ? 0.9 : 0.75, ...dash }, order); // casing
    line({ color, linewidth: w, opacity: 1, ...dash }, order + 0.5);
    if (label) {
      const mid = v[Math.floor(v.length * (0.35 + 0.15 * (Number(label) - 1)))];
      const s = tag(label, { bg: '#' + new THREE.Color(color).getHexString(), fg: '#0a0a0b' });
      s.position.copy(mid).add(new THREE.Vector3(0, 10, 0));
      g.add(s);
    }
    g.name = id;
    g.userData.geom = geom;
    this.routes.add(g);
    const total = pts.length - 1;
    geom.instanceCount = total;
    if (animate && !this.reduced) {
      geom.instanceCount = 0;
      this.drawing.push({ geom, total, t: 0 });
    }
    return new THREE.Box3().setFromPoints(v);
  }

  removeRoute(id) {
    const old = this.routes.getObjectByName(id);
    if (!old) return;
    this.drawing = this.drawing.filter((d) => d.geom !== old.userData.geom);
    old.traverse((o) => { o.material?.map?.dispose(); o.material?.dispose?.(); });
    old.userData.geom?.dispose();
    this.routes.remove(old);
  }

  // Advance the self-drawing route lines. Returns true while something is still moving.
  tick(dt) {
    if (!this.drawing.length) return false;
    for (const d of this.drawing) {
      d.t = Math.min(1, d.t + dt / 1.1);
      d.geom.instanceCount = d.t >= 1 ? d.total : Math.floor(d.total * (1 - (1 - d.t) ** 3));
    }
    this.drawing = this.drawing.filter((d) => d.t < 1);
    return true;
  }
}
