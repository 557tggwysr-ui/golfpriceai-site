"""Higher or lower? as an arcade game-show film (18 Dec 2026). The old guess video was a still card with a
countdown, which the Editor's motion check flags as STATIC.

Fresh music and look, per John (17 Dec: variety, not the funk track again): an 8-bit chiptune track made for it
(ElevenLabs via agent_music, 'chip' at 128 BPM; the synth band if that's unavailable), and a retro arcade
look (night-purple sky, neon grid floor, cyan and pink buttons). The track's beats are measured, not assumed, and
every change lands on one:

  b0   HIGHER OR LOWER? slams in, the product big on its card
  b2   the line, in its box
  b3   HIGHER, b4 LOWER: the two buttons
  b5   3, b7 2, b9 1: the countdown
  b11  the answer button lights up, b12 the real price, b13 how far under or over the line
  b15  play Par Price every day; the branding joins the last scene
Every word in a shape is centred in it (agent_cine.boxed). The price is read from data/models.json when it renders.

Run: python scripts/guess_film.py <post id> <model slug> <line> <image url>
"""
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_advent as AD  # noqa: E402  (easing)
import agent_cine as C  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
SKY, NIGHT = (34, 14, 70), (12, 6, 34)
CYAN, PINK, LIME, WHITE = (60, 230, 255), (255, 70, 170), (190, 255, 80), (255, 255, 255)
ease = AD._ease
SR = 44100


# ---------------------------------------------------------------- the music and its beats
def make_track(wav, secs=13.0, bpm=128, seed="guess"):
    import numpy as np
    track = None
    try:
        import agent_music
        track = agent_music.compose("chip", secs, SR, np, bpm=bpm)
    except Exception as e:
        print("guess film: ElevenLabs skipped:", e)
    if track is None:  # the in-house band, so there is always music
        import agent_audio as A
        A.soundtrack("guess", {"music": "chip"}, secs, wav, seed=seed)
        return wav
    x = track[: int(secs * SR)]
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    return wav


def beat_grid(wav, bpm=128):
    """The first beat and the beat length, measured. librosa's beat tracker when it's installed (19 Dec 2026: the
    video toolkit upgrade), else the in-house one below."""
    try:
        import numpy as np
        import librosa
        y, sr = librosa.load(str(wav), sr=22050, mono=True)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr, start_bpm=bpm, units="time")
        tempo = float(np.atleast_1d(tempo)[0])
        if len(beats) >= 8 and 0.8 * bpm <= tempo <= 1.25 * bpm:
            step = float(np.median(np.diff(beats)))
            print(f"guess film: librosa beat every {step:.3f}s ({60 / step:.1f} BPM), first at {beats[0]:.2f}s")
            return float(beats[0]), step
    except Exception as e:  # not installed, or an odd track: fall back
        print("guess film: librosa skipped:", e)
    return _beat_grid_own(wav, bpm)


def _beat_grid_own(wav, bpm=128):
    """The in-house detector: an onset envelope (rises in 10 ms energy), then the tempo near the asked BPM and the
    phase whose grid lands on the most energy over the first 8 seconds."""
    import numpy as np
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(axis=1)
    hop = int(sr * 0.01)
    n = len(x) // hop
    e = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    env = np.maximum(0, np.diff(e, prepend=e[0]))
    env = env / (env.max() or 1)
    best = (0, 0.5, 60 / bpm)
    for tempo in np.arange(bpm - 8, bpm + 8.01, 0.5):
        step = 60 / tempo
        for ph in np.arange(0, step, 0.01):
            idx = (np.arange(ph, min(8.0, len(env) * 0.01), step) / 0.01).astype(int)
            idx = idx[idx < len(env)]
            score = env[idx].sum() + 0.5 * sum(env[max(0, i - 1):i + 2].max() for i in idx[:4])
            if score > best[0]:
                best = (score, float(ph), float(step))
    print(f"guess film: beat every {best[2]:.3f}s ({60 / best[2]:.1f} BPM), first at {best[1]:.2f}s")
    return best[1], best[2]


