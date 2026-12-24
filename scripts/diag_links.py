"""One-off (24 Dec 2026, never merged): test live_pages on Preowned, then sample every other shop's landing pages."""
import json,random,time,re,collections,sys
sys.path.insert(0,"scripts"); import live_pages as L
from urllib.parse import urlparse
d=json.load(open("data/products.json")); d=d if isinstance(d,list) else d["products"]
pre=[p for p in d if p["source"]=="awin-callawaypreowned"]
h=L.live_handles("uk.callawaygolfpreowned.com"); print("LIST",None if h is None else len(h)); 
if h: print("OURS live",sum(L.handle(p) in h for p in pre),"of",len(pre),"| in stock and gone",sum(L.handle(p) not in h and bool(p["inStock"]) for p in pre),"| out of stock and gone",sum(L.handle(p) not in h and not p["inStock"] for p in pre)); print("sample list",sorted(h)[:6]); print("sample gone",[L.handle(p) for p in pre if L.handle(p) not in h][:6])
k=L.keep_live(pre,"uk.callawaygolfpreowned.com","Callaway Preowned"); print("KEPT",len(k))
random.seed(12)
for src in sorted({p["source"] for p in d}-{"awin-callawaypreowned"}):
    items=[p for p in d if p["source"]==src and p.get("inStock")]; seen={}
    for p in random.sample(items,min(len(items),400)):
        u=L.landing(p).split("?")[0]
        if u and u not in seen: seen[u]=p["name"]
        if len(seen)>=18: break
    c=collections.Counter(); bad=[]
    for u,n in seen.items():
        s,b=L._get(u); c[s]+=1
        if s not in (200,403,0): bad.append((s,n[:50],urlparse(u).path[:70]))
        elif s==200:
            t=b.decode("utf-8","replace").lower()
            if re.search(r"out of stock|sold out",t) and not re.search(r"add to (cart|basket|bag)",t): c["looks sold out"]+=1
        time.sleep(1)
    print("SHOP",src,dict(c),bad[:5])
