#!/usr/bin/env python3
"""(v1.29) 아키텍처 자료 만들기 — 저장소마다 구성 요소 지도 · ERD · 스펙 목록. 1분 수집기와 따로 도는 주기 작업.

  python3 collector/atlas.py setup                    그래프 도구 설치(가상 환경 — 한 번만, 임베딩 모델은 받지 않음)
  python3 collector/atlas.py install [--print]        10분마다 `tick`(macOS launchd · 낮은 우선순위). --print 는 내용만 보임
  python3 collector/atlas.py uninstall | status
  python3 collector/atlas.py tick                     한 회차: 갱신 요청이 있거나 기본 가지가 움직인 저장소만 다시 만든다
  python3 collector/atlas.py build <약칭>… [--no-publish]   지금 만들기(시트에 싣지 않으려면 --no-publish)

언제 다시 만드나: 「갱신 요청」이 오면 바로 · 기본 가지에 새 커밋이 있고 마지막 갱신에서 한 시간이 지났으면(CHANGEBOARD_ATLAS_MIN_SEC) ·
아직 없으면. 실패하면 요청이 없는 한 여섯 시간 뒤에 다시 해 본다. 확인할 때마다 `git fetch` 로 기본 가지만 가져온다(CHANGEBOARD_ATLAS_FETCH=0 이면 안 함).
겹쳐 불려도 한 번에 하나만 돈다(atlas-run.lock) — 나중 것은 바로 끝나고, 도는 쪽이 끝나기 전에 새 요청을 다시 본다.
설명(테이블 · 칸 · 폴더 · 파일 · 함수)은 자료를 실은 뒤에 쓴다 — 글쓴이가 적어 둔 것이 먼저, 없는 것만 모델이(changeboard/atlasnotes.py).
자료 셋은 따로 바뀐다: 하나가 실패하면 그것만 지난 판으로 두고 까닭을 남긴다.

저장소는 읽기만 하고(git archive), 운영 DB · 원격 DB 에 접속하지 않는다. 비밀 · 설정 파일은 풀지도 읽지도 않는다(tools/code-graph).
"""
import argparse
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from changeboard import atlas, atlasnotes as notes, config, constitution, filelock, gitlocal, judge, scheduler, specmap, textutil  # noqa: E402

TOOL = os.path.join(os.path.dirname(HERE), "tools", "code-graph")
CACHE = os.environ.get("CHANGEBOARD_ATLAS_HOME") or os.path.join(config.STATE_DIR, "atlas")
MIN_SEC = int(os.environ.get("CHANGEBOARD_ATLAS_MIN_SEC", "3600"))
RETRY_SEC = 6 * 3600
BUILD_TIMEOUT = 45 * 60
EVERY_SEC = 600
PART_FILES = {"map": lambda n: n in ("core", "symbols"), "erd": lambda n: n == "erd", "specs": lambda n: n == "specs" or n.startswith("spec-")}
CALLS_MAX = int(os.environ.get("CHANGEBOARD_ATLAS_CALLS", "60"))      # 한 회차에 저장소 하나가 모델에 묻는 수
MODEL = "sonnet"
TRACE_CALLS = int(os.environ.get("CHANGEBOARD_ATLAS_TRACE_CALLS", "12"))      # 한 회차에 저장소 하나가 요구의 코드를 묻는 수(남은 것은 다음 회차에)
TRACE_MODEL = os.environ.get("CHANGEBOARD_ATLAS_TRACE_MODEL") or "haiku"  # 고른 후보 가운데서 고르는 일이라 작은 모델로 — 묶음과 원칙은 MODEL
DESCRIBE_SEC = 45 * 60           # 저장소 하나의 설명을 한 번 채우는 시간
TABS_SEC = 3600                  # 시트의 자료 탭이 그대로 있는지 보는 간격


