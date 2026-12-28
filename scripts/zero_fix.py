"""The Zero Fix (John, 21 Dec 2026): a weekly series of honest game-improvement tips, built in our own animated style
(inspired by the tip reels John shared, never copied). Every episode ends one of two ways: "no kit needed", or the
cheapest kit that helps at today's lowest UK price, linked to its price page.

EP1, "A hard truth about expensive golf balls": two holes seen from above, the same slice with a spinny tour ball
and a soft distance ball. The tour ball curves out of bounds, the distance ball stays in play, then today's real
prices for both. Prices always come from data/models.json on the day it's made.

    import zero_fix as ZF
    ZF.build_ball("2027-01-07-zfix", 1)
"""
import html
import json
import shutil
import subprocess
from pathlib import Path

import hf_render

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "video" / "templates" / "zero-fix-ball"
FONTS = ROOT / "assets" / "fonts"
BPM = 112
HI_SLUG, LO_SLUG = "titleist-pro-v1-golf-balls", "callaway-supersoft-golf-balls"


def money(v):
    v = round(float(v), 2)
    return f"£{v:,.0f}" if v == int(v) else f"£{v:,.2f}"


THEME = ROOT / "assets" / "social" / "audio" / "zero-fix-theme.wav"


def theme_music(wav, secs):
    """The Zero Fix's own theme tune, the same every episode (John, 21 Dec 2026: the series sticks with one, as the
    Fourball does with its theme). Composed once with ElevenLabs ("zerofix" style), kept in the repo, then trimmed
    or looped to each episode. Without it (no key yet) the synth band plays bossa, which no other series uses."""
    import numpy as np
    import wave as W
    SR = 44100
    x = None
    if THEME.exists():
        with W.open(str(THEME)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767
    else:
        try:
            import agent_music
            x = agent_music.compose("zerofix", 40, SR, np, bpm=BPM)
            if x is not None:
                THEME.parent.mkdir(parents=True, exist_ok=True)
                y = x / (np.max(np.abs(x)) or 1) * 0.89
                with W.open(str(THEME), "w") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
                    w.writeframes((y * 32767).astype(np.int16).tobytes())
                print("zero fix: theme tune composed and kept at", THEME.relative_to(ROOT))
        except Exception as e:
            print("zero fix: theme tune skipped:", e)
    if x is None:
        import agent_audio as A
        A.soundtrack("hook", {"music": "bossa"}, secs, wav, seed="zero-fix")
        return
    n = int(secs * SR)
    while len(x) < n:
        x = np.concatenate([x, x])
    x = x[:n] / (np.max(np.abs(x[:n])) or 1) * 0.89
    with W.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def models():
    ms = json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]
    return {m["slug"]: m for m in ms}


def build_ball(pid, ep=1, out_dir=None, music=True, style="funk"):
    """Renders social-videos/<pid>.mp4 and its cover. Returns the facts it used."""
    ms = models()
    hi, lo = ms[HI_SLUG], ms[LO_SLUG]
    ph, pl = float(hi["minPrice"]), float(lo["minPrice"])
    out = Path(out_dir or ROOT / "social-videos") / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    b0, s = 0.45, 60 / BPM
    if music:
        theme_music(wav, 19.0)
        try:
            import guess_film
            b0, s = guess_film.beat_grid(wav, BPM)
        except Exception as e:
            print("zero fix: beat grid skipped:", e)
    while b0 > s:
        b0 -= s
    dur = round(b0 + s * 26, 2)
    comp = ROOT / "video" / "compositions" / pid
    if comp.exists():
        shutil.rmtree(comp)
    shutil.copytree(TEMPLATE, comp)
    for f in ("LuckiestGuy-Regular.ttf", "Poppins-Bold.ttf", "Inter-SemiBold.otf"):
        shutil.copy(FONTS / f, comp / f)
    shutil.copy(ROOT / "assets" / "social" / "library" / "zf-hole.jpg", comp / "zf-hole.jpg")
    ball = ('<svg width="140" height="140" viewBox="0 0 140 140"><ellipse cx="70" cy="128" rx="44" ry="8" fill="#0b2e1f" opacity=".14"/>'
            '<circle cx="70" cy="64" r="58" fill="url(#ballg)"/><circle cx="70" cy="64" r="58" fill="url(#dimples)"/></svg>')
    # John's hole (assets/social/library/zf-hole.jpg at 1080x1920): tee about (541, 1600), the fairway's right
    # edge about x 665, the trees 710-860 and the out-of-bounds stakes at x 903
    fills = {"{{DUR}}": f"{dur}", "{{B0}}": f"{b0:.4f}", "{{S}}": f"{s:.4f}", "{{EP}}": str(ep),
             "{{HI}}": money(ph), "{{LO}}": money(pl), "{{SAVE}}": money(ph - pl),
             "{{HI_NAME}}": html.escape(hi["name"].replace(" Golf Balls", "")), "{{LO_NAME}}": html.escape(lo["name"].replace(" Golf Balls", "")),
             "{{BALL_HI}}": ball, "{{BALL_LO}}": ball,
             "{{PATH_HI}}": "M541,1590 C543,1260 650,1010 940,770", "{{PATH_LO}}": "M541,1590 C543,1300 588,1080 636,930",
             "{{SA_X}}": "440", "{{SA_Y}}": "660", "{{SB_X}}": "390", "{{SB_Y}}": "975"}
    page = (comp / "index.html").read_text(encoding="utf-8")
    for k, v in fills.items():
        page = page.replace(k, v)
    (comp / "index.html").write_text(page, encoding="utf-8")
    silent = out.with_name(out.stem + ".silent.mp4")
    hf_render.render(comp, silent, quality="looks")
    if music and wav.exists():
        try:
            import agent_audio as A
            import price_is_wrong as PW
            at = lambda n: b0 + s * n
            PW.mix_sfx(wav, [(at(3), A.thwack(True)), (at(7), A.thwack(True)), (at(10), A.rimshot()),
                             (at(11), A.chime()), (at(12), A.tock()), (at(15), A.tada())])
        except Exception as e:
            print("zero fix: sound effects skipped:", e)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=out:st={dur - 0.8:.2f}:d=0.8,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
        wav.unlink(missing_ok=True)
    else:
        silent.replace(out)
    thumb = ROOT / "social" / "thumbs" / f"{pid}.jpg"
    thumb.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{b0 + s * 3.5:.2f}", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(thumb)], check=True)
    shutil.rmtree(comp, ignore_errors=True)
    print(f"zero fix: EP{ep} {hi['name']} {money(ph)} v {lo['name']} {money(pl)}; {dur}s")
    return {"hi": hi["slug"], "lo": lo["slug"], "hiPrice": ph, "loPrice": pl, "dur": dur}


