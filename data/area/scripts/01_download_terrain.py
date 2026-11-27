"""Download swissALTI3D 2 m and SWISSIMAGE 2 m tiles for the demo box (latest year per tile)."""
import requests, os, re, sys
from pyproj import Transformer
from concurrent.futures import ThreadPoolExecutor
H={"User-Agent":"alpine-router-hackathon/0.1"}
BOX=(2614000,1086000,2628000,1100000)
EXTRA=(2628000,1087000,2630000,1091000)   # extra strip east of the box so the Monte Rosa hut trail has elevations (raw only, not in the mosaic)
t=Transformer.from_crs(2056,4326,always_xy=True)
w=t.transform(BOX[0],BOX[1]); ne=t.transform(BOX[2],BOX[3])
bb=f"{w[0]-0.001},{w[1]-0.001},{ne[0]+0.001},{ne[1]+0.001}"
RAW=os.path.join(os.path.dirname(__file__),"..","terrain","raw")
def items(coll,bb=bb):
    url=f"https://data.geo.admin.ch/api/stac/v0.9/collections/{coll}/items"; params={"bbox":bb,"limit":100}
    out=[]
    while url:
        j=requests.get(url,params=params,headers=H,timeout=60).json(); out+=j["features"]
        url=next((l["href"] for l in j["links"] if l["rel"]=="next"),None); params=None
    return out
def pick(feats, gsd, exts):
    best={}
    for f in feats:
        m=re.search(r"_(\d{4})_(\d{4}-\d{4})",f["id"]); 
        if not m: continue
        yr,tile=m.groups()
        for k,a in f["assets"].items():
            if a.get("eo:gsd")==gsd and k.lower().endswith(exts) and not k.endswith(".zip"):
                if tile not in best or yr>best[tile][0]: best[tile]=(yr,k,a["href"])
    return best
def dl(args):
    sub,(tile,(yr,k,href))=args
    d=os.path.join(RAW,sub); os.makedirs(d,exist_ok=True); p=os.path.join(d,k)
    if os.path.exists(p) and os.path.getsize(p)>0: return
    for i in range(3):
        try:
            r=requests.get(href,headers=H,timeout=120); r.raise_for_status(); open(p,"wb").write(r.content); return
        except Exception as e: err=e
    print("FAILED",href,err)
if __name__=="__main__":
    t2=t.transform; a=t2(EXTRA[0],EXTRA[1]); b=t2(EXTRA[2],EXTRA[3]); bbx=f"{a[0]},{a[1]},{b[0]},{b[1]}"
    dem=pick(items("ch.swisstopo.swissalti3d")+items("ch.swisstopo.swissalti3d",bbx),2.0,(".tif",))
    img=pick(items("ch.swisstopo.swissimage-dop10")+items("ch.swisstopo.swissimage-dop10",bbx),2.0,(".tif",".jpg"))
    print("dem tiles",len(dem),"img tiles",len(img))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(dl,[("swissalti3d",x) for x in dem.items()]+[("swissimage",x) for x in img.items()]))
