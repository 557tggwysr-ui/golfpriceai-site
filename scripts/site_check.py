"""Site checks (John, 22 Dec 2026): the SEO and accessibility basics on our generated pages, so a change that breaks
them is caught on its pull request, not weeks later in Search Console.

    python scripts/site_check.py --pr <base sha>   # pages the PR touches, plus one sample page of every type
    python scripts/site_check.py --all             # every page (nightly), plus duplicate titles across the site

Writes site-check.md (a plain-English summary) and site-check.json, and prints the summary. Exit code 1 only for
errors (a page that would hurt search or break for a user); warnings are listed but don't fail the check.
"""
import json
import re
import subprocess
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = ("video/", "node_modules/", ".git/", "embed/", "social/pack/", "assets/", "browser-extension/", "-src/", "google")
# one page of each kind, always checked on a PR (the templates behind all 4,500 pages)
SAMPLES = ["index.html", "prices/index.html", "prices/titleist-pro-v1-golf-balls/index.html",
           "prices/best/drivers-under-400/index.html", "advent/index.html", "courses/index.html",
           "improve/handicap-index-calculator/index.html", "journal/index.html", "how-we-check-prices/index.html",
           "fourball/index.html", "cheat-sheet/index.html"]


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.in_title, self.meta, self.links, self.imgs = "", False, {}, [], []
        self.h1, self.canonical, self.lang, self.jsonld, self.in_ld, self.ld = 0, None, None, [], False, ""
        self.ids = defaultdict(int)
        self.buttons_empty = 0
        self._btn = None

    def handle_starttag(self, tag, a):
        a = dict(a)
        if a.get("id"):
            self.ids[a["id"]] += 1
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self.in_title = True
        elif tag == "meta":
            k = (a.get("name") or a.get("property") or "").lower()
            if k:
                self.meta[k] = a.get("content") or ""
        elif tag == "link" and (a.get("rel") or "").lower() == "canonical":
            self.canonical = a.get("href")
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "h1":
            self.h1 += 1
        elif tag == "script" and (a.get("type") or "") == "application/ld+json":
            self.in_ld, self.ld = True, ""
        elif tag == "button":
            self._btn = {"label": a.get("aria-label") or a.get("title") or "", "text": ""}

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "script" and self.in_ld:
            self.in_ld = False
            self.jsonld.append(self.ld)
        elif tag == "button" and self._btn is not None:
            if not (self._btn["label"].strip() or self._btn["text"].strip()):
                self.buttons_empty += 1
            self._btn = None

    def handle_data(self, d):
        if self.in_title:
            self.title += d
        if self.in_ld:
            self.ld += d
        if self._btn is not None:
            self._btn["text"] += d


def target(href, here):
    """The file an internal link points at, or None for external links, anchors and mail links."""
    h = href.split("#")[0].split("?")[0]
    if not h or h.startswith(("http:", "https:", "mailto:", "webcal:", "tel:", "javascript:", "data:", "//")):
        if h.startswith(("https://golfpriceai.com", "https://www.golfpriceai.com")):
            h = re.sub(r"^https://(www\.)?golfpriceai\.com", "", h) or "/"
        else:
            return None
    p = (ROOT / h.lstrip("/")) if h.startswith("/") else (here.parent / h)
    return p


def exists(p):
    return p.is_file() or (p / "index.html").is_file() or p.with_suffix(".html").is_file()


