import unittest

import agent_content as A


def item(saving, shop):
    return (saving, saving + 100, {"minRetailer": shop})


class T(unittest.TestCase):
    def test_takes_turns_and_loses_nothing(self):
        g = [item(90, "a"), item(80, "b"), item(70, "pays"), item(60, "pays"), item(50, "a")] + [item(40 - i, "c") for i in range(10)] + [item(1, "pays")]
        out = A.feature_first(g, {"pays"})
        self.assertEqual([x[0] for x in out[:5]], [70, 90, 60, 80, 50])
        self.assertCountEqual([id(x) for x in out], [id(x) for x in g])
        self.assertEqual(out[10:], g[10:])          # a small saving never jumps the queue because of who sells it

    def test_no_list_no_change(self):
        g = [item(90, "a"), item(80, "b")]
        self.assertEqual(A.feature_first(g, set()), g)


if __name__ == "__main__":
    unittest.main()
