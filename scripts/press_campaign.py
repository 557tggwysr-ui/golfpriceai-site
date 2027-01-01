"""The year's press stories, written from our own prices (John, 1 Jan 2027: "create an automated campaign to get us into news
outlets for golf and a strategy for Padel once we have data. Must be fully automated emails").

press_writer.py sends the monthly report. This adds stories for the weeks when golf is in the news anyway. Each one counts what
has really happened to prices, so it tells the truth whichever way the numbers fall ("only 9 in 100" is a story too). Same outbox,
same guard-rails (press_outreach.py), and John gets a copy the day before anything goes.

  Golf    winter (Feb), starting golf (March), the Masters (April), Father's Day (June), The Open (July), Black Friday (November)
  Padel   what an hour on court costs (Feb, May, Aug, Nov). Off until "padelOn": true in the outbox, because Brevo has to be
          allowed to send from padelpriceai.com first.

    python scripts/press_campaign.py             write what's due
    python scripts/press_campaign.py --preview   print every story as it would read today, change nothing
"""
import csv
import html
import io
import json
import re
import statistics
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import press_outreach as PO  # noqa: E402
import press_writer as PW  # noqa: E402

COURTS = "https://padelpriceai.com/data/padel-court-prices-uk.csv"
NAMES = {"driver": "drivers", "wood": "fairway woods", "hybrid": "hybrids", "irons": "iron sets", "wedge": "wedges", "putter": "putters", "ball": "golf balls",
         "bag": "golf bags", "set": "package sets", "electric-trolley": "electric trolleys", "rangefinder": "rangefinders", "gps-watch": "GPS watches"}
CLUBS = ("driver", "wood", "hybrid", "irons", "wedge", "putter")


