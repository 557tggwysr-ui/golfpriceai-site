"""The shop's catalogue, cut into small files a phone can handle (25 Dec 2026).

Shop pages used to download the whole of data/products.json (92 MB unpacked) before showing a single product: about
11 seconds on a mid-range phone, frozen for 5 of them. Now each category has its own compact file, and every way into the
shop has a ready-made first screen:

  data/shop/<category>.json    new stock in that category
  data/shop/used.json          everything second-hand or ex-demo, from any shop
  data/shop/ids/<category>.json  the full product ids, in the same order (Assemble Your Arsenal saves these)
  data/shop/first/<view>.json  the first 60 products, the total and the filter counts for a view people land on
                               (scripts/shop_first.mjs, which runs the shop's own js/shop-engine.js so both always agree)

One product per line as a plain list (see COLS), with repeated text (brands, shops, link and image beginnings) stored once.
js/shop-catalog.js turns a line back into a product. Listings no shop sells any more ("gone") are left out.
"""
import json
import os
import subprocess
from pathlib import Path
import catalogue  # reads and writes data/products.json

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "shop"
PREOWNED = "awin-callawaypreowned"
COLS = ["key", "name", "price", "rrp", "pct", "brand", "aud", "icon", "source", "linkStart", "link", "imgStart", "img",
        "colour", "flags", "shops", "cond", "cat"]


def key(s):
    """A short, steady key for a product id (FNV-1a, 52 bits, base 36). js/shop-catalog.js has the same function."""
    h1, h2 = 0x811C9DC5, 0x1000193
    raw = s.encode("utf-16-le")
    for ch in (raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2)):  # the units JavaScript counts in
        h1 = ((h1 ^ ch) * 0x01000193) & 0xFFFFFFFF
        h2 = ((h2 ^ ch) * 0x85EBCA6B) & 0xFFFFFFFF
    n = (h2 & 0xFFFFF) * 4294967296 + h1
    d, out = "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while n:
        n, r = divmod(n, 36)
        out = d[r] + out
    return out or "0"


def genuine_drop(p):
    """Same rule as the shop's "genuine price drop": at least £5 and 3%, under 60%, against our own tracked high."""
    i = p.get("priceInsight") or {}
    hi = i.get("historicalHigh")
    if not i.get("verifiedDiscount") or not hi:
        return False
    d = hi - p["salePrice"]
    return d >= 5 and 0.03 <= d / hi < 0.6


class Words:
    """Each distinct text once; rows carry its number."""
    def __init__(self):
        self.n, self.list = {}, []

    def __call__(self, s):
        if s not in self.n:
            self.n[s] = len(self.list)
            self.list.append(s)
        return self.n[s]


def split(url):
    """(the part shared by a shop's links, the rest). Cuts after the last folder, so the start repeats a lot."""
    if not url:
        return "", ""
    i = max(url.rfind("%2F"), url.rfind("/"))
    j = i + (3 if url.startswith("%2F", i) else 1) if i > 0 else 0
    return url[:j], url[j:]


def pack(rows):
    brand, aud, icon, src, link, img, col, cat = (Words() for _ in range(8))
    lines = []
    for p in rows:
        a, b = split(p.get("affiliateUrl") or "")
        c, d = split(p.get("image") or "")
        r = [key(p["id"]), p["name"], p["salePrice"], p["retailPrice"], p.get("savePct") or 0, brand(p.get("brand") or ""),
             aud(p.get("audience") or ""), icon(p.get("icon") or ""), src(p.get("source") or ""), link(a), b, img(c), d,
             col(p.get("colour") or ""), (1 if genuine_drop(p) else 0) + (2 if p.get("inStock") is False else 0),
             p.get("retailerCount") or 1, p.get("condition") or "", cat(p["category"])]
        while r and r[-1] in ("", 0, 1) and len(r) > 14 and (r[-1] != 1 or len(r) == 16):  # the usual endings are left off
            r.pop()
        lines.append(json.dumps(r, separators=(",", ":"), ensure_ascii=False))
    head = {"v": 1, "brand": brand.list, "aud": aud.list, "icon": icon.list, "source": src.list, "linkStart": link.list,
            "imgStart": img.list, "colour": col.list, "cat": cat.list}
    return json.dumps(head, separators=(",", ":"), ensure_ascii=False)[:-1] + ',"rows":[\n' + ",\n".join(lines) + "\n]}\n"


def build(products, first=True):
    OUT.mkdir(parents=True, exist_ok=True)
    groups = {}
    for p in products:
        if p.get("gone") or not p.get("salePrice") or not p.get("name"):
            continue
        used = p.get("source") == PREOWNED or bool(p.get("condition"))
        groups.setdefault("used" if used else p["category"], []).append(p)
    sizes = {}
    for g, rows in groups.items():
        raw = pack(rows).encode("utf-8")
        (OUT / f"{g}.json").write_bytes(raw)
        if g not in ("used", "apparel", "shoes"):  # the bag builder saves full ids (My Clubhouse and Wild Nine read them)
            (OUT / "ids").mkdir(exist_ok=True)
            (OUT / "ids" / f"{g}.json").write_text("[\n" + ",\n".join(json.dumps(p["id"], ensure_ascii=False) for p in rows) + "\n]\n", encoding="utf-8")
        sizes[g] = [len(rows), len(raw)]
    for f in OUT.glob("*.json"):
        if f.stem not in groups:
            f.unlink()
    if first:
        r = subprocess.run(["node", str(ROOT / "scripts" / "shop_first.mjs")], capture_output=True, text=True, timeout=600)
        print(r.stdout.strip() or "", r.stderr.strip()[-600:] if r.returncode else "")
        if r.returncode:  # never leave yesterday's first screens beside today's prices
            for f in (OUT / "first").glob("*.json"):
                f.unlink()
            print("::warning::Shop first screens weren't made this run; the shop still works, a little slower to start.")
    for old in ("products-lite.json", "apparel-lite.json"):  # what these files replaced
        (ROOT / "data" / old).unlink(missing_ok=True)
    print("Shop files:", ", ".join(f"{g} {n} ({b / 1e6:.1f} MB)" for g, (n, b) in sorted(sizes.items())))
    return sizes


if __name__ == "__main__":
    build(catalogue.read(ROOT / "data" / "products.json")["products"], first=os.environ.get("FIRST") != "0")
