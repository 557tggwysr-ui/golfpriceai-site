"""Editor: the quality gate for everything the agents put in front of people.

Two layers:
  1. Rule checks (this file, free, every run). Called by the Fix pack before the
     pull request opens, by the content planner before a post can be approved,
     by the performance analyst for button wording, and by the press desk.
  2. Claude's judgement (.github/workflows/agent-editor.yml): reads each Fix pack
     pull request and the weekly content pack against .github/EDITOR.md, comments,
     and adds the "do-not-merge" label if something would make the site look silly.
     Needs CLAUDE_CODE_OAUTH_TOKEN; skipped quietly without it.

House rules checked here
  * No retailer names in marketing copy (captions, emails, press, buttons):
    "multiple UK retailers" instead.
  * No fake urgency, countdowns, scarcity or "was" prices.
  * Nothing political or tragic.
  * No broken placeholders: {name}, None, nan, undefined, £0.
  * UK spelling.
  * Pages: one H1, title and description lengths, image alt text.

Usage
  python3 scripts/agent_editor.py               # check files changed in the working tree (Fix pack)
  python3 scripts/agent_editor.py --text "..."  # check one piece of copy
"""
import html
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import ROOT, OUT, save_report

# Shop names that are not also golf brands (Callaway, Payntr etc. are brands, so allowed).
RETAILERS = re.compile(r"\b(affordable ?golf|clarkes(?: ?golf)?|click ?golf|major ?golf|scottsdale(?: ?golf)?|american ?golf|"
                       r"direct ?golf|golf ?support|golfonline|county ?golf|foremost ?golf|amazon|ebay|callaway ?pre-?owned|"
                       r"golfgear ?direct|uk ?golf ?gear|function18|onlinegolf|online ?golf)\b", re.I)
URGENCY = re.compile(r"\b(hurry|last chance|ends? (?:soon|tonight|today|midnight)|today only|limited time|act now|don'?t miss|"
                     r"only \d+ left|selling fast|before (?:it'?s|they'?re) gone|countdown|while stocks? last|once in a lifetime|"
                     r"flash sale|never been cheaper|lowest ever)\b|\bwas £[\d,.]+\s*(?:,|/|→|->|-|–)?\s*(?:now\s*)?£|\brrp £?\d[^.]*\bnow £", re.I)
UNSAFE = re.compile(r"\b(died|dies|death|killed|tragic|tragedy|funeral|war|terror\w*|attack|election|vote|voting|minister|"
                    r"government|brexit|tory|tories|labour party|reform uk|trump|biden|starmer|immigra\w*|refugee\w*)\b", re.I)
PLACEHOLDER = re.compile(r"\{[a-z_][a-z0-9_]*\}|\bNone\b(?! (?:of|at|in|for|this|that|yet|so)\b)(?! [a-z])|\bnan\b|\bNaN\b|\bundefined\b|\bnull\b|£0(?:\.00)?\b(?![.\d])|\[object Object\]|\bTODO\b|\bXXX\b|lorem ipsum")
NEGATED = re.compile(r"\b(no|not|never|without|nor|zero|avoid|won'?t|don'?t use)\b[^.!?]*$", re.I)
US_UK = {"color": "colour", "colors": "colours", "favorite": "favourite", "favorites": "favourites", "center": "centre",
         "gray": "grey", "organize": "organise", "organized": "organised", "personalized": "personalised", "realize": "realise",
         "analyze": "analyse", "catalog": "catalogue", "jewelry": "jewellery", "mom": "mum", "vacation": "holiday",
         "pants": "trousers", "sneakers": "trainers", "fall season": "autumn", "license": "licence (noun)", "practise": None}


