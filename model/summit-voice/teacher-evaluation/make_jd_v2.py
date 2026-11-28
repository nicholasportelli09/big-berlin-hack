"""Job description v2 for teacher round 2: v1 plus conventions the round-1 errors showed.
Only task_description changes. Usage: python3 make_jd_v2.py (from this folder)."""
import json
from pathlib import Path

HERE = Path(__file__).parent
v1 = json.loads((HERE / "glm-5.3-jd-v1-run-1/input/job_description.json").read_text())

EMERGENCY_OLD = "never guess a count, injury, consciousness or breathing that was not said."
EMERGENCY_NEW = EMERGENCY_OLD + (
    " casualties counts the people hurt, ill, caught or buried. group_size only when the user says how many"
    " are in the group ('there are two of us', 'three people'), never from the casualties or from who is with"
    " them. conscious is true when the person is said to be awake, talking, responding or okay, false when"
    " unconscious or not responding. breathing is true when the person is still breathing, even with"
    " difficulty, false when not breathing."
)
VIEW_OLD = "(5) If no tool fits"
VIEW_NEW = (
    "(5) set_view: looking straight down from above is top_down; seeing the whole area at once is overview;"
    " moving the camera closer is zoom_in; moving it back or further away to see more around is zoom_out."
    " (6) If no tool fits"
)
# No phrase from test.jsonl is quoted here: rules, not test rows (hackathon.md).

td = v1["task_description"]
assert td.count(EMERGENCY_OLD) == 1 and td.count(VIEW_OLD) == 1
v2 = dict(v1, task_description=td.replace(EMERGENCY_OLD, EMERGENCY_NEW).replace(VIEW_OLD, VIEW_NEW))

for run in ("run-1", "run-2"):
    (HERE / f"glm-5.3-jd-v2-{run}/input/job_description.json").write_text(json.dumps(v2, indent=2, ensure_ascii=False))
assert {k: v for k, v in v1.items() if k != "task_description"} == {k: v for k, v in v2.items() if k != "task_description"}
print(v2["task_description"])
