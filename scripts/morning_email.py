"""The morning email (John, 1 Jan 2027): one short email at breakfast with everything that needs him, for both sites.

  1. Tick: posts in the next three days that aren't approved yet
  2. Merge: pull requests that are ready (holds, and ones included in another, are left out)
  3. Post by hand: today's TikToks, with a link to copy from
  4. Going out by itself today
  5. Anything wrong: page errors from the nightly check, and watchdog warnings
  6. Logins and domain names that run out soon (key_dates.py)
  7. Money: yesterday, and on Mondays the commission tracker (which shops and which products earn)
  8. The reports that used to come as emails of their own (CAN_WAIT in agent_common.py), and padel's pull requests, which the
     padel engine leaves for us in the same place

Money figures only ever go in the email: this prints none of them, and nothing is saved in the repo.

  python scripts/morning_email.py                 send it
  python scripts/morning_email.py --preview f     write it to a file instead (made-up sales unless AWIN_API_TOKEN is set)
  python scripts/morning_email.py --tracker       include the tracker whatever day it is
"""
import html
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import bars, clear_waiting, email_owner, http, models, now, waiting_for_morning

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY") or "557tggwysr-ui/golfpriceai-site"
PUB = os.environ.get("AWIN_PUBLISHER_ID") or "2990893"
GOLF, PADEL, NIGHTLY = 329, 568, 437
DAYS, MONTHS = "Mon Tue Wed Thu Fri Sat Sun".split(), "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
PACK = "https://golfpriceai.com/social/pack/"
e = html.escape


def gh(path):
    h = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    s, _, t = http(f"https://api.github.com/repos/{REPO}/{path}", headers=h)
    try:
        return json.loads(t) if s == 200 else None
    except ValueError:
        return None


def nice(d):
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def board(body, today):
    """An approval board's posts: [{id, day, time, title, ticked, held}]. The day is the heading the post sits under."""
    import tick_week
    out, day, yes = [], None, tick_week.approved(body)
    for line in (body or "").splitlines():
        m = re.match(r"### \w{3} (\d+) (\w{3})", line)
        if m:
            mo = MONTHS.index(m[2]) + 1
            day = date(today.year + (1 if mo < today.month - 6 else -1 if mo > today.month + 6 else 0), mo, int(m[1]))
        m = re.match(r"- \[(.)\] \*\*(\S+?)\*\* · (\d\d:\d\d)? ?·? ?(.+)", line)
        if m and day:
            text, hook = m[4], re.search(r'"(.+?)"', m[4])
            out.append({"id": m[2], "day": day, "time": m[3] or "", "title": hook[1] if hook else re.sub(r" \(.*", "", text), "ticked": m[2] in yes, "held": "⏸" in text})
    return sorted(out, key=lambda p: (p["day"], p["time"]))


def ready(prs):
    """Pull requests to merge: no holds, no drafts, none that say they're included in another. When there's a bundle
    (scripts/one_merge.py), it stands in for everything inside it."""
    held = {int(n) for p in prs or [] for m in re.findall(r"<!-- includes: ([\d, ]+) -->", p.get("body") or "") for n in m.split(",")}
    return [p for p in prs or [] if p.get("number") not in held and not p.get("draft") and not re.search(r"\bhold\b", p["title"], re.I) and not re.search(r"^\W*(no need to merge|hold\b|please hold)", p.get("body") or "", re.I)]


def by_hand(today, golf):
    """Today's TikToks to post by hand: the golf film due this evening, and padel's post for the day."""
    out = [{"title": p["title"], "time": "about 19:00", "link": f"{PACK}#{p['id']}", "site": "Golf"} for p in golf if p["day"] == today and p["ticked"] and p["time"] >= "17:00"]
    try:
        padel = json.loads((ROOT / "data" / "padel-posts.json").read_text(encoding="utf-8"))["posts"]
    except (OSError, ValueError, KeyError):
        padel = []
    day = [p for p in padel if p["date"] == str(today) and not p.get("waiting") and not p.get("ok")]
    film = [p for p in day if p.get("ig") is False] or day[:1]
    return out + [{"title": re.sub(r" \(TikTok\)$", "", p["title"]), "time": p["time"], "link": f"{PACK}#{p['id']}", "site": "Padel"} for p in film]


