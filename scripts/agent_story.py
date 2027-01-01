"""Data stories: one headline-worthy finding from our own price data each month.

Runs on the 1st of each month (.github/workflows/agent-story.yml). It tests
several story angles against the tracked price history and picks the most
striking one that clears a minimum sample size:

  * The best day of the week to buy: which weekday most price drops land on.
  * How fast clubs lose value: median price change over the time we've
    tracked them, by club type.
  * Which kind of kit got cheaper: the share of models cheaper than four
    weeks ago, comparing the same listings at the same shops.
  * Which brand has the most clubs at a real low (the price has moved).

Output: data/agents/story.json (headline, three supporting numbers, method,
draft press note) and a shareable chart at social/stories/<YYYY-MM>.png. The
first-Tuesday press task and the content engine both pick it up. Every number
comes from the data; nothing is estimated. Retailers are never named.
"""
import json
import os
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import (ROOT, OUT, SITE, load, models, now, email_owner)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TYPE_NAMES = {"driver": "Drivers", "wood": "Fairway woods", "hybrid": "Hybrids", "irons": "Iron sets", "wedge": "Wedges", "putter": "Putters"}


def story_weekday(mods):
    c = Counter()
    for m in mods:
        h = m.get("history") or []
        for (d0, p0), (d1, p1) in zip(h, h[1:]):
            if p1 < p0 * 0.97:
                c[date.fromisoformat(d1).weekday()] += 1
    total = sum(c.values())
    if total < 200:
        return None
    day, n = c.most_common(1)[0]
    share = n / total
    strength = share / (1 / 7)
    return {"angle": "best day", "strength": strength,
            "headline": f"{round(share * 100)}% of UK golf price drops land on a {DAYS[day]}",
            "points": [f"{total:,} genuine price drops (3% or more) tracked across multiple UK retailers",
                       f"{DAYS[day]} sees {round(share * 100)}% of them, against {round(100 / 7)}% if drops were spread evenly",
                       f"The quietest day is {DAYS[min(c, key=c.get)]}, with {round(100 * c[min(c, key=c.get)] / total)}%"],
            "chart": [(DAYS[i][:3], c[i]) for i in range(7)], "chartTitle": "Golf price drops by day of the week"}


def story_depreciation(mods):
    by = defaultdict(list)
    for m in mods:
        h = m.get("history") or []
        if m.get("group") != "club" or m.get("type") not in TYPE_NAMES or len(h) < 2:
            continue
        span = (date.fromisoformat(h[-1][0]) - date.fromisoformat(h[0][0])).days
        if span >= 75 and h[0][1] > 0:
            by[m["type"]].append((h[-1][1] - h[0][1]) / h[0][1])
    rows = [(TYPE_NAMES[t], statistics.median(v), len(v)) for t, v in by.items() if len(v) >= 15]
    if len(rows) < 3:
        return None
    rows.sort(key=lambda r: r[1])
    top = rows[0]
    return {"angle": "depreciation", "strength": abs(top[1]) * 20,
            "headline": f"{top[0]} have fallen a typical {abs(round(top[1] * 100))}% since we started tracking them",
            "points": [f"Median change across {top[2]} {top[0].lower()} tracked for at least 75 days",
                       "; ".join(f"{r[0]}: {round(r[1] * 100):+d}%" for r in rows[:4]),
                       "Prices compared like for like: the lowest new UK price on the first and the latest day tracked"],
            "chart": [(r[0], round(-r[1] * 100, 1)) for r in rows], "chartTitle": "Typical fall since first tracked (%)"}


CAT_NAMES = {"driver": "drivers", "irons": "iron sets", "putter": "putters", "wedge": "wedges", "wood": "fairway woods", "hybrid": "hybrids",
             "bag": "golf bags", "ball": "golf balls", "rangefinder": "rangefinders", "gps-watch": "GPS watches",
             "electric-trolley": "electric trolleys", "launch-monitor": "launch monitors", "junior-set": "junior sets", "set": "package sets"}


