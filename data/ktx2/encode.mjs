// Photo tiles (data/raw/detail_png/*.png, from build_detail.py) -> terrain/public/data/detail/photo/*.ktx2.
// Basis ETC1S with mipmaps and sRGB: ~1 MB per 2048 px tile on disk; the phone transcodes it to ASTC 4x4,
// so it stays compressed on the GPU (about 5.6 MB per 2048 tile with mips instead of 22 MB as RGBA).
// Run: npm ci && node encode.mjs [jobs]      or, for one image:  node encode.mjs --one in.png out.ktx2
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import os from 'node:os';

const here = path.dirname(fileURLToPath(import.meta.url));
const SRC = path.resolve(here, '../raw/detail_png');
const DETAIL = path.resolve(here, '../../terrain/public/data/detail');
// data/raw/detail_png/X.png -> detail/photo/X.ktx2, data/raw/detail_png/hi/X.png -> detail/photo_hi/X.ktx2
// data/raw/detail_png/xhi/X.png -> detail/photo_xhi/X.ktx2 (the 10 cm pieces, data/fetch_photo10.py)
// data/raw/detail_png/horizon/horizon.png -> terrain/public/data/horizon/horizon.ktx2
const outPath = (rel) => rel.startsWith('horizon/')
  ? path.resolve(DETAIL, '../horizon', path.basename(rel, '.png') + '.ktx2')
  : path.join(DETAIL, rel.startsWith('xhi/') ? 'photo_xhi' : rel.startsWith('hi/') ? 'photo_hi' : 'photo', path.basename(rel, '.png') + '.ktx2');

async function encodeOne(name, src = path.join(SRC, name), dest = outPath(name)) {
  const { encodeToKTX2 } = await import('ktx2-encoder');
  const sharp = (await import('sharp')).default;
  const { data, info } = await sharp(src).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const ktx = await encodeToKTX2(new Uint8Array([0]), {
    isUASTC: false, qualityLevel: 200, compressionLevel: 2, generateMipmap: true,
    isSetKTX2SRGBTransferFunc: true, isPerceptual: true,
    imageDecoder: async () => ({ data: new Uint8Array(data), width: info.width, height: info.height }),
  });
  fs.writeFileSync(dest, ktx);
  return `${name} ${info.width}px ${(ktx.length / 1024) | 0} KB`;
}

if (isMainThread && process.argv[2] === '--one') {
  // One image: node encode.mjs --one in.png out.ktx2 (the roof atlas from data/build_houses.py)
  console.log(await encodeOne(path.basename(process.argv[3]), process.argv[3], process.argv[4]));
} else if (isMainThread) {
  for (const d of ['photo', 'photo_hi', 'photo_xhi']) fs.mkdirSync(path.join(DETAIL, d), { recursive: true });
  const list = (d) => (fs.existsSync(path.join(SRC, d)) ? fs.readdirSync(path.join(SRC, d)) : []).filter((f) => f.endsWith('.png')).map((f) => path.join(d, f));
  const todo = [...list(''), ...list('hi'), ...list('xhi'), ...list('horizon')]
    .filter((f) => !fs.existsSync(outPath(f)))
    .sort((a, b) => fs.statSync(path.join(SRC, b)).size - fs.statSync(path.join(SRC, a)).size); // big first
  const jobs = Math.min(+process.argv[2] || os.cpus().length, todo.length);
  console.log(`${todo.length} tiles, ${jobs} workers`);
  for (let i = 0; i < jobs; i++) {
    const w = new Worker(fileURLToPath(import.meta.url), { workerData: null, stdout: true });
    const next = () => (todo.length ? w.postMessage(todo.shift()) : w.terminate());
    w.on('message', (m) => { console.log(m); next(); });
    w.on('error', (e) => { console.error(e); process.exitCode = 1; });
    next();
  }
} else {
  parentPort.on('message', async (name) => parentPort.postMessage(await encodeOne(name)));
}