def models():
    return [m for m in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"] if not m.get("preowned") and m["type"] in NAMES]


def then(m, day):
    v = None
    for d, p in m.get("history") or []:
        if d <= str(day):
            v = p
    return v


def count(ms, today, days, types=None):
    """How many models are cheaper than `days` ago, counting only those we were already tracking then and still see in stock."""
    rows = []
    for m in ms:
        if types and m["type"] not in types:
            continue
        a, b = then(m, today - timedelta(days=days)), m.get("minPrice")
        if a and b:
            rows.append((m, float(a), float(b)))
    fell = [r for r in rows if r[2] <= r[1] - max(1, r[1] * .02)]
    return rows, fell


def best(ms, today, days, types):
    """The category with the biggest share of real falls (20 models or more)."""
    out = []
    for t in types:
        rows, fell = count(ms, today, days, (t,))
        if len(rows) >= 20 and fell:
            out.append((len(fell) / len(rows), t, len(fell), len(rows)))
    return max(out) if out else None


def top(fell):
    """A believable big fall to name: two shops or more, 10% to 35% (more than that is often a wrong listing), over £60, never junior."""
    ok = [(1 - b / a, m, a, b) for m, a, b in fell if .10 <= 1 - b / a <= .35 and a >= 60 and len(m.get("retailers") or {}) > 1 and not PW.JUNIOR.search(m["name"])]
    return max(ok, key=lambda x: x[0]) if ok else None


def in_100(a, b):
    return round(100 * a / b)


def falls_story(ms, today, days, types, when, subject, opening, tail, url):
    rows, fell = count(ms, today, days, types)
    if len(rows) < 200:
        return None
    n, b, t = in_100(len(fell), len(rows)), best(ms, today, days, types), top(fell)
    if not n:
        return None
    lines = [f"{len(fell):,} of {len(rows):,} models cost less than they did {when}"]
    if b:
        lines.append(f"{NAMES[b[1]][0].upper() + NAMES[b[1]][1:]} had the most cuts: {b[2]} of {b[3]}")
    if t:
        lines.append(f"{t[1]['name']}: down {round(t[0] * 100)}%, from {PW.gbp(t[2])} to {PW.gbp(t[3])}")
    say = f"Only {n}" if n < 25 else f"{n}"
    return {"subject": subject.format(say=say), "opening": opening.format(say=say, n=n), "lines": lines, "url": url, "tail": tail}


HOW = "We check multiple UK retailers every six hours and compare each model with its own past price, so a made-up \"was\" price can't flatter it."


def winter(ms, today):
    days = (today - date(today.year - 1, 10, 31)).days
    return falls_story(ms, today, days, CLUBS, "at the end of October", "{say} in every 100 golf clubs are cheaper than before winter",
                       "If you're telling readers when to buy, this might help. We checked whether winter has made golf clubs any cheaper. {say} in every 100 clubs we track cost less now than at the end of October. " + HOW,
                       "I can break this down by brand or club type if that helps.", f"{PO.SITE}/prices/drops/")


def start(ms, today):
    d = json.loads((ROOT / "data" / "start-golf.json").read_text(encoding="utf-8"))
    items = d["easy"]["items"]
    if str(today) < d["updated"] or (today - date.fromisoformat(d["updated"])).days > 7:
        return None
    return {"subject": f"What it costs to start golf this spring: {PW.gbp(d['total'])}",
            "opening": f"The clocks are about to change, and some of your readers will be thinking about taking up golf. A new player can get everything needed for {PW.gbp(d['total'])}, all of it brand new, at today's lowest UK prices.",
            "lines": [f"{i['item']}: {i['name']}, {PW.gbp(i['price'])}" for i in items[:5]], "url": d["page"],
            "tail": "The page updates itself every six hours, so the total will be right on the day you use it. I can also price a version for women, juniors or left-handers."}


def masters(ms, today):
    return falls_story(ms, today, 28, CLUBS, "four weeks ago", "{say} in every 100 golf clubs are cheaper for Masters week",
                       "It's Masters week, when a lot of golfers start thinking about new clubs and shops know it. {say} in every 100 clubs we track are cheaper than they were four weeks ago. " + HOW,
                       "I can send the same count for any one brand.", f"{PO.SITE}/prices/drops/")


def fathers(ms, today):
    gifts = [m for m in ms if m["type"] not in CLUBS + ("set",) and m.get("minPrice") and m["minPrice"] <= 50 and len(m.get("history") or []) >= 3]
    low = [m for m in gifts if m["minPrice"] <= min(p for _, p in m["history"]) + .005 and max(p for _, p in m["history"]) > m["minPrice"] * 1.05]
    if len(gifts) < 60 or len(low) < 5:
        return None
    low.sort(key=lambda m: m["minPrice"] / max(p for _, p in m["history"]))
    good = [m for m in low if len(m.get("retailers") or {}) > 1 and not PW.JUNIOR.search(m["name"])][:3] or low[:3]
    return {"subject": f"{len(low)} golf gifts under £50 at their lowest price for Father's Day",
            "opening": f"Father's Day is on Sunday 20 June, and golf is an easy present to overpay for. We looked at {len(gifts)} gifts under £50, and {len(low)} of them are at the lowest price we've recorded.",
            "lines": [f"{m['name']}: {PW.gbp(m['minPrice'])}" for m in good], "url": f"{PO.SITE}/prices/golf-gifts/",
            "tail": "Every price was the lowest on sale in the UK this morning. I can send a longer list, or one under £25."}


def the_open(ms, today):
    days = (today - date(today.year, 1, 2)).days
    return falls_story(ms, today, days, CLUBS, "at the start of January", "{say} in every 100 golf clubs cost less now than in January",
                       "With The Open at St Andrews next week, here's something for anyone tempted by new clubs. {say} in every 100 we track cost less today than they did at the start of January. " + HOW,
                       "I can say which brands have moved most, or least.", f"{PO.SITE}/prices/drops/")


def black_friday(ms, today):
    return falls_story(ms, today, 28, tuple(NAMES), "four weeks ago", "{say} in every 100 golf products are really cheaper for Black Friday",
                       "The Black Friday sales are on, so we compared today's prices with what the same products cost four weeks ago, before the sales began. {say} in every 100 are cheaper. " + HOW,
                       "We'll keep counting through Cyber Monday, so I can send fresh figures on the day.", f"{PO.SITE}/prices/black-friday/")


def courts(text, today):
    rows = [r for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))) if r.get("peak_gbp_per_hour")]
    if len(rows) < 25 or not any((today - date.fromisoformat(r["read_on"])).days < 75 for r in rows):
        return None
    peak = sorted(float(r["peak_gbp_per_hour"]) for r in rows)
    both = [(float(r["peak_gbp_per_hour"]), float(r["off_peak_gbp_per_hour"])) for r in rows if r.get("off_peak_gbp_per_hour")]
    save = [a - b for a, b in both if b < a]
    lo, hi = (f(rows, key=lambda r: float(r["peak_gbp_per_hour"])) for f in (min, max))
    mid = statistics.median(peak)
    return {"subject": f"An hour of padel costs anywhere from {PW.gbp(peak[0])} to {PW.gbp(peak[-1])} a court",
            "opening": f"Padel players often ask whether their club is dear. We read the court prices that {len(rows)} UK venues publish. The middle one charges {PW.gbp(mid)} an hour at peak times, or {PW.gbp(round(mid / 4, 2))} each between four.",
            "lines": [f"Lowest at peak: {PW.gbp(peak[0])} an hour ({lo['place']})", f"Highest at peak: {PW.gbp(peak[-1])} an hour ({hi['place']})"]
            + ([f"{len(save)} of {len(both)} venues charge less off-peak, typically by {PW.gbp(statistics.median(save))}"] if save else []),
            "url": "https://padelpriceai.com/court-prices/", "tail": "The full list, with a link to each venue's own price page, is free to download and use with a credit. If a venue you know is missing, tell me and I'll add it."}


