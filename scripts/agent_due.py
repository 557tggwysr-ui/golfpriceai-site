"""Is a weekly or monthly agent due? Exit 0 = run it, 1 = not yet.

Usage: python scripts/agent_due.py data/agents/coverage-report.json 6

The fix pack's 07:30 schedule is often started hours late by GitHub (13 Dec ran at 22:59, the next at 03:56 on
15 Dec), so a "Mondays only" check missed Monday 14 Dec altogether and the coverage hunter, seasonal planner and
email optimiser went two weeks without a report (weekly review, 21 Dec 2026). Instead, an agent runs whenever its
last report is at least N days old, whichever day the pack happens to run on.
"""
import json
import sys
from datetime import datetime, timezone


def main():
    path, days = sys.argv[1], float(sys.argv[2])
    try:
        g = json.load(open(path, encoding="utf-8")).get("generated", "")
        last = datetime.strptime(g[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except Exception:
        sys.exit(0)  # no report yet, or unreadable: run
    age = (datetime.now(timezone.utc) - last).total_seconds() / 86400
    sys.exit(0 if age >= days else 1)


if __name__ == "__main__":
    main()
