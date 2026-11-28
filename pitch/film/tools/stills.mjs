// Renders single frames to out/stills. node tools/stills.mjs 10,200,... [scale]
import { bundle } from '@remotion/bundler'; import { renderStill, selectComposition, openBrowser } from '@remotion/renderer'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('..', import.meta.url)); const scale = +(process.argv[3] ?? 1);
const serveUrl = await bundle({ entryPoint: path.join(root, 'src/index.ts'), publicDir: path.join(root, 'public') });
const br = await openBrowser('chrome', { chromiumOptions: { gl: 'angle' } });
const composition = await selectComposition({ serveUrl, id: 'Summit', puppeteerInstance: br });
for (const f of process.argv[2].split(',').map(Number)) { await renderStill({ serveUrl, composition, frame: f, output: path.join(root, 'out/stills', String(f).padStart(5, '0') + '.jpg'), imageFormat: 'jpeg', jpegQuality: 90, scale, puppeteerInstance: br, chromiumOptions: { gl: 'angle' } }); }
await br.close({ silent: true }); process.exit(0);
