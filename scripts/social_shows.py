"""The January 2027 social test (John, 24 Dec 2026): fewer posts, three shows, people and stories first.

  Monday     one carousel (not an advert)
  Wednesday  The Fourball: one short scene, spoken aloud (data/fourball-scenes.json)
  Thursday   a second carousel (John, 27 Dec 2026: they're doing well), moving first slide like Monday's
  Friday     Worth It?: one product, one question, one verdict from our own price record
  Saturday   You Know The Feeling: one tiny golf moment, no faces, made with OpenMontage (no clip, no post)
  Sunday     His & Hers

Every video must: open on something already happening, change by second one, have somebody speak, hold one idea and
end on the payoff, then a proper finish (The Fourball: the last face holds for the laugh, then the sign-off). opening_problems() holds any video whose first frame is blank, dark, washed out or still.
"""
import json
import math
import subprocess
import wave
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS, SR = 1080, 1920, 30, 44100
START, END = date(2027, 1, 4), date(2027, 1, 31)
LINEUP = {0: "carousel", 2: "fourball", 3: "carousel", 4: "worthit", 5: "feeling", 6: "hishers"}
LIB = ROOT / "assets" / "social" / "library"
VOICE = ROOT / "assets" / "social" / "audio" / "fourball"
FONT = str(ROOT / "assets" / "fonts" / "Poppins-Bold.ttf")
WHO = {"Big Dave": (120, 170, 255), "Kev": (255, 140, 120), "Phil": (190, 220, 130), "Gaz": (90, 220, 215), "Steve": (240, 205, 140)}
_f = {}


def in_test(day):
    return START <= day <= END


def font(size):
    if size not in _f:
        _f[size] = ImageFont.truetype(FONT, size)
    return _f[size]


# ---------------- sound ----------------

def load_audio(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True, timeout=60)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768
    loud = np.where(np.abs(x) > .015)[0]
    if len(loud):  # trim the silence round the line, so the joke lands on time
        x = x[max(0, loud[0] - int(.04 * SR)):loud[-1] + int(.12 * SR)]
    v = x[np.abs(x) > .02]
    rms = float(np.sqrt(np.mean(v ** 2))) if len(v) else 1
    return np.clip(x * min(8, .16 / max(rms, 1e-4)), -.95, .95)  # every character equally loud


def _noise(n, seed=1):
    return np.random.default_rng(seed).standard_normal(n).astype(np.float32)


def _env(n, a=.002, d=.1):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-t / d)


