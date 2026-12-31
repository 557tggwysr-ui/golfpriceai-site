"""Brush styles for everyday posts (John approved 21 Nov 2026), from the creative brief in .github/SOCIAL.md.

  * humour   (Style A, golf humour): full-screen golf photo with a slow push-in, a dark green
               brush-stroke banner with the set-up at the top, then the punchline lands in a yellow
               brush banner with a comic arrow and burst marks; a quiet brand frame to close.
  * headline (Style B, big headline): full-screen photo, one oversized central headline in white
               and yellow, an underline swoosh, a dark green banner with the supporting line, an
               optional price pill (real prices only); quiet brand frame to close.
  * carousel slides (1080x1350): a cover in Style B, then numbered slides on deep green, and a
               "save this" closing slide. For educational, myth-buster and data posts.

Brand colours for everyday posts: deep golf green, white, bright yellow, natural greens. Big moments
keep their own colours (LOOKS in agent_cine.py). All words are drawn here, never baked into a photo.
Mark the word to highlight in yellow with *stars*: "Every golfer *knows* this".
"""
import math
import random
import re
from pathlib import Path
from moving_first import mark  # notes each piece of a carousel's cover, so slide 1 can move

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
W, H = 1080, 1920
GREEN = (16, 52, 32)        # deep golf green (banners)
GREEN2 = (10, 34, 20)
YELLOW = (255, 214, 0)
WHITE = (255, 255, 255)
INKD = (14, 28, 18)
HEAD_FONT = ROOT / "assets" / "fonts" / "LuckiestGuy-Regular.ttf"
HAND_FONT = ROOT / "assets" / "fonts" / "PermanentMarker-Regular.ttf"
BODY_FONT = ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"
_f, _img, _big = {}, {}, {}


def font(size, kind="head"):
    key = (kind, size)
    if key not in _f:
        path = {"head": HEAD_FONT, "hand": HAND_FONT, "body": BODY_FONT}[kind]
        try:
            _f[key] = ImageFont.truetype(str(path), size)
        except OSError:
            _f[key] = ImageFont.load_default()
    return _f[key]


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t):  # overshoot then settle
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def load_photo(path):
    """A library photo (path relative to the site root, or absolute)."""
    if not path:
        return None
    if path not in _img:
        p = Path(path)
        p = p if p.is_absolute() else ROOT / str(path).lstrip("/")
        try:
            _img[path] = Image.open(p).convert("RGB")
        except Exception:
            _img[path] = None
    return _img[path]


def cover(img, w, h, zoom=1.0, focus=(0.5, 0.45)):
    """Fill w x h with the photo (crop to fit), pushed in by `zoom` around the focus point."""
    if img is None:
        g = Image.new("RGB", (w, h), GREEN2)
        return g
    s = max(w / img.width, h / img.height) * zoom
    rw, rh = int(img.width * s + 1), int(img.height * s + 1)
    key = (id(img), rw, rh)
    big = _big.get(key)
    if big is None:
        big = img.resize((rw, rh), Image.LANCZOS)
        if len(_big) > 12:
            _big.clear()
        _big[key] = big
    x = int((rw - w) * focus[0])
    y = int((rh - h) * focus[1])
    return big.crop((x, y, x + w, y + h))


def parse_marked(text):
    """'Every golfer *knows* this' -> [('Every', False), ('golfer', False), ('knows', True), ('this', False)]"""
    out = []
    for part in re.split(r"(\*[^*]+\*)", str(text)):
        hi = part.startswith("*") and part.endswith("*")
        for w in part.strip("*").split():
            if out and re.fullmatch(r"[,.!?;:\u2026]+", w):  # "*shaft*, mate": keep the comma on its word
                out[-1] = (out[-1][0] + w, out[-1][1])
            else:
                out.append((w, hi))
    return out


def layout(words, f, maxw):
    lines, cur = [], []
    for w, hi in words:
        trial = " ".join(x for x, _ in cur + [(w, hi)])
        if cur and f.getlength(trial) > maxw:
            lines.append(cur)
            cur = [(w, hi)]
        else:
            cur.append((w, hi))
    if cur:
        lines.append(cur)
    return lines


def fit(text, maxw, size, minimum, max_lines, kind="head", upper=True):
    words = [(w.upper() if upper else w, hi) for w, hi in parse_marked(text)]
    while True:
        f = font(size, kind)
        lines = layout(words, f, maxw)
        if (len(lines) <= max_lines and all(f.getlength(" ".join(w for w, _ in ln)) <= maxw for ln in lines)) or size <= minimum:
            return f, lines, size
        size -= 6


def draw_words(d, lines, f, size, cx, top, base=WHITE, hi=YELLOW, stroke=0, stroke_fill=INKD, lh=1.02, shadow=False, align="center", x0=None):
    y = top
    for ln in lines:
        txt = " ".join(w for w, _ in ln)
        wdt = f.getlength(txt)
        x = cx - wdt / 2 if align == "center" else x0
        for w, is_hi in ln:
            if shadow:
                d.text((x + 6, y + 8), w, font=f, fill=(0, 0, 0, 110))
            d.text((x, y), w, font=f, fill=(hi if is_hi else base) + (255,), stroke_width=stroke, stroke_fill=stroke_fill + (255,))
            x += f.getlength(w + " ")
        y += size * lh
    return y


def brush_mask(w, h, seed, rough=14):
    """A brush-stroke shape: ragged left/right ends, slightly wobbly top and bottom, dry-brush streaks."""
    rnd = random.Random(seed)
    pad = rough * 3
    m = Image.new("L", (w + pad * 2, h + pad * 2), 0)
    d = ImageDraw.Draw(m)
    pts = []
    steps = 26
    for i in range(steps + 1):  # top edge
        x = pad + w * i / steps
        pts.append((x, pad + rnd.uniform(-rough * 0.35, rough * 0.35)))
    for i in range(1, 9):  # ragged right end
        y = pad + h * i / 9
        pts.append((pad + w + rnd.uniform(-rough * 2.2, rough * 0.8), y))
    for i in range(steps, -1, -1):  # bottom edge
        x = pad + w * i / steps
        pts.append((x, pad + h + rnd.uniform(-rough * 0.35, rough * 0.35)))
    for i in range(8, 0, -1):  # ragged left end
        y = pad + h * i / 9
        pts.append((pad + rnd.uniform(-rough * 0.8, rough * 2.2), y))
    d.polygon(pts, fill=255)
    for _ in range(9):  # dry-brush streaks off each end
        y = pad + rnd.uniform(0.1, 0.9) * h
        ln = rnd.uniform(0.04, 0.12) * w
        th = rnd.randint(2, 6)
        if rnd.random() < 0.5:
            d.line([(pad + w - rough, y), (pad + w - rough + ln, y + rnd.uniform(-4, 4))], fill=255, width=th)
        else:
            d.line([(pad + rough, y), (pad + rough - ln, y + rnd.uniform(-4, 4))], fill=255, width=th)
    for _ in range(5):  # a few gaps inside, like a real brush
        y = pad + rnd.uniform(0.15, 0.85) * h
        x = pad + rnd.uniform(0.7, 0.95) * w
        d.line([(x, y), (x + rnd.uniform(20, 70), y)], fill=0, width=rnd.randint(1, 3))
    return m.filter(ImageFilter.GaussianBlur(0.8)), pad


