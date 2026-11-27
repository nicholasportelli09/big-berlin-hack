# Terrain overlays: slope, avalanche, elevation, GPS, routes

## TL;DR
1. **The SLF bulletin is available as GeoJSON with the region polygons included**: `https://aws.slf.ch/api/bulletin/caaml/en/geojson`. Tested 2026-11-27: HTTP 200, 2.3 MB, 149 features, one WGS84 polygon per warning region, plus `dangerRatings`, `avalancheProblems[].aspects/elevation` and even a ready `fill` hex colour. Zermatt is **CH-4222**.
2. Compute slope and aspect **at build time** with Horn's method on the real 10 m DEM, and pack them into a small texture. The terrain shader then colours slope classes and can highlight bulletin aspects × elevations live.
3. Match swisstopo's slope classes (30–35 yellow, 35–40 orange, 40–45 red, >45 violet, plus a dark-grey >50 class added in July 2026). The team's current ">40 red" merges classes alpinists recognise.
4. GPS: swisstopo's approximate formulas convert WGS84 to LV95 to better than 1 m. Then `x = E − 2621000`, `z = −(N − 1093000)`, and `y = DEM(E,N)`. Verified: the Matterhorn summit maps to about E 2617027 / N 1091670, inside the tile.
5. Routes: resample to 5 m, take heights from the DEM, draw a lifted `Line2` plus a faint x-ray pass plus a shader-draped glow. Split done and remaining by arc length.

Safety wording rule for every overlay: label it as **information, never as "safe" or "green"**. Unshaded terrain means "not flagged by this layer", not "safe".

---

## 1. Slope and aspect from the DEM (Horn 1981)
For each cell, take the 3×3 neighbourhood. Name the cells a b c / d e f / g h i, with row 0 at the north, and cell size `s = 10 m`.

```
dz/dE = ((c + 2f + i) − (a + 2d + g)) / (8s)
dz/dN = ((a + 2b + c) − (g + 2h + i)) / (8s)     // north is up the image
slope° = atan( sqrt(dzdE² + dzdN²) ) · 180/π
aspect° (direction the slope faces, clockwise from N) = (atan2(−dzdE, −dzdN)·180/π + 360) % 360
```
- Flat cells (slope < 1°) get aspect "flat".
- Edge cells: replicate the border.
- Build-time pack: `R = round(slope)` (0–90), `G = round(aspect/360·255)`. Upload as an `RG8` 1400² texture (about 4 MB).
- Do it in numpy (`np.gradient` with Horn weights), or use `gdaldem slope -alg Horn` and `gdaldem aspect`.
- Compute on the **real** DEM, never on an exaggerated or decimated mesh.
- Caveat for users: a 10 m DEM smooths short cliffs and rolls, so true local steepness can exceed the shown class. swisstopo's own layer carries a similar disclaimer and uses 10 m data.

**Classes (match swisstopo `ch.swisstopo.hangneigung-ueber_30`):** 30–35°, 35–40°, 40–45°, >45° (four SLF-recommended classes), plus a new >50° dark-grey class added on 6 July 2026 after consulting SLF and SAC. Sample swisstopo's exact legend colours from its legend image rather than guessing. As a starting point:

| Class | Suggested colour |
|---|---|
| 30–35° | yellow `#FFE600` |
| 35–40° | orange `#FF9A00` |
| 40–45° | red `#FF2A1A` |
| 45–50° | violet `#B040C0` |
| >50° | dark grey `#404040` |

Fragment shader sketch:
```glsl
float s = texture(uSlopeAspect, vUv).r * 255.0;
vec4 c = s < 30. ? vec4(0) : s < 35. ? Y : s < 40. ? O : s < 45. ? R : s < 50. ? V : G;
color.rgb = mix(color.rgb, c.rgb, c.a * uSlopeOpacity);   // ~0.55 opacity keeps imagery readable
```

