"""'Golfer truths' as a HyperFrames film (19 Dec 2026, the video toolkit trial John approved).

Template: video/templates/truth-balls/index.html. Expectation v reality: "how many balls I think I need" (three
drop neatly), "how many I actually need" (fourteen rain onto the course, the counter racing), the deadpan line,
then the product, its price and a dozen balls popping into place, with the branding on the last scene.

Fresh music and look, per John's variety rule: light jovial ukulele and whistle ('ukulele', ElevenLabs via
agent_music; the synth band if that's unavailable) on a sunny on-course look in the Luckiest Guy face. The beats are measured with librosa and
every move lands on one. Prices come from data/models.json when it renders.

Run: python scripts/hf_truth_film.py <post id> <model slug> <image url> "<setup>" "<deadpan>"
"""
import html
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hf_render  # noqa: E402
import catalogue  # reads and writes data/products.json

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = {"cartoon": ROOT / "video" / "templates" / "truth-balls", "photo": ROOT / "video" / "templates" / "truth-photo"}
LIB = ROOT / "assets" / "social" / "library"
FONTS = ROOT / "assets" / "fonts"
SR = 44100
THINK, NEED = 3, 24
BPM, STYLE = 104, "ukulele"  # John, 19 Dec: the oompah brass was over the top; jovial but gentle


def money(v):
    return f"£{v:,.2f}".replace(".00", "")


def lines_html(text, highlight=()):
    """Up to three short lines, each a .line the template splits into words; highlighted words in gold."""
    words, lines, cur = text.upper().split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > 16 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    out = []
    for ln in lines:
        cls = "line hl" if any(h in ln for h in highlight) else "line"
        out.append(f'<span class="{cls}">{html.escape(ln)}</span>')
    return "".join(out)


def make_music(wav, secs):
    import numpy as np
    track = None
    try:
        import agent_music
        track = agent_music.compose(STYLE, secs, SR, np, bpm=BPM)
    except Exception as e:
        print("truth film: ElevenLabs skipped:", e)
    if track is None:
        import agent_audio as A
        A.soundtrack("truth", {"music": STYLE}, secs, wav, seed="truth-balls")
        return
    x = track[: int(secs * SR)]
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def grain(path, size=512):
    """A tile of soft film grain (fixed seed, so every render matches)."""
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(7)
    n = (128 + rng.normal(0, 46, (size, size))).clip(0, 255).astype("uint8")
    Image.fromarray(n, "L").convert("RGB").save(path)


def pack_size(m):
    """How many balls are in the pack behind today's lowest price, if the listing says."""
    import re
    ids = set(m.get("listingIds") or [])
    for p in catalogue.read(ROOT / "data" / "products.json")["products"]:
        if p["id"] in ids and p.get("source") == m.get("minRetailer"):
            k = re.search(r"(\d+)[ -]?(?:ball )?pack|pack of (\d+)", f"{p.get('name')} {str(p.get('image')).replace('_', ' ')}", re.I)
            if k:
                return int(k.group(1) or k.group(2))
    return None


