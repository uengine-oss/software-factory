"""(v1.6) Accept = 운영 반영 — change 폴더의 deploy.json(작업자가 씀)과 이 맥의 반영 설정을 읽는 쪽(바꾸는 일 없음).

deploy.json 꼴(약속 — 수집기는 모양만 본다, 글의 뜻은 읽지 않는다):
    {"prod_sql": [{"file": "server/sql/078_x.sql", "verify": "server/sql/verify/078_x.sql"}],   ← 병합 전, 여러 번 돌려도 되는 SQL
     "homepage": [{"branch": "publish/1207"}],                                               ← 홈페이지 저장소의 가지
     "k8s_prs": ["example-org/app-k8s#16"],                                                  ← 함께 병합할 매니페스트 PR
     "deploy_check": {"workflow": "app-build-and-deploy",                                    ← 병합 sha 의 배포 실행
                      "url": "https://…/app/", "bundle_text": "새 글"}}                       ← (선택) 운영 번들에 그 글
칸은 모두 선택이고, 모르는 칸이 있으면 꼴 틀림이다(오타가 조용히 빠지지 않게). 대시보드는 저장소 설정(repos.json
"dashboard")의 폴더를 바꾼 change 면 deploy.json 이 없어도 저절로 켠다.

운영 반영은 이 맥 설정(<설정 폴더>/deploy.json)이 있을 때만 켜진다. 설정이 없으면 반영 항목이 있는 Accept 만
「실패: 반영 준비 — 설정 없음(…)」으로 멈추고(아무것도 바꾸기 전), 항목이 없는 Accept 는 예전처럼 병합만 한다.

반영 항목(item) 하나 = {"id", "kind": sql|homepage|dashboard|k8s|check, "target", "phase": pre|post, "state", "note", …}.
pre = 병합 전(운영 SQL · board 대시보드를 싣는 홈페이지 push), post = 병합 뒤(k8s PR · 홈페이지 push · 배포 확인).
"""
import json
import os
import re

from . import config

TOP_KEYS = ("prod_sql", "homepage", "k8s_prs", "deploy_check")
KIND_KO = {"sql": "운영 SQL", "homepage": "홈페이지", "dashboard": "대시보드", "k8s": "k8s PR", "check": "배포 확인"}
STATE_KO = {"todo": "할 일", "run": "하는 중", "done": "끝", "skip": "건너뜀", "fail": "실패"}
PHASE_KO = {"pre": "병합 전", "post": "병합 뒤"}
DONE = ("done", "skip")
PATH_RE = re.compile(r"^[\w.@+/-]+$")
BRANCH_RE = re.compile(r"^[\w.@+/-]+$")
PR_RE = re.compile(r"^([\w.-]+/[\w.-]+)#([1-9][0-9]{0,6})$")
MAX_ITEMS = 20
DEFAULT_K8S_REPOS = ()     # 허용 목록 — 비어 있으면 k8s PR 항목은 반영 준비에서 멈춘다(이 맥 설정 k8s_repos 로 연다)
# 운영 SQL 도구(작업 공간 .claude/tools/run_prod_sql.py — 사람이 로그인해 둔 Chrome 의 DB 콘솔 SQL 편집기로 파일 하나를 돌린다)
DEFAULT_SQL_RUNNER = os.path.join(config.WORKSPACE_DIR, ".claude", "tools", "run_prod_sql.py")
DEFAULT_CDP = None         # 그 Chrome 의 원격 디버깅 주소(예 http://127.0.0.1:<포트>) — 이 맥 설정 cdp 로만 준다


def _bad_path(p, ext):
    """저장소 안의 상대 경로인지(.. · 절대 경로 · 빈칸 없음). → 까닭 또는 None."""
    if not isinstance(p, str) or not p.strip():
        return "이 비었음"
    if p.startswith("/") or "\\" in p or any(x in ("", ".", "..") for x in p.split("/")):
        return "은 저장소 안 상대 경로여야 함(%s)" % p
    if not PATH_RE.match(p):
        return "에 쓸 수 없는 글자가 있음(%s)" % p
    if ext and not p.endswith(ext):
        return "은 %s 파일이어야 함(%s)" % (ext, p)
    return None


