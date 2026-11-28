// The listening screen of the real page (the same one the app's voice drives), frame by frame on the film's clock.
import fs from 'node:fs'; import path from 'node:path'; import { open, FILM } from './rig.mjs'; import * as TL from '../timeline.mjs';
const dsf = +(process.argv[2] ?? 4), out = path.join(FILM, 'footage/phone'); fs.mkdirSync(out, { recursive: true });
const r = await open({ page: path.join(FILM, 'footage/page'), query: 'shot&inset=62,34', w: 402, h: 874, dsf });
await r.page.evaluate(() => window.__clk.freeze());
const E = TL.EV, W = ['Fly', 'to', 'the', 'Hörnli', 'hut'];
for (let i = 0; i < 60; i++) await r.page.evaluate(async () => { window.summit._invalidate(); await window.__clk.step(16); await window.__clk.sleep(30); });
console.log(await r.page.evaluate(() => JSON.stringify({ talk: document.getElementById('talk').getBoundingClientRect(), chip: document.body.innerText.slice(0, 300) })));
const from = TL.beat(14.5), to = TL.beat(20);
for (let f = from; f < to; f++) {
  await r.page.evaluate(async ({ f, E, W }) => {
    const n = E.words.filter((x) => f >= x).length, v = window.summit.voice;
    if (f === E.press) { v({ state: 'listening', transcript: '', level: 0.4 }); }
    if (f > E.press && f < E.release) { const last = E.words[n - 1] ?? -99; v({ state: 'listening', transcript: W.slice(0, n).join(' '), level: 0.35 + 0.6 * Math.exp(-(f - last) / 16) * (n ? 1 : 0.3) }); }
    if (f === E.release) v({ state: 'thinking', transcript: W.join(' ') });
    await window.__clk.step(1000 / 60);
  }, { f, E, W });
  await r.shoot(path.join(out, String(f).padStart(5, '0') + '.jpg'), 92);
}
await r.close();
