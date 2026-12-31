"""Padel posts show on the content pack page, marked PADEL, and never reach the golf posting plan."""
import json
import unittest
from datetime import date

import padel_pack as P


class PadelPack(unittest.TestCase):
    def test_every_file_is_there(self):
        for p in P.posts():
            date.fromisoformat(p["date"])
            if p.get("waiting"):
                continue
            self.assertTrue(p["caption"].strip(), p["id"])
            self.assertLessEqual(p["caption"].count("#"), 5, p["id"])
            for u in ([p["video"], p["cover"]] if p.get("video") else p["slides"]) + [p[k] for k in ("slideVideo", "tiktok", "tiktokCover") if p.get(k)]:
                self.assertTrue((P.FILE.parent.parent / u.lstrip("/")).exists(), u)

    def test_never_in_the_golf_plan(self):
        plan = json.loads((P.FILE.parent / "agents" / "content-plan.json").read_text(encoding="utf-8"))
        ids = {p["id"] for p in P.posts()}
        self.assertFalse(ids & {p["id"] for p in plan["posts"]})
        self.assertNotIn("padel-", json.dumps([p["id"] for p in plan["posts"]]))

    def test_marked_and_old_ones_go(self):
        first = P.posts()[0]
        html = P.cards(date.fromisoformat(first["date"]))
        self.assertEqual(html.count('class="post padel"'), html.count('<span class="pd-badge">PADEL</span>'))
        self.assertIn("not the golf ones", html)
        self.assertIn("PADEL", "".join(P.rows(first["date"])))
        self.assertEqual(P.cards(date(2030, 1, 1)), "")


if __name__ == "__main__":
    unittest.main()