def effect(name, dur):
    n = int(dur * SR)
    x = np.zeros(n + SR, np.float32)
    t = np.arange(int(.4 * SR)) / SR
    if name == "crickets":
        c = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 34 * t) > 0) * np.minimum(1, 8 * (.4 - t)) * .05
        for at in (.08, .55, 1.02):
            if at < dur:
                i = int(at * SR); x[i:i + len(c)] += c[:len(x) - i]
    elif name == "putt":
        k = np.sin(2 * np.pi * 900 * t) * np.exp(-t / .018) * .5
        x[int(.05 * SR):int(.05 * SR) + len(k)] += k
        r = _noise(int(.6 * SR)) * .012 * np.linspace(1, 0, int(.6 * SR))
        x[int(.07 * SR):int(.07 * SR) + len(r)] += r
    elif name == "slice":
        k = _noise(int(.12 * SR)) * _env(int(.12 * SR), d=.012) * .8 + np.sin(2 * np.pi * 1300 * t[:int(.12 * SR)]) * _env(int(.12 * SR), d=.03) * .5
        x[int(.12 * SR):int(.12 * SR) + len(k)] += k
        m = int(.8 * SR); g = np.zeros(m, np.float32)  # and then, glass
        for i in range(16):
            f = 2200 + (i * 977) % 5200; a = int((.004 * i * i % .3) * SR); L = m - a
            tt = np.arange(L) / SR; g[a:] += np.sin(2 * np.pi * f * tt) * np.exp(-tt / (.05 + .01 * (i % 7))) * .09
        g += _noise(m, 3) * _env(m, d=.09) * .25
        i = int(.72 * SR); x[i:i + m] += g[:len(x) - i]
    elif name == "splash":  # a plop, then the water
        L = int(.9 * SR); tt = np.arange(L) / SR; i = int(.12 * SR)
        x[i:i + L] += np.sin(2 * np.pi * (220 * tt + 900 * tt ** 2)) * np.exp(-tt / .05) * .5 + np.convolve(_noise(L, 21), np.ones(6) / 6, "same") * np.minimum(1, tt / .03) * np.exp(-tt / .22) * .6
    elif name == "thud":  # turf first, ball second
        L = int(.5 * SR); tt = np.arange(L) / SR; i = int(.15 * SR)
        x[i:i + L] += np.sin(2 * np.pi * 62 * tt) * np.exp(-tt / .07) * .9 + np.convolve(_noise(L, 23), np.ones(14) / 14, "same") * np.exp(-tt / .06) * .9
    elif name == "claps":
        for at in (.75, 1.35, 1.95):
            k = _noise(int(.09 * SR), int(at * 100)) * _env(int(.09 * SR), d=.018) * .5
            i = int(at * SR)
            if i + len(k) < len(x):
                x[i:i + len(k)] += k
    elif name == "whoosh":
        L = int(.22 * SR); x[:L] += np.convolve(_noise(L, 5), np.ones(24) / 24, "same") * np.sin(np.linspace(0, np.pi, L)) * .3
    elif name == "stamp":  # the impact that lets the riser go: a deep thump, a slap and a short tail
        L = int(.7 * SR); tt = np.arange(L) / SR
        x[:L] += np.sin(2 * np.pi * (48 * tt + 14 * (1 - np.exp(-tt / .05)) * .05 * 20)) * np.exp(-tt / .16) * .95 + _noise(L, 7) * np.exp(-tt / .018) * .45 + _noise(L, 9) * np.exp(-tt / .2) * .05
    elif name == "riser":  # suspense: climbs for the whole of `dur`, then stops dead, so there's a gap before the answer
        L = int(dur * SR); tt = np.arange(L) / SR; k = tt / dur; ph = 2 * np.pi * np.cumsum(180 * 5 ** k) / SR
        n_ = _noise(L, 11); air = np.diff(n_, prepend=0)
        x[:L] += (np.sin(ph) + .5 * np.sin(1.5 * ph)) * k ** 2 * .13 + air * k ** 3 * .10
        x[L - int(.004 * SR):L] *= np.linspace(1, 0, int(.004 * SR))
    return x


def bed(dur, seed=0):
    """A quiet walking bass and brushes under the talking: company, never competition."""
    n = int(dur * SR); x = np.zeros(n + SR, np.float32); beat = 60 / 104
    line = [55, 69.3, 82.4, 92.5, 73.4, 92.5, 110, 92.5, 82.4, 103.8, 123.5, 103.8, 55, 82.4, 73.4, 61.7]
    for k in range(int(dur / beat) + 1):
        i = int(k * beat * SR); L = int(beat * .9 * SR); tt = np.arange(L) / SR; f = line[(k + seed) % len(line)]
        s = (np.sin(2 * np.pi * f * tt) + .35 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt / .22) * np.minimum(1, tt / .006) * .10
        x[i:i + L] += s[:max(0, len(x) - i)]
        if k % 2:
            b = _noise(int(.07 * SR), k) * _env(int(.07 * SR), d=.02) * .025; x[i:i + len(b)] += b[:max(0, len(x) - i)]
    return x[:n]


# ---------------- pictures ----------------

def cover(img, focus=(.5, .3)):
    """The photo filling the frame, with the face kept in it. Returned a little oversized, so the camera can move."""
    k = max(W / img.width, H / img.height) * 1.02
    im = img.resize((math.ceil(img.width * k), math.ceil(img.height * k)), Image.LANCZOS)
    return np.asarray(im.convert("RGB")), (focus[0] * im.width, focus[1] * im.height)


def camera(big, foc, z, dx=0, dy=0):
    import cv2
    h, w = big.shape[:2]
    vw, vh = W / z, H / z
    cx = min(max(foc[0] + dx, vw / 2), w - vw / 2)
    cy = min(max(foc[1] + vh * .14 + dy, vh / 2), h - vh / 2)  # the face sits in the upper third
    M = np.float32([[z, 0, W / 2 - cx * z], [0, z, H / 2 - cy * z]])
    return cv2.warpAffine(big, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def overlay(draw_fn):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im), im)
    box = im.getbbox()
    if not box:
        return None
    a = np.asarray(im.crop(box)).astype(np.float32)
    return box, a[..., :3], a[..., 3:] / 255


