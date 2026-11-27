"""Seed data for Summit's voice-command model (distil labs, chat-completion with tools).

One spoken command in -> exactly ONE tool call out, using the shared tool schema
(big-berlin-hack/shared/tools.json). Transcripts imitate speech-to-text output:
lower case, little punctuation, filler words and recognition errors.
Place and route names are passed through as spoken; the app fuzzy-matches them.

Run: python3 make_data.py [path/to/tools.json]  -> writes job_description.json,
config.yaml, train.jsonl, test.jsonl next to this file.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "shared", "tools.json")
tools = json.load(open(TOOLS))

jd = {
    "task_description": (
        "You are the voice command router of Summit, a fully offline alpine assistant app for the "
        "Zermatt / Matterhorn region of the Swiss Alps. The input is a speech-to-text transcript of what "
        "a ski tourer or alpinist said: often lower case, unpunctuated, with filler words and recognition "
        "errors in place names. Respond with exactly one tool call that performs the request. Pass place "
        "and route names through as the user said them (the app fuzzy-matches them); use 'my_position' "
        "when the user means where they are now ('here', 'where I am', 'my location'). For emergencies "
        "always call create_emergency_report and fill only the fields the user actually stated."
    ),
    "tools": tools,
}

CONFIG = """base:
  task: chat-completion
  student_model_name: functiongemma-270m-it
  teacher_model_name: zai.glm-5.3-low-thinking
synthgen:
  max_tool_calls_per_turn: 1
