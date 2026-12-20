"""The Price Is Wrong (John, 12 Dec 2026; EP1 Sat 2 Jan 2027): the Fourball cast's weekly game show, made on John's
reusable set (assets/social/library/*-pw-*.jpg, set-wide.jpg) with HyperFrames (video/templates/price-is-wrong).

One real product. Big Dave, Gaz and Kev write a guess each on their boards (the running gags: Dave's is wild, Gaz
always guesses high, Kev is suspiciously close). Viewers guess in the comments, then Phil shows today's lowest UK
price and the closest wins. Everyone wins sometimes: the winner rotates by episode and the guesses are built round
the real price so the result falls out of it. The guesses are the characters', never a price claim; the real price
always comes from data/models.json on the day the episode is made.

    import price_is_wrong as PW
    PW.build("2027-01-02-pwep", 1, model, image_path)
"""
import html
import shutil
import subprocess
import wave
from pathlib import Path

import hf_render

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "video" / "templates" / "price-is-wrong"
LIB = ROOT / "assets" / "social" / "library"
FONTS = ROOT / "assets" / "fonts"
SR = 44100
BPM = 112
KEY = {"Big Dave": "dave", "Gaz": "gaz", "Kev": "kev"}
# Kinds of kit, in turn, episode by episode (the planner's variety rule may skip one)
KINDS = ["driver", "putter", "gps-watch", "rangefinder", "bag", "irons", "electric-trolley", "wedge", "hybrid", "ball"]
# who wins, by episode: (winner, guess as a multiple of the real price for Dave, Gaz, Kev)
ROTA = [("Kev", 2.3, 1.4, 1.04), ("Gaz", 0.35, 1.12, 0.62), ("Big Dave", 0.97, 1.45, 1.6)]
KIT_WORD = {"driver": "DRIVER", "putter": "PUTTER", "gps-watch": "GPS WATCH", "rangefinder": "RANGEFINDER", "bag": "BAG",
            "irons": "IRON SET", "electric-trolley": "TROLLEY", "wedge": "WEDGE", "hybrid": "HYBRID", "ball": "BOX OF BALLS"}
GAGS = {"Big Dave": "Very sure of himself.", "Gaz": "Here we go again.", "Kev": "Cheeky."}
LOSER = {"Big Dave": "Big Dave said {g}. Bold.", "Gaz": "Gaz said {g}. He paid that last week.", "Kev": "Kev said {g}. Still laughing."}


def money(v):
    v = round(float(v), 2)
    return f"£{v:,.0f}" if v == int(v) else f"£{v:,.2f}"


def nice(v):
    step = 1 if v < 50 else 5 if v < 200 else 10 if v < 1000 else 50
    return float(max(step, round(v / step) * step))


def guesses(price, ep):
    winner, kd, kg, kk = ROTA[(ep - 1) % len(ROTA)]
    g = {"Big Dave": nice(price * kd), "Gaz": nice(price * kg), "Kev": nice(price * kk)}
    off = {w: abs(v - price) for w, v in g.items()}
    win = min(off, key=off.get)  # the result falls out of the numbers
    lose = max(off, key=off.get)
    return g, win, lose


