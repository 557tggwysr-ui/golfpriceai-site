"""The picture WhatsApp, Facebook and X show when /prices/boxing-day-sales/ is shared: today's share of golf prices
that haven't dropped, as a bar. Drawn on each price run with the same figures as the page (seasonal_pages.sale_figures)."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "cards" / "boxing-day-sales.jpg"
INK, GREEN, LGREEN, GOLD, WHITE, GREY, SAME = (20, 33, 26), (63, 174, 41), (143, 215, 126), (244, 197, 66), (255, 255, 255), (196, 208, 200), (195, 204, 197)


def draw(stay, total, parts, day):
    """parts: [(name, share 0 to 1, colour)] in bar order."""
    from PIL import Image, ImageDraw, ImageFont

    def f(name, size):
        return ImageFont.truetype(str(FONTS / name), size)

    im = Image.new("RGB", (1200, 630), INK)
    d = ImageDraw.Draw(im)
    d.text((70, 58), "THE GOLF SALES, CHECKED", font=f("Inter-SemiBold.otf", 28), fill=LGREEN)
    lf, x = f("Poppins-Bold.ttf", 32), 1130
    x -= d.textlength("GolfPrice AI", font=lf)
    for word, colour in (("Golf", WHITE), ("Price", GREEN), (" AI", WHITE)):
        d.text((x, 52), word, font=lf, fill=colour)
        x += d.textlength(word, font=lf)
    big = f("Poppins-Bold.ttf", 210)
    d.text((62, 258), f"{stay}%", font=big, fill=GOLD, anchor="lm")
    x = 62 + d.textlength(f"{stay}%", font=big) + 40
    d.text((x, 218), "of golf prices", font=f("Poppins-Bold.ttf", 62), fill=WHITE, anchor="lm")
    d.text((x, 296), "haven’t dropped", font=f("Poppins-Bold.ttf", 62), fill=WHITE, anchor="lm")
    # the bar, each part at least wide enough to see
    x0, x1, gap = 70, 1130, 6
    w = [max(p, 0.02) for _, p, _ in parts]
    room = x1 - x0 - gap * (len(parts) - 1)
    x = x0
    for (name, p, colour), share in zip(parts, w):
        end = x + room * share / sum(w)
        d.rounded_rectangle((round(x), 398, round(end), 454), radius=10, fill=colour)
        x = end + gap
    x, kf = x0, f("Inter-SemiBold.otf", 30)
    for name, p, colour in parts:
        d.rounded_rectangle((round(x), 485, round(x) + 24, 509), radius=6, fill=colour)
        label = f"{round(p * 100)}% {name}"
        d.text((x + 36, 497), label, font=kf, fill=WHITE, anchor="lm")
        x += 36 + d.textlength(label, font=kf) + 54
    d.text((70, 566), f"{total:,} models against early December. Checked {day}.", font=f("Inter-Regular.otf", 27), fill=GREY, anchor="lm")
    return im


def build(fig, today):
    """Returns the picture's address, or None (the page then keeps its usual photo)."""
    total = sum(len(v) for v in fig.values())
    if total < 1000:
        return None
    stay = int((len(fig["same"]) + len(fig["dearer"])) / total * 100)
    parts = [("same price", len(fig["same"]) / total, SAME), ("cheaper", len(fig["cheaper"]) / total, GREEN), ("dearer", len(fig["dearer"]) / total, (224, 138, 43))]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    draw(stay, total, parts, f"{today.day} {today:%B %Y}").save(OUT, quality=88)
    # a new address whenever the picture changes, so apps that keep old previews fetch the new one
    return f"/assets/cards/{OUT.name}?v={hashlib.md5(OUT.read_bytes()).hexdigest()[:10]}"
