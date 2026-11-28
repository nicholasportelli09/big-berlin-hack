# Rust (the SUMMIT goat): asset, rig and pose API

Built from scratch, headless, by `film/scripts/assets/rust.py` (modules in `film/scripts/assets/rust/`):

    film/scripts/bl -b --factory-startup -P film/scripts/assets/rust.py            # ~30 s -> rust.blend
    #   after --: --no-fur  --no-rig  --standin-gear (old stand-in boots/pack)  --review --turntable ...

Output: `~/summit-assets/film/blend/rust.blend`, collection **`Rust`**, armature **`Rust_rig`**. Everything is
procedural (no image files, no caches): append it and it renders on any machine. Metres, Z up. Rust faces **-Y**
in rest pose, origin on the crampon contact plane between the feet, crown 0.84 m (4 U, 1 U = 0.21 m), horn top
~0.90 m. The gear (boots + crampons, pack + stowed pennant roll) comes from `gear.blend` (gear-builder) and is
attached at build time.

## Objects (all children of Rust_rig, directly or through bones)

| Object | What | Deforms with |
| --- | --- | --- |
| `Rust_head` | fur head + neck, mouth bag (slot 1), face shape keys, fur systems `Fur_head`, `Fur_tufts`, `Fur_beard` | armature (head/neck/jaw) |
| `Rust_eye.L/R`, `Rust_cornea.L/R` | eyeball (procedural amber iris, horizontal bar pupil), glossy cornea shell | bone `eye.*` (aims at `eye_target.*`) |
| `Rust_lid_up.L/R`, `Rust_lid_lo.L/R` | lid shells with lash line | bones `lid_up.*`, `lid_lo.*` |
| `Rust_brow.L/R` | bushy dark brows + `Fur_brow.*` | bones `brow_in.*`, `brow_out.*` |
| `Rust_ear.L/R` | ears, pink SSS inside, `Fur_ear.*` | bones `ear.*` |
| `Rust_horn.L/R` | ridged charcoal horns | bone `head` |
| `Rust_teeth_up`, `Rust_teeth_lo`, `Rust_tongue` | mouth | `head` / `jaw` |
| `Rust_suit` | burnt-orange ripstop one-piece (folds, seams, wear, weave) | armature |
| `Rust_mitt.L/R` | fur wrist + dark split-hoof mitt (`Fur_mitt.*`) | forearm/hand/pad bones |
| `Harness_*`, `Pack_strap.*`, `Pack_sternum`, `Zip_main`, `Zip_pocket` | webbing, zips (UV `strap`) | weights copied from the suit |
| `Buckle_*`, `Dring.*` | steel hardware | chest / spine / thigh bones |
| `Boot.L/R` (+ `Boot.*.crampon`), `Pack` (+ `Pack.buckle.*`, `Pack.PennantRoll`) | gear.blend | bones `foot.*`, `chest` |

## Rig

Deform chain: `root > hips > spine > chest > neck > head > jaw`; `shoulder.* > upper_arm.* > forearm.* > hand.* >
pad_out.*/pad_in.* > *_tip.*`; `hips > thigh.* > shin.* > foot.* > toe.*`. Face: `eye.*`, `lid_up.*`, `lid_lo.*`,
`brow_in.*`, `brow_out.*`, `ear.*`, `eye_target` (+ `.L/.R`, child of head). Prop: `phone_socket` (left palm).
Controls: legs are IK (`foot_ctrl.*` on the ground under the ankle > `heel_pivot.*` > `toe_pivot.*` > `foot_ik.*`,
poles `knee_pole.*`); arms are FK by default with IK on demand (`hand_ik.*`, `elbow_pole.*`, rig props
`ik_arm.L` / `ik_arm.R` 0..1).

Axis convention (same on every spine/limb bone): **+X rotation bends forward** (spine flex, chin down, shoulder
and hip flex, elbow bend, jaw open, pads curl). Knees bend through the foot IK. +Y on spine/neck/head turns to
his left. Left arm +Z raises it sideways (right arm: -Z). Heel up = +X on `toe_pivot.*`, toes up = +X on
`heel_pivot.*`. `foot_ctrl.L` loc = (toward his right, forward, up). Mirror a left pose to the right with
rot (x, -y, -z), loc (-x, y, z) (`rust_pose.sym()`).

Face shape keys on `Rust_head` are driven by custom properties on the rig (so keying the rig keys the face):
`smile`, `smile_L`, `smile_R`, `grin`, `gasp`, `frown`, `bleat`, `cheek_puff`, `sneer` (0..1, -0.5..1.5 allowed).

## Pose API: `film/scripts/lib/rust_pose.py`

