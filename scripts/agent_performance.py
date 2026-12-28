"""Performance analyst: follows each price page from visit to buy click to sale,
spots pages that underperform, and runs one small, honest button-wording test
at a time.

Runs in the daily Fix pack (scripts/agent_fixes.py); the private email goes on
Mondays only.

Sources
  * Worker counts (/demand-counts, ALERTS_SECRET): unique daily visitors per
    price page ("view"), buy clicks ("out") and the button test ("ctaa"/"ctab").
    Buy-click counts never go into a public file.
  * Awin transactions (AWIN_API_TOKEN): js/site.js tags every Awin link with
    clickref=<page slug or site area>[~a|b][~s-<source>][~g-<game>], so each sale
    can be traced to the page or area (home, shop-drivers, play-wild-nine...), the
    button wording and the visit's source (email, ig, chatgpt...) it came from.
  * Search Console (GSC_SERVICE_ACCOUNT_JSON, optional): impressions and
    position per page, to tell "few visitors" apart from "visitors who don't click".

House rules this agent keeps
  * It never touches price ordering, prices, retailers shown or the cheapest
    pick. Only button wording, and only from the approved list below.
  * No urgency, scarcity or "was" wording, ever. The Editor checks every
    wording too.
  * Every change is a Fix pack item (data/experiments.json), approved by merge.

Outputs
  * data/agents/performance.json: page slugs and ideas only, no numbers.
  * data/experiments.json: the running button test (through the Fix pack).
  * Private email to the owner with the numbers.
"""
import json
import math
import os
import re
import sys
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import (DATA, models, save_report, email_owner, table, bars, now, http, pack_note)

PUB = os.environ.get("AWIN_PUBLISHER_ID", "2990893")
EXP = DATA / "experiments.json"
WINDOW = 28

# Honest button wordings. {price} is the live lowest price as already shown.
# Add new ones here; the Editor rejects anything with urgency or hype.
CTA_WORDINGS = [
    "Shop from {price}",
    "See it from {price}",
    "Buy from {price}",
    "Go to the shop: {price}",
    "View the {price} offer",
]
MIN_VIEWS_PER_ARM = 300   # unique daily visitors per wording before calling a winner
MIN_DAYS = 14
MAX_DAYS = 42


def worker_rows():
    secret = os.environ.get("ALERTS_SECRET")
    if not secret:
        print("(no ALERTS_SECRET: page counts skipped)")
        return []
    try:
        import alerts
        s, _, t = http(alerts.WORKER_URL + "/demand-counts", headers={"x-demand-key": alerts.sign(secret, "demand-counts")}, timeout=40)
        return json.loads(t).get("rows", []) if s == 200 else []
    except Exception as e:
        print("worker counts failed:", e)
        return []


AI_SOURCES = ("chatgpt", "perplexity", "gemini", "copilot", "claude", "bing.com/chat", "openai")


