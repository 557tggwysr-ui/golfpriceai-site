"""GitHub's own timer sometimes skips a run. Our Cloudflare clock always starts the price update (06:05) and the claims guardian
(07:00), so each of them gives a morning job a nudge if it hasn't run yet (2 Jan 2027: the first morning email never left).

    python scripts/once_today.py start morning-email.yml    starts it, unless it's run or is running today
    python scripts/once_today.py done  morning-email.yml    prints yes if it's already worked today (so a late timer doesn't send twice)
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

API = "https://api.github.com/repos/" + os.environ.get("GITHUB_REPOSITORY", "557tggwysr-ui/golfpriceai-site")


def call(path, body=None):
    r = urllib.request.Request(API + path, None if body is None else json.dumps(body).encode(), {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(r, timeout=30) as f:
        raw = f.read()
    return json.loads(raw) if raw else {}


def state(runs, today, me=None):
    """'done', 'running' or '' for today's runs on main, leaving out the run that's asking."""
    mine = [r for r in runs if r["created_at"][:10] == today and r.get("head_branch") == "main" and str(r["id"]) != str(me)]
    if any(r.get("conclusion") == "success" for r in mine):
        return "done"
    return "running" if any(r.get("status") != "completed" for r in mine) else ""


def main(what, wf):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    s = state(call(f"/actions/workflows/{wf}/runs?per_page=20")["workflow_runs"], today, os.environ.get("GITHUB_RUN_ID"))
    if what == "done":
        print("yes" if s else "no")
    elif s:
        print(wf, "has run or is running today")
    else:
        call(f"/actions/workflows/{wf}/dispatches", {"ref": "main"})
        print("started", wf)


if __name__ == "__main__":
    main(*sys.argv[1:3])
