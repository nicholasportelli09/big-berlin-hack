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
| Bulletin dates reached the map page unescaped (XSS if SLF's answer were tampered with) | branch `lane/security-map`, not on `main` yet | attack runs before, not after, in Chrome; real bulletin page byte-identical |
| An unknown danger level could stop the map from starting | same branch | same test |

## Reviewed and accepted
- **Other `innerHTML` uses:** constants, numbers or escaped text; spoken text and model output are escaped. Not escaped
  but not reachable from outside: emergency counts, the camera photo URL, stored-route numbers, the pitch preview.
- **Requests in Python scripts and `geo.js` / `buildings.js`:** developer tools run by hand, or fixed file names.
- **File reads in build scripts:** fixed paths in this repo.
- **"Secrets" in `TASKS.md`, `VonageTests.swift`, `TavilyTests.swift`:** a file name and two made-up test values.

## Known limits
- No penetration test, and no independent audit of the Swift code.
- Download scripts follow redirects from the official servers they call.
