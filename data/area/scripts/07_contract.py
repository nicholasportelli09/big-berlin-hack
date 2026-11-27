"""Contract outputs: contract/places.json and contract/routes.geojson.
Re-uses the loaders/graph helpers at the top of 06_build_products.py (everything before the Breithorn section)."""
import re
import os
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"06_build_products.py")).read()
exec(src.split("# =================== BREITHORN ROUTE")[0])
g=build_graph()
station=by_id[11017749649]; STE,STN=ll2en(*el_ll(station))
_p,_da,_db,_w,_s=g.path(STE,STN,SE,SN); bt=with_ends(_p,(STE,STN),(SE,SN))
import unicodedata
OUT=f"{D}/contract"
def fold(s): return "".join(c for c in unicodedata.normalize("NFKD",s) if not unicodedata.combining(c))
def uml(s): return s.replace("ä","ae").replace("ö","oe").replace("ü","ue").replace("Ä","Ae").replace("Ö","Oe").replace("Ü","Ue")
def auto_alias(name,kind):
    A={name,fold(name),uml(name),name.lower(),fold(name).lower()}
    for n in list(A):
        if n.endswith("hütte") or n.endswith("hutte") or n.endswith("huette"):
            b=re.sub(r"h(ü|u|ue)tte$","",n); A|={b+" hut",b+" Hütte",b+" hutte",b+" hut".title()}
        if re.search(r"horn$",n) and len(n)>6 and " " not in n:
            b=n[:-4]; A.add(b+" horn")
        if re.search(r"spitze$",n) and len(n)>8 and " " not in n: A.add(n[:-6]+" spitze")
        if n.endswith("see") and " " not in n and len(n)>5: A.add(n[:-3]+" see"); A.add(n+" lake")
        if n.endswith("pass") and " " not in n: A.add(n[:-4]+" pass")
    A.discard(name); return sorted(A)
