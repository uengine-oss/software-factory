"""대시보드는 병합된 main 으로 게시한다(2026-12-30 dashboard-publish-merged-main).

뒤처진 가지 여럿을 차례로 · 한꺼번에 Accept 해도 게시된 대시보드가 늘 병합된 main 의 빌드와 같은지, 병합보다 게시가 먼저인지,
게시 · 병합이 실패하거나 충돌할 때, 바뀐 것이 없을 때를 임시 저장소(board · 홈페이지 맨 저장소)와 실제 git · node 로 본다.
"""
import os
import shutil
import unittest

import helpers as H
from unittest import mock

from changeboard import config, deploys, events
from changeboard.runner import run_once
from changeboard.sheet import load_json, save_json
from test_deploys import FakeOps, HomeMixin
from test_events import Base, apply, ev, T0

# 실제 화면처럼 여러 기능이 app.js 한 파일의 다른 줄에 들어간다 — 뒤처진 가지로 빌드하면 남의 기능 줄이 옛것으로 돌아간다
FEATURES = ("a", "c", "d", "chat", "journal", "fixed")
OFF = "\n\n".join("// 기능 %s\nlet %s = 0\n" % (n, n) for n in FEATURES)


def switch(text, name):
    return text.replace("let %s = 0\n" % name, "let %s = 1\n" % name)


def features(files):
    return {n for n in FEATURES if "let %s = 1\n" % n in files.get("app.js", "")}


BUILD = r"""import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const here = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const out = process.argv[2]
fs.mkdirSync(out, { recursive: true })
for (const f of fs.readdirSync(here)) if (f.endsWith('.js')) fs.copyFileSync(path.join(here, f), path.join(out, f))
if (fs.existsSync(path.join(here, 'broken.js'))) { console.error('빌드 실패'); process.exit(1) }
"""