# ---------------- money ----------------
def sales(start, end):
    """Every Awin sale between two days: [{day, shop, page, comm, status}], or None if Awin can't be read. Awin allows 31 days a call."""
    tok = os.environ.get("AWIN_API_TOKEN")
    if not tok:
        return None
    h, out = {"Authorization": "Bearer " + tok}, []
    a = start
    while a <= end:
        b = min(a + timedelta(days=29), end)
        s, _, t = http(f"https://api.awin.com/publishers/{PUB}/transactions/?startDate={a}T00:00:00&endDate={b}T23:59:59&timezone=Europe/London&dateType=transaction", headers=h, timeout=60)
        try:
            rows = json.loads(t) if s == 200 else None
        except ValueError:
            rows = None
        if rows is None:
            print("Awin sales: not readable today", s)
            return None
        for r in rows:
            ref = ((r.get("clickRefs") or {}).get("clickRef") or "").strip().lower()
            out.append({"day": str(r.get("transactionDate") or "")[:10], "shop": str(r.get("advertiserId") or ""), "page": ref.split("~")[0],
                        "comm": float((r.get("commissionAmount") or {}).get("amount") or 0), "status": r.get("commissionStatus") or "pending"})
        a = b + timedelta(days=1)
    return out


def shops(start, end):
    """{shop id: (name, clicks)} for the window."""
    tok = os.environ.get("AWIN_API_TOKEN")
    s, _, t = http(f"https://api.awin.com/publishers/{PUB}/reports/advertiser?startDate={start}&endDate={end}&region=GB&timezone=Europe/London", headers={"Authorization": "Bearer " + (tok or "")}, timeout=60)
    try:
        return {str(r.get("advertiserId")): (r.get("advertiserName") or "", r.get("clicks") or 0) for r in json.loads(t)} if s == 200 else {}
    except ValueError:
        return {}


def page_name(slug, names):
    return names.get(slug) or {"home": "Home page", "": "Not recorded"}.get(slug) or slug.replace("-", " ").capitalize()


def tally(rows, key):
    out = defaultdict(lambda: [0, 0.0])
    for r in rows:
        if r["status"] != "declined":
            out[r[key]][0] += 1
            out[r[key]][1] += r["comm"]
    return sorted(out.items(), key=lambda x: -x[1][1])


def tracker(rows, names_by_shop, names, today):
    """Monday's commission tracker: the last 28 days against the 28 before, then the shops and the products that earn."""
    a, b = str(today - timedelta(days=28)), str(today - timedelta(days=56))
    last = [r for r in rows if a <= r["day"] < str(today)]
    before = [r for r in rows if b <= r["day"] < a]
    tot = lambda x: sum(r["comm"] for r in x if r["status"] != "declined")
    n = lambda x: sum(r["status"] != "declined" for r in x)
    shop = lambda i: (names_by_shop.get(i) or (f"Shop {i}", 0))[0]
    out = [f"<h2>Commission tracker</h2><p>Last 28 days: <b>£{tot(last):,.2f}</b> from {n(last)} sale{'s' if n(last) != 1 else ''}. The 28 days before: £{tot(before):,.2f} from {n(before)}.</p>"]
    s = tally(last, "shop")
    out.append(bars("Which shops earn", [(shop(i), v[1]) for i, v in s[:8]], money=True))
    idle = [(name, c) for i, (name, c) in names_by_shop.items() if c >= 40 and i not in dict(s)]
    if idle:
        out.append(bars("Clicks but no sale in 28 days", sorted(idle, key=lambda x: -x[1])[:5], highlight={x[0] for x in idle}, note="Worth checking these shops’ tracking."))
    p = tally(last, "page")
    out.append(bars("Which pages earn", [(page_name(k, names), v[1]) for k, v in p[:10]], money=True))
    gone = [r for r in last if r["status"] == "declined"]
    wait = sum(r["comm"] for r in last if r["status"] == "pending")
    out.append(f"<p>£{wait:,.2f} of it is still waiting for the shops to approve." + (f" {len(gone)} sale{'s were' if len(gone) != 1 else ' was'} cancelled or returned." if gone else "") + "</p>")
    return "".join(out)


