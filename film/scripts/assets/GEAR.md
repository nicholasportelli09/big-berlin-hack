# Rust's hard gear (boots, crampons, pack, pennant)

Built from scratch, headless, by `film/scripts/assets/gear.py`:

    film/scripts/bl -b --factory-startup -P film/scripts/assets/gear.py                      # all, saves gear.blend
    film/scripts/bl -b --factory-startup -P film/scripts/assets/gear.py -- --parts boots --preview --no-save

Output: `~/summit-assets/film/blend/gear.blend` (~24 MB, no external files: the pennant print is generated and
packed). Metres, Z up, Rust faces -Y (common.py). Materials are procedural Cycles node trees in object space, so
they survive appending, mirroring and scaling. Review stills: `~/summit-assets/film/previews/gear/`.

## Collections and objects

| Collection | Object | What | Origin / axes |
| --- | --- | --- | --- |
| Boots | `Boot.L`, `Boot.R` | leather upper, rubber rand + lugged sole, laces + bow, 4 eyelets + 1 hook, ankle strap + buckle, instep strap, front strap rings (one mesh each) | crampon contact plane (tooth tips, z = 0) under the ankle; toe -Y; `Boot.L` lateral side +X (Rust's left), `Boot.R` is its mirror |
| Boots | `Boot.L.crampon`, `Boot.R.crampon` (children) | steel frame/rails, 12 points (2 front points ~20 mm past the sole, 2 angled toe points, 8 side/heel points splayed 7 deg), cross bars, linking bar, front bail, heel lever, posts, rivets | same as the parent boot (local identity) |
| Pack | `Pack` | petrol coated-nylon body + padded lid, woven binding on the lid edge and panel seams, two lid straps, side straps, bottom strap, haul loop, two empty roll loops on the right side | centre of the back panel (the face on Rust's back); body extends to **+Y** (away from Rust), so in rest pose it needs no rotation |
| Pack | `Pack.buckle.00..03` (children) | linked duplicates of the shared `Buckle` mesh | on the straps |
| Pack | `Pack.ShoulderStubs` (child) | the upper shoulder-strap stubs, curving over the shoulders toward -Y | optional: hide it if the rig has its own straps |
| Pack | `Pack.PennantRoll` (child) | the stowed pennant: rolled rust ripstop around the collapsed pole, finial on top, ferrule below | centre of the roll; local (-0.129, 0.052, 0) on the pack = **Rust's right (-X)** as on the turnaround back view |
| Pennant | `Pennant` | deployed pole 0.88 m (dark wood, 16 mm), steel ferrule tip, ball finial, hoist sleeve + 2 clamps | the ferrule tip (z = 0), pole along +Z |
| Pennant | `Pennant.Flag` (child) | rust ripstop swallowtail 0.35 m fly x 0.17 m hoist, pale peak print both sides (no lettering), baked wind as shape keys, Subdivision (1 / render 2) | flies toward local +X from the pole |
| GearParts | `Buckle` (hidden) | the shared buckle mesh for anyone who needs one | buckle lies in XY, strap runs along Y |

Sizes: boot 0.21 m heel to toe (0.24 m to the front-point tips), 0.105-0.11 m wide over the crampon, collar top
0.176 m at the back / 0.161 m at the front (lowered 28 Nov 22:00 so the suit cuff, bottom at z 0.143 on rust.blend,
covers the top 2-3 cm as on the turnaround), sole top z = 0.0545. Pack 0.20 x 0.25 x 0.10 m (W x H x depth off the
back = 0.48 U). Roll 0.21 m of cloth (+ finial to 0.165 above its centre). Pole 0.88 m + 23 mm finial.

## Attaching to Rust_rig (exact recipe used in film/scripts/shots/shot01.py)

| Gear object | Rig bone | Rest-pose placement (rig space) |
| --- | --- | --- |
| `Boot.L` (+ child crampon) | `foot.L` | origin at (+0.092, 0, 0): straight under the ankle, on the crampon plane; no rotation |
| `Boot.R` (+ child crampon) | `foot.R` | origin at (-0.092, 0, 0) |
| `Pack` (+ children: buckles, ShoulderStubs, PennantRoll) | `chest` (where `Rust_pack_standin` hangs) | origin on the back surface between the shoulder blades; no rotation (body extends +Y) |
| `Pennant` | hoof IK target (`RP.hand_target`) or the ground | origin = ferrule tip; grip at pole z 0.35-0.60 |

Hide `Rust_boot.*`, `Rust_crampon.*`, `Rust_pack_standin`, `Rust_roll_standin` once the gear is attached.
Do it in the rest pose, then `matrix_world` keeps everything in place:

```python
rig.data.pose_position = 'REST'; bpy.context.view_layer.update()
for side, sx in (('L', 0.092), ('R', -0.092)):
    b = bpy.data.objects[f"Boot.{side}"]
    mw = rig.matrix_world @ Matrix.Translation((sx, 0.0, 0.0))
    b.parent, b.parent_type, b.parent_bone = rig, 'BONE', f"foot.{side}"
    b.matrix_parent_inverse = Matrix.Identity(4); bpy.context.view_layer.update()
    b.matrix_world = mw                                # keep transform
rig.data.pose_position = 'POSE'
```

- **Boots**: the leg goes in through the collar (inner opening ~54 x 62 mm at z 0.17-0.21, centre about
  y = +0.0). The ankle centre is about (0, 0.004, 0.13) in boot space. Let the suit cuff cover the boot down to
  z ~0.15 (as on the turnaround). The crampon is a child: never parent it separately.
- **Pack**: parent `Pack` to the chest/upper-spine bone with its origin on the back surface (between the
  shoulder blades, slightly below the shoulders); its children follow.
- **Roll -> pennant switch (shot 12)**: `Pack.PennantRoll` is the stowed version. Key `hide_render`/`hide_viewport`
  on it when the deployed `Pennant` appears in the hooves (or re-parent the roll to the hoof bone for the pull).
- **Pennant**: grip the pole around z 0.35-0.60. Planted: put the origin 0.10-0.12 m below the snow surface.

## Driving the flag (wind)

The wind is baked **inside the .blend** (no cache files): `Pennant.Flag` has 285 **absolute** shape keys
(Basis + one per simulated frame), linear between keys. One float drives it:

    Pennant.Flag.data.shape_keys.eval_time = 10 * sim_frame

| sim frames | state |
| --- | --- |
| 1-40 | the flag drops from flat (cloth sim) - don't use on screen |
| 40-64 | **limp**: hangs down the pole with soft folds, slight sway |
| 66-104 | **opening**: the gust lifts it from the hoist outward, the tails last |
| 104-284 | **flying**: travelling waves + gust envelope; **loops** every 180 frames (104 == 284) |

By default it plays sim frame = scene frame. Retime per shot with the helper (nothing runs on import):

```python
sys.path.insert(0, "film/scripts/assets"); import gear
flag = bpy.data.objects["Pennant.Flag"]
# shot 12 (48 f): limp while he plants it, the wind opens it from frame 22, flying by the cut
gear.pennant_wind_keys(flag, [(1, 46), (22, 64), (48, 64 + 26 + 12)])
# shots 13-14 continue it: keep advancing 1 sim frame per scene frame (wraps at 284 -> 104)
gear.pennant_wind_keys(flag, [(1, 110), (84, 193)])
```

**Render note:** keep `render.use_persistent_data` OFF in shots with the flag (or any shape-keyed mesh): in shot 01
Cycles (Metal) rendered shape-keyed meshes solid black after a few frames with persistent data on; off = correct.

Wind strength: the gust amplitude is baked (strong, friendly breeze). For less wind play it slower
(e.g. 0.7 sim frames per scene frame); for a stronger look play it faster (1.3x). Cycles motion blur works
(the shape keys interpolate at sub-frames). The flag is a single-sided cloth; the print shows mirrored from the back.

## Snow and dirt

Every gear object has a custom property `snow` (0-1, default 0.15 boots / 0.1 pack / 0 pennant) that drives a
frost/snow layer on up-facing surfaces (+ the crampon frame). Shots can key it.

## Materials (all procedural, Cycles)

`gear_boot_leather` (graphite #29292B grained leather, rubber rand, padded collar, tongue, lining, tan stitching,
scuffs, glossy high points) · `gear_boot_sole` · `gear_crampon_steel` (#9AA5A9 brushed steel, metallic 1,
roughness ~0.30-0.42, grime, edge wear) · `gear_hardware_metal` · `gear_eyelet_metal` · `gear_webbing` (#364044)
· `gear_boot_lace` · `gear_pack_nylon` / `_lid` (#30464B) · `gear_pack_binding` · `gear_ripstop_flag` /
`gear_ripstop_roll` (#A75434, 5 mm ripstop grid, off-white peak print) · `gear_pole_wood` · `gear_pole_finial`.
They use Pointiness and AO, so they look right in Cycles only (the final engine).
