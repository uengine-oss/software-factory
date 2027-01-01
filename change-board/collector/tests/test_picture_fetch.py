"""picture_fetch.py — 그림 한 장 받기: 드라이브 원본 → 시트의 작은 사본(aicto-sees-open-picture). 구글을 부르지 않는다."""
import base64
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import picture_fetch  # noqa: E402

FID = "picturefile01"


class Sheet:
    def __init__(self, rows):
        self.rows = rows

    def values_get(self, sid, rng):
        if "!A1:A" in rng:
            return [[r[0]] for r in self.rows]
        return [[self.rows[int(rng.rsplit("C", 1)[1]) - 1][2]]]


def run(argv, **kw):
    out = io.StringIO()
    with redirect_stdout(out):
        code = picture_fetch.main(argv, **kw)
    return code, json.loads(out.getvalue().splitlines()[-1])


class PictureFetchTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        p = mock.patch.object(picture_fetch, "load_json", lambda *_: {"spreadsheetId": "s1"})
        p.start()
        self.addCleanup(p.stop)

    def test_original_first(self):
        def fetch(fid, dest):
            with open(dest, "wb") as f:
                f.write(b"origin")

        code, row = run([FID, self.dir.name], fetch=fetch, client=Sheet([]))
        self.assertEqual((code, row["via"]), (0, "drive"))
        with open(row["path"], "rb") as f:
            self.assertEqual(f.read(), b"origin")

    def test_small_copy_when_the_original_is_out_of_reach(self):
        def fetch(fid, dest):
            raise PermissionError("no")

        sheet = Sheet([["ID", "", ""], ["other0000001", "", ""], [FID, "", base64.b64encode(b"small").decode()]])
        code, row = run([FID, self.dir.name], fetch=fetch, client=sheet)
        self.assertEqual((code, row["via"]), (0, "sheet"))
        with open(row["path"], "rb") as f:
            self.assertEqual(f.read(), b"small")

    def test_neither(self):
        def fetch(fid, dest):
            raise OSError("no")

        code, row = run([FID, self.dir.name], fetch=fetch, client=Sheet([["ID", "", ""]]))
        self.assertEqual(code, 1)
        self.assertIn("OSError", row["why"])

    def test_odd_id_is_not_looked_up(self):
        for bad in ("../../x/yyyyyyyy", FID + "\n", "short"):
            code, row = run([bad, self.dir.name], fetch=lambda *_: self.fail("받지 않아야 함"), client=Sheet([]))
            self.assertEqual((code, row["why"]), (1, "bad-id"))


if __name__ == "__main__":
    unittest.main()
