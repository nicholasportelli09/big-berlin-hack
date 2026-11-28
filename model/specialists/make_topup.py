"""Write the config for an aimed top-up: new values of a model's first mutator, weighted up (hackathon.md).

Run: python3 model/specialists/make_topup.py <name> <run>
Writes model/specialists/<name>/synthetic-data-generation-train/<run>/input/config.yaml with the model's
config from build.py, where the first mutator gets the TOPUP values (about 70% of the weight) on top of its
usual values. queue_gen.sh keeps an existing input/config.yaml and only sets the row count. No test row is
quoted in a value; the failure modes come from the error analysis in LOG.md.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

TOPUP = {
    "router": [
        "a message whose correct label is knowledge: an indirect complaint about a piece of gear that never asks a question (my crampon keeps slipping off, this rope is a mess)",
        "a message whose correct label is knowledge: a first-aid how-to, also when it starts with 'show me' or 'tell me' (show me how to splint a finger, tell me how to treat a blister)",
        "a message whose correct label is emergency, said with everyday words for a medical emergency (passed out, gone blue, shaking and jerking, collapsed)",
        "a message whose correct label is knowledge: the user asks which way they are facing or where they are, in German, French or Italian",
        "a message whose correct label is controller: the user asks where the steep or dangerous slopes are, which the slope layer shows",
    ],
    "controller": [
        "a request that names Rothorn or Rotenboden, two different places with similar names, to fly to, show or draw a route to",
        "a request for a camera view in everyday words (at eye level, straight from above, closer, further back), alone or after a place or a known route, so the view is its own set_view call",
        "one short sentence that switches one map layer off and another on, in the order said",
        "a request to bring the map back to the user or centre it on them, which is fly_to my_position alone",
    ],
    "emergency": [
        "an emergency where speech recognition misheard a key word (fall heard as full or fault, breathing heard as bleeding or breeding) and the meaning is still clear from the rest",
        "a medical emergency told in everyday or slang words (passed out, out cold, shaking and jerking, gone blue, not with it)",
        "someone hurt by a lightning strike, which is incident_type injury",
        "a very short, broken message of two to five words, as said in panic",
    ],
    "knowledge": [
        "a question about one specific mountain hazard, spread evenly over all the hazard values in the tool schema (not mostly snow bridges), described by its signs rather than its name",
        "a first-aid question about one specific condition or technique, spread evenly over all the condition values in the tool schema, described by symptoms or by the technique",
        "a broken, lost or failing piece of gear, spread evenly over all the item values in the tool schema (avalanche beacons and probes are avalanche_gear; an item not in the list is other), with the problem only when the user says it",
        "a question about what an alpine term, danger level, signal, rescue number or piece of safety equipment means, spread evenly over all the topic values in the tool schema",
        "a lookup question whose right value is easy to confuse with a neighbouring value (sprain or fracture, crevasse or snow_bridge, rockfall or loose_moraine, cold or hypothermia)",
    ],
}


TOPUP_2 = {
    "router": [
        "a message whose correct label is none: a general question no assistant handles, about food, fitness, gear to buy, the app itself or small talk (what should I eat before a hike, which jacket should I buy, what is your name)",
        "a message whose correct label is controller: the user asks to see where they are on the map, or to move the view closer or further away, also with extra words about what they cannot see",
        "one sentence with two map requests (fly somewhere and change the view, or switch two layers), which is the single label controller",
        "a message whose correct label is knowledge: the user describes their own mild symptoms or condition (low blood sugar, a headache, cold hands) and asks what to do",
    ],
}


TOPUP_VIA = {   # trace_route via / avoid (job description v3), with the cases the new fields must not steal
    "controller": [
        "a spoken request for a walking route to a place that goes through, via, over or past another named place, in any of the four languages, that calls trace_route with via",
        "a spoken request for a walking route to a place that must keep away from or not go through another named place, in any of the four languages, that calls trace_route with avoid",
        "a spoken request for a walking route with both a place to go through and a place to keep away from, or with via or avoid together with from, max_slope_deg or avoid_marked_hazards",
        "a spoken request for a walking route that avoids steep slopes or a hazard the user saw but names no place to go through or avoid, so trace_route has max_slope_deg or avoid_marked_hazards and no via or avoid (also German 'nicht über steile Hänge', Italian 'evitando i pendii ripidi', French 'en évitant les pentes raides')",
        "a spoken request in Italian that uses 'via' to mean way or road ('la via per', 'qual è la via'), so trace_route has no via",
        "a request for a path to the Monte Rosa hut or between Gornergrat and Riffelsee that names a place to go through or keep away from, which is trace_route, not show_route",
    ],
}


def main() -> int:
    name, run = sys.argv[1], sys.argv[2]
    mname, values, weights = build.FIRST[name]
    new = (TOPUP_VIA if "via" in run else TOPUP_2 if "topup-2" in run else TOPUP)[name]
    # about 70% of the weight on the new values, the rest on the usual mix
    build.FIRST[name] = (mname, new + values, [14] * len(new) + [max(1, w) for w in weights])
    d = HERE / name / "synthetic-data-generation-train" / run / "input"
    d.mkdir(parents=True, exist_ok=True)
    (d / "config.yaml").write_text(build.config_yaml(name))
    print(f"wrote {d / 'config.yaml'}: {len(new)} aimed values weighted 14 each, {len(values)} usual values")
    return 0


if __name__ == "__main__":
    sys.exit(main())
