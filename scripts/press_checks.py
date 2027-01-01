"""The last look before a press email goes (John, 1 Jan 2027: "build safeguards into it to ensure the content is correct, the address
is correct and we avoid becoming cold callers. Also, the 'from' email address needs to be correct").

press_outreach.py calls these for every email, minutes before it's sent. Anything that fails holds the email, and John is told why.
When we can't tell, that counts as a fail: a story that doesn't go out costs us nothing.

  content()  recounts the story from today's prices, and checks every named product, the link, the name and the sums
  address()  the page is still the outlet's own and still shows this address, and it's a work address at that company
  manners()  how often we write, and when to give up on someone who never answers
  sender()   hello@ at the right site, signed by that site's own domain, with replies going back to the same address
  health()   any spam complaint, two bounces or one wrong "from" switches all press email off until John turns it back on
"""
import html
import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
UK = ZoneInfo("Europe/London")
WRITER_DAYS, OUTLET_DAYS, OUTLET_YEAR, GIVE_UP = 90, 60, 4, 3
FROM = {"golf": "hello@golfpriceai.com", "padel": "hello@padelpriceai.com"}
SITES = {"golf": "golfpriceai.com", "padel": "padelpriceai.com"}
# a publisher's staff often use the company's address, not the title's
GROUPS = {"golfmonthly.com": ("futurenet.com",), "todays-golfer.com": ("bauermedia.co.uk", "todaysgolfer.co.uk"), "bunkered.co.uk": ("psp.uk.com", "pspublishing.co.uk", "dcthomson.co.uk")}
PERSONAL = re.compile(r"@(gmail|googlemail|outlook|hotmail|live|msn|yahoo|ymail|icloud|me|mac|aol|btinternet|sky|talktalk|virginmedia|proton(mail)?|gmx|mail)\.", re.I)
# no press email around these: nobody's at their desk
QUIET = [((12, 19), (12, 31)), ((1, 1), (1, 3))]


def root(host):
    """www.todays-golfer.com -> todays-golfer.com, mail.x.co.uk -> x.co.uk"""
    p = (host or "").lower().split(":")[0].split(".")
    return ".".join(p[-3:] if len(p) > 2 and p[-2] in ("co", "org", "ac", "com") and len(p[-1]) == 2 else p[-2:])


# ---------------- the content ----------------
def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def numbers(t):
    return re.findall(r"£?\d[\d,]*(?:\.\d+)?%?", t or "")


def rebuild(p, now, courts_csv=None):
    """The same email worked out again from today's data: (subject, body), or (None, why not)."""
    import press_campaign as C
    import press_writer as W
    sid, c = str(p.get("story") or ""), {"first": p.get("name") or "", "address": p.get("contact"), "outlet": p.get("outlet"), "page": p.get("publishedAt"), "why": p.get("why"), "beat": p.get("beat")}
    if sid.startswith("report-"):
        f = W.latest()
        if not f or sid != "report-" + f["month"]:
            return None, "the report has been replaced by a newer one"
        if (now.date() - datetime.fromisoformat(f["published"]).date()).days > 21:
            return None, "the report is more than three weeks old"
        x = W.pitch(f, {**c, "beat": c["beat"] or "news"})
        return (x["subject"], x["body"]), ""
    for brand, stories in (("golf", C.GOLF), ("padel", C.PADEL)):
        for s, a, b, _, make in stories:
            if sid == f"{s}-{now.year}":
                if (p.get("brand") or "golf") != brand:
                    return None, "the story and the site don't match"
                if not date(now.year, *a) <= now.date() <= date(now.year, *b):
                    return None, "its week has passed"
                new = make(courts_csv if courts_csv is not None else C.fetch(C.COURTS), now.date()) if make is C.courts else make(C.models(), now.date())
                return ((new["subject"], C.body(new, c)), "") if new else (None, "there isn't enough to say any more")
    if re.fullmatch(r"[a-z0-9-]+-20\d\d", sid) and int(sid[-4:]) < now.year:
        return None, "its week has passed"
    return None, "it isn't one of our counted stories, so there's nothing to check its figures against"