def log(msg):
    print("%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def python_bin():
    return os.environ.get("CHANGEBOARD_ATLAS_PYTHON") or os.path.join(CACHE, "venv", "bin", "python")


def git(root, *args, timeout=60):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    try:
        r = subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def clone_of(repo):
    return next((p for p in repo["paths"] if os.path.exists(os.path.join(p, ".git"))), None)


def head_of(root, remote):
    """기본 가지의 지금 커밋 → (가지, 커밋). 원격이 있으면 그 가지를 먼저 가져온다."""
    for name in ("main", "master"):
        ref = "origin/" + name
        if git(root, "rev-parse", "--verify", "-q", ref + "^{commit}"):
            if remote and os.environ.get("CHANGEBOARD_ATLAS_FETCH") != "0":
                git(root, "fetch", "-q", "--no-tags", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (name, name), timeout=120)
            return ref, git(root, "rev-parse", ref + "^{commit}")
    for ref in ("main", "master", "HEAD"):
        c = git(root, "rev-parse", "--verify", "-q", ref + "^{commit}")
        if c:
            return ref, c
    return None, None


def out_dir(short):
    return os.path.join(CACHE, "out", short)


# ---- 한 저장소 만들기 ------------------------------------------------------------------------------------

def run_tool(short, root, ref, commit, gh, out):
    """그래프 도구 한 번(낮은 우선순위) → meta 또는 까닭 글."""
    py = python_bin()
    if not os.path.exists(py):
        return None, "그래프 도구가 설치되지 않음 — python3 collector/atlas.py setup"
    env = {k: v for k, v in os.environ.items() if not any(w in k.upper() for w in ("KEY", "TOKEN", "SECRET", "PASS"))}
    env.update(CODE_GRAPH_HOME=CACHE, PYTHONPATH=TOOL, PYTHONDONTWRITEBYTECODE="1")
    cmd = [py, "-m", "code_graph", "atlas", "--name", short, "--path", root, "--ref", ref, "--commit", commit, "--out", out, "--quiet"]
    if gh:
        cmd += ["--gh", gh]
    kw = {"preexec_fn": lambda: os.nice(10)} if os.name == "posix" else {}
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=CACHE, timeout=BUILD_TIMEOUT, **kw)
    except subprocess.TimeoutExpired:
        return None, "시간 초과(%d분)" % (BUILD_TIMEOUT // 60)
    except OSError as e:
        return None, "실행하지 못함(%s)" % type(e).__name__
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), None
    except (ValueError, IndexError):
        last = (r.stderr or "").strip().splitlines()[-1:] or ["출력 없음"]
        return None, "종료 코드 %d: %s" % (r.returncode, textutil.mask(last[0])[:300])


def merge(short, new, meta):
    """성공한 자료만 바꿔 넣는다 — 실패한 자료는 지난 판이 그대로 남는다."""
    dst = out_dir(short)
    os.makedirs(dst, mode=0o700, exist_ok=True)
    for part, mine in PART_FILES.items():
        if not (meta["parts"].get(part) or {}).get("ok"):
            continue
        fresh = {f for f in os.listdir(new) if f.endswith(".json") and mine(f[:-5])}
        for f in fresh:
            os.replace(os.path.join(new, f), os.path.join(dst, f))
        for f in os.listdir(dst):
            if f.endswith(".json") and mine(f[:-5]) and f not in fresh:
                os.unlink(os.path.join(dst, f))
    shutil.rmtree(new, ignore_errors=True)


def files_of(short):
    d = out_dir(short)
    out = {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".json") and not f.startswith("."):
            with open(os.path.join(d, f), "rb") as fh:
                out[f[:-5]] = fh.read()
    return out


def note(short, fn):
    with atlas.locked():
        d = atlas.load()
        fn(d["repos"].setdefault(short, {}), d)
        atlas.save(d)


def untraced(parts, trace):
    """스펙은 있는데 요구 → 코드(나 스펙끼리의 이음)만 만들지 못했나 — 새 커밋이 없어도 쉬었다가 다시 만든다."""
    return bool((parts.get("specs") or {}).get("specs")) and (trace or {}).get("ok") is False


