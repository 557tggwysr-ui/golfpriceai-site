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
import os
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
    (27.55, "The Captain runs your whole bag."),  # a beat before his card, so it ends before "Six tools"
]
# The film's own last line, "GolfPrice AI" (about 39.7-41.3 s), had a robotic "AI" (John, 14 Dec). It's lifted out
# of the music with Demucs (voice/music separation, free) and a new Atlas take laid in. Takes are tried in order;
# all are saved for John to compare, the first goes in the film.
END_LINE = (38.86, 41.5, 39.0)  # replace from, to, new take starts. Measured on the separated voice (15 Dec):
# "...we can find" rings on to 38.82 s and the old "GolfPrice AI" starts at 39.0 s. (A window from 39.6 s left the old
# "Golf" in, heard as "golf... golfprice AI"; one from 38.42 s clipped "find".)
# "...we can find" (Whisper, 15 Dec). The first window began at 39.6 s and left the old "Golf" in: "golf... golfprice AI"
END_TAKES = ["GolfPrice... A.I.", "GolfPrice. A.I.", "GolfPrice... AI."]  # one word, then the pause: Atlas's echo
# on a lone "Golf" (the old take 2, "Golf Price... A.I.") was heard as "golf... golfprice AI" (John, 15 Dec)
END_CUT = 41.55  # John, 15 Dec: end on the logo scene, no after-credits gag; the logo holds until the line is done
END_PICK = 3  # John's pick (15 Dec): "GolfPrice... AI."
LAST_END = 30.45  # "Six tools. One job." starts about 30.5 s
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


def _separate(tmp, a, b):
    """The film's music without its voice between a and b seconds (Demucs, CPU). Returns a 44.1 kHz stereo wav."""
    import sys
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "torch", "torchaudio", "--index-url",
                    "https://download.pytorch.org/whl/cpu"], check=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "demucs", "soundfile"], check=True)
    clip = tmp / "end.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", str(FILM), "-vn", "-ac", "2", "-ar", "44100", str(clip)], check=True)
    subprocess.run([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", str(tmp / "sep"), str(clip)], check=True)
    for stem in ("vocals", "no_vocals"):  # kept for checking what was lifted out
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(next((tmp / "sep").rglob(f"{stem}.wav"))), "-c:a", "aac", "-b:a", "128k",
                        str(OUT / f"team-end-{stem}.m4a")], check=True)
    return next((tmp / "sep").rglob("no_vocals.wav"))


def _base_audio(tmp):
    """The film's sound with the voice taken out of the END_LINE window (crossfaded in and out), as a stereo wav."""
    import numpy as np
    a, b, _ = END_LINE
    full = tmp / "full.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(FILM), "-vn", "-ac", "2", "-ar", "44100", str(full)], check=True)
    music = _separate(tmp, a - 0.5, b + 0.3)
    with wave.open(str(full)) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(float)
    with wave.open(str(music)) as w:
        m = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(float)
    off = int((a - 0.5) * sr)
    i0, i1 = int(a * sr), int(b * sr)
    fade = int(0.06 * sr)
    for i in range(i0 - fade, i1 + fade):
        j = i - off
        if 0 <= j < len(m) and 0 <= i < len(x):
            k = 1.0 if i0 <= i < i1 else (1 - (i0 - i) / fade if i < i0 else 1 - (i - i1) / fade)
            x[i] = (1 - k) * x[i] + k * m[j]
    base = tmp / "base.wav"
    with wave.open(str(base), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.clip(x, -32768, 32767).astype(np.int16).tobytes())
    return base


def _hear(tmp, base, take, film):
    """Listens back with Whisper (free speech-to-text) and prints every word with its time: the finished ending, the
    music bed the old voice was lifted out of, and the chosen take alone. (John heard "golf" twice; Claude can't hear.)"""
    import sys
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "openai-whisper"], check=True)
        import whisper
        model = whisper.load_model("small")
    except Exception as e:
        print("listen-back skipped:", e)
        return
    for label, src, ss in (("FILM ending", film, 37.5), ("MUSIC BED (old voice removed)", base, 37.5), ("TAKE alone", take, 0)):
        clip = tmp / f"hear-{label.split()[0]}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-i", str(src), "-ac", "1", "-ar", "16000", str(clip)], check=True)
        r = model.transcribe(str(clip), word_timestamps=True, language="en", condition_on_previous_text=False)
        words = [f"{w['word'].strip()}@{w['start'] + ss:.2f}" for seg in r["segments"] for w in seg.get("words", [])]
        print(f"HEARD {label}: {' '.join(words) or '(nothing)'}")


