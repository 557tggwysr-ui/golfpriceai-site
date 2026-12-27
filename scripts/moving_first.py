"""A moving first slide for ANY carousel (John, 27 Dec 2026: "Carousels are doing well, let's keep them. Moving first
slide where possible"). It animates the slide's own pieces, so nothing is designed twice: the headline is on screen
from the first frame, pictures drop in on the beat, the line on a chart draws itself, and it ends on the finished still.
1080x1350, about six seconds, with our own music. The still stays as the cover, for TikTok, and if the film won't go.

    MF.html_film(pid, page_html, style)   a slide drawn as a web page (scripts/carousel_pro.py keeps slide 1's page in FIRST)
    with MF.record() as rec: ...           a slide painted with Pillow: the painter calls MF.mark(im, "head") after each piece
    MF.layer_film(pid, rec, style)
Both return the file name for the post's "slideVideo", or None (never an error: a carousel without a film still posts).
"""
import re
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1350
BPM = 124
UPBEAT = ("upbeat-house", "upbeat-indie", "upbeat-funk")  # John, 27 Dec 2026; each post gets a fresh track in one of these
TRACKS = ROOT / "assets" / "social" / "audio" / "carousel"  # one of each, kept for when ElevenLabs can't answer
_REC = None

# What each piece does, decided from what it is. Everything uses from(), so every piece lands exactly where the still has it.
JS = """
window.__timelines = window.__timelines || {};
(function () {
  const B0 = %(b0).4f, S = %(s).4f, DUR = %(dur).2f, at = (n) => B0 + S * n, root = document.getElementById("root");
  const tl = gsap.timeline({ paused: true }), has = (e, c) => e.classList.contains(c);
  function kind(e) {
    if (e.dataset.kind) return e.dataset.kind;
    if (["bg", "grade", "shade", "board", "frame", "dots", "count"].some((c) => has(e, c)) || ["SCRIPT", "STYLE"].includes(e.tagName)) return e.tagName === "IMG" || has(e, "bg") ? "bg" : "still";
    const q = e.getBoundingClientRect(); if (q.width * q.height > 900000 && !e.textContent.trim() && !has(e, "string")) return "still"; // a shade over the photo
    if (has(e, "string")) return "string";
    if (e.tagName === "svg") return "flag";
    if (has(e, "pin")) return "pin";
    if (has(e, "prod") || has(e, "pcard") || has(e, "pol") || (e.querySelector("img") && !has(e, "glass"))) return "pic";
    if (has(e, "next") || (e.textContent.includes("\\u2192") && !has(e, "note"))) return "next";
    return has(e, "glass") && !has(e, "light") ? "glass" : "head";
  }
  const els = [...root.children].map((e) => ({ e, k: kind(e), top: e.getBoundingClientRect().top })), of = (k) => els.filter((x) => x.k === k);
  of("bg").forEach((x) => tl.fromTo(x.e, { scale: 1 }, { scale: 1.06, transformOrigin: "50%% 50%%", duration: DUR, ease: "none" }, 0));
  let n = 1;
  // the hook: all of it there from the first frame (Instagram shows that one before anyone stops), already moving
  const words = [];
  of("head").sort((a, b) => a.top - b.top).forEach((x, i) => { tl.from(x.e, { scale: .9, y: "+=22", duration: .4, ease: "power3.out" }, i * .05); words.push(x.e); });
  of("glass").forEach((x) => {
    tl.from(x.e, { y: "+=26", duration: .35, ease: "power3.out" }, 0);
    [...x.e.querySelectorAll(".kick,.head")].forEach((h, i) => { tl.from(h, { scale: has(h, "gold") ? 1.25 : .9, duration: .4, ease: "power3.out" }, i * .05); if (has(h, "head")) words.push(h); });
  });
  if (words.length) { // then the line that matters gives one kick just before the first picture lands
    const w = words.find((h) => has(h, "gold")) || words[Math.min(1, words.length - 1)];
    tl.to(w, { scale: 1.09, duration: S * .2, ease: "power2.out" }, at(.5)); tl.to(w, { scale: 1, duration: S * .5, ease: "power2.inOut" }, at(.7));
  }
  of("line").forEach((x) => { tl.from(x.e, { clipPath: "inset(0%% 100%% 0%% 0%%)", duration: S * 2.6, ease: "power2.inOut" }, at(n)); n += 3; });
  of("price").forEach((x) => { tl.from(x.e, { opacity: 0, scale: 2.1, rotation: -7, duration: S * .45, ease: "power4.out" }, at(n)); n += 1; });
  // pictures drop in, one a beat (two a beat when there are more than three)
  const pics = of("pic"), pins = of("pin"), step = pics.length > 3 ? .5 : 1, r0 = n;
  pics.forEach((x, i) => {
    const when = at(r0 + i * step), side = i %% 2 ? 14 : -14;
    tl.from(x.e, { y: "-=620", rotation: (side > 0 ? "+=" : "-=") + Math.abs(side), opacity: 0, duration: S * .75, ease: "bounce.out" }, when);
    if (pins[i]) tl.from(pins[i].e, { scale: 0, opacity: 0, duration: S * .3, ease: "back.out(3)" }, when + S * .55);
    for (let b = Math.ceil(r0 + pics.length * step) + 1 + i %% 2; at(b) + S < DUR; b += 4) { // and they don't sit still
      tl.to(x.e, { rotation: "+=2.5", y: "-=10", duration: S * .5, ease: "sine.out" }, at(b)); tl.to(x.e, { rotation: "-=2.5", y: "+=10", duration: S * .5, ease: "sine.in" }, at(b) + S * .5);
    }
  });
  n = Math.ceil(r0 + pics.length * step);
  of("late").forEach((x) => tl.from(x.e, { opacity: 0, y: "+=24", duration: S * .5, ease: "power3.out" }, at(n++)));
  of("flag").forEach((x) => tl.from(x.e, { y: "-=260", opacity: 0, duration: S * .7, ease: "bounce.out" }, at(Math.max(1, n - 1))));
  of("string").forEach((x) => tl.from(x.e, { opacity: 0, duration: S }, at(n)));
  const nx = of("next");
  nx.forEach((x) => {
    const when = Math.max(at(n), DUR - S * 5.5);
    tl.from(x.e, { opacity: 0, y: "+=40", duration: S * .5, ease: "back.out(2)" }, Math.min(when, DUR - S * 2));
    for (let t = when + S; t + S * .7 < DUR; t += S * 2) { tl.to(x.e, { x: "+=18", duration: S * .25, ease: "power2.out" }, t); tl.to(x.e, { x: "-=18", duration: S * .35, ease: "power2.in" }, t + S * .25); }
  });
  window.__timelines["main"] = tl;
})();
"""


