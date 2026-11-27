# Camera animation driven by AI tool calls

## TL;DR
1. Use **camera-controls (yomotsu)** as the single owner of the camera. It provides damped, interruptible transitions (`setLookAt`, `fitToBox`, `fitToSphere`, `stop()`, Promise-returning moves, a `rest` event) and user gestures in one place. Write only the arc flight and the route flythrough yourself.
2. `fly_to` = interpolate the **target** along a straight line, and the **camera position** along the same line plus a parabolic altitude bump (`h·4t(1−t)`). Use ease-in-out over `clamp(0.9 + 0.35·log2(1 + km), 1.2, 3.5)` s.
3. **Every new command cancels the current one.** Keep a single `activeAnimation` token. A new tool call (or a user touch, `controlstart`) aborts it and starts from the camera's *current* pose, never from the old start.
4. Clamp the camera height every frame to `DEM(x,z) + clearance`, sampled from the CPU height array. Do this during tweens too, not only at rest.
5. Route flythrough = a smoothed centripetal Catmull-Rom spline over the route (lifted 60–150 m), arc-length parameterised. The camera sits behind the "carrot" and looks ahead 150–300 m, with eased speed and a lowered speed on steep or tight sections. Under Reduce Motion, use cross-fade cuts instead.

---

## 1. Architecture
```
window.summit.apply({name, arguments})
   └─ CameraDirector
        ├─ cancel(current)            // token++, controls.stop(), stop RAF tasks
        ├─ resolve target (place → LV95 → scene), mode → behaviour
        ├─ run: camera-controls transition | custom flight | flythrough
        └─ resolve Promise → postMessage({event:'camera_done', name})
```
- One "director" serialises everything. The model's tool calls, Swift buttons and user gestures all go through `cancel()`.
- Return a Promise from `apply()` so Swift's `callAsyncJavaScript` can await completion, for example to speak "Here is the Matterhorn" when the flight lands.
- Store the last pose so `webViewWebContentProcessDidTerminate` can restore it.

## 2. Library choice
| Option | Fit |
|---|---|
| **camera-controls** | Best fit. Orbit/dolly/truck gestures and programmatic transitions share one state, so the user grabbing the map mid-flight just works. `smoothTime` (default 0.25 s) sets the damping feel; `fitToBox(box, true, {paddingTop…})` gives route overview; `colliderMeshes` exist but cost 4 raycasts a frame, so use the heightmap clamp instead. Call `CameraControls.install({THREE})` before the constructor. |
| GSAP | Superb easing and timelines; `gsap.killTweensOf(obj)` gives interruptibility. Good for UI and overlay fades, and for the arc flight if you prefer it. Adds about 70 KB. |
| tween.js | Tiny, explicit `update(time)`; you hand-roll cancellation. Fine too. |
| Hand-rolled | Needed anyway for the arc and the spline flythrough. About 60 lines with a shared easing set. |

Recommendation: camera-controls for state and gestures, hand-rolled `flyArc()` and `flythrough()` that drive `controls.setLookAt(..., false)` each frame, and GSAP only for UI.

## 3. `fly_to(place)`: arc flight
Inputs: current camera `P0` and target `T0`; destination target `T1` (the place, at DEM height); destination camera `P1 = T1 + offset(heading, pitch ≈ 35–45°, distance by place type: summit 2.2 km, hut 1.2 km, valley 4 km)`.

