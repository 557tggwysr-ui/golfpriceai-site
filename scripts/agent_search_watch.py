"""Search watch: guards our place in Google and the AI answer engines, every 3 hours.

Why it exists (John, 10 Dec 2026): on 30 Nov Google stopped showing most of our pages
overnight and we only noticed ten days later. Two of our own faults made us easy to drop
(a sitemap that claimed ~2,400 pages changed every day, and a daily flood of the same pages
to Bing). This agent catches that kind of thing the day it happens, not a week later.

Every run (every 3 hours, plus the worker clock as a backup):
  1. Live site: robots.txt, the sitemaps, and a sample of key and random pages: they load,
     carry no stray noindex, point their canonical at themselves.
  2. Sitemap honesty: if more than a quarter of the sitemap claims to have changed on the
     newest day, the date bug is back.
  3. Google's own update list (status.search.google.com): emails when an update starts or
     ends, records a "before" baseline, and a week after it ends sends the before/after.
Once a day (first run after 07:00 UK):
  4. Search Console: impressions, clicks and pages shown, against the same weekday over
     the 4 weeks before. A fall of half or more = an alert; back above 80% = recovered.
     Plus Google's index verdict on the key pages and the sitemap's error count.
  5. AI apps: visits from ChatGPT and the other AI apps (counted by the alerts worker).
     Three days with none, when they usually send some = an alert.

Alerts go to John by email the run they're found (each one once, then again only if it
clears and comes back). Numbers only ever go by email. The public files hold no numbers:
  data/agents/search-watch.json        what happened, when, and the lessons (direction only)
  data/agents/search-watch-state.json  the agent's memory: open alerts, Google updates seen
The playbook it points to is .github/SEARCH-WATCH.md.
"""
import json
import os
import random
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import OUT, ROOT, SITE, bars, email_owner, http, now

LOG = OUT / "search-watch.json"
STATE = OUT / "search-watch-state.json"
UK = ZoneInfo("Europe/London")
UA = "Mozilla/5.0 (compatible; GolfPriceAI-SearchWatch/1.0; +https://golfpriceai.com/)"
KEY_PAGES = ["/", "/prices/", "/prices/golf-balls/", "/prices/golf-gloves/", "/prices/golf-gifts/",
             "/prices/drivers/", "/societies/", "/play/"]
PLAYBOOK = "https://github.com/557tggwysr-ui/golfpriceai-site/blob/main/.github/SEARCH-WATCH.md"


def jload(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def get(url, timeout=30):
    try:
        s, h, t = http(url, headers={"User-Agent": UA}, timeout=timeout)
        return s, t or ""
    except Exception as e:  # a failed fetch is itself a finding
        return 0, str(e)


# ---------------- 1 and 2: the live site ----------------

def sitemap_urls():
    """[(url, lastmod)] from the sitemap index and its children, plus problems found."""
    probs, out = [], []
    s, t = get(f"{SITE}/sitemap.xml")
    if s != 200:
        return [], [f"sitemap.xml didn't load (status {s})"]
    kids = re.findall(r"<loc>([^<]+)</loc>", t)
    if "<sitemapindex" not in t:
        kids = []
        out = re.findall(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]+)</lastmod>)?", t)
    for k in kids:
        s2, t2 = get(k, timeout=60)
        if s2 != 200:
            probs.append(f"{k.replace(SITE, '')} didn't load (status {s2})")
            continue
        out += re.findall(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]+)</lastmod>)?", t2)
    if not out:
        probs.append("the sitemap lists no pages")
    return out, probs


def page_problems(path, expect_index=True):
    s, t = get(SITE + path)
    if s != 200:
        return [f"{path} didn't load (status {s})"]
    p = []
    head = t[:6000]
    if expect_index and re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', head, re.I):
        p.append(f"{path} says noindex but should be in Google")
    can = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', head, re.I)
    if expect_index and can and can.group(1).rstrip("/") != (SITE + path).rstrip("/"):
        p.append(f"{path} points its canonical elsewhere ({can.group(1).replace(SITE, '')})")
    if expect_index and not can:
        p.append(f"{path} has no canonical link")
    if "<title>" not in head:
        p.append(f"{path} has no title")
    if len(t) < 8000:
        p.append(f"{path} is nearly empty")
    # The findability policy's quality gate (.github/FINDABILITY.md, 13 Dec 2026): a price page offered to Google
    # must carry its own data story, the paragraph no other page can say.
    if expect_index and "pp-chart-wrap" in t and "pp-story" not in t:
        p.append(f"{path} is in Google's view without its 'What our tracking shows' paragraph")
    if expect_index and path.startswith("/prices/used/") and "um-tiles" in t and "um-story" not in t:
        p.append(f"{path} is in Google's view without its 'What the data shows' paragraph")
    return p