def fake_sales(today):
    """Made-up figures for a preview."""
    slugs = ["taylormade-qi4d-driver", "ping-g440-max-driver", "titleist-pro-v1x-golf-balls", "home", "shot-scope-v5-gps-watch"]
    return [{"day": str(today - timedelta(days=i * 2 + 1)), "shop": "123"[i % 3], "page": slugs[i % 5], "comm": 3.5 + i % 4 * 2.25, "status": ["approved", "pending", "declined"][0 if i % 3 else 1]} for i in range(24)]


# ---------------- the email ----------------
def section(title, rows, button=None):
    if not rows:
        return ""
    lis = "".join(f'<li style="margin:5px 0">{r}</li>' for r in rows)
    b = f'<p style="margin:10px 0 0"><a href="{button[1]}" style="display:inline-block;background:#14211a;color:#fff;text-decoration:none;font-weight:bold;padding:12px 18px;border-radius:10px">{button[0]}</a></p>' if button else ""
    return f'<h2 style="font-size:19px;margin:26px 0 6px">{title}</h2><ul style="margin:0;padding-left:20px;font-size:16px;line-height:1.45">{lis}</ul>{b}'


PADEL_NOTE = "padel pull requests"


def padel_note(waiting):
    """(pull requests, issues) the padel engine left us, newest note only, or None if it hasn't left one."""
    for _, subject, body in reversed(waiting):
        if subject == PADEL_NOTE:
            m = re.search(r"<pre>(.*?)</pre>", body, re.S)
            try:
                d = json.loads(html.unescape(m[1]))
                return d["pulls"], d["issues"]
            except (TypeError, ValueError, KeyError):
                return None
    return None


def inside(doc):
    """The part of a saved report that goes inside our email: no <html>, <head> or <body> of its own."""
    m = re.search(r"<body[^>]*>(.*)</body>", doc, re.S | re.I)
    return re.sub(r"<(script|style)\b.*?</\1>", "", m[1] if m else doc, flags=re.S | re.I)