def ai_landing_pages():
    """Which pages AI apps send people to (the SEO plan, 23 Dec 2026: ChatGPT already sends more visitors than
    Google). GA4, last 28 days, consented visitors only, so it's a floor, not a total. Private email only."""
    prop, key = os.environ.get("GA4_PROPERTY_ID", "").strip(), os.environ.get("GA4_SA_KEY", "").strip()
    if not prop or not key:
        return None
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        cr = service_account.Credentials.from_service_account_info(json.loads(key), scopes=["https://www.googleapis.com/auth/analytics.readonly"])
        body = {"dateRanges": [{"startDate": "28daysAgo", "endDate": "yesterday"}],
                "dimensions": [{"name": "sessionSource"}, {"name": "landingPage"}],
                "metrics": [{"name": "sessions"}, {"name": "engagementRate"}], "limit": 2000}
        r = AuthorizedSession(cr).post(f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport", json=body, timeout=60)
        if r.status_code != 200:
            print("GA4 AI landing pages:", r.status_code, r.text[:200]); return None
        out = []
        for row in r.json().get("rows", []):
            src, page = (d["value"] for d in row["dimensionValues"])
            if any(a in src.lower() for a in AI_SOURCES):
                out.append((src, page, int(row["metricValues"][0]["value"]), f"{float(row['metricValues'][1]['value']):.0%}"))
        return sorted(out, key=lambda x: -x[2])
    except Exception as e:
        print("GA4 AI landing pages failed:", e)
        return None


def awin_sales(start, end):
    """Sales per clickref over the window. Returns {clickref: [sales, commission]} or None."""
    tok = os.environ.get("AWIN_API_TOKEN")
    if not tok:
        print("(no AWIN_API_TOKEN: sales by page skipped)")
        return None
    url = (f"https://api.awin.com/publishers/{PUB}/transactions/?startDate={start}T00:00:00"
           f"&endDate={end}T23:59:59&timezone=Europe/London&dateType=transaction")
    s, _, t = http(url, headers={"Authorization": "Bearer " + tok}, timeout=60)
    if s != 200:
        print("awin transactions:", s)
        return None
    out = defaultdict(lambda: [0, 0.0])
    SALE_ROWS.clear()
    try:
        for tr in json.loads(t):
            if (tr.get("commissionStatus") or "") == "declined":
                continue
            ref = ((tr.get("clickRefs") or {}).get("clickRef") or "").strip().lower()
            comm = float((tr.get("commissionAmount") or {}).get("amount") or 0)
            SALE_ROWS.append((ref, str(tr.get("transactionDate") or "")[:10], comm))
            if not ref:
                continue
            out[ref][0] += 1
            out[ref][1] += comm
    except ValueError:
        return None
    return out


SALE_ROWS = []  # every sale in the window: (clickref, date, commission), for the social report
SOCIAL = {"ig": "Instagram", "bsky": "Bluesky", "tt": "TikTok", "yt": "YouTube", "x": "X", "fb": "Facebook",
          "pin": "Pinterest", "wa": "WhatsApp", "social": "Social (platform not recorded)"}
HALO_DAYS = 7


def social_sales(today):
    """Which sales social media led to (John, 21 Dec 2026: "how many of our product sales featured in social posts,
    and can we track the success rate?"). Two kinds:
      * direct: the buyer arrived from a post (clickref ~s-<platform>, and ~p<code> for the post since 21 Dec)
      * featured: a sale of a product a post featured, within 7 days after it went out, from any source
        (people see a post and buy later through Google)
    Returns (by_platform, by_post rows, totals) for the private email; nothing public."""
    try:
        plan = json.loads((DATA / "agents" / "content-plan.json").read_text(encoding="utf-8"))["posts"]
    except (OSError, ValueError, KeyError):
        plan = []
    import agent_content as AC
    posted = [p for p in plan if (p.get("posted") or {}).get("instagram") or (p.get("posted") or {}).get("bluesky")]
    code_of = {AC.post_code(p["id"]): p for p in posted}
    by_plat, by_post = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: {"direct": 0, "featured": 0, "comm": 0.0})
    direct_n = featured_n = 0
    for ref, day, comm in SALE_ROWS:
        parts = ref.split("~") if ref else [""]
        page = parts[0]
        src = next((x[2:] for x in parts[1:] if x.startswith("s-")), "")
        code = next((x for x in parts[1:] if re.fullmatch(r"p\d{4}[a-z0-9]{0,4}", x)), "")
        if src in SOCIAL:
            by_plat[SOCIAL[src]][0] += 1
            by_plat[SOCIAL[src]][1] += comm
            direct_n += 1
            if code in code_of:
                by_post[code_of[code]["id"]]["direct"] += 1
                by_post[code_of[code]["id"]]["comm"] += comm
        if not day or not page:
            continue
        for p in posted:  # featured: the product page this sale came through was the one the post was about
            slug = AC._slug_of(p)
            if slug and slug == page:
                gap = (date.fromisoformat(day) - date.fromisoformat(p["date"])).days
                if 0 <= gap <= HALO_DAYS:
                    by_post[p["id"]]["featured"] += 1
                    if not (src in SOCIAL and code == AC.post_code(p["id"])):
                        by_post[p["id"]]["comm"] += comm
                    featured_n += 1
                    break
    rows = sorted(((pid, v["direct"], v["featured"], f"£{v['comm']:,.2f}") for pid, v in by_post.items()),
                  key=lambda r: -(r[1] + r[2]))
    return dict(by_plat), rows, {"sales": len(SALE_ROWS), "direct": direct_n, "featured": featured_n,
                                 "postsWithSales": len(rows), "posts": len(posted)}


def social_block(today, have_sales):
    """The private email's 'Sales from social' section, with charts."""
    if not have_sales:
        return "<h3>Sales from social</h3><p>Starts once AWIN_API_TOKEN is set.</p>"
    plat, rows, t = social_sales(today)
    pct = (t["direct"] / t["sales"]) if t["sales"] else 0
    return ("<h3>Sales from social</h3>"
            f"<p>{t['direct']} of {t['sales']} tracked sales ({pct:.0%}) came straight from social media. "
            f"{t['featured']} were of a product a post featured, within {HALO_DAYS} days of it. "
            f"{t['postsWithSales']} of {t['posts']} posts led to at least one sale. Posts are named in sales from 21 Dec 2026 "
            "(before that, only the platform, often just 'social').</p>"
            + bars("Sales straight from each platform", sorted(((k, v[0]) for k, v in plat.items()), key=lambda x: -x[1]))
            + bars("Sales per post (straight from it + featured product within 7 days)", [(r[0], r[1] + r[2]) for r in rows[:10]])
            + (table(rows[:20], ["Post", "Straight from the post", "Featured product, 7 days", "Commission"]) if rows else ""))


def gsc_pages():
    if not os.environ.get("GSC_SERVICE_ACCOUNT_JSON"):
        return {}
    try:
        import agent_search
        rows = agent_search.fetch_rows() or []
    except Exception as e:
        print("search console skipped:", e)
        return {}
    pages = defaultdict(lambda: [0, 0.0])
    for r in rows:
        page = r["keys"][1]
        if "/prices/" in page:
            slug = page.rstrip("/").rsplit("/", 1)[-1]
            pages[slug][0] += r["impressions"]
            pages[slug][1] += r["position"] * r["impressions"]
    return {k: (v[0], v[1] / v[0] if v[0] else 0) for k, v in pages.items()}


