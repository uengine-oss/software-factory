"""(v1.6) Accept = 운영 반영 — accept 상태 기계(actions.AcceptMachine)의 반영 걸음.

    확인 → [반영 준비: deploy.json 읽기 · 꼴 · 이 맥 설정 · 가지 · PR 확인(바꾸지 않음)]
         → archive → CI → [pre: 운영 SQL(+확인 질의) · board 대시보드를 싣는 홈페이지 push] → 병합
         → [post: k8s PR · 홈페이지 push · 배포 실행 확인] → done 「병합됨 … · 반영됨 — …」

1분 회차마다 한 걸음(항목 하나). 상태는 accept 상태 dict 의 a["deploy"]["items"] 에 남아 회차가 끊겨도 잇는다.
(2026-12-30) 대시보드는 가지가 아니라 「최신 main + 이 change」로 빌드하고, 게시 → 병합을 한 번에 change 하나씩 한다. 게시된 판이
병합된 main 과 다르면(병합 앞에서 멈춤 · 채팅에서 바로 병합 · 손으로 올림) 회차 끝의 sync_dashboard 가 main 으로 맞춘다.
바꾸는 일은 모두 Ops 의 mut_* 를 거친다(dry-run 이면 할 일만 적고 멈춤 · 시험은 대역 Ops). 뜻은 글에서 읽지 않는다 —
운영 SQL 결과는 run_prod_sql.py 가 찍는 고정 표시(「[Success]」 · 「[ERROR]」 …)와 종료 코드로만 판단한다.
"""
import hashlib
import os
import re
import shutil
import sys
import tarfile
import time
import urllib.parse

from . import config, gitlocal
from .actions import CHANGES, TERMINAL, Stop, Wait, _last_line, objects, pr_live, pr_paths, short, status_paths
from . import legacyredirect
from .deployplan import (DONE, ConfigError, _home, cdp_port, check_ok, dashboard_build_args, dashboard_cfg, dashboard_sheet_id, expand, homepage_cfg,
                         k8s_repos, label, machine_config, parse_deploy, plan_items, summary, DEFAULT_SQL_RUNNER, PR_RE)
from .sheet import load_json, save_json

# run_prod_sql.py 가 결과를 찾는 낱말(그 도구의 출력 꼴). SQL 글 안에 있으면 결과를 가릴 수 없다(편집기 글도 화면 글이라).
SQL_MARKS = ("Success", "No rows returned", "ERROR", "error:", "Failed")
SQL_OK = ("[Success]", "[No rows returned]")
SQL_BAD = ("[ERROR]", "[error:]", "[Failed]")


def _safe(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s.replace("/", "__")) or "_"


def _items(a):
    return ((a.get("deploy") or {}).get("items")) or []


def _next(a, phase):
    return next((it for it in _items(a) if it["phase"] == phase and it["state"] not in DONE), None)


def _change_dir(a):
    return a["archiveDir"] if a.get("archivedInBranch") and a.get("archiveDir") else "%s/%s" % (CHANGES, a["name"])


# ---- 읽기: 그 change 가 병합할 커밋의 파일 ------------------------------------------------------------

def _local_root(m, a):
    if a.get("worktree") and not a.get("tmp") and os.path.isdir(a["worktree"]):
        return a["worktree"]
    if not a.get("repo"):
        return m.repos[a["short"]]["paths"][0]
    return None


def read_at(m, a, path, rev=None):
    """병합할 커밋(a["head"])의 파일 글 — 원격 저장소는 GitHub 객체, 원격 없는 저장소 · 이 맥 작업 트리는 git show. 없으면 None."""
    rev = rev or a.get("head")
    root = _local_root(m, a)
    if root:
        rc, out, _ = m.ops.git_rc(["show", "%s:%s" % (rev, path)], root)
        return out if rc == 0 else None
    expr = "%s:%s" % (rev, path)
    return (objects(m.ops, a["repo"], [expr]).get(expr) or {}).get("text")


def read_deploy_json(m, a):
    """확인 걸음 직후 — 작업 트리가 있으면 그 change 폴더의 파일(미커밋도 archive 커밋에 함께 들어간다), 아니면 head 의 것."""
    rel = "%s/deploy.json" % _change_dir(a)
    root = _local_root(m, a)
    if root:
        p = os.path.join(root, rel)
        if os.path.isfile(p):
            return gitlocal.read_text(p), rel
        if a["mode"] == "local" or (a["mode"] == "main" and not a.get("repo")):
            return None, rel
    return read_at(m, a, rel), rel


def touched_dashboard(m, a, ddir):
    """이 change 가 대시보드 폴더를 바꿨는지 — 원격 없는 저장소는 기본 브랜치와의 차이, PR 은 PR 자신의 diff."""
    if a["mode"] == "local":
        out = m.ops.git(["diff", "--name-only", "%s...%s" % (a.get("base") or "main", a["head"]), "--", ddir],
                        a["worktree"])
        return bool(out.strip())
    if a["mode"] == "pr":
        return any(p.startswith(ddir + "/") for p in pr_paths(m.ops, a["repo"], a["pr"]))
    return False


# ---- 확인 걸음 직후: 반영 준비(읽기만) ---------------------------------------------------------------

def prepare(m, a):
    """deploy.json 을 읽어 항목을 고정하고, 이 맥 설정 · 가지 · PR 을 미리 본다. 틀리면 Stop(아무것도 바꾸기 전)."""
    text, rel = read_deploy_json(m, a)
    spec, err = parse_deploy(text)
    if err:
        raise Stop("실패: deploy.json — %s" % err)
    cfg = m.repos[a["short"]]
    ddir = cfg.get("dashboard")
    dash = ddir if ddir and touched_dashboard(m, a, ddir) else None
    items = plan_items(spec, dash)
    if not items:
        a["deploy"] = None
        return
    preflight(m, a, items)
    a["deploy"] = {"items": items, "source": rel if text is not None else None}


