"""One-off (24 Dec 2026, never merged): Preowned prices v the shop's own list, for the exact variant we link to."""
import json,collections,sys,time,re,hashlib
sys.path.insert(0,"scripts"); import live_pages as L, identity as I
d=json.load(open("data/products.json")); d=d if isinstance(d,list) else d["products"]
live={}
for pg in range(1,9):
    s,b=L._get(f"https://uk.callawaygolfpreowned.com/products.json?limit=250&page={pg}")
    ps=json.loads(b)["products"] if s==200 else []
    for x in ps: live[x["handle"]]=x
    if len(ps)<250: break
    time.sleep(1)
c=collections.Counter()
for p in d:
    if p["source"]!="awin-callawaypreowned": continue
    x=live.get(L.handle(p)); k=hashlib.sha1(I.listing_key(p).encode()).hexdigest()[:8]
    if not x: c["gone"]+=1; print("PGONE",k); continue
    m=re.search(r"variant=(\d+)",L.landing(p)); v=next((v for v in x["variants"] if m and str(v["id"])==m[1]),None)
    c["variant found" if v else "variant missing"]+=1
    av=[w for w in x["variants"] if w["available"]]; c["product buyable"]+=bool(av); w=v if v and v["available"] else (av[0] if av else None)
    if v: c[f"variant avail={v['available']} we say {p['inStock']}"]+=1; c["price same" if abs(float(v["price"])-p["salePrice"])<.01 else "price differs"]+=1
    if c["shown"]<14 and v and abs(float(v["price"])-p["salePrice"])>=.01: c["shown"]+=1; print("PDIFF",p["name"][:45],"|",p["condition"] if "condition" in p else None,p["salePrice"],p["retailPrice"],"| shop",v["title"],v["price"],v["compare_at_price"],v["available"])
print("PRE",len(live),dict(c)); x=next(iter(live.values())); print("PSAMPLE",json.dumps({k:x[k] for k in x if k not in("body_html","images")})[:900])