def _bad_branch(b):
    if not isinstance(b, str) or not b:
        return "가지 이름이 비었음"
    if (not BRANCH_RE.match(b) or b.startswith(("-", "/")) or b.endswith(("/", ".lock", "."))
            or ".." in b or "//" in b or b in ("HEAD", "main", "master")):
        return "쓸 수 없는 가지 이름(%s)" % b
    return None


def parse_deploy(text):
    """deploy.json 글 → (꼴, 까닭). 파일이 없으면(None) (None, None). 꼴 = {prod_sql, homepage, k8s_prs, deploy_check}."""
    if text is None:
        return None, None
    try:
        d = json.loads(text)
    except ValueError as e:
        return None, "JSON 이 아님(%s)" % str(e).split(":")[0]
    if not isinstance(d, dict):
        return None, "맨 위가 객체가 아님"
    bad = sorted(k for k in d if k not in TOP_KEYS)
    if bad:
        return None, "모르는 칸: %s" % ", ".join(bad)
    out = {"prod_sql": [], "homepage": [], "k8s_prs": [], "deploy_check": None}
    sql = d.get("prod_sql", [])
    if not isinstance(sql, list):
        return None, "prod_sql 은 목록이어야 함"
    for i, it in enumerate(sql):
        if not isinstance(it, dict) or not set(it) <= {"file", "verify"}:
            return None, "prod_sql[%d] 은 {\"file\", \"verify\"(선택)}" % i
        err = _bad_path(it.get("file"), ".sql")
        if err:
            return None, "prod_sql[%d].file %s" % (i, err)
        v = it.get("verify")
        if v is not None:
            err = _bad_path(v, ".sql")
            if err:
                return None, "prod_sql[%d].verify %s" % (i, err)
            if v == it["file"]:
                return None, "prod_sql[%d].verify 가 file 과 같음" % i
        if any(x["file"] == it["file"] for x in out["prod_sql"]):
            return None, "prod_sql 에 같은 파일이 두 번(%s)" % it["file"]
        out["prod_sql"].append({"file": it["file"], "verify": v})
    hp = d.get("homepage", [])
    if not isinstance(hp, list):
        return None, "homepage 는 목록이어야 함"
    for i, it in enumerate(hp):
        if not isinstance(it, dict) or set(it) != {"branch"}:
            return None, "homepage[%d] 은 {\"branch\": 가지}" % i
        err = _bad_branch(it["branch"])
        if err:
            return None, "homepage[%d] %s" % (i, err)
        if it["branch"] in out["homepage"]:
            return None, "homepage 에 같은 가지가 두 번(%s)" % it["branch"]
        out["homepage"].append(it["branch"])
    k8s = d.get("k8s_prs", [])
    if not isinstance(k8s, list):
        return None, "k8s_prs 는 목록이어야 함"
    for i, it in enumerate(k8s):
        if not isinstance(it, str) or not PR_RE.match(it):
            return None, "k8s_prs[%d] 은 \"owner/repo#번호\"" % i
        if it not in out["k8s_prs"]:
            out["k8s_prs"].append(it)
    dc = d.get("deploy_check")
    if dc is not None:
        if not isinstance(dc, dict) or not set(dc) <= {"workflow", "url", "bundle_text"}:
            return None, "deploy_check 는 {\"workflow\", \"url\"(선택), \"bundle_text\"(선택)}"
        wf = dc.get("workflow")
        if not isinstance(wf, str) or not wf.strip() or "\n" in wf or len(wf) > 200:
            return None, "deploy_check.workflow 가 비었거나 한 줄이 아님"
        url, txt = dc.get("url"), dc.get("bundle_text")
        if url is not None and (not isinstance(url, str) or not re.match(r"^https://[^\s\"'<>]+$", url)):
            return None, "deploy_check.url 은 https:// 주소"
        if txt is not None and (not isinstance(txt, str) or not txt.strip() or "\n" in txt or len(txt) > 200):
            return None, "deploy_check.bundle_text 는 한 줄 글(200자까지)"
        if txt is not None and url is None:
            return None, "deploy_check.bundle_text 는 url 과 함께"
        out["deploy_check"] = {"workflow": wf.strip(), "url": url, "text": txt}
    n = len(out["prod_sql"]) + len(out["homepage"]) + len(out["k8s_prs"])
    if n > MAX_ITEMS:
        return None, "항목이 너무 많음(%d — %d개까지)" % (n, MAX_ITEMS)
    return out, None


