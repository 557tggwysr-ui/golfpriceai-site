"""Callaway Preowned, from the shop's own public list (John's yes, 24 Dec 2026).

Its Awin feed closed in autumn 2026 ("No feeds found"), so our listings froze: by Christmas 790 of 999 links led to a
page that no longer existed, and prices were months old. A Shopify shop publishes what it's selling at /products.json,
two or three small requests, which is far gentler than opening a thousand pages. Each price run reads that list:
  * a listing still on it gets today's cheapest buyable price, condition and stock, and a link to its page;
  * a listing not on it is marked `gone` and comes back by itself if its page does.
Nothing changes on a doubt: the list must be readable, long enough, and agree with a few pages opened to check it.
But after SILENT_DAYS without a good list, prices can't be vouched for, so the listings stop being shown as for sale.
"""
import json
import random
import re
import time
import urllib.error
import urllib.request
from datetime import date
from urllib.parse import parse_qs, quote, urlparse

import identity

UA = {"User-Agent": "GolfPriceAI-LinkCheck/1.0 (+https://golfpriceai.com)", "Accept": "application/json,text/html"}
MIN_LIVE = 40        # fewer than this and we don't believe the list
SILENT_DAYS = 7
CHECKS = 6           # pages opened to confirm the list before anything is hidden


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _get(url, timeout=25):
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def landing(item):
    """The shop's own address for a listing, from inside its Awin link."""
    q = parse_qs(urlparse(item.get("affiliateUrl") or "").query)
    return (q.get("ued") or q.get("p") or [""])[0]


def handle(item):
    u = urlparse(landing(item)).path
    return u.split("/products/", 1)[1].strip("/").split("/")[0].lower() if "/products/" in u else ""


def read_list(host, pages=20, pause=1.0):
    """{handle: product} for everything the shop is selling, or None if any page of the list can't be read."""
    out = {}
    for n in range(1, pages + 1):
        s, b = _get(f"https://{host}/products.json?limit=250&page={n}")
        if s != 200:
            return None
        try:
            got = json.loads(b)["products"]
            out.update({p["handle"].lower(): p for p in got})
        except (ValueError, KeyError, TypeError, AttributeError):
            return None
        if len(got) < 250:
            return out
        time.sleep(pause)
    return out


def best_offer(product):
    """(price, condition, buyable) of the cheapest variant on sale, or the cheapest of all if every one is sold."""
    vs = []
    for v in product.get("variants") or []:
        try:
            price = float(v["price"])
        except (KeyError, TypeError, ValueError):
            continue
        if price > 0:
            cond = (v.get("option2") or "").strip()
            vs.append((not v.get("available"), price, cond if len(cond) <= 20 and cond.lower() != "default title" else ""))
    if not vs:
        return None
    sold, price, cond = min(vs)
    return round(price, 2), cond, not sold


def _link(item, host):
    """The item's Awin link, to the page itself: the shop renumbered its options, so an old `variant` picks nothing."""
    old = landing(item)
    new = f"https://{host}/products/{handle(item)}"
    return item["affiliateUrl"].replace(quote(old, safe=""), quote(new, safe="")) if old else item["affiliateUrl"]


CATEGORY = {"cat:preowned-drivers": "driver", "cat:preowned-fairway-woods": "wood", "cat:preowned-hybrids": "hybrid",
            "cat:preowned-irons": "irons", "cat:preowned-wedges": "wedge", "cat:preowned-putters": "putter"}


def category(product):
    return next((CATEGORY[t] for t in product.get("tags") or [] if t in CATEGORY), None)


