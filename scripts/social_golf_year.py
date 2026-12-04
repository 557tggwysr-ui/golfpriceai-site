"""'Your 2026 Golf Year': an 8-card year-in-review film for Fri 4 Dec 2026 (John, 3 Dec 2026).

Rides the year-in-review season with its colours and mood only (near-black, neon purple, hot red,
lime, morphing glows): no other brand's name, logo, lettering or motifs. General golf jokes aimed at
"you", plus two real figures from our own price tracking (data/models.json), checked on the day.

  python3 scripts/social_golf_year.py            # renders the film, cover, card and thumb
"""
import json, math, random, subprocess, sys, tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_cards as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "social" / "launch"
PID = "2026-12-04-golfyear"
W, H, FPS, SECS = 1080, 1920, 30, 1.15  # each card on screen for 1.15 s
NIGHT, PUR, RED, LIME, PINK, WHT = (13, 10, 20), (150, 80, 255), (255, 58, 82), (196, 255, 62), (255, 92, 200), (255, 255, 255)
F = C.font
N_CARDS = 11
_IDX = [0]  # which card is playing (for the progress bars)


# ---------------- the real figures (recomputed from data/models.json) ----------------

def figures():
    from collections import Counter
    from datetime import date
    ms = [m for m in json.load(open(ROOT / "data" / "models.json"))["models"] if (m.get("gate") or {}).get("passes")]
    days = Counter()
    for m in ms:
        h = m.get("history") or []
        for (d0, p0), (d1, p1) in zip(h, h[1:]):
            if p1 < p0 * 0.97:
                days[date.fromisoformat(d1).weekday()] += 1
    total = sum(days.values())
    fri = round(100 * days[4] / total)
    driver = next(m for m in ms if m["slug"] == "srixon-zxi-ls-driver")
    first, now = driver["history"][0][1], driver["minPrice"]
    return {"days": [(lab, days[i]) for i, lab in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))],
            "total": total, "fri": fri, "top": max(days, key=days.get),
            "driver": {"name": driver["name"], "slug": driver["slug"], "first": first, "now": now, "since": driver["history"][0][0]}}


# ---------------- drawing ----------------

def ball(d, cx, cy, r, fill=WHT, dimple=(225, 225, 225)):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)
    rnd = random.Random(int(cx * 7 + cy))
    for _ in range(int(r * r / 900)):
        a, rr = rnd.random() * 6.283, math.sqrt(rnd.random()) * r * 0.88
        x, y, s = cx + math.cos(a) * rr, cy + math.sin(a) * rr, r * 0.045
        d.ellipse([x - s, y - s, x + s, y + s], fill=dimple)


def glow(im, blobs, t, blur=140):
    lay = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)  # drawn small and blurred, then scaled up: fast and soft
    for i, (cx, cy, rx, ry, col) in enumerate(blobs):
        cx += math.sin(t * 2.4 + i * 2) * 50; cy += math.cos(t * 2.0 + i) * 40
        dd.ellipse([(cx - rx) / 4, (cy - ry) / 4, (cx + rx) / 4, (cy + ry) / 4], fill=col + (255,))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur / 4)).resize((W, H), Image.BILINEAR))


def wobble(d, cx, cy, r, col, seed=1, t=0.0, k=7, amp=0.16):  # a solid blob that slowly changes shape
    rnd = random.Random(seed); p0, p1 = rnd.random() * 6.28 + t * 2.2, rnd.random() * 6.28 - t * 1.6
    pts = []
    for i in range(180):
        a = i / 180 * 6.2832
        rr = r * (1 + amp * math.sin(k * a / 2 + p0) + amp * 0.6 * math.sin(3 * a + p1))
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=col)


def bars(d, n, t, col=WHT):  # story progress bars: the current one fills as the card plays
    n = _IDX[0]
    w = (W - 80 - (N_CARDS - 1) * 10) / N_CARDS
    dim = tuple(int(c * 0.45) for c in col)
    for i in range(N_CARDS):
        x = 40 + i * (w + 10)
        d.rounded_rectangle([x, 40, x + w, 48], 4, fill=dim)
        f = 1 if i < n else (t if i == n else 0)
        if f > 0:
            d.rounded_rectangle([x, 40, x + max(8, w * f), 48], 4, fill=col)


def wrap(d, text, font, maxw):
    out, line = [], ""
    for w_ in text.split():
        t_ = (line + " " + w_).strip()
        if d.textlength(t_, font=font) > maxw and line:
            out.append(line); line = w_
        else:
            line = t_
    return out + [line]