@contextmanager
def record():
    """Collects the pieces of a Pillow cover as it's painted (see mark)."""
    global _REC
    before, _REC = _REC, []
    try:
        yield _REC
    finally:
        _REC = before


def mark(im, kind):
    """Called by a painter after each piece. kind: bg, still, head, line, price, pic, late, next. Does nothing unless recording."""
    if _REC is not None:
        _REC.append((kind, im.convert("RGB").copy()))


def _piece(a, b):
    """What was added between two states of the picture, as a see-through layer that puts b back when laid over a."""
    import numpy as np
    from PIL import Image
    A, B = (np.asarray(x).astype("float32") for x in (a, b))
    alpha = np.clip(np.abs(B - A).max(2) / 48, 0, 1)
    alpha[alpha < .02] = 0
    if not alpha.any():
        return None, None
    c = np.clip((B - A * (1 - alpha[..., None])) / np.maximum(alpha[..., None], .02), 0, 255)
    im = Image.fromarray(np.dstack([c, alpha * 255]).round().astype("uint8"), "RGBA")
    return im, im.getchannel("A").getbbox()


def _music(wav, secs, name, style):
    """A fresh upbeat track (scripts/agent_music.py), or the kept one of the same kind. Returns False if there's neither."""
    import numpy as np
    style = style or UPBEAT[sum(map(ord, name)) % len(UPBEAT)]
    try:
        import agent_music
        x = agent_music.compose(style, secs, 44100, np, bpm=BPM)
        if x is not None:
            import wave
            with wave.open(str(wav), "w") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
                w.writeframes((x / (np.max(np.abs(x)) or 1) * .89 * 32767).astype(np.int16).tobytes())
            return True
    except Exception as e:
        print("moving slide: ElevenLabs skipped:", e)
    kept = TRACKS / f"{style}.mp3"
    if not kept.exists():
        return False
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(kept), "-t", str(secs), "-ac", "1", "-ar", "44100", str(wav)], check=True)
    return True


