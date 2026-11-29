// Scouting: draws single frames for a list of camera set-ups. node capture/probe.mjs '<js using film>' out.jpg [dsf]
import fs from 'node:fs';
import path from 'node:path';
import { open, FILM } from './rig.mjs';
import * as TL from '../timeline.mjs';
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const r = await open({ page: path.join(FILM, 'footage/page'), dsf: +(process.argv[3] ?? 1) });
await r.page.evaluate((t) => { window.__TL = t; }, { ...TL, beat: undefined, at: undefined, to: undefined, len: undefined });
await r.page.evaluate(() => { window.__wide = true; window.__clk.freeze(); });
await r.page.addScriptTag({ path: path.join(FILM, 'capture/page.js') });
for (const j of jobs) {
  const t0 = Date.now();
  const v = await r.page.evaluate(`(async () => { const film = window.film; ${j.js}; })()`);
  if (j.out) await r.shoot(path.join(FILM, j.out), 88);
  console.log(j.out ?? '', v === undefined ? '' : JSON.stringify(v), Date.now() - t0, 'ms');
}
await r.close();
