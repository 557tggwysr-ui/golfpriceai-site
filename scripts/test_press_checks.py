"""The safeguards on press emails: each one is shown a bad email and has to catch it."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import alerts
import press_campaign as C
import press_checks as K
import press_outreach as PO

NOW = datetime(2027, 2, 10, 10, 0, tzinfo=timezone.utc)
YES = lambda u: (True, "")


def model(i, was, now):
    return {"name": f"Brand D{i} Driver", "slug": f"d{i}", "type": "driver", "minPrice": now, "retailers": {"a": {}, "b": {}}, "history": [["2026-10-01", was], ["2027-02-10", now]]}


def pitch(ms, **k):
    s = C.winter(ms, NOW.date())
    p = {"story": "winter-2027", "brand": "golf", "contact": "sha256:x", "name": "Sam", "outlet": "Golf Mag", "publishedAt": "https://www.golfmag.co.uk/contact", "why": "w", "beat": "gear", "subject": s["subject"]}
    p["body"] = C.body(s, {"first": "Sam"})
    return {**p, **k}


class Content(unittest.TestCase):
    def setUp(self):
        self.ms = [model(i, 100.0, 80.0) for i in range(30)] + [model(i, 100.0, 100.0) for i in range(30, 300)]
        names = {m["name"] for m in self.ms}
        self.agree = (names, 1.0, names)
        for t in (mock.patch.object(C, "models", lambda: self.ms), mock.patch.object(K, "load", lambda n: {"lastUpdated": "2027-02-10"}), mock.patch.object(K, "prices_agree", lambda: self.agree)):
            t.start(); self.addCleanup(t.stop)

    def check(self, p, now=NOW, get=YES):
        return " ".join(K.content(p, now, get=get)[0])

    def test_a_true_one_passes(self):
        self.assertEqual(self.check(pitch(self.ms)), "")

    def test_small_moves_are_updated(self):
        p = pitch(self.ms)
        self.ms[40]["minPrice"] = 80.0
        self.assertEqual(self.check(p), "")
        self.assertIn("31 of 300", p["body"])

    def test_big_moves_are_held(self):
        p = pitch(self.ms)
        for m in self.ms[30:90]:
            m["minPrice"] = 80.0
        self.assertIn("headline figure has changed", self.check(p))

    def test_edited_figures_are_put_right(self):
        p = pitch(self.ms)
        p["body"] = p["body"].replace("30 of 300", "290 of 300")
        self.check(p)
        self.assertIn("30 of 300", p["body"])

    def test_wrong_price_old_data_dead_link(self):
        p = pitch(self.ms)
        named = C.winter(self.ms, NOW.date())["lines"][-1].split(":")[0]
        self.agree = (self.agree[0] - {named}, .99, self.agree[2])
        self.assertIn("no shop is charging", self.check(p))
        self.assertIn("link doesn't open", self.check(pitch(self.ms), get=lambda u: (False, "404")))
        with mock.patch.object(K, "load", lambda n: {"lastUpdated": "2027-02-01"}):
            self.assertIn("last refreshed", self.check(pitch(self.ms)))

    def test_too_good_to_be_true(self):
        ms = self.ms[:] = [model(i, 100.0, 80.0) for i in range(300)]
        self.assertIn("too good", self.check(pitch(ms)))

    def test_late_wrong_site_wrong_person(self):
        self.assertIn("week has passed", self.check(pitch(self.ms), NOW + timedelta(days=60)))
        self.assertIn("don't match", self.check(pitch(self.ms, brand="padel")))
        self.assertIn("nothing to check", self.check(pitch(self.ms, story="made-up")))


class Address(unittest.TestCase):
    P = {"publishedAt": "https://www.golfmag.co.uk/contact", "name": "Sam"}

    def test_addresses(self):
        ok = lambda a, page="<p>Sam Jones</p>", final="https://golfmag.co.uk/contact-us", p=self.P: " ".join(K.address(p, a, page, final))
        self.assertEqual(ok("sam@golfmag.co.uk"), "")
        self.assertIn("personal", ok("sam.jones@gmail.com"))
        self.assertIn("isn't at that outlet", ok("sam@agency.co.uk"))
        self.assertIn("no longer named", ok("sam@golfmag.co.uk", page="<p>Alex Smith</p>"))
        self.assertIn("different website", ok("sam@golfmag.co.uk", final="https://domain-for-sale.com/"))
        self.assertEqual(ok("a@futurenet.com", "", "", {"publishedAt": "https://www.golfmonthly.com/about-us"}), "")


class Manners(unittest.TestCase):
    def sent(self, *days, outlet="Golf Mag", to="other"):
        return [{"to": to, "outlet": outlet, "subject": f"s{d}", "sentAt": (NOW - timedelta(days=d)).isoformat()} for d in days]

    def test_limits(self):
        p = {"contact": "me", "outlet": "Golf Mag", "subject": "new"}
        f = lambda sent, **k: " ".join(K.manners(p, sent, NOW, **k))
        self.assertEqual(f([]), "")
        self.assertIn("this outlet in the last 60", f(self.sent(40)))
        self.assertIn("this writer in the last 90", f(self.sent(80, to="me")))
        self.assertIn("no sign they're interested", f(self.sent(100, 200, 300)))
        self.assertEqual(f(self.sent(100, 200, 300), warm={"Golf Mag"}), "")
        self.assertIn("which is the limit", f(self.sent(70, 140, 210, 280), warm={"Golf Mag"}))

    def test_hours(self):
        at = lambda *a: K.good_time(datetime(*a, tzinfo=timezone.utc))
        self.assertEqual(at(2027, 2, 10, 9, 20), "")
        self.assertTrue(at(2027, 2, 10, 17, 58))
        self.assertTrue(at(2027, 2, 12, 10, 0))   # a Friday
        self.assertTrue(at(2027, 12, 22, 10, 0))  # Christmas


class Sender(unittest.TestCase):
    def go(self, domains, **k):
        calls = []

        def brevo(key, method, path, body=None):
            calls.append((method, path, body))
            return (200, {"domains": domains}) if path == "/senders/domains" else (201, {})
        with mock.patch.object(alerts, "brevo", brevo):
            return K.signed("k", k.get("brand", "golf")), calls

    def test_domain_must_be_signed(self):
        self.assertEqual(self.go([{"domain_name": "golfpriceai.com", "authenticated": True}])[0], "")
        self.assertIn("can't sign", self.go([{"domain_name": "golfpriceai.com", "authenticated": False}])[0])
        self.assertIn("padelpriceai.com", self.go([{"domain_name": "golfpriceai.com", "authenticated": True}], brand="padel")[0])

    def test_from_and_reply(self):
        for brand, want in K.FROM.items():
            got = []
            with mock.patch.object(alerts, "brevo", lambda k, m, p, b=None: (got.append(b), (201, {}))[1]):
                ok, _ = PO.send({"brand": brand, "subject": "s", "body": "b", "why": "w"}, "x@y.co.uk", "k", "john@example.com")
            self.assertTrue(ok)
            self.assertEqual((got[0]["sender"]["email"], got[0]["replyTo"]["email"]), (want, want))
            self.assertEqual(len(got[0]["to"]), 1)
        with mock.patch.dict(PO.BRANDS, {"golf": ("John", "alerts@golfpriceai.com")}), mock.patch.object(alerts, "brevo", side_effect=AssertionError("it was sent")):
            self.assertFalse(PO.send({"brand": "golf", "subject": "s", "body": "b", "why": "w"}, "x@y.co.uk", "k", "j@example.com")[0])

    def health(self, *ev, sent=()):
        def brevo(key, method, path, body=None):
            return 200, {"contacts": [{"email": "no@x.com"}]} if "blockedContacts" in path else {"events": list(ev)}
        with mock.patch.object(alerts, "brevo", brevo):
            return K.health("k", sent, NOW)

    def test_it_stops_itself(self):
        e = lambda kind, who="a@b.com", frm="hello@golfpriceai.com": {"event": kind, "email": who, "from": frm, "date": "2027-02-08T10:00:00"}
        self.assertEqual(self.health(e("delivered"))[0], "")
        self.assertIn(PO.h("no@x.com"), self.health()[1])
        self.assertIn(PO.h("a@b.com"), self.health(e("hardBounces"))[1])
        self.assertIn("spam", self.health(e("spam"))[0])
        self.assertEqual(self.health(e("hardBounces"))[0], "")
        self.assertIn("bounced", self.health(e("hardBounces"), e("hardBounces", "c@b.com"))[0])
        self.assertIn("wrong address", self.health(e("requests", frm="alerts@golfpriceai.com"))[0])
        self.assertIn("couldn't be read", self.health(sent=[{"sentAt": (NOW - timedelta(days=9)).isoformat()}])[0])
        with mock.patch.object(alerts, "brevo", lambda *a: (500, {})):
            self.assertIn("couldn't be read", K.health("k")[0])


if __name__ == "__main__":
    unittest.main()
