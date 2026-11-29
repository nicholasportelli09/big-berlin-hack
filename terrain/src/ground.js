// Real ground for the last metres in front of the eye: four photographed materials (grass, scree, rock, snow from
// Poly Haven, CC0, in public/data/ground/) with their normal maps. The aerial photo decides which one belongs
// where and keeps the colour; these supply what it cannot, every blade and stone (the shader is in terrain.js).
// The four are stacked into two array textures, so they take two texture slots instead of eight.
import * as THREE from 'three';
import { P, freeAfterUpload } from './lowmem.js';

const BASE = 'data/ground/';

function pixels(url, size) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = c.height = size;
      const ctx = c.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(img, 0, 0, size, size);
      resolve(ctx.getImageData(0, 0, size, size).data);
    };
    img.onerror = () => reject(new Error('could not load ' + url));
    img.src = url;
  });
}

async function stack(urls, size, aniso) {
  const layers = await Promise.all(urls.map((u) => pixels(u, size)));
  const data = new Uint8Array(size * size * 4 * layers.length);
  layers.forEach((l, i) => data.set(l, i * size * size * 4));
  const t = new THREE.DataArrayTexture(data, size, size, layers.length);
  t.format = THREE.RGBAFormat;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = aniso;
  t.needsUpdate = true;
  return freeAfterUpload(t);
}

// Fills uMatD / uMatN / uMatMean / uMatOn in `uniforms` (the terrain's; detail tiles share them). Called the first
// time the view comes down to the ground. Without the folder the ground simply stays as the photo.
let asked = false;
export async function loadGround(renderer, uniforms, invalidate) {
  if (asked) return;
  asked = true;
  try {
    const meta = await (await fetch(BASE + 'ground.json')).json();
    const names = meta.materials.map((m) => m.name);
    const aniso = renderer.capabilities.getMaxAnisotropy(); // the ground is seen edge-on
    const [d, n] = await Promise.all([
      // Low-memory profile (src/lowmem.js): half size, 512 px and 256 px normals.
      stack(names.map((m) => `${BASE}${m}.jpg`), Math.round(meta.size * P.groundScale), aniso),
      stack(names.map((m) => `${BASE}${m}_n.jpg`), Math.round(meta.normal_size * P.groundScale), Math.min(aniso, 4)),
    ]);
    uniforms.uMatD.value = d;
    uniforms.uMatN.value = n;
    meta.materials.forEach((m, i) => uniforms.uMatMean.value[i].set(...m.mean));
    uniforms.uMatOn.value = 1;
    invalidate();
  } catch (e) {
    console.warn('[summit] no ground materials:', e.message);
  }
}

// One grey texel per layer until the real ones are in.
export function emptyStack() {
  const t = new THREE.DataArrayTexture(new Uint8Array(4 * 4).fill(128), 1, 1, 4);
  t.format = THREE.RGBAFormat;
  t.needsUpdate = true;
  return t;
}
