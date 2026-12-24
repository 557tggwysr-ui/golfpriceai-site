"""Preowned listings that lead nowhere are left out until their page works again (John's yes, 24 Dec 2026).

On 24 Dec about 7 in 10 Callaway Preowned links landed on the shop's homepage: its feed kept listing clubs whose pages
had gone, so golfers lost the club and the click earned nothing. A Shopify shop publishes the list of what it's selling
(/products.json, a handful of requests), which is far gentler than opening a thousand pages. Each price run asks for
that list and keeps only listings that are on it, so a club returns by itself the moment its page does.

Nothing is hidden on a doubt: if the list can't be read, looks too short, or disagrees with a few pages opened to check
it, every listing stays as it is.
"""
import json
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "data" / "agents" / "live-pages.json"
UA = {"User-Agent": "GolfPriceAI-LinkCheck/1.0 (+https://golfpriceai.com)", "Accept": "application/json,text/html"}
MIN_LIVE = 40        # fewer than this and we don't believe the list
CHECKS = 6           # pages opened to confirm the list before anything is hidden


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _get(url, timeout=25):
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def landing(item):
    """The shop's own address for a listing, from inside its Awin link."""
    q = parse_qs(urlparse(item.get("affiliateUrl") or "").query)
    return (q.get("ued") or q.get("p") or [""])[0]


def handle(item):
    u = urlparse(landing(item)).path
    return u.split("/products/", 1)[1].strip("/").split("/")[0].lower() if "/products/" in u else ""


def live_handles(host, pages=20, pause=1.0):
    out = set()
    for n in range(1, pages + 1):
        s, b = _get(f"https://{host}/products.json?limit=250&page={n}")
        if s != 200:
            return out if n > 1 and s == 404 else None
        try:
            got = [p["handle"].lower() for p in json.loads(b)["products"]]
        except (ValueError, KeyError, TypeError):
            return None
        if not got:
            return out
        out |= set(got)
        time.sleep(pause)
    return out


def keep_live(items, host, name):
    """The listings whose page is on the shop's list. All of them, unchanged, if there's any doubt."""
    ours = {handle(i) for i in items} - {""}
    live = live_handles(host) if ours else None
    note = {"checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "listings": len(items)}

    def done(kept, why):
        note.update(kept=len(kept), hidden=len(items) - len(kept), why=why)
        print(f"{name}: {why} ({len(kept)} of {len(items)} listings kept)")
        try:
            d = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {"about": __doc__.split("\n")[0]}
            d[host] = note
            REPORT.parent.mkdir(parents=True, exist_ok=True)
            REPORT.write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        except (OSError, ValueError):
            pass
        return kept

    if not live or len(live) < MIN_LIVE:
        return done(items, "couldn't read the shop's own list, so nothing is hidden")
    gone = sorted(ours - live)
    if not gone:
        return done(items, "every page works")
    rnd = random.Random(note["checked"])
    ok_gone = [_get(f"https://{host}/products/{h}")[0] for h in rnd.sample(gone, min(CHECKS, len(gone))) if not time.sleep(.6)]
    ok_live = [_get(f"https://{host}/products/{h}")[0] for h in rnd.sample(sorted(ours & live), min(CHECKS, len(ours & live))) if not time.sleep(.6)]
    if any(s == 200 for s in ok_gone) or any(s in (404, 410) for s in ok_live) or not ok_gone or all(s in (0, 403, 429, 430, 503) for s in ok_gone):
        return done(items, f"the shop's list and its pages disagree (gone {ok_gone}, live {ok_live}), so nothing is hidden")
    return done([i for i in items if handle(i) in live or not handle(i)], f"{len(gone)} listings point at pages that no longer exist")