## 2. Avalanche bulletin (SLF, CAAML v6)
**Endpoints** (OpenAPI page at `https://aws.slf.ch/api/bulletin/caaml`):
- `GET https://aws.slf.ch/api/bulletin/caaml/{lang}/geojson`: current bulletin as a GeoJSON FeatureCollection (tested; `lang` = de|fr|it|en).
- Versioned: `/api/bulletin/caaml/v5/{lang}/geojson`, `/v4/{lang}/json`, `/v4/{lang}/geojson`. Lists: `/api/bulletin-list/caaml/v4/{lang}/json?limit=&offset=`.
- Query `?activeAt=2026-12-20T08:00:00+01:00` returns the bulletin valid at that time, useful for demo replays.
- Prepared PDFs and maps: `/api/bulletin/document/…`. The SLF data-service terms apply, so check attribution before a public release.

**Feature shape (observed):**
```json
{ "geometry": {"type":"Polygon", "coordinates":[[[lon,lat],...]]},
  "properties": {
    "regions":[{"regionID":"CH-4222","name":"Zermatt"}],
    "validTime":{"startTime":"2026-11-27T16:00:00Z","endTime":"2026-11-28T16:00:00Z"},
    "nextUpdate":"...", "fill":"#FF9900",
    "dangerRatings":[{"mainValue":"considerable","customData":{"CH":{"subdivision":"minus"}}}],
    "avalancheProblems":[{"problemType":"wind_slab","dangerRatingValue":"considerable",
        "elevation":{"lowerBound":"2400"},"aspects":["N","NE","E","W","NW"],
        "customData":{"CH":{"coreZoneText":"…(3-) in west to north to east facing aspects above 2400m."}}}]
  } }
```
- Regions touching the tile: **CH-4222 Zermatt**, CH-4221 Lower Visp valleys, CH-4223 Saas Fee, CH-4212 Turtmanntal. Clip to the tile, and note that the south of the tile is Italy, which has no SLF coverage.
- `mainValue` values: `low | moderate | considerable | high | very_high`. Also handle a missing `dangerRatings`, which some features have (no rating issued), and `elevation.upperBound` or `"treeline"`.
- The Swiss sub-levels (`subdivision`: minus/neutral/plus) render as "3−", "3", "3+".
- **Offline**: the app cannot fetch on the mountain. Cache the last bulletin with its download time. Always show "Issued … · valid until … (local time)", and show a strong stale state once `endTime` has passed. `get_avalanche_forecast` must read the cached copy and say how old it is.

**EAWS colours** (avalanches.org downloads): 1 Low `#CCFF66`, 2 Moderate `#FFFF00`, 3 Considerable `#FF9900`, 4 High `#FF0000`. **5 Very high is red with a black chequer pattern**; EAWS lists 4 and 5 under one red. Render it as a shader checker pattern. These match the `fill` values SLF returns.

**Rendering the regions:**
- Project the polygon vertices through WGS84 → LV95 → UV.
- Rasterise them once into a 1024² mask texture (canvas 2D: fill each region with its level index; R = level, G = region id).
- In the terrain shader, tint at 25–35 % opacity and draw borders with a derivative edge detector, or draw a draped `Line2` along the borders.
- Rasterising avoids z-fighting with large draped polygons.

**Critical aspects and elevations:**
- UI: the standard **aspect rose** (8 sectors N, NE…NW, filled where listed) next to an **elevation icon** (mountain silhouette shaded above or below the bound). The `coreZoneText` already contains the plain-language sentence.
- 3D: optional "bulletin core zone" highlight. In the shader, test `aspect ∈ problemAspects && height ≥ lowerBound && slope ≥ 30`, then hatch those pixels.
- Label it exactly: "Terrain matching the bulletin's core zone (aspects/elevations). Danger also exists outside it." Never invert it into "safe areas".

