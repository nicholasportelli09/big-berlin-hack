# Trees: every tree on the map, from swisstopo's lidar

`trees.bin` holds one record a tree for every tree on the map (LV95 `2614000,1086000` to `2632000,1100000`),
found in the canopy height model: swissSURFACE3D raster (the surface, 0.5 m) minus swissALTI3D (the ground,
0.5 m, the release nearest in time to the surface's flights). Nothing is invented: position, height and crown
width are measured, the colour is the aerial photo's. `src/trees.js` draws them.

Built by `data/fetch_trees.py` (reads the COGs over HTTP, on a machine that can reach data.geo.admin.ch) ->
`data/build_trees.py`. Licence: swisstopo open data, credit "© swisstopo (swissSURFACE3D, swissALTI3D, SWISSIMAGE)".

## How a tree is found

1. Canopy height = surface - ground, smoothed a little (0.4 m), with mapped house outlines (`../buildings.json`,
   plus 1.5 m) cleared.
2. A tree is a top at least 3 m tall that is the highest point within a window that grows with its height
   (1 m for a 3 m tree to 3.5 m for a 40 m one), so a branch beside a big crown is not a second tree.
3. Its crown radius is the median, over 8 rays from the top, of how far the canopy stays above half the tree's
   height without rising again towards a neighbour (0.6 to 9 m).
4. Its colour is the SWISSIMAGE photo (0.8 m) averaged over the middle of the crown.
5. Dropped: tops on ground above 2550 m (the highest stone pines here stand at about 2500 m; above it the model
   only finds rock steps and cliff edges), and tops whose photo is bright, grey or blue (snow, rock, water, roofs
   the outlines miss).

## Files

`index.json`: `stride` (10), `count`, and `chunks: [{ id, bbox_lv95: [e0,n0,e1,n1], offset, count }]`, one a 1 km
tile (id `<e0 km>_<n0 km>`, the same tiles as `../detail/`). A chunk's trees are `count` records from record `offset`.

| Bytes | Field |
|---|---|
| 0-1 | u16 x: east of the tile's west edge, 1000 m / 65535 (1.5 cm) |
| 2-3 | u16 y: south of the tile's north edge, same unit |
| 4 | u8 height, 0.2 m |
| 5 | u8 crown radius, 0.05 m |
| 6-8 | u8 r, g, b: the photo's colour, sRGB as stored (the terrain shader works on raw sRGB values too) |
| 9 | spare (0) |

Ground heights are not stored: the page seats each tree on the ground as drawn (the 2 m detail tile where it is
shown, else the map's own mesh), so a tree never floats above or sinks into what is on screen.

## Drawing (src/trees.js)

One instanced mesh a tile, culled a tile at a time. Within 1.4 km: a conifer of 7 drooping branch tiers (about
130 triangles). Further out: a plain 6-sided cone (12). Up to 3.5 km every tree is drawn, then fewer and fewer
(the tallest first: the records are sorted that way on load), none past 16 km, where the photo shows the forest.
GPU memory: 40 bytes a tree of instance data.
