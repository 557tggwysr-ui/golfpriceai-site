"""Reach lead: the daily scoreboard and opportunity list (John, 1-2 Dec 2026).

John: "creating new opportunities to generate new leads, daily... like our lives depend on it" and
"it cannot jeopardise months of hard work. All suggestions must consider this deeply and be within the
scoring. However, it must deliver results."

This script is the cheap, deterministic half. Every morning it reads Google Search Console (the same
service account as the search engine) and writes data/agents/reach-report.json:
  * the scoreboard: direction only (up, flat, down). The repo is public, so positions, page-1 counts, clicks and
    impressions never go in it (John, 1 Jan 2027): they're in the Friday email, worked out fresh from Search Console;
  * a history of that scoreboard, so the weekly verdict can say what moved;
  * a ranked list of opportunities, each scored for reach, confidence and ease AND for risk. Anything
    that could get the site penalised scores 0, however promising (.github/REACH.md has the rubric).

The other half is the Reach lead itself, a Claude scheduled task (weekdays) that follows
.github/REACH.md: it takes the top of this list, builds at most data/agents/reach.json "dailyCap"
changes as ONE "Reach pack" pull request for John to merge, measures, and reports with charts.

Kill switch: data/agents/reach.json "enabled": false stops both halves.
"""
import json, re
import os
import sys
from collections import defaultdict
from datetime import timedelta
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import ROOT, OUT, SITE, save_report, email_owner, table, now
try:  # email charts arrive with the email-charts PR; harmless until then
    from agent_common import bars, trend
except ImportError:
    bars = trend = lambda *a, **k: ""

CONFIG = ROOT / "data" / "agents" / "reach.json"

# Risk rubric: 0 = safe and undoable, 10 = could get the site penalised. Score 0 at RISK_STOP or above.
RISK = {"markup": 1, "internal links": 1, "title": 2, "faq": 2, "page two": 2, "missed clicks": 2,
        "gap": 3, "data page": 3, "listing": 3, "press": 3, "new page": 4, "question": 2, "compare": 2}
# Long questions (8+ words: how people ask AI apps) and buyers comparing (John, 3 Dec 2026)
LONG_Q = re.compile(r"^(?:\S+\s+){5,}\S+$|^(?:how|what|which|where|when|why|is|are|can|should|do|does|whats)\b(?:\s+\S+){3,}$", re.I)
# 23 Dec 2026 (the SEO plan): 6+ words, or a 4+ word question, from 5 impressions. Google's December 2026 and
# January 2027 core updates are about longer, more complex questions, and at 8+ words and 15 impressions almost
# none of ours qualified. Each one is still answered on the page Google already shows, never a new page.
COMPARE = re.compile(r"\b(vs|versus|compare|compared|comparing|comparisons?|alternatives?|instead of|better than|difference between)\b", re.I)
RISK_STOP = 6


def config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {"enabled": True, "dailyCap": 3, "watch": []}


def gsc(days=7, end_lag=2):
    """Search Console rows (query, page) for the last `days` days, or None."""
    raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON")
    if not raw:
        return None
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    creds = service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    s = AuthorizedSession(creds)
    end = now().date() - timedelta(days=end_lag)
    start = end - timedelta(days=days - 1)
    for prop in ("sc-domain:golfpriceai.com", "https://golfpriceai.com/"):
        url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{prop.replace(':', '%3A').replace('/', '%2F')}/searchAnalytics/query"
        r = s.post(url, json={"startDate": str(start), "endDate": str(end), "dimensions": ["query", "page"], "rowLimit": 25000},
                   timeout=60)
        if r.status_code == 200:
            return r.json().get("rows", [])
    print("Search Console: no access")
    return None


