"""What the six-hourly price refresh saves, in one place, and a rehearsal of it for every pull request (2 Jan 2027).

Why: a new page was built by the refresh but wasn't on the list of things to save. Git then refused to carry on, and no price on the
site could update until it was fixed. Now the list lives here only, and the "refresh" check on a pull request builds the real pages
from the prices we already have and fails, before the merge, if anything it wrote isn't on the list.

    python scripts/refresh_save.py stage       used by .github/workflows/update-deals.yml
    python scripts/refresh_save.py rehearse    used by .github/workflows/pr-checks.yml, needs no keys, publishes nothing
"""
import contextlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("shop", "data", "journal", "prices", "products", "wishlist", "cheat-sheet", "fourball", "play", "demand", "societies", "courses",
           "improve", "cost-of-golf", "what-are-my-clubs-worth", "embed", "extension", "assets/cards")
FILES = ("index.html", "sitemap.xml", "sitemap-pages.xml", "sitemap-prices.xml")


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def stage():
    for f in FOLDERS:  # an empty folder keeps git from stopping if a page couldn't be built today
        (ROOT / f).mkdir(parents=True, exist_ok=True)
    git("add", "-A", "--", *[f for f in FILES if (ROOT / f).exists()], *FOLDERS)


def left_over(status=None):
    """Files the refresh changed that nothing saved."""
    lines = (git("status", "--porcelain", "-uall") if status is None else status).splitlines()
    return [x[3:].strip('"') for x in lines if len(x) > 3 and x[1] != " "]


def report(missed, skipped):
    out = []
    if missed:
        tops = sorted({m.split("/")[0] if "/" in m else m for m in missed})
        out.append(f"**Price refresh rehearsal**: ❌ it writes to {', '.join(f'`{t}`' for t in tops)}, which isn't saved. Add it to `FOLDERS` in "
                   "`scripts/refresh_save.py`, or this merge would stop prices updating.")
    else:
        out.append("**Price refresh rehearsal**: ✅ built every page from today's prices, and everything it wrote gets saved")
    out += [f"- ⚠️ a page was skipped: {s[:160]}" for s in skipped]
    return "\n".join(out) + "\n"


def rehearse():
    sys.path.insert(0, str(ROOT / "scripts"))
    import catalogue
    import price_pages
    import shop_data
    before = set(left_over())
    m = json.loads((ROOT / "data/models.json").read_text(encoding="utf-8"))
    p = catalogue.read(str(ROOT / "data/products.json"))["products"]
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        price_pages.build(m["models"], p, m["lastUpdated"])
        shop_data.build(p)
    subprocess.run([sys.executable, str(ROOT / "scripts/journal_pages.py")], cwd=ROOT, capture_output=True)
    stage()
    missed = [f for f in left_over() if f not in before]
    skipped = [x for x in said.getvalue().splitlines() if re.search(r"\bskipped: ", x)]
    text = report(missed, skipped)
    (ROOT / "refresh-check.md").write_text(text, encoding="utf-8")
    print(text, *missed[:20], sep="\n")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(rehearse() if sys.argv[1:] == ["rehearse"] else stage())
