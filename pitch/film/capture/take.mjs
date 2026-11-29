// Draws one take, frame by frame. node capture/take.mjs <wide|phone> <dsf> <outdir> <from> <to> [every]
//  wide : the map alone at 16:9, the film places the camera (index.html?chrome=0).
//  phone: the page as the app shows it, 402 x 874 pt, its own interface and its own camera. One line of the listening
//         screen is hidden ("on device · EN DE FR IT"): speech in is English only.
import fs from 'node:fs';
import path from 'node:path';
import { open, FILM } from './rig.mjs';
import * as TL from '../timeline.mjs';
const [kind, dsf, dir, from, to, every = 1] = process.argv.slice(2).map((v, i) => (i === 0 || i === 2 ? v : +v));
const wide = kind === 'wide';
const out = path.join(FILM, 'footage', dir); fs.mkdirSync(out, { recursive: true });
const r = await open(wide
  ? { page: path.join(FILM, 'footage/page'), dsf, css: '#scan,#search{display:none !important}' }
  : { page: path.join(FILM, 'footage/page'), dsf, query: 'shot&inset=62,34', w: 402, h: 874, still: false, css: '#listen .foot .num{visibility:hidden}' });
await r.page.evaluate(({ t, wide }) => { window.__TL = t; window.__wide = wide; }, { t: { BEAT: TL.BEAT, EV: TL.EV, CUT: TL.CUT, FRAMES: TL.FRAMES }, wide });
await r.page.evaluate(() => window.__clk.freeze());
for (const f of ['page.js', 'shots.js']) await r.page.addScriptTag({ path: path.join(FILM, 'capture', f) });
// Everything the take will need is loaded before the first frame: close-up tiles, houses, both overlays.
await r.page.evaluate(async ({ from, wide }) => {
  if (wide) film.camera(from);
  for (let i = 0; i < 90; i++) { await film.tick(0.01, 0); await film.clk.sleep(50); }
  for (const l of ['slope', 'avalanche', 'routes', 'topo']) await film.S._layers.ensure?.(l);
  for (let i = 0; i < 200 && film.S._buildings?.mesh?.material?.uniforms?.uHasRoofs?.value !== 1; i++) { await film.tick(0.01, 0); await film.clk.sleep(50); }
}, { from, wide });
// A take that starts late (the end card) starts from the page's opening state: earlier calls are not replayed.
await r.page.evaluate((from) => { for (const c of film.calls) if (c.f < from) film.done.add(c); }, from);
const t0 = Date.now(); const meta = {};
for (let f = from; f < to; f++) {
  const m = await r.page.evaluate(async (f) => {
    await film.frame(f);
    let n = 0; while (film.S._detail.loading > 0 && n++ < 150) { await film.clk.sleep(10); await film.tick(0.001, 0); }
    const p = (v) => { const q = v.clone().project(film.S._camera); return [+(q.x * 0.5 + 0.5).toFixed(5), +(0.5 - q.y * 0.5).toFixed(5)]; };
    return { M: p(film.M), H: p(film.H), Z: p(film.Z), n: film.S._detail.stats?.tiles, v: document.body.dataset.voice, mode: document.body.dataset.mode };
  }, f);
  if (wide) meta[f] = { M: m.M, H: m.H, Z: m.Z };
  if ((f - from) % every === 0) await r.shoot(path.join(out, String(f).padStart(5, '0') + '.jpg'), 93);
  if (f % 60 === 0) console.log(f, ((Date.now() - t0) / 1000).toFixed(0) + 's', m.n ?? '', m.v ?? '', m.mode ?? '');
}
if (wide) fs.writeFileSync(path.join(out, `meta-${from}.json`), JSON.stringify(meta));
await r.close();
