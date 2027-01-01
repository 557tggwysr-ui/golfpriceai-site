"""Shared helpers for the GolfPrice AI agents (scripts/agent_*.py).

The agents follow three rules:
  1. Public reports only. Anything committed to this (public) repo is safe to
     show anyone: link health, catalogue checks, search queries. Money and
     traffic numbers (Awin, Search Console clicks and impressions) never touch
     the repo; they go to the owner by email through Brevo.
  2. Draft first. Agents flag and propose. Anything that changes what
     shoppers see goes through a check the owner can see first, until the
     agent has earned automatic approval.
  3. House rules. Never name retailers in public copy ("multiple UK
     retailers"), no fake urgency, positive framing (what IS cheaper).
"""
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
import catalogue  # reads and writes data/products.json

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "agents"
SITE = "https://golfpriceai.com"
OWNER = (os.environ.get("OWNER_EMAIL") or "GolfPriceAI@outlook.com")
UA = "Mozilla/5.0 (compatible; GolfPriceAI-agent/1.0; +https://golfpriceai.com/about.html)"


def now():
    return datetime.now(timezone.utc)


def load(name, default=None):
    p = DATA / name
    if not p.exists():
        return default
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    return catalogue.unpack(d) if name == "products.json" else d


def products():
    return (load("products.json") or {}).get("products", [])


def models():
    return (load("models.json") or {}).get("models", [])


