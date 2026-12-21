import unittest

import helpers  # noqa: F401  (경로)
from changeboard import textutil as t


class MaskTest(unittest.TestCase):
    def test_email_phone(self):
        s = t.mask("연락: kim.a@example.com · 010-1234-5678 · 01098765432 · +82 10 1234 5678 · 02-123-4567")
        self.assertNotIn("@example.com", s)
        self.assertNotIn("5678", s)
        self.assertEqual(s.count("[전화 가림]"), 4)
        self.assertIn("[메일 가림]", s)

    def test_dates_hashes_untouched(self):
        s = "받은 때: 2026-12-05 20:33 · 커밋 0123456789ab · PR #222 · 1:47 · 12-05-03"
        self.assertEqual(t.mask(s), s)

    def test_secrets(self):
        s = t.mask("키 sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123 · ghp_abcdefghijklmnopqrstuvwxyz0123 · "
                   "AIzaSyA1234567890abcdefghijklmnopqrstuv · password: Abcd1234Efgh5678xyz")
        self.assertNotIn("sk-ant", s)
        self.assertNotIn("ghp_", s)
        self.assertNotIn("AIza", s)
        self.assertNotIn("Abcd1234", s)

    def test_code_snippet_kept(self):
        s = "const token = await getToken(); password: string"
        self.assertEqual(t.mask(s), s)


class ParseTest(unittest.TestCase):
    P = "# 제목 하나\n\n## 요청\n\n> 고쳐 주세요 a@b.co\n\n- 받은 때: 2026-12-05 20:33 · 받은 곳: 채팅\n\n## Why\n\n이유\n"

    def test_title_request(self):
        self.assertEqual(t.parse_title(self.P), "제목 하나")
        req = t.parse_request(self.P)
        self.assertTrue(req.startswith("> 고쳐 주세요"))
        self.assertIn("[메일 가림]", req)
        self.assertNotIn("이유", req)
        self.assertIsNone(t.parse_request("# x\n\n## Why\n"))
        self.assertEqual(len(t.parse_request("# x\n## 요청\n" + "가" * 5000, 2000)), 2000)

    def test_why_title(self):
        p = "## Why\n\n팀 대화방에서 **얼굴 보고** 정해야 할 일이 생기면, 밖으로 나간다. 그래서 불편하다.\n\n## What Changes\n"
        self.assertEqual(t.why_title(p), "팀 대화방에서 얼굴 보고 정해야 할 일이 생기면, 밖으로 나간다.")
        self.assertTrue(t.why_title("## Why\n\n" + "가" * 200).endswith("…"))
        self.assertIsNone(t.why_title("# 제목만"))

    def test_dates(self):
        self.assertEqual(t.parse_received_at(self.P), "2026-12-05T20:33:00+09:00")
        self.assertEqual(t.parse_received_at("- 받은 때: 2026-12-01"), "2026-12-01")
        self.assertEqual(t.parse_created("schema: x\ncreated: 2026-12-05\n"), "2026-12-05")

    def test_tasks(self):
        self.assertEqual(t.count_tasks("- [x] a\n- [ ] b\n  - [X] c\n1. [ ] d\n- 그냥"), [2, 4])
        self.assertIsNone(t.count_tasks("# 할 일 없음"))
        self.assertIsNone(t.count_tasks(None))

    def test_videos(self):
        rec = ("| 데모(실제 화면) | https://youtu.be/gU5D-hC0Xis | 1:47 |\n"
               "| 구현 설명(아키텍처) | https://www.youtube.com/watch?v=5271srDCxxE | 3:32 |\n"
               "- 쇼츠: https://youtube.com/shorts/abcdefghijk\n")
        v = t.find_videos(rec, "같은 영상 https://youtu.be/gU5D-hC0Xis")
        self.assertEqual([x["id"] for x in v], ["gU5D-hC0Xis", "5271srDCxxE", "abcdefghijk"])
        self.assertEqual([x["label"] for x in v], ["데모", "설명", "쇼츠"])

    def test_videos_label_nearest_and_old_versions(self):
        # 구현 설명 줄이 「데모 화면」을 말해도 설명 · 괄호 안 글은 이름이 아님 · 다시 찍어 밀려난 판은 뺌(12-08)
        rec = ("## 영상\n\n"
               "- 데모(대역 — 그림 읽기(실제 모델)는 실제로 동작, 설명 글): https://youtu.be/0bA7xVlCNso (5:13). "
               "다시 촬영. 이전 버전: https://youtu.be/zQyz8Sv2NTo (4:12, 끌어다 맡기기) · https://youtu.be/Bdk9wu0ADT8 (3:05).\n"
               "- 구현 설명: https://youtu.be/ou5E7ukX4BQ (6:40). 문제 → 원인 → 데모 화면 → 시험.\n"
               "- 예전 두 편(첫 판): 데모 https://youtu.be/liNvd58lHKM · 설명 https://youtu.be/yt_MHMU-g_s\n"
               "\n### 이전 버전\n\n- 데모 https://youtu.be/m6k9Xtaub8g\n"
               "\n## 시험\n\n| 10 | 영상 자동화: 구현 설명과 데모 | [youtu.be/jvT6Ggk_YVM](https://youtu.be/jvT6Ggk_YVM) |\n")
        v = t.find_videos(rec)
        self.assertEqual([(x["id"], x["label"]) for x in v],
                         [("0bA7xVlCNso", "데모"), ("ou5E7ukX4BQ", "설명"), ("jvT6Ggk_YVM", "10")])
        old = [x for x in t.find_videos(rec, with_old=True) if x["old"]]
        self.assertEqual([(x["id"], x["label"]) for x in old],
                         [("zQyz8Sv2NTo", "데모"), ("Bdk9wu0ADT8", "데모"), ("liNvd58lHKM", "데모"),
                          ("yt_MHMU-g_s", "설명"), ("m6k9Xtaub8g", "데모")])
        # 같은 id 가 한 곳에서라도 지금 판이면 지금 판
        self.assertEqual([x["id"] for x in t.find_videos("- 이전 버전: https://youtu.be/zQyz8Sv2NTo", "- 데모 https://youtu.be/zQyz8Sv2NTo")],
                         ["zQyz8Sv2NTo"])
        self.assertEqual(t.video_state_text(v, None), "있음 · 3편")

    def test_truncate(self):
        self.assertEqual(t.truncate_cell("abc", 10), "abc")
        s = t.truncate_cell("가" * 50000, 45000)
        self.assertEqual(len(s), 45000)
        self.assertTrue(s.endswith("…(잘림)"))


if __name__ == "__main__":
    unittest.main()
