"""Padel's own Instagram poster: only ticked posts, only on the right account, never twice (scripts/padel_post.py)."""
import json
import unittest
from datetime import datetime, timedelta
from unittest import mock

import padel_post as X

HELLO = {"id": "padel-hello", "date": "2027-01-03", "time": "19:30", "title": "Hello", "kind": "4 slides", "caption": "Hello.\n\n#padel", "ai": True,
         "slides": ["/a.jpg", "/b.jpg"], "slideVideo": "/a.mp4"}
AD = {**HELLO, "id": "padel-davor", "caption": "#Ad Hi\n\nx", "collaborators": ["d"], "tags": [{"username": "i", "x": .5, "y": .5}]}
AD.pop("slideVideo")


class Insta:
    """Stands in for Instagram: keeps what it was sent."""
    def __init__(self, name="padelpriceai", refuse=(), recent=()):
        self.name, self.refuse, self.recent, self.made, self.published = name, refuse, recent, [], []

    def __call__(self, method, path, body=None):
        if method == "GET":
            if "username" in path:
                return {"username": self.name}
            return {"data": [{"id": "9", "caption": c} for c in self.recent]} if "/media" in path else {"status_code": "FINISHED"}
        if path.endswith("media_publish"):
            self.published.append(body["creation_id"])
            return {"id": "live"}
        for k in self.refuse:
            if k in body or body.get("media_type") == k:
                raise X.Refused(k)
        self.made.append(body)
        return {"id": str(len(self.made))}


class PadelPost(unittest.TestCase):
    def go(self, post, insta, ticked=("padel-hello", "padel-davor"), late=1, done=None):
        st = {"posted": done or {}, "nudged": []}
        t = datetime(2027, 1, 3, 19, 30, tzinfo=X.UK) + timedelta(minutes=late)
        mails, saved = [], []
        with mock.patch.multiple(X, ask=insta, TOK="EAAx", UID="1", ig_posts=lambda: [post], load_state=lambda: st, now=lambda: t,
                                 board=lambda *a: None if ticked is None else set(ticked), email_owner=lambda s, h: mails.append(s),
                                 STATE=mock.Mock(write_text=lambda s, **k: saved.append(json.loads(s)))):
            X.run()
        return st, mails

    def test_posts_a_ticked_carousel_with_its_moving_slide(self):
        i = Insta()
        st, mails = self.go(HELLO, i)
        self.assertEqual([m.get("media_type") for m in i.made], ["VIDEO", None, "CAROUSEL"])
        self.assertEqual(i.made[-1]["is_ai_generated"], "true")
        self.assertEqual((i.published, st["posted"]["padel-hello"]["instagram_id"], mails), (["3"], "live", []))

    def test_still_slide_when_the_film_is_refused(self):
        i = Insta(refuse=("VIDEO",))
        self.go(HELLO, i)
        self.assertEqual(i.made[0]["image_url"], X.SITE + "/a.jpg")
        self.assertEqual(len(i.published), 1)

    def test_not_ticked_not_due_or_already_out(self):
        for kw in ({"ticked": ()}, {"late": -5}, {"late": 200}, {"done": {"padel-hello": {}}}, {"ticked": None}):
            i = Insta()
            self.go(HELLO, i, **kw)
            self.assertEqual((i.made, i.published), ([], []), kw)

    def test_never_on_another_account(self):
        i = Insta(name="golfpriceai")
        st, mails = self.go(HELLO, i)
        self.assertEqual((i.made, i.published, st["posted"], len(mails)), ([], [], {}, 1))

    def test_never_twice(self):
        i = Insta(recent=("Hello.\n\n#padel",))
        st, _ = self.go(HELLO, i)
        self.assertEqual((i.published, st["posted"]["padel-hello"]["instagram_id"]), ([], "9"))

    def test_labels_and_tags_never_stop_a_post(self):
        i = Insta()
        self.go(AD, i)
        self.assertEqual((i.made[-1]["is_paid_partnership"], i.made[-1]["collaborators"], i.made[0]["user_tags"][0]["username"]), ("true", ["d"], "i"))
        i = Insta(refuse=("is_paid_partnership", "collaborators", "user_tags"))
        self.go(AD, i)
        self.assertEqual(len(i.published), 1)

    def test_board_keeps_ticks_and_the_real_posts_are_sound(self):
        t = datetime(2026, 12, 31, 12, tzinfo=X.UK)
        self.assertEqual(X.ticks(X.board_body([HELLO], {"padel-hello"}, {}, t)), {"padel-hello"})
        for p in X.ig_posts():
            self.assertTrue(p.get("video") or 2 <= len(p["slides"]) <= 10, p["id"])
            self.assertLessEqual(len(p["caption"]), 2200, p["id"])
            self.assertFalse(p["title"].endswith("(TikTok)"))


if __name__ == "__main__":
    unittest.main()
