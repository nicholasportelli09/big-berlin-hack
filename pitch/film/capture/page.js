// Runs inside the capture page. film.prep(shot, fps) sets a shot up with real tool calls; film.frame(f) places the
// camera for film frame f and draws it. Heights are metres, x = east, z = south (terrain/src/geo.js).
(() => {
  const S = window.summit, d = S._director, cam = S._camera, geo = S._geo, clk = window.__clk, V = cam.position.constructor;
  const T = window.__TL;
  const P = (lat, lon, up = 0) => { const s = geo.latLonToScene(lat, lon); return new V(s.x, geo.heightAt(s.x, s.z) + up, s.z); };
  const M = P(45.97639, 7.65861), H = P(45.98214, 7.67695), Z = P(45.9908, 7.70683);
  const ZM = P(46.01754, 7.74657); // Zermatt
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const sm = (t) => { t = clamp(t, 0, 1); return t * t * t * (t * (t * 6 - 15) + 10); };
  const io = (t) => { t = clamp(t, 0, 1); return t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2; };
  const out = (t) => 1 - (1 - clamp(t, 0, 1)) ** 4;
  const lerp = (a, b, t) => a + (b - a) * t;
  const polar = (c, az, pitch, dist) => { const a = az * Math.PI / 180, p = pitch * Math.PI / 180; return new V(c.x + Math.sin(a) * Math.cos(p) * dist, c.y + Math.sin(p) * dist, c.z + Math.cos(a) * Math.cos(p) * dist); };
  // Smooth keyframed path: Catmull-Rom through keys (monotone time), so one take has no corners.
  const track = (keys) => (f) => {
    const n = keys.length; if (f <= keys[0].f) { } let i = 0; while (i < n - 2 && f > keys[i + 1].f) i++;
    const k = [keys[Math.max(0, i - 1)], keys[i], keys[i + 1], keys[Math.min(n - 1, i + 2)]];
    const t1 = k[1].f, t2 = k[2].f, u = clamp((f - t1) / (t2 - t1), 0, 1), dt = t2 - t1;
    const her = (g) => { const p = k.map(g); const m1 = k[0] === k[1] ? 0 : (p[2] - p[0]) / (t2 - k[0].f) * dt, m2 = k[3] === k[2] ? 0 : (p[3] - p[1]) / (k[3].f - t1) * dt; const u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * p[1] + (u3 - 2 * u2 + u) * m1 + (-2 * u3 + 3 * u2) * p[2] + (u3 - u2) * m2; };
    return { p: new V(her((x) => x.p.x), her((x) => x.p.y), her((x) => x.p.z)), t: new V(her((x) => x.t.x), her((x) => x.t.y), her((x) => x.t.z)), fov: her((x) => x.fov ?? 40) };
  };
  const want = { p: new V(), t: new V(), fov: 50, near: 20, off: 0 };
  const WIDE = !!window.__wide;
  if (WIDE) {
    d.update = () => {
    if (cam.fov !== want.fov || cam.near !== want.near) { cam.fov = want.fov; cam.near = want.near; }
    const { w, h } = d.size; cam.setViewOffset(w, h, (want.ox ?? 0) * w, (want.oy ?? 0) * h, w, h);
    cam.position.copy(want.p); cam.up.set(0, 1, 0); cam.lookAt(want.t); if (want.roll) cam.rotateZ(want.roll); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    return true;
  };
    // close-up tiles by the page's own rule: around what the camera looks at, within 3 km (terrain/src/camera.js)
    d.detailFocus = () => want.focus ?? want.t; d.detailOn = () => want.detail ?? (d.looking || want.p.distanceTo(want.t) < 3000);
  }
  const look = (c) => { want.p.copy(c.p); want.t.copy(c.t); want.fov = c.fov; };
  // The page's CSS transitions and animations, held and moved by the film's clock (real time, whatever the map's speed).
  const anim = (ms) => { for (const x of document.getAnimations()) { if (x.__t === undefined) { x.pause(); x.__t = 0; } x.__t += ms; const end = x.effect?.getComputedTiming().endTime ?? 0; try { if (Number.isFinite(end) && x.__t >= end) x.finish(); else x.currentTime = x.__t; } catch { } } };
  const tick = async (ms, ui = 1000 / 60) => { S._invalidate(); await clk.step(ms); if (!WIDE) anim(ui); };
  const settle = async (max = 240) => { for (let i = 0; i < max; i++) { await tick(0.001); await clk.sleep(25); if (S._detail.loading === 0 && i > 12 && ![...S._detail.tiles.values()].some((t) => t.state === 'loading' || t.state === 'loaded')) break; } };
  window.film = { wide: WIDE, anim, ZM, M, H, Z, P, polar, track, want, look, tick, settle, sm, io, out, lerp, clamp, V, S, d, geo, T, clk, shots: {} };
})();
