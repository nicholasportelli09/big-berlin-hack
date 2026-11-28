// Builds the real map page (terrain/, unchanged on disk) for frame-by-frame capture. The only differences from what
// the app bundles, all applied while building and listed in CAPTURE.md:
//  1. the page's own objects (camera director, layers ...) are put on window.summit so the film can place the camera;
//  2. it draws at full resolution while moving (the phone saves pixels there) and on every step of the film's clock;
//  3. every close-up tile may stay loaded (the phone keeps 3 x 3);
//  4. a film-only title state: the same mesh shows only its own contour lines, until a ring from the summit lets the
//     photo in. uFilmR is off (1e9) in every other shot.
import base from '../../../terrain/vite.config.js';
import { fileURLToPath } from 'node:url';
const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const must = (code, from, to) => { if (!code.includes(from)) throw new Error('capture patch no longer fits: ' + from.slice(0, 60)); return code.split(from).join(to); };
const G = `import * as __T from 'three';\nconst __F = (globalThis.__film ??= { uFilmR: { value: 1e9 }, uFilmC: { value: new __T.Vector2() }, uFilmD: { value: 0 }, uFilmLine: { value: 1 }, uFilmH: { value: 4478 }, uMood: { value: 0 }, uDawn: { value: 0 }, uSunF: { value: new __T.Vector3(0.80, 0.20, 0.56).normalize() }, uShade: { value: (() => { const t = new __T.DataTexture(new Uint8Array([255,255,255,255]), 1, 1); t.needsUpdate = true; return t; })() }, uMist: { value: 1 } });\n`;