def live_checks():
    probs, facts = [], {}
    s, robots = get(f"{SITE}/robots.txt")
    if s != 200:
        probs.append(f"robots.txt didn't load (status {s})")
    else:
        # a blanket block for everyone or for Google
        for block in re.split(r"\n(?=User-agent:)", robots, flags=re.I):
            agents = [a.strip().lower() for a in re.findall(r"User-agent:\s*(\S+)", block, re.I)]
            if any(a in ("*", "googlebot", "bingbot") for a in agents) and re.search(r"^Disallow:\s*/\s*$", block, re.I | re.M):
                probs.append(f"robots.txt blocks the whole site for {', '.join(agents)}")
        if "sitemap:" not in robots.lower():
            probs.append("robots.txt no longer names the sitemap")
    urls, sp = sitemap_urls()
    probs += sp
    if urls:
        dates = [d for _, d in urls if d]
        newest = max(dates) if dates else None
        share = sum(1 for d in dates if d == newest) / len(urls) if newest else 0
        facts["sitemapPages"] = len(urls)
        facts["sitemapNewestShare"] = round(share, 3)
    for path in KEY_PAGES:
        probs += page_problems(path)
    keep = jload(ROOT / "data" / "seo-keep.json", {}).get("keep", [])
    sample = random.Random(str(now().date())).sample(keep, min(4, len(keep)))
    for slug in sample:
        found = page_problems(f"/prices/{slug}/")
        # a product every shop has stopped selling says so and leaves Google on purpose (26 Dec 2026)
        if any("says noindex" in x for x in found) and "no longer stocked by the UK retailers" in get(f"{SITE}/prices/{slug}/")[1]:
            continue
        probs += found
    listed = [u.replace(SITE, "") for u, _ in urls if u.startswith(SITE)]
    for path in random.Random(str(now())).sample(listed, min(8, len(listed))):
        probs += [x.replace("should be in Google", "is in the sitemap") for x in page_problems(path)]
    return probs, facts


def scale_guard(state, count, today):
    """The findability policy's scale rule (.github/FINDABILITY.md): pages offered to Google grow steadily, never in
    a burst. Google's scaled content policy targets sites that add many template pages at once, so a jump of more
    than 10% (and over 75 pages) in a week is held up for a check before it's left to stand."""
    if not count:
        return []
    hist = state.setdefault("sitemapHistory", {})
    hist[str(today)] = count
    for d in sorted(hist)[:-30]:  # keep a month
        hist.pop(d, None)
    week = [v for d, v in hist.items() if (today - date.fromisoformat(d)).days <= 7 and d != str(today)]
    if not week:
        return []
    base = min(week)
    if count - base > max(75, 0.10 * base):
        return [("scale-" + str(today), f"Pages offered to Google jumped by {count - base} in a week",
                 "The findability policy allows steady growth only. Check what added them: every new page must pass the quality "
                 "gate (its own data story, 2+ shops, 30+ days of record). If they don't, noindex them today.")]
    return []


def cleared_today(today):
    """Listings that left their shops and were cleared from our pages today (scripts/departed.py). A big clear-out honestly
    changes a lot of pages at once: 24,657 went on 26 Dec 2026, and 59% of pages really were different."""
    try:
        return len(re.findall(rf'"goneMarked": ?"{today}"', (ROOT / "data" / "products.json").read_text(encoding="utf-8")))
    except OSError:
        return 0


def date_guard(state, share, count, today):
    """Is the sitemap calling unchanged pages new? A big shop sale can honestly move a quarter of the pages for a
    day (24 Dec 2026: a used-club shop cut hundreds of prices overnight), so one day over 25% is noted, not
    alarmed. The date bug looks different: over half the site at once, or over 25% three days running."""
    if share is None or (count or 0) <= 200:
        return []
    hist = state.setdefault("sitemapShare", {})
    hist[str(today)] = max(share, hist.get(str(today), 0))
    for k in sorted(hist)[:-14]:
        hist.pop(k)
    before = [hist.get(str(today - timedelta(days=i)), 0) for i in (1, 2)]
    if (share > 0.5 or (share > 0.25 and min(before) > 0.25)) and cleared_today(today) < 3000:
        return [("sitemap-dates", f"The sitemap calls {share:.0%} of pages new" + ("" if share > 0.5 else ", for the third day running"),
                 "That's more than real price changes explain, so the 'every page is new' date bug may be back, and Google "
                 "stops trusting a sitemap like that. A new shop joining also does it, honestly, for a day. If none has, look at "
                 "_facts_only (product pages) and page_fingerprint (the rest) in scripts/price_pages.py.")]
    return []