CUR={
 "Matterhorn":["Mont Cervin","Monte Cervino","Cervino","Matter horn","Mattahorn","Matterhorne","The Matterhorn"],
 "Hörnlihütte":["Hornli hut","Hörnli hut","Hornlihutte","Hornli hutte","Hörnli Hütte","Hornli Hutte","Hornli refuge","Hörnli refuge","Hornlee hut","Hurnli hut"],
 "Zermatt":["Zer matt","Zermat","Zairmat","Zermatt village"],
 "Gornergrat":["Gorner grat","Gornergrad","Gorner Grat","Gornergrat summit"],
 "Gornergrat station":["Gornergrat railway station","Gornergrat Bahn","Gornergratbahn","Gornergrat train"],
 "Breithorn":["Breit horn","Brighthorn","Bright horn","Breithorn Westgipfel","Western Breithorn","Breithorn Occidentale","Breithorn west summit"],
 "Monte-Rosa-Hütte":["Monte Rosa Hütte","Monte Rosa hut","Monte Rosa Hutte","Monte Rosa Hut","Monterosa hut","Capanna Monte Rosa","Cabane du Mont Rose","Monte Rosa refuge"],
 "Klein Matterhorn":["Kleines Matterhorn","Little Matterhorn","Klein Matter horn","Matterhorn Glacier Paradise","Matterhorn Paradise","Petit Cervin","Piccolo Cervino","Klein Matterhorn station"],
 "Schwarzsee":["Schwarz see","Black lake","Schwarzsee lake","Schwartzsee"],
 "Schwarzsee Paradise":["Schwarzsee lift","Schwarzsee cable car","Schwarzsee station","Schwarzsee gondola"],
 "Theodulpass":["Theodul pass","Theodule pass","Theodulpass","Theodol pass","Col de Théodule","Col de Theodule","Colle del Teodulo","Teodulo pass","Col du Théodule"],
 "Riffelsee":["Riffel lake","Riffel see","Riffelsee lake","Riffle lake","Riffelsee Matterhorn reflection"],
 "Dufourspitze":["Dufour peak","Dufour spitze","Dufourspitz","Punta Dufour","Monte Rosa summit","Monte Rosa"],
 "Liskamm Ostgipfel":["Liskamm","Lyskamm","Lyskamm east","Liskamm East","Liskamm east summit"],
 "Liskamm Westgipfel":["Lyskamm west","Liskamm West","Liskamm west summit"],
 "Pollux":["Polluce","Punta Polluce","Pollux peak"],"Castor":["Castore","Punta Castore","Castor peak"],
 "Dent d'Hérens":["Dent d Herens","Dent d'Herens","Dent Herens","Dent du Hérens","Tete d'Herens"],
 "Dent Blanche":["Dent Blanch","Dom Blanche","White Tooth"],
 "Zinalrothorn":["Zinal Rothorn","Zinalrot horn","Zinal Rot Horn"],
 "Ober Gabelhorn":["Obergabelhorn","Ober Gabel horn","Upper Gabelhorn"],
 "Rimpfischhorn":["Rimpfisch horn","Rimpfishorn","Rimpfish horn"],
 "Strahlhorn":["Strahl horn","Strallhorn"],
 "Zermatt (Matterhorn Glacier Paradise)":[],
 "Furi":["Furi gondola","Furi station"],
 "Rotenboden":["Roten boden","Rotenboden station","Rothenboden"],
 "Riffelberg":["Riffel berg","Riffelberg station"],
 "Plateau Rosa":["Testa Grigia","Plateau Rosa station","Platoo Rosa"],
 "Gandegghütte":["Gandegg hut","Gandegghutte","Gandegg Hütte","Gandeg hut"],
 "Rifugio Teodulo":["Teodulo hut","Theodul hut","Rifugio Teodulo CAI","Theodulhütte","Theodulhutte"],
 "Rifugio Guide del Cervino":["Guide del Cervino hut","Guides du Cervin hut","Plateau Rosa hut"],
 "Trockener Steg":["Trockener Steg station","Trockner Steg","Trockenersteg","Trocken Steg","Trockener Steg lift"],
 "Breithornpass":["Breithorn pass","Breithorn Pass","Colle del Breithorn"],
 "Stellisee":["Stelli lake","Stelli see","Stellisee lake"],"Grünsee":["Grunsee","Gruensee","Green lake","Grün see"],
 "Leisee":["Lei see","Lei lake"],
 "Blauherd":["Blau herd","Blauherd station"],"Sunnegga":["Sunega","Sunnegga station","Sunnegga Paradise"],
}
def rec(name,lat,lon,elev,kind,extra=()):
    al=set(auto_alias(name,kind))|set(CUR.get(name,[]))|set(extra); al.discard(name)
    return {"name":name,"aliases":sorted(al),"lat":round(lat,6),"lon":round(lon,6),"elevation_m":None if elev is None or (isinstance(elev,float) and math.isnan(elev)) else round(float(elev)),"kind":kind}
PL={}
RENAME={'Breithorn Occidentale / Westgipfel':'Breithorn / Breithorn Westgipfel / Breithorn Occidentale'}
def add(name,lat,lon,elev,kind,**kw):
    E,N=ll2en(lat,lon)
    if elev is None: 
        d=z(E,N); elev=None if math.isnan(d) else d
    PL[(name,kind)]=rec(name,lat,lon,elev,kind,kw.get("extra",()))
    if kw.get("outside"): PL[(name,kind)]["note"]="outside the 14x14 km DEM box (just east of it)"
inbox=lambda E,N: BOX[0]<=E<=BOX[2] and BOX[1]<=N<=BOX[3]
for e in peaks:
    t=e["tags"];
    if not t.get("name"): continue
    E,N=ll2en(e["lat"],e["lon"])
    if not inbox(E,N): continue
    if t.get("natural")=="peak":
        nm=RENAME.get(t["name"],t["name"]); parts=[x.strip() for x in nm.split(" / ")]
        add(parts[0],e["lat"],e["lon"],ele(e),"peak",extra=parts[1:]+([t["name"]] if t["name"]!=nm else []))
    elif t.get("natural")=="saddle" or t.get("mountain_pass"): add(t["name"],e["lat"],e["lon"],ele(e),"pass")
# huts
for e in pois:
    t=e["tags"]; lat,lon=el_ll(e)
    if t.get("tourism") in("alpine_hut","wilderness_hut") and t.get("name"):
        add(t["name"],lat,lon,ele(e),"hut")
