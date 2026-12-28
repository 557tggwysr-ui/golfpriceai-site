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

The Fourball's scenes and Worth It? play whole (see `whole` in make_cut): their last seconds are the pay-off, not a logo card.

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
FADE = 1.0          # the sound fades out over the last second, so no note is cut off (John, 23 Dec 2026)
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
#   * story films (His & Hers, The Fourball, The Price Is Wrong, The Zero Fix...) keep their timing exactly: the
#     guesses, the set-up and the punchline land as written;
#   * a film with almost no movement (a photo with words) gets a slow push-in, so the screen is never still.
VERSION = 8  # 8: narration fixes on the His & Hers teasers; 7: more hand-set edits, push-in on every headline card; 6: no trumpet on the winner; 5: 1s sound fade at the end; 4: The Price Is Wrong music unbroken; 2: keep the story; 3: His & Hers teaser, The Price Is Wrong at half length, Budget or Bougie with products (23 Dec 2026)
STORY = {"hishers", "sketch", "worthit", "feeling", "pwshow", "zerofix", "heist", "community", "advent"}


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


# ---------------------------------------------------------------- edits (John, 23 Dec 2026, on the second cuts)
# "For the His & Hers, show the opening 'Timber' scene and say to see how we got here, watch the full video, followed
# by the link. Budget or Bougie could do with showing products and a more upbeat backing track. The Price Is Wrong is
# too long: half the length, get the initial guesses in and the answers, and cut around that."
FONTS = ROOT / "assets" / "fonts"
EDITS = ROOT / "data" / "agents" / "tiktok-edits.json"  # per-post edits: {"<post id>": {"keep": [[t0, t1]], "card": "teaser"}}


def _font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / name), size)


def _fit(d, text, name, size, maxw, low=24):
    f = _font(name, size)
    while d.textlength(text, font=f) > maxw and size > low:
        size -= 2
        f = _font(name, size)
    return f


def _centre(d, text, f, cy, fill, x0=0, x1=W, stroke=0, sfill=(0, 0, 0)):
    l_, t_, r_, b_ = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
    d.text(((x0 + x1 - (r_ - l_)) / 2 - l_, cy - (b_ - t_) / 2 - t_), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)


def teaser_card(still_bgr, out_png, link="LINK IN BIO", lines=("SEE HOW", "WE GOT HERE")):
    """The cliffhanger card after a cold open: the last frame blurred and dimmed, "SEE HOW WE GOT HERE", then where
    the full episode is. Everything inside the safe zone (288-1248 down; 300-780 across below 840)."""
    import cv2
    from PIL import Image, ImageDraw, ImageFilter
    bg = Image.fromarray(cv2.cvtColor(cv2.resize(still_bgr, (W, H)), cv2.COLOR_BGR2RGB)).filter(ImageFilter.GaussianBlur(18))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (8, 20, 12)), 0.55).convert("RGBA")
    d = ImageDraw.Draw(bg)
    YEL, WHITE = (255, 214, 40), (255, 255, 255)
    for i, line in enumerate(lines):
        f = _fit(d, line, "LuckiestGuy-Regular.ttf", 120, 740)
        _centre(d, line, f, 470 + i * 135, YEL if i else WHITE, 120, 888, stroke=6, sfill=(10, 24, 14))
    f = _fit(d, "WATCH THE FULL EPISODE", "Poppins-Bold.ttf", 46, 470)
    _centre(d, "WATCH THE FULL EPISODE", f, 900, WHITE, 300, 780)
    w = 440
    d.rounded_rectangle([540 - w / 2, 960, 540 + w / 2, 1060], 50, fill=YEL)
    f = _fit(d, link.upper(), "LuckiestGuy-Regular.ttf", 54, w - 60)
    _centre(d, link.upper(), f, 1010, (10, 24, 14), 540 - w / 2, 540 + w / 2)
    d.polygon([(520, 1095), (560, 1095), (540, 1125)], fill=YEL)
    bg.save(out_png)