def z_test(c1, n1, c2, n2):
    """Two-proportion z score (b minus a)."""
    if not n1 or not n2:
        return 0.0
    p = (c1 + c2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) or 1e-9
    return (c2 / n2 - c1 / n1) / se


def load_exp():
    try:
        return json.loads(EXP.read_text(encoding="utf-8"))
    except Exception:
        return {"about": "Button-wording test run by the performance analyst. Wording only: prices and their order never change.",
                "cta": {"id": "", "default": "", "b": "", "started": ""}, "history": []}


def save_exp(d, note):
    EXP.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    pack_note("data/experiments.json", note)


def editor_ok(text):
    try:
        import agent_editor
        return not agent_editor.check_text(text, where="button wording")
    except Exception:
        return True


def run_test(cta_rows, today):
    """Start, keep or finish the one running button test. Returns a line for the email."""
    d = load_exp()
    t = d.setdefault("cta", {})
    current = t.get("default") or CTA_WORDINGS[0]
    if not t.get("b"):
        # Don't start a test that can't finish (ideas board, cta-test-pause, 28 Dec 2026): three split tests in five
        # weeks ended with no read because traffic is thin. Only start the next wording when the last test reached
        # its minimum views per wording; until then the current wording stays and the email says why.
        last = (d.get("history") or [{}])[-1]
        if last.get("a") and min(last.get("viewsA", 0), last.get("viewsB", 0)) < MIN_VIEWS_PER_ARM:
            return (f"Button test paused: the last one ended with fewer than {MIN_VIEWS_PER_ARM} views per wording, so a new one "
                    f"couldn't finish either. \"{current}\" stays. Restart by setting viewsA and viewsB on the last history entry.")
        tried = {w for h in d.get("history", []) for w in (h.get("a"), h.get("b"))} | {current}
        nxt = next((w for w in CTA_WORDINGS if w not in tried and editor_ok(w)), None)
        if not nxt:
            return "Button test: every approved wording has been tried; add new ones to CTA_WORDINGS to keep testing."
        t.update({"id": today.strftime("%Y%m%d"), "default": current, "b": nxt, "started": str(today)})
        save_exp(d, f"Start a button-wording test: half of visitors see \"{nxt}\" instead of \"{current}\". Prices and order unchanged.")
        return f"Button test proposed: \"{current}\" vs \"{nxt}\" (starts when you merge the Fix pack)."
    started = t.get("started") or str(today)
    va = sum(n for day, kind, key, n, _ in cta_rows if kind == "ctaa" and key == "views" and day >= started)
    vb = sum(n for day, kind, key, n, _ in cta_rows if kind == "ctab" and key == "views" and day >= started)
    ca = sum(n for day, kind, key, n, _ in cta_rows if kind == "ctaa" and key == "clicks" and day >= started)
    cb = sum(n for day, kind, key, n, _ in cta_rows if kind == "ctab" and key == "clicks" and day >= started)
    days = (today - date.fromisoformat(started)).days
    z = z_test(ca, va, cb, vb)
    line = (f"Button test since {started}: \"{t['default']}\" {ca}/{va} clicks, \"{t['b']}\" {cb}/{vb} clicks "
            f"(z = {z:+.2f}; 1.96 or more is a clear result).")
    enough = va >= MIN_VIEWS_PER_ARM and vb >= MIN_VIEWS_PER_ARM and days >= MIN_DAYS
    if (enough and abs(z) >= 1.96) or days >= MAX_DAYS:
        winner = t["b"] if z >= 1.96 else t["default"]
        d.setdefault("history", []).append({"id": t["id"], "a": t["default"], "b": t["b"], "winner": winner,
                                             "ended": str(today), "result": "clear" if abs(z) >= 1.96 else "no clear difference",
                                             # yes/no-sized counts aren't kept: only whether each wording reached the minimum
                                             "viewsA": MIN_VIEWS_PER_ARM if va >= MIN_VIEWS_PER_ARM else 0,
                                             "viewsB": MIN_VIEWS_PER_ARM if vb >= MIN_VIEWS_PER_ARM else 0})
        t.update({"default": winner, "b": "", "id": "", "started": ""})
        save_exp(d, f"Finish the button test: keep \"{winner}\" ({'clearly more buy clicks' if abs(z) >= 1.96 else 'no clear difference, keeping the current wording'}).")
        line += f" Finishing: keep \"{winner}\"."
    return line


IDEAS = DATA / "ideas.json"


def quick_alert_line(rows):
    """How the one-box price-alert sign-up is doing (since 24 Dec 2026), against how often each part was seen."""
    since = (load_exp().get("quickAlert") or {}).get("since")
    if not since:
        return ""
    c = defaultdict(int)
    for day, kind, key, n, _ in rows:
        if kind == "ngb" and day >= since:
            c[key] += n
    return (f"Price-alert sign-ups since {since}: by the price {c['quick-done']} of {c['quick-open']} who opened it; "
            f"back from a shop {c['back-done']} of {c['back-shown']} shown; bar {c['bar-done']} of {c['bar-shown']} shown; "
            f"form lower down {c['page-done']}.")


