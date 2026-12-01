#!/usr/bin/env python3
"""Check that every tool's route from model to frontend is explicit and agrees everywhere.

Compares shared/tool-routing.json (the source of truth for these links) with:
  - shared/tools.json            every tool is routed, exactly once
  - shared/specialists.json      `chosen_by` is the specialist that owns the tool
  - terrain/src/summit.js        page tools (`get tools()`): present with the named handler when runs_on is page/both,
                                 absent when backend-only; page-only commands present and not model tools
  - ios/SummitCore/Sources/SummitTools   the named Swift ToolHandler lists the tool in its toolNames
Known gaps are printed, not failed.

  python3 scripts/check_routing.py     # exit 1 on any mismatch
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS_ON = {"page", "backend", "both"}
SPEAKS = {"page", "backend", "app", "none"}


def page_tools() -> dict[str, str]:
    """{tool name: handler method} from `get tools() { return { name: this.method, ... } }` in summit.js."""
    text = (ROOT / "terrain/src/summit.js").read_text()
    block = re.search(r"get tools\(\)\s*\{\s*return\s*\{(.*?)\};", text, re.S)
    if not block:
        sys.exit("terrain/src/summit.js: no `get tools()` block found; update scripts/check_routing.py")
    return dict(re.findall(r"(\w+):\s*this\.(\w+)", block.group(1)))


def swift_handlers() -> dict[str, set[str]]:
    """{Swift ToolHandler type: tool names} from `toolNames = [...]` or `init(_ toolNames: [String] = [...])`."""
    handlers: dict[str, set[str]] = {}
    for file in (ROOT / "ios/SummitCore/Sources/SummitTools").rglob("*.swift"):
        text = file.read_text()
        for match in re.finditer(r"struct (\w+)\s*:\s*[^{]*ToolHandler[^{]*\{(.*?)\n\}", text, re.S):
            body = match.group(2)
            names = re.search(r"toolNames(?::\s*\[String\])?\s*=\s*\[([^\]]*)\]", body)
            if names:
                handlers[match.group(1)] = set(re.findall(r'"(\w+)"', names.group(1)))
    return handlers


def main() -> int:
    routing = json.loads((ROOT / "shared/tool-routing.json").read_text())
    tools = [t["function"]["name"] for t in json.loads((ROOT / "shared/tools.json").read_text())]
    specialists = json.loads((ROOT / "shared/specialists.json").read_text())
    owner = {tool: name for name, spec in specialists.items() if isinstance(spec, dict)
             for tool in spec.get("tools", [])}
    page = page_tools()
    swift = swift_handlers()
    errors: list[str] = []

    routed = routing["tools"]
    for name in tools:
        if name not in routed:
            errors.append(f"{name}: in shared/tools.json but not routed in shared/tool-routing.json")
    for name, route in routed.items():
        where = f"{name}"
        if name not in tools:
            errors.append(f"{where}: routed but not in shared/tools.json")
        if route["runs_on"] not in RUNS_ON or route["speaks"] not in SPEAKS:
            errors.append(f"{where}: runs_on must be one of {sorted(RUNS_ON)}, speaks one of {sorted(SPEAKS)}")
        chosen = route["chosen_by"]
        if chosen == "pipeline":
            if name in owner:
                errors.append(f"{where}: chosen_by pipeline, but specialist {owner[name]} owns it")
        elif owner.get(name) != chosen:
            errors.append(f"{where}: chosen_by {chosen}, but shared/specialists.json gives it to {owner.get(name)}")
        if route["runs_on"] in ("page", "both"):
            if page.get(name) != route["page"]:
                errors.append(f"{where}: page handler should be this.{route['page']}, summit.js has {page.get(name)}")
        elif name in page:
            errors.append(f"{where}: backend-only, but summit.js also handles it (this.{page[name]})")
        handler = route["backend"]
        if name not in swift.get(handler, set()):
            errors.append(f"{where}: Swift {handler}.toolNames does not list it "
                          f"(found in: {[h for h, n in swift.items() if name in n] or 'none'})")
        claimed = [h for h, n in swift.items() if name in n and h != handler and h != "PlaceholderTools"]
        if claimed:
            errors.append(f"{where}: also claimed by Swift {claimed}")

    for command, method in routing["page_only_commands"].items():
        if command.startswith("_"):
            continue
        if page.get(command) != method:
            errors.append(f"page command {command}: summit.js should map it to this.{method}, has {page.get(command)}")
        if command in tools:
            errors.append(f"page command {command}: is also a model tool in shared/tools.json")
    unrouted_page = set(page) - set(routed) - set(routing["page_only_commands"])
    for command in sorted(unrouted_page):
        errors.append(f"summit.js handles {command}, which is neither routed nor a listed page-only command")

    for gap, why in routing.get("known_gaps", {}).items():
        print(f"known gap  {gap}: {why}")
    for line in errors:
        print(f"MISMATCH   {line}")
    if not errors:
        print(f"ok: {len(routed)} tools and {len(routing['page_only_commands']) - 1} page-only commands, "
              "model -> handler -> speaker explicit and consistent")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