def preflight(m, a, items):
    try:
        mc = machine_config()
    except ConfigError as e:
        raise Stop("실패: 반영 준비 — %s" % e)
    if not mc:   # 이 맥 설정이 없으면 운영 반영은 꺼져 있다 — 반영 항목이 있는 Accept 만 여기서 멈춘다
        raise Stop("실패: 반영 준비 — 설정 없음(%s)" % _home(config.deploy_config_file()))
    kinds = {it["kind"] for it in items}
    if "sql" in kinds:
        ref = ((mc.get("prod_sql") or {}).get(a["short"]) or {}).get("project_ref")
        if not ref:
            raise Stop("실패: 반영 준비 — 이 맥 설정에 %s 의 운영 SQL project_ref 가 없음" % a["short"])
        runner = expand(mc.get("sql_runner") or DEFAULT_SQL_RUNNER)
        if not runner or not os.path.isfile(runner):
            raise Stop("실패: 반영 준비 — 운영 SQL 도구가 없음(%s)" % _home(runner or "run_prod_sql.py"))
        if not cdp_port(mc)[0]:
            raise Stop("실패: 반영 준비 — 이 맥 설정에 cdp(운영 SQL 을 돌릴 Chrome 의 원격 디버깅 주소)가 없음")
        for it in items:
            if it["kind"] == "sql":
                for p in filter(None, (it["target"], it.get("verify"))):
                    if read_at(m, a, p) is None:
                        raise Stop("실패: 반영 준비 — 운영 SQL 파일 없음(%s)" % p)
    if kinds & {"homepage", "dashboard"}:
        hc = homepage_cfg(mc)
        if not hc["repo"] or not os.path.isdir(hc["repo"]):
            raise Stop("실패: 반영 준비 — 이 맥 설정에 홈페이지 저장소가 없음")
        if os.path.realpath(hc["worktree"]) == os.path.realpath(hc["repo"]):
            raise Stop("실패: 반영 준비 — 수집기 홈페이지 작업 트리가 메인 체크아웃과 같음")
        for it in items:
            if it["kind"] == "homepage" and not _branch_ref(m, hc, it["target"], fetch=False):
                raise Stop("실패: 반영 준비 — 홈페이지 가지 없음(%s)" % it["target"])
    if "dashboard" in kinds:
        dc = dashboard_cfg(mc)
        if not re.match(r"^[\w.-]+\.apps\.googleusercontent\.com$", dc["client_id"]):
            raise Stop("실패: 반영 준비 — 이 맥 설정에 대시보드 client_id 가 없음")
        if not _sheet_id(dc):
            raise Stop("실패: 반영 준비 — 대시보드 시트 ID 를 모름(sheet.json)")
        src = a.get("worktree")
        ddir = m.repos[a["short"]].get("dashboard")
        if not src or not os.path.isfile(os.path.join(src, ddir, "tools", "build.mjs")):
            raise Stop("실패: 반영 준비 — 대시보드 빌드 도구가 없음(%s/tools/build.mjs)" % ddir)
    allowed = k8s_repos(mc)
    for it in items:
        if it["kind"] == "k8s":
            repo, num = PR_RE.match(it["target"]).groups()
            if repo not in allowed:
                raise Stop("실패: 반영 준비 — k8s PR 저장소가 이 맥 설정의 허용 목록에 없음(%s)" % repo)
            live = pr_live(m.ops, repo, num)
            if live["state"] == "CLOSED":
                raise Stop("실패: 반영 준비 — k8s PR %s 이 닫힘" % it["target"])
    if "check" in kinds and not a.get("repo"):
        raise Stop("실패: 반영 준비 — 원격 없는 저장소에는 배포 확인(deploy_check)을 쓰지 않음")


_sheet_id = dashboard_sheet_id      # (옛 이름 — 대시보드 빌드 인자는 deployplan.dashboard_build_args 하나)


# ---- 걸음: 병합 전(pre) · 병합 뒤(post) ------------------------------------------------------------

def gate(m, a, resume):
    """병합 바로 앞. 병합 전 항목이 남았으면 「pre」 걸음으로 돌리고 True(병합은 그 뒤 resume 걸음이 다시 확인하고 한다)."""
    it = _next(a, "pre") or _stale_dashboard(m, a)
    if not it:
        return False
    a["deploy"]["resume"] = resume
    m._set(a, "pre", "진행 중 — 병합 전 반영 차례(%s)" % label(it))
    return True


def pre_step(m, a):
    it = _next(a, "pre")
    resume = a["deploy"].get("resume") or "ci"
    if it is None:
        m._set(a, resume, "진행 중 — 병합 전 반영 끝 · 병합할 차례")
        return
    done = _run(m, a, it, merged=False)
    nxt = _next(a, "pre")
    if nxt:
        m._set(a, "pre", "진행 중 — %s · 다음 %s" % (done, label(nxt)))
    else:
        m._set(a, resume, "진행 중 — %s · 병합할 차례" % done)


def after_merge(m, a, result):
    """병합(또는 archive) 끝 — 반영 항목이 없으면 False(예전처럼 끝). 병합 뒤 항목이 남았으면 「post」 걸음으로."""
    items = _items(a)
    if not items:
        return False
    a["deploy"]["merged"] = result
    nxt = _next(a, "post")
    if nxt:
        m._set(a, "post", "진행 중 — %s · 병합 뒤 반영 차례(%s)" % (result, label(nxt)))
    else:
        m._set(a, "done", "%s · 반영됨 — %s" % (result, summary(items)))
    return True


def post_step(m, a):
    dep = a["deploy"]
    it = _next(a, "post")
    if it is None:
        m._set(a, "done", "%s · 반영됨 — %s" % (dep.get("merged"), summary(dep["items"])))
        return
    done = _run(m, a, it, merged=True)
    nxt = _next(a, "post")
    if nxt:
        m._set(a, "post", "진행 중 — %s · %s · 다음 %s" % (dep.get("merged"), done, label(nxt)))
    else:
        m._set(a, "done", "%s · 반영됨 — %s" % (dep.get("merged"), summary(dep["items"])))


