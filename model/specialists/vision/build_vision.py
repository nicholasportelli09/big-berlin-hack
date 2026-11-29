"""Build the vision interpreter Dataset (assess_hazards): text in, one call out. The describer is used as is.

Input (one user message, built by the app the same way):
  said: <transcript>
  photo: <describer output, shared/prompts/vision_describer.txt>
  near: <place>; goal: <place or none>; came from: <place or none>
  avalanche danger today: <1-5>
Test set: the 25 labelled hazard photos (lane/content, Wikimedia Commons) described by the Qwen3.5-0.8B describer
(descriptions_D_structured.jsonl, the prompt in shared/prompts/vision_describer.txt), each in two contexts (a goal
-> go_around; no goal -> turn_back). Their hazard label is the photo's TRUE class, so the score measures the whole
camera path, describer included (group real_photo). Train seeds: descriptions written by hand in the describer's
format (no test photo used). Run: python3 model/specialists/vision/build_vision.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build  # noqa: E402

TOOL = build.TOOLS["assess_hazards"]
CLASS = {"crevasse": "crevasse", "serac_icefall": "icefall_serac", "cornice": "cornice", "avalanche_debris": "avalanche",
         "rockfall": "rockfall", "glacier_stream": "glacier_stream", "whiteout_fog": "whiteout_fog",
         "loose_moraine": "loose_moraine", "wet_snow_glide": "wet_snow_glide", "slip_hard_snow_ice": "slip_hard_snow_ice",
         "none": "none"}   # photo class (data manifests) -> assess_hazards hazard; "none" = no hazard in view
AVOID = {"crevasse", "cornice", "icefall_serac", "avalanche", "rockfall"}

TASK = (
    "You are the hazard interpreter of SUMMIT, an offline voice assistant for the Zermatt / Matterhorn mountains. "
    "You get what the user said (a speech-recognition transcript in English, German, French or Italian), a short "
    "description of the photo they just took, written by a small vision model (ground, shapes, people; it can be "
    "vague or wrong), the place they are near, their goal, the place they came from, and today's avalanche danger "
    "level. Answer with exactly one assess_hazards call and nothing else. Rules: (1) hazard is the main possible "
    "hazard the description shows, from these signs: crevasse = a crack, slot, gap, hole or dark line in snow or "
    "ice; cornice = an overhanging lip, curl or ledge of snow on a ridge or edge; icefall_serac = a wall, tower, "
    "cliff or jumble of ice blocks; avalanche = piled or broken snow, snow blocks or a fan of debris below a "
    "slope, or a fresh slide; rockfall = fallen rocks or stones on snow or a path, or a loose rocky face above; "
    "wet_snow_glide = cracks opening in a snow slab on grass or smooth rock; loose_moraine = slopes of loose "
    "gravel or rubble; glacier_stream = water running on or through ice; whiteout_fog = fog or cloud with no "
    "horizon; slip_hard_snow_ice = a steep, hard, shiny snow or ice slope; other = another danger; none = nothing "
    "that looks dangerous. When several are named, take the first one in the shapes line. (2) level is avoid for "
    "crevasse, cornice, icefall_serac, avalanche and rockfall, caution for the other hazards, and none_seen when "
    "hazard is none (never an all-clear). (3) action: with level avoid and a goal, go_around with reroute_to the "
    "goal. With level avoid and goal none, turn_back (never go_around), with reroute_to the place they came from "
    "when one is given. An avalanche when today's danger is 4 or 5 is always turn_back. whiteout_fog is wait. "
    "caution and none_seen are continue_with_care, with no reroute_to. "
    "(4) reroute_to only with go_around or turn_back, and only a place given in the message. Every value is the "
    "English enum value. Answer with the tool call only."
)
GENERATE = (
    "Each example is one user message in exactly this format, four lines: 'said: ...', 'photo: ground: ... | "
    "shapes: ... | people: ...', 'near: <place>; goal: <place or none>; came from: <place or none>', 'avalanche "
    "danger today: <1 to 5>'. Places in the near, goal and came from lines are written exactly as in the tool's "
    "reroute_to list, in English, whatever language the 'said' line is in. The photo line is written the way a "
    "small vision model writes: short, sometimes vague or mixing several shapes. The assistant turn is exactly "
    "one assess_hazards call and no text."
)
VALIDATE = (
    "Work out the correct assess_hazards call yourself from the task description, then compare. Reject the example "
    "if: (1) hazard differs from yours, or does not follow the first shape named; (2) level does not follow rule "
    "2; (3) action or reroute_to does not follow rule 3 and the goal / came-from / danger lines; (4) reroute_to "
    "names a place that is not in the message; (5) the user message is not in the four-line format; (6) there is "
    "not exactly one call, or there is text. Otherwise accept."
)


def ctx(near: str, goal: str | None, came: str | None, danger: int) -> str:
    return f"near: {near}; goal: {goal or 'none'}; came from: {came or 'none'}\navalanche danger today: {danger}"


def answer(hazard: str, goal: str | None, came: str | None, danger: int) -> dict:
    if hazard == "none":
        return {"hazard": "none", "level": "none_seen", "action": "continue_with_care"}
    if hazard in AVOID:
        if hazard == "avalanche" and danger >= 4:
            a = {"hazard": hazard, "level": "avoid", "action": "turn_back"}
            return a | ({"reroute_to": came} if came else {})
        if goal:
            return {"hazard": hazard, "level": "avoid", "action": "go_around", "reroute_to": goal}
        a = {"hazard": hazard, "level": "avoid", "action": "turn_back"}
        return a | ({"reroute_to": came} if came else {})
    if hazard == "whiteout_fog":
        return {"hazard": hazard, "level": "caution", "action": "wait"}
    return {"hazard": hazard, "level": "caution", "action": "continue_with_care"}


def row(said: str, photo: str, near: str, goal, came, danger: int, hazard: str) -> dict:
    user = f"said: {said}\nphoto: {photo}\n{ctx(near, goal, came, danger)}"
    call = {"name": "assess_hazards", "arguments": answer(hazard, goal, came, danger)}
    return {"messages": [{"role": "user", "content": user},
                         {"role": "assistant", "tool_calls": [{"id": "call_1", "type": "function", "function": call}]}],
            "tools": [TOOL]}


# Train seeds: written by hand in the describer's style; none of the 25 test photos was used.
SEEDS = [
    ("is it ok to cross here", "ground: snow on a glacier | shapes: a dark line across the snow, a narrow slot | people: none", "Gandegg hut", "Breithorn", "Trockener Steg", 3, "crevasse"),
    ("check this", "ground: ice and snow | shapes: a deep crack with blue ice inside | people: none", "Theodul pass", None, "Gandegg hut", 2, "crevasse"),
    ("what's that on the ridge", "ground: snow | shapes: an overhanging lip of snow on the ridge | people: none", "Hörnli hut", "Matterhorn", "Schwarzsee", 3, "cornice"),
    ("können wir da lang", "ground: snow | shapes: a curl of snow hanging over the edge | people: one person", "Klein Matterhorn", None, "Trockener Steg", 2, "cornice"),
    ("is this the icefall", "ground: ice | shapes: a wall of ice blocks, towers of ice | people: none", "Monte Rosa hut", "Monte Rosa hut", "Rotenboden", 3, "icefall_serac"),
    ("on passe sous ça", "ground: glacier ice | shapes: a cliff of ice above the path | people: two people", "Furggsattel", None, "Schwarzsee", 2, "icefall_serac"),
    ("what happened to this slope", "ground: snow | shapes: a pile of broken snow below a slope, snow blocks | people: none", "Riffelberg", "Gornergrat", "Riffelsee", 3, "avalanche"),
    ("fresh slide over there", "ground: snow | shapes: a fan of debris below the gully | people: none", "Schwarzsee", "Hörnli hut", "Furi", 4, "avalanche"),
    ("ist das gefährlich", "ground: snow and rock | shapes: fallen rocks on the snow, a loose rocky face above | people: none", "Hörnli hut", "Matterhorn", "Schwarzsee", 2, "rockfall"),
    ("stones on the path", "ground: path and rock | shapes: stones lying on the path | people: none", "Furi", None, "Zermatt", 1, "rockfall"),
    ("look at these cracks in the grass slope", "ground: snow on grass | shapes: cracks opening in the snow slab | people: none", "Furi", "Schwarzsee", "Zermatt", 2, "wet_snow_glide"),
    ("can we go down this", "ground: gravel | shapes: a slope of loose rubble | people: none", "Gandegg hut", "Trockener Steg", "Theodul pass", 1, "loose_moraine"),
    ("water on the glacier", "ground: ice | shapes: water running in a channel on the ice | people: none", "Gornergrat", "Monte Rosa hut", "Rotenboden", 2, "glacier_stream"),
    ("i can't see anything", "ground: snow | shapes: fog, no horizon | people: none", "Theodul pass", "Klein Matterhorn", "Trockener Steg", 2, "whiteout_fog"),
    ("è scivoloso qui", "ground: ice | shapes: a steep, shiny ice slope | people: none", "Breithorn", None, "Klein Matterhorn", 2, "slip_hard_snow_ice"),
    ("anything to worry about", "ground: grass and path | shapes: none | people: three people", "Riffelsee", "Gornergrat", "Rotenboden", 2, "none"),
    ("scan ahead", "ground: snow | shapes: none | people: none", "Trockener Steg", "Theodul pass", "Furi", 3, "none"),
    ("what's this", "ground: snow on a glacier | shapes: an overhanging lip of snow, a dark line across the snow | people: none", "Breithorn", "Klein Matterhorn", None, 3, "cornice"),
    ("check the slope above us", "ground: snow | shapes: a pile of broken snow below a slope | people: none", "Hörnli hut", "Matterhorn", "Schwarzsee", 5, "avalanche"),
    ("so many people up there", "ground: snow | shapes: a line of people on a ridge | people: six people", "Breithorn", "Breithorn", "Klein Matterhorn", 2, "none"),
]

SAID = ["is it ok to go on here", "check this", "what do you see ahead", "should we cross this",
        "kannst du das prüfen", "c'est dangereux là", "è sicuro passare", "have a look at this"]
CONTEXTS = [("Hörnli hut", "Matterhorn", "Schwarzsee"), ("Gandegg hut", "Breithorn", "Trockener Steg"),
            ("Monte Rosa hut", "Monte Rosa hut", "Rotenboden"), ("Theodul pass", "Klein Matterhorn", "Trockener Steg"),
            ("Riffelberg", "Gornergrat", "Riffelsee")]


def real_rows(descs: list[dict]) -> list[dict]:
    """The camera-path test rows: each described photo in two contexts (a goal -> go_around; no goal -> turn_back),
    labelled with the photo's TRUE class. The photo line is built as the app does it (Vision.swift photoLine)."""
    test = []
    for i, d in enumerate(descs):
        photo = " | ".join(x.strip() for x in d["description"].splitlines() if x.strip()) or "none"
        near, goal, came = CONTEXTS[i % len(CONTEXTS)]
        test.append(row(SAID[i % len(SAID)], photo, near, goal, came, 3, CLASS[d["class"]]))
        test.append(row(SAID[(i + 3) % len(SAID)], photo, near, None, came, 3, CLASS[d["class"]]))
    return test


