"""What we collect: the assess_hazards classes (shared/tools.json), where each comes from, and the condition words.

Every candidate keeps the class of the category / query it came from as its first label (`query_class`), with a
prior confidence from how it was found; label_vlm.py and finalize.py check and refine it per image.
`deepcat` = a Commons category tree (CirrusSearch deepcat, files only), `search` = Commons full-text search in the
File namespace, `openverse` = Openverse (Flickr + Geograph only; stock sites are excluded on purpose).
"""
from __future__ import annotations

import re

# The model lane's class names (one main hazard per photo; 'none' = no hazard in view, the negatives).
CLASSES = ["crevasse", "serac_icefall", "cornice", "avalanche_debris", "rockfall", "glacier_stream", "whiteout_fog",
           "loose_moraine", "wet_snow_glide", "slip_hard_snow_ice", "none"]
ALIASES = {"icefall_serac": "serac_icefall", "avalanche": "avalanche_debris"}   # early candidate rows
ASSESS = {"serac_icefall": "icefall_serac", "avalanche_debris": "avalanche"}     # -> shared/tools.json assess_hazards ids


def cls_name(c: str) -> str:
    return ALIASES.get(c, c)

SOURCES = {
    "crevasse": {
        "deepcat": ["Crevasses", "Snow bridges"],
        "search": ["crevasse glacier", "crevasses", "Gletscherspalte", "Gletscherspalten", "crevasse glacier ice",
                   "bergschrund", "Bergschrund", "rimaye", "crepaccio ghiacciaio", "crevasse field", "snow bridge crevasse",
                   "Spaltenzone Gletscher", "crevassed glacier"],
        "openverse": ["crevasse", "crevasses glacier", "glacier crevasse", "bergschrund", "Gletscherspalte",
                      "crevasse field", "snow bridge glacier", "crevasse ski tour", "crevasse rope team"],
    },
    "serac_icefall": {
        "deepcat": ["Seracs", "Icefalls"],
        "search": ["serac glacier", "séracs", "Séracs glacier", "icefall glacier", "Eisbruch Gletscher", "Gletscherbruch",
                   "hanging glacier", "Hängegletscher", "ice cliff glacier", "seracco", "chute de séracs"],
        "openverse": ["serac", "seracs", "icefall glacier", "hanging glacier", "ice cliff glacier", "khumbu icefall",
                      "serac fall"],
    },
    "cornice": {
        "deepcat": ["Snow cornices"],
        "search": ["snow cornice", "cornice ridge", "corniche neige", "Wächte Schnee", "Schneewächte", "Wächte Grat",
                   "cornice snow mountain", "corniced ridge"],
        "openverse": ["snow cornice", "cornice ridge", "cornice snow", "corniced ridge", "cornices mountain",
                      "Wächte", "cornice winter hills"],
    },
    "avalanche_debris": {
        "deepcat": ["Avalanches"],
        "search": ["avalanche debris", "Lawinenkegel", "Lawinenschnee", "Lawinenabgang", "Lawine", "avalanche slope",
                   "slab avalanche", "Schneebrett", "Lawinenanriss", "avalanche crown", "valanga neve",
                   "avalanche cone", "dépôt d'avalanche", "coulée de neige", "wet snow avalanche"],
        "openverse": ["avalanche debris", "avalanche", "slab avalanche", "avalanche crown", "avalanche path",
                      "Lawine", "wet avalanche", "avalanche deposit", "avalanche mountain winter", "powder avalanche",
                      "avalanche cone spring"],
    },
    "rockfall": {
        "deepcat": ["Rockfalls"],
        "search": ["rockfall", "Steinschlag", "Felssturz", "Bergsturz", "rock fall mountain", "éboulement",
                   "fallen rocks trail", "Felsabbruch", "frana roccia", "rockslide", "boulders on snow"],
        "openverse": ["rockfall", "rock fall", "rockslide", "fallen rocks", "Felssturz", "Steinschlag",
                      "rocks on trail mountain", "boulder fell road mountain"],
    },
    "wet_snow_glide": {
        "deepcat": [],
        "search": ["Gleitschnee", "Gleitschneelawine", "Fischmaul Schnee", "glide crack", "glide avalanche",
                   "Gleitschneeriss", "Schneegleiten"],
        "openverse": ["glide crack", "glide cracks snow", "Gleitschnee", "snow glide crack", "glide avalanche"],
    },
    "loose_moraine": {
        "deepcat": ["Moraines", "Talus"],
        "search": ["moraine", "lateral moraine", "Seitenmoräne", "Moräne", "scree slope", "Geröllhalde", "Schutthalde",
                   "talus slope", "éboulis", "ghiaione", "moraine glacier", "scree"],
        "openverse": ["moraine", "lateral moraine", "scree slope", "talus slope", "scree mountain", "moraine glacier",
                      "Geröll", "scree path"],
    },
    "glacier_stream": {
        "deepcat": ["Supraglacial streams", "Glacial streams"],
        "search": ["supraglacial stream", "moulin glacier", "Gletschermühle", "bédière", "glacier meltwater stream",
                   "Gletscherbach", "glacial stream", "meltwater channel glacier", "Gletschertor"],
        "openverse": ["supraglacial stream", "moulin glacier", "glacier meltwater", "glacier stream", "glacial river",
                      "meltwater channel ice", "Gletscherbach", "glacier river crossing"],
    },
    "whiteout_fog": {
        "deepcat": ["Blizzards"],
        "search": ["whiteout", "fog mountain", "Nebel Berg", "Nebel Gipfel", "brouillard montagne", "nebbia montagna",
                   "mist mountain ridge", "cloud summit fog", "fog glacier", "Nebel Gletscher", "fog alpine hut",
                   "Schneesturm Berg", "blizzard mountain"],
        "openverse": ["whiteout", "whiteout mountain", "fog mountain", "mist mountains", "foggy summit", "fog glacier",
                      "fog ridge", "low cloud mountain", "foggy mountain trail", "blizzard mountain", "snowstorm mountain",
                      "mountain fog winter", "fog alps", "cloud inversion mountain"],
    },
    "slip_hard_snow_ice": {
        "deepcat": ["Blue ice"],
        "search": ["ice slope", "Eisflanke", "Firnflanke", "steep snow slope", "north face ice", "Blankeis",
                   "icy slope", "pente de glace", "glacier ice slope", "hard snow slope", "Eiswand"],
        "openverse": ["ice slope", "icy slope", "steep snow slope", "ice face mountain", "blue ice", "crampons ice",
                      "neve slope", "icy trail mountain", "ice axe slope"],
    },
    "none": {
        "deepcat": ["Ski tracks", "Sastrugi", "Snowfields", "Ski touring", "Hiking trails in Switzerland",
                    "Mountain huts in Switzerland", "Gornergletscher"],
        "search": ["Zermatt Wanderweg", "Matterhorn view", "Gornergrat", "Riffelsee", "alpine meadow mountain",
                   "Bergwanderweg", "mountain hut Alps", "Skitour", "Gipfel Alpen", "glacier panorama", "Alpine lake",
                   "Bergsee", "mountain ridge snow", "snowshoe hiking", "ski piste Alps", "Gipfelkreuz",
                   "Breithorn", "Monte Rosa", "Theodulpass", "Schwarzsee Zermatt", "mountain sunset Alps",
                   "Alpen Herbst", "Alpen Winter", "Larch autumn Alps", "Saas-Fee", "Grindelwald", "Bergpanorama"],
        "openverse": ["swiss alps", "zermatt", "matterhorn", "alpine meadow", "mountain hiking trail", "mountain hut",
                      "ski touring", "mountain summit", "alpine lake", "mountain ridge", "snowy mountains",
                      "glacier view", "ski slope", "snowshoeing", "winter alps", "autumn alps", "mountain sunset",
                      "mountain night", "rainy mountains", "spring alps", "hiking glacier", "alps panorama",
                      "mountain trail rain", "mountains clouds", "mountaineering", "glacier hike"],
    },
}

