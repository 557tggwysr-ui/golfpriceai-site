"""Which "X vs Y" pages golfers are actually looking for (23 Dec 2026).

Our comparison pages rank better than any other kind we make, but compare_pages.plan() picks pairs by stock levels, never
by what people search. This reads the real searches ("ping g430 vs mizuno jpx 925 hot metal"), finds the two exact models
in our own data and, if no page answers it, puts the pair on a short list (data/agents/compare-wanted.json). The price
run then makes at most reach.json "compareFromSearches.perWeek" of them (3), so the site grows slowly (FINDABILITY.md).

A pair only qualifies if both models are the same kind of kit, new, in stock at 2+ shops with 21+ days of our own price
record: the same bar as every other comparison. The list holds model names only, never search numbers (public repo).
Search Console only shows searches for pages we already have, so reach.json also holds a queue of the classic questions
the planner can't pick by itself, because it never pairs two models from one brand: "generations" (last year's model,
then the new one: our price record answers "is the old one worth it?") and "classics" (Pro V1 v Pro V1x).
Called by agent_reach.py each morning. Try one: python scripts/compare_wanted.py "elyte vs qi35 driver"
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WANTED = ROOT / "data" / "agents" / "compare-wanted.json"
SPLIT = re.compile(r"\s+(?:vs?\.?|versus|or|compared (?:to|with)|against)\s+", re.I)
NOISE = set("golf ball balls club clubs set uk price prices review reviews which whats what is s better best the a an for new "
            "difference between compare comparison and cheaper cheapest buy 2024 2025 2026 2027 mm watch gps laser".split())
TYPE_WORDS = {"driver": "driver", "drivers": "driver", "irons": "irons", "iron": "irons", "putter": "putter", "putters": "putter",
              "wedge": "wedge", "wedges": "wedge", "hybrid": "hybrid", "hybrids": "hybrid", "fairway": "wood", "wood": "wood", "woods": "wood",
              "rangefinder": "rangefinder", "rangefinders": "rangefinder", "trolley": "electric-trolley", "bag": "bag"}
KINDS = {"driver", "irons", "ball", "putter", "wood", "wedge", "hybrid", "rangefinder", "gps-watch", "electric-trolley", "launch-monitor"}
ORDER = ["driver", "irons", "ball", "wood", "hybrid", "putter", "wedge", "gps-watch", "rangefinder", "electric-trolley", "launch-monitor"]
LADIES = re.compile(r"\b(ladies|lady|women'?s?|womens|female|junior|kids?)\b", re.I)


def words(s):
    return re.findall(r"[a-z0-9]+", s.lower().replace("'", ""))


def eligible(models):
    out = []
    for m in models:
        if (m.get("type") in KINDS and (m.get("gate") or {}).get("passes") and not m.get("junior") and not LADIES.search(m["name"])
                and len(m.get("retailers") or []) >= 2 and (m.get("historyDays") or 0) >= 21):
            out.append((m, set(words(m["name"])), "".join(words(m["name"]))))
    return out


def side(text, pool, brands):
    """[(extra words in the model's name, model)] whose name has every word of this side of the search."""
    ws = [w for w in words(text) if w not in NOISE and w not in TYPE_WORDS]
    if not [w for w in ws if w not in brands]:
        return []  # only a brand ("ping vs taylormade"): not a model
    hits = []
    for m, toks, joined in pool:
        if all(w in toks for w in ws) or (len("".join(ws)) >= 7 and "".join(ws) in joined):
            plain = [t for t in toks if t not in NOISE and t not in TYPE_WORDS]
            hits.append((len(plain) - len([w for w in ws if w in toks]), m))
    return hits


def match(query, pool, brands):
    """The two exact models a "vs" search means, or None if it isn't clear."""
    q = re.sub(r"[?,:]", " ", query)
    parts = SPLIT.split(q)
    if len(parts) != 2:
        return None
    a, b = side(parts[0], pool, brands), side(parts[1], pool, brands)
    kinds = {TYPE_WORDS[w] for w in words(q) if w in TYPE_WORDS} or ({"ball"} if re.search(r"\bballs?\b", q, re.I) else set())
    best = None
    for xa, ma in a:
        for xb, mb in b:
            if ma["slug"] == mb["slug"] or ma["type"] != mb["type"] or (kinds and ma["type"] not in kinds):
                continue
            rank = (xa + xb, ORDER.index(ma["type"]), -(ma.get("listingCount") or 0) - (mb.get("listingCount") or 0), ma["slug"], mb["slug"])
            if best is None or rank < best[0]:
                best = (rank, ma, mb)
    if not best or best[0][0] > 3:  # too many words we'd be guessing at
        return None
    ma, mb = best[1], best[2]
    if abs(ma["minPrice"] - mb["minPrice"]) / max(ma["minPrice"], mb["minPrice"]) > 0.6:
        return None
    return tuple(sorted((ma["slug"], mb["slug"]))), {m["slug"] for _, m in a}, {m["slug"] for _, m in b}


def find(queries, models, pairs):
    """Pairs to add, most searched first. queries: {search: impressions} (used only to order them, never saved)."""
    pool, brands = eligible(models), {w for m in models for w in words(m.get("brand") or "")}
    have, out = {tuple(sorted(p)) for p in pairs}, {}
    for q, imp in sorted(queries.items(), key=lambda kv: (-kv[1], kv[0])):
        if '"' in q or "site:" in q:
            continue
        r = match(q, pool, brands)
        if not r:
            continue
        pair, sa, sb = r
        # A page we already have answers it (Elyte v DS Adapt Max K answers "elyte vs ds adapt")
        if any((x in sa and y in sb) or (x in sb and y in sa) for x, y in have):
            continue
        out[pair] = out.get(pair, 0) + imp
    return [list(p) for p, _ in sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))]