def text_block(d, x, y, text, font, fill, maxw, gap=1.2):
    for ln in wrap(d, text, font, maxw):
        d.text((x, y), ln, font=font, fill=fill); y += font.size * gap
    return y


def mark(im, dark=True):
    if dark:
        C.wordmark(im, x=60, y=H - 70, size=40); return
    d = ImageDraw.Draw(im); x = 60  # one-colour wordmark for the bright cards
    for t_ in ("Golf", "Price", " AI"):
        d.text((x, H - 70), t_, font=F("brand", 40), fill=NIGHT, anchor="ls"); x += d.textlength(t_, font=F("brand", 40))


def label(d, text, col):
    d.text((60, 190), text, font=F("body", 54), fill=col)


# ---------------- the eight cards (t: 0..1 through the card) ----------------

def card1(t, fg):
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(300, 500, 420, 380, PUR), (860, 1100, 380, 420, RED), (400, 1600, 360, 260, LIME)], t)
    d = ImageDraw.Draw(im)
    wobble(d, 760, 520, 250, LIME, seed=3, t=t); ball(d, 760, 520, 150)
    bars(d, 0, t)
    d.text((60, 150), "GOLFPRICE AI PRESENTS", font=F("body", 34), fill=LIME)
    y = 860
    for txt, c in (("YOUR", WHT), ("2026", LIME), ("GOLF YEAR", WHT)):
        d.text((60, y), txt, font=F("display", 190), fill=c); y += 200
    d.text((60, 1560), "Let's see how it went...", font=F("body", 50), fill=WHT)
    mark(im); return im


def card2(t, fg):
    im = Image.new("RGBA", (W, H), PUR)
    glow(im, [(900, 300, 380, 300, PINK), (200, 1500, 420, 380, (90, 30, 200))], t, 160)
    d = ImageDraw.Draw(im)
    wobble(d, 860, 1080, 330, RED, seed=7, t=t, amp=0.2)
    bars(d, 1, t); label(d, "Your top club", WHT)
    d.text((60, 280), "THE", font=F("display", 170), fill=WHT); d.text((60, 440), "DRIVER", font=F("display", 300), fill=LIME)
    d.rounded_rectangle([60, 1240, W - 60, 1640], 36, fill=NIGHT)
    d.text((110, 1290), "Fairways hit with it", font=F("body", 44), fill=(200, 190, 230))
    d.text((110, 1350), "We don't talk", font=F("display", 105), fill=WHT); d.text((110, 1475), "about that.", font=F("display", 105), fill=LIME)
    mark(im); return im


def card3(t, fg):
    im = Image.new("RGBA", (W, H), RED)
    glow(im, [(200, 400, 380, 340, PINK), (900, 1500, 420, 380, (190, 20, 60))], t, 150)
    d = ImageDraw.Draw(im)
    wobble(d, 900, 1450, 290, NIGHT, seed=13, t=t, amp=0.18)
    bars(d, 2, t); label(d, "Your most played excuse", WHT)
    y = 300
    for txt in ("“THE", "GREENS", "WERE", "SLOW”"):
        d.text((60, y), txt, font=F("display", 210), fill=WHT if txt != "SLOW”" else NIGHT); y += 215
    d.text((60, 1240), "Played: every round.", font=F("body", 56), fill=WHT)
    d.text((60, 1320), "Runner-up: “I've just changed my grip”", font=F("body", 42), fill=(255, 220, 228))
    mark(im); return im


def card4(t, fg):
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(900, 400, 400, 340, LIME), (200, 1300, 380, 420, PUR)], t, 160)
    d = ImageDraw.Draw(im)
    bars(d, 3, t); label(d, "Your top genre", LIME)
    d.text((60, 270), "THE", font=F("display", 170), fill=WHT); d.text((60, 430), "FADE", font=F("display", 340), fill=LIME)
    d.text((60, 860), "(that was meant to be a draw)", font=F("body", 54), fill=WHT)
    # the ball flight: aimed left, peeling away right, drawn in as the card plays
    p = min(1, t * 1.6); pts = []
    for i in range(int(60 * p) + 1):
        u = i / 60
        pts.append((300 + 520 * u ** 2.2 - 120 * u, 1680 - 620 * u))
    if len(pts) > 1:
        d.line(pts, fill=LIME, width=14, joint="curve")
    ball(d, 300, 1700, 34)
    if pts: ball(d, pts[-1][0], pts[-1][1], 26)
    d.line([(560, 1080), (560, 920)], fill=WHT, width=8); d.polygon([(564, 920), (650, 950), (564, 980)], fill=RED)
    mark(im); return im


