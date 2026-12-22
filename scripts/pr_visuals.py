"""The visual check on a pull request (John, 22 Dec 2026): when a PR changes the code behind a video or carousel
format, render stills of that format from fixed test data, draw the safe zone on them, run the format's own quality
checks, and put a contact sheet on the PR. So "this changes Door covers like this" is seen before merging.

    python scripts/pr_visuals.py <base sha>      # writes pr-visuals/*.jpg and pr-visuals.md

Fixed test data on purpose: long product names, long headlines, the worst cases the Editor has caught.
"""
import math
import subprocess
import sys
import traceback
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "pr-visuals"
sys.path.insert(0, str(ROOT / "scripts"))

LONG_NAME = "Odyssey Tri-Hot 5K Triple Wide Double Bend Putter"
LONG_TITLE = "Winter golf: why your ball goes shorter in the cold"


def guides(im, kind):
    """The safe zone, drawn on the still: red lines where words must not cross."""
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    W, H = im.size
    if kind == "reel":  # 1080x1920: 288-1248 down, 120-888 across, 120-780 below 840
        sx, sy = W / 1080, H / 1920
        red = (255, 40, 60)
        for y in (288, 1248):
            d.line([(0, y * sy), (W, y * sy)], fill=red, width=3)
        d.line([(120 * sx, 288 * sy), (120 * sx, 1248 * sy)], fill=red, width=3)
        d.line([(888 * sx, 288 * sy), (888 * sx, 840 * sy)], fill=red, width=3)
        d.line([(780 * sx, 840 * sy), (780 * sx, 1248 * sy)], fill=red, width=3)
        d.line([(780 * sx, 840 * sy), (888 * sx, 840 * sy)], fill=red, width=3)
    else:  # carousels: 64px clear of every edge
        d.rectangle([64, 64, W - 64, H - 64], outline=(255, 40, 60), width=3)
    return im


def sheet(frames, name, labels=None):
    """A row of stills, each 270px wide, labelled."""
    OUT.mkdir(exist_ok=True)
    w = 270
    th = [f.resize((w, int(f.height * w / f.width))) for f in frames]
    h = max(t.height for t in th)
    s = Image.new("RGB", (w * len(th) + 8 * (len(th) - 1), h + 34), (20, 24, 22))
    d = ImageDraw.Draw(s)
    try:
        fnt = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"), 18)
    except OSError:
        fnt = None
    for i, t in enumerate(th):
        x = i * (w + 8)
        s.paste(t, (x, 34))
        if labels:
            d.text((x + 6, 6), labels[i], fill=(240, 240, 230), font=fnt)
    p = OUT / f"{name}.jpg"
    s.save(p, quality=82)
    return p


# ---------------------------------------------------------------- the formats
def advent():
    import agent_advent as A
    s = {"door": 22, "name": LONG_NAME, "price_text": "£329", "_img": Image.new("RGB", (500, 500), (190, 70, 60)),
         "_thumbs": {k: Image.new("RGB", (300, 300), (60, 90 + k * 6, 150)) for k in range(1, 22)}}
    ts = [0.6, 2.6, 3.6, 5.0, 8.0, 10.0]
    return [guides(A.style_advent(t, s, None, None, None)[0], "reel") for t in ts], [f"{t}s" for t in ts], []


def brush_carousel():
    import agent_brush as B
    slides = [{"title": LONG_TITLE, "body": "Save this before your next frosty round"},
              {"title": "Cold air is thicker", "body": "Denser air drags on the ball, so it flies a few yards shorter.", "kicker": "1"},
              {"title": "Your ball is colder", "body": "A cold ball is firmer and comes off the face slower.", "kicker": "2",
               "product": {"name": LONG_NAME, "price": "£329"}},
              {"title": "Save this for later", "body": "Follow for more."}]
    bg = ROOT / "assets" / "photos" / "covers" / "frost-fairway.jpg"
    paths, probs = B.carousel(OUT / "tmp", "pr", slides, bg=str(bg) if bg.exists() else None)
    return [guides(Image.open(p), "carousel") for p in paths], [f"slide {i + 1}" for i in range(len(paths))], probs


