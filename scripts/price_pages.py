"""Price-history pages: one static HTML page per model under /prices/<slug>/,
plus category hubs, written fresh on every pipeline run.

Everything on these pages comes from GolfPrice AI's own data: the live
catalogue and the price history we record every 6 hours. Nothing is copied
from retailers and nothing is invented (no reviews, no ratings, no specs).

Which pages get built is controlled by data/price-pages.json:

  {"mode": "pilot", "pilot": [model slugs], "hubs": [hub slugs]}
      Only the listed pages are built, and they carry a noindex tag so
      Google ignores them while they're being reviewed.

  {"mode": "live", ...}
      Every model that passes the quality gate gets a page, plus every hub,
      all indexable and listed in the sitemap.

Files are only rewritten when their content changes, so a page's commit
history matches its real price changes.
"""
import html
import json
import re
import urllib.parse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import partner_picks
import site_chrome
import catalogue  # reads and writes data/products.json

ROOT = Path(__file__).resolve().parent.parent
PRICES_DIR = ROOT / "prices"
CONFIG_FILE = ROOT / "data" / "price-pages.json"
SITE = "https://golfpriceai.com"

RETAILERS = {
    "awin-clickgolf": "Clickgolf",
    "awin-affordablegolf": "Affordable Golf",
    "awin-majorgolf": "Major Golf Direct",
    "awin-scottsdalegolf": "Scottsdale Golf",
    "awin-callaway": "Callaway Golf",
    "awin-callawaypreowned": "Callaway Golf Preowned",
    "awin-payntr": "PAYNTR Golf",
    "awin-clarkesgolf": "Clarkes Golf",
    "awin-ogio": "OGIO",
    "awin-clubhousegolf": "Clubhouse Golf",
    "awin-precisionpro": "Precision Pro",
    "awin-discountgolfstore": "Discount Golf Store",
}

# type -> (hub slug, plural label, singular noun, nav section)
TYPES = {
    "driver": ("drivers", "Drivers", "driver", "clubs"),
    "wood": ("fairway-woods", "Fairway woods", "fairway wood", "clubs"),
    "hybrid": ("hybrids", "Hybrids", "hybrid", "clubs"),
    "irons": ("irons", "Iron sets", "iron set", "clubs"),
    "wedge": ("wedges", "Wedges", "wedge", "clubs"),
    "putter": ("putters", "Putters", "putter", "clubs"),
    "ball": ("golf-balls", "Golf balls", "golf ball", "accessories"),
    "bag": ("golf-bags", "Golf bags", "golf bag", "accessories"),
    "gps-watch": ("gps-watches", "GPS watches", "GPS watch", "accessories"),
    "rangefinder": ("rangefinders", "Rangefinders", "rangefinder", "accessories"),
    "electric-trolley": ("electric-trolleys", "Electric trolleys", "electric trolley", "accessories"),
    "launch-monitor": ("launch-monitors", "Launch monitors", "launch monitor", "accessories"),
    "set": ("golf-package-sets", "Golf package sets", "package set", "clubs"),
    "junior-set": ("junior-golf-sets", "Junior golf sets", "junior golf set", "clubs"),
}
# Hubs built by sets_pages.py (a fuller guide) instead of the standard hub.
GUIDE_HUBS = {"golf-package-sets", "junior-golf-sets"}
# Never in homepage picks, the social feed or the Friday email (junior rule).
NOT_IN_PICKS = {"junior-set"}
HUB_TYPES = {v[0]: k for k, v in TYPES.items()}
# Filled each run by build() from brand_pages.plan(): model slug -> its
# brand + category page, and category -> [(brand, page url)] for the hubs.
BRAND_LINK = {}
DRAFTABLE = set()  # slugs in this run's Bag Draft catalogue
BRAND_CHIPS = {}
CLUB_TYPES = {"driver", "wood", "hybrid", "irons", "wedge", "putter"}
TYPE_ICON = {"driver": "driver", "wood": "wood", "hybrid": "hybrid", "irons": "irons", "wedge": "wedge",
             "putter": "putter", "ball": "ball", "gps-watch": "gps-watch", "rangefinder": "rangefinder",
             "electric-trolley": "pushcart", "bag": "accessories", "launch-monitor": "sensor",
             "set": "irons", "junior-set": "irons"}
SHOP_CATEGORY = {"driver": "driver", "wood": "wood", "hybrid": "hybrid", "irons": "irons", "wedge": "wedge",
                 "putter": "putter", "ball": "ball", "bag": "bag"}


# ---------------------------------------------------------------- formatting
def esc(s):
    return html.escape(str(s), quote=True)


def money(n):
    return f"£{n:,.2f}"


def long_date(d):
    d = d if isinstance(d, date) else date.fromisoformat(d)
    return f"{d.day} {d.strftime('%b %Y')}"


def short_date(d):
    d = d if isinstance(d, date) else date.fromisoformat(d)
    return f"{d.day} {d.strftime('%b')}"


def plural(n, word, many=None):
    return f"{n:,} {word if n == 1 else (many or word + 's')}"


