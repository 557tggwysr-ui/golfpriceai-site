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
FILM = ROOT / "assets/social/launch/the-team-original.mp4"  # ALWAYS the untouched film: building on an already
# narrated copy stacked old takes under new ones (heard as words repeating, 14 Dec 2026)
SHIP = ROOT / "assets/social/launch/the-team.mp4"  # what the 19 Dec post uses
OUT = ROOT / "assets/social/heist/tests"
VOICE = "zfWx5IjUaWGWTId9hv9t"  # Atlas: the narrator John used for the film in OpenMontage
# Fitted to the film's own narration (John, 14 Dec): the existing lines run 0.5-12.3 s and from about 30.5 s
# ("Six tools. One job."). The heroes' lines follow one another through that gap, each starting as its hero lands
# or just after the line before, in Atlas's natural rhythm. Atlas has a built-in trailer echo, so his pauses are
# never shortened: squeezing them put each echo on top of the next word (heard as a stutter, 14 Dec).
LINES = [
    (12.45, "The Tracker."),
    (14.1, "The Historian knows a real deal."),
    (17.55, "The Truth-Teller calls out fake sales."),
    (21.05, "The Watcher never misses a drop."),
    (24.55, "The Scout finds the stock."),
    (27.75, "The Captain runs your whole bag."),  # a beat before his card, so it ends before "Six tools"
]
LAST_END = 30.35  # "Six tools. One job." starts about 30.5 s
GAP = 0.15

DUCK = 0.6  # the music dips gently under the words, as it does under the film's own lines


def _rms_db(x):
    import numpy as np
    return 20 * np.log10(np.sqrt(np.mean(np.square(x.astype(float)))) + 1e-9)


def _pcm(path, ss=None, t=None):
    import numpy as np
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(ss)] if ss is not None else []) + (["-t", str(t)] if t else []) + ["-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype=np.int16)


def _match_gain(clips):
    """The new lines sit as loud as the film's own: the film's narration stands out over its music by a measured
    margin (its narrated stretches vs the quiet stretch 12.5-30 s), and each new line gets the gain that gives the same."""
    import numpy as np
    narrated = np.mean([_rms_db(_pcm(FILM, a, b - a)) for a, b in ((0.6, 2.4), (30.6, 33.0))])
    music = _rms_db(_pcm(FILM, 12.5, 17.5))
    target = narrated - music  # how far above the music bed the narrated stretches sit
    gains = []
    for at, n, wav in clips:
        v = _rms_db(_pcm(wav))
        bed = _rms_db(_pcm(FILM, at, n)) + 20 * np.log10(DUCK)
        # sum of bed and voice should sit `target` above the undipped bed: solve for the voice level
        want = 10 * np.log10(max(1e-3, 10 ** ((bed - 20 * np.log10(DUCK) + target) / 10) - 10 ** (bed / 10)))
        gains.append(10 ** ((want - v) / 20))
    return float(np.median(gains))


def _len(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    raw = []
    for i, (card, text) in enumerate(LINES):
        wav = tmp / f"line{i}.wav"
        n = HH._trim_silence(wav, HH.say_eleven(text, VOICE, wav))
        if not n:
            raise SystemExit("no voice: is ELEVENLABS_API_KEY set?")
        raw.append((card, text, wav, n))
    # one gentle speed-up for every line alike (never over 10%), so Atlas keeps his rhythm and echo in proportion
    need = sum(n for *_, n in raw) + GAP * (len(raw) - 1)
    tempo = min(1.10, max(1.0, need / (LAST_END - LINES[0][0])))
    print(f"speed x{tempo:.3f}")
    clips, prev_end = [], 0.0
    for i, (card, text, wav, n) in enumerate(raw):
        if tempo > 1.0:
            fast = tmp / f"line{i}f.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af", f"atempo={tempo:.4f}", str(fast)], check=True)
            wav, n = fast, _len(fast)
        at = max(card, prev_end + GAP)
        print(f"card {card:5.2f}s  starts {at:5.2f}s  {n:.2f}s  ends {at + n:5.2f}s  {text}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(OUT / f"team-line-{i + 1}.m4a")], check=True)
        clips.append((at, n, wav))
        prev_end = at + n
    if prev_end > LAST_END:
        raise SystemExit(f"the lines run to {prev_end:.2f}s, past 'Six tools' ({LAST_END}s): shorten them")
    gain = _match_gain(clips)
    print(f"voice gain {gain:.2f} to match the film's own narration")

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
        chains.append(f"[{i + 1}:a]aresample=44100,aformat=channel_layouts=stereo,volume={gain:.3f},adelay={int(at * 1000)}:all=1[v{i}]")
        labels.append(f"[v{i}]")
    graph = (f"[0:a]aresample=44100,volume='if({duck},{DUCK},1)':eval=frame[m];" + ";".join(chains) + ";"
             + "[m]" + "".join(labels) + f"amix=inputs={len(clips) + 1}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(OUT / "the-team-narrated.mp4")], check=True)
    print("made", OUT / "the-team-narrated.mp4", "and", OUT / "team-voice-check.m4a")


if __name__ == "__main__":
    main()
