# Offline 3D terrain in Three.js inside WKWebView (iPhone)

## TL;DR
1. **Do not decode the 16-bit PNG through a canvas or TextureLoader**: browsers hand you 8-bit RGBA, so heights get quantised to 256 steps. Ship heights as a raw `Uint16`/`Float32` `.bin` (1400×1400×2 B ≈ 3.9 MB) or as RGB-packed Terrarium/Terrain-RGB PNG.
2. Mesh: a pre-built mesh (Martini/RTIN at 2–4 m error, ~150–400 k triangles), or a `PlaneGeometry` of about 512–700 segments with CPU displacement. Add a **normal map baked from the full-resolution DEM** for the fine detail. Keep the scene under about 1 M triangles.
3. Serve the bundle through a **`WKURLSchemeHandler` (e.g. `summit://app/…`)**, not `file://`. ES modules and `fetch()` fail from `file://` with a "null origin" CORS error.
4. Realism costs little: the three.js `Sky` addon, `FogExp2` matched to the sky colour, ACES/AgX tone mapping, one sun plus a hemisphere light, and hillshade/AO baked into the texture. Avoid real-time terrain shadow maps, or update them only when the sun moves.
5. Cap `pixelRatio` at 2 (1.5 on older phones) and **render on demand**, only while the camera or overlays change. A mountain app runs for hours on battery.

---

## 1. Data loading (the 16-bit trap)
- `TextureLoader` and `canvas.getImageData` decode PNGs to 8 bits per channel. A 16-bit greyscale PNG silently loses its low byte, so Zermatt's 1,600–4,478 m relief collapses into terraces of about 11 m.
- Options, best first:
  - **Raw binary** written by the preprocessing script: `heights.u16` (heights in decimetres, or offset + scale in a JSON sidecar). Load it with `fetch('data/heights.u16').then(r => r.arrayBuffer())` and wrap it in `new Uint16Array(buf)`. This gives exact values, needs no decode step and is trivial to sample on the CPU (camera collision, GPS height, route draping).
  - **RGB-packed PNG**: Mapbox Terrain-RGB `h = -10000 + (R·65536 + G·256 + B)·0.1`, or Terrarium `h = R·256 + G + B/256 − 32768`. This survives 8-bit decoding, but WebKit may colour-manage images. Set `premultiplyAlpha: 'none'` and `colorSpaceConversion: 'none'` on `createImageBitmap`.
- The same array can go to the GPU as a `DataTexture` (`RedFormat`, `FloatType`, or `R16UI` in WebGL2) for shader-side slope, contours or displacement.

## 2. Mesh approaches
| Approach | Verts / tris | Pros | Cons |
|---|---|---|---|
| `PlaneGeometry(14000,14000,n,n)` + CPU displacement once at load | n=700 → 491 k verts, 980 k tris | Simplest; regular grid is easy to sample | Wastes triangles on flat valleys |
| Same grid, **GPU displacement** in the vertex shader (sample height texture) | same | Can swap exaggeration live, cheap re-upload | Raycasting/picking needs CPU copy anyway; vertex texture fetch fine on Apple GPUs |
| **RTIN / Martini** (mapbox/martini) | at 2 m error typically 10–25 % of grid | Adaptive: dense on ridges (Matterhorn), sparse on glaciers; build once offline | Needs a 2^k+1 grid → resample to 1025² (13.7 m) or pad to 2049² |
| Chunked LOD (quadtree tiles, skirts) | per-tile | Scales to big areas | Overkill for one 14 km tile; seams/skirts work |

**Recommendation for a hackathon:** build the mesh once in the Node/Python preprocessing step (Martini on a 1025² or 2049² resample, error about 2–3 m) and ship it as an indexed `Float32Array` plus a `Uint32Array` in a `.bin`, or as a GLB. The fallback is a 512² `PlaneGeometry` displaced at load. Fine detail then comes from the **normal map**, computed from the full 10 m DEM (or upsampled to 2048²) at build time.

**Vertex budget (rough, from community experience; measure on your phone):** iPhones from A14 onwards handle 0.5–1 M triangles at 60 fps with a simple PBR material and no shadows. Treat 1 M as the ceiling for terrain plus overlays, and stay near 300–500 k so the phone keeps thermal headroom over a long session.

Use **vertical exaggeration** of 1.0 (true scale) as the default. The Alps already look dramatic, and exaggeration distorts the steepness a user sees. If you add it, recompute slope from the real DEM, never from the exaggerated mesh.

