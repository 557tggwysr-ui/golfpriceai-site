import unittest
from datetime import date, timedelta

import cover_styles as C


class T(unittest.TestCase):
    def test_rotation(self):
        d = date(2027, 1, 4)
        looks = [C.style_for(d + timedelta(i), "2027-01-04-mon") for i in range(14)]
        self.assertTrue(all(a != b for a, b in zip(looks, looks[1:])))
        self.assertEqual(looks.count("fourball"), 4)

    def test_faces_exist_and_never_steve(self):
        for names in C.FACES.values():
            for n in names:
                self.assertNotIn("steve", n)
                self.assertTrue((C.ROOT / "assets/social/library" / f"{n}.jpg").exists(), n)

    def test_all_four_get_a_go(self):
        self.assertEqual(len({C.face_for(date(2027, 1, 1) + timedelta(i)) for i in range(40)}), 4)

    def test_a_face_on_the_cover_gets_the_ai_label(self):
        src = (C.ROOT / "scripts/agent_content.py").read_text(encoding="utf-8")
        self.assertIn('if sc.get("coverStyle") == "fourball":', src)
        import agent_content as A
        self.assertEqual(A.ai_flag({"aiLabel": True}), {"is_ai_generated": "true"})
        self.assertTrue(A.ai_realistic({"src": {"sc": {"file": "assets/social/launch/ufo-squad.mp4"}}}))
        self.assertFalse(A.ai_realistic({"src": {"sc": {"file": "assets/social/launch/ufo-win.mp4"}}}))


if __name__ == "__main__":
    unittest.main()