def _visible(s):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s)
    s = re.sub(r"(?s)<!--.*?-->", " ", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def check_text(text, where="copy", marketing=True):
    """Problems in one piece of copy, as short sentences. Empty list = fine."""
    t = text or ""
    probs = []
    if marketing:
        m = RETAILERS.search(t)
        if m:
            probs.append(f"{where}: names a retailer (\"{m.group(0)}\"). Say \"multiple UK retailers\".")
    for m in URGENCY.finditer(t):
        if NEGATED.search(t[max(0, m.start() - 30):m.start()]):
            continue  # "no countdown timers", "never fake urgency"
        probs.append(f"{where}: urgency or \"was\" wording (\"{m.group(0)}\").")
        break
    m = UNSAFE.search(t)
    if m:
        probs.append(f"{where}: political or tragic subject (\"{m.group(0)}\").")
    for m in PLACEHOLDER.finditer(t.replace("{price}", "£49.99")):
        if m.group(0).startswith("{") and t[max(0, m.start() - 1):m.start()] == "/":
            continue  # a URL pattern such as /prices/{model_id}/
        probs.append(f"{where}: broken placeholder (\"{m.group(0)}\").")
        break
    for us, uk in (US_UK.items() if marketing else ()):
        if uk and re.search(rf"\b{re.escape(us)}\b", t, re.I):
            probs.append(f"{where}: US spelling \"{us}\" (use \"{uk}\").")
            break
    if re.search(r"!{2,}|\?{2,}", t):
        probs.append(f"{where}: doubled punctuation.")
    return probs


def check_page(path, s):
    """Structural checks for an HTML page an agent built or changed."""
    probs = []
    title = re.search(r"(?is)<title>(.*?)</title>", s)
    desc = re.search(r'(?is)<meta\s+name="description"\s+content="([^"]*)"', s)
    h1 = re.findall(r"(?is)<h1\b", s)
    if not title or not title.group(1).strip():
        probs.append(f"{path}: no title.")
    elif not 15 <= len(html.unescape(title.group(1).strip())) <= 70:
        probs.append(f"{path}: title is {len(title.group(1).strip())} characters (aim for 15 to 70).")
    if not desc:
        probs.append(f"{path}: no meta description.")
    elif not 50 <= len(html.unescape(desc.group(1))) <= 165:
        probs.append(f"{path}: description is {len(desc.group(1))} characters (aim for 50 to 165).")
    if len(h1) != 1:
        probs.append(f"{path}: {len(h1)} H1 headings (should be exactly one).")
    for img in re.findall(r"(?is)<img\b[^>]*>", s):
        if not re.search(r'\balt=', img) and 'aria-hidden="true"' not in img and 'role="presentation"' not in img:
            probs.append(f"{path}: an image has no alt text.")
            break
    probs += check_text(_visible(s), where=path, marketing=False)
    probs += check_disclosure(path, s)
    return probs


# Ads and consumer-law check (ideas board "compliance-check", John 20 Nov 2026). The ASA/CAP Code
# applies to affiliate marketing, on our own site and social media: it must be obviously
# identifiable as advertising (asa.org.uk/advice-online/affiliate-marketing.html). Pages with buy
# links must say plainly that we may earn a commission; "aff" on its own is not enough.
BUY_LINK = re.compile(r'href="[^"]*(awin1\.com|/go/|clickref=|affiliate)', re.I)
DISCLOSED = re.compile(r"(earn|receive|get) (a )?commission|reader-supported|affiliate links?\b.{0,60}(commission|earn)|#ad\b|\badvert", re.I)


def check_disclosure(path, s):
    if not BUY_LINK.search(s) and not re.search(r"data-buy|pp-btn", s):
        return []
    if DISCLOSED.search(_visible(s)):
        return []
    return [f"{path}: has buy links but no affiliate disclosure (say plainly that we may earn a commission, near the links)."]


def audit_site():
    """Whole-site sweep: every built page with buy links must carry the disclosure. Run with --audit."""
    bad = []
    for f in ROOT.rglob("*.html"):
        rel = f.relative_to(ROOT).as_posix()
        if rel.startswith((".git/", "node_modules/")) or "/wild-nine/" in rel:
            continue
        probs = check_disclosure(rel, f.read_text(encoding="utf-8", errors="replace"))
        if probs:
            bad.append(rel)
    save_report("editor-audit.json", {"about": "Editor: whole-site check that every page with buy links says we may earn a commission (ASA/CAP: affiliate ads must be obviously identifiable).",
                                      "pagesMissingDisclosure": bad[:500], "count": len(bad)})
    print(f"audit: {len(bad)} pages with buy links and no disclosure")
    for b in bad[:40]:
        print("  ", b)
    return bad


def check_json_copy(path, s):
    """Copy inside agent JSON files (moderation, experiments, tuning...): text values only."""
    probs = []
    try:
        d = json.loads(s)
    except ValueError as e:
        return [f"{path}: not valid JSON ({e})."]

    def walk(x, k=""):
        if isinstance(x, dict):
            for kk, v in x.items():
                if not kk.startswith("_") and kk not in ("about", "history", "_scores"):
                    walk(v, kk)
        elif isinstance(x, list):
            for v in x:
                walk(v, k)
        elif isinstance(x, str) and k in ("default", "b", "text", "title", "subject", "line", "headline", "sub", "caption", "pitch", "verdict"):
            probs.extend(check_text(x, where=f"{path} ({k})"))
    walk(d)
    return probs


def changed_files():
    r = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT, capture_output=True, text=True)
    return [line[3:].strip().strip('"') for line in r.stdout.splitlines() if line[3:].strip()]


