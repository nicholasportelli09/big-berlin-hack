// One owner of the camera. Every new command cancels the running one (see camera-animation.md on lane/prep).
import * as THREE from 'three';
import CameraControls from 'camera-controls';

CameraControls.install({ THREE });

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const easeInOutCubic = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const easeInOutSine = (t) => -(Math.cos(Math.PI * t) - 1) / 2;

export class CameraDirector {
  constructor(camera, dom, geo) {
    this.camera = camera;
    this.geo = geo;
    this.controls = new CameraControls(camera, dom);
    const c = this.controls;
    c.minDistance = 120;
    c.maxDistance = 30000;
    c.maxPolarAngle = Math.PI * 0.56;
    c.smoothTime = 0.35;
    c.dollyToCursor = true;
    c.draggingSmoothTime = 0.06;
    // Map-style navigation: one finger / left drag moves the map along the ground, two fingers pinch to zoom
    // and turn or tilt, right drag (or Shift / Alt + drag) turns and tilts, wheel zooms toward the cursor.
    const A = CameraControls.ACTION;
    c.mouseButtons.left = A.SCREEN_PAN;
    c.mouseButtons.right = A.ROTATE;
    c.mouseButtons.middle = A.DOLLY;
    c.mouseButtons.wheel = A.DOLLY;
    c.touches.one = A.TOUCH_SCREEN_PAN;
    c.touches.two = A.TOUCH_DOLLY_ROTATE;
    c.touches.three = A.TOUCH_ROTATE;
    dom.addEventListener('pointerdown', (e) => {
      c.mouseButtons.left = this.fp || e.shiftKey || e.altKey || e.ctrlKey || e.metaKey ? A.ROTATE : A.SCREEN_PAN;
    }, { capture: true });
    dom.addEventListener('contextmenu', (e) => e.preventDefault());
    // Trackpad pinch arrives as ctrl + wheel; camera-controls would change the lens zoom. Move the camera instead.
    dom.addEventListener('wheel', (e) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (this.fp) return;
      this.cancel();
      this.anchor();
      const { p, t } = this.pose();
      c.dollyTo(clamp(p.distanceTo(t) * Math.exp(e.deltaY * 0.012), c.minDistance, c.maxDistance), true);
    }, { capture: true, passive: false });
    const half = new THREE.Vector3(geo.sizeX / 2, 0, geo.sizeZ / 2);
    c.setBoundary(new THREE.Box3(new THREE.Vector3(-half.x, 0, -half.z), new THREE.Vector3(half.x, 6000, half.z)));
    c.addEventListener('controlstart', () => { this.touching = true; this.cancel(); this.anchor(); });
    c.addEventListener('control', () => this.wake?.());
    c.addEventListener('controlend', () => { this.touching = false; });
    dom.addEventListener('wheel', () => this.wake?.(), { passive: true });
    c.addEventListener('sleep', () => this.anchor());
    this.touching = false; // a finger (or the mouse) is moving the map right now
    this.wake = null; // () => void: the page restarts its frame loop
    this.token = 0;
    this.follow = null; // function returning {x,z} to track, or null
    this.reduced = false; // prefers-reduced-motion: cut instead of fly
    this.size = { w: 1, h: 1 };
    this.inset = 0; // px of the bottom covered by the sheet; the optical centre moves up by half of it
    this.insetTarget = 0;
    this.fp = false; // first-person mode (see firstPerson)
    this.onMode = null; // (mode: 'fp' | 'map') => void
    this.cover = { top: 0, bottom: 0 }; // px of the screen hidden by the top bar and by the dock + sheet
  }

  cancel() {
    this.wake?.();
    this.token++;
    this.flying = false;
    this.follow = null;
  }

  // Keep the pivot on the ground: move the orbit point to the terrain under the crosshair without moving the
  // view. Zooming and turning then always happen around what the user is looking at.
  anchor() {
    if (this.flying || this.fp || this.follow) return;
    const hit = this.probe();
    if (!hit || hit.dist < this.controls.minDistance || hit.dist > this.controls.maxDistance) return;
    const { p, t } = this.pose();
    if (Math.hypot(t.x - hit.x, t.y - hit.y, t.z - hit.z) < 8) return;
    this.controls.setLookAt(p.x, p.y, p.z, hit.x, hit.y, hit.z, false);
  }

  pose() {
    const p = new THREE.Vector3();
    const t = new THREE.Vector3();
    this.controls.getPosition(p);
    this.controls.getTarget(t);
    return { p, t };
  }

  // Animate from the current pose to (P1, T1) along an arc. Resolves true when done, false if interrupted.
  flyArc(P1, T1, opts = {}) {
    this.cancel();
    if (this.fp && !opts.fp) this.leaveFirstPerson();
    const clear = opts.clear ?? 60;
    const my = this.token;
    const { p: P0, t: T0 } = this.pose();
    const d = P0.distanceTo(P1) + T0.distanceTo(T1) * 0.5;
    const dur = this.reduced ? 0.001 : opts.duration ?? clamp(0.9 + 0.35 * Math.log2(1 + d / 1000), 1.2, 3.5);
    const bump = opts.bump ?? (d < 300 ? 0 : clamp(d * 0.25, 150, 1800));
    const P = new THREE.Vector3();
    const T = new THREE.Vector3();
    const t0 = performance.now();
    this.flying = true;
    return new Promise((resolve) => {
      const frame = () => {
        if (my !== this.token) return resolve(false);
        const t = clamp((performance.now() - t0) / (dur * 1000), 0, 1);
        const e = easeInOutCubic(t);
        T.lerpVectors(T0, T1, easeInOutSine(t));
        P.lerpVectors(P0, P1, e);
        P.y += bump * 4 * e * (1 - e);
        P.y = Math.max(P.y, this.groundAt(P) + clear);
        this.controls.setLookAt(P.x, P.y, P.z, T.x, T.y, T.z, false);
        if (t < 1) requestAnimationFrame(frame);
        else { this.flying = false; resolve(true); }
      };
      requestAnimationFrame(frame);
    });
  }

  groundAt(v) {
    return this.geo.inside(v.x, v.z) ? this.geo.heightAt(v.x, v.z) : this.geo.meta.min_m;
  }

  // A camera pose looking at target from an azimuth (deg, 0 = from south looking north), pitch (deg above horizon), distance (m).
  poseFor(target, distance, pitchDeg = 38, azimuthDeg = null) {
    let az = azimuthDeg;
    if (az === null) {
      const { p, t } = this.pose();
      az = (Math.atan2(p.x - t.x, p.z - t.z) * 180) / Math.PI; // keep the user's current heading
    }
    const a = (az * Math.PI) / 180;
    const pitch = (pitchDeg * Math.PI) / 180;
    const P = new THREE.Vector3(
      target.x + Math.sin(a) * Math.cos(pitch) * distance,
      target.y + Math.sin(pitch) * distance,
      target.z + Math.cos(a) * Math.cos(pitch) * distance,
    );
    return P;
  }

  // Lowest clearance (m) of the sight line camera -> target above the terrain (negative = blocked).
  clearance(P, T) {
    let min = Infinity;
    for (let i = 1; i < 24; i++) {
      const f = i / 24;
      const x = P.x + (T.x - P.x) * f;
      const z = P.z + (T.z - P.z) * f;
      const y = P.y + (T.y - P.y) * f;
      const g = this.geo.inside(x, z) ? this.geo.heightAt(x, z) : this.geo.meta.min_m;
      min = Math.min(min, (y - g) / (1 - f * 0.9)); // be lenient right next to the target
    }
    return min;
  }

  // Azimuth with a clear view of the target, as close as possible to the current one.
  clearAzimuth(target, distance, pitch) {
    const { p, t } = this.pose();
    const cur = (Math.atan2(p.x - t.x, p.z - t.z) * 180) / Math.PI;
    let best = null;
    for (let k = 0; k < 24; k++) {
      const off = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 15;
      const az = cur + off;
      const c = this.clearance(this.poseFor(target, distance, pitch, az), target);
      const score = Math.min(c, 120) - Math.abs(off) * 0.2;
      if (c > 40 && Math.abs(off) <= 45) return az;
      if (!best || score > best.score) best = { az, score };
    }
    return best.az;
  }

  flyToPoint(target, distance, opts = {}) {
    const pitch = opts.pitch ?? 38;
    const az = opts.azimuth ?? this.clearAzimuth(target, distance, pitch);
    const P1 = this.poseFor(target, distance, pitch, az);
    return this.flyArc(P1, target.clone(), opts);
  }

  overview() {
    const T = new THREE.Vector3(0, 2600, 0);
    return this.flyToPoint(T, 16500, { pitch: 40, azimuth: 25 });
  }

  topDown() {
    const { t, p } = this.pose();
    const dist = clamp(p.distanceTo(t), 2000, 22000);
    const P1 = new THREE.Vector3(t.x, t.y + dist, t.z + 1); // +1 keeps the up vector defined; north stays up
    return this.flyArc(P1, t.clone());
  }

  zoom(factor) {
    this.cancel();
    const { p, t } = this.pose();
    const dist = p.distanceTo(t);
    const next = clamp(dist * factor, this.controls.minDistance, this.controls.maxDistance);
    return this.controls.dollyTo(next, !this.reduced).then(() => true);
  }

  // First person: the eye stands at `pos` (a little above the ground, so the 10 m grid reads) and looks along heading
  // (deg, 0 = north). The orbit point sits 2 m ahead of the eye, so a drag turns the head instead of moving.
  async firstPerson(pos, headingDeg = 0) {
    const a = (headingDeg * Math.PI) / 180;
    // Stand 30 m up, or higher if a bump right ahead would fill the view (at most 150 m up).
    const g0 = this.geo.heightAt(pos.x, pos.z);
    let y = g0 + 30;
    for (let d = 20; d <= 500; d += 20) {
      const x = pos.x + Math.sin(a) * d;
      const z = pos.z - Math.cos(a) * d;
      if (this.geo.inside(x, z)) y = Math.max(y, this.geo.heightAt(x, z) + 14 - d * 0.04);
    }
    const eye = new THREE.Vector3(pos.x, Math.min(y, g0 + 150), pos.z);
    const ahead = new THREE.Vector3(eye.x + Math.sin(a) * 2, eye.y + 0.1, eye.z - Math.cos(a) * 2);
    const c = this.controls;
    c.minDistance = 1;
    c.maxDistance = 30000;
    c.minPolarAngle = Math.PI * 0.22;
    c.maxPolarAngle = Math.PI * 0.8; // may look up at the summits
    c.truckSpeed = 0;
    c.touches.one = CameraControls.ACTION.TOUCH_ROTATE;
    c.azimuthRotateSpeed = c.polarRotateSpeed = -0.45; // drag pulls the view along with the finger, as in a panorama
    this.fp = true;
    this.onMode?.('fp');
    const done = await this.flyArc(eye, ahead, { bump: 300, clear: 26, fp: true });
    if (done && this.fp) c.minDistance = c.maxDistance = 2; // no zoom while standing here
    return done;
  }

  leaveFirstPerson() {
    if (!this.fp) return;
    const c = this.controls;
    this.fp = false;
    c.minDistance = 120;
    c.maxDistance = 30000;
    c.minPolarAngle = 0;
    c.maxPolarAngle = Math.PI * 0.56;
    c.truckSpeed = 2;
    c.touches.one = CameraControls.ACTION.TOUCH_SCREEN_PAN;
    c.azimuthRotateSpeed = c.polarRotateSpeed = 1;
    this.onMode?.('map');
  }

  fitBox(box) {
    const c = new THREE.Vector3();
    const s = new THREE.Vector3();
    box.getCenter(c);
    box.getSize(s);
    // Fit into the part of the screen the top bar and the sheet leave free (portrait phones: often a wide strip).
    const pitch = 55;
    const { w, h } = this.size;
    const free = clamp((h - this.cover.top - this.cover.bottom) / h, 0.2, 1);
    const tanV = Math.tan((this.camera.fov * Math.PI) / 360);
    const tanH = tanV * (w / h);
    const byWidth = Math.max(s.x, 600) / 2 / tanH;
    const byHeight = (Math.max(s.z, 600) * Math.sin((pitch * Math.PI) / 180) + s.y * 0.6) / 2 / (tanV * free);
    const dist = Math.max(byWidth, byHeight) * 1.12 + 250;
    return this.flyToPoint(c, Math.min(dist, 28000), { pitch });
  }

  // Compass bearing the camera looks along (deg, 0 = north, clockwise).
  bearing() {
    const deg = (this.controls.azimuthAngle * 180) / Math.PI;
    return (((360 - deg) % 360) + 360) % 360;
  }

  northUp() {
    this.cancel();
    this.controls.normalizeRotations();
    return this.controls.rotateAzimuthTo(0, !this.reduced);
  }

  setSize(w, h) {
    this.size = { w, h };
    this.applyInset();
  }

  // Tell the camera what the UI covers; the optical centre moves to the middle of the free area.
  setCover(top, bottom) {
    this.cover = { top, bottom };
    this.wake?.();
    this.insetTarget = bottom - top;
  }

  applyInset() {
    const { w, h } = this.size;
    this.camera.setViewOffset(w, h, 0, this.inset / 2, w, h);
  }

  // Terrain point under the optical centre (the crosshair): march the view ray down to the ground.
  probe() {
    const p = this.camera.getWorldPosition(new THREE.Vector3());
    const d = this.camera.getWorldDirection(new THREE.Vector3());
    let t = 0;
    for (let i = 0; i < 220; i++) {
      const x = p.x + d.x * t;
      const y = p.y + d.y * t;
      const z = p.z + d.z * t;
      if (!this.geo.inside(x, z)) { if (t > 40000) return null; t += 200; continue; }
      const g = this.geo.heightAt(x, z);
      if (y - g < 2) return { x, z, y: g, dist: t };
      t += Math.max(8, (y - g) * 0.45);
    }
    return null;
  }

  update(dt) {
    let insetMoved = false;
    if (Math.abs(this.insetTarget - this.inset) > 0.5) {
      this.inset += (this.insetTarget - this.inset) * (this.reduced ? 1 : Math.min(1, dt * 8));
      this.applyInset();
      insetMoved = true;
    }
    if (this.follow) {
      const f = this.follow();
      if (f) {
        const { p, t } = this.pose();
        const y = this.geo.heightAt(f.x, f.z);
        const dx = f.x - t.x;
        const dz = f.z - t.z;
        const dy = y - t.y;
        if (Math.hypot(dx, dz) > 1) this.controls.setLookAt(p.x + dx, p.y + dy, p.z + dz, f.x, y, f.z, true);
      }
    }
    const changed = this.controls.update(dt);
    // Terrain clamp: never go below the ground.
    const p = new THREE.Vector3();
    this.controls.getPosition(p);
    const floor = this.groundAt(p) + (this.fp ? 15 : 35);
    if (p.y < floor) {
      const t = new THREE.Vector3();
      this.controls.getTarget(t);
      this.controls.setLookAt(p.x, floor, p.z, t.x, t.y, t.z, false);
    }
    return changed || insetMoved || this.flying;
  }
}
