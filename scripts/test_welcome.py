"""Checks for the welcome emails: right people, right day, never twice."""
import unittest
from datetime import date, datetime, timezone
from unittest import mock

import alerts
import welcome as w

START = date(2027, 1, 15)


def person(**k):
    return {"email": "a+b@example.com", "digest": True, "consent": "2027-01-16T10:00:00Z", "welcome": "", **k}


class Welcome(unittest.TestCase):
    def day(self, d, **k):
        return w.next_email(person(**k), START, date(2027, 1, d))

    def test_the_three_days(self):
        self.assertEqual(self.day(16), 1)
        self.assertIsNone(self.day(18, welcome="1|2027-01-16"))
        self.assertEqual(self.day(19, welcome="1|2027-01-16"), 2)
        self.assertIsNone(self.day(22, welcome="2|2027-01-19"))
        self.assertEqual(self.day(23, welcome="2|2027-01-19"), 3)
        self.assertIsNone(self.day(30, welcome="3|2027-01-23"))

    def test_who_never_gets_one(self):
        self.assertIsNone(self.day(16, consent="2027-01-14T10:00:00Z"))   # already on the list
        self.assertIsNone(self.day(16, digest=False))
        self.assertIsNone(self.day(16, consent=""))
        self.assertIsNone(self.day(16, welcome="rubbish"))
        self.assertIsNone(w.next_email(person(), START, date(2027, 3, 1)))

    def test_late_ones_are_spaced_out(self):
        self.assertIsNone(self.day(25, welcome="1|2027-01-24"))
        self.assertEqual(self.day(26, welcome="1|2027-01-24"), 2)

    def test_not_fridays_or_nights(self):
        self.assertFalse(w.good_time(datetime(2027, 1, 22, 12, tzinfo=timezone.utc)))
        self.assertFalse(w.good_time(datetime(2027, 1, 23, 0, 6, tzinfo=timezone.utc)))
        self.assertTrue(w.good_time(datetime(2027, 1, 23, 12, 6, tzinfo=timezone.utc)))

    def go(self, mark=204, used=0):
        calls = []

        def call(key, method, path, body=None):
            calls.append((method, path, body))
            return (mark if method == "PUT" else 201), {}
        with mock.patch.object(alerts, "subscribers", return_value=[person()]), \
             mock.patch.object(alerts, "load_state", return_value={"sent": {date.today().isoformat(): used}, "models": {"x": 1}}), \
             mock.patch.object(alerts, "save_state") as save:
            n = w.run("k", "s", {"from": "2027-01-15"}, datetime(2027, 1, 16, 12, tzinfo=timezone.utc), call)
        return n, calls, save

    def test_marked_before_sending(self):
        n, calls, save = self.go(used=4)
        self.assertEqual(n, 1)
        self.assertEqual([c[0] for c in calls], ["POST", "PUT", "POST"])
        self.assertIn("a%2Bb%40example.com", calls[1][1])
        self.assertEqual(calls[1][2]["attributes"]["WELCOME"], "1|2027-01-16")
        self.assertEqual(save.call_args[0][0], {"sent": {date.today().isoformat(): 5}, "models": {"x": 1}})

    def test_not_marked_not_sent(self):
        n, calls, save = self.go(mark=500)
        self.assertEqual((n, [c[1] for c in calls if c[1] == "/smtp/email"]), (0, []))
        save.assert_not_called()

    def test_daily_limit(self):
        self.assertEqual(self.go(used=alerts.DAILY_CAP)[0], 0)

    def test_every_email_can_be_stopped(self):
        for n in (1, 2, 3):
            html = w.email_html(n, "STOP-FRIDAY", "STOP-ALL")
            self.assertIn('href="STOP-FRIDAY"', html)
            self.assertIn('href="STOP-ALL"', html)

    def test_subscribers_carry_what_we_need(self):
        c = {"email": "A@example.com", "attributes": {"DIGEST": "yes", "CONSENT_AT": "2027-01-16T10:00:00Z", "WELCOME": "1|2027-01-16"}}
        with mock.patch.object(alerts, "brevo", return_value=(200, {"contacts": [c], "count": 1})):
            s = alerts.subscribers("k")[0]
        self.assertEqual((s["consent"], s["welcome"], s["digest"]), ("2027-01-16T10:00:00Z", "1|2027-01-16", True))


if __name__ == "__main__":
    unittest.main()
