// One owner of the camera. Every new command cancels the running one (see camera-animation.md on lane/prep).
import * as THREE from 'three';
import CameraControls from 'camera-controls';

CameraControls.install({ THREE });

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const easeInOutCubic = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const easeInOutSine = (t) => -(Math.cos(Math.PI * t) - 1) / 2;
const rad = (d) => (d * Math.PI) / 180;
const EYE = 12; // m above the ground in look-around mode on the 10 m map: clear of the 30 m mesh, still "where I stand"
const EYE_FINE = 1.7; // on the 2 m detail patch: a person's eye height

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
      if (this.fp || this.looking) return;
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
    // Look-around mode (see lookAround): the camera stands at my position and turns with the phone.
    this.looking = false; // the mode is on (also while flying in)
    this.lookLive = false; // the phone's orientation drives the camera right now
    this.look = null; // { eye, heading, pitch, roll, to: { heading, pitch, roll }, sensor }
    this.lastOrient = null; // last orientation the phone reported, also outside the mode
    // Without a motion sensor (desktop browser, Xcode simulator) a drag turns the view instead.
    let drag = null;
    dom.addEventListener('pointerdown', (e) => { if (this.lookLive && !this.look.sensor) drag = { x: e.clientX, y: e.clientY }; });
    window.addEventListener('pointermove', (e) => {
      if (!drag || !this.lookLive) return;
      const L = this.look;
      L.to.heading = (L.to.heading - (e.clientX - drag.x) * 0.22 + 360) % 360;
      L.to.pitch = clamp(L.to.pitch + (e.clientY - drag.y) * 0.18, -85, 85);
      drag = { x: e.clientX, y: e.clientY };
      this.wake?.();
    });
    window.addEventListener('pointerup', () => { drag = null; });
    window.addEventListener('pointercancel', () => { drag = null; });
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
    if (this.flying || this.fp || this.looking || this.follow) return;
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
    if (this.looking && !opts.look) this.leaveLook();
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
      // The pose follows the frame's own timestamp (the vsync time every rAF callback of this frame shares), not
      // the moment this callback happens to run: drawn at 30 a second, frames then advance by even steps.
      const frame = (now) => {
        if (my !== this.token) return resolve(false);
        const t = clamp(((now ?? performance.now()) - t0) / (dur * 1000), 0, 1);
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

  // True when the ground hides T from P. Steps are short near the eye, where a small rise hides a lot.
  blocked(P, T) {
    const dist = P.distanceTo(T);
    for (let t = 12; t < dist * 0.97; t += Math.min(60, t * 0.1)) {
      const f = t / dist;
      const x = P.x + (T.x - P.x) * f;
      const z = P.z + (T.z - P.z) * f;
      if (this.geo.inside(x, z) && P.y + (T.y - P.y) * f < this.geo.groundAt(x, z) - 3) return true;
    }
    return false;
  }

  // Azimuth with a clear view of the target, as close as possible to the current one (or to the one asked for).
  clearAzimuth(target, distance, pitch, want = null) {
    const { p, t } = this.pose();
    const cur = want ?? (Math.atan2(p.x - t.x, p.z - t.z) * 180) / Math.PI;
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
    this.leaveLook();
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
    this.fpEye = eye;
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

  // Look around: the eye is where the user stands and the view turns with the phone, like looking through it.
  // Orientation comes from orient() (the phone's motion sensors, or the simulator's controls); until the first
  // reading arrives, a drag turns the view.
  async lookAround(pos, headingDeg = 0) {
    this.leaveFirstPerson();
    const o = this.lastOrient;
    const start = { heading: o?.heading ?? headingDeg, pitch: o?.pitch ?? 0, roll: o?.roll ?? 0 };
    const eye = new THREE.Vector3(pos.x, this.geo.heightAt(pos.x, pos.z) + EYE, pos.z);
    const a = rad(start.heading);
    const ahead = new THREE.Vector3(eye.x + Math.sin(a) * 300, eye.y + Math.tan(rad(clamp(start.pitch, -40, 40))) * 300, eye.z - Math.cos(a) * 300);
    this.looking = true;
    this.look = { eye, heading: start.heading, pitch: clamp(start.pitch, -40, 40), roll: 0, to: start, sensor: !!o?.sensor };
    this.onMode?.('look');
    this.controls.maxPolarAngle = Math.PI * 0.8; // may arrive looking up
    const done = await this.flyArc(eye, ahead, { bump: 300, clear: EYE - 2, look: true });
    if (!done || !this.looking) return done;
    this.controls.enabled = false; // the phone turns the view now, not the map gestures
    this.camera.near = 3;
    this.camera.fov = 62; // about what the phone's own camera sees in portrait
    this.camera.updateProjectionMatrix();
    this.lookLive = true;
    this.wake?.();
    return true;
  }

  // { heading (deg, 0 = north, clockwise), pitch (deg, 0 = level, up is positive), roll (deg, clockwise) }.
  // Missing fields keep their value. Readings are remembered outside the mode, so it starts in the right direction.
  orient(o = {}, sensor = true) {
    const last = this.lookLive ? this.look.to : this.lastOrient ?? { heading: 0, pitch: 0, roll: 0 };
    const next = {
      heading: Number.isFinite(o.heading) ? ((o.heading % 360) + 360) % 360 : last.heading,
      pitch: Number.isFinite(o.pitch) ? clamp(o.pitch, -85, 85) : last.pitch,
      roll: Number.isFinite(o.roll) ? clamp(o.roll, -90, 90) : last.roll,
    };
    this.lastOrient = { ...next, sensor };
    if (!this.looking) return;
    this.look.to = next;
    this.look.sensor = sensor;
    this.wake?.();
  }

  leaveLook() {
    if (!this.looking) return;
    const live = this.lookLive;
    this.looking = this.lookLive = false;
    this.controls.enabled = true;
    this.controls.maxPolarAngle = Math.PI * 0.56;
    if (live) {
      this.camera.near = 20;
      this.camera.fov = 50;
      this.camera.updateProjectionMatrix();
      // Hand the pose back to the map controls: same place, same direction.
      const d = this.camera.getWorldDirection(new THREE.Vector3());
      const e = this.look.eye;
      this.controls.setLookAt(e.x, e.y, e.z, e.x + d.x * 300, e.y + d.y * 300, e.z + d.z * 300, false);
    }
    this.onMode?.('map');
  }

  // Fits a box of ground on the screen. Default: steeply from above, in the part of the screen the top bar and the
  // sheet leave free (portrait phones: often a wide strip). With { pitch, towards, full, max, ahead }: from that angle
  // above the horizon, looking along the compass direction `towards` (deg, as near to it as the ground allows a
  // clear view), using the whole screen, and never further away than max metres.
  fitBox(box, opts = {}) {
    // strict: keep the direction exactly (e.g. start to goal) and the angle asked for, even where a ridge hides
    // part of the box: the turn and the 3D view matter more there than seeing every metre.
    if (opts.strict && opts.towards != null && opts.pitch != null) {
      const v = this.fitPose(box, opts);
      v.P.y = Math.max(v.P.y, this.groundAt(v.P) + 150);
      return this.flyArc(v.P, v.T, opts);
    }
    const c = new THREE.Vector3();
    const s = new THREE.Vector3();
    box.getCenter(c);
    box.getSize(s);
    const pitch = opts.pitch ?? 55;
    const { w, h } = this.size;
    const free = opts.full ? 1 : clamp((h - this.cover.top - this.cover.bottom) / h, 0.2, 1);
    const tanV = Math.tan((this.camera.fov * Math.PI) / 360);
    const tanH = tanV * (w / h);
    const rad = (pitch * Math.PI) / 180;
    // How wide and how deep the box is as seen from that side.
    const t = opts.towards == null ? 0 : (opts.towards * Math.PI) / 180;
    const wide = Math.abs(s.x * Math.cos(t)) + Math.abs(s.z * Math.sin(t));
    const deep = Math.abs(s.x * Math.sin(t)) + Math.abs(s.z * Math.cos(t));
    // Seen from an angle the near edge is closer and so wider on screen: it has to fit too.
    const near = opts.towards == null ? 0 : (deep / 2) * Math.cos(rad);
    const byWidth = Math.max(wide, 600) / 2 / tanH + near;
    const byHeight = (Math.max(deep, 600) * Math.sin(rad) + s.y * 0.6) / 2 / (tanV * free);
    const dist = Math.min(Math.max(byWidth, byHeight) * 1.12 + 250, opts.max ?? 28000);
    if (opts.towards == null) return this.flyToPoint(c, dist, { pitch });
    // Aim a little beyond the middle: seen from an angle the far half takes less of the screen than the near half,
    // and this brings the box down the screen, clear of what stands at the top.
    c.x += Math.sin(t) * deep * (opts.ahead ?? 0);
    c.z -= Math.cos(t) * deep * (opts.ahead ?? 0);
    // The camera stands on the side the view comes from: opposite the direction it looks along.
    return this.flyToPoint(c, dist, { pitch, azimuth: this.clearAzimuth(c, dist, pitch, -opts.towards) });
  }

  // The pose fitBox would fly to for { pitch, towards, full, max, ahead }, with the azimuth exactly opposite towards.
  fitPose(box, opts) {
    const c = new THREE.Vector3();
    const s = new THREE.Vector3();
    box.getCenter(c);
    box.getSize(s);
    const { w, h } = this.size;
    const free = opts.full ? 1 : clamp((h - this.cover.top - this.cover.bottom) / h, 0.2, 1);
    const tanV = Math.tan((this.camera.fov * Math.PI) / 360);
    const tanH = tanV * (w / h);
    const rad = (opts.pitch * Math.PI) / 180;
    const t = (opts.towards * Math.PI) / 180;
    const wide = Math.abs(s.x * Math.cos(t)) + Math.abs(s.z * Math.sin(t));
    const deep = Math.abs(s.x * Math.sin(t)) + Math.abs(s.z * Math.cos(t));
    const near = (deep / 2) * Math.cos(rad);
    const byWidth = Math.max(wide, 600) / 2 / tanH + near;
    const byHeight = (Math.max(deep, 600) * Math.sin(rad) + s.y * 0.6) / 2 / (tanV * free);
    const dist = Math.min(Math.max(byWidth, byHeight) * 1.12 + 250, opts.max ?? 28000);
    c.x += Math.sin(t) * deep * (opts.ahead ?? 0);
    c.z -= Math.cos(t) * deep * (opts.ahead ?? 0);
    return { P: this.poseFor(c, dist, opts.pitch, -opts.towards), T: c };
  }

  // Compass bearing the camera looks along (deg, 0 = north, clockwise).
  bearing() {
    if (this.lookLive) return this.look.heading;
    const deg = (this.controls.azimuthAngle * 180) / Math.PI;
    return (((360 - deg) % 360) + 360) % 360;
  }

  // Spoken "turn left / right", "look up / down": a step of the view, in whichever mode is on.
  // dh: degrees to the right, dp: degrees up.
  nudge(dh, dp) {
    if (this.lookLive) {
      const L = this.look;
      L.to = { ...L.to, heading: (L.to.heading + dh + 360) % 360, pitch: clamp(L.to.pitch + dp, -85, 85) };
      L.sensor = false; // until the phone reports again
      this.wake?.();
      return true;
    }
    this.cancel();
    this.anchor();
    this.controls.rotate(-rad(dh), rad(dp), !this.reduced);
    return true;
  }

  // Spoken "move left / right / forward / back": slide the map by a third of what is in view. Not while standing.
  slide(right, forward) {
    if (this.fp || this.looking) return false;
    this.cancel();
    this.anchor();
    const { p, t } = this.pose();
    const d = clamp(p.distanceTo(t) * 0.45, 80, 6000);
    if (right) this.controls.truck(right * d, 0, !this.reduced);
    if (forward) this.controls.forward(forward * d, !this.reduced);
    return true;
  }

  northUp() {
    this.cancel();
    this.controls.normalizeRotations();
    return this.controls.rotateAzimuthTo(0, !this.reduced);
  }

  // Where close-up detail should centre, and whether the view is close enough to need it (src/detail.js).
  detailFocus() {
    if (this.looking) return this.look.eye;
    if (this.fp) return this.fpEye;
    return this.pose().t;
  }
  detailOn() {
    if (this.looking || this.fp || this.hold) return true; // hold: a scan area framed from afar keeps its 2 m tiles
    const { p, t } = this.pose();
    return p.distanceTo(t) < 3000;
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
    if (this.lookLive) {
      const L = this.look;
      const k = this.reduced ? 1 : Math.min(1, dt * 12);
      const dh = ((L.to.heading - L.heading + 540) % 360) - 180;
      const dp = L.to.pitch - L.pitch;
      const dr = L.to.roll - L.roll;
      const moving = Math.abs(dh) + Math.abs(dp) + Math.abs(dr) > 0.03;
      if (moving) {
        L.heading = (L.heading + dh * k + 360) % 360;
        L.pitch += dp * k;
        L.roll += dr * k;
      }
      // Standing on the detail patch the eye comes down to a person's height once its tile is drawn.
      const fine = this.geo.fine?.(L.eye.x, L.eye.z);
      const ey = fine != null ? fine + EYE_FINE : this.geo.heightAt(L.eye.x, L.eye.z) + EYE;
      const settling = Math.abs(ey - L.eye.y) > 0.02;
      if (settling) L.eye.y += (ey - L.eye.y) * (this.reduced ? 1 : Math.min(1, dt * 3));
      const near = fine != null ? 0.6 : 3;
      if (this.camera.near !== near) {
        this.camera.near = near;
        this.camera.updateProjectionMatrix();
      }
      const fresh = !L.drawn;
      L.drawn = true;
      this.camera.position.copy(L.eye);
      this.camera.rotation.set(rad(L.pitch), -rad(L.heading), -rad(L.roll), 'YXZ');
      this.camera.updateMatrixWorld();
      return moving || settling || fresh || insetMoved;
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
    const floor = this.groundAt(p) + (this.looking ? EYE - 2 : this.fp ? 15 : 35);
    if (p.y < floor) {
      const t = new THREE.Vector3();
      this.controls.getTarget(t);
      this.controls.setLookAt(p.x, floor, p.z, t.x, t.y, t.z, false);
    }
    return changed || insetMoved || this.flying;
  }
}