def like_for_like(mods, then):
    """{model slug: (cheapest then, cheapest now)} from listings on sale on both days: same shop, same listing. A new shop joining
    or a cheap listing selling out moves a model's lowest price without anybody having cut anything."""
    import catalogue
    past = (load("price-history.json") or {}).get("products", {})
    was, now_ = {}, {}
    for p in catalogue.read(ROOT / "data" / "products.json").get("products", []):
        days = past.get(f"{p.get('source')}|{p.get('name')}")
        if not days or p.get("gone") or not p.get("salePrice"):
            continue
        old = [d["price"] for d in days if d["date"][:10] <= then and d["price"]][-1:]
        if old:
            was[p["id"]], now_[p["id"]] = float(old[0]), float(p["salePrice"])
    out = {}
    for m in mods:
        ids = [i for i in m.get("listingIds") or [] if i in was]
        if ids and (m.get("gate") or {}).get("passes"):
            out[m["slug"]] = (min(was[i] for i in ids), min(now_[i] for i in ids))
    return out


def story_category(mods):
    """Share of each kind of kit that is cheaper than four weeks ago, like for like, by at least 3% and £5."""
    then = (now().date() - timedelta(days=28))
    pairs, by = like_for_like(mods, then.isoformat()), defaultdict(list)
    for m in mods:
        if m["slug"] in pairs and m["type"] in CAT_NAMES:
            by[m["type"]].append((*pairs[m["slug"]], m["name"]))
    rows = []
    for t, v in by.items():
        cuts = [((a - b) / a, a, b, n) for a, b, n in v if a - b >= max(5, a * .03) and b > a * .4]  # over 60% off is more likely a feed fault
        if len(v) >= 25 and cuts:
            rows.append((CAT_NAMES[t], len(cuts), len(v), statistics.median(c[0] for c in cuts), max(cuts)))
    if len(rows) < 4:
        return None
    rows.sort(key=lambda r: -r[1] / r[2])
    pc = lambda r: round(100 * r[1] / r[2])
    r = rows[0]
    if pc(r) < 20:
        return None
    day = f"{then.day} {then:%B}"
    return {"angle": "category", "strength": r[1] / r[2] * 6,
            "headline": f"{pc(r)}% of {r[0]} are cheaper than they were four weeks ago",
            "points": [f"{r[1]} of the {r[2]} {r[0]} we track cost less than on {day}, by at least 3% and £5",
                       f"The typical cut is {round(r[3] * 100)}%. The biggest: {r[4][3]}, from £{r[4][1]:,.2f} to £{r[4][2]:,.2f}",
                       "Next: " + ", ".join(f"{x[0]} ({pc(x)}%)" for x in rows[1:4])],
            "chart": [(x[0][:1].upper() + x[0][1:], pc(x)) for x in rows[:6]], "chartTitle": "Share cheaper than four weeks ago (%)"}


def story_brand(mods):
    """The brand with the most clubs at a real low. Only models that have moved (5% or more), at two or more shops, over 60 days or
    more: a price that never changes is always at its 'lowest', which once made one shop's junior range look like news
    (John, 1 Jan 2027: 17 of its 37 'lowest prices' had never changed)."""
    tot, low = Counter(), Counter()
    for m in mods:
        h = m.get("history") or []
        if m.get("group") != "club" or len(m.get("retailers") or []) < 2 or len(h) < 2:
            continue
        if (date.fromisoformat(h[-1][0]) - date.fromisoformat(h[0][0])).days < 60:
            continue
        ps = [x[1] for x in h]
        tot[m["brand"]] += 1
        low[m["brand"]] += ps[-1] <= min(ps) * 1.001 and min(ps) <= max(ps) * .95
    rows = [(b, low[b] / tot[b], low[b], tot[b]) for b in tot if tot[b] >= 25]
    if len(rows) < 4:
        return None
    rows.sort(key=lambda r: -r[1])
    b = rows[0]
    return {"angle": "brand", "strength": b[1] * 3,
            "headline": f"{b[0]} has the most clubs at their lowest tracked price",
            "points": [f"{b[2]} of {b[3]} {b[0]} models ({round(b[1] * 100)}%) are at the lowest price we've tracked, after a real fall",
                       "Next: " + ", ".join(f"{r[0]} ({round(r[1] * 100)}%)" for r in rows[1:4]),
                       "Counts clubs sold at two or more shops whose price has moved by 5% or more"],
            "chart": [(r[0][:12], round(r[1] * 100)) for r in rows[:7]], "chartTitle": "Clubs at a real low (%)"}