def totals(days=7, end_lag=2):
    """(clicks, impressions) for everything. Google leaves rare searches out of any list of searches, so adding up
    the searches said "0 clicks" in a week that had some (1 Jan 2027). None without access."""
    raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON")
    if not raw:
        return None
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    s = AuthorizedSession(service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/webmasters.readonly"]))
    end = now().date() - timedelta(days=end_lag)
    for prop in ("sc-domain:golfpriceai.com", "https://golfpriceai.com/"):
        url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{prop.replace(':', '%3A').replace('/', '%2F')}/searchAnalytics/query"
        r = s.post(url, json={"startDate": str(end - timedelta(days=days - 1)), "endDate": str(end)}, timeout=60)
        if r.status_code == 200:
            row = (r.json().get("rows") or [{}])[0]
            return int(row.get("clicks", 0)), int(row.get("impressions", 0))
    return None


def pages_seen(days=90, end_lag=2):
    """Set of page URLs with any Google impression in the last `days` days, or None."""
    raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON")
    if not raw:
        return None
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    creds = service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    s = AuthorizedSession(creds)
    end = now().date() - timedelta(days=end_lag)
    start = end - timedelta(days=days - 1)
    for prop in ("sc-domain:golfpriceai.com", "https://golfpriceai.com/"):
        url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{prop.replace(':', '%3A').replace('/', '%2F')}/searchAnalytics/query"
        r = s.post(url, json={"startDate": str(start), "endDate": str(end), "dimensions": ["page"], "rowLimit": 25000}, timeout=60)
        if r.status_code == 200:
            return {row["keys"][0] for row in r.json().get("rows", []) if row.get("impressions", 0) > 0}
    return None


def index_check(old):
    """Idea index-check (7 Dec 2026), monthly: which price pages had no Google impressions at all in 90 days.
    The public file keeps page addresses only; how many goes to John by email. The weekly review proposes
    merges for near-duplicate variants; pages that earn visits are never touched."""
    month = now().strftime("%Y-%m")
    prev = old.get("indexCheck") or {}
    if prev.get("month") == month:
        return prev
    seen = pages_seen(90)
    if seen is None:
        return prev
    paths = {urlparse(u).path for u in seen}
    try:
        mods = json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))
        mods = mods.get("models", mods) if isinstance(mods, dict) else mods
    except Exception:
        return prev
    pages = sorted(f"/prices/{m['slug']}/" for m in mods if m.get("slug") and (ROOT / "prices" / m["slug"] / "index.html").exists())
    unseen = [p for p in pages if p not in paths]
    email_owner("GolfPrice AI · pages Google hasn't shown in 90 days",
                f"<h2>Monthly index check</h2><p>{len(unseen):,} of {len(pages):,} price pages had no Google impressions in 90 days.</p>")
    return {"month": month, "examples": unseen[:30]}


def by_query(rows):
    q = defaultdict(lambda: {"imp": 0, "clicks": 0, "posw": 0.0, "page": None, "best": 99})
    for r in rows or []:
        query, page = r["keys"]
        d = q[query]
        d["imp"] += r["impressions"]
        d["clicks"] += r["clicks"]
        d["posw"] += r["position"] * r["impressions"]
        if r["position"] < d["best"]:
            d["best"], d["page"] = r["position"], page.replace(SITE, "") or "/"
    for d in q.values():
        d["pos"] = d["posw"] / d["imp"] if d["imp"] else 99
    return q


def score(o):
    """Reach x confidence x ease (1-5 each), zero if the risk is too high."""
    risk = RISK.get(o["kind"], 5)
    if risk >= RISK_STOP:
        return risk, 0
    return risk, o["reach"] * o["confidence"] * o["ease"]


def opportunities(q, cfg, long_q=None):
    out = []
    for query, d in (long_q or {}).items():  # 90 days: long questions and comparisons are rarer
        pos, ctr = d["pos"], d["clicks"] / d["imp"] if d["imp"] else 0
        if d["imp"] >= 5 and ctr < 0.02 and pos <= 40 and LONG_Q.match(query):
            out.append({"kind": "question", "query": query, "page": d["page"],
                        "action": f"On {d['page']} (the page Google already shows), add '{query}' as a heading and answer it in the first two sentences with one real fact from our data.",
                        "reach": 3, "confidence": 3, "ease": 5})
        elif d["imp"] >= 10 and 4 <= pos <= 20 and COMPARE.search(query):
            out.append({"kind": "compare", "query": query, "page": d["page"],
                        "action": f"Buyers comparing: answer '{query}' honestly on {d['page']} (first heading = the question, ~100 words of real trade-offs from our price data, say when the other one wins).",
                        "reach": 4, "confidence": 3, "ease": 4})
    for query, d in q.items():
        if d["imp"] < 10:
            continue
        pos = d["pos"]
        if 4 <= pos <= 20:  # within reach of the top of page 1
            reach = 5 if pos <= 12 else 4 if pos <= 15 else 3
            out.append({"kind": "page two" if pos > 10 else "title", "query": query, "page": d["page"],
                        "action": f"Lift {d['page']} for '{query}': answer it in the title, first line and a heading, add a short FAQ and 2-3 internal links.",
                        "reach": reach, "confidence": 3 if pos <= 12 else 2, "ease": 4})
        elif pos < 4 and d["imp"] >= 50 and d["clicks"] / d["imp"] < 0.03:
            out.append({"kind": "missed clicks", "query": query, "page": d["page"],
                        "action": f"{d['page']} ranks top 3 for '{query}' but few click: rewrite its title and description to match the search.",
                        "reach": 4, "confidence": 3, "ease": 5})
    try:  # technical fixes from the weekly health check
        h = json.loads((OUT / "seo-health.json").read_text(encoding="utf-8"))
        n = len(h.get("structuredData") or [])
        if n:
            out.append({"kind": "markup", "query": None, "page": f"{n} price pages",
                        "action": f"Fix {n} structured-data warnings (seo-health.json): {h['structuredData'][0]['problem'][:80]}",
                        "reach": 3, "confidence": 4, "ease": 3})
    except Exception:
        pass
    for o in out:
        o["risk"], o["score"] = score(o)
    seen = {x.get("key") if isinstance(x, dict) else x for x in cfg.get("done", [])}
    out = [o for o in out if (o["query"] or o["page"]) not in seen]
    out.sort(key=lambda o: -o["score"])
    return out[:40]


