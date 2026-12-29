"""Records The Fourball's lines in John's five voices, and times every word (mode "fbvoice:<scene>[,<scene>]").

A shot with a "line" and an "act" (the words with ElevenLabs acting tags) and no mp3 yet gets recorded: two takes, checked
with open-source Whisper against "say". The take that says the right words wins; if neither does, nothing is saved and the
log says so. "redo": true records a line again; the old mp3 stays until a new take passes. "at" (when each word is said) is written back, so the words land with the voice. Needs ELEVENLABS_API_KEY.
"""
import difflib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data" / "fourball-scenes.json", ROOT / "assets" / "social" / "audio" / "fourball"


def pcm(path, sr=16000):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def plain(words):
    """Bare lower-case words. Whisper writes "41" for "Forty-one", so numbers under 100 are spelt out the same way."""
    out = []
    for w in words:
        w = re.sub(r"[^a-z0-9]", "", w.lower())
        if w.isdigit() and int(w) < 100:
            n = int(w)
            w = ONES[n] if n < 20 else TENS[n // 10] + (ONES[n % 10] if n % 10 else "")
        out.append(w.replace("witch", "which"))  # they sound the same
    return out


def timing(say, heard, start):
    """When each word of `say` is spoken. heard = [(word, start)]. Words Whisper spelt differently are placed between their neighbours."""
    want, got = plain(say.split()), plain([w for w, _ in heard])
    at = [None] * len(want)
    for a, b, n in difflib.SequenceMatcher(None, want, got, autojunk=False).get_matching_blocks():
        for k in range(n):
            at[a + k] = heard[b + k][1]
    if "".join(want) == "".join(got) and len(want) != len(got):  # right words, run together ("Which mate?" heard as "Witchmate")
        a, b = heard[0][1], heard[-1][1] + .35
        return [round(max(0, a - start) + (b - a) * i / len(want), 2) for i in range(len(want))], 1.0
    known = [i for i, t in enumerate(at) if t is not None]
    if not known:
        return None, 0
    for i, t in enumerate(at):
        if t is None:
            lo, hi = max((k for k in known if k < i), default=None), min((k for k in known if k > i), default=None)
            at[i] = at[hi] - .22 * (hi - i) if lo is None else at[lo] + .22 * (i - lo) if hi is None else at[lo] + (at[hi] - at[lo]) * (i - lo) / (hi - lo)
    out = []
    for t in at:  # never backwards, measured from where social_shows trims the clip
        out.append(round(max(t - start, 0, out[-1] if out else 0), 2))
    return out, len(known) / max(len(want), len(got))  # extra words count against it too


def record(which):
    d = json.loads(DATA.read_text(encoding="utf-8"))
    todo = [(sc, sh) for sc in d["scenes"] if sc["n"] in which for sh in sc["shots"] if sh.get("act") and (sh.get("redo") or not (OUT / f"{sh['line']}.mp3").exists())]
    if not todo:
        print("nothing to record")
        return
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper"], check=True)
    from faster_whisper import WhisperModel
    ears, st = WhisperModel("small.en", compute_type="int8"), d["characters"]["settings"]
    OUT.mkdir(parents=True, exist_ok=True)
    bad = 0
    for sc, sh in todo:
        voice, best = d["voices"][sh["line"].split("-")[1]], None
        for stab in (st["stability"], .2):
            body = {"text": sh["act"], "model_id": st["model"], "voice_settings": {"stability": stab, "similarity_boost": st["similarity_boost"], "style": st["style"]}}
            req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128", data=json.dumps(body).encode(),
                                         headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
            try:
                mp3 = urllib.request.urlopen(req, timeout=120).read()
            except Exception as e:
                print("couldn't record", sh["line"], getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:200])
                continue
            tmp = OUT / f"_{sh['line']}.mp3"
            tmp.write_bytes(mp3)
            x = pcm(tmp)
            tmp.unlink()
            loud = np.where(np.abs(x) > .015)[0]
            seg, _ = ears.transcribe(x, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
            heard = [(w.word.strip(), w.start) for s in seg for w in s.words]
            at, right = timing(sh["say"], heard, max(0, loud[0] / 16000 - .04) if len(loud) else 0)
            print(f"{sh['line']} (stability {stab}): {right:.0%} right, {len(x) / 16000:.1f}s | {' '.join(w for w, _ in heard)}")
            if at and (best is None or right > best[0]):
                best = (right, mp3, at)
            if right == 1:
                break
        if best and best[0] >= .7:
            (OUT / f"{sh['line']}.mp3").write_bytes(best[1])
            if sh.get("cutins") and len(sh.get("at") or []) == len(best[2]):  # cutaway pictures stay on the words they belong to
                sh["cutins"] = [[round(float(np.interp(t, sh["at"], best[2])), 2) for t in c[:2]] + c[2:] for c in sh["cutins"]]
            sh["at"] = best[2]
            sh.pop("redo", None)
        else:
            bad += 1
            print("NOT SAVED", sh["line"])
    DATA.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"recorded {len(todo) - bad} of {len(todo)} lines")


if __name__ == "__main__":
    record({int(x) for x in sys.argv[1].split(",")})