def lay(frame, ov, alpha=1.0, dy=0):
    if ov is None:
        return
    (x0, y0, x1, y1), rgb, a = ov
    y0, y1 = y0 + dy, y1 + dy
    part = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (part + (rgb - part) * (a * alpha)).astype(np.uint8)


def wrap(words, f, maxw):
    lines, cur = [], []
    for w in words:
        if cur and f.getlength(" ".join(cur + [w])) > maxw:
            lines.append(cur); cur = []
        cur.append(w)
    return lines + [cur]


def subtitle(text, upto, who, mid=1210):
    """The line so far, big, inside the safe zone, the newest word in the speaker's colour."""
    f, words = font(82), text.split()
    lines = wrap(words, f, 860)

    def d(dr, im):
        k, y = 0, mid - 100 * len(lines) // 2
        if who:
            nf = font(38); nw = nf.getlength(who.upper()) + 44
            dr.rounded_rectangle((W / 2 - nw / 2, y - 78, W / 2 + nw / 2, y - 18), 30, fill=WHO.get(who, (255, 255, 255)))
            dr.text((W / 2, y - 48), who.upper(), font=nf, fill=(16, 24, 20), anchor="mm")
        for ln in lines:
            x = W / 2 - f.getlength(" ".join(ln)) / 2
            for w in ln:
                if k <= upto:
                    dr.text((x, y), w, font=f, fill=WHO.get(who, (255, 255, 255)) if k == upto else (255, 255, 255), stroke_width=9, stroke_fill=(10, 16, 12))
                x += f.getlength(w + " "); k += 1
            y += 100
    return overlay(d)


def tag(text, y=330, size=54, fill=(255, 255, 255), ink=(20, 33, 26)):
    f = font(size)

    def d(dr, im):
        w = f.getlength(text) + 56
        dr.rounded_rectangle((W / 2 - w / 2, y, W / 2 + w / 2, y + size + 40), 18, fill=fill)
        dr.text((W / 2, y + (size + 40) / 2), text, font=f, fill=ink, anchor="mm")
    return overlay(d)


def corner():
    f = font(30)
    return overlay(lambda dr, im: dr.text((60, 1500), "golfpriceai.com", font=f, fill=(255, 255, 255, 215), stroke_width=3, stroke_fill=(10, 16, 12, 160)))


def write(frames, n, audio, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    a = np.tanh(audio[:int(n / FPS * SR)] * 1.1) * .9
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                          "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for fr in frames:
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait(timeout=300); wav.unlink(missing_ok=True)
    if p.returncode:
        raise RuntimeError(f"ffmpeg failed for {out.name}")


# ---------------- The Fourball ----------------

BUTTON = VOICE / "button.mp3"
HOLD, SIGN = .75, 2.6  # seconds: the last face after the last word, then the sign-off (John, 27 Dec 2026: they "don't appear to be finished")


def record_button():
    """Mode 'button': four goes at the end sting; the one that lands its last chord nearest 1.2 seconds in, then dies away, is kept."""
    import agent_music
    best = None
    for k in range(4):
        a = agent_music.compose("button", 3.0, SR, np, bpm=104)
        if a is None:
            continue
        w = int(.05 * SR); e = np.array([np.sqrt(np.mean(a[i:i + w] ** 2)) for i in range(0, len(a) - w, w)])
        hit = int(np.argmax(e[8:44])) + 8; tail = float(e[-6:].mean() / (e.max() or 1)); score = abs(hit * .05 - 1.2) + 1.6 * tail
        print(f"button {k + 1}: last hit {hit * .05:.2f}s, tail {tail:.2f}, score {score:.2f}")
        if best is None or score < best[0]:
            best = (score, a)
    if best:
        BUTTON.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", "-b:a", "192k", str(BUTTON)],
                       input=(np.clip(best[1], -1, 1) * 32767).astype(np.int16).tobytes(), check=True)


