"""Cover (thumbnail) styles on rotation (John, 6 Dec 2026).

John liked a thumbnail with a short white headline, one real number in a tilted white box, a green
line underneath and the wordmark, on a warm photo of grass. He wants several looks on rotation so the
feed never looks stale, and products kept in the picture wherever a post is about a product.

Five styles share one text panel (tag, headline, number box, green line, wordmark):
  fairway   product on John's sunny grass backgrounds (by season)
  studio    product on our dark green backdrop
  golden    a course photo behind, product on a white card
  scorecard product on cream, the price circled like a birdie on a card
  seasonal  the season's photo behind (Christmas, Boxing Day, frost, spring), product on a white card

render(style, prod, t, out, day, tall) writes a 1080x1350 feed card, or with tall=True a 1080x1920
Reel cover whose middle 4:5 (y 285-1635) is the same design, so a grid crop never cuts it.
style_for(day, pid) rotates so neighbouring posts never share a look.
Every number on a cover comes from our own data (John's rule): price, saving or count.
Every product sits in a framed white box (John, 6 Dec 2026): gold, green or ink border by style.
"""
import io
import urllib.request
from datetime import date
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
PHOTOS = ROOT / "assets" / "photos"
W, H = 1080, 1350
TALL, TOP = 1920, 285  # Reel cover, and where the 4:5 design sits inside it
GREEN = (88, 190, 72)
INK = (14, 22, 17)
CREAM = (246, 241, 228)
STYLES = ("fairway", "studio", "golden", "scorecard", "seasonal")
START = date(2026, 12, 14)  # covers built for posts from this day use the new styles
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# John's grass backgrounds (6 Dec 2026), by season. Fairway takes the first, golden the second.
GRASS = {"winter": ["covers/frost-fairway.jpg", "covers/tee-sunrise.jpg"],
         "spring": ["covers/spring-fairway.jpg", "covers/tee-sunrise.jpg"],
         "summer": ["covers/summer-fairway.jpg", "covers/green-flag.jpg"],
         "autumn": ["covers/tee-sunrise.jpg", "covers/green-flag.jpg"]}


def season(day):
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(day.month, "autumn")


def seasonal_photo(day):
    md = (day.month, day.day)
    if (12, 1) <= md <= (12, 25):
        return "christmas.jpg"
    if md >= (12, 26) or md <= (1, 6):
        return "boxing-day.jpg"
    return GRASS[season(day)][1]