# Second round of Openverse queries (29 Nov): weather / visibility combinations, scarce classes, more scenery.
MORE_OPENVERSE = {
    "crevasse": ["crevasse snow", "crevasses ice", "glacier crack", "crevasse mountaineering", "crevasse alps",
                 "hidden crevasse", "crevasse bridge", "crevasse fog", "glacier crevasses winter"],
    "serac_icefall": ["serac glacier", "icefall alps", "ice tower glacier", "seracs mountain", "glacier ice cliff",
                      "icefall mountaineering", "serac fog"],
    "cornice": ["cornice mountain", "cornice winter", "snow overhang", "corniche", "cornice summit",
                "cornice scotland", "cornice ski", "cornice fog"],
    "avalanche_debris": ["avalanche snow", "avalanche runout", "avalanche slope", "avalanche aftermath",
                         "avalanche fracture", "avalanche alps", "avalanche zone", "snow slide", "avalanche fog"],
    "rockfall": ["rockfall mountain", "rock slide mountain", "fallen boulder", "rocks fell", "rockfall alps",
                 "loose rock trail", "Bergsturz", "rockfall snow"],
    "glacier_stream": ["meltwater stream", "glacier melt", "glacial stream", "moulin", "ice river", "glacier water"],
    "whiteout_fog": ["mountain mist", "foggy ridge", "fog hut", "cloud summit", "fog snow", "misty glacier",
                     "fog hiking", "blizzard", "snowstorm alps", "whiteout ski"],
    "loose_moraine": ["moraine trail", "scree", "talus", "rubble slope", "boulder field mountain", "glacial moraine"],
    "wet_snow_glide": ["glide snow", "snow crack slope", "Gleitschneerisse", "snow gliding"],
    "slip_hard_snow_ice": ["icy ridge", "frozen slope", "blue ice slope", "crampons glacier", "steep snow",
                           "snow slope mountaineering", "icy path mountain"],
    "none": ["alpine hut", "mountain lake", "alpine valley", "mountain village snow", "mountain road",
             "alpine pasture", "mountain forest", "ski resort", "snowy peak", "mountain clouds", "alps summer",
             "alps autumn", "dolomites", "pyrenees", "scottish highlands", "lake district fells", "mountain rain",
             "mountain dusk", "mountain stars", "snowy trail", "winter hiking", "ski tour", "glacier tour",
             "trail cairn"],
}
for _c, _qs in MORE_OPENVERSE.items():
    SOURCES[_c]["openverse"] = SOURCES[_c]["openverse"] + [q for q in _qs if q not in SOURCES[_c]["openverse"]]