def _run(m, a, it, merged):
    """항목 하나(홈페이지 push 는 같은 때의 홈페이지 · 대시보드 항목 모두). → 걸음 글 「운영 SQL 078_x.sql 적용 · 확인 끝」."""
    it.setdefault("startedAt", m.now)
    if it["state"] == "todo":
        it["state"] = "run"
    try:
        if it["kind"] == "sql":
            return run_sql(m, a, it)
        if it["kind"] in ("homepage", "dashboard"):
            return publish(m, a, it["phase"])
        if it["kind"] == "k8s":
            return merge_k8s(m, a, it)
        if it["kind"] == "check":
            return deploy_check(m, a, it)
        raise Stop("실패: 모르는 반영 항목(%s)" % it["kind"])
    except Wait as w:
        it["note"] = str(w)
        raise Wait("진행 중 — %s%s" % (("%s · " % a["deploy"]["merged"]) if merged else "", w))
    except Stop as s:
        msg = str(s)
        for x in _items(a):
            if x is it or (it["kind"] in ("homepage", "dashboard") and x["kind"] in ("homepage", "dashboard")
                           and x["phase"] == it["phase"] and x["state"] not in DONE):
                x["state"], x["note"] = "fail", msg
        if merged:
            sha = a.get("mergeSha")
            msg += " · 코드는 병합됨%s" % ((" " + short(sha)) if sha else "")
        raise Stop(msg)


# ---- 운영 SQL(병합 전) -------------------------------------------------------------------------------

def _ledger_key(a, path):
    return "%s:%s" % (a.get("repo") or a["short"], path)


def sql_outcome(rc, out, nchars):
    """run_prod_sql.py 의 종료 코드 · 출력 → 실패 까닭(성공이면 None). 도구가 찍는 고정 표시만 본다."""
    text = out or ""
    if rc != 0:
        if "ECONNREFUSED" in text or "connect_over_cdp" in text:
            return "SQL 실행 Chrome(cdp)에 붙지 못함"
        if "monaco-editor" in text:
            return "SQL 편집기가 열리지 않음 — 로그인 풀림일 수 있음(cdp Chrome 에서 DB 콘솔에 로그인)"
        return "도구 실패(종료 코드 %d · %s)" % (rc, _last_line(text, 120))
    lines = [x.strip() for x in text.splitlines()]
    title = next((x[6:].strip() for x in lines if x.startswith("title:")), "")
    if re.search(r"sign in|log in|sign-in|login", title, re.I):
        return "로그인 풀림(cdp Chrome 에서 DB 콘솔에 로그인)"
    if "dry run: not executed" in text:
        return "실행하지 않음(--dry)"
    mm = re.search(r"editor chars: (-?\d+) file chars: (\d+)", text)
    if not mm or int(mm.group(1)) != int(mm.group(2)) or int(mm.group(2)) != nchars:
        return "편집기에 SQL 이 다 들어가지 않음"
    bad = [x for x in lines if x.startswith(SQL_BAD)]
    if bad:
        return "SQL 오류 — %s" % bad[0][:200]
    if not any(x.startswith(SQL_OK) for x in lines):
        return "결과를 알 수 없음(Success 표시 없음)"
    return None


def _shot_of(out):
    return next((x.split(":", 1)[1].strip() for x in (out or "").splitlines() if x.startswith("screenshot:")), None)


def _marks_out(out):
    return " | ".join(x.strip() for x in (out or "").splitlines() if x.strip().startswith(SQL_OK + SQL_BAD))[:600]


def run_sql(m, a, it):
    name = os.path.basename(it["target"])
    mc = machine_config()
    ref = ((mc.get("prod_sql") or {}).get(a["short"]) or {}).get("project_ref")
    runner = expand(mc.get("sql_runner") or DEFAULT_SQL_RUNNER)
    python = mc.get("sql_python") or sys.executable or "python3"
    cdp, port = cdp_port(mc)
    text = read_at(m, a, it["target"])
    if text is None:
        raise Stop("실패: 운영 SQL %s — 파일 없음(%s)" % (name, it["target"]))
    vtext = read_at(m, a, it["verify"]) if it.get("verify") else None
    if it.get("verify") and vtext is None:
        raise Stop("실패: 운영 SQL %s — 확인 질의 파일 없음(%s)" % (name, it["verify"]))
    marks = [w for w in SQL_MARKS if w in text or (vtext and w in vtext)]
    if marks:
        raise Stop("실패: 운영 SQL %s — 파일에 결과 표시 낱말(%s)이 있어 결과를 가릴 수 없음" % (name, ", ".join(marks)))
    if not ref or not runner:
        raise Stop("실패: 운영 SQL %s — 이 맥 설정에 project_ref 가 없음" % name)
    if not cdp:
        raise Stop("실패: 운영 SQL %s — 이 맥 설정에 cdp 가 없음" % name)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    key = _ledger_key(a, it["target"])
    led = load_json(config.prod_sql_ledger(), {}) or {}
    prev = (led.get("applied") or {}).get(key)
    applied = bool(prev and prev.get("sha256") == digest)
    if applied and (prev.get("verified") or not it.get("verify")):
        it["state"], it["note"] = "skip", "이미 적용함 %s" % prev.get("at")
        return "%s 이미 적용함" % label(it)
    work = os.path.join(config.deploy_work_dir(), _safe(a["key"]), "%s-%s" % (_safe(it["id"]), int(m.now)))
    m.ops.planned(([] if applied else ["CHROME_DEBUG_PORT=%s %s %s <%s 사본> <project ref> --approved   (cdp Chrome 의 DB 콘솔 SQL 편집기 — 운영 SQL 실행)" % (
        port, python, runner, it["target"])]) +
        (["CHROME_DEBUG_PORT=%s %s %s <%s 사본> <project ref> --approved   (확인 질의)" % (port, python, runner, it["verify"])]
         if it.get("verify") else []))
    if not m.ops.cdp_alive(cdp):
        raise Stop("실패: 운영 SQL %s — SQL 실행 Chrome(cdp %s) 없음" % (name, cdp))
    if not applied:
        rc, out = m.ops.mut_prod_sql(python, runner, _write(work, "run", name, text), ref, port)
        why = sql_outcome(rc, out, len(text))
        it["out"], it["shot"] = _marks_out(out), _shot_of(out)
        if why:
            raise Stop("실패: 운영 SQL %s — %s" % (name, why))
        _ledger(a, key, digest, it, verified=False)
    note = "적용"
    if it.get("verify"):
        rc, out = m.ops.mut_prod_sql(python, runner, _write(work, "verify", os.path.basename(it["verify"]), vtext), ref, port)
        why = sql_outcome(rc, out, len(vtext))
        it["verifyOut"], it["verifyShot"] = _marks_out(out), _shot_of(out)
        if why:
            raise Stop("실패: 운영 SQL %s 확인 질의 — %s" % (name, why))
        _ledger(a, key, digest, it, verified=True)
        note = "적용 · 확인 끝" if not applied else "이미 적용 · 확인 끝"
    it["state"], it["note"] = "done", note
    return "%s %s" % (label(it), note)


