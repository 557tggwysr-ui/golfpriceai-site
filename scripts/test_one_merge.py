import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import morning_email as M
import one_merge as O

OK = [{"status": "completed", "conclusion": "success"}]


def pr(n, title="A change", **k):
    return {"number": n, "title": f"#{n} {title}", "labels": [], "body": "", "head": {"sha": "", "ref": f"b{n}", "repo": {"full_name": O.REPO}}, **k}


class T(unittest.TestCase):
    def test_who_gets_in(self):
        self.assertIsNone(O.why_not(pr(1), ["js/a.js"], OK))
        for p, files, checks, why in ((pr(1, "Putting Edge (hold for photos)"), [], OK, "hold"), (pr(1, draft=True), [], OK, "draft"), (pr(1, "Fix pack: 3 fixes"), [], OK, "its own"),
                                      (pr(1, "Fix: price refresh is stuck, please merge first"), [], OK, "its own"), (pr(1), [".github/workflows/x.yml"], OK, "timetable"), (pr(1), [], [], "running"),
                                      (pr(1), [], [{"status": "completed", "conclusion": "failure"}], "failed"), (pr(1, labels=[{"name": "do-not-merge"}]), [], OK, "hold")):
            self.assertIn(why, O.why_not(p, files, checks) or "", p["title"])
        fork = pr(1)
        fork["head"]["repo"] = {"full_name": "someone/else"}
        self.assertIn("outside", O.why_not(fork, [], OK))

    def test_merges_for_real_and_skips_a_clash(self):
        with tempfile.TemporaryDirectory() as d:
            def g(*a):
                return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=d, capture_output=True, text=True, check=True).stdout.strip()
            g("init", "-q", "-b", "main")
            (Path(d) / "a").write_text("1\n")
            g("add", "."), g("commit", "-qm", "start")
            ps = []
            for n, f, t in ((1, "b", "one"), (2, "a", "two"), (3, "a", "three")):
                g("checkout", "-q", "-b", f"b{n}", "main")
                (Path(d) / f).write_text(t)
                g("add", "."), g("commit", "-qm", t)
                p = pr(n)
                p["head"]["sha"] = g("rev-parse", "HEAD")
                ps.append(p)
            with mock.patch.object(O, "ROOT", Path(d)):
                inside, clash = O.combine(ps, "main")
            self.assertEqual(([p["number"] for p in inside], [p["number"] for p in clash]), ([1, 2], [3]))
            # GitHub marks a pull request as merged when its last commit is in main: both are
            for p in inside:
                self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", p["head"]["sha"], "HEAD"], cwd=d).returncode, 0)
            self.assertEqual(g("status", "--porcelain"), "")

    def test_morning_email_shows_the_bundle_instead(self):
        b = pr(9, "Today’s 2 changes in one merge", body=O.body([pr(1), pr(2)], [(pr(3), "a draft")], ["Tests pass"]))
        self.assertEqual([p["number"] for p in M.ready([pr(1), pr(2), pr(4), b])], [4, 9])


if __name__ == "__main__":
    unittest.main()
