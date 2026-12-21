"""Social feed cards: the clean look John approved on Sat 28 Nov 2026 (built after the Cyber Monday push).

One system for every card: a dark green backdrop (ink #0c140e with a soft green glow), Anton for headlines
and prices, Inter SemiBold for small text, yellow for the number that matters, the "GolfPrice AI" wordmark
top-left, small print in the captions, only golfpriceai.com small at the bottom.

  price_card     price drop: the product cut out (rembg), on an adaptive studio spotlight, one huge price
  guess_card     Higher or lower: same stage with a yellow glow; never shows the answer
  question_card  community question: the photo full-bleed, text in the lower part, clear of faces
  data_carousel  the weekly 3-slide data post (a giant number, a bar chart, one product's price history),
                 every figure computed from data/models.json at render time
  meme_top_y     where a brush-style meme banner sits so it doesn't cover faces (memes keep the brush look)
"""
import math
import re
from collections import deque
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H = 1080, 1350
INK = (12, 20, 14)
GRN = (63, 174, 41)
YEL = (242, 194, 48)
WHT = (255, 255, 255)
SOFT = (168, 184, 170)
GRID = (40, 56, 44)
MARK = re.compile(r"\*([^*]+)\*")

_fonts = {}


def font(kind, size):
    key = (kind, int(size))
    if key not in _fonts:
        f = {"display": "Anton-Regular.ttf", "brand": "Poppins-Bold.ttf", "body": "Inter-SemiBold.otf"}[kind]
        _fonts[key] = ImageFont.truetype(str(FONTS / f), int(size))
    return _fonts[key]


def money(v):
    v = float(v)
    return f"£{v:,.2f}" if v % 1 else f"£{v:,.0f}"


# ---------------- building blocks ----------------

def backdrop(glow=GRN, strength=60, base=INK):
    im = Image.new("RGBA", (W, H), tuple(base) + (255,))
    g = Image.new("L", (W, H), 0)
    ImageDraw.Draw(g).ellipse([-200, 250, W + 200, 1150], fill=strength)
    col = Image.new("RGBA", (W, H), glow + (0,))
    col.putalpha(g.filter(ImageFilter.GaussianBlur(170)))
    im.alpha_composite(col)
    return im


def wordmark(im, x=64, y=96, size=34):
    f = font("brand", size)
    sh = Image.new("L", im.size, 0)  # a soft dark halo, so the green "Price" reads on photos too
    ImageDraw.Draw(sh).text((x, y), "GolfPrice AI", font=f, fill=200, anchor="ls")
    lay = Image.new("RGBA", im.size, INK + (0,))
    lay.putalpha(sh.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(9)))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    for t, c in (("Golf", WHT), ("Price", GRN), (" AI", WHT)):
        d.text((x, y), t, font=f, fill=c, anchor="ls")
        x += d.textlength(t, font=f)


def pill(im, text, cx=None, cy=84, fill=GRN, ink=WHT, size=30, right=None):
    """A rounded label. Give `right` to right-align it (top-right pills sit 64px from the edge)."""
    d = ImageDraw.Draw(im)
    f = font("body", size)
    w, h = d.textlength(text, font=f) + 56, size * 1.9
    if right is not None:
        cx = right - w / 2
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=h / 2, fill=fill)
    d.text((cx, cy), text, font=f, fill=ink, anchor="mm")
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def fit(d, text, kind, size, maxw, smallest=30):
    while size > smallest and d.textlength(text, font=font(kind, size)) > maxw:
        size -= 4
    return font(kind, size)


def wrap(d, text, kind, maxw, size, smallest, max_lines=2):
    """The biggest size (down to `smallest`) at which `text` fits in max_lines lines of maxw."""
    words = text.split()
    for sz in range(int(size), int(smallest) - 1, -4):
        f = font(kind, sz)
        lines, cur = [], ""
        for w_ in words:
            t = (cur + " " + w_).strip()
            if d.textlength(t, font=f) <= maxw or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w_
        lines.append(cur)
        if len(lines) <= max_lines and all(d.textlength(ln, font=f) <= maxw for ln in lines):
            return f, lines, sz
    f = font(kind, smallest)
    return f, [text], smallest


def centre(d, text, y, f, fill):
    d.text((W / 2, y), text, font=f, fill=fill, anchor="mm")


def footer(d, text="golfpriceai.com"):
    centre(d, text, 1262, font("body", 34), SOFT)


# ---------------- products: cut out and lit ----------------

_session = None


def _rembg(img):
    global _session
    from rembg import new_session, remove
    if _session is None:
        _session = new_session("isnet-general-use")
    return remove(img, session=_session, post_process_mask=True)


def _flood(img):
    """Fallback cut-out when rembg isn't installed: flood-fill the white studio background from the edges."""
    im = img.convert("RGB")
    w, h = im.size
    px = im.load()
    seen = bytearray(w * h)
    q = deque([(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)])
    white = lambda c: min(c) > 200 and max(c) - min(c) < 24
    a = Image.new("L", (w, h), 255)
    ap = a.load()
    while q:
        x, y = q.popleft()
        if not (0 <= x < w and 0 <= y < h) or seen[y * w + x] or not white(px[x, y]):
            continue
        seen[y * w + x] = 1
        ap[x, y] = 0
        q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    a = a.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = im.convert("RGBA")
    out.putalpha(a)
    return out