def prices_agree():
    """A second opinion on the whole price file: each model's price should be one a shop is charging for it in the full list."""
    import catalogue
    live = {}
    for p in catalogue.read(str(ROOT / "data" / "products.json"))["products"]:
        if p.get("inStock", True):
            live[p["id"]] = float(p.get("salePrice") or p.get("price") or 0)
    ms = [m for m in load("models.json")["models"] if not m.get("preowned") and m.get("minPrice") and m["type"] != "ball"]  # balls are priced by the dozen
    good = {m["name"] for m in ms if any(abs(live.get(i, 0) - float(m["minPrice"])) < .01 for i in m.get("listingIds") or [])}
    return good, len(good) / max(1, len(ms)), {m["name"] for m in ms}


def content(p, now, courts_csv=None, get=None):
    """(problems, notes). Puts today's figures into the email when they've moved a little; holds it when they've moved a lot."""
    out, notes, brand = [], [], p.get("brand") or "golf"
    try:
        new, why = rebuild(p, now, courts_csv)
    except Exception as e:
        return [f"its figures couldn't be recounted ({e!r:.60})"], []
    if not new:
        return [why], []
    if brand == "golf" and not str(p.get("story")).startswith("report-"):
        d = load("models.json").get("lastUpdated") or "2000-01-01"
        if (now.date() - date.fromisoformat(d[:10])).days > 1:
            out.append(f"our prices were last refreshed on {d[:10]}")
    if (p["subject"], p["body"]) != new:
        a, b = [[float(x.strip("£%").replace(",", "")) for x in numbers(t)] for t in (p["subject"], new[0])]
        if len(a) != len(b) or any(abs(x - y) > max(3, .1 * x) for x, y in zip(a, b)):
            out.append(f"the headline figure has changed since you saw it (now: {new[0]})")
        else:
            p["subject"], p["body"] = new
            notes.append("figures brought up to date this morning")
    text = p["subject"] + "\n" + p["body"]
    if re.search(r"\{|\}|\bNone\b|\bnan\b|£0\b(?!\.)|undefined|\[name\]|£-", text):
        out.append("there's a gap or a broken figure in the text")
    for was, now_, pct in [(float(a.replace(",", "")), float(b.replace(",", "")), int(c)) for c, a, b in re.findall(r"down (\d+)%, from £([\d,.]+\d) to £([\d,.]+\d)", text)]:
        if abs(round((1 - now_ / was) * 100) - pct) > 1:
            out.append(f"the sum is wrong: £{was:g} to £{now_:g} isn't {pct}%")
    for a, b in re.findall(r"(\d[\d,]*) of (?:the )?(\d[\d,]*)", text):
        if int(a.replace(",", "")) > int(b.replace(",", "")):
            out.append(f"{a} of {b} can't be right")
    m = re.search(r"(\d+) in every 100", p["subject"])
    if m and not 1 <= int(m[1]) <= 60:
        out.append(f"{m[1]} in every 100 looks too good to be true: check it by hand")
    if brand == "golf" and not str(p.get("story")).startswith("report-"):
        good, share, known = prices_agree()
        if share < .95:
            out.append(f"only {share:.0%} of our prices match the full price list, so the count can't be trusted today")
        for line in re.findall(r"^• (.+)$", p["body"], re.M):
            name = next((n for n in sorted(known, key=len, reverse=True) if n in line), None)
            if name and name not in good:
                out.append(f"{name}: no shop is charging that price this morning")
    hello = f"Hi {p['name']}," if p.get("name") else "Hello,"
    if not p["body"].startswith(hello):
        out.append("the greeting doesn't match who it's to")
    other = SITES["padel" if brand == "golf" else "golf"]
    links = re.findall(r"https?://\S+", p["body"])
    if not links or any(root(re.sub(r"https?://", "", u).split("/")[0]) != SITES[brand] for u in links) or other in p["body"]:
        out.append("it links to the wrong site, or to nothing")
    for u in links:
        ok, why = (get or opens)(u)
        if not ok:
            out.append(f"the link doesn't open ({why})")
    return out, notes


