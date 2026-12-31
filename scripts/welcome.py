"""Welcome emails: three short ones for people who join the Friday email.

  1  the day they confirm      what lands on Fridays, and how to watch one thing
  2  three days later          how to tell a real price drop from a made-up one
  3  a week after joining      the bits that are better with friends

Rules:
  * data/welcome-emails.json switches them on. Only people who confirmed on or after its "from" date get them, so
    nobody already on the list is sent a welcome out of the blue. Turn it on only once the worker with the matching
    line in the sign-up confirmation email is live: people should know these are coming before they say yes.
  * Friday-email subscribers only, and it stops the moment they stop the Friday email.
  * Never on a Friday (that's Genuine Drops day), between 9am and 8pm UK, two days apart at least, one per run.
  * Marked as sent in Brevo BEFORE sending. If anything breaks, someone may miss one, but nobody gets one twice.
  * Counts towards the same daily limit as every other email.

How far each person has got lives in Brevo (WELCOME = "2|2027-01-18"), never in this repo.

Preview without sending: python scripts/welcome.py --preview folder
"""
import json
import os
import sys
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import alerts
from alerts import SITE, brevo, unsubscribe_link

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "data" / "welcome-emails.json"
UK = ZoneInfo("Europe/London")
HOURS = range(9, 20)
GAP_DAYS = 2        # at least this long between two of them
GIVE_UP_DAYS = 30   # someone this far past joining isn't new any more
DIGEST_SLUG = "friday-email"


def _p(t):
    return f'<p style="font-size:16px;line-height:1.55;margin:0 0 16px">{t}</p>'


def _url(path, n):
    return f"{SITE}{path}?utm_source=welcome-email&amp;utm_medium=email&amp;utm_campaign=welcome-{n}"


EMAILS = [
    {"day": 0, "subject": "You’re in. Here’s what lands on Fridays",
     "preheader": "One email a week, and only when prices have really dropped.",
     "photo": "price-drops-wide.jpg", "title": "Welcome to GolfPrice AI",
     "body": [
         "Thanks for joining. I’m John, and I run GolfPrice AI from the UK.",
         "Every Friday at about 4pm you’ll get the week’s real price drops on golf gear. We check prices every 6 hours across multiple UK retailers and keep our own record, so we know when something has really come down.",
         "<strong>If nothing has, we don’t send anything.</strong> A quiet Friday means you haven’t missed a thing.",
         "Got your eye on something already? Open its price page and tap “Email me when it drops”. We’ll do the watching.",
     ], "button": ("Find the one you want", "/prices/")},
    {"day": 3, "subject": "£499, now £349. Is it, though?",
     "preheader": "A ten-second check before you buy any golf club.",
     "photo": "good-price-wide.jpg", "title": "How to spot a real deal",
     "body": [
         "Say a driver is “£499, now £349”. It looks like £150 off. But if it’s been £349 since August, it isn’t a deal. It’s just the price.",
         "So look at what it cost last month, not at the price that’s crossed out. Every price page on the site has that history on a chart.",
         "Or type in any price you’ve seen, in a shop or online, and we’ll tell you if it’s good, fair or high.",
     ], "button": ("Check a price", "/price-check.html")},
    {"day": 7, "subject": "The bit that’s better with your mates",
     "preheader": "Share a price alert, run your society, play a round on your phone.",
     "photo": "fourball-wide.jpg", "title": "Bring the group chat",
     "body": [
         "This is the last of these. After today it’s just Fridays.",
         f'<strong>After the same club as a mate?</strong> <a href="{_url("/fourball/", 3)}" style="color:#2f8a1f">Fourball Alerts</a> puts one price alert in the group chat, and everyone who joins hears when it drops.',
         f'<strong>Run a golf society?</strong> <a href="{_url("/societies/", 3)}" style="color:#2f8a1f">Society HQ</a> handles the dates, the scores and who’s coming. It’s free.',
         f'<strong>Raining?</strong> <a href="{_url("/play/", 3)}" style="color:#2f8a1f">Play a few holes</a> on your phone.',
         f'And if there’s something you wish the site did, tell me. My email address is on the <a href="{_url("/about.html", 3)}" style="color:#2f8a1f">About page</a>.',
     ], "button": ("Set up a Fourball Alert", "/fourball/")},
]


def email_html(n, stop_digest, stop_all):
    e = EMAILS[n - 1]
    label, path = e["button"]
    return f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;background:#f7f8f6;font-family:Arial,Helvetica,sans-serif;color:#16241c">
