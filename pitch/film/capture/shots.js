// Camera and tool calls for every map frame of the film. One take from the first contour to the red cut.
(() => {
  const { M, H, Z, P, polar, track, want, sm, io, out, lerp, clamp, V, S, d, geo, F, T } = window.film;
  const E = T.EV, BEAT = T.BEAT, b = (n) => n * BEAT;
  const mid = (a, c, u, up = 0) => new V(lerp(a.x, c.x, u), lerp(a.y, c.y, u) + up, lerp(a.z, c.z, u));
  const C = (f, c, az, pitch, dist, fov) => ({ f, p: polar(c, az, pitch, dist), t: c.clone(), fov });
  const M1 = M.clone().add(new V(150, 120, -80)), M2 = M.clone().add(new V(700, -900, -100));
  const zh = mid(Z, H, 0.5, -60);
  const at = (f, p, t, fov) => ({ f, p, t, fov });
  const off = (c, x, y, z) => c.clone().add(new V(x, y, z));
  film.keys = [
    C(b(5), M1, 133, 3, 7600, 36),
    C(b(9), M1, 125, 4.5, 6500, 36),
    C(b(10), M1, 120, 5.5, 5300, 37),
    C(b(15), M1, 108, 8, 4500, 38),
    C(b(18.2), off(M, 320, -420, -40), 96, 10, 3900, 40),
    at(b(19.6), off(H, 1150, 420, 620), off(M, 250, -650, 60), 46),
    at(b(20.4), off(H, 420, 210, 420), off(M, 380, -900, 40), 50),
    at(b(21.2), off(H, 560, 250, -330), off(H, -120, 60, 60), 46),
    C(b(22.6), mid(H, M, 0.3, 40), 124, 18, 2300, 43),
    C(b(27), mid(H, M, 0.5, -20), 132, 22, 4300, 40),
    C(b(32), mid(H, M, 0.5, -160), 160, 24, 5300, 40),
    C(b(33.6), zh, 120, 36, 4300, 42),
    C(b(37.2), mid(Z, H, 0.55, -40), 100, 24, 2900, 44),
  ];
  const rolls = [[b(18.2), 0], [b(19.7), -0.10], [b(20.7), 0.12], [b(22), 0], [b(32), 0], [b(33), -0.03], [b(34.5), 0]].map(([f, r]) => ({ f, p: new V(r, 0, 0), t: new V(), fov: 0 }));
  const take = track(film.keys);
  const endT = (() => { const s = S._core.meScene(); return new V(s.x - 1700, geo.heightAt(s.x, s.z) + 420, s.z + 650); })();
  const endP = d.poseFor(endT, 7600, 21, 108);
  // Walking the traced line: arc-length points of option 1.
  film.line = null;
  const along = (m) => { const L = film.line; let i = 0; while (i < L.cum.length - 2 && L.cum[i + 1] < m) i++; const u = clamp((m - L.cum[i]) / Math.max(1e-6, L.cum[i + 1] - L.cum[i]), 0, 1); const x = lerp(L.pts[i].x, L.pts[i + 1].x, u), z = lerp(L.pts[i].z, L.pts[i + 1].z, u); return { x, z, y: geo.fine?.(x, z) ?? geo.heightAt(x, z) }; };
  film.along = (m) => along(m);
  film.setLine = (o = 0) => {
    const pts = S._core.traced.opts[o].points; const s = []; // smoothed the way the page smooths its line
    const c = new (pts[0].constructor === Object ? Object : Object)();
    for (let i = 0; i < pts.length; i++) { let x = 0, z = 0, n = 0; for (let k = -2; k <= 2; k++) { const q = pts[clamp(i + k, 0, pts.length - 1)]; x += q.x; z += q.z; n++; } s.push({ x: x / n, z: z / n }); }
    const cum = [0]; for (let i = 1; i < s.length; i++) cum.push(cum[i - 1] + Math.hypot(s[i].x - s[i - 1].x, s[i].z - s[i - 1].z));
    film.line = { pts: s, cum };
  };
  const WALK0 = 2413, WALKV = 0.1; // metres in, metres per frame while standing
  const eyeAt = (f) => { const m = WALK0 + (f - E.ground) * WALKV; const a = along(Math.max(0, m)); let y = 0; for (let k = -4; k <= 4; k++) y += along(Math.max(0, m + k * 3)).y; a.y = Math.max(a.y, y / 9) + 5.2 + 5 * Math.exp(-Math.max(0, f - E.ground) / 26); return { m, a }; };
  film.camera = (f) => {
    want.roll = f < b(36) ? track(rolls)(f).p.x : 0; want.ox = 0; want.oy = 0; want.near = 20;
    if (f >= E.pull - 1) { // the last shot: the page's own opening view
      const u = out((f - E.pull) / (E.mark - E.pull + 90));
      const p0 = polar(endT.clone().add(new V(-900, 300, 300)), 100, 14, 5200);
      want.p.lerpVectors(p0, endP, u); want.t.lerpVectors(endT.clone().add(new V(-900, 300, 300)), endT, u); want.fov = lerp(42, 50, u); want.focus = H; want.standing = false;
      return;
    }
    const D0 = E.look, D1 = E.ground;
    if (f <= D0 || !film.line) { const c = take(f); want.p.copy(c.p); want.t.copy(c.t); want.fov = c.fov; want.focus = H; return; }
    const c = take(Math.min(f, b(37.2) + 12)), { m, a } = eyeAt(Math.max(f, D1));
    const look = along(m + 34); const dl = Math.hypot(look.x - a.x, look.z - a.z), dm = Math.hypot(M.x - a.x, M.z - a.z); const hx = lerp((look.x - a.x) / dl, (M.x - a.x) / dm, 0.45), hz = lerp((look.z - a.z) / dl, (M.z - a.z) / dm, 0.45); const aim = new V(a.x + hx * 120, a.y + 24, a.z + hz * 120);
    const u = clamp((f - D0) / (D1 - D0), 0, 1), e = io(u), q = Math.pow(e, 0.9);
    const start = take(D0);
    want.p.set(lerp(start.p.x, a.x, q), lerp(start.p.y, a.y, 1 - Math.pow(1 - e, 1.5)), lerp(start.p.z, a.z, q));
    const g = geo.heightAt(want.p.x, want.p.z) + lerp(50, 1.9, Math.pow(e, 6)); if (u < 1) want.p.y = Math.max(want.p.y, g);
    want.t.lerpVectors(start.t, aim, sm(u)); want.fov = lerp(start.fov, 60, e); want.near = u > 0.9 ? 0.6 : lerp(20, 3, u);
    want.focus = u > 0.5 ? new V(a.x, a.y, a.z) : H;
    if (u >= 1) { const s = f - D1; want.p.y = a.y + Math.sin(s * 0.16) * 0.035; want.roll = Math.sin(s * 0.08) * 0.0025; }
  };
  film.mood = track([[b(5), 1, 0], [b(9), 1, 0], [b(15), 1, 0.22], [b(19), 1, 0.45], [b(22), 1, 0.30], [b(27), 1, 0.34], [b(32), 1, 0.2], [b(37), 1, 0.22], [b(38.6), 1, 0.30], [b(41), 1, 0.36]].map(([f, m, w]) => ({ f, p: new V(m, w, 0), t: new V(), fov: 0 })));
  film.title = null;
  film.drawTitle = (f) => {
    if (!film.title) return; const { group, total } = film.title, E9 = E.burst;
    const on = f >= E9 - 2 && f < b(14.7);
    const c = want.p, dir = new V(M.x - c.x, 0, M.z - c.z).normalize(), right = new V(-dir.z, 0, dir.x);
    const back = 1300, D = Math.hypot(M.x - c.x, M.z - c.z) + back, W = 2 * D * Math.tan(want.fov * Math.PI / 360) * (16 / 9) * 0.78, k = W / total;
    group.forEach((m, i) => {
      m.visible = on; if (!on) return;
      const t = out((f - E9 - Math.abs(i - 2.5) * 2.2) / 46), base = lerp(M.y - 1450 - 900, M.y - 800, t), gone = clamp((f - b(14.0)) / 17, 0, 1);
      m.position.set(M.x + dir.x * back + right.x * m.userData.cx * k, base + gone * gone * 500, M.z + dir.z * back + right.z * m.userData.cx * k);
      m.scale.set(k, k, k); m.rotation.set(0, Math.atan2(-dir.x, -dir.z), 0); m.material.uniforms.o.value = clamp((f - E9) / 10, 0, 1) * (1 - gone);
    });
  };
  // Tool calls, in film order. ms = how far the page's clock moves for each film frame (1000/60 = real time).
  film.busyDone = null;
  film.calls = [
    { f: E.release, run: () => S.apply({ name: 'fly_to', arguments: { place: 'Hörnli hut' } }) },
    { f: E.sweep, run: () => S.apply({ name: 'set_layer', arguments: { layer: 'slope', visible: true } }) },
    { f: E.card - 8, run: () => { S.apply({ name: 'set_layer', arguments: { layer: 'slope', visible: false } }); } },
    { f: E.card, run: () => { S.apply({ name: 'set_layer', arguments: { layer: 'avalanche', visible: true } }); } },
    { f: E.trace - 10, run: () => S.apply({ name: 'set_layer', arguments: { layer: 'avalanche', visible: false } }) },
    { f: E.trace, run: () => { film.trace = S.apply({ name: 'trace_route', arguments: { to: film.goal ?? 'Hörnli hut' } }).then((r) => { film.traceResult = r; film.setLine(2); }); } },
    { f: E.lines + 34, run: () => S.apply({ name: 'select_route', arguments: { option: 3 } }) },
    { f: E.look - 4, run: () => { S._core.search.stop(); S.apply({ name: 'ui_action', arguments: { action: 'start_route' } }); } },
    { f: E.red + 40, run: () => { S.apply({ name: 'clear_route', arguments: {} }); } },
  ];
  film.labels = (f) => { S._markers.places.visible = f >= b(19); };
  film.uniforms = (f) => {
    const title = f < E.burst + 160 && f >= 0;
    if (!title || f >= E.pull) { F.uFilmR.value = 1e9; return; }
    const u = clamp((f - E.burst) / 100, 0, 1);
    F.uFilmD.value = 6200 * Math.pow(clamp((f - E.contours) / (E.burst - E.contours), 0, 1), 0.85) * (f > E.contours ? 1 : 0);
    F.uFilmR.value = f < E.burst ? 0 : 60 + 9000 * Math.pow(u, 1.15) + 90000 * Math.pow(u, 6);
    if (u >= 1) F.uFilmR.value = 1e9;
  };
  film.speed = (f) => (f >= E.trace && f < E.lines ? film.traceSpeed ?? 4.6 : f >= E.sweep && f < E.card ? 1.35 : f >= E.card && f < E.trace ? 1.6 : f >= E.lines && f < E.look ? 1.5 : 1);
  film.done = new Set();
  film.frame = async (f, quiet) => {
    for (const c of film.calls) if (f >= c.f && !film.done.has(c)) { film.done.add(c); if (f - c.f < 2 || !quiet) c.run(); }
    if (f >= E.look + (E.ground - E.look) * 0.8 && f < E.red && !d.looking) { d.looking = true; d.lookLive = true; d.fp = false; d.look = { eye: want.p, heading: 0, pitch: 0, roll: 0, to: { heading: 0, pitch: 0, roll: 0 } }; document.body.dataset.view = 'look'; }
    if (f >= E.pull && d.looking) { d.looking = d.lookLive = false; document.body.dataset.view = 'map'; }
    film.camera(f); film.uniforms(f); film.drawTitle(f); { const m = film.mood(f), day = sm((f - E.pull - 34) / (E.phone - E.pull - 30)); F.uMood.value = f >= E.pull - 1 ? 1 - day : m.p.x; F.uDawn.value = f >= E.pull - 1 ? lerp(0.42, 1, day) : clamp(m.p.y, 0, 1); } if (S._scatter) { if (S._scatter.tufts) S._scatter.tufts.visible = false; if (S._scatter.stones) S._scatter.stones.visible = false; } film.labels?.(f);
    await film.tick((1000 / 60) * film.speed(f));
    for (let i = 0; i < 6; i++) await new Promise((r) => queueMicrotask(r));
  };
})();
