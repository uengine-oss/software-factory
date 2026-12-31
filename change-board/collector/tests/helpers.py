"""시험 도구: 임시 git 저장소 · PATH 앞에 두는 가짜 gh · 가짜 시트 클라이언트 · 경로 돌리기."""
import datetime as dt
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # collector/

# 시험은 작업 공간 .env 를 읽지 않는다(설정한 회사 값이 시험에 섞이지 않게) — config 를 들이기 전에
os.environ["CHANGEBOARD_ENV_FILE"] = os.devnull
from changeboard import config  # noqa: E402



def _git_bash():
    """셸 스크립트(new-change.sh · review-request.sh)를 돌릴 bash. Windows 는 Git Bash(System32 의 bash.exe 는 WSL 이라 쓰지 않음)."""
    if os.name != "nt":
        return shutil.which("bash")
    g = shutil.which("git")
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")]
    if g:
        top = os.path.dirname(os.path.dirname(g))
        cands += [os.path.join(top, "bin", "bash.exe"), os.path.join(top, "usr", "bin", "bash.exe")]
    cands.append(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Git", "bin", "bash.exe"))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


BASH = _git_bash()

if os.name == "nt":
    # git 이 읽기 전용으로 둔 파일(.git/objects)은 Windows 에서 그대로는 지워지지 않는다 — 쓰기로 바꾸고 다시
    def _rmtree(path, ignore_errors=False, _orig=shutil.rmtree, **kw):
        def again(fn, p, _exc):
            try:
                os.chmod(p, 0o700)
                fn(p)
            except OSError:
                if not ignore_errors:
                    raise
        if "onexc" in kw or "onerror" in kw:      # tempfile 은 제 것을 준다(읽기 전용도 스스로 지운다)
            return _orig(path, ignore_errors, **kw)
        _orig(path, onexc=again, **kw)
    shutil.rmtree = _rmtree


def stop_group(p):
    """start_new_session 으로 띄운 셸과 그 아래를 끝낸다."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        os.killpg(p.pid, signal.SIGTERM)


def write_exe(path, text):
    """파이썬 스크립트를 실행 파일로 둔다 → 부를 경로. 맥 · 리눅스는 실행 비트, Windows 는 옆에 .cmd(파이썬으로 그 스크립트를 부름)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.replace("/usr/bin/env python3", sys.executable, 1))
    if os.name != "nt":
        os.chmod(path, 0o755)
        return path
    with open(path + ".cmd", "w", encoding="utf-8", newline="\r\n") as f:
        f.write('@"%s" "%s" %%*\n' % (sys.executable, path))
    return path + ".cmd"


KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime(2026, 12, 5, 21, 0, tzinfo=KST).timestamp()


def days_ago(n):
    return dt.datetime.fromtimestamp(NOW - n * 86400, KST).strftime("%Y-%m-%d")


