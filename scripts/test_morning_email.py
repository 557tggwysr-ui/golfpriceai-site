"""The morning email: what it asks for, and what it leaves out. Run: python3 scripts/test_morning_email.py"""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import morning_email as M  # noqa: E402

BODY = '''### Thu 31 Dec
- [ ] **old** · 12:30 · Tips: "Old"
### Fri 1 Jan (today)
- [x] **a** · 19:30 · Sketch: "Ticked film"
- [ ] **b** · 12:30 · Price drop: "To tick"
- [ ] **c** · 19:30 · Meme: "Held one" · ⏸ **held by the Editor**
### Wed 6 Jan
- [ ] **d** · 19:30 · Hello, padel (hello post, 4 slides)
'''
T = date(2027, 1, 1)


class Morning(unittest.TestCase):
    def test_board(self):
        b = {p["id"]: p for p in M.board(BODY, T)}
        self.assertEqual(b["old"]["day"], date(2026, 12, 31))
        self.assertEqual((b["b"]["title"], b["b"]["ticked"], b["b"]["time"]), ("To tick", False, "12:30"))
        self.assertTrue(b["c"]["held"])
        self.assertEqual(b["d"]["title"], "Hello, padel")

    def test_email(self):
        prs = [{"title": "#1 Fine", "html_url": "u", "body": "x"}, {"title": "#2 Thing (hold for photos)", "html_url": "u", "body": ""},
               {"title": "#3 Part", "html_url": "u", "body": "**No need to merge this one: it's included in #1.**"}]
        sub, body = M.build(T, M.board(BODY, T), [], prs, "3462 pages, 0 error(s)", [], None, "")
        self.assertIn("3 things for you", sub)  # one tick, one merge, one TikTok
        self.assertIn("To tick", body)
        for no in ("#2 Thing", "#3 Part", "Held one", ">Fri 1 Jan, 12:30 · Old", "Worth a look", "Yesterday"):
            self.assertNotIn(no, body)

    def test_tracker(self):
        rows = [{"day": "2026-12-30", "shop": "1", "page": "x-driver", "comm": 10.0, "status": "approved"}, {"day": "2026-12-29", "shop": "1", "page": "x-driver", "comm": 99.0, "status": "declined"},
                {"day": "2026-11-20", "shop": "1", "page": "home", "comm": 4.0, "status": "pending"}]
        t = M.tracker(rows, {"1": ("Shop A", 9), "2": ("Shop B", 50)}, {"x-driver": "X Driver"}, T)
        for yes in ("£10.00</b> from 1 sale.", "£4.00 from 1", "X Driver", "Shop B", "1 sale was cancelled"):
            self.assertIn(yes, t)


if __name__ == "__main__":
    unittest.main()
