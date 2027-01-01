"""Putter heads go to their own model, and only when it's certain. Run: python3 scripts/test_putter_heads.py"""
import json
import unittest
from pathlib import Path

import models as X

DAY = "2027-01-01"


def L(shop, name, price, **k):
    return {"id": f"{shop}-{name}"[:90], "name": name, "brand": name.split()[0], "category": "putter", "source": f"awin-{shop}", "salePrice": price, "retailPrice": price, "inStock": True, **k}


def build(ps):
    return {m["slug"]: m for m in X.build_models(ps, {"products": {}}, DAY)[0]}


class Heads(unittest.TestCase):
    def test_a_head_joins_its_model(self):
        r = build([L("a", 'Cobra MIM Putter - Blazer SB Right Hand / 34" / SuperStroke', 219.0), L("b", "Cobra MIM Blazer SB Golf Putter", 229.0)])
        self.assertEqual(list(r), ["cobra-mim-blazer-sb-putter"])
        self.assertEqual((r["cobra-mim-blazer-sb-putter"]["minPrice"], len(r["cobra-mim-blazer-sb-putter"]["retailers"])), (219.0, 2))

    def test_double_bend_is_db(self):
        self.assertEqual(len(build([L("a", 'TaylorMade Spider Tour X Putter - Double Bend Right Hand / 34"', 299.0), L("b", "TaylorMade Spider Tour X DB Golf Putter", 299.0)])), 1)

    def test_a_head_nobody_else_sells_stays(self):
        r = build([L("a", 'Cobra MIM Putter - Nova SB Right Hand / 34"', 219.0), L("b", "Cobra MIM Blazer SB Golf Putter", 229.0)])
        self.assertIn("cobra-mim-putter", r)

    def test_a_longer_version_is_never_joined(self):
        r = build([L("a", 'Odyssey Ai-Dual Putter - Jailbird 1/2 Ball Cruiser Right Hand / 38"', 179.0), L("b", "Odyssey Ai-Dual Jailbird 1/2 Ball Golf Putter", 249.0)])
        self.assertEqual(len(r), 2)

    def test_not_to_a_sold_out_one(self):
        self.assertIn("cobra-mim-putter", build([L("a", 'Cobra MIM Putter - Nova SB Right Hand / 34"', 219.0), L("b", "Cobra MIM Nova SB Golf Putter", 229.0, inStock=False)]))

    def test_joins_lead_somewhere(self):
        d = json.loads((Path(__file__).resolve().parent.parent / "data" / "model-aliases.json").read_text(encoding="utf-8"))
        for a, b in d["merge"].items():
            self.assertNotEqual(a, b)
            self.assertNotIn(b, d["merge"], f"{a} joins a page that itself moves")


if __name__ == "__main__":
    unittest.main()
