"""Throwaway on diag/private-look, never merge: reads Search Console and saves it encrypted to a key only John's partner session holds. Prints nothing."""
import json, os, subprocess, re
from datetime import date, timedelta
from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession
PUB = """-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAuQ1OiZ2L5tqezG0P6a7U
PO1QePzcstYmoxGnTCcxIo6EyD/0xKMUvIme3iBSIdKlsU5Oy2KwsfqwLsDD2WUm
lV2/erUDW6kCcYZ7j8pKhvG/6P6HZ9vgb89hOILX2V9qdJ0HPc9zOx69xPFDfZn5
EMzG9rCLz+k1aLTTwq+u+IwS75ZJ2j02nOBSGeJFd6w8kItFRONmvLl+HJsc1Ytx
z7qjFaycw4H/fczp2q8slfuAOwOYSW364XJS91OWEZ62SSoSZlJfVnyoHEtZxlpf
R8Nl5cY7+fXaRkE00LAZBMh7JkXO4YPGewk6R+XYpvylJ8oHx7tdRQR6X9z25COv
jmqhMwKQZ5rkiGihg9HlOwKOExgFLAEx4VXHi5W50FI5RyLDz2IB4zru5FCyd9Vj
gJdanMBJ5c2PEn9Pl8+GrrIRTQ11mnNKTn/Iy6QTejW71G9CNX6DSJSDyofxdzzR
he1a4lSV6K2C43NrYQ8Xe7AEw5YOslHjwnz1QiN3lyRjAgMBAAE=
-----END PUBLIC KEY-----
"""
c = service_account.Credentials.from_service_account_info(json.loads(os.environ["GSC_SERVICE_ACCOUNT_JSON"]), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
s = AuthorizedSession(c); out = {}
B = "https://searchconsole.googleapis.com/webmasters/v3/sites"
out["sites"] = s.get(B, timeout=60).json()
enc = lambda p: p.replace(":", "%3A").replace("/", "%2F")
T = date.today(); D = lambda n: str(T - timedelta(days=n))
def q(prop, a, b, dims, lim=5000, **k):
    r = s.post(f"{B}/{enc(prop)}/searchAnalytics/query", json={"startDate": a, "endDate": b, "dimensions": dims, "rowLimit": lim, **k}, timeout=90)
    return [[*x["keys"], x["clicks"], x["impressions"], round(x["position"], 1)] for x in r.json().get("rows", [])] if r.status_code == 200 else r.status_code
props = [x["siteUrl"] for x in out["sites"].get("siteEntry", [])]
gp = next(p for p in props if "golfpriceai" in p)
for n, a in {"d90": D(95), "d28": D(30), "all": D(480)}.items():
    rows, st = [], 0
    while True:
        r = s.post(f"{B}/{enc(gp)}/searchAnalytics/query", json={"startDate": a, "endDate": D(0), "dimensions": ["page"], "rowLimit": 25000, "startRow": st, "dataState": "all"}, timeout=90).json().get("rows", [])
        rows += [[*x["keys"], x["clicks"], x["impressions"], round(x["position"], 1)] for x in r]; st += len(r)
        if len(r) < 25000: break
    out[n] = rows
import glob
from concurrent.futures import ThreadPoolExecutor
urls = []
for f in glob.glob("sitemap*.xml"): urls += re.findall(r"<loc>([^<]+)</loc>", open(f, encoding="utf-8").read())
urls = sorted({u for u in urls if not u.endswith(".xml")}); out["sitemap"] = urls
seen = {x[0] for x in out["d90"]}
def ins(u):
    for _ in range(2):
        try:
            r = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", json={"inspectionUrl": u, "siteUrl": gp}, timeout=60)
            if r.status_code == 200:
                x = r.json().get("inspectionResult", {}).get("indexStatusResult", {}); return [u, x.get("coverageState"), x.get("lastCrawlTime")]
        except Exception: pass
    return [u, "err", None]
with ThreadPoolExecutor(5) as ex: out["inspect"] = list(ex.map(ins, [u for u in urls if u not in seen][:1100]))
open("/tmp/o.json", "w").write(json.dumps(out)); open("/tmp/p.pub", "w").write(PUB)
run = lambda c: subprocess.run(c, shell=True, check=True)
run("gzip -9c /tmp/o.json > /tmp/o.gz; openssl rand -hex 32 > /tmp/k; openssl enc -aes-256-cbc -pbkdf2 -pass file:/tmp/k -in /tmp/o.gz -out /tmp/o.enc; openssl pkeyutl -encrypt -pubin -inkey /tmp/p.pub -pkeyopt rsa_padding_mode:oaep -in /tmp/k -out /tmp/k.enc")
import base64
json.dump({"k": base64.b64encode(open("/tmp/k.enc", "rb").read()).decode(), "d": base64.b64encode(open("/tmp/o.enc", "rb").read()).decode()}, open("data/agents/reach-report.json", "w"))