def iso_ago(n):
    return dt.datetime.fromtimestamp(NOW - n * 86400, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class TempEnv:
    """config 의 모든 경로를 임시 폴더로."""

    def __init__(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-test-"))
        self.saved = {}

    def __enter__(self):
        st = os.path.join(self.root, "state")
        cf = os.path.join(self.root, "config")
        src = os.path.join(self.root, "source-cred")
        os.makedirs(src)
        vals = {
            "STATE_DIR": st, "CONFIG_DIR": cf, "SOURCE_CRED_DIR": src,
            "SNAPSHOT_FILE": os.path.join(st, "snapshot.json"), "CACHE_FILE": os.path.join(st, "cache.json"),
            "SHEET_STATE_FILE": os.path.join(st, "sheet_state.json"), "LOG_FILE": os.path.join(st, "collector.log"),
            "LOCK_FILE": os.path.join(st, "collector.lock"), "LAUNCHD_OUT": os.path.join(st, "launchd.out"),
            "SHEET_FILE": os.path.join(cf, "sheet.json"), "TOKEN_FILE": os.path.join(cf, "token.json"),
            "HOME": self.root, "DOMAIN": "example.com",
        }
        for k, v in vals.items():
            self.saved[k] = getattr(config, k)
            setattr(config, k, v)
        # (v1.32) 진짜 모델로 채점기를 띄우지 않게
        self.saved_auto = os.environ.get("CHANGEBOARD_VALUE_AUTO")
        os.environ["CHANGEBOARD_VALUE_AUTO"] = "off"
        os.environ["CHANGEBOARD_OPINION_AUTO"] = "off"     # (v1.47) 진짜 모델로 의견에 답하지 않게
        os.environ["CHANGEBOARD_EFFORT_AUTO"] = "off"      # (v1.43) 진짜 대화 기록을 읽으러 가지 않게
        # (v1.8.1) 버림 지우기의 안전 확인 — 진짜 lsof · ps · docker 대신 가짜(FakeProcs.users 로 「쓰는 중」을 꾸밈)
        from changeboard import discard, scheduler
        self.saved_scan = (discard.scan_procs, discard.scan_docker)
        # 수집기 · 조사 job 깨우기 — 리눅스에서 시험은 「systemd 사용자 타이머로 올라 있다」고 친다(맥 launchd · Windows schtasks 는 그대로)
        self.saved_via = scheduler.installed_via
        scheduler.installed_via = lambda lab=None, _o=self.saved_via: _o(lab) or "systemd"
        FakeProcs.users, FakeProcs.ok = {}, True
        discard.scan_procs = lambda: FakeProcs()
        discard.scan_docker = lambda rules: FakeProcs(docker=True)
        return self

    def __exit__(self, *a):
        for k, v in self.saved.items():
            setattr(config, k, v)
        os.environ.pop("CHANGEBOARD_VALUE_AUTO", None)
        os.environ.pop("CHANGEBOARD_EFFORT_AUTO", None)
        if self.saved_auto is not None:
            os.environ["CHANGEBOARD_VALUE_AUTO"] = self.saved_auto
        from changeboard import discard, scheduler
        discard.scan_procs, discard.scan_docker = self.saved_scan
        scheduler.installed_via = self.saved_via
        FakeProcs.users = {}
        shutil.rmtree(self.root, ignore_errors=True)


class FakeProcs:
    """discard.Procs · Docker 대신: users = {경로: ["node(123, cwd)"]} 가 그 경로(와 그 아래)를 쓰는 것으로 친다."""
    users = {}
    ok = True

    def __init__(self, docker=False):
        self.docker = docker
        self.err = None if FakeProcs.ok else "lsof 가짜 실패"

    def index(self, paths):
        from changeboard.discard import PathIndex
        if self.docker:
            return {}
        idx, out = PathIndex(paths), {}
        for p, lst in FakeProcs.users.items():
            for k in idx.containing(p):
                out.setdefault(k, []).extend(lst)
        return out


def sh(args, cwd, env=None):
    e = dict(os.environ)
    e.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
              "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"})
    e.update(env or {})
    p = subprocess.run(args, cwd=cwd, env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise RuntimeError("%s: %s" % (" ".join(args), p.stderr.decode()))
    return p.stdout.decode()


def git(cwd, *args):
    return sh(["git", "-c", "init.defaultBranch=main"] + list(args), cwd)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(textwrap.dedent(text).lstrip("\n"))


# (archive-precheck) 실제 openspec archive 가 통과하는 delta — review-request.sh 가 검수 요청 전에 archive 를 미리 돌린다
VALID_DELTA = ("## ADDED Requirements\n\n### Requirement: 가\n시스템은 가를 해야 한다(SHALL).\n\n"
               "#### Scenario: 가\n- **WHEN** 가\n- **THEN** 나\n")


def write_change(root, name, title, request="요청 글", record=None, tasks=None, created="2026-12-01", archive_date=None, source="채팅"):
    base = os.path.join(root, "openspec", "changes", ("archive/%s-%s" % (archive_date, name)) if archive_date else name)
    write(os.path.join(base, ".openspec.yaml"), "schema: spec-driven\ncreated: %s\n" % created)
    write(os.path.join(base, "proposal.md"), "# %s\n\n## 요청\n\n> %s\n\n- 받은 때: %s 10:30 · 받은 곳: %s\n\n## Why\n\n이유\n"
          % (title, request, created, source))   # (v1.17) 채팅이면 proposal 승인 없이 곧바로 구현 중 — proposal 검토를 보는 시험은 source="대시보드"
    write(os.path.join(base, "specs", "cap-a", "spec.md"), VALID_DELTA)
    if tasks is not None:
        write(os.path.join(base, "tasks.md"), tasks)
    if record is not None:
        write(os.path.join(base, "record.md"), record)
    return base


def docs_hash(cdir):
    """change 문서(proposal · design · specs 델타)의 지문 — ~/.claude/tools/change/spec-check.py docs_hash 와 같은 방법.
    계획 검토 표시 줄은 빼고 잰다. review-request.sh 검수 요청 관문이 같은 방법으로 다시 재서 verify.md 의 docs= 와 견준다."""
    import hashlib
    from changeboard.textutil import PLAN_REVIEW_LINE
    h = hashlib.sha256()
    files = [os.path.join(cdir, "proposal.md"), os.path.join(cdir, "design.md")]
    for d, _, names in os.walk(os.path.join(cdir, "specs")):
        files += [os.path.join(d, n) for n in names if n.endswith(".md")]
    for f in sorted(files):
        if not os.path.isfile(f):
            continue
        with open(f, encoding="utf-8") as fh:
            t = fh.read()
        t = "\n".join(x for x in t.split("\n") if x.strip() != PLAN_REVIEW_LINE)
        h.update(os.path.relpath(f, cdir).encode() + b"\0" + t.encode() + b"\0")
    return h.hexdigest()[:16]


def write_verify(cdir, verdict="통과"):
    """spec-check.py 가 쓰는 꼴의 verify.md — 마지막 줄 「판정: …」 + 꼬리 주석의 docs=<지금 문서의 지문>.
    (2026-12-09~) review-request.sh 는 이것이 지금 문서를 본 「판정: 통과」여야 검수 요청을 받는다. 실제 흐름처럼 문서를
    다 쓴 뒤(검증 뒤 문서를 바꾸면 다시) 부른다. record.md 의 「- 검증 · …」 줄은 쓰지 않는다(관문은 verify.md 만 본다)."""
    name = os.path.basename(cdir.rstrip("/"))
    path = os.path.join(cdir, "verify.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# 검증 — %s\n\n| # | 항목 | 근거(파일 · 요구) | 판정 | 조치 제안 |\n|---|---|---|---|---|\n"
                "| 1 | 기존 스펙 충돌 | specs/cap-a | ✅ | 없음 |\n\n판정: %s\n\n"
                "<!-- spec-check · 2026-12-05 21:00 · 단계 spec · 모델 시험 · 0초 · docs=%s · 시험 도구 helpers.write_verify 가 씀 -->\n"
                % (name, verdict, docs_hash(cdir)))
    return path


def make_repo(parent, name="repo"):
    path = os.path.join(parent, name)
    os.makedirs(path)
    git(path, "init", "-q")
    write(os.path.join(path, "README.md"), "x\n")
    write(os.path.join(path, "openspec", "config.yaml"), "schema: spec-driven\n")
    return path


def commit_all(path, msg="c"):
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", msg)
    return git(path, "rev-parse", "HEAD").strip()


# ---- 가짜 gh ----------------------------------------------------------------------------------------

FAKE_GH = r'''#!/usr/bin/env python3
import hashlib, json, os, re, subprocess, sys
log = os.environ.get("FAKE_GH_LOG")
fxp = os.environ["FAKE_GH_FIXTURE"]
fx = json.load(open(fxp))
args = sys.argv[1:]
live = fx.get("live") or {}

def _g(bare, *a):
    p = subprocess.run(["git", "--git-dir", bare] + list(a), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode("utf-8", "replace").strip()

def _bare(repo):
    return ((live.get("repos") or {}).get(repo) or {}).get("bare")

def _tip(repo, branch):
    rc, out = _g(_bare(repo), "rev-parse", "--verify", "-q", "refs/heads/%s" % branch)
    return out if rc == 0 else None

def _pr(repo, n):
    return (live.get("prs") or {}).get("%s#%s" % (repo, n))

def _head(repo, pr):
    return pr.get("headRefOid") or _tip(repo, pr["headRefName"])

def _ci(pr, head):
    ci = pr.get("ci")
    if isinstance(ci, dict):
        return ci.get(head, ci.get("*"))
    return ci

def _save():
    with open(fxp, "w") as f:
        json.dump(fx, f)

def _log(line):
    if log:
        with open(log, "a") as f:
            f.write(line + "\n")

# ---- gh CLI(바꾸는 일) — PR 상태를 fixture 에 고쳐 쓴다
if args[:1] == ["pr"]:
    _log(" ".join(args))
    n = args[2]
    repo = args[args.index("-R") + 1]
    pr = _pr(repo, n)
    if pr is None:
        sys.stderr.write("no pull request\n"); sys.exit(1)
    if args[1] == "merge":
        if live.get("mergeFail"):
            sys.stderr.write("GraphQL: Base branch policy prohibits the merge\n"); sys.exit(1)
        want = args[args.index("--match-head-commit") + 1]
        if want != _head(repo, pr):
            sys.stderr.write("head mismatch\n"); sys.exit(1)
        pr["headRefOid"] = want
        pr["state"] = "MERGED"
        pr["mergeOid"] = hashlib.sha1(("merge" + want).encode()).hexdigest()
    elif args[1] == "close":
        pr["state"] = "CLOSED"
    _save()
    sys.exit(0)

# (v1.11) REST compare — 가지만의 커밋(부모 포함). GitHub 의 compare A...B 처럼 B 에서 닿고 A 에서 닿지 않는 커밋
if args[:1] == ["api"] and len(args) > 1 and "/compare/" in args[1]:
    m = re.match(r"repos/([^/]+/[^/]+)/compare/(.+?)\.\.\.(.+)$", args[1])
    crepo, ca, cb = m.groups()
    _log("compare %s...%s" % (ca[:7], cb[:7]))
    rc, outp = _g(_bare(crepo), "rev-list", "--parents", cb, "^" + ca)
    if rc != 0:
        sys.stderr.write("HTTP 404: Not Found\n"); sys.exit(1)
    cs = [{"sha": ln.split()[0], "parents": [{"sha": x} for x in ln.split()[1:]]} for ln in outp.splitlines() if ln.strip()]
    print(json.dumps({"status": "ahead" if cs else "identical", "commits": list(reversed(cs))})); sys.exit(0)

body = json.loads(sys.stdin.read() or "{}")
q = body.get("query", "")
tag = (re.search(r"# cb:(\w+)", q) or [None, "?"])[1]
if log:
    with open(log, "a") as f:
        f.write(tag + "\n")
if fx.get("fail"):
    sys.stderr.write("HTTP 502: bad gateway\n"); sys.exit(1)
repo = "%s/%s" % (body.get("variables", {}).get("owner"), body.get("variables", {}).get("name"))
r = (fx.get("repos") or {}).get(repo, {})
def out(d):
    print(json.dumps({"data": d})); sys.exit(0)
if tag == "listing":
    out({"rateLimit": {"remaining": 4000, "resetAt": None}, "repository": r["listing"]})
if tag == "files":
    out({"repository": {"pullRequest": {"files": {"pageInfo": {"hasNextPage": False}, "nodes": [{"path": p} for p in r.get("morefiles", [])]}}}})
res = {}
if tag == "resolve":
    for a, e in re.findall(r'(a\d+): object\(expression: "([^"]+)"\)', q):
        oid = r.get("exprs", {}).get(e)
        res[a] = {"oid": oid} if oid else None
    out({"repository": res})
if tag == "trees":
    for a, o in re.findall(r'(a\d+): object\(oid: "([^"]+)"\)', q):
        res[a] = r.get("trees", {}).get(o)
    out({"repository": res})
if tag == "blobs":
    for a, o in re.findall(r'(a\d+): object\(oid: "([^"]+)"\)', q):
        t = r.get("blobs", {}).get(o)
        res[a] = {"text": t, "isBinary": False} if t is not None else None
    out({"repository": res})
if tag == "history":
    for a, p in re.findall(r'(a\d+): history\(path: "([^"]+)"', q):
        res[a] = {"nodes": [r["history"][p]]} if p in r.get("history", {}) else {"nodes": []}
    out({"repository": {"defaultBranchRef": {"target": res}}})
v = body.get("variables", {})
if tag == "prlive":
    pr = _pr(repo, v.get("number"))
    if pr is None:
        out({"repository": {"pullRequest": None}})
    head = _head(repo, pr)
    ci = _ci(pr, head)
    out({"repository": {"pullRequest": {
        "number": v["number"], "url": "https://github.com/%s/pull/%s" % (repo, v["number"]), "state": pr.get("state", "OPEN"),
        "isDraft": pr.get("isDraft", False), "mergeable": pr.get("mergeable", "MERGEABLE"),
        "headRefName": pr["headRefName"], "headRefOid": head, "baseRefName": pr.get("baseRefName", "main"),
        "baseRefOid": _tip(repo, pr.get("baseRefName", "main")),
        "mergeCommit": {"oid": pr["mergeOid"]} if pr.get("mergeOid") else None,
        "commits": {"nodes": [{"commit": {"oid": head, "statusCheckRollup": {"state": ci} if ci else None}}]}}}})
if tag == "prfiles":
    pr = _pr(repo, v.get("number"))
    bare, head = _bare(repo), _head(repo, pr)
    _, mb = _g(bare, "merge-base", _tip(repo, pr.get("baseRefName", "main")), head)
    _, names = _g(bare, "diff", "--name-only", "--no-renames", mb, head)
    out({"repository": {"pullRequest": {"files": {"pageInfo": {"hasNextPage": False, "endCursor": None},
                                                  "nodes": [{"path": x} for x in names.splitlines() if x]}}}})
if tag == "repoinfo":
    d = ((live.get("repos") or {}).get(repo) or {}).get("default", "main")
    out({"repository": {"defaultBranchRef": {"name": d, "target": {"oid": _tip(repo, d)}}}})
if tag == "objects":
    bare = _bare(repo)
    for a, e in re.findall(r'(a\d+): object\(expression: "([^"]*)"\)', q):
        rc, t = _g(bare, "cat-file", "-t", e)
        if rc != 0:
            res[a] = None
        elif t == "tree":
            _, ls = _g(bare, "ls-tree", e)
            ents = []
            for line in ls.splitlines():
                meta, name = line.split("\t", 1)
                mode, typ, oid = meta.split()
                ents.append({"name": name, "type": typ, "oid": oid})
            res[a] = {"entries": ents}
        elif t == "blob":
            _, txt = _g(bare, "cat-file", "blob", e)
            res[a] = {"text": txt + "\n"}
        else:
            res[a] = None
    out({"repository": res})
if tag == "subinfo":
    d = ((live.get("repos") or {}).get(repo) or {}).get("default", "main")
    rc, _ = _g(_bare(repo), "cat-file", "-e", v["oid"] + "^{commit}")
    out({"repository": {"defaultBranchRef": {"name": d}, "object": {"oid": v["oid"]} if rc == 0 else None}})
if tag == "compare":
    bare, head = _bare(repo), v["head"]
    rc, tip = _g(bare, "rev-parse", "--verify", "-q", v["ref"])
    rc2, _ = _g(bare, "cat-file", "-e", head + "^{commit}")
    if rc != 0 or rc2 != 0:
        print(json.dumps({"errors": [{"message": "Something went wrong"}]})); sys.exit(1)
    if tip == head:
        st = "IDENTICAL"
    elif _g(bare, "merge-base", "--is-ancestor", head, tip)[0] == 0:
        st = "BEHIND"
    elif _g(bare, "merge-base", "--is-ancestor", tip, head)[0] == 0:
        st = "AHEAD"
    else:
        st = "DIVERGED"
    out({"repository": {"ref": {"compare": {"status": st}}}})
# (2026-12-18) 원래 깨진 검사 — 기준 가지 최근 커밋들(baseChecks: 새것부터 [검사…] · null 은 검사 없음, 키가 없으면 ref 없음)
# + PR head 커밋의 검사(live PR 의 checks {head|"*": [검사…]} · 목록 시험은 repos[repo].checks {oid: [검사…]}). ciFail 이면 읽기 실패.
if tag == "cifail":
    lrepo = (live.get("repos") or {}).get(repo) or {}
    if lrepo.get("ciFail") or r.get("ciFail"):
        sys.stderr.write("HTTP 502: bad gateway\n"); sys.exit(1)
    base = lrepo["baseChecks"] if "baseChecks" in lrepo else r.get("baseChecks")
    roll = lambda c: {"contexts": {"pageInfo": {"hasNextPage": False}, "nodes": c}} if c is not None else None
    for a, ref in re.findall(r'(b\d+): ref\(qualifiedName: "refs/heads/([^"]+)"\)', q):
        res[a] = None if base is None else {"target": {"history": {"nodes": [
            {"oid": "base%d" % i, "statusCheckRollup": roll(c)} for i, c in enumerate(base)]}}}
    for a, oid in re.findall(r'(p\d+): object\(oid: "([^"]+)"\)', q):
        checks, state = (r.get("checks") or {}).get(oid), (r.get("ciState") or {}).get(oid, "FAILURE")
        for pr in (live.get("prs") or {}).values():
            if pr.get("checks") is not None and _head(repo, pr) == oid:
                ch = pr["checks"]
                checks = ch.get(oid, ch.get("*")) if isinstance(ch, dict) else ch
                state = _ci(pr, oid)
        if checks is None:
            res[a] = {"oid": oid, "statusCheckRollup": None}
        else:
            res[a] = {"oid": oid, "statusCheckRollup": dict(roll(checks), state=state)}
    out({"repository": res})
sys.stderr.write("unknown query\n"); sys.exit(1)
'''


class FakeGh:
    """PATH 앞에 둔 가짜 gh. fixture 는 JSON 파일, 호출 꼬리표는 로그 파일에."""

    def __init__(self, root, fixture):
        self.bin = os.path.join(root, "bin")
        os.makedirs(self.bin, exist_ok=True)
        self.fixture_path = os.path.join(root, "gh-fixture.json")
        self.log_path = os.path.join(root, "gh-calls.log")
        write_exe(os.path.join(self.bin, "gh"), FAKE_GH)
        self.set(fixture)
        self._old = None

    def set(self, fixture):
        with open(self.fixture_path, "w") as f:
            json.dump(fixture, f)

    def __enter__(self):
        self._old = {k: os.environ.get(k) for k in ("PATH", "FAKE_GH_FIXTURE", "FAKE_GH_LOG")}
        os.environ["PATH"] = self.bin + os.pathsep + os.environ.get("PATH", "")
        os.environ["FAKE_GH_FIXTURE"] = self.fixture_path
        os.environ["FAKE_GH_LOG"] = self.log_path
        return self

    def __exit__(self, *a):
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def calls(self):
        try:
            with open(self.log_path) as f:
                return [x.strip() for x in f if x.strip()]
        except OSError:
            return []


def pr_node(number, branch, state="OPEN", draft=False, mergeable="MERGEABLE", ci=None, paths=(),
            updated=None, closed=None, merged=None, head="h%d"):
    return {
        "number": number, "url": "https://github.com/o/r/pull/%d" % number, "title": "PR %d" % number,
        "state": state, "isDraft": draft, "mergeable": mergeable, "headRefName": branch,
        "headRefOid": head % number if "%d" in head else head,
        "createdAt": iso_ago(5), "updatedAt": updated or iso_ago(1), "mergedAt": merged, "closedAt": closed,
        "commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": ci} if ci else None}}]},
        "files": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": [{"path": p} for p in paths]},
    }


