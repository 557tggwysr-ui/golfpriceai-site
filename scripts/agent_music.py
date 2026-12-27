"""Original music for the content engine's videos from ElevenLabs Music (John's subscription, 28 Nov 2026).

Each video gets its own freshly composed instrumental in the style of the day's groove, so the
"original music, rotate the styles" rule holds with better-sounding tracks. The synthesised band in
scripts/agent_audio.py stays as the fallback: no key, over the monthly cap, an API error or a bad
file, and the video simply gets the synth track as before. The Fourball ("sequence" style) keeps its
own theme tune, so it never uses this.

The key lives only in the ELEVENLABS_API_KEY repository secret, never in the repo.
Monthly use is capped in data/agents/music-usage.json ("cap_seconds"), so credits stay free for
other things (about 900 credits per minute of music).
"""
import json
import time
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USAGE = ROOT / "data" / "agents" / "music-usage.json"
API = "https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128"
DEFAULT_CAP = 40 * 60  # seconds of music a month (about 36k credits)

# Same rotation as agent_audio.GROOVES, so neighbouring days still differ in style.
STYLE = {
    "clubhouse": "warm upbeat acoustic pop, plucked guitar, light kick and snare, hand claps, sunny golf-course mood",
    "bossa": "laid-back bossa nova, nylon guitar, soft rim clicks and shaker, upright bass, relaxed and classy",
    "funk": "tight playful funk, slap bass, clean guitar stabs, crisp drums, cheeky and confident",
    "chip": "bouncy 8-bit arcade chiptune, square-wave arpeggios, retro video game energy",
    "lofi": "mellow lo-fi hip hop, dusty Rhodes chords, soft vinyl crackle, laid-back drums",
    "oompah": "comic brass oompah march, tuba bass, snare rolls, light-hearted and silly",
    "ukulele": "light jovial ukulele strum with a gentle whistled melody, pizzicato strings and soft finger snaps, cheeky but understated, warm and sunny",  # John, 19 Dec 2026: jovial, not over the top
    "newyear": "bright hopeful indie-pop with a fresh-start feel, plucked guitar and a sparkling synth arpeggio, hand claps on 2 and 4, a confident punchy kick, a small lift every two bars, upbeat but not frantic",  # New Year carousels (20 Dec 2026)
    # The end of every Fourball scene (John, 27 Dec 2026): recorded once by mode "button" and kept (scripts/social_shows.py)
    "button": "the very short end sting of a warm British TV sitcom: a quick cheeky run up on piano, trumpet and trombone, then ONE big bright brass and cymbal final chord that rings out and stops; the whole thing is over in under three seconds, then silence; not a loop",
    # Carousels' moving first slides (John, 27 Dec 2026: "something more upbeat"): three that take turns, 124 BPM
    "upbeat-house": "feel-good upbeat house-pop, punchy four-on-the-floor kick, bright piano chords, off-beat claps, a rolling bass line and a catchy plucked synth hook, sunny, energetic and confident, full energy from the very first beat",
    "upbeat-indie": "driving upbeat indie dance-rock, jangly electric guitar riff, bouncing bass, big live drums with hand claps on 2 and 4, joyful and urgent like the opening titles of a fun sports show, full energy from the very first beat",
    "upbeat-funk": "high-energy modern disco-funk, slapped bass groove, tight wah guitar, bright brass stabs, crisp four-on-the-floor drums with claps, cheeky, bouncy and impossible to sit still to, full energy from the very first beat",
    "gameshow": "retro British TV game-show theme, bright brass stabs, funky bass line, tight drums with hand claps, a cheeky xylophone hook, upbeat and playful, studio-audience energy without crowd sounds",  # The Price Is Wrong (20 Dec 2026)
    "zerofix": "upbeat modern sports-show theme for punchy 15-second golf tips videos: tight punchy hip-hop drums with crisp claps on 2 and 4, deep warm sub bass, a bright plucked synth and marimba hook, short brass stabs on the downbeats, confident, energetic and fun, full energy from the very first second, 112 bpm, loops cleanly, no vocals",  # The £0 Fix's own theme (John, 21-22 Dec 2026)
    "christmas": "joyful classic Christmas swing, glockenspiel and celesta melody, walking upright bass, a steady upbeat drum groove with punchy kick and hand claps on 2 and 4, a lift and a drum fill every few bars so it never gets repetitive, warm brass stabs, cosy Christmas-movie feel-good; no sleigh bells, no shakers, no brushed drums or hi-hats",
}


def _usage():
    month = date.today().strftime("%Y-%m")
    try:
        u = json.loads(USAGE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        u = {}
    if u.get("month") != month:
        u = {"month": month, "seconds": 0, "tracks": 0, "cap_seconds": u.get("cap_seconds", DEFAULT_CAP)}
    return u


def _save(u):
    u["about"] = "ElevenLabs music used by the content engine this month (scripts/agent_music.py). Change cap_seconds to spend more or less."
    USAGE.parent.mkdir(parents=True, exist_ok=True)
    USAGE.write_text(json.dumps(u, indent=1) + "\n", encoding="utf-8")


def compose(groove, dur, sr, np, bpm=100):
    """Returns a mono float array of len int(dur*sr) at sample rate sr, or None (then use the synth band)."""
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key or np is None or groove not in STYLE:
        return None
    secs = max(3, int(dur + 1.5))
    u = _usage()
    if u["seconds"] + secs > u.get("cap_seconds", DEFAULT_CAP):
        print(f"music: monthly cap reached ({u['seconds']}s), using the synth band")
        return None
    prompt = (f"Instrumental only, no vocals. {STYLE[groove]}. Exactly {bpm} BPM, steady tempo, strong clear beat "
              f"from the very first bar with no slow intro, a punchy loop suitable under a short social media video, "
              f"ends on a clean final hit.")
    body = json.dumps({"prompt": prompt, "music_length_ms": secs * 1000, "force_instrumental": True}).encode()
    req = urllib.request.Request(API, data=body, method="POST",
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    mp3 = None
    for attempt, wait in enumerate((0, 10, 30)):
        if wait:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                mp3 = r.read()
            break
        except urllib.error.HTTPError as e:
            try:
                why = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                why = ""
            print(f"music: ElevenLabs said {e.code} (try {attempt + 1} of 3): {why}")
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, OSError) as e:
            print(f"music: ElevenLabs didn't answer (try {attempt + 1} of 3): {str(e)[:200]}")
    if mp3 is None:
        print("music: ElevenLabs failed, using the synth band")
        return None
    if len(mp3) < 10_000:
        print("music: response too small, using the synth band")
        return None
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "m.mp3"
        src.write_bytes(mp3)
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                           capture_output=True, timeout=60)
    if r.returncode != 0 or not r.stdout:
        print("music: couldn't decode the track, using the synth band")
        return None
    x = np.frombuffer(r.stdout, dtype=np.int16).astype(float) / 32768
    # Trim leading silence so the first beat lands at the start, like the synth band.
    loud = np.nonzero(np.abs(x) > 0.02)[0]
    if len(loud):
        x = x[max(0, loud[0] - int(0.01 * sr)):]
    n = int(dur * sr)
    if len(x) < n * 0.8:
        print("music: track came back too short, using the synth band")
        return None
    out = np.zeros(n)
    out[:min(n, len(x))] = x[:n]
    u["seconds"] += secs
    u["tracks"] = u.get("tracks", 0) + 1
    _save(u)
    print(f"music: ElevenLabs {groove} track, {secs}s ({u['seconds']}s of {u.get('cap_seconds', DEFAULT_CAP)}s this month)")
    return out / (np.max(np.abs(out)) or 1) * 0.9