def build(repo, now=None):
    """한 저장소를 만들고 상태를 적는다. → 하나라도 새로 만들었는지."""
    short, root = repo["short"], clone_of(repo)
    t0 = now or time.time()
    ref, commit = head_of(root, repo.get("repo")) if root else (None, None)
    if not commit:
        why = "이 컴퓨터에 저장소가 없음" if not root else "기본 가지를 찾지 못함"
        note(short, lambda r, d: (r.update(running=None, tryAfter=t0 + RETRY_SEC), d.update(requests=[q for q in d["requests"] if q["repo"] != short]),
                                  [r.setdefault("parts", {}).setdefault(p, {}).update(error=why, errorAt=t0) for p in PART_FILES]))
        return False
    # 요청은 시작할 때 걷는다 — 만드는 사이에 온 새 요청은 남아서 한 번 더 돈다
    note(short, lambda r, d: (r.update(running={"at": time.time(), "pid": os.getpid(), "asked": next((q for q in d["requests"] if q["repo"] == short), None)}, head=commit, checkedAt=time.time(), behind=0),
                              d.update(requests=[q for q in d["requests"] if q["repo"] != short])))
    new = os.path.join(CACHE, "new", short)
    os.makedirs(os.path.dirname(new), mode=0o700, exist_ok=True)
    meta, why = run_tool(short, root, ref, commit, repo.get("repo"), new)
    if meta:
        ctx = os.path.join(new, "ctx.json")          # 설명의 근거 줄 — 자료가 아니라 이 작업만 읽는 것(시트에 싣지 않음)
        if os.path.exists(ctx):
            os.makedirs(os.path.join(CACHE, "ctx"), mode=0o700, exist_ok=True)
            os.chmod(ctx, 0o600)
            os.replace(ctx, os.path.join(CACHE, "ctx", short + ".json"))
        if (meta.get("trace") or {}).get("ok"):      # 요구 → 코드. 만들지 못했으면 지난 판을 그대로 둔다
            for name, d in (("trace", out_dir(short)), ("ask", os.path.join(CACHE, "ask"))):
                os.makedirs(d, mode=0o700, exist_ok=True)
                f = os.path.join(new, name + ".json")
                os.chmod(f, 0o600)
                os.replace(f, os.path.join(d, name + ".json" if name == "trace" else short + ".json"))
        if (meta.get("rel") or {}).get("ok"):        # (v1.45) 스펙끼리 · 테이블의 이음
            os.chmod(os.path.join(new, "rel.json"), 0o600)
            os.replace(os.path.join(new, "rel.json"), os.path.join(out_dir(short), "rel.json"))
        elif meta.get("rel"):
            log("[%s] 스펙끼리의 이음을 만들지 못함: %s" % (short, meta["rel"].get("error")))
        merge(short, new, meta)
    done = time.time()

    def put(r, d):
        r["running"] = None
        bad = False
        for part in PART_FILES:
            p = r.setdefault("parts", {}).setdefault(part, {})
            got = (meta or {}).get("parts", {}).get(part) or {"ok": False, "error": why}
            if got.get("ok"):
                r["parts"][part] = {k: v for k, v in got.items() if k not in ("ok", "at")}
                r["parts"][part]["at"] = done
            else:
                p.update(error=got.get("error") or "까닭을 모름", errorAt=done)
                bad = True
        bad = bad or untraced(r["parts"], (meta or {}).get("trace")) or untraced(r["parts"], (meta or {}).get("rel"))
        r["tryAfter"] = done + RETRY_SEC if bad else 0
        r["trace"] = (meta or {}).get("trace") or r.get("trace") or ({"ok": None, "error": "도구가 만들지 않음"} if meta else None)      # 요구 → 코드(만든 적이 있는지 · 실패 까닭)
        r["rel"] = (meta or {}).get("rel") or r.get("rel") or ({"ok": None, "error": "도구가 만들지 않음"} if meta else None)              # (v1.45) 스펙끼리 · 테이블의 이음
        r["builtAt"] = done
    note(short, put)
    log("[%s] %s · %.0f초%s" % (short, commit[:8], done - t0, " · 실패: " + why if why else ""))
    return bool(meta)


# ---- 설명(모델) ------------------------------------------------------------------------------------------

def describe(short, ask=None, stop=lambda: False, force=False):
    """글쓴이가 적어 두지 않은 테이블 · 칸 · 폴더 · 파일 · 함수의 설명을 채운다(notes.json). → 자료가 바뀌었는지.
    읽힌 글이 같으면 다시 묻지 않는다. 한 회차에 묻는 수는 CHANGEBOARD_ATLAS_CALLS 까지 — 남은 것은 다음 회차에 이어서. CHANGEBOARD_ATLAS_ABOUT=0 이면 쓰지 않는다."""
    d = out_dir(short)
    ctx, core = notes.read_json(os.path.join(CACHE, "ctx", short + ".json")), notes.read_json(os.path.join(d, "core.json"))
    if os.environ.get("CHANGEBOARD_ATLAS_ABOUT") == "0" or not ctx:
        return False
    with atlas.locked():
        old = (atlas.load()["repos"].get(short) or {}).get("notes") or {}
    now = time.time()
    if not force and ((old.get("tryAfter") or 0) > now or
                      (old.get("commit") == ctx["commit"] and not old.get("left") and now - (old.get("fullAt") or 0) < notes.DIR_DAYS * 86400)):
        return False
    data, st = notes.write(short, ctx, core, os.path.join(CACHE, "desc", short + ".json"), ask or ask_model, CALLS_MAX,
                           stop=lambda: stop() or time.time() - now > DESCRIBE_SEC, log=log)
    notes.save(os.path.join(d, "notes.json"), data)
    now = time.time()
    dead = bool(st["failed"]) and st["failed"] == st["calls"]
    note(short, lambda r, _: r.update(notes=dict(st, at=now, commit=ctx["commit"], tryAfter=now + RETRY_SEC if dead else 0, fullAt=old.get("fullAt") if st["left"] else now,
                                                 error="모델이 답하지 않음" if dead else "", tables=len(data["t"]), parts=len(data["d"]) + len(data["f"]) + len(data["s"]))))
    log("[%s] 설명 — 물음 %d(실패 %d) · %.0f초 · 넣은 토큰 %d · 나온 토큰 %d · 남은 것 %d" % (short, st["calls"], st["failed"], st["seconds"], st["in"], st["out"], st["left"]))
    return st["calls"] > st["failed"] or old.get("commit") != ctx["commit"]