if __name__ == "__main__":
    import sys
    print(build_ball(sys.argv[1] if len(sys.argv) > 1 else "zero-fix-ep1"))


SWAY_TEMPLATE = ROOT / "video" / "templates" / "zero-fix-sway"


def build_sway(pid, ep=2, out_dir=None, music=True, style="lofi"):
    """EP2, "Sway or turn?": John's golfer at address, swaying, turning and in his finish, then the free drill (a chair
    just outside the right hip). No kit, so no prices. Renders social-videos/<pid>.mp4 and its cover."""
    out = Path(out_dir or ROOT / "social-videos") / f"{pid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    b0, s = 0.45, 60 / BPM
    if music:
        theme_music(wav, 22.0)
        try:
            import guess_film
            b0, s = guess_film.beat_grid(wav, BPM)
        except Exception as e:
            print("zero fix: beat grid skipped:", e)
    while b0 > s:
        b0 -= s
    dur = round(b0 + s * 31, 2)
    comp = ROOT / "video" / "compositions" / pid
    if comp.exists():
        shutil.rmtree(comp)
    shutil.copytree(SWAY_TEMPLATE, comp)
    for f in ("LuckiestGuy-Regular.ttf", "Poppins-Bold.ttf", "Inter-SemiBold.otf"):
        shutil.copy(FONTS / f, comp / f)
    lib = ROOT / "assets" / "social" / "library"
    for f in ("zf-hole", "zf-golfer-address", "zf-golfer-sway", "zf-golfer-turn", "zf-golfer-finish"):
        shutil.copy(lib / f"{f}.jpg", comp / f"{f}.jpg")
    # where his head is in John's pictures (1080x1920): at address, and at the top of the sway
    hx, hy, sx, sy = 522, 232, 344, 345
    q = 400  # the hook shows the sway 400px lower, so the ring and his head sit below the title
    fills = {"{{DUR}}": f"{dur}", "{{B0}}": f"{b0:.4f}", "{{S}}": f"{s:.4f}", "{{EP}}": str(ep),
             "{{HX}}": str(hx), "{{HY}}": str(hy), "{{SX}}": str(sx + 60), "{{SY}}": str(sy - 25),
             "{{QHY}}": str(hy + q), "{{QSY}}": str(sy - 25 + q), "{{SHX}}": str(sx), "{{QSHY}}": str(sy + q),
             "{{HIPX}}": "548", "{{HIPX2}}": "448", "{{HIPY}}": "790",
             "{{AX1}}": "150", "{{AX2}}": "660", "{{AY}}": "540"}
    page = (comp / "index.html").read_text(encoding="utf-8")
    for k, v in fills.items():
        page = page.replace(k, v)
    (comp / "index.html").write_text(page, encoding="utf-8")
    silent = out.with_name(out.stem + ".silent.mp4")
    hf_render.render(comp, silent, quality="looks")
    if music and wav.exists():
        try:
            import agent_audio as A
            import price_is_wrong as PW
            at = lambda n: b0 + s * n
            PW.mix_sfx(wav, [(at(2), A.rimshot()), (at(5), A.thwack(True)), (at(6), A.chime()), (at(10), A.thwack(True)),
                             (at(14), A.chime()), (at(19), A.tock()), (at(25), A.tada())])
        except Exception as e:
            print("zero fix: sound effects skipped:", e)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=out:st={dur - 0.8:.2f}:d=0.8,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        silent.unlink()
        wav.unlink(missing_ok=True)
    else:
        silent.replace(out)
    thumb = ROOT / "social" / "thumbs" / f"{pid}.jpg"
    thumb.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{b0 + s * 3.5:.2f}", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(thumb)], check=True)
    shutil.rmtree(comp, ignore_errors=True)
    print(f"zero fix: EP{ep} sway or turn; {dur}s")
    return {"dur": dur}
