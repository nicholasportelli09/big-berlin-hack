"""Rust's design numbers in one place (from character-sheet.md + turnaround.png measurements).

Units: U = 0.21 m (one head unit). Rust faces -Y, +X is his left, Z up, origin on the crampon contact
plane between the feet. Turnaround measured at 195 px/U (ground y=915 px, crown y=135 px).
"""
import numpy as np

U = 0.21
HEIGHT = 4.0 * U          # crampon plane -> crown
HORN_TOP = 0.90           # m, highest point of the horn arc


def u(*xyz):
    """Point in U -> metres (numpy)."""
    if len(xyz) == 1:
        xyz = xyz[0]
    return np.asarray(xyz, dtype=np.float64) * U


def mirror(p):
    q = np.array(p, dtype=np.float64).copy()
    q[0] = -q[0]
    return q


# ---------------------------------------------------------------- colours (sRGB hex)
COL = dict(
    fur="#E8DCC8", fur_root="#CDBFA8", fur_shadow="#BFAF98",
    ear="#B67E71", muzzle="#7E6C64", nose="#5E524E", lip="#6A5C57",
    iris="#996226", iris_dark="#5C3410", pupil="#0B0908", sclera="#F2EEE6",
    horn="#403832", horn_tip="#2C2622",
    brow="#4E4742",
    suit="#A75434", suit_dark="#7E3A24", lining="#3A3634",
    webbing="#364044", steel="#9AA5A9", zip="#D9D3C3",
    hoof="#3B3633", boot="#29292B", pack="#30464B", pole="#3A2E28",
    mouth="#3A1C1C", tongue="#B0606A", teeth="#EDE6D6", gum="#8E4F55",
)

# ---------------------------------------------------------------- skeleton landmarks (U)
J = dict(
    root=(0, 0, 0),
    hips=(0, -0.03, 1.70),
    spine=(0, -0.05, 2.06),
    chest=(0, -0.05, 2.46),
    neck=(0, 0.02, 2.98),
    head=(0, -0.02, 3.42),
    crown=(0, 0.0, 4.0),
    jaw=(0, 0.02, 3.50),          # hinge, below the ears
    chin=(0, -0.36, 3.34),
    shoulder=(0.12, -0.02, 2.86),
    arm=(0.47, -0.03, 2.80),      # shoulder joint
    elbow=(0.69, -0.05, 2.33),
    wrist=(0.82, -0.07, 1.99),
    hand_end=(0.87, -0.08, 1.70),
    pad_tip=(0.89, -0.09, 1.44),
    hip=(0.29, -0.03, 1.60),
    knee=(0.36, -0.08, 1.08),
    ankle=(0.44, -0.02, 0.60),      # gear boot ankle centre ~0.13 m
    toe=(0.46, -0.40, 0.12),
    heel=(0.44, 0.34, 0.0),
    eye=(0.172, -0.252, 3.722),
)
EYE_R = 0.095       # eyeball radius (U)
EYE_YAW = 4.0      # degrees outward
EYE_PITCH = 0.0

# The head group is modelled in design space and scaled up about the neck top for cartoon appeal.
HEAD_SCALE = 1.08
HEAD_PIVOT = (0, -0.02, 3.42)
