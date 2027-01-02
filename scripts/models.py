"""
GolfPrice AI: catalogue clean-up and model grouping.

Called from update_deals.py on every scheduled run. Three jobs:

1. audit_categories(): self-healing category fixes applied to the whole
   catalogue every run (shaft adapters filed as drivers, polo shirts filed
   as putters, "No Headcover" ex-demo clubs filed as accessories, and so on).
   Every change is logged so it can be reviewed, and nothing is deleted.

2. drop_unpriced(): removes listings with a £0 (or negative) price. These are
   retailer feed rows for custom-fit items with no real price; left in, they
   would be recorded in price history as a fake 100% "drop".

3. build_models(): groups individual retailer listings into one record per
   real-world model (e.g. every loft, flex, hand and retailer of the
   "TaylorMade Qi35 Driver"), with a model-level daily price history, a list
   of what caused each change (a genuine price cut, a price rise, or a
   cheaper listing simply appearing), an honest verdict, and the quality
   gate that decides whether the model earns a public price page.

Output: data/models.json (used to build the price pages) and
data/model-review.json (a short weekly check-list of uncertain groupings
and every category fix made this run).
"""

import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _quarantined():
    """Listing ids the catalogue autopilot says look wrong (data/agents/price-quarantine.json)."""
    try:
        return set(json.loads((DATA_DIR / "agents" / "price-quarantine.json").read_text(encoding="utf-8")).get("ids") or [])
    except Exception:
        return set()


def _tested_right():
    """{listing id: price} for flagged prices that were opened on the shop's own page and found to be real
    (scripts/agent_price_test.py). A real bargain is allowed to lead its page."""
    try:
        tests = json.loads((DATA_DIR / "agents" / "price-tests.json").read_text(encoding="utf-8")).get("tests") or {}
        return {i: t.get("price") for i, t in tests.items() if t.get("result") == "right"}
    except Exception:
        return {}


QUARANTINED = _quarantined()
TESTED_RIGHT = _tested_right()


def too_good_untested(p):
    """Looks too good to be true, and the shop's own page hasn't confirmed this exact price."""
    return p.get("id") in QUARANTINED and TESTED_RIGHT.get(p.get("id")) != p.get("salePrice")


MODELS_FILE = DATA_DIR / "models.json"
REVIEW_FILE = DATA_DIR / "model-review.json"
SUGGEST_FILE = DATA_DIR / "search-suggest.json"
ALIASES_FILE = DATA_DIR / "model-aliases.json"

CLUB_CATS = {"driver", "wood", "hybrid", "irons", "wedge", "putter"}
ALL_CLUB_CATS = CLUB_CATS | {"sets"}

# Quality gate (see the SEO spec, section "Quality gate").
GATE_MIN_HISTORY_DAYS = 30
GATE_SINGLE_RETAILER_DAYS = 60
GATE_MIN_LISTINGS_MULTI = 3
GATE_MIN_LISTINGS_SINGLE = 8
ACCESSORY_MIN_PRICE = 100.0

PREOWNED_SOURCES = {"awin-callawaypreowned"}
USED_CONDITIONS = {"Preowned", "Used", "Very Good", "Average", "Good", "Like New"}

# ----------------------------------------------------------------------
# 1. Category audit
# ----------------------------------------------------------------------

APPAREL_RX = re.compile(
    r"\b(crew ?neck|polo shirt|polo|baseball cap|jumper|sweater|jacket|gilet|hoodie|"
    r"trousers|shorts|skort|beanie|socks|mid ?layer|quarter zip|1/4 zip|pullover)\b",
    re.I,
)
# Words that always mean "not a club", even when the name also carries club
# details (e.g. "Titleist Driver Adapter Right Hand/Left Hand .335").
ACCESSORY_STRONG_RX = re.compile(
    r"\b(adapter|adaptor|weight kit|wrench|ferrule|umbrella holder|umbrella|"
    r"tee set|tee combo|cleat|pencils?|erasers?|club tracking|"
    # replacement shafts ("Ventus Blue 5-R Driver Shaft", "... Driver/Fairway
    # Shaft .335"): about 300 were filed as drivers, woods and hybrids (7 Dec 2026)
    r"(?:driver|fairway|wood|hybrid|iron|putter)(?:/fairway)?\s+shafts?|"
    # training aids filed as clubs by the feed ("Pure 2 Improve Golf Putting Aim Pointer" became a
    # putter model shown at £7.95, catalogue report 14 Dec 2026; putting mirrors were re-filed by hand in Nov)
    r"putting (?:aim|mirror|mat|gate|arc|trainer|aid|rail)s?|aim pointer|training aids?|"
    r"alignment (?:sticks?|rods?)|swing trainer|practice aid)\b",
    re.I,
)
ACCESSORY_RX = re.compile(
    r"\b(adapter|adaptor|weight kit|wrench|ferrule|umbrella holder|umbrella|"
    r"tee set|tee combo|tees|cleat|spike|headcover only|head ?cover|grips?|tour velvet)\b",
    re.I,
)
CLUBSET_RX = re.compile(r"\b(full (golf )?(bundle )?set|clubset|club set|bundle set|package set|complete set)\b", re.I)
NO_COVER_RX = re.compile(r"\b(no (head ?)?covers?|without (head ?)?cover)\b", re.I)
CLUB_SPEC_RX = re.compile(
    r"(\d+(\.\d+)?\s?(\*|°|deg\b))|\b(stiff|regular|senior|x-?stiff|extra stiff|lite flex|"
    r"ladies flex|right hand|left hand|ex demo|ex-demo|pre ?owned|\d{2}(\.\d)?\")",
    re.I,
)
CLUB_TYPE_WORDS = [
    (re.compile(r"\bputter\b", re.I), "putter"),
    (re.compile(r"\bwedge\b", re.I), "wedge"),
    (re.compile(r"\b(hybrid|rescue|utility wood)\b", re.I), "hybrid"),
    (re.compile(r"\b(fairway wood|fairway|\d wood)\b", re.I), "wood"),
    (re.compile(r"\bdriver\b", re.I), "driver"),
    (re.compile(r"\birons?\b", re.I), "irons"),
]


def _club_type_from_name(name):
    for rx, cat in CLUB_TYPE_WORDS:
        if rx.search(name):
            return cat
    return None