def join_words(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def retailer_name(src):
    return RETAILERS.get(src, src.replace("awin-", "").title())


# ---------------------------------------------------------------- reading listing details
LEFT_RX = re.compile(r"\b(left hand|left-hand|lh)\b", re.I)
LOFT_RX = re.compile(r"\b(\d{1,2}(?:\.\d)?)\s?(?:\*|°|deg\b)", re.I)
WEDGE_LOFT_RX = re.compile(r"\b(4[6-9]|5\d|6[0-4])(?:\.\d{2})?\s?(?:\*|°|deg\b|/|\.\d{2}\b)", re.I)
FLEX_RX = [("Extra stiff", r"\b(extra stiff|x-?stiff|tour x)\b"), ("Stiff", r"\bstiff\b"),
           ("Regular", r"\bregular\b"), ("Senior", r"\b(senior|a-?flex|lite)\b"), ("Ladies", r"\bladies\b")]
SET_SEQ = ["3", "4", "5", "6", "7", "8", "9", "PW", "GW", "SW", "LW"]
SET_RX = re.compile(r"\b([3-9])\s?-\s?(PW|GW|AW|SW|LW|[4-9])\b", re.I)
EXTRA_RX = re.compile(r"\+\s?(AW|GW|SW|LW|\d{2}\s?\*?)", re.I)
BATTERY_RX = re.compile(r"\b(18|27|36)[ -]?hole\b|\b(extended)\b", re.I)


def iron_set(name):
    m = SET_RX.search(name)
    if not m:
        return None
    start, end = m.group(1), m.group(2).upper().replace("AW", "GW")
    if end not in SET_SEQ:
        return None
    count = SET_SEQ.index(end) - SET_SEQ.index(start) + 1 + len(EXTRA_RX.findall(name))
    label = f"{m.group(1)}-{m.group(2).upper()}"
    extras = [x.upper().replace(" ", "") for x in EXTRA_RX.findall(name)]
    if extras:
        label += "+" + "+".join(extras)
    return f"{label} ({count} clubs)" if count > 1 else None


def listing_options(p, type_key):
    """The configuration facts a shopper picks between, read from the name."""
    name = p.get("name", "")
    out = {}
    if type_key in CLUB_TYPES:
        out["Hand"] = "Left" if LEFT_RX.search(name) else "Right"
        if type_key in ("driver", "wood", "hybrid"):
            m = LOFT_RX.search(name)
            if m:
                out["Loft"] = f"{m.group(1)}°"
        if type_key == "wedge":
            m = WEDGE_LOFT_RX.search(name)
            if m:
                out["Loft"] = f"{m.group(1)}°"
        if type_key != "putter":
            for label, rx in FLEX_RX:
                if re.search(rx, name, re.I):
                    out["Flex"] = label
                    break
        if type_key == "irons":
            s = iron_set(name)
            if s:
                out["Set makeup"] = s
            if re.search(r"\bgraphite\b", name, re.I):
                out["Shaft"] = "Graphite"
            elif re.search(r"\bsteel\b", name, re.I):
                out["Shaft"] = "Steel"
    elif type_key == "electric-trolley":
        m = BATTERY_RX.search(name)
        if m:
            out["Battery"] = "36 hole" if m.group(2) else f"{m.group(1)} hole"
        out["Version"] = "With GPS" if re.search(r"\bgps\b", name, re.I) else "Standard"
    elif type_key in ("gps-watch", "rangefinder", "bag", "ball"):
        if p.get("colour"):
            out["Colour"] = p["colour"].title()
        if type_key == "rangefinder" and re.search(r"\bslope\b", name, re.I):
            out["Slope"] = "With slope"
    return out


# ---------------------------------------------------------------- model view
class Model:
    def __init__(self, m, products_by_id, today):
        self.m = m
        self.today = today
        self.name = m["name"]
        self.slug = m["slug"]
        self.type = m["type"]
        self.hub_slug, self.hub_label, self.noun, self.section = TYPES[self.type]
        self.is_ball = self.type == "ball"
        self.listings = [products_by_id[i] for i in m.get("listingIds", []) if i in products_by_id]
        self.preowned = [products_by_id[i] for i in m.get("preownedIds", []) if i in products_by_id]
        self.low_price = m["minPrice"]
        self.history = [(date.fromisoformat(d), p) for d, p in m.get("history") or []]
        self.days = m.get("historyDays") or 0

    # price of one listing in the unit the page compares (per dozen for balls)
    def unit(self, p):
        if self.is_ball:
            from models import ball_pack_size
            size = ball_pack_size(p["name"])
            return round(p["salePrice"] / size * 12, 2) if size else None
        return p["salePrice"]

    def pack_note(self, p):
        if not self.is_ball:
            return ""
        from models import ball_pack_size
        stated = ball_pack_size(p["name"], assume_dozen=False)
        if stated is None:
            return "pack size not stated"
        if stated == 48 and re.search(r"4 for 3", p["name"], re.I):
            return "4 dozen for the price of 3"
        return {3: "3-ball sleeve", 6: "6-ball pack", 12: "12-ball pack", 15: "15-ball pack",
                24: "2 dozen", 36: "3 dozen", 48: "4 dozen"}.get(stated, f"{stated} balls")

    def priced(self):
        rows = [(self.unit(p), p) for p in self.listings]
        return [(u, p) for u, p in rows if u is not None and u >= self.low_price - 0.005]

    def retailer_rows(self):
        by = defaultdict(list)
        for u, p in self.priced():
            by[p["source"]].append((u, p))
        rows = []
        for src, items in by.items():
            items.sort(key=lambda x: x[0])
            u, cheapest = items[0]
            names = {p["name"] for _, p in items}
            rows.append({
                "retailer": retailer_name(src),
                "price": u,
                "from": len({x for x, _ in items}) > 1,
                "options": len(names),
                "url": cheapest["affiliateUrl"],
                "listing": cheapest,
                "note": self.pack_note(cheapest),
            })
        rows.sort(key=lambda r: (r["price"], r["retailer"]))
        return rows

    def option_groups(self):
        groups = defaultdict(lambda: defaultdict(list))
        for u, p in self.priced():
            for k, v in listing_options(p, self.type).items():
                groups[k][v].append((u, p))
        order = ["Set makeup", "Hand", "Loft", "Flex", "Shaft", "Battery", "Version", "Slope", "Colour"]
        out = []
        for k in order:
            if k not in groups or (len(groups[k]) < 2 and k not in ("Hand",)):
                continue
            vals = []
            for v, items in groups[k].items():
                srcs = {p["source"] for _, p in items}
                vals.append({"value": v, "count": len({p["name"] for _, p in items}), "from": min(u for u, _ in items),
                             "retailers": len(srcs)})
            if k == "Loft":
                vals.sort(key=lambda x: float(x["value"].rstrip("°")))
            elif k == "Set makeup":
                vals.sort(key=lambda x: x["from"])
            else:
                vals.sort(key=lambda x: -x["count"])
            out.append((k, vals[:10]))
        return out

    def left_handed(self):
        lefts = [(u, p) for u, p in self.priced() if LEFT_RX.search(p["name"])]
        if not lefts:
            return None
        return {"count": len({p["name"] for _, p in lefts}), "from": min(u for u, _ in lefts),
                "retailers": sorted({retailer_name(p["source"]) for _, p in lefts})}

    def image(self):
        # Men's listings first (a women's photo shouldn't front a unisex model), then cheapest.
        for _, p in sorted(self.priced(), key=lambda x: (bool(WOMEN_PHOTO_RX.search(x[1].get("name", ""))), x[0])):
            if p.get("image"):
                return p["image"]
        # No new listing has a photo (one retailer's feed sends none for some products, 2 Dec 2026): the same
        # model's photo from a preowned listing is still the right product, and Google wants one for product results.
        for p in self.preowned:
            if p.get("image"):
                return p["image"]
        return None

    def per(self):
        return " per dozen" if self.is_ball else ""

    # -------------------------------------------------------------- history facts
    def series_daily(self):
        """Expand the change-point history into one price per day."""
        if not self.history:
            return []
        out = []
        pts = self.history
        for i, (d, p) in enumerate(pts):
            end = pts[i + 1][0] if i + 1 < len(pts) else self.today
            cur = d
            while cur < end or (i + 1 == len(pts) and cur <= end):
                out.append((cur, p))
                cur = date.fromordinal(cur.toordinal() + 1)
        return out

    def facts(self):
        daily = self.series_daily()
        if not daily:
            return None
        prices = [p for _, p in daily]
        current = prices[-1]
        changes = sum(1 for a, b in zip(prices, prices[1:]) if a != b)
        since = daily[-1][0]
        for d, p in reversed(daily):
            if p != current:
                break
            since = d
        return {
            "first": daily[0][0], "days": len(daily), "low": min(prices), "high": max(prices),
            "avg": round(sum(prices) / len(prices), 2), "changes": changes, "current": current,
            "since": since,
        }

    def events(self):
        return [dict(e, date=date.fromisoformat(e["date"])) for e in self.m.get("events") or []]

    def verdict(self):
        f = self.facts()
        v = self.m.get("verdict") or {}
        label = v.get("label", "tracking")
        if not f or f["days"] < 30:
            return ("tracking", "Tracking started",
                    f"We've tracked the {self.name} for {plural(f['days'] if f else 0, 'day')}; a verdict appears at 30 days.")
        cur, low, high, days = f["current"], f["low"], f["high"], f["days"]
        held = (self.today - f["since"]).days + 1
        if label == "good":
            cuts = [e for e in self.events() if e["kind"] == "price_cut"]
            why = f" after a price cut on {short_date(cuts[-1]['date'])}" if cuts else ""
            return ("good", "Good time to buy",
                    f"{money(cur)}{self.per()} is the lowest price in {days} days of tracking{why}.")
        if label == "wait":
            rises = [e for e in self.events() if e["kind"] == "price_rise"]
            when = f" It went up on {short_date(rises[-1]['date'])}." if rises else ""
            return ("wait", f"Wait if you can: {money(cur - low)} above its tracked low",
                    f"It was {money(low)}{self.per()} earlier in our {days} days of tracking.{when} "
                    f"Set a price alert and we’ll email you if it comes back down.")
        if cur <= low:
            body = (f"The cheapest option has been {money(cur)}{self.per()} since {short_date(f['since'])}, "
                    f"the lowest in {days} days of tracking." if held < days else
                    f"The cheapest option has held at {money(cur)}{self.per()} for all {days} days we've tracked it.")
            return ("typical", f"Typical price: steady for {plural(held, 'day')}", body + " No sign of a drop coming.")
        return ("typical", "Typical price",
                f"{money(cur)}{self.per()} today. Over {days} days it has ranged from {money(low)} to {money(high)}.")


# ---------------------------------------------------------------- chart
def nice_ticks(lo, hi, n=4):
    span = hi - lo or max(hi * 0.1, 1)
    raw = span / (n - 1)
    mag = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 1
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag
        if step >= raw:
            break
    start = (lo // step) * step
    ticks = []
    t = start
    while t < hi + step * 0.999:
        ticks.append(round(t, 2))
        t += step
    if len(ticks) < 2:
        ticks.append(ticks[-1] + step)
    return ticks


def chart_svg(model, phone=False):
    daily = model.series_daily()
    if len(daily) < 2:
        return ""
    # Two drawings of the same chart: a wide one, and a narrow one whose
    # text stays readable when a phone shrinks it to fit.
    W, H, L, R, T, B = (380, 250, 50, 10, 20, 34) if phone else (1000, 270, 64, 24, 24, 44)
    d0, d1 = daily[0][0], daily[-1][0]
    span_days = max((d1 - d0).days, 1)
    prices = [p for _, p in daily]
    ticks = nice_ticks(min(prices) * 0.97, max(prices) * 1.03)
    ylo, yhi = ticks[0], ticks[-1]

    def x(d):
        return L + (W - L - R) * (d - d0).days / span_days

    def y(p):
        return T + (H - T - B) * (1 - (p - ylo) / (yhi - ylo))

    path = f"M{x(daily[0][0]):.1f} {y(daily[0][1]):.1f}"
    for (da, pa), (db, pb) in zip(daily, daily[1:]):
        if pb != pa:
            path += f" H{x(db):.1f} V{y(pb):.1f}"
    path += f" H{x(d1):.1f}"

    grid = "".join(f'<line x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>' for t in ticks)
    ylabels = "".join(f'<text x="{L - 10}" y="{y(t) + 4:.1f}">£{t:,.0f}</text>' for t in ticks)
    # x labels: first day, the 1st of each month, today
    xl = [(d0, "start")]
    m = date(d0.year, d0.month, 1)
    while True:
        m = date(m.year + (m.month // 12), m.month % 12 + 1, 1)
        if m >= d1:
            break
        if (m - d0).days > span_days * (0.2 if phone else 0.12) and (d1 - m).days > span_days * (0.2 if phone else 0.08):
            xl.append((m, "middle"))
    xl.append((d1, "end"))
    xlabels = "".join(f'<text x="{x(d):.1f}" y="{H - 14}" text-anchor="{a}">{short_date(d)}</text>' for d, a in xl)

    # Explain the biggest move, so a new cheaper retailer isn't mistaken for a price cut.
    note = ""
    evs = [e for e in model.events() if d0 < e["date"] <= d1]
    if evs:
        e = max(evs, key=lambda e: abs(e["to"] - e["from"]))
        ex = x(e["date"])
        text = {"new_listing": ("A cheaper listing appeared", "Not a price cut"),
                "price_cut": (f"Price cut: {money(e['from'])} to {money(e['to'])}", "A retailer lowered its price"),
                "price_rise": (f"Price rise: {money(e['from'])} to {money(e['to'])}", "The cheapest option went up")}[e["kind"]]
        anchor, tx = ("start", ex + 8) if ex < W * (0.5 if phone else 0.62) else ("end", ex - 8)
        if phone:
            text = (text[0].split(":")[0] if e["kind"] != "new_listing" else "Cheaper listing", text[1] if e["kind"] == "new_listing" else "")
        # Put the note in whichever half of the chart the line isn't in.
        # The text sits right of the marker (after the change) or left of it
        # (before), so check the line's level on that side.
        level = e["to"] if anchor == "start" else e["from"]
        ty = T + 18 if y(level) > (T + H - B) / 2 else H - B - 30
        note = (f'<line x1="{ex:.1f}" x2="{ex:.1f}" y1="{T}" y2="{H - B}" stroke="#16241c" stroke-width="1" stroke-dasharray="4 4"/>'
                f'<text x="{tx:.1f}" y="{ty}" text-anchor="{anchor}" font-weight="600" fill="#16241c">{short_date(e["date"])}: {esc(text[0])}</text>'
                f'<text x="{tx:.1f}" y="{ty + 18}" text-anchor="{anchor}" fill="#5b665f">{esc(text[1])}</text>')
    last_y = y(daily[-1][1])
    label_y = last_y - 12 if last_y > T + 50 else last_y + 22
    desc = (f"Cheapest {model.name} price each day from {short_date(d0)} to {short_date(d1)}: "
            f"low {money(min(prices))}, high {money(max(prices))}, today {money(prices[-1])}.")
    cls = "pp-chart pp-chart-m" if phone else "pp-chart pp-chart-d"
    return f"""<svg class="{cls}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(desc)}">
<g stroke="#eef0ec" stroke-width="1">{grid}</g>
<g font-size="13" fill="#5b665f" text-anchor="end">{ylabels}</g>
<g font-size="13" fill="#5b665f">{xlabels}</g>
<g font-size="13">{note}</g>
<path d="{path}" fill="none" stroke="#3fae29" stroke-width="3" stroke-linejoin="round"/>
<circle cx="{x(d1):.1f}" cy="{last_y:.1f}" r="5" fill="#3fae29"/>
<text x="{x(d1) - 8:.1f}" y="{label_y:.1f}" font-size="13" font-weight="700" fill="#2f8a1f" text-anchor="end">{money(prices[-1])} today</text>
</svg>"""


# ---------------------------------------------------------------- shared page parts
ICON_GROUP_SM = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="vertical-align:-3px;margin-right:6px"><path d="M21 12a8 8 0 01-11.6 7.1L4 20l1-4.6A8 8 0 1121 12z"></path></svg>'
ICON_SHARE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="3"></circle><circle cx="6" cy="12" r="3"></circle><circle cx="18" cy="19" r="3"></circle><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"></path></svg>'
WOMEN_PHOTO_RX = re.compile(r"\b(ladies|lady|women'?s?|womens|female)\b", re.I)
FOURBALL_CSS = '<link rel="stylesheet" href="/css/fourball.css?v=20261018c">\n'
ICON_HEART = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 017-2.6A4 4 0 0119 10c0 5.6-7 10-7 10z"></path></svg>'
ICON_GROUP = '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#2f8a1f" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="8" r="3"></circle><circle cx="16" cy="8" r="3"></circle><path d="M2 20c0-3.3 2.7-6 6-6s6 2.7 6 6M12 14.5c1-.3 2-.5 4-.5 3.3 0 6 2.7 6 6"></path></svg>'
ICON_BELL = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0112 0c0 7 3 9 3 9H3s3-2 3-9"></path><path d="M10.3 21a1.94 1.94 0 003.4 0"></path></svg>'
VERDICT_ICON = {
    "good": '<path d="M12 5v14M6 13l6 6 6-6"></path>',
    "wait": '<path d="M12 19V5M6 11l6-6 6 6"></path>',
    "typical": '<path d="M4 12h16"></path>',
    "tracking": '<circle cx="12" cy="12" r="8"></circle><path d="M12 8v4l3 2"></path>',
}


def thumb_td(img, href=None):
    """A small product photo cell for price tables (empty cell when no photo)."""
    if not img:
        return '<td class="pp-thumb" aria-hidden="true"></td>'
    pic = (f'<img src="{esc(img)}" alt="" loading="lazy" width="56" height="56" referrerpolicy="no-referrer" '
           f'onerror="this.remove()">')
    inner = f'<a href="{esc(href)}" tabindex="-1">{pic}</a>' if href else f'<span>{pic}</span>'
    return f'<td class="pp-thumb" aria-hidden="true">{inner}</td>'


THUMB_HEAD = '<td class="pp-thumb" aria-hidden="true"></td>'


_SEARCH_TITLES = None


def _search_titles(path, title, description):
    """Hand-picked word swaps for pages Google already shows near page one (data/search-titles.json, 15 Dec 2026).
    A swap whose words are no longer on the page is reported, not forced."""
    global _SEARCH_TITLES
    if _SEARCH_TITLES is None:
        try:
            _SEARCH_TITLES = json.loads((Path(__file__).resolve().parent.parent / "data/search-titles.json").read_text(encoding="utf-8")).get("pages", {})
        except (OSError, ValueError):
            _SEARCH_TITLES = {}
    rule = _SEARCH_TITLES.get(path)
    if not rule:
        return title, description
    for field in ("title", "description"):
        for old, new in rule.get(field, []):
            text = title if field == "title" else description
            if old not in text:
                print(f"search-titles: '{old}' not in the {field} of {path} any more")
                continue
            text = text.replace(old, new, 1)
            if field == "title":
                title = text
            else:
                description = text
    return title, description


_RESTING = None


def resting():
    """Weaker pages Google never showed, asked to stay out of Google only (data/seo-rest.json, 1 Jan 2027).
    Bing and the AI apps that read it still see them."""
    global _RESTING
    if _RESTING is None:
        try:
            _RESTING = set(json.loads((Path(__file__).resolve().parent.parent / "data/seo-rest.json").read_text(encoding="utf-8")).get("rest", []))
        except (OSError, ValueError):
            _RESTING = set()
    return _RESTING


def page_shell(*, title, description, canonical, body, section, schema, noindex, extra_head="",
               og_image=None):
    title, description = _search_titles(canonical.replace(SITE, "", 1), title, description)
    # The picture shown when the page is shared (WhatsApp, Facebook, X...):
    # the product photo for a price page, the section photo for a guide,
    # otherwise the site's own share image.
    if not og_image:
        path = canonical.replace(SITE, "", 1)
        og_image = ("/assets/photos/golf-gifts.jpg" if path.startswith("/prices/golf-gifts")
                    else _index_photo(path) or "/assets/social-share.jpg")
    og_image_url = og_image if og_image.startswith("http") else SITE + og_image
    robots = '<meta name="robots" content="noindex, follow">\n' if noindex else ""
    if not noindex and canonical.replace(f"{SITE}/prices/", "", 1).strip("/") in resting():
        robots = '<meta name="googlebot" content="noindex, follow">\n'
    schema_html = "".join(
        f'<script type="application/ld+json">{json.dumps(s, ensure_ascii=False, separators=(",", ":"))}</script>\n'
        for s in schema)
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{robots}<link rel="canonical" href="{canonical}">
<link rel="icon" href="/assets/logo-full.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/style.css">
<link rel="stylesheet" href="/css/site.css?v=20261101b">
<link rel="stylesheet" href="/css/prices.css?v=20261214">
<meta property="og:type" content="website">
<meta property="og:site_name" content="GolfPrice AI">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{esc(og_image_url)}">
<meta name="twitter:card" content="summary_large_image">
{extra_head}{schema_html}</head>
<body data-section="{section}">
<a href="#main-content" class="skip-link">Skip to content</a>
{site_chrome.header_html()}
<main id="main-content" class="pp">
{body}
</main>
{site_chrome.footer_html()}
<script src="/js/analytics.js"></script>
<script src="/js/cookie-consent.js"></script>
<script src="/js/site.js?v=20261111b" defer></script>
</body>
</html>
"""


def breadcrumb(items):
    """items: list of (label, url or None). Returns (html, schema)."""
    parts, schema = [], []
    for i, (label, url) in enumerate(items):
        last = i == len(items) - 1
        if url and not last:
            parts.append(f'<a href="{url}">{esc(label)}</a>')
        else:
            parts.append(f'<span{" aria-current=\"page\"" if last else ""}>{esc(label)}</span>')
        # Google needs a link for every step except the last, so steps
        # without a page of their own (the brand on a model page) are shown
        # but left out of the structured data.
        if not url and not last:
            continue
        entry = {"@type": "ListItem", "position": len(schema) + 1, "name": label}
        if url:
            entry["item"] = SITE + url
        schema.append(entry)
    html_ = '<nav class="pp-crumbs" aria-label="Breadcrumb">' + '<span class="pp-sep">›</span>'.join(parts) + "</nav>"
    return html_, {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": schema}


def method_note(today, gift=False, onward=True):
    return (while_here(gift) if onward else "") + f"""<section class="pp-method">
  <p>Checked {long_date(today)}. Prices can change at the retailer, so check before you buy. <a href="/how-we-check-prices/">How we track prices</a>. We may earn a commission from links; it never changes the order or the verdict.</p>
</section>"""


# ---------------------------------------------------------------- model page
def model_link(m, built, today_hint=None):
    """Where a mention of another model should point: its page if it has
    one, otherwise a shop search that finds it."""
    if m["slug"] in built:
        return f"/prices/{m['slug']}/"
    cat = SHOP_CATEGORY.get(m["type"], "accessories")
    q = re.sub(r"[^a-z0-9.]+", "+", m["name"].lower()).strip("+")
    return f"/shop.html?category={cat}&amp;q={q}"


def related(m, all_models, limit=4):
    same_type = [x for x in all_models if x["type"] == m["type"] and x["slug"] != m["slug"] and x["gate"]["passes"]]
    price = m["minPrice"]
    brand_sibs = sorted([x for x in same_type if x["brand"] == m["brand"]], key=lambda x: abs(x["minPrice"] - price))[:2]
    others = sorted([x for x in same_type if x["brand"] != m["brand"] and abs(x["minPrice"] - price) <= price * 0.25],
                    key=lambda x: (-len(x["retailers"]), abs(x["minPrice"] - price)))
    picks, brands = [], set()
    for x in others:
        if x["brand"] not in brands:
            picks.append(x)
            brands.add(x["brand"])
        if len(picks) >= limit - len(brand_sibs):
            break
    out = [("Same brand", x) for x in brand_sibs] + [("Similar price", x) for x in picks]
    # Internal linker (approved through the Fix pack): pages that need a lift get
    # a link from their strongest related pages. data/agent-links.json
    boost = _agent_boosts().get(m["slug"], [])
    if boost:
        by_slug = {x["slug"]: x for x in all_models}
        lifts = [("Popular right now", by_slug[t]) for t in boost if t in by_slug and t != m["slug"]][:1]
        out = lifts + [o for o in out if o[1]["slug"] not in {l[1]["slug"] for l in lifts}]
    return out[:limit]


_BOOSTS = None


def _agent_boosts():
    """source slug -> [target slugs], from data/agent-links.json (empty if missing)."""
    global _BOOSTS
    if _BOOSTS is None:
        _BOOSTS = {}
        try:
            import json as _json
            from pathlib import Path as _Path
            links = _json.loads((_Path(__file__).resolve().parent.parent / "data" / "agent-links.json").read_text())
            for target, info in (links.get("boost") or {}).items():
                for src in info.get("from", []):
                    _BOOSTS.setdefault(src, []).append(target)
        except Exception:
            _BOOSTS = {}
    return _BOOSTS


# Reach lead (.github/REACH.md, 16 Dec 2026): a brand search Google answers with one model's page
# ("motocaddy trolleys" shows the SE page near page one). On that page, answer the range question
# first, from today's prices. slug -> (brand, type, the question as golfers ask it)
RANGE_ASKED = {
    "motocaddy-se-electric-trolley": ("Motocaddy", "electric-trolley", "How much are Motocaddy trolleys in the UK?"),
    # 18 Dec 2026: "mizuno fairway woods" shows this page at about 9.6. Counts every Mizuno fairway wood
    # we price (each has its own page), not only those in search, so the range is the honest whole.
    "mizuno-st-max-230-fairway-wood": ("Mizuno", "wood", "How much are Mizuno fairway woods in the UK?", "all"),
    # Reach pack 1 Jan 2027: "srixon golf bags" nearly ranks with this page (seo-opportunities.json).
    # Counts every Srixon bag we price, so the answer is the whole range, not one model.
    "srixon-srx-weatherproof-stand-bag-golf-bag": ("Srixon", "bag", "How much are Srixon golf bags in the UK?", "all"),
}


# Reach lead (.github/REACH.md, 23 Dec 2026): Google shows the FX3 page near page one for "powakaddy fx3"
# and "powakaddy fx3 ebs", so the page answers the difference between the two versions honestly from our
# own record. slug -> (the other version's slug, (short names), question, what differs, when each wins)
VARIANT_ASKED = {
    "powakaddy-fx3-electric-trolley": (
        "powakaddy-fx3-ebs-electric-trolley", ("FX3", "FX3 EBS"),
        "PowaKaddy FX3 or FX3 EBS: what’s the difference?",
        "The EBS adds PowaKaddy’s Electronic Braking System, which controls the trolley’s speed going downhill; "
        "otherwise it’s the same FX3.",
        "On a flat course the plain FX3 is the better value; on a hilly one, the braking is what the extra pays for."),
}


def variant_faq(model, all_models):
    """(question, ~90-word answer) comparing this model with its other version, or None."""
    spec = VARIANT_ASKED.get(model.slug)
    if not spec:
        return None
    other_slug, (me_short, ot_short), q, differs, wins = spec
    other = next((x for x in (ALL_MODELS or all_models) if x["slug"] == other_slug), None)
    if not other or not other.get("minPrice") or len(model.m.get("retailers") or []) < 2:
        return None
    me_p, ot_p = model.low_price, other["minPrice"]
    gap = ot_p - me_p
    if gap <= 0:  # the extra feature no longer costs more: say so rather than repeat a stale verdict
        wins = f"Today the {ot_short} costs no more, so it’s the one to buy."
    ans = (f"{differs} Today the {me_short} is {money(me_p)} and the {ot_short} {money(ot_p)}"
           + (f", a {money(gap)} gap" if gap > 0 else ""))
    mine, theirs = dict(model.m.get("history") or []), dict(other.get("history") or [])
    both = sorted(set(mine) & set(theirs))
    if len(both) >= 5 and model.m.get("low") and other.get("low"):
        import statistics
        typ = statistics.median(theirs[d] - mine[d] for d in both)
        days = min(model.days, other.get("historyDays") or 0)
        ans += (f"; over the {days} days we’ve tracked both it has typically been {money(typ)} "
                f"(lowest tracked: {money(float(model.m['low']))} and {money(float(other['low']))})")
    n = len({*(model.m.get("retailers") or {}), *(other.get("retailers") or {})})
    ans += f". {wins} We compare both at {n} UK retailers, checked every 6 hours."
    return (q, ans)


def range_faq(model, all_models):
    """(question, answer) on the brand's whole range of this type, or None."""
    spec = RANGE_ASKED.get(model.slug)
    if not spec:
        return None
    brand, t, q = spec[:3]
    every = len(spec) > 3 and spec[3] == "all"
    pool = (ALL_MODELS or all_models) if every else all_models
    rng = sorted([x for x in pool if x.get("brand") == brand and x["type"] == t
                  and (x.get("listingIds") if every else x["gate"]["passes"]) and x.get("minPrice")], key=lambda x: x["minPrice"])
    if len(rng) < 4 or t not in TYPES:
        return None
    noun = TYPES[t][1].lower()
    lo, hi = rng[0], rng[-1]
    this = "this " + model.name.replace(brand, "").strip() if lo["slug"] == model.slug else "the " + lo["name"]
    ans = (f"We track {len(rng)} {brand} {noun} across multiple UK retailers, from {money(lo['minPrice'])} for "
           f"{this} to {money(hi['minPrice'])} for the {hi['name']} today.")
    remote = [x for x in rng if "remote" in x["slug"] or "follow" in x["slug"]]
    if remote:
        ans += (f" The cheapest with remote control is the {remote[0]['name']} at {money(remote[0]['minPrice'])}, "
                f"and every one is compared side by side on our {brand} {noun} page, checked every 6 hours.")
    elif lo["slug"] != model.slug:
        pos = [x["slug"] for x in rng].index(model.slug) + 1 if model.slug in [x["slug"] for x in rng] else None
        if pos:
            nth = {2: "2nd", 3: "3rd"}.get(pos, f"{pos}th")
            where = "the dearest" if pos == len(rng) else f"the {nth} cheapest"
            ans += (f" At {money(model.low_price)}, this one is {where} of the {len(rng)}, "
                    f"and each has its own page with its price history, checked every 6 hours.")
    return (q, ans)


def compare_block(model, all_models, today):
    """How this model sits against every other model of its type we track:
    price rank, the typical price, its discount off RRP against the typical
    discount, how many rivals dropped lately, and its brand's range. All from
    our own tracked data, so every page says something only it can say.
    Returns (html, (question, answer)) or ("", None) when there's too little to compare."""
    m, t = model.m, model.type
    same = [x for x in all_models if x["type"] == t and x["gate"]["passes"] and x.get("minPrice")]
    if len(same) < 4 or t not in TYPES:
        return "", None
    plural_noun = TYPES[t][1].lower().replace("gps", "GPS")
    per = " per dozen" if model.is_ball else ""
    price = model.low_price
    n = len(same)
    pricier = sum(1 for x in same if x["minPrice"] > price + 0.005)
    cheaper = sum(1 for x in same if x["minPrice"] < price - 0.005)
    prices = sorted(x["minPrice"] for x in same)
    median = prices[n // 2] if n % 2 else (prices[n // 2 - 1] + prices[n // 2]) / 2
    if cheaper == 0:
        rank = f"The cheapest of the {n} {plural_noun} we track"
    elif pricier == 0:
        rank = f"The most expensive of the {n} {plural_noun} we track"
    else:
        rank = f"Cheaper than {round(100 * pricier / (n - 1))}% of the {n} {plural_noun} we track"
    vs = "under" if price < median - 0.005 else "over" if price > median + 0.005 else "right on"
    typical = (f"A typical {TYPES[t][2]} costs about {money(median)}{per}; this one is "
               + (f"{money(abs(median - price))} {vs} that." if vs != "right on" else "right on it."))
    tiles = [(rank, typical)]
    # discount off RRP, against the typical discount for the type
    discs = sorted(round(100 * (x["rrp"] - x["minPrice"]) / x["rrp"]) for x in same
                   if x.get("rrp") and x["rrp"] > x["minPrice"] and not model.is_ball)
    rrp = m.get("rrp")
    disc_line = ""
    if rrp and rrp > price and len(discs) >= 4 and not model.is_ball:
        mine = round(100 * (rrp - price) / rrp)
        td = discs[len(discs) // 2]
        how = "a bigger saving than most" if mine > td + 2 else "a smaller saving than most" if mine < td - 2 else "about the usual saving"
        tiles.append((f"{mine}% under RRP",
                      f"{plural_noun[0].upper() + plural_noun[1:]} typically sell about {td}% under RRP, so that's {how}."))
        disc_line = f" It's {mine}% under RRP, against a typical {td}%."
    # recent movement across the category
    cutoff = (today - timedelta(days=30)).isoformat()
    def cut_lately(x):
        return any(e.get("kind") == "price_cut" and str(e.get("date", "")) >= cutoff for e in (x.get("events") or []))
    moved = sum(1 for x in same if cut_lately(x))
    me_moved = cut_lately(m)
    tiles.append((f"{moved} of {n} dropped in the last 30 days",
                  ("This one has, too." if me_moved else "This one hasn't, so far.")))
    # its brand's range
    bros = sorted((x for x in same if x["brand"] == m["brand"]), key=lambda x: x["minPrice"])
    spec = RANGE_ASKED.get(m["slug"])
    if spec and len(spec) > 3 and spec[3] == "all":  # the same whole range the range question counts, so the page agrees with itself
        bros = sorted((x for x in (ALL_MODELS or all_models) if x.get("brand") == m["brand"] and x["type"] == t
                       and x.get("listingIds") and x.get("minPrice")), key=lambda x: x["minPrice"])
    brand_line = ""
    if len(bros) >= 2:
        pos = [x["slug"] for x in bros].index(m["slug"]) + 1 if m["slug"] in [x["slug"] for x in bros] else None
        nth = {2: "2nd", 3: "3rd"}.get(pos, f"{pos}th")
        where = ("the cheapest" if pos == 1 else "the priciest" if pos == len(bros) else f"the {nth} cheapest") if pos else "one"
        link = BRAND_LINK.get(m["slug"])
        bname = f'<a href="{link}">{esc(m["brand"])} {esc(plural_noun)}</a>' if link else f"{esc(m['brand'])} {esc(plural_noun)}"
        tiles.append((f"{len(bros)} {m['brand']} {plural_noun}",
                      f"From {money(bros[0]['minPrice'])} to {money(bros[-1]['minPrice'])}{per}; this is {where}."))
        brand_line = f" Of the {len(bros)} {m['brand']} {plural_noun} we track, it's {where}."
    cells = "".join(f'<div class="pp-card pp-cmp"><strong>{esc(a)}</strong><span>{esc(b)}</span></div>' for a, b in tiles)
    more = (f'<p class="pp-small">See every one on our <a href="/prices/{TYPES[t][0]}/">{esc(plural_noun)} price guide</a>'
            + (f' or just the {bname}' if len(bros) >= 2 else '') + '.</p>')
    html = f"""<section class="pp-block">
  <h2>How the {esc(model.name)} compares</h2>
  <p class="pp-small">Against every {esc(TYPES[t][2])} we track across multiple UK retailers, at today’s lowest new prices.</p>
  <div class="pp-cmp-grid">{cells}</div>
  {more}
</section>"""
    answer = (f"{rank}, at {money(price)}{per}. A typical {TYPES[t][2]} costs about {money(median)}{per}." + disc_line + brand_line)
    return html, (f"How does the {model.name} compare with other {plural_noun}?", answer)


CADDIE_V = "20261101d"
CADDIE_CSS = f'<link rel="stylesheet" href="/css/caddie.css?v={CADDIE_V}">\n'


def crowd_caddie(model):
    """Crowd Caddie: "Where's this price heading in the next two weeks?"
    Golfers call Cheaper, Holds or Pricier; the alerts worker (/cc/...) locks in
    today's price from this page's data.json and settles the call 14 days later.
    Drawn by js/crowd-caddie.js; the buttons work without any sign-up."""
    per = " per dozen" if model.is_ball else ""
    btns = "".join(f'<button type="button" class="cc-call" data-call="{c}"><b>{t}</b><small>{s}</small></button>'
                   for c, t, s in (("down", "Cheaper", "drops 2%+"), ("same", "Holds", "within 2%"), ("up", "Pricier", "rises 2%+")))
    return f"""<section class="pp-block cc" id="crowd-caddie" data-slug="{esc(model.slug)}" data-price="{model.low_price:.2f}" data-name="{esc(model.name)}" data-per="{per}">
  <div class="cc-grid">
    <div class="cc-card">
      <span class="cc-kick">CROWD CADDIE</span>
      <h2>Where’s this price heading in the next two weeks?</h2>
      <p class="cc-lede">Make your call on the {esc(model.name)}. We lock in today’s {money(model.low_price)}{per} and check back in 14 days.</p>
      <div class="cc-btns" role="group" aria-label="Your call">{btns}</div>
      <div class="cc-mine" hidden aria-live="polite"></div>
      <p class="cc-small"><a href="/play/oracle/">The Oracle board</a></p>
    </div>
    <div class="cc-crowd" aria-live="polite">
      <span class="cc-kick cc-kick-dark">THE CROWD</span>
      <b class="cc-crowd-h">What do UK golfers think?</b>
      <p class="cc-crowd-p"></p>
    </div>
  </div>
</section>"""


def alert_form(model):
    """The "Email me when it drops" box. Posting it is handled by js/site.js;
    the emails come from scripts/alerts.py using the rule described here, so
    keep the two in step."""
    per = " per dozen" if model.is_ball else ""
    # "It's my ball" (Nov 2026 test): the same drop email, for golfers who buy this ball again and again.
    mine = ('<label class="gp-af-mine"><input type="checkbox" name="mine"> <span><b>It’s my ball.</b> I buy these regularly, '
            'so tell me when it’s a good time to stock up.</span></label>') if model.is_ball else ""
    return f"""<section class="pp-block pp-alert" id="price-alert">
  <div class="pp-alert-copy">
    <h2>Email me when the {esc(model.name)} drops</h2>
    <p>It’s {money(model.low_price)}{per} today. We’ll email you if it drops by £5 or 3%, whichever is bigger. Stop any time.</p>
  </div>
  <form class="gp-alert-form" data-model="{esc(model.slug)}" data-model-name="{esc(model.name)}" novalidate>
    {mine}<label class="gp-af-label" for="pp-alert-email">Your email</label>
    <div class="gp-af-row">
      <input id="pp-alert-email" type="email" name="email" autocomplete="email" inputmode="email" placeholder="you@example.com" required>
      <button type="submit" class="gp-af-btn">Email me</button>
    </div>
    <div class="gp-hp" aria-hidden="true"><label>Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label></div>
    <p class="gp-af-small"><a href="/legal/privacy-policy.html">Privacy policy</a></p>
    <p class="gp-af-msg" role="status" aria-live="polite"></p>
  </form>
  {fourball_invite(model)}
</section>"""


def fourball_invite(model):
    """Fourball Alerts: send this model to the group chat. Shown by
    js/fourball.js (it needs the share menu), and lit up after a sign-up."""
    return f"""<div class="fb-invite" id="fourball" hidden>
    <div class="fb-invite-top">{ICON_GROUP}<h3 class="fb-head">Tell your four-ball or society</h3></div>
    <p>Send the link to playing partners eyeing the same {esc(model.noun)}.</p>
    <div class="fb-invite-row">
      <label>Your first name (optional)<input type="text" name="fb-name" maxlength="20" autocomplete="given-name"></label>
      <button type="button" class="gp-af-btn fb-send">Send to my four-ball</button>
    </div>
    <p class="gp-af-small"><a href="/fourball/">How Fourball Alerts work</a></p>
  </div>"""


def bought_box(model):
    """"Bought it? We'll keep watching": one email within 30 days if the price
    drops below what they paid. Sent by scripts/alerts.py (BOUGHTWATCH)."""
    fid = f"bw-{model.slug}"[:60]
    return f"""<details class="pp-bought" id="bought-watch">
  <summary><span><strong>Already bought it?</strong> We’ll tell you if it gets cheaper within 30 days.</span><span class="pp-bought-btn">Watch my price</span></summary>
  <form class="gp-alert-form pp-bought-form" data-bought="{esc(model.slug)}" novalidate>
    <div class="pp-bought-row">
      <label for="{fid}-paid">What you paid{' (per dozen)' if model.is_ball else ''}<input id="{fid}-paid" name="paid" type="text" inputmode="decimal" autocomplete="off" value="{model.low_price:.2f}" required></label>
      <label for="{fid}-email">Your email<input id="{fid}-email" type="email" name="email" autocomplete="email" inputmode="email" placeholder="you@example.com" required></label>
      <button type="submit" class="gp-af-btn">Watch my price</button>
    </div>
    <div class="gp-hp" aria-hidden="true"><label>Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label></div>
    <p class="gp-af-small"><a href="/legal/privacy-policy.html">Privacy policy</a></p>
    <p class="gp-af-msg" role="status" aria-live="polite"></p>
  </form>
</details>"""


def keep_looking(model, hub_url, price):
    """Plain onward links: the brand's range, the nearest 'best under £N'
    guides and the category guide, so a visitor from search has somewhere to go."""
    import compare_pages
    m = model.m
    words = model.hub_label.lower()
    chips = []
    blink = BRAND_LINK.get(m["slug"])
    if blink:
        label = f"All {m['brand']} {words}" if blink.rstrip("/").endswith(model.hub_slug) else f"All {m['brand']} prices"
        chips.append((label, blink))
    budgets = []
    for t, u in compare_pages.BUDGET_CHIPS.get(model.hub_slug) or []:
        mt = re.search(r"£(\d+)", t)
        if mt:
            budgets.append((int(mt.group(1)), u))
    budgets.sort()
    above = [b for b in budgets if b[0] >= price]
    below = [b for b in budgets if b[0] < price]
    if above:
        chips.append((f"Best {words} under £{above[0][0]}", above[0][1]))
    if below:
        chips.append((f"Cheaper: {words} under £{below[-1][0]}", below[-1][1]))
    if hub_url:
        chips.append((f"{model.hub_label} price guide", hub_url))
    if len(chips) < 2:
        return ""
    if m.get("type") == "ball":  # bought together, and few pages linked to the glove guide in the page itself (26 Dec 2026)
        chips.append(("Golf glove prices", "/prices/golf-gloves/"))
    links = "".join(f'<a class="pp-chip" href="{esc(u)}">{esc(t)}</a>' for t, u in chips)
    return f"""<section class="pp-block">
  <h2>Keep looking</h2>
  <div class="pp-chips">{links}</div>
</section>"""


def while_here(gift=False):
    """Three free things to do next, above the footer on price pages."""
    first = (("GIFT IDEAS", "Drop a hint", "Make a golf wishlist with today’s prices and send it to whoever’s buying.",
              "Make a wishlist", "/prices/golf-gifts/") if gift else
             ("PAR PRICE", "Guess today’s prices, scored like a round",
              "Five real bits of golf kit. Eagle, birdie or a double bogey?", "Play today’s round", "/play/par-price/"))
    cards = [first,
             ("LEAGUES", "Take on your mates", "One link for the group chat. Weekly table, loser buys the first round.",
              "Start a league", "/play/leagues/"),
             ("SOCIETY HQ", "Run your golf society for free", "Fixtures, sign-ups, who’s paid and a waiting list. No app needed.",
              "Set up your society", "/societies/")]
    tiles = "".join(f'<a href="{u}"><span class="wyh-k">{k}</span><span class="wyh-h">{esc(h)}</span>'
                    f'<span class="wyh-p">{esc(p)}</span><span class="wyh-go">{esc(go)} →</span></a>'
                    for k, h, p, go, u in cards)
    return f"""<section class="wyh">
  <h2>While you’re here</h2>
  <p>Free golf games and tools that run on real UK prices.</p>
  <div class="wyh-g">{tiles}</div>
</section>"""


PREOWNED_SHOP = "/shop.html?source=awin-callawaypreowned"
USED_FIT_V = "20261102a"


def _pounds(n):
    return f"£{round(n):,}"


ALL_MODELS = []  # every model this run, passing or not (set in build)


def used_query(model, all_models):
    """Shop search for this model's used stock: its name, minus words that
    only its sibling models have ("Qi35 Driver" leaves out "LS" and "Max")."""
    mine = set(model.name.lower().split())
    minus = set()
    for o in (ALL_MODELS or all_models):
        if o["slug"] == model.slug or o["type"] != model.type:
            continue
        words = set(o["name"].lower().split())
        if mine < words:
            minus |= {w for w in words - mine if re.fullmatch(r"[a-z0-9.+]{2,}", w)}
    return "+".join(quote(w) for w in model.name.split() + ["-" + w for w in sorted(minus)][:8])


def used_section(model, new_price, all_models=()):
    """"New or used?" on a model page: the lowest new price next to used and
    ex-demo, a strip of every used price on sale, and a hand / loft / flex
    finder that opens Clubs › Preowned with those filters set."""
    u = model.m.get("used")
    if not u or not u.get("count"):
        return ""
    name, n = model.name, u["count"]
    lo, med, hi = u["min"], u["median"], u["max"]
    save = new_price - lo
    shop = f"{PREOWNED_SHOP}&amp;q={esc(used_query(model, all_models))}"
    used_txt = (f"cheapest used · <b>{_pounds(save)} less than new ({round(save / new_price * 100)}%)</b>"
                if save >= 1 else "cheapest used today")
    if med < new_price - 1:
        take = (f"A typical used {esc(name)} costs <b>{money(med)}</b>, about {_pounds(new_price - med)} less than new."
                + (f" The cheapest saves {_pounds(save)}: worth it if the spec fits you." if save > new_price - med + 1 else ""))
    else:
        take = (f"Used ones cost about the same as new today (typically {money(med)}), so new, with a full warranty, "
                f"is the better buy unless you need a spec only a used one has.")
    strip = ""
    items = u.get("items") or []
    if len(items) >= 3:
        top = max(hi, new_price) * 1.04
        bot = min(lo, new_price) * 0.96
        span = (top - bot) or 1
        pos = lambda v: round((v - bot) / span * 100, 1)
        dots = "".join(f'<i style="left:{pos(it[0])}%;top:{6 + (k % 4) * 8}px"></i>' for k, it in enumerate(items))
        strip = f"""<div class="nu-strip" role="img" aria-label="{n} used prices from {money(lo)} to {money(hi)}; new {money(new_price)}">{dots}
<span class="nu-new" style="left:{pos(new_price)}%"><small>New {money(new_price).replace('.00', '')}</small></span></div>
<div class="nu-axis"><span>{money(bot).split('.')[0]}</span><span>Each dot is one used or ex-demo listing on sale today</span><span>{money(top).split('.')[0]}</span></div>"""
    tiles = [("Cheapest used", money(lo)), ("Typical used", money(med)), ("Dearest used", money(hi))]
    if u.get("exdemo"):
        tiles.append(("Ex-demo from", money(u["exdemo"])))
    tiles_html = "".join(f"<div><small>{a}</small><b>{v}</b></div>" for a, v in tiles)
    fit = ""
    if model.type in CLUB_TYPES and any(u.get(k) for k in ("hand", "loft", "flex")):
        def row(key, label, order=None):
            vals = u.get(key) or {}
            if len(vals) < 1:
                return ""
            keys = sorted(vals, key=(lambda v: float(v.rstrip("°"))) if key == "loft" else (lambda v: (order or []).index(v) if v in (order or []) else 99))
            btns = "".join(f'<button type="button" class="nu-chip" data-k="{key}" data-v="{esc(v)}" aria-pressed="false">{esc(v)}{" hand" if key == "hand" else ""} <small>({vals[v]})</small></button>' for v in keys)
            return f'<div class="nu-row"><span>{label}</span><div>{btns}</div></div>'
        rows_html = (row("hand", "Hand", ["Right", "Left"]) + row("loft", "Loft")
                     + row("flex", "Flex", ["Ladies", "Senior", "Regular", "Stiff/Regular", "Stiff", "Extra stiff"]))
        data = json.dumps([[it[0], it[1], it[2], it[3]] for it in items], separators=(",", ":"))
        fit = f"""<div class="nu-fit" data-items='{esc(data)}' data-shop="{shop}" data-noun="{esc(model.noun)}">
  <h3>Find a used one that fits you</h3>
  {rows_html}
  <div class="nu-go"><a class="nu-btn" href="{shop}">See all {n} used from {money(lo)}</a><span>Opens Clubs › Preowned with your filters</span></div>
</div>
<script src="/js/used-fit.js?v={USED_FIT_V}" defer></script>"""
    else:
        fit = f'<div class="nu-go"><a class="nu-btn" href="{shop}">See all {n} used from {money(lo)}</a></div>'
    return f"""<link rel="stylesheet" href="/css/used.css?v={USED_FIT_V}">
<section class="pp-block nu" id="new-or-used">
  <div class="nu-head"><h2>New or used?</h2><span>{plural(n, "used or ex-demo " + model.noun)} for sale today</span></div>
  <div class="nu-cards">
    <div class="nu-c"><small>New</small><b>{money(new_price)}</b><span>lowest new, in stock · multiple UK retailers</span></div>
    <div class="nu-c nu-used"><small>Used</small><b>{money(lo)}</b><span>{used_txt}</span></div>
    <div class="nu-c nu-take"><small>Our take</small><span>{take}</span></div>
  </div>
  <h3>Used price guide</h3>
  {strip}
  <div class="nu-tiles">{tiles_html}</div>
  {fit}
  <p class="pp-small">Used and ex-demo prices from multiple UK retailers, checked every 6 hours. Condition is the retailer’s own grading. Used clubs never count towards the new price, the verdict or price alerts.</p>
</section>"""


# ---------------------------------------------------------------- embeddable price charts
# /embed/price/<slug>/: a model's price-history chart on its own, for bloggers,
# forums and journalists to put in their articles. Plain HTML and an inline SVG
# (no scripts, nothing fetched), rebuilt with every price run. The copy-paste
# code adds a normal text link under the frame, since links inside an iframe
# don't count as the host page's own.
def embed_page(model):
    daily = model.series_daily()
    if len(daily) < 2:
        return None
    prices = [p for _, p in daily]
    now = prices[-1]
    url = f"{SITE}/prices/{model.slug}/?utm_source=chart-embed&utm_medium=embed&utm_campaign={model.slug}"
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, follow"><link rel="canonical" href="{SITE}/prices/{model.slug}/">
<title>{esc(model.name)} UK price history | GolfPrice AI</title>
<style>*{{box-sizing:border-box}}html,body{{margin:0;background:#fff}}body{{font:14px/1.4 Inter,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#14211a;padding:14px 16px}}
h1{{font-size:17px;margin:0 0 2px}}.s{{color:#4a5a50;font-size:13px;margin:0 0 6px}}.s b{{color:#2b7a1e}}svg{{width:100%;height:auto;display:block}}
.f{{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;font-size:12px;color:#4a5a50;border-top:1px solid #eef0ea;padding-top:8px;margin-top:4px}}
.f a{{color:#14211a;font-weight:700;text-decoration:none}}.f a em{{font-style:normal;color:#2b7a1e}}</style></head>
<body>
<h1>{esc(model.name)}: UK price history</h1>
<p class="s">Lowest new UK price today: <b>{money(now)}{' per dozen' if model.type == 'ball' else ''}</b> · tracked low {money(min(prices))} · high {money(max(prices))}</p>
{chart_svg(model)}
<div class="f"><span>Cheapest new, in-stock price across UK retailers, checked every 6 hours.</span><a href="{esc(url)}" target="_blank" rel="noopener">Live prices: Golf<em>Price</em> AI</a></div>
<script>try{{var h=document.referrer?new URL(document.referrer).hostname.replace(/^www\\./,''):'';if(h&&window.top!==window&&!/(^|\\.)golfpriceai\\.com$/.test(h))navigator.sendBeacon('https://golfpriceai-alerts.golfpriceai.workers.dev/signal',JSON.stringify({{k:'emb',q:'price '+h}}))}}catch(e){{}}</script>
</body></html>"""


def embed_code(model):
    src = f"{SITE}/embed/price/{model.slug}/"
    return (f'<iframe src="{src}" title="{esc(model.name)} UK price history" width="100%" height="370" style="border:0;max-width:760px" loading="lazy"></iframe>\n'
            f'<p style="font-size:12px">Price history: <a href="{SITE}/prices/{model.slug}/" rel="nofollow">{esc(model.name)} UK prices</a> from GolfPrice AI.</p>')


_EXT = []


def _ext_line():
    # The desktop-only extension line, once a store listing is live (data/extension.json).
    if not _EXT:
        try:
            import extension_page
            _EXT.append(extension_page.model_line())
        except Exception:
            _EXT.append("")
    return _EXT[0]


def m_events(model):
    return model.m.get("events") or []


def price_story(model, rows, all_models):
    """'What our tracking shows': a few sentences that only this product's own record can write (13 Dec 2026,
    Google's scaled content policy: every indexed page must say something no other page says)."""
    daily = model.series_daily()
    f = model.facts()
    if not f or f["days"] < 14:
        return ""
    per, cur, low, avg, days = model.per(), f["current"], f["low"], f["avg"], f["days"]
    out = []
    if f["changes"] == 0:
        out.append(f"The lowest price hasn't moved once in {days} days of tracking, so waiting for a sale on this one is unlikely to pay off.")
    else:
        drops = [(d, a - b) for (_, a), (d, b) in zip(daily, daily[1:]) if b < a]
        rises = sum(1 for (_, a), (_, b) in zip(daily, daily[1:]) if b > a)
        times = {1: "once", 2: "twice"}.get(f["changes"], f"{f['changes']} times")
        parts = [x for x in (plural(len(drops), "drop") if drops else "", plural(rises, "rise") if rises else "") if x]
        line = f"Its lowest price has changed {times} in {days} days ({', '.join(parts)})."
        if drops:
            d, amt = max(drops, key=lambda x: x[1])
            # A cheaper shop or listing joining isn't a price cut, and the chart and answers on the page say so (30 Dec 2026).
            kind = {str(e["date"])[:10]: e["kind"] for e in m_events(model)}.get(str(d)[:10])
            if kind == "price_cut":
                line += f" The biggest single cut was {money(amt)} on {short_date(d)}."
            elif kind == "new_listing":
                line += f" The biggest fall was {money(amt)} on {short_date(d)}, when a cheaper listing appeared."
            else:
                line += f" The biggest fall was {money(amt)} on {short_date(d)}."
        out.append(line)
        pct = round((cur - avg) / avg * 100) if avg else 0
        low_day = max(d for d, p in daily if p == low)
        if cur <= low:
            out.append(f"Today's {money(cur)}{per} matches the lowest we've recorded" + (f", last seen before that on {short_date(low_day)}." if low_day < daily[-1][0] else "."))
        elif pct == 0:
            out.append(f"Today's {money(cur)}{per} is right on its {days}-day average, {money(cur - low)} above the low it hit on {short_date(low_day)}.")
        elif pct > 0:
            out.append(f"Today's {money(cur)}{per} is {pct}% above its {days}-day average of {money(avg)}, and {money(cur - low)} above the low it hit on {short_date(low_day)}. A price alert is the patient buyer's move.")
        else:
            out.append(f"Today's {money(cur)}{per} is {abs(pct)}% below its {days}-day average of {money(avg)}.")
    if len(rows) > 1:
        hi = max(r["price"] for r in rows)
        if hi - rows[0]["price"] >= 1:
            out.append(f"Shopping around matters: the dearest of the {len(rows)} retailers charges {money(hi)}, {money(hi - rows[0]['price'])} more than the cheapest.")
        else:
            out.append(("Both retailers charge" if len(rows) == 2 else f"All {len(rows)} retailers charge")
                       + " within £1 of each other today, so buy wherever suits you.")
    same = [x.get("minPrice") for x in all_models if x.get("type") == model.type and x.get("minPrice") and x.get("slug") != model.slug]
    if len(same) >= 5:
        cheaper_than = sum(1 for p in same if p > rows[0]["price"])
        out.append(f"It's cheaper today than {cheaper_than} of the {len(same) + 1} {esc(TYPES[model.type][1].lower())} we track.")
    return (f'<div class="pp-card pp-story"><h3>What our tracking shows</h3><p>{" ".join(out)}</p></div>')


def build_model_page(model, all_models, built, hubs_built, today, noindex):
    m, name = model.m, model.name
    rows = model.retailer_rows()
    if not rows:
        return None
    f = model.facts()
    low = rows[0]
    per = model.per()
    n_ret = len(rows)
    vlabel, vtitle, vtext = model.verdict()
    hub_url = f"/prices/{model.hub_slug}/" if model.hub_slug in hubs_built else None

    crumbs_html, crumbs_schema = breadcrumb([
        ("Home", "/"), ("Prices", "/prices/"), (model.hub_label, hub_url), (m["brand"], BRAND_LINK.get(m["slug"])),
        (name.replace(m["brand"] + " ", "", 1), None)])

    cheapest_at = [r["retailer"] for r in rows if abs(r["price"] - low["price"]) < 0.005]
    if len(cheapest_at) == n_ret and n_ret > 1:
        where = f"the same at all {n_ret} retailers we track"
    elif len(cheapest_at) > 1:
        where = f"at {join_words(cheapest_at)}"
    else:
        where = f"at {low['retailer']}"
    if len(cheapest_at) == n_ret and n_ret > 1:
        answer = (f"On {long_date(today)} the lowest new UK price for the {esc(name)} is "
                  f"<strong>{money(low['price'])}{per}</strong>, the same at all {n_ret} retailers we track.")
    else:
        answer = (f"On {long_date(today)} the lowest new UK price for the {esc(name)} is "
                  f"<strong>{money(low['price'])}{per}</strong> {where}, across "
                  f"{plural(model.m['listingCount'], 'listing')} at {plural(n_ret, 'retailer')}.")
    if model.type == "irons":
        makeup = listing_options(low["listing"], "irons").get("Set makeup")
        if makeup:
            answer += f" That price is for a {esc(makeup.replace(' (', ' set (', 1))}; prices depend on how many clubs are in the set."
    rrp = m.get("rrp")
    rrp_html = f'<span class="pp-rrp">Retailer\'s RRP {money(rrp)}</span>' if rrp and not model.is_ball else ""

    img = model.image()
    img_html = (f'<img src="{esc(img)}" alt="{esc(name)}" width="440" height="400" loading="eager" '
                f'referrerpolicy="no-referrer" onerror="this.parentNode.classList.add(\'pp-photo-none\');this.remove()">'
                if img else "")

    # Where to buy
    trs = []
    for i, r in enumerate(rows):
        price = ("from " if r["from"] else "") + money(r["price"]) + per
        note = f'<span class="pp-sub">{esc(r["note"])}</span>' if r["note"] else ""
        trs.append(f"""<tr>
  <th scope="row">{esc(r['retailer'])}</th>
  <td class="pp-price">{price}{note}</td>
  <td>{plural(r['options'], 'option')}</td>
  <td class="pp-stock">In stock</td>
  <td><a class="pp-shop{' pp-shop-main' if i == 0 else ''}" href="{esc(r['url'])}" target="_blank" rel="sponsored nofollow noopener">Shop<span class="sr-only"> at {esc(r['retailer'])}</span></a></td>
</tr>""")
    same_note = ""
    if len(cheapest_at) == n_ret and n_ret > 1:
        same_note = '<p class="pp-small">Same price at every retailer today, so pick the one you prefer.</p>'
    if model.is_ball:
        same_note += ('<p class="pp-small">Every price is converted to a price per dozen so sleeves, 12-packs and '
                      'multi-buys compare fairly. Where a retailer doesn\'t state the pack size we assume a dozen.</p>')

    # Options
    opt_html = ""
    groups = model.option_groups()
    if groups:
        blocks = []
        for k, vals in groups:
            chips = "".join(
                f'<span class="pp-chip">{esc(v["value"])} <em>{v["count"]} · from {money(v["from"])}</em></span>' for v in vals)
            blocks.append(f'<div class="pp-optgroup"><div class="pp-label">{esc(k)}</div><div class="pp-chips">{chips}</div></div>')
        opt_html = f"""<div class="pp-col">
  <h2>Options available</h2>
  <div class="pp-card pp-options">{''.join(blocks)}</div>
</div>"""

    # History
    hist_html = ""
    if f:
        hist_html = f"""<section class="pp-block">
  <h2>{esc(name)} price history</h2>
  <p class="pp-small">Cheapest new price available each day{per} · {plural(f['days'], 'day')} tracked · low {money(f['low'])} · high {money(f['high'])} · average {money(f['avg'])} · {plural(f['changes'], 'price change')}</p>
  <div class="pp-card pp-chart-wrap">{chart_svg(model)}{chart_svg(model, phone=True)}</div>
  {price_story(model, rows, all_models)}
  <details class="pp-embed"><summary>Embed this chart on your site</summary>
    <p class="pp-small">Free to use with the credit link.</p>
    <textarea readonly rows="4" onclick="this.select()" aria-label="Embed code for the {esc(name)} price chart">{esc(embed_code(model))}</textarea>
  </details>
</section>"""

    # New or used? (the used price guide)
    pre_html = used_section(model, low["price"], all_models) if model.type != "ball" else ""

    # Questions, answered from the data
    qs = []
    vq = variant_faq(model, all_models)
    if vq:
        qs.append(vq)
    rq = range_faq(model, all_models)
    if rq:
        qs.append(rq)
    others = [r for r in rows if r is not low][:2]
    also = (" Also at " + join_words(f"{r['retailer']} from {money(r['price'])}" for r in others) + ".") if others else ""
    if len(cheapest_at) == n_ret and n_ret > 1:
        a1 = f"It's {money(low['price'])}{per} at all {n_ret} retailers we track today: {join_words(cheapest_at)}."
    else:
        a1 = f"{low['retailer']}, from {money(low['price'])}{per} today.{also}"
    qs.append((f"Where's the cheapest place to buy the {name}?", a1))

    evs = model.events()
    cuts = [e for e in evs if e["kind"] == "price_cut"]
    rises = [e for e in evs if e["kind"] == "price_rise"]
    adds = [e for e in evs if e["kind"] == "new_listing"]
    if cuts:
        e = cuts[-1]
        a2 = f"Yes. On {long_date(e['date'])} the cheapest price fell from {money(e['from'])} to {money(e['to'])}{per}."
    elif adds and f and f["current"] < f["high"]:
        e = adds[-1]
        a2 = (f"Not as a price cut. The cheapest price fell from {money(e['from'])} to {money(e['to'])}{per} on "
              f"{long_date(e['date'])} because a cheaper listing appeared, not because a retailer lowered its price.")
    elif rises:
        e = rises[-1]
        a2 = f"No, it has gone up. On {long_date(e['date'])} the cheapest price rose from {money(e['from'])} to {money(e['to'])}{per}."
    elif f:
        a2 = f"No. The cheapest price has held at {money(f['current'])}{per} for all {f['days']} days we've tracked it."
    else:
        a2 = "We've only just started tracking it, so there's no history yet."
    if m.get("verifiedDrops"):
        a2 += (f" {plural(m['verifiedDrops'], 'individual listing')} {'shows' if m['verifiedDrops'] == 1 else 'show'} "
               f"a genuine drop against our own price history.")
    qs.append((f"Has the {name} price dropped?", a2))

    if f:
        a3 = f"{vtitle}. {vtext}"
        if "ranged from" not in vtext and f["high"] > f["low"]:
            a3 += f" Over {f['days']} days it has ranged from {money(f['low'])} to {money(f['high'])}{per}."
        qs.append((f"Is {money(low['price'])} a good price for the {name}?", a3))

    if model.type in CLUB_TYPES:
        lh = model.left_handed()
        if lh:
            qs.append((f"Is there a left-handed {name}?",
                       f"Yes: {plural(lh['count'], 'left-handed option')} from {money(lh['from'])}, at {join_words(lh['retailers'])}."))
        else:
            qs.append((f"Is there a left-handed {name}?",
                       "Not at the retailers we track right now. We'll show it here as soon as one lists it."))
    if model.is_ball:
        qs.append((f"How much is the {name} per dozen?",
                   f"From {money(low['price'])} per dozen at {low['retailer']}. We convert sleeves, 12-packs and "
                   f"multi-buys to a per-dozen price so every pack compares fairly."))
    sets = dict(groups).get("Set makeup")
    if sets:
        qs.append((f"Which {name} set makeups can I buy?",
                   "; ".join(f"{v['value']} from {money(v['from'])}" for v in sets[:4]) + "."))
    colours = dict(groups).get("Colour")
    if colours and not model.is_ball:
        qs.append((f"Which colours can I get the {name} in?",
                   join_words(f"{v['value']} ({plural(v['retailers'], 'retailer')})" for v in colours) + "."))
    if (m.get("used") or {}).get("count"):
        u = m["used"]
        qs.append((f"How much is a used {name}?",
                   f"{plural(u['count'], 'used or ex-demo listing')} on sale today, from {money(u['min'])}"
                   f" (typically {money(u['median'])}), against {money(low['price'])}{per} new."))
    elif model.preowned:
        pm = min(p["salePrice"] for p in model.preowned)
        qs.append((f"Can I buy the {name} pre-owned?",
                   f"Yes: {plural(len(model.preowned), 'pre-owned or ex-demo listing')} from {money(pm)}."))
    cmp_html, cmp_q = compare_block(model, all_models, today)
    if cmp_q:
        qs.append(cmp_q)
    crowd = None
    try:
        import crowd_data
        crowd = crowd_data.forecast(model.slug)
    except Exception:
        crowd = None
    if crowd:
        lead = max((("cheaper", "it will be cheaper"), ("holds", "it will hold"), ("pricier", "it will go up")), key=lambda k: crowd[k[0]])
        qs.append((f"Will the {name} get cheaper?",
                   f"{crowd['calls']} golfers have made a call on GolfPrice AI's Crowd Caddie in the last two weeks: "
                   f"{crowd['cheaper']}% think it will be cheaper in two weeks, {crowd['holds']}% that the price will hold "
                   f"and {crowd['pricier']}% that it will go up. The most popular call: {lead[1]}. Calls are checked "
                   f"against the real price 14 days later."))
    q_html = "".join(f'<div class="pp-card pp-q"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>' for q, a in qs)
    faq_schema = {"@context": "https://schema.org", "@type": "FAQPage",
                  "mainEntity": [{"@type": "Question", "name": q,
                                  "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qs]}

    # Related
    rel = related(m, all_models)
    rel_html = ""
    import compare_pages
    cmp = compare_pages.COMPARE_FOR.get(model.slug) or []
    if cmp:
        chips = "".join(f'<a class="pp-chip" href="{u}">vs {esc(x["name"])} · {money(x["minPrice"])}</a>' for x, u in cmp[:4])
        rel_html += f"""<section class="pp-block">
  <h2>Compare the {esc(name)} side by side</h2>
  <div class="pp-chips">{chips}</div>
</section>"""
    rel_html += keep_looking(model, hub_url, low["price"])
    if rel:
        cards = "".join(f"""<a class="pp-card pp-rel" href="{model_link(x, built)}">
  <span class="pp-tag">{tag}</span><span class="pp-rel-name">{esc(x['name'])}</span>
  <span class="pp-rel-price">from {money(x['minPrice'])}{' per dozen' if x['type'] == 'ball' else ''}</span>
  <span class="pp-sub">{plural(len(x['retailers']), 'retailer')}</span></a>""" for tag, x in rel)
        rel_html += f"""<section class="pp-block">
  <h2>Worth comparing</h2>
  <div class="pp-rel-grid">{cards}</div>
</section>"""

    _p = money(low['price']) + (" per dozen" if per else "")
    _is = "are" if name.lower().endswith(("balls", "irons", "wedges", "shoes", "gloves", "sets")) else "is"
    if m.get("_card_low"):
        share_text = f"The {name} {_is} {_p} today, the lowest price GolfPrice AI has tracked:"
    elif vlabel == "good":
        share_text = f"The {name} {_is} {_p} today, a good price according to GolfPrice AI:"
    else:
        share_text = f"Compare UK prices for the {name}, from {_p} today on GolfPrice AI:"
    # "Ask the group": golf kit gets decided in the group chat. The link
    # preview carries the live verdict card; Fourball Alerts emails everyone.
    _it = "they're" if _is == "are" else "it's"
    _verdict_short = {"good": f" and {_it} at the lowest price GolfPrice AI has tracked",
                      "wait": f", but GolfPrice AI says {_it} above the usual price",
                      "typical": ", about the usual price according to GolfPrice AI"}.get(vlabel, "")
    _page = f"{SITE}/prices/{model.slug}/"
    ask_url = "https://wa.me/?text=" + urllib.parse.quote(
        f"Thinking of getting the {name}. {_it.capitalize()} {_p} today{_verdict_short}. Buy now or wait? 👇\n"
        f"{_page}?utm_source=whatsapp&utm_medium=social&utm_campaign=ask-group\n\n"
        f"If we're all after one, set a four-ball alert and we all get the email when it drops: {_page}#fourball")
    import bag_draft
    draft_card = bag_draft.product_card(m, DRAFTABLE, today, plural=(_is == "are"))
    body = f"""<div class="pp-wrap">
{crumbs_html}
<section class="pp-top">
  <div class="pp-photo" style="--pp-icon:url('/assets/icons/{TYPE_ICON.get(model.type, 'accessories')}.svg')">{img_html}</div>
  <div class="pp-summary">
    <h1>{esc(name)} price UK</h1>
    <p class="pp-answer">{answer}</p>
    <div class="pp-from"><span class="pp-sub">from</span><span class="pp-big">{money(low['price'])}</span>{'<span class="pp-sub">per dozen</span>' if per else ''}{rrp_html}</div>
    <div class="pp-verdict pp-v-{vlabel}">
      <span class="pp-v-icon"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{VERDICT_ICON[vlabel]}</svg></span>
      <div><strong>{esc(vtitle)}</strong><span>{esc(vtext)}</span></div>
    </div>
    <div class="pp-ctas">
      <a class="pp-btn" href="{esc(low['url'])}" target="_blank" rel="sponsored nofollow noopener">Shop from {money(low['price'])}{per}</a>
      <a class="pp-btn pp-btn-alt" href="#price-alert">{ICON_BELL}Email me when it drops</a>
      <button type="button" class="pp-btn pp-btn-alt gp-share" data-text="{esc(share_text)}">{ICON_SHARE}Share this deal</button>
    </div>
    <p class="pp-disclose">We may earn a commission if you buy through these links. It never changes the prices or the verdict.</p>
    <p class="pp-check pp-wrong"><button type="button" style="background:none;border:0;padding:0;font:inherit;color:inherit;text-decoration:underline;cursor:pointer" onclick="try{{navigator.sendBeacon('https://golfpriceai-alerts.golfpriceai.workers.dev/wp/report',JSON.stringify({{s:location.pathname.split('/')[2]}}))}}catch(e){{}}this.textContent='Thanks: we\u2019ll check that price today.';this.disabled=true">Price look wrong? Tell us</button></p>
    <div class="fb-row" hidden><button type="button" class="fb-save" aria-pressed="false">{ICON_HEART}<span>Add to four-ball shortlist</span></button><span class="fb-row-note"></span></div>
    <p class="pp-check fb-nudge" hidden>Buying with mates? <a href="#fourball">Make it a four-ball alert →</a></p>
    <p class="pp-check pp-ask"><a href="{esc(ask_url)}" target="_blank" rel="noopener">{ICON_GROUP_SM}Ask the group chat: buy now or wait?</a></p>
    {_ext_line()}
    <p class="pp-check">Seen it somewhere else? <a href="/price-check.html?m={esc(model.slug)}">Check if that price is any good →</a></p>
    {bought_box(model)}
  </div>
</section>
{draft_card}
<div class="pp-two">
  <div class="pp-col pp-col-main">
    <h2>Where to buy the {esc(name)}</h2>
    <div class="pp-card pp-table-wrap"><table class="pp-table">
      <thead><tr><th scope="col">Retailer</th><th scope="col">Price{' per dozen' if per else ''}</th><th scope="col">Options</th><th scope="col">Stock</th><th scope="col"><span class="sr-only">Link</span></th></tr></thead>
      <tbody>{''.join(trs)}</tbody>
    </table></div>
    {same_note}
  </div>
  {opt_html}
</div>
{partner_picks.block(model.type, model.slug)}{hist_html}
{crowd_caddie(model)}
{alert_form(model)}
{pre_html}
{cmp_html}
<section class="pp-block">
  <h2>Questions about the {esc(name)}</h2>
  <div class="pp-q-grid">{q_html}</div>
</section>
{rel_html}
{method_note(today, onward=False)}
<p class="pp-small pp-data">The facts on this page as data: <a href="/prices/{model.slug}/data.json">data.json</a></p>
</div>
<script src="/js/gift-finder.js?v=20261111b" defer></script>
<script src="/js/fourball.js?v=20261024" defer></script>
<script src="/js/crowd-caddie.js?v={CADDIE_V}" defer></script>"""

    title = f"{name} Price UK: from {money(low['price'])}{per}"
    if model.is_ball:
        desc = (f"Every UK {name} price, converted to per dozen so pack sizes compare fairly. "
                f"From {money(low['price'])} per dozen today. Updated every 6 hours.")
    else:
        desc = (f"Lowest UK price today across {plural(n_ret, 'retailer')}, plus "
                f"{plural(f['days'] if f else 0, 'day')} of price history. See if now's a good time to buy the {name}.")
    canonical = f"{SITE}/prices/{model.slug}/"
    product = {
        "@context": "https://schema.org", "@type": "Product", "name": name,
        "brand": {"@type": "Brand", "name": m["brand"]}, "url": canonical,
        "offers": {"@type": "AggregateOffer", "priceCurrency": "GBP", "lowPrice": round(low["price"], 2),
                   "highPrice": round(max(r["price"] for r in rows), 2), "offerCount": m["listingCount"],
                   "availability": "https://schema.org/InStock"},
    }
    if img:
        product["image"] = img
    # Google's merchant report asks for this. It also asks for delivery and returns, which are the shops' terms, not ours: never add those.
    product["description"] = desc
    if model.is_ball:
        product["offers"]["description"] = "Prices per dozen balls"
    page = page_shell(title=title, description=desc, canonical=canonical, body=body, section=model.section,
                      og_image=(m.get("_card") or m.get("_image") or img or None),
                      extra_head=FOURBALL_CSS + CADDIE_CSS + (('<meta property="og:image:width" content="1200">\n'
                                  '<meta property="og:image:height" content="630">\n') if m.get("_card") else ""),
                      schema=[product, crumbs_schema, faq_schema], noindex=noindex)

    data = {
        "name": name, "brand": m["brand"], "type": model.noun, "url": canonical, "checked": today.isoformat(),
        "currency": "GBP", "unit": "per dozen" if model.is_ball else "each",
        "lowestNewPrice": low["price"], "lowestAt": cheapest_at,
        "retailers": [{"name": r["retailer"], "from": r["price"], "options": r["options"]} for r in rows],
        "history": {"daysTracked": f["days"], "low": f["low"], "high": f["high"], "average": f["avg"],
                    "priceChanges": f["changes"], "series": m.get("history")} if f else None,
        "verdict": {"label": vlabel, "summary": vtitle},
        "image": m.get("_image") or img or None,
        "source": "GolfPrice AI's own price tracking, checked every 6 hours",
    }
    if crowd:
        data["crowdForecast"] = {"window": "next 14 days", "calls": crowd["calls"], "cheaperPct": crowd["cheaper"],
                                 "holdsPct": crowd["holds"], "pricierPct": crowd["pricier"],
                                 "source": "GolfPrice AI Crowd Caddie: golfers' calls, checked against the real price 14 days later"}
    return page, json.dumps(data, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- hub page
def _budget_chips(hub_slug):
    import compare_pages
    chips = compare_pages.BUDGET_CHIPS.get(hub_slug) or []
    if not chips:
        return ""
    return ('<div class="pp-chips cp-budgets"><span class="cp-budgets-label">Best by budget:</span>'
            + "".join(f'<a class="pp-chip" href="{u}">{esc(t)}</a>' for t, u in chips) + "</div>")


# Questions on each category guide, answered from today's data: the shape AI
# search tools and Google lift answers from (a question as the heading, a
# short factual answer under it). Seasonal lines say "tend to", never promise.
HUB_SEASON = {
    "driver": "New drivers usually launch in January and February, so last season’s models tend to get cheaper through the autumn and winter, Black Friday especially.",
    "wood": "New fairway woods launch alongside the drivers in January and February, so last season’s tend to get cheaper through the autumn and winter.",
    "hybrid": "New hybrids launch alongside the drivers in the new year, so last season’s tend to get cheaper through the autumn and winter.",
    "irons": "New iron ranges tend to arrive in late summer and the new year, and the outgoing range usually drops as stock clears.",
    "wedge": "Wedge prices are fairly steady, but the previous generation often drops when a new one arrives.",
    "putter": "Putter prices are fairly steady; the bigger savings tend to come around Black Friday and the January sales.",
    "ball": "Golf ball prices are fairly steady. The savings tend to be in multi-buys, last year’s version of a ball and Black Friday.",
    "bag": "Bags tend to get cheaper in the autumn and winter, as retailers clear the year’s colours.",
    "gps-watch": "Golf tech tends to see its biggest cash discounts around Black Friday and the January sales, and when a newer model launches.",
    "rangefinder": "Golf tech tends to see its biggest cash discounts around Black Friday and the January sales, and when a newer model launches.",
    "launch-monitor": "Launch monitors tend to see their biggest discounts around Black Friday and the January sales, and when a newer model launches.",
    "electric-trolley": "Electric trolleys are often cheaper in the autumn and winter, before the spring rush.",
    "set": "Package sets are often cheapest in the autumn, around Black Friday and again in the January sales.",
    "junior-set": "Junior sets are often cheapest in the autumn, around Black Friday and again in the January sales.",
}


# Reach lead (AI-answer gaps "Is it cheaper to buy last year's driver?" and "Do golf clubs go down in price after a
# new model launches?", 11 Dec 2026): (newer model, the model it replaced). Only pairs where both are on the page are
# quoted, with today's prices from data/models.json, so the answer stays true as prices move.
SUCCESSORS = {
    "driver": [("taylormade-qi4d-driver", "taylormade-qi35-driver"),
               ("callaway-quantum-max-driver", "callaway-elyte-driver"),
               ("ping-g440-max-driver", "ping-g430-max-driver"),
               ("cobra-optm-max-k-driver", "cobra-ds-adapt-max-k-driver")],
    "irons": [("ping-g440-irons", "ping-g430-irons"),
              ("ping-g740-irons", "ping-g730-irons"),
              ("ping-i540-irons", "ping-i530-irons"),
              ("mizuno-jpx-925-hot-metal-irons", "mizuno-jpx-923-hot-metal-irons"),
              ("mizuno-jpx-925-forged-irons", "mizuno-jpx-923-forged-irons"),
              ("taylormade-qi-irons", "taylormade-stealth-irons")],
}
SUCCESSOR_Q = {"driver": "Is it cheaper to buy last year’s driver?",
               "irons": "Do golf clubs go down in price after a new model launches?"}


def successor_faq(ms, type_key, built):
    """(question, answer html) comparing each newer model with the one it replaced, or None."""
    by = {m["slug"]: m for m in ms}
    pairs = [(by[n], by[o]) for n, o in SUCCESSORS.get(type_key, []) if n in by and o in by]
    if len(pairs) < 3:
        return None
    link = lambda m: f"<a href=\"{model_link(m, built)}\">{esc(m['name'])}</a>"
    cheaper = [(n, o) for n, o in pairs if o["minPrice"] < n["minPrice"]]
    dearer = [(n, o) for n, o in pairs if o["minPrice"] > n["minPrice"]]
    if not cheaper:
        return None
    gaps = sorted(n["minPrice"] - o["minPrice"] for n, o in cheaper)
    lead = "Usually, yes" if len(cheaper) * 2 > len(pairs) else "Sometimes"
    if type_key == "irons":
        lead = "Usually they do" if len(cheaper) * 2 > len(pairs) else "Not always"
    span = money(gaps[0]) if len(gaps) == 1 else f"{money(gaps[0])} to {money(gaps[-1])}"
    n, o = max(cheaper, key=lambda p: p[0]["minPrice"] - p[1]["minPrice"])
    noun = "driver" if type_key == "driver" else "iron set"
    ans = (f"{lead}: in {'all ' + str(len(pairs)) if len(cheaper) == len(pairs) else f'{len(cheaper)} of the {len(pairs)}'} pairs we compare (a new {noun} against the one it replaced), "
           f"the older one is cheaper today, by {span}. The biggest gap is the {link(o)} at "
           f"{money(o['minPrice'])} against {money(n['minPrice'])} for the newer {link(n)}. ")
    if dearer:
        n2, o2 = dearer[0]
        ans += (f"It isn’t automatic, though: today you’d pay {money(o2['minPrice'])} for the older {link(o2)} but "
                f"{money(n2['minPrice'])} for the newer {link(n2)}, so check both pages and set a free price alert on the one you want.")
    else:
        ans += ("Older models sell out as stock runs down, so check how many UK retailers still list it, "
                "and set a free price alert if you can wait.")
    return (SUCCESSOR_Q[type_key], ans)


# Hub headlines (23 Dec 2026, the SEO plan): "Golf Ball Prices UK: from £1.50 per dozen" was a foam practice
# ball, "Drivers from £24.99" a junior driver, and a driving-range bulk pack showed as £23,811 per dozen. A golfer
# asking "how much are golf balls" or "cheap golf drivers" means a standard adult club or ball, so the title, the
# opening answer and the "start from" figure use those; junior, practice, novelty and bulk items stay on the page,
# listed after them. Junior is often only in the retailer's listing name, so the listing ids are checked too.
NOT_HEADLINE_RX = re.compile(r"junior|\bkids?\b|mkids|youth|\bjr\b|ages?-\d|practi[cs]e|\bfoam\b|airflow|lite-?flite|"
                             r"chocolate|snack|bakery|novelty|\blake\b|driving-range|range-balls?|pocket-golf|line-?up", re.I)
MAX_BALL_PER_DOZEN = 200.0  # above this a per-dozen figure is a bulk-pack or unit error, not a price


def is_headline(m):
    if m.get("type") == "ball" and (m.get("minPrice") or 0) > MAX_BALL_PER_DOZEN:
        return False
    text = " ".join([m.get("name") or ""] + [i.replace("_", "-") for i in (m.get("listingIds") or [])])
    if m.get("type") == "irons" and re.search(r"utility|driving-iron|single", text, re.I):
        return False  # one utility iron isn't the price of an iron set
    return not NOT_HEADLINE_RX.search(text.replace(" ", "-"))


def _price_on(days, day):
    v = None
    for d in days or []:
        if d["date"] <= day:
            v = d["price"]
    return v


_LISTING_DAYS = {}


def same_listings(m, start):
    """This model's listings that we already tracked on `start` and can still buy from: the price record of each. A model's
    lowest price also falls when a new shop joins, and nobody cut anything (24 Dec 2026: one new shop made 99 models look
    reduced), so 'cheaper than in September' only ever compares a listing with itself."""
    if not _LISTING_DAYS:
        past = json.loads((ROOT / "data" / "price-history.json").read_text(encoding="utf-8")).get("products", {})
        for p in catalogue.read(ROOT / "data" / "products.json").get("products", []):
            days = past.get(f"{p.get('source')}|{p.get('name')}")
            if days and not p.get("gone") and p.get("salePrice"):
                _LISTING_DAYS[p["id"]] = days
    return [x for x in (_LISTING_DAYS.get(i) for i in m.get("listingIds") or []) if x and _price_on(x, start)]


def hub_insights(lead, type_key, noun, per, built, today):
    """Original data for a category guide (the SEO plan, 23 Dec 2026): what a typical one costs by brand, and how
    prices moved month by month for every model we've tracked since 1 September. Google's latest updates favour
    original data and fresh answers, and it's the kind of figure people and AI apps quote. Standard adult models
    only (the same 'lead' list as the headline). Nothing here is estimated: medians of today's lowest prices, and
    the share of models cheaper than on 1 September at each month end, same shops and same listings."""
    import statistics
    today = str(today)  # the build passes a date, and it's compared with date strings below
    by_brand = {}
    for m in lead:
        if m.get("brand") and not m["brand"].startswith("Second Chance"):  # recycled balls: not a brand of ball
            by_brand.setdefault(m["brand"].lower(), []).append(m)
    brands = sorted(((b, xs) for b, xs in by_brand.items() if len(xs) >= 2), key=lambda kv: -len(kv[1]))[:8]
    if len(brands) < 3:
        return ""
    rows, meds = [], {b: statistics.median(m["minPrice"] for m in xs) for b, xs in brands}
    top = max(meds.values())
    for b, xs in sorted(brands, key=lambda kv: meds[kv[0]]):
        name = Counter(m["brand"] for m in xs).most_common(1)[0][0]  # the spelling most listings use
        cheap = min(xs, key=lambda m: m["minPrice"])
        rows.append(f'<li><b>{esc(name)}</b><strong>{money(meds[b])}</strong><i><u style="width:{max(4, round(100 * meds[b] / top))}%"></u></i>'
                    f'<small>{len(xs)} models, from <a href="{model_link(cheap, built)}">{esc(cheap["name"])}</a> at {money(cheap["minPrice"])}</small></li>')
    many = type_key == "ball"
    brand_html = (f'<h3>What {"golf balls cost" if many else "a typical " + esc(noun) + " costs"}, by brand{" (per dozen)" if many else ""}</h3>'
                  f'<ol class="pp-card pp-brandbars">{"".join(rows)}</ol>'
                  f'<p class="pp-small">The big figure is the middle (median) of that brand\'s lowest new prices today. Junior, practice and novelty items are left out.</p>'
                  '<style>.pp-brandbars{list-style:none;margin:0;padding:6px 16px}.pp-brandbars li{display:grid;grid-template-columns:1fr auto;gap:4px 12px;padding:12px 0;border-top:1px solid #e6ebe6}'
                  '.pp-brandbars li:first-child{border-top:0}.pp-brandbars strong{font-size:1.05em}.pp-brandbars i{grid-column:1/-1;height:10px;border-radius:5px;background:#edf2ed;overflow:hidden}'
                  '.pp-brandbars u{display:block;height:100%;border-radius:5px;background:#1f6b3a}.pp-brandbars small{grid-column:1/-1;font-size:.88em;color:#4a5a50;line-height:1.4}</style>')
    # month by month, against 1 September, for models we've tracked since then
    start = "2026-09-01"
    tracked = [x for x in (same_listings(m, start) for m in lead) if x]
    move_html = ""
    if len(tracked) >= 12:
        y, mth = 2026, 9
        points = []
        while True:
            end = (date(y + (mth == 12), (mth % 12) + 1, 1) - timedelta(days=1)).isoformat()
            if end > today:
                end = today
            base = [min(_price_on(d, start) for d in x) for x in tracked]
            now_ = [min(_price_on(d, end) for d in x) for x in tracked]
            cheaper = sum(1 for a, b in zip(base, now_) if a and b and b < a * 0.995)
            points.append((end, round(100 * cheaper / len(tracked))))
            if end == today:
                break
            y, mth = (y + 1, 1) if mth == 12 else (y, mth + 1)
        w, h, pad = 420, 210, 14
        bw = (w - pad * 2) / max(len(points), 1)
        bars = ""
        for i, (d, pct) in enumerate(points):
            bh = (h - 70) * pct / 100
            x = pad + i * bw + bw * 0.18
            lab = datetime.strptime(d, "%Y-%m-%d").strftime("%-d %b")
            bars += (f'<rect x="{x:.0f}" y="{h - 36 - bh:.0f}" width="{bw * 0.64:.0f}" height="{max(bh, 1):.0f}" rx="4" fill="#1f6b3a"/>'
                     f'<text x="{x + bw * 0.32:.0f}" y="{h - 42 - bh:.0f}" text-anchor="middle" font-size="17" font-weight="700" fill="#14211a">{pct}%</text>'
                     f'<text x="{x + bw * 0.32:.0f}" y="{h - 14}" text-anchor="middle" font-size="15" fill="#4a5a50">{lab}</text>')
        peak = max(points, key=lambda p: p[1])
        last = points[-1]
        summary = (f"Of the {len(tracked)} {esc(TYPES[type_key][1].lower().replace('gps', 'GPS'))} we've tracked since 1 September, "
                   f"{peak[1]}% were cheaper than on 1 September by {datetime.strptime(peak[0], '%Y-%m-%d').strftime('%-d %B')}"
                   + ("" if peak == last else f", and {last[1]}% still are today") + ".")
        move_html = (f'<h3>How {esc(noun)} prices moved</h3><p>{summary}</p>'
                     f'<figure class="pp-card" style="padding:12px;margin:0"><svg viewBox="0 0 {w} {h}" width="100%" role="img" '
                     f'aria-label="{esc(summary)}">{bars}<line x1="{pad}" y1="{h - 36}" x2="{w - pad}" y2="{h - 36}" stroke="#cfd6cf"/></svg>'
                     f'<figcaption class="pp-small">Share of models cheaper than on 1 September, at each month end. Same shops and same listings throughout, so a new shop joining never counts as a price drop. '
                     f'From GolfPrice AI\'s own price record, checked every 6 hours.</figcaption></figure>')
    return f'<section class="pp-block pp-insights"><h2>{esc(TYPES[type_key][1])}: the numbers</h2>{move_html}{brand_html}</section>'


def hub_faqs(ms, type_key, noun, per, built):
    """[(question, answer html)] from today's prices for one category."""
    import statistics
    plural_noun = TYPES[type_key][1].lower() if not TYPES[type_key][1].startswith("GPS") else TYPES[type_key][1]
    a_noun = ("an " if noun[0].lower() in "aeiou" else "a ") + noun
    many = type_key == "ball"          # golf balls are bought by the dozen: "do golf balls cost"
    if many:
        a_noun = "golf balls"
    ms = [m for m in ms if is_headline(m)] or ms  # the answers quote standard adult clubs and balls
    prices = [m["minPrice"] for m in ms]
    cheap = ms[0]
    out = []
    # 0. Reach lead (.github/REACH.md, AI-answer gap, 7 Dec 2026): the question as AI apps are asked it.
    if type_key == "driver":
        longest = max(ms, key=lambda m: (m.get("historyDays") or 0, len(m.get("retailers") or [])))
        if (longest.get("historyDays") or 0) >= 30 and longest.get("low"):
            out.append(("Where can I track the price history of a golf driver?",
                        f"Here: each of the {len(ms)} drivers on this page has its own GolfPrice AI page with a price-history chart, "
                        f"today’s price at every UK retailer we track, and the lowest and highest price we’ve recorded, checked every 6 hours. "
                        f"For example, we’ve tracked the <a href=\"{model_link(longest, built)}\">{esc(longest['name'])}</a> for "
                        f"{longest['historyDays']} days: it’s {money(longest['minPrice'])} today and its lowest tracked price is {money(float(longest['low']))}."))
    # Reach lead (AI-answer gap "Cheapest new golf putter UK", 9 Dec 2026): adult putters only, as junior
    # putters (Golphin, US Kids...) would otherwise be quoted as "the cheapest putter".
    if type_key == "putter":
        jr_rx = re.compile(r"junior|kids?\b|youth|ages-\d|\bjr\b", re.I)
        is_jr = lambda m: bool(jr_rx.search(m["name"])) or any(jr_rx.search(i) for i in m.get("listingIds") or [])
        adult = [m for m in ms if not is_jr(m)]
        kids = [m for m in ms if is_jr(m)]
        counts = {}
        for m in adult:
            if m.get("brand"):
                counts[m["brand"]] = counts.get(m["brand"], 0) + 1
        top4 = sorted(counts, key=lambda b: -counts[b])[:4]
        big_cheap = min((m for m in adult if m.get("brand") in top4), key=lambda m: m["minPrice"], default=None)
        if len(adult) >= 10 and len(top4) == 4 and big_cheap and big_cheap is not adult[0]:
            out.append(("What’s the cheapest new golf putter in the UK?",
                        f"The cheapest new adult putter we track today is the <a href=\"{model_link(adult[0], built)}\">{esc(adult[0]['name'])}</a> "
                        f"at {money(adult[0]['minPrice'])}" + (f" (junior putters start from {money(kids[0]['minPrice'])})" if kids else "") + ". "
                        f"From the brands we track most ({', '.join(top4[:-1])} and {top4[-1]}), the cheapest is the "
                        f"<a href=\"{model_link(big_cheap, built)}\">{esc(big_cheap['name'])}</a> at {money(big_cheap['minPrice'])}, "
                        f"and every putter’s page compares each UK retailer we track and shows its price history."))
    # Reach lead (AI-answer gap "Best website to check golf ball prices UK", 23 Dec 2026): what makes a
    # ball-price check fair (per dozen, with a history), then today's figures. No retailer named.
    if type_key == "ball":
        shops = {s for m in ms for s in (m.get("retailers") or [])}
        good = sum(1 for m in ms if (m.get("verdict") or {}).get("label") == "good")
        if len(ms) >= 20 and len(shops) >= 3:
            out.append(("What’s the best website to check golf ball prices in the UK?",
                        f"Use one that compares every pack per dozen and keeps a price history: GolfPrice AI tracks {len(ms)} golf balls "
                        f"at {len(shops)} UK retailers, checked every 6 hours, and turns sleeves, 12-packs and multi-buys into one per-dozen price. "
                        f"Today the typical dozen we track costs about {money(statistics.median(prices))}"
                        + (f", and {good} of the {len(ms)} {'is' if good == 1 else 'are'} at the lowest price we’ve recorded." if good else ".")))
    # Reach lead (AI-answer gap "Cheapest Titleist Pro V1 golf balls UK", 16 Dec 2026): the most-asked-for
    # ball, answered per dozen from today's prices. Retailers stay on the model's own page.
    if type_key == "ball":
        by = {m["slug"]: m for m in ms}
        v1, v1x = by.get("titleist-pro-v1-golf-balls"), by.get("titleist-pro-v1x-golf-balls")
        if v1 and v1x and len(v1.get("retailers") or []) >= 2 and v1.get("historyDays"):
            at_low = v1.get("low") and v1["minPrice"] <= float(v1["low"]) + 0.005
            out.append(("Where can I find the cheapest Titleist Pro V1 golf balls in the UK?",
                        f"Today the lowest UK price we’ve found for the <a href=\"{model_link(v1, built)}\">Titleist Pro V1</a> is "
                        f"{money(v1['minPrice'])} per dozen across the {len(v1['retailers'])} UK retailers we compare"
                        + (f", the lowest we’ve recorded in {v1['historyDays']} days of tracking" if at_low else "")
                        + f"; the <a href=\"{model_link(v1x, built)}\">Pro V1x</a> is {money(v1x['minPrice'])}. "
                        f"We turn sleeves, 12-packs and multi-buys into a per-dozen price so every pack compares fairly, "
                        f"and each ball’s page shows which retailer is cheapest and how its price has moved."))
    succ = successor_faq(ms, type_key, built)
    if succ:
        out.append(succ)
    # 1. What it costs
    by_brand = {}
    for m in ms:
        if m.get("brand"):
            by_brand.setdefault(m["brand"], []).append(m["minPrice"])
    big = sorted(by_brand, key=lambda b: -len(by_brand[b]))[:4]
    bp = sorted(p for b in big for p in by_brand[b])
    ans = (f"New {plural_noun} start from {money(cheap['minPrice'])}{per} today "
           f"(<a href=\"{model_link(cheap, built)}\">{esc(cheap['name'])}</a>). The typical {noun} we track costs about "
           f"{money(statistics.median(prices))}{per}")
    if len(bp) >= 8 and len(big) >= 3:
        lo, hi = bp[len(bp) // 4], bp[len(bp) * 3 // 4]
        ans += f", and most models from {', '.join(big[:-1])} and {big[-1]} cost between {money(lo)} and {money(hi)}{per}"
    cost = (f"How much {'do' if many else 'does'} {a_noun} cost in the UK?", ans + ". Prices are the lowest new, in-stock UK price, checked every 6 hours.")
    if type_key == "driver":
        # Reach pack 28 Dec 2026 (Monday page-one push): Google shows the drivers hub for "how much does a golf driver
        # cost" and "driver golf club price", so that question leads, in the searchers' words.
        out.insert(0, ("How much does a golf driver cost in the UK?", cost[1]))
    elif type_key == "ball":
        # Reach pack 1 Jan 2027: Google shows the balls hub for "golf ball prices", "how much are golf balls" and
        # "price of golf balls" (seo-opportunities.json), so the cost question leads here too.
        out.insert(0, ("How much do golf balls cost in the UK?", cost[1]))
    else:
        out.append(cost)
    # 2. Where it's cheapest
    shops = {}
    for m in ms:
        if m.get("minRetailer"):
            shops[m["minRetailer"]] = shops.get(m["minRetailer"], 0) + 1
    top = sorted(shops.items(), key=lambda kv: -kv[1])[:3]
    if len(top) >= 2:
        parts = [f"{retailer_name(r)} on {n}" for r, n in top]
        out.append((f"Where is the cheapest place to buy {a_noun} in the UK?",
                    f"It changes model by model. Of the {len(ms)} {plural_noun} we track, the cheapest today is at "
                    f"{', '.join(parts[:-1])} and {parts[-1]}. Each model’s page compares every UK retailer we track, so check the one you want."))
    # 3. Is now a good time
    good = sum(1 for m in ms if (m.get("verdict") or {}).get("label") == "good")
    wait = sum(1 for m in ms if (m.get("verdict") or {}).get("label") == "wait")
    out.append((f"Is now a good time to buy {a_noun}?",
                f"Right now {good} of the {len(ms)} {plural_noun} we track {'is' if good == 1 else 'are'} at the lowest price we’ve recorded"
                + (f", and {wait} {'is' if wait == 1 else 'are'} above {'its' if wait == 1 else 'their'} usual price" if wait else "")
                + f". {HUB_SEASON.get(type_key, '')} Set a free price alert on any model and we’ll email you when it drops."))
    # 4. Biggest genuine drop
    drops = [m for m in ms if (m.get("verdict") or {}).get("label") == "good" and m.get("high")
             and float(m["high"]) - m["minPrice"] >= max(5, float(m["high"]) * 0.05)]
    if drops:
        d = max(drops, key=lambda m: float(m["high"]) - m["minPrice"])
        out.append((f"Which {'golf balls have' if many else noun + ' has'} the biggest price drop right now?",
                    f"The <a href=\"{model_link(d, built)}\">{esc(d['name'])}</a>: {money(d['minPrice'])}{per} today, "
                    f"{money(float(d['high']) - d['minPrice'])} below the highest price we’ve tracked for it ({money(float(d['high']))}{per}), "
                    f"and the lowest we’ve recorded."))
    out += long_answers(ms, type_key, noun, built)
    out.append(("How do you check these prices?",
                "We record the lowest new, in-stock price for every model at the UK retailers we track, every 6 hours, and keep the history. "
                "A drop only counts against our own records, never a retailer’s “was” or RRP price."))
    return out


# "What can I get for...": the budgets golfers really have for each kind of tech
BUDGETS = {"launch-monitor": (300, 600), "rangefinder": (150, 250), "gps-watch": (150, 300), "electric-trolley": (400, 800)}


def long_answers(ms, type_key, noun, built):
    """The longer questions golfers ask, answered only from our own prices (27 Dec 2026: Google's January 2027 update is
    about longer questions and freshness). A question is left out when we haven't enough data to answer it."""
    import statistics
    label = TYPES[type_key][1]
    plural_noun = label if label.startswith("GPS") else label.lower()
    a_noun = ("an " if noun[0].lower() in "aeiou" else "a ") + noun
    out = []
    # Used or new? The same model both ways: the middle used price (3+ for sale) against today's lowest new price.
    if type_key in ("driver", "irons", "wood", "hybrid", "putter"):
        both = [(m, float(m["used"]["median"])) for m in ms if (m.get("used") or {}).get("count", 0) >= 3 and m["used"].get("median")]
        if len(both) >= 10:
            saving = statistics.median(1 - u / m["minPrice"] for m, u in both)
            dearer = [(m, u) for m, u in both if u >= m["minPrice"]]
            ex = max((x for x in both if x[1] < x[0]["minPrice"]), key=lambda x: x[0]["used"]["count"], default=None)
            if saving >= 0.03 and ex:
                them = "sets" if type_key == "irons" else "models"
                ans = (f"Often, but check the new price first. Across the {len(both)} {them} we track both new and used today, a typical used one costs "
                       f"about {round(saving * 100)}% less than the lowest new price. The <a href=\"{model_link(ex[0], built)}\">{esc(ex[0]['name'])}</a>, "
                       f"for example, is {money(ex[0]['minPrice'])} new, and a typical used one is {money(ex[1])}.")
                if dearer:
                    ans += (f" But for {len(dearer)} of the {len(both)}, a new one costs the same as a typical used one or less.")
                out.append((f"Is it worth buying {'a used iron set' if type_key == 'irons' else 'a used ' + noun} instead of a new one?", ans))
    # What can I get for...?
    if type_key in BUDGETS:
        lo, hi = BUDGETS[type_key]
        low = [m for m in ms if m["minPrice"] < lo]
        mid = [m for m in ms if lo <= m["minPrice"] < hi]
        shops = lambda m: len(m.get("retailers") or [])
        pick = lambda xs: max(xs, key=lambda m: (shops(m), -m["minPrice"]))  # the one most shops sell: the easiest to compare
        if len(low) >= 2 and len(mid) >= 2 and shops(pick(low)) >= 2 and shops(pick(mid)) >= 2:
            say = lambda m: f'<a href="{model_link(m, built)}">{esc(m["name"])}</a> ({money(m["minPrice"])})'
            out.append((f"What {noun} can I get for under \u00a3{lo}, or under \u00a3{hi}?",
                        f"Under \u00a3{lo} there are {len(low)} {plural_noun} to choose from today, such as the {say(pick(low))}. "
                        f"Between \u00a3{lo} and \u00a3{hi} there are {len(mid)} more, such as the {say(pick(mid))}. "
                        f"Both examples are the ones the most UK retailers stock in that range, so they're the easiest to compare."))
    return out


def ball_costs(ms):
    """"How much are golf balls?" answered above the list (26 Dec 2026): it sat under 187 rows, and it's what golfers type.
    ms: standard balls only, priced per dozen."""
    import statistics
    import compare_pages
    if len(ms) < 20:
        return ""
    urls = {u for _, u in compare_pages.BUDGET_CHIPS.get("golf-balls") or []}
    bands = [("Under £20", 0, 20, "/prices/best/golf-balls-under-20/"), ("£20 to £30", 20, 30, "/prices/best/golf-balls-under-30/"),
             ("£30 to £40", 30, 40, "/prices/best/golf-balls-under-40/"), ("Over £40", 40, 1e9, None)]
    cards = ""
    for name, lo, hi, url in bands:
        # the budget guides count "under £20" as up to and including £20
        n = sum(1 for m in ms if lo < m["minPrice"] <= hi)
        title = f'<a href="{url}">{name}</a>' if url in urls else name
        cards += f'<div class="pp-card" style="grid-column:auto"><b style="font-size:20px">{title}</b><span>{round(n / len(ms) * 100)}% of the balls we track</span></div>'
    return f"""<section class="pp-block">
  <h2>How much are golf balls?</h2>
  <p>A typical dozen costs about <b>{money(statistics.median(m["minPrice"] for m in ms))}</b> today, the middle of the {len(ms)} standard balls we track. Sleeves and multi-buys are turned into one per-dozen price, so every pack compares fairly.</p>
  <div class="cp-stats" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr));padding-top:12px">{cards}</div>
</section>"""


def build_hub_page(hub_slug, all_models, built, hubs_built, today, noindex):
    type_key = HUB_TYPES[hub_slug]
    _, label, noun, section = TYPES[type_key]
    ms = sorted([m for m in all_models if m["type"] == type_key and m["gate"]["passes"]], key=lambda m: m["minPrice"])
    if type_key == "ball":  # a per-dozen figure in the thousands is a unit error: keep it off the guide
        ms = [m for m in ms if (m.get("minPrice") or 0) <= MAX_BALL_PER_DOZEN * 5]
    if not ms:
        return None
    # standard adult clubs and balls first (and in the title and answer); junior, practice and novelty after
    ms = sorted(ms, key=lambda m: (not is_headline(m), m["minPrice"]))
    lead = [m for m in ms if is_headline(m)] or ms
    per = " per dozen" if type_key == "ball" else ""
    retailers = {s for m in ms for s in m["retailers"]}
    good = [m for m in ms if (m.get("verdict") or {}).get("label") == "good"]
    crumbs_html, crumbs_schema = breadcrumb([("Home", "/"), ("Prices", "/prices/"), (label, None)])
    answer = (f"On {long_date(today)} we track {plural(len(lead), noun)} at {plural(len(retailers), 'UK retailer')}, "
              f"from <strong>{money(lead[0]['minPrice'])}{per}</strong> ({esc(lead[0]['name'])}) to "
              f"{money(max(m['minPrice'] for m in lead))}{per}"
              + (f", plus {len(ms) - len(lead)} junior, practice, novelty, recycled or single-iron {'one' if len(ms) - len(lead) == 1 else 'ones'} listed after them" if len(ms) > len(lead) else "")
              + ".")
    if good:
        answer += f" {len(good)} of them {'is' if len(good) == 1 else 'are'} at the lowest price we've tracked."
    vlab = {"good": "Good time to buy", "wait": "Wait if you can", "typical": "Typical price", "tracking": "Tracking"}
    trs = "".join(f"""<tr data-price="{m['minPrice']}" data-name="{esc(m['name'].lower())}" data-ret="{len(m['retailers'])}">
  <th scope="row"><a href="{model_link(m, built)}">{esc(m['name'])}</a></th>
  {thumb_td(m.get('_image'), model_link(m, built))}
  <td class="pp-price">{money(m['minPrice'])}{per}</td>
  <td>{len(m['retailers'])}</td>
  <td><span class="pp-vtag pp-v-{(m.get('verdict') or {}).get('label', 'tracking')}">{vlab.get((m.get('verdict') or {}).get('label', 'tracking'))}</span></td>
</tr>""" for m in ms)
    others = [h for h in hubs_built if h != hub_slug]
    other_html = ""
    if BRAND_CHIPS.get(type_key):
        bchips = "".join(f'<a class="pp-chip" href="{u}">{esc(b)}</a>' for b, u in BRAND_CHIPS[type_key])
        other_html += f'<section class="pp-block"><h2>{esc(label)} by brand</h2><div class="pp-chips">{bchips}</div></section>'
    if others:
        links = "".join(f'<a class="pp-chip" href="/prices/{h}/">{TYPES[HUB_TYPES[h]][1]}</a>' for h in others)
        links += '<a class="pp-chip" href="/prices/golf-gloves/">Golf gloves</a><a class="pp-chip" href="/prices/golf-shoes/">Golf shoes</a>'
        other_html += f'<section class="pp-block"><h2>More price guides</h2><div class="pp-chips">{links}</div></section>'
    try:
        insights_html = hub_insights(lead, type_key, noun, per, built, today)
    except Exception as e:  # never let the extra section stop a guide being built
        print("hub insights skipped:", hub_slug, e)
        insights_html = ""
    faqs = hub_faqs(ms, type_key, noun, per, built)
    faq_html = ('<section class="pp-block pp-hub-faq"><h2>' + esc(noun if noun.startswith('GPS') else noun[0].upper() + noun[1:]) + ' questions</h2>'
                + '<div class="pp-q-grid">' + "".join(f'<div class="pp-card pp-q"><h3>{esc(q)}</h3><p>{a}</p></div>' for q, a in faqs) + '</div></section>')
    faq_schema = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in faqs]}
    body = f"""<div class="pp-wrap">
{crumbs_html}
<section class="pp-hub-top">
  <h1>{esc(noun[0].upper() + noun[1:])} prices UK</h1>
  <p class="pp-answer">{answer}</p>
  {_budget_chips(hub_slug)}
  <p class="pp-disclose">We may earn a commission if you buy through links on these pages. It never changes the order or the verdicts.</p>
</section>
{ball_costs(lead) if type_key == "ball" else ""}
<section class="pp-block">
  <div class="pp-sort" role="group" aria-label="Sort">
    <span>Sort:</span>
    <button type="button" data-sort="price" aria-pressed="true">Lowest price</button>
    <button type="button" data-sort="ret" aria-pressed="false">Most retailers</button>
    <button type="button" data-sort="name" aria-pressed="false">A to Z</button>
  </div>
  <div class="pp-card pp-table-wrap"><table class="pp-table pp-hub-table">
    <thead><tr><th scope="col">Model</th>{THUMB_HEAD}<th scope="col">From</th><th scope="col">Retailers</th><th scope="col">Verdict</th></tr></thead>
    <tbody id="pp-hub-rows">{trs}</tbody>
  </table></div>
  <p class="pp-small">Lowest new, in-stock price{per} for each model, checked every 6 hours. Verdicts compare today's price with the model's own tracked history.</p>
</section>
{insights_html}
{faq_html}
{other_html}
{method_note(today)}
</div>
<script>
(function () {{
  var body = document.getElementById('pp-hub-rows');
  var rows = Array.prototype.slice.call(body.children);
  document.querySelectorAll('.pp-sort button').forEach(function (b) {{
    b.addEventListener('click', function () {{
      var k = b.getAttribute('data-sort');
      rows.sort(function (x, y) {{
        if (k === 'price') return x.dataset.price - y.dataset.price;
        if (k === 'ret') return (y.dataset.ret - x.dataset.ret) || (x.dataset.price - y.dataset.price);
        return x.dataset.name < y.dataset.name ? -1 : 1;
      }});
      rows.forEach(function (r) {{ body.appendChild(r); }});
      document.querySelectorAll('.pp-sort button').forEach(function (o) {{ o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); }});
    }});
  }});
}})();
</script>"""
    canonical = f"{SITE}/prices/{hub_slug}/"
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{noun[0].upper() + noun[1:]} prices UK",
                 "numberOfItems": len(ms),
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": m["name"],
                                      **({"url": SITE + f"/prices/{m['slug']}/"} if m["slug"] in built else {})}
                                     for i, m in enumerate(ms)]}
    title_noun = " ".join(w if w.isupper() else w.capitalize() for w in noun.split())
    golf = "" if "golf" in noun.lower() else "Golf "
    title = f"{golf}{title_noun} Prices UK: Compare {len(ms)} from {money(lead[0]['minPrice'])}{per}"
    desc = (f"{plural(len(ms), noun)} tracked across UK retailers, lowest first, with each one's price history "
            f"and a verdict on whether now's a good time to buy.")
    return page_shell(title=title, description=desc, canonical=canonical, body=body, section=section,
                      schema=[item_list, crumbs_schema, faq_schema], noindex=noindex)


# Photos for the price-guide index cards (17 Oct 2026): the site's own
# photos, reused from the hub pages and Deal Tools. A section only switches
# to photo cards when every card in it has a photo, so it never looks
# half-finished; drop the named file into assets/photos/ and it appears.
INDEX_PHOTOS = {
    "/prices/drivers/": "driver-head.jpg", "/prices/fairway-woods/": "fairway-wood-head.jpg",
    "/prices/hybrids/": "hybrid-head.jpg", "/prices/irons/": "irons-head.jpg", "/prices/wedges/": "wedges-trio.jpg",
    "/prices/putters/": "putter-mallet.jpg", "/prices/golf-balls/": "golf-ball-branded.jpg",
    "/prices/golf-bags/": "golfbag-with-clubs.jpg", "/prices/gps-watches/": "gps-watch-real.jpg",
    "/prices/rangefinders/": "rangefinder-real.jpg", "/prices/electric-trolleys/": "pushcart-loaded.jpg",
    "/prices/launch-monitors/": "launch-monitor-display.jpg", "/prices/golf-package-sets/": "clubs-set-bag.jpg",
    "/prices/junior-golf-sets/": "junior-golf-set.jpg",
    "/prices/golf-shoes/": "shoes-white-pair.jpg", "/prices/golf-polo-shirts/": "polo-navy-walk.jpg",
    "/prices/golf-jackets/": "jacket-grey-darksleeve.jpg", "/prices/golf-mid-layers/": "midlayer-green-quarterzip.jpg",
    "/prices/golf-trousers/": "trousers-navy.jpg", "/prices/golf-shorts/": "shorts-cream-belt.jpg",
    "/prices/golf-gloves/": "glove-pair-ongrass.jpg",
    "/prices/drops/": "tools/price-drops-wide.jpg", "/price-check.html": "tools/good-price-wide.jpg",
    "/prices/winter-golf/": "winter-jacket.jpg", "/prices/data/": "tools/fairway-index-wide.jpg",
    "/prices/black-friday/": "black-friday.jpg", "/prices/christmas/": "christmas.jpg",
    "/prices/boxing-day-sales/": "boxing-day.jpg", "/prices/golf-gifts/": "golf-gifts.jpg",
}


def _index_photo(url):
    f = INDEX_PHOTOS.get(url)
    return f"/assets/photos/{f}" if f and (ROOT / "assets" / "photos" / f).exists() else None


INDEX_FALLBACK = {}  # url -> a product photo, filled by build() for hubs without their own photo yet


def _index_cards(items):
    """items: (url, title, subtitle html). Photo cards if every one has a
    photo (a hub may borrow a product photo until its own arrives)."""
    photos = [_index_photo(u) for u, _, _ in items]
    shots = [(ph, "") if ph else (INDEX_FALLBACK.get(u), " pp-rel-product") for (u, _, _), ph in zip(items, photos)]
    if items and all(ph for ph, _ in shots):
        return "".join(f'<a class="pp-card pp-rel pp-rel-photo" href="{u}"><span class="pp-rel-img{cls}"><img src="{esc(ph)}" alt="" loading="lazy" width="400" height="250"{' referrerpolicy="no-referrer"' if cls else ""}></span>'
                       f'<span class="pp-rel-body"><span class="pp-rel-name">{esc(t)}</span><span class="pp-sub">{d}</span></span></a>'
                       for (u, t, d), (ph, cls) in zip(items, shots))
    return "".join(f'<a class="pp-card pp-rel" href="{u}"><span class="pp-rel-name">{esc(t)}</span><span class="pp-sub">{d}</span></a>'
                   for u, t, d in items)


def build_index_page(all_models, hubs_built, today, noindex, seasonal_links=(), brand_counts=None, clothing_links=()):
    crumbs_html, crumbs_schema = breadcrumb([("Home", "/"), ("Prices", None)])
    seasonal_html = ""
    if clothing_links:
        cc = _index_cards([(u, t, esc(d)) for u, t, d in clothing_links])
        seasonal_html += f'<section class="pp-block"><h2>Golf clothing, shoes and gloves</h2><div class="pp-rel-grid">{cc}</div></section>'
    if seasonal_links:
        sc = _index_cards([(u, t, esc(d)) for u, t, d in seasonal_links])
        seasonal_html += f'<section class="pp-block"><h2>Seasonal guides</h2><div class="pp-rel-grid">{sc}</div></section>'
    if brand_counts:
        from brand_pages import brand_slug
        top = sorted(brand_counts.items(), key=lambda x: -x[1])[:16]
        chips = "".join(f'<a class="pp-chip" href="/prices/brands/{brand_slug(b)}/">{esc(b)} <em>{n}</em></a>' for b, n in top)
        seasonal_html += (f'<section class="pp-block"><h2>By brand</h2><div class="pp-chips">{chips}'
                          f'<a class="pp-chip" href="/prices/brands/">All {len(brand_counts)} brands →</a></div></section>')
    items = []
    for h in hubs_built:
        t = HUB_TYPES[h]
        ms = [m for m in all_models if m["type"] == t and m["gate"]["passes"]]
        if ms:
            items.append((f"/prices/{h}/", TYPES[t][1],
                          f"{plural(len(ms), 'model')} tracked · from {money(min(m['minPrice'] for m in ms))}{' per dozen' if t == 'ball' else ''}"))
    cards = [_index_cards(items)]
    body = f"""<div class="pp-wrap">
{crumbs_html}
<section class="pp-hub-top">
  <h1>UK golf price guides</h1>
  <p class="pp-answer">Every price guide is built from our own record of UK golf prices, checked every 6 hours since August 2026: the lowest price today, where to buy it, and whether now's a good time.</p>
  <p><a href="/prices/how-much-does-golf-cost/">How much does golf equipment cost in the UK?</a> Typical prices for every kind of kit, and a full bag.</p>
</section>
<section class="pp-block"><div class="pp-rel-grid">{''.join(cards)}</div></section>
{seasonal_html}
{method_note(today)}
</div>"""
    return page_shell(title="UK Golf Price Guides | GolfPrice AI",
                      description="Price guides for golf clubs, balls and accessories, built from our own UK price tracking: today's lowest price, price history and a verdict.",
                      canonical=f"{SITE}/prices/", body=body, section="", schema=[crumbs_schema], noindex=noindex)


# ---------------------------------------------------------------- writing
def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def load_config():
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {"mode": "off"}


# ---------------------------------------------------------------- old /products/ pages
OLD_PRODUCTS_DIR = ROOT / "products"
_TYPE_WORDS = [("putter", r"\bputter"), ("wedge", r"\bwedge"), ("hybrid", r"\b(hybrid|rescue)"), ("irons", r"\birons?\b"),
               ("wood", r"\b(fairway|wood)"), ("driver", r"\bdriver"), ("ball", r"\bballs?\b"), ("bag", r"\bbag\b"),
               ("gps-watch", r"\bwatch"), ("rangefinder", r"rangefinder"), ("electric-trolley", r"trolley")]
_GENERIC = {"golf", "balls", "ball", "bag", "fairway", "wood", "woods", "irons", "iron", "driver", "hybrid", "putter",
            "wedge", "wedges", "watch", "gps", "rangefinder", "laser", "electric", "trolley", "cart", "stand"}
_NOISE = {"graphite", "steel", "mens", "men", "s", "womens", "ladies", "2024", "2025", "2026", "satin", "chrome", "the", "golf"}


def forward_old_product_pages(models_list, products, live_slugs):
    """The 200 product pages from the first version of the site no longer
    update. Each becomes a tiny page that forwards to the matching price
    guide (or a shop search), so old links and bookmarks still work."""
    if not OLD_PRODUCTS_DIR.exists():
        return 0
    by_name = {}
    for p in products:
        by_name.setdefault(p["name"].strip().lower(), p)
    page_for = {}
    for m in models_list:
        if m["slug"] in live_slugs:
            for i in m.get("listingIds", []) + m.get("preownedIds", []):
                page_for[i] = m["slug"]
    changed = 0
    for f in sorted(OLD_PRODUCTS_DIR.glob("*.html")):
        text = f.read_text(encoding="utf-8")
        found = re.search(r'"name": "(.*?)"', text) or re.search(r"<title>(.*?) \| GolfPrice AI</title>", text)
        if not found:
            continue
        name = html.unescape(found.group(1))
        p = by_name.get(name.strip().lower())
        slug = page_for.get(p["id"]) if p else None
        if not slug:
            words = set(re.findall(r"[a-z0-9]+", name.lower()))
            kind = next((t for t, rx in _TYPE_WORDS if re.search(rx, name, re.I)), None)
            for m in models_list:
                if m["slug"] not in live_slugs or m["type"] != kind:
                    continue
                brand = set(re.findall(r"[a-z0-9]+", m["brand"].lower()))
                mw = set(re.findall(r"[a-z0-9]+", m["name"].lower())) - _GENERIC - brand
                if mw and mw <= words and not (words - mw - _GENERIC - _NOISE - brand):
                    slug = m["slug"]
                    break
        if slug:
            target, label = f"/prices/{slug}/", "its price guide"
        else:
            q = re.sub(r"[^a-z0-9]+", "+", name.lower()).strip("+")
            target, label = f"/shop.html?q={q}", "today's prices in the shop"
        page = f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="UTF-8">
<title>{esc(name)} | GolfPrice AI</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{esc(SITE + target)}">
<meta http-equiv="refresh" content="0; url={esc(target)}">
<script>location.replace({json.dumps(target)});</script>
</head>
<body>
<p>This page has moved. See <a href="{esc(target)}">{esc(name)}: {label}</a>.</p>
</body>
</html>
"""
        if _write(f, page):
            changed += 1
    return changed


# Filled in by build(): listing id -> its model page address, so other parts
# of the pipeline (the deals feed) can link to the price page.
PAGE_FOR_LISTING = {}
INDEXNOW_LIST = Path("/tmp/indexnow-urls.txt")
SITEMAP_PRICES = ROOT / "sitemap-prices.xml"
SITEMAP_PAGES = ROOT / "sitemap-pages.xml"
SITEMAP_INDEX = ROOT / "sitemap.xml"
STATIC_PAGES = ["", "shop/", "improve/", "improve/handicap-index-calculator/", "improve/course-handicap-calculator/",
                "improve/playing-handicap-calculator/", "improve/what-do-i-need-to-shoot/", "shop.html", "clubs.html", "apparel.html", "accessories.html", "deal-tools.html", "build-your-bag.html",
                "complete-the-look.html", "complete-the-kit.html", "find-your-fit.html", "fairway-index.html",
                "best-time-to-buy.html", "back-in-stock.html", "receipts.html", "about.html", "how-we-check-prices/",
                "faq.html", "price-check.html", "ai.html", "legal/privacy-policy.html", "legal/cookies.html", "legal/terms.html"]


def last_price_change(m):
    """The day this model's cheapest price last changed (or tracking began)."""
    hist = m.get("history") or []
    last = hist[0][0] if hist else None
    for (d0, p0), (d1, p1) in zip(hist, hist[1:]):
        if p1 != p0:
            last = d1
    return last


def _facts_only(data_json):
    """data.json without the 'checked' date: what changed in the prices."""
    try:
        d = json.loads(data_json)
        d.pop("checked", None)
        d.pop("changed", None)
        d.pop("image", None)  # a new photo isn't a price change
        d.pop("crowdForecast", None)  # golfers' calls move every day; not a price fact
        # Counters that tick every day ("tracked for 117 days", the running average, today's point on the
        # chart, "steady for 98 days") made every page look changed every day, so the sitemap told Google
        # all 2,400 pages were new each morning and it stopped trusting it (10 Dec 2026).
        h = d.get("history")
        if isinstance(h, dict):
            h.pop("daysTracked", None)
            h.pop("average", None)
            ser = h.pop("series", None) or []
            h["prices"] = [p for i, (_, p) in enumerate(ser) if i == 0 or p != ser[i - 1][1]]
        # How many sizes and colours a shop has left goes up and down with every sale. It isn't a price or a shop
        # changing, but it re-dated about 200 pages a day (30 Dec 2026).
        for r in d.get("retailers") or []:
            if isinstance(r, dict):
                r.pop("options", None)
        v = d.get("verdict")
        if isinstance(v, dict) and isinstance(v.get("summary"), str):
            v["summary"] = re.sub(r"\d+ days?", "N days", v["summary"])
        return json.dumps(d, sort_keys=True)
    except ValueError:
        return data_json


def _last_seen(slug):
    """What the page last knew about a model nobody sells now, from its own data.json."""
    try:
        d = json.loads((PRICES_DIR / slug / "data.json").read_text(encoding="utf-8"))
        ser = (d.get("history") or {}).get("series") or []
        return {"price": float(d.get("lowestNewPrice") or ser[-1][1]), "low": (d.get("history") or {}).get("low"),
                "day": d.get("soldOut") or (ser[-1][0] if ser else d.get("checked")), "brand": d.get("brand") or "",
                "type": d.get("type") or "", "image": d.get("image"), "raw": d}
    except (OSError, ValueError, TypeError, IndexError):
        return None


def instead(slug, last, all_models, built, limit=4):
    """What to show someone who came for a club that has gone: the nearest in-stock models of the same kind. The same
    brand first (a name close to the one they wanted, then the nearest price), then other brands at a similar price."""
    kind = next((k for k, v in TYPES.items() if v[2] == last["type"]), None)
    pool = [m for m in all_models if m["type"] == kind and m["slug"] != slug and m["slug"] in built and m["gate"]["passes"]]
    words, price = set(slug.split("-")), last["price"]
    near = lambda m: (-len(words & set(m["slug"].split("-"))), abs(m["minPrice"] - price))
    same = sorted((m for m in pool if m["brand"] == last["brand"]), key=near)[:2]
    others, brands = [], {last["brand"]}
    for m in sorted((m for m in pool if abs(m["minPrice"] - price) <= price * .3), key=lambda m: (-len(m["retailers"]), abs(m["minPrice"] - price))):
        if m["brand"] not in brands:
            others.append(m)
            brands.add(m["brand"])
    return same + others[:limit - len(same)]


def retired_page(slug, name, hub_slug, today, all_models=(), built=()):
    """A model none of the shops has any more (25 Dec 2026: with somewhere good to go next, because people still
    search for it). The date and price are fixed, so the page only changes when the clubs it suggests do."""
    hub = TYPES[HUB_TYPES[hub_slug]][1] if hub_slug in HUB_TYPES else "price guides"
    hub_url = f"/prices/{hub_slug}/" if hub_slug in HUB_TYPES else "/prices/"
    last = _last_seen(slug)
    alts = instead(slug, last, all_models, built) if last and last["price"] else []
    seen, pic, cards = "", "", ""
    if last and last["price"]:
        per = " a dozen" if last["type"] == "golf ball" else ""
        seen = f"<p>The last price we recorded was <b>{money(last['price'])}</b>{per}" + (
            f", and the lowest we ever tracked was {money(last['low'])}{per}" if last["low"] and last["low"] < last["price"] else "") + ".</p>"
    if alts:
        body = "".join(f'''<a class="pp-card pp-rel pp-rel-photo" href="/prices/{m["slug"]}/"><span class="pp-rel-img pp-rel-product"><img src="{esc(m.get("_image") or "")}" alt="" loading="lazy" width="400" height="250" referrerpolicy="no-referrer"></span>'''
                       f'''<span class="pp-rel-body"><span class="pp-rel-name">{esc(m["name"])}</span><span class="pp-sub">From <b>{money(m["minPrice"])}</b>{" per dozen" if m["type"] == "ball" else ""} at {plural(len(m["retailers"]), "UK retailer")}</span></span></a>'''
                       for m in alts if m.get("_image"))
        cards = f"""<section class="pp-block">
  <h2>In stock today instead</h2>
  <div class="pp-rel-grid">{body}</div>
</section>""" if body else ""
    body = f"""<div class="pp-wrap">
<section class="pp-hub-top">
  <h1>{esc(name)} price UK</h1>
  <p class="pp-answer">{f"As of {long_date(date.fromisoformat(last['day']))}, none" if last and last["day"] else "None"} of the UK retailers we track has the {esc(name)} in stock, so we've stopped showing prices for it.</p>
  {seen}
  <p><a class="pp-btn" href="{hub_url}">See {esc(hub.lower())} we track today</a></p>
</section>
{cards}
{method_note(today)}
</div>"""
    return page_shell(title=f"{name} Price UK | GolfPrice AI", description=f"The {name} is no longer stocked by the UK retailers we track.",
                      canonical=f"{SITE}/prices/{slug}/", body=body, section="", schema=[], noindex=True)


def renamed_page(name, new_slug):
    """A model page whose address changed: a redirect (canonical, meta refresh and a script), like the old-page stubs."""
    target = f"/prices/{new_slug}/"
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="UTF-8">
<title>{esc(name)} | GolfPrice AI</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{esc(SITE + target)}">
<meta http-equiv="refresh" content="0; url={esc(target)}">
<script>location.replace({json.dumps(target)});</script>
</head>
<body>
<p>This page has moved. See <a href="{esc(target)}">{esc(name)}: its price guide</a>.</p>
</body>
</html>
"""


def moved_page(slug, name, new_slug, today):
    """A page whose listings turned out to be a set of several wedges, now on
    its own "... Wedge Set" page (30 Nov 2026): send people there instead of
    saying it has gone."""
    body = f"""<div class="pp-wrap">
<section class="pp-hub-top">
  <h1>{esc(name)} price UK</h1>
  <p class="pp-answer">The listings we had on this page are sets of several wedges, so they now have their own page, compared like for like.</p>
  <p><a class="pp-btn" href="/prices/{new_slug}/">See the {esc(name)} set prices</a></p>
</section>
{method_note(today)}
</div>"""
    return page_shell(title=f"{name} Price UK | GolfPrice AI", description=f"The {name} listings are wedge sets, now compared on their own page.",
                      canonical=f"{SITE}/prices/{new_slug}/", body=body, section="", schema=[], noindex=True)


_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?"
          r"|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")


def page_fingerprint(raw):
    """What a reader would call this page's own content: its title, words and prices. Left out, because they
    move without the page being new: the shared menu and footer (one new menu link re-dated 479 pages on
    24 Dec 2026), "checked on" dates, day counters, chart coordinates, and running averages that drift by
    pennies each day. Google stops trusting a sitemap that calls everything new."""
    import hashlib
    title = re.search(r"<title\b.*?</title>", raw, re.S | re.I)
    main = re.search(r"<main\b.*</main>", raw, re.S | re.I)
    if main:
        body = (title.group(0) if title else "") + main.group(0)
    else:
        body = re.sub(r"<(header|footer|nav)\b.*?</\1>", " ", raw, flags=re.S | re.I)
    body = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", body, flags=re.S | re.I)
    # blocks that link to other products (their prices moving doesn't make this page new)
    body = re.sub(r'<section class="(?:pp-block um-two|wyh)[^"]*".*?</section>', " ", body, flags=re.S)
    body = re.sub(r"<tr>\s*<th[^>]*>Average over.*?</tr>", " ", body, flags=re.S)
    body = re.sub(r"(averaged) £[\d,.]*\d( and the [^£<]{1,120}) £[\d,.]*\d", r"\1\2", body)
    body = re.sub(rf"\b(?:\d{{1,2}} )?{_MONTH} \d{{4}}\b", " ", body)
    prices = sorted(set(re.findall(r"£[\d,]+(?:\.\d\d)?", body)))
    words = re.sub(r"\s+", " ", re.sub(r"\d", "", body))
    return hashlib.sha1((words + "|" + "|".join(prices)).encode()).hexdigest()[:16]


def write_sitemaps(entries, today):
    """sitemap.xml becomes an index of two sitemaps: the site's own pages and
    the price pages. Each price page's date is the day its prices last
    changed, which is the only date search engines trust."""
    def urlset(rows):
        lines = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for loc, lastmod in rows:
            lm = f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
            lines.append(f"  <url><loc>{SITE}/{loc}</loc>{lm}</url>")
        lines.append("</urlset>")
        return "\n".join(lines) + "\n"

    # One line per page: if a page is listed twice (e.g. a brand page that
    # also comes from another builder), keep its newest date.
    best = {}
    for loc, lastmod in entries:
        # A page that tells search engines "noindex" has no place in the sitemap, whichever builder listed it (24 Dec 2026)
        page = ROOT / loc / "index.html" if loc.endswith("/") or not loc else ROOT / loc
        try:
            if re.search(r'name="(?:robots|googlebot)"[^>]*noindex', page.read_text(encoding="utf-8", errors="ignore")[:12000]):
                continue
        except OSError:
            pass
        if loc not in best or (lastmod or "") > (best[loc] or ""):
            best[loc] = lastmod
    # Pages with no price date (tools, games, guides, the static pages): their
    # lastmod is the day their file last changed, tracked by a content hash in
    # data/page-dates.json, so Google and Bing see when a page is really new.
    dates_file = ROOT / "data" / "page-dates.json"
    try:
        known = json.loads(dates_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    # Dates put right on 24 Dec 2026, when one new menu link had re-dated hundreds of pages. Only read the
    # first time a page gets its version 3 fingerprint.
    try:
        seed = json.loads((ROOT / "data" / "page-dates-seed.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seed = {}

    def page_date(loc):
        f = ROOT / loc / "index.html" if loc.endswith("/") or not loc else ROOT / loc
        try:
            raw = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None
        h = page_fingerprint(raw)
        old = known.get(loc)
        if old and old.get("v") != 3:  # first run with the new fingerprint: keep the page's date
            known[loc] = {"h": h, "d": seed.get(loc) or old.get("d") or today.isoformat(), "v": 3}
        elif not old or old.get("h") != h:
            known[loc] = {"h": h, "d": today.isoformat(), "v": 3}
        return known[loc]["d"]
    for loc in list(best):
        # Builders that simply stamp today (used, compare, best, seasonal pages) get the day the page's
        # words or prices last changed instead; model pages keep their price-change date.
        is_model = loc.startswith("prices/") and (ROOT / loc / "data.json").exists()
        if not best[loc] or (best[loc] == today.isoformat() and not is_model):
            best[loc] = page_date(loc) or best[loc]
    statics = [(p, page_date(p)) for p in STATIC_PAGES]
    # Pages the agents built (Society Day Finder, seasonal guides), approved through the Fix pack.
    try:
        _extra = json.loads((ROOT / "data" / "agent-pages.json").read_text()).get("pages", [])
        statics += [(p, page_date(p)) for p in _extra if (ROOT / p / "index.html").exists() and p not in STATIC_PAGES]
    except Exception:
        pass
    _write(dates_file, json.dumps(known, sort_keys=True, indent=0))
    entries = list(best.items())
    _write(SITEMAP_PAGES, urlset(statics))
    _write(SITEMAP_PRICES, urlset(sorted(entries)))
    newest = max((lm for _, lm in entries if lm), default=today.isoformat())
    index = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
             f"  <sitemap><loc>{SITE}/sitemap-pages.xml</loc><lastmod>{max((d for _, d in statics if d), default=today.isoformat())}</lastmod></sitemap>",
             f"  <sitemap><loc>{SITE}/sitemap-prices.xml</loc><lastmod>{newest}</lastmod></sitemap>",
             "</sitemapindex>"]
    _write(SITEMAP_INDEX, "\n".join(index) + "\n")


def _in_search(slug):
    """Is this page, as it stands now, one search engines are invited to list?"""
    f = PRICES_DIR / slug / "index.html"
    return f.exists() and not re.search(r'name="robots"[^>]*noindex', f.read_text(encoding="utf-8", errors="ignore")[:12000])


def build(models_list, products, today_str):
    """Called from update_deals.py after the models are built."""
    ALL_MODELS[:] = models_list
    cfg = load_config()
    mode = cfg.get("mode", "off")
    PRICES_DIR.mkdir(exist_ok=True)
    if mode == "off":
        return []
    today = date.fromisoformat(today_str)
    by_id = {p["id"]: p for p in products}
    partner_picks.load(products, today)
    partner_picks.bake_hub()
    by_slug = {m["slug"]: m for m in models_list if m["type"] in TYPES}
    passing = [m for m in models_list if m["gate"]["passes"] and m["type"] in TYPES]
    # One product photo per model for the price tables (JPG/PNG first).
    for m in models_list:
        # Men's listings first, then JPG/PNG before WebP.
        pics = sorted(((bool(WOMEN_PHOTO_RX.search(by_id[i].get("name", ""))), by_id[i]["image"].lower().split("?")[0].endswith(".webp"), n, by_id[i]["image"])
                       for n, i in enumerate(m.get("listingIds") or []) if i in by_id and by_id[i].get("image")))
        m["_image"] = pics[0][3] if pics else next(
            (by_id[i]["image"] for i in m.get("preownedIds") or [] if i in by_id and by_id[i].get("image")), None)
    from seasonal_pages import SEASONAL_SLUGS
    existing = {d.name for d in PRICES_DIR.iterdir()
                if d.is_dir() and d.name not in HUB_TYPES and d.name not in SEASONAL_SLUGS and d.name not in ("brands", "drops", "data", "watch", "best", "compare", "used")}
    if mode == "pilot":
        wanted = cfg.get("pilot", [])
        chosen = [m for m in passing if m["slug"] in wanted]
        missing = sorted(set(wanted) - {m["slug"] for m in chosen})
        if missing:
            print(f"Price pages: pilot model(s) not passing the gate this run, skipped: {', '.join(missing)}")
        hubs = [h for h in cfg.get("hubs", []) if h in HUB_TYPES]
    else:
        chosen = list(passing)
        # Once published, a page stays while its model is still on sale
        # somewhere, so it doesn't flick in and out of Google.
        chosen_slugs = {m["slug"] for m in chosen}
        for slug in existing - chosen_slugs:
            m = by_slug.get(slug)
            if m and m.get("listingIds"):
                chosen.append(m)
        hubs = sorted({TYPES[m["type"]][0] for m in passing})
    noindex = mode != "live"
    built = {m["slug"] for m in chosen}
    changed, price_changed, sitemap = [], [], []
    import brand_pages
    b_pages, t_pages = brand_pages.plan(passing) if mode == "live" else ({}, {})
    BRAND_LINK.clear()
    BRAND_CHIPS.clear()
    for m in passing:
        link = brand_pages.crumb_link(m, t_pages, b_pages)
        if link:
            BRAND_LINK[m["slug"]] = link
    for (b, t), slug in sorted(t_pages.items(), key=lambda x: x[0][0].lower()):
        BRAND_CHIPS.setdefault(t, []).append((b, f"/prices/brands/{slug}/"))
    PAGE_FOR_LISTING.clear()
    import share_cards
    changed_cards = share_cards.build(chosen, built, SITE)
    # Budget guides and comparisons: planned first so model and hub pages can link to them.
    import compare_pages
    cplan = None
    if mode == "live":
        try:
            cplan = compare_pages.plan(passing, built, today)
        except Exception as e:  # never stop the main build
            print(f"Budget/comparison planning skipped: {e}")
            compare_pages.COMPARE_FOR.clear()
            compare_pages.BUDGET_CHIPS.clear()
    import bag_draft
    DRAFTABLE.clear()
    DRAFTABLE.update(m["slug"] for m in passing if bag_draft.draftable(m, built))
    try:
        import crowd_data
        crowd_data.load()
    except Exception as e:  # never stop the main build
        print(f"Crowd data skipped: {e}")
    # A model only one shop sells compares nothing, so it isn't offered to search engines (noindex, follow)
    # until a second shop stocks it; the page stays up for golfers and in the site's links. Pages that already
    # earn search visits are kept (data/seo-keep.json). After Google's late-November drop, 10 Dec 2026.
    try:
        seo_keep = set(json.loads((ROOT / "data" / "seo-keep.json").read_text(encoding="utf-8")).get("keep", []))
    except (OSError, ValueError):
        seo_keep = set()
    # Right dates for pages that a change in stock count alone had re-dated (30 Dec 2026).
    try:
        date_seed = json.loads((ROOT / "data" / "changed-seed.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        date_seed = {}
    thin_pages = 0
    for m in chosen:
        _mod = Model(m, by_id, today)
        # 13 Dec 2026 (Google's scaled content policy): also kept out are pages whose record says nothing yet:
        # under 30 days tracked, or a price that has never moved at only two shops. They join once it has a story.
        n_shops = len({retailer_name(p.get("source", "")) for p in _mod.listings})
        _f = _mod.facts()
        story = bool(_f) and _f["days"] >= 30 and (_f["changes"] > 0 or n_shops >= 3)
        thin = (n_shops < 2 or not story) and m["slug"] not in seo_keep
        if n_shops >= 3:  # a resting page comes back to Google once three shops stock it
            resting().discard(m["slug"])
        # Steady while Google is mid-update (24 Dec 2026): a page Google can already see, still on sale at one shop,
        # isn't withdrawn before the date in data/price-pages.json. After it, the rule above applies again.
        if thin and n_shops == 1 and today.isoformat() < cfg.get("hold_until", "") and _in_search(m["slug"]):
            thin = False
        thin_pages += thin
        out = build_model_page(_mod, passing, built, set(hubs), today, noindex or thin)
        if not out:
            continue
        page, data = out
        url = f"/prices/{m['slug']}/"
        data_path = PRICES_DIR / m["slug"] / "data.json"
        old_raw = data_path.read_text(encoding="utf-8") if data_path.exists() else None
        old_facts = _facts_only(old_raw) if old_raw else None
        if _write(PRICES_DIR / m["slug"] / "index.html", page):
            changed.append(url)
        try:
            ep = embed_page(Model(m, by_id, today))
            if ep:
                _write(ROOT / "embed" / "price" / m["slug"] / "index.html", ep)
        except Exception as e:  # an embed never stops the build
            print(f"Chart embed for {m['slug']} skipped: {e}")
        # "changed": the day the page's facts last changed (a price, or a
        # retailer joining or leaving). It feeds the sitemap's lastmod, so
        # Google re-reads a page when a new retailer adds itself, not only
        # when the lowest price moves.
        facts_moved = old_facts != _facts_only(data)
        try:
            d_new = json.loads(data)
            prev = json.loads(old_raw).get("changed") if old_raw else None
            if not facts_moved and date_seed.get(m["slug"], {}).get("was") == prev:
                prev = date_seed[m["slug"]]["is"]
            d_new["changed"] = today.isoformat() if facts_moved or not prev else prev
            data = json.dumps(d_new, ensure_ascii=False, indent=1)
        except (ValueError, AttributeError):
            d_new = {}
        _write(data_path, data)
        if facts_moved and not thin:  # IndexNow: real changes on pages we offer to search engines
            price_changed.append(url)
        lm = max(filter(None, [last_price_change(m), d_new.get("changed")]), default=None)
        if not thin:  # a noindex page has no place in the sitemap
            sitemap.append((f"prices/{m['slug']}/", lm))
        for lid in m.get("listingIds", []):
            PAGE_FOR_LISTING[lid] = SITE + url
    if mode == "live":
        # A model that has vanished from every retailer: say so plainly
        # rather than leave old prices up.
        from models import load_merges, load_range_pages
        merges = {**load_range_pages(), **load_merges()}
        for slug in existing - built:
            old = PRICES_DIR / slug / "index.html"
            if not old.exists():
                continue
            raw_old = old.read_text(encoding="utf-8")
            if merges.get(slug) in built:  # the same product under another shop's name: one page for both (27 Dec 2026)
                nm = re.search(r"<title>(.*?) \| GolfPrice AI</title>", raw_old) if "This page has moved" in raw_old else re.search(r"<h1>(.*?) price UK</h1>", raw_old)
                moved = renamed_page(html.unescape(nm.group(1)) if nm else slug.replace("-", " ").title(), merges[slug])
                if moved != raw_old:
                    _write(old, moved)
                    changed.append(f"/prices/{slug}/")
                continue
            if re.search(r"(?i)none of the UK retailers we track has", raw_old):
                # already a "sold out" page: keep the clubs it suggests, and their prices, up to date
                nm = re.search(r"<h1>(.*?) price UK</h1>", raw_old)
                last = _last_seen(slug)
                hub = next((v[0] for v in TYPES.values() if last and v[2] == last["type"]), "")
                fresh = retired_page(slug, html.unescape(nm.group(1)) if nm else slug.replace("-", " ").title(), hub, today, passing, built)
                undated = lambda t: re.sub(r"Checked \d+ \w+ \d{4}", "", t)
                if undated(fresh) != undated(raw_old):
                    _write(old, fresh)
                continue
            if True:
                name = re.search(r"<h1>(.*?) price UK</h1>", old.read_text(encoding="utf-8"))
                try:
                    noun = json.loads((PRICES_DIR / slug / "data.json").read_text(encoding="utf-8")).get("type")
                except (OSError, ValueError):
                    noun = None
                hub = next((v[0] for v in TYPES.values() if v[2] == noun), "")
                if f"{slug}-set" in built:
                    _write(old, moved_page(slug, html.unescape(name.group(1)) if name else slug.replace("-", " ").title(), f"{slug}-set", today))
                    changed.append(f"/prices/{slug}/")
                    continue
                # the same model under a new address (its type was corrected, e.g. a GPS watch filed as a
                # rangefinder): send people and Google to the new page rather than saying it has gone
                base = re.sub(r"-(rangefinder|gps-watch|watch|launch-monitor|electric-trolley)$", "", slug)
                twin = next((b for b in sorted(built) if b != slug and base != slug and
                             re.fullmatch(re.escape(base) + r"-(rangefinder|gps-watch|launch-monitor|electric-trolley)", b)), None)
                if not twin:  # renamed as junior: "golfway-champion-driver" -> "golfway-champion-junior-driver"
                    parts = slug.split("-")
                    jr = {"-".join(parts[:i] + ["junior"] + parts[i:]) for i in range(1, len(parts) + 1)}
                    twin = next((b for b in sorted(built) if b in jr), None)
                if twin:
                    _write(old, renamed_page(html.unescape(name.group(1)) if name else slug.replace("-", " ").title(), twin))
                    changed.append(f"/prices/{slug}/")
                    continue
                last = _last_seen(slug)
                if last:  # fixed once, so the page doesn't change every day for no reason
                    last["raw"]["soldOut"] = today.isoformat()
                    _write(PRICES_DIR / slug / "data.json", json.dumps(last["raw"], ensure_ascii=False, indent=1))
                _write(old, retired_page(slug, html.unescape(name.group(1)) if name else slug.replace("-", " ").title(), hub, today, passing, built))
                changed.append(f"/prices/{slug}/")
    INDEX_FALLBACK.clear()
    for h in hubs:
        if not _index_photo(f"/prices/{h}/"):
            ms = sorted((m for m in passing if TYPES[m["type"]][0] == h), key=lambda m: -m.get("listingCount", 0))
            for m in ms:
                img = next((by_id[i]["image"] for i in m.get("listingIds", []) if i in by_id and by_id[i].get("image")), None)
                if img:
                    INDEX_FALLBACK[f"/prices/{h}/"] = img
                    break
    for h in hubs:
        if h in GUIDE_HUBS:
            import sets_pages
            page = sets_pages.build_guide(h, models_list, passing, built, by_id, today, noindex)
        else:
            page = build_hub_page(h, passing, built, hubs, today, noindex)
        if page and _write(PRICES_DIR / h / "index.html", page):
            changed.append(f"/prices/{h}/")
        hub_models = [m for m in passing if TYPES[m["type"]][0] == h]
        sitemap.append((f"prices/{h}/", max((last_price_change(m) or "") for m in hub_models) or None))
    seasonal_links = []
    clothing_links = []
    brand_counts = {}
    if mode == "live":
        b_changed, b_sitemap, brand_counts = brand_pages.build(passing, built, today, b_pages, t_pages)
        changed += b_changed
        sitemap += b_sitemap
        import seasonal_pages
        picks_ok = [m for m in passing if m["type"] not in NOT_IN_PICKS]
        s_changed, s_sitemap, seasonal_links = seasonal_pages.build(picks_ok, built, products, today)
        changed += s_changed
        sitemap += s_sitemap
        import winter_page
        w_changed, w_sitemap = winter_page.build(passing, built, products, today)
        changed += w_changed
        sitemap += w_sitemap
        if w_sitemap:
            seasonal_links.append(("/prices/winter-golf/", "Winter golf gear", "Waterproofs, thermals and gloves at live prices"))
        try:
            import clothing_pages
            c_changed, c_sitemap, clothing_links = clothing_pages.build(products, today)
            changed += c_changed
            sitemap += c_sitemap
        except Exception as e:  # never stop the main build
            print(f"Clothing guides skipped: {e}")
        try:
            import email_lookup
            email_lookup.build(products, passing, built)
        except Exception as e:  # never stop the main build
            print(f"Email lookup skipped: {e}")
        import drops_page
        d_changed, d_sitemap, _ = drops_page.build(passing, built, today,
                                                   {p["id"]: p["image"] for p in products if p.get("image")}, products=products)
        changed += d_changed
        sitemap += d_sitemap
        try:
            import social_feed
            social_feed.build([m for m in passing if m["type"] not in NOT_IN_PICKS], built, products, today)
        except Exception as e:  # never stop the main build
            print(f"Social feed skipped: {e}")
        import home_deals
        home_deals.build(passing, built, products, today)
        import home_pulse
        home_pulse.build(passing, built, today)
        import most_compared
        most_compared.build(passing, built, products, today)
        import open_data
        o_changed, o_sitemap = open_data.build(passing, built, today)
        changed += o_changed
        sitemap += o_sitemap
        try:  # "How much does golf equipment cost in the UK?": one page of statistics from the same models
            import price_stats
            ps_changed, ps_sitemap = price_stats.build(passing, built, today)
            changed += ps_changed
            sitemap += ps_sitemap
        except Exception as e:
            print("price statistics skipped:", e)
        try:
            import fourball_pages
            f_changed, _ = fourball_pages.build()
            changed += f_changed
            sitemap.append(("fourball/", None))
        except Exception as e:  # never stop the main build
            print(f"Fourball pages skipped: {e}")
        if cplan:
            try:
                c_changed, c_sitemap = compare_pages.build(cplan, by_id, today)
                changed += c_changed
                sitemap += c_sitemap
            except Exception as e:  # never stop the main build
                print(f"Budget/comparison pages skipped: {e}")
        try:
            import par_price
            changed += par_price.build(passing, built, today)
            sitemap += [("play/", None), ("play/par-price/", None), ("play/leagues/", None)]
        except Exception as e:  # never stop the main build
            print(f"Par Price skipped: {e}")
        try:
            import bag_draft
            changed += bag_draft.build(passing, built, today)
            sitemap.append(("play/draft/", None))
        except Exception as e:  # never stop the main build
            print(f"Bag Draft skipped: {e}")
        try:
            import courses
            courses.refresh(today)
        except Exception as e:  # never stop the main build
            print(f"Course list skipped: {e}")
        try:
            import course_cards
            course_cards.refresh(today)
        except Exception as e:  # never stop the main build
            print(f"Course cards skipped: {e}")
        try:
            import aces_pages
            changed += aces_pages.build()
            sitemap.append(("play/aces/", None))
            sitemap.append(("courses/widget/", None))
        except Exception as e:  # never stop the main build
            print(f"Ace Register skipped: {e}")
        try:
            import extension_page
            changed += extension_page.build()
            sitemap.append(("extension/", None))
        except Exception as e:  # never stop the main build
            print(f"Extension page skipped: {e}")
        try:
            import embed_info_page
            changed += embed_info_page.build()
            sitemap.append(("embed/", None))
        except Exception as e:  # never stop the main build
            print(f"Embed info page skipped: {e}")
        try:
            import oracle_page
            changed += oracle_page.build(names={m['slug']: m['name'] for m in passing})
            sitemap.append(("play/oracle/", None))
        except Exception as e:  # never stop the main build
            print(f"Oracle board skipped: {e}")
        try:
            import peoples_bag
            changed += peoples_bag.build(passing, built, today)
            sitemap.append(("play/peoples-bag/", None))
        except Exception as e:  # never stop the main build
            print(f"People's Bag skipped: {e}")
        try:
            import start_golf
            sg_changed, _ = start_golf.build(passing, built, products, today)
            changed += sg_changed
            sitemap.append(("prices/start-golf/", None))
        except Exception as e:  # never stop the main build
            print(f"Start golf skipped: {e}")
        try:
            import shot_saver
            changed += shot_saver.build(passing, built, products, today)
            sitemap.append(("improve/shot-saver/", None))
            sitemap.append(("improve/my-game/", None))
            sitemap.append(("play/scorecard/", None))
            sitemap.append(("play/poll/", None))
        except Exception as e:  # never stop the main build
            print(f"Shot Saver skipped: {e}")
        try:
            import course_pages
            cp_changed, cp_sitemap = course_pages.build()
            changed += cp_changed
            sitemap += cp_sitemap
        except Exception as e:  # never stop the main build
            print(f"Course pages skipped: {e}")
        try:
            import higher_lower
            changed += higher_lower.build(passing, built, today)
            sitemap.append(("play/higher-or-lower/", None))
        except Exception as e:  # never stop the main build
            print(f"Higher or Lower skipped: {e}")
        try:
            import lab_read_the_green  # games lab beta (data only; the page is static)
            changed += lab_read_the_green.build(passing, built, today)
        except Exception as e:  # never stop the main build
            print(f"Read the Green skipped: {e}")
        try:
            import seo_boost  # the homepage links to the search agent's best near-misses (7 Dec 2026)
            seo_boost.build()
        except Exception as e:  # never stop the main build
            print(f"Search boost skipped: {e}")
        try:
            import play_today_photos  # Daily Clubhouse: our own copies of today's product photos
            changed += play_today_photos.build()
        except Exception as e:  # never stop the main build
            print(f"Clubhouse photos skipped: {e}")
        try:
            import society
            changed += society.build()
            if society.LAUNCHED:
                sitemap += [("societies/", None), ("societies/hq/", None), ("societies/find/", None), ("societies/awards/", None), ("societies/clubs/", None), ("societies/league/", None), ("societies/par-price/", None), ("societies/live-scoring/", None)]
                import society_guides
                sitemap += [(u, None) for u in society_guides.SITEMAP]
                sitemap += [(u, None) for u in society.COUNTY_URLS]
        except Exception as e:  # never stop the main build
            print(f"Society HQ skipped: {e}")
        try:
            import my_clubhouse
            changed += my_clubhouse.build()
        except Exception as e:  # never stop the main build
            print(f"My Clubhouse skipped: {e}")
        try:
            import demand_index
            dm_changed, dm_sitemap = demand_index.build(passing, built, today)
            changed += dm_changed
            sitemap += dm_sitemap
        except Exception as e:  # never stop the main build
            print(f"Demand Index skipped: {e}")
        older = []
        try:
            import used_models
            o_changed, o_sitemap, older = used_models.build(models_list, products, built, today)
            changed += o_changed
            sitemap += o_sitemap
        except Exception as e:  # never stop the main build
            print(f"Used-only pages skipped: {e}")
        try:
            import used_guide
            u_changed, u_sitemap = used_guide.build(passing, built, today, older)
            changed += u_changed
            sitemap += u_sitemap
        except Exception as e:  # never stop the main build
            print(f"Used price guide skipped: {e}")
        try:
            import old_clubs
            changed += old_clubs.build(ROOT, models_list)
            if old_clubs.OPEN_TO_SEARCH:
                sitemap.append((f"{old_clubs.HOME}/", None))
        except Exception as e:  # never stop the main build
            print(f"Old clubs page skipped: {e}")
        import price_watch
        w_changed, w_sitemap, has_watch = price_watch.build(passing, built, today)
        changed += w_changed
        sitemap += w_sitemap
        seasonal_links = [("/prices/drops/", "Price drops today", "Genuine drops only, updated every 6 hours"),
                          ("/price-check.html", "Is this a good price?", "Check any price against our own history")] + list(seasonal_links) \
            + ([("/prices/watch/", "UK Golf Price Report", "Monthly: what got cheaper, and what didn’t")] if has_watch else []) \
            + [("/prices/used/", "Used golf club prices", "Cheapest and typical used price next to new")] \
            + [("/prices/data/", "Open price data", "Free CSV downloads, updated every 6 hours")]
    if mode == "live":
        try:
            import buying_guides
            changed += buying_guides.apply(passing, built, products, today)
        except Exception as e:  # never stop the main build
            print(f"Buying guides skipped: {e}")
    if _write(PRICES_DIR / "index.html", build_index_page(passing, hubs, today, noindex, seasonal_links, brand_counts, clothing_links)):
        changed.append("/prices/")
    # Pages built by their own agents that no builder above lists (22 Dec 2026: Google had never heard of
    # /advent/). Only while they exist and are meant for search.
    for loc in ("advent/", "play/today/", "play/wild-nine/", "prices/watch/"):
        f = ROOT / loc / "index.html"
        try:
            if f.exists() and not re.search(r'name="robots"[^>]*noindex', f.read_text(encoding="utf-8", errors="ignore")[:8000]):
                sitemap.append((loc, None))
        except OSError:
            pass
    sitemap.append(("prices/", max((lm or "" for _, lm in sitemap), default=None) or None))
    if mode == "live":
        forwarded = forward_old_product_pages(models_list, products, built)
        if forwarded:
            print(f"Old product pages: {forwarded} forwarding page(s) updated.")
        write_sitemaps(sitemap, today)
        # Tell Bing and the other IndexNow engines about pages whose prices
        # changed (sent after the files are published).
        urls = set(price_changed + ([f"/prices/{h}/" for h in hubs] + ["/prices/", "/prices/drops/"]
                                    if price_changed else []))
        # Plus the other public pages this run actually changed (games,
        # societies, guides), and any one-off list in data/indexnow-once.txt
        # (deleted once read, so each list is sent a single time).
        urls |= {u for u in changed if u.endswith("/") and not u.startswith(("/prices/", "/data/", "/products/", "/wishlist/", "/societies/prize/"))}
        # Monday's first run: re-send the main pages (deal tools, games,
        # societies...), so Bing keeps them fresh even when only their
        # wording changed through an upload.
        now = datetime.now(timezone.utc)
        if now.weekday() == 0 and now.hour < 6:
            core = ROOT / "sitemap-pages.xml"
            if core.exists():
                urls |= {u.replace(SITE, "") for u in re.findall(r"<loc>([^<]+)</loc>", core.read_text())}
            urls |= {"/play/", "/societies/", "/fourball/", "/demand/", "/prices/black-friday/", "/prices/golf-gifts/"}
        once = ROOT / "data" / "indexnow-once.txt"
        if once.exists():
            urls |= {u.strip() for u in once.read_text().splitlines() if u.strip().startswith("/")}
            once.unlink()
        urls = sorted(urls)
        INDEXNOW_LIST.write_text("\n".join(SITE + u for u in urls) + ("\n" if urls else ""))
    print(f"Price pages ({mode}): {len(built)} model page(s), {len(hubs)} hub(s); {len(changed)} page file(s) changed, "
          f"{len(price_changed)} with new prices; {thin_pages} one-shop page(s) kept out of search.")
    return changed