# ---------------- 3: Google's own update list ----------------

def google_updates(state):
    """Google's ranking updates: announced (heads-up), started, finished. Returns (alerts, events).
    A preannounced update (like the December 2026 core update) is listed with a begin date before it
    really starts, so "started" means an entry that isn't only the preannouncement."""
    s, t = get("https://status.search.google.com/incidents.json")
    if s != 200:
        return [], []
    try:
        incs = json.loads(t)
    except ValueError:
        return [], []
    seen = state.setdefault("updates", {})
    alerts, events = [], []
    today = str(now().date())
    for i in incs:
        iid, name = i.get("id"), (i.get("external_desc") or "Google update").strip()
        if not iid or (i.get("begin") or "")[:10] < "2026-11-01":
            continue
        ups = i.get("updates") or []
        pre = lambda u: re.search(r"preannounc|scheduled to be released|will (be )?(release|roll)", u.get("text") or "", re.I)
        started = [u for u in ups if not pre(u)]
        begin = min((u.get("when") or u.get("created") or "")[:10] for u in started) if started else None
        if begin == "":
            begin = (i.get("begin") or "")[:10]
        end = (i.get("end") or "")[:10] or None
        stage = "ended" if end else "started" if started else "announced"
        old = seen.get(iid) or {"name": name, "stage": None, "begin": None, "end": None, "review": None}
        seen[iid] = old
        if old["stage"] == stage:
            continue
        old.update(stage=stage, begin=begin or old.get("begin"), end=end)
        events.append({"date": today, "kind": "google-update", "text": f"{name}: {stage}"})
        if stage == "announced":
            alerts.append(("update-announced-" + iid, f"Google has announced the {name}",
                           "It hasn't started yet. Get big structural changes (templates, URL moves, noindex rules) merged "
                           "before it starts, or hold them until a week after it ends. The search watch emails when it starts."))
        elif stage == "started":
            alerts.append(("update-start-" + iid, f"Google has started the {name}",
                           "Freeze big site changes (templates, URL moves, mass noindex) until a week after it ends. Normal content, "
                           "prices and posts carry on. Expect day-to-day swings; the watch sends the before/after a week after it ends."))
        else:
            alerts.append(("update-end-" + iid, f"Google has finished the {name}",
                           f"The before/after comparison comes around {date.fromisoformat(end) + timedelta(days=9)}. "
                           "Until then, judge nothing from day-to-day swings."))
    return alerts, events


def update_reviews(state, daily):
    """A week after an update ends: the week after vs the week before it began (from Search Console)."""
    out = []
    byday = {r["keys"][0]: r for r in daily}
    for iid, u in state.get("updates", {}).items():
        if u.get("review") or not u.get("end") or not u.get("begin"):
            continue
        end, begin = date.fromisoformat(u["end"]), date.fromisoformat(u["begin"])
        if now().date() < end + timedelta(days=9):
            continue

        def week(start):
            rows = [byday.get(str(start + timedelta(days=k))) for k in range(7)]
            rows = [r for r in rows if r]
            return sum(r["impressions"] for r in rows), sum(r["clicks"] for r in rows), len(rows)
        bi, bc, bn = week(begin - timedelta(days=7))
        ai, ac, an = week(end + timedelta(days=1))
        if bn < 5 or an < 5:
            continue
        direction = "up" if ai > bi * 1.1 else "down" if ai < bi * 0.9 else "about the same"
        u["review"] = {"date": str(now().date()), "direction": direction}
        out.append((u["name"], bi, bc, ai, ac, direction))
    return out


# ---------------- 4: Search Console, once a day ----------------