def config():
    try:
        return json.loads((ROOT / "data" / "agents" / "reach.json").read_text(encoding="utf-8")).get("compareFromSearches") or {}
    except (OSError, ValueError):
        return {}


def load():
    try:
        return json.loads(WANTED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def update(queries):
    """The morning run: refresh the waiting list, keep the record of what was made and when."""
    models = json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]
    pairs = json.loads((ROOT / "data" / "compare-pages.json").read_text(encoding="utf-8")).get("pairs") or []
    waiting = find(queries, models, pairs)[:20]
    text = json.dumps({"about": "Comparisons golfers search for that we don't have yet, most wanted first (names only, no search numbers). "
                                "Written by scripts/compare_wanted.py; the price run makes a few a week.", "waiting": waiting}, indent=1) + "\n"
    if not WANTED.exists() or WANTED.read_text(encoding="utf-8") != text:
        WANTED.write_text(text, encoding="utf-8")
    print(f"comparisons wanted: {len(waiting)}")
    return waiting


def due(made, today, have=(), cfg=None, usable=None):
    """Pairs the price run may add now: searched-for pairs first, then new models against the one they replaced, then
    the classics. made: {"a|b": "YYYY-MM-DD"} for pages made this way; have: pairs that already have a page."""
    cfg = config() if cfg is None else cfg
    if not cfg.get("enabled"):
        return []
    recent = sum(1 for d in made.values() if date.fromisoformat(d) > today - timedelta(days=7))
    want, ready = load().get("waiting", []) + cfg.get("generations", []) + cfg.get("classics", []), []
    for p in want:
        p = tuple(sorted(p))
        if p not in ready and "|".join(p) not in made and p not in have and (usable is None or (usable(p[0]) and usable(p[1]))):
            ready.append(p)
    return ready[:max(0, int(cfg.get("perWeek", 2)) - recent)]


if __name__ == "__main__":
    ms = json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]
    print(match(" ".join(sys.argv[1:]), eligible(ms), {w for m in ms for w in words(m.get("brand") or "")}))
