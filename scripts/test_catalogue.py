"""data/products.json must read back exactly as it was saved, in either form."""
import json
import tempfile
import unittest
from pathlib import Path

import catalogue as c


def listing(i, **kw):
    p = {"id": f"p{i}", "name": f"Club {i} – “blue”", "salePrice": 100.0 + i, "inStock": True,
         "priceInsight": {"status": "typical", "historicalLow": 100.0 + i, "historicalHigh": 100.0 + i, "daysTracked": 90, "avgDaysBetweenChanges": None},
         "stockInsight": {"currentlyInStock": True, "sellsOutFast": False, "lastChange": None}}
    p.update(kw)
    return p


class Catalogue(unittest.TestCase):
    def setUp(self):
        ps = [listing(i) for i in range(50)]
        ps[3]["priceInsight"].update(historicalLow=80, status="lowest_tracked")      # 80, not 80.0
        ps[4]["stockInsight"]["currentlyInStock"] = False                              # disagrees with inStock
        ps[5].pop("priceInsight")                                                       # a listing without notes
        ps[6]["priceInsight"] = {"daysTracked": 1, "status": "new"}                    # another shape
        ps[7]["priceInsight"]["status"] = None
        ps[8].pop("inStock")
        ps[9]["priceInsight"] = None
        self.cat = {"lastUpdated": "x", "products": ps, "trending": [1]}

    def test_short_form_reads_back_exactly(self):
        full = c._j(self.cat)
        self.assertEqual(c._j(c.loads(c._j(c.pack(self.cat)))), full)
        self.assertEqual(c._j(self.cat), full)  # packing never touches what it was given
        self.assertLess(len(c.dumps(self.cat)), len(full.encode()))

    def test_long_form_still_reads(self):
        self.assertEqual(c.loads(json.dumps(self.cat)), self.cat)

    def test_saves_the_long_form_if_anything_differs(self):
        good, c.pack = c.pack, lambda cat: {**good(cat), "lastUpdated": "wrong"}
        try:
            self.assertEqual(c.dumps(self.cat).decode(), c._j(self.cat))
        finally:
            c.pack = good

    def test_file_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            c.write(Path(d) / "p.json", self.cat)
            self.assertEqual(c.read(Path(d) / "p.json"), self.cat)

    def test_nobody_reads_the_file_another_way(self):
        here = Path(__file__).parent
        for f in here.glob("*.py"):
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if "products.json" in line and ("json.load" in line) and "https" not in line and f.name != Path(__file__).name:
                    self.fail(f"{f.name}:{n} reads products.json itself: use catalogue.read")


if __name__ == "__main__":
    unittest.main()