# Monte Rosa hut from swisstopo
m=names["Monte Rosa Hütte"][0]; add("Monte-Rosa-Hütte",m["lat"],m["lon"],None,"hut",outside=not inbox(m["e"],m["n"]),extra=["Monte Rosa Hütte SAC","Monte Rosa Hut"])
# villages
for e in places:
    t=e["tags"]
    if e["type"]!="node" or not t.get("name"): continue
    lat,lon=e["lat"],e["lon"]
    if t.get("place") in("town","village","hamlet") : add(t["name"],lat,lon,None,"village")
    elif t.get("place")=="locality" and t["name"] in("Gornergrat","Rotenboden","Riffelberg","Blauherd","Sunnegga","Furgg","Riffelalp","Findeln"): add(t["name"],lat,lon,None,"village")
# lakes (dedupe by name, mean of centre)
lk={}
for e in places:
    t=e["tags"]
    if t.get("natural")=="water" and t.get("name"):
        lat,lon=el_ll(e); lk.setdefault(t["name"],[]).append((lat,lon))
for n,l in lk.items(): add(n,np.mean([a for a,b in l]),np.mean([b for a,b in l]),None,"lake")
# lifts: aerialway stations deduped by name
lf={}
for e in pois:
    t=e["tags"]
    if t.get("aerialway")=="station" and t.get("name") and "Photo" not in t["name"]:
        lat,lon=el_ll(e); lf.setdefault(t["name"],[]).append((lat,lon,ele(e)))
for n,l in lf.items():
    nn={"Schwarzsee":"Schwarzsee Paradise","Matterhorn Glacier Paradise":"Klein Matterhorn"}.get(n,n) if n!="Schwarzsee paradise" else "Schwarzsee Paradise"
    if (nn,"peak") in PL and nn=="Klein Matterhorn": nn="Klein Matterhorn lift"
    ev=[x[2] for x in l if x[2]]
    add(nn if nn!="Zermatt" else "Zermatt Matterhorn Express",np.mean([a for a,b,c in l]),np.mean([b for a,b,c in l]),max(ev) if ev else None,"lift")
add("Gornergrat station",45.9832,7.7822,3089,"lift")
add("Zermatt railway station",46.0207,7.7491,1604,"lift",extra=["Zermatt Bahnhof","Zermatt station","Zermatt train station"])
# Ensure required names
need=["Matterhorn","Hörnlihütte","Zermatt","Gornergrat","Breithorn","Monte-Rosa-Hütte","Klein Matterhorn","Schwarzsee","Theodulpass","Riffelsee"]
have={k[0] for k in PL}
for n in need: print("have",n,n in have)
# Schwarzsee lake vs hamlet: hamlet named Schwarzsee is a village record; lake record is separate (distinct kind)
out=sorted(PL.values(),key=lambda r:({"peak":0,"hut":1,"village":2,"lift":3,"pass":4,"lake":5}[r["kind"]],-(r["elevation_m"] or 0)))
json.dump(out,open(f"{OUT}/places.json","w"),indent=1,ensure_ascii=False)
from collections import Counter
print("places",len(out),Counter(r["kind"] for r in out))
# ===== routes =====
SAC_T={"hiking":"T1","mountain_hiking":"T2","demanding_mountain_hiking":"T3","alpine_hiking":"T4","demanding_alpine_hiking":"T5","difficult_alpine_hiking":"T6"}
def route(name,aliases,start,end,difficulty,desc,preset=None):
    if preset: pts=preset; sac=_s; wids=_w; da=db=0
    else:
        r=g.path(*start,*end)
        if r is None:
            print("no OSM-connected path at 30 m snap for",name,"- retrying with 150 m gap tolerance")
            r=build_graph(150).path(*start,*end)
        pts,da,db,wids,sac=r
        pts=with_ends(pts,start,end)
    L,A=stats(pts)
    interp=sum(math.dist(a[:2],b[:2]) for a,b in zip(pts,pts[1:]) if b[2])
    coords=[]
    zs=prof(pts)
    for (E,N,f),zz in zip(pts,zs): la,lo=en2ll(E,N); coords.append([round(lo,6),round(la,6),round(zz,1)])
    if name.startswith("Monte Rosa"): print("MRH ways sac:",[(w,g.wt.get(w,{}).get("sac_scale")) for w in sorted(wids) if g.wt.get(w,{}).get("sac_scale")])
    mx=max([SACRANK.index(s) for s in sac if s in SACRANK],default=None)
    note=(f"OSM path geometry (ways {sorted(wids)}). " if wids else "OSM path geometry (relation members). ")+(f"INTERPOLATED: {interp:.0f} m of straight-line connectors/gaps ({100*interp/max(1,L*1000):.0f}% of length). " if interp>1 else "No interpolated segments. ")+desc
    return {"type":"Feature","properties":{"name":name,"aliases":aliases,"length_km":round(L,2),"ascent_m":round(A),"difficulty":difficulty,"osm_sac_max":SAC_T.get(SACRANK[mx]) if mx is not None else None,"interpolated_m":round(interp),"osm_way_ids":sorted(wids)[:60],"note":note},"geometry":{"type":"LineString","coordinates":coords}}
