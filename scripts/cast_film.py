"""The Fourball meet the news (1 Jan 2027): a 17 to 20 second film where Dave, Phil, Kev and Gaz are the suspects, the line-up
or the team sheet for whatever everyone's talking about. Made for The Traitors; written so the newsroom and the moments planner
can make one for any event from a few lines of words.

A data/content-queue.json entry with "style": "cast" and a "cast" block:
  {"hook": ["ONE OF THESE FOUR", "IS A *TRAITOR*"],            # two short lines; *stars* = the accent colour
   "tag": "SUSPECT {n} OF 4",                                  # small line over each face, or leave out
   "four": {"dave": "Fills in his own scorecard.", "phil": "...", "kev": "...", "gaz": "..."},   # in this order
   "pause": ["AND THE", "TRAITOR IS…"],                        # the held breath before the reveal
   "reveal": {"who": "gaz", "big": "IT’S GAZ.", "line": "He paid full price."},
   "kicker": "STEVE KNEW.",                                    # optional: Steve has the last word
   "end": {"top": "DON’T BE *GAZ*", "name": "Motocaddy M1 Electric Trolley", "price": 649, "slug": "motocaddy-m1-electric-trolley",
           "line": "The lowest we’ve tracked."}                # or no product: {"top": "...", "line": "..."}
   "colours": {"dark": "#0a0304", "mid": "#b8303c", "accent": "#F3C064"},   # the event's own colours, never its logo or lettering
   "mood": "tense"}                                            # tense (a mystery) or bright (a match day)
Banter, never bullying: nothing about looks, weight, age or anything personal. The pictures follow the season by themselves.

    python scripts/cast_film.py spec.json out.mp4 cover.jpg [--still sheet.jpg]
"""
import io
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LIB, FONTS = ROOT / "assets" / "social" / "library", ROOT / "assets" / "fonts"
W, H, FPS, SR = 1080, 1920, 30, 44100
# one film keeps one season: frosty photos in winter, spring ones from mid-March
PICS = {
    "winter": {"dave": "dave-09-card", "phil": "phil-ls-teach", "kev": "kev-01-stifled-frost", "gaz": "gaz-08-watch-frost", "steve": "steve-07-tea",
               "reveal": {"dave": "dave-09-phone", "phil": "phil-09-wrong", "kev": "kev-06-wince-frost", "gaz": "gaz-07-shock"}},
    "spring": {"dave": "dave-sp-tale", "phil": "phil-sp-sideeye", "kev": "kev-sp-laughing", "gaz": "gaz-sp-driver", "steve": "steve-sp-bench",
               "reveal": {"dave": "dave-sp-tale", "phil": "phil-sp-sideeye", "kev": "kev-sp-laughing", "gaz": "gaz-sp-driver"}},
}


def season(day):
    return "winter" if (day.month, day.day) < (3, 15) or day.month >= 11 else "spring"


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def words(im, text, cy, size, accent, name="Anton-Regular.ttf", width=960, fill=(255, 255, 255)):
    """One centred line, shrunk to fit; *starred* words in the accent colour."""
    d = ImageDraw.Draw(im)
    plain = text.replace("*", "")
    while size > 30 and d.textlength(plain, font=font(name, size)) > width:
        size -= 4
    f, x = font(name, size), (W - d.textlength(plain, font=font(name, size))) / 2
    for n, part in enumerate(text.split("*")):
        d.text((x, cy), part, font=f, fill=accent if n % 2 else fill, anchor="lm")
        x += d.textlength(part, font=f)


def para(im, text, cy, size, fill=(255, 255, 255), width=920):
    d, f = ImageDraw.Draw(im), font("Poppins-Bold.ttf", size)
    if d.textlength(text, font=f) > width:  # two sentences: one each. Otherwise an even split, never one word left over
        two = re.match(r"(.+?[.!?]) (.+)", text)
        ws = text.split()
        halves = [(" ".join(ws[:n]), " ".join(ws[n:])) for n in range(1, len(ws))]
        pick = two.groups() if two and max(d.textlength(x, font=f) for x in two.groups()) <= width else min(halves, key=lambda x: abs(len(x[0]) - len(x[1])))
        if max(d.textlength(x, font=f) for x in pick) <= width:
            for n, l in enumerate(pick):
                d.text((W / 2, cy + n * size * 1.25), l, font=f, fill=fill, anchor="mm")
            return
    lines, cur = [], ""
    for w in text.split():
        if cur and d.textlength(cur + " " + w, font=f) > width:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    for n, l in enumerate(lines):
        d.text((W / 2, cy + n * size * 1.25), l, font=f, fill=fill, anchor="mm")


