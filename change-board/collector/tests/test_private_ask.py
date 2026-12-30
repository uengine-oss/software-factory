"""비공개 물음(ask.py new --private)은 저장소의 record.md 에 번호만 남는다(2026-12-27)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from changeboard import queues  # noqa: E402
from changeboard.queuecli import _ask_parser  # noqa: E402

ITEM = {"id": "A-1227-99", "answer": queues.PICKED, "answeredAt": "2026-12-27T17:00:00+09:00", "answeredBy": "PO", "title": "감출 제목",
        "answerText": "감출 답", "picks": [1], "choices": [{"q": "감출 물음", "options": [{"name": "감출 안"}, {"name": "다른 안"}]}]}


class PrivateAsk(unittest.TestCase):
    def test_only_the_number_is_written(self):
        line = queues.ask_record_line(dict(ITEM, private=True))
        self.assertIn("A-1227-99", line)
        self.assertNotIn("감출", line)
        self.assertNotIn("\n", line)

    def test_others_stay_as_they_were(self):
        self.assertIn("감출 제목", queues.ask_record_line(ITEM))

    def test_flag(self):
        base = ["new", "--title", "t", "--body", "b"]
        self.assertFalse(_ask_parser().parse_args(base).private)
        self.assertTrue(_ask_parser().parse_args(base + ["--private"]).private)


if __name__ == "__main__":
    unittest.main()