def run_nudge(rows, today):
    """Price-alert nudge test (ideas board "alert-signups"). Starts once John has approved the idea
    on the board; keeps the bar only if sign-ups clearly rise AND buy clicks don't clearly fall."""
    d = load_exp()
    t = d.setdefault("nudge", {})
    if d.get("quickAlert"):  # the bar test was replaced on 24 Dec 2026: just report
        return quick_alert_line(rows)
    try:
        board = json.loads(IDEAS.read_text(encoding="utf-8"))
        stage = next((i.get("stage") for i in board.get("ideas", []) if i.get("id") == "alert-signups"), "")
    except Exception:
        stage = ""
    if not t.get("on"):
        if stage in ("approved", "testing") and not t.get("id") and not t.get("keep"):
            t.update({"id": today.strftime("%Y%m%d"), "on": True, "started": str(today)})
            save_exp(d, "Start the price-alert nudge test: half of price-page visitors may see a small, dismissible "
                        "\"Not buying today?\" bar pointing to the page's price alert. Prices and order unchanged.")
            return "Alert nudge test proposed (starts when you merge the Fix pack)."
        return ""
    started = t.get("started") or str(today)
    c = defaultdict(int)
    for day, kind, key, n, _ in rows:
        if kind in ("nga", "ngb") and day >= started:
            c[(kind[-1], key)] += n
    va, vb = c[("a", "views")], c[("b", "views")]
    z_sign = z_test(c[("a", "signups")], va, c[("b", "signups")], vb)
    z_buy = z_test(c[("a", "clicks")], va, c[("b", "clicks")], vb)
    days = (today - date.fromisoformat(started)).days
    line = (f"Alert nudge since {started}: sign-ups {c[('a', 'signups')]}/{va} without the bar, {c[('b', 'signups')]}/{vb} with it "
            f"(z = {z_sign:+.2f}); buy clicks {c[('a', 'clicks')]}/{va} vs {c[('b', 'clicks')]}/{vb} (z = {z_buy:+.2f}).")
    enough = va >= MIN_VIEWS_PER_ARM and vb >= MIN_VIEWS_PER_ARM and days >= MIN_DAYS
    if (enough and (z_sign >= 1.96 or z_buy <= -1.96)) or days >= MAX_DAYS:
        keep = z_sign >= 1.96 and z_buy > -1.96
        d.setdefault("history", []).append({"id": "nudge-" + t["id"], "test": "alert nudge", "ended": str(today),
                                             "result": "kept: more sign-ups, buy clicks held" if keep else "removed: no clear gain, or buy clicks fell"})
        t.update({"on": False, "keep": keep, "ended": str(today)})
        save_exp(d, "Finish the alert nudge test: " + ("keep the bar for everyone (clearly more alert sign-ups, buy clicks held)."
                                                       if keep else "remove the bar (no clear gain in sign-ups, or fewer buy clicks)."))
        line += " Finishing: " + ("keep it." if keep else "remove it.")
    return line


def daily_totals(rows, kinds=("view", "out")):
    tot = defaultdict(lambda: defaultdict(int))
    for day, kind, key, n, _ in rows:
        if kind in kinds:
            tot[kind][day] += n
    return tot


def sudden_drops(rows, today):
    """Yesterday against the same weekday over the 4 weeks before: a fall of half or more is an alert, but only if
    yesterday is also under half of the 7 days before it. A big week (Black Friday) inflates the weekday average for a
    month: 16 Dec 2026 alerted at "down 72%" when it was the best Wednesday in three weeks."""
    tot = daily_totals(rows)
    y = today - timedelta(days=1)
    alerts = []
    for kind, label in (("view", "price-page visitors"), ("out", "buy clicks")):
        base = [tot[kind].get(str(y - timedelta(days=7 * w)), 0) for w in range(1, 5)]
        avg = sum(base) / 4
        week = sum(tot[kind].get(str(y - timedelta(days=d)), 0) for d in range(1, 8)) / 7
        now_n = tot[kind].get(str(y), 0)
        if avg >= 30 and now_n < avg * 0.5 and now_n < week * 0.5:
            alerts.append(f"{label} yesterday: {now_n} against a usual {avg:.0f} for a {y.strftime('%A')} "
                          f"(down {1 - now_n / avg:.0%}). Check the site loads, the latest Fix pack, prices and buy links.")
    return alerts


