"""Price-story films: a real product's tracked price, drawn as it happened (17 Dec 2026, John: "make sure these
filler videos and posts are to a better quality standard").

  drop   one product's drop told by its own history: "£200 CHEAPER", the line held at £1,299 for months, then
         falls; "THE LOWEST IN 112 DAYS"; the price; the branding on the last scene.
  check  "How we check a real deal": we ignore "was" prices, check every UK price every 6 hours, and judge
         today's price against the product's own history (a real product, its real line and verdict).

Every figure is read from data/models.json when it renders.
Run: python scripts/price_story.py <post id> <drop|check> [slug]
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_advent as AD  # noqa: E402  (easing)
import agent_cine as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
GOLD, CREAM, NEON, RED = (240, 196, 70), (246, 240, 226), (120, 230, 120), (235, 90, 80)
BG = (10, 34, 20)
ease = AD._ease


def money(v):
    return f"£{v:,.2f}".replace(".00", "")


def models():
    return {x["slug"]: x for x in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]}


def series(m):
    """The tracked price as steps, up to today."""
    pts = [(date.fromisoformat(d), float(p)) for d, p in (m.get("history") or [])]
    today = date.today()
    if pts and pts[-1][0] < today:
        pts.append((today, float(m["minPrice"])))
    return pts


def usual(m):
    """The price it sat at for longest above today's: what "cheaper" is measured from. The highest ever isn't honest when it only
    lasted days (29 Dec 2026: a fairway wood tracked at £349 for 5 days, then £229 for 4 months, would have said "£220 cheaper")."""
    pts, now, held = series(m), float(m["minPrice"]), {}
    for (d, p), (e, _) in zip(pts, pts[1:]):
        if p > now:
            held[p] = held.get(p, 0) + (e - d).days
    return max(held, key=lambda p: (held[p], -p)) if held else now


def pick_check(ms):
    """For the explainer: a well-known kind of product at a genuine low, with a long history and a clear drop."""
    best = None
    for m in ms.values():
        h = series(m)
        if (m.get("verdict") or {}).get("label") != "good" or len(h) < 3 or m.get("preowned") or m.get("group") not in ("club", "set", "trolley", "tech"):
            continue
        days = (h[-1][0] - h[0][0]).days
        hi, now = max(p for _, p in h), float(m["minPrice"])
        drop = (hi - now) / hi
        # a drop over 45%, or one shop only, is usually a listing filed under the wrong model (a single iron under a set)
        if days < 90 or not 60 <= now <= 600 or not 0.12 <= drop <= 0.45 or (m.get("listingCount") or 0) < 2 or "single" in m["slug"]:
            continue
        score = drop + days / 1000
        if best is None or score > best[0]:
            best = (score, m)
    return best[1] if best else None


def backdrop():
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(0, H, 4):
        k = 1 - abs(y / H - 0.45) * 2
        d.rectangle([0, y, W, y + 4], fill=(int(10 + 12 * k), int(34 + 26 * k), int(20 + 12 * k), 255))
    im.alpha_composite(C.turf_floor())  # the bottom third, outside the safe zone: the course, not an empty band
    return im


def product_card(img, size=420):
    c = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(c).rounded_rectangle([0, 0, size - 1, size - 1], 36, fill=(255, 255, 255, 255), outline=GOLD + (255,), width=8)
    if img is not None:
        p = ImageOps.contain(img.convert("RGB"), (size - 60, size - 60), Image.LANCZOS)
        c.paste(p, ((size - p.width) // 2, (size - p.height) // 2))
    return c


def place(im, c, cx, cy, k):
    if k <= 0:
        return
    s = 0.75 + 0.25 * k
    x = c.resize((int(c.width * s), int(c.height * s)), Image.BILINEAR)
    x.putalpha(x.getchannel("A").point(lambda v: int(v * min(1.0, k * 1.5))))
    sh = Image.new("RGBA", (x.width // 4, x.height // 4), (0, 0, 0, 0))
    sh.putalpha(x.getchannel("A").resize(sh.size).point(lambda v: int(v * 0.5)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)).resize(x.size, Image.BILINEAR), (int(cx - x.width / 2 + 8), int(cy - x.height / 2 + 20)))
    im.alpha_composite(x, (int(cx - x.width / 2), int(cy - x.height / 2)))


class Chart:
    """The price line in a white panel: drawn left to right as k goes 0 to 1, with the price riding the pen."""
    def __init__(self, pts, box=(70, 980, W - 70, 1560)):
        self.pts, self.box = pts, box
        lo, hi = min(p for _, p in pts), max(p for _, p in pts)
        pad = max(10.0, (hi - lo) * 0.25)
        self.lo, self.hi = lo - pad, hi + pad
        self.d0, self.d1 = pts[0][0], pts[-1][0]

    def xy(self, d, p):
        x0, y0, x1, y1 = self.box
        span = max(1, (self.d1 - self.d0).days)
        return (x0 + 60 + (x1 - x0 - 120) * (d - self.d0).days / span,
                y1 - 70 - (y1 - y0 - 170) * (p - self.lo) / (self.hi - self.lo))

    def draw(self, im, k, colour=NEON, mark_low=False):
        x0, y0, x1, y1 = self.box
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([x0, y0, x1, y1], 34, fill=(255, 255, 255, 245))
        f = C.cfont(30, body=True)
        for txt, xx, anchor in ((self.d0.strftime("%-d %b"), x0 + 60, 0), ("TODAY", x1 - 60, 1)):
            d.text((xx - f.getlength(txt) * anchor, y1 - 52), txt, font=f, fill=(90, 100, 94, 255))
        # the steps as a path, cut off at k of the way along in time
        path = []
        for i, (dd, p) in enumerate(self.pts):
            if i:
                path.append(self.xy(dd, self.pts[i - 1][1]))
            path.append(self.xy(dd, p))
        cut = x0 + 60 + (x1 - x0 - 120) * k
        shown = []
        for a, b in zip(path, path[1:]):
            if a[0] > cut:
                break
            if b[0] > cut:
                b = (cut, a[1])
            shown += [a, b]
        if len(shown) >= 2:
            d.line(shown, fill=(22, 120, 60, 255), width=10, joint="curve")
            px, py = shown[-1]
            d.ellipse([px - 16, py - 16, px + 16, py + 16], fill=colour + (255,), outline=(16, 60, 30, 255), width=5)
            price = next(p for dd, p in reversed(self.pts) if self.xy(dd, p)[0] <= px + 0.5)
            ft = C.cfont(54)
            txt = money(price)
            tx = min(max(px - ft.getlength(txt) / 2, x0 + 20), x1 - 20 - ft.getlength(txt))
            d.text((tx, py - 92), txt, font=ft, fill=(16, 40, 24, 255))
        return shown[-1] if shown else None


def soundtrack(wav, dur, seed=None, cues=None):
    """The funky Build Your Bag track (John, 17 Dec: "the same music you used on the Build Your Bag film"), from its
    start so the beats line up with b(k), faded out over the last half second."""
    track = ROOT / "assets" / "social" / "music" / "bag-funk.m4a"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(track), "-t", f"{dur:.2f}", "-af", f"afade=t=out:st={dur - 0.5:.2f}:d=0.5",
                    "-ac", "2", "-ar", "44100", str(wav)], check=True)


# ---------------------------------------------------------------- the two films
BEAT0, BEAT = 0.58, 60 / 112.5  # the Build Your Bag track (assets/social/music/bag-funk.m4a): ~112 BPM, first beat 0.58 s


def b(k):
    """The time of beat k: every change lands on one (John, 17 Dec: "quick and to the beat")."""
    return BEAT0 + BEAT * k


# Layout (20 Dec 2026): every word, price and product sits in the platforms' safe zone, 288-1248 px down, 192-888 px
# across centred (300-780 px below 840 px down, TikTok's button rail). The chart lives in the narrow lower part.
CHART_BOX = (C.SAFE_X0 + 180, 820, C.SAFE_X1_LOW, 1240)


def drop_frames(m, img):
    pts = series(m)
    now, hi = float(m["minPrice"]), usual(m)
    fall = hi - now
    days = (pts[-1][0] - pts[0][0]).days
    low_all = now <= min(p for _, p in pts) + 0.01
    chart, card, small = Chart(pts, box=CHART_BOX), product_card(img, 340), product_card(img, 205)
    mid = product_card(img, 320)  # while the line runs: a touch smaller, so the loop line above it is clear of the card
    # the drop lands on beat 7: the line runs the long months at the old price over beats 2-7, then falls
    last_move = max((d for (d, p), (_, q) in zip(pts[1:], pts) if p != q), default=pts[-1][0])
    kd = (last_move - chart.d0).days / max(1, (chart.d1 - chart.d0).days)
    bg = backdrop()

    def pen(t):
        if t <= b(2):
            return 0.0
        if t <= b(7):
            return kd * (t - b(2)) / (b(7) - b(2))
        return min(1.0, kd + (1 - kd) * (t - b(7)) / (b(8) - b(7)))

    def at(t):
        im = bg.copy()
        C.kinetic(im, f"{money(fall)} CHEAPER", 360, 116 if t < b(2) else 84, t + 0.3 if t < b(2) else 1, colour=GOLD)  # words from the first frame
        if t < b(2):
            place(im, card, W / 2, 640, ease(t / 0.2))
            C.kinetic_lines(im, m["name"].upper(), 900, 50, t - b(1), colour=CREAM)
            return im
        if t < b(8):  # the product while the line runs
            place(im, mid, W / 2, 645, 1.0)
            # open loops (John, 20 Dec 2026): each line answers the last and opens the next, so there's no moment to leave
            if t < b(5):
                C.kinetic(im, "BUT IS IT A REAL DEAL?", 445, 42, t - b(3), colour=NEON)
            elif t < b(6.5):
                C.kinetic(im, f"WE TRACKED IT FOR {days} DAYS...", 445, 38, t - b(5), colour=CREAM)
            else:
                C.kinetic(im, "...THEN THIS HAPPENED", 445, 42, t - b(6.5), colour=GOLD)
        else:  # the verdict takes the product's place
            stamp = f"THE LOWEST IN {days} DAYS" if low_all else f"{money(fall)} UNDER ITS USUAL PRICE"
            C.kinetic(im, stamp, 460, 50, t - b(8), colour=NEON)
            C.kinetic(im, "RIGHT NOW", 535, 42, t - b(9), colour=CREAM)
            C.kinetic(im, money(now), 630, 124, t - b(10), colour=GOLD)
        if t < b(14):
            chart.draw(im, pen(t))
        if t >= b(12):
            C.kinetic(im, "NO MADE-UP 'WAS' PRICES.", 742, 36, t - b(12), colour=CREAM)
            C.kinetic(im, "JUST ITS OWN HISTORY.", 788, 36, t - b(13), colour=CREAM)
        if t >= b(14):  # the last scene: the product and the branding together
            place(im, small, W / 2, 945, ease((t - b(14)) / 0.2))
            C.end_card(im, t - b(14))
        return im
    return at, round(b(17) + 0.1, 2), []


def check_frames(m, img):
    pts = series(m)
    days = (pts[-1][0] - pts[0][0]).days
    chart, card = Chart(pts, box=(C.SAFE_X0 + 180, 862, C.SAFE_X1_LOW, 1150)), product_card(img, 290)
    bg = backdrop()
    steps = [(b(2), "1", "WE IGNORE THE", "'WAS' PRICE"), (b(4), "2", "WE CHECK EVERY UK PRICE", "EVERY 6 HOURS"),
             (b(6), "3", "WE COMPARE TODAY'S PRICE", "WITH ITS OWN HISTORY")]

    def at(t):
        im = bg.copy()
        if t < b(2):  # the hook
            C.kinetic(im, "50% OFF.", 560, 190, t + 0.3, colour=CREAM)  # readable from the first frame
            C.kinetic(im, "OFF WHAT?", 740, 170, t - b(0), colour=GOLD)
            C.kinetic(im, "HOW WE CHECK A DEAL", 920, 60, t - b(1), colour=CREAM)
            return im
        if t < b(8):  # three rules, one every two beats, down the safe zone
            for i, (s0, n, a, bb) in enumerate(steps):
                if t < s0:
                    continue
                dt, cy = t - s0, 440 + i * 300
                on = t < s0 + 2 * BEAT
                d = ImageDraw.Draw(im)
                r, ccx = 56, C.SAFE_X0 + 70
                d.ellipse([ccx - r, cy - r, ccx + r, cy + r], fill=(GOLD if on else (60, 90, 70)) + (255,))
                f = C.cfont(74)
                d.text((ccx - f.getlength(n) / 2, cy - 52), n, font=f, fill=(16, 24, 18, 255))
                # the words: centred between the circle and the zone's right edge (narrower below 840 px)
                left, right = ccx + r + 24, (C.SAFE_X1 if cy + 90 <= C.SAFE_NARROW_Y else C.SAFE_X1_LOW)
                tcx, maxw = (left + right) / 2, right - left
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                C.kinetic(lay, a, cy - 45, 54, dt, colour=CREAM, maxw=maxw, safe=False)
                C.kinetic(lay, bb, cy + 45, 80 if on else 60, dt - 0.06, colour=GOLD if on else CREAM, maxw=maxw, safe=False)
                if i == 0 and dt > BEAT:  # the "was" price, struck out on the next beat
                    ImageDraw.Draw(lay).line([(W / 2 - maxw / 2 + 10, cy + 50), (W / 2 + maxw / 2 - 10, cy + 40)], fill=RED + (255,), width=12)
                im.alpha_composite(lay, (int(tcx - W / 2), 0))
            return im
        # the example: a real product, its real line, its verdict
        C.kinetic(im, "LIKE THIS ONE", 305, 58, t - b(8), colour=GOLD)
        if t < b(14):
            place(im, card, W / 2, 550, ease((t - b(8)) / 0.2))
            C.kinetic_lines(im, m["name"].upper(), 790, 42, t - b(9), colour=CREAM)
        if b(9) <= t < b(14):
            chart.draw(im, min(1.0, (t - b(9)) / (b(13) - b(9))))
            C.kinetic(im, f"TRACKED FOR {days} DAYS", 1222, 34, t - b(10), colour=CREAM)
        if t >= b(14):  # the verdict, then the branding joins the last scene
            place(im, card, W / 2, 550, 1.0)
            box = Image.new("RGBA", (C.SAFE_X1_LOW - C.SAFE_X0 - 180, 150), (0, 0, 0, 0))
            ImageDraw.Draw(box).rounded_rectangle([0, 0, box.width - 1, 149], 28, fill=(22, 120, 60, 240))
            im.alpha_composite(box, (C.SAFE_X0 + 180, 840))
            C.boxed(im, (C.SAFE_X0 + 180, 840, C.SAFE_X1_LOW, 990), [("GOOD TIME TO BUY", 52, (255, 255, 255), b(14)),
                                                                  ("THE VERDICT ON EVERY PRICE PAGE", 26, CREAM, b(15))], t)
        if t >= b(16):
            C.kinetic(im, "GOLFPRICEAI.COM", 1090, 80, t - b(16), colour=GOLD)
            C.kinetic(im, "FULL SWING. NOT FULL PRICE.", 1170, 34, t - b(17), colour=NEON)
        return im
    return at, round(b(19) + 0.1, 2), []


def main(pid, mode, slug=None, fetch=None, model_image=None):
    if fetch is None or model_image is None:
        from agent_content import fetch_image as fetch, model_image  # noqa: F811
    ms = models()
    m = ms[slug] if slug else pick_check(ms)
    if m is None:
        raise SystemExit("price story: no product fits")
    img = fetch(model_image(m))
    at, dur, cues = (drop_frames if mode == "drop" else check_frames)(m, img)
    out = ROOT / "social-videos" / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = out.with_name(out.stem + ".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    cover_t = b(11) if mode == "drop" else round((b(2) - 0.1) * FPS) / FPS  # check: the question itself
    cover = None
    for i in range(int(dur * FPS)):
        t = i / FPS
        im = at(t).convert("RGB")
        if cover is None and t >= cover_t - 0.001:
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
        print("price story sound skipped:", e)
        silent.replace(out)
    wav.unlink(missing_ok=True)
    if cover is not None:
        cover.save(ROOT / "social" / "thumbs" / f"{pid}.jpg", quality=92)
        cover.crop((0, 230 if mode == "drop" else 300, W, (230 if mode == "drop" else 300) + 1350)).save(ROOT / "social" / "cards" / f"{pid}.jpg", quality=92)
    pts = series(m)
    print("price story:", pid, mode, m["name"])
    return {"slug": m["slug"], "name": m["name"], "price": float(m["minPrice"]), "high": usual(m) if mode == "drop" else max(p for _, p in pts),
            "days": (pts[-1][0] - pts[0][0]).days, "low": float(m["minPrice"]) <= min(p for _, p in pts) + 0.01, "verdict": (m.get("verdict") or {}).get("text", "")}


if __name__ == "__main__":
    main(*sys.argv[1:4])
