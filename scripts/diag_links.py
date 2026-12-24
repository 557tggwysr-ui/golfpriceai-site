"""One-off (24 Dec 2026, never merged): what's on Callaway Preowned's own public list."""
import json,sys,time,collections
sys.path.insert(0,"scripts"); import live_pages as L
out={}
for pg in range(1,6):
    s,b=L._get(f"https://uk.callawaygolfpreowned.com/products.json?limit=250&page={pg}"); ps=json.loads(b)["products"] if s==200 else []
    for x in ps: out[x["handle"]]=x
    if len(ps)<250: break
    time.sleep(1)
for h,x in out.items():
    av=[v for v in x["variants"] if v.get("available")]; m=min(av or x["variants"],key=lambda v:float(v["price"]))
    print("ROW",json.dumps([h,x["title"],x.get("product_type"),[t for t in x["tags"]],float(m["price"]),m.get("option1"),m.get("option2"),len(av),(x["images"] or [{}])[0].get("src")]))