def graded(name, mid, full):
    """A photo filling the top of the frame: in the event's colour for the line-up, in full colour for the reveal."""
    im = Image.open(LIB / f"{name}.jpg").convert("RGB")
    s = max(W * 1.16 / im.width, 1440 / im.height)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    x = (im.width - int(W * 1.16)) // 2
    im = im.crop((x, 0, x + int(W * 1.16), 1440))
    if not full:
        g = np.asarray(im.convert("L"), np.float32) / 255
        g = np.clip((g - .5) * 1.15 + .5, 0, 1)[..., None]
        im = Image.fromarray((np.clip(g * (np.array(mid, np.float32) * .75 + 70) + (g ** 3) * 40, 0, 255)).astype(np.uint8))
    return im


def shade(dark):
    """How much of the photo shows, top to bottom: soft at the very top, gone by the words."""
    y = np.arange(H, dtype=np.float32)
    v = np.interp(y, [0, 90, 240, 900, 1220, 1480, H], [0, 0, 1, 1, .12, 0, 0])
    x = np.abs(np.arange(W, dtype=np.float32) - W / 2) / (W / 2)
    return (v[:, None] * (1 - .45 * x[None, :] ** 3))[..., None]


def product(slug, src=None):
    """The product photo: given, or the white left-hand part of its share card."""
    if src is not None:
        return src
    card = ROOT / "assets" / "cards" / f"{slug}.jpg"
    if slug and card.exists():
        im = Image.open(card).convert("RGB")
        if im.size == (1200, 630):
            return im.crop((2, 0, 554, 630))
    return None


