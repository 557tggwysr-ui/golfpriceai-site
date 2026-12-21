"""Revenue guardian: makes sure every buy click can earn.

Runs daily (.github/workflows/agent-revenue.yml).

1. Link shape, every listing: each buy link must be an Awin tracking link
   carrying our publisher id and a merchant id. A link that isn't tracked
   earns nothing, silently.
2. Live landing check, a sample of the links shoppers click most (home deals,
   biggest drops, Start Golf) plus a random spread: follow the link and check
   it lands on the retailer's site (not an error, not their homepage, not a
   "no longer available" page).
3. Awin, private (needs AWIN_API_TOKEN): new UK golf programmes to apply to,
   pending or rejected applications, and advertisers getting clicks but no
   sales in 28 days (a sign tracking has broken). Emailed to the owner only.

Public output: data/agents/revenue-report.json (link health only, no money).
"""
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import timedelta
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import (OUT, load, products, save_report, http, email_owner, table, bars, now)

PUB = os.environ.get("AWIN_PUBLISHER_ID", "2990893")
SAMPLE_TOP = 25
SAMPLE_RANDOM = 25
GONE = re.compile(r"(no longer available|product (is )?unavailable|page (was )?not found|404 error|"
                  r"discontinued|this product is not available|sorry, we couldn)", re.I)


def root(host):
    host = (host or "").lower().split(":")[0]
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "org", "ac") and parts[-1] == "uk":
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def link_problem(url):
    try:
        u = urlparse(url)
    except Exception:
        return "unreadable link"
    if "awin1.com" not in u.netloc:
        return "not an Awin tracking link"
    q = parse_qs(u.query)
    if (q.get("a") or q.get("awinaffid") or [""])[0] != PUB:
        return "wrong or missing publisher id"
    if not (q.get("m") or q.get("awinmid")):
        return "missing merchant id"
    if not (q.get("p") or q.get("ued")):
        return "no product destination"
    return None


def expected_hosts(items):
    """Each feed's retailer domain, learnt from where its images live."""
    seen = defaultdict(Counter)
    for p in items:
        img = p.get("image") or ""
        h = urlparse(img).netloc
        # image hosts that aren't the shop (21 Dec 2026: Callaway's images live on Salesforce Commerce Cloud, so every
        # Callaway link "landed on callawaygolf.com" and was counted as wrong when it was the right shop)
        if h and not re.search(r"shopify|cloudinary|awin|salesforce|commercecloud|demandware|scene7|imgix|cloudfront|akamai", h):
            seen[p["source"]][root(h)] += 1
    return {s: c.most_common(1)[0][0] for s, c in seen.items() if c}


def pick_sample(items):
    """The links shoppers click most: home deals, the week's biggest drops and
    Start Golf (each model's cheapest listing), plus a random spread."""
    by_id = {p["id"]: p for p in items}
    by_name = {p.get("name"): p for p in items}
    mods = {m["slug"]: m for m in (load("models.json") or {}).get("models", [])}

    def cheapest(slug):
        m = mods.get(slug)
        if not m:
            return None
        ls = [by_id[i] for i in m.get("listingIds", []) if i in by_id and by_id[i].get("inStock")]
        return min(ls, key=lambda p: p.get("salePrice") or 1e9) if ls else None

    slugs = [d.get("slug") for d in (load("home-deals.json") or {}).get("deals", [])]
    slugs += [c.get("slug") for c in ((load("biggest-drop.json") or {}).get("cats") or {}).values() if isinstance(c, dict)]
    wanted = [x for x in (cheapest(s) for s in slugs if s) if x]
    sg = load("start-golf.json") or {}
    for tier in ("easy", "hooked"):
        for it in (sg.get(tier) or {}).get("items", []):
            slug = (it.get("url") or "").rstrip("/").split("/prices/")[-1] if "/prices/" in (it.get("url") or "") else None
            hit = cheapest(slug) if slug else by_name.get(it.get("name"))
            if hit:
                wanted.append(hit)
    live = [p for p in items if p.get("inStock") and not p.get("condition")]
    random.seed(now().strftime("%Y-%m-%d"))
    wanted = wanted[:SAMPLE_TOP] + random.sample(live, min(SAMPLE_RANDOM, len(live)))
    out, ids = [], set()
    for p in wanted:
        if p["id"] not in ids:
            ids.add(p["id"]); out.append(p)
    return out


