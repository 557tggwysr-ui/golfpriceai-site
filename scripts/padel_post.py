"""Posts PadelPrice AI's planned posts to its own Instagram (John, 31 Dec 2026). TikTok stays by hand.

.github/workflows/padel-post.yml runs it. The posts are in data/padel-posts.json; nothing goes out unless John has ticked it
on the padel approval board (one GitHub issue that stays open, separate from the golf one).
  run    keep the board up to date, then post anything ticked that is due today (up to three hours late)
  check  is everything connected and ready? Posts nothing.
Safeguards: it uses its own two secrets (PADEL_IG_ACCESS_TOKEN, PADEL_IG_USER_ID), asks Instagram for the account's name first
and stops unless it's padelpriceai, and looks at the account's latest posts so the same one can't go out twice.
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import OUT, SITE, email_owner, http, now
import padel_pack
import tick_week  # one box for a whole week

ACCOUNT = "padelpriceai"
BOARD = "🎾 PADEL: approve posts (always open: tick here)"
LABEL = "padel-posts"
STATE = OUT / "padel-posted.json"
UK = ZoneInfo("Europe/London")
LATE = timedelta(hours=3)
TOK = (os.environ.get("PADEL_IG_ACCESS_TOKEN") or "").strip()
UID = (os.environ.get("PADEL_IG_USER_ID") or "").strip()
API = "https://graph.facebook.com/v21.0" if TOK.startswith("EAA") else "https://graph.instagram.com/v21.0"


def ig_posts():
    """The posts meant for Instagram that are ready to go (the TikTok-only films carry "ig": false)."""
    return [p for p in padel_pack.posts() if not p.get("waiting") and p.get("ig", True)]


def due_at(p):
    return datetime.fromisoformat(f"{p['date']}T{p.get('time') or '19:30'}").replace(tzinfo=UK)


def due(posts, ticked, done, t):
    return [p for p in posts if p["id"] in ticked and p["id"] not in done and due_at(p) <= t <= due_at(p) + LATE]


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"about": "PadelPrice AI posts that have gone out on Instagram (scripts/padel_post.py). No figures here.", "posted": {}, "nudged": []}


# ---------------- the approval board ----------------
def gh(method, path, body=None):
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not tok or not repo:
        return None
    s, _, txt = http(f"https://api.github.com/repos/{repo}{path}", method=method, body=body,
                     headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    try:
        return json.loads(txt) if 200 <= s < 300 and txt else None
    except ValueError:
        return None


def ticks(body):
    return tick_week.approved(body)


def board_body(posts, ticked, done, t):
    out = ["Tick a post and it goes out on **PadelPrice AI's Instagram** at its time. Untick it to stop it. "
           "The box at the top of a week approves everything under it, except posts on hold (⏸). "
           "**Don't close this issue**: it updates itself and keeps your ticks.",
           "TikTok is still by hand, from the content page.", f"See every post first: {SITE}/social/pack/#padel", ""]
    rows = []
    for p in posts:
        d = due_at(p)
        if p["id"] in done or not t - LATE <= d <= t + timedelta(days=21):
            continue
        rows.append((d.date(), f"\n### {d.strftime('%a')} {d.day} {d.strftime('%b')}" + (" (today)" if d.date() == t.date() else ""),
                     f"- [{'x' if p['id'] in ticked else ' '}] **{p['id']}** · {d.strftime('%H:%M')} · {p['title']} ({p['kind'].lower()})"
                   + (f" · ⏸ **{p['ok']}**" if p.get("ok") else "")))
    out += tick_week.lay_out(rows, t.date())
    if not rows:
        out.append("Nothing to approve in the next three weeks.")
    return "\n".join(out) + "\n"


def board(posts, done, t):
    """Keeps the board up to date and returns what's ticked. None if GitHub can't be read: then nothing is posted."""
    found = gh("GET", f"/issues?state=all&labels={LABEL}&per_page=20")
    if found is None:
        return None
    b = next((i for i in found if i.get("title") == BOARD), None)
    if not b:
        gh("POST", "/labels", {"name": LABEL, "color": "1F4FB8", "description": "PadelPrice AI posts to approve"})
        gh("POST", "/issues", {"title": BOARD, "body": board_body(posts, set(), done, t), "labels": [LABEL]})
        return set()
    b = gh("GET", f"/issues/{b['number']}") or b  # read just before writing, so a tick made mid-run is kept
    ticked, new = ticks(b.get("body")), {}
    body = board_body(posts, ticked, done, t)
    if body.strip() != (b.get("body") or "").replace("\r\n", "\n").strip():
        new["body"] = body
    if b.get("state") != "open":
        new["state"] = "open"
    if new:
        gh("PATCH", f"/issues/{b['number']}", new)
    return ticked


# ---------------- Instagram ----------------
class Refused(Exception):
    pass


def ask(method, path, body=None):
    if method == "GET":
        s, _, txt = http(f"{API}/{path}{'&' if '?' in path else '?'}access_token={TOK}", timeout=60)
    else:
        s, _, txt = http(f"{API}/{path}", method=method, body={**body, "access_token": TOK}, timeout=90)
    try:
        j = json.loads(txt or "{}")
    except ValueError:
        j = {}
    if s != 200:
        e = j.get("error") or {}
        raise Refused(f"{s}: {str(e.get('error_user_msg') or e.get('message') or 'no answer')[:200]}".replace(TOK or "\0", "…"))
    return j


def ready(cid):
    """Instagram works on a container before it can be used: a few seconds for pictures, up to a few minutes for a film."""
    for _ in range(40):
        c = ask("GET", f"{cid}?fields=status_code").get("status_code")
        if c == "FINISHED":
            return cid
        if c in ("ERROR", "EXPIRED"):
            raise Refused("Instagram couldn't process the file")
        time.sleep(8)
    raise Refused("Instagram took too long over the file")


def make(body, *extras):
    """A container with every extra Instagram will take. Extras are labels and tags: if one is refused, the post still goes."""
    extras = [x for x in extras if x]
    while True:
        try:
            full = dict(body)
            for x in extras:
                full.update(x)
            return ask("POST", f"{UID}/media", full)["id"]
        except Refused as e:
            if not extras:
                raise
            print("not accepted, trying without:", list(extras.pop()), "-", e)


def container(p):
    cap = p["caption"]
    labels = [{"is_ai_generated": "true"} if p.get("ai") or p.get("aiVoice") else None,
              {"is_paid_partnership": "true"} if cap.lstrip().startswith("#Ad") and TOK.startswith("EAA") else None,
              {"collaborators": p["collaborators"]} if p.get("collaborators") else None]
    if p.get("video"):
        return ready(make({"media_type": "REELS", "video_url": SITE + p["video"], "cover_url": SITE + p["cover"], "caption": cap,
                           "share_to_feed": "true"}, *labels))
    kids = []
    for i, u in enumerate(p["slides"][:10]):
        if i == 0 and p.get("slideVideo"):
            try:
                kids.append(ready(make({"media_type": "VIDEO", "video_url": SITE + p["slideVideo"], "is_carousel_item": "true"})))
                continue
            except Refused as e:
                print("moving slide not accepted, using the still:", e)
        kids.append(make({"image_url": SITE + u, "is_carousel_item": "true"}, {"user_tags": p["tags"]} if i == 0 and p.get("tags") else None))
    return ready(make({"media_type": "CAROUSEL", "children": ",".join(kids), "caption": cap}, *labels))


def account():
    if not TOK or not UID:
        raise Refused("PADEL_IG_ACCESS_TOKEN or PADEL_IG_USER_ID isn't set")
    name = (ask("GET", f"{UID}?fields=username").get("username") or "").lower()
    if name != ACCOUNT:
        raise Refused(f"the secrets belong to @{name or 'nobody'}, not @{ACCOUNT}: nothing posted")
    return name


def first_line(s):
    return (s or "").strip().split("\n")[0].strip()


def already_there(p):
    """The same caption opening among the account's latest posts means it has gone out (by hand, or a run that couldn't save)."""
    for m in ask("GET", f"{UID}/media?fields=id,caption&limit=12").get("data", []):
        if first_line(m.get("caption")) == first_line(p["caption"]):
            return m["id"]
    return None


def missing(p):
    out = []
    for u in ([p["video"], p["cover"]] if p.get("video") else p["slides"] + ([p["slideVideo"]] if p.get("slideVideo") else [])):
        if http(SITE + u, method="HEAD")[0] != 200:
            out.append(u)
    return out


# ---------------- the two modes ----------------
def run():
    t, st, posts = now().astimezone(UK), load_state(), ig_posts()
    ticked = board(posts, st["posted"], t)
    if ticked is None:
        print("couldn't read the approval board: nothing posted")
        return
    todays = [p for p in posts if p["date"] == str(t.date()) and p["id"] not in st["posted"]]
    for p in todays:  # one email on the day if it still needs a tick
        if TOK and p["id"] not in ticked and p["id"] not in st["nudged"] and t.hour >= 12 and t <= due_at(p):
            st["nudged"].append(p["id"])
            email_owner(f"PadelPrice AI · tonight's post needs your tick: {p['title']}",
                        f"<p><b>{p['title']}</b> is planned for {p.get('time')} today and isn't ticked yet.</p><p>Tick <b>{p['id']}</b> on the padel "
                        f"approval board and it goes out by itself. If you'd rather leave it, do nothing.</p>")
    for p in due(posts, ticked, st["posted"], t):
        try:
            account()
            mid = already_there(p)
            if mid:
                print("already on Instagram:", p["id"])
            else:
                mid = ask("POST", f"{UID}/media_publish", {"creation_id": container(p)})["id"]
                print("posted:", p["id"])
            st["posted"][p["id"]] = {"instagram_id": mid, "at": now().isoformat(timespec="minutes")}
        except Refused as e:
            print("not posted:", p["id"], e)
            if f"fail-{p['id']}" not in st["nudged"]:
                st["nudged"].append(f"fail-{p['id']}")
                email_owner(f"PadelPrice AI · {p['title']} hasn't posted",
                            f"<p>Instagram said: <b>{e}</b></p><p>It tries again until {(due_at(p) + LATE).strftime('%H:%M')}. To be safe, you can post it by "
                            f"hand from {SITE}/social/pack/#padel. It won't go out twice.</p>")
    STATE.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def check():
    bad = 0
    try:
        print(f"✅ connected to @{account()}")
        print("✅ can read its posts:", len(ask("GET", f"{UID}/media?fields=id&limit=3").get("data", [])), "seen")
    except Refused as e:
        bad += 1
        print("❌", e)
    t = now().astimezone(UK)
    ticked = board(ig_posts(), load_state()["posted"], t) or set()
    for p in ig_posts():
        if t - LATE <= due_at(p) <= t + timedelta(days=8):
            m = missing(p)
            bad += bool(m)
            print("❌ files missing" if m else "✅ files ready", "| ticked" if p["id"] in ticked else "| not ticked", "|", p["date"], p["time"], p["title"], *m)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["board"]:  # a box was just ticked: tidy the board, post nothing
        board(ig_posts(), load_state()["posted"], now().astimezone(UK))
    else:
        check() if sys.argv[1:] == ["check"] else run()
