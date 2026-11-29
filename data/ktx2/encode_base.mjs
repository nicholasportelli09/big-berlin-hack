// The map's big pictures for the iPhone's low-memory profile (terrain/src/lowmem.js), as KTX2 next to the originals:
//   texture.jpg -> texture.ktx2 (the aerial photo), topo.jpg -> topo.ktx2, trails.png -> trails.ktx2,
//   skitouring.png -> skitouring.ktx2 (with alpha). Basis UASTC (RDO, zstd), full mip chain, 4000 x 3112 (a multiple
//   of 4), rows stored south first (KTX2 textures are not flipped on upload, the JPEG/PNG are). On the iPhone they
//   stay compressed as ASTC 4x4: about 17 MB each with mips instead of 66 MB as RGBA, and no decoded copy in the web
//   process. The originals stay: desktop browsers and ?mem=full use them, and they are the fallback.
//   Also texture_px.jpg: 1024 px wide, the colours the grass and stones are planted from (src/scatter.js).
// Run: npm ci && node encode_base.mjs [texture topo trails skitouring] [--etc1s]   (default: all four, ~3 min each)
// ETC1S would be half that on the GPU (ETC2) and much smaller files, but the terrain shader's sharpening shows its
// colour speckles on steep faces (the Matterhorn's north face from the home view).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { encodeToKTX2 } from 'ktx2-encoder';

const here = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.resolve(here, '../../terrain/public/data');
const SOURCES = { texture: 'texture.jpg', topo: 'topo.jpg', trails: 'trails.png', skitouring: 'skitouring.png' };
const args = process.argv.slice(2);
const etc1s = args.includes('--etc1s');
const names = args.filter((a) => SOURCES[a]);

async function encode(name) {
  const src = path.join(DATA, SOURCES[name]);
  const { data, info } = await sharp(src).resize(4000, 3112, { fit: 'fill' }).flip().ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const t0 = Date.now();
  const mode = etc1s
    ? { isUASTC: false, qualityLevel: 255, compressionLevel: 2 }
    : { isUASTC: true, uastcLDRQualityLevel: 2, enableRDO: true, rdoQualityLevel: 1.5, needSupercompression: true };
  const ktx = await encodeToKTX2(new Uint8Array([0]), {
    ...mode, generateMipmap: true, isSetKTX2SRGBTransferFunc: true, isPerceptual: true,
    imageDecoder: async () => ({ data: new Uint8Array(data), width: info.width, height: info.height }),
  });
  fs.writeFileSync(path.join(DATA, `${name}.ktx2`), ktx);
  console.log(`${name}.ktx2 ${info.width}x${info.height} ${etc1s ? 'etc1s' : 'uastc'}: ${(ktx.length / 1048576).toFixed(2)} MB in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}

for (const name of names.length ? names : Object.keys(SOURCES)) await encode(name);
if (!names.length || names.includes('texture')) {
  await sharp(path.join(DATA, 'texture.jpg')).resize(1024).jpeg({ quality: 85 }).toFile(path.join(DATA, 'texture_px.jpg'));
  console.log('texture_px.jpg 1024 px');
}