def measure_ideas(rows, today):
    """For every idea on the board that is testing, compare its metric since it started with the
    same number of days before. Ideas say what to count with "measure": {"kinds": [...], "keys": [prefixes]}
    (e.g. {"kinds": ["view"], "keys": ["occasions-"]}); otherwise site-wide visitors and buy clicks.
    Public output is direction only; the numbers go to John's email."""
    try:
        board = json.loads(IDEAS.read_text(encoding="utf-8"))
    except Exception:
        return [], []
    pub, priv = [], []
    for i in board.get("ideas", []):
        if i.get("stage") != "testing":
            continue
        started = next((h["date"] for h in reversed(i.get("history", [])) if h.get("stage") == "testing"), None)
        if not started:
            continue
        m = i.get("measure") or {"kinds": ["view", "out"], "keys": [""]}
        d0 = date.fromisoformat(started)
        span = max(1, min((today - d0).days, 60))
        before_from, after_to = d0 - timedelta(days=span), d0 + timedelta(days=span)
        for kind in m.get("kinds", []):
            b = a = 0
            for day, k, key, n, _ in rows:
                if k != kind or not any(key.startswith(x) for x in m.get("keys", [""])):
                    continue
                if str(before_from) <= day < started:
                    b += n
                elif started <= day < str(after_to):
                    a += n
            direction = "not enough data yet" if b + a < 40 else ("up" if a > b * 1.1 else "down" if a < b * 0.9 else "flat")
            done = (today - d0).days >= int(i.get("windowDays") or 14)
            pub.append({"id": i["id"], "count": kind, "direction": direction, "days": span, "windowEnded": done})
            priv.append((i.get("title", i["id"]), kind, b, a, direction, "yes" if done else "no"))
    return pub, priv


LAB = DATA / "games-lab.json"


