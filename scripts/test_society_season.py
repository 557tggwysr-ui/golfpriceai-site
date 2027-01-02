"""Runs the JavaScript checks for Paste your season with the other tests."""
import subprocess
import unittest
from pathlib import Path


class T(unittest.TestCase):
    def test_lists_are_read(self):
        r = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])


if __name__ == "__main__":
    unittest.main()
