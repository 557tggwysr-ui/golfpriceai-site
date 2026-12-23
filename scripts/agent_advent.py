"""The Golf Advent Calendar (John, 28 Nov 2026): 1 to 24 December, one door a day.

Each morning (the content engine's 08:15 "moment" run) today's door opens on a real product at the lowest
price we've tracked, picked from data/home-deals.json (clubs, tech and bags in turn, never one we've already
shown). It replaces the usual daily price "moment" post, so there's no extra post. Honest by design: a door
says "lowest price we've tracked", never "deal of the day" or "today only", and opened doors stay open.

  pick_door(day)            -> today's door (saved in data/advent.json), or None outside 1-24 Dec
  style_advent(t, s, ...)   -> the door-opening video (registered with the engine's video styles)
  build_page(today)         -> advent/index.html, the calendar on the site

The calendar artwork is John's (ChatGPT, assets/social/advent/calendar-base.png): 24 blank doors that we
number and open here.
"""
import json
import math
import random
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "advent.json"
ART = ROOT / "assets" / "social" / "advent" / "calendar-base.png"
W, H = 1080, 1920
GOLD = (244, 196, 60)
CREAM = (255, 246, 222)
# door rectangles in the artwork's own pixels (1086 x 1448): 4 columns, 6 rows
COLS = [(246, 382), (400, 535), (552, 687), (705, 841)]
ROWS = [(315, 450), (468, 603), (618, 751), (769, 904), (920, 1054), (1070, 1203)]
ROTATE = ["clubs", "tech", "clubs", "bags"]  # what each door leans towards, in turn


def door_rect(n, scale=1.0, dy=0):
    r, c = divmod(n - 1, 4)
    (x0, x1), (y0, y1) = COLS[c], ROWS[r]
    return (x0 * scale, y0 * scale + dy, x1 * scale, y1 * scale + dy)


# ---------------------------------------------------------------- which product is behind today's door
def load():
    try:
        return json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"about": "The Golf Advent Calendar: one door a day, 1-24 Dec (scripts/agent_advent.py). Each door is a real product at the lowest price we've tracked on the day it opened.", "doors": {}}


def pick_door(day):
    """Today's door, chosen once and saved; None outside 1-24 December."""
    if day.month != 12 or not 1 <= day.day <= 24:
        return None
    data = load()
    n = str(day.day)
    if n in data["doors"]:
        return data["doors"][n]
    try:
        deals = json.loads((ROOT / "data" / "home-deals.json").read_text(encoding="utf-8")).get("deals", [])
    except (OSError, ValueError):
        deals = []
    used = {d["slug"] for d in data["doors"].values()}
    # gift-sized only (nothing over £400: a launch monitor at £3,000+ isn't an advent door)
    pool = [d for d in deals if d.get("lowest") and d.get("image") and d["slug"] not in used and float(d.get("now") or 0) <= 400]
    if not pool:
        return None
    want = ROTATE[(day.day - 1) % len(ROTATE)]
    used_brands = [d.get("brand") for d in list(data["doors"].values())[-3:]]
    pick = sorted(pool, key=lambda d: (d.get("group") != want, d.get("brand") in used_brands, -(d.get("pct") or 0)))[0]
    door = {"door": day.day, "date": str(day), "slug": pick["slug"], "name": pick["name"], "brand": pick.get("brand", ""),
            "price": float(pick["now"]), "unit": pick.get("unit", ""), "image": pick["image"], "group": pick.get("group", ""),
            "label": pick.get("label", "")}
    data["doors"][n] = door
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return door


# ---------------------------------------------------------------- the video
_cache = {}


def _font(size, body=False):
    import agent_cine as C
    return C.cfont(size, body=body)


COVER_UNTIL = 1.7  # the cover is on screen until here (from 0.4 s, where every video starts: agent_video.SKIP)