def banner(im, text, cx, cy, maxw, colour=GREEN, ink=WHITE, hi=YELLOW, size=96, max_lines=2, seed="b", t=1.0, rot=-2.0, upper=True):
    """A brush-stroke banner with text, popping in as t goes 0 -> 1. Returns its box (x0, y0, x1, y1)."""
    if t <= 0:
        return None
    # inside the platforms' safe zone (20 Dec 2026): 288-1248 px down, 120-888 px across (120-780 below 840 px)
    import agent_cine as _C
    def _measure(mw):
        f_, l_, z_ = fit(text, mw, size, 40, max_lines, upper=upper)
        return f_, l_, z_, max(f_.getlength(" ".join(w for w, _ in ln)) for ln in l_), z_ * 1.02 * len(l_)
    if im.height < 1900:  # a 4:5 carousel slide has its own layout
        f, lines, sz, tw, th = _measure(maxw)
    else:
        f, lines, sz, tw, th = _measure(min(maxw, _C.SAFE_X1 - _C.SAFE_X0 - 110))
        cy = min(max(cy, _C.SAFE_Y0 + (th + 70) / 2 + 10), _C.SAFE_Y1 - (th + 70) / 2 - 10)
        if cy + (th + 70) / 2 > _C.SAFE_NARROW_Y:  # reaches the narrow part: narrower, and kept left of the button rail
            f, lines, sz, tw, th = _measure(min(maxw, _C.SAFE_X1_LOW - _C.SAFE_X0 - 110))
            cy = min(max(cy, _C.SAFE_Y0 + (th + 70) / 2 + 10), _C.SAFE_Y1 - (th + 70) / 2 - 10)
        right = _C.SAFE_X1 if cy + (th + 70) / 2 <= _C.SAFE_NARROW_Y else _C.SAFE_X1_LOW
        cx = min(max(cx, _C.SAFE_X0 + (tw + 110) / 2), right - (tw + 110) / 2)
    bw, bh = int(tw + 110), int(th + 70)
    mask, pad = brush_mask(bw, bh, seed + text)
    layer = Image.new("RGBA", mask.size, colour + (0,))
    layer.putalpha(mask)
    d = ImageDraw.Draw(layer)
    draw_words(d, lines, f, sz, layer.width / 2, pad + 38, base=ink, hi=hi, lh=1.02)
    s = 0.86 + 0.14 * pop(t)
    layer = layer.rotate(rot, expand=True, resample=Image.BICUBIC)
    if abs(s - 1) > 0.002:
        layer = layer.resize((max(1, int(layer.width * s)), max(1, int(layer.height * s))), Image.BICUBIC)
    a = min(1.0, t * 3)
    if a < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
    x, y = int(cx - layer.width / 2), int(cy - layer.height / 2)
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sh.putalpha(layer.getchannel("A").point(lambda v: int(v * 0.35)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), (x + 6, y + 12))
    im.alpha_composite(layer, (x, y))
    return (x, y, x + layer.width, y + layer.height)


def bursts(im, x, y, t, scale=1.0, flip=False, colour=YELLOW):
    """Three comic emphasis strokes radiating from a corner."""
    if t <= 0:
        return
    d = ImageDraw.Draw(im)
    k = ease(t)
    for i, ang in enumerate((-160, -125, -90) if not flip else (-20, -55, -90)):
        a = math.radians(ang)
        r0, r1 = 20 * scale, (20 + 95 * k) * scale
        x0, y0 = x + math.cos(a) * r0, y + math.sin(a) * r0
        x1, y1 = x + math.cos(a) * r1, y + math.sin(a) * r1
        w = int(22 * scale)
        d.line([(x0, y0), (x1, y1)], fill=INKD + (255,), width=w + 10)
        d.line([(x0, y0), (x1, y1)], fill=colour + (255,), width=w)
        for px, py in ((x0, y0), (x1, y1)):
            d.ellipse([px - w / 2, py - w / 2, px + w / 2, py + w / 2], fill=colour + (255,))


