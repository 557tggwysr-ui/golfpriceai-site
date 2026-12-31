"""His & Hers: comic-panel episodes told in caption boxes and speech bubbles, with a commentator reading the caption boxes
(ElevenLabs, data/heist-voice.json; back on 28 Nov 2026 after a spell with no voiceover from 26 Nov) (John, 24-28 Nov 2026).

Him, her, and his kit habit. Golf commentary over everyday home life; she always gets the last word.
Caption boxes: episodes 2-3 are nature-documentary wording; from episode 4 they're traditional golf TV
commentary ("Lovely tempo", "He's caught that one heavy") over everyday golf-at-home moments.
Panels are John's ChatGPT illustrations (assets/social/heist/, listed in data/heist-panels.json);
the scripts live in data/heist-episodes.json. Portrait panels fill the screen; landscape and square
ones sit framed on a comic page. Narration boxes and speech bubbles are drawn here (never baked in).

Voice: Piper (free, open-source, runs on GitHub's machines). Voice models are .onnx files in
$HEIST_VOICES (the workflow downloads them). With no voice it still renders: the boxes tell the story.
Music: an original sneaky heist theme (synthesised, nothing borrowed), ducked under the voice.

    python scripts/agent_heist.py --ep 3 --voice en_GB-alan-medium --out out/heist-ep03.mp4
"""
import argparse
import json
import math
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
# The platforms' safe zone (house rule, 19 Dec 2026; the Editor, 20 Dec 2026): words and bubbles stay 288-1248 px
# down and 120-888 px across, narrowing to 120-780 px below 840 px down (TikTok's button rail).
SAFE_T, SAFE_B, SAFE_L, SAFE_R, SAFE_R_LOW, SAFE_MID = 288, 1248, 120, 888, 780, 840


_NARR = []  # the caption box drawn on the current frame, so bubbles keep clear of it
_FACES = []  # the faces in the current frame (from each panel's "faces"), so bubbles never cover them
_BUBS = []  # the bubbles already drawn on the current frame, so the next one never lands on them
_PLACED = {}  # where each bubble settled when it first appeared: it stays put after that (John, 20 Dec 2026: no jumping)


def safe_right(y_bottom):
    return SAFE_R if y_bottom <= SAFE_MID else SAFE_R_LOW
BEAT = 0.6  # every cut lands on a beat (100 bpm, like the rest of the engine)
FONTS = ROOT / "assets" / "fonts"
PAGE = (14, 20, 38)
INK = (18, 18, 22)
CREAM = (248, 234, 178)
GOLD = (244, 196, 60)
GREEN = (110, 200, 90)
SITE = "golfpriceai.com"


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_back(t):
    t = max(0.0, min(1.0, t))
    c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if d.textlength(test, font=f) <= maxw or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- voice
_VOICES = {}


def say(text, voice, out_wav):
    """Narration to a wav; returns its length in seconds, or None (no voice model / piper missing).
    voice is a Piper model name, optionally with "#speaker" (multi-speaker models) and "~deep"
    (slower and lower: the hushed nature-documentary register, John 26 Nov 2026)."""
    if not voice or voice == "none":  # no voiceover: the caption boxes tell the story
        return None
    if voice.startswith("eleven:"):
        return say_eleven(text, voice[7:], out_wav)
    deep = voice.endswith("~deep")
    base = voice.replace("~deep", "")
    base, _, speaker = base.partition("#")
    model = Path(os.environ.get("HEIST_VOICES", ROOT / ".voices")) / f"{base}.onnx"
    if not model.exists():
        print("no voice model:", model)
        return None
    try:
        from piper import PiperVoice, SynthesisConfig
        v = _VOICES.get(base) or PiperVoice.load(str(model))
        _VOICES[base] = v
        sid = None
        if speaker:
            meta = json.loads(Path(str(model) + ".json").read_text(encoding="utf-8"))
            sid = (meta.get("speaker_id_map") or {}).get(speaker)
            if sid is None and speaker.isdigit():
                sid = int(speaker)
        cfg = SynthesisConfig(length_scale=1.18 if deep else 1.12, noise_scale=0.5, noise_w_scale=0.6, speaker_id=sid)
        with wave.open(str(out_wav), "wb") as w:
            v.synthesize_wav(text, w, syn_config=cfg)
        if deep:  # resample down ~8%: lower and a touch slower, like a hushed narrator in the long grass
            import numpy as np
            with wave.open(str(out_wav)) as w:
                sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
            n = int(len(x) / 0.92)
            y = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
            with wave.open(str(out_wav), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
                w.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes())
        with wave.open(str(out_wav)) as w:
            return w.getnframes() / w.getframerate()
    except Exception as e:
        print("voice failed, carrying on without it:", e)
        return None