**Terrain classifications (optional):**
- SLF's **ATH** (avalanche terrain hazard) and **CAT** (classified avalanche terrain: release areas, remote-trigger potential, runout zones) maps (Harvey et al., ISSW 2018).
- **ATES** (Avalanche Canada; v2 2023): simple / challenging / complex.
- Only show them if you can license the data. Never compute your own ATES for a demo and present it as authoritative.

## 3. Elevation: hypsometric tint and contour lines
- Tint: `mix` a ramp by height (valley green-grey → rock → snow white), used for the `topo` mode when no raster map is loaded.
- Contours in the shader (WebGL2 has `fwidth` built in):
```glsl
float h = vHeight;                      // metres, from DEM
float f = h / uInterval;                // e.g. 20 m; index every 100 m
float d = abs(fract(f - 0.5) - 0.5) / fwidth(f);
float line = 1.0 - smoothstep(0.0, 1.2, d);           // ~1 px, resolution independent
float idx  = 1.0 - step(0.5, abs(mod(floor(f + 0.5), 5.0)));  // thicker every 5th
color.rgb = mix(color.rgb, uContourCol, line * (0.35 + 0.35*idx));
```
- Use `vHeight` from the DEM (a varying from the vertex stage, or a sample of the height texture for per-pixel accuracy). Fade the contours out with camera distance to avoid moiré.

## 4. GPS → scene coordinates
**WGS84 → LV95** (swisstopo approximate formulas, Dec 2016, accuracy better than 1 m in Switzerland):
```
φ' = (φ_arcsec − 169028.66) / 10000      λ' = (λ_arcsec − 26782.5) / 10000
E = 2600072.37 + 211455.93λ' − 10938.51λ'φ' − 0.36λ'φ'² − 44.54λ'³
N = 1200147.07 + 308807.95φ' + 3745.25λ'² + 76.63φ'² − 194.56λ'²φ' + 119.79φ'³
```
**LV95 → WGS84** (for `fly_to` names stored in LV95, and for the report):
```
y' = (E − 2600000)/1e6   x' = (N − 1200000)/1e6
λ' = 2.6779094 + 4.728982y' + 0.791484y'x' + 0.1306y'x'² − 0.0436y'³
φ' = 16.9023892 + 3.238272x' − 0.270978y'² − 0.002528x'² − 0.0447y'²x' − 0.0140x'³
λ° = λ'·100/36   φ° = φ'·100/36
```
Check values (computed with the formula): Matterhorn summit 2617027/1091670, Hörnlihütte 2618167/1092353, Klein Matterhorn 2622576/1087457, Breithorn W 2623954/1087772, Zermatt village 2624043/1096620. All are inside the tile.

**Grid and scene:**
```
col = (E − 2614000)/10      row = (1100000 − N)/10      // 0..1400
x = E − 2621000             z = −(N − 1093000)          // tile centre at origin, north = −z
y = bilinear(DEM, col, row) · exaggeration
```
- Use the **DEM height**, not GPS altitude (barometric/GPS altitude errors are 10–30 m). Keep GPS altitude only for the emergency report.
- Outside the tile: clamp the marker to the edge, show an arrow and the distance, and tell the user the 3D view does not cover their position.

**Marker:**
- A screen-space `Sprite` (`sizeAttenuation: false`) dot with a white ring and an outer pulse (scale 1→2.2, alpha 0.6→0, 1.6 s; static under Reduce Motion).
- Heading cone from `CLHeading`, widened by `headingAccuracy`.
- The **accuracy circle** belongs in the terrain shader: uniforms `uGps` (xz) and `uAcc` (m). `a = smoothstep(uAcc, uAcc−3., distance(vWorld.xz, uGps))` gives a soft fill and a 1 px rim. It hugs ridges perfectly with no geometry.
- When the fix is old (more than 30 s), grey the marker and show its age.

