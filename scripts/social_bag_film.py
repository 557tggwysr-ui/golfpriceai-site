"""Build Your Bag beat film, the edit (John, 4 Dec 2026: "bigger and better, selecting clubs and screen
changes on the beat of the track").

Takes the stills from scripts/social_bag_film_rec.mjs and the original track, finds the beats and cuts on
them: hook words on the first four beats, the phone slams in on the fifth, then each pick gets three beats
(pick screen, tap, bag and total), the full-bag total lands, and the end card closes it.

    python3 scripts/social_bag_film.py <stills-folder> <track.wav> <out.mp4>
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ANTON = ROOT / "assets" / "fonts" / "Anton-Regular.ttf"
POPPINS = ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"
W, H, FPS = 1080, 1920, 30
BG, GOLD, GREEN, INK = (10, 16, 12), (240, 196, 84), (52, 190, 90), (245, 245, 240)
SCREEN_W, CROP = 860, 0.8  # phone screen width, and how much of the page height shows
_fonts = {}


def font(size, body=False):
    k = (size, body)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(str(POPPINS if body else ANTON), int(size))
    return _fonts[k]


# The track's beats, measured once with librosa (4 Dec 2026, ~112 BPM). Fixed here so the cuts land the
# same on every machine; librosa versions disagree about where the first beat is.
BEATS = [0.58, 1.11, 1.65, 2.18, 2.69, 3.23, 3.76, 4.3, 4.83, 5.36, 5.9, 6.43, 6.97, 7.5, 8.03, 8.57, 9.1,
         9.64, 10.15, 10.68, 11.22, 11.75, 12.28, 12.82, 13.35, 13.89, 14.42, 14.95, 15.46]


def beats(track):
    import wave
    try:
        with wave.open(str(track)) as w:
            return list(BEATS), w.getnframes() / w.getframerate()
    except Exception:
        pass
    import librosa
    y, sr = librosa.load(track, sr=None)
    _, b = librosa.beat.beat_track(y=y, sr=sr)
    t = [float(x) for x in librosa.frames_to_time(b, sr=sr)]
    return t, len(y) / sr


def ease_out(k):
    return 1 - (1 - max(0.0, min(1.0, k))) ** 3


def back_out(k):  # overshoot then settle: the "slam"
    k = max(0.0, min(1.0, k))
    c = 1.9
    return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2


def screen(img):
    w, h = img.size
    img = img.crop((0, 0, w, int(h * CROP)))
    sh = int(SCREEN_W * img.size[1] / img.size[0])
    return img.resize((SCREEN_W, sh), Image.LANCZOS)


def phone(scr):
    """The screen in a rounded black phone body, with a soft shadow."""
    pad = 22
    pw, ph = scr.size[0] + pad * 2, scr.size[1] + pad * 2
    body = Image.new("RGBA", (pw + 80, ph + 80), (0, 0, 0, 0))
    sh = Image.new("RGBA", body.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((40, 52, 40 + pw, 52 + ph), 70, fill=(0, 0, 0, 170))
    body.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(body)
    d.rounded_rectangle((40, 40, 40 + pw, 40 + ph), 70, fill=(18, 18, 18, 255), outline=(70, 70, 70, 255), width=3)
    mask = Image.new("L", scr.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, scr.size[0] - 1, scr.size[1] - 1), 50, fill=255)
    body.paste(scr, (40 + pad, 40 + pad), mask)
    return body


def centred(d, y, text, f, fill, stroke=0):
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=BG)


def money(v):
    return f"£{v:,.2f}"


def num(s):
    try:
        return float(str(s).replace("£", "").replace(",", ""))
    except ValueError:
        return 0.0


def backdrop(t):
    bg = Image.new("RGB", (W, H), BG)
    glow = Image.new("RGB", (W, H), BG)
    g = ImageDraw.Draw(glow)
    r = 700 + 40 * math.sin(t * 2)
    g.ellipse((W / 2 - r, 900 - r, W / 2 + r, 900 + r), fill=(28, 66, 38))
    return Image.blend(bg, glow.filter(ImageFilter.GaussianBlur(160)), 0.9)


def render(stills, track, out):
    stills = Path(stills)
    meta = json.loads((stills / "meta.json").read_text())
    picks = meta["picks"]
    bt, dur = beats(track)
    while len(bt) < 6 + 3 * len(picks) + 6:  # pad a short beat list with the same spacing
        bt.append(bt[-1] + (bt[-1] - bt[-2]))
    scr = {"start": screen(Image.open(stills / "B_start.png").convert("RGB"))}
    for k in range(len(picks)):
        scr[f"A{k}"] = screen(Image.open(stills / f"A{k}.png").convert("RGB"))
        scr[f"B{k}"] = screen(Image.open(stills / f"B{k}.png").convert("RGB"))
    phones = {k: phone(v) for k, v in scr.items()}
    PH_Y = 300

    # the cut list: (start time, screen key, label, pick index or None, kind)
    cuts = [(bt[4], "start", "START EMPTY", None, "slam")]
    for k, p in enumerate(picks):
        b0 = 5 + 3 * k
        cuts += [(bt[b0], f"A{k}", p["label"].upper(), k, "pick"),
                 (bt[b0 + 1], f"A{k}", p["label"].upper(), k, "tap"),
                 (bt[b0 + 2], f"B{k}", p["label"].upper(), k, "bag")]
    hero = bt[5 + 3 * len(picks)]
    end = bt[5 + 3 * len(picks) + 3]
    final_total = num(picks[-1]["total"]) if picks else 0
    hook = [(bt[0], "BUILD"), (bt[1], "YOUR WHOLE"), (bt[2], "BAG"), (bt[3], "ON ONE SCREEN")]

    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(track),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
                            stdin=subprocess.PIPE)
    frames = int(dur * FPS)
    for i in range(frames):
        t = i / FPS
        f = backdrop(t).convert("RGBA")
        d = ImageDraw.Draw(f)
        if t < bt[4]:  # the hook: a word on each beat, each one punching in
            shown = [w for (s, w) in hook if t >= s]
            y = 560
            for j, (s, w) in enumerate(hook):
                if t < s:
                    continue
                k = ease_out((t - s) / 0.18)
                size = int((150 if w in ("BAG",) else 120) * (1.25 - 0.25 * k))
                col = GOLD if w == "BAG" else INK
                centred(d, y + (1 - k) * 30, w, font(size), col)
                y += size + 30
            if not shown:
                centred(d, 880, "·", font(80), GOLD)
        elif t < end:
            cur = max((c for c in cuts if c[0] <= t), key=lambda c: c[0], default=cuts[0])
            s, key, label, k, kind = cur
            if t >= hero:  # the full-bag total: phone eases down and back, total takes the top
                key, kind = f"B{len(picks) - 1}", "hero"
            ph = phones[key]
            since = t - s
            scale, dy = 1.0, 0
            if kind == "slam":
                dy = int((1 - back_out(since / 0.45)) * 1400)
            elif kind in ("pick", "bag"):
                scale = 1 + 0.07 * (1 - ease_out(since / 0.28))  # zoom punch on the cut
            elif kind == "tap":
                scale = 1 - 0.015 * math.sin(min(1, since / 0.2) * math.pi)
            elif kind == "hero":
                scale = 1 - 0.18 * ease_out((t - hero) / 0.5)
            img = ph if abs(scale - 1) < 1e-3 else ph.resize((int(ph.size[0] * scale), int(ph.size[1] * scale)), Image.BILINEAR)
            x = (W - img.size[0]) // 2
            y = PH_Y + dy + (ph.size[1] - img.size[1]) // 2 + (int(120 * ease_out((t - hero) / 0.5)) if kind == "hero" else 0)
            f.alpha_composite(img, (x, y))
            # the tap: a finger dot and a gold ring that opens on the beat
            if kind == "tap" and k is not None:
                tx, ty = picks[k]["tap"]
                sx = x + int((40 + 22 + tx * SCREEN_W) * scale)
                sy = y + int((40 + 22 + ty / CROP * scr[key].size[1]) * scale)
                r = 40 + 130 * ease_out(since / 0.4)
                a = int(255 * (1 - ease_out(since / 0.5)))
                ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                rd = ImageDraw.Draw(ring)
                rd.ellipse((sx - r, sy - r, sx + r, sy + r), outline=GOLD + (a,), width=16)
                rd.ellipse((sx - 46, sy - 46, sx + 46, sy + 46), fill=GOLD + (int(a * 0.55),))
                rd.ellipse((sx - 30, sy - 30, sx + 30, sy + 30), fill=(255, 255, 255, 200))
                f.alpha_composite(ring)
            # top band: the pick label, or the running total once a pick lands
            top = ImageDraw.Draw(f)
            if kind == "hero":
                k2 = ease_out((t - hero) / 0.3)
                centred(top, 70, "THE WHOLE BAG", font(76), INK)
                centred(top, 160, money(final_total), font(int(150 * (1.3 - 0.3 * k2))), GOLD)
                centred(top, 345, "Lowest UK prices, checked every 6 hours", font(38, True), INK)
            elif kind == "slam":
                centred(top, 110, label, font(110), INK)
            else:
                prev = num(picks[k - 1]["total"]) if k else 0.0
                tot = num(picks[k]["total"])
                if kind == "bag":
                    v = prev + (tot - prev) * ease_out(since / 0.3)
                    pop = 1 + 0.25 * (1 - ease_out(since / 0.25))
                else:
                    v, pop = prev, 1.0
                chip = f"{k + 1}/{len(picks)}  {label}"
                cw = top.textlength(chip, font=font(44, True)) + 60
                top.rounded_rectangle(((W - cw) / 2, 40, (W + cw) / 2, 112), 36, fill=GREEN)
                centred(top, 50, chip, font(44, True), (255, 255, 255))
                centred(top, 130, money(v), font(int(120 * pop)), GOLD)
        else:  # the end card
            k = ease_out((t - end) / 0.3)
            centred(d, 640 - (1 - k) * 40, "BUILD YOUR BAG", font(130), INK)
            centred(d, 800, "One screen. Every club. One total.", font(44, True), INK)
            url = "golfpriceai.com"
            uw = d.textlength(url, font=font(92))
            d.rounded_rectangle(((W - uw) / 2 - 50, 950, (W + uw) / 2 + 50, 1100), 75, fill=GOLD)
            centred(d, 965, url, font(92), BG)
        proc.stdin.write(f.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    return proc.returncode


if __name__ == "__main__":
    sys.exit(render(*sys.argv[1:4]))
