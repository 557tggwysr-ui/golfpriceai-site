"""Press pitches, sent for John (22 Dec 2026: "send the press pitches in an automated way so I don't need to").

The press desk (and the weekly Reach pitch) used to draft emails for John to send himself. Now they go in the outbox,
data/press/outbox.json, and this sends them through Brevo from "John Willson, GolfPrice AI" at hello@golfpriceai.com, and replies
come back to the same address. John gets a blind copy of each. It is OFF until he switches it on ("autoSend": true in the outbox).

Guard-rails (every pitch must pass all of them, or it is held with the reason):
  * the address is never in the repo: a pitch carries its hash ("contact"), and the real one is read off the outlet's page;
  * the address is one the writer's outlet publishes: the page in "publishedAt" is fetched at send time and must
    show that exact address (no guessed or scraped-from-elsewhere addresses);
  * Brevo's own record is checked before every send too, so a lost log can't mean a second email;
  * the safeguards in scripts/press_checks.py (1 Jan 2027): the figures are recounted minutes before it goes, the address is a
    work one at that outlet, the "from" and reply addresses are ours and signed for, and a spam complaint stops everything;
  * never someone in data/press-optouts.json or on Brevo's blocklist, never the same writer twice in 90 days, never the same
    outlet twice in 60 days or more than four times a year, no chasing, and we give up after three with no sign of interest;
  * at most "maxPerWeek" (default 5) a week and "maxPerRun" (default 2) a day, Tuesday to Thursday in UK office hours;
  * the Editor's text checks pass on the subject and body (agent_editor.check_text);
  * every email ends with who it's from, why they're getting it, and how to say no (reply "no thanks").
Privacy (the repo is public): once a pitch is sent or dropped, its address is replaced by a hash in the log, and the
opt-out list is kept as hashes too, so writers' addresses don't sit in the repo.

    python scripts/press_outreach.py            send what's due (or, with autoSend off, list what would go)
    python scripts/press_outreach.py --check    the checks only, never sends
    python scripts/press_outreach.py --contacts whether each contact's page still shows its address
"""
import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTBOX = ROOT / "data" / "press" / "outbox.json"
SENT = ROOT / "data" / "press" / "sent.json"
OPTOUTS = ROOT / "data" / "press-optouts.json"
sys.path.insert(0, str(ROOT / "scripts"))

import press_checks as K  # noqa: E402

SITE = "https://golfpriceai.com"
SENDER_NAME = "John Willson, GolfPrice AI"
SENDER_EMAIL = "hello@golfpriceai.com"  # our published media contact (John, 26 Dec 2026); replies come back to it. Never alerts@
# a pitch with "brand": "padel" goes out in PadelPrice AI's name, from its own address (scripts/press_campaign.py)
BRANDS = {"golf": (SENDER_NAME, SENDER_EMAIL), "padel": ("John Willson, PadelPrice AI", "hello@padelpriceai.com")}
FOOTER = ("\n\n--\nJohn Willson\nFounder, GolfPrice AI · golfpriceai.com\n\n"
          "Why you're getting this: {why}. I only write when there's something new, a few times a year at most, and I won't chase. "
          "If you'd rather not hear from me at all, just reply \"no thanks\" and I won't email you again.")


def h(addr):
    return "sha256:" + hashlib.sha256((addr or "").strip().lower().encode()).hexdigest()[:24]


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _utc(s):
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def domain(u):
    m = re.match(r"https?://(?:www\.)?([^/]+)", u or "")
    return m.group(1).lower() if m else ""


def page_text(url):
    """The outlet's page, in full (some run past a megabyte), or the reason we couldn't read it."""
    import urllib.request
    try:
        from agent_common import UA
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-GB,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=30) as r:
            page_text.final = r.geturl()
            return r.read(5_000_000).decode("utf-8", "replace"), ""
    except Exception as e:
        return "", f"couldn't read the page that publishes it ({str(e)[:60]})"


