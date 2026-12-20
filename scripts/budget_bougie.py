"""Budget or Bougie? as a real face-off (17 Dec 2026). John: the old one (a still photo and a headline) was weak.

Two real products, each on its own card, and the story the price data tells about them:
  0.0  climax first: both on screen, "£349 APART" slams in
  1.4  the budget one: its price, and what that price means (the lowest we've tracked, or how far above its low)
  3.9  the bougie one, the same
  6.4  the gap, counted up
  8.8  the question: "which one's under your tree?", comment 1 or 2
 10.0  the branding joins the question scene, which holds to the end (John, 17 Dec: no separate end card)
Prices are read from data/models.json when it renders, so a re-run on the day shows that day's prices.

Run: python scripts/budget_bougie.py <post id> <budget slug> <bougie slug>   (mode 'bb:<post id>:<slug>:<slug>')
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_advent as AD  # noqa: E402  (snow, easing)
import agent_cine as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
DUR = 12.0
GOLD, CREAM, YELLOW = (240, 196, 70), (246, 240, 226), (255, 214, 0)
BG = (10, 34, 20)
T_A, T_B, T_GAP, T_ASK = 1.4, 3.9, 6.4, 8.8
# Inside the platforms' safe zone (20 Dec 2026): the two cards side by side across 192-888 px, wholly above 840 px
# (where the zone narrows); the words above and below them, 288-1248 px down.
CX = {0: 352, 1: 728}  # bigger cards, still inside the safe zone (192-888 px)
CY = 630
ease = AD._ease


def money(v):
    return f"£{v:,.2f}".replace(".00", "")


def facts(slug):
    m = {x["slug"]: x for x in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]}[slug]
    now = float(m["minPrice"])
    hist = [(d, float(p)) for d, p in (m.get("history") or [])]
    low_d, low = min(hist, key=lambda x: (x[1], x[0])) if hist else (None, now)
    if now <= low + 0.01:
        note = "THE LOWEST WE'VE TRACKED"
    else:
        dd = date.fromisoformat(low_d)
        note = f"WE TRACKED IT AT {money(low)} ON {dd.day} {dd.strftime('%b').upper()}"
    return {"slug": slug, "name": m["name"], "price": now, "note": note, "listing": (m.get("listingIds") or [None])[0], "model": m}


def backdrop(t):
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(0, H, 4):
        k = y / H
        d.rectangle([0, y, W, y + 4], fill=(int(10 + 14 * (1 - abs(k - 0.45) * 2)), int(34 + 30 * (1 - abs(k - 0.45) * 2)), int(20 + 14 * (1 - abs(k - 0.45) * 2)), 255))
    im.alpha_composite(C.turf_floor())  # the bottom third, outside the safe zone: the course, not an empty band
    AD._snow(im, t)
    return im


_cards = {}


def card(i, img, label, colour):
    if i not in _cards:
        cw = 320
        c = Image.new("RGBA", (cw, cw + 50), (0, 0, 0, 0))
        d = ImageDraw.Draw(c)
        d.rounded_rectangle([0, 0, cw - 1, cw - 1], 30, fill=(255, 255, 255, 255), outline=colour + (255,), width=7)
        if img is not None:
            p = ImageOps.contain(img.convert("RGB"), (cw - 50, cw - 50), Image.LANCZOS)
            c.paste(p, ((cw - p.width) // 2, (cw - p.height) // 2))
        f = C.cfont(34)
        tw = f.getlength(label)
        d.rounded_rectangle([cw / 2 - tw / 2 - 20, cw - 22, cw / 2 + tw / 2 + 20, cw + 38], 16, fill=colour + (255,))
        d.text((cw / 2 - tw / 2, cw - 18), label, font=f, fill=(16, 24, 18, 255))
        _cards[i] = c
    return _cards[i]


def place(im, c, cx, cy, scale=1.0, shade=0, angle=0.0):
    x = c if scale == 1 else c.resize((int(c.width * scale), int(c.height * scale)), Image.BILINEAR)
    if angle:
        x = x.rotate(angle, Image.BILINEAR, expand=True)
    if shade:
        x = Image.composite(Image.alpha_composite(x, Image.new("RGBA", x.size, BG + (shade,))), x, x.getchannel("A"))
    sh = Image.new("RGBA", (x.width // 4, x.height // 4), (0, 0, 0, 0))
    sh.putalpha(x.getchannel("A").resize(sh.size).point(lambda v: int(v * 0.55)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)).resize(x.size, Image.BILINEAR), (int(cx - x.width / 2 + 8), int(cy - x.height / 2 + 22)))
    im.alpha_composite(x, (int(cx - x.width / 2), int(cy - x.height / 2)))


def badge(im, n, cx, cy, k):
    if k <= 0:
        return
    r = int(62 * min(1.0, k * 1.3))
    d = ImageDraw.Draw(im)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD + (255,), outline=(16, 24, 18, 255), width=6)
    f = C.cfont(int(r * 1.3))
    d.text((cx - f.getlength(str(n)) / 2, cy - r * 0.78), str(n), font=f, fill=(16, 24, 18, 255))


def frame_at(t, A, B, cards):
    im = backdrop(t)
    gap = B["price"] - A["price"]
    gap_s = f"£{gap:,.0f}"
    # the cards: which one is in focus, and how they came in
    focus = 0 if T_A <= t < T_B else 1 if T_B <= t < T_GAP else None
    pop = [ease(t / 0.22), ease((t - 0.1) / 0.22)]
    for i in (0, 1):
        if pop[i] <= 0:
            continue
        sc = 0.7 + 0.3 * pop[i]
        shade = 0
        if focus is not None:
            k = ease(((t - (T_A if focus == 0 else T_B)) / 0.25))
            sc *= (1 + 0.08 * k) if i == focus else (1 - 0.14 * k)
            shade = 0 if i == focus else int(160 * k)
        place(im, cards[i], CX[i], CY + (8 if focus is not None and i != focus else 0), sc, shade, (-3 if i == 0 else 3) * (1 - pop[i]))
    shake = 7 if 0.25 < t < 0.45 else 0
    if t < T_A:  # the hook
        C.kinetic(im, "BUDGET", 340, 80, t, colour=CREAM)  # the hook above the cards, the gap below them
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        C.kinetic(lay, "OR BOUGIE?", 960, 110, t - 0.08, colour=YELLOW)
        C.kinetic(lay, gap_s + " APART", 1130, 120, t - 0.2, colour=GOLD)
        im.alpha_composite(lay, (int(shake), 0))
        return im
    if t < T_GAP:  # each one in turn
        F, dt = (A, t - T_A) if t < T_B else (B, t - T_B)
        C.kinetic(im, "BUDGET" if F is A else "BOUGIE", 350, 90, dt, colour=CREAM if F is A else YELLOW)
        C.kinetic_lines(im, F["name"].upper(), 925, 46, dt - 0.05, colour=CREAM)
        C.kinetic(im, money(F["price"]), 1075, 150, dt - 0.15, colour=(255, 255, 255))
        C.kinetic(im, F["note"], 1205, 32, dt - 0.45, colour=GOLD)
        return im
    if t < T_ASK:  # the gap, counted up
        dt = t - T_GAP
        C.kinetic(im, "BUDGET OR BOUGIE?", 350, 76, 1, colour=CREAM)
        C.kinetic(im, "THE GAP", 920, 64, dt, colour=CREAM)
        v = gap * ease(min(1.0, dt / 0.9))
        C.kinetic(im, f"£{v:,.2f}", 1065, 160, 1 if dt > 0.05 else dt, colour=GOLD)
        C.kinetic(im, "BOTH AT THE LOWEST UK PRICE RIGHT NOW", 1205, 30, dt - 0.9, colour=CREAM)
        return im
    dt = t - T_ASK  # the question, then the branding joins it; it holds to the end
    badge(im, 1, CX[0] - 100, CY - 150, ease(dt / 0.25))  # top corners of the cards, inside the zone
    badge(im, 2, CX[1] + 100, CY - 150, ease((dt - 0.12) / 0.25))
    C.kinetic(im, "WHICH ONE'S UNDER YOUR TREE?", 350, 60, dt, colour=YELLOW)
    C.kinetic(im, "COMMENT 1 OR 2", 935, 100, dt - 0.35, colour=GOLD)
    C.end_card(im, dt - 1.2)
    return im


def soundtrack(wav, seed):
    import wave
    import numpy as np
    import agent_audio as Au
    Au.soundtrack("headline", {"music": "christmas"}, DUR, wav, seed=seed)
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767 * 0.8

    def add(s, at, g):
        i = int(at * sr)
        s = s[:max(0, len(x) - i)]
        x[i:i + len(s)] += s * g

    for at, f in ((0.25, 660), (T_A, 523), (T_B, 784)):
        add(Au.pluck(f, 0.25), at, 0.4)
    add(Au.chime(), T_GAP + 0.9, 0.7)
    add(Au.tada(), T_ASK, 0.6)
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def main(pid, slug_a, slug_b, fetch=None, model_image=None):
    if fetch is None or model_image is None:
        from agent_content import fetch_image as fetch, model_image  # noqa: F811
    A, B = facts(slug_a), facts(slug_b)
    if A["price"] > B["price"]:
        A, B = B, A
    imgs = [fetch(model_image(F["model"])) for F in (A, B)]
    cards = [card(0, imgs[0], "1 · BUDGET", CREAM), card(1, imgs[1], "2 · BOUGIE", YELLOW)]
    out = ROOT / "social-videos" / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = out.with_name(out.stem + ".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    cover = None
    for i in range(int(DUR * FPS)):
        t = i / FPS
        im = frame_at(t, A, B, cards).convert("RGB")
        if abs(t - 1.2) < 0.5 / FPS:
            cover = im.copy()
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    wav = out.with_suffix(".wav")
    try:
        soundtrack(wav, pid)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
    except Exception as e:
        print("budget or bougie sound skipped:", e)
        silent.replace(out)
    wav.unlink(missing_ok=True)
    if cover is not None:  # the cover, and the 4:5 card cut from its middle (title, both products, the gap all inside)
        cover.save(ROOT / "social" / "thumbs" / f"{pid}.jpg", quality=92)
        cover.crop((0, 230, W, 1580)).save(ROOT / "social" / "cards" / f"{pid}.jpg", quality=92)
    print("budget or bougie:", out, A["name"], A["price"], "v", B["name"], B["price"])
    return A, B


if __name__ == "__main__":
    main(*sys.argv[1:4])