def arrow(im, p0, p1, t, bend=0.35, colour=WHITE, width=11):
    """A hand-drawn curved arrow from p0 to p1, drawn on as t goes 0 -> 1."""
    if t <= 0:
        return
    k = ease(t)
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    nx, ny = -(y1 - y0), (x1 - x0)
    cx, cy = mx + nx * bend, my + ny * bend
    pts = []
    n = 40
    for i in range(int(n * k) + 1):
        u = i / n
        pts.append(((1 - u) ** 2 * x0 + 2 * (1 - u) * u * cx + u * u * x1, (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy + u * u * y1))
    d = ImageDraw.Draw(im)
    if len(pts) > 1:
        d.line(pts, fill=(0, 0, 0, 120), width=width + 8, joint="curve")
        d.line(pts, fill=colour + (255,), width=width, joint="curve")
    if k > 0.92 and len(pts) > 2:
        (ax, ay), (bx, by) = pts[-3], pts[-1]
        ang = math.atan2(by - ay, bx - ax)
        for s in (2.5, -2.5):
            hx, hy = bx - math.cos(ang + s * 0.25) * 48, by - math.sin(ang + s * 0.25) * 48
            d.line([(bx, by), (hx, hy)], fill=(0, 0, 0, 120), width=width + 8)
            d.line([(bx, by), (hx, hy)], fill=colour + (255,), width=width)


def underline(im, cx, y, w, t, colour=YELLOW, seed="u"):
    if t <= 0:
        return
    m, pad = brush_mask(int(w * ease(t)) + 2, 26, seed, rough=6)
    layer = Image.new("RGBA", m.size, colour + (0,))
    layer.putalpha(m)
    layer = layer.rotate(-1.5, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(layer, (int(cx - w / 2 - pad), int(y - pad)))


def scrim(im, top=0.0, bottom=0.0):
    """Darken the top and bottom of the photo a little so text stays readable on any photo."""
    g = Image.new("L", (1, 256))
    for i in range(256):
        u = i / 255
        v = top * max(0, 1 - u / 0.32) + bottom * max(0, (u - 0.62) / 0.38)
        g.putpixel((0, i), int(255 * min(1, v)))
    m = g.resize(im.size, Image.BILINEAR)
    im.alpha_composite(Image.merge("RGBA", (*[Image.new("L", im.size, 0)] * 3, m)))


def closing(im, t, line="Full Swing. Not full price.", url="golfpriceai.com"):
    """The quiet brand frame: the photo dims, the line and the address fade up."""
    if t <= 0:
        return
    k = ease(t)
    ov = Image.new("RGBA", (W, H), GREEN2 + (int(200 * k),))
    im.alpha_composite(ov)
    d = ImageDraw.Draw(im)
    f, lines, sz = fit(line, 680, 92, 56, 2)
    draw_words(d, lines, f, sz, W / 2, 700, base=WHITE, hi=YELLOW, shadow=False)
    fa = font(46, "body")
    txt = url
    d.text(((W - fa.getlength(txt)) / 2, 700 + sz * 1.02 * len(lines) + 40), txt, font=fa, fill=YELLOW + (int(255 * k),))


def _photo_frame(s, t, dur):
    # a second "reaction" photo (bg2) cuts in hard on the punchline beat
    key = "bg2" if (s.get("bg2") and t >= s.get("cut", 3.0)) else "bg"
    img = load_photo(s.get(key))
    z = 1.0 + 0.08 * (t / dur)  # a slow push-in, the "subtle zoom" from the brief
    fx, fy = s.get("focus2" if key == "bg2" else "focus") or (0.5, 0.42)
    return cover(img, W, H, zoom=z, focus=(fx, fy)).convert("RGBA")


# ---------------- Style A: golf humour ----------------

def style_humour(t, s, pal, img, photo, dur=8.4):
    im = _photo_frame(s, t, dur)
    scrim(im, top=0.45, bottom=0.55)
    # set-up: on screen from the first frame (the first frame must grab attention)
    ty_ = s.get("top_y")  # set in the bank to override; otherwise placed clear of the faces (their `focus`)
    if not ty_:
        import agent_cards as AC
        bands = []
        for k_, f_, fc_ in (("bg", "faces", "focus"), ("bg2", "faces2", "focus2")):
            if s.get(k_) and s.get(f_) and load_photo(s[k_]):
                bands += AC.face_bands(load_photo(s[k_]).size, (W, H), s.get(fc_) or (0.5, 0.42), s[f_], zoom=1.04)
        ty_ = AC.meme_top_y(bands, s.get("top") or s.get("hook", ""))
    banner(im, s.get("top") or s.get("hook", ""), W / 2, ty_, W - 170, colour=GREEN, seed="a-top", t=min(1, 0.55 + t / 0.35), size=104)
    bursts(im, 120, ty_ - 30, min(1, 0.4 + t / 0.4), 0.9)
    bursts(im, W - 120, ty_ - 30, min(1, 0.4 + t / 0.4), 0.9, flip=True)
    # punchline lands on the beat at 3.0s, with the arrow pointing at the joke
    tp = (t - 3.0) / 0.35
    if tp > 0:
        side = s.get("arrow", "left")
        box = banner(im, s.get("punch", ""), W * (0.6 if side == "left" else 0.4), 1460, W - 330, colour=YELLOW, ink=INKD, hi=GREEN,
                     seed="a-punch", t=min(1, tp), size=96, rot=-3)
        if box and s.get("arrow", "left") != "none":
            tx, ty = s.get("target", (0.24, 0.6) if side == "left" else (0.76, 0.6))
            start = (box[0] - 6, (box[1] + box[3]) / 2) if side == "left" else (box[2] + 6, (box[1] + box[3]) / 2)
            if math.hypot(W * tx - start[0], H * ty - start[1]) < 240:  # always a proper, readable arrow
                ty = max(0.3, (start[1] - 300) / H)
            arrow(im, start, (W * tx, H * ty), (t - 3.25) / 0.45, bend=-0.35 if side == "left" else 0.35)
    closing(im, (t - (dur - 1.8)) / 0.5, s.get("end") or "Full Swing. Not full price.")
    return im, 0


# ---------------- Sequence: a quick-cut mini sketch ----------------
# A character's shots cut on every beat while a shot counter ticks up, then the
# punchline lines, each on its own photo (the character, his mate's reaction,
# the prop). Missing photos render as labelled storyboard panels, so the timing
# can be checked before the photos exist (the quality gate holds those posts).

BEAT = 0.6  # 100 bpm: every cut lands on a beat


def _seq_plan(s):
    plan, t = [], 0.0
    for i, sh in enumerate(s.get("shots", [])):
        b = sh.get("beats", 1)
        plan.append(("shot", i, t, t + b * BEAT, sh))
        t += b * BEAT
    for j, ln in enumerate(s.get("lines", [])):
        b = ln.get("beats", 2)
        plan.append(("line", j, t, t + b * BEAT, ln))
        t += b * BEAT
    return plan, t


OUTRO = 2.4  # four beats: the tool hand-over at the end of an episode


def seq_duration(s):
    return round(_seq_plan(s)[1] + (OUTRO if s.get("outro") else 1.8), 2)


OUTRO_TOOLS = {  # what each episode hands over to: (screenshot, line, tag, address)
    "fourball": ("assets/social/outro/fourball-screen.jpg", "Got a *{lead}* in your four-ball?", "FOURBALL ALERTS \u00b7 FREE", "golfpriceai.com/fourball"),
    "scorecard": ("assets/social/outro/scorecard-screen.jpg", "Keep *{lead}* honest.", "FREE LIVE SCORECARD", "golfpriceai.com/play/scorecard"),
}
# _phone is defined below; _screen_frame only runs at render time, so the order is fine


def _phone(shot, w):
    """A simple phone: dark rounded body, the site screenshot inside."""
    h = int(w * 1750 / 975)
    bez = 22
    body = Image.new("RGBA", (w + bez * 2, h + bez * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(body)
    d.rounded_rectangle([0, 0, body.width - 1, body.height - 1], 70, fill=(12, 16, 14, 255))
    scr = shot.resize((w, h), Image.LANCZOS).convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 52, fill=255)
    body.paste(scr, (bez, bez), m)
    return body


def _next_episode_written(ep):
    """True when the bank holds a later Fourball episode, so "returns next Wednesday" is a promise we can keep."""
    if not ep:
        return False
    try:
        import json
        seqs = json.loads((ROOT / "data" / "social-bank.json").read_text(encoding="utf-8")).get("sequences", [])
        return any(((q.get("cover") or {}).get("ep") or 0) > ep for q in seqs)
    except (OSError, ValueError):
        return False


# The closing scene keeps the episode's lead in it, on a bright course, instead of a dark card with an empty lower
# half (the Editor, EP6, 30 Dec 2026). Cut from our own character photos.
OUTRO_CAST = {"Gaz": "gaz", "Kev": "kev", "Phil": "phil", "Big Dave": "dave", "Dave": "dave", "Steve": "steve", "Steady Steve": "steve"}
OUTRO_COURSE = "assets/social/library/bg-fairway-green.jpg"


def _outro_scene(im, u, lead):
    """The course, softly out of focus. Returns the lead's cut-out and where he stands, popping up from the bottom
    (drawn after the phone, which rises behind him), or None when we have no cut-out."""
    f = ROOT / "assets" / "social" / "cutouts" / f"{OUTRO_CAST.get(lead, '-')}.webp"
    course = load_photo(OUTRO_COURSE)
    if not f.exists() or course is None:
        return None
    tt = u * OUTRO
    bg = cover(course, W, H, zoom=1.12 + 0.05 * u, focus=(0.5, 0.45)).convert("RGBA").filter(ImageFilter.GaussianBlur(9))
    bg.alpha_composite(Image.new("RGBA", (W, H), GREEN2 + (70,)))
    k = min(1, tt / 0.2)
    im.paste(Image.blend(im.convert("RGBA"), bg, k))
    who = Image.open(f).convert("RGBA")
    who = who.resize((W, int(who.height * W / who.width)), Image.LANCZOS)
    e = pop(min(1, max(0.0, tt - 0.1) / 0.4))
    top = int(H - (H - 1262) * e + 7 * math.sin(tt * 2 * math.pi / (2 * BEAT)))  # under the address, with a small bob on the beat
    return who.crop((0, 0, who.width, max(1, min(who.height, H - top)))), (int((W - who.width) / 2), top)


def outro(im, u, s):
    """The episode's hand-over: after the punchline, the brand frame becomes a pointer to our tool.
    u runs 0..1 over OUTRO seconds; each element lands on a beat."""
    o = s.get("outro") or {}
    tool = o.get("tool", "fourball")
    if tool in OUTRO_TOOLS:
        shot_p, line, tag, url = OUTRO_TOOLS[tool]
    else:  # any other feature: its screen, line, tag and address come with the episode (from data/fourball.json "features")
        shot_p = o.get("screen") or OUTRO_TOOLS["fourball"][0]
        line, tag, url = "Got a *{lead}* in your four-ball?", (o.get("tag") or "GOLFPRICE AI").upper(), o.get("url") or "golfpriceai.com"
    line = o.get("line") or line
    scene = _outro_scene(im, u, o.get("lead", "Big Dave"))
    if not scene:
        k = min(1, u * OUTRO / 0.3)
        bg = im.filter(ImageFilter.GaussianBlur(18))
        bg.alpha_composite(Image.new("RGBA", (W, H), GREEN2 + (int(225 * k),)))
        im.paste(Image.blend(im.convert("RGBA"), bg, k))
    tt = u * OUTRO
    banner(im, line.format(lead=o.get("lead", "Big Dave")), W / 2, 300, W - 160, colour=YELLOW, ink=INKD, hi=GREEN,
           seed="outro-line", t=min(1, tt / 0.3), size=96, max_lines=2, rot=-2)
    shot = load_photo(shot_p)
    if shot is not None and tt > BEAT:  # the phone rises on the second beat
        ph = _phone(shot, 260)  # 304 x 511: inside the safe zone, under the line
        e = ease(min(1, (tt - BEAT) / 0.45))
        y = int(H - (H - 520) * e)
        im.alpha_composite(ph, (int(W / 2 - ph.width / 2), y))
    if scene and scene[1][1] < H:
        im.alpha_composite(*scene)
    if tt > 2 * BEAT:  # the name and the address on the third
        e = pop(min(1, (tt - 2 * BEAT) / 0.25))
        # the words always fit inside the pill (John, 23 Dec 2026: "FOURBALL ALERTS · FREE" ran past both ends):
        # the font shrinks to fit a 600px pill, and the words sit dead centre, measured from the drawn letters
        size = int(46 * (0.85 + 0.15 * e))
        f = font(size, "head")
        while f.getlength(tag) + 72 > 600 and size > 26:
            size -= 2
            f = font(size, "head")
        w = int(f.getlength(tag) + 72)
        box = Image.new("RGBA", (int(w), 84), (0, 0, 0, 0))
        bd = ImageDraw.Draw(box)
        bd.rounded_rectangle([0, 0, w - 1, 83], 42, fill=YELLOW + (255,))
        bd.rounded_rectangle([6, 6, w - 7, 77], 36, fill=GREEN + (255,))
        l_, t_, r_, b_ = bd.textbbox((0, 0), tag, font=f)
        bd.text(((w - (r_ - l_)) / 2 - l_, (84 - (b_ - t_)) / 2 - t_), tag, font=f, fill=YELLOW)
        im.alpha_composite(box, (int(W / 2 - w / 2), 1040))
        fa = font(40, "body")
        d = ImageDraw.Draw(im)
        if scene:  # a dark strip, so the address reads on the bright course
            wide = max(fa.getlength(url), font(30, "head").getlength("THE FOURBALL RETURNS NEXT WEDNESDAY")) + 60
            strip = Image.new("RGBA", (int(wide), 124), (0, 0, 0, 0))
            ImageDraw.Draw(strip).rounded_rectangle([0, 0, wide - 1, 123], 26, fill=GREEN2 + (225,))
            im.alpha_composite(strip, (int((W - wide) / 2), 1124))
            d = ImageDraw.Draw(im)
        d.text(((W - fa.getlength(url)) / 2, 1135), url, font=fa, fill=WHITE + (255,))
    if _next_episode_written((s.get("cover") or {}).get("ep")) and tt > 2 * BEAT + 0.2:
        # with the address: an honest "next week" (John, 11 Dec 2026), only when the next episode is written
        e = min(1, (tt - 2 * BEAT - 0.2) / 0.25)
        fn = font(30, "head")
        msg = "THE FOURBALL RETURNS NEXT WEDNESDAY"
        d = ImageDraw.Draw(im)
        d.text(((W - fn.getlength(msg)) / 2, 1196), msg, font=fn, fill=YELLOW + (int(255 * e),))


def _placeholder(label, scene, k):
    im = Image.new("RGBA", (W, H), GREEN2 + (255,))
    d = ImageDraw.Draw(im)
    for y in range(0, H, 6):  # soft vertical gradient
        d.line([(0, y), (W, y)], fill=(GREEN[0] + int(10 * y / H), GREEN[1] + int(18 * y / H), GREEN[2] + int(10 * y / H), 255))
    m = 70
    for x in range(m, W - m, 44):
        d.line([(x, m), (x + 22, m)], fill=(255, 255, 255, 90), width=4)
        d.line([(x, H - m), (x + 22, H - m)], fill=(255, 255, 255, 90), width=4)
    for y in range(m, H - m, 44):
        d.line([(m, y), (m, y + 22)], fill=(255, 255, 255, 90), width=4)
        d.line([(W - m, y), (W - m, y + 22)], fill=(255, 255, 255, 90), width=4)
    f, lines, sz = fit(label, W - 260, 150, 80, 2)
    draw_words(d, lines, f, sz, W / 2, 760, base=WHITE, hi=YELLOW)
    fb = font(40, "body")
    words, row, rows = scene.split(), "", []
    for w_ in words:
        if fb.getlength(row + " " + w_) > W - 300:
            rows.append(row.strip()); row = ""
        row += " " + w_
    rows.append(row.strip())
    y = 760 + sz * 1.05 * len(lines) + 40
    for r in rows[:5]:
        d.text(((W - fb.getlength(r)) / 2, y), r, font=fb, fill=(255, 255, 255, 170)); y += 56
    tag = f"PHOTO {k}  ·  storyboard"
    d.text(((W - fb.getlength(tag)) / 2, H - 190), tag, font=fb, fill=YELLOW + (200,))
    return im


def _screen_frame(item, u):
    """A real screen from our site on a phone, over the scene blurred behind it (e.g. Phil's live scorecard)."""
    back = load_photo(item.get("bg")) if item.get("bg") else None
    im = cover(back, W, H, zoom=1.08).convert("RGBA").filter(ImageFilter.GaussianBlur(22)) if back else Image.new("RGBA", (W, H), GREEN2 + (255,))
    im.alpha_composite(Image.new("RGBA", (W, H), GREEN2 + (150,)))
    shot = load_photo(item["screen"])
    if shot is not None:
        w = int(600 + 40 * ease(min(1, u * 1.5)))  # a gentle push towards the screen
        ph = _phone(shot, w)
        y = int(H / 2 - ph.height / 2 - 60 + 120 * (1 - ease(min(1, u * 2.2))))
        im.alpha_composite(ph, (int(W / 2 - ph.width / 2), y))
    return im


def _seq_frame(item, t0, t1, t, k):
    if item.get("screen"):
        return _screen_frame(item, (t - t0) / max(0.01, t1 - t0))
    bg = item.get("bg")
    img = load_photo(bg) if bg else None
    u = (t - t0) / max(0.01, t1 - t0)
    if img is None:
        return _placeholder(item.get("label", ""), item.get("scene", ""), k)
    z = (1.07 - 0.05 * ease(min(1, u * 1.6))) * float(item.get("zoom", 1))  # each cut punches in, then settles; "zoom" crops in on a detail of a photo
    fx, fy = item.get("focus", (0.5, 0.42))
    return cover(img, W, H, zoom=z, focus=(fx, fy)).convert("RGBA")


def _counter(im, n, t_since):
    """The shot tally, scorecard-style, top right; pops each time it ticks."""
    k = pop(min(1, t_since / 0.22))
    f = font(int(64 * (0.85 + 0.15 * k)), "head")
    txt = f"SHOTS: {n}"
    w = f.getlength(txt) + 70
    box = Image.new("RGBA", (int(w), 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    d.rounded_rectangle([0, 0, w - 1, 119], 26, fill=YELLOW + (255,))
    d.text((35, 22), txt, font=f, fill=INKD)
    im.alpha_composite(box.rotate(3, expand=True, resample=Image.BICUBIC), (int(888 - w - 10), 300))  # inside the safe zone


def style_sequence(t, s, pal, img, photo, dur=None):
    plan, end = _seq_plan(s)
    dur = dur or end + 1.8
    cur = plan[-1]
    for p in plan:
        if p[2] <= t < p[3]:
            cur = p
            break
    kind, i, t0, t1, item = cur
    k = plan.index(cur) + 1
    im = _seq_frame(item, t0, t1, t, k)
    scrim(im, top=0.35, bottom=0.45)
    counting = s.get("counter", True)
    real = [sh for sh in s.get("shots", []) if not sh.get("cutaway")]
    nshots = len(real)
    if kind == "shot":
        n_now = sum(1 for sh in s.get("shots", [])[:i + 1] if not sh.get("cutaway"))  # cutaways (Kev's reactions) don't count
        if s.get("top") and not item.get("hide_top") and not item.get("cutaway"):  # the set-up sits low, so faces near the top of the photos stay clear
            banner(im, s["top"], W / 2, s.get("top_y", 1560), W - 220, colour=GREEN, seed="q-top", t=min(1, 0.55 + t / 0.35), size=92)
        if counting and n_now:
            _counter(im, n_now, (t - t0) if not item.get("cutaway") else 9)
    else:
        if counting and s.get("keep_count", True) and t < end:
            _counter(im, nshots, 9)
        who = item.get("who", "him")
        y = item.get("y") or {"top": 420, "bottom": 1500, "low": 1720}.get(item.get("pos"), 1440 if who != "him" else 420)  # "y": an exact height when faces and action fill top and bottom
        col, ink, hi = (YELLOW, INKD, GREEN) if who != "him" else (GREEN, WHITE, YELLOW)
        if item.get("text"):
            banner(im, item["text"], W / 2, y, W - 200, colour=col, ink=ink, hi=hi, seed=f"q-l{i}",
                   t=min(1, (t - t0) / 0.3), size=98, rot=-2 if i % 2 else 2)
    if s.get("outro"):
        if t >= dur - OUTRO:
            outro(im, (t - (dur - OUTRO)) / OUTRO, s)
    else:
        closing(im, (t - (dur - 1.8)) / 0.5, s.get("end") or "Full Swing. Not full price.", s.get("end_url") or "golfpriceai.com")
    return im, 0


# ---------------- Style B: big headline ----------------

def style_headline(t, s, pal, img, photo, dur=7.8):
    im = _photo_frame(s, t, dur)
    scrim(im, top=0.35, bottom=0.6)
    # a soft vignette behind the middle so a huge headline reads on any photo
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse([-260, 560, W + 260, 1300], fill=120)
    im.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (W, H), 0)] * 3, v.filter(ImageFilter.GaussianBlur(140)))))
    d = ImageDraw.Draw(im)
    f, lines, sz = fit(s.get("big") or s.get("hook", ""), 680, 200, 96, 3)
    k = pop(min(1, 0.6 + t / 0.3))
    total = sz * 0.98 * len(lines)
    top = min(max(700 - total / 2, 500), 1020 - total)  # inside the safe zone, under the price tag and above the sub line
    if k < 0.999:
        layer = Image.new("RGBA", (W, int(total + 80)), (0, 0, 0, 0))
        draw_words(ImageDraw.Draw(layer), lines, f, sz, W / 2, 20, stroke=max(6, sz // 18), lh=0.98, shadow=True)
        sc = 0.9 + 0.1 * k
        layer = layer.resize((int(layer.width * sc), int(layer.height * sc)), Image.BICUBIC)
        im.alpha_composite(layer, (int((W - layer.width) / 2), int(top - 20 + (1 - sc) * total / 2)))
    else:
        draw_words(d, lines, f, sz, W / 2, top, stroke=max(6, sz // 18), lh=0.98, shadow=True)
    lw = max(f.getlength(" ".join(w for w, _ in ln)) for ln in lines)
    underline(im, W / 2, top + total + 10, min(W - 160, lw * 0.8), (t - 0.6) / 0.4, seed="b-u")
    if s.get("sub"):
        banner(im, s["sub"], W / 2, 1120, W - 200, colour=GREEN, seed="b-sub", t=(t - 1.8) / 0.35, size=70, max_lines=2)
    if s.get("price"):
        tp = (t - 3.0) / 0.3
        if tp > 0:
            fp = font(110)
            txt = s["price"] if isinstance(s["price"], str) else (f"£{s['price']:,.2f}" if float(s["price"]) % 1 else f"£{float(s['price']):,.0f}")
            bw = int(fp.getlength(txt)) + 90
            pill = Image.new("RGBA", (bw, 170), (0, 0, 0, 0))
            pd = ImageDraw.Draw(pill)
            pd.rounded_rectangle([0, 0, bw - 1, 169], 40, fill=YELLOW + (255,))
            pd.text((45, 22), txt, font=fp, fill=INKD + (255,))
            sc = 0.8 + 0.2 * pop(min(1, tp))
            pill = pill.rotate(4, expand=True, resample=Image.BICUBIC)
            pill = pill.resize((int(pill.width * sc), int(pill.height * sc)), Image.BICUBIC)
            im.alpha_composite(pill, (888 - pill.width - 10, 300))  # top right of the safe zone
    closing(im, (t - (dur - 1.8)) / 0.5, s.get("end") or "Full Swing. Not full price.")
    return im, 0


def payoff_time(style, s, dur):
    """When the feed-card still is taken: just before the brand closing fades in, so the
    strapline never lands on top of the headline (Editor hold, 27 Nov 2026)."""
    if style == "sequence" and s.get("outro"):
        return max(0.0, dur - OUTRO - 0.3)
    return max(0.0, dur - 2.0)  # closing starts at dur - 1.8


BRUSH_STYLES = {"humour": (style_humour, 8.4), "headline": (style_headline, 7.8), "sequence": (style_sequence, 9.6)}


# ---------------- the cast cover (sketch thumbnails) ----------------
SERIES = "THE FOURBALL"  # the recurring cast's series name on every sketch cover
PUNCH_RED = (196, 18, 32)  # covers only: the punch word, for maximum pop on yellow


def _cover_hook(im, lead, punch, cy):
    """Two-tier hook: a short lead line, then the punch word huge in red with a swash underline."""
    f1 = font(118, "head")
    l1 = lead.upper()
    w1 = f1.getlength(l1)
    size = 250
    while size > 120:
        f2 = font(size, "head")
        if f2.getlength(punch.upper()) <= W - 260:
            break
        size -= 10
    l2 = punch.upper()
    w2 = f2.getlength(l2)
    tw = max(w1, w2)
    bw, bh = int(tw + 150), int(118 * 1.05 + size * 1.0 + 120)
    mask, pad = brush_mask(bw, bh, "cover-hook" + lead + punch, rough=18)
    layer = Image.new("RGBA", mask.size, YELLOW + (0,))
    layer.putalpha(mask)
    d = ImageDraw.Draw(layer)
    cx = layer.width / 2
    y1 = pad + 34
    d.text((cx - w1 / 2, y1), l1, font=f1, fill=INKD)
    y2 = y1 + 118 * 1.02
    d.text((cx - w2 / 2 + 4, y2 + 5), l2, font=f2, fill=(90, 0, 10))  # a little depth
    d.text((cx - w2 / 2, y2), l2, font=f2, fill=PUNCH_RED)
    sw, swp = brush_mask(int(w2 * 0.8), 18, "swash" + punch, rough=5)
    sl = Image.new("RGBA", sw.size, PUNCH_RED + (0,))
    sl.putalpha(sw)
    layer.alpha_composite(sl.rotate(-2, expand=True, resample=Image.BICUBIC), (int(cx - w2 * 0.4 - swp), int(y2 + size * 0.98)))
    layer = layer.rotate(-3, expand=True, resample=Image.BICUBIC)
    x, y = int(W / 2 - layer.width / 2), int(cy - layer.height / 2)
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sh.putalpha(layer.getchannel("A").point(lambda v: int(v * 0.4)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)), (x + 8, y + 14))
    im.alpha_composite(layer, (x, y))
    bursts(im, x + 40, y + layer.height * 0.55, 1.0, 1.0)
    bursts(im, x + layer.width - 40, y + layer.height * 0.55, 1.0, 1.0, flip=True)


def _name_pill(im, text, cx, cy, colour=WHITE, ink=INKD):
    f = font(58, "head")
    w = f.getlength(text) + 70
    box = Image.new("RGBA", (int(w), 104), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    d.rounded_rectangle([0, 0, w - 1, 103], 52, fill=colour + (255,))
    d.text((35, 18), text, font=f, fill=ink)
    im.alpha_composite(box, (int(cx - w / 2), int(cy - 52)))


# One episode's cover, adjusted after the Editor's review: fewer words, and the thing the joke is about shown big.
# zoom: (photo, centre x, centre y, radius) in the photo's own pixels.
COVER_NOTES = {6: {"hook": "Wrong", "punch": "course?!", "zoom": ("assets/social/library/gaz-08-watch.jpg", 742, 636, 100)}}


def _cover_zoom(im, zoom, cx, cy, r):
    """A round close-up in a yellow ring."""
    ph = load_photo(zoom[0])
    if ph is None:
        return
    _, x, y, q = zoom
    c = ph.convert("RGBA").crop((x - q, y - q, x + q, y + q)).resize((2 * r, 2 * r), Image.LANCZOS)
    big = Image.new("L", (8 * r, 8 * r), 0)
    ImageDraw.Draw(big).ellipse([0, 0, 8 * r - 1, 8 * r - 1], fill=255)
    ring = Image.new("RGBA", (2 * r + 28, 2 * r + 28), YELLOW + (0,))
    ring.putalpha(big.resize(ring.size, Image.LANCZOS))
    sh = Image.new("RGBA", (W, im.height), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r - 14, cy - r, cx + r + 14, cy + r + 34], fill=(0, 0, 0, 130))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    im.alpha_composite(ring, (cx - r - 14, cy - r - 14))
    c.putalpha(big.resize((2 * r, 2 * r), Image.LANCZOS))
    im.alpha_composite(c, (cx - r, cy - r))


def cast_cover(s, h=None):
    """Split-face cover: the set-up character on the left, the reaction on the right, a yellow slash between,
    the hook big in the middle, name tags and the series badge. Everything important sits inside the
    middle 4:5 (and 3:4 profile-grid) crop.
    h=1350 draws the 4:5 feed card itself rather than cutting it from the cover: each photo is fitted to the card's
    height, so a crown or a cap at the top of the photo stays in (the Editor, EP5's card, 17 Dec 2026)."""
    hh = h or H
    off = 330 if hh < H else 0  # the card's text sits where the cover's middle 4:5 window put it
    cv = dict(s.get("cover") or {})
    cv.update(COVER_NOTES.get(cv.get("ep"), {}))
    lines = s.get("lines", [])
    shots = s.get("shots", [])
    left = cv.get("left") or next((l for l in lines if l.get("who") == "him"), None) or (shots[0] if shots else {})
    right = cv.get("right") or next((l for l in lines if l.get("who") not in (None, "him")), None) or (lines[-1] if lines else {})
    if isinstance(left, str):
        left = {"bg": left}
    if isinstance(right, str):
        right = {"bg": right}
    im = Image.new("RGBA", (W, hh), GREEN2 + (255,))
    lw = 620
    a = cover(load_photo(left.get("bg")), lw, hh, zoom=1.0, focus=tuple(cv.get("left_focus") or left.get("focus") or (0.4, 0.4))).convert("RGBA")
    b = cover(load_photo(right.get("bg")), lw, hh, zoom=1.0, focus=tuple(cv.get("right_focus") or right.get("focus") or (0.5, 0.4))).convert("RGBA")
    im.alpha_composite(a, (0, 0))
    m = Image.new("L", (W, hh), 0)
    ImageDraw.Draw(m).polygon([(600, 0), (W, 0), (W, hh), (480, hh)], fill=255)
    rb = Image.new("RGBA", (W, hh), (0, 0, 0, 0))
    rb.paste(b, (W - lw, 0))
    im.paste(rb, (0, 0), Image.composite(rb.getchannel("A"), Image.new("L", (W, hh), 0), m))
    d = ImageDraw.Draw(im)
    d.line([(600, -10), (480, hh + 10)], fill=YELLOW, width=18)
    scrim(im, top=0.25, bottom=0.75)
    # series badge, hook, names: all inside the safe middle
    ep = cv.get("ep") or s.get("ep")
    badge = SERIES + (f"  \u00b7  EP {ep}" if ep else "")
    fb = font(58, "head")
    bw = fb.getlength(badge) + 90
    bx = Image.new("RGBA", (int(bw), 110), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bx)
    bd.rounded_rectangle([0, 0, bw - 1, 109], 55, fill=YELLOW + (255,))
    bd.rounded_rectangle([6, 6, bw - 7, 103], 49, fill=GREEN + (255,))
    bd.text((45, 22), badge, font=fb, fill=YELLOW)
    up = int(cv.get("lift", 0)) + off  # raise the hook, names and series pill (a cover whose feed card starts higher, card_top)
    im.alpha_composite(bx, (int(W / 2 - bw / 2), 1560 - up))
    if cv.get("zoom"):
        _cover_zoom(im, cv["zoom"], 400, 745 if not off else 505, 190 if not off else 140)
    if cv.get("punch"):
        _cover_hook(im, cv.get("hook", ""), cv["punch"], 1150 - up)
    else:
        banner(im, cv.get("hook") or s.get("thumb") or s.get("hook", ""), W / 2, 1230 - up, W - 120, colour=YELLOW, ink=INKD, hi=GREEN,
               seed="cover", t=1.0, size=150, max_lines=2, rot=-3)
    names = cv.get("names") or []
    if len(names) >= 1:
        _name_pill(im, names[0].upper(), 250, 1440 - up)
    if len(names) >= 2:
        _name_pill(im, names[1].upper(), W - 250, 1440 - up)
    return im


def thumbnail(path, style, s):
    """The cover: the strongest frame of the video (both lines showing, no closing frame)."""
    fn, dur = BRUSH_STYLES[style]
    s2 = dict(s)
    s2["end"] = None
    if style == "sequence":  # the cast cover: set-up face v reaction face, hook in the middle
        im = cast_cover(s2)
    else:
        im, _ = fn(5.0 if style == "humour" else 4.6, s2, None, None, None, dur=99)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(path, "JPEG", quality=93, optimize=True, progressive=True)
    probs = []
    if style == "sequence":
        for n, it in enumerate(list(s.get("shots", [])) + list(s.get("lines", [])), 1):
            ph = load_photo(it.get("bg"))
            if ph is None:
                probs.append(f"sequence photo {n} is missing (storyboard panel shown)")
            elif min(ph.size) < 900:
                probs.append(f"sequence photo {n} is low resolution")
        return probs
    ph = load_photo(s.get("bg"))
    if ph is None:
        probs.append("thumbnail has no background photo")
    elif min(ph.size) < 900:
        probs.append("background photo is low resolution")
    return probs


# ---------------- carousels ----------------
CW, CH = 1080, 1350


COLD = ((12, 40, 72), (24, 82, 130))      # icy blue, top and bottom
WARM = ((150, 48, 20), (236, 132, 40))    # fireside orange
WARMTH = [COLD, ((44, 36, 96), (92, 66, 150)), ((118, 34, 70), (196, 84, 86)), WARM]  # ice, dusk, ember, fire


def _mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def _gradient(top, bottom):
    g = Image.new("RGB", (1, 2))
    g.putpixel((0, 0), top)
    g.putpixel((0, 1), bottom)
    return g.resize((CW, CH), Image.BILINEAR).convert("RGBA")


def _product_tile(im, img, name, price, cx, top, size):
    """A real product on the slide: white tile, its name and today's lowest price."""
    tile = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    pic = ImageOps.contain(img.convert("RGB"), (size - 50, size - 50), Image.LANCZOS)
    tile.paste(pic, ((size - pic.width) // 2, (size - pic.height) // 2))
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size - 1, size - 1], 36, fill=255)
    tile.putalpha(m)
    sh = Image.new("RGBA", (size + 80, size + 80), (0, 0, 0, 0))
    sh.paste((0, 0, 0, 110), (40, 56), m)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)), (int(cx - size / 2 - 40), int(top - 30)))
    im.alpha_composite(tile, (int(cx - size / 2), int(top)))
    d = ImageDraw.Draw(im)
    fn = font(38, "body")
    nm = name if fn.getlength(name) < CW - 200 else name[: max(10, int(len(name) * (CW - 260) / fn.getlength(name)))].rstrip() + "…"
    d.text((cx - fn.getlength(nm) / 2, top + size + 22), nm, font=fn, fill=WHITE + (235,))
    if price:
        txt = f"{price} today"
        fp = font(46)
        w = fp.getlength(txt) + 56
        y = top + size + 80
        d.rounded_rectangle([cx - w / 2, y, cx + w / 2, y + 70], 35, fill=YELLOW + (255,))
        d.text((cx - fp.getlength(txt) / 2, y + 8), txt, font=fp, fill=INKD + (255,))


