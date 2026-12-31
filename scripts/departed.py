"""Listings that have left a shop's feed stop being shown as for sale (24 Dec 2026).

Until now a listing that dropped out of its shop's feed stayed on the site for ever, still "in stock" at its last
price: about a quarter of the catalogue by Christmas. Golfers clicked through to a missing page, "cheapest today" could
quote a price nobody was charging, and data/products.json was days from GitHub's 100 MB limit, which stops every update.

How it works, every price run, one shop at a time:
  * The feed must look healthy (at least 60% of its last good size). A short or failed feed changes nothing.
  * A listing missing from a healthy feed gets `missingSince`. After GRACE_DAYS it's marked `inStock: false` and `gone`
    (the last day we know it was on sale). If it comes back, the marks go and it's on sale again by itself.
  * A shop whose feed has been silent for SILENT_DAYS can't have its prices vouched for, so its listings are marked too.
  * `gone` listings keep their recorded prices, so charts and tracked lows stay true, but the chart stops counting them
    on the day they went (models.py). They carry no insights, which keeps the file small, and are dropped for good
    after KEEP_DAYS (clothing, shoes and accessories sooner: they have no price charts).

State is data/agents/feeds.json: listing counts and dates per shop, nothing private.
"""
import json
from datetime import date
from pathlib import Path

import identity

STATE = Path(__file__).resolve().parent.parent / "data" / "agents" / "feeds.json"
HEALTHY = 0.6
GRACE_DAYS = 1       # four feed reads a day, so that's four chances to come back
SILENT_DAYS = 7
NEW_NORMAL_DAYS = 7   # a feed that stays short this long is simply a smaller shop now
KEEP_DAYS = 180
KEEP_DAYS_SOFT = 7    # was 30: clothing that has left a shop took 12 MB (30 Dec 2026). Its price history is kept elsewhere
SOFT = {"apparel", "shoes", "accessories"}


def _days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def mark(products, fresh, today, state, history=None, checked=()):
    """Marks what has left. `history` is price-history's products; `checked` are shops verified another way this run
    (live_pages.py), which look after their own listings. Returns (products, summary by shop)."""
    history = history or {}
    first_run = not state.get("shops")
    shops = state.setdefault("shops", {})
    seen, count = set(), {}
    for p in fresh:
        seen.add(identity.listing_key(p))
        count[p.get("source")] = count.get(p.get("source"), 0) + 1

    healthy, silent = set(), set()
    for src in {p.get("source") for p in products} | set(count):
        if not src or src in checked:
            continue
        s = shops.setdefault(src, {})
        n, usual = count.get(src, 0), s.get("listings")
        if n and (not usual or n >= usual * HEALTHY):
            s.update(listings=n, lastGood=today)
            s.pop("shortSince", None)
            healthy.add(src)
        else:
            s.setdefault("shortSince", today)
            s["shortNow"] = n
            if n and _days(s["shortSince"], today) >= NEW_NORMAL_DAYS:
                s.update(listings=n, lastGood=today)
                s.pop("shortSince"), s.pop("shortNow", None)
                healthy.add(src)
            elif not n and _days(s["shortSince"], today) >= SILENT_DAYS:
                silent.add(src)
        if src in healthy:
            s.pop("shortNow", None)

    out, tally = [], {}
    for p in products:
        src = p.get("source")
        if src in checked:
            pass
        elif identity.listing_key(p) in seen:
            p.pop("missingSince", None)
            p.pop("gone", None)
        elif src in healthy or src in silent:
            t = tally.setdefault(src, {"missing": 0, "gone": 0, "dropped": 0})
            if not p.get("gone"):
                if "missingSince" not in p:
                    p["missingSince"] = today
                    # Listings that left before we began checking: we can only vouch for the last day a price was recorded.
                    if first_run:
                        p["lastKnown"] = max((e["date"] for e in history.get(identity.listing_key(p)) or []), default=today)
                t["missing"] += 1
                if src in silent or _days(p["missingSince"], today) >= GRACE_DAYS:
                    t["missing"] -= 1
                    p["gone"] = p.pop("lastKnown", None) or p["missingSince"]
                    p["goneMarked"] = today
            if p.get("gone"):
                p["inStock"] = False
                t["gone"] += 1
        if p.get("gone"):
            p["inStock"] = False
            keep = KEEP_DAYS_SOFT if p.get("category") in SOFT else KEEP_DAYS
            if _days(p.get("goneMarked") or p["gone"], today) >= keep:
                tally.setdefault(src, {"missing": 0, "gone": 0, "dropped": 0})["dropped"] += 1
                continue
        else:
            for k in ("goneMarked",):
                p.pop(k, None)
            if "missingSince" not in p:
                p.pop("lastKnown", None)
        out.append(p)
    return out, tally


def slim(products):
    """`gone` listings carry no price or stock insight: they're never a deal, a radar entry or a badge."""
    for p in products:
        if p.get("gone"):
            p.pop("priceInsight", None)
            p.pop("stockInsight", None)
    return products
