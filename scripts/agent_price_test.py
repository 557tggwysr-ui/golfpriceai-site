"""Price test: a price that looks too good to be true gets checked on the shop's own page (John, 28 Dec 2026).

"If it looks too good to be true, let's test it. If it is wrong, it can't be on the headline page."

Runs straight after the catalogue autopilot (.github/workflows/agent-catalogue.yml), which flags any price far below
the same model elsewhere (data/agents/price-quarantine.json). For each one it opens the buy link, as a shopper would,
and reads the product's own price there. Results go in data/agents/price-tests.json:

  right       the shop's page shows the same product, in stock, at our price: a real bargain, so it can lead the page
  wrong       the shop shows a different price, a different or second-hand product, or it's sold out
  unreadable  the page wouldn't open, or had no price we could read, and no other shop backs the price up

Some shops don't let robots in, and we respect that. Then a second opinion decides: if a different shop has the same
product in stock within SECOND_OPINION of our price, it's a real price ("right").

models.py lets only "right" prices lead. Anything else stays listed on the page but can't be its headline price.
A "right" result counts while our price stays the same and for KEEP_DAYS, then it's tested again.
"""
import html
import json
import os
import re
import sys
import time
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import OUT, products, models, http, now

FILE = OUT / "price-tests.json"
KEEP_DAYS = 3
SECOND_OPINION = 0.10
MOST = 40  # a run never opens more than this many shop pages
NOT_NEW = re.compile(r"\b(pre[- ]?owned|used|ex[- ]?demo|ex[- ]?display|refurbished|second[- ]?hand|head only|shaft only|headcover only)\b", re.I)
FILLER = {"golf", "club", "clubs", "the", "and", "with", "new", "mens", "men", "right", "left", "hand", "steel", "graphite", "regular", "stiff"}


def words(s):
    s = html.unescape(html.unescape(s or "")).lower()
    return [w for w in re.findall(r"[a-z0-9]+", s) if w not in FILLER]


def money(v):
    try:
        v = float(str(v).replace(",", "").replace("£", "").strip())
        return v if 0.5 < v < 20000 else None
    except ValueError:
        return None


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def kinds(o):
    t = o.get("@type")
    return {str(x).split("/")[-1] for x in (t if isinstance(t, list) else [t])}


def read_page(h):
    """(product name, [(price, in stock or None)]) from the page's own product data. The first product described is the
    page's; "you may also like" products come later or carry no offers."""
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", h, re.S | re.I):
        try:
            data = json.loads(html.unescape(block) if "&quot;" in block else block, strict=False)
        except ValueError:
            continue
        for o in walk(data):
            if not kinds(o) & {"Product", "ProductGroup"}:
                continue
            offers = []
            for f in walk([o.get("offers"), o.get("hasVariant")]):
                p = money(f.get("price")) or money(f.get("lowPrice"))
                if p is None and isinstance(f.get("priceSpecification"), dict):
                    p = money(f["priceSpecification"].get("price"))
                if p is not None and kinds(f) & {"Offer", "AggregateOffer"}:
                    a = str(f.get("availability") or "")
                    offers.append((p, None if not a else not re.search(r"OutOfStock|SoldOut|Discontinued", a, re.I)))
            if offers:
                return str(o.get("name") or ""), offers
    title = re.search(r'property="og:title"\s+content="([^"]+)"', h) or re.search(r"<title[^>]*>(.*?)</title>", h, re.S)
    for rx in (r'property="(?:product|og):price:amount"\s+content="([\d.,]+)"', r'itemprop="price"\s+content="([\d.,]+)"'):
        m = re.search(rx, h)
        if m and money(m.group(1)):
            return (title.group(1) if title else ""), [(money(m.group(1)), None)]
    return (title.group(1) if title else ""), []


