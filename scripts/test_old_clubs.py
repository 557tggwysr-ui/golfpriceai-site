import unittest

import old_clubs as O


def rec(n, t, c, last="2027-01-01", **k):
    return {"n": n, "t": t, "last": last, "snap": {"count": c, "min": 50.0, "median": 60.0, "max": 90.0, **k}}


class T(unittest.TestCase):
    def test_rows(self):
        used = {"a": rec("A Driver", "driver", 3), "one": rec("One Driver", "driver", 1), "old": rec("Old", "driver", 5, last="2026-12-01"), "bag": rec("Bag", "bag", 5)}
        models = [{"slug": "n", "name": "New Irons", "type": "irons", "used": {"count": 2, "min": 1, "median": 2, "max": 3}}, {"slug": "x", "name": "X", "type": "irons"}]
        self.assertEqual([r[0] for r in O.rows(models, used)], ["A Driver", "New Irons"])

    def test_says_it_is_a_ceiling_and_stays_hidden(self):
        h = O.page([["A Driver", "driver", 50.0, 60.0, 90.0, 3, "/prices/used/a/"]] * 6)
        self.assertIn("You’ll be offered less than that", h)
        self.assertEqual("noindex" in h, not O.OPEN_TO_SEARCH)
        self.assertNotIn("£60.0<", h)

    def test_the_refresh_saves_this_page(self):
        from pathlib import Path
        y = (Path(__file__).resolve().parent.parent / ".github/workflows/update-deals.yml").read_text(encoding="utf-8")
        line = next(x for x in y.splitlines() if x.strip().startswith("git add -A index.html"))
        self.assertIn(O.HOME, line.split())


if __name__ == "__main__":
    unittest.main()