def _len(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    raw = []
    for i, (card, text) in enumerate(LINES):
        wav = tmp / f"line{i}.wav"
        kept = OUT / f"team-line-{i + 1}.m4a"
        if kept.exists() and not os.environ.get("TEAM_REDO"):  # John approved these takes (14 Dec): reuse them
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(kept), "-ac", "1", "-ar", "44100", str(wav)], check=True)
            n = _len(wav)
        else:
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
        if not (OUT / f"team-line-{i + 1}.m4a").exists() or os.environ.get("TEAM_REDO"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(OUT / f"team-line-{i + 1}.m4a")], check=True)
        clips.append((at, n, wav))
        prev_end = at + n
    if prev_end > LAST_END:
        raise SystemExit(f"the lines run to {prev_end:.2f}s, past 'Six tools' ({LAST_END}s): shorten them")
    gain = _match_gain(clips)
    print(f"voice gain {gain:.2f} to match the film's own narration")
    a, b, start = END_LINE
    takes = []
    for k, text in enumerate(END_TAKES):
        wav = tmp / f"end{k}.wav"
        kept = OUT / f"team-end-take-{k + 1}.m4a"
        if kept.exists() and not os.environ.get("TEAM_REDO"):  # the takes John listened to
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(kept), "-ac", "1", "-ar", "44100", str(wav)], check=True)
            n = _len(wav)
            takes.append((start, n, wav))
            print(f"end take {k + 1}: {n:.2f}s  {text} (kept)")
            continue
        n = HH._trim_silence(wav, HH.say_eleven(text, VOICE, wav))
        if n and start + n > b:
            fast = tmp / f"end{k}f.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af", f"atempo={min(1.12, n / (b - start - 0.05)):.4f}", str(fast)], check=True)
            wav, n = fast, _len(fast)
        if n:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(OUT / f"team-end-take-{k + 1}.m4a")], check=True)
            takes.append((start, n, wav))
            print(f"end take {k + 1}: {n:.2f}s  {text}")
    base = _base_audio(tmp)
    # the new end line sits exactly as loud as the old one did: solve bed + take = the original window's level
    import numpy as np
    st, n0, w0 = takes[END_PICK - 1]
    span = min(n0, b - st)  # only where the old line was: the silence after it made the new one come out too soft
    want = 10 ** (_rms_db(_pcm(FILM, st, span)) / 10)
    bed = 10 ** (_rms_db(_pcm(base, st, span)) / 10)
    voice = 10 ** (_rms_db(_pcm(w0)) / 10)
    end_gain = float(np.sqrt(max(want - bed, want * 0.2) / voice))
    print(f"end line gain {end_gain:.2f} (matched to the original line)")
    clips.append(takes[END_PICK - 1])

    # the check: the film's own first line, a beat of silence, then Atlas reading it
    ref = tmp / "ref.wav"
    HH._trim_silence(ref, HH.say_eleven("Every golfer faces it.", VOICE, ref))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0", "-t", "3.2", "-i", str(FILM), "-f", "lavfi", "-t", "0.8",
                    "-i", "anullsrc=r=44100:cl=stereo", "-i", str(ref), "-filter_complex",
                    "[0:a]aresample=44100,aformat=channel_layouts=stereo[a];[2:a]aresample=44100,aformat=channel_layouts=stereo[c];"
                    "[a][1:a][c]concat=n=3:v=0:a=1[o]", "-map", "[o]", "-c:a", "aac", "-b:a", "160k",
                    str(OUT / "team-voice-check.m4a")], check=True)

    # the mix: the film's sound dipped about 9 dB under each line, the lines laid on top
    duck = "+".join(f"between(t,{at - 0.15:.2f},{at + n + 0.2:.2f})" for at, n, _ in clips[:-1])  # not under the end line: the film never dipped there
    inputs, chains, labels = ["-i", str(base)], [], []
    for i, (at, n, wav) in enumerate(clips):
        inputs += ["-i", str(wav)]
        g = end_gain if i == len(clips) - 1 else gain
        chains.append(f"[{i + 1}:a]aresample=44100,aformat=channel_layouts=stereo,volume={g:.3f},adelay={int(at * 1000)}:all=1[v{i}]")
        labels.append(f"[v{i}]")
    graph = (f"[0:a]aresample=44100,volume='if({duck},{DUCK},1)':eval=frame[m];" + ";".join(chains) + ";"
             + "[m]" + "".join(labels) + f"amix=inputs={len(clips) + 1}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    inputs += ["-i", str(FILM)]  # the picture
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", f"{len(clips) + 1}:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(OUT / "the-team-narrated.mp4")], check=True)
    # end on the logo: cut the after-credits, hold the last logo frame until the end line has finished, fade out
    st, n0, _ = takes[END_PICK - 1]
    end = max(END_CUT, st + n0 + 0.45)
    hold = end - END_CUT
    full = OUT / "the-team-narrated.mp4"
    cut = tmp / "cut.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(full), "-filter_complex",
                    f"[0:v]trim=0:{END_CUT},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={hold:.2f},fade=t=out:st={end - 0.5:.2f}:d=0.5[v];"
                    f"[0:a]atrim=0:{end:.2f},asetpts=PTS-STARTPTS,afade=t=out:st={end - 0.6:.2f}:d=0.6[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(cut)], check=True)
    cut.replace(full)
    print(f"ends at {end:.2f}s on the logo (after-credits removed)")
    _hear(tmp, base, takes[END_PICK - 1][2], full)
    print("made", OUT / "the-team-narrated.mp4", "and", OUT / "team-voice-check.m4a")


if __name__ == "__main__":
    main()
