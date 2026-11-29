// Goal checks for the trees and the 10 cm photos, in headless Chromium against the built page (terrain/dist served
// by `npx vite preview --port 4317` in terrain/). Prints one PASS / FAIL line a check and saves the demo views.
//   NODE_PATH=<a folder with playwright installed> node data/check_trees.mjs [out_dir] [--before]
// --before: the same views with ?trees=0 (and whatever photos the bundle has), for before / after pictures.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const args = process.argv.slice(2);
const before = args.includes('--before');
const only = args.find((a) => a.startsWith('--only='))?.slice(7); // e.g. --only=6: just the views whose name starts so
const out = path.resolve(args.find((a) => !a.startsWith('--')) || 'trees-check');
fs.mkdirSync(out, { recursive: true });
const URL = (process.env.CHECK_BASE || 'http://localhost:4317') + '/index.html?shot=1&inset=59,34' + (before ? '&trees=0' : '');

// The views the demo shows, by LV95 eye and target (m) or a stand-and-look with a heading.
const VIEWS = [
  { name: '1-schwarzsee-look-zermatt', look: { heading: 40, pitch: -10 } }, // the default position: Schwarzsee
  // Eye and target heights are metres above the ground there.
  { name: '2-furi-forest-map', eye: [2623000, 1093700, 260], at: [2622800, 1094500, 0] },
  { name: '3-zermatt-overview', eye: [2621200, 1092000, 900], at: [2623800, 1095600, 0] },
  { name: '4-schwarzsee-ground', eye: [2620700, 1093180, 70], at: [2620800, 1093300, 0] },
  { name: '5-hornli-hut-ground', eye: [2618380, 1092230, 60], at: [2618470, 1092320, 0] },
  { name: '6-forest-edge-look', look: { at: [2623860, 1094325], heading: 85, pitch: 4 } }, // standing in a meadow above Furi
  { name: '7-forest-edge-near', look: { at: [2623905, 1094328], heading: 80, pitch: 8 } }, // 45 m closer: single trees
];

const results = [];
const check = (name, ok, detail) => { results.push({ name, ok }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}  ${detail ?? ''}`); };

const browser = await chromium.launch({ args: ['--use-angle=metal', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const errors = [];
let page;
const open = async () => {
  // A fresh page for every view: no state carried over from the one before.
  await page?.close();
  page = await browser.newPage({ viewport: { width: 393, height: 852 }, deviceScaleFactor: 2 });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(URL);
  await page.waitForFunction(() => window.summit?._gl, null, { timeout: 60000 });
  if (!before) await page.waitForFunction(() => window.summit._trees.count > 0, null, { timeout: 60000 }).catch(() => {});
};

const settle = async () => {
  // Detail tiles and sharper quarters come one step a frame; wait until nothing is loading.
  await page.waitForFunction(() => { const d = window.summit._detail; return !d.ready || d.loading === 0; }, null, { timeout: 60000 });
  await page.waitForTimeout(2500);
  await page.waitForFunction(() => { const d = window.summit._detail; return !d.ready || d.loading === 0; }, null, { timeout: 60000 });
  await page.waitForTimeout(800);
};

for (const v of VIEWS.filter((x) => !only || x.name.startsWith(only))) {
  await open();
  await page.evaluate(async (v) => {
    const s = window.summit;
    const core = s._core;
    if (v.look) {
      if (v.look.at) {
        const p = core.geo.lv95ToScene(v.look.at[0], v.look.at[1]);
        const [lat, lon] = core.geo.sceneToLatLon(p.x, p.z);
        await s.setPosition({ lat, lon, heading: v.look.heading });
      }
      await s.ui.look(true);
      s.ui.orient({ heading: v.look.heading, pitch: v.look.pitch, roll: 0 });
    } else {
      const a = core.geo.lv95ToScene(v.eye[0], v.eye[1]);
      const b = core.geo.lv95ToScene(v.at[0], v.at[1]);
      core.director.controls.setLookAt(a.x, core.geo.heightAt(a.x, a.z) + v.eye[2], a.z, b.x, core.geo.heightAt(b.x, b.z) + v.at[2], b.z, false);
    }
    s._core.ui.invalidate();
  }, v);
  await settle();
  await page.screenshot({ path: path.join(out, `${v.name}${before ? '-before' : ''}.png`) });
  const info = await page.evaluate(() => {
    const s = window.summit;
    const t = s._trees || {};
    return { drawn: t.drawn, full: t.full, treeTris: t.frameTris, tris: s._gl.info.render.triangles, calls: s._gl.info.render.calls, hi: s._detail.stats.hi, tiles: s._detail.stats.tiles };
  });
  console.log(`      ${v.name}: ${JSON.stringify(info)}`);
  if (!before) check(`tree triangles within the phone budget (${v.name})`, (info.treeTris || 0) < 3.5e6, `${((info.treeTris || 0) / 1e6).toFixed(2)} M, whole frame ${(info.tris / 1e6).toFixed(2)} M`);
  if (!before && v.name.startsWith('2')) check('trees drawn in the forest view', info.drawn > 2000, `${info.drawn} trees`);
  if (!before && (v.name.startsWith('4') || v.name.startsWith('5'))) check(`10 cm photo loaded (${v.name})`, info.hi >= 1);
}

if (!before) {
  const m = await page.evaluate(() => {
    const s = window.summit;
    const t = s._trees;
    const geo = s._core.geo;
    // Every tree stands on the ground as drawn (sunk 0.4 m): sample 2000 and compare.
    let worst = 0;
    let n = 0;
    for (const c of t.chunks) {
      for (const p of c.parts) {
        for (let k = 0; k < p.n; k += Math.max(1, Math.floor(p.n / 30))) {
          const x = p.at[k * 3];
          const z = p.at[k * 3 + 2];
          const g = (c.seated === 'fine' ? geo.fine(x, z) : null) ?? geo.meshAt(x, z);
          worst = Math.max(worst, Math.abs(p.at[k * 3 + 1] + 0.4 - g));
          n++;
        }
      }
    }
    const mem = s._gl.info.memory;
    const bytes = t.count * 40;
    return { kinds: t.kinds, count: t.count, chunks: t.chunks.length, worst, n, mem, treeMB: bytes / 2 ** 20, heapMB: (performance.memory?.usedJSHeapSize || 0) / 2 ** 20 };
  });
  check('trees loaded', m.count > 10000, `${m.count} trees in ${m.chunks} tiles, spruce/pine/larch ${m.kinds.join('/')}`);
  check('trees stand on the drawn ground', m.worst < 0.05, `worst ${m.worst.toFixed(3)} m over ${m.n} samples`);
  check('tree buffers small', m.treeMB < 40, `${m.treeMB.toFixed(1)} MB`);
  check('page memory within the phone budget', m.heapMB < 900, `JS heap ${m.heapMB.toFixed(0)} MB, GPU ${JSON.stringify(m.mem)}`);
}
check('no page errors', errors.length === 0, errors.slice(0, 5).join(' | '));
await page.close();
await browser.close();
fs.writeFileSync(path.join(out, before ? 'before.json' : 'results.json'), JSON.stringify(results, null, 1));
process.exit(results.every((r) => r.ok) ? 0 : 1);
