"""A carousel's moving slide 1 (John, 19-20 Dec 2026): the photo-glass hook as a short film at Instagram's 4:5
carousel size (1080x1350), cut on the beat of its own original music, made with HyperFrames
(video/templates/carousel-hook-glass). Instagram's API can't add its music library to a carousel, so the
film carries our own track; the other slides stay still.

    from carousel_hook_film import build
    build("2027-01-01-res", bg, ["6 GOLF RESOLUTIONS", "FOR 2027.", "PRICED."], "NEW YEAR, NEW GAME", "Swipe for yours", [png, png, png])
"""
import html
import shutil
import subprocess
import wave
from pathlib import Path

import hf_render

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "video" / "templates" / "carousel-hook-glass"
FONTS = ROOT / "assets" / "fonts"
SR = 44100
BPM = 112


def make_music(wav, secs, style):
    import numpy as np
    track = None
    try:
        import agent_music
        track = agent_music.compose(style, secs, SR, np, bpm=BPM)
    except Exception as e:
        print("hook film: ElevenLabs skipped:", e)
    if track is None:
        import agent_audio as A
        A.soundtrack("hook", {"music": "clubhouse"}, secs, wav, seed="carousel-hook")
        return
    x = track[: int(secs * SR)]
    x = x / (np.max(np.abs(x)) or 1) * 0.89
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def build(name, bg, title, kicker, sub, products, style="newyear", music=True, out_dir=None):
    """Writes social-videos/<name>.mp4 (it goes to the week's release with the other videos). title: three lines,
    the last in gold. products: up to three cut-out PNG paths (missing ones are left out)."""
    from PIL import Image
    out = Path(out_dir or ROOT / "social-videos") / f"{name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    b0, s = 0.45, 60 / BPM
    if music:
        make_music(wav, 9.0, style)
        try:
            import guess_film
            b0, s = guess_film.beat_grid(wav, BPM)
        except Exception as e:
            print("hook film: beat grid skipped:", e)
    while b0 > s:  # start on the first beat that leaves room for the panel to arrive
        b0 -= s
    b0 = max(b0, s * 0.6)
    dur = round(min(b0 + s * 11, 8.0), 2)  # 5-8 s: hook, three products, the swipe nudge
    comp = ROOT / "video" / "compositions" / name
    if comp.exists():
        shutil.rmtree(comp)
    shutil.copytree(TEMPLATE, comp)
    for f in ("Anton-Regular.ttf", "Poppins-Bold.ttf", "Inter-SemiBold.otf"):
        shutil.copy(FONTS / f, comp / f)
    Image.open(bg).convert("RGB").save(comp / "bg.jpg", quality=92)
    for k in range(3):
        p = products[k] if k < len(products) and products[k] else None
        (Image.open(p).convert("RGBA") if p else Image.new("RGBA", (10, 10), (0, 0, 0, 0))).save(comp / f"p{k + 1}.png")
    import numpy as np
    rng = np.random.default_rng(7)
    Image.fromarray((128 + rng.normal(0, 46, (512, 512))).clip(0, 255).astype("uint8"), "L").convert("RGB").save(comp / "grain.png")
    t = list(title) + ["", "", ""]
    page = (comp / "index.html").read_text(encoding="utf-8")
    for k, v in {"{{DUR}}": f"{dur}", "{{B0}}": f"{b0:.4f}", "{{S}}": f"{s:.4f}", "{{KICKER}}": html.escape(kicker),
                 "{{L1}}": html.escape(t[0]), "{{L2}}": html.escape(t[1]), "{{L3}}": html.escape(t[2]), "{{SUB}}": html.escape(sub)}.items():
        page = page.replace(k, v)
    missing = [k + 1 for k in range(3) if not (k < len(products) and products[k])]
    if missing:  # no empty white cards
        page = page.replace("</head>", "<style>" + "".join(f"#p{k}{{display:none}}" for k in missing) + "</style></head>")
    (comp / "index.html").write_text(page, encoding="utf-8")
    silent = out.with_name(out.stem + ".silent.mp4")
    hf_render.render(comp, silent, quality="looks")
    if music and wav.exists():
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=out:st={dur - 0.6:.2f}:d=0.6,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
        wav.unlink(missing_ok=True)
    else:
        silent.replace(out)
    shutil.rmtree(comp, ignore_errors=True)
    print("hook film:", out.name, f"{dur}s", f"{60 / s:.1f} BPM")
    return out
