import unittest
from datetime import date

import partner_report as P


class T(unittest.TestCase):
    def test_last_month(self):
        self.assertEqual(P.last_month(date(2027, 1, 3)), (date(2026, 12, 1), date(2026, 12, 31)))
        self.assertEqual(P.last_month(date(2027, 3, 3))[1], date(2027, 2, 28))

    def test_letter_is_honest_and_plain(self):
        t = "\n".join(P.letter("Davor", "Diego", "https://x", 1, 0, [], "January"))
        self.assertIn("1 visit to your site", t)
        self.assertIn("No orders yet", t)
        self.assertNotIn("£", t)
        t = "\n".join(P.letter("Davor", "Diego", "https://x", 1200, 2, ["A post"], "January", 900))
        self.assertIn("1,200 visits to your site (900 the month before)", t)
        self.assertIn("2 orders so far", t)
        self.assertIn("1 Instagram post about you: A post", t)

    def test_goes_out_by_itself_not_folded_away(self):
        import agent_common
        can = getattr(agent_common, "CAN_WAIT", None)
        self.assertFalse(can and can.search("January: what we sent Davor and PadelDogs"))


if __name__ == "__main__":
    unittest.main()
