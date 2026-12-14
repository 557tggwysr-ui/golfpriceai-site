"""The Team film: narration over the six heroes (John, 14 Dec 2026: "add more narration, talking through each of the
team and what they do. Otherwise it feels empty").

Mode 'teamvoice' (in the workflow, where the ElevenLabs key lives):
  - reads the six hero lines in Atlas, the film's own trailer narrator, and lays each one in as its hero's name card lands,
    with the music dipped under the words;
  - writes assets/social/heist/tests/the-team-narrated.mp4 for John to watch, and team-voice-check.m4a: the film's own
    "Every golfer faces it" followed by Atlas reading the same line, so he can hear the voice is the same.
Nothing goes live until John approves: then the narrated cut replaces assets/social/launch/the-team.mp4 and mode
'reupload' swaps it into the 19 Dec post.
"""
import subprocess
import tempfile
import wave
from pathlib import Path

import agent_heist as HH

ROOT = Path(__file__).resolve().parent.parent
FILM = ROOT / "assets/social/launch/the-team.mp4"
OUT = ROOT / "assets/social/heist/tests"
VOICE = "zfWx5IjUaWGWTId9hv9t"  # Atlas: the narrator John used for the film in OpenMontage
# Fitted to the film's own narration (John, 14 Dec: "make sure it aligns with the rest"): the existing lines run
# 0.5-12.3 s ("Every golfer faces it" ... "But you're not alone") and 30.0 s on ("Six tools. One job."), so the heroes
# get the quiet between, in the same short, declarative trailer style. (start, must end by, line)
LINES = [
    (12.45, 14.0, "The Tracker."),
    (14.15, 17.4, "The Historian. Knows a real deal."),
    (17.6, 20.9, "The Truth-Teller, calls out fake sales."),
    (21.1, 24.4, "The Watcher. Never misses a drop."),
    (24.6, 27.9, "The Scout, finds it back in stock."),
    (27.9, 29.98, "The Captain, your whole bag.", 0.12),  # tightest slot: Scout ends ~27.8, "Six tools" starts 30.0
]


def _cap_pauses(path, longest=0.3):
    """Shortens any pause inside a line to `longest` seconds: Atlas leaves long dramatic gaps that don't fit a 3 s hero."""
    import numpy as np
    with wave.open(str(path)) as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    if ch != 1 or sw != 2:
        return
    win = int(0.02 * sr)
    loud = np.array([np.abs(x[i:i + win]).max() > 32768 * 0.03 for i in range(0, len(x), win)])
    keep, run = [], 0
    for i, l in enumerate(loud):
        run = 0 if l else run + 1
        if run * win <= longest * sr:
            keep.append(x[i * win:(i + 1) * win])
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.concatenate(keep).tobytes())


def _len(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    clips = []
    for i, (at, end, text, *pause) in enumerate(LINES):
        slot = end - at
        wav = tmp / f"line{i}.wav"
        n = HH._trim_silence(wav, HH.say_eleven(text, VOICE, wav))
        if not n:
            raise SystemExit("no voice: is ELEVENLABS_API_KEY set?")
        _cap_pauses(wav, *(pause or [0.3]))
        n = _len(wav)
        if n > slot:  # a touch quicker (never more than 10%, or Atlas stops sounding like Atlas)
            fast = tmp / f"line{i}f.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af", f"atempo={min(1.12, n / slot):.3f}", str(fast)], check=True)
            wav, n = fast, _len(fast)
        if n > slot + 0.05:
            print(f"  WARNING: runs {n - slot:.2f}s past its slot")
        print(f"{at:5.2f}s  {n:.2f}s  {text}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(OUT / f"team-line-{i + 1}.m4a")], check=True)
        clips.append((at, n, wav))

    # the check: the film's own first line, a beat of silence, then Atlas reading it
    ref = tmp / "ref.wav"
    HH._trim_silence(ref, HH.say_eleven("Every golfer faces it.", VOICE, ref))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0", "-t", "3.2", "-i", str(FILM), "-f", "lavfi", "-t", "0.8",
                    "-i", "anullsrc=r=44100:cl=stereo", "-i", str(ref), "-filter_complex",
                    "[0:a]aresample=44100,aformat=channel_layouts=stereo[a];[2:a]aresample=44100,aformat=channel_layouts=stereo[c];"
                    "[a][1:a][c]concat=n=3:v=0:a=1[o]", "-map", "[o]", "-c:a", "aac", "-b:a", "160k",
                    str(OUT / "team-voice-check.m4a")], check=True)

    # the mix: the film's sound dipped about 9 dB under each line, the lines laid on top
    duck = "+".join(f"between(t,{at - 0.15:.2f},{at + n + 0.2:.2f})" for at, n, _ in clips)
    inputs, chains, labels = ["-i", str(FILM)], [], []
    for i, (at, n, wav) in enumerate(clips):
        inputs += ["-i", str(wav)]
        chains.append(f"[{i + 1}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.6,adelay={int(at * 1000)}:all=1[v{i}]")
        labels.append(f"[v{i}]")
    graph = (f"[0:a]aresample=44100,volume='if({duck},0.35,1)':eval=frame[m];" + ";".join(chains) + ";"
             + "[m]" + "".join(labels) + f"amix=inputs={len(clips) + 1}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(OUT / "the-team-narrated.mp4")], check=True)
    print("made", OUT / "the-team-narrated.mp4", "and", OUT / "team-voice-check.m4a")


if __name__ == "__main__":
    main()