def _tempo(wav, bpm):
    b0, s = .45, 60 / bpm
    try:
        import guess_film
        b0, s = guess_film.beat_grid(wav, bpm)
    except Exception as e:
        print("moving slide: beat grid skipped:", e)
    while b0 > s:
        b0 -= s
    return max(b0, s * .6), s


def _film(name, head, body, style, music, out_dir, comp):
    import hf_render
    out = Path(out_dir or ROOT / "social-videos") / f"{name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav, silent = out.with_suffix(".wav"), out.with_name(out.stem + ".silent.mp4")
    b0, s = .45, 60 / BPM
    music = music and _music(wav, 9.0, name, style)
    if music:
        b0, s = _tempo(wav, BPM)
    dur = round(min(b0 + s * 13, 8.0), 2)
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}"><script src="gsap.min.js"></script>{head}'
            f'<style>#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden}}</style></head><body><div id="root" data-composition-id="main" data-start="0" '
            f'data-duration="{dur}" data-width="{W}" data-height="{H}">{body}</div><script>{JS % dict(b0=b0, s=s, dur=dur)}</script></body></html>')
    (comp / "index.html").write_text(page, encoding="utf-8")
    hf_render.render(comp, silent, quality="looks")
    if music and wav.exists():
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=out:st={dur - .6:.2f}:d=0.6,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
        wav.unlink(missing_ok=True)
    else:
        silent.replace(out)
    print("moving slide:", out.name, f"{dur}s")
    return out.name


def _comp(name):
    c = ROOT / "video" / "compositions" / name
    shutil.rmtree(c, ignore_errors=True)
    c.mkdir(parents=True)
    return c


def html_film(pid, page, style=None, music=True, out_dir=None):
    """page: the finished HTML of slide 1 (scripts/carousel_pro.py)."""
    if not page:
        return None
    name, comp = f"{pid}-s1", _comp(f"{pid}-s1")
    try:
        seen = {}

        def local(m):  # the renderer can't open files from elsewhere on the disk: copy each picture and font in
            u = m.group(0)
            if u not in seen:
                src = Path(unquote(urlparse(u).path))
                seen[u] = f"a{len(seen)}{src.suffix}"
                shutil.copy(src, comp / seen[u])
            return seen[u]
        page = re.sub(r"file://[^'\")\s]+", local, page)
        css = "".join(re.findall(r"<style.*?</style>", page, re.S))
        return _film(name, css, re.search(r"<body[^>]*>(.*)</body>", page, re.S)[1], style, music, out_dir, comp)
    except Exception as e:
        print("moving slide skipped, the still goes out:", pid, str(e)[:300])
        return None
    finally:
        shutil.rmtree(comp, ignore_errors=True)


def layer_film(pid, rec, style=None, music=True, out_dir=None):
    """rec: [(kind, picture so far)...] from record()."""
    if not rec or len(rec) < 3:
        return None
    name, comp = f"{pid}-s1", _comp(f"{pid}-s1")
    try:
        rec[0][1].save(comp / "l0.png")
        body = '<img class="bg" src="l0.png" style="position:absolute;inset:0">'
        for i in range(1, len(rec)):
            im, box = _piece(rec[i - 1][1], rec[i][1])
            if im is None:
                continue
            im.crop(box).save(comp / f"l{i}.png")
            body += f'<img data-kind="{rec[i][0]}" src="l{i}.png" style="position:absolute;left:{box[0]}px;top:{box[1]}px;width:{box[2] - box[0]}px;height:{box[3] - box[1]}px">'
        return _film(name, "<style>*{margin:0;padding:0;box-sizing:border-box}body{background:#071a10}</style>", body, style, music, out_dir, comp)
    except Exception as e:
        print("moving slide skipped, the still goes out:", pid, str(e)[:300])
        return None
    finally:
        shutil.rmtree(comp, ignore_errors=True)


def keep_tracks():
    """Mode 'tracks': records one track in each upbeat style, kept for when ElevenLabs can't answer."""
    import numpy as np
    import agent_music
    TRACKS.mkdir(parents=True, exist_ok=True)
    for style in UPBEAT:
        x = agent_music.compose(style, 10.0, 44100, np, bpm=BPM)
        if x is None:
            print("no track for", style); continue
        pcm = (x / (np.max(np.abs(x)) or 1) * .89 * 32767).astype(np.int16).tobytes()
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "44100", "-ac", "1", "-i", "-", "-b:a", "192k", str(TRACKS / f"{style}.mp3")], input=pcm, check=True)
        print("kept", style)
