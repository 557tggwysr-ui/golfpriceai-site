"""Shelf carousels: every queued one is complete, and never shows a product outside its budget. Run: python3 scripts/test_shelf.py"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import agent_content as A  # noqa: E402
import shelf_carousel as SC  # noqa: E402
from PIL import Image  # noqa: E402

A.fetch_image = lambda src: Image.new("RGB", (300, 300), (120, 120, 120))
QUEUE = [q for q in json.loads((ROOT / "data" / "content-queue.json").read_text(encoding="utf-8"))["posts"] if q.get("style") == "shelf" and q.get("status") == "queued"]


class Shelf(unittest.TestCase):
    def test_budgets(self):
        for q in QUEUE:
            used, got = set(), 0
            for i in q["shelf"]["items"]:
                x = A.shelf_pick(i, used)
                if x:
                    got += 1
                    self.assertLessEqual(x["price"], (i.get("gift") or i["model"])["max"], (q["pid"], x["name"]))
            self.assertGreaterEqual(got, 4, q["pid"])

    def test_words(self):
        for q in QUEUE:
            s = q["shelf"]
            self.assertIn(s["theme"], SC.THEMES)
            self.assertTrue(q["pid"].startswith(q["date"]))
            self.assertFalse(q["ig"].startswith("#Ad"), "the builder adds #Ad")
            for l in s["title"] + s["end"]:
                self.assertEqual(l.count("*") % 2, 0, l)


if __name__ == "__main__":
    unittest.main()
