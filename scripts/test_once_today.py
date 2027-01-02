import unittest

import once_today as O


def run(i, day, concl="success", status="completed", branch="main"):
    return {"id": i, "created_at": day + "T06:40:00Z", "conclusion": concl, "status": status, "head_branch": branch}


class T(unittest.TestCase):
    def test_starts_only_when_todays_run_is_missing_or_failed(self):
        d = "2027-01-02"
        self.assertEqual(O.state([run(1, "2027-01-01")], d), "")
        self.assertEqual(O.state([run(1, d, "failure")], d), "")
        self.assertEqual(O.state([run(1, d, branch="try")], d), "")
        self.assertEqual(O.state([run(1, d)], d), "done")
        self.assertEqual(O.state([run(1, d, None, "in_progress")], d), "running")

    def test_a_run_doesnt_count_itself(self):
        self.assertEqual(O.state([run(7, "2027-01-02", None, "in_progress")], "2027-01-02", "7"), "")


if __name__ == "__main__":
    unittest.main()