def check_run(name, conclusion="FAILURE", workflow="Security Scan", status="COMPLETED", required=False):
    """(2026-12-18) 가짜 statusCheckRollup 검사 하나(GitHub Actions 의 CheckRun 꼴)."""
    n = {"__typename": "CheckRun", "name": name, "status": status,
         "conclusion": conclusion if status == "COMPLETED" else None,
         "checkSuite": {"workflowRun": {"workflow": {"name": workflow}} if workflow else None}}
    if required:
        n["isRequired"] = True
    return n


def tree_node(files, specs=None):
    """가짜 trees 응답: files {이름: 글}, specs {capability: blob oid}."""
    entries = [{"name": n, "type": "blob", "oid": "b-" + n, "object": {"text": t, "isBinary": False, "byteSize": len(t)}}
               for n, t in files.items()]
    if specs:
        entries.append({"name": "specs", "type": "tree", "oid": "t-specs", "object": {"entries": [
            {"name": cap, "type": "tree", "oid": "t-" + cap, "object": {"entries": [{"name": "spec.md", "type": "blob", "oid": b}]}}
            for cap, b in specs.items()]}})
    return {"entries": entries}


# ---- 가짜 시트 클라이언트 ---------------------------------------------------------------------------

class FakeSheets:
    def __init__(self):
        self.calls = []
        self.reads = []
        self.sheets = {}      # title → {"sheetId", "rowCount", "columnCount", "protected", "cells": {(r,c): v}}
        self.sid = None
        self.renders = []     # values_get 의 render 인자
        # (v1.3 domain_edit) 시트 파일: 주인 · 권한 목록(처음엔 도메인 보기 — 지금 운영 시트와 같음)
        self.owner = "owner@example.com"
        self.perms = [{"id": "p-owner", "type": "user", "role": "owner"},
                      {"id": "p-dom", "type": "domain", "role": "reader", "domain": "example.com", "allowFileDiscovery": False}]
        self.fail_protect = False

    def create(self, title, tabs):
        self.calls.append(("create", title, list(tabs)))
        self.sid = "sid-1"
        for i, t in enumerate(tabs):
            self.sheets[t] = {"sheetId": 100 + i, "rowCount": 1000, "columnCount": 26, "protected": False, "cells": {}}
        return self.sid, "https://docs.google.com/spreadsheets/d/sid-1/edit"

    def get_meta(self, sid):
        self.calls.append(("get_meta",))
        return {"sheets": [{"properties": {"sheetId": s["sheetId"], "title": t,
                                           "gridProperties": {"rowCount": s["rowCount"], "columnCount": s["columnCount"]}},
                            "protectedRanges": [{"protectedRangeId": s["sheetId"] * 10, "description": s.get("protectDesc"),
                                                 "warningOnly": False, "editors": {"users": list(s.get("editors") or [self.owner])}}]
                            if s["protected"] else []}
                           for t, s in self.sheets.items()]}

    def _by_id(self, sh_id):
        for s in self.sheets.values():
            if s["sheetId"] == sh_id:
                return s

    def batch_update(self, sid, requests):
        self.calls.append(("batch_update", [list(r)[0] for r in requests]))
        for r in requests:
            if ("addProtectedRange" in r or "updateProtectedRange" in r) and self.fail_protect:
                raise RuntimeError("Sheets API 400: 보호 실패(시험)")
            if "addProtectedRange" in r:
                pr = r["addProtectedRange"]["protectedRange"]
                sh = self._by_id(pr["range"]["sheetId"])
                sh["protected"], sh["protectDesc"] = True, pr.get("description")
                sh["editors"] = list((pr.get("editors") or {}).get("users") or [self.owner])
            if "updateProtectedRange" in r:
                pr = r["updateProtectedRange"]["protectedRange"]
                sh = self._by_id(pr["protectedRangeId"] // 10)
                sh["editors"] = list(pr["editors"]["users"])
            if "appendDimension" in r:
                a = r["appendDimension"]
                s = self._by_id(a["sheetId"])
                s["rowCount" if a["dimension"] == "ROWS" else "columnCount"] += a["length"]
            if "addSheet" in r:
                t = r["addSheet"]["properties"]["title"]
                self.sheets[t] = {"sheetId": 200 + len(self.sheets), "rowCount": 1000, "columnCount": 26,
                                  "protected": False, "cells": {}}

    @staticmethod
    def _parse(rng):
        m = re.match(r"^'(.+)'!([A-Z]+)(\d+)(?::([A-Z]+)(\d+)?)?$", rng)
        tab, r1 = m.group(1).replace("''", "'"), int(m.group(3))
        r2 = int(m.group(5)) if m.group(5) else None
        return tab, r1, r2

    @staticmethod
    def _col0(rng):
        """범위의 첫 칸 열 번호(A=1)."""
        letters = re.match(r"^'.+'!([A-Z]+)", rng).group(1)
        n = 0
        for ch in letters:
            n = n * 26 + ord(ch) - 64
        return n

    def values_batch_update(self, sid, data):
        self.calls.append(("values_batch_update", [r for r, _ in data]))
        for rng, vals in data:
            tab, r1, r2 = self._parse(rng)
            c1 = self._col0(rng)
            s = self.sheets[tab]
            assert r1 + len(vals) - 1 <= s["rowCount"], "격자 밖에 씀"
            for i, row in enumerate(vals):
                for j, v in enumerate(row):
                    s["cells"][(r1 + i, c1 + j)] = v

    def drive_owner(self, sid):
        self.calls.append(("drive_owner",))
        return self.owner

    def drive_permissions(self, sid):
        self.reads.append("permissions")
        return [dict(p) for p in self.perms]

    def drive_permission_create(self, sid, perm):
        self.calls.append(("drive_permission_create", dict(perm)))
        self.perms.append(dict(perm, id="p-%d" % len(self.perms)))
        return {"id": self.perms[-1]["id"]}

    def drive_permission_update(self, sid, perm_id, role):
        self.calls.append(("drive_permission_update", perm_id, role))
        for p in self.perms:
            if p["id"] == perm_id:
                p["role"] = role
        return {"id": perm_id, "role": role}

    def domain_role(self, domain="example.com"):
        return [p["role"] for p in self.perms if p.get("type") == "domain" and p.get("domain") == domain]

    def values_get(self, sid, rng, render=None):
        """읽기는 calls 가 아니라 reads 에(「바뀐 게 없으면 쓰지 않음」 시험이 쓰기만 세게)."""
        self.reads.append(rng)
        self.renders.append(render)
        tab, r1, _ = self._parse(rng)
        cells = self.sheets.get(tab, {}).get("cells", {})
        if not cells:
            return []
        nr = max(r for r, _ in cells)
        out = []
        for r in range(r1, nr + 1):
            row = [cells.get((r, c), "") for c in range(1, 8)]
            while row and row[-1] == "":
                row.pop()
            out.append(row)
        while out and not out[-1]:
            out.pop()
        return out

    def values_batch_clear(self, sid, ranges):
        self.calls.append(("values_batch_clear", list(ranges)))
        for rng in ranges:
            tab, r1, r2 = self._parse(rng)
            cells = self.sheets[tab]["cells"]
            for k in [k for k in cells if r1 <= k[0] <= r2]:
                del cells[k]

    def values_batch_get(self, sid, ranges):
        """(v1.13) 여러 범위(칸 글자 그대로 — 「'변경'!AF2:AF」)를 한 번에. 읽기는 reads 에."""
        def coln(letters):
            n = 0
            for ch in letters:
                n = n * 26 + ord(ch) - 64
            return n
        out = []
        for rng in ranges:
            self.reads.append(rng)
            m = re.match(r"^'(.+)'!([A-Z]+)(\d+)(?::([A-Z]+)(\d+)?)?$", rng)
            tab, c1, r1 = m.group(1).replace("''", "'"), coln(m.group(2)), int(m.group(3))
            c2 = coln(m.group(4) or m.group(2))
            cells = self.sheets.get(tab, {}).get("cells", {})
            if not cells:
                out.append([])
                continue
            nr = int(m.group(5)) if m.group(5) else max(r for r, _ in cells)
            rows = []
            for r in range(r1, nr + 1):
                row = [cells.get((r, c), "") for c in range(c1, c2 + 1)]
                while row and row[-1] == "":
                    row.pop()
                rows.append(row)
            while rows and not rows[-1]:
                rows.pop()
            out.append(rows)
        return out

    def append_event(self, *vals, tab="받은 사건"):
        """대시보드처럼 「받은 사건」(또는 (v1.22) tab="영업 받은 사건") A~E 한 줄 덧붙이기."""
        cells = self.sheets[tab]["cells"]
        r = max([k[0] for k in cells] + [1]) + 1
        for j, v in enumerate(vals):
            cells[(r, j + 1)] = v
        return r

    def values_batch_clear(self, sid, ranges):
        self.calls.append(("values_batch_clear", list(ranges)))
        for rng in ranges:
            tab, r1, r2 = self._parse(rng)
            s = self.sheets[tab]
            for k in list(s["cells"]):
                if k[0] >= r1 and (r2 is None or k[0] <= r2):
                    del s["cells"][k]

    def grid(self, tab):
        s = self.sheets[tab]["cells"]
        if not s:
            return []
        nr = max(r for r, _ in s)
        nc = max(c for _, c in s)
        rows = [[s.get((r, c), "") for c in range(1, nc + 1)] for r in range(1, nr + 1)]
        while rows and all(v == "" for v in rows[-1]):
            rows.pop()
        return rows


# ---- 가짜 openspec(archive 만) -------------------------------------------------------------------------

FAKE_OPENSPEC = r"""#!/usr/bin/env python3
import datetime, os, shutil, sys
args = sys.argv[1:]
log = os.environ.get("FAKE_OPENSPEC_LOG")
if log:
    with open(log, "a") as f:
        f.write(os.getcwd() + " " + " ".join(args) + "\n")
if os.environ.get("FAKE_OPENSPEC_FAIL"):
    print("Validation failed: x"); sys.exit(1)
assert args[0] == "archive" and "--yes" in args, args
name = args[1]
src = os.path.join("openspec", "changes", name)
date = os.environ.get("FAKE_OPENSPEC_DATE") or datetime.date.today().isoformat()
dst = os.path.join("openspec", "changes", "archive", "%s-%s" % (date, name))
os.makedirs(os.path.dirname(dst), exist_ok=True)
shutil.move(src, dst)
drop = os.environ.get("FAKE_OPENSPEC_DROP")   # 옮긴 뒤 archive 폴더에서 이 파일(상대 경로)을 잃은 것처럼 — 커밋 검사 시험
if drop:
    os.remove(os.path.join(dst, drop))
specs = os.path.join(dst, "specs")
if os.path.isdir(specs):
    for cap in sorted(os.listdir(specs)):
        t = os.path.join("openspec", "specs", cap, "spec.md")
        os.makedirs(os.path.dirname(t), exist_ok=True)
        with open(t, "a") as f:
            f.write(open(os.path.join(specs, cap, "spec.md")).read())
print("Change '%s' archived as '%s-%s'." % (name, date, name))
"""


def fake_openspec(root):
    return write_exe(os.path.join(root, "bin-openspec", "openspec"), FAKE_OPENSPEC)


class GitSandbox:
    """수집기가 부르는 git 이 사용자 전역 설정(서명 · 훅)을 읽지 않게."""

    def __init__(self, root):
        self.cfg = os.path.join(root, "gitconfig")
        with open(self.cfg, "w") as f:
            f.write("[user]\n\tname = t\n\temail = t@example.invalid\n[init]\n\tdefaultBranch = main\n"
                    "[protocol \"file\"]\n\tallow = always\n")
        self.saved = {}

    def __enter__(self):
        for k, v in (("GIT_CONFIG_GLOBAL", self.cfg), ("GIT_CONFIG_NOSYSTEM", "1")):
            self.saved[k] = os.environ.get(k)
            os.environ[k] = v
        return self

    def __exit__(self, *a):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