def base_frame(open_upto, today, thumbs):
    """The calendar on a 1080x1920 canvas: numbered doors; doors before today stand open on their product."""
    key = ("base", open_upto, today)
    if key in _cache:
        return _cache[key]
    art = Image.open(ART).convert("RGB")
    s = W / art.width
    a = art.resize((W, round(art.height * s)), Image.LANCZOS)
    dy = (H - a.height) // 2
    # Above and below the calendar art: deep green, with the art's edges feathered into it. (The Editor, 15 Dec: a
    # blurred copy of the room there read as a muddy glitch band.)
    canvas = Image.new("RGB", (W, H), (8, 20, 12))
    mask = Image.new("L", a.size, 255)
    md = ImageDraw.Draw(mask)
    for y in range(90):
        v = int(255 * y / 90)
        md.line([(0, y), (a.width, y)], fill=v)
        md.line([(0, a.height - 1 - y), (a.width, a.height - 1 - y)], fill=v)
    canvas.paste(a, (0, dy), mask)
    im = canvas.convert("RGBA")
    d = ImageDraw.Draw(im)
    f = _font(58)
    for n in range(1, 25):
        x0, y0, x1, y1 = door_rect(n, s, dy)
        if n < open_upto:  # already opened: a warm recess with its product
            d.rectangle([x0 + 3, y0 + 3, x1 - 3, y1 - 3], fill=(26, 16, 8, 255))
            th = thumbs.get(n)
            if th is not None:
                t = ImageOps.contain(th.convert("RGB"), (int(x1 - x0 - 26), int(y1 - y0 - 26)))
                card = Image.new("RGB", (int(x1 - x0 - 14), int(y1 - y0 - 14)), (255, 255, 255))
                card.paste(t, ((card.width - t.width) // 2, (card.height - t.height) // 2))
                im.paste(card, (int(x0 + 7), int(y0 + 7)))
            d.rectangle([x0, y0, x1, y1], outline=GOLD + (255,), width=3)
        else:
            txt = str(n)
            tw = f.getlength(txt)
            d.text(((x0 + x1) / 2 - tw / 2, y0 + 10), txt, font=f, fill=GOLD + (255,), stroke_width=2, stroke_fill=(20, 40, 25, 255))
    _cache[key] = (im, s, dy)
    return _cache[key]


def _snow(im, t):
    d = ImageDraw.Draw(im)
    rnd = random.Random(5)
    for _ in range(110):
        x0, sp, r = rnd.uniform(0, W), rnd.uniform(40, 120), rnd.choice((2, 3, 3, 4))
        y = (rnd.uniform(0, H) + t * sp) % H
        x = x0 + math.sin(t * 1.3 + x0) * 18
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 170))


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _counting(text, t, d):
    """The price counting up to its figure over d seconds ("£329" -> "£0" ... "£329"), then holding."""
    import re
    m = re.search(r"(\d[\d,]*)(\.\d\d)?", text or "")
    if not m or t >= d:
        return text
    v = float(m.group(1).replace(",", "") + (m.group(2) or ""))
    k = _ease(max(0.0, t) / d)
    cur = v * k
    num = f"{cur:,.2f}" if m.group(2) else f"{int(round(cur)):,}"
    return text[:m.start()] + num + text[m.end():]