# A bare shaft is a component, not a club (22 Dec 2026: "Aldila Stiff - ... Driver Shaft .335" kept coming back as a
# driver, because "Driver" plus a flex looked like a club spec, and set the cheapest price on the fairway woods under
# £300 page). The same two signals update_deals uses: a club word followed by "shaft", or a shaft-only maker first.
SHAFT_RX = re.compile(r"\b(?:driver|fairway|wood|hybrid|rescue|utility|iron|irons|wedge)(?:/\w+)?\s+shafts?\b(?!\s+irons?\b)", re.I)
SHAFT_MAKERS = ("aldila", "fujikura", "true temper", "project x", "mitsubishi", "ust mamiya", "ust ", "graphite design",
                "kbs ", "nippon", "accra", "lagp", "oban ", "nunchuk")


def is_bare_shaft(name):
    n = (name or "").lower().strip()
    return "putter" not in n and bool(SHAFT_RX.search(n) or n.startswith(SHAFT_MAKERS))


def audit_categories(products):
    """Fix misfiled products in place. Returns a list of changes made."""
    changes = []
    for p in products:
        name = p.get("name", "")
        cat = p.get("category")
        new_cat = None

        if is_bare_shaft(name):
            if cat != "accessories":
                new_cat = "accessories"
        elif cat in ALL_CLUB_CATS and APPAREL_RX.search(name):
            new_cat = "apparel"
        elif cat in ("driver", "wood", "hybrid") and CLUBSET_RX.search(name) and not ACCESSORY_STRONG_RX.search(name):
            # "Ping G430 Max Mens Full Set", "Cobra RAD-S Full Golf Bundle Set" filed as drivers:
            # whole package sets, compared with the other package sets (30 Nov 2026)
            new_cat = "sets"
        elif cat in ALL_CLUB_CATS:
            stripped = NO_COVER_RX.sub("", name)
            if ACCESSORY_STRONG_RX.search(stripped) or (
                ACCESSORY_RX.search(stripped) and not CLUB_SPEC_RX.search(name)
            ):
                new_cat = "accessories"
        elif cat == "accessories":
            stripped = NO_COVER_RX.sub("", name)
            club = _club_type_from_name(stripped)
            price = p.get("salePrice") or 0
            looks_like_club = bool(NO_COVER_RX.search(name) or CLUB_SPEC_RX.search(name))
            if club and looks_like_club and price >= 30 and not ACCESSORY_RX.search(stripped):
                new_cat = club

        if new_cat and new_cat != cat:
            changes.append({"name": name, "from": cat, "to": new_cat})
            p["category"] = new_cat
            # A club-only field or an accessory icon would now be wrong.
            if new_cat in ("apparel", "accessories"):
                p.pop("loft", None)
                p.pop("flex", None)
            else:
                p.pop("icon", None)

        # Ex-demo / pre-owned clubs listed by new-goods retailers are kept,
        # but marked so they never count as a "new" price on a model page.
        if not p.get("condition") and re.search(r"\b(ex[ -]?demo|x[ -]demo|pre ?owned)\b", name, re.I):
            p["condition"] = "Ex-demo" if re.search(r"\b(ex|x)[ -]?demo", name, re.I) else "Preowned"

    if changes:
        print(f"Category audit: fixed {len(changes)} misfiled product(s).")
    return changes


def drop_unpriced(products):
    """Remove listings whose price is zero or negative (feed rows with no
    real price). Products with no price at all (None) are left alone: those
    are search-link placeholders handled elsewhere."""
    kept, dropped = [], []
    for p in products:
        price = p.get("salePrice")
        if isinstance(price, (int, float)) and price <= 0:
            dropped.append(p.get("name"))
        else:
            kept.append(p)
    if dropped:
        print(f"Dropped {len(dropped)} listing(s) with a £0 price.")
    return kept, dropped


# ----------------------------------------------------------------------
# 2. Model resolver
# ----------------------------------------------------------------------

BRAND_ALIASES = {
    "cleveland golf": "Cleveland",
    "us kids": "US Kids Golf",
    "u.s. kids golf": "US Kids Golf",
    "u.s. kids": "US Kids Golf",
    "shotscope": "Shot Scope",
    "ping": "Ping",
    "taylormade": "TaylorMade",
    "nike golf": "Nike",
}

STOP_WORDS = {
    "golf", "mens", "men's", "men", "ladies", "lady", "womens", "women's", "women",
    "junior", "juniors", "right", "left", "hand", "handed", "rh", "lh", "graphite",
    "steel", "the", "new", "and", "with", "club", "clubs", "gps", "smart",
    "black", "white", "grey", "gray", "navy", "red", "blue", "green", "silver",
    "gold", "orange", "yellow", "pink", "purple", "cream", "neutral", "titanium",
    "matte", "carbon", "custom", "standard", "edition", "2024", "2025", "2026", "2027",
}

DEFAULT_ALIASES = [
    # [pattern, replacement], applied to lower-cased names before grouping.
    [r"\bstealth ?2\b", "stealth2"],
    [r"\bqi ?35\b", "qi35"],
    [r"\bqi ?10\b", "qi10"],
    [r"\bqi ?4d\b", "qi4d"],
    [r"\bai[- ]one\b", "ai-one"],
    [r"\bai[- ]smoke\b", "ai-smoke"],
    [r"\bds[- ]adapt\b", "ds-adapt"],
    [r"\bpro v1 ?x\b", "pro v1x"],
    [r"\bchrome ?soft\b", "chrome soft"],
    [r"\btp5 ?x\b", "tp5x"],
    [r"\bz[- ]star\b", "z-star"],
    [r"\bshot ?scope\b", "shot scope"],
    [r"\bv[- ]?max\b", "v-max"],
]


def load_aliases():
    rules = list(DEFAULT_ALIASES)
    if ALIASES_FILE.exists():
        try:
            extra = json.loads(ALIASES_FILE.read_text()).get("rename", [])
            rules.extend(extra)
        except (ValueError, OSError):
            print("model-aliases.json was unreadable; using built-in aliases only.")
    return [(re.compile(a, re.I), b) for a, b in rules]


def load_merges():
    """{old address: address it joins} from data/model-aliases.json."""
    try:
        return json.loads(ALIASES_FILE.read_text(encoding="utf-8")).get("merge", {})
    except (ValueError, OSError):
        return {}


def load_range_pages():
    """{old page for a whole range of putters: one of its heads}. Only for the address, once that page has nothing left on it."""
    try:
        return json.loads(ALIASES_FILE.read_text(encoding="utf-8")).get("range", {})
    except (ValueError, OSError):
        return {}


def load_name_fixes():
    if ALIASES_FILE.exists():
        try:
            return json.loads(ALIASES_FILE.read_text()).get("names", {})
        except (ValueError, OSError):
            pass
    return {}


