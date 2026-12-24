"""One-off (24 Dec 2026, never merged): follow Callaway links hop by hop. Tracking ids are never printed."""
import json, random, re, time, urllib.request, urllib.error
from urllib.parse import urlparse, parse_qs, unquote, urljoin
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(NR)
UA = {"User-Agent": "GolfPriceAI-LinkCheck/1.0 (+https://golfpriceai.com)", "Accept": "text/html"}
def hop(u):
    try:
        r = op.open(urllib.request.Request(u, headers=UA), timeout=25); return r.status, None, r.read(300000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e: return e.code, e.headers.get("Location"), ""
    except Exception as e: return type(e).__name__, None, ""
def show(u):
    p = urlparse(u); return f"{p.netloc}{p.path[:70]} awc={'awc=' in p.query} params={sorted(parse_qs(p.query))}"
def follow(u):
    for i in range(9):
        s, loc, body = hop(u); print(f"   {s} {show(u)}")
        if not loc:
            t = re.search(r"<title[^>]*>(.*?)</title>", body, re.S); 
            js = re.search(r"(?:http-equiv=.refresh.{0,200}|location(?:\.href|\.replace)?\s*[=(].{0,160})", body[:20000], re.S | re.I)
            print("   title:", (t.group(1).strip()[:80] if t else None), "| js/meta redirect on Awin page:", bool(js) if "awin" in u else "-"); return
        u = urljoin(u, loc)
d = json.load(open("data/products.json")); d = d if isinstance(d, list) else d["products"]
random.seed(7)
from collections import Counter
pre = [p for p in d if p.get("source") == "awin-callawaypreowned"]
res = Counter()
for p in random.sample(pre, min(45, len(pre))):
    q = parse_qs(urlparse(p["affiliateUrl"]).query); u = (q.get("ued") or q.get("p"))[0]
    s1, loc, _ = hop(u); k = f"{s1}" + (" -> " + urlparse(loc).path[:30] if loc else ""); res[k] += 1
    print(k, p.get("inStock"), p["name"][:50]); time.sleep(1.2)
print("PREOWNED direct:", res.most_common())
print(hop("https://uk.callawaygolfpreowned.com/")[0], "homepage")
new = [p for p in d if p.get("source") == "awin-callaway"]
for name, rx in (("ODYSSEY", r"odyssey"), ("OUTLET", r"outlet"), ("MAIN", r"eu\.callawaygolf")):
    c = [p for p in new if re.search(rx, unquote(p["affiliateUrl"]) if name != "MAIN" else p["name"] + unquote(p["affiliateUrl"]), re.I)] or (new if name == "MAIN" else [])
    print(f"\n=== {name}: {len(c)}")
    for p in random.sample(c, min(4, len(c))): print(" *", p["name"][:60]); follow(p["affiliateUrl"]); time.sleep(2)