def style_advent(t, s, pal, img, photo):
    """Door n opens: the calendar, a slow push in to today's door, the door swings open in a warm glow,
    the product comes out on a card with its price, then the end card. 11s."""
    import agent_cine as C
    n = s["door"]
    if t < COVER_UNTIL:  # climax first (15 Dec 2026): the door's cover is the first thing seen, so the opening frame
        # stops a thumb, matches the cover TikTok and YouTube show, and promises the product; then the calendar
        key = ("cover", n, id(s.get("_img")))
        if key not in _cache:
            _cache[key] = cover_image(s)[0].convert("RGB")
        z = 1.045 - 0.045 * _ease(t / COVER_UNTIL)
        cv = _cache[key]
        cw, ch = int(W * z), int(H * z)
        im = cv.resize((cw, ch), Image.BILINEAR).crop(((cw - W) // 2, (ch - H) // 2, (cw - W) // 2 + W, (ch - H) // 2 + H)).convert("RGBA")
        _snow(im, t)
        return im, 0
    thumbs = s.get("_thumbs") if isinstance(s.get("_thumbs"), dict) else {}
    base, sc, dy = base_frame(n, n, {k: v for k, v in thumbs.items() if isinstance(v, Image.Image)})
    x0, y0, x1, y1 = door_rect(n, sc, dy)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    frame = base.copy()
    d = ImageDraw.Draw(frame)
    # the door opening (hinged on the left), with light spilling out
    k_open = _ease((t - 2.2) / 0.9)
    pulse = 0.5 + 0.5 * math.sin(t * 6)
    if k_open <= 0:
        d.rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], outline=GOLD + (int(120 + 135 * pulse),), width=6)
    else:
        glow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rectangle([x0 - 30, y0 - 30, x1 + 30, y1 + 30], fill=(255, 210, 120, int(150 * k_open)))
        frame.alpha_composite(glow.filter(ImageFilter.GaussianBlur(30)))
        d = ImageDraw.Draw(frame)
        d.rectangle([x0, y0, x1, y1], fill=(255, 236, 190, 255))
        pw = max(2, int((x1 - x0) * (1 - k_open)))
        panel = base.crop((int(x0), int(y0), int(x1), int(y1))).resize((pw, int(y1 - y0)))
        shade = Image.new("RGBA", panel.size, (0, 0, 0, int(140 * k_open)))
        panel.alpha_composite(shade)
        frame.alpha_composite(panel, (int(x0), int(y0)))
    _snow(frame, t)
    # the camera: full calendar, push in to the door, ease back out as the product comes forward
    # the push in starts only once the title has gone (the Editor, 14 Dec: the title sat over the top row of doors)
    zin = _ease((t - 1.15) / 1.2) - 0.2 * _ease((t - 3.2) / 0.9) + 0.12 * _ease((t - 4.0) / 6.5)  # stays close: no empty bottom quarter (the Editor, 19 Dec)
    r0 = (n - 1) // 4 * 4 + 1  # keep today's whole row of doors in shot (the Editor, 3 Dec: doors 1 and 2 were cut off)
    rl, rr = door_rect(r0, sc, dy)[0], door_rect(r0 + 3, sc, dy)[2]
    zw = W - (W - max((x1 - x0) * 3.4, rr - rl + 70)) * zin
    zh = zw * H / W
    ox = min(max(0, (rl + rr) / 2 - zw / 2), W - zw)
    oy = min(max(0, cy - zh / 2), H - zh)
    view = frame.crop((int(ox), int(oy), int(ox + zw), int(oy + zh))).resize((W, H), Image.LANCZOS)
    # titles: on the cover now, so the calendar shot carries none (it used to sit over the top row of doors)
    if False:
        fade = 1 - _ease((t - 0.9) / 0.35)
        band = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        for y in range(330):
            bd.line([(0, y), (W, y)], fill=(6, 18, 10, int(235 * fade * (1 - y / 330) ** 0.8)))
        view.alpha_composite(band)
        if fade > 0.05:
            C.kinetic(view, "THE GOLF ADVENT CALENDAR", 80, 58, t, colour=CREAM, safe=False)
            C.kinetic(view, f"DOOR {n}", 170, 104, t - 0.25, colour=GOLD, safe=False)
    # the product reveal (rebuilt 20 Dec 2026 for the house rules: everything inside the safe zone, the product big,
    # always moving, and the branding joining the last scene instead of a separate end card)
    pk = _ease((t - 3.1) / 0.7)
    if pk > 0:
        veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))  # dark over the safe zone, lighter below it so the
        vd = ImageDraw.Draw(veil)                          # calendar's base still shows (no empty bottom quarter)
        for y in range(H):
            a_ = 215 if y < 1260 else max(120, 215 - (y - 1260) // 2)
            vd.line([(0, y), (W, y)], fill=(6, 18, 10, int(a_ * pk)))
        view.alpha_composite(veil)
    rk = _ease((t - COVER_UNTIL) / 0.5)  # the opened doors drift along the bottom from the first calendar frame
    if rk > 0:  # (the Editor, 23 Dec: the bottom quarter was dark carpet while the camera pushed in)
        # the bottom third (below the safe zone, so pictures only): the doors already opened, as a slow ribbon of
        # product cards drifting across (the Editor, 21 Dec: it was empty dark carpet and looked unfinished)
        thumbs_ = s.get("_thumbs") if isinstance(s.get("_thumbs"), dict) else {}
        prev = [thumbs_[k] for k in sorted(thumbs_) if k < n and isinstance(thumbs_[k], Image.Image)][-6:]
        if prev:
            key = ("ribbon", n, len(prev))
            if key not in _cache:
                tw_, gap = 310, 40  # bigger and lower: the bottom quarter is the ribbon, not dark space (the Editor, 23 Dec)
                rib = Image.new("RGBA", ((tw_ + gap) * len(prev) * 2, tw_ + 20), (0, 0, 0, 0))
                for i, th in enumerate(prev + prev):  # twice over, so the drift never runs out
                    c_ = Image.new("RGBA", (tw_, tw_), (0, 0, 0, 0))
                    ImageDraw.Draw(c_).rounded_rectangle([0, 0, tw_ - 1, tw_ - 1], 22, fill=(255, 255, 255, 255), outline=GOLD + (255,), width=4)
                    pi = ImageOps.contain(th.convert("RGB"), (int(tw_ * 0.8), int(tw_ * 0.8)), Image.LANCZOS)
                    c_.paste(pi, ((tw_ - pi.width) // 2, (tw_ - pi.height) // 2))
                    rib.alpha_composite(c_, (i * (tw_ + gap), 10))
                _cache[key] = rib
            rib = _cache[key]
            half = rib.width // 2
            off = int((t - 1.7) * 72) % half
            strip = rib.crop((off, 0, off + W + 40, rib.height))
            strip.putalpha(strip.getchannel("A").point(lambda v: int(v * 0.92 * rk)))
            view.alpha_composite(strip, (-20, 1430))
    _snow(view, t)
    if pk > 0:
        prod = s.get("_img")
        if not isinstance(prod, Image.Image):  # never let a missing photo stop the film part-way (Doors 11 and 12)
            prod = None
        # the card grows out of the door, then keeps breathing (a slow push and sway) so no two frames match
        drift = max(0.0, t - 3.8)
        cw = int((240 + 160 * pk) * (1 + 0.03 * min(drift, 6.5)))  # up to 478px, pushing in all the way: inside 300-780 across
        card = Image.new("RGBA", (cw, cw), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle([0, 0, cw - 1, cw - 1], int(cw * 0.08), fill=(255, 255, 255, 255), outline=GOLD + (255,), width=max(3, cw // 70))
        if prod is not None:
            pr = ImageOps.contain(prod.convert("RGB"), (int(cw * 0.84), int(cw * 0.84)), Image.LANCZOS)
            card.paste(pr, ((cw - pr.width) // 2, (cw - pr.height) // 2))
        if t > 4.2:  # a gold shine sweeps across the card on the beat, every 2s
            ph = ((t - 4.2) % 2.0) / 0.7
            if ph < 1:
                sh_ = Image.new("RGBA", (cw * 2, cw), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sh_)
                bx = int(-cw * 0.4 + ph * cw * 1.8)
                sd.polygon([(bx, 0), (bx + cw // 6, 0), (bx + cw // 6 - cw // 3, cw), (bx - cw // 3, cw)], fill=(255, 236, 170, 70))
                sh_ = sh_.crop((0, 0, cw, cw)).filter(ImageFilter.GaussianBlur(6))
                mask = card.getchannel("A")
                sh_.putalpha(Image.composite(sh_.getchannel("A"), Image.new("L", (cw, cw), 0), mask))
                card.alpha_composite(sh_)
        ang = 2.4 * math.sin(drift * 1.7) if drift else 0
        if ang:
            card = card.rotate(ang, resample=Image.BICUBIC, expand=True)
        shadow = Image.new("RGBA", card.size, (0, 0, 0, 0))
        shadow.putalpha(card.getchannel("A").point(lambda v: int(v * 0.55)))
        # the card's centre: it sits about 435-905px down, with clear air under the door number (the Editor, 21 Dec:
        # DOOR 21 was jammed against the card's top edge)
        ccx, ccy = W / 2, 684 + (1 - pk) * 220  # 24px lower with DOOR n (the Editor, 23 Dec: DOOR 23 sat above the 288px line)
        view.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(20)), (int(ccx - card.width / 2 + 12), int(ccy - card.height / 2 + 22)))
        view.alpha_composite(card, (int(ccx - card.width / 2), int(ccy - card.height / 2)))
        if t > 3.85:  # the door number sits above the card, at the top of the safe zone, as big as on the cover; it
            # waits until the veil is fully down, so it never shows over the door grid (the Editor, 22 Dec: a ghosted DOOR 22)
            C.kinetic(view, f"DOOR {n}", 332, 84, t - 3.85, colour=GOLD, maxw=640, safe=False)
        if t > 3.5:  # a solid panel under the words (300-780 across, 880-1245 down), so no door number shows through
            pa = _ease((t - 3.5) / 0.35)
            box = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(box).rounded_rectangle([300, 925, 780, 1240], 30, fill=(8, 24, 14, int(240 * pa)), outline=GOLD + (int(230 * pa),), width=4)
            view.alpha_composite(box)
        # below 840px the safe zone narrows to 300-780 across: every word there is centred and 480px wide at most
        PANEL = (300, 925, 780, 1240)  # inside the safe zone (the Editor, 23 Dec: it reached 1260px)
        if 3.6 < t < 8.6:  # the words dead centre in the panel (agent_cine.boxed: John's rule, 17 Dec)
            out = 1 - _ease((t - 8.3) / 0.3)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            C.boxed(lay, PANEL, [(s["name"].upper(), 40, CREAM, 3.7), (_counting(s["price_text"], t - 4.2, 0.9), 104, (255, 255, 255), 4.2),
                                 ("LOWEST PRICE WE'VE TRACKED", 34, GOLD, 4.8)], t)
            if out < 1:
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * out)))
            view.alpha_composite(lay)
        if t >= 8.5:  # the branding joins this scene, in the same panel the words just left
            C.boxed(view, PANEL, [("GOLFPRICEAI.COM", 56, (255, 255, 255), 8.5), ("A NEW DOOR EVERY DAY", 40, GOLD, 8.75),
                                  ("Full Swing. Not full price.", 32, CREAM, 9.0), ("golfpriceai.com/advent", 34, (200, 210, 200), 9.2)], t)
    return view, 0


# ---------------------------------------------------------------- the page
def build_page(today):
    """advent/index.html: 24 doors; opened ones show their product and price (linking to its price page)."""
    from price_pages import page_shell, breadcrumb, esc, money, SITE
    data = load()
    doors = data["doors"]
    cells = []
    for n in range(1, 25):
        dd = doors.get(str(n))
        opens = date(today.year, 12, n)
        if dd and opens <= today:
            per = " a dozen" if dd.get("unit") == "dozen" else ""
            cells.append(f"""<li class="adv-door adv-open{' adv-today' if opens == today else ''}">
  <a href="/prices/{esc(dd['slug'])}/" title="{esc(dd['name'])}"><span class="adv-n">{n}</span><img src="{esc(dd['image'])}" alt="" loading="lazy" width="160" height="160">
  <b class="adv-name">{esc(dd['name'])}</b><span class="adv-price">{money(dd['price'])}{per}</span><span class="adv-note">Lowest we've tracked when it opened</span></a></li>""")
        else:
            cells.append(f"""<li class="adv-door adv-shut"><span class="adv-n">{n}</span><span class="adv-when">Opens {opens.day} Dec</span></li>""")
    crumbs, schema = breadcrumb([("Home", "/"), ("Golf gifts", "/prices/golf-gifts/"), ("Advent calendar", None)])
    opened = sum(1 for n in range(1, 25) if str(n) in doors and date(today.year, 12, n) <= today)
    lede = ("A new door every morning from 1 to 24 December. Behind each one is a real golf product at the lowest price "
            "we've tracked for it across multiple UK retailers, checked against our own price history. Opened doors stay open.")
    body = f"""<div class="pp-wrap">{crumbs}
<h1>The Golf Advent Calendar</h1>
<p class="pp-lede">{esc(lede)}</p>
<p><strong>{f"{opened} of 24 doors open." if opened else "Door 1 opens on Tuesday 1 December."}</strong> Prices change, so each door links to today's price.</p>
<ol class="adv-grid">{''.join(cells)}</ol>
<section class="pp-block"><h2>Still stuck for a present?</h2><p>See <a href="/prices/golf-gifts/">golf gifts by budget</a>, or <a href="/cheat-sheet/">ask for their Cheat Sheet</a>: their glove, ball and sizes in one link.</p></section>
<p class="pp-disclose">We may earn a commission if you buy through these links. It never changes the prices.</p></div>"""
    page = page_shell(title="The Golf Advent Calendar 2026: a new door every day | GolfPrice AI",
                      description="A golf advent calendar: a new door every day from 1 to 24 December, each a real product at the lowest price we've tracked.",
                      canonical=f"{SITE}/advent/", body=body, section="prices", schema=[schema], noindex=False)
    out = ROOT / "advent" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


# ---------------------------------------------------------------- the cover
def _trim(img):
    """Cut the white (or transparent) margin round a product photo, so a long thin putter fills its card."""
    im = img.convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    from PIL import ImageChops
    diff = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 18 else 0)
    box = diff.getbbox()
    if not box:
        return im
    pad = 12
    return im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))


def thumbnail(path, s):
    """Saves the door's cover; returns any quality problems."""
    im, prod = cover_image(s)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(path, "JPEG", quality=94, optimize=True, progressive=True, subsampling=0)
    probs = []
    if prod is None:
        probs.append("advent cover has no product photo")
    elif min(prod.size) < 500:
        probs.append("thumbnail photo is low resolution")
    return probs


def cover_image(s):
    """The door's cover (the Editor, 5 Dec 2026): the calendar itself behind, today's door glowing open, the
    product on a gold-edged card, door number and price, everything inside the platforms' safe zone
    (y 288-1248, so also inside Instagram's 4:5 grid crop). No name pill: the name is in the caption."""
    # The Editor, 12 Dec 2026: no blurred letterbox bands and no door numbers peeking out round the price
    # badge. The calendar art now fills the whole frame (cropped at the sides, never blurred), its doors left
    # plain, so DOOR n and the price are the only big words.
    n = s["door"]
    art = Image.open(ART).convert("RGB")
    im = ImageOps.fit(art, (W, H), Image.LANCZOS, centering=(0.5, 0.5)).convert("RGBA")
    _snow(im, 1.7)
    # a soft veil so the words read, light enough that the calendar still shows
    veil = Image.new("RGBA", (W, H), (6, 18, 10, 120))
    im.alpha_composite(veil)
    top = Image.new("RGBA", (W, 600), (0, 0, 0, 0)); td = ImageDraw.Draw(top)
    for y in range(600):  # fades in and out, so no hard edge across the frame
        k = y / 260 if y < 260 else max(0.0, 1 - (y - 260) / 340)
        td.line([(0, y), (W, y)], fill=(6, 18, 10, int(215 * k)))
    im.alpha_composite(top, (0, 50))
    # Inside the platforms' safe zone (Editor, Door 21, 21 Dec 2026): the cover is also the video's first frame,
    # so every word, the product and the price sit 288-1248px down and 120-888px across (300-780 below 840px,
    # where TikTok's button rail starts), as in the 20 Dec house rule. The calendar art still fills the frame.
    d = ImageDraw.Draw(im)

    def fit(txt, size, maxw):
        f = _font(size)
        while f.getlength(txt) > maxw and size > 20:
            size -= 2
            f = _font(size)
        return f
    # dark panels behind the words, as in the film (the Editor, 23 Dec: the cover's lines sat over the drawer
    # borders and brass knobs, so they looked cluttered and the small ones were hard to read in the phone grid)
    pan = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pan)
    HEAD, FOOT = (210, 300, 870, 488), (300, 1192, 780, 1246)
    pd.rounded_rectangle(HEAD, 30, fill=(8, 24, 14, 232), outline=GOLD + (220,), width=4)
    pd.rounded_rectangle(FOOT, 22, fill=(8, 24, 14, 232), outline=GOLD + (200,), width=3)
    im.alpha_composite(pan)
    d = ImageDraw.Draw(im)

    def centred(box, lines, gap=14):
        """Lines dead centre in a box, measured from the drawn letters (the Editor, 23 Dec: 'DOOR 23' sat on its
        panel's bottom border; John's rule, 17 Dec: text in a shape is centred with even space)."""
        sized = []
        for txt, size, col in lines:
            f = fit(txt, size, (box[2] - box[0]) - 70)
            l_, t_, r_, b_ = d.textbbox((0, 0), txt, font=f, stroke_width=3)
            sized.append((txt, f, col, l_, t_, r_ - l_, b_ - t_))
        total = sum(h for *_, h in sized) + gap * (len(sized) - 1)
        y = (box[1] + box[3]) / 2 - total / 2
        for txt, f, col, l_, t_, w_, h_ in sized:
            d.text(((box[0] + box[2]) / 2 - w_ / 2 - l_, y - t_), txt, font=f, fill=col + (255,), stroke_width=3, stroke_fill=(10, 24, 14, 255))
            y += h_ + gap
    centred(HEAD, [("THE GOLF ADVENT CALENDAR", 40, CREAM), (f"DOOR {n}", 104, GOLD)], gap=18)
    # the product, big: 480px square, 522-1002px down, 300-780px across
    cw, ccy = 500, 754  # bigger product (the Editor, 23 Dec: the product was smallish at grid size): 504-1004px  # (the Editor, 23 Dec: the header was cramped at the feed card's top and against the product)
    card = Image.new("RGBA", (cw, cw), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle([0, 0, cw - 1, cw - 1], 44, fill=(255, 255, 255, 255), outline=GOLD + (255,), width=8)
    prod = s.get("_img") if isinstance(s.get("_img"), Image.Image) else None
    if prod is not None:
        p = ImageOps.contain(_trim(prod), (int(cw * 0.88), int(cw * 0.88)), Image.LANCZOS)
        card.paste(p, ((cw - p.width) // 2, (cw - p.height) // 2))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    sh.putalpha(card.getchannel("A").point(lambda v: int(v * 0.6)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)), (int(W / 2 - cw / 2 + 12), int(ccy - cw / 2 + 18)))
    im.alpha_composite(card, (int(W / 2 - cw / 2), int(ccy - cw / 2)))
    # the price badge, the honest label and the address, all above 1248px and no wider than 480px
    txt = s["price_text"]
    fp = fit(txt, 116, 420)  # a big price
    bw = int(fp.getlength(txt)) + 80
    badge = Image.new("RGBA", (bw, 156), (0, 0, 0, 0))
    ImageDraw.Draw(badge).rounded_rectangle([0, 0, bw - 1, 155], 36, fill=GOLD + (255,))
    l, t_, r, b_ = ImageDraw.Draw(badge).textbbox((0, 0), txt, font=fp)  # dead centre in the badge, measured (the Editor, Door 19)
    ImageDraw.Draw(badge).text(((bw - (r - l)) / 2 - l, (156 - (b_ - t_)) / 2 - t_), txt, font=fp, fill=(12, 40, 22, 255))
    badge = badge.rotate(2, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(badge, ((W - badge.width) // 2, 1012))
    d = ImageDraw.Draw(im)
    centred(FOOT, [("LOWEST PRICE WE'VE TRACKED", 32, CREAM)])  # the address is in the caption and the film's end
    return im, prod
