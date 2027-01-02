"""1 Jan 2027: a post whose saving has shrunk, or whose photo never loaded, doesn't go out."""
import unittest
import price_guard as PG


def model(now, usual=1299.0):
    return {"slug": "x", "minPrice": now, "history": [["2026-08-28", usual], ["2026-12-07", 1099.0], ["2026-12-27", now], ["2027-01-01", now]]}


POST = {"id": "p", "src": {"theme": {"film": {"mode": "drop", "slug": "x"}}}}


class Worth(unittest.TestCase):
    def why(self, now, post=POST):
        PG.reset()
        PG._cache["models"] = {"x": model(now)}
        return PG.not_worth_posting(post)

    def tearDown(self):
        PG.reset()

    def test_the_trolley_is_held(self):
        self.assertIn("£5.66", self.why(1293.34)[0])

    def test_a_real_drop_goes_out(self):
        self.assertEqual(self.why(1099.0), [])

    def test_no_drop_left_at_all(self):
        self.assertTrue(self.why(1399.0))

    def test_other_posts_are_left_alone(self):
        self.assertEqual(self.why(1293.34, {"id": "q"}), [])
        self.assertEqual(self.why(1293.34, {"id": "q", "src": {"theme": {"film": {"kind": "community", "mode": "weather"}}}}), [])

    def test_a_missing_photo_is_held(self):
        self.assertTrue(self.why(1099.0, {"id": "q", "noPhoto": "https://shop/x.jpg"}))


if __name__ == "__main__":
    unittest.main()
