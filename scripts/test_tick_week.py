import unittest
from datetime import date, datetime
from unittest import mock

import tick_week as W

D = date(2027, 1, 2)  # a Saturday


def rows(*items):
    return [(d, f"\n### {d.day}", f"- [{'x' if t else ' '}] **{i}** · 19:30 · Post{' · ⏸ **held**' if h else ''}") for i, d, t, h in items]


TWO = rows(("sat", D, True, 0), ("mon", date(2027, 1, 4), False, 0), ("tue", date(2027, 1, 5), False, 0), ("fri", date(2027, 1, 8), False, 1), ("later", date(2027, 1, 12), False, 0))


class T(unittest.TestCase):
    def board(self, r=TWO):
        return "\n".join(W.lay_out(r, D))

    def test_one_box_a_week(self):
        b = self.board()
        self.assertIn("## This week\n✅ Nothing to tick", b)
        self.assertIn("## Next week\n- [ ] 👉 **Approve all 2 in one tick**", b)
        self.assertIn("## Week of 11 Jan\n- [ ] 👉 **Approve this one in one tick**", b)
        self.assertEqual(W.approved(b), {"sat"})

    def test_ticking_it_takes_that_week_only_and_never_a_held_post(self):
        b = self.board().replace("- [ ] 👉", "- [x] 👉", 1)
        self.assertEqual(W.approved(b), {"sat", "mon", "tue"})
        self.assertEqual(W.approved(b.replace("\n", "\r\n")), {"sat", "mon", "tue"})

    def test_a_held_post_can_still_have_its_own_tick(self):
        self.assertEqual(W.approved(self.board().replace("- [ ] **fri**", "- [x] **fri**")), {"sat", "fri"})

    def test_a_post_added_later_needs_a_new_tick(self):
        new = rows(("mon", date(2027, 1, 4), True, 0), ("tue", date(2027, 1, 5), True, 0), ("new", date(2027, 1, 6), False, 0))
        b = self.board(new)
        self.assertEqual(W.approved(b), {"mon", "tue"})
        self.assertIn("Approve this one in one tick", b)

    def test_old_boards_still_read(self):
        self.assertEqual(W.approved("### Mon 4 Jan\n- [x] **a-1** · 12:30 · X\n- [ ] **b** · Y"), {"a-1"})

    def test_padel_board_round_trip(self):
        import padel_post as P
        t = datetime(2027, 1, 2, 9, tzinfo=P.UK)
        ps = [{"id": "a", "date": "2027-01-05", "time": "19:30", "title": "A", "kind": "Film"}, {"id": "b", "date": "2027-01-08", "time": "19:30", "title": "B", "kind": "Film", "ok": "tick once Sam says yes"}]
        b = P.board_body(ps, set(), {}, t).replace("- [ ] 👉", "- [x] 👉")
        self.assertEqual(P.ticks(b), {"a"})
        again = P.board_body(ps, P.ticks(b), {}, t)
        self.assertEqual(P.ticks(again), {"a"})
        self.assertNotIn("👉", again)

    def test_golf_board_round_trip(self):
        import agent_content as A
        issue, sent = {"number": 1, "title": A.BOARD, "state": "open", "body": ""}, []

        def gh(method, path, body=None):
            if method == "PATCH":
                issue.update(body)
                sent.append(1)
            return [issue] if "labels=content-pack" in path else issue if path == "/issues/1" else None
        day = A.now().date().isoformat()
        plan = {"posts": [{"id": "one", "date": day, "slot": "12:30", "hook": "One"}, {"id": "two", "date": day, "slot": "19:30", "hook": "Two"}]}
        with mock.patch.object(A, "gh", gh), mock.patch.object(A, "load", lambda p: {"posts": ["two"]}):
            A.approval_board(plan)
            self.assertEqual(A.approved_ids(), set())
            issue["body"] = issue["body"].replace("- [ ] 👉", "- [x] 👉")
            self.assertEqual(A.approved_ids(), {"one"})
            A.approval_board(plan)
            self.assertIn("- [x] **one**", issue["body"])
            self.assertIn("- [ ] **two**", issue["body"])
            self.assertNotIn("- [x] 👉", issue["body"])
            n = len(sent)
            A.approval_board(plan)
            self.assertEqual(len(sent), n, "nothing changed, nothing written")

    def test_morning_email_reads_a_ticked_week(self):
        import morning_email as M
        ps = {p["id"]: p for p in M.board(W_BOARD.replace("- [ ] 👉", "- [x] 👉"), D)}
        self.assertTrue(ps["mon"]["ticked"])
        self.assertFalse(ps["fri"]["ticked"])


W_BOARD = "\n## Next week\n- [ ] 👉 **Approve this one in one tick**\n\n### Mon 4 Jan\n- [ ] **mon** · 19:30 · Film: \"A\"\n\n### Fri 8 Jan\n- [ ] **fri** · 19:30 · Film: \"B\" · ⏸ **held by the Editor**\n"

if __name__ == "__main__":
    unittest.main()