def cutout(img):
    """The product on a transparent background, trimmed. Small photos are upscaled first so edges stay clean."""
    img = img.convert("RGB")
    if max(img.size) < 1000:
        k = 1000 / max(img.size)
        img = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
    try:
        out = _rembg(img)
    except Exception as e:  # rembg missing or the model failed: the white-background fallback
        print("rembg unavailable, using the flood-fill cut-out:", str(e)[:80])
        out = _flood(img)
    out = _despeck(out)
    # A white box on a white photo (Door 12, the Editor, 12 Dec 2026): the cut-out keeps the ball and a few
    # slivers of the box's stripes and throws the box away. If the cut keeps under half of the photo's
    # non-white pixels, put the whole photo on a clean white tile instead.
    from PIL import ImageChops
    kept = out.getchannel("A").point(lambda v: 255 if v > 128 else 0).histogram()[255]
    shown = ImageChops.difference(img, Image.new("RGB", img.size, WHT)).convert("L").point(lambda v: 255 if v > 10 else 0).histogram()[255]
    if shown and kept < 0.5 * shown:
        return _tile(_trim_white(img))
    box = out.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    # A cut that keeps most of the pixels but loses the product's shape (Par Price, 19 Dec 2026, the
    # Editor's hold: the ball box became a thin vertical sliver beside half a ball). Compare the cut's
    # extent with the product's extent on the photo: if it lost more than a third of the width or the
    # height, the cut-out is broken, so show the whole photo on a white tile instead.
    if box and _extent_lost(img, box):
        return _tile(_trim_white(img))
    return out.crop(box) if box else out


def _extent_lost(img, box, keep=0.66):
    """True when the cut-out's bounding box covers less than `keep` of the product's own width or height."""
    from PIL import ImageChops
    rgb = img.convert("RGB")
    corners = [rgb.getpixel(xy) for xy in ((0, 0), (rgb.width - 1, 0), (0, rgb.height - 1), (rgb.width - 1, rgb.height - 1))]
    if sum(min(c) > 230 for c in corners) < 3:  # not a white studio photo: its extent is the whole scene
        return False
    prod = ImageChops.difference(rgb, Image.new("RGB", img.size, WHT)).convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    if not prod:
        return False
    pw, ph = prod[2] - prod[0], prod[3] - prod[1]
    cw, ch = box[2] - box[0], box[3] - box[1]
    return pw > 0 and ph > 0 and (cw < keep * pw or ch < keep * ph)


def _despeck(out):
    """Drop stray bits of a cut-out (thin slivers, specks) that aren't joined to the main product."""
    a = out.getchannel("A")
    k = 160 / max(a.size)
    sw, sh = max(1, int(a.width * k)), max(1, int(a.height * k))
    m = a.resize((sw, sh), Image.BILINEAR).point(lambda v: 1 if v > 60 else 0)
    px, lab, sizes = m.load(), {}, []
    for y0 in range(sh):
        for x0 in range(sw):
            if not px[x0, y0] or (x0, y0) in lab:
                continue
            n, q = len(sizes), deque([(x0, y0)])
            lab[(x0, y0)], c = n, 0
            while q:
                x, y = q.popleft()
                c += 1
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1), (x + 1, y + 1), (x - 1, y - 1), (x + 1, y - 1), (x - 1, y + 1)):
                    if 0 <= nx < sw and 0 <= ny < sh and px[nx, ny] and (nx, ny) not in lab:
                        lab[(nx, ny)] = n
                        q.append((nx, ny))
            sizes.append(c)
    if len(sizes) < 2:
        return out
    big = max(sizes)
    keep = Image.new("L", (sw, sh), 0)
    kp = keep.load()
    for (x, y), n in lab.items():
        if sizes[n] >= 0.06 * big:
            kp[x, y] = 255
    keep = keep.filter(ImageFilter.MaxFilter(3)).resize(a.size, Image.BILINEAR).point(lambda v: 255 if v > 40 else 0)
    from PIL import ImageChops
    out = out.copy()
    out.putalpha(ImageChops.multiply(a, keep))
    return out


def _trim_white(img):
    """The photo cropped to what's on it (its plain white studio margin cut away)."""
    from PIL import ImageChops
    im = img.convert("RGB")
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > 18 else 0)
    box = diff.getbbox()
    if not box:
        return im
    pad = int(max(im.size) * 0.02)
    return im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))


def _tile(photo):
    """The whole product photo on a white rounded tile (so a white box still reads as a box)."""
    p = photo.convert("RGB")
    pad = int(max(p.size) * 0.07)
    w, h = p.width + 2 * pad, p.height + 2 * pad
    t = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    t.paste(p, (pad, pad))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], int(min(w, h) * 0.07), fill=255)
    t.putalpha(mask)
    t.info["tile"] = True
    return t


def luminance(p):
    a = p.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    if not a.getbbox():
        return 128
    return ImageStat.Stat(p.convert("RGB").convert("L"), mask=a).mean[0]