def check_landing(p, hosts):
    status, final, text = http(p["affiliateUrl"], timeout=30)
    host = root(urlparse(final).netloc)
    want = hosts.get(p["source"])
    path = urlparse(final).path.strip("/")
    if status == 0:
        return "could not connect"
    if status >= 400:
        return f"error {status}"
    if host in ("awin1.com", "awin.com"):
        return "stuck on the tracking link"
    if want and host != want:
        return f"landed on {host}"
    if not path:
        return "landed on the retailer homepage"
    if GONE.search(text[:200_000]):
        return "product page says unavailable"
    return None


def tracking_check(items, hosts, per_feed=4):
    """Per retailer (John, 4 Dec 2026: Scottsdale and Clickgolf got clicks but no November sales): follow a few
    buy links and check they land on the product AND keep Awin's tracking id (awc=) on the landing URL. If a
    retailer's site drops awc on a redirect, the sale can't be credited to us even though the link 'works'."""
    by = defaultdict(list)
    for p in items:
        if p.get("affiliateUrl") and p.get("inStock", True):
            by[p["source"]].append(p)
    out = {}
    for feed, ps in sorted(by.items()):
        rows = []
        for p in random.sample(ps, min(per_feed, len(ps))):
            status, final, text = http(p["affiliateUrl"], timeout=30)
            q = urlparse(final).query
            rows.append({"name": p["name"][:70], "landed": check_landing_from(status, final, text, p, hosts) or "ok",
                         "awc": "awc=" in q or "awc=" in final, "finalHost": urlparse(final).netloc})
            time.sleep(1.2)
        # Awin answers some advertisers' links with 403 to automated checkers only (John's phone test, 4 Dec 2026:
        # the Scottsdale link that gave our checker 403 opened the product fine), so that's "can't check", not broken
        if rows and all(r["landed"] == "error 403" and "awin1.com" in r["finalHost"] for r in rows):
            for r in rows:
                r["landed"] = "blocks automated checks (fine for shoppers when tested by hand)"
        out[feed] = {"checked": len(rows), "landedOk": sum(r["landed"] == "ok" for r in rows),
                     "awcKept": sum(r["awc"] for r in rows), "examples": rows}
    return out


def check_landing_from(status, final, text, p, hosts):
    host = root(urlparse(final).netloc)
    want = hosts.get(p["source"])
    if status == 0:
        return "could not connect"
    if status >= 400:
        return f"error {status}"
    if host in ("awin1.com", "awin.com"):
        return "stuck on the tracking link"
    if want and host != want:
        return f"landed on {host}"
    if not urlparse(final).path.strip("/"):
        return "landed on the retailer homepage"
    if GONE.search(text[:200_000]):
        return "product page says unavailable"
    return None


