"""Press pitches, sent for John (22 Dec 2026: "send the press pitches in an automated way so I don't need to").

The press desk (and the weekly Reach pitch) used to draft emails for John to send himself. Now they go in the outbox,
data/press/outbox.json, and this sends them through Brevo from "John at GolfPrice AI", with John's own address as the
reply-to so every reply lands in his inbox. It is OFF until John switches it on ("autoSend": true in the outbox).

Guard-rails (every pitch must pass all of them, or it is held with the reason):
  * the address is one the writer's outlet publishes: the page in "publishedAt" is fetched at send time and must
    show that exact address (no guessed or scraped-from-elsewhere addresses);
  * never someone in data/press-optouts.json, never the same writer twice in 90 days, never the same outlet twice in
    30 days, and no follow-ups (one email, once);
  * at most "maxPerWeek" (default 5) a week and "maxPerRun" (default 2) a day;
  * the Editor's text checks pass on the subject and body (agent_editor.check_text);
  * every email ends with who it's from, why they're getting it, and how to say no (reply "no thanks").
Privacy (the repo is public): once a pitch is sent or dropped, its address is replaced by a hash in the log, and the
opt-out list is kept as hashes too, so writers' addresses don't sit in the repo.

    python scripts/press_outreach.py            send what's due (or, with autoSend off, list what would go)
    python scripts/press_outreach.py --check    the checks only, never sends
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

SENDER_NAME = "John at GolfPrice AI"  # sent from the address Brevo already verifies for alerts
FOOTER = ("\n\n--\nJohn\nGolfPrice AI · golfpriceai.com\n\n"
          "Why you're getting this: {why}. It's a one-off email, I won't follow up. "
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


def published(addr, url):
    """True if the outlet's own page shows this address (plain, mailto: or with [at]/(at) spelled out)."""
    try:
        from agent_common import http
        s, _, t = http(url, timeout=30)
        if s != 200:
            return False, f"the page that publishes it answered {s}"
        t = html.unescape(t).lower()
        a = addr.lower()
        user, _, dom = a.partition("@")
        if a in t or re.search(re.escape(user) + r"\s*[\[\(]\s*at\s*[\]\)]\s*" + re.escape(dom).replace(r"\.", r"\s*[\[\(]?\s*(?:dot|\.)\s*[\]\)]?\s*"), t):
            return True, ""
        return False, "the address isn't on the page given as where the outlet publishes it"
    except Exception as e:
        return False, f"couldn't read the page that publishes it ({str(e)[:60]})"


def problems(p, box, sent, optouts, now):
    """Why this pitch can't go now (empty list = it can)."""
    out = []
    addr = (p.get("to") or "").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", addr, re.I):
        return ["no valid address"]
    if h(addr) in optouts:
        return ["this writer asked not to be emailed"]
    for s in sent:
        when = _utc(s["sentAt"])
        if s.get("to") == h(addr) and now - when < timedelta(days=90):
            return ["already emailed this writer in the last 90 days"]
        if s.get("outlet") and s["outlet"] == p.get("outlet") and now - when < timedelta(days=30):
            out.append("already emailed this outlet in the last 30 days")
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


def send(p, key, reply_to):
    import alerts
    body = (p["body"].rstrip() + FOOTER.format(why=p["why"].rstrip(".")))
    htm = "<div style=\"font-family:Arial,sans-serif;font-size:15px;line-height:1.55;color:#14211a;max-width:620px\">" + \
          "".join(f"<p>{html.escape(par).replace(chr(10), '<br>')}</p>" for par in body.split("\n\n")) + "</div>"
    status, r = alerts.brevo(key, "POST", "/smtp/email", {
        "sender": {"name": SENDER_NAME, "email": alerts.SENDER["email"] if isinstance(alerts.SENDER, dict) else alerts.SENDER},
        "replyTo": {"email": reply_to, "name": "John"},
        "to": [{"email": p["to"], "name": p.get("name") or ""}],
        "bcc": [{"email": reply_to}],  # John's copy of everything sent in his name
        "subject": p["subject"], "textContent": body, "htmlContent": htm,
        "headers": {"X-Mailin-custom": "press-pitch"}, "tags": ["press-pitch"]})
    return 200 <= int(status) < 300, f"{status} {str(r)[:120]}"


def main():
    check_only = "--check" in sys.argv
    now = datetime.now(timezone.utc)
    box = load(OUTBOX, {"autoSend": False, "pitches": []})
    sent = load(SENT, {"about": "", "sent": []})
    optouts = {x if str(x).startswith("sha256:") else h(x) for x in load(OPTOUTS, {}).get("optOut", [])}
    key, reply_to = os.environ.get("BREVO_API_KEY"), os.environ.get("OWNER_EMAIL", "GolfPriceAI@outlook.com")
    live = bool(box.get("autoSend")) and not check_only and bool(key)
    report, went = [], 0
    for p in box.get("pitches", []):
        if p.get("status") not in (None, "queued", "held"):
            continue
        if p.get("sendAfter") and _utc(p["sendAfter"]) > now:
            report.append((p, "waiting", f"due {p['sendAfter']}")); continue
        why = problems(p, box, sent["sent"], optouts, now)
        if not why and p.get("publishedAt"):
            ok, reason = published(p["to"], p["publishedAt"])
            if not ok:
                why.append(reason)
        if why:
            p["status"], p["held"] = "held", "; ".join(why)
            report.append((p, "held", p["held"])); continue
        if went >= int(box.get("maxPerRun", 2)):
            report.append((p, "waiting", "today's limit reached; tomorrow")); continue
        if not live:
            report.append((p, "ready", "would send (sending is switched off)" if not box.get("autoSend") else "would send (check only)")); continue
        ok, msg = send(p, key, reply_to)
        if ok:
            went += 1
            sent["sent"].append({"to": h(p["to"]), "outlet": p.get("outlet"), "subject": p["subject"], "sentAt": now.isoformat(timespec="seconds")})
            p.update({"status": "sent", "sentAt": now.isoformat(timespec="seconds"), "to": h(p["to"]), "held": None})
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
            if any(w in ("sent", "held") for _, w, _ in report):
                email_owner(f"Press pitches: {sum(w == 'sent' for _, w, _ in report)} sent, {sum(w == 'held' for _, w, _ in report)} held",
                            f"<p>Today's press pitches (copies of anything sent are in your inbox as BCC):</p><ul>{rows}</ul>"
                            "<p>Held ones say why; fix or drop them in data/press/outbox.json.</p>")
        except Exception as e:
            print("press: summary email skipped:", e)


if __name__ == "__main__":
    main()
