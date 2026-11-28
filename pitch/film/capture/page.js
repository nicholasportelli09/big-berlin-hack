// Runs inside the capture page. film.prep(shot, fps) sets a shot up with real tool calls; film.frame(f) places the
// camera for film frame f and draws it. Heights are metres, x = east, z = south (terrain/src/geo.js).
(() => {
  const S = window.summit, d = S._director, cam = S._camera, geo = S._geo, F = window.__film, clk = window.__clk, V = cam.position.constructor;
  const T = window.__TL;
  const P = (lat, lon, up = 0) => { const s = geo.latLonToScene(lat, lon); return new V(s.x, geo.heightAt(s.x, s.z) + up, s.z); };
  const M = P(45.97639, 7.65861), H = P(45.98214, 7.67695), Z = P(45.9908, 7.70683);
  F.uFilmC.value.set(M.x, M.z);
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
  d.update = () => {
    if (cam.fov !== want.fov || cam.near !== want.near) { cam.fov = want.fov; cam.near = want.near; }
    const { w, h } = d.size; cam.setViewOffset(w, h, (want.ox ?? 0) * w, (want.oy ?? 0) * h, w, h);
    cam.position.copy(want.p); cam.up.set(0, 1, 0); cam.lookAt(want.t); if (want.roll) cam.rotateZ(want.roll); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    return true;
  };
  d.detailFocus = () => want.focus ?? H; d.detailOn = () => want.detail ?? true;
  const look = (c) => { want.p.copy(c.p); want.t.copy(c.t); want.fov = c.fov; };
  const tick = async (ms) => { S._invalidate(); await clk.step(ms); };
  const settle = async (max = 240) => { for (let i = 0; i < max; i++) { await tick(0.001); await clk.sleep(25); if (S._detail.loading === 0 && i > 12 && ![...S._detail.tiles.values()].some((t) => t.state === 'loading' || t.state === 'loaded')) break; } };
  // Shadows of the film's low sun, cast by the real 10 m heights (r: 0 = shadow, 1 = lit, soft at the edge).
  const sun = F.uSunF.value, TH = S._mesh.material.uniforms.uRelief.value.constructor;
  const castShadows = () => {
    const W = Math.floor(geo.w / 1), Ht = geo.hgt, cell = geo.cell, h = geo.h, data = new Uint8Array(W * Ht * 4);
    const hl = Math.hypot(sun.x, sun.z), ux = sun.x / hl, uz = sun.z / hl, rise = sun.y / hl;
    for (let r = 0; r < Ht; r++) for (let c = 0; c < W; c++) {
      const y0 = h[r * geo.w + c] + 2; let vis = 1;
      for (let s = 2; s < 420; s = s * 1.055 + 0.6) {
        const cc = (c + ux * s) | 0, rr = (r + uz * s) | 0; if (cc < 0 || rr < 0 || cc >= geo.w || rr >= Ht) break;
        const gap = y0 + rise * s * cell - h[rr * geo.w + cc]; const v = 0.5 + gap / (s * cell * 0.05); if (v < vis) { vis = v; if (vis <= 0) break; }
      }
      const i = ((Ht - 1 - r) * W + c) * 4, b = Math.max(0, Math.min(1, vis)) * 255; data[i] = data[i + 1] = data[i + 2] = b; data[i + 3] = 255;
    }
    const t = new TH(data, W, Ht); t.magFilter = 1006; t.minFilter = 1006; t.needsUpdate = true; F.uShade.value = t;
  };
  // The title stands in the scene, behind the mountain: six cards the terrain itself hides.
  const makeTitle = async (word) => {
    const THREE_Mesh = S._sky.constructor, G = S._sky.geometry.constructor, Mat = S._sky.material.constructor;
    await document.fonts.load('600 400px Geist');
    const bases = []; let x = 0; const cv = document.createElement('canvas').getContext('2d'); cv.font = '600 700px Geist';
    for (const ch of word) { const w = cv.measureText(ch).width; bases.push({ ch, x, w }); x += w + (bases.length === 3 ? 215 : 130); }
    const total = x - 130; const group = []; const gap = (bases[2].x + bases[2].w + bases[3].x) / 2; // the peak stands in the middle of the word
    for (const g of bases) {
      const c = document.createElement('canvas'); c.width = 1024; c.height = 1024; const k = c.getContext('2d'); k.font = '600 700px Geist'; k.fillStyle = '#fff'; k.textBaseline = 'alphabetic'; k.fillText(g.ch, (1024 - g.w) / 2, 800);
      const t = new TH(new Uint8Array(k.getImageData(0, 0, 1024, 1024).data.buffer), 1024, 1024); t.flipY = true; t.magFilter = 1006; t.minFilter = 1008; t.generateMipmaps = true; t.needsUpdate = true; t.anisotropy = 8;
      const m = new Mat({ transparent: true, depthWrite: false, side: 2, uniforms: { t: { value: t }, o: { value: 0 }, c: { value: new V(1, 1, 1) } }, vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: 'uniform sampler2D t; uniform float o; uniform vec3 c; varying vec2 v; void main(){ float a = texture2D(t, v).a * o; if (a < 0.004) discard; gl_FragColor = vec4(c, a); }' });
      const geom = new S._mesh.geometry.constructor(); const BA = S._mesh.geometry.attributes.position.constructor;
      geom.setAttribute('position', new BA(new Float32Array([-512, -224, 0, 512, -224, 0, -512, 800, 0, 512, 800, 0]), 3)); geom.setAttribute('uv', new BA(new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), 2)); geom.setIndex([0, 1, 2, 2, 1, 3]);
      const mesh = new THREE_Mesh(geom, m); mesh.frustumCulled = false; mesh.renderOrder = 5; mesh.visible = false; mesh.userData = { cx: g.x + g.w / 2 - gap }; S._scene.add(mesh); group.push(mesh);
    }
    return { group, total };
  };
  window.film = { makeTitle, castShadows, M, H, Z, P, polar, track, want, look, tick, settle, sm, io, out, lerp, clamp, V, S, d, geo, F, T, clk, shots: {} };
})();
