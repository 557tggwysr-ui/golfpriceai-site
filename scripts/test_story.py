"""The brand story ignores prices that have never moved and brands only one shop sells."""
import unittest

import agent_story as A


def club(brand, prices, shops=2):
    return {"brand": brand, "group": "club", "retailers": ["s"] * shops,
            "history": [["2026-09-01", prices[0]], ["2026-12-01", prices[-1]]]}


class BrandStory(unittest.TestCase):
    def test_flat_and_one_shop_prices_are_not_news(self):
        mods = [club("Flat", (20, 20)) for _ in range(30)] + [club("Solo", (20, 10), 1) for _ in range(30)]
        for b in ("Ping", "Cobra", "Mizuno"):
            mods += [club(b, (100, 80)) for _ in range(20)] + [club(b, (80, 100)) for _ in range(10)]
        s = A.story_brand(mods)
        self.assertNotIn("Solo", str(s))
        self.assertFalse(s["headline"].startswith("Flat"))
        self.assertIn(("Flat", 0), s["chart"])


if __name__ == "__main__":
    unittest.main()
