import unittest
from datetime import date

import calendar_feed as C


class T(unittest.TestCase):
    def test_feed(self):
        golf = [{"id": "a", "date": "2027-01-05", "headline": "Assemble, the fourball; now", "times": {"Instagram": "12:30 (posts itself)", "TikTok": "19:00"}},
                {"id": "b", "date": "2027-01-05", "skipped": "x"}, {"id": "old", "date": "2026-12-01"}, {"id": "s", "date": "2027-07-05", "slot": "19:30"}]
        t = C.feed(golf, [{"id": "p", "date": "2027-01-03", "time": "19:30", "title": "Hello " + "é" * 60}], [{"date": "2027-01-04", "time": "08:00", "title": "Merge", "every": "day"}], date(2027, 1, 2))
        self.assertEqual(t.count("BEGIN:VEVENT"), 4)
        self.assertIn("SUMMARY:⛳ Assemble\\, the fourball\\; now", t)
        self.assertIn("DTSTART:20270105T123000Z", t)
        self.assertIn("DTSTART:20270705T183000Z", t)            # summer time
        self.assertIn("DTSTART;TZID=Europe/London:20270104T080000", t)
        self.assertTrue(all(len(x.encode()) <= 75 for x in t.split("\r\n")))

    def test_the_real_one_builds(self):
        import json
        load = lambda p: json.loads((C.ROOT / p).read_text(encoding="utf-8"))
        t = C.feed(load("data/agents/content-plan.json")["posts"], load("data/padel-posts.json")["posts"], load("data/john-dates.json")["jobs"], date(2027, 1, 2))
        uids = [x for x in t.split("\r\n") if x.startswith("UID:")]
        self.assertGreater(len(uids), 20)
        self.assertEqual(len(uids), len(set(uids)))


if __name__ == "__main__":
    unittest.main()
