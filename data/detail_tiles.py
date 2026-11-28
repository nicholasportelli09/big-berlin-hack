"""Which 1 km tiles get the detail treatment (shared by fetch_detail_raw.py and build_detail.py). Tile id =
'<east km>_<north km>' of the south-west corner, LV95."""

# The demo walk: Matterhorn, Hörnli hut, Schwarzsee (a full 6 x 5 km block).
PATCH = [f"{e}_{n}" for e in range(2616, 2622) for n in range(1090, 1095)]
# Along the other bundled routes (routes.geojson): Breithorn normal route, Gornergrat - Riffelsee, Monte Rosa hut trail.
ROUTES = ["2622_1086", "2622_1087", "2623_1086", "2623_1087",
          "2625_1092", "2626_1092", "2627_1091", "2627_1092",
          "2628_1089", "2628_1090", "2628_1091", "2629_1089", "2629_1090"]
TILES = PATCH + ROUTES
# 0.24 m photo quarters: tiles the walking routes cross where people stop and look around.
HI_TILES = {"2617_1091", "2617_1092", "2618_1091", "2618_1092", "2619_1092", "2619_1093", "2620_1093",
            "2625_1092", "2626_1092"}

# 0.1 m photo quarters (SWISSIMAGE at full resolution, data/fetch_photo10.py): where the demo stands on the ground.
TEN_CM = ["2620_1093", "2618_1092"]  # Schwarzsee, Hörnli hut


def bbox(tid):
    e, n = (int(v) * 1000 for v in tid.split("_"))
    return e, n, e + 1000, n + 1000
