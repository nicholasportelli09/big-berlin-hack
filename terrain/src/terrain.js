// Terrain mesh + one shader that blends the base map (satellite / topo) with the overlays.
import * as THREE from 'three';
import { buildAvalancheTextures } from './avalanche.js';
import { emptyStack } from './ground.js';
import { freeAfterUpload } from './lowmem.js';

const loader = new THREE.TextureLoader();

function loadTex(url) {
  return new Promise((resolve, reject) => {
    loader.load(
      url,
      (t) => {
        t.anisotropy = 8;
        t.generateMipmaps = true;
        t.minFilter = THREE.LinearMipmapLinearFilter;
        resolve(freeAfterUpload(t)); // low-memory profile (src/lowmem.js): the decoded image goes once it is on the GPU
      },
      undefined,
      () => reject(new Error('could not load ' + url)),
    );
  });
}

// Relief texture from the full 10 m grid: rgb = surface normal, a = curvature (ridges above 0.5, gullies below).
// The mesh itself is 20 m, so this is what gives rock bands, ridges and gullies their definition.
export function buildReliefTexture(geo) {
  const { w, hgt: H, h, cell } = geo;
  const data = new Uint8Array(w * H * 4);
  const at = (c, r) => h[Math.max(0, Math.min(H - 1, r)) * w + Math.max(0, Math.min(w - 1, c))];
  for (let r = 0; r < H; r++) {
    const o = (H - 1 - r) * w * 4; // texture row 0 is the south edge
    for (let c = 0; c < w; c++) {
      const e = h[r * w + c];
      const dx = (at(c + 1, r) - at(c - 1, r)) / (2 * cell);
      const dz = (at(c, r + 1) - at(c, r - 1)) / (2 * cell);
      const inv = 1 / Math.hypot(dx, 1, dz);
      // Two scales: 20 m picks out rock bands, 60 m the ridges and valleys.
      const fine = e - (at(c - 2, r) + at(c + 2, r) + at(c, r - 2) + at(c, r + 2)) / 4;
      const wide = e - (at(c - 6, r) + at(c + 6, r) + at(c, r - 6) + at(c, r + 6)) / 4;
      const curv = Math.max(-1, Math.min(1, fine / 14 + wide / 55));
      const i = o + c * 4;
      data[i] = (-dx * inv * 0.5 + 0.5) * 255;
      data[i + 1] = (inv * 0.5 + 0.5) * 255;
      data[i + 2] = (-dz * inv * 0.5 + 0.5) * 255;
      data[i + 3] = (curv * 0.5 + 0.5) * 255;
    }
  }
  const t = new THREE.DataTexture(data, w, H, THREE.RGBAFormat);
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return freeAfterUpload(t);
}

const EMPTY = new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1);
EMPTY.needsUpdate = true;

// DETAIL: a 1 km tile of the 2 m patch (src/detail.js). Its vertices are a shared grid (aGrid = column, row from the
// north-west corner; aSkirt = 1 on the rim that hangs down to hide cracks) plus one height per vertex.
export const vertexShader = /* glsl */ `
  varying vec2 vUv;
  varying float vDist;
  varying float vElev;
  varying vec2 vXZ;
  #ifdef DETAIL
    attribute vec2 aGrid;
    attribute float aSkirt;
    attribute float aH;
    uniform vec4 uTile;    // x of the west edge, z of the north edge, metres per post, posts per side - 1
    uniform vec2 uHRange;  // lowest height, span
    uniform vec4 uMap;     // the whole map: half width, half depth, width, depth
    varying vec2 vG;       // 0..1 across the tile, from its north-west corner
  #endif
  void main() {
    #ifdef DETAIL
      vec3 p = vec3(uTile.x + aGrid.x * uTile.z, uHRange.x + aH * uHRange.y, uTile.y + aGrid.y * uTile.z);
      vG = aGrid / uTile.w;
      vUv = vec2((p.x + uMap.x) / uMap.z, 1.0 - (p.z + uMap.y) / uMap.w);
      vElev = p.y;
      p.y -= aSkirt * 6.0;
    #else
      vec3 p = position;
      vUv = uv;
      vElev = p.y;
    #endif
    vXZ = p.xz;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vDist = -mv.z;
    gl_Position = projectionMatrix * mv;
  }
`;