# Order matters, first match wins (23 Dec 2026): retailers call GPS watches "GPS Rangefinder Golf Watch"
# (Bushnell iON Elite, SkyCaddie LX5), so they were filed as rangefinders. A watch is a watch, and a launch
# monitor with GPS built in (Garmin G82) is a launch monitor; rangefinder is what's left.
ACCESSORY_TYPES = [
    (re.compile(r"\bwatch\b", re.I), "gps-watch", "GPS Watch"),
    (re.compile(r"\blaunch monitor\b", re.I), "launch-monitor", "Launch Monitor"),
    (re.compile(r"\brangefinder\b", re.I), "rangefinder", "Rangefinder"),
    (re.compile(r"\b(electric|lithium)\b.*\b(trolley|cart)\b|\b(trolley|cart)\b.*\b(electric|lithium)\b", re.I),
     "electric-trolley", "Electric Trolley"),
]
ACCESSORY_EXCLUDE_RX = re.compile(
    r"\b(charger|cable|battery only|replacement battery|band|strap|screen protector|case|"
    r"cover|holder|mount|bag|seat|accessory|accessories|wheel|clip|umbrella|scorecard)\b",
    re.I,
)

CLUB_TYPE_LABEL = {
    "driver": "Driver", "wood": "Fairway Wood", "hybrid": "Hybrid",
    "irons": "Irons", "wedge": "Wedge", "putter": "Putter",
}
TYPE_WORD_RX = {
    "driver": r"\bdriver\b",
    "wood": r"\b(fairway woods?|fairway|woods?)\b",
    "hybrid": r"\b(hybrids?|rescue|utility)\b",
    "irons": r"\b(irons?|iron set)\b",
    "wedge": r"\bwedges?\b",
    "putter": r"\bputter\b",
}

SINGLE_IRON_RX = re.compile(r"\bsingle\b|\b\d\s?iron\b(?!s)|\b(pw|gw|aw|sw)\b(?!\s?-)", re.I)
IRON_SET_RX = re.compile(r"\b\d\s?-\s?(pw|gw|aw|sw|\d)\b|\birons\b|\bset\b|\b\d+\s?(piece|pc)\b", re.I)

BALL_PACK_RULES = [
    (re.compile(r"\b(4 dozen|48|4 for 3)\b", re.I), 48),
    (re.compile(r"\b(3 dozen|36)\b", re.I), 36),
    (re.compile(r"\b(2 dozen|two dozen|24)\b", re.I), 24),
    (re.compile(r"\b(half dozen|6 ?(ball|pack|pk))\b", re.I), 6),
    (re.compile(r"\b(sleeve|3 ?(ball|pack|pk))\b", re.I), 3),
    (re.compile(r"\b(15 ?(ball|pack|pk))\b", re.I), 15),
    (re.compile(r"\b(dozen|12 ?(ball|pack|pk|balls))\b", re.I), 12),
]
BALL_NOT_BALLS_RX = re.compile(
    r"\b(mark(er|ers|ing)|align|alignment|stencil|liner|system|retriever|holder|pouch|towel|tube|"
    r"display|dispenser|pick ?up|cleaner|washer|bucket|rake|society pack|deluxe pack|accessor(y|ies)|gift set|starter kit)\b", re.I)
# 10 Dec 2026: "Masters Golf Super Deluxe Society Pack Golf Balls" is tees, markers and a towel, not balls;
# it went into a "£12.99 a dozen" video.
RECYCLED_RX = re.compile(r"\b(rewashed|refurbished|recycled|lake balls?|pearl grade|a[- ]grade|b[- ]grade)\b", re.I)


BULK_DOZEN_RX = re.compile(r"\b(\d{1,5}) ?dozen\b", re.I)  # "(3816 Dozen)": a driving-range pallet, 23 Dec 2026
DOUBLE_DOZEN_RX = re.compile(r"\bdouble dozen\b", re.I)
BALL_COUNT_RX = re.compile(r"\b(\d{2,6}) (?:golf )?balls\b", re.I)  # "10600 Golf Balls 25p Per Ball"


def ball_pack_size(name, assume_dozen=True):
    """Balls in a pack. UK retailers sell balls by the dozen unless they say
    otherwise, so an unstated pack is taken as 12; build_models then drops
    any listing whose implied per-dozen price looks implausibly low, so a
    mislabelled sleeve can never show up as a fake 'cheapest dozen'."""
    m = BULK_DOZEN_RX.search(name)
    if m and int(m.group(1)) >= 1:
        return int(m.group(1)) * 12
    if DOUBLE_DOZEN_RX.search(name):
        return 24
    m = BALL_COUNT_RX.search(name)  # only bulk packs that say so ("AIM 360 Golf Balls" is a model name)
    if m and int(m.group(1)) >= 100 and re.search(r"\b(bulk|range|per ball|pack of|used)\b", name, re.I):
        return int(m.group(1))
    for rx, n in BALL_PACK_RULES:
        if rx.search(name):
            return n
    return 12 if assume_dozen else None


def _brand_of(p):
    raw = (p.get("brand") or "").strip()
    return BRAND_ALIASES.get(raw.lower(), raw) or "Unbranded"


def _base_name(name):
    # Retailers put variant details after " - " (colour, loft, shaft, size).
    base = name.split(" - ")[0]
    base = re.sub(r"\(.*?\)", " ", base)
    return base


# Complete club sets (Oct 2026). Junior sets are their own type so they get
# their own guide and never mix with adult sets.
JUNIOR_SET_RX = re.compile(
    r"\b(junior|juniors|jr|kids?|youth|teen|teenage|boys|girls|xj|mkids|golphin|"
    r"u\.?s\.? kids|level \d|ages? \d+|\d+\s*(?:-|–|to)\s*\d+\s*(?:years?|yrs?)|\d+\s*years?)\b", re.I)
SET_MIN_PRICE = {"set": 150.0, "junior-set": 60.0}
JUNIOR_LISTING_RX = re.compile(r"\b(junior|juniors|jr|kids?|youth|mkids|u\.?s\.? kids|ages? \d+\s*(?:-|–|to)\s*\d+)\b", re.I)
SET_DROP_RX = re.compile(
    r"\b(golf|package|complete|set|sets|club|clubs|piece|pieces|pc|pcs|bag|bags|starter|men'?s|mens|ladies|"
    r"womens|women'?s|lady|junior|juniors|jr|kids?|youth|teen|teenage|boys|girls|years?|yrs?|ages?|old|"
    r"right|left|hand|handed|graphite|steel|shaft|regular|flex|stiff|senior|longer|shorter|and|with|for|the)\b", re.I)
SET_STYLE_RX = re.compile(r"\b(cart|stand|carry|pencil)\b", re.I)
SET_YEAR_RX = re.compile(r"(?:\b20|')(2[3-9])\b")


