"""(v1.8.1) 버림 · 끝난 작업 트리 지우기 — 보관본(14일)을 남기고 작업 트리 · 로컬 가지 · 원격 가지를 지운다.

두 길이 같은 코드를 쓴다.
- 버림(drop) · proposal 거절이 성공하면(events 가 부름): PR 닫기(그대로) → 보관본 → 안전 확인 → 작업 트리 → 로컬 가지 →
  원격 가지 → 흔적(dropped.json). 안전 확인에 하나라도 걸리면 지우지 않고 「정리 남음(까닭)」 — 그래도 버림 결정은 흔적에 남아
  단계는 「버림」으로 굳고(남은 작업 트리가 바뀌어도 되돌리지 않음), 회차마다(5분 간격) 다시 보아 걸림이 풀리면 같은 길로 지운다.
- 회차마다(runner 가 부름): 14일 넘은 보관본을 지우고, 저장소마다 「종료」 change 의 작업 트리를 병합 · archive 시각이 늦은 순으로
  N개(repos.json `keep_done_worktrees`, 기본 5)만 남긴다. 그보다 오래된 것은 커밋 안 한 변경이 있어도 지운다(보관본에 들어감).
  쓰는 중 · 빌려 주는 중 · 안에 다른 작업 트리(저장소) · 주 체크아웃이면 미룬다(다음 회차에 다시, 개수에서 빼지 않음).

안전 확인은 worktree-cleanup 스킬(.claude/skills/worktree-cleanup/scripts/wtclean.py)과 같은 규칙이다. 수집기가 스킬 파일에
기대지 않게 그 파일을 가져오지 않고 같은 규칙을 여기 둔다. 그 스킬의 config.json(keep 목록 · 링크를 찾는 곳 · 건너뛸 폴더)은
있으면 읽기만 한다.
"""
import fnmatch
import json
import os
import shutil
import subprocess
import tarfile
import time
import unicodedata

from . import config, gitlocal, scheduler, textutil
from .core import STAGE_ORDER, doc_rows, iso, to_epoch

BACKUP_DAYS = 14               # 보관본을 두는 날 수
KEEP_DONE = 5                  # 저장소마다 남기는 끝난 작업 트리 수(repos.json keep_done_worktrees)
DEFER_WARN = 3                 # 이만큼 넘게 미뤄지면 로그에 경고 한 줄
DEFER_RECHECK_SEC = 300        # 미룬 것만 남았으면 이 간격으로 다시 본다(둘러보기가 몇 초 걸려서 — 그 사이 회차는 그대로 미룸)
REVIVE_SEC = 600               # 지운 버림(removed · none): 버린 뒤 이만큼 지나 다시 나타나 바뀌었으면 다시 살아난 것으로 본다
#                                (정리 남음(kept)에는 쓰지 않는다 — 남은 작업 트리는 버린 줄 모르는 프로세스가 계속 바꾼다. 2026-12-19)
BIG_FILE = 20 * 1024 * 1024    # 추적 안 된 파일 묶음에서 빼는 크기
TAR_LIMIT = 512 * 1024 * 1024  # 묶음 전체 상한
LIST_LIMIT = 5000              # 뺀 목록 · 무시된 목록 줄 상한
INNER_LIMIT = 200000           # 안에 든 저장소를 찾을 때 볼 항목 상한
END, DROP = "종료", "버림"
LIVE_EXCLUDE = (END, DROP)

# wtclean config.json 기본값과 같은 값(그 파일이 있으면 그 값을 쓴다)
PROTECTED = ["main", "master", "develop", "dev"]
MEDIA_EXT = [".mp4", ".mov", ".webm", ".mkv", ".wav", ".mp3", ".m4a", ".aac", ".y4m", ".flac", ".ogg"]
SKIP_DIRS = [".git", ".Trash", "__pycache__", ".venv", ".venv-*", "venv", "site-packages", ".cache", ".npm", ".pnpm-store",
             ".gradle", ".m2", ".cargo", ".rustup"]
SKIP_PATHS = ["~/Library", "~/Desktop", "~/Documents", "~/Downloads", "~/Movies", "~/Music", "~/Pictures", "~/Applications",
              "~/.Trash"]
HEAVY_DIRS = ["node_modules", ".venv", ".venv-*", "venv", "__pycache__", "site-packages", ".pnpm-store", ".cache"]
LINK_DEPTH = 3

# 결과 글 · 카드 글(약속 v1.8.1)
PART_WT, PART_BR, PART_REMOTE = "작업 트리", "가지", "원격 가지"
CARD_DROPPED = "지움 · 보관본 %d일" % BACKUP_DAYS
CARD_DONE = "작업 트리 정리됨 · 보관본 %d일" % BACKUP_DAYS
CARD_GONE = " · 보관본 지남"
KEPT_WORD = "정리 남음"         # (2026-12-19) 버렸지만 아직 지우지 못함 — 단계는 버림, 회차마다 다시 지워 본다
OLD_KEPT_WORD = "지우지 못함"   # 그 전 수집기가 흔적(dropped.json)에 남긴 글
DEFER_CODES = ("main", "in-use", "lender", "nested")   # 끝난 작업 트리: 이것이면 미룬다(그 밖의 까닭은 대상에서 뺀다)


# ---- 경로 · 파일 ------------------------------------------------------------------------------------

def discarded_dir():
    return os.path.join(config.STATE_DIR, "discarded")


def dropped_file():
    """버린 change 의 흔적(카드를 30일 남김) — {key: {…, card, docs}}."""
    return os.path.join(config.STATE_DIR, "dropped.json")


def cleanup_file():
    """끝난 작업 트리 정리 — 지운 것 · 미룬 횟수 · 되살려 고정한 경로."""
    return os.path.join(config.STATE_DIR, "cleanup.json")


def restore_tool():
    return os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "restore-dropped.py")


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.tmp%d" % (path, os.getpid())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def fkey(s):
    """경로 비교 키(macOS 는 NFD 이름 · 대소문자 무시, Windows 는 readlink 가 붙이는 긴 경로 머리를 뗌)."""
    if s.startswith("\\\\?\\"):
        s = s[4:]
    return nfc(os.path.normpath(s)).casefold()


def under(path, base):
    p, b = fkey(path), fkey(base)
    return p == b or p.startswith(b.rstrip(os.sep) + os.sep)


def strictly_under(path, base):
    return under(path, base) and fkey(path) != fkey(base)


def real(p):
    try:
        return os.path.realpath(p)
    except OSError:
        return os.path.normpath(p)


def tilde(p):
    """보이는 경로 — 홈 아래는 ~ 로, Windows 도 / 로(맥 · 리눅스와 같은 글)."""
    home = config.HOME
    if p == home:
        return "~"
    if p and p.startswith(home + os.sep):
        p = "~" + p[len(home):]
    return p.replace(os.sep, "/") if p and os.sep != "/" else p


def _ex(p):
    """「~」를 config.HOME 으로(시험은 HOME 을 임시 폴더로 돌린다)."""
    if p == "~" or p.startswith("~/"):
        return config.HOME + p[1:]
    return p


def _match(name, pats):
    return any(fnmatch.fnmatchcase(name, pat) for pat in pats)


def _last(s, n=160):
    lines = [x.strip() for x in (s or "").strip().splitlines() if x.strip()]
    return (lines[-1] if lines else "")[:n]


def human(n):
    if n is None:
        return "?"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0
    return "%.1f TB" % n


def du(path):
    """크기(바이트) — 목록 도구만 쓴다(회차에서는 재지 않음)."""
    try:
        p = subprocess.run(["du", "-skP", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1800)
        return int(p.stdout.split()[0]) * 1024
    except (OSError, subprocess.TimeoutExpired, IndexError, ValueError):
        return None


def _safe(s):
    out = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in str(s or ""))
    return out.strip("._") or "_"


def branch_matches(branch, name):
    """우리가 만든 change 가지 = 가지 이름이 change 이름과 맞음(`<이름>` 또는 `…/<이름>`)."""
    return bool(branch and name) and (branch == name or branch.endswith("/" + name))


# ---- 설정 -------------------------------------------------------------------------------------------

def keep_setting(short=None, path=None):
    """repos.json 맨 위 `keep_done_worktrees`(기본 5), 저장소 항목에 같은 이름이 있으면 그 값."""
    data = load_json(path or config.REPOS_FILE, {})
    n = KEEP_DONE
    if isinstance(data, dict):
        n = _int(data.get("keep_done_worktrees"), n)
        for r in data.get("repos") or []:
            if isinstance(r, dict) and r.get("short") == short:
                n = _int(r.get("keep_done_worktrees"), n)
    return n


def _int(v, default):
    try:
        v = int(v)
    except (TypeError, ValueError):
        return default
    return v if v >= 0 else default


class Rules:
    """wtclean config.json(있으면 읽기만) — keep · 링크를 찾는 곳 · 건너뛸 폴더 · 보호 가지 · 영상 확장자."""

    def __init__(self):
        p = os.environ.get("CHANGEBOARD_WTCLEAN_CONFIG") or os.path.join(
            config.WORKSPACE_DIR, ".claude", "skills", "worktree-cleanup", "scripts", "config.json")
        raw = load_json(p, {})
        raw = raw if isinstance(raw, dict) else {}
        self.keep = [real(_ex(x)) for x in raw.get("keep", []) if isinstance(x, str)]
        self.protected = list(raw.get("protected_branches") or PROTECTED)
        self.link_depth = int(raw.get("link_depth", LINK_DEPTH))
        roots = raw.get("link_roots") or [{"path": "~", "depth": LINK_DEPTH}]
        self.link_roots = [(real(_ex(x["path"])), int(x.get("depth", LINK_DEPTH))) for x in roots if x.get("path")]
        self.skip_dirs = list(raw.get("skip_dirs") or SKIP_DIRS)
        self.skip_paths = [real(_ex(x)) for x in (raw.get("skip_paths") or SKIP_PATHS)]
        self.heavy = list(raw.get("ignored_skip_dirs") or HEAVY_DIRS)
        self.media = set(e.lower() for e in (raw.get("media_ext") or MEDIA_EXT))
        self.check_docker = bool(raw.get("check_docker", True))

    def kept(self, *paths):
        for k in self.keep:
            for p in paths:
                if p and under(p, k):
                    return k
        return None


# ---- git --------------------------------------------------------------------------------------------

def _run(cmd, cwd=None, timeout=120, stdout=None):
    env = dict(os.environ)
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_PREFIX", "GIT_OBJECT_DIRECTORY",
              "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(k, None)
    env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=stdout or subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
    except FileNotFoundError as e:
        return 127, "", str(e)
    except subprocess.TimeoutExpired:
        return 124, "", "시간 초과(%s초)" % timeout
    except OSError as e:
        return 126, "", str(e)
    out = p.stdout.decode("utf-8", "surrogateescape") if (stdout is None and p.stdout is not None) else ""
    return p.returncode, out, p.stderr.decode("utf-8", "replace")


