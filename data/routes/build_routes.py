"""Build terrain/public/data/routes.geojson for the four route enum values in shared/tools.json.

Inputs (all in this folder):
  osm_lines.geojson   one LineString per route: OpenStreetMap paths with swissALTI3D heights (from lane/prep)
  route_facts.json    the facts the app shows and reads aloud, each with the pages they come from

Run from the repo root:  python3 data/routes/build_routes.py
Standard library only. Fails loudly if a name, place, coordinate or text rule is wrong.
"""
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "terrain" / "public" / "data"
OUT = DATA / "routes.geojson"

BANNED = re.compile(r"\b(safe|safely|safety|unsafe)\b", re.I)
HYSTERESIS_M = 3.0  # ignore height wiggles smaller than this when adding up ascent and descent


def load(path):
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"{path} is outside this repo")
    return json.loads(path.read_text(encoding="utf-8"))


def route_enum():
    tools = load(ROOT / "shared" / "tools.json")
    tools = tools if isinstance(tools, list) else tools.get("tools", tools)
    for t in tools:
        f = t.get("function", t)
        if f["name"] == "show_route":
            return f["parameters"]["properties"]["route"]["enum"]
    sys.exit("show_route not found in shared/tools.json")


def metres(a, b):
    """Horizontal distance in metres between two [lon, lat, ...] points (haversine)."""
    r = 6371008.8
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def climb(heights):
    """Total ascent and descent in metres, ignoring wiggles under HYSTERESIS_M."""
    up = down = 0.0
    ref = heights[0]
    for z in heights[1:]:
        if z > ref + HYSTERESIS_M:
            up += z - ref
            ref = z
        elif z < ref - HYSTERESIS_M:
            down += ref - z
            ref = z
    return up, down


def check_text(where, text, errors, max_words=None):
    if BANNED.search(text):
        errors.append(f"{where}: banned word in {text!r}")
    if max_words and len(text.split()) > max_words:
        errors.append(f"{where}: {len(text.split())} words, max {max_words}")


def main():
    lines = load(HERE / "osm_lines.geojson")
    facts = load(HERE / "route_facts.json")
    places = {p["name"]: p for p in load(DATA / "places.json")}
    terrain = load(DATA / "terrain.json")
    lon0, lat0, lon1, lat1 = terrain["bbox_wgs84"]
    enum = route_enum()
    errors = []

    geom = {f["properties"]["name"]: f for f in lines["features"]}
    if sorted(geom) != sorted(enum):
        errors.append(f"osm_lines.geojson names {sorted(geom)} != route enum {sorted(enum)}")
    if sorted(facts["routes"]) != sorted(enum):
        errors.append(f"route_facts.json names {sorted(facts['routes'])} != route enum {sorted(enum)}")

    features = []
    for name in enum:
        if name not in geom or name not in facts["routes"]:
            continue
        line = geom[name]
        fact = facts["routes"][name]
        coords = line["geometry"]["coordinates"]
        if any(not (lon0 <= c[0] <= lon1 and lat0 <= c[1] <= lat1) for c in coords):
            errors.append(f"{name}: a point lies outside the terrain box")
        for end, place in (("start", fact["from"]), ("end", fact["to"])):
            if place not in places:
                errors.append(f"{name}: {end} place {place!r} is not in places.json")
                continue
            p = places[place]
            c = coords[0] if end == "start" else coords[-1]
            d = metres(c, (p["lon"], p["lat"]))
            if d > 400:
                errors.append(f"{name}: line {end} is {d:.0f} m from {place}")
        for key in ("difficulty", "spoken_summary"):
            check_text(f"{name}.{key}", fact[key], errors, max_words=40 if key == "spoken_summary" else 16)
        for key in ("requires", "dangers"):
            for i, item in enumerate(fact.get(key, [])):
                check_text(f"{name}.{key}[{i}]", item, errors)
        for i, s in enumerate(fact["sources"]):
            missing = [k for k in ("title", "publisher", "url", "accessed") if not s.get(k)]
            if missing:
                errors.append(f"{name}.sources[{i}]: missing {missing}")

        length_m = sum(metres(coords[i], coords[i + 1]) for i in range(len(coords) - 1))
        up, down = climb([c[2] for c in coords])
        heights = [c[2] for c in coords]
        props = {
            "name": name,
            "length_km": round(length_m / 1000, 1),
            "ascent_m": int(round(up, -1)),
            "descent_m": int(round(down, -1)),
            "difficulty": fact["difficulty"],
            "spoken_summary": fact["spoken_summary"],
            "time": fact["time"],
            "requires": fact.get("requires", []),
            "dangers": fact.get("dangers", []),
            "hazard_ids": fact.get("hazard_ids", []),
            "from": fact["from"],
            "to": fact["to"],
            "start_elevation_m": int(round(heights[0])),
            "end_elevation_m": int(round(heights[-1])),
            "highest_m": int(round(max(heights))),
            "lowest_m": int(round(min(heights))),
            "aliases": fact.get("aliases", []),
            "sources": fact["sources"],
            "osm_way_ids": line["properties"]["osm_way_ids"],
            "gaps_bridged_m": line["properties"]["gaps_bridged_m"],
            "reviewed_by_expert": False,
        }
        features.append({"type": "Feature", "properties": props, "geometry": line["geometry"]})

    if errors:
        print("\n".join("ERROR " + e for e in errors))
        sys.exit(1)

    out = {
        "type": "FeatureCollection",
        "name": "Summit routes",
        "credit": lines["credit"],
        "note": facts["note"],
        "features": features,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        f.write('{"type":"FeatureCollection","name":' + json.dumps(out["name"]) + ',"credit":'
                + json.dumps(out["credit"], ensure_ascii=False) + ',"note":' + json.dumps(out["note"], ensure_ascii=False)
                + ',"features":[\n')
        f.write(",\n".join(json.dumps(ft, ensure_ascii=False, separators=(",", ":")) for ft in features))
        f.write("\n]}\n")
    load(OUT)  # re-parse to be sure the hand-joined JSON is valid
    for ft in features:
        p = ft["properties"]
        print(f"OK {p['name']}: {p['length_km']} km, up {p['ascent_m']} m, down {p['descent_m']} m, "
              f"{p['start_elevation_m']} to {p['end_elevation_m']} m, {len(ft['geometry']['coordinates'])} points")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