hut=by_id[9070906905]; HE,HN=ll2en(*el_ll(hut))
mat=[e for e in peaks if e["tags"].get("name")=="Matterhorn"][0]; ME,MN=ll2en(*el_ll(mat))
mrh=names["Monte Rosa Hütte"][0]; MRE,MRN=mrh["e"],mrh["n"]
rot=names["Rotenboden"][0]; ROE,RON=rot["e"],rot["n"]
gg=ll2en(45.9832,7.7822); rs=names["Riffelsee"][0]
RT=[]
bt_pts=bt
RT.append(route("Hörnli ridge (Matterhorn)",["Hörnli ridge","Hornli ridge","Hörnligrat","Hornligrat","Hornli route","Matterhorn normal route","Matterhorn Swiss route","Cresta di Hörnli","Hörnli arête"],(HE,HN),(ME,MN),"AD / alpine grade III (UIAA II-III, exposed scrambling, fixed ropes); SAC T6 sections; for experienced mountaineers with a guide, 1,200 m of climbing","Hörnlihütte (3260 m) to the Matterhorn summit (4478 m).") )
RT.append(route("Breithorn normal route",["Breithorn","Breithorn route","Breithorn normal route","Breithorn Westgipfel route","Breithorn from Klein Matterhorn","Breithorn 4164","Breithorn Occidentale normal route"],(STE,STN),(SE,SN),"F-PD (glacier, SAC WS-; crevasses, short ridge); ~2.8 km, easiest 4000er","Klein Matterhorn cable-car station to the Breithorn Westgipfel (4164 m).",preset=bt_pts))
RT.append(route("Monte Rosa hut trail",["Monte Rosa hut trail","Monte Rosa Hütte Weg","Monte Rosa hut route","Weg zur Monte Rosa Hütte","Monte Rosa hut approach","Monte Rosa Hutte trail"],(ROE,RON),(MRE,MRN),"SAC T3-T4 alpine hiking with glacier crossing of the Gornergletscher (cairns, ladders); glacier equipment recommended","Rotenboden station to the Monte-Rosa-Hütte SAC (2883 m), about 4 h one way."))
RT.append(route("Gornergrat to Riffelsee",["Gornergrat Riffelsee","Gornergrat to Riffel lake","Riffelseeweg","Riffelsee trail","Gornergrat Riffelsee walk","Gornergrat Rotenboden Riffelsee"],gg,(rs["e"],rs["n"]),"T1-T2 easy mountain hike, well-marked, mostly downhill (~1 h)","Gornergrat station via Rotenboden to the Riffelsee (famous Matterhorn reflection)."))
json.dump({"type":"FeatureCollection","name":"Routes (OSM paths + swissALTI3D elevations)","credit":CRED,"features":RT},open(f"{OUT}/routes.geojson","w"),indent=1,ensure_ascii=False)
for f in RT: print(f["properties"]["name"],{k:f["properties"][k] for k in("length_km","ascent_m","osm_sac_max","interpolated_m")},len(f["geometry"]["coordinates"]))
