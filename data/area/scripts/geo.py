"""Shared helpers: LV95 <-> WGS84, swissALTI3D 2 m sampler from raw tiles."""
import os, glob, re, math, numpy as np, rasterio
from pyproj import Transformer
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
fw=Transformer.from_crs(4326,2056,always_xy=True); bw=Transformer.from_crs(2056,4326,always_xy=True)
_tiles={}; _cache={}
for f in glob.glob(f"{D}/terrain/raw/swissalti3d/*.tif"):
    m=re.search(r"_(\d{4})-(\d{4})_2_2056",f)
    _tiles[(int(m.group(1)),int(m.group(2)))]=f
def _arr(k):
    if k not in _cache:
        with rasterio.open(_tiles[k]) as r: a=r.read(1).astype("float64")
        a[a<-1000]=np.nan; _cache[k]=a
    return _cache[k]
def z(E,N):
    """bilinear height (m) from 2 m swissALTI3D; NaN if no tile."""
    x=(E-1)/2.0; 
    # pixel centres at tile_origin + (i+0.5)*2
    def px(E,N):
        k=(int(E//1000),int(N//1000)); 
        if k not in _tiles: return np.nan
        a=_arr(k); c=(E-k[0]*1000)/2-0.5; r=((k[1]+1)*1000-N)/2-0.5
        return a,c,r
    out=[];wts=[]
    c0=math.floor((E-k0(E)) ) if False else None
    # sample 4 neighbours individually (handles tile edges)
    fx=((E/2.0)-0.5); fy=((N/2.0)-0.5); ix=math.floor(fx); iy=math.floor(fy); tx=fx-ix; ty=fy-iy
    vals=0;wsum=0
    for dx,wx in((0,1-tx),(1,tx)):
        for dy,wy in((0,1-ty),(1,ty)):
            e=(ix+dx)*2+1; n=(iy+dy)*2+1
            k=(int(e//1000),int(n//1000))
            if k not in _tiles: continue
            a=_arr(k); col=int((e-k[0]*1000)//2); row=int(((k[1]+1)*1000-n)//2)
            v=a[row,col]
            if np.isnan(v): continue
            vals+=v*wx*wy; wsum+=wx*wy
    return vals/wsum if wsum>0.999 else (vals/wsum if wsum>0 else float("nan"))
def zmax(E,N,r=20,step=2):
    best=float("nan")
    for dx in range(-r,r+1,step):
        for dy in range(-r,r+1,step):
            if dx*dx+dy*dy<=r*r:
                v=z(E+dx,N+dy)
                if not np.isnan(v) and (np.isnan(best) or v>best): best=v
    return best
def ll2en(lat,lon): return fw.transform(lon,lat)
def en2ll(E,N):
    lon,lat=bw.transform(E,N); return lat,lon