def relate(short, repos, ask=None, stop=lambda: False, force=False):
    """(v1.42) 스펙의 업무 묶음 · 관련 원칙 · 구현한 코드의 추정을 채운다(groups.json). → 자료가 바뀌었는지.
    설명과 같은 때에 돌고, CHANGEBOARD_ATLAS_ABOUT=0 이면 묻지 않는다."""
    d = out_dir(short)
    read = lambda *p: notes.read_json(os.path.join(*p))
    specs, trace = (read(d, "specs.json") or {}).get("specs") or [], read(d, "trace.json")
    if os.environ.get("CHANGEBOARD_ATLAS_ABOUT") == "0" or not specs or not trace:
        return False
    with atlas.locked():
        old = (atlas.load()["repos"].get(short) or {}).get("tree") or {}
    now = time.time()
    try:
        con = constitution.load(short, repos)
    except gitlocal.GitError:
        con = False
    rules_h = hashlib.sha1(json.dumps([[p["id"], p["rule"]] for p in (con or {}).get("principles") or []], ensure_ascii=False).encode()).hexdigest()[:12] if con is not False else old.get("rules")
    before, rest = read(d, "groups.json"), not force and (old.get("tryAfter") or 0) > now
    if rest and (before or {}).get("commit") == trace["commit"]:
        return False
    if not force and not rest and (old.get("commit") == trace["commit"] and not old.get("left") and old.get("rules") == rules_h):
        return False
    core, sy = read(d, "core.json"), read(d, "symbols.json")
    syms = [(core["files"][x[0]][0], x[1], x[3]) for x in sy["syms"]] if core and sy and core.get("commit") == sy.get("commit") else []
    st, t0 = {"calls": 0, "failed": 0, "in": 0, "out": 0, "cost": 0.0}, now
    lock = threading.Lock()

    def one(text, what):
        ans, info = (ask or ask_model)(text, *(() if ask else (TRACE_MODEL if what == "code" else MODEL,)))
        with lock:
            st["calls"] += 1
            st["failed"] += not isinstance(ans, dict)
            for k in ("in", "out", "cost"):
                st[k] += (info or {}).get(k) or 0
        return ans
    private = {r["short"] for r in repos if r.get("customer_private")}      # 고객 비공개 저장소의 업무 이름은 어느 쪽으로도 오가지 않는다
    data, left = specmap.write(short, specs, trace, read(CACHE, "ask", short + ".json"), syms, con, (lambda *_: None) if rest else one, 0 if rest else TRACE_CALLS,
                               [] if short in private else [r["short"] for r in repos if r.get("atlas", True) and r["short"] not in private], stop=lambda: stop() or time.time() - t0 > DESCRIBE_SEC)
    notes.save(os.path.join(d, "groups.json"), data)
    if rest:                              # 모델이 쉬는 동안 새 커밋 — 묻지 않고 고른 코드의 자리만 새 자료에 맞췄다
        return data != before
    dead, now = bool(st["failed"]) and st["failed"] == st["calls"], time.time()
    note(short, lambda r, _: r.update(tree=dict(st, at=now, commit=trace["commit"], rules=rules_h, left=left, reqs=data["left"], cost=round(st["cost"], 3), seconds=round(now - t0, 1), groups=len(data["groups"]),
                                                total=round((old.get("total") or 0) + st["cost"], 3), tryAfter=now + RETRY_SEC if dead else 0, error="모델이 답하지 않음" if dead else "")))
    log("[%s] 스펙 묶음 %d · 물음 %d(실패 %d) · %.0f초 · $%.2f · 남은 것 %d" % (short, len(data["groups"]), st["calls"], st["failed"], now - t0, st["cost"], left))
    return data != before


