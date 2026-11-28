// Things drawn on top of the terrain: place labels, my position, hazard markers, route lines.
import * as THREE from 'three';

function labelSprite(text, { color = '#fff', bg = 'rgba(15,23,32,0.78)', size = 30, icon = '' } = {}) {
  const pad = 14;
  const c = document.createElement('canvas');
  const ctx = c.getContext('2d');
  const font = `600 ${size}px -apple-system, system-ui, sans-serif`;
  ctx.font = font;
  const label = icon ? `${icon} ${text}` : text;
  const w = Math.ceil(ctx.measureText(label).width) + pad * 2;
  const h = size + pad * 1.4;
  c.width = w;
  c.height = h + 14;
  ctx.font = font;
  ctx.fillStyle = bg;
  const r = h / 2;
  ctx.beginPath();
  ctx.roundRect(0, 0, w, h, r);
  ctx.fill();
  // pointer
  ctx.beginPath();
  ctx.moveTo(w / 2 - 9, h);
  ctx.lineTo(w / 2, h + 13);
  ctx.lineTo(w / 2 + 9, h);
  ctx.fill();
  ctx.fillStyle = color;
  ctx.textBaseline = 'middle';
  ctx.fillText(label, pad, h / 2 + 1);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true, sizeAttenuation: false });
  const s = new THREE.Sprite(mat);
  const k = 0.00042;
  s.scale.set(c.width * k, c.height * k, 1);
  s.center.set(0.5, 0);
  s.renderOrder = 10;
  return s;
}

const KIND_ICON = { peak: '▲', hut: '⌂', village: '●', lift: '◆', pass: '⋈', lake: '◉' };

export class Markers {
  constructor(scene, geo) {
    this.scene = scene;
    this.geo = geo;
    this.places = new THREE.Group();
    this.hazards = new THREE.Group();
    this.routes = new THREE.Group();
    scene.add(this.places, this.hazards, this.routes);
    this.me = null;
  }

  addPlaces(places) {
    for (const p of places) {
      const { x, z } = this.geo.latLonToScene(p.lat, p.lon);
      if (!this.geo.inside(x, z)) continue;
      const s = labelSprite(p.name, { icon: KIND_ICON[p.kind] || '', size: p.kind === 'peak' ? 32 : 26 });
      s.position.set(x, this.geo.heightAt(x, z) + 25, z);
      s.userData.place = p;
      this.places.add(s);
    }
  }

  setMe(pos) {
    if (!this.me) {
      // "You are here": a flat blue dot with a white rim and a soft heading beam, lying on the ground
      // (the familiar phone-maps look), plus a screen-facing dot so it still reads from low angles.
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
      dc.shadowColor = 'rgba(0,0,0,0.35)';
      dc.shadowBlur = 8;
      dc.fillStyle = '#ffffff';
      dc.beginPath(); dc.arc(48, 48, 34, 0, Math.PI * 2); dc.fill();
      dc.shadowBlur = 0;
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

  addHazard(pos, label) {
    const g = new THREE.Group();
    const y = this.geo.heightAt(pos.x, pos.z);
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(pos.radius * 0.92, pos.radius, 48),
      new THREE.MeshBasicMaterial({ color: 0xff3b30, transparent: true, opacity: 0.9, side: THREE.DoubleSide, depthTest: false }),
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(pos.x, y + 12, pos.z);
    ring.renderOrder = 9;
    const s = labelSprite(label, { icon: '⚠', bg: 'rgba(200,30,20,0.9)', size: 28 });
    s.position.set(pos.x, y + 30, pos.z);
    g.add(ring, s);
    g.userData = { ...pos, label };
    this.hazards.add(g);
    return g;
  }

  clearHazards() {
    this.hazards.clear();
  }

  // points: [{x, y?, z}] (y = elevation if known). Draws a tube lifted above the ground.
  addRoute(points, { color = 0xffd60a, width = 14, id = 'route', opacity = 0.95, order = 8, tag = null } = {}) {
    this.removeRoute(id);
    const v = points.map((p) => new THREE.Vector3(p.x, Math.max(p.y ?? 0, this.geo.heightAt(p.x, p.z)) + 14, p.z));
    const curve = new THREE.CatmullRomCurve3(v, false, 'centripetal');
    const seg = Math.min(2000, Math.max(64, v.length * 3));
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(curve, seg, width, 6, false),
      new THREE.MeshBasicMaterial({ color, depthTest: false, transparent: true, opacity }),
    );
    tube.renderOrder = order;
    const g = new THREE.Group();
    g.add(tube);
    if (tag) {
      const mid = v[Math.floor(v.length * (0.35 + 0.15 * (Number(tag) - 1)))];
      const s = labelSprite(tag, { bg: '#' + new THREE.Color(color).getHexString(), color: '#0b1117', size: 30 });
      s.position.copy(mid).add(new THREE.Vector3(0, 10, 0));
      g.add(s);
    }
    g.name = id;
    this.routes.add(g);
    const box = new THREE.Box3().setFromPoints(v);
    return box;
  }

  removeRoute(id) {
    const old = this.routes.getObjectByName(id);
    if (old) this.routes.remove(old);
  }
}