def mix_sfx(wav, hits, quiet=()):
    """Adds the game-show sounds on top of the music: hits = [(seconds, sound array)]. quiet = [(from, to)]: the
    music drops out to silence there (John, 20 Dec 2026: silence just before the reveal makes it land harder)."""
    import numpy as np
    with wave.open(str(wav)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767
    for a, b in quiet:
        i, j, r = int(a * SR), int(b * SR), int(.04 * SR)
        g = np.ones(len(x))
        g[max(0, i):max(0, j)] = 0
        if 0 < i < len(x):
            g[max(0, i - r):i] = np.linspace(1, 0, i - max(0, i - r))
        if 0 < j < len(x):
            k = min(len(x), j + r); g[j:k] = np.linspace(0, 1, k - j)
        x = x * g
    for t, s in hits:
        i = int(t * SR)
        if 0 <= i < len(x):
            n = min(len(s), len(x) - i)
            x[i:i + n] += s[:n] * 0.9
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def build(pid, ep, model, image, out_dir=None, music=True):
    """Renders social-videos/<pid>.mp4 plus its cover (social/thumbs) and feed card (social/cards). image: the
    product photo (a path), shown on the big screen and on a white card. Returns the episode's facts."""
    from PIL import Image
    import carousel_pro as CP
    price = float(model["minPrice"])
    g, win, lose = guesses(price, ep)
    out = Path(out_dir or ROOT / "social-videos") / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    b0, s = 0.45, 60 / BPM
    if music:
        import carousel_hook_film as HF
        HF.make_music(wav, 20.0, "gameshow")
        try:
            import guess_film
            b0, s = guess_film.beat_grid(wav, BPM)
        except Exception as e:
            print("price is wrong: beat grid skipped:", e)
    while b0 > s:
        b0 -= s
    dur = round(b0 + s * 34, 2)
    comp = ROOT / "video" / "compositions" / pid
    if comp.exists():
        shutil.rmtree(comp)
    shutil.copytree(TEMPLATE, comp)
    for f in ("LuckiestGuy-Regular.ttf", "Poppins-Bold.ttf", "Inter-SemiBold.otf"):
        shutil.copy(FONTS / f, comp / f)
    for f in ("set-wide", "phil-pw-card", "phil-pw-point", "phil-pw-shrug"):
        shutil.copy(LIB / f"{f}.jpg", comp / f"{f}.jpg")
    for w in KEY:
        CP.board_photo(LIB / f"{KEY[w]}-pw-board.jpg", money(g[w]), comp / f"board-{KEY[w]}.jpg")
    shutil.copy(LIB / f"{KEY[win]}-pw-win.jpg", comp / "win.jpg")
    shutil.copy(LIB / f"{KEY[lose]}-pw-lose.jpg", comp / "lose.jpg")
    if image and Path(image).exists():
        Image.open(image).convert("RGBA").save(comp / "product.png")
    else:
        Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(comp / "product.png")
    name = model["name"]
    page = (comp / "index.html").read_text(encoding="utf-8")
    fills = {"{{DUR}}": f"{dur}", "{{B0}}": f"{b0:.4f}", "{{S}}": f"{s:.4f}", "{{EP}}": str(ep),
             "{{NAME}}": html.escape(name), "{{KIT}}": KIT_WORD.get(model.get("type"), "KIT"), "{{PRICE}}": money(price), "{{WINNER}}": html.escape(win.upper()),
             "{{LOSER_LINE}}": html.escape(LOSER[lose].format(g=money(g[lose]))),
             "{{GAG_DAVE}}": GAGS["Big Dave"], "{{GAG_GAZ}}": GAGS["Gaz"], "{{GAG_KEV}}": GAGS["Kev"]}
    for k, v in fills.items():
        page = page.replace(k, v)
    (comp / "index.html").write_text(page, encoding="utf-8")
    silent = out.with_name(out.stem + ".silent.mp4")
    hf_render.render(comp, silent, quality="looks")
    if music and wav.exists():
        try:
            import agent_audio as A
            at = lambda n: b0 + s * n
            # a riser under "Your guess?" that cuts dead into a beat of silence, then the price lands on the ta-da
            rise = A.riser(at(20) - at(17.5))
            mix_sfx(wav, [(at(1), A.rimshot()), (at(2), A.thwack(True)), (at(3), A.thwack(True)), (at(4), A.chime()),
                          (at(17.5), rise), (at(22), A.tada()), (at(25), A.tada())], quiet=[(at(20), at(22))])
        except Exception as e:
            print("price is wrong: sound effects skipped:", e)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=out:st={dur - 0.8:.2f}:d=0.8,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
        wav.unlink(missing_ok=True)
    else:
        silent.replace(out)
    # the cover: the hook, the question over the product and the three guesses (inside the 4:5 grid crop)
    thumb = ROOT / "social" / "thumbs" / f"{pid}.jpg"
    thumb.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{b0 + s * 3.7:.2f}", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(thumb)], check=True)
    card = ROOT / "social" / "cards" / f"{pid}.jpg"
    card.parent.mkdir(parents=True, exist_ok=True)
    Image.open(thumb).convert("RGB").crop((0, 285, 1080, 1635)).save(card, quality=92)
    shutil.rmtree(comp, ignore_errors=True)
    print(f"price is wrong: EP{ep} {name} {money(price)}; guesses {g}; {win} wins, {lose} furthest; {dur}s")
    return {"price": price, "guesses": g, "winner": win, "loser": lose, "dur": dur}
