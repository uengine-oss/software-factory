#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""vidstore — 영상 도구가 만든 로컬 미디어를 구글 드라이브(rclone)에 올리고, 확인된 것만 로컬에서 지운다.

명령
  scan  [--older N] [--json] [--files] [--all]      읽기만. 단위 · 미디어 크기 · 대상 여부 · 건너뛴 까닭.
  clean [--older N] [--dry-run] [--limit-units N] [--unit 이름 ...]
                                                    올림 → rclone check(크기·MD5) → 다시 MD5 대조 → 확인된 것만 지움.
  pull  <단위 이름 | 폴더 경로> [--only 하위폴더]     drive.json 대로 되돌려 받음(이미 있는 파일은 덮지 않음).
  where <단위 이름 | 폴더 경로> [--json]              드라이브 폴더 주소.

규칙은 ../SKILL.md 와 config.json. 표준 라이브러리 + rclone + git 만 쓴다(Python 3.9).
config.json 은 사람마다 만든다: config.example.json 을 복사해 remote · roots 의 <…> 자리표시를 채운다
(--config 또는 VIDSTORE_CONFIG 로 다른 위치를 가리켜도 된다). 자리표시가 남아 있으면 실행하지 않는다.
"""
from __future__ import annotations

import argparse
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
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import re
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "config.json")
EXAMPLE_CONFIG = os.path.join(HERE, "config.example.json")
DRIVE_JSON = "drive.json"
TOOL_ID = "video-cleanup"
DAY = 86400.0

EXIT_OK, EXIT_ERR, EXIT_USAGE, EXIT_LOCKED, EXIT_PARTIAL = 0, 1, 2, 3, 4

REASON_KO = {
    "recent": "최근 바뀜",
    "git": "git 이 추적",
    "git-unknown": "git 상태 모름",
    "none": "미디어 없음",
    "excluded": "화면 기록 등만 있음",
    "collision": "이름 겹침",
    "moved": "drive.json 원격 경로가 다름",
    "drive-json": "drive.json 을 읽을 수 없음",
    "error": "폴더를 다 읽지 못함",
    "screen-recording": "화면 기록",
    "symlink": "링크",
    "odd-name": "줄바꿈이 든 이름",
}


# ---------------------------------------------------------------- 작은 도구

def nfc(s):
    return unicodedata.normalize("NFC", s)


def fkey(s):
    """경로 비교 키. macOS 파일 이름은 NFD 일 수 있고 APFS 는 대소문자를 가리지 않는다."""
    return nfc(s).casefold()


def under(path, base):
    """path 가 base 와 같거나 그 아래인가(정규화 · 대소문자 무시)."""
    p, b = fkey(path), fkey(base)
    if p == b:
        return True
    b = b.rstrip(os.sep)
    return p.startswith(b + os.sep)


def human(n):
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


def die(msg, code=EXIT_ERR):
    sys.stderr.write("vidstore: %s\n" % msg)
    sys.exit(code)


# ---------------------------------------------------------------- 설정

class Root(object):
    def __init__(self, path, prefix):
        self.path = path
        self.prefix = prefix


PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9_]*>")


def placeholders(raw):
    """설정 안에 남은 <YOUR_…> 같은 자리표시 목록."""
    return sorted(set(PLACEHOLDER.findall(json.dumps(raw, ensure_ascii=False))))


class Config(object):
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        left = placeholders(raw)
        if left:
            raise ValueError("자리표시를 채우지 않았습니다: %s — config.example.json 을 config.json 으로 복사해 "
                             "자기 원격 이름 · 찾는 곳으로 바꾼 뒤 다시 실행하세요" % ", ".join(left))
        self.path = path
        self.raw = raw
        self.remote = raw["remote"]
        self.top = raw.get("top_folder", "영상 원본")
        self.roots = []
        seen = set()
        for r in raw["roots"]:
            if isinstance(r, str):
                r = {"path": r, "prefix": os.path.basename(r.rstrip("/"))}
            p = os.path.realpath(os.path.expanduser(r["path"]))
            if p in seen:
                continue
            seen.add(p)
            self.roots.append(Root(p, nfc(r.get("prefix", ""))))
        self.root_paths = set(r.path for r in self.roots)
        self.never = [os.path.realpath(os.path.expanduser(p)) for p in raw.get("never", [])]
        self.never_prefixes = [nfc(x) for x in raw.get("never_name_prefixes", ["화면 기록", "Screen Recording"])]
        self.skip_dirs = list(raw.get("skip_dirs", ["node_modules", ".git", ".venv", "venv", "__pycache__", "dist"]))
        self.skip_hidden = bool(raw.get("skip_hidden_dirs", True))
        self.markers = set(raw.get("markers", ["sections.json", "cut.json", "narration.json", "youtube.json"]))
        cm = raw.get("chapter_marker", {"file": "build.py", "dir": "scripts"})
        self.chapter_file = cm["file"]
        self.chapter_dir = cm["dir"]
        self.av_ext = set(e.lower() for e in raw["media_ext"])
        self.image_ext = set(e.lower() for e in raw["image_ext"])
        self.tool_dirs = list(raw["tool_dirs"])
        self.older_days = float(raw.get("older_days", 7))
        self.min_older_days = float(raw.get("min_older_days", 1))
        self.state_dir = os.path.expanduser(raw.get("state_dir", "~/.claude/video-cleanup"))
        self.rclone = os.path.expanduser(raw.get("rclone", "rclone"))
        self.copy_args = list(raw.get("rclone_copy_args", ["--transfers", "4", "--checkers", "8"]))
        self.global_args = list(raw.get("rclone_global_args", []))
        self.check_args = list(raw.get("rclone_check_args", ["--checkers", "8"]))
        self.disk_path = os.path.expanduser(raw.get("disk_path", "~"))
        self.test_mode = bool(raw.get("test_mode", False))

    # 시험에서만 시계를 옮긴다(ctime 은 되돌릴 수 없어서). 진짜 설정에는 test_mode 가 없다.
    def now(self):
        v = os.environ.get("VIDSTORE_TEST_NOW")
        if self.test_mode and v:
            return float(v)
        return time.time()

    def remote_dir(self, name):
        base = self.remote
        if not base.endswith((":", "/")):
            base += "/"
        return base + self.top + "/" + name

    def is_never(self, path):
        return any(under(path, n) for n in self.never)

    def skip_dir(self, name):
        if self.skip_hidden and name.startswith("."):
            return True
        return any(fnmatch.fnmatchcase(name, pat) for pat in self.skip_dirs)

    def tool_match(self, name):
        return any(fnmatch.fnmatchcase(name, pat) for pat in self.tool_dirs)

    def keep_dir(self, parent, name):
        """walk 가 들어갈 폴더인가. 링크 · 건너뛸 이름 · 다른 찾는 곳 · never 는 안 들어간다."""
        if self.skip_dir(name):
            return False
        full = os.path.join(parent, name)
        if os.path.islink(full):
            return False
        if full in self.root_paths:
            return False
        if self.is_never(full):
            return False
        return True

    def media_kind(self, rel):
        parts = rel.split("/")
        ext = os.path.splitext(parts[-1])[1].lower()
        if ext in self.av_ext:
            return "av"
        if ext in self.image_ext and any(self.tool_match(c) for c in parts[:-1]):
            return "image"
        return None

    def is_screen_recording(self, fname):
        n = nfc(fname)
        return any(n.startswith(p) for p in self.never_prefixes)


# ---------------------------------------------------------------- git

GIT_ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C")


class GitIndex(object):
    """파일을 품은 모든 저장소(가까운 것부터 바깥까지)의 git ls-files 로 추적 여부를 본다."""

    def __init__(self):
        self.dir_repos = {}
        self.tracked = {}

    def repos_for(self, d):
        chain = []
        q = d
        while q not in self.dir_repos:
            chain.append(q)
            parent = os.path.dirname(q)
            if parent == q:
                self.dir_repos[q] = [q] if os.path.lexists(os.path.join(q, ".git")) else []
                chain.pop()
                break
            q = parent
        up = self.dir_repos[q]
        for c in reversed(chain):
            up = ([c] + up) if os.path.lexists(os.path.join(c, ".git")) else up
            self.dir_repos[c] = up
        return self.dir_repos[d]

    def tracked_set(self, repo):
        if repo not in self.tracked:
            res = None
            try:
                p = subprocess.run(["git", "-C", repo, "ls-files", "-z"], stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, env=GIT_ENV, timeout=600)
                if p.returncode == 0:
                    res = set(fkey(x) for x in p.stdout.decode("utf-8", "surrogateescape").split("\0") if x)
            except (OSError, subprocess.SubprocessError):
                res = None
            self.tracked[repo] = res
        return self.tracked[repo]

    def state(self, path):
        """'tracked' · 'unknown'(git 이 저장소를 못 읽음) · None(추적 안 함 / 저장소 아님)"""
        unknown = False
        for repo in self.repos_for(os.path.dirname(path)):
            ts = self.tracked_set(repo)
            if ts is None:
                unknown = True
                continue
            rel = os.path.relpath(path, repo).replace(os.sep, "/")
            if fkey(rel) in ts:
                return "tracked"
        return "unknown" if unknown else None


# ---------------------------------------------------------------- drive.json

def read_drive_json(unit_path):
    """None(없음) · dict(우리 것) · 'bad'(깨졌거나 다른 도구의 파일)"""
    p = os.path.join(unit_path, DRIVE_JSON)
    if not os.path.lexists(p):
        return None
    try:
        if os.path.islink(p):
            return "bad"
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return "bad"
    if not isinstance(d, dict) or d.get("tool") != TOOL_ID:
        return "bad"
    return d


def write_drive_json(unit_path, data):
    p = os.path.join(unit_path, DRIVE_JSON)
    fd, tmp = tempfile.mkstemp(prefix=".drive.json.", dir=unit_path)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def merge_drive_json(cfg, unit_path, name, remote, folder_id, entries, now_ts, run=None, last_pull=None):
    old = read_drive_json(unit_path)
    if old == "bad":
        raise OSError("drive.json 이 우리 형식이 아님")
    data = old or {"tool": TOOL_ID, "version": 1, "files": [], "runs": []}
    data["tool"] = TOOL_ID
    data["version"] = 1
    data["unit"] = name
    data["remote"] = remote
    data["naming"] = "%s/<단위 이름>/<단위 안 상대 경로>" % cfg.top
    if folder_id:
        data["folder_id"] = folder_id
        data["folder_url"] = "https://drive.google.com/drive/folders/" + folder_id
    data.setdefault("folder_id", None)
    data.setdefault("folder_url", None)
    files = dict((fkey(e["path"]), e) for e in data.get("files", []))
    for e in entries:
        k = fkey(e["path"])
        cur = dict(files.get(k, {}))
        cur.update(e)
        files[k] = cur
    data["files"] = sorted(files.values(), key=lambda e: e["path"])
    if run:
        data.setdefault("runs", []).append(run)
    if last_pull:
        data["last_pull"] = last_pull
    data["updated_at"] = iso(now_ts)
    write_drive_json(unit_path, data)
    return data


def parse_ts(s):
    if not s:
        return 0.0
    try:
        return _dt.datetime.fromisoformat(s).timestamp()
    except ValueError:
        return 0.0


# ---------------------------------------------------------------- 단위 찾기

class Unit(object):
    def __init__(self, path, root):
        self.path = path
        self.root = root
        rel = os.path.relpath(path, root.path)
        self.rel_parts = [] if rel == "." else rel.split(os.sep)
        self.name = unit_name(root, self.rel_parts)
        self.parent = None
        self.children = []
        self.builder = False
        self.reset()

    def reset(self):
        self.files = []
        self.excluded = []
        self.own_last = 0.0
        self.walk_errors = []
        self.drive = None
        self.reason = None
        self.last_change = 0.0

    def recency_family(self):
        """'최근' 판정에 함께 보는 단위: 안쪽 단위 전부(부모의 공용 파일을 쓰는 중일 수 있음)와
        장 빌드 폴더(build.py + scripts/)인 바깥 단위(자식들을 모아 만든다). 그냥 묶음 폴더인 부모는 보지 않는다."""
        out = []
        p = self.parent
        while p:
            if p.builder:
                out.append(p)
            p = p.parent
        stack = list(self.children)
        while stack:
            c = stack.pop()
            out.append(c)
            stack.extend(c.children)
        return out


def unit_name(root, parts):
    comps = ([root.prefix] if root.prefix else []) + list(parts)
    if not comps:
        comps = [os.path.basename(root.path)]
    return nfc("__".join(comps))


def is_marker_dir(cfg, dirpath, dirnames, filenames):
    fs = set(filenames)
    if fs & cfg.markers:
        return True
    if cfg.chapter_file in fs and cfg.chapter_dir in dirnames:
        d = os.path.join(dirpath, cfg.chapter_dir)
        return os.path.isdir(d) and not os.path.islink(d)
    return False


def promote(cfg, d, root_path):
    """표지가 도구 하위 폴더(narration/ · out/ …) 안에 있으면 그 위 폴더가 단위다."""
    while d != root_path and cfg.tool_match(os.path.basename(d)):
        d = os.path.dirname(d)
    return d


def discover(cfg, errors):
    """찾는 곳을 돌며 단위를 모은다. 읽기만."""
    cands = {}
    for root in cfg.roots:
        if not os.path.isdir(root.path) or cfg.is_never(root.path):
            continue
        for dirpath, dirnames, filenames in os.walk(root.path, followlinks=False,
                                                    onerror=lambda e: errors.append(str(e))):
            if is_marker_dir(cfg, dirpath, dirnames, filenames):
                cands.setdefault(promote(cfg, dirpath, root.path), root)
            dirnames[:] = [d for d in dirnames if cfg.keep_dir(dirpath, d)]
    return build_units(cfg, cands)


def build_units(cfg, cands):
    """도구 하위 폴더 안의 후보는 바깥 단위에 흡수하고, 남은 것들의 부모 · 자식을 잇는다."""
    candset = set(cands)
    units = {}
    for p in sorted(cands, key=lambda x: (x.count(os.sep), x)):
        root = cands[p]
        absorbed_into = None
        q = os.path.dirname(p)
        while under(q, root.path):
            if q in candset:
                between = os.path.relpath(os.path.dirname(p), q)
                comps = [] if between == "." else between.split(os.sep)
                if any(cfg.tool_match(c) for c in comps):
                    absorbed_into = q
            if q == root.path:
                break
            q = os.path.dirname(q)
        if absorbed_into is None:
            u = Unit(p, root)
            sd = os.path.join(p, cfg.chapter_dir)
            u.builder = (os.path.isfile(os.path.join(p, cfg.chapter_file)) and os.path.isdir(sd)
                         and not os.path.islink(sd))
            units[p] = u
    for p, u in units.items():
        q = os.path.dirname(p)
        while under(q, u.root.path) and q != p:
            if q in units:
                u.parent = units[q]
                units[q].children.append(u)
                break
            if q == u.root.path:
                break
            q = os.path.dirname(q)
    return units


# ---------------------------------------------------------------- 단위 살피기

def evaluate(cfg, unit, units_by_path, git):
    """단위 안 파일을 본다: 대상 미디어 · 빼는 파일(까닭) · 가장 최근 변경 시각. 읽기만."""
    unit.reset()
    for dirpath, dirnames, filenames in os.walk(unit.path, followlinks=False,
                                                onerror=lambda e: unit.walk_errors.append(str(e))):
        keep = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            if full in units_by_path:          # 안쪽 단위의 것은 그 단위 것
                continue
            if cfg.keep_dir(dirpath, d):
                keep.append(d)
        dirnames[:] = keep
        for fname in filenames:
            full = os.path.join(dirpath, fname)
            try:
                st = os.lstat(full)
            except OSError as e:
                unit.walk_errors.append(str(e))
                continue
            rel = os.path.relpath(full, unit.path).replace(os.sep, "/")
            if rel != DRIVE_JSON:
                # ctime 도 본다: 드라이브에서 되받은 파일(옛 mtime) · 방금 연 파일도 '최근'으로 친다.
                unit.own_last = max(unit.own_last, st.st_mtime, st.st_ctime)
            kind = cfg.media_kind(rel)
            if kind is None:
                continue
            if stat.S_ISLNK(st.st_mode):
                unit.excluded.append((rel, "symlink", 0))
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            reason = None
            if cfg.is_screen_recording(fname):
                reason = "screen-recording"
            elif "\n" in rel or "\r" in rel:
                reason = "odd-name"
            else:
                g = git.state(full)
                if g == "tracked":
                    reason = "git"
                elif g == "unknown":
                    reason = "git-unknown"
            if reason:
                unit.excluded.append((rel, reason, st.st_size))
            else:
                unit.files.append({"rel": rel, "path": full, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                                   "kind": kind})
    unit.drive = read_drive_json(unit.path)
    if isinstance(unit.drive, dict):
        unit.own_last = max(unit.own_last, parse_ts(unit.drive.get("last_pull")))


def decide(cfg, unit, now_ts, older_days, collisions):
    """대상이면 None, 아니면 까닭."""
    fam = [unit] + unit.recency_family()
    unit.last_change = max(u.own_last for u in fam)
    if unit.walk_errors:
        return "error"
    if not unit.files and not unit.excluded:
        return "none"
    if not unit.files:
        if any(r in ("git", "git-unknown") for _, r, _ in unit.excluded):
            return "git"
        return "excluded"
    if unit.name in collisions:
        return "collision"
    if unit.drive == "bad":
        return "drive-json"
    if isinstance(unit.drive, dict) and unit.drive.get("remote") not in (None, cfg.remote_dir(unit.name)):
        return "moved"
    if unit.last_change > now_ts - older_days * DAY:
        return "recent"
    return None


class ScanResult(object):
    def __init__(self, units, errors, collisions, now_ts, older_days):
        self.units = units
        self.errors = errors
        self.collisions = collisions
        self.now = now_ts
        self.older = older_days


def scan(cfg, older_days, git=None):
    errors = []
    units = discover(cfg, errors)
    git = git or GitIndex()
    names = {}
    for u in units.values():
        names.setdefault(u.name, []).append(u)
    collisions = set(n for n, us in names.items() if len(us) > 1)
    for u in units.values():
        evaluate(cfg, u, units, git)
    now_ts = cfg.now()
    for u in units.values():
        u.reason = decide(cfg, u, now_ts, older_days, collisions)
    return ScanResult(units, errors, collisions, now_ts, older_days)


def unit_summary(cfg, u, now_ts, with_files=False):
    media_bytes = sum(f["size"] for f in u.files) + sum(s for _, _, s in u.excluded)
    excl = {}
    for _, r, s in u.excluded:
        c = excl.setdefault(r, {"files": 0, "bytes": 0})
        c["files"] += 1
        c["bytes"] += s
    d = {
        "name": u.name,
        "path": u.path,
        "remote": cfg.remote_dir(u.name),
        "status": "eligible" if u.reason is None else "skip",
        "reason": u.reason,
        "media_files": len(u.files) + len(u.excluded),
        "media_bytes": media_bytes,
        "eligible_files": len(u.files),
        "eligible_bytes": sum(f["size"] for f in u.files),
        "excluded": excl,
        "last_change": iso(u.last_change),
        "age_days": round((now_ts - u.last_change) / DAY, 1) if u.last_change else None,
        "parent": u.parent.name if u.parent else None,
        "drive_json": isinstance(u.drive, dict),
    }
    if u.walk_errors:
        d["walk_errors"] = u.walk_errors[:5]
    if with_files:
        d["files"] = [{"path": f["rel"], "size": f["size"]} for f in u.files]
        d["excluded_files"] = [{"path": r, "reason": why, "size": s} for r, why, s in u.excluded]
    return d


def scan_report(cfg, res, with_files=False):
    rows = [unit_summary(cfg, u, res.now, with_files) for u in res.units.values()]
    rows.sort(key=lambda d: (-d["media_bytes"], d["name"]))
    skipped = {}
    for d in rows:
        if d["reason"]:
            skipped[d["reason"]] = skipped.get(d["reason"], 0) + 1
    elig = [d for d in rows if d["status"] == "eligible"]
    return {
        "tool": TOOL_ID,
        "generated_at": iso(res.now),
        "older_days": res.older,
        "remote": cfg.remote_dir("<단위 이름>"),
        "summary": {
            "units": len(rows),
            "eligible_units": len(elig),
            "eligible_bytes": sum(d["eligible_bytes"] for d in elig),
            "media_bytes_all_units": sum(d["media_bytes"] for d in rows),
            "skipped_by_reason": skipped,
            "collisions": sorted(res.collisions),
            "walk_errors": len(res.errors),
            "top10_by_media_bytes": [
                {"name": d["name"], "media_bytes": d["media_bytes"], "eligible_bytes": d["eligible_bytes"],
                 "status": d["status"], "reason": d["reason"], "last_change": d["last_change"]}
                for d in rows[:10]],
        },
        "units": rows,
    }


def print_scan(rep, show_all=False):
    s = rep["summary"]
    print("단위 %d개 · 대상 %d개 · 대상 크기 %s (기준 %g일, 전체 미디어 %s)" % (
        s["units"], s["eligible_units"], human(s["eligible_bytes"]), rep["older_days"],
        human(s["media_bytes_all_units"])))
    if s["skipped_by_reason"]:
        print("건너뜀: " + " · ".join("%s %d" % (REASON_KO.get(k, k), v)
                                   for k, v in sorted(s["skipped_by_reason"].items(), key=lambda kv: -kv[1])))
    if s["collisions"]:
        print("이름 겹침: " + ", ".join(s["collisions"]))
    if s["walk_errors"]:
        print("읽지 못한 폴더: %d곳" % s["walk_errors"])
    rows = [d for d in rep["units"] if d["media_files"]] if not show_all else rep["units"]
    if not show_all:
        rows = rows[:40]
    print("")
    print("%10s %10s %6s  %-14s %s" % ("미디어", "대상", "지난날", "상태", "단위"))
    for d in rows:
        st = "대상" if d["status"] == "eligible" else REASON_KO.get(d["reason"], d["reason"])
        print("%10s %10s %6s  %-14s %s" % (human(d["media_bytes"]), human(d["eligible_bytes"]),
                                           "-" if d["age_days"] is None else ("%.0f" % d["age_days"]), st, d["name"]))
    more = len([d for d in rep["units"] if d["media_files"]]) - len(rows)
    if more > 0 and not show_all:
        print("… 미디어 있는 단위 %d개 더 (--all)" % more)


# ---------------------------------------------------------------- rclone

def run(cmd, timeout=None):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except FileNotFoundError:
        return 127, "", "명령을 찾을 수 없음: %s" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "", "시간 초과: %s" % " ".join(cmd[:2])


# every rclone call (listings and checks too) paces itself and retries: the shared Google login has a per-minute request
# limit (2026-11-28: 403 Quota exceeded … Requests per minute) — config.json "rclone_global_args"
def rclone(cfg, args, timeout=None):
    return run([cfg.rclone] + list(args) + list(getattr(cfg, "global_args", [])), timeout=timeout)


def tail(s, n=6):
    lines = [x for x in s.strip().splitlines() if x.strip()]
    return "\n".join("    " + x for x in lines[-n:])


def folder_id(cfg, remote, timeout=120):
    """드라이브 폴더 ID. 드라이브는 그 폴더를 --stat 하면 ID 를 안 주고, 부모 폴더 목록에서만 준다."""
    cut = remote.rfind("/")
    if cut < 0 or cut < remote.find(":"):
        return None
    parent, name = remote[:cut], remote[cut + 1:]
    rc, out, _ = rclone(cfg, ["lsjson", "--dirs-only", parent], timeout=timeout)
    if rc != 0:
        return None
    try:
        for e in json.loads(out):
            if fkey(e.get("Name", "")) == fkey(name) and e.get("ID"):
                return e["ID"]
    except ValueError:
        pass
    return None


def remote_listing(cfg, remote):
    """원격 단위 폴더의 파일 → [{Path, Size, md5}] (경로 키로 묶음). 실패하면 None."""
    rc, out, err = rclone(cfg, ["lsjson", "-R", "--files-only", "--hash", "--hash-type", "MD5", remote])
    if rc != 0:
        return None, err
    try:
        items = json.loads(out)
    except ValueError:
        return None, "lsjson 출력을 읽지 못함"
    m = {}
    for e in items:
        hashes = dict((k.lower(), v) for k, v in (e.get("Hashes") or {}).items())
        m.setdefault(fkey(e["Path"]), []).append({"path": e["Path"], "size": e.get("Size"),
                                                  "md5": (hashes.get("md5") or "").lower()})
    return m, ""


def parse_combined(path):
    ok = set()
    try:
        with open(path, encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                line = line.rstrip("\n")
                if len(line) > 2 and line[0] == "=" and line[1] == " ":
                    ok.add(fkey(line[2:]))
    except OSError:
        pass
    return ok


def write_list(path, rels):
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
        for r in rels:
            f.write(r + "\n")


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        before = os.fstat(f.fileno())
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
        after = os.fstat(f.fileno())
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise OSError("읽는 동안 바뀜")
    return h.hexdigest(), after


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
        self.write("# vidstore %s  %s" % (cmd, iso(time.time())), echo=False)

    def write(self, line, echo=True):
        self.f.write(line + "\n")
        self.f.flush()
        if echo:
            print(line)
            sys.stdout.flush()

    def close(self):
        self.f.close()


# ---------------------------------------------------------------- clean

def safe_to_delete(cfg, unit, f, git):
    """지우기 직전 마지막 확인. 하나라도 걸리면 지우지 않는다."""
    path = f["path"]
    try:
        st = os.lstat(path)
    except OSError:
        return "gone"
    if not stat.S_ISREG(st.st_mode):
        return "not-a-file"
    if st.st_size != f["size"] or st.st_mtime_ns != f["mtime_ns"]:
        return "changed"
    real_dir = os.path.realpath(os.path.dirname(path))
    if not under(real_dir, os.path.realpath(unit.path)):
        return "outside-unit"
    if cfg.is_never(real_dir) or cfg.is_never(path):
        return "never"
    if cfg.is_screen_recording(os.path.basename(path)):
        return "screen-recording"
    if cfg.media_kind(f["rel"]) is None:
        return "not-media"
    g = git.state(path)
    if g is not None:
        return "git" if g == "tracked" else "git-unknown"
    return None


def clean_unit(cfg, unit, res, older_days, dry, log, media="all"):
    out = {"unit": unit.name, "deleted": 0, "deleted_bytes": 0, "failed": [], "skipped": None}
    git = GitIndex()                       # 바로 지금의 git 상태로 다시 본다
    evaluate(cfg, unit, res.units, git)
    reason = decide(cfg, unit, cfg.now(), older_days, res.collisions)
    if reason:
        out["skipped"] = reason
        log.write("· 건너뜀 %s — %s" % (unit.name, REASON_KO.get(reason, reason)))
        return out
    if media != "all":
        unit.files = [f for f in unit.files if f["kind"] == media]
        if not unit.files:
            return out
    remote = cfg.remote_dir(unit.name)
    total = sum(f["size"] for f in unit.files)
    if dry:
        log.write("· [미리 보기] %s — %d개 %s → %s" % (unit.name, len(unit.files), human(total), remote))
        for f in unit.files:
            log.write("    %s  %s" % (human(f["size"]), f["rel"]), echo=False)
        out["would_delete"] = len(unit.files)
        out["would_delete_bytes"] = total
        return out
    log.write("· %s — %d개 %s 올리는 중 → %s" % (unit.name, len(unit.files), human(total), remote))

    files = []
    for f in unit.files:
        try:
            md5, st = md5_file(f["path"])
        except OSError as e:
            out["failed"].append((f["rel"], "읽기 실패: %s" % e))
            continue
        if st.st_size != f["size"] or st.st_mtime_ns != f["mtime_ns"]:
            out["failed"].append((f["rel"], "살핀 뒤 바뀜"))
            continue
        f["md5"] = md5
        files.append(f)
    if not files:
        return out

    with tempfile.TemporaryDirectory(prefix="vidstore-") as td:
        listf = os.path.join(td, "files.txt")
        write_list(listf, [f["rel"] for f in files])
        rc, _, err = rclone(cfg, ["copy", unit.path, remote, "--files-from-raw", listf, "--checksum"] + cfg.copy_args)
        if rc != 0:
            log.write("  rclone copy 실패(rc=%d) — 확인된 것만 지운다\n%s" % (rc, tail(err)))
        comb = os.path.join(td, "check.txt")
        rc2, _, err2 = rclone(cfg, ["check", unit.path, remote, "--one-way", "--files-from-raw", listf,
                                    "--combined", comb] + cfg.check_args)
        ok_check = parse_combined(comb)
        if rc2 not in (0, 1):
            log.write("  rclone check 실패(rc=%d)\n%s" % (rc2, tail(err2)))
        listing, lerr = remote_listing(cfg, remote)
        if listing is None:
            log.write("  원격 목록을 받지 못함 — 아무것도 지우지 않는다\n%s" % tail(lerr))
            listing = {}
    fid = folder_id(cfg, remote) if listing else None

    verified = []
    for f in files:
        k = fkey(f["rel"])
        ents = listing.get(k, [])
        if k not in ok_check:
            out["failed"].append((f["rel"], "rclone check 불일치/없음"))
        elif not ents:
            out["failed"].append((f["rel"], "원격에 없음"))
        elif any(e["size"] != f["size"] or e["md5"] != f["md5"] for e in ents):
            out["failed"].append((f["rel"], "원격 크기·MD5 다름"))
        else:
            f["remote_path"] = ents[0]["path"]
            verified.append(f)
    if not verified:
        log.write("  확인된 파일 없음 — 지우지 않음")
        return out

    now_ts = cfg.now()
    entries = [{"path": f["rel"], "remote_path": f["remote_path"], "size": f["size"], "md5": f["md5"],
                "uploaded_at": iso(now_ts), "deleted_at": None} for f in verified]
    try:                                   # 지우기 전에 기록부터 남긴다
        merge_drive_json(cfg, unit.path, unit.name, remote, fid, entries, now_ts)
    except OSError as e:
        log.write("  drive.json 을 쓰지 못함(%s) — 지우지 않음" % e)
        out["failed"].extend((f["rel"], "drive.json 실패") for f in verified)
        return out

    git2 = GitIndex()
    done = []
    for f in verified:
        why = safe_to_delete(cfg, unit, f, git2)
        if why:
            out["failed"].append((f["rel"], "지우기 직전 확인: %s" % why))
            continue
        try:
            os.remove(f["path"])
        except OSError as e:
            out["failed"].append((f["rel"], "지우기 실패: %s" % e))
            continue
        done.append(f)
        log.write("  지움 %s %s md5=%s" % (human(f["size"]), f["rel"], f["md5"]), echo=False)
    t = iso(cfg.now())
    run_info = {"at": t, "uploaded": len(verified), "deleted": len(done),
                "deleted_bytes": sum(f["size"] for f in done)}
    try:
        merge_drive_json(cfg, unit.path, unit.name, remote, fid,
                         [{"path": f["rel"], "deleted_at": t} for f in done], cfg.now(), run=run_info)
    except OSError as e:
        log.write("  drive.json 마무리 기록 실패(%s) — 지운 목록은 로그에 있음" % e)
    out["deleted"] = len(done)
    out["deleted_bytes"] = run_info["deleted_bytes"]
    log.write("  지움 %d개 %s%s" % (len(done), human(out["deleted_bytes"]),
                                  ("" if not fid else " · https://drive.google.com/drive/folders/" + fid)))
    return out


def cmd_clean(cfg, args):
    older = cfg.older_days if args.older is None else args.older
    if older < cfg.min_older_days:
        die("--older 는 %g 이상이어야 합니다(작업 중인 영상 보호)" % cfg.min_older_days, EXIT_USAGE)
    try:
        lock = Lock(cfg.state_dir).__enter__()
    except Locked:
        die("다른 vidstore clean/pull 이 돌고 있습니다(잠금 %s)" % os.path.join(cfg.state_dir, "lock"), EXIT_LOCKED)
    try:
        log = RunLog(cfg, "clean" + (" --dry-run" if args.dry_run else ""))
        free_before = shutil.disk_usage(cfg.disk_path).free
        res = scan(cfg, older)
        targets = [u for u in res.units.values() if u.reason is None
                   and (args.media == "all" or any(f["kind"] == args.media for f in u.files))]
        if args.unit:
            want = set(nfc(x) for x in args.unit)
            targets = [u for u in targets if u.name in want]
            missing = want - set(u.name for u in targets)
            for n in sorted(missing):
                u = next((x for x in res.units.values() if x.name == n), None)
                log.write("· %s — %s" % (n, "없는 단위" if u is None else "대상 아님: " + REASON_KO.get(u.reason, u.reason)))
        targets.sort(key=lambda u: (-sum(f["size"] for f in u.files if args.media in ("all", f["kind"])), u.name))
        if args.limit_units is not None:
            targets = targets[:args.limit_units]
        log.write("대상 단위 %d개 (기준 %g일, 미디어 %s, 원격 %s)" % (len(targets), older, args.media,
                                                             cfg.remote_dir("…")))
        results = [clean_unit(cfg, u, res, older, args.dry_run, log, args.media) for u in targets]
        free_after = shutil.disk_usage(cfg.disk_path).free
        skipped = {}
        for u in res.units.values():
            if u.reason:
                skipped[u.reason] = skipped.get(u.reason, 0) + 1
        failed = [(r["unit"], p, why) for r in results for p, why in r["failed"]]
        log.write("")
        if args.dry_run:
            log.write("[미리 보기] 지울 것: %d개 %s (실제로는 아무것도 올리거나 지우지 않음)" % (
                sum(r.get("would_delete", 0) for r in results),
                human(sum(r.get("would_delete_bytes", 0) for r in results))))
        else:
            log.write("지운 크기 합: %s (%d개 파일, %d개 단위)" % (
                human(sum(r["deleted_bytes"] for r in results)), sum(r["deleted"] for r in results),
                len([r for r in results if r["deleted"]])))
        log.write("디스크 남은 공간: 전 %s → 후 %s" % (human(free_before), human(free_after)))
        if skipped:
            log.write("건너뛴 단위: " + " · ".join("%s %d" % (REASON_KO.get(k, k), v)
                                               for k, v in sorted(skipped.items(), key=lambda kv: -kv[1])))
        if failed:
            log.write("확인 못 해 남긴 파일 %d개:" % len(failed))
            for un, p, why in failed[:50]:
                log.write("  %s/%s — %s" % (un, p, why))
            if len(failed) > 50:
                log.write("  … %d개 더 (로그 참고)" % (len(failed) - 50))
                for un, p, why in failed[50:]:
                    log.write("  %s/%s — %s" % (un, p, why), echo=False)
        log.write("로그: %s" % log.path)
        log.close()
        return EXIT_PARTIAL if failed else EXIT_OK
    finally:
        lock.__exit__()


# ---------------------------------------------------------------- 이름 · 경로 풀기

def root_of(cfg, path):
    best = None
    for r in cfg.roots:
        if under(path, r.path) and (best is None or len(r.path) > len(best.path)):
            best = r
    return best


def resolve_path(cfg, path):
    """폴더(또는 파일) 경로 → (단위 폴더, 이름). 단위가 아니면 None."""
    p = os.path.realpath(os.path.expanduser(path))
    if os.path.isfile(p):
        p = os.path.dirname(p)
    root = root_of(cfg, p)
    chain = []
    q = p
    while True:
        chain.append(q)
        if root is not None and q == root.path:
            break
        nq = os.path.dirname(q)
        if nq == q:
            break
        q = nq
    chain.reverse()
    cands = {}
    for q in chain:
        try:
            entries = os.listdir(q)
        except OSError:
            continue
        dirset = set(e for e in entries if os.path.isdir(os.path.join(q, e)))
        dirnames = sorted(dirset)
        filenames = [e for e in entries if e not in dirset]
        if root is not None and is_marker_dir(cfg, q, dirnames, filenames):
            cands[promote(cfg, q, root.path)] = root
        elif isinstance(read_drive_json(q), dict):
            cands[q] = root
    if not cands:
        return None
    if root is None:
        q = max(cands, key=len)
        d = read_drive_json(q)
        return (q, d.get("unit")) if isinstance(d, dict) else None
    units = build_units(cfg, cands)
    if not units:
        return None
    q = max(units, key=len)
    return q, units[q].name


def resolve_target(cfg, target):
    p = os.path.expanduser(target)
    if os.sep in target or os.path.exists(p):
        if not os.path.exists(p):
            die("경로가 없습니다: %s" % target, EXIT_USAGE)
        r = resolve_path(cfg, p)
        if not r:
            die("영상 단위(표지 파일 또는 drive.json 이 있는 폴더)를 찾지 못했습니다: %s" % target, EXIT_USAGE)
        return r
    n = nfc(target.strip())
    hits = {}
    for root in cfg.roots:
        if root.prefix:
            if n == root.prefix:
                rel = []
            elif n.startswith(root.prefix + "__"):
                rel = n[len(root.prefix) + 2:].split("__")
            else:
                continue
        else:
            rel = n.split("__")
        cand = os.path.join(root.path, *rel) if rel else root.path
        if os.path.isdir(cand):
            r = resolve_path(cfg, cand)
            if r and r[1] == n:
                hits[r[0]] = r
    if not hits:                               # 폴더 이름에 __ 가 든 경우 등: 전부 찾아본다
        units = discover(cfg, [])
        for u in units.values():
            if u.name == n:
                hits[u.path] = (u.path, u.name)
    if not hits:
        die("그런 이름의 단위가 없습니다: %s" % target, EXIT_USAGE)
    if len(hits) > 1:
        die("이름이 겹칩니다(경로로 지정하세요): %s" % ", ".join(sorted(hits)), EXIT_USAGE)
    return list(hits.values())[0]


# ---------------------------------------------------------------- where · pull

def cmd_where(cfg, args):
    path, name = resolve_target(cfg, args.target)
    d = read_drive_json(path)
    remote = d.get("remote") if isinstance(d, dict) and d.get("remote") else cfg.remote_dir(name)
    url = d.get("folder_url") if isinstance(d, dict) else None
    if not url:
        fid = folder_id(cfg, remote, timeout=60)
        url = ("https://drive.google.com/drive/folders/" + fid) if fid else None
    info = {"unit": name, "path": path, "remote": remote, "folder_url": url,
            "drive_json": isinstance(d, dict),
            "files_on_drive": len(d.get("files", [])) if isinstance(d, dict) else None}
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=1))
    else:
        print("단위: %s" % name)
        print("로컬: %s" % path)
        print("원격: %s" % remote)
        print("주소: %s" % (url or "(아직 없음 — 올린 적이 없거나 rclone 연결이 안 됨)"))
        if info["files_on_drive"] is not None:
            print("drive.json 의 파일: %d개" % info["files_on_drive"])
    return EXIT_OK


def cmd_pull(cfg, args):
    path, name = resolve_target(cfg, args.target)
    d = read_drive_json(path)
    if not isinstance(d, dict):
        die("drive.json 이 없거나 읽을 수 없습니다 — 이 단위는 올린 적이 없습니다: %s" % path, EXIT_USAGE)
    files = d.get("files", [])
    if args.only:
        pre = args.only.strip("/") + "/"
        files = [e for e in files if fkey(e["path"]).startswith(fkey(pre)) or fkey(e["path"]) == fkey(args.only.strip("/"))]
    want = [e for e in files if not os.path.lexists(os.path.join(path, e["path"]))]
    have = len(files) - len(want)
    if not want:
        print("받을 파일이 없습니다(드라이브 목록 %d개, 이미 있음 %d개)." % (len(files), have))
        return EXIT_OK
    try:
        lock = Lock(cfg.state_dir).__enter__()
    except Locked:
        die("다른 vidstore clean/pull 이 돌고 있습니다", EXIT_LOCKED)
    try:
        remote = d["remote"]
        print("받는 중: %d개 %s ← %s" % (len(want), human(sum(e.get("size", 0) for e in want)), remote))
        with tempfile.TemporaryDirectory(prefix="vidstore-") as td:
            listf = os.path.join(td, "files.txt")
            write_list(listf, [e.get("remote_path") or e["path"] for e in want])
            rc, _, err = rclone(cfg, ["copy", remote, path, "--files-from-raw", listf, "--ignore-existing"]
                                + cfg.copy_args)
        if rc != 0:
            print("  rclone copy 실패(rc=%d)\n%s" % (rc, tail(err)))
        ok, bad = [], []
        for e in want:
            lp = os.path.join(path, e["path"])
            try:
                md5, _ = md5_file(lp)
            except OSError:
                bad.append((e["path"], "받지 못함"))
                continue
            if e.get("md5") and md5 != e["md5"]:
                bad.append((e["path"], "MD5 다름"))
            else:
                ok.append(e)
        now_ts = cfg.now()
        merge_drive_json(cfg, path, d.get("unit") or name, remote, d.get("folder_id"),
                         [{"path": e["path"], "pulled_at": iso(now_ts)} for e in ok], now_ts,
                         last_pull=iso(now_ts))
        print("받음 %d개 %s · 이미 있던 것 %d개" % (len(ok), human(sum(e.get("size", 0) for e in ok)), have))
        for p, why in bad:
            print("  못 받음 %s — %s" % (p, why))
        print("다시 편집하는 동안 이 단위는 %g일 동안 clean 에서 빠집니다." % cfg.older_days)
        return EXIT_PARTIAL if bad else EXIT_OK
    finally:
        lock.__exit__()


# ---------------------------------------------------------------- 진입점

def cmd_scan(cfg, args):
    older = cfg.older_days if args.older is None else args.older
    res = scan(cfg, older)
    rep = scan_report(cfg, res, with_files=args.files)
    if args.json:
        json.dump(rep, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
    else:
        print_scan(rep, show_all=args.all)
    return EXIT_OK


def main(argv=None):
    ap = argparse.ArgumentParser(prog="vidstore", description="영상 원본 미디어를 구글 드라이브로 옮기고 로컬을 정리")
    ap.add_argument("--config", default=os.environ.get("VIDSTORE_CONFIG", DEFAULT_CONFIG))
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("scan", help="읽기만: 단위 · 크기 · 대상 여부")
    s.add_argument("--older", type=float)
    s.add_argument("--json", action="store_true")
    s.add_argument("--files", action="store_true", help="JSON 에 파일 목록까지")
    s.add_argument("--all", action="store_true", help="표에 모든 단위")
    c = sub.add_parser("clean", help="올리고 확인된 것만 지움")
    c.add_argument("--older", type=float)
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--limit-units", type=int)
    c.add_argument("--unit", action="append", help="이 단위만(여러 번 가능)")
    c.add_argument("--media", choices=["all", "av", "image"], default="all",
                   help="av=영상·소리만(파일 수가 적어 빠름), image=그림만")
    p = sub.add_parser("pull", help="drive.json 대로 되돌려 받음")
    p.add_argument("target")
    p.add_argument("--only", help="이 하위 폴더만(예: narration)")
    w = sub.add_parser("where", help="드라이브 폴더 주소")
    w.add_argument("target")
    w.add_argument("--json", action="store_true")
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
    if cfg.test_mode and os.environ.get("VIDSTORE_TEST_NOW"):
        sys.stderr.write("vidstore: 시험 모드 — 시계를 VIDSTORE_TEST_NOW 로 옮김\n")
    return {"scan": cmd_scan, "clean": cmd_clean, "pull": cmd_pull, "where": cmd_where}[args.cmd](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
