import os
import unittest
from unittest import mock

import cloudflare_deploy as D

NEW = (D.ROOT / D.FILE).read_text(encoding="utf-8")
ENV = {"CF_DEPLOY_TOKEN": "x", "CF_ACCOUNT_ID": "y"}


class T(unittest.TestCase):
    def run_it(self, live, well=(True,), ours=True):
        b, body = D.pack("index.js", live)
        puts = []
        with mock.patch.dict(os.environ, ENV), mock.patch.object(D, "api", lambda p, *a, **k: (f"multipart/form-data; boundary={b}", body)), \
                mock.patch.object(D, "put", lambda n, c: puts.append((n, c))), mock.patch.object(D, "well", mock.Mock(side_effect=list(well))), \
                mock.patch.object(D, "ours", lambda t: ours):
            try:
                D.main(); err = ""
            except SystemExit as e:
                err = str(e)
        return puts, err

    def test_what_we_pack_we_can_unpack(self):
        b, body = D.pack("index.js", NEW)
        name, code = D.unpack(f'multipart/form-data; boundary="{b}"', body)
        self.assertEqual(name, "index.js")
        self.assertTrue(D.same(code, NEW))

    def test_same_version_is_left_alone(self):
        self.assertEqual(self.run_it(NEW.replace("\n", "\r\n")), ([], ""))

    def test_new_version_keeps_the_file_name(self):
        puts, err = self.run_it("old code")
        self.assertEqual((puts, err), ([("index.js", NEW)], ""))

    def test_hand_changed_version_is_never_overwritten(self):
        puts, err = self.run_it("by hand", ours=False)
        self.assertEqual(puts, [])
        self.assertIn("by hand", err)

    def test_goes_back_if_it_doesnt_answer(self):
        puts, err = self.run_it("old code", well=(False, True))
        self.assertEqual([c.strip() for _, c in puts], [NEW.strip(), "old code"])
        self.assertIn("old one is back", err)

    def test_quiet_until_its_set_up(self):
        with mock.patch.dict(os.environ, {"CF_DEPLOY_TOKEN": "", "CF_ACCOUNT_ID": ""}), mock.patch.object(D, "put") as put:
            D.main()
            put.assert_not_called()


if __name__ == "__main__":
    unittest.main()
