// Draws the map, frame by frame. node capture/take.mjs <dsf> <outdir> <from> <to> [every]
import fs from 'node:fs';
import path from 'node:path';
import { open, FILM } from './rig.mjs';
import * as TL from '../timeline.mjs';
const [dsf, dir, from, to, every = 1] = process.argv.slice(2).map((v, i) => (i === 1 ? v : +v));
const out = path.join(FILM, 'footage', dir); fs.mkdirSync(out, { recursive: true });
const r = await open({ page: path.join(FILM, 'footage/page'), dsf, css: '#search{zoom:1.15;left:auto !important;right:30px !important;top:30px !important}' });
await r.page.evaluate((t) => { window.__TL = t; }, { BEAT: TL.BEAT, EV: TL.EV });
await r.page.evaluate(() => window.__clk.freeze());
for (const f of ['page.js', 'shots.js']) await r.page.addScriptTag({ path: path.join(FILM, 'capture', f) });
await r.page.evaluate(async (from) => { film.castShadows(); film.title = await film.makeTitle('SUMMIT'); film.camera(from); film.uniforms(from); for (let i = 0; i < 90; i++) { await film.tick(0.01); await film.clk.sleep(50); } for (const l of ['slope', 'avalanche']) await film.S._layers.ensure(l); }, from);
// A take that starts late first replays the film's calls, so every layer and line is where it was.
const t0 = Date.now(); const meta = {};
const pre = from >= TL.EV.pull ? from : Math.max(0, Math.min(from, 200));
for (let f = pre; f < to; f++) {
  const m = await r.page.evaluate(async (f) => { await film.frame(f); let n = 0; while (film.needWait?.() && n++ < 200) await film.clk.sleep(10); const p = (v) => { const q = v.clone().project(film.S._camera); return [+(q.x * 0.5 + 0.5).toFixed(5), +(0.5 - q.y * 0.5).toFixed(5)]; }; return { M: p(film.M), H: p(film.H), Z: p(film.Z), r: film.traceResult?.show, n: film.S._detail.stats.tiles }; }, f);
  meta[f] = { M: m.M, H: m.H, Z: m.Z };
  if (f >= from && (f - from) % every === 0) await r.shoot(path.join(out, String(f).padStart(5, '0') + '.jpg'), 93);
  if (f % 60 === 0) console.log(f, ((Date.now() - t0) / 1000).toFixed(0) + 's', m.r ?? '', m.n);
}
fs.writeFileSync(path.join(out, `meta-${from}.json`), JSON.stringify(meta));
await r.close();
