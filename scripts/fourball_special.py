"""Renders a one-off Fourball special from data/fourball-specials.json into social-videos/<pid>.mp4 (Claude, 12 Dec 2026).
The finished film is copied to assets/social/launch/ and queued as a prebuilt post; run the content engine with mode
addfilm to put it in its week. Run from the repo root: python scripts/fourball_special.py"""
import sys, json, random, subprocess, os
sys.path.insert(0, "scripts")
os.environ.pop("GITHUB_ACTIONS", None)
from datetime import date
import agent_content as C, agent_social as S, agent_video as V
SEQ = json.load(open("data/fourball-specials.json"))["specials"][0]
q = SEQ["sequence"]
sc = {k: q[k] for k in ("top", "shots", "lines", "end", "counter", "top_y", "cover") if k in q}
sc.update({"hook": S.strip_marks(q["title"]), "thumb": S.strip_marks(q.get("thumb", q["title"]))})
cv = q["cover"]
th = {"theme": "The Fourball", "format": "sketch", "series": "The Fourball", "ep": None, "link": SEQ["link"], "image": None, "name": "",
      "headline": S.strip_marks(q["title"]), "sub": "",
      "styles": {"sequence": dict(sc, outro={"tool": "special", "lead": cv["names"][0], "line": cv.get("outro_line"),
                                             "screen": cv.get("outro_screen"), "tag": cv.get("outro_tag"), "url": cv.get("outro_url")})},
      "ig": "x", "x": "x", "tt": "x", "keywords": "golf humour, golf sketch"}
day = date.fromisoformat(SEQ["date"]); pid = SEQ["pid"]
L = C.load_learning()
script = C.build_script(th, "sequence", dict(th["styles"]["sequence"]), L, random.Random(pid), None)
post = C.build_post(day, th, "sequence", script, "brand" if "brand" in V.PALETTES else next(iter(V.PALETTES)), pid, None, C.load_social(), None)
path = C.VIDEOS / f"{pid}.mp4"
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout or 0)
V.add_sound("sequence", dict(q, outro=True), dur, path)
print("dur", dur, "audio", C._has_audio(path))
print(json.dumps({k: post.get(k) for k in ("card", "thumb", "hook", "editor")}, default=str))
