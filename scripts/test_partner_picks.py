"""Checks for partner picks: off means nothing shows, old prices hide, and only safe links get through."""
import json
import unittest
from datetime import date

import partner_picks as pk

TODAY = date(2026, 12, 30)


def conf(on=True, **item):
    base = {"name": "Mallet cover", "href": "https://shop.example/cover", "places": ["putter", "shop"]}
    return {"brands": [{"id": "t", "name": "Test & Co", "on": on, "items": [{**base, **item}]}]}


class PartnerPicks(unittest.TestCase):
    def tearDown(self):
        pk._PICKS.clear()

    def test_off_shows_nothing(self):
        pk.load([], TODAY, conf(on=False))
        self.assertEqual(pk.block("putter"), "")

    def test_on_items_have_a_name_a_place_and_https(self):
        for b in json.loads(pk.FILE.read_text(encoding="utf-8"))["brands"]:
            if b["on"]:
                for i in b["items"]:
                    self.assertTrue(set(i["places"]) <= pk.PLACES, b["name"])
                    self.assertTrue(i.get("listing") or (i.get("name") and i["href"].startswith("https://")), b["name"])

    def test_labelled_and_sponsored(self):
        pk.load([], TODAY, conf())
        html = pk.block("putter")
        for bit in ('class="pk-ad">Ad<', 'rel="sponsored nofollow noopener"', "We may earn a commission", "Test &amp; Co"):
            self.assertIn(bit, html)
        self.assertEqual(pk.block("driver"), "")

    def test_price_hides_when_old(self):
        pk.load([], TODAY, conf(price=33.75, checked="2026-12-28"))
        self.assertIn("£33.75", pk.block("putter"))
        for when in ("2026-12-20", "2027-01-02", ""):
            pk.load([], TODAY, conf(price=33.75, checked=when))
            self.assertNotIn("33.75", pk.block("putter"))

    def test_unsafe_link_is_dropped(self):
        pk.load([], TODAY, conf(href="javascript:alert(1)"))
        self.assertEqual(pk.block("putter"), "")

    def test_feed_listing_hides_when_out_of_stock(self):
        p = {"id": "x1", "name": "Feed cover", "salePrice": 20.0, "affiliateUrl": "https://a.example/1", "inStock": True}
        pk.load([p], TODAY, conf(listing="x1", name=None))
        self.assertIn("£20.00", pk.block("putter"))
        pk.load([{**p, "inStock": False}], TODAY, conf(listing="x1", name=None))
        self.assertEqual(pk.block("putter"), "")

    def test_course_page_spot_follows_the_same_rules(self):
        js = (pk.ROOT / "js" / "course.js").read_text(encoding="utf-8")
        self.assertIn("course-pages", pk.PLACES)
        for bit in ("b.on !== true", "'course-pages'", 'rel="sponsored nofollow noopener"', 'class="pk-ad">Ad<', "We may earn a commission", "days < 4"):
            self.assertIn(bit, js)


if __name__ == "__main__":
    unittest.main()
