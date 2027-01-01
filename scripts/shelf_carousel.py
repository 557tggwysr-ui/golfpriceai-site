"""The shelf: a carousel of real products at today's prices, one to a slide, on a shop shelf (1 Jan 2027). For gift guides and
"what £50 gets you" ladders. Made from a data/content-queue.json entry with "style": "shelf":

  "shelf": {"title": ["GOLF GIFTS", "FOR *VALENTINE’S*"], "sub": "Five ideas. Five budgets.", "theme": "rose",
            "items": [{"label": "UNDER £10", "line": "Says: I thought of you.", "gift": {"min": 5, "max": 10, "not": "sock"}},
                      {"label": "AROUND £100", "line": "...", "model": {"type": "putter", "max": 100}}],
            "end": ["WHICH ONE", "WOULD *YOU* LIKE?"], "endline": "Send this to someone who needs the hint.", "url": "golfpriceai.com/prices/golf-gifts"}

The products are chosen on the day, so nothing's out of stock or out of date. If a budget has nothing good in it, that slide is left
out; fewer than four, and the carousel isn't made.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H = 1080, 1350
#          wall top     wall bottom     shelf           title           accent          tag
THEMES = {"rose": ("#7E1735", "#4E0C22", "#C98B4B", "#FFFFFF", "#FFC7D3", "#FFF6E9"),
          "blossom": ("#F6D3DE", "#E9AFC3", "#FFFFFF", "#4A1F36", "#B3265A", "#FFFFFF"),
          "fairway": ("#1C5A34", "#0E3A20", "#C98B4B", "#FFFFFF", "#FFD84D", "#FFF6E9"),
          "night": ("#1B2A4A", "#0E172C", "#8FA3C7", "#FFFFFF", "#7FE3D4", "#FFFFFF")}


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def F(size, name="Anton-Regular.ttf"):
    return ImageFont.truetype(str(FONTS / name), size)


def line(d, text, cy, size, fill, acc, name="Anton-Regular.ttf", width=960, cx=W / 2):
    while size > 24 and d.textlength(text.replace("*", ""), font=F(size, name)) > width:
        size -= 2
    f = F(size, name); x = cx - d.textlength(text.replace("*", ""), font=f) / 2
    for n, part in enumerate(text.split("*")):
        d.text((x, cy), part, font=f, fill=acc if n % 2 else fill, anchor="lm"); x += d.textlength(part, font=f)
    return size


def two(d, text, cy, size, fill, width=900, name="Poppins-Bold.ttf"):
    """One line if it fits, or two even ones."""
    f = F(size, name)
    if d.textlength(text, font=f) <= width:
        d.text((W / 2, cy), text, font=f, fill=fill, anchor="mm"); return
    w = text.split(); n = min(range(1, len(w)), key=lambda i: max(d.textlength(" ".join(w[:i]), font=f), d.textlength(" ".join(w[i:]), font=f)))
    while max(d.textlength(" ".join(w[:n]), font=F(size, name)), d.textlength(" ".join(w[n:]), font=F(size, name))) > width:
        size -= 2
    for i, l in enumerate((" ".join(w[:n]), " ".join(w[n:]))):
        d.text((W / 2, cy + (i - .5) * size * 1.25), l, font=F(size, name), fill=fill, anchor="mm")


def wall(t):
    a, b = rgb(t[0]), rgb(t[1]); im = Image.new("RGB", (1, H))
    for y in range(H):
        k = y / H; im.putpixel((0, y), tuple(int(p + (q - p) * k) for p, q in zip(a, b)))
    return im.resize((W, H))


def shelf(im, y, t, x0=0, x1=W):
    """A plank with a shadow under it."""
    c = rgb(t[2]); s = Image.new("L", (W, H), 0); ImageDraw.Draw(s).rectangle((x0, y + 20, x1, y + 64), fill=120)
    im.paste((0, 0, 0), (0, 0), s.filter(ImageFilter.GaussianBlur(20))); d = ImageDraw.Draw(im)
    d.rectangle((x0, y, x1, y + 26), fill=c); d.rectangle((x0, y + 20, x1, y + 26), fill=tuple(int(v * .78) for v in c))


def card(im, photo, x, y, w, h, r=36):
    s = Image.new("L", (W, H), 0); ImageDraw.Draw(s).rounded_rectangle((x + 6, y + 12, x + w + 6, y + h + 12), r, fill=90)
    im.paste((0, 0, 0), (0, 0), s.filter(ImageFilter.GaussianBlur(16))); ImageDraw.Draw(im).rounded_rectangle((x, y, x + w, y + h), r, fill=(255, 255, 255))
    p = photo.convert("RGB"); k = min((w - 70) / p.width, (h - 60) / p.height); p = p.resize((max(1, int(p.width * k)), max(1, int(p.height * k))), Image.LANCZOS)
    im.paste(p, (x + (w - p.width) // 2, y + (h - p.height) // 2))


def tag(im, text, cx, cy, size, t):
    """A price tag on a string."""
    f = F(size); w = ImageDraw.Draw(im).textlength(text, font=f); g = Image.new("RGBA", (int(w) + 150, size + 74), (0, 0, 0, 0)); d = ImageDraw.Draw(g); h = g.height
    d.polygon([(44, 8), (g.width - 8, 8), (g.width - 8, h - 8), (44, h - 8), (8, h / 2)], fill=rgb(t[5]) + (255,)); d.ellipse((38, h / 2 - 10, 58, h / 2 + 10), fill=rgb(t[1]) + (255,))
    d.text(((g.width + 52) / 2, h / 2), text, font=f, fill=(20, 33, 26), anchor="mm"); g = g.rotate(-3, expand=True, resample=Image.BICUBIC)
    im.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)


def money(v):
    return f"£{v:,.2f}".replace(".00", "")


def slides(spec, items, out, pid):
    """items: [{label, line, name, price, unit, img: a picture}]. Returns the files."""
    t = THEMES[spec.get("theme", "fairway")]; white, acc = rgb(t[3]), rgb(t[4]); files = []

    def save(im, n):
        p = Path(out) / f"{pid}-s{n}.jpg"; im.save(p, quality=90); files.append(p)
    # 1. the whole shelf
    im = wall(t); d = ImageDraw.Draw(im)
    for n, l in enumerate(spec["title"]):
        line(d, l, 170 + n * 158, 150, white, acc)
    line(d, spec["sub"], 200 + len(spec["title"]) * 150, 46, white, acc, "Poppins-Bold.ttf")
    top = [items[:3], items[3:6]] if len(items) > 3 else [items]
    for r, row in enumerate(top):
        y = 560 + r * 390
        w = min(300, (W - 100) // len(row) - 24); gap = 24; x = (W - len(row) * w - (len(row) - 1) * gap) // 2
        for i in row:
            card(im, i["img"], x, y, w, 250, 24); x += w + gap
        shelf(im, y + 262, t)
    line(ImageDraw.Draw(im), "SWIPE FOR PRICES  ›", 1290, 44, acc, acc, "Poppins-Bold.ttf")
    save(im, 1)
    for n, i in enumerate(items, 2):
        im = wall(t); d = ImageDraw.Draw(im)
        line(d, i["label"], 120, 128, white, acc)
        two(d, i["line"], 255, 42, acc, 980)
        card(im, i["img"], 140, 330, 800, 560); shelf(im, 904, t)
        two(ImageDraw.Draw(im), i["name"], 998, 44, white)
        tag(im, money(i["price"]) + (f" {i['unit']}" if i.get("unit") else ""), W / 2, 1152, 92 if i.get("unit") else 112, t)
        ImageDraw.Draw(im).text((W / 2, 1262), "Lowest UK price we track today", font=F(34, "Poppins-Bold.ttf"), fill=white, anchor="mm")
        ImageDraw.Draw(im).text((W / 2, 1310), f"{n - 1} of {len(items)}", font=F(28, "Poppins-Bold.ttf"), fill=acc, anchor="mm")
        save(im, n)
    im = wall(t); d = ImageDraw.Draw(im)
    for n, l in enumerate(spec["end"]):
        line(d, l, 260 + n * 158, 150, white, acc)
    two(d, spec["endline"], 330 + len(spec["end"]) * 150, 48, white)
    w = min(176, (W - 80) // len(items) - 16); x = (W - len(items) * (w + 16) + 16) // 2
    for n, i in enumerate(items, 1):
        card(im, i["img"], x, 800, w, 170, 20); ImageDraw.Draw(im).text((x + w / 2, 1046), str(n), font=F(46), fill=acc, anchor="mm"); x += w + 16
    shelf(im, 982, t); line(ImageDraw.Draw(im), spec["url"], 1240, 46, white, acc, "Poppins-Bold.ttf")
    save(im, len(items) + 2)
    return files
