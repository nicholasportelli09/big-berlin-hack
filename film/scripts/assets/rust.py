"""Build Rust, the SUMMIT goat, from scratch -> ~/summit-assets/film/blend/rust.blend

    film/scripts/bl -b --factory-startup -P film/scripts/assets/rust.py [-- --no-rig --no-fur --review]

Collection 'Rust', armature 'Rust_rig'. Rust faces -Y, origin on the crampon contact plane between the feet.
Modules live in film/scripts/assets/rust/ (sdf modelling kit, design numbers, head, body, gear, materials,
fur, rig). Usage notes: film/scripts/assets/RUST.md. Pose API: film/scripts/lib/rust_pose.py.
"""
import os, sys, time, importlib

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "..", "lib")):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy
import common as C

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(C.BLEND, "rust.blend")
if "--out" in argv:
    OUT = os.path.expanduser(argv[argv.index("--out") + 1])

t0 = time.time()
C.reset()
from rust import build as RB
coll, objs, fns, mats = RB.build_all()

if "--no-fur" not in argv:
    try:
        from rust import fur as RF
        RF.add_fur(objs, mats)
    except ImportError:
        print("[rust] fur module not present yet")
if "--no-rig" not in argv:
    try:
        from rust import rig as RR
        RR.build_rig(coll, objs, fns)
    except ImportError:
        print("[rust] rig module not present yet")

C.setup_render(engine="CYCLES", res=(960, 540), samples=32)
C.save(OUT)
print(f"[rust] saved {OUT} in {time.time() - t0:.1f}s")

if "--review" in argv:
    from rust import review as RV
    RV.main(argv)
