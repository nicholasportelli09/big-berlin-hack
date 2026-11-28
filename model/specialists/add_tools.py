"""Add the two tools of the router + specialists architecture to shared/tools.json (idempotent).

trace_route (Controller SLM): draw a new walking route; the app computes the path on the terrain.
assess_hazards (Vision SLM interpreter): what a photo description shows and what to do; the app reads the
stored hazard card from data/content/hazards/hazards.json and draws the reroute. See context/ARCHITECTURE.md.
Run: python3 model/specialists/add_tools.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "shared" / "tools.json"
tools = json.loads(PATH.read_text())
by_name = {t["function"]["name"]: t for t in tools}
places = by_name["fly_to"]["function"]["parameters"]["properties"]["place"]["enum"]
named_places = [p for p in places if p != "my_position"]

TRACE_ROUTE = {
    "type": "function",
    "function": {
        "name": "trace_route",
        "description": (
            "Draw a new walking route on the 3D map to a named place. The app computes the path over the terrain: "
            "it keeps to slopes at or below max_slope_deg when given, and goes around the hazards marked on the map "
            "when avoid_marked_hazards is true. The four known routes are show_route, not this."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "enum": named_places, "description": "Where the route ends."},
                "from": {
                    "type": "string",
                    "enum": places,
                    "default": "my_position",
                    "description": "Where the route starts; leave it out when it starts where the user is.",
                },
                "avoid_marked_hazards": {
                    "type": "boolean",
                    "default": False,
                    "description": "true when the user asks to go around a hazard or the danger seen in a photo.",
                },
                "max_slope_deg": {
                    "type": "integer",
                    "enum": [25, 30, 35],
                    "description": "Only when the user asks to avoid steep slopes: 30 unless they name 25 or 35 degrees.",
                },
            },
            "required": ["to"],
        },
    },
}

HAZARDS = ["crevasse", "cornice", "icefall_serac", "avalanche", "rockfall", "wet_snow_glide", "loose_moraine",
           "glacier_stream", "whiteout_fog", "slip_hard_snow_ice", "other", "none"]
ASSESS_HAZARDS = {
    "type": "function",
    "function": {
        "name": "assess_hazards",
        "description": (
            "Say what a photo description shows: the main possible hazard, how much it matters, and what to do. "
            "Possible hazards only: never call anything safe. The app reads the stored hazard card for the hazard "
            "aloud, marks it on the map ahead of the user, and draws the new route."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "hazard": {
                    "type": "string",
                    "enum": HAZARDS,
                    "description": "The main possible hazard the description shows (ids of data/content/hazards/hazards.json); none when it shows none.",
                },
                "level": {
                    "type": "string",
                    "enum": ["none_seen", "caution", "avoid"],
                    "description": "none_seen: no hazard in the description (never an all-clear); caution: possible hazard to pass with care; avoid: do not go there.",
                },
                "action": {
                    "type": "string",
                    "enum": ["continue_with_care", "go_around", "turn_back", "wait"],
                },
                "reroute_to": {
                    "type": "string",
                    "enum": named_places,
                    "description": "Only with go_around or turn_back: the user's goal, or the place they came from when turning back, as given in the context.",
                },
            },
            "required": ["hazard", "level", "action"],
        },
    },
}

for tool in (TRACE_ROUTE, ASSESS_HAZARDS):
    name = tool["function"]["name"]
    if name in by_name:
        tools[[t["function"]["name"] for t in tools].index(name)] = tool
    else:
        tools.append(tool)
PATH.write_text(json.dumps(tools, indent=2, ensure_ascii=False) + "\n")
print(f"{PATH}: {len(tools)} tools: {', '.join(t['function']['name'] for t in tools)}")