"""


def call(name, **args):
    return (name, args)


def row(q, c):
    name, args = c
    return {"messages": [
        {"role": "user", "content": q},
        {"role": "assistant", "tool_calls": [
            {"id": "call_1", "type": "function", "function": {"name": name, "arguments": args}}]},
    ]}


fly = lambda p: call("fly_to", place=p)
layer = lambda l, v=True: call("set_layer", layer=l, visible=v)
view = lambda m: call("set_view", mode=m)
route = lambda r: call("show_route", route=r)
aval = lambda p: call("get_avalanche_forecast", place=p)
terr = lambda p: call("get_terrain_info", place=p)
cam = call("analyze_camera")


def sos(t, **kw):
    return call("create_emergency_report", incident_type=t, **kw)


ME = "my_position"

train = [
    # fly_to (14)
    ("fly to the matterhorn", fly("matterhorn")),
    ("take me to the hornli hut", fly("hornli hut")),
    ("show me zermatt", fly("zermatt")),
    ("go to gornergrat", fly("gornergrat")),
    ("um can you fly over to the breithorn", fly("breithorn")),
    ("where is the monte rosa hut show me", fly("monte rosa hut")),
    ("fly to klein matterhorn please", fly("klein matterhorn")),
    ("zoom over to schwarz see", fly("schwarz see")),
    ("go to the theodul pass", fly("theodul pass")),
    ("take me to riffel see", fly("riffel see")),
    ("center the map on me", fly(ME)),
    ("where am i show my position", fly(ME)),
    ("fly to the matter horn summit", fly("matter horn summit")),
    ("move the camera to the gandegg hut", fly("gandegg hut")),
    # set_layer (14)
    ("show me the slopes steeper than thirty degrees", layer("slope")),
    ("turn on slope angles", layer("slope")),
    ("hide the slope layer", layer("slope", False)),
    ("show avalanche danger on the map", layer("avalanche")),
    ("avalanche layer off", layer("avalanche", False)),
    ("show the routes", layer("routes")),
    ("hide all the trails", layer("routes", False)),
    ("switch to satellite", layer("satellite")),
    ("satellite view off", layer("satellite", False)),
    ("show the topo map", layer("topo")),
    ("i want the topographic map", layer("topo")),
    ("turn off the topo", layer("topo", False)),
    ("where is it too steep for skiing", layer("slope")),
    ("color the map by avalanche risk", layer("avalanche")),
    # set_view (10)
    ("zoom out", view("zoom_out")),
    ("zoom in a bit", view("zoom_in")),
    ("show me the whole area", view("overview")),
    ("look straight down", view("top_down")),
    ("bird's eye view", view("top_down")),
    ("first person view", view("first_person")),
    ("show it like i'm standing there", view("first_person")),
    ("follow me", view("follow_me")),
    ("track my position as i move", view("follow_me")),
    ("closer", view("zoom_in")),
    # show_route (8)
    ("show the hornli ridge route", route("hornli ridge")),
    ("show me the breithorn normal route", route("breithorn normal route")),
    ("how long is the trail to the monte rosa hut", route("trail to the monte rosa hut")),
    ("show the walk from gornergrat to riffelsee", route("gornergrat to riffelsee")),
    ("what's the route up the matterhorn", route("route up the matterhorn")),
    ("display our route for today the breithorn", route("breithorn")),
    ("how much ascent is the hornly ridge", route("hornly ridge")),
    ("highlight the monte rosa hut trail", route("monte rosa hut trail")),
    # get_avalanche_forecast (10)
    ("what's the avalanche danger here", aval(ME)),
    ("avalanche forecast for zermatt", aval("zermatt")),
    ("is there avalanche risk on the breithorn today", aval("breithorn")),
    ("what does the slf bulletin say for where i am", aval(ME)),
    ("avalanche level near the hornli hut", aval("hornli hut")),
    ("what aspects are critical today", aval(ME)),
    ("tell me the avalanche bulletin for gornergrat", aval("gornergrat")),
    ("danger level for the theodul pass", aval("theodul pass")),
    ("any avalanche problems around schwarzsee", aval("schwarzsee")),
    ("how dangerous is the snow here today", aval(ME)),
    # get_terrain_info (8)
    ("how steep is it here", terr(ME)),
    ("what's my altitude", terr(ME)),
    ("how high is the breithorn", terr("breithorn")),
    ("what's the slope angle at the theodul pass", terr("theodul pass")),
    ("which way does this slope face", terr(ME)),
    ("elevation of the hornli hut", terr("hornli hut")),
    ("how steep is the face below klein matterhorn", terr("klein matterhorn")),
    ("height of gornergrat", terr("gornergrat")),
    # analyze_camera (6)
    ("check this slope with the camera", cam),
    ("open the camera and look for hazards", cam),
    ("what dangers can you see ahead", cam),
    ("is there anything risky in front of us look", cam),
    ("scan the terrain with the camera", cam),
    ("look at this crevasse", cam),
    # create_emergency_report (10)
    ("emergency my friend fell he's conscious but his leg is broken we're two people",
     sos("fall", people_involved=2, injuries="broken leg", conscious=True)),
    ("help avalanche my partner is buried", sos("avalanche", people_involved=1)),
    ("we're lost and it's getting dark", sos("lost")),
    ("call rescue someone fell and isn't breathing",
     sos("fall", conscious=False, breathing=False)),
    ("my friend is sick altitude sickness she's vomiting", sos("illness", injuries="vomiting")),
    ("we're stuck on a ledge can't go up or down three of us", sos("stuck", people_involved=3)),
    ("storm coming in we need help getting off", sos("weather")),
    ("he cut his hand badly it's bleeding a lot", sos("injury", injuries="bad cut on hand, heavy bleeding")),
    ("sos", sos("other")),
    ("emergency she hit her head and isn't responding",
     sos("injury", injuries="head injury", conscious=False)),
]

test = [
    ("fly me to the hornli hut", fly("hornli hut")),
    ("go to zermatt village", fly("zermatt village")),
    ("take me to the monte rosa hutte", fly("monte rosa hutte")),
    ("show where i am", fly(ME)),
    ("fly over to the breit horn", fly("breit horn")),
    ("show slopes over thirty degrees", layer("slope")),
    ("hide avalanche colors", layer("avalanche", False)),
    ("satellite on", layer("satellite")),
    ("show hiking and ski routes", layer("routes")),
    ("switch to the topo map", layer("topo")),
    ("zoom way out", view("zoom_out")),
    ("top down please", view("top_down")),
    ("keep following me", view("follow_me")),
    ("give me the overview", view("overview")),
    ("show the breithorn route", route("breithorn route")),
    ("hornli ridge how long is it", route("hornli ridge")),
    ("route from gornergrat down to riffelsee", route("gornergrat down to riffelsee")),
    ("avalanche danger for the matterhorn", aval("matterhorn")),
    ("what's the avalanche situation where i'm standing", aval(ME)),
    ("bulletin for klein matterhorn", aval("klein matterhorn")),
    ("slope angle where i am", terr(ME)),
    ("how high is the matterhorn", terr("matterhorn")),
    ("altitude of schwarzsee", terr("schwarzsee")),
    ("use the camera to check for hazards", cam),
    ("what do you see on that slope", cam),
    ("emergency my friend broke his arm we are four",
     sos("injury", people_involved=4, injuries="broken arm")),
    ("avalanche came down two people missing", sos("avalanche", people_involved=2)),
    ("we lost the trail and can't find the way", sos("lost")),
    ("my partner collapsed he's breathing but not awake",
     sos("illness", conscious=False, breathing=True)),
    ("whiteout we can't see anything need rescue", sos("weather")),
]

if __name__ == "__main__":
    json.dump(jd, open(os.path.join(HERE, "job_description.json"), "w"), indent=2, ensure_ascii=False)
    open(os.path.join(HERE, "config.yaml"), "w").write(CONFIG)
    names = {t["function"]["name"] for t in tools}
    for name, data in (("train.jsonl", train), ("test.jsonl", test)):
        with open(os.path.join(HERE, name), "w") as f:
            for q, c in data:
                assert c[0] in names, c
                f.write(json.dumps(row(q, c), ensure_ascii=False) + "\n")
    trainq = {q for q, _ in train}
    assert not trainq & {q for q, _ in test}, "test overlaps train"
    print(len(train), len(test))
