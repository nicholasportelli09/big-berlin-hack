# Ground materials (close-up view)

Four photographed ground materials for the last 300 m in front of the eye, where the aerial photo (0.25 to 4.5 m a
pixel) is only a blur. Loaded by `terrain/src/ground.js`, blended in `terrain/src/terrain.js`. The aerial photo
still decides the colour and which material goes where; these add the detail.

| File | Material | Source (Poly Haven, CC0) |
|---|---|---|
| `grass.jpg`, `grass_n.jpg` | meadow | [Leafy Grass](https://polyhaven.com/a/leafy_grass) |
| `scree.jpg`, `scree_n.jpg` | bare, stony ground | [Rocks Ground 05](https://polyhaven.com/a/rocks_ground_05) |
| `rock.jpg`, `rock_n.jpg` | steep ground and walls | [Rock Face 03](https://polyhaven.com/a/rock_face_03) |
| `snow.jpg`, `snow_n.jpg` | snow | [Snow 02](https://polyhaven.com/a/snow_02) |

Colour is 1024 px, the normal map (`_n`, OpenGL convention) 512 px, both JPEG. `ground.json` lists them in layer
order with each one's mean colour (the shader divides by it, so only the detail is taken, not the tint).
CC0: no credit required; it is given here anyway. 1.8 MB on disk, about 27 MB on the GPU (two array textures).