def plan_items(spec, dashboard_dir=None):
    """꼴(parse_deploy) + 대시보드 폴더(그 폴더를 바꾼 change 면) → 반영 항목 목록(실행 순서).

    병합 전: 운영 SQL → (대시보드가 있으면) 홈페이지 push(가지 + 대시보드 — board 자기 갱신은 대시보드 먼저).
    병합 뒤: 홈페이지 push(대시보드가 없을 때) → 배포 확인 → k8s PR.
    (v1.18 · 2026-12-12) k8s PR 은 배포 확인 뒤에 병합한다 — 병합 커밋의 배포 워크플로가 k8s 저장소에 새 이미지 태그를 push 하는데,
    그 사이 수집기가 k8s PR 을 병합하면 워크플로의 push 가 「rejected — fetch first」로 실패했다(notes/file-share-external-link).
    배포 확인이 없으면 예전 자리(병합 바로 뒤)."""
    spec = spec or {"prod_sql": [], "homepage": [], "k8s_prs": [], "deploy_check": None}
    items = []
    for i, s in enumerate(spec["prod_sql"]):
        items.append({"id": "sql:%d" % i, "kind": "sql", "target": s["file"], "verify": s.get("verify"), "phase": "pre"})
    publish = "pre" if dashboard_dir else "post"
    if dashboard_dir:
        for i, b in enumerate(spec["homepage"]):
            items.append({"id": "homepage:%d" % i, "kind": "homepage", "target": b, "phase": publish})
        items.append({"id": "dashboard", "kind": "dashboard", "target": dashboard_dir.strip("/") + "/", "phase": "pre"})
    k8s = [{"id": "k8s:%d" % i, "kind": "k8s", "target": p, "phase": "post"} for i, p in enumerate(spec["k8s_prs"])]
    dc = spec.get("deploy_check")
    if not dc:
        items += k8s
    if not dashboard_dir:
        for i, b in enumerate(spec["homepage"]):
            items.append({"id": "homepage:%d" % i, "kind": "homepage", "target": b, "phase": publish})
    if dc:
        items.append({"id": "check", "kind": "check", "target": dc["workflow"], "url": dc.get("url"), "text": dc.get("text"),
                      "phase": "post"})
        items += k8s
    for it in items:
        it.setdefault("state", "todo")
        it.setdefault("note", "")
    return items


def snapshot(text, dashboard_dir=None):
    """수집기 스냅숏의 `deploy`(Accept 전에 「운영에 나가는 것」): {"items": [...], "error": 까닭|None} 또는 None(나갈 것 없음)."""
    spec, err = parse_deploy(text)
    if err:
        return {"items": [], "error": err}
    items = plan_items(spec, dashboard_dir)
    return {"items": [public_item(it) for it in items], "error": None} if items else None


def public_item(it):
    """스냅숏 · 시트에 보일 칸만(스크린샷 경로 · 도구 출력은 이 맥 상태에만)."""
    out = {k: it.get(k) for k in ("kind", "target", "phase", "state", "note")}
    if it.get("kind") == "sql" and it.get("verify"):
        out["verify"] = it["verify"]
    out["state"] = out["state"] or "todo"
    out["note"] = out["note"] or ""
    return out


def item_target(it):
    """시트 한 줄의 대상 글(` · ` 없이)."""
    t = it.get("target") or ""
    if it.get("kind") == "sql" and it.get("verify"):
        t += "(확인 %s)" % it["verify"]
    return t.replace(" · ", " ")