# Prior confidence of the first label, by how the candidate was found.
PRIOR = {"deepcat": 0.75, "search_title": 0.6, "search": 0.4, "openverse_title": 0.55, "openverse": 0.35}

# Candidates whose text matches these are not photos of real terrain (or not usable): skipped before download.
NOT_PHOTO = re.compile(
    r"\b(map|maps|karte|carte|diagram|schema|chart|graph|logo|icon|painting|gemälde|drawing|zeichnung|illustration|"
    r"poster|postcard|postkarte|ansichtskarte|stamp|briefmarke|satellite|landsat|sentinel-?2|modis|aster|orthophoto|"
    r"lithograph|engraving|gravure|stich|aquarell|watercolou?r|sketch|skizze|cartoon|comic|screenshot|render|"
    r"3d model|model railway|museum|exhibit|warning sign|schild|panneau|signpost|wegweiser|plaque|memorial|"
    r"monument|grave|cemetery|book|buch|page \d|manuscript|newspaper|zeitung|x-ray|microscop)\b", re.I)
BAD_CATEGORY = re.compile(
    r"(maps of|paintings|drawings|illustrations|engravings|lithographs|postcards|stamps|satellite|"
    r"aerial photographs of|black and white photographs|monochrome|historical images|"
    r"photographs by .* \(1[89]\d\d|1[89]\d\d photographs|diagrams|logos|portrait|people of|selfies|"
    r"videos|animated|scans of|book|museum|sculpture)", re.I)