def set_size(name):
    """Junior sets: the age band or height they're made for, as a token
    ("age9-12", "48in", "level3"), or ''."""
    m = re.search(r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*(?:years?|yrs?|year old)", name, re.I) \
        or re.search(r"ages?\s*(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})", name, re.I)
    if m:
        return f"age{int(m.group(1))}-{int(m.group(2))}"
    m = re.search(r"\((\d{2})\s*(?:''|\"|”|in)?\)|\b(\d{2})\s*(?:''|\"|”|inch|in\b)", name)
    if m and 30 <= int(m.group(1) or m.group(2)) <= 70:
        return f"{int(m.group(1) or m.group(2))}in"
    m = re.search(r"\blevel\s*(\d)\b", name, re.I)
    if m:
        return f"level{m.group(1)}"
    return ""


def _set_tokens(p, type_key, aliases):
    """Sets are matched strictly, so two different sets never share a page:
    brand + range name + piece count + bag style + model year + men's or
    women's (+ size for junior sets). Where a retailer leaves one of those
    out, the listing simply stays on its own."""
    full = p.get("name", "")
    head = full.split(" - ")[0]
    name = head.lower()
    for rx, rep in aliases:
        name = rx.sub(rep, name)
    for b in {_brand_of(p).lower(), (p.get("brand") or "").lower(), "u.s. kids", "us kids"}:
        if b:
            name = re.sub(r"(?<![a-z0-9])" + re.escape(b) + r"(?![a-z0-9])", " ", name)
    pieces = re.search(r"(\d{1,2})\s*-?\s*(?:piece|pc|pcs|club)s?\b", head, re.I)
    style = SET_STYLE_RX.search(head)
    year = SET_YEAR_RX.search(head)
    name = re.sub(r"\(.*?\)", " ", name)
    name = re.sub(r"[+-]?\s*\d+(?:/\d+)?\s*(?:\"|''|”|in|inch)?\s*(?:longer|shorter)", " ", name)
    name = re.sub(r"\b\d+\s*(?:-|–|to)\s*\d+\b|\blevel\s*\d\b", " ", name)
    name = SET_DROP_RX.sub(" ", name)
    name = SET_STYLE_RX.sub(" ", name)
    name = re.sub(r"[^a-z0-9.\- ]", " ", name)
    words = [t.strip(".-") for t in name.split()]
    words = [t for t in words if t and t not in STOP_WORDS and not re.fullmatch(r"\d+", t)]
    tokens = words[:3]
    if year:
        tokens.append(f"20{year.group(1)}")
    if pieces:
        tokens.append(f"{int(pieces.group(1))}-piece")
    if style:
        tokens.append(style.group(1).lower())
    if type_key == "junior-set":
        size = set_size(full)
        if size:
            tokens.append(size)
    elif re.search(r"\b(ladies|lady|women'?s|womens)\b", full, re.I):
        tokens.append("ladies")
    return tokens


# Several wedges sold together ("Wedge Bundle Set", "3 Pack", "Set of 3 Wedges")
# are their own product: grouped with the single wedge of the same name they
# pushed its typical price up threefold and made the real single-wedge price
# look like a feed error (17 pages flagged on 30 Nov 2026). They get their
# own "... Wedge Set" page instead, still under wedges.
WEDGE_SET_RX = re.compile(r"\b(bundle|set of \d|\d ?-?pack)\b", re.I)

CALLAWAY_PER_IRON_BELOW = 450
ANY_PER_IRON_BELOW = 120


def _model_type(p):
    """Returns (group, type_key, type_label) or None if out of scope."""
    cat = p.get("category")
    name = p.get("name", "")
    price = p.get("salePrice") or 0
    if cat in CLUB_CATS:
        if cat == "irons":
            if SINGLE_IRON_RX.search(name) and not re.search(r"\b\d\s?-\s?(pw|gw|aw|sw|\d)\b", name, re.I):
                return ("club", "single-iron", "Single Iron")
            # Callaway's own feed prices most iron models per iron ("Big
            # Bertha Irons" £134.40, against about £600+ for a set), with no
            # sign of it in the name. No new Callaway iron set costs under
            # £450, so below that it's a single-iron price.
            # Any retailer: no new iron set costs under £120, so that's one iron.
            if price < ANY_PER_IRON_BELOW and not re.search(r"\bset\b|piece", name, re.I):
                return ("club", "single-iron", "Single Iron")
            if p.get("source") == "awin-callaway" and price < CALLAWAY_PER_IRON_BELOW \
                    and not re.search(r"\bset\b|piece", name, re.I):
                return ("club", "single-iron", "Single Iron")
            return ("club", "irons", "Irons")
        if cat == "wedge" and WEDGE_SET_RX.search(name):
            return ("club", "wedge", "Wedge Set")
        return ("club", cat, CLUB_TYPE_LABEL[cat])
    if cat == "sets":
        if price < SET_MIN_PRICE["junior-set"]:
            return None
        if JUNIOR_SET_RX.search(name + " " + (p.get("brand") or "")) or p.get("audience") == "Junior":
            return ("set", "junior-set", "Junior Golf Set")
        if price < SET_MIN_PRICE["set"]:
            return None
        return ("set", "set", "Package Set")
    if cat == "ball":
        # Ball markers, liners, retrievers and the like filed under balls.
        if BALL_NOT_BALLS_RX.search(name):
            return None
        return ("ball", "ball", "Golf Balls")
    if cat == "bag" and price >= ACCESSORY_MIN_PRICE:
        return ("bag", "bag", "Golf Bag")
    if cat == "accessories" and price >= ACCESSORY_MIN_PRICE and not ACCESSORY_EXCLUDE_RX.search(name):
        for rx, key, label in ACCESSORY_TYPES:
            if rx.search(name):
                return ("accessory", key, label)
    return None