def deploy_text(dep):
    """(v1.6) 시트 「변경」의 「반영」 칸: 항목마다 한 줄 `<종류> · <대상> · <병합 전|병합 뒤> · <상태>[ · <메모>]`,
    deploy.json 꼴이 틀리면 한 줄 `꼴 틀림 · <까닭>`. 나갈 것이 없으면 빈칸."""
    if not dep:
        return ""
    if dep.get("error"):
        return "꼴 틀림 · %s" % " ".join(str(dep["error"]).split())
    lines = []
    for it in dep.get("items") or []:
        parts = [KIND_KO.get(it.get("kind"), it.get("kind") or "?"), item_target(it), PHASE_KO.get(it.get("phase"), "?"),
                 STATE_KO.get(it.get("state") or "todo", it.get("state") or "?")]
        note = " ".join(str(it.get("note") or "").split())
        if note:
            parts.append(note[:200])
        lines.append(" · ".join(parts))
    return "\n".join(lines)


def label(it):
    """걸음 글에 쓰는 짧은 이름 — 운영 SQL 078_x.sql · k8s PR #16 · 홈페이지 publish/1207 · 대시보드 · 배포 확인."""
    k, t = it.get("kind"), it.get("target") or ""
    if k == "sql":
        return "운영 SQL %s" % os.path.basename(t)
    if k == "k8s":
        return "k8s PR #%s" % t.rsplit("#", 1)[-1]
    if k == "homepage":
        return "홈페이지 %s" % t
    if k == "dashboard":
        return "대시보드"
    if k == "check":
        return "배포 확인(%s)" % t
    return t


def summary(items):
    """끝 결과 「반영됨 — …」의 뒷부분: 운영 SQL 078_x.sql · k8s PR #16 · 홈페이지 5b7856e(대시보드) · 배포 성공."""
    out = []
    pub = [it for it in items if it.get("kind") in ("homepage", "dashboard")]
    pub_done = False
    for it in items:
        k = it.get("kind")
        if k == "sql":
            out.append(label(it) + ("(이미 적용)" if it.get("state") == "skip" else ""))
        elif k == "k8s":
            out.append(label(it))
        elif k in ("homepage", "dashboard"):
            if pub_done:
                continue
            pub_done = True
            sha = next((x.get("sha") for x in pub if x.get("sha")), None)
            extra = []
            nb = sum(1 for x in pub if x.get("kind") == "homepage")
            if nb:
                extra.append("가지 %d" % nb)
            if any(x.get("kind") == "dashboard" for x in pub):
                extra.append("대시보드")
            out.append("홈페이지 %s(%s)" % ((sha or "")[:7] or "바뀐 것 없음", " · ".join(extra)))
        elif k == "check":
            out.append(check_ok(it) + (" · 번들 확인" if it.get("text") else ""))
    return " · ".join(out)


def check_ok(it):
    """배포 확인이 통한 글 — 「배포 성공」, (2026-12-25) 멈춘 뒤 다시 실행해 성공했으면 「배포 성공(다시 실행 · 12-25 13:04)」."""
    return "배포 성공" + (("(다시 실행 · %s)" % it["rerunAt"]) if it.get("rerunAt") else "")


# ---- 이 맥의 반영 설정(<설정 폴더>/deploy.json — 저장소에 커밋하지 않음) -------------------------------

class ConfigError(Exception):
    pass


def machine_config():
    """{"prod_sql": {"<약칭>": {"project_ref": …}}, "sql_runner", "sql_python", "cdp",
        "homepage": {"repo", "worktree", "remote", "branch"},
        "dashboard": {"client_id", "domain", "base", "dir", "legacy_dirs", "sheet_id"}, "k8s_repos": [owner/repo …]}
    파일이 없으면 {}. JSON 이 틀리면 ConfigError."""
    path = config.deploy_config_file()
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise ConfigError("이 맥 설정 %s 을 읽지 못함(%s)" % (_home(path), type(e).__name__))
    if not isinstance(d, dict):
        raise ConfigError("이 맥 설정 %s 의 맨 위가 객체가 아님" % _home(path))
    return d


