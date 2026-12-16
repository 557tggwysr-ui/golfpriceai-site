"""Door 25: the Golf Advent Calendar's Christmas Day finale (16 Dec 2026).

John (13 Dec): "a big Christmas Day reveal to finish the advent series". The calendar has 24 doors; on Christmas
morning a 25th, bigger door rises under it and opens on the North Pole hole (Wild Nine), free to play that day.

  0.0  climax first: the golden Door 25, light leaking round its edges, "THERE'S ONE MORE DOOR"
  1.6  the calendar: all 24 doors fly open in turn, faster and faster, each on its product
  8.6  the calendar lifts away; Door 25 rises into its place
 11.0  it swings open; gold light floods out; white flash into the snow globe
 12.4  the North Pole hole (its cover art), then 4.5 s of real play from the teaser
 19.6  Merry Christmas, the link

Run: python scripts/advent_finale.py [out.mp4]   (default social-videos/2026-12-25-door25.mp4, plus its cover)
Product photos are fetched from the doors' image URLs, so it runs on GitHub (mode 'door25'), not offline.
"""
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_advent as AD  # noqa: E402
import agent_cine as C  # noqa: E402

ROOT = AD.ROOT
W, H, FPS = 1080, 1920, 30
DUR = 23.0
GOLD, CREAM = AD.GOLD, AD.CREAM
BG = (8, 20, 12)
NP_COVER = ROOT / "assets" / "social" / "launch" / "north-pole-hole-cover.jpg"
NP_TEASER = ROOT / "assets" / "social" / "launch" / "north-pole-hole-teaser.mp4"
PLAY_FROM, PLAY_LEN = 8.4, 4.6  # the teaser's one clean run of play (no title cards): into the globe, onto the green
LINK = "golfpriceai.com/play/wild-nine"

T_RECAP, T_RISE, T_OPEN, T_FLASH, T_PLAY, T_END = 1.6, 8.6, 11.0, 12.1, 14.9, 19.6
DOOR_W, DOOR_H = 640, 900
ease = AD._ease


def door_times():
    """When each of doors 1-24 opens: slow at first, then a rush (intervals shrink)."""
    a, b = T_RECAP + 0.35, T_RISE - 0.6
    return {n: a + (b - a) * (1 - math.cos(math.pi / 2 * (n - 1) / 23)) ** 0.75 for n in range(1, 25)}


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
    """What's behind the door: the North Pole hole's snow globe."""
    key = ("in", w, h)
    if key not in _door_cache:
        _door_cache[key] = ImageOps.fit(Image.open(NP_COVER).convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.52)).convert("RGBA")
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


