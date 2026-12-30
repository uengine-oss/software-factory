"""GitHub 읽기 — `gh api graphql` 로만. PR 을 바꾸는 호출은 없다.

한 저장소에 5분에 한 번: 목록 질의 1번(main 의 changes/ · archive/ · 열린/닫힌/병합 PR + 바뀐 파일) +
필요할 때만 PR 파일 다음 쪽 · PR 브랜치의 change 폴더 oid · 폴더 내용(oid 로 영구 캐시) · main 의 폴더 기록 ·
(2026-12-18) CI 실패 PR 의 검사와 기준 가지 최근 커밋의 검사(원래 깨진 검사 — 목록을 새로 읽을 때 질의 하나).
"""
import json
import re
import shutil
import subprocess
import time

from . import config

CHANGES = "openspec/changes"
ARCHIVE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
DOC_FILES = ("proposal.md", "design.md", "tasks.md", "record.md", ".openspec.yaml", "deploy.json", "prompts.json", "prompt-run.json")   # (v1.6 deploy.json)
CHUNK = 20

PR_FIELDS = """
  number url title state isDraft mergeable headRefName headRefOid baseRefName createdAt updatedAt mergedAt closedAt
  commits(last: 1) { nodes { commit { statusCheckRollup { state } } } }
  files(first: 100) { pageInfo { hasNextPage endCursor } nodes { path } }
"""

LISTING_QUERY = """# cb:listing
query($owner: String!, $name: String!) {
  rateLimit { remaining resetAt }
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name target { oid } }
    changes: object(expression: "HEAD:openspec/changes") { ... on Tree { entries { name type oid } } }
    archive: object(expression: "HEAD:openspec/changes/archive") { ... on Tree { entries { name type oid } } }
    open: pullRequests(states: OPEN, first: 50, orderBy: {field: UPDATED_AT, direction: DESC}) { nodes { %s } }
    closed: pullRequests(states: CLOSED, first: 30, orderBy: {field: UPDATED_AT, direction: DESC}) { nodes { %s } }
    merged: pullRequests(states: MERGED, first: 30, orderBy: {field: UPDATED_AT, direction: DESC}) { nodes { %s } }
  }
}
""" % (PR_FIELDS, PR_FIELDS, PR_FIELDS)

TREE_SEL = """... on Tree { entries { name type oid
  object { ... on Blob { text isBinary byteSize }
           ... on Tree { entries { name type oid object { ... on Tree { entries { name type oid } } } } } } } }"""


class GhError(Exception):
    pass


def _lit(s):
    return json.dumps(s, ensure_ascii=False)