def _core_tokens(p, type_key, aliases, most=5):
    if type_key in ("set", "junior-set"):
        return _set_tokens(p, type_key, aliases)
    name = _base_name(p.get("name", "")).lower()
    for rx, rep in aliases:
        name = rx.sub(rep, name)
    brand = _brand_of(p).lower()
    for b in {brand, (p.get("brand") or "").lower()}:
        if b:
            name = re.sub(r"\b" + re.escape(b) + r"\b", " ", name)
    if type_key in TYPE_WORD_RX:
        m = re.search(TYPE_WORD_RX[type_key if type_key != "single-iron" else "irons"], name)
        if m:
            name = name[: m.start()]
    elif type_key == "ball":
        name = re.split(r"\bgolf balls?\b|\bballs?\b", name)[0]
    else:
        name = re.split(r"\b(gps|golf)?\s*(rangefinder|watch|launch monitor|trolley|cart|bag)\b", name)[0] or name
    name = re.sub(r"\b\d+(\.\d+)?\s?(\*|°|deg)", " ", name)
    name = re.sub(r"[^a-z0-9+.\- ]", " ", name)
    tokens = [t.strip(".") for t in name.split()]
    tokens = [t for t in tokens if t and t not in STOP_WORDS and t != "-"]
    # "Stealth Ladies 5 Hybrid": a bare number before the type is the club
    # number, not the model (generations like "Stealth 2" are joined by the
    # alias rules first).
    # "Srixon ZXi5 Gen 2 Steel Shaft Irons" is the same set as "Srixon ZXi5 Gen 2
    # Irons": the shaft words describe the build, not the model (7 Dec 2026).
    if type_key in ("irons", "single-iron", "wedge"):
        tokens = [t for t in tokens if t != "shaft"]
    if type_key in ("wood", "hybrid") and tokens and re.fullmatch(r"(no)?\d", tokens[-1]):
        tokens = tokens[:-1]
    if type_key == "electric-trolley":
        tokens = [t for t in tokens if t not in ("electric", "lithium", "trolley", "cart")]
    # Bags: the bag style word is part of the model ("cart", "stand").
    if type_key == "bag":
        style = re.search(r"\b(cart|stand|tour|carry|pencil|staff)\b", p.get("name", ""), re.I)
        if style and style.group(1).lower() not in tokens:
            tokens.append(style.group(1).lower())
    return tokens[:most]


def _slugify(text):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", text.lower())).strip("-")


# How grouped names should read on the page when the retailers disagree.
DISPLAY_OVERRIDES = {
    "stealth2": "Stealth 2", "qi35": "Qi35", "qi10": "Qi10", "qi4d": "Qi4D",
    "ai-smoke": "Ai Smoke", "ai-one": "Ai-ONE", "ds-adapt": "DS-Adapt",
    "tp5x": "TP5x", "tp5": "TP5", "pro": "Pro", "v1": "V1", "v1x": "V1x",
}


def _display_tokens(tokens, listings):
    """Restore the most common original capitalisation for each token."""
    seen = defaultdict(Counter)
    for p in listings:
        for word in re.findall(r"[A-Za-z0-9+\-]+(?:\.[0-9]+)?", p.get("name", "")):
            seen[word.lower()][word] += 1
    out = []
    for t in tokens:
        size = re.fullmatch(r"age(\d+)-(\d+)|(\d{2})in|level(\d)", t)
        if size:
            out.append(f"Ages {size.group(1)}-{size.group(2)}" if size.group(1) else
                       f"{size.group(3)}\u2033" if size.group(3) else f"Level {size.group(4)}")
            continue
        if re.fullmatch(r"\d+-piece", t):
            out.append(t.replace("piece", "Piece"))
            continue
        if t in ("cart", "stand", "carry", "pencil"):
            out.append(t.capitalize() + " Bag")
            continue
        if t in DISPLAY_OVERRIDES:
            out.append(DISPLAY_OVERRIDES[t])
        elif seen.get(t):
            out.append(seen[t].most_common(1)[0][0])
        else:
            out.append(t.upper() if re.match(r"^[a-z]{1,3}\d", t) else t.capitalize())
    return out


def _is_new(p):
    if p.get("source") in PREOWNED_SOURCES:
        return False
    if p.get("condition"):  # any condition at all means second-hand
        return False
    if re.search(r"\bused\b\s*$", p.get("name", ""), re.I):
        return False
    if p.get("category") == "ball" and RECYCLED_RX.search(p.get("name", "")):
        return False
    return True


LEFT_RX = re.compile(r"\b(left hand|left-hand|lh)\b", re.I)


def _options(listings, type_key):
    opts = {}
    hands = Counter("Left" if LEFT_RX.search(p["name"]) else "Right" for p in listings)
    if type_key in {"driver", "wood", "hybrid", "irons", "single-iron", "wedge", "putter"}:
        opts["hand"] = dict(hands)
        lofts = Counter(p.get("loft") for p in listings if p.get("loft"))
        flexes = Counter(p.get("flex") for p in listings if p.get("flex"))
        if lofts:
            opts["loft"] = dict(lofts)
        if flexes:
            opts["flex"] = dict(flexes)
    colours = Counter(p.get("colour") for p in listings if p.get("colour"))
    if colours:
        opts["colour"] = dict(colours)
    return opts


# ----------------------------------------------------------------------
# 3. Model-level history, events and verdict
# ----------------------------------------------------------------------

def _daily_series(listings, history, today, multiplier=None):
    """Cheapest price available each day across a model's listings,
    built from each listing's own recorded price changes. Returns a list of
    (date, min_price, listing_name) plus each listing's first-seen date."""
    first_seen = {}
    per_listing = {}
    ended = {}
    for p in listings:
        # Keyed by retailer + name: two retailers often use the identical
        # product name, and keying by name alone let one listing's history
        # overwrite the other's (Oct 2026: a Ping driver's chart ignored a
        # month at £379 at one retailer and showed a fake £549 -> £369 drop).
        key = f"{p.get('source', '')}|{p['name']}"
        entries = history.get(key) or []
        if not entries:
            continue
        entries = sorted(entries, key=lambda e: e["date"])
        if multiplier:
            m = multiplier(p)
            if not m:
                continue
            entries = [{"date": e["date"], "price": round(e["price"] * m, 2)} for e in entries]
        first_seen[key] = date.fromisoformat(entries[0]["date"])
        per_listing[key] = entries
        # A listing that has left its shop's feed stops counting as a price anyone can pay (departed.py)
        if p.get("gone"):
            ended[key] = max(p["gone"], entries[-1]["date"])
    if not per_listing:
        return [], first_seen
    start = min(first_seen.values())
    series = []
    cursors = {n: 0 for n in per_listing}
    current = {}
    d = start
    while d <= today:
        ds = d.isoformat()
        for n, entries in per_listing.items():
            i = cursors[n]
            while i < len(entries) and entries[i]["date"] <= ds:
                current[n] = entries[i]["price"]
                i += 1
            cursors[n] = i
            if n in ended and ds > ended[n]:
                current.pop(n, None)
        live = [(price, n) for n, price in current.items() if price and price > 0]
        if live:
            price, n = min(live)
            series.append((d, round(price, 2), n))
        d += timedelta(days=1)
    return series, first_seen