<div style="display:none;max-height:0;overflow:hidden">{e['preheader']}</div>
<div style="max-width:560px;margin:0 auto;padding:28px 16px">
<p style="font-size:22px;font-weight:bold;margin:0 0 20px">Golf<span style="color:#3fae29">Price</span> AI</p>
<div style="background:#fff;border:1px solid #e7e9e5;border-radius:14px;overflow:hidden">
<img src="{SITE}/assets/photos/tools/{e['photo']}" alt="" width="558" style="display:block;width:100%;height:auto;border:0">
<div style="padding:24px 22px 26px">
<p style="font-size:26px;line-height:1.2;font-weight:bold;margin:0 0 16px">{e['title']}</p>
{''.join(map(_p, e['body']))}
<p style="margin:22px 0 0"><a href="{_url(path, n)}" style="display:inline-block;background:#16241c;color:#fff;text-decoration:none;font-weight:bold;padding:13px 22px;border-radius:10px;font-size:16px">{label}</a></p>
<p style="font-size:16px;line-height:1.55;margin:24px 0 0">John<br><span style="color:#5b665f">GolfPrice AI</span></p>
</div></div>
<p style="font-size:12px;color:#5b665f;line-height:1.55;margin:20px 0 0">You’re getting this because you joined the Friday email. We may earn a commission if you buy through links on the site; it never changes the price or what we pick.<br>
<a href="{stop_digest}" style="color:#5b665f">Stop the Friday email</a> · <a href="{stop_all}" style="color:#5b665f">Unsubscribe from all GolfPrice AI emails</a></p>
</div></body></html>"""


def progress(value):
    """'2|2027-01-18' -> (2, date). Anything we can't read counts as finished, so a bad value never restarts the series."""
    if not value:
        return 0, None
    try:
        n, day = str(value).split("|")
        return int(n), date.fromisoformat(day)
    except ValueError:
        return len(EMAILS), None


def next_email(person, start, today):
    """Which email (1 to 3) this person should get today, or None."""
    try:
        joined = date.fromisoformat(str(person.get("consent") or "")[:10])
    except ValueError:
        return None
    if not person.get("digest") or joined < start or joined > today:
        return None
    done, last = progress(person.get("welcome"))
    if done >= len(EMAILS) or (today - joined).days > GIVE_UP_DAYS:
        return None
    if last and (today - last).days < GAP_DAYS:
        return None
    return done + 1 if (today - joined).days >= EMAILS[done]["day"] else None


def good_time(now):
    uk = now.astimezone(UK)
    return uk.weekday() != 4 and uk.hour in HOURS


def run(key, secret, conf, now, call=brevo):
    today = now.astimezone(UK).date()
    start = date.fromisoformat(conf["from"])
    state = alerts.load_state()
    stamp = date.today().isoformat()          # the same day key as the other emails use
    used = state.get("sent", {}).get(stamp, 0)
    call(key, "POST", "/contacts/attributes/normal/WELCOME", {"type": "text"})   # harmless once it exists
    sent = 0
    for person in alerts.subscribers(key):
        n = next_email(person, start, today)
        if not n:
            continue
        if used + sent >= alerts.DAILY_CAP:
            print("Welcome emails: daily limit reached, the rest go tomorrow.")
            break
        who = f"/contacts/{urllib.parse.quote(person['email'], safe='')}"
        status, _ = call(key, "PUT", who, {"attributes": {"WELCOME": f"{n}|{today.isoformat()}"}})
        if status not in (200, 201, 204):
            print(f"Welcome emails: couldn't mark one as sent ({status}), so it wasn't sent.")
            continue
        stop_all = unsubscribe_link(secret, person["email"])
        status, _ = call(key, "POST", "/smtp/email", {
            "sender": alerts.SENDER, "to": [{"email": person["email"]}], "subject": EMAILS[n - 1]["subject"],
            "htmlContent": email_html(n, unsubscribe_link(secret, person["email"], DIGEST_SLUG), stop_all),
            "headers": {"List-Unsubscribe": f"<{stop_all}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"},
            "tags": ["welcome", f"welcome-{n}"]})
        if status in (200, 201, 202):
            sent += 1
        else:
            print(f"Welcome emails: a send failed ({status}).")
    if sent:
        state["sent"] = {stamp: used + sent}
        alerts.save_state(state)
    print("Welcome emails: checked.")          # no numbers: this log is public
    return sent


def main(argv):
    if len(argv) > 2 and argv[1] == "--preview":
        out = Path(argv[2])
        out.mkdir(parents=True, exist_ok=True)
        for n in range(1, len(EMAILS) + 1):
            (out / f"welcome-{n}.html").write_text(email_html(n, "#stop", "#stop-all"), encoding="utf-8")
        return 0
    try:
        conf = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        conf = {}
    if conf.get("on") is not True:
        return 0
    now = datetime.now(timezone.utc)
    key, secret = os.environ.get("BREVO_API_KEY"), os.environ.get("ALERTS_SECRET")
    if not key or not secret or not good_time(now):
        return 0
    try:
        run(key, secret, conf, now)
    except Exception as e:                      # never stops the price update
        print(f"Welcome emails: skipped this time ({type(e).__name__}).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
