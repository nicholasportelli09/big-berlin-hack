"""Build route.gpx, waypoints/peaks/pois geojson, contract/places.json and contract/routes.geojson from osm_raw/* + swisstopo names + local swissALTI3D."""
import json, os, math, heapq, unicodedata, datetime, numpy as np, requests, time
from geo import *
H={"User-Agent":"alpine-router-hackathon/0.1"}
OSM=f"{D}/osm_raw"; J=lambda n: json.load(open(f"{OSM}/{n}.json"))
BOX=(2614000,1086000,2628000,1100000)
SUMMIT_LL=None
def r1(x): return None if x is None or (isinstance(x,float) and math.isnan(x)) else round(float(x),1)
# ---------- OSM element loading ----------
def el_ll(e):
    if e["type"]=="node": return e["lat"],e["lon"]
    c=e["center"]; return c["lat"],c["lon"]
def ele(e):
    v=e["tags"].get("ele")
    if v is None: return None
    try: return float(str(v).replace(",",".").split()[0])
    except: return None
pois=J("pois")["elements"]; peaks=J("peaks")["elements"]; peaks_w=J("peaks_wide")["elements"]; places=J("places")["elements"]
names=json.load(open(f"{OSM}/swisstopo_names.json"))
by_id={e["id"]:e for e in pois+peaks+peaks_w}
summit=by_id[[e["id"] for e in peaks if e["tags"].get("name","").startswith("Breithorn Occidentale")][0]]
SE,SN=ll2en(*el_ll(summit)); print("summit",SE,SN)
def alt_for(E,N,tag=None):
    d=z(E,N)
    return (tag if tag is not None else d), d
def prop_pt(name,E,N,tagele=None,**kw):
    lat,lon=en2ll(E,N); a,d=alt_for(E,N,tagele)
    p=dict(name=name,altitude_m=r1(a) if a is not None else None,lat=round(lat,6),lon=round(lon,6),lv95_e=round(E,1),lv95_n=round(N,1)); p.update(kw)
    if d is not None and not math.isnan(d) and tagele is not None and abs(d-tagele)>3: p["dem_m"]=r1(d)
    return p
