"""Game master: keeps Wild Nine fair, fresh and clean.

The problem it solves: daily games die when courses feel stale, unfair or
overrun by cheats, and keeping one fresh is a full-time job.

Daily (.github/workflows/agent-gamemaster.yml):
  1. Reads anonymous hole-by-hole results for the last 7 days from the worker
     (/wn/stats, protected by the ALERTS_SECRET) and rebuilds each day's
     course from the live game file (scripts/agent_course.mjs), so it knows
     the par and type of every hole.
  2. Difficulty: the fun zone is a typical round of about +2 to +4 over nine.
     It measures the average and each hole type (gale, island, frost...) and
     proposes small, capped tuning for days 2 to 8 ahead: fairway width, wind,
     slope, green size. Future days only, so everyone playing a given day
     always gets the same course. The tuning goes in the game page's
     WN_TUNING block through the Fix pack.
  3. Fair play: scores that look impossible (well under par, or a grid that
     doesn't add up to a real round) are proposed for hiding from the
     leaderboards.
  4. Nicknames: the worker already turns obviously offensive names into
     "Golfer"; anything subtler that slips through is proposed for renaming.
     Moderation goes in data/wild-nine-moderation.json through the Fix pack.
  5. Notes: the hardest and easiest hole types, the week's best round and
     aces go into data/agents/gamemaster-report.json (for the weekly review
     and the content engine).

Nothing changes until the owner approves the Fix pack.
"""
import json
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from agent_common import (ROOT, save_report, http, now, pack_note)

WORKER = os.environ.get("ALERTS_WORKER_URL") or "https://golfpriceai-alerts.golfpriceai.workers.dev"
GAME = ROOT / "play" / "wild-nine" / "index.html"
MOD = ROOT / "data" / "wild-nine-moderation.json"
EPOCH = date(2026, 11, 1)  # worker day 1
TARGET = (2.0, 4.0)        # a fun nine: a couple over par on average
MIN_ROUNDS = 40            # don't tune on thin data
FAST_ROUNDS = 10           # ...unless rounds are this many and miles off target (28 Nov 2026: avg -5.3 on 7 rounds;
                           # 30 Nov: still -6 on 10 rounds, so act at 10)
ESCALATE_ROUNDS = 5        # ...or this many, only to move from the double step to the caps when still miles too easy
FAST_GAP = 4.0             # strokes outside the target band that count as miles off
DOUBLE = {"hw": 0.9, "wind": 4, "slope": 1.12, "GR": 0.92}   # the double step
CAPS = {"hw": 0.8, "wind": 6, "slope": 1.25, "GR": 0.85}     # the engine's own limits (play/wild-nine cl())


def already_double(st):
    """True when the courses in the stats window were (mostly) played with at least the double step."""
    try:
        cur = json.loads(re.search(r"window\.WN_TUNING=(\{.*?\});</script>", GAME.read_text(encoding="utf-8"), re.S).group(1))
    except Exception:
        return False
    days = cur.get("days", {})
    played = [str(seed_for(d["day"])) for d in st.get("days", []) if d.get("grids")]
    tuned = [sd for sd in played if days.get(sd, {}).get("hw", 1) <= DOUBLE["hw"]]
    # today's and tomorrow's courses are kept in the page; older days are pruned, so also accept
    # "every course from today onwards already carries the double step" as evidence
    ahead = [v for k, v in days.items() if v.get("hw", 1) <= DOUBLE["hw"]]
    return (played and len(tuned) * 2 >= len(played)) or (len(ahead) >= 5)
SUSPECT_WORDS = re.compile(r"(sex|porn|nob|knob|tit|bum|arse|ass\b|cum|jizz|spunk|willy|fanny|bellend|minge|tosser|retard|spaz|gay|homo|paki|n[i1]gg|kike|chink|coon)", re.I)


def seed_for(day):
    d = EPOCH + timedelta(days=day - 1)
    return int(d.strftime("%Y%m%d"))


def courses(seeds):
    if not seeds:
        return {}
    try:
        out = subprocess.run(["node", "scripts/agent_course.mjs", *map(str, seeds)], cwd=ROOT, capture_output=True, text=True, timeout=120)
        return json.loads(out.stdout or "{}")
    except Exception as e:
        print("course reader failed:", e)
        return {}


