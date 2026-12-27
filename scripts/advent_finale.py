"""Door 25: the Golf Advent Calendar's Christmas Day finale (16 Dec 2026).

John (13 Dec): "a big Christmas Day reveal to finish the advent series"; (16 Dec) "use the 25th to showcase all the
deals in the advent series ... an impactful visual summary of the series". So Door 25 opens on every door's deal.

  0.0  climax first: the golden Door 25, light leaking round its edges, "THERE'S ONE MORE DOOR"
  0.9  it swings open on gold light: "EVERY DEAL. ONE DOOR."
  3.0  the rundown: all 24 doors' products slam in, each on top of the last, slow then a rush, each with its price
 12.6  the whole series on one screen: 24 tiles (product, price) wave in; "24 DOORS. 24 LOWEST PRICES."
 18.2  Merry Christmas, golfpriceai.com/advent
Prices are each door's price on the day it opened (the lowest we'd tracked then), and the film says so.

Everything that matters sits inside 288-1248 down and 120-888 across, clear of Instagram's and TikTok's own buttons
(re-laid out 25 Dec 2026 after the Editor held it).

Run: python scripts/advent_finale.py [out.mp4]   (default social-videos/2026-12-25-door25.mp4, plus its cover)
Product photos are fetched from the doors' image URLs, so it runs on GitHub (mode 'door25'), not offline.
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import math  # noqa: E402
import agent_advent as AD  # noqa: E402
import agent_cine as C  # noqa: E402

ROOT = AD.ROOT
W, H, FPS = 1080, 1920, 30
DUR = 22.0
GOLD, CREAM = AD.GOLD, AD.CREAM
BG = (8, 20, 12)
LINK = "golfpriceai.com/advent"
T_OPEN, T_FLASH, T_RUN, T_GRID, T_END = 0.9, 2.6, 3.0, 12.6, 18.2
DOOR_W, DOOR_H = 640, 900
ease = AD._ease


def card_times(n_cards):
    """When each door's card slams in: about 0.85 s for the first, shrinking to a 0.28 s rush."""
    ts, t, d = [], T_RUN, 0.85
    for _ in range(n_cards):
        ts.append(t)
        t += d
        d = max(0.28, d * 0.86)
    scale = (T_GRID - 0.55 - T_RUN) / (t - T_RUN)  # fit the run to its slot whatever the count (the last held a beat)
    return [T_RUN + (x - T_RUN) * scale for x in ts]


def simulated_doors():
    """The doors so far, plus (before 24 Dec) the doors still to come as the picker would choose them today, so a
    preview shows a full calendar. Nothing is saved: by Christmas Eve every door is real."""
    import json
    data = AD.load()
    doors = {int(k): v for k, v in data["doors"].items()}
    missing = [n for n in range(1, 25) if n not in doors]
    if missing:
        try:
            deals = json.loads((ROOT / "data" / "home-deals.json").read_text(encoding="utf-8")).get("deals", [])
        except (OSError, ValueError):
            deals = []
        for n in missing:
            used = {d["slug"] for d in doors.values()}
            pool = [d for d in deals if d.get("image") and d["slug"] not in used and float(d.get("now") or 0) <= 400]
            pool = [d for d in pool if d.get("lowest")] or pool  # today's lowest-price list is short: any deal will do for a preview
            if not pool:
                break
            want = AD.ROTATE[(n - 1) % len(AD.ROTATE)]
            recent = [doors[k].get("brand") for k in sorted(doors) if k < n][-3:]
            pick = sorted(pool, key=lambda d: (d.get("group") != want, d.get("brand") in recent, -(d.get("pct") or 0)))[0]
            doors[n] = {"door": n, "slug": pick["slug"], "name": pick["name"], "brand": pick.get("brand", ""),
                        "price": float(pick["now"]), "image": pick["image"], "preview": True}
        print("door 25: doors", missing, "aren't open yet; shown as today's picks for the preview")
    return [doors[n] for n in sorted(doors)]


# ---------------------------------------------------------------- the big door
_door_cache = {}