def opens(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "GolfPriceAI/1.0 (+https://golfpriceai.com)"}), timeout=30) as r:
            return r.status == 200 and len(r.read(2000)) > 500, f"status {r.status}"
    except Exception as e:
        return False, str(e)[:50]


# ---------------- the address ----------------
def address(p, addr, page, final):
    """Is this a work address, at this outlet, for this person? page is the text of the outlet's page; final is where it really ended up."""
    home = root(re.sub(r"https?://", "", p["publishedAt"]).split("/")[0])
    out = []
    if not p["publishedAt"].startswith("https://"):
        out.append("the outlet's page isn't a secure one")
    if final and root(re.sub(r"https?://", "", final).split("/")[0]) != home:
        out.append("the outlet's page now leads to a different website")
    if PERSONAL.search(addr):
        out.append("that's a personal address, and we only write to work ones")
    at = root(addr.split("@")[-1])
    if at != home and at not in GROUPS.get(home, ()):
        out.append("the address isn't at that outlet or its publisher")
    if p.get("name") and not re.search(rf"\b{re.escape(p['name'])}\b", html.unescape(re.sub(r"<[^>]+>", " ", page))):
        out.append(f"{p['name']} is no longer named on that page")
    return out


# ---------------- not being a nuisance ----------------
def good_time(now):
    """Tuesday to Thursday, 8:30am to 4:30pm in the UK, never over Christmas. GitHub often starts runs hours late."""
    t = now.astimezone(UK)
    if any(date(t.year, *a) <= t.date() <= date(t.year, *b) for a, b in QUIET):
        return "it's the Christmas break"
    if t.weekday() not in (1, 2, 3) or not (8, 30) <= (t.hour, t.minute) <= (16, 30):
        return "it's outside Tuesday to Thursday, 8:30am to 4:30pm"
    return ""


def manners(p, sent, now, warm=()):
    """How often. warm: outlets that have written about us, clicked, or that John says are happy to hear from us."""
    from press_outreach import _utc
    who = p.get("contact")
    me = [s for s in sent if s.get("to") == who]
    us = [s for s in sent if s.get("outlet") == p.get("outlet")]
    ago = lambda s: (now - _utc(s["sentAt"])).days
    out = []
    if any(ago(s) < WRITER_DAYS for s in me):
        out.append(f"already emailed this writer in the last {WRITER_DAYS} days")
    if any(ago(s) < OUTLET_DAYS for s in us):
        out.append(f"already emailed this outlet in the last {OUTLET_DAYS} days")
    if sum(ago(s) < 365 for s in us) >= OUTLET_YEAR:
        out.append(f"this outlet has had {OUTLET_YEAR} emails from us in a year, which is the limit")
    if len(us) >= GIVE_UP and p.get("outlet") not in warm:
        out.append(f"{GIVE_UP} emails and no sign they're interested, so we've stopped writing to them")
    if any(s.get("subject") == p.get("subject") for s in us):
        out.append("they've already had this story")
    return out


# ---------------- who it's from ----------------
def sender(msg, brand):
    """The finished message, just before it's handed over."""
    want, out = FROM[brand], []
    if (msg.get("sender") or {}).get("email") != want:
        out.append(f"it isn't from {want}")
    if (msg.get("replyTo") or {}).get("email") != want:
        out.append(f"replies wouldn't come back to {want}")
    if SITES[brand] not in msg.get("textContent", "") or "no thanks" not in msg.get("textContent", ""):
        out.append("the sign-off or the way to say no is missing")
    if len(msg.get("to") or []) != 1 or msg.get("cc"):
        out.append("it must go to one person only")
    return out


