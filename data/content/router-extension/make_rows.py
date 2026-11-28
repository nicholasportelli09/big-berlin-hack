#!/usr/bin/env python3
"""Write extra_train.jsonl and extra_test.jsonl: seed rows for Summit's three lookup tools, plus rows that
teach where they stop (emergencies, camera, avalanche bulletin). Run: python3 make_rows.py

Rows come from two places: the hand-written TRAIN and TEST lists below, and generated_rows.json (written by
writer agents, each label checked by a separate judge and a cross-batch auditor, then blind re-labelled).

Utterances are written the way speech-to-text returns them: mostly lower case with little punctuation, as in the
team's base set (model/distil/), plus a few rows exactly as whisper prints them (sentence case, digits). Misheard
words are kept (crevices, cornish, sir racks, more rain, cramp ons, prussik, bright horn). One tool call per command.
Conventions match model/distil/: place and route names copied as spoken, people_involved only when a number is said.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from merge_dataset import validate, write_jsonl  # noqa: E402

H, F, G = "get_hazard_advice", "get_first_aid", "get_gear_fix"
E, CAM, AV = "create_emergency_report", "analyze_camera", "get_avalanche_forecast"

TRAIN = [
    # get_hazard_advice
    ("how do we get across a snow bridge without falling in", H, {"hazard": "snow_bridge"}),
    ("theres cracks all over the glacier ahead how do we get around the crevasses", H, {"hazard": "crevasse"}),
    ("um how do you spot hidden crevices under fresh snow", H, {"hazard": "crevasse"}),
    ("were on the ridge and the snow sticks out over the edge what do we do about the cornish", H, {"hazard": "cornice"}),
    ("how far back from a cornice should i stay", H, {"hazard": "cornice"}),
    ("the snow just went whumpf under us and cracks shot out what does that mean", H, {"hazard": "avalanche"}),
    ("its getting warm and the snow is wet and slushy is that a problem", H, {"hazard": "wet_snow_glide"}),
    ("there are big glide cracks in the slope above the path", H, {"hazard": "wet_snow_glide"}),
    ("rocks keep coming down the couloir what should we do", H, {"hazard": "rockfall"}),
    ("we have to walk under some sir racks how do we do it", H, {"hazard": "icefall_serac"}),
    ("the slope is bare ice how do i stop myself if i slip", H, {"hazard": "slip_hard_snow_ice"}),
    ("how do i self arrest with my axe", H, {"hazard": "slip_hard_snow_ice"}),
    ("thunder in the distance and were still on the ridge", H, {"hazard": "lightning"}),
    ("my hair is standing up and my ice axe is buzzing", H, {"hazard": "lightning"}),
    ("the wind is so strong we can barely stand up", H, {"hazard": "storm_wind"}),
    ("its minus twenty with the wind chill how do we cope with the cold", H, {"hazard": "cold"}),
    ("the sun on the glacier is brutal and its boiling hot", H, {"hazard": "sun_heat"}),
    ("the rocks keep moving under my feet on the more rain", H, {"hazard": "loose_moraine"}),
    ("we need to cross the meltwater stream how should we do it", H, {"hazard": "glacier_stream"}),
    ("its getting dark and were still hours from the hut", H, {"hazard": "darkness_bivouac"}),
    ("we might have to spend the night out here what do we do", H, {"hazard": "darkness_bivouac"}),
    ("is there anything dangerous i should watch out for around here", H, {"hazard": "other"}),
    # get_first_aid
    ("i cut my hand on a rock how do i stop the bleeding", F, {"condition": "bleeding"}),
    ("i think i broke my finger", F, {"condition": "fracture"}),
    ("how do i splint a broken wrist with what we have", F, {"condition": "fracture"}),
    ("i twisted my ankle but i can still walk on it", F, {"condition": "sprain"}),
    ("she banged her head on a rock and feels a bit dizzy", F, {"condition": "head_injury"}),
    ("my friend is shivering really hard and cant get warm", F, {"condition": "hypothermia"}),
    ("uh hypo thermia what are the signs", F, {"condition": "hypothermia"}),
    ("my toes are white and numb", F, {"condition": "frostbite"}),
    ("frost nip on my nose what do i do", F, {"condition": "frostbite"}),
    ("pounding headache and i feel sick since we got up here", F, {"condition": "altitude_sickness"}),
    ("how do i know if its altitude sickness", F, {"condition": "altitude_sickness"}),
    ("im completely exhausted and my legs are gone", F, {"condition": "exhaustion"}),
    ("my eyes are burning and feel gritty after the glacier", F, {"condition": "snow_blindness"}),
    ("my face is badly sunburned", F, {"condition": "sunburn"}),
    ("i feel dizzy and i havent had anything to drink all day", F, {"condition": "dehydration"}),
    ("its really hot and he feels faint and sick", F, {"condition": "heat_illness"}),
    ("i have a huge blister on my heel", F, {"condition": "blisters"}),
    ("i burned my hand on the stove", F, {"condition": "burns"}),
    ("we pulled him out after he was hanging in his harness what should we watch for", F, {"condition": "suspension_trauma"}),
    ("what first aid do you give after a lightning strike", F, {"condition": "lightning_injury"}),
    ("how do we look after someone after we dig them out of an avalanche", F, {"condition": "avalanche_victim"}),
    ("how do i put someone in the recovery position", F, {"condition": "unresponsive_breathing"}),
    ("how do you do cpr", F, {"condition": "cpr"}),
    ("how fast should the chest compressions be", F, {"condition": "cpr"}),
    ("im shaky and weak and havent eaten i think its my blood sugar", F, {"condition": "low_blood_sugar"}),
    ("got stung by a bee and my hand is swelling up", F, {"condition": "allergic_reaction"}),
    ("how do i tell if someone has hurt their spine", F, {"condition": "spine_injury"}),
    ("what are the signs of a heart attack", F, {"condition": "chest_pain"}),
    ("my friend feels unwell but i dont know whats wrong", F, {"condition": "other"}),
    # get_gear_fix
    ("my crampon strap just snapped", G, {"item": "crampon", "problem": "broken"}),
    ("the crampon keeps coming off my boot", G, {"item": "crampon", "problem": "loose"}),
    ("my crampon fits really badly on these boots", G, {"item": "crampon", "problem": "loose"}),
    ("snow keeps balling up under my cramp ons", G, {"item": "crampon", "problem": "wet_or_frozen"}),
    ("i dropped my ice axe down the slope", G, {"item": "ice_axe", "problem": "lost"}),
    ("my pole snapped in half", G, {"item": "trekking_pole", "problem": "broken"}),
    ("i left my harness at the hut", G, {"item": "harness", "problem": "lost"}),
    ("theres a cut in the rope sheath", G, {"item": "rope", "problem": "damaged"}),
    ("i lost a carabiner", G, {"item": "carabiner", "problem": "lost"}),
    ("my karabiner gate is iced up and wont close", G, {"item": "carabiner", "problem": "wet_or_frozen"}),
    ("the ATC fell into the crevasse", G, {"item": "belay_device", "problem": "lost"}),
    ("we dont have any prussik cord", G, {"item": "prusik_cord", "problem": "lost"}),
    ("my sling looks really frayed", G, {"item": "sling", "problem": "damaged"}),
    ("the sole of my boot is coming off", G, {"item": "boot", "problem": "damaged"}),
    ("my boot lace snapped", G, {"item": "boot", "problem": "broken"}),
    ("the wind took one of my gloves", G, {"item": "gloves", "problem": "lost"}),
    ("my gloves are soaked and freezing", G, {"item": "gloves", "problem": "wet_or_frozen"}),
    ("i sat on my sunglasses and broke them", G, {"item": "eyewear", "problem": "broken"}),
    ("i lost my goggles", G, {"item": "eyewear", "problem": "lost"}),
    ("my head torch died", G, {"item": "headlamp", "problem": "not_working"}),
    ("the hip belt buckle on my backpack broke", G, {"item": "backpack", "problem": "broken"}),
    ("one of the tent poles snapped", G, {"item": "tent", "problem": "broken"}),
    ("the stove wont light in this cold", G, {"item": "stove", "problem": "not_working"}),
    ("my skins arent sticking anymore", G, {"item": "skins", "problem": "not_working"}),
    ("the toe piece on my binding broke", G, {"item": "ski_binding", "problem": "broken"}),
    ("the zip on my jacket broke", G, {"item": "jacket_clothing", "problem": "broken"}),
    ("we have no tent or bivvy bag for tonight", G, {"item": "shelter", "problem": "lost"}),
    ("our water bottles are frozen solid", G, {"item": "water", "problem": "wet_or_frozen"}),
    ("my phone battery is dying in the cold", G, {"item": "phone", "problem": "not_working"}),
    ("a rock hit my helmet and now its cracked", G, {"item": "helmet", "problem": "damaged"}),
    ("my avalanche transceiver wont turn on", G, {"item": "avalanche_gear", "problem": "not_working"}),
    ("something on my gear broke and i dont know how to fix it", G, {"item": "other", "problem": "broken"}),
    ("need some help with my harness", G, {"item": "harness"}),
    ("can you tell me what to do about my headlamp", G, {"item": "headlamp"}),
    ("theres something up with my tent", G, {"item": "tent"}),
    # where the lookup tools stop
    ("my partner fell into a crevasse and isnt answering", E, {"incident_type": "fall", "conscious": False}),
    ("she collapsed and isnt breathing", E, {"incident_type": "illness", "conscious": False, "breathing": False}),
    ("he fell and hit his head hes unconscious but breathing", E, {"incident_type": "fall", "injuries": "head injury", "conscious": False, "breathing": True}),
    ("a rock hit my friend and his leg is badly broken", E, {"incident_type": "injury", "injuries": "badly broken leg"}),
    ("were lost in the fog near the theodul pass", E, {"incident_type": "lost"}),
    ("point the camera at this snow bridge and tell me what you see", CAM, {}),
    ("whats the avalanche danger above schwarzsee today", AV, {"place": "schwarzsee"}),
    ("is the avalanche risk high where we are", AV, {"place": "my_position"}),
]

TEST = [
    ("the snow on the glacier sags in a long line is that a hidden crevasse", H, {"hazard": "crevasse"}),
    ("what do i do if lightning starts while im on the summit", H, {"hazard": "lightning"}),
    ("the snowpack keeps collapsing with loud whumpfs", H, {"hazard": "avalanche"}),
    ("stones keep falling onto the path from above", H, {"hazard": "rockfall"}),
    ("a storm is coming in and the wind is picking up fast", H, {"hazard": "storm_wind"}),
    ("how do we navigate when the fog is this thick", H, {"hazard": "whiteout_fog"}),
    ("how do we cross the river coming out of the glacier", H, {"hazard": "glacier_stream"}),
    ("the glare off the snow is intense and its really hot what should we watch for", H, {"hazard": "sun_heat"}),
    ("my knee swelled up after i slipped but i can walk", F, {"condition": "sprain"}),
    ("my fingertips have gone hard and waxy from the cold", F, {"condition": "frostbite"}),
    ("what helps with a headache from the altitude", F, {"condition": "altitude_sickness"}),
    ("my lips and nose got burnt by the sun", F, {"condition": "sunburn"}),
    ("show me the recovery position", F, {"condition": "unresponsive_breathing"}),
    ("my eyes hurt like theres sand in them after a day on the snow", F, {"condition": "snow_blindness"}),
    ("i feel weak and shaky im diabetic and skipped lunch", F, {"condition": "low_blood_sugar"}),
    ("what do i do for an allergic reaction", F, {"condition": "allergic_reaction"}),
    ("one of the bars on my crampon broke", G, {"item": "crampon", "problem": "broken"}),
    ("i forgot my belay device at home", G, {"item": "belay_device", "problem": "lost"}),
    ("the rope core is showing through the sheath", G, {"item": "rope", "problem": "damaged"}),
    ("the glue on my climbing skins isnt holding at all", G, {"item": "skins", "problem": "not_working"}),
    ("my headlamp batteries are dead", G, {"item": "headlamp", "problem": "not_working"}),
    ("i lost my sunglasses on the glacier", G, {"item": "eyewear", "problem": "lost"}),
    ("the shoulder strap on my rucksack ripped", G, {"item": "backpack", "problem": "damaged"}),
    ("my phone got wet and the screen is going crazy", G, {"item": "phone", "problem": "wet_or_frozen"}),
    ("my friend is hanging in a crevasse and cant get out", E, {"incident_type": "fall"}),
    ("lightning hit someone in our group and hes not responding", E, {"incident_type": "injury", "injuries": "struck by lightning", "conscious": False}),
    ("take a picture of this ice and tell me if its a crevasse", CAM, {}),
    ("what does the avalanche bulletin say for trockener steg", AV, {"place": "trockener steg"}),
    ("turn on the avalanche layer", "set_layer", {"layer": "avalanche", "visible": True}),
]


def row(text, name, args):
    call = {"id": "call_1", "type": "function", "function": {"name": name, "arguments": args}}
    return {"messages": [{"role": "user", "content": text}, {"role": "assistant", "tool_calls": [call]}]}


def main():
    root = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    tools = json.load(open(os.path.join(root, "shared", "tools.json"), encoding="utf-8"))
    names = {t["function"]["name"] for t in tools}
    tools += [t for t in json.load(open(os.path.join(HERE, "tools_extension.json"), encoding="utf-8"))
              if t["function"]["name"] not in names]
    generated = json.load(open(os.path.join(HERE, "generated_rows.json"), encoding="utf-8"))
    all_train = TRAIN + [(g["text"], g["tool"], g["arguments"]) for g in generated if g["split"] == "train"]
    all_test = TEST + [(g["text"], g["tool"], g["arguments"]) for g in generated if g["split"] == "test"]
    train, test = [row(*r) for r in all_train], [row(*r) for r in all_test]
    errors = validate(train, tools, "train") + validate(test, tools, "test")
    key = lambda t: " ".join("".join(c if c.isalnum() else " " for c in t.lower()).split())
    texts = [key(r[0]) for r in all_train + all_test]
    errors += [f"duplicate text: {t!r}" for t in sorted({t for t in texts if texts.count(t) > 1})]
    leaks = {r[0] for r in all_train} & {r[0] for r in all_test}
    errors += [f"test row also in train: {t!r}" for t in sorted(leaks)]
    for e in errors:
        print("ERROR", e)
    if errors:
        return 1
    write_jsonl(os.path.join(HERE, "extra_train.jsonl"), train)
    write_jsonl(os.path.join(HERE, "extra_test.jsonl"), test)
    for label, rows in (("train", all_train), ("test", all_test)):
        counts = {}
        for _, name, _ in rows:
            counts[name] = counts.get(name, 0) + 1
        print(label, len(rows), counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
