"""The year's press stories: true counts, the right weeks, the right sender, and nothing sent twice."""
import json
import unittest
from datetime import date, datetime, timezone
import press_campaign as C
import press_mentions as M
import press_outreach as PO


def m(i, was, now, t="driver", shops=2):
    return {"name": f"Brand D{i} Driver", "type": t, "minPrice": now, "retailers": {str(n): {} for n in range(shops)}, "history": [["2026-10-01", was], ["2027-01-20", now]]}


class Campaign(unittest.TestCase):
    def test_counts_are_true(self):
        ms = [m(i, 100.0, 80.0) for i in range(30)] + [m(i, 100.0, 100.0) for i in range(270)]
        s = C.winter(ms, date(2027, 2, 10))
        self.assertEqual(s["subject"], "Only 10 in every 100 golf clubs are cheaper than before winter")
        self.assertIn("30 of 300 models", s["lines"][0])

    def test_too_little_to_say(self):
        self.assertIsNone(C.winter([m(1, 100.0, 80.0)], date(2027, 2, 10)))

    def test_a_wild_fall_is_never_named(self):
        self.assertIsNone(C.top([(m(1, 300.0, 100.0), 300.0, 100.0)]))
        self.assertIsNone(C.top([(m(1, 300.0, 240.0, shops=1), 300.0, 240.0)]))

    def test_every_story_passes_the_editor(self):
        import agent_editor
        rows = "venue,place,court_type,peak_gbp_per_hour,off_peak_gbp_per_hour,note,source,read_on\n" + "\n".join(f"V{i},Town{i},,{20 + i}.00,{18 + i}.00,,u,2027-01-20" for i in range(30))
        ps = C.write(datetime(2027, 1, 2, tzinfo=timezone.utc), preview=True, courts_csv=rows)
        self.assertGreaterEqual(len(ps), 8)
        for p in ps:
            for k in ("subject", "body"):
                self.assertEqual(agent_editor.check_text(p[k], where=k), [], p["story"])
            self.assertNotRegex(p["body"], r"\. only ")

    def test_padel_goes_from_padel(self):
        self.assertEqual(PO.BRANDS["padel"][1], "hello@padelpriceai.com")
        self.assertFalse(PO.load(PO.OUTBOX, {}).get("padelOn"))

    def test_windows_never_overlap(self):
        w = sorted((a, b) for _, a, b, _, _ in C.GOLF)
        self.assertTrue(all(x[1] < y[0] for x, y in zip(w, w[1:])))

    def test_mentions(self):
        x = {"title": "Golf clubs get cheaper", "text": "according to GolfPrice AI figures", "link": "https://news.example/a"}
        self.assertTrue(M.about_us(x))
        self.assertFalse(M.about_us({**x, "text": "golf price guide with AI tips"}))
        self.assertFalse(M.about_us({**x, "link": "https://golfpriceai.com/x"}))


if __name__ == "__main__":
    unittest.main()