def signed(key, brand):
    """Brevo must sign for the whole domain. Without that, mail apps can show a different sender or put it in spam."""
    import alerts
    dom = SITES[brand]
    try:
        status, r = alerts.brevo(key, "GET", "/senders/domains")
    except Exception as e:
        return f"couldn't check the sending address with Brevo ({str(e)[:50]})"
    ok = int(status) == 200 and any(d.get("domain_name") == dom and d.get("authenticated") for d in (r or {}).get("domains") or [])
    return "" if ok else f"Brevo can't sign for {dom} yet, so nothing goes from {FROM[brand]}"


def events(key):
    """Brevo's record of every press email in the last 90 days, newest first. None if it can't be read. It's asked once for
    everything: asking for each kind separately hits Brevo's rate limit."""
    import alerts
    import urllib.parse
    today = datetime.now(timezone.utc).date()
    for wait in (0, 20, 60):
        time.sleep(wait)
        status, r = alerts.brevo(key, "GET", "/smtp/statistics/events?" + urllib.parse.urlencode({"tags": "press-pitch", "startDate": today - timedelta(days=89), "endDate": today, "limit": 2500}))
        if int(status) != 429:
            break
    return (r or {}).get("events") or [] if int(status) == 200 else None


def health(key, sent=(), now=None):
    """(why everything must stop, hashes never to write to again, hashes that clicked). sent: our own log, to check Brevo's against."""
    from press_outreach import _utc, h
    ev, now = events(key), now or datetime.now(timezone.utc)
    if ev is None:
        return "Brevo's record of complaints and bounces couldn't be read", set(), set()
    if any(2 < (now - _utc(s["sentAt"])).days < 85 for s in sent) and not ev:
        return "Brevo's record couldn't be read properly: it's empty, and we know we've sent some", set(), set()
    got = lambda *k: [x for x in ev if x.get("event") in k]
    recent = str((now - timedelta(days=30)).date())
    stop = ""
    if got("spam"):
        stop = "someone marked a press email as spam"
    elif len({x.get("email") for x in got("hardBounces") if str(x.get("date"))[:10] >= recent}) >= 2:
        stop = "two press emails bounced in a month, so the contact list needs checking"
    elif any(x.get("from") and x["from"].lower() not in FROM.values() for x in ev):
        stop = "a press email went out from the wrong address"
    never = {h(x.get("email")) for x in got("spam", "hardBounces", "unsubscribed", "blocked", "invalid")}
    return stop, never | blocklist(key), {h(x.get("email")) for x in got("clicks")}


def blocklist(key):
    """Anyone unsubscribed or blocked in Brevo, for any reason, including those John adds there himself."""
    import alerts
    from press_outreach import h
    out = set()
    for off in range(0, 1000, 100):
        status, r = alerts.brevo(key, "GET", f"/smtp/blockedContacts?limit=100&offset={off}")
        xs = (r or {}).get("contacts") or [] if int(status) == 200 else []
        out |= {h(x.get("email")) for x in xs}
        if len(xs) < 100:
            break
    return out


def warm(contacts, sent, clicked):
    """Outlets worth carrying on with: they clicked, they wrote about us, or John marked them ("warm": true in contacts.json)."""
    links = json.dumps(json.loads((ROOT / "data" / "press" / "mentions.json").read_text(encoding="utf-8"))) if (ROOT / "data" / "press" / "mentions.json").exists() else ""
    out = {c["outlet"] for c in contacts if c.get("warm") or root(re.sub(r"https?://", "", c["page"]).split("/")[0]) in links}
    return out | {s["outlet"] for s in sent if s.get("to") in clicked and s.get("outlet")}


def passport(p):
    """What John sees above each email the day before."""
    f = FROM[p.get("brand") or "golf"]
    return (f"<p style=\"margin:0;color:#4a554e;font-size:13px;line-height:1.6\"><b>From:</b> John Willson &lt;{f}&gt;<br><b>Replies to:</b> {f}<br><b>To:</b> {html.escape(p['outlet'])}"
            f"{' (' + html.escape(p['name']) + ')' if p.get('name') else ''}, at the address on <a href=\"{html.escape(p['publishedAt'])}\">this page</a></p>")


if __name__ == "__main__":
    print("press checks:", datetime.now(timezone.utc).isoformat(timespec="minutes"))
