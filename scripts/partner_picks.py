"""Partner picks: small, unusual golf brands next to the kit they suit (John, 30 Dec 2026).

data/partner-picks.json holds the brands. Everything is off until John's application is approved, and with nothing on
this writes nothing, so no page changes. Where picks show:
  * price pages: "Goes well with this", under the shops' prices, two at most
  * glove, clothing and gift guides: the same block, four at most
  * the Shop hub: a "Something a bit different" shelf, eight at most

Rules: always labelled Ad with the commission line; below our own price comparison, never inside it; no "was" prices;
a hand-checked price disappears after PRICE_DAYS, so we never show an old one.
"""
import json
import re
import zlib
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "partner-picks.json"
HUB = ROOT / "shop" / "index.html"
PRICE_DAYS = 3
PLACES = {"driver", "wood", "hybrid", "irons", "wedge", "putter", "ball", "bag", "gloves", "clothing", "gifts", "shop",
          "alignment-sticks", "putting-mats", "ball-markers",  # these three are drawn by js/partner-picks.js, in the shop
          "course-pages"}  # one item, under the kit links on every golf course page (js/course.js)
START, END = "<!-- partner-picks -->", "<!-- /partner-picks -->"
_PICKS = []


def _money(v):
    return f"£{v:,.2f}"


def load(products, today, conf=None):
    """Reads the file into a flat list of things that can be shown today. Never raises: a bad entry is skipped."""
    _PICKS.clear()
    try:
        conf = conf or json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"Partner picks: file not read ({e}), none shown.")
        return _PICKS
    wanted = {i.get("listing") for b in conf.get("brands", []) if b.get("on") for i in b.get("items", []) if i.get("listing")}
    live = {p["id"]: p for p in products if p.get("id") in wanted} if wanted else {}
    for b in conf.get("brands", []):
        if b.get("on") is not True:
            continue
        for i in b.get("items", []):
            places = [x for x in i.get("places", []) if x in PLACES]
            if i.get("listing"):
                p = live.get(i["listing"])
                if not p or not p.get("inStock") or p.get("gone"):
                    continue
                name, img, href, price = p["name"], p.get("image"), p.get("affiliateUrl"), p.get("salePrice")
            else:
                name, img, href, price = i.get("name"), i.get("image"), i.get("href"), i.get("price")
                try:
                    age = (today - date.fromisoformat(i.get("checked", ""))).days
                except ValueError:
                    age = 999
                if not isinstance(price, (int, float)) or not 0 <= age <= PRICE_DAYS:
                    price = None
            if not (name and places and str(href or "").startswith("https://")):
                print(f"Partner picks: {b.get('name')} item skipped, it needs a name, a place and an https link.")
                continue
            _PICKS.append({"brand": b["name"], "name": i.get("name") or name, "img": img if str(img or "").startswith(("https://", "/")) else None,
                           "href": href, "price": price, "line": i.get("line") or "", "places": places})
    if _PICKS:
        print(f"Partner picks: {len(_PICKS)} item(s) from {len({p['brand'] for p in _PICKS})} brand(s) showing.")
    return _PICKS


def choose(place, limit, seed=""):
    """Items for a place: one per brand first, in an order that differs from page to page but never between two builds."""
    pool = sorted((p for p in _PICKS if place in p["places"]), key=lambda p: zlib.crc32((seed + p["brand"] + p["name"]).encode()))
    first, rest, seen = [], [], set()
    for p in pool:
        (rest if p["brand"] in seen else first).append(p)
        seen.add(p["brand"])
    return (first + rest)[:limit]


def _card(p):
    img = (f'<img src="{escape(p["img"])}" alt="" width="150" height="150" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">'
           if p["img"] else "")
    price = f"<b>{_money(p['price'])}</b>" if p["price"] is not None else "<b>See price</b>"
    return (f'<a class="pk-card" href="{escape(p["href"])}" target="_blank" rel="sponsored nofollow noopener">{img}'
            f'<span class="pk-body"><span class="pk-brand">{escape(p["brand"])} <span class="pk-ad">Ad</span></span>'
            f'<span class="pk-name">{escape(p["name"])}</span>'
            + (f'<span class="pk-line">{escape(p["line"])}</span>' if p["line"] else "")
            + f'<span class="pk-price">{price}<span class="sr-only"> at {escape(p["brand"])}</span></span></span></a>')


CSS = '<link rel="stylesheet" href="/css/partner-picks.css?v=20261230">'
NOTE = "Small brands we like. We may earn a commission if you buy. It never changes our prices or the order of the shops."


def block(place, seed="", limit=2, title="Goes well with this"):
    """The block for a price page or guide, or nothing at all."""
    items = choose(place, limit, seed)
    if not items:
        return ""
    return (f'<section class="pp-block pk-block" data-nosnippet>{CSS}<h2>{escape(title)}</h2>'
            f'<div class="pk-grid">{"".join(map(_card, items))}</div><p class="pp-small">{NOTE}</p></section>')


def bake_hub():
    """The Shop hub's shelf, after "Shop by what you need". Writes only when something changes."""
    try:
        html = HUB.read_text(encoding="utf-8")
        items = choose("shop", 8)
        shelf = ""
        if items:
            shelf = (f'{START}<section class="pk-shelf" data-nosnippet>{CSS}<div class="sh-head"><h2>Something a bit different</h2>'
                     f'<span>Small golf brands you won’t find everywhere.</span></div><div class="pk-grid pk-grid-shop">'
                     f'{"".join(map(_card, items))}</div><p class="pk-note">{NOTE}</p></section>{END}\n\n  ')
        new = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\s*", "", html, flags=re.S)
        if shelf:
            spot = '<section id="sh-lowest"'
            if new.count(spot) != 1:
                print("Partner picks: the Shop hub has changed, shelf not added.")
                return False
            new = new.replace(spot, shelf + spot)
        if new == html:
            return False
        HUB.write_text(new, encoding="utf-8")
        return True
    except OSError as e:
        print(f"Partner picks: Shop hub not updated ({e}).")
        return False