def check_files(paths):
    out = {}
    for p in paths:
        f = ROOT / p
        if not f.is_file():
            continue
        s = f.read_text(encoding="utf-8", errors="replace")
        if p.endswith(".html") and "/wild-nine/" not in p:
            probs = check_page(p, s)
        elif p.endswith(".json") and not p.startswith("data/agents/"):
            probs = check_json_copy(p, s)
        elif p.endswith((".txt", ".md")):
            probs = check_text(s, where=p, marketing=False)
        else:
            probs = []
        if probs:
            out[p] = probs
    return out


def gate(paths):
    """Fix pack gate: returns (blocked {path: problems}, notes). Blocked files are put back as they were."""
    found = check_files(paths)
    blocked = {}
    for p, probs in found.items():
        serious = [x for x in probs if "no affiliate disclosure" in x or "names a retailer" in x or "urgency" in x or "political" in x or "placeholder" in x or "not valid JSON" in x]
        if serious:
            blocked[p] = serious + [x for x in probs if x not in serious]
    save_report("editor-findings.json", {
        "about": "Editor: rule checks on everything the agents changed today. Serious problems hold the file back; the rest are notes.",
        "held": blocked, "notes": {p: v for p, v in found.items() if p not in blocked},
    })
    return blocked, {p: v for p, v in found.items() if p not in blocked}


def live(plan):
    """Only the posts that will go out. A post that's been swapped for a newer one stays in the plan marked 'skipped';
    reading both, the Editor saw doubles and held the old and the new, so neither would post (31 Dec 2026)."""
    return [p for p in plan.get("posts", []) if not p.get("skipped")]


