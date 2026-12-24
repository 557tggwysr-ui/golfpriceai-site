"""Throwaway check on the diag/search-exposure branch, never merge. Prints which pages Google shows, as names and index numbers only."""
import json, os, collections, re
from datetime import date, timedelta
from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession
s = AuthorizedSession(service_account.Credentials.from_service_account_info(json.loads(os.environ["GSC_SERVICE_ACCOUNT_JSON"]), scopes=["https://www.googleapis.com/auth/webmasters.readonly"]))
def q(dims, a, b, **k):
    for prop in ("sc-domain:golfpriceai.com", "https://golfpriceai.com/"):
        out, st = [], 0
        while True:
            r = s.post(f"https://searchconsole.googleapis.com/webmasters/v3/sites/{prop.replace(':','%3A').replace('/','%2F')}/searchAnalytics/query", json=dict(startDate=str(a), endDate=str(b), dimensions=dims, rowLimit=25000, startRow=st, dataState="all", **k), timeout=90)
            if r.status_code == 403: break
            r.raise_for_status(); g = r.json().get("rows", []); out += g; st += 25000
            if len(g) < 25000: return out
    return []
def sec(u):
    p = re.sub(r"https?://[^/]+/", "", u).split("#")[0].split("?")[0].strip("/").split("/")
    if p[0] != "prices": return p[0] or "home"
    return "prices/" + p[1] if len(p) > 1 and p[1] in ("used", "brands", "compare", "best", "black-friday", "watch") else "prices/model" if len(p) == 2 else "prices"
end = date.today() - timedelta(days=1)
d = {r["keys"][0]: r for r in q(["date"], end - timedelta(days=62), end)}
pk_i = max(r["impressions"] for r in d.values()); pk_c = max(r["clicks"] for r in d.values()) or 1
print("DAILY index (peak=100): date shown clicks position")
for k in sorted(d): print("D", k, round(100 * d[k]["impressions"] / pk_i), round(100 * d[k]["clicks"] / pk_c), round(d[k]["position"], 1))
for name, a, b in (("before", date(2026, 11, 9), date(2026, 11, 29)), ("after", date(2026, 12, 4), end)):
    rows = q(["page"], a, b); I = collections.Counter(); C = collections.Counter(); N = collections.Counter()
    for r in rows: x = sec(r["keys"][0]); I[x] += r["impressions"]; C[x] += r["clicks"]; N[x] += 1
    ti, tc = sum(I.values()), sum(C.values()) or 1
    print("SECTION", name); [print("S", name, x, "share shown", f"{I[x]/ti:.0%}", "share clicks", f"{C[x]/tc:.0%}", "pages", N[x]) for x, _ in I.most_common(14)]
rows = q(["page"], end - timedelta(days=90), end)
keep = sorted(re.sub(r"https?://[^/]+/", "", r["keys"][0]).split("#")[0].strip("/") for r in rows if "/prices/" in r["keys"][0] and (r["clicks"] >= 1 or (r["impressions"] >= 30 and r["position"] <= 12)))
seen = sorted({re.sub(r"https?://[^/]+/", "", r["keys"][0]).split("#")[0].strip("/") for r in rows if "/prices/" in r["keys"][0]})
print("KEEP " + json.dumps(sorted(set(keep)))); print("SEEN " + json.dumps(seen))