```js
const d = P0.distanceTo(P1);
const dur = clamp(0.9 + 0.35*Math.log2(1 + d/1000), 1.2, 3.5);   // seconds
const bump = clamp(d*0.25, 150, 1800);                          // metres
function frame(t){              // t: 0..1 eased
  const e = easeInOutCubic(t);
  T.lerpVectors(T0, T1, easeInOutSine(t));                     // target leads slightly
  P.lerpVectors(P0, P1, e);  P.y += bump * 4*e*(1-e);
  P.y = Math.max(P.y, heightAt(P.x,P.z) + 60);                 // terrain clamp
  controls.setLookAt(P.x,P.y,P.z, T.x,T.y,T.z, false);
}
```
- **Why separate target and position easing?** Letting the look target lead slightly makes the camera "look first, then travel", which reads as intentional, like Google Earth.
- **Orientation:** with `setLookAt` you never handle quaternions directly. If you animate a free camera instead, compute `qEnd` with `Matrix4.lookAt` and use `q.slerpQuaternions(qStart, qEnd, e)`. Slerp keeps the angular speed constant and avoids the gimbal flips of Euler lerp.
- **Heading:** keep the user's current azimuth unless the place has a "hero" view (Matterhorn from the north-east, Hörnli side). Take the shortest angle difference: `((b − a + 540) % 360) − 180`.
- **Short hops** (under 300 m): skip the bump and use `controls.setLookAt(..., true)` with `smoothTime ≈ 0.4`.
- Very long hops do not happen in a 14 km tile, so the van Wijk & Nuij "smooth and efficient zooming" optimal path (used by d3-zoom and MapLibre `flyTo`) is optional. Its curve parameter ρ ≈ 1.42 is a good reference if you want the same feel.

## 4. Interruptibility
```js
let token = 0;
function start(fn){ const my = ++token; controls.stop(); return fn(() => my !== token); }
// inside RAF loops:  if (cancelled()) return resolve({interrupted:true});
controls.addEventListener('controlstart', () => token++);   // user touch wins
```
- Start each new animation from the **current** pose (read `controls.getPosition/getTarget`). Never start from the old animation's start or end, or the camera will jump.
- A queued second tool call in the same utterance ("fly to the Hörnli hut and show slope") runs in order: layers apply immediately, and camera calls replace one another.

## 5. Staying above terrain
- The CPU height array (`Uint16Array` from `offline-3d-terrain.md`) gives an O(1) bilinear `heightAt(x,z)`.
- Every frame (tweens, gestures, flythrough): `P.y = max(P.y, heightAt(P) + clearance)`.
- Also sample 2–3 points along the P→T ray, so a ridge between camera and target does not hide the subject. If one is blocked, raise P until clear.
- Clearance by mode: overview 800 m, orbit 80 m, first-person 1.7 m (eye height), flythrough 60 m minimum.
- Set `controls.minDistance`, `maxDistance` (about 25 km) and `maxPolarAngle` (about 85°) so the user cannot dive under the tile.

## 6. Mapping `set_view(mode)` to behaviour
| Mode | Behaviour |
|---|---|
| `overview` | `fitToBox(tileBox or activeRouteBox, true, padding)`, pitch about 50°, north-up azimuth. |
| `top_down` | Same target; `rotateTo(azimuth, 0.001, true)` (polar ≈ 0). Optionally switch to an orthographic camera for a "map" feel. Disable rotation gestures except twist. |
| `first_person` | Camera at `heightAt + 1.7 m` at GPS (or the current target). FOV 60–70°. Look direction = `CLHeading` or the route tangent. Touch = look around (`azimuth/polarRotateSpeed`); dolly disabled. Exit with "overview". |
| `follow_me` | Each GPS update: target = smoothed GPS (exponential smoothing `α = 1 − exp(−dt/0.8 s)`), camera trails 300–600 m behind the heading at 30–40° pitch. Ignore heading jitter under 5°. If the user pans, pause follow and show "Re-centre". |
| `zoom_in` / `zoom_out` | `controls.dolly(±distance·0.45, true)`, clamped by min/max distance. |
| `show_route(route)` | Overview framing of that route first (§7), then wait. A "fly the route" phrase triggers §8. |

## 7. Route overview framing
- Compute a `Box3` of the route's 3D points plus a 10 % margin (or a bounding sphere).
- Choose the azimuth perpendicular to the route's principal axis (PCA of the xz points), so the whole line is visible side-on rather than end-on. For the Hörnli ridge (SW–NE) this gives a view from the north-west or south-east. Prefer the side where the line is not occluded: raycast 10 samples and pick the azimuth with fewer hidden points.
- `controls.fitToBox(box, true, {paddingTop: 80, paddingBottom: 260 /* sheet */, paddingLeft: 24, paddingRight: 24})`. Account for the bottom sheet and the voice orb in the padding.