def door_face():
    """Door 25 itself: deep red, gold frame and panels, a gold ribbon and bow, a big 25."""
    if "face" in _door_cache:
        return _door_cache["face"]
    im = Image.new("RGBA", (DOOR_W, DOOR_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    grad = Image.new("RGBA", (DOOR_W, DOOR_H))
    gd = ImageDraw.Draw(grad)
    for y in range(DOOR_H):  # lit from above: a warm red going deep towards the floor, with a soft sheen
        k = y / DOOR_H
        sheen = max(0.0, 1 - abs(k - 0.18) / 0.18) * 30
        gd.line([(0, y), (DOOR_W, y)], fill=(int(160 - 60 * k + sheen), int(24 - 10 * k + sheen / 3), int(30 - 12 * k + sheen / 3), 255))
    m = Image.new("L", (DOOR_W, DOOR_H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, DOOR_W - 1, DOOR_H - 1], 26, fill=255)
    im.paste(grad, (0, 0), m)
    d.rounded_rectangle([0, 0, DOOR_W - 1, DOOR_H - 1], 26, outline=GOLD + (255,), width=12)
    for x0, y0, x1, y1 in ((60, 60, DOOR_W - 60, 400), (60, 470, DOOR_W - 60, DOOR_H - 60)):
        d.rounded_rectangle([x0, y0, x1, y1], 14, outline=(214, 160, 50, 255), width=5)
        d.rounded_rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], 10, outline=(90, 10, 14, 255), width=4)
    cx = DOOR_W // 2
    d.rectangle([cx - 30, 0, cx + 30, DOOR_H], fill=GOLD + (255,))  # ribbon
    d.rectangle([0, 405, DOOR_W, 465], fill=GOLD + (255,))
    for sx in (-1, 1):  # the bow
        d.ellipse([cx + sx * 20 - 80 + sx * 70, 330, cx + sx * 20 + 80 + sx * 70, 540], fill=(230, 180, 48, 255), outline=(160, 110, 20, 255), width=6)
    d.ellipse([cx - 46, 390, cx + 46, 480], fill=(250, 210, 80, 255), outline=(160, 110, 20, 255), width=6)
    f = C.cfont(250)
    for txt, cy in (("25", 690),):
        tw = f.getlength(txt)
        d.text((cx - tw / 2, cy - 160), txt, font=f, fill=GOLD + (255,), stroke_width=8, stroke_fill=(70, 8, 10, 255))
    d.ellipse([DOOR_W - 95, 560, DOOR_W - 60, 595], fill=GOLD + (255,))  # the knob
    _door_cache["face"] = im
    return im


def inside(w, h):
    """Behind the door: a blaze of gold light (the deals come out of it)."""
    key = ("in", w, h)
    if key not in _door_cache:
        im = Image.new("RGBA", (w, h))
        d = ImageDraw.Draw(im)
        for y in range(h):
            k = abs(y / h - 0.5) * 2
            d.line([(0, y), (w, y)], fill=(255, int(240 - 50 * k), int(200 - 110 * k), 255))
        _door_cache[key] = im
    return _door_cache[key]


def draw_door(frame, cx, cy, scale, open_k, t, shake=0.0):
    """Door 25 at (cx, cy), opening on a left hinge (open_k 0..1), light leaking round it."""
    w, h = int(DOOR_W * scale), int(DOOR_H * scale)
    x0 = int(cx - w / 2 + math.sin(t * 47) * shake)
    y0 = int(cy - h / 2 + math.cos(t * 39) * shake * 0.6)
    pulse = 0.5 + 0.5 * math.sin(t * 7)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pad = int(26 + 30 * pulse + 140 * open_k)
    ImageDraw.Draw(glow).rounded_rectangle([x0 - pad, y0 - pad, x0 + w + pad, y0 + h + pad], 40,
                                           fill=(255, 205, 110, int(120 + 60 * pulse + 75 * open_k)))
    small = glow.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(14))
    frame.alpha_composite(small.resize((W, H), Image.BILINEAR))
    if open_k > 0:  # the opening: the snow globe, lit, behind the swinging door
        frame.alpha_composite(inside(w, h), (x0, y0))
        lit = Image.new("RGBA", (w, h), (255, 236, 190, int(150 * (1 - open_k) ** 2)))
        frame.alpha_composite(lit, (x0, y0))
    face = door_face().resize((w, h), Image.LANCZOS) if scale != 1 else door_face()
    pw = int(w * (1 - open_k))
    if pw > 3:
        panel = face.resize((pw, h), Image.BILINEAR)
        if open_k > 0:
            sh = Image.new("RGBA", panel.size, (0, 0, 0, int(150 * open_k)))
            panel = Image.composite(Image.alpha_composite(panel, sh), panel, panel.getchannel("A"))
        frame.alpha_composite(panel, (x0, y0))


