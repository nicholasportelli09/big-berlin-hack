// Makes the lines of the opening animation (src/ui/intro.js and ios/Summit/UI/IntroView.swift): profiles across the
// Matterhorn as the map's own first camera sees them. Run it again whenever homePose in src/main.js changes:
//   npm run build && npx vite preview --port 4173 &      then      node docs/intro-lines.cjs
// It prints the summit and the lowest point and writes intro-lines.txt (one line per row, "X Y X Y ..."); paste the
// three into both files. Unit: ten-thousandths of the screen's half-height from the middle of the screen, Y up,
// before the page's view offset (screen px = w/2 + X/10000*h/2, h/2 - Y/10000*h/2 - inset/2).
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 393, height: 852 }, deviceScaleFactor: 1 });
  p.on('pageerror', (e) => console.log('ERR', e.message));
  await p.goto('http://localhost:4173/index.html?chrome=0');
  await p.waitForFunction(() => window.summit && window.summit._director, null, { timeout: 90000 });
  await p.waitForTimeout(1500);
  const out = await p.evaluate(({ LINES, PTS, HALF, FRONT, BACK }) => {
    const d = window.summit._director, cam = d.camera, geo = window.summit._core.geo;
    cam.updateMatrixWorld(); const e = cam.matrixWorldInverse.elements, tanH = Math.tan((cam.fov * Math.PI) / 360);
    const view = (x, y, z) => { const vx = e[0] * x + e[4] * y + e[8] * z + e[12], vy = e[1] * x + e[5] * y + e[9] * z + e[13], vz = e[2] * x + e[6] * y + e[10] * z + e[14]; return [vx / (-vz * tanH), vy / (-vz * tanH), -vz]; };
    // summit: highest grid point near the Matterhorn
    const s0 = geo.lv95ToScene(2617035, 1091675); let best = { h: 0 };
    for (let dx = -300; dx <= 300; dx += 10) for (let dz = -300; dz <= 300; dz += 10) { const h = geo.heightAt(s0.x + dx, s0.z + dz); if (h > best.h) best = { h, x: s0.x + dx, z: s0.z + dz }; }
    // horizontal forward and right of the camera
    const m = cam.matrixWorld.elements; let fx = -m[8], fz = -m[10]; const fl = Math.hypot(fx, fz); fx /= fl; fz /= fl; const rx = -fz, rz = fx;
    const lines = [];
    for (let i = 0; i < LINES; i++) {
      const v = BACK - ((BACK + FRONT) * i) / (LINES - 1); const row = [];
      for (let j = 0; j < PTS; j++) {
        const u = -HALF + (2 * HALF * j) / (PTS - 1); const x = best.x + fx * v + rx * u, z = best.z + fz * v + rz * u;
        const inside = geo.inside(x, z); const h = geo.heightAt(Math.max(-geo.sizeX / 2 + 1, Math.min(geo.sizeX / 2 - 1, x)), Math.max(-geo.sizeZ / 2 + 1, Math.min(geo.sizeZ / 2 - 1, z)));
        const q = view(x, h, z); row.push([Math.round(q[0] * 10000), Math.round(q[1] * 10000), inside ? 1 : 0]);
      }
      lines.push(row);
    }
    return { fov: cam.fov, tip: view(best.x, best.h, best.z), best, lines, inset: d.inset, insetTarget: d.insetTarget, size: d.size, pos: cam.position.toArray(), right: [m[0], m[1], m[2]] };
  }, { LINES: +process.argv[2] || 26, PTS: 72, HALF: +process.argv[3] || 2100, FRONT: +process.argv[4] || 2600, BACK: +process.argv[5] || 500 });
  const rows = out.lines.map((r) => r.map(([x, y]) => `${x} ${y}`).join(' '));
  const lowest = Math.min(...out.lines.flat().map((q) => q[1]));
  console.log(JSON.stringify({ fov: out.fov, tip: [Math.round(out.tip[0] * 10000), Math.round(out.tip[1] * 10000)], lowest }));
  fs.writeFileSync(process.argv[6] || 'intro-lines.txt', rows.join('\n') + '\n');
  await b.close();
})();
