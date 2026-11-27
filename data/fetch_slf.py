"""Download the current SLF avalanche bulletin + warning regions for offline use.

Run: python3 data/fetch_slf.py          (stdlib only; re-run Saturday morning and before the demo)
Writes terrain/public/data/{slf_bulletin.json, slf_bulletin.geojson, slf_regions.geojson, slf_zermatt.json}.
Licence: CC BY 4.0. The UI must show "Source: SLF" linking to www.slf.ch and the bulletin's validTime,
and mark it expired after validTime.endTime. SLF asks apps not to poll: fetch once, cache.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "terrain" / "public" / "data"
API = "https://aws.slf.ch/api"
# Matterhorn summit; SLF sector lookup returns the warning region for a point.
DEMO_POINT = (45.97639, 7.65861)


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "summit-hackathon-prototype"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    bulletin = json.loads(get(f"{API}/bulletin/caaml/en/json"))
    bulletin["fetched_at"] = fetched_at
    (OUT / "slf_bulletin.json").write_text(json.dumps(bulletin, ensure_ascii=False))
    (OUT / "slf_bulletin.geojson").write_bytes(get(f"{API}/bulletin/caaml/en/geojson"))
    (OUT / "slf_regions.geojson").write_bytes(get(f"{API}/warningregion/warnregionDefinition/current/geojson"))

    lat, lon = DEMO_POINT
    day = datetime.now(timezone.utc).date().isoformat()
    sector = json.loads(get(f"{API}/warningregion/sector/findByLocWGS84?lat={lat}&lon={lon}&date={day}"))
    sector_id = str(sector.get("sector_id", ""))

    # Pick the bulletin whose regions include the demo sector (region ids look like "CH-4222").
    match = next(
        (b for b in bulletin.get("bulletins", []) if any(r.get("regionID", "").endswith(sector_id) for r in b.get("regions", []))),
        None,
    )
    summary = {"fetched_at": fetched_at, "sector": sector, "bulletin": match}
    (OUT / "slf_zermatt.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))

    if match is None:
        print(f"WARNING: no bulletin covers sector {sector_id}; check slf_bulletin.json by hand", file=sys.stderr)
        return 1
    ratings = [d.get("mainValue") for d in match.get("dangerRatings", [])]
    problems = [p.get("problemType") for p in match.get("avalancheProblems", [])]
    print(f"sector {sector_id} {sector.get('sector_name')}: danger {ratings}, problems {problems}")
    print(f"valid {match.get('validTime')}; {len(bulletin.get('bulletins', []))} bulletins saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
