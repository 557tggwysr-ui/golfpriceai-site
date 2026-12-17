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


def soundtrack(wav, dur, seed, cues):
    import wave
    import numpy as np
    import agent_audio as Au
    Au.soundtrack("headline", {"music": "upbeat"}, dur, wav, seed=seed)
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767 * 0.8
    for at, kind in cues:
        s = {"pluck": Au.pluck(660, 0.25), "chime": Au.chime(), "tada": Au.tada()}[kind]
        i = int(at * sr)
        s = s[:max(0, len(x) - i)]
        x[i:i + len(s)] += s * (0.45 if kind == "pluck" else 0.7)
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- the two films
def drop_frames(m, img):
    pts = series(m)
    now, hi = float(m["minPrice"]), max(p for _, p in pts)
    fall = hi - now
    days = (pts[-1][0] - pts[0][0]).days
    low_all = now <= min(p for _, p in pts) + 0.01
    chart, card = Chart(pts, box=(70, 940, W - 70, 1500)), product_card(img, 400)
    bg = backdrop()

    def at(t):
        im = bg.copy()
        place(im, card, W / 2, 620, ease((t - 0.05) / 0.3))
        if t < 1.5:
            C.kinetic(im, f"{money(fall)} CHEAPER", 230, 130, t - 0.15, colour=GOLD)
            C.kinetic_lines(im, m["name"].upper(), 1000, 54, t - 0.4, colour=CREAM, maxw=W - 120)
            return im
        C.kinetic(im, f"{money(fall)} CHEAPER", 230, 90, 1, colour=GOLD)
        if t < 9.0:
            C.kinetic(im, "WE TRACKED IT FOR", 1580, 44, t - 1.6, colour=CREAM)
            C.kinetic(im, f"{days} DAYS", 1660, 74, t - 1.75, colour=GOLD)
        k = min(1.0, max(0.0, (t - 1.6) / 4.4))  # steady, so the long months at the old price are felt
        chart.draw(im, k)
        if t >= 6.2:
            dt = t - 6.2
            stamp = f"THE LOWEST IN {days} DAYS" if low_all else f"{money(fall)} UNDER ITS HIGH"
            C.kinetic(im, stamp, 1020, 64, dt, colour=(16, 40, 24))
            if t < 9.0:
                C.kinetic(im, "RIGHT NOW", 1180, 56, dt - 0.2, colour=(16, 40, 24))
                C.kinetic(im, money(now), 1320, 150, dt - 0.3, colour=(22, 120, 60))
            else:
                C.kinetic(im, "NO MADE-UP 'WAS' PRICES.", 1200, 50, t - 9.0, colour=(16, 40, 24))
                C.kinetic(im, "JUST ITS OWN HISTORY.", 1280, 50, t - 9.15, colour=(16, 40, 24))
                C.end_card(im, t - 9.6)
        return im
    return at, 12.0, [(0.15, "pluck"), (1.5, "pluck"), (6.2, "tada"), (9.0, "chime")]


def check_frames(m, img):
    pts = series(m)
    days = (pts[-1][0] - pts[0][0]).days
    chart, card = Chart(pts, box=(70, 900, W - 70, 1400)), product_card(img, 360)
    bg = backdrop()
    steps = [(1.6, "1", "WE IGNORE THE", "'WAS' PRICE"), (3.6, "2", "WE CHECK EVERY UK PRICE", "EVERY 6 HOURS"),
             (5.6, "3", "WE COMPARE TODAY'S PRICE", "WITH ITS OWN HISTORY")]

    def at(t):
        im = bg.copy()
        if t < 1.6:  # the hook
            C.kinetic(im, "IS IT REALLY", 700, 140, t, colour=CREAM)
            C.kinetic(im, "A DEAL?", 860, 190, t - 0.12, colour=GOLD)
            C.kinetic(im, "HOW WE CHECK", 1080, 64, t - 0.5, colour=CREAM)
            return im
        if t < 7.6:  # three rules, one at a time, each slamming in
            for i, (s, n, a, b) in enumerate(steps):
                if t < s:
                    continue
                dt, cy = t - s, 420 + i * 420
                on = t < s + 2.0
                d = ImageDraw.Draw(im)
                r = 64
                d.ellipse([110 - r, cy - r, 110 + r, cy + r], fill=(GOLD if on else (60, 90, 70)) + (255,))
                f = C.cfont(84)
                d.text((110 - f.getlength(n) / 2, cy - 60), n, font=f, fill=(16, 24, 18, 255))
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                C.kinetic(lay, a, cy - 45, 60, dt, colour=CREAM, maxw=W - 300)
                C.kinetic(lay, b, cy + 45, 88 if on else 66, dt - 0.1, colour=GOLD if on else CREAM, maxw=W - 300)
                if i == 0 and dt > 0.5:  # the "was" price, struck out
                    ImageDraw.Draw(lay).line([(330, cy + 50), (850, cy + 40)], fill=RED + (255,), width=12)
                im.alpha_composite(lay, (90, 0))
            return im
        # the example: a real product, its real line, its verdict
        dt = t - 7.6
        place(im, card, W / 2, 560, ease(dt / 0.3))
        C.kinetic(im, "LIKE THIS ONE", 250, 80, dt, colour=GOLD)
        C.kinetic_lines(im, m["name"].upper(), 840, 48, dt - 0.2, colour=CREAM, maxw=W - 120)
        k = ease(min(1.0, (t - 8.2) / 3.0))
        if t >= 8.2:
            chart.draw(im, k)
            C.kinetic(im, f"TRACKED FOR {days} DAYS", 1450, 46, t - 8.4, colour=CREAM)
        if t >= 11.4:
            dd = t - 11.4
            box = Image.new("RGBA", (W - 140, 150), (0, 0, 0, 0))
            ImageDraw.Draw(box).rounded_rectangle([0, 0, W - 141, 149], 28, fill=(22, 120, 60, 240))
            im.alpha_composite(box, (70, 1500))
            C.kinetic(im, "GOOD TIME TO BUY", 1545, 60, dd, colour=(255, 255, 255))
            C.kinetic(im, "THE VERDICT ON EVERY PRICE PAGE", 1610, 34, dd - 0.2, colour=CREAM, maxw=W - 180)
        if t >= 13.0:  # the branding joins the last scene
            C.kinetic(im, "GOLFPRICEAI.COM", 1760, 92, t - 13.0, colour=GOLD)
            C.kinetic(im, "FULL SWING. NOT FULL PRICE.", 1845, 36, t - 13.3, colour=NEON)
        return im
    return at, 16.0, [(1.6, "pluck"), (3.6, "pluck"), (5.6, "pluck"), (7.6, "chime"), (11.4, "tada")]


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
    cover_t = 7.0 if mode == "drop" else 12.0
    cover = None
    for i in range(int(dur * FPS)):
        t = i / FPS
        im = at(t).convert("RGB")
        if abs(t - cover_t) < 0.5 / FPS:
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
    return {"slug": m["slug"], "name": m["name"], "price": float(m["minPrice"]), "high": max(p for _, p in pts),
            "days": (pts[-1][0] - pts[0][0]).days, "low": float(m["minPrice"]) <= min(p for _, p in pts) + 0.01, "verdict": (m.get("verdict") or {}).get("text", "")}


if __name__ == "__main__":
    main(*sys.argv[1:4])