def data_carousel():
    import json
    from datetime import date
    import agent_cards as AC
    ms = json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]
    fig = AC.data_figures(ms, date.today(), ())
    shot = Image.new("RGB", (600, 600), (235, 235, 235))
    ims = [AC.stat_slide(fig), AC.stat_slide(fig, shot), AC.bars_slide(fig)]
    return [guides(i, "carousel") for i in ims], ["count cover", "count + photo", "bars"], []


def price_story():
    import price_story as PS
    m = PS.pick_check(PS.models())
    at, dur, _ = PS.drop_frames(m, None)
    ts = [0.5, 1.5, 2.5, 4.0, 6.0, 8.0]
    return [guides(at(PS.b(k)).convert("RGB"), "reel") for k in ts], [f"beat {k}" for k in ts], []


def heist():
    import json
    import tempfile
    import agent_heist as HH
    eps = json.loads((ROOT / "data" / "heist-episodes.json").read_text(encoding="utf-8"))["episodes"]
    ep = eps[-1]
    segs = HH.plan(ep, "", Path(tempfile.mkdtemp()))
    segs = segs[0] if isinstance(segs, tuple) else segs
    end = max(b for _, a, b, *_ in segs)
    ts = [0.3, end * .15, end * .35, end * .55, end * .75, end - 0.5]
    return [guides(HH.frame_at(ep, segs, t).convert("RGB"), "reel") for t in ts], [f"{t:.1f}s" for t in ts], []


def zero_fix():
    import zero_fix as ZF
    import subprocess as sp
    frames, labels = [], []
    for ep, fn in ((1, ZF.build_ball), (2, ZF.build_sway)):
        fn(f"pr-zfix-{ep}", ep, out_dir=OUT / "tmp", music=False)
        v = OUT / "tmp" / f"pr-zfix-{ep}.mp4"
        for t in (0.3, 3.0, 6.0, 9.0):
            j = OUT / "tmp" / f"z{ep}-{t}.jpg"
            sp.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(v), "-frames:v", "1", str(j)], check=True)
            frames.append(guides(Image.open(j), "reel"))
            labels.append(f"EP{ep} {t}s")
    return frames, labels, []


# which files feed which format
FORMATS = [
    ("Advent door film", ("scripts/agent_advent.py", "scripts/agent_cine.py"), advent),
    ("Tips carousel", ("scripts/agent_brush.py",), brush_carousel),
    ("Data carousel", ("scripts/agent_cards.py",), data_carousel),
    ("Price-drop film", ("scripts/price_story.py", "scripts/agent_cine.py"), price_story),
    ("His & Hers", ("scripts/agent_heist.py", "data/heist-episodes.json"), heist),
    ("The £0 Fix", ("scripts/zero_fix.py", "video/templates/zero-fix-"), zero_fix),
]


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    r = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT, capture_output=True, text=True)
    changed = r.stdout.split()
    force = "--all" in sys.argv
    lines, made = [], []
    for name, feeds, fn in FORMATS:
        if not force and not any(c.startswith(f) for c in changed for f in feeds):
            continue
        try:
            frames, labels, probs = fn()
            p = sheet(frames, name.lower().replace(" ", "-").replace("&", "and").replace("£", ""), labels)
            made.append((name, p))
            lines.append(f"- **{name}**: " + ("✅ its own checks pass" if not probs else "❌ " + "; ".join(probs)))
        except Exception as e:
            traceback.print_exc()
            lines.append(f"- **{name}**: ⚠️ couldn't render a test still ({type(e).__name__}: {str(e)[:120]})")
    if not lines:
        lines = ["- No video or carousel code changed, so nothing to render."]
    md = "**Visual check** (test stills, red lines = the safe zone):\n" + "\n".join(lines)
    (ROOT / "pr-visuals.md").write_text(md + "\n", encoding="utf-8")
    (ROOT / "pr-visuals.list").write_text("\n".join(f"{n}\t{p.relative_to(ROOT)}" for n, p in made) + "\n", encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