def page_one_list():
    """Pages at positions 7-20 over the last 28 days with 5+ impressions, biggest first, each with its top searches."""
    s, bp = gsc_session()
    if not bp:
        return []
    base = bp[0]
    end = now().date() - timedelta(days=1)
    body = {"startDate": str(end - timedelta(days=27)), "endDate": str(end), "dataState": "all"}
    pages = s.post(base + "/searchAnalytics/query", json=dict(body, dimensions=["page"], rowLimit=500), timeout=90).json().get("rows", [])
    pq = s.post(base + "/searchAnalytics/query", json=dict(body, dimensions=["page", "query"], rowLimit=5000), timeout=90).json().get("rows", [])
    qs = defaultdict(list)
    for r in pq:
        qs[r["keys"][0]].append((r["keys"][1], int(r["impressions"]), round(r["position"], 1)))
    out = []
    for r in pages:
        if 7 <= r["position"] <= 20 and r["impressions"] >= 5:
            p = r["keys"][0].replace("https://golfpriceai.com", "")
            out.append((p, r["position"], int(r["impressions"]), int(r["clicks"]), sorted(qs[r["keys"][0]], key=lambda x: -x[1])))
    return sorted(out, key=lambda x: -x[2])


def gsc_session():
    raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON")
    if not raw:
        return None, None
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    s = AuthorizedSession(service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/webmasters.readonly"]))
    end = now().date() - timedelta(days=1)
    for prop in ("sc-domain:golfpriceai.com", "https://golfpriceai.com/"):
        base = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{prop.replace(':', '%3A').replace('/', '%2F')}"
        r = s.post(base + "/searchAnalytics/query", json={"startDate": str(end - timedelta(days=3)), "endDate": str(end),
                                                         "dimensions": ["date"]}, timeout=60)
        if r.status_code == 200:
            return s, (base, prop)
    return s, None


def gsc_daily(s, base):
    end = now().date() - timedelta(days=1)
    q = lambda body: s.post(base + "/searchAnalytics/query", json=body, timeout=90).json().get("rows", [])
    daily = q({"startDate": str(end - timedelta(days=70)), "endDate": str(end), "dimensions": ["date"], "dataState": "all"})
    pages = q({"startDate": str(end - timedelta(days=40)), "endDate": str(end), "dimensions": ["date", "page"],
               "rowLimit": 25000, "dataState": "all"})
    shown = defaultdict(int)
    for r in pages:
        shown[r["keys"][0]] += 1
    for r in daily:
        r["pages"] = shown.get(r["keys"][0], 0)
    return daily, pages


def search_alerts(daily):
    """The newest complete day against the same weekday over the 4 weeks before."""
    if len(daily) < 30:
        return [], None
    byday = {r["keys"][0]: r for r in daily}
    # Search Console's newest day is often half-filled: judge the day before it.
    day = date.fromisoformat(max(byday)) - timedelta(days=1)
    cur = byday.get(str(day))
    base = [byday.get(str(day - timedelta(days=7 * w))) for w in range(1, 5)]
    base = [b for b in base if b]
    if not cur or len(base) < 3:
        return [], None
    out, ratios = [], {}
    for k, label in (("impressions", "times Google showed us"), ("clicks", "clicks from Google"), ("pages", "pages Google showed")):
        avg = sum(b[k] for b in base) / len(base)
        ratios[k] = (cur[k], avg)
        if avg >= (10 if k != "clicks" else 4) and cur[k] < avg * 0.5:
            out.append((f"search-drop-{k}", f"Google search: {label} fell sharply on {day:%a %d %b}",
                        f"{cur[k]:.0f} against a usual {avg:.0f} for a {day:%A} (down {1 - cur[k] / avg:.0%})."))
    return out, (day, ratios)


def index_checks(s, base_prop):
    base, prop = base_prop
    probs = []
    for path in KEY_PAGES[:5]:
        r = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                   json={"inspectionUrl": SITE + path, "siteUrl": prop}, timeout=60)
        if not r.ok:
            continue
        ir = r.json().get("inspectionResult", {}).get("indexStatusResult", {})
        if ir.get("verdict") != "PASS":
            probs.append(f"Google says {path} is not indexed ({ir.get('coverageState', 'unknown')})")
        elif ir.get("googleCanonical") and ir.get("googleCanonical").rstrip("/") != (SITE + path).rstrip("/"):
            probs.append(f"Google picked a different main page for {path} ({ir['googleCanonical'].replace(SITE, '')})")
    r = s.get(base + "/sitemaps", timeout=60)
    if r.ok:
        for sm in r.json().get("sitemap", []):
            if int(sm.get("errors") or 0) > 0:
                probs.append(f"Search Console reports {sm['errors']} error(s) in {sm['path'].replace(SITE, '')}")
            last = (sm.get("lastDownloaded") or "")[:10]
            if last and last < str(now().date() - timedelta(days=10)):
                probs.append(f"Google hasn't read {sm['path'].replace(SITE, '')} since {last}")
    return probs