def _events(series, first_seen, history, left=None):
    """`left`: listing -> the last day it was on sale. When the cheapest offer simply went, no shop put its price up,
    so that isn't reported as a price rise."""
    events, left = [], left or {}
    for (d0, p0, n0), (d1, p1, n1) in zip(series, series[1:]):
        if p1 == p0:
            continue
        if p1 < p0:
            kind = "new_listing" if first_seen.get(n1) == d1 else "price_cut"
        elif left.get(n0) and left[n0] < d1.isoformat():
            continue
        else:
            kind = "price_rise"
        events.append({"date": d1.isoformat(), "from": p0, "to": p1, "kind": kind})
    return events


def _verdict(series, events, current, today):
    if not series:
        return None
    days = len(series)
    if days < GATE_MIN_HISTORY_DAYS:
        return {"label": "tracking", "text": f"We've tracked this for {days} days; a verdict appears at 30 days."}
    prices = [p for _, p, _ in series]
    low, typical = min(prices), statistics.median(prices)
    recent_cut = any(
        e["kind"] == "price_cut" and (today - date.fromisoformat(e["date"])).days <= 30 for e in events
    )
    last = events[-1] if events else None
    if current <= low and (recent_cut or current <= typical * 0.95):
        return {"label": "good", "text": f"Good time to buy: the lowest price in {days} days of tracking."}
    if current >= low * 1.05 and last and last["kind"] == "price_rise":
        return {
            "label": "wait",
            "text": f"Wait if you can: £{current - low:,.2f} above its tracked low of £{low:,.2f}.",
        }
    return {"label": "typical", "text": f"Typical price: in line with {days} days of tracking."}


def _gate(group, new_listings, retailers, history_days, min_price):
    reasons = []
    n, r = len(new_listings), len(retailers)
    if min_price is None or min_price <= 0:
        reasons.append("no valid price")
    if group in ("club",):
        multi_ok = n >= GATE_MIN_LISTINGS_MULTI and r >= 2 and history_days >= GATE_MIN_HISTORY_DAYS
        single_ok = r == 1 and n >= GATE_MIN_LISTINGS_SINGLE and history_days >= GATE_SINGLE_RETAILER_DAYS
    else:
        multi_ok = r >= 2 and history_days >= GATE_MIN_HISTORY_DAYS
        single_ok = r == 1 and history_days >= GATE_SINGLE_RETAILER_DAYS
    if not (multi_ok or single_ok):
        reasons.append(
            f"needs more coverage ({n} listing(s), {r} retailer(s), {history_days} day(s) of history)"
        )
    return {"passes": not reasons, "reasons": reasons}


# Some shops sell a whole putter range as one product and put the head in the options: "Cobra MIM Putter - Blazer SB Right
# Hand / 34\"". Everyone else calls that the "Cobra MIM Blazer SB Putter". So each head goes to the model of that name (1 Jan 2027),
# which gives it another price to compare, and stops a range's cheapest head standing in for all of them. Only when another
# shop already has exactly that model: a head nobody else sells stays on the range's page, so no thin pages are made.
HEAD_RX = re.compile(r"^(.*?)\bPutter - (.+?) ?(?:Left|Right) Hand /")
HEAD_WORDS = {"seven": "7", "one": "1", "two": "2", "three": "3", "six": "6", "eight": "8", "ten": "10", "db": "double bend", "ch": "crank hosel", "retreve": "retrieve"}


def _head_key(words):
    t = " ".join(words).lower().replace("#", " ").replace("double-bend", "db")
    out = set()
    for w in t.split():
        out |= set(HEAD_WORDS.get(w, w).split())
    return frozenset(out - {"golf", "series"})


def heads_to_models(groups, meta, aliases):
    known = defaultdict(list)
    for key, ps in groups.items():
        if meta[key][1] == "putter":
            known[(meta[key][3].lower(), _head_key(meta[key][4]))].append(key)
    moved = 0
    for key in [k for k in groups if meta[k][1] == "putter"]:
        for p in list(groups[key]):
            m = HEAD_RX.match(p.get("name", ""))
            if not m:
                continue
            words = _core_tokens({**p, "name": f"{m[1]} {m[2].strip()} Putter"}, "putter", aliases, most=99)
            if len(words) > 5:  # longer than a model name can be, so the last words (a neck, a length) would be lost
                continue
            to = [k for k in known.get((meta[key][3].lower(), _head_key(words)), []) if k != key and any(q["source"] != p["source"] and q.get("inStock", True) and _is_new(q) for q in groups[k])]
            if len(to) == 1:
                groups[key].remove(p)
                groups[to[0]].append(p)
                moved += 1
        if not groups[key]:
            del groups[key], meta[key]
    if moved:
        print(f"Putter heads matched to their own model: {moved}")


