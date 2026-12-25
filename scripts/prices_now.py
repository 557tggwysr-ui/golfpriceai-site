"""data/prices-now.json: today's lowest new price for every model with a page, for "Since you looked" (js/since.js)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(today):
    ms = json.loads((ROOT / "data" / "models.json").read_text(encoding="utf-8"))["models"]
    p = {m["slug"]: m["minPrice"] for m in ms if m.get("minPrice") and (ROOT / "prices" / m["slug"]).is_dir()}
    (ROOT / "data" / "prices-now.json").write_text(json.dumps({"d": today, "p": p}, separators=(",", ":")) + "\n", encoding="utf-8")
    return len(p)
