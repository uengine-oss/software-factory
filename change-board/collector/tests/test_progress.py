"""(v1.26) 작업 진행 거울 — changeboard/progress.py.

보는 것: 색인(어느 작업 트리를 훅에 넘기나) · 요약(마지막 움직임 · 최근 일 · 마지막 시험 · 사진 수 · 「멈춘 듯」) · 「작업 진행」 칸 글 ·
사진 묶어 올리기(10분 간격 · 한 번 4장 · change 하나 40장 · 실패 · 바뀐 사진만 · 작업 트리 밖 · 큰 파일) · 한 회차(cycle) · 정리 ·
수집기 한 바퀴(run_once)에서 시트 칸까지.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import helpers as H  # noqa: E402
from changeboard import config, progress  # noqa: E402
from changeboard import progress_event as pe  # noqa: E402
from changeboard.sheet import HEADERS, TAB_CHANGES, change_row  # noqa: E402

NOW = H.NOW
MIN = 60


def ch(key, stage="구현 중", wt=None, branch=None, updated="2026-12-05T20:00:00+09:00", title="제목"):
    short, name = key.split("/", 1)
    return {"key": key, "repoShort": short, "name": name, "title": title, "stage": stage, "updatedAt": updated,
            "where": {"worktree": wt, "branch": branch if branch is not None else "feat/" + name}}


def ev(ts, tool, what=None, **kw):
    d = {"t": "x", "ts": ts, "tool": tool}
    if what is not None:
        d["what"] = what
    d.update(kw)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.pdir = config.progress_dir()
        os.makedirs(self.pdir, exist_ok=True)
        self.wt = os.path.join(self.root, "wt")
        os.makedirs(self.wt)
        self.saved = {k: os.environ.get(k) for k in ("CHANGEBOARD_ATTACH",)}
        self.logs = []

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.env.__exit__()

    def log(self, m):
        self.logs.append(m)

    def put_events(self, key, events):
        with open(os.path.join(self.pdir, pe.file_name(key)), "w", encoding="utf-8") as f:
            for e in events:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")

    def image(self, rel, data=b"\x89PNG fake", mtime=None):
        p = os.path.join(self.wt, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        if mtime:
            os.utime(p, (mtime, mtime))
        return p


class IndexTest(Base):
    def test_entries_skip_ended_main_and_tmp_and_order_by_branch(self):
        tmp = os.path.join(config.tmp_worktrees_dir(), "x")
        main = os.path.join(self.root, "main-checkout")
        changes = [
            ch("board/a-thing", wt=self.wt, branch="feat/b-thing", updated="2026-12-05T20:00:00+09:00"),
            ch("board/b-thing", wt=self.wt, branch="feat/b-thing", updated="2026-12-05T10:00:00+09:00"),
            ch("board/c-done", stage="종료", wt=os.path.join(self.root, "c")),
            ch("board/d-drop", stage="버림", wt=os.path.join(self.root, "d")),
            ch("board/e-main", wt=main, branch="main"),
            ch("board/f-tmp", wt=tmp),
            ch("board/g-nowt", wt=None),
            ch("notes/h-notes", wt=os.path.join(self.root, "notes-wt"), stage="검수 대기"),
        ]
        repos = [{"short": "board", "tests": ["node dashboard/tools/test.mjs"]}, {"short": "notes", "tests": []}]
        got = progress.index_entries(changes, repos)
        self.assertEqual([g["path"] for g in got], sorted([self.wt, os.path.join(self.root, "notes-wt")]))
        mine = next(g for g in got if g["path"] == self.wt)
        self.assertEqual([c["key"] for c in mine["changes"]], ["board/b-thing", "board/a-thing"], "가지 이름 끝이 그 change 인 것 먼저")
        self.assertEqual(mine["changes"][0], {"key": "board/b-thing", "file": "board__b-thing.jsonl", "dir": "openspec/changes/b-thing"})
        self.assertEqual(mine["tests"], ["node dashboard/tools/test.mjs"])
        self.assertNotIn("tests", next(g for g in got if g["path"] != self.wt))

    def test_realpath_recorded_and_write_only_when_changed(self):
        link = os.path.join(self.root, "wt-link")
        os.symlink(self.wt, link)
        changes = [ch("board/x", wt=link)]
        self.assertTrue(progress.write_index(changes, [], NOW))
        idx = pe.load_index(self.pdir)
        self.assertEqual(idx["worktrees"][0]["real"], os.path.realpath(self.wt))
        self.assertFalse(progress.write_index(changes, [], NOW + 60), "같으면 다시 쓰지 않음")
        self.assertTrue(progress.write_index([], [], NOW + 120))
        self.assertEqual(pe.load_index(self.pdir)["worktrees"], [])

    def test_index_drives_the_hook(self):
        """수집기가 쓴 색인으로 훅이 그 change 파일에 쓴다(작업 트리 → change 를 한 곳에서만 정함)."""
        progress.write_index([ch("board/x", wt=self.wt)], [], NOW)
        raw = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Write", "cwd": self.wt,
                          "tool_input": {"file_path": os.path.join(self.wt, "e2e", "a.png")}}).encode()
        pe.run(raw, env={"CHANGEBOARD_PROGRESS_DIR": self.pdir, "HOME": self.root}, now=NOW)
        evs = progress.read_events(os.path.join(self.pdir, "board__x.jsonl"))
        self.assertEqual([(e["tool"], e["what"], e.get("media")) for e in evs], [("Write", "e2e/a.png", True)])


class SummaryTest(Base):
    def events(self):
        return [
            ev(NOW - 50 * MIN, "Read", "src/a.py"),
            ev(NOW - 40 * MIN, "Bash", "python3", exit=1, fail=True, test="python3 -m unittest", texit=1),
            ev(NOW - 30 * MIN, "Edit", "src/a.py"),
            ev(NOW - 20 * MIN, "Read", "e2e/shot-1.png", media=True),
            ev(NOW - 15 * MIN, "Bash", "python3", exit=0, test="python3 -m unittest", texit=0, agent="general-purpose"),
            ev(NOW - 12 * MIN, "Grep"),
            ev(NOW - 11 * MIN, "Write", "out/demo.mp4", media=True),
            ev(NOW - 10 * MIN, "Bash", "git", exit=0, commit="진행 훅 · 시트 칸", push=True),
            ev(NOW - 9 * MIN, "Read", "e2e/shot-1.png", media=True),
            ev(NOW - 8 * MIN, "Agent", "general-purpose"),
            ev(NOW - 7 * MIN, "Bash", "npm", bg=True),
            ev(NOW - 6 * MIN, "Glob"),
        ]

    def test_summary_fields(self):
        p = progress.summarize(self.events(), "구현 중", NOW)
        self.assertEqual(p["lastAt"], "2026-12-05T20:54:00+09:00")
        self.assertEqual(p["events"], 12)
        self.assertEqual([r["text"] for r in p["recent"]], [
            "실행 npm · 배경 실행", "서브 에이전트 general-purpose", "사진 봄 e2e/shot-1.png", "커밋 「진행 훅 · 시트 칸」 · push", "씀 out/demo.mp4",
            "시험 python3 -m unittest · 통과", "사진 봄 e2e/shot-1.png", "고침 src/a.py"])
        self.assertEqual(len(p["recent"]), config.PROGRESS_RECENT)
        self.assertEqual(p["test"]["cmd"], "python3 -m unittest")
        self.assertEqual((p["test"]["exit"], p["test"]["state"], p["test"]["ok"]), (0, "통과", True))
        self.assertEqual(p["media"]["count"], 2, "같은 사진을 두 번 봐도 한 장")
        self.assertEqual(p["media"]["images"], 1)
        self.assertEqual(p["media"]["latest"], "e2e/shot-1.png")
        self.assertFalse(p["stale"])

    def test_last_test_wins_and_failure_state(self):
        evs = self.events()[:2]
        p = progress.summarize(evs, "구현 중", NOW)
        self.assertEqual((p["test"]["state"], p["test"]["ok"]), ("실패(끝 코드 1)", False))
        p = progress.summarize([ev(NOW, "Bash", "pytest", int=True, test="pytest")], "구현 중", NOW)
        self.assertEqual(p["test"]["state"], "중단")
        # `시험 | tail` 처럼 훅이 시험의 끝 코드를 못 정한 경우(texit 없음) — 호출이 0 이어도 통과로 단정하지 않음
        p = progress.summarize([ev(NOW, "Bash", "python3", exit=0, test="python3 -m unittest")], "구현 중", NOW)
        self.assertEqual((p["test"]["state"], p["test"]["ok"], p["test"]["exit"]), ("끝 코드 모름", False, None))
        self.assertIn("시험 python3 -m unittest · 끝 코드 모름", progress.progress_text(p))

    def test_stale_only_when_implementing_and_quiet_30_min(self):
        evs = [ev(NOW - 31 * MIN, "Edit", "a.py")]
        self.assertTrue(progress.summarize(evs, "구현 중", NOW)["stale"])
        self.assertFalse(progress.summarize([ev(NOW - 29 * MIN, "Edit", "a.py")], "구현 중", NOW)["stale"])
        self.assertFalse(progress.summarize(evs, "검수 대기", NOW)["stale"], "검수 대기는 조용한 게 정상")
        self.assertFalse(progress.summarize([], "구현 중", NOW)["stale"], "진행 파일이 없으면(훅 전) 멈춘 듯도 없음")
        self.assertIsNone(progress.summarize([], "검수 대기", NOW))

    def test_cell_text(self):
        up = {"files": {"e2e/shot-1.png": {"id": "FILEid_123-x", "ts": NOW - 9 * MIN, "at": NOW}}, "thumb": "e2e/shot-1.png",
              "folder": "https://drive.google.com/drive/folders/FOLDERid"}
        p = progress.summarize(self.events() + [ev(NOW - 5 * MIN, "Bash", "git", exit=0, commit="토큰 ghp_abcdefghijklmnopqrstuvwxyz0123456789 실수")],
                               "구현 중", NOW + 40 * MIN, up)
        text = progress.progress_text(p)
        lines = text.split("\n")
        self.assertEqual(lines[0], "마지막 움직임 2026-12-05 20:55 · 멈춘 듯(30분 넘게 움직임 없음)")
        self.assertEqual(lines.pop(1), "지금 하는 일 2026-12-05 20:55 · 커밋 「토큰 [비밀값 가림] 실수」")
        self.assertEqual(lines.pop(1), "계획 보고 없음 · 첫 움직임 2026-12-05 20:10")
        self.assertEqual(lines[1], "시험 python3 -m unittest · 통과 · 2026-12-05 20:45")
        self.assertEqual(lines[2], "사진 · 영상 2 · 드라이브에 올림 1")
        self.assertEqual(lines[3], "드라이브 https://drive.google.com/drive/folders/FOLDERid")
        self.assertEqual(lines[4], "썸네일 FILEid_123-x · e2e/shot-1.png")
        self.assertTrue(lines[5].startswith("- 20:55 커밋 「토큰 "), lines[5])
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz0123456789", text, "비밀값 꼴은 가림")
        self.assertEqual(len([x for x in lines if x.startswith("- ")]), config.PROGRESS_RECENT)
        sub = progress.progress_text(progress.summarize(self.events()[:5], "구현 중", NOW))
        self.assertIn("- 20:45 [general-purpose] 시험 python3 -m unittest · 통과", sub, "서브 에이전트 일은 [종류] 를 앞에")
        self.assertNotIn(self.root, text)
        self.assertEqual(progress.progress_text(None), "")

    def test_now_prefers_the_words_the_agent_wrote(self):
        evs = [ev(NOW - 9 * MIN, "Bash", "sed", exit=0, desc="카드 그리는 코드 읽기", agent="general-purpose"),
               ev(NOW - 8 * MIN, "Edit", "app.js"), ev(NOW - 7 * MIN, "Bash", "cat", exit=0)]
        p = progress.summarize(evs, "구현 중", NOW)
        self.assertEqual(p["now"], {"at": "2026-12-05T20:51:00+09:00", "text": "카드 그리는 코드 읽기", "agent": "general-purpose"})
        self.assertIn("지금 하는 일 2026-12-05 20:51 · [general-purpose] 카드 그리는 코드 읽기", progress.progress_text(p).split("\n"))
        # 설명 글이 10분 넘게 묵었으면 그 뒤에 한 일
        late = evs[:1] + [ev(NOW + 5 * MIN, "Edit", "app.js"), ev(NOW + 6 * MIN, "Bash", "cat", exit=0)]
        self.assertEqual(progress.summarize(late, "구현 중", NOW + 6 * MIN)["now"]["text"], "고침 app.js")
        # 묵은 설명 글 뒤에 설명 없는 명령뿐이면 옛 글로 되돌아가지 않는다
        self.assertIsNone(progress.summarize(evs[:1] + [ev(NOW + 5 * MIN, "Bash", "cat", exit=0)], "구현 중", NOW + 6 * MIN)["now"])
        # 할 일 목록의 지금 항목
        self.assertEqual(progress.summarize([ev(NOW, "TodoWrite", todo="카드 고치는 중")], "구현 중", NOW)["now"]["text"], "카드 고치는 중")
        # 시험은 결과를 알 때만 결과를 붙인다
        one = lambda **k: progress.event_text(ev(NOW, "Bash", "node", test="node --test", **k))
        self.assertEqual(one(desc="화면 시험", texit=0), "화면 시험 · 시험 통과")
        self.assertEqual(one(desc="화면 시험", texit=1), "화면 시험 · 시험 실패(끝 코드 1)")
        self.assertEqual(one(desc="화면 시험", exit=0), "화면 시험")
        self.assertEqual(one(exit=0), "시험 node --test")

    def test_old_lines_without_words_are_folded(self):
        """훅 v1.26 이 남긴 옛 줄(설명 글 없음) — 잇단 명령은 한 줄로, 같은 일은 ×N."""
        evs = [ev(NOW - 20 * MIN, "Edit", "a.py"), ev(NOW - 19 * MIN, "Edit", "a.py")]
        evs += [ev(NOW - (18 - i) * MIN, "Bash", w, exit=0) for i, w in enumerate(["cat", "sed", "cat", "grep", "ls", "cat"])]
        evs += [ev(NOW - 11 * MIN, "Read", "b.py")]
        p = progress.summarize(evs, "구현 중", NOW)
        self.assertEqual([r["text"] for r in p["recent"]], ["설명 없는 명령 6번(cat 3 · grep 1 · ls 1 …)", "고침 a.py ×2"])
        self.assertEqual(p["now"]["text"], "고침 a.py", "뜻 없는 명령은 지금 하는 일이 되지 않음")
        only = progress.summarize(evs[2:5], "구현 중", NOW)
        self.assertIsNone(only["now"])
        self.assertNotIn("지금 하는 일", progress.progress_text(only))
        # 설명 글이 있는 cat 은 묶지 않는다
        self.assertEqual([r["text"] for r in progress.timeline([ev(NOW, "Bash", "cat", desc="설계 읽기"), ev(NOW, "Bash", "cat")], 8)], ["실행 cat", "설계 읽기"])

    def test_no_hook_data_shows_what_is_known(self):
        p = progress.summarize([], "구현 중", NOW, None, {"at": "2026-12-05T18:00:00+09:00", "subject": "키 sk-proj-Abc123Def456Ghi789 정리"}, (3, 8))
        self.assertEqual(progress.progress_text(p), "진행 기록 없음\n마지막 커밋 2026-12-05 18:00 · 키 [비밀값 가림] 정리\n체크 3/8")
        self.assertEqual(progress.progress_text(progress.summarize([], "구현 중", NOW)), "진행 기록 없음")

    def test_cycle_fills_commit_and_tasks(self):
        a, b, c = ch("board/a", wt=self.wt), ch("board/b"), ch("board/c", stage="검수 대기")
        a["where"]["lastCommit"] = {"at": "2026-12-05T18:00:00+09:00", "subject": "훅 고침"}
        a["docs"] = {"tasks": (1, 4)}
        self.put_events("board/a", [ev(NOW, "Bash", "cat", desc="읽기")])
        progress.cycle([a, b, c], [], NOW, self.log)
        self.assertEqual((a["progress"]["now"]["text"], a["progress"]["commit"]["subject"], a["progress"]["tasks"]), ("읽기", "훅 고침", {"done": 1, "total": 4}))
        self.assertEqual((b["progress"]["events"], b["progress"]["lastAt"]), (0, None))
        self.assertIsNone(c["progress"])

    def test_cell_does_not_change_as_time_passes(self):
        """마지막 움직임은 시각으로만 — 새 줄이 없으면 칸 글이 그대로라 시트 행을 다시 쓰지 않는다(멈춘 듯이 켜질 때까지)."""
        evs = self.events()
        a = progress.progress_text(progress.summarize(evs, "구현 중", NOW))
        b = progress.progress_text(progress.summarize(evs, "구현 중", NOW + 20 * MIN))
        self.assertEqual(a, b)
        c = progress.progress_text(progress.summarize(evs, "구현 중", NOW + 30 * MIN))
        self.assertNotEqual(a, c, "멈춘 듯이 켜지면 한 번 바뀐다")

    def test_snapshot_side_is_masked_too(self):
        """스냅숏(미리 보기판)에도 가린 글만 — 시트 칸만 가리지 않는다."""
        p = progress.summarize([ev(NOW, "Bash", "git", exit=0, commit="토큰 ghp_abcdefghijklmnopqrstuvwxyz0123456789 · a@b.example")], "구현 중", NOW,
                               {"fail": {"at": NOW, "why": "끝 코드 1 · key=sk-proj-Abc123Def456Ghi789"}})
        dump = json.dumps(p, ensure_ascii=False)
        for bad in ("ghp_abcdefghijklmnopqrstuvwxyz0123456789", "a@b.example", "sk-proj-Abc123Def456Ghi789"):
            self.assertNotIn(bad, dump)

    def test_sheet_column(self):
        self.assertEqual(HEADERS[TAB_CHANGES][-8:], ["작업 진행", "기다림", "구현 전 확인", "기존 설계", "영향 수준", "프롬프트", "결과물", "소식"])   # (v1.30 이 뒤에 덧붙임)
        c = dict(ch("board/x", wt=self.wt), progress=progress.summarize([ev(NOW, "Edit", "a.py")], "구현 중", NOW))
        row = change_row(c)
        self.assertEqual(len(row), len(HEADERS[TAB_CHANGES]))
        self.assertEqual(row[-8], "마지막 움직임 2026-12-05 21:00\n지금 하는 일 2026-12-05 21:00 · 고침 a.py\n계획 보고 전 · 첫 움직임 2026-12-05 21:00\n- 21:00 고침 a.py")
        self.assertEqual(change_row(ch("board/y"))[-3:], ["", "", ""])


def rep(ts, kind, text, why=None):
    e = ev(ts, "report", kind=kind, text=text)
    if why:
        e["why"] = why
    return e


class PlanTest(Base):
    """(v1.28) 계획 — 보고 · 할 일 목록 · 계획 문서."""
    WORK = [ev(NOW - 60 * MIN, "Bash", "cat", desc="읽기")]

    def plan(self, events, stage="구현 중", now=NOW, **kw):
        return progress.summarize(sorted(events, key=lambda e: e["ts"]), stage, now, **kw)["plan"]

    def test_plan_line_stays_and_the_change_sits_below_with_its_reason(self):
        q = self.plan(self.WORK + [rep(NOW - 50 * MIN, "plan", "화면부터 만들고 서버를 잇는다"), rep(NOW - 20 * MIN, "change", "서버를 먼저 만든다", "화면이 쓸 자료 꼴이 정해지지 않았다")])
        self.assertEqual((q["state"], q["now"]["text"]), ("said", "화면부터 만들고 서버를 잇는다"))
        self.assertEqual((q["last"]["kind"], q["last"]["text"], q["last"]["why"]), ("change", "서버를 먼저 만든다", "화면이 쓸 자료 꼴이 정해지지 않았다"))
        self.assertEqual([h["kind"] for h in q["history"]], ["plan", "change"])

    def test_current_plan_stays_in_the_history_after_many_reports(self):
        q = self.plan(self.WORK + [rep(NOW - 50 * MIN, "plan", "가")] + [rep(NOW - (40 - i) * MIN, "change", "바꿈 %d" % i, "ㄱ") for i in range(15)])
        self.assertEqual([h["text"] for h in q["history"]][:2], ["가", "바꿈 4"])
        self.assertEqual((len(q["history"]), q["dropped"]), (12, 4))

    def test_new_plan_clears_blocked(self):
        evs = self.WORK + [rep(NOW - 50 * MIN, "plan", "가"), rep(NOW - 40 * MIN, "blocked", "시험 서버가 안 뜸", "포트가 겹침")]
        self.assertEqual(self.plan(evs)["last"]["kind"], "blocked")
        q = self.plan(evs + [rep(NOW - 30 * MIN, "plan", "다른 포트로 이어 간다")])
        self.assertEqual((q["now"]["text"], q["last"], len(q["history"])), ("다른 포트로 이어 간다", None, 3))

    def test_reports_come_before_machine_traces_as_the_latest_change(self):
        evs = self.WORK + [rep(NOW - 50 * MIN, "plan", "가"), rep(NOW - 40 * MIN, "question", "요금을 받을까요?"),
                           ev(NOW - 30 * MIN, "doc", base=True, items=[]), ev(NOW - 20 * MIN, "doc", "design.md", sig="a")]
        self.assertEqual(self.plan(evs)["last"]["kind"], "question")
        self.assertEqual(self.plan(evs[:2] + evs[3:])["last"]["text"], "design.md 씀")

    def test_no_report_is_said_plainly_and_only_after_a_while(self):
        early = progress.summarize([ev(NOW - 5 * MIN, "Edit", "a.py")], "구현 중", NOW)
        self.assertEqual(early["plan"]["state"], "early")
        self.assertIn("계획 보고 전 · 첫 움직임 2026-12-05 20:55", progress.progress_text(early).split("\n"))
        late = progress.summarize([ev(NOW - 25 * MIN, "Edit", "a.py")], "구현 중", NOW, tasks_now=[[2, "가"], [0, "나"]])
        self.assertEqual(late["plan"]["state"], "missing")
        self.assertEqual([x for x in progress.progress_text(late).split("\n") if "계획" in x or "할 일" in x],
                         ["계획 보고 없음 · 첫 움직임 2026-12-05 20:35", "남은 할 일 tasks.md 1/2 · 나"])
        # 막혔다는 보고만 있으면 계획은 여전히 없음 · 다른 단계에서는 재촉하지 않음 · 훅 기록이 없으면 「진행 기록 없음」이 다 말함
        self.assertEqual(self.plan(self.WORK + [rep(NOW, "blocked", "가", "나")])["state"], "missing")
        self.assertIsNone(self.plan(self.WORK, stage="검수 대기"))
        self.assertIsNone(self.plan([]))

    def test_todo_list_tool(self):
        def todo(ts, *items, **kw):
            return ev(ts, "TodoWrite", items=[list(x) for x in items], **kw)
        evs = self.WORK + [todo(NOW - 50 * MIN, (1, "읽기"), (0, "고치기")), todo(NOW - 40 * MIN, (2, "읽기"), (1, "고치기")),
                           todo(NOW - 35 * MIN, (1, "딴 에이전트 일"), aid="b", agent="general-purpose"),
                           todo(NOW - 30 * MIN, (2, "읽기"), (1, "고치기"), (0, "시험"))]
        q = self.plan(evs)
        self.assertEqual([(h["kind"], h["text"]) for h in q["history"]], [("list", "2개 — 읽기 · 고치기"), ("list", "1개 — 딴 에이전트 일"), ("list", "더함: 시험")],
                         "상태만 바뀐 것은 계획이 바뀐 것이 아니고, 에이전트마다 제 목록과 견준다")
        self.assertEqual(q["left"], {"from": "할 일 목록", "done": 1, "total": 3, "next": "고치기 · 시험"})
        self.assertEqual(q["state"], "missing", "할 일 목록은 보고가 아니다")

    def test_plan_mode(self):
        q = self.plan(self.WORK + [ev(NOW, "ExitPlanMode", plan="훅을 고친다")])
        self.assertEqual((q["state"], q["now"]["text"]), ("said", "훅을 고친다"))

    def test_docs_are_compared_with_what_was_seen_before(self):
        c = ch("board/a", wt=self.wt)
        d = os.path.join(self.wt, "openspec", "changes", "a")
        os.makedirs(d)
        path = os.path.join(self.pdir, "board__a.jsonl")

        def turn(now, tasks=None, design=None):
            rows = []
            for kind, fn, body in (("tasks", "tasks.md", tasks), ("design", "design.md", design)):
                if body is not None:
                    with open(os.path.join(d, fn), "w") as f:
                        f.write(body)
                    os.utime(os.path.join(d, fn), (now - 20, now - 20))
                    rows.append(["board/a", kind, body])
            progress.cycle([c], [], now, self.log, docs={"board/a": rows})
            return c["progress"]
        self.put_events("board/a", [ev(NOW - 5 * MIN, "Bash", "cat", desc="읽기")])
        turn(NOW)
        n = len(progress.read_events(path))
        turn(NOW + MIN)
        self.assertEqual(len(progress.read_events(path)), n, "그대로면 줄을 더하지 않는다")
        turn(NOW + 2 * MIN, "- [ ] 훅 고치기\n- [ ] `카드` 고치기 password=hunter2\n설명 글\n")
        turn(NOW + 3 * MIN, "- [x] 훅 고치기\n- [ ] `카드` 고치기 password=hunter2\n")
        turn(NOW + 4 * MIN, "- [x] 훅 고치기\n- [ ] 자세히 고치기\n", "# 설계\n")
        p = turn(NOW + 6 * MIN, "- [x] 훅 고치기\n- [ ] 자세히 고치기\n", "# 설계 2\n")
        p = turn(NOW + 7 * MIN, "- [x] 훅 고치기\n- [ ] 자세히 고치기\n", "# 설계 3\n")
        self.assertEqual([h["text"] for h in p["plan"]["history"]],
                         ["tasks.md 할 일 2개 — 훅 고치기 · 카드 고치기 password=[비밀값 가림]", "tasks.md 할 일 더함: 자세히 고치기 / 뺌: 카드 고치기 password=[비밀값 가림]",
                          "design.md 씀", "design.md 고침"])
        self.assertEqual(p["plan"]["left"], {"from": "tasks.md", "done": 1, "total": 2, "next": "자세히 고치기"})
        self.assertEqual(p["plan"]["history"][0]["at"], "2026-12-05T21:01:40+09:00", "때는 파일을 고친 때")
        self.assertEqual((p["lastAt"], p["events"]), ("2026-12-05T20:55:00+09:00", 1), "수집기가 적은 줄은 움직임이 아니다")
        with open(path, encoding="utf-8") as f:
            self.assertNotIn("hunter2", f.read())

    def test_docs_present_at_first_sight_are_not_a_change(self):
        a, b, c = ch("board/a", wt=self.wt), ch("board/b", wt=self.wt, stage="검수 대기"), ch("board/c")
        docs = {k: [[k, "tasks", "- [ ] 가"], [k, "design", "글"]] for k in ("board/a", "board/b", "board/c")}
        progress.cycle([a, b, c], [], NOW, self.log, docs=docs)
        self.assertEqual((a["progress"]["plan"]["history"], a["progress"]["lastAt"]), ([], None))
        self.assertEqual(progress.progress_text(a["progress"]), "진행 기록 없음\n남은 할 일 tasks.md 0/1 · 가")
        self.assertEqual([f for f in os.listdir(self.pdir) if f.endswith(".jsonl")], ["board__a.jsonl"], "구현 중이고 작업 트리가 있는 것만")

    def test_history_is_capped_and_says_so(self):
        evs = self.WORK + [rep(NOW - (40 - i) * MIN, "change", "바꿈 %d" % i, "까닭") for i in range(15)]
        q = self.plan(evs)
        self.assertEqual((len(q["history"]), q["dropped"], q["history"][-1]["text"]), (12, 3, "바꿈 14"))
        self.assertIn("계획이 바뀌어 온 차례 · 앞의 3개 줄임", progress.plan_history_lines(q))

    def test_only_a_change_report_keeps_its_name_in_the_cell(self):
        p = progress.summarize(self.WORK + [rep(NOW - 20 * MIN, "change", "[1단계] 다르게", "까닭")], "구현 중", NOW)
        got = progress.progress_text(p).split("\n")
        self.assertEqual(got[1:3], ["방향 바꿈 2026-12-05 20:40 · [1단계] 다르게", "까닭 까닭"])
        self.assertIsNone(p["plan"]["last"])

    def test_cell_lines(self):
        p = progress.summarize(self.WORK + [rep(NOW - 50 * MIN, "plan", "가 · 나"), rep(NOW - 20 * MIN, "change", "다", "라 · 까닭: 마")], "구현 중", NOW)
        got = progress.progress_text(p).split("\n")
        self.assertEqual(got[1:4], ["계획 2026-12-05 20:10 · 가 · 나", "그 뒤 2026-12-05 20:40 · 방향 바꿈 · 다", "까닭 라 · 까닭: 마"])
        self.assertEqual(got[-4:], ["계획이 바뀌어 온 차례", "* 2026-12-05 20:10 · 계획 · 가 · 나", "* 2026-12-05 20:40 · 방향 바꿈 · 다", "까닭 라 · 까닭: 마"])


class ReportCommandTest(Base):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.pdir, pe.INDEX), "w") as f:
            json.dump({"version": 1, "worktrees": [
                {"path": self.wt, "changes": [{"key": "board/a", "file": "board__a.jsonl"}]},
                {"path": os.path.join(self.root, "two"), "changes": [{"key": "board/b", "file": "board__b.jsonl"}, {"key": "board/c", "file": "board__c.jsonl"}]}]}, f)

    def run_cmd(self, *args, cwd=None):
        env = dict(os.environ, CHANGEBOARD_PROGRESS_DIR=self.pdir)
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "progress_report.py")] + list(args), cwd=cwd or self.wt, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")

    def lines(self, name="board__a.jsonl"):
        return progress.read_events(os.path.join(self.pdir, name))

    def test_tried_needs_its_result_and_leaves_the_plan_alone(self):
        self.assertEqual(self.run_cmd("plan", "화면에서 막는다")[0], 0)
        self.assertEqual(self.run_cmd("tried", "화면에서 막아 봄")[0], 2)
        self.assertEqual(self.run_cmd("plan", "다음", "--end", "됨")[0], 2)
        self.assertEqual(self.run_cmd("tried", "화면에서 막아 봄", "--end", "안됨", "--why", "창이 둘이면 두 번 울림")[0], 0)
        rows = self.lines()
        self.assertEqual([(e["kind"], e.get("end")) for e in rows], [("plan", None), ("tried", "안 됨")])
        self.assertEqual(progress.plan_history(rows), progress.plan_history(rows[:1]))   # 카드의 계획 줄은 그대로다

    def test_report_lands_in_the_stream_masked_and_capped(self):
        os.makedirs(os.path.join(self.wt, "sub"))
        code, out, _ = self.run_cmd("change", "키 password=hunter2 를 hong@example.com 에게\n묻지 않고 /Users/someone/x/a.py 로", "--why", "가" * 300, cwd=os.path.join(self.wt, "sub"))
        self.assertEqual(code, 0)
        e = self.lines()[0]
        self.assertEqual((e["tool"], e["kind"], e["text"]), ("report", "change", "키 password=[비밀값 가림] 를 [메일 가림] 에게 묻지 않고 a.py 로"))
        self.assertEqual(len(e["why"]), pe.REPORT_MAX)
        self.assertIn("board/a", out)
        self.assertIn("잘렸", out)
        self.assertNotIn("hunter2", out)

    def test_refusals_leave_nothing(self):
        other = os.path.join(self.root, "other")
        two = os.path.join(self.root, "two")
        os.makedirs(other)
        os.makedirs(two)
        for args, cwd in ((("change", "까닭 없음"), None), (("blocked", "까닭 없음"), None), (("plan", "  "), None), (("계획", "모르는 갈래"), None),
                          (("plan", "밖"), other), (("plan", "여럿"), two), (("plan", "없는 change", "--change", "board/zzz"), None)):
            code, _, err = self.run_cmd(*args, cwd=cwd)
            self.assertEqual(code, 2, args)
            self.assertTrue(err.strip())
        self.assertEqual([f for f in os.listdir(self.pdir) if f.endswith(".jsonl")], [])
        self.assertEqual(self.run_cmd("plan", "고름", "--change", "board/c", cwd=other)[0], 0)
        self.assertEqual(self.lines("board__c.jsonl")[0]["text"], "고름")

    def test_parallel_reports_keep_every_line(self):
        ps = [subprocess.Popen([sys.executable, os.path.join(os.path.dirname(HERE), "progress_report.py"), "plan", "보고 %d" % i], cwd=self.wt,
                               env=dict(os.environ, CHANGEBOARD_PROGRESS_DIR=self.pdir), stdout=subprocess.DEVNULL) for i in range(12)]
        self.assertEqual([p.wait() for p in ps], [0] * 12)
        self.assertEqual(sorted(e["text"] for e in self.lines()), sorted("보고 %d" % i for i in range(12)))


class UploadTest(Base):
    def setUp(self):
        super().setUp()
        self.script = os.path.join(self.root, "attach.py")
        with open(self.script, "w") as f:
            f.write("# 가짜 — 부르지 않음(runner 로 대신)\n")
        os.environ["CHANGEBOARD_ATTACH"] = self.script
        self.calls = []
        self.fail_next = False

    def runner(self, script, name, title, paths, log):
        self.calls.append((name, title, [os.path.relpath(p, os.path.realpath(self.wt)).replace(os.sep, "/") for p in paths]))
        if self.fail_next:
            return False, {}, None, "끝 코드 1 · 드라이브 루트 없음"
        return True, {os.path.realpath(p): "ID" + os.path.basename(p).split(".")[0] for p in paths}, "https://drive.google.com/drive/folders/F", None

    def uploads(self):
        with open(os.path.join(self.pdir, progress.UPLOADS), encoding="utf-8") as f:
            return json.load(f)

    def run_cycle(self, changes, now):
        return progress.cycle(changes, [], now, self.log, upload=True, runner=self.runner)

    def test_batches_every_10_minutes_newest_first_and_thumb(self):
        c = ch("board/x", wt=self.wt)
        evs = []
        for i in range(6):
            self.image("e2e/s%d.png" % i, data=b"png%d" % i)
            evs.append(ev(NOW - 60 + i, "Read", "e2e/s%d.png" % i, media=True))
        evs.append(ev(NOW - 1, "Write", "out/demo.mp4", media=True))      # 영상은 올리지 않음
        self.image("out/demo.mp4", data=b"mp4")
        self.put_events("board/x", evs)
        self.run_cycle([c], NOW)
        self.assertEqual(self.calls, [("x", "제목", ["e2e/s5.png", "e2e/s4.png", "e2e/s3.png", "e2e/s2.png"])])
        self.assertEqual(c["progress"]["thumb"]["id"], "IDs5")
        self.assertEqual(c["progress"]["media"]["uploaded"], 4)
        self.assertEqual(c["progress"]["media"]["folder"], "https://drive.google.com/drive/folders/F")
        # 10분 안에는 다시 부르지 않음
        self.run_cycle([c], NOW + 9 * MIN)
        self.assertEqual(len(self.calls), 1)
        # 10분 뒤 남은 두 장
        self.run_cycle([c], NOW + 10 * MIN)
        self.assertEqual(self.calls[1][2], ["e2e/s1.png", "e2e/s0.png"])
        self.assertEqual(c["progress"]["thumb"]["id"], "IDs5", "썸네일은 가장 최근 사진")
        # 바뀐 것이 없으면 더 올리지 않음 · 사진을 다시 찍으면(내용 · 크기 바뀜) 그 한 장만
        self.run_cycle([c], NOW + 30 * MIN)
        self.assertEqual(len(self.calls), 2)
        self.image("e2e/s2.png", data=b"png2-reshot-bigger")
        self.put_events("board/x", evs + [ev(NOW + 31 * MIN, "Read", "e2e/s2.png", media=True)])
        self.run_cycle([c], NOW + 32 * MIN)
        self.assertEqual(self.calls[2][2], ["e2e/s2.png"])
        self.assertEqual(c["progress"]["thumb"]["id"], "IDs2")

    def test_cap_per_change(self):
        c = ch("board/x", wt=self.wt)
        evs = []
        for i in range(50):
            self.image("e2e/m%02d.png" % i, data=b"p%d" % i)
            evs.append(ev(NOW - 100 + i, "Read", "e2e/m%02d.png" % i, media=True))
        self.put_events("board/x", evs)
        for k in range(15):
            self.run_cycle([c], NOW + k * 11 * MIN)
        n = sum(len(x[2]) for x in self.calls)
        self.assertEqual(n, config.PROGRESS_UPLOAD_MAX)
        self.assertEqual(self.uploads()["board/x"]["n"], config.PROGRESS_UPLOAD_MAX)

    def test_failure_recorded_and_retried_after_interval(self):
        c = ch("board/x", wt=self.wt)
        self.image("e2e/a.png")
        self.put_events("board/x", [ev(NOW, "Read", "e2e/a.png", media=True)])
        self.fail_next = True
        self.run_cycle([c], NOW)
        self.assertEqual(c["progress"]["uploadError"]["why"], "끝 코드 1 · 드라이브 루트 없음")
        self.assertIn("올리기 실패", progress.progress_text(c["progress"]))
        self.assertTrue(any("올리기 실패" in m for m in self.logs))
        self.fail_next = False
        self.run_cycle([c], NOW + 5 * MIN)
        self.assertEqual(len(self.calls), 1, "실패 뒤에도 10분 간격")
        self.run_cycle([c], NOW + 10 * MIN)
        self.assertEqual(len(self.calls), 2)
        self.assertNotIn("uploadError", c["progress"])

    def test_skips_outside_missing_big_and_off(self):
        c = ch("board/x", wt=self.wt)
        outside = os.path.join(self.root, "secret.png")
        with open(outside, "wb") as f:
            f.write(b"x")
        os.symlink(outside, os.path.join(self.wt, "escape.png"))     # 작업 트리 밖을 가리키는 링크
        self.image("big.png", data=b"x" * (config.PROGRESS_UPLOAD_BYTES + 1))
        self.put_events("board/x", [ev(NOW, "Read", "escape.png", media=True), ev(NOW, "Read", "gone.png", media=True),
                                    ev(NOW, "Read", "big.png", media=True), ev(NOW, "Read", "../secret.png", media=True)])
        self.run_cycle([c], NOW)
        self.assertEqual(self.calls, [])
        # 올리기 꺼짐 · 도구 없음 · 시트를 쓰지 않는 회차 → 부르지 않음(사진 수는 셈)
        self.image("ok.png")
        self.put_events("board/x", [ev(NOW, "Read", "ok.png", media=True)])
        os.environ["CHANGEBOARD_ATTACH"] = "off"
        self.run_cycle([c], NOW + 20 * MIN)
        os.environ["CHANGEBOARD_ATTACH"] = os.path.join(self.root, "missing.py")
        self.run_cycle([c], NOW + 40 * MIN)
        os.environ["CHANGEBOARD_ATTACH"] = self.script
        progress.cycle([c], [], NOW + 60 * MIN, self.log, upload=False, runner=self.runner)
        self.assertEqual(self.calls, [])
        self.assertEqual(c["progress"]["media"]["count"], 1)

    def test_ended_change_not_uploaded_or_summarized(self):
        c = ch("board/x", wt=self.wt, stage="종료")
        self.image("e2e/a.png")
        self.put_events("board/x", [ev(NOW, "Read", "e2e/a.png", media=True)])
        self.run_cycle([c], NOW)
        self.assertEqual(self.calls, [])
        self.assertIsNone(c["progress"])

    def test_attach_output_parsing_with_fake_script(self):
        fake = os.path.join(self.root, "fake_attach.py")
        with open(fake, "w") as f:
            f.write("import json, sys\n"
                    "paths = sys.argv[sys.argv.index('--title') + 2:]\n"
                    "print('올림: x', file=sys.stderr)\n"
                    "print('잡담')\n"
                    "print(json.dumps({'folder': 'https://drive.google.com/drive/folders/FF', 'files': "
                    "[{'path': p, 'name': 'n', 'url': 'https://drive.google.com/file/d/ID_%d-z/view' % i} for i, p in enumerate(paths)]}))\n")
        p = self.image("e2e/a.png")
        ok, ids, folder, why = progress.attach(fake, "x", "제목", [p], self.log)
        self.assertTrue(ok, why)
        self.assertEqual(ids, {os.path.realpath(p): "ID_0-z"})
        self.assertEqual(folder, "https://drive.google.com/drive/folders/FF")
        bad = os.path.join(self.root, "bad_attach.py")
        with open(bad, "w") as f:
            f.write("import sys\nprint('드라이브 루트 없음', file=sys.stderr)\nsys.exit(2)\n")
        ok, ids, folder, why = progress.attach(bad, "x", "제목", [p], self.log)
        self.assertFalse(ok)
        self.assertEqual(why, "끝 코드 2 · 드라이브 루트 없음")


class WorkerTest(Base):
    """사진 올리기는 따로 도는 일꾼이 한다 — 회차는 attach.py 를 기다리지 않고, 일꾼이 도는 동안 다음 회차는 새 일감을 만들지 않는다."""

    def fake_attach(self, sleep=1.5):
        fake = os.path.join(self.root, "slow_attach.py")
        count = os.path.join(self.root, "calls.txt")
        with open(fake, "w") as f:
            f.write("import json, sys, time\n"
                    "open(%r, 'a').write('x')\n"
                    "time.sleep(%r)\n"
                    "paths = sys.argv[sys.argv.index('--title') + 2:]\n"
                    "print(json.dumps({'folder': 'https://drive.google.com/drive/folders/FW', 'files': "
                    "[{'path': p, 'url': 'https://drive.google.com/file/d/W%%d_id/view' %% i} for i, p in enumerate(paths)]}))\n" % (count, sleep))
        os.environ["CHANGEBOARD_ATTACH"] = fake
        return count

    def wait_for(self, cond, sec=20):
        import time
        t = time.time()
        while time.time() - t < sec:
            if cond():
                return True
            time.sleep(0.1)
        return False

    def test_cycle_does_not_wait_for_attach_and_worker_writes_result(self):
        import time
        count = self.fake_attach(sleep=1.5)
        c = ch("board/x", wt=self.wt)
        self.image("e2e/a.png")
        self.put_events("board/x", [ev(NOW, "Read", "e2e/a.png", media=True)])
        t0 = time.time()
        progress.cycle([c], [], NOW, self.log, upload=True)
        self.assertLess(time.time() - t0, 1.0, "회차는 일꾼을 띄우고 곧바로 돌아온다")
        self.assertTrue(os.path.exists(os.path.join(self.pdir, progress.UPLOAD_JOB)))
        # 일꾼이 도는 동안의 다음 회차(10분 뒤라도) — 새 일감 · 두 번째 일꾼 없음
        self.assertTrue(self.wait_for(lambda: os.path.exists(count)))
        self.image("e2e/b.png")
        self.put_events("board/x", [ev(NOW, "Read", "e2e/a.png", media=True), ev(NOW + 1, "Read", "e2e/b.png", media=True)])
        progress.cycle([c], [], NOW + 11 * MIN, self.log, upload=True)
        self.assertTrue(self.wait_for(lambda: not os.path.exists(os.path.join(self.pdir, progress.UPLOAD_JOB))), "일꾼이 일감을 끝내고 지움")
        with open(count) as f:
            self.assertEqual(f.read(), "x", "attach.py 는 한 번만")
        progress.cycle([c], [], NOW + 12 * MIN, self.log, upload=False)
        self.assertEqual(c["progress"]["thumb"]["id"], "W0_id")
        self.assertEqual(c["progress"]["media"]["folder"], "https://drive.google.com/drive/folders/FW")
        self.assertTrue(os.path.exists(os.path.join(self.pdir, progress.UPLOAD_LOG)))

    def test_leftover_job_is_resumed_and_stale_job_replanned(self):
        """일감 파일이 남았는데 잠금이 비어 있으면(일꾼이 죽음) 다시 띄워 그 일감부터 · 15분 넘은 것은 버리고 다시 정한다."""
        self.fake_attach(sleep=0)
        c = ch("board/x", wt=self.wt)
        p = self.image("e2e/a.png")
        self.put_events("board/x", [ev(NOW, "Read", "e2e/a.png", media=True)])
        job = {"at": NOW, "script": os.environ["CHANGEBOARD_ATTACH"], "jobs": [{"key": "board/x", "name": "x", "title": "제목",
               "items": [{"rel": "e2e/a.png", "path": os.path.realpath(p), "sig": [1, 2], "ts": NOW}]}]}
        with open(os.path.join(self.pdir, progress.UPLOAD_JOB), "w") as f:
            json.dump(job, f)
        spawned = []
        progress.cycle([c], [], NOW + 60, self.log, upload=True, spawn=spawned.append)
        self.assertEqual(spawned, [self.pdir], "남은 일감 — 다시 정하지 않고 일꾼만 다시 띄움")
        with open(os.path.join(self.pdir, progress.UPLOAD_JOB)) as f:
            self.assertEqual(json.load(f)["at"], NOW)
        progress.cycle([c], [], NOW + 16 * MIN, self.log, upload=True, spawn=spawned.append)
        with open(os.path.join(self.pdir, progress.UPLOAD_JOB)) as f:
            self.assertEqual(json.load(f)["at"], NOW + 16 * MIN, "오래된 일감은 버리고 새로 정함")
        self.assertEqual(progress.upload_worker(self.pdir, log=self.log), 1)
        self.assertFalse(os.path.exists(os.path.join(self.pdir, progress.UPLOAD_JOB)))


class PruneTest(Base):
    def test_old_files_of_changes_off_board_removed(self):
        self.put_events("board/gone", [ev(NOW, "Edit", "a")])
        self.put_events("board/live", [ev(NOW, "Edit", "a")])
        self.put_events("board/recent-gone", [ev(NOW, "Edit", "a")])
        old = NOW - (config.PROGRESS_KEEP_DAYS + 1) * 86400
        os.utime(os.path.join(self.pdir, "board__gone.jsonl"), (old, old))
        os.utime(os.path.join(self.pdir, "board__live.jsonl"), (old, old))
        progress.cycle([ch("board/live", wt=self.wt)], [], NOW, self.log)
        names = sorted(os.listdir(self.pdir))
        self.assertNotIn("board__gone.jsonl", names)
        self.assertIn("board__live.jsonl", names)
        self.assertIn("board__recent-gone.jsonl", names)
        self.assertIn(pe.INDEX, names)


class RunOnceTest(unittest.TestCase):
    """수집기 한 바퀴: 진행 파일이 있는 change 의 스냅숏 progress · 시트 「작업 진행」 칸(가짜 시트)."""

    def test_run_once_writes_progress_to_snapshot_and_sheet(self):
        with H.TempEnv() as env:
            repo = os.path.join(env.root, "board-repo")
            os.makedirs(repo)
            H.git(repo, "init", "-q")
            H.write_change(repo, "base-change", "기본")
            H.git(repo, "add", "-A")
            H.sh(["git", "-c", "init.defaultBranch=main", "commit", "-q", "-m", "init"], repo)
            wt = os.path.join(env.root, "board-repo-hook")
            H.git(repo, "worktree", "add", "-q", "-b", "feat/hook-demo", wt)
            H.write_change(wt, "hook-demo", "훅 시연")
            repos = [{"short": "board", "repo": None, "paths": [repo], "direct_archive": False, "dashboard": None, "tests": []}]
            from changeboard.runner import run_once
            run_once(repos, use_sheet=False, log=lambda *a: None, now=NOW)
            idx = pe.load_index(config.progress_dir())
            self.assertEqual([w["path"] for w in idx["worktrees"]], [os.path.normpath(wt)], "주 체크아웃(main)은 넣지 않음")
            raw = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Edit", "cwd": wt,
                              "tool_input": {"file_path": os.path.join(wt, "collector", "x.py")}}).encode()
            pe.run(raw, env={"CHANGEBOARD_PROGRESS_DIR": config.progress_dir(), "HOME": env.root}, now=NOW + 30)
            res = run_once(repos, use_sheet=False, log=lambda *a: None, now=NOW + 60)
            got = {c["key"]: c for c in res["changes"]}
            self.assertEqual(got["board/hook-demo"]["progress"]["recent"][0]["text"], "고침 collector/x.py")
            with open(config.SNAPSHOT_FILE, encoding="utf-8") as f:
                snap = json.load(f)
            sp = {c["key"]: c.get("progress") for c in snap["changes"]}
            self.assertEqual(sp["board/hook-demo"]["lastAt"], "2026-12-05T21:00:30+09:00")
            self.assertEqual(change_row(got["board/hook-demo"])[HEADERS[TAB_CHANGES].index("작업 진행")].split("\n")[0], "마지막 움직임 2026-12-05 21:00")


if __name__ == "__main__":
    unittest.main()
