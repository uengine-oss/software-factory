#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wtclean — 병합이 끝났거나 구현이 없는 git 워크트리를 찾아, 지워도 되는 것만 지운다.

명령
  scan    [--idle N] [--json] [--discover] [--no-fetch] [--no-size] [--repo 경로 ...]
          읽기만(원격 fetch · gh 조회는 한다). 저장소별 워크트리 · 크기 · 판정(병합 끝 / 구현 없음 / 남김 + 까닭).
  clean   [--idle N] [--dry-run] [--repo 경로 ...] [--only 워크트리 경로 ...] [--no-fetch]
          대상마다 다시 확인 → git worktree remove(--force 없이) → git worktree prune → 로컬 가지 git branch -d.
  restore <워크트리 경로> [--commit SHA]
          로그에 적힌 HEAD 커밋으로 git worktree add(가지가 지워졌으면 detached).

규칙은 ../SKILL.md 와 config.json. 표준 라이브러리 + git + gh (+ lsof · ps · du · docker 확인) 만 쓴다(Python 3.9).
config.json 은 사람마다 만든다: config.example.json 을 복사해 repos · keep 의 <…> 자리표시를 채운다
(--config 또는 WTCLEAN_CONFIG 로 다른 위치를 가리켜도 된다). 자리표시가 남아 있으면 실행하지 않는다.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
try:
    import fcntl
except ImportError:  # Windows — 같은 배타 잠금을 msvcrt 로(파일 첫 1바이트 · 닫거나 프로세스가 끝나면 풀림)
    import msvcrt

    class fcntl:  # noqa: N801 — 이 파일이 쓰는 fcntl.flock 꼴만
        LOCK_EX, LOCK_NB, LOCK_UN = 2, 4, 8

        @staticmethod
        def flock(f, op):
            import os as _os
            import time as _time
            fd = f if isinstance(f, int) else f.fileno()
            _os.lseek(fd, 0, _os.SEEK_SET)
            if op & 8:
                try:
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
                return
            while True:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    return
                except OSError:
                    if op & 4:
                        raise BlockingIOError("잠겨 있음")
                    _time.sleep(0.05)
import fnmatch
import glob
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "config.json")
EXAMPLE_CONFIG = os.path.join(HERE, "config.example.json")
PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9_]*>")


def placeholders(raw):
    """설정 안에 남은 <YOUR_…> 같은 자리표시 목록."""
    return sorted(set(PLACEHOLDER.findall(json.dumps(raw, ensure_ascii=False))))
DAY = 86400.0
SHA_RE = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")

EXIT_OK, EXIT_ERR, EXIT_USAGE, EXIT_LOCKED, EXIT_PARTIAL = 0, 1, 2, 3, 4

VERDICT_KO = {"merged": "병합 끝", "noimpl": "구현 없음", "keep": "남김"}
KIND_KO = {
    "ancestor": "기본 가지에 들어감",
    "squash": "PR 병합(스쿼시 · 리베이스 — 커밋은 원격 PR 에 남음)",
    "detached": "detached · 기본 가지에 있음",
}

REASON_KO = {
    "main": "주 체크아웃",
    "repo-path": "설정의 저장소 경로",
    "bare": "bare 저장소",
    "unsafe-path": "지우면 안 되는 위치",
    "keep": "남기라고 한 경로(config keep)",
    "prunable": "폴더 없음(git worktree prune 대상)",
    "locked": "잠김(git worktree lock)",
    "git-error": "git 이 읽지 못함",
    "no-base": "원격 기본 가지를 모름",
    "pr-open": "PR 열림",
    "pr-closed": "PR 닫힘(병합 없이) — 사람이 판단",
    "after-merge": "병합 뒤 새 커밋",
    "pr-other-base": "기본 가지가 아닌 곳에 병합 — 사람이 판단",
    "pr-head-missing": "PR 끝 커밋이 로컬에 없음",
    "gh-error": "gh 조회 실패",
    "no-github": "GitHub 저장소를 모름(스쿼시 병합 확인 못 함)",
    "unmerged": "병합 안 된 커밋",
    "detached-unmerged": "detached · 기본 가지에 없는 커밋",
    "in-use": "쓰는 중",
    "proc-unknown": "쓰는 중인지 확인 못 함",
    "container": "컨테이너가 씀",
    "dirty": "변경 있음",
    "unpushed": "올리지 않은 커밋",
    "lender": "빌려 주는 곳(다른 곳의 링크가 가리킴)",
    "nested": "안에 다른 워크트리 · 저장소",
    "in-other-repo": "다른 저장소의 워크트리 안에 있음(서브모듈 자리일 수 있음)",
    "submodule": "서브모듈이 채워짐(git 이 --force 없이 지우지 않음)",
    "ignored-repo": "무시된 폴더 안에 git 저장소",
    "ignored-media": "무시된 영상 · 소리(video-cleanup 먼저)",
    "ignored-unknown": "무시된 파일을 다 보지 못함",
    "recent": "최근 바뀜",
    "changed": "scan 뒤 바뀜",
    "git-refused": "git 이 거절",
}

# 대표 까닭(까닭별 수를 셀 때 쓰는 것)은 이 순서에서 가장 앞에 오는 것.
REASON_ORDER = [
    "main", "repo-path", "bare", "unsafe-path", "keep", "prunable", "locked", "git-error", "no-base",
    "pr-open", "pr-closed", "after-merge", "pr-other-base", "pr-head-missing", "gh-error", "no-github",
    "unmerged", "detached-unmerged",
    "in-use", "proc-unknown", "container", "dirty", "unpushed", "lender", "nested", "in-other-repo", "submodule",
    "ignored-repo", "ignored-media", "ignored-unknown", "recent", "changed", "git-refused",
]
RANK = dict((c, i) for i, c in enumerate(REASON_ORDER))


# ---------------------------------------------------------------- 작은 도구

def nfc(s):
    return unicodedata.normalize("NFC", s)


def fkey(s):
    """경로 비교 키. macOS 파일 이름은 NFD 일 수 있고 APFS 는 대소문자를 가리지 않는다."""
    return nfc(os.path.normpath(s)).casefold()


def under(path, base):
    """path 가 base 와 같거나 그 아래인가(정규화 · 대소문자 무시)."""
    p, b = fkey(path), fkey(base)
    if p == b:
        return True
    return p.startswith(b.rstrip(os.sep) + os.sep)


def strictly_under(path, base):
    return under(path, base) and fkey(path) != fkey(base)


def real(p):
    try:
        return os.path.realpath(p)
    except OSError:
        return os.path.normpath(p)


def human(n):
    if n is None:
        return "?"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0
    return "%.1f TB" % n


def iso(ts):
    if not ts:
        return None
    return _dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def tilde(p):
    home = os.path.expanduser("~")
    if p == home:
        return "~"
    if p.startswith(home + os.sep):
        return "~" + p[len(home):]
    return p


def tail(s, n=4):
    lines = [l for l in (s or "").strip().splitlines() if l.strip()]
    return " / ".join(lines[-n:])


def die(msg, code=EXIT_ERR):
    sys.stderr.write("wtclean: %s\n" % msg)
    sys.exit(code)


def run(cmd, timeout=None, env=None, cwd=None):
    """(rc, stdout, stderr). 실행 파일이 없으면 127, 시간 초과는 124."""
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                           timeout=timeout, env=env, cwd=cwd)
    except FileNotFoundError as e:
        return 127, "", str(e)
    except subprocess.TimeoutExpired:
        return 124, "", "시간 초과(%ss)" % timeout
    except OSError as e:
        return 126, "", str(e)
    return (p.returncode, p.stdout.decode("utf-8", "surrogateescape"),
            p.stderr.decode("utf-8", "surrogateescape"))


