#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wtclean 시험 — 임시 폴더의 bare 원격 + 주 저장소 + 워크트리들만 쓴다.

진짜 워크트리 · 가지 · GitHub 은 건드리지 않는다:
  - 저장소 · 원격 · 워크트리는 모두 tempfile 아래에 만들고, GIT_CONFIG_GLOBAL 을 임시 파일로 바꾼다.
  - gh 는 wtclean.gh_prs 를 가짜 함수로 바꿔 끼운다(네트워크 없음).
  - 상태 폴더(잠금 · 로그)도 임시 폴더다. docker 확인은 끈다.
실행: python3 -m unittest -v test_wtclean   (scripts/ 에서)
"""
import contextlib
import fcntl
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wtclean  # noqa: E402

DAY = 86400.0
FAKE_NOW = time.time() + 30 * DAY  # 시험 시계: 만든 것은 모두 30일 묵은 셈


def sh(args, cwd=None, check=True, env=None):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if check and p.returncode != 0:
        raise AssertionError("%s 실패(%d): %s %s" % (" ".join(args), p.returncode, p.stdout.decode(),
                                                    p.stderr.decode()))
    return p.stdout.decode().strip()


def git(where, *args, check=True):
    return sh(["git", "-C", where] + list(args), check=check)


def write(path, data=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(data)


class Fixture(object):
    """origin.git(bare) ← main(주 체크아웃) + wt/ 아래 워크트리들."""

    def __init__(self, base):
        self.base = base
        self.origin = os.path.join(base, "origin.git")
        self.main = os.path.join(base, "main")
        self.wt = os.path.join(base, "wt")
        self.outside = os.path.join(base, "outside")
        self.state = os.path.join(base, "state")
        self.p = {}
        self.sha = {}
        self.prs = {}
        os.makedirs(self.wt)
        os.makedirs(self.outside)
        sh(["git", "init", "-q", "--bare", "-b", "main", self.origin])
        sh(["git", "init", "-q", "-b", "main", self.main])
        write(os.path.join(self.main, ".gitignore"), "node_modules/\n/desktop/node_modules\n.env\nout/\ninner/\n")
        write(os.path.join(self.main, "README.md"), "hello\n")
        write(os.path.join(self.main, "desktop", "README.md"), "desktop\n")
        git(self.main, "add", "-A")
        git(self.main, "commit", "-q", "-m", "init")
        self.sha["init"] = git(self.main, "rev-parse", "HEAD")
        git(self.main, "remote", "add", "origin", self.origin)
        git(self.main, "push", "-q", "-u", "origin", "main")
        git(self.main, "remote", "set-head", "origin", "main")

    def add(self, name, branch=None, start="origin/main", detach=False):
        path = os.path.join(self.wt, name)
        if detach:
            git(self.main, "worktree", "add", "-q", "--detach", path, start)
        else:
            git(self.main, "worktree", "add", "-q", "-b", branch, path, start)
        self.p[name] = path
        return path

    def commit(self, path, fname, msg):
        write(os.path.join(path, fname), msg + "\n")
        git(path, "add", fname)
        git(path, "commit", "-q", "-m", msg)
        return git(path, "rev-parse", "HEAD")

    def main_merge(self, branch, squash=False):
        git(self.main, "fetch", "-q", "origin")
        git(self.main, "merge", "-q", "--ff-only", "origin/main")
        if squash:
            git(self.main, "merge", "-q", "--squash", branch)
            git(self.main, "commit", "-q", "-m", "squash " + branch)
        else:
            git(self.main, "merge", "-q", "--no-ff", "-m", "merge " + branch, branch)
        git(self.main, "push", "-q", "origin", "main")
        git(self.main, "fetch", "-q", "origin")

    def pr(self, branch, state, oid, number, base="main", on_remote=True):
        if on_remote:  # GitHub 처럼 원격에 PR 머리를 남긴다
            git(self.main, "push", "-q", "origin", "%s:refs/pull/%d/head" % (oid, number))
        self.prs.setdefault(branch, []).append({
            "number": number, "state": state, "headRefName": branch, "headRefOid": oid, "baseRefName": base,
            "isCrossRepository": False, "mergedAt": "2026-11-01T00:00:00Z" if state == "MERGED" else None,
            "url": "https://github.com/test/repo/pull/%d" % number})

    def build(self):
        # 병합 끝(병합 커밋)
        p = self.add("merged", "feat/merged")
        self.sha["merged"] = self.commit(p, "merged.txt", "merged work")
        git(p, "push", "-q", "-u", "origin", "feat/merged")
        self.main_merge("feat/merged")
        # 병합 끝(스쿼시) — 원격 가지는 병합 뒤 지워짐(GitHub 「delete branch」), 로컬 가지는 upstream 없음
        p = self.add("squash", "feat/squash")
        self.commit(p, "s1.txt", "squash one")
        self.sha["squash"] = self.commit(p, "s2.txt", "squash two")
        git(p, "push", "-q", "origin", "feat/squash")
        self.main_merge("feat/squash", squash=True)
        git(self.main, "push", "-q", "origin", "--delete", "feat/squash")
        git(self.main, "fetch", "-q", "--prune", "origin")
        self.pr("feat/squash", "MERGED", self.sha["squash"], 11)
        # 스쿼시 병합 뒤 새 커밋
        p = self.add("after", "feat/after")
        oid = self.commit(p, "a1.txt", "after one")
        git(p, "push", "-q", "origin", "feat/after")
        self.main_merge("feat/after", squash=True)
        self.pr("feat/after", "MERGED", oid, 12)
        self.sha["after"] = self.commit(p, "a2.txt", "after two (not pushed)")
        # 병합 안 된 커밋(올리지도 않음), PR 열림, PR 닫힘
        p = self.add("wip", "feat/wip")
        self.commit(p, "wip.txt", "wip")
        p = self.add("open", "feat/open")
        oid = self.commit(p, "open.txt", "open")
        git(p, "push", "-q", "origin", "feat/open")
        self.pr("feat/open", "OPEN", oid, 13)
        p = self.add("closed", "feat/closed")
        oid = self.commit(p, "closed.txt", "closed")
        git(p, "push", "-q", "origin", "feat/closed")
        self.pr("feat/closed", "CLOSED", oid, 14)
        # 구현 없음과 그 변형들(모두 origin/main 에서 바로 만든 가지)
        self.add("noimpl", "feat/noimpl")
        p = self.add("dirty", "feat/dirty")
        write(os.path.join(p, "README.md"), "changed\n")
        p = self.add("untracked", "feat/untracked")
        write(os.path.join(p, "notes.txt"), "mine\n")
        p = self.add("ignored", "feat/ignored")
        write(os.path.join(p, "node_modules", "pkg", "index.js"), "x\n")
        write(os.path.join(p, ".env"), "SECRET=dummy\n")
        # 빌려 주는 곳 셋: 상대 링크(추적 안 됨), 절대 링크(무시됨), 바깥 폴더의 링크 사슬
        p = self.add("lender", "feat/lender")
        write(os.path.join(p, "node_modules", "lib.js"), "lib\n")
        p = self.add("lender2", "feat/lender2")
        write(os.path.join(p, "desktop", "node_modules", "dlib.js"), "dlib\n")
        p = self.add("lender3", "feat/lender3")
        write(os.path.join(p, "node_modules", "l3.js"), "l3\n")
        p = self.add("borrower", "feat/borrower")
        os.symlink("../lender/node_modules", os.path.join(p, "node_modules"))
        os.symlink(os.path.join(self.p["lender2"], "desktop", "node_modules"),
                   os.path.join(p, "desktop", "node_modules"))
        os.symlink(os.path.join(self.p["lender3"], "node_modules"), os.path.join(self.outside, "hop"))
        os.symlink("hop", os.path.join(self.outside, "chain"))
        # 최근 · keep · detached · 잠김 · 무시된 영상 · 무시된 저장소 · 쓰는 중 · 안에 워크트리
        p = self.add("recent", "feat/recent")
        os.utime(os.path.join(p, "README.md"), (FAKE_NOW - 3600, FAKE_NOW - 3600))
        self.add("keepme", "feat/keepme")
        self.add("detmerged", start=self.sha["init"], detach=True)
        p = self.add("detwip", start="origin/main", detach=True)
        self.commit(p, "det.txt", "detached work")
        self.add("locked", "feat/locked")
        git(self.main, "worktree", "lock", "--reason", "test", self.p["locked"])
        p = self.add("media", "feat/media")
        write(os.path.join(p, "out", "rec", "demo.mp4"), "fake video\n")
        p = self.add("ignrepo", "feat/ignrepo")
        os.makedirs(os.path.join(p, "out", "clone", ".git"))
        self.add("inuse", "feat/inuse")
        self.add("openfile", "feat/openfile")
        write(os.path.join(self.p["openfile"], "out", "log.txt"), "log\n")
        self.add("outer", "feat/outer")
        p = os.path.join(self.p["outer"], "inner")
        git(self.main, "worktree", "add", "-q", "-b", "feat/inner", p, "origin/main")
        self.p["inner"] = p
        return self

    def config(self, **over):
        c = {
            "repos": [{"path": self.main, "github": "test/repo"}],
            "keep": [self.p["keepme"]],
            "remote": "origin",
            "idle_days": 2,
            "min_idle_days": 1,
            "fetch": True,
            "link_depth": 3,
            "link_roots": [{"path": self.outside, "depth": 2}],
            "discover_roots": [{"path": self.base, "depth": 3}],
            "skip_dirs": [".git"],
            "skip_paths": [],
            "ignored_skip_dirs": ["node_modules"],
            "media_ext": [".mp4", ".wav"],
            "disposable_links": ["node_modules", "*/node_modules"],
            "check_processes": True,
            "check_docker": False,
            "workers": 4,
            "state_dir": self.state,
            "disk_path": self.base,
            "test_mode": True,
        }
        c.update(over)
        path = os.path.join(self.base, "config.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(c, f)
        return path


REMOVABLE = {"merged", "squash", "noimpl", "ignored", "borrower", "detmerged", "inner"}
KEPT = {
    "after": "after-merge", "wip": "unmerged", "open": "pr-open", "closed": "pr-closed", "dirty": "dirty",
    "untracked": "dirty", "lender": "lender", "lender2": "lender", "lender3": "lender", "recent": "recent",
    "keepme": "keep", "detwip": "detached-unmerged", "locked": "locked", "media": "ignored-media",
    "ignrepo": "ignored-repo", "inuse": "in-use", "openfile": "in-use", "outer": "nested",
}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="wtclean-test-"))
        self.env_saved = dict(os.environ)
        gc = os.path.join(self.tmp, "gitconfig")
        write(gc, "[user]\n\tname = t\n\temail = t@example.com\n[commit]\n\tgpgsign = false\n"
                  "[init]\n\tdefaultBranch = main\n[protocol \"file\"]\n\tallow = always\n"
                  "[core]\n\thooksPath = /dev/null\n[advice]\n\tdetachedHead = false\n")
        os.environ.update(GIT_CONFIG_GLOBAL=gc, GIT_CONFIG_NOSYSTEM="1", WTCLEAN_TEST_NOW=str(FAKE_NOW))
        for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            os.environ.pop(k, None)
        self.fx = Fixture(os.path.join(self.tmp, "fx")).build()
        self.procs = []
        # 쓰는 중: cwd 가 워크트리 안인 sleep(LISTEN 도 함께), 그리고 cwd 는 밖이고 파일만 연 프로세스
        self.procs.append(subprocess.Popen(
            [sys.executable, "-c", "import socket,time;s=socket.socket();s.bind(('127.0.0.1',0));s.listen();"
                                   "time.sleep(600)"], cwd=self.fx.p["inuse"]))
        self.procs.append(subprocess.Popen(
            [sys.executable, "-c", "import sys,time;f=open(sys.argv[1]);time.sleep(600)",
             os.path.join(self.fx.p["openfile"], "out", "log.txt")], cwd="/"))
        time.sleep(0.5)
        self.real_gh = wtclean.gh_prs
        prs = self.fx.prs
        wtclean.gh_prs = lambda cfg, slug, branch: list(prs.get(branch, []))
        wtclean._gh_cache.clear()
        self.cfgpath = self.fx.config()

    def tearDown(self):
        wtclean.gh_prs = self.real_gh
        for p in self.procs:
            p.kill()
            p.wait()
        os.environ.clear()
        os.environ.update(self.env_saved)
        subprocess.run(["chmod", "-R", "u+w", self.tmp])
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cli(self, *argv):
        out = io.StringIO()
        code = None
        with contextlib.redirect_stdout(out):
            try:
                code = wtclean.main(["--config", self.cfgpath] + list(argv))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def scan(self, *extra):
        code, out = self.cli("scan", "--json", *extra)
        self.assertEqual(code, 0, out)
        rep = json.loads(out)
        items = {}
        for r in rep["repos"]:
            for i in r["items"]:
                items[i["path"]] = i
        return rep, items

    def by_name(self, items):
        inv = dict((v, k) for k, v in self.fx.p.items())
        out = {}
        for path, i in items.items():
            if path in inv:
                out[inv[path]] = i
        return out

    def branches(self):
        return set(git(self.fx.main, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split())


class ScanTest(Base):
    def test_verdicts_and_reasons(self):
        rep, items = self.scan()
        main = items[self.fx.main]
        self.assertEqual(main["primary"], "main")
        self.assertFalse(main["removable"])
        named = self.by_name(items)
        self.assertEqual(set(n for n, i in named.items() if i["removable"]), REMOVABLE)
        for n, code in KEPT.items():
            self.assertFalse(named[n]["removable"], n)
            self.assertEqual(named[n]["primary"], code, "%s: %s" % (n, named[n]["reasons"]))
        self.assertEqual(named["merged"]["verdict"], "merged")
        self.assertEqual(named["merged"]["kind"], "ancestor")
        self.assertEqual(named["squash"]["kind"], "squash")
        self.assertEqual(named["squash"]["pr"]["number"], 11)
        self.assertEqual(named["noimpl"]["verdict"], "noimpl")
        self.assertEqual(named["detmerged"]["kind"], "detached")
        codes = lambda n: [r["code"] for r in named[n]["reasons"]]  # noqa: E731
        self.assertIn("unpushed", codes("wip"))
        self.assertIn("unpushed", codes("after"))
        self.assertNotIn("unpushed", codes("open"))
        self.assertIn("LISTEN", " ".join(r["detail"] for r in named["inuse"]["reasons"]))
        self.assertIn("열린 파일", " ".join(r["detail"] for r in named["openfile"]["reasons"]))
        lent = " ".join(r["detail"] for r in named["lender3"]["reasons"])
        self.assertIn("outside", lent)
        self.assertEqual(named["media"]["ignored_media"]["count"], 1)
        self.assertEqual(rep["totals"]["removable"], len(REMOVABLE))
        self.assertTrue(all(named[n]["size_bytes"] for n in REMOVABLE))
        self.assertIsNone(rep["repos"][0]["error"])
        self.assertEqual(rep["repos"][0]["fetch"], "ok")

    def test_text_output(self):
        code, out = self.cli("scan", "--no-size")
        self.assertEqual(code, 0)
        self.assertIn("지울 대상 %d개" % len(REMOVABLE), out)
        self.assertIn("PR 닫힘(병합 없이) — 사람이 판단", out)

    def test_gh_failure_keeps_squash(self):
        def boom(cfg, slug, branch):
            raise wtclean.GhError("offline")
        wtclean.gh_prs = boom
        _, items = self.scan("--no-size")
        named = self.by_name(items)
        self.assertEqual(named["squash"]["primary"], "gh-error")
        self.assertTrue(named["merged"]["removable"])  # 기본 가지에 들어간 것은 gh 없이도 안다

    def test_idle_minimum(self):
        code, _ = self.cli("scan", "--idle", "0.5")
        self.assertEqual(code, wtclean.EXIT_USAGE)

    def test_recent_window(self):
        _, items = self.scan("--no-size", "--idle", "40")  # 40일 창이면 30일 묵은 것도 모두 최근
        named = self.by_name(items)
        self.assertFalse(any(named[n]["removable"] for n in REMOVABLE))
        self.assertTrue(all("recent" in [r["code"] for r in named[n]["reasons"]] for n in REMOVABLE))

    def test_discover(self):
        other = os.path.join(self.tmp, "fx", "other")
        sh(["git", "init", "-q", "-b", "main", other])
        write(os.path.join(other, "a.txt"), "a\n")
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "a")
        git(other, "worktree", "add", "-q", "-b", "x", os.path.join(self.tmp, "fx", "other-x"))
        code, out = self.cli("scan", "--json", "--discover", "--no-size", "--no-fetch")
        rep = json.loads(out)
        commons = [d["common_dir"] for d in rep["discover"]]
        self.assertIn(os.path.join(other, ".git"), commons)
        self.assertNotIn(os.path.join(self.fx.main, ".git"), commons)

    def test_parse_docker(self):
        out = "/web\trunning\t/host_mnt/Users/x/wt/a/data\t/Users/x/wt/a/conf.yml\n/db\texited\n"
        self.assertEqual(wtclean.parse_docker(out), [("web", "running", "/Users/x/wt/a/data"),
                                                     ("web", "running", "/Users/x/wt/a/conf.yml")])


class CleanTest(Base):
    def test_dry_run_removes_nothing(self):
        before = self.branches()
        code, out = self.cli("clean", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("[미리 보기]", out)
        for n in self.fx.p:
            self.assertTrue(os.path.isdir(self.fx.p[n]), n)
        self.assertEqual(self.branches(), before)

    def test_clean(self):
        lender_files = [os.path.join(self.fx.p["lender"], "node_modules", "lib.js"),
                        os.path.join(self.fx.p["lender2"], "desktop", "node_modules", "dlib.js"),
                        os.path.join(self.fx.p["lender3"], "node_modules", "l3.js")]
        code, out = self.cli("clean")
        self.assertEqual(code, 0, out)
        for n in REMOVABLE:
            self.assertFalse(os.path.lexists(self.fx.p[n]), "%s 가 남음\n%s" % (n, out))
        for n in KEPT:
            self.assertTrue(os.path.isdir(self.fx.p[n]), "%s 가 지워짐\n%s" % (n, out))
        self.assertTrue(os.path.isdir(self.fx.main))
        self.assertTrue(os.path.isfile(os.path.join(self.fx.main, "README.md")))
        for f in lender_files:
            self.assertTrue(os.path.isfile(f), "빌려 준 파일이 사라짐: " + f)
        self.assertTrue(os.path.isfile(os.path.join(self.fx.outside, "chain", "l3.js")))
        # 남은 워크트리 목록은 git 에서도 정리됨
        listed = git(self.fx.main, "worktree", "list", "--porcelain")
        for n in REMOVABLE:
            self.assertNotIn("worktree " + self.fx.p[n] + "\n", listed + "\n")
        # 가지: 병합 끝(-d) · 스쿼시(-D, PR 끝과 같음) · 구현 없음(-d) 은 지움, 남긴 것은 그대로
        b = self.branches()
        for gone in ("feat/merged", "feat/squash", "feat/noimpl", "feat/ignored", "feat/borrower", "feat/inner"):
            self.assertNotIn(gone, b)
        for kept in ("main", "feat/after", "feat/wip", "feat/open", "feat/closed", "feat/dirty", "feat/lender",
                     "feat/keepme", "feat/locked", "feat/outer"):
            self.assertIn(kept, b)
        # 원격 가지는 건드리지 않음
        self.assertIn("feat/merged", sh(["git", "--git-dir", self.fx.origin, "branch", "--list", "feat/merged"]))
        # 로그: 되살리기용 기록
        logs = sorted(os.listdir(os.path.join(self.fx.state, "log")))
        with open(os.path.join(self.fx.state, "log", logs[-1]), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count("@removed "), len(REMOVABLE))
        self.assertIn('"method": "-D"', text)
        self.assertIn('"method": "-d"', text)
        self.assertIn("디스크 남은 공간", out)
        self.assertIn("지운 워크트리: %d개" % len(REMOVABLE), out)
        self.assertNotIn("지운 워크트리: %d개 0 B" % len(REMOVABLE), out)
        # 다시 돌리면: 빌리던 borrower · 안에 있던 inner 가 없어졌으니 lender · lender2 · outer 가 대상이 된다.
        # 바깥 폴더의 링크 사슬이 가리키는 lender3 은 계속 남는다.
        code, out2 = self.cli("clean")
        self.assertEqual(code, 0, out2)
        self.assertIn("대상 워크트리 3개", out2)
        for n in ("lender", "lender2", "outer"):
            self.assertFalse(os.path.lexists(self.fx.p[n]), n)
        self.assertTrue(os.path.isdir(self.fx.p["lender3"]))
        self.assertTrue(os.path.isfile(os.path.join(self.fx.outside, "chain", "l3.js")))
        code, out3 = self.cli("clean")
        self.assertIn("대상 워크트리 0개", out3)

    def test_only(self):
        code, out = self.cli("clean", "--only", self.fx.p["noimpl"], "--only", self.fx.p["wip"],
                             "--only", self.fx.main)
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.fx.p["noimpl"]))
        self.assertTrue(os.path.isdir(self.fx.p["merged"]))
        self.assertTrue(os.path.isdir(self.fx.p["wip"]))
        self.assertTrue(os.path.isdir(self.fx.main))
        self.assertIn("대상 아님", out)

    def test_lock(self):
        os.makedirs(self.fx.state, exist_ok=True)
        fd = os.open(os.path.join(self.fx.state, "lock"), os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            code, _ = self.cli("clean")
            self.assertEqual(code, wtclean.EXIT_LOCKED)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
        self.assertTrue(os.path.isdir(self.fx.p["noimpl"]))

    def test_changed_after_scan_is_skipped(self):
        """scan 과 지우기 사이에 생긴 변경: 다시 확인에서 걸러진다."""
        orig = wtclean.recheck

        def racy(cfg, world, wt):
            if wt.path == self.fx.p["noimpl"]:
                write(os.path.join(wt.path, "late.txt"), "late\n")
            return orig(cfg, world, wt)
        wtclean.recheck = racy
        try:
            code, out = self.cli("clean")
        finally:
            wtclean.recheck = orig
        self.assertEqual(code, wtclean.EXIT_PARTIAL, out)
        self.assertTrue(os.path.isfile(os.path.join(self.fx.p["noimpl"], "late.txt")))
        self.assertIn("feat/noimpl", self.branches())
        self.assertFalse(os.path.exists(self.fx.p["merged"]))

    def test_git_refuses_and_links_come_back(self):
        """다시 확인 뒤에 생긴 변경(경합): git 이 --force 없이 거절하고, 없앴던 링크는 되돌린다."""
        orig = wtclean.recheck

        def racy(cfg, world, wt):
            res = orig(cfg, world, wt)
            if wt.path == self.fx.p["borrower"]:
                write(os.path.join(wt.path, "late.txt"), "late\n")
            return res
        wtclean.recheck = racy
        try:
            code, out = self.cli("clean")
        finally:
            wtclean.recheck = orig
        self.assertEqual(code, wtclean.EXIT_PARTIAL, out)
        b = self.fx.p["borrower"]
        self.assertTrue(os.path.isfile(os.path.join(b, "late.txt")))
        self.assertTrue(os.path.islink(os.path.join(b, "node_modules")))
        self.assertTrue(os.path.isfile(os.path.join(b, "node_modules", "lib.js")))
        self.assertIn("git 이 거절", out)
        self.assertIn("feat/borrower", self.branches())

    def test_unpushed_never_removed(self):
        """gh 가 「이 커밋으로 병합됨」이라고 해도 그 커밋이 원격(refs/pull/N/head)에 없으면 지우지 않는다."""
        p = self.fx.add("sneaky", "feat/sneaky")
        oid = self.fx.commit(p, "x.txt", "local only")
        self.fx.pr("feat/sneaky", "MERGED", oid, 99, on_remote=False)
        _, items = self.scan("--no-size")
        i = items[p]
        self.assertEqual(i["kind"], "squash")
        self.assertFalse(i["removable"])
        self.assertIn("unpushed", [r["code"] for r in i["reasons"]])
        code, out = self.cli("clean")
        self.assertTrue(os.path.isdir(p))
        self.assertEqual(git(p, "rev-parse", "HEAD"), oid)
        self.assertIn("feat/sneaky", self.branches())


class RestoreTest(Base):
    def test_restore(self):
        code, out = self.cli("clean")
        self.assertEqual(code, 0, out)
        # 스쿼시: 가지는 -D 로 지워졌으니 detached 로
        p = self.fx.p["squash"]
        code, out = self.cli("restore", p)
        self.assertEqual(code, 0, out)
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.fx.sha["squash"])
        self.assertEqual(git(p, "rev-parse", "--abbrev-ref", "HEAD"), "HEAD")
        self.assertIn("switch -c feat/squash", out)
        # 가지가 같은 커밋에 다시 있으면 그 가지로
        p = self.fx.p["merged"]
        git(self.fx.main, "branch", "feat/merged", self.fx.sha["merged"])
        code, out = self.cli("restore", p)
        self.assertEqual(code, 0, out)
        self.assertEqual(git(p, "rev-parse", "--abbrev-ref", "HEAD"), "feat/merged")
        # 없앴던 node_modules 링크도 다시 만든다
        p = self.fx.p["borrower"]
        code, out = self.cli("restore", p)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.islink(os.path.join(p, "node_modules")))
        self.assertTrue(os.path.isfile(os.path.join(p, "node_modules", "lib.js")))
        # 이미 있는 경로 · 기록 없는 경로는 거절
        code, _ = self.cli("restore", self.fx.p["squash"])
        self.assertEqual(code, wtclean.EXIT_USAGE)
        code, _ = self.cli("restore", self.fx.p["wip"])
        self.assertEqual(code, wtclean.EXIT_USAGE)


class SubmoduleTest(unittest.TestCase):
    """채워진 서브모듈이 있는 워크트리: git 이 --force 없이 지우지 않으니 미리 남김으로 보고한다."""

    def test_populated_submodule(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="wtclean-sub-"))
        saved = dict(os.environ)
        try:
            gc = os.path.join(tmp, "gitconfig")
            write(gc, "[user]\n\tname = t\n\temail = t@example.com\n[protocol \"file\"]\n\tallow = always\n"
                      "[commit]\n\tgpgsign = false\n")
            os.environ.update(GIT_CONFIG_GLOBAL=gc, GIT_CONFIG_NOSYSTEM="1", WTCLEAN_TEST_NOW=str(FAKE_NOW))
            sub = os.path.join(tmp, "sub")
            sh(["git", "init", "-q", "-b", "main", sub])
            write(os.path.join(sub, "s.txt"), "s\n")
            git(sub, "add", "-A")
            git(sub, "commit", "-q", "-m", "s")
            origin = os.path.join(tmp, "origin.git")
            main = os.path.join(tmp, "main")
            sh(["git", "init", "-q", "--bare", "-b", "main", origin])
            sh(["git", "init", "-q", "-b", "main", main])
            git(main, "submodule", "add", "-q", sub, "lib/sub")
            git(main, "commit", "-q", "-m", "with sub")
            git(main, "remote", "add", "origin", origin)
            git(main, "push", "-q", "-u", "origin", "main")
            git(main, "remote", "set-head", "origin", "main")
            a = os.path.join(tmp, "wt-a")
            b = os.path.join(tmp, "wt-b")
            git(main, "worktree", "add", "-q", "-b", "a", a, "origin/main")
            git(main, "worktree", "add", "-q", "-b", "b", b, "origin/main")
            git(a, "submodule", "update", "-q", "--init")
            cfgp = os.path.join(tmp, "config.json")
            with open(cfgp, "w") as f:
                json.dump({"repos": [{"path": main, "github": "t/sub"}], "keep": [], "link_roots": [],
                           "discover_roots": [], "check_docker": False, "state_dir": os.path.join(tmp, "state"),
                           "disk_path": tmp, "test_mode": True}, f)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = wtclean.main(["--config", cfgp, "clean"])
            self.assertEqual(code, 0, out.getvalue())
            self.assertTrue(os.path.isdir(a), out.getvalue())
            self.assertFalse(os.path.exists(b), out.getvalue())
            self.assertIn("서브모듈", out.getvalue())
        finally:
            os.environ.clear()
            os.environ.update(saved)
            shutil.rmtree(tmp, ignore_errors=True)


class SubmoduleGitdirTest(unittest.TestCase):
    """config 의 repos 가 서브모듈 git 폴더(.git/modules/…)일 때: 프런트엔드를 서브모듈로 둔 저장소와 같은 모양."""

    def test_module_gitdir_repo(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="wtclean-mod-"))
        saved = dict(os.environ)
        try:
            gc = os.path.join(tmp, "gitconfig")
            write(gc, "[user]\n\tname = t\n\temail = t@example.com\n[protocol \"file\"]\n\tallow = always\n"
                      "[commit]\n\tgpgsign = false\n[advice]\n\tdetachedHead = false\n")
            os.environ.update(GIT_CONFIG_GLOBAL=gc, GIT_CONFIG_NOSYSTEM="1", WTCLEAN_TEST_NOW=str(FAKE_NOW))
            front = os.path.join(tmp, "front.git")
            seed = os.path.join(tmp, "seed")
            sh(["git", "init", "-q", "--bare", "-b", "main", front])
            sh(["git", "init", "-q", "-b", "main", seed])
            write(os.path.join(seed, "app.txt"), "app\n")
            git(seed, "add", "-A")
            git(seed, "commit", "-q", "-m", "app")
            git(seed, "push", "-q", front, "main")
            sup = os.path.join(tmp, "super")
            sh(["git", "init", "-q", "-b", "main", sup])
            git(sup, "submodule", "add", "-q", front, "services/frontend")
            git(sup, "commit", "-q", "-m", "add front")
            mod = os.path.join(sup, ".git", "modules", "services", "frontend")
            self.assertTrue(os.path.isdir(mod))
            checkout = os.path.join(sup, "services", "frontend")
            w1 = os.path.join(tmp, "wt", "frontend-done")
            w2 = os.path.join(tmp, "wt", "frontend-wip")
            git(mod, "worktree", "add", "-q", "-b", "fix/done", w1, "origin/main")
            git(mod, "worktree", "add", "-q", "-b", "fix/wip", w2, "origin/main")
            write(os.path.join(w2, "wip.txt"), "wip\n")
            git(w2, "add", "wip.txt")
            git(w2, "commit", "-q", "-m", "wip")
            cfgp = os.path.join(tmp, "config.json")
            with open(cfgp, "w") as f:
                json.dump({"repos": [{"path": mod, "github": "t/front"}], "keep": [], "link_roots": [],
                           "discover_roots": [], "check_docker": False, "state_dir": os.path.join(tmp, "state"),
                           "disk_path": tmp, "test_mode": True}, f)
            real_gh = wtclean.gh_prs
            wtclean.gh_prs = lambda cfg, slug, branch: []
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = wtclean.main(["--config", cfgp, "scan", "--json", "--no-size"])
                rep = json.loads(out.getvalue())
                items = dict((i["path"], i) for i in rep["repos"][0]["items"])
                self.assertIn(checkout, rep["repos"][0]["protected"])
                self.assertEqual(items[mod]["primary"], "main")
                self.assertTrue(items[w1]["removable"], items[w1])
                self.assertEqual(items[w2]["primary"], "unmerged")
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = wtclean.main(["--config", cfgp, "clean"])
            finally:
                wtclean.gh_prs = real_gh
            self.assertEqual(code, 0, out.getvalue())
            self.assertFalse(os.path.exists(w1), out.getvalue())
            self.assertTrue(os.path.isdir(w2))
            self.assertTrue(os.path.isfile(os.path.join(checkout, "app.txt")))
            self.assertTrue(os.path.isdir(mod))
            self.assertEqual(git(mod, "branch", "--list", "fix/done"), "")
            self.assertIn("fix/wip", git(mod, "branch", "--list", "fix/wip"))
        finally:
            os.environ.clear()
            os.environ.update(saved)
            shutil.rmtree(tmp, ignore_errors=True)


class ExampleConfigTest(unittest.TestCase):
    """복사만 하고 채우지 않은 config.example.json 으로는 아무것도 하지 않는다."""

    def test_example_config_refused(self):
        p = subprocess.run([sys.executable, os.path.join(HERE, "wtclean.py"), "--config",
                            os.path.join(HERE, "config.example.json"), "scan", "--no-fetch", "--no-size"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertIn("자리표시", p.stderr)

    def test_example_config_shape(self):
        with open(os.path.join(HERE, "config.example.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        self.assertNotIn("test_mode", cfg)
        self.assertGreaterEqual(cfg["idle_days"], 2)
        self.assertIn("main", cfg["protected_branches"])


if __name__ == "__main__":
    unittest.main()