def build(today, golf, padel, prs, nightly, issues, money, track, waiting=(), runs_out=()):
    soon = today + timedelta(days=2)
    untick = lambda ps: [p for p in ps if today <= p["day"] <= soon and not p["ticked"] and not p["held"]]
    note = padel_note(waiting)
    tg, tp, mp = untick(golf), untick(padel), ready(prs) + (ready(note[0]) if note else [])
    hand = by_hand(today, golf)
    auto = [f"{p['time']} · {s}: {e(p['title'])}" for s, ps in (("Golf", golf), ("Padel", padel)) for p in ps if p["day"] == today and p["ticked"] and not p["held"]]
    wrong = []
    m = re.search(r"(\d+) error\(s\)", nightly or "")
    if m and int(m[1]):
        wrong.append(f"{m[1]} page error{'s' if m[1] != '1' else ''} in last night’s check")
    wrong += [e(i["title"]) for i in issues or [] if not i.get("pull_request") and re.search(r"watchdog|needs attention|failed|broken|⚠", i["title"], re.I)]
    wrong += list(runs_out) + ([e(i["title"]) + " (padel)" for i in note[1]] if note else [])
    todo = len(tg) + len(tp) + len(mp) + len(hand)
    subject = f"{nice(today)}: " + (f"{todo} thing{'s' if todo != 1 else ''} for you" if todo else "nothing needed from you")
    line = lambda p: f"{nice(p['day'])}, {p['time']} · {e(p['title'])}"
    url = f"https://github.com/{REPO}"
    week = [p for p in golf + padel if today <= p["day"] < today + timedelta(days=7) and not p["held"]]
    body = [f'<h1 style="font-size:26px;margin:0 0 4px">Morning, John</h1><p style="font-size:16px;margin:0">{"Here’s what needs you today." if todo else "Nothing needs you today. Enjoy it."}</p>',
            section("⚠️ Worth a look", wrong),
            section("☐ Tick: golf", [line(p) for p in tg], ("Open the golf board", f"{url}/issues/{GOLF}")),
            section("☐ Tick: padel", [line(p) for p in tp], ("Open the padel board", f"{url}/issues/{PADEL}")),
            section("⇄ Merge", [f'<a href="{p["html_url"]}" style="color:#1f6b3a">{e(p["title"])}</a>' for p in mp]),
            section("🎵 Post on TikTok by hand", [f'{h["site"]}, {h["time"]} · <a href="{h["link"]}" style="color:#1f6b3a">{e(h["title"])}</a>' for h in hand], ("Copy the captions", PACK)),
            section("✓ Going out by itself today", auto)]
    if week:
        body.append(bars("The next seven days", [("Approved", sum(p["ticked"] for p in week)), ("To tick", sum(not p["ticked"] for p in week))], highlight={"To tick"}))
    if money is not None:
        y = [r for r in money if r["day"] == str(today - timedelta(days=1)) and r["status"] != "declined"]
        body.append(f'<h2 style="font-size:19px;margin:26px 0 6px">Yesterday’s sales</h2><p style="font-size:16px;margin:0">{len(y)} sale{"s" if len(y) != 1 else ""}, £{sum(r["comm"] for r in y):,.2f} commission.</p>')
    body.append(track)
    reports = [(s, inside(h)) for _, s, h in waiting if s != PADEL_NOTE]
    if reports:
        name = lambda s: e(re.sub(r"^GolfPrice AI · ", "", s)[:1].upper() + re.sub(r"^GolfPrice AI · ", "", s)[1:])
        body.append('<h2 style="font-size:19px;margin:30px 0 6px">Reports, when you have time</h2><p style="font-size:16px;margin:0">' + ", ".join(name(s) for s, _ in reports) + ". They’re all below, and nothing in them is urgent.</p>")
        body += [f'<div style="border-top:3px solid #14211a;margin:34px 0 0;padding-top:6px"><h2 style="font-size:20px;margin:10px 0">{name(s)}</h2>{h}</div>' for s, h in reports]
    if not note:
        body.append('<p style="font-size:13px;color:#5b665f;margin:28px 0 0">Padel site pull requests live in a private repo, so they aren’t in this list: <a href="https://github.com/557tggwysr-ui/padelpriceai-engine/pulls" style="color:#5b665f">open them here</a>.</p>')
    return subject, f'<!doctype html><html><body style="margin:0;background:#f4f7f3;font-family:Arial,sans-serif;color:#14211a"><div style="max-width:600px;margin:0 auto;padding:24px 18px;background:#fff">{"".join(body)}</div></body></html>'


def main(argv):
    today = now().date()
    preview = argv[argv.index("--preview") + 1] if "--preview" in argv else None
    issue = lambda n: (gh(f"issues/{n}") or {}).get("body") or ""
    golf, padel = board(issue(GOLF), today), board(issue(PADEL), today)
    rows = sales(today - timedelta(days=56), today)
    names_by_shop = shops(today - timedelta(days=28), today) if rows is not None else {}
    if rows is None and preview:
        rows, names_by_shop = fake_sales(today), {"1": ("Example shop A", 300), "2": ("Example shop B", 120), "3": ("Example shop C", 80), "4": ("Example shop D", 60)}
    track = tracker(rows, names_by_shop, {m["slug"]: m["name"] for m in models()}, today) if rows is not None and (today.weekday() == 0 or "--tracker" in argv) else ""
    key, waiting, ends = os.environ.get("BREVO_API_KEY"), [], []
    try:
        waiting = waiting_for_morning(key) if key else []
    except Exception as x:
        print("couldn't collect the saved reports; they'll keep until tomorrow:", repr(x)[:80])
    try:
        import key_dates
        ends = key_dates.warnings(today)
    except Exception as x:
        print("couldn't check the logins:", repr(x)[:80])
    subject, body = build(today, golf, padel, gh("pulls?state=open&per_page=50"), issue(NIGHTLY), gh("issues?state=open&per_page=50"), rows, track, waiting, ends)
    if preview:
        Path(preview).write_text(body, encoding="utf-8")
        print(subject)
        return 0
    if not golf and not padel:
        print("couldn't read either board: not sent")
        return 1
    if not email_owner(subject, body):
        return 1
    clear_waiting(key, [i for i, _, _ in waiting])  # only once they've gone
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