def finish_music(dur=SIGN + .3):
    """The button on the end of a scene: a walking run up to a big, bright brass chord with a cymbal, like a sitcom going to the break."""
    n = int(dur * SR); x = np.zeros(n + SR, np.float32)
    if BUTTON.exists():  # the recorded one
        a = load_audio(BUTTON)[:n]; a = a / (np.max(np.abs(a)) or 1) * .5
        a[-int(.35 * SR):] *= np.linspace(1, 0, int(.35 * SR)); x[:len(a)] = a
        return x[:n]

    def brass(f, at, l, g):
        L = int(l * SR); tt = np.arange(L) / SR; i = int(at * SR)
        v = sum(np.sin(2 * np.pi * f * k * tt * (1 + .0015 * np.sin(2 * np.pi * 5.5 * tt))) / k ** 1.15 for k in range(1, 8))
        x[i:i + L] += (v * np.minimum(1, tt / .018) * np.exp(-tt / (l * .55)) * np.minimum(1, (l - tt) / .06) * g).astype(np.float32)

    def drum(at, g=1.0):
        L = int(.3 * SR); tt = np.arange(L) / SR; i = int(at * SR)
        x[i:i + L] += (np.sin(2 * np.pi * (52 * tt + 2.2 * (1 - np.exp(-tt / .03)))) * np.exp(-tt / .1) * .8 + _noise(L, 31) * np.exp(-tt / .05) * .28) * g
    b = .17
    for k, f in enumerate((220, 246.9, 277.2, 329.6)):  # da-da-da-da
        brass(f, k * b, .19, .07); brass(f / 2, k * b, .19, .06)
    drum(0, .6); drum(2 * b, .6); drum(3 * b, .5)
    hit = 4 * b
    for f, g in ((110, .1), (220, .07), (277.2, .06), (329.6, .06), (440, .06), (554.4, .035)):  # DAAA
        brass(f, hit, dur - hit, g)
    drum(hit, 1.1)
    L = int(1.5 * SR); tt = np.arange(L) / SR; i = int(hit * SR); air = np.diff(_noise(L, 33), prepend=0)
    m = min(L, len(x) - i); x[i:i + m] += (air * np.exp(-tt / .45) * .10)[:m]
    return x[:n]


def sign_off(sc):
    """The Fourball's name, who to send it to, and when the next one is. Three layers, each with when it arrives."""
    def big(dr, im):
        f = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Anton-Regular.ttf"), 190)
        for k, (w, c) in enumerate((("THE", (255, 255, 255)), ("FOURBALL", (244, 196, 60)))):
            dr.text((W / 2, 640 + k * 215), w, font=f, fill=c, anchor="mm", stroke_width=10, stroke_fill=(10, 16, 12))

    def send(dr, im):
        f = font(58); lines = wrap(f"Send this to the mate who {sc['mate']}.".split(), f, 840)
        for k, ln in enumerate(lines):
            dr.text((W / 2, 1060 + k * 76), " ".join(ln), font=f, fill=(255, 255, 255), anchor="mm", stroke_width=7, stroke_fill=(10, 16, 12))
    return [(0.0, overlay(big)), (.85, overlay(send)), (1.3, tag("A NEW ONE EVERY WEDNESDAY", 1290, 40, (244, 196, 60)))]


def scenes():
    return json.loads((ROOT / "data" / "fourball-scenes.json").read_text(encoding="utf-8"))["scenes"]


def scene_on(day):
    """The Fourball scene written for this day, if there is one (they carry on after the January test)."""
    return next((s for s in scenes() if s["date"] == str(day)), None)


def clip(name):
    """A recording of our own site (assets/social/feature/scene-<name>.mp4) as frames, shaded where the words go."""
    import cv2
    cap, out = cv2.VideoCapture(str(ROOT / "assets" / "social" / "feature" / f"scene-{name}.mp4")), []
    shade = (1 - .72 * np.clip((np.arange(H) - 1140) / 120, 0, 1))[:, None, None]
    fps = cap.get(5) or 15
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append((cv2.resize(f, (W, H))[..., ::-1] * shade).astype(np.uint8))
    return out, fps


def newest(s):
    """A shot with a "next" photo uses it as soon as the file is in the library, framed by the library's own note."""
    if not s.get("next") or not (LIB / f"{s['next']}.jpg").exists():
        return s
    lib = json.loads((ROOT / "data" / "social-library.json").read_text(encoding="utf-8"))["photos"]
    p = next((x for x in lib if x["file"].endswith(f"/{s['next']}.jpg")), {})
    s = {k: v for k, v in s.items() if k != "black"}
    return {**s, "img": s["next"], "focus": p.get("focus", [.5, .28]), "zoom": p.get("zoom", 1.0), **{k: p[k] for k in ("mid", "tagAt", "push") if k in p}}