def style_for(day, pid=""):
    """Rotate day by day (a second post on the same day shifts two along), so neighbours never match."""
    n = day.toordinal() + (2 if not pid.endswith(("-mon", "-tue", "-wed", "-thu", "-fri", "-sat", "-sun")) else 0)
    return STYLES[n % len(STYLES)]


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/jpeg,image/png,image/webp;q=0.9,*/*;q=0.5"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return Image.open(io.BytesIO(r.read())).convert("RGBA")


def cutout(img):
    """Lift a product off its white studio background: near-white joined to the edges becomes transparent
    (white parts inside the product stay). A photo that already has transparency keeps it."""
    im = img.convert("RGBA")
    rgb = im.convert("RGB")
    r, g, b = rgb.split()
    near = ImageChops.multiply(ImageChops.multiply(r.point(lambda v: 255 if v > 236 else 0), g.point(lambda v: 255 if v > 236 else 0)),
                               b.point(lambda v: 255 if v > 236 else 0))
    for xy in ((0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1)):
        if near.getpixel(xy) == 255:
            ImageDraw.floodfill(near, xy, 128)
    bg = near.point(lambda v: 255 if v == 128 else 0)
    alpha = ImageChops.invert(bg).filter(ImageFilter.GaussianBlur(1.2))
    alpha = ImageChops.multiply(alpha, im.getchannel("A"))
    im.putalpha(alpha)
    box = alpha.point(lambda v: 255 if v > 20 else 0).getbbox()
    return im.crop(box) if box else im


def fit(img, maxw, maxh):
    k = min(maxw / img.width, maxh / img.height)
    return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)


def photo(name):
    im = Image.open(PHOTOS / name).convert("RGB")
    m = max(2, int(min(im.size) * 0.01))  # trim any pale border round the photo
    return im.crop((m, m, im.width - m, im.height - m))


def cover_crop(img, w, h, fy=0.5):
    k = max(w / img.width, h / img.height)
    p = img.resize((int(img.width * k) + 1, int(img.height * k) + 1), Image.LANCZOS)
    x, y = (p.width - w) // 2, int((p.height - h) * fy)
    return p.crop((x, y, x + w, y + h))


def fade(im, start, length, colour):
    g = Image.new("L", (1, im.height))
    for y in range(im.height):
        g.putpixel((0, y), 0 if y < start else min(255, int((y - start) / length * 255)))
    im.paste(Image.new("RGB", im.size, colour), (0, 0), g.resize(im.size))


GOLD = (232, 193, 92)
FRAMES = {"fairway": GOLD, "studio": GREEN, "golden": GOLD, "scorecard": INK, "seasonal": GOLD}


def card(prod, w, h, tilt=0, frame=GOLD):
    """The product always sits in a white box (John, 6 Dec 2026), framed: a coloured outer border,
    the white box, then a fine hairline just inside, like a mounted print."""
    c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 30, fill=frame + (255,))
    d.rounded_rectangle((14, 14, w - 15, h - 15), 20, fill=(255, 255, 255, 255))
    d.rounded_rectangle((28, 28, w - 29, h - 29), 12, outline=(214, 222, 210, 255), width=2)
    p = fit(prod, w - 90, h - 90)
    c.alpha_composite(p, ((w - p.width) // 2, (h - p.height) // 2))
    sh = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((40, 50, w + 40, h + 50), 30, fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    sh.alpha_composite(c, (40, 40))
    return sh.rotate(tilt, expand=True, resample=Image.BICUBIC) if tilt else sh


def tw(d, t, f):
    b = d.textbbox((0, 0), t, font=f)
    return b[2] - b[0]


def panel(im, oy, t, dark=True):
    """The shared text panel, from y=oy+640. t: tag, lines (1-2), num, unit, sub (0-2 lines). Returns the number box."""
    d = ImageDraw.Draw(im)
    fg = "white" if dark else INK
    y = oy + 640
    ft = font("Inter-SemiBold.otf", 30)
    d.rounded_rectangle((60, y, 60 + tw(d, t["tag"], ft) + 44, y + 54), 27, fill=GREEN)
    d.text((82, y + 10), t["tag"], font=ft, fill="white")
    y += 78
    size = 70  # long headlines shrink to fit rather than run off the edge
    while size > 46 and max(tw(d, line, font("Poppins-Bold.ttf", size)) for line in t["lines"]) > W - 120:
        size -= 2
    hf = font("Poppins-Bold.ttf", size)
    for line in t["lines"]:
        d.text((60, y), line, font=hf, fill=fg)
        y += 84
    y += 12
    nf, uf = font("Poppins-Bold.ttf", 132), font("Poppins-Bold.ttf", 44)
    nw = tw(d, t["num"], nf)
    uw = tw(d, t["unit"], uf) if t.get("unit") else 0
    bw, bh = nw + uw + (22 if uw else 0) + 64, 170
    box = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    bd.rounded_rectangle((0, 0, bw - 1, bh - 1), 18, fill=(255, 255, 255, 255) if dark else INK + (255,))
    bd.text((32, -12), t["num"], font=nf, fill=INK if dark else "white")
    if uw:
        bd.text((32 + nw + 22, 90), t["unit"], font=uf, fill=INK if dark else "white")
    box = box.rotate(2, expand=True, resample=Image.BICUBIC)
    im.paste(box, (52, y), box)
    rect = (52, y, 52 + box.width, y + box.height)
    y += bh + 36
    sf = font("Poppins-Bold.ttf", 48)
    while t.get("sub") and sf.size > 36 and max(tw(d, line, sf) for line in t["sub"]) > W - 120:
        sf = font("Poppins-Bold.ttf", sf.size - 2)
    for line in t.get("sub") or []:
        d.text((60, y), line, font=sf, fill=GREEN if dark else (40, 130, 40))
        y += 60
    wf = font("Poppins-Bold.ttf", 34)
    x = 60
    for part, col in (("Golf", fg), ("Price", GREEN), (" AI", fg)):
        d.text((x, oy + H - 76), part, font=wf, fill=col)
        x += tw(d, part, wf)
    return rect


def render(style, prod, t, out, day=None, tall=False):
    """prod: the product image (any background; white is cut away). Writes a JPEG and returns its path."""
    day = day or date.today()
    hh, oy = (TALL, TOP) if tall else (H, 0)
    top_h = oy + 760  # the picture area, behind the top of the design
    prod = cutout(prod)
    if style == "fairway":
        im = Image.new("RGB", (W, hh), INK)
        im.paste(cover_crop(photo(GRASS[season(day)][0]), W, top_h, 0.25 if tall else 0.2), (0, 0))
        c = card(prod, 640, 500, frame=FRAMES["fairway"])
        im.paste(c, ((W - c.width) // 2, oy + 40), c)
        fade(im, oy + 590, 80, INK)
        panel(im, oy, t)
    elif style == "studio":
        im = Image.new("RGB", (W, hh), INK)
        glow = Image.new("L", im.size, 0)
        ImageDraw.Draw(glow).ellipse((90, oy - 60, 990, oy + 720), fill=200)
        im.paste(Image.new("RGB", im.size, (30, 92, 36)), (0, 0), glow.filter(ImageFilter.GaussianBlur(110)))
        c = card(prod, 640, 500, frame=FRAMES["studio"])
        im.paste(c, ((W - c.width) // 2, oy + 40), c)
        panel(im, oy, t)
    elif style in ("golden", "seasonal"):
        name = GRASS[season(day)][1] if style == "golden" else seasonal_photo(day)
        im = Image.new("RGB", (W, hh), INK)
        im.paste(cover_crop(photo(name), W, top_h, 0.4), (0, 0))
        c = card(prod, 640, 500, tilt=-3 if style == "golden" else 3, frame=FRAMES[style])
        im.paste(c, ((W - c.width) // 2, oy + 40), c)
        fade(im, oy + 560, 120, INK)
        panel(im, oy, t)
    elif style == "scorecard":
        im = Image.new("RGB", (W, hh), CREAM)
        d = ImageDraw.Draw(im)
        for x in range(60, W - 59, 120):  # faint scorecard grid
            d.line((x, oy + 40, x, oy + 600), fill=(226, 219, 199), width=2)
        for y in range(oy + 40, oy + 601, 80):
            d.line((60, y, W - 60, y), fill=(226, 219, 199), width=2)
        c = card(prod, 640, 500, tilt=2, frame=FRAMES["scorecard"])
        im.paste(c, ((W - c.width) // 2, oy + 40), c)
        x0, y0, x1, y1 = panel(im, oy, t, dark=False)
        ImageDraw.Draw(im).ellipse((x0 - 26, y0 - 14, x1 + 30, y1 + 12), outline=(200, 40, 40), width=6)  # the birdie circle
    else:
        raise ValueError(style)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, "JPEG", quality=90, optimize=True, progressive=True)
    return out


def short_name(name, limit=26):
    """A product name short enough for two cover lines: brand and model, without sizes and colours."""
    name = name.split(" - ")[0].replace(" Golf ", " ").replace("Men's ", "").replace("Mens ", "").strip()
    words, out = name.split(), []
    for w_ in words:
        if len(" ".join(out + [w_])) > limit:
            break
        out.append(w_)
    return " ".join(out) or name[:limit]


def price_text(kick, name, price, fall=0.0):
    """The panel for a product post, every number from our own data."""
    money = (lambda n: f"£{n:,.0f}" if n >= 100 or float(n).is_integer() else f"£{n:,.2f}")
    sub = [f"£{fall:,.0f} below the highest", "price we’ve tracked"] if fall and fall >= 1 else ["Compared across", "UK golf retailers"]
    return {"tag": kick, "lines": [short_name(name), "is now"], "num": money(price), "unit": "", "sub": sub}


def mock():
    """Diagnostic only: every style, feed and Reel, for three real products."""
    import json
    from datetime import date as _d
    prods = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))
    prods = prods if isinstance(prods, list) else prods["products"]
    hist = json.loads((ROOT / "data" / "draft" / "catalogue.json").read_text(encoding="utf-8"))
    out = ROOT / "social" / "mock" / "covers2"
    picks = [("Qi4D|Driver", "PRICE DROP", 100.0), ("Spider Tour", "LOWEST WE’VE TRACKED", 40.0), ("A1 Slope", "PRICE DROP", 50.0)]
    for i, (word, kick, fall) in enumerate(picks):
        c = [p for p in prods if all(w in p["name"] for w in word.split("|")) and p.get("image") and p.get("source") == "awin-clickgolf" and p.get("inStock", True)]
        if not c:
            print("none for", word); continue
        p = sorted(c, key=lambda p: p.get("salePrice") or 9e9)[0]
        price = p.get("salePrice") or p.get("retailPrice")
        try:
            img = fetch(p["image"])
        except Exception as e:
            print("skip", word, e); continue
        t = price_text(kick, p["name"], float(price), fall)
        for s in STYLES:
            render(s, img, t, out / f"{i}-{s}.jpg", day=_d(2026, 12, 15))
            render(s, img, t, out / f"{i}-{s}-tall.jpg", day=_d(2026, 12, 15), tall=True)
        print("made", p["name"], price)