def dump_posts():
    """The coming week's social posts, for Claude's review."""
    from agent_common import now
    try:
        plan = json.loads((OUT / "content-plan.json").read_text(encoding="utf-8"))
    except Exception:
        plan = {"posts": []}
    plan = {"posts": live(plan)}
    today = str(now().date())
    keep = ("id", "date", "theme", "style", "hook", "headline", "sub", "captions", "sound", "editor", "thumb")
    only = set(os.environ.get("ONLY_POSTS", "").split())
    def fixable(p):  # the on-screen fields the correction step can change (src.sc), short values only
        sc = (p.get("src") or {}).get("sc") or {}
        return {k: v for k, v in sc.items() if isinstance(v, (str, int, float)) and len(str(v)) < 300}
    txt = json.dumps([dict({k: p.get(k) for k in keep}, script=fixable(p)) for p in plan.get("posts", [])
                      if p.get("date", "") >= today and (not only or p["id"] in only)], indent=1, ensure_ascii=False)
    print(txt)
    # tell the workflow whether these posts were already reviewed (saves Claude runs)
    import hashlib
    hh = hashlib.sha1(txt.encode())
    # and the images themselves: a carousel re-rendered with the same words (21 Dec 2026: the data cover got its
    # product photo, the winter carousel its frost photo) must still be looked at again
    root = OUT.parent.parent
    for p in plan.get("posts", []):
        if p.get("date", "") < today or (only and p["id"] not in only):
            continue
        for f in [p.get("card"), p.get("thumb")] + list(p.get("slides") or []):
            if f and not str(f).startswith("http"):
                try:
                    hh.update((root / str(f).lstrip("/")).read_bytes())
                except OSError:
                    pass
    h = hh.hexdigest()
    try:
        last = json.loads((OUT / "editor-review.json").read_text(encoding="utf-8")).get("postsHash")
    except Exception:
        last = None
    # a held post remade by hand (new video, same words) waits for a re-review: never skip that run
    # (20 Dec 2026: The Stocking's new ending sat unreviewed because its captions hadn't changed)
    try:
        log = json.loads(FIXLOG.read_text(encoding="utf-8")) if FIXLOG.exists() else {}
        held = json.loads((OUT / "editor-holds.json").read_text(encoding="utf-8")).get("posts", [])
    except Exception:
        log, held = {}, []
    waiting = [x for x in log.get("awaitingReview", []) if x in held]
    open("/tmp/posts.hash", "w").write(h)
    open("/tmp/posts.same", "w").write("1" if h == last and not waiting else "0")


def _duration(vid):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vid], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def motion_report(vid, dur):
    """How much the picture changes, measured: 12 small grey frames across the first 85% (the end card left out);
    "STATIC" when no frame differs from the one before by more than a few levels: a still photo with text on it.
    Also flags mostly black frames."""
    from PIL import Image, ImageChops, ImageStat
    import tempfile
    frames, dark = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(12):
            f = os.path.join(tmp, f"m{i}.png")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{dur * 0.85 * i / 11:.2f}", "-i", vid, "-frames:v", "1",
                            "-vf", "scale=96:-1,format=gray", f], capture_output=True)
            if os.path.exists(f):
                im = Image.open(f).convert("L")
                frames.append(im)
                dark += ImageStat.Stat(im).mean[0] < 18
    if len(frames) < 4:
        return "motion: unknown (couldn't read the video)"
    # the share of the picture that really changes between steps (pixels moving more than 30 levels); a still photo
    # with words changing on it is under 2% for most steps (measured on the old Budget or Bougie and community posts)
    still = 0
    for a, b in zip(frames, frames[1:]):
        changed = ImageStat.Stat(ImageChops.difference(a, b).point(lambda x: 255 if x > 30 else 0)).mean[0] / 255
        still += changed < 0.02
    n = len(frames) - 1
    verdict = "STATIC" if still >= 6 else "LOW" if still >= 4 else "OK"
    note = {"STATIC": "a still picture with text changing on it: hold it, it needs a real film",
            "LOW": "little movement: check it isn't one photo for most of its length", "OK": "moves"}[verdict]
    out = f"motion: {verdict} ({still} of {n} steps barely change the picture) - {note}"
    if dark >= 4:
        out += f"\nblack: {dark} of {len(frames)} frames are mostly black - check for a broken render"
    return out