# ---------------------------------------------------------------- the frames
def frame_at(t, thumbs, play):
    if t < T_RECAP:  # climax first: the golden door, rattling, light leaking out
        im = Image.new("RGBA", (W, H), BG + (255,))
        z = 1.0 + 0.05 * ease(t / T_RECAP)
        draw_door(im, W / 2, 1040, 1.12 * z, 0, t, shake=6 if 0.5 < t % 0.9 < 0.75 else 0)
        AD._snow(im, t)
        C.kinetic(im, "THERE'S ONE", 190, 104, t - 0.05, colour=CREAM)
        C.kinetic(im, "MORE DOOR", 310, 128, t - 0.2, colour=GOLD)
        return im
    if t < T_RISE + 0.9:  # the 24 doors fly open, then the calendar lifts away
        times = door_times()
        opened = sum(1 for n in range(1, 25) if t >= times[n])
        base, sc, dy = AD.base_frame(opened + 1, 25, thumbs)
        im = base.copy()
        newest = max([n for n in range(1, 25) if t >= times[n]] or [0])
        if newest:  # a flash of gold on the door that just opened
            k = 1 - (t - times[newest]) / 0.3
            if k > 0:
                x0, y0, x1, y1 = AD.door_rect(newest, sc, dy)
                g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(g).rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], fill=(255, 220, 140, int(200 * k)))
                im.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)))
        AD._snow(im, t)
        band = Image.new("RGBA", (W, 240), BG + (235,))
        im.alpha_composite(band)
        C.kinetic(im, f"{max(opened, 1)} DOOR{'S' if opened != 1 else ''}" if opened < 24 else "24 DOORS. 24 LOWEST PRICES.", 125, 76 if opened < 24 else 58, t - T_RECAP, colour=GOLD if opened < 24 else CREAM)
        if t >= T_RISE:  # lift away: the calendar slides up and darkens
            k = ease((t - T_RISE) / 0.9)
            out = Image.new("RGBA", (W, H), BG + (255,))
            out.alpha_composite(im, (0, int(-H * 0.85 * k)))
            out.alpha_composite(Image.new("RGBA", (W, H), BG + (int(200 * k),)))
            draw_door(out, W / 2, 1040 + (1 - k) * 1100, 1.0, 0, t)
            AD._snow(out, t)
            return out
        return im
    if t < T_FLASH:  # Door 25 in place, then it opens
        im = Image.new("RGBA", (W, H), BG + (255,))
        open_k = ease((t - T_OPEN) / 0.9)
        zoom = 1.0 + 0.9 * ease((t - (T_OPEN + 0.55)) / 0.6) ** 2
        draw_door(im, W / 2, 1040, zoom, open_k, t, shake=4 if T_OPEN - 0.5 < t < T_OPEN else 0)
        AD._snow(im, t)
        if t < T_OPEN + 0.4:
            a = 1 - ease((t - T_OPEN) / 0.4)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            C.kinetic(lay, "DOOR 25", 250, 150, t - T_RISE - 0.5, colour=GOLD)
            C.kinetic(lay, "CHRISTMAS DAY", 395, 72, t - T_RISE - 0.85, colour=CREAM)
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(lay)
        if t > T_FLASH - 0.25:  # into white
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 235, int(255 * ease((t - (T_FLASH - 0.25)) / 0.25)))))
        return im
    if t < T_PLAY:  # the snow globe: the North Pole hole's cover, a slow push
        z = 1.08 - 0.08 * ease((t - T_FLASH) / (T_PLAY - T_FLASH))
        cw, ch = int(W * z), int(H * z)
        im = inside(W, H).resize((cw, ch), Image.BILINEAR).crop(((cw - W) // 2, (ch - H) // 2, (cw - W) // 2 + W, (ch - H) // 2 + H))
        im = im.convert("RGBA")
        wk = 1 - ease((t - T_FLASH) / 0.35)
        if wk > 0:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 235, int(255 * wk))))
        if t > T_FLASH + 1.1:  # a band over the cover's own small print
            pa = ease((t - T_FLASH - 1.1) / 0.3)
            panel = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
            pd = ImageDraw.Draw(panel)
            for y in range(420):
                pd.line([(0, y), (W, y)], fill=BG + (int(240 * pa * min(1, y / 110)),))
            im.alpha_composite(panel, (0, H - 420))
            C.kinetic(im, "OPEN ALL CHRISTMAS DAY", H - 250, 66, t - T_FLASH - 1.2, colour=GOLD)
            C.kinetic(im, "FREE. NO SIGN-UP.", H - 150, 60, t - T_FLASH - 1.5, colour=CREAM)
        return im
    if t < T_END:  # real play
        fr = play()
        im = (fr if fr is not None else inside(W, H).convert("RGB")).convert("RGBA")
        band = Image.new("RGBA", (W, 250), (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        for y in range(250):
            bd.line([(0, y), (W, y)], fill=BG + (int(235 * (1 - y / 250) ** 0.7),))
        im.alpha_composite(band)
        C.kinetic(im, "GET THE BALL IN THE GLOBE", 110, 64, t - T_PLAY - 0.1, colour=CREAM)
        if t > T_END - 0.45:
            im.alpha_composite(Image.new("RGBA", (W, H), BG + (int(255 * ease((t - (T_END - 0.45)) / 0.45)),)))
        return im
    im = Image.new("RGBA", (W, H), BG + (255,))  # the end
    AD._snow(im, t)
    C.kinetic(im, "MERRY", 640, 190, t - T_END, colour=GOLD)
    C.kinetic(im, "CHRISTMAS", 830, 170, t - T_END - 0.15, colour=GOLD)
    C.kinetic(im, "FROM ALL OF US AT GOLFPRICE AI", 1010, 46, t - T_END - 0.5, colour=CREAM)
    C.end_card(im, t - T_END - 0.9, line=LINK)
    return im


class Player:
    """The teaser's gameplay, one frame per call (streamed: holding 4.6 s of 1080x1920 frames would be 900 MB)."""
    def __init__(self):
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(PLAY_FROM), "-t", str(PLAY_LEN + 0.5), "-i", str(NP_TEASER),
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-r", str(FPS), "-"], stdout=subprocess.PIPE)
        self.last = None

    def __call__(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3:
            self.last = Image.frombytes("RGB", (W, H), b)
        return self.last

    def close(self):
        self.p.stdout.close()
        self.p.terminate()
        self.p.wait()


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

    for n, at in door_times().items():  # a soft tick for every door, brighter towards the end
        add(A.pluck(880 * 2 ** ((n % 8) / 12), 0.18), at, 0.10 + 0.12 * n / 24)
    add(A.chime(), T_OPEN, 0.9)
    add(A.tada(), T_FLASH, 0.7)
    add(A.chime(), T_END + 0.2, 0.7)
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def render(out, thumbs):
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = out.with_name(out.stem + ".silent.mp4")
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    play, cover = None, None
    for i in range(int(DUR * FPS)):
        t = i / FPS
        if t >= T_PLAY and play is None:
            play = Player()
        im = frame_at(t, thumbs, play).convert("RGB")
        if abs(t - 1.2) < 0.5 / FPS:
            cover = im.copy()
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    if play is not None:
        play.close()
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


def thumbs_from_doors(fetch):
    doors = AD.load()["doors"]
    got = {}
    for k, v in doors.items():
        try:
            im = fetch(v["image"])
            if isinstance(im, Image.Image):
                got[int(k)] = im
        except Exception as e:
            print("door", k, "photo skipped:", e)
    return got


def main(out=None, fetch=None):
    out = Path(out or ROOT / "social-videos" / "2026-12-25-door25.mp4")
    if fetch is None:
        from agent_content import fetch_image as fetch
    cover = render(out, thumbs_from_doors(fetch))
    if cover is not None:
        thumb = ROOT / "social" / "thumbs" / "2026-12-25-door25.jpg"
        thumb.parent.mkdir(parents=True, exist_ok=True)
        cover.save(thumb, quality=92)
    print("door 25 film:", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
