"""Writes the monthly press pitches, so John doesn't have to (24 Dec 2026).

When a new UK Golf Price Report is out (prices/watch/<month>/facts.json, the 1st of the month), this writes one short,
tailored pitch per outlet from the report's own figures and puts it in the outbox for the next sending day. The day
before, John gets every pitch by email, so he can read it or stop it; doing nothing sends it. press_outreach.py does the
sending and holds the guard-rails (90 days per writer, 30 per outlet, 5 a week, opt-outs, the Editor's text checks).

  * Who: data/press/contacts.json, companies' published press contacts only, stored as hashes.
  * One pitch per outlet per edition. The writer who has waited longest goes first, so nobody hears from us monthly.
  * What: the "news" or "gear" version. Only figures from the edition; no quote is made up for John (his own words are
    used if data/press-quotes.json has them for that month).
  * No news, no email: if fewer than 5% of models got cheaper, nothing is written.

    python scripts/press_writer.py             write what's due
    python scripts/press_writer.py --preview   print the pitches for the latest edition, change nothing
    python scripts/press_writer.py --hash a@b  the hash to put in contacts.json
"""
import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import press_outreach as PO  # noqa: E402

CONTACTS = ROOT / "data" / "press" / "contacts.json"
WATCH = ROOT / "prices" / "watch"
QUOTES = ROOT / "data" / "press-quotes.json"
FRESH_DAYS, MIN_SHARE = 12, 0.05
PITCH_MONTHS = (1, 5, 9)  # the report goes to writers three times a year, so the seasonal stories have room and nobody hears from us too often
JUNIOR = re.compile(r"\b(junior|youth|kids?|ladies|women'?s?)\b", re.I)


def latest():
    eds = sorted((d for d in WATCH.iterdir() if (d / "facts.json").exists()), reverse=True) if WATCH.exists() else []
    return json.loads((eds[0] / "facts.json").read_text(encoding="utf-8")) if eds else None


def gbp(n):
    return f"£{n:,.2f}".replace(".00", "")


def figures(f, beat):
    """The three or four facts worth a writer's time, as plain lines."""
    cats = [c for c in f.get("categories", []) if c["models"] >= 20 and c["fell"]]
    cats.sort(key=lambda c: -c["fell"] / c["models"])
    out = []
    if beat == "gear":
        out += [f"{c['label']}: {c['fell']} of {c['models']} models got cheaper" for c in cats[:3]]
    elif cats:
        c = cats[0]
        out.append(f"{c['label']} had the most cuts: {c['fell']} of {c['models']} models got cheaper")
    falls = [x for x in f.get("top_falls", []) if not JUNIOR.search(x["name"])]
    for x in falls[:2 if beat == "gear" else 1]:
        unit = x.get("unit") or ""
        out.append(f"{x['name']}: down {abs(x['pct'])}%, from {gbp(x['from'])} to {gbp(x['to'])}{unit}")
    if f.get("at_low"):
        out.append(f"{f['at_low']:,} models ended the month at the lowest price we've recorded")
    return out


def pitch(f, c):
    share, month = f["fell"] / f["models"], f["name"]
    hello = f"Hi {c['first']}," if c.get("first") else "Hello,"
    url = f"{PO.SITE}/prices/watch/{f['month']}/"
    lines = "\n".join("• " + x for x in figures(f, c["beat"]))
    try:
        q = json.loads(QUOTES.read_text(encoding="utf-8")).get(f["month"])
    except (OSError, ValueError):
        q = None
    quote = f"\n\nIf a quote helps, here's mine: \"{q['text']}\"" if q else ""
    if c["beat"] == "trade":
        subject = f"What UK golf shops did with prices in {month}"
        opening = (f"Here's how golf retail pricing moved in {month}, in case it's useful to your readers in the trade. Of the {f['models']:,} models we track "
                   f"across multiple UK retailers, {f['fell']:,} fell in price, {f['rose']:,} went up and {f['flat']:,} didn't move.")
        tail = "I can split this by category or price band if that suits you better."
    elif c["beat"] == "gear":
        subject = f"Which golf kit actually got cheaper in {month}"
        opening = ("If you're putting together anything on golf kit prices, these figures might save you some digging. We record what "
                   f"{f['models']:,} models really sell for across multiple UK retailers, every six hours, so a fall here is a real one "
                   "and not a change to the full price beside it.")
        tail = "I can pull the same figures for a single brand, category or price band if that's more useful to you."
    else:
        subject = f"{f['fell']:,} of {f['models']:,} golf models got cheaper in {month}"
        opening = (f"Your readers may be wondering whether golf kit is getting any cheaper. In {month}, {share:.0%} of it did: "
                   f"{f['fell']:,} of the {f['models']:,} models we track fell in price and {f['rose']:,} went up. We check multiple UK "
                   "retailers every six hours and compare what each model actually sold for.")
        tail = "If a different angle would suit you better, tell me what you need and I'll pull the numbers."
    body = (f"{hello}\n\n{opening}\n\n{lines}{quote}\n\nThe full report, charts and data are here, free to use with a credit:\n{url}\n\n{tail}")
    return {"story": f"report-{f['month']}", "contact": c["address"], "name": c.get("first", ""), "outlet": c["outlet"],
            "publishedAt": c["page"], "why": c["why"], "beat": c["beat"], "subject": subject, "body": body}