## 5. Route lines draped on terrain
**Prep** (build time or on load):
1. GPX/GeoJSON in WGS84 → LV95 → resample every 5 m along the line (Catmull-Rom first if it is sparse).
2. Take y from the DEM bilinearly, then add a lift of 1.5–4 m. A uniform can scale it with camera distance: `lift = clamp(dist·0.002, 1.5, 12)`.
3. Store the cumulative arc length per vertex (`aDist`) and the total length. Also store elevation per point for the profile chart.

**Draw passes:**
- **Main:** `Line2` / `LineMaterial`, `linewidth: 4–5` CSS px, `worldUnits: false`, `depthTest: true`, `polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4`, and `alphaToCoverage` for smooth edges. Line2 is built from triangles, so polygon offset applies.
- **X-ray:** the same geometry, `depthTest: false`, opacity 0.25, dashed. The route stays readable behind the Hörnli ridge or Breithorn shoulders.
- **Draped underlay:** a distance-field texture of the route rasterised at build time, sampled in the terrain shader as a soft dark halo plus a coloured core. It never floats, clips or z-fights, and it reads well from top-down.
- `TubeGeometry` (radius 2–3 m, about 8 radial segments) is the premium flythrough option because it catches light. It clips on sharp ridges with a 10 m DEM, so use a larger lift.

**Styling:**
- Done vs remaining: uniform `uProgress` in metres. The fragment colour is `aDist < uProgress ? doneColour (dim white 60 %) : routeColour`. Animate a short moving dash on the remaining part only when the app is idle.
- Progress = snap GPS to the nearest segment within 50 m; otherwise show "off route, N m". Do not move the progress pointer.
- Waypoints (huts, ski depot, Hörnlihütte 3260 m) and key points as billboards with a leader line to the ground. Show a summit marker with name and height ("Matterhorn 4478 m").
- Crux sections are styled from data (e.g. slope of the route segment ≥ 35° from the slope texture), labelled "steep segment", never "dangerous/safe".

## Sources
- SLF data service: https://slf.ch/en/services-and-products/slf-data-service ; OpenAPI and endpoints: https://aws.slf.ch/api/bulletin/caaml ; tested GeoJSON: https://aws.slf.ch/api/bulletin/caaml/en/geojson
- CAAML v6 overview (ISSW 2023): https://arc.lib.montana.edu/snow-science/item/3096 ; https://www.caaml.org
- SLF bulletin interpretation guide: https://www.slf.ch/files/user_upload/SLF/Lawinenbulletin_Schneesituation/Wissen_zum_Lawinenbulletin/Interpretationshilfe/Interpretationshilfe_EN.pdf
- EAWS colours/icons: https://www.avalanches.org/downloads/
- swisstopo slope classes layer: https://api3.geo.admin.ch/rest/services/api/MapServer/ch.swisstopo.hangneigung-ueber_30/legend?lang=en ; map: https://map.geo.admin.ch/?layers=ch.swisstopo.hangneigung-ueber_30 ; >50° class: https://www.swisstopo.admin.ch/en/new-slope-class ; dataset: https://opendata.swiss/en/dataset/hangneigungsklassen-ab-30-grad
- swisstopo approximate formulas: https://www.swisstopo.admin.ch/dam/en/sd-web/KLRCX9XIdXDu/ch1903wgs84-EN.pdf ; reference systems: https://www.swisstopo.admin.ch/dam/en/sd-web/c46Fz-MHIc3u/refsys-EN.pdf
- SLF avalanche terrain maps (ATH/CAT): https://slf.ch/en/news/new-maps-illuminate-avalanche-terrain ; Harvey et al. 2018: https://www.slf.ch/fileadmin/user_upload/WSL/Projekte/neue_karten_zeigen_lawinengelaende_99/Harvey_etal_AvalTerrainMaps_ISSW18_final.pdf
- ATES: Avalanche Canada, https://avalanche.ca/ (ATES pages and the v2 paper; URL not verified for the exact page)
- Horn's method as implemented by GDAL: https://gdal.org/programs/gdaldem.html
- three.js LineMaterial: https://threejs.org/docs/pages/LineMaterial.html
