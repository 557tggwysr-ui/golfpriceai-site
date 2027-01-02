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

    def test_reports_and_padel_come_along(self):
        import json
        note = "<pre>" + json.dumps({"pulls": [{"title": "#30 Padel thing", "html_url": "u", "body": ""}, {"title": "#27 Shops (hold: your decision)", "html_url": "u", "body": ""}], "issues": [{"title": "Backup needs a look"}]}).replace("&", "&amp;") + "</pre>"
        w = [(1, "GolfPrice AI · search report", "<html><body><p>Up a bit</p></body></html>"), (2, M.PADEL_NOTE, note)]
        _, body = M.build(T, [], [], [], "", [], None, "", w, ["Golf Instagram login runs out on 9 January (8 days)."])
        for yes in ("#30 Padel thing", "Backup needs a look (padel)", "Search report", "Up a bit", "runs out on 9 January"):
            self.assertIn(yes, body)
        for no in ("#27 Shops", "private repo", "<html><body><p>Up"):
            self.assertNotIn(no, body)

    def test_which_emails_wait(self):
        import agent_common as A
        for s in ("GolfPrice AI · performance report", "GolfPrice AI · revenue guardian", "Search watch: weekly picture", "Press pitches: 2 sent, 0 held"):
            self.assertTrue(A.CAN_WAIT.search(s), s)
        for s in ("GolfPrice AI · revenue guardian · needs a look", "GolfPrice AI · sudden drop: needs a look today", "GolfPrice AI · Instagram token needs renewing", "GolfPrice AI · watchdog: 2 new problem(s)",
                  "Press stories going out from Tuesday 9 February: 4", "Press pitches: 1 sent, 1 held", "Fri 1 Jan: 4 things for you", "Press emails have stopped themselves", "PadelPrice AI · tonight's post needs your tick: Hello"):
            self.assertFalse(A.CAN_WAIT.search(s), s)

    def test_a_report_is_never_lost(self):
        from unittest import mock
        import agent_common as A
        import alerts
        sent = []

        def brevo(key, method, path, body=None):
            sent.append(path)
            return (500 if "templates" in path else 201), {}
        with mock.patch.object(alerts, "brevo", brevo), mock.patch.dict("os.environ", {"BREVO_API_KEY": "k"}):
            self.assertTrue(A.email_owner("GolfPrice AI · search report", "x"))
        self.assertEqual(sent, ["/smtp/templates", "/smtp/email"])

    def test_dates(self):
        from unittest import mock
        import key_dates as K
        with mock.patch.object(K, "dates", lambda t: [("Golf Instagram login", date(2027, 1, 10), ""), ("Cloudflare key", None, ""), ("golfpriceai.com", date(2027, 3, 30), ""), ("Padel Instagram login", date(2027, 6, 1), "has stopped working")]):
            w = K.warnings(T)
        self.assertEqual(len(w), 2)
        self.assertIn("10 January (9 days)", w[0])


if __name__ == "__main__":
    unittest.main()
