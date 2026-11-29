// Opens the capture build in headless Chromium (real GPU) under a clock the film owns: performance.now, Date, timers
// and requestAnimationFrame only move when a frame asks them to, so a slow frame is never a dropped one.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const here = path.dirname(fileURLToPath(import.meta.url));
const FILM = path.dirname(here);
const require = createRequire(path.join(FILM, '../../../frontend-dev/site/package.json'));
const { chromium } = require('playwright');
const DIST = path.join(FILM, '../../terrain/dist');
const PUBLIC = path.join(FILM, '../../terrain/public');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.geojson': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.wasm': 'application/wasm', '.bin': 'application/octet-stream', '.ktx2': 'image/ktx2' };

export function serve(page) {
  const roots = page ? [page, PUBLIC, DIST] : [PUBLIC, DIST]; // public/ first: dist/ may be an older build
  return new Promise((ok) => {
    const s = http.createServer((q, r) => {
      const p = decodeURIComponent(new URL(q.url, 'http://x').pathname);
      const f = roots.map((d) => path.join(d, p === '/' ? 'index.html' : p)).find((x) => fs.existsSync(x) && fs.statSync(x).isFile());
      if (!f) { r.writeHead(404); return r.end(); }
      r.writeHead(200, { 'content-type': MIME[path.extname(f)] ?? 'application/octet-stream' });
      fs.createReadStream(f).pipe(r);
    }).listen(0, '127.0.0.1', () => ok({ port: s.address().port, close: () => s.close() }));
  });
}

const CLOCK = `(() => {
  const real = { now: performance.now.bind(performance), raf: requestAnimationFrame.bind(window), st: setTimeout.bind(window), ct: clearTimeout.bind(window), date: Date };
  let t = 0, frozen = false, id = 1; let rafs = new Map(); const timers = new Map();
  const base = Date.now(); const now = () => (frozen ? t : real.now());
  performance.now = now;
  const D = new Proxy(real.date, { construct: (o, a) => (a.length ? new o(...a) : new o(base + now())), get: (o, k) => (k === 'now' ? () => Math.round(base + now()) : o[k]), apply: (o) => new o(base + now()).toString() });
  window.Date = D;
  window.requestAnimationFrame = (f) => { const k = id++; rafs.set(k, f); if (!frozen) real.raf(() => { if (rafs.delete(k)) f(now()); }); return k; };
  window.cancelAnimationFrame = (k) => rafs.delete(k);
  window.setTimeout = (f, ms = 0, ...a) => { const k = 1e9 + id++; timers.set(k, { at: now() + (+ms || 0), f, a, ms: +ms || 0 }); if (!frozen) real.st(() => fire(k), ms); return k; };
  window.clearTimeout = (k) => { timers.delete(k); };
  window.setInterval = (f, ms = 0, ...a) => { let k; const go = () => { f(...a); if (live.has(k0)) { k = setTimeout(go, ms); live.set(k0, k); } }; const k0 = 2e9 + id++; live.set(k0, setTimeout(go, ms)); return k0; };
  const live = new Map();
  window.clearInterval = (k) => { if (live.has(k)) { clearTimeout(live.get(k)); live.delete(k); } else clearTimeout(k); };
  function fire(k) { const x = timers.get(k); if (!x) return; timers.delete(k); x.f(...x.a); }
  window.__clk = {
    freeze() { t = real.now(); frozen = true; },
    get now() { return t; }, real: real.now, sleep: (ms) => new Promise((r) => real.st(r, ms)),
    async step(ms) {
      t += ms;
      for (const [k, x] of [...timers].sort((a, b) => a[1].at - b[1].at)) if (x.at <= t) fire(k);
      const q = [...rafs.values()]; rafs = new Map(); for (const f of q) f(t);
      await Promise.resolve();
    },
  };
})();`;

export async function open({ page: dir, query = 'chrome=0&shot', w = 1280, h = 720, dsf = 3, css = '', still = true } = {}) {
  const server = await serve(dir);
  const browser = await chromium.launch({ channel: 'chromium', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader=false', '--force-color-profile=srgb', '--hide-scrollbars'] });
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dsf, timezoneId: 'Europe/Zurich', locale: 'en-GB' });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('[page error]', e.message));
  const seen = new Set();
  page.on('console', (m) => { if (seen.has(m.text())) return; seen.add(m.text()); if (['error', 'warning'].includes(m.type()) && !/GPU stall|GL Driver/.test(m.text())) console.log('[console]', m.text().slice(0, 200)); });
  page.on('response', (r) => { if (r.status() >= 400) console.log('[http]', r.status(), r.url().replace(/^http:\/\/[^/]+/, '')); });
  await page.addInitScript(CLOCK);
  await page.goto(`http://127.0.0.1:${server.port}/index.html?${query}`);
  await page.waitForFunction(() => window.summit?.state, null, { timeout: 240000, polling: 500 });
  { const content = (still ? '*,*::before,*::after{transition:none !important;animation:none !important}' : '') + css; if (content) await page.addStyleTag({ content }); }
  const cdp = await ctx.newCDPSession(page);
  const real = await page.evaluate(() => window.devicePixelRatio);
  if (real !== dsf) throw new Error('device pixel ratio is ' + real);
  // Pictures at device pixels: the clip's scale multiplies CSS pixels, and the size is checked, never assumed.
  let checked = false;
  const shoot = async (file, quality = 93) => {
    const buf = await page.screenshot({ type: 'jpeg', quality, scale: 'device', animations: 'allow', caret: 'initial' });
    fs.writeFileSync(file, buf);
    if (!checked) { checked = true; let i = 2; while (buf[i + 1] < 0xc0 || buf[i + 1] > 0xc3) i += 2 + buf.readUInt16BE(i + 2); const W = buf.readUInt16BE(i + 7), want = Math.round(w * dsf); console.log('frame width', W); if (W !== want) throw new Error(`frame is ${W} px wide, wanted ${want}`); }
  };
  return { page, shoot, close: async () => { await browser.close(); server.close(); } };
}
export { FILM };