def _write(work, sub, name, text):
    d = os.path.join(work, sub)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8", newline="") as f:      # 읽은 글 그대로(Windows 에서 \r 을 더하지 않게)
        f.write(text)
    return p


def _ledger(a, key, digest, it, verified):
    """「적용함」 기록 — SQL 이 성공한 바로 그때 쓴다(회차 끝 저장을 기다리지 않음: 그 사이 끊겨도 두 번 돌리지 않게)."""
    path = config.prod_sql_ledger()
    led = load_json(path, {}) or {}
    led.setdefault("version", 1)
    led.setdefault("applied", {})
    led["applied"][key] = {"sha256": digest, "at": _iso(time.time()), "key": a["key"], "verified": verified,
                           "out": it.get("out"), "shot": it.get("shot"), "verifyShot": it.get("verifyShot")}
    save_json(path, led)


def _iso(t):
    from .core import iso
    return iso(t)


# ---- 홈페이지 push(가지 merge + 대시보드 빌드) --------------------------------------------------------

def _branch_ref(m, hc, b, fetch=True):
    """홈페이지 가지 → merge 할 ref(로컬 가지 먼저, 없으면 원격). 없으면 None. fetch=False 면 읽기만(ls-remote)."""
    root = hc["repo"] if not fetch else hc["worktree"]
    rc, _, _ = m.ops.git_rc(["rev-parse", "--verify", "-q", "refs/heads/%s^{commit}" % b], root)
    if rc == 0:
        return "refs/heads/%s" % b
    rc, out, _ = m.ops.git_rc(["ls-remote", "--heads", hc["remote"], "refs/heads/%s" % b], root)
    if rc != 0 or not out.strip():
        return None
    if fetch:
        m.ops.mut_git(["fetch", "-q", hc["remote"], "+refs/heads/%s:refs/remotes/%s/%s" % (b, hc["remote"], b)], root,
                      "홈페이지 가지 가져오기", timeout=180)
    return "refs/remotes/%s/%s" % (hc["remote"], b)


def _ensure_worktree(m, hc):
    """수집기 전용 홈페이지 작업 트리 — 없으면 만들고, 앞 회차가 남긴 것(병합 중 · 빌드 찌꺼기)은 그 트리 안에서만 치운다.
    메인 체크아웃(hc["repo"])의 파일은 건드리지 않는다(같은 저장소의 작업 트리를 하나 더 둘 뿐)."""
    ops, wt, repo = m.ops, hc["worktree"], hc["repo"]
    if os.path.isdir(wt):
        common = os.path.realpath(os.path.join(wt, ops.git(["rev-parse", "--git-common-dir"], wt).strip()))
        mine = os.path.realpath(os.path.join(repo, ops.git(["rev-parse", "--git-common-dir"], repo).strip()))
        if common != mine or os.path.realpath(wt) == os.path.realpath(repo):
            raise Stop("실패: 홈페이지 작업 트리(%s)가 수집기 전용이 아님" % wt)
        rc, _, _ = ops.git_rc(["rev-parse", "-q", "--verify", "MERGE_HEAD"], wt)
        if rc == 0:
            ops.mut_git(["merge", "--abort"], wt, "앞 회차 홈페이지 병합 되돌리기")
        if status_paths(ops, wt):
            ops.mut_git(["reset", "-q", "--hard"], wt, "홈페이지 작업 트리 정리")
            ops.mut_git(["clean", "-fdq"], wt, "홈페이지 작업 트리 정리")
        return
    os.makedirs(os.path.dirname(wt), exist_ok=True)
    ops.mut_git(["fetch", "-q", hc["remote"], hc["branch"]], repo, "홈페이지 가져오기", timeout=180)
    ops.mut_git(["worktree", "add", "-q", "--detach", wt, "refs/remotes/%s/%s" % (hc["remote"], hc["branch"])], repo,
                "홈페이지 작업 트리", timeout=300)