def build_models(products, price_history, today_str):
    today = date.fromisoformat(today_str)
    history = price_history.get("products", {})
    aliases = load_aliases()

    groups = defaultdict(list)
    meta = {}
    for p in products:
        if p.get("salePrice") is None:
            continue
        t = _model_type(p)
        if not t:
            continue
        group, type_key, type_label = t
        tokens = _core_tokens(p, type_key, aliases)
        brand = _brand_of(p)
        key = f"{brand.lower()}|{type_key}|{type_label}|{' '.join(tokens)}"
        groups[key].append(p)
        meta[key] = (group, type_key, type_label, brand, tokens)

    heads_to_models(groups, meta, aliases)

    # Two groupings that end up with the same display name are the same
    # product described two ways ("Elyte Mini Driver" / "Elyte Mini Graphite
    # ... Mini Driver"): merge them so one model never has two pages.
    def _display_for(key):
        group, type_key, type_label, brand, tokens = meta[key]
        words = [brand] + _display_tokens(tokens, groups[key]) + [type_label]
        deduped = []
        for w in " ".join(words).split():
            if not deduped or deduped[-1].lower() != w.lower():
                deduped.append(w)
        return " ".join(deduped).strip()

    merged, merged_meta, displays = defaultdict(list), {}, {}
    for key in sorted(groups, key=lambda k: -len(groups[k])):
        display = _display_for(key)
        mkey = (_slugify(display.replace("+", " plus")), meta[key][1])
        merged[mkey].extend(groups[key])
        if mkey not in merged_meta:
            merged_meta[mkey] = meta[key]
            displays[mkey] = display

    # The same product under two names at different shops ("Phantom 3 Handheld" / "Phantom 3"), matched by hand in
    # data/model-aliases.json "merge" (27 Dec 2026). The old address redirects (price_pages.py).
    for old, new in load_merges().items():
        src = next((k for k in merged if k[0] == old), None)
        dst = next((k for k in merged if k[0] == new and (not src or k[1] == src[1])), None)
        if src and dst and src != dst:
            merged[dst].extend(merged.pop(src))

    models, review = [], []
    for mkey, listings in merged.items():
        group, type_key, type_label, brand, tokens = merged_meta[mkey]
        new = [p for p in listings if _is_new(p)]
        new_in_stock = [p for p in new if p.get("inStock", True)]
        used = [p for p in listings if not _is_new(p) and p.get("inStock", True)]
        if not new_in_stock:
            continue

        display = displays[mkey]
        slug = _slugify(display.replace("+", " plus"))

        # Golf balls compare fairly only per dozen. A listing that doesn't
        # state its pack size is taken as a dozen, unless that would make it
        # far dearer per dozen than the same ball in packs that do say (then
        # it's almost certainly a multi-dozen pack, and is left out).
        ball_ref = None
        if type_key == "ball":
            stated = [p["salePrice"] / n * 12 for p in new_in_stock
                      if (n := ball_pack_size(p["name"], assume_dozen=False))]
            ball_ref = statistics.median(stated) if stated else None

        def unit_price(p):
            if type_key == "ball":
                size = ball_pack_size(p["name"])
                if not size:
                    return None
                per = round(p["salePrice"] / size * 12, 2)
                if ball_ref and ball_pack_size(p["name"], assume_dozen=False) is None and per > ball_ref * 1.4:
                    return None
                return per
            return p["salePrice"]

        priced = [(unit_price(p), p) for p in new_in_stock]
        priced = [(u, p) for u, p in priced if u]
        if type_key == "ball" and len(priced) >= 3:
            med = statistics.median(u for u, _ in priced)
            odd = [p for u, p in priced if u < med * 0.6]
            if odd:
                review.append({"model": " ".join([brand] + tokens), "issue":
                               f"{len(odd)} ball listing(s) priced implausibly low per dozen; excluded until the pack size is confirmed",
                               "listings": len(odd)})
            priced = [(u, p) for u, p in priced if u >= med * 0.6]
        # A listing far below the rest of its model is almost always a feed
        # error or a different product sharing the name (e.g. £49.95 for a
        # £229 driver). Never let one become the headline price.
        if type_key != "ball" and len(priced) >= 3:
            med = statistics.median(u for u, _ in priced)
            odd = [p for u, p in priced if u < med * 0.4]
            if odd:
                review.append({"model": " ".join([brand] + tokens), "issue":
                               f"{len(odd)} listing(s) under 40% of the model's typical price; left out as a likely feed error",
                               "listings": len(odd)})
                priced = [(u, p) for u, p in priced if u >= med * 0.4]
        # A price that looks too good to be true is tested on the shop's own page (John, 28 Dec 2026: "let's test it.
        # If it is wrong, it can't be on the headline page"). Real ones lead as normal. Wrong or unreadable ones stay
        # listed on the page but can't be its headline price. If that would leave no price at all, nothing changes.
        held = [(u, p) for u, p in priced if too_good_untested(p)]
        if held and len(held) < len(priced):
            review.append({"model": " ".join([brand] + tokens), "issue":
                           f"{len(held)} price(s) that look too good to be true and didn't pass the check on the shop's page; not used as the headline price", "listings": len(held)})
            priced = [(u, p) for u, p in priced if not too_good_untested(p)]
        if not priced:
            continue
        min_price, cheapest = min(priced, key=lambda x: x[0])
        retailers = defaultdict(lambda: {"min": None, "count": 0})
        for u, p in priced:
            r = retailers[p["source"]]
            r["count"] += 1
            r["min"] = u if r["min"] is None else min(r["min"], u)

        if type_key == "ball":
            def per_dozen(p):
                if unit_price(p) is None:
                    return None
                size = ball_pack_size(p["name"])
                return 12 / size if size else None
            series, first_seen = _daily_series(new, history, today, per_dozen)
        else:
            keep = {id(p) for _, p in priced}
            dropped_ids = {id(p) for p in new_in_stock} - keep
            series, first_seen = _daily_series([p for p in new if id(p) not in dropped_ids], history, today)
        left = {f"{p.get('source', '')}|{p['name']}": p["gone"] for p in new if p.get("gone")}
        events = _events(series, first_seen, history, left) if series else []
        # Days since we first recorded a price: a listing leaving a shop doesn't shorten the time we've watched the model
        history_days = (today - series[0][0]).days + 1 if series else max(
            [(p.get("priceInsight") or {}).get("daysTracked") or 0 for p in new] or [0]
        )
        verdict = _verdict(series, events, cheapest["salePrice"], today) if series else None
        gate = _gate(group, new_in_stock, retailers, history_days, min_price)
        # One retailer far cheaper than the others usually means old or used
        # stock sold as "new", or a different product with the same name.
        # Hold the page back until someone has looked.
        mins = [r["min"] for r in retailers.values() if r["min"]]
        if len(mins) >= 2 and max(mins) / min(mins) > 2.5:
            gate["passes"] = False
            gate["reasons"].append("retailer prices differ by more than 2.5x: held back for review")
            review.append({"model": " ".join([brand] + tokens), "issue":
                           f"cheapest retailer £{min(mins):,.2f} vs dearest £{max(mins):,.2f}: check for used stock or a different product",
                           "listings": len(listings)})

        prices = [u for u, _ in priced]
        if not tokens:
            # e.g. "Ben Sayers Electric Trolley": no model name at all, so it
            # may lump different products together. Held back from pages.
            gate["passes"] = False
            gate["reasons"].append("no model name: held back for review")
            review.append({"model": display, "issue": "no model name: held back until an alias names it", "listings": len(listings)})
        elif len(prices) > 1 and max(prices) / min(prices) >= 3:
            review.append({
                "model": display,
                "issue": f"price spread £{min(prices):,.2f} to £{max(prices):,.2f}: may mix different products",
                "listings": len(listings),
            })

        rrp = max((p.get("retailPrice") or 0) for _, p in priced) or None
        jr_share = (sum(1 for _, p in priced if JUNIOR_LISTING_RX.search(p.get("name", "") + " " + p.get("id", "").replace("-", " ")))
                    / len(priced)) if priced else 0
        models.append({
            "slug": slug,
            "name": display,
            "brand": brand,
            "group": group,
            "type": type_key,
            "unit": "per dozen" if type_key == "ball" else None,
            "minPrice": min_price,
            "minRetailer": cheapest["source"],
            "maxPrice": max(prices),
            "rrp": rrp if rrp and rrp > min_price else None,
            "listingCount": len(new_in_stock),
            "retailers": {s: v for s, v in retailers.items()},
            "options": _options(new_in_stock, type_key),
            "verifiedDrops": sum(1 for p in new_in_stock if (p.get("priceInsight") or {}).get("verifiedDiscount")),
            "preowned": {"count": len(used), "min": min((p["salePrice"] for p in used), default=None)} if used else None,
            "used": _used_summary(used, type_key),
            "historyDays": history_days,
            "history": [[d.isoformat(), price] for i, (d, price, _) in enumerate(series)
                        if i == 0 or price != series[i - 1][1] or i == len(series) - 1],
            "low": min((p for _, p, _ in series), default=None),
            "high": max((p for _, p, _ in series), default=None),
            "events": events[-20:],
            "verdict": verdict,
            "gate": gate,
            "listingIds": [p["id"] for _, p in sorted(priced, key=lambda x: x[0])],
            "preownedIds": [p["id"] for p in sorted(used, key=lambda p: p["salePrice"])][:10],
            "_jr": jr_share,
        })

    # Two different models must never share a page address.
    # Hand-written name corrections from data/model-aliases.json ("names"),
    # for the few names the automatic grouping gets awkward ("Hy-Wood").
    fixes = load_name_fixes()
    for m in models:
        fix = fixes.get(m["slug"])
        if fix:
            m["name"] = fix
            m["slug"] = _slugify(fix.replace("+", " plus").replace("#", " "))

    # Junior clubs named as junior (23 Dec 2026, the catalogue audit): "junior" is dropped while grouping, so a
    # page of nothing but junior drivers was called "Golfway Champion Driver" and quoted as the cheapest adult
    # driver. A model whose listings are mostly (60%+) junior says so in its name and address, is flagged
    # junior, and stays out of the adult best-under-£X pages; its old address redirects (price_pages.py).
    for m in models:
        jr = m.pop("_jr", 0)
        if m["type"] in ("junior-set",):
            continue
        if jr >= 0.6:
            m["junior"] = True
            if not JUNIOR_LISTING_RX.search(m["name"]):
                words = m["name"].split()
                b = len(m["brand"].split()) if m.get("brand") and m["name"].lower().startswith(m["brand"].lower()) else 0
                label = CLUB_TYPE_LABEL.get(m["type"], "")
                if label and m["name"].endswith(label):
                    m["name"] = m["name"][: -len(label)].rstrip() + " Junior " + label
                else:
                    m["name"] = " ".join(words[:b] + ["Junior"] + words[b:])
                m["slug"] = _slugify(m["name"].replace("+", " plus").replace("#", " "))

    # Busiest model keeps the plain address; any other gets -2, -3...
    seen = Counter()
    for m in sorted(models, key=lambda m: -m["listingCount"]):
        seen[m["slug"]] += 1
        if seen[m["slug"]] > 1:
            m["slug"] = f"{m['slug']}-{seen[m['slug']]}"
    models.sort(key=lambda m: (not m["gate"]["passes"], m["group"], m["type"], m["name"]))
    return models, review