def ask_model(prompt, model=MODEL):
    """헤드리스 Claude 한 번(도구 없음 · MCP 없음 · 세션 남기지 않음 — 조사 에이전트와 같은 방식) → (답 JSON 또는 None, 쓴 양)."""
    exe = shutil.which("claude") or next((p for p in ("/opt/homebrew/bin/claude", os.path.expanduser("~/.local/bin/claude")) if os.path.exists(p)), None)
    if not exe:
        return None, {}
    env = judge.clean_env()
    try:
        r = subprocess.run([exe, "-p", "--model", model, "--restricted", "--tools", "", "--permission-mode", "dontAsk", "--strict-mcp-config",
                            "--no-session-persistence", "--output-format", "json"], input=prompt, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=600, env=env, cwd=CACHE)
        got = json.loads(r.stdout.strip().splitlines()[-1])
        if r.returncode or got.get("is_error"):
            return None, {}
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None, {}
    u = got.get("usage") or {}
    info = {"in": sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")), "out": u.get("output_tokens") or 0,
            "cost": got.get("total_cost_usd") or 0}
    try:
        text = got.get("result") or ""
        return json.loads(text[text.index("{"):text.rindex("}") + 1]), info
    except (ValueError, AttributeError):
        return None, info


# ---- 바뀐 범위와 돌릴 시험(v1.45) --------------------------------------------------------------------------

SCOPES_MAX, SCOPE_BYTES, SCOPE_FILE = 30, 200_000, 20_000_000
SCOPE_FORMAT = "affected-tests/1"                                          # 도구가 있던 칸의 뜻을 바꾸면 숫자가 오른다


def scope_of(d):
    """도구의 답 하나 → 그림이 쓰는 칸만. 고르기에 실패한 답이거나, 꼴이 다르거나, 저장소 밖을 가리키면 None. 바뀐 파일과 다른 까닭은 글로만 적은 것도 받는다."""
    inside = lambda p: isinstance(p, str) and bool(p) and not p.startswith(("/", "~")) and ".." not in p.split("/")      # 저장소 안의 경로만
    rows = lambda v: isinstance(v, list) and all(isinstance(x, dict) for x in v)
    names = lambda v: v is None or isinstance(v, list) and all(inside(x) for x in v)
    if not isinstance(d, dict) or d.get("ok") is False or (d.get("format") or SCOPE_FORMAT) != SCOPE_FORMAT or not isinstance(d.get("changed"), list) or not rows(d.get("tests")):
        return None
    out = {"changed": [c.get("file") if isinstance(c, dict) else c for c in d["changed"]], "tests": []}
    if not all(inside(p) for p in out["changed"]):
        return None
    for t in d["tests"]:
        also = t.get("also") or []
        if not (inside(t.get("test")) and t.get("why") and isinstance(also, list) and names(t.get("path")) and all(inside(t[k]) for k in ("file", "module") if t.get(k))):
            return None
        row = {k: t[k] for k in (("test", "file", "why") if t.get("file") else ("test", "module", "why", "path")) if t.get(k)}      # 파일 자리를 알면 길은 싣지 않는다
        out["tests"].append(dict(row, also=[w for w in (a.get("why") if isinstance(a, dict) else a for a in also) if isinstance(w, str)]))
    for k in ("widened", "unmatched"):                                     # 없으면 없는 대로 싣는다
        if d.get(k) is not None:
            if not rows(d[k]) or not all((not x.get("file") or inside(x["file"])) and names(x.get("modules")) for x in d[k]):
                return None
            out[k] = [{y: x[y] for y in ("file", "why", "tests") if y in x} for x in d[k]]
    out.update({k: d[k] for k in ("selected", "all") if k in d})
    return out