def fourball(sc, out, only=None):
    """One scene: a cut on every line, the camera pushing in on whoever's talking, words appearing as they're said."""
    shots, t = [], 0.0
    for s in sc["shots"]:
        s = newest(s)
        a = load_audio(VOICE / f"{s['line']}.mp3") if s.get("line") else None
        d = max(s.get("hold", 0), (len(a) / SR + .18) if a is not None else 0)
        shots.append({**s, "a": a, "t": t, "d": d}); t += d
    said, t = t, t + HOLD + SIGN  # the last picture stays up for the laugh, then the sign-off goes over it
    shots[-1]["d"] += HOLD + SIGN
    n = int(round(t * FPS))
    snd = bed(t + .2, sc["n"]) * .8
    off = int((said + HOLD) * SR); snd[off:] = 0; snd[max(0, off - int(.1 * SR)):off] *= np.linspace(1, 0, int(.1 * SR))
    btn = finish_music()[:len(snd) - off]; snd[off:off + len(btn)] += btn
    snd = np.pad(snd, (0, SR))
    cache = {}

    def pic(name, focus):
        key = (name, tuple(focus))
        if key not in cache:
            cache[key] = cover(Image.open(LIB / f"{name}.jpg"), focus)
        return cache[key]
    for k, s in enumerate(shots):
        i = int(s["t"] * SR)
        if s["a"] is not None:
            snd[i:i + len(s["a"])] = snd[i:i + len(s["a"])] * .55 + s["a"] * 1.15
        else:
            snd[i:min(off, i + int(s["d"] * SR))] *= .15  # the band stops for a silence
        if s.get("fx"):
            e = effect(s["fx"], min(s["d"], said + HOLD - s["t"])); m = min(len(e), len(snd) - i); snd[i:i + m] += e[:m]
        if k:
            e = effect("whoosh", .25); j = max(0, i - int(.1 * SR)); m = min(len(e), len(snd) - j); snd[j:j + m] += e[:m] * .5
    site, last = corner(), sign_off(sc)

    def frame(i):
        tt = i / FPS
        over = tt - said - HOLD  # past nought: the sign-off
        k = max(j for j, s in enumerate(shots) if s["t"] <= tt + 1e-6)
        s = shots[k]; u = tt - s["t"]
        if s.get("screen"):  # our own site, played to last exactly as long as the line
            if s["screen"] not in cache:
                cache[s["screen"]] = clip(s["screen"])
            fr, _ = cache[s["screen"]]
            im = fr[min(len(fr) - 1, int(u / s["d"] * len(fr)))].copy()
        elif s.get("black"):
            im = np.zeros((H, W, 3), np.uint8); im[:] = (12, 18, 14)
        else:
            name, foc, z = s["img"], s["focus"], s.get("zoom", 1.1)
            for a, b, c in s.get("cutins", []):
                if a <= u < b:
                    name, foc, z, u = c, (.5, .3), 1.05, u - a
            big, fo = pic(name, foc)
            snap = 1 + .10 * math.exp(-u * 9)  # arrives a touch too close and settles: a hand-held cut
            z = z * snap * (1 + s.get("push", .035) * u)
            im = camera(big, fo, z, 7 * math.sin(tt * 2.3), 6 * math.sin(tt * 1.7 + 1))
        if over >= 0:
            im = (im * (1 - .62 * min(1, over / .25))).astype(np.uint8)
            for at, ov in last:
                v = over - at
                if v >= 0:
                    lay(im, ov, min(1, v / .12), int(46 * math.exp(-v * 11)))
            lay(im, site)
            return im
        if s.get("tag") and (not s.get("black") or u > .12):
            s.setdefault("_t", tag(s["tag"], s.get("tagAt") or (900 if s.get("black") else 170), 110 if s.get("black") else 54, (227, 178, 60) if s.get("black") else (255, 255, 255)))
            lay(im, s["_t"])
        if s.get("say"):
            words = s["say"].split(); L = len(s["a"]) / SR
            tot = sum(len(w) + 2 for w in words); acc, up = 0, 0
            for q, w in enumerate(words):
                at = s["at"][q] if len(s.get("at") or []) == len(words) else acc / tot * L * .92  # "at": when each word is really said
                if (tt - s["t"]) >= max(0, at - .05):
                    up = q
                acc += len(w) + 2
            s.setdefault("_s", {})
            if up not in s["_s"]:
                if s.get("screen"):  # one sentence at a time, low down, so the words never cover what's being shown
                    a = next((q + 1 for q in range(up - 1, -1, -1) if words[q][-1] in ".!?"), 0)
                    b = next((q + 1 for q in range(up, len(words)) if words[q][-1] in ".!?"), len(words))
                    s["_s"][up] = subtitle(" ".join(words[a:b]), up - a, s["who"], 1400)
                else:
                    s["_s"][up] = subtitle(s["say"], up, s["who"], s.get("mid", 1210))  # "mid": keeps the words off the joke in the picture
            lay(im, s["_s"][up])
        lay(im, site)
        return im
    if only is not None:
        return [Image.fromarray(frame(int(x * FPS))) for x in only(shots, t)]
    write((frame(i) for i in range(n)), n, snd, Path(out))
    return t