def stage(im, box, dark, colour=None):
    """Studio spotlight behind the product: off-white for dark kit (so black never sinks into the background),
    green for light kit. `colour` overrides (the guessing game's yellow)."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) * 0.55, (y1 - y0) * 0.55
    g = Image.new("L", (W, H), 0)
    ImageDraw.Draw(g).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255 if dark else 120)
    col = colour or ((226, 232, 222) if dark else GRN)
    k = 0.92 if dark else 0.6
    lay = Image.new("RGBA", (W, H), col + (0,))
    lay.putalpha(g.filter(ImageFilter.GaussianBlur(110)).point(lambda v: int(v * k)))
    im.alpha_composite(lay)


def place(im, prod, box, colour=None):
    """Spotlight, soft floor shadow, then the product as big as the box allows. Returns True for dark kit."""
    dark = luminance(prod) < 120
    stage(im, box, dark, None if dark else colour)
    x0, y0, x1, y1 = box
    p = prod.copy()
    k = min((x1 - x0) / p.width, (y1 - y0) / p.height)
    p = p.resize((max(1, int(p.width * k)), max(1, int(p.height * k))), Image.LANCZOS)
    px, py = x0 + (x1 - x0 - p.width) // 2, y0 + (y1 - y0 - p.height) // 2
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).ellipse([px + p.width * .12, py + p.height - 18, px + p.width * .88, py + p.height + 34], fill=150)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(sh.filter(ImageFilter.GaussianBlur(26)))
    im.alpha_composite(shadow)
    im.alpha_composite(p, (px, py))
    return dark


def _name_block(d, name, y_mid, size=92, smallest=56):
    f, lines, sz = wrap(d, name.upper(), "display", W - 140, size, smallest, 2)
    lh = sz * 1.08
    y = y_mid - lh * (len(lines) - 1) / 2
    for ln in lines:
        centre(d, ln, y, f, WHT)
        y += lh
    return len(lines)


# ---------------- 1. price drop ----------------

def price_card(img, name, price, kicker="LOWEST WE'VE TRACKED", glow=GRN, pill_fill=GRN, pill_ink=WHT, base=INK):
    """glow, base and pill colours can follow a moment's own look (a red-and-gold tie-in, 3 Dec 2026)."""
    im = backdrop(glow=glow, strength=60 if glow == GRN else 120, base=base)
    d = ImageDraw.Draw(im)
    wordmark(im)
    pill(im, kicker, right=W - 64, fill=pill_fill, ink=pill_ink)
    n = 1
    if img is not None:
        prod = cutout(img)
        # a whole-photo tile is a hard-edged box: give it clear space above the name (the Editor, 12 Dec 2026)
        bottom = 720 if prod.info.get("tile") else 780
        place(im, prod, (150, 170, W - 150, bottom), **({} if glow == GRN else {"colour": glow}))
    n = _name_block(d, name, 880 if len(name) < 26 else 870)
    p = money(price)
    centre(d, p, 1070 if n == 1 else 1095, fit(d, p, "display", 250 if n == 1 else 220, W - 160), YEL)
    footer(d)
    return im.convert("RGB")


# ---------------- 2. guess game ----------------

def guess_card(img, name, line):
    """Over or under? The real price is never on the card (it comes in under the guess, in the video)."""
    im = backdrop(glow=(150, 120, 0), strength=55)
    d = ImageDraw.Draw(im)
    wordmark(im)
    pill(im, "NO GOOGLING", right=W - 64, fill=YEL, ink=INK)
    if img is not None:
        place(im, cutout(img), (170, 170, W - 170, 760), colour=(200, 160, 30))
    _name_block(d, name, 850, 80, 52)
    q = f"OVER OR UNDER {money(line)}?"
    centre(d, q, 1035, fit(d, q, "display", 190, W - 120), YEL)
    centre(d, "Answer in the video.", 1190, font("body", 34), SOFT)
    footer(d)
    return im.convert("RGB")


def face_bands(size, frame, focus=None, faces=None, zoom=1.0):
    """Where a photo's faces land (top, bottom in pixels) once it is cropped to `frame` around `focus`
    (the same crop maths as ImageOps.fit and agent_brush.cover). faces: [[x, y, height], ...] fractions."""
    iw, ih = size
    w, h = frame
    fx, fy = focus or (0.5, 0.42)
    k = max(w / iw, h / ih) * zoom
    rw, rh = iw * k, ih * k
    x0, y0 = (rw - w) * fx, (rh - h) * fy
    out = []
    for x, y, fh in faces or []:
        cx, cy, half = x * rw - x0, y * rh - y0, fh * rh / 2
        if -half < cx < w + half and cy + half > 0 and cy - half < h:
            out.append((cy - half, cy + half))
    return out


# ---------------- 3. question card ----------------

def _shade(im, a0, a1, y0, y1):
    g = Image.new("L", (1, H), 0)
    for y in range(max(0, int(y0)), min(H, int(y1))):
        g.putpixel((0, y), int(a0 + (a1 - a0) * (y - y0) / max(1, y1 - y0)))
    lay = Image.new("RGBA", (W, H), INK + (0,))
    lay.putalpha(g.resize((W, H)))
    im.alpha_composite(lay)