def scopes(short):
    """시험을 고르는 도구(`affected-tests`)가 낸 결과를 관계 그림이 읽는 자료(scopes.json)로 옮긴다. → 바뀌었는지.

    결과를 두는 곳: <CACHE>/scopes/<약칭>/<change 이름>.json. 여기서 범위를 셈하거나 고치지 않는다 — 꼴이 다르거나 너무 큰 것은 건너뛴다."""
    src, dst = os.path.join(CACHE, "scopes", short), os.path.join(out_dir(short), "scopes.json")
    if not os.path.isdir(src) or not os.path.isdir(out_dir(short)):
        return False
    got = {}
    clean = lambda v: textutil.mask(v) if isinstance(v, str) else [clean(x) for x in v] if isinstance(v, list) else {k: clean(x) for k, x in v.items()} if isinstance(v, dict) else v
    found = sorted((f for f in os.scandir(src) if f.name.endswith(".json") and f.is_file(follow_symlinks=False)), key=lambda f: -f.stat().st_mtime)
    for f in found[:SCOPES_MAX]:
        d = notes.read_json(f.path) if f.stat().st_size <= SCOPE_FILE else None
        one = scope_of(d)
        if not one or len(json.dumps(one, ensure_ascii=False).encode()) > SCOPE_BYTES:
            why = "시험을 고르지 못한 결과라" if isinstance(d, dict) and d.get("ok") is False else "너무 커서" if one or f.stat().st_size > SCOPE_FILE else "꼴이 달라"
            log("[%s] 고른 시험을 %s 건너뜀: %s" % (short, why, f.name))
            continue
        got[f.name[:-5]] = clean(one)
    if got == (notes.read_json(dst) or {}):
        return False
    notes.save(dst, got)
    return True


# ---- 시트에 싣기 -----------------------------------------------------------------------------------------

def publish(short, client=None):
    files = files_of(short)
    if not files:
        return False
    digest = hashlib.sha1(b"".join(k.encode() + v for k, v in sorted(files.items()))).hexdigest()
    with atlas.locked():
        pub = (atlas.load()["repos"].get(short) or {}).get("published") or {}
    if pub.get("hash") == digest and not pub.get("error"):
        return False
    try:
        from changeboard.sheet import load_json, make_client
        sid = (load_json(config.SHEET_FILE, None) or {}).get("spreadsheetId")
        if not sid:
            raise RuntimeError("시트가 아직 없음")
        got = atlas.publish(client or make_client(), sid, short, files)
        note(short, lambda r, d: r.update(published={"at": time.time(), "hash": digest, "chars": got["chars"], "rows": got["rows"]}))
        log("[%s] 시트에 실음 · %d줄 · %.1fMB" % (short, got["rows"], got["chars"] / 1e6))
        return True
    except Exception as e:
        why = textutil.mask("%s: %s" % (type(e).__name__, e))[:200]
        note(short, lambda r, d: r.setdefault("published", {}).update(error=why, errorAt=time.time()))
        log("[%s] 시트에 싣지 못함: %s" % (short, why))
        return False


def keep_tabs(repos, client=None, now_=False):
    """한 시간에 한 번(갱신 요청을 처리한 회차는 바로) — 실은 자료 탭이 시트에 그대로 있는지 본다. 없어졌으면 다시 싣게 표시하고, 보호가 풀렸으면 다시 건다."""
    with atlas.locked():
        d = atlas.load()
    shorts = [r["short"] for r in repos if ((d["repos"].get(r["short"]) or {}).get("published") or {}).get("hash")]
    if not shorts or (not now_ and time.time() - (d.get("tabsAt") or 0) < TABS_SEC):
        return
    try:
        from changeboard.sheet import load_json, make_client
        gone, fixed = atlas.check_tabs(client or make_client(), (load_json(config.SHEET_FILE, None) or {}).get("spreadsheetId"), shorts)
    except Exception as e:
        log("자료 탭을 확인하지 못함: %s" % textutil.mask(repr(e))[:200])
        return
    with atlas.locked():
        d = atlas.load()
        d["tabsAt"] = time.time()
        for s in gone:
            d["repos"][s]["published"].update(hash=None, error="시트에서 자료 탭이 없어짐", errorAt=time.time())
        atlas.save(d)
    if gone or fixed:
        log("자료 탭 확인 — 없어짐 %d · 보호 고침 %d" % (len(gone), fixed))


# ---- 회차 ------------------------------------------------------------------------------------------------