def moved(pos, last):
    """Which way a watched search moved since last week, in a word (the position itself stays private)."""
    if pos is None:
        return "not shown" if last is None else "dropped out"
    if last is None:
        return "new"
    return "up" if pos < last - 0.5 else "down" if pos > last + 0.5 else "flat"


def listings_tally(cfg):
    """Links and listings (John, 3 Dec 2026): how many are live, submitted and waiting with John."""
    from collections import Counter
    c = Counter(x.get("status", "todo") for x in cfg.get("listings", []))
    return {"live": c["live"], "submitted": c["submitted"], "packsWithJohn": c["pack sent"], "todo": c["todo"]}


def main():
    cfg = config()
    if not cfg.get("enabled", True):
        print("Reach lead switched off (data/agents/reach.json)")
        return
    week = gsc(7)
    if week is None:
        save_report("reach-report.json", {"about": "Reach lead: waiting for Search Console access.", "scoreboard": None})
        return
    prev = gsc(7, end_lag=9)
    q, qp = by_query(week), by_query(prev)
    page1 = sorted(k for k, d in q.items() if d["pos"] <= 10 and d["imp"] >= 5)
    watch = cfg.get("watch", [])
    watched = [{"query": w, "position": round(q[w]["pos"], 1) if w in q else None,
                "lastWeek": round(qp[w]["pos"], 1) if w in qp else None, "page": q[w]["page"] if w in q else None} for w in watch]
    clicks, imp = sum(d["clicks"] for d in q.values()), sum(d["imp"] for d in q.values())
    pclicks, pimp = sum(d["clicks"] for d in qp.values()), sum(d["imp"] for d in qp.values())
    t, tp = totals(7), totals(7, end_lag=9)  # everything, not only the searches Google will name
    if t and tp:
        (clicks, imp), (pclicks, pimp) = t, tp
    direction = lambda a, b: "up" if a > b * 1.05 else "down" if a < b * 0.95 else "flat"
    try:
        old = json.loads((OUT / "reach-report.json").read_text(encoding="utf-8"))
    except Exception:
        old = {}
    today = str(now().date())
    on_page1 = lambda qq: sum(1 for d in qq.values() if d["pos"] <= 10 and d["imp"] >= 5)
    page1_dir = direction(len(page1), on_page1(qp))
    public = [{"query": w["query"], "page": w["page"], "moved": moved(w["position"], w["lastWeek"])} for w in watched]
    hist = [{k: h[k] for k in ("date", "page1", "clicks", "impressions") if isinstance(h.get(k), str)}
            for h in old.get("history", []) if h.get("date") != today][-89:]
    hist.append({"date": today, "page1": page1_dir, "clicks": direction(clicks, pclicks), "impressions": direction(imp, pimp)})
    q90 = by_query(gsc(90) or [])
    opps = opportunities(q, cfg, q90)
    try:  # "X vs Y" searches we have no page for: the price run makes a few a week
        import compare_wanted
        compare_wanted.update({k: d["imp"] for k, d in q90.items()})
    except Exception as e:
        print("comparison searches skipped:", e)
    try:
        idx = index_check(old)
    except Exception as e:
        print("index check skipped:", e)
        idx = old.get("indexCheck")
    save_report("reach-report.json", {
        "about": "Reach lead scoreboard (direction only: the numbers go to John by email) and its risk-scored opportunity list. See .github/REACH.md.",
        "window": "last 7 days, Search Console lags 2 days",
        "scoreboard": {"page1": page1_dir,
                       "clicks": direction(clicks, pclicks), "impressions": direction(imp, pimp), "watched": public,
                       "targets": cfg.get("targets", {}), "listings": listings_tally(cfg)},
        "history": hist,
        "opportunities": opps,
        "indexCheck": idx,
    })
    if now().weekday() == 4:  # Fridays: the week's private numbers
      weeks = [(str(now().date() - timedelta(days=2)), len(page1)), (str(now().date() - timedelta(days=9)), on_page1(qp))]
      for k in range(2, 10):  # the ten-week trend, read again from Search Console because nothing is kept in the public repo
          rows = gsc(7, end_lag=2 + 7 * k)
          if rows is None:
              break
          weeks.append((str(now().date() - timedelta(days=2 + 7 * k)), on_page1(by_query(rows))))
      email_owner("GolfPrice AI · reach scoreboard",
                  f"<h2>Google, last 7 days</h2><p>{clicks:,} clicks (last week {pclicks:,}) from {imp:,} impressions (last week {pimp:,}). "
                  f"{len(page1)} searches on page 1.</p>"
                  + trend("Searches on page 1 of Google", weeks[::-1], target=(cfg.get("targets") or {}).get("page1Searches"))
                  + bars("Watched searches: position (longer bar = nearer the top)", [(w["query"][:34], w["position"]) for w in watched if w.get("position")], lower_better=True)
                  + table([(w["query"], w["position"], w["lastWeek"]) for w in watched],
                                                                 ["Watched search", "Position", "Last week"]))
    print(f"reach: {len(opps)} opportunities")  # the log is public too


if __name__ == "__main__":
    main()
