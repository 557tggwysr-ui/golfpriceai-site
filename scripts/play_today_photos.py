"""Local copies of today's product photos for the Daily Clubhouse (5 Dec 2026).

/play/today/ shows one product photo each for Par Price and Read the Green.
Loading those straight from the retailer's own image server was unreliable
in browsers (John saw the Click Golf and Scottsdale ones fail to appear), and
Scottsdale's server refuses some visits outright. So the 6-hourly build saves
a small copy of each photo on our own site and the page shows that instead.

For each game we try today's products in order and keep the first photo
that downloads and opens. Nothing is downloaded again until the game's
products change. If every download fails, the page falls back to the
retailer's own address, as before.

Writes play/today/photos/<game>.jpg and play/today/photos.json
  {"pp": {"date": "...", "src": "<retailer address>", "file": "/play/today/photos/pp.jpg",
          "name": "...", "type": "...", "unit": "...", "i": 0}, "rtg": {...}}
"""
import io
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "play" / "today" / "photos"
INDEX = ROOT / "play" / "today" / "photos.json"
GAMES = {
    "pp": ROOT / "data" / "par-price" / "today.json",
    "rtg": ROOT / "data" / "lab" / "read-the-green.json",
}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
SIZE = 480


def _download(url):
    """The photo as JPEG bytes on white, at most SIZE px, or None."""
    from PIL import Image
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        # Ask for formats Pillow opens (Shopify would otherwise send AVIF).
        "Accept": "image/jpeg,image/png,image/webp;q=0.9,image/*;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(6_000_000)
    img = Image.open(io.BytesIO(data))
    img.load()
    img = img.convert("RGBA")
    img.thumbnail((SIZE, SIZE))
    bg = Image.new("RGB", img.size, (255, 255, 255))
    bg.paste(img, mask=img.split()[3])
    out = io.BytesIO()
    bg.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return out.getvalue()


def build():
    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        index = {}
    changed = False
    for game, path in GAMES.items():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        items = [it for it in (data.get("items") or []) if it.get("image")]
        if not items:
            continue
        cur = index.get(game) or {}
        if cur.get("date") == data.get("date") and cur.get("src") in [it["image"] for it in items]:
            continue  # already saved for today's round
        for i, it in enumerate(items):
            try:
                jpg = _download(it["image"])
            except Exception as e:  # one bad photo never stops the build
                print(f"Clubhouse photo {game} #{i} skipped: {str(e)[:80]}")
                continue
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            (OUT_DIR / f"{game}.jpg").write_bytes(jpg)
            index[game] = {"date": data.get("date"), "src": it["image"], "file": f"/play/today/photos/{game}.jpg",
                           "name": it.get("name"), "type": it.get("type"), "unit": it.get("unit"), "i": i}
            changed = True
            print(f"Clubhouse photo {game}: saved #{i} ({len(jpg) // 1024} KB)")
            break
    if changed:
        INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return []  # photos aren't pages: nothing to announce to search engines


if __name__ == "__main__":
    build()
