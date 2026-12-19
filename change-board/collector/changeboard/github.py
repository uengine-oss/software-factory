"""GitHub 읽기 — `gh api graphql` 로만. PR 을 바꾸는 호출은 없다.

한 저장소에 5분에 한 번: 목록 질의 1번(main 의 changes/ · archive/ · 열린/닫힌/병합 PR + 바뀐 파일) +
필요할 때만 PR 파일 다음 쪽 · PR 브랜치의 change 폴더 oid · 폴더 내용(oid 로 영구 캐시) · main 의 폴더 기록.
"""
import json
import re
import shutil
import subprocess
import time

from . import config

CHANGES = "openspec/changes"
ARCHIVE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
DOC_FILES = ("proposal.md", "design.md", "tasks.md", "record.md", ".openspec.yaml", "deploy.json")   # (v1.6 deploy.json)
CHUNK = 20

PR_FIELDS = """
  number url title state isDraft mergeable headRefName headRefOid createdAt updatedAt mergedAt closedAt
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
            out[oid] = {"files": files, "specs": specs, "research": dict(sorted(research.items())[:60])}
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
        low = data.get("rateRemaining") is not None and data["rateRemaining"] < 300
        self.cache["gh"][repo] = {"fetchedAt": now, "data": data, "lowRate": low}
        if low:
            self.log("GitHub 남은 호출이 적음(%s) — 주기를 늘림" % data["rateRemaining"])
        return data, True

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
        need = [o for o in oids if "t:" + o not in objs or "research" not in objs["t:" + o]]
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
