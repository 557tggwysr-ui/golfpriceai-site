"""Google is hinting (John, 26 Dec 2026): topics Google already tries us out for, but far down (below 20th).

The weekly search report acts on searches where we rank 8th to 20th, and on ones that land on the homepage. Short
searches below 20th that land on any other page were ignored. This groups them by topic, so ten ways of typing one
thing count once, and says what to do with each: improve the page we have, point Google at a better page of ours, or
(only when nothing fits) think about a new page.

A report only. It changes no page and sits under its own "hints" key, so no agent acts on it by itself.
Two checks against false demand, because SEO tools that look up rankings also show up as views with no clicks:
UK searches only, and a topic seen almost entirely on desktop is marked "check first".
Public file: searches, pages and rough positions only. Views and clicks go to John by email.
"""
import glob
import html as H
import os
import re
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
BELOW, MIN_VIEWS, MIN_MOBILE, KEEP = 20, 20, 0.15, 15
FILLER = set("golf the a an of in on to and or with my is are best uk for price prices cheap cheapest buy deals deal sale sales "
             "online shop near me new review reviews clearance discount discounted inexpensive affordable how much cost costs what do does it".split())
SEASONAL = re.compile(r"\b(black friday|cyber monday|boxing day|advent|christmas|xmas|father'?s day|mother'?s day|valentine'?s?|easter)\b", re.I)
OURS = re.compile(r"golf\s*price\s*ai|golfpriceai", re.I)


def words(s):
    """The words that carry the topic, with plurals and years taken out."""
    out = set()
    for w in re.findall(r"[a-z0-9]+", s.lower()):
        if w in FILLER or re.fullmatch(r"20[2-3]\d", w):
            continue
        if re.search(r"(ch|sh|x|ss)es$", w):
            w = w[:-2]  # watches, brushes, boxes
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(w)
    return out


def same_topic(a, b):
    both = a & b
    if not both or {w for w in a if re.search(r"\d", w)} != {w for w in b if re.search(r"\d", w)}:
        return False  # a G430 and a G440 are different things
    return a == b or (len(both) >= 2 and len(both) / len(a | b) >= 0.6)


def our_pages(root=ROOT):
    """{address: topic words in its title and main heading}, for every page Google may show."""
    out = {}
    for f in glob.glob(os.path.join(root, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, root).replace(os.sep, "/")
        if rel.startswith((".", "node_modules/", "social/", "assets/")):
            continue
        s = open(f, encoding="utf-8", errors="replace").read(200000)
        if re.search(r'name="robots"\s+content="[^"]*noindex', s) or re.search(r'http-equiv="refresh"', s, re.I):
            continue
        t = re.search(r"(?is)<title[^>]*>(.*?)</title>", s)
        h = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", s)
        text = " ".join(re.sub(r"<[^>]+>", " ", H.unescape(m.group(1))) for m in (t, h) if m)
        out["/" + (rel[:-10] if rel.endswith("index.html") else rel)] = words(text)
    return out


def advice(topic, page, pages):
    """(what to do, the page to do it on). An existing page always comes before a new one."""
    if topic <= pages.get(page, set()):
        return "improve", page
    fits = sorted((len(w), p) for p, w in pages.items() if topic <= w)
    if fits:
        return "better page", fits[0][1]  # the shortest title is the page most squarely about it
    if len(topic & pages.get(page, set())) >= max(1, len(topic) - 1):
        return "improve", page
    return "maybe new", page


IDEA = {"improve": "Improve {p}: answer this search near the top, in plain words.",
        "better page": "We have a better page for this: {p}. Link to it from the page Google shows now ({now}).",
        "maybe new": "Nothing of ours answers this squarely. Check there's real demand, then add a section to {p} or build a page."}


def find(rows, devices, pages):
    """rows: Search Console [query, page] rows; devices: [query, device] rows. Returns (public list, private numbers)."""
    by_q = defaultdict(list)
    for r in rows:
        q, page = r["keys"]
        if not OURS.search(q):
            by_q[q].append((r["impressions"], r["clicks"], r["position"], re.sub(r"^https?://[^/]+", "", page) or "/"))
    mobile, seen = defaultdict(int), defaultdict(int)
    for r in devices or []:
        q, d = r["keys"]
        seen[q] += r["impressions"]
        mobile[q] += r["impressions"] if d.upper() in ("MOBILE", "TABLET") else 0
    topics = []
    for q, hits in sorted(by_q.items(), key=lambda kv: -sum(h[0] for h in kv[1])):
        views = sum(h[0] for h in hits)
        pos = sum(h[0] * h[2] for h in hits) / views if views else 0
        w = words(q)
        if pos <= BELOW or not w:
            continue
        t = next((t for t in topics if same_topic(w, t["words"])), None)
        if not t:
            t = {"words": w, "queries": [], "views": 0, "clicks": 0, "posw": 0.0, "pages": defaultdict(int), "mobile": 0, "seen": 0}
            topics.append(t)
        t["queries"].append(q)
        t["views"] += views
        t["clicks"] += sum(h[1] for h in hits)
        t["posw"] += pos * views
        t["mobile"] += mobile[q]
        t["seen"] += seen[q]
        for h in hits:
            t["pages"][h[3]] += h[0]
    # One page, one job: "golf gloves" and "mens golf gloves" are both fixed on the gloves page
    jobs = {}
    for t in sorted(topics, key=lambda t: -t["views"]):
        t["do"], t["target"] = advice(t["words"], max(t["pages"], key=t["pages"].get).split("#")[0].split("?")[0], pages)
        first = jobs.setdefault((t["do"] == "maybe new" and t["queries"][0], t["target"]), t)
        if first is not t:
            first["queries"] += t["queries"]
            for k in ("views", "clicks", "posw", "mobile", "seen"):
                first[k] += t[k]
            for pg, n in t["pages"].items():
                first["pages"][pg] += n
    out, private = [], []
    for t in sorted(jobs.values(), key=lambda t: -t["views"]):
        if t["views"] < MIN_VIEWS:
            continue
        now_page, do, target = max(t["pages"], key=t["pages"].get), t["do"], t["target"]
        torn = [pg for pg, n in sorted(t["pages"].items(), key=lambda kv: -kv[1]) if pg != now_page and n >= t["views"] * 0.2][:2]
        share = t["mobile"] / t["seen"] if t["seen"] else None
        h = {"topic": t["queries"][0], "alsoTyped": t["queries"][1:6], "waysTyped": len(t["queries"]),
             "position": round(t["posw"] / t["views"]), "googleShows": now_page, "do": do,
             "idea": IDEA[do].format(p=target, now=now_page),
             "demand": "check first" if share is not None and share < MIN_MOBILE else "looks like golfers"}
        if torn:
            h["alsoShows"] = torn
            h["idea"] += f" Google is torn between this and {' and '.join(torn)}: pick one main page and link the others to it."
        if SEASONAL.search(t["queries"][0]):
            h["season"] = True
        out.append(h)
        private.append((t["queries"][0], len(t["queries"]), h["position"], t["views"], t["clicks"], do, h["demand"], target))
    keep = sorted(range(len(out)), key=lambda i: (bool(out[i].get("season")), out[i]["demand"] == "check first", i))[:KEEP]
    return [out[i] for i in keep], [private[i] for i in keep]
