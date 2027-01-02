import re
import unittest
from pathlib import Path

import refresh_save as R

FLOWS = Path(__file__).resolve().parent.parent / ".github/workflows"


class T(unittest.TestCase):
    def test_spots_a_page_nobody_saves(self):
        st = "M  prices/a/index.html\n?? new-page/index.html\n M js/x.js\n"
        self.assertEqual(R.left_over(st), ["new-page/index.html", "js/x.js"])
        self.assertIn("❌ it writes to `js`, `new-page`", R.report(R.left_over(st), []))
        self.assertIn("✅", R.report([], []))

    def test_the_refresh_uses_the_list(self):
        self.assertIn("python scripts/refresh_save.py stage", (FLOWS / "update-deals.yml").read_text(encoding="utf-8"))

    def test_no_workflow_can_be_stopped_by_a_stray_file(self):
        for f in FLOWS.glob("*.yml"):
            self.assertIsNone(re.search(r"git pull --rebase(?! --autostash)", f.read_text(encoding="utf-8")), f.name)


if __name__ == "__main__":
    unittest.main()