def git(cwd, *args, **kw):
    return _run(["git", "-c", "core.quotepath=off"] + list(args), cwd=cwd, **kw)


def list_worktrees(root):
    """`git worktree list --porcelain` → [{path, head, branch, detached, locked, prunable, first}] (bare 는 뺌)."""
    rc, out, err = git(root, "worktree", "list", "--porcelain", timeout=60)
    if rc != 0:
        raise gitlocal.GitError("git worktree list (%s): %s" % (root, _last(err)))
    wts, cur = [], None
    for line in out.splitlines():
        if line.startswith("worktree "):
            cur = {"path": os.path.normpath(line[9:]), "head": None, "branch": None, "bare": False, "detached": False, "locked": None,
                   "prunable": None, "first": not wts}
            wts.append(cur)
        elif cur is None:
            continue
        elif line.startswith("HEAD "):
            cur["head"] = line[5:]
        elif line.startswith("branch "):
            b = line[7:]
            cur["branch"] = b[len("refs/heads/"):] if b.startswith("refs/heads/") else b
        elif line == "bare":
            cur["bare"] = True
        elif line == "detached":
            cur["detached"] = True
        elif line == "locked" or line.startswith("locked "):
            cur["locked"] = line[7:].strip() or True
        elif line == "prunable" or line.startswith("prunable "):
            cur["prunable"] = line[9:].strip() or True
    return [w for w in wts if not w["bare"]]


def rev(root, ref):
    rc, out, _ = git(root, "rev-parse", "--verify", "-q", ref + "^{commit}", timeout=30)
    return out.strip() if rc == 0 and out.strip() else None


