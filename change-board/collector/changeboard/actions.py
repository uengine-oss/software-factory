"""2단계 — 「받은 사건」의 accept(검수 통과 = archive → 병합)와 drop(PR 닫기).

accept 는 상태 기계다. 1분 회차마다 한 걸음: check → archive → ci(→ 병합) → done, 원격 없는 저장소는
check → archive → merge → done, 코드 없는 change(main 에만)는 check → archive → done(원격 있는 저장소는
repos.json "direct_archive": true 일 때만 — 아니면 「채팅으로」 멈춤). 멈추면 stopped 이고
다시 시도하지 않는다(새 accept 사건이 다시 시작한다). (2026-12-25) 하나만 예외 — 병합 뒤 배포 실행이 성공 말고 끝나 멈춘 것은
같은 실행을 24시간 다시 보고, 다시 실행해 성공했으면 「post」 걸음으로 다시 연다(deploys.recheck · events.Processor._recheck_deploy).

뜻은 글에서 읽지 않는다 — PR · 브랜치 · 서브모듈 · change 폴더는 git · gh 의 구조로만 판단한다.
바꾸는 일(git commit · push · merge · gh pr merge/close · openspec archive)은 Ops 를 거치고, dry-run 이면
할 일로만 적고 멈춘다.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

from . import config, gitlocal, specmerge
from .github import (ARCHIVE_RE, CHANGES, GhError, GitHub, change_dirs_from_paths, ci_skip_note, ci_state,
                     fetch_ci_splits)

SPECS = "openspec/specs"
TERMINAL = ("done", "stopped")
# 코드 없는 change 를 원격 main 에 바로 푸시하는 것은 repos.json 의 "direct_archive": true 저장소만.
# main 병합 = 운영 배포인 저장소(main 병합이 곧 배포인 제품 저장소)에서 PR 없이 배포 CI 를 부르지 않게.
NO_DIRECT_MAIN = "실패: 코드 없는 change 는 채팅으로 — 이 저장소는 main 에 바로 올리지 않음"


class Stop(Exception):
    """멈춤 — 결과 글을 남기고 다시 시도하지 않는다."""


class Wait(Exception):
    """다음 회차에 다시(결과 글은 「진행 중 — …」)."""


class Planned(Exception):
    """dry-run: 바꾸는 일 앞에서 멈춤(할 일은 Ops.plan 에)."""


class Blocked(Exception):
    """(v1.11) 검수는 끝났는데 PR 이 충돌 · CI 실패 — 멈추지 않고 「blocked」 걸음에서 풀리기를 기다린다.
    reviewed = 검수가 통한 head(그 뒤 main 합치기 커밋만 더해지면 다시 검수하지 않는다)."""

    def __init__(self, why, reviewed):
        super().__init__(why)
        self.why, self.reviewed = why, reviewed


BLOCKED_WAIT = "진행 중 — 검수 끝 · %s — 풀리면 이어서 병합"     # % 까닭(충돌 — main 합치기 기다림 · CI 실패 — 고치기 기다림)
WHY_CONFLICT = "충돌 — main 합치기 기다림"
WHY_CI = "CI 실패 — 고치기 기다림"


def short(sha):
    return (sha or "")[:7]


def _last_line(text, n=160):
    lines = [x.strip() for x in (text or "").strip().splitlines() if x.strip()]
    return (lines[-1] if lines else "")[:n]


# ---- openspec archive 출력 읽기 ---------------------------------------------------------------------
# openspec archive 는 검증에 걸려 멈춰도 종료 코드 0 을 준다(@fission-ai/openspec 1.3.1 core/archive.js — 오류를 찍고
# return). 그래서 종료 코드 말고 출력에서 멈춤을 안다. 사람 말이 아니라 도구가 찍는 고정 영어 문구라 글자로 견준다.
#   Validation errors in change delta specs:                       ← change 의 delta 검증(그 뒤 「Validation failed.」)
#   Validation errors in rebuilt spec for <스펙> (will not write changes):   ← 본 스펙 + delta 를 합친 결과 검증
#     ✗ <오류>
#   <스펙> MODIFIED failed for header "…" - not found               ← 합치기 실패(그 뒤 「Aborted.」)
#   Aborted. No files were changed.
# 줄 머리로만 본다. openspec 판이 바뀌어 문구가 달라지면 여기를 고친다 — 그때도 _archive_in 의 「change 폴더가 남음」
# 검사가 마지막 방어선이다. review-request.sh 의 OPENSPEC_ABORT_MARKS 도 같은 글자(시험이 견준다).
OPENSPEC_ABORT_MARKS = ("Aborted", "Validation errors")
OPENSPEC_ERROR_MARK = "✗"
OPENSPEC_REBUILT_RE = re.compile(r"^Validation errors in rebuilt spec for ([^\s:(]+)")
OPENSPEC_SPEC_LIST_RE = re.compile(r"^\s+\S+: (update|create)$")   # 「Specs to update:」 아래 줄


def archive_abort_reason(out, n=160):
    """openspec archive 출력 → 멈춘 까닭 「<스펙>: <오류> · …」(n 자까지). 멈춘 신호가 없으면 None."""
    raw = [x.rstrip() for x in (out or "").splitlines()]
    lines = [x.strip() for x in raw if x.strip()]
    if not any(x.startswith(OPENSPEC_ABORT_MARKS) for x in lines):
        return None
    spec = next((m.group(1) for m in map(OPENSPEC_REBUILT_RE.match, lines) if m), None)
    errs = [x[len(OPENSPEC_ERROR_MARK):].strip() for x in lines if x.startswith(OPENSPEC_ERROR_MARK)]
    if not errs:
        # 합치기 실패: 오류 글(여러 줄일 수 있음)이 「Aborted」 바로 앞, 「Specs to update」 목록 뒤에 있다
        end = next((i for i, x in enumerate(raw) if x.strip().startswith("Aborted")), len(raw))
        i = end
        while i > 0 and raw[i - 1].strip() and not OPENSPEC_SPEC_LIST_RE.match(raw[i - 1]) \
                and not raw[i - 1].strip().startswith(("Specs to update", "Task status", "Warning:")):
            i -= 1
        errs = [x.strip() for x in raw[i:end] if x.strip()] or [lines[-1]]
    detail = " · ".join(dict.fromkeys(errs))
    return ("%s: %s" % (spec, detail) if spec else detail)[:n]


SPEC_TOOL = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "spec.py")


def story_caps(root, name):
    """이 change 가 고치는 스펙 가운데 Spec Kit 꼴(델타나 본 스펙)인 것 — tools/spec.py ours 와 같은 판단."""
    sdir, out = os.path.join(root, CHANGES, name, "specs"), []
    for cap in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
        texts = [read_text(os.path.join(d, cap, "spec.md")) for d in (sdir, os.path.join(root, SPECS))]
        if texts[0] is not None and any(specmerge.is_story(x or "") for x in texts):
            out.append(cap)
    return out


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


# ---- git · gh · openspec 호출 ---------------------------------------------------------------------

class Ops:
    """읽기는 늘 한다. 바꾸는 일은 dry-run 이면 plan 에 적고 Planned 를 던진다."""

    def __init__(self, gh=None, dry_run=False, log=None, cli=None):
        self.gh = gh or GitHub()
        self.dry_run = dry_run
        self.log = log or (lambda *a: None)
        self.plan = []
        self._cli = cli or self._run_cli

    # -- 읽기
    def git(self, args, cwd, check=True):
        return gitlocal.git(args, cwd, check=check)

    def git_rc(self, args, cwd):
        env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
        try:
            p = subprocess.run(["git", "-c", "core.quotepath=off"] + list(args), cwd=cwd, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=config.GIT_TIMEOUT)
        except (subprocess.TimeoutExpired, OSError) as e:
            raise gitlocal.GitError("git %s: %s" % (args[0], e))
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")

    def graphql(self, query, variables):
        return self.gh.graphql(query, variables)

    # -- (v1.6) 운영 반영(deploys.py)이 읽는 것
    def gh_json(self, args):
        """gh 읽기 명령(`gh run list … --json …`) → JSON."""
        rc, out, err = self._cli(args)
        if rc != 0:
            raise GhError("gh %s: %s" % (" ".join(args[:2]), _last_line(err or out)))
        import json
        return json.loads(out or "null")

    def http_get(self, url, limit=8_000_000, timeout=20):
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": "change-board-collector"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(limit).decode("utf-8", "replace")

    def cdp_alive(self, base):
        """운영 SQL 을 돌릴 Chrome(이 맥 설정 cdp — 원격 디버깅)이 떠 있는지 — /json/version 을 읽어 본다."""
        try:
            return bool(self.http_get(base.rstrip("/") + "/json/version", limit=65536, timeout=3))
        except Exception:
            return False

    # -- 바꾸기
    def planned(self, lines):
        """dry-run 이면 할 일을 적고 멈춘다. 아니면 아무것도 안 함."""
        if self.dry_run:
            self.plan += list(lines)
            raise Planned()

    def mut_git(self, args, cwd, what, timeout=None, fail=None):
        if self.dry_run:   # planned() 를 거치지 않은 길을 막는 마지막 안전장치
            raise Planned()
        try:
            return gitlocal.git(args, cwd, timeout=timeout)
        except gitlocal.GitError as e:
            # git 은 끝에 「hint: …」 안내를 붙인다 — 까닭은 그 앞 줄(2026-12-19 「hint: Disable this message …」만 남던 것)
            why = "\n".join(x for x in str(e).splitlines() if not x.strip().startswith("hint:"))
            raise Stop((fail or ("실패: %s 실패" % what)) + "(%s)" % _last_line(why or str(e)))

    def _run_cli(self, args, timeout=None):
        try:
            p = subprocess.run([shutil.which("gh") or "gh"] + list(args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=timeout or config.GH_TIMEOUT)
        except FileNotFoundError:
            return 127, "", "gh 를 찾을 수 없음"
        except subprocess.TimeoutExpired:
            return 124, "", "gh 시간 초과"
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")

    def mut_gh(self, args, what):
        if self.dry_run:
            raise Planned()
        rc, out, err = self._cli(args)
        if rc != 0:
            raise Stop("실패: %s 실패(%s)" % (what, _last_line(err or out)))
        return out

    # -- (v1.6) 운영 반영(deploys.py)이 바꾸는 것
    def mut_prod_sql(self, python, runner, path, ref, port=None):
        """CHROME_DEBUG_PORT=<port> run_prod_sql.py <SQL 파일> <project ref> --approved — 사람이 로그인해 둔 Chrome 의
        DB 콘솔 SQL 편집기로 실행. 사람이 대시보드에서 누른 Accept 가 그 승인이다(deploy.json 에 적힌 파일만). → (종료 코드, 출력)."""
        if self.dry_run:
            raise Planned()
        env = dict(os.environ)
        if port:
            env["CHROME_DEBUG_PORT"] = str(port)
        try:
            p = subprocess.run([python, runner, path, ref, "--approved"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=config.PROD_SQL_TIMEOUT, env=env)
        except subprocess.TimeoutExpired:
            return 124, "시간 초과(%d초)" % config.PROD_SQL_TIMEOUT
        except OSError as e:
            return 127, "실행할 수 없음(%s)" % e
        return p.returncode, p.stdout.decode("utf-8", "replace")

    def mut_cmd(self, args, cwd, what, timeout=None):
        if self.dry_run:
            raise Planned()
        try:
            p = subprocess.run(list(args), cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=timeout or config.DEPLOY_CMD_TIMEOUT)
        except (subprocess.TimeoutExpired, OSError) as e:
            raise Stop("실패: %s 실패(%s)" % (what, type(e).__name__))
        if p.returncode != 0:
            raise Stop("실패: %s 실패(%s)" % (what, _last_line(p.stdout.decode("utf-8", "replace"))))
        return p.stdout.decode("utf-8", "replace")

    def openspec_bin(self, *roots):
        if config.OPENSPEC_BIN:
            return config.OPENSPEC_BIN
        for r in roots:
            if r:
                p = os.path.join(r, "node_modules", ".bin", "openspec")
                if os.access(p, os.X_OK):
                    return p
        return shutil.which("openspec")

    def mut_openspec_archive(self, name, cwd, repo_root=None):
        if self.dry_run:
            raise Planned()
        exe = self.openspec_bin(cwd, repo_root)
        if not exe:
            raise Stop("실패: openspec CLI 를 찾을 수 없음")
        cmd = [exe, "archive", name, "--yes"]
        if story_caps(cwd, name):             # Spec Kit 꼴은 CLI 가 이야기 · 가정을 버린다 — 우리 도구가 합치고 폴더만 CLI 가 옮긴다
            cmd = [sys.executable, SPEC_TOOL, "archive", name, "--root", cwd]
        try:
            p = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=config.OPENSPEC_TIMEOUT,
                               env=dict(os.environ, NO_COLOR="1", CI="1", CHANGEBOARD_OPENSPEC=exe))
        except subprocess.TimeoutExpired:
            raise Stop("실패: openspec archive 시간 초과")
        out = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        why = archive_abort_reason(out)       # 종료 코드 0 이어도 검증에 걸려 멈췄을 수 있다
        if why:
            raise Stop("실패: archive 검증 — %s" % why)
        if p.returncode != 0:
            raise Stop("실패: openspec archive 실패(%s)" % _last_line(out))
        return out


# ---- GitHub 읽기(지금 상태) -----------------------------------------------------------------------

PR_LIVE = """# cb:prlive
query($owner: String!, $name: String!, $number: Int!) { repository(owner: $owner, name: $name) {
  pullRequest(number: $number) { number url state isDraft mergeable headRefName headRefOid baseRefName baseRefOid
    mergeCommit { oid } commits(last: 1) { nodes { commit { oid statusCheckRollup { state } } } } } } }"""

PR_FILES = """# cb:prfiles
query($owner: String!, $name: String!, $number: Int!, $after: String) { repository(owner: $owner, name: $name) {
  pullRequest(number: $number) { files(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes { path } } } } }"""

REPO_INFO = """# cb:repoinfo
query($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {
  defaultBranchRef { name target { oid } } } }"""

SUB_INFO = """# cb:subinfo
query($owner: String!, $name: String!, $oid: GitObjectID!) { repository(owner: $owner, name: $name) {
  defaultBranchRef { name } object(oid: $oid) { oid } } }"""

SUB_COMPARE = """# cb:compare
query($owner: String!, $name: String!, $ref: String!, $head: String!) { repository(owner: $owner, name: $name) {
  ref(qualifiedName: $ref) { compare(headRef: $head) { status } } } }"""

OBJ_SEL = "... on Tree { entries { name type oid } } ... on Blob { text }"


def _owner_name(repo):
    return repo.split("/", 1)


def pr_live(ops, repo, number):
    owner, name = _owner_name(repo)
    d = ops.graphql(PR_LIVE, {"owner": owner, "name": name, "number": int(number)})
    p = ((d.get("repository") or {}).get("pullRequest"))
    if not p:
        raise GhError("PR 을 읽을 수 없음: %s#%s" % (repo, number))
    return {"number": p["number"], "url": p.get("url"), "state": p.get("state"), "draft": bool(p.get("isDraft")),
            "mergeable": p.get("mergeable"), "branch": p.get("headRefName"), "head": p.get("headRefOid"),
            "base": p.get("baseRefName"), "baseOid": p.get("baseRefOid"),
            "mergeOid": (p.get("mergeCommit") or {}).get("oid"), "ci": ci_state(p)}


def commits_beyond_merges(ops, repo, base_oid, reviewed, head):
    """(v1.11) 검수한 head 뒤로 더해진 「이 가지만의」 커밋 가운데 main 합치기가 아닌 것(부모가 하나) → [sha].
    가지만의 커밋 = compare(base...x) 의 커밋(main 에서 온 것은 빠진다). 새 head 의 것에서 검수한 head 의 것을 뺀다."""
    def own(x):
        d = ops.gh_json(["api", "repos/%s/compare/%s...%s" % (repo, base_oid, x)])
        return {c["sha"]: len(c.get("parents") or []) for c in (d or {}).get("commits") or []}
    new, old = own(head), own(reviewed)
    if not new and not old:
        raise GhError("compare 를 읽을 수 없음")
    seen = {k.lower() for k in old}
    return [sha for sha, n in new.items() if sha.lower() not in seen and n < 2]


def pr_paths(ops, repo, number, max_pages=30):
    """PR 자신의 diff(갈라진 곳 기준)가 건드린 파일 — main 을 병합해 들어온 것은 들지 않는다."""
    owner, name = _owner_name(repo)
    paths, cursor = [], None
    for _ in range(max_pages):
        d = ops.graphql(PR_FILES, {"owner": owner, "name": name, "number": int(number), "after": cursor})
        f = (((d.get("repository") or {}).get("pullRequest") or {}).get("files")) or {}
        paths += [x["path"] for x in (f.get("nodes") or [])]
        pi = f.get("pageInfo") or {}
        if not pi.get("hasNextPage"):
            return paths
        cursor = pi.get("endCursor")
    raise GhError("PR 파일 목록이 너무 김")


def repo_info(ops, repo):
    owner, name = _owner_name(repo)
    d = ops.graphql(REPO_INFO, {"owner": owner, "name": name})
    r = (d.get("repository") or {}).get("defaultBranchRef") or {}
    return r.get("name"), (r.get("target") or {}).get("oid")


def objects(ops, repo, exprs):
    """["<rev>:<경로>", …] → {식: {"entries": [...]} | {"text": 글} | None}."""
    exprs = list(dict.fromkeys(exprs))
    if not exprs:
        return {}
    res = ops.gh._aliased(repo, "objects", [(e, e) for e in exprs],
                          lambda e: "object(expression: %s) { %s }" % (_gql_str(e), OBJ_SEL))
    return {k: v for k, v in res.items()}


def _gql_str(s):
    import json
    return json.dumps(s, ensure_ascii=False)


def _entries(obj):
    return (obj or {}).get("entries") or []


# ---- 서브모듈 ----------------------------------------------------------------------------------------

def parse_gitmodules(text):
    """.gitmodules(git config 꼴) → [{"name","path","url","branch"}] — git 이 읽는다."""
    tmpdir = tempfile.mkdtemp(prefix="cb-gm-")
    try:
        f = os.path.join(tmpdir, "gitmodules")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(text)
        out = gitlocal.git(["config", "-f", f, "-z", "--list"], tmpdir, check=False)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    mods = {}
    for ent in out.split("\0"):
        if not ent or "\n" not in ent:
            continue
        key, val = ent.split("\n", 1)
        if not key.startswith("submodule."):
            continue
        name, var = key[len("submodule."):].rsplit(".", 1)
        mods.setdefault(name, {"name": name})[var] = val
    return [m for m in mods.values() if m.get("path")]


def github_repo_of(url, super_repo):
    """서브모듈 url → GitHub owner/name(아니면 None). 상대 경로(../x.git)는 상위 저장소 기준."""
    u = (url or "").strip()
    if not u:
        return None
    if u.startswith("./") or u.startswith("../"):
        base = urllib.parse.urljoin("https://github.com/%s/" % super_repo, u)
        u = base
    m = re.match(r"^[\w.-]+@github\.com:(.+)$", u)   # scp 꼴 git@github.com:o/n.git
    if m:
        path = m.group(1)
    else:
        p = urllib.parse.urlparse(u)
        if (p.hostname or "").lower() != "github.com":
            return None
        path = p.path
    parts = [x for x in path.strip("/").split("/") if x]
    if len(parts) < 2:
        return None
    name = parts[1][:-4] if parts[1].endswith(".git") else parts[1]
    return "%s/%s" % (parts[0], name)


def submodule_blockers(ops, repo, head, base_oid):
    """PR head 가 바꾼 서브모듈 포인터 가운데, 그 서브모듈 저장소의 추적 브랜치(.gitmodules branch,
    없으면 기본 브랜치)에 아직 들어 있지 않은 것 → ["owner/name 1a2b3c4", …]."""
    gm = objects(ops, repo, ["%s:.gitmodules" % head]).get("%s:.gitmodules" % head)
    text = (gm or {}).get("text")
    if not text:
        return []
    mods = parse_gitmodules(text)
    if not mods:
        return []

    def parent(p):
        return p.rsplit("/", 1)[0] if "/" in p else ""

    exprs = []
    for m in mods:
        for oid in (head, base_oid):
            if oid:
                exprs.append("%s:%s" % (oid, parent(m["path"])))
    got = objects(ops, repo, exprs)

    def gitlink(oid, path):
        if not oid:
            return None
        base = path.rsplit("/", 1)[-1]
        for e in _entries(got.get("%s:%s" % (oid, parent(path)))):
            if e.get("name") == base and e.get("type") == "commit":
                return e.get("oid")
        return None

    blockers = []
    for m in mods:
        hg = gitlink(head, m["path"])
        if not hg or hg == gitlink(base_oid, m["path"]):
            continue
        sub = github_repo_of(m.get("url"), repo)
        if not sub:
            blockers.append("%s %s" % (m.get("url") or m["path"], short(hg)))
            continue
        owner, name = _owner_name(sub)
        info = ops.graphql(SUB_INFO, {"owner": owner, "name": name, "oid": hg}).get("repository") or {}
        if not info.get("object"):
            blockers.append("%s %s" % (sub, short(hg)))   # 그 저장소에 아직 올라가지도 않은 커밋
            continue
        br = m.get("branch")
        if not br or br == ".":
            br = (info.get("defaultBranchRef") or {}).get("name") or "main"
        d = ops.graphql(SUB_COMPARE, {"owner": owner, "name": name, "ref": "refs/heads/" + br, "head": hg})
        status = ((((d.get("repository") or {}).get("ref") or {}).get("compare")) or {}).get("status")
        if status not in ("IDENTICAL", "BEHIND"):
            blockers.append("%s %s" % (sub, short(hg)))
    return blockers


# ---- 이 맥의 작업 트리 ---------------------------------------------------------------------------

def status_paths(ops, wt, pathspec=None):
    args = ["status", "--porcelain=v1", "-z", "-uall", "--no-renames"]
    if pathspec:
        args += ["--"] + list(pathspec)
    return gitlocal._parse_status_z(ops.git(args, wt))


def ignored_files(ops, wt, pathspec):
    """무시된(.gitignore · info/exclude · 전역 excludes) 미추적 파일 하나하나 — `git status` 에는 안 나온다.
    (2026-12-19) web 는 .gitignore 가 openspec/* · openspec/specs/* 를 무시하고 허용 목록만 추적한다."""
    out = ops.git(["ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--"] + list(pathspec), wt)
    return [p for p in out.split("\0") if p]


def find_worktree(cfg, branch):
    for rp in cfg["paths"]:
        if not os.path.isdir(rp):
            continue
        for w in gitlocal.list_worktrees(rp):
            if w["branch"] == branch:
                return w["path"]
    return None


def tmp_worktree_path(key):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key.replace("/", "__"))
    return os.path.join(config.tmp_worktrees_dir(), safe)


# ---- 상태 기계 --------------------------------------------------------------------------------------

class AcceptMachine:
    """accept 하나 = 상태 dict 하나(actions.json 에 key 로). advance() 가 한 걸음."""

    def __init__(self, ops, repos, changes, now=None, log=None):
        self.ops = ops
        self.repos = {r["short"]: r for r in repos}
        self.changes = {c["key"]: c for c in changes}
        self.now = now or time.time()
        self.log = log or (lambda *a: None)
        self.actions = {}       # 진행 중인 모든 accept(key → 상태) — 대시보드를 한 번에 하나씩 게시하려고 본다(Processor 가 채움)

    # -- 만들기
    def new(self, key, fp, head_seen=None):
        short_, _, name = key.partition("/")
        return {"kind": "accept", "key": key, "fp": fp, "short": short_, "name": name, "headSeen": head_seen,
                "mode": None, "step": "check", "result": "진행 중 — 확인", "startedAt": self.now,
                "stepAt": self.now, "at": self.now, "errors": 0}

    # -- 한 걸음
    def advance(self, a):
        """한 걸음 간다. → 바뀐 a(같은 dict). dry-run 이면 Planned 를 밖으로 던진다."""
        if a["step"] in TERMINAL:
            return a
        step = a["step"]
        try:
            if a["mode"] is None:
                self._decide_mode(a)
            getattr(self, "_%s_%s" % (a["mode"], step))(a)
            started = any(it.get("state", "todo") != "todo" for it in ((a.get("deploy") or {}).get("items") or []))
            if step == "check" and a["step"] not in ("check", "blocked") + TERMINAL and not started:
                # (v1.6) deploy.json · 이 맥 설정 확인(바꾸지 않음) — 틀리면 archive 전에 멈춤.
                # (v1.11) blocked 에서 풀려 확인을 다시 할 때 이미 시작한 반영(운영 SQL …)은 다시 고정하지 않는다.
                self._deploy_prepare(a)
            a["errors"] = 0
        except Wait as w:
            self._set(a, step, str(w))
            a["errors"] = 0
        except Blocked as b:                # (v1.11) 검수 끝 · 충돌 · CI 실패 → 멈추지 않고 기다림
            if step != "blocked":
                a["reviewedHead"], a["blockedAt"] = b.reviewed, self.now
                self._cleanup_tmp(a)        # 임시 작업 트리는 풀린 뒤 확인에서 다시 만든다
            self._set(a, "blocked", BLOCKED_WAIT % b.why)
            a["errors"] = 0
        except Stop as s:
            self._set(a, "stopped", str(s))
            self._cleanup_tmp(a)
        except (GhError, gitlocal.GitError) as e:
            a["errors"] = a.get("errors", 0) + 1
            self.log("accept %s 읽기 오류(%d번째): %s" % (a["key"], a["errors"], str(e)[:200]))
            if a["errors"] >= config.READ_ERROR_LIMIT:
                self._set(a, "stopped", "실패: 읽기 오류가 이어짐(%s)" % _last_line(str(e), 100))
                self._cleanup_tmp(a)
        return a

    def _set(self, a, step, result):
        if step != a["step"]:
            a["stepAt"] = self.now
        if result != a.get("result") or step != a["step"]:
            a["at"] = self.now
        a["step"], a["result"] = step, result

    # -- 어떤 길인지
    def _decide_mode(self, a):
        cfg = self.repos.get(a["short"])
        if not cfg or not a["name"]:
            raise Stop("모르는 key")
        c = self.changes.get(a["key"])
        if c is None:
            raise Stop("실패: 보드에 없는 change")
        a["repo"] = cfg["repo"]
        pr = c.get("pr") or {}
        srcs = c.get("sources") or []
        if cfg["repo"]:
            if pr.get("state") == "OPEN" and pr.get("number"):
                a["mode"], a["pr"] = "pr", pr["number"]
            elif "main" in srcs and not c.get("archivedAt") and c.get("stage") != "종료":
                if not cfg.get("direct_archive"):
                    raise Stop(NO_DIRECT_MAIN)
                a["mode"] = "main"
            else:
                raise Stop("실패: 열린 PR 이 없음")
        else:
            rp = cfg["paths"][0] if cfg["paths"] else None
            if not rp or not os.path.isdir(rp):
                raise Stop("실패: 저장소 경로 없음")
            base = gitlocal.base_ref(rp, False)[0] or "main"
            a["base"] = base
            w = c.get("where") or {}
            if w.get("worktree") and w.get("branch") and w["branch"] != base:
                a["mode"], a["branch"], a["worktree"] = "local", w["branch"], w["worktree"]
            elif "main" in srcs and not c.get("archivedAt"):
                a["mode"] = "main"
            else:
                raise Stop("실패: 병합할 브랜치가 없음")

    # ================= PR 이 있는 저장소 =================
    def _pr_live_checked(self, a, expect_head):
        live = pr_live(self.ops, a["repo"], a["pr"])
        if live["state"] == "MERGED":
            raise Stop("실패: PR 이 이미 병합됨")
        if live["state"] != "OPEN":
            raise Stop("실패: PR 이 닫힘")
        if live["draft"]:
            raise Stop("실패: PR 이 초안")
        if expect_head and live["head"] != expect_head:
            raise Stop("실패: head 가 바뀜(확인한 것 %s · 지금 %s)" % (short(expect_head), short(live["head"])))
        return live

    def _wait_mergeable(self, a, live, since, reviewed=None):
        if live["mergeable"] == "CONFLICTING":
            raise Blocked(WHY_CONFLICT, reviewed or live["head"])
        if live["mergeable"] != "MERGEABLE":
            if self.now - since > config.MERGEABLE_WAIT_SEC:
                raise Stop("실패: 병합 가능 여부를 알 수 없음(%s)" % (live["mergeable"] or "?"))
            raise Wait("진행 중 — GitHub 이 병합 가능 여부를 계산하는 중")

    def _pr_check(self, a):
        live = self._pr_live_checked(a, None)
        a["branch"], a["base"], a["url"] = live["branch"], live["base"], live["url"]
        reviewed = a.get("headSeen") or live["head"]
        self._wait_mergeable(a, live, a["startedAt"], reviewed)
        self._ci_preexisting(a, live)
        if live["ci"] == "FAILURE":
            raise Blocked(WHY_CI, reviewed)
        if live["ci"] == "PENDING":
            if self.now - a["startedAt"] > config.ACCEPT_CI_TIMEOUT_SEC:
                raise Stop("실패: CI 시간 초과(60분)")
            raise Wait("진행 중 — 확인: CI 기다림")
        seen = (a.get("headSeen") or "").lower()
        if seen and not (live["head"] or "").lower().startswith(seen):
            raise Stop("실패: head 가 바뀜(검수한 것 %s · 지금 %s)" % (seen[:7], short(live["head"])))
        blockers = submodule_blockers(self.ops, a["repo"], live["head"], live["baseOid"])
        if blockers:
            raise Stop("먼저 병합 필요: " + " · ".join(blockers))
        head = live["head"]
        a["head"], a["hadChecks"] = head, live["ci"] is not None
        # 이 PR 의 diff 에 이 change 가 있고, 다른 change 를 함께 병합하지 않는지(한 PR · 여러 change)
        dirs = change_dirs_from_paths(pr_paths(self.ops, a["repo"], a["pr"]))
        if a["name"] not in dirs:
            raise Stop("실패: PR #%s 의 diff 에 이 change 가 없음" % a["pr"])
        # change 폴더가 PR head 에서 어디 있나(PR 안에서 archive 까지 하는 저장소도 있다)
        act, arch = "%s:%s/%s" % (head, CHANGES, a["name"]), "%s:%s/archive" % (head, CHANGES)
        base_ch = "%s:%s" % (live["baseOid"], CHANGES)
        base_arch = base_ch + "/archive"
        got = objects(self.ops, a["repo"], [act, arch, base_ch, base_arch])
        on_base = {e["name"] for e in _entries(got.get(base_ch)) if e.get("type") == "tree" and e["name"] != "archive"}
        ended = {"%s/archive/%s" % (CHANGES, e["name"]) for e in _entries(got.get(base_arch)) if e.get("type") == "tree"}
        # 다른 change = 이 PR 이 열린 change 폴더를 고치거나, main 에 없던 change 를 들여옴(archive 로 들여와도).
        # main 에 이미 있는 change 를 archive 로 옮기기만 하는 것과, main 에서 이미 끝난 change 의 기록(archive 폴더)을
        # 후속 change 가 고치는 것은 괜찮다 — 새로 함께 병합되는 change 가 아니다(12-29 #347).
        others = sorted(n for n, cd in dirs.items()
                        if n != a["name"] and (not cd["archived"] or (n not in on_base and cd["dir"] not in ended)))
        if others:
            raise Stop("실패: PR #%s 에 다른 change 도 있음(%s) — 한 PR 의 여러 change 는 채팅으로" % (
                a["pr"], ", ".join("%s/%s" % (a["short"], n) for n in others)))
        if got.get(act):
            wt = find_worktree(self.repos[a["short"]], live["branch"])
            if wt:
                local = self.ops.git(["rev-parse", "HEAD"], wt).strip()
                if local != head:
                    self._no_outside_dirt(a, wt)
                    self._catch_up(a, wt, local, head, live["branch"])
                self._no_outside_dirt(a, wt)
            a["worktree"], a["tmp"] = wt, wt is None
            self._set(a, "archive", "진행 중 — 확인 끝 · archive 할 차례")
            return
        dated = sorted(e["name"] for e in _entries(got.get(arch))
                       if e.get("type") == "tree" and ARCHIVE_RE.match(e["name"])
                       and ARCHIVE_RE.match(e["name"]).group(2) == a["name"])
        if not dated:
            raise Stop("실패: PR head 에 change 폴더가 없음")
        a["archiveDir"] = "%s/archive/%s" % (CHANGES, dated[-1])
        a["archivedInBranch"] = True
        self._set(a, "ci", "진행 중 — 확인 끝 · PR 안에서 이미 archive · 병합할 차례")

    def _pr_blocked(self, a):
        """(v1.11) 검수 끝 · 병합 실패 — 충돌이 풀리고(main 합치기) CI 가 통하면 확인부터 다시. 검수한 head 뒤로
        main 합치기 커밋(부모 둘)만 더해졌으면 다시 검수하지 않는다. 다른 커밋이 더해졌으면 멈춘다(다시 검수)."""
        live = pr_live(self.ops, a["repo"], a["pr"])
        if live["state"] == "MERGED":
            raise Stop("실패: PR 이 이미 병합됨")
        if live["state"] != "OPEN":
            raise Stop("실패: PR 이 닫힘")
        if live["draft"]:
            raise Stop("실패: PR 이 초안")
        a["branch"], a["base"], a["url"] = live["branch"], live["base"], live["url"]
        since = a.get("blockedAt") or a["stepAt"]
        if self.now - since > config.BLOCKED_WAIT_SEC:
            raise Stop("실패: 병합 실패가 %d일 동안 풀리지 않음 — 다시 Accept" % (config.BLOCKED_WAIT_SEC // 86400))
        reviewed = a.get("reviewedHead") or a.get("headSeen") or live["head"]
        if live["mergeable"] == "CONFLICTING":
            raise Blocked(WHY_CONFLICT, reviewed)
        if live["mergeable"] != "MERGEABLE":
            raise Wait(BLOCKED_WAIT % "GitHub 이 병합 가능 여부를 계산하는 중")
        self._ci_preexisting(a, live)
        if live["ci"] == "FAILURE":
            raise Blocked(WHY_CI, reviewed)
        if live["ci"] == "PENDING":
            raise Wait(BLOCKED_WAIT % "main 을 합친 head 의 CI 기다림")
        head = live["head"] or ""
        if not head.lower().startswith((reviewed or "").lower()):
            extra = commits_beyond_merges(self.ops, a["repo"], live["baseOid"], reviewed, head)
            if extra:
                raise Stop("실패: 검수 뒤 main 합치기 말고 커밋 %d개가 더해짐(%s) — 다시 검수" % (
                    len(extra), " · ".join(short(x) for x in extra[:3])))
        a["headSeen"], a["startedAt"] = head, self.now     # 검수가 통한 head 를 main 합친 head 로 — 확인부터 다시
        a.pop("head", None)
        self._set(a, "check", "진행 중 — 병합 실패가 풀림(%s) · 확인부터 다시" % short(head))

    def _ci_preexisting(self, a, live):
        """(2026-12-18 · 사용자 「병합은 진행 + 보안 change 따로」) CI 실패가 모두 기준 가지에서도 같은 이름으로 실패하는 검사
        (원래 깨진 검사)면 막지 않는다 — live["ci"] 를 그 검사를 뺀 상태(SUCCESS · PENDING)로 바꾸고 이름을 a["ciSkipped"] 에
        남긴다(끝 결과 글에 「CI: main 에서도 실패하는 검사 N개(…)는 이 PR 탓이 아니라 건너뜀」). PR 에서만 새로 실패한 검사 ·
        필수 검사가 있거나 기준 가지 쪽을 모르면(읽기 실패 · 기록 없음) 그대로 둔다(지금처럼 막음)."""
        if live["ci"] == "SUCCESS":
            a.pop("ciSkipped", None)
            a.pop("ciBase", None)
        if live["ci"] != "FAILURE" or not live.get("head"):
            return
        base = live.get("base") or a.get("base") or "main"
        try:
            sp = fetch_ci_splits(self.ops.graphql, a["repo"], [(live["number"], live["head"], base)]).get(live["number"])
        except Exception as e:      # GhError · 뜻밖의 응답 꼴 — 모름이면 막는 쪽(읽기 오류로 세지 않는다)
            self.log("accept %s: 기준 가지 CI 를 읽지 못함 — CI 실패로 둠(%s)" % (a["key"], str(e)[:160]))
            return
        if not sp or not sp["skipped"] or sp["state"] == "FAILURE":
            return
        live["ci"] = sp["state"]
        if a.get("ciSkipped") != sp["skipped"]:
            self.log("accept %s: %s" % (a["key"], ci_skip_note(sp["skipped"], base, n=10)))
        a["ciSkipped"], a["ciBase"] = sp["skipped"], base

    def _catch_up(self, a, wt, local, head, branch):
        """(2026-12-08) 이 맥 작업 트리가 PR head 보다 뒤처지기만 했으면(다른 작업 트리에서 main 합치기를 push 한 경우 —
        v1.11 병합 실패 풀기) 앞으로 감고 이어 간다. 이 맥에만 있는 커밋이 있으면(갈라짐) 예전처럼 멈춘다 — 그 커밋은
        검수하지 않은 것이고 지우면 안 된다. change 폴더 안의 미커밋 기록은 그대로 둔다(archive 커밋에 함께 들어감)."""
        differ = "실패: 작업 트리가 PR head 와 다름(이 맥 %s · PR %s)" % (short(local), short(head))
        self.ops.planned([
            "git -C %s fetch origin %s" % (wt, branch),
            "git -C %s merge --ff-only %s   (작업 트리가 뒤처지기만 했을 때 — 갈라졌으면 멈춤)" % (wt, short(head)),
        ])
        self.ops.mut_git(["fetch", "origin", branch], wt, "가져오기", timeout=180)
        rc, _, _ = self.ops.git_rc(["merge-base", "--is-ancestor", local, head], wt)
        if rc != 0:
            raise Stop(differ)
        self.ops.mut_git(["merge", "--ff-only", head], wt, "앞으로 감기", fail=differ + " — 앞으로 감기 거절")
        if self.ops.git(["rev-parse", "HEAD"], wt).strip() != head:
            raise Stop(differ)
        self.log("accept %s: 작업 트리를 PR head 로 앞으로 감음(%s → %s)" % (a["key"], short(local), short(head)))

    def _no_outside_dirt(self, a, wt):
        cdir = "%s/%s/" % (CHANGES, a["name"])
        outside = [p for p in status_paths(self.ops, wt) if not p.startswith(cdir)]
        if outside:
            raise Stop("작업 트리에 미커밋 — change 밖 %d개" % len(outside))

    def _pr_archive(self, a):
        self._pr_live_checked(a, a["head"])
        cfg = self.repos[a["short"]]
        root = cfg["paths"][0]
        if a.get("tmp"):
            wt = tmp_worktree_path(a["key"])
            self.ops.planned([
                "git -C %s fetch origin %s" % (root, a["branch"]),
                "git -C %s worktree add --detach %s %s   (임시 작업 트리)" % (root, wt, short(a["head"])),
            ] + self._archive_plan(a, wt) + ["git -C %s push origin HEAD:refs/heads/%s   (force 없음)" % (wt, a["branch"])])
            self._make_tmp(a, root, wt, a["branch"], a["head"])
        else:
            wt = a["worktree"]
            self.ops.planned(self._archive_plan(a, wt) +
                             ["git -C %s push origin HEAD:refs/heads/%s   (force 없음)" % (wt, a["branch"])])
            if self.ops.git(["rev-parse", "HEAD"], wt).strip() != a["head"]:
                raise Stop("실패: 작업 트리 HEAD 가 바뀜")
        dated, sha = self._archive_in(a, wt, root)
        self.ops.mut_git(["push", "origin", "HEAD:refs/heads/%s" % a["branch"]], wt, "푸시", timeout=180, fail="실패: 푸시 거절")
        a["archiveDir"], a["head"], a["pushedAt"] = dated, sha, self.now
        self._set(a, "ci", "진행 중 — archive 커밋 %s 푸시 · CI 기다림" % short(sha))

    def _pr_ci(self, a):
        live = pr_live(self.ops, a["repo"], a["pr"])
        if live["state"] == "MERGED" and live["head"] == a["head"]:
            a["mergeSha"] = live["mergeOid"]
            self._finish(a, "병합됨 %s · archive %s" % (short(live["mergeOid"]), a.get("archiveDir")))
            return
        live = self._pr_live_checked(a, a["head"])
        since = a.get("pushedAt") or a["stepAt"]
        self._ci_preexisting(a, live)
        if live["ci"] == "FAILURE":
            raise Blocked(WHY_CI, a["head"])
        # (v1.17 · 2026-12-10) 검수한 head 에 검사가 있었어도 archive 커밋(openspec 만)은 경로 거르기로 검사가 안 붙을 수 있다 —
        # 검사가 붙기를 CI_APPEAR_SEC 까지만 기다리고, 그때까지 하나도 없으면 「검사 없음」으로 보고 이어 간다.
        if live["ci"] == "PENDING" or (live["ci"] is None and (
                (a.get("pushedAt") and self.now - a["pushedAt"] < config.PUSH_SETTLE_SEC)
                or (a.get("hadChecks") and self.now - since < config.CI_APPEAR_SEC))):
            if self.now - since > config.ACCEPT_CI_TIMEOUT_SEC:
                raise Stop("실패: CI 시간 초과(60분)")
            raise Wait("진행 중 — CI 기다림(%s)" % short(a["head"]))
        self._wait_mergeable(a, live, since, a["head"])
        if self._deploy_gate(a, "ci"):        # (v1.6) 병합 전 반영(운영 SQL …)이 남았으면 그것부터
            return
        self.ops.planned(["gh pr merge %s -R %s --merge --match-head-commit %s" % (a["pr"], a["repo"], a["head"])])
        self.ops.mut_gh(["pr", "merge", str(a["pr"]), "-R", a["repo"], "--merge", "--match-head-commit", a["head"]],
                        "병합")
        merged = None
        try:
            merged = pr_live(self.ops, a["repo"], a["pr"])
        except GhError:
            pass
        a["mergeSha"] = (merged or {}).get("mergeOid")
        self._finish(a, "병합됨 %s · archive %s" % (short((merged or {}).get("mergeOid")) or "?", a.get("archiveDir")))

    # ================= 원격 없는 저장소: 로컬 병합 =================
    def _main_checkout(self, a):
        cfg = self.repos[a["short"]]
        root = cfg["paths"][0]
        rc, out, _ = self.ops.git_rc(["symbolic-ref", "--short", "-q", "HEAD"], root)
        if out.strip() != a["base"]:
            raise Stop("실패: main 체크아웃(%s)이 %s 가 아님" % (root, a["base"]))
        return root

    def _local_check(self, a):
        wt = a["worktree"]
        if not wt or not os.path.isdir(wt):
            raise Stop("실패: 작업 트리 없음")
        rc, out, _ = self.ops.git_rc(["symbolic-ref", "--short", "-q", "HEAD"], wt)
        if out.strip() != a["branch"]:
            raise Stop("실패: 작업 트리 브랜치가 %s 가 아님" % a["branch"])
        head = self.ops.git(["rev-parse", "HEAD"], wt).strip()
        seen = (a.get("headSeen") or "").lower()
        if seen and not head.startswith(seen):
            raise Stop("실패: head 가 바뀜(검수한 것 %s · 지금 %s)" % (seen[:7], short(head)))
        self._no_outside_dirt(a, wt)
        root = self._main_checkout(a)
        dirty = status_paths(self.ops, root)
        if dirty:
            raise Stop("작업 트리에 미커밋 — main 체크아웃 %d개" % len(dirty))
        rc, _, err = self.ops.git_rc(["merge-tree", "--write-tree", "--quiet", a["base"], head], root)
        if rc == 129:
            # git 2.38 · 2.39(데비안 12 등)는 --quiet 를 모른다 — 출력만 버리고 같은 종료 코드(0 깨끗 · 1 충돌)를 본다
            rc, _, err = self.ops.git_rc(["merge-tree", "--write-tree", a["base"], head], root)
        if rc == 129:
            raise Stop("실패: git 2.38 이상이 필요함(merge-tree --write-tree)")
        if rc == 1:
            raise Stop("실패: 충돌")
        if rc != 0:
            raise gitlocal.GitError("merge-tree: %s" % _last_line(err))
        a["head"] = head
        if os.path.isdir(os.path.join(wt, CHANGES, a["name"])):
            self._set(a, "archive", "진행 중 — 확인 끝 · archive 할 차례")
        else:
            dated = self._archived_in_tree(wt, a["name"])
            if not dated:
                raise Stop("실패: 브랜치에 change 폴더가 없음")
            a["archiveDir"], a["archivedInBranch"] = dated, True
            self._set(a, "merge", "진행 중 — 확인 끝 · 브랜치 안에서 이미 archive · 병합할 차례")

    def _archived_in_tree(self, wt, name):
        adir = os.path.join(wt, CHANGES, "archive")
        if not os.path.isdir(adir):
            return None
        hits = sorted(d for d in os.listdir(adir) if ARCHIVE_RE.match(d) and ARCHIVE_RE.match(d).group(2) == name)
        return "%s/archive/%s" % (CHANGES, hits[-1]) if hits else None

    def _local_archive(self, a):
        wt = a["worktree"]
        root = self.repos[a["short"]]["paths"][0]
        self.ops.planned(self._archive_plan(a, wt))
        if self.ops.git(["rev-parse", "HEAD"], wt).strip() != a["head"]:
            raise Stop("실패: 작업 트리 HEAD 가 바뀜")
        dated, sha = self._archive_in(a, wt, root)
        a["archiveDir"], a["head"] = dated, sha
        self._set(a, "merge", "진행 중 — archive 커밋 %s · 병합할 차례" % short(sha))

    def _local_merge(self, a):
        root = self._main_checkout(a)
        if status_paths(self.ops, root):
            raise Stop("작업 트리에 미커밋 — main 체크아웃")
        tip = self.ops.git(["rev-parse", "refs/heads/%s" % a["branch"]], root).strip()
        if tip != a["head"]:
            raise Stop("실패: head 가 바뀜(확인한 것 %s · 지금 %s)" % (short(a["head"]), short(tip)))
        if self._deploy_gate(a, "merge"):     # (v1.6) 병합 전 반영(운영 SQL · board 대시보드 먼저)
            return
        self.ops.planned(["git -C %s merge --no-ff -m \"Merge branch '%s'\" %s" % (root, a["branch"], a["branch"])])
        try:
            self.ops.mut_git(["merge", "--no-ff", "-m", "Merge branch '%s'" % a["branch"], a["branch"]], root, "병합")
        except Stop:
            self.ops.git_rc(["merge", "--abort"], root)
            raise
        sha = self.ops.git(["rev-parse", "HEAD"], root).strip()
        a["mergeSha"] = sha
        self._finish(a, "병합됨 %s · archive %s" % (short(sha), a.get("archiveDir")))

    # ================= 코드 없는 change: main 에서 archive =================
    def _main_check(self, a):
        cfg = self.repos[a["short"]]
        root = cfg["paths"][0]
        if a["repo"]:
            default, oid = repo_info(self.ops, a["repo"])
            if not default or not oid:
                raise GhError("기본 브랜치를 읽을 수 없음")
            expr = "%s:%s/%s" % (oid, CHANGES, a["name"])
            if not objects(self.ops, a["repo"], [expr]).get(expr):
                raise Stop("실패: main 에 change 폴더가 없음")
            a["base"], a["head"], a["tmp"] = default, oid, True
        else:
            self._main_checkout(a)
            if not os.path.isdir(os.path.join(root, CHANGES, a["name"])):
                raise Stop("실패: main 에 change 폴더가 없음")
            self._no_outside_dirt(a, root)
            a["head"] = self.ops.git(["rev-parse", "HEAD"], root).strip()
        self._set(a, "archive", "진행 중 — 확인 끝 · main 에서 archive 할 차례(병합 없음)")

    def _main_archive(self, a):
        cfg = self.repos[a["short"]]
        root = cfg["paths"][0]
        if a["repo"]:
            if not cfg.get("direct_archive"):      # 확인 뒤에 플래그를 뺐거나, 플래그 전에 만든 상태
                raise Stop(NO_DIRECT_MAIN)
        if self._deploy_gate(a, "archive"):       # (v1.6) 코드 없는 change 는 main 에 올리는 것이 병합
            return
        if a["repo"]:
            wt = tmp_worktree_path(a["key"])
            self.ops.planned([
                "git -C %s fetch origin %s" % (root, a["base"]),
                "git -C %s worktree add --detach %s origin/%s   (임시 작업 트리)" % (root, wt, a["base"]),
            ] + self._archive_plan(a, wt) + ["git -C %s push origin HEAD:refs/heads/%s   (force 없음)" % (wt, a["base"])])
            default, oid = repo_info(self.ops, a["repo"])
            if oid != a["head"]:
                raise Stop("실패: main 이 바뀜(확인한 것 %s · 지금 %s)" % (short(a["head"]), short(oid)))
            self._make_tmp(a, root, wt, a["base"], oid)
            dated, sha = self._archive_in(a, wt, root)
            self.ops.mut_git(["push", "origin", "HEAD:refs/heads/%s" % a["base"]], wt, "푸시", timeout=180, fail="실패: 푸시 거절")
        else:
            self.ops.planned(self._archive_plan(a, root))
            self._main_checkout(a)
            if self.ops.git(["rev-parse", "HEAD"], root).strip() != a["head"]:
                raise Stop("실패: main 이 바뀜")
            dated, sha = self._archive_in(a, root, root)
        a["archiveDir"], a["mergeSha"] = dated, sha
        self._finish(a, "archive 됨 %s · %s" % (short(sha), dated))

    # ================= 공통 =================
    def _archive_plan(self, a, wt):
        return [
            "openspec archive %s --yes   (%s)" % (a["name"], wt),
            "git add -A -f -- openspec/changes/%s · openspec/changes/archive/<날짜>-%s · openspec/specs 의 바뀐 파일만"
            "(.gitignore 가 무시하는 archive 폴더 · 새 스펙도)" % (a["name"], a["name"]),
            "git commit -m \"archive: %s\"   (커밋 앞뒤로 archive 폴더 = 옮기기 전 change 폴더인지 검사)" % a["name"],
        ]

    def _change_files(self, wt, cdir):
        """archive 가 옮길 change 파일(change 폴더 안 상대 경로) — 추적하는 것 + 무시되지 않은 새 파일. 무시된 미추적 파일
        (.DS_Store · 영상 같은 것)은 PR 에 없던 것이라 archive 커밋에도 넣지 않는다(예전과 같음)."""
        out = self.ops.git(["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", cdir], wt)
        return sorted({p[len(cdir):] for p in out.split("\0")
                       if p.startswith(cdir) and os.path.lexists(os.path.join(wt, p))})

    def _ignored_stat(self, wt, pathspec):
        """무시된 미추적 파일 → (크기, 수정 시각 ns) — archive 앞뒤를 견줘 openspec 이 새로 쓰거나 바꾼 것만 고른다."""
        out = {}
        for p in ignored_files(self.ops, wt, pathspec):
            try:
                st = os.lstat(os.path.join(wt, p))
            except OSError:
                continue
            out[p] = (st.st_size, st.st_mtime_ns)
        return out

    def _archive_mismatch(self, wt, ref, cdir, dated, moving, check):
        """(2026-12-19) archive 커밋에 들어갈(ref=None 이면 색인) · 들어간(ref 커밋) 것 검사 → 어긋난 까닭 또는 None.
        archive 폴더 = 옮기기 전 change 폴더(같은 이름 · 같은 수) · change 폴더는 비었음 · check 경로(바뀐 파일 · 새 스펙)는
        디스크에 있으면 들어 있고 디스크와 같으며, 디스크에 없으면 빠져 있음."""
        def names(spec):
            args = (["ls-tree", "-r", "-z", "--name-only", ref, "--"] if ref else ["ls-files", "-z", "--cached", "--"])
            return {p for p in self.ops.git(args + list(spec), wt).split("\0") if p}
        got, want = names([dated + "/"]), {"%s/%s" % (dated, r) for r in moving}
        if got != want:
            return "archive 폴더 %d개 · 옮기기 전 change 폴더 %d개" % (len(got), len(want))
        if names([cdir]):
            return "change 폴더가 남음"
        on_disk = {p for p in check if os.path.lexists(os.path.join(wt, p))}
        have = names(sorted(check))
        if have != on_disk:
            miss = sorted(on_disk ^ have)
            return "빠지거나 남은 파일 %d개(%s)" % (len(miss), miss[0])
        rc, _, _ = self.ops.git_rc(["diff", "--quiet"] + ([ref] if ref else []) + ["--"] + sorted(want | on_disk), wt)
        if rc != 0:
            return "디스크와 다른 파일이 있음"
        return None

    def _specs_fresh(self, a, wt, repo_root):
        """Spec Kit 꼴의 스펙은 번호로 합친다 — 이 가지의 본 스펙이 기본 가지보다 옛것이면 번호가 겹치거나 남의 고침을 못 본다. 합치기 전에 멈춘다."""
        caps = story_caps(wt, a["name"])
        if not caps:
            return
        if a.get("repo") and a.get("base"):
            self.ops.mut_git(["fetch", "origin", a["base"]], wt, "가져오기", timeout=180)
            tip = self.ops.git(["rev-parse", "FETCH_HEAD"], wt).strip()
        else:
            tip = self.ops.git(["rev-parse", "HEAD"], repo_root).strip()
        old = self.ops.git(["merge-base", "HEAD", tip], wt).strip()
        moved = self.ops.git(["diff", "--name-only", old, tip, "--"] + ["%s/%s/spec.md" % (SPECS, c) for c in caps], wt).split()
        if moved:
            raise Stop("실패: 본 스펙이 그 사이 바뀜(%s) — 기본 가지를 합친 뒤 다시" % ", ".join(p.split("/")[2] for p in moved))

    def _archive_in(self, a, wt, repo_root):
        """openspec archive → change 폴더 · archive 폴더 · openspec/specs 만 커밋. → (archive 폴더, 새 sha).

        (2026-12-19) .gitignore 가 openspec/* 를 무시하고 change 폴더만 강제로 추적하던 저장소(web): archive 뒤 새 archive
        폴더 · 새 스펙은 무시돼 `git status` 에 안 나오고, 맨 `git add` 는 무시 경로라 실패했다(실패 안 했으면 change 폴더
        지우기만 커밋돼 내용을 잃었다). 그래서 허용 접두사(새 archive 폴더 · openspec/specs) 안의 무시된 파일 중 이번
        archive 가 옮기거나 쓴 것만 골라 `-f` 로 넣는다(그 밖의 무시 파일은 넣지 않음). 커밋 앞(색인) · 뒤(커밋)로
        _archive_mismatch 를 보고, 어긋나면 커밋 · 푸시 · 병합하지 않고 멈춘다."""
        name = a["name"]
        cdir = "%s/%s/" % (CHANGES, name)
        self._no_outside_dirt(a, wt)
        if not os.path.isdir(os.path.join(wt, CHANGES, name)):
            raise Stop("실패: change 폴더가 없음(%s)" % cdir)
        moving = self._change_files(wt, cdir)
        if not moving:
            raise Stop("실패: change 폴더에 옮길 파일이 없음(%s)" % cdir)
        self._specs_fresh(a, wt, repo_root)
        caps = sorted({r.split("/")[1] for r in moving if re.match(r"^specs/[^/]+/spec\.md$", r)})
        specs0 = self._ignored_stat(wt, [SPECS + "/"])
        adir = os.path.join(wt, CHANGES, "archive")
        before = set(os.listdir(adir)) if os.path.isdir(adir) else set()
        self.ops.mut_openspec_archive(name, wt, repo_root)
        if os.path.isdir(os.path.join(wt, CHANGES, name)):
            raise Stop("실패: archive 뒤에도 change 폴더가 남음")
        after = set(os.listdir(adir)) if os.path.isdir(adir) else set()
        new = sorted(d for d in after - before if ARCHIVE_RE.match(d) and ARCHIVE_RE.match(d).group(2) == name)
        if len(new) != 1:
            raise Stop("실패: archive 폴더를 찾지 못함")
        dated = "%s/archive/%s" % (CHANGES, new[0])
        allowed = (cdir, dated + "/", SPECS + "/")
        paths = status_paths(self.ops, wt)
        bad = [p for p in paths if not p.startswith(allowed)]
        if bad:
            raise Stop("실패: archive 뒤 예상 밖 파일 %d개 — 커밋하지 않음" % len(bad))
        moved = set(moving)
        forced = [p for p in ignored_files(self.ops, wt, [dated + "/"]) if p[len(dated) + 1:] in moved]
        forced += [p for p, st in self._ignored_stat(wt, [SPECS + "/"]).items() if specs0.get(p) != st]
        paths = sorted(set(paths) | set(forced))
        if not paths:
            raise Stop("실패: archive 뒤 바뀐 파일이 없음")
        check = set(paths) | {"%s/%s/spec.md" % (SPECS, c) for c in caps}
        self.ops.mut_git(["add", "-A", "-f", "--"] + paths, wt, "git add")
        why = self._archive_mismatch(wt, None, cdir, dated, moving, check)
        if why:
            self.ops.git_rc(["reset", "-q", "--"] + paths, wt)      # 올려 둔 것만 내림(파일은 그대로)
            raise Stop("실패: archive 커밋 검사 — %s — 커밋하지 않음" % why)
        self.ops.mut_git(["commit", "-q", "-m", "archive: %s" % name, "--"] + paths, wt, "커밋")
        sha = self.ops.git(["rev-parse", "HEAD"], wt).strip()
        why = self._archive_mismatch(wt, sha, cdir, dated, moving, check)
        if why:
            raise Stop("실패: archive 커밋 검사 — %s — 커밋 %s 는 푸시 · 병합하지 않음" % (why, short(sha)))
        return dated, sha

    def _make_tmp(self, a, root, wt, branch, sha):
        """PR 브랜치(또는 main)의 임시 작업 트리 — 우리 것만 만들고 지운다."""
        os.makedirs(os.path.dirname(wt), exist_ok=True)
        if os.path.exists(wt):
            self.ops.git_rc(["worktree", "remove", "--force", wt], root)
            if os.path.exists(wt) and os.path.realpath(wt).startswith(os.path.realpath(config.tmp_worktrees_dir())):
                shutil.rmtree(wt, ignore_errors=True)
            self.ops.git_rc(["worktree", "prune"], root)
        self.ops.mut_git(["fetch", "origin", "refs/heads/%s" % branch], root, "가져오기", timeout=180)
        rc, _, _ = self.ops.git_rc(["cat-file", "-e", "%s^{commit}" % sha], root)
        if rc != 0:
            raise Stop("실패: %s 커밋을 가져오지 못함" % short(sha))
        self.ops.mut_git(["worktree", "add", "--detach", wt, sha], root, "임시 작업 트리", timeout=300)
        a["worktree"], a["tmpPath"] = wt, wt

    def _cleanup_tmp(self, a):
        wt = a.get("tmpPath")
        if not wt or self.ops.dry_run:
            return
        cfg = self.repos.get(a.get("short")) or {}
        root = (cfg.get("paths") or [None])[0]
        if root and os.path.isdir(root):
            self.ops.git_rc(["worktree", "remove", "--force", wt], root)
            self.ops.git_rc(["worktree", "prune"], root)
        if os.path.exists(wt) and os.path.realpath(wt).startswith(os.path.realpath(config.tmp_worktrees_dir())):
            shutil.rmtree(wt, ignore_errors=True)
        a["tmpPath"] = None

    def _finish(self, a, result):
        from . import deploys
        if a.get("ciSkipped"):      # (2026-12-18) 원래 깨진 검사를 건너뛰고 병합했으면 그 사실을 결과 글에
            result += " · " + ci_skip_note(a["ciSkipped"], a.get("ciBase"))
        if not deploys.after_merge(self, a, result):   # (v1.6) 반영 항목이 있으면 「post」 걸음 또는 「… · 반영됨 — …」
            self._set(a, "done", result)
        self._cleanup_tmp(a)

    # ================= (v1.6) 운영 반영 — deploys.py =================
    def _deploy_prepare(self, a):
        from . import deploys
        deploys.prepare(self, a)

    def _deploy_gate(self, a, resume):
        """병합 바로 앞: 병합 전 반영 항목이 남았으면 「pre」 걸음으로 돌리고 True."""
        if not a.get("deploy"):
            return False
        from . import deploys
        return deploys.gate(self, a, resume)

    def _any_pre(self, a):
        from . import deploys
        deploys.pre_step(self, a)

    def _any_post(self, a):
        from . import deploys
        deploys.post_step(self, a)

    _pr_pre = _local_pre = _main_pre = _any_pre
    _pr_post = _local_post = _main_post = _any_post


# ---- drop --------------------------------------------------------------------------------------------

def drop(ops, cfg, change):
    """PR 을 닫기만 한다(브랜치 · 작업 트리는 남김). → 결과 글."""
    pr = (change or {}).get("pr") or {}
    if not cfg.get("repo") or not pr.get("number"):
        return "버림 — 닫을 PR 없음"
    live = pr_live(ops, cfg["repo"], pr["number"])
    if live["state"] == "MERGED":
        return "실패: 이미 병합됨"
    if live["state"] == "CLOSED":
        return "버림 — PR 이 이미 닫힘"
    ops.planned(["gh pr close %s -R %s   (브랜치 · 작업 트리는 남김)" % (pr["number"], cfg["repo"])])
    ops.mut_gh(["pr", "close", str(pr["number"]), "-R", cfg["repo"]], "PR 닫기")
    return "버림 — PR 닫음"
