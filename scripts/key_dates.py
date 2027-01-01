"""Which logins and domain names run out soon (John, 1 Jan 2027: "a warning two weeks before any key or login runs out").

Asks each service itself, so there's no list to keep: Instagram (golf and padel), Cloudflare, and the register of .com names. Read by
morning_email.py. It prints names and dates only, never a key.

    python scripts/key_dates.py
"""
import json
import os
import sys
import urllib.parse
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import http

SOON, DOMAIN_SOON = 14, 45
DOMAINS = ("golfpriceai.com", "padelpriceai.com")


def get(url, headers=None):
    s, _, t = http(url, headers=headers or {}, timeout=25)
    try:
        return s, json.loads(t)
    except ValueError:
        return s, {}


def instagram(token):
    """(date it runs out or None, is it working). Meta has two clocks: the token itself, and its permission to read our data."""
    q = urllib.parse.quote(token)
    if not token.startswith("EAA"):  # the newer kind won't say when it ends, only whether it works
        s, r = get(f"https://graph.instagram.com/v21.0/me?fields=id&access_token={q}")
        return None, (True if r.get("id") else False if (r.get("error") or {}).get("code") == 190 else None)
    s, r = get(f"https://graph.facebook.com/debug_token?input_token={q}&access_token={q}")
    d = r.get("data") or {}
    if not d:
        return None, None  # no answer: don't cry wolf
    ends = [datetime.fromtimestamp(x, timezone.utc).date() for x in (d.get("expires_at"), d.get("data_access_expires_at")) if x]
    return (min(ends) if ends else None), bool(d.get("is_valid"))


def cloudflare(token):
    s, r = get("https://api.cloudflare.com/client/v4/user/tokens/verify", {"Authorization": "Bearer " + token})
    d = r.get("result") or {}
    if s == 0 or s >= 500:
        return None, None
    return (date.fromisoformat(d["expires_on"][:10]) if d.get("expires_on") else None), d.get("status") == "active"


def domain(name):
    s, r = get("https://rdap.verisign.com/com/v1/domain/" + name)
    for e in r.get("events") or []:
        if e.get("eventAction") == "expiration":
            return date.fromisoformat(e["eventDate"][:10])
    return None


def dates(today):
    """[(what, date or None, problem or "")] for everything we could ask about."""
    out = []
    for env, what, ask in (("IG_ACCESS_TOKEN", "Golf Instagram login", instagram), ("PADEL_IG_ACCESS_TOKEN", "Padel Instagram login", instagram), ("CF_API_TOKEN", "Cloudflare key", cloudflare)):
        if os.environ.get(env):
            end, works = ask(os.environ[env])
            out.append((what, end, "has stopped working" if works is False else ""))
    for d in DOMAINS:
        out.append((d, domain(d), ""))
    return out


def warnings(today):
    """Plain lines for the morning email."""
    lines = []
    for what, end, bad in dates(today):
        left = (end - today).days if end else None
        if bad:
            lines.append(f"{what} {bad}. Ask Claude for the steps to renew it.")
        elif left is not None and left <= (DOMAIN_SOON if "." in what else SOON):
            when = f"{end.day} {end:%B}"
            lines.append(f"{what} runs out on {when} ({left} day{'s' if left != 1 else ''}). " + ("Check it’s set to renew by itself, and that the card on file is in date." if "." in what else "Ask Claude for the steps to renew it."))
    return lines


if __name__ == "__main__":
    for what, end, bad in dates(date.today()):
        print(f"{what}: {bad or (end or 'no end date given')}")
