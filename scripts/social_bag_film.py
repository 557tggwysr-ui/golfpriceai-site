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
SCREEN_W = 760  # the phone's screen on the film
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


def screen(img, y0=0.0, y1=0.62):
    """The part of the page that matters (fractions of its height), as wide as the phone."""
    w, h = img.size
    img = img.crop((0, int(h * y0), w, int(h * y1)))
    return img.resize((SCREEN_W, int(SCREEN_W * img.size[1] / img.size[0])), Image.LANCZOS)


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


def fit(d, text, size, maxw):
    while d.textlength(text, font=font(size)) > maxw:
        size -= 4
    return font(size)


def render(stills, track, out):
    """v2 (1 Jan 2027): opens on the question with the phone already there, names every product in big type, and answers
    with the total. The words stay below 288px and the buttons above 1500, clear of the apps' own controls."""
    stills = Path(stills)
    meta = json.loads((stills / "meta.json").read_text())
    picks = meta["picks"]
    bt, dur = beats(track)
    while len(bt) < 6 + 3 * len(picks) + 6:
        bt.append(bt[-1] + (bt[-1] - bt[-2]))
    op = lambda n: Image.open(next(p for p in (stills / f"{n}.png", stills / f"{n}.jpg") if p.exists())).convert("RGB")
    A0, A1, B0, B1 = 0.085, 0.64, 0.085, 0.64  # the product card, and the bag with its total
    phones = {"start": phone(screen(op(f"B{len(picks) - 1}"), B0, 0.475))}  # the full bag, without giving the total away
    for k in range(len(picks)):
        phones[f"A{k}"] = phone(screen(op(f"A{k}"), A0, A1))
        phones[f"B{k}"] = phone(screen(op(f"B{k}"), B0, B1))
    PH_Y = 580
    cuts = [(0.0, "start", None, "hook")]
    for k in range(len(picks)):
        b0 = 2 + 3 * k
        cuts += [(bt[b0], f"A{k}", k, "pick"), (bt[b0 + 1], f"A{k}", k, "tap"), (bt[b0 + 2], f"B{k}", k, "bag")]
    hero, end = bt[2 + 3 * len(picks)], bt[2 + 3 * len(picks) + 5]
    final_total = num(picks[-1]["total"])
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(track),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
                            stdin=subprocess.PIPE)
    for i in range(int(dur * FPS)):
        proc.stdin.write(frame(i / FPS, phones, cuts, picks, bt, hero, end, final_total, meta, PH_Y, (A0, A1)).tobytes())
    proc.stdin.close()
    proc.wait()
    frame(0.0, phones, cuts, picks, bt, hero, end, final_total, meta, PH_Y, (A0, A1)).save(str(out).replace(".mp4", "-cover.jpg"), quality=92)
    return proc.returncode


def frame(t, phones, cuts, picks, bt, hero, end, final_total, meta, PH_Y, crop):
    f = backdrop(t).convert("RGBA")
    d = ImageDraw.Draw(f)
    if t >= end:
        k = ease_out((t - end) / 0.3)
        centred(d, 600 - (1 - k) * 40, "GOLF BAG", font(170), INK)
        centred(d, 800 - (1 - k) * 40, "BUILDER", font(170), GOLD)
        centred(d, 1040, "Free. Your clubs, your total.", font(50, True), INK)
        url = "golfpriceai.com"
        uw = d.textlength(url, font=font(92))
        d.rounded_rectangle(((W - uw) / 2 - 50, 1150, (W + uw) / 2 + 50, 1300), 75, fill=GOLD)
        centred(d, 1165, url, font(92), BG)
        return f.convert("RGB")
    s, key, k, kind = max((c for c in cuts if c[0] <= t), key=lambda c: c[0])
    if t >= hero:
        key, kind, s = f"B{len(picks) - 1}", "hero", hero
    ph, since, scale = phones[key], t - s, 1.0
    if kind == "hook":
        scale = 1 + 0.03 * math.sin(t * 2.2)
    elif kind in ("pick", "bag"):
        scale = 1 + 0.07 * (1 - ease_out(since / 0.28))
    elif kind == "tap":
        scale = 1 - 0.015 * math.sin(min(1, since / 0.2) * math.pi)
    img = ph if abs(scale - 1) < 1e-3 else ph.resize((int(ph.size[0] * scale), int(ph.size[1] * scale)), Image.BILINEAR)
    x = (W - img.size[0]) // 2
    y = PH_Y + (ph.size[1] - img.size[1]) // 2
    f.alpha_composite(img, (x, y))
    if kind == "tap":
        tx, ty = picks[k]["tap"]
        sh = ph.size[1] - 80 - 44
        sx = x + int((62 + tx * SCREEN_W) * scale)
        sy = y + int((62 + (ty - crop[0]) / (crop[1] - crop[0]) * sh) * scale)
        r, a = 40 + 130 * ease_out(since / 0.4), int(255 * (1 - ease_out(since / 0.5)))
        ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rd = ImageDraw.Draw(ring)
        rd.ellipse((sx - r, sy - r, sx + r, sy + r), outline=GOLD + (a,), width=16)
        rd.ellipse((sx - 30, sy - 30, sx + 30, sy + 30), fill=(255, 255, 255, 200))
        f.alpha_composite(ring)
    top = ImageDraw.Draw(f)
    if kind == "hook":
        centred(top, 292, "WHAT DOES THIS", font(92), INK)
        centred(top, 400, "GOLF BAG COST?", font(132), GOLD)
    elif kind == "hero":
        k2 = ease_out(since / 0.3)
        centred(top, 292, "THE TOTAL", font(76), INK)
        centred(top, 385, money(final_total), font(int(118 * (1.3 - 0.3 * k2))), GOLD)
    else:
        prev, tot = (num(picks[k - 1]["total"]) if k else 0.0), num(picks[k]["total"])
        name = picks[k]["show"].upper()
        centred(top, 292, name, fit(top, name, 92, 980), INK)
        if kind == "bag":
            v, pop = prev + (tot - prev) * ease_out(since / 0.3), 1 + 0.2 * (1 - ease_out(since / 0.25))
            centred(top, 398, money(v), font(int(112 * pop)), GOLD)
        else:
            centred(top, 398, picks[k]["price"] if picks[k]["price"].startswith("£") else money(num(picks[k]["price"])), font(112), GREEN)
    if kind != "hook":
        centred(top, 556, f"Live UK prices, {meta.get('day', '')}", font(32, True), (200, 214, 204))
    return f.convert("RGB")


if __name__ == "__main__":
    sys.exit(render(*sys.argv[1:4]))
