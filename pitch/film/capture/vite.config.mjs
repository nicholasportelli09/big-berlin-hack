// Builds the real map page (terrain/, unchanged on disk) for frame-by-frame capture. The page draws exactly as it
// does in the product: no film light, no film shader. The only differences, applied while building (CAPTURE.md):
//  1. the page's own objects (camera director, layers ...) are put on window.summit so the film can place the camera;
//  2. it draws at full resolution while moving (the phone saves pixels there) and on every step of the film's clock.
// Close-up photo tiles load by the page's own rule (3 x 3 around what the camera looks at, within 3 km).
import base from '../../../terrain/vite.config.js';
import { fileURLToPath } from 'node:url';
const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const must = (code, from, to) => { if (!code.includes(from)) throw new Error('capture patch no longer fits: ' + from.slice(0, 60)); return code.split(from).join(to); };

const film = () => ({
  name: 'film-capture', enforce: 'pre',
  transform(code, id) {
    if (id.endsWith('/src/main.js')) {
      code = must(code, '_core: summit,', '_core: summit, _director: director, _camera: camera, _layers: layers, _mesh: mesh, _sky: sky, _markers: markers, _scene: scene, _geo: geo, _invalidate: () => { dirty = true; wake(); },');
      code = must(code, 'Math.min(window.devicePixelRatio, 1.5)', 'PR_STILL');
      code = must(code, 'Math.min(window.devicePixelRatio, 2)', 'PR_STILL');
      code = must(code, "if (!director.touching && !director.lookLive && now - lastDraw < 30) return;", '');
      return code;
    }
    return null;
  },
});

export default { ...base, root: here('../../../terrain'), plugins: [film(), ...base.plugins], build: { ...base.build, outDir: here('../footage/page'), emptyOutDir: true, copyPublicDir: false } };
