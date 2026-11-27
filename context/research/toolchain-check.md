# Toolchain check (2026-11-27, Wiktor's Mac)

TL;DR
- Xcode 27, Node 26 LTS, three 0.187, vite 8.4, @rive-app/canvas 2.55.1 and rive-ios 6.31.0 (SPM) were tested with a throwaway app, not Summit code.
- A Three.js page bundled into a SwiftUI app renders offline in WKWebView in the iOS 27 simulator (screenshot below). This needs two vite fixes, listed below.
- Rive works offline on the web only if its WASM is bundled; native RiveRuntime builds for the simulator.
- Signing for a physical iPhone works with Wiktor's free personal team (profiles expire after 7 days). No device install was done because no phone was connected.

![Three.js + Rive WASM in WKWebView, offline, iOS simulator](img/toolchain-sim.png)

## Results

| Item | Result |
|---|---|
| Node LTS (v26.13.1, SHA256 verified) | pass |
| Three.js + Vite build with relative paths | pass, after the fix below |
| Rive web build | pass (2.55.1) |
| Rive iOS: SPM resolve + simulator build | pass (rive-ios 6.31.0) |
| WKWebView `loadFileURL` of bundled `dist/`, simulator | pass |
| Device signing build (`generic/platform=iOS`) | pass |
| Install on a physical iPhone | not done: no device connected |

## Gotchas the team will hit

1. **Vite's default output does not run from `file://` in WKWebView.** The `<script type="module" crossorigin>` tag is blocked because of the null origin, so the page shows and the JS never runs. The fix is to build a classic IIFE bundle and rewrite the tag:

   ```js
   // vite.config.js
   import { defineConfig } from 'vite';
   const classicScript = () => ({
     name: 'classic-script', enforce: 'post',
     transformIndexHtml: (html) => html.replace(
       /<script type="module" crossorigin src="([^"]+)"><\/script>/,
       '<script defer src="$1"></script>'),
   });
   export default defineConfig({
     base: './',
     plugins: [classicScript()],
     build: { assetsInlineLimit: 0, modulePreload: false,
       rollupOptions: { output: { format: 'iife', inlineDynamicImports: true } } },
   });
   ```

   `fetch()` of local data files from `file://` is a separate risk; see `offline-3d-terrain.md`. Either embed the data or serve the bundle through a `WKURLSchemeHandler` (for example `summit://`), which avoids both problems.
2. **Rive web loads its WASM from the unpkg CDN by default**, which breaks offline. Bundle it:
   `import wasm from '@rive-app/canvas/rive.wasm?url'; RuntimeLoader.setWasmUrl(wasm)`. The WASM (2.3 MB) loaded from `file://` but took tens of seconds to report ready in the simulator. Consider native RiveRuntime in SwiftUI for UI motion instead of Rive inside the web view.
3. **The first SPM resolve and build of rive-ios is slow** (5+ minutes, about 1.2 GB of derived data). Do it once on good Wi-Fi before the event.
4. `RiveViewModel(fileName:)` with a missing `.riv` file causes a fatalError at launch. Bundle a real `.riv` first.
5. The iOS 27 simulator list changed, so the "iPhone 17 Pro" destination name may not exist. Use a UDID from `xcrun simctl list devices available`.
6. To bundle `dist/` into the app with xcodegen: `{ path: ../terrain/dist, type: folder, buildPhase: resources }`, then
   `webView.loadFileURL(dir.appendingPathComponent("index.html"), allowingReadAccessTo: dir)`.
   Set `webView.isInspectable = true` to use the Safari Web Inspector.

## Installing on a physical iPhone (free personal team)

1. Connect the iPhone by cable, unlock it, and tap Trust on the phone and on the Mac.
2. Turn on Settings > Privacy & Security > Developer Mode. The phone restarts.
3. Build with `-allowProvisioningUpdates` and automatic signing (team set in Xcode), then install and launch:
   `xcrun devicectl device install app --device <UDID> <App>.app`, then
   `xcrun devicectl device process launch --device <UDID> <bundle id>`.
4. On first launch, trust the developer profile in Settings > General > VPN & Device Management.
5. Free-team installs expire after 7 days. Reinstall from Xcode if the demo phone's build is older than that.