def git_env():
    env = dict(os.environ)
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_PREFIX",
              "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(k, None)
    # GIT_OPTIONAL_LOCKS=0: git status 가 index 를 다시 쓰지 않게(읽기만 · 「최근」 판정을 흐리지 않게).
    env.update(GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0", GIT_PAGER="cat", PAGER="cat")
    return env


# ---------------------------------------------------------------- 설정

class Config(object):
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        left = placeholders(raw)
        if left:
            raise ValueError("자리표시를 채우지 않았습니다: %s — config.example.json 을 config.json 으로 복사해 "
                             "자기 저장소 · keep 경로로 바꾼 뒤 다시 실행하세요" % ", ".join(left))
        self.path = path
        self.raw = raw
        ex = lambda p: os.path.expanduser(p)  # noqa: E731
        self.repos = []
        for r in raw.get("repos", []):
            if isinstance(r, str):
                r = {"path": r}
            self.repos.append(dict(r, path=os.path.abspath(ex(r["path"]))))
        self.keep = [real(ex(p)) for p in raw.get("keep", [])]
        self.remote = raw.get("remote", "origin")
        self.idle_days = float(raw.get("idle_days", 2))
        self.min_idle_days = float(raw.get("min_idle_days", 1))
        self.fetch = bool(raw.get("fetch", True))
        self.fetch_timeout = float(raw.get("fetch_timeout", 300))
        self.protected_branches = set(raw.get("protected_branches", ["main", "master", "develop", "dev"]))
        self.link_depth = int(raw.get("link_depth", 3))
        self.link_roots = [(real(ex(x["path"])), int(x.get("depth", 3))) for x in raw.get("link_roots", [])]
        self.discover_roots = [(real(ex(x["path"])), int(x.get("depth", 3))) for x in raw.get("discover_roots", [])]
        self.skip_dirs = list(raw.get("skip_dirs", [".git", ".Trash", "__pycache__"]))
        self.skip_paths = [real(ex(p)) for p in raw.get("skip_paths", [])]
        self.ignored_skip_dirs = list(raw.get("ignored_skip_dirs", ["node_modules"]))
        self.ignored_walk_limit = int(raw.get("ignored_walk_limit", 200000))
        self.media_ext = set(e.lower() for e in raw.get("media_ext", []))
        self.disposable_links = list(raw.get("disposable_links", ["node_modules", "*/node_modules"]))
        self.check_processes = bool(raw.get("check_processes", True))
        self.check_docker = bool(raw.get("check_docker", True))
        self.workers = max(1, int(raw.get("workers", 6)))
        self.state_dir = ex(raw.get("state_dir", "~/.claude/worktree-cleanup"))
        self.disk_path = ex(raw.get("disk_path", "~"))
        self.git = ex(raw.get("git", "git"))
        self.gh = ex(raw.get("gh", "gh"))
        self.lsof = ex(raw.get("lsof", "lsof"))
        self.docker = ex(raw.get("docker", "docker"))
        self.test_mode = bool(raw.get("test_mode", False))
        self.home = real(os.path.expanduser("~"))

    # 시험에서만 시계를 옮긴다(ctime 은 되돌릴 수 없어서). 진짜 설정에는 test_mode 가 없다.
    def now(self):
        v = os.environ.get("WTCLEAN_TEST_NOW")
        if self.test_mode and v:
            return float(v)
        return time.time()

    def skip_name(self, name):
        return any(fnmatch.fnmatchcase(name, pat) for pat in self.skip_dirs)

    def skip_path(self, path):
        return any(under(path, p) for p in self.skip_paths)

    def ignored_skip(self, name):
        return any(fnmatch.fnmatchcase(name, pat) for pat in self.ignored_skip_dirs)

    def disposable(self, rel):
        """추적 안 된 「링크」 중 변경으로 치지 않는 것(남의 node_modules 를 가리키는 링크 등)."""
        return any(fnmatch.fnmatchcase(rel, pat) for pat in self.disposable_links)

    def kept(self, *paths):
        for k in self.keep:
            for p in paths:
                if p and under(p, k):
                    return k
        return None


# ---------------------------------------------------------------- git

def g(cfg, where, *args, timeout=120):
    return run([cfg.git, "-C", where] + list(args), timeout=timeout, env=git_env())


def parse_worktree_list(out):
    """git worktree list --porcelain -z → [{worktree, HEAD, branch, detached, bare, locked, prunable}]"""
    items, cur = [], None
    for field in out.split("\0"):
        if field == "":
            if cur is not None:
                items.append(cur)
                cur = None
            continue
        key, _, val = field.partition(" ")
        if key == "worktree":
            if cur is not None:
                items.append(cur)
            cur = {"worktree": val}
        elif cur is not None:
            cur[key] = val if val else True
    if cur is not None:
        items.append(cur)
    return items


def parse_slug(url):
    m = re.search(r"github\.com[:/]+([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url or "")
    return m.group(1) if m else None


class GhError(Exception):
    pass


_gh_cache = {}
_gh_lock = threading.Lock()


def gh_prs(cfg, slug, branch):
    """그 가지에서 나온 PR 목록(gh pr list --head). 시험에서는 이 함수를 가짜로 바꿔 끼운다."""
    key = (slug, branch)
    with _gh_lock:
        if key in _gh_cache:
            return _gh_cache[key]
    rc, out, err = run([cfg.gh, "pr", "list", "--repo", slug, "--head", branch, "--state", "all", "--limit", "50",
                        "--json", "number,state,headRefName,headRefOid,baseRefName,isCrossRepository,mergedAt,"
                                  "closedAt,url"], timeout=60)
    if rc != 0:
        raise GhError(tail(err, 2) or ("rc=%d" % rc))
    try:
        data = json.loads(out or "[]")
    except ValueError as e:
        raise GhError("JSON 을 읽지 못함: %s" % e)
    with _gh_lock:
        _gh_cache[key] = data
    return data


class Repo(object):
    def __init__(self, cfg, entry):
        self.cfg = cfg
        self.entry = entry
        self.path = entry["path"]
        self.real = real(self.path)
        self.github = entry.get("github")
        self.remote = entry.get("remote", cfg.remote)
        self.default = entry.get("default")
        self.base_ref = None
        self.base_sha = None
        self.common = None
        self.protected = []
        self.worktrees = []
        self.error = None
        self.fetch = None
        self.name = entry.get("name") or self._name()

    def _name(self):
        p = self.path.rstrip("/")
        if "/.git/modules/" in p:
            return p.split("/.git/modules/", 1)[1]
        return os.path.basename(p)

    def load(self, fetch):
        if not os.path.isdir(self.path):
            self.error = "폴더가 없음"
            return self
        rc, out, err = g(self.cfg, self.path, "rev-parse", "--path-format=absolute", "--git-common-dir")
        if rc != 0 or not out.strip():
            self.error = "git 저장소가 아님(%s)" % tail(err, 1)
            return self
        self.common = real(out.strip())
        prot = [self.path, self.real]
        if os.path.basename(self.common) == ".git":
            prot.append(os.path.dirname(self.common))
        rc, out, _ = g(self.cfg, self.path, "config", "--get", "core.worktree")
        if rc == 0 and out.strip():
            cw = out.strip()
            if not os.path.isabs(cw):
                cw = os.path.join(self.common, cw)
            prot.append(real(cw))
        if not self.github:
            rc, out, _ = g(self.cfg, self.path, "remote", "get-url", self.remote)
            self.github = parse_slug(out.strip()) if rc == 0 else None
        if fetch:
            rc, out, err = g(self.cfg, self.path, "fetch", "--quiet", self.remote, timeout=self.cfg.fetch_timeout)
            self.fetch = "ok" if rc == 0 else ("실패: " + (tail(err, 2) or "rc=%d" % rc))
        else:
            self.fetch = "건너뜀"
        self._base()
        self.list_worktrees(prot)
        return self

    def _base(self):
        name = self.default
        if not name:
            rc, out, _ = g(self.cfg, self.path, "symbolic-ref", "--quiet", "refs/remotes/%s/HEAD" % self.remote)
            pre = "refs/remotes/%s/" % self.remote
            if rc == 0 and out.strip().startswith(pre):
                name = out.strip()[len(pre):]
        cands = [name] if name else ["main", "master"]
        for n in cands:
            ref = "refs/remotes/%s/%s" % (self.remote, n)
            rc, out, _ = g(self.cfg, self.path, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
            if rc == 0 and out.strip():
                self.default, self.base_ref, self.base_sha = n, ref, out.strip()
                return

    def list_worktrees(self, prot=None):
        rc, out, err = g(self.cfg, self.path, "worktree", "list", "--porcelain", "-z")
        if rc != 0:
            self.error = "git worktree list 실패(%s)" % tail(err, 1)
            self.worktrees = []
            return self.worktrees
        items = parse_worktree_list(out)
        if prot is not None:
            if items:
                prot = prot + [items[0]["worktree"], real(items[0]["worktree"])]
            seen, self.protected = set(), []
            for p in prot:
                if fkey(p) not in seen:
                    seen.add(fkey(p))
                    self.protected.append(p)
        self.worktrees = [Worktree(self, it, i) for i, it in enumerate(items)]
        return self.worktrees

    def is_protected(self, path):
        return any(fkey(path) == fkey(p) for p in self.protected)

    def has_commit(self, sha):
        if not sha:
            return False
        rc, _, _ = g(self.cfg, self.path, "cat-file", "-e", sha + "^{commit}")
        return rc == 0

    def is_ancestor(self, a, b):
        rc, _, _ = g(self.cfg, self.path, "merge-base", "--is-ancestor", a, b)
        if rc == 0:
            return True
        if rc == 1:
            return False
        return None

    def count(self, *revs):
        rc, out, _ = g(self.cfg, self.path, "rev-list", "--count", *revs)
        if rc != 0:
            return None
        try:
            return int(out.strip())
        except ValueError:
            return None

    def branch_sha(self, branch):
        rc, out, _ = g(self.cfg, self.path, "rev-parse", "--verify", "--quiet", "refs/heads/%s^{commit}" % branch)
        return out.strip() if rc == 0 and out.strip() else None

    def had_commits(self, branch):
        """가지 reflog 에 커밋 · 병합 흔적이 있나(「병합 끝」과 「구현 없음」을 가르는 이름표용)."""
        rc, out, _ = g(self.cfg, self.path, "reflog", "show", "--format=%gs", "refs/heads/" + branch, "--")
        if rc != 0 or not out.strip():
            return True
        for line in out.splitlines():
            s = line.strip()
            if s.startswith(("commit", "merge", "pull", "rebase", "cherry-pick", "am", "revert", "fetch")):
                return True
        return False


class Worktree(object):
    def __init__(self, repo, rec, index):
        self.repo = repo
        self.path = rec["worktree"]
        self.real = real(self.path)
        self.head = rec.get("HEAD") if isinstance(rec.get("HEAD"), str) else None
        b = rec.get("branch")
        self.branch = b[len("refs/heads/"):] if isinstance(b, str) and b.startswith("refs/heads/") else None
        self.detached = bool(rec.get("detached"))
        self.bare = bool(rec.get("bare"))
        self.locked = rec.get("locked")
        self.prunable = rec.get("prunable")
        self.first = index == 0
        self.reset()

    def reset(self):
        self.verdict = "keep"
        self.kind = None
        self.pr = None
        self.ahead = None
        self.reasons = []
        self.last_change = None
        self.size = getattr(self, "size", None)
        self.admin = None
        self.media = None
        self.disposable = []

    def add(self, code, detail=""):
        self.reasons.append((code, detail))

    @property
    def removable(self):
        return self.verdict in ("merged", "noimpl") and not self.reasons

    @property
    def primary(self):
        if not self.reasons:
            return None
        return sorted(self.reasons, key=lambda r: RANK.get(r[0], 999))[0][0]

    def label(self):
        if self.verdict == "keep":
            return VERDICT_KO["keep"]
        s = VERDICT_KO[self.verdict]
        if self.kind == "squash" and self.pr:
            s += "(PR #%s)" % self.pr.get("number")
        elif self.kind == "detached":
            s += "(detached)"
        return s

    def reason_text(self):
        out = []
        for c, d in sorted(self.reasons, key=lambda r: RANK.get(r[0], 999)):
            out.append(REASON_KO.get(c, c) + (" — " + d if d else ""))
        return "; ".join(out)

    def keys(self):
        return set([fkey(self.path), fkey(self.real)])


# ---------------------------------------------------------------- 쓰는 중(프로세스 · 컨테이너)

class PathIndex(object):
    """경로 집합에서 「이 경로를 품은 것」을 위로 거슬러 올라가며 찾는다."""

    def __init__(self, paths):
        self.keys = {}
        for p in paths:
            self.keys.setdefault(fkey(p), p)
        tops = set()
        for k in self.keys:
            parts = k.split(os.sep)
            tops.add(os.sep.join(parts[:3]))  # /Users/x 처럼 맨 위 두 단계로 먼저 거른다
        self.tops = tuple(t + os.sep for t in tops)

    def containing(self, path):
        """path 를 품은(같거나 위) 등록 경로 키 목록, 깊은 것부터."""
        if not path or not path.startswith(os.sep):
            return []
        k = fkey(path)
        if not (k + os.sep).startswith(self.tops) and not any(k == t[:-1] for t in self.tops):
            return []
        hits = []
        while True:
            if k in self.keys:
                hits.append(k)
            parent = os.path.dirname(k)
            if parent == k or not parent:
                break
            k = parent
        return hits


class Procs(object):
    """lsof(cwd · 열린 파일) · ps(명령줄) · LISTEN 포트 한 번에 찍어 두기."""

    def __init__(self, cfg):
        self.ok = True
        self.err = None
        self.files = []   # (pid, cmd, fd, name)
        self.args = []    # (pid, cmd, args)
        self.listen = {}  # pid -> [port]
        self.me = os.getpid()
        self.ancestors = set()
        if not cfg.check_processes:
            self.ok = None
            return
        rc, out, err = run(["ps", "-axww", "-o", "pid=,ppid=,command="], timeout=60)
        ppid = {}
        for line in out.splitlines():
            parts = line.strip().split(None, 2)
            if len(parts) < 2:
                continue
            try:
                pid, pp = int(parts[0]), int(parts[1])
            except ValueError:
                continue
            ppid[pid] = pp
            cmdline = parts[2] if len(parts) > 2 else ""
            self.args.append((pid, os.path.basename(cmdline.split(" ", 1)[0]) if cmdline else "?", cmdline))
        p = os.getppid()
        while p and p not in self.ancestors and p != 1:
            self.ancestors.add(p)
            p = ppid.get(p)
        rc, out, err = run([cfg.lsof, "-nP", "-w", "-Fpcfn"], timeout=180)
        if not out.strip():
            self.ok = False
            self.err = tail(err, 2) or ("lsof rc=%d" % rc)
            return
        pid, cmd, fd = None, "?", None
        for line in out.splitlines():
            if not line:
                continue
            t, v = line[0], line[1:]
            if t == "p":
                try:
                    pid = int(v)
                except ValueError:
                    pid = None
                cmd, fd = "?", None
            elif t == "c":
                cmd = v
            elif t == "f":
                fd = v
            elif t == "n" and pid is not None and pid != self.me:
                self.files.append((pid, cmd, fd, v))
        rc, out, _ = run([cfg.lsof, "-nP", "-w", "-iTCP", "-sTCP:LISTEN", "-Fpn"], timeout=60)
        pid = None
        for line in out.splitlines():
            if line.startswith("p"):
                try:
                    pid = int(line[1:])
                except ValueError:
                    pid = None
            elif line.startswith("n") and pid is not None:
                port = line[1:].rsplit(":", 1)[-1]
                self.listen.setdefault(pid, [])
                if port not in self.listen[pid]:
                    self.listen[pid].append(port)

    def index(self, paths):
        """{경로 키: ["node(123, cwd, LISTEN :5180)", …]}"""
        idx = PathIndex(paths)
        found = {}

        def note(k, pid, cmd, how):
            lst = found.setdefault(k, {})
            if pid in lst:
                return
            s = "%s(%d, %s" % (cmd, pid, how)
            if pid in self.listen:
                s += ", LISTEN :" + ",".join(self.listen[pid][:3])
            lst[pid] = s + ")"

        for pid, cmd, fd, name in self.files:
            for k in idx.containing(name.split(" (", 1)[0]):
                note(k, pid, cmd, "cwd" if fd == "cwd" else "열린 파일")
        for pid, cmd, args in self.args:
            if pid == self.me or pid in self.ancestors:
                continue
            for tok in args.split():
                for part in tok.split("="):
                    part = part.strip("'\"")
                    if part.startswith(os.sep):
                        for k in idx.containing(part):
                            note(k, pid, cmd, "명령줄")
        return dict((k, list(v.values())) for k, v in found.items())


DOCKER_FMT = '{{.Name}}\t{{.State.Status}}{{range .Mounts}}{{if eq .Type "bind"}}\t{{.Source}}{{end}}{{end}}'


def parse_docker(out):
    items = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        name, status = parts[0].lstrip("/"), parts[1]
        for src in parts[2:]:
            src = src.strip()
            if src.startswith("/host_mnt/"):
                src = src[len("/host_mnt"):]
            if src:
                items.append((name, status, src))
    return items


class Docker(object):
    def __init__(self, cfg):
        self.ok = None
        self.err = None
        self.items = []
        if not cfg.check_docker or not shutil.which(cfg.docker):
            return
        rc, out, err = run([cfg.docker, "ps", "-aq", "--no-trunc"], timeout=30)
        if rc != 0:
            self.ok = False
            self.err = tail(err, 1) or "rc=%d" % rc
            return
        ids = out.split()
        self.ok = True
        if not ids:
            return
        rc, out, err = run([cfg.docker, "inspect", "--format", DOCKER_FMT] + ids, timeout=120)
        if rc != 0 and not out.strip():
            self.ok = False
            self.err = tail(err, 1)
            return
        self.items = parse_docker(out)

    def index(self, paths):
        idx = PathIndex(paths)
        found = {}
        for name, status, src in self.items:
            for k in idx.containing(src):
                s = "%s(%s)" % (name, status)
                lst = found.setdefault(k, [])
                if s not in lst:
                    lst.append(s)
        return found


# ---------------------------------------------------------------- 빌려 주는 곳(링크)

class Links(object):
    """워크트리들 · config link_roots 아래의 심볼릭 링크를 읽어, 남의 링크가 가리키는 워크트리를 찾는다."""

    def __init__(self, cfg, wt_paths, roots):
        self.cfg = cfg
        self.idx = PathIndex(wt_paths)
        self.lenders = {}  # 워크트리 키 -> ["링크 → 대상", …]
        self.visited = {}
        self.count = 0
        for p in wt_paths:
            if os.path.isdir(p):
                self.walk(p, cfg.link_depth)
        for r, d in roots:
            if os.path.isdir(r):
                self.walk(r, d)

    def owner(self, path):
        hits = self.idx.containing(path)
        return hits[0] if hits else None

    def walk(self, top, depth):
        stack = [(top, depth)]
        while stack:
            d, rem = stack.pop()
            k = fkey(d)
            if self.visited.get(k, -1) >= rem:
                continue
            self.visited[k] = rem
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    try:
                        if e.is_symlink():
                            self.link(e.path)
                            continue
                        if not e.is_dir(follow_symlinks=False):
                            continue
                    except OSError:
                        continue
                    if e.name == "node_modules":
                        self.scan_node_modules(e.path)
                        continue
                    if self.cfg.skip_name(e.name) or self.cfg.skip_path(e.path):
                        continue
                    if rem > 1:
                        stack.append((e.path, rem - 1))

    def scan_node_modules(self, nm):
        """진짜 node_modules 는 안으로 들어가지 않고, 바로 아래(와 @scope 아래) 링크만 본다(npm link 등)."""
        try:
            entries = list(os.scandir(nm))
        except OSError:
            return
        for e in entries:
            try:
                if e.is_symlink():
                    self.link(e.path)
                elif e.name.startswith("@") and e.is_dir(follow_symlinks=False):
                    for s in os.scandir(e.path):
                        if s.is_symlink():
                            self.link(s.path)
            except OSError:
                continue

    def link(self, path):
        self.count += 1
        owner = self.owner(path)
        hops = []
        cur = path
        for _ in range(40):
            try:
                t = os.readlink(cur)
            except OSError:
                break
            nxt = os.path.normpath(os.path.join(os.path.dirname(cur), t))
            hops.append(nxt)
            try:
                hops.append(os.path.join(os.path.realpath(os.path.dirname(nxt)), os.path.basename(nxt)))
            except OSError:
                pass
            if os.path.islink(nxt):
                cur = nxt
                continue
            break
        hops.append(real(path))
        seen = set()
        for h in hops:
            for k in self.idx.containing(h):
                if k == owner or k in seen:
                    continue
                if owner and strictly_under(owner, k):
                    continue  # 바깥 워크트리 안쪽의 링크가 바깥을 가리키는 것은 「빌림」이 아니다
                seen.add(k)
                try:
                    tgt = os.readlink(path)
                except OSError:
                    tgt = h
                lst = self.lenders.setdefault(k, [])
                s = "%s → %s" % (tilde(path), tgt)
                if s not in lst:
                    lst.append(s)


# ---------------------------------------------------------------- 판정

class World(object):
    """한 번의 실행이 보는 바깥 세상: 모든 저장소의 워크트리, 프로세스, 컨테이너, 링크."""

    def __init__(self, cfg, repos, now, idle_days):
        self.cfg = cfg
        self.repos = repos
        self.now = now
        self.idle_days = idle_days
        self.refresh(relist=False)

    def all_worktrees(self):
        return [wt for r in self.repos for wt in r.worktrees]

    def refresh(self, relist=True):
        if relist:
            for r in self.repos:
                if r.common and not r.error:
                    r.list_worktrees()
        wts = self.all_worktrees()
        paths = []
        for wt in wts:
            paths += [wt.path, wt.real]
        self.wt_paths = paths
        known = list(paths)
        for r in self.repos:
            known += list(r.protected) + [r.path, r.real]
        known += self.cfg.keep
        self.known = known
        owners = []
        for r in self.repos:
            for p in list(r.protected) + [x for wt in r.worktrees for x in (wt.path, wt.real)]:
                owners.append((p, r.common))
        self.owners = owners
        self.procs = Procs(self.cfg)
        self.proc_users = self.procs.index(paths) if self.procs.ok else {}
        self.docker = Docker(self.cfg)
        self.docker_users = self.docker.index(paths) if self.docker.ok else {}
        real_wt = []
        for wt in wts:
            if os.path.isdir(wt.real) and wt.real not in real_wt:
                real_wt.append(wt.real)
        self.links = Links(self.cfg, real_wt, self.cfg.link_roots)

    def users(self, table, wt):
        out = []
        for k in wt.keys():
            for s in table.get(k, []):
                if s not in out:
                    out.append(s)
        return out


def read_gitfile(wt):
    """워크트리의 .git 파일 → 관리 폴더(<common>/worktrees/<id>). 아니면 (None, 까닭)."""
    gf = os.path.join(wt.path, ".git")
    if os.path.isdir(gf) and not os.path.islink(gf):
        return None, "main"
    try:
        with open(gf, encoding="utf-8", errors="surrogateescape") as f:
            line = f.readline().strip()
    except OSError:
        return None, ".git 파일이 없음"
    if not line.startswith("gitdir:"):
        return None, ".git 파일 형식이 다름"
    d = line[len("gitdir:"):].strip()
    if not os.path.isabs(d):
        d = os.path.join(wt.path, d)
    d = real(d)
    if not wt.repo.common or not strictly_under(d, os.path.join(wt.repo.common, "worktrees")):
        return None, ".git 이 이 저장소의 worktrees/ 를 가리키지 않음(%s)" % tilde(d)
    return d, None


def unsafe(cfg, wt):
    parts = [x for x in wt.real.split(os.sep) if x]
    if len(parts) < 3:
        return "경로가 너무 얕음"
    if under(cfg.home, wt.real) or under(cfg.home, wt.path):
        return "홈 폴더를 품음"
    return None


def judge(cfg, world, wt):
    """병합 끝 / 구현 없음 / 남김(까닭)."""
    repo = wt.repo
    if not repo.base_ref:
        wt.add("no-base", "%s/<기본 가지> 가 없음" % repo.remote)
        return
    head = wt.head
    if not head or not SHA_RE.match(head):
        wt.add("git-error", "HEAD 를 모름")
        return
    anc = repo.is_ancestor(head, repo.base_ref)
    if anc is None:
        wt.add("git-error", "merge-base 실패")
        return
    if anc:
        wt.ahead = 0
        if wt.detached or not wt.branch:
            wt.verdict, wt.kind = "merged", "detached"
        elif repo.had_commits(wt.branch):
            wt.verdict, wt.kind = "merged", "ancestor"
        else:
            wt.verdict = "noimpl"
        return
    wt.ahead = repo.count(repo.base_ref + ".." + head)
    if wt.detached or not wt.branch:
        wt.add("detached-unmerged", "%s 개" % wt.ahead)
        return
    if not repo.github:
        wt.add("no-github")
        wt.add("unmerged", "%s 개" % wt.ahead)
        return
    try:
        prs = gh_prs(cfg, repo.github, wt.branch)
    except GhError as e:
        wt.add("gh-error", str(e))
        return
    prs = [p for p in prs if p.get("headRefName") == wt.branch and not p.get("isCrossRepository")]
    opened = [p for p in prs if p.get("state") == "OPEN"]
    if opened:
        wt.add("pr-open", " ".join("#%s" % p.get("number") for p in opened))
        return
    merged = sorted([p for p in prs if p.get("state") == "MERGED"], key=lambda p: p.get("mergedAt") or "",
                    reverse=True)
    to_default = [p for p in merged if p.get("baseRefName") == repo.default]
    best = None
    for p in to_default:
        oid = p.get("headRefOid")
        if not oid or not repo.has_commit(oid):
            continue
        # PR 끝 커밋과 기본 가지 어디에도 없는 커밋 = 병합 뒤(또는 PR 밖에서) 새로 만든 커밋
        extra = repo.count(head, "^" + oid, "^" + repo.base_ref)
        if extra == 0:
            wt.verdict, wt.kind, wt.pr = "merged", "squash", p
            return
        if extra is not None and (best is None or extra < best[0]):
            best = (extra, p)
    if to_default:
        if best is None:
            wt.add("pr-head-missing", "#%s" % to_default[0].get("number"))
        else:
            wt.add("after-merge", "%d 개(#%s 병합 뒤)" % (best[0], best[1].get("number")))
        return
    if merged:
        wt.add("pr-other-base", " ".join("#%s→%s" % (p.get("number"), p.get("baseRefName")) for p in merged))
        return
    closed = [p for p in prs if p.get("state") == "CLOSED"]
    if closed:
        wt.add("pr-closed", " ".join("#%s" % p.get("number") for p in closed))
        return
    wt.add("unmerged", "%s 개" % wt.ahead)


_pr_head_cache = {}


def verify_pr_head(cfg, repo, pr):
    """gh 가 말한 PR 끝 커밋이 원격의 refs/pull/N/head 와 같은지(그 커밋들이 원격에 남아 있는지) 확인."""
    n, oid = pr.get("number"), pr.get("headRefOid")
    key = (repo.common, n)
    if key not in _pr_head_cache:
        rc, out, err = g(cfg, repo.path, "ls-remote", repo.remote, "refs/pull/%s/head" % n, timeout=120)
        _pr_head_cache[key] = (rc, out.split()[0] if rc == 0 and out.split() else None, tail(err, 1))
    rc, sha, err = _pr_head_cache[key]
    if rc != 0:
        return "원격 refs/pull/%s/head 를 확인 못 함(%s)" % (n, err)
    if sha != oid:
        return "원격 refs/pull/%s/head(%s)가 PR 끝(%s)과 다름" % (n, (sha or "없음")[:8], (oid or "")[:8])
    return None


def parse_status(out):
    """git status --porcelain=v1 -z → [(XY, 경로)]"""
    fields = out.split("\0")
    entries = []
    i = 0
    while i < len(fields):
        f = fields[i]
        i += 1
        if len(f) < 4:
            continue
        xy, p = f[:2], f[3:]
        if xy == "!!":
            continue
        entries.append((xy, p))
        if xy != "??" and ("R" in xy or "C" in xy):
            i += 1  # 이름 바꾸기 · 복사는 원래 이름이 한 칸 더 온다
    return entries


def reflog_last_ts(path):
    """reflog 마지막 줄의 시각. 파일 mtime 은 git gc(reflog expire)가 다시 쓰면 바뀌어 믿지 않는다."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 16384))
            data = f.read()
    except OSError:
        return None
    for line in reversed(data.decode("utf-8", "replace").strip().splitlines()):
        head = line.split("\t", 1)[0].split()
        if len(head) >= 5:
            try:
                return float(head[-2])
            except ValueError:
                continue
    return None


def gates(cfg, world, wt, deep):
    """지우기 전 확인. 판정이 남김이어도 참고로 계산한다(무시된 파일 살피기만 대상일 때)."""
    repo = wt.repo
    # 쓰는 중 · 컨테이너
    if world.procs.ok is False:
        wt.add("proc-unknown", world.procs.err or "")
    users = world.users(world.proc_users, wt)
    if users:
        wt.add("in-use", ", ".join(users[:4]) + (" 외 %d" % (len(users) - 4) if len(users) > 4 else ""))
    cont = world.users(world.docker_users, wt)
    if cont:
        wt.add("container", ", ".join(cont[:4]) + (" 외 %d" % (len(cont) - 4) if len(cont) > 4 else ""))
    # 변경
    rc, out, err = g(cfg, wt.path, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    st_paths = []
    if rc != 0:
        wt.add("git-error", "git status 실패(%s)" % tail(err, 1))
    else:
        mod = unt = 0
        for xy, p in parse_status(out):
            if xy == "??" and cfg.disposable(p) and os.path.islink(os.path.join(wt.path, p)):
                wt.disposable.append(p)
                continue
            st_paths.append(p)
            if xy == "??":
                unt += 1
            else:
                mod += 1
        if mod or unt:
            wt.add("dirty", "수정 · 스테이지 %d · 추적 안 됨 %d" % (mod, unt))
    # 올리지 않은 커밋. 스쿼시 병합은 PR 끝 커밋이 원격(refs/pull/N/head)에 정말 있는지도 본다.
    if wt.kind == "squash" and wt.pr:
        why = verify_pr_head(cfg, repo, wt.pr)
        if why:
            wt.add("unpushed", why)
    if wt.head and SHA_RE.match(wt.head):
        extra = []
        if wt.kind == "squash" and wt.pr and wt.pr.get("headRefOid"):
            extra = ["^" + wt.pr["headRefOid"]]
        n = repo.count(wt.head, *(extra + ["--not", "--remotes"]))
        if n is None:
            wt.add("git-error", "rev-list --remotes 실패")
        elif n > 0:
            wt.add("unpushed", "%d 개" % n)
    # 빌려 주는 곳
    lent = []
    for k in wt.keys():
        for s in world.links.lenders.get(k, []):
            if s not in lent:
                lent.append(s)
    if lent:
        wt.add("lender", ", ".join(lent[:3]) + (" 외 %d" % (len(lent) - 3) if len(lent) > 3 else ""))
    # 안에 다른 워크트리 · 저장소 · keep
    inner = []
    for p in world.known:
        if strictly_under(p, wt.real) or strictly_under(p, wt.path):
            if tilde(p) not in inner and fkey(real(p)) not in wt.keys():
                inner.append(tilde(p))
    if inner:
        wt.add("nested", ", ".join(inner[:3]))
    outer = []
    for p, common in world.owners:
        if common != repo.common and (strictly_under(wt.real, p) or strictly_under(wt.path, p)):
            if tilde(p) not in outer:
                outer.append(tilde(p))
    if outer:
        wt.add("in-other-repo", ", ".join(outer[:2]))
    # 서브모듈 · 최근
    rc, out, err = g(cfg, wt.path, "ls-files", "-s", "-z")
    tracked = []
    if rc != 0:
        wt.add("git-error", "ls-files 실패(%s)" % tail(err, 1))
    else:
        pop = []
        for rec in out.split("\0"):
            if not rec:
                continue
            meta, _, p = rec.partition("\t")
            tracked.append(p)
            if meta.startswith("160000 ") and os.path.exists(os.path.join(wt.path, p, ".git")):
                pop.append(p)
        if wt.admin and os.path.isdir(os.path.join(wt.admin, "modules")):
            pop.append("(관리 폴더 modules/)")
        if pop:
            wt.add("submodule", ", ".join(pop[:3]))
    latest = 0.0
    for rel in tracked + st_paths:
        try:
            st = os.lstat(os.path.join(wt.path, rel))
        except OSError:
            continue
        latest = max(latest, st.st_mtime, st.st_ctime)
    if wt.admin:
        try:
            st = os.lstat(os.path.join(wt.admin, "HEAD"))
            latest = max(latest, st.st_mtime, st.st_ctime)
        except OSError:
            pass
        logs = [os.path.join(wt.admin, "logs", "HEAD")]
        if wt.branch and repo.common:
            logs.append(os.path.join(repo.common, "logs", "refs", "heads", wt.branch))
        for f in logs:
            ts = reflog_last_ts(f)
            if ts:
                latest = max(latest, ts)
    wt.last_change = latest or None
    if latest and latest > world.now - world.idle_days * DAY:
        wt.add("recent", "%.1f일 전" % max(0.0, (world.now - latest) / DAY))
    if deep and not wt.reasons:
        ignored(cfg, wt)


def ignored(cfg, wt):
    """무시된 파일 살피기: 영상 · 소리, 안에 든 git 저장소. node_modules 같은 큰 폴더 안은 보지 않는다."""
    rc, out, err = g(cfg, wt.path, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
    if rc != 0:
        wt.add("ignored-unknown", "ls-files 실패(%s)" % tail(err, 1))
        return
    budget = [cfg.ignored_walk_limit]
    media, repos, size = [], [], [0]

    def look_file(p, name):
        if os.path.splitext(name)[1].lower() in cfg.media_ext:
            try:
                size[0] += os.lstat(p).st_size
            except OSError:
                pass
            media.append(p)

    for rel in out.split("\0"):
        if not rel:
            continue
        p = os.path.join(wt.path, rel.rstrip("/"))
        name = os.path.basename(p)
        if os.path.islink(p):
            continue
        if not os.path.isdir(p):
            look_file(p, name)
            continue
        if cfg.ignored_skip(name):
            continue
        stack = [p]
        while stack and budget[0] > 0:
            d = stack.pop()
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    budget[0] -= 1
                    if e.name == ".git":
                        repos.append(d)
                        continue
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if not cfg.ignored_skip(e.name):
                                stack.append(e.path)
                        else:
                            look_file(e.path, e.name)
                    except OSError:
                        continue
        if budget[0] <= 0:
            break
    if repos:
        wt.add("ignored-repo", ", ".join(os.path.relpath(r, wt.path) for r in repos[:3]))
    if media:
        wt.media = {"count": len(media), "bytes": size[0]}
        wt.add("ignored-media", "%d 개 %s (예: %s)" % (len(media), human(size[0]), os.path.relpath(media[0], wt.path)))
    if budget[0] <= 0:
        wt.add("ignored-unknown", "%d 개 넘게 있어 다 보지 못함" % cfg.ignored_walk_limit)


def evaluate(cfg, world, wt):
    wt.reset()
    repo = wt.repo
    if wt.bare:
        wt.add("bare")
        return wt
    if wt.first:
        wt.add("main")
        return wt
    if repo.is_protected(wt.path) or repo.is_protected(wt.real):
        wt.add("repo-path")
        return wt
    why = unsafe(cfg, wt)
    if why:
        wt.add("unsafe-path", why)
        return wt
    k = cfg.kept(wt.path, wt.real)
    if k:
        wt.add("keep", tilde(k) if fkey(k) != fkey(wt.real) else "")
        return wt
    if wt.prunable or not os.path.isdir(wt.path):
        wt.add("prunable", wt.prunable if isinstance(wt.prunable, str) else "")
        return wt
    if wt.locked:
        wt.add("locked", wt.locked if isinstance(wt.locked, str) else "")
        return wt
    admin, why = read_gitfile(wt)
    if why == "main":
        wt.add("main", ".git 이 폴더(주 체크아웃)")
        return wt
    if why:
        wt.add("git-error", why)
        return wt
    wt.admin = admin
    judge(cfg, world, wt)
    gates(cfg, world, wt, deep=wt.verdict in ("merged", "noimpl") and not wt.reasons)
    return wt


def du(path):
    rc, out, _ = run(["du", "-skP", path], timeout=1800)
    try:
        return int(out.split()[0]) * 1024
    except (IndexError, ValueError):
        return None


def pmap(cfg, fn, items):
    if not items:
        return []
    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg.workers) as ex:
        return list(ex.map(fn, items))


def select_repos(cfg, repos, wanted):
    if not wanted:
        return repos
    out = []
    for w in wanted:
        wp = os.path.abspath(os.path.expanduser(w))
        hit = [r for r in repos if fkey(r.path) == fkey(wp) or fkey(r.real) == fkey(real(wp))
               or (r.common and fkey(r.common) == fkey(real(wp)))
               or any(fkey(p) == fkey(real(wp)) for p in r.protected)]
        if not hit:
            die("설정에 없는 저장소입니다: %s (config.json 의 repos 에 넣은 뒤 다시 실행)" % w, EXIT_USAGE)
        for r in hit:
            if r not in out:
                out.append(r)
    return out


def load(cfg, idle, fetch, wanted=None, sizes=True):
    repos = [Repo(cfg, e) for e in cfg.repos]
    pmap(cfg, lambda r: r.load(fetch), repos)
    chosen = select_repos(cfg, repos, wanted)
    world = World(cfg, repos, cfg.now(), idle)
    wts = [wt for r in chosen for wt in r.worktrees]
    pmap(cfg, lambda wt: evaluate(cfg, world, wt), wts)
    if sizes:
        def size_of(wt):
            if not wt.first and not wt.bare and os.path.isdir(wt.path):
                wt.size = du(wt.path)
        pmap(cfg, size_of, wts)
    return world, chosen


# ---------------------------------------------------------------- 찾기(--discover)

def discover(cfg, repos):
    known = set(fkey(r.common) for r in repos if r.common)
    found = {}
    for top, depth in cfg.discover_roots:
        stack = [(top, depth)]
        while stack:
            d, rem = stack.pop()
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    try:
                        if e.is_symlink() or not e.is_dir(follow_symlinks=False):
                            continue
                    except OSError:
                        continue
                    if e.name == "node_modules" or cfg.skip_name(e.name) or cfg.skip_path(e.path):
                        continue
                    gf = os.path.join(e.path, ".git")
                    if os.path.isfile(gf):
                        try:
                            with open(gf, encoding="utf-8", errors="surrogateescape") as f:
                                line = f.readline().strip()
                        except OSError:
                            line = ""
                        if line.startswith("gitdir:"):
                            gd = line[len("gitdir:"):].strip()
                            if not os.path.isabs(gd):
                                gd = os.path.join(e.path, gd)
                            gd = os.path.normpath(gd)
                            if os.path.basename(os.path.dirname(gd)) == "worktrees":
                                common = real(os.path.dirname(os.path.dirname(gd)))
                                if fkey(common) not in known:
                                    found.setdefault(common, []).append(e.path)
                    if rem > 1:
                        stack.append((e.path, rem - 1))
    out = []
    for common, paths in sorted(found.items()):
        rc, o, _ = g(cfg, common, "worktree", "list", "--porcelain", "-z")
        items = parse_worktree_list(o) if rc == 0 else []
        rc2, url, _ = g(cfg, common, "remote", "get-url", cfg.remote)
        out.append({
            "common_dir": common,
            "main": items[0]["worktree"] if items else None,
            "worktrees": max(0, len(items) - 1) if items else len(paths),
            "github": parse_slug(url.strip()) if rc2 == 0 else None,
            "examples": sorted(paths)[:3],
        })
    return out


# ---------------------------------------------------------------- 보고

def wt_info(wt):
    return {
        "path": wt.path,
        "branch": wt.branch,
        "head": wt.head,
        "detached": wt.detached,
        "verdict": wt.verdict,
        "kind": wt.kind,
        "kind_text": KIND_KO.get(wt.kind),
        "label": wt.label(),
        "removable": wt.removable,
        "primary": wt.primary,
        "reasons": [{"code": c, "text": REASON_KO.get(c, c), "detail": d} for c, d in wt.reasons],
        "ahead": wt.ahead,
        "pr": ({"number": wt.pr.get("number"), "url": wt.pr.get("url"), "headRefOid": wt.pr.get("headRefOid"),
                "mergedAt": wt.pr.get("mergedAt")} if wt.pr else None),
        "size_bytes": wt.size,
        "last_change": iso(wt.last_change),
        "ignored_media": wt.media,
    }


def report(cfg, world, chosen, idle, disc=None):
    rep = {
        "generated_at": iso(time.time()),
        "idle_days": idle,
        "disk_free_bytes": shutil.disk_usage(cfg.disk_path).free,
        "process_check": world.procs.ok if world.procs.ok is not None else "꺼짐",
        "docker_check": world.docker.ok if world.docker.ok is not None else "꺼짐/없음",
        "links_seen": world.links.count,
        "repos": [],
        "totals": {},
    }
    if world.procs.ok is False:
        rep["process_check_error"] = world.procs.err
    if world.docker.ok is False:
        rep["docker_check_error"] = world.docker.err
    tot_n, tot_b, tot_kept = 0, 0, {}
    for r in chosen:
        linked = [wt for wt in r.worktrees if not wt.first]
        rem = [wt for wt in linked if wt.removable]
        kept = {}
        for wt in linked:
            if not wt.removable:
                kept[wt.primary] = kept.get(wt.primary, 0) + 1
                tot_kept[wt.primary] = tot_kept.get(wt.primary, 0) + 1
        rb = sum(wt.size or 0 for wt in rem)
        tot_n += len(rem)
        tot_b += rb
        rep["repos"].append({
            "path": r.path,
            "name": r.name,
            "common_dir": r.common,
            "github": r.github,
            "base": r.base_ref,
            "fetch": r.fetch,
            "error": r.error,
            "protected": r.protected,
            "worktrees": len(linked),
            "removable": len(rem),
            "removable_bytes": rb,
            "removable_by_verdict": {
                "merged": len([w for w in rem if w.verdict == "merged"]),
                "noimpl": len([w for w in rem if w.verdict == "noimpl"]),
            },
            "kept_by_reason": kept,
            "items": [wt_info(wt) for wt in sorted(r.worktrees, key=lambda w: (not w.first, w.path))],
        })
    rep["totals"] = {"removable": tot_n, "removable_bytes": tot_b, "kept_by_reason": tot_kept}
    if disc is not None:
        rep["discover"] = disc
    return rep


def print_scan(rep):
    print("워크트리 정리 scan — 최근 기준 %g일, 디스크 남은 공간 %s" % (rep["idle_days"], human(rep["disk_free_bytes"])))
    if rep.get("process_check_error"):
        print("  ! 프로세스 확인 실패: %s — 대상이 있어도 지우지 않는다" % rep["process_check_error"])
    if rep.get("docker_check_error"):
        print("  ! docker 확인 실패: %s — 컨테이너가 쓰는지는 보지 못함" % rep["docker_check_error"])
    for r in rep["repos"]:
        print("")
        head = "▸ %s  (%s)" % (r["name"], tilde(r["path"]))
        print(head)
        if r["error"]:
            print("  ! %s" % r["error"])
            continue
        print("  GitHub %s · 기준 %s · fetch %s" % (r["github"] or "?", r["base"] or "?", r["fetch"]))
        print("  워크트리 %d개(주 체크아웃 제외) · 지울 대상 %d개 %s (병합 끝 %d · 구현 없음 %d)" % (
            r["worktrees"], r["removable"], human(r["removable_bytes"]),
            r["removable_by_verdict"]["merged"], r["removable_by_verdict"]["noimpl"]))
        if r["kept_by_reason"]:
            print("  남김: " + " · ".join("%s %d" % (REASON_KO.get(k, k), v) for k, v in
                                        sorted(r["kept_by_reason"].items(), key=lambda kv: -kv[1])))
        items = [i for i in r["items"] if i["primary"] != "main"]
        rem = sorted([i for i in items if i["removable"]], key=lambda i: -(i["size_bytes"] or 0))
        for i in rem:
            print("    지움  %9s  %s  [%s]  %s" % (human(i["size_bytes"]), tilde(i["path"]),
                                                 i["branch"] or (i["head"] or "")[:8], i["label"]))
        for i in sorted([i for i in items if not i["removable"]], key=lambda i: (RANK.get(i["primary"], 999), i["path"])):
            why = "; ".join(x["text"] + (" — " + x["detail"] if x["detail"] else "") for x in
                            sorted(i["reasons"], key=lambda x: RANK.get(x["code"], 999)))
            print("    남김  %9s  %s  [%s]  %s%s" % (human(i["size_bytes"]), tilde(i["path"]),
                                                  i["branch"] or (i["head"] or "")[:8],
                                                  (i["label"] + " · ") if i["verdict"] != "keep" else "", why))
    t = rep["totals"]
    print("")
    print("합계: 지울 대상 %d개 %s" % (t["removable"], human(t["removable_bytes"])))
    if t["kept_by_reason"]:
        print("남김(대표 까닭별): " + " · ".join("%s %d" % (REASON_KO.get(k, k), v) for k, v in
                                          sorted(t["kept_by_reason"].items(), key=lambda kv: -kv[1])))
    if "discover" in rep:
        print("")
        if not rep["discover"]:
            print("설정에 없는 저장소의 워크트리: 없음")
        else:
            print("설정에 없는 저장소의 워크트리(넣을지는 사람이 정한다):")
            for d in rep["discover"]:
                print("  %s  워크트리 %d개  GitHub %s  예: %s" % (tilde(d["common_dir"]), d["worktrees"],
                                                         d["github"] or "?",
                                                         ", ".join(tilde(x) for x in d["examples"])))


# ---------------------------------------------------------------- 잠금 · 기록

class Locked(Exception):
    pass


class Lock(object):
    def __init__(self, state_dir):
        self.path = os.path.join(state_dir, "lock")
        self.fd = None

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError):
            os.close(self.fd)
            self.fd = None
            raise Locked()
        os.ftruncate(self.fd, 0)
        os.write(self.fd, ("%d\n" % os.getpid()).encode())
        return self

    def __exit__(self, *a):
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None


class RunLog(object):
    def __init__(self, cfg, cmd):
        d = os.path.join(cfg.state_dir, "log")
        os.makedirs(d, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        p = os.path.join(d, "%s.log" % stamp)
        i = 1
        while os.path.exists(p):
            i += 1
            p = os.path.join(d, "%s-%d.log" % (stamp, i))
        self.path = p
        self.f = open(p, "a", encoding="utf-8", errors="surrogateescape")
        self.write("# wtclean %s  %s" % (cmd, iso(time.time())), echo=False)

    def write(self, line, echo=True):
        self.f.write(line + "\n")
        self.f.flush()
        if echo:
            print(line)
            sys.stdout.flush()

    def record(self, tag, data):
        self.write("@%s %s" % (tag, json.dumps(data, ensure_ascii=False, sort_keys=True)), echo=False)

    def close(self):
        self.f.close()


# ---------------------------------------------------------------- clean

def find_wt(repo, path):
    for wt in repo.worktrees:
        if fkey(wt.path) == fkey(path) or fkey(wt.real) == fkey(path):
            return wt
    return None


def recheck(cfg, world, wt):
    """지우기 직전: 워크트리 목록 · 프로세스 · 링크 · 컨테이너를 새로 읽고 처음부터 다시 판정한다."""
    world.now = cfg.now()
    world.refresh(relist=True)
    fresh = find_wt(wt.repo, wt.path)
    if fresh is None:
        return None, "워크트리 목록에서 사라짐"
    evaluate(cfg, world, fresh)
    if fresh.head != wt.head or fresh.branch != wt.branch:
        return fresh, "HEAD · 가지가 바뀜(%s → %s)" % ((wt.head or "")[:8], (fresh.head or "")[:8])
    if not fresh.removable:
        return fresh, fresh.reason_text() or "대상 아님"
    return fresh, None


def final_guard(cfg, wt):
    """구조 확인(마지막 문): 주 체크아웃이 아니고, .git 이 파일이며 이 저장소의 worktrees/ 를 가리킨다."""
    if wt.first or wt.repo.is_protected(wt.path) or wt.repo.is_protected(wt.real):
        return "주 체크아웃 · 저장소 경로"
    if unsafe(cfg, wt):
        return unsafe(cfg, wt)
    admin, why = read_gitfile(wt)
    if why:
        return "주 체크아웃" if why == "main" else why
    return None


def unlink_disposable(wt):
    """추적 안 된 node_modules 링크는 git 이 「추적 안 된 파일」로 보고 --force 없이는 지우지 않는다.
    링크만 없앤다(가리키는 곳은 그대로). 되살리기 · 거절됐을 때 되돌리기용으로 대상을 적어 둔다."""
    done = []
    for rel in wt.disposable:
        p = os.path.join(wt.path, rel)
        try:
            st = os.lstat(p)
            if not stat.S_ISLNK(st.st_mode):
                continue
            tgt = os.readlink(p)
            os.unlink(p)
            done.append({"path": rel, "target": tgt})
        except OSError:
            continue
    return done


def relink(top, links):
    for l in links or []:
        p = os.path.join(top, l["path"])
        try:
            if not os.path.lexists(p) and os.path.isdir(os.path.dirname(p)):
                os.symlink(l["target"], p)
        except OSError:
            pass


def delete_branch(cfg, repo, wt, log):
    """병합 끝 · 구현 없음 가지만. -d(안전 삭제)가 거절하면 스쿼시 병합 PR 끝과 같을 때만 -D."""
    b = wt.branch
    if not b:
        return None
    if b in cfg.protected_branches or b == repo.default:
        return ("kept", b, "지키는 가지 이름")
    tip = repo.branch_sha(b)
    if tip is None:
        return ("kept", b, "가지가 이미 없음")
    if tip != wt.head:
        return ("kept", b, "가지 끝이 워크트리 HEAD 와 다름(%s)" % tip[:8])
    rc, out, err = g(cfg, repo.path, "branch", "-d", b)
    if rc == 0:
        log.record("branch", {"repo": repo.path, "branch": b, "sha": tip, "method": "-d", "at": iso(time.time())})
        return ("deleted", b, "-d")
    why = tail(err, 1)
    if wt.kind == "squash" and wt.pr and wt.pr.get("state") == "MERGED" and wt.pr.get("headRefOid") == tip:
        rc2, _, err2 = g(cfg, repo.path, "branch", "-D", b)
        if rc2 == 0:
            log.record("branch", {"repo": repo.path, "branch": b, "sha": tip, "method": "-D",
                                  "pr": wt.pr.get("number"), "at": iso(time.time())})
            return ("deleted", b, "-D (스쿼시 #%s 끝과 같음)" % wt.pr.get("number"))
        why = tail(err2, 1)
    return ("kept", b, "git branch -d 거절(%s)" % why)


def cmd_clean(cfg, args):
    idle = check_idle(cfg, args.idle)
    try:
        lock = Lock(cfg.state_dir).__enter__()
    except Locked:
        die("다른 wtclean clean/restore 가 돌고 있습니다(잠금 %s)" % os.path.join(cfg.state_dir, "lock"), EXIT_LOCKED)
    partial = False
    try:
        log = RunLog(cfg, "clean" + (" --dry-run" if args.dry_run else ""))
        fetch = cfg.fetch and not args.no_fetch
        world, chosen = load(cfg, idle, fetch, args.repo, sizes=True)
        scanned = [(r, list(r.worktrees)) for r in chosen]
        for r in chosen:
            if r.error:
                log.write("! %s — %s" % (tilde(r.path), r.error))
            elif r.fetch and r.fetch.startswith("실패"):
                log.write("! %s fetch %s — 마지막으로 받은 %s 기준으로 판정" % (r.name, r.fetch, r.base_ref))
        if world.procs.ok is False:
            log.write("! 프로세스 확인 실패(%s) — 아무것도 지우지 않는다" % world.procs.err)
        targets = []
        if args.only:
            for o in args.only:
                op = os.path.abspath(os.path.expanduser(o))
                hit = None
                for r in chosen:
                    hit = find_wt(r, op) or find_wt(r, real(op))
                    if hit:
                        break
                if hit is None:
                    log.write("· %s — 설정한 저장소의 워크트리가 아님" % o)
                elif not hit.removable:
                    log.write("· %s — 대상 아님: %s%s" % (tilde(hit.path), (hit.label() + " · ") if hit.verdict != "keep"
                                                          else "", hit.reason_text()))
                elif hit not in targets:
                    targets.append(hit)
        else:
            targets = [wt for r in chosen for wt in r.worktrees if wt.removable]
        free_before = shutil.disk_usage(cfg.disk_path).free
        log.write("대상 워크트리 %d개 %s (최근 기준 %g일)" % (len(targets), human(sum(w.size or 0 for w in targets)), idle))
        removed, skipped, branches = [], [], []
        touched = []
        for wt in targets:
            repo = wt.repo
            if args.dry_run:
                log.write("· [미리 보기] %s  %s  [%s]  %s" % (human(wt.size), tilde(wt.path),
                                                          wt.branch or (wt.head or "")[:8], wt.label()))
                continue
            fresh, why = recheck(cfg, world, wt)
            if why is None:
                why = final_guard(cfg, fresh)
            if why:
                skipped.append((wt, why))
                partial = True
                log.write("· 건너뜀 %s — %s: %s" % (tilde(wt.path), REASON_KO["changed"], why))
                continue
            fresh.size = wt.size
            links = unlink_disposable(fresh)
            rec = {"repo": repo.path, "common": repo.common, "path": wt.path, "branch": wt.branch, "head": wt.head,
                   "verdict": fresh.verdict, "kind": fresh.kind, "size_bytes": wt.size,
                   "pr": wt_info(fresh)["pr"], "links": links, "at": iso(time.time())}
            log.record("removing", rec)
            rc, out, err = g(cfg, repo.path, "worktree", "remove", wt.path, timeout=1800)
            if rc != 0:
                relink(wt.path, links)
                why = tail(err, 2) or ("rc=%d" % rc)
                skipped.append((wt, REASON_KO["git-refused"] + ": " + why))
                partial = True
                log.write("· 남김 %s — %s: %s" % (tilde(wt.path), REASON_KO["git-refused"], why))
                log.record("refused", dict(rec, error=why))
                if repo not in touched:
                    touched.append(repo)
                continue
            if os.path.lexists(wt.path):
                partial = True
                rec["leftover"] = True
                log.write("  ! %s — git 은 지웠다고 했지만 폴더가 남음(직접 확인)" % tilde(wt.path))
            log.record("removed", rec)
            removed.append(fresh)
            if repo not in touched:
                touched.append(repo)
            log.write("· 지움 %9s  %s  [%s]  %s  (되살리기: git -C %s worktree add %s %s)" % (
                human(wt.size), tilde(wt.path), wt.branch or "detached", fresh.label(), tilde(repo.path),
                tilde(wt.path), (wt.head or "")[:12]))
            res = delete_branch(cfg, repo, fresh, log)
            if res:
                branches.append(res)
                log.write("    가지 %s — %s" % (res[1], ("지움 " + res[2]) if res[0] == "deleted" else ("남김: " + res[2])))
        if not args.dry_run:
            for repo in touched:
                rc, out, err = g(cfg, repo.path, "worktree", "prune", "--dry-run", "--verbose")
                if out.strip() or err.strip():
                    log.write("  %s: git worktree prune 이 정리할 항목 — %s" % (repo.name, tail(out + err, 6)), echo=False)
                rc, out, err = g(cfg, repo.path, "worktree", "prune")
                log.write("  %s: git worktree prune %s" % (repo.name, "완료" if rc == 0 else "실패(%s)" % tail(err, 1)))
        free_after = shutil.disk_usage(cfg.disk_path).free
        log.write("")
        if args.dry_run:
            log.write("[미리 보기] 지울 것: %d개 %s (실제로는 아무것도 지우지 않음)" % (
                len(targets), human(sum(w.size or 0 for w in targets))))
        else:
            log.write("지운 워크트리: %d개 %s" % (len(removed), human(sum(w.size or 0 for w in removed))))
            dl = [b for b in branches if b[0] == "deleted"]
            kl = [b for b in branches if b[0] == "kept"]
            log.write("지운 가지: %d개%s" % (len(dl), (" · 남긴 가지 %d개" % len(kl)) if kl else ""))
            for b in kl:
                log.write("  %s — %s" % (b[1], b[2]))
            if skipped:
                log.write("건너뛴 대상 %d개:" % len(skipped))
                for wt, why in skipped:
                    log.write("  %s — %s" % (tilde(wt.path), why))
        log.write("디스크 남은 공간: 전 %s → 후 %s" % (human(free_before), human(free_after)))
        kept = {}
        for r, wts in scanned:
            for wt in wts:
                if wt in targets:
                    continue
                if not wt.first and not wt.removable:
                    kept[wt.primary] = kept.get(wt.primary, 0) + 1
        if kept:
            log.write("남긴 워크트리(대표 까닭별): " + " · ".join("%s %d" % (REASON_KO.get(k, k), v) for k, v in
                                                       sorted(kept.items(), key=lambda kv: -kv[1])))
        log.write("로그: %s" % log.path)
        log.close()
    finally:
        lock.__exit__()
    return EXIT_PARTIAL if partial else EXIT_OK


# ---------------------------------------------------------------- restore

def removal_records(cfg):
    recs = []
    for p in sorted(glob.glob(os.path.join(cfg.state_dir, "log", "*.log"))):
        try:
            with open(p, encoding="utf-8", errors="surrogateescape") as f:
                for line in f:
                    if line.startswith("@removed "):
                        try:
                            d = json.loads(line[len("@removed "):])
                        except ValueError:
                            continue
                        d["_log"] = p
                        recs.append(d)
        except OSError:
            continue
    return recs


def cmd_restore(cfg, args):
    target = os.path.abspath(os.path.expanduser(args.path))
    recs = [r for r in removal_records(cfg) if fkey(r.get("path", "")) == fkey(target)]
    if not recs:
        die("로그에 지운 기록이 없습니다: %s (%s)" % (target, os.path.join(cfg.state_dir, "log")), EXIT_USAGE)
    rec = sorted(recs, key=lambda r: (r.get("at") or "", r["_log"]))[-1]
    if os.path.lexists(target) and (not os.path.isdir(target) or os.listdir(target)):
        die("이미 있는 경로입니다(비어 있지 않음): %s" % target, EXIT_USAGE)
    try:
        lock = Lock(cfg.state_dir).__enter__()
    except Locked:
        die("다른 wtclean clean/restore 가 돌고 있습니다", EXIT_LOCKED)
    try:
        repo = rec["repo"]
        commit = args.commit or rec["head"]
        branch = rec.get("branch")
        if not os.path.isdir(repo):
            die("저장소가 없습니다: %s" % repo)
        rc, _, _ = g(cfg, repo, "cat-file", "-e", commit + "^{commit}")
        if rc != 0:
            print("커밋 %s 이(가) 로컬에 없어 원격에서 받습니다" % commit[:12])
            g(cfg, repo, "fetch", "--quiet", cfg.remote, commit, timeout=cfg.fetch_timeout)
            rc, _, _ = g(cfg, repo, "cat-file", "-e", commit + "^{commit}")
            if rc != 0:
                pr = rec.get("pr") or {}
                die("커밋 %s 을(를) 찾지 못했습니다%s" % (commit, (" — PR %s 에서 받으세요" % pr.get("url")) if pr else ""))
        how = None
        if branch:
            rc, out, _ = g(cfg, repo, "rev-parse", "--verify", "--quiet", "refs/heads/%s^{commit}" % branch)
            tip = out.strip() if rc == 0 else None
            if tip == commit:
                rc, out, err = g(cfg, repo, "worktree", "add", target, branch, timeout=1800)
                if rc == 0:
                    how = "가지 %s" % branch
                else:
                    print("가지 %s 로 되살리지 못해(%s) detached 로 되살립니다" % (branch, tail(err, 1)))
            elif tip:
                print("가지 %s 가 다른 커밋(%s)을 가리켜 detached 로 되살립니다" % (branch, tip[:12]))
        if how is None:
            rc, out, err = g(cfg, repo, "worktree", "add", "--detach", target, commit, timeout=1800)
            if rc != 0:
                die("git worktree add 실패: %s" % tail(err, 3))
            how = "detached %s" % commit[:12]
            if branch:
                how += " (가지를 다시 만들려면: git -C %s switch -c %s)" % (target, branch)
        relink(target, rec.get("links"))
        log = RunLog(cfg, "restore")
        log.record("restored", {"repo": repo, "path": target, "commit": commit, "branch": branch, "how": how,
                                "at": iso(time.time())})
        log.write("되살림: %s ← %s" % (tilde(target), how))
        if rec.get("links"):
            log.write("링크 %d개를 다시 만듦: %s" % (len(rec["links"]), ", ".join(l["path"] for l in rec["links"])))
        log.write("무시되던 파일(node_modules 폴더 · .env 사본 등)은 되살아나지 않는다 — 필요하면 다시 만든다.")
        log.close()
    finally:
        lock.__exit__()
    return EXIT_OK


# ---------------------------------------------------------------- 진입점

def check_idle(cfg, idle):
    idle = cfg.idle_days if idle is None else idle
    if idle < cfg.min_idle_days:
        die("--idle 은 %g일보다 짧게 줄 수 없습니다(다른 세션이 작업 중일 수 있음)" % cfg.min_idle_days, EXIT_USAGE)
    return idle


def cmd_scan(cfg, args):
    idle = check_idle(cfg, args.idle)
    world, chosen = load(cfg, idle, cfg.fetch and not args.no_fetch, args.repo, sizes=not args.no_size)
    disc = discover(cfg, world.repos) if args.discover else None
    rep = report(cfg, world, chosen, idle, disc)
    if args.json:
        json.dump(rep, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
    else:
        print_scan(rep)
    return EXIT_OK


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wtclean", description="병합 끝 · 구현 없음 git 워크트리 정리")
    ap.add_argument("--config", default=os.environ.get("WTCLEAN_CONFIG", DEFAULT_CONFIG))
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("scan", help="읽기만: 워크트리 · 크기 · 판정")
    s.add_argument("--idle", type=float)
    s.add_argument("--json", action="store_true")
    s.add_argument("--discover", action="store_true", help="설정에 없는 저장소의 워크트리도 찾아 보고")
    s.add_argument("--no-fetch", action="store_true")
    s.add_argument("--no-size", action="store_true")
    s.add_argument("--repo", action="append")
    c = sub.add_parser("clean", help="대상만 지움")
    c.add_argument("--idle", type=float)
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--repo", action="append")
    c.add_argument("--only", action="append", help="이 워크트리만(여러 번 가능)")
    c.add_argument("--no-fetch", action="store_true")
    r = sub.add_parser("restore", help="로그대로 되살림")
    r.add_argument("path")
    r.add_argument("--commit")
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.print_help()
        return EXIT_USAGE
    if not os.path.exists(args.config) and os.path.abspath(args.config) == DEFAULT_CONFIG:
        die("설정 파일이 없습니다(%s). 먼저 복사해 채우세요: cp %s %s" % (DEFAULT_CONFIG, EXAMPLE_CONFIG, DEFAULT_CONFIG),
            EXIT_USAGE)
    try:
        cfg = Config(args.config)
    except (OSError, ValueError, KeyError) as e:
        die("설정을 읽지 못했습니다(%s): %s" % (args.config, e), EXIT_USAGE)
    if cfg.test_mode and os.environ.get("WTCLEAN_TEST_NOW"):
        sys.stderr.write("wtclean: 시험 모드 — 시계를 WTCLEAN_TEST_NOW 로 옮김\n")
    return {"scan": cmd_scan, "clean": cmd_clean, "restore": cmd_restore}[args.cmd](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