def load_json(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def main():
    key = os.environ.get("ALERTS_SECRET")
    if not key or not GAME.exists():
        save_report("gamemaster-report.json", {"about": "Game master: waiting for Wild Nine to be live and the ALERTS_SECRET to be available.", "status": "waiting"})
        print("waiting: game not live or no key"); return
    s, _, txt = http(f"{WORKER}/wn/stats?days=7", headers={"x-agent-key": key})
    if s != 200:
        save_report("gamemaster-report.json", {"about": "Game master: the worker's stats feed isn't answering yet (deploy the new worker).", "status": "waiting", "http": s})
        print("stats feed not ready:", s); return
    st = json.loads(txt)
    # A quiet week (7 rounds on 6 Dec) never reaches FAST_ROUNDS, so the game
    # stayed about 6 under par for three weeks with no tuning. When the week is
    # thin, read the last 28 days instead: same rules, more rounds (7 Dec 2026).
    week_rounds = sum(len(d.get("grids", [])) for d in st.get("days", []))
    if week_rounds < FAST_ROUNDS:
        s28, _, txt28 = http(f"{WORKER}/wn/stats?days=28", headers={"x-agent-key": key})
        if s28 == 200:
            st28 = json.loads(txt28)
            if sum(len(d.get("grids", [])) for d in st28.get("days", [])) > week_rounds:
                st = {**st, "days": st28.get("days", [])}
    days = st.get("days", [])
    cs = courses([seed_for(d["day"]) for d in days])
    by_mod, rounds_tp, total = defaultdict(list), [], 0
    best = None
    aces = 0
    for d in days:
        c = cs.get(str(seed_for(d["day"])))
        if not c:
            continue
        pars = [h["par"] for h in c["holes"]]
        for g in d["grids"]:
            if len(g) != 9:
                continue
            sc = [int(ch, 36) for ch in g]
            if any(x < 1 for x in sc):
                continue
            total += 1
            tp = sum(sc) - sum(pars)
            rounds_tp.append(tp)
            if best is None or tp < best[0]:
                best = (tp, d["day"])
            for h, x in zip(c["holes"], sc):
                by_mod[h["mod"]].append(x - h["par"])
                aces += x == 1
    avg = round(statistics.mean(rounds_tp), 2) if rounds_tp else None
    mod_avg = {m: round(statistics.mean(v), 2) for m, v in by_mod.items() if len(v) >= 20}
    overall_hole = statistics.mean([x for v in by_mod.values() for x in v]) if by_mod else 0

    # difficulty tuning for future days (2 to 8 days ahead), small steps, capped
    tuning, why = None, ""
    far_off = avg is not None and (avg < TARGET[0] - FAST_GAP or avg > TARGET[1] + FAST_GAP)
    # Escalation can't wait for a busy week (weekly review, 21 Dec 2026): the caps were due on 14 Dec, but only 5
    # rounds came in, under FAST_ROUNDS, so nothing was proposed and the average slid again (-7.1 to -8). When the
    # courses being played already carry the double step and rounds are still miles too easy, 5 rounds are enough
    # to move to the caps (the direction has been the same for four weeks running).
    escalate = (avg is not None and total >= ESCALATE_ROUNDS and avg < TARGET[0] - FAST_GAP and already_double(st))
    if avg is not None and (total >= MIN_ROUNDS or (total >= FAST_ROUNDS and far_off) or escalate):
        g = {}
        if avg > TARGET[1]:
            g, why = {"hw": 1.06, "wind": -2, "GR": 1.05}, f"rounds are averaging +{avg}, a bit too hard"
        elif avg < TARGET[0] - FAST_GAP:
            # miles too easy: a double step (the bot adds about 2.6 strokes a round with it, against about
            # 0.9 for the small step; humans were 9 under target on 30 Nov). Still inside the engine's caps.
            g, why = dict(DOUBLE), f"rounds are averaging {avg:+}, far too easy"
            # The double step was the same every day, so it never compounded: courses carried it from
            # 4 Dec and rounds still averaged about 7 under par (weekly review, 14 Dec 2026). If the
            # courses being played already carry it and rounds are still miles off, go to the engine's caps.
            if already_double(st):
                g, why = dict(CAPS), f"rounds are still averaging {avg:+} on courses that already had the double step, so tuning goes to the engine's caps"
        elif avg < TARGET[0]:
            g, why = {"hw": 0.95, "wind": 2, "slope": 1.06}, f"rounds are averaging {avg:+}, a bit too easy"
        mods = {}
        for m, a in mod_avg.items():
            if a - overall_hole > 0.6:
                mods[m] = {"hw": 1.08, "wind": -2, "GR": 1.06}
            elif a - overall_hole < -0.4:
                mods[m] = {"hw": 0.94, "wind": 2}
        if g or mods:
            tuning = {**g, **({"mods": mods} if mods else {})}
    proposed_days = []
    # Hold the line on quiet weeks (weekly review, 28 Dec 2026): the page's tuning ran out on 21 Dec and too few
    # rounds came in to propose more, so every course since has been back at the untuned (far too easy) default.
    # With no new proposal, carry the latest approved tuning on to the days ahead; it never gets easier this way.
    carry = False
    if not tuning:
        try:
            cur0 = json.loads(re.search(r"window\.WN_TUNING=(\{.*?\});</script>", GAME.read_text(encoding="utf-8"), re.S).group(1))
            last_key = max(cur0.get("days", {}), key=int) if cur0.get("days") else None
            if last_key and (avg is None or avg < TARGET[0]):
                tuning, carry = {k: v for k, v in cur0["days"][last_key].items() if k != "mods"}, True
                why = "no new reading this week, so the last approved tuning carries on rather than courses going back to the easy default"
        except Exception:
            pass
    if tuning:
        html = GAME.read_text(encoding="utf-8")
        hit = re.search(r"window\.WN_TUNING=(\{.*?\});</script>", html, re.S)
        if hit:
            cur = json.loads(hit.group(1))
            today = st.get("today") or (now().date() - EPOCH).days + 1
            keep = {k: v for k, v in cur.get("days", {}).items() if int(k) >= seed_for(today)}
            for ahead in range(2, 9):
                sd = str(seed_for(today + ahead))
                # unplayed future days take a stronger step too, or an escalation would wait a week to land
                stronger = sd in keep and tuning.get("hw", 1) < keep[sd].get("hw", 1)
                if sd not in keep or stronger:
                    keep[sd] = tuning
                    proposed_days.append(sd)
            if proposed_days:
                new = html[:hit.start(1)] + json.dumps({"days": keep}, separators=(",", ":")) + html[hit.end(1):]
                GAME.write_text(new, encoding="utf-8")
                hard = ", ".join(f"{m} ({a:+})" for m, a in sorted(mod_avg.items(), key=lambda x: -x[1])[:2])
                pack_note("play/wild-nine/index.html", f"Tune Wild Nine courses for the next {len(proposed_days)} days: {why or 'some hole types are out of line'}. "
                                                      f"Hardest hole types: {hard}. Small, capped changes to fairway width, wind and greens; past and today's courses are untouched.")

    # fair play and nicknames
    mod = load_json(MOD, {"hidePids": [], "renameNicks": []})
    new_hide = [o for o in st.get("outliers", []) if o["pid"] not in mod["hidePids"]]
    new_nicks = [n["nick"] for n in st.get("nicks", []) if n.get("nick") and SUSPECT_WORDS.search(n["nick"].replace("0", "o").replace("1", "i"))
                 and n["nick"].lower() not in {x.lower() for x in mod["renameNicks"]}]
    if new_hide or new_nicks:
        mod["hidePids"] = sorted(set(mod["hidePids"]) | {o["pid"] for o in new_hide})
        mod["renameNicks"] = sorted(set(mod["renameNicks"]) | set(new_nicks))
        mod["about"] = "Approved through the Fix pack. The worker hides these scores and shows these nicknames as 'Golfer'."
        MOD.write_text(json.dumps(mod, indent=1) + "\n", encoding="utf-8")
        parts = []
        if new_hide:
            parts.append(f"hide {len(new_hide)} score(s) that look impossible (e.g. {new_hide[0]['nick']}: {new_hide[0]['tp']:+} on day {new_hide[0]['day']})")
        if new_nicks:
            parts.append(f"rename {len(new_nicks)} nickname(s) to 'Golfer': {', '.join(new_nicks[:5])}")
        pack_note("data/wild-nine-moderation.json", "Wild Nine fair play: " + "; ".join(parts) + ".")

    rep = save_report("gamemaster-report.json", {
        "about": "Game master: Wild Nine difficulty, fair play and nicknames over the last 7 days (anonymous).",
        "roundsAnalysed": total, "averageToPar": avg, "target": f"+{TARGET[0]:g} to +{TARGET[1]:g}",
        "holeTypes": dict(sorted(mod_avg.items(), key=lambda x: -x[1])),
        "aces": aces, "acesPer100Holes": round(aces * 100 / max(1, total * 9), 1), "bestRound": {"toPar": best[0], "day": best[1]} if best else None,
        "tuningProposedForDays": proposed_days, "tuning": tuning,
        "atCaps": bool(tuning and tuning.get("hw") == CAPS["hw"]),
        "note": ("Tuning is at the engine's caps. If rounds are still more than 4 under the target a week later, "
                 "difficulty needs a design change (cup size, putting assist or par), which is John's call."
                 if tuning and tuning.get("hw") == CAPS["hw"] else ""),
        "scoresToHide": len(new_hide), "nicknamesToRename": len(new_nicks),
        "status": "ok" if not (proposed_days or new_hide or new_nicks) else "attention",
    })
    print(json.dumps({k: rep[k] for k in ("roundsAnalysed", "averageToPar", "aces", "tuningProposedForDays", "scoresToHide", "nicknamesToRename")}))


if __name__ == "__main__":
    main()
