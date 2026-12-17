"""Community-question films (17 Dec 2026): John wanted the "filler" posts brought up to standard. The old ones
were a single still photo with a headline. These move, use the Fourball cast, and end on the question with the
branding on the same scene.

  castcall  "Who's the Big Dave in your four-ball?": the cast's roll call (each one's photo, name and trait slam
            in), then all five together and the question. Tag them.
  weather   "Worst weather you've still played in?": a five-level weather scale that gets worse on screen
            (drizzle, sideways rain, frost, hail, snow), then the question. Comment your level.

Run: python scripts/community_film.py <post id> <castcall|weather>
"""
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_advent as AD  # noqa: E402  (easing)
import agent_cine as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "assets" / "social" / "library"
W, H, FPS = 1080, 1920, 30
GOLD, CREAM, YELLOW, NEON = (240, 196, 70), (246, 240, 226), (255, 214, 0), (120, 230, 120)
BG = (10, 34, 20)
ease = AD._ease

BEAT0, BEAT = 0.58, 60 / 112.5  # the Build Your Bag track (assets/social/music/bag-funk.m4a)


def b(k):
    return BEAT0 + BEAT * k


CAST = [("BIG DAVE", "dave-05-speech.jpg", "BUYS THE ROUND.", "LOSES THE BALL."),
        ("PHIL", "phil-09-actually.jpg", "KNOWS THE RULES.", "ALL OF THEM."),
        ("STEADY STEVE", "steve-07-tea.jpg", "FAIRWAY. FAIRWAY.", "FAIRWAY."),
        ("GAZ", "gaz-01-unbox.jpg", "NEW KIT", "EVERY MONTH."),
        ("KEV", "kev-06-stifled.jpg", "LAUGHS AT", "YOUR DUFF.")]

WEATHER = [("DRIZZLE", "BASICALLY SUNSHINE"), ("SIDEWAYS RAIN", "UMBRELLA INSIDE OUT"), ("FROST", "TEMPORARY GREENS"),
           ("HAIL", "STILL FINISHED THE 18"), ("SNOW", "ORANGE BALL OUT")]


def backdrop(photo=None, dim=170, blur=10):
    if photo:
        im = ImageOps.fit(Image.open(photo).convert("RGB"), (W // 3, H // 3), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur)).resize((W, H), Image.BILINEAR).convert("RGBA")
        im.alpha_composite(Image.new("RGBA", (W, H), BG + (dim,)))
        return im
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(0, H, 4):
        k = 1 - abs(y / H - 0.45) * 2
        d.rectangle([0, y, W, y + 4], fill=(int(10 + 12 * k), int(34 + 26 * k), int(20 + 12 * k), 255))
    return im


def portrait(file, name, w=620, h=780, label_size=64):
    c = Image.new("RGBA", (w, h + 60), (0, 0, 0, 0))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 40, fill=255)
    p = ImageOps.fit(Image.open(LIB / file).convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.3))
    c.paste(p, (0, 0), m)
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 40, outline=GOLD + (255,), width=8)
    f = C.cfont(label_size)
    tw = f.getlength(name)
    d.rounded_rectangle([w / 2 - tw / 2 - 30, h - 40, w / 2 + tw / 2 + 30, h + 50], 22, fill=YELLOW + (255,))
    d.text((w / 2 - tw / 2, h - 34), name, font=f, fill=(16, 24, 18, 255))
    return c