def carousel(out_dir, pid, slides, bg=None, series=None, warmth=False):
    """slides: [{"title": "...", "body": "...", "kicker": "MYTH", "img": PIL image, "product": {"name", "price"}}...].
    The first is the cover, the last the save slide. warmth: the tip slides go from icy blue to fireside orange,
    with a thermometer across the top (John, 23 Nov 2026: winter carousels "getting warmer" as you swipe).
    Writes <out_dir>/<pid>-s1.jpg ... and returns (paths, problems)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths, probs = [], []
    # Slide 2 is the payoff (23 Dec 2026: TikTok's data shows most people stop after two photos). A slide marked
    # "best", or else the first tip with a real product and price, moves up to slide 2 when slide 2 has neither.
    slides = list(slides)
    if len(slides) >= 4:
        mid = slides[1:-1]
        best = next((k for k, x in enumerate(mid) if x.get("best")), None)
        if best is None and not (mid[0].get("product") or {}).get("price"):
            best = next((k for k, x in enumerate(mid) if (x.get("product") or {}).get("price") and x.get("img") is not None), None)
        if best:
            mid.insert(0, mid.pop(best))
            slides = [slides[0]] + mid + [slides[-1]]
    n = len(slides)
    if not 3 <= n <= 10:
        probs.append(f"carousel has {n} slides (Instagram takes 2 to 10; we aim for 5 to 7)")
    for i, sl in enumerate(slides):
        if i == 0:  # cover: Style B on a photo
            # Editor hold, 29 Nov 2026 (winter carousel): the headline sat across the golfers' faces with the
            # colon against the right edge. Now: photo's top half (faces) kept clear, headline in the lower
            # third on the dark fade, smaller type, a proper margin both sides, the sub banner underneath.
            ph = load_photo(bg)
            im = cover(ph, CW, CH, zoom=1.12, focus=(0.5, 0.08)).convert("RGBA")
            g = Image.new("L", (1, 256))
            for y in range(256):
                g.putpixel((0, y), int(255 * min(0.92, 0.1 + 0.85 * max(0, (y / 255 - 0.5) / 0.35))))
            im.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (CW, CH), 0)] * 3, g.resize((CW, CH)))))
            d = ImageDraw.Draw(im)
            mark(im, "bg")
            if series:
                banner(im, series, CW / 2, 120, CW - 300, colour=YELLOW, ink=INKD, hi=GREEN, size=52, seed="c-series", rot=-2)
                mark(im, "still")
            title = str(sl.get("title", "")).rstrip(":").replace(": ", " ")  # no colon hanging at the edge
            f, lines, sz = fit(title, CW - 2 * 110, 116, 76, 3)
            total = sz * 0.98 * len(lines)
            sub_y = 1150  # clear of the footer row (dots, address, Swipe; 1218 down), and low enough that a 3-line headline stays out of the photo's top half
            top = sub_y - 80 - total
            if top < CH * 0.55:  # a long 3-line headline: smaller type before it climbs into the photo's top half
                room = sub_y - 80 - CH * 0.55
                f, lines, sz = fit(title, CW - 2 * 110, max(76, int(room / (0.98 * max(len(lines), 1)))), 64, 3)
                total = sz * 0.98 * len(lines)
                top = sub_y - 80 - total
            if top < CH * 0.55:
                probs.append("cover: the headline climbs into the photo's top half (keep it to 2 or 3 short lines)")
            draw_words(d, lines, f, sz, CW / 2, top, stroke=max(4, sz // 20), lh=0.98, shadow=True)
            mark(im, "head")
            if sl.get("body"):
                banner(im, sl["body"], CW / 2, sub_y, CW - 260, colour=GREEN, size=52, seed="c-sub")
                mark(im, "price")
            fs = font(40, "body")
            sx = CW - 110 - fs.getlength("Swipe")
            d.text((sx, CH - 132), "Swipe", font=fs, fill=YELLOW + (255,))
            cnt = f"1/{n}"  # how many slides are coming (23 Dec 2026: TikTok photo-mode viewers stop early)
            d.text((sx - fs.getlength(cnt) - 26, CH - 132), cnt, font=fs, fill=(255, 255, 255, 220))
            ax = sx + fs.getlength("Swipe") + 14
            d.polygon([(ax, CH - 122), (ax + 22, CH - 110), (ax, CH - 98)], fill=YELLOW + (255,))
            mark(im, "next")
        elif i == n - 1:  # the closing slide: save it, in yellow
            im = Image.new("RGBA", (CW, CH), YELLOW + (255,))
            d = ImageDraw.Draw(im)
            bx, by = CW / 2, 360  # a bookmark (save) icon
            d.polygon([(bx - 70, by - 100), (bx + 70, by - 100), (bx + 70, by + 100), (bx, by + 50), (bx - 70, by + 100)], fill=GREEN + (255,))
            f, lines, sz = fit(sl.get("title", "Save this for later"), CW - 160, 130, 70, 3)
            y = draw_words(d, lines, f, sz, CW / 2, 560, base=GREEN, hi=WHITE, lh=1.0)
            if sl.get("body"):
                fb = font(48, "body")
                words, line, by2, rows = sl["body"].split(), "", y + 40, []
                for w in words:
                    if fb.getlength((line + " " + w).strip()) > CW - 200:
                        rows.append(line)
                        line = w
                    else:
                        line = (line + " " + w).strip()
                rows.append(line)
                for r in rows:
                    d.text(((CW - fb.getlength(r)) / 2, by2), r, font=fb, fill=GREEN + (255,))
                    by2 += 66
        else:
            if warmth:
                k = (i - 1) / max(1, n - 3)
                seg = min(len(WARMTH) - 2, int(k * (len(WARMTH) - 1)))
                kk = k * (len(WARMTH) - 1) - seg
                a, b2 = WARMTH[seg], WARMTH[seg + 1]
                im = _gradient(_mix(a[0], b2[0], kk), _mix(a[1], b2[1], kk))
                d = ImageDraw.Draw(im)
                tx0, tx1, ty = 260, CW - 260, 64  # the thermometer: fills up slide by slide
                d.rounded_rectangle([tx0, ty, tx1, ty + 22], 11, fill=(255, 255, 255, 70))
                fill_to = tx0 + (tx1 - tx0) * (0.18 + 0.82 * k)
                d.rounded_rectangle([tx0, ty, fill_to, ty + 22], 11, fill=_mix((120, 200, 255), (255, 170, 60), k) + (255,))
                d.ellipse([tx0 - 34, ty - 23, tx0 + 34, ty + 45], fill=_mix((120, 200, 255), (255, 170, 60), k) + (255,))
                fl = font(30, "body")
                d.text((tx0 - fl.getlength("COLD") - 46, ty - 6), "COLD", font=fl, fill=(255, 255, 255, 200))
                d.text((tx1 + 16, ty - 6), "TOASTY", font=fl, fill=(255, 255, 255, 200))
            else:
                im = Image.new("RGBA", (CW, CH), GREEN + (255,))
                d = ImageDraw.Draw(im)
            # measure first, so the block sits in the middle of the slide
            prod = sl.get("img") is not None
            f, lines, sz = fit(sl.get("title", ""), CW - 160, 100 if prod else 120, 60 if prod else 64, 3 if prod else 4)
            fb = font(44 if prod else 52, "body")
            rows, line = [], ""
            for w in (sl.get("body") or "").split():
                if fb.getlength((line + " " + w).strip()) > CW - 160:
                    rows.append(line)
                    line = w
                else:
                    line = (line + " " + w).strip()
            if line:
                rows.append(line)
            lh_b = 60 if prod else 72
            block = 190 + sz * 1.0 * len(lines) + 40 + lh_b * len(rows)
            top = max(120, (CH - 120 - block) / 2)
            if prod:  # text at the top, the product underneath
                top = 125 if warmth else 70
            if sl.get("kicker"):
                banner(im, sl["kicker"], 80 + 140, top + 70, 360, colour=YELLOW, ink=INKD, hi=GREEN, size=60, seed="c-k" + str(i), rot=-3)
            else:
                d.text((80, top - 10), str(i), font=font(170), fill=YELLOW + (255,), stroke_width=6, stroke_fill=GREEN2 + (255,))
            y = draw_words(d, lines, f, sz, CW / 2, top + (170 if prod else 190), align="left", x0=80, lh=1.0)
            by = y + (26 if prod else 40)
            for r in rows:
                d.text((80, by), r, font=fb, fill=WHITE + (240,))
                by += lh_b
            if prod:
                pr = sl.get("product") or {}
                size = int(min(480, CH - 150 - 160 - (by + 24)))
                if size >= 240:
                    _product_tile(im, sl["img"], pr.get("name", ""), pr.get("price"), CW / 2, by + 24, size)
                else:
                    probs.append(f"slide {i + 1}: no room for the product")
                by = by + 30 + size + 150
            if by > CH - 150:
                probs.append(f"slide {i + 1}: too much text for the slide")
        # progress dots and brand on every slide: 64px+ clear of the bottom edge (the Editor, 21 Dec 2026)
        d = ImageDraw.Draw(im)
        for k in range(n):
            x = CW / 2 - (n - 1) * 14 + k * 28
            r = 7 if k == i else 5
            d.ellipse([x - r, CH - 100 - r, x + r, CH - 100 + r], fill=(((GREEN if i == n - 1 else YELLOW) + (255,)) if k == i else (((GREEN + (90,)) if i == n - 1 else (255, 255, 255, 120)))))
        fs = font(30, "body")
        d.text((70, CH - 118), "golfpriceai.com", font=fs, fill=(GREEN + (200,)) if i == n - 1 else (255, 255, 255, 170))
        if i:  # "3/6" on the right of the footer row
            fc = font(34, "body")
            cnt = f"{i + 1}/{n}"
            d.text((CW - 70 - fc.getlength(cnt), CH - 121), cnt, font=fc, fill=(GREEN + (230,)) if i == n - 1 else (255, 255, 255, 235))
        if i == 0:
            mark(im, "still")
        p = out_dir / f"{pid}-s{i + 1}.jpg"
        im.convert("RGB").save(p, "JPEG", quality=92, optimize=True, progressive=True)
        paths.append(p)
    return paths, probs