def render_keep(src, out, keep, card_png=None, card_secs=2.6, audio_path=None, card_fade=0.75):
    """The film cut to `keep` [(t0, t1), ...] in order, picture and sound together (each join gets a 40ms sound fade,
    so no clicks), then optionally a card held for card_secs with a slow push-in."""
    src, out = Path(src), Path(out)
    audio = has_audio(src)
    ins = ["-i", str(src)]
    if not audio:
        ins += ["-f", "lavfi", "-t", str(duration(src)), "-i", "anullsrc=r=44100:cl=stereo"]
    A = "0:a" if audio else "1:a"
    parts, labels = [], []
    for i, (t0, t1) in enumerate(keep):
        d = t1 - t0
        parts.append(f"[0:v]trim={t0:.3f}:{t1:.3f},setpts=PTS-STARTPTS,fps=30,scale={W}:{H},setsar=1[v{i}]")
        parts.append(f"[{A}]atrim={t0:.3f}:{t1:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=44100:channel_layouts=stereo,"
                     f"afade=t=in:d=0.04,afade=t=out:st={max(0, d - 0.04):.3f}:d=0.04[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    n = len(keep)
    if card_png:
        ins += ["-framerate", "30", "-loop", "1", "-t", f"{card_secs:.2f}", "-i", str(card_png)]  # 30 fps, so the card holds its full time
        k = 2 if not audio else 1
        frames = int(card_secs * 30)
        parts.append(f"[{k}:v]scale={W}:{H},zoompan=z='1+0.05*on/{frames}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,"
                     f"setsar=1,format=yuv420p,trim=end_frame={frames}[v{n}]")
        t_end = keep[-1][1]  # the sound runs on under the card and fades (the music, not the next line of dialogue)
        parts.append(f"[{A}]atrim={t_end:.3f}:{t_end + card_secs:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=44100:channel_layouts=stereo,"
                     f"afade=t=out:st={card_fade:.2f}:d=0.6,apad,atrim=0:{card_secs:.2f}[a{n}]")  # the last words finish under the card, then quiet
        labels.append(f"[v{n}][a{n}]")
        n += 1
    vf = ";".join(parts) + f";{''.join(labels)}concat=n={n}:v=1:a=1[v][a]"
    amap = "[a]"
    if audio_path:  # a sound bed made for the cut replaces the spliced sound
        ins += ["-i", str(audio_path)]
        vf += f";[{ins.count('-i') - 1}:a]aformat=sample_rates=44100:channel_layouts=stereo,anull[ab];[a]anullsink"
        amap = "[ab]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", vf, "-map", "[v]", "-map", amap, "-shortest",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "160k", str(out)], check=True)


def pw_keep(src):
    """The Price Is Wrong at about half length: the question with all three guesses popping in, each board for a
    beat, "Your guess?", the price reveal and the winner. Scene times are beats on the show's grid
    (price_is_wrong.py / the template): the first hard cut is the title at beat 4, found from the picture."""
    m = _motion(src, step=1 / 30)
    S = 60 / 112
    lo, hi = int(1.6 * 30), int(3.2 * 30)
    t4 = max(range(lo, min(hi, len(m))), key=lambda i: m[i]) / 30 if len(m) > lo else 4 * S
    b0 = t4 - 4 * S
    at = lambda k: max(0.0, b0 + k * S)
    return [(at(a) if a else 0.0, at(z)) for a, z in PW_BEATS]


# Whole beats only (John, 23 Dec: "the music sounds really off due to the cuts"), so the picture cuts on the beat and
# the music can run on underneath unbroken: question and guesses 0-4, a beat per board, "Your guess?" (all three up),
# the reveal and the winner. 15 beats, about 8s.
PW_BEATS = [(0, 4), (11, 12), (13, 14), (15, 16), (19, 20), (21, 28)]