def judge(p, status, h):
    """The verdict for one listing, in words John can read."""
    ours = float(p["salePrice"])
    if status != 200 or not h:
        return "unreadable", None, f"the shop's page didn't open ({status})" if status else "the shop's page didn't open"
    name, offers = read_page(h)
    if not offers:
        return "unreadable", None, "no price we could read on the shop's page"
    mine, theirs = set(words(p["name"])), set(words(name))
    if NOT_NEW.search(name) and not NOT_NEW.search(p["name"]):
        return "wrong", None, "the shop's page says it isn't a new, complete product"
    # most of the shorter name's words should be in the longer one (one of them often adds a colour or size)
    if theirs and mine and len(mine & theirs) < 0.6 * min(len(mine), len(theirs)):
        return "wrong", None, "the buy link opens a different product"
    near = [(q, s) for q, s in offers if abs(q - ours) <= max(0.5, 0.01 * ours)]
    if near:
        if all(s is False for _, s in near):
            return "wrong", near[0][0], "sold out at the shop"
        return "right", near[0][0], "the shop's page shows the same price"
    low = min(q for q, _ in offers)
    return "wrong", low, f"the shop's page shows £{low:.2f}, we show £{ours:.2f}"


def second_opinion(p, others):
    """Another shop with the same product, new and in stock, at about the same price."""
    ours, mine = float(p["salePrice"]), set(words(p["name"]))
    for o in others:
        if o["id"] == p["id"] or o.get("source") == p.get("source") or o.get("condition") or o.get("inStock") is False or not o.get("salePrice"):
            continue
        theirs = set(words(o["name"]))
        if abs(float(o["salePrice"]) - ours) <= SECOND_OPINION * ours and mine <= theirs:
            return float(o["salePrice"])
    return None


def main():
    try:
        flagged = json.loads((OUT / "price-quarantine.json").read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        flagged = []
    try:
        old = json.loads(FILE.read_text(encoding="utf-8")).get("tests") or {}
    except (OSError, ValueError):
        old = {}
    by_id = {p["id"]: p for p in products()}
    peers = {m["slug"]: [by_id[i] for i in m.get("listingIds", []) if i in by_id] for m in models()}
    today, tests, opened = now().date(), {}, 0
    for q in sorted(flagged, key=lambda q: not q.get("shownAsLowest")):  # the ones setting a page's price come first
        p = by_id.get(q["id"])
        if not p or not p.get("salePrice"):
            continue
        was = old.get(q["id"]) or {}
        fresh = was.get("price") == p["salePrice"] and was.get("result") in ("right", "wrong") \
            and (today - date.fromisoformat(was.get("tested", "2000-01-01"))).days < (KEEP_DAYS if was["result"] == "right" else 1)
        if fresh or opened >= MOST or os.environ.get("AGENT_OFFLINE") == "1":
            if fresh:
                tests[q["id"]] = was
            continue
        status, _, h = http(p["affiliateUrl"], timeout=30)
        if status != 200:  # once more: a shop having a slow moment isn't a wrong price
            time.sleep(4)
            status, _, h = http(p["affiliateUrl"], timeout=40)
        opened += 1
        time.sleep(1.0)
        result, seen, why = judge(p, status, h)
        if result == "unreadable":
            also = second_opinion(p, peers.get(q["model"], []))
            if also:
                result, why = "right", f"{why}, but another shop has the same one at £{also:.2f}"
        tests[q["id"]] = {"name": html.unescape(p["name"]), "page": f"/prices/{q['model']}/", "price": p["salePrice"], "shopPrice": seen,
                          "result": result, "why": why, "tested": str(today)}
        print(f"{result:10} £{p['salePrice']:.2f}  {html.unescape(p['name'])[:70]}: {why}")
    n = {k: sum(1 for t in tests.values() if t["result"] == k) for k in ("right", "wrong", "unreadable")}
    FILE.write_text(json.dumps({"about": "Prices that looked too good to be true, tested on the shop's own page. Only 'right' ones can be a page's headline price.",
                                "summary": n, "tests": tests}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("too good to be true?", n, "| pages opened:", opened)


if __name__ == "__main__":
    main()