def chart(rows, title, path):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 900
    f = lambda s: ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"), s)
    im = Image.new("RGB", (W, H), (20, 33, 26))
    d = ImageDraw.Draw(im)
    d.text((60, 50), title, font=f(44), fill=(255, 255, 255))
    top = max(v for _, v in rows) or 1
    bw = (W - 160) / len(rows)
    for i, (label, v) in enumerate(rows):
        h = 560 * max(0, v) / top
        x = 80 + i * bw
        d.rounded_rectangle([x + 12, 760 - h, x + bw - 12, 760], 10, fill=(63, 174, 41) if v == top else (90, 120, 100))
        txt = f"{v:g}"
        d.text((x + bw / 2 - d.textlength(txt, font=f(32)) / 2, 760 - h - 46), txt, font=f(32), fill=(255, 255, 255))
        d.text((x + bw / 2 - d.textlength(label, font=f(24)) / 2, 780), label, font=f(24), fill=(196, 208, 200))
    d.text((60, H - 70), "Source: GolfPrice AI price tracking · golfpriceai.com", font=f(26), fill=(63, 174, 41))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "PNG", optimize=True)


def main():
    mods = models()
    cands = [s for s in (story_weekday(mods), story_depreciation(mods), story_category(mods), story_brand(mods)) if s]
    if not cands:
        print("not enough data for a story"); return
    old = json.loads((OUT / "story.json").read_text()) if (OUT / "story.json").exists() else {}
    used = old.get("used") or {}  # {month: angle}: the last two months' angles step back, so the story changes
    used = {k: v for k, v in sorted(used.items())[-6:] if k != now().strftime("%Y-%m")}
    prev = list(used.values())[-2:]
    cands.sort(key=lambda s: -(s["strength"] * (0.6 if s["angle"] in prev else 1)))
    s = cands[0]
    month = now().strftime("%Y-%m")
    img = ROOT / "social" / "stories" / f"{month}.png"
    chart(s["chart"], s["chartTitle"], img)
    note = (f"{s['headline']}\n\n" + "\n".join(f"• {p}" for p in s["points"]) +
            f"\n\nMethod: GolfPrice AI tracks the lowest new UK price of {len(mods):,} golf equipment models across multiple UK retailers "
            "every six hours. Figures are from our own tracked history; no 'was' prices are used. Dates are the day a new price "
            "first appeared in retailers' feeds.\n"
            f"Chart: {SITE}/social/stories/{month}.png")
    out = {"month": month, "angle": s["angle"], "headline": s["headline"], "points": s["points"], "chart": f"/social/stories/{month}.png",
           "pressNote": note, "alternatives": [c["headline"] for c in cands[1:]], "used": {**used, month: s["angle"]}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "story.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    email_owner(f"GolfPrice AI · this month's data story: {s['headline']}",
                "<p>" + note.replace("\n", "<br>") + "</p><p>Other angles: " + "; ".join(out["alternatives"]) + "</p>")
    print(s["headline"])
    # the month's headline also leads the Fairway Index, the permanent page writers can cite (idea golf-price-index)
    try:
        import index_story
        index_story.main()
    except Exception as e:
        print("index story failed:", e)


if __name__ == "__main__":
    main()