def trimmed(img):
    """The photo without its empty border, on a rounded white card if it isn't cut out, so the product fills its space."""
    from PIL import Image, ImageChops, ImageDraw
    im = img.convert("RGBA")
    flat = Image.new("RGBA", im.size, (255, 255, 255, 255))
    flat.alpha_composite(im)
    box = ImageChops.difference(flat.convert("L"), Image.new("L", im.size, 255)).point(lambda v: 255 if v > 14 else 0).getbbox()
    if not box:
        return im
    if im.getchannel("A").resize((9, 9)).getpixel((0, 4)) < 40:  # a real cut-out: just lose the empty edges
        return im.crop(im.getchannel("A").getbbox())
    im, w, h = im.crop(box), box[2] - box[0], box[3] - box[1]
    W, H = int(max(w * 1.14, h * 1.18 * 696 / 440)), 0
    H = int(W * 440 / 696)
    card = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    card.alpha_composite(im, ((W - w) // 2, (H - h) // 2))
    k = Image.new("L", (W * 2, H * 2), 0)
    ImageDraw.Draw(k).rounded_rectangle([0, 0, W * 2 - 1, H * 2 - 1], int(W * 0.12), fill=255)
    card.putalpha(k.resize((W, H), Image.LANCZOS))
    return card


def build(pid, slug, image, setup, deadpan, fetch=None, beats=None, music=True, keep=False, style="cartoon"):
    if fetch is None:
        from agent_content import fetch_image as fetch
    m = {x["slug"]: x for x in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]}[slug]
    price = float(m["minPrice"])
    shops = int(m.get("listingCount") or 1)
    note = "LOWEST UK PRICE WE TRACK" if shops > 1 else "THE UK PRICE WE TRACK"
    pack = pack_size(m)
    if pack and pack != 12:  # the photo says 15 and the price says a dozen: say how we got there (the Editor, 26 Dec 2026)
        note = f"WORKED OUT FROM A {pack}-PACK"
    out = ROOT / "social-videos" / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    if music:
        make_music(wav, 15.0)
        import guess_film
        b0, s = guess_film.beat_grid(wav, BPM)
    else:
        b0, s = beats or (0.5, 60 / BPM)
    dur = round(b0 + s * 23, 2)  # the branding holds over 2 s (hyperframes check: line_unread)

    comp = ROOT / "video" / "compositions" / pid
    if comp.exists():
        shutil.rmtree(comp)
    shutil.copytree(TEMPLATES[style], comp)
    for f in ("LuckiestGuy-Regular.ttf", "Inter-SemiBold.otf"):
        shutil.copy(FONTS / f, comp / f)
    if style == "photo":  # John's photos (19 Dec 2026): the golden-hour tee, the fairway, a real ball; and film grain
        shutil.copy(LIB / "bg-tee-golden.jpg", comp / "bg-tee-golden.jpg")
        shutil.copy(LIB / "bg-fairway-green.jpg", comp / "bg-fairway-green.jpg")
        shutil.copy(LIB / "ball-macro.png", comp / "ball.png")
        grain(comp / "grain.png")
    img = fetch(image) if image else None
    if img is not None:
        if style == "photo":  # cut out, so the product stands on the grass rather than sitting on a white card
            try:
                import agent_cards
                img = agent_cards.cutout(img)
            except Exception as e:
                print("truth film: cut-out skipped:", e)
        if style == "photo":
            img = trimmed(img)
        img.convert("RGBA").save(comp / "product.png")
    else:
        from PIL import Image
        Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(comp / "product.png")
    page = (comp / "index.html").read_text(encoding="utf-8")
    fills = {"{{DUR}}": f"{dur}", "{{B0}}": f"{b0:.4f}", "{{S}}": f"{s:.4f}", "{{NEED}}": str(NEED), "{{THINK}}": str(THINK),
             "{{SETUP_HTML}}": lines_html(setup, ("THINK",)), "{{REALITY_HTML}}": lines_html("How many I actually need", ("ACTUALLY",)),
             "{{DEADPAN}}": html.escape(deadpan), "{{NAME}}": html.escape(m["name"].upper()), "{{PRICE}}": money(price),
             "{{PRICE_NOTE}}": note}
    for k, v in fills.items():
        page = page.replace(k, v)
    (comp / "index.html").write_text(page, encoding="utf-8")

    silent = out.with_name(out.stem + ".silent.mp4")
    hf_render.render(comp, silent, quality="looks")
    if music and wav.exists():
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=out:st={dur - 0.5:.2f}:d=0.5,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
        wav.unlink(missing_ok=True)
    else:
        silent.replace(out)
    # the cover: the price and the product, with the joke's question above; the 4:5 card from its middle
    thumb = ROOT / "social" / "thumbs" / f"{pid}.jpg"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{b0 + s * 18:.2f}", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(thumb)], check=True)
    from PIL import Image, ImageDraw, ImageFont
    from agent_content import thumb_text  # two to four words from the joke itself, on the clear grass under the price
    words, im = thumb_text({"hook": setup}, "truth").upper(), Image.open(thumb).convert("RGB")
    size = 130
    while size > 70 and ImageFont.truetype(str(FONTS / "LuckiestGuy-Regular.ttf"), size).getlength(words) > 800:
        size -= 4
    ImageDraw.Draw(im).text((540, 1150), words, font=ImageFont.truetype(str(FONTS / "LuckiestGuy-Regular.ttf"), size), fill="#ffffff",
                            anchor="mm", stroke_width=9, stroke_fill="#14301b")
    im.save(thumb, quality=92)
    Image.open(thumb).convert("RGB").crop((0, 180, 1080, 1530)).save(ROOT / "social" / "cards" / f"{pid}.jpg", quality=92)
    if not keep:
        shutil.rmtree(comp, ignore_errors=True)  # the filled page is rebuilt from the template each time
    print("truth film:", pid, m["name"], price, f"{60 / s:.1f} BPM")
    return {"name": m["name"], "price": price, "shops": shops}


if __name__ == "__main__":
    build(*sys.argv[1:6])