def expand(p):
    return os.path.abspath(os.path.expanduser(p)) if isinstance(p, str) and p.strip() else None


def _home(p):
    h = os.path.expanduser("~")
    return "~" + p[len(h):] if p.startswith((h + "/", h + os.sep)) else p


def homepage_cfg(mc):
    hc = mc.get("homepage") or {}
    return {"repo": expand(hc.get("repo")),
            "worktree": expand(hc.get("worktree")) or os.path.join(config.deploy_work_dir(), "homepage"),
            "remote": hc.get("remote") or "origin", "branch": hc.get("branch") or "main"}


def dashboard_cfg(mc):
    dc = mc.get("dashboard") or {}
    # client_id · domain 이 비면 작업 공간 .env 의 CHANGEBOARD_CLIENT_ID · CHANGEBOARD_DOMAIN(대시보드 빌드와 같은 값)
    return {"client_id": dc.get("client_id") or os.environ.get("CHANGEBOARD_CLIENT_ID") or "", "domain": dc.get("domain") or config.DOMAIN,
            "base": dc.get("base") or "/factory/", "dir": (dc.get("dir") or "factory").strip("/"),
            "legacy_dirs": [x for x in (str(y).strip("/") for y in dc["legacy_dirs"]) if re.fullmatch(r"[A-Za-z0-9._-]+", x) and x not in (".", "..")]
            if isinstance(dc.get("legacy_dirs"), list) else ["change-board"],
            "sheet_id": dc.get("sheet_id") or "",
            # (CS) 「현장 · CS」 메뉴 — CS 시트 · 위키 폴더 ID. 둘 다 없으면 메뉴 없이 빌드한다(이 맥 deploy.json 의 dashboard 키)
            "cs_sheet_id": str(dc.get("cs_sheet_id") or "").strip(), "cs_wiki_folder_id": str(dc.get("cs_wiki_folder_id") or "").strip()}


def dashboard_sheet_id(dc):
    """대시보드가 읽을 공장 시트 — deploy.json dashboard.sheet_id 먼저, 없으면 수집기의 sheet.json."""
    if dc.get("sheet_id"):
        return dc["sheet_id"]
    try:
        with open(config.SHEET_FILE, encoding="utf-8") as f:
            return (json.load(f) or {}).get("spreadsheetId") or ""
    except (OSError, ValueError):
        return ""


def dashboard_build_args(dc):
    """build.mjs 의 출력 폴더 뒤 인자(Accept 때 수집기 · tools/dashboard-cs-ids.py --build 가 함께 씀 — 두 번째 구현 없음)."""
    args = ["--client-id", dc["client_id"], "--domain", dc["domain"], "--base", dc["base"], "--sheet-id", dashboard_sheet_id(dc)]
    if dc.get("cs_sheet_id"):       # (CS) 「현장 · CS」 메뉴 — 설정이 없으면 메뉴 없이 지금처럼 빌드
        args += ["--cs-sheet-id", dc["cs_sheet_id"]]
        if dc.get("cs_wiki_folder_id"):
            args += ["--cs-wiki-folder-id", dc["cs_wiki_folder_id"]]
    return args


def cdp_port(mc):
    """이 맥 설정 cdp(SQL 편집기에 로그인해 둔 Chrome 의 원격 디버깅 주소) → (주소, 포트). 없거나 틀리면 (None, None)."""
    import urllib.parse
    v = mc.get("cdp") or DEFAULT_CDP
    if not isinstance(v, str) or not v.strip():
        return None, None
    try:
        u = urllib.parse.urlparse(v.strip())
        port = u.port
    except ValueError:
        return None, None
    if u.scheme not in ("http", "https") or not u.hostname or not port:
        return None, None
    return v.strip().rstrip("/"), port


def k8s_repos(mc):
    v = mc.get("k8s_repos")
    return tuple(v) if isinstance(v, list) else DEFAULT_K8S_REPOS
