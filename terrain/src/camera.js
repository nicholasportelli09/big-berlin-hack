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
    c.addEventListener('controlstart', () => this.cancel());
    this.token = 0;
    this.follow = null; // function returning {x,z} to track, or null
  }

  cancel() {
    this.token++;
    this.follow = null;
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
    const my = this.token;
    const { p: P0, t: T0 } = this.pose();
    const d = P0.distanceTo(P1) + T0.distanceTo(T1) * 0.5;
    const dur = opts.duration ?? clamp(0.9 + 0.35 * Math.log2(1 + d / 1000), 1.2, 3.5);
    const bump = opts.bump ?? (d < 300 ? 0 : clamp(d * 0.25, 150, 1800));
    const P = new THREE.Vector3();
    const T = new THREE.Vector3();
    const t0 = performance.now();
    return new Promise((resolve) => {
      const frame = () => {
        if (my !== this.token) return resolve(false);
        const t = clamp((performance.now() - t0) / (dur * 1000), 0, 1);
        const e = easeInOutCubic(t);
        T.lerpVectors(T0, T1, easeInOutSine(t));
        P.lerpVectors(P0, P1, e);
        P.y += bump * 4 * e * (1 - e);
        P.y = Math.max(P.y, this.groundAt(P) + 60);
        this.controls.setLookAt(P.x, P.y, P.z, T.x, T.y, T.z, false);
        if (t < 1) requestAnimationFrame(frame);
        else resolve(true);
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
    return this.controls.dollyTo(next, true).then(() => true);
  }

  // Eye near the ground at `pos`, looking along heading (deg, 0 = north).
  firstPerson(pos, headingDeg = 0) {
    const a = (headingDeg * Math.PI) / 180;
    const eye = new THREE.Vector3(pos.x, this.geo.heightAt(pos.x, pos.z) + 40, pos.z);
    const ahead = new THREE.Vector3(pos.x + Math.sin(a) * 800, 0, pos.z - Math.cos(a) * 800);
    ahead.y = Math.max(this.groundAt(ahead) + 20, eye.y - 60);
    return this.flyArc(eye, ahead, { bump: 400 });
  }

  fitBox(box) {
    const c = new THREE.Vector3();
    const s = new THREE.Vector3();
    box.getCenter(c);
    box.getSize(s);
    const r = Math.max(s.x, s.z, 600);
    // Fit the box's width into the narrower field of view (portrait phones), with room for the cards on top.
    const vfov = (this.camera.fov * Math.PI) / 180;
    const hfov = 2 * Math.atan(Math.tan(vfov / 2) * this.camera.aspect);
    const fov = Math.min(vfov, hfov);
    const dist = (r / 2 / Math.tan(fov / 2)) * 0.95 + 300;
    return this.flyToPoint(c, Math.min(dist, 26000), { pitch: 55 });
  }

  update(dt) {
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
    const floor = this.groundAt(p) + 35;
    if (p.y < floor) {
      const t = new THREE.Vector3();
      this.controls.getTarget(t);
      this.controls.setLookAt(p.x, floor, p.z, t.x, t.y, t.z, false);
    }
    return changed;
  }
}
