# HyperFrames for the social films

Added 19 Dec 2026, when John approved the video toolkit upgrade. HyperFrames is the main engine for new film
templates. The Python films (scripts/*_film.py) keep working alongside it.

- **What it is:** [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0) renders an HTML page
  with seekable GSAP animations to a frame-exact MP4 in headless Chrome.
- **Pinned:** `hyperframes` 0.10.49 and `gsap` 3.15.0 in package.json, with the exact tree in package-lock.json.
  Update only on purpose, in its own PR.
- **Private:** `scripts/hf_render.py` always runs it with `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1`, and
  strips any token, key or secret from its environment. GSAP is copied in locally, so a render fetches nothing.
- **Compositions** live in `video/compositions/<name>/index.html`: a 1080x1920 root with `data-composition-id`,
  `data-duration` and clips with `data-start` and `data-duration`. One paused GSAP timeline is registered as
  `window.__timelines["main"]`. Run `npx hyperframes docs compositions` here for the reference.
- **House rules still apply** (.github/EDITOR.md): it must move, show the product big, keep words centred in their
  shapes, put the branding on the last scene, and vary the music and look week to week.
