# What was captured, and what the film changes

- **Commit captured:** `62b29f2` (origin/main, 28 Nov 2026). `terrain/` and `ios/` are unchanged on disk.
- **App screens:** Debug build in the iPhone 17 **simulator** (iOS 27.2), `-walk bulletin`, `-walk emergency`, home;
  native 1206 x 2622. Not run on an iPhone. Status bar set with `simctl status_bar` (9:41, no cellular, no wifi).
- **Listening screen:** the same screen on the real terrain page (402 x 874 pt, 4x), driven by `summit.voice()`, because
  the app's scripted pipeline has no "Fly to the Hörnli hut" sentence.
- **Map:** the real page in `?chrome=0`, driven by `window.summit.apply()` (`fly_to`, `set_layer`, `trace_route`,
  `select_route`, `ui_action start_route`), frame by frame on a controlled clock, 3840 x 2160.
- **Bulletin:** SLF, issued Sat 28 Nov 2026 17:00, valid to Sun 29 Nov 17:00, fetched with the repo's own
  `data/fetch_slf.py` into the untracked build output.

## Film-only changes (capture/vite.config.mjs patches the build, never the repo)
1. Camera placed by the film; full resolution while moving; all close-up tiles kept loaded.
2. Light: low dawn sun with shadows cast by the real heights, haze and mist. The page's own daylight returns at the end.
3. Title: the mesh's own contour function on black, ring from the summit; the word SUMMIT stands behind the terrain.
4. Layers are shaded by the relief and slightly thinner; contour lines fainter. Colours and areas are the app's.
5. Route search replayed about 5 times faster than in the app (all cells and counts are the real search).
6. The ground shot floats about 5 m over line 3 near the Hörnli hut; grass and stones are hidden. The app stands at 1.7 m.
7. The airplane symbol and Dynamic Island are drawn: the simulator has neither airplane mode nor (always) the island.
   The opening status bar is drawn: it is iOS, not Summit.