// Textures are sampled and written as raw sRGB values (no colour-space chunks), which keeps the photo colours.
export const fragmentShader = /* glsl */ `
  uniform sampler2D uSat, uTopo, uSlope, uTrails, uSki, uAval, uAvalCore, uRelief;
  uniform float uTopoMix, uSlopeOp, uRoutesOp, uAvalOp, uContourOp, uStanding;
  uniform vec2 uSweepC;
  uniform float uSlopeR, uRoutesR, uAvalR, uRingR, uRingOp;
  // Voice-triggered reveals (src/fx.js): the ring's colour and glow, the slope scan's rising front (metres),
  // the avalanche zones' pulse, a ripple from a tapped point, and a clock in seconds.
  uniform vec3 uRingCol, uTapCol;
  uniform float uRingGlow, uSlopeWave, uSlopeGlow, uAvalPulse, uFxT;
  uniform vec2 uTapC;
  uniform float uTapR, uTapOp;
  // The area a scan is shown on from above (x0, z0, x1, z1, scene metres): outside it the map fades into haze.
  uniform vec4 uFocus;
  uniform float uFocusOp;
  uniform vec3 uSun;
  uniform vec3 uFog;
  uniform float uFogNear, uFogFar;
  uniform sampler2DArray uMatD, uMatN; // photographed ground, four layers: grass, scree, rock, snow (src/ground.js)
  uniform vec3 uMatMean[4];          // each layer's average colour
  uniform float uMatOn;
  uniform sampler2D uSearch;         // the route search being replayed (src/search.js): rg = when a cell was examined, b = ruled out
  uniform float uSearchT, uSearchOp;
  uniform vec3 uSearchCol;
  varying vec2 vUv;
  varying float vDist;
  varying float vElev;
  varying vec2 vXZ;
  #ifdef DETAIL
    uniform sampler2D uPhoto, uRel;  // the tile's 0.5 m photo; rgb = 2 m surface normal, a = baked ambient occlusion
    uniform vec4 uPhotoST;           // scale and offset into the photo (a quarter tile for the 0.24 m photos)
    uniform float uPosts;
    uniform vec4 uTile;
    varying vec2 vG;
  #else
    uniform sampler2D uHoleMask;     // one texel per detail tile: 1 where that tile is drawn instead of this mesh
    uniform vec4 uHoleBox;           // the detail patch: x of the west edge, z of the north edge, width, depth
    uniform float uHoleOn;
    float holeAt(vec2 xz) { return texture2D(uHoleMask, (xz - uHoleBox.xy) / uHoleBox.zw).r; }
  #endif

  vec3 over(vec3 c, vec4 o, float op) { return mix(c, o.rgb, clamp(o.a * op, 0.0, 1.0)); }

  // Anti-aliased contour line every "interval" metres, "width" px wide; fades out where lines would crowd.
  float contour(float interval, float width) {
    float f = vElev / interval;
    float df = fwidth(f);
    float d = abs(fract(f - 0.5) - 0.5) / max(df, 1e-5);
    float line = 1.0 - smoothstep(width - 0.6, width + 0.6, d);
    return line * (1.0 - smoothstep(0.18, 0.4, df));
  }

  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float grain(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
  }

  // Grain around zero that fades to nothing where one cell of it is smaller than about a pixel.
  float fgrain(vec2 p) {
    float w = max(length(dFdx(p)), length(dFdy(p)));
    return (grain(p) - 0.5) * (1.0 - smoothstep(0.3, 0.9, w));
  }

  // A layer that was just switched on spreads out from uSweepC: 1 inside its radius, 0 outside.
  float reveal(float r, float d) { return 1.0 - smoothstep(r - 260.0, r, d); }

  // Steepness as one continuous ramp, in the slope layer's own colours (30 yellow, 35 orange, 40 red, 45 violet),
  // starting from a cool blue on gentler ground: what the slope scan paints just behind its front.
  vec3 steepCol(float d) {
    vec3 c = mix(vec3(0.30, 0.79, 1.0), vec3(1.0, 0.9, 0.0), smoothstep(24.0, 30.0, d));
    c = mix(c, vec3(1.0, 0.55, 0.0), smoothstep(31.0, 36.0, d));
    c = mix(c, vec3(0.94, 0.12, 0.12), smoothstep(36.0, 41.0, d));
    return mix(c, vec3(0.67, 0.0, 0.67), smoothstep(41.0, 46.0, d));
  }

  // A thin line, "px" pixels wide, where d crosses zero.
  float hairline(float d, float px) { return 1.0 - smoothstep(px * 0.5, px * 0.5 + 1.2, abs(d) / max(fwidth(d), 1e-3)); }

  void main() {
    vec4 rel = texture2D(uRelief, vUv);
    float curv = rel.a * 2.0 - 1.0;
    float sd = distance(vXZ, uSweepC);
    #ifdef DETAIL
      vec4 fine = texture2D(uRel, (vG * uPosts + 0.5) / (uPosts + 1.0));
      vec3 n = normalize(fine.xyz * 2.0 - 1.0);
      vec2 puv = vG * uPhotoST.xy + uPhotoST.zw;
      vec3 sat = texture2D(uPhoto, puv, -0.5).rgb;
      sat += (sat - texture2D(uPhoto, puv, 2.0).rgb) * 0.3;
      vec2 gxz = vG * uTile.z * uTile.w; // metres inside the tile: keeps the grain exact, and its repeats seamless
      float slopeDeg = degrees(acos(clamp(n.y, 0.0, 1.0)));
      // On walls the photo, taken from above, is smeared into vertical streaks. There it gives way to its own
      // blur, and photographed rock laid on from the side (east-west and north-south faces each from their own).
      float wall = smoothstep(50.0, 68.0, slopeDeg) * (1.0 - uTopoMix) * uMatOn;
      if (wall > 0.0) {
        sat = mix(sat, texture2D(uPhoto, puv, 3.5).rgb, wall * 0.6);
        vec2 side = abs(n.xz) / max(abs(n.x) + abs(n.z), 1e-3);
        vec3 rock = (texture(uMatD, vec3(vec2(gxz.y, vElev) / 20.0, 2.0)).rgb * side.x + texture(uMatD, vec3(vec2(gxz.x, vElev) / 20.0, 2.0)).rgb * side.y) / uMatMean[2];
        sat *= mix(vec3(1.0), rock, wall * 0.85);
      }
    #else
      // Where a detail tile is drawn this mesh steps aside, except for a 4 m rim that closes the seam.
      if (uHoleOn > 0.5) {
        vec2 hb = (vXZ - uHoleBox.xy) / uHoleBox.zw;
        if (hb.x > 0.0 && hb.x < 1.0 && hb.y > 0.0 && hb.y < 1.0) {
          float m = min(min(holeAt(vXZ + vec2(4.0, 0.0)), holeAt(vXZ - vec2(4.0, 0.0))), min(holeAt(vXZ + vec2(0.0, 4.0)), holeAt(vXZ - vec2(0.0, 4.0))));
          if (m > 0.5) discard;
        }
      }
      vec3 n = normalize(rel.xyz * 2.0 - 1.0);
      // Unsharp mask from the mip chain: the photo minus a blurred copy of itself, added back.
      vec3 sat = texture2D(uSat, vUv, -0.5).rgb;
      sat += (sat - texture2D(uSat, vUv, 2.0).rgb) * 0.55;
      vec2 gxz = vXZ;
      float slopeDeg = degrees(acos(clamp(n.y, 0.0, 1.0)));
    #endif
    vec3 topo = texture2D(uTopo, vUv, -0.5).rgb;
    vec3 col = mix(sat, topo, uTopoMix);
    // The orthophoto has its own shadows; a hillshade from the 10 m normals makes the relief read at any zoom.
    float lambert = max(dot(n, normalize(uSun)), 0.0);
    col *= mix(0.66 + 0.5 * lambert, 0.5 + 0.68 * lambert, uTopoMix);
    // Ridges a little lighter, gullies and the foot of rock bands darker.
    col *= 1.0 + curv * mix(0.55, 0.3, uTopoMix);
    // A touch more contrast and colour.
    col = (col - 0.5) * 1.1 + 0.5;
    col = mix(vec3(dot(col, vec3(0.299, 0.587, 0.114))), col, 1.12);
    #ifdef DETAIL
      col *= mix(1.0, fine.a, 0.5 * (1.0 - uTopoMix));
    #endif
    col = clamp(col, 0.0, 1.0);

    // The aerial photo ends at 0.25 m a pixel on the detail tiles and 4.5 m elsewhere; seen from the ground that is
    // a blur. So within about 300 m the ground takes its detail from photographed materials instead (src/ground.js),
    // on the whole map: grass where the photo is green, rock on steep ground, scree on the rest, snow where it is
    // white. The aerial photo still decides the colour, so it stays this place and not a generic meadow.
    float close = (1.0 - smoothstep(140.0, 340.0, vDist)) * (1.0 - uTopoMix);
    #ifdef DETAIL
      // Between there and 400 m: grain in five sizes, each fading out where it would be smaller than a pixel.
      if (vDist < 400.0 && uTopoMix < 0.99) {
        float g = fgrain(vXZ * 0.4) * 0.16 + fgrain(vXZ * 1.6) * 0.26 + fgrain(vXZ * 6.0) * 0.36 + fgrain(vXZ * 24.0) * 0.38 + fgrain(vXZ * 80.0) * 0.3;
        col *= 1.0 + g * 0.34 * (1.0 - uTopoMix) * (1.0 - 0.8 * close);
      }
    #else
      // Close up the 4.5 m photo turns to mush: a little grain keeps the ground reading as ground.
      float nearK = (1.0 - smoothstep(80.0, 800.0, vDist)) * (1.0 - uTopoMix);
      if (nearK > 0.0) {
        float g = grain(vXZ * 0.8) * 0.5 + grain(vXZ * 0.19) * 0.32 + grain(vXZ * 0.045) * 0.18;
        col *= 1.0 + (g - 0.5) * 0.34 * nearK * (1.0 - 0.6 * close);
      }
    #endif
    if (close > 0.0 && uMatOn > 0.5) {
      float lum = dot(sat, vec3(0.299, 0.587, 0.114));
      float chroma = max(sat.r, max(sat.g, sat.b)) - min(sat.r, min(sat.g, sat.b));
      float snowW = smoothstep(0.62, 0.8, lum) * (1.0 - smoothstep(0.08, 0.2, chroma));
      float grassW = smoothstep(0.015, 0.07, sat.g - max(sat.r, sat.b));
      float rockW = smoothstep(35.0, 50.0, slopeDeg);
      float still = smoothstep(0.05, 0.14, lum + slopeDeg * 0.02); // dark and level: a lake, which has no stones
      // How much of each: rock on steep ground, grass where the photo is green, scree on the rest, snow over all.
      vec4 w = vec4(grassW * (1.0 - rockW), (1.0 - grassW) * (1.0 - rockW), rockW, 0.0);
      w = mix(w, vec4(0.0, 0.0, 0.0, 1.0), snowW);
      // Each material three times: at its real size (the photos are about 2.5 m across) for the ground at your
      // feet, five times larger, and twenty times larger for the slope across the way. Two of the three are read
      // at any one distance; the middle one is always there, which also hides the repeat.
      bool nearBy = vDist < 45.0;
      vec2 u2 = gxz / 12.5;
      vec2 uo = nearBy ? gxz / 2.5 : gxz / 50.0;
      float ko = nearBy ? 0.75 * (1.0 - smoothstep(8.0, 45.0, vDist)) : 0.6 * smoothstep(45.0, 150.0, vDist);
      vec3 det = vec3(0.0);
      vec3 own = vec3(0.0);
      vec2 bump = vec2(0.0);
      for (int i = 0; i < 4; i++) {
        if (w[i] < 0.02) continue;
        float layer = float(i);
        vec3 m = mix(texture(uMatD, vec3(u2, layer)).rgb, texture(uMatD, vec3(uo, layer)).rgb, ko);
        det += w[i] * m / uMatMean[i];
        own += w[i] * m;
        bump += w[i] * (texture(uMatN, vec3(nearBy ? uo : u2, layer)).xy * 2.0 - 1.0);
      }
      float wsum = max(w.x + w.y + w.z + w.w, 1e-3); // (layers under 2 % were skipped)
      det /= wsum; own /= wsum; bump /= wsum;
      float k = close * still;
      // The aerial photo keeps the overall colour; the material gives its detail, and a part of its own colour.
      float colLum = dot(col, vec3(0.299, 0.587, 0.114));
      vec3 tinted = col * det;
      vec3 real = own * (colLum / max(dot(own, vec3(0.299, 0.587, 0.114)), 0.05));
      col = mix(col, mix(tinted, real, 0.4), k);
      // Light it with the material's own relief (image up is north, so green points north: against +z).
      vec3 n2 = normalize(n + vec3(bump.x, 0.0, -bump.y) * 0.9);
      col *= 1.0 + clamp((max(dot(n2, normalize(uSun)), 0.0) - lambert) * 1.1, -0.35, 0.35) * k;
      col = clamp(col, 0.0, 1.0);
    }

    vec4 aval = texture2D(uAval, vUv);
    float ra = reveal(uAvalR, sd);
    col = over(col, aval, uAvalOp * 0.22 * ra);
    vec4 core = texture2D(uAvalCore, vUv);
    col = over(col, core, uAvalOp * 0.8 * ra);
    // Just after it is asked for, the bulletin's zone throbs a few times in waves running out from the centre,
    // its edges drawn bright, so the eye finds where the danger applies.
    if (uAvalPulse > 0.0) {
      float beat = pow(0.5 + 0.5 * sin(uFxT * 6.0 - sd * 0.0035), 3.0);
      float edge = clamp(fwidth(core.a) * 5.0, 0.0, 1.0);
      float k = uAvalPulse * uAvalOp * ra;
      col += core.rgb * core.a * beat * 0.55 * k;
      col = mix(col, mix(core.rgb, vec3(1.0), 0.55), edge * k);
    }
    // The slope layer rises out of the valleys: it is there below the scan's front (uSlopeWave, in metres).
    float under = 1.0 - smoothstep(uSlopeWave - 4.0, uSlopeWave + 4.0, vElev);
    col = over(col, texture2D(uSlope, vUv), uSlopeOp * 0.85 * reveal(uSlopeR, sd) * under);
    if (uSlopeGlow > 0.0) {
      vec3 sc = steepCol(slopeDeg);
      float steep = smoothstep(16.0, 30.0, slopeDeg);
      // Behind the front the ground shows its steepness as one smooth ramp, which then settles into the classes.
      float behind = under * exp(-max(uSlopeWave - vElev, 0.0) / 380.0);
      col = mix(col, sc, steep * behind * 0.8 * uSlopeGlow);
      // The front: a bright contour that climbs the mountains, in the colour of the slope it crosses, with a haze above it.
      float front = hairline(vElev - uSlopeWave, 2.0);
      float haze = (1.0 - smoothstep(0.0, 90.0, vElev - uSlopeWave)) * step(uSlopeWave, vElev);
      col = mix(col, mix(vec3(1.0), sc, steep), front * uSlopeGlow);
      col += mix(vec3(0.6, 0.85, 1.0), sc, steep) * haze * 0.22 * uSlopeGlow;
    }
    float rr = reveal(uRoutesR, sd);
    col = over(col, texture2D(uTrails, vUv), uRoutesOp * rr);
    col = over(col, texture2D(uSki, vUv), uRoutesOp * rr);

    // The route search, replayed: ground the planner has examined lights up behind a bright front; ground it met
    // and had to leave out (too steep, or a marked hazard) turns red.
    if (uSearchOp > 0.0) {
      vec4 sv = texture2D(uSearch, vUv);
      float t = (sv.r * 255.0 * 256.0 + sv.g * 255.0) / 65535.0;
      float seen = step(0.5, sv.a) * step(t, uSearchT);
      float front = seen * (1.0 - smoothstep(0.0, 0.06, uSearchT - t));
      vec3 tint = mix(uSearchCol, vec3(1.0, 0.23, 0.19), step(0.5, sv.b));
      col = mix(col, tint, seen * mix(0.2, 0.42, step(0.5, sv.b)) * uSearchOp);
      col += tint * front * 0.8 * uSearchOp;
    }

    // Contours: 100 m lines, heavier 500 m index lines. The topo map has its own, so they fade with it.
    // 20 m lines join in close up.
    float c = max(max(contour(100.0, 0.45) * 0.5, contour(500.0, 0.8) * 0.9), contour(20.0, 0.35) * 0.22);
    // They are a map's lines: standing on the ground (look-around, first person) they would be stripes on the slopes.
    col = mix(col, vec3(0.03, 0.05, 0.07), c * uContourOp * (1.0 - 0.8 * uTopoMix) * 0.6 * (1.0 - uStanding));

    // The sweep's leading edge: a thin white ring, about two pixels wide at any zoom.
    float px = (uRingR - sd) / max(fwidth(sd), 1e-3); // pixels inside the ring
    float ring = 1.0 - smoothstep(0.7, 2.0, abs(px));
    // A soft wake behind the edge, in the layer's colour. exp() only of px >= 0: far outside the ring px is hugely
    // negative, exp(-px) overflows to infinity and 0 * infinity is NaN, which painted the close-up ground black.
    float trail = step(0.0, px) * exp(-max(px, 0.0) / 40.0);
    col = mix(col, uRingCol, (ring + trail * 0.22 * uRingGlow) * uRingOp);

    // A tapped point sends two ripples across an overlay, in the colour of what is under the finger.
    if (uTapOp > 0.0) {
      float td = distance(vXZ, uTapC);
      float rip = hairline(td - uTapR, 2.0) + hairline(td - uTapR * 0.62, 1.4) * 0.6;
      float inside = (1.0 - smoothstep(0.0, uTapR, td)) * 0.18;
      col = mix(col, uTapCol, clamp(rip + inside, 0.0, 1.0) * uTapOp);
    }

    if (uFocusOp > 0.0) {
      vec2 o = max(uFocus.xy - vXZ, vXZ - uFocus.zw);
      float outside = smoothstep(0.0, 140.0, max(o.x, o.y));
      float l = dot(col, vec3(0.299, 0.587, 0.114));
      col = mix(col, mix(vec3(l), uFog, 0.75), outside * uFocusOp * 0.9);
    }
    float f = smoothstep(uFogNear, uFogFar, vDist);
    col = mix(col, uFog, f * 0.8);
    gl_FragColor = vec4(col, 1.0);
  }
`;

