# What was captured, and what the film changes (v7, both cuts)

- **Commit captured:** `a1a637d` (origin/main, 29 Nov 2026, merged into this lane). `terrain/` and `ios/` are unchanged on disk.
- **Everything on the map and in the phone is the real page** (`terrain/`, the same page the app embeds), drawn by
  itself: its daylight, its sky, its colours, its interface. v5's film light, mist, shadows and contour title are gone.
- **Two takes of the same run**, frame by frame on a clock the film owns, driven only by the page's own tool calls
  (`fly_to`, `set_layer`, `get_avalanche_forecast`, `show_route`, `trace_route`, `ui_action`, `assess_hazards`,
  `create_emergency_report`) and `summit.voice()` for the listening screen:
  - **wide**: the map alone (`?chrome=0`), 2560 x 1440, the film places the camera;
  - **phone**: the page as the app shows it, 402 x 874 pt at 3x (1206 x 2622), **its own interface and its own camera**.
- **Answer cards beside the phone** are crops of that same phone take, enlarged 1.3 to 1.5 times: nothing is retyped.
- **Not an iPhone.** The phone body, time, airplane symbol, battery and island are drawn by the film (they are iOS, not
  Summit). The page ran in headless Chromium on a Mac. No model ran: answers are the page's scripted results.
- **Bulletin:** SLF, issued Sat 28 Nov 2026 17:00, valid to Sun 29 Nov 17:00 (level 2, moderate), the newest one fetched
  with the repo's `data/fetch_slf.py`. After 17:00 today the page itself would mark it out of date.
- **Sample photo** in the photo check: the app's own `sample-crevasse.jpg`, Thomas Guthruf, CC BY-SA 4.0. The credit is the
  app's own line on that screen and is readable in the film.

## Film-only changes (capture/vite.config.mjs patches the build, never the repo)
1. The page's objects are put on `window.summit` so the film can place the wide take's camera.
2. The page draws at full resolution while moving and on every step of the film's clock (the phone saves pixels there).
No shader, light or colour is touched. Close-up photo tiles load by the page's own rule.

3. (v8) One line of the listening screen is hidden in the phone take: "on device · EN DE FR IT" (speech in is English
   only). Frames 640 to 904 of the 50 s phone take were captured again for it.

## Speed
Two cuts are captured separately (`footage/wide-50`, `phone-50`, `wide-30`, `phone-30`), each on its own timeline.
The 30 s cut uses v6's speeds (flight 1.9x, slope scan 3.2x, avalanche ring 2.2x, topo 1.6x, stored route 2.4x, route
search 9.5x).
The 50 s cut runs close to the app's own speed: flight, topo, ground view, photo check and emergency at real time,
avalanche ring 1.1x, stored route 1.2x, slope scan 1.6x. Only the route search is much quicker: 5.1x (8 s in the app). Interface transitions (sheets, fades) play at real speed. Every cell, count and line is the real search.

## Choices made because of how the page draws
- **The wide take is 2560 x 1440, scaled to 3840 in the master.** At 3840 the page's photo sharpening turns the
  shadowed north face black. The phone screen, type and architecture shot are native 4K.
- **The flight goes to Zermatt, not the Hörnli hut.** After `fly_to Hörnli hut` the page's own camera ends close to
  steep rock and the phone screen is almost black (same for the Monte Rosa hut). Worth a look before the live demo,
  whose first command is that one.
- **The wide camera stays 500 m or more above ground** outside the ground shot, and views the Matterhorn from the
  north: close to the ground and on faces turned from the page's sun, dark rock goes to black.
- The ground shot floats about 4 m over line 1 (the app stands at 1.7 m).
- **The phone's map is turned north up** (the page's own `northUp`, what a tap on the compass does) before the first
  command: from its default heading the page draws black wedges at the edge of its photo around Zermatt.
- **After the photo check the page works out the line around the hazard without replaying its search a second time**
  (the page's own reduced-motion path): the lines and the marked hazard are the same.
- In the end card the phone shows the page's opening view, a little closer (`ui.zoom`), flying home (`ui.home`).
- The search and scan read-outs are hidden in the wide take; they are in the phone.