def choose(contacts, sent, optouts, now):
    """One contact per outlet: free to be written to today, and the one who has waited longest."""
    last, warm = {}, PO.K.warm(contacts, sent, set())
    for s in sent:
        last[s.get("to")] = max(last.get(s.get("to"), ""), s["sentAt"])
    out = {}
    for c in contacts:
        if c["address"] in optouts or c.get("off") or (c.get("restUntil") and PO._utc(c["restUntil"]) > now):
            continue
        w = last.get(c["address"], "")
        if PO.K.manners({"contact": c["address"], "outlet": c["outlet"]}, sent, now, warm):
            continue
        if c["outlet"] not in out or w < out[c["outlet"]][0]:
            out[c["outlet"]] = (w, c)
    return [c for _, c in out.values()]


def next_send(now):
    """The next Tuesday, Wednesday or Thursday, at least a day away."""
    d = now + timedelta(days=1)
    while d.weekday() not in (1, 2, 3):
        d += timedelta(days=1)
    return d.replace(hour=10, minute=0, second=0, microsecond=0)


def write(now, preview=False):
    f = latest()
    if not f or not f.get("models"):
        return []
    age = (now.date() - datetime.fromisoformat(f["published"]).date()).days if f.get("published") else 999
    if not preview and (now.month not in PITCH_MONTHS or age > FRESH_DAYS or f["fell"] / f["models"] < MIN_SHARE):
        return []
    box = PO.load(PO.OUTBOX, {"autoSend": False, "pitches": []})
    sent = PO.load(PO.SENT, {"sent": []})["sent"]
    opt = {x if str(x).startswith("sha256:") else PO.h(x) for x in PO.load(PO.OPTOUTS, {}).get("optOut", [])}
    contacts = [c for c in json.loads(CONTACTS.read_text(encoding="utf-8"))["contacts"] if c.get("brand", "golf") == "golf" and c["beat"] != "women"]
    if preview:
        return [pitch(f, c) for c in contacts]
    if f["month"] in box.get("written", []):
        return []
    new = [dict(pitch(f, c), sendAfter=next_send(now).isoformat()) for c in choose(contacts, sent, opt, now)]
    box["pitches"] = [p for p in box.get("pitches", []) if p.get("status") not in ("sent", "dropped")] + new
    box["written"] = (box.get("written", []) + [f["month"]])[-24:]
    PO.OUTBOX.write_text(json.dumps(box, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if new:
        from agent_common import email_owner
        on = bool(box.get("autoSend"))
        when = next_send(now).strftime("%A %-d %B")
        cards = "".join(f"<div style=\"border:1px solid #dfe4dc;border-radius:12px;padding:14px 18px;margin:14px 0\">" + PO.K.passport(p) + f"<h3 style=\"margin:4px 0 8px\">{html.escape(p['subject'])}</h3>"
                        f"<p style=\"white-space:pre-line;margin:0\">{html.escape(p['body'])}</p></div>" for p in new)
        intro = (f"These go out from {when}, two a day at most. Each is recounted and checked again just before it goes, and held if anything is wrong. You don't need to do anything. To stop them, open "
                 "<a href=\"https://github.com/557tggwysr-ui/golfpriceai-site/edit/main/data/press/outbox.json\">the outbox</a>, change "
                 "<code>\"autoSend\": true</code> to <code>false</code> and commit." if on else
                 "Sending is switched off, so these won't go anywhere until you turn it on.")
        email_owner(f"Press pitches {'going out ' + when if on else 'drafted (sending is off)'}: {len(new)}",
                    f"<div style=\"font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#14211a;max-width:620px\"><p>{intro}</p>{cards}</div>")
    return new


if __name__ == "__main__":
    if "--hash" in sys.argv:
        print(PO.h(sys.argv[sys.argv.index("--hash") + 1]))
    else:
        ps = write(datetime.now(timezone.utc), preview="--preview" in sys.argv)
        print(f"press writer: {len(ps)} pitch(es)")
        if "--preview" in sys.argv:
            for p in ps:
                print(f"\n=== {p['outlet']}\nSubject: {p['subject']}\n\n{p['body']}{PO.FOOTER.format(why=p['why'])}")