## 8. Cinematic route flythrough
1. **Path:** take the route points, decimate to about every 40 m, and lift them by `max(60, 0.15 × local relief)` m. Build `new THREE.CatmullRomCurve3(points, false, 'centripetal')`; centripetal avoids loops and cusps on switchbacks.
2. **Arc length:** `curve.getSpacedPoints(n)` or `curve.getPointAt(u)` gives uniform speed. Precompute the curvature per u.
3. **Camera rig:**
   - `carrot = curve.getPointAt(u)` (where the camera "is").
   - `look = curve.getPointAt(min(1, u + lookAhead/len))` with `lookAhead = 150–300 m`.
   - Offset the camera behind and above the carrot: `cam = carrot − tangent·120 + up·50 + side·30`, smoothed with critically damped springs (`smoothDamp`, the same idea as camera-controls) so turns ease in.
4. **Speed:**
   - Base about 120–200 m/s over the ground for a 60–90 s film of the Hörnli route; the user can say "faster/slower" to scale it ×0.5–×2.
   - Slow down by curvature and on steep segments: `v = base · lerp(1, 0.45, curvatureNorm)`.
   - Ease in over the first 3 s and ease out at the summit. End with a slow orbit of the summit marker (about 20°/s for 6 s), then `rest`.
5. **Progress coupling:** set the route's `uProgress` uniform to the flythrough's u so the line "draws" as you pass, which looks great. Restore the real GPS progress afterwards.
6. **Interrupt:** any tool call, tap or drag cancels via the token. Optionally offer "Resume flythrough" and keep `u`.
7. **Reduced motion** (`UIAccessibility.isReduceMotionEnabled`, passed from Swift, or `matchMedia('(prefers-reduced-motion: reduce)')`): replace arcs with a 250 ms cross-fade to the final pose. Replace the flythrough with 4–6 still "chapters" (start, hut, key section, summit) stepped by voice or tap. Disable marker pulses.

## 9. Feel and polish
- Ease library: `easeInOutCubic` for position, `easeInOutSine` for target, `easeOutQuint` for zooms.
- Keep the FOV fixed (50°) except in first-person, where you tween FOV with the transition to avoid a pop.
- Do not roll the camera; horizon stability matters in mountains.
- Frame budget: per-frame camera maths is trivial. The cost is rendering, so the render-on-demand loop must stay awake during every transition (wire it to camera-controls' `update()` returning `true`).

## Reference implementations
- camera-controls README and examples (fitToBox, path animation, collision): https://github.com/yomotsu/camera-controls
- three.js `CatmullRomCurve3` and the spline-extrusion camera example `webgl_geometry_extrude_splines` (camera rides a tube with look-ahead): https://threejs.org/examples/#webgl_geometry_extrude_splines
- MapLibre `flyTo` (van Wijk & Nuij curve, `curve: 1.42`): https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/#flyto
- Mapbox "fly along a route with free camera": https://docs.mapbox.com/mapbox-gl-js/example/free-camera-path/
- d3-zoom `interpolateZoom` (same smooth-zoom maths): https://d3js.org/d3-interpolate/zoom
- GSAP `killTweensOf`: https://gsap.com/docs/v3/GSAP/gsap.killTweensOf()
- tween.js: https://github.com/tweenjs/tween.js
- Strava Flyover (cinematic 3D route recap, inherited from FATMAP): https://9to5mac.com/2026/06/11/strava-expands-hiking-tools-with-better-maps-route-planning-and-trail-navigation/

## Sources
- https://github.com/yomotsu/camera-controls
- https://threejs.org/docs/#api/en/extras/curves/CatmullRomCurve3
- https://threejs.org/examples/#webgl_geometry_extrude_splines
- https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/#flyto
- van Wijk & Nuij, "Smooth and efficient zooming and panning" (IEEE InfoVis 2003): https://www.win.tue.nl/~vanwijk/zoompan.pdf
- https://docs.mapbox.com/mapbox-gl-js/example/free-camera-path/
- https://gsap.com/docs/v3/GSAP/gsap.killTweensOf()
- https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
- https://developer.apple.com/documentation/uikit/uiaccessibility/isreducemotionenabled