def check(path):
    """Problems on one page: (level, message) pairs."""
    rel = path.relative_to(ROOT).as_posix()
    raw = path.read_text(encoding="utf-8", errors="replace")
    pg = Page()
    try:
        pg.feed(raw)
    except Exception as e:  # a page our parser can't read is worth knowing about
        return [("error", f"the HTML couldn't be read ({str(e)[:80]})")]
    out = []
    if re.search(r'http-equiv=["\']refresh', raw[:3000], re.I):
        return []  # a forwarding stub (old /products/ pages): nothing to rank or read
    noindex = "noindex" in (pg.meta.get("robots") or "").lower()
    t = pg.title.strip()
    if not t:
        out.append(("error", "no <title>"))
    elif len(t) > 70:
        out.append(("warn", f"title is {len(t)} characters (Google shows about 60)"))
    if not noindex:
        d = pg.meta.get("description", "").strip()
        if not d:
            out.append(("error", "no meta description"))
        elif len(d) > 170:
            out.append(("warn", f"meta description is {len(d)} characters (about 155 shows)"))
        if not pg.canonical:
            out.append(("error", "no canonical link"))
        if pg.h1 != 1:
            out.append(("error" if pg.h1 == 0 else "warn", f"{pg.h1} <h1> headings (want exactly 1)"))
    if not pg.lang:
        out.append(("error", "no lang on <html> (screen readers need it)"))
    if "viewport" not in pg.meta and not noindex:
        out.append(("error", "no viewport meta (breaks on phones)"))
    no_alt = [i.get("src", "")[:60] for i in pg.imgs if i.get("alt") is None]
    if no_alt:
        out.append(("error", f"{len(no_alt)} image(s) with no alt text, e.g. {no_alt[0]}"))
    for i, ld in enumerate(pg.jsonld):
        try:
            json.loads(ld)
        except ValueError as e:
            out.append(("error", f"structured data block {i + 1} isn't valid JSON ({str(e)[:60]})"))
    dup = [k for k, n in pg.ids.items() if n > 1]
    if dup:
        out.append(("warn", f"duplicate id(s): {', '.join(dup[:3])}"))
    if pg.buttons_empty:
        out.append(("error", f"{pg.buttons_empty} button(s) with no text or label (screen readers say just 'button')"))
    broken = sorted({h for h in pg.links if (p := target(h, path)) is not None and not exists(p)})
    if broken:
        out.append(("error", f"{len(broken)} broken internal link(s), e.g. {broken[0]}"))
    return out


def pages(mode, base=None):
    if mode == "all":
        fs = [p for p in ROOT.rglob("*.html") if not any(s in p.relative_to(ROOT).as_posix() for s in SKIP_DIRS)]
        return sorted(fs)
    changed = []
    if base:
        r = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT, capture_output=True, text=True)
        changed = [l for l in r.stdout.split() if l.endswith(".html") and not any(s in l for s in SKIP_DIRS)]
    fs = {ROOT / s for s in SAMPLES if (ROOT / s).is_file()} | {ROOT / c for c in changed if (ROOT / c).is_file()}
    return sorted(fs)[:400]


def main():
    mode = "all" if "--all" in sys.argv else "pr"
    base = sys.argv[sys.argv.index("--pr") + 1] if "--pr" in sys.argv else None
    fs = pages(mode, base)
    res, titles = {}, defaultdict(list)
    for p in fs:
        probs = check(p)
        if probs:
            res[p.relative_to(ROOT).as_posix()] = probs
        if mode == "all":
            m = re.search(r"<title>(.*?)</title>", p.read_text(encoding="utf-8", errors="replace"), re.S)
            if m and "noindex" not in p.read_text(encoding="utf-8", errors="replace")[:4000]:
                titles[m.group(1).strip()].append(p.relative_to(ROOT).as_posix())
    dupes = {t: ps for t, ps in titles.items() if len(ps) > 1}
    errs = sum(1 for ps in res.values() for lv, _ in ps if lv == "error")
    warns = sum(1 for ps in res.values() for lv, _ in ps if lv == "warn")
    lines = [f"**Site check** ({'every page' if mode == 'all' else 'pages this PR touches + one of each kind'}): "
             f"{len(fs)} pages, {errs} error(s), {warns} warning(s)" + (f", {len(dupes)} duplicate title(s)" if dupes else "")]
    by_msg = defaultdict(list)  # group the same problem across pages, so 900 thin pages read as one line
    for path, ps in res.items():
        for lv, msg in ps:
            by_msg[(lv, re.sub(r"\d+", "N", msg.split(", e.g.")[0]))].append((path, msg))
    for (lv, key), items in sorted(by_msg.items(), key=lambda kv: (kv[0][0] != "error", -len(kv[1]))):
        icon = "❌" if lv == "error" else "⚠️"
        lines.append(f"- {icon} {items[0][1]} — on {len(items)} page(s), e.g. `/{items[0][0].replace('index.html', '')}`")
    for t, ps in list(dupes.items())[:10]:
        lines.append(f"- ⚠️ the same title on {len(ps)} pages: \"{t[:60]}\", e.g. `/{ps[0].replace('index.html', '')}`")
    if not res and not dupes:
        lines.append("- ✅ no problems found")
    md = "\n".join(lines)
    (ROOT / "site-check.md").write_text(md + "\n", encoding="utf-8")
    (ROOT / "site-check.json").write_text(json.dumps({"pages": len(fs), "errors": errs, "warnings": warns, "problems": res,
                                                       "duplicateTitles": dupes}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(md)
    sys.exit(1 if errs and mode == "pr" else 0)


if __name__ == "__main__":
    main()