def join_new(products, items, live, source, host):
    """Clubs the shop has put up that we don't list yet: added with the shop's own name, photo, price and grade. One that
    shares a name with a listing that went is that listing, back at a new address, so it keeps its price history.
    Uses a listing we already have as the pattern for the tracked link. Returns how many joined."""
    pattern = next((p for p in items if landing(p) and handle(p)), None)
    if not pattern:
        return 0
    have = {handle(p) for p in items if not p.get("gone")}
    by_name = {}
    for p in items:
        by_name.setdefault(p["name"].strip().lower(), []).append(p)
    n = 0
    for h, x in live.items():
        name, kind, offer = " ".join(str(x.get("title") or "").split()), category(x), best_offer(x)
        if h in have or not kind or not offer or not offer[2] or len(name) < 6 or name.isupper():
            continue
        same = by_name.get(name.lower(), [])
        if any(not p.get("gone") for p in same):
            continue  # already listed under that name, at another address
        price, cond, _ = offer
        p = same[0] if same else {"name": name, "source": source, "brand": pattern.get("brand") or "Callaway", "retailerCount": 1,
                                  "id": f"{kind}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}-{source.replace('awin-', '')}"}
        img = next((i.get("src") for i in x.get("images") or [] if i.get("src")), None)
        for k in ("gone", "goneMarked", "missingSince", "lastKnown", "icon"):
            p.pop(k, None)
        p.update(category=kind, salePrice=price, retailPrice=price, savePct=0, inStock=True, condition=cond or "Preowned",
                 affiliateUrl=pattern["affiliateUrl"].replace(quote(landing(pattern), safe=""), quote(f"https://{host}/products/{h}", safe="")))
        if img:
            p["image"] = img
        if not same:
            products.append(p)
            by_name.setdefault(name.lower(), []).append(p)
        n += 1
    return n


def _retire(p, today, history):
    if not p.get("gone"):
        p["gone"] = max((e["date"] for e in history.get(identity.listing_key(p)) or []), default=today)
        p["goneMarked"] = today
    p["inStock"] = False


def refresh(products, source, host, name, today, state, history):
    """Brings one shop's listings up to date from its own list, in place."""
    items = [p for p in products if p.get("source") == source]
    if not items:
        return "nothing listed"
    s = state.setdefault("shops", {}).setdefault(source, {})
    ours = {handle(i) for i in items} - {""}
    live = read_list(host)

    def unsure(why):
        since = s.setdefault("shortSince", today)
        if (date.fromisoformat(today) - date.fromisoformat(since)).days >= SILENT_DAYS:
            for p in items:
                _retire(p, today, history)
            why += f", and it has been that way since {since}: shown as no longer for sale"
        print(f"{name}: {why}.")
        return why

    if not live or len(live) < MIN_LIVE:
        return unsure("couldn't read the shop's own list")
    gone, here = sorted(ours - set(live)), sorted(ours & set(live))
    rnd = random.Random(today)

    def look(hs):
        got = []
        for h in rnd.sample(hs, min(CHECKS, len(hs))):
            got.append(_get(f"https://{host}/products/{h}")[0])
            time.sleep(.6)
        return got
    was_gone = {handle(p) for p in items if p.get("gone")}
    new_gone = [h for h in gone if h not in was_gone]
    if new_gone:  # only fresh departures need a second opinion
        a, b = look(new_gone), look(here)
        if any(x == 200 for x in a) or not any(x in (404, 410, 301, 302) for x in a) or any(x in (404, 410) for x in b):
            return unsure(f"the shop's list and its pages disagree (missing {a}, listed {b})")

    s.pop("shortSince", None)
    s.update(listings=len(here), lastGood=today, how="the shop's own list")
    moved = 0
    for p in items:
        h = handle(p)
        offer = best_offer(live[h]) if h in live else None
        if not offer:
            _retire(p, today, history)
            continue
        price, cond, buyable = offer
        moved += abs((p.get("salePrice") or 0) - price) > .004
        for k in ("gone", "goneMarked", "missingSince", "lastKnown"):
            p.pop(k, None)
        p.update(salePrice=price, retailPrice=price, savePct=0, inStock=buyable, affiliateUrl=_link(p, host))
        p["condition"] = cond or "Preowned"  # never blank: a used club must always say so
        kind = category(live[h])
        if kind and p.get("category") != kind:  # the shop knows a fairway wood from an accessory
            p["category"] = kind
            p.pop("icon", None)
    joined = join_new(products, items, live, source, host)
    why = f"{joined} clubs added, " if joined else ""
    why += f"{len(here)} pages live, {sum(1 for p in items if p['inStock'])} listings for sale, {moved} prices corrected, {len(gone)} pages gone"
    print(f"{name}: {why}.")
    return why