def dump_frames(dest):
    """Cards and three frames from each coming video, for Claude to look at (premium visual check)."""
    from agent_common import now
    from datetime import date, timedelta
    d = os.path.abspath(dest)
    os.makedirs(d, exist_ok=True)
    try:
        plan = json.loads((OUT / "content-plan.json").read_text(encoding="utf-8"))
    except Exception:
        plan = {"posts": []}
    today = str(now().date())
    only = set(os.environ.get("ONLY_POSTS", "").split())
    for p in [x for x in live(plan) if x.get("date", "") >= today and (not only or x["id"] in only)][:10]:
        card = ROOT / str(p.get("card", "")).lstrip("/")
        if card.is_file():
            subprocess.run(["cp", str(card), os.path.join(d, f"{p['id']}-card.jpg")])
        thumb = ROOT / str(p.get("thumb", "")).lstrip("/")
        if thumb.is_file():
            subprocess.run(["cp", str(thumb), os.path.join(d, f"{p['id']}-thumbnail.jpg")])
        day = date.fromisoformat(p["date"])
        monday = day - timedelta(days=day.weekday())
        vid = os.path.join(d, f"{p['id']}.mp4")
        subprocess.run(["gh", "release", "download", f"pack-{monday}", "-p", f"{p['id']}.mp4", "-O", vid, "--clobber"],
                       cwd=ROOT, capture_output=True)
        if os.path.exists(vid):
            dur = _duration(vid) or 9.0
            for i in range(5):  # start to end, so a still video shows as five near-identical frames (17 Dec 2026)
                t = f"{dur * (0.06 + 0.88 * i / 4):.2f}"
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", t, "-i", vid, "-frames:v", "1",
                                "-vf", "scale=540:-1", os.path.join(d, f"{p['id']}-frame{i + 1}.jpg")])
            with open(os.path.join(d, f"{p['id']}-motion.txt"), "w") as fh:
                fh.write(motion_report(vid, dur))
            os.remove(vid)
    print("\n".join(sorted(os.listdir(d))))