class CountOps(FakeOps):
    """빌드 · 가져오기 · push 를 센다."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.builds, self.fetches, self.pushes, self.cut = 0, 0, 0, None

    def mut_cmd(self, args, cwd, what, timeout=None):
        self.builds += 1
        return super().mut_cmd(args, cwd, what, timeout)

    def mut_git(self, args, cwd, what, timeout=None, fail=None):
        self.fetches += args[0] == "fetch"
        self.pushes += args[0] == "push"
        if args[0] == "push" and self.cut == "앞":
            raise KeyboardInterrupt()
        out = super().mut_git(args, cwd, what, timeout, fail)
        if args[0] == "push" and self.cut == "뒤":
            raise KeyboardInterrupt()
        return out


@unittest.skipUnless(shutil.which("node"), "node 가 없음 — 대시보드 빌드를 실제로 돌리는 시험")
class PublishMergedTest(HomeMixin, Base):
    def setUp(self):
        super().setUp()
        self.make_runner()
        self.repo = H.make_repo(self.root, "board")
        H.write(os.path.join(self.repo, "dashboard/app.js"), OFF)
        H.write(os.path.join(self.repo, "dashboard/tools/build.mjs"), BUILD)
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "b", "repo": None, "paths": [self.repo], "dashboard": "dashboard"}]
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.make_home()
        self.machine()
        self.changes, self.rows, self.t = [], [], T0
        self.ops = CountOps(log=self.logs.append)

    # -- 재료
    def branch(self, name, files=None):
        """main 의 지금에서 갈라진 가지 — 기본은 app.js 의 제 기능 줄을 켜고 dashboard/<이름>.js 를 더함."""
        wt = os.path.join(self.root, "wt-" + name)
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/" + name, wt)
        for p, text in (files or self.feature(name)).items():
            H.write(os.path.join(wt, p), text)
        H.write_change(wt, name, name, record="# 기록\n")
        H.commit_all(wt, name)
        self.changes.append({"key": "b/" + name, "stage": "검수 대기", "archivedAt": None, "pr": None,
                             "where": {"worktree": wt, "branch": "feat/" + name}, "sources": ["worktree"]})
        return wt

    def feature(self, name):
        return {"dashboard/app.js": switch(self.main_files()["app.js"], name), "dashboard/%s.js" % name: "// %s\n" % name}

    def accept(self, *names):
        self.rows += [ev("accept", "b/" + n) for n in names]

    def round(self, n=1, check=True):
        for _ in range(n):
            main0, shown0 = features(self.main_files()), self.shown()
            proc = events.Processor(self.repos, self.changes, ops=self.ops, now=self.t, log=self.logs.append)
            apply(self.rows, proc.run(self.rows))
            proc.save()
            self.t += 60
            if check:
                now = features(self.main_files())
                # 대시보드 먼저: 이 회차에 병합된 기능은 앞 회차까지 이미 게시돼 있었다
                self.assertLessEqual(now - main0, features(shown0), "병합이 게시보다 먼저")
                self.assertLessEqual(now, features(self.shown()), "병합된 기능이 게시된 판에서 빠짐")

    def main_commit(self, files, msg="채팅에서 바로 병합"):
        for p, text in files.items():
            H.write(os.path.join(self.repo, p), text)
        return H.commit_all(self.repo, msg)

    # -- 읽기
    def main_files(self):
        d = os.path.join(self.repo, "dashboard")
        out = {}
        for f in os.listdir(d):
            if f.endswith(".js"):
                with open(os.path.join(d, f), encoding="utf-8") as x:
                    out[f] = x.read()
        return out

    def shown(self):
        names = H.git(self.root, "--git-dir", self.home_origin, "ls-tree", "--name-only", "main", "factory/").split()
        return {os.path.basename(n): self.home_show(n) + "\n" for n in names}

    def home_commits(self):
        return int(H.git(self.root, "--git-dir", self.home_origin, "rev-list", "--count", "main").strip())

    def step(self, name):
        return self.action("b/" + name)["step"]

    def result(self, name):
        return self.action("b/" + name)["result"]

    def assert_published_is_main(self):
        self.assertEqual(self.shown(), self.main_files())
        self.assert_main_checkout_untouched()

    def reject_push(self, on=True):
        hook = os.path.join(self.home_origin, "hooks", "pre-receive")
        if on:
            H.write(hook, "#!/bin/sh\necho no >&2\nexit 1\n")
            os.chmod(hook, 0o755)
        else:
            os.remove(hook)

    # -- 차례로 · 한꺼번에
    def test_stale_branches_one_after_another(self):
        """(재현) 같은 main 에서 갈라진 둘을 차례로 Accept — 나중 게시가 앞 기능을 지우지 않는다."""
        self.branch("a")
        self.branch("c")
        self.accept("a")
        self.round(6, check=False)
        self.assertEqual(self.step("a"), "done")
        self.accept("c")
        self.round(6, check=False)
        self.assertEqual(self.step("c"), "done")
        self.assertEqual(features(self.main_files()), {"a", "c"})
        self.assert_published_is_main()

    def test_stale_branches_accepted_together(self):
        """(재현) 한 회차에 함께 Accept — 끝이 main 과 같다."""
        for n in ("a", "c", "d"):
            self.branch(n)
        self.accept("a", "c", "d")
        self.round(12, check=False)
        self.assertEqual([self.step(n) for n in ("a", "c", "d")], ["done"] * 3)
        self.assertEqual(features(self.main_files()), {"a", "c", "d"})
        self.assert_published_is_main()

    def test_together_goes_one_by_one_dashboard_first(self):
        """함께 진행돼도 한 번에 하나씩 게시 → 병합. 회차마다 병합된 기능은 모두 게시돼 있고, 게시는 change 마다 한 번."""
        self.round()                                   # 지금 main 을 먼저 맞춤
        self.assert_published_is_main()
        base = self.ops.pushes
        for n in ("a", "c", "d"):
            self.branch(n)
        self.accept("a", "c", "d")
        self.round(4)
        self.assertEqual(self.step("a"), "merge")
        self.assertIn("앞선 대시보드 반영이 끝나기를 기다림(b/a)", self.result("c"))
        self.assertEqual(self.ops.pushes - base, 1)
        self.round(8)
        self.assertEqual([self.step(n) for n in ("a", "c", "d")], ["done"] * 3)
        self.assert_published_is_main()
        self.assertEqual(self.ops.pushes - base, 3)

    # -- main 이 그 사이 움직임
    def test_main_moves_between_publish_and_merge(self):
        self.round()
        self.branch("a")
        self.accept("a")
        self.round(4)                                  # a 를 게시함 · 아직 병합 전
        self.assertIn("a", features(self.shown()))
        self.assertNotIn("a", features(self.main_files()))
        self.main_commit(self.feature("chat"))
        self.round(1, check=False)                     # 게시한 판이 「main + a」가 아니게 됨 → 병합하지 않고 다시 게시
        self.assertNotIn("a", features(self.main_files()))
        self.round(2)
        self.assertEqual(self.step("a"), "done")
        self.assertEqual(features(self.main_files()), {"a", "chat"})
        self.assert_published_is_main()

    # -- 실패
    def test_push_rejected_never_merges_and_others_go_on(self):
        self.round()
        self.branch("a")
        self.branch("c")
        self.accept("a")
        self.reject_push()
        self.round(4)
        self.assertEqual(self.step("a"), "stopped")
        self.assertIn("실패: 홈페이지 푸시 거절", self.result("a"))
        self.assertNotIn("a", features(self.main_files()))
        self.assert_published_is_main()
        self.reject_push(False)
        self.accept("c")
        self.round(6)
        self.assertEqual(self.step("c"), "done")
        self.assert_published_is_main()

    def test_merge_fails_after_publish_goes_back_to_main(self):
        """게시했는데 병합 앞에서 멈춤(main 체크아웃에 미커밋) — 병합되지 않은 화면을 남기지 않는다."""
        self.round()
        self.branch("a")
        self.accept("a")
        self.round(4)
        self.assertIn("a", features(self.shown()))
        dirt = os.path.join(self.repo, "someone.txt")
        H.write(dirt, "쓰는 중\n")
        self.round()
        self.assertEqual(self.step("a"), "stopped")
        self.assertNotIn("a.js", self.shown())
        self.assert_published_is_main()

    def test_conflict_with_merged_main_publishes_nothing(self):
        self.round()
        self.branch("a", {"dashboard/app.js": "// a 가 고침\n"})
        self.branch("c", {"dashboard/app.js": "// c 가 고침\n"})
        self.accept("a", "c")
        self.round(8)
        self.assertEqual(self.step("a"), "done")
        self.assertEqual(self.step("c"), "stopped")
        self.assertIn("실패: 충돌", self.result("c"))
        self.assertEqual(self.main_files()["app.js"], "// a 가 고침\n")
        self.assert_published_is_main()

    # -- 스스로 맞춤 · 헛 게시 없음
    def test_published_from_a_stale_branch_is_healed(self):
        """12-30 의 상태 그대로 — 옛 수집기가 뒤처진 가지로 게시해 둔 것을 새 수집기의 첫 회차가 main 으로 맞춘다."""
        self.main_commit(self.feature("journal"))
        old = os.path.join(self.root, "home-old")
        H.git(self.root, "clone", "-q", self.home_origin, old)
        H.write(os.path.join(old, "factory/app.js"), switch(OFF, "a"))
        H.write(os.path.join(old, "factory/gone.js"), "// main 에 없는 것\n")
        H.commit_all(old, "뒤처진 게시")
        H.git(old, "push", "-q", "origin", "main")
        self.round()
        self.assert_published_is_main()
        self.assertEqual(self.home_show("docs/other.html"), "<p>남의 글</p>")
        # 그 뒤 누가 같은 홈페이지 저장소에서 옛 판을 다시 올려도 맞춘다
        H.git(old, "pull", "-q", "origin", "main")
        H.write(os.path.join(old, "factory/app.js"), "// 또 옛 판\n")
        H.commit_all(old, "손으로 게시")
        H.git(old, "push", "-q", "origin", "main")
        H.git(self.home, "fetch", "-q", "origin")
        self.round()
        self.assert_published_is_main()

    def test_nothing_changed_nothing_done(self):
        self.round()
        n = (self.ops.builds, self.ops.fetches, self.ops.pushes, self.home_commits())
        self.round(20)
        self.assertEqual((self.ops.builds, self.ops.fetches, self.ops.pushes, self.home_commits()), n)
        self.main_commit({"collector.txt": "대시보드 밖\n"})        # 대시보드 폴더가 그대로면 다시 만들지 않음
        self.round(3)
        self.assertEqual((self.ops.builds, self.ops.fetches, self.ops.pushes, self.home_commits()), n)

    def test_same_build_result_is_not_pushed(self):
        self.round()
        n = self.home_commits(), self.ops.pushes
        self.main_commit({"dashboard/note.txt": "빌드에 들어가지 않는 파일\n"})
        self.round()
        built = self.ops.builds
        self.round(3)
        self.assertEqual((self.home_commits(), self.ops.pushes), n)
        self.assertEqual(self.ops.builds, built)

    def test_failed_sync_waits_before_retry(self):
        self.round()
        self.main_commit({"dashboard/broken.js": "x\n"})
        n = self.ops.builds
        self.round(3, check=False)
        self.assertEqual(self.ops.builds, n + 1)               # 1분마다 되풀이하지 않음
        self.assertEqual(sum("대시보드 맞추기 실패" in str(x) for x in self.logs), 1)
        self.t += config.DASHBOARD_RETRY_SEC
        self.round(1, check=False)
        self.assertEqual(self.ops.builds, n + 2)
        self.assertNotIn("broken.js", self.shown())
        os.remove(os.path.join(self.repo, "dashboard/broken.js"))   # 고친 main 이 들어오면 기다리지 않고 곧바로
        self.main_commit(self.feature("fixed"))
        self.round(1, check=False)
        self.assert_published_is_main()

    def test_cut_around_push_is_resumed(self):
        """게시 도중에 회차가 끊김(상태 파일을 쓰기 전) — push 앞에서도 뒤에서도 다음 회차가 이어 끝낸다."""
        self.round()
        for name, cut in (("a", "앞"), ("c", "뒤")):
            self.branch(name)
            self.accept(name)
            self.round(3)
            self.ops.cut = cut
            with self.assertRaises(KeyboardInterrupt):
                self.round()
            self.ops.cut = None
            self.assertNotIn(name, features(self.main_files()))
            self.round(3, check=False)
            self.assertEqual(self.step(name), "done", cut)
            self.assert_published_is_main()
        # 스스로 맞추다 끊겨도 같다
        self.main_commit(self.feature("chat"))
        self.ops.cut = "뒤"
        with self.assertRaises(KeyboardInterrupt):
            self.round()
        self.ops.cut = None
        n = self.home_commits()
        self.round(2)
        self.assert_published_is_main()
        self.assertEqual(self.home_commits(), n)               # 이미 올라갔으니 다시 올리지 않음

    def test_long_blocked_accept_does_not_hold_others(self):
        """게시한 뒤 병합 실패(blocked)로 며칠 기다리는 것은 막지 않고, 걸음이 가는 것 · 다른 때의 상태만 본다."""
        o = {"kind": "accept", "key": "b/z", "step": "blocked", "deploy": {"items": [{"kind": "dashboard", "phase": "pre", "state": "done"}]}}
        m = mock.Mock(actions={"b/z": o})
        self.assertIsNone(deploys._publishing(m, {"key": "b/a"}))
        for step, want in (("ci", "b/z"), ("merge", "b/z"), ("stopped", None), ("done", None)):
            o["step"] = step
            self.assertEqual(deploys._publishing(m, {"key": "b/a"}), want, step)
        o["step"], o["deploy"]["merged"] = "post", "병합됨"
        self.assertIsNone(deploys._publishing(m, {"key": "b/a"}))

    def test_sync_failure_does_not_stop_the_round(self):
        """맞추기가 뜻밖의 오류로 실패해도 그 회차의 사건 처리 · 스냅숏은 그대로 나온다."""
        self.branch("a")
        client = H.FakeSheets()
        run_once(self.repos, sheet_client=client, log=self.logs.append, now=T0)
        os.remove(config.dashboard_ledger())
        client.append_event("2026-12-05T21:01:00+09:00", "po@example.invalid", "b/a", "hold", "잠깐")
        with mock.patch.object(deploys, "_ensure_worktree", side_effect=RuntimeError("뜻밖")):
            res = run_once(self.repos, sheet_client=client, log=self.logs.append, now=T0 + 60)
        self.assertEqual(res["events"]["new"], 1)
        c = next(x for x in load_json(config.SNAPSHOT_FILE, {})["changes"] if x["key"] == "b/a")
        self.assertEqual(c["hold"], {"at": "2026-12-05T21:01:00+09:00"})
        self.assertTrue(any("대시보드 맞추기 실패: 뜻밖" in str(x) for x in self.logs))

    def test_no_machine_config_is_quiet(self):
        save_json(config.deploy_config_file(), {})
        self.round(3)
        H.write(config.deploy_config_file(), "{깨짐")
        self.round(3)
        self.assertEqual(self.ops.builds, 0)
        self.assertFalse(any("대시보드" in str(x) for x in self.logs))

    def test_dry_run_changes_nothing(self):
        tip = self.home_tip()
        proc = events.Processor(self.repos, self.changes, ops=CountOps(dry_run=True), now=self.t, log=self.logs.append,
                                dry_run=True, out=self.logs.append)
        proc.run([])
        self.assertEqual(self.home_tip(), tip)
        self.assertFalse(os.path.exists(config.dashboard_ledger()))


if __name__ == "__main__":
    unittest.main()