```python
import sys; sys.path.insert(0, "<repo>/film/scripts/lib"); import rust_pose as RP
rig = RP.append_rust()                       # append collection Rust -> returns Rust_rig
RP.set_fur(rig, 'none')                      # 'none' (blocking) | 'preview' (1/3 children) | 'final'
RP.place(rig, (x, y, z), heading=180)        # heading deg about Z: 0 = facing -Y, 180 = facing +Y
RP.pose(rig, 'step_hover')                   # named body pose (reset_body=False to layer, weight=0..1 to blend)
RP.expression(rig, 'focused')                # named face (weight=0..1)
RP.look_at(rig, (x, y, z))                   # eyes at a world point
RP.jaw(rig, 12)                              # jaw open in degrees
RP.key(rig, frame)                           # key all bones + face/IK props (Bezier, auto ease)
RP.blink(rig, frame)                         # keyed blink centred on frame
RP.walk(rig, f0, f1, (x, y), heading, stride=0.17, step_frames=12, surface=None, expr=None)
RP.plant_feet(rig, ground) / RP.foot_to_surface(rig, 'L', ground, (x, y))      # ray cast feet onto a mesh
RP.hand_target(rig, 'L', world_point)        # live IK pin (e.g. flag pole); key with RP.key (ik_arm props)
phone = RP.append_phone()                    # phone.blend collection Phone -> Phone_Root
RP.hold_phone(rig, phone)                    # Phone_Root -> bone phone_socket (left hoof)
RP.phone_to(rig, center_U, face_U=None)      # solve the left arm so the held phone sits there, screen to the eyes
RP.tap_to(rig, point_U)                      # solve the right arm so the outer pad touches a point
RP.eyes_world(rig)                           # world point between the eyes (for cameras / look targets)
```

Named poses: `rest`, `stand`, `step_hover` (01: left crampon arrested in the air, right planted), `look_down_dip`
(02), `reach_phone` (02), `phone_hold` (03/04/06: left hoof, screen toward the face), `phone_tap` (06/07: right
outer pad on the lower screen), `phone_raise` (05: phone above the horns), `step_back` (09), `walk_away` +
`glance_back` (10; layer glance_back with `reset_body=False`), `climb_step` (11), `flag_plant` (12: staggered,
both hoofs on the pole, IK kept live), `bleat` (13: head back ~25 deg, elbows out, hoofs on the hips).
Expressions: `neutral`, `focused`, `alarmed`, `relieved`, `smile`, `triumphant`, `bleat` (jaw 40 deg + lip
shape), `one_brow_up` (05), `sigh`, `blink`. All values live in `POSES` / `EXPRESSIONS` at the top of
rust_pose.py (degrees / metres, left side, mirrored automatically).

Rules of thumb
- Rust's legs are short (hip to ankle 0.214 m): keep strides <= ~0.18 m and let the hips drop ~2 cm, or the IK
  foot cannot reach the ground. Arms reach ~0.19 m from the shoulder.
- World-space helpers read `rig.matrix_world`; on an animated rig call `scene.frame_set(f)` first.
- Cycles: keep `render.use_persistent_data` OFF (shape-keyed meshes can render black with it on, Metal).
- Fur is legacy particle hair after the Armature modifier (follows the rig, no caches). Eevee renders it dark
  and speckled: use `set_fur(rig, 'none')` for Eevee blocking; look-dev and finals in Cycles.
- Holding props: parent to `phone_socket` or use `RP.attach(obj, rig, bone, local_matrix)`.

## Render cost (this Mac, M5 Pro, Cycles Metal, adaptive, OIDN)

| Shot type | Settings | Time |
| --- | --- | --- |
| Full body walking, ~55 % frame height | 960x540, 16 spp, fur 'preview' | 7.1 s/frame (72 f in 513 s) |
| Full body walking | 960x540, 24 spp, fur 'final' | 9.3 s/frame |
| Turntable, full body | 640x360, 16 spp, fur 'preview' | 2.9-5.1 s/frame |
| Pose tiles, Eevee | 320x400, 16 samples, fur off | ~0.3 s |

Memory: rust.blend ~37 MB; head 112k quads, suit 72k (dense, no subdivision needed).

## Known limits
- Phone grip: the left hoof cradles the phone's lower-left edge (`PHONE_IN_SOCKET` in rust_pose.py; display
  centre 26 mm right / 45 mm up from the palm, screen facing away from the palm). Move the phone per shot with
  `RP.phone_to(rig, center_U, face_U)`; the poses aim the eyes at the phone automatically.
- Fur tufts read as soft clumps rather than crisp spikes; brows are fur on a mesh bar.
- No cloth sim: suit folds are modelled + a fold groove; big stretches (arms above the head) can thin the
  sleeve near the armpit.
- The pennant (deployed flag) lives in gear.blend's `Pennant` collection; append it per shot and pin the hoofs
  with `RP.hand_target` (flag_plant pose shows the stacked grip).
