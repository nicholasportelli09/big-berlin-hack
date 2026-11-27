"""Build Breithorn normal route: OSM path graph (Overpass) joined by shortest path; gaps filled by straight interpolation, densified, elevations from local swissALTI3D 2 m tiles."""
import json, os, math, heapq, glob, rasterio, numpy as np
from pyproj import Transformer
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
fw=Transformer.from_crs(4326,2056,always_xy=True); bw=Transformer.from_crs(2056,4326,always_xy=True)
paths=json.load(open(f"{D}/osm_raw/paths.json"))["elements"]
def near(e1,n1,e2,n2): return math.hypot(e1-e2,n1-n2)
# nodes
nodes=[];adj={};way_of={}
def nid(lon,lat):
    return (round(lon,6),round(lat,6))
P={}  # nid -> (E,N)
edges={}
for w in paths:
    if w["type"]!="way": continue
    tg=w["tags"]
    if tg.get("highway") not in("path","track"): continue
    g=w["geometry"]; ids=[nid(p["lon"],p["lat"]) for p in g]
    for i,p in zip(ids,g): P.setdefault(i,fw.transform(p["lon"],p["lat"]))
    for a,b in zip(ids,ids[1:]):
        if a==b: continue
        d=near(*P[a],*P[b]); edges.setdefault(a,[]).append((b,d,w["id"])); edges.setdefault(b,[]).append((a,d,w["id"]))
# snap links between nearby endpoints of different ways in glacier area (<=25 m) so disconnected-by-one-node ways join
keys=[k for k in P if 2619000<P[k][0]<2627000 and 1085000<P[k][1]<1092500]
arr=np.array([P[k] for k in keys])
for i,k in enumerate(keys):
    d=np.hypot(arr[:,0]-arr[i,0],arr[:,1]-arr[i,1])
    for j in np.where((d<25)&(d>0))[0]:
        edges.setdefault(k,[]).append((keys[j],float(d[j])*3,-1))   # penalised
def dij(s,t):
    dist={s:0};prev={};h=[(0,s)]
    while h:
        d,u=heapq.heappop(h)
        if u==t: break
        if d>dist.get(u,1e18): continue
        for v,w,wid in edges.get(u,[]):
            nd=d+w
            if nd<dist.get(v,1e18): dist[v]=nd;prev[v]=(u,wid);heapq.heappush(h,(nd,v))
    if t not in dist: return None
    out=[t];ways=[]
    while out[-1]!=s: u,wid=prev[out[-1]]; ways.append(wid); out.append(u)
    return out[::-1],ways[::-1]
def nearest(E,N,maxd=400):
    d=np.hypot(arr[:,0]-E,arr[:,1]-N);i=int(d.argmin());return keys[i],float(d[i])
# anchors
ST=fw.transform(7.7291,45.9382)   # Klein Matterhorn / Matterhorn Glacier Paradise (OSM 11017749649 -> exact below)
nd=json.load(open(f"{D}/osm_raw/pois.json"))["elements"]
for e in nd:
    if e["id"]==11017749649: ST=fw.transform(e["lon"],e["lat"]); STll=(e["lat"],e["lon"])
SUM=fw.transform(*[(e["lon"],e["lat"]) for e in json.load(open(f"{D}/osm_raw/peaks.json"))["elements"] if e["tags"].get("name","").startswith("Breithorn Occidentale")][0])
print("station E,N",ST,"summit E,N",SUM)
s,ds=nearest(*ST); t,dt=nearest(*SUM); print("nearest path node to station",ds,"to summit",dt)
res=dij(s,t); print("osm connected:",bool(res))
if res:
    pts=[P[k] for k in res[0]]; print("ways used",sorted(set(res[1])),"n pts",len(pts))
    json.dump({"ways":res[1],"pts":pts},open(f"{D}/osm_raw/route_graph_result.json","w"))