# ---------------- Worth It? ----------------

def spoken_money(v):
    from decimal import Decimal
    p, q = divmod(int(Decimal(str(v)) * 100), 100)
    return f"{p} pounds" + (f" {q}" if q else "")


def pick_worth(models, used=(), want=None, skip=None):
    """A product golfers argue about, with a clear verdict from our own record. want: 'good' or 'wait' (they alternate)."""
    out = []
    for m in models:
        v = (m.get("verdict") or {}).get("label")
        h = [p for _, p in m.get("history") or []]
        if v != want or m["slug"] in used or m.get("group") != "club" or m.get("type") not in ("driver", "irons", "putter", "fairway", "hybrid", "wedge"):
            continue
        if skip and skip.search(m["slug"]) or len(h) < 4 or (m.get("historyDays") or 0) < 90 or len(m.get("retailers") or {}) < 3:
            continue
        now, lo, hi = float(m["minPrice"]), min(h), max(h)
        gap = (hi - now) if want == "good" else (now - lo)
        if want == "good" and now > lo or gap < 25 or gap > .45 * hi:
            continue
        big = m["brand"] in ("TaylorMade", "Callaway", "Titleist", "Ping", "Cobra", "Mizuno", "Odyssey", "Srixon")
        out.append((big, m.get("type") == "driver", gap, m["slug"], m))
    out.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]))
    return out[0][4] if out else None


def worth_script(m, money):
    now, h = float(m["minPrice"]), [p for _, p in m["history"]]
    good = m["verdict"]["label"] == "good"
    short = m["name"].replace(m["brand"] + " ", "", 1)
    fact = (f"Lowest in {m['historyDays']} days" if good else f"We've seen it {money(round(now - min(h), 2))} lower")
    return {"now": now, "good": good, "short": short, "brand": m["brand"], "name": m["name"], "days": m["historyDays"], "low": min(h), "fact": fact,
            "verdict": "BUY IT" if good else "WAIT",
            # short on purpose: the first cut spent eight seconds on the question (24 Dec 2026)
            "lines": [f"{spoken_money(now)}. Buy now... or wait?", f"{m['historyDays']} days of prices.",
                      "Lowest it's been. Buy it." if good else f"It's been {spoken_money(round(now - min(h), 2))} less. Wait."]}