def pw_edit(src, wav):
    """The Price Is Wrong edit with its own sound: the show's music from the top, unbroken (it is on the same beat
    grid, so every cut lands on a beat), with the game-show sounds where they now fall: a riser into "Your guess?",
    a beat of silence, the ta-da as the price lands (none on the winner: John didn't want a trumpet at the end)."""
    import price_is_wrong as PW
    import agent_audio as AA
    keep = pw_keep(src)
    L = sum(b - a for a, b in keep)
    b0 = keep[1][0] - 11 * (60 / 112)  # the picture's beat grid
    S = 60 / 112
    nb = lambda k: b0 + k * S  # beat k of the cut
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-t", f"{L + 0.5:.3f}", "-ac", "1", "-ar", str(PW.SR), str(wav)], check=True)
    # no ta-da on the winner: John didn't want the trumpet at the end (23 Dec 2026)
    PW.mix_sfx(wav, [(nb(6.5), AA.riser(nb(8) - nb(6.5))), (nb(9), AA.tada())], quiet=[(nb(8), nb(9))])
    return {"keep": keep, "audio": str(wav)}


def budget_film(src, out, a, b, img_a=None, img_b=None, bg_path=None):
    """Budget or Bougie, TikTok cut: the opening (the photo and the question) with a push-in, then the two products
    land on the beat, budget then bougie, with their prices, "VS", and "Which would you bag?", on the upbeat Build
    Your Bag track. a, b: the two models (name, minPrice); img_a/b: PIL images or None."""
    import cv2
    from PIL import Image, ImageDraw, ImageFilter, ImageOps
    track = ROOT / "assets" / "social" / "music" / "bag-funk.m4a"
    B0, BT = 0.58, 60 / 112.5
    bt = lambda k: B0 + BT * k
    dur = bt(14)
    YEL, GOLD, WHITE, INK, GREEN = (255, 214, 40), (240, 196, 70), (255, 255, 255), (10, 24, 14), (30, 140, 70)
    # the backdrop for the products: the film's own photo, blurred and dimmed
    if bg_path and Path(bg_path).exists():
        base = ImageOps.fit(Image.open(bg_path).convert("RGB"), (W, H), Image.LANCZOS)
    else:
        fr = _frame(src, 0.1)
        base = Image.fromarray(cv2.cvtColor(cv2.resize(fr, (W, H)), cv2.COLOR_BGR2RGB))
    back = Image.blend(base.filter(ImageFilter.GaussianBlur(16)), Image.new("RGB", (W, H), (8, 22, 14)), 0.6).convert("RGBA")
    dd = ImageDraw.Draw(back)
    f = _fit(dd, "BUDGET OR BOUGIE?", "LuckiestGuy-Regular.ttf", 84, 740)
    _centre(dd, "BUDGET OR BOUGIE?", f, 340, WHITE, 120, 888, stroke=5, sfill=INK)

    def card(m, img, tag, colour, n):
        size = 330
        c = Image.new("RGBA", (size, 560), (0, 0, 0, 0))
        d = ImageDraw.Draw(c)
        d.rounded_rectangle([0, 0, size - 1, size - 1], 34, fill=(255, 255, 255, 255), outline=colour + (255,), width=8)
        if img is not None:
            p = ImageOps.contain(img.convert("RGBA"), (size - 50, size - 50), Image.LANCZOS)
            c.alpha_composite(p, ((size - p.width) // 2, (size - p.height) // 2))
        else:
            nm = (m.get("name") or "").replace(" Driver", "")
            _centre(d, nm[:22], _fit(d, nm[:22], "Poppins-Bold.ttf", 34, size - 40), size / 2, INK)
        d.ellipse([12, 12, 72, 72], fill=colour + (255,))
        _centre(d, str(n), _font("LuckiestGuy-Regular.ttf", 40), 44, INK, 12, 72)
        d.rounded_rectangle([size / 2 - 120, size + 14, size / 2 + 120, size + 74], 30, fill=colour + (255,))
        _centre(d, tag, _font("LuckiestGuy-Regular.ttf", 44), size + 44, INK, size / 2 - 120, size / 2 + 120)
        price = f"£{float(m['minPrice']):,.2f}".replace(".00", "")
        _centre(d, price, _fit(d, price, "LuckiestGuy-Regular.ttf", 84, size - 10), size + 130, YEL, 0, size, stroke=4, sfill=INK)
        nm = (m.get("name") or "")
        _centre(d, nm, _fit(d, nm, "Poppins-Bold.ttf", 26, size - 10, low=16), size + 195, WHITE, 0, size)
        return c

    ca = card(a, img_a, "BUDGET", (120, 220, 120), 1)
    cb = card(b, img_b, "BOUGIE", GOLD, 2)
    vs = Image.new("RGBA", (150, 150), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vs)
    vd.ellipse([0, 0, 149, 149], fill=(225, 60, 60, 255), outline=WHITE + (255,), width=6)
    _centre(vd, "VS", _font("LuckiestGuy-Regular.ttf", 64), 78, WHITE, 0, 150)
    ask = Image.new("RGBA", (480, 170), (0, 0, 0, 0))
    ad = ImageDraw.Draw(ask)
    ad.rounded_rectangle([0, 0, 479, 169], 30, fill=INK + (235,), outline=YEL + (255,), width=5)
    _centre(ad, "WHICH WOULD YOU BAG?", _fit(ad, "WHICH WOULD YOU BAG?", "LuckiestGuy-Regular.ttf", 52, 430), 60, WHITE, 0, 480)
    _centre(ad, "COMMENT 1 OR 2", _fit(ad, "COMMENT 1 OR 2", "Poppins-Bold.ttf", 36, 430), 125, YEL, 0, 480)

    def ease(x):
        x = min(1.0, max(0.0, x))
        return 1 - (1 - x) ** 3

    def pop(x):  # overshoot
        x = min(1.0, max(0.0, x))
        return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2

    def put(im, c, cx, top, k, scale=1.0):
        if k <= 0:
            return
        s = max(0.05, scale)
        x = c.resize((max(1, int(c.width * s)), max(1, int(c.height * s))), Image.BILINEAR) if s != 1 else c
        im.alpha_composite(x, (int(cx - x.width / 2), int(top - (x.height - c.height) / 2)))

    cap = cv2.VideoCapture(str(src))
    t_cut = bt(3)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(out).with_suffix(".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE)
    for i in range(int(dur * 30)):
        t = i / 30
        if t < t_cut:  # the opening: the film's own frames, pushing in
            ok, fr = cap.read()
            if ok:
                last = fr
            z = 1 + 0.10 * t / t_cut
            fr = cv2.resize(last, (W, H))
            cw, ch = int(W / z), int(H / z)
            x0, y0 = (W - cw) // 2, (H - ch) // 2
            fr = cv2.resize(fr[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
            enc.stdin.write(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB).tobytes())
            continue
        im = back.copy()
        beat = (t - B0) / BT
        thump = 1 + 0.025 * max(0.0, 1 - (beat - int(beat)) / 0.3) if t > bt(8) else 1.0  # a small pulse on every beat
        ka, kb = (t - bt(3)) / (BT * 0.7), (t - bt(5)) / (BT * 0.7)
        put(im, ca, 300, 420 - 250 * (1 - ease(ka)), min(1, ka * 2), pop(ka) * thump if ka > 0 else 0)
        put(im, cb, 708, 420 - 250 * (1 - ease(kb)), min(1, kb * 2), pop(kb) * thump if kb > 0 else 0)
        kv = (t - bt(7)) / (BT * 0.5)
        if kv > 0:
            put(im, vs, 504, 510, 1, pop(kv))
        kq = (t - bt(8)) / (BT * 0.6)
        if kq > 0:
            put(im, ask, 540, 1060 + 120 * (1 - ease(kq)), 1, 1.0)
        if bt(3) <= t < bt(3) + 0.08 or bt(5) <= t < bt(5) + 0.08:  # a white flash as each lands
            im = Image.blend(im.convert("RGB"), Image.new("RGB", (W, H), (255, 255, 255)), 0.35).convert("RGBA")
        enc.stdin.write(im.convert("RGB").tobytes())
    cap.release()
    enc.stdin.close()
    enc.wait()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-i", str(track), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.3f}", str(out)], check=True)
    tmp.unlink(missing_ok=True)


def make_cut(src, dst, hook=None, kind=None, edit=None, still=None, whole=False):
    """whole: the film has its own ending and no logo card (The Fourball, Worth It?), so it plays to its last frame: nothing
    trimmed and no fade back to the start over the pay-off (27 Dec 2026: the trim was eating the punchline).
    Writes the TikTok cut. Returns {"seconds", "loops", "hooked"} or raises on an ffmpeg error.
    kind: the post's format; story formats keep their timing exactly.
    edit: {"keep": [[t0, t1], ...], "card": "teaser"} cuts the film to those stretches (and the teaser card), or
    {"film": path} uses a film already made for TikTok (budget_film); either way the hook and loop still go on."""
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
        if edit:
            if edit.get("film"):
                mid = Path(edit["film"])
            else:
                keep = [(float(x), float(y)) for x, y in edit["keep"]]
                png = None
                if edit.get("card") == "teaser":
                    png = td / "card.png"
                    teaser_card(_frame(src, max(0, keep[-1][1] - 0.1)), png, edit.get("link") or "LINK IN BIO",
                                tuple(edit.get("lines") or ("SEE HOW", "WE GOT HERE")))
                render_keep(src, mid, keep, png, audio_path=edit.get("audio"), card_fade=float(edit.get("cardFade", 0.75)),
                            card_secs=float(edit.get("cardSecs", 2.6)))
            hooked = bool(hook) and not big_text_at_start(mid)
            return _finish(mid, dst, hook, hooked, td, enc, aenc)
        ins = ["-i", str(src)]
        if not audio:
            ins += ["-f", "lavfi", "-t", str(D), "-i", "anullsrc=r=44100:cl=stereo"]
        A = "0:a" if audio else "1:a"
        tail = min(3.0, D * 0.1) if D > 6 and not whole else 0.0  # the end card
        b1 = D - tail
        motion = _motion(src)
        story = (kind in STORY)
        med = sorted(motion)[len(motion) // 2] if motion else 0
        static = (not story) and med < 2.0  # mostly a still photo with words animating on: give it a slow push-in
        if still is not None:  # the post says so (a headline card is a still photo, whatever its format)
            static = still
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
        return _finish(mid, dst, hook, hooked, td, enc, aenc, loop=not whole)


def _finish(mid, dst, hook, hooked, td, enc, aenc, loop=True):
    """The hook on frame 0 (if the film doesn't open on big words) and the loop back into frame 0."""
    if True:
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
        if not loop:  # to its own ending, sound and all
            chain = (chain.split("[mh]split")[0] + "[mh]null[v];" if hooked else "[0:v]null[v];") + "[0:a]afade=t=in:st=0:d=0.05[a]"
            subprocess.run(cmd + ["-filter_complex", chain, "-map", "[v]", "-map", "[a]", *enc, *aenc,
                                  "-t", f"{L:.3f}", "-movflags", "+faststart", str(dst)], check=True)
            return {"seconds": round(duration(dst), 1), "loops": False, "hooked": hooked, "hookOnFrame0": big_text_at_start(dst)}
        chain += (f"{first}tpad=stop_mode=clone:stop_duration={LOOP + 0.1:.2f},fps=30,settb=1/30,format=yuv420p[still];"
                  f"{body}fps=30,settb=1/30,format=yuv420p[b2];[b2][still]xfade=transition=fade:duration={LOOP}:offset={L - LOOP:.3f}[v];"
                  f"[0:a]afade=t=in:st=0:d=0.15,afade=t=out:st={max(0.0, L - FADE):.3f}:d={min(FADE, L):.3f}[a]")
        subprocess.run(cmd + ["-filter_complex", chain, "-map", "[v]", "-map", "[a]", *enc, *aenc,
                              "-t", f"{L:.3f}", "-movflags", "+faststart", str(dst)], check=True)
    ok = big_text_at_start(dst)  # the check on the cut itself: words on screen from frame 0
    return {"seconds": round(duration(dst), 1), "loops": True, "hooked": hooked, "hookOnFrame0": ok}


if __name__ == "__main__":
    s = Path(sys.argv[1])
    print(json.dumps(make_cut(s, s.with_name(s.stem + "-tt.mp4"), sys.argv[2] if len(sys.argv) > 2 else None)))
