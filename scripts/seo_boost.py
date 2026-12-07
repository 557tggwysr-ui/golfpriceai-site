"""Search boost (John, 7 Dec 2026): turn the search agent's report into links that lift pages.

The search agent (agent_search.py, weekly) lists pages that Google already shows for real searches but
on page two or at the bottom of page one (data/agents/seo-opportunities.json). Internal links from our
strongest page, the homepage, are the quickest lever we control. Every 6-hourly build, this picks the
best of those pages and shows them on the homepage as "Popular price checks", with each page's own
name as the link text, so the homepage keeps pointing at whatever is closest to a breakthrough.

Seasonal pages only count in their season (Black Friday in October and November, Boxing Day and the
January sales from 1 December to 15 January). The block sits between markers in index.html; the list
and the reasons go to data/agents/seo-boost.json. Writes nothing if the report is missing.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "data" / "agents" / "seo-opportunities.json"
OUT = ROOT / "data" / "agents" / "seo-boost.json"
HOME = ROOT / "index.html"
START, END = "<!--seo-boost:start-->", "<!--seo-boost:end-->"
MAX = 6


def in_season(page, today):
    md = (today.month, today.day)
    if page.startswith("/prices/black-friday/") or page.startswith("/prices/cyber-monday/"):
        return today.month in (10, 11)
    if page.startswith("/prices/boxing-day-sales/"):
        return md >= (12, 1) or md <= (1, 15)
    if page.startswith("/prices/christmas/"):
        return today.month in (11, 12) and md <= (12, 24)
    return True


def page_name(page):
    """The page's own name, from its title ("Titleist T250 Irons Price UK: from £1,179" -> "Titleist T250 Irons")."""
    f = ROOT / page.strip("/") / "index.html"
    try:
        t = re.search(r"<title>([^<]+)", f.read_text(encoding="utf-8")).group(1)
    except Exception:
        return None
    t = html.unescape(t).split(":")[0].split("|")[0].strip()
    t = re.sub(r"\s+(Price UK|Prices UK|UK)$", "", t)
    return t if 3 <= len(t) <= 60 else None


def build(today=None):
    today = today or date.today()
    try:
        rep = json.loads(REPORT.read_text(encoding="utf-8"))
    except Exception:
        return []
    picks, seen = [], set()
    md = (today.month, today.day)
    if md >= (12, 1) or md <= (1, 15):  # the sale hub needs links before Boxing Day to rank in time
        picks.append({"page": "/prices/boxing-day-sales/", "name": "Boxing Day & January sales", "query": "boxing day golf sales", "position": None})
        seen.add("/prices/boxing-day-sales/")
    for o in rep.get("opportunities", []):  # already ranked best first by the search agent
        page = o.get("page") or ""
        if o.get("type") not in ("page two", "missed clicks") or not page.startswith("/prices/") or page in seen:
            continue
        if not in_season(page, today):
            continue
        name = page_name(page)
        if not name:
            continue
        seen.add(page)
        picks.append({"page": page, "name": name, "query": o.get("query"), "position": o.get("position")})
        if len(picks) >= MAX:
            break
    if not picks:
        return []
    chips = "".join(f'<a class="hm-chip" href="{p["page"]}">{html.escape(p["name"])}</a>' for p in picks)
    block = (f'{START}\n  <section class="hm-sec" aria-labelledby="hm-popular"><h2 id="hm-popular">Popular price checks</h2>'
             f'<div class="hm-chips">{chips}</div></section>\n  {END}')
    s = HOME.read_text(encoding="utf-8")
    if START in s and END in s:
        s = re.sub(re.escape(START) + r".*?" + re.escape(END), block, s, flags=re.S)
    else:
        anchor = '<section class="hm-sec" id="alerts">'
        if anchor not in s:
            return []
        s = s.replace(anchor, block + "\n  " + anchor, 1)
    HOME.write_text(s, encoding="utf-8")
    OUT.write_text(json.dumps({"about": "Pages the homepage links to as 'Popular price checks': the search agent's best near-misses, refreshed every build.",
                               "updated": str(today), "pages": picks}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return picks


if __name__ == "__main__":
    for p in build():
        print(p["position"], p["page"], p["name"])