export function buildTerrainMesh(geo, stride = 2) {
  geo.meshStride = stride; // geo.meshAt() answers for this mesh
  const W = Math.floor((geo.w - 1) / stride) + 1;
  const H = Math.floor((geo.hgt - 1) / stride) + 1;
  const pos = new Float32Array(W * H * 3);
  const uv = new Float32Array(W * H * 2);
  const halfX = geo.sizeX / 2;
  const halfZ = geo.sizeZ / 2;
  for (let r = 0; r < H; r++) {
    for (let c = 0; c < W; c++) {
      const gi = r * stride * geo.w + c * stride;
      const i = r * W + c;
      const x = -halfX + (c * stride + 0.5) * geo.cell;
      const z = -halfZ + (r * stride + 0.5) * geo.cell;
      pos[i * 3] = x;
      pos[i * 3 + 1] = geo.h[gi];
      pos[i * 3 + 2] = z;
      uv[i * 2] = (x + halfX) / geo.sizeX;
      uv[i * 2 + 1] = 1 - (z + halfZ) / geo.sizeZ;
    }
  }
  const idx = new Uint32Array((W - 1) * (H - 1) * 6);
  let k = 0;
  for (let r = 0; r < H - 1; r++) {
    for (let c = 0; c < W - 1; c++) {
      const a = r * W + c;
      const b = a + 1;
      const d = a + W;
      const e = d + 1;
      idx[k++] = a; idx[k++] = d; idx[k++] = b;
      idx[k++] = b; idx[k++] = d; idx[k++] = e;
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.computeBoundingSphere();

  const uniforms = {
    uSat: { value: EMPTY }, uTopo: { value: EMPTY }, uSlope: { value: EMPTY }, uTrails: { value: EMPTY },
    uSki: { value: EMPTY }, uAval: { value: EMPTY }, uAvalCore: { value: EMPTY }, uRelief: { value: buildReliefTexture(geo) },
    uTopoMix: { value: 0 }, uSlopeOp: { value: 0 }, uRoutesOp: { value: 0 }, uAvalOp: { value: 0 }, uContourOp: { value: 0 },
    uSweepC: { value: new THREE.Vector2() }, uSlopeR: { value: 1e6 }, uRoutesR: { value: 1e6 }, uAvalR: { value: 1e6 },
    uRingR: { value: 0 }, uRingOp: { value: 0 }, uStanding: { value: 0 },
    uRingCol: { value: new THREE.Color(1, 1, 1) }, uRingGlow: { value: 1 }, uSlopeWave: { value: 1e6 }, uSlopeGlow: { value: 0 },
    uAvalPulse: { value: 0 }, uFxT: { value: 0 }, uTapC: { value: new THREE.Vector2() }, uTapR: { value: 0 }, uTapOp: { value: 0 },
    uTapCol: { value: new THREE.Color(1, 1, 1) },
    uFocus: { value: new THREE.Vector4(0, 0, 0, 0) }, uFocusOp: { value: 0 },
    uSun: { value: new THREE.Vector3(-0.55, 0.62, -0.45) },
    uFog: { value: new THREE.Color(0xccdef0) },
    uFogNear: { value: 12000 }, uFogFar: { value: 46000 },
    uHoleMask: { value: EMPTY }, uHoleBox: { value: new THREE.Vector4(0, 0, 1, 1) }, uHoleOn: { value: 0 },
    uMatD: { value: emptyStack() }, uMatN: { value: emptyStack() }, uMatOn: { value: 0 },
    uMatMean: { value: [new THREE.Vector3(1, 1, 1), new THREE.Vector3(1, 1, 1), new THREE.Vector3(1, 1, 1), new THREE.Vector3(1, 1, 1)] },
    uSearch: { value: EMPTY }, uSearchT: { value: 0 }, uSearchOp: { value: 0 }, uSearchCol: { value: new THREE.Color(0x4cc9ff) },
  };
  const mat = new THREE.ShaderMaterial({ uniforms, vertexShader, fragmentShader });
  const mesh = new THREE.Mesh(g, mat);
  mesh.name = 'terrain';
  return mesh;
}

// Layer state: each layer animates its opacity uniform toward its target.
export class Layers {
  constructor(mesh, geo, bulletin) {
    this.u = mesh.material.uniforms;
    this.geo = geo;
    this.bulletin = bulletin;
    this.target = { satellite: 1, topo: 0, slope: 0, routes: 0, avalanche: 0, contours: 1 };
    this.loaded = {};
    this.sweep = null; // { uni, t } while a layer spreads across the map
    this.sweepFrom = null; // () => { x, z }: where a sweep starts (main.js: the crosshair)
    this.reduced = false;
  }

  async init() {
    this.u.uSat.value = await this.tex('data/texture.jpg');
  }

  // A layer's picture. The low-memory profile (src/lowmem.js) sets loadCompressed: the KTX2 copy when the bundle has
  // one; otherwise, or without the profile, the JPEG/PNG as before.
  async tex(url) {
    const c = this.loadCompressed && (await this.loadCompressed(url).catch(() => null));
    return c || loadTex(url);
  }

  async ensure(layer) {
    if (this.loaded[layer]) return this.loaded[layer];
    const u = this.u;
    const jobs = {
      topo: async () => { u.uTopo.value = await this.tex('data/topo.jpg'); },
      slope: async () => { u.uSlope.value = await loadTex('data/slope.png'); },
      routes: async () => {
        const [t, s] = await Promise.all([this.tex('data/trails.png'), this.tex('data/skitouring.png')]);
        u.uTrails.value = t;
        u.uSki.value = s;
      },
      avalanche: async () => {
        const { regions, core, coreArea } = await buildAvalancheTextures(this.geo, this.bulletin);
        u.uAval.value = regions;
        u.uAvalCore.value = core;
        if (this.fx) this.fx.coreArea = coreArea;
      },
      satellite: async () => {},
    };
    this.loaded[layer] = (jobs[layer] || (async () => {}))();
    return this.loaded[layer];
  }

  async set(layer, visible) {
    await this.ensure(layer);
    if (layer === 'satellite') {
      this.target.topo = visible ? 0 : 1;
      if (!visible) await this.ensure('topo');
    } else if (layer === 'topo') {
      this.target.topo = visible ? 1 : 0;
    } else {
      const was = this.target[layer];
      this.target[layer] = visible ? 1 : 0;
      if (visible && !was) this.startSweep(layer);
      if (!visible && was) this.fx?.stop(layer);
    }
  }

  // Overlays do not just appear: they spread out from where the user is looking, behind a thin ring.
  startSweep(layer) {
    const uni = { slope: this.u.uSlopeR, routes: this.u.uRoutesR, avalanche: this.u.uAvalR }[layer];
    if (!uni || this.reduced) return;
    const c = this.sweepFrom?.() || { x: 0, z: 0 };
    // Each layer's own reveal (src/fx.js); the slope layer has its own instead of the ring.
    if (this.fx) this.fx.reduced = this.reduced;
    if (this.fx?.start(layer, c)) return;
    if (this.sweep) this.sweep.uni.value = 1e6; // finish the one still running
    this.u.uSweepC.value.set(c.x, c.z);
    uni.value = 0;
    this.sweep = { uni, t: 0, near: c.dist || 4000 }; // near = how far the camera is: the sweep paces itself to the view
  }

  isOn(layer) {
    if (layer === 'satellite') return this.target.topo < 0.5;
    return this.target[layer] > 0.5;
  }

  tick(dt) {
    const k = Math.min(1, dt * 4);
    let moving = false;
    const step = (uni, t) => {
      if (Math.abs(t - uni.value) < 0.002) { uni.value = t; return; }
      uni.value += (t - uni.value) * k;
      moving = true;
    };
    step(this.u.uTopoMix, this.target.topo);
    step(this.u.uSlopeOp, this.target.slope);
    step(this.u.uRoutesOp, this.target.routes);
    step(this.u.uAvalOp, this.target.avalanche);
    step(this.u.uContourOp, this.target.contours);
    step(this.u.uStanding, this.standing ? 1 : 0);
    if (this.fx?.tick(dt)) moving = true;
    if (this.sweep) {
      const sw = this.sweep;
      sw.t = Math.min(1, sw.t + dt / 2.6);
      // Steady across what is on screen, then racing off to the horizon.
      const r = sw.near * 0.6 * sw.t + 26000 * sw.t ** 5;
      sw.uni.value = sw.t >= 1 ? 1e6 : r;
      this.u.uRingR.value = r;
      this.u.uRingOp.value = 0.95 * Math.min(1, (1 - sw.t) * 3);
      if (sw.t >= 1) { this.sweep = null; this.u.uRingOp.value = 0; }
      moving = true;
    }
    return moving;
  }
}
