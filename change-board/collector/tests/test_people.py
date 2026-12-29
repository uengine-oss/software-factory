"""(v1.13) 사람 · 역할별 검수 성과 · 유형 · 재작업 · 영상 통계 — 계산(people.py) · 기계 꼴 줄(textutil) · 시트 탭 · 유형 칸(사람이 고른 값) ·
types.json · set-type.py · 「받은 사건」 처리 기록의 누가 · 보낸 때. 임시 상태 폴더 · 임시 git 저장소 · 가짜 시트로만 돈다."""
import json
import os
import subprocess
import sys
import unittest

import helpers as H
from changeboard import config, events, people, roles, textutil
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, SheetSync, TAB_CHANGES, TAB_REVIEWERS, TAB_STATS, load_json

T0 = H.NOW            # 2026-12-05 21:00 한국 시각
H1 = 3600
DAY = 86400
TOOLS = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools")


def at(t):
    return iso(t)


def change(key="notes/a", stage="종료", **kw):
    c = {"key": key, "repo": "o/" + key.split("/")[0], "repoShort": key.split("/")[0], "name": key.split("/")[1],
         "title": "제목 " + key, "stage": stage, "createdAt": at(T0 - 10 * DAY), "updatedAt": at(T0 - DAY),
         "pr": None, "videos": [], "videoReq": None, "rejections": {}, "archivedAt": None, "where": {}}
    c.update(kw)
    return c


def facts(**kw):
    f = {"typeLine": None, "follows": None, "source": "채팅", "feedback": [], "rr": None,
         "decisions": {"approvals": {}, "rejects": {}}, "videosNow": 0, "videosOld": 0, "prodFiles": None}
    f.update(kw)
    return f


def accept_rec(key, by, sent, result="병합됨 1a2b3c4 · archive openspec/changes/archive/x"):
    return {"kind": "accept", "key": key, "by": by, "sentAt": at(sent), "at": at(sent + 30), "result": result, "fp": "a" + key}


def fb_rec(key, by, sent):
    return {"kind": "feedback", "key": key, "by": by, "sentAt": at(sent), "at": at(sent + 20), "result": "피드백 받음 — record.md 에 덧붙임",
            "fp": "f%s%d" % (key, sent)}