def publish(m, a, phase):
    """그 때(phase)의 홈페이지 · 대시보드 항목을 한 push 로: origin/main 받기 → 가지 merge(--no-ff) → 대시보드 빌드(최신 main 과 합친 것) →
    커밋 → `git push origin HEAD:main`(force 없음). 충돌이면 merge --abort 하고 「병합 실패 — 홈페이지 충돌(<가지>)」."""
    mc = machine_config()
    hc = homepage_cfg(mc)
    items = [x for x in _items(a) if x["kind"] in ("homepage", "dashboard") and x["phase"] == phase and x["state"] not in DONE]
    branches = [x["target"] for x in items if x["kind"] == "homepage"]
    dash = any(x["kind"] == "dashboard" for x in items)
    if not hc["repo"] or not os.path.isdir(hc["repo"]):
        raise Stop("실패: 홈페이지 — 이 맥 설정에 홈페이지 저장소가 없음")
    wt, remote, main = hc["worktree"], hc["remote"], hc["branch"]
    dc = dashboard_cfg(mc)
    if dash:
        other = _publishing(m, a)
        if other:
            raise Wait("앞선 대시보드 반영이 끝나기를 기다림(%s)" % other)
    m.ops.planned(["git -C %s fetch %s %s · checkout --detach %s/%s   (수집기 전용 홈페이지 작업 트리)" % (wt, remote, main, remote, main)] +
                  ["git -C %s merge --no-ff %s" % (wt, b) for b in branches] +
                  (["node <main 과 합친 임시 사본>/%s/tools/build.mjs %s/%s --client-id … --domain %s --base %s · git commit" % (
                      m.repos[a["short"]].get("dashboard"), wt, dc["dir"], dc["domain"], dc["base"])] if dash else []) +
                  ["git -C %s push %s HEAD:refs/heads/%s   (force 없음)" % (wt, remote, main)])
    src = _merged_source(m, a) if dash else None      # 충돌이면 여기서 멈춤 — 홈페이지는 건드리기 전
    _ensure_worktree(m, hc)
    _fetch_home(m, hc)
    refs = []
    for b in branches:
        r = _branch_ref(m, hc, b)
        if not r:
            raise Stop("실패: 홈페이지 가지 없음(%s)" % b)
        refs.append(r)
    m.ops.mut_git(["checkout", "-q", "--detach", "refs/remotes/%s/%s" % (remote, main)], wt, "홈페이지 main 받기")
    base = m.ops.git(["rev-parse", "HEAD"], wt).strip()
    for b, r in zip(branches, refs):
        try:
            m.ops.mut_git(["merge", "-q", "--no-ff", "--no-edit", "-m", "Merge %s (change 보드 Accept — %s)" % (b, a["key"]), r],
                          wt, "홈페이지 병합")
        except Stop:
            m.ops.git_rc(["merge", "--abort"], wt)
            raise Stop("병합 실패 — 홈페이지 충돌(%s)" % b)
    if dash:
        _build_dashboard(m, src, wt, dc, "%s(%s)" % (a["key"], short(a.get("head"))))
    head = m.ops.git(["rev-parse", "HEAD"], wt).strip()
    if head == base:
        if dash:
            _ledger_done(m, src, wt, dc)
        for x in items:
            x["state"], x["note"] = "done", "바뀐 것 없음(이미 들어 있음)"
        return "홈페이지 바뀐 것 없음"
    if dash:
        _ledger_unknown()
    _push_home(m, hc)
    if dash:
        _ledger_done(m, src, wt, dc)
    for x in items:
        x["state"], x["note"], x["sha"] = "done", "홈페이지 %s" % short(head), head
    a["deploy"]["homepageSha"] = head
    return "홈페이지 %s 푸시%s" % (short(head), "(대시보드)" if dash else "")


def _fetch_home(m, hc):
    m.ops.mut_git(["fetch", "-q", hc["remote"], "+refs/heads/%s:refs/remotes/%s/%s" % (hc["branch"], hc["remote"], hc["branch"])],
                  hc["worktree"], "홈페이지 가져오기", timeout=180)


def _push_home(m, hc):
    m.ops.mut_git(["push", "-q", hc["remote"], "HEAD:refs/heads/%s" % hc["branch"]], hc["worktree"], "홈페이지 푸시", timeout=180,
                  fail="실패: 홈페이지 푸시 거절")


# ---- 대시보드: 무엇으로 만드나 -------------------------------------------------------------------------
# 재료(src) = {"root": 저장소, "dir": 대시보드 폴더, "tree": 그 폴더의 git tree}. 병합 전에는 「지금 main + 이 change」를 git 이 합친
# 결과라, 병합이 끝난 main 의 폴더와 tree 가 같다. tree 가 같으면 만든 판도 같다고 본다.

def _source(m, root, ddir, rev):
    rc, out, _ = m.ops.git_rc(["rev-parse", "--verify", "-q", "%s:%s" % (rev, ddir)], root)
    return {"root": root, "dir": ddir, "tree": out.strip()} if rc == 0 and out.strip() else None


def _merged_source(m, a):
    """지금 main 과 병합할 커밋(a["head"])을 합친 결과의 대시보드(작업 트리 · 가지는 건드리지 않음). 충돌이면 Stop."""
    root, base = m.repos[a["short"]]["paths"][0], a.get("base") or "main"
    if a["mode"] == "pr":
        m.ops.mut_git(["fetch", "-q", "origin", base], root, "가져오기", timeout=180)
        base = m.ops.git(["rev-parse", "FETCH_HEAD"], root).strip()
    rc, out, err = m.ops.git_rc(["merge-tree", "--write-tree", base, a["head"]], root)
    if rc == 1:
        raise Stop("실패: 충돌 — 최신 main 과 합쳐지지 않아 대시보드를 게시하지 않음")
    if rc != 0:
        raise gitlocal.GitError("merge-tree: %s" % _last_line(err))
    src = _source(m, root, m.repos[a["short"]].get("dashboard"), out.split()[0])
    if not src:
        raise Stop("실패: 대시보드 — main 과 합친 결과에 대시보드 폴더가 없음")
    return src


def _dash_item(a):
    return next((x for x in _items(a) if x["kind"] == "dashboard"), None)


def _stale_dashboard(m, a):
    """병합 바로 앞 — 게시해 둔 판이 「지금 main + 이 change」가 아니게 됐으면(그 사이 main 이 움직임 · 다른 판이 덮음) 다시 게시할 항목."""
    it = _dash_item(a)
    if not it or it["phase"] != "pre" or m.ops.dry_run or _is_published(m, _merged_source(m, a)):
        return None
    it["state"], it["note"] = "todo", "main 이 바뀌어 다시 게시"
    return it


def _publishing(m, a):
    """대시보드를 게시했고 아직 병합하지 않은 다른 accept 의 key. 끝날 때까지 다른 게시는 기다린다: 여기에 끼어들면 그 change 의 화면이
    그 병합(수집기 코드)보다 늦어진다. 풀리기를 기다리는 병합 실패(blocked)는 며칠도 걸려 세지 않는다 — 풀리면 _stale_dashboard 가 다시 게시."""
    for key, o in m.actions.items():
        if (key != a.get("key") and o.get("kind", "accept") == "accept" and o.get("step") not in TERMINAL + ("blocked",)
                and not (o.get("deploy") or {}).get("merged") and (_dash_item(o) or {}).get("state") in DONE):
            return key
    return None