def awin_private():
    tok = os.environ.get("AWIN_API_TOKEN")
    if not tok:
        print("(no AWIN_API_TOKEN: Awin checks skipped)")
        return None
    h = {"Authorization": "Bearer " + tok}
    base = f"https://api.awin.com/publishers/{PUB}"
    out = {}
    s, _, t = http(f"{base}/programmes?relationship=notjoined&countryCode=GB", headers=h)
    try:
        progs = json.loads(t) if s == 200 else []
    except ValueError:
        progs = []
    golf = [p for p in progs if re.search(r"\bgolf", json.dumps(p), re.I)]
    out["new_golf"] = [(p.get("name"), p.get("id"), (p.get("primarySector") or "")) for p in golf][:40]
    for rel in ("pending", "rejected", "suspended"):
        s, _, t = http(f"{base}/programmes?relationship={rel}", headers=h)
        try:
            out[rel] = [p.get("name") for p in (json.loads(t) if s == 200 else [])]
        except ValueError:
            out[rel] = []
    end = now().date()
    start = end - timedelta(days=28)
    s, _, t = http(f"{base}/reports/advertiser?startDate={start}&endDate={end}&region=GB&timezone=Europe/London", headers=h)
    try:
        rep = json.loads(t) if s == 200 else []
    except ValueError:
        rep = []
    rows = []
    for r in rep:
        clicks = r.get("clicks") or 0
        sales = (r.get("totalNo") or 0)
        comm = r.get("totalComm") or 0
        rows.append((r.get("advertiserName"), clicks, sales, round(comm, 2)))
    rows.sort(key=lambda r: -r[1])
    out["advertisers"] = rows
    out["no_sales"] = [r for r in rows if r[1] >= 40 and r[2] == 0]
    out["api_status"] = s
    # Programme health (ideas board: programme-health, John 20 Nov 2026). Stateless checks, run daily:
    # 1) a programme we were earning clicks from that is now suspended, rejected or no longer joined;
    # 2) clicks stopped: a retailer with steady clicks over the month but none in the last 2 days
    #    (tracking or deep links broken, or the programme paused). Never changes which price leads.
    s2, _, t2 = http(f"{base}/programmes?relationship=joined", headers=h)
    try:
        joined = {(p.get("name") or "").strip().lower() for p in (json.loads(t2) if s2 == 200 else [])}
    except ValueError:
        joined = set()
    out["joined"] = len(joined)
    lost = set(n.lower() for n in out.get("suspended", []) + out.get("rejected", []))
    out["programme_alerts"] = []
    for name, clicks, _sales, _comm in rows:
        n = (name or "").strip().lower()
        if clicks >= 10 and (n in lost or (joined and s2 == 200 and n not in joined)):
            out["programme_alerts"].append((name, "no longer joined (suspended, rejected or closed): clicks to it may not be paid", clicks))
    recent_start = end - timedelta(days=1)
    s3, _, t3 = http(f"{base}/reports/advertiser?startDate={recent_start}&endDate={end}&region=GB&timezone=Europe/London", headers=h)
    try:
        recent = {(r.get("advertiserName") or "").strip().lower(): (r.get("clicks") or 0) for r in (json.loads(t3) if s3 == 200 else [])}
    except ValueError:
        recent = None
    if recent is not None and s3 == 200:
        for name, clicks, _sales, _comm in rows:
            daily = clicks / 28
            if daily >= 3 and recent.get((name or "").strip().lower(), 0) == 0:
                out["programme_alerts"].append((name, "clicks stopped being recorded in the last 2 days: check its links and the programme status", clicks))
    return out