const film = () => ({
  name: 'film-capture', enforce: 'pre',
  transform(code, id) {
    if (id.endsWith('/src/main.js')) {
      code = must(code, '_core: summit,', '_core: summit, _director: director, _camera: camera, _layers: layers, _mesh: mesh, _sky: sky, _markers: markers, _scene: scene, _geo: geo, _invalidate: () => { dirty = true; wake(); },');
      code = must(code, 'Math.min(window.devicePixelRatio, 1.5)', 'PR_STILL');
      code = must(code, 'Math.min(window.devicePixelRatio, 2)', 'PR_STILL');
      code = must(code, "if (!director.touching && !director.lookLive && now - lastDraw < 30) return;", '');
      code = must(code, 'side: THREE.BackSide, depthWrite: false,', 'side: THREE.BackSide, depthWrite: false, uniforms: { uFilmR: __F.uFilmR, uMood: __F.uMood, uDawn: __F.uDawn, uSunF: __F.uSunF },');
      code = must(code, "fragmentShader: 'varying vec3 vP; void main(){", "fragmentShader: 'varying vec3 vP; uniform float uFilmR, uMood, uDawn; uniform vec3 uSunF; void main(){");
      code = must(code, 'pow(h, 0.7)), 1.0); }', 'pow(h, 0.7)) , 1.0); float k = smoothstep(9000.0, 42000.0, uFilmR); vec3 d = normalize(vP); float e = clamp(d.y, 0.0, 1.0); vec3 lo = mix(vec3(0.205,0.205,0.300), vec3(0.83,0.62,0.50), uDawn); vec3 mi = mix(vec3(0.060,0.090,0.175), vec3(0.36,0.44,0.60), uDawn); vec3 hi = mix(vec3(0.012,0.020,0.048), vec3(0.11,0.20,0.40), uDawn); vec3 sk = mix(lo, mi, smoothstep(0.0, 0.16, e)); sk = mix(sk, hi, smoothstep(0.10, 0.62, e)); float s = max(dot(d, uSunF), 0.0); sk += vec3(1.0,0.46,0.20) * (pow(s, 6.0) * 0.30 + pow(s, 60.0) * 0.5); sk += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898,78.233))) * 43758.5453) - 0.5) / 255.0; gl_FragColor.rgb = mix(gl_FragColor.rgb, sk, uMood); gl_FragColor.rgb = mix(mix(vec3(0.020,0.024,0.030), vec3(0.030,0.036,0.052), 1.0-h), gl_FragColor.rgb, k); }');
      return G + code;
    }
    if (id.endsWith('/src/terrain.js')) {
      code = must(code, 'uniform sampler2D uSat, uTopo,', 'uniform float uFilmR, uFilmD, uFilmLine, uFilmH, uMood, uDawn, uMist; uniform vec2 uFilmC; uniform vec3 uSunF; uniform sampler2D uShade;\n  uniform sampler2D uSat, uTopo,');
      // Film light (uMood 1): the same photo and relief under a low dawn sun, with shadows cast by the real heights.
      code = must(code, 'vec4 aval = texture2D(uAval, vUv);', `
    if (uMood > 0.001) {
      float sh = texture2D(uShade, vUv).r;
      float direct = max(dot(n, uSunF), 0.0) * sh;
      float l = dot(col, vec3(0.299, 0.587, 0.114));
      vec3 albedo = mix(vec3(l), col, 0.72);
      albedo = pow(albedo, vec3(1.12));
      vec3 skyAmb = vec3(0.17, 0.24, 0.40) * (0.50 + 0.50 * n.y) * mix(0.62, 1.0, uDawn);
      vec3 sun = mix(vec3(1.35, 0.52, 0.24), vec3(1.75, 1.18, 0.74), uDawn) * 2.15;
      float high = smoothstep(2300.0, 3500.0, vElev + (uDawn - 0.15) * 2600.0);
      vec3 g = albedo * (skyAmb * 1.25 + sun * direct * high);
      g *= 1.0 + curv * 0.25;
      g = mix(g, g / (1.0 + g * 0.75) * 1.28, smoothstep(0.15, 0.6, uDawn)); g = g / (1.0 + g * 0.32);
      col = mix(col, g, uMood);
    }
    vec4 aval = texture2D(uAval, vUv);`);
      code = must(code, '// Contours: 100 m lines', `if (uMood > 0.001) {
      float layersOn = clamp(uSlopeOp + uAvalOp, 0.0, 1.0);
      float form = 0.30 + 0.95 * pow(0.5 + 0.5 * dot(n, uSunF), 1.4) + curv * 0.35;
      col *= mix(1.0, clamp(form, 0.12, 1.25), layersOn * uMood);
    }
    // Contours: 100 m lines`);
      code = must(code, 'c * uContourOp *', 'c * (1.0 - 0.62 * uMood) * uContourOp *');
      code = must(code, 'over(col, core, uAvalOp * 0.8 * ra)', 'over(col, core, uAvalOp * mix(0.8, 0.56, uMood) * ra)');
      code = must(code, 'texture2D(uSlope, vUv), uSlopeOp * 0.85', 'texture2D(uSlope, vUv), uSlopeOp * mix(0.85, 0.66, uMood)');
      code = must(code, 'uSat: { value: EMPTY },', '...__F, uSat: { value: EMPTY },');
      code = must(code, 'col = mix(col, uFog, f * 0.8);\n    gl_FragColor = vec4(col, 1.0);', `vec3 fogF = mix(uFog, mix(vec3(0.125, 0.165, 0.265), vec3(0.50, 0.47, 0.52), uDawn), uMood);
    float fm = mix(f * 0.8, 0.85 * (1.0 - exp(-vDist * mix(0.000038, 0.000030, uDawn))), uMood);
    float mist = uMood * uMist * smoothstep(2250.0, 1500.0, vElev + (grain(vXZ * 0.0011) - 0.5) * 520.0) * smoothstep(1500.0, 6000.0, vDist) * 0.75;
    col = mix(col, fogF, clamp(max(fm, mist), 0.0, 1.0));
    if (uFilmR < 1e8) {
      float fd = distance(vXZ, uFilmC);
      float wob = (grain(vXZ * 0.0045) - 0.5) * 420.0;
      float fine20 = contour(20.0, 0.5) * 0.22;
      float l100 = contour(100.0, 0.8) * 0.6;
      float l500 = contour(500.0, 1.5);
      float ln = max(max(fine20, l100), l500);
      float drawn = 1.0 - smoothstep(uFilmD - 260.0, uFilmD, fd + wob);
      float front = exp(-pow((fd + wob - uFilmD + 260.0) / 420.0, 2.0)) * step(1.0, uFilmD);
      vec3 dark = vec3(0.020, 0.024, 0.030) + vec3(0.030, 0.036, 0.046) * (lambert * 1.4) * drawn;
      float far = 1.0 - smoothstep(5000.0, 16000.0, fd);
      vec3 lines = mix(vec3(0.93, 0.95, 0.97), vec3(1.0, 0.353, 0.122), clamp(front * 1.2, 0.0, 1.0));
      vec3 title = dark + lines * ln * (drawn * (0.35 + 0.65 * far) + front * 0.9) * uFilmLine;
      float inside = 1.0 - smoothstep(uFilmR - 40.0, uFilmR, fd);
      float rim = exp(-pow((fd - uFilmR) / (40.0 + uFilmR * 0.018), 2.0)) * (1.0 - smoothstep(9000.0, 30000.0, uFilmR));
      col = mix(title, col, inside) + vec3(1.0, 0.62, 0.40) * rim * 0.9;
    }
    gl_FragColor = vec4(col, 1.0);`);
      return G + code;
    }
    if (id.endsWith('/src/horizon.js')) {
      code = must(code, 'uniform vec2 uHole;', 'uniform vec2 uHole; uniform float uFilmR, uMood, uDawn; uniform vec3 uSunF;');
      code = must(code, 'gl_FragColor = vec4(mix(col, uFog, f * 0.8), 1.0);', 'gl_FragColor = vec4(mix(col, uFog, f * 0.8), 1.0); { vec3 alb = pow(clamp(col, 0.0, 1.0), vec3(1.1)); vec3 gg = alb * (vec3(0.17,0.24,0.40) * 1.0 + mix(vec3(1.35,0.52,0.24), vec3(1.75,1.18,0.74), uDawn) * 1.5 * max(dot(n, uSunF), 0.0) * uDawn); vec3 ff = mix(vec3(0.165,0.180,0.275), vec3(0.62,0.53,0.51), uDawn); gg = mix(gg, ff, 0.9 * (1.0 - exp(-vDist * 0.000034))); gl_FragColor.rgb = mix(gl_FragColor.rgb, gg, uMood); float d = length(vXZ); float k = 1.0 - smoothstep(uFilmR - 3000.0, uFilmR, d); gl_FragColor.rgb = mix(vec3(0.020, 0.024, 0.030), gl_FragColor.rgb, k); }');
      code = must(code, 'uColor: { value: color },', '...__F, uColor: { value: color },');
      return G + code;
    }
    if (id.endsWith('/src/scatter.js')) { // grass and stones take the film's light too
      code = must(code, 'gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);', 'float lumF = dot(col, vec3(0.299, 0.587, 0.114)); col = mix(col, mix(vec3(lumF), col, 0.55) * mix(vec3(0.16, 0.20, 0.32), vec3(0.74, 0.60, 0.46), uDawn), uMood); gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);');
      code = must(code, 'uniforms: { uTime:', 'uniforms: { uMood: __F.uMood, uDawn: __F.uDawn, uTime:');
      code = must(code, 'uniforms: { uMatD: u.uMatD, uMatMean', 'uniforms: { uMood: __F.uMood, uDawn: __F.uDawn, uMatD: u.uMatD, uMatMean');
      code = code.replace(/const (\w*[fF]ragment\w*) = \/\* glsl \*\/ `/g, 'const $1 = /* glsl */ `\n  uniform float uMood, uDawn;');
      return G + code;
    }
    if (id.endsWith('/src/buildings.js')) {
      code = must(code, 'gl_FragColor = vec4(mix(clamp(col, 0.0, 1.0), uFog, f * 0.8), 1.0);', 'col = clamp(col, 0.0, 1.0); vec3 lit = col * mix(vec3(0.13, 0.17, 0.28), vec3(0.72, 0.55, 0.42), uDawn); gl_FragColor = vec4(mix(mix(col, uFog, f * 0.8), lit, uMood), 1.0);');
      code = must(code, 'uniforms: {', 'uniforms: { uMood: __F.uMood, uDawn: __F.uDawn,');
      code = must(code, 'const fragmentShader = /* glsl */ `', 'const fragmentShader = /* glsl */ `uniform float uMood, uDawn;');
      return G + code;
    }
    if (id.endsWith('/src/detail.js')) return code.replace(/const KEEP = [0-9]+;/, 'const KEEP = globalThis.__keep ?? 12;');
    return null;
  },
});

export default { ...base, root: here('../../../terrain'), plugins: [film(), ...base.plugins], build: { ...base.build, outDir: here('../footage/page'), emptyOutDir: true, copyPublicDir: false } };