#        id              from      to       who it suits                     how it's made
GOLF = [("winter", (2, 9), (2, 25), ("gear", "trade", "news"), winter), ("start-golf", (3, 16), (3, 31), ("news", "gear", "women"), start),
        ("masters", (4, 5), (4, 8), ("gear", "news", "trade"), masters), ("fathers-day", (6, 1), (6, 10), ("gear", "news", "women"), fathers),
        ("the-open", (7, 5), (7, 9), ("gear", "news", "trade"), the_open), ("black-friday", (11, 23), (11, 26), ("gear", "news", "trade", "women"), black_friday)]
PADEL = [(f"courts-{m}", (m, 2), (m, 20), ("padel",), courts) for m in (2, 5, 8, 11)]


def body(s, c):
    hello = f"Hi {c['first']}," if c.get("first") else "Hello,"
    return f"{hello}\n\n{s['opening']}\n\n" + "\n".join("• " + x for x in s["lines"]) + f"\n\nIt's all here, free to use with a credit:\n{s['url']}\n\n{s['tail']}"


def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "GolfPriceAI/1.0 (+https://golfpriceai.com)"}), timeout=30) as r:
        return r.read().decode("utf-8-sig", "replace")


def write(now, preview=False, courts_csv=None):
    today, box = now.date(), PO.load(PO.OUTBOX, {"autoSend": False, "pitches": []})
    sent = PO.load(PO.SENT, {"sent": []})["sent"]
    opt = {x if str(x).startswith("sha256:") else PO.h(x) for x in PO.load(PO.OPTOUTS, {}).get("optOut", [])}
    people = json.loads(PW.CONTACTS.read_text(encoding="utf-8"))["contacts"]
    waiting = {p.get("outlet") for p in box.get("pitches", []) if p.get("status") in (None, "queued", "held")}
    ms, out = models(), []
    for brand, stories in (("golf", GOLF), ("padel", PADEL)):
        if brand == "padel" and not (box.get("padelOn") or preview):
            continue
        for sid, a, b, beats, make in stories:
            key = f"{sid}-{today.year}"
            due = date(today.year, *a) <= today <= date(today.year, *b)
            if not preview and (not due or key in box.get("written", [])):
                continue
            try:
                s = make(courts_csv if courts_csv is not None else fetch(COURTS), today) if make is courts else make(ms, today)
            except Exception as e:
                print(f"press story {sid}: couldn't be worked out ({e!r:.100})"); continue
            if not s:
                print(f"press story {sid}: not enough to say, so nothing's written"); continue
            mine = [c for c in people if c.get("brand", "golf") == brand and c["beat"] in beats]
            who = mine[:1] if preview else [c for c in PW.choose(mine, sent, opt, now) if c["outlet"] not in waiting]
            new = [{"story": key, "brand": brand, "contact": c["address"], "name": c.get("first", ""), "outlet": c["outlet"], "publishedAt": c["page"], "why": c["why"],
                    "subject": s["subject"], "body": body(s, c), "sendAfter": PW.next_send(now).isoformat()} for c in who]
            out += new; waiting |= {c["outlet"] for c in who}
            if not preview:
                box["written"] = (box.get("written", []) + [key])[-40:]
    if preview or not out:
        if not preview:
            PO.OUTBOX.write_text(json.dumps(box, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return out
    box["pitches"] = [p for p in box.get("pitches", []) if p.get("status") not in ("sent", "dropped")] + out
    PO.OUTBOX.write_text(json.dumps(box, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    from agent_common import email_owner
    when = PW.next_send(now).strftime("%A %-d %B")
    cards = "".join(f"<div style=\"border:1px solid #dfe4dc;border-radius:12px;padding:14px 18px;margin:14px 0\">" + PO.K.passport(p) +
                    f"<h3 style=\"margin:4px 0 8px\">{html.escape(p['subject'])}</h3><p style=\"white-space:pre-line;margin:0\">{html.escape(p['body'])}</p></div>" for p in out)
    email_owner(f"Press stories going out from {when}: {len(out)}" if box.get("autoSend") else f"Press stories drafted (sending is off): {len(out)}",
                "<div style=\"font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#14211a;max-width:620px\"><p>You don't need to do anything. Each is recounted and checked again just before it goes, and held if anything is wrong. To stop them, open "
                "<a href=\"https://github.com/557tggwysr-ui/golfpriceai-site/edit/main/data/press/outbox.json\">the outbox</a>, change <code>\"autoSend\": true</code> to <code>false</code> and commit.</p>" + cards + "</div>")
    return out


if __name__ == "__main__":
    ps = write(datetime.now(timezone.utc), preview="--preview" in sys.argv)
    print(f"press campaign: {len(ps)} pitch(es)")
    if "--preview" in sys.argv:
        for p in ps:
            print(f"\n=== {p['story']} ({p['outlet']})\nSubject: {p['subject']}\n\n{p['body']}")
