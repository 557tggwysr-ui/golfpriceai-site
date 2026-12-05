"""Read the Green: games lab beta (golfpriceai.com/play/lab/read-the-green/).

Six real golf products a day. For each, read the "break" in its price over the
last week of our own price checks: did it drop, rise or hold steady? Scored
like putting: a right read is holed in one, a near miss is two putts, reading
it the wrong way entirely is a three-putt. Par is 12.

Fair and honest by design (games lab, Dec 2026):
  * Moves come only from our own price history (yesterday v the same day a
    week before), so the answer never changes during the day. "Dropped" and
    "rose" mean at least 3%; "held" means unchanged (under 0.5%). Anything in
    between is left out, so there are no coin flips.
  * No "was" prices: the reveal says the direction and roughly how much, plus
    today's lowest new UK price, and links to the model's price page.
  * Men's or unisex, no juniors, no balls (pack sizes), photo and price page only.

Built by price_pages.build every 6 hours. The first run of each day picks that
day's six and freezes them; later runs that day leave them alone.

Writes data/lab/read-the-green.json
"""
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "lab" / "read-the-green.json"
EPOCH = date(2026, 12, 5)  # round #1
WOMEN_RX = re.compile(r"\b(ladies|lady|women'?s?|womens|female)\b", re.I)
JUNIOR_RX = re.compile(r"\b(junior|juniors|kids|youth|boys|girls|ages)\b", re.I)
MOVE, FLAT = 0.03, 0.005
HOLES = 6


def price_on(history, day):
    p = None
    for d, v in history or []:
        if d <= day:
            p = v
        else:
            break
    return p


def move(m, today):
    """'down' / 'up' / 'held' with the percentage, or None when the move is too small to call fairly."""
    y, w = str(today - timedelta(days=1)), str(today - timedelta(days=8))
    hist = sorted(m.get("history") or [])
    if not hist or hist[0][0] > w:
        return None
    a, b = price_on(hist, w), price_on(hist, y)
    if not a or not b:
        return None
    ch = (b - a) / a
    if ch <= -MOVE:
        return "down", round(-ch * 100)
    if ch >= MOVE:
        return "up", round(ch * 100)
    if abs(ch) < FLAT:
        return "held", 0
    return None


def number(today):
    return (today - EPOCH).days + 1


def pick(models, built, today, types):
    pools = {"down": [], "up": [], "held": []}
    for m in models:
        if (m["slug"] not in built or m.get("type") == "ball" or not m.get("_image")
                or WOMEN_RX.search(m["name"]) or JUNIOR_RX.search(m["name"])
                or float(m.get("minPrice") or 0) < 10 or m.get("type") not in types):
            continue
        mv = move(m, today)
        if mv:
            pools[mv[0]].append((m, mv[1]))
    if not pools["down"] or sum(len(v) for v in pools.values()) < HOLES + 3:
        return None
    rng = random.Random(f"read-the-green-{today.isoformat()}")
    for v in pools.values():
        v.sort(key=lambda x: x[0]["slug"])
        rng.shuffle(v)
    # one guaranteed drop (the good news), then each hole's answer drawn at random from what's available,
    # so counting answers never gives the game away
    plan = ["down"] + [rng.choice([k for k in pools if pools[k]]) for _ in range(HOLES - 1)]
    rng.shuffle(plan)
    out, seen_types = [], []
    for want in plan:
        src = pools[want] if pools[want] else next(v for v in pools.values() if v)
        # prefer a product type we haven't used yet today
        i = next((j for j, (m, _) in enumerate(src) if m["type"] not in seen_types), 0)
        m, pct = src.pop(i)
        seen_types.append(m["type"])
        out.append({"slug": m["slug"], "name": m["name"], "image": m["_image"], "type": types[m["type"]],
                    "price": round(float(m["minPrice"]), 2), "move": want if src is pools[want] else move(m, today)[0],
                    "pct": pct, "url": f"/prices/{m['slug']}/"})
    return out


def build(passing, built, today, types=None):
    if types is None:
        from price_pages import TYPES
        types = {k: v[2] for k, v in TYPES.items()}
    try:
        cur = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cur = None
    if cur and cur.get("date") == today.isoformat():
        return []
    items = pick(passing, set(built), today, types)
    if not items:
        print("Read the Green: not enough clear price moves today")
        return []
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"n": number(today), "date": today.isoformat(), "par": HOLES * 2, "items": items},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return ["/data/lab/read-the-green.json"]