def main() -> int:
    descs = [json.loads(l) for l in (HERE / "descriptions_D_structured.jsonl").open()]
    test = real_rows(descs)
    groups = ["real_photo"] * len(test)
    train = [row(*s) for s in SEEDS]
    out = HERE / "upload"
    out.mkdir(exist_ok=True)
    for name, rows in (("train", train), ("test", test)):
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    (out / "job_description.json").write_text(json.dumps(
        {"task_description": TASK, "tools": [TOOL], "synthetic_data_generation_instructions": GENERATE},
        indent=2, ensure_ascii=False) + "\n")
    mut = [("hazard", ["a photo description showing a crevasse", "a photo description showing a cornice",
                       "a photo description showing an ice wall or serac", "a photo description showing avalanche debris or a fresh slide",
                       "a photo description showing rockfall", "a photo description showing another hazard (glide cracks, loose moraine, a glacier stream, a whiteout, a steep icy slope)",
                       "a photo description showing nothing dangerous", "a vague photo description that names several shapes"],
            [3, 3, 2, 3, 2, 3, 2, 2]),
           ("context", ["a message with a goal", "a message with no goal but a place the user came from",
                        "a message where today's avalanche danger is 4 or 5", "a message where today's avalanche danger is 1 to 3"],
            [3, 2, 1, 3]),
           ("language",) + build.LANGUAGE]
    lines = ["# distil labs config for SUMMIT's vision interpreter (assess_hazards); built by vision/build_vision.py.",
             "base:", "  task: chat-completion", "  student_model_name: Qwen3.5-2B",
             "  teacher_model_name: zai.glm-5.3-low-thinking", "  llm_num_parallel_requests: 32",
             "tuning:", "  num_train_epochs: 3", "  per_device_train_batch_size: 4", "  gradient_accumulation_steps: 4",
             "  learning_rate: 0.0002", "evaluation:", "  llm_as_a_judge_model_name: zai.glm-5.3-low-thinking",
             "synthgen:", "  train_generation_target: 1500", "  max_tool_calls_per_turn: 1", "  mutators:"]
    for mname, values, weights in mut:
        lines += [f"  - name: {mname}", "    values:"] + [f"    - {json.dumps(v, ensure_ascii=False)}" for v in values]
        lines.append(f"    target_distribution: {json.dumps(weights)}")
    lines.append(f"  validation_instructions: {json.dumps(VALIDATE, ensure_ascii=False)}")
    (out / "config.yaml").write_text("\n".join(lines) + "\n")
    full = out / "test_full.jsonl"   # 50 real-photo rows + the generated test rows (see LOG.md)
    if full.exists():
        real = {r["messages"][0]["content"] for r in test}
        groups = ["real_photo" if json.loads(l)["messages"][0]["content"] in real else "generated" for l in full.open()]
    (HERE / "test_groups.json").write_text(json.dumps(groups) + "\n")
    for r in train + test:
        errs = build.check_call(r["messages"][1]["tool_calls"][0]["function"])
        if errs:
            print(errs)
            return 1
    print(f"vision: {len(train)} train seeds, {len(test)} test rows ({len(descs)} photos x 2 contexts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