class TypeTest(unittest.TestCase):
    def test_norm_type(self):
        self.assertEqual(people.norm_type("결함 수정"), "결함 수정")
        self.assertEqual(people.norm_type(" 결함수정 "), "결함 수정")
        for v in ("문서 · 영상", "문서·영상", "문서 • 영상", "문서", "영상"):
            self.assertEqual(people.norm_type(v), "문서 · 영상", v)
        for v in ("", None, "버그", "기능"):
            self.assertIsNone(people.norm_type(v), v)
        self.assertEqual(people.TYPES, ["결함 수정", "기능 추가", "개선", "운영", "문서 · 영상", "조사"])   # 옛 작업 보드와 같은 낱말

    def test_priority_sheet_then_proposal_then_file(self):
        files = {"notes/a": "개선"}
        self.assertEqual(people.resolve_type("notes/a", None, {}, files), ("개선", "types.json"))
        self.assertEqual(people.resolve_type("notes/a", "결함 수정", {}, files), ("결함 수정", "proposal"))
        self.assertEqual(people.resolve_type("notes/a", "결함 수정", {"notes/a": "운영"}, files), ("운영", "시트"))
        self.assertEqual(people.resolve_type("notes/a", "엉뚱", {}, {}), (None, None))     # 모르는 proposal 줄은 없는 것

    def test_sheet_edits_are_found_by_comparing_with_what_was_written(self):
        written = {"notes/a": "개선", "notes/b": "", "notes/c": "결함 수정"}
        ov = {"notes/c": "운영"}
        rows = [("notes/a", "결함 수정"), ("notes/b", ""), ("notes/c", ""), ("notes/d", "조사"), ("notes/a", "결함 수정")]
        changed = people.sheet_type_changes(rows, written, ov)
        # a: 사람이 고름 · b: 그대로 · c: 사람이 지움(자동으로) · d: 수집기가 아직 쓴 적 없는 행은 무시
        self.assertEqual(ov, {"notes/a": "결함 수정"})
        self.assertEqual(changed, ["notes/a", "notes/c"])
        self.assertEqual(people.sheet_type_changes([("notes/a", "엉뚱한 값")], written, ov), [])   # 모르는 글은 무시(사람이 고친 값 유지)
        self.assertEqual(ov, {"notes/a": "결함 수정"})

    def test_types_file_round_trip(self):
        with H.TempEnv():
            config.STATE_DIR = os.path.join(config.HOME, "state")
            people.save_types({"notes/b": "조사", "notes/a": "문서"})
            self.assertEqual(people.load_types(), {"notes/a": "문서 · 영상", "notes/b": "조사"})
            with open(people.types_file(), "w") as f:
                f.write('{"notes/a": "버그", "nokey": "개선", "notes/c": "개선"}')
            self.assertEqual(people.load_types(), {"notes/c": "개선"})

    def test_set_type_tool(self):
        with H.TempEnv() as env:
            st = os.path.join(env.root, "state")
            e = dict(os.environ, CHANGEBOARD_STATE_DIR=st)
            run = lambda *a: subprocess.run([sys.executable, os.path.join(TOOLS, "set-type.py")] + list(a), env=e,
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            p = run("notes/a", "결함 수정")
            self.assertEqual(p.returncode, 0, p.stderr)
            p = run("notes/b", "영상")
            self.assertIn("문서 · 영상", p.stdout)
            p = run("notes/c", "버그")
            self.assertEqual(p.returncode, 2)
            self.assertIn("모르는 유형", p.stderr)
            self.assertEqual(run("not a key", "개선").returncode, 2)
            with open(os.path.join(st, "types.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"notes/a": "결함 수정", "notes/b": "문서 · 영상"})
            p = run()
            self.assertIn("notes/a", p.stdout)
            self.assertIn("types.json 2줄", p.stdout)
            self.assertEqual(run("notes/a", "--clear").returncode, 0)
            with open(os.path.join(st, "types.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"notes/b": "문서 · 영상"})
            self.assertEqual(run("--types").stdout.split("\n")[:6], people.TYPES)


class LinesTest(unittest.TestCase):
    PROP = ("# 제목\n\n## 요청\n\n> 고쳐 주세요\n\n- 받은 때: 2026-12-09 10:00 · 받은 곳: 대시보드 · 민서\n- 유형: 결함 수정\n"
            "- 고치는 change: notes/old-thing\n\n## Why\n\n- 유형: 개선(이 절의 줄은 읽지 않음)\n")

    def test_proposal_lines(self):
        self.assertEqual(textutil.parse_type_line(self.PROP), "결함 수정")
        self.assertEqual(textutil.parse_follows(self.PROP), "notes/old-thing")
        self.assertEqual(textutil.parse_source(self.PROP), "대시보드 · 민서")
        self.assertIsNone(textutil.parse_follows(self.PROP.replace("notes/old-thing", "엉뚱한 글")))
        self.assertIsNone(textutil.parse_type_line("# x\n\n## Why\n\n- 유형: 개선\n"))

    def test_feedback_lines_and_review_request(self):
        rec = ("# 기록\n\n## 피드백\n\n- 2026-12-08T03:27:52+09:00 — 범위 밖도\n  - 반영함\n- 그냥 글\n\n## 한 일\n\n"
               "- 2026-12-08T04:00:00+09:00 — 다른 절\n\n```\n## 피드백\n- 2026-12-08T05:00:00+09:00 — 예시\n```\n\n## 피드백\n\n"
               "- 2026-12-08T06:00:00+09:00 — 둘째 절\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-07 11:10\n")
        self.assertEqual(textutil.parse_feedback_times(rec), ["2026-12-08T03:27:52+09:00", "2026-12-08T06:00:00+09:00"])
        self.assertEqual(iso(textutil.review_request_epoch(rec)), "2026-12-07T11:10:00+09:00")

    def test_production_files_line(self):
        self.assertIsNone(textutil.parse_prod_files("## 영상\n\n- 제작 파일은 지웠다(산문 — 약속한 꼴이 아님)\n"))
        self.assertEqual(textutil.parse_prod_files("## 영상\n\n- 제작 파일 삭제 · 2026-12-09 10:00 · 3곳 1.2GB\n"), "지움")
        self.assertEqual(textutil.parse_prod_files("- 제작 파일 삭제 · 2026-12-09 10:00\n- 제작 파일 남김 · 2026-12-09 11:00 · 다시 편집\n"), "남김")
        self.assertIsNone(textutil.parse_prod_files("```\n- 제작 파일 삭제 · 2026-12-09 10:00\n```\n"))
        self.assertIsNone(textutil.parse_prod_files("- 제작 파일 삭제 · \n"))

    def test_facts_from_docs(self):
        rec = ("## 영상\n\n- 데모: https://youtu.be/AAAAAAAAAAA\n- 구현 설명: https://youtu.be/BBBBBBBBBBB 이전 버전: https://youtu.be/CCCCCCCCCCC\n"
               "- 제작 파일 삭제 · 2026-12-09 10:00\n")
        f = people.facts_from_docs({"proposal.md": self.PROP, "record.md": rec})
        self.assertEqual((f["videosNow"], f["videosOld"], f["prodFiles"], f["typeLine"], f["follows"]),
                         (2, 1, "지움", "결함 수정", "notes/old-thing"))


class WilsonTest(unittest.TestCase):
    def test_examples_from_the_old_board(self):
        pct = lambda k, n: round(people.wilson_lower(k, n) * 100)   # noqa: E731
        self.assertEqual(pct(8, 10), 49)      # 승인 10 · 놓침 2
        self.assertEqual(pct(2, 2), 34)       # 승인 2 · 놓침 0
        self.assertEqual(pct(10, 10), 72)     # 승인 10 · 놓침 0
        self.assertIsNone(people.wilson_lower(0, 0))


class ReworkTest(unittest.TestCase):
    """재작업 한 번 = 결과가 나온 뒤 다시 일이 더해진 것(검수 중 · Accept 뒤 · 후속 change)."""

    def entry(self, c, f, evs=(), inbox=(), hist=None, commits=(), now=T0, chat=None, requests=None, qa=None, names=None):
        ctx = people.Context(events=list(evs), inbox=list(inbox), requests=requests or {}, qa=qa, names=names or people.Names(),
                             chat=chat or {}, commits=lambda c: list(commits), hist=hist or {}, now=now)
        return people.change_entry(c, f, ctx)

    def test_feedback_during_review_with_added_work_is_one_round(self):
        rr = T0 - 3 * DAY
        c = change(stage="검수 대기")
        e = self.entry(c, facts(rr=rr), evs=[fb_rec("notes/a", "민서", rr + H1), fb_rec("notes/a", "하윤", rr + 2 * H1)],
                       commits=[rr - DAY, rr + 3 * H1])
        self.assertEqual([(r["kind"], r["by"]) for r in e["rounds"]], [("검수 중", ["민서", "하윤"])])    # 일이 한 번 더해짐 = 한 회차
        self.assertEqual([a["act"] for a in e["acts"] if a["role"] == "피드백"], ["이슈", "이슈"])
        self.assertEqual(e["firstResultAt"], at(rr))

    def test_answered_only_is_not_rework(self):
        rr = T0 - 3 * DAY
        e = self.entry(change(stage="검수 대기"), facts(rr=rr), evs=[fb_rec("notes/a", "민서", rr + H1)], commits=[rr - DAY])
        self.assertEqual(e["rounds"], [])
        self.assertEqual([a["act"] for a in e["acts"] if a["role"] == "피드백"], ["이슈"])     # 결과에 낸 피드백 = 이슈(재작업은 아님)

    def test_feedback_before_result_is_steering(self):
        rr = T0 - DAY
        e = self.entry(change(stage="검수 대기"), facts(rr=rr), evs=[fb_rec("notes/a", "민서", rr - 5 * H1)], commits=[rr - H1])
        self.assertEqual(e["rounds"], [])
        self.assertEqual([a["act"] for a in e["acts"] if a["role"] == "피드백"], ["피드백"])   # 결과 전 = 방향을 잡는 말

    def test_commit_after_accept_does_not_count(self):
        rr, acc = T0 - 3 * DAY, T0 - 2 * DAY
        e = self.entry(change(), facts(rr=rr), evs=[fb_rec("notes/a", "민서", rr + H1), accept_rec("notes/a", "하윤", acc)],
                       inbox=[{"kind": "accept", "key": "notes/a", "status": "병합", "at": at(acc + 120)}], commits=[acc + H1])
        self.assertEqual(e["rounds"], [])
        self.assertEqual([(a["role"], a["name"], a["act"], a["at"]) for a in e["acts"] if a["act"] == "Accept"],
                         [("PO", "하윤", "Accept", at(acc + 120))])     # 끝난 때 = inbox 의 병합 줄

    def test_feedback_after_accept(self):
        acc = T0 - 5 * DAY
        e = self.entry(change(), facts(rr=acc - DAY), evs=[accept_rec("notes/a", "하윤", acc), fb_rec("notes/a", "민서", acc + DAY)])
        self.assertEqual([(r["kind"], r["by"]) for r in e["rounds"]], [("Accept 뒤", ["민서"])])
        self.assertEqual(e["endedAt"], at(acc + 30))

    def test_record_feedback_without_event_is_unknown(self):
        acc = T0 - 5 * DAY
        e = self.entry(change(), facts(rr=acc - DAY, feedback=[at(acc + DAY)]), evs=[accept_rec("notes/a", "하윤", acc)])
        self.assertEqual([(r["kind"], r["by"]) for r in e["rounds"]], [("Accept 뒤", ["알 수 없음"])])
        # 받은 사건과 같은 때의 record.md 줄은 하나로
        e = self.entry(change(), facts(rr=acc - DAY, feedback=[at(acc + DAY)]),
                       evs=[accept_rec("notes/a", "하윤", acc), fb_rec("notes/a", "민서", acc + DAY)])
        self.assertEqual([r["by"] for r in e["rounds"]], [["민서"]])

    def test_stage_history_withdraw_and_renew(self):
        t = T0 - 10 * DAY
        rr1, rr2 = t + H1, t + 30 * H1
        hist = {"changes": {"notes/a": {"log": [[at(t), "구현 중", ""], [at(rr1), "검수 대기", at(rr1)],
                                                [at(t + 5 * H1), "구현 중", ""],                       # 검수 요청을 거둠(피드백 없이)
                                                [at(t + 10 * H1), "검수 대기", at(t + 10 * H1)],
                                                [at(rr2), "검수 대기", at(rr2)]]}}}                     # 피드백 뒤 다시 검수 요청
        e = self.entry(change(stage="검수 대기"), facts(rr=rr2), evs=[fb_rec("notes/a", "민서", t + 20 * H1)], hist=hist)
        self.assertEqual([(r["kind"], r["by"], r["at"]) for r in e["rounds"]],
                         [("검수 중", [], at(t + 5 * H1)), ("검수 중", ["민서"], at(t + 20 * H1))])
        self.assertEqual(people.rounds_text(e["rounds"]).split("\n")[0], at(t + 5 * H1) + " · 검수 중 · 기록 없음")

    def test_withdraw_after_feedback_counts_once(self):
        t = T0 - 10 * DAY
        hist = {"changes": {"notes/a": {"log": [[at(t), "검수 대기", at(t)], [at(t + 5 * H1), "구현 중", ""]]}}}
        e = self.entry(change(stage="구현 중"), facts(), evs=[fb_rec("notes/a", "민서", t + 2 * H1)], hist=hist)
        self.assertEqual([(r["kind"], r["by"]) for r in e["rounds"]], [("검수 중", ["민서"])])

    def test_follow_up_change_counts_for_the_target(self):
        led = {"changes": {}}
        ents = [self.entry(change("notes/a", createdAt=at(T0 - 20 * DAY)), facts()),
                self.entry(change("notes/b", stage="구현 중", createdAt=at(T0 - DAY)), facts(follows="notes/a", source="대시보드 · 민서"))]
        people.update_ledger(led, ents, T0)
        allents = {e["key"]: e for e in people.all_entries(led)}
        self.assertEqual([(r["kind"], r["by"], r["ref"]) for r in allents["notes/a"]["rounds"]], [("후속 change", ["민서"], "notes/b")])
        self.assertEqual(allents["notes/b"]["rounds"], [])

    def test_feedback_on_ended_counts_once_as_follow_up(self):
        """(v1.19) 끝난 change 에 대시보드로 보낸 피드백(events.json ended)은 이슈로만 — 재작업은 그 피드백으로 만든 후속 change 하나."""
        acc = T0 - 5 * DAY
        fb = dict(fb_rec("notes/a", "민서", acc + DAY), ended=True, result="피드백 받음 — 끝난 change(종료) · 후속 change 로 이어 감")
        e = self.entry(change("notes/a", createdAt=at(T0 - 20 * DAY)), facts(rr=acc - DAY), evs=[accept_rec("notes/a", "하윤", acc), fb])
        self.assertEqual(e["rounds"], [])                                                     # 「Accept 뒤」로 세지 않음
        self.assertEqual([(a["name"], a["act"]) for a in e["acts"] if a["role"] == "피드백"], [("민서", "이슈")])
        led = {"changes": {}}
        follow = self.entry(change("notes/b", stage="구현 중", createdAt=at(acc + DAY + H1)), facts(follows="notes/a", source="대시보드 · 민서"))
        people.update_ledger(led, [e, follow], T0)
        allents = {x["key"]: x for x in people.all_entries(led)}
        self.assertEqual([(r["kind"], r["by"], r["ref"]) for r in allents["notes/a"]["rounds"]], [("후속 change", ["민서"], "notes/b")])
        # ended 가 없는 옛 기록(그 단계가 아니던 때 · v1.18 까지)은 그대로 「Accept 뒤」
        e = self.entry(change(), facts(rr=acc - DAY), evs=[accept_rec("notes/a", "하윤", acc), fb_rec("notes/a", "민서", acc + DAY)])
        self.assertEqual([r["kind"] for r in e["rounds"]], ["Accept 뒤"])
        # 후속 change 를 만들지 않고 답만 했으면 재작업 없음
        self.assertEqual(people.all_entries({"changes": {"notes/a": self.entry(change(), facts(rr=acc - DAY),
                                                                                evs=[accept_rec("notes/a", "하윤", acc), fb])}})[0]["rounds"], [])

    def test_requester(self):
        reqs = {"fp1": {"keys": ["notes/a"], "key": "notes/a"}}
        inbox = [{"kind": "propose", "fp": "fp1", "who": "minseo@example.invalid", "source": "대시보드 · 민서"}]
        e = self.entry(change(), facts(source="채팅"), inbox=inbox, requests=reqs)
        self.assertEqual((e["requester"], e["via"]), ("민서", "대시보드"))
        self.assertEqual((self.entry(change(), facts(source="채팅"))["requester"]), "채팅")
        e = self.entry(change(), facts(source="대시보드 · hayun"),
                       names=people.Names({"hayun@example.invalid": {"name": "하윤", "roles": ["po"]}}))
        self.assertEqual(e["requester"], "하윤")                          # 계정 이름 → 「역할」 탭 이름
        self.assertEqual(self.entry(change(), facts(source=None))["requester"], "알 수 없음")

    def test_accept_sources(self):
        c = change(pr={"state": "MERGED", "mergedAt": at(T0 - DAY)})
        self.assertEqual([(a["name"], a["at"]) for a in self.entry(c, facts())["approvals"]], [("알 수 없음", at(T0 - DAY))])
        self.assertEqual([(a["name"], a["at"]) for a in self.entry(c, facts(), chat={"notes/a": T0 - DAY + 60})["approvals"]],
                         [("채팅", at(T0 - DAY + 60))])
        refused = accept_rec("notes/a", "하윤", T0 - 2 * DAY, result="거절: 아직 검수 대기가 아님(구현 중)")
        self.assertEqual([a["name"] for a in self.entry(c, facts(), evs=[refused])["approvals"]], ["알 수 없음"])

    def test_video_and_marketing(self):
        qa = {"items": {"Q-1": {"id": "Q-1", "class": "마케팅", "status": "답하는 중", "change": "notes/a", "at": at(T0)}}}
        e = self.entry(change(videoReq={"state": "못 만듦", "at": "x"}), facts(videosNow=0, videosOld=2, prodFiles="지움"), qa=qa)
        self.assertEqual(e["video"], {"now": 0, "old": 2, "req": "못 만듦", "marketing": "만드는 중", "files": "지움"})
        self.assertEqual(people.video_text(e["video"]), "0편 · 이전 2 · 요청 못 만듦 · 마케팅 만드는 중 · 제작 파일 지움")
        self.assertEqual(people.video_text({}), "0편 · 이전 0 · 요청 없음 · 마케팅 안 정함 · 제작 파일 모름")


class ReviewerTest(unittest.TestCase):
    """역할별 검수자 평가 — 승인 · 놓침 · 잡아냄 · 지켜보는 중 · 유지율 · 잡아낸 비율 · 점수(윌슨 하한)."""

    def ent(self, key, approvals=(), rounds=(), rejects=()):
        return {"key": key, "approvals": [{"role": r, "name": n, "at": at(t)} for r, n, t in approvals],
                "rounds": [{"at": at(t), "kind": "검수 중", "by": list(by), "ref": None} for t, by in rounds],
                "rejects": [{"role": r, "name": n, "at": at(t), "caught": c} for r, n, t, c in rejects]}

    def rows(self, ents, names=None, now=T0):
        return {(r["name"], r["role"]): r for r in people.reviewer_stats(ents, now, names)}

    def test_escape_own_issue_caught_and_watching(self):
        t = T0 - 40 * DAY
        ents = [
            # a: 하윤이 proposal 승인 · 민서가 spec 승인 → 10일 뒤 지우의 이슈로 재작업 = 둘 다 놓침, 지우는 잡아냄
            self.ent("notes/a", [("PO", "하윤", t), ("비즈니스", "민서", t + DAY)], [(t + 10 * DAY, ["지우"])]),
            # b: 하윤이 Accept → 3일 뒤 자기 이슈로 재작업 = 놓침 아님(잡아냄)
            self.ent("notes/b", [("PO", "하윤", t)], [(t + 3 * DAY, ["하윤"])]),
            # c: 하윤 Accept → 20일 뒤 재작업 = 14일 밖(놓침 아님)
            self.ent("notes/c", [("PO", "하윤", t)], [(t + 20 * DAY, [])]),
            # d: 하윤 Accept 이틀 전(지켜보는 중)
            self.ent("notes/d", [("PO", "하윤", T0 - 2 * DAY)]),
            # e: 같은 회차에 proposal 승인 + Accept = 승인 한 번
            self.ent("notes/e", [("PO", "하윤", t), ("PO", "하윤", t + 2 * DAY)]),
            # f: 이름 없는 병합
            self.ent("notes/f", [("PO", "알 수 없음", t)], [(t + DAY, [])]),
            # g: 아키텍트 민서의 design 거절이 고쳐짐 = 잡아냄
            self.ent("notes/g", [("아키텍트", "민서", t + 2 * DAY)], rejects=[("아키텍트", "민서", t + DAY, True), ("아키텍트", "민서", t, False)]),
        ]
        r = self.rows(ents)
        po = r[("하윤", "PO")]
        self.assertEqual((po["approvals"], po["escaped"], po["caught"], po["watching"]), (5, 1, 1, 1))
        self.assertAlmostEqual(po["held"], 0.8)
        self.assertAlmostEqual(po["catchRate"], 0.5)
        self.assertAlmostEqual(po["score"], people.wilson_lower(4, 5))
        biz = r[("민서", "비즈니스")]
        self.assertEqual((biz["approvals"], biz["escaped"], biz["caught"]), (1, 1, 0))
        arch = r[("민서", "아키텍트")]                                   # 한 사람이 여러 역할이면 줄을 나눔
        self.assertEqual((arch["approvals"], arch["escaped"], arch["caught"]), (1, 0, 1))
        self.assertEqual(arch["last"], at(t + 2 * DAY))
        ji = r[("지우", "PO")]                                           # 승인 없이 잡아냄만(역할을 모르면 PO 줄)
        self.assertEqual((ji["approvals"], ji["caught"], ji["score"], ji["held"], ji["catchRate"]), (0, 1, None, None, 1.0))
        unk = r[("알 수 없음", "PO")]
        self.assertTrue(unk["unknown"])
        self.assertEqual((unk["approvals"], unk["escaped"], unk["score"], unk["held"]), (1, 1, None, None))
        order = [(x["name"], x["role"]) for x in people.reviewer_stats(ents, T0)]
        self.assertEqual(order[-1], ("알 수 없음", "PO"))                 # 알 수 없음은 맨 뒤

    def test_caught_row_follows_the_roles_tab(self):
        names = people.Names({"m@example.invalid": {"name": "민서", "roles": ["uiux"]}})
        r = self.rows([self.ent("notes/a", rounds=[(T0 - DAY, ["민서"])])], names)
        self.assertIn(("민서", "비즈니스"), r)

    def test_rows_and_text(self):
        stats = people.reviewer_stats([self.ent("notes/a", [("PO", "하윤", T0 - 30 * DAY)])], T0)
        rows = people.reviewer_rows(stats)
        self.assertEqual(rows[0][:6], ["하윤", "PO", 1, 0, 0, 0])
        self.assertEqual((rows[0][6], rows[0][8]), (1.0, round(people.wilson_lower(1, 1), 4)))
        self.assertEqual(rows[1], [""] * len(people.REVIEWER_HEADER))         # 빈 줄 뒤 읽는 법
        self.assertTrue(rows[2][0].startswith("읽는 법"))
        txt = people.summary([{"key": "notes/a", "type": "개선", "rounds": [], "firstResultAt": at(T0), "video": {"now": 1, "files": "지움"}}], stats)
        self.assertIn("개선", txt)
        self.assertIn("하윤", txt)


class HistoryTest(unittest.TestCase):
    def test_record_only_changes(self):
        hist = {"version": 1, "changes": {}}
        cs = [change(stage="검수 대기")]
        self.assertTrue(people.record_history(hist, cs, {"notes/a": {"rr": T0 - H1}}, T0))
        self.assertFalse(people.record_history(hist, cs, {"notes/a": {"rr": T0 - H1}}, T0 + 60))
        cs[0]["stage"] = "구현 중"
        self.assertTrue(people.record_history(hist, cs, {"notes/a": {}}, T0 + 120))
        self.assertEqual([r[1:] for r in hist["changes"]["notes/a"]["log"]], [["검수 대기", at(T0 - H1)], ["구현 중", ""]])
        self.assertTrue(people.record_history(hist, [], {}, T0 + 200 * DAY))     # 오래 안 보이면 지움
        self.assertEqual(hist["changes"], {})


class EventsByTest(unittest.TestCase):
    """(v1.13) 「받은 사건」 처리 기록에 누가(「역할」 탭 이름 · 없으면 계정 @ 앞) · 보낸 때 — 옛 기록은 시트 줄로 채움."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()

    def tearDown(self):
        self.env.__exit__()

    def test_new_and_old_records(self):
        gate = roles.Gate({"po@example.invalid": {"name": "하윤", "roles": ["po"]}}, set())
        rows = [["2026-12-05T20:00:00+09:00", "po@example.invalid", "board/x", "hold", "", "", ""]]
        proc = events.Processor([{"short": "board", "repo": None, "paths": []}], [], now=T0, gate=gate)
        proc.run(rows)
        rec = list(proc.events["processed"].values())[0]
        self.assertEqual((rec["by"], rec["sentAt"]), ("하윤", "2026-12-05T20:00:00+09:00"))
        self.assertNotIn("@", json.dumps(proc.events, ensure_ascii=False))
        old = {"fp0": {"kind": "accept", "key": "board/x", "at": "t", "result": "병합됨 1"}}
        fps = ["fp0"]
        n = events.backfill_people(old, [["2026-12-01T10:00:00+09:00", "nobody@example.invalid", "board/x", "accept", "", "t", "병합됨 1"]], fps, gate)
        self.assertEqual((n, old["fp0"]["by"], old["fp0"]["sentAt"]), (1, "nobody", "2026-12-01T10:00:00+09:00"))
        self.assertEqual(events.backfill_people(old, [["x", "y", "", "", "", "", ""]], fps, gate), 0)    # 이미 있으면 그대로


class GitTest(unittest.TestCase):
    """채팅 승인 커밋 · change 폴더 커밋(병합 · archive 커밋은 뺌) — 임시 git 저장소."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.write_change(self.repo, "foo", "푸")
        H.commit_all(self.repo, "foo 시작")
        H.write(os.path.join(self.repo, "openspec/changes/foo/record.md"), "# 기록\n")
        H.commit_all(self.repo, "foo: 기록")
        os.makedirs(os.path.join(self.repo, "openspec/changes/archive"), exist_ok=True)
        H.git(self.repo, "mv", "openspec/changes/foo", "openspec/changes/archive/2026-12-05-foo")
        H.commit_all(self.repo, "openspec: archive foo (채팅 승인 2026-12-05)")
        self.sha = H.git(self.repo, "rev-parse", "HEAD").strip()
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.cache = {"bases": {self.repo: ["main", self.sha]}}

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def test_chat_accepts(self):
        got = people.chat_accepts(self.repos, self.cache, T0 + 400 * DAY)
        self.assertEqual(list(got), ["board/foo"])
        self.assertIn("%s|%s" % (self.repo, self.sha), self.cache["chatAccepts"])

    def test_folder_commits_skip_archive(self):
        fc = people.FolderCommits(self.cache, self.repos)
        c = change("board/foo", archivePath="openspec/changes/archive/2026-12-05-foo")
        times = fc(c)
        self.assertEqual(len(times), 2)                                   # 시작 · 기록(archive 커밋은 뺌)
        fc.prune()
        self.assertEqual(len(self.cache["folderCommits"]), 1)


class RunOnceTest(unittest.TestCase):
    """run_once 끝까지: 스냅숏 type · requester · rework · stats · reviewers, 시트 「통계」 · 「검수자 평가」, 「유형」 칸을 사람이 고르면 이김."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.commit_all(self.repo, "main")
        wt = os.path.join(self.env.root, "wt-a")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/a", wt)
        H.write_change(wt, "a", "에이", record="# 기록\n\n- 한 일\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-05 10:00\n")
        prop = os.path.join(wt, "openspec/changes/a/proposal.md")
        with open(prop, encoding="utf-8") as f:
            body = f.read()
        with open(prop, "w", encoding="utf-8") as f:
            f.write(body.replace("받은 곳: 채팅\n", "받은 곳: 채팅\n- 유형: 개선\n"))
        H.commit_all(wt, "a")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.logs = []
        os.makedirs(config.STATE_DIR, exist_ok=True)
        people.save_types({"board/a": "조사"})

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def rows(self, tab):
        g = self.client.grid(tab)
        return [dict(zip(g[0], r)) for r in g[1:]]

    def test_round_trip(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        snap = load_json(config.SNAPSHOT_FILE, {})
        c = snap["changes"][0]
        self.assertEqual((c["stage"], c["type"], c["typeFrom"], c["requester"], c["rework"]), ("검수 대기", "개선", "proposal", "채팅", 0))
        self.assertNotIn("_facts", c)
        self.assertEqual([e["key"] for e in snap["stats"]], ["board/a"])
        self.assertEqual(snap["reviewers"], [])
        row = self.rows(TAB_CHANGES)[0]
        self.assertEqual((row["유형"], row["요청자"], row["재작업"]), ("개선", "채팅", 0))
        st = self.rows(TAB_STATS)[0]
        self.assertEqual((st["key"], st["유형"], st["요청자"], st["재작업"]), ("board/a", "개선", "채팅", ""))
        self.assertTrue(st["사람"].startswith("등록 · 채팅 · 요청 · "))
        self.assertEqual(self.client.grid(TAB_REVIEWERS)[0], people.REVIEWER_HEADER)
        self.assertTrue(os.path.isfile(people.stages_file()))
        self.assertTrue(os.path.isfile(people.ledger_file()))
        # 사람이 「유형」 칸을 「결함 수정」으로 고름 → 다음 회차에 그 값이 이김(proposal 줄 · types.json 보다)
        col = HEADERS[TAB_CHANGES].index("유형") + 1
        self.client.sheets[TAB_CHANGES]["cells"][(2, col)] = "결함 수정"
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        c = load_json(config.SNAPSHOT_FILE, {})["changes"][0]
        self.assertEqual((c["type"], c["typeFrom"]), ("결함 수정", "시트"))
        self.assertEqual(self.rows(TAB_CHANGES)[0]["유형"], "결함 수정")
        self.assertEqual(self.rows(TAB_STATS)[0]["유형 출처"], "시트")
        self.assertTrue(any("시트에서 고른 유형: 1건" in x for x in self.logs))
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)    # 그대로 남음
        self.assertEqual(load_json(config.SNAPSHOT_FILE, {})["changes"][0]["type"], "결함 수정")
        # 사람이 칸을 비우면 자동(proposal 줄)으로 돌아감
        self.client.sheets[TAB_CHANGES]["cells"][(2, col)] = ""
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 180)
        c = load_json(config.SNAPSHOT_FILE, {})["changes"][0]
        self.assertEqual((c["type"], c["typeFrom"]), ("개선", "proposal"))

    def test_no_sheet_uses_types_file_and_keeps_board_working(self):
        prop = os.path.join(self.env.root, "wt-a", "openspec/changes/a/proposal.md")
        with open(prop, encoding="utf-8") as f:
            body = f.read()
        with open(prop, "w", encoding="utf-8") as f:
            f.write(body.replace("- 유형: 개선\n", ""))
        run_once(self.repos, use_sheet=False, log=self.logs.append, now=T0)
        c = load_json(config.SNAPSHOT_FILE, {})["changes"][0]
        self.assertEqual((c["type"], c["typeFrom"]), ("조사", "types.json"))

    def test_stats_command(self):
        run_once(self.repos, use_sheet=False, log=self.logs.append, now=T0)
        p = subprocess.run([sys.executable, os.path.join(config.COLLECTOR_DIR, "collect.py"), "stats"],
                           env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("유형별", p.stdout)
        self.assertIn("검수자 평가", p.stdout)
        p = subprocess.run([sys.executable, os.path.join(config.COLLECTOR_DIR, "collect.py"), "stats", "--json"],
                           env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR), stdout=subprocess.PIPE, text=True)
        self.assertEqual([e["key"] for e in json.loads(p.stdout)["stats"]], ["board/a"])

    def test_people_failure_does_not_stop_the_round(self):
        orig = people.change_entry
        people.change_entry = lambda *a: (_ for _ in ()).throw(RuntimeError("시험"))
        try:
            run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        finally:
            people.change_entry = orig
        self.assertTrue(any("사람 통계 실패" in x for x in self.logs))
        self.assertEqual(self.rows(TAB_CHANGES)[0]["key"], "board/a")


if __name__ == "__main__":
    unittest.main()
