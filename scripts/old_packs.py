"""Prints the content-pack releases that can go: their week ended six weeks ago or more, and no post from today on uses them."""
import json
import re
import subprocess
from datetime import date, timedelta
from pathlib import Path


def old(tags, posts, today):
    needed = {m for p in posts if p["date"] >= str(today) for m in re.findall(r"pack-\d{4}-\d\d-\d\d", json.dumps(p))}
    return [t for t in sorted(tags) if re.fullmatch(r"pack-\d{4}-\d\d-\d\d", t) and t not in needed
            and date.fromisoformat(t[5:]) + timedelta(days=6 + 42) < today]


if __name__ == "__main__":
    plan = json.loads((Path(__file__).resolve().parent.parent / "data/agents/content-plan.json").read_text(encoding="utf-8"))
    out = subprocess.run(["gh", "release", "list", "--limit", "100", "--json", "tagName", "-q", ".[].tagName"], capture_output=True, text=True, check=True).stdout
    for t in old(out.split(), plan["posts"], date.today()):
        print(t)