def _build_dashboard(m, src, wt, dc, what):
    """재료를 임시 폴더에 풀어 빌드 → 홈페이지 작업 트리에 커밋(push 는 부르는 쪽). 앞 판에만 있던 파일은 지운다."""
    out, tmp = os.path.join(wt, dc["dir"]), os.path.join(config.deploy_work_dir(), "dashboard-src")
    shutil.rmtree(tmp, ignore_errors=True)         # 끊긴 회차가 남긴 것
    os.makedirs(tmp)
    try:
        tar = os.path.join(tmp, "src.tar")
        m.ops.mut_git(["archive", "--format=tar", "-o", tar, src["tree"]], src["root"], "대시보드 꺼내기")
        code = os.path.join(tmp, src["dir"])
        with tarfile.open(tar) as t:
            t.extractall(code, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        if re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", dc["dir"]):      # 폴더 이름 하나일 때만(홈페이지 맨 위를 지우지 않게)
            shutil.rmtree(out, ignore_errors=True)
        m.ops.mut_cmd(["node", os.path.join(code, "tools", "build.mjs"), out] + dashboard_build_args(dc), code, "대시보드 빌드")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    paths = [dc["dir"]]
    for ld in dc["legacy_dirs"]:                  # 옛 주소 폴더는 넘김 페이지 · 마지막 sw.js 로(새 폴더와 같으면 건너뜀)
        if ld != dc["dir"]:
            legacyredirect.write(os.path.join(wt, ld), dc["base"])
            paths.append(ld)
    m.ops.mut_git(["add", "-A", "--"] + paths, wt, "git add")
    rc, _, _ = m.ops.git_rc(["diff", "--cached", "--quiet"], wt)
    if rc == 1:
        m.ops.mut_git(["commit", "-q", "-m", "change 보드 대시보드 — %s" % what], wt, "대시보드 커밋")


# ---- 대시보드: 무엇이 게시돼 있나 -----------------------------------------------------------------------
# 장부 dashboard.json = {"src": 만든 재료의 tree, "home": 홈페이지에 놓인 폴더의 tree, "at", "fail": {…}}. push 바로 앞에 비우고
# 끝나면 적는다 — 그 사이 끊기거나 push 결과를 모르면 「모름」이라 다음 회차가 홈페이지를 받아 견준다.

def _home_tree(m, root, rev, dc):
    rc, out, _ = m.ops.git_rc(["rev-parse", "--verify", "-q", "%s:%s" % (rev, dc["dir"])], root)
    return out.strip() if rc == 0 else None


def _home_now(m):
    """이 맥이 마지막으로 본 홈페이지 main 의 대시보드 폴더(받아 오지 않고 읽기만). 다른 작업 트리에서 올린 것도 같은 저장소라 보인다."""
    mc = machine_config()
    hc = homepage_cfg(mc)
    return _home_tree(m, hc["repo"], "refs/remotes/%s/%s" % (hc["remote"], hc["branch"]), dashboard_cfg(mc))


def _is_published(m, src):
    led = load_json(config.dashboard_ledger(), {}) or {}
    return bool(led.get("src")) and led["src"] == src["tree"] and led.get("home") == _home_now(m)


def _ledger_unknown():
    save_json(config.dashboard_ledger(), {"version": 1})


def _ledger_done(m, src, wt, dc):
    save_json(config.dashboard_ledger(), {"version": 1, "src": src["tree"], "home": _home_tree(m, wt, "HEAD", dc), "at": _iso(time.time())})


# ---- 대시보드: 병합된 main 에 맞추기(회차 끝) -------------------------------------------------------------

def sync_dashboard(m):
    """게시된 대시보드가 병합된 main 의 것과 다르면 main 으로 한 번 게시한다. 같으면 로컬 git 읽기 몇 번으로 끝(빌드 · 네트워크 없음).
    게시를 앞두었거나 게시하고 병합을 기다리는 accept 가 있으면 그것이 끝난 뒤에. 실패는 로그만 — 끝난 change 를 실패로 바꾸지 않고,
    main 이나 홈페이지가 바뀌거나 DASHBOARD_RETRY_SEC 이 지나야 다시 한다. 원격이 있는 저장소는 이 맥의 main 이 뒤처질 수 있어 하지 않는다."""
    src = None
    try:
        boards = [r for r in m.repos.values() if r.get("dashboard") and r.get("paths") and os.path.isdir(r["paths"][0])]
        if len(boards) != 1 or boards[0].get("repo"):
            return False
        if any(o.get("kind", "accept") == "accept" and o.get("step") not in TERMINAL + ("blocked",)
               and not (o.get("deploy") or {}).get("merged") and _dash_item(o) for o in m.actions.values()):
            return False
        try:
            mc = machine_config()
        except ConfigError:
            return False                                  # 까닭은 Accept 의 「실패: 반영 준비」가 보인다(1분마다 같은 로그를 쓰지 않게)
        hc, dc = homepage_cfg(mc), dashboard_cfg(mc)
        if (not hc["repo"] or not os.path.isdir(hc["repo"]) or os.path.realpath(hc["worktree"]) == os.path.realpath(hc["repo"])
                or not dc["client_id"] or not _sheet_id(dc)):
            return False                                  # 이 맥은 대시보드를 게시하지 않음
        root, ddir = boards[0]["paths"][0], boards[0]["dashboard"]
        _, sha = gitlocal.base_ref(root, False)
        src = _source(m, root, ddir, sha) if sha else None
        if not src or not _source(m, root, ddir + "/tools/build.mjs", sha) or _is_published(m, src):
            return False
        fail = (load_json(config.dashboard_ledger(), {}) or {}).get("fail") or {}
        if fail.get("src") == src["tree"] and fail.get("home") == _home_now(m) and 0 <= m.now - fail["at"] < config.DASHBOARD_RETRY_SEC:
            return False
        _ensure_worktree(m, hc)
        _fetch_home(m, hc)
        wt = hc["worktree"]
        m.ops.mut_git(["checkout", "-q", "--detach", "refs/remotes/%s/%s" % (hc["remote"], hc["branch"])], wt, "홈페이지 main 받기")
        base = m.ops.git(["rev-parse", "HEAD"], wt).strip()
        _build_dashboard(m, src, wt, dc, "main(%s)" % short(sha))
        head = m.ops.git(["rev-parse", "HEAD"], wt).strip()
        if head != base:
            _ledger_unknown()
            _push_home(m, hc)
            m.log("대시보드를 병합된 main(%s)에 맞춤 — 홈페이지 %s" % (short(sha), short(head)))
        _ledger_done(m, src, wt, dc)
        return head != base
    except Exception as e:      # Stop · GitError · 설정 꼴 틀림 — 이 회차의 다른 일은 이어 간다
        m.log("대시보드 맞추기 실패: %s" % (str(e) or repr(e))[:300])
        if src:
            try:
                led = load_json(config.dashboard_ledger(), {}) or {}
                led["fail"] = {"src": src["tree"], "home": _home_now(m), "at": m.now, "why": str(e)[:300]}
                save_json(config.dashboard_ledger(), dict(led, version=1))
            except Exception as e2:
                m.log("대시보드 실패 기록을 쓰지 못함: %r" % (e2,))
        return False


# ---- k8s PR(병합 뒤) ---------------------------------------------------------------------------------

def merge_k8s(m, a, it):
    repo, num = PR_RE.match(it["target"]).groups()
    live = pr_live(m.ops, repo, num)
    if live["state"] == "MERGED":
        it["state"], it["note"] = "done", "병합됨 %s" % short(live.get("mergeOid"))
        return "%s 이미 병합됨" % label(it)
    if live["state"] != "OPEN":
        raise Stop("실패: k8s PR %s — 닫힘" % it["target"])
    if live["draft"]:
        m.ops.planned(["gh pr ready %s -R %s   (초안 해제)" % (num, repo)])
        m.ops.mut_gh(["pr", "ready", str(num), "-R", repo], "k8s PR 초안 해제")
        raise Wait("%s 초안 해제 · 병합 기다림" % label(it))
    if live["mergeable"] == "CONFLICTING":
        raise Stop("실패: k8s PR %s — 충돌" % it["target"])
    if live["ci"] == "FAILURE":
        raise Stop("실패: k8s PR %s — CI 실패" % it["target"])
    if live["mergeable"] != "MERGEABLE" or live["ci"] == "PENDING":
        if m.now - it["startedAt"] > config.ACCEPT_CI_TIMEOUT_SEC:
            raise Stop("실패: k8s PR %s — 병합할 수 있게 되지 않음(60분)" % it["target"])
        raise Wait("%s 병합 기다림(%s)" % (label(it), "CI" if live["ci"] == "PENDING" else "병합 가능 여부"))
    m.ops.planned(["gh pr merge %s -R %s --merge --match-head-commit %s" % (num, repo, live["head"])])
    m.ops.mut_gh(["pr", "merge", str(num), "-R", repo, "--merge", "--match-head-commit", live["head"]], "k8s PR 병합")
    sha = None
    try:
        sha = pr_live(m.ops, repo, num).get("mergeOid")
    except Exception:
        pass
    it["state"], it["note"] = "done", "병합됨 %s" % (short(sha) or "?")
    return "%s 병합" % label(it)


# ---- 배포 확인(병합 뒤) -------------------------------------------------------------------------------

def deploy_check(m, a, it):
    """병합 sha 의 배포 실행(GitHub Actions)이 성공으로 끝나는지 — 그 뒤 (선택) 운영 주소의 번들에 그 글이 있는지."""
    sha, repo, wf = a.get("mergeSha"), a.get("repo"), it["target"]
    if not repo or not sha:
        it["state"], it["note"] = "skip", "병합 sha 를 모름"
        return "배포 확인 건너뜀"
    if not it.get("runDoneAt"):
        runs = m.ops.gh_json(["run", "list", "-R", repo, "--workflow", wf, "--commit", sha,
                              "--json", "databaseId,status,conclusion,url", "--limit", "5"]) or []
        if not runs:
            if m.now - it["startedAt"] > config.DEPLOY_RUN_APPEAR_SEC:
                raise Stop("실패: 배포 실행이 보이지 않음(%s · %s)" % (wf, short(sha)))
            raise Wait("배포 실행 기다림(%s)" % wf)
        r = runs[0]
        it["run"], it["runId"] = r.get("url"), r.get("databaseId")
        if r.get("status") != "completed":
            if m.now - it["startedAt"] > config.DEPLOY_RUN_TIMEOUT_SEC:
                raise Stop("실패: 배포 실행 시간 초과(%s · 60분)" % wf)
            raise Wait("배포 실행 중(%s)" % wf)
        if r.get("conclusion") != "success":
            it["runFailed"] = r.get("conclusion") or "?"     # (2026-12-25) 이 까닭으로 멈춘 것만 recheck 가 같은 실행을 다시 본다
            raise Stop(RUN_FAIL % (it["runFailed"], r.get("url") or wf))
        it["runDoneAt"] = m.now
    ok = check_ok(it)
    if it.get("url") and it.get("text"):
        if not bundle_has(m.ops, it["url"], it["text"]):
            if m.now - it["runDoneAt"] > config.DEPLOY_BUNDLE_WAIT_SEC:
                raise Stop("실패: 운영 번들에 「%s」 없음(%s)" % (it["text"], it["url"]))
            raise Wait("%s · 운영 번들 확인 기다림" % ok)
        it["state"], it["note"] = "done", "%s · 번들 확인" % ok
    else:
        it["state"], it["note"] = "done", ok
    return it["note"]


# ---- (2026-12-25) 멈춘 배포 확인 다시 보기 --------------------------------------------------------------
# 병합 뒤 배포 실행이 성공 말고 끝나 멈춘 accept(12-25 notes/process-board-first-workitem-view — Actions 의 「API rate limit
# exceeded」 한 번으로 failure)는 사람이 그 실행을 다시 돌릴 수 있다(gh run rerun — 실행 번호 그대로 · 시도만 늘어남). 멈춘 때부터
# DEPLOY_RECHECK_SEC 동안 같은 실행 하나를 DEPLOY_RECHECK_EVERY_SEC 마다 한 번 읽어, 마지막 시도가 성공으로 끝났으면 그 항목을 이어 가게
# 하고 「post」 걸음으로 다시 연다(번들 확인 · 남은 k8s PR 은 평소 관문 그대로). 실행이 안 보임 · 시간 초과 · 번들 없음 · 병합 전 멈춤 ·
# 그 밖의 멈춤은 건드리지 않는다.

RUN_FAIL = "실패: 배포 실행 %s(%s)"          # % (결론, 실행 주소 | 워크플로)
# GitHub Actions 실행 결론(success 말고) — runFailed 칸이 없는 옛 기록을 RUN_FAIL 꼴 그대로인지로만 알아볼 때
RUN_CONCLUSIONS = ("failure", "cancelled", "timed_out", "startup_failure", "action_required", "stale", "neutral", "skipped", "?")
RUN_FIELDS = "{status,conclusion,run_attempt,head_sha,updated_at,html_url}"     # gh api --jq — 답을 작게


def run_failed(it):
    """배포 확인 항목이 「배포 실행이 성공 말고 끝남」으로 실패했으면 그 결론(failure …), 아니면 None. runFailed 칸(12-25~)으로 안다.
    그 칸 전의 기록은 deploy_check 가 쓴 고정 꼴(RUN_FAIL · 기록한 실행 주소) 그대로인지로만 — 시간 초과 · 실행이 안 보임 · 번들 없음은 꼴이 다르다."""
    if it.get("kind") != "check" or it.get("phase") != "post" or it.get("state") != "fail":
        return None
    if it.get("runFailed"):
        return it["runFailed"]
    run = it.get("run")
    if not run or it.get("runDoneAt"):
        return None
    return next((c for c in RUN_CONCLUSIONS if it.get("note") == RUN_FAIL % (c, run)), None)


def run_id(a, it):
    """다시 읽을 실행 번호 — runId 칸(12-25~), 없으면 기록한 실행 주소 https://github.com/<그 저장소>/actions/runs/<번호>. 모르면 None."""
    if str(it.get("runId") or "").isdigit():
        return str(it["runId"])
    parts = [x for x in urllib.parse.urlparse(it.get("run") or "").path.split("/") if x]
    if (len(parts) >= 5 and "/".join(parts[:2]).lower() == (a.get("repo") or "").lower()
            and parts[2:4] == ["actions", "runs"] and parts[4].isdigit()):
        return parts[4]
    return None


def recheck_due(a, now):
    """이 회차에 다시 볼 배포 확인 항목(아니면 None) — 멈춘 accept · 병합 뒤 · 실행 결론으로 실패한 배포 확인 · 실행 번호를 앎 ·
    멈춘 지 DEPLOY_RECHECK_SEC 안 · 앞서 읽은 지 DEPLOY_RECHECK_EVERY_SEC 지남. 읽기는 하지 않는다."""
    if a.get("kind", "accept") != "accept" or a.get("step") != "stopped":
        return None
    if not (a.get("deploy") or {}).get("merged") or not a.get("repo") or not a.get("mergeSha"):
        return None
    if now - (a.get("stepAt") or 0) > config.DEPLOY_RECHECK_SEC:
        return None
    it = next((x for x in _items(a) if run_failed(x)), None)
    if it is None or not run_id(a, it):
        return None
    if now - (it.get("recheckedAt") or 0) < config.DEPLOY_RECHECK_EVERY_SEC:
        return None
    return it


def recheck(m, a, it):
    """그 실행을 한 번 읽는다(gh api repos/<저장소>/actions/runs/<번호> — 마지막 시도). → True = 성공으로 끝나 「post」 걸음으로 다시 열었음
    (부르는 쪽이 이 회차에 한 걸음 민다 — deploy_check 가 「배포 성공(다시 실행 · <때>)」로 끝내고 남은 항목 · 끝 결과로).
    False = 멈춤 그대로 — 다시 실행 중이면 항목 메모 「배포 다시 실행 중(<N>번째 시도 · <주소>)」, 다시 실패면 RUN_FAIL 꼴 메모.
    병합 sha 의 실행이 아니면(답이 다른 커밋) 아무것도 바꾸지 않는다. 읽기 오류는 밖으로(부르는 쪽이 로그만 — 간격은 이미 셈)."""
    rid = run_id(a, it)
    it["runFailed"], it["runId"] = run_failed(it), int(rid)     # 옛 기록도 칸으로 — 이제 메모를 바꿔도 다시 알아본다
    it["recheckedAt"] = m.now
    r = m.ops.gh_json(["api", "repos/%s/actions/runs/%s" % (a["repo"], rid), "--jq", RUN_FIELDS])
    if not isinstance(r, dict) or (r.get("head_sha") or "").lower() != a["mergeSha"].lower():
        return False
    url = r.get("html_url") or it.get("run") or rid
    if r.get("status") != "completed":
        it["note"] = "배포 다시 실행 중(%s번째 시도 · %s)" % (r.get("run_attempt") or "?", url)
        return False
    if r.get("conclusion") != "success":
        it["runFailed"] = r.get("conclusion") or "?"
        it["note"] = RUN_FAIL % (it["runFailed"], url)
        return False
    from .core import to_epoch
    it.pop("runFailed", None)
    it.update(state="run", runDoneAt=m.now, rerunAt=_kst_short(to_epoch(r.get("updated_at")) or m.now))
    it["note"] = check_ok(it)
    m._set(a, "post", "진행 중 — %s · %s" % (a["deploy"]["merged"], it["note"]))
    return True


def _kst_short(t):
    import datetime as dt
    from .core import KST
    return dt.datetime.fromtimestamp(t, KST).strftime("%m-%d %H:%M")


def bundle_has(ops, url, text, max_files=30):
    """운영 주소의 HTML 과 그 페이지가 부르는 같은 곳의 .js 에 글이 있는지(읽기만)."""
    html = ops.http_get(url) or ""
    if text in html:
        return True
    host = urllib.parse.urlparse(url).netloc
    srcs = re.findall(r"""<(?:script[^>]*\ssrc|link[^>]*\shref)=["']([^"']+\.m?js)(?:\?[^"']*)?["']""", html)
    seen = []
    for s in srcs:
        u = urllib.parse.urljoin(url, s)
        if urllib.parse.urlparse(u).netloc == host and u not in seen:
            seen.append(u)
    for u in seen[:max_files]:
        try:
            if text in (ops.http_get(u) or ""):
                return True
        except Exception:
            continue
    return False


def plan_lines(a):
    """dry-run 「그다음」 글."""
    items = _items(a)
    if not items:
        return ""
    return "반영: " + " → ".join("%s(%s)" % (label(x), "병합 전" if x["phase"] == "pre" else "병합 뒤") for x in items)