def worth_it(m, product, out, money, voices=None, only=None, photo=None):
    """Opens on the kit and the question; our own price line draws itself; the verdict lands like a stamp. voices: three
    wavs or mp3s (the narrator), or None: the words on screen carry it alone."""
    s = worth_script(m, money)
    au = [load_audio(v) if v and Path(v).exists() else None for v in (voices or [None] * 3)]
    d1 = max(2.6, (len(au[0]) / SR + .2) if au[0] is not None else 0)
    d2 = max(2.6, (len(au[1]) / SR + .3) if au[1] is not None else 0)
    d3 = max(2.4, (len(au[2]) / SR + .9) if au[2] is not None else 0)
    T = d1 + d2 + d3; n = int(T * FPS)
    land = d1 + d2 + (len(au[2]) / SR - .75 if au[2] is not None else .8)  # the stamp lands on the last word
    snd = np.pad(bed(T + .2, 3), (0, SR))
    for a, at in zip(au, (0.05, d1, d1 + d2)):
        if a is not None:
            i = int(at * SR); snd[i:i + len(a)] = snd[i:i + len(a)] * .5 + a * 1.1
    # riser, a breath of silence, impact (from the editing reel John sent, 24 Dec 2026). Never over two seconds: longer drags.
    rise = min(1.9, d2 * .8)
    hush0 = int((land - .22) * SR)
    snd[int(d1 * SR):hush0] *= np.linspace(1, .55, max(1, hush0 - int(d1 * SR)))
    for name, at, dur in (("whoosh", d1 - .1, .3), ("riser", d1 + d2 - rise, rise), ("stamp", land, .7)):
        e = effect(name, dur); i = int(at * SR); L = min(len(e), len(snd) - i); snd[i:i + L] += e[:L]
    # the scene: fairway green, the product on its own white card
    bg = Image.new("RGB", (W, H), (20, 33, 26))
    if photo and Path(photo).exists():
        p, _ = cover(Image.open(photo)); p = Image.fromarray(p).crop((0, 0, W, H)); bg = Image.blend(p, bg, .35)
    big = np.asarray(bg.resize((int(W * 1.1), int(H * 1.1))).convert("RGB"))
    pr = product.convert("RGB"); k = 640 / max(pr.size); pr = pr.resize((int(pr.width * k), int(pr.height * k)), Image.LANCZOS)
    card = Image.new("RGBA", (760, 760), (0, 0, 0, 0)); dc = ImageDraw.Draw(card); dc.rounded_rectangle((0, 0, 759, 759), 48, fill=(255, 255, 255, 255)); card.paste(pr, ((760 - pr.width) // 2, (760 - pr.height) // 2))
    hist = [(date.fromisoformat(a), float(b)) for a, b in m["history"]]
    x0, x1 = hist[0][0], hist[-1][0]; lo, hi = min(p for _, p in hist), max(p for _, p in hist); pad = max(8, (hi - lo) * .22)
    bx, by, bw, bh = 110, 700, 860, 560
    X = lambda d: bx + bw * (d - x0).days / max(1, (x1 - x0).days)
    Y = lambda p: by + bh * (1 - (p - lo + pad) / (hi - lo + 2 * pad))
    pts = []
    for q, (d, p) in enumerate(hist):
        if q:
            pts.append((X(d), Y(hist[q - 1][1]), hist[q - 1][1]))
        pts.append((X(d), Y(p), p))
    seg = [0]
    for a, b in zip(pts, pts[1:]):
        seg.append(seg[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    GOLD, GREEN, RED = (227, 178, 60), (63, 174, 41), (214, 74, 58)
    c = GREEN if s["good"] else RED

    def text(dr, y, t, size, fill, maxw=940):
        while font(size).getlength(t) > maxw and size > 30:
            size -= 2
        dr.text((W / 2, y), t, font=font(size), fill=fill, anchor="mm", stroke_width=max(4, size // 14), stroke_fill=(10, 16, 12))

    def frame(i):
        t = i / FPS
        im = Image.fromarray(camera(big, (W * .55, H * .5), 1 + .02 * math.sin(t * .8), 14 * math.sin(t * .7), 10 * math.cos(t * .6)))
        dr = ImageDraw.Draw(im)
        if t < d1:  # the question: on screen from frame one, the card already moving
            z = 1 + .16 * math.exp(-t * 4) + .02 * t; w = int(760 * z)
            cd = card.resize((w, w), Image.BILINEAR).rotate(4 * math.exp(-t * 3) - 1.5, resample=Image.BICUBIC, expand=True)
            im.paste(cd, (W // 2 - cd.width // 2, 930 - cd.height // 2), cd)
            text(dr, 330, money(s["now"]), 190, GOLD); text(dr, 470, s["short"], 56, (255, 255, 255))
            for q, (lab, xx, cc) in enumerate((("BUY?", 320, GREEN), ("WAIT?", 760, RED))):
                on = int(t * 2.4) % 2 == q; sz = 78 if on else 64; ww = font(sz).getlength(lab) + 70
                dr.rounded_rectangle((xx - ww / 2, 1420 - sz * .8, xx + ww / 2, 1420 + sz * .8), 40, fill=cc if on else (44, 60, 50)); dr.text((xx, 1420), lab, font=font(sz), fill=(255, 255, 255), anchor="mm")
        else:
            u = t - d1; prog = min(1, max(0, (u - .1) / (d2 - .4))); prog = 1 - (1 - prog) ** 2; L = seg[-1] * prog
            sm = card.resize((250, 250), Image.BILINEAR); im.paste(sm, (W // 2 - 125, 300), sm)
            dr.rounded_rectangle((60, 600, W - 60, 1330), 40, fill=(247, 250, 246))
            line = [pts[0][:2]]; cur = pts[0][2]
            for a, b, l0, l1 in zip(pts, pts[1:], seg, seg[1:]):
                if L >= l1:
                    line.append(b[:2]); cur = b[2]
                else:
                    f = (L - l0) / max(1e-6, l1 - l0)
                    if f > 0:
                        line.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)); cur = a[2] + (b[2] - a[2]) * f if a[2] != b[2] else a[2]
                    break
            ly = Y(lo)
            for xx in range(bx, bx + bw, 26):
                dr.line((xx, ly, xx + 13, ly), fill=(150, 165, 155), width=3)
            dr.text((bx, ly + 14), f"lowest we've tracked: {money(lo)}", font=font(30), fill=(88, 104, 94))
            if len(line) > 1:
                dr.line(line, fill=c if prog >= 1 else (20, 90, 50), width=11, joint="curve")
            ex, ey = line[-1]; r = 17 + 4 * math.sin(t * 9); dr.ellipse((ex - r, ey - r, ex + r, ey + r), fill=GOLD, outline=(20, 33, 26), width=4)
            shown = money(s["now"]) if prog >= 1 else f"£{cur:,.0f}"
            tw = font(56).getlength(shown); tx = min(max(ex, bx + tw / 2), bx + bw - tw / 2); dr.text((tx, max(by - 40, ey - 62)), shown, font=font(56), fill=(20, 33, 26), anchor="mm")
            dr.text((bx, 1284), x0.strftime("%-d %b"), font=font(30), fill=(88, 104, 94)); dr.text((bx + bw, 1284), "today", font=font(30), fill=(88, 104, 94), anchor="ra")
            if t < d1 + d2:
                text(dr, 230, f"{s['days']} days of prices", 64, (255, 255, 255))
            else:
                text(dr, 230, s["fact"], 64, (255, 255, 255))
            if t >= land:
                v = t - land; z = 1 + .45 * math.exp(-v * 13); sz = int(210 * z); ww = font(sz).getlength(s["verdict"]) + 90
                st = Image.new("RGBA", (int(ww) + 40, int(sz * 1.5) + 40), (0, 0, 0, 0)); ds = ImageDraw.Draw(st)
                ds.rounded_rectangle((10, 10, st.width - 10, st.height - 10), 36, fill=c, outline=(255, 255, 255), width=10); ds.text((st.width / 2, st.height / 2), s["verdict"], font=font(sz), fill=(255, 255, 255), anchor="mm")
                st = st.rotate(-6, resample=Image.BICUBIC, expand=True); im.paste(st, (W // 2 - st.width // 2, 1010 - st.height // 2), st)
        fr = np.array(im); lay(fr, site)
        return fr
    site = corner()
    if only is not None:
        return [Image.fromarray(frame(int(x * FPS))) for x in only(d1, d2, land, T)], T
    write((frame(i) for i in range(n)), n, snd, Path(out))
    return T


# ---------------- the rule every video must pass ----------------

def opening_problems(path):
    """Frame one must already be happening: not blank, dark or washed out, and moving within the first second."""
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-t", "1.1", "-i", str(path), "-vf", "fps=10,scale=108:192", "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True, timeout=60)
        x = np.frombuffer(r.stdout, np.uint8).reshape(-1, 192, 108).astype(np.float32)
    except Exception as e:
        return [f"couldn't check the opening ({e})"]
    if not len(x):
        return ["the video has no opening frame"]
    a, probs = x[0], []
    if a.std() < 16:
        probs.append("first frame is nearly blank")
    elif a.mean() < 24:
        probs.append("first frame is too dark to see")
    elif a.mean() > 238:
        probs.append("first frame is washed out")
    if len(x) > 3 and max(float(np.abs(x[i] - a).mean()) for i in range(1, len(x))) < 2.0:
        probs.append("nothing moves in the first second")
    return probs