def gh(method, path, body=None):
    from agent_common import http
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not (repo and tok and os.environ.get("GITHUB_ACTIONS") == "true"):
        print("(not in GitHub Actions: would", method, path, ")")
        return None
    s, _, t = http(f"https://api.github.com/repos/{repo}{path}", method=method, body=body,
                   headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    return s


def lookahead(points, before):
    """John (2 Dec 2026): "I need a forward looking view of its thoughts so we can fix problems before posts are
    late." Every held post that hasn't gone out yet, soonest first, with how long is left and what to fix, in
    data/agents/editor-lookahead.json, a pinned "Editor look-ahead" issue, and an email when something new is held."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from agent_common import now, email_owner
    uk = ZoneInfo("Europe/London")
    try:
        plan = live(json.loads((OUT / "content-plan.json").read_text(encoding="utf-8")))
        held = json.loads((OUT / "editor-holds.json").read_text(encoding="utf-8"))
    except Exception as e:
        print("look-ahead skipped:", e)
        return
    released = set()
    for r in held.get("released", []):
        if str(r.get("why", "")).startswith("Dropped"):
            continue  # a dropped post's id is reused by its replacement, which still needs the Editor (7 Dec 2026)
        released.update([r["post"]] if r.get("post") else r.get("posts", []))
    hold_ids = set(held.get("posts", [])) - released
    t_now = now().astimezone(uk)
    rows = []
    for p in plan:
        if p["id"] not in hold_ids or (p.get("posted") or {}).get("instagram"):
            continue
        hh, mm = (p.get("slot") or "12:30").split(":")
        due = datetime.fromisoformat(p["date"]).replace(hour=int(hh), minute=int(mm), tzinfo=uk)
        if due < t_now - timedelta(hours=12):
            continue
        why = [x.split(":", 1)[1].strip() if ":" in x else x for x in points if x.startswith(p["id"])]
        fix = " ".join(why)[:600] or str(held.get("reasons", {}).get(p["id"], ""))[:600] or \
            "Reason not recorded (held before 19 Dec 2026). Ask Claude to queue it for a re-review."
        rows.append({"post": p["id"], "what": p.get("headline") or p.get("hook") or p.get("theme", ""), "due": due.strftime("%a %d %b %H:%M"),
                     "hoursLeft": round((due - t_now).total_seconds() / 3600, 1), "fix": fix,
                     "new": p["id"] not in before})
    rows.sort(key=lambda r: r["hoursLeft"])
    save_report("editor-lookahead.json", {"about": "Held posts that haven't gone out yet, soonest first: fix these before they're due.",
                                          "posts": rows})
    def when(h):
        return "overdue" if h < 0 else (f"in {h:.0f}h" if h < 48 else f"in {h / 24:.0f} days")
    urgent = [r for r in rows if r["hoursLeft"] < 36]
    lines = [f"**{len(rows)} post(s) held, {len(urgent)} due within 36 hours.** Soonest first. Fix, or tell Claude to release it.", "",
             "| Due | Post | When | What to fix |", "|---|---|---|---|"]
    lines += [f"| {r['due']} | {r['what'][:40]} | {'🔴 ' if r['hoursLeft'] < 36 else ''}{when(r['hoursLeft'])} | {r['fix'][:300]} |" for r in rows]
    body = "\n".join(lines) if rows else "✅ Nothing held. Every upcoming post passed the Editor."
    # one issue, kept up to date (found by its label)
    try:
        from agent_common import http
        repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if repo and tok and os.environ.get("GITHUB_ACTIONS") == "true":
            hdr = {"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"}
            gh("POST", "/labels", {"name": "editor-lookahead", "color": "fbca04", "description": "The Editor's view of upcoming posts"})
            _, _, txt = http(f"https://api.github.com/repos/{repo}/issues?labels=editor-lookahead&state=open", headers=hdr)
            found = json.loads(txt or "[]")
            if found:
                gh("PATCH", f"/issues/{found[0]['number']}", {"body": body})
            else:
                gh("POST", "/issues", {"title": "Editor look-ahead", "body": body, "labels": ["editor-lookahead"]})
    except Exception as e:
        print("look-ahead issue skipped:", e)
    fresh = [r for r in rows if r["new"]]
    if fresh:
        html = "<p><b>The Editor has held {} upcoming post(s).</b> Soonest first:</p><table cellpadding='6' style='border-collapse:collapse'>".format(len(fresh))
        html += "".join(f"<tr><td><b>{r['due']}</b><br>{when(r['hoursLeft'])}</td><td><b>{r['what']}</b><br>{r['fix']}</td></tr>" for r in fresh)
        html += "</table><p>Reply to Claude with “fix them” or “release &lt;post&gt;”. The full list is on the Editor look-ahead issue.</p>"
        soon = min(r["hoursLeft"] for r in fresh)
        email_owner(f"Editor: {len(fresh)} post(s) held, the first {when(soon)}", html)
    print("look-ahead:", len(rows), "held upcoming,", len(urgent), "urgent,", len(fresh), "new")


def act_on_verdict(path):
    """Turn Claude's verdict into a pull request comment, a label and post holds."""
    from agent_common import now
    try:
        v = json.loads(open(path, encoding="utf-8").read())
    except Exception as e:
        print("verdict unreadable:", e)
        return
    verdict = "block" if str(v.get("verdict", "")).lower() == "block" else "ok"
    points = [str(x) for x in (v.get("points") or [])][:15]
    rep = {"about": "The Editor's last Claude review (house style, facts, tone, premium visuals).",
           "verdict": verdict, "summary": str(v.get("summary", ""))[:300], "points": points, "what": os.environ.get("WHAT", "")}
    try:
        old_rep = json.loads((OUT / "editor-review.json").read_text(encoding="utf-8"))
        rep["postsHash"] = old_rep.get("postsHash")
    except Exception:
        pass
    if os.path.exists("/tmp/posts.hash") and "content" in os.environ.get("WHAT", ""):
        rep["postsHash"] = open("/tmp/posts.hash").read().strip()
    save_report("editor-review.json", rep)
    holds = [str(x) for x in (v.get("holdPosts") or [])]
    if isinstance(v.get("fixes"), dict):
        open("/tmp/editor-fixes.json", "w").write(json.dumps(v["fixes"]))
    f = OUT / "editor-holds.json"
    try:
        held = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        held = {}
    # John has the final say: once he has released a post, the Editor's later notes on it go in the
    # report but don't hold it again (25 Nov 2026: Doomsday was re-held three times over design taste).
    released = set()
    for r in held.get("released", []):
        if str(r.get("why", "")).startswith("Dropped"):
            continue  # a dropped post's id is reused by its replacement, which still needs the Editor (7 Dec 2026)
        released.update([r["post"]] if r.get("post") else r.get("posts", []))
    holds = [h for h in holds if h not in released]
    # posts remade by hand after a hold (e.g. mode hhfix) are released if this review passes them
    try:
        log = json.loads(FIXLOG.read_text(encoding="utf-8")) if FIXLOG.exists() else {}
    except Exception:
        log = {}
    waiting = [x for x in log.get("awaitingReview", []) if x in held.get("posts", [])]
    if waiting and "content" in os.environ.get("WHAT", ""):
        passed = [x for x in waiting if x not in holds]
        for pid in passed:
            held["posts"] = [x for x in held["posts"] if x != pid]
            held.setdefault("released", []).append({"post": pid, "date": str(now().date()),
                                                    "why": "Editor re-review passed after the post was remade: " + str(v.get("summary", ""))[:200]})
            log["posts"].setdefault(pid, {"history": []}).setdefault("history", []).append({"date": str(now().date()), "result": "released by the Editor"})
        log["awaitingReview"] = [x for x in log["awaitingReview"] if x not in waiting]
        FIXLOG.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        f.write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("re-reviewed after a remake: released", passed or "none")
    if holds:
        # keep each hold's reason with the hold (19 Dec 2026: the look-ahead said only "See the Editor's review",
        # and that review is overwritten by the next run, so John couldn't see what to fix)
        reasons = dict(held.get("reasons", {}))
        for h in holds:
            why = [x.split(":", 1)[1].strip() if ":" in x else x for x in points if x.startswith(h)]
            if why:
                reasons[h] = " ".join(why)[:900]
        keep = sorted(set(held.get("posts", []) + holds))[-80:]
        f.write_text(json.dumps({"about": "Social posts the Editor held back; they won't auto-post.",
                                 "updated": str(now().date()), "posts": keep,
                                 "reasons": {k: v_ for k, v_ in reasons.items() if k in keep},
                                 "released": held.get("released", [])}, indent=1) + "\n", encoding="utf-8")
    lookahead(points, set(held.get("posts", [])))
    pr = os.environ.get("PR")
    if pr:
        head = "⛔ **Editor: please don't merge yet.**" if verdict == "block" else "✅ **Editor: reads well.**"
        body = head + " " + str(v.get("summary", "")) + ("\n\n" + "\n".join("- " + p for p in points) if points else "")
        if verdict == "block":
            body += "\n\nTick the *skip* box for the item(s) above, or close the pack; the agents will try again tomorrow."
            gh("POST", "/labels", {"name": "do-not-merge", "color": "b60205", "description": "A check found a problem with this pack"})
            gh("POST", f"/issues/{pr}/labels", {"labels": ["do-not-merge"]})
        gh("POST", f"/issues/{pr}/comments", {"body": body})
    print("editor verdict:", verdict, len(points), "points,", len(holds), "posts held")


# ---------------- the correction loop (John, 6 Dec 2026) ----------------
# design > Editor review > correct > Editor review > release (only if the Editor approves).
# After the first review, correct() applies the Editor's own fixes to each held post and rebuilds it;
# the Editor then looks again at just those posts, and recheck() releases the ones it now passes.
# Two rounds at most per post; anything that still fails, or needs a code change or a creative call,
# stays held and goes to John on the look-ahead and by email, as before.
MAX_ROUNDS = 2
FIXLOG = OUT / "editor-fixes.json"


def correct(path="/tmp/editor-fixes.json"):
    from agent_common import now
    try:
        fixes = json.loads(open(path, encoding="utf-8").read())
    except Exception:
        print("no fixes from the Editor"); return
    try:
        held = set(json.loads((OUT / "editor-holds.json").read_text(encoding="utf-8")).get("posts", []))
    except Exception:
        held = set()
    try:
        log = json.loads(FIXLOG.read_text(encoding="utf-8"))
    except Exception:
        log = {"about": "The Editor's automatic corrections: what it changed on each held post and how it went.", "posts": {}}
    sys.path.insert(0, os.path.dirname(__file__))
    import agent_content as C
    done = []
    for pid, fx in fixes.items():
        entry = log["posts"].setdefault(pid, {"rounds": 0, "history": []})
        if pid not in held or not isinstance(fx, dict):
            continue
        if fx.get("needsJohn"):
            entry["history"].append({"date": str(now().date()), "result": "needs John", "why": str(fx["needsJohn"])[:300]})
            continue
        if entry["rounds"] >= MAX_ROUNDS:
            entry["history"].append({"date": str(now().date()), "result": f"stopped after {MAX_ROUNDS} rounds: needs John"})
            continue
        edits = [e for e in (fx.get("edits") or []) if isinstance(e, dict) and e.get("where")]
        try:
            applied = C.rebuild_post(pid, edits, rebuild=bool(fx.get("rebuild")))
        except Exception as e:
            applied = None
            print("correction failed:", pid, str(e)[:200])
        entry["rounds"] += 1
        entry["history"].append({"date": str(now().date()), "round": entry["rounds"], "edits": edits, "rebuild": bool(fx.get("rebuild")),
                                 "result": "corrected, waiting for the Editor" if applied is not None else "couldn't apply: needs John"})
        if applied is not None:
            done.append(pid)
            print("corrected", pid, len(applied), "edit(s)", "+ rebuilt" if fx.get("rebuild") else "")
    FIXLOG.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    open("/tmp/corrected.txt", "w").write(" ".join(done))
    print("corrected:", done or "none")


def recheck(path):
    """The Editor's second look at corrected posts: release those it now passes, keep the rest held."""
    from agent_common import now
    corrected = open("/tmp/corrected.txt").read().split() if os.path.exists("/tmp/corrected.txt") else []
    if not corrected:
        return
    try:
        v = json.loads(open(path, encoding="utf-8").read())
    except Exception as e:
        print("re-review unreadable, posts stay held:", e); return
    still = set(str(x) for x in (v.get("holdPosts") or []))
    f = OUT / "editor-holds.json"
    held = json.loads(f.read_text(encoding="utf-8"))
    log = json.loads(FIXLOG.read_text(encoding="utf-8")) if FIXLOG.exists() else {"posts": {}}
    passed = [p for p in corrected if p not in still]
    for pid in passed:
        held["posts"] = [x for x in held.get("posts", []) if x != pid]
        held.setdefault("released", []).append({"post": pid, "date": str(now().date()),
                                                "why": "Editor re-review passed after its automatic corrections: " + str(v.get("summary", ""))[:200]})
        log["posts"].setdefault(pid, {"rounds": 1, "history": []})["history"].append({"date": str(now().date()), "result": "released by the Editor"})
    for pid in corrected:
        if pid in still:
            log["posts"].setdefault(pid, {"rounds": 1, "history": []})["history"].append(
                {"date": str(now().date()), "result": "still held after correction",
                 "why": " ".join(x for x in (v.get("points") or []) if str(x).startswith(pid))[:400]})
    held["updated"] = str(now().date())
    f.write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    FIXLOG.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    points = [str(x) for x in (v.get("points") or [])]
    lookahead(points, set(held.get("posts", [])) | set(corrected))
    print("re-review: released", passed or "none", "| still held", sorted(still & set(corrected)) or "none")


def main():
    if "--correct" in sys.argv:
        return correct()
    if "--recheck" in sys.argv:
        return recheck(sys.argv[sys.argv.index("--recheck") + 1])
    if "--posts" in sys.argv:
        return dump_posts()
    if "--frames" in sys.argv:
        return dump_frames(sys.argv[sys.argv.index("--frames") + 1])
    if "--verdict" in sys.argv:
        return act_on_verdict(sys.argv[sys.argv.index("--verdict") + 1])
    if "--audit" in sys.argv:
        return audit_site()
    if "--text" in sys.argv:
        probs = check_text(sys.argv[sys.argv.index("--text") + 1])
        print("\n".join(probs) or "fine")
        sys.exit(1 if probs else 0)
    blocked, notes = gate(changed_files())
    for p, v in {**blocked, **notes}.items():
        print(("HELD " if p in blocked else "note ") + p + ": " + " | ".join(v))
    print(f"editor: {len(blocked)} held, {len(notes)} with notes")


if __name__ == "__main__":
    main()