def due(repo, now):
    """이 저장소를 지금 다시 만들지 → 까닭 글 또는 None. 기본 가지의 지금 커밋과 앞선 커밋 수도 적는다."""
    short = repo["short"]
    with atlas.locked():
        d = atlas.load()
    r = d["repos"].get(short) or {}
    if any(q["repo"] == short for q in d["requests"]):
        return "갱신 요청"
    root = clone_of(repo)
    if not root:
        return None if r.get("parts") and (r.get("tryAfter") or 0) > now else "처음"
    _, head = head_of(root, repo.get("repo"))
    commits = [(r.get("parts") or {}).get(p, {}).get("commit") for p in PART_FILES]
    base = commits[0]
    behind = int(git(root, "rev-list", "--count", "%s..%s" % (base, head)) or 0) if base and head and base != head else 0
    note(short, lambda x, _: x.update(head=head, behind=behind, checkedAt=now))
    if (r.get("tryAfter") or 0) > now:       # 실패한 뒤 쉬는 동안에도 지금 커밋은 확인한다
        return None
    if not all(commits):
        return "처음"
    if r.get("parts", {}).get("specs", {}).get("specs") and not r.get("trace"):      # (v1.42) 앞선 판이 만든 자료에는 요구 → 코드가 없다
        return "요구 → 코드를 처음"
    if untraced(r.get("parts") or {}, r.get("trace")):
        return "요구 → 코드를 다시"
    if r.get("parts", {}).get("specs", {}).get("specs") and (r.get("trace") or {}).get("ok") and not r.get("rel"):      # (v1.45) 앞선 판이 만든 자료에는 스펙끼리의 이음이 없다
        return "스펙끼리의 이음을 처음"
    if untraced(r.get("parts") or {}, r.get("rel")):
        return "스펙끼리의 이음을 다시"
    if any(c != head for c in commits) and now - (r.get("builtAt") or 0) >= MIN_SEC:
        return "새 커밋"
    return None


def tick(repos, publish_=True, only=None, force=False, rounds=5):
    os.makedirs(CACHE, mode=0o700, exist_ok=True)
    config.ensure_dirs()
    from changeboard.runner import Log
    Log._trim(plist()["StandardOutPath"])      # 로그는 수집기처럼 1MB 에서 줄인다
    f = filelock.open_lock(atlas.run_lock_path())
    try:
        filelock.lock(f, blocking=False)
    except OSError:
        f.close()
        log("다른 회차가 도는 중 — 그 회차가 새 요청도 함께 봄")
        return 0
    try:
        with atlas.locked():             # 잠금을 잡았으니 남은 「만드는 중」은 죽은 회차의 것
            d = atlas.load()
            for r in d["repos"].values():
                q = (r.get("running") or {}).get("asked")
                if q and not any(x["repo"] == q["repo"] for x in d["requests"]):
                    d["requests"].append(q)      # 만들다 죽은 회차가 걷어 간 요청 — 되살려 다시 만든다
                r["running"] = None
            atlas.save(d)
        picked = [r for r in repos if r.get("atlas", True) and (not only or r["short"] in only)]
        asked = False

        def asked_again():
            with atlas.locked():
                return bool({q["repo"] for q in atlas.load()["requests"]} & {r["short"] for r in picked})
        for i in range(rounds):
            todo = [(r, "지금 만들기") for r in picked] if force and i == 0 else [(r, w) for r, w in ((r, due(r, time.time())) for r in picked) if w]
            for r, why in todo:
                asked = asked or why == "갱신 요청"
                log("[%s] 만들기 시작 — %s" % (r["short"], why))
                build(r)
                if publish_:
                    publish(r["short"])
            for r in picked:              # (v1.45) 새로 놓인 「고른 시험」 — 파일을 볼 뿐이라 회차마다 봐도 가볍다
                try:
                    if scopes(r["short"]) and publish_:
                        publish(r["short"])
                except Exception as e:    # 없어도 되는 자료 — 나머지를 막지 않는다
                    log("[%s] 고른 시험 건너뜀: %r" % (r["short"], e))
            for r in picked:              # 지도와 ERD 를 먼저 싣고, 오래 걸리는 설명은 그 뒤에. 그 사이 새 요청이 오면 멈추고 요청부터
                if asked_again():
                    break
                for what, fill in (("스펙 묶음", lambda: relate(r["short"], repos, stop=asked_again, force=force and i == 0)),
                                   ("설명", lambda: describe(r["short"], stop=asked_again, force=force and i == 0))):
                    try:
                        if fill() and publish_:
                            publish(r["short"])
                    except Exception as e:    # 둘 다 없어도 된다
                        log("[%s] %s 건너뜀: %r" % (r["short"], what, e))
            if not asked_again():
                break
        if publish_:
            keep_tabs(picked, now_=asked)
        if publish_:                      # 지난번에 싣지 못한 것 · 시트에서 없어진 것
            with atlas.locked():
                st = atlas.load()["repos"]
                retry = [r["short"] for r in picked if ((st.get(r["short"]) or {}).get("published") or {}).get("error")]
            for s in retry:
                publish(s)
        return 0
    finally:
        filelock.unlock(f)
        f.close()


