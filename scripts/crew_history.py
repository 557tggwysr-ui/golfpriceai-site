"""The crew's track record, a row a day, for the charts on /crew/ (John, 29 Dec 2026).

  python scripts/crew_history.py             adds the latest day (agent-watchdog.yml runs it; saves once a day)
  python scripts/crew_history.py --backfill  rebuilds every day from the reports in git history

Public file: how well the agents work, never traffic, clicks, sales, followers or Google positions.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "agents" / "crew-history.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "557tggwysr-ui/golfpriceai-site")
KEEP = 180
ABOUT = "The crew's track record, one row a day, for /crew/. How well the agents work: no traffic, sales, follower or Google figures."


def pct(good, all_):
    return round(100 * good / all_, 1) if all_ else None


# report file: what to keep from it
READ = {
    "claims-report.json": lambda r: {"match": pct(r["priceMatchChecked"] - len(r.get("priceMismatches", [])), r["priceMatchChecked"])} if r.get("priceMatchChecked") else {},
    "revenue-report.json": lambda r: {"links": r["landingOkPct"]} if r.get("landingOkPct") is not None else {},
    "shopper-report.json": lambda r: {"faults": r["pagesWithProblems"]} if r.get("pagesChecked") else {},
    "catalogue-report.json": lambda r: {"listings": r["listings"]} if r.get("listings") else {},
}


def note(rows, name, text):
    """Files a report's figures under the day the report was made."""
    try:
        r = json.loads(text)
        day, got = r["generated"][:10], READ[name](r)
    except (ValueError, KeyError, TypeError):
        return
    rows.setdefault(day, {}).update({k: v for k, v in got.items() if v is not None})


def posts(rows, text):
    try:
        plan = json.loads(text)["posts"]
    except (ValueError, KeyError):
        return
    sent = {}
    for p in plan:
        times = [v[:10] for k, v in (p.get("posted") or {}).items() if k in ("instagram", "bluesky") and re.match(r"20\d\d-\d\d-\d\dT", str(v))]
        if times:
            sent.setdefault(min(times), set()).add(p["id"])
    for day, ids in sent.items():
        r = rows.setdefault(day, {})
        r["posts"] = max(r.get("posts", 0), len(ids))   # the plan forgets old posts, so never count down


def api(path, raw=False):
    path, token = f"repos/{REPO}/{path}", os.environ.get("GITHUB_TOKEN")
    kind = "application/vnd.github.raw+json" if raw else "application/vnd.github+json"
    if token:
        q = urllib.request.Request("https://api.github.com/" + path, headers={"Authorization": "Bearer " + token, "Accept": kind})
        text = urllib.request.urlopen(q, timeout=30).read().decode()
    else:
        text = subprocess.run(["gh", "api", path, "-H", "Accept: " + kind], capture_output=True, text=True, check=True).stdout
    return text if raw else json.loads(text)


def count(query):
    return api("actions/runs?per_page=1&" + query)["total_count"]


def last_of(day, name):
    """The report as it stood at the end of that day, in case today's has already replaced it."""
    file = f"data/agents/{name}"
    end = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
    got = api(f"commits?path={file}&until={end}T00:00:00Z&per_page=1")
    return api(f"contents/{file}?ref={got[0]['sha']}", raw=True) if got else ""


def jobs(rows, day):
    """Finished jobs that day, leaving out GitHub's own page publishing."""
    ok, bad = (count(f"created={day}&status={s}") - count(f"created={day}&status={s}&event=dynamic") for s in ("success", "failure"))
    if ok + bad:
        rows.setdefault(day, {}).update(jobs=ok, failed=bad)


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def save(rows):
    days = sorted(d for d in rows if rows[d])[-KEEP:]
    OUT.write_text(json.dumps({"about": ABOUT, "days": [{"date": d, **rows[d]} for d in days]}, indent=0) + "\n", encoding="utf-8")


def backfill():
    rows = {}
    for name in READ:
        for sha in git("log", "--reverse", "--format=%h", "--", f"data/agents/{name}").split():
            note(rows, name, git("show", f"{sha}:data/agents/{name}"))
    for sha in git("log", "--reverse", "--format=%h", "--", "data/agents/content-plan.json").split():
        posts(rows, git("show", f"{sha}:data/agents/content-plan.json"))
    today = datetime.now(timezone.utc).date().isoformat()
    for day in sorted(rows):
        if day < today:
            jobs(rows, day)
    return rows


def main():
    if "--backfill" in sys.argv:
        rows = backfill()
        return save(rows), print(len(rows), "days")
    old = json.loads(OUT.read_text(encoding="utf-8"))["days"] if OUT.exists() else []
    rows = {r["date"]: {k: v for k, v in r.items() if k != "date"} for r in old}
    yesterday = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    if "jobs" in rows.get(yesterday, {}):
        return print("Track record: already up to date.")
    for name in READ:
        f = ROOT / "data" / "agents" / name
        if f.exists():
            note(rows, name, f.read_text(encoding="utf-8"))
    plan = ROOT / "data" / "agents" / "content-plan.json"
    if plan.exists():
        posts(rows, plan.read_text(encoding="utf-8"))
    for back in range(7, 0, -1):          # any day the watchdog missed
        day = (datetime.now(timezone.utc).date() - timedelta(days=back)).isoformat()
        if "jobs" in rows.get(day, {}):
            continue
        for name in READ:
            try:
                note(rows, name, last_of(day, name))
            except Exception as e:        # a gap in the chart is better than no update
                print("couldn't look back at", name, type(e).__name__)
        try:                              # the plan drops old posts, so read it as it was that night
            posts(rows, last_of(day, "content-plan.json"))
        except Exception as e:
            print("couldn't look back at the plan", type(e).__name__)
        jobs(rows, day)
    save(rows)
    Path("/tmp/crew-history-changed").touch()
    print("Track record: added", yesterday)


if __name__ == "__main__":
    main()
