"""One-off (24 Dec 2026, never merged): which catalogue listings have left their shop's feed? Reads only, saves nothing."""
import json,random,time,re,collections,sys,urllib.request,urllib.error,io,contextlib
sys.path.insert(0,"scripts"); import live_pages as L, update_deals as U, identity as I
d=json.load(open("data/products.json")); d=d if isinstance(d,list) else d["products"]
F={"awin-"+n:getattr(U,f"fetch_awin_{n}_deals") for n in "clickgolf majorgolf callaway affordablegolf scottsdalegolf payntr clarkesgolf ogio clubhousegolf".split()}
fresh=[]
for s,f in F.items():
    b=io.StringIO()
    with contextlib.redirect_stdout(b): r=f()
    print("FEED",s,len(r)); fresh+=r
with contextlib.redirect_stdout(io.StringIO()): dd=U.dedupe_products([dict(x) for x in fresh])
raw={I.listing_key(p) for p in fresh}; ded={I.listing_key(p) for p in dd}
def base(u): return u.split("?")[0].rstrip("/").lower()
feedurls=collections.defaultdict(set)
for p in fresh: feedurls[p["source"]].add(base(L.landing(p) or p.get("_mpu") or ""))
def ua_get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"GolfPriceAI-LinkCheck/1.0 (+https://golfpriceai.com)","Accept":"text/html"}),timeout=25); return r.status,r.geturl(),r.read(400000).decode("utf-8","replace")
    except urllib.error.HTTPError as e: return e.code,"",""
    except Exception as e: return type(e).__name__,"",""
random.seed(4)
for s in sorted({p["source"] for p in d}):
    a=[p for p in d if p["source"]==s]; g=[p for p in a if I.listing_key(p) not in ded]
    st=[p for p in g if p.get("inStock")]; other=[p for p in st if I.listing_key(p) in raw]
    link=[p for p in st if L.landing(p) and base(L.landing(p)) in feedurls[s]]
    print(f"GONE {s}: site {len(a)}, not in tonight's list {len(g)}, of those shown in stock {len(st)}; name still in raw feed {len(other)}; page still in feed under another name {len(link)}; cats {dict(collections.Counter(p.get('category') for p in st).most_common(6))}")
    print("   eg",[p["name"][:55] for p in random.sample(st,min(4,len(st)))])
    for lab,pool in (("LEFT",[p for p in st if p not in link][:4000]),("IN",[p for p in a if I.listing_key(p) in ded and p.get("inStock")][:4000])):
        c=collections.Counter()
        for p in random.sample(pool,min(10,len(pool))):
            u=L.landing(p)
            if not u: c["nolink"]+=1; continue
            k,to,b=ua_get(u); 
            if k==200:
                t=b.lower(); k="moved" if base(to)!=base(u) else ("soldout" if re.search(r"schema.org/outofstock|sold out|out of stock",t) and not re.search(r"schema.org/instock",t) else "ok")
            c[k]+=1; time.sleep(1.2)
        print("   PAGES",lab,dict(c))
