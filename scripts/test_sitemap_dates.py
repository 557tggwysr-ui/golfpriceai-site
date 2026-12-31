"""A page is only "new" when a price or a shop changes, not when a size sells out or the day counter ticks."""
import copy
import json
import unittest

from price_pages import _facts_only

PAGE = {"name": "A driver", "checked": "2026-12-28", "changed": "2026-12-20", "lowestNewPrice": 199.0,
        "retailers": [{"name": "Shop one", "from": 199.0, "options": 8}, {"name": "Shop two", "from": 219.0, "options": 3}],
        "history": {"daysTracked": 123, "low": 199.0, "high": 249.0, "average": 231.5,
                    "series": [["2026-08-28", 249.0], ["2026-12-20", 199.0], ["2026-12-28", 199.0]]},
        "verdict": {"label": "good", "summary": "Steady for 8 days"}}


class SitemapDates(unittest.TestCase):
    def same(self, change):
        p = copy.deepcopy(PAGE)
        change(p)
        return _facts_only(json.dumps(PAGE)) == _facts_only(json.dumps(p))

    def test_ticking_counters_are_not_news(self):
        def tick(p):
            p["checked"] = "2026-12-29"
            p["retailers"][0]["options"] = 4
            p["history"].update(daysTracked=124, average=231.2)
            p["history"]["series"][-1][0] = "2026-12-29"
            p["verdict"]["summary"] = "Steady for 9 days"
        self.assertTrue(self.same(tick))

    def test_real_changes_are_news(self):
        self.assertFalse(self.same(lambda p: p["retailers"][1].update({"from": 209.0})))
        self.assertFalse(self.same(lambda p: p["retailers"].pop()))
        self.assertFalse(self.same(lambda p: p.update(lowestNewPrice=189.0)))


if __name__ == "__main__":
    unittest.main()