def main():
    items = products()
    if not items:
        print("no products.json; nothing to check"); return
    bad = Counter(); examples = defaultdict(list)
    for p in items:
        why = link_problem(p.get("affiliateUrl") or "")
        if why:
            bad[(p["source"], why)] += 1
            if len(examples[(p["source"], why)]) < 3:
                examples[(p["source"], why)].append(p["name"])
    hosts = expected_hosts(items)
    sample = pick_sample(items)
    fails = []
    offline = os.environ.get("AGENT_OFFLINE") == "1"  # local dry run: skip live requests
    for p in ([] if offline else sample):
        why = check_landing(p, hosts)
        if why:
            fails.append({"name": p["name"], "id": p["id"], "feed": p["source"], "problem": why})
        time.sleep(1.2)
    tracking = {} if offline else tracking_check(items, hosts)
    # The same robot-only 403 must not count as a broken link in the sample either: on 6 Dec the
    # fix pack hid three working Scottsdale products for it (7 Dec 2026). Retailers whose tracking
    # check says "blocks automated checks" get their 403s listed as can't-check, not hidden.
    robot_403 = {f for f, t in tracking.items()
                 if t.get("examples") and all(r["landed"].startswith("blocks automated checks") for r in t["examples"])}
    cant_check = [f for f in fails if f["problem"] == "error 403" and f["feed"] in robot_403]
    fails = [f for f in fails if f not in cant_check]
    rate = round(100 * (1 - len(fails) / max(1, len(sample) - len(cant_check))))
    # Tracking lost (ideas board, tracking-loss-alert, 21 Dec 2026): a retailer whose checked links mostly land
    # without Awin's tracking id can't credit sales to us even though every link "works". Flag a feed when 3 of 4
    # checked links lose the id on two runs in a row (one bad run can be a blip), and email John privately.
    try:
        before = json.loads((OUT / "revenue-report.json").read_text(encoding="utf-8")).get("trackingByRetailer", {})
    except Exception:
        before = {}

    def lost(t):
        checked = (t or {}).get("checked", 0) - sum(1 for r in (t or {}).get("examples", []) if str(r.get("landed", "")).startswith("blocks automated checks"))
        return checked >= 3 and checked - (t or {}).get("awcKept", 0) >= 3
    tracking_lost = [{"feed": f, "checked": t.get("checked", 0), "awcKept": t.get("awcKept", 0)}
                     for f, t in tracking.items() if f not in robot_403 and lost(t) and lost(before.get(f))]
    report = save_report("revenue-report.json", {
        "about": "Revenue guardian: are buy links tracked and landing on the right page? No money figures here (those go privately to the owner).",
        "listings": len(items),
        "untracked": [{"feed": s, "problem": w, "count": n, "examples": examples[(s, w)]} for (s, w), n in bad.most_common()],
        "untrackedTotal": sum(bad.values()),
        "sampleChecked": len(sample),
        "landingOkPct": rate,
        "landingProblems": fails,
        "cantCheck": cant_check,
        "trackingByRetailer": tracking,
        "trackingLost": tracking_lost,
        "status": "ok" if not bad and rate >= 90 and not tracking_lost else "attention",
    })
    print(json.dumps({k: report[k] for k in ("untrackedTotal", "sampleChecked", "landingOkPct", "status")}))

    aw = awin_private()
    weekly = now().weekday() == 0  # full private email on Mondays, or whenever something needs action
    urgent = report["status"] != "ok" or (aw and (aw.get("no_sales") or aw.get("programme_alerts")))
    if weekly or urgent:
        parts = [f"<h2>Revenue guardian</h2><p>{report['untrackedTotal']} listings with untracked links. "
                 f"{report['landingOkPct']}% of {report['sampleChecked']} sampled buy links landed correctly.</p>"]
        if tracking_lost:
            parts.append("<h3>Tracking lost: sales from these retailers may not be credited</h3><p>Most checked links landed "
                         "without Awin's tracking id two runs in a row. Ask Awin support to check the retailer's tracking "
                         "(https://success.awin.com/s/contactsupport).</p>"
                         + table([(t["feed"], f"{t['awcKept']} of {t['checked']}") for t in tracking_lost], ["Feed", "Links that kept tracking"]))
        if fails:
            parts.append("<h3>Links that didn't land right</h3>" + table([(f["name"], f["problem"]) for f in fails], ["Product", "Problem"]))
        if aw:
            if aw.get("programme_alerts"):
                parts.append("<h3>Programme health: needs a look today</h3>" + table(aw["programme_alerts"], ["Retailer", "What happened", "Clicks (28 days)"]))
            if aw.get("no_sales"):
                parts.append("<h3>Clicks but no sales in 28 days (check tracking)</h3>" + table(aw["no_sales"], ["Advertiser", "Clicks", "Sales", "Commission £"]))
            if aw.get("advertisers"):
                parts.append(bars("Clicks by retailer, last 28 days", [(a[0], a[1]) for a in aw["advertisers"][:10]],
                                  highlight={a[0] for a in aw["advertisers"][:10] if a[1] and not a[2]}, note="Yellow = clicks but no sales yet."))
                parts.append("<h3>Last 28 days by retailer</h3>" + table(aw["advertisers"][:15], ["Advertiser", "Clicks", "Sales", "Commission £"]))
            if aw.get("new_golf"):
                parts.append("<h3>UK golf programmes you haven't joined</h3>" + table(aw["new_golf"], ["Programme", "Id", "Sector"]))
            if aw.get("pending"):
                parts.append("<p><b>Still pending:</b> " + ", ".join(aw["pending"]) + "</p>")
        email_owner("GolfPrice AI · revenue guardian" + (" · needs a look" if urgent else ""), "".join(parts))


if __name__ == "__main__":
    main()
