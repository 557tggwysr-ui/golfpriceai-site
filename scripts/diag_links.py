"""One-off (24 Dec 2026, never merged): departed listings as short codes, and Preowned prices v the shop's own list."""
import json,collections,sys,io,contextlib,hashlib,urllib.request,time
sys.path.insert(0,"scripts"); import live_pages as L, update_deals as U, identity as I
d=json.load(open("data/products.json")); d=d if isinstance(d,list) else d["products"]
fresh=[]
for n in "clickgolf majorgolf callaway affordablegolf scottsdalegolf payntr clarkesgolf ogio clubhousegolf".split():
    with contextlib.redirect_stdout(io.StringIO()): fresh+=getattr(U,f"fetch_awin_{n}_deals")()
with contextlib.redirect_stdout(io.StringIO()): dd=U.dedupe_products(fresh)
ded={I.listing_key(p) for p in dd}
h=[hashlib.sha1(I.listing_key(p).encode()).hexdigest()[:8] for p in d if I.listing_key(p) not in ded and p["source"]!="awin-callawaypreowned"]
for i in range(0,len(h),40): print("HASH","".join(h[i:i+40]))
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
    x=live.get(L.handle(p))
    if not x: c["gone"]+=1; print("PGONE",hashlib.sha1(I.listing_key(p).encode()).hexdigest()[:8]); continue
    av=[float(v["price"]) for v in x["variants"] if v.get("available")]; al=[float(v["price"]) for v in x["variants"]]
    m=min(av) if av else None; c["live, buyable" if av else "live, sold out"]+=1; c["we say in stock" if p["inStock"] else "we say out"]+=bool(av)
    if av: c["price same" if abs(m-p["price"])<.01 else "ours lower" if p["price"]<m else "ours higher"]+=1; c["ours within range"]+= min(av)<=p["price"]<=max(av)
    if av and abs(m-p["price"])>=.01 and c["shown"]<12: c["shown"]+=1; print("PDIFF",p["name"][:50],p["price"],p.get("originalPrice"),sorted(set(av))[:6],x["variants"][0].get("title"))
print("PRE",len(live),dict(c)); print("NEW handles we lack",len(set(live)-{L.handle(p) for p in d if p["source"]=="awin-callawaypreowned"}))