# ---------------------------------------------------------------- the deals
def backdrop(t):
    """Deep green with a warm glow behind centre stage, and snow."""
    if "bg" not in _door_cache:
        g = Image.new("RGBA", (W // 4, H // 4), BG + (255,))
        ImageDraw.Draw(g).ellipse([W // 8 - 150, 205 - 150, W // 8 + 150, 205 + 150], fill=(38, 50, 22, 255))
        _door_cache["bg"] = g.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BILINEAR)
    im = _door_cache["bg"].copy()
    AD._snow(im, t)
    return im


def deal_card(i, door, imgs):
    """A door's product on a white card with a gold edge, 700 px."""
    key = ("card", i)
    if key not in _door_cache:
        cw = 700
        card = Image.new("RGBA", (cw, cw), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle([0, 0, cw - 1, cw - 1], 56, fill=(255, 255, 255, 255), outline=GOLD + (255,), width=10)
        im = imgs.get(door["door"])
        if im is not None:
            p = ImageOps.contain(im.convert("RGB"), (580, 580), Image.LANCZOS)
            card.paste(p, ((cw - p.width) // 2, (cw - p.height) // 2))
        _door_cache[key] = card
    return _door_cache[key]


def place_card(im, card, cx, cy, scale, angle, alpha=1.0, shade=0):
    c = card if scale == 1 and not angle else card.resize((int(card.width * scale), int(card.height * scale)), Image.BILINEAR)
    if angle:
        c = c.rotate(angle, Image.BILINEAR, expand=True)
    if shade:
        c = Image.composite(Image.alpha_composite(c, Image.new("RGBA", c.size, (6, 18, 10, shade))), c, c.getchannel("A"))
    if alpha < 1:
        c = c.copy()
        c.putalpha(c.getchannel("A").point(lambda v: int(v * alpha)))
    sh = Image.new("RGBA", (c.width // 4, c.height // 4), (0, 0, 0, 0))
    sh.putalpha(c.getchannel("A").resize(sh.size).point(lambda v: int(v * 0.5 * alpha)))
    sh = sh.filter(ImageFilter.GaussianBlur(5)).resize(c.size, Image.BILINEAR)
    im.alpha_composite(sh, (int(cx - c.width / 2 + 10), int(cy - c.height / 2 + 24)))
    im.alpha_composite(c, (int(cx - c.width / 2), int(cy - c.height / 2)))


def progress(im, lit, total=24):
    """The doors as a row of little numbered squares along the bottom, lit gold as each one's deal shows."""
    d = ImageDraw.Draw(im)
    f = C.cfont(16)
    sz, gap = 26, 6
    x = 504 - (total * sz + (total - 1) * gap) / 2  # inside 120-888, clear of the app's buttons
    for n in range(1, total + 1):
        on = n <= lit
        d.rounded_rectangle([x, 1206, x + sz, 1206 + sz], 6, fill=(GOLD + (255,)) if on else (20, 44, 28, 255), outline=GOLD + (255,), width=2)
        tw = f.getlength(str(n))
        d.text((x + sz / 2 - tw / 2, 1208), str(n), font=f, fill=(20, 30, 20, 255) if on else GOLD + (200,))
        x += sz + gap


def grid_tile(i, door, imgs):
    key = ("tile", i)
    if key not in _door_cache:
        tw, th = 124, 162
        tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle([0, 0, tw - 1, th - 1], 18, fill=(255, 255, 255, 255), outline=GOLD + (255,), width=4)
        d.rounded_rectangle([0, th - 50, tw - 1, th - 1], 18, fill=(14, 40, 24, 255))
        d.rectangle([2, th - 50, tw - 3, th - 34], fill=(14, 40, 24, 255))
        im = imgs.get(door["door"])
        if im is not None:
            p = ImageOps.contain(im.convert("RGB"), (tw - 16, th - 70), Image.LANCZOS)
            tile.paste(p, ((tw - p.width) // 2, 14 + (th - 70 - p.height) // 2))
        f = C.cfont(40)
        txt = C.money(door["price"])
        while f.getlength(txt) > tw - 14:
            f = C.cfont(f.size - 2)
        d.text(((tw - f.getlength(txt)) / 2, th - 52 + (40 - f.size) // 2), txt, font=f, fill=(255, 255, 255, 255))
        nf = C.cfont(18)
        d.ellipse([5, 5, 33, 33], fill=GOLD + (255,))
        ns = str(door["door"])
        d.text((19 - nf.getlength(ns) / 2, 6), ns, font=nf, fill=(20, 30, 20, 255))
        _door_cache[key] = tile
    return _door_cache[key]


def draw_grid(im, t0, doors, imgs):
    """Every door on one screen, waving in corner to corner."""
    cols, tw, th, gx, gy = 6, 124, 162, 6, 8
    x0 = 504 - (cols * tw + (cols - 1) * gx) // 2
    y0 = 456
    for i, door in enumerate(doors):
        r, c = divmod(i, cols)
        k = ease((t0 - (r + c) * 0.07) / 0.35)
        if k <= 0:
            continue
        tile = grid_tile(i, door, imgs)
        if k < 1:
            s = 0.6 + 0.4 * k
            tile = tile.resize((int(tw * s), int(th * s)), Image.BILINEAR)
            tile.putalpha(tile.getchannel("A").point(lambda v: int(v * k)))
        cx, cy = x0 + c * (tw + gx) + tw / 2, y0 + r * (th + gy) + th / 2
        im.alpha_composite(tile, (int(cx - tile.width / 2), int(cy - tile.height / 2)))


def frame_at(t, doors, imgs):
    n = len(doors)
    if t < T_FLASH:  # climax first: the golden door, rattling, light leaking out; then it opens and the light takes over
        im = Image.new("RGBA", (W, H), BG + (255,))
        open_k = ease((t - T_OPEN) / 0.8)
        zoom = 0.72 * (1.0 + 0.05 * ease(t / T_OPEN)) + 1.3 * ease((t - (T_OPEN + 0.5)) / 0.9) ** 2
        draw_door(im, W / 2, 890, zoom, open_k, t, shake=6 if 0.35 < t < 0.6 else 0)
        AD._snow(im, t)
        a = 1 - ease((t - T_OPEN - 0.2) / 0.3)
        if a > 0:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            C.kinetic(lay, "THERE'S ONE", 345, 104, t + 0.4, colour=CREAM, safe=False)
            C.kinetic(lay, "MORE DOOR", 462, 116, t + 0.4, colour=GOLD, safe=False)
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(lay)
        if t > T_FLASH - 0.7:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 222, int(255 * ease((t - (T_FLASH - 0.7)) / 0.5)))))
        if t > T_OPEN + 0.8:
            C.kinetic(im, "EVERY DEAL.", 860, 120, t - T_OPEN - 0.8, colour=(70, 40, 6), safe=False)
            C.kinetic(im, "ONE DOOR.", 1000, 120, t - T_OPEN - 0.95, colour=(150, 22, 30), safe=False)
        return im
    if t < T_RUN:  # out of the white
        im = backdrop(t)
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 222, int(255 * (1 - ease((t - T_FLASH) / 0.4))))))
        return im
    if t < T_GRID:  # the rundown: every door's deal, each slamming in on top of the last
        im = backdrop(t)
        ts = card_times(n)
        cur = max(i for i, s in enumerate(ts) if t >= s)
        for j in range(max(0, cur - 2), cur):  # the last two, left lying underneath
            place_card(im, deal_card(j, doors[j], imgs), W / 2 + (-1) ** j * 18, 650, 0.69, (-1) ** j * 5, shade=120)
        door = doors[cur]
        dt = t - ts[cur]
        k = ease(dt / 0.14)
        place_card(im, deal_card(cur, door, imgs), W / 2, 650, 0.95 - 0.2 * k, (-1) ** cur * 3 * (1 - k), alpha=min(1.0, k * 1.6))
        slow = (ts[cur + 1] - ts[cur] if cur + 1 < n else 0.6) >= 0.45
        C.kinetic(im, f"DOOR {door['door']}", 338, 80, dt + 0.15, colour=GOLD, safe=False)
        if slow:
            C.kinetic_lines(im, door["name"].upper(), 968, 44, dt + 0.1, colour=CREAM, maxw=690, safe=False)
        C.kinetic(im, C.money(door["price"]), 1062 if slow else 1010, 112, dt + 0.12, colour=(255, 255, 255), safe=False)
        if cur < 3:
            C.kinetic(im, "THE PRICE ON THE DAY ITS DOOR OPENED", 1164, 32, dt - 0.2, colour=GOLD, safe=False)
        progress(im, door["door"])
        return im
    if t < T_END:  # the whole series on one screen
        im = backdrop(t)
        g = t - T_GRID
        C.kinetic(im, f"{n} DOORS.", 334, 80, g + 0.15, colour=GOLD, safe=False)
        C.kinetic(im, f"{n} LOWEST PRICES.", 412, 58, g, colour=CREAM, safe=False)
        draw_grid(im, g - 0.3, doors, imgs)
        if g > 2.4:
            C.kinetic(im, "EACH THE LOWEST WE'D TRACKED", 1172, 34, g - 2.4, colour=CREAM, safe=False)
            C.kinetic(im, "ON THE DAY ITS DOOR OPENED", 1214, 34, g - 2.55, colour=CREAM, safe=False)
        if g < 0.35:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 222, int(200 * (1 - g / 0.35)))))
        if t > T_END - 0.4:
            im.alpha_composite(Image.new("RGBA", (W, H), BG + (int(255 * ease((t - (T_END - 0.4)) / 0.4)),)))
        return im
    im = backdrop(t)  # the end
    C.kinetic(im, "MERRY", 640, 190, t - T_END, colour=GOLD, safe=False)
    C.kinetic(im, "CHRISTMAS", 820, 150, t - T_END - 0.15, colour=GOLD, safe=False)
    C.kinetic(im, "EVERY DOOR STAYS OPEN ON THE CALENDAR", 1010, 40, t - T_END - 0.5, colour=CREAM, safe=False)
    C.end_card(im, t - T_END - 0.9, line=LINK)
    return im


def soundtrack(wav):
    """Christmas music (ElevenLabs when the key is set, else the in-house band) with bells on the big moments."""
    import numpy as np
    import wave
    import agent_audio as A
    A.soundtrack("advent", {"music": "christmas"}, DUR, wav, seed="door25")
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767
    x = x * 0.8

    def add(s, at, g):
        i = int(at * sr)
        s = s[:max(0, len(x) - i)]
        x[i:i + len(s)] += s * g

    for i, at in enumerate(card_times(24)):  # a tick for every deal, brighter as the rush builds
        add(A.pluck(880 * 2 ** ((i % 8) / 12), 0.18), at, 0.12 + 0.14 * i / 24)
    add(A.chime(), T_OPEN, 0.9)
    add(A.tada(), T_GRID, 0.8)
    add(A.chime(), T_END + 0.2, 0.7)
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def render(out, doors, imgs):
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = out.with_name(out.stem + ".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    cover = None
    for i in range(int(DUR * FPS)):
        t = i / FPS
        im = frame_at(t, doors, imgs).convert("RGB")
        if abs(t - 0.6) < 0.5 / FPS:  # the cover: the big door and its four words, readable at phone-grid size
            cover = im.copy()
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    wav = out.with_suffix(".wav")
    try:
        soundtrack(wav)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
    except Exception as e:  # a silent film is better than none
        print("door 25 sound skipped:", e)
        silent.replace(out)
    wav.unlink(missing_ok=True)
    return cover


def photos(doors, fetch):
    got = {}
    for v in doors:
        try:
            im = fetch(v["image"])
            if isinstance(im, Image.Image):
                got[v["door"]] = im
        except Exception as e:
            print("door", v["door"], "photo skipped:", e)
    return got


def main(out=None, fetch=None):
    out = Path(out or ROOT / "social-videos" / "2026-12-25-door25.mp4")
    if fetch is None:
        from agent_content import fetch_image as fetch
    doors = simulated_doors()
    cover = render(out, doors, photos(doors, fetch))
    if cover is not None:  # the cover, and the same picture as the post's card (Instagram's still, the pack page)
        for d in ("thumbs", "cards"):
            f = ROOT / "social" / d / "2026-12-25-door25.jpg"
            f.parent.mkdir(parents=True, exist_ok=True)
            cover.save(f, quality=92)
    print("door 25 film:", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
