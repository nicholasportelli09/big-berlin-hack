"""Run several crest-shot jobs in ONE Blender process (one slot), e.g.:

    film/scripts/bl -b --factory-startup -P film/scripts/shots/crest_batch.py -- \\
        "12:--stills 1,13,30" "13:--stills 1,15,84" "11:--blocking"

Each job is "<shot>:<that shot script's options>"; the scene is rebuilt from scratch for every job.
"""
import os, sys, time, traceback, importlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

jobs = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
blender_argv = sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv[:]
t0 = time.time()
for job in jobs:
    shot, _, opts = job.partition(":")
    sys.argv = blender_argv + ["--"] + opts.split()
    print(f"[crest-batch] shot {shot} {opts}", flush=True)
    t1 = time.time()
    try:
        mod = importlib.import_module(f"shot{shot}")
        mod.main()
    except Exception:
        traceback.print_exc()
        print(f"[crest-batch] shot {shot} FAILED", flush=True)
    print(f"[crest-batch] shot {shot} done in {time.time() - t1:.0f}s", flush=True)
print(f"[crest-batch] all done in {time.time() - t0:.0f}s", flush=True)