def card5(t, fg):
    im = Image.new("RGBA", (W, H), LIME); d = ImageDraw.Draw(im)
    wobble(d, 1060, 120, 170, PUR, seed=11, t=t, amp=0.22)
    bars(d, 4, t, col=NIGHT); label(d, "Your best day for deals", NIGHT)
    d.text((60, 270), "FRIDAY", font=F("display", 330), fill=NIGHT)
    text_block(d, 60, 720, f"{fg['fri']}% of the UK golf price drops we tracked landed on a Friday.", F("body", 58), NIGHT, W - 120)
    top, base, bw = 1060, 1600, (W - 120) / 7
    hi = max(v for _, v in fg["days"]); grow = min(1, t * 2.2)
    for i, (lab, v) in enumerate(fg["days"]):
        h = max(8, v / hi * (base - top) * grow); x = 60 + i * bw
        d.rounded_rectangle([x + 14, base - h, x + bw - 14, base], 14, fill=PUR if lab == "Fri" else NIGHT)
        d.text((x + bw / 2, base + 40), lab, font=F("body", 38), fill=NIGHT, anchor="mm")
    d.text((60, 1700), f"{fg['total']:,} price drops of 3% or more, multiple UK retailers, since August", font=F("body", 30), fill=(40, 60, 10))
    mark(im, dark=False); return im


def card6(t, fg):
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(800, 500, 420, 380, RED), (250, 1400, 400, 380, PUR)], t, 150)
    d = ImageDraw.Draw(im)
    bars(d, 5, t); label(d, "Biggest price drop we tracked", PINK)
    dr = fg["driver"]; pct = round(100 * (1 - dr["now"] / dr["first"]))
    y = 280
    for txt, c in (("SRIXON", WHT), ("ZXi LS", WHT), ("DRIVER", LIME)):
        d.text((60, y), txt, font=F("display", 190), fill=c); y += 195
    d.rounded_rectangle([60, 940, W - 60, 1500], 36, fill=(30, 22, 46))
    d.text((110, 985), "First tracked in August", font=F("body", 44), fill=(200, 190, 230))
    d.text((110, 1040), C.money(dr["first"]), font=F("display", 130), fill=WHT)
    d.text((110, 1235), "Lowest UK price now", font=F("body", 44), fill=(200, 190, 230))
    d.text((110, 1290), C.money(dr["now"]), font=F("display", 130), fill=LIME)
    wobble(d, 820, 1220, 130, RED, seed=17, t=t, amp=0.14)
    d.text((820, 1220), f"-{pct}%", font=F("display", 96), fill=WHT, anchor="mm")
    d.text((60, 1560), "Same driver. Half the price.", font=F("body", 54), fill=WHT)
    mark(im); return im


def card7(t, fg):
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(200, 300, 380, 300, RED), (900, 900, 360, 420, PUR), (540, 1600, 520, 260, PINK)], t, 150)
    d = ImageDraw.Draw(im)
    bars(d, 6, t); label(d, "Your golf personality", LIME)
    y = 270
    for txt, c in (("THE", WHT), ("OPTIMISTIC", LIME), ("THREE-", WHT), ("PUTTER", WHT)):
        d.text((60, y), txt, font=F("display", 170), fill=c); y += 175
    for i, txt in enumerate(("Believes every putt is going in", "Blames the greens", "Back next Saturday anyway")):
        if t * 3.5 > i * 0.8:
            d.text((60, 1020 + i * 80), "✓  " + txt, font=F("body", 46), fill=WHT)
    wobble(d, 540, 1580, 250, (30, 22, 46), seed=5, t=t, amp=0.12)
    for (x, y_) in ((380, 1630), (540, 1590), (690, 1550)):
        ball(d, x, y_, 44)
    d.ellipse([740, 1520, 820, 1556], fill=(0, 0, 0)); d.line([(780, 1538), (780, 1360)], fill=WHT, width=8)
    d.polygon([(784, 1360), (880, 1392), (784, 1424)], fill=RED)
    d.text((540, 1730), "1, 2, 3...", font=F("display", 60), fill=WHT, anchor="mm")
    mark(im); return im


