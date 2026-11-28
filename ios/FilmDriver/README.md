# FilmDriver

Film plates of the team's app (Liquid Glass, `ios/Summit` on `main`) in the iPhone 16 Pro simulator, without adding
a test target to that project: a UI-test bundle drives `app.summit.alpine` by bundle id.

```sh
sh ios/FilmDriver/run.sh ~/summit-assets/film/ui-plates-glass ~/summit-assets/film/ui-plates/source/camera-feed.jpg
```

`run.sh` builds and installs the app from the `team-app` worktree (local branch `film-plates-glass`, which adds the
film-only `-film-camera-photo` and `-film-check-seconds`), sets the simulator to Schwarzsee, overrides the status bar
(16:47, no service, full battery) and restores it afterwards. The test walks home -> camera -> viewfinder -> shutter
-> checking -> result -> Show on map -> detour -> Routes pane in one take; each step's PNG comes from
`simctl io screenshot`, and `hero.mp4` from `simctl io recordVideo`. The team worktree's `terrain/dist` must exist
(built once with esbuild and three 0.187.0 / camera-controls 3.1.2).
