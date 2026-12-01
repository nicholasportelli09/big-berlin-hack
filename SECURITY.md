# Security

What was checked on 29 Nov 2026, what was fixed and what is accepted. Aikido scanned the repo; Opengrep, OSV-Scanner
and Gitleaks were used to reproduce and check its findings.

## How SUMMIT limits exposure
- Models, map, speech and knowledge run on the phone. The network is used only for extras: newer avalanche bulletins,
  the Tavily briefing, Gradium's online voice.
- API keys come from the gitignored `.env.local` at build time. Keys shipped inside an app can be extracted from it, so
  this suits a demo build, not the App Store.
- The map page is served from the app bundle. The only files it takes from a download are the SLF bulletin files.

## Fixed
| Finding | Fix | Evidence |
|---|---|---|
| `sharp` 0.33.5, 3 high advisories (build tool, not in the app) | 0.35.5 | 0 known vulnerabilities; all 47 map PNGs decode identically |
| `assert` as a data check in `data/build_horizon.py` | explicit error | same stop on bad data, same result on good data |
| Bulletin dates reached the map page unescaped (XSS if SLF's answer were tampered with) | the map page escapes every inserted value | attack runs before, not after, in Chrome; 108 screen states identical. Not tested on an iPhone |
| An unknown danger level could stop the map from starting | unknown levels are ignored | the map starts in Chrome |
| Download scripts accepted any URL; `build_routes.py` any path | official hosts only, redirects included; only inside the repo | 229 real URLs give the same requests; `routes.geojson` unchanged |

| AI scan: `vision/build_split.py`, `model/tools/agent_loop.py`; SSRF in `fetch_photo10.py`, `fetch_trees.py` | checked names and paths; a person confirms sending; private file; official hosts only | same output on normal data, bad input refused |

## Still open
Aikido's AI scan (13:25) lists findings in app code that we did not change before the deadline and have not assessed yet:
`EmergencyTools.swift` (business logic, data authenticity), `AppAssets.swift` and the model store (file paths), `JSONValue.swift`
(resource use), `markers.js` (input validation), `main.js` (sent data), `trees.js` (requests; it loads fixed local files).

## Reviewed and accepted
- **Other requests in Python scripts:** developer tools run by hand, with fixed addresses.
- **File reads in build scripts:** paths in this repo or a folder the developer names.
- **"Secrets" in `TASKS.md`, `VonageTests.swift`, `TavilyTests.swift`:** a file name and two made-up test values.

## Aikido's list at 13:45 on 29 November (14 issues), one by one
Nothing in the app was changed for this list: the source on `main` should match the app that was tested. Assessed by reading the code.

| Finding | State |
|---|---|
| Access control, sensitive information: `model/tools/agent_loop.py` | fixed (sample script, not in the app): only offered tools, sending asks a person, state file readable by its owner only, local server only |
| Path traversal, input validation: `vision/build_split.py` | fixed: known classes, plain ids, no path outside its folder |
| Secrets: `TASKS.md`, `VonageTests.swift` | not secrets: a file name and a made-up test value; both reworded, the older text stays in git history |
| SSRF: `terrain/src/trees.js` | accepted: loads two fixed file names next to the page |
| SSRF: `fetch_photo10.py`, `fetch_trees.py` (14th entry: in the 13:25 list, below the part we copied at 13:45) | fixed: official hosts only |
| XSS: `terrain/src/ui/sheet.js` | fixed on `main` at 12:35: every inserted value is escaped |
| Path traversal: `ModelDownloader.swift`; file name: `AppAssets.swift` | accepted: used by the Mac build tool only; the paths come from the configuration in this repository. Open: refuse `..` in them |
| Sent data: `terrain/src/main.js` | open, browser preview only: in a frame the page posts its events to any parent. In the app they go to the app's own message handler |
| Input validation: `terrain/src/markers.js` | open: values come from tool calls checked against the schema and from the app's own buttons |
| Business logic, data authenticity: `EmergencyTools.swift`, `terrain/src/summit.js` | open: the report is filled from what was heard. It cannot send or call; a person checks it and taps |
| Resource use: `JSONValue.swift`, `PhotoUpload.swift` | open: no size or depth limit on JSON, or on a photo the user picks |

## Known limits
- No penetration test, and no independent audit of the Swift code.
- The submitted iPhone build may have been made before the map page change; the source here has it.
