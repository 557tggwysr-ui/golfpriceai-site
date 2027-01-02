"""John's calendar feed (2 Jan 2027): every golf and padel post, and his own jobs, in the calendar on his phone. He subscribes
once (webcal://golfpriceai.com/social/calendar.ics) and it keeps itself up to date. It's a public file, so it only holds what
the public post plans already say, plus data/john-dates.json, which is never private. Made each time the post pack is written."""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
LONDON, UTC = ZoneInfo("Europe/London"), ZoneInfo("UTC")


def esc(s):
    return re.sub(r"([\\;,])", r"\\\1", str(s or "")).replace("\n", "\\n")


def fold(line):
    """No line over 75 bytes: the calendar rule. Never splits a letter in two."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > 73:
            out.append(cur); cur = " "
        cur += ch
    return "\r\n".join(out + [cur])


def event(uid, day, hhmm, title, note="", mins=15, every=None, alarm=None):
    at = datetime.fromisoformat(f"{day}T{hhmm}").replace(tzinfo=LONDON)
    f = lambda d: d.strftime("%Y%m%dT%H%M%S")
    lines = ["BEGIN:VEVENT", f"UID:{uid}@golfpriceai.com", "DTSTAMP:20270102T000000Z"]
    if every:  # a repeating job keeps its clock time when the clocks change
        lines += [f"DTSTART;TZID=Europe/London:{f(at)}", f"DTEND;TZID=Europe/London:{f(at + timedelta(minutes=mins))}", f"RRULE:FREQ={'DAILY' if every == 'day' else 'WEEKLY'}"]
    else:
        lines += [f"DTSTART:{f(at.astimezone(UTC))}Z", f"DTEND:{f((at + timedelta(minutes=mins)).astimezone(UTC))}Z"]
    lines += ["SUMMARY:" + esc(title)] + (["DESCRIPTION:" + esc(note)] if note else []) + ["TRANSP:TRANSPARENT"]
    if alarm is not None:
        lines += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + esc(title), f"TRIGGER:-PT{alarm}M", "END:VALARM"]
    return lines + ["END:VEVENT"]


def clock(s, default="12:30"):
    m = re.search(r"\d\d:\d\d", str(s or ""))
    return m[0] if m else default


TZ = """BEGIN:VTIMEZONE
TZID:Europe/London
BEGIN:STANDARD
DTSTART:19961027T020000
RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU
TZOFFSETFROM:+0100
TZOFFSETTO:+0000
TZNAME:GMT
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:19810329T010000
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU
TZOFFSETFROM:+0000
TZOFFSETTO:+0100
TZNAME:BST
END:DAYLIGHT
END:VTIMEZONE""".split("\n")


def feed(golf, padel, jobs, today):
    since = str(today - timedelta(days=7))
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//GolfPrice AI//Posts and jobs//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
           "X-WR-CALNAME:GolfPrice AI posts and jobs", "X-WR-TIMEZONE:Europe/London", "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H"] + TZ
    for p in sorted(golf, key=lambda p: (p["date"], p.get("slot") or "")):
        if p.get("skipped") or p["date"] < since:
            continue
        t = p.get("times") or {}
        out += event("golf-" + p["id"], p["date"], clock(t.get("Instagram") or p.get("slot")), "⛳ " + str(p.get("headline") or p.get("hook") or p["id"]).strip(),
                     "\n".join(["Instagram and Bluesky post themselves once ticked.", "TikTok: " + clock(t.get("TikTok")) + ", by hand or scheduled."]))
    for p in padel:
        if p.get("skipped") or p["date"] < since:
            continue
        out += event("padel-" + p["id"], p["date"], clock(p.get("time")), "🎾 " + str(p.get("title") or p["id"]), p.get("kind") or "")
    for i, j in enumerate(jobs):
        out += event("job-" + re.sub(r"[^a-z0-9]+", "-", j["title"].lower()).strip("-")[:50], j["date"], j["time"], "✅ " + j["title"], j.get("note"), j.get("mins", 15), j.get("every"), 0)
    return "\r\n".join(fold(x) for x in out + ["END:VCALENDAR"]) + "\r\n"


def build(root=ROOT, today=None, plan=None):
    load = lambda p: json.loads((root / p).read_text(encoding="utf-8"))
    text = feed((plan or load("data/agents/content-plan.json"))["posts"], load("data/padel-posts.json")["posts"], load("data/john-dates.json")["jobs"], today or datetime.now(LONDON).date())
    (root / "social/calendar.ics").write_bytes(text.encode("utf-8"))
    return text


if __name__ == "__main__":
    print(build().count("BEGIN:VEVENT"), "things in the calendar")