def _marked_lines(d, text, maxw, size, smallest, max_lines=3):
    """Words between *stars* are highlighted. Returns (font, [[(word, hi), ...], ...], size)."""
    words, hi = [], False
    for part in re.split(r"(\*)", text):
        if part == "*":
            hi = not hi
            continue
        for w_ in part.split():
            if words and not re.match(r"\w", w_) and part[:1] not in " ":  # "?" or "!" after a highlight stays attached
                words[-1] = (words[-1][0] + w_, words[-1][1])
            else:
                words.append((w_, hi))
    for sz in range(int(size), int(smallest) - 1, -6):
        f = font("display", sz)
        lines, cur = [], []
        for w_ in words:
            t = " ".join(x for x, _ in cur + [w_])
            if d.textlength(t.upper(), font=f) <= maxw or not cur:
                cur.append(w_)
            else:
                lines.append(cur)
                cur = [w_]
        lines.append(cur)
        if len(lines) <= max_lines:
            return f, lines, sz
    return font("display", smallest), lines, smallest


def question_card(photo, focus, big, sub=None, faces=None):
    """The photo full-bleed (cropped around its `focus`, the face), the question in clean Anton in the lower
    part with a yellow pill under it. If the face sits low in the frame, the text moves to the top instead."""
    fx, fy = focus or (0.5, 0.42)
    p = ImageOps.fit(photo.convert("RGB"), (W, H), centering=(fx, fy)).convert("RGBA")
    d = ImageDraw.Draw(p)
    bands = face_bands(photo.size, (W, H), (fx, fy), faces) if faces else [(fy * H - 150, fy * H + 150)]
    face_bottom = max(b for _, b in bands)
    for size in (150, 132, 116, 100, 84):  # the biggest text that fits under the faces; else it goes up top
        f, lines, sz = _marked_lines(d, big.rstrip(), W - 140, size, min(size, 84))
        lh = sz * 1.0
        block = lh * len(lines) + (110 if sub else 0)
        low = face_bottom + 40 < H - 150 - block
        if low:
            break
    if not low:
        f, lines, sz = _marked_lines(d, big.rstrip(), W - 140, 150, 84)
        lh = sz * 1.0
        block = lh * len(lines) + (110 if sub else 0)
    if low:
        top = H - 150 - block
        _shade(p, 225, 0, 0, 300)  # dark at the very top: the wordmark reads and the edge stays calm
        _shade(p, 0, 245, max(260, top - 260), H)
        _shade(p, 245, 245, H - 1, H)
    else:  # the face is low: text goes up top, clear of it
        top = 170
        _shade(p, 235, 0, 0, top + block + 220)
    d = ImageDraw.Draw(p)
    wordmark(p)
    y = top + lh / 2
    for ln in lines:
        text = " ".join(w_ for w_, _ in ln).upper()
        x = (W - d.textlength(text, font=f)) / 2
        for i, (w_, hi) in enumerate(ln):
            t = w_.upper() + (" " if i < len(ln) - 1 else "")
            d.text((x, y), t, font=f, fill=YEL if hi else WHT, anchor="lm")
            x += d.textlength(t, font=f)
        y += lh
    if sub:
        s = sub.upper().rstrip(".")
        box = pill(p, s, W / 2, y + 40, fill=YEL, ink=INK, size=38)
        if box[2] - box[0] > W - 100:
            pill(p, s, W / 2, y + 40, fill=YEL, ink=INK, size=30)
    if low:
        ImageDraw.Draw(p).text((W / 2, 1290), "golfpriceai.com", font=font("body", 30), fill=SOFT, anchor="mm")
    return p.convert("RGB")


# ---------------- news / data headline (replaces the neon grid) ----------------

def headline_card(big, kicker=None, sub=None):
    """A news or data post's payoff: one big line (words in *stars* in yellow) on the dark green stage."""
    im = backdrop(strength=70)
    d = ImageDraw.Draw(im)
    wordmark(im)
    if kicker:
        pill(im, kicker.upper()[:34], W / 2, 330, GRN, WHT, 32)
    f, lines, sz = _marked_lines(d, big.strip(), W - 140, 170, 90, 4)
    lh = sz * 1.0
    y = 700 - lh * (len(lines) - 1) / 2
    for ln in lines:
        text = " ".join(w_ for w_, _ in ln).upper()
        x = (W - d.textlength(text, font=f)) / 2
        for i, (w_, hi) in enumerate(ln):
            t = w_.upper() + (" " if i < len(ln) - 1 else "")
            d.text((x, y), t, font=f, fill=YEL if hi else WHT, anchor="lm")
            x += d.textlength(t, font=f)
        y += lh
    if sub:
        centre(d, sub, min(1150, y + 40), font("body", 34), SOFT)
    footer(d)
    return im.convert("RGB")


# ---------------- feature demos: a real screen of one of our tools ----------------

