#!/usr/bin/env python3
"""Check Summit's content packs against SCHEMA.md and the tool enums. Run from anywhere:
    python3 data/content/check_packs.py [CONTENT_DIR]      (default: this folder)
Errors: missing or extra ids, missing sources, the words safe/safely/safety in app text, phone numbers written as
numbers in a spoken_summary, faq items without q, a or sources, broken JSON.
Warnings: spoken summaries over 40 words or 2 sentences, step lists outside 3 to 7 items.
"""
import json
import os
import re
import sys

CODE = os.path.dirname(os.path.abspath(__file__))
HERE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else CODE
ROOT = os.path.abspath(os.path.join(CODE, "..", ".."))
BANNED = re.compile(r"\bsafe(ly|ty)?\b", re.I)
APP_TEXT = ("title", "spoken_summary", "steps", "do_not", "call_for_help_if", "turn_back_if", "uncertainty",
            "signs", "photo_cannot_show", "camera_signs", "improvise_with", "recognise", "where_when",
            "use", "common_mistakes", "headline", "key_facts")


def enum(tools, tool, param):
    for t in tools:
        if t["function"]["name"] == tool:
            return t["function"]["parameters"]["properties"][param]["enum"]
    return None


def load_tools():
    tools = json.load(open(os.path.join(ROOT, "shared", "tools.json"), encoding="utf-8"))
    names = {t["function"]["name"] for t in tools}
    ext = os.path.join(CODE, "router-extension", "tools_extension.json")
    tools += [t for t in json.load(open(ext, encoding="utf-8")) if t["function"]["name"] not in names]
    return tools


def texts(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from texts(x)
    elif isinstance(obj, dict):
        for x in obj.values():
            yield from texts(x)


def check_sources(where, sources, errors):
    if not sources:
        errors.append(f"{where}: no sources")
    for s in sources:
        if not str(s.get("url", "")).startswith("http"):
            errors.append(f"{where}: source without a URL: {s.get('title')}")


def check_faq(where, faq, errors):
    """Optional faq: [{q, a, sources}] for questions the spoken summary does not answer."""
    for i, item in enumerate(faq):
        here = f"{where}/faq[{i}]"
        if not item.get("q") or not item.get("a"):
            errors.append(f"{here}: needs q and a")
        for key in ("q", "a"):
            m = BANNED.search(str(item.get(key, "")))
            if m:
                errors.append(f"{here}: '{m.group(0)}' in {key}: {str(item[key])[:80]}")
        check_sources(here, item.get("sources") or [], errors)


def check_block(where, block, errors, warnings, need_sources=True):
    for key in APP_TEXT:
        for text in texts(block.get(key, [])):
            if BANNED.search(text):
                errors.append(f"{where}: '{BANNED.search(text).group(0)}' in {key}: {text[:80]}")
    check_faq(where, block.get("faq") or [], errors)
    spoken = block.get("spoken_summary", "")
    if re.search(r"\b(1414|112|144|117|118)\b", spoken):
        errors.append(f"{where}: write phone numbers digit by digit in spoken_summary (SCHEMA rule 6)")
    summary = block.get("spoken_summary", "")
    if summary and (len(summary.split()) > 40 or len(re.findall(r"[.!?](\s|$)", summary)) > 2):
        warnings.append(f"{where}: spoken_summary is long ({len(summary.split())} words)")
    steps = block.get("steps")
    if steps is not None and not 3 <= len(steps) <= 7:
        warnings.append(f"{where}: {len(steps)} steps")
    if need_sources and block.get("status") not in ("no_reliable_source", "no_reliable_substitute"):
        check_sources(where, block.get("sources") or [], errors)


def check_pack(path, pack, ids, errors, warnings, problems=None):
    full = os.path.join(HERE, path)
    if not os.path.exists(full):
        errors.append(f"{path}: missing")
        return 0
    try:
        data = json.load(open(full, encoding="utf-8"))
    except ValueError as e:
        errors.append(f"{path}: bad JSON ({e})")
        return 0
    if data.get("pack") != pack:
        errors.append(f"{path}: pack should be {pack!r}, is {data.get('pack')!r}")
    entries = data.get("entries", [])
    seen = [e.get("id") for e in entries]
    if ids is not None:
        missing, extra = set(ids) - set(seen), set(seen) - set(ids)
        if missing:
            errors.append(f"{path}: missing ids {sorted(missing)}")
        if extra:
            errors.append(f"{path}: ids not in the enum {sorted(extra)}")
    for e in entries:
        where = f"{path}#{e.get('id')}"
        if e.get("reviewed_by_expert") is not False:
            warnings.append(f"{where}: reviewed_by_expert should stay false until a person checks it")
        if problems is None:
            check_block(where, e, errors, warnings)
            continue
        probs = e.get("problems") or {}
        if not probs:
            errors.append(f"{where}: no problems")
        for pid, block in probs.items():
            if pid not in problems:
                errors.append(f"{where}: problem {pid!r} not in the enum")
            check_block(f"{where}/{pid}", block, errors, warnings)
    for t in data.get("techniques", []):
        check_block(f"{path}#technique:{t.get('id')}", t, errors, warnings)
    return len(entries)


def main():
    tools = load_tools()
    errors, warnings = [], []
    counts = {
        "hazards": check_pack("hazards/hazards.json", "hazards", enum(tools, "get_hazard_advice", "hazard"),
                              errors, warnings),
        "first aid": check_pack("first-aid/first_aid.json", "first_aid", enum(tools, "get_first_aid", "condition"),
                                errors, warnings),
        "gear fixes": check_pack("gear-fixes/gear_fixes.json", "gear_fixes", enum(tools, "get_gear_fix", "item"),
                                 errors, warnings, problems=enum(tools, "get_gear_fix", "problem")),
        "avalanche levels": check_pack("avalanche/avalanche_danger_levels.json", "avalanche_danger_levels",
                                       ["level_1_low", "level_2_moderate", "level_3_considerable", "level_4_high",
                                        "level_5_very_high"], errors, warnings),
        "avalanche problems": check_pack("avalanche/avalanche_problems.json", "avalanche_problems",
                                         ["new_snow", "wind_slab", "persistent_weak_layers", "wet_snow",
                                          "gliding_snow", "no_distinct_problem"], errors, warnings),
        "avalanche concepts": check_pack("avalanche/avalanche_concepts.json", "avalanche_concepts", None,
                                         errors, warnings),
        "emergency": check_pack("emergency/emergency.json", "emergency", None, errors, warnings),
    }
    for name, n in counts.items():
        print(f"{name}: {n} entries")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