# ---------------- 5: AI apps ----------------

def ai_visits():
    secret = os.environ.get("ALERTS_SECRET")
    if not secret:
        return {}
    try:
        import alerts
        s, _, t = http(alerts.WORKER_URL + "/demand-counts", headers={"x-demand-key": alerts.sign(secret, "demand-counts")}, timeout=40)
        rows = json.loads(t).get("rows", []) if s == 200 else []
    except Exception as e:
        print("worker counts failed:", e)
        return {}
    out = defaultdict(lambda: defaultdict(int))
    for d, kind, key, n, _ in rows:
        if kind == "aisrc":
            out[d][key] += n
    return out


def ai_alerts(ai):
    if not ai:
        return []
    today = now().date()
    last3 = [sum(ai.get(str(today - timedelta(days=k)), {}).values()) for k in (1, 2, 3)]
    prior = [sum(ai.get(str(today - timedelta(days=k)), {}).values()) for k in range(4, 18)]
    avg = sum(prior) / len(prior) if prior else 0
    if avg >= 2 and sum(last3) == 0:
        return [("ai-quiet", "AI apps stopped sending visitors",
                 f"No visits from ChatGPT or the other AI apps for 3 days (usually about {avg:.0f} a day). "
                 "Check Bing Webmaster Tools (ChatGPT search reads Bing's index) and that IndexNow is still sending.")]
    return []


# ---------------- the run ----------------