PERSON = re.compile(r"\b(portrait|selfie|me and|my wife|my husband|girlfriend|boyfriend|family photo|wedding|"
                    r"posing|headshot)\b", re.I)

# Conditions read from the text (title, description, categories, tags) with a modest confidence.
SEASON_WORDS = {
    "winter": r"\bwinter|\bhiver|\binverno|\bjanuar|\bjanuary|\bjanvier|\bfebruar|\bfebruary|\bdecember|\bdezember|"
              r"\bdécembre|\bski(ing)?\b|\bpowder",
    "spring": r"\bspring\b|\bfrühling|\bfrühjahr|\bprintemps|\bprimavera|\bmarch\b|\bmärz|\bapril|\bavril|\bmay\b|\bmai\b",
    "summer": r"\bsummer|\bsommer|\bété\b|\bestate\b|\bjune\b|\bjuni\b|\bjuly\b|\bjuli\b|\baugust\b|\baoût",
    "autumn": r"\bautumn|\bfall colou?rs|\bherbst|\bautomne|\bautunno|\bseptember|\boctober|\boktober|\bnovember|"
              r"\blarch(es)?\b",
}
WEATHER_WORDS = {
    "storm": r"\bstorm|\bthunderstorm|\bgewitter|\borage|\btempest|\blightning|\bblitz\b",
    "wind_blown_snow": r"\bspindrift|\bblowing snow|\bwind[- ]?blown|\bschneefahne|\bsnow plume|\bdrifting snow",
    "snowfall": r"\bsnowfall|\bsnowing|\bschneefall|\bsnowstorm|\bschneesturm|\bblizzard|\bchute de neige|\bnevicata|"
                r"\bfalling snow",
    "rain": r"\brain\b|\braining|\brainy|\bregen|\bpluie|\bpioggia|\bdrizzle",
    "fog": r"\bfog|\bfoggy|\bmist\b|\bmisty|\bnebel|\bbrouillard|\bbrume|\bnebbia|\bwhiteout|\bin the clouds|"
           r"\bcloud inversion|\bhochnebel",
    "overcast": r"\bovercast|\bcloudy|\bbewölkt|\bgrey sky|\bgray sky|\bnuageux|\bcoperto",
    "clear": r"\bclear sky|\bblue sky|\bsunny|\bsonnig|\bbluebird|\bsunshine|\bensoleillé",
}
VISIBILITY_WORDS = {
    "night": r"\bnight\b|\bnacht\b|\bnuit\b|\bnotte\b|\bstars\b|\bmilky way|\bmoonlight|\bstarry",
    "dusk": r"\bsunset|\bsunrise|\bdusk|\bdawn|\btwilight|\bdämmerung|\bsonnenuntergang|\bsonnenaufgang|\balpenglow|"
            r"\balpenglühen|\bcoucher de soleil|\blever de soleil|\bblue hour|\bgolden hour",
    "whiteout": r"\bwhiteout|\bwhite-out",
    "fog": WEATHER_WORDS["fog"],
    "flat_light": r"\bflat light|\bdiffuse light",
}


def words(text: str, table: dict) -> list[str]:
    return [k for k, rx in table.items() if re.search(rx, text, re.I)]


def season_from_month(month: int, lat: float | None) -> str:
    if lat is not None and lat < -5:   # southern hemisphere: shift six months
        month = (month + 5) % 12 + 1
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring", 6: "summer",
            7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}[month]
