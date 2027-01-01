"""A resting page is kept from Google only, and leaves the sitemap; every other page is untouched."""
import unittest

import price_pages as pp


class SeoRest(unittest.TestCase):
    def head(self, path, noindex=False):
        return pp.page_shell(title="t", description="d", canonical=f"{pp.SITE}/prices/{path}/", body="", section="",
                             schema=[], noindex=noindex).split("</head>")[0]

    def setUp(self):
        pp._RESTING = {"some-driver", "brands/some-drivers"}

    def tearDown(self):
        pp._RESTING = None

    def test_google_only(self):
        for p in ("some-driver", "brands/some-drivers"):
            self.assertIn('<meta name="googlebot" content="noindex, follow">', self.head(p))
            self.assertNotIn('name="robots"', self.head(p))

    def test_others_untouched(self):
        self.assertNotIn("noindex", self.head("some-driver-2"))
        self.assertNotIn("noindex", self.head("used/some-driver"))

    def test_hidden_from_everyone_stays_that_way(self):
        self.assertIn('name="robots" content="noindex', self.head("some-driver", noindex=True))

    def test_list_never_overlaps_the_keep_list(self):
        import json
        pp._RESTING = None
        keep = json.loads((pp.ROOT / "data/seo-keep.json").read_text(encoding="utf-8"))
        self.assertFalse(pp.resting() & set(keep["keep"] + keep["keepOther"]))


if __name__ == "__main__":
    unittest.main()
