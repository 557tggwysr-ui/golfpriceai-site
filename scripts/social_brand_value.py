"""Christmas-buyer data carousel: which golf brands' prices drop most, and which hold their value (John, 1 Dec 2026).

Five slides in agent_cards.py's look: a giant headline contrast, one bar chart each for drivers, irons and putters
(typical % fall by brand, brands with 3+ models, the biggest droppers in yellow), and a closing line. Every figure is
worked out from data/models.json at render time: gate-passing models only (junior kit, single and utility irons and
shafts left out); fall = lowest new UK price now against the first price we tracked for that model.

    python3 scripts/social_brand_value.py <post-id>      -> social/cards/<post-id>-s1..s5.jpg, prints the figures
"""
import json
import math
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_cards as C  # noqa: E402

ROOT = C.ROOT
SKIP = re.compile(r"single-iron|individual|utility|junior|kids|youth|shaft", re.I)
CATS = (("driver", "Drivers"), ("irons", "Irons"), ("putter", "Putters"))
MIN_MODELS = 3


def figures(models):
    out, first = {}, None
    for t, label in CATS:
        by = defaultdict(list)
        for m in models:
            if m.get("type") != t or not (m.get("gate") or {}).get("passes"):
                continue
            if SKIP.search(f"{m['slug']} {m['name']}"):
                continue
            h = m.get("history") or []
            if len(h) < 2 or not h[0][1]:
                continue
            first = min(first or h[0][0], h[0][0])
            by[m["brand"]].append(1 - float(m["minPrice"]) / float(h[0][1]))
        rows = [(b, round(100 * st.median(v)), len(v), sum(f >= 0.2 for f in v)) for b, v in by.items() if len(v) >= MIN_MODELS]
        rows.sort(key=lambda r: (-r[1], r[0]))
        out[t] = {"label": label, "rows": rows}
    out["since"] = first
    return out


def headline(fig):
    rows = fig["driver"]["rows"]
    big = [r for r in rows if r[2] >= 5] or rows  # lead with a brand that has a handful of models, not a pair
    top = big[0]
    bottom = min(big, key=lambda r: (r[1], -r[2]))  # the steadiest brand with the most models
    return top, bottom


def slide_headline(fig, total):
    top, bottom = headline(fig)
    im = C.backdrop(strength=70)
    d = ImageDraw.Draw(im)
    C.wordmark(im)
    d.text((C.W - 64, 96), f"1/{total}", font=C.font("body", 30), fill=C.SOFT, anchor="rs")
    C.pill(im, "CHRISTMAS BUYERS: READ THIS", C.W / 2, 260, C.GRN, C.WHT, 30)
    a = f"{top[0]} drivers"
    C.centre(d, a.upper(), 420, C.fit(d, a.upper(), "display", 110, C.W - 140), C.WHT)
    n = f"{top[1]}% cheaper"
    C.centre(d, n.upper(), 600, C.fit(d, n.upper(), "display", 190, C.W - 120), C.YEL)
    C.centre(d, "typically, since the autumn.", 760, C.font("body", 40), C.SOFT)
    b = f"{bottom[0]}: {bottom[1]}%."
    C.centre(d, b.upper(), 920, C.fit(d, b.upper(), "display", 150, C.W - 140), C.WHT)
    C.centre(d, "Some brands drop. Some never do. Swipe →", 1110, C.font("body", 36), C.SOFT)
    C.footer(d)
    return im.convert("RGB")


def slide_bars(cat, n, total):
    rows = cat["rows"]
    im, d, top = C._slide_frame("TYPICAL PRICE FALL BY BRAND", f"{cat['label']}", n, total)
    x0, x1, y = 330, C.W - 160, top + 20
    room = (C.H - 200) - y - 40
    step = min(84, room / max(1, len(rows)))
    bh = step * 0.72
    vmax = max(10, math.ceil(max(r[1] for r in rows) / 10) * 10)
    for g in range(10, vmax + 1, 10):  # recessive grid
        gx = x0 + (x1 - x0) * g / vmax
        d.line([gx, y - 10, gx, y + len(rows) * step], fill=C.GRID, width=2)
        d.text((gx, y + len(rows) * step + 14), f"{g}%", font=C.font("body", 24), fill=C.SOFT, anchor="mt")
    for i, (brand, v, cnt, big) in enumerate(rows):
        yy = y + i * step
        d.text((x0 - 20, yy + bh / 2), brand, font=C.fit(d, brand, "body", 34, x0 - 84, 22), fill=C.WHT, anchor="rm")
        col = C.YEL if i < 2 and v > 0 else C.GRN
        if v <= 0:
            d.text((x0 + 4, yy + bh / 2), "no change", font=C.font("body", 30), fill=C.SOFT, anchor="lm")
            continue
        w_ = max(8, (x1 - x0) * v / vmax)
        d.rounded_rectangle([x0, yy, x0 + w_, yy + bh], radius=min(6, w_ / 2), fill=col)
        d.rectangle([x0, yy, x0 + min(8, w_), yy + bh], fill=col)  # square at the baseline, round at the data end
        d.text((x0 + w_ + 14, yy + bh / 2), f"{v}%", font=C.font("body", 34), fill=C.WHT, anchor="lm")
    d.text((64, C.H - 112), "Typical (median) fall in the lowest new UK price since we", font=C.font("body", 26), fill=C.SOFT)
    d.text((64, C.H - 76), "started tracking each model. Brands with 3+ models.", font=C.font("body", 26), fill=C.SOFT)
    return im.convert("RGB")


def slide_close(total):
    im = C.backdrop(strength=60)
    d = ImageDraw.Draw(im)
    C.wordmark(im)
    d.text((C.W - 64, 96), f"{total}/{total}", font=C.font("body", 30), fill=C.SOFT, anchor="rs")
    for ln, y, col in (("BUYING FOR A", 400, C.WHT), ("GOLFER THIS", 540, C.WHT), ("CHRISTMAS?", 680, C.YEL)):
        C.centre(d, ln, y, C.fit(d, ln, "display", 150, C.W - 140), col)
    C.centre(d, "Some brands drop. Some never do.", 860, C.font("body", 44), C.WHT)
    C.centre(d, "Check any club's price history before you buy:", 960, C.font("body", 34), C.SOFT)
    C.pill(im, "golfpriceai.com", C.W / 2, 1060, C.YEL, C.INK, 40)
    return im.convert("RGB")


def build(pid):
    data = json.loads((ROOT / "data" / "models.json").read_text())
    models = data if isinstance(data, list) else data["models"]
    fig = figures(models)
    total = 2 + len(CATS)
    slides = [slide_headline(fig, total)] + [slide_bars(fig[t], i + 2, total) for i, (t, _) in enumerate(CATS)] + [slide_close(total)]
    out = ROOT / "social" / "cards"
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, s in enumerate(slides, 1):
        p = out / f"{pid}-s{i}.jpg"
        s.save(p, "JPEG", quality=92, progressive=True, subsampling=0)
        paths.append(p)
    return paths, fig


if __name__ == "__main__":
    paths, fig = build(sys.argv[1] if len(sys.argv) > 1 else "2026-12-14-mon")
    print(json.dumps({t: fig[t]["rows"] for t, _ in CATS} | {"since": fig["since"], "headline": headline(fig)}, indent=1))
