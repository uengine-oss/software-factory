"""(v1.10) 영상 만들기 — 받은 사건 video · record.md 「## 영상 요청」 · 「변경」 「영상 만들기」 칸.

record.md 의 줄은 기계 꼴만 읽는다(사람 말의 뜻은 읽지 않음):
  수집기:  - 영상 요청 · <시각> · <역할> · <글 첫 줄|(글 없음)>
  작업자:  - 영상 · <시각> · <만드는 중|못 만듦> · <메모>
영상 링크(유튜브)는 작업자가 「## 영상」 절에 쓴다 — 링크가 있으면 상태보다 앞선다.
"""
import json
import os
import unittest

import helpers as H
from changeboard import events, roles, textutil
from changeboard.sheet import HEADERS, TAB_CHANGES, change_row
from test_requests import PEOPLE, ProcessorBase, ev

AT = "2026-12-08T03:30:00+09:00"
REC_HEAD = "# 기록 — p\n\n## 시험\n\n- 단위 3/3\n"


class ParseTest(unittest.TestCase):
    def test_states_last_line_wins(self):
        self.assertIsNone(textutil.parse_video_request(None))
        self.assertIsNone(textutil.parse_video_request(REC_HEAD))
        r = REC_HEAD + "\n## 영상 요청\n\n- 영상 요청 · 2026-12-08 03:30 · PO · (글 없음)\n"
        self.assertEqual(textutil.parse_video_request(r), {"state": "요청됨", "at": "2026-12-08 03:30", "note": "", "requests": 1})
        r += textutil.video_state_line("2026-12-08T03:35:00+09:00", "만드는 중", "에이전트가 녹화") + "\n"
        self.assertEqual(textutil.parse_video_request(r)["state"], "만드는 중")
        self.assertEqual(textutil.video_state_text([], textutil.parse_video_request(r)), "만드는 중 · 2026-12-08 03:35 · 에이전트가 녹화")
        r2 = r + "- 영상 · 2026-12-08 04:00 · 못 만듦 · 녹화 잠금 시간 초과\n"
        self.assertEqual(textutil.parse_video_request(r2)["note"], "녹화 잠금 시간 초과")
        r3 = r2 + "- 영상 요청 · 2026-12-08 05:00 · 아키텍트 · 다시\n"
        self.assertEqual((textutil.parse_video_request(r3)["state"], textutil.parse_video_request(r3)["requests"]), ("요청됨", 2))
        # 꼴이 다른 줄 · 코드 블록 · 다른 절(사람이 쓰는 「## 영상」)은 읽지 않음
        odd = REC_HEAD + "\n## 영상 요청\n\n- 영상 · 어제 · 거의 다 됨\n```\n- 영상 · 2026-12-08 03:35 · 만드는 중\n```\n\n## 영상\n\n- 영상 · 2026-12-08 03:35 · 못 만듦\n"
        self.assertIsNone(textutil.parse_video_request(odd))
        # 요청 절만 있으면 작업 기록 · 구현 흔적이 아님
        only = "## 영상 요청\n\n- 영상 요청 · 2026-12-08 03:30 · PO · (글 없음)\n"
        self.assertFalse(textutil.record_has_work(only))
        self.assertFalse(textutil.record_has_impl(only))

    def test_lines_and_state_text(self):
        self.assertEqual(textutil.video_request_line(AT, "PO", ""), "- 영상 요청 · 2026-12-08 03:30 · PO · (글 없음)")
        self.assertIn("[메일 가림]", textutil.video_request_line(AT, "PO", "보낼 곳 dev@example.com"))
        self.assertLessEqual(len(textutil.video_request_line(AT, "PO", "가" * 500)), 260)
        with self.assertRaises(ValueError):
            textutil.video_state_line(AT, "요청됨")
        self.assertEqual(textutil.video_state_line(AT, "못 만듦"), "- 영상 · 2026-12-08 03:30 · 못 만듦")
        self.assertEqual(textutil.video_state_text([{"id": "a"}, {"id": "b"}], {"state": "만드는 중", "at": "x"}), "있음 · 2편")
        self.assertEqual(textutil.video_state_text([], None), "없음")
        self.assertEqual(textutil.video_state_text(None, {"state": "요청됨", "at": "2026-12-08 03:30", "note": ""}), "요청됨 · 2026-12-08 03:30")


class VideoEventTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.gate = roles.Gate(PEOPLE, set())
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write_change(self.wt, "p", "고침", record=REC_HEAD)
        self.changes = [{"key": "board/p", "stage": "검수 대기", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "pr": {"url": "https://github.com/o/r/pull/7"}, "videos": []},
                        {"key": "board/q", "stage": "design 검토", "where": {"worktree": self.wt, "branch": "feat/p"}},
                        {"key": "board/z", "stage": "종료", "where": {"worktree": None}},
                        {"key": "board/n", "stage": "구현 중", "where": {"worktree": None}},
                        {"key": "board/v", "stage": "검수 대기", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "videos": [{"id": "dEmoAAA-0_4", "label": "데모"}]},
                        {"key": "board/b", "stage": "구현 중", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "videoReq": {"state": "만드는 중", "at": "2026-12-08 03:00", "note": ""}}]

    def record(self):
        with open(os.path.join(self.wt, "openspec/changes/p/record.md"), encoding="utf-8") as f:
            return f.read()

    def test_request_writes_record_and_inbox(self):
        rows = [ev("video", "board/p", "", who="ux@example.invalid", at=AT)]   # 역할이 있으면 누구나 · 글 없어도 됨
        self.round(rows)
        self.assertEqual(rows[0][6], events.RESULT_VIDEO)
        rec = self.record()
        self.assertTrue(rec.startswith(REC_HEAD))
        self.assertIn("\n## 영상 요청\n\n- 영상 요청 · 2026-12-08 03:30 · UI/UX · (글 없음)\n", rec)
        self.assertEqual(self.changes[0]["videoReq"]["state"], "요청됨", "이 회차 스냅숏에 바로")
        [line] = self.inbox()
        self.assertEqual({k: line[k] for k in ("kind", "key", "status", "result", "role", "stage", "branch", "pr", "sentAt")},
                         {"kind": "video", "key": "board/p", "status": "받음", "result": events.RESULT_VIDEO, "role": "uiux",
                          "stage": "검수 대기", "branch": "feat/p", "pr": "https://github.com/o/r/pull/7", "sentAt": AT})
        self.assertNotIn("text", line, "글이 없으면 text 를 넣지 않음")
        self.assertEqual(os.path.normpath(line["path"]), os.path.join(self.wt, "openspec", "changes", "p", "record.md"))
        self.assertNotIn("@", json.dumps(line, ensure_ascii=False))
        # 요청이 걸려 있는 동안 다시 누르면 거절
        rows.append(ev("video", "board/p", "한 번 더", at="2026-12-08T03:31:00+09:00"))
        self.round(rows, H.NOW + 60)
        self.assertEqual(rows[1][6], events.VIDEO_BUSY % ("요청됨", "2026-12-08 03:30"))
        # 작업자가 못 만듦을 쓰면 다시 받음(덧붙일 말은 그대로 전함)
        with open(os.path.join(self.wt, "openspec/changes/p/record.md"), "a", encoding="utf-8") as f:
            f.write(textutil.video_state_line("2026-12-08T03:40:00+09:00", "못 만듦", "Docker 꺼짐") + "\n")
        self.changes[0]["videoReq"] = textutil.parse_video_request(self.record())
        rows.append(ev("video", "board/p", "휴대폰 화면도 넣어 주세요", at="2026-12-08T03:50:00+09:00"))
        self.round(rows, H.NOW + 120)
        self.assertEqual(rows[2][6], events.RESULT_VIDEO)
        self.assertIn("- 영상 · 2026-12-08 03:40 · 못 만듦 · Docker 꺼짐\n- 영상 요청 · 2026-12-08 03:50 · PO · 휴대폰 화면도 넣어 주세요\n",
                      self.record())
        self.assertEqual(self.inbox()[-1]["text"], "휴대폰 화면도 넣어 주세요")

    def test_refusals(self):
        rows = [ev("video", "board/q", "", at=AT),                     # 단계(구현 전)
                ev("video", "board/z", "", at=AT),                     # 종료
                ev("video", "board/v", "", at=AT),                     # 영상이 이미 있음
                ev("video", "board/b", "", at=AT),                     # 만드는 중
                ev("video", "board/n", "", at=AT),                     # 작업 트리 없음
                ev("video", "board/nope", "", at=AT),
                ev("video", "board/p", "", who="nobody@example.invalid", at=AT)]   # 역할 없음
        self.round(rows)
        self.assertEqual([r[6] for r in rows][:6], [
            events.NO_VIDEO_STAGE % "design 검토", events.NO_VIDEO_STAGE % "종료", events.HAS_VIDEO % 1,
            events.VIDEO_BUSY % ("만드는 중", "2026-12-08 03:00"), "실패: 작업 트리가 없음 — 채팅으로", "실패: 모르는 change"])
        self.assertTrue(rows[6][6].startswith("거절: 역할 없음"), rows[6][6])
        self.assertEqual(self.inbox(), [])
        self.assertNotIn("## 영상 요청", self.record())

    def test_drive_only_videos_count_as_made(self):
        """(2026-12-30) 드라이브에만 올린 영상도 이미 있는 것이다."""
        c = next(x for x in self.changes if x["key"] == "board/p")
        c["results"] = {"items": [{"kind": "video", "src": "drive", "id": "vidDrive0001", "name": "데모"}, {"kind": "video", "src": "drive", "id": "vidDrive0000", "name": "데모", "old": True}], "fixed": [], "none": ""}
        rows = [ev("video", "board/p", "", at=AT)]
        self.round(rows)
        self.assertEqual((rows[0][6], self.inbox()), (events.HAS_VIDEO % 1, []))


class SheetColumnTest(unittest.TestCase):
    def test_change_row_video_column(self):
        i = HEADERS[TAB_CHANGES].index("영상 만들기")
        self.assertEqual(HEADERS[TAB_CHANGES][i + 1:], ["유형", "요청자", "재작업", "작업 진행", "기다림", "구현 전 확인", "기존 설계", "영향 수준", "프롬프트", "결과물", "소식"])   # (v1.13 · v1.26 · v1.30 뒤에 덧붙임)
        base = {"key": "board/p", "name": "p", "stage": "검수 대기"}
        row = change_row(dict(base, videoReq={"state": "만드는 중", "at": "2026-12-08 03:35", "note": ""}))
        self.assertEqual(len(row), len(HEADERS[TAB_CHANGES]))
        self.assertEqual(row[i], "만드는 중 · 2026-12-08 03:35")
        self.assertEqual(change_row(base)[i], "없음")
        self.assertEqual(change_row(dict(base, videos=[{"id": "dEmoAAA-0_4", "label": "데모"}]))[i], "있음 · 1편")


if __name__ == "__main__":
    unittest.main()
