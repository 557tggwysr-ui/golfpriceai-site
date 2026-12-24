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
random.seed(24)
for name, mark, n in (("PREOWNED", "uk.callawaygolfpreowned.com", 6), ("ODYSSEY", "odysseyeu.callawaygolf.com", 4), ("MAIN", "%2F%2Feu.callawaygolf.com", 4), ("OUTLET", "outlet", 3)):
    c = [p for p in d if mark in str(p.get("affiliateUrl")) and "awin1" in str(p.get("affiliateUrl")) and (name != "OUTLET" or "callaway" in str(p.get("affiliateUrl")).lower())]
    print(f"\n=== {name}: {len(c)} links")
    for p in random.sample(c, min(n, len(c))):
        a = p["affiliateUrl"]; print(" *", p["name"][:60]); print("  via Awin"); follow(a); time.sleep(2)
        q = parse_qs(urlparse(a).query); t = (q.get("ued") or q.get("p") or [None])[0]
        if t: print("  direct"); follow(t); time.sleep(2)