def ci_state(pr_node):
    try:
        roll = pr_node["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
    except (KeyError, IndexError, TypeError):
        return None
    if not roll:
        return None
    s = roll.get("state")
    if s in ("FAILURE", "ERROR"):
        return "FAILURE"
    if s in ("PENDING", "EXPECTED"):
        return "PENDING"
    if s == "SUCCESS":
        return "SUCCESS"
    return None


# ---- (2026-12-18) 원래 깨진 검사 ----------------------------------------------------------------------
# 사용자 12-18 「병합은 진행 + 보안 change 따로」: PR 의 CI 실패가 기준 가지(main)에서도 같은 이름으로 실패하는 검사뿐이면
# 이 PR 탓이 아니다 — 그 검사를 빼고 본 상태로 판단한다(보드 단계 · accept). 검사 이름 = (워크플로 이름, 검사 이름)
# — 다른 워크플로의 같은 job 이름은 다른 검사. 모르면(읽기 실패 · 100개 넘음 · 기준 가지에 그 검사 기록 없음) 지금처럼 막는다.
# 필수 검사(isRequired)는 기준 가지에서도 실패해도 빼지 않는다 — GitHub 이 병합을 받지 않는다.
CI_OK = ("SUCCESS", "NEUTRAL", "SKIPPED")
# 기준 가지 쪽에서 「실패」로 칠 결론 — 취소(다음 푸시가 밀어냄) · 조치 필요 · 낡음은 깨졌다는 증거가 아니라 더 옛 커밋을 본다
CI_BASE_BAD = ("FAILURE", "TIMED_OUT", "STARTUP_FAILURE")
CTX_FIELDS = ("__typename ... on CheckRun { name status conclusion%s checkSuite { workflowRun { workflow { name } } } }"
              " ... on StatusContext { context state%s }")


def _ctx_sel(pr_number=None):
    req = " isRequired(pullRequestNumber: %d)" % int(pr_number) if pr_number else ""
    return "contexts(first: 100) { pageInfo { hasNextPage } nodes { %s } }" % (CTX_FIELDS % (req, req))


def _is_status(n):
    return n.get("__typename") == "StatusContext" or ("context" in n and "name" not in n)


def _ctx_key(n):
    if _is_status(n):
        return ("", n.get("context")) if n.get("context") else None
    wf = ((((n.get("checkSuite") or {}).get("workflowRun") or {}).get("workflow") or {}).get("name")) or ""
    return (wf, n.get("name")) if n.get("name") else None


def _pr_ctx_state(n):
    """PR 쪽: 통과가 아니면 실패(모르는 결론도) — 막는 쪽으로."""
    if _is_status(n):
        s = n.get("state")
        return "SUCCESS" if s == "SUCCESS" else "PENDING" if s in ("PENDING", "EXPECTED") else "FAILURE"
    if (n.get("status") or "COMPLETED") != "COMPLETED":
        return "PENDING"
    return "SUCCESS" if n.get("conclusion") in CI_OK else "FAILURE"


def _base_ctx_state(n):
    """기준 가지 쪽: 확실한 실패 · 통과만 기록(진행 중 · 취소 · 모름은 None — 더 옛 커밋을 본다)."""
    if _is_status(n):
        s = n.get("state")
        return "FAILURE" if s in ("FAILURE", "ERROR") else "SUCCESS" if s == "SUCCESS" else None
    if (n.get("status") or "COMPLETED") != "COMPLETED":
        return None
    c = n.get("conclusion")
    return "FAILURE" if c in CI_BASE_BAD else "SUCCESS" if c in CI_OK else None


def _ctx_nodes(roll):
    """statusCheckRollup → 검사 목록. 다 읽지 못했으면(100개 넘음 · 없음) None."""
    c = (roll or {}).get("contexts")
    if not c or (c.get("pageInfo") or {}).get("hasNextPage"):
        return None
    return c.get("nodes") or []


def base_ci(history):
    """기준 가지 최근 커밋들(새것부터, 각 {"statusCheckRollup"}) → {검사 열쇠: "FAILURE"|"SUCCESS"} — 검사마다 결과가 난
    가장 새 커밋의 것(그 커밋에 그 검사가 여럿이면 하나라도 실패면 실패). 다 읽지 못한 커밋에서 멈춘다(그 뒤는 모름)."""
    out = {}
    for c in history or []:
        nodes = _ctx_nodes((c or {}).get("statusCheckRollup")) if (c or {}).get("statusCheckRollup") else []
        if nodes is None:
            break
        here = {}
        for n in nodes:
            k, s = _ctx_key(n), _base_ctx_state(n)
            if k is None or s is None or k in out:
                continue
            here[k] = "FAILURE" if "FAILURE" in (s, here.get(k)) else s
        out.update(here)
    return out


def split_ci(pr_roll, history):
    """PR 의 CI 실패(statusCheckRollup FAILURE)를 원래 깨진 검사(기준 가지에서도 같은 이름으로 실패)와 새 실패로 나눈다.
    pr_roll = PR head 커밋의 statusCheckRollup(검사마다 isRequired), history = 기준 가지 최근 커밋들(base_ci).
    → {"state": 원래 깨진 검사를 뺀 상태(SUCCESS|PENDING|FAILURE), "skipped": [이름], "new": [이름]} · 모르면 None(막음)."""
    if (pr_roll or {}).get("state") not in ("FAILURE", "ERROR") or history is None:
        return None
    nodes = _ctx_nodes(pr_roll)
    if not nodes:
        return None
    checks = {}
    for n in nodes:
        k = _ctx_key(n)
        if k is None:
            return None                      # 이름 없는 검사 — 무엇과 견줄지 모름
        e = checks.setdefault(k, {"states": set(), "required": False})
        s = _pr_ctx_state(n)
        e["states"].add(s)
        if s == "FAILURE" and n.get("isRequired"):
            e["required"] = True
    failing = sorted(k for k, e in checks.items() if "FAILURE" in e["states"])
    if not failing:
        return None                          # 실패라는데 실패한 검사를 못 찾음 — 모름
    base = base_ci(history)
    skipped = [k for k in failing if base.get(k) == "FAILURE" and not checks[k]["required"]]
    new = [k for k in failing if k not in skipped]
    rest = [e for k, e in checks.items() if k not in skipped]
    state = "FAILURE" if new else "PENDING" if any("PENDING" in e["states"] for e in rest) else "SUCCESS"
    names = lambda ks: list(dict.fromkeys(k[1] for k in ks))
    return {"state": state, "skipped": names(skipped), "new": names(new)}


def ci_skip_note(names, base="main", n=3):
    """원래 깨진 검사를 건너뛴 결과 글 — 「CI: main 에서도 실패하는 검사 2개(A, B)는 이 PR 탓이 아니라 건너뜀」."""
    names = list(names or [])
    shown = ", ".join(names[:n]) + (" 외 %d" % (len(names) - n) if len(names) > n else "")
    return "CI: %s 에서도 실패하는 검사 %d개(%s)는 이 PR 탓이 아니라 건너뜀" % (base or "main", len(names), shown)


def fetch_ci_splits(graphql, repo, items, lookback=None):
    """items: [(PR 번호, head oid, 기준 가지)] → {번호: split_ci 결과|None}. 별칭 질의 하나(CHUNK 개씩) — 기준 가지마다
    최근 커밋들의 검사 + PR head 커밋마다 검사(isRequired). 읽기 실패는 GhError 그대로(부르는 쪽이 「모름 → 막음」)."""
    if not items:
        return {}
    owner, name = repo.split("/", 1)
    lookback = lookback or config.CI_BASE_LOOKBACK
    branches = list(dict.fromkeys(b for _, _, b in items))
    hist, out = {}, {}
    for i in range(0, len(items), CHUNK):
        part = items[i:i + CHUNK]
        body = []
        if i == 0:
            body += ["b%d: ref(qualifiedName: %s) { target { ... on Commit { history(first: %d) { nodes { oid"
                     " statusCheckRollup { %s } } } } } }" % (j, _lit("refs/heads/" + b), int(lookback), _ctx_sel())
                     for j, b in enumerate(branches)]
        body += ["p%d: object(oid: %s) { ... on Commit { oid statusCheckRollup { state %s } } }"
                 % (j, _lit(head), _ctx_sel(num)) for j, (num, head, _) in enumerate(part)]
        q = "# cb:cifail\nquery($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {\n%s\n} }" % "\n".join(body)
        r = graphql(q, {"owner": owner, "name": name}).get("repository") or {}
        if i == 0:
            for j, b in enumerate(branches):
                ref = r.get("b%d" % j)
                hist[b] = ((((ref or {}).get("target") or {}).get("history") or {}).get("nodes")) if ref else None
        for j, (num, head, b) in enumerate(part):
            obj = r.get("p%d" % j) or {}
            out[num] = split_ci(obj.get("statusCheckRollup"), hist.get(b)) if obj.get("oid") == head else None
    return out


def change_dirs_from_paths(paths):
    """PR 이 건드린 파일 → {이름: {"dir": 경로, "archived": 날짜|None}}."""
    out = {}
    for p in paths:
        if not p.startswith(CHANGES + "/"):
            continue
        parts = p[len(CHANGES) + 1:].split("/")
        if len(parts) < 2:
            continue
        if parts[0] == "archive":
            if len(parts) < 3:
                continue
            m = ARCHIVE_RE.match(parts[1])
            if not m:
                continue
            name = m.group(2)
            # 같은 PR 이 changes/<이름> 을 지우고 archive 로 옮겼으면 archive 쪽이 이긴다
            out[name] = {"dir": CHANGES + "/archive/" + parts[1], "archived": m.group(1)}
        else:
            name = parts[0]
            if name not in out:
                out[name] = {"dir": CHANGES + "/" + name, "archived": None}
    return out


class GitHub:
    def __init__(self, runner=None):
        self.runner = runner or self._run_gh
        self.calls = 0

    # ---- 낮은 층 --------------------------------------------------------------------------
    def _run_gh(self, body):
        try:
            p = subprocess.run([shutil.which("gh") or "gh", "api", "graphql", "--input", "-"], input=body.encode("utf-8"),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=config.GH_TIMEOUT)
        except FileNotFoundError:
            raise GhError("gh 를 찾을 수 없음")
        except subprocess.TimeoutExpired:
            raise GhError("gh 시간 초과")
        out = p.stdout.decode("utf-8", "replace")
        if p.returncode != 0 and not out.strip().startswith("{"):
            raise GhError("gh 실패: %s" % p.stderr.decode("utf-8", "replace").strip()[:300])
        return out

    def graphql(self, query, variables):
        self.calls += 1
        out = self.runner(json.dumps({"query": query, "variables": variables}, ensure_ascii=False))
        try:
            d = json.loads(out)
        except ValueError:
            raise GhError("gh 응답이 JSON 이 아님")
        if d.get("errors") and not d.get("data"):
            raise GhError("GraphQL 오류: %s" % "; ".join(e.get("message", "")[:200] for e in d["errors"]))
        return d.get("data") or {}

    # ---- 목록 --------------------------------------------------------------------------------
    def listing(self, repo):
        owner, name = repo.split("/", 1)
        data = self.graphql(LISTING_QUERY, {"owner": owner, "name": name})
        r = data.get("repository")
        if not r:
            raise GhError("저장소를 읽을 수 없음: %s" % repo)
        res = {
            "rateRemaining": (data.get("rateLimit") or {}).get("remaining"),
            "defaultBranch": (r.get("defaultBranchRef") or {}).get("name") or "main",
            "mainOid": ((r.get("defaultBranchRef") or {}).get("target") or {}).get("oid"),
            "mainChanges": {}, "mainArchive": {}, "prs": [],
        }
        for e in ((r.get("changes") or {}).get("entries") or []):
            if e["type"] == "tree" and e["name"] != "archive":
                res["mainChanges"][e["name"]] = e["oid"]
        for e in ((r.get("archive") or {}).get("entries") or []):
            if e["type"] == "tree" and ARCHIVE_RE.match(e["name"]):
                res["mainArchive"][e["name"]] = e["oid"]
        for bucket in ("open", "closed", "merged"):
            for n in ((r.get(bucket) or {}).get("nodes") or []):
                files = n.get("files") or {}
                paths = [f["path"] for f in (files.get("nodes") or [])]
                pi = files.get("pageInfo") or {}
                res["prs"].append({
                    "number": n["number"], "url": n["url"], "title": n.get("title"),
                    "state": n["state"], "draft": bool(n.get("isDraft")),
                    "mergeable": n.get("mergeable"), "ci": ci_state(n),
                    "headRefName": n.get("headRefName"), "headRefOid": n.get("headRefOid"),
                    "baseRefName": n.get("baseRefName"),
                    "createdAt": n.get("createdAt"), "updatedAt": n.get("updatedAt"),
                    "mergedAt": n.get("mergedAt"), "closedAt": n.get("closedAt"),
                    "paths": paths,
                    "filesNext": pi.get("endCursor") if pi.get("hasNextPage") else None,
                })
        return res

    def more_files(self, repo, number, cursor, max_pages=10):
        owner, name = repo.split("/", 1)
        return self._more_files(owner, name, number, cursor, max_pages)

    def _more_files(self, owner, name, number, cursor, max_pages=10):
        q = """# cb:files
query($owner: String!, $name: String!, $number: Int!, $after: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    files(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes { path } } } } }"""
        paths = []
        for _ in range(max_pages):
            d = self.graphql(q, {"owner": owner, "name": name, "number": number, "after": cursor})
            f = (((d.get("repository") or {}).get("pullRequest") or {}).get("files") or {})
            paths += [x["path"] for x in (f.get("nodes") or [])]
            pi = f.get("pageInfo") or {}
            if not pi.get("hasNextPage"):
                break
            cursor = pi.get("endCursor")
        return paths

    # ---- 별칭 묶음 질의 ------------------------------------------------------------------------
    def _aliased(self, repo, tag, items, field_fn):
        """items: [(키, 질의 조각 인자)] → {키: 결과}. CHUNK 개씩 한 번에."""
        owner, name = repo.split("/", 1)
        out = {}
        for i in range(0, len(items), CHUNK):
            part = items[i:i + CHUNK]
            body = "\n".join("a%d: %s" % (j, field_fn(arg)) for j, (_, arg) in enumerate(part))
            q = "# cb:%s\nquery($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {\n%s\n} }" % (tag, body)
            d = self.graphql(q, {"owner": owner, "name": name})
            r = d.get("repository") or {}
            for j, (key, _) in enumerate(part):
                out[key] = r.get("a%d" % j)
        return out

    def resolve(self, repo, exprs):
        """["<oid>:<경로>", …] → {식: tree oid|None}."""
        res = self._aliased(repo, "resolve", [(e, e) for e in exprs],
                            lambda e: "object(expression: %s) { oid }" % _lit(e))
        return {k: (v or {}).get("oid") for k, v in res.items()}

    def trees(self, repo, oids):
        """change 폴더 tree oid → {oid: {"files": {이름: 글}, "specs": {capability: blob oid}, "research": {상대 경로: blob oid}}}.
        (v1.8) research/ 의 .md(보고서 research/<이름>.md · 근거 research/<이름>/<파일>.md — 두 단까지)."""
        res = self._aliased(repo, "trees", [(o, o) for o in oids],
                            lambda o: "object(oid: %s) { %s }" % (_lit(o), TREE_SEL))
        out = {}
        for oid, node in res.items():
            if not node:
                out[oid] = None
                continue
            files, specs, research = {}, {}, {}
            for e in node.get("entries") or []:
                obj = e.get("object") or {}
                if e["type"] == "blob" and e["name"] in DOC_FILES and not obj.get("isBinary"):
                    files[e["name"]] = obj.get("text")
                elif e["type"] == "tree" and e["name"] == "specs":
                    for cap in obj.get("entries") or []:
                        if cap["type"] != "tree":
                            continue
                        for f in ((cap.get("object") or {}).get("entries") or []):
                            if f["type"] == "blob" and f["name"] == "spec.md":
                                specs[cap["name"]] = f["oid"]
                elif e["type"] == "tree" and e["name"] == "research":
                    for r in obj.get("entries") or []:
                        if r["type"] == "blob" and r["name"].endswith(".md"):
                            research[r["name"]] = r["oid"]
                        elif r["type"] == "tree":
                            for f in ((r.get("object") or {}).get("entries") or []):
                                if f["type"] == "blob" and f["name"].endswith(".md"):
                                    research[r["name"] + "/" + f["name"]] = f["oid"]
            out[oid] = {"files": files, "specs": specs, "research": dict(sorted(research.items())[:60]), "v": 1}
        return out

    def blobs(self, repo, oids):
        res = self._aliased(repo, "blobs", [(o, o) for o in oids],
                            lambda o: "object(oid: %s) { ... on Blob { text isBinary } }" % _lit(o))
        return {k: (None if not v or v.get("isBinary") else v.get("text")) for k, v in res.items()}

    def history(self, repo, paths):
        """main 에서 그 경로를 마지막으로 바꾼 커밋 시각과 그 커밋의 PR → {경로: {"committedDate", "pr"}}."""
        owner, name = repo.split("/", 1)
        out = {}
        for i in range(0, len(paths), CHUNK):
            part = paths[i:i + CHUNK]
            body = "\n".join(
                "a%d: history(path: %s, first: 1) { nodes { committedDate associatedPullRequests(first: 3) { nodes {"
                " number url title state isDraft mergeable headRefName createdAt updatedAt mergedAt closedAt } } } }"
                % (j, _lit(p)) for j, p in enumerate(part))
            q = ("# cb:history\nquery($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {"
                 " defaultBranchRef { target { ... on Commit {\n%s\n} } } } }" % body)
            d = self.graphql(q, {"owner": owner, "name": name})
            target = (((d.get("repository") or {}).get("defaultBranchRef") or {}).get("target") or {})
            for j, p in enumerate(part):
                nodes = ((target.get("a%d" % j) or {}).get("nodes") or [])
                if not nodes:
                    out[p] = {"committedDate": None, "pr": None}
                    continue
                prs = (nodes[0].get("associatedPullRequests") or {}).get("nodes") or []
                merged = [x for x in prs if x.get("state") == "MERGED"]
                pr = (merged or prs or [None])[0]
                if pr:
                    pr = {"number": pr["number"], "url": pr["url"], "title": pr.get("title"), "state": pr["state"],
                          "draft": bool(pr.get("isDraft")), "mergeable": pr.get("mergeable"), "ci": None,
                          "headRefName": pr.get("headRefName"), "createdAt": pr.get("createdAt"),
                          "updatedAt": pr.get("updatedAt"), "mergedAt": pr.get("mergedAt"),
                          "closedAt": pr.get("closedAt")}
                out[p] = {"committedDate": nodes[0].get("committedDate"), "pr": pr}
        return out


class RemoteStore:
    """한 저장소의 GitHub 자료를 캐시와 함께 다룬다(5분 주기 · oid 영구 캐시)."""

    def __init__(self, gh, cache, log=None):
        self.gh = gh
        self.cache = cache                    # cache["gh"][repo] · cache["objects"]
        self.cache.setdefault("gh", {})
        self.cache.setdefault("objects", {})
        self.cache.setdefault("history", {})
        self.used_objects = set()
        self.used_history = set()
        self.log = log or (lambda *a: None)

    def repo_data(self, repo, now=None, force=False):
        now = now or time.time()
        ent = self.cache["gh"].get(repo)
        interval = config.GH_INTERVAL_SEC
        if ent and ent.get("lowRate"):
            interval *= 3
        if ent and not force and now - ent.get("fetchedAt", 0) < interval:
            return ent["data"], False
        try:
            data = self.gh.listing(repo)
        except GhError as e:
            self.log("GitHub 목록 실패(%s): %s — 앞 자료를 씀" % (repo, e))
            if ent:
                ent["error"] = str(e)
                ent["fetchedAt"] = now  # 실패도 주기를 지킨다(속도 제한)
                return ent["data"], False
            return None, False
        # PR 이 건드린 change 폴더 · 그 oid(PR head oid 가 같으면 앞 결과를 씀)
        prev = {(p["number"], p.get("headRefOid")): p for p in ((ent or {}).get("data") or {}).get("prs", [])}
        need = []
        for p in data["prs"]:
            old = prev.get((p["number"], p.get("headRefOid")))
            paths = p.pop("paths", [])
            nxt = p.pop("filesNext", None)
            if nxt and p["state"] != "MERGED":
                if old is not None:
                    p["changeDirs"] = old.get("changeDirs") or {}
                    continue
                try:
                    paths += self.gh.more_files(repo, p["number"], nxt)
                except GhError as e:
                    self.log("GitHub PR 파일 다음 쪽 실패(%s #%s): %s" % (repo, p["number"], e))
            p["changeDirs"] = change_dirs_from_paths(paths)
            for nm, cd in p["changeDirs"].items():
                old_cd = ((old or {}).get("changeDirs") or {}).get(nm)
                if old_cd and old_cd.get("dir") == cd["dir"] and "oid" in old_cd:
                    cd["oid"] = old_cd["oid"]
                elif p.get("headRefOid") and p["state"] != "MERGED":
                    need.append("%s:%s" % (p["headRefOid"], cd["dir"]))
        if need:
            try:
                got = self.gh.resolve(repo, need)
            except GhError as e:
                self.log("GitHub PR 폴더 찾기 실패(%s): %s" % (repo, e))
                got = {}
            for p in data["prs"]:
                for nm, cd in p["changeDirs"].items():
                    e = "%s:%s" % (p.get("headRefOid"), cd["dir"])
                    if e in got:
                        cd["oid"] = got[e]
        self._preexisting_ci(repo, data)
        low = data.get("rateRemaining") is not None and data["rateRemaining"] < 300
        self.cache["gh"][repo] = {"fetchedAt": now, "data": data, "lowRate": low}
        if low:
            self.log("GitHub 남은 호출이 적음(%s) — 주기를 늘림" % data["rateRemaining"])
        return data, True

    def _preexisting_ci(self, repo, data):
        """(2026-12-18) CI 실패인 열린 PR — 기준 가지에서도 같은 이름으로 실패하는 검사뿐이면 그것을 뺀 상태를 ci 로
        (보드 단계가 「병합 실패」가 아니게, accept 와 같은 기준). 뺀 검사 이름은 ciSkipped · 기준 가지는 ciBase.
        목록을 새로 읽을 때만(5분 주기 캐시 그대로) · CI 실패 PR 이 있을 때만 질의 하나. 읽지 못하면 CI 실패 그대로."""
        fails = [p for p in data["prs"] if p["state"] == "OPEN" and p.get("ci") == "FAILURE" and p.get("headRefOid")]
        if not fails:
            return
        base = lambda p: p.get("baseRefName") or data.get("defaultBranch") or "main"
        try:
            got = fetch_ci_splits(self.gh.graphql, repo, [(p["number"], p["headRefOid"], base(p)) for p in fails])
        except Exception as e:      # GhError · 뜻밖의 응답 꼴 — 이 저장소 목록은 그대로 쓴다
            self.log("GitHub 기준 가지 CI 읽기 실패(%s): %s — CI 실패로 둠" % (repo, str(e)[:200]))
            return
        for p in fails:
            sp = got.get(p["number"])
            if sp and sp["skipped"] and sp["state"] != "FAILURE":
                p["ci"], p["ciSkipped"], p["ciBase"] = sp["state"], sp["skipped"], base(p)

    def history(self, repo, items):
        """items: [(경로, tree oid)] — 경로 · oid 가 같으면 캐시."""
        hc = self.cache["history"]
        need = []
        for path, oid in items:
            k = "%s|%s|%s" % (repo, path, oid)
            self.used_history.add(k)
            if k not in hc:
                need.append(path)
        if need:
            try:
                got = self.gh.history(repo, need)
            except GhError as e:
                self.log("GitHub 기록 실패(%s): %s" % (repo, e))
                got = {}
            for path, oid in items:
                if path in got:
                    hc["%s|%s|%s" % (repo, path, oid)] = got[path]
        return {path: hc.get("%s|%s|%s" % (repo, path, oid)) for path, oid in items}

    def docs(self, repo, oids):
        """change 폴더 tree oid 들 → {oid: 문서 dict}. 내용은 oid 로 영구 캐시."""
        objs = self.cache["objects"]
        oids = [o for o in dict.fromkeys(oids) if o]
        # (v1.8) 옛 캐시(research 를 몰랐던 때)의 폴더는 다시 읽는다
        need = [o for o in oids if "t:" + o not in objs or "research" not in objs["t:" + o] or not objs["t:" + o].get("v")]   # (v1.39) v 없음 = 프롬프트 기록을 모르던 때
        if need:
            try:
                got = self.gh.trees(repo, need)
            except GhError as e:
                self.log("GitHub 폴더 읽기 실패(%s): %s" % (repo, e))
                got = {}
            for o, v in got.items():
                if v is not None:
                    objs["t:" + o] = v
        blob_need = []
        for o in oids:
            t = objs.get("t:" + o)
            if t:
                blob_need += [b for b in list(t["specs"].values()) + list((t.get("research") or {}).values()) if "b:" + b not in objs]
        if blob_need:
            try:
                got = self.gh.blobs(repo, list(dict.fromkeys(blob_need)))
            except GhError as e:
                self.log("GitHub 스펙 읽기 실패(%s): %s" % (repo, e))
                got = {}
            for b, text in got.items():
                if text is not None:
                    objs["b:" + b] = text
        out = {}
        for o in oids:
            t = objs.get("t:" + o)
            if not t:
                continue
            self.used_objects.add("t:" + o)
            d = {fn: t["files"].get(fn) for fn in DOC_FILES}
            d["specs"] = {}
            for cap, b in sorted(t["specs"].items()):
                self.used_objects.add("b:" + b)
                if "b:" + b in objs:
                    d["specs"][cap] = objs["b:" + b]
            d["research"] = {}
            for rel, b in sorted((t.get("research") or {}).items()):
                self.used_objects.add("b:" + b)
                if "b:" + b in objs:
                    d["research"][rel] = objs["b:" + b]
            d["mtime"] = None
            out[o] = d
        return out

    def prune(self):
        objs = self.cache["objects"]
        for k in list(objs):
            if k not in self.used_objects:
                del objs[k]
        hc = self.cache["history"]
        for k in list(hc):
            if k not in self.used_history:
                del hc[k]