def main():
    state = jload(STATE, {"open": {}, "updates": {}, "lastDaily": None})
    log = jload(LOG, {"about": "Search watch: what happened to our place in Google and the AI apps, and what we learned. "
                               "Direction only; the numbers go to John by email. Playbook: .github/SEARCH-WATCH.md",
                      "events": [], "lessons": []})
    alerts, events, digest = [], [], []
    uk = now().astimezone(UK)

    probs, facts = live_checks()
    for p in probs:
        alerts.append(("live-" + re.sub(r"[^a-z0-9]+", "-", p.lower())[:60], "Site check: " + p,
                       "Found on the live site just now. If a page shouldn't be like this, it's a fix today."))
    a, e = google_updates(state)
    alerts += a
    events += e
    alerts += scale_guard(state, facts.get("sitemapPages"), uk.date())

    alerts += date_guard(state, facts.get("sitemapNewestShare"), facts.get("sitemapPages"), uk.date())

    daily_due = state.get("lastDaily") != str(uk.date()) and uk.hour >= 7
    daily, ratios, reviews = [], None, []
    if daily_due:
        try:
            s, bp = gsc_session()
            if s and bp:
                daily, _pages = gsc_daily(s, bp[0])
                a, ratios = search_alerts(daily)
                alerts += a
                for p in index_checks(s, bp):
                    alerts.append(("index-" + re.sub(r"[^a-z0-9]+", "-", p.lower())[:60], "Google index: " + p,
                                   "From Search Console's own checks."))
                reviews = update_reviews(state, daily)
            elif s:
                alerts.append(("gsc-access", "Search watch can't read Search Console",
                               "The service account has lost access to the golfpriceai.com property."))
        except Exception as ex:
            print("search console part skipped:", ex)
        ai = ai_visits()
        alerts += ai_alerts(ai)
        state["lastDaily"] = str(uk.date())
    else:
        ai = {}

    # Alert once; again only after it has cleared. A cleared search drop is a recovery worth telling.
    open_ = state.setdefault("open", {})
    keys_now = {k for k, _, _ in alerts}
    new = [(k, t, b) for k, t, b in alerts if k not in open_]
    cleared = [k for k in list(open_) if k not in keys_now and (daily_due or not k.startswith(("search-", "index-", "ai-", "gsc-")))]
    for k, t, b in new:
        open_[k] = {"since": str(uk.date()), "title": re.sub(r"\d[\d,.]*%?", "N", t)}
        events.append({"date": str(uk.date()), "kind": "alert", "text": re.sub(r"\d[\d,.]*%?", "N", t)})
    recovered = []
    for k in cleared:
        if k.startswith("update-"):
            continue
        info = open_.pop(k)
        events.append({"date": str(uk.date()), "kind": "cleared", "text": info["title"] + f" (open since {info['since']})"})
        if k.startswith("search-drop"):
            recovered.append(info)
    for k in [k for k in open_ if k.startswith("update-")]:
        open_.pop(k)  # update notices are one-offs

    if new or recovered or reviews:
        html = "<p>The search watch found something. Plain English below; the playbook is <a href='%s'>here</a>.</p>" % PLAYBOOK
        if new:
            html += "<h3>Needs a look</h3>" + "".join(f"<p><b>{t}</b><br>{b}</p>" for _, t, b in new)
        if recovered:
            html += "<h3>Recovered</h3>" + "".join(f"<p>{i['title']} is back to normal (it started {i['since']}).</p>" for i in recovered)
        for name, bi, bc, ai_, ac, d in reviews:
            html += (f"<h3>{name}: the week after vs the week before</h3>"
                     + bars("Times Google showed us", [("Week before", bi), ("Week after", ai_)])
                     + bars("Clicks from Google", [("Week before", bc), ("Week after", ac)])
                     + f"<p>Overall: {d}.</p>")
        if ratios:
            day, r = ratios
            html += bars(f"Google search on {day:%a %d %b} vs a usual {day:%A}",
                         [(f"{k} (that day)", v[0]) for k, v in r.items()] + [(f"{k} (usual)", round(v[1])) for k, v in r.items()])
        subject = ("Search watch: " + new[0][1]) if new else ("Search watch: recovered" if recovered else "Search watch: update review")
        email_owner(subject[:120], html)
    # Monday: the page-one push list (John, 15 Dec 2026: "push to get onto page one"). Pages Google already shows at
    # positions 7-20, with the searches they're shown for: the Reach lead tunes up to 5 a week (REACH.md). Public file:
    # pages and searches only, no numbers; the figures go to John by email.
    if daily_due and uk.weekday() == 0:
        try:
            push = page_one_list()
        except Exception as e:  # never let it stop the watch
            print("page-one list skipped:", e)
            push = []
        if push:
            (ROOT / "data/agents/page-one.json").write_text(json.dumps({
                "about": "Pages Google shows at positions 7-20 (last 28 days), with the searches each is shown for. The Reach lead "
                         "tunes up to 5 a week: titles and the first two sentences in searchers' own words (data/search-titles.json), "
                         "one internal link from a strong page. No new pages. Measured the next Monday. No numbers here (public repo).",
                "updated": str(uk.date()),
                "pages": [{"page": p, "searches": [q for q, *_ in qs[:5]]} for p, _, _, _, qs in push]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            rows = "".join(f"<tr><td>{p}</td><td>{pos:.1f}</td><td>{imp}</td><td>{clk}</td><td>{', '.join(q for q, *_ in qs[:3])}</td></tr>"
                           for p, pos, imp, clk, qs in push[:15])
            email_owner("Search watch: this week's page-one push",
                        "<p>Pages Google already shows near page one (positions 7-20, last 28 days). The Reach lead tunes up to 5 this week.</p>"
                        f"<table><tr><th>Page</th><th>Position</th><th>Shown</th><th>Clicks</th><th>Searched as</th></tr>{rows}</table>")
    # Monday morning: a short all-clear with the 8-week picture, so silence never means "not running".
    if daily_due and uk.weekday() == 0 and daily:
        weeks = defaultdict(int)
        for r in daily:
            d = date.fromisoformat(r["keys"][0])
            weeks[str(d - timedelta(days=d.weekday()))] += r["impressions"]
        aiw = defaultdict(int)
        for d, v in (ai or {}).items():
            dd = date.fromisoformat(d)
            aiw[str(dd - timedelta(days=dd.weekday()))] += sum(v.values())
        email_owner("Search watch: weekly picture",
                    bars("Times Google showed us, by week", sorted(weeks.items())[-8:])
                    + (bars("Visits from AI apps, by week", sorted(aiw.items())[-8:]) if aiw else "")
                    + (f"<p>Open alerts: {len(open_)}.</p>" if open_ else "<p>No open alerts.</p>")
                    + f"<p>Sitemap honesty: {facts.get('sitemapNewestShare', 0):.0%} of pages claim the newest date (healthy is under 25%).</p>")

    log["events"] = (log.get("events", []) + events)[-200:]
    log["openAlerts"] = [v["title"] for v in open_.values()]
    log["lastRun"] = uk.strftime("%Y-%m-%d %H:%M")
    LOG.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"search watch: {len(alerts)} finding(s), {len(new)} new, {len(recovered)} recovered; daily part {'ran' if daily_due else 'not due'}")
    for k, t, _ in alerts:
        print(" -", re.sub(r"\d[\d,.]*%?", "N", t))  # the public log shows no numbers


if __name__ == "__main__":
    main()