## 3. Textures on iOS WebGL
- `MAX_TEXTURE_SIZE` is not reliably documented for iOS WebKit. Recent iPhones usually report 16384, but query `gl.getParameter(gl.MAX_TEXTURE_SIZE)` at start-up and fall back.
- **Memory matters more than the size limit.** A 4096² RGBA texture is 64 MB on the GPU, about 85 MB with mipmaps. WKWebView's WebContent process has no fixed memory limit; it depends on device RAM and load, and pages that use too much WebGL memory get killed and reloaded. Implement `webViewWebContentProcessDidTerminate` in Swift to reload and restore the camera state.
- Practical rules:
  - SWISSIMAGE at 4096² JPEG is fine; **do not go to 8192²**.
  - Better: **KTX2/Basis** (`KTX2Loader`, transcoded to ASTC on iPhone) cuts GPU memory roughly 4–8×. Bundle the Basis transcoder wasm locally so it works offline.
  - Normal map 2048² RG, slope/aspect class texture 1400² R8/RG8: each is small.
  - Set `texture.anisotropy = renderer.capabilities.getMaxAnisotropy()` on the satellite texture. Oblique views of slopes gain more from this than from extra resolution.
- `topo` layer: ship a second 4096² texture of the swisstopo raster map and swap `material.map`. Do not keep both decoded at once if memory is tight.

## 4. Realism: light, atmosphere, sky
- `renderer.outputColorSpace = SRGBColorSpace`, set `texture.colorSpace = SRGBColorSpace` on SWISSIMAGE, and use `toneMapping = ACESFilmicToneMapping` (or `AgXToneMapping` in recent three.js) with exposure around 0.8–1.0.
- **Sky**: `three/addons/objects/Sky.js` (Preetham model). Drive `sunPosition` from real solar azimuth/elevation for Zermatt at the current time, using a small solar-position function, and point the `DirectionalLight` the same way. A black sky usually means `sunPosition` was left at (0,0,0).
- **Fog**: `scene.fog = new FogExp2(skyHorizonColour, ~0.00004)` per metre gives aerial perspective over 10–14 km. Sample the colour near the sky horizon so distant ridges fade into it.
- **Lighting**: `HemisphereLight` (sky blue / snow-bounce grey) plus a sun `DirectionalLight`. SWISSIMAGE already contains real shadows, so keep the sun soft and avoid strong double shading. Many teams bake a **hillshade/ambient-occlusion multiply** into the texture at build time and keep runtime lighting subtle.
- **Shadows**: a shadow map covering 14 km at 2048² gives about 7 m texels and costs a second terrain pass. If you want them, set `renderer.shadowMap.autoUpdate = false` and set `needsUpdate = true` only when the sun moves.
- Edge of the world: add a low-poly skirt around the tile, fading into fog, so the cut-off edge never shows.

## 5. Loading from the app bundle (WKWebView)
- `loadFileURL(_:allowingReadAccessTo:)` works for a plain HTML page. From `file://`, however, `<script type="module">` and `fetch()` / XHR are blocked by CORS (origin `null`), and three.js loaders use these internally.
- Fixes, in order of preference:
  1. **`WKURLSchemeHandler`** registered for `summit://`. Serve files from the bundle with correct MIME types (`application/javascript`, `application/wasm`, `image/ktx2`, `application/octet-stream`). The page gets a real origin, so modules, `fetch`, wasm and workers behave normally. Capacitor's `capacitor://localhost` uses the same pattern. Test CSS/JS MIME types on your iOS version, because some developers report regressions.
  2. Bundle everything into one classic (non-module) script (Vite `build.lib`/IIFE or `vite-plugin-singlefile`), set `base: './'`, and pass binary data from Swift via `callAsyncJavaScript` as base64. This works, but passing 4 MB of base64 is slow.
  3. The private preference `allowFileAccessFromFileURLs` via KVC works but is undocumented. Avoid it for App Store builds.
- Vite config: `base: './'`, `build.assetsInlineLimit: 0` (keep binaries as files), `build.target: 'es2020'`.
- Swift → JS: prefer `callAsyncJavaScript("window.summit.apply(cmd)", arguments: ["cmd": dict], in: nil, in: .page)` over string-built `evaluateJavaScript`. It passes structured data without escaping bugs and returns a Promise result (useful for `get_terrain_info`).
- JS → Swift: `window.webkit.messageHandlers.summit.postMessage({...})` for "flight finished", picking results and errors.

## 6. Performance checklist
- `renderer.setPixelRatio(Math.min(devicePixelRatio, 2))`. On a 3× iPhone, 2× looks almost identical and shades 44 % fewer pixels.
- With `antialias: true` (MSAA), keep DPR at 2 or below. Line2 routes and sprites benefit most from it.
- **Render on demand**: run a `requestAnimationFrame` loop only while a tween, controls damping or a marker pulse is active, then stop. GPS updates trigger a single frame. This saves the battery for the descent.
- Use one material for the terrain and do overlays in its shader (slope, avalanche mask, contours, GPS accuracy circle). Overlays then cost no extra draw calls and cannot z-fight.
- `powerPreference: 'high-performance'` does little on iOS. Keep the frame budget at 16 ms, check it with `renderer.info`, and test the Safari Web Inspector timeline against the device.
- Dispose of textures when the user switches satellite and topo.