def voice_setting():
    """The commentator voice for new episodes (data/heist-voice.json), or "" for none."""
    try:
        cfg = json.loads((ROOT / "data" / "heist-voice.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    v = cfg.get("voice") or ""
    return "" if v == "none" else v


def say_eleven(text, voice_id, out_wav):
    """A caption box read by an ElevenLabs voice (ELEVENLABS_API_KEY secret). Returns seconds, or None."""
    import urllib.request
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        print("no ELEVENLABS_API_KEY: no voiceover")
        return None
    try:
        cfg = json.loads((ROOT / "data" / "heist-voice.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    # a narrator in "narrators" may carry its own delivery ("settings"), e.g. Nathaniel livelier than Older Joe
    own = next((n.get("settings") or {} for n in (cfg.get("narrators") or {}).values() if n.get("voice") == "eleven:" + voice_id), {})
    cfg = {**cfg, **own}
    body = {"text": text, "model_id": cfg.get("model", "eleven_multilingual_v2"),
            "voice_settings": {"stability": cfg.get("stability", 0.6), "similarity_boost": cfg.get("similarity_boost", 0.8),
                               "style": cfg.get("style", 0.2), "use_speaker_boost": True, "speed": cfg.get("speed", 0.92)}}
    import urllib.error

    def call(b):
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                                     data=json.dumps(b).encode(), method="POST",
                                     headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    try:
        try:
            mp3 = call(body)
        except urllib.error.HTTPError as e:
            why = e.read().decode("utf-8", "replace")[:300]
            print(f"ElevenLabs said {e.code}: {why}")
            if e.code not in (400, 422):
                raise
            # a setting the voice or model doesn't accept: try again with just the text and model, and if the
            # expressive model itself is refused, fall back to Multilingual v2 without the [audio tags]
            try:
                mp3 = call({"text": text, "model_id": body["model_id"]})
            except urllib.error.HTTPError as e2:
                print(f"ElevenLabs said {e2.code} again: {e2.read().decode('utf-8', 'replace')[:300]}")
                if e2.code not in (400, 404, 422) or body["model_id"] == "eleven_multilingual_v2":
                    raise
                mp3 = call({"text": re.sub(r"\[[^\]]*\]\s*", "", text), "model_id": "eleven_multilingual_v2"})
        src = Path(str(out_wav) + ".mp3")
        src.write_bytes(mp3)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-ac", "1", "-ar", "44100", str(out_wav)], check=True, timeout=60)
        src.unlink(missing_ok=True)
        with wave.open(str(out_wav)) as w:
            secs = w.getnframes() / w.getframerate()
        return secs if secs > 0.3 else None
    except Exception as e:
        print("ElevenLabs voice failed, carrying on without it:", getattr(e, "code", ""), str(e)[:200])
        return None


# ---------------------------------------------------------------- timeline
def snap(t):
    return math.ceil(t / BEAT - 1e-6) * BEAT


def _trim_silence(path, length):
    """Cut the quiet before and after a voice line (the cold open has no time to spare); returns its new length."""
    if not length:
        return length
    try:
        import numpy as np
        with wave.open(str(path)) as w:
            sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        if ch != 1 or sw != 2:
            return length
        loud = np.where(np.abs(x) > 32768 * 0.02)[0]
        if not len(loud):
            return length
        a, b = max(0, loud[0] - int(0.03 * sr)), min(len(x), loud[-1] + int(0.08 * sr))
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes(x[a:b].tobytes())
        return (b - a) / sr
    except Exception as e:
        print("silence trim skipped:", e)
        return length


def plan(ep, voice, tmp):
    """[(kind, start, end, data)] with every cut on a beat."""
    segs, t, voices = [], 0.0, []
    for p in ep["panels"]:  # no animated clip in the repo yet: the still plays instead (EP8, 24 Dec 2026)
        if p.get("clip") and not (ROOT / p["clip"]).exists():
            p.pop("clip")
    cold = ep.get("cold")
    if cold:  # climax first (John, 13 Dec 2026): open on the big moment, rewind, then tell it from the start
        vd = _trim_silence(tmp / "cold.wav", say(cold["spoken"], voice, tmp / "cold.wav"))
        if vd:
            voices.append((0.05, tmp / "cold.wav"))
        c_end = snap(max(1.2, cold.get("hold", 0), 0.05 + (vd or 0.8) + 0.1))  # straight into the rewind: no dead air
        segs.append(("cold", 0.0, c_end, cold))
        vd2 = _trim_silence(tmp / "rewind.wav", say(cold.get("then_spoken") or cold["then"], voice, tmp / "rewind.wav"))
        if vd2:
            voices.append((c_end + 0.1, tmp / "rewind.wav"))
        t = snap(c_end + max(1.8, 0.1 + (vd2 or 1.6) + 0.25))
        segs.append(("rewind", c_end, t, cold))
    segs.append(("intro", t, t + 1.5, None))
    t += 1.5
    for i, p in enumerate(ep["panels"]):
        narr = p.get("narr", "")
        # "spoken" is the same line with ElevenLabs [audio tags] for the delivery (John, 4 Dec 2026: EP6 needs
        # anticipation, disappointment, excitement, joy); the caption box still shows the plain "narr"
        vd = say(p.get("spoken") or narr, voice, tmp / f"n{i}.wav") if narr else None
        if vd:
            voices.append((t + 0.2, tmp / f"n{i}.wav"))
            n_end = t + 0.2 + vd + 0.15
        else:
            n_end = t + max(1.6, 0.05 * len(narr) + 0.6)
        # the speech bubbles pop up while the commentator is still talking, not after (John, 4 Dec 2026: the
        # acted commentary made the panels drag), so a panel lasts about as long as its commentary
        bubbles, bt = [], (t + 0.2 + 0.4 * vd if vd else t + 0.8 * (n_end - t))
        for b in p.get("say", []):
            bubbles.append((bt, b))
            bt += max(1.3, 0.05 * len(b["text"]) + 0.7)
        end = snap(max(n_end, bt) + 0.2)
        segs.append(("panel", t, end, {"i": i, "p": p, "bubbles": bubbles}))
        t = end
    out = 4.2 if ep.get("vote") else 3.0  # long enough to read the question and pick a side
    segs.append(("outro", t, t + out, None))
    return segs, t + out, voices


# ---------------------------------------------------------------- drawing
_IMG = {}


def panel_img(path):
    if path not in _IMG:
        _IMG[path] = Image.open(ROOT / path).convert("RGB")
    return _IMG[path]


_CLIPS = {}


class Clip:
    """An animated panel (a short image-to-video clip of the drawn panel, John's style test 4 Dec 2026), read a frame
    at a time from ffmpeg so a whole episode of 1080x1920 clips never sits in memory."""

    def __init__(self, path):
        src = ROOT / path
        info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                               "stream=width,height,nb_read_packets", "-of", "csv=p=0", str(src)],
                              capture_output=True, text=True, check=True).stdout.strip().split(",")
        self.src, self.w, self.h = src, int(info[0]), int(info[1])
        self.n = int(info[2]) if len(info) > 2 and info[2].isdigit() else FPS * 5
        self.proc, self.pos, self.cur = None, -1, None

    def _open(self):
        if self.proc:
            self.proc.kill()
        self.proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(self.src), "-vf", f"fps={FPS}", "-f", "rawvideo",
                                      "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.pos, self.cur = -1, None

    def frame(self, k):
        k = max(0, min(self.n - 1, k))
        if self.proc is None or k < self.pos:
            self._open()
        size = self.w * self.h * 3
        while self.pos < k:
            raw = self.proc.stdout.read(size)
            if len(raw) < size:  # the clip ended early: hold what we have
                self.n = self.pos + 1
                break
            self.cur, self.pos = Image.frombuffer("RGB", (self.w, self.h), raw).copy(), self.pos + 1
        return self.cur


def clip_of(path):
    if path not in _CLIPS:
        _CLIPS[path] = Clip(path)
    return _CLIPS[path]


def panel_at(p, lt, dur=0.0):
    """The panel's picture lt seconds into its segment: a frame of its clip if it has one, otherwise the still.
    A clip shorter than its panel is eased out to fit (down to 60% speed), then holds its last frame."""
    if p.get("clip"):
        c = clip_of(p["clip"])
        rate = max(0.6, min(1.0, c.n / FPS / dur)) if dur else 1.0
        return c.frame(int(lt * FPS * rate))
    return panel_img(p["img"])


def art_bg(img):
    """The panel itself, blurred and darkened, filling the whole 9:16 frame behind the framed panel: no empty
    page around a landscape panel (the Editor, 6 Dec 2026)."""
    key = ("bg", id(img))
    if key not in _IMG:
        big, _ = cover(img, 1.0)
        big = big.resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.LANCZOS)
        _IMG[key] = Image.blend(big, Image.new("RGB", (W, H), (8, 10, 22)), 0.55)
    return _IMG[key].copy()


def page_bg():
    if "page" not in _IMG:
        im = Image.new("RGB", (W, H), PAGE)
        d = ImageDraw.Draw(im)
        for y in range(0, H, 22):  # a faint halftone, like printed comic paper
            for x in range((y // 22) % 2 * 11, W, 22):
                d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(24, 32, 58))
        _IMG["page"] = im
    return _IMG["page"].copy()


def cover(img, z, fx=0.5, fy=0.5):
    """Fill the 9:16 frame, zoomed by z, keeping (fx, fy) of the picture in view."""
    s = max(W / img.width, H / img.height) * z
    w, h = int(img.width * s), int(img.height * s)
    big = img.resize((w, h), Image.LANCZOS)
    x = int(min(max(fx * w - W / 2, 0), w - W))
    y = int(min(max(fy * h - H / 2, 0), h - H))
    return big.crop((x, y, x + W, y + H)), (lambda px, py: (px * w - x, py * h - y))


def framed(img, z, box_w, top=None):
    """A landscape or square panel framed on the page; returns (page, mapper, panel box)."""
    page = page_bg()
    pw = box_w
    ph = int(pw * img.height / img.width)
    ph = min(ph, 1150)
    pw = int(ph * img.width / img.height) if ph == 1150 else pw
    s = z
    inner = img.resize((int(pw * s), int(ph * s)), Image.LANCZOS)
    ox, oy = (inner.width - pw) // 2, (inner.height - ph) // 2
    inner = inner.crop((ox, oy, ox + pw, oy + ph))
    x0, y0 = (W - pw) // 2, top if top is not None else (330 if ph > 900 else 470)
    sh = Image.new("RGBA", (pw + 60, ph + 60), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((30, 30, pw + 30, ph + 30), fill=(0, 0, 0, 160))
    page.paste(sh.filter(ImageFilter.GaussianBlur(14)), (x0 - 18, y0 - 12), sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(page)
    d.rectangle((x0 - 12, y0 - 12, x0 + pw + 12, y0 + ph + 12), fill=(250, 248, 240))
    d.rectangle((x0 - 12, y0 - 12, x0 + pw + 12, y0 + ph + 12), outline=INK, width=5)
    page.paste(inner, (x0, y0))
    d.rectangle((x0, y0, x0 + pw, y0 + ph), outline=INK, width=4)
    return page, (lambda px, py: (x0 + px * pw, y0 + py * ph)), (x0, y0, x0 + pw, y0 + ph)


def draw_panel(page, img, z, x0, y0, pw, ph, dim=0.0):
    """One framed panel at (x0, y0, pw, ph), its picture pushed in by z; returns the picture mapper."""
    s = max(pw / img.width, ph / img.height) * z
    inner = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    ox, oy = (inner.width - pw) // 2, (inner.height - ph) // 2
    inner = inner.crop((ox, oy, ox + pw, oy + ph))
    if dim:
        inner = Image.blend(inner, Image.new("RGB", inner.size, PAGE), dim)
    sh = Image.new("RGBA", (pw + 60, ph + 60), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((30, 30, pw + 30, ph + 30), fill=(0, 0, 0, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    page.paste(sh, (x0 - 18, y0 - 12), sh)
    d = ImageDraw.Draw(page)
    d.rectangle((x0 - 12, y0 - 12, x0 + pw + 12, y0 + ph + 12), fill=(250, 248, 240), outline=INK, width=5)
    page.paste(inner, (x0, y0))
    d.rectangle((x0, y0, x0 + pw, y0 + ph), outline=INK, width=4)
    return lambda px, py: (x0 - ox + px * img.width * s, y0 - oy + py * img.height * s)


def caption(im, text, x0, y_bottom, a, right=None):
    """A comic caption box tucked over a panel's bottom-left corner (the commentator's line)."""
    if not text or a <= 0:
        return
    d = ImageDraw.Draw(im)
    f = font("Poppins-Bold.ttf", 44)
    lines = wrap(d, text, f, SAFE_R_LOW - SAFE_L - 56)
    lh = 56
    bw = int(max(d.textlength(l, font=f) for l in lines)) + 56
    bh = lh * len(lines) + 34
    x0 = (right - bw + 20) if right else x0 - 20
    y0 = y_bottom - bh + 30
    y0 = min(max(y0, SAFE_T), SAFE_B - bh)  # inside the safe zone
    x0 = min(max(x0, SAFE_L), safe_right(y0 + bh) - bw)
    _NARR[:] = [(x0, y0, x0 + bw, y0 + bh)]
    y0 += int((1 - ease_out(a)) * 30)
    alpha = int(255 * ease_out(a))
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rectangle((x0 + 9, y0 + 9, x0 + bw + 9, y0 + bh + 9), fill=(0, 0, 0, int(alpha * 0.55)))
    ld.rectangle((x0, y0, x0 + bw, y0 + bh), fill=CREAM + (alpha,), outline=INK + (alpha,), width=5)
    for k, l in enumerate(lines):
        ld.text((x0 + 28, y0 + 15 + k * lh), l, font=f, fill=INK + (alpha,))
    im.paste(layer, (0, 0), layer)


def narration(im, text, where, a):
    """The cream caption box of a comic, the commentator's line."""
    if not text or a <= 0:
        return
    d = ImageDraw.Draw(im)
    f = font("Poppins-Bold.ttf", 46)
    lines = wrap(d, text, f, SAFE_R_LOW - SAFE_L - 60)  # fits the narrow lower zone too
    lh = 60
    bw = int(max(d.textlength(l, font=f) for l in lines)) + 60
    bh = lh * len(lines) + 40
    y0 = where - bh // 2 if isinstance(where, int) else (SAFE_T + 10 if where == "top" else SAFE_B - bh)
    y0 = min(max(y0, SAFE_T), SAFE_B - bh)
    x0 = SAFE_L + max(0, (safe_right(y0 + bh) - SAFE_L - bw) // 2)  # centred in the zone
    _NARR[:] = [(x0, y0, x0 + bw, y0 + bh)]
    y0 += int((1 - ease_out(a)) * -30)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    alpha = int(255 * ease_out(a))
    ld.rectangle((x0 + 10, y0 + 10, x0 + bw + 10, y0 + bh + 10), fill=(0, 0, 0, int(alpha * 0.55)))
    ld.rectangle((x0, y0, x0 + bw, y0 + bh), fill=CREAM + (alpha,), outline=INK + (alpha,), width=5)
    top = y0 + (bh - lh * len(lines)) / 2  # dead centre in the box, both ways (the Editor, 20 Dec 2026)
    for k, l in enumerate(lines):
        ld.text((x0 + bw / 2, top + k * lh + lh / 2), l, font=f, fill=INK + (alpha,), anchor="mm")
    im.paste(layer, (0, 0), layer)


def clear_spot(bx, by, bw, bh, tx=None):
    """The nearest place for a bw x bh bubble centred near (bx, by) that sits inside the safe zone and covers no
    face, caption box or other bubble (John, 20 Dec 2026: bubbles were landing on faces and on each other).
    If nowhere is clear it keeps the spot that covers least."""
    obs = [(r, 50) for r in _NARR] + [(r, 16) for r in _FACES] + [(r, 18) for r in _BUBS]

    def fit(cx, cy):
        cy = min(max(cy, SAFE_T + bh / 2), SAFE_B - bh / 2)
        cx = min(max(cx, SAFE_L + bw / 2), safe_right(cy + bh / 2) - bw / 2)
        return cx, cy

    def hit(cx, cy):
        x0, y0, x1, y1 = cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2
        tot = 0
        for (a0, b0, a1, b1), m in obs:
            ox = min(x1, a1 + m) - max(x0, a0 - m)
            oy = min(y1, b1 + m) - max(y0, b0 - m)
            if ox > 0 and oy > 0:
                tot += ox * oy
        return tot

    bx, by = fit(bx, by)
    if not obs or hit(bx, by) == 0:
        return bx, by
    best = (hit(bx, by), 0, bx, by)
    cands = []
    for dy in range(-960, 961, 24):
        for dx in (0, -80, 80, -160, 160, -260, 260, -380, 380):
            cands.append((abs(dy) + abs(dx) * 0.8, dx, dy))
    side = (lambda cx: (cx - W / 2) * (tx - W / 2) >= 0 or abs(cx - tx) < W * 0.3) if tx is not None else (lambda cx: True)
    for strict in (True, False):  # first on the speaker's own side of the frame, then anywhere
        for dist, dx, dy in sorted(cands):
            cx, cy = fit(bx + dx, by + dy)
            if strict and not side(cx):
                continue
            h = hit(cx, cy)
            if h == 0:
                return cx, cy
            if h < best[0]:
                best = (h, dist, cx, cy)
    return best[2], best[3]


def bubble(im, text, box, target, a, key=None):
    """A speech bubble: box centre (bx, by) in frame pixels, tail pointing at target (the speaker's mouth)."""
    if a <= 0:
        return
    k = ease_back(min(1.0, a * 1.0))
    d = ImageDraw.Draw(im)
    f = font("LuckiestGuy-Regular.ttf", 50)
    bx, by = box
    maxw = 560
    while True:  # inside the safe zone: narrower below 840 px down
        lines = wrap(d, text.upper(), f, maxw)
        lh = 58
        bw = int(max(d.textlength(l, font=f) for l in lines)) + 80
        bh = lh * len(lines) + 46
        by_ = min(max(by, SAFE_T + bh / 2), SAFE_B - bh / 2)
        room = safe_right(by_ + bh / 2) - SAFE_L
        if bw <= room or maxw <= 300:
            break
        maxw -= 40
    by = by_
    bx = min(max(bx, SAFE_L + bw / 2), safe_right(by + bh / 2) - bw / 2)
    for nx0, ny0, nx1, ny1 in _NARR:  # never on top of the caption box: sit just above it (or below, if no room)
        if bx - bw / 2 < nx1 and bx + bw / 2 > nx0 and by - bh / 2 < ny1 + 50 and by + bh / 2 > ny0 - 50:
            above = ny0 - 50 - bh / 2  # a clear gap, even while the caption box slides in
            by = above if above - bh / 2 >= SAFE_T else min(ny1 + 50 + bh / 2, SAFE_B - bh / 2)
            bx = min(max(bx, SAFE_L + bw / 2), safe_right(by + bh / 2) - bw / 2)
    if key is not None and key in _PLACED:
        bx, by = _PLACED[key]
    else:
        bx, by = clear_spot(bx, by, bw, bh, target[0])
        if key is not None:
            _PLACED[key] = (bx, by)
    _BUBS.append((bx - bw / 2, by - bh / 2, bx + bw / 2, by + bh / 2))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = bx - bw / 2, by - bh / 2, bx + bw / 2, by + bh / 2
    tx, ty = target
    # the tail: from the bubble edge towards the speaker, stopping short of them
    ex = min(max(tx, x0 + 50), x1 - 50)
    ey = y1 if ty > by else y0
    dist = math.hypot(tx - ex, ty - ey) or 1
    reach = min(150, dist * 0.6)
    px, py = ex + (tx - ex) / dist * reach, ey + (ty - ey) / dist * reach
    tail = [(ex - 28, ey), (ex + 28, ey), (px, py)]
    ld.polygon(tail, fill=(255, 255, 255, 255), outline=INK + (255,))
    ld.line([tail[0], tail[2], tail[1]], fill=INK + (255,), width=6)
    ld.rounded_rectangle((x0, y0, x1, y1), radius=min(60, bh // 2), fill=(255, 255, 255, 255), outline=INK + (255,), width=6)
    ld.line([(ex - 24, ey), (ex + 24, ey)], fill=(255, 255, 255, 255), width=8)  # open the tail into the bubble
    for i, l in enumerate(lines):
        lw = ld.textlength(l, font=f)
        ld.text((bx - lw / 2, y0 + 24 + i * lh), l, font=f, fill=INK + (255,))
    if k != 1:
        s = max(0.05, k)
        lw_, lh_ = int(W * s), int(H * s)
        small = layer.resize((lw_, lh_), Image.LANCZOS)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        layer.paste(small, (int(bx - bx * s), int(by - by * s)))
    im.paste(layer, (0, 0), layer)


def outline_text(d, xy, text, f, fill, stroke=6):
    d.text(xy, text, font=f, fill=fill, stroke_width=stroke, stroke_fill=INK)


def centre(d, y, text, f, fill, stroke=0):
    w = d.textlength(text, font=f)
    outline_text(d, ((W - w) / 2, y), text, f, fill, stroke) if stroke else d.text(((W - w) / 2, y), text, font=f, fill=fill)


def title_card(ep, t, first):
    """The first second has to hook: the episode's one-line hook, big, over the first panel."""
    if first.width > first.height * 1.2:  # a landscape panel: blurred behind, the whole picture framed above the title
        im = art_bg(first)
        pw = 1000; ph = int(pw * first.height / first.width)
        draw_panel(im, first, 1.0, 40, 1000, pw, ph)
    else:
        im, _ = cover(first, 1.08)
        im = Image.blend(im, Image.new("RGB", (W, H), (8, 10, 22)), 0.62)
    d = ImageDraw.Draw(im)
    # 14 Dec 2026 (TikTok: most viewers gone by 0:01 on EP4): the series label sits small in the corner, and the hook
    # is the biggest thing on screen. An episode can give a shorter "hook_card" line for this card.
    outline_text(d, (60, 150), f"HIS & HERS  ·  {ep.get('label') or 'EP ' + str(ep['ep'])}", font("LuckiestGuy-Regular.ttf", 44), GOLD, stroke=5)
    a = ease_back(t / 0.4)
    hook = (ep.get("hook_card") or ep.get("hook") or ep["title"]).upper()
    size = 132
    while size > 96 and len(wrap(d, hook, font("LuckiestGuy-Regular.ttf", size), 960)) > 4:
        size -= 6
    lines = wrap(d, hook, font("LuckiestGuy-Regular.ttf", size), 960)
    f = font("LuckiestGuy-Regular.ttf", int(size * (0.85 + 0.15 * a)))  # readable from the first frame (13 Dec 2026)
    y = 900 - len(lines) * (size + 18) // 2
    for line in lines:
        centre(d, y, line, f, (255, 255, 255), 8)
        y += size + 18
    return im


def end_card(ep, t):
    """The last scene IS the end card (the Editor, 20 Dec 2026: no separate plain card). The final panel stays on
    screen, held on its last frame with a slow push, darkened at the top; the episode's lines sit over it and the
    branding sits in a panel inside it. Everything stays in the safe zone: 288-1248px down, 192-888px across above
    840px and 300-780px below it, centred on x=540."""
    last = ep["panels"][-1]
    img = panel_at(last, 99.0, 1.0)  # a clip's last frame (a still is just the still)
    fx, fy = last.get("focus", (0.5, 0.45))
    z = 1.0 + 0.03 * min(1.0, t / 3.0)
    scene, _ = cover(img, z, fx, fy)
    # the scene drops 260px so the faces sit below the words and the branding, which go between the two heads,
    # clear of the product (the Editor, 20 Dec 2026: the badge sat on the driver shaft and the receipt)
    im = art_bg(img).convert("RGBA")
    im.paste(scene, (0, 260))
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    deep = 1060 if ep.get("vote") else 640  # with a question on it, the wash runs behind the HIS / HERS buttons too (27 Dec 2026)
    for y in range(0, deep + 260):  # a wash for the words: light at the very top (the blurred art shows, no flat dark band)
        a_ = 110 + 105 * min(1.0, y / 280) if y < deep else 215 * (1 - (y - deep) / 260)
        sd.line((0, y, W, y), fill=(8, 12, 28, int(max(0, a_))))
    im.alpha_composite(shade)
    d = ImageDraw.Draw(im)
    e = ep["end"]
    f = font("Poppins-Bold.ttf", 48)
    y = 310
    for i, line in enumerate(e["lines"]):
        for l in wrap(d, line, f, 690):
            if t > 0.15 + i * 0.45:
                centre(d, y, l, f, (255, 255, 255) if i == 0 else GOLD, 4)
            y += 62
        y += 18
    if not ep.get("vote") and next_episode_written(ep):  # an honest "every week" (John, 11 Dec 2026), only if the next one is written
        if t > 1.8:
            centre(d, y + 4, "New episode every Sunday", font("Poppins-Bold.ttf", 34), (220, 225, 240), 3)
        y += 50
    if t > 0.15:  # the branding, in a panel under the words, between the heads, inside the safe zone (there from the start)
        a = ease_back((t - 0.15) / 0.35)
        bw, bh = 480, 230
        x0, y0 = 300, min(max(y + 10, SAFE_T), SAFE_MID - bh)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 34, fill=(14, 20, 38, 232), outline=GOLD + (255,), width=4)
        s_ = max(0.6, min(1.0, a))
        if s_ < 1.0:
            lay = lay.resize((int(W * s_), int(H * s_)))
            pad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            cx, cy = x0 + bw / 2, y0 + bh / 2
            pad.alpha_composite(lay, (int(cx - cx * s_), int(cy - cy * s_)))
            lay = pad
        im.alpha_composite(lay)
        if a > 0.85:
            d = ImageDraw.Draw(im)
            fb = font("Anton-Regular.ttf", 84)
            w1, w2, w3 = (d.textlength(w, font=fb) for w in ("Golf", "Price", " AI"))
            x = (W - w1 - w2 - w3) / 2
            d.text((x, y0 + 16), "Golf", font=fb, fill=(255, 255, 255))
            d.text((x + w1, y0 + 16), "Price", font=fb, fill=GREEN)
            d.text((x + w1 + w2, y0 + 16), " AI", font=fb, fill=(255, 255, 255))
            centre(d, y0 + 124, "Full Swing. Not full price.", font("Poppins-Bold.ttf", 30), GREEN)
            centre(d, y0 + 170, SITE.upper(), font("Poppins-Bold.ttf", 32), (235, 238, 245))
        kw = dm_keyword()
        if kw and t > 1.2:  # the call to action, once comment-to-DM is switched on: viewers watch but rarely tap
            d = ImageDraw.Draw(im)
            fc = font("Poppins-Bold.ttf", 36)
            msg = f"Comment {kw} for the link"
            cw = d.textlength(msg, font=fc) + 56
            cy0 = y0 + bh + 22
            d.rounded_rectangle(((W - cw) / 2, cy0, (W + cw) / 2, cy0 + 66), 33, fill=GOLD + (255,))
            centre(d, cy0 + 9, msg, fc, (14, 20, 38))
        if ep.get("vote") and not kw and t > 0.9:  # take a side (25 Dec 2026): one word in the comments
            d = ImageDraw.Draw(im)
            vy = y0 + bh + 20
            fq = font("Poppins-Bold.ttf", 38)
            for l in wrap(d, ep["vote"], fq, 690):
                centre(d, vy, l, fq, (255, 255, 255), 4)
                vy += 50
            fc, a2 = font("Anton-Regular.ttf", 58), ease_back(min(1.0, (t - 0.9) / 0.35))
            for word, cx, col, ink in (("HIS", W / 2 - 125, (64, 132, 214), (255, 255, 255)), ("HERS", W / 2 + 125, GOLD, (14, 20, 38))):
                hw, hh = 105 * max(0.6, a2), 44 * max(0.6, a2)
                d.rounded_rectangle((cx - hw, vy + 54 - hh, cx + hw, vy + 54 + hh), 26, fill=tuple(col) + (255,), outline=(255, 255, 255, 255), width=4)
                tw = d.textlength(word, font=fc)
                d.text((cx - tw / 2, vy + 14), word, font=fc, fill=ink)
            centre(d, vy + 116, "One word in the comments", font("Poppins-Bold.ttf", 38), (255, 255, 255), 4)
    return im.convert("RGB")


def dm_keyword():
    """The comment-to-DM keyword, only while that's switched on (data/agents/dm-replies.json): a call to comment
    that nobody answers would let viewers down."""
    try:
        dm = json.loads((ROOT / "data" / "agents" / "dm-replies.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return (dm.get("keyword") or "PRICE") if dm.get("enabled") else None


def next_episode_written(ep):
    """Another episode airs after this one and its panels are all in, so "every Sunday" is a promise we can keep.
    Air dates decide the order where set (EP6 on 20 Dec comes before EP5 on 27 Dec); otherwise episode numbers."""
    try:
        eps = json.loads((ROOT / "data" / "heist-episodes.json").read_text(encoding="utf-8"))["episodes"]
    except (OSError, ValueError, KeyError):
        return False
    me, my_air = ep.get("ep") or 0, ep.get("air")

    def after(o):
        if o.get("ep") == me:
            return False
        if o.get("air") and my_air:
            return o["air"] > my_air
        return (o.get("ep") or 0) > me

    return any(after(o) and all((ROOT / p["img"]).exists() for p in o.get("panels", [])) for o in eps)


def hook_words(im, ep):
    """The hook on screen from the first frame (the Editor, 20 Dec 2026), top of the safe zone, centred."""
    text = ep.get("hook")
    if not text:
        return
    d = ImageDraw.Draw(im)
    f = font("LuckiestGuy-Regular.ttf", 64)
    lines = wrap(d, text.upper(), f, SAFE_R - SAFE_L - 20)[:3]
    y = SAFE_T + 20
    for ln in lines:
        tw = d.textlength(ln, font=f)
        outline_text(d, ((SAFE_L + SAFE_R - tw) / 2, y), ln, f, GOLD, stroke=8)
        y += 74


def cold_frame(ep, cold, lt):
    im = _cold_frame(ep, cold, lt)
    hook_words(im, ep)
    return im


def _cold_frame(ep, cold, lt):
    """The cold open: the big moment hits with a white flash, a shake that dies away and a slammed word."""
    p = ep["panels"][cold["panel"]]
    img = panel_at(p, cold.get("from", 0.0) + lt)
    fx, fy = p.get("focus", (0.5, 0.45))
    if cold.get("pull"):  # a reveal: start tight on a face, pull back to show what they're looking at (EP6, 14 Dec 2026)
        z0, z1, pd = cold["pull"]
        k = ease_out(lt / pd)
        zx, zy = cold.get("pull_from", (fx, fy))
        z = z0 + (z1 - z0) * k
        cx, cy = zx + (fx - zx) * k, zy + (fy - zy) * k
        if lt < 0.35:  # the gasp lands with a jolt
            cx += 0.006 * math.sin(lt * 70) * (1 - lt / 0.35)
        im, mp = cover(img, z, cx, cy)
        if cold.get("narr"):
            narration(im, cold["narr"], "bottom", 1.0)  # on screen from the first frame
        b = cold.get("bubble")
        if b and lt >= b.get("at", 0):
            bubble(im, b["text"], mp(*b["box"]), mp(*b["to"]), (lt - b.get("at", 0)) / 0.25)
        return im
    decay = math.exp(-lt * 4.5)
    dx = 0.014 * decay * math.sin(lt * 57)
    dy = 0.010 * decay * math.sin(lt * 43 + 1)
    z = 1.13 - 0.07 * ease_out(lt / 0.6)
    im, _ = cover(img, z, fx + dx, fy + dy)
    if 0.06 < lt < 0.26:  # the impact flash, a beat in, so the first frame (the feed preview) is the clean picture
        im = Image.blend(im, Image.new("RGB", (W, H), (255, 250, 235)), 0.75 * (1 - (lt - 0.06) / 0.2))
    word = cold.get("slam")
    if word:
        d = ImageDraw.Draw(im)
        k = ease_back(lt / 0.3)
        size = int(230 * (1 + 0.6 * (1 - min(1.0, k))))
        f = font("LuckiestGuy-Regular.ttf", size)
        tw = d.textlength(word, font=f)
        sy = cold.get("slam_y", 420)
        right = safe_right(sy + size / 2)  # narrower below 840 px
        while tw > right - SAFE_L - 20 and size > 80:  # inside the safe zone
            size -= 8
            f = font("LuckiestGuy-Regular.ttf", size)
            tw = d.textlength(word, font=f)
            right = safe_right(sy + size / 2)
        outline_text(d, ((SAFE_L + right - tw) / 2, sy - size / 2), word, f, GOLD, stroke=12)
    if cold.get("narr"):  # the commentator's line, on screen from the first frame
        narration(im, cold["narr"], "bottom", 1.0)
    return im


_SCAN = []


def rewind_frame(ep, cold, lt, dur):
    """Rewinding the tape: the story so far plays backwards, fast and faded, while the commentator explains."""
    n = cold["panel"] + 1
    u = min(0.999, lt / dur)
    j = n - 1 - int(u * n)
    v = (u * n) % 1
    p = ep["panels"][j]
    span = (clip_of(p["clip"]).n / FPS) if p.get("clip") else 0
    img = panel_at(p, (1 - v) * span) if span else panel_img(p["img"])
    im, _ = cover(img, 1.04, *p.get("focus", (0.5, 0.45)))
    grey = im.convert("L").convert("RGB")
    im = Image.blend(Image.blend(im, grey, 0.55), Image.new("RGB", (W, H), (40, 60, 110)), 0.18)
    if not _SCAN:
        sc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sc)
        for y in range(0, H, 6):
            sd.line((0, y, W, y), fill=(0, 0, 0, 45))
        _SCAN.append(sc)
    im = im.convert("RGBA")
    im.alpha_composite(_SCAN[0])
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    if int(lt * 3) % 2 == 0:
        outline_text(d, (60, 110), "<< REWIND", font("LuckiestGuy-Regular.ttf", 64), (255, 255, 255), stroke=6)
    narration(im, cold["then"], "bottom", lt / 0.3)
    return im


def frame_at(ep, segs, t):
    _NARR.clear(); _FACES.clear(); _BUBS.clear()
    for kind, a, b, data in segs:
        if a <= t < b or (kind == "outro" and t >= a):
            break
    if kind == "cold":
        return cold_frame(ep, data, t - a)
    if kind == "rewind":
        return rewind_frame(ep, data, t - a, b - a)
    if kind == "intro":
        return title_card(ep, t - a, panel_img(ep["panels"][0]["img"]))
    if kind == "outro":
        return end_card(ep, t - a)
    p, lt, dur = data["p"], t - a, b - a
    img = panel_at(p, lt, dur)
    landscape = img.width > img.height * 1.2
    if landscape:  # a comic page of two panels: the new one pops in under the last
        i = data["i"]
        top_i = i - (i % 2)
        im = art_bg(panel_img(ep["panels"][top_i]["img"]))
        d = ImageDraw.Draw(im)
        d.text((50, 110), f"HIS & HERS  ·  {ep['title'].upper()}", font=font("LuckiestGuy-Regular.ttf", 46), fill=GOLD)
        pw = 1000
        ph = int(pw * img.height / img.width)
        slots = [(40, 240), (40, 240 + ph + 80)]
        # a panel on its own (the first of a pair, or a last odd one) sits in the middle of the frame, not at the
        # top over 40% empty page (the Editor, 6 Dec 2026); its partner then pops in beneath on the next beat
        alone = i % 2 == 0
        if alone:
            slots[0] = (40, (H - ph) // 2 - 40)
        z = 1.0 + 0.04 * (lt / dur)
        pop = 1.0 + 0.04 * (1 - ease_out(lt / 0.25))
        if i % 2 == 1:  # the panel above stays, a touch dimmed
            draw_panel(im, panel_img(ep["panels"][top_i]["img"]), 1.04, *slots[0], pw, ph, dim=0.25)
        x0, y0 = slots[i % 2]
        mp = draw_panel(im, img, z * pop, x0, y0, pw, ph)
        caption(im, p.get("narr"), x0, y0 + ph, lt / 0.3, right=(x0 + pw) if p.get("cap_right") else None)
        shown = [(bt, b) for bt, b in data["bubbles"] if t >= bt]
        last_swap = max([k for k, (bt, b) in enumerate(shown) if b.get("replace")] or [0])
        for bt, bdef in shown[last_swap:]:  # a "replace" bubble takes the previous one's place
            bubble(im, bdef["text"], mp(*bdef["box"]), mp(*bdef["to"]), (t - bt) / 0.3)
        return im
    z = 1.0 + (0.02 if p.get("clip") else 0.05) * (lt / dur)  # the slow push-in (gentler when the panel moves)
    pop = 1.0 + 0.04 * (1 - ease_out(lt / 0.25))  # each cut lands with a little punch
    portrait = img.height > img.width * 1.2
    if portrait:
        im, mp = cover(img, z * pop, *p.get("focus", (0.5, 0.45)))
        where = p.get("narr_at", "top")
    else:
        im, mp, box = framed(img, z * pop, 1010)
        where = box[3] + 120 if p.get("narr_at", "below") == "below" else box[1] - 120
        d = ImageDraw.Draw(im)
        d.text((50, 120 if box[1] > 400 else 60), f"HIS & HERS  ·  {ep['title'].upper()}", font=font("LuckiestGuy-Regular.ttf", 44), fill=GOLD)
    for fx0, fy0, fx1, fy1 in p.get("faces", []):  # panel-relative face boxes, mapped onto this frame
        (ax, ay), (bx_, by_) = mp(fx0, fy0), mp(fx1, fy1)
        _FACES.append((min(ax, bx_), min(ay, by_), max(ax, bx_), max(ay, by_)))
    narration(im, p.get("narr"), where, lt / 0.3)
    shown = [x for x in data["bubbles"] if t >= x[0]]
    last_swap = max([k for k, (bt, b) in enumerate(shown) if b.get("replace")] or [0])  # a reply can take the first line's place
    for bt, bdef in shown[last_swap:]:
        if t >= bt:
            bx, by = mp(*bdef["box"])
            tx, ty = mp(*bdef["to"])
            bubble(im, bdef["text"], (bx, by), (tx, ty), (t - bt) / 0.3, key=(ep.get("ep"), p.get("img"), bdef["text"]))
    return im


# ---------------------------------------------------------------- sound
def _fit(x, m):
    import numpy as np
    return np.pad(x[:m], (0, max(0, m - len(x))))


def crash():
    """A decorated tree going over: a heavy thud, a crunch of branches, baubles smashing and bells jangling."""
    import numpy as np
    import agent_audio as A
    SR = A.SR
    n = int(1.8 * SR)
    t = np.arange(n) / SR
    out = A._sweep(n, 120, 42, 7) * A._env(n, .003, .28) * 1.0  # the thud
    rough = np.convolve(A._noise(n, 41), np.ones(40) / 40, mode="same") * 9
    out += rough * A._env(n, .002, .22) * .8  # branches
    r = np.random.RandomState(7)
    for i in range(16):  # baubles smashing, one after another
        at = int(r.uniform(.04, .95) * SR)
        m = n - at
        f = r.uniform(2400, 6200)
        out[at:] += _fit(A._tone(f, m / SR, (1, .5, .3), .0005, .05, .16), m)
        out[at:] += np.diff(A._noise(m + 1, 60 + i)) * A._env(m, .0003, .018) * .22
    for i in range(10):  # the bells on the tree
        at = int(r.uniform(.05, 1.2) * SR)
        m = n - at
        out[at:] += _fit(A._tone(r.uniform(3000, 4200), m / SR, (1, .3), .0005, .12, .07), m)
    return out / (np.max(np.abs(out)) or 1) * .95


def scratch():
    """A record scratch into a fast rewind."""
    import numpy as np
    import agent_audio as A
    SR = A.SR
    n = int(.28 * SR)
    s = A._sweep(n, 900, 180, 14) * A._env(n, .002, .12) * .5 + np.diff(A._noise(n + 1, 77)) * A._env(n, .001, .06) * .25
    w = int(1.0 * SR)
    whoosh = np.convolve(A._noise(w, 78), np.ones(12) / 12, mode="same") * np.linspace(.2, 1, w) ** 2 * np.linspace(1, 0, w) * .9
    return np.concatenate([s, whoosh * .4])


def heist_music(dur, segs, voices, out_wav):
    """A sneaky heist theme in A minor: walking bass, brushed hats, finger-snaps, a vibes stab;
    ducked under the commentator, a 'dun-dun' sting where a panel asks for it, a chime at the end."""
    import numpy as np
    import agent_audio as A
    SR = A.SR
    N = int((dur + 1) * SR)
    music, fx, vox = np.zeros(N), np.zeros(N), np.zeros(N)

    def add(buf, s, at, gain=1.0):
        if s is None or at < 0:
            return
        i = int(at * SR)
        s = s[:len(buf) - i]
        buf[i:i + len(s)] += s * gain

    walk = [110, 131, 147, 165, 110, 131, 165, 156]  # A C D E A C E Eb (a sly chromatic turn)
    chords = [(220, 262, 330), (147 * 2, 175 * 2, 220 * 2), (165 * 2, 208 * 2, 247 * 2), (220, 262, 330)]
    m0 = next((a for kind, a, b, d in segs if kind == "intro"), 0.0)  # after a cold open, the theme starts with the title
    for kind, a, b, data in segs:
        if kind == "cold":
            if data.get("sfx", "crash") == "crash":
                add(fx, crash(), a + 0.06, 1.0)
            else:  # a 'dun-dun' sting under the gasp
                add(fx, A._tone(98, .35, (1, .5, .3), .003, .2, .5), a + .05)
                add(fx, A._tone(92.5, .7, (1, .5, .3), .003, .5, .55), a + .45)
        if kind == "rewind":
            add(fx, scratch(), a, 0.8)
    k = 0
    while m0 + k * BEAT < dur:
        at = m0 + k * BEAT
        add(music, A._tone(walk[k % 8] / 2, BEAT * 0.9, (1, .35, .12), .004, .25, .55), at)
        add(music, A.hat() * .45, at + BEAT / 2)
        if k % 2:
            add(music, A._clap() * .35, at)  # snaps on 2 and 4
        if k % 4 == 0:
            for j, fq in enumerate(chords[(k // 4) % 4]):
                add(music, A._tone(fq * 2, 1.2, (1, .5, .1), .002, .6, .07), at + .02 * j)  # vibes
        k += 1
    for kind, a, b, data in segs:
        if kind == "panel" and data["p"].get("sting"):
            add(fx, A._tone(98, .35, (1, .5, .3), .003, .2, .5), a + .05)
            add(fx, A._tone(92.5, .7, (1, .5, .3), .003, .5, .55), a + .45)
        if kind == "outro":
            add(fx, A.chime(), a + .15, .8)
    duck = np.ones(N)
    for at, path in voices:
        with wave.open(str(path)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
        if sr != SR:
            x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x)
        add(vox, x, at, 1.0)
        i, j, r = int((at - .1) * SR), int((at + len(x) / SR + .15) * SR), int(.12 * SR)
        duck[max(0, i):j] = np.minimum(duck[max(0, i):j], .32)
    duck = np.convolve(duck, np.ones(int(.1 * SR)) / int(.1 * SR), mode="same")  # smooth the dips
    mix = music * duck * .5 + fx + vox * 1.15
    mix = mix[:int(dur * SR)]
    fade = int(.8 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = mix / (np.max(np.abs(mix)) or 1) * .9
    with wave.open(str(out_wav), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- episode
def render(ep_no, voice, out_path):
    eps = json.loads((ROOT / "data" / "heist-episodes.json").read_text(encoding="utf-8"))["episodes"]
    ep = next(e for e in eps if e["ep"] == ep_no)
    if voice and ep.get("narrator"):  # an episode can ask for another narrator (John, 4 Dec 2026: EP6 gets Nathaniel's excitement)
        try:
            n = json.loads((ROOT / "data" / "heist-voice.json").read_text(encoding="utf-8")).get("narrators", {}).get(ep["narrator"])
            voice = (n or {}).get("voice") or voice
        except (OSError, ValueError):
            pass
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        segs, dur, voices = plan(ep, voice, tmp)
        silent = tmp / "v.mp4"
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        still = None
        for i in range(int(dur * FPS)):
            t = i / FPS
            im = frame_at(ep, segs, t)
            from agent_video import punch_in  # moving from the first frame (13 Dec 2026)
            proc.stdin.write(punch_in(im.convert("RGB"), t, amount=0.05).tobytes())  # gentler: the title runs wide
            last = [s for s in segs if s[0] == "panel"][-1]
            if still is None and t >= last[2] - 0.4:
                still = im.convert("RGB")
        proc.stdin.close()
        proc.wait(timeout=600)
        wav = tmp / "a.wav"
        try:
            heist_music(dur, segs, voices, wav)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k",
                            "-shortest", "-movflags", "+faststart", str(out_path)], check=True, timeout=300)
        except Exception as e:  # a silent video beats no video
            print("sound skipped:", e)
            silent.replace(out_path)
    cover_img = thumbnail(ep)
    cover_img.save(out_path.with_suffix(".jpg"), quality=92)
    print(f"EP {ep_no} '{ep['title']}': {dur:.1f}s, voice {voice or 'none'} -> {out_path}")
    return out_path


def thumbnail(ep):
    """The cover: the episode's key panel, HIS & HERS and the episode title, inside the 4:5 grid crop."""
    p = ep["panels"][ep.get("cover_panel", len(ep["panels"]) - 1)]
    img = panel_img(p["img"])
    if img.height > img.width * 1.2:
        im, _ = cover(img, 1.02, *p.get("focus", (0.5, 0.45)))
    else:  # framed under the title, the hook beneath it: all inside the 4:5 grid crop (y 285 to 1635), no empty page
        pw = 940 if img.height > img.width * 0.9 else 1010
        ph = int(pw * img.height / img.width)
        im = art_bg(img)  # the panel's own art, blurred, behind: no empty page
        draw_panel(im, img, 1.0, (W - pw) // 2, 560, pw, ph)
        box = ((W - pw) // 2, 560, (W + pw) // 2, 560 + ph)
        d = ImageDraw.Draw(im)
        y = box[3] + 60
        for line in wrap(d, (ep.get("hook") or "").upper(), font("LuckiestGuy-Regular.ttf", 84), 960)[:2]:
            centre(d, y, line, font("LuckiestGuy-Regular.ttf", 84), GOLD, 6)
            y += 96
    # "title_at": "bottom" (the Editor, 7 Dec 2026, EP4): when the panel's action is at the top (her hand and the
    # receipt), the title sits low over the table instead, still inside the 4:5 grid crop (y 285 to 1635)
    low = ep.get("title_at") == "bottom"
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(0, 700):
        yy = (1635 + 300 - y) if low else (285 + y - 300)
        sd.line([(0, yy), (W, yy)], fill=(8, 10, 22, int(200 * (1 - y / 700))))
    im = im.convert("RGBA")
    im.alpha_composite(shade)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    ty = ep.get("title_y") or ([1330, 1465] if low else [400, 535])  # headroom in the 4:5 card (the Editor, 20 Dec 2026)  # an episode can place its title exactly
    centre(d, ty[0], "HIS & HERS", font("LuckiestGuy-Regular.ttf", 120), GOLD, 7)
    centre(d, ty[1], ep["title"].upper(), font("LuckiestGuy-Regular.ttf", 76), (255, 255, 255), 6)
    return im


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, required=True)
    ap.add_argument("--voice", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    render(a.ep, a.voice, a.out)