def scenes(c, day, photo=None):
    col = {"dark": "#0a0304", "mid": "#b8303c", "accent": "#F3C064", **(c.get("colours") or {})}
    dark, mid, acc = rgb(col["dark"]), rgb(col["mid"]), rgb(col["accent"])
    P, out = PICS[season(day)], []
    base = Image.new("RGB", (W, H), dark)
    four = list(c["four"].items())
    assert len(four) == 4 and all(k in P for k, _ in four), "four of dave, phil, kev, gaz"
    # 1. the line-up, all four at once
    grid = Image.new("RGB", (W, H), dark)
    for n, (who, _) in enumerate(four):
        g = graded(P[who], mid, False)
        g = g.resize((int(g.width * .58), int(g.height * .58)), Image.LANCZOS).crop((0, 0, 720, 560))
        grid.paste(g.crop(((g.width - 540) // 2, 0, (g.width - 540) // 2 + 540, 560)), ((n % 2) * 540, 60 + (n // 2) * 500))
    a = np.asarray(grid, np.float32); y = np.arange(H, dtype=np.float32)
    m = np.interp(y, [0, 60, 200, 880, 1060, H], [0, .2, 1, 1, 0, 0])[:, None, None]
    grid = Image.fromarray((a * m + np.array(dark, np.float32) * (1 - m)).astype(np.uint8))
    for n, l in enumerate(c["hook"][:2]):
        words(grid, l, 1150 + n * 170, 150, acc)
    out.append({"t": 2.2, "still": grid, "hit": .5})
    # 2. one by one
    for n, (who, line) in enumerate(four):
        t = base.copy()
        if c.get("tag"):
            para(t, c["tag"].replace("{n}", str(n + 1)), 985, 38)
        words(t, who.upper(), 1140, 210, acc, fill=acc)
        para(t, line, 1320, 60)
        out.append({"t": 2.0, "photo": graded(P[who], mid, False), "text": t, "hit": .5})
    # 3. the held breath
    if c.get("pause"):
        p = base.copy()
        glow = Image.new("RGB", (W, H), dark); ImageDraw.Draw(glow).ellipse((140, 420, 940, 1220), fill=tuple(int(d * .5 + m_ * .3) for d, m_ in zip(dark, mid)))
        p = Image.blend(p, glow.filter(ImageFilter.GaussianBlur(160)), .9)
        for n, l in enumerate(c["pause"][:2]):
            words(p, l, 760 + n * 180, 160, acc)
        out.append({"t": 1.5, "still": p, "quiet": True})
    # 4. the reveal, in full colour
    r = c["reveal"]; t = base.copy()
    words(t, r["big"], 1140, 210, acc, fill=acc); para(t, r["line"], 1320, 62)
    out.append({"t": 2.3, "photo": graded(P["reveal"][r["who"]], mid, True), "text": t, "hit": 1.1})
    if c.get("kicker"):
        t = base.copy(); words(t, c["kicker"], 1150, 190, acc, fill=acc)
        out.append({"t": 1.6, "photo": graded(P["steve"], mid, True), "text": t, "soft": True})
    # 5. what it's all about
    e = c["end"]; g = np.linspace(0, 1, H, dtype=np.float32)[:, None, None] ** 1.5
    end = Image.fromarray(np.repeat((np.array(dark, np.float32) * (1 - g) + np.array(mid, np.float32) * .62 * g), W, 1).astype(np.uint8))
    im = product(e.get("slug"), photo)
    if e.get("price") is not None and im is None:
        raise RuntimeError("no product photo for the end card")
    if im is not None:
        words(end, e["top"], 300, 124, acc)
        ImageDraw.Draw(end).rounded_rectangle((190, 410, 890, 970), 44, fill=(255, 255, 255))
        im = im.copy(); im.thumbnail((640, 500), Image.LANCZOS)
        if im.width < 420:
            k = min(640 / im.width, 500 / im.height); im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        end.paste(im, ((W - im.width) // 2, 690 - im.height // 2))
        words(end, e["name"], 1045, 52, acc, "Poppins-Bold.ttf")
        words(end, f"£{float(e['price']):,.2f}".replace(".00", ""), 1200, 210, acc, fill=acc)
        words(end, e.get("line", ""), 1365, 46, acc, "Poppins-Bold.ttf")
    else:
        words(end, e["top"], 760, 150, acc); para(end, e.get("line", ""), 950, 60)
    words(end, "GOLFPRICEAI.COM", 1460, 66, acc)
    out.append({"t": 3.6, "still": end, "end": True})
    return out, dark


def frame(s, k, sh, dark):
    """Frame k of a scene: a slow push on photos, with a small punch as each one lands."""
    if "still" in s:
        return s["still"]
    q, im = k / FPS, s["photo"]
    z = 1.16 / (1.03 + .07 * q / s["t"] + .05 * max(0, 1 - q / .16))
    w, h_ = W * z, 1440 * z
    x, y = (im.width - w) / 2, (1440 - h_) * .3
    w, x = min(w, im.width), max(0, x); y = max(0, y)
    a = np.asarray(im.resize((W, 1440), Image.BILINEAR, (x, y, x + w, min(1440, y + h_))), np.float32)
    full = np.empty((H, W, 3), np.float32); full[:] = dark; full[90:90 + 1440] = a
    t = np.asarray(s["text"], np.float32)
    bg = full * sh + np.array(dark, np.float32) * (1 - sh)
    diff = np.abs(t - np.array(dark, np.float32)).max(2, keepdims=True)
    on = np.clip(diff / 60, 0, 1) * min(1, .25 + q / .14)
    return Image.fromarray((bg * (1 - on) + t * on).clip(0, 255).astype(np.uint8))


def music(sc, mood):
    """Our own: a heartbeat and a clock for a mystery, drums and a bounce for a match day."""
    total = sum(s["t"] for s in sc); n = int(total * SR); o = np.zeros(n); r = np.random.default_rng(4)

    def put(at, x, g=1.0):
        i = int(at * SR); x = x[:max(0, n - i)]; o[i:i + len(x)] += x * g

    def env(d, k):
        s = np.arange(int(d * SR)) / SR; return s, np.exp(-s * k)

    def thump(f=52):
        s, e = env(.35, 11); return np.sin(2 * np.pi * (f * s + 1.1 * (1 - np.exp(-s * 28)))) * e

    def tone(f, d=.5, k=7):
        s, e = env(d, k); return (np.sin(2 * np.pi * f * s) + .4 * np.sin(4 * np.pi * f * s) + .2 * np.sin(6 * np.pi * f * s)) * e

    def noise(d, k):
        s, e = env(d, k); return r.normal(size=len(s)) * e

    def hit(d):
        return tone(55, d, 3.2) * .9 + tone(110, d, 4) * .4 + noise(d, 22) * .5
    t = 0; tense = mood != "bright"
    lead = [220, 261.6, 329.6, 261.6, 246.9, 293.7, 329.6, 207.7] if tense else [293.7, 370, 440, 587.3, 440, 370, 493.9, 440]
    out_ = [220, 277.2, 329.6, 440, 329.6, 277.2] if tense else lead
    for s in sc:
        end = t + s["t"]
        if s.get("hit"):
            put(t, hit(.9 if s["hit"] < 1 else 2.2), s["hit"])
        if s.get("quiet"):
            for q in (.2, .45, .8, 1.05):
                put(t + q, thump(50), .95)
        elif s.get("soft"):
            put(t, tone(196, 1.2, 4), .5); put(t + .35, tone(246.9, 1.2, 4), .4)
        else:
            k, x, notes = 0, t, out_ if s.get("end") else lead
            while x < end - .12 and x < total - .5:
                put(x, tone(notes[k % len(notes)]), .24 if s.get("end") or not tense else .19)
                if k % 2 == 0:
                    put(x, thump(), .75 if k % 4 == 0 or s.get("end") else .4)
                if tense and not s.get("end"):
                    put(x, np.sin(2 * np.pi * 2400 * env(.05, 1)[0]) * env(.05, 130)[1], .1)
                else:
                    put(x, noise(.05, 90), .12)
                    if k % 4 == 2:
                        put(x, noise(.16, 26), .3)
                k += 1; x += .25
        t = end
    o = np.tanh(o * 1.25) * .72; o[-4000:] *= np.linspace(1, 0, 4000)
    return (o * 32000).astype(np.int16).tobytes()


def check(c):
    """The house rules that can be checked by a machine."""
    text = json.dumps(c, ensure_ascii=False).lower()
    bad = re.findall(r"\b(fat|old man|bald|ugly|weight|diet|wife|drunk|stupid|idiot)\b", text)
    if bad:
        raise ValueError(f"banter, never bullying: {bad}")
    if re.search(r"\bwas £", text):
        raise ValueError("no 'was' prices")


def make(c, out, cover, day=None, photo=None, still=None):
    check(c)
    sc, dark = scenes(c, day or date.today(), photo); sh = shade(dark)
    if still:
        S = Image.new("RGB", (len(sc) * 276, 480))
        for n, s in enumerate(sc):
            S.paste(frame(s, int(s["t"] * FPS * .6), sh, dark).resize((270, 480)), (n * 276, 0))
        S.save(still); return
    raw = Path(str(out) + ".raw"); raw.write_bytes(music(sc, c.get("mood", "tense")))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", str(raw), "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-15:TP=-1.5", "-ar", str(SR), "-movflags", "+faststart", "-shortest", str(out)], stdin=subprocess.PIPE)
    for s in sc:
        last = None
        for k in range(round(s["t"] * FPS)):
            if last is None or "photo" in s:
                last = frame(s, k, sh, dark).tobytes()
            ff.stdin.write(last)
    ff.stdin.close(); code = ff.wait(); raw.unlink(missing_ok=True)
    if code:
        raise RuntimeError("the film didn't render")
    sc[0]["still"].save(cover, quality=92)


if __name__ == "__main__":
    a = sys.argv[1:]
    make(json.loads(Path(a[0]).read_text(encoding="utf-8")), a[1], a[2], still=a[a.index("--still") + 1] if "--still" in a else None)