## 7. Route rendering on the terrain (whole-route 3D view)
The full approach is in `terrain-overlays.md` §6. In short:
- Resample GPX/GeoJSON to about 5 m spacing in LV95, take heights from the **DEM** (bilinear), not GPS altitudes, and store the cumulative arc length per vertex.
- Draw the main line as `Line2` (fat line, `linewidth` in px, `worldUnits: false`), lifted 1.5–4 m (scaled with camera distance) and given `polygonOffset` to avoid z-fighting.
- Draw an occluded "x-ray" pass (`depthTest: false`, low opacity) so the route stays readable behind the Hörnli ridge.
- Add a draped glow/underlay in the terrain shader, which never floats or clips.
- `TubeGeometry` looks premium in a flythrough but clips through sharp ridges at 10 m DEM resolution. Use a thin radius (2–3 m) and an extra lift if you use it.

## 8. Reference implementations worth reading
- three.js examples `webgl_geometry_terrain` (plane plus displacement, fog), `webgl_shaders_sky` (Sky), `webgl_lines_fat` (Line2).
- **mapbox/martini**: RTIN mesh, a few hundred lines; the Observable notebook shows the error-versus-triangles trade-off interactively.
- **cesium-martini**: Martini used as a Cesium terrain provider.
- **three-geo** (w3reality): fetches DEM and satellite tiles into three.js meshes. Useful for its DEM-to-mesh code; ignore its online fetching.
- **Contrast**: CesiumJS and MapLibre GL JS 3D terrain (`raster-dem` source; offline via PMTiles) handle LOD, tiles and draping for you, but are heavier, globe-oriented and harder to style cinematically. For one fixed 14 km tile, plain three.js is simpler and fully controllable. swisstopo's own map.geo.admin 3D viewer is Cesium-based and is a good visual check for your output.

## 9. Native alternative (brief)
SceneKit or RealityKit with a custom `MDLMesh` would avoid the WebView memory ceiling and the CORS work, and would get Metal performance directly. Apple has also been moving developers from SceneKit to RealityKit. The WebView was chosen for iteration speed (hot reload in a desktop browser), the three.js ecosystem (Sky, Line2, camera-controls, shaders) and team familiarity. The costs are the memory ceiling and the bridge; keep the bridge to a single `apply()` entry point.

## Sources
- three.js docs, Sky / Line2 / LineMaterial: https://threejs.org/docs/pages/Line2.html, https://threejs.org/docs/pages/LineMaterial.html, https://threejs.org/examples/#webgl_shaders_sky, https://threejs.org/examples/#webgl_geometry_terrain
- Sky black-screen pitfall: https://discourse.threejs.org/t/sky-shader-example/13653
- mapbox/martini: https://github.com/mapbox/martini, npm https://npmjs.com/package/@mapbox/martini, notebook https://observablehq.com/d/1dc67f3a84a23557
- cesium-martini: https://github.com/mlim15/cesium-martini
- three-geo: https://github.com/w3reality/three-geo
- WKWebView memory limit not fixed (Apple forums): https://developer.apple.com/forums/thread/741624 ; WebGL page killed/reload loop: https://bugs.webkit.org/show_bug.cgi?id=300782
- file:// module/CORS failures: https://developer.apple.com/forums/thread/705380 ; three.js loaders in WKWebView: https://discourse.threejs.org/t/module-import-does-not-work-with-ios-wkwebview/50377 ; fetch on bundled file: https://developer.apple.com/forums/thread/724075 ; Cordova CORS note: https://issues.apache.org/jira/browse/CB-10143
- WKURLSchemeHandler: https://developer.apple.com/documentation/webkit/wkurlschemehandler ; Capacitor custom scheme rationale: https://forum.ionicframework.com/t/is-that-possible-to-change-ios-capacitor-scheme-from-capacitor-to-http-or-https/218036 ; scheme-handler CSS regression report: https://developer.apple.com/forums/thread/773910
- loadFileURL call-once advice: https://developer.apple.com/forums/thread/818542
- Huge textures rendering bug in WebKit: https://bugs.webkit.org/show_bug.cgi?id=232357
- Mapbox Terrain-RGB encoding: https://docs.mapbox.com/data/tilesets/reference/mapbox-terrain-rgb-v1/
- MapLibre 3D terrain: https://maplibre.org/maplibre-gl-js/docs/examples/3d-terrain/ ; CesiumJS: https://cesium.com/platform/cesiumjs/
