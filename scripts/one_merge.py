"""One merge a day (2 Jan 2027). John merged 228 pull requests in the two weeks to 1 January, most of them on his phone.

Each morning this puts every pull request that's ready into one, "Today's 5 changes in one merge". Merging it merges them all, and GitHub
marks each of the originals as merged by itself. Nothing is merged by this: John still presses the button, and can still merge any of them alone.

Left out, and listed by name: drafts, holds, urgent fixes, the Fix pack (its tick boxes matter), anything whose checks haven't passed,
anything that clashes with the others, and changes to the robots' own timetables, which GitHub doesn't let a robot pass on.
The whole set is then tested together: every test, and a rehearsal of the price refresh. If that fails, no bundle is offered.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY") or "557tggwysr-ui/golfpriceai-site"
BRANCH = "bundle/today"
HOLD = re.compile(r"\bhold\b|\bon hold\b|do.not.merge|\bwip\b", re.I)
ALONE = re.compile(r"merge (this )?first|merge now|\burgent\b|^#?\d* ?fix pack|today.s \d+ changes", re.I)
NOTE = re.compile(r"<!-- includes: ([\d, ]*) -->")


def gh(method, path, body=None):
    from agent_common import http
    s, _, t = http(f"https://api.github.com/repos/{REPO}{path}", method=method, body=body, timeout=60,
                   headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json"})
    if not 200 <= s < 300:
        print(method, path, s, (t or "")[:200])
        return None
    return json.loads(t) if t else {}


def git(*a, check=True):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=check)


def why_not(pr, files, checks):
    """A few plain words on why this one isn't in the bundle, or None if it's ready."""
    if pr.get("draft"):
        return "a draft"
    if HOLD.search(pr["title"]) or any(HOLD.search(x["name"]) for x in pr.get("labels") or []) or re.match(r"\W*hold\b", pr.get("body") or "", re.I):
        return "on hold"
    if ALONE.search(pr["title"]):
        return "better merged on its own"
    if (pr["head"].get("repo") or {}).get("full_name") != REPO:
        return "from outside the project"
    if any(f.startswith(".github/workflows/") for f in files):
        return "changes a robot’s timetable, so it needs its own merge"
    if not checks or any(c.get("status") != "completed" for c in checks):
        return "checks still running"
    if any(c.get("conclusion") not in ("success", "neutral", "skipped") for c in checks):
        return "a check failed"
    return None


def short(title):
    return re.sub(r"^#\d+\s*", "", title)


def body(inside, outside, checked):
    row = lambda p: f"- **#{p['number']}** {short(p['title'])}"
    out = [f"Merge this and all {len(inside)} go in. Each one is marked as merged by itself.", "", *[row(p) for p in inside], ""]
    out += [f"✅ {c}" for c in checked]
    if outside:
        out += ["", "**Not in here**", *[f"{row(p)}: {why}" for p, why in outside]]
    out += ["", "Want to leave one out? Put “hold” in its title. It’ll be gone from tomorrow’s, or from this one if you run **One merge a day** again.",
            f"<!-- includes: {', '.join(str(p['number']) for p in inside)} -->"]
    return "\n".join(out)


def combine(prs, base="origin/main"):
    """Merges each onto today's main, in order. Returns (what went in, what clashed)."""
    git("checkout", "-q", "-B", BRANCH, base)
    inside, clash = [], []
    for p in prs:
        r = git("-c", "user.name=golfpriceai-bot", "-c", "user.email=bot@users.noreply.github.com", "merge", "--no-ff", "-q", "-m", f"#{p['number']} {short(p['title'])}", p["head"]["sha"], check=False)
        if r.returncode:
            git("merge", "--abort", check=False)
            clash.append(p)
        else:
            inside.append(p)
    return inside, clash


def tested():
    """Every test and the price rehearsal, on the whole set. Returns (ok, lines for John)."""
    bad = [t.name for t in sorted((ROOT / "scripts").glob("test_*.py")) if subprocess.run([sys.executable, t.name], cwd=ROOT / "scripts", capture_output=True, timeout=180).returncode]
    git("checkout", "-q", "--", ".")
    git("clean", "-fdq")
    if bad:
        return False, ["tests failed together: " + ", ".join(bad)]
    lines = ["Every test passes with all of them together"]
    if (ROOT / "scripts/refresh_save.py").exists():
        r = subprocess.run([sys.executable, "scripts/refresh_save.py", "rehearse"], cwd=ROOT, capture_output=True, text=True)
        git("reset", "-q", "--hard")
        git("clean", "-fdq")
        if r.returncode:
            return False, ["the price refresh would stop: " + r.stdout[:300]]
        lines.append("The price refresh still works")
    return True, lines


def main():
    dry = "--dry" in sys.argv
    prs = sorted(gh("GET", "/pulls?state=open&base=main&per_page=100") or [], key=lambda p: p["number"])
    old = next((p for p in prs if p["head"]["ref"] == BRANCH), None)
    go, outside = [], []
    for p in prs:
        if p is old:
            continue
        files = [f["filename"] for f in gh("GET", f"/pulls/{p['number']}/files?per_page=100") or []]
        checks = (gh("GET", f"/commits/{p['head']['sha']}/check-runs?per_page=100") or {}).get("check_runs") or []
        why = why_not(p, files, checks)
        outside.append((p, why)) if why else go.append(p)
    print("ready:", [p["number"] for p in go], "| left out:", [(p["number"], w) for p, w in outside])
    if dry:
        return 0

    def close(note):
        if old:
            gh("POST", f"/issues/{old['number']}/comments", {"body": note})
            gh("PATCH", f"/pulls/{old['number']}", {"state": "closed"})

    if len(go) < 2:
        close("Fewer than two are ready now, so there’s nothing to bundle.")
        return 0
    for p in go:
        git("fetch", "-q", "origin", p["head"]["sha"])
    inside, clash = combine(go)
    outside += [(p, "clashes with another change: ask Claude to sort it") for p in clash]
    if len(inside) < 2:
        close("These can’t be merged together today.")
        return 0
    ok, said = tested()
    if not ok:
        print("no bundle today:", *said)
        close("They don’t work together yet (" + "; ".join(said) + "). Each can still be merged by itself.")
        return 0
    r = git("push", "-q", "--force", "origin", f"HEAD:refs/heads/{BRANCH}", check=False)
    if r.returncode:
        print("couldn't push the bundle:", r.stderr[-400:])
        return 1
    text, title = body(inside, outside, said), f"Today’s {len(inside)} changes in one merge"
    pr = old or gh("POST", "/pulls", {"title": title, "head": BRANCH, "base": "main", "body": text})
    if not pr:
        return 1
    gh("PATCH", f"/pulls/{pr['number']}", {"title": f"#{pr['number']} {title}", "body": text})
    print("bundle ready: #", pr["number"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
