// Avalanche layer, two textures:
//  1. regions: SLF warning regions inside the map, filled with the official danger colour.
//  2. core:    the bulletin's "core zone" for our sector (aspects + elevation band) on slopes >= 30 deg,
//              i.e. where the bulletin says the danger applies. It is the bulletin drawn on the terrain,
//              not our own assessment.
import * as THREE from 'three';
import { wgs84ToLv95, aspectName } from './geo.js';

export const LEVELS = {
  __proto__: null, // only these names: a bulletin saying 'constructor' is an unknown level, not a lookup hit
  low: { n: 1, word: 'low', color: '#ccff66' },
  moderate: { n: 2, word: 'moderate', color: '#ffff00' },
  considerable: { n: 3, word: 'considerable', color: '#ff9900' },
  high: { n: 4, word: 'high', color: '#ff0000' },
  very_high: { n: 5, word: 'very high', color: '#9b0000' },
};

function canvasTex(canvas) {
  const t = new THREE.CanvasTexture(canvas);
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  return t;
}

export async function buildAvalancheTextures(geo, bulletin) {
  const W = 900;
  const H = Math.round((W * geo.sizeZ) / geo.sizeX);
  const toPx = (lon, lat) => {
    const [e, n] = wgs84ToLv95(lat, lon);
    return [((e - geo.e0) / geo.sizeX) * W, ((geo.n1 - n) / geo.sizeZ) * H];
  };

  // 1. Regions
  const rc = document.createElement('canvas');
  rc.width = W;
  rc.height = H;
  const ctx = rc.getContext('2d');
  try {
    const gj = await (await fetch('data/slf_bulletin.geojson')).json();
    const [lon0, lat0, lon1, lat1] = geo.meta.bbox_wgs84;
    for (const f of gj.features) {
      const polys = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
      for (const poly of polys) {
        const ring = poly[0];
        // Cheap bbox reject.
        let hit = false;
        for (const [lo, la] of ring) if (lo > lon0 - 0.05 && lo < lon1 + 0.05 && la > lat0 - 0.05 && la < lat1 + 0.05) { hit = true; break; }
        if (!hit) continue;
        ctx.beginPath();
        for (const r of poly) {
          r.forEach(([lo, la], i) => {
            const [x, y] = toPx(lo, la);
            i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
          });
          ctx.closePath();
        }
        ctx.fillStyle = f.properties.fill || '#888';
        ctx.fill('evenodd');
        ctx.strokeStyle = 'rgba(40,40,40,0.9)';
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    }
  } catch (e) {
    console.warn('[summit] avalanche regions', e);
  }

  // 2. Core zone from our sector's bulletin
  const cc = document.createElement('canvas');
  cc.width = W;
  cc.height = H;
  const cctx = cc.getContext('2d');
  const img = cctx.createImageData(W, H);
  const zones = coreZones(bulletin);
  let inZone = 0;
  if (zones.length) {
    for (let py = 0; py < H; py++) {
      for (let px = 0; px < W; px++) {
        const x = ((px + 0.5) / W - 0.5) * geo.sizeX;
        const z = ((py + 0.5) / H - 0.5) * geo.sizeZ;
        const elev = geo.heightAt(x, z);
        const { slope, aspect } = geo.slopeAspectAt(x, z, 20);
        if (slope < 30) continue;
        const asp = aspectName(aspect);
        const zone = zones.find((zn) => zn.aspects.includes(asp) && elev >= zn.lower && elev <= zn.upper);
        if (!zone) continue;
        const i = (py * W + px) * 4;
        const c = hex(zone.color);
        img.data[i] = c[0];
        img.data[i + 1] = c[1];
        img.data[i + 2] = c[2];
        img.data[i + 3] = 255;
        inZone++;
      }
    }
    cctx.putImageData(img, 0, 0);
  }
  const coreArea = inZone * (geo.sizeX / W) * (geo.sizeZ / H); // m² of ground in the bulletin's zone
  return { regions: canvasTex(rc), core: canvasTex(cc), coreArea };
}

function hex(h) {
  const v = parseInt(h.slice(1), 16);
  return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
}

// [{ aspects: ['N', ...], lower, upper, level, problem, color }]
export function coreZones(bulletin) {
  if (!bulletin) return [];
  return (bulletin.avalancheProblems || []).map((p) => {
    const lvl = LEVELS[p.dangerRatingValue] || LEVELS.considerable;
    const lower = parseFloat(p.elevation?.lowerBound ?? '0');
    const upper = parseFloat(p.elevation?.upperBound ?? '9000');
    return {
      aspects: p.aspects || [],
      lower: Number.isFinite(lower) ? lower : 0,
      upper: Number.isFinite(upper) ? upper : 9000,
      level: lvl,
      problem: p.problemType,
      color: lvl.color,
    };
  });
}