# ---- 설치 ------------------------------------------------------------------------------------------------

def plist():
    return {"Label": atlas.LABEL, "ProgramArguments": [scheduler.python_exe("launchd"), "-W", "ignore", os.path.join(HERE, "atlas.py"), "tick"],
            "StartInterval": EVERY_SEC, "RunAtLoad": True, "ProcessType": "Background", "Nice": 10, "LowPriorityIO": True, "WorkingDirectory": HERE,
            "StandardOutPath": os.path.join(config.STATE_DIR, "atlas.out"), "StandardErrorPath": os.path.join(config.STATE_DIR, "atlas.out"),
            "EnvironmentVariables": scheduler.job_env("launchd")}


def install(dry):
    data = plistlib.dumps(plist())
    if dry:
        print(data.decode())
        return 0
    if sys.platform != "darwin":
        print("이 명령은 macOS 만 — 리눅스는 10분마다 이 명령을 부르세요: %s %s tick" % (sys.executable, os.path.join(HERE, "atlas.py")))
        return 1
    if not os.path.exists(python_bin()):
        print("먼저: python3 collector/atlas.py setup")
        return 1
    p = scheduler.plist_path(atlas.LABEL)
    dom = "gui/%d" % os.getuid()
    if os.path.exists(p):
        subprocess.run(["launchctl", "bootout", "%s/%s" % (dom, atlas.LABEL)], stderr=subprocess.DEVNULL)
    with open(p, "wb") as f:
        f.write(data)
    r = subprocess.run(["launchctl", "bootstrap", dom, p])
    print("올림: %s(10분마다) · 로그 %s" % (atlas.LABEL, plist()["StandardOutPath"]) if r.returncode == 0 else "올리기 실패")
    return r.returncode


def uninstall():
    subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (os.getuid(), atlas.LABEL)], stderr=subprocess.DEVNULL)
    p = scheduler.plist_path(atlas.LABEL)
    if os.path.exists(p):
        os.remove(p)
    print("내림: %s" % atlas.LABEL)
    return 0


def setup():
    """가상 환경 하나(그래프 도구 + SQL 문법기). 임베딩 모델은 받지 않는다 — 화면 자료에는 쓰지 않는다."""
    v = os.path.dirname(os.path.dirname(python_bin()))
    os.makedirs(CACHE, mode=0o700, exist_ok=True)
    uv = shutil.which("uv")
    base = next((shutil.which(p) for p in ("python3.13", "python3.12", "python3.11", "python3.10") if shutil.which(p)), None)
    if not uv and not base:
        print("Python 3.10 이상 또는 uv 가 필요해요")
        return 1
    if not os.path.exists(python_bin()):
        r = subprocess.run([uv, "venv", "--python", base or "3.12", v] if uv else [base, "-m", "venv", v])
        if r.returncode:
            return r.returncode
    return subprocess.run([uv, "pip", "install", "--python", python_bin(), TOOL] if uv else [python_bin(), "-m", "pip", "install", TOOL]).returncode


def status():
    with atlas.locked():
        d = atlas.load()
    for row in atlas.rows(config.load_repos(), time.time(), d):
        print("%-11s %-8s %-6s %s %s %s %s" % (row[0], row[1], row[2], row[3] or "-", (row[4] or "-")[:8], row[6], row[7]))
    if sys.platform == "darwin":
        r = subprocess.run(["launchctl", "print", "gui/%d/%s" % (os.getuid(), atlas.LABEL)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("주기 작업: %s" % ("올라 있음" if r.returncode == 0 else "올라 있지 않음 — python3 collector/atlas.py install"))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("setup", "uninstall", "status", "tick"):
        sub.add_parser(c)
    sub.add_parser("install").add_argument("--print", dest="dry", action="store_true")
    b = sub.add_parser("build")
    b.add_argument("repo", nargs="+")
    b.add_argument("--no-publish", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "install":
        return install(a.dry)
    if a.cmd == "tick":
        return tick(config.load_repos())
    if a.cmd == "build":
        repos = config.load_repos()
        unknown = set(a.repo) - {r["short"] for r in repos}
        if unknown:
            print("모르는 저장소: %s" % ", ".join(sorted(unknown)), file=sys.stderr)
            return 2
        return tick(repos, publish_=not a.no_publish, only=set(a.repo), force=True)
    return {"setup": setup, "uninstall": uninstall, "status": status}[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