def gh(method, path, body=None):
    """GitHub API (only inside GitHub Actions). Returns parsed JSON or None."""
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and tok and os.environ.get("GITHUB_ACTIONS") == "true"):
        print("(not in GitHub Actions: would", method, path, ")")
        return None
    s, _, t = http(f"https://api.github.com/repos/{repo}{path}", method=method, body=body,
                   headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    try:
        return json.loads(t) if 200 <= s < 300 and t else None
    except ValueError:
        return None


def _key():
    import hashlib
    return hashlib.sha256(("lab-scores|" + (os.environ.get("ALERTS_SECRET") or "")).encode()).digest()


def lab_scores(d):
    """Each judged beta's return rate, kept scrambled with ALERTS_SECRET so the public file holds no usage numbers."""
    import base64
    raw = d.get("_scores")
    if not raw or not os.environ.get("ALERTS_SECRET"):
        return {}
    try:
        b = base64.b64decode(raw)
        k = _key()
        return json.loads(bytes(x ^ k[i % len(k)] for i, x in enumerate(b)).decode())
    except Exception:
        return {}


def save_scores(d, scores):
    import base64
    if not os.environ.get("ALERTS_SECRET"):
        return
    b, k = json.dumps(scores).encode(), _key()
    d["_scores"] = base64.b64encode(bytes(x ^ k[i % len(k)] for i, x in enumerate(b))).decode()


def lab_weeks(lab_rows, slug, started, today):
    """Week-by-week player-days, returning player-days and buy clicks since the beta started."""
    out, d0 = [], date.fromisoformat(started)
    w = 0
    while d0 + timedelta(days=7 * w) <= today:
        a, b = str(d0 + timedelta(days=7 * w)), str(d0 + timedelta(days=7 * w + 6))
        sel = [(k, n) for day, k, key, n in lab_rows if key == slug and a <= day <= b]
        p, r, o = (sum(n for k, n in sel if k == kk) for kk in ("gplay", "lret", "gout"))
        out.append((f"Week {w + 1} ({a[5:]})", p, r, f"{r / p:.0%}" if p else "-", o))
        w += 1
    return out


UFO_STEPS = [("step-ufos-first", "took a shot"), ("step-ufos-done", "finished a round"), ("step-ufos-again", "played a second")] + [
    (f"step-ufos-course-{n}", f"beat course {n}") for n in range(1, 10)]


def run_lab(lab_rows, today):
    """Judge each running lab beta. A pass goes into the Fix pack. A beta that misses its pass mark is NEVER
    retired automatically: John gets the data by email and decides in a GitHub issue (retire it, or give it
    4 more weeks), and only then is his choice put into the Fix pack."""
    try:
        d = json.loads(LAB.read_text(encoding="utf-8"))
    except Exception:
        return []
    lines, changed = [], []
    scores = lab_scores(d)  # {slug: return rate} for every beta judged so far (private)
    issues = gh("GET", "/issues?state=open&labels=games-lab&per_page=30") or []
    for g in d.get("games", []):
        if g.get("status") != "running" and not (g.get("status") == "queued" and str(g.get("opens") or "9") <= str(today)):  # a queued game with an "opens" date starts itself
            continue
        name, slug, started = g.get("name", g["slug"]), "lab-" + g["slug"], g.get("started") or g.get("opens") or str(today)
        play = sum(n for day, k, key, n in lab_rows if key == slug and k == "gplay" and day >= started)
        ret = sum(n for day, k, key, n in lab_rows if key == slug and k == "lret" and day >= started)
        out = sum(n for day, k, key, n in lab_rows if key == slug and k == "gout" and day >= started)
        mark = g.get("passMark") or {}
        need, want_ret, want_out = mark.get("minPlayers", 50), mark.get("returnRate", 0.15), mark.get("buyClickRate", 0)
        days = (today - date.fromisoformat(started)).days
        rate, orate = (ret / play if play else 0), (out / play if play else 0)
        lines.append(f"{name}: day {days}, {play} player-days, return rate {rate:.0%} (pass {want_ret:.0%}), "
                     f"buy clicks per player-day {orate:.1%}.")
        issue = next((i for i in issues if f"({g['slug']})" in i.get("title", "")), None)

        # 1) John has an open decision: act on his tick (unless that choice is already live)
        if issue and g.get("extendedUntil") and str(today) < g["extendedUntil"]:
            continue  # extension applied; the issue is closed below
        if issue:
            first = not issue.get("comments")
            body = issue.get("body") or ""
            retire = re.search(r"- \[[xX]\] Retire it", body)
            extend = re.search(r"- \[[xX]\] Give it 4 more weeks", body)
            if retire:
                g.update({"status": "retired", "decided": str(today), "verdict": "Retired by John after reviewing its results."})
                changed.append(f"Games lab: retire {name} (your choice in issue #{issue['number']}).")
                if first:
                    gh("POST", f"/issues/{issue['number']}/comments", {"body": "Got it: retiring it is in today's Fix pack. Merge it to apply."})
                lines[-1] += " You chose: retire (in today's Fix pack)."
            elif extend:
                until = str(today + timedelta(days=28))
                g.update({"extendedUntil": until})
                changed.append(f"Games lab: {name} gets 4 more weeks, until {until} (your choice in issue #{issue['number']}).")
                if first:
                    gh("POST", f"/issues/{issue['number']}/comments", {"body": f"Got it: 4 more weeks, until {until}, is in today's Fix pack. Merge it to apply."})
                lines[-1] += f" You chose: 4 more weeks (until {until})."
            else:
                lines[-1] += f" Waiting for your decision (issue #{issue['number']}). It keeps running meanwhile."
            continue

        # 2) the extension John approved has been applied: close its issue and wait for the new date
        if g.get("extendedUntil") and str(today) < g["extendedUntil"]:
            continue

        # 3) judge it
        ready = (days >= 28 and play >= need) or days >= 56 or (g.get("extendedUntil") and str(today) >= g["extendedUntil"])
        if not ready:
            continue
        # Rule (John, 19 Nov): each beta must beat the best one before it, not just the pass mark.
        others = {k: v for k, v in scores.items() if k != g["slug"]}
        best_before = max(others.values()) if others else 0
        if play >= need:
            scores[g["slug"]] = round(rate, 4)
            g["beatBest"] = rate >= best_before
            g["rankSoFar"] = 1 + sum(1 for v in others.values() if v > rate)
            g["rankOf"] = len(others) + 1
            changed.append(f"Games lab: {name} ranks {g['rankSoFar']} of {g['rankOf']} betas so far"
                           + (" (a new best)." if g["beatBest"] and others else "."))
        if play >= need and rate >= want_ret and orate >= want_out and rate >= best_before:
            g.update({"status": "passed", "decided": str(today),
                      "verdict": "Players came back often enough, and more than for any beta before it: ready to graduate."})
            changed.append(f"Games lab: {name} passed its pass mark and beat every beta before it; ready to graduate.")
            lines[-1] += " Verdict: passed (a new best)."
            save_scores(d, scores)
            continue
        if play >= need and rate >= want_ret and rate < best_before:
            lines[-1] += f" Met its pass mark but didn't beat the best beta so far ({best_before:.0%})."
        why = (f"only {play} player-days in {days} days (it needs {need})" if play < need else
               f"players came back on {rate:.0%} of play days (pass mark {want_ret:.0%}; best beta so far {best_before:.0%})")
        weeks = lab_weeks(lab_rows, slug, started, today)
        fixes = g.get("changes") or []
        email_owner(f"GolfPrice AI · Games lab: your decision on {name}",
                    f"<h2>{name} hasn't beaten the bar yet</h2><p>In beta since {started} ({days} days): {why}. "
                    f"Buy clicks per play day: {orate:.1%}.</p><p><b>Recommendation:</b> "
                    + ("retire it and try the next idea." if play >= need else
                       "it hasn't had enough players to judge fairly. Share golfpriceai.com/play/lab/ with a golf group and give it 4 more weeks.")
                    + "</p><h3>Week by week</h3>" + table(weeks, ["Week", "Player-days", "Came back", "Return rate", "Buy clicks"])
                    + "<h3>Improvements made during the beta</h3>"
                    + ("<ul>" + "".join(f"<li>{c.get('date', '')}: {c.get('what', '')}</li>" for c in fixes) + "</ul>" if fixes else "<p>None yet.</p>")
                    + f"<p>Why we tried it: {g.get('why', '')}</p><p>Decide in the GitHub issue \"Games lab decision: {name}\". "
                      "Nothing is retired until you tick a box; it keeps running meanwhile.</p>")
        gh("POST", "/labels", {"name": "games-lab", "color": "1d76db", "description": "Games lab decisions for John"})
        gh("POST", "/issues", {"title": f"Games lab decision: {name} ({g['slug']})", "labels": ["games-lab"],
                               "body": f"**{name}** has been in beta since {started} and hasn't cleared the bar yet (its pass mark, and beating the best beta before it). "
                                       "The numbers, week by week, and the improvements made are in your email "
                                       "(\"Games lab: your decision\").\n\nTick ONE, and the next daily run puts it in the Fix pack for you to merge:\n\n"
                                       "- [ ] Retire it\n- [ ] Give it 4 more weeks\n\n"
                                       "_Until you decide, it keeps running. Nothing is retired without your tick._"})
        lines[-1] += " Didn't clear the bar: emailed you the data; waiting for your decision."
    # close decision issues whose choice is now live
    for i in issues:
        m = re.search(r"\(([a-z0-9-]+)\)$", i.get("title", ""))
        g = next((x for x in d.get("games", []) if m and x["slug"] == m.group(1)), None)
        if g and (g.get("status") == "retired" or (g.get("extendedUntil") and str(today) < g["extendedUntil"])) \
                and not any(g.get("name", "") in c for c in changed):
            gh("PATCH", f"/issues/{i['number']}", {"state": "closed"})
    if changed:
        save_scores(d, scores)
        LAB.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        pack_note("data/games-lab.json", " ".join(changed))
    return lines


def ai_landing_block():
    rows = ai_landing_pages()
    if rows is None:
        return "<p>(Pages AI apps send people to: needs GA4_PROPERTY_ID and GA4_SA_KEY in the Fix pack workflow.)</p>"
    if not rows:
        return "<p>No AI-app landings in Google Analytics in the last 28 days.</p>"
    return ("<h3>Pages AI apps send people to (GA4, 28 days, consented visitors only)</h3>"
            "<p>These are the pages AI answers quote. Keep their first paragraph current and specific, and link from them to the guide.</p>"
            + table(rows[:25], ["AI app", "Landing page", "Sessions", "Engaged"]))


def main():
    today = now().date()
    start = today - timedelta(days=WINDOW)
    rows = worker_rows()
    names = {m["slug"]: m["name"] for m in models()}
    view, out = defaultdict(int), defaultdict(int)
    cta_rows, game_rows = [], []
    steps = defaultdict(int)
    ai_apps = defaultdict(int)  # visits sent by each AI app (ChatGPT, Perplexity, Claude...)
    screens = defaultdict(int)  # visits by screen shape (phone, unfolded, tablet, desktop)
    lab_rows = [(d, k, key, n) for d, k, key, n, _ in rows if k in ("gplay", "lret", "gout") and key.startswith("lab-")]
    for day, kind, key, n, s in rows:
        if day < str(start):
            continue
        if kind == "view":
            view[key] += n
        elif kind == "out":
            out[key] += n
        elif kind in ("ctaa", "ctab"):
            cta_rows.append((day, kind, key, n, s))
        if kind == "aisrc":
            ai_apps[key] += n
        if kind == "scr":
            screens[key] += n
        if key.startswith("step-"):
            steps[key] += n  # first-visit steps in lab games: a funnel, not a game
        elif kind in ("gplay", "gview", "gout", "lret"):
            game_rows.append((day, kind, key, n))
    sales_ref = awin_sales(start, today)
    sales = defaultdict(lambda: [0, 0.0])
    game_sales = defaultdict(lambda: [0, 0.0])
    for ref, (n, c) in (sales_ref or {}).items():
        parts = ref.split("~")
        slug = parts[0]
        sales[slug][0] += n
        sales[slug][1] += c
        for part in parts[1:]:
            if part.startswith("g-"):
                game_sales[part[2:]][0] += n
                game_sales[part[2:]][1] += c
    gsc = gsc_pages()

    tot_v, tot_o = sum(view.values()), sum(out.values())
    site_rate = tot_o / tot_v if tot_v else 0
    tot_sales = sum(v[0] for v in sales.values())
    site_conv = tot_sales / tot_o if tot_o else 0  # sales per buy click, site-wide
    ideas, priv = [], []
    for slug in sorted(set(view) | set(out) | set(sales), key=lambda s: -view.get(s, 0)):
        v, o = view.get(slug, 0), out.get(slug, 0)
        sn, comm = sales.get(slug, [0, 0.0])
        rate = o / v if v else 0
        name = names.get(slug, slug)
        idea = None
        if v >= 30 and site_rate and rate < site_rate * 0.5:
            idea = ("few buy clicks", f"Visitors to {name} rarely click through. Check the lowest price is in stock and current, "
                                      "the photo is the right product, and the buy button shows without scrolling on a phone.")
        elif sales_ref is not None and sn == 0 and o >= 20 and o * site_conv >= 3:  # 3+ sales expected, none came
            idea = ("clicks, no sales", f"{name} sends buyers to the shop but none buy. Check the shop page matches (size, "
                                       "condition, price) and that the retailer's programme is live.")
        if idea:
            ideas.append({"type": idea[0], "page": f"/prices/{slug}/", "idea": idea[1]})
        priv.append((name, v, o, f"{rate:.0%}" if v else "-", sn, f"£{comm:,.2f}"))
    # Pages Google shows a lot but that get few visitors: a title or position job for the search engine.
    for slug, (imp, pos) in sorted(gsc.items(), key=lambda x: -x[1][0])[:200]:
        if imp >= 300 and view.get(slug, 0) < imp * 0.01:
            ideas.append({"type": "seen, not visited", "page": f"/prices/{slug}/",
                          "idea": f"Google shows {names.get(slug, slug)} often (around position {round(pos)}) but few people visit: sharpen the title and description."})

    test_line = run_test(cta_rows, today) if rows else "Button test: waiting for page counts (ALERTS_SECRET)."
    games = defaultdict(lambda: {"gplay": 0, "gview": 0, "gout": 0, "lret": 0})
    for day, kind, key, n in game_rows:
        games[key][kind] += n
    game_tab = sorted(((g, v["gplay"], v["gview"], v["gout"], game_sales.get(g, [0, 0.0])[0], f"£{game_sales.get(g, [0, 0.0])[1]:,.2f}")
                       for g, v in games.items()), key=lambda r: (-r[3], -r[1]))
    lab_lines = run_lab(lab_rows, today) if rows else []
    if steps:
        lab_lines.append("Golf Vs UFOs, how far new players get (each counted once): " + ", ".join(
            f"{label} {steps[k]}" for k, label in UFO_STEPS if steps.get(k)) + ".")
    nudge_line = run_nudge(rows, today) if rows else ""
    drops = sudden_drops(rows, today) if rows else []
    ideas_pub, ideas_priv = measure_ideas(rows, today) if rows else ([], [])
    if drops:
        email_owner("GolfPrice AI · sudden drop: needs a look today",
                    "<h2>Something fell sharply yesterday</h2><ul>" + "".join(f"<li>{x}</li>" for x in drops) + "</ul>"
                    "<p>Usual causes: a page or the site not loading, a Fix pack that changed something, a feed that "
                    "failed, or a lost Google ranking. The watchdog and revenue guardian emails may say more.</p>")
    save_report("performance.json", {
        "about": "Performance analyst: pages that could work harder for golfers, ideas only. Never changes prices or their order.",
        "window": f"last {WINDOW} days", "ideas": ideas[:60],
        "counts": {k: sum(1 for i in ideas if i["type"] == k) for k in ("few buy clicks", "clicks, no sales", "seen, not visited")},
        "tracking": "on" if rows else "waiting",
        "gamesBySales": [r[0] for r in game_tab if r[3] or r[4]][:12],
        "aiAppsByVisits": [a for a, _ in sorted(ai_apps.items(), key=lambda x: -x[1])],
        # screen shapes, order and share only (ideas board "foldables": is the unfolded layout worth more work?)
        "screensByVisits": [{"shape": k, "share": round(v / max(1, sum(c for kk, c in screens.items() if kk != "unfold")) * 100, 1)}
                            for k, v in sorted(screens.items(), key=lambda x: -x[1])],
        "ideasMeasured": ideas_pub,
        "topPages": [f"/prices/{k}/" for k, _ in sorted(view.items(), key=lambda x: -x[1])[:10]],  # order only, for the mystery shopper's phone check
        "suddenDrop": bool(drops),
    })
    if today.weekday() == 0 or os.environ.get("PERF_EMAIL") == "1":
        sales_note = "" if sales_ref is not None else "<p>(Sales by page start once AWIN_API_TOKEN is set and the new site.js is live.)</p>"
        email_owner("GolfPrice AI · performance report",
                    f"<h2>Price pages, last {WINDOW} days</h2>"
                    f"<p>{tot_v:,} page visits, {tot_o:,} buy clicks ({site_rate:.1%}), {tot_sales:,} tracked sales.</p>{sales_note}"
                    f"<p>{test_line}</p>" + (f"<p>{nudge_line}</p>" if nudge_line else "")
                    + ("<h3>Ideas being tested (before vs since)</h3>" + table(ideas_priv, ["Idea", "Count", "Before", "Since", "Direction", "Window ended"]) if ideas_priv else "")
                    + bars("Buy clicks by page (top 10)", [(str(r[0])[:34], r[2]) for r in sorted(priv, key=lambda r: -r[2])[:10]])
                    + bars("Games: buy clicks after play", [(r[0], r[3]) for r in game_tab[:10]],
                           highlight={r[0] for r in game_tab if "lab" in str(r[0]).lower()})
                    + "<h3>Top pages</h3>"
                    + table(priv[:30], ["Page", "Visitors", "Buy clicks", "Click rate", "Sales", "Commission"])
                    + social_block(today, sales_ref is not None)
                    + "<h3>Visitors sent by AI apps</h3>"
                    + (table(sorted(ai_apps.items(), key=lambda x: -x[1]), ["AI app", "Visits"]) if ai_apps else "<p>None counted yet.</p>")
                    + ai_landing_block()
                    + "<h3>Games: play > price page > buy click</h3>"
                    + (table(game_tab[:15], ["Game", "Players", "Price pages after", "Buy clicks", "Sales", "Commission"]) if game_tab else "<p>No game counts yet.</p>")
                    + ("<h3>Games lab</h3><ul>" + "".join(f"<li>{x}</li>" for x in lab_lines) + "</ul>" if lab_lines else "")
                    + "<h3>Ideas</h3><ul>" + "".join(f"<li><b>{i['type']}</b>: {i['idea']}</li>" for i in ideas[:15]) + "</ul>")
    print(f"performance: {len(ideas)} ideas; {test_line}")


if __name__ == "__main__":
    main()
