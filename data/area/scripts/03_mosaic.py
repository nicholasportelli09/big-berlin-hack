"""Mosaic swissALTI3D / SWISSIMAGE tiles to the demo box and export terrain.bin, heightmap.png, slope.png, texture.jpg, terrain.json."""
import numpy as np, rasterio, glob, os, json, re
from PIL import Image
from pyproj import Transformer
Image.MAX_IMAGE_PIXELS=None
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
BOX=(2614000,1086000,2628000,1100000); CELL=10; SRC=2
W=H=(BOX[2]-BOX[0])//CELL
def mosaic(sub,bands,dtype,fill):
    n=(BOX[2]-BOX[0])//SRC
    out=np.full((bands,n,n),fill,dtype); got=0
    for f in glob.glob(f"{D}/terrain/raw/{sub}/*.tif"):
        with rasterio.open(f) as r:
            t=r.transform; x0,y0=t.c,t.f
            c0=int(round((x0-BOX[0])/SRC)); r0=int(round((BOX[3]-y0)/SRC))
            a=r.read()
            if a.shape[0]!=bands: a=a[:bands]
            h,w=a.shape[1:]
            rs,cs=max(r0,0),max(c0,0); re_,ce=min(r0+h,n),min(c0+w,n)
            if re_<=rs or ce<=cs: continue
            out[:,rs:re_,cs:ce]=a[:,rs-r0:re_-r0,cs-c0:ce-c0]; got+=1
    print(sub,"tiles used",got); return out
BOX=BOX[:3]+(BOX[3],)
dem=mosaic("swissalti3d",1,"float32",np.nan)[0]
dem[dem<-1000]=np.nan
k=CELL//SRC
blk=dem.reshape(H,k,W,k)
valid=np.isfinite(blk)
cnt=valid.sum((1,3)); s=np.where(valid,blk,0).sum((1,3))
h10=np.where(cnt>0,s/np.maximum(cnt,1),np.nan).astype("float32")
h10.astype("<f4").tofile(f"{D}/terrain/terrain.bin")
mn,mx=float(np.nanmin(h10)),float(np.nanmax(h10))
print("height min/max",mn,mx,"nan cells",int(np.isnan(h10).sum()),"of",h10.size)
tr=Transformer.from_crs(2056,4326,always_xy=True)
ll=tr.transform(BOX[0],BOX[1]); ur=tr.transform(BOX[2],BOX[3])
cred="Source: swisstopo"
json.dump({"crs":"EPSG:2056","minE":BOX[0],"minN":BOX[1],"maxE":BOX[2],"maxN":BOX[3],"grid_spacing_m":CELL,"width":W,"height":H,
 "dtype":"float32 little-endian","origin":"north-west corner, row-major, row 0 = north","nodata":"NaN","min_m":mn,"max_m":mx,"credit":cred},
 open(f"{D}/terrain/terrain.json","w"),indent=1)
# contract
nanm=np.isnan(h10)
png=np.where(nanm,0,np.round((h10-mn)/(mx-mn)*65535)).astype("<u2")
h10.astype("<f4").tofile(f"{D}/contract/heightmap.bin")
Image.fromarray(png.astype("uint16")).save(f"{D}/contract/heightmap.png")
json.dump({"bbox_lv95":list(BOX),"bbox_wgs84":[ll[0],ll[1],ur[0],ur[1]],"width":W,"height":H,"min_m":mn,"max_m":mx,"cell_m":CELL,
 "nodata_png_value":0,"heightmap_bin":"heightmap.bin","dtype":"float32le","bin_nodata":"NaN","nodata_note":"cells with no swissALTI3D coverage (Italian side) are encoded as 0; elevation = min_m + v/65535*(max_m-min_m)","credit":cred},
 open(f"{D}/contract/terrain.json","w"),indent=1)
# slope on 10 m grid
hz=np.where(nanm,np.nan,h10)
gy,gx=np.gradient(hz,CELL)
slope=np.degrees(np.arctan(np.hypot(gx,gy)))
rgba=np.zeros((H,W,4),np.uint8)
for lo,hi,col in [(30,35,(255,220,0,150)),(35,40,(255,130,0,170)),(40,45,(230,20,20,190)),(45,91,(120,0,90,210))]:
    m=(slope>=lo)&(slope<hi); rgba[m]=col
np.save(f"{D}/terrain/slope_deg.npy",np.nan_to_num(slope,nan=-1).astype("float32"))
Image.fromarray(rgba,"RGBA").save(f"{D}/contract/slope.png")
print("slope >30 deg fraction",float(np.nanmean(slope>=30)))
del dem,blk
img=mosaic("swissimage",3,"uint8",0)
im=Image.fromarray(np.transpose(img,(1,2,0))).resize((4096,4096),Image.LANCZOS)
im.save(f"{D}/terrain/texture.jpg",quality=88); im.save(f"{D}/contract/texture.jpg",quality=88)
print("done")
