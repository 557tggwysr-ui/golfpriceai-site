"""A monthly "what we sent you" note for each padel shop that lets us use its name (2 Jan 2027). White-hat.

It writes the email, John forwards it if he likes it: nothing ever goes to a shop from here. The figures come from Awin and
only ever appear in that one private email, never in the repo or the log.
"""
import html
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import email_owner, now
from morning_email import sales, shops

ROOT = Path(__file__).resolve().parent.parent
PARTNERS = {"132473": ("Davor", "Diego", "https://padelpriceai.com/rackets/davor-edge-2026/", "davor"),
            "122300": ("PadelDogs", "Sam", "https://padelpriceai.com/rackets/", "padeldogs")}
MONTHS = "January February March April May June July August September October November December".split()
WORTH_SENDING = 10
e = html.escape
many = lambda n, one, more=None: f"{n:,} {one if n == 1 else more or one + 's'}"


def last_month(today):
    end = today.replace(day=1) - timedelta(days=1)
    return end.replace(day=1), end


def our_posts(tag, start, end):
    """Posts about them that really went out on Instagram in the month."""
    try:
        posts = json.loads((ROOT / "data/padel-posts.json").read_text(encoding="utf-8"))
        posts = posts["posts"] if isinstance(posts, dict) else posts
        from padel_post import load_state
        out = load_state()["posted"]
    except (OSError, ValueError, KeyError):
        return []
    return [p["title"] for p in posts if p["id"] in out and str(start) <= out[p["id"]]["at"][:10] <= str(end) and tag in (p["id"] + " " + p["title"]).lower()]


def letter(name, who, page, clicks, orders, posts, month, before=None):
    """The note itself, as plain lines. It says what happened, including when that's not much."""
    out = [f"Hi {who},", "", f"Here’s what PadelPrice AI sent {name} in {month}:", "", f"• {many(clicks, 'visit')} to your site" + (f" ({before:,} the month before)" if before else ""),
           f"• {many(orders, 'order')} so far, by Awin’s count" if orders else "• No orders yet, by Awin’s count"]
    if posts:
        out.append(f"• {many(len(posts), 'Instagram post')} about you: {', '.join(posts)}")
    out += ["", f"Your rackets are here: {page}", "", "If a price or a photo is wrong, tell me and I’ll put it right the same day. And if you have something new coming, I’d love to have it on the site the day it’s out.", "", "Thanks,", "John", "PadelPrice AI"]
    return out


def main():
    today = date.fromisoformat(os.environ["REPORT_DAY"]) if os.environ.get("REPORT_DAY") else now().date()
    (a, b), month = last_month(today), MONTHS[last_month(today)[0].month - 1]
    pa, pb = last_month(a)
    rows, seen, old = sales(a, b), shops(a, b), shops(pa, pb)
    if rows is None or not seen:
        print("Awin couldn't be read, so there's no report. Run it again later.")
        return 1
    blocks = []
    for sid, (name, who, page, tag) in PARTNERS.items():
        clicks = int(seen.get(sid, ("", 0))[1])
        orders = sum(1 for r in rows if r["shop"] == sid and r["status"] != "declined")
        text = letter(name, who, page, clicks, orders, our_posts(tag, a, b), month, int(old.get(sid, ("", 0))[1]))
        quiet = clicks < WORTH_SENDING and not orders
        blocks.append(f"<h2 style='font-size:19px;margin:26px 0 6px'>{e(name)}</h2><p style='margin:0 0 10px'>{'Too quiet to send this month. Keep it for yourself.' if quiet else 'Ready to send. Copy the box below into your reply to ' + e(who) + '.'}</p>"
                      f"<div style='background:#E9EFFD;border-radius:12px;padding:16px 18px'>{'<br>'.join(e(x) for x in text)}</div>")
    email_owner(f"{month}: what we sent Davor and PadelDogs", "<div style='font:16px/1.5 Arial,sans-serif;color:#0B1530;max-width:560px'><p>Two notes for you to send, if you’d like to. Nothing has gone to either shop.</p>" + "".join(blocks) + "</div>")
    print("Partner notes written for", month)
    return 0


if __name__ == "__main__":
    sys.exit(main())