class RepoView:
    """등록 저장소 하나: 클론마다 작업 트리 목록 · 공통 git 폴더 · 기본 가지 · 원격."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.short = cfg["short"]
        self.remote = "origin" if cfg.get("repo") else None
        self.clones = []   # [{"root", "common", "worktrees", "default"}]
        self.error = None
        for rp in cfg.get("paths") or []:
            if not os.path.isdir(rp):
                continue
            try:
                wts = list_worktrees(rp)
            except gitlocal.GitError as e:
                self.error = str(e)
                continue
            rc, common, _ = git(rp, "rev-parse", "--git-common-dir", timeout=30)
            common = common.strip()
            if common and not os.path.isabs(common):
                common = os.path.join(rp, common)
            try:
                ref = gitlocal.base_ref(rp, bool(self.remote))[0] or "main"
            except gitlocal.GitError:
                ref = "main"
            self.clones.append({"root": rp, "common": real(common) if common else None, "worktrees": wts,
                                "default": ref.split("/")[-1]})

    def find(self, path):
        """작업 트리 경로 → (클론, 그 작업 트리 항목) 또는 (None, None)."""
        for cl in self.clones:
            for w in cl["worktrees"]:
                if fkey(w["path"]) == fkey(path) or fkey(real(w["path"])) == fkey(real(path)):
                    return cl, w
        return None, None

    def by_branch(self, branch):
        for cl in self.clones:
            for w in cl["worktrees"]:
                if w["branch"] == branch:
                    return cl, w
        return None, None

    def default_branches(self, rules):
        return set(rules.protected) | set(cl["default"] for cl in self.clones)


# ---- 쓰는 중(프로세스 · 컨테이너) — wtclean Procs · Docker 와 같은 규칙 ----------------------------------

class PathIndex:
    """경로 집합에서 「이 경로를 품은 것」을 위로 거슬러 올라가며 찾는다."""

    def __init__(self, paths):
        self.keys = {}
        for p in paths:
            self.keys.setdefault(fkey(p), p)

    def containing(self, path):
        if not path or not os.path.isabs(path):
            return []
        k, hits = fkey(path), []
        while True:
            if k in self.keys:
                hits.append(k)
            parent = os.path.dirname(k)
            if parent == k or not parent:
                break
            k = parent
        return hits


class Procs:
    """ps(명령줄) · lsof(cwd · 열린 파일)를 한 번에 찍어 둔다. ok=False 면 확인하지 못함(지우지 않음)."""

    def __init__(self):
        self.ok, self.err = True, None
        self.files, self.args, self.listen = [], [], {}
        self.me = os.getpid()
        self.ancestors = set()
        rc, out, err = _run(["ps", "-axww", "-o", "pid=,ppid=,command="], timeout=60)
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
        if not ppid and self._proc_args():               # ps 가 없는 리눅스(슬림 컨테이너) — /proc 의 명령줄
            p = self._ppid.get(os.getppid())
            while p and p not in self.ancestors and p != 1:
                self.ancestors.add(p)
                p = self._ppid.get(p)
        rc, out, err = _run(["lsof", "-nP", "-w", "-Fpcfn"], timeout=180)
        if not out.strip():
            if self._proc_files():                       # lsof 가 없는 리눅스(WSL · 컨테이너) — /proc 의 cwd · 열린 파일
                return
            self.ok, self.err = False, _last(err) or ("lsof rc=%d" % rc)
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

    def _proc_args(self):
        """/proc/<pid>/cmdline · stat → self.args · self._ppid(ps 대신). 리눅스가 아니면 거짓."""
        self._ppid = {}
        if not os.path.isdir("/proc/self"):
            return False
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                with open("/proc/%s/cmdline" % d, "rb") as f:
                    argv = [x.decode("utf-8", "replace") for x in f.read().split(b"\0") if x]
                with open("/proc/%s/stat" % d, "rb") as f:
                    stat = f.read().decode("utf-8", "replace")
            except OSError:
                continue
            try:
                self._ppid[int(d)] = int(stat.rsplit(")", 1)[1].split()[1])
            except (IndexError, ValueError):
                pass
            if argv:
                self.args.append((int(d), os.path.basename(argv[0]), " ".join(argv)))
        return True

    def _proc_files(self):
        """/proc/<pid>/cwd · fd/* (읽을 수 있는 프로세스 — lsof -w 와 같은 범위) → self.files. 리눅스가 아니면 거짓."""
        if not os.path.isdir("/proc/self/fd"):
            return False
        for d in os.listdir("/proc"):
            if not d.isdigit() or int(d) == self.me:
                continue
            base = "/proc/" + d
            try:
                with open(base + "/comm") as f:
                    cmd = f.read().strip() or "?"
            except OSError:
                continue
            try:
                self.files.append((int(d), cmd, "cwd", os.readlink(base + "/cwd")))
            except OSError:
                pass
            try:
                fds = os.listdir(base + "/fd")
            except OSError:
                continue
            for fd in fds:
                try:
                    self.files.append((int(d), cmd, fd, os.readlink(base + "/fd/" + fd)))
                except OSError:
                    pass
        return True

    def index(self, paths):
        """{경로 키: ["node(123, cwd)", …]}"""
        idx = PathIndex(paths)
        found = {}

        def note(k, pid, cmd, how):
            found.setdefault(k, {}).setdefault(pid, "%s(%d, %s)" % (cmd, pid, how))

        for pid, cmd, fd, name in self.files:
            for k in idx.containing(name.split(" (", 1)[0]):
                note(k, pid, cmd, "cwd" if fd == "cwd" else "열린 파일")
        for pid, cmd, args in self.args:
            if pid == self.me or pid in self.ancestors:
                continue
            for tok in args.split():
                for part in tok.split("="):
                    part = part.strip("'\"")
                    if os.path.isabs(part):
                        for k in idx.containing(part):
                            note(k, pid, cmd, "명령줄")
        return dict((k, list(v.values())) for k, v in found.items())


DOCKER_FMT = '{{.Name}}\t{{.State.Status}}{{range .Mounts}}{{if eq .Type "bind"}}\t{{.Source}}{{end}}{{end}}'


class Docker:
    def __init__(self, enabled=True):
        self.items = []
        if not enabled or not shutil.which("docker"):
            return
        rc, out, _ = _run(["docker", "ps", "-aq", "--no-trunc"], timeout=20)
        ids = out.split() if rc == 0 else []
        if not ids:
            return
        rc, out, _ = _run(["docker", "inspect", "--format", DOCKER_FMT] + ids, timeout=60)
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            for src in parts[2:]:
                src = src.strip()
                if src.startswith("/host_mnt/"):
                    src = src[len("/host_mnt"):]
                if src:
                    self.items.append((parts[0].lstrip("/"), parts[1], src))

    def index(self, paths):
        idx, found = PathIndex(paths), {}
        for name, status, src in self.items:
            for k in idx.containing(src):
                s = "%s(%s)" % (name, status)
                if s not in found.setdefault(k, []):
                    found[k].append(s)
        return found


# 시험은 이 둘을 가짜로 바꾼다(진짜 lsof · docker 를 부르지 않게)
def scan_procs():
    return Procs()


def scan_docker(rules):
    return Docker(rules.check_docker)


# ---- 빌려 주는 곳(링크) — wtclean Links 와 같은 규칙 ------------------------------------------------------

class Links:
    """작업 트리들 · 홈(깊이 3) 아래 심볼릭 링크를 읽어, 남의 링크가 가리키는 작업 트리를 찾는다."""

    def __init__(self, rules, wt_paths):
        self.rules = rules
        self.idx = PathIndex(wt_paths)
        self.lenders = {}
        self.visited = {}
        for p in wt_paths:
            if os.path.isdir(p):
                self.walk(p, rules.link_depth)
        for r, d in rules.link_roots:
            if os.path.isdir(r):
                self.walk(r, d)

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
                    if _match(e.name, self.rules.skip_dirs) or any(under(e.path, p) for p in self.rules.skip_paths):
                        continue
                    if rem > 1:
                        stack.append((e.path, rem - 1))

    def scan_node_modules(self, nm):
        """진짜 node_modules 는 안으로 들어가지 않고 바로 아래(와 @scope 아래) 링크만 본다."""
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
        hits = self.idx.containing(path)
        owner = hits[0] if hits else None
        hops, cur = [], path
        for _ in range(40):
            try:
                t = os.readlink(cur)
            except OSError:
                break
            nxt = os.path.normpath(os.path.join(os.path.dirname(cur), t))
            hops.append(nxt)
            hops.append(os.path.join(real(os.path.dirname(nxt)), os.path.basename(nxt)))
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
                    continue   # 바깥 작업 트리 안쪽의 링크가 바깥을 가리키는 것은 빌림이 아니다
                seen.add(k)
                try:
                    tgt = os.readlink(path)
                except OSError:
                    tgt = h
                s = "%s → %s" % (tilde(path), tgt)
                if s not in self.lenders.setdefault(k, []):
                    self.lenders[k].append(s)


# ---- 바깥 세상 · 안전 확인 -----------------------------------------------------------------------------

class World:
    """한 번 둘러본 바깥 세상: 등록 저장소의 작업 트리 목록(바로) · 프로세스 · 컨테이너 · 링크(처음 확인할 때)."""

    def __init__(self, repos, rules=None):
        self.rules = rules or Rules()
        self.views = {cfg["short"]: RepoView(cfg) for cfg in repos}
        wt_paths, known, protected = [], [], []
        for v in self.views.values():
            protected += list(v.cfg.get("paths") or [])
            for cl in v.clones:
                protected.append(cl["root"])
                if cl["common"]:
                    protected.append(cl["common"])
                for w in cl["worktrees"]:
                    wt_paths += [w["path"], real(w["path"])]
                    if w["first"]:
                        protected.append(w["path"])
        known = wt_paths + protected + list(self.rules.keep)
        self.wt_paths = wt_paths
        self.known = known
        self.protected = set(fkey(p) for p in protected) | set(fkey(real(p)) for p in protected)
        self._scanned = False

    def scan(self):
        if self._scanned:
            return self
        self._scanned = True
        self.procs = scan_procs()
        self.proc_users = self.procs.index(self.wt_paths) if self.procs.ok else {}
        dk = scan_docker(self.rules)
        self.docker_users = dk.index(self.wt_paths)
        real_wt = []
        for p in self.wt_paths:
            r = real(p)
            if os.path.isdir(r) and r not in real_wt:
                real_wt.append(r)
        self.links = Links(self.rules, real_wt)
        return self

    def _users(self, table, t):
        out = []
        for k in (fkey(t.path), fkey(t.real)):
            for s in table.get(k, []):
                if s not in out:
                    out.append(s)
        return out

    def check(self, t):
        """→ [(코드, 까닭 글)] — 비었으면 지워도 됨. 코드: main · locked · unsafe · keep · in-use · lender · nested · default."""
        out = []
        if t.first or t.wt.get("first"):
            out.append(("main", "주 체크아웃"))
        elif fkey(t.path) in self.protected or fkey(t.real) in self.protected:
            out.append(("main", "저장소 루트"))
        else:
            why = gitfile_problem(t)
            if why:
                out.append(("main", why))
        if t.wt.get("locked"):
            out.append(("locked", "잠긴 작업 트리"))
        parts = [x for x in t.real.split(os.sep) if x]
        if len(parts) < 3 or under(config.HOME, t.real) or under(config.HOME, t.path):
            out.append(("unsafe", "경로가 얕거나 홈을 품음"))
        k = self.rules.kept(t.path, t.real)
        if k:
            out.append(("keep", "worktree-cleanup keep 목록(%s)" % tilde(k)))
        if out and out[0][0] == "main":
            return out
        self.scan()
        if self.procs.ok is False:
            out.append(("in-use", "프로세스를 확인하지 못함(%s)" % (self.procs.err or "lsof")))
        users = self._users(self.proc_users, t) + self._users(self.docker_users, t)
        if users:
            out.append(("in-use", "쓰는 프로세스: " + ", ".join(users[:3]) + (" 외 %d" % (len(users) - 3) if len(users) > 3 else "")))
        lent = []
        for k in (fkey(t.path), fkey(t.real)):
            for s in self.links.lenders.get(k, []):
                if s not in lent:
                    lent.append(s)
        if lent:
            out.append(("lender", "빌려 주는 링크: " + ", ".join(lent[:2]) + (" 외 %d" % (len(lent) - 2) if len(lent) > 2 else "")))
        inner = []
        for p in self.known:
            if (strictly_under(p, t.real) or strictly_under(p, t.path)) and fkey(real(p)) != fkey(t.real):
                if tilde(p) not in inner:
                    inner.append(tilde(p))
        found, why = inner_repos(t.path, self.rules)
        for p in found:
            if p not in inner:
                inner.append(p)
        if inner:
            out.append(("nested", "안에 다른 작업 트리 · 저장소: " + ", ".join(inner[:2])))
        elif why:
            out.append(("nested", why))
        if t.branch and t.branch in t.view.default_branches(self.rules):
            out.append(("default", "기본 가지(%s)" % t.branch))
        return out


def gitfile_problem(t):
    """작업 트리의 .git 이 폴더(주 체크아웃)거나 이 저장소의 worktrees/ 를 가리키지 않으면 까닭."""
    gf = os.path.join(t.path, ".git")
    if os.path.isdir(gf) and not os.path.islink(gf):
        return "주 체크아웃(.git 이 폴더)"
    try:
        with open(gf, encoding="utf-8", errors="surrogateescape") as f:
            line = f.readline().strip()
    except OSError:
        return None if not os.path.isdir(t.path) else "주 체크아웃인지 알 수 없음(.git 파일 없음)"
    if not line.startswith("gitdir:"):
        return "주 체크아웃인지 알 수 없음(.git 파일 꼴)"
    d = line[len("gitdir:"):].strip()
    d = real(d if os.path.isabs(d) else os.path.join(t.path, d))
    common = t.clone.get("common")
    if common and not strictly_under(d, os.path.join(common, "worktrees")):
        return "주 체크아웃(.git 이 worktrees/ 를 가리키지 않음)"
    return None


def inner_repos(path, rules, limit=INNER_LIMIT):
    """안에 든 저장소: 채워진 서브모듈 · 추적 안 된(무시된 것 포함) 폴더 안의 .git. node_modules 같은 큰 폴더 안은 보지 않는다.
    → ([상대 경로…], 다 못 봤으면 까닭)."""
    if not os.path.isdir(path):
        return [], None
    found = []
    rc, out, err = git(path, "ls-files", "-s", "-z", timeout=120)
    if rc != 0:
        return [], "안을 확인하지 못함(ls-files: %s)" % _last(err, 80)
    for rec in out.split("\0"):
        meta, _, p = rec.partition("\t")
        if meta.startswith("160000 ") and os.path.exists(os.path.join(path, p, ".git")):
            found.append(p + "(서브모듈)")
    rc, out, err = git(path, "ls-files", "-z", "--others", "--directory", timeout=300)
    if rc != 0:
        return found, "안을 확인하지 못함(ls-files: %s)" % _last(err, 80)
    budget = [limit]
    for rel in out.split("\0"):
        if not rel.endswith("/"):
            continue
        top = os.path.join(path, rel.rstrip("/"))
        if os.path.islink(top):
            continue
        if os.path.exists(os.path.join(top, ".git")):
            found.append(rel.rstrip("/"))
            continue
        if _match(os.path.basename(top), rules.heavy):
            continue
        stack = [top]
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
                        found.append(os.path.relpath(d, path).replace(os.sep, "/"))
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False) and not _match(e.name, rules.heavy):
                            stack.append(e.path)
                    except OSError:
                        continue
        if budget[0] <= 0:
            return found, "안을 다 보지 못함(%d개 넘음)" % limit
    return found, None


# ---- 지울 대상 ---------------------------------------------------------------------------------------

class Target:
    """지울 작업 트리 하나(그 작업 트리 · 가지 · 그것을 쓰던 change key 들)."""

    def __init__(self, view, clone, wt, keys, name, title=None, pr=None, remote_ok=True):
        self.view, self.clone, self.wt = view, clone, wt
        self.root = clone["root"]
        self.path = wt["path"]
        self.real = real(wt["path"])
        self.branch = wt.get("branch")
        self.head = wt.get("head")
        self.first = bool(wt.get("first"))
        self.keys = list(keys)
        self.name = name
        self.title = title
        self.pr = pr
        self.remote_ok = remote_ok


class BackupError(Exception):
    pass


def _bases(t):
    """보관본 bundle 에서 뺄 기본 가지 끝(로컬 · 원격)."""
    out = []
    d = t.clone.get("default") or "main"
    for ref in ["refs/heads/" + d] + (["refs/remotes/%s/%s" % (t.view.remote, d)] if t.view.remote else []):
        sha = rev(t.root, ref)
        if sha and sha not in out:
            out.append(sha)
    return out


def _is_ancestor(root, a, b):
    rc, _, _ = git(root, "merge-base", "--is-ancestor", a, b, timeout=60)
    return rc == 0


def make_backup(t, now, kind):
    """보관본 폴더: branch.bundle(기본 가지에 없는 커밋) · changes.patch(`git diff --binary HEAD`) · untracked.txt ·
    untracked.tar.gz(node_modules · 영상 · 큰 파일 뺌) · excluded.txt(뺀 것 · 무시된 것) · meta.json. → 폴더 경로."""
    rules = Rules()
    base = os.path.join(discarded_dir(), "%s-%s-%s" % (_safe(t.view.short), _safe(t.name),
                                                          time.strftime("%Y%m%d-%H%M%S", time.localtime(now))))
    d, i = base, 2
    while os.path.exists(d):
        d, i = "%s-%d" % (base, i), i + 1
    os.makedirs(discarded_dir(), exist_ok=True)
    try:
        os.chmod(discarded_dir(), 0o700)
    except OSError:
        pass
    os.makedirs(d, mode=0o700)
    meta = {"version": 1, "key": t.keys[0] if t.keys else None, "keys": t.keys, "kind": kind, "repo": t.view.short,
            "name": t.name, "title": textutil.mask(t.title) if t.title else None, "root": t.root, "worktree": t.path,
            "branch": t.branch, "head": t.head, "default": t.clone.get("default"), "bundle": None, "headInBase": False,
            "pr": ({"number": t.pr.get("number"), "url": t.pr.get("url")} if t.pr and t.pr.get("number") else None),
            "removedAt": None, "backupAt": iso(now), "expiresAt": iso(now + BACKUP_DAYS * 86400), "removed": [],
            "patch": False, "untracked": 0, "excluded": 0,
            "restore": "%s %s %s" % (scheduler.py_cmd(), restore_tool(), d)}
    try:
        # 1) 가지 — 기본 가지에 다 들어 있으면 bundle 이 비므로 HEAD 만 적는다(되살릴 때 git branch <가지> <HEAD>)
        bases = _bases(t)
        if t.branch and t.head:
            if any(_is_ancestor(t.root, t.head, b) for b in bases):
                meta["headInBase"] = True
            else:
                rc, _, err = git(t.root, "bundle", "create", os.path.join(d, "branch.bundle"), "refs/heads/" + t.branch,
                                 *["^" + b for b in bases], timeout=900)
                if rc != 0:
                    raise BackupError("git bundle 실패(%s)" % _last(err, 100))
                meta["bundle"] = "branch.bundle"
        if os.path.isdir(t.path):
            # 2) 커밋 안 한 변경
            pp = os.path.join(d, "changes.patch")
            with open(pp, "wb") as f:
                rc, _, err = git(t.path, "diff", "--binary", "HEAD", timeout=900, stdout=f)
            if rc != 0:
                raise BackupError("git diff 실패(%s)" % _last(err, 100))
            if os.path.getsize(pp) == 0:
                os.remove(pp)
            else:
                meta["patch"] = True
            # 3) 추적 안 된 파일
            n_in, n_out = _untracked(t.path, d, rules)
            meta["untracked"], meta["excluded"] = n_in, n_out
    except BackupError:
        shutil.rmtree(d, ignore_errors=True)
        raise
    except OSError as e:
        shutil.rmtree(d, ignore_errors=True)
        raise BackupError("보관본 쓰기 실패(%s)" % type(e).__name__)
    write_meta(d, meta)
    return d


def write_meta(d, meta):
    p = os.path.join(d, "meta.json")
    fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def read_meta(d):
    m = load_json(os.path.join(d, "meta.json"), None)
    return m if isinstance(m, dict) else None


def _untracked(path, d, rules):
    """→ (묶은 수, 뺀 수). untracked.txt = 추적 안 된 파일 전부, excluded.txt = 묶지 않은 것과 까닭 · 무시된 항목."""
    rc, out, err = git(path, "ls-files", "--others", "--exclude-standard", "-z", timeout=300)
    if rc != 0:
        raise BackupError("추적 안 된 파일 목록 실패(%s)" % _last(err, 100))
    files = sorted(x for x in out.split("\0") if x)
    excluded, total, added = [], 0, 0
    if files:
        with open(os.path.join(d, "untracked.txt"), "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write("\n".join(files) + "\n")
        tf = tarfile.open(os.path.join(d, "untracked.tar.gz"), "w:gz", compresslevel=6)
        try:
            for rel in files:
                parts = rel.split("/")
                full = os.path.join(path, rel)
                why = None
                if any(_match(x, rules.heavy) for x in parts[:-1]):
                    why = "큰 폴더(%s)" % next(x for x in parts[:-1] if _match(x, rules.heavy))
                elif os.path.splitext(rel)[1].lower() in rules.media:
                    why = "영상 · 소리"
                else:
                    try:
                        st = os.lstat(full)
                    except OSError:
                        why = "읽을 수 없음"
                        st = None
                    if st is not None and not os.path.islink(full):
                        if st.st_size > BIG_FILE:
                            why = "큰 파일(%s)" % human(st.st_size)
                        elif total + st.st_size > TAR_LIMIT:
                            why = "묶음 상한(%s) 넘음" % human(TAR_LIMIT)
                        else:
                            total += st.st_size
                if why:
                    excluded.append("%s\t%s" % (rel, why))
                    continue
                try:
                    tf.add(full, arcname=rel, recursive=False)
                    added += 1
                except OSError as e:
                    excluded.append("%s\t읽을 수 없음(%s)" % (rel, type(e).__name__))
        finally:
            tf.close()
        if not added:
            os.remove(os.path.join(d, "untracked.tar.gz"))
    rc, out, _ = git(path, "ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z", timeout=300)
    ignored = sorted(x for x in out.split("\0") if x) if rc == 0 else []
    if excluded or ignored:
        with open(os.path.join(d, "excluded.txt"), "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write("# 묶지 않은 추적 안 된 파일(경로 \t 까닭)\n")
            f.write("\n".join(excluded[:LIST_LIMIT]) + ("\n" if excluded else ""))
            if len(excluded) > LIST_LIMIT:
                f.write("… 외 %d개\n" % (len(excluded) - LIST_LIMIT))
            f.write("# 무시된 파일 · 폴더(.gitignore — 보관하지 않음)\n")
            f.write("\n".join(ignored[:LIST_LIMIT]) + ("\n" if ignored else ""))
            if len(ignored) > LIST_LIMIT:
                f.write("… 외 %d개\n" % (len(ignored) - LIST_LIMIT))
    return added, len(excluded)


def expire_backups(now, log=None, dry_run=False):
    """14일 넘은 보관본을 지운다. → 지운(지울) 폴더 이름 목록."""
    root = discarded_dir()
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for n in names:
        d = os.path.join(root, n)
        if not os.path.isdir(d) or os.path.islink(d):
            continue
        meta = read_meta(d) or {}
        t = to_epoch(meta.get("backupAt"))
        if t is None:
            try:
                t = os.stat(d).st_mtime
            except OSError:
                continue
        if t > now - BACKUP_DAYS * 86400:
            continue
        out.append(n)
        if not dry_run:
            shutil.rmtree(d, ignore_errors=True)
            if log:
                log("보관본 지움(%d일 지남): %s" % (BACKUP_DAYS, n))
    return out


# ---- 지우기 -----------------------------------------------------------------------------------------

def branch_exists(root, branch):
    rc, _, _ = git(root, "show-ref", "--verify", "-q", "refs/heads/" + branch, timeout=30)
    return rc == 0


def remove(t, remote=True):
    """작업 트리 → prune → 로컬 가지 → (remote 이고 우리 change 가지면) 원격 가지. → (지운 것 목록, 메모 목록).
    작업 트리를 못 지우면 RuntimeError(그 뒤는 하지 않음)."""
    removed, notes = [], []
    if os.path.isdir(t.path):
        rc, _, err = git(t.root, "worktree", "remove", "--force", t.path, timeout=900)
        if rc != 0 and os.path.isdir(t.path):
            raise RuntimeError("작업 트리 지우기 실패(%s)" % _last(err, 100))
    removed.append(PART_WT)
    git(t.root, "worktree", "prune", timeout=60)
    if t.branch:
        if branch_exists(t.root, t.branch):
            rc, _, err = git(t.root, "branch", "-D", t.branch, timeout=60)
            if rc == 0:
                removed.append(PART_BR)
            else:
                notes.append("가지 못 지움(%s)" % _last(err, 80))
        if remote and t.view.remote:
            if not t.remote_ok:
                notes.append("원격 가지 남김(가지 이름이 change 이름과 다름)")
            else:
                rc, out, err = git(t.root, "ls-remote", "--heads", t.view.remote, "refs/heads/" + t.branch, timeout=60)
                if rc != 0:
                    notes.append("원격 가지 확인 실패(%s)" % _last(err, 80))
                elif out.strip():
                    rc, _, err = git(t.root, "push", t.view.remote, "--delete", t.branch, timeout=180)
                    if rc == 0:
                        removed.append(PART_REMOTE)
                    else:
                        notes.append("원격 가지 못 지움(%s)" % _last(err, 80))
                else:
                    notes.append("원격 가지 없음")
    return removed, notes


def removed_text(removed, notes=None):
    s = "지움(%s) · 보관본 %d일" % (" · ".join(removed), BACKUP_DAYS)
    hard = [n for n in notes or [] if not n.startswith("원격 가지 없음")]
    return s + ("(%s)" % "; ".join(hard) if hard else "")


def kept_text(reasons):
    """「정리 남음(까닭)」 — 까닭은 앞 둘까지."""
    return "%s(%s)" % (KEPT_WORD, "; ".join(r for _, r in reasons[:2]))


def kept_card_text(text):
    """흔적의 정리 남음 글 → 카드 · 「정리」 칸 글(옛 「지우지 못함(…)」도 「정리 남음(…)」으로)."""
    if text and text.startswith(OLD_KEPT_WORD):
        return KEPT_WORD + text[len(OLD_KEPT_WORD):]
    return text


def _other_users(changes, key_set, path, branch, live_only=True):
    """같은 작업 트리나 가지를 쓰는 다른 change key 들(종료 · 버림은 뺌)."""
    out = []
    for c in changes:
        if c.get("key") in key_set:
            continue
        if live_only and c.get("stage") in LIVE_EXCLUDE:
            continue
        w = c.get("where") or {}
        pr = c.get("pr") or {}
        same_wt = bool(w.get("worktree") and path and fkey(real(w["worktree"])) == fkey(real(path)))
        same_br = bool(branch and ((w.get("worktree") and w.get("branch") == branch)
                                   or (pr.get("state") == "OPEN" and pr.get("branch") == branch)))
        if same_wt or same_br:
            out.append(c["key"])
    return out


# ---- 버림(drop · proposal 거절 · sweep) -------------------------------------------------------------

class Result:
    def __init__(self, state, text, backup=None, removed=None, notes=None, why=None, plan=None):
        self.state, self.text = state, text
        self.backup, self.removed, self.notes, self.why = backup, removed or [], notes or [], why
        self.plan = plan or []


def drop_target(world, change, changes):
    """버린 change → (Target, None) 또는 (None, Result(지울 것 없음 · 지우지 못함))."""
    key = change["key"]
    short, _, name = key.partition("/")
    view = world.views.get(short)
    w = change.get("where") or {}
    path, branch = w.get("worktree"), w.get("branch")
    if view is None:
        return None, Result("kept", kept_text([("x", "모르는 저장소")]))
    if not path:
        return None, Result("none", "지울 작업 트리 없음")
    clone, wt = view.find(path)
    if wt is None:
        if not os.path.isdir(path):
            return None, Result("none", "지울 작업 트리 없음(이미 없음)")
        return None, Result("kept", kept_text([("x", "작업 트리 목록에 없음")]))
    if wt.get("branch") != branch or not branch:
        return None, Result("kept", kept_text([("x", "작업 트리 가지가 바뀜(%s)" % (wt.get("branch") or "분리된 HEAD"))]))
    t = Target(view, clone, wt, [key], name, title=change.get("title"), pr=change.get("pr"))
    if not branch_matches(branch, name):
        return t, Result("kept", kept_text([("name", "가지 이름이 change 이름과 다름(%s)" % branch)]))
    others = _other_users(changes, {key}, path, branch)
    if others:
        return t, Result("kept", kept_text([("other", "다른 change 가 씀(%s)" % ", ".join(others[:2]))]))
    return t, None


def plan_lines(t, reasons):
    lines = ["보관본: %s/%s-%s-<시각>/ (bundle · 패치 · 추적 안 된 파일 · meta)" % (tilde(discarded_dir()), _safe(t.view.short),
                                                                         _safe(t.name))]
    if reasons:
        lines.append("안전 확인: 걸림 — " + "; ".join(r for _, r in reasons))
        lines.append("지우지 않음(보관본도 지움)")
        return lines
    lines.append("안전 확인: 통과")
    lines.append("git -C %s worktree remove --force %s → git worktree prune → git branch -D %s" % (
        tilde(t.root), tilde(t.path), t.branch))
    if t.view.remote and t.remote_ok:
        lines.append("git -C %s push %s --delete %s   (원격 가지가 있으면)" % (tilde(t.root), t.view.remote, t.branch))
    lines.append("흔적: %s" % tilde(dropped_file()))
    return lines


FOLDER_ONLY = "change 폴더"


def untracked_change_dir(t):
    """작업 트리 가지가 이 change 의 것이 아닐 때(가지 이름이 다름 — 주 체크아웃 · 다른 기능 가지) — change 폴더가 한 번도 커밋되지 않은
    (추적 · 무시 파일 없이 통째로 「??」) 폴더면 그 경로, 아니면 None. 그런 폴더만 옮긴다(작업 트리 · 가지는 그대로)."""
    rel = "%s/%s" % (gitlocal.CHANGES, t.name)
    cdir = os.path.join(t.path, rel)
    if not os.path.isdir(cdir) or os.path.islink(cdir):
        return None
    rc, out, _ = git(t.path, "ls-files", "--", rel, timeout=60)
    if rc != 0 or out.strip():
        return None
    rc, out, _ = git(t.path, "status", "--porcelain", "--ignored", "--untracked-files=normal", "--", rel, timeout=60)
    lines = [ln for ln in out.splitlines() if ln.strip()]
    if rc != 0 or lines != ["?? %s/" % rel]:
        return None
    return cdir


def move_change_dir(t, cdir, now, kind):
    """커밋된 적 없는 change 폴더 하나를 보관본 폴더로 옮긴다(되살리기 = 도로 옮김). → 보관본 경로."""
    base = os.path.join(discarded_dir(), "%s-%s-%s" % (_safe(t.view.short), _safe(t.name),
                                                          time.strftime("%Y%m%d-%H%M%S", time.localtime(now))))
    d, i = base, 2
    while os.path.exists(d):
        d, i = "%s-%d" % (base, i), i + 1
    os.makedirs(discarded_dir(), exist_ok=True)
    os.makedirs(d, mode=0o700)
    shutil.move(cdir, os.path.join(d, t.name))
    write_meta(d, {"version": 1, "key": t.keys[0] if t.keys else None, "keys": t.keys, "kind": kind, "repo": t.view.short,
                   "name": t.name, "title": textutil.mask(t.title) if t.title else None, "root": t.root, "worktree": t.path,
                   "branch": t.branch, "folderOnly": True, "folder": cdir, "removedAt": iso(now), "backupAt": iso(now),
                   "expiresAt": iso(now + BACKUP_DAYS * 86400), "removed": [FOLDER_ONLY],
                   "restore": "%s %s %s" % (scheduler.py_cmd(), restore_tool(), d)})
    return d


def discard_change(world, change, changes, now, kind, reason=None, dry_run=False, log=None, docs=None, retry=False):
    """버린 change 하나를 지운다(순서: 보관본 → 안전 확인 → 작업 트리 → 로컬 가지 → 원격 가지 → 흔적). → Result.
    작업 트리가 이 change 만의 것이 아니면(가지 이름이 다름 · 다른 change 도 씀) 지우지 않는다 — 다만 가지 이름이 다르고
    change 폴더가 한 번도 커밋되지 않은 폴더면 그 폴더만 보관본으로 옮긴다(주 체크아웃에 남은 옛 change 등).
    retry = 정리 남음을 다시 지워 보는 것(retry_kept · sweep) — 흔적의 버린 때 · 종류 · 까닭은 처음 그대로 둔다."""
    log = log or (lambda *a: None)
    t, early = drop_target(world, change, changes)
    if t is not None and early is not None and early.state == "kept" and not branch_matches(t.branch, t.name):
        cdir = untracked_change_dir(t)
        if cdir:
            if dry_run:
                return Result("plan", "옮길 것: %s(커밋된 적 없음 · 작업 트리 · 가지는 그대로)(dry-run: 하지 않음)" % FOLDER_ONLY,
                              plan=["%s → %s/%s-%s-<시각>/%s" % (tilde(cdir), tilde(discarded_dir()), _safe(t.view.short),
                                                               _safe(t.name), t.name)])
            rows = docs if docs is not None else doc_rows(change["key"], gitlocal.read_change_dir(cdir))
            try:
                backup = move_change_dir(t, cdir, now, kind)
            except OSError as e:
                res = Result("kept", kept_text([("backup", "change 폴더를 옮기지 못함(%s)" % type(e).__name__)]))
                record_drop(change, now, kind, reason, res, rows, retry=retry)
                return res
            res = Result("removed", "%s만 보관본으로 옮김(커밋된 적 없음 · 작업 트리 · 가지 %s 는 그대로) · 보관본 %d일" % (
                FOLDER_ONLY, t.branch or "-", BACKUP_DAYS), backup=backup, removed=[FOLDER_ONLY])
            record_drop(change, now, kind, reason, res, rows, retry=retry)
            log("버림 %s: %s · 보관본 %s" % (change["key"], res.text, tilde(backup)))
            return res
    if t is None or early is not None:
        res = early
        if not dry_run:
            record_drop(change, now, kind, reason, res, docs, retry=retry)
        return res
    if dry_run:
        reasons = world.check(t)
        parts = [PART_WT, PART_BR] + ([PART_REMOTE] if t.view.remote else [])
        text = (kept_text(reasons) if reasons else "지울 것: %s" % " · ".join(parts)) + "(dry-run: 하지 않음)"
        return Result("plan", text, plan=plan_lines(t, reasons))
    rows = docs
    if rows is None:
        cdir = os.path.join(t.path, gitlocal.CHANGES, t.name)
        rows = doc_rows(change["key"], gitlocal.read_change_dir(cdir)) if os.path.isdir(cdir) else []
    try:
        backup = make_backup(t, now, kind)
    except BackupError as e:
        res = Result("kept", kept_text([("backup", "보관본을 만들지 못함: %s" % e)]))
        record_drop(change, now, kind, reason, res, rows, retry=retry)
        return res
    reasons = world.check(t)
    if reasons:
        shutil.rmtree(backup, ignore_errors=True)
        res = Result("kept", kept_text(reasons), why="; ".join(r for _, r in reasons))
        record_drop(change, now, kind, reason, res, rows, retry=retry)
        log("버림 %s: %s" % (change["key"], res.text))
        return res
    try:
        removed, notes = remove(t)
    except RuntimeError as e:
        res = Result("kept", kept_text([("git", str(e))]), backup=backup)
        record_drop(change, now, kind, reason, res, rows, retry=retry)
        log("버림 %s: %s" % (change["key"], res.text))
        return res
    meta = read_meta(backup) or {}
    meta.update(removedAt=iso(now), removed=removed)
    write_meta(backup, meta)
    res = Result("removed", removed_text(removed, notes), backup=backup, removed=removed, notes=notes)
    record_drop(change, now, kind, reason, res, rows, retry=retry)
    log("버림 %s: %s · 보관본 %s" % (change["key"], res.text, tilde(backup)))
    return res


def info_of(res, now):
    """Result → change["cleanup"](카드 · 「정리」 칸)."""
    if res.state == "removed":
        text = CARD_DROPPED
    elif res.state == "none":
        text = None
    else:
        text = res.text
    return {"state": res.state, "text": text, "at": iso(now), "backup": res.backup, "removed": res.removed,
            "why": res.why}


def record_drop(change, now, kind, reason, res, docs, retry=False):
    """dropped.json 에 흔적 — 작업 트리가 사라져도 카드를 30일 「버림」에 남긴다. 지우지 못했어도(정리 남음) 남긴다: 이 흔적이
    버림 결정이고, merge 가 다음 회차들에 단계를 「버림」으로 굳힌다.
    이미 지운 change 를 다시 버리면(카드만 남은 것) 앞 흔적을 그대로 둔다. retry(정리 남음을 다시 지워 봄)면 앞 흔적의
    버린 때 · 종류 · 까닭을 그대로 두고 다시 본 때(tryAt) · 횟수(tries)만 더한다."""
    data = load_json(dropped_file(), {}) or {}
    prev = (data.get("items") or {}).get(change["key"])
    if prev and prev.get("state") == "removed" and res.state == "none":
        change["stage"] = DROP
        change["cleanup"] = {"state": "removed", "text": _card_text(CARD_DROPPED, prev.get("backup")), "at": prev.get("at"),
                             "backup": prev.get("backup"), "removed": prev.get("removed") or [], "why": None}
        res.text = "이미 지움"
        return
    info = info_of(res, now)
    change["cleanup"] = info if info["text"] else None
    if res.state == "removed":
        w = dict(change.get("where") or {})
        w.update(worktree=None, dirty=None, dirtyAll=None, ahead=None)
        change["where"] = w
    change["stage"] = DROP
    data.setdefault("version", 1)
    items = data.setdefault("items", {})
    card = {k: v for k, v in change.items() if k not in ("cleanup",)}
    item = {
        "key": change["key"], "title": change.get("title"), "repoShort": change.get("repoShort"), "name": change.get("name"),
        "kind": kind, "at": iso(now), "reason": textutil.reason_line(reason) if reason else None,
        "state": res.state, "text": res.text, "why": res.why, "backup": res.backup, "removed": res.removed,
        "worktree": (change.get("where") or {}).get("worktree") if res.state != "removed" else None,
        "card": card, "docs": docs or [], "tryAt": iso(now),
    }
    if retry and prev and prev.get("state") == "kept":
        item.update(kind=prev.get("kind") or kind, at=prev.get("at") or item["at"], reason=prev.get("reason"),
                    tries=(prev.get("tries") or 0) + 1)
        if not docs and prev.get("docs"):
            item["docs"] = prev["docs"]
    items[change["key"]] = item
    save_json(dropped_file(), data)


def after_drop(proc, key, kind, reason=None):
    """events 의 drop · proposal 거절이 성공한 뒤 부른다. → 결과 글 뒤에 붙일 「 · …」."""
    c = proc.changes.get(key)
    if c is None:
        return ""
    prev = ((load_json(dropped_file(), {}) or {}).get("items") or {}).get(key) or {}
    retry = prev.get("state") == "kept"   # 정리 남음을 한 번 더 버림 — 곧바로 다시 지워 보되 처음 버린 때 · 종류 · 까닭은 그대로
    try:
        world = World(proc.repo_list)
        res = discard_change(world, c, proc.change_list, proc.now, kind, reason=reason, dry_run=proc.dry_run, log=proc.log,
                             retry=retry)
    except Exception as e:   # 지우기가 고장 나도 버림 자체는 그대로 — 흔적을 남겨 단계를 굳히고, 정리는 다음 회차들이 다시 본다
        proc.log("버림 %s 지우기 처리 오류: %r" % (key, e))
        why = "처리 오류 %s" % type(e).__name__
        res = Result("kept", "%s(%s)" % (KEPT_WORD, why), why=why)
        if not proc.dry_run:
            try:
                record_drop(c, proc.now, kind, reason, res, None, retry=retry)
            except Exception as e2:
                proc.log("버림 %s 흔적 남기기 오류: %r" % (key, e2))
        return " · " + res.text
    if res.plan:
        proc.out("  지우기(v1.8.1):\n" + "\n".join("    - " + x for x in res.plan))
    return " · " + res.text


# ---- 회차 앞 · 뒤 ------------------------------------------------------------------------------------

def _card_text(base, backup):
    return base if (backup and os.path.isdir(backup)) else base.split(" · 보관본")[0] + CARD_GONE


def _sort(changes):
    changes.sort(key=lambda c: (STAGE_ORDER.get(c["stage"], 99), -(to_epoch(c.get("updatedAt")) or 0), c["key"]))


def _reopened(c):
    """정리 남음(kept) change 를 되살린 신호 — 사람이 PR 을 다시 엶(GitHub). 남은 작업 트리가 바뀐 것은 신호가 아니다(2026-12-19:
    버린 줄 모르는 구현 에이전트 · 서버가 계속 커밋 · 파일을 바꿔 「구현 중」으로 되돌렸다). 되살리기 도구는 흔적을 restored 로 바꾼다."""
    return ((c.get("pr") or {}).get("state") or "").upper() == "OPEN"


def merge(changes, docs_by_key, now):
    """회차 앞(collect 바로 뒤): dropped.json 흔적으로 버린 change 를 「버림」에 30일 남기고(작업 트리가 사라졌으면 카드를 만듦),
    cleanup.json 으로 「종료」 카드에 「작업 트리 정리됨」을 붙인다. 되살린 것 · 다시 일한 것 · 종료된 것은 건드리지 않는다.
    (2026-12-19) 정리 남음(kept — 작업 트리를 지우지 못한 버림)은 남은 작업 트리가 바뀌어도 「버림」으로 굳힌다 — 풀리는 것은
    되살리기 도구(restored) · 다시 연 PR 뿐. 지운 버림(removed · none)은 예전대로 10분 넘어 다시 일하면 되살린 것으로 본다."""
    data = load_json(dropped_file(), {}) or {}
    items = data.get("items") or {}
    cutoff = now - config.KEEP_DAYS * 86400
    by_key = {c["key"]: c for c in changes}
    dirty = False
    for key in list(items):
        it = items[key]
        at = to_epoch(it.get("at")) or 0
        state = it.get("state")
        if at < cutoff and not (state == "kept" and it.get("worktree") and os.path.isdir(it["worktree"])):
            del items[key]   # (정리 남음은 작업 트리가 남아 있는 동안 30일이 지나도 둔다 — 지우면 다시 「구현 중」으로 돌아감)
            dirty = True
            continue
        if state == "restored":
            continue
        text = _card_text(CARD_DROPPED, it.get("backup")) if state == "removed" else (
            kept_card_text(it.get("text")) if state == "kept" else None)
        info = {"state": state, "text": text, "at": it.get("at"), "backup": it.get("backup"),
                "removed": it.get("removed") or [], "why": it.get("why")} if text else None
        c = by_key.get(key)
        if c is None:
            # 작업 트리가 사라져 수집에 안 나옴: 지운 것은 흔적 카드로. 정리 남음인데 안 나오면(누가 작업 트리를 손으로 지움 ·
            # change 폴더가 사라짐) 그래도 버림 카드로 — 작업 트리가 남아 있으면 정리 남음 표시도 그대로
            if state not in ("removed", "kept") or not it.get("card"):
                continue
            card = dict(it["card"])
            card["stage"] = DROP
            wt = (card.get("where") or {}).get("worktree")
            if state == "removed" or not (wt and os.path.isdir(wt)):
                card["where"] = dict(card.get("where") or {}, worktree=None, dirty=None, dirtyAll=None, ahead=None)
                if state == "kept":
                    info = None
            card["cleanup"] = info
            card.setdefault("hold", None)
            card.setdefault("action", None)
            card["sources"] = ["dropped"]
            changes.append(card)
            by_key[key] = card
            docs_by_key[key] = it.get("docs") or []
            continue
        if c.get("stage") in (END, "스펙 반영 대기"):
            continue
        if state == "kept":
            if _reopened(c):
                continue   # PR 을 다시 엶 — 되살림
        elif (to_epoch(c.get("updatedAt")) or 0) > at + REVIVE_SEC and c.get("stage") != DROP:
            continue   # 지운 뒤 다시 나타나 일함(PR 다시 열기 · 작업 트리를 새로 만듦)
        c["stage"] = DROP
        c["cleanup"] = info
    cl = load_json(cleanup_file(), {}) or {}
    for rec in (cl.get("removed") or {}).values():
        if (to_epoch(rec.get("at")) or 0) < cutoff:
            continue
        for k in rec.get("keys") or []:
            c = by_key.get(k)
            if c is not None and c.get("stage") == END and not c.get("cleanup"):
                c["cleanup"] = {"state": "pruned", "text": _card_text(CARD_DONE, rec.get("backup")), "at": rec.get("at"),
                                "backup": rec.get("backup"), "removed": rec.get("removed") or [], "why": None}
    for c in changes:
        c.setdefault("cleanup", None)
    if dirty:
        data["items"] = items
        save_json(dropped_file(), data)
    _sort(changes)
    return changes


# ---- 끝난 작업 트리 — 저장소마다 최근 N개만 -----------------------------------------------------------------

def done_time(c, act=None):
    pr = c.get("pr") or {}
    t = to_epoch(pr.get("mergedAt")) if pr.get("state") == "MERGED" else None
    return t or (act or {}).get("at") or to_epoch(c.get("updatedAt")) or to_epoch(c.get("archivedAt")) or 0


def plan_done(world, changes, now, keep=None, actions=None, pins=None):
    """→ {short: {"keep": n, "items": [{"target", "time", "keys", "status": keep|delete, "why"}], "excluded": […]}}.
    대상 = 지금 가지가 「종료」 change 이름과 맞는 작업 트리, 또는 끝난 Accept 가 병합한 가지의 작업 트리.
    다른(진행 중) change 가 쓰는 것 · 진행 중인 Accept · 되살려 고정한 것 · 잠긴 것 · keep 목록은 뺀다(개수에도 안 셈)."""
    acts = actions if actions is not None else (load_json(config.actions_file(), {}) or {}).get("actions", {})
    pins = pins if pins is not None else (load_json(cleanup_file(), {}) or {}).get("pins", {})
    pin_keys = set(fkey(p) for p in pins)
    out = {}
    for short, view in world.views.items():
        n_keep = keep_setting(short) if keep is None else (keep.get(short, KEEP_DONE) if isinstance(keep, dict) else keep)
        done = [c for c in changes if c.get("repoShort", c["key"].split("/")[0]) == short and c.get("stage") == END]
        act_done, act_live = {}, set()
        for k, a in acts.items():
            if a.get("short") != short or not a.get("branch"):
                continue
            if a.get("step") == "done":
                act_done[a["branch"]] = (k, a)
            elif a.get("step") not in ("stopped",):
                act_live.add(a["branch"])
        by_key = {c["key"]: c for c in changes}
        items, excluded = [], []
        for cl in view.clones:
            for wt in cl["worktrees"]:
                br = wt.get("branch")
                if not br or wt.get("detached"):
                    continue
                keys, times, named = [], [], None
                for c in done:
                    if branch_matches(br, c["name"]):
                        keys.append(c["key"])
                        times.append(done_time(c))
                        named = named or c["name"]
                if br in act_done:   # 이 회차에 Accept 가 끝난 것(카드는 다음 회차에 「종료」) · 이름이 다른 PR 가지
                    k, a = act_done[br]
                    c = by_key.get(k)
                    if k not in keys and (c is None or c.get("stage") != DROP):
                        keys.append(k)
                        times.append(done_time(c, a) if c and c.get("stage") == END else (a.get("at") or 0))
                if not keys:
                    continue
                name = named or keys[0].split("/", 1)[1]
                t = Target(view, cl, wt, keys, name, title=(by_key.get(keys[0]) or {}).get("title"),
                           remote_ok=bool(named))
                why = None
                others = _other_users(changes, set(keys), wt["path"], br)
                if others:
                    why = "다른 change 가 씀(%s)" % ", ".join(others[:2])
                elif br in act_live:
                    why = "진행 중인 Accept"
                elif fkey(wt["path"]) in pin_keys or fkey(real(wt["path"])) in pin_keys:
                    why = "되살려 고정함"
                elif wt.get("locked"):
                    why = "잠긴 작업 트리"
                elif world.rules.kept(wt["path"], real(wt["path"])):
                    why = "worktree-cleanup keep 목록"
                elif br in view.default_branches(world.rules):
                    why = "기본 가지(%s)" % br
                if why:
                    excluded.append({"target": t, "why": why})
                    continue
                items.append({"target": t, "time": max(times) if times else 0, "keys": keys, "status": "keep", "why": None})
        items.sort(key=lambda x: (-x["time"], x["target"].path))
        for i, it in enumerate(items):
            if i >= n_keep:
                it["status"] = "delete"
        out[short] = {"keep": n_keep, "items": items, "excluded": excluded}
    return out


def prune_done(world, changes, now, log=None, keep=None, dry_run=False, actions=None):
    """저장소마다 끝난 작업 트리를 최근 N개만 남긴다(오래된 것부터 지움 · 미룬 것은 다음 회차에). → plan_done 결과
    (지울 것마다 status 가 removed · deferred · failed 로, dry-run 이면 delete/defer 로)."""
    log = log or (lambda *a: None)
    plan = plan_done(world, changes, now, keep=keep, actions=actions)
    cl = load_json(cleanup_file(), {}) or {}
    cl.setdefault("version", 1)
    defers = cl.setdefault("defers", {})
    removed_recs = cl.setdefault("removed", {})
    seen_defer = set()
    dirty = False
    for short, p in plan.items():
        dels = [it for it in p["items"] if it["status"] == "delete"]
        # 지울 것이 모두 앞서 미룬 것이고 다시 본 지 얼마 안 됐으면 이번 회차는 둘러보지 않는다(lsof · 링크 찾기가 몇 초 걸림)
        quiet = not dry_run and dels and all(
            it["target"].path in defers and now - (to_epoch(defers[it["target"].path].get("at")) or 0) < DEFER_RECHECK_SEC
            for it in dels)
        for it in sorted(dels, key=lambda x: (x["time"], x["target"].path)):
            t = it["target"]
            if quiet:
                it["status"], it["why"] = "deferred", defers[t.path].get("why")
                seen_defer.add(t.path)
                continue
            # 미루는 까닭은 DEFER_CODES(쓰는 중 · 빌려 줌 · 안에 든 것 · 주 체크아웃). 잠김 · keep · 기본 가지는 plan_done 이 이미
            # 대상에서 뺐고, 그래도 다른 까닭(얕은 경로 등)이 걸리면 지우지 않고 미룬다.
            reasons = world.check(t)
            if reasons:
                it["status"], it["why"] = ("defer" if dry_run else "deferred"), "; ".join(r for _, r in reasons[:2])
                if dry_run:
                    continue
                seen_defer.add(t.path)
                d = defers.get(t.path) or {"n": 0, "since": iso(now)}
                d["n"] += 1
                d["why"], d["keys"], d["at"] = it["why"], t.keys, iso(now)
                defers[t.path] = d
                dirty = True
                if d["n"] == DEFER_WARN + 1 or (d["n"] > DEFER_WARN and d["n"] % 288 == 0):   # 넘은 첫 번 · 그 뒤 하루에 한 번쯤
                    log("경고: 끝난 작업 트리 정리를 %d번 미룸 — %s (%s · %s)" % (d["n"], tilde(t.path), ", ".join(t.keys), it["why"]))
                continue
            if dry_run:
                continue
            try:
                backup = make_backup(t, now, "done")
            except BackupError as e:
                it["status"], it["why"] = "failed", "보관본을 만들지 못함: %s" % e
                log("끝난 작업 트리 정리 실패: %s — %s" % (tilde(t.path), it["why"]))
                continue
            try:
                removed, notes = remove(t)
            except RuntimeError as e:
                it["status"], it["why"] = "failed", str(e)
                log("끝난 작업 트리 정리 실패: %s — %s · 보관본 %s" % (tilde(t.path), e, tilde(backup)))
                continue
            meta = read_meta(backup) or {}
            meta.update(removedAt=iso(now), removed=removed)
            write_meta(backup, meta)
            it["status"], it["why"] = "removed", removed_text(removed, notes)
            removed_recs["%s@%s" % (t.path, iso(now))] = {"path": t.path, "branch": t.branch, "keys": t.keys, "at": iso(now),
                                                          "backup": backup, "removed": removed, "notes": notes,
                                                          "repo": short}
            defers.pop(t.path, None)
            dirty = True
            log("끝난 작업 트리 정리: %s (%s) · %s · 보관본 %s" % (tilde(t.path), ", ".join(t.keys), it["why"], tilde(backup)))
    if not dry_run:
        for pth in list(defers):
            if pth not in seen_defer:
                del defers[pth]
                dirty = True
        cutoff = now - config.KEEP_DAYS * 86400
        for k in list(removed_recs):
            if (to_epoch(removed_recs[k].get("at")) or 0) < cutoff:
                del removed_recs[k]
                dirty = True
        pins = cl.setdefault("pins", {})
        for pth in list(pins):
            if not os.path.isdir(pth):
                del pins[pth]
                dirty = True
        if dirty:
            save_json(cleanup_file(), cl)
    return plan


def annotate_done(changes, plan, now):
    """이 회차에 지운 끝난 작업 트리 → 그 「종료」 카드에 「작업 트리 정리됨」."""
    by_key = {c["key"]: c for c in changes}
    for p in plan.values():
        for it in p["items"]:
            if it["status"] != "removed":
                continue
            for k in it["keys"]:
                c = by_key.get(k)
                if c is not None and c.get("stage") == END:
                    c["cleanup"] = {"state": "pruned", "text": CARD_DONE, "at": iso(now), "backup": None,
                                    "removed": [], "why": None}


def _note_try(key, now, reasons, change, log):
    """정리 남음을 다시 보았는데 아직 걸림 — 흔적의 까닭 · 다시 본 때 · 횟수만 고친다(보관본은 만들지 않음). → 횟수."""
    data = load_json(dropped_file(), {}) or {}
    it = (data.get("items") or {}).get(key)
    if not it:
        return 0
    it["tries"] = (it.get("tries") or 0) + 1
    it["tryAt"] = iso(now)
    it["text"], it["why"] = kept_text(reasons), "; ".join(r for _, r in reasons)
    save_json(dropped_file(), data)
    change["cleanup"] = {"state": "kept", "text": it["text"], "at": it.get("at"), "backup": None, "removed": [], "why": it["why"]}
    _warn_tries(it, key, log)
    return it["tries"]


def _warn_tries(it, key, log):
    n = it.get("tries") or 0
    if n == DEFER_WARN + 1 or (n > DEFER_WARN and n % 288 == 0):   # 넘은 첫 번 · 그 뒤 하루에 한 번쯤
        log("경고: 버림 정리를 %d번 미룸 — %s (%s · %s)" % (n, tilde(it.get("worktree") or "?"), key, it.get("why") or it.get("text")))


def retry_kept(world, changes, now, log=None):
    """(2026-12-19) 회차 뒤: 정리 남음(kept) 버림을 다시 지워 본다 — 이번 회차에 「버림」인 것만(되살린 것 · PR 을 다시 연 것은 뺌),
    다시 본 지 DEFER_RECHECK_SEC 안이면 건너뜀. 안전 확인에 아직 걸리면 흔적의 까닭 · 횟수만 고치고, 풀렸으면 처음 버림과 같은 길
    (보관본 14일 → 작업 트리 → 가지 → 원격 가지 → 흔적)으로 지운다. 버린 때 · 종류 · 까닭은 처음 그대로. → 지운 key 목록."""
    log = log or (lambda *a: None)
    items = (load_json(dropped_file(), {}) or {}).get("items") or {}
    by_key = {c["key"]: c for c in changes}
    removed = []
    for key in sorted(items):
        it = items[key]
        if it.get("state") != "kept":
            continue
        c = by_key.get(key)
        if c is None or c.get("stage") != DROP or not (c.get("where") or {}).get("worktree"):
            continue
        if now - (to_epoch(it.get("tryAt") or it.get("at")) or 0) < DEFER_RECHECK_SEC:
            continue
        t, early = drop_target(world, c, changes)
        if early is None:
            reasons = world.check(t)
            if reasons:
                _note_try(key, now, reasons, c, log)
                continue
        res = discard_change(world, c, changes, now, it.get("kind") or "drop", retry=True)
        if res.state == "kept":   # 가지 이름이 다름 · 다른 change 가 씀 같은 걸림 — 횟수만(로그는 경고 때만)
            _warn_tries((load_json(dropped_file(), {}) or {}).get("items", {}).get(key) or {}, key, log)
            continue
        log("버림 정리(다시) %s: %s%s" % (key, res.text, (" · 보관본 %s" % tilde(res.backup)) if res.backup else ""))
        if res.state == "removed":
            removed.append(key)
    return removed


def cycle(repos, changes, now, log=None, keep=None):
    """회차 뒤(받은 사건 처리 다음): 14일 넘은 보관본 지우기 → 정리 남음 버림 다시 지워 보기 → 끝난 작업 트리 정리.
    고장 나도 회차는 잇는다."""
    log = log or (lambda *a: None)
    try:
        expire_backups(now, log)
    except Exception as e:
        log("보관본 정리 오류: %r" % (e,))
    try:
        world = World(repos)
        try:
            if retry_kept(world, changes, now, log):
                world = World(repos)   # 방금 지운 작업 트리가 목록에서 빠지게
        except Exception as e:
            log("버림 정리 다시 보기 오류: %r" % (e,))
        plan = prune_done(world, changes, now, log=log, keep=keep)
        annotate_done(changes, plan, now)
        return plan
    except Exception as e:
        log("끝난 작업 트리 정리 오류: %r" % (e,))
        return None


# ---- 도구(tools/sweep-dropped.py · tools/restore-dropped.py)가 쓰는 것 -------------------------------------

class collector_lock:
    """수집기 회차 잠금(config.LOCK_FILE)을 잡는다 — 도구가 지우거나 되살리는 동안 회차가 같은 작업 트리를 만지지 않게."""

    def __init__(self, wait=300):
        self.wait = wait

    def __enter__(self):
        from . import filelock
        config.ensure_dirs()
        self.f = filelock.open_lock(config.LOCK_FILE)
        end = time.time() + self.wait
        while True:
            try:
                filelock.lock(self.f, blocking=False)
                return self
            except OSError:
                if time.time() > end:
                    self.f.close()
                    raise RuntimeError("수집기 회차가 끝나지 않음(잠금 %d초 기다림)" % self.wait)
                time.sleep(1)

    def __exit__(self, *a):
        from . import filelock
        filelock.unlock(self.f)
        self.f.close()


def sweep(repos, changes, now, apply=False, out=print, sizes=True, log=None):
    """이미 「버림」인 change 가운데 작업 트리가 남은 것 — 목록(key · 작업 트리 · 크기 · 안전 확인), apply 면 같은 길로 지운다.
    → 목록 [{key, worktree, size, verdict, ok, result}]."""
    world = World(repos)
    rows = []
    for c in changes:
        if c.get("stage") != DROP or not (c.get("where") or {}).get("worktree"):
            continue
        t, early = drop_target(world, c, changes)
        if early is not None:
            verdict, ok = early.text, False
        else:
            reasons = world.check(t)
            verdict, ok = (kept_text(reasons) if reasons else "지울 수 있음"), not reasons
        path = c["where"]["worktree"]
        rows.append({"key": c["key"], "worktree": path, "size": du(path) if sizes and os.path.isdir(path) else None,
                     "verdict": verdict, "ok": ok, "result": None, "change": c})
    out("버림 change 의 작업 트리 %d곳%s" % (len(rows), "" if apply else " (목록만 — 지우려면 --apply)"))
    for r in rows:
        out("- %s · %s · %s · %s" % (r["key"], tilde(r["worktree"]), human(r["size"]) if sizes else "-", r["verdict"]))
    if apply:
        for r in rows:
            if not r["ok"]:
                continue
            res = discard_change(world, r["change"], changes, now, "sweep", log=log, retry=True)
            r["result"] = res.text
            out("  %s → %s%s" % (r["key"], res.text, (" · 보관본 " + tilde(res.backup)) if res.backup else ""))
    for r in rows:
        r.pop("change", None)
    return rows


def done_report(repos, changes, now, apply=False, out=print, sizes=True, keep=None, log=None):
    """끝난 작업 트리 — 저장소마다 끝난 작업 트리 수 · 지울 것 · 미룰 것 · 크기. apply 면 회차와 같은 길로 정리."""
    world = World(repos)
    plan = prune_done(world, changes, now, log=log or out, keep=keep, dry_run=not apply)
    for short, p in plan.items():
        items = p["items"]
        if not items and not p["excluded"]:
            continue
        dels = [i for i in items if i["status"] in ("delete", "removed", "failed")]
        defs = [i for i in items if i["status"] in ("defer", "deferred")]
        size = {}
        if sizes:
            for i in items + p["excluded"]:
                pth = i["target"].path
                size[pth] = du(pth) if os.path.isdir(pth) else None
        total = lambda xs: human(sum(size.get(i["target"].path) or 0 for i in xs)) if sizes else "-"   # noqa: E731
        out("%s: 끝난 작업 트리 %d곳(남길 수 %d) · 지울 것 %d(%s) · 미룰 것 %d(%s) · 뺀 것 %d" % (
            short, len(items), p["keep"], len(dels), total(dels), len(defs), total(defs), len(p["excluded"])))
        word = {"keep": "남김", "delete": "지울 것", "defer": "미룰 것", "removed": "지움", "deferred": "미룸", "failed": "실패"}
        for i in items:
            t = i["target"]
            out("  - %s · %s · %s · %s · %s%s" % (word.get(i["status"], i["status"]), tilde(t.path), t.branch,
                                                ", ".join(t.keys), iso(i["time"]) if i["time"] else "?",
                                                (" · %s" % human(size.get(t.path))) if sizes else "")
                + ((" — " + i["why"]) if i.get("why") else ""))
        for i in p["excluded"]:
            t = i["target"]
            out("  - 뺌 · %s · %s · %s — %s" % (tilde(t.path), t.branch, ", ".join(t.keys), i["why"]))
    return plan


def find_backups():
    """→ [(폴더, meta)] (오래된 것부터)."""
    root = discarded_dir()
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for n in names:
        d = os.path.join(root, n)
        m = read_meta(d) if os.path.isdir(d) else None
        if m:
            out.append((d, m))
    return out


def resolve_backup(arg):
    if arg and os.path.isdir(arg) and read_meta(arg):
        return os.path.abspath(arg)
    cands = [(d, m) for d, m in find_backups() if arg == m.get("key") or arg in (m.get("keys") or [])]
    if not cands:
        return None
    return max(cands, key=lambda x: (x[1].get("backupAt") or "", x[0]))[0]


def list_backups(now, out=print):
    items = find_backups()
    out("보관본 %d개 — %s" % (len(items), tilde(discarded_dir())))
    for d, m in items:
        left = (to_epoch(m.get("expiresAt")) or now) - now
        out("- %s · %s · 가지 %s · %s · %s 뒤 자동 지움 · %s" % (
            os.path.basename(d), ", ".join(m.get("keys") or [m.get("key") or "?"]), m.get("branch"),
            {"drop": "버림", "reject": "proposal 거절", "sweep": "버림(한꺼번에)", "done": "끝난 작업 트리"}.get(m.get("kind"), m.get("kind")),
            ("%.1f일" % (left / 86400)) if left > 0 else "곧", human(du(d))))
    return items


def _safe_member(base, m):
    name = m.name
    if not name or os.path.isabs(name) or ".." in name.split("/"):
        return "경로가 바깥을 가리킴"
    if m.islnk():
        return "하드 링크"
    if not (m.isfile() or m.issym()):
        return "파일 · 링크가 아님"
    target = os.path.join(base, name)
    parent = real(os.path.dirname(target))
    if not under(parent, real(base)):
        return "윗 폴더가 바깥으로 이어짐"
    if os.path.lexists(target):
        return "이미 있음"
    return None


def restore_kept(key, now, out=print, dry_run=False):
    """(2026-12-19) 정리 남음(아직 지우지 못한 버림) — 보관본이 없고 작업 트리 · 가지가 그대로이므로 버림 흔적만 푼다(restored)
    · 그 작업 트리는 끝난 작업 트리 정리에서 뺀다(pins). 정리 남음 흔적이 아니면 거짓."""
    data = load_json(dropped_file(), {}) or {}
    it = (data.get("items") or {}).get(key)
    if not it or it.get("state") != "kept":
        return False
    wt = it.get("worktree")
    out("되살리기: %s — 정리 남음(작업 트리 %s · 가지는 그대로) · 버림 흔적만 풀기" % (key, tilde(wt) if wt else "없음"))
    if dry_run:
        out("(dry-run — 하지 않음)")
        return True
    it["state"], it["restoredAt"] = "restored", iso(now)
    save_json(dropped_file(), data)
    if wt and os.path.isdir(wt):
        cl = load_json(cleanup_file(), {}) or {}
        cl.setdefault("version", 1)
        cl.setdefault("pins", {})[wt] = iso(now)
        save_json(cleanup_file(), cl)
    out("되살림: %s — 다음 회차부터 단계는 작업 트리 · PR 에서 다시 읽음" % key)
    return True


def restore(arg, now=None, out=print, dry_run=False):
    """보관본 → 가지(bundle) → git worktree add → 패치 · 추적 안 된 파일. 원격 가지는 되살리지 않는다. → 종료 코드."""
    now = now or time.time()
    d = resolve_backup(arg)
    if not d:
        if restore_kept(arg, now, out, dry_run):
            return 0
        out("보관본을 찾지 못함: %s (--list 로 목록)" % arg)
        return 2
    m = read_meta(d)
    if m.get("folderOnly"):
        src, dst = os.path.join(d, m.get("name") or ""), m.get("folder")
        if not (m.get("name") and dst and os.path.isdir(src)):
            out("meta.json 에 change 폴더가 없음: %s" % d)
            return 3
        if os.path.exists(dst):
            out("change 폴더 자리가 이미 있음: %s" % dst)
            return 3
        if not os.path.isdir(os.path.dirname(dst)):
            out("작업 트리가 없음: %s" % os.path.dirname(dst))
            return 3
        out("되살리기: %s → %s (change 폴더만)" % (os.path.basename(d), tilde(dst)))
        if dry_run:
            out("(dry-run — 하지 않음)")
            return 0
        shutil.move(src, dst)
        out("되살림 — 보관본 %s 는 지움" % tilde(d))
        shutil.rmtree(d, ignore_errors=True)
        return 0
    root, path, br, head = m.get("root"), m.get("worktree"), m.get("branch"), m.get("head")
    if not (root and path and br and head):
        out("meta.json 에 저장소 · 작업 트리 · 가지 · HEAD 가 없음: %s" % d)
        return 3
    if not os.path.isdir(root):
        out("저장소가 없음: %s" % root)
        return 3
    if os.path.exists(path) and (not os.path.isdir(path) or os.listdir(path)):
        out("작업 트리 자리가 비어 있지 않음: %s" % path)
        return 3
    cur = rev(root, "refs/heads/" + br)
    if cur and cur != head:
        out("가지 %s 가 이미 있고 다른 커밋(%s)을 가리킴 — 그대로 둠" % (br, cur[:7]))
        return 3
    steps = []
    if not cur:
        if m.get("bundle"):
            steps.append(("bundle", "git -C %s fetch %s refs/heads/%s:refs/heads/%s" % (tilde(root), tilde(os.path.join(d, m["bundle"])), br, br)))
        else:
            steps.append(("branch", "git -C %s branch %s %s" % (tilde(root), br, head[:12])))
    steps.append(("add", "git -C %s worktree add %s %s" % (tilde(root), tilde(path), br)))
    if m.get("patch"):
        steps.append(("patch", "git -C %s apply --binary changes.patch" % tilde(path)))
    if os.path.isfile(os.path.join(d, "untracked.tar.gz")):
        steps.append(("tar", "추적 안 된 파일 %d개 풀기" % (m.get("untracked") or 0)))
    out("되살리기: %s → %s (가지 %s)" % (os.path.basename(d), tilde(path), br))
    for _, s in steps:
        out("  - " + s)
    if dry_run:
        out("(dry-run — 하지 않음)")
        return 0
    notes = []
    for kind, _ in steps:
        if kind == "bundle":
            b = os.path.join(d, m["bundle"])
            rc, _, err = git(root, "bundle", "verify", b, timeout=300)
            if rc != 0:
                out("bundle 확인 실패: %s" % _last(err))
                return 4
            rc, _, err = git(root, "fetch", "-q", b, "refs/heads/%s:refs/heads/%s" % (br, br), timeout=600)
            if rc != 0:
                out("가지 되살리기 실패: %s" % _last(err))
                return 4
        elif kind == "branch":
            rc, _, err = git(root, "branch", br, head, timeout=60)
            if rc != 0:
                out("가지 되살리기 실패: %s" % _last(err))
                return 4
        elif kind == "add":
            if os.path.isdir(path):
                os.rmdir(path)
            rc, _, err = git(root, "worktree", "add", path, br, timeout=900)
            if rc != 0:
                out("작업 트리 만들기 실패: %s" % _last(err))
                return 4
        elif kind == "patch":
            rc, _, err = git(path, "apply", "--binary", "--whitespace=nowarn", os.path.join(d, "changes.patch"), timeout=600)
            if rc != 0:
                notes.append("패치를 되돌리지 못함(%s) — %s 를 손으로" % (_last(err, 80), tilde(os.path.join(d, "changes.patch"))))
        elif kind == "tar":
            skipped = []
            with tarfile.open(os.path.join(d, "untracked.tar.gz"), "r:gz") as tf:
                for mem in tf.getmembers():
                    why = _safe_member(path, mem)
                    if why:
                        skipped.append("%s(%s)" % (mem.name, why))
                        continue
                    tf.extract(mem, path, set_attrs=mem.isfile())
            if skipped:
                notes.append("풀지 않은 파일 %d개: %s" % (len(skipped), ", ".join(skipped[:3])))
    # 흔적: 버림 카드는 다시 작업 트리에서 읽고, 끝난 작업 트리 정리는 이 경로를 건드리지 않게 고정
    data = load_json(dropped_file(), {}) or {}
    for k in m.get("keys") or []:
        it = (data.get("items") or {}).get(k)
        if it:
            it["state"], it["restoredAt"] = "restored", iso(now)
    if data.get("items"):
        save_json(dropped_file(), data)
    cl = load_json(cleanup_file(), {}) or {}
    cl.setdefault("version", 1)
    cl.setdefault("pins", {})[path] = iso(now)
    save_json(cleanup_file(), cl)
    out("되살림: %s (가지 %s · HEAD %s)" % (tilde(path), br, head[:7]))
    for n in notes:
        out("  주의: " + n)
    if m.get("removed") and PART_REMOTE in m["removed"]:
        out("  원격 가지는 되살리지 않음 — 필요하면: git -C %s push -u origin %s" % (tilde(path), br))
    return 0