def feat(p): return {"type":"Feature","properties":p,"geometry":{"type":"Point","coordinates":[p["lon"],p["lat"]]+([p["altitude_m"]] if p.get("altitude_m") is not None else [])}}
def fc(fs,**meta): return {"type":"FeatureCollection",**meta,"features":fs}
CRED="Contains OSM data (c) OpenStreetMap contributors, ODbL; elevation: swisstopo swissALTI3D (Source: swisstopo)"
# ---------- path graph ----------
SACRANK=["hiking","mountain_hiking","demanding_mountain_hiking","alpine_hiking","demanding_alpine_hiking","difficult_alpine_hiking"]
class G:
    def __init__(s):
        s.P={};s.edges={};s.wt={}
    def add_way(s,wid,geom,tags):
        ids=[(round(p["lon"],6),round(p["lat"],6)) for p in geom]
        for i,p in zip(ids,geom): s.P.setdefault(i,ll2en(p["lat"],p["lon"]))
        s.wt[wid]=tags
        for a,b in zip(ids,ids[1:]):
            if a==b: continue
            d=math.dist(s.P[a],s.P[b]); s.edges.setdefault(a,{})[b]=(d,wid); s.edges.setdefault(b,{})[a]=(d,wid)
    def finalize(s,snap=30):
        s.keys=list(s.P); s.arr=np.array([s.P[k] for k in s.keys])
        # penalised links between close nodes of different ways (gaps in OSM), flagged wid=-1
        from collections import defaultdict
        cell=defaultdict(list)
        for i,(E,N) in enumerate(s.arr): cell[(int(E//snap),int(N//snap))].append(i)
        for i,(E,N) in enumerate(s.arr):
            for dx in(-1,0,1):
                for dy in(-1,0,1):
                    for j in cell.get((int(E//snap)+dx,int(N//snap)+dy),[]):
                        if j<=i: continue
                        d=math.dist(s.arr[i],s.arr[j])
                        if 0<d<=snap:
                            a,b=s.keys[i],s.keys[j]
                            if b not in s.edges.get(a,{}):
                                s.edges.setdefault(a,{})[b]=(d*4,-1); s.edges.setdefault(b,{})[a]=(d*4,-1)
    def nearest(s,E,N):
        d=np.hypot(s.arr[:,0]-E,s.arr[:,1]-N); i=int(d.argmin()); return s.keys[i],float(d[i])
    def path(s,E0,N0,E1,N1):
        a,da=s.nearest(E0,N0); b,db=s.nearest(E1,N1)
        dist={a:0};prev={};h=[(0,a)]
        while h:
            d,u=heapq.heappop(h)
            if u==b: break
            if d>dist.get(u,1e18): continue
            for v,(w,wid) in s.edges.get(u,{}).items():
                if d+w<dist.get(v,1e18): dist[v]=d+w;prev[v]=(u,wid);heapq.heappush(h,(d+w,v))
        if b not in dist: return None
        seq=[b];wids=[]
        while seq[-1]!=a: u,w=prev[seq[-1]];wids.append(w);seq.append(u)
        seq=seq[::-1];wids=wids[::-1]
        pts=[(s.P[k][0],s.P[k][1],False) for k in seq]   # 3rd: segment leading INTO this point is interpolated
        for i,w in enumerate(wids):
            if w==-1: pts[i+1]=(pts[i+1][0],pts[i+1][1],True)
        sac=[s.wt[w].get("sac_scale") for w in set(wids) if w!=-1 and w in s.wt]
        return pts,da,db,set(wids)-{-1},sac
def build_graph(snap=30):
    g=G()
    for w in J("paths")["elements"]:
        if w["type"]=="way" and w["tags"].get("highway") in("path","track","footway","steps"): g.add_way(w["id"],w["geometry"],w["tags"])
    for rf in ["route_rels"]+(["paths_east"] if os.path.exists(f"{OSM}/paths_east.json") else []):
        for e in J(rf)["elements"]:
            if e["type"]=="relation":
                for m in e["members"]:
                    if m["type"]=="way" and m.get("geometry"): g.add_way(m["ref"],m["geometry"],{})
            elif e["type"]=="way": g.add_way(e["id"],e["geometry"],e["tags"])
    g.finalize(snap); return g
def densify(pts,step=25):
    out=[pts[0]]
    for a,b in zip(pts,pts[1:]):
        d=math.dist(a[:2],b[:2]); n=max(1,int(math.ceil(d/step)))
        for i in range(1,n+1):
            t=i/n; out.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,b[2]))
    return out
def with_ends(pts,start,end,tol=3):
    """prepend/append straight connectors (flagged interpolated) when the endpoints are not on the path"""
    out=list(pts)
    if math.dist(start,out[0][:2])>tol: out.insert(0,(start[0],start[1],False)); out[1]=(out[1][0],out[1][1],True)
    if math.dist(end,out[-1][:2])>tol: out.append((end[0],end[1],True))
    return out
def prof(pts):
    zs=[z(E,N) for E,N,_ in pts]
    # fill NaNs by previous
    for i,v in enumerate(zs):
        if math.isnan(v): zs[i]=zs[i-1] if i else 0
    return zs
def stats(pts):
    d=densify(pts,20); zs=prof(d)
    sm=[np.mean(zs[max(0,i-2):i+3]) for i in range(len(zs))]
    asc=sum(max(0,b-a) for a,b in zip(sm,sm[1:]))
    L=sum(math.dist(a[:2],b[:2]) for a,b in zip(d,d[1:]))
    return L/1000,asc
# =================== BREITHORN ROUTE ===================
g=build_graph()
station=by_id[11017749649]; STE,STN=ll2en(*el_ll(station))
res=g.path(STE,STN,SE,SN); pts,da,db,wids,sac=res
print("start->first node m",da,"last->summit m",db,"ways",wids)
bt=with_ends(pts,(STE,STN),(SE,SN))
bt_d=densify(bt,25)
zs=prof(bt_d)
interp_len=sum(math.dist(a[:2],b[:2]) for a,b in zip(bt_d,bt_d[1:]) if b[2])
tot_len=sum(math.dist(a[:2],b[:2]) for a,b in zip(bt_d,bt_d[1:]))
print("breithorn len",tot_len,"interp",interp_len,"z range",min(zs),max(zs))
now="2026-11-27T00:00:00Z"
def trkpts(seq,zl,ind):
    s=[]
    for (E,N,f),zz in zip(seq,zl):
        la,lo=en2ll(E,N); s.append(f'      <trkpt lat="{la:.7f}" lon="{lo:.7f}"><ele>{zz:.1f}</ele></trkpt>')
    return "\n".join(s)
def segs(seq,zl):
    """split into trkseg groups of consecutive interpolated / OSM-derived points"""
    out=[];cur=[0]
    for i in range(1,len(seq)):
        if seq[i][2]!=seq[cur[-1]+0][2] and False: pass
    # group by flag of incoming segment; first point joins the first group
    groups=[];cur=[0];flag=seq[1][2] if len(seq)>1 else False
    for i in range(1,len(seq)):
        if seq[i][2]==flag: cur.append(i)
        else:
            groups.append((flag,cur)); cur=[cur[-1],i]; flag=seq[i][2]
    groups.append((flag,cur)); return groups
def trk(name,desc,seq,zl):
    x=f"  <trk>\n    <name>{name}</name>\n    <desc>{desc}</desc>\n"
    for flag,idx in segs(seq,zl):
        x+=f"    <!-- {'INTERPOLATED straight-line connector (not mapped in OSM)' if flag else 'OSM-mapped path geometry (way ids '+','.join(map(str,sorted(wids)))+')'} -->\n    <trkseg>\n"
        x+="\n".join(f'      <trkpt lat="{en2ll(seq[i][0],seq[i][1])[0]:.7f}" lon="{en2ll(seq[i][0],seq[i][1])[1]:.7f}"><ele>{zl[i]:.1f}</ele></trkpt>' for i in idx)
        x+="\n    </trkseg>\n"
    return x+"  </trk>\n"
# descent: reverse; interpolation flag belongs to the segment into the next point, so shift
rev=bt_d[::-1]; zrev=zs[::-1]
flags=[p[2] for p in bt_d]; rflags=[False]+[flags[len(flags)-1-i] for i in range(len(flags)-1)]
rev=[(rev[i][0],rev[i][1],rflags[i]) for i in range(len(rev))]
desc_common=("Breithorn (Westgipfel, 4164 m) normal route from Klein Matterhorn / Matterhorn Glacier Paradise. "
 f"Geometry: OpenStreetMap path ways {sorted(wids)} (survey 2025-08-25 for the glacier part; sac_scale alpine_hiking/demanding_alpine_hiking, surface ice). "
 f"INTERPOLATED: straight connector of {da:.0f} m from the cable-car station node to the first mapped path node"
 + (f" and {db:.0f} m to the summit node" if db>3 else "") +
 f"; OSM vertices densified linearly to max 25 m spacing. Elevations: swissALTI3D 2 m (swisstopo). Crevasse positions and glacier conditions change every season - the track is not a safe-route guarantee. Built 2026-11-27.")
gpx=('<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="alpine-router-hackathon/0.1" xmlns="http://www.topografix.com/GPX/1/1">\n'
 f'  <metadata><name>Breithorn normal route (Klein Matterhorn - Westgipfel)</name><desc>{desc_common}</desc>'
 '<author><name>alpine-router area pack</name></author><copyright author="OpenStreetMap contributors / swisstopo"><year>2026</year><license>https://www.openstreetmap.org/copyright</license></copyright><time>'+now+'</time></metadata>\n')
GW=[]  # waypoints chosen later
body=trk("Breithorn normal route - ascent","From Klein Matterhorn station to Breithorn Westgipfel. "+desc_common,bt_d,zs)
body+=trk("Breithorn normal route - descent","Same way back (reverse of the ascent track). "+desc_common,rev,zrev)
# ---- waypoints ----
cum=[0]
for a,b in zip(bt_d,bt_d[1:]): cum.append(cum[-1]+math.dist(a[:2],b[:2]))
def at_height(target,after=0):
    for i in range(after,len(zs)):
        if zs[i]>=target: return i
def at_dist(d):
    return min(range(len(cum)),key=lambda i:abs(cum[i]-d))
W=[]
def wp(name,E,N,note,tag=None,typ=None,**kw):
    p=prop_pt(name,E,N,tag,note=note,**kw); W.append(p); return p
wp("Klein Matterhorn station (Matterhorn Glacier Paradise)",STE,STN,"Top cable-car station, start of the route; altitude is the OSM-tagged 3883 m (DEM at the node: ~3824 m).",tag=ele(station))
i=1+next(i for i,p in enumerate(bt_d) if not p[2] and i>0)-1
gi=next(i for i,p in enumerate(bt_d) if i>0 and not p[2])
wp("Glacier entry (first mapped path node)",bt_d[gi][0],bt_d[gi][1],"First OSM-mapped path point below the station: ramp ends, you step onto the Theodul glacier; rope up and put on crampons here.")
pl=at_dist(cum[-1]*0.30)
wp("Breithorn plateau",bt_d[pl][0],bt_d[pl][1],"Flat glacier plateau at about 3790 m, easy walking; wide route, keep clear of crevasse-prone margins.")
ba=at_height(3900)
wp("Bergschrund / crevasse zone below SW flank",bt_d[ba][0],bt_d[ba][1],"Where the plateau meets the SW flank (about 3900 m): crevasses/bergschrund usually here and the slope steepens; exact position varies by season (approximate).")
ss=at_height(4040)
wp("Start of summit slope / ridge",bt_d[ss][0],bt_d[ss][1],"Steepest part of the SW flank (about 30-35 deg) leading to the west summit ridge at about 4040 m.")
rg=at_height(4125)
wp("Summit ridge (corniced, exposed)",bt_d[rg][0],bt_d[rg][1],"Final narrow ridge to the summit at about 4125 m; cornice and exposure on the north side.")
wp("Breithorn Westgipfel (summit)",SE,SN,"Summit of the Breithorn (Western), 4164 m; Swiss-Italian border.",tag=ele(summit))
# escape options
byname=lambda n,t=None:[e for e in pois+peaks if e["tags"].get("name")==n and (t is None or e["tags"].get("ele"))][0]
gh=names["Gandegghütte"][0]; wp("Gandegghütte",gh["e"],gh["n"],"SAC hut near Trockener Steg (mountain restaurant/hut, normally seasonal, check opening); swisstopo building position.",tag=ele(by_id[332895975]))
tg=names["Testa Grigia"]; tgl=[x for x in tg if "Hauptgipfel" in x["label"]][0]
pr=by_id[60356687]; E,N=ll2en(*el_ll(pr)); wp("Testa Grigia / Plateau Rosa (lift station)",E,N,"Italian-side cable-car/ski-lift station on the Plateau Rosa (3480 m), open escape / descent towards Cervinia; Rifugio Guide del Cervino is next to it.",tag=ele(pr))
E,N=ll2en(*el_ll(by_id[60356684])); wp("Rifugio Guide del Cervino",E,N,"Italian hut at Plateau Rosa/Testa Grigia (3480 m), in the immediate vicinity of the lift.",tag=ele(by_id[60356684]))
E,N=ll2en(*el_ll(by_id[3412059221])); wp("Trockener Steg (lift station)",E,N,"Middle station of the Matterhorn Glacier Ride cable car (2929 m); Gandegghuette is nearby. Lowest escape by cable car.",tag=2929.0)
bp=[e for e in peaks if e["tags"].get("name")=="Breithornpass"][0]; E,N=ll2en(*el_ll(bp)); wp("Breithornpass (saddle)",E,N,"Saddle south-west of the summit on the Swiss-Italian border (OSM tag 3814 m); alternative approach/escape towards Italy.",tag=ele(bp))
E,N=ll2en(*el_ll([e for e in peaks if e["tags"].get("name")=="Theodulpass"][0])); wp("Theodulpass (Colle del Teodulo)",E,N,"Glacier pass 3295 m between Zermatt and Cervinia, Rifugio Teodulo just south; long escape on the Theodul glacier.",tag=3295.0)
# fill a pending lock: Klein Matterhorn peak? skip (same as station)
json.dump(fc([feat(p) for p in W],name="Breithorn route waypoints",credit=CRED),open(f"{D}/waypoints.geojson","w"),indent=1,ensure_ascii=False)
gpx+="".join(f'  <wpt lat="{p["lat"]}" lon="{p["lon"]}"><ele>{p["altitude_m"]}</ele><name>{p["name"].replace("&","and")}</name><desc>{p["note"].replace("&","and")}</desc></wpt>\n' for p in W)
gpx+=body+"</gpx>\n"
open(f"{D}/route.gpx","w").write(gpx)
# route stats
bL,bA=stats(bt)
print("breithorn L km",bL,"asc",bA, "waypoints",len(W))
# =================== PEAKS ===================
SUMLL=en2ll(SE,SN)
def dkm(E,N): return math.hypot(E-SE,N-SN)/1000
PK={}
for e in peaks+peaks_w:
    t=e["tags"]
    if t.get("natural")!="peak" or not t.get("name") or e["type"]!="node": continue
    E,N=ll2en(e["lat"],e["lon"]); d=dkm(E,N)
    if d>15.5: continue
    PK[e["id"]]=(t["name"],E,N,ele(e),e["id"])
feats=[]
for pid,(n,E,N,a,i) in PK.items():
    dem=z(E,N)
    p=prop_pt(n,E,N,a if a is not None else None,source=f"OSM natural=peak node {i}",dist_from_summit_km=round(dkm(E,N),2))
    feats.append(p)
# add swisstopo gazetteer peaks that OSM lacked
extra=["Allalinhorn","Weisshorn","Täschhorn","Dom","Alphubel","Lenzspitze","Nadelhorn","Dent d'Hérens","Zinalrothorn","Obergabelhorn","Rimpfischhorn","Dent Blanche","Castor","Pollux"]
have={p["name"].lower() for p in feats}
def getj(url,params,tries=10):
    last=None
    for i in range(tries):
        try: return requests.get(url,params=params,headers=H,timeout=30).json()
        except Exception as ex: last=ex; time.sleep(6)
    raise last
def height_api(E,N):
    for i in range(4):
        try:
            return float(getj("https://api3.geo.admin.ch/rest/services/height",{"easting":E,"northing":N,"sr":2056})["height"])
        except Exception as ex: time.sleep(5)
SEARCH_ALIAS={"Weisshorn":"Weisshorn Randa","Dom":"Dom Täsch","Alphubel":"Alphubel Täsch","Täschhorn":"Täschhorn","Lenzspitze":"Lenzspitze","Nadelhorn":"Nadelhorn"}
for q in ["Allalinhorn","Weisshorn","Täschhorn","Dom","Alphubel","Lenzspitze","Nadelhorn"]:
    if q.lower() in have: continue
    qq=SEARCH_ALIAS.get(q,q)
    res=getj("https://api3.geo.admin.ch/rest/services/api/SearchServer",{"searchText":qq,"type":"locations","origins":"gazetteer","sr":2056,"limit":10,"lang":"de"})["results"]
    for r in res:
        l=r["attrs"]["label"]
        if ("Gipfel" in l) and q in l and "(VS)" in l:
            E,N=r["attrs"]["y"],r["attrs"]["x"]; d=dkm(E,N)
            if d<=21:
                a=height_api(E,N); lat,lon=en2ll(E,N)
                feats.append(dict(name=q,altitude_m=a,lat=round(lat,6),lon=round(lon,6),lv95_e=round(E,1),lv95_n=round(N,1),source="swisstopo swissNAMES3D (SearchServer) + height service",dist_from_summit_km=round(d,2)))
                print("added swisstopo peak",q,a,round(d,1)); break
feats.sort(key=lambda p:-(p["altitude_m"] or 0))
for p in feats: p.setdefault("note","")
json.dump(fc([feat(p) for p in feats],name="Peaks within ~15 km of the Breithorn",credit=CRED),open(f"{D}/peaks.geojson","w"),indent=1,ensure_ascii=False)
print("peaks",len(feats))
# =================== POIs ===================
route_xy=np.array([(p[0],p[1]) for p in bt_d])
def dist_route(E,N): return float(np.hypot(route_xy[:,0]-E,route_xy[:,1]-N).min())/1000
pf=[]
for e in pois:
    t=e["tags"]; lat,lon=el_ll(e); E,N=ll2en(lat,lon); dr=dist_route(E,N)
    if dr>8: continue
    if t.get("tourism") in("alpine_hut","wilderness_hut"): typ="hut" if t["tourism"]=="alpine_hut" else "wilderness_hut"
    elif t.get("amenity")=="shelter" or t.get("amenity")=="drinking_water": typ="shelter" if t["amenity"]=="shelter" else "drinking_water"
    elif t.get("natural")=="spring": typ="spring"
    elif t.get("aerialway")=="station": typ="lift_station"
    elif t.get("railway")=="station": typ="railway_station"
    elif t.get("emergency"): typ=t["emergency"]
    elif t.get("tourism")=="viewpoint": typ="viewpoint"
    else: typ="other"
    p=prop_pt(t.get("name") or f"({typ})",E,N,ele(e),type=typ,dist_to_route_km=round(dr,2),osm=f'{e["type"]}/{e["id"]}')
    for k in("phone","contact:phone","website","contact:website","opening_hours","operator","capacity","description","wikipedia"):
        if k in t: p[k.replace("contact:","")]=t[k]
    pf.append(p)
pf.sort(key=lambda p:p["dist_to_route_km"])
json.dump(fc([feat(p) for p in pf],name="POIs within 8 km of the Breithorn route",credit=CRED),open(f"{D}/pois.geojson","w"),indent=1,ensure_ascii=False)
from collections import Counter
print("pois",len(pf),Counter(p["type"] for p in pf))
json.dump({"bt_len_km":bL,"bt_asc":bA,"interp_m":interp_len,"tot_m":tot_len,"ways":sorted(wids),"da":da,"db":db,"zmin":min(zs),"zmax":max(zs),"sac":sac},open(f"{OSM}/build_stats.json","w"))