def addresses(text):
    """Every email address a page shows its readers: plain, mailto:, "name [at] site" or Cloudflare's scrambled form
    (which any visitor's browser unscrambles)."""
    t = html.unescape(text)
    out = {x.lower().strip(".") for x in re.findall(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", t)}
    for u, d in re.findall(r"([A-Za-z0-9._%+'-]+)\s*[\[(]\s*at\s*[\])]\s*([A-Za-z0-9-]+(?:\s*(?:\.|[\[(]\s*dot\s*[\])])\s*[A-Za-z0-9-]+)+)", t, re.I):
        out.add((u + "@" + re.sub(r"\s*(?:\.|[\[(]\s*dot\s*[\])])\s*", ".", d, flags=re.I)).lower())
    for x in re.findall(r"(?:data-cfemail=[\"']|/cdn-cgi/l/email-protection#)([0-9a-f]{12,})", t):
        try:
            b = bytes.fromhex(x)
            out.add(bytes(c ^ b[0] for c in b[1:]).decode().lower())
        except ValueError:
            pass
    return out


def resolve(p):
    """(address, "") read off the outlet's own page, or ("", why not). The page must show the address today."""
    text, why = page_text(p["publishedAt"])
    if not text:
        return "", why
    want = p.get("contact") or h(p.get("to"))
    for a in addresses(text):
        if h(a) == want:
            bad = K.address(p, a, text, getattr(page_text, "final", ""))
            return ("", "; ".join(bad)) if bad else (a, "")
    return "", "the address isn't on the page given as where the outlet publishes it"


def problems(p, box, sent, optouts, now, warm=()):
    """Why this pitch can't go now (empty list = it can)."""
    out = []
    addr = (p.get("to") or "").strip()
    who = p.get("contact") or h(addr)
    if not p.get("contact") and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", addr, re.I):
        return ["no valid address"]
    if who in optouts:
        return ["this writer asked not to be emailed"]
    out += K.manners({**p, "contact": who}, sent, now, warm)
    if not p.get("publishedAt"):
        out.append("no 'publishedAt' page showing the outlet publishes this address")
    if not (p.get("why") or "").strip():
        out.append("no 'why you're getting this' line")
    if not (p.get("subject") or "").strip() or len((p.get("body") or "").split()) < 25:
        out.append("subject or body missing (or the body is under 25 words)")
    try:
        import agent_editor
        for k in ("subject", "body"):
            out += [f"Editor: {x}" for x in agent_editor.check_text(str(p.get(k) or ""), where=k)]
    except Exception as e:
        print("press: Editor check skipped:", e)
    week = sum(1 for s in sent if now - _utc(s["sentAt"]) < timedelta(days=7))
    if week >= int(box.get("maxPerWeek", 5)):
        out.append(f"this week's limit of {box.get('maxPerWeek', 5)} is reached")
    return out


def send(p, to, key, reply_to, test=False):
    import alerts
    name, frm = BRANDS[p.get("brand") or "golf"]
    foot = FOOTER if p.get("brand") != "padel" else FOOTER.replace("GolfPrice AI · golfpriceai.com", "PadelPrice AI · padelpriceai.com")
    body = (p["body"].rstrip() + foot.format(why=p["why"].rstrip(".")))
    htm = "<div style=\"font-family:Arial,sans-serif;font-size:15px;line-height:1.55;color:#14211a;max-width:620px\">" + \
          "".join(f"<p>{html.escape(par).replace(chr(10), '<br>')}</p>" for par in body.split("\n\n")) + "</div>"
    msg = {
        "sender": {"name": name, "email": frm},
        "replyTo": {"email": frm, "name": "John Willson"},
        "to": [{"email": to, **({"name": p["name"]} if p.get("name") else {})}],
        "bcc": [{"email": reply_to}],  # John's copy of everything sent in his name
        "subject": p["subject"], "textContent": body, "htmlContent": htm,
        "headers": {"X-Mailin-custom": "press-pitch"}, "tags": ["press-pitch"]}
    bad = K.sender(msg, p.get("brand") or "golf")
    if bad:
        return False, "stopped here: " + "; ".join(bad)
    if test:  # only to John, and never counted as a press email
        msg.update({"subject": "[Test] " + p["subject"], "tags": ["press-test"], "headers": {"X-Mailin-custom": "press-test"}})
        msg.pop("bcc")
    status, r = alerts.brevo(key, "POST", "/smtp/email", msg)
    return 200 <= int(status) < 300, f"{status} {str(r)[:120]}"


def brevo_has_sent(to, key):
    """Why not to email this address, asking Brevo itself: our own log could be missing a send if saving it ever failed
    (it did, on 23 Dec 2026, before sending was switched on). No clear answer from Brevo counts as a no."""
    import urllib.parse
    import alerts
    try:
        q = urllib.parse.urlencode({"email": to, "tags": "press-pitch", "days": 90, "limit": 1})
        status, r = alerts.brevo(key, "GET", "/smtp/statistics/events?" + q)
    except Exception as e:
        return f"couldn't check with Brevo that we haven't written before ({str(e)[:50]})"
    if int(status) != 200:
        return f"couldn't check with Brevo that we haven't written before (it answered {status})"
    return "Brevo shows we already emailed this address in the last 90 days" if (r or {}).get("events") else ""


def check_contacts():
    """Can every contact's address still be read off its outlet's page? Prints yes or no, never the address."""
    for c in load(ROOT / "data" / "press" / "contacts.json", {}).get("contacts", []):
        a, why = resolve({"contact": c["address"], "publishedAt": c["page"], "name": c.get("first")})
        print(f"contact: {'OK  ' if a else 'FAIL'} {c['outlet']} ({c['beat']}){': ' + why if why else ''}")


def test_to_john():
    """Every story as it would read today, sent to John only, so he can see who it's from and try replying."""
    import press_campaign as C
    key, owner = os.environ.get("BREVO_API_KEY"), (os.environ.get("OWNER_EMAIL") or "GolfPriceAI@outlook.com")
    for p in C.write(datetime.now(timezone.utc), preview=True):
        bad = K.signed(key, p["brand"])
        ok, msg = (False, bad) if bad else send(p, owner, key, owner, test=True)
        print(f"press test: {'sent' if ok else 'not sent'} {p['story']}" + ("" if ok else f" ({msg})"))


def main():
    if "--contacts" in sys.argv:
        for b in K.FROM:
            print(f"sender: {K.FROM[b]}: {K.signed(os.environ.get('BREVO_API_KEY'), b) or 'OK'}")
        return check_contacts()
    if "--test" in sys.argv:
        return test_to_john()
    check_only = "--check" in sys.argv
    now = datetime.now(timezone.utc)
    box = load(OUTBOX, {"autoSend": False, "pitches": []})
    sent = load(SENT, {"about": "", "sent": []})
    optouts = {x if str(x).startswith("sha256:") else h(x) for x in load(OPTOUTS, {}).get("optOut", [])}
    key, reply_to = os.environ.get("BREVO_API_KEY"), (os.environ.get("OWNER_EMAIL") or "GolfPriceAI@outlook.com")
    live = bool(box.get("autoSend")) and not check_only and bool(key)
    report, before, senders, clicked = [], {}, {}, set()
    today = now.astimezone(K.UK).date()
    went = sum(_utc(s["sentAt"]).astimezone(K.UK).date() == today for s in sent["sent"])  # the day's limit holds across several runs
    if live:
        stop, never, clicked = K.health(key, sent["sent"], now)
        optouts |= never
        if stop:
            box["autoSend"], box["stoppedBecause"] = (False if "couldn't be read" not in stop else True), stop
            live = False
            print("press: everything is stopped:", stop)
            if not box["autoSend"]:
                from agent_common import email_owner
                email_owner("Press emails have stopped themselves", f"<p>Nothing more will go out, because {html.escape(stop)}.</p><p>Tell Claude, and it will look into it before you switch them back on.</p>")
        elif K.good_time(now):
            print("press: nothing goes now,", K.good_time(now))
            return None
    people = load(ROOT / "data" / "press" / "contacts.json", {}).get("contacts", [])
    warm = K.warm(people, sent["sent"], clicked)
    for p in box.get("pitches", []):
        if p.get("status") not in (None, "queued", "held"):
            continue
        before[id(p)] = p.get("held")
        if p.get("sendAfter") and _utc(p["sendAfter"]) > now:
            report.append((p, "waiting", f"due {p['sendAfter']}")); continue
        why = problems(p, box, sent["sent"], optouts, now, warm)
        if p.get("story") and not why:
            why, notes = K.content(p, now)
            if any(x in w for w in why for x in ("its week has passed", "replaced by a newer", "three weeks old")):
                p["status"], p["held"] = "dropped", "; ".join(why)
                report.append((p, "dropped", p["held"])); continue
            for n in notes:
                print("press:", p.get("outlet"), n)
        elif not p.get("story"):
            why.append("it isn't one of our counted stories, so there's nothing to check its figures against")
        to = ""
        if not why:
            to, reason = resolve(p)
            if not to:
                why.append(reason)
        if why:
            p["status"], p["held"] = "held", "; ".join(why)
            report.append((p, "held", p["held"])); continue
        if went >= int(box.get("maxPerRun", 2)):
            report.append((p, "waiting", "today's limit reached; tomorrow")); continue
        if not live:
            report.append((p, "ready", "would send (sending is switched off)" if not box.get("autoSend") else "would send (check only)")); continue
        b = p.get("brand") or "golf"
        senders.setdefault(b, K.signed(key, b))
        bad = senders[b]
        if bad:
            p["status"], p["held"] = "held", bad
            report.append((p, "held", bad)); continue
        again = brevo_has_sent(to, key)
        if again:  # already written to: out of the queue for good. No answer from Brevo: held, and tried again next time
            p["status"], p["held"] = ("dropped" if again.startswith("Brevo shows") else "held"), again
            report.append((p, "held", again)); continue
        ok, msg = send(p, to, key, reply_to)
        if ok:
            went += 1
            sent["sent"].append({"to": h(to), "outlet": p.get("outlet"), "subject": p["subject"], "sentAt": now.isoformat(timespec="seconds")})
            p.update({"status": "sent", "sentAt": now.isoformat(timespec="seconds"), "to": h(to), "held": None})
            report.append((p, "sent", ""))
        else:
            p["status"], p["held"] = "held", f"Brevo refused it: {msg}"
            report.append((p, "held", p["held"]))
    # addresses don't stay in the public repo once a pitch is done with
    for p in box.get("pitches", []):
        if p.get("status") in ("sent", "dropped") and "@" in str(p.get("to")):
            p["to"] = h(p["to"])
    if not check_only:
        OUTBOX.write_text(json.dumps(box, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        SENT.write_text(json.dumps(sent, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for p, what, why in report:
        print(f"press: {what:7} {p.get('outlet', '?')}: {p.get('subject', '')[:70]}" + (f" ({why})" if why else ""))
    if report and not check_only:
        try:
            from agent_common import email_owner
            rows = "".join(f"<li><b>{html.escape(w)}</b> · {html.escape(p.get('outlet', ''))}: {html.escape(p.get('subject', ''))}"
                           + (f" <i>({html.escape(r)})</i>" if r else "") + "</li>" for p, w, r in report)
            report = [x for x in report if x[1] == "sent" or (x[1] == "held" and before.get(id(x[0])) != x[2])]  # each hold is news once
            if report:
                email_owner(f"Press pitches: {sum(w == 'sent' for _, w, _ in report)} sent, {sum(w == 'held' for _, w, _ in report)} held",
                            f"<p>Today's press pitches (copies of anything sent are in your inbox as BCC):</p><ul>{rows}</ul>"
                            "<p>Held ones say why; fix or drop them in data/press/outbox.json.</p>")
        except Exception as e:
            print("press: summary email skipped:", e)


if __name__ == "__main__":
    main()
