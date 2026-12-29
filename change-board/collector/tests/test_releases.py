"""(CS) 공장 시트 「릴리즈」 탭 — record.md 의 판 · 이동 주의 구조 줄 → 반영된 change 만 한 줄씩. 뜻을 읽지 않는다."""
import unittest

import helpers as H  # noqa: F401  (sys.path 준비)
from changeboard import releases
from changeboard.sheet import HEADERS, TAB_RELEASES, TABS, QUEUE_TABS

REC = "# record\n\n- 판: 제품A 4.3\n- 이동 주의: DB 마이그레이션 중 연동 배치 잠금\n- 이동 주의: 롤백 시 배치 재개\n"


class ParseTest(unittest.TestCase):
    def test_version_is_last_word_product_is_the_rest(self):
        r = releases.parse_release("- 판: 제품 A 4.3\n")
        self.assertEqual(r, [{"product": "제품 A", "version": "4.3", "notes": []}])

    def test_notes_attach_to_every_release_line(self):
        r = releases.parse_release(REC + "- 판: 제품B 1.0\n")
        self.assertEqual([x["product"] for x in r], ["제품A", "제품B"])
        self.assertEqual(r[0]["notes"], ["DB 마이그레이션 중 연동 배치 잠금", "롤백 시 배치 재개"])

    def test_no_release_line(self):
        self.assertEqual(releases.parse_release("# 그냥 기록\n- 이동 주의: 판 줄이 없으면 의미 없음\n"), [])
        self.assertEqual(releases.parse_release(None), [])

    def test_one_word_release_line_is_ignored(self):
        self.assertEqual(releases.parse_release("- 판: 4.3\n"), [])


class RowsTest(unittest.TestCase):
    def changes(self):
        return [
            {"key": "a/x", "stage": "종료", "title": "4.3 올리기", "archivedAt": "2026-12-20T10:00:00+09:00", "updatedAt": "u1",
             "release": releases.parse_release(REC)},
            {"key": "a/y", "stage": "구현", "title": "아직", "updatedAt": "u2", "release": releases.parse_release("- 판: 제품A 4.4\n")},
            {"key": "a/z", "stage": "종료", "title": "판 줄 없음", "updatedAt": "u3", "release": []},
        ]

    def test_only_done_changes_with_release_lines(self):
        rows = releases.rows(self.changes())
        self.assertEqual(rows, [["제품A", "4.3", "2026-12-20", "a/x", "4.3 올리기", "DB 마이그레이션 중 연동 배치 잠금\n롤백 시 배치 재개", "u1"]])
        self.assertEqual(len(rows[0]), len(releases.HEADER))

    def test_tab_is_registered_as_queue_tab(self):
        self.assertIn(TAB_RELEASES, TABS)
        self.assertIn(TAB_RELEASES, QUEUE_TABS)
        self.assertEqual(HEADERS[TAB_RELEASES], releases.HEADER)

    def test_no_customer_text_columns(self):
        self.assertFalse({"고객명", "연락처"} & set(releases.HEADER))


if __name__ == "__main__":
    unittest.main()
