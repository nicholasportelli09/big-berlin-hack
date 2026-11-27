import requests, json, sys, time
UA={"User-Agent":"alpine-router-hackathon/0.1"}
MIRRORS=["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://overpass.kumi.systems/api/interpreter"]
def q(query, retries=3):
    last=None
    for i in range(retries):
        for m in MIRRORS:
            try:
                r=requests.post(m,data={"data":query},headers=UA,timeout=180)
                if r.status_code==200: return r.json()
                last=f"{m} {r.status_code} {r.text[:200]}"
            except Exception as e: last=f"{m} {e}"
        time.sleep(5)
    raise RuntimeError(last)
