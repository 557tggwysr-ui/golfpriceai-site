"""'The Team' hero film, the clip half (John, 11 Dec 2026). Turns each feature's tall screenshot from
scripts/social_team_film_rec.mjs into a smooth 1080x1920 clip: a slow eased pan down the real page with a
gentle push in, so OpenMontage gets real footage to cut on the beat (no fake screens).

    python scripts/social_team_film.py <rec-folder> <out-folder> [seconds]

Writes <out>/hero-<name>.mp4 (30 fps, no sound) and <out>/hero-<name>.jpg (its middle frame).
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

W, H, FPS = 1080, 1920, 30
HEROES = ["tracker", "historian", "truth", "watcher", "scout", "captain"]


def ease(t):
    return t * t * (3 - 2 * t)


def clip(png, mp4, secs):
    src = Image.open(png).convert("RGB")
    if src.width != W:
        src = src.resize((W, round(src.height * W / src.width)), Image.LANCZOS)
    if src.height < H:  # short sections sit in the middle of a dark frame
        bg = Image.new("RGB", (W, H), (12, 26, 18))
        bg.paste(src, (0, (H - src.height) // 2))
        src = bg
    travel = src.height - H
    n = int(secs * FPS)
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    mid = None
    for i in range(n):
        t = ease(i / max(1, n - 1))
        z = 1.0 + 0.06 * t  # a gentle push in
        cw, ch = W / z, H / z
        y = travel * t + (H - ch) / 2
        x = (W - cw) / 2
        fr = src.crop((round(x), round(y), round(x + cw), round(y + ch))).resize((W, H), Image.BILINEAR)
        proc.stdin.write(fr.tobytes())
        if i == n // 2:
            mid = fr
    proc.stdin.close()
    proc.wait()
    if mid:
        mid.save(mp4.with_suffix(".jpg"), quality=88)


def main():
    rec, out = Path(sys.argv[1]), Path(sys.argv[2])
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for h in HEROES:
        png = rec / f"{h}.png"
        if not png.exists():
            print("no recording for", h)
            continue
        clip(png, out / f"hero-{h}.mp4", secs)
        made.append(h)
    (out / "made.json").write_text(json.dumps(made))
    print("clips:", made)


if __name__ == "__main__":
    main()
