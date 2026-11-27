"""Fetch OSM data via Overpass for the demo box. Writes osm_raw/*.json. Retries across public mirrors."""
import requests, json, time, os, sys
UA={"User-Agent":"alpine-router-hackathon/0.1"}
MIRRORS=["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://overpass.kumi.systems/api/interpreter"]
S,W,N,E=45.9254,7.6191,46.0510,7.8004
BB=f"({S},{W},{N},{E})"
OUT=os.path.join(os.path.dirname(__file__),"..","osm_raw"); os.makedirs(OUT,exist_ok=True)
QUERIES={
 "peaks": f'[out:json][timeout:90];(node["natural"~"peak|saddle"]["name"]{BB};node["mountain_pass"="yes"]{BB};);out body;',
 "peaks_wide": '[out:json][timeout:90];node["natural"="peak"]["name"]["ele"~"^(3[5-9]|4[0-9])[0-9]{2}"](around:15000,45.9410,7.7477);out body;',
 "route_rels": '[out:json][timeout:90];rel(id:19449494,19449493,19449453,19448668,19449492,8790265);out geom;',
 "paths_east": '[out:json][timeout:90];(way["highway"~"path|track"]["sac_scale"](45.90,7.79,46.0,7.86);way["highway"~"path|track"]["name"~"Monte Rosa|Gornergletscher|Hörnli|Hornli"](45.90,7.60,46.0,7.86););out geom tags;',
 "monterosa": '[out:json][timeout:60];(nwr["name"~"Monte Rosa|Monte-Rosa"]["tourism"="alpine_hut"];nwr["name"~"Rotenboden|Riffelsee|Schwarzsee|Hörnli|Theodul|Kleine Matterhorn|Gornergletscher"](45.88,7.55,46.1,7.9););out center tags;',
 "pois": f'[out:json][timeout:90];(nwr["tourism"~"alpine_hut|wilderness_hut"]{BB};nwr["amenity"~"drinking_water|shelter"]{BB};nwr["natural"="spring"]{BB};nwr["aerialway"="station"]{BB};nwr["railway"="station"]{BB};nwr["emergency"~"phone|defibrillator"]{BB};nwr["tourism"="viewpoint"]["name"]{BB};);out center tags;',
 "places": f'[out:json][timeout:90];(node["place"~"city|town|village|hamlet|locality"]["name"]{BB};nwr["natural"="water"]["name"]{BB};);out center tags;',
 "paths": f'[out:json][timeout:120];(way["highway"~"path|track"]["sac_scale"]{BB};way["highway"~"path|track"]["name"]{BB};way["route"~"hiking|mountaineering|ski"]{BB};);out geom tags;',
 "rels": f'[out:json][timeout:120];rel["route"~"hiking|foot|mountaineering|ski"]{BB};out geom tags;',
}
def run(name,query,deadline=900):
    p=os.path.join(OUT,name+".json")
    if os.path.exists(p): return True
    t0=time.time()
    while time.time()-t0<deadline:
        for m in MIRRORS:
            try:
                r=requests.post(m,data={"data":query},headers=UA,timeout=100)
                if r.status_code==200 and r.text.lstrip().startswith("{"):
                    open(p,"w").write(r.text); print(name,"ok",m,len(r.text)); return True
                print(name,m,r.status_code,r.text[:80].replace("\n"," "))
            except Exception as e: print(name,m,"ERR",str(e)[:80])
            time.sleep(3)
        time.sleep(20)
    print(name,"GAVE UP"); return False
if __name__=="__main__":
    for k,v in QUERIES.items(): run(k,v)