def _phone(screen, h):
    """A captured phone screen, scaled to height h, rounded, on a soft shadow (returns RGBA)."""
    k = h / screen.height
    sc = screen.convert("RGB").resize((int(screen.width * k), h), Image.LANCZOS)
    pad = 60
    out = Image.new("RGBA", (sc.width + pad * 2, sc.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("L", out.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([pad + 8, pad + 22, pad + sc.width + 8, pad + sc.height + 22], 54, fill=170)
    out.putalpha(sh.filter(ImageFilter.GaussianBlur(24)))
    m = Image.new("L", sc.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, sc.width - 1, sc.height - 1], 48, fill=255)
    out.paste(sc, (pad, pad), m)
    return out


def feature_card(screen, headline, sub):
    """A tool shown truthfully: its real screen, unobstructed, the headline below and nothing printed over it."""
    im = backdrop(strength=60)
    d = ImageDraw.Draw(im)
    wordmark(im)
    pill(im, "FREE TOOL", right=W - 64)
    ph = _phone(screen, 700)
    im.alpha_composite(ph, ((W - ph.width) // 2, 150))
    f, lines, sz = wrap(d, headline.upper(), "display", W - 140, 108, 64, 2)
    y = 1010 - (len(lines) - 1) * sz * 0.5
    for ln in lines:
        centre(d, ln, y, f, WHT)
        y += sz * 1.02
    pill(im, sub.upper(), W / 2, min(1185, y + 50), YEL, INK, 30)
    footer(d)
    return im.convert("RGB")


def feature_thumb(bg, words, screen, tag):
    """The Reel cover: the video's own background, 2 to 5 big words, the real screen, a small tag."""
    im = ImageOps.fit(bg.convert("RGB"), (1080, 1920)).convert("RGBA")
    d = ImageDraw.Draw(im)
    f, lines, sz = wrap(d, words.upper(), "display", 960, 190, 110, 3)
    y = 300
    for i, ln in enumerate(lines):
        d.text((540, y), ln, font=f, fill=YEL if i == len(lines) - 1 else WHT, anchor="mm")
        y += sz * 1.0
    ph = _phone(screen, 980)
    im.alpha_composite(ph, ((1080 - ph.width) // 2, int(y) + 10))
    d = ImageDraw.Draw(im)
    tf = font("body", 40)
    tw = d.textlength(tag.upper(), font=tf) + 70
    d.rounded_rectangle([540 - tw / 2, 1760, 540 + tw / 2, 1840], 40, fill=GRN)
    d.text((540, 1800), tag.upper(), font=tf, fill=WHT, anchor="mm")
    return im.convert("RGB")


# ---------------- 4. the weekly data carousel ----------------

SKIP = re.compile(r"single-iron|individual|junior|kids|youth|shaft", re.I)
LABELS = {"driver": "Drivers", "wood": "Fairway woods", "hybrid": "Hybrids", "irons": "Irons", "wedge": "Wedges", "putter": "Putters",
          "bag": "Bags", "ball": "Balls", "set": "Sets", "rangefinder": "Rangefinders", "electric-trolley": "Electric trolleys",
          "gps-watch": "GPS watches", "launch-monitor": "Launch monitors"}
WEEKS = 12  # compared with the price 12 weeks ago
CHEAPER = 0.20


def _then(m, base):
    h = [p for d, p in m.get("history") or [] if d <= base]
    return h[-1] if h else None


def data_figures(models, today, exclude=()):
    """Everything the carousel says, worked out from models.json: the models the site shows (shafts, singles
    and junior kit left out) that have 12 weeks of history, and which are 20%+ cheaper than 12 weeks ago."""
    base = str(today - timedelta(weeks=WEEKS))
    ok = [m for m in models if (m.get("gate") or {}).get("passes") and not SKIP.search(f"{m['slug']} {m.get('type') or ''}")
          and m.get("type") in LABELS and _then(m, base)]
    cheap = [m for m in ok if float(m["minPrice"]) <= (1 - CHEAPER) * _then(m, base)]
    cats = {}
    for m in ok:
        c = cats.setdefault(m["type"], [0, 0])
        c[0] += 1
        c[1] += m in cheap
    bars = sorted(((LABELS[t], round(100 * c / n)) for t, (n, c) in cats.items() if n >= 40), key=lambda x: -x[1])
    # one product at its lowest: a club or set at the lowest price it has ever been, the biggest fall in pounds
    star = None
    for m in sorted(ok, key=lambda m: -(_then(m, base) - float(m["minPrice"]))):
        hist = [p for _, p in m.get("history") or []]
        if m["slug"] in exclude:  # featured in a nearby post already (the Editor, 14 Dec: no repeats within 14 days)
            continue
        if m.get("group") in ("club", "set") and len(hist) >= 5 and float(m["minPrice"]) <= min(hist) and _then(m, base) > float(m["minPrice"]):
            star = m
            break
    first = min((m["history"][0][0] for m in ok), default=base)
    return {"n": len(ok), "cheap": len(cheap), "bars": bars, "star": star, "since": first, "base": base}


def _slide_frame(kicker, title, n, total=3):
    im = backdrop(strength=35)
    d = ImageDraw.Draw(im)
    wordmark(im)
    d.text((W - 64, 96), f"{n}/{total}", font=font("body", 30), fill=SOFT, anchor="rs")
    d.text((64, 190), kicker, font=font("body", 30), fill=GRN)
    y = 240
    for ln in title.split("|"):
        f = fit(d, ln.upper(), "display", 84, W - 128, 56)
        d.text((64, y), ln.upper(), font=f, fill=WHT)
        y += 96
    return im, d, y + 30


def stat_slide(fig, photo=None):
    if photo is not None and fig.get("star"):
        return stat_photo_slide(fig, photo)
    im = backdrop(strength=70)
    d = ImageDraw.Draw(im)
    wordmark(im)
    d.text((W - 64, 96), "1/3", font=font("body", 30), fill=SOFT, anchor="rs")
    pill(im, "THIS WEEK IN GOLF PRICES", W / 2, 300, GRN, WHT, 32)
    num = f"{fig['cheap']:,}"
    centre(d, num, 600, fit(d, num, "display", 380, W - 160), YEL)
    for ln, y in (("golf prices are", 860), (f"{int(CHEAPER * 100)}%+ cheaper", 975)):
        centre(d, ln.upper(), y, fit(d, ln.upper(), "display", 104, W - 140), WHT)
    centre(d, f"than {WEEKS} weeks ago, of the {fig['n']:,} models we track", 1150, font("body", 34), SOFT)
    footer(d)
    return im.convert("RGB")


def stat_photo_slide(fig, photo):
    """The count cover with the week's star product on a white card under it (the Editor, 21 Dec 2026: a big
    number on a flat gradient has nothing to stop a thumb in the grid; add the product shot, sharp and large)."""
    m = fig["star"]
    im = backdrop(strength=70)
    d = ImageDraw.Draw(im)
    wordmark(im)
    d.text((W - 64, 96), "1/3", font=font("body", 30), fill=SOFT, anchor="rs")
    pill(im, "THIS WEEK IN GOLF PRICES", W / 2, 205, GRN, WHT, 32)
    num = f"{fig['cheap']:,}"
    centre(d, num, 380, fit(d, num, "display", 230, W - 160), YEL)
    for ln, y in (("golf prices are", 548), (f"{int(CHEAPER * 100)}%+ cheaper", 632)):
        centre(d, ln.upper(), y, fit(d, ln.upper(), "display", 82, W - 140), WHT)
    centre(d, f"than {WEEKS} weeks ago, of the {fig['n']:,} models we track", 704, font("body", 32), SOFT)
    # the product, whole, on a white card (no cut-out: a white box loses its middle)
    ph = photo.convert("RGB")
    cw, ch, pad = 680, 390, 26
    ph.thumbnail((cw - 2 * pad, ch - 2 * pad), Image.LANCZOS)
    x0, y0 = int((W - cw) / 2), 758
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 6, y0 + 14, x0 + cw + 6, y0 + ch + 14], 30, fill=(0, 0, 0, 110))
    from PIL import ImageFilter
    im = Image.alpha_composite(im.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], 30, fill=(255, 255, 255))
    im.paste(ph, (int(W / 2 - ph.width / 2), int(y0 + ch / 2 - ph.height / 2)))
    d = ImageDraw.Draw(im)
    lab = f"Like the {m['name']}, at {'their' if m['name'].rstrip().endswith('s') else 'its'} lowest yet: {money(m['minPrice'])}"
    centre(d, lab, 1196, fit(d, lab, "body", 32, W - 140, 24), YEL)
    footer(d)
    return im.convert("RGB")


# Slide 1 rotates each week so the feed never shows the same cover twice running (John, 20 Dec 2026:
# 21 and 28 Dec both read "131/130 golf prices are 20%+ cheaper"). 21 Dec 2026 was the count.
COVER_START = date(2026, 12, 21)
COVERS = ("count", "star", "category")


def cover_kind(fig, today):
    kind = COVERS[((today - COVER_START).days // 7) % len(COVERS)]
    if kind == "star" and not fig.get("star"):
        kind = "category"
    if kind == "category" and not fig.get("bars"):
        kind = "count"
    return kind


def star_cover(fig):
    """Slide 1: one product at the lowest price we've tracked, with its price line as the picture."""
    m = fig["star"]
    im = backdrop(strength=70)
    d = ImageDraw.Draw(im)
    wordmark(im)
    d.text((W - 64, 96), "1/3", font=font("body", 30), fill=SOFT, anchor="rs")
    pill(im, "AT ITS LOWEST YET", W / 2, 230, GRN, WHT, 32)
    f, lines, _ = wrap(d, m["name"].upper(), "display", W - 160, 120, 64, 2)
    y = 400 if len(lines) == 1 else 360
    for ln in lines:
        centre(d, ln, y, f, WHT)
        y += f.size * 1.02
    # the price line, as a small picture: high on the left, today's low on the right
    h = [float(b) for _, b in m["history"]]
    x0, x1, y0, y1 = 150, W - 150, y - f.size * 0.4 + 60, 850
    lo, hi = min(h), max(h)
    rng = max(1.0, hi - lo)
    X = lambda i: x0 + (x1 - x0) * i / max(1, len(h) - 1)
    Y = lambda v: y1 - (y1 - y0) * (v - lo) / rng
    pts = []
    for i, v in enumerate(h):
        if i:
            pts.append((X(i), Y(h[i - 1])))
        pts.append((X(i), Y(v)))
    d.line(pts, fill=GRN, width=8, joint="curve")
    for (cx, cy), col in (((X(h.index(hi)), Y(hi)), WHT), ((X(len(h) - 1), Y(h[-1])), YEL)):
        d.ellipse([cx - 15, cy - 15, cx + 15, cy + 15], fill=col, outline=INK, width=4)
    # today's price in its own badge, text centred in it
    price = money(m["minPrice"])
    pf = font("display", 130)
    tw = d.textlength(price, font=pf)
    by = 1000
    d.rounded_rectangle([W / 2 - tw / 2 - 56, by - 90, W / 2 + tw / 2 + 56, by + 90], radius=30, fill=YEL)
    d.text((W / 2, by), price, font=pf, fill=INK, anchor="mm")
    centre(d, "the lowest new UK price we've tracked", 1150, font("body", 36), WHT)
    footer(d, "Swipe for where the genuine drops are  →")
    return im.convert("RGB")


def category_cover(fig):
    """Slide 1: the category with the biggest share of genuine drops."""
    lab, v = fig["bars"][0]
    im = backdrop(strength=70)
    d = ImageDraw.Draw(im)
    wordmark(im)
    d.text((W - 64, 96), "1/3", font=font("body", 30), fill=SOFT, anchor="rs")
    pill(im, "THIS WEEK IN GOLF PRICES", W / 2, 300, GRN, WHT, 32)
    num = f"{v}%"
    centre(d, num, 600, fit(d, num, "display", 380, W - 160), YEL)
    for ln, y in ((f"of {lab.lower()} are", 860), (f"{int(CHEAPER * 100)}%+ cheaper", 975)):
        centre(d, ln.upper(), y, fit(d, ln.upper(), "display", 104, W - 140), WHT)
    centre(d, f"than {WEEKS} weeks ago. Swipe for the rest  →", 1150, font("body", 34), SOFT)
    footer(d)
    return im.convert("RGB")


def bars_slide(fig):
    data = fig["bars"]
    im, d, top = _slide_frame("WHERE THE GENUINE DROPS ARE", f"Share of models|{int(CHEAPER * 100)}%+ cheaper", 2)
    x0, x1, y = 340, W - 150, top + 40
    room = (H - 190) - y - 40
    step = min(68, room / max(1, len(data)))
    bh = step * 0.74
    vmax = max(10, math.ceil(max(v for _, v in data) / 10) * 10) if data else 10
    for g in range(10, vmax + 1, 10 if vmax <= 50 else 20):  # recessive grid
        gx = x0 + (x1 - x0) * g / vmax
        d.line([gx, y - 10, gx, y + len(data) * step], fill=GRID, width=2)
        d.text((gx, y + len(data) * step + 14), f"{g}%", font=font("body", 24), fill=SOFT, anchor="mt")
    for i, (lab, v) in enumerate(data):
        yy = y + i * step
        d.text((x0 - 20, yy + bh / 2), lab, font=fit(d, lab, "body", 32, x0 - 84, 22), fill=WHT, anchor="rm")
        w_ = max(8, (x1 - x0) * v / vmax)
        col = YEL if i < 3 else GRN
        d.rounded_rectangle([x0, yy, x0 + w_, yy + bh], radius=min(6, w_ / 2), fill=col)
        d.rectangle([x0, yy, x0 + min(8, w_), yy + bh], fill=col)  # square at the baseline, round at the data end
        d.text((x0 + w_ + 14, yy + bh / 2), f"{v}%", font=font("body", 32), fill=WHT, anchor="lm")
    d.text((64, H - 100), f"Models {int(CHEAPER * 100)}%+ below their price {WEEKS} weeks ago, lowest new UK price.", font=font("body", 26), fill=SOFT)
    d.text((64, H - 62), "Categories with 40+ models tracked.", font=font("body", 26), fill=SOFT)
    return im.convert("RGB")


def _boxes_clear(box, taken):
    return all(box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3] for b in taken)


def line_slide(m, fig):
    h = [(date.fromisoformat(a), float(b)) for a, b in m["history"]]
    name = m["name"]
    im, d, top = _slide_frame("AT ITS LOWEST YET", f"{name}", 3)
    x0, x1, y0, y1 = 170, W - 90, top + 90, H - 270
    vals = [v for _, v in h]
    step_ = next(s for s in (25, 50, 100, 200, 250, 500, 1000) if (max(vals) - min(vals)) / s <= 5)
    lo = max(0, math.floor(min(vals) * 0.92 / step_) * step_)
    hi = math.ceil(max(vals) * 1.06 / step_) * step_
    t0, t1 = h[0][0], h[-1][0]
    span = max(1, (t1 - t0).days)
    X = lambda t: x0 + (x1 - x0) * (t - t0).days / span
    Y = lambda v: y1 - (y1 - y0) * (v - lo) / (hi - lo)
    gs = step_ if (hi - lo) / step_ <= 5 else step_ * 2
    v = lo
    while v <= hi:
        d.line([x0, Y(v), x1, Y(v)], fill=GRID, width=2)
        d.text((x0 - 16, Y(v)), money(v), font=font("body", 26), fill=SOFT, anchor="rm")
        v += gs
    mo = date(t0.year + (t0.month == 12), t0.month % 12 + 1, 1)
    if X(mo) - X(t0) > 90:  # the first month, labelled where the line starts
        d.text((X(t0), y1 + 22), t0.strftime("%b"), font=font("body", 26), fill=SOFT, anchor="mt")
    while mo <= t1:
        if mo >= t0:
            d.text((X(mo), y1 + 22), mo.strftime("%b"), font=font("body", 26), fill=SOFT, anchor="mt")
        mo = date(mo.year + (mo.month == 12), mo.month % 12 + 1, 1)
    pts = []
    for i, (t, v) in enumerate(h):  # prices change in steps, so a step line
        if i:
            pts.append((X(t), Y(h[i - 1][1])))
        pts.append((X(t), Y(v)))
    d.line(pts, fill=GRN, width=6, joint="curve")
    peak = max(h, key=lambda p: (p[1], -p[0].toordinal()))
    now_ = h[-1]
    taken = []
    # today, the low: yellow dot, label under the line at the right
    lab = f"{money(now_[1])} today: lowest yet"
    f = font("body", 34)
    tw = d.textlength(lab, font=f)
    bx = (x1 - tw, Y(now_[1]) + 30, x1, Y(now_[1]) + 74)
    if bx[3] > y1 - 4:  # no room under the line: above it
        bx = (x1 - tw, Y(now_[1]) - 78, x1, Y(now_[1]) - 34)
    d.text((bx[0], bx[1]), lab, font=f, fill=YEL)
    taken.append(bx)
    # the high point: white dot and label
    if peak[1] > now_[1]:
        lab2 = f"{money(peak[1])} in {peak[0].strftime('%b')}"
        tw2 = d.textlength(lab2, font=f)
        px_, py_ = X(peak[0]), Y(peak[1])
        for cand in ((px_ + 24, py_ - 64, px_ + 24 + tw2, py_ - 20), (px_ - 24 - tw2, py_ - 64, px_ - 24, py_ - 20),
                     (px_ + 24, py_ + 18, px_ + 24 + tw2, py_ + 62)):
            if cand[0] >= x0 and cand[2] <= x1 and cand[1] >= y0 - 60 and _boxes_clear(cand, taken):
                d.text((cand[0], cand[1]), lab2, font=f, fill=WHT)
                taken.append(cand)
                break
    for (t, v), col in ((peak, WHT), (now_, YEL)):
        cx, cy = X(t), Y(v)
        d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=col, outline=INK, width=4)
    since = date.fromisoformat(fig["since"]).strftime("%-d %b")
    d.text((64, H - 100), f"Lowest new UK price across multiple retailers, tracked since {since}.", font=font("body", 26), fill=SOFT)
    d.text((64, H - 62), "golfpriceai.com", font=font("body", 26), fill=SOFT)
    return im.convert("RGB")


def data_carousel(models, today, out_dir, pid, exclude=(), photo=None):
    """Renders <pid>-s1..s3.jpg and returns (paths, problems, figures). photo(model) -> a PIL image of the
    retailer's product shot, or None; the count cover puts the star product on it."""
    fig = data_figures(models, today, exclude)
    probs = []
    if fig["n"] < 200 or not fig["bars"]:
        probs.append(f"data carousel: only {fig['n']} models with {WEEKS} weeks of history")
    fig["cover"] = cover_kind(fig, today)
    first = {"count": stat_slide, "star": star_cover, "category": category_cover}[fig["cover"]]
    shot = None
    if fig["cover"] == "count" and fig["star"] and photo:
        try:
            shot = photo(fig["star"])
        except Exception as e:
            print("data carousel: no product shot for the cover:", str(e)[:120])
    slides = [stat_slide(fig, shot) if fig["cover"] == "count" else first(fig), bars_slide(fig)]
    if fig["star"]:
        slides.append(line_slide(fig["star"], fig))
    else:
        probs.append("data carousel: no product at its lowest for slide 3")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, s in enumerate(slides, 1):
        p = out_dir / f"{pid}-s{i}.jpg"
        s.save(p, "JPEG", quality=92, optimize=True, progressive=True, subsampling=0)
        paths.append(p)
    return paths, probs, fig


# ---------------- memes keep the brush style: banner placement ----------------

def meme_top_y(bands, text="", default=330):
    """Where the brush meme's set-up banner sits on the 1080x1920 frame so it clears the faces.
    bands: the faces' (top, bottom) on the frame (face_bands). The banner may overlap a face's top quarter
    (forehead or hat), never the eyes or mouth. Tries the usual spot, then higher, then lower."""
    half = 130 if len(text) > 22 else 85
    if not bands:
        return default
    clear = lambda y: all(y + half <= t + 0.25 * (b - t) or y - half >= b + 20 for t, b in bands)
    for y in [default] + list(range(default - 10, 249, -10)) + list(range(default + 10, 1151, 10)):
        if clear(y):
            return y
    return default
