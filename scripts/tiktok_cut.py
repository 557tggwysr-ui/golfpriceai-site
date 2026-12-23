"""TikTok cuts: a short, hooked, looping version of each film for TikTok (23 Dec 2026).

Why: TikTok's retention data shows most viewers leave in the first second, the long films (35s+) are almost
never watched to the end, and the first-day test audience is the only one a post gets when that happens. The
Instagram films stay as they are; TikTok gets its own cut, made here from the finished film:

  * Hook on frame 0. If the film's first 0.3s has no big words on screen (big_text_at_start), the post's hook line
    goes on in a dark panel from frame 0 for the first 1.8s, in whichever band (top or lower third) is quieter, so
    it doesn't sit over a face or a caption. Films that already open on their own big words keep them.
  * Shorter, story intact (see STORY below): every scene stays, in order. The end card is trimmed (the link is in
    the caption), still stretches in non-story films run faster, and a still photo-with-words film gets a push-in.
  * Loops. The last 0.4s crossfades back into frame 0 (picture and sound), so a replay runs straight on and the
    film feels seamless. TikTok counts replays as watch time.

    python scripts/tiktok_cut.py <film.mp4> [hook text]      writes <film>-tt.mp4 next to it
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "fonts" / "Anton-Regular.ttf"
W, H = 1080, 1920
SHORT = 15.0        # films up to this long keep their full length (hook and loop only)
HEAD, PAYOFF = 5.0, 6.0  # long films: the first 5s, then the 6s before the end card
LOOP = 0.4          # the crossfade back into frame 0
HOOK_SECS = 1.8


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return bool(out)


def _frame(path, t):
    import cv2
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, fr = cap.read()
    cap.release()
    return fr if ok else None


def text_boxes(bgr):
    """Lines of big words on a frame: wide, short blocks of strong edges (captions, titles, prices). Photo texture,
    skies and horizons are too sparse or run edge to edge, so they don't count."""
    import cv2
    h, w = bgr.shape[:2]
    g = cv2.cvtColor(cv2.resize(bgr, (1080, int(h * 1080 / w))), cv2.COLOR_BGR2GRAY)
    grad = cv2.morphologyEx(g, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    _, bw = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    con = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (31, 5)))
    cnts, _ = cv2.findContours(con, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in cnts:
        x, y, ww, hh = cv2.boundingRect(c)
        if 280 <= ww <= 1000 and x > 0 and x + ww < 1080 and 36 <= hh <= 220 and ww / hh >= 2.5:
            dens = cv2.countNonZero(bw[y:y + hh, x:x + ww]) / float(ww * hh)
            if 0.12 <= dens <= 0.75:
                out.append((x, y, ww, hh))
    return out


def big_text_at_start(path, start=0.0):
    """True if big words are on screen in the first 0.3s (2 of 3 sampled frames). The quality check for 'is there a
    hook on frame 0'."""
    hits = 0
    for t in (start, start + 0.15, start + 0.3):
        fr = _frame(path, t)
        if fr is not None and text_boxes(fr):
            hits += 1
    return hits >= 2


def lead_in(path, limit=2.0):
    """Seconds of near-black at the start (a fade up from black): the TikTok cut starts after it, so frame 0 is
    already a picture, never a black screen."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    t = 0.0
    try:
        while t <= limit:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, fr = cap.read()
            if not ok:
                break
            if cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).mean() > 28:
                return round(t, 2)
            t += 0.1
    finally:
        cap.release()
    return 0.0


def _hook_png(text, band_top, out):
    """The hook line: big Anton capitals in a dark rounded panel, centred, two lines at most, inside 120-960 across."""
    from PIL import Image, ImageDraw, ImageFont
    text = " ".join(str(text or "").split()).upper()
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    maxw = 800
    for size in range(104, 51, -4):
        f = ImageFont.truetype(str(FONT), size)
        words, lines, line = text.split(), [], ""
        for w in words:
            trial = (line + " " + w).strip()
            if d.textlength(trial, font=f) <= maxw:
                line = trial
            else:
                lines.append(line)
                line = w
        if line:
            lines.append(line)
        if len(lines) <= 2 and all(d.textlength(l, font=f) <= maxw for l in lines):
            break
    lh = int(size * 1.08)
    block = lh * len(lines)
    pad = 30
    pw = max(d.textlength(l, font=f) for l in lines) + 2 * pad + 20
    top = band_top
    d.rounded_rectangle([(W - pw) / 2, top, (W + pw) / 2, top + block + 2 * pad], 28, fill=(10, 24, 14, 225), outline=(240, 196, 25, 235), width=5)
    y = top + pad
    for l in lines:
        l_, t_, r_, b_ = d.textbbox((0, 0), l, font=f)
        d.text(((W - (r_ - l_)) / 2 - l_, y + (lh - (b_ - t_)) / 2 - t_), l, font=f, fill=(255, 255, 255, 255))
        y += lh
    im.save(out)
    return block + 2 * pad


def _quiet_band(path):
    """Top (300px down) or lower third (1000px down), whichever has fewer strong edges on frame 0: less chance of
    covering a face or a caption."""
    import cv2
    fr = _frame(path, 0.05)
    if fr is None:
        return 300
    g = cv2.cvtColor(cv2.resize(fr, (W, H)), cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(g, 80, 160)
    top, low = e[300:560].mean(), e[1000:1250].mean()
    return 300 if top <= low else 1010


# Keep the story (John, 23 Dec 2026, after the first cuts: "I'm all for the shorter format but we can't lose the
# story or hooks"; His & Hers lost the plot, the game show skipped the guesses, Budget or Bougie was static).
# So a cut never drops a scene any more. It keeps the whole film in order and only:
#   * trims the end card (the link is in the caption);
#   * in films with no narration ("montage"), speeds up the still stretches (a held shot with nothing moving for
#     a second or more) by up to 1.6x, so every beat stays but the waits go;
#   * story films (His & Hers, The Fourball, The Price Is Wrong, The £0 Fix...) keep their timing exactly: the
#     guesses, the set-up and the punchline land as written;
#   * a film with almost no movement (a photo with words) gets a slow push-in, so the screen is never still.
VERSION = 2  # 2: keep the story (23 Dec 2026)
STORY = {"hishers", "sketch", "pwshow", "zerofix", "heist", "community", "advent"}


def _motion(path, step=0.1):
    """Mean frame-to-frame change every 0.1s (0-255), as a list."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    every = max(1, int(round(fps * step)))
    out, prev, i = [], None, 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        if i % every == 0:
            g = cv2.cvtColor(cv2.resize(fr, (108, 192)), cv2.COLOR_BGR2GRAY).astype("int16")
            out.append(0.0 if prev is None else float(abs(g - prev).mean()))
            prev = g
        i += 1
    cap.release()
    return out


def _segments(motion, s0, b1, step=0.1, still=1.2, hold=1.0, speed=1.6):
    """[(t0, t1, factor)] covering s0..b1: stretches quieter than `still` for `hold`s or more run at `speed`."""
    segs, cur, t = [], None, s0
    n0, n1 = int(s0 / step), int(b1 / step)
    quiet = [(i * step, (motion[i] if i < len(motion) else 0) < still) for i in range(n0, n1)]
    runs, start = [], None
    for tt, q in quiet:
        if q and start is None:
            start = tt
        if not q and start is not None:
            runs.append((start, tt)); start = None
    if start is not None:
        runs.append((start, b1))
    runs = [(a + 0.3, b - 0.2) for a, b in runs if b - a >= hold + 0.5]  # keep a beat at each end of a hold
    t = s0
    for a, b in runs:
        if a > t:
            segs.append((t, a, 1.0))
        segs.append((a, b, speed))
        t = b
    if t < b1:
        segs.append((t, b1, 1.0))
    return segs


def make_cut(src, dst, hook=None, kind=None):
    """Writes the TikTok cut. Returns {"seconds", "loops", "hooked"} or raises on an ffmpeg error.
    kind: the post's format; story formats keep their timing exactly."""
    src, dst = Path(src), Path(dst)
    D = duration(src)
    if D <= 0:
        raise ValueError(f"{src.name}: no duration")
    audio = has_audio(src)
    s0 = lead_in(src)
    hooked = bool(hook) and not big_text_at_start(src, s0)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        mid = td / "mid.mp4"
        enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30"]
        aenc = ["-c:a", "aac", "-b:a", "160k"]
        ins = ["-i", str(src)]
        if not audio:
            ins += ["-f", "lavfi", "-t", str(D), "-i", "anullsrc=r=44100:cl=stereo"]
        A = "0:a" if audio else "1:a"
        tail = min(3.0, D * 0.1) if D > 6 else 0.0  # the end card
        b1 = D - tail
        motion = _motion(src)
        story = (kind in STORY)
        med = sorted(motion)[len(motion) // 2] if motion else 0
        static = (not story) and med < 2.0  # mostly a still photo with words animating on: give it a slow push-in
        segs = [(s0, b1, 1.0)] if (story or D <= 12) else _segments(motion, s0, b1)
        parts, labels = [], []
        for i, (t0, t1, f) in enumerate(segs):
            parts.append(f"[0:v]trim={t0:.3f}:{t1:.3f},setpts=(PTS-STARTPTS)/{f},fps=30,scale={W}:{H}[s{i}]")
            labels.append(f"[s{i}]")
        L = sum((t1 - t0) / f for t0, t1, f in segs)
        push = (f",zoompan=z='1+0.12*on/{max(1, int(L * 30))}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30"
                if static else "")
        if any(f != 1.0 for _, _, f in segs):  # sped-up stills: the music runs on from the start (no chipmunks)
            aud = f"[{A}]atrim={s0}:{s0 + L:.3f},asetpts=PTS-STARTPTS[a]"
        else:
            aud = f"[{A}]atrim={s0}:{b1:.3f},asetpts=PTS-STARTPTS[a]"
        vf = ";".join(parts) + f";{''.join(labels)}concat=n={len(labels)}:v=1:a=0{push}[v];" + aud
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", vf, "-map", "[v]", "-map", "[a]",
                        *enc, *aenc, "-t", f"{L:.3f}", str(mid)], check=True)
        L = duration(mid)
        # hook from frame 0, then the loop: the last 0.4s crossfades into frame 0 (with its hook, if any)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mid)]
        if hooked:
            png = td / "hook.png"
            _hook_png(hook, _quiet_band(mid), png)
            cmd += ["-loop", "1", "-t", f"{HOOK_SECS + 0.1:.2f}", "-i", str(png)]
            chain = (f"[1:v]format=rgba,fade=t=out:st={HOOK_SECS - 0.35:.2f}:d=0.35:alpha=1[hk];"
                     f"[0:v][hk]overlay=0:0:eof_action=pass,format=yuv420p[mh];[mh]split=2[body][first];"
                     f"[first]trim=end_frame=1,setpts=PTS-STARTPTS[f0];")
        else:
            chain = "[0:v]split=2[body][first];[first]trim=end_frame=1,setpts=PTS-STARTPTS[f0];"
        body, first = "[body]", "[f0]"
        chain += (f"{first}tpad=stop_mode=clone:stop_duration={LOOP + 0.1:.2f},fps=30,settb=1/30,format=yuv420p[still];"
                  f"{body}fps=30,settb=1/30,format=yuv420p[b2];[b2][still]xfade=transition=fade:duration={LOOP}:offset={L - LOOP:.3f}[v];"
                  f"[0:a]afade=t=in:st=0:d=0.15,afade=t=out:st={L - LOOP:.3f}:d={LOOP}[a]")
        subprocess.run(cmd + ["-filter_complex", chain, "-map", "[v]", "-map", "[a]", *enc, *aenc,
                              "-t", f"{L:.3f}", "-movflags", "+faststart", str(dst)], check=True)
    ok = big_text_at_start(dst)  # the check on the cut itself: words on screen from frame 0
    return {"seconds": round(duration(dst), 1), "loops": True, "hooked": hooked, "hookOnFrame0": ok}


if __name__ == "__main__":
    s = Path(sys.argv[1])
    print(json.dumps(make_cut(s, s.with_name(s.stem + "-tt.mp4"), sys.argv[2] if len(sys.argv) > 2 else None)))