def save_models(models, review, category_changes, dropped, today_str):
    passing = [m for m in models if m["gate"]["passes"]]
    MODELS_FILE.write_text(json.dumps({
        "lastUpdated": today_str,
        "count": len(models),
        "passingCount": len(passing),
        "models": models,
    }, separators=(",", ":")))
    REVIEW_FILE.write_text(json.dumps({
        "lastUpdated": today_str,
        "uncertainGroupings": review[:200],
        "categoryFixes": category_changes,
        "droppedUnpriced": dropped,
    }, indent=1))
    by_type = Counter(m["type"] for m in passing)
    print(f"Models: {len(models)} grouped, {len(passing)} pass the page quality gate "
          f"({', '.join(f'{k} {v}' for k, v in sorted(by_type.items()))}).")
    print(f"Model review list: {len(review)} uncertain grouping(s), "
          f"{len(category_changes)} category fix(es), {len(dropped)} unpriced listing(s) dropped.")


def save_search_suggest(models, products, today_str):
    """A small list of model names for the search box's suggestions.

    Each entry is [name, type, listing count, search words]. The search
    words are only the words of the model name that appear in EVERY one of
    its listings' names, so clicking a suggestion always finds them on the
    shop page (which matches every word typed). Single irons are left out:
    they would bury the iron sets people actually search for."""
    names = {p["id"]: re.sub(r"[^a-z0-9.]+", " ", p["name"].lower()) for p in products}
    try:
        live_pages = json.loads((DATA_DIR / "price-pages.json").read_text()).get("mode") == "live"
    except (OSError, ValueError):
        live_pages = False
    rows = []
    for m in models:
        if not m.get("name") or m["type"] == "single-iron":
            continue
        listing_names = [names[i] for i in m.get("listingIds", []) if i in names]
        if not listing_names:
            continue
        words = []
        for w in re.sub(r"[^a-z0-9.]+", " ", m["name"].lower()).split():
            if w not in words and all((" " + w + " ") in (" " + n + " ") or w in n.split() for n in listing_names):
                words.append(w)
        if not words:
            continue
        q = " ".join(words)
        # Leave the search words out when they're just the name, to keep the file small.
        if q == " ".join(re.sub(r"[^a-z0-9.]+", " ", m["name"].lower()).split()):
            q = ""
        row = [m["name"], m["type"], m.get("listingCount", len(listing_names)), q]
        if live_pages and m["gate"]["passes"]:
            row.append(m["slug"])
        rows.append(row)
    rows.sort(key=lambda r: -r[2])
    SUGGEST_FILE.write_text(json.dumps({"lastUpdated": today_str, "m": rows}, separators=(",", ":")))
    print(f"Search suggestions: {len(rows)} model names.")


def _used_summary(used, type_key):
    """The used price guide on a model page: every used or ex-demo listing's
    price, and how many come in each hand, loft and flex."""
    import used_specs
    used = [p for p in used if p.get("salePrice") and not re.search(r"\bjunior\b", p.get("name", ""), re.I)]
    if not used:
        return None
    used = sorted(used, key=lambda p: p["salePrice"])
    prices = [round(p["salePrice"], 2) for p in used]
    counts = {"hand": {}, "loft": {}, "flex": {}, "grade": {}}
    items = []
    for p in used:
        sp = used_specs.specs(p["name"], type_key)
        items.append([round(p["salePrice"], 2), sp["hand"] or "", sp["loft"] or "", sp["flex"] or ""])
        for k in ("hand", "loft", "flex"):
            if sp[k]:
                counts[k][sp[k]] = counts[k].get(sp[k], 0) + 1
        g = used_specs.grade(p)
        counts["grade"][g] = counts["grade"].get(g, 0) + 1
    demo = [p["salePrice"] for p in used if used_specs.grade(p) == "Ex-demo"]
    return {"count": len(prices), "min": prices[0], "median": round(statistics.median(prices), 2), "max": prices[-1],
            "exdemo": min(demo) if demo else None, "items": items[:150], **counts}
