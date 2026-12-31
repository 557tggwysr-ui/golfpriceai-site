"""A post never goes out with an old price (25 Dec 2026).

Posts are made days ahead, prices move, and nothing looked again before posting: on Christmas Eve seven coming posts
quoted a price no shop was charging any more. Now:
  * stamp(): when a post is made, the prices it was made with are kept on it (`priceSnap`).
  * drift(): what has moved since. Exact, to the penny: John's rule is one exact price everywhere.
  * freshen(): the daily runs (08:15 and 17:45 UK) remake a post due in the next two days whose price has moved,
    with its own builder, so it keeps its place, its look and its tick.
  * post_today() refuses to post one that still doesn't match, and John gets an email saying which and why.
"""
import json
import re
from datetime import date
from pathlib import Path
import catalogue  # reads and writes data/products.json

ROOT = Path(__file__).resolve().parent.parent
_cache = {}


def _load(name):
    if name not in _cache:
        try:
            _cache[name] = catalogue.unpack(json.loads((ROOT / "data" / name).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            _cache[name] = {}
    return _cache[name]


def reset():
    _cache.clear()


def model_price(slug):
    """Today's cheapest price for a model (balls: per dozen), or None if nobody sells it."""
    if "models" not in _cache:
        _cache["models"] = {m["slug"]: m for m in (_load("models.json") or {}).get("models", [])}
    m = _cache["models"].get(slug)
    return round(float(m["minPrice"]), 2) if m and m.get("minPrice") else None


def listing_price(name):
    """Today's cheapest price for one exact listing name, or None if it isn't in stock."""
    xs = [p["salePrice"] for p in (_load("products.json") or {}).get("products", [])
          if p.get("name") == name and p.get("inStock") is not False and p.get("salePrice")]
    return round(float(min(xs)), 2) if xs else None


def quoted(post):
    """What this post puts a price on: {"model:<slug>" | "listing:<name>" | "start-golf"}. Empty for posts with no price."""
    if not (post.get("ad") or post.get("hasPrices")):
        return set()
    model_price("")  # loads the models
    out = {f"model:{s}" for s in post.get("products") or [] if s}
    if post.get("carouselStyle") == "start":
        return {"start-golf"}
    m = re.search(r"/prices/([a-z0-9-]+)/?(?:\?|$)", post.get("link") or "")
    if m and model_price(m.group(1)) is not None:
        out.add(f"model:{m.group(1)}")
    th = (post.get("src") or {}).get("theme") or {}
    if (post.get("src") or {}).get("style") == "guess":
        g = (th.get("styles") or {}).get("guess") or {}
        if g.get("name"):
            slug = next((k for k, m in _cache["models"].items() if m.get("name") == g["name"]), None)
            out.add(f"model:{slug}" if slug else f"listing:{g['name']}")
    return out


def price_of(key):
    kind, _, what = key.partition(":")
    if kind == "start-golf":
        t = (_load("start-golf.json") or {}).get("total")
        return round(float(t), 2) if t else None
    return model_price(what) if kind == "model" else listing_price(what)


def stamp(post, again=False):
    """Keeps the prices the post was made with. again=True after a remake."""
    if again or "priceSnap" not in post:
        snap = {k: price_of(k) for k in sorted(quoted(post))}
        post["priceSnap"] = {k: v for k, v in snap.items() if v is not None}
    return post


def drift(post):
    """[(what, price it was made with, price today or None)] for everything that has moved."""
    return [(k, v, price_of(k)) for k, v in (post.get("priceSnap") or {}).items() if price_of(k) != v]


def pounds(v):
    return "not on sale" if v is None else f"£{v:,.2f}".replace(".00", "")


def say(moves):
    return "; ".join(f"{k.partition(':')[2].replace('-', ' ') or 'the starter kit'}: {pounds(a)} when it was made, {pounds(b)} now" for k, a, b in moves)


def reprice(theme, old, new):
    """A one-price post's script with the new price in place of the old, everywhere it's written. None if the price is
    part of a claim ("£200 cheaper") that would need working out again."""
    if any(isinstance(s, dict) and s.get("fall") for s in (theme.get("styles") or {}).values()):
        return None
    raw = json.dumps(theme, ensure_ascii=False)
    raw = raw.replace(pounds(old), pounds(new)).replace(f'"price": {json.dumps(float(old))}', f'"price": {json.dumps(float(new))}')
    return json.loads(raw)


def due(post, today, days):
    return 0 <= (date.fromisoformat(post["date"]) - today).days <= days and not post.get("skipped") and not (post.get("posted") or {}).get("instagram")