def card8(t, fg):
    im = Image.new("RGBA", (W, H), PUR)
    glow(im, [(540, 700, 520, 460, PINK), (300, 1500, 400, 340, LIME), (900, 1500, 360, 300, RED)], t, 170)
    d = ImageDraw.Draw(im)
    bars(d, 7, t)
    d.text((60, 190), "Here's to next year", font=F("body", 54), fill=WHT)
    y = 300
    for txt, c in (("MAKE", WHT), ("2027", LIME), ("YOUR YEAR", WHT)):
        d.text((60, y), txt, font=F("display", 210), fill=c); y += 215
    d.text((60, 990), "(the prices bit, at least)", font=F("body", 50), fill=WHT)
    d.rounded_rectangle([60, 1160, W - 60, 1560], 40, fill=NIGHT)
    d.text((540, 1260), "golfpriceai.com", font=F("brand", 76), fill=LIME, anchor="mm")
    for i, txt in enumerate(("Compare UK golf prices", "Price alerts · free daily golf games")):
        d.text((540, 1380 + i * 70), txt, font=F("body", 44), fill=WHT, anchor="mm")
    mark(im); return im


def card_age(t, fg):  # the season's "how old is your taste" card, golf style
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(820, 420, 420, 360, PINK), (240, 1500, 420, 380, PUR)], t, 150)
    d = ImageDraw.Draw(im)
    bars(d, 0, t); label(d, "Your golf age", PINK)
    n = int(74 * min(1, t * 2.2)) if t < 0.46 else 74  # counts up, then lands
    d.text((40, 230), str(n), font=F("display", 620), fill=LIME)
    y = 1000
    for txt in ("You play like you've been a member since 1987.", "Pencil behind the ear. Bacon roll at the turn.", "Still on the same putter."):
        y = text_block(d, 60, y, txt, F("body", 54), WHT, W - 120) + 24
    mark(im); return im


def card_top5(t, fg):  # the classic numbered top-five list
    im = Image.new("RGBA", (W, H), RED)
    glow(im, [(200, 400, 380, 340, PINK), (900, 1500, 420, 380, (190, 20, 60))], t, 150)
    d = ImageDraw.Draw(im)
    bars(d, 0, t); label(d, "Your top 5 excuses", WHT)
    items = ("The greens were slow", "I've just changed my grip", "The wind", "New shoes", "A seagull took it")
    for i, txt in enumerate(items):
        if t * 5.5 < i * 0.9:
            break
        y = 330 + i * 250
        d.text((60, y), str(i + 1), font=F("display", 200), fill=NIGHT if i else LIME)
        text_block(d, 220, y + 45, txt, F("display", 92 if i == 0 else 80), WHT, W - 280, 1.0)
    mark(im); return im


def card_place(t, fg):  # where you spent your golf year
    im = Image.new("RGBA", (W, H), PUR)
    glow(im, [(860, 360, 400, 320, PINK), (200, 1500, 420, 380, (90, 30, 200))], t, 160)
    d = ImageDraw.Draw(im)
    wobble(d, 840, 1420, 300, LIME, seed=21, t=t, amp=0.2)
    bars(d, 0, t); label(d, "Your golf place", WHT)
    y = 300
    for txt, c in (("THE CAR", WHT), ("PARK", LIME)):
        d.text((60, y), txt, font=F("display", 260), fill=c); y += 270
    for i, txt in enumerate(("Sitting on the boot.", "Changing your shoes.", "Saying \u201cjust nine today\u201d.")):
        d.text((60, 900 + i * 82), txt, font=F("body", 56), fill=WHT)
    mark(im); return im


def card_twin(t, fg):  # the "somewhere out there is someone just like you" finale, golf style
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(270, 700, 360, 360, PUR), (810, 700, 360, 360, RED), (540, 1550, 520, 260, LIME)], t, 140)
    d = ImageDraw.Draw(im)
    bars(d, 0, t); label(d, "Your golf twin", LIME)
    a = min(1, t * 2.0)  # two balls roll together and meet
    for side in (-1, 1):
        x = 540 + side * (380 - 230 * a)
        ball(d, x, 560, 120)
    if t > 0.45:
        d.text((540, 790), "is in Sweden.", font=F("display", 150), fill=WHT, anchor="mm")
    if t > 0.6:
        y = 950
        for txt in ("They also blame the greens.", "They also three-putt from six feet.", "They also say \u201cone more bucket\u201d."):
            d.text((540, y), txt, font=F("body", 52), fill=WHT, anchor="mm"); y += 84
    if t > 0.78:
        d.text((540, 1330), "You'll never meet.", font=F("display", 96), fill=LIME, anchor="mm")
        d.text((540, 1440), "You'd only argue about the gimmes.", font=F("body", 50), fill=WHT, anchor="mm")
    mark(im); return im