def place(im, c, cx, cy, scale=1.0, angle=0.0, alpha=1.0):
    x = c if scale == 1 and not angle else c.resize((max(1, int(c.width * scale)), max(1, int(c.height * scale))), Image.BILINEAR)
    if angle:
        x = x.rotate(angle, Image.BILINEAR, expand=True)
    if alpha < 1:
        x = x.copy()
        x.putalpha(x.getchannel("A").point(lambda v: int(v * alpha)))
    sh = Image.new("RGBA", (x.width // 4, x.height // 4), (0, 0, 0, 0))
    sh.putalpha(x.getchannel("A").resize(sh.size).point(lambda v: int(v * 0.5)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)).resize(x.size, Image.BILINEAR), (int(cx - x.width / 2 + 10), int(cy - x.height / 2 + 24)))
    im.alpha_composite(x, (int(cx - x.width / 2), int(cy - x.height / 2)))


def brand(im, t):
    """The branding on the last scene (no separate end card: John, 17 Dec), on its own dark band."""
    if t > -0.3:
        p = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
        ImageDraw.Draw(p).rectangle([0, 0, W, 260], fill=(6, 20, 12, int(190 * min(1.0, (t + 0.3) / 0.3))))
        im.alpha_composite(p, (0, H - 260))
    C.kinetic(im, "GOLFPRICEAI.COM", 1760, 92, t, colour=GOLD)
    C.kinetic(im, "FULL SWING. NOT FULL PRICE.", 1845, 36, t - 0.3, colour=NEON)


# ---------------------------------------------------------------- the roll call
def castcall():
    """On the beat of the Build Your Bag track (John, 17 Dec): each of the five gets two beats, card on the first,
    the punchline on the second."""
    cards = [portrait(f, n) for n, f, _, _ in CAST]
    small = [portrait(f, n, 300, 380, 40) for n, f, _, _ in CAST]
    bg = backdrop()
    T0, T_ALL = b(2), b(12)

    def at(t):
        im = bg.copy()
        if t < T0:  # climax first: Big Dave, and the claim
            place(im, cards[0], W / 2, 1000, 0.8 + 0.2 * ease(t / 0.2), -4 * (1 - ease(t / 0.2)))
            C.kinetic(im, "EVERY FOUR-BALL", 230, 100, t - b(0), colour=CREAM)
            C.kinetic(im, "HAS A BIG DAVE", 350, 110, t - b(1), colour=YELLOW)
            return im
        if t < T_ALL:
            i = min(4, int((t - T0) / (2 * BEAT)))
            dt = t - b(2 + 2 * i)
            if i:  # the last one, sliding off
                k = ease(dt / 0.18)
                place(im, cards[i - 1], W / 2 - 900 * k, 880, 1.0, 6 * k)
            k = ease(dt / 0.16)
            place(im, cards[i], W / 2 + 700 * (1 - k), 880, 1.0, (-3 if i % 2 else 3) * (1 - k))
            name, _, a, bb = CAST[i]
            C.kinetic(im, "THE ROLL CALL", 200, 70, 1, colour=GOLD)
            C.kinetic(im, a, 1430, 84, dt, colour=CREAM)
            C.kinetic(im, bb, 1540, 96, dt - BEAT, colour=YELLOW)
            return im
        dt = t - T_ALL  # all five on the beat, then the question
        for j in range(5):
            cx, cy = (210 + j * 330, 900) if j < 3 else (375 + (j - 3) * 330, 1300)
            k = ease((dt - j * BEAT / 4) / 0.18)
            if k > 0:
                place(im, small[j], cx, cy, 0.7 + 0.3 * k, 0, min(1.0, k * 1.5))
        C.kinetic(im, "WHO'S THE BIG DAVE", 270, 96, t - b(13), colour=CREAM)
        C.kinetic(im, "IN YOUR FOUR-BALL?", 385, 96, t - b(14), colour=YELLOW)
        C.kinetic(im, "TAG THEM. THEY'LL NEVER KNOW.", 1590, 54, t - b(15), colour=GOLD)
        brand(im, t - b(16))
        return im
    return at, round(b(19) + 0.1, 2), "bag"


# ---------------------------------------------------------------- the weather scale
def weather():
    bg = backdrop(LIB / "mates-phone-scorecard.jpg", dim=185, blur=14)
    rnd = random.Random(7)
    drops = [(rnd.random(), rnd.random(), rnd.uniform(0.6, 1.4)) for _ in range(420)]
    T0, STEP = 1.4, 1.35
    T_ASK = T0 + STEP * 5

    def effects(im, lvl, t):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        if lvl >= 3:  # frost creeps in from the edges
            fr = Image.new("L", (W // 4, H // 4), 0)
            ImageDraw.Draw(fr).rectangle([0, 0, W // 4, H // 4], fill=110)
            ImageDraw.Draw(fr).rounded_rectangle([12, 20, W // 4 - 12, H // 4 - 20], 60, fill=0)
            lay.alpha_composite(Image.merge("RGBA", (Image.new("L", fr.size, 225), Image.new("L", fr.size, 240), Image.new("L", fr.size, 255),
                                                     fr.filter(ImageFilter.GaussianBlur(14)))).resize((W, H), Image.BILINEAR))
        if lvl in (1, 2):  # rain: more of it, and more sideways
            n, slant, ln = (140, 0.15, 40) if lvl == 1 else (360, 0.9, 70)
            for x, y, s in drops[:n]:
                yy = (y * H + t * 2200 * s) % H
                xx = (x * (W + 600) - 300 + yy * slant) % (W + 200) - 100
                d.line([(xx, yy), (xx + ln * slant, yy + ln)], fill=(200, 220, 255, 150), width=3)
        if lvl == 4:  # hail
            for x, y, s in drops[:260]:
                yy = (y * H + t * 2600 * s) % H
                d.ellipse([x * W - 7, yy - 7, x * W + 7, yy + 7], fill=(250, 250, 255, 230))
        if lvl == 5:  # snow, heavy
            for x, y, s in drops[:230]:
                yy = (y * H + t * 260 * s) % H
                xx = (x * W + math.sin(t * 2 + y * 9) * 40) % W
                r = 3 + 5 * s
                d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 255, 255, 235))
        im.alpha_composite(lay)

    def meter(im, lvl):
        d = ImageDraw.Draw(im)
        f = C.cfont(40)
        for j in range(5):
            y = 1540 - j * 150
            on = j < lvl
            d.rounded_rectangle([60, y - 60, 180, y + 60], 20, fill=(YELLOW if j == lvl - 1 else GOLD if on else (40, 60, 48)) + (255,))
            d.text((120 - f.getlength(str(j + 1)) / 2, y - 26), str(j + 1), font=f, fill=(16, 24, 18, 255))

    def plate(im, y0, y1):  # a dark panel behind the words, so the weather never hides them
        p = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(p).rounded_rectangle([230 if y0 > 0 else 60, y0, W - 50, y1], 36, fill=(6, 20, 12, 232), outline=GOLD + (255,), width=4)
        im.alpha_composite(p)

    def at(t):
        im = bg.copy()
        if t < T0:  # climax first: the worst of it
            effects(im, 5, t)
            p = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(p).rounded_rectangle([60, 660, W - 60, 1110], 40, fill=(6, 20, 12, 232), outline=GOLD + (255,), width=4)
            im.alpha_composite(p)
            C.kinetic(im, "WORST WEATHER", 760, 120, t, colour=(255, 255, 255))
            C.kinetic(im, "YOU'VE STILL", 890, 120, t - 0.1, colour=(255, 255, 255))
            C.kinetic(im, "PLAYED IN?", 1020, 140, t - 0.2, colour=YELLOW)
            return im
        if t < T_ASK:
            lvl = min(5, int((t - T0) / STEP) + 1)
            dt = t - T0 - (lvl - 1) * STEP
            effects(im, lvl, t)
            plate(im, 680, 1090)
            meter(im, lvl)
            tp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(tp).rounded_rectangle([100, 160, W - 100, 280], 30, fill=(6, 20, 12, 232))
            im.alpha_composite(tp)
            C.kinetic(im, "THE GOLFER'S WEATHER SCALE", 220, 60, 1 if lvl > 1 else dt, colour=YELLOW)
            C.kinetic(im, f"LEVEL {lvl}", 760, 90, dt, colour=GOLD, maxw=W - 300)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            C.kinetic(lay, WEATHER[lvl - 1][0], 900, 130, dt - 0.08, colour=(255, 255, 255), maxw=W - 300)
            C.kinetic(lay, WEATHER[lvl - 1][1], 1030, 58, dt - 0.25, colour=YELLOW, maxw=W - 300)
            im.alpha_composite(lay, (90, 0))
            return im
        dt = t - T_ASK
        effects(im, 5, t)
        plate(im, 620, 1160)
        meter(im, 5)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))  # centred on its panel, clear of the scale
        C.kinetic(lay, "WHAT LEVEL HAVE", 700, 100, dt, colour=(255, 255, 255), maxw=W - 360)
        C.kinetic(lay, "YOU PLAYED IN?", 830, 110, dt - 0.1, colour=YELLOW, maxw=W - 360)
        C.kinetic(lay, "COMMENT 1 TO 5", 1010, 80, dt - 0.4, colour=GOLD, maxw=W - 360)
        C.kinetic(lay, "WINNERS ONLY", 1110, 50, dt - 0.6, colour=(255, 255, 255), maxw=W - 360)
        im.alpha_composite(lay, (90, 0))
        brand(im, dt - 1.4)
        return im
    return at, T_ASK + 4.0, [(0.1, "pluck")] + [(T0 + i * STEP, "pluck") for i in range(5)] + [(T_ASK, "tada")]


def soundtrack(wav, dur, seed, cues):
    if cues == "bag":  # the funky Build Your Bag track, from its start so the beats line up with b(k)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(ROOT / "assets" / "social" / "music" / "bag-funk.m4a"), "-t", f"{dur:.2f}",
                        "-af", f"afade=t=out:st={dur - 0.5:.2f}:d=0.5", "-ac", "2", "-ar", "44100", str(wav)], check=True)
        return
    import wave
    import numpy as np
    import agent_audio as Au
    Au.soundtrack("headline", {"music": "upbeat"}, dur, wav, seed=seed)
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767 * 0.8
    for i, (at, kind) in enumerate(cues):
        s = {"pluck": Au.pluck(523 * 2 ** ((i % 6) / 12), 0.25), "tada": Au.tada()}[kind]
        j = int(at * sr)
        s = s[:max(0, len(x) - j)]
        x[j:j + len(s)] += s * (0.45 if kind == "pluck" else 0.7)
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def main(pid, mode):
    at, dur, cues = {"castcall": castcall, "weather": weather}[mode]()
    out = ROOT / "social-videos" / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = out.with_name(out.stem + ".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    cover = None
    for i in range(int(dur * FPS)):
        t = i / FPS
        im = at(t).convert("RGB")
        if abs(t - (dur - 1.0)) < 0.5 / FPS:  # the cover: the question, with the cast or the storm
            cover = im.copy()
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    wav = out.with_suffix(".wav")
    try:
        soundtrack(wav, dur, pid, cues)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
    except Exception as e:
        print("community film sound skipped:", e)
        silent.replace(out)
    wav.unlink(missing_ok=True)
    if cover is not None:
        cover.save(ROOT / "social" / "thumbs" / f"{pid}.jpg", quality=92)
        cover.crop((0, 200, W, 1550)).save(ROOT / "social" / "cards" / f"{pid}.jpg", quality=92)
    print("community film:", pid, mode)


if __name__ == "__main__":
    main(*sys.argv[1:3])