def save_report(name, report):
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"generated": now().strftime("%Y-%m-%dT%H:%MZ"), **report}
    with open(OUT / name, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
        f.write("\n")
    return report


def http(url, method="GET", body=None, headers=None, timeout=25):
    """Small urllib wrapper: returns (status, final_url, text)."""
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("User-Agent", UA)
    req.add_header("Accept-Language", "en-GB,en;q=0.9")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    if body is not None and not (headers or {}).get("Content-Type"):
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.geturl(), r.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            txt = e.read(100_000).decode("utf-8", "replace")
        except Exception:
            txt = ""
        return e.code, url, txt
    except Exception as e:  # timeouts, DNS, TLS
        return 0, url, str(e)


# John's inbox (1 Jan 2027): reports that can wait go into the one morning email instead of arriving by themselves. Anything that
# needs him today still comes straight away. They wait as switched-off drafts in Brevo, because this repo is public and they
# hold private figures. morning_email.py collects them, sends them and clears them.
CAN_WAIT = re.compile(r"coverage hunter|email optimiser|monthly retailer insights|pages Google hasn't shown|performance report|reach scoreboard|revenue guardian$|"
                      r"Google is hinting|search report|^Search watch: (this week's page-one push|weekly picture)|club partnership email drafts|this month's data story|"
                      r"^Press pitches: \d+ sent, 0 held|^You're in the news", re.I)
WAITING = "For the morning email · "


def save_for_morning(key, subject, html):
    """True once it's safely waiting. If not, the caller sends it in the normal way, so nothing is ever lost."""
    import alerts
    status, _ = alerts.brevo(key, "POST", "/smtp/templates", {"sender": alerts.SENDER, "templateName": (WAITING + subject)[:200], "subject": subject[:200],
                                                              "htmlContent": html if len(html) > 20 else html + " " * 20, "isActive": False})
    return 200 <= int(status) < 300


def waiting_for_morning(key):
    """[(id, subject, html)] saved since the last morning email, oldest first."""
    import alerts
    out, off = [], 0
    while True:
        status, r = alerts.brevo(key, "GET", f"/smtp/templates?templateStatus=false&limit=50&offset={off}&sort=asc")
        ts = (r or {}).get("templates") or [] if int(status) == 200 else []
        out += [(t["id"], t.get("subject") or "", t.get("htmlContent") or "") for t in ts if str(t.get("name") or "").startswith(WAITING)]
        off += 50
        if len(ts) < 50 or off >= 500:
            return out


def clear_waiting(key, ids):
    import alerts
    for i in ids:
        alerts.brevo(key, "DELETE", f"/smtp/templates/{i}")


def email_owner(subject, html):
    """Private report to the owner via Brevo. Quietly skipped without a key."""
    key = os.environ.get("BREVO_API_KEY")
    if not key:
        print("(no BREVO_API_KEY: private email skipped)")
        return False
    if CAN_WAIT.search(subject):
        try:
            if save_for_morning(key, subject, html):
                print("owner email: saved for the morning email")
                return True
        except Exception as e:
            print("couldn't save it for the morning, so it's sent now:", repr(e)[:80])
    try:
        import alerts  # scripts/alerts.py: sender + Brevo helper
        status, _ = alerts.brevo(key, "POST", "/smtp/email", {
            "sender": alerts.SENDER, "to": [{"email": OWNER}],
            "subject": subject, "htmlContent": html,
        })
        print("owner email:", status)
        return 200 <= int(status) < 300
    except Exception as e:
        print("owner email failed:", e)
        return False


GREEN, YELLOW, GREY = "#3fae29", "#f2c230", "#c9cfc6"


def bars(title, rows, unit="", highlight=None, lower_better=False, note="", money=False):
    """Email-safe horizontal bar chart (plain HTML tables, no images, so it shows
    in every mail app and phone). rows: [(label, value)]. highlight: labels drawn
    in yellow. lower_better: shorter bar for bigger numbers (search positions).
    The owner asked (1 Dec 2026) for charts alongside text in every report."""
    rows = [(str(l), v) for l, v in rows if isinstance(v, (int, float))]
    if not rows:
        return ""
    hi = max(v for _, v in rows) or 1
    lo = min(v for _, v in rows)
    out = [f"<h3 style='font:600 16px system-ui;margin:18px 0 6px'>{title}</h3>",
           "<table style='border-collapse:collapse;font:14px system-ui;width:100%;max-width:560px'>"]
    for label, v in rows:
        share = ((hi - v + lo) / hi) if lower_better else (v / hi)
        w = max(2, round(share * 100))
        col = YELLOW if highlight and label in highlight else GREEN
        val = f"£{v:,.2f}" if money else f"{v:,.1f}" if isinstance(v, float) and v != int(v) else f"{int(v):,}"
        out.append("<tr>"
                   f"<td style='padding:3px 8px 3px 0;white-space:nowrap;max-width:200px;overflow:hidden;text-overflow:ellipsis'>{label}</td>"
                   f"<td style='padding:3px 0;width:100%'><div style='background:{col};height:14px;width:{w}%;border-radius:0 4px 4px 0'></div></td>"
                   f"<td style='padding:3px 0 3px 8px;white-space:nowrap;font-weight:600'>{val}{unit}</td></tr>")
    out.append("</table>")
    if note:
        out.append(f"<p style='font:12px system-ui;color:#666;margin:4px 0 0'>{note}</p>")
    return "".join(out)


def trend(title, points, target=None, unit=""):
    """Email-safe column chart for a short history: points [(label, value)], newest last.
    An optional target is drawn as the yellow column on the right."""
    pts = [(str(l), v) for l, v in points if isinstance(v, (int, float))][-14:]
    if not pts:
        return ""
    hi = max([v for _, v in pts] + ([target] if target else [])) or 1
    cells, labels = [], []
    for i, (l, v) in enumerate(pts + ([("target", target)] if target else [])):
        h = max(2, round(v / hi * 90))
        col = YELLOW if l == "target" else (GREEN if i == len(pts) - 1 else GREY)
        cells.append(f"<td style='vertical-align:bottom;text-align:center;padding:0 2px;font:11px system-ui'>"
                     f"{v:g}{unit}<div style='background:{col};height:{h}px;border-radius:4px 4px 0 0;margin-top:2px'></div></td>")
        labels.append(f"<td style='text-align:center;font:10px system-ui;color:#666;padding:2px'>{l[5:] if l[:2] == '20' else l}</td>")
    return (f"<h3 style='font:600 16px system-ui;margin:18px 0 6px'>{title}</h3>"
            "<table style='border-collapse:collapse;max-width:560px;width:100%'>"
            f"<tr style='height:110px'>{''.join(cells)}</tr><tr>{''.join(labels)}</tr></table>")


def table(rows, heads):
    """Tiny HTML table for the owner emails."""
    th = "".join(f"<th style='text-align:left;padding:4px 8px'>{h}</th>" for h in heads)
    tr = "".join("<tr>" + "".join(f"<td style='padding:4px 8px;border-top:1px solid #ddd'>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table style='border-collapse:collapse;font:14px system-ui'>{'<tr>' + th + '</tr>'}{tr}</table>"


# ---------------- the daily Fix pack ----------------
# Agents that want to change a file (llms.txt, data/agent-links.json, ...)
# write the change into the working tree during the fix-pack run and leave a
# note here. scripts/agent_fixes.py commits every allowed file that changed,
# lists the notes in the pull request, and the owner approves by merging.
PACK_FILES = ["data/agent-rules.json", "data/agent-links.json", "llms.txt", "data/model-aliases.json",
              "play/wild-nine/index.html", "data/wild-nine-moderation.json", "data/society-days.json", "societies/days",
              "data/courses/cards-clubs.json", "prices/occasions", "data/agent-pages.json", "data/email-tuning.json",
              "data/experiments.json", "data/games-lab.json",
              "fourball/episodes", "fourball/index.html", "assets/fourball"]


def register_pages(paths):
    """Ask for agent-built pages to be listed in the sitemap (data/agent-pages.json, through the Fix pack)."""
    f = DATA / "agent-pages.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        d = {"about": "Pages built by the agents, added to sitemap-pages.xml by price_pages.py.", "pages": []}
    before = set(d["pages"])
    d["pages"] = sorted(before | set(paths))
    if set(d["pages"]) != before:
        f.write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        return True
    return False


def pack_note(path, text):
    """Add one line to today's Fix pack for a changed file (skippable as a whole file)."""
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "pack-notes.json"
    try:
        notes = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        notes = []
    notes.append({"path": path, "text": text})
    p.write_text(json.dumps(notes, indent=1, ensure_ascii=False), encoding="utf-8")
