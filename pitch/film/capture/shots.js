// What happens on the map, for both takes: the wide one (the film places the camera) and the phone one (the page's
// own camera and its own interface). Every change on screen is one of the page's real tool calls, made on the beat.
(() => {
  const { ZM, M, H, Z, polar, track, want, sm, io, out, lerp, clamp, V, S, d, geo, T } = window.film;
  const E = T.EV, LONG = T.CUT === 50, BEAT = T.BEAT, b = (n) => n * BEAT, WIDE = window.film.wide;
  const A = (name, args = {}) => S.apply({ name, arguments: args });
  const layer = (l, v) => A('set_layer', { layer: l, visible: v });
  const said = (t) => { if (!WIDE) S.voice({ state: 'thinking', transcript: t }); };

  // Tool calls, in film order: the same list for both takes.
  film.calls = [
    // the phone's map is turned north up first (what a tap on the compass does): from the north the page draws Zermatt cleanly
    { f: E.phoneIn - 16, run: () => { if (!WIDE) d.northUp(); } },
    { f: E.fly, run: () => { said('Fly to Zermatt'); A('fly_to', { place: 'Zermatt' }); } },
    { f: E.slope, run: () => { said('Where is it steeper than thirty degrees?'); layer('slope', true); } },
    { f: E.aval, run: async () => { said('What is the avalanche danger here?'); await layer('slope', false); layer('avalanche', true); A('get_avalanche_forecast', { place: 'my_position' }); } },
    { f: E.topo, run: async () => { if (!WIDE) await A('ui_action', { action: 'close' }); said('Show the trails on the topo map'); await layer('avalanche', false); await layer('topo', true); } },
    { f: E.trailsOn, run: () => layer('routes', true) },
    { f: E.ridge, run: async () => { said('Show the Hörnli ridge'); await layer('routes', false); S._layers.set('satellite', true); A('show_route', { route: 'Hörnli ridge' }); } },
    { f: E.trace, run: async () => { said('Find a route to the Hörnli hut'); film.trace = A('trace_route', { to: 'Hörnli hut' }).then((r) => { film.traceResult = r; film.setLine(0); }); } },
    // the three lines are compared: line 2, then back to line 1
    ...(LONG ? [{ f: E.lines + 24, run: () => A('select_route', { option: 2 }) }, { f: E.lines + 50, run: () => A('select_route', { option: 1 }) }] : []),
    { f: E.go, run: () => { S._core.search?.stop?.(); said('Let’s go'); A('ui_action', { action: 'start_route' }); } },
    { f: E.ground, run: () => { if (!WIDE) A('ui_action', { action: 'look_around' }); } },
    { f: E.photo, run: () => { if (!WIDE) { A('ui_action', { action: 'map_view' }); S.ui.show('camera'); } } },
    { f: E.shutter, run: () => { if (!WIDE) A('ui_action', { action: 'take_photo' }); } },
    // the line around the hazard is worked out the same way, but its search is not replayed a second time: the page's own reduced-motion path
    { f: E.hazard, run: () => { S._core.reduced = () => true; film.hazard = A('assess_hazards', { hazard: 'crevasse', level: 'avoid', action: 'go_around', reroute_to: 'Hörnli hut' }); } },
    { f: E.sos, run: () => { said('Emergency. My friend fell, his leg is broken, he is conscious. There are two of us.'); if (!WIDE) A('create_emergency_report', { incident_type: 'fall', casualties: 1, group_size: 2, injury: 'leg', conscious: true }); } },
    // the end card: the page's opening view, a little closer, then its own flight home
    { f: E.end - 13, run: () => { if (!WIDE) S.ui.zoom(0.5); } },
    { f: E.end + 14, run: () => { if (!WIDE) S.ui.home(); } },
    { f: E.end + 170, run: () => { if (!WIDE) S.ui.zoom(0.8); } },
  ];
  // How far the page's clock moves per film frame, in real-time frames. The 50 s film runs close to real time; only
  // the slope scan, the stored route and the route search (8 s in the app) are quicker. 1 = real time.
  const SPEED = LONG
    ? [[E.fly, 1], [E.slope, 1.6], [E.aval, 1.1], [E.topo, 1], [E.ridge, 1.2], [E.trace, 5.1], [E.lines, 1.2], [E.go, 1], [E.end - 15, 3], [E.end, 0.6]]
    : [[E.fly, 1.9], [E.slope, 3.2], [E.aval, 2.2], [E.topo, 1.6], [E.ridge, 2.4], [E.trace, 9.5], [E.lines, 2.6], [E.go, 1.4], [E.photo, 1.6], [E.hazard, 1.5], [E.sos, 1], [E.end - 15, 3], [E.end, 0.6]]; // the 30 s cut: every reveal in a bar or less
  film.speed = (f) => { let v = 1; for (const [at, s] of SPEED) if (f >= at) v = s; return v; };

  // ---- the wide take's camera: one move from the title to the red cut ----
  // Camera keys keep the beats of the 30 s cut (v6); each shot's keys are stretched to its new length.
  const OLD = [[6, E.open - 3 * BEAT], [8, E.open], [12, E.phoneIn], [16, E.fly], [17.2, E.fly + (LONG ? 0.2 : 0.3) * (E.slope - E.fly)], [18.3, E.fly + (LONG ? 0.43 : 0.6) * (E.slope - E.fly)], [19, E.slope], [22, E.aval], [25, E.topo], [27.5, E.ridge], [30, E.trace], [33, E.go]];
  const ob = (n) => { let i = 0; while (i < OLD.length - 2 && n > OLD[i + 1][0]) i++; const [a0, f0] = OLD[i], [a1, f1] = OLD[i + 1]; return f0 + (n - a0) / (a1 - a0) * (f1 - f0); };
  const mid = (a, c, u, up = 0) => new V(lerp(a.x, c.x, u), lerp(a.y, c.y, u) + up, lerp(a.z, c.z, u));
  const C = (f, c, az, pitch, dist, fov) => ({ f, p: polar(c, az, pitch, dist), t: c.clone(), fov });
  const at = (f, p, t, fov) => ({ f, p, t, fov });
  const off = (c, x, y, z) => c.clone().add(new V(x, y, z));
  const M1 = off(M, 150, 120, -80), zh = mid(Z, H, 0.5, -60);
  film.keys = [ // from the north and north-east: the faces the page's sun lights
    C(ob(6), M1, 186, 3, 8200, 36),
    C(ob(8), M1, 178, 4.5, 6900, 36),
    C(ob(12), M1, 165, 7, 4300, 38),
    C(ob(16), M1, 158, 9, 4000, 40),
    at(ob(17.2), off(M, 4300, 150, -2500), mid(M, ZM, 0.62, 0), 44),   // over Schwarzsee, turning down the valley
    C(ob(18.3), off(ZM, 0, 60, 0), 326, 38, 3000, 42),          // the village from the south: the page's photo ends just north of it
    C(ob(19.4), off(ZM, -200, 200, 300), 340, 38, 3300, 42),
    C(ob(21.4), off(ZM, -300, 250, 500), 350, 40, 3900, 42),     // the scan climbs the valley sides: stay with the village
    C(ob(22.5), mid(H, M, 0.5, -20), 140, 24, 4300, 40),            // back to the mountain for the bulletin
    C(ob(24.2), mid(H, M, 0.5, -20), 130, 26, 4700, 40),         // stays with the mountain, then goes
    C(ob(25), mid(Z, ZM, 0.3, 0), 6, 52, 5200, 40),          // the topo map from the south, north up: its names read the right way
    C(ob(26.8), mid(Z, ZM, 0.3, 0), 2, 54, 4700, 40),
    C(ob(27.5), mid(H, M, 0.5, 0), 140, 24, 2700, 42),
    C(ob(29.6), mid(H, M, 0.55, 40), 128, 22, 2500, 42),
    C(ob(30), zh, 122, 36, 4300, 42),
    C(ob(33), mid(Z, H, 0.55, -40), 100, 24, 2900, 44),
  ];
  const rolls = [[ob(16), 0], [ob(17.0), -0.07], [ob(18.0), 0.05], [ob(19.0), 0], [ob(30), 0], [ob(31), -0.03], [ob(32.5), 0]].map(([f, r]) => ({ f, p: new V(r, 0, 0), t: new V(), fov: 0 }));
  const take = track(film.keys), roll = track(rolls);
  // The subject sits left of centre while the phone stands on the right.
  const side = (f) => 0.115 * sm((f - (E.phoneIn - 24)) / 70);

  // Walking a traced line: arc-length points, smoothed the way the page smooths its line.
  film.line = null;
  const along = (m) => { const L = film.line; let i = 0; while (i < L.cum.length - 2 && L.cum[i + 1] < m) i++; const u = clamp((m - L.cum[i]) / Math.max(1e-6, L.cum[i + 1] - L.cum[i]), 0, 1); const x = lerp(L.pts[i].x, L.pts[i + 1].x, u), z = lerp(L.pts[i].z, L.pts[i + 1].z, u); return { x, z, y: geo.fine?.(x, z) ?? geo.heightAt(x, z) }; };
  film.setLine = (o = 0) => {
    const pts = S._core.traced?.opts?.[o]?.points; if (!pts) return; const s = [];
    for (let i = 0; i < pts.length; i++) { let x = 0, z = 0, n = 0; for (let k = -2; k <= 2; k++) { const q = pts[clamp(i + k, 0, pts.length - 1)]; x += q.x; z += q.z; n++; } s.push({ x: x / n, z: z / n }); }
    const cum = [0]; for (let i = 1; i < s.length; i++) cum.push(cum[i - 1] + Math.hypot(s[i].x - s[i - 1].x, s[i].z - s[i - 1].z));
    film.line = { pts: s, cum, len: cum[cum.length - 1] };
  };
  const WALKV = 0.12; // metres per frame while standing
  const eyeAt = (f) => { const m = film.line.len * 0.42 + (f - E.ground) * WALKV; const a = along(Math.max(0, m)); let y = 0; for (let k = -4; k <= 4; k++) y += along(Math.max(0, m + k * 3)).y; a.y = Math.max(a.y, y / 9) + 4.2 + 5 * Math.exp(-Math.max(0, f - E.ground) / 22); return { m, a }; };
  film.camera = (f) => {
    want.roll = roll(f).p.x; want.ox = side(f); want.oy = -0.085 * (1 - sm((f - (E.phoneIn - 24)) / 100)); want.near = 20; want.focus = undefined;
    const D0 = E.go + 6, D1 = E.ground + 4, U0 = E.hazard - 12, U1 = E.hazard + (LONG ? 80 : 46);
    if (f <= D0 || !film.line) { const c = take(f); want.p.copy(c.p); want.t.copy(c.t); want.fov = c.fov; want.p.y = Math.max(want.p.y, geo.heightAt(want.p.x, want.p.z) + 500); return; } // never inside a slope: the page draws its ground from above only
    const start = take(D0), { m, a } = eyeAt(clamp(f, D1, U0));
    const look = along(m + 34), dl = Math.hypot(look.x - a.x, look.z - a.z), dm = Math.hypot(M.x - a.x, M.z - a.z);
    const hx = lerp((look.x - a.x) / dl, (M.x - a.x) / dm, 0.45), hz = lerp((look.z - a.z) / dl, (M.z - a.z) / dm, 0.45);
    const aim = new V(a.x + hx * 120, a.y + 24, a.z + hz * 120);
    if (f < U0) { // down onto the line
      const u = clamp((f - D0) / (D1 - D0), 0, 1), e = io(u), q = Math.pow(e, 0.9);
      want.p.set(lerp(start.p.x, a.x, q), lerp(start.p.y, a.y, 1 - Math.pow(1 - e, 1.5)), lerp(start.p.z, a.z, q));
      const g = geo.heightAt(want.p.x, want.p.z) + lerp(50, 1.9, Math.pow(e, 6)); if (u < 1) want.p.y = Math.max(want.p.y, g);
      want.t.lerpVectors(start.t, aim, sm(u)); want.fov = lerp(start.fov, 60, e); want.near = u > 0.9 ? 0.6 : lerp(20, 3, u);
      want.focus = u > 0.5 ? new V(a.x, a.y, a.z) : undefined;
      if (u >= 1) { const s = f - D1; want.p.y = a.y + Math.sin(s * 0.16) * 0.035; want.roll = Math.sin(s * 0.08) * 0.0025; }
      return;
    }
    // back up, to see the marked hazard and the lines around it
    const hz0 = S._core.hazards?.[0], hc = hz0 ? new V(hz0.x, geo.heightAt(hz0.x, hz0.z), hz0.z) : new V(aim.x, a.y, aim.z);
    const dr = Math.max(0, f - U0), et = mid(hc, H, 0.08, 0), end = { p: polar(et, 118 - dr * 0.035, 40, 1900 - dr * 1.4), t: et }; // never quite still
    const u = clamp((f - U0) / (U1 - U0), 0, 1), e = 1 - Math.pow(1 - u, 2.6);
    want.p.set(lerp(a.x, end.p.x, e), lerp(a.y, end.p.y, 1 - Math.pow(1 - e, 3)), lerp(a.z, end.p.z, e)); want.p.y = Math.max(want.p.y, geo.heightAt(want.p.x, want.p.z) + lerp(4, 60, clamp(u * 4, 0, 1)));
    want.ox = lerp(side(f), 0.2, e); want.oy = 0.1 * e; want.t.lerpVectors(aim, end.t, sm(u * 1.6)); want.fov = lerp(60, 44, e); // the marked hazard sits clear of the captions want.near = lerp(0.6, 20, clamp(u * 3, 0, 1)); want.focus = u < 0.3 ? new V(a.x, a.y, a.z) : undefined;
  };
  film.done = new Set();
  film.frame = async (f) => {
    for (const c of film.calls) if (f >= c.f && !film.done.has(c)) { film.done.add(c); c.run(); }
    if (WIDE) {
      const ground = f >= E.ground && f < E.hazard - 12;
      if (ground && !d.looking) { d.looking = true; d.lookLive = true; d.fp = false; d.look = { eye: want.p, heading: 0, pitch: 0, roll: 0, to: { heading: 0, pitch: 0, roll: 0 } }; document.body.dataset.view = 'look'; }
      if (!ground && d.looking) { d.looking = d.lookLive = false; document.body.dataset.view = 'map'; }
      film.camera(f);
    } else film.voice?.(f);
    await film.tick((1000 / 60) * film.speed(f));
    for (let i = 0; i < 6; i++) await new Promise((r) => queueMicrotask(r));
  };
  // The phone take: the listening screen, driven the way the app's voice drives it.
  const W = ['Fly', 'to', 'Zermatt'];
  film.voice = (f) => {
    const n = E.words.filter((x) => f >= x).length;
    if (f === E.press) S.voice({ state: 'listening', transcript: '', level: 0.4 });
    if (f > E.press && f < E.release) { const last = E.words[n - 1] ?? -99; S.voice({ state: 'listening', transcript: W.slice(0, n).join(' '), level: 0.35 + 0.6 * Math.exp(-(f - last) / 14) * (n ? 1 : 0.3) }); }
    if (f === E.release) S.voice({ state: 'thinking', transcript: W.join(' ') });
  };
})();