def card_replay(t, fg):  # replaces the price-drop card (the Editor, 4 Dec: the before/after wasn't like-for-like)
    im = Image.new("RGBA", (W, H), NIGHT)
    glow(im, [(800, 500, 420, 380, RED), (250, 1400, 400, 380, PUR)], t, 150)
    d = ImageDraw.Draw(im)
    bars(d, 0, t); label(d, "Your most replayed moment", PINK)
    y = 290
    for txt, c in (("ONE GOOD", WHT), ("DRIVE.", LIME)):
        d.text((60, y), txt, font=F("display", 250), fill=c); y += 260
    lines = ("June. The 4th hole. Nobody was watching.", "You've told the story at every 19th hole since.", "It gets longer every time.")
    for i, txt in enumerate(lines):
        if t * 3.2 > i * 0.75:
            y = text_block(d, 60, 900 + i * 0, txt, F("body", 54), WHT, W - 120) if i == 0 else text_block(d, 60, y + 20, txt, F("body", 54), WHT if i < 2 else LIME, W - 120)
    wobble(d, 820, 1560, 220, (30, 22, 46), seed=19, t=t, amp=0.14)
    ball(d, 820, 1560, 70)
    mark(im); return im


# order (John, 3 Dec: more like the season's year-in-review, ending on your golf twin)
CARDS = (card1, card_age, card2, card_top5, card4, card_place, card5, card_replay, card7, card_twin, card8)
DUR = (1.7, 2.0, 1.8, 2.8, 2.0, 2.0, 2.3, 2.2, 2.3, 3.4, 2.4)  # seconds each (John, 3 Dec: a little longer to read); lists and the twin longest


def ease(x):
    return 1 - (1 - x) ** 3


def frame(k, fg):
    sec, n = k / FPS, 0
    while n < N_CARDS - 1 and sec >= DUR[n]:
        sec -= DUR[n]; n += 1
    t = min(1, sec / DUR[n]); _IDX[0] = n
    im = CARDS[n](t, fg).convert("RGB")
    z = 1.06 - 0.06 * ease(min(1, t * 3.2))  # a quick punch-in on each reveal
    if z > 1.0005:
        w2, h2 = int(W / z), int(H / z)
        im = im.crop(((W - w2) // 2, (H - h2) // 2, (W + w2) // 2, (H + h2) // 2)).resize((W, H), Image.BILINEAR)
    return im


def main():
    fg = figures()
    print(json.dumps({k: v for k, v in fg.items() if k != "days"}))
    if fg["top"] != 4:
        sys.exit("Friday is no longer the top day for drops: rewrite card 5 before posting")
    OUT.mkdir(parents=True, exist_ok=True)
    n = int(sum(DUR) * FPS)
    dur = n / FPS
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(n):
            frame(k, fg).save(f"{tmp}/f{k:04d}.jpg", quality=92)
        wav = f"{tmp}/a.wav"
        try:
            import agent_audio
            agent_audio.soundtrack("story", {}, dur, wav, seed=PID)
        except Exception as e:
            print("no soundtrack:", e); wav = None
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/f%04d.jpg"]
        if wav and Path(wav).exists():
            cmd += ["-i", wav, "-c:a", "aac", "-b:a", "160k", "-shortest"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / "golf-year-2026.mp4")]
        subprocess.run(cmd, check=True)
    _IDX[0] = 0; cover = card1(0.4, fg).convert("RGB")
    cover.save(OUT / "golf-year-2026-cover.jpg", quality=90)
    cover.save(ROOT / "social" / "thumbs" / f"{PID}.jpg", quality=90)
    cover.crop((0, 300, W, 1650)).save(ROOT / "social" / "cards" / f"{PID}.jpg", quality=90)
    for i, f in enumerate(CARDS, 1):  # stills for checking
        _IDX[0] = i - 1; f(0.99, fg).convert("RGB").save(f"/tmp/golfyear-card{i}.jpg", quality=88)
    print("done", dur)


if __name__ == "__main__":
    main()
