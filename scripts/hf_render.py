"""Render a HyperFrames composition to MP4 (the video toolkit upgrade, 19 Dec 2026).

HyperFrames (heygen-com/hyperframes, Apache-2.0) turns an HTML page with seekable GSAP animations into a
frame-exact video in headless Chrome. It and GSAP are pinned in video/hyperframes/package.json (package-lock.json
holds the exact tree), installed with `npm ci` the first time, and always run with telemetry off. No keys or
secrets are passed to it.

A composition is a folder with an index.html (see video/hyperframes/README.md). The pinned GSAP is copied in next
to it, so renders never fetch anything from the web.

    from hf_render import render
    render("video/compositions/guess-arcade", "social-videos/2027-01-02-sat.mp4")
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HF = ROOT / "video" / "hyperframes"
ENV = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}
for k in [k for k in ENV if k.endswith(("_TOKEN", "_KEY", "_SECRET", "_JSON"))]:
    ENV.pop(k)  # nothing secret reaches the renderer


def ensure():
    if not (HF / "node_modules" / ".bin" / "hyperframes").exists():
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund", "--quiet"], cwd=HF, env=ENV, check=True)
    return HF / "node_modules" / ".bin" / "hyperframes"


def render(comp, out, quality="looks", fps=30, check=True):
    """comp: the composition folder; out: the MP4 to write. Runs `hyperframes check` first unless check=False."""
    cli = ensure()
    comp, out = Path(comp).resolve(), Path(out).resolve()
    shutil.copy(HF / "node_modules" / "gsap" / "dist" / "gsap.min.js", comp / "gsap.min.js")
    if check:
        r = subprocess.run([str(cli), "check"], cwd=comp, env=ENV, capture_output=True, text=True)
        print(r.stdout[-1500:], r.stderr[-800:])
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(cli), "render", "-o", str(out), "--quality", quality, "--fps", str(fps), "--workers", "2"],
                   cwd=comp, env=ENV, check=True)
    return out


if __name__ == "__main__":
    print(render(sys.argv[1], sys.argv[2]))
