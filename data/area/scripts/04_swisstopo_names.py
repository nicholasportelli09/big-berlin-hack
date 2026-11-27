"""Query swisstopo SearchServer (swissNAMES3D gazetteer) for named features; cache to osm_raw/swisstopo_names.json"""
import requests, json, os, sys, time
H={"User-Agent":"alpine-router-hackathon/0.1"}
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
QS=sys.argv[1:] or ["Breithorn","Klein Matterhorn","Gandegghütte","Testa Grigia","Plateau Rosa","Trockener Steg","Matterhorn Glacier Paradise","Schwarzsee","Hörnlihütte","Zermatt","Gornergrat","Monte Rosa Hütte","Theodulpass","Riffelsee","Theodulgletscher","Pollux","Castor","Liskamm","Riffelberg","Rotenboden","Furi","Stockhorn","Furggjoch","Rimpfischhorn","Strahlhorn","Dent d'Hérens","Zinalrothorn","Dent Blanche","Weisshorn","Ober Gabelhorn","Allalinhorn","Matterhorn","Cervino","Breithornpass","Kleines Matterhorn","Theodulhorn","Gobba di Rollin","Rifugio Guide del Cervino","Rifugio Teodulo","Gornergletscher","Unterrothorn","Oberrothorn","Wellenkuppe","Obergabelhorn","Täschhorn","Dom","Lenzspitze","Nadelhorn","Monte Rosa","Dufourspitze","Nordend","Zumsteinspitze","Signalkuppe","Parrotspitze","Ludwigshöhe","Schwarzhorn","Cima di Jazzi","Rimpfischhorn","Adlerhorn","Mont Blanc de Cheilon"]
out={}
for q in QS:
    for _try in range(8):
      try:
        r=requests.get("https://api3.geo.admin.ch/rest/services/api/SearchServer",params={"searchText":q,"type":"locations","origins":"gazetteer","sr":2056,"limit":8,"lang":"de"},headers=H,timeout=30); break
      except Exception as e: print("retry",q,str(e)[:60]); time.sleep(10)
    out[q]=[{"label":x["attrs"]["label"],"lat":x["attrs"]["lat"],"lon":x["attrs"]["lon"],"e":x["attrs"]["y"],"n":x["attrs"]["x"]} for x in r.json().get("results",[])]
p=f"{D}/osm_raw/swisstopo_names.json"
old=json.load(open(p)) if os.path.exists(p) else {}
old.update(out); json.dump(old,open(p,"w"),indent=1,ensure_ascii=False)
for q,v in out.items():
    print("##",q)
    for x in v[:4]: print("  ",x["label"],round(x["e"]),round(x["n"]))