# ---------------------------------------------------------------- the look
def arcade_bg():
    """A night-purple sky with a glowing horizon and a neon grid floor (drawn once; the floor scrolls)."""
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(0, H, 4):
        k = y / H
        d.rectangle([0, y, W, y + 4], fill=(int(NIGHT[0] + (SKY[0] - NIGHT[0]) * k), int(NIGHT[1] + (SKY[1] - NIGHT[1]) * k), int(NIGHT[2] + (SKY[2] - NIGHT[2]) * k), 255))
    g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([-60, 1300 // 4 - 60, W // 4 + 60, 1300 // 4 + 60], fill=PINK + (120,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR))
    return im


def grid_floor(im, t):
    d = ImageDraw.Draw(im)
    top, vx = 1330, W / 2
    for i in range(-12, 13):  # lines running to the horizon
        d.line([(vx + i * 30, top), (vx + i * 260, H)], fill=CYAN + (110,), width=3)
    for j in range(12):  # rows scrolling towards us
        k = ((j + (t * 2.2) % 1) / 12) ** 2
        y = top + (H - top) * k
        d.line([(0, y), (W, y)], fill=CYAN + (int(60 + 120 * k),), width=3)


def product_card(img, size=560):
    c = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([0, 0, size - 1, size - 1], 44, fill=WHITE + (255,), outline=CYAN + (255,), width=10)
    if img is not None:
        p = ImageOps.contain(img.convert("RGB"), (size - 80, size - 80), Image.LANCZOS)
        c.paste(p, ((size - p.width) // 2, (size - p.height) // 2))
    return c


def place(im, c, cx, cy, scale, glow=None):
    x = c if scale == 1 else c.resize((max(1, int(c.width * scale)), max(1, int(c.height * scale))), Image.BILINEAR)
    if glow:
        g = Image.new("RGBA", (x.width // 4 + 20, x.height // 4 + 20), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([10, 10, 10 + x.width // 4, 10 + x.height // 4], 12, fill=glow + (200,))
        g = g.filter(ImageFilter.GaussianBlur(8)).resize((x.width + 80, x.height + 80), Image.BILINEAR)
        im.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2)))
    im.alpha_composite(x, (int(cx - x.width / 2), int(cy - x.height / 2)))


def button(im, box, label, colour, lit, t, size=86):
    x0, y0, x1, y1 = box
    if lit:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([x0 - 24, y0 - 24, x1 + 24, y1 + 24], 50, fill=colour + (int(150 + 80 * abs(math.sin(t * 9))),))
        im.alpha_composite(g.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR))
    C.boxed(im, box, [(label, size, (16, 8, 30) if lit else colour, 0)], 9.0,
            fill=(colour + (255,)) if lit else (20, 10, 44, 235), outline=colour + (255,), radius=40)


def money(v):
    return f"£{v:,.2f}".replace(".00", "")


# ---------------------------------------------------------------- the film
def frames(price, line, name, img, b0, step):
    def b(k):
        return b0 + step * k

    bg = arcade_bg()
    card = product_card(img, 380)  # everything below sits in the platforms' safe zone (20 Dec 2026)
    lower = price < line
    gap = abs(line - price)
    end = b(18) + 0.2

    def at(t):
        im = bg.copy()
        grid_floor(im, t)
        pulse = 1 + 0.03 * max(0.0, 1 - ((t - b0) % step) / 0.12) if t >= b0 else 1  # a little kick on every beat
        place(im, card, W / 2, 625, (0.75 + 0.25 * ease(t / 0.18)) * pulse, glow=CYAN)
        C.boxed(im, (192, 300, 888, 405), [("HIGHER OR LOWER?", 72, WHITE, 0)], t - b(0), fill=(20, 10, 44, 235), outline=PINK + (255,))
        if t >= b(1) and t < b(15):
            C.kinetic_lines(im, name.upper(), 868, 38, t - b(1), colour=WHITE)
        if t < b(15):
            if t >= b(13):  # the gap takes the line's place
                C.boxed(im, (300, 915, 780, 1000), [(f"{money(gap)} {'UNDER' if lower else 'OVER'} THE LINE", 40, WHITE, 0)], t - b(13), fill=(20, 10, 44, 235), outline=WHITE + (255,))
            elif t >= b(2):
                C.boxed(im, (300, 915, 780, 1000), [(f"THE LINE: {money(line)}", 48, LIME, 0)], t - b(2), fill=(20, 10, 44, 235), outline=LIME + (255,))
            reveal = t >= b(11)
            if t >= b(3):
                button(im, (300, 1020, 530, 1115), "HIGHER", CYAN, reveal and not lower, t, size=58)
            if t >= b(4):
                button(im, (550, 1020, 780, 1115), "LOWER", PINK, reveal and lower, t, size=58)
            for k, n in ((5, "3"), (7, "2"), (9, "1")):
                if b(k) <= t < b(k + 2):
                    C.boxed(im, (W / 2 - 70, 1135, W / 2 + 70, 1245), [(n, 90, WHITE, 0)], t - b(k), fill=(20, 10, 44, 235), outline=WHITE + (255,))
            if t >= b(12):
                C.boxed(im, (300, 1135, 780, 1245), [(money(price), 90, WHITE, 0)], t - b(12), fill=PINK + (255,) if lower else CYAN + (255,), outline=WHITE + (255,))
            return im
        C.boxed(im, (300, 880, 780, 1070), [("PLAY PAR PRICE", 62, LIME, 0), ("A NEW GUESS EVERY DAY", 34, WHITE, 0.1)], t - b(15),
                fill=(20, 10, 44, 235), outline=LIME + (255,))
        p = Image.new("RGBA", (W, 140), (0, 0, 0, 0))  # the branding joins the last scene, at the foot of the safe zone
        ImageDraw.Draw(p).rectangle([0, 0, W, 140], fill=NIGHT + (225,))
        im.alpha_composite(p, (0, 1118))
        C.kinetic(im, "GOLFPRICEAI.COM", 1172, 72, t - b(16), colour=CYAN)
        C.kinetic(im, "FULL SWING. NOT FULL PRICE.", 1228, 30, t - b(16) - 0.15, colour=PINK)
        return im
    return at, end


def main(pid, slug, line, image, fetch=None):
    if fetch is None:
        from agent_content import fetch_image as fetch
    m = {x["slug"]: x for x in json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]}[slug]
    price, line = float(m["minPrice"]), float(line)
    if abs(line - price) < 10:  # keep it a real guess: a line well clear of the price
        line = round(price * 1.3 / 5) * 5
    out = ROOT / "social-videos" / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    make_track(wav)
    b0, step = beat_grid(wav)
    at, dur = frames(price, line, m["name"], fetch(image), b0, step)
    silent = out.with_name(out.stem + ".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    cover = None
    for i in range(int(dur * FPS)):
        t = i / FPS
        im = at(t).convert("RGB")
        if abs(t - (b0 + step * 6)) < 0.5 / FPS:  # the cover: the question, the line and both buttons, no answer
            cover = im.copy()
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", f"afade=t=out:st={dur - 0.5:.2f}:d=0.5,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", str(out)], check=True)
    silent.unlink()
    wav.unlink(missing_ok=True)
    if cover is not None:
        cover.save(ROOT / "social" / "thumbs" / f"{pid}.jpg", quality=92)
        cover.crop((0, 100, W, 1450)).save(ROOT / "social" / "cards" / f"{pid}.jpg", quality=92)
    print("guess film:", pid, m["name"], price, "line", line)
    return {"name": m["name"], "price": price, "line": line, "lower": price < line}


if __name__ == "__main__":
    main(*sys.argv[1:5])
