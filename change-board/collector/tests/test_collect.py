"""모으기 · 합치기 우선순위 · 캐시 · 가림 — 임시 git 저장소와 가짜 gh 로."""
import os
import unittest
from unittest import mock

import helpers as H
from changeboard import core, gitlocal
from changeboard.github import GitHub, RemoteStore


def by_key(changes):
    return {c["key"]: c for c in changes}


class LocalRepoTest(unittest.TestCase):
    """원격 없는 저장소: 로컬 main 이 main, PR 없음."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        root = self.env.root
        self.repo = H.make_repo(root, "board")
        H.write_change(self.repo, "onmain", "main 에 있는 것")
        H.write_change(self.repo, "gone", "얼마 전 끝난 것", archive_date=H.days_ago(2))
        H.write_change(self.repo, "oldarch", "오래전 끝난 것", archive_date=H.days_ago(40))
        H.commit_all(self.repo, "main")
        self.wt_a = os.path.join(root, "wt-a")
        self.wt_b = os.path.join(root, "wt-b")
        self.wt_c = os.path.join(root, "wt-c")
        for p, b in ((self.wt_a, "feat/a"), (self.wt_b, "feat/b"), (self.wt_c, "feat/c")):
            H.git(self.repo, "worktree", "add", "-q", "-b", b, p)
        H.write_change(self.wt_a, "beta", "브랜치에 커밋한 것")
        H.write(os.path.join(self.wt_a, "src", "beta.txt"), "code\n")          # (v1.5) openspec 밖 커밋 = 구현 흔적
        H.commit_all(self.wt_a, "beta")
        H.write_change(self.wt_a, "alpha", "아직 커밋 안 한 것",
                       request="담당 kim@example.com 010-2222-3333 에게 알려 주세요")
        H.write(os.path.join(self.wt_a, "openspec/changes/onmain/proposal.md"), "# 작업 트리에서 고친 제목\n\n## 요청\n\n> 고침\n")
        H.write_change(self.wt_c, "gamma", "코드 없는 change", record="# 기록\n\n- 데모 https://youtu.be/AAAAAAAAAAA\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-02 10:00\n",
                       tasks="- [x] 하나\n- [ ] 둘\n")
        H.commit_all(self.wt_c, "gamma")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.cache = {}
        self.logs = []

    def tearDown(self):
        self.env.__exit__()

    def run_collect(self, now=H.NOW):
        return core.collect(self.repos, self.cache, None, now=now, log=self.logs.append)

    def test_impl_evidence_from_git(self):
        """(v1.5) 이주: 승인 기록이 없는 change 는 그 작업 트리의 구현 흔적으로 가른다 — openspec 만 있으면 「proposal 검토」
        (요청뿐이면 「접수」), openspec 밖 미커밋이나 커밋이 생기면 「구현 중」."""
        wt = os.path.join(self.env.root, "wt-d")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/d", wt)
        H.write_change(wt, "delta", "델타", source="대시보드")        # (v1.17) 채팅 요청은 proposal 검토 없이 구현 중
        H.write_change(wt, "eps", "엡실론", source="대시보드")
        H.write(os.path.join(wt, "openspec/changes/eps/proposal.md"),
                "# 엡실론\n\n## 요청\n\n> 글\n\n## Why\n\n(계획 단계에서 씀)\n")
        H.commit_all(wt, "openspec 만")
        st = lambda: dict((c["key"], c["stage"]) for c in self.run_collect()[0])
        self.assertEqual((st()["board/delta"], st()["board/eps"]), ("proposal 검토", "접수"))
        H.write(os.path.join(wt, "src", "d.txt"), "code\n")                 # openspec 밖 미커밋
        self.assertEqual((st()["board/delta"], st()["board/eps"]), ("구현 중", "구현 중"))
        H.commit_all(wt, "code")                                              # 커밋해도 그대로
        self.assertEqual(st()["board/delta"], "구현 중")

    def test_stages_and_priority(self):
        changes, docs, stats = self.run_collect()
        c = by_key(changes)
        self.assertEqual(set(c), {"board/alpha", "board/beta", "board/onmain", "board/gamma", "board/gone"})
        a = c["board/alpha"]
        self.assertEqual(a["stage"], "구현 중")                        # (v1.5) 같은 작업 트리에 코드 커밋(beta)이 있음 = 구현 흔적
        self.assertEqual(a["where"]["worktree"], self.wt_a)
        self.assertEqual(a["where"]["branch"], "feat/a")
        self.assertEqual(a["where"]["dirty"], 3)                   # 미커밋 파일 셋(.openspec.yaml · proposal · spec)
        self.assertGreaterEqual(a["where"]["dirtyAll"], 2)         # 작업 트리 전체 항목
        self.assertEqual(a["sources"], ["worktree"])
        self.assertNotIn("example.com", a["request"])
        self.assertNotIn("2222", a["request"])
        b = c["board/beta"]
        self.assertEqual((b["stage"], b["where"]["dirty"], b["where"]["ahead"]), ("구현 중", 0, 1))
        self.assertEqual(b["where"]["lastCommit"]["subject"], "beta", "(v1.27) 가지의 마지막 커밋")
        head = H.git(self.wt_a, "rev-parse", "HEAD").strip()
        self.assertIsNone(gitlocal.last_own_commit({"path": self.wt_a, "head": head}, head), "제 커밋이 없으면 main 의 커밋을 대신 쓰지 않음")
        H.git(self.wt_a, "commit", "-q", "--allow-empty", "-m", "시험 계정 password=hunter2 정리")
        subj = by_key(self.run_collect()[0])["board/beta"]["where"]["lastCommit"]["subject"]
        self.assertEqual(subj, "시험 계정 password=[비밀값 가림] 정리", "짧은 비밀번호도 시트 전에 가림")
        # main 에도 있고 작업 트리에서 고친 것 → 작업 트리 사본이 이김(제목), 단계는 main 기준
        o = c["board/onmain"]
        self.assertEqual(o["title"], "작업 트리에서 고친 제목")
        self.assertEqual(o["stage"], "스펙 반영 대기")
        self.assertEqual(o["sources"], ["worktree", "main"])
        self.assertEqual(o["where"]["worktree"], self.wt_a)       # 물려받은 사본만 있는 wt-b 가 아님
        g = c["board/gamma"]
        self.assertEqual(g["stage"], "검수 대기")                   # (v1.3) record.md 의 검수 요청 줄이 있는 코드 없는 change
        self.assertEqual(g["docs"]["tasks"], [1, 2])
        self.assertEqual(g["videos"], [{"id": "AAAAAAAAAAA", "label": "데모"}])
        gone = c["board/gone"]
        self.assertEqual((gone["stage"], gone["archivedAt"], gone["sources"]), ("종료", H.days_ago(2), ["main"]))
        self.assertEqual(gone["title"], "얼마 전 끝난 것")          # archive 폴더에서 읽음
        # 순서: 검수 대기 → 구현 중 → 스펙 반영 대기 → 종료(v1.5 ATTENTION)
        self.assertEqual([x["stage"] for x in changes],
                         ["검수 대기", "구현 중", "구현 중", "스펙 반영 대기", "종료"])
        kinds = [r[1] for r in docs["board/alpha"]]
        self.assertEqual(kinds, ["proposal", "spec:cap-a"])
        self.assertEqual(c["board/alpha"]["createdAt"], "2026-12-01T10:30:00+09:00")

    def test_cache_and_no_index_writes(self):
        gd = H.git(self.wt_a, "rev-parse", "--git-dir").strip()
        idx = os.path.join(gd if os.path.isabs(gd) else os.path.join(self.wt_a, gd), "index")
        before = os.stat(idx).st_mtime_ns
        _, _, s1 = self.run_collect()
        self.assertEqual(s1["gitScans"], 4)                         # 주 작업 트리 + 셋
        self.assertEqual(os.stat(idx).st_mtime_ns, before)          # 남의 색인을 고쳐 쓰지 않음
        _, _, s2 = self.run_collect()
        self.assertEqual(s2["gitScans"], 0)                         # 아무것도 안 바뀜 → git 다시 안 읽음
        p = os.path.join(self.wt_c, "openspec/changes/gamma/tasks.md")
        H.write(p, "- [x] 하나\n- [x] 둘\n")
        os.utime(p, ns=(before + 10**9, before + 10**9))
        changes, _, s3 = self.run_collect()
        self.assertEqual(s3["gitScans"], 1)
        self.assertEqual(by_key(changes)["board/gamma"]["docs"]["tasks"], [2, 2])


    def test_git_timeout_keeps_previous_result(self):
        """부하로 `git status` 가 시간 초과 → 그 작업 트리의 앞 결과를 그대로(카드가 빠지지 않음), 다음 좋은 읽기가 바꾼다."""
        c1 = by_key(self.run_collect()[0])
        real = gitlocal.worktree_details

        def timeout_on_a(wt, *a):
            if wt["path"] == self.wt_a:
                raise gitlocal.GitError("git status: 시간 초과")
            return real(wt, *a)

        H.write_change(self.wt_a, "delta", "실패하는 동안 생긴 것")   # 지문이 바뀌어 다시 읽다가 실패
        self.logs.clear()
        with mock.patch.object(gitlocal, "worktree_details", timeout_on_a):
            c2 = by_key(self.run_collect()[0])
        self.assertEqual(set(c2), set(c1))                          # delta 는 아직 · alpha · beta 가 그대로
        for k in ("board/alpha", "board/beta", "board/onmain"):
            self.assertEqual(c2[k]["where"], c1[k]["where"])
            self.assertEqual(c2[k]["sources"], c1[k]["sources"])
        tail = "/".join(self.wt_a.split("/")[-2:])
        self.assertIn("작업 트리 읽기 실패(앞 결과 유지): %s: git status: 시간 초과" % tail, self.logs)
        self.assertIn(self.wt_a, self.cache["worktrees"])            # 캐시도 지우지 않음
        self.assertNotIn("openspec/changes/delta", str(self.cache["worktrees"][self.wt_a]["owned"]))
        c3 = by_key(self.run_collect()[0])                            # 좋은 읽기 → 새 결과로 바뀜
        self.assertIn("board/delta", c3)
        self.assertEqual(c3["board/delta"]["where"]["worktree"], self.wt_a)
        self.assertEqual(c3["board/alpha"]["where"]["dirty"], 3)

    def test_first_read_failure_has_nothing_to_keep(self):
        def timeout_on_a(wt, *a):
            if wt["path"] == self.wt_a:
                raise gitlocal.GitError("git status: 시간 초과")
            return {"dirtyAll": 0, "ahead": 0}

        with mock.patch.object(gitlocal, "worktree_details", timeout_on_a):
            c = by_key(self.run_collect()[0])
        self.assertNotIn("board/alpha", c)                           # 앞 결과가 없으면 빠진다(지금까지와 같음)
        self.assertIn("작업 트리 읽기 실패: %s: git status: 시간 초과" % "/".join(self.wt_a.split("/")[-2:]), self.logs)

    def test_worktree_list_failure_keeps_all_and_drops_only_gone(self):
        c1 = by_key(self.run_collect()[0])
        with mock.patch.object(gitlocal, "list_worktrees", side_effect=gitlocal.GitError("git worktree: 시간 초과")):
            c2 = by_key(self.run_collect()[0])
        self.assertEqual(set(c2), set(c1))
        self.assertEqual(c2["board/gamma"]["where"], c1["board/gamma"]["where"])
        self.assertEqual(c2["board/onmain"]["stage"], "스펙 반영 대기")    # 기본 브랜치도 앞 값(로컬 main)
        self.assertTrue(any(l.startswith("작업 트리 목록 실패(앞 결과 유지 4곳): ") for l in self.logs), self.logs)
        self.assertIn(self.wt_c, self.cache["worktrees"])
        H.git(self.repo, "worktree", "remove", "--force", self.wt_c)  # 목록에서 정말 사라짐 → 그때만 버린다
        c3 = by_key(self.run_collect()[0])
        self.assertNotIn(self.wt_c, self.cache["worktrees"])
        self.assertNotIn("board/gamma", c3)


class GitHubRepoTest(unittest.TestCase):
    """원격 있는 저장소: 가짜 gh 로 PR · main · archive."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        root = self.env.root
        origin = os.path.join(root, "origin.git")
        H.git(root, "init", "-q", "--bare", origin)
        src = H.make_repo(root, "seed")
        H.write_change(src, "onmain", "main 의 것")
        H.commit_all(src, "seed")
        H.git(src, "push", "-q", origin, "main")
        self.clone = os.path.join(root, "clone")
        H.git(root, "clone", "-q", origin, self.clone)
        self.wt_a = os.path.join(root, "wt-a")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/a", self.wt_a, "origin/main")
        H.write_change(self.wt_a, "alpha", "충돌 난 PR 의 것", source="대시보드")   # (v1.17) proposal 검토를 보는 시험
        shipped = "%s-shipped" % H.days_ago(1)
        self.fixture = {"repos": {"o/r": {
            "listing": {
                "defaultBranchRef": {"name": "main", "target": {"oid": "m1"}},
                "changes": {"entries": [{"name": "archive", "type": "tree", "oid": "t-arch"},
                                        {"name": "onmain", "type": "tree", "oid": "t-onmain"}]},
                "archive": {"entries": [{"name": shipped, "type": "tree", "oid": "t-shipped"},
                                        {"name": "%s-ancient" % H.days_ago(90), "type": "tree", "oid": "t-anc"}]},
                "open": {"nodes": [
                    H.pr_node(5, "feat/a", mergeable="CONFLICTING"),
                    H.pr_node(7, "feat/remote-only", draft=True, paths=["openspec/changes/remote-only/proposal.md", "src/x.js"]),
                ]},
                "closed": {"nodes": [H.pr_node(6, "feat/dropped", state="CLOSED", closed=H.iso_ago(3),
                                               paths=["openspec/changes/dropped/proposal.md"])]},
                "merged": {"nodes": [H.pr_node(3, "feat/onmain", state="MERGED", merged=H.iso_ago(4),
                                               paths=["openspec/changes/onmain/proposal.md"])]},
            },
            "exprs": {"h7:openspec/changes/remote-only": "t-remote", "h6:openspec/changes/dropped": "t-dropped"},
            "trees": {
                "t-onmain": H.tree_node({"proposal.md": "# main 의 것\n\n## 요청\n\n> 원래 요청\n"}),
                "t-shipped": H.tree_node({"proposal.md": "# 끝난 것\n", "record.md": "https://youtu.be/BBBBBBBBBBB 설명"}),
                "t-remote": H.tree_node({"proposal.md": "# 원격에만 있는 것\n", "tasks.md": "- [ ] a\n"},
                                        specs={"cap-x": "bspec"}),
                "t-dropped": H.tree_node({"proposal.md": "# 버린 것\n"}),
            },
            "blobs": {"bspec": "## ADDED Requirements\n"},
            "history": {
                "openspec/changes/onmain": {"committedDate": H.iso_ago(4), "associatedPullRequests": {"nodes": [
                    {"number": 3, "url": "https://github.com/o/r/pull/3", "state": "MERGED", "isDraft": False,
                     "mergeable": "UNKNOWN", "headRefName": "feat/onmain", "createdAt": H.iso_ago(6),
                     "updatedAt": H.iso_ago(4), "mergedAt": H.iso_ago(4), "closedAt": H.iso_ago(4)}]}},
                "openspec/changes/archive/" + shipped: {"committedDate": H.iso_ago(1),
                                                        "associatedPullRequests": {"nodes": []}},
            },
        }}}
        self.gh = H.FakeGh(root, self.fixture).__enter__()
        self.repos = [{"short": "r", "repo": "o/r", "paths": [self.clone]}]
        self.cache = {}
        self.logs = []

    def tearDown(self):
        self.gh.__exit__()
        self.env.__exit__()

    def run_collect(self, now=H.NOW):
        store = RemoteStore(GitHub(), self.cache, self.logs.append)
        out = core.collect(self.repos, self.cache, store, now=now, log=self.logs.append)
        store.prune()
        return out

    def test_merge_and_stages(self):
        changes, docs, stats = self.run_collect()
        c = by_key(changes)
        self.assertEqual(set(c), {"r/alpha", "r/remote-only", "r/dropped", "r/onmain", "r/shipped"})
        a = c["r/alpha"]
        self.assertEqual((a["stage"], a["pr"]["number"], a["sources"]), ("병합 실패", 5, ["worktree", "pr"]))
        self.assertEqual(a["where"]["ahead"], 0)
        ro = c["r/remote-only"]
        self.assertEqual((ro["stage"], ro["where"]["worktree"], ro["where"]["branch"]), ("구현 중", None, "feat/remote-only"))
        self.assertEqual(ro["docs"]["specs"], ["cap-x"])
        self.assertEqual(ro["title"], "원격에만 있는 것")
        self.assertEqual([r[1] for r in docs["r/remote-only"]], ["proposal", "spec:cap-x", "tasks"])
        self.assertEqual(c["r/dropped"]["stage"], "버림")
        o = c["r/onmain"]
        self.assertEqual((o["stage"], o["pr"]["number"], o["pr"]["state"]), ("스펙 반영 대기", 3, "MERGED"))
        self.assertEqual(o["request"], "> 원래 요청")
        s = c["r/shipped"]
        self.assertEqual((s["stage"], s["archivedAt"], s["videos"][0]["label"]), ("종료", H.days_ago(1), "설명"))
        self.assertEqual(stats["ghFetched"], ["r"])
        self.assertEqual(self.gh.calls(), ["listing", "resolve", "history", "trees", "blobs"])

    def test_throttle_and_object_cache(self):
        self.run_collect()
        n = len(self.gh.calls())
        self.run_collect(now=H.NOW + 60)
        self.assertEqual(len(self.gh.calls()), n)                    # 5분 안 → gh 부르지 않음
        changes, _, stats = self.run_collect(now=H.NOW + 301)
        self.assertEqual(self.gh.calls()[n:], ["listing"])          # 목록만, 내용 · 기록 · oid 는 캐시
        self.assertEqual(len(changes), 5)

    def test_pr_files_next_page(self):
        big = H.pr_node(8, "feat/big", paths=["src/a.js"])
        big["files"]["pageInfo"] = {"hasNextPage": True, "endCursor": "c1"}
        self.fixture["repos"]["o/r"]["listing"]["open"]["nodes"].append(big)
        self.fixture["repos"]["o/r"]["morefiles"] = ["openspec/changes/big/proposal.md"]
        self.fixture["repos"]["o/r"]["exprs"]["h8:openspec/changes/big"] = "t-big"
        self.fixture["repos"]["o/r"]["trees"]["t-big"] = H.tree_node({"proposal.md": "# 큰 PR 의 것\n"})
        self.gh.set(self.fixture)
        changes, _, _ = self.run_collect()
        self.assertEqual(by_key(changes)["r/big"]["stage"], "검수 대기")
        self.assertEqual(self.gh.calls().count("files"), 1)
        self.run_collect(now=H.NOW + 301)
        self.assertEqual(self.gh.calls().count("files"), 1)          # head 가 같으면 다음 쪽을 다시 읽지 않음

    def test_archive_path_only_for_finished(self):
        c = by_key(self.run_collect()[0])
        shipped = [k for k in self.fixture["repos"]["o/r"]["listing"]["archive"]["entries"] if k["name"].endswith("-shipped")][0]
        self.assertEqual(c["r/shipped"]["archivePath"], "openspec/changes/archive/" + shipped["name"])
        self.assertEqual({k: v["archivePath"] for k, v in c.items() if k != "r/shipped"},
                         {"r/alpha": None, "r/remote-only": None, "r/dropped": None, "r/onmain": None})

    def test_pr_linked_by_branch_only_for_uncommitted(self):
        """main 을 병합해 들어온 change 처럼, PR 자신의 diff 에 없는 커밋된 change 는 그 PR 에 붙이지 않는다(v1.2)."""
        wt = os.path.join(self.env.root, "wt-b")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/b", wt, "origin/main")
        H.write_change(wt, "beta", "베타", source="대시보드")
        H.commit_all(wt, "beta")
        self.fixture["repos"]["o/r"]["listing"]["open"]["nodes"].append(H.pr_node(9, "feat/b", paths=["src/b.js"]))
        self.gh.set(self.fixture)
        b = by_key(self.run_collect()[0])["r/beta"]
        self.assertEqual((b["stage"], b["pr"]), ("proposal 검토", None))   # (v1.5) openspec 만 커밋 — 구현 흔적 없음
        H.write(os.path.join(wt, "openspec/changes/beta/notes.md"), "아직 안 올림\n")    # 올리기 전의 새 파일
        b = by_key(self.run_collect(now=H.NOW + 60)[0])["r/beta"]
        self.assertEqual((b["stage"], b["pr"]["number"]), ("검수 대기", 9))

    def test_incoming_change_of_unfinished_merge_is_not_owned(self):
        """(12-26) 합치다 만 작업 트리에 들어온 끝난 change 가 그 가지의 미커밋 change 로 보여 「종료」에서 「구현 중」으로 되살아나던 일."""
        from changeboard import gitlocal
        wt = os.path.join(self.env.root, "wt-m")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/m", wt, "origin/main")
        base = H.git(wt, "rev-parse", "HEAD").strip()
        H.git(wt, "switch", "-q", "-c", "incoming")
        done = os.path.join(wt, "openspec/changes/archive/2026-12-26-done-one/record.md")
        os.makedirs(os.path.dirname(done))
        H.write(done, "끝남\n")
        H.commit_all(wt, "done")
        H.git(wt, "switch", "-q", "feat/m")
        H.write_change(wt, "mine", "내 것", source="채팅")
        H.commit_all(wt, "mine")
        H.git(wt, "merge", "-q", "--no-commit", "--no-ff", "incoming")
        H.write(os.path.join(wt, "openspec/changes/fresh/proposal.md"), "합치는 중에 쓴 내 새 것\n")
        d = {"path": wt, "head": H.git(wt, "rev-parse", "HEAD").strip(), "branch": "feat/m"}
        self.assertEqual(set(gitlocal.scan_ownership(d, base)), {"active:mine", "active:fresh"})
        self.assertTrue(gitlocal.worktree_signature(d, base)["merging"])

    def test_ended_change_edited_by_another_branch_is_not_owned(self):
        """(12-30) 다른 가지가 끝난 change 의 보관 문서에 덧쓰자 「종료」 카드들이 되살아나고 Accept 가 그 가지를 병합하려던 일."""
        from changeboard import gitlocal
        wt = os.path.join(self.env.root, "wt-e")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/setup", wt, "origin/main")
        done = os.path.join(wt, "openspec/changes/archive/2026-12-26-done-one/record.md")
        os.makedirs(os.path.dirname(done))
        H.write(done, "끝남\n")
        H.commit_all(wt, "done")
        base = H.git(wt, "rev-parse", "HEAD").strip()
        own = lambda: set(gitlocal.scan_ownership({"path": wt, "head": H.git(wt, "rev-parse", "HEAD").strip(),
                                                   "branch": H.git(wt, "branch", "--show-current").strip()}, base))
        H.git(wt, "switch", "-q", "-c", "feat/mine")
        H.write_change(wt, "mine", "내 것", source="채팅")
        H.write(done, "끝남\n덧씀\n")
        self.assertEqual(own(), {"active:mine"})            # 미커밋으로 고침
        H.commit_all(wt, "mine")
        self.assertEqual(own(), {"active:mine"})            # 커밋으로 고침
        new = os.path.join(wt, "openspec/changes/archive/2026-12-30-mine-done/record.md")
        os.makedirs(os.path.dirname(new))
        H.write(new, "보관함\n")
        self.assertIn("archive:2026-12-30-mine-done", own())   # 아직 기본 가지에 없는 보관은 이 가지의 것
        H.git(wt, "switch", "-q", "-c", "feat/done-one")
        self.assertIn("archive:2026-12-26-done-one", own())    # 제 이름의 가지는 그대로

    def test_finished_change_not_revived_by_follow_up_pr(self):
        """(12-26) 끝난 change 의 옛 폴더를 싣고 있는 후속 PR 때문에 「종료」가 「구현 중」으로 보이던 일. 제 가지의 PR 이면 그대로 연다."""
        r = self.fixture["repos"]["o/r"]
        for branch, want in (("feat/next", "종료"), ("feat/shipped", "구현 중")):
            pr = H.pr_node(30, branch, paths=["openspec/changes/shipped/proposal.md"])
            pr["isDraft"] = True
            r["listing"]["open"]["nodes"] = [n for n in r["listing"]["open"]["nodes"] if n["number"] != 30] + [pr]
            r["exprs"]["h30:openspec/changes/shipped"] = "t-shipped-old"
            r["trees"]["t-shipped-old"] = H.tree_node({"proposal.md": "# 끝난 것\n"})
            self.gh.set(self.fixture)
            c = by_key(self.run_collect(now=H.NOW + (0 if branch == "feat/next" else 600))[0])
            self.assertEqual(c["r/shipped"]["stage"], want, branch)

    def test_shared_pr_title_falls_back_to_why(self):
        r = self.fixture["repos"]["o/r"]
        r["listing"]["open"]["nodes"] += [
            H.pr_node(10, "feat/two", paths=["openspec/changes/p1/proposal.md", "openspec/changes/p2/proposal.md"]),
            H.pr_node(11, "feat/one", paths=["openspec/changes/p3/proposal.md"])]
        for n, num in (("p1", 10), ("p2", 10), ("p3", 11)):
            r["exprs"]["h%d:openspec/changes/%s" % (num, n)] = "t-" + n
            r["trees"]["t-" + n] = H.tree_node({"proposal.md": "## Why\n\n%s 를 고치는 까닭이다. 둘째 문장.\n" % n})
        self.gh.set(self.fixture)
        c = by_key(self.run_collect()[0])
        self.assertEqual([c[k]["title"] for k in ("r/p1", "r/p2", "r/p3")],
                         ["p1 를 고치는 까닭이다.", "p2 를 고치는 까닭이다.", "PR 11"])

    def test_own_branch_pr_wins_over_newer_follow_up_pr(self):
        """(12-25) 후속 change 가지(feat/next)가 앞 change(first) 폴더도 건드리고 더 최근에 바뀌었어도, first 는 제 가지
        feat/first 의 PR 에 잇는다(android-context-app-links 가 #315 에 잡혀 Accept 가 「다른 change 도 있음」으로 막혔던 일)."""
        r = self.fixture["repos"]["o/r"]
        r["listing"]["open"]["nodes"] += [
            H.pr_node(20, "feat/first", paths=["openspec/changes/first/proposal.md"], updated=H.iso_ago(3)),
            H.pr_node(21, "feat/next", paths=["openspec/changes/first/record.md", "openspec/changes/next/proposal.md"],
                      updated=H.iso_ago(1))]
        for n, num in (("first", 20), ("first", 21), ("next", 21)):
            r["exprs"]["h%d:openspec/changes/%s" % (num, n)] = "t-%s-%d" % (n, num)
            r["trees"]["t-%s-%d" % (n, num)] = H.tree_node({"proposal.md": "# %s\n" % n})
        self.gh.set(self.fixture)
        c = by_key(self.run_collect()[0])
        self.assertEqual((c["r/first"]["pr"]["number"], c["r/next"]["pr"]["number"]), (20, 21))

    def test_archived_changes_sharing_history_pr_use_why(self):
        r = self.fixture["repos"]["o/r"]
        pr209 = {"number": 209, "url": "https://github.com/o/r/pull/209", "title": "여럿을 한꺼번에 archive", "state": "MERGED",
                 "isDraft": False, "mergeable": "UNKNOWN", "headRefName": "feat/many", "createdAt": H.iso_ago(2),
                 "updatedAt": H.iso_ago(1), "mergedAt": H.iso_ago(1), "closedAt": H.iso_ago(1)}
        for n in ("s1", "s2"):
            dated = "%s-%s" % (H.days_ago(1), n)
            r["listing"]["archive"]["entries"].append({"name": dated, "type": "tree", "oid": "t-" + n})
            r["trees"]["t-" + n] = H.tree_node({"proposal.md": "## Why\n\n%s 까닭.\n" % n})
            r["history"]["openspec/changes/archive/" + dated] = {"committedDate": H.iso_ago(1),
                                                                "associatedPullRequests": {"nodes": [pr209]}}
        self.gh.set(self.fixture)
        c = by_key(self.run_collect()[0])
        self.assertEqual((c["r/s1"]["title"], c["r/s2"]["title"]), ("s1 까닭.", "s2 까닭."))
        self.assertEqual(c["r/s1"]["pr"]["number"], 209)

    def test_gh_failure_keeps_previous(self):
        first, _, _ = self.run_collect()
        self.gh.set(dict(self.fixture, fail=True))
        again, _, _ = self.run_collect(now=H.NOW + 400)
        self.assertEqual([c["key"] for c in again], [c["key"] for c in first])
        self.assertTrue(any("GitHub 목록 실패" in m for m in self.logs))

    def test_gh_failure_without_cache_falls_back_to_local_main(self):
        self.gh.set(dict(self.fixture, fail=True))
        changes, _, _ = self.run_collect()
        c = by_key(changes)
        self.assertEqual(c["r/onmain"]["stage"], "스펙 반영 대기")   # 로컬 origin/main 에서
        # (v1.5) 새 작업 트리에 change 폴더만 있고(커밋 · 코드 없음) proposal 을 썼음 → 「proposal 검토」
        self.assertEqual(c["r/alpha"]["stage"], "proposal 검토")


if __name__ == "__main__":
    unittest.main()
