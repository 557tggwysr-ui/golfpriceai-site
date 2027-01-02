"""Content engine: a constant, varied flow of social posts built from live
prices, tied to what golfers are talking about, and learning what works.

.github/workflows/agent-content.yml runs it in three modes:

  plan   (Sundays 17:00 UK) scans trends, builds next week's seven posts
         and renders each as a hooked vertical video (Reels, TikTok,
         Shorts) plus a feed card. Then it writes the Sunday pack page
         (/social/pack/, not indexed) and opens a GitHub issue
         "Content pack: w/c <date>" with a tick box per post.
  moment (daily) adds a same-day post when a popular model hits its lowest
         tracked price.
  post   (daily 12:30 UK) posts today's ticked items to Instagram (needs
         IG_USER_ID + IG_ACCESS_TOKEN) and records the post id, so the
         learning step can read how it did.

How it stays fresh:
  * Trends: BBC golf headlines, Google's UK daily trends and a golf calendar
    (majors, Black Friday, Christmas, the new season...). A tie-in is only
    used if the headline passes a safety filter: nothing political, tragic,
    criminal or about anyone's health, and no real people are named or shown.
  * Seven video styles (reveal, guess, countdown, stat, POV meme,
    expectation v reality meme, receipt) and four colour schemes. No style
    repeats within a week and no hook repeats within 30 days.
  * Every video opens on a hook in its first second.
  * Learning: each Sunday it reads Instagram insights for last week's posts
    (reach, likes, comments, saves, shares) and leans next week's mix
    towards the styles that earned the most.

Nothing posts without the owner's tick. House rules in every caption: never
name retailers ("multiple UK retailers"), no countdowns or fake urgency,
positive framing, prices checked against our own history.
"""
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from datetime import date, timedelta
from html import unescape
from io import BytesIO

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import (ROOT, OUT, SITE, load, models, http, now)
import agent_video as V
import agent_social as S   # the 14 formats, the mix, the bank, the photo library (John's brief, 21 Nov 2026)
import moving_first as MF  # carousels: a moving slide 1 made from the slide's own pieces (John, 27 Dec 2026)
import social_shows as SH   # the January 2027 test: The Fourball out loud, Worth It?, You Know The Feeling, His & Hers (John, 24 Dec 2026)
import copy
import tick_week  # one box for a whole week on the approval board

PLAN = OUT / "content-plan.json"
LEARN = OUT / "content-learning.json"
TRENDS = OUT / "trends.json"
SOCIAL = OUT / "social-trends.json"   # live hashtags, sounds and formats (scripts/agent_trends.mjs)
STYLE_FORMATS = {"pov": ["pov", "day in the life"], "countdown": ["tier list", "top 3 / countdown"], "guess": ["guess the price", "challenge"],
                 "expectation": ["expectation v reality", "reaction"], "receipt": ["budget", "tried it"], "stat": ["budget"], "reveal": ["tried it"],
                 "spec": ["product launch", "cinematic"], "thennow": ["before and after", "then vs now"], "truth": ["relatable", "skit", "pov"],
                 "sitedemo": ["tutorial", "how to", "tried it"], "story": ["trend", "meme"]}
TOPIC_WORDS = re.compile(r"black ?friday|cyber ?monday|christmas|gift|secret ?santa|boxing ?day|new ?year|fathers? ?day|summer|winter|spring|sale|deals?|sport", re.I)
CARDS = ROOT / "social" / "cards"
THUMBS = ROOT / "social" / "thumbs"
# Thumbnail headlines must read in a second: 2 to 4 words. Long hooks fall back to these.
STYLE_THUMB = {"thennow": "Then v now", "truth": "We've all been there", "spec": "New lowest price", "story": "Golf, but make it news",
               "collage": "Your move", "sitedemo": "Check before you buy", "reveal": "Today's price", "guess": "Guess the price",
               "countdown": "Top drops this week", "stat": "The numbers", "pov": "POV: you checked first", "expectation": "Expectation v reality",
               "receipt": "The receipt"}


def short_tag(name, limit=24):
    """A product name that fits the cover's label: whole words only, never cut mid-word ("...GPS WATC")."""
    words, out = (name or "").split(), ""
    for w in words:
        if len((out + " " + w).strip()) > limit:
            break
        out = (out + " " + w).strip()
    if out != (name or "").strip():
        out = re.sub(r"\s+(?:golf|the|and|with|for|of|&)$", "", out, flags=re.I)  # "Pinnacle Distance", not "Pinnacle Distance Golf"
    return out or (name or "")[:limit]


def thumb_text(sc, style):
    t = str(sc.get("thumb") or sc.get("hook") or "")
    if 0 < len(t.split()) <= 5:
        return t
    first = re.split(r"[.:!?]", t)[0].strip()
    if 0 < len(first.split()) <= 4:
        return first
    if style == "truth":  # the cover's words must be in the video (the Editor, 26 Dec 2026): "How many balls?"
        m = re.match(r"(how (?:many|much|far|long|often) \w+|what|why|when|who)\b", first, re.I)
        if m and len(m.group(0).split()) > 1:
            return m.group(0) + "?"
        words = first.split()[:4]
        while len(words) > 2 and words[-1].lower() in ("i", "the", "a", "my", "to", "of", "for", "and", "in", "on", "at", "with", "your"):
            words.pop()
        if len(words) >= 2:
            return " ".join(words) + "..."
    return STYLE_THUMB.get(style, "Full Swing. Not full price.")
PACK = ROOT / "social" / "pack" / "index.html"
VIDEOS = ROOT / "social-videos"   # build output: uploaded to a GitHub release (pack-<monday>), never committed
REPO = os.environ.get("GITHUB_REPOSITORY", "557tggwysr-ui/golfpriceai-site")
TAGS = "#golf #golfuk #golfdeals #golfgear #golfer"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
KEEP_CARDS_DAYS = 21
BRANDS = ["TaylorMade", "Callaway", "Titleist", "Ping", "Cobra", "Mizuno", "Srixon", "Cleveland", "Wilson", "Odyssey", "PXG", "FootJoy", "Motocaddy"]

# ---------------- the voice: friendly golf-club banter ----------------
BANTER = {
    "price": ["Your swing's not getting cheaper. Your driver just did.", "Blame the clubs by all means. Just blame cheaper ones.",
              "The only thing dropping faster is your putt from 3 feet.", "Fore! (That's money off, not a warning.)",
              "Cheaper than a sleeve of balls lost in the lake. Almost.", "Tell the other half it was on offer. Because it was."],
    "guess": ["Closer than your last chip, at least.", "Get it right and the first round's on you.", "Guessed it? Handicap: zero. Allegedly.",
              "Wrong? Don't worry, so is your alignment."],
    "stat": ["Your handicap won't drop this fast.", "More drops than a frosty Sunday medal.", "Prices: dropping. Scores: we'll see."],
    "start": ["Cheaper than a year of lost balls.", "Less than a fancy golf day. And you keep the clubs.", "Golf: the hobby that starts cheap and ends in a buggy."],
    "meme": ["Still slicing it, mind.", "Spend the difference on lessons. Or don't.", "The clubs were never the problem. But still.",
             "Card wrecked by the 3rd. Bank balance? Fine."],
}

POV = [("POV", "You paid full price for a new {kind} last week", "It's {fall} cheaper today", "Still slicing it, mind."),
       ("POV", "You told the club you'd 'upgrade in spring'", "It just dropped {fall}", "Spring's come early, lads."),
       ("NOBODY:", "Golfers at 6am on a Saturday", "Checking if it dropped again", "It did. {now}."),
       ("POV", "Your mate swears he got a bargain", "You check: it's {fall} cheaper now", "Say nothing. Enjoy the round.")]
# For "Lowest tracked" posts the saving is against the highest price we've tracked, not a fresh fall,
# so the lines can't say "dropped" or "cheaper today" (the Editor held 2026-12-11-fri for that, 6 Dec 2026).
# The fifth item is the thumbnail: it carries the hook, never the generic "POV: you checked first" (Editor, 11 Dec).
# "{low}" says how long we've tracked it, so it matches the captions ("lowest in 118 days"), never "ever".
POV_LOW = [("POV", "You told the club you'd 'upgrade in spring'", "{low}", "Spring's come early, lads.", "Upgrade in spring?"),
           ("POV", "You've been 'just looking' for months", "{fall} under its highest price", "{low}. {now}.", "Just looking?"),
           ("NOBODY:", "Golfers at 6am on a Saturday", "Checking for the lowest price", "{low}. {now}.", "The 6am price check")]

TIE_INS = [  # (trigger words, hook, caption opener)
    (r"\b(masters|the open|open championship|ryder cup|pga championship|us open)\b", "Big golf weekend. Big savings?", "Big golf weekend on the telly ⛳ Meanwhile, in prices:"),
    (r"\bblack friday\b", "Black Friday, minus the nonsense", "Black Friday, minus the nonsense ⛳"),
    (r"\bcyber monday\b", "Cyber Monday: what's really cheaper?", "Cyber Monday check ⛳"),
    (r"\b(christmas|secret santa|stocking filler)\b", "Sorted: the golfer who has everything", "Christmas sorted for the golfer in your life ⛳"),
    (r"\b(new year|resolution)\b", "New year. New driver. Same slice?", "New year, new bag? ⛳"),
    (r"\b(snow|frost|frozen|storm|heavy rain|waterlogged)\b", "Course shut? Do some window shopping", "Course shut this weekend? ⛳ Here's what's cheaper while you wait:"),
    (r"\b(heatwave|sunshine|hottest)\b", "Sun's out. Clubs out.", "Sun's out, clubs out ⛳"),
    (r"\bfather'?s day\b", "Father's Day sorted", "Father's Day sorted ⛳"),
]
UNSAFE = re.compile(r"\b(dies|died|death|dead|killed|kill|tragic|tragedy|crash|war|attack|election|vote|minister|government|"
                    r"parliament|police|court|arrest|charged|victims?|injur\w*|cancer|funeral|abuse|racis\w*|scandal|"
                    r"shooting|stabb\w*|missing|trump|starmer|labour|tory|conservative|reform uk|israel|gaza|ukraine|russia)\b", re.I)
MAJORS_LIVE = {4: "masters", 5: "pga championship", 6: "us open", 7: "the open", 9: "ryder cup"}
CALENDAR = {11: ["black friday"], 12: ["christmas"], 1: ["new year"], 4: ["masters"], 6: ["father's day"], 7: ["the open"]}


def money(n):
    return V.money(n)


# ---------------- trends ----------------


def fit_title(text, tags="", limit=95):
    """A YouTube title within the limit, cut on a whole word (never mid-word), with the tags kept on
    the end when they fit (30 Nov 2026: titles were being chopped mid-word at a fixed length)."""
    text = (text or "").strip()
    tail = (" " + tags.strip()) if tags.strip() else ""
    if len(text) + len(tail) <= limit:
        return text + tail
    room = limit - len(tail) if len(tail) <= 20 else limit
    if room < 30:
        room, tail = limit, ""
    cut = text[:room - 1].rsplit(" ", 1)[0].rstrip(" ,;:-–—")
    return cut + "…" + tail

def rss_titles(url, limit=40):
    s, _, txt = http(url, timeout=20)
    if s != 200:
        return []
    return [unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t)).strip() for t in re.findall(r"<title>(.*?)</title>", txt, re.S)[1:limit]]


def scan_trends():
    heads = []
    for src, url in (("golf news", "https://feeds.bbci.co.uk/sport/golf/rss.xml"),
                     ("UK trends", "https://trends.google.com/trending/rss?geo=GB")):
        for t in rss_titles(url):
            heads.append({"source": src, "title": t})
    safe = [h for h in heads if not UNSAFE.search(h["title"])]
    ties, brands = [], []
    words = " ".join(h["title"] for h in safe).lower() + " " + " ".join(CALENDAR.get(now().month, []))
    for pat, hook, opener in TIE_INS:
        hit = re.search(pat, words, re.I)
        if hit and pat == TIE_INS[0][0] and not MAJORS_LIVE.get(now().month):
            continue  # a major in the news (venue, preview) isn't a golf weekend on the telly: only tie in during its month
        if hit:
            ties.append({"match": hit.group(0), "hook": hook, "opener": opener})
    for b in BRANDS:
        if any(re.search(rf"\b{re.escape(b)}\b", h["title"], re.I) for h in safe if h["source"] == "golf news"):
            brands.append(b)
    out = {"generated": now().strftime("%Y-%m-%dT%H:%MZ"), "tieIns": ties[:4], "brandsInNews": brands,
           "headlines": [h["title"] for h in safe if h["source"] == "golf news"][:12],
           "about": "Trend scan for the content engine. Only headlines that pass the safety filter are kept."}
    OUT.mkdir(parents=True, exist_ok=True)
    TRENDS.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


# ---------------- learning ----------------

def load_learning():
    try:
        return json.loads(LEARN.read_text(encoding="utf-8"))
    except Exception:
        return {"styles": {}, "hooksUsed": {}, "posts": {}}


def save_learning(L):
    cut = str(now().date() - timedelta(days=60))
    L["hooksUsed"] = {h: d for h, d in L["hooksUsed"].items() if d >= cut}
    OUT.mkdir(parents=True, exist_ok=True)
    LEARN.write_text(json.dumps(L, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def ig_api():
    """Instagram's address depends on the token: Unified login (Meta's newer set-up) gives an "EAA..."
    token that works through graph.facebook.com; the older Instagram login gives "IGAA..." for graph.instagram.com."""
    tok = os.environ.get("IG_ACCESS_TOKEN") or ""
    return "https://graph.facebook.com/v21.0" if tok.startswith("EAA") else "https://graph.instagram.com/v21.0"


def learn(plan, L):
    """Read Instagram insights for posted items and score each style."""
    # learnStatus says why reading the stats worked or didn't, so the weekly review can see it
    # (30 Nov 2026: no results had arrived and nothing said why)
    status = {"date": str(now().date()), "read": 0, "failed": 0, "waiting": 0, "errors": []}
    L["learnStatus"] = status
    tok = os.environ.get("IG_ACCESS_TOKEN")
    if not tok:
        status["why"] = "no IG_ACCESS_TOKEN secret"
        return
    scale = reach_scale(plan, L, tok)
    if not scale:
        return
    for p in plan["posts"]:
        mid = p.get("posted", {}).get("instagram_id")
        if not mid or p["id"] in L["posts"]:
            continue
        if date.fromisoformat(p["date"]) > now().date() - timedelta(days=3):
            status["waiting"] += 1
            continue  # give it a few days to find its audience
        s, _, txt = http(f"{ig_api()}/{mid}/insights?metric=reach,likes,comments,saved,shares&access_token={tok}")
        if s != 200:
            status["failed"] += 1
            if len(status["errors"]) < 3:
                try:
                    err = json.loads(txt).get("error", {})
                    msg = f"{s}: {err.get('message') or txt[:160]}"
                except Exception:
                    msg = f"{s}: {str(txt)[:160]}"
                status["errors"].append({"post": p["id"], "error": msg})
            continue
        try:
            vals = {m["name"]: (m.get("values") or [{}])[0].get("value", 0) for m in json.loads(txt).get("data", [])}
        except Exception as e:
            status["failed"] += 1
            status["errors"].append({"post": p["id"], "error": f"unreadable reply: {str(e)[:120]}"})
            continue
        status["read"] += 1
        reach = max(1, vals.get("reach", 0))
        score = (vals.get("likes", 0) + 2 * vals.get("comments", 0) + 3 * vals.get("saved", 0) + 3 * vals.get("shares", 0)) / reach
        L["posts"][p["id"]] = {"style": p.get("style"), "palette": p.get("palette"), "score": round(score, 4), "reach": round(vals.get("reach", 0) * scale, 1),
                                 "sends": round(vals.get("shares", 0) / reach, 4),  # an index and a share, never figures: this repo is public
                                 "mid": mid}  # kept here because content-plan.json drops old posts, and reach_scale re-reads them
        S.learn_format(L, p.get("format") or "pricedrop", score)
        L["posts"][p["id"]]["format"] = p.get("format")
        st = L["styles"].setdefault(p.get("style"), {"n": 0, "score": 0.0})
        st["score"] = round((st["score"] * st["n"] + score) / (st["n"] + 1), 4)
        st["n"] += 1
        L["posts"][p["id"]]["slot"] = p.get("slot", "12:30")
        if p.get("video") and not p.get("slides"):  # how much of every Reel people watched (only the tests' Reels until 24 Dec 2026)
            for k in ("hookArm", "desireArm"):
                if p.get(k):
                    L["posts"][p["id"]][k] = p[k]
            s2, _, t2 = http(f"{ig_api()}/{mid}/insights?metric=ig_reels_avg_watch_time&access_token={tok}")
            try:
                ms = [m_ for m_ in json.loads(t2).get("data", []) if m_["name"] == "ig_reels_avg_watch_time"][0]["values"][0]["value"]
                L["posts"][p["id"]]["watched"] = round(min(1.0, ms / 1000 / (p.get("len") or video_seconds(p) or 10)), 3)
            except Exception:
                status["errors"].append({"post": p["id"], "error": f"watch time unavailable ({s2})"})
    enough_reach(L, scale)
    slot_test(L)
    hook_test(L)
    desire_test(L)


REACH_ENOUGH = 500  # people a format must have reached in total before the engine ranks it (John, 24 Dec 2026)


def reach_scale(plan, L, tok):
    """Reach is stored as an index (the best post so far = 100), because this repo is public. The figure behind the 100
    is never written down: each run works it out by reading a few already-scored posts again. 0 = couldn't."""
    if not L.get("reachIndexed"):  # first run: turn the old figures into the index, once
        top = max([v.get("reach", 0) for v in L.get("posts", {}).values()] or [0]) or 1
        for v in L.get("posts", {}).values():
            v["reach"] = round(100 * v.get("reach", 0) / top, 1)
        L["reachIndexed"] = str(now().date())
        return 100 / top
    known = sorted((k for k, v in L.get("posts", {}).items() if v.get("reach", 0) > 0), key=lambda k: -L["posts"][k]["reach"])
    ratios, mids = [], {p["id"]: p.get("posted", {}).get("instagram_id") for p in plan["posts"]}
    # content-plan.json only keeps posts from the last week or so, so the scored posts' Instagram ids fell out of it
    # and from 25 Dec no anchor could be re-read (weekly review, 28 Dec 2026). Use the id kept with the score, and
    # for posts scored before that, find it once in the account's own media list by the post's date and time slot.
    for k in known:
        if not mids.get(k) and L["posts"][k].get("mid"):
            mids[k] = L["posts"][k]["mid"]
    if not any(mids.get(k) for k in known[:3]):
        for k, mid in backfill_mids(L, known[:10], tok).items():
            mids[k] = L["posts"][k]["mid"] = mid
    for k in [k for k in known if mids.get(k)][:3]:
        try:
            s, _, txt = http(f"{ig_api()}/{mids[k]}/insights?metric=reach&access_token={tok}")
            v = json.loads(txt)["data"][0]["values"][0]["value"]
            if s == 200 and v:
                ratios.append(L["posts"][k]["reach"] / v)
        except Exception:
            continue
    if ratios:
        return sorted(ratios)[len(ratios) // 2]
    L["learnStatus"]["why"] = "no earlier post could be read again to set the index, so new results wait for the next run"
    return 0


def backfill_mids(L, keys, tok):
    """Instagram ids for already-scored posts, matched in the account's media list by date and slot (UK time)."""
    uid = os.environ.get("IG_USER_ID")
    if not uid or not keys:
        return {}
    from datetime import datetime
    from zoneinfo import ZoneInfo
    s, _, txt = http(f"{ig_api()}/{uid}/media?fields=id,timestamp&limit=100&access_token={tok}")
    if s != 200:
        L["learnStatus"].setdefault("errors", []).append({"post": "media list", "error": f"{s}: {str(txt)[:160]}"})
        return {}
    media = []
    for m in (json.loads(txt or "{}") or {}).get("data", []):
        try:
            t = datetime.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo("Europe/London"))
            media.append((t, m["id"]))
        except Exception:
            continue
    out, used = {}, set()
    for k in keys:
        slot = L["posts"][k].get("slot") or "12:30"
        try:
            want = datetime.strptime(f"{k[:10]} {slot}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("Europe/London"))
        except Exception:
            continue
        near = sorted((abs((t - want).total_seconds()), mid) for t, mid in media if mid not in used and t.date() == want.date())
        if near and near[0][0] <= 3 * 3600:  # same day, within three hours of its slot (schedules often run late)
            out[k] = near[0][1]
            used.add(near[0][1])
    return out


def enough_reach(L, scale):
    """Marks which formats have been seen by enough people to be ranked at all (yes or no only)."""
    tot = {}
    for v in L.get("posts", {}).values():
        f = v.get("format") or "pricedrop"
        tot[f] = tot.get(f, 0) + v.get("reach", 0) / scale
    for f, st in L.get("formats", {}).items():
        st["enough"] = tot.get(f, 0) >= REACH_ENOUGH


def video_seconds(p):
    """A film's length, read from the file itself."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p["video"]], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0


def slot_test(L):
    """Lunchtime v evening: each post's reach and engagement against its own format's average, then the
    average of that per slot. Still measured every week, but it no longer picks one time for everything."""
    ps = [v for k, v in L.get("posts", {}).items() if v.get("slot") in SLOTS and k >= str(TEST_START)]
    fmt = {}
    for v in ps:
        f = fmt.setdefault(v.get("format") or "x", [0, 0.0, 0.0]); f[0] += 1; f[1] += v.get("reach", 0); f[2] += v.get("score", 0)
    res = {sl: {"n": 0, "reach": 0.0, "eng": 0.0} for sl in SLOTS}
    for v in ps:
        n, r, e = fmt[v.get("format") or "x"]
        r_avg, e_avg = (r / n) or 1, (e / n) or 1
        x = res[v["slot"]]; x["n"] += 1; x["reach"] += v.get("reach", 0) / r_avg; x["eng"] += v.get("score", 0) / e_avg
    for x in res.values():
        if x["n"]:
            x["reach"], x["eng"] = round(x["reach"] / x["n"], 3), round(x["eng"] / x["n"], 3)
    t = L.setdefault("slotTest", {"started": str(TEST_START)})
    t["slots"] = res
    if not t.get("winner"):  # decided by John, 24 Dec 2026: no single winner, so each kind of post has its own time
        t["winner"] = "by format"
        t["decided"] = "2026-12-24"
        t["why"] = "too close to call overall: questions and guessing games at lunchtime, episodes in the evening (SLOT_BY_FORMAT)"


def load_social():
    try:
        return json.loads(SOCIAL.read_text(encoding="utf-8"))
    except Exception:
        return {}


def format_boost(social, style):
    """Hot formats right now (from what golfers are watching) give matching styles a lift."""
    f = social.get("formats") or {}
    hits = sum(f.get(name, 0) for name in STYLE_FORMATS.get(style, []))
    return 1 + min(1.5, hits / 5)


def live_tags(social, text, n_golf=3, n_topic=1):
    """Live hashtags that fit this post: golf ones first, a general trend only if the post is about it."""
    tags = social.get("hashtags") or []
    golf = [t["tag"] for t in tags if t.get("golf")][:n_golf]
    topic = [t["tag"] for t in tags if not t.get("golf") and TOPIC_WORDS.search(t["tag"]) and
             re.sub(r"[^a-z]", "", t["tag"].lower()) in re.sub(r"[^a-z]", "", text.lower())][:n_topic]
    return [t for t in golf + topic if len(t) <= 30]


def weight(L, style):
    st = L["styles"]
    known = [v["score"] for v in st.values() if v["n"] >= 2]
    if style not in st or st[style]["n"] < 2 or not known:
        return 1.2  # untested styles get a fair go
    avg = sum(known) / len(known) or 1
    return max(0.4, min(2.5, st[style]["score"] / avg))


# ---------------- what each day is about ----------------

def model_image(m):
    ids = set(m.get("listingIds") or [])
    for p in (load("products.json") or {}).get("products", []):
        if p.get("id") in ids and p.get("image"):
            return p["image"]
    return None


SKIP_MODEL = re.compile(r"single-iron|individual|junior|kids|youth|shaft", re.I)


def good_models(group=("club", "set"), brand=None):
    out = []
    for m in models():
        if (m.get("verdict") or {}).get("label") != "good" or m.get("group") not in group or SKIP_MODEL.search(m["slug"]):
            continue
        if brand and m.get("brand", "").lower() != brand.lower():
            continue
        hist = [p for _, p in m.get("history") or []]
        if len(hist) < 5:
            continue
        hi, now_ = max(hist), float(m["minPrice"])
        if 20 <= hi - now_ <= 0.5 * hi:
            out.append((hi - now_, hi, m))
    return sorted(out, key=lambda x: -x[0])


def theme_drop(d, tr):
    bd = load("biggest-drop.json") or {}
    cats = sorted([c for c in (bd.get("cats") or {}).values() if isinstance(c, dict) and c.get("fall")], key=lambda c: -c["fall"])
    if not cats:
        return None
    c = cats[0]
    kind = "driver" if "driver" in c["name"].lower() else "set" if "set" in c["name"].lower() else "golf deal"
    sc = {"name": c["name"], "from": c["was"], "price": c["now"], "fall": c["fall"]}
    styles = {
        "reveal": {**sc, "hooks": [f"This {kind} just dropped {money(c['fall'])}", f"{money(c['fall'])} off. Just like that.", "Biggest golf price drop this week"],
                   "stamp": f"{money(c['fall'])} CHEAPER"},
        "expectation": {**sc, "hooks": ["Expectation v reality", "What you think it costs v today"], "banter": "meme"},
        "pov": {**sc},
        "spec": {**sc, "hooks": [f"{money(c['fall'])} cheaper this week", "Biggest drop of the week"]},
        "thennow": {**sc, "then_label": "Before this drop", "hooks": ["Same club. Different price.", "Then. Now."]},
    }
    if len(cats) >= 3:
        styles["countdown"] = {"hooks": ["3 golf prices that just fell", "This week's three biggest drops"],
                               "items": [{"name": x["name"], "now": x["now"], "fall": x["fall"], "image": x.get("image")} for x in cats[:3]]}
    return {"theme": "Biggest drop", "link": SITE + c["url"], "image": c.get("image"), "name": c["name"],
            "headline": f"{money(c['fall'])} cheaper", "sub": c["name"], "styles": styles,
            "ig": f"Biggest drop of the week ⛳ The {c['name']} is now {money(c['now'])}, that's {money(c['fall'])} cheaper, checked against our own price history across multiple UK retailers. Link in bio.",
            "x": f"Biggest golf price drop this week ⛳\n{c['name']}: now {money(c['now'])}, {money(c['fall'])} cheaper than it was.\n{SITE}{c['url']}",
            "tt": f"Biggest golf price drop this week: {c['name']} ⛳"}


def theme_pulse(d, tr, shift=0):
    tiles = [t for t in (load("home-pulse.json") or {}).get("tiles", []) if t.get("cheaper")]
    if not tiles:
        return None
    t = tiles[(d.isocalendar()[1] + shift) % len(tiles)]
    link = SITE + t["hub"]
    what = t["label"].lower()
    single = what[:-1] if what.endswith("s") else what
    return {"theme": "Category check", "link": link, "image": None, "art": t.get("photo", "").lstrip("/"), "name": t["label"],
            "headline": f"{t['cheaper']} of {t['compared']} cheaper", "sub": f"{t['label']} cheaper than a month ago",
            "styles": {"stat": {"n": t["cheaper"], "of": t["compared"], "what": what,
                                "hooks": [f"How many {what} are actually cheaper this month?", f"{t['label']}: cheaper or not?", f"We checked every {single} price. Here's the truth"],
                                "line": f"Genuinely cheaper than a month ago, from {money(t['from'])}, checked across multiple UK retailers."}},
            "ig": f"{t['label']} check ⛳ {t['cheaper']} of the {t['compared']} models we track are genuinely cheaper than a month ago, from {money(t['from'])}. Every price checked against our own history, never a 'was' price. Link in bio.",
            "x": f"{t['cheaper']} of {t['compared']} {what} are genuinely cheaper than a month ago ⛳\n{link}",
            "tt": f"How many {what} are actually cheaper this month? ⛳"}


def feature_first(g, shops, top=10):
    """John's decision (2 Jan 2027): of the ten biggest savings that are all at the lowest price we've tracked, the ones a
    better-paying shop sells cheapest go first and every other place after that, so it's never all one shop. Only which
    genuine best price gets a video changes: never the price, the order on a page or the verdict."""
    pays = [x for x in g[:top] if x[2].get("minRetailer") in shops]
    rest, out = [x for x in g[:top] if x not in pays], []
    while pays or rest:
        out += pays[:1] + rest[:1]
        pays, rest = pays[1:], rest[1:]
    return out + g[top:]


def theme_good(d, tr, brand=None, rank=0):
    g = good_models(brand=brand)
    if not brand:
        try:
            g = feature_first(g, set(json.loads((ROOT / "data/feature-first.json").read_text(encoding="utf-8"))["shops"]))
        except Exception as e:
            print("feature-first list not read:", repr(e)[:120])
    if len(g) <= rank:
        return None
    saving, hi, m = g[rank]
    link = f"{SITE}/prices/{m['slug']}/"
    # The card's pill says what's true: the lowest we've tracked, not "PRICE DROP" (Editor/John, 11 Dec).
    sc = {"name": m["name"], "from": hi, "price": float(m["minPrice"]), "fall": saving, "stamp": "LOWEST WE'VE TRACKED"}
    return {"theme": "Lowest tracked" + (f" ({brand} in the news)" if brand else ""), "link": link, "image": model_image(m), "name": m["name"],
            "headline": money(m["minPrice"]), "sub": m["name"],
            "styles": {"reveal": {**sc, "hooks": ["Lowest price we've ever tracked", "Just hit a new low", "Waiting for the right time? This is it."],
                                  "stamp": "LOWEST WE'VE TRACKED"},
                       "expectation": {**sc, "hooks": ["Expectation v reality", "Thought it was dear? Not today"]},
                       "pov": {**sc, "low": True, "days": m.get("historyDays")},
                       "spec": {**sc, "days": m.get("historyDays"), "hooks": ["Lowest we've tracked", "New lowest price"]},
                       "thennow": {**sc, "hooks": ["Same club. Different price.", "Patience pays"]},
                       "sitedemo": {**sc, "url": link, "sub": "Every UK price in one place",
                                    "hooks": ["Before you buy, check this", "How to never overpay for golf kit"]}
                       if (m.get("listingCount") or 0) >= 3 else None},
            "ig": f"Good time to buy ⛳ The {m['name']} is at the lowest price we've tracked in {m.get('historyDays', 'our')} days: {money(m['minPrice'])}, {money(saving)} under the highest price we've tracked. Link in bio.",
            "x": f"The {m['name']} is at the lowest price we've tracked: {money(m['minPrice'])} ⛳\n{link}",
            "tt": f"{m['name']}: lowest price in {m.get('historyDays', 'our')} days ⛳"}


def theme_start(d, tr):
    sg = load("start-golf.json") or {}
    if not sg.get("total"):
        return None
    items = (sg.get("easy") or {}).get("items", [])
    link = sg.get("page") or f"{SITE}/prices/start-golf/"
    lines = "\n".join(f"• {i['item']}: {money(i['price'])}" for i in items[:5])
    return {"theme": "Start golf", "link": link, "image": None, "art": "assets/action-male-putt.jpg", "name": "Start golf",
            "headline": f"{money(sg['total'])} this week", "sub": "Everything to start golf, at today's lowest prices",
            "styles": {"receipt": {"items": items, "total": sg["total"], "hooks": ["How much to start golf? Receipts.", "Starting golf? Here's the bill", "Golf on a budget: the actual receipt"]}},
            "ig": f"How much does it really cost to start golf? {money(sg['total'])} this week ⛳\n\n{lines}\n\nAll at today's lowest prices across multiple UK retailers. Link in bio.",
            "x": f"How much does it really cost to start golf? {money(sg['total'])} this week ⛳\n{link}",
            "tt": f"Starting golf for {money(sg['total'])}? Here's the receipt ⛳"}


def theme_guess(d, tr):
    st = load("par-price-state.json") or {}
    days = sorted((st.get("days") or {}).items())
    mods = {m["slug"]: m for m in models()}
    pool = [mods[s] for _, sl in days[-7:] for s in sl if s in mods and not SKIP_MODEL.search(s)]
    if not pool:
        return None
    m = random.Random(str(d)).choice(pool)
    price = float(m["minPrice"])
    # the guess sits above the real price, so the reveal is the good news: cheaper than you'd think (John, 23 Nov 2026)
    line = max(5, round(price * random.Random(m["slug"]).choice([1.15, 1.2, 1.3]) / 5) * 5)
    link = f"{SITE}/play/par-price/"
    return {"theme": "Par Price", "link": link, "image": model_image(m), "name": m["name"],
            "headline": "Higher or lower?", "sub": m["name"],
            "styles": {"guess": {"name": m["name"], "price": price, "line": line,
                                 "hooks": ["Guess the price. You've got 3 seconds.", "Higher or lower? No googling.", "Bet you can't guess this one"]}},
            "ig": f"Guess the price ⛳ {m['name']}: over or under {money(line)}? Answer in the comments, then play today's Par Price (link in bio).",
            "x": f"Guess the price ⛳ {m['name']}: over or under {money(line)}?\nPlay today's Par Price: {link}",
            "tt": "Golf price guessing game: how close can you get? ⛳"}


def theme_wild_nine(d, tr):
    return None  # switches on once /play/wild-nine/ is live: game clips are the next style to add


def theme_week(d, tr):
    bd = load("biggest-drop.json") or {}
    if not bd.get("week"):
        return None
    cats = sorted([c for c in (bd.get("cats") or {}).values() if isinstance(c, dict) and c.get("fall")], key=lambda c: -c["fall"])[:3]
    link = f"{SITE}/trending.html"
    lines = "\n".join(f"• {c['name']}: now {money(c['now'])} ({money(c['fall'])} less)" for c in cats)
    styles = {}
    if len(cats) >= 3:
        styles["countdown"] = {"hooks": ["This week's three biggest drops", "Top 3 golf price drops this week"],
                               "items": [{"name": x["name"], "now": x["now"], "fall": x["fall"], "image": x.get("image")} for x in cats]}
    if not styles:
        return None
    return {"theme": "Week in prices", "link": link, "image": None, "name": "This week",
            "headline": f"{bd['week']} price drops", "sub": "Golf models genuinely cheaper this week", "styles": styles,
            "ig": f"This week in golf prices ⛳ {bd['week']} models got genuinely cheaper. The biggest:\n\n{lines}\n\nLink in bio.",
            "x": f"{bd['week']} golf models got genuinely cheaper this week ⛳\n{link}",
            "tt": f"{bd['week']} golf price drops this week: the biggest three ⛳"}


TRUTHS = [  # relatable golfer truths for the "truth" style; the joke plays out as balls pour in
    ("Me preparing for my first round back after winter", "Every single one is going in the water."),
    ("Packing for a society day with one par 3 over water", "You'll still borrow one off Dave."),
    ("How many balls I think I need for 18 holes", "Optimistic, but fair."),
    ("Me after one lesson and a YouTube video", "Confidence high. Ball supply higher."),
    ("Buying balls before the course with the big lake", "The lake says thank you."),
]


def theme_truth(d, tr):
    balls = [m for m in models() if "ball" in (m.get("type") or m.get("name", "")).lower() and (m.get("gate") or {}).get("passes")
             and not re.search(r"practice|airflow|foam|range|plastic|training|marker|retriever|tee|sleeve|single|society|deluxe pack|"
                               r"accessor|gift set|kit\b|\d+\s*pack|\d+\s*dozen|double dozen|turnbox|box set|\b(1[3-9]|[2-9]\d)\b", m["name"], re.I)
             # 10 Dec 2026: a "society pack" (tees and markers) went out as "£12.99 a dozen"; the video says "a dozen",
             # so only plain dozen boxes of real balls
             and float(m.get("minPrice") or 0) >= 12]
    if not balls:
        return None
    m = sorted(balls, key=lambda x: float(x["minPrice"]))[(d.isocalendar()[1]) % min(5, len(balls))]
    setup, deadpan = TRUTHS[d.isocalendar()[1] % len(TRUTHS)]
    link = f"{SITE}/prices/{m['slug']}/"
    return {"theme": "Golfer truths", "link": link, "image": model_image(m), "name": m["name"],
            "headline": money(m["minPrice"]), "sub": m["name"],
            "styles": {"truth": {"name": m["name"], "price": float(m["minPrice"]), "per_dozen": True, "setup": setup, "deadpan": deadpan,
                                 "hooks": [setup]}},
            "ig": f"{setup} ⛳ {deadpan} When you need to restock, the {m['name']} is {money(m['minPrice'])} a dozen right now, compared across multiple UK retailers. Link in bio.",
            "x": f"{setup} ⛳\n{deadpan}\n{m['name']}: {money(m['minPrice'])} a dozen today.\n{link}",
            "tt": f"{setup} ⛳"}


SCHEDULE = [theme_drop, theme_wild_nine, theme_pulse, theme_good, theme_start, theme_guess, theme_week]
FALLBACKS = [theme_truth, lambda d, tr: theme_good(d, tr, rank=1), lambda d, tr: theme_pulse(d, tr, 3), lambda d, tr: theme_good(d, tr, rank=2),
             theme_drop, lambda d, tr: theme_pulse(d, tr, 5)]


# ---------------- picking a style, a hook and a look ----------------

def choose(theme, used_styles, last_palette, L, rnd, social=None):
    options = [(s, sc) for s, sc in theme["styles"].items() if sc]
    fresh = [(s, sc) for s, sc in options if s not in used_styles] or options
    weights = [weight(L, s) * format_boost(social or {}, s) for s, _ in fresh]
    style, sc = rnd.choices(fresh, weights=weights)[0]
    palette = rnd.choice([p for p in V.PALETTES if p != last_palette])
    return style, dict(sc), palette


def pick_hook(options, L, rnd):
    cut = str(now().date() - timedelta(days=30))
    fresh = [h for h in options if L["hooksUsed"].get(h, "0") < cut] or options
    return rnd.choice(fresh)


def kind_of(name):
    n = name.lower()
    for k, word in (("package set", "golf set"), ("set", "golf set"), ("driver", "driver"), ("iron", "set of irons"), ("putter", "putter"),
                    ("wedge", "wedge"), ("hybrid", "hybrid"), ("fairway", "fairway wood"), ("trolley", "trolley"), ("bag", "golf bag"),
                    ("ball", "box of balls"), ("shoe", "pair of golf shoes"), ("watch", "golf watch"), ("rangefinder", "rangefinder")):
        if k in n:
            return word
    return "bit of golf kit"


def build_script(theme, style, sc, L, rnd, tie):
    sc.pop("pov", None)
    if style in ("humour", "headline", "carousel", "sequence"):  # written from the bank: the hook is the set-up
        sc["hook"] = sc.get("hook") or theme["headline"]
        L["hooksUsed"][sc["hook"]] = str(now().date())
        return sc
    if style == "pov":
        label, setup, twist, punch, *thumb = rnd.choice(POV_LOW if sc.get("low") else POV)
        f = dict(fall=money(sc.get("fall", 0)), name=sc["name"], now=money(sc["price"]), kind=kind_of(sc["name"]),
                 low=f"Lowest price in {sc['days']} days" if sc.get("days") else "Lowest price we've tracked")
        sc = {**sc, "label": label, "setup": setup.format(**f), "twist": twist.format(**f), "punch": punch.format(**f)}
        if thumb:
            sc["thumb"] = thumb[0]
        sc["hook"] = sc["setup"]
        sc.pop("hooks", None)
    else:
        hooks = list(sc.pop("hooks", None) or [theme["headline"]])
        if tie:
            hooks = [tie["hook"]]  # a trend tie-in leads with the trend
        if sc.get("desireArm") == "D":
            hooks = desire_hooks(sc, rnd) or hooks
        if sc.get("hookArm") == "B":
            hooks = result_hook(sc, hooks)
        sc["hook"] = pick_hook(hooks, L, rnd)
    fam = {"guess": "guess", "stat": "stat", "receipt": "start", "pov": "meme", "expectation": "meme"}.get(style, "price")
    if sc.get("banter") in (None, "meme"):
        sc["banter"] = rnd.choice(BANTER[fam])
    L["hooksUsed"][sc["hook"]] = str(now().date())
    return sc


DM_FILE = OUT / "dm-replies.json"


def dm_settings():
    try:
        return json.loads(DM_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"enabled": False, "keyword": "PRICE"}


def captions(t, tie=None, social=None):
    ig = (tie["opener"] + " " if tie else "") + t["ig"]
    dm = dm_settings()
    if dm.get("enabled") and t.get("link"):  # comment-to-DM (John, 6 Dec 2026): Instagram captions can't hold a working link
        ig = ig.replace("Link in bio.", "").rstrip() + f"\n\nComment {dm.get('keyword', 'PRICE')} and we'll DM you the link 📩"
    ser = S.series_for(t.get("format") or S.fmt_of(t)) if t.get("series") or t.get("format") in ("myth", "budget") else None
    ser = ser or (S.series_for("pricedrop") if t.get("series") == "Price Check Friday" else None)
    line = (ser["name"] + ": " if ser else "") + t["tt"].rstrip(" ⛳")
    if len(line) > 77 and t.get("headline"):  # 1 Jan 2027: a long caption came out as a title cut off at "Who’s the…"
        short = t["headline"] if len(t["headline"]) >= 25 or not t.get("sub") else f"{t['headline']}: {t['sub']}"
        line = short if len(short) <= 77 else line
    yt_title = fit_title(line, "#golf #shorts")
    extra = live_tags(social or {}, t["ig"] + " " + t["tt"] + " " + (tie["match"] if tie else ""))
    if ser:
        extra = [ser["tag"]] + extra
    if t.get("keywords"):  # TikTok and YouTube are search engines now: plain searchable words in the caption
        t = dict(t, tt=t["tt"] + " | " + t["keywords"])
    ig_tags = " ".join(dict.fromkeys(TAGS.split() + extra))
    tt_tags = " ".join(dict.fromkeys("#golf #golftok #golfuk".split() + extra))[:150]
    return {"instagram": f"{ig}\n\n{ig_tags}", "tiktok": f"{t['tt']} {tt_tags}",
            "youtube": {"title": yt_title, "description": f"{ig.replace('Link in bio.', '')}\n{t['link']}\n#golf #golfuk #shorts"},
            "x": t["x"], "pinterest": {"title": f"{t['headline']}: {t['sub']}"[:99], "description": ig.replace("Link in bio.", "")[:480], "link": t["link"]},
            "bluesky": t["x"], **({"whatsapp": t["whatsapp"]} if t.get("whatsapp") else {})}


def on_white(im):
    """A see-through product photo on white: a plain convert("RGB") turned its empty parts black (25 Dec 2026)."""
    from PIL import Image
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), im)
    return im.convert("RGB")


PHOTO_MISSED = []  # photos that couldn't be had while the current post was being made


def rescue_image(src):
    """A shop sometimes refuses to hand over its photo (1 Jan 2027: the Traitors film came out as words on a plain background).
    The same product's photo from another shop, or the one on its own share card."""
    from PIL import Image
    import urllib.request
    from urllib.parse import urlparse
    products = (load("products.json") or {}).get("products", [])
    ids = {p.get("id") for p in products if p.get("image") == src}
    m = next((m for m in models() if ids & set(m.get("listingIds") or [])), None) if ids else None
    if not m:
        return None
    mine, tried = set(m["listingIds"]), {urlparse(src).netloc}
    for p in products:
        u = str(p.get("image") or "")
        host = urlparse(u).netloc
        if p.get("id") in mine and host and host not in tried:
            tried.add(host)
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                    return on_white(Image.open(BytesIO(r.read())))
            except Exception:
                continue
    card = ROOT / "assets" / "cards" / f"{m['slug']}.jpg"
    if card.exists():
        im = Image.open(card).convert("RGB")
        if im.size == (1200, 630):  # the photo is the white left-hand part of the card
            return im.crop((2, 0, 554, 630))
    return None


def fetch_image(src):
    from PIL import Image
    if not src:
        return None
    try:
        if src.startswith(SITE):
            src = src[len(SITE):]
        if not src.startswith("http"):
            p = ROOT / src.lstrip("/")
            return on_white(Image.open(p)) if p.exists() else None
        import urllib.request
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return on_white(Image.open(BytesIO(r.read())))
    except Exception as e:
        print("image skipped:", str(src)[:80], e)
        try:
            im = rescue_image(src)
        except Exception as e2:
            print("no other photo either:", repr(e2)[:120])
            im = None
        if im is None:
            PHOTO_MISSED.append(str(src))
        else:
            print("used the same product's photo from elsewhere")
        return im


def record_site(url, pid, steps=None):
    """A phone-sized screen recording of the real page (scripts/agent_screen.mjs); with steps, a scripted demo."""
    import subprocess
    out = VIDEOS / f"screen-{pid}"
    args = ["node", str(ROOT / "scripts" / "agent_screen.mjs"), url, str(out)]
    if steps:
        sf = VIDEOS / f"steps-{pid}.json"
        sf.parent.mkdir(parents=True, exist_ok=True)
        sf.write_text(json.dumps(steps), encoding="utf-8")
        args.append(str(sf))
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=420)
        if not r.stdout.strip():
            raise RuntimeError("recorder said: " + (r.stderr or "nothing").strip()[-600:])
        info = json.loads(r.stdout.strip().splitlines()[-1])
        if info.get("frames", 0) <= 60:
            return None
        return {"frames": str(out), "taps": info.get("taps", []), "marks": info.get("marks", []), "n": info["frames"]}
    except Exception as e:
        print("screen recording skipped:", e)
        return None


def tag_arm(post, sc):
    """Note the hook-test arm and the video's length on the post, so learn() can score watch time."""
    if post and (sc.get("hookArm") or sc.get("desireArm")):
        for k in ("hookArm", "desireArm"):
            if sc.get(k):
                post[k] = sc[k]
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(VIDEOS / f"{post['id']}.mp4")], capture_output=True, text=True, timeout=30)
            post["len"] = round(float(r.stdout.strip()), 1)
        except Exception:
            pass
    return post


def build_post(day, theme, style, sc, palette, pid, tie, social=None, sound=None):
    """Make a post, and keep what it was made from (post["src"]) so the Editor's correction step can
    rebuild it with fixes (design > review > correct > review > release, John 6 Dec 2026)."""
    src = None
    try:
        src = json.loads(json.dumps({"theme": theme, "style": style, "sc": sc, "palette": palette, "tie": tie, "sound": sound}, default=str))
    except Exception:
        pass
    before = len(PHOTO_MISSED)
    post = _build_post(day, theme, style, sc, palette, pid, tie, social, sound)
    if post and src:
        post["src"] = src
    if post and len(PHOTO_MISSED) > before:  # 1 Jan 2027: it's held until the photo is there
        post["noPhoto"] = PHOTO_MISSED[before]
    return post


def _set_path(obj, path, value, find=None):
    """Change one field ("hook", "youtube.title") inside a dict: replace `find` in it, or set it outright."""
    keys = path.split(".")
    for k in keys[:-1]:
        obj = obj.setdefault(k, {})
    cur = obj.get(keys[-1])
    if find:
        if not isinstance(cur, str) or find not in cur:
            return False
        obj[keys[-1]] = cur.replace(find, value)
    elif isinstance(cur, (int, float)) and not isinstance(cur, bool):
        obj[keys[-1]] = type(cur)(float(str(value).replace("£", "").replace(",", "")))
    else:
        obj[keys[-1]] = value
    return True


def rebuild_post(pid, edits, rebuild=True):
    """The Editor's correction step: apply its edits to the post's script, theme and captions, re-render the
    video and covers if asked, and keep the post's slot, timings and anything already posted.
    edits: [{"where": "sc.hook" | "theme.headline" | "captions.instagram" | "captions.youtube.title", "find": "...", "replace": "..."}]
    Returns the list of edits it could apply ("" when the post can't be rebuilt)."""
    plan = load_plan()
    old = next((p for p in plan["posts"] if p["id"] == pid), None)
    if not old:
        return None
    applied = []
    src = json.loads(json.dumps(old.get("src") or {}))
    for e in edits:
        where, rest = (str(e.get("where", "")).split(".", 1) + [""])[:2]
        if where in ("sc", "theme") and src.get(where) is not None and rest:
            if _set_path(src[where], rest, str(e.get("replace", "")), e.get("find") or None):
                applied.append(e)
    new = old
    if (rebuild or any(str(e.get("where", "")).split(".")[0] in ("sc", "theme") for e in applied)) and src.get("theme") and src.get("style"):
        sc = dict(src["sc"] or {})
        # images don't survive the saved copy (they're stored as text): drop them and fetch them again, or a door
        # video stops when its product should appear (Doors 11 and 12, 12 Dec 2026)
        sc = {k: v for k, v in sc.items() if not (k.startswith("_") and isinstance(v, (str, dict)))}
        if src["style"] == "advent":
            _advent_images(sc)
        new = build_post(date.fromisoformat(old["date"]), src["theme"], src["style"], sc, src.get("palette") or "brand", pid,
                         src.get("tie"), load_social(), src.get("sound"))
        if not new:
            return None
        for k in ("slot", "times", "posted", "planned", "hookArm", "len"):
            if k in old:
                new[k] = old[k]
    for e in edits:
        where, rest = (str(e.get("where", "")).split(".", 1) + [""])[:2]
        if where == "captions" and rest and _set_path(new.setdefault("captions", {}), rest, str(e.get("replace", "")), e.get("find") or None):
            applied.append(e)
    if applied or new is not old:
        new = edited(new)  # the rule checks run again on the corrected post
    plan["posts"] = [new if p["id"] == pid else p for p in plan["posts"]]
    save_plan(plan)
    write_pack(plan)
    return applied


def _build_post(day, theme, style, sc, palette, pid, tie, social=None, sound=None):
    fid = S.fmt_of(theme)
    fmeta = next((f for f in S.formats().get("formats", []) if f["id"] == fid), {})
    extra = {"format": fid, "formatName": fmeta.get("name", fid), "objective": fmeta.get("objective", "reach"),
             "series": sc.get("series") or theme.get("series"), "ep": theme.get("ep")}
    if style == "carousel":  # a swipeable carousel: slides only, no video
        import agent_brush as BR
        slides = [dict(sl, img=fetch_image(sl["product"]["image"])) if sl.get("product") else sl for sl in sc["slides"]]
        with MF.record() as pieces:
            paths, quality = BR.carousel(CARDS, pid, slides, bg=sc.get("bg"), series=sc.get("series"), warmth=sc.get("warmth"))
        film = MF.layer_film(pid, pieces)
        # the cover is the thumbnail too (John, 29 Nov 2026: the faces-clear photo cover is the best cover and thumbnail)
        monday = day - timedelta(days=day.weekday())
        return edited({"id": pid, "date": str(day), "theme": theme["theme"], "style": "carousel", "palette": "brand", "hook": sc["hook"],
                       "trend": None, "card": f"/social/cards/{pid}-s1.jpg", "thumb": f"/social/cards/{pid}-s1.jpg",
                       "slides": [f"/social/cards/{p.name}" for p in paths], "slideVideo": film, "video": None, "link": theme["link"], "hasPrices": bool(theme.get("hasPrices")),
                       "headline": theme["headline"], "sub": theme["sub"], "captions": captions(theme, None, social), "sound": None,
                       "trendingFormats": [], "posted": {}, "quality": quality, **extra})
    if style == "prebuilt":  # a finished film made by Claude (e.g. a launch video): used as made, with its own cover
        import shutil
        for d_ in (VIDEOS, THUMBS, CARDS):
            d_.mkdir(parents=True, exist_ok=True)
        if sc.get("cast"):  # the Fourball meet the news: made here from its words (scripts/cast_film.py)
            import cast_film, tempfile
            from pathlib import Path
            tmp = Path(tempfile.mkdtemp())
            cast_film.make(sc["cast"], tmp / "f.mp4", tmp / "c.jpg", day, fetch_image(theme.get("image")))
            sc = {**sc, "file": tmp / "f.mp4", "cover": tmp / "c.jpg", "card_top": 120}
            extra["whole"] = True
        shutil.copy(ROOT / sc["file"], VIDEOS / f"{pid}.mp4")
        shutil.copy(ROOT / sc["cover"], THUMBS / f"{pid}.jpg")
        from PIL import Image as _I
        if sc.get("card_top") == "fit":  # a poster whose top and bottom both matter: the whole poster on a blurred backdrop
            poster_card(ROOT / sc["cover"], CARDS / f"{pid}.jpg")
        else:
            _I.open(ROOT / sc["cover"]).convert("RGB").resize((1080, 1920)).crop((0, int(sc.get("card_top", 285)), 1080, int(sc.get("card_top", 285)) + 1350)).save(CARDS / f"{pid}.jpg", quality=88)  # card_top: where the 4:5 feed card starts (0 keeps a poster's title)
        monday = day - timedelta(days=day.weekday())
        return edited({"id": pid, "date": str(day), "theme": theme["theme"], "style": "prebuilt", "palette": "brand", "hook": sc.get("hook", theme["headline"]),
                       "trend": None, "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg",
                       "video": f"https://github.com/{REPO}/releases/download/pack-{monday}/{pid}.mp4",
                       "link": theme["link"], "headline": theme["headline"], "sub": theme["sub"], "captions": captions(theme, None, social),
                       "sound": None, "trendingFormats": [], "posted": {}, "quality": [], **extra})
    img = fetch_image(theme.get("image"))
    photo = fetch_image(theme.get("art") or "assets/action-lake-followthrough.jpg") if style in ("stat", "receipt") else None
    imgs = [fetch_image(x.get("image")) for x in sc.get("items", [])] if style == "countdown" else None
    if style == "featuredemo":
        rec = record_site(sc["url"], pid, sc.get("steps"))
        if not rec:
            print(f"{pid}: feature recording failed, skipping the spotlight")
            return None
        sc.update(rec)
        sc["dur"] = round(rec["n"] / 15 + 0.6 + 2.8 + (float(sc.get("intro_s", 0)) if sc.get("intro") else 0), 1)
    if style == "sitedemo":
        rec = record_site(sc.get("url") or theme["link"], pid)
        if rec:
            sc.update(rec)
        elif sc.get("price"):  # no recording: fall back to the cinematic product film
            style = "spec"
        else:  # no product either: that film came out as our own name and "£0" (New Year's Eve, 25 Dec 2026)
            print(f"{pid}: site recording failed and there's no product to show, skipping")
            return None
    cold = sc.get("hookArm") == "B" and style in HOOK_STYLES
    still = V.render(style, sc, palette, VIDEOS / f"{pid}.mp4", img=img, photo=photo, imgs=imgs, cold=cold)
    # headline style: text sits ~600-1260, sub banner to ~1600, so a straight crop from 300 keeps both.
    # Memes (humour) span ~180-1580, taller than a 4:5 card, so they keep the fitted card (nothing cut off).
    V.feed_card(still, CARDS / f"{pid}.jpg", crop_top=300 if style == "headline" else None)
    styled = cover_style_post(style, theme, sc, img, pid, day)  # John's thumbnail look on rotation (from 14 Dec)
    if not styled:
        new_card(style, theme, sc, img, CARDS / f"{pid}.jpg")  # the clean card look, where it applies
    want = None
    if style == "sequence":
        import agent_brush as _BR
        want = _BR.seq_duration(sc)
    elif style == "featuredemo":
        want = float(sc["dur"])
    if cold:
        want = (want or V.STYLES[style][1]) + V.COLD
    quality = V.qc(style, palette, VIDEOS / f"{pid}.mp4", still, img=img, imgs=imgs, card=CARDS / f"{pid}.jpg", expected=want, drawn_whole=styled)
    # the thumbnail (cover) for the Reel / Short: its own design, not a frame from the video
    import agent_cine as CINE
    if style in ("humour", "headline", "sequence"):  # Styles A and B: the cover is their strongest frame
        import agent_brush as BR
        quality += BR.thumbnail(THUMBS / f"{pid}.jpg", style, sc)
        if style == "sequence":
            # The Fourball's feed card is its cover's middle 4:5 (faces, the hook, the episode tag), the part the grid shows.
            # Its own card came out as an almost empty blurred frame (the Editor, EP3, 9 Dec 2026).
            try:
                # drawn at 4:5 itself, photos fitted to its height, so crowns and caps aren't cut (the Editor, EP5, 17 Dec)
                BR.cast_cover({**sc, "end": None}, h=1350).convert("RGB").save(CARDS / f"{pid}.jpg", quality=90)
            except Exception as e:
                print("Fourball card from cover skipped:", e)
        monday = day - timedelta(days=day.weekday())
        return edited({"id": pid, "date": str(day), "theme": theme["theme"], "style": style, "palette": "brand", "hook": sc["hook"],
                "trend": tie["match"] if tie else None, "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg",
                "video": f"https://github.com/{REPO}/releases/download/pack-{monday}/{pid}.mp4",
                "link": theme["link"], "headline": theme["headline"], "sub": theme["sub"], "captions": captions(theme, tie, social),
                "sound": sound, "trendingFormats": [], "posted": {}, "quality": quality, **extra})
    if style == "advent":  # the calendar's own cover: calendar behind, door open, product big, all inside 4:5 (the Editor, 5 Dec)
        import agent_advent as AD
        quality += AD.thumbnail(THUMBS / f"{pid}.jpg", sc)
        advent_card_from_cover(pid)
        monday = day - timedelta(days=day.weekday())
        return edited({"id": pid, "date": str(day), "theme": theme["theme"], "style": style, "palette": palette, "hook": sc["hook"],
                "trend": tie["match"] if tie else None, "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg",
                "video": f"https://github.com/{REPO}/releases/download/pack-{monday}/{pid}.mp4",
                "link": theme["link"], "headline": theme["headline"], "sub": theme["sub"], "captions": captions(theme, tie, social),
                "sound": sound, "trendingFormats": [], "posted": {}, "quality": quality, **extra})
    tkind = {"spec": "punch", "thennow": "sunrise", "truth": "clean", "story": "night", "collage": "sunrise",
             "sitedemo": "punch"}.get(style, ["punch", "sunrise", "clean", "night"][sum(map(ord, pid)) % 4])
    # a guessing game never shows the answer on its cover; the cover takes the video's own colours
    if not styled:
        quality += CINE.thumbnail(THUMBS / f"{pid}.jpg", thumb_text(sc, style), img=img or (imgs[0] if imgs else None),
                              price=None if style == "guess" else sc.get("price"), kind=sc.get("thumb_style", tkind),
                              tag=sc.get("thumb_tag") or short_tag(theme.get("name", "")),
                              look=CINE.look_of(sc) if sc.get("look") else None,
                              pal=None if (sc.get("look") or sc.get("thumb_style")) else V.PALETTES.get(palette))
    if sc.get("coverStyle") == "fourball":  # the cover shows a photo-real AI face, so Instagram needs the AI label
        extra = {**extra, "aiLabel": True}
    monday = day - timedelta(days=day.weekday())
    return edited({"id": pid, "date": str(day), "theme": theme["theme"], "style": style, "palette": palette, "hook": sc["hook"],
            "trend": tie["match"] if tie else None, "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg",
            "video": f"https://github.com/{REPO}/releases/download/pack-{monday}/{pid}.mp4",
            "link": theme["link"], "headline": theme["headline"], "sub": theme["sub"], "captions": captions(theme, tie, social),
            "sound": sound, "trendingFormats": [f for f in STYLE_FORMATS.get(style, []) if (social or {}).get("formats", {}).get(f)], "posted": {},
            "quality": quality, **extra})


def cover_style_post(style, theme, sc, img, pid, day):
    """John's thumbnail look on rotation (6 Dec 2026, scripts/cover_styles.py) for product price posts from
    14 Dec: writes both the feed card and the Reel cover. False (old covers stay) if it doesn't apply or fails."""
    import cover_styles as CS
    fmt = S.fmt_of(theme)
    if day < CS.START or img is None or not sc.get("price") or style in ("guess", "advent"):
        return False
    if not (style == "reveal" or fmt == "pricedrop" or (style == "story" and str(theme.get("theme", "")).startswith("Reactive"))):
        return False
    try:
        kick = sc.get("stamp") or ("PRICE DROP" if float(sc.get("fall") or 0) > 0 else "TODAY'S LOWEST PRICE")
        t = CS.price_text(kick.replace("'", "’"), sc.get("name") or theme.get("name", ""), float(sc["price"]), float(sc.get("fall") or 0))
        look = CS.style_for(day, pid)
        CS.render(look, img, t, CARDS / f"{pid}.jpg", day=day)
        CS.render(look, img, t, THUMBS / f"{pid}.jpg", day=day, tall=True)
        sc["coverStyle"] = look
        return True
    except Exception as e:
        print("cover style skipped, keeping the usual covers:", str(e)[:160])
        return False


def new_card(style, theme, sc, img, path):
    """The clean feed-card look John approved on 28 Nov 2026 (scripts/agent_cards.py) for price drops,
    Higher or lower, community questions and data news posts. Every other style keeps the card cut from its
    video (memes keep the brush look). If anything goes wrong, the video's card stays: never no card."""
    import agent_cards as AC
    fmt = S.fmt_of(theme)
    try:
        if style == "guess" and img is not None and sc.get("line"):
            card = AC.guess_card(img, sc.get("name") or theme.get("name", ""), sc["line"])
        elif style == "headline" and fmt == "community" and sc.get("bg"):
            import agent_brush as BR
            meta = S.photo_meta(sc["bg"])
            card = AC.question_card(BR.load_photo(sc["bg"]), meta.get("focus"), sc.get("big") or sc["hook"], sc.get("sub"), meta.get("faces"))
        elif style == "story" and fmt == "data":
            beats = sc.get("beats") or [{"big": sc.get("hook", "")}]
            card = AC.headline_card(beats[-1].get("big") or sc.get("hook", ""), kicker=sc.get("tag") or theme.get("kicker"))
        elif style == "advent" and img is not None and sc.get("price"):  # the door's product and price, not the empty grid
            card = AC.price_card(img, sc.get("name") or theme.get("name", ""), sc["price"], kicker=f"DOOR {sc.get('door', '')} · LOWEST WE'VE TRACKED")
        elif img is not None and sc.get("price") and (style == "reveal" or fmt == "pricedrop" or (style == "story" and str(theme.get("theme", "")).startswith("Reactive"))):
            # a reactive post with a product and price gets the clean full-frame card too (the Editor, 3 Dec: not an inset video frame)
            kick = sc.get("stamp") or ("PRICE DROP" if float(sc.get("fall") or 0) > 0 else "TODAY'S LOWEST PRICE")
            lk = sc.get("look") if isinstance(sc.get("look"), dict) else None  # a custom look carries onto the card
            tint = {"glow": tuple(lk["stops"][-1][1]), "base": tuple(lk["stops"][0][1]), "pill_fill": tuple(lk["accent"]), "pill_ink": (20, 10, 10)} if lk and lk.get("accent") else {}
            card = AC.price_card(img, sc.get("name") or theme.get("name", ""), sc["price"], kicker=kick, **tint)
        else:
            return False
    except Exception as e:
        print("new card skipped, keeping the video's card:", str(e)[:160])
        return False
    card.save(path, "JPEG", quality=93, optimize=True, progressive=True, subsampling=0)
    return True


DATA_DAY = 0  # Monday: "This week in golf prices", a 3-slide data carousel (John approved 28 Nov 2026)


def data_post(day, pid, social=None, exclude=()):
    """The weekly data carousel: a giant number, a bar chart of where the genuine drops are, and one product
    at its lowest. Every figure is worked out from data/models.json when it's made."""
    import agent_cards as AC
    def shot(m):  # the retailer's own photo, trimmed of its white margin
        import tempfile
        from PIL import Image
        url = model_image(m)
        out = photo_file(url, tempfile.mktemp(suffix=".png")) if url else None
        return Image.open(out) if out else None
    paths, probs, fig = AC.data_carousel(models(), day, CARDS, pid, exclude, photo=shot)
    film = MF.layer_film(pid, fig.pop("pieces", None))
    star = fig["star"]
    pct, weeks = int(AC.CHEAPER * 100), AC.WEEKS
    top3 = ", ".join(f"{lab.lower()} {v}%" for lab, v in fig["bars"][:3])
    lead = f"{fig['cheap']:,} golf prices are {pct}%+ cheaper than {weeks} weeks ago"
    if fig.get("cover") == "star":  # the caption leads with what the cover shows (one claim everywhere)
        lead = f"The {star['name']} are at {money(star['minPrice'])}, the lowest new UK price we've tracked" \
            if star["name"].rstrip().endswith("s") else f"The {star['name']} is at {money(star['minPrice'])}, the lowest new UK price we've tracked"
    elif fig.get("cover") == "category":
        lab, v = fig["bars"][0]
        lead = f"{v}% of {lab.lower()} are {pct}%+ cheaper than {weeks} weeks ago"
    link = f"{SITE}/prices/{star['slug']}/" if star else SITE + "/"
    star_line = f" and the {star['name']} at {money(star['minPrice'])}, the lowest price we've tracked for it" if star else ""
    theme = {"theme": "This week in golf prices", "format": "data", "link": link, "image": None, "name": star["name"] if star else "",
             "headline": lead, "sub": f"of the {fig['n']:,} models we track",
             "ig": (f"{lead}, of the {fig['n']:,} models we track ⛳ Swipe for where the genuine drops are ({top3}){star_line}. "
                    if fig.get("cover") in (None, "count") else
                    f"{lead} ⛳ Swipe for the week: {fig['cheap']:,} of the {fig['n']:,} models we track are {pct}%+ cheaper than "
                    f"{weeks} weeks ago, most of all {top3}. ")
                   + "Lowest new UK prices across multiple retailers. Save it for your next kit buy. Link in bio.",
             "x": f"{lead} ⛳ Where the drops are: {top3}.\n{link}",
             "tt": f"{lead} ⛳ swipe for the breakdown", "keywords": "golf prices, golf deals, golf equipment prices uk", "hasPrices": bool(star)}
    monday = day - timedelta(days=day.weekday())
    post = {"id": pid, "date": str(day), "theme": theme["theme"], "style": "carousel", "palette": "brand", "hook": lead, "trend": None,
            "card": f"/social/cards/{pid}-s1.jpg", "thumb": f"/social/cards/{pid}-s1.jpg", "slides": [f"/social/cards/{p.name}" for p in paths],
            "slideVideo": film, "video": None, "link": link, "hasPrices": bool(star), "headline": theme["headline"], "sub": theme["sub"],
            "captions": captions(theme, None, social), "sound": None, "trendingFormats": [], "posted": {}, "quality": probs,
            "format": "data", "formatName": "Data carousel", "objective": "saves", "series": "This week in golf prices", "ep": None}
    return edited(post)


AD_LABEL = "#Ad"
PRICE_RX = re.compile(r"£\s?\d")
AD_RX = re.compile(r"^\s*#?ad\b", re.I)


def ad_label(post):
    """ASA/CAP: affiliate content must be obviously identifiable as advertising, with the label upfront
    (John, 20 Nov 2026: "include #Ad as suggested"). Any post that features a specific product and price
    gets "#Ad" at the start of every caption. Posts about games, banter or big events without a product
    price don't need it."""
    c = post.get("captions") or {}
    text = " ".join([str(post.get(k) or "") for k in ("hook", "headline", "sub")] +
                    [v if isinstance(v, str) else " ".join(map(str, v.values())) for v in c.values()])
    if not (post.get("hasPrices") or PRICE_RX.search(text) or re.search(r"/prices/[a-z0-9-]+/?$", str(post.get("link") or ""))):
        return post
    post["ad"] = True
    for k in ("instagram", "tiktok", "x", "bluesky"):
        if isinstance(c.get(k), str) and not AD_RX.search(c[k]):
            c[k] = f"{AD_LABEL} " + c[k]
    for k in ("youtube", "pinterest"):
        if isinstance(c.get(k), dict) and isinstance(c[k].get("description"), str) and not AD_RX.search(c[k]["description"]):
            c[k]["description"] = f"{AD_LABEL} " + c[k]["description"]
    return post


PLURAL_RX = re.compile(r"\b(Irons|Balls|Wedges|Shoes|Gloves|Tees|Woods|Sets|Trousers|Shorts|Putters|Hybrids|Headcovers) (is|has)\b")
TAG_RX = re.compile(r"(?<!\w)#(?!Ad\b)[A-Za-z][A-Za-z0-9_]*")


def _tags_last(text, limit):
    """Every hashtag once, at the end; #Ad stays where it is (the start)."""
    tags = list(dict.fromkeys(TAG_RX.findall(text)))
    body = re.sub(r"[ \t]*\n?[ \t]*" + r"(?:" + TAG_RX.pattern + r")", "", text)
    body = re.sub(r"[ \t]+", " ", body).strip()
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body, tags[:limit]


def tidy_captions(post):
    """Captions read like a person wrote them, and say the same thing on every platform (John, 23 Nov):
    no keyword lists, each hashtag once, plural products take "are", one claim everywhere, TikTok as full as Instagram."""
    c = post.get("captions") or {}
    fix = lambda t: re.sub(r"⛳ ([a-z])(?!ttps?:)", lambda m: "⛳ " + m.group(1).upper(),
                           PLURAL_RX.sub(lambda m: m.group(1) + (" are" if m.group(2) == "is" else " have"),
                                         t.replace("⛳ Good time to buy ⛳ ", "⛳ Good time to buy: ").replace("under its tracked high", "under the highest price we've tracked")))
    for k, v in list(c.items()):
        if isinstance(v, str):
            c[k] = fix(v)
        elif isinstance(v, dict):
            c[k] = {kk: fix(vv) if isinstance(vv, str) else vv for kk, vv in v.items()}
    ev = post.get("tags") or []
    ig = c.get("instagram")
    if isinstance(ig, str):
        body, tags = _tags_last(ig, 8)
        tags = list(dict.fromkeys(ev + tags))[:8]
        c["instagram"] = body + ("\n\n" + " ".join(tags) if tags else "")
    tt = c.get("tiktok")
    if isinstance(tt, str):
        tt = re.sub(r" \| [^#\n]*", " ", tt)  # the old keyword list
        body, tags = _tags_last(tt, 5)
        if isinstance(ig, str):
            ig_body, ig_tags = _tags_last(c["instagram"], 8)
            if len(re.sub(r"^#Ad\s*", "", body)) < 110:  # thin: use the Instagram words, which tell the whole joke or deal
                body = ig_body
            tags = list(dict.fromkeys(tags + [t for t in ig_tags if t in ("#TheFourball", "#wildnine")] + ["#golf", "#golftok", "#golfuk"]))[:5]
        tags = list(dict.fromkeys(ev + tags))[:5]
        m = re.search(r"lowest price we've tracked in (\d+) days", c.get("instagram") or "")
        if m:
            body = body.replace("lowest price we've ever tracked", f"lowest price in {m.group(1)} days")
        body = re.sub(r"\bon golfpriceai\.com/\S*?(?=[,. ]|$)", "on our site (link in bio)", body)  # TikTok captions can't link
        c["tiktok"] = body + (" " + " ".join(tags) if tags else "")
    for k in ("x", "bluesky"):  # short posts: the story tag only, if it fits
        if ev and isinstance(c.get(k), str):
            add = " ".join(t for t in ev[:2] if t.lower() not in c[k].lower())
            if add and len(c[k]) + len(add) + 1 <= 280:
                c[k] = c[k].rstrip() + " " + add
    yt = c.get("youtube")
    if ev and isinstance(yt, dict) and isinstance(yt.get("description"), str):
        missing = [t for t in ev if t.lower() not in yt["description"].lower()]
        if missing:
            yt["description"] = yt["description"].rstrip() + " " + " ".join(missing)
    if isinstance(yt, dict) and isinstance(yt.get("title"), str):
        t = re.sub(r"\s+", " ", TAG_RX.sub("", yt["title"])).strip(" ⛳").rstrip("#").strip()  # keeps the "#" of "#Ad" (16 Dec)
        t = re.sub(r"^(The [A-Z][a-z]+): \1,", r"\1,", t)  # "The Fourball: The Fourball, EP 1" -> once
        m = re.search(r"lowest price we've tracked in (\d+) days", yt.get("description") or "")
        if m:
            t = t.replace("lowest price we've ever tracked", f"lowest price in {m.group(1)} days")
        yt["title"] = fit_title(t, "#golf #shorts", 99)
    pin = c.get("pinterest")
    if isinstance(pin, dict) and isinstance(pin.get("title"), str):
        pt = re.sub(r"\?:\s*", "? ", pin["title"]).rstrip(": ").strip()
        head, sep, rest = pt.partition(": ")
        pin["title"] = head + (sep + rest.replace(": ", " · ") if sep else "")
    return post


# Suggested release times, UK time (John, 23 Nov). A starting point from when UK golfers scroll: lunch on
# weekdays, the evening for TikTok and YouTube, early on weekend mornings before the round. Instagram's time
# is when the engine posts it (the 12:30 run). The weekly review adjusts these once real results come in.
POST_TIMES = {  # weekday: (TikTok, YouTube Shorts, X and Bluesky, Pinterest, WhatsApp)
    0: ("19:00", "18:00", "12:30", "20:30", "19:30"), 1: ("19:00", "18:00", "12:30", "20:30", "19:30"),
    2: ("19:30", "18:00", "12:30", "20:30", "19:30"), 3: ("19:00", "18:00", "12:30", "20:30", "19:30"),
    4: ("17:30", "17:00", "12:30", "20:00", "18:00"), 5: ("08:30", "09:00", "08:30", "20:00", "09:00"),
    6: ("19:00", "10:00", "09:30", "20:30", "19:00"),
}


# Timing test (John, 23 Nov 2026): lunchtime (12:30) v evening (19:30). Posts alternate day by day, flipping
# each week so every weekday gets both; learn() compares reach and engagement per slot (each post against its
# own format's average, so a strong format can't skew it). Result after four weeks: no clear winner (lunchtime got more
# likes and comments, reach was level), so John chose times by kind of post (24 Dec 2026). Anything not listed here
# still alternates, which keeps the comparison running.
SLOTS = ("12:30", "19:30")
SLOT_BY_FORMAT = {"community": "12:30", "challenge": "12:30",  # questions and guessing games
                  "sketch": "19:30", "hishers": "19:30", "pwshow": "19:30"}  # episodes: The Fourball, His & Hers, The Price Is Wrong
TEST_START = date(2026, 11, 24)

# Hook test (John, 6 Dec 2026, from the "5 ways to make people watch longer" reel). Price videos alternate day
# by day: A = as now; B = "result first" (the video opens on its payoff for a second, then plays as usual) plus
# "cut the first sentence" (the hook leads with the number). learn() reads how long people watch each Reel and
# hook_test() compares the two. If B wins, every price video gets it from then on (the engine learns it).
HOOK_TEST = (date(2026, 12, 14), date(2026, 12, 31))  # John, 6 Dec: decide on 1 Jan so the next test starts clean
# Desire test (John, 6 Dec 2026, from the "desire hook" reel): 1 to 31 Jan, days alternate between today's hooks (A)
# and desire hooks (D) that lead with the outcome a golfer wants, tied to a relatable golfer. Every figure is ours.
DESIRE_TEST = (date(2027, 1, 1), date(2027, 1, 31))
HOOK_STYLES = {"reveal", "spec", "thennow", "expectation", "countdown", "stat", "receipt", "story", "collage"}  # not jokes or guessing games


def hook_arm(day, style, L):
    """'A', 'B' or None (not in the test) for a post on this day in this style."""
    if style not in HOOK_STYLES:
        return None
    won = (L.get("hookTest") or {}).get("winner")
    if won:
        return "B" if won == "B" else None
    if HOOK_TEST[0] <= day <= HOOK_TEST[1]:
        return "B" if day.toordinal() % 2 else "A"
    return None


def desire_arm(day, style, L):
    """'A' or 'D' in the January desire test (price styles only), else None. A winner carries on after it."""
    if style not in HOOK_STYLES:
        return None
    won = (L.get("desireTest") or {}).get("winner")
    if won:
        return "D" if won == "D" else None
    if DESIRE_TEST[0] <= day <= DESIRE_TEST[1]:
        return "D" if day.toordinal() % 2 == 0 else "A"
    return None


KINDS = (("driver", "driver"), ("iron", "set of irons"), ("putter", "putter"), ("wedge", "wedge"), ("fairway", "fairway wood"),
         ("hybrid", "hybrid"), ("ball", "dozen balls"), ("rangefinder", "rangefinder"), ("laser", "rangefinder"), ("watch", "GPS watch"),
         ("trolley", "trolley"), ("cart", "trolley"), ("bag", "golf bag"), ("shoe", "pair of golf shoes"), ("glove", "glove"))
GOLFERS = ("a 20-handicapper", "a weekend golfer", "a beginner", "a mid-handicapper", "a golfer on a budget")


def desire_hooks(sc, rnd):
    """Lead with the outcome a golfer wants and tie it to a relatable golfer (a type, never an invented person).
    Uses only the post's own figures: today's price and, if there is one, the highest price we've tracked."""
    price, name = sc.get("price"), (sc.get("name") or "").lower()
    if not price:
        return None
    kind = next((k for w, k in KINDS if w in name), "this")
    hi = float(sc.get("from") or 0)
    who = rnd.choice(GOLFERS)
    out = [f"How {who} gets a {kind} for {money(price)}" if kind != "this" else f"How {who} gets this for {money(price)}"]
    if hi - float(price) >= 5:
        out.append(f"How to get a {kind} for {money(price)}, not {money(hi)}" if kind != "this" else f"How to pay {money(price)} for this, not {money(hi)}")
    return out


def result_hook(sc, hooks):
    """Cut the first sentence: lead with the number. Hooks that already carry a price or figure come first."""
    led = [h for h in hooks if re.search(r"£|\d", h)]
    if led:
        return led
    if sc.get("price"):
        return [f"{money(sc['price'])}. {h}" for h in hooks]
    return hooks


def hook_test(L):
    """A v B on share of the video watched (Instagram's average watch time / the video's length), with reach too."""
    t = L.setdefault("hookTest", {"started": str(HOOK_TEST[0]), "ends": str(HOOK_TEST[1])})
    res = {a: {"n": 0, "watched": 0.0, "reach": 0.0} for a in ("A", "B")}
    for k, v in L.get("posts", {}).items():
        a = v.get("hookArm")
        if a in res and v.get("watched") is not None and k >= str(HOOK_TEST[0]):
            x = res[a]; x["n"] += 1; x["watched"] += v["watched"]; x["reach"] += v.get("reach", 0)
    for x in res.values():
        if x["n"]:
            x["watched"], x["reach"] = round(x["watched"] / x["n"], 3), round(x["reach"] / x["n"], 1)
    t["arms"] = res
    if t.get("winner") or now().date() <= HOOK_TEST[1]:
        return
    if min(res["A"]["n"], res["B"]["n"]) < 4:  # decided on 1 Jan whatever: too little data keeps things as they were
        t.update(winner="A", decided=str(now().date()),
                 why=f"not enough Reels with watch time (A {res['A']['n']}, B {res['B']['n']}): videos stay as they were")
        return
    better = res["B"]["watched"] >= res["A"]["watched"] * 1.1  # at least 10% more of the video watched
    t["winner"] = "B" if better else "A"
    t["decided"] = str(now().date())
    t["why"] = (f"result-first videos were watched {res['B']['watched']:.0%} through v {res['A']['watched']:.0%}"
                + (": every price video now opens on its result" if better else ": not a clear win, videos stay as they were"))


def dm_replies():
    """Mode 'replies' (worker clock, every 30 min): anyone who comments the keyword on one of our posts from the last
    7 days gets one private message with that post's link (Instagram's private replies), and a short public reply.
    Only comment IDs are kept (hashed), never names. Off until dm-replies.json says enabled (needs Meta permissions)."""
    import hashlib
    dm = dm_settings()
    uid, tok = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    if not dm.get("enabled") or not uid or not tok:
        print("comment-to-DM is off (or no Instagram token)"); return
    kw = str(dm.get("keyword", "PRICE")).lower()
    done = set(dm.get("replied", []))
    since = str(now().date() - timedelta(days=7))
    sent = 0
    for p in load_plan()["posts"]:
        mid = (p.get("posted") or {}).get("instagram_id")
        if not mid or p["date"] < since or not p.get("link"):
            continue
        st, _, txt = http(f"{ig_api()}/{mid}/comments?fields=id,text&limit=50&access_token={tok}")
        if st != 200:
            print("comments unavailable for", p["id"], st, txt[:120]); continue
        for c in (json.loads(txt or "{}") or {}).get("data", []):
            key = hashlib.sha256(c["id"].encode()).hexdigest()[:16]
            if key in done or kw not in re.findall(r"[a-z]+", (c.get("text") or "").lower()):
                continue
            link = p["link"] + ("&" if "?" in p["link"] else "?") + "utm_source=instagram&utm_medium=dm&utm_campaign=" + p["id"]
            name = p.get("headline") or p.get("hook") or "it"
            msg = f"Here you go ⛳ {name}\n{link}\nPrices are checked every 6 hours, so it's today's real price."
            st2, _, t2 = http(f"{ig_api()}/{uid}/messages?access_token={tok}", method="POST",
                              body={"recipient": {"comment_id": c["id"]}, "message": {"text": msg}})
            if st2 == 200:
                http(f"{ig_api()}/{c['id']}/replies?access_token={tok}", method="POST", body={"message": "Sent! Check your DMs 📩"})
                done.add(key); sent += 1
            else:
                print("DM not sent", p["id"], st2, t2[:160])
    dm["replied"] = sorted(done)[-2000:]
    dm["lastRun"] = now().isoformat(timespec="minutes")
    dm["sentTotal"] = dm.get("sentTotal", 0) + sent
    DM_FILE.write_text(json.dumps(dm, indent=1) + "\n", encoding="utf-8")
    print("comment-to-DM: sent", sent)


def desire_test(L):
    """A v D on share watched and reach; decided from 1 Feb (at least 6 Reels each), as for the hook test."""
    t = L.setdefault("desireTest", {"started": str(DESIRE_TEST[0]), "ends": str(DESIRE_TEST[1])})
    res = {a: {"n": 0, "watched": 0.0, "reach": 0.0} for a in ("A", "D")}
    for k, v in L.get("posts", {}).items():
        a = v.get("desireArm")
        if a in res and v.get("watched") is not None and k >= str(DESIRE_TEST[0]):
            x = res[a]; x["n"] += 1; x["watched"] += v["watched"]; x["reach"] += v.get("reach", 0)
    for x in res.values():
        if x["n"]:
            x["watched"], x["reach"] = round(x["watched"] / x["n"], 3), round(x["reach"] / x["n"], 1)
    t["arms"] = res
    if t.get("winner") or now().date() <= DESIRE_TEST[1]:
        return
    if min(res["A"]["n"], res["D"]["n"]) < 6:
        t.update(winner="A", decided=str(now().date()), why=f"not enough data (A {res['A']['n']}, D {res['D']['n']}): hooks stay as they were")
        return
    better = res["D"]["reach"] >= res["A"]["reach"] * 1.1 or res["D"]["watched"] >= res["A"]["watched"] * 1.1
    t.update(winner="D" if better else "A", decided=str(now().date()),
             why=f"desire hooks reached {res['D']['reach']:.0f} and were watched {res['D']['watched']:.0%} v {res['A']['reach']:.0f} and {res['A']['watched']:.0%}"
                 + (": every price video now leads with the outcome" if better else ": not a clear win, hooks stay as they were"))


def slot_for(d, fmt=None):
    if fmt in SLOT_BY_FORMAT:
        return SLOT_BY_FORMAT[fmt]
    try:
        w = (load_learning().get("slotTest") or {}).get("winner")
    except Exception:
        w = None
    if w in SLOTS:
        return w
    return SLOTS[(d.isocalendar()[1] + d.weekday()) % 2]


def suggest_times(post):
    d = date.fromisoformat(post["date"])
    wd = d.weekday()
    tt, yt, x, pin, wa = POST_TIMES[wd]
    post.setdefault("slot", slot_for(d, post.get("format")))
    if post["slot"] == "12:30":  # the lunchtime side of the test: TikTok and YouTube at lunch too
        tt, yt = "12:30", "12:30"
    else:  # the evening side: TikTok and YouTube in the evening too
        tt = tt if tt >= "17:00" else "19:00"
        yt = yt if yt >= "17:00" else "18:00"
    t = {"Instagram": post["slot"] + " (posts itself once ticked)", "TikTok": tt, "YouTube Shorts": yt, "X": x, "Bluesky": post["slot"] + " (posts itself once ticked)", "Pinterest": pin}
    if (post.get("captions") or {}).get("whatsapp"):
        t["WhatsApp"] = wa
    if post.get("reactive"):  # same-day news: straight away beats the perfect hour
        t = {k: "as soon as it's ready" for k in t}
    return t


def edited(post):
    """The Editor reads every caption and on-screen line. Problems hold the post back from auto-posting."""
    post = ad_label(tidy_captions(post))
    post["times"] = suggest_times(post)
    try:
        import agent_editor
        probs = ["quality: " + q for q in (post.get("quality") or [])]  # premium quality gate (agent_video.qc)
        for k, txt in (post.get("captions") or {}).items():
            if isinstance(txt, dict):  # YouTube and Pinterest captions have a title and a description
                txt = " ".join(str(v) for kk, v in txt.items() if kk != "link")
            probs += agent_editor.check_text(str(txt), where=f"{k} caption")
        for k in ("hook", "headline", "sub"):
            probs += agent_editor.check_text(str(post.get(k) or ""), where=k)
        if probs:
            post["editor"] = probs
            print("editor held", post["id"], probs)
    except Exception as e:
        print("editor unavailable:", e)
    return post


# ---------------- plan, moment, post ----------------

def load_plan():
    return json.load(open(PLAN)) if PLAN.exists() else {"posts": []}


def name_the_kit(p):
    """John, 1 Jan 2027: TikTok's own list of searches that find us is product names ("shotscope h4"), and our carousels
    showed the kit but never named it in the caption. Adds "In this one: ..." ahead of the hashtags, once."""
    slugs = [x for x in p.get("products") or [] if x][:6]
    if not slugs or not isinstance(p.get("captions"), dict):
        return
    names = [m["name"] for x in slugs for m in models() if m.get("slug") == x]
    if not names:
        return
    line = "In this one: " + ", ".join(names) + "."

    def put(text):
        if not text or "In this one:" in text or all(n.lower() in text.lower() for n in names):
            return text
        tag = re.search(r"(?<!^)#(?!Ad\b)\w", text)  # the first hashtag after the opening #Ad
        if not tag:
            return text + ("\n\n" if "\n" in text else " ") + line
        head, tags = text[:tag.start()].rstrip(), text[tag.start():]
        return head + ("\n\n" + line + "\n\n" if "\n" in head else " " + line + " ") + tags
    for k in ("instagram", "tiktok"):
        p["captions"][k] = put(p["captions"].get(k))
    for k in ("youtube", "pinterest"):
        if isinstance(p["captions"].get(k), dict):
            p["captions"][k]["description"] = put(p["captions"][k].get("description"))


def keep_posts(posts, today, past=30):
    """Every post still to come, and the newest `past` of those gone by. It used to be "the last 60 posts": once the plan
    reached April (2 Jan 2027), each film added for spring pushed out the next post due, and two days went quiet."""
    posts = sorted(posts, key=lambda p: (p["date"], p["id"]))
    gone = [p for p in posts if p["date"] < str(today)]
    return gone[-past:] + [p for p in posts if p["date"] >= str(today)]


def lost_posts(ticked, plan, today):
    """Approved posts for today or later that aren't in the plan any more. John's tick is the only trace of them."""
    known = {p["id"] for p in plan.get("posts", [])}
    return sorted(i for i in ticked if re.match(r"\d{4}-\d\d-\d\d-", i) and i[:10] >= str(today) and i not in known)


def save_plan(plan):
    OUT.mkdir(parents=True, exist_ok=True)
    from zoneinfo import ZoneInfo
    plan["posts"] = keep_posts(plan["posts"], now().astimezone(ZoneInfo("Europe/London")).date())
    import price_guard as PG
    for p in plan["posts"]:  # the prices each coming post was made with (scripts/price_guard.py)
        if p["date"] >= str(now().date()) and not (p.get("posted") or {}).get("instagram"):
            PG.stamp(p)
            name_the_kit(p)
    PLAN.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def gift_pick(rule):
    """The gift to show for a budget, from today's gift guide data: rated a good price first, then the most
    you get for the money (the dearest under the limit). Retailer names never come with it."""
    try:
        gifts = json.loads((ROOT / "data" / "gifts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    lo, hi = float(rule.get("min", 0)), float(rule.get("max", 1e9))
    xs = [g for g in gifts.values() if lo < float(g.get("price") or 0) <= hi and g.get("img")]
    xs.sort(key=lambda g: (g.get("verdict") == "good", g["price"]), reverse=True)
    return xs[0] if xs else None


def queued_post(q, day, pid, social=None, sound=None):
    """Render a tie-in from data/content-queue.json (moments planner, newsroom, weekly review) in its own style."""
    before = len(PHOTO_MISSED)
    theme = {"theme": ("Reactive: " if q.get("reactive") else "Trend tie-in: ") + q.get("trend", ""), "link": q.get("link", SITE),
             "image": q.get("image"), "name": q.get("name", ""), "headline": q.get("headline") or q.get("hook", ""), "sub": q.get("sub", ""),
             "ig": q["ig"], "x": q.get("x", q["ig"]), "tt": q.get("tt", q.get("headline", "")), "format": q.get("format"),
             "keywords": q.get("keywords")}
    meta = {"date", "trend", "status", "link", "image", "headline", "sub", "ig", "x", "tt", "style", "reactive", "source", "why", "format", "keywords", "tags", "event", "news"}
    sc = {k: v for k, v in q.items() if k not in meta}
    for pnl in sc.get("panels") or []:  # {"gift": {"min": 10, "max": 25}}: the best gift in that budget today (data/gifts.json)
        if isinstance(pnl.get("gift"), dict):
            pick = gift_pick(pnl.pop("gift"))
            if pick:
                pnl.update({"img": pick["img"], "plain": True, "label": pick["name"], "price": money(pick["price"])})
    for pnl in sc.get("panels") or []:  # panel photos: a product image URL or a site photo path
        if isinstance(pnl.get("img"), str):
            pnl["img"] = fetch_image(pnl["img"])
    qstyle = q.get("style") if (q.get("style") in V.STYLES or q.get("style") == "prebuilt") else ("collage" if sc.get("panels") else "story")
    if q.get("style") == "cast":
        qstyle = "prebuilt"
    first = (q.get("beats") or q.get("panels") or [{"big": q.get("headline", "")}])[0]
    sc.setdefault("hook", first.get("big") or first.get("text") or q.get("headline", ""))
    print(f"{pid}: queued {'reactive post' if q.get('reactive') else 'trend tie-in'} ({q.get('trend')}) in {qstyle}")
    post = build_post(day, theme, qstyle, sc, "gold", pid, None, social, sound)
    if post and len(PHOTO_MISSED) > before:  # a panel's photo, fetched above
        post["noPhoto"] = PHOTO_MISSED[before]
    if q.get("tags"):
        post["tags"] = event_tags(q["tags"])
        post = ad_label(tidy_captions(post))
    if q.get("event") or q.get("reactive"):
        name_the_story(post, q.get("event") or q.get("trend", ""), q.get("news", ""))
    return post


def name_the_story(post, event, news=""):
    """A post off the news names the event in plain words, in its first line, on every platform (John, 28 Dec 2026: "the idea
    is it loops back to news and current affairs, capturing the audience searching for those subjects").
    event: what people type into search ("World Darts Championship"). news: one true sentence with that name in it."""
    event = re.sub(r"\s*\(.*?\)", "", event or "").strip()
    if not event:
        return post
    news = (news or "").strip() if event.lower() in (news or "").lower() else f"Talk of the day: {event}."
    c = post.get("captions") or {}

    def lead(t, limit=None, gap="\n\n"):
        body = re.sub(r"^#Ad\s*", "", t)
        if event.lower() in body[:140].lower():
            return t
        out = ("#Ad " if t.startswith("#Ad") else "") + news + gap + body
        return out if limit is None or len(out) <= limit else t
    for k in ("instagram", "tiktok"):
        if isinstance(c.get(k), str):
            c[k] = lead(c[k])
    for k, limit in (("x", 280), ("bluesky", 295)):
        if isinstance(c.get(k), str):
            c[k] = lead(c[k], limit, " ")
    for k in ("youtube", "pinterest"):
        if isinstance(c.get(k), dict) and isinstance(c[k].get("description"), str):
            c[k]["description"] = lead(c[k]["description"], 490 if k == "pinterest" else None)
    yt = c.get("youtube")
    if isinstance(yt, dict) and event.lower() not in (yt.get("title") or "").lower():
        ad = " #Ad" if "#Ad" in yt.get("title", "") else ""
        hook = (post.get("hook") or post.get("headline") or "").rstrip(". ")
        title = f"{hook} | {event}{ad} #golf #shorts"
        if hook and len(title) <= 100:
            yt["title"] = title
    return post


def event_tags(tags):
    """'#Doomsday' or 'Avengers Doomsday' -> '#Doomsday', '#AvengersDoomsday'."""
    out = []
    for t in tags if isinstance(tags, list) else [tags]:
        t = "#" + re.sub(r"[^0-9A-Za-z]", "", "".join(w[:1].upper() + w[1:] for w in str(t).lstrip("#").split()))
        if len(t) > 2 and t not in out:
            out.append(t)
    return out[:3]


FEATURE_DAYS = (1, 3, 0)  # the weekly feature spotlight: Tuesday, else Thursday, else Monday (John, 28 Nov 2026)


def feature_theme(L, day):
    """The next tool or game for its weekly spotlight (data/feature-demos.json): 'first' ones first, then whichever
    has gone longest without one (never twice in 6 weeks)."""
    feats = (load("feature-demos.json") or {}).get("features", [])
    done = L.setdefault("featuresPosted", {})
    recent = {k for k, v in done.items() if v >= str(day - timedelta(days=42))}
    fresh = [f for f in feats if f["id"] not in recent]
    if not fresh:
        return None
    f = next((x for x in fresh if x.get("first") and x["id"] not in done), None) or min(fresh, key=lambda x: done.get(x["id"], ""))
    return f


def demo_product(spec):
    """A product photo for a feature demo chapter: {"model": slug}, {"gift": "name words"} or
    {"apparel": {"icon": "polo", "brand": "FootJoy"}}. Returns a PIL image or None."""
    try:
        if spec.get("model"):
            m = next((x for x in models() if x["slug"] == spec["model"]), None)
            return fetch_image(model_image(m)) if m else None
        if spec.get("gift"):
            g = json.loads((ROOT / "data" / "gifts.json").read_text(encoding="utf-8"))
            hit = next((v for v in g.values() if spec["gift"].lower() in v["name"].lower() and v.get("img")), None)
            return fetch_image(hit["img"]) if hit else None
        if spec.get("apparel"):
            want = spec["apparel"]
            a = [p for p in catalogue.read(ROOT / "data" / "products.json")["products"]
                 if p.get("category") == "apparel" and not p.get("condition") and not p.get("gone")]
            hit = next((p for p in a if p.get("inStock") and p.get("image") and p.get("icon") == want.get("icon")
                        and (not want.get("brand") or p.get("brand") == want["brand"])), None)
            return fetch_image(hit["image"]) if hit else None
    except Exception as e:
        print("demo product skipped:", e)
    return None


def feature_post(day, f, pid, social=None, sound=None):
    theme = {"theme": f"Feature spotlight: {f['name']}", "format": "feature", "link": f["link"], "name": f["name"],
             "headline": f["hook"], "sub": f.get("sub", ""), "ig": f["ig"], "x": f["x"], "tt": f["tt"], "keywords": f.get("keywords"),
             "series": "Feature spotlight", "image": None}
    sc = {"hook": f["hook"], "sub": f.get("sub", ""), "url": f["url"], "steps": f.get("steps"), "end_line": f.get("end_line", "golfpriceai.com")}
    for k in ("music", "intro", "intro_s", "look"):
        if f.get(k):
            sc[k] = f[k]
    # a product photo pops in with each chapter that names one (no prices shown, so no #Ad)
    sc["_pimgs"] = [demo_product(st["product"]) if st.get("product") else None
                    for st in (f.get("steps") or []) if st.get("do") == "chapter"]
    return build_post(day, theme, "featuredemo", sc, "gold", pid, None, social, sound)


# Kit variety (John, 20 Dec 2026: "let's add more variety going forwards"; three driver posts landed in six days).
# A kind of kit (drivers, putters, trolleys...) features in at most KIT_MAX posts within KIT_DAYS either side of a day.
KIT_DAYS, KIT_MAX = 3, 2
_TYPES = {}


HUB_KIT = {"drivers": "driver", "putters": "putter", "irons": "irons", "wedges": "wedge", "hybrids": "hybrid",
           "fairway-woods": "wood", "woods": "wood", "balls": "ball", "golf-balls": "ball", "bags": "bag", "golf-bags": "bag",
           "rangefinders": "rangefinder", "gps-watches": "gps-watch", "electric-trolleys": "electric-trolley",
           "launch-monitors": "launch-monitor"}


def kit_of(x):
    """The kinds of kit (model types) a post or a candidate theme features: from its price-page link (a model page, or
    a category page such as /prices/drivers/), its product list and a Budget or Bougie pair."""
    if not _TYPES:
        _TYPES.update({m["slug"]: m.get("type") for m in models()})
    th = (x.get("src") or {}).get("theme") or {}
    slugs = set(x.get("products") or []) | set(th.get("pair") or []) | set(x.get("pair") or [])
    for link in (x.get("link"), th.get("link")):
        if link and "/prices/" in link:
            slugs.add(link.split("?")[0].rstrip("/").rsplit("/", 1)[-1])
    return {_TYPES.get(s_) or HUB_KIT.get(s_) for s_ in slugs} - {None}


def kit_crowded(plan, day, kinds):
    """The kinds already in KIT_MAX posts within KIT_DAYS of `day`."""
    from collections import Counter
    c = Counter()
    for p in plan["posts"]:
        if p.get("skipped") or abs((date.fromisoformat(p["date"]) - day).days) > KIT_DAYS:
            continue
        k_ = kit_of(p)
        if len(k_) < 3:  # a roundup of many kinds of kit (a scorecard, the noticeboard) isn't "about" any one of them
            c.update(k_)
    return {k for k in kinds if c[k] >= KIT_MAX}


def plan_week():
    tr = scan_trends()
    social = load_social()
    songs = [f"{x['title']} – {x['artist']}".strip(" –") for x in social.get("songs", [])]
    plan, L = load_plan(), load_learning()
    learn(plan, L)
    today = now().date()
    start = today + timedelta(days=(7 - today.weekday()) % 7 or 7)  # next Monday
    # two weeks ahead (John, 5 Dec 2026), so the schedule is visible early; a newsroom or moment post can still
    # drop in on the day. Next week's pack issue is opened as before; the second week gets its tick boxes next Sunday.
    n_days, issue_start = 14, start
    # a price-led post planned last Sunday (4+ days ago, so not an early run of this one) for this coming week is re-made now, so its price is this week's, not
    # last week's (it had no tick box yet: the week's issue opens today)
    week1 = (str(start), str(start + timedelta(days=6)))
    stale = [p for p in plan["posts"] if week1[0] <= p["date"] <= week1[1] and p.get("planned", str(today)) <= str(today - timedelta(days=4))
             and not p.get("posted") and not p.get("skipped") and p.get("style") not in ("prebuilt", "comic", "advent", "featuredemo")
             and p.get("format") not in ("hishers", "feature") and not p.get("carouselStyle")
             and re.search(r"£\d", json.dumps(p.get("captions") or {}))]
    if stale:
        print("re-making last week's price posts with today's prices:", ", ".join(p["id"] for p in stale))
        plan["posts"] = [p for p in plan["posts"] if p not in stale]
    # catch-up: run mid-week with nothing planned for the rest of this week (e.g. the first run after the
    # agents go live), plan tomorrow to Sunday instead, so the week isn't empty (Sunday's run does next week)
    this_sun = today + timedelta(days=6 - today.weekday())
    if today.weekday() < 6 and not any(str(today + timedelta(days=1)) <= p["date"] <= str(this_sun) for p in plan["posts"]):
        start, n_days = today + timedelta(days=1), (this_sun - today).days
        issue_start = today - timedelta(days=today.weekday())
        print(f"catch-up: planning {start} to {this_sun}")
    rnd = random.Random(str(start))
    make_room(plan)
    have = {p["id"] for p in plan["posts"]}
    used_styles, used_keys, last_pal = set(), set(), None
    ties = list(tr.get("tieIns", []))
    schedule = list(SCHEDULE)
    if tr.get("brandsInNews"):  # a brand in the golf news: Thursday features its best deal
        schedule[3] = lambda d, t, b=tr["brandsInNews"][0]: theme_good(d, t, b) or theme_good(d, t)
    key = lambda x: x["theme"] + x["headline"] + x["sub"]
    for p_ in plan["posts"]:  # the last fortnight's posts count as used, so a deal isn't posted twice in two weeks
        if p_["date"] >= str(now().date() - timedelta(days=14)):
            used_keys.add(p_.get("theme", "") + p_.get("headline", "") + p_.get("sub", ""))
    # trend tie-ins written by Claude (weekly review / on request) wait in data/content-queue.json
    queue = (load("content-queue.json") or {}).get("posts", [])
    qdays = {}
    for q in queue:
        qd = q.get("date") or ""
        if str(start) <= qd <= str(start + timedelta(days=n_days - 1)) and q.get("status", "queued") == "queued":
            qdays[qd] = q
    # one feature spotlight a week (a tool or game, screen recorded): Tuesday unless that day is taken
    days = [start + timedelta(days=k) for k in range(n_days)]
    fdays = set()
    for w in range(0, len(days), 7):  # one per calendar week of the plan
        wk = days[w:w + 7]
        if any(SH.in_test(d_) for d_ in wk):
            continue  # January's shows: Worth It? is the weekly look at one of the site's tools
        if any(p_.get("format") == "feature" and str(wk[0]) <= p_["date"] <= str(wk[-1]) for p_ in plan["posts"]):
            continue  # the week already has its feature spotlight (e.g. one moved in from an earlier week)
        fd = next((d for wd in FEATURE_DAYS for d in wk if d.weekday() == wd and str(d) not in qdays
                   and f"{d}-{DAYS[wd].lower()}" not in have), None)
        if fd:
            fdays.add(fd)
    for k in range(n_days):
        day = start + timedelta(days=k)
        i = day.weekday()  # the weekday decides the day's theme (Friday = Price Check Friday, and so on)
        pid = f"{day}-{DAYS[i].lower()}"
        if pid in have:
            continue
        if day.month == 12 and day.day <= 24 and i == HIS_HERS_DAY:
            print(f"{pid}: Advent Sunday, His & Hers and the door only")  # both slots taken (John, 1 Dec 2026)
            continue
        spoken = SH.scene_on(day)  # a talking Fourball scene written for this day, January or not
        if (SH.in_test(day) or spoken) and str(day) not in qdays:
            show = "fourball" if spoken else SH.LINEUP.get(i)
            if not spoken and any(p_["date"] == str(day) and p_.get("format") != "hishers" for p_ in plan["posts"]):
                continue  # something is already going out that day
            if show in ("fourball", "worthit"):
                try:
                    post = fourball_post(day, pid) if show == "fourball" else worth_post(day, pid, plan)
                except Exception as e:
                    print(f"{pid}: {show} skipped: {e}")
                    post = None
                if post:
                    plan["posts"].append(post)
                    print(f"{pid}: {post['series']}, {post['hook']}")
                continue
            if show != "carousel":  # Saturday waits for its OpenMontage clip (content-queue.json); Sunday is His & Hers
                if show == "feeling":
                    print(f"{pid}: no You Know The Feeling clip queued, so nothing goes out")
                continue
        if day in fdays:
            f = feature_theme(L, day)
            post = None
            if f:
                try:
                    post = feature_post(day, f, pid, social, songs[i % len(songs)] if songs else None)
                except Exception as e:
                    print("feature spotlight skipped:", e)
            if post:
                plan["posts"].append(post)
                L["featuresPosted"][f["id"]] = str(day)
                print(f"{pid}: feature spotlight, {f['name']}")
                continue
        if i == DATA_DAY and str(day) not in qdays and not SH.in_test(day):
            try:
                post = data_post(day, pid, social)
            except Exception as e:
                print("data carousel skipped:", e)
                post = None
            if post:
                plan["posts"].append(post)
                print(f"{pid}: data carousel, {post['hook']}")
                continue
        if str(day) in qdays:
            plan["posts"].append(queued_post(qdays[str(day)], day, pid, social, songs[i % len(songs)] if songs else None))
            continue
        fresh_style = lambda x: any(st not in used_styles for st, sc in x["styles"].items() if sc)
        # candidates for today: the usual price-led theme, its fallbacks, and one of each new format
        cands, scratch = {}, {}
        for f in [schedule[i]] + FALLBACKS:
            try:
                x = f(day, tr)
            except Exception as e:
                print("theme skipped:", e); x = None
            if x and key(x) not in used_keys and fresh_style(x):
                cands.setdefault(S.fmt_of(x), x)
        for fid, fn in S.NEW_THEMES.items():
            L2 = copy.deepcopy(L)
            try:
                x = fn(day, L2, random.Random(f"{day}-{fid}"))
            except Exception as e:
                print("format skipped:", fid, e); x = None
            if x and key(x) not in used_keys:
                cands.setdefault(fid, x)
                scratch[fid] = L2
        if SH.in_test(day):  # a January carousel (Mondays and Thursdays) is something worth saving or arguing about, never an advert
            cands = {f_: x_ for f_, x_ in cands.items() if f_ in ("carousel", "myth")}
        # kit variety: drop candidates whose kit is already in two posts within three days (unless nothing else is left)
        crowded = {f_: kit_crowded(plan, day, kit_of(x_)) for f_, x_ in cands.items()}
        if any(not v for v in crowded.values()):
            for f_, v in crowded.items():
                if v:
                    print(f"{pid}: skipping {f_} for variety ({', '.join(sorted(v))} already twice nearby)")
                    cands.pop(f_)
        history = [p.get("format") or "pricedrop" for p in plan["posts"] if p["date"] < str(day)][-13:]
        fid = S.pick_format(history, list(cands), L, day)
        theme = cands.get(fid)
        if fid in scratch:  # keep the bank lines and photo it used, so they aren't repeated
            L["linesUsed"], L["photosUsed"] = scratch[fid].get("linesUsed", {}), scratch[fid].get("photosUsed", [])
            L["fourballPosted"] = scratch[fid].get("fourballPosted", L.get("fourballPosted", []))
        if theme and fid == "pricedrop" and DAYS[i] == "Fri":
            theme = dict(theme, series="Price Check Friday")
        if not theme:
            continue
        used_keys.add(key(theme))
        style, sc, pal = choose(theme, used_styles, last_pal, L, rnd, social)
        tie = ties.pop(0) if ties and i in (0, 3, 5) and style not in ("pov", "guess", "receipt", "humour", "headline", "carousel", "truth", "sequence") else None
        if tie and ((re.search(r"black friday|cyber monday", tie.get("match", ""), re.I) and (day.month, day.day) > (12, 1))
                    or (re.search(r"christmas|secret santa|stocking", tie.get("match", ""), re.I) and (day.month, day.day) > (12, 25))):
            tie = None  # the event is over by the post's day
        sc["hookArm"] = hook_arm(day, style, L)
        sc["desireArm"] = desire_arm(day, style, L)
        sc = build_script(theme, style, sc, L, rnd, tie)
        sound = songs[i % len(songs)] if songs else None
        plan["posts"].append(tag_arm(build_post(day, theme, style, sc, pal, pid, tie, social, sound), sc))
        used_styles.add(style)
        last_pal = pal
        print(f"{pid}: {theme['theme']} [{S.fmt_of(theme)}] as '{style}' ({pal}) hook: {sc['hook']}")
    for p_ in plan["posts"]:
        p_.setdefault("planned", str(today))
    try:
        add_his_hers(plan, start, n_days)
    except Exception as e:  # the rest of the week still goes out
        print("His & Hers skipped:", e)
    save_plan(plan)
    save_learning(L)
    write_pack(plan)
    open_issue(plan, issue_start)
    prune_cards()


# Posts made before the January test, moved so each week keeps to its line-up. The post, its tick and its film are unchanged.
SHOW_SHIFT = {"2027-01-12-start": "2027-01-11", "2027-01-05-pw": "2027-02-02", "2027-01-07-zfix": "2027-02-04",
              "2027-01-08-newused": "2027-02-08", "2027-01-14-zfix": "2027-02-11"}


def make_room(plan):
    for p in plan["posts"]:
        to = SHOW_SHIFT.get(p["id"])
        if to and p["date"] == p["id"][:10] and not p.get("posted", {}).get("instagram"):
            print(f"{p['id']}: moved to {to} for the January shows")
            p["date"] = to
            p["times"] = suggest_times(p)
    plan["posts"].sort(key=lambda p: (p["date"], p.get("slot", "")))


def show_base(day, pid, slot):
    return {"id": pid, "date": str(day), "slot": slot, "palette": "brand", "trend": None, "sound": None, "trendingFormats": [], "posted": {},
            "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg", "video": video_url({"id": pid, "date": str(day)})}


def show_cover(still, pid):
    for d_ in (THUMBS, CARDS):
        d_.mkdir(parents=True, exist_ok=True)
    still.convert("RGB").save(THUMBS / f"{pid}.jpg", quality=90)
    still.convert("RGB").crop((0, 200, 1080, 1550)).save(CARDS / f"{pid}.jpg", quality=88)


def fourball_post(day, pid):
    """The Fourball, out loud: one short scene from data/fourball-scenes.json."""
    sc = next((s for s in SH.scenes() if s["date"] == str(day)), None)
    if not sc:
        return None
    VIDEOS.mkdir(parents=True, exist_ok=True)
    secs = SH.fourball(sc, VIDEOS / f"{pid}.mp4")
    show_cover(SH.fourball(sc, None, only=lambda sh, t: [sh[0]["t"] + sh[0]["d"] * .9])[0], pid)
    link = f"{SITE}{sc.get('link', '/fourball/')}?utm_source=social&utm_medium=fourball&utm_campaign=scene{sc['n']}"
    tags, line = "#TheFourball #golf #golfuk #golfhumour #golflife", sc["caption"]
    return edited(dict(show_base(day, pid, sc.get("slot", "19:30")), theme="The Fourball", style="scene", format="sketch", formatName="The Fourball, out loud", objective="reach",
                       series="The Fourball", ep=None, hook=sc["title"], headline=sc["title"], sub=f"Send it to the mate who {sc['mate']}", link=link, len=round(secs, 1),
                       hasPrices=False, tags=["#TheFourball"], quality=SH.opening_problems(VIDEOS / f"{pid}.mp4"),
                       captions={"instagram": f"{line}\n\n{tags}", "tiktok": f"{line} {tags} #golftok",
                                 "youtube": {"title": fit_title(sc["title"], "#golf #shorts"), "description": f"{line}\n{link}\n#golf #golfhumour #shorts"},
                                 "x": line, "bluesky": line, "pinterest": {"title": f"The Fourball: {sc['title']}", "description": line, "link": link}}))


def worth_post(day, pid, plan):
    """Worth It?: one product, one question, one verdict. Buy and wait take turns, so it's never just a sales pitch."""
    import agent_heist as HH
    want = "good" if day.isocalendar()[1] % 2 else "wait"
    used = {s for p in plan["posts"] if p["date"] >= str(day - timedelta(days=42)) for s in p.get("products") or []}
    m = SH.pick_worth(models(), used, want, SKIP_MODEL) or SH.pick_worth(models(), used, "wait" if want == "good" else "good", SKIP_MODEL)
    img = fetch_image(model_image(m)) if m else None
    if img is None:
        return None
    s = SH.worth_script(m, money)
    voice = (json.loads((ROOT / "data" / "heist-voice.json").read_text(encoding="utf-8")).get("narrators") or {}).get("upbeat", {}).get("voice")
    VIDEOS.mkdir(parents=True, exist_ok=True)
    wavs = []
    for k, line in enumerate(s["lines"]):
        w = VIDEOS / f"{pid}-v{k}.wav"
        wavs.append(w if voice and HH.say(line, voice, w) else None)
    if not all(wavs):  # all three lines or none, never half a voice
        wavs = None
    bg = ROOT / "assets" / "social" / "library" / "bg-fairway-green.jpg"
    secs = SH.worth_it(m, img, VIDEOS / f"{pid}.mp4", money, wavs, photo=bg)
    show_cover(SH.worth_it(m, img, None, money, wavs, photo=bg, only=lambda a, b, l, T: [0.45])[0][0], pid)
    for w in VIDEOS.glob(f"{pid}-v*.wav"):
        w.unlink()
    price, link = money(m["minPrice"]), f"{SITE}/prices/{m['slug']}/?utm_source=social&utm_medium=worthit&utm_campaign={pid}"
    why = (f"it's the lowest price we've tracked in {m['historyDays']} days" if s["good"] else f"our own record shows it {money(round(s['now'] - s['low'], 2))} lower, at {money(s['low'])}")
    verdict, hook = ("buy it" if s["good"] else "wait if you can"), f"{price}. Buy now or wait?"
    ig = (f"#Ad Worth it? {m['name']} at {price}. Buy now or wait? \u26f3\n\nOur verdict: {verdict}, because {why}. "
          f"That's the lowest new UK price today across multiple retailers. Would you? \U0001F447 Send it to the mate who's been eyeing one up. Link in bio.")
    short = f"#Ad Worth it? {m['name']} at {price}. Our verdict: {verdict}, because {why}."
    tags = "#WorthIt #golf #golfuk #golfgear #golfclubs"
    return edited(dict(show_base(day, pid, "19:30"), theme="Worth It?", style="worthit", format="worthit", formatName="Worth It?", objective="saves", series="Worth It?",
                       ep=None, hook=hook, headline=f"Worth it? {price}", sub=m["name"], link=link, len=round(secs, 1), hasPrices=True, products=[m["slug"]], tags=["#WorthIt"],
                       quality=SH.opening_problems(VIDEOS / f"{pid}.mp4"),
                       captions={"instagram": f"{ig}\n\n{tags}", "tiktok": f"{short} {tags} #golftok",
                                 "youtube": {"title": fit_title(f"{m['name']} at {price}: buy now or wait?", "#golf #shorts"), "description": f"{ig.replace('Link in bio.', '')}\n{link}\n#golf #golfuk #shorts"},
                                 "x": f"{short}\n{link}", "bluesky": f"{short}\n{link}", "pinterest": {"title": f"Worth it? {m['name']} at {price}"[:99], "description": short, "link": link}}))


def show_now(dates):
    """Mode 'show:<date>[,<date>]': make (or re-make) that day's January show and put it in the plan."""
    plan = load_plan()
    make_room(plan)
    for x in dates.split(","):
        day = date.fromisoformat(x.strip())
        pid = f"{day}-{DAYS[day.weekday()].lower()}"
        plan["posts"] = [p for p in plan["posts"] if p["id"] != pid or p.get("posted", {}).get("instagram")]
        post = fourball_post(day, pid) if SH.scene_on(day) else worth_post(day, pid, plan)
        if post:
            post["planned"] = str(now().date())
            post["times"] = suggest_times(post)
            plan["posts"].append(post)
            print("made:", pid, post["hook"], post["len"], "s; checks:", post["quality"] or "all passed")
    plan["posts"].sort(key=lambda p: (p["date"], p.get("slot", "")))
    save_plan(plan)
    write_pack(plan)


HIS_HERS_DAY, HIS_HERS_SLOT = 6, "19:30"  # Sunday evening: couples on the sofa (John, 26 Nov 2026)


def his_hers_post(day, ep_no, pid):
    """A His & Hers comic episode (scripts/agent_heist.py) as a post: the commentator reads the caption boxes
    (data/heist-voice.json; none if it's off or the voice fails), captions written for reach
    (hook first, ask for a send or a tag, 5 or 6 targeted hashtags, #HisAndHers first everywhere)."""
    import shutil
    import agent_heist as HH
    from PIL import Image as _I
    ep = next(e for e in json.loads((ROOT / "data" / "heist-episodes.json").read_text(encoding="utf-8"))["episodes"] if e["ep"] == ep_no)
    for d_ in (VIDEOS, THUMBS, CARDS):
        d_.mkdir(parents=True, exist_ok=True)
    out = HH.render(ep_no, HH.voice_setting(), VIDEOS / f"{pid}.mp4")
    shutil.move(str(out.with_suffix(".jpg")), THUMBS / f"{pid}.jpg")
    _I.open(THUMBS / f"{pid}.jpg").convert("RGB").crop((0, 285, 1080, 1635)).save(CARDS / f"{pid}.jpg", quality=88)
    # the number viewers see ("EP 5" label when air order differs from the internal number; Editor, 20 Dec 2026)
    shown_no = (re.findall(r"EP\s*(\d+)", str(ep.get("label", ""))) or [ep_no])[0]
    link = f"{SITE}{ep['end']['path']}?utm_source=social&utm_medium=hishers&utm_campaign=ep{shown_no}"
    monday = day - timedelta(days=day.weekday())
    tags = " ".join(ep["tags"])
    caps = {"instagram": f"{ep['ig']}\n\n{tags}",
            "tiktok": ep["ig"].replace("link in bio", "link in bio").rstrip() + " " + " ".join(ep["tt_tags"]),
            "youtube": {"title": fit_title(ep['yt'], "#shorts #golf"), "description": f"{ep['ig'].replace('link in bio.', '')}\n{link}\n#HisAndHers #golf #shorts"},
            "x": f"{ep['x']}\n{link}", "bluesky": f"{ep['x']}\n{link}",
            "pinterest": {"title": f"His & Hers: {ep['title']} (a golf couple comic)", "description": ep["ig"].replace("link in bio.", ""), "link": link}}
    post = {"id": pid, "date": str(day), "theme": "His & Hers", "style": "comic", "palette": "brand", "hook": ep["hook"], "trend": None,
            "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg",
            "video": f"https://github.com/{REPO}/releases/download/pack-{monday}/{pid}.mp4", "link": link,
            "headline": f"His & Hers: {ep['title']}", "sub": f"Episode {ep_no}", "captions": caps, "sound": None, "trendingFormats": [],
            "posted": {}, "quality": SH.opening_problems(VIDEOS / f"{pid}.mp4"), "series": "His & Hers", "format": "hishers", "formatName": "Comedy comic", "objective": "reach",
            "hisHersEp": ep_no, "tags": ["#HisAndHers"], "slot": HIS_HERS_SLOT, "hasPrices": False}
    return edited(post)


def add_his_hers(plan, start, n_days):
    """Each Sunday in the range gets the next His & Hers episode at 19:30 (any other Sunday post moves to
    lunchtime). An episode with an "air" date waits for that Sunday (John, 4 Dec 2026: EP6, the Christmas
    one, goes on 20 Dec and EP5 on 27 Dec). When the episodes run out, the pack says so, so John can make the next panels."""
    all_eps = json.loads((ROOT / "data" / "heist-episodes.json").read_text(encoding="utf-8"))["episodes"]
    # a script can land before John's panels do: only episodes with every panel picture in the repo are used
    # specials (e.g. the Christmas Day one) are queued as their own films, never in the Sunday run
    eps = sorted(e["ep"] for e in all_eps if not e.get("special") and all((ROOT / p["img"]).exists() for p in e["panels"]))
    for e in all_eps:
        if e["ep"] not in eps:
            print(f"His & Hers: EP{e['ep']} '{e['title']}' is waiting on its panels")
    used = {p.get("hisHersEp") for p in plan["posts"] if p.get("hisHersEp")}
    added = []
    for k in range(n_days):
        day = start + timedelta(days=k)
        if day.weekday() != HIS_HERS_DAY or any(p["date"] == str(day) and p.get("series") == "His & Hers" for p in plan["posts"]):
            continue
        # an episode with an "air" date (e.g. the Christmas one) is kept for that Sunday; the rest go in order
        air = {e["ep"]: e.get("air") for e in all_eps}
        nxt = next((n for n in eps if n not in used and air.get(n) == str(day)), None) or next(
            (n for n in eps if n not in used and not (air.get(n) and air[n] > str(day))), None)
        if nxt is None:
            print("His & Hers: no new episode for", day, "(John makes the next panels in ChatGPT)")
            continue
        for p in plan["posts"]:
            if p["date"] == str(day) and p.get("slot") == HIS_HERS_SLOT and not p.get("posted", {}).get("instagram"):
                p["slot"] = "12:30"
                p["times"] = suggest_times(p)
        post = his_hers_post(day, nxt, f"{day}-hishers")
        plan["posts"].append(post)
        used.add(nxt)
        added.append(post)
        print(f"{post['id']}: His & Hers EP{nxt} at {HIS_HERS_SLOT}")
    plan["posts"].sort(key=lambda p: (p["date"], p.get("slot", "")))
    return added


def truth_fix():
    """Mode 'truthfix' (10 Dec 2026): remakes today's unposted "Golfer truths" post with a real dozen box of balls
    (it had ended on a society accessory pack sold as "a dozen"), keeping its hook, look, slot and tick, and releases
    the Editor's hold on it: John OK'd the release on 10 Dec. Run the content engine again afterwards to post it."""
    plan, L, today = load_plan(), load_learning(), now().date()
    old = next((p for p in plan["posts"] if p["date"] == str(today) and p.get("theme") == "Golfer truths"
                and not (p.get("posted") or {}).get("instagram")), None)
    if not old:
        print("no unposted Golfer truths post today"); return
    theme = theme_truth(today, None)
    if not theme:
        print("no dozen box of balls passes the checks: post left held"); return
    sc = dict(theme["styles"]["truth"], hooks=[old.get("hook") or theme["styles"]["truth"]["setup"]])
    sc = build_script(theme, "truth", sc, L, random.Random(old["id"] + "fix"), None)
    new = build_post(today, theme, "truth", sc, old.get("palette") or "brand", old["id"], None, load_social(), old.get("sound"))
    if not new:
        print("remake failed: post left held"); return
    for k in ("slot", "times", "planned", "posted"):
        if k in old:
            new[k] = old[k]
    plan["posts"] = [new if p["id"] == old["id"] else p for p in plan["posts"]]
    save_plan(plan)
    save_learning(L)
    write_pack(plan)
    if new.get("editor"):
        print("remade but the rule checks flagged it, so it stays held:", new["editor"]); return
    f = OUT / "editor-holds.json"
    h = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"posts": []}
    h["posts"] = [x for x in h.get("posts", []) if x != old["id"]]
    h.setdefault("released", []).append({"post": old["id"], "date": str(today),
                                         "why": f"Remade with {theme['name']} (a real dozen box); John OK'd the release on 10 Dec."})
    f.write_text(json.dumps(h, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("remade and released", old["id"], "with", theme["name"], theme["headline"])


def _slug_of(p):
    link = (p.get("link") or "")
    return link.rstrip("/").rsplit("/", 1)[-1] if "/prices/" in link else None


def remake_data(pid):
    """Mode 'redata:<post id>': re-render a data carousel with today's figures and its cover as it now stands,
    keeping its slot and timings (the Editor, 21 Dec 2026: the count cover needed the product shot)."""
    plan, social = load_plan(), load_social()
    old = next((p for p in plan["posts"] if p["id"] == pid and not (p.get("posted") or {}).get("instagram")), None)
    if not old or old.get("format") != "data":
        print(pid, "not a data carousel waiting to post"); return
    day = date.fromisoformat(old["date"])
    near = {_slug_of(p) for p in plan["posts"] if p["id"] != pid and abs((date.fromisoformat(p["date"]) - day).days) <= 14}
    near.discard(None)
    new = data_post(day, pid, social, exclude=near)
    for k in ("slot", "times", "posted", "planned", "hookArm", "len"):
        if k in old:
            new[k] = old[k]
    plan["posts"] = [new if p["id"] == pid else p for p in plan["posts"]]
    save_plan(plan)
    write_pack(plan)
    print("remade data carousel:", pid, new["hook"])


def reproduct(ids=("2026-12-25-fri", "2026-12-28-mon")):
    """Mode 'reproduct' (14 Dec 2026, John: "fix them both"): the Editor held posts whose product repeats within
    14 days (Callaway Apex Ai200 on 21, 25 and 28 Dec). Each is remade on a different product, never one featured
    by another post within 14 days of it, keeping its slot and style, and the Editor is asked to look again."""
    plan, L = load_plan(), load_learning()
    social = load_social()
    for pid in ids:
        old = next((p for p in plan["posts"] if p["id"] == pid and not (p.get("posted") or {}).get("instagram")), None)
        if not old:
            print(pid, "not found or already posted"); continue
        day = date.fromisoformat(old["date"])
        near = {_slug_of(p) for p in plan["posts"] if p["id"] != pid and abs((date.fromisoformat(p["date"]) - day).days) <= 14}
        near.add(_slug_of(old))  # and never the product it's replacing
        near.discard(None)
        if old.get("format") == "data":
            new = data_post(day, pid, social, exclude=near)
        elif (old.get("theme") or "").startswith("Lowest tracked"):
            theme = next((t for t in (theme_good(day, None, rank=r) for r in range(60)) if t and t["link"].rstrip("/").rsplit("/", 1)[-1] not in near), None)
            if not theme:
                print(pid, "no other product at its lowest: left held"); continue
            style = old.get("style") or "pov"
            if style not in theme["styles"]:
                style = next(iter(theme["styles"]))
            sc = build_script(theme, style, dict(theme["styles"][style]), L, random.Random(pid + "re"), None)
            new = build_post(day, theme, style, sc, old.get("palette") or "fairway", pid, None, social, old.get("sound"))
        else:
            print(pid, "is neither a data carousel nor a Lowest tracked post: left as it is"); continue
        if not new:
            print(pid, "remake failed: left held"); continue
        for k in ("slot", "times", "planned", "posted", "series", "ep"):
            if k in old and old[k] is not None:
                new[k] = old[k]
        plan["posts"] = [new if p["id"] == pid else p for p in plan["posts"]]
        save_plan(plan)
        f = OUT / "editor-fixes.json"
        log = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"posts": {}}
        if pid not in log.setdefault("awaitingReview", []):
            log["awaitingReview"].append(pid)
        log.setdefault("posts", {}).setdefault(pid, {"rounds": 0, "history": []})["history"].append(
            {"date": str(now().date()), "result": f"remade on a different product: {new.get('link')}"})
        f.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("remade", pid, "->", new.get("link"), "|", new.get("hook"))
    r = OUT / "editor-review.json"
    if r.exists():
        rep = json.loads(r.read_text(encoding="utf-8")); rep.pop("postsHash", None)
        r.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    save_learning(L)
    write_pack(plan)


def low_fix():
    """Mode 'lowfix' (11 Dec 2026): remakes today's unposted "Lowest tracked" POV post with the honest lines
    (no "dropped", the saving is against the highest price we've tracked), same product, look and slot,
    and asks the Editor to look again: it releases the post itself if it now passes."""
    plan, L, today = load_plan(), load_learning(), now().date()
    old = next((p for p in plan["posts"] if p["date"] == str(today) and (p.get("theme") or "").startswith("Lowest tracked")
                and not (p.get("posted") or {}).get("instagram")), None)
    if not old:
        print("no unposted Lowest tracked post today"); return
    theme = next((t for t in (theme_good(today, None, rank=r) for r in range(30)) if t and t["link"] == old.get("link")), None)
    if not theme:
        print("its product is no longer at its lowest: post left held"); return
    style = old.get("style") or "pov"
    sc = build_script(theme, style, dict(theme["styles"][style]), L, random.Random(old["id"] + "fix"), None)
    new = build_post(today, theme, style, sc, old.get("palette") or "fairway", old["id"], None, load_social(), old.get("sound"))
    if not new:
        print("remake failed: post left held"); return
    for k in ("slot", "times", "planned", "posted"):
        if k in old:
            new[k] = old[k]
    plan["posts"] = [new if p["id"] == old["id"] else p for p in plan["posts"]]
    save_plan(plan)
    save_learning(L)
    write_pack(plan)
    f = OUT / "editor-fixes.json"
    log = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"posts": {}}
    log.setdefault("awaitingReview", [])
    if old["id"] not in log["awaitingReview"]:
        log["awaitingReview"].append(old["id"])
    log["posts"].setdefault(old["id"], {"rounds": 0, "history": []})["history"].append(
        {"date": str(today), "result": "remade: honest lines, thumbnail carries the hook, card says lowest we've tracked; John OK'd the release"})
    f.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    r = OUT / "editor-review.json"
    if r.exists():
        rep = json.loads(r.read_text(encoding="utf-8")); rep.pop("postsHash", None)
        r.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if new.get("editor"):
        print("remade but the rule checks flagged it, so it stays held:", new["editor"])
    else:  # John asked for it to be reworked and released (11 Dec 2026)
        hf = OUT / "editor-holds.json"
        h = json.loads(hf.read_text(encoding="utf-8")) if hf.exists() else {"posts": []}
        h["posts"] = [x for x in h.get("posts", []) if x != old["id"]]
        h.setdefault("released", []).append({"post": old["id"], "date": str(today),
                                             "why": "Reworked (honest lines, hook on the thumbnail, no 'price drop'); John OK'd the release on 11 Dec."})
        hf.write_text(json.dumps(h, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("remade", old["id"], "|", new.get("hook"), "|", sc.get("twist"), "|", sc.get("punch"), "| thumb:", thumb_text(sc, style))


def his_hers_fix():
    """Mode 'hhfix' (6 Dec 2026): remakes today's His & Hers post (video, cover, feed card) with the current layout,
    keeping its slot and timings, so a fix to the episode or the comic layout reaches tonight's post."""
    plan, today = load_plan(), now().date()
    old = next((p for p in plan["posts"] if p["date"] == str(today) and p.get("series") == "His & Hers"), None)
    if not old or (old.get("posted") or {}).get("instagram"):
        print("no unposted His & Hers post today"); return
    new = his_hers_post(today, old["hisHersEp"], old["id"])
    for k in ("slot", "times", "planned"):
        if k in old:
            new[k] = old[k]
    plan["posts"] = [new if p["id"] == old["id"] else p for p in plan["posts"]]
    save_plan(plan)
    write_pack(plan)
    # ask the Editor to look again: it releases the post itself if it now passes (design > review > correct > review)
    f = OUT / "editor-fixes.json"
    log = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"posts": {}}
    log.setdefault("awaitingReview", [])
    if old["id"] not in log["awaitingReview"]:
        log["awaitingReview"].append(old["id"])
    log["posts"].setdefault(old["id"], {"rounds": 0, "history": []})["history"].append(
        {"date": str(today), "result": "remade with the layout fix, waiting for the Editor"})
    f.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    r = OUT / "editor-review.json"
    if r.exists():  # forget the last review's fingerprint so the Editor's next run looks at the posts again
        rep = json.loads(r.read_text(encoding="utf-8")); rep.pop("postsHash", None)
        r.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("remade", old["id"])


def revoice_his_hers():
    """Mode 'revoice': remakes the His & Hers episodes not yet posted, from the day after tomorrow on, with the
    current commentator voice (data/heist-voice.json). Tomorrow's is left alone in case it's already ticked.
    The workflow re-uploads the videos to their week's pack; watch them in the pack before ticking."""
    import agent_heist as HH
    plan = load_plan()
    first = now().date() + timedelta(days=2)
    VIDEOS.mkdir(parents=True, exist_ok=True)
    for p in plan["posts"]:
        if p.get("series") != "His & Hers" or p.get("posted", {}).get("instagram") or date.fromisoformat(p["date"]) < first:
            continue
        HH.render(p["hisHersEp"], HH.voice_setting(), VIDEOS / f"{p['id']}.mp4")
        jpg = VIDEOS / f"{p['id']}.jpg"
        jpg.unlink(missing_ok=True)  # the thumbnail is unchanged
        print("revoiced:", p["id"], f"EP{p['hisHersEp']}")


def end_lines():
    """Mode 'endlines' (John, 11 Dec 2026): remakes the series videos already made but not yet posted (from the day
    after tomorrow) so they end with "The Fourball returns next Wednesday" / "A new His & Hers episode every
    Sunday". His & Hers re-renders with the current voice; each Fourball episode is rebuilt from its script with
    its music, keeping its slot, tick and times. The workflow re-uploads the videos to their week's pack."""
    import copy
    import agent_social as S
    revoice_his_hers()
    plan, L = load_plan(), load_learning()
    first = now().date() + timedelta(days=2)
    for i, p in enumerate(plan["posts"]):
        if p.get("series") != "The Fourball" or not p.get("ep") or (p.get("posted") or {}).get("instagram"):
            continue
        day = date.fromisoformat(p["date"])
        if day < first:
            continue
        L2 = copy.deepcopy(L)
        L2["fourballPosted"] = [e for e in range(1, 100) if e != p["ep"]]
        th = S.theme_sketch(day, L2, random.Random(p["id"]))
        if not th or th.get("ep") != p["ep"]:
            print("couldn't rebuild", p["id"], "(photos missing?)"); continue
        sc = build_script(th, "sequence", dict(th["styles"]["sequence"]), L2, random.Random(p["id"]), None)
        pal = p.get("palette") if p.get("palette") in V.PALETTES else next(iter(V.PALETTES))  # the plan says "brand"
        new = build_post(day, th, "sequence", sc, pal, p["id"], None, load_social(), None)
        if not new:
            print("remake failed:", p["id"]); continue
        path = VIDEOS / f"{p['id']}.mp4"
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                   capture_output=True, text=True).stdout or 0)
        V.add_sound("sequence", _episode_script(p["ep"], dur), dur, path)
        for k in ("slot", "times", "planned", "posted", "objective", "format", "formatName", "trendingFormats"):
            if k in p:
                new[k] = p[k]
        plan["posts"][i] = new
        print("remade:", p["id"], f"Fourball EP{p['ep']}", "(sound ok)" if _has_audio(path) else "(still silent)")
    save_plan(plan)
    write_pack(plan)


def his_hers_now():
    """Mode 'hishers': put His & Hers into the weeks already planned (the next two Sundays) and give the
    new posts a tick box."""
    plan = load_plan()
    today = now().date()
    added = add_his_hers(plan, today, 14)
    save_plan(plan)
    write_pack(plan)
    if added:
        gh("POST", "/issues", {"title": "His & Hers: tick to approve",
                               "body": "Tick to approve. Ticked episodes go to Instagram and Bluesky on their Sunday at 19:30.\n"
                                       f"Watch them in the pack: {SITE}/social/pack/\n\n" + "\n".join(issue_line(p) for p in added),
                               "labels": ["content-pack"]})


def moment():
    plan, L = load_plan(), load_learning()
    today = now().date()
    # same-day reactive posts from the newsroom (and anything else queued for today)
    have = {p["id"] for p in plan["posts"]}
    social = load_social()
    for n, q in enumerate((load("content-queue.json") or {}).get("posts", [])):
        if q.get("date") == str(today) and q.get("status", "queued") == "queued" and q.get("style") != "shelf":
            pid = f"{today}-{'reactive' if q.get('reactive') else 'tiein'}{n}"
            tname = ("Reactive: " if q.get("reactive") else "Trend tie-in: ") + q.get("trend", "")
            if pid in have or any(p["date"] == str(today) and p.get("theme") == tname for p in plan["posts"]):
                continue  # already made (the weekly plan picked it up from the queue)
            post = queued_post(q, today, pid, social)
            plan["posts"].append(post)
            save_plan(plan)
            write_pack(plan)
            add_to_issue(post)
            try:
                from agent_common import email_owner
                email_owner(f"GolfPrice AI · same-day post ready: {q.get('trend', '')}",
                            f"<p>The newsroom spotted <b>{esc(q.get('trend', ''))}</b> and made a post for today: "
                            f"\u201c{esc(post.get('hook', ''))}\u201d.</p><p>Tick it in the Content pack issue to post it "
                            f"(posting runs at 12:30 and 19:30 UK). If you don't tick it, nothing happens.</p>"
                            f"<p><a href=\"{SITE}/social/pack/\">See it on the pack page</a></p>")
            except Exception as e:
                print("email skipped:", e)
    if any(p["date"] == str(today) and p["id"].endswith("moment") for p in plan["posts"]):
        return
    if today.month == 12 and 1 <= today.day <= 24:  # the Golf Advent Calendar replaces the daily price post
        open_door(plan, today)
        return
    hd = (load("home-deals.json") or {}).get("deals", [])
    slot, pick, m = moment_pick(plan, today, hd, {x["slug"]: x for x in models()})
    if not m:
        print("no price moment today:", "both slots are taken" if not slot else "nothing new worth a film")
        return
    pid = f"{today}-moment"
    post = moment_post(today, m, pick.get("image"), pid, L, slot=slot)
    post["src"]["theme"]["film"] = {"mode": "drop", "slug": m["slug"]}  # the moving price film, never the old still photo with a stamp
    plan["posts"].append(post)
    save_plan(plan)
    save_learning(L)
    try:
        price_story_films([pid])
    except (Exception, SystemExit) as e:
        print("price film failed, so there's no price moment today:", e)
        plan = load_plan()
        plan["posts"] = [p for p in plan["posts"] if p["id"] != pid]
        save_plan(plan)
        return
    write_pack(load_plan())
    add_to_issue(post)


def moment_pick(plan, today, deals, ms):
    """(free slot, deal, model) for today's price moment; (slot, None, None) if nothing's worth one.
    29 Dec 2026: the Editor held it for being a still photo with its price and name under the apps' buttons. It was also the same
    club two days running, and made for a slot that already had a post. Now: a free slot, a product not featured for a fortnight,
    and a real, believable drop."""
    import price_story as PS
    taken = {p.get("slot", "12:30") for p in plan["posts"] if p["date"] == str(today) and not p.get("skipped")}
    slot = next((s for s in ("12:30", "19:30") if s not in taken), None)
    if not slot:
        return None, None, None
    since, until = str(today - timedelta(days=14)), str(today + timedelta(days=14))
    seen = " ".join(str(p.get("link", "")) + " " + str(p.get("products") or "") for p in plan["posts"] if since <= p["date"] <= until)
    for d in deals:
        m = ms.get(d.get("slug"))
        if not m or not d.get("lowest") or d.get("group") != "clubs" or d["slug"] in seen or m.get("preowned"):
            continue
        now_, was, pts = float(m["minPrice"]), PS.usual(m), PS.series(m)
        if len(pts) < 3 or (pts[-1][0] - pts[0][0]).days < 30 or (m.get("listingCount") or 0) < 2:
            continue
        if was - now_ >= 10 and 0.08 <= (was - now_) / was <= 0.45:  # over 45% is usually a wrong listing (price_story.pick_check)
            return slot, d, m
    return slot, None, None


def advent_card_from_cover(pid):
    """The advent feed card is the cover's middle 4:5 (title, the door's product whole on its white card, the price
    badge, the label), so card, cover and video all share the cabinet look (the Editor, Door 19, 19 Dec 2026: the
    generic clean card had a green gradient and a cut-out with a floating shaft stub)."""
    from PIL import Image as _I
    t = THUMBS / f"{pid}.jpg"
    if t.exists():
        _I.open(t).convert("RGB").resize((1080, 1920)).crop((0, 285, 1080, 1635)).save(CARDS / f"{pid}.jpg", quality=90)


def open_door(plan, today):
    try:
        post = advent_post(today, f"{today}-moment")
    except Exception as e:
        print("advent door skipped:", e)
        post = None
    if post:
        plan["posts"].append(post)
        save_plan(plan)
        write_pack(plan)
        add_to_issue(post)


def door():
    """Backup for the 07:05 advent run (GitHub sometimes drops or delays scheduled runs, 3 Dec 2026): opens today's
    door only if nothing has yet. No newsroom, no other posts, so running it again is harmless."""
    plan, today = load_plan(), now().date()
    if not (today.month == 12 and 1 <= today.day <= 24):
        return
    if any(p["date"] == str(today) and p["id"].endswith("moment") for p in plan["posts"]):
        print("door already open today")
        return
    open_door(plan, today)


def _advent_images(sc):
    """Today's door photo and the earlier doors' thumbnails, fetched again (they can't be stored in the plan)."""
    import agent_advent as AD
    doors = AD.load()["doors"]
    n = int(sc.get("door") or 0)
    d = doors.get(str(n))
    sc["_img"] = fetch_image(d["image"]) if d else None
    sc["_thumbs"] = {int(k): fetch_image(v["image"]) for k, v in doors.items() if int(k) < n}
    return sc


def door_fix(upload=False):
    """Mode 'doorfix' (12 Dec 2026): remakes today's door post (video, cover and card) from scratch with fresh
    images, keeping its slot and tick, and clears its 'posted' marks so post1230/post sends it again (John deleted
    the broken one). The workflow re-uploads the video to the week's release."""
    plan, today = load_plan(), now().date()
    old = next((p for p in plan["posts"] if p["date"] == str(today) and p["id"].endswith("moment") and p.get("style") == "advent"), None)
    if not old:
        print("no door post today"); return
    new = advent_post(today, old["id"])
    if not new:
        print("door remake failed"); return
    for k in ("slot", "times", "planned"):
        if k in old:
            new[k] = old[k]
    new["posted"] = {}
    new["reposted"] = {"why": "remade with mode doorfix", "old": old.get("posted")}
    plan["posts"] = [new if p["id"] == old["id"] else p for p in plan["posts"]]
    save_plan(plan)
    write_pack(plan)
    try:  # if the Editor held the old one, it looks again at the remake (and releases it itself if it passes)
        ef = OUT / "editor-fixes.json"
        fx = json.loads(ef.read_text(encoding="utf-8")) if ef.exists() else {}
        if old["id"] not in fx.setdefault("awaitingReview", []):
            fx["awaitingReview"].append(old["id"])
            ef.write_text(json.dumps(fx, indent=1, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError) as e:
        print("couldn't ask the Editor to look again:", e)
    import subprocess as _sp
    path = VIDEOS / f"{old['id']}.mp4"
    dur = _sp.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout.strip()
    print("door remade:", old["id"], "| video seconds:", dur, "| sound:", _has_audio(path))
    if upload and os.environ.get("GITHUB_ACTIONS") == "true":  # a posting run: the new film must be in the release before the Reel
        monday = today - timedelta(days=today.weekday())
        r = _sp.run(["gh", "release", "upload", f"pack-{monday}", str(path), "--clobber", "-R", REPO], capture_output=True, text=True)
        print("door video uploaded" if r.returncode == 0 else "door video upload failed: " + (r.stderr or "")[:200])
        time.sleep(20)  # let the release serve the new file before Instagram fetches it


def advent_cover():
    """Mode 'advcover': redraws today's advent door cover with the current design (the Editor, 5 Dec 2026), and
    nothing else: the video and the tick stay as they are."""
    import agent_advent as AD
    today = now().date()
    door = AD.load()["doors"].get(str(today.day))
    if not door or door.get("date") != str(today):
        print("no door today"); return
    per = " a dozen" if door.get("unit") == "dozen" else ""
    thumbs = {int(k): fetch_image(v["image"]) for k, v in AD.load()["doors"].items() if int(k) < door["door"]}
    img = fetch_image(door["image"])
    sc = {"door": door["door"], "price_text": money(door["price"]) + per, "_img": img, "_thumbs": thumbs}
    print("advent cover:", AD.thumbnail(THUMBS / f"{today}-moment.jpg", sc) or "ok")
    # the feed card too (the Editor, 12 Dec 2026: a white box on a white photo lost its box in the cut-out)
    pid = f"{today}-moment"
    advent_card_from_cover(pid)
    print("advent card: cut from the cover")
    plan = load_plan()
    if not any(p["id"] == pid and not (p.get("posted") or {}).get("instagram") for p in plan["posts"]):
        return
    write_pack(plan)
    # ask the Editor to look again: it releases the post itself if it now passes
    f = OUT / "editor-fixes.json"
    log = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"posts": {}}
    log.setdefault("awaitingReview", [])
    if pid not in log["awaitingReview"]:
        log["awaitingReview"].append(pid)
    log.setdefault("posts", {}).setdefault(pid, {"rounds": 0, "history": []})["history"].append(
        {"date": str(today), "result": "card and cover redrawn: whole product photo, no stray slivers, no blurred bands, no door numbers round the price; waiting for the Editor"})
    f.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    r = OUT / "editor-review.json"
    if r.exists():
        rep = json.loads(r.read_text(encoding="utf-8")); rep.pop("postsHash", None)
        r.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def advent_post(day, pid):
    """Today's Golf Advent Calendar door (scripts/agent_advent.py): the door-opening Reel and the /advent/ page.
    The door is picked on its morning, so the price is that day's."""
    import agent_advent as AD
    door = AD.pick_door(day)
    if not door:
        return None
    AD.build_page(day)
    n = door["door"]
    per = " a dozen" if door.get("unit") == "dozen" else ""
    lo = money(door["price"]) + per
    link = f"{SITE}/advent/?utm_source=social&utm_medium=advent&utm_campaign=door-{n}"
    thumbs = {int(k): fetch_image(v["image"]) for k, v in AD.load()["doors"].items() if int(k) < n}
    ig = (f"#Ad Door {n} of the Golf Advent Calendar 🎄 Behind it: the {door['name']} at {lo}, the lowest price we've tracked "
          f"for it, compared across multiple UK retailers. A new door every morning until Christmas Eve, and earlier doors stay open. "
          f"Tag the golfer you'd open this one for. Link in bio.")
    theme = {"theme": "Golf Advent Calendar", "format": "advent", "series": "Golf Advent Calendar", "link": link, "image": door["image"],
             "name": door["name"], "headline": f"Door {n}: {lo}", "sub": door["name"], "ig": ig,
             "x": f"#Ad Door {n} of the Golf Advent Calendar 🎄 The {door['name']}: {lo}, the lowest price we've tracked. {SITE}/advent",
             "tt": f"#Ad Golf Advent Calendar, door {n} 🎄 {door['name']}: {lo}, the lowest price we've tracked",
             "keywords": "golf advent calendar, golf gifts, golf christmas deals", "hasPrices": True}
    sc = {"hook": f"Door {n}", "door": n, "name": door["name"], "price_text": lo, "price": door["price"], "music": "christmas",
          "_img": fetch_image(door["image"]), "_thumbs": thumbs}
    post = build_post(day, theme, "advent", sc, "advent", pid, None)  # green and gold, like the calendar (cover too)
    if post:
        post["tags"] = ["#GolfAdventCalendar", "#AdventCalendar"]
        post = ad_label(tidy_captions(post))
        # the door takes whichever slot the day's planned posts leave free, so it never sits on top of
        # The Fourball, His & Hers or a hero film (lunchtime if both are taken)
        taken = {p.get("slot") for p in load_plan()["posts"] if p["date"] == str(day) and not p["id"].endswith("moment")}
        post["slot"] = "19:30" if "19:30" not in taken else "12:30"
        post["times"] = suggest_times(post)
        try:
            from agent_common import email_owner
            email_owner(f"GolfPrice AI · Advent door {n} is ready to tick",
                        f"<p>Door {n} of the Golf Advent Calendar: <b>{esc(door['name'])}</b> at {esc(lo)}, the lowest price we've tracked.</p>"
                        f"<p>Tick it in the Content pack issue and it posts to Instagram and Bluesky at {post['slot']} today. "
                        f"If you don't tick it, nothing posts (the page still opens the door).</p>"
                        f"<p><a href=\"{SITE}/social/pack/\">Watch it on the pack page</a> · <a href=\"{SITE}/advent/\">See the calendar</a></p>")
        except Exception as e:
            print("advent email skipped:", e)
    if n == 24:  # Christmas Eve: every door is real now, so make Door 25 (the series summary, posts 12:30 Christmas Day)
        try:
            __import__("advent_finale").main(fetch=fetch_image)
        except Exception as e:
            print("door 25 film failed (run mode door25):", e)
    return post


def low_since(m):
    """The date the current lowest price was first seen (from the price history)."""
    hist, low = m.get("history") or [], float(m["minPrice"])
    since = None
    for d, p in hist:
        if float(p) <= low:
            since = since or d
        else:
            since = None
    return since


def moment_post(day, m, image, pid, L, slot=None):
    """A lowest-price moment. Only says "just now" / "new low" when the low is from the last two days;
    otherwise it says what's true: the lowest price we've tracked (John's rules: no fake urgency, 24 Nov 2026)."""
    since = low_since(m)
    fresh = bool(since) and since >= str(day - timedelta(days=2))
    hist = [p for _, p in m.get("history") or []] or [m["minPrice"]]
    link = f"{SITE}/prices/{m['slug']}/"
    lo = money(m["minPrice"])
    if fresh:
        ig = f"Just now ⛳ The {m['name']} has hit the lowest price we've tracked: {lo} across multiple UK retailers. Link in bio."
        x = f"Just now: the {m['name']} hit the lowest price we've tracked, {lo} ⛳\n{link}"
        tt, hooks, stamp, thumb = f"{m['name']} just hit its lowest price ⛳", ["Just now: a new lowest price", "This one just hit rock bottom"], "NEW LOW", "New lowest price"
    else:
        ig = f"Lowest we've tracked ⛳ The {m['name']} is at {lo} across multiple UK retailers, the lowest price we've tracked for it. Link in bio."
        x = f"The {m['name']} is at {lo}, the lowest price we've tracked for it ⛳\n{link}"
        tt, hooks, stamp, thumb = f"{m['name']}: lowest price we've tracked ⛳", ["The lowest price we've tracked"], "LOWEST WE'VE TRACKED", "Lowest we've tracked"
    theme = {"theme": "Moment", "link": link, "image": image, "name": m["name"], "headline": lo, "sub": m["name"], "ig": ig, "x": x, "tt": tt}
    sc = {"name": m["name"], "from": max(hist), "price": float(m["minPrice"]), "fall": max(hist) - float(m["minPrice"]),
          "hooks": hooks, "stamp": stamp, "thumb": thumb}
    rnd = random.Random(str(day) + m["slug"])
    sc["hookArm"] = hook_arm(day, "reveal", L)
    sc["desireArm"] = desire_arm(day, "reveal", L)
    sc = build_script(theme, "reveal", sc, L, rnd, None)
    post = tag_arm(build_post(day, theme, "reveal", sc, rnd.choice(list(V.PALETTES)), pid, None), sc)
    if slot:
        post["slot"] = slot
        post["times"] = suggest_times(post)
    return post


def gh(method, path, body=None):
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if os.environ.get("GITHUB_ACTIONS") != "true" or not tok or not repo:
        print("(not in GitHub Actions: issue step skipped)")
        return None
    s, _, txt = http(f"https://api.github.com/repos/{repo}{path}", method=method, body=body,
                     headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    try:
        return json.loads(txt) if txt else None
    except ValueError:
        return None


def issue_line(p):
    d = date.fromisoformat(p["date"])
    tr = f" · tied to {p['trend']}" if p.get("trend") else ""
    tr += f" · sound: {p['sound']}" if p.get("sound") else ""
    kind = f"{p.get('formatName') or p.get('style')} ({p.get('style')}, for {p.get('objective', 'reach')})"
    ser = f" · series: {p['series']}" if p.get("series") else ""
    return f"- [ ] **{p['id']}** · {DAYS[d.weekday()]} {d.day} {d.strftime('%b')} · {kind}: \"{p.get('hook')}\" ({p['theme']}{tr}{ser})"


def open_issue(plan, start):
    approval_board(plan)  # one board instead of weekly issues (15 Dec 2026)


def _old_open_issue(plan, start):
    title = f"Content pack: w/c {start.day} {start.strftime('%b %Y')}"
    gh("POST", "/labels", {"name": "content-pack", "color": "3fae29", "description": "Weekly social posts to approve"})
    found = gh("GET", "/issues?state=open&labels=content-pack&per_page=20") or []
    if any(i.get("title") == title for i in found):
        return
    for old in found:
        gh("PATCH", f"/issues/{old['number']}", {"state": "closed"})
    week = [p for p in plan["posts"] if start <= date.fromisoformat(p["date"]) < start + timedelta(days=7)]
    body = ("Tick a post to approve it. Ticked posts go to Instagram automatically (as a Reel) at 12:30 or 19:30 UK on their day.\n"
            f"Watch the videos and copy captions for TikTok, YouTube and X in the pack: {SITE}/social/pack/\n\n"
            + "\n".join(issue_line(p) for p in week)
            + "\n\nMoments (new lowest prices) get added here during the week.")
    gh("POST", "/issues", {"title": title, "body": body, "labels": ["content-pack"]})


def add_to_issue(post):
    """Posts join the approval board when the run ends (ensure_tick_boxes); no more same-day issues (15 Dec 2026)."""
    return


def _pack_issues():
    out = []
    for page in (1, 2):
        got = gh("GET", f"/issues?state=all&labels=content-pack&per_page=100&page={page}") or []
        out += got
        if len(got) < 100:
            break
    return out


def approved_ids():
    ids = set()
    for i in _pack_issues():
        ids |= tick_week.approved(i.get("body"))
    return ids


# ---------------- the approval board (John, 15 Dec 2026) ----------------
# "Something isn't working well with the issue ticking. I have nothing to tick but it didn't go out." The 12:30 post's
# only tick box was in an issue closed on 6 Dec, which the engine still counted as 'has a box'. Tick boxes were
# scattered over weekly and same-day issues that open and close. Now there is ONE issue that stays open: every post
# for the next 14 days, by day, rebuilt on every run, keeping every tick (from it or any older issue).
BOARD = "✅ Approve posts (always open: tick here)"


def approval_board(plan):
    from zoneinfo import ZoneInfo
    gh("POST", "/labels", {"name": "content-pack", "color": "3fae29", "description": "Social posts to approve"})
    issues = _pack_issues()
    board = next((i for i in issues if i.get("title") == BOARD), None)
    if board and board.get("state") != "open":  # closed by hand: open it again
        gh("PATCH", f"/issues/{board['number']}", {"state": "open"})
    holds = set((load("agents/editor-holds.json") or {}).get("posts", []))
    today = now().astimezone(ZoneInfo("Europe/London")).date()
    posts = sorted((p for p in plan.get("posts", []) if not (p.get("posted") or {}).get("instagram") and not p.get("skipped")
                    and today <= date.fromisoformat(p["date"]) <= today + timedelta(days=14)),
                   key=lambda p: (p["date"], p.get("slot") or ""))

    def body(ticked):
        out = ["Tick a post to approve it. Ticked posts go out automatically at their time. "
               "The box at the top of a week approves everything under it, except posts on hold (⏸). **Don't close this issue**: "
               "it rebuilds itself on every run, keeps your ticks, adds new posts and drops posted ones.",
               f"Watch every video and copy captions in the pack: {SITE}/social/pack/", ""]
        rows = []
        for p in posts:
            d = date.fromisoformat(p["date"])
            title = (f"\n### {DAYS[d.weekday()]} {d.day} {d.strftime('%b')}" + (" (today)" if d == today else ""))
            box = "x" if p["id"] in ticked else " "
            held = " · ⏸ **held by the Editor** (ask Claude, or see the look-ahead issue)" if p["id"] in holds else ""
            what = p.get("formatName") or p.get("style") or "post"
            rows.append((d, title, f"- [{box}] **{p['id']}** · {p.get('slot') or ''} · {what}: \"{p.get('hook')}\"{held}"))
        out += tick_week.lay_out(rows, today)
        if not posts:
            out.append("Nothing to approve in the next 14 days.")
        return "\n".join(out) + "\n"

    if not board:
        gh("POST", "/issues", {"title": BOARD, "body": body(approved_ids()), "labels": ["content-pack"]})
        print("approval board created")
        return
    fresh = gh("GET", f"/issues/{board['number']}") or board  # read just before writing, so a tick made mid-run is kept
    ticked = approved_ids() | tick_week.approved(fresh.get("body"))
    lost = lost_posts(tick_week.approved(fresh.get("body")), plan, today)
    if lost:  # the board is about to forget them, so this is said once
        print("approved but no longer in the plan:", ", ".join(lost))
        try:
            from agent_common import email_owner
            email_owner(f"GolfPrice AI · {len(lost)} approved post(s) left the plan",
                        "<p>You ticked these, but they aren't in the plan any more, so they won't post:</p><ul>"
                        + "".join(f"<li>{esc(i)}</li>" for i in lost) + "</ul><p>If that wasn't on purpose, ask Claude to put them back.</p>")
        except Exception as e:
            print("alert email failed:", e)
    new = body(ticked)
    if new.strip() != (fresh.get("body") or "").strip():
        gh("PATCH", f"/issues/{board['number']}", {"body": new})
        print("approval board updated:", len(posts), "posts")


# ---------------- making sure posts don't fail (John, 6 Dec 2026) ----------------
# Two posts nearly missed on 6 Dec: advent door 6 never opened (GitHub skipped the 07:05 run) and His & Hers EP3
# had no tick box (it was added after the week's pack issue). Two guards:
#  1. ensure_tick_boxes(): every coming post always has a box to tick, on every run.
#  2. preflight(): mode 'preflight', run by the worker clock at 08:00, 11:45 and 18:45, checks the next posts
#     are made, uploaded, ticked and not held, and emails John what to do while there's still time.

_BOXED = set()  # ids given a tick box in this run: GitHub's issue list can lag a second behind (13 Dec 2026 double issue)


def ensure_tick_boxes(plan):
    """Every unposted post from today to two weeks out has its box on the approval board (15 Dec 2026)."""
    approval_board(plan)
    return []


def preflight():
    """Mode 'preflight': is each post in the next 30 hours ready? Emails John only when something needs him."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from agent_common import email_owner
    uk = ZoneInfo("Europe/London")
    t = now().astimezone(uk)
    plan = load_plan()
    ensure_tick_boxes(plan)
    ok_ids = approved_ids()
    holds = set((load("agents/editor-holds.json") or {}).get("posts", []))
    rows, problems = [], []
    today = t.date()
    if today.month == 12 and 1 <= today.day <= 24 and t.hour >= 8 and not any(
            p["date"] == str(today) and p["id"].endswith("moment") for p in plan["posts"]):
        problems.append(("Advent door", f"Door {today.day} hasn't opened yet.", "Run Agent: content engine with mode door."))
    for p in plan["posts"]:
        hh, mm = (p.get("slot") or "12:30").split(":")
        due = datetime.fromisoformat(p["date"]).replace(hour=int(hh), minute=int(mm), tzinfo=uk)
        hours = (due - t).total_seconds() / 3600
        if not (-1 < hours <= 30) or (p.get("posted") or {}).get("instagram"):
            continue
        if p.get("skipped"):  # 7 Dec 2026: a ticked post marked skipped silently never posts
            if p["id"] in ok_ids and not str(p["skipped"]).startswith("replaced by"):  # a planned swap is fine
                problems.append((f"{due.strftime('%a %H:%M')} · {p['id']}", "It's ticked but marked skipped, so it won't post.",
                                 "Tell Claude to un-skip it (or untick it if it really is a duplicate)."))
            continue
        what = f"{due.strftime('%a %H:%M')} · {(p.get('headline') or p.get('hook') or p['theme'])[:60]}"
        fixes = []
        if not (p.get("video") or p.get("slides") or p.get("card")):
            fixes.append(("isn't made", "Ask Claude to rebuild it."))
        elif p.get("video") and not p.get("slides") and not video_reachable(video_url(p)):
            fixes.append(("has no video file Instagram can reach", "Ask Claude to re-upload or rebuild the video."))
        if p["id"] in holds or p.get("editor"):
            fixes.append(("is held by the Editor", "See the Editor look-ahead issue: fix it, or tell Claude to release it."))
        import price_guard as PG
        if PG.drift(p):
            fixes.append((f"quotes an old price ({esc(PG.say(PG.drift(p)))})", "Ask Claude to remake it with today's price. It won't post until then."))
        for why in PG.not_worth_posting(p):
            fixes.append((why, "It won't post like this. Ask Claude to remake or replace it."))
        if p["id"] not in ok_ids:
            fixes.append(("isn't ticked", f"Tick it on the approval board, the issue '{BOARD}' (watch it in the pack first)."))
        rows.append((what, "✅ ready" if not fixes else "⚠️ " + ", ".join(f[0] for f in fixes)))
        problems += [(what, f"It {f[0]}.", f[1]) for f in fixes]
    print("preflight:", len(rows), "post(s) in the next 30h,", len(problems), "problem(s)")
    for r in rows:
        print(" ", *r)
    if problems:
        html = "<p><b>Some posts aren't ready yet.</b> There's still time:</p><table cellpadding='6' style='border-collapse:collapse'>"
        html += "".join(f"<tr><td><b>{w}</b></td><td>{why}</td><td>{fix}</td></tr>" for w, why, fix in problems)
        html += f"</table><p>Pack: {SITE}/social/pack/</p>"
        soon = problems[0][0].split(" · ")[0]
        email_owner(f"GolfPrice AI · {len(problems)} post problem(s) to sort (next: {soon})", html)


def token_warning(status, txt):
    if status in (400, 401, 403) and "token" in (txt or "").lower():
        from agent_common import email_owner
        email_owner("GolfPrice AI · Instagram token needs renewing",
                    "<p>The content engine couldn't post to Instagram because the access token has expired or been revoked. "
                    "Generate a new one (Meta developer dashboard > your app > Use cases > Customize > API setup with Unified login > Generate access tokens) and paste it into "
                    "the IG_ACCESS_TOKEN secret on GitHub. Today's post is still in the pack to post by hand.</p>")


def video_reachable(url):
    """True if the video file answers (GitHub sends release files via a redirect). Used before posting and by pre-flight."""
    try:
        import urllib.request
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def video_url(p):
    v = str(p.get("video") or "")
    if v.startswith(SITE) or "/releases/download/" in v:
        return v
    repo = os.environ.get("GITHUB_REPOSITORY", "557tggwysr-ui/golfpriceai-site")
    d = date.fromisoformat(p["id"][:10] if re.match(r"\d{4}-\d\d-\d\d", p["id"]) else p["date"])  # the uploader files it by its name
    return f"https://github.com/{repo}/releases/download/pack-{d - timedelta(days=d.weekday())}/{p['id']}.mp4"


# Instagram and Facebook (2 Dec 2026): realistic AI images, video and audio need an AI label, and unlabelled ones
# can't be recommended; an account that keeps posting them unlabelled loses recommendations on every post.
# Cartoons and clearly drawn work (His & Hers, the heist comics) and real product photos don't need one.
# Our photo-real AI pictures all live in assets/social/library/ (the Fourball cast, The Zero Fix golfer, the game
# show); a post that shows any of them is labelled through Meta's is_ai_generated flag ("AI info" on the post).
# The formats below build on those library pictures (the Fourball cast, its noticeboard, scorecard and glass
# carousels over the library's tee and fairway shots). Data carousels, advent doors, product shots and the comics
# don't. When unsure, label: Instagram says the label doesn't change reach; a missing one does.
AI_SERIES = {"The Price Is Wrong", "The Zero Fix", "The Fourball"}
AI_FORMATS = {"feeling", "pwshow", "zerofix", "hero", "sketch", "community", "carousel"}


def ai_realistic(p):
    """True if the post shows photo-real AI-made pictures. A post can force it with "aiLabel": true/false."""
    if p.get("aiLabel") is not None:
        return bool(p["aiLabel"])
    if p.get("series") in AI_SERIES or p.get("format") in AI_FORMATS:
        return True
    if p.get("format") == "meme" and p.get("style") == "prebuilt":  # a 'Golfer truths' photo film (hftruth)
        return True
    # the Golf Vs UFOs films that show the Fourball's photo-real faces (the others are all drawn)
    if str(((p.get("src") or {}).get("sc") or {}).get("file")).rsplit("/", 1)[-1] in ("ufo-squad.mp4", "ufo-call.mp4", "ufo-steve.mp4"):
        return True
    return "assets/social/library/" in json.dumps([p.get("src"), p.get("slides"), p.get("image"), p.get("bg")])


def ai_flag(p):
    return {"is_ai_generated": "true"} if ai_realistic(p) else {}


def paid_label(p):
    """Instagram's own "Paid partnership" label on the posts we earn from: the same ones whose caption starts #Ad.
    No brand is tagged, because no brand is paying us. Facebook-login ("EAA") tokens only (Meta's rule, 2026)."""
    paid = (p.get("captions") or {}).get("instagram", "").lstrip().startswith("#Ad")
    return {"is_paid_partnership": "true"} if paid and (os.environ.get("IG_ACCESS_TOKEN") or "").strip().startswith("EAA") else {}


def ig_media(uid, body, p):
    """Makes an Instagram container with the paid partnership label when the post needs one. If Instagram won't take
    the label, the post still goes out: its caption already starts #Ad."""
    label = paid_label(p)
    s, h, txt = http(f"{ig_api()}/{uid}/media", method="POST", body={**body, **label})
    if s != 200 and label:
        print("paid partnership label not accepted, posting with #Ad only:", p["id"], (txt or "")[:200])
        label = {}
        s, h, txt = http(f"{ig_api()}/{uid}/media", method="POST", body=body)
    if s == 200:
        p["paidLabel"] = bool(label)
    return s, h, txt


def reel_container(uid, tok, p):
    """Upload the post's video as an Instagram Reel (from this week's GitHub release) and wait until it's ready."""
    url = video_url(p)  # the recorded address when there is one (a moved post keeps its original file)
    if not video_reachable(url):
        print("reel video not found at", url)
        return None
    s, _, txt = ig_media(uid, {"media_type": "REELS", "video_url": url, "caption": p["captions"]["instagram"],
                               "share_to_feed": "true", "cover_url": SITE + (p.get("thumb") or p["card"]), "access_token": tok, **ai_flag(p)}, p)
    cid = (json.loads(txt or "{}") or {}).get("id") if s == 200 else None
    if not cid:
        print("reel upload not accepted, using the image instead:", s, (txt or "")[:200])
        return None
    import time
    for _ in range(30):  # Instagram processes the video first (usually under a minute)
        time.sleep(10)
        s, _, txt = http(f"{ig_api()}/{cid}?fields=status_code&access_token={tok}")
        code = (json.loads(txt or "{}") or {}).get("status_code")
        if code == "FINISHED":
            return cid
        if code in ("ERROR", "EXPIRED"):
            print("reel processing failed:", txt[:200])
            return None
    return None


def slide_video_url(p):
    """Where a carousel's moving slide 1 lives: this week's release, like the Reels."""
    v = str(p.get("slideVideo") or "")
    if v.startswith("http"):
        return v
    repo = os.environ.get("GITHUB_REPOSITORY", "557tggwysr-ui/golfpriceai-site")
    try:  # stored under the week in its own name: a post moved to another day keeps its film (27 Dec 2026)
        d = date.fromisoformat(v[:10])
    except ValueError:
        d = date.fromisoformat(p["date"])
    return f"https://github.com/{repo}/releases/download/pack-{d - timedelta(days=d.weekday())}/{v}"


def slide_video_item(uid, tok, p):
    """The moving slide 1 as a carousel video item, once Instagram has processed it; None to use the still slide."""
    url = slide_video_url(p)
    if not video_reachable(url):
        print("moving slide not found at", url, "- using the still slide")
        return None
    s, _, txt = http(f"{ig_api()}/{uid}/media", method="POST",
                     body={"media_type": "VIDEO", "video_url": url, "is_carousel_item": "true", "access_token": tok})
    cid = (json.loads(txt or "{}") or {}).get("id") if s == 200 else None
    if not cid:
        print("moving slide not accepted, using the still slide:", s, (txt or "")[:200])
        return None
    import time
    for _ in range(30):
        time.sleep(10)
        s, _, txt = http(f"{ig_api()}/{cid}?fields=status_code&access_token={tok}")
        code = (json.loads(txt or "{}") or {}).get("status_code")
        if code == "FINISHED":
            return cid
        if code in ("ERROR", "EXPIRED"):
            print("moving slide processing failed, using the still slide:", (txt or "")[:200])
            return None
    return None


def carousel_container(uid, tok, p):
    """An Instagram carousel: one container per slide, then the carousel itself."""
    kids = []
    for k, url in enumerate(p["slides"][:10]):
        if k == 0 and p.get("slideVideo"):  # a moving slide 1 (20 Dec 2026); the still slide if the video won't go
            vid = slide_video_item(uid, tok, p)
            if vid:
                kids.append(vid)
                continue
        s, _, txt = http(f"{ig_api()}/{uid}/media", method="POST",
                         body={"image_url": SITE + url, "is_carousel_item": "true", "access_token": tok})
        cid = (json.loads(txt or "{}") or {}).get("id") if s == 200 else None
        if not cid:
            print("carousel slide not accepted:", s, (txt or "")[:200])
            return None
        kids.append(cid)
    s, _, txt = ig_media(uid, {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": p["captions"]["instagram"], "access_token": tok,
                               **ai_flag(p)}, p)  # only on the carousel itself: Meta refuses it on the slides
    cid = (json.loads(txt or "{}") or {}).get("id") if s == 200 else None
    import time
    for _ in range(30 if cid else 0):  # 28 Dec 2026: Instagram refused a carousel twice ("not ready"): it needs a moment, like a Reel
        s, _, txt = http(f"{ig_api()}/{cid}?fields=status_code&access_token={tok}")
        code = (json.loads(txt or "{}") or {}).get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            print("carousel processing failed:", (txt or "")[:200])
            return None
        time.sleep(6)
    return cid


BSKY = "https://bsky.social/xrpc/"


def _bsky(method, body=None, token=None, raw=None, ctype="application/json", base=BSKY, get=False):
    import urllib.request
    data = None if get else (raw if raw is not None else json.dumps(body or {}).encode())
    req = urllib.request.Request(base + method, data=data, method="GET" if get else "POST")
    req.add_header("Content-Type", ctype)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read() or b"{}")


def _bsky_facets(text):
    """Tappable hashtags and links (Bluesky counts in bytes)."""
    out, b = [], text.encode("utf-8")
    for m in re.finditer(rb"(?<![\w/])#(\w+)", b):
        out.append({"index": {"byteStart": m.start(), "byteEnd": m.end()}, "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1).decode()}]})
    for m in re.finditer(rb"https?://[^\s]+", b):
        out.append({"index": {"byteStart": m.start(), "byteEnd": m.end()}, "features": [{"$type": "app.bsky.richtext.facet#link", "uri": m.group(0).decode()}]})
    return out


def _fetch(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "GolfPriceAI-bot"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def bluesky_post(p):
    """The same approved post on Bluesky (John, 23 Nov 2026): the video itself (or up to 4 carousel slides),
    with the Bluesky caption, tappable link and hashtags. Uses the BLUESKY_HANDLE / BLUESKY_APP_PASSWORD
    secrets the price-drop poster already uses. Returns True when posted."""
    import time
    handle, pw = os.environ.get("BLUESKY_HANDLE"), os.environ.get("BLUESKY_APP_PASSWORD")
    if not (handle and pw):
        print("(no Bluesky secrets: skipped)", p["id"]); return False
    s = _bsky("com.atproto.server.createSession", {"identifier": handle, "password": pw})
    tok, did = s["accessJwt"], s["did"]
    text = tag_links(p["captions"].get("bluesky") or p["captions"].get("x") or "", "bluesky", p["id"])
    if len(text) > 295:  # Bluesky's limit is 300 characters: keep the link, trim the words
        link = (re.search(r"https?://\S+", text) or [None])[0]
        words = re.sub(r"\s*https?://\S+", "", text)
        text = (words[: 290 - (len(link) + 1 if link else 0)].rsplit(" ", 1)[0] + "…") + (("\n" + link) if link else "")
    embed = None
    if p.get("slides"):
        imgs = []
        for n, u in enumerate(p["slides"][:4]):
            raw = _fetch(SITE + u)
            if len(raw) > 950_000:
                from PIL import Image
                im = Image.open(BytesIO(raw)).convert("RGB"); im.thumbnail((1350, 1350)); buf = BytesIO(); im.save(buf, "JPEG", quality=82); raw = buf.getvalue()
            blob = _bsky("com.atproto.repo.uploadBlob", token=tok, raw=raw, ctype="image/jpeg")["blob"]
            imgs.append({"image": blob, "alt": f"{p.get('hook', '')}, slide {n + 1}"[:300]})
        embed = {"$type": "app.bsky.embed.images", "images": imgs}
    elif p.get("video"):
        raw = _fetch(p["video"])
        blob = None
        try:  # Bluesky's video service: processes the video so it plays straight away
            pds = next(x["serviceEndpoint"] for x in s.get("didDoc", {}).get("service", []) if x.get("id") == "#atproto_pds")
            host = re.sub(r"^https?://", "", pds).rstrip("/")
            svc = _bsky(f"com.atproto.server.getServiceAuth?aud=did:web:{host}&lxm=com.atproto.repo.uploadBlob&exp={int(time.time()) + 1800}",
                        token=tok, get=True)["token"]
            import urllib.error
            try:
                job = _bsky(f"app.bsky.video.uploadVideo?did={did}&name={p['id']}.mp4", token=svc, raw=raw, ctype="video/mp4", base="https://video.bsky.app/xrpc/")
            except urllib.error.HTTPError as e:  # already uploaded earlier: the reply still names the job
                job = json.loads(e.read() or b"{}")
            jid = job.get("jobId") or (job.get("jobStatus") or {}).get("jobId")
            for _ in range(60):
                st = _bsky(f"app.bsky.video.getJobStatus?jobId={jid}", base="https://video.bsky.app/xrpc/", get=True).get("jobStatus", {})
                if st.get("blob"):
                    blob = st["blob"]; break
                if st.get("state") == "JOB_STATE_FAILED":
                    break
                time.sleep(5)
        except Exception as e:
            print("bluesky video service:", e)
        if not blob:  # fall back to a plain upload
            blob = _bsky("com.atproto.repo.uploadBlob", token=tok, raw=raw, ctype="video/mp4")["blob"]
        embed = {"$type": "app.bsky.embed.video", "video": blob, "aspectRatio": {"width": 1080, "height": 1920},
                 "alt": (p.get("hook") or "")[:300]}
    record = {"$type": "app.bsky.feed.post", "text": text, "facets": _bsky_facets(text), "langs": ["en-GB"],
              "createdAt": now().strftime("%Y-%m-%dT%H:%M:%S.000Z")}
    if embed:
        record["embed"] = embed
    r = _bsky("com.atproto.repo.createRecord", {"repo": did, "collection": "app.bsky.feed.post", "record": record}, token=tok)
    p["posted"]["bluesky"] = now().strftime("%Y-%m-%dT%H:%MZ")
    p["posted"]["bluesky_id"] = r.get("uri")
    print("posted to bluesky:", p["id"])
    return True


def post_today(slot=None):
    plan = load_plan()
    from zoneinfo import ZoneInfo
    uk = now().astimezone(ZoneInfo("Europe/London"))
    today = str(uk.date())
    # mode 'post1230' (11 Dec 2026): a late 12:30 post can go out after 16:00 without taking the 19:30 one with it
    run = slot or ("12:30" if uk.hour < 16 else "19:30")
    # GitHub sometimes starts a timed run hours late (a 19:30 run arrived at 03:07 on 25 Nov). A late
    # timed run must never post in the middle of the night: only post near the slot. Manual runs always post.
    mins = uk.hour * 60 + uk.minute
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and not (11 * 60 + 45 <= mins < 16 * 60 or 18 * 60 + 45 <= mins < 23 * 60):
        print(f"timed run arrived at {uk:%H:%M} UK, outside the posting windows: not posting"); return
    # 25 Dec 2026: GitHub's 12:30 run arrived at 18:54 and sent the 19:30 post out 34 minutes early. Before 19:25 a timed run
    # may only catch up the 12:30 post; the evening one has its own run.
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and mins < 19 * 60 + 25:
        run = "12:30"
    # a door listed in data/door-redo.json (John, 12 Dec 2026: Door 12's video stopped at 0:03) is remade once,
    # its new video uploaded, and then posted again with the rest of the day's posts
    redo = (load("door-redo.json") or {}).get("dates", [])
    door = next((p for p in plan["posts"] if p["date"] == today and p["id"].endswith("moment") and p.get("style") == "advent"), None)
    if today in redo and door and not door.get("reposted"):
        door_fix(upload=True)
        plan = load_plan()
    todays = [p for p in plan["posts"] if p["date"] == today and not p.get("skipped")
              and not (p["posted"].get("instagram") and p["posted"].get("bluesky"))
              and (run == "19:30" or p.get("slot", "12:30") == "12:30")]
    if not todays:
        print("nothing to post today"); return
    ok = approved_ids()
    held = set((load("agents/editor-holds.json") or {}).get("posts", []))  # Claude's review
    uid, tok = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    for p in todays:
        if p["id"] not in ok:
            print("not approved:", p["id"]); continue
        if p.get("editor") or p["id"] in held:
            print("held by the editor:", p["id"], p.get("editor") or "see editor-holds.json"); continue
        import price_guard as PG
        moved = PG.drift(p)
        if moved:  # 25 Dec 2026: a post never goes out with an old price
            print("price moved, not posting:", p["id"], PG.say(moved))
            try:
                from agent_common import email_owner
                email_owner(f"GolfPrice AI · Not posted, its price has moved: {p['id']}",
                            f"<p>Today's {p.get('slot', '12:30')} post quotes a price that has changed since it was made, so it hasn't gone out: "
                            f"<b>{esc(PG.say(moved))}</b>.</p><p>Ask Claude to remake it with today's price and post it.</p>")
            except Exception as e:
                print("alert email failed:", e)
            continue
        weak = PG.not_worth_posting(p)
        if weak:  # 1 Jan 2027: "£200 cheaper" had shrunk to £5.66, and a film had lost its product photo
            print("not good enough, not posting:", p["id"], "; ".join(weak))
            try:
                from agent_common import email_owner
                email_owner(f"GolfPrice AI · Not posted: {p['id']}",
                            f"<p>Today's {p.get('slot', '12:30')} post hasn't gone out, because it {esc(' and '.join(weak))}.</p>"
                            f"<p>Ask Claude to remake or replace it.</p>")
            except Exception as e:
                print("alert email failed:", e)
            continue
        if not p["posted"].get("bluesky"):
            try:
                bluesky_post(p)
            except Exception as e:  # Bluesky trouble never stops Instagram
                print("bluesky failed:", p["id"], str(e)[:300])
        if p["posted"].get("instagram"):
            continue
        if not (uid and tok):
            print("(no Instagram secrets: approved post left for manual posting)", p["id"]); continue
        cid = carousel_container(uid, tok, p) if p.get("slides") else reel_container(uid, tok, p)  # carousel, or the video as a Reel
        if not cid and p.get("video") and not p.get("slides"):
            # 7 Dec 2026: a video post must go out as a Reel, never quietly as a still image. Leave it unposted
            # on Instagram and tell John at once, so a manual 'post' run sends the Reel once it's sorted.
            print("reel failed: not posting the image instead:", p["id"])
            try:
                from agent_common import email_owner
                email_owner(f"GolfPrice AI · Reel didn't post: {p['id']}",
                            f"<p>The video for <b>{p['id']}</b> couldn't be posted to Instagram as a Reel, so nothing went to Instagram "
                            f"(Bluesky is unaffected). Ask Claude to check the video, then run Agent: content engine with mode post.</p>"
                            f"<p>Video: {video_url(p)}</p>")
            except Exception as e:
                print("alert email failed:", e)
            continue
        if not cid:
            s, _, txt = ig_media(uid, {"image_url": SITE + p["card"], "caption": p["captions"]["instagram"], "access_token": tok, **ai_flag(p)}, p)
            cid = (json.loads(txt or "{}") or {}).get("id") if s == 200 else None
        else:
            s, txt = 200, ""
        if not cid:
            print("instagram container failed:", s, txt[:300])
            token_warning(s, txt)
            continue
        s, _, txt = http(f"{ig_api()}/{uid}/media_publish", method="POST",
                         body={"creation_id": cid, "access_token": tok})
        for _ in range(6):  # only its "not ready yet" answer (9007) is worth asking again; anything else might have gone out
            if s == 200 or (((json.loads(txt or "{}") or {}).get("error") or {}).get("code")) != 9007:
                break
            time.sleep(15)
            s, _, txt = http(f"{ig_api()}/{uid}/media_publish", method="POST",
                             body={"creation_id": cid, "access_token": tok})
        if s == 200:
            p["posted"]["instagram"] = now().strftime("%Y-%m-%dT%H:%MZ")
            p["posted"]["instagram_id"] = (json.loads(txt or "{}") or {}).get("id")
            print("posted to instagram:", p["id"])
        else:
            print("instagram publish failed:", s, txt[:300])
            token_warning(s, txt)
    save_plan(plan)
    write_pack(plan)


def prune_cards():
    cut = now().date() - timedelta(days=KEEP_CARDS_DAYS)
    for f in list(CARDS.glob("*.jpg")) + list(THUMBS.glob("*.jpg")):
        try:
            if date.fromisoformat(f.name[:10]) < cut:
                f.unlink()
        except ValueError:
            pass


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# Skits to film yourself (optional). The funniest golf reels are real people doing relatable things;
# the agents can't film, so each week the pack suggests two 10-second skits John could shoot on a phone.
SKITS = [
    ("Preparing for my first round back after winter", "Tip a bucket of range balls into your golf bag. Keep going. Then a bit more.",
     "One take, phone on a tripod or a mate holding it. The caption does the talking.", "Restock for less: link in bio ⛳"),
    ("Realistic range session", "Hit three balls with a tree branch (or a bin bag) hanging in front of you, completely unbothered.",
     "Deadpan. Don't laugh until the third ball.", "Plan for the inevitable ⛳"),
    ("Me checking the price before I buy", "Hold a driver, look at your phone, slowly put the driver down and pick up a cheaper one.",
     "Close-up of your face for the 'oh' moment, then a screen recording of golfpriceai.com.", "Full Swing. Not full price ⛳"),
    ("The society WhatsApp the night before", "Read out real-sounding group messages in a dramatic voice over shots of your bag.",
     "No real names or numbers on screen.", "Every society has one ⛳"),
    ("How I tell my partner about a new driver", "Hide the head cover behind your back, then reveal the price on your phone first.",
     "Keep it affectionate, never mean.", "It was on offer, honest ⛳"),
    ("First tee nerves v last hole confidence", "Split screen: shaking hands on the first tee, strutting on the 18th.",
     "Two clips, side by side in the editor.", "Every round, every time ⛳"),
]


def news_html():
    """What the newsroom spotted (so John sees same-day chances even without the Claude token)."""
    n = load("agents/newsroom.json") or {}
    c = n.get("candidates") or []
    if not c:
        return ""
    rows = "".join(f"<li><b>{esc(x['kind'])}</b>{(' (' + esc(x['watch']) + ')') if x.get('watch') else ''}: "
                   f"{esc(x['title'])} <span class='tip'>{esc(x['source'])}</span></li>" for x in c[:6])
    return (f"<div class='trends'><h2>In the news ({esc(n.get('lastScan', ''))})</h2><p class='tip'>Fresh, safe stories the newsroom "
            f"spotted. Same-day posts for the best of them appear above when Claude is switched on (setup step 11).</p><ul>{rows}</ul></div>")


def skit_html(today):
    wk = today.isocalendar()[1]
    picks = [SKITS[(wk * 2) % len(SKITS)], SKITS[(wk * 2 + 1) % len(SKITS)]]
    rows = "".join(f"<li><b>{esc(a)}</b>: {esc(b)} <span class='tip'>{esc(c)} Caption ending: \u201c{esc(d)}\u201d</span></li>" for a, b, c, d in picks)
    return ("<div class='trends'><h2>Film it yourself (optional)</h2><p class='tip'>Two 10-second skits for this week, in the style of the "
            "funniest golf reels. Shoot on your phone, add a trending sound, post when you like. Only film people who are happy to be in it.</p>"
            f"<ul>{rows}</ul></div>")


def schedule_html(plan, today, weeks=5):
    """The next five weeks at a glance (John, 26 Nov 2026): every planned post with its time and status,
    the big moments, and the weekly rhythm for the weeks the content engine hasn't made yet."""
    try:
        approved = approved_ids()
    except Exception:
        approved = set()
    held = set((load("agents/editor-holds.json") or {}).get("posts", []))
    try:
        moments = [m for m in json.loads((ROOT / "data" / "moments.json").read_text(encoding="utf-8")).get("moments", [])
                   if m.get("date") and m.get("status") != "posted"]
    except Exception:
        moments = []

    def status(p):
        if p.get("posted", {}).get("instagram"):
            return "posted", "✓ Posted"
        if p["id"] in held:
            return "held", "Held"
        if p["id"] in approved:
            return "ok", "Ticked"
        return "todo", "To tick"

    by_day = {}
    for p in plan["posts"]:
        if not p.get("skipped"):
            by_day.setdefault(p["date"], []).append(p)
    planned_to = max(by_day) if by_day else str(today)
    # the weekly rhythm: what each weekday carried in the last planned week
    rhythm = {}
    for p in sorted(plan["posts"], key=lambda x: x["date"]):
        if p["date"] > str(date.fromisoformat(planned_to) - timedelta(days=7)) and not p["id"].split("-")[-1].startswith(("moment", "reactive", "tiein")):
            rhythm[date.fromisoformat(p["date"]).weekday()] = (p.get("slot", ""), p.get("formatName") or p["theme"], p.get("series"))
    rows, end = [], today + timedelta(days=7 * weeks)
    d = today
    while d < end:
        if d.weekday() == 0 or d == today:
            rows.append(f"<li class='wk'>Week of {d.day} {d.strftime('%b')}</li>")
        ds = str(d)
        for m in [m for m in moments if m["date"] == ds]:
            rows.append(f"<li class='mo'><span class='dt'>{DAYS[d.weekday()][:3]} {d.day}</span><span class='ti'>★ {esc(m['name'])}</span><span class='st'>{esc(m.get('kind', ''))}</span></li>")
        if ds in by_day:
            for p in sorted(by_day[ds], key=lambda x: x.get("slot", "")):
                k, lbl = status(p)
                rows.append(f"<li><a href='#{p['id']}'><span class='dt'>{DAYS[d.weekday()][:3]} {d.day}</span><span class='tm'>{esc(p.get('slot', ''))}</span>"
                            f"<span class='ti'>{esc(p.get('hook') or p['headline'])}<small>{esc(p.get('formatName') or p['theme'])}</small></span>"
                            f"<span class='st {k}'>{lbl}</span></a></li>")
        rows += _padel("rows", ds) or []
        if ds not in by_day and ds > planned_to and d.weekday() in rhythm:
            slot, name, series = rhythm[d.weekday()]
            rows.append(f"<li class='fu'><span class='dt'>{DAYS[d.weekday()][:3]} {d.day}</span><span class='tm'>{esc(slot)}</span>"
                        f"<span class='ti'>{esc(series or name)}<small>made the Monday before</small></span><span class='st'></span></li>")
        d += timedelta(days=1)
    later = [m for m in moments if m["date"] >= str(end)]
    later_html = ("<p class='later'><b>Further ahead:</b> " + " · ".join(f"{esc(m['name'])} ({date.fromisoformat(m['date']).day} {date.fromisoformat(m['date']).strftime('%b')})" for m in later[:8]) + "</p>") if later else ""
    return f"<details class='sched' open><summary>Schedule: the next {weeks} weeks</summary><ul>{''.join(rows)}</ul>{later_html}</details>"


def _padel(what, arg=None):
    """PadelPrice AI's posts for the pack page (scripts/padel_pack.py). Shown only, never posted; never breaks the golf page."""
    try:
        import padel_pack
        v = getattr(padel_pack, what)
        return v(arg) if callable(v) else v
    except Exception as e:
        print("padel posts skipped:", repr(e)[:200])
        return ""


def _uk_now():
    from zoneinfo import ZoneInfo
    return now().astimezone(ZoneInfo("Europe/London")).strftime("%a %d %b %H:%M")


# TikTok reach (23 Dec 2026): views fell from ~700 to ~200 a post from 19 Dec. The review's fixes, for the pack John
# posts TikTok from (Instagram and Bluesky captions are untouched):
#  * captions open with what a golfer would type into TikTok search, then #Ad (on product and price posts), then
#    the post's own hook and message, with at most 5 hashtags (stacked tags no longer help);
#  * #Ad posts also get TikTok's own Content disclosure switch (TikTok says undisclosed branded content can lose
#    For You; disclosed content doesn't);
#  * one TikTok a day, the strongest post, at 19:00, so posts don't compete for the same small test audience;
#  * carousels go up in TikTok photo mode (the 20 Dec "losing balls" carousel was the one post that held its views).
TT_TAG_MAX = 5
TT_RANK = {"carousel": 0, "sketch": 1, "hishers": 1, "pwshow": 1, "zerofix": 1, "trend": 2, "data": 3, "pricedrop": 4,
           "budget": 4, "meme": 4, "challenge": 4, "community": 5, "bts": 5, "advent": 6}
TT_PREFIX = {"sketch": "Funny golf video", "hishers": "Funny golf comic", "community": "Golf debate", "bts": "How golf price comparison works in the UK",
             "zerofix": "Free golf tip", "trend": "Golf prices UK", "data": "UK golf prices this week"}


def _first_price(*texts):
    for t in texts:
        m = re.search(r"£[\d,]+(?:\.\d\d)?", t or "")
        if m:
            return m.group(0)
    return ""


def tiktok_search_phrase(p):
    """The words a golfer types into TikTok search for this post, e.g. 'Cheapest Titleist GT1 Hybrid UK: £269'."""
    fmt, sub, head = p.get("format") or p.get("style") or "", (p.get("sub") or "").strip(), (p.get("headline") or "").strip()
    cap = (p.get("captions") or {}).get("tiktok") or ""
    product = sub if re.search(r"\b(driver|wood|hybrid|irons?|wedge|putter|balls?|bag|watch|rangefinder|trolley|shoes?|glove|monitor)\b", sub, re.I) else ""
    price = _first_price(head, cap)
    if fmt in ("advent", "pricedrop", "meme", "moment") and product:
        return f"Cheapest {product} UK" + (f": {price}" if price else "")
    if fmt == "challenge" and product:
        return f"{product} price UK"
    if fmt == "pwshow" and product:
        return f"Golf price quiz: guess the {product} price"
    if fmt == "budget":
        kit = re.search(r"\b(driver|fairway wood|wood|hybrid|irons|wedge|putter|golf balls|bag|rangefinder|watch|trolley|shoes)\b", sub + " " + cap, re.I)
        noun = (kit.group(1).lower() if kit else "golf kit")
        noun = noun if noun.endswith("s") or noun == "golf kit" else noun + "s"
        prices = re.findall(r"£[\d,]+(?:\.\d\d)?", sub)
        return f"Cheap v premium golf {noun.replace('golf golf', 'golf').replace('golf golf kit', 'golf kit')} UK".replace("golf golf", "golf") + (f": {prices[0]} v {prices[1]}" if len(prices) >= 2 else "")
    if fmt == "carousel" or p.get("slides") and fmt not in TT_PREFIX:
        return head
    if fmt in TT_PREFIX:
        return TT_PREFIX[fmt]
    return head


def tiktok_caption(p):
    """The TikTok caption as John posts it (see the note above). Same message as before, search phrase first."""
    cap = ((p.get("captions") or {}).get("tiktok") or "").strip()
    if not cap:
        return cap
    ad = bool(re.search(r"(?<!\w)#ad\b", cap, re.I))
    tags, seen = [], set()
    for t in re.findall(r"(?<!\w)#\w+", cap):
        if t.lower() != "#ad" and t.lower() not in seen:
            seen.add(t.lower()); tags.append(t)
    body = re.sub(r"(?<!\w)#\w+", "", cap)
    body = re.sub(r"[ \t]{2,}", " ", body).strip(" \n·-")
    phrase = tiktok_search_phrase(p).strip().rstrip(".")
    # don't say it twice if the message already opens with it
    if phrase and body.lower().startswith(phrase.lower()[:24]):
        phrase = ""
    if not phrase:  # the message already opens with the search words: #Ad goes straight after its first sentence
        first, sep, rest = body.partition("? ") if "? " in body[:90] else body.partition(". ") if ". " in body[:90] else (body, "", "")
        body = (first + sep.strip() + (" #Ad" if ad else "") + ("\n" + rest if rest else "")) if sep else body + (" #Ad" if ad else "")
        return "\n".join(x for x in (body, " ".join(tags[:TT_TAG_MAX])) if x)
    head = " ".join(x for x in (phrase, "#Ad" if ad else "") if x)
    return "\n".join(x for x in (head, body, " ".join(tags[:TT_TAG_MAX])) if x)


def tiktok_picks(posts):
    """One TikTok a day: the strongest post on each date that has a video or slides."""
    best = {}
    for p in posts:
        if not (p.get("video") or p.get("slides")) or p.get("skipped"):
            continue
        fmt = "carousel" if (p.get("slides") and (p.get("format") or "") in ("carousel", "data")) else (p.get("format") or p.get("style") or "")
        key = (TT_RANK.get(fmt, 4), 0 if p.get("slot") == "19:30" else 1)
        if p["date"] not in best or key < best[p["date"]][0]:
            best[p["date"]] = (key, p["id"], p.get("hook") or p.get("headline") or "")
    return {d: (pid, hook) for d, (_, pid, hook) in best.items()}


def tiktok_box(p, pick=None):
    """Post to TikTok from the pack (John, 6 Dec 2026). No TikTok posting API without an app review, so it's
    three taps on the phone: copy the caption, share the video straight into TikTok (the share sheet), tick it off.
    Falls back to a plain download where the phone can't share files. The tick is kept on John's device."""
    cap = tiktok_caption(p)
    if not (p.get("video") or p.get("slides")):
        return ""
    if pick and pick[0] != p["id"]:  # one TikTok a day
        return (f'<div class="tt posted"><b>TikTok</b> · <b>Instagram only today.</b> One TikTok a day: today\'s is '
                f'“{esc(pick[1])}” at 19:00, so the two don\'t compete for the same first viewers.</div>')
    files = [p["video"]] if p.get("video") else list(p.get("slides") or [])
    when = "19:00" if pick else (p.get("times") or suggest_times(p)).get("TikTok", "")
    notes = ""
    if re.search(r"(?<!\w)#ad\b", cap, re.I):
        notes += ('<small>⚑ Before posting: <b>More options → Content disclosure → Your brand</b> on. TikTok\'s own switch, '
                  'as well as #Ad: undisclosed branded content can lose For You.</small>')
    if p.get("slides"):
        notes += ('<small>📸 Post it as a <b>TikTok photo carousel</b> (photo mode, swipeable): '
                  + " · ".join(f'<a href="{u}" download>slide {n + 1}</a>' for n, u in enumerate(p["slides"]))
                  + '. Add a sound from the commercial library.</small>')
    return (f'<div class="tt" data-id="{esc(p["id"])}" data-files="{esc(" ".join(files))}"><b>TikTok{" today" if pick else ""}</b>'
            + (f' · post at <b>{esc(when)}</b>' if when else '')
            + f'<textarea readonly hidden>{esc(cap)}</textarea>'
            f'<div class="tt-row"><button onclick="ttCopy(this)">1. Copy caption</button>'
            f'<button onclick="ttShare(this)">2. Share {"video" if p.get("video") else "photos"} to TikTok</button>'
            f'<button onclick="ttDone(this)" class="tt-done">3. Mark as posted</button></div>'
            f'<small>On a PC: download the {"video" if p.get("video") else "slides"} above, then upload at '
            f'<a href="https://www.tiktok.com/tiktokstudio/upload" target="_blank" rel="noopener">TikTok Studio</a>.</small>{notes}</div>')


SOURCE_NAMES = {"Instagram": "instagram", "TikTok": "tiktok", "YouTube": "youtube", "X": "x", "Pinterest": "pinterest",
                "WhatsApp": "whatsapp", "Bluesky": "bluesky"}


def post_code(pid):
    """A short code for a post, carried into Awin's clickref so a sale can be traced to the post that sent the
    buyer (John, 21 Dec 2026): 2026-12-21-moment -> p1221mom."""
    m = re.match(r"\d{4}-(\d{2})-(\d{2})-(.*)", pid or "")
    return ("p" + m.group(1) + m.group(2) + re.sub(r"[^a-z0-9]", "", m.group(3).lower())[:3]) if m else ""


def tag_links(text, platform, pid):
    """Every golfpriceai.com link in a caption says which platform and which post it came from: utm_source is
    the platform (it used to be 'social' for all of them) and utm_content the post code."""
    code = post_code(pid)
    def fix(mt):
        u = mt.group(0)
        trail = re.search(r"[.,!?)]+$", u)
        tail = trail.group(0) if trail else ""
        u = u[: len(u) - len(tail)] if tail else u
        base, _, q = u.partition("?")
        parts = [x for x in q.split("&") if x and not x.startswith(("utm_source=", "utm_content="))]
        parts = ["utm_source=" + platform] + parts + (["utm_content=" + code] if code else [])
        return base + "?" + "&".join(parts) + tail
    return re.sub(r"https?://(?:www\.)?golfpriceai\.com[^\s\"'<]*", fix, text or "")


# TikTok cuts (23 Dec 2026, scripts/tiktok_cut.py): TikTok's retention data shows most viewers leave in the first
# second and the long films are rarely finished, so each film also gets a TikTok cut: the hook on screen from frame 0,
# long films cut to about 11s (set-up, then the payoff, end card trimmed) and a seamless loop back to frame 0.
# Instagram and Bluesky keep the full films. The cut is <post id>-tt.mp4 in the same week's release (the workflow
# uploads every social-videos/*.mp4), and the pack hands it to TikTok instead of the full film.
def tiktok_edit(p, src, TT):
    """How a post's TikTok cut is edited (John, 23 Dec 2026): a hand-set edit from data/agents/tiktok-edits.json
    (e.g. the His & Hers cold open then "See how we got here"), The Price Is Wrong at half length (the guesses and the
    answer), Budget or Bougie rebuilt with the two products on the beat. None: the whole story (tiktok_cut.make_cut)."""
    try:
        edits = json.loads(TT.EDITS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        edits = {}
    if p["id"] in edits:
        return edits[p["id"]]
    fmt = p.get("format")
    if fmt == "pwshow":
        return TT.pw_edit(src, VIDEOS / f"{p['id']}-ttfilm.wav")
    pair = ((p.get("src") or {}).get("theme") or {}).get("pair") if isinstance(p.get("src"), dict) else None
    if fmt == "budget" and pair and len(pair) == 2:
        ms = {m["slug"]: m for m in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]}
        a, b = ms.get(pair[0]), ms.get(pair[1])
        if a and b:
            imgs = [fetch_image(model_image(m)) for m in (a, b)]
            bg = ((p.get("src") or {}).get("sc") or {}).get("bg")
            film = VIDEOS / f"{p['id']}-ttfilm.mp4"
            TT.budget_film(src, film, a, b, imgs[0], imgs[1], ROOT / bg if bg else None)
            return {"film": str(film)}
    return None


def plays_whole(p):
    """The Fourball's scenes, Worth It? and You Know The Feeling have their own endings and no logo card, so their TikTok version keeps every
    second (27 Dec 2026: the trim was taking the sign-off, and Worth It?'s verdict)."""
    return bool(p.get("whole")) or p.get("style") == "scene" or p.get("format") in ("worthit", "feeling")


def tiktok_whole_cuts():
    """Mode 'ttwhole': remakes the TikTok version of every coming film that plays whole, from the film in its week's
    release. Only the TikTok versions go back up; the full films aren't touched."""
    import subprocess as _sp
    VIDEOS.mkdir(parents=True, exist_ok=True)
    got = []
    for p in load_plan()["posts"]:
        if not plays_whole(p) or not p.get("video") or p.get("skipped") or p.get("date", "") < str(now().date()):
            continue
        if str(p.get("ttSrc", "")).endswith("-whole"):
            continue
        d = date.fromisoformat(p["date"])
        r = _sp.run(["gh", "release", "download", f"pack-{d - timedelta(days=d.weekday())}", "-p", f"{p['id']}.mp4", "-D", str(VIDEOS), "--clobber", "-R", REPO],
                    capture_output=True, text=True)
        if r.returncode == 0 and (VIDEOS / f"{p['id']}.mp4").exists():
            got.append(p["id"])
        else:
            print("no film in the release for", p["id"], (r.stderr or "")[:120])
    tiktok_cuts_pass()
    for pid in got:
        (VIDEOS / f"{pid}.mp4").unlink(missing_ok=True)
    print("TikTok versions made whole:", len([x for x in got if (VIDEOS / f"{x}-tt.mp4").exists()]), "of", len(got))


def tiktok_cuts_pass():
    import tiktok_cut as TT
    plan = load_plan()
    today = str(now().date())
    changed = False
    for p in plan["posts"]:
        if p.get("date", "") < today or p.get("skipped") or not p.get("video"):
            continue
        src = VIDEOS / f"{p['id']}.mp4"
        if not src.exists():
            continue
        whole = plays_whole(p)
        sig = f"{src.stat().st_size}-v{TT.VERSION}" + ("-whole" if whole else "")  # a new cut version remakes every cut
        dst = VIDEOS / f"{p['id']}-tt.mp4"
        if p.get("ttSrc") == sig and p.get("ttVideo") and dst.exists():
            continue
        try:
            hook_ok = TT.big_text_at_start(src, TT.lead_in(src))
            film = VIDEOS / f"{p['id']}-ttfilm.mp4"
            try:
                hook, edit = p.get("hook") or p.get("headline"), tiktok_edit(p, src, TT)
                if edit and (edit.get("film") or edit.get("hook") is False):
                    hook = None  # the film opens on its own title (no second hook on top)
                info = TT.make_cut(src, dst, hook, kind="sketch" if whole else p.get("format"), edit=edit,
                                   still=True if p.get("style") == "headline" else None, whole=whole)
            finally:
                for f in (film, film.with_suffix(".wav")):
                    if f.exists():
                        os.remove(f)  # never uploaded: only the cut goes to the release
        except Exception as e:
            print("TikTok cut failed, TikTok gets the full film:", p["id"], str(e)[:200])
            continue
        d = date.fromisoformat(p["date"])
        p.update({"ttVideo": f"https://github.com/{REPO}/releases/download/pack-{d - timedelta(days=d.weekday())}/{p['id']}-tt.mp4",
                  "ttSeconds": info["seconds"], "ttLoop": info["loops"], "ttHooked": info["hooked"],
                  "ttHookOnFrame0": info["hookOnFrame0"], "hookAtStart": hook_ok, "ttSrc": sig})
        changed = True
        print(f"TikTok cut: {p['id']} {info['seconds']}s, {'loops' if info['loops'] else 'plays to its own ending'}, hook {'added' if info['hooked'] else 'already on frame 0'}"
              + ("" if info["hookOnFrame0"] else " (no big words found on frame 0: check it)"))
    if changed:
        save_plan(plan)
        write_pack(plan)


def _tiktok_box_with_cut(box):
    """The pack's TikTok box hands TikTok the short looping cut when there is one, and says so."""
    def wrapped(p, *a, **k):
        if not p.get("ttVideo"):
            html = box(p, *a, **k)
            if p.get("video") and p.get("hookAtStart") is False:
                html = (html[:-6] + '<small>⚠ This film has no big words in its first second: add the hook as on-screen text in TikTok.</small></div>') if html.endswith("</div>") and "data-files" in html else html
            return html
        html = box(dict(p, video=p["ttVideo"]), *a, **k)
        note = (f'<small>🎬 TikTok gets its own <b>{p.get("ttSeconds", "")}s cut</b>: hook from the first frame'
                + (", the payoff early" if p.get("ttLoop") and (p.get("ttSeconds") or 0) < 14 else "")
                + (", and it <b>loops</b> back to the start" if p.get("ttLoop") else ", and it plays right to the end")
                + f'. <a href="{p["ttVideo"]}" download>Download the TikTok cut</a> · the full film stays on Instagram.</small>')
        return html[:-6] + note + "</div>" if html.endswith("</div>") and "data-files" in html else html
    return wrapped


tiktok_box = _tiktok_box_with_cut(tiktok_box)


def tiktok_test_html(plan, today):
    """The Christmas TikTok test banner (John, 23 Dec 2026): what to post on TikTok, and what to send back."""
    t = plan.get("tiktokTest") or {}
    if not t or not (t.get("start", "9999") <= str(today) <= t.get("end", "0000")):
        return ""
    return ('<div class="tip" style="background:#e8f5ec;border:2px solid #1f6b3a;padding:12px 14px;border-radius:12px;margin:10px 0">'
            f'<b>🎄 TikTok test, {t["start"][8:]} Dec to {t["end"][8:]} Jan.</b> Post the post marked <b>TikTok today</b> at about 19:00, '
            'using its <b>TikTok cut</b> (the short looping version) and the TikTok caption. Switch on the content disclosure '
            'for #Ad posts and the AI label where the pack says so. One TikTok a day. '
            f'On {t["report"][8:]} Jan, send screenshots of each test post\'s TikTok analytics (views, average watch time, '
            'watched full video, where viewers left), and we compare them with the 15 to 23 Dec posts.</div>')


def tiktok_cuts_upcoming():
    """Mode 'ttcuts' (23 Dec 2026): the Christmas TikTok test. Fetches each coming film from its week's release,
    makes its TikTok cut (tiktok_cuts_pass), and leaves only the cuts in social-videos/ for the upload step, so
    the full films in the releases aren't touched. Also switches on the test banner in the pack."""
    import subprocess as _sp
    plan = load_plan()
    plan["tiktokTest"] = {"start": "2026-12-24", "end": "2027-01-03", "report": "2027-01-04",
                          "baseline": "TikTok posts 15 to 23 Dec, before the cuts"}
    save_plan(plan)
    VIDEOS.mkdir(parents=True, exist_ok=True)
    today = now().date()
    fetched = []
    for p in plan["posts"]:
        if not p.get("video") or p.get("skipped") or p.get("date", "") < str(today) or p.get("date", "") > "2027-01-03":
            continue
        d = date.fromisoformat(p["date"])
        tag = f"pack-{d - timedelta(days=d.weekday())}"
        r = _sp.run(["gh", "release", "download", tag, "-p", f"{p['id']}.mp4", "-D", str(VIDEOS), "--clobber", "-R", REPO],
                    capture_output=True, text=True)
        if r.returncode == 0 and (VIDEOS / f"{p['id']}.mp4").exists():
            fetched.append(p["id"])
        else:
            print("no film in the release yet for", p["id"], (r.stderr or "")[:120])
    tiktok_cuts_pass()
    for pid in fetched:  # only the new cuts go up; the full films stay as they are in the release
        (VIDEOS / f"{pid}.mp4").unlink(missing_ok=True)
    write_pack(load_plan())
    print("TikTok test: cuts made for", len([pid for pid in fetched if (VIDEOS / f"{pid}-tt.mp4").exists()]), "of", len(fetched), "films")


def write_pack(plan):
    import pack_quick  # the copy buttons and the bar
    try:
        import calendar_feed  # John's phone calendar: every post and job
        calendar_feed.build(plan=plan)
    except Exception as e:
        print("calendar feed:", repr(e)[:200])
    today = now().date()
    upcoming = [p for p in plan["posts"] if date.fromisoformat(p["date"]) >= today - timedelta(days=1)
                and not p.get("skipped")]  # a skipped post (e.g. a duplicate) leaves the pack page
    try:
        tr = json.loads(TRENDS.read_text(encoding="utf-8"))
    except Exception:
        tr = {}
    cards = []
    picks = tiktok_picks(upcoming)
    for p in upcoming:
        d = date.fromisoformat(p["date"])
        c = p["captions"]
        blocks = [("Instagram", c["instagram"]), ("TikTok", tiktok_caption(p)), ("YouTube Shorts title", c["youtube"]["title"]),
                  ("YouTube description", c["youtube"]["description"]), ("X", c["x"]),
                  ("Pinterest title", c["pinterest"]["title"]), ("Pinterest description", c["pinterest"]["description"])]
        if c.get("whatsapp"):
            blocks.append(("WhatsApp (send to your group, and Stories with a link sticker)", c["whatsapp"]))
        # each platform's copy carries its own source and the post's code, so sales trace back to the post
        blocks = [(k, tag_links(v, SOURCE_NAMES.get(k.split(" ")[0], "social"), p["id"])) for k, v in blocks]
        done = " · ".join(f"{k} ✓" for k in p.get("posted", {}) if not k.endswith("_id"))
        trend = f" · trend: {esc(p['trend'])}" if p.get("trend") else ""
        first = (f"<video src=\"{slide_video_url(p)}\" poster=\"{p['slides'][0]}\" controls playsinline preload=\"none\"></video>"
                 if p.get("slides") and p.get("slideVideo") else "")
        media = (f"<div class='slides'>" + first + "".join(f"<img src='{u}' alt='Slide {n + 1}' loading='lazy'>" for n, u in enumerate(p["slides"]) if not (first and n == 0)) + "</div>"
                 if p.get("slides") else f"<video src=\"{p['video']}\" poster=\"{p['card']}\" controls playsinline preload=\"none\"></video>")
        cover = p.get("thumb") or p["card"]
        cards.append(f"""<section class="post" id="{p['id']}"><details class="media"><summary><img src="{cover}" alt="" loading="lazy"><span>▶ Watch</span></summary>{media}</details>
<div><p class="when">{DAYS[d.weekday()]} {d.day} {d.strftime('%b')} · {esc(p.get('formatName') or p['theme'])} · {esc(p.get('style', ''))} · for {esc(p.get('objective', 'reach'))}{(' · ' + esc(p['series'])) if p.get('series') else ''}{trend} <span class="done">{done}</span></p>
{('<p class="tip" style="background:#fde8e8">⛔ Held by the Editor, won\'t auto-post: ' + esc(' '.join(p['editor'])) + '</p>') if p.get('editor') else ''}<h2>“{esc(p.get('hook', p['headline']))}”</h2><p class="sub">{esc(p['sub'])}</p>
<p class="dl">{('<a href="' + p['video'] + '">Download video</a> · ') if p.get('video') else ((('<a href="' + slide_video_url(p) + '">Moving slide 1 (video)</a> · ') if p.get('slideVideo') else '') + 'Download slides: ' + ' · '.join(f'<a href="{u}" download>Slide {n + 1}</a>' for n, u in enumerate(p.get('slides') or [])) + ' · ')}<a href="{p.get('thumb') or p['card']}" download>Download thumbnail (cover)</a> · <a href="{p['card']}" download>Download feed image</a></p>
<p class="times"><b>Suggested release times (UK){(" · timing test: the " + ("lunchtime" if p.get("slot") == "12:30" else "evening") + " side") if p.get("slot") and not (load_learning().get("slotTest") or {}).get("winner") else ""}:</b> {' · '.join(f'{esc(k)} <b>{esc(v)}</b>' for k, v in (p.get('times') or suggest_times(p)).items())}</p>
{pack_quick.rows(p['id'], p['date'], blocks, p.get('times') or suggest_times(p), p.get('hook') or p['headline'], not (picks.get(p['date']) and picks[p['date']][0] != p['id']))}
<p class="tip">{('Trending sound (approved for business): <b>' + esc(p['sound']) + '</b>. Search it in the app when you schedule.') if p.get('sound') else ('Slides: post them as a carousel on Instagram, and in photo mode on TikTok (add a sound from the commercial library there).' if p.get('slides') else 'The video has its own music. Adding a trending sound in TikTok? Turn the original audio down there.')}{(' · Rides the trend: ' + esc(', '.join(p['trendingFormats']))) if p.get('trendingFormats') else ''}</p>
{('<p class="tip" style="background:#e8f0fd">🤖 Photo-real AI pictures: Instagram gets the AI label automatically. When you post it by hand, switch on <b>TikTok: AI-generated content</b> and <b>YouTube: altered or synthetic content</b>.</p>') if ai_realistic(p) else ''}{tiktok_box(p, picks.get(p["date"]))}<p class="link">Link: <a href="{p['link']}">{esc(p['link'])}</a></p></div></section>""")
    social = load_social()
    trend_html = ""
    if social:
        fm = sorted((social.get("formats") or {}).items(), key=lambda x: -x[1])
        trend_html += ("<details class='trends' open><summary>Trending right now (UK)</summary><ul>"
                       + (f"<li><b>Hashtags:</b> {esc(' '.join(t['tag'] for t in social.get('hashtags', [])[:15]))}</li>" if social.get("hashtags") else "")
                       + (f"<li><b>Sounds for business:</b> {esc('; '.join(x['title'] + ' – ' + x['artist'] for x in social.get('songs', [])[:8]))}</li>" if social.get("songs") else "")
                       + (f"<li><b>Formats golfers are watching:</b> {esc(', '.join(f'{k} ({v})' for k, v in fm if v)[:300])}</li>" if fm else "")
                       + (f"<li><b>Golf videos doing well:</b> {esc(' | '.join(social.get('golfVideos', [])[:5]))}</li>" if social.get("golfVideos") else "")
                       + (f"<li><b>What the UK is watching:</b> {esc(' | '.join(social.get('watching', [])[:5]))}</li>" if social.get("watching") else "")
                       + (f"<li><b>Golfers are talking about:</b> {esc(' | '.join(social.get('golfTalk', [])[:5]))}</li>" if social.get("golfTalk") else "")
                       + "</ul></details>")
    if tr.get("headlines") or tr.get("tieIns"):
        trend_html += ("<details class='trends'><summary>This week's news and calendar</summary><ul>"
                      + "".join(f"<li><b>Tie-in:</b> {esc(t['hook'])} ({esc(t['match'])})</li>" for t in tr.get("tieIns", []))
                      + "".join(f"<li>{esc(h)}</li>" for h in tr.get("headlines", [])[:8]) + "</ul></details>")
    html = f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Content pack · GolfPrice AI</title>
<style>body{{font:16px system-ui,sans-serif;background:#f4f1ea;color:#14211a;padding:16px;max-width:900px;margin:auto}}
.tt{{background:#111;color:#fff;border-radius:12px;padding:12px 14px;margin:12px 0}}.tt a{{color:#69c9d0}}.tt small{{display:block;color:#bbb;margin-top:8px}}
.tt-row{{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}}.tt button{{background:#fe2c55;color:#fff;border:0;border-radius:999px;padding:10px 14px;font-weight:700;font-size:14px}}
.tt button.tt-done{{background:#2a2a2a;border:1px solid #444}}.tt.posted{{opacity:.6}}.tt.posted .tt-done{{background:#25f4ee;color:#111}}
h1{{font-size:22px}}.post{{display:grid;grid-template-columns:220px 1fr;gap:16px;background:#fff;border-radius:14px;padding:14px;margin:12px 0}}
.post video{{width:100%;border-radius:10px;background:#14211a;aspect-ratio:9/16}}h2{{margin:4px 0;font-size:20px}}.when{{color:#3fae29;font-weight:700;margin:0}}
.sub{{color:#555;margin:2px 0 8px}}.times{{background:#eef7ec;border-radius:10px;padding:8px 10px;font-size:14px;line-height:1.6}}.done{{color:#888;font-weight:400}}details{{margin:6px 0}}summary{{cursor:pointer;font-weight:600}}
textarea{{width:100%;min-height:90px;font:14px system-ui;border-radius:8px;border:1px solid #ccc;padding:8px;box-sizing:border-box}}
button{{background:#14211a;color:#fff;border:0;border-radius:8px;padding:6px 14px;font-weight:600}}.dl,.link,.tip{{font-size:14px}}.link{{overflow-wrap:anywhere}}.tip{{color:#777}}
.trends{{background:#fff;border-radius:14px;padding:10px 14px;margin:10px 0}}.slides{{display:flex;gap:6px;overflow-x:auto}}.slides img{{width:180px;border-radius:8px}}
.media summary{{list-style:none;position:relative}}.media summary::-webkit-details-marker{{display:none}}.media summary img{{width:100%;border-radius:10px;display:block}}
.media summary span{{position:absolute;left:8px;bottom:8px;background:#14211aD9;color:#fff;border-radius:999px;padding:4px 10px;font-size:13px}}.media[open] summary{{display:none}}
.sched{{background:#fff;border-radius:14px;padding:10px 12px;margin:10px 0}}.sched ul{{list-style:none;margin:6px 0 0;padding:0}}.sched li{{border-top:1px solid #eee}}
.sched li a,.sched li.fu,.sched li.mo{{display:grid;grid-template-columns:52px 46px 1fr auto;gap:6px;align-items:center;padding:7px 2px;color:inherit;text-decoration:none;font-size:14px}}
.sched .wk{{border:0;padding:12px 2px 2px;font-weight:700;color:#3fae29;font-size:13px;text-transform:uppercase;letter-spacing:.04em}}
.sched .dt{{font-weight:700}}.sched .tm{{color:#777}}.sched small{{display:block;color:#888;font-size:12px}}.sched .fu{{color:#888}}.sched .mo .ti{{grid-column:2/4;font-weight:700;color:#8a5a00}}
.st{{font-size:12px;font-weight:700;border-radius:999px;padding:2px 8px;white-space:nowrap}}.st.posted{{background:#e6f4e2;color:#2b7a1c}}.st.ok{{background:#e8f0fb;color:#1f4f99}}.st.held{{background:#fde8e8;color:#a32020}}.st.todo{{background:#fff3d6;color:#8a5a00}}
.later{{font-size:13px;color:#555;margin:8px 2px 2px}}
.bar{{position:sticky;top:0;z-index:5;display:flex;align-items:center;justify-content:space-between;gap:10px;background:#f4f1ea;padding:6px 0}}.refresh{{flex:0 0 auto;font:700 15px/1 Inter,-apple-system,sans-serif;background:#3fae29;color:#fff;border:0;border-radius:999px;padding:11px 18px;cursor:pointer}}.refresh:active{{transform:scale(.97)}}
@media(max-width:600px){{body{{padding:8px}}h1{{margin:6px 0}}.intro{{font-size:14px;margin:4px 0}}.post{{display:block;padding:10px;margin:8px 0}}.post::after{{content:"";display:block;clear:both}}
.media{{float:left;width:96px;margin:0 10px 6px 0}}.media[open]{{float:none;width:100%;margin:0 0 8px}}.media[open] video{{max-width:100%}}.media summary span{{font-size:11px;padding:2px 7px;left:4px;bottom:4px}}
.post h2{{font-size:17px}}.when{{font-size:13px}}.sub{{font-size:14px}}.times{{clear:both}}}}
{_padel('CSS')}
{pack_quick.CSS}</style></head><body>
<div class="bar"><h1>Content pack</h1><button class="refresh" type="button" onclick="location.replace(location.pathname+'?r='+Date.now())">&#8635; Refresh</button></div><p class="intro">Updated {_uk_now()} UK time. Ticks, merges and Editor holds rebuild this page within a couple of minutes; tap Refresh to see them. Tick posts in the "Content pack" GitHub issue; ticked posts go to Instagram and Bluesky at their time. <a href="#padel">Jump to the PADEL posts</a>. Download the videos for TikTok, Shorts, X and Pinterest.</p>
{tiktok_test_html(plan, today)}
{schedule_html(plan, today)}
{trend_html}
{''.join(cards) or '<p>No posts planned yet.</p>'}
{_padel('cards', today)}
{news_html()}
{skit_html(today)}
{pack_quick.BAR}
<script>if(innerWidth>700)document.querySelectorAll('details.media').forEach(d=>d.open=true);function copy(b){{const t=b.previousElementSibling;t.select();navigator.clipboard.writeText(t.value);b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1500)}}
/* TikTok from the pack (6 Dec 2026): copy the caption, share the file into the TikTok app, tick it off on this device */
function ttBox(b){{return b.closest('.tt')}}
function ttCopy(b){{navigator.clipboard.writeText(ttBox(b).querySelector('textarea').value).then(()=>{{b.textContent='Caption copied ✓'}})}}
async function ttShare(b){{const box=ttBox(b),urls=box.dataset.files.split(' ');const t=b.textContent;b.textContent='Getting it ready…';
 try{{navigator.clipboard.writeText(box.querySelector('textarea').value).catch(()=>{{}});
  const files=await Promise.all(urls.map(async(u,i)=>{{const r=await fetch(u);if(!r.ok)throw 0;const bl=await r.blob();
   return new File([bl],box.dataset.id+(urls.length>1?'-'+(i+1):'')+(bl.type.includes('video')||u.endsWith('.mp4')?'.mp4':'.jpg'),{{type:bl.type||(u.endsWith('.mp4')?'video/mp4':'image/jpeg')}})}}));
  if(navigator.canShare&&navigator.canShare({{files}})){{await navigator.share({{files}});b.textContent='Shared ✓ (caption is copied, paste it in TikTok)';return}}
  throw 0}}
 catch(e){{if(e&&e.name==='AbortError'){{b.textContent=t;return}}urls.forEach(u=>window.open(u,'_blank'));
  b.textContent='Saved to your phone: open TikTok, tap + and pick it (caption is copied)'}}}}
function ttDone(b){{const id=ttBox(b).dataset.id;try{{localStorage.setItem('tt-'+id,'1')}}catch(e){{}}ttMark(ttBox(b))}}
function ttMark(box){{box.classList.add('posted');box.querySelector('.tt-done').textContent='Posted on TikTok ✓'}}
document.querySelectorAll('.tt').forEach(box=>{{try{{if(localStorage.getItem('tt-'+box.dataset.id))ttMark(box)}}catch(e){{}}}})
{_padel('JS')}
{pack_quick.JS}</script>
</body></html>"""
    PACK.parent.mkdir(parents=True, exist_ok=True)
    PACK.write_text(html, encoding="utf-8")


def _has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return "audio" in (r.stdout or "")


def _episode_script(ep, dur):
    """The episode's script again, for placing its sound effects; picks the version (with or without the
    optional cutaway) whose length matches the video that was made."""
    import agent_brush as BR
    q = next((x for x in S.bank().get("sequences", []) if (x.get("cover") or {}).get("ep") == ep), None)
    if not q:
        return {}
    full = dict(q, outro=True)
    trimmed = dict(full, shots=[sh for sh in q.get("shots", []) if not sh.get("optional")])
    return min((full, trimmed), key=lambda s: abs(BR.seq_duration(s) - dur))


def add_sound_to_week(redo=False):
    """Videos already in this week's pack that were made silent get the soundtrack (scripts/agent_audio.py).
    Only posts not yet posted; the workflow re-uploads them to the week's release afterwards."""
    plan = load_plan()
    today = now().date()
    VIDEOS.mkdir(parents=True, exist_ok=True)
    for p in plan["posts"]:
        if not p.get("video") or p.get("style") in ("carousel", "prebuilt") or p.get("posted", {}).get("instagram"):
            continue
        if date.fromisoformat(p["date"]) < today:
            continue
        d = date.fromisoformat(p["date"]); monday = d - timedelta(days=d.weekday())
        path = VIDEOS / f"{p['id']}.mp4"
        r = subprocess.run(["gh", "release", "download", f"pack-{monday}", "-R", REPO, "-p", path.name, "-D", str(VIDEOS), "--clobber"],
                           capture_output=True, text=True)
        if r.returncode or not path.exists():
            print("couldn't fetch", path.name, (r.stderr or "")[:200]); continue
        if _has_audio(path) and not redo:
            print("already has sound:", path.name); path.unlink(); continue
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                   capture_output=True, text=True).stdout or 0)
        script = _episode_script(p.get("ep"), dur) if p.get("style") == "sequence" else {}
        V.add_sound(p.get("style"), script, dur, path)
        print("sound added:", path.name, "(" + ("ok" if _has_audio(path) else "still silent") + ")")


def remake_guess():
    """Remakes the unposted "Higher or lower" videos already in the plan with the new reveal (John, 23 Nov 2026):
    the guess above today's price, "UNDER!" in green. Updates their captions' guess figure to match; the
    workflow re-uploads the videos to the week's pack."""
    plan = load_plan()
    by_name = {m["name"]: m for m in models()}
    VIDEOS.mkdir(parents=True, exist_ok=True)
    for p in plan["posts"]:
        if p.get("style") != "guess" or p.get("posted", {}).get("instagram") or p["date"] < str(now().date()):
            continue
        m = by_name.get(p.get("sub"))
        if not m:
            print("model not found for", p["id"], p.get("sub")); continue
        price = float(m["minPrice"])
        line = max(5, round(price * random.Random(m["slug"]).choice([1.15, 1.2, 1.3]) / 5) * 5)
        old = re.search(r"over or under (£[\d,]+(?:\.\d\d)?)", json.dumps(p["captions"], ensure_ascii=False))
        sc = {"name": m["name"], "price": price, "line": line, "hook": p["hook"]}
        V.render("guess", sc, p.get("palette", "clubhouse"), VIDEOS / f"{p['id']}.mp4", img=fetch_image(model_image(m)))
        if old:
            new = money(line)
            for k, v in p["captions"].items():
                if isinstance(v, str):
                    p["captions"][k] = v.replace(old.group(1), new)
                elif isinstance(v, dict):
                    p["captions"][k] = {kk: vv.replace(old.group(1), new) if isinstance(vv, str) else vv for kk, vv in v.items()}
        print("remade:", p["id"], m["name"], money(price), "guess", money(line))
    # price moments: rebuilt with today's price; dropped if it's no longer the lowest we've tracked
    by_slug = {m["slug"]: m for m in models()}
    L = load_learning()
    for n, p in enumerate(plan["posts"]):
        if p.get("theme") != "Moment" or p.get("posted", {}).get("instagram") or p["date"] < str(now().date()):
            continue
        m = by_slug.get(p.get("link", "").rstrip("/").split("/")[-1])
        if not m or money(m["minPrice"]) != p.get("headline"):
            print("moment no longer true, dropped:", p["id"]); plan["posts"][n] = {**p, "date": "2000-01-01", "dropped": True}; continue
        img = next((d.get("image") for d in (load("home-deals.json") or {}).get("deals", []) if d.get("slug") == m["slug"]), None) or model_image(m)
        new = moment_post(date.fromisoformat(p["date"]), m, img, p["id"], L, slot=p.get("slot"))
        plan["posts"][n] = {**new, "posted": p.get("posted", {})}
        print("remade moment:", p["id"], m["name"], new["hook"])
    save_learning(L)
    # tips carousels: rebuilt from the bank, so they pick up products on the slides and the warming colours
    for p in plan["posts"]:
        if p.get("style") != "carousel" or p.get("theme") != "Tips carousel" or p.get("posted", {}).get("instagram") or p["date"] < str(now().date()):
            continue
        item = next((c for c in S.bank().get("carousels", []) if S.strip_marks(c["title"]) == p.get("headline")), None)
        if not item or not (item.get("warmth") or any(len(sl) > 2 for sl in item.get("slides", []))):
            continue
        theme = S._carousel_theme(item, "tips", {"linesUsed": {}, "photosUsed": []}, random.Random(p["id"]))
        sc = theme["styles"]["carousel"]
        new = build_post(date.fromisoformat(p["date"]), theme, "carousel", sc, "brand", p["id"], None, load_social())
        for k in ("slides", "card", "thumb", "captions", "hasPrices", "ad", "editor", "quality", "link", "sub"):
            if k in new:
                p[k] = new[k]
        p["times"] = suggest_times(p)
        print("remade carousel:", p["id"], [sl.get("product", {}).get("name") for sl in sc["slides"] if sl.get("product")])
    save_plan(plan)
    write_pack(plan)


def add_film():
    """Mode 'addfilm' (11 Dec 2026): puts a finished film from data/content-queue.json into a week that's already
    planned. A queue entry with "pid", "slot" and optional "replaces" (a planned post it takes the place of; that post
    is skipped, not moved, because its prices would be stale by another day). The film gets its own tick box."""
    plan, social = load_plan(), load_social()
    have = {p["id"] for p in plan["posts"]}
    qf = OUT.parent / "content-queue.json"
    queue = json.loads(qf.read_text(encoding="utf-8"))
    for q in queue["posts"]:
        if q.get("status", "queued") != "queued" or q.get("style") not in ("prebuilt", "cast", "shelf") or not q.get("pid") or q["pid"] in have:
            continue
        day = date.fromisoformat(q["date"])
        if day < now().date():
            continue
        if q["style"] == "shelf":  # a carousel of today's products: it saves itself into the plan
            save_plan(plan)
            try:
                carousel_shelf(q["pid"], q)
                q["status"] = "used"
            except Exception as e:
                print("couldn't build", q["pid"], repr(e)[:200])
            plan = load_plan()
            continue
        post = queued_post(q, day, q["pid"], social)
        if not post:
            print("couldn't build", q["pid"]); continue
        post["slot"] = q.get("slot") or post.get("slot")
        if q.get("whole"):  # a film with its own ending: the TikTok version keeps every second, at its own speed
            post["whole"] = True
        post["times"] = suggest_times(post)
        for p in plan["posts"]:
            if p["id"] == q.get("replaces") and not (p.get("posted") or {}).get("instagram"):
                p["skipped"] = f"replaced by {q['pid']} ({q.get('trend')}), John's choice"
        plan["posts"].append(post)
        q["status"] = "used"
        print("added", q["pid"], "at", post["slot"], "| replaces", q.get("replaces"))
    plan["posts"].sort(key=lambda p: (p["date"], p.get("slot") or ""))
    save_plan(plan)
    write_pack(plan)
    qf.write_text(json.dumps(queue, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        ensure_tick_boxes(plan)
    except Exception as e:
        print("tick boxes:", e)


def poster_card(cover, out):
    """A 4:5 feed card showing a whole 9:16 poster (The Team, 13 Dec 2026: the crop cut off the ball and bag): the poster
    at full height in the middle, on a dark blurred copy of itself."""
    from PIL import Image as _I, ImageDraw as _D, ImageEnhance as _E, ImageFilter as _F
    src = _I.open(cover).convert("RGB")
    W_, H_ = 1080, 1350
    bh = int(W_ * src.height / src.width)
    bg = src.resize((W_, bh)).crop((0, (bh - H_) // 2, W_, (bh - H_) // 2 + H_))
    bg = _E.Brightness(bg.filter(_F.GaussianBlur(30))).enhance(0.45).convert("RGBA")
    w = int(src.width * H_ / src.height)
    sh = _I.new("RGBA", (w + 80, H_), (0, 0, 0, 0))
    _D.Draw(sh).rectangle((40, 0, w + 40, H_), fill=(0, 0, 0, 170))
    bg.alpha_composite(sh.filter(_F.GaussianBlur(24)), ((W_ - w) // 2 - 40, 0))
    bg = bg.convert("RGB")
    bg.paste(src.resize((w, H_), _I.LANCZOS), ((W_ - w) // 2, 0))
    bg.save(out, quality=90)


def reupload_films():
    """Mode 'reupload' (13 Dec 2026): a finished film was remade after it was queued (the Christmas special got its
    climax-first opening). Copies every coming, unposted prebuilt film into social-videos/ so the workflow's upload
    step replaces the copy in that week's release."""
    import shutil
    VIDEOS.mkdir(parents=True, exist_ok=True)
    for p in load_plan().get("posts", []):
        f = ((p.get("src") or {}).get("sc") or {}).get("file")
        if p.get("style") != "prebuilt" or not f or (p.get("posted") or {}).get("instagram"):
            continue
        if date.fromisoformat(p["date"]) < now().date() or not (ROOT / f).exists():
            continue
        shutil.copy(ROOT / f, VIDEOS / f"{p['id']}.mp4")
        print("re-uploading", p["id"], "from", f)


def team_film():
    """'The Team' hero film (John, 11 Dec 2026): records six site features on the live site (tracker, historian,
    truth-teller, watcher, scout, captain) and makes each a smooth 1080x1920 clip for OpenMontage. The clips go to
    the 'team-film' release (download from there into OpenMontage\\GolfPrice\\Hero-Films\\The-Team\\footage);
    a contact sheet goes to assets/social/feature/team-film/ so John can see them on the site's pack."""
    import shutil
    from pathlib import Path
    subprocess.run(["npm", "install", "--no-save", "--silent", "puppeteer-core@23"], check=True)
    env = dict(os.environ, CHROME_PATH=shutil.which("google-chrome") or shutil.which("chromium") or "/usr/bin/google-chrome")
    subprocess.run(["node", "scripts/social_team_film_rec.mjs", "/tmp/teamrec"], check=True, env=env)
    subprocess.run([sys.executable, "scripts/social_team_film.py", "/tmp/teamrec", "/tmp/teamclips", "4"], check=True)
    out = ROOT / "assets" / "social" / "feature" / "team-film"
    out.mkdir(parents=True, exist_ok=True)
    clips = sorted(Path("/tmp/teamclips").glob("hero-*.mp4"))
    for c in clips:
        shutil.copy(c.with_suffix(".jpg"), out / c.with_suffix(".jpg").name)
    if clips:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + sum((["-i", str(c.with_suffix(".jpg"))] for c in clips), [])
                       + ["-filter_complex", f"hstack=inputs={len(clips)},scale=-1:640", str(out / "contact-sheet.jpg")], check=True)
        tag = "team-film"
        if subprocess.run(["gh", "release", "view", tag, "-R", REPO], capture_output=True).returncode:
            subprocess.run(["gh", "release", "create", tag, "-R", REPO, "--title", "The Team: hero film footage",
                            "--notes", "Real screen footage of six GolfPrice AI features for the 'The Team' trailer. See .github/handoff/THE-TEAM-FILM.txt.",
                            "--latest=false"], check=True)
        subprocess.run(["gh", "release", "upload", tag, "-R", REPO, "--clobber"] + [str(c) for c in clips], check=True)
    shutil.copy("/tmp/teamrec/meta.json", out / "meta.json")
    print("team film footage:", [c.name for c in clips])


def bag_film():
    """Build Your Bag beat film (John, 4 Dec 2026): records the picks on the live site and cuts them to the
    original track's beats. Writes assets/social/launch/bag-builder.mp4 and its cover
    (v2, 1 Jan 2027: real products by name, because that's what people search for; the prices carry their date)."""
    import shutil
    track_mp4 = "/tmp/bagfilm-src.mp4"  # the original pack has expired: the same track, from the first film
    shutil.copy(ROOT / "assets/social/feature/build-your-bag-beat.mp4", track_mp4)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", track_mp4, "-vn", "-ac", "2", "-ar", "44100", "/tmp/bagfilm-track.wav"], check=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "librosa"], check=True)
    subprocess.run(["npm", "install", "--no-save", "--silent", "puppeteer-core@23"], check=True)
    env = dict(os.environ, CHROME_PATH=shutil.which("google-chrome") or shutil.which("chromium") or "/usr/bin/google-chrome")
    subprocess.run(["node", "scripts/social_bag_film_rec.mjs", "https://golfpriceai.com/build-your-bag.html", "/tmp/bagrec"], check=True, env=env)
    out = ROOT / "assets" / "social" / "launch"
    subprocess.run([sys.executable, "scripts/social_bag_film.py", "/tmp/bagrec", "/tmp/bagfilm-track.wav", str(out / "bag-builder.mp4")], check=True)
    shutil.copy("/tmp/bagrec/meta.json", ROOT / "assets/social/feature/bag-builder.json")


def his_hers_test():
    """Mode 'hhtest': renders one His & Hers episode (HH_EP, default 4) with the commentator voice to
    assets/social/heist/tests/, so John can hear it before it's scheduled (4 Dec 2026)."""
    import agent_heist as HH
    ep = int(os.environ.get("HH_EP") or 4)
    out = ROOT / "assets" / "social" / "heist" / "tests" / f"ep{ep:02d}-voice.mp4"
    HH.render(ep, HH.voice_setting(), out)


def budget_bougie_films():
    """Mode 'bb': (re)makes every coming Budget or Bougie? post as a face-off film (scripts/budget_bougie.py) from
    today's prices, and rewrites its captions to match (17 Dec 2026: the still-photo version was weak). Re-run on the
    day if prices may have moved."""
    import budget_bougie as BB
    plan = load_plan()
    today = str(now().date())
    for p in plan["posts"]:
        th = (p.get("src") or {}).get("theme") or {}
        if p["date"] < today or th.get("format") != "budget" or not th.get("pair"):
            continue
        A, B = BB.main(p["id"], *th["pair"], fetch=fetch_image, model_image=model_image)
        def said(F):
            return "the lowest price we've tracked" if F["note"].startswith("THE LOWEST") else F["note"].lower().replace("we tracked it at", "we tracked it at").replace(" on ", " on ", 1)
        a, b = f"{A['name']}: {BB.money(A['price'])}", f"{B['name']}: {BB.money(B['price'])}"
        body = (f"Budget or bougie? 🎄 The {A['name']} is {BB.money(A['price'])}, {said(A)}. The {B['name']} is {BB.money(B['price'])} "
                f"({said(B)}). Which one's under your tree? Comment 1 or 2.")
        link = SITE + f"/prices/{A['slug']}/"
        p["captions"] = {
            "instagram": f"#Ad {body} Link in bio.\n\n#BudgetOrBougie #golf #golfuk #golfdeals #golfgear #golfchristmas",
            "tiktok": f"#Ad {body} #BudgetOrBougie #golftok #golf #golfuk #golfchristmas",
            "youtube": {"title": f"Budget or bougie? {BB.money(A['price'])} v {BB.money(B['price'])} driver 🎄 #Ad #golf #shorts",
                        "description": f"#Ad {body}\n{link}\n#golf #golfuk #shorts"},
            "x": f"#Ad Budget or bougie? 🎄\n{a}\n{b}\nWhich one's under your tree? 1 or 2",
            "pinterest": {"title": f"Budget or bougie? {BB.money(A['price'])} v {BB.money(B['price'])}: which driver?", "description": f"#Ad {body}", "link": link},
            "bluesky": f"#Ad Budget or bougie? 🎄\n{a}\n{b}\nWhich one's under your tree? 1 or 2",
        }
        p["style"], p["link"] = "prebuilt", link
        p.pop("quality", None)
        print("budget or bougie film:", p["id"])
    save_plan(plan)


def price_story_films(only=None):
    """Mode 'ps': (re)makes every coming post that has a price-story film (scripts/price_story.py) from today's
    prices: theme "film": {"mode": "drop", "slug": ...} or {"mode": "check"}; captions rewritten to match (17 Dec 2026).
    only: just these post ids (mode "ps:<id>[,<id>]")."""
    import price_story as PS
    plan = load_plan()
    today = str(now().date())
    for p in plan["posts"]:
        th = (p.get("src") or {}).get("theme") or {}
        film = th.get("film")
        if p["date"] < today or not film or film.get("kind", "pricestory") != "pricestory" or (only and p["id"] not in only):
            continue
        f = PS.main(p["id"], film["mode"], film.get("slug"), fetch=fetch_image, model_image=model_image)
        m = lambda v: f"£{v:,.2f}".replace(".00", "")
        link = SITE + f"/prices/{f['slug']}/"
        if film["mode"] == "drop":
            fall = f["high"] - f["price"]
            low = f"the lowest in {f['days']} days of tracking" if f["low"] else f"{m(fall)} under the price it held longest"
            body = (f"{m(fall)} cheaper, for real ⛳ We tracked the {f['name']} at {m(f['high'])} longer than any other price above today's. Now it's {m(f['price'])}: {low}. "
                    "No made-up 'was' prices, just its own price history.")
            tags, yt = "#golfdeals #golf #golfuk #golfgear #pricedrop", f"{m(fall)} cheaper, for real: {f['name']} #Ad #golf #shorts"
            ad = "#Ad "
        else:
            body = ("50% off. Off what? 🤔 How we check a deal: we ignore 'was' prices, check every UK price every 6 hours, and judge today's price "
                    f"against the product's own history. Like the {f['name']}: {m(f['price'])} today, {f['verdict'][0].lower() + f['verdict'][1:].rstrip('.') if f['verdict'] else 'tracked daily'}.")
            tags, yt = "#golfdeals #golf #golfuk #golftips", "50% off. Off what? How we check every golf price #Ad #golf #shorts"
            ad = "#Ad "
        p["captions"] = {
            "instagram": f"{ad}{body} Link in bio.\n\n{tags}",
            "tiktok": f"{ad}{body} {tags} #golftok",
            "youtube": {"title": yt, "description": f"{ad}{body}\n{link}\n#golf #golfuk #shorts"},
            "x": f"{ad}{body}"[:270],
            "pinterest": {"title": yt.split(" #")[0], "description": f"{ad}{body}", "link": link},
            "bluesky": f"{ad}{body}"[:290],
        }
        if film["mode"] == "drop":  # 1 Jan 2027: the board still said "£200 cheaper" after the price had moved
            p["hook"], p["headline"], p["sub"] = f"{m(fall)} cheaper, for real", f"{m(fall)} cheaper", f["name"]
        p["style"], p["link"] = "prebuilt", link
        p["ad"] = p["hasPrices"] = True  # it quotes a price, so the price guard watches it (25 Dec 2026)
        p.pop("quality", None)
        print("price story film:", p["id"])
    save_plan(plan)


COMMUNITY_CAPTIONS = {
    "castcall": ("Every four-ball has a Big Dave ⛳ Buys the round, loses the ball. Who's yours? Tag them. They'll never know.", "#TheFourball #golf #golfuk #golfhumour #golfbanter"),
    "weather": ("The golfer's weather scale ⛳ Drizzle, sideways rain, frost, hail, snow. What's the worst you've still played in? Comment 1 to 5. Winners only.", "#golf #golfuk #wintergolf #golfhumour #golflife"),
}


def community_films():
    """Mode 'cf': (re)makes every coming community-question post that has a community film (scripts/community_film.py):
    theme "film": {"kind": "community", "mode": "castcall" | "weather"} (17 Dec 2026)."""
    import community_film as CF
    plan = load_plan()
    today = str(now().date())
    for p in plan["posts"]:
        film = ((p.get("src") or {}).get("theme") or {}).get("film") or {}
        if p["date"] < today or film.get("kind") != "community":
            continue
        CF.main(p["id"], film["mode"])
        body, tags = COMMUNITY_CAPTIONS[film["mode"]]
        p["captions"] = {"instagram": f"{body}\n\n{tags}", "tiktok": f"{body} {tags} #golftok",
                         "youtube": {"title": f"{p.get('hook') or p.get('headline')} #golf #shorts", "description": f"{body}\n{SITE}/\n{tags} #shorts"},
                         "x": body, "pinterest": {"title": p.get("hook") or p.get("headline"), "description": body, "link": SITE + "/"}, "bluesky": body}
        p["style"] = "prebuilt"
        p.pop("quality", None)
        print("community film:", p["id"])
    save_plan(plan)


def ask_editor_again(ids):
    """Held posts that have been remade join the queue for the Editor's second look. He releases one himself if it passes."""
    held = json.loads((OUT / "editor-holds.json").read_text(encoding="utf-8")).get("posts", [])
    ids = [i for i in ids if i in held]
    if not ids:
        return ids
    f = OUT / "editor-fixes.json"
    log = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    q = log.setdefault("awaitingReview", [])
    for i in ids:
        if i not in q:
            q.append(i)
            log.setdefault("posts", {}).setdefault(i, {"rounds": 0, "history": []}).setdefault("history", []).append(
                {"date": str(now().date()), "result": "remade, waiting for the Editor"})
    f.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    r = OUT / "editor-review.json"
    if r.exists():  # forget the last review's fingerprint so his next run looks again
        d = json.loads(r.read_text(encoding="utf-8"))
        d.pop("postsHash", None)
        r.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("asked the Editor to look again at", ids)
    return ids


def hh_render(pid):
    """Mode 'hhrender:<post id>': re-renders one His & Hers post's video, cover and card from its episode as the
    episode now stands (e.g. a new on-screen 'label': John, 18 Dec 2026, EP5 and EP6 swapped to follow air dates)."""
    import shutil
    import agent_heist as HH
    from PIL import Image as _I
    plan = load_plan()
    p = next(x for x in plan["posts"] if x["id"] == pid)
    for d_ in (VIDEOS, THUMBS, CARDS):
        d_.mkdir(parents=True, exist_ok=True)
    out = HH.render(p["hisHersEp"], HH.voice_setting(), VIDEOS / f"{pid}.mp4")
    if out.with_suffix(".jpg").exists():
        shutil.move(str(out.with_suffix(".jpg")), THUMBS / f"{pid}.jpg")
        _I.open(THUMBS / f"{pid}.jpg").convert("RGB").crop((0, 285, 1080, 1635)).save(CARDS / f"{pid}.jpg", quality=88)
    try:  # a held post that's been re-rendered waits for the Editor's second look (20 Dec 2026)
        held = json.loads((OUT / "editor-holds.json").read_text(encoding="utf-8")).get("posts", [])
        if pid in held:
            f = OUT / "editor-fixes.json"
            log = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"posts": {}}
            if pid not in log.setdefault("awaitingReview", []):
                log["awaitingReview"].append(pid)
            log.setdefault("posts", {}).setdefault(pid, {"rounds": 0, "history": []}).setdefault("history", []).append(
                {"date": str(now().date()), "result": "re-rendered inside the safe zone, waiting for the Editor"})
            f.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    except Exception as e:
        print("couldn't queue the re-review:", e)
    print("re-rendered:", pid)


FOURBALL_CAST = [  # 'Which four-ball member are you?' (John, 19 Dec 2026): banter, never bullying
    {"short": "Gaz", "name": "Gaz", "title": "The Kit Addict", "line": "New driver every season. Same slice.",
     "photo": "gaz-01-unbox.jpg", "type": "driver"},
    {"short": "Big Dave", "name": "Big Dave", "title": "The Scorekeeper", "line": "Loses six balls. Writes down \"about 90\".",
     "photo": "dave-09-card.jpg", "type": "ball", "must": r"ad333|supersoft|tour-response|soft-feel"},  # boxes that stand out
    {"short": "Phil", "name": "Phil", "title": "The Know-It-All", "line": "Knows the yardage. Wrong, but very confidently.",
     "photo": "phil-09-actually.jpg", "type": "rangefinder"},
    {"short": "Kev", "name": "Kev", "title": "The Wind-Up Merchant", "line": "Wears a GPS watch just to tell you how short you were.",
     "photo": "kev-01-stifled.jpg", "type": "gps-watch"},
    {"short": "Steady Steve", "name": "Steady Steve", "title": "The Steady One", "line": "Fairway. Green. Two putts. Flask at the turn.",
     "photo": "steve-07-tea.jpg", "type": "hybrid"},
]


def carousel_pick(kind, used=(), max_price=None, must=None):
    """A real product for a carousel slide: sold by 2+ UK retailers, passes the price gate, has a photo, at or near
    its lowest tracked price (a 'good' verdict first), never a single club or pre-owned."""
    cands = []
    for m in models():
        if m.get("type") != kind or m["slug"] in used or SKIP_MODEL.search(m["slug"]) or m.get("preowned"):
            continue
        if re.search(r"\b(reva|lady|ladies|women|womens|womans)\b", m["slug"].replace("-", " ")):  # men's kit leads (John)
            continue
        if len(m.get("retailers") or {}) < 2 or not (m.get("gate") or {}).get("passes") or not m.get("minPrice"):
            continue
        if (max_price and float(m["minPrice"]) > max_price) or (must and not re.search(must, m["slug"])):
            continue
        img = model_image(m)
        if not img:
            continue
        lab = (m.get("verdict") or {}).get("label")
        cands.append(((lab != "good", lab == "wait", -len(m["retailers"]), float(m["minPrice"])), m, img))
    cands.sort(key=lambda c: c[0])
    return cands[0][1:] if cands else (None, None)


def short_name(m):
    n = re.sub(r"\b(Golf|Laser)\b", "", m["name"])
    n = re.sub(r"\b(\w+)( \1\b)+", r"\1", re.sub(r"\s+", " ", n)).strip()  # 'Stand Bag Bag' -> 'Stand Bag'
    return (n[:40] + "…") if len(n) > 41 else n


def cutout_file(src, out):
    import agent_cards as AC
    im = fetch_image(src)
    if im is None:
        return None
    AC.cutout(im).save(out)
    return out


def photo_file(src, out):
    """The retailer's own product photo, trimmed of its white margin, for a white card (John, 20 Dec 2026: a
    cut-out of a white box, the Wilson balls, lost its middle and its shading; on a white card the original is whole)."""
    from PIL import Image, ImageChops
    im = fetch_image(src)
    if im is None:
        return None
    im = im.convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).point(lambda v: 255 if v > 12 else 0).getbbox()
    if box:
        pad = int(max(im.size) * 0.03)
        im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))
    im.save(out)
    return out


def carousel_fourball(pid):
    """Mode 'cpro:<post id>' for a Fourball carousel: 'Which four-ball member are you?' on the clubhouse
    noticeboard (scripts/carousel_pro.py), 9 slides, each member with the real kit in his bag at today's price."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    plan = load_plan()
    post = next(x for x in plan["posts"] if x["id"] == pid)
    td = Path(tempfile.mkdtemp())
    cast, used = [], set()
    for c in FOURBALL_CAST:
        m, img = carousel_pick(c["type"], used, must=c.get("must"))
        c = dict(c, photo=str(ROOT / "assets" / "social" / "library" / c["photo"]))
        if m:
            used.add(m["slug"])
            c["product"] = {"name": short_name(m), "price": float(m["minPrice"]), "slug": m["slug"],
                            "img": cutout_file(img, td / f"{m['slug']}.png")}
        cast.append(c)
    shot = CP.phone_shot(SITE + "/fourball/", td / "tool.png")
    CARDS.mkdir(parents=True, exist_ok=True)
    paths = CP.fourball(cast, shot, CARDS, pid)
    slides = [f"/social/cards/{p.name}" for p in paths]
    ig = ("#Ad Every four-ball has these five. Which one are you? Comment your number, then tag your four-ball \U0001F447\n\n"
          "Each one's kit is at today's lowest UK price we track, compared across multiple UK retailers. "
          "Want price drops for your group's kit? Fourball Alerts: golfpriceai.com/fourball")
    tags = "#golf #golfuk #golfbanter #fourball #golfmates #golfhumour"
    post.update({"theme": "Fourball carousel", "style": "carousel", "format": "carousel", "formatName": "Noticeboard carousel",
                 "carouselStyle": "noticeboard", "objective": "shares", "series": "The Fourball",
                 "hook": "Every four-ball has these five", "headline": "Which four-ball member are you?",
                 "sub": "Comment your number", "link": SITE + "/fourball/?utm_source=social&utm_medium=carousel&utm_campaign=fourball-files",
                 "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)), "card": slides[0], "thumb": slides[0], "video": None, "posted": {}, "hasPrices": True,
                 "products": [c["product"]["slug"] for c in cast if c.get("product")],
                 "captions": {"instagram": f"{ig}\n\n{tags}",
                              "tiktok": f"#Ad Every four-ball has these five. Which one are you? Comment your number. {tags} #golftok",
                              "youtube": {"title": "Which four-ball member are you? #golf #shorts",
                                          "description": ig + "\n" + SITE + "/fourball/\n#golf #golfuk #shorts"},
                              "x": "#Ad Every four-ball has these five. Which one are you? Comment your number.",
                              "pinterest": {"title": "Which four-ball member are you?", "description": ig[:480], "link": SITE + "/fourball/"},
                              "bluesky": "#Ad Every four-ball has these five. Which one are you? Comment your number."}})
    post.pop("movedFrom", None)
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides;", ", ".join(f"{c['name']}: {c['product']['name']} £{c['product']['price']}" for c in cast if c.get("product")))


BUDGET_HOLES = [  # 'What £150 buys' (29 Dec 2026): one hole per way to spend Christmas golf money
    ("Rangefinder", "rangefinder", r"laser", "Never pace out a yardage again."),  # 'laser': one shop lists a GPS watch as a rangefinder
    ("GPS watch", "gps-watch", None, "Front, middle and back of every green, on your wrist."),
    ("Hybrid", "hybrid", None, "The club that finally replaces your 4-iron."),
    ("Putter", "putter", None, "Fewer three-putts. Fewer excuses."),
    ("Stand bag", "bag", r"stand", "Lighter on the back for winter walks."),
    ("Tour balls", "ball", r"pro-v1|tp5|chrome|z-star|tour-b", "A dozen proper balls. Try not to find the lake."),
]


PAYDAY_HOLES = [  # 'What £100 buys' for January payday (28 Jan 2027)
    ("Putter", "putter", None, "Nothing knocks shots off like holing out."),
    ("Wedge", "wedge", r"^(?!.*chipper)", "Fresh grooves. Fewer thinned ones."),
    ("Hybrid", "hybrid", None, "Retire the 4-iron. It won\u2019t mind."),
    ("Tour balls", "ball", r"pro-v1|tp5|chrome-tour|z-star|tour-b", "A dozen of the good ones."),
    ("Easy-to-spot balls", "ball", r"stripe|truvis|pix|trtl|360", "Find it first. Every time."),
]


def carousel_budget(pid, date=None, slot="19:30", budget=150):
    """Mode 'cpro:<post id>' for a budget carousel: 'What £150 buys' on the scorecard (scripts/carousel_pro.py),
    one hole per buy at today's lowest UK price, what's left of the budget, the full card, the tool, save/send.
    Makes the post if the plan hasn't got it yet."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    plan = load_plan()
    post = next((x for x in plan["posts"] if x["id"] == pid), None)
    if post is None:
        post = {"id": pid, "date": date or pid[:10], "slot": slot, "palette": "brand", "trend": None, "sound": None,
                "trendingFormats": [], "posted": {}, "quality": [], "ep": None,
                "times": {"Instagram": f"{slot} (posts itself once ticked)", "TikTok": slot, "YouTube Shorts": slot,
                          "X": "09:30", "Bluesky": f"{slot} (posts itself once ticked)", "Pinterest": "20:30"}, "planned": str(now().date())}
        plan["posts"].append(post)
        plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    td = Path(tempfile.mkdtemp())
    holes, used, payday = [], set(), pid.endswith("-payday")
    budget = 100 if payday else budget
    asks = "Just been paid?" if payday else "Got golf money for Christmas?"
    for kit, kind, must, line in PAYDAY_HOLES if payday else BUDGET_HOLES:
        m, img = carousel_pick(kind, used, max_price=budget, must=must)
        if not m:
            continue
        used.add(m["slug"])
        holes.append({"kit": kit, "name": short_name(m), "price": float(m["minPrice"]), "slug": m["slug"], "line": line,
                      "img": (photo_file if payday else cutout_file)(img, td / f"{m['slug']}.png")})
    shot = CP.phone_shot(SITE + "/build-your-bag.html", td / "tool.png")
    spec = {"kicker": asks.upper(), "whiteCards": payday, "save": "Save this for payday." if payday else None, "send": "Send it to the mate who\u2019s already spent it." if payday else None, "title": f"WHAT £{budget} BUYS", "sub": f"{len(holes)} ways to spend it. Keep score",
            "budget": budget, "bg": str(ROOT / "assets" / "social" / "library" / "bg-fairway-green.jpg"), "holes": holes,
            "url": "golfpriceai.com/build-your-bag",
            "tool": {"shot": shot, "name": "Assemble Your Arsenal", "line": "Build your bag from real UK prices, with a running total."}}
    CARDS.mkdir(parents=True, exist_ok=True)
    paths = CP.scorecard(spec, CARDS, pid)
    slides = [f"/social/cards/{p.name}" for p in paths]
    ig = (f"#Ad {asks} Here's what £{budget} buys, {len(holes)} ways. Which hole are you playing? Comment the number \u26f3\n\n"
          "Every price is today's lowest UK price we track, compared across multiple UK retailers. "
          "Build your own bag with a running total: golfpriceai.com/build-your-bag")
    tags = "#golf #golfuk #golfdeals #golfgear " + ("#payday" if payday else "#golfchristmas #giftcard")
    link = SITE + "/build-your-bag.html?utm_source=social&utm_medium=carousel&utm_campaign=" + f"what-{budget}-buys"
    post.update({"theme": "Budget carousel", "style": "carousel", "format": "carousel", "formatName": "Scorecard carousel",
                 "carouselStyle": "scorecard", "objective": "saves", "series": None,
                 "hook": f"What £{budget} buys", "headline": f"{asks} What £{budget} buys",
                 "sub": "Keep score", "link": link, "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)), "card": slides[0], "thumb": slides[0], "video": None,
                 "posted": {}, "hasPrices": True, "products": [h["slug"] for h in holes],
                 "captions": {"instagram": f"{ig}\n\n{tags}",
                              "tiktok": f"#Ad {asks} What £{budget} buys, {len(holes)} ways. Which hole are you playing? {tags} #golftok",
                              "youtube": {"title": f"What £{budget} buys a golfer #golf #shorts", "description": ig + "\n" + link + "\n#golf #golfuk #shorts"},
                              "x": f"#Ad {asks} What £{budget} buys, {len(holes)} ways.",
                              "pinterest": {"title": f"What £{budget} buys a golfer", "description": ig[:480], "link": link},
                              "bluesky": f"#Ad {asks} What £{budget} buys, {len(holes)} ways. Which hole are you playing?"}})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides;", ", ".join(f"{h['kit']}: {h['name']} £{h['price']}" for h in holes))


RESOLUTIONS = [  # 'New Year golf resolutions, priced' (1 Jan 2027): John's photos, one resolution each
    # (resolution, short label, the line, photo, kit, model type, must match)
    ("Stop three-putting", "Stop three-putting", "A putter you actually trust.", "scene-01.jpg", "Putter", "putter", None),
    ("Lose fewer balls", "Lose fewer balls", "Or just lose cheaper ones.", "scene-05.jpg", "Balls", "ball", None),
    ("Out of the bunker first time", "Bunker in one", "A proper sand wedge. The swing's on you.", "scene-03.jpg", "Sand wedge", "wedge", r"^(?!.*chipper)"),
    ("Hit more fairways", "More fairways", "Forgiving off the tee. Mostly.", "scene-07.jpg", "Driver", "driver", None),
    ("Practise through winter", "Winter practice", "Practise in the garage. Stay dry.", "scene-06.jpg", "Launch monitor", "launch-monitor", None),
    ("Know my yardages", "Know my yardages", "No more pacing it out from the 150 post.", "bg-fairway-green.jpg", "Rangefinder", "rangefinder", r"laser"),
]


JANUARY_EXCUSES = [  # 14 Jan 2027: banter, never bullying; Steve hasn't got one
    {"short": "Gaz", "name": "Gaz", "title": "The Kit Excuse", "line": "\u201cNew shaft\u2019s in the post. No point playing till it\u2019s here.\u201d", "photo": "gaz-07-shock.jpg", "photo2": "gaz-04-shaft.jpg"},
    {"short": "Big Dave", "name": "Big Dave", "title": "The Form Excuse", "line": "\u201cI peaked in December. Best to leave it there.\u201d", "photo": "dave-09-phone.jpg", "photo2": "dave-09-card.jpg"},
    {"short": "Phil", "name": "Phil", "title": "The Technical One", "line": "\u201cTechnically, the season starts in April.\u201d", "photo": "phil-09-actually.jpg", "photo2": "phil-06-sideeye.jpg"},
    {"short": "Kev", "name": "Kev", "title": "The Honest One", "line": "\u201cIt\u2019s cold. And I\u2019ve met you lot.\u201d", "photo": "kev-07-who.jpg", "photo2": "kev-01-stifled.jpg"},
    {"short": "Steady Steve", "name": "Steady Steve", "title": "No Excuse", "line": "\u201cAye. Been here since eight.\u201d", "photo": "steve-lb-waiting.jpg", "photo2": "steve-07-swing.jpg"},
]


def carousel_excuses(pid, slot="12:30"):
    """Mode 'cpro:<date>-excuses': 'January golf excuses' on the clubhouse noticeboard. No prices, no advert: one for the
    group chat, ending on the winter kit page (Thursday carousels, John, 27 Dec 2026)."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    from PIL import Image
    lib, td = ROOT / "assets" / "social" / "library", Path(tempfile.mkdtemp())
    cast = [dict(c, photo=str(lib / c["photo"]), photo2=str(lib / c["photo2"])) for c in JANUARY_EXCUSES]
    im = Image.open(cast[4]["photo"]).convert("RGB")  # Steve's sitting down: keep his hat in the picture
    im.crop((0, 0, im.width, int(im.width * 1.05))).save(td / "steve.jpg", quality=94)
    cast[4]["photo"] = str(td / "steve.jpg")
    plan = load_plan()
    post = carousel_post(plan, pid, slot)
    CARDS.mkdir(parents=True, exist_ok=True)
    words = {"hook": "Every four-ball\u2019s January excuses.", "ask": "Which one\u2019s yours?", "label": "EXCUSE OF THE MONTH", "plate2": "WHOSE IS WEAKEST?",
             "payoff": "Comment the number.", "payoff2": "Then tag the culprit.", "for": "NO MORE EXCUSES", "tool": "Winter golf gear",
             "toolLine": "Waterproofs, layers and winter gloves, at the lowest UK prices we track.", "save": "Save this for Saturday.",
             "send": "Send it to whoever\u2019s about to cancel.", "url": "golfpriceai.com/prices/winter-golf"}
    slides = [f"/social/cards/{p.name}" for p in CP.fourball(cast, CP.phone_shot(SITE + "/prices/winter-golf/", td / "tool.png"), CARDS, pid, words)]
    link = SITE + "/prices/winter-golf/?utm_source=social&utm_medium=carousel&utm_campaign=january-excuses"
    ig = ("Every four-ball\u2019s January excuses \U0001F602 Which one\u2019s yours? Comment the number, then send this to whoever\u2019s about to cancel on Saturday \U0001F447\n\n"
          "Steve hasn\u2019t got one. Steve\u2019s been there since eight.")
    post.update({"theme": "January excuses carousel", "style": "carousel", "format": "carousel", "formatName": "Noticeboard carousel", "carouselStyle": "excuses",
                 "objective": "shares", "series": "The Fourball", "hook": "Every four-ball\u2019s January excuses", "headline": "January golf excuses: which one\u2019s yours?",
                 "sub": "Comment the number", "link": link, "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)), "card": slides[0], "thumb": slides[0],
                 "video": None, "posted": {}, "hasPrices": False, "products": [],
                 "captions": carousel_captions(ig, "Every four-ball\u2019s January excuses. Which one\u2019s yours? Comment the number.", "January golf excuses, ranked by weakness",
                                               "#golf #golfuk #golfbanter #wintergolf #golfmates #golfhumour", link)})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides")


GROUP_CHAT = [  # 5 Jan 2027: the follow-up to "Every four-ball has these five", TikTok's most-reacted post over Christmas
    {"short": "Phil", "name": "Phil", "title": "The Organiser", "line": "\u201cNeed names by tonight.\u201d Sent Monday. It\u2019s now Friday.", "photo": "phil-07-phone.jpg", "photo2": "phil-lb-white.jpg"},
    {"short": "Kev", "name": "Kev", "title": "The Weather Man", "line": "Nine screenshots. Four apps. Still brings the wrong jacket.", "photo": "kev-03-commentary.jpg", "photo2": "kev-06-wince.jpg"},
    {"short": "Big Dave", "name": "Big Dave", "title": "The Maybe", "line": "\u201cShould be fine, will confirm.\u201d Has never confirmed.", "photo": "dave-pw-lose.jpg", "photo2": "dave-03-broken.jpg"},
    {"short": "Gaz", "name": "Gaz", "title": "The Kit Bore", "line": "\u201cQuick question about shafts.\u201d It wasn\u2019t quick.", "photo": "gaz-01-unbox.jpg", "photo2": "gaz-08-watch.jpg"},
    {"short": "Steady Steve", "name": "Steady Steve", "title": "The Thumbs Up", "line": "Four years. One emoji. Never missed a tee time.", "photo": "steve-07-tea.jpg", "photo2": "steve-sh-common.jpg"},
]


def carousel_groupchat(pid, slot="19:30"):
    """Mode 'cpro:<date>-chat': 'Every golf group chat has these five' on the clubhouse noticeboard. No prices and no
    advert, so it can be boosted without going out of date (John, 29 Dec 2026). Ends on Fourball Alerts."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    lib, td = ROOT / "assets" / "social" / "library", Path(tempfile.mkdtemp())
    from PIL import Image
    cast = [dict(c, photo2=str(lib / c["photo2"])) for c in GROUP_CHAT]
    for c in cast:  # keep their hats in the picture, and Big Dave's quiz-show desk out of it
        im = Image.open(lib / c["photo"]).convert("RGB")
        im.crop((0, 0, im.width, int(im.width * (.96 if c["short"] == "Big Dave" else 1.1)))).save(td / c["photo"], quality=94)
        c["photo"] = str(td / c["photo"])
    plan = load_plan()
    post = carousel_post(plan, pid, slot)
    CARDS.mkdir(parents=True, exist_ok=True)
    words = {"hook": "Every golf group chat has these five.", "ask": "Which one are you?", "label": "GROUP CHAT: THE LADS", "plate2": "WHO'S WHO IN YOURS?",
             "payoff": "Comment your number.", "payoff2": "Then send this to the chat and watch them argue.", "for": "FOR THE GROUP CHAT",
             "save": "Save this for the next argument.", "send": "Send it to the chat."}
    site = os.environ.get("SHOT_SITE", SITE)  # the phone picture can come from a local copy of the site
    slides = [f"/social/cards/{p.name}" for p in CP.fourball(cast, CP.phone_shot(site + "/fourball/" + ("" if site == SITE else "?shot=1"), td / "tool.png"), CARDS, pid, words)]
    link = SITE + "/fourball/?utm_source=social&utm_medium=carousel&utm_campaign=group-chat"
    hook = "Every golf group chat has these five"
    ig = f"{hook} \U0001F602 Which one are you? Comment your number, then send this to the chat and watch them argue \U0001F447\n\nSteve\u2019s seen this. Steve\u2019s put a thumbs up."
    post.update({"theme": "Group chat carousel", "style": "carousel", "format": "carousel", "formatName": "Noticeboard carousel", "carouselStyle": "groupchat",
                 "objective": "comments", "series": "The Fourball", "hook": hook, "headline": "Golf group chats: which one are you?",
                 "sub": "Comment your number", "link": link, "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)), "card": slides[0], "thumb": slides[0],
                 "video": None, "posted": {}, "hasPrices": False, "products": [],
                 "captions": carousel_captions(ig, f"{hook}. Which one are you? Comment your number \U0001F447", "Every golf group chat has these five",
                                               "#golf #golfuk #golfhumour #golfbanter #golfmates", link)})
    post["times"]["TikTok"] = "19:00"
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides")


def move_posts(spec):
    """Mode 'move:<post id>=<date>[@12:30][,...]': puts a made post on another day, with its slides, film and captions as they
    are. A plain planned post already in that slot makes way for it."""
    plan = load_plan()
    for item in filter(None, (x.strip() for x in spec.split(","))):
        pid, to = item.split("=", 1)
        to, _, slot = to.partition("@")
        date.fromisoformat(to)
        p = next((x for x in plan["posts"] if x["id"] == pid), None)
        if not p or (p.get("posted") or {}).get("instagram"):
            print("move:", pid, "isn't in the plan, or has already gone out"); continue
        slot = slot or p.get("slot") or "12:30"
        gone = [x for x in plan["posts"] if x is not p and x["date"] == to and x.get("slot") == slot and x.get("format") in ("carousel", "myth") and not x.get("carouselStyle") and not x.get("posted")]
        plan["posts"] = [x for x in plan["posts"] if x not in gone]
        print("moved", pid, p["date"], "->", to, slot, "| made way:" if gone else "", ", ".join(x["id"] for x in gone))
        p["date"], p["slot"], p["times"] = to, slot, suggest_times({**p, "date": to, "slot": slot})
    plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    save_plan(plan)


def carousel_glass(pid, date_=None, slot="12:30"):
    """Mode 'cpro:<post id>' for 'New Year golf resolutions, priced' (photo glass, scripts/carousel_pro.py): a moving
    slide 1 on the beat (scripts/carousel_hook_film.py), six resolutions each with a real product at today's lowest UK
    price on John's photos, 'which one will you break first?', the tool, then save/send. Products featured by any
    post within 14 days are skipped (the Editor's no-repeats rule). Makes the post if the plan hasn't got it yet."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    import carousel_hook_film as HF
    plan = load_plan()
    post = next((x for x in plan["posts"] if x["id"] == pid), None)
    if post is None:
        post = {"id": pid, "date": date_ or pid[:10], "slot": slot, "palette": "brand", "trend": None, "sound": None,
                "trendingFormats": [], "posted": {}, "quality": [], "ep": None,
                "times": {"Instagram": f"{slot} (posts itself once ticked)", "TikTok": slot, "YouTube Shorts": slot,
                          "X": "09:30", "Bluesky": f"{slot} (posts itself once ticked)", "Pinterest": "20:30"}, "planned": str(now().date())}
        plan["posts"].append(post)
        plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    day = date.fromisoformat(post["date"])
    used = set()
    for q in plan["posts"]:
        if q["id"] != pid and abs((date.fromisoformat(q["date"]) - day).days) <= 14:
            used.update(q.get("products") or [])
            used.add(_slug_of(q))
    used.discard(None)
    lib = ROOT / "assets" / "social" / "library"
    td = Path(tempfile.mkdtemp())
    items = []
    for res, short, line, photo, kit, kind, must in RESOLUTIONS:
        m, img = carousel_pick(kind, used, must=must)
        if not m:
            print("no product for", res); continue
        used.add(m["slug"])
        nm = short_name(m).rstrip("…")
        while len(nm) > 32 and " " in nm:  # whole words only on the card (no '…' mid-name)
            nm = nm.rsplit(" ", 1)[0]
        items.append({"res": res, "short": short, "line": line, "photo": str(lib / photo), "kit": kit, "name": nm,
                      "price": float(m["minPrice"]), "slug": m["slug"], "img": photo_file(img, td / f"{m['slug']}.png")})
    shot = CP.phone_shot(SITE + "/best-time-to-buy.html", td / "tool.png")
    spec = {"kicker": "NEW YEAR, NEW GAME", "title": [f"{len(items)} GOLF RESOLUTIONS", "FOR 2027.", "PRICED."], "sub": "Swipe for yours",
            "items": items, "payoff": "WHICH ONE WILL YOU BREAK FIRST?",
            "tool": {"shot": shot, "kicker": "SMART BUYING", "name": "Best Time to Buy",
                     "line": "When each kind of kit is usually cheapest, from our own price history."},
            "save": "Save this for 2027.", "send": "Send it to the mate who says \u201cthis is my year\u201d.",
            "url": "golfpriceai.com/best-time-to-buy", "hook_bg": str(lib / "bg-tee-golden.jpg"), "end_bg": str(lib / "bg-fairway-green.jpg")}
    CARDS.mkdir(parents=True, exist_ok=True)
    paths = CP.glass(spec, CARDS, pid)
    film = HF.build(f"{pid}-s1", spec["hook_bg"], spec["title"], spec["kicker"], spec["sub"], [i["img"] for i in items[:3]])
    slides = [f"/social/cards/{p.name}" for p in paths]
    n = len(items)
    ig = (f"#Ad {n} golf resolutions for 2027, priced \U0001F3CC\ufe0f Which one will you break first? Comment the number \U0001F447\n\n"
          "Every price is today's lowest UK price we track, compared across multiple UK retailers. "
          "Want to buy at the right time? Best Time to Buy: golfpriceai.com/best-time-to-buy")
    tags = "#golf #golfuk #newyearsresolution #newyear2027 #golfgear #golfdeals"
    link = SITE + "/best-time-to-buy.html?utm_source=social&utm_medium=carousel&utm_campaign=resolutions-2027"
    post.update({"theme": "Resolutions carousel", "style": "carousel", "format": "carousel", "formatName": "Photo glass carousel",
                 "carouselStyle": "glass", "objective": "saves", "series": None,
                 "hook": f"{n} golf resolutions for 2027. Priced.", "headline": f"{n} golf resolutions for 2027, priced",
                 "sub": "Which one will you break first?", "link": link, "slides": slides, "slideVideo": film.name,
                 "card": slides[0], "thumb": slides[0], "video": None, "posted": {}, "hasPrices": True,
                 "products": [i["slug"] for i in items],
                 "captions": {"instagram": f"{ig}\n\n{tags}",
                              "tiktok": f"#Ad {n} golf resolutions for 2027, priced. Which one will you break first? Comment the number. {tags} #golftok",
                              "youtube": {"title": f"{n} golf resolutions for 2027, priced #golf #shorts", "description": ig + "\n" + link + "\n#golf #golfuk #shorts"},
                              "x": f"#Ad {n} golf resolutions for 2027, priced. Which one will you break first?",
                              "pinterest": {"title": f"{n} golf resolutions for 2027, priced", "description": ig[:480], "link": link},
                              "bluesky": f"#Ad {n} golf resolutions for 2027, priced. Which one will you break first? Comment the number."}})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides + moving slide 1;", ", ".join(f"{i['kit']}: {i['name']} £{i['price']}" for i in items))


def carousel_post(plan, pid, slot):
    """The plan's post for a premium carousel, made if it isn't there yet."""
    post = next((x for x in plan["posts"] if x["id"] == pid), None)
    if post is None:
        post = {"id": pid, "date": pid[:10], "slot": slot, "palette": "brand", "trend": None, "sound": None,
                "trendingFormats": [], "posted": {}, "quality": [], "ep": None,
                "times": {"Instagram": f"{slot} (posts itself once ticked)", "TikTok": slot, "YouTube Shorts": slot,
                          "X": "09:30", "Bluesky": f"{slot} (posts itself once ticked)", "Pinterest": "20:30"}, "planned": str(now().date())}
        plan["posts"].append(post)
        plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    return post


def carousel_captions(ig, short, title, tags, link):
    return {"instagram": f"{ig}\n\n{tags}", "tiktok": f"{short} {tags} #golftok",
            "youtube": {"title": f"{title} #golf #shorts", "description": f"{ig}\n{link}\n#golf #golfuk #shorts"},
            "x": short, "pinterest": {"title": title, "description": ig[:480], "link": link}, "bluesky": short}


def carousel_newused(pid, slot="12:30"):
    """Mode 'cpro:<date>-newused': 'New can cost less than used' (7 Jan 2027, with the Journal's resale article).
    Woods and hybrids only (one club each, so new and used are like for like), five or more used ones on sale, the
    lowest new price at least £5 under the typical used one. Stops, changing nothing, if fewer than four qualify."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    import journal_pages as J
    fig = J.figures_resale()
    by = {m["slug"]: m for m in models()}
    td = Path(tempfile.mkdtemp())
    items, brands = [], {}
    for r in fig["all_under"]:
        m = by.get(r["slug"])
        if not m or r["n"] < 5 or r["used"] - r["new"] < 5 or len(m.get("retailers") or {}) < 2 or brands.get(m["brand"], 0) >= 2:
            continue
        src = model_image(m)
        img = photo_file(src, td / f"{r['slug']}.png") if src else None
        if not img:
            continue
        brands[m["brand"]] = brands.get(m["brand"], 0) + 1
        items.append({"name": short_name(m), "slug": r["slug"], "new": r["new"], "used": r["used"], "n": r["n"], "img": img})
        if len(items) == 5:
            break
    if len(items) < 4:
        raise RuntimeError(f"only {len(items)} clubs are cheaper new than used today: no carousel")
    plan = load_plan()
    post = carousel_post(plan, pid, slot)
    lib = ROOT / "assets" / "social" / "library"
    n = len(items)
    spec = {"items": items, "brands": fig["brands"], "bgs": [str(lib / "bg-tee-golden.jpg"), str(lib / "bg-fairway-green.jpg")],
            "source": f"{fig['clubs']:,} used clubs, {fig['models']} models. Used asking prices against the highest new price we've tracked.",
            "tool": {"shot": CP.phone_shot(SITE + "/prices/used/", td / "tool.png"), "kicker": "CHECK BEFORE YOU BUY", "name": "New v Used",
                     "line": "Both prices side by side, wherever there are used ones on sale."}, "url": "golfpriceai.com/prices/used"}
    CARDS.mkdir(parents=True, exist_ok=True)
    slides = [f"/social/cards/{p.name}" for p in CP.newused(spec, CARDS, pid)]
    pct = round(fig["under"] / fig["woods"] * 100)
    ig = (f"#Ad Buying used to save money? Check the new price first \u26f3 {pct}% of the drivers, woods and hybrids we checked cost less new than a "
          f"typical used one. Here are {n} of them. Which one surprised you? \U0001F447\n\nNew prices are the lowest we track across multiple UK retailers. "
          "See new and used side by side: golfpriceai.com/prices/used")
    link = SITE + "/prices/used/?utm_source=social&utm_medium=carousel&utm_campaign=new-v-used"
    post.update({"theme": "New v used carousel", "style": "carousel", "format": "carousel", "formatName": "New v used carousel",
                 "carouselStyle": "newused", "objective": "saves", "series": None, "hook": "New can cost less than used",
                 "headline": f"{n} golf clubs that cost less new than used", "sub": "Check before you buy", "link": link, "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)),
                 "card": slides[0], "thumb": slides[0], "video": None, "posted": {}, "hasPrices": True, "products": [i["slug"] for i in items],
                 "captions": carousel_captions(ig, f"#Ad Buying used to save money? These {n} golf clubs cost less new than a typical used one. Which surprised you?",
                                               f"{n} golf clubs that cost less new than used", "#golf #golfuk #golfclubs #usedgolfclubs #golfdeals #golfgear", link)})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides;", ", ".join(f"{i['name']} new £{i['new']} used £{i['used']}" for i in items))


def plain_name(n):
    """'Ogio Silencer Cart Bag Golf Bag' -> 'Ogio Silencer Cart Bag'."""
    return re.sub(r"\b(\w+)( \1\b)+", r"\1", re.sub(r"\s+", " ", re.sub(r"\bGolf\b", "", n))).strip()


def shelf_pick(rule, used):
    """Today's product for one slide of a shelf carousel: {name, price, unit, img, slug or listing}, or None."""
    if rule.get("gift"):
        g, no = rule["gift"], re.compile(rule["gift"].get("not") or r"(?!)", re.I)
        gifts = json.loads((ROOT / "data" / "gifts.json").read_text(encoding="utf-8")).values()
        live = {p["name"] for p in (load("products.json") or {}).get("products", []) if p.get("inStock", True)}
        xs = [x for x in gifts if g.get("min", 0) < float(x.get("price") or 0) <= g["max"] and x.get("img") and not no.search(x["name"])
              and (not g.get("match") or re.search(g["match"], x["name"], re.I)) and (str(x["href"]).startswith("/prices/") or x["name"] in live)]
        xs.sort(key=lambda x: (x.get("verdict") == "good", x["price"]), reverse=True)
        for x in xs:
            slug = (re.search(r"^/prices/([a-z0-9-]+)/", x["href"]) or [None, None])[1]
            if x["name"].split()[0] in used:
                continue
            im = fetch_image(x["img"])
            if im is not None:
                used.add(x["name"].split()[0])
                return {"name": plain_name(x["name"]), "price": float(x["price"]), "unit": "a dozen" if "dozen" in str(x.get("per")) else "", "img": im, "slug": slug, "listing": None if slug else x["name"]}
        return None
    q = rule["model"]
    ms = [m for m in models() if m["type"] == q["type"] and not m.get("preowned") and q.get("min", q["max"] * .72) <= float(m["minPrice"]) <= q["max"] and len(m.get("retailers") or {}) > 1
          and not SKIP_MODEL.search(m["slug"]) and not re.search(r"ladies|women|left", m["slug"]) and m["brand"] not in used and not (q.get("not") and re.search(q["not"], m["name"], re.I))]
    ms.sort(key=lambda m: ((m.get("verdict") or {}).get("label") == "good", len(m["retailers"]), m["minPrice"]), reverse=True)
    for m in ms[:6]:
        im = fetch_image(model_image(m))
        if im is not None:
            used.add(m["brand"])
            return {"name": plain_name(m["name"]), "price": float(m["minPrice"]), "unit": "a dozen" if m["type"] == "ball" else "", "img": im, "slug": m["slug"], "listing": None}
    return None


def carousel_shelf(pid, q=None, slot="12:30"):
    """Mode 'cpro:<post id>' for a shelf carousel (scripts/shelf_carousel.py): from its queue entry, or from the plan when it's redone."""
    import shelf_carousel as SC
    plan = load_plan()
    q = q or next(p for p in plan["posts"] if p["id"] == pid)["shelf"]
    spec, used, items = q["shelf"], set(), []
    for i in spec["items"]:
        x = shelf_pick(i, used)
        if x:
            items.append({**x, "img": photo_trim(x["img"]), "label": i["label"], "line": i["line"]})
    if len(items) < 4:
        raise RuntimeError(f"only {len(items)} good products today: no carousel")
    plan = load_plan()
    post = carousel_post(plan, pid, q.get("slot", slot))
    CARDS.mkdir(parents=True, exist_ok=True)
    files = [f"/social/cards/{p.name}" for p in SC.slides(spec, items, CARDS, pid)]
    prices = "\n".join(f"{n}. {i['name']}, {SC.money(i['price'])}{' ' + i['unit'] if i['unit'] else ''}" for n, i in enumerate(items, 1))
    ig = f"#Ad {q['ig']}\n\n{prices}\n\nEach is the lowest UK price we track today, compared across multiple UK retailers. Link in bio."
    post.update({"theme": "Shelf carousel", "style": "carousel", "format": "carousel", "formatName": q.get("kind", "Gift guide"), "carouselStyle": "shelf", "objective": "saves", "series": None,
                 "hook": q["hook"], "headline": q["hook"], "sub": spec["sub"], "link": q["link"], "slides": files, "card": files[0], "thumb": files[0], "video": None, "posted": {}, "ad": True, "hasPrices": True,
                 "products": [i["slug"] for i in items if i["slug"]], "listings": [i["listing"] for i in items if i["listing"]], "shelf": q,
                 "captions": carousel_captions(ig, f"#Ad {q['x']}", q["hook"], q["tags_line"], q["link"])})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, "; ".join(f"{i['name']} {SC.money(i['price'])}" for i in items))


def photo_trim(im):
    """A product photo without its white margin."""
    from PIL import Image, ImageChops
    im = im.convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(box) if box else im


def sale_figures(ms, today):
    """The same sums as the scoreboard on /prices/boxing-day-sales/, so the post and the page always agree."""
    import seasonal_pages as SP
    return SP.sale_figures(ms, today)


SALE_BRANDS = re.compile(r"^(TaylorMade|Titleist|Callaway|Ping|Cobra|Mizuno|Srixon|Cleveland|Motocaddy|Odyssey|Wilson|Bridgestone|PowaKaddy|Bushnell|Garmin)\b", re.I)
SALE_KINDS = ["driver", "irons", "ball", "electric-trolley", "wood", "bag", "putter", "hybrid", "wedge", "rangefinder"]


def really_cut(r, products, prices):
    """True if the very listing behind today's lowest price was itself at least 5% dearer on 10 December. Same shop, same
    listing, so the same set: a new listing with fewer clubs in it never passes as a price cut (25 Dec 2026)."""
    m, day = r["m"], f"{(now().year - 1 if now().month == 1 else now().year)}-12-10"
    if abs(r["now"] - float(m["minPrice"])) > 0.005:
        return False
    for i in m.get("listingIds") or []:
        p = products.get(i)
        if not p or p.get("gone") or not p.get("inStock", True) or abs(float(p.get("salePrice") or 0) - r["now"]) > 0.005:
            continue
        then = [d["price"] for d in prices.get(f"{p['source']}|{p['name']}", []) if d["date"] <= day]
        if then and then[-1] * 0.95 >= r["now"]:
            return True
    return False


def carousel_sale(pid, slot="19:30"):
    """Mode 'cpro:<date>-sale': 'X% of golf prices haven't dropped' (Boxing Day 2026), then five that have, one of each
    kind of kit. A pick needs a known brand, 2+ UK retailers, at least 10% and £5 off, and a real cut on the listing itself (really_cut). Rebuilt on the day it posts
    (freshen_prices). Stops, changing nothing, if fewer than four qualify or most prices have dropped."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    today = now().date()
    fig = sale_figures(models(), today)
    total = sum(len(v) for v in fig.values())
    stay = len(fig["same"]) + len(fig["dearer"])
    if total < 1000 or stay / total < 0.6:
        raise RuntimeError(f"{stay} of {total} prices haven't dropped: the headline doesn't hold today")
    td, items, brands = Path(tempfile.mkdtemp()), [], {}
    products = {p["id"]: p for p in (load("products.json") or {}).get("products", [])}
    prices = (load("price-history.json") or {}).get("products", {})
    for kind in SALE_KINDS:
        best = [r for r in fig["cheaper"] if r["m"]["type"] == kind and SALE_BRANDS.search(r["m"]["name"]) and len(r["m"].get("retailers") or {}) >= 2
                and r["before"] - r["now"] >= max(5, r["before"] * 0.10) and not re.search(r"\b(ladies|women|junior|utility|single|combo|used)\b", r["m"]["name"], re.I)]
        for r in sorted(best, key=lambda r: (-len(r["m"]["retailers"]), -(r["before"] - r["now"]) / r["before"])):
            m = r["m"]
            if brands.get(m["brand"], 0) >= 2 or not really_cut(r, products, prices):
                continue
            src = model_image(m)
            img = photo_file(src, td / f"{m['slug']}.png") if src else None
            if not img:
                continue
            brands[m["brand"]] = brands.get(m["brand"], 0) + 1
            items.append({"name": short_name(m), "slug": m["slug"], "before": r["before"], "now": r["now"], "img": img})
            break
        if len(items) == 5:
            break
    if len(items) < 4:
        raise RuntimeError(f"only {len(items)} good drops today: no carousel")
    not_cheaper = int(stay / total * 100)  # rounded down, so the claim is never bigger than the facts
    pc = lambda k: round(len(fig[k]) / total * 100)
    day = f"{today.day} {today:%B %Y}"
    plan = load_plan()
    post = carousel_post(plan, pid, slot)
    lib = ROOT / "assets" / "social" / "library"
    spec = {"not_cheaper": not_cheaper, "total": total, "items": items, "bgs": [str(lib / "bg-fairway-green.jpg"), str(lib / "bg-tee-golden.jpg")],
            "parts": [{"name": "Same price", "n": len(fig["same"]), "pct": pc("same"), "colour": "#d7dfd9"},
                      {"name": "Cheaper", "n": len(fig["cheaper"]), "pct": pc("cheaper"), "colour": CP.GREEN},
                      {"name": "Dearer", "n": len(fig["dearer"]), "pct": pc("dearer"), "colour": CP.GOLD}],
            "source": f"Clubs, balls, bags and tech at multiple UK retailers. Lowest new price on {day}, against the middle of 1 to 20 December.",
            "tool": {"shot": CP.phone_shot(SITE + "/prices/boxing-day-sales/", td / "tool.png"), "kicker": "IS YOURS CHEAPER?", "name": "Sale Checker",
                     "line": "Every real drop since early December, in one list."}, "url": "golfpriceai.com/prices/boxing-day-sales"}
    CARDS.mkdir(parents=True, exist_ok=True)
    slides = [f"/social/cards/{p.name}" for p in CP.salecheck(spec, CARDS, pid)]
    ig = (f"#Ad We checked {total:,} golf prices against what they cost in early December. {not_cheaper}% haven't dropped \u26f3 Swipe for {len(items)} that really have. "
          f"What are you hoping to find in the sales? \U0001F447\n\nPrices are the lowest we track across multiple UK retailers, checked {day}. "
          "See every real drop: golfpriceai.com/prices/boxing-day-sales")
    short = f"#Ad We checked {total:,} golf prices against early December. {not_cheaper}% haven't dropped. Here are {len(items)} that really have \u26f3"
    title = f"{not_cheaper}% of golf prices haven't dropped for Boxing Day"
    link = SITE + "/prices/boxing-day-sales/?utm_source=social&utm_medium=carousel&utm_campaign=boxing-day-check"
    post.update({"theme": "Boxing Day sale check", "style": "carousel", "format": "carousel", "formatName": "Sale check carousel", "carouselStyle": "salecheck",
                 "objective": "saves", "series": None, "hook": title, "headline": title, "sub": "Is the sale real?", "link": link, "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)),
                 "card": slides[0], "thumb": slides[0], "video": None, "posted": {}, "hasPrices": True, "products": [i["slug"] for i in items],
                 "captions": carousel_captions(ig, short, title, "#golf #golfuk #boxingday #golfdeals #golfsale #golfclubs", link)})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides;", f"{not_cheaper}% of {total} not cheaper;", ", ".join(f"{i['name']} £{i['before']} -> £{i['now']}" for i in items))


START_LINES = {"Package set with bag": ("The clubs", "Clubs and a bag in one go. No fitting, no fuss."), "Golf shoes": ("The shoes", "Grip on wet grass. Your trainers can rest."),
               "A dozen balls": ("The balls", "You'll lose some. Buy the cheap ones."), "A glove": ("The glove", "Left hand if you play right-handed."),
               "Tees": ("The tees", "You'll snap most of them. Everyone does.")}


from html import unescape as html_unescape  # noqa: E402
import catalogue  # reads and writes data/products.json


def same_product_photos(name, prods):
    """Photos of the same product from other listings (24 Dec 2026: a shop's own photo of the cheapest tees was a dead
    link). Every word and size in the name must match; pack counts are left out."""
    def words(n):
        n = re.sub(r"\(?\b\d+\s*(?:pack|qty|pcs)\b\)?", " ", html_unescape(n).lower())
        return set(re.findall(r"[a-z0-9/]+", n)) - {"golf"}
    want = words(name)
    return [p["image"] for p in prods if p.get("image") and p.get("name") != name and len(want) >= 4 and want <= words(p["name"])]


def carousel_start(pid, slot="12:30"):
    """Mode 'cpro:<date>-start': 'Start golf for £X' on the scorecard, a running total from the site's own page
    (data/start-golf.json, the cheapest sensible first kit, refreshed every six hours)."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    kit = load("start-golf.json")["easy"]
    td = Path(tempfile.mkdtemp())
    by, prods = {m["slug"]: m for m in models()}, None
    holes = []
    for k, it in enumerate(kit["items"]):
        slug = it["url"].rstrip("/").split("/")[-1] if "/prices/" in it["url"] else None
        src = model_image(by[slug]) if slug in by else None
        if not src:
            prods = prods if prods is not None else (lambda d: d if isinstance(d, list) else d.get("products", []))(load("products.json"))
            src = next((p.get("image") for p in prods if p.get("image") and (p.get("affiliateUrl") == it["url"] or p.get("name") == it["name"])), None)
        img = photo_file(src, td / f"{k}.png") if src else None
        if not img:
            prods = prods if prods is not None else (lambda d: d if isinstance(d, list) else d.get("products", []))(load("products.json"))
            for alt in same_product_photos(it["name"], prods)[:4]:
                img = photo_file(alt, td / f"{k}.png")
                if img:
                    break
        if not img:
            raise RuntimeError(f"no photo for {it['name']}: every slide needs its product")
        name, line = START_LINES.get(it["item"], (it["item"], it["name"]))
        short = re.sub(r"\s*\(?\b\d+\s*Pack\)?|\s*\b(Golf|Package|White Bag \d+ Qty)\b", "", it["name"]).strip()
        while len(short) > 40 and " " in short:
            short = short.rsplit(" ", 1)[0]
        holes.append({"kit": name, "name": short, "price": float(it["price"]), "slug": slug, "line": line, "img": img})
    total = float(kit["total"])
    exact = CP.money(total)  # one exact figure on every slide, title and caption (John, 24 Dec 2026)
    plan = load_plan()
    post = carousel_post(plan, pid, slot)
    spec = {"kicker": "2027: THE YEAR YOU START", "title": f"START GOLF FOR {exact}", "sub": "Everything you need, added up", "budget": total,
            "running": True, "payoff": f"READY TO PLAY FOR {CP.money(total)}", "cardTitle": "YOUR FIRST CARD", "cardNote": f"TOTAL {CP.money(total)}",
            "ask": "Who are you getting into golf?", "save": "Save this for day one.", "send": "Send it to the mate who keeps saying \u201cI should try golf\u201d.",
            "bg": str(ROOT / "assets" / "social" / "library" / "bg-fairway-green.jpg"), "holes": holes, "whiteCards": True, "url": "golfpriceai.com/prices/start-golf",
            "tool": {"shot": CP.phone_shot(SITE + "/prices/start-golf/", td / "tool.png"), "name": "Start Golf", "line": "The cheapest sensible first kit, checked every six hours."}}
    CARDS.mkdir(parents=True, exist_ok=True)
    slides = [f"/social/cards/{p.name}" for p in CP.scorecard(spec, CARDS, pid)]
    ig = (f"#Ad Think golf costs a fortune to start? Clubs, bag, shoes, balls, glove and tees: {CP.money(total)} all in \u26f3 Tag the mate you're getting into golf this year \U0001F447\n\n"
          "Every price is the lowest we track across multiple UK retailers. The full list, checked every six hours: golfpriceai.com/prices/start-golf")
    link = SITE + "/prices/start-golf/?utm_source=social&utm_medium=carousel&utm_campaign=start-golf"
    post.update({"theme": "Start golf carousel", "style": "carousel", "format": "carousel", "formatName": "Scorecard carousel", "carouselStyle": "start",
                 "objective": "shares", "series": None, "hook": f"Start golf for {exact}", "headline": f"Everything you need to start golf: {exact}",
                 "sub": "Clubs, bag, shoes, balls, glove and tees", "link": link, "slides": slides, "slideVideo": MF.html_film(pid, CP.FIRST.get(pid)), "card": slides[0], "thumb": slides[0], "video": None,
                 "posted": {}, "hasPrices": True, "products": [h["slug"] for h in holes if h["slug"]],
                 "captions": carousel_captions(ig, f"#Ad Everything you need to start golf: {CP.money(total)} all in. Who are you getting into golf this year?",
                                               f"Start golf for {exact}", "#golf #golfuk #learngolf #beginnergolf #golfbeginner #newyear2027", link)})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides;", CP.money(total), ", ".join(f"{h['name']} £{h['price']}" for h in holes))


PRO_BUILDERS = {"excuses": "carousel_excuses", "groupchat": "carousel_groupchat", "salecheck": "carousel_sale", "noticeboard": "carousel_fourball", "newused": "carousel_newused", "start": "carousel_start", "scorecard": "carousel_budget", "glass": "carousel_glass", "gameshow": "carousel_gameshow", "shelf": "carousel_shelf"}


PW_ROUNDS = [  # The Price Is Wrong: the carousel round. (model type, must match, winner, bust, the bust's line)
    ("gps-watch", None, "Gaz", "Kev", "Kev's laughing anyway."),
    ("electric-trolley", None, "Big Dave", "Gaz", "Gaz bought one at that price last week."),
    ("irons", r"^(?!.*(utility|single|driving|crossover))", "Kev", "Big Dave", "Big Dave's been reading old catalogues."),
]
PW_KEY = {"Big Dave": "dave", "Gaz": "gaz", "Kev": "kev"}


def _nice(v, up):
    step = 10 if v >= 100 else 5
    return float((math.ceil(v / step) if up else math.floor(v / step)) * step)


def carousel_gameshow(pid, date_=None, slot="19:30"):
    """Mode 'cpro:<post id>-pw': 'The Price Is Wrong: the carousel round' (John, 20 Dec 2026: the game show
    carousel as a spin-off of the video series). On the Price Is Wrong set: a moving slide 1, then three rounds of
    question (the contestants' guesses written on their boards) and answer (today's lowest UK price, the round's
    winner, closest without going over, and the one who went bust), the scores, Price Check, save/send.
    The guesses are the characters'; only the real price is a price claim, and it's always under two of them."""
    import tempfile
    from pathlib import Path
    import carousel_pro as CP
    import carousel_hook_film as HF
    plan = load_plan()
    post = next((x for x in plan["posts"] if x["id"] == pid), None)
    if post is None:
        post = {"id": pid, "date": date_ or pid[:10], "slot": slot, "palette": "brand", "trend": None, "sound": None,
                "trendingFormats": [], "posted": {}, "quality": [], "ep": None,
                "times": {"Instagram": f"{slot} (posts itself once ticked)", "TikTok": slot, "YouTube Shorts": slot,
                          "X": "09:30", "Bluesky": f"{slot} (posts itself once ticked)", "Pinterest": "20:30"}, "planned": str(now().date())}
        plan["posts"].append(post)
        plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    day = date.fromisoformat(post["date"])
    used = set()
    for q in plan["posts"]:
        if q["id"] != pid and abs((date.fromisoformat(q["date"]) - day).days) <= 14:
            used.update(q.get("products") or [])
            used.add(_slug_of(q))
    used.discard(None)
    lib = ROOT / "assets" / "social" / "library"
    td = Path(tempfile.mkdtemp())
    cast = ["Big Dave", "Gaz", "Kev"]
    rounds = []
    for kind, must, winner, bust, quip in PW_ROUNDS:
        m, img = carousel_pick(kind, used, must=must)
        if not m:
            print("no product for", kind); continue
        used.add(m["slug"])
        p_ = float(m["minPrice"])
        middle = next(w for w in cast if w not in (winner, bust))
        g = {winner: _nice(p_ * 0.88, False), middle: _nice(p_ * 1.3, True), bust: _nice(p_ * 1.75, True)}
        nm = short_name(m).rstrip("…")
        while len(nm) > 32 and " " in nm:
            nm = nm.rsplit(" ", 1)[0]
        k = len(rounds)
        rounds.append({"kit": kind, "name": nm, "price": p_, "slug": m["slug"], "img": photo_file(img, td / f"{m['slug']}.png"),
                       "guesses": g, "winner": winner, "bust": bust, "quip": quip,
                       "boards": {w: str(CP.board_photo(lib / f"{PW_KEY[w]}-pw-board.jpg", CP.money(g[w]), td / f"r{k}-{PW_KEY[w]}.jpg")) for w in cast},
                       "win": str(lib / f"{PW_KEY[winner]}-pw-win.jpg"), "lose": str(lib / f"{PW_KEY[bust]}-pw-lose.jpg")})
    wins = {w: sum(r["winner"] == w for r in rounds) for w in cast}
    top = max(wins.values()) if wins else 0
    leaders = [w for w in cast if wins[w] == top]
    verdict = "A THREE-WAY TIE." if len(leaders) == 3 else (f"{leaders[0].upper()} WINS." if len(leaders) == 1 else "A TIE AT THE TOP.")
    shot = CP.phone_shot(SITE + "/price-check.html", td / "tool.png")
    n = len(rounds)
    spec = {"set": str(lib / "set-wide.jpg"), "kicker": "THE PRICE IS WRONG", "title": ["GUESS THE PRICE.", "NO GOOGLING.", f"{n} ROUNDS."],
            "sub": "Play along", "cast": cast, "rounds": rounds, "verdict": verdict,
            "scores": [(w, wins[w], str(lib / f"{PW_KEY[w]}-pw-{'win' if wins[w] == top else 'lose'}.jpg")) for w in cast],
            "host": str(lib / "phil-pw-point.jpg"),
            "tool": {"shot": shot, "kicker": "NO MORE GUESSING", "name": "Price Check", "line": "Paste any golf price and see if it's genuinely good."},
            "save": "Save this for the play-off." if len(leaders) > 1 else "Save this for the rematch.",
            "send": "Send it to the mate who always guesses high.", "url": "golfpriceai.com/price-check"}
    CARDS.mkdir(parents=True, exist_ok=True)
    paths = CP.gameshow(spec, CARDS, pid)
    film = HF.build(f"{pid}-s1", spec["set"], spec["title"], spec["kicker"], spec["sub"], [r["img"] for r in rounds[:3]], style="gameshow")
    slides = [f"/social/cards/{p.name}" for p in paths]
    ig = (f"#Ad The Price Is Wrong: the carousel round \U0001F3AF {n} real golf prices, {n} guesses from the Fourball. "
          f"Closest without going over wins. How many did you get? Comment your score out of {n} \U0001F447\n\n"
          "Every price is today's lowest UK price we track, compared across multiple UK retailers. "
          "Check any golf price: golfpriceai.com/price-check")
    tags = "#golf #golfuk #ThePriceIsWrong #guesstheprice #golfbanter #golfgear"
    link = SITE + "/price-check.html?utm_source=social&utm_medium=carousel&utm_campaign=price-is-wrong-carousel"
    post.update({"theme": "Game show carousel", "style": "carousel", "format": "carousel", "formatName": "Game show carousel",
                 "carouselStyle": "gameshow", "objective": "comments", "series": "The Price Is Wrong",
                 "hook": "Guess the price. No googling.", "headline": "The Price Is Wrong: the carousel round",
                 "sub": f"Comment your score out of {n}", "link": link, "slides": slides, "slideVideo": film.name,
                 "card": slides[0], "thumb": slides[0], "video": None, "posted": {}, "hasPrices": True,
                 "products": [r["slug"] for r in rounds],
                 "captions": {"instagram": f"{ig}\n\n{tags}",
                              "tiktok": f"#Ad The Price Is Wrong: the carousel round. Guess the price, no googling. Comment your score out of {n}. {tags} #golftok",
                              "youtube": {"title": "The Price Is Wrong: guess the golf price #golf #shorts", "description": ig + "\n" + link + "\n#golf #golfuk #shorts"},
                              "x": f"#Ad The Price Is Wrong: {n} real golf prices. Guess, no googling. How many did you get?",
                              "pinterest": {"title": "Guess the golf price: The Price Is Wrong", "description": ig[:480], "link": link},
                              "bluesky": f"#Ad The Price Is Wrong: {n} real golf prices. Guess, no googling. How many did you get?"}})
    post["quality"] = []
    save_plan(plan)
    print("carousel built:", pid, len(slides), "slides + moving slide 1;", ", ".join(f"{r['name']} £{r['price']} ({r['winner']} wins)" for r in rounds))


def freshen_prices(days=2):
    """The daily runs (25 Dec 2026): a post due in the next two days whose price has moved is remade by its own builder.
    What can't be put right by itself is left for John (preflight lists it, and post_today won't post it)."""
    import price_guard as PG
    PG.reset()
    today = now().date()
    for pid in [p["id"] for p in load_plan()["posts"] if PG.due(p, today, days)]:
        p = next(x for x in load_plan()["posts"] if x["id"] == pid)
        moved = PG.drift(p)
        if not moved and not (p.get("carouselStyle") == "salecheck" and p["date"] == str(today)):  # its headline is a share of every price: always redone on the day
            continue
        print("price moved:" if moved else "redone for today:", pid, PG.say(moved))
        try:
            if p.get("carouselStyle") and PRO_BUILDERS.get(p["carouselStyle"]):
                globals()[PRO_BUILDERS[p["carouselStyle"]]](pid)
            elif p.get("format") == "pwshow":
                price_is_wrong_post(pid)
            elif p.get("style") == "worthit":
                show_now(p["date"])
            elif p.get("format") == "zerofix":
                zero_fix_post(pid, p["ep"], p.get("slot", "19:30"))
            elif p.get("style") == "prebuilt" and (((p.get("src") or {}).get("theme") or {}).get("film") or {}).get("mode") in ("drop", "check"):
                price_story_films([pid])
            elif ((p.get("src") or {}).get("sc") or {}).get("cast") and len(moved) == 1 and moved[0][2] is not None:
                plan = load_plan()
                q = next(x for x in plan["posts"] if x["id"] == pid)
                raw = json.dumps(q["src"], ensure_ascii=False).replace(PG.pounds(moved[0][1]), PG.pounds(moved[0][2]))
                q["src"] = json.loads(raw)
                q["src"]["sc"]["cast"]["end"]["price"] = moved[0][2]
                save_plan(plan)
                if rebuild_post(pid, []) is None:
                    continue
            elif (p.get("src") or {}).get("theme") and len(moved) == 1 and moved[0][2] is not None:
                plan = load_plan()
                q = next(x for x in plan["posts"] if x["id"] == pid)
                th = PG.reprice(q["src"]["theme"], moved[0][1], moved[0][2])
                if th is None:
                    continue
                q["src"]["theme"] = th
                save_plan(plan)
                if rebuild_post(pid, []) is None:
                    continue
            else:
                continue
            plan = load_plan()
            q = next((x for x in plan["posts"] if x["id"] == pid), None)
            if q:
                PG.stamp(q, again=True)
                save_plan(plan)
                write_pack(plan)
                print("remade with today's price:", pid)
        except Exception as e:
            print("couldn't remake it, so it won't post until it's right:", pid, repr(e)[:200])


def refresh_pro_carousels():
    """After Sunday's plan (20 Dec 2026): a premium carousel (scripts/carousel_pro.py) made days ahead is rebuilt
    with today's prices by its own builder, rather than dropped as a stale price post (the planner can't remake
    one). If the rebuild fails, the post keeps its slides from before."""
    plan = load_plan()
    today = now().date()
    start = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    for p in plan["posts"]:
        if not p.get("carouselStyle") or (p.get("posted") or {}).get("instagram") or p.get("skipped"):
            continue
        if not (str(start) <= p["date"] <= str(start + timedelta(days=6))):
            continue
        name = PRO_BUILDERS.get(p["carouselStyle"])
        if not name:
            continue
        try:
            globals()[name](p["id"])
            print("premium carousel rebuilt with today's prices:", p["id"])
        except Exception as e:
            print("premium carousel rebuild failed, keeping the slides it has:", p["id"], e)


def price_is_wrong_post(pid, date_=None, slot="19:30", kind=None):
    """Mode 'pwep:<post id>': an episode of The Price Is Wrong (scripts/price_is_wrong.py), the Fourball game show
    (John, 12 Dec 2026). The product: the next kind of kit in turn that isn't crowded nearby (the variety rule), at or
    near its lowest tracked price, sold by 2+ UK retailers, never featured by a post within 14 days. Makes the post if
    the plan hasn't got it yet; the episode number counts the ones before it."""
    import tempfile
    from pathlib import Path
    import price_is_wrong as PW
    plan = load_plan()
    post = next((x for x in plan["posts"] if x["id"] == pid), None)
    if post is None:
        post = {"id": pid, "date": date_ or pid[:10], "slot": slot, "palette": "gold", "trend": None, "sound": None,
                "trendingFormats": [], "posted": {}, "quality": [], "planned": str(now().date()),
                "times": {"Instagram": f"{slot} (posts itself once ticked)", "TikTok": slot, "YouTube Shorts": slot,
                          "X": "09:30", "Bluesky": f"{slot} (posts itself once ticked)", "Pinterest": "20:30"}}
        plan["posts"].append(post)
        plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    day = date.fromisoformat(post["date"])
    ep = 1 + sum(1 for q in plan["posts"] if q.get("format") == "pwshow" and q["date"] < post["date"])
    used = set()
    for q in plan["posts"]:
        if q["id"] != pid and abs((date.fromisoformat(q["date"]) - day).days) <= 14:
            used.update(q.get("products") or [])
            used.add(_slug_of(q))
    used.discard(None)
    td = Path(tempfile.mkdtemp())
    m = img = None
    want = kind  # a kind John picked goes first; the rota is the fallback
    for k in range(len(PW.KINDS) + 1):
        if k == 0:
            if not want:
                continue
            kind = want
        else:
            kind = PW.KINDS[(ep - 1 + k - 1) % len(PW.KINDS)]
        if kit_crowded({"posts": [q for q in plan["posts"] if q["id"] != pid]}, day, {kind}):
            continue
        # the Editor's wider view (20 Dec 2026: EP1 was a driver after drivers on 20, 21, 24 and 25 Dec): skip a kind
        # that has already been the one product of 2+ posts in the fortnight around the episode
        solo = sum(1 for q in plan["posts"] if q["id"] != pid and abs((date.fromisoformat(q["date"]) - day).days) <= 14
                   and kit_of(q) == {kind})
        if solo >= 2:
            print(f"price is wrong: {kind} skipped ({solo} posts about one nearby)")
            continue
        m, img = carousel_pick(kind, used, must=r"^(?!.*(utility|single|driving|crossover))" if kind == "irons" else None)
        if m:
            break
    if not m:
        print("price is wrong: no product found"); return
    nm = m["name"] if len(m["name"]) <= 38 else short_name(m).rstrip("…")  # keep "Driver" etc. when it fits
    while len(nm) > 38 and " " in nm:
        nm = nm.rsplit(" ", 1)[0]
    pic = photo_file(img, td / f"{m['slug']}.png")
    r = PW.build(pid, ep, dict(m, name=nm), pic)
    link = f"{SITE}/prices/{m['slug']}/?utm_source=social&utm_medium=pwshow&utm_campaign=ep{ep}"
    ig = (f"#Ad The Price Is Wrong, episode {ep} \U0001F3AF One real piece of golf kit, three guesses from the Fourball. "
          "Put yours in the comments before Phil shows the answer. No googling \U0001F447\n\n"
          "The answer is today's lowest UK price we track, compared across multiple UK retailers. Link in bio.")
    tags = "#ThePriceIsWrong #golf #golfuk #golfbanter #guesstheprice #golfgear"
    post.update({"theme": "The Price Is Wrong", "style": "prebuilt", "format": "pwshow", "formatName": "Game show",
                 "objective": "comments", "series": "The Price Is Wrong", "ep": ep,
                 "hook": "The Price Is Wrong", "headline": f"The Price Is Wrong, episode {ep}", "sub": nm,
                 "link": link, "products": [m["slug"]], "hasPrices": True,
                 "card": f"/social/cards/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg", "video": video_url({"id": pid, "date": post["date"]}),
                 "captions": {"instagram": f"{ig}\n\n{tags}",
                              "tiktok": f"#Ad The Price Is Wrong, episode {ep}. One real piece of golf kit, three guesses. Yours in the comments, no googling. {tags} #golftok",
                              "youtube": {"title": f"The Price Is Wrong, episode {ep}: guess the golf price #golf #shorts",
                                          "description": f"{ig}\n{link}\n#golf #golfuk #shorts"},
                              "x": f"#Ad The Price Is Wrong, episode {ep} \U0001F3AF Three guesses from the Fourball. What's yours? No googling.\n{link}",
                              "pinterest": {"title": f"The Price Is Wrong, episode {ep}: guess the golf price", "description": ig[:480], "link": link},
                              "bluesky": f"#Ad The Price Is Wrong, episode {ep} \U0001F3AF Three guesses from the Fourball. What's yours? No googling.\n{link}"}})
    post.pop("slides", None)
    post["quality"] = []
    save_plan(plan)
    print("price is wrong built:", pid, f"EP{ep}", nm, money(r["price"]), r["guesses"], r["winner"], "wins")


def zero_fix_post(pid, ep, slot="19:30"):
    """Mode 'zfixpost:<ep>:<post id>': an episode of The Zero Fix (scripts/zero_fix.py), the weekly tips series
    (John, 21-22 Dec 2026), rendered with its theme tune and put in the plan. EP1: expensive v cheap balls for a
    slicer, today's prices. EP2: sway or turn, no kit."""
    import zero_fix as ZF
    plan = load_plan()
    post = next((x for x in plan["posts"] if x["id"] == pid), None)
    if post is None:
        post = {"id": pid, "date": pid[:10], "slot": slot, "palette": "gold", "trend": None, "sound": None,
                "trendingFormats": [], "posted": {}, "quality": [], "planned": str(now().date()),
                "times": {"Instagram": f"{slot} (posts itself once ticked)", "TikTok": slot, "YouTube Shorts": slot,
                          "X": "09:30", "Bluesky": f"{slot} (posts itself once ticked)", "Pinterest": "20:30"}}
        plan["posts"].append(post)
        plan["posts"].sort(key=lambda x: (x["date"], x.get("slot", "12:30")))
    tags = "#golf #golfuk #golftips #golfswing #TheZeroFix"
    if int(ep) == 1:
        r = ZF.build_ball(pid, 1)
        lo, hi = r["lo"], r["hi"]
        link = f"{SITE}/prices/{lo}/?utm_source=social&utm_medium=zerofix&utm_campaign=ep1"
        hook = "One of these costs you more lost balls"
        ig = (f"#Ad The Zero Fix, episode 1 \u26f3 One of these balls costs you more lost balls. Guess which, if you slice.\n\n"
              f"Spinny tour balls can curve more off the driver. Great for good players' wedges, not for a slice. "
              f"Today's lowest UK prices: {money(r['hiPrice'])} v {money(r['loPrice'])} a dozen, compared across UK retailers. "
              "And the real zero fix? Fix the slice. Next week: sway or turn. Save this one \U0001F516 Link in bio.")
        extra = {"products": [hi, lo], "hasPrices": True}
    else:
        ZF.build_sway(pid, int(ep))
        link = f"{SITE}/?utm_source=social&utm_medium=zerofix&utm_campaign=ep{ep}"
        hook = "Spot the mistake"
        ig = (f"The Zero Fix, episode {ep} \u26f3 Spot the mistake. His head slides away from the ball: that's a sway, and "
              "it leaks power and thins your strikes. Turn round your spine instead.\n\n"
              "The free drill: set a chair just outside your right hip and turn back without bumping it. No kit needed. "
              "Save this one for the range \U0001F516")
        extra = {"products": [], "hasPrices": False}
    post.update({"theme": "The Zero Fix", "style": "prebuilt", "format": "zerofix", "formatName": "Tips",
                 "objective": "saves", "series": "The Zero Fix", "ep": int(ep), "hook": hook,
                 "headline": f"The Zero Fix, episode {ep}", "sub": hook, "link": link,
                 "card": f"/social/thumbs/{pid}.jpg", "thumb": f"/social/thumbs/{pid}.jpg",
                 "video": video_url({"id": pid, "date": post["date"]}),
                 "captions": {"instagram": f"{ig}\n\n{tags}",
                              "tiktok": f"{ig.split(chr(10))[0]} {tags} #golftok",
                              "youtube": {"title": f"The Zero Fix, episode {ep}: {hook.lower()} #golf #shorts",
                                          "description": f"{ig}\n{link}\n#golf #golftips #shorts"},
                              "x": f"{ig.split(chr(10))[0]}\n{link}",
                              "pinterest": {"title": f"The Zero Fix, episode {ep}: {hook}", "description": ig[:480], "link": link},
                              "bluesky": f"{ig.split(chr(10))[0]}\n{link}"}}, **extra)
    post.pop("slides", None)
    post["quality"] = []
    save_plan(plan)
    write_pack(plan)
    print("zero fix post:", pid, "EP", ep)


def guess_films():
    """Mode 'gf': (re)makes every coming Higher or lower? post as an arcade game-show film (scripts/guess_film.py),
    on the beat of its own chiptune track, from today's price (18 Dec 2026: the still guess card was STATIC)."""
    import guess_film as GF
    plan = load_plan()
    today = str(now().date())
    by_name = {m["name"]: m["slug"] for m in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]}
    for p in plan["posts"]:
        th = (p.get("src") or {}).get("theme") or {}
        g = (th.get("styles") or {}).get("guess")
        if p["date"] < today or p.get("style") != "guess" or not g or p.get("skipped") or g["name"] not in by_name:
            continue
        r = GF.main(p["id"], by_name[g["name"]], g["line"], th["image"], fetch=fetch_image)
        if r["line"] != float(g["line"]):  # the price moved: the captions ask about the new line
            old, new = f"£{g['line']:,.0f}", f"£{r['line']:,.0f}"
            p["captions"] = json.loads(json.dumps(p["captions"], ensure_ascii=False).replace(old, new))
            g["line"] = r["line"]
        p["style"] = "prebuilt"
        p.pop("quality", None)
        print("guess film:", p["id"])
    save_plan(plan)


def hf_trial(style="cartoon"):
    """Mode 'hftrial': the HyperFrames trial (19 Dec 2026). Renders Sat 26 Dec's 'Golfer truths' post as a
    HyperFrames film under its own name (2026-12-26-sat-hf.mp4, with its own cover and card) so John can compare it
    with the current one. The plan is left alone until he picks."""
    import hf_truth_film as HT
    plan = load_plan()
    p = next(x for x in plan["posts"] if x["id"] == "2026-12-26-sat")
    th = p["src"]["theme"]
    tr = th["styles"]["truth"]
    name = "2026-12-26-sat-hf" if style == "cartoon" else "2026-12-26-sat-photo"
    HT.build(name, th["link"].rstrip("/").split("/")[-1], th["image"], tr["setup"], tr["deadpan"], fetch=fetch_image, style=style)


def hf_truth_post(pid):
    """Mode 'hftruth:<post id>': makes a 'Golfer truths' post as the photo-real HyperFrames film (John's pick,
    19 Dec 2026: his tee and fairway photos, real balls, a gentle ukulele track) under the post's own name, so it
    becomes the scheduled video, cover and card. The post turns prebuilt so nothing re-renders it."""
    import hf_truth_film as HT
    plan = load_plan()
    p = next(x for x in plan["posts"] if x["id"] == pid)
    th = p["src"]["theme"]
    tr = th["styles"]["truth"]
    HT.build(pid, th["link"].rstrip("/").split("/")[-1], th["image"], tr["setup"], tr["deadpan"], fetch=fetch_image, style="photo")
    p["style"] = "prebuilt"
    p["aiLabel"] = True  # photo-real library tee and fairway shots
    p.pop("quality", None)
    save_plan(plan)


if __name__ == "__main__":
    mode = (sys.argv[1] if len(sys.argv) > 1 else "plan").lower()
    if mode.startswith("hftruth:"):  # "hftruth:<post id>"
        hf_truth_post(mode.split(":", 1)[1])
        mode = "skip"
    if mode.startswith("zfixpost:"):  # "zfixpost:<ep>:<post id>": render a Zero Fix episode and put it in the plan
        _a = mode.split(":")
        zero_fix_post(_a[2], _a[1])
        mode = "skip"
    if mode.startswith("zfix:"):  # "zfix:<ep>:<post id>": render a Zero Fix episode (scripts/zero_fix.py) to social-videos/
        import zero_fix as ZF
        _a = mode.split(":")
        (ZF.build_ball if _a[1] == "1" else ZF.build_sway)(_a[2], int(_a[1]))
        mode = "skip"
    if mode.startswith("pwep:"):  # "pwep:<post id>[:<kind>]": an episode of The Price Is Wrong (scripts/price_is_wrong.py)
        _a = mode.split(":")
        price_is_wrong_post(_a[1], kind=_a[2] if len(_a) > 2 else None)
        mode = "skip"
    if mode.startswith("fbvoice:"):  # "fbvoice:<scene>[,<scene>]": record The Fourball's new lines (scripts/fourball_voices.py)
        import fourball_voices
        fourball_voices.record({int(x) for x in mode.split(":", 1)[1].split(",")})
        mode = "skip"
    if mode.startswith("show:"):  # "show:<date>[,<date>...]": a January show (scripts/social_shows.py)
        show_now(mode.split(":", 1)[1])
        mode = "skip"
    if mode.startswith("cpro:"):  # "cpro:<post id>": a premium carousel (scripts/carousel_pro.py)
        _pid = mode.split(":", 1)[1]
        (carousel_sale(_pid) if _pid.endswith("-sale") else carousel_excuses(_pid) if _pid.endswith("-excuses") else carousel_groupchat(_pid) if _pid.endswith("-chat") else carousel_newused(_pid) if _pid.endswith("-newused") else carousel_start(_pid) if _pid.endswith("-start") else carousel_budget(_pid, slot="12:30" if _pid.endswith("-payday") else "19:30") if re.search("budget|payday", _pid) else carousel_gameshow(_pid) if _pid.endswith("-pw")
         else carousel_glass(_pid) if "res" in _pid.split("-")[-1] else carousel_fourball(_pid))
        mode = "skip"
    if mode == "button":  # The Fourball's end sting, recorded once and kept (scripts/social_shows.py)
        SH.record_button()
        mode = "skip"
    if mode == "tracks":  # one kept track in each of the carousels' upbeat styles (scripts/moving_first.py)
        MF.keep_tracks()
        mode = "skip"
    if mode.startswith("move:"):  # "move:<post id>=<date>[@slot][,...]"
        move_posts(mode.split(":", 1)[1])
        mode = "skip"
    if mode.startswith("ps:"):  # "ps:<post id>[,<post id>]": just these price-story films
        price_story_films([x.strip() for x in mode.split(":", 1)[1].split(",") if x.strip()])
        mode = "skip"
    if mode.startswith("hhrender:"):  # "hhrender:<id>[,<id>...]"
        for _pid in mode.split(":", 1)[1].split(","):
            hh_render(_pid)
        mode = "skip"
    if mode.startswith("redata:"):  # "redata:<post id>": re-render a data carousel (its cover and figures)
        remake_data(mode.split(":", 1)[1]); mode = "skip"
    if mode.startswith("rebuild:"):  # "rebuild:<post id>[,<post id>...]": re-render posts from their scripts as they now stand
        for _pid in [x.strip() for x in mode.split(":", 1)[1].split(",") if x.strip()]:
            try:  # one at a time, so a run can re-make several (GitHub keeps only one queued run per branch)
                print("rebuilt:", rebuild_post(_pid, [], rebuild=True))
            except Exception as e:
                print("rebuild failed, the post keeps its video:", _pid, e)
        mode = "skip"
    if re.fullmatch(r"hhtest\d+", mode):  # e.g. "hhtest5": a voiced test of EP5 (Run workflow can't set HH_EP)
        os.environ["HH_EP"], mode = mode[6:], "hhtest"
    {"plan": lambda: (plan_week(), refresh_pro_carousels()), "moment": lambda: (moment(), freshen_prices()), "freshen": lambda: freshen_prices(int(os.environ.get("FRESHEN_DAYS", "2"))), "door": door, "skip": lambda: print("nothing to do"), "post": post_today, "post1230": lambda: post_today(slot="12:30"), "sound": add_sound_to_week, "resound": lambda: add_sound_to_week(redo=True), "remake": remake_guess, "hishers": his_hers_now, "revoice": revoice_his_hers,
     "pack": lambda: write_pack(load_plan()), "bagfilm": bag_film, "teamfilm": team_film, "addfilm": add_film, "reupload": reupload_films, "reproduct": reproduct, "teamvoice": lambda: __import__("team_narration").main(), "hhtest": his_hers_test, "advcover": advent_cover, "doorfix": door_fix, "ttcuts": tiktok_cuts_upcoming, "ttwhole": tiktok_whole_cuts, "door25": lambda: __import__("advent_finale").main(fetch=fetch_image), "bb": budget_bougie_films, "ps": price_story_films, "cf": community_films, "gf": guess_films, "hftrial": hf_trial, "hfphoto": lambda: hf_trial("photo"), "hhfix": his_hers_fix, "truthfix": truth_fix, "endlines": end_lines, "lowfix": low_fix,
     "preflight": preflight, "replies": dm_replies}[mode]()
    _named = sys.argv[1] if len(sys.argv) > 1 else ""
    if ":" in _named and not _named.startswith("hhrender"):
        try:  # a post remade by name was made with today's prices
            import price_guard as PG
            _plan = load_plan()
            for _p in _plan["posts"]:
                if _p["id"] in _named or (_named.startswith("show:") and _p["date"] in _named):
                    PG.stamp(_p, again=True)
            save_plan(_plan)
        except Exception as e:
            print("price stamp skipped:", e)
        try:  # and if the Editor had held it, he looks again (27 Dec 2026: a remade "Start golf" stayed held for good)
            ask_editor_again([_p["id"] for _p in load_plan()["posts"] if _p["id"] in _named])
        except Exception as e:
            print("couldn't ask the Editor to look again:", e)
    if mode not in ("preflight", "replies"):  # "skip" too: one-off builds (cpro:, show:, ps:) end as skip, and their post needs its box (25 Dec 2026)
        try:
            ensure_tick_boxes(load_plan())  # every coming post always has a box to tick (6 Dec 2026)
        except Exception as e:
            print("tick-box check skipped:", e)  # pack: just rebuild social/pack/ (ticks, merges, holds)
    if mode not in ("preflight", "replies"):
        try:  # every film made in this run also gets its short, looping TikTok cut (scripts/tiktok_cut.py)
            tiktok_cuts_pass()
        except Exception as e:
            print("TikTok cuts skipped:", e)
