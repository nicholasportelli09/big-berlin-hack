// Scouting only: what the view from the traced line looks like, every so many metres. node capture/ground.mjs m1,m2,... [opt]
import path from 'node:path'; import { open, FILM } from './rig.mjs'; import * as TL from '../timeline.mjs';
const r = await open({ page: path.join(FILM, 'footage/page'), dsf: 0.75 });
await r.page.evaluate((t) => { window.__TL = t; }, { BEAT: TL.BEAT, EV: TL.EV });
await r.page.evaluate(() => window.__clk.freeze());
for (const f of ['page.js', 'shots.js']) await r.page.addScriptTag({ path: path.join(FILM, 'capture', f) });
const info = await r.page.evaluate(async (opt) => { film.castShadows(); film.camera(1100); film.want.focus = film.H; for (let i = 0; i < 90; i++) { await film.tick(0.01); await film.clk.sleep(40); } let res; film.S.apply({ name: 'trace_route', arguments: { to: 'Hörnli hut' } }).then((x) => res = x); let n = 0; while (!res && n++ < 900) await film.tick(40); film.setLine(opt - 1); await film.S.apply({ name: 'select_route', arguments: { option: opt } }); await film.S.apply({ name: 'ui_action', arguments: { action: 'start_route' } }); for (let i = 0; i < 200; i++) await film.tick(30); return film.line.cum.at(-1); }, +(process.argv[3] ?? 1));
console.log('line', info);
for (const m of process.argv[2].split(',').map(Number)) {
  const d = await r.page.evaluate(async (m) => { const { S, d, want, V, M, geo, F } = film; d.looking = d.lookLive = true; d.look = { eye: want.p, heading: 0, pitch: 0, roll: 0, to: { heading: 0, pitch: 0, roll: 0 } }; F.uMood.value = 1; F.uDawn.value = 0.8;
    const a = film.along(m), b = film.along(m + 45); want.focus = new V(a.x, a.y, a.z); want.p.set(a.x, a.y + 2, a.z); want.t.set(b.x, Math.max(b.y, a.y) + 3, b.z); want.fov = 62; want.near = 0.5; for (let i = 0; i < 24; i++) { await film.tick(16); if (i % 4 === 0) await film.clk.sleep(30); }
    const h1 = Math.atan2(b.x - a.x, a.z - b.z) * 180 / Math.PI, h2 = Math.atan2(M.x - a.x, a.z - M.z) * 180 / Math.PI; return [m, h1 | 0, h2 | 0, (b.y - a.y) | 0]; }, m);
  console.log(JSON.stringify(d)); await r.shoot(path.join(FILM, `footage/g${String(m).padStart(5, '0')}.jpg`), 85);
}
await r.close();
