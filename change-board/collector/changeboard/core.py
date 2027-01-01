"""모으기 · 합치기 · 단계 계산 → 스냅숏의 change 목록과 「문서」 탭 재료."""
import datetime as dt
import os
import time
from concurrent.futures import ThreadPoolExecutor

from . import config, deployplan, gitlocal, impactlevel, preflight, prior, releases, textutil
from . import prompts   # (v1.39) 프롬프트 · 호출의 흐름
from . import results as review_results   # 검수 결과물
from .github import ARCHIVE_RE, CHANGES
from .progress_event import short_text

KST = dt.timezone(dt.timedelta(hours=9))
# (v1.5) 단계 열 개 — 흐름 순서(보드 열 · 「정보」 단계별 수). v1.4 의 「작업 중」은 「구현 중」, 「계획 검토」는 세 검토 단계로 나뉨.
STAGES = ["접수", "proposal 검토", "spec 검토", "design 검토", "구현 중", "검수 대기", "병합 실패", "스펙 반영 대기", "종료", "버림"]
# 스냅숏 · 「변경」 행 순서 — 손이 먼저 가야 할 것부터(v1.4 와 같은 뜻: 병합 실패 · 검수 대기가 맨 앞)
ATTENTION = ["병합 실패", "검수 대기", "접수", "proposal 검토", "spec 검토", "design 검토", "구현 중", "스펙 반영 대기", "종료", "버림"]
STAGE_ORDER = {s: i for i, s in enumerate(ATTENTION)}
REVIEW_STAGE = {"proposal": "proposal 검토", "spec": "spec 검토", "design": "design 검토"}
IMPL = "구현 중"


# ---- 시각 -----------------------------------------------------------------------------------------

def to_epoch(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s:
        return None
    try:
        if len(s) == 10:
            return dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=KST).timestamp()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=KST)
        return d.timestamp()
    except ValueError:
        return None


def iso(epoch):
    if epoch is None:
        return None
    return dt.datetime.fromtimestamp(epoch, KST).replace(microsecond=0).isoformat()


def iso_from_any(v):
    """날짜만 있는 값은 날짜 그대로, 나머지는 +09:00 ISO 로."""
    if v is None:
        return None
    if isinstance(v, str) and len(v) == 10:
        return v
    return iso(to_epoch(v))


def date_of(v):
    e = to_epoch(v)
    return dt.datetime.fromtimestamp(e, KST).strftime("%Y-%m-%d") if e is not None else None


# ---- 단계 ------------------------------------------------------------------------------------------

def decide_stage(f, now):
    """CONTRACT.md 「단계」 — v1.1 순서(_decide_stage, 「작업 중」은 v1.5 「구현 중」) 위에 v1.5 문서 검토를 얹는다.
    → (stage, archivedAt, 보일지).

    (v1.3) 열린 PR 이 없는 change 의 「검수 대기」는 record.md 의 검수 요청 줄(textutil.REVIEW_REQUEST_PREFIX)로만 —
    Accept 는 「검수 대기」에서만 받으므로(events._on_accept) 이 줄이 PR 없는 저장소의 「일 끝 · 검수해 주세요」 신호다.
    (v1.5) 「종료」 · 「스펙 반영 대기」는 그대로. 그 밖에서는 차례대로:
      1. proposal 이 거절됨(record.md 「## 승인」의 거절 줄, 그 뒤 승인 없음) → 「버림」(거절한 때부터 30일)
      2. 「버림」(닫힌 PR) · 「병합 실패」는 그대로
      3. 계획 검토 change 가 세 승인을 다 받지 못함 → 승인 안 된 첫 문서의 검토 단계(proposal 이면 요청뿐일 때 「접수」)
         — (v1.36) 기존 설계 조사가 끝나지 않았으면(prior.holding) spec · design 검토에 올리지 않고 「접수」
      4. 계획 검토가 아닌 change 가 proposal 승인 전이고 구현 흔적이 없음 → 「접수」(요청뿐) · 「proposal 검토」(proposal 을 씀)
         — (v1.17) 받은 곳이 채팅이면(textutil.from_chat) 이 규칙을 건너뛰고 곧바로 「구현 중」(채팅 요청 = 이미 승인됨)
         — (v1.18) 요청자가 PO 인 change(textutil.po_requested — PO 요청 줄)도 같다(PO 가 올린 요청 = proposal 승인 필요 없음)
      5. spec · design 거절이 걸려 있으면 「검수 대기」 대신 「구현 중」(다시 승인되면 풀림 — 거절을 두고 Accept 하지 않게)
    그 뒤에 returns.apply 가 하나를 더 얹는다: 검수 대기에서 받은 피드백이 걸려 있으면 「검수 대기」 · 「병합 실패」 대신 「구현 중」.
    구현 흔적(f["impl_started"]) = 열린 PR · 기본 브랜치보다 앞선 커밋 · openspec/ 밖 미커밋 · tasks 체크 · record.md 작업 기록 ·
    검수 요청 줄. 흔적이 있으면 승인 전이라도 「구현 중」에 둔다 — v1.4 까지 승인 없이 일하던 change 가 「접수」로 몰리지 않게(이주)."""
    stage, archived_at, visible = _decide_stage(f, now)
    if stage in ("종료", "스펙 반영 대기"):
        return stage, archived_at, visible
    rej = f.get("rejections") or {}
    if "proposal" in rej:
        t = to_epoch(rej["proposal"].get("at")) or now
        return "버림", None, t >= now - config.KEEP_DAYS * 86400
    if stage in ("버림", "병합 실패"):
        return stage, archived_at, visible
    approvals = f.get("approvals") or {}
    if f.get("plan_marked"):
        doc = textutil.turn_of(approvals)
        if doc:
            return "접수" if doc != "proposal" and f.get("prior_hold") else _review_stage(doc, f), None, True
    elif "proposal" not in approvals and not f.get("from_chat") and not f.get("po_request") and not f.get("impl_started", True) and stage == IMPL:   # 모르면 흔적 있음(옛 호출)
        return _review_stage("proposal", f), None, True
    if stage == "검수 대기" and any(d in rej for d in ("spec", "design")):
        return IMPL, None, True
    return stage, archived_at, visible


def _review_stage(doc, f):
    if doc == "proposal" and not f.get("proposal_written", True):
        return "접수"
    return REVIEW_STAGE[doc]


def _decide_stage(f, now):
    cutoff = now - config.KEEP_DAYS * 86400
    archived, created = f.get("archived"), f.get("created")
    open_pr = f.get("open_pr")
    if archived and not open_pr and not (created and created > archived):
        return "종료", archived, (to_epoch(archived) or 0) >= cutoff - 86400
    if open_pr:
        if f.get("open_pr_archive_only") and f.get("in_main"):
            return "스펙 반영 대기", None, True
        if open_pr.get("draft"):
            return IMPL, None, True
        if open_pr.get("mergeable") == "CONFLICTING" or open_pr.get("ci") == "FAILURE":
            return "병합 실패", None, True
        return "검수 대기", None, True
    if f.get("in_main"):
        main_pr = f.get("main_pr")
        if main_pr and main_pr.get("state") == "MERGED":
            return "스펙 반영 대기", None, True
        if f.get("review_requested"):   # (v1.3) PR 없는 change 는 record.md 의 검수 요청 줄로만 「검수 대기」
            return "검수 대기", None, True
        return "스펙 반영 대기", None, True
    wt_latest = f.get("wt_latest")
    closed_pr = f.get("closed_pr")
    if closed_pr:
        ct = to_epoch(closed_pr.get("closedAt")) or 0
        if not (f.get("has_worktree") and wt_latest and wt_latest > ct):
            return "버림", None, ct >= cutoff
    merged_pr = f.get("merged_pr")
    if merged_pr:
        mt = to_epoch(merged_pr.get("mergedAt")) or 0
        return "종료", None, mt >= cutoff
    if f.get("review_requested"):       # (v1.3) record.md 가 있다는 것만으로는 아님 — 작업 중에도 쓴다
        return "검수 대기", None, True
    return IMPL, None, True


# ---- 문서 요약 ------------------------------------------------------------------------------------

def docs_summary(docs):
    if not docs:
        return {"proposal": False, "design": False, "specs": [], "tasks": None, "record": False}
    return {
        "proposal": bool(docs.get("proposal.md")),
        "design": bool(docs.get("design.md")),
        "specs": sorted((docs.get("specs") or {}).keys()),
        "tasks": textutil.count_tasks(docs.get("tasks.md")),
        "record": textutil.record_has_work(docs.get("record.md")),   # (v1.3 「## 승인」 절만 있으면 기록이 아님)
    }


def doc_rows(key, docs):
    """「문서」 탭: proposal · design · spec:<cap> · tasks · record."""
    if not docs:
        return []
    rows = []
    for kind, fn in (("proposal", "proposal.md"), ("design", "design.md")):
        if docs.get(fn):
            rows.append([key, kind, textutil.truncate_cell(textutil.mask(docs[fn]), config.DOC_CELL_MAX)])
    for cap in sorted((docs.get("specs") or {}).keys()):
        t = docs["specs"][cap]
        if t:
            rows.append([key, "spec:" + cap, textutil.truncate_cell(textutil.mask(t), config.DOC_CELL_MAX)])
    for kind, fn in (("tasks", "tasks.md"), ("record", "record.md")):
        if docs.get(fn):
            rows.append([key, kind, textutil.truncate_cell(textutil.mask(docs[fn]), config.DOC_CELL_MAX)])
    # (v1.8) research:<보고서>.md · research:<이름>/<근거>.md — 보고서(폴더 밖) 먼저, 근거는 그 뒤(화면은 접어서)
    research = docs.get("research") or {}
    for rel in sorted(research, key=lambda r: ("/" in r, r)):
        if research[rel]:
            rows.append([key, "research:" + rel, textutil.truncate_cell(textutil.mask(research[rel]), config.DOC_CELL_MAX)])
    return rows


def _git_started(h):
    """작업 트리의 구현 흔적: 기본 브랜치보다 앞선 커밋 · openspec/ 밖 미커밋. 모르면(옛 캐시 · git 실패) 흔적이 있다고 본다."""
    if h.get("commits") is None or h.get("workDirty") is None:
        return True
    return h["commits"] > 0 or h["workDirty"] > 0


def rejections_out(rej, mtimes):
    """걸려 있는 거절 + 고친 때(그 문서 파일이 거절보다 늦게 바뀌었으면 그 시각 — 작업 트리에서 읽은 문서만)."""
    out = {}
    for doc, r in sorted(rej.items()):
        t, m = to_epoch(r.get("at")), mtimes.get(doc)
        out[doc] = dict(r, fixedAt=iso(m) if (t and m and m > t) else None)
    return out


def _pr_out(pr):
    if not pr:
        return None
    out = {"number": pr.get("number"), "url": pr.get("url"), "state": pr.get("state"),
           "draft": bool(pr.get("draft")), "mergeable": pr.get("mergeable"), "ci": pr.get("ci"),
           "mergedAt": iso_from_any(pr.get("mergedAt")), "head": pr.get("headRefOid")}
    if pr.get("ciSkipped"):     # (2026-12-18) 원래 깨진 검사(기준 가지에서도 실패)를 빼고 본 ci — 뺀 검사 이름
        out["ciSkipped"], out["ciBase"] = list(pr["ciSkipped"]), pr.get("ciBase") or "main"
    return out


# ---- 로컬 작업 트리 --------------------------------------------------------------------------------

def _tail(path):
    """로그에는 경로 끝 두 마디만(…/work/notes-app-x)."""
    return "/".join([p for p in path.split("/") if p][-2:])


class LocalScanner:
    """작업 트리 읽기. git 이 실패하면(부하로 `git status` 시간 초과 등) 그 작업 트리의 마지막 좋은 결과를 그대로 쓴다 —
    한 회차 실패로 카드가 보드에서 빠졌다 돌아오지 않게. 캐시는 `git worktree list` 에서 정말 사라진 작업 트리만 버린다."""

    def __init__(self, cache, log):
        # worktrees[경로] = {sig, owned, det, times, wt: {branch, head}, root} — det 가 있으면 끝까지 읽은 결과
        self.wt_cache = cache.setdefault("worktrees", {})
        self.commit_cache = cache.setdefault("commitTimes", {})
        self.base_cache = cache.setdefault("bases", {})      # 저장소 경로 → [기본 ref, sha]
        self.prompt_memo = cache.setdefault("prompts", {})   # (v1.39) 커밋에서 읽은 프롬프트 글(바뀌지 않는다)
        self.used = set()
        self.used_commits = set()
        self.log = log
        self.git_calls = 0
        # (v1.6) 「작업 트리|head|기본 sha|폴더」 → 그 change 가 대시보드 폴더를 바꿨는지(repos.json "dashboard")
        self.dash_cache = cache.setdefault("dashTouch", {})
        self.used_dash = set()
        # (v1.38) 「작업 트리|head|기본 sha」 → 그 변경의 지문(영향 보고서를 만든 뒤에 바뀌었는지 모델 없이 안다)
        self.sig_cache = cache.setdefault("levelSigs", {})
        self.used_sigs = set()

    def level_sig(self, best, base_sha, key):
        """(v1.38) 커밋된 변경의 지문. 커밋하지 않은 것이 있으면 아직 만드는 중이라 견주지 않는다("")."""
        if not best or not base_sha or not best.get("head") or best.get("workDirty"):
            return ""
        if not (impactlevel.local(key).get("report") or {}).get("sig"):
            return ""
        k = "%s|%s|%s" % (best["worktree"], best["head"], base_sha)
        self.used_sigs.add(k)
        if k not in self.sig_cache:
            try:
                mb = gitlocal.git(["merge-base", base_sha, best["head"]], best["worktree"]).strip()
                self.sig_cache[k] = impactlevel.signature(gitlocal.git(impactlevel.diff_args(mb, best["head"]), best["worktree"]))
            except gitlocal.GitError:
                return ""
        return self.sig_cache[k]

    def dashboard_touched(self, ddir, best, base_sha):
        """(v1.6) 작업 트리 브랜치가 기본 브랜치와 갈라진 뒤 대시보드 폴더를 바꿨는지(커밋한 것 — Accept 는 미커밋을 받지 않는다)."""
        if not ddir or not best or not base_sha or not best.get("head"):
            return False
        k = "%s|%s|%s|%s" % (best["worktree"], best["head"], base_sha, ddir)
        self.used_dash.add(k)
        if k not in self.dash_cache:
            try:
                out = gitlocal.git(["diff", "--name-only", "%s...%s" % (base_sha, best["head"]), "--", ddir],
                                   best["worktree"], check=False)
            except gitlocal.GitError:
                return False
            self.dash_cache[k] = bool(out.strip())
        return self.dash_cache[k]

    def scan_repo(self, repo):
        """→ (hits: {이름: [hit]}, branches: {브랜치: 작업 트리 경로}, base(ref, sha) 첫 경로 기준)."""
        has_remote = bool(repo["repo"])
        hits, branches, base = {}, {}, (None, None)
        for rp in repo["paths"]:
            if not os.path.isdir(rp):
                self.log("저장소 경로 없음: %s" % rp)
                continue
            try:
                wts = gitlocal.list_worktrees(rp)
                b = gitlocal.base_ref(rp, has_remote)
            except gitlocal.GitError as e:
                # 목록을 못 읽었으면 사라졌는지 모른다 → 이 저장소의 작업 트리들을 앞 결과로(폴더가 없어진 것만 뺌)
                kept = [(dict(ent["wt"], path=p), ent) for p, ent in list(self.wt_cache.items())
                        if ent.get("root") == rp and "det" in ent and os.path.isdir(p)]
                self.log("작업 트리 목록 실패(앞 결과 유지 %d곳): %s: %s" % (len(kept), _tail(rp), e))
                if base == (None, None) and self.base_cache.get(rp):
                    base = tuple(self.base_cache[rp])
                pairs = [(wt, self._reuse(wt, ent)) for wt, ent in kept]
            else:
                self.base_cache[rp] = list(b)
                if base == (None, None):
                    base = b
                with ThreadPoolExecutor(max_workers=config.WORKERS) as ex:
                    results = list(ex.map(lambda w: self._scan_wt(w, b[1], has_remote, rp), wts))
                pairs = list(zip(wts, results))
            for wt, res in pairs:
                if wt["branch"]:
                    branches.setdefault(wt["branch"], wt["path"])
                for h in res:
                    hits.setdefault(h["name"], []).append(h)
        return hits, branches, base

    def _scan_wt(self, wt, base_sha, has_remote, root=None):
        path = wt["path"]
        self.used.add(path)
        ent = self.wt_cache.get(path)
        try:
            sig = gitlocal.worktree_signature(wt, base_sha)
            if ent and ent.get("sig") == sig:
                owned = ent["owned"]
            else:
                self.git_calls += 1
                owned = gitlocal.scan_ownership(wt, base_sha)
            det = gitlocal.worktree_details(wt, has_remote, base_sha) if owned else None
            if det is not None:       # (v1.27) 진행의 「마지막 커밋」 — HEAD · 기준이 그대로면 git 을 부르지 않음
                ck = "%s|%s|@last:%s" % (path, wt["head"], base_sha)
                self.used_commits.add(ck)
                if ck not in self.commit_cache:
                    self.commit_cache[ck] = gitlocal.last_own_commit(wt, base_sha)
                det["last"] = self.commit_cache[ck]
            times = {}
            for o in owned.values():
                if not os.path.isdir(os.path.join(path, o["dir"])):
                    continue
                ck = "%s|%s|%s" % (path, wt["head"], o["dir"])
                self.used_commits.add(ck)
                if ck not in self.commit_cache:
                    self.commit_cache[ck] = gitlocal.last_commit_time(path, o["dir"])
                times[o["dir"]] = self.commit_cache[ck]
        except gitlocal.GitError as e:
            if ent and "det" in ent:
                self.log("작업 트리 읽기 실패(앞 결과 유지): %s: %s" % (_tail(path), e))
                return self._reuse(wt, ent)
            self.log("작업 트리 읽기 실패: %s: %s" % (_tail(path), e))
            return []
        # 끝까지 읽었을 때만 바꾼다(중간에 실패하면 앞 결과가 그대로 남게)
        self.wt_cache[path] = {"sig": sig, "owned": owned, "det": det, "times": times,
                               "wt": {"branch": wt["branch"], "head": wt["head"]}, "root": root}
        return self._hits(wt, owned, det, times)

    def _reuse(self, wt, ent):
        """마지막 좋은 결과(가진 change · 미커밋 · 커밋 시각)로 hit 을 다시 만든다. 문서는 디스크에서 새로 읽는다(git 아님)."""
        self.used.add(wt["path"])
        for d in ent["times"]:
            self.used_commits.add("%s|%s|%s" % (wt["path"], ent["wt"]["head"], d))
        return self._hits(wt, ent["owned"], ent["det"], ent["times"])

    @staticmethod
    def _hits(wt, owned, det, times):
        path, out = wt["path"], []
        for k, o in sorted(owned.items()):
            abs_dir = os.path.join(path, o["dir"])
            if not os.path.isdir(abs_dir):
                continue
            if o["kind"] == "archive":
                m = ARCHIVE_RE.match(os.path.basename(o["dir"]))
                name, archived = m.group(2), m.group(1)
            else:
                name, archived = os.path.basename(o["dir"]), None
            docs = gitlocal.read_change_dir(abs_dir)
            out.append({
                "name": name, "worktree": path, "branch": wt["branch"], "head": wt["head"],
                "dir": o["dir"], "archivedInBranch": archived, "dirty": o["dirty"],
                "dirtyAll": det["dirtyAll"], "ahead": det["ahead"], "docs": docs,
                "commits": det.get("commits"), "workDirty": det.get("workDirty"), "last": det.get("last"),   # (v1.5 구현 흔적 — 옛 캐시엔 없음)
                "mtime": docs.get("mtime"), "commitTime": times.get(o["dir"]),
            })
        return out

    def prune(self):
        for k in list(self.wt_cache):
            if k not in self.used:
                del self.wt_cache[k]
        for k in list(self.dash_cache):
            if k not in self.used_dash:
                del self.dash_cache[k]
        for k in list(self.sig_cache):
            if k not in self.used_sigs:
                del self.sig_cache[k]
        for k in list(self.commit_cache):
            if k not in self.used_commits:
                del self.commit_cache[k]


def _best_hit(hs):
    """여러 작업 트리가 가지면: 이 change 이름의 가지(feat/<이름>) → 미커밋이 있는 active 쪽 → 파일이 가장 늦게 바뀐 곳.
    이름의 가지가 먼저인 까닭(2026-12-27): 다른 change 가 이 가지 위에 쌓이면 그 작업 트리에도 이 change 폴더가 있고 더 늦게 바뀐다 —
    그쪽을 고르면 Accept 하나가 아직 Accept 하지 않은 change 까지 병합한다(spec-kit-constitution 위의 prior-design-trace)."""
    if not hs:
        return None
    return max(hs, key=lambda h: ((h["branch"] or "").rsplit("/", 1)[-1] == h["name"],
                                  h["archivedInBranch"] is None, h["dirty"] > 0,
                                  max(h["mtime"] or 0, to_epoch(h["commitTime"]) or 0)))


# ---- 원격 없는 저장소의 main(로컬) --------------------------------------------------------------

def local_main(repo_path, base):
    ref, sha = base
    if not sha:
        return {"defaultBranch": ref or "main", "mainChanges": {}, "mainArchive": {}, "prs": []}
    ch = gitlocal.ls_tree_dirs(repo_path, sha, CHANGES)
    ch.pop("archive", None)
    ar = {k: v for k, v in gitlocal.ls_tree_dirs(repo_path, sha, CHANGES + "/archive").items() if ARCHIVE_RE.match(k)}
    return {"defaultBranch": ref, "mainChanges": ch, "mainArchive": ar, "prs": [], "local": True}


# ---- 모으기 ------------------------------------------------------------------------------------------

def collect(repos, cache, store, now=None, log=None, force_gh=False):
    """→ (changes 목록, {key: 문서 행들}, 통계)."""
    now = now or time.time()
    log = log or (lambda *a: None)
    scanner = LocalScanner(cache, log)
    changes, docs_rows, stats = [], {}, {"repos": {}, "ghFetched": []}
    from . import returns
    returned = returns.load()
    # GitHub 목록은 저장소마다 따로 기다리지 않게 한꺼번에(주기가 안 됐으면 캐시라 바로 끝남)
    remote_pre = {}
    gh_repos = [r["repo"] for r in repos if r["repo"]]
    if store is not None and gh_repos:
        with ThreadPoolExecutor(max_workers=min(6, len(gh_repos))) as ex:
            futs = {g: ex.submit(store.repo_data, g, now, force_gh) for g in dict.fromkeys(gh_repos)}
            for g, fu in futs.items():
                try:
                    remote_pre[g] = fu.result()
                except Exception as e:  # 한 저장소가 깨져도 나머지는 간다
                    log("GitHub 읽기 실패(%s): %s" % (g, e))
                    remote_pre[g] = (None, False)
    for repo in repos:
        try:
            out = _collect_repo(repo, scanner, store, now, log, remote_pre, stats)
        except gitlocal.GitError as e:
            log("저장소 %s 건너뜀: %s" % (repo["short"], e))
            continue
        for ch, drows in out:
            returns.apply(ch, returned)      # 검수 대기에서 받은 피드백 — 다시 검수를 요청할 때까지 「구현 중」
            changes.append(ch)
            docs_rows[ch["key"]] = drows
    prior.drop_shown(docs_rows)
    scanner.prune()
    stats["gitScans"] = scanner.git_calls
    prompts.prune(scanner.prompt_memo)
    changes.sort(key=lambda c: (STAGE_ORDER.get(c["stage"], 99), -(to_epoch(c["updatedAt"]) or 0), c["key"]))
    return changes, docs_rows, stats


def _code_of(repo, pl, base_sha, name, memo):
    """(v1.39) 이 change 의 코드를 읽을 자리 — 작업 트리 > 열린 PR 의 커밋(이 맥에 있을 때) > 합친 커밋."""
    root = next((p for p in repo["paths"] if os.path.isdir(p)), None)
    if pl["best"]:
        return prompts.Source.worktree(pl["best"]["worktree"], base_sha, pl["best"]["head"], memo)
    if not root:
        return None
    if pl["open_pr"] and pl["open_pr"].get("headRefOid"):
        return prompts.Source.commit(root, base_sha, pl["open_pr"]["headRefOid"], memo)
    return prompts.Source.merged(root, base_sha, name, "%s/archive/%s" % (CHANGES, pl["arch"][1]) if pl["arch"] else "", memo)


def _collect_repo(repo, scanner, store, now, log, remote_pre, stats):
    short, gh_repo = repo["short"], repo["repo"]
    hits, branches, base = scanner.scan_repo(repo)
    remote, from_github = None, False
    if gh_repo and store is not None:
        remote, fetched = remote_pre.get(gh_repo, (None, False))
        if fetched:
            stats["ghFetched"].append(short)
        from_github = remote is not None
    if remote is None and repo["paths"] and os.path.isdir(repo["paths"][0]):
        remote = local_main(repo["paths"][0], base)   # 원격 없음 · GitHub 실패 → 로컬 기본 브랜치
    remote = remote or {"defaultBranch": "main", "mainChanges": {}, "mainArchive": {}, "prs": []}
    cutoff = now - config.KEEP_DAYS * 86400

    # 이름 → archive 날짜(가장 늦은 것) · 폴더
    arch_by_name = {}
    for dated, oid in remote["mainArchive"].items():
        m = ARCHIVE_RE.match(dated)
        if m and (m.group(2) not in arch_by_name or arch_by_name[m.group(2)][0] < m.group(1)):
            arch_by_name[m.group(2)] = (m.group(1), dated, oid)
    prs = remote.get("prs") or []

    names = set(hits) | set(remote["mainChanges"])
    for nm, (d, _, _) in arch_by_name.items():
        if (to_epoch(d) or 0) >= cutoff - 86400:
            names.add(nm)
    for p in prs:
        if p["state"] == "OPEN" or (p["state"] == "CLOSED" and (to_epoch(p.get("closedAt")) or 0) >= cutoff):
            names |= set(p.get("changeDirs") or {})

    # main 기록(마지막 커밋 · 병합 PR) — 경로 · oid 로 캐시
    hist_items = []
    for nm in names:
        if nm in remote["mainChanges"]:
            hist_items.append((CHANGES + "/" + nm, remote["mainChanges"][nm]))
        elif nm in arch_by_name:
            d, dated, oid = arch_by_name[nm]
            if (to_epoch(d) or 0) >= cutoff - 86400:
                hist_items.append((CHANGES + "/archive/" + dated, oid))
    if from_github:
        history = store.history(gh_repo, hist_items)
    else:
        history = {}
        for path, _ in hist_items:
            try:
                history[path] = {"committedDate": gitlocal.last_commit_time_rev(repo["paths"][0], base[1], path), "pr": None}
            except gitlocal.GitError:
                history[path] = None

    # 이름마다 PR 고르기
    def prs_for(nm, wt_branches, state):
        cands = [p for p in prs if p["state"] == state and (nm in (p.get("changeDirs") or {}) or p.get("headRefName") in wt_branches)]
        if not cands:
            return None
        # (12-25) 이 change 의 제 가지(…/<이름>) PR 이 있으면 그것을 먼저 — 후속 change 가 앞 change 가지를 이어 받아 그 폴더를
        # 함께 건드리면 더 최근에 바뀐 후속 PR 이 잡혀 「한 PR 에 다른 change 도 있음」으로 Accept 가 막혔다
        # (notes/android-context-app-links → #315 대신 #299).
        own = [p for p in cands if (p.get("headRefName") or "").rsplit("/", 1)[-1] == nm]
        return max(own or cands, key=lambda p: to_epoch(p.get("updatedAt")) or 0)

    plan = {}
    remote_oids = []
    for nm in names:
        hs = hits.get(nm, [])
        best = _best_hit(hs)
        # (v1.2) PR 은 그 PR 자신의 diff 가 이 change 폴더를 건드릴 때 잇는다. 작업 트리 브랜치로 잇는 것은 그 폴더에
        # 아직 커밋하지 않은 파일이 있을 때만(올리기 전의 새 change) — main 을 병합해 들어온 남의 change 를 붙이지 않게.
        wt_branches = {h["branch"] for h in hs if h["branch"] and h["dirty"] > 0}
        open_pr = prs_for(nm, wt_branches, "OPEN")
        # (12-26) 이미 main 에서 archive 된 change 는, 그 옛 폴더를 함께 싣고 있는 남의 열린 PR(후속 change 가 앞 가지를 이어 받음)로 되살리지 않는다
        if open_pr and arch_by_name.get(nm) and (open_pr.get("headRefName") or "").rsplit("/", 1)[-1] != nm:
            open_pr = None
        closed_pr = prs_for(nm, wt_branches, "CLOSED")
        if closed_pr and (to_epoch(closed_pr.get("closedAt")) or 0) < cutoff and not hs:
            closed_pr = None
        merged_pr = prs_for(nm, wt_branches, "MERGED")
        pr_copy = None
        for p in (open_pr, closed_pr):
            cd = ((p or {}).get("changeDirs") or {}).get(nm)
            if cd and cd.get("oid"):
                pr_copy = cd["oid"]
                break
        main_oid = remote["mainChanges"].get(nm)
        arch = arch_by_name.get(nm)
        src_oid = None
        if best is None:
            src_oid = pr_copy or main_oid or (arch[2] if arch else None)
            if src_oid:
                remote_oids.append(src_oid)
        plan[nm] = dict(hs=hs, best=best, open_pr=open_pr, closed_pr=closed_pr, merged_pr=merged_pr,
                        pr_copy=pr_copy, main_oid=main_oid, arch=arch, src_oid=src_oid)

    if from_github:
        remote_docs = store.docs(gh_repo, remote_oids)
    else:
        remote_docs = {}
        for o in dict.fromkeys(remote_oids):
            try:
                remote_docs[o] = gitlocal.read_tree_docs(repo["paths"][0], o)
            except gitlocal.GitError:
                pass

    out, titles, histories = [], {}, prior.Histories()
    for nm in sorted(names):
        pl = plan[nm]
        best = pl["best"]
        docs = best["docs"] if best else remote_docs.get(pl["src_oid"])
        main_hist = history.get(CHANGES + "/" + nm) if pl["main_oid"] else None
        arch_hist = history.get(CHANGES + "/archive/" + pl["arch"][1]) if pl["arch"] else None
        created_cand = textutil.parse_created((docs or {}).get(".openspec.yaml"))
        recv = textutil.parse_received_at((docs or {}).get("proposal.md"))
        created_date = (recv or "")[:10] or created_cand
        open_pr = pl["open_pr"]
        archive_only = False
        if open_pr:
            cd = (open_pr.get("changeDirs") or {}).get(nm)
            archive_only = bool(cd and cd.get("archived"))
        wt_latest = None
        if pl["hs"]:
            wt_latest = max(max(h["mtime"] or 0, to_epoch(h["commitTime"]) or 0) for h in pl["hs"]) or None
        has_record = textutil.record_has_work((docs or {}).get("record.md"))   # (v1.3 승인 줄만 있으면 아님)
        prop_md, rec_md = (docs or {}).get("proposal.md"), (docs or {}).get("record.md")
        approvals = textutil.parse_approvals(rec_md)
        # (v1.18) 요청자가 PO 인 change(proposal 의 PO 요청 줄)는 proposal 승인이 필요 없다 — 수집기가 읽을 때 자동 승인으로 채워
        # 단계 · 승인 차례(계획 검토 change 는 spec 부터) · 누적 승인 · plan-approved 가 그대로 돌게 한다. record.md 에는 쓰지 않는다
        # (사람 통계 people.py 는 record.md 를 직접 읽어 이 자동 승인을 검수 실적으로 세지 않는다).
        if textutil.po_requested(prop_md) and "proposal" not in approvals:
            approvals["proposal"] = {"at": created_date, "group": "PO", "by": "PO 요청(승인 생략)", "auto": True}
        elif textutil.from_chat(prop_md) and "proposal" not in approvals:   # (2026-12-29) 채팅 요청도 같다 — 「스펙 · 설계 먼저」면 spec 차례부터
            approvals["proposal"] = {"at": created_date, "group": "PO", "by": "채팅 요청(승인 생략)", "auto": True}
        rejections = rejections_out(textutil.parse_rejections(rec_md), (docs or {}).get("mtimes") or {})
        review_req = bool(textutil.review_requested(rec_md))
        tasks = textutil.count_tasks((docs or {}).get("tasks.md"))
        # (v1.5) 구현 흔적 — 승인 전에 시작한 change(v1.4 까지의 모든 change)를 「접수」로 몰지 않게
        impl_started = bool(open_pr or review_req or (tasks and tasks[0] > 0) or textutil.record_has_impl(rec_md)
                            or any(_git_started(h) for h in pl["hs"]))
        facts = {
            "archived": pl["arch"][0] if pl["arch"] else None,
            "created": created_date if (best or pl["pr_copy"]) else None,
            "open_pr": open_pr, "open_pr_archive_only": archive_only,
            "in_main": bool(pl["main_oid"]), "main_pr": (main_hist or {}).get("pr"),
            "has_record": has_record, "closed_pr": pl["closed_pr"],
            "merged_pr": pl["merged_pr"] if best else None,
            "has_worktree": bool(best), "wt_latest": wt_latest,
            "plan_review": textutil.plan_review_state((docs or {}).get("proposal.md"), (docs or {}).get("record.md")),
            "review_requested": review_req,   # (v1.3 PR 없는 change)
            # (v1.5) 문서 검토 · 거절 · 구현 흔적
            "plan_marked": textutil.plan_marked(prop_md), "approvals": approvals, "rejections": rejections,
            "proposal_written": textutil.proposal_written(prop_md), "impl_started": impl_started,
            "from_chat": textutil.from_chat(prop_md),
            "po_request": textutil.po_requested(prop_md),   # (v1.18)
            "prior_hold": prior.holding(docs),              # (v1.36) 기존 설계 조사가 아직이거나 하지 못함
        }
        stage, archived_at, visible = decide_stage(facts, now)
        if not visible:
            continue
        if not docs and not open_pr and not best and not pl["main_oid"] and stage not in ("종료", "버림"):
            continue

        pr = open_pr or pl["closed_pr"] or pl["merged_pr"] or (main_hist or {}).get("pr") or (arch_hist or {}).get("pr")
        times = [wt_latest]
        for p in (open_pr, pl["closed_pr"], pl["merged_pr"]):
            if p:
                times.append(to_epoch(p.get("updatedAt")))
        for h in (main_hist, arch_hist):
            if h:
                times.append(to_epoch(h.get("committedDate")))
        updated = max([t for t in times if t] or [None]) if any(times) else None

        wt_root = best["worktree"] if best and best.get("worktree") else (repo["paths"] or [None])[0]
        created = recv or created_cand or (pr or {}).get("createdAt")
        key = "%s/%s" % (short, nm)
        prop = (docs or {}).get("proposal.md")
        heading = textutil.parse_title(prop)
        pr_title = (pr or {}).get("title")
        multi = len((pr or {}).get("changeDirs") or {}) > 1      # 한 PR 에 change 가 여럿이면 PR 제목은 뒤로
        if heading:
            title, title_src = heading, "heading"
        elif pr_title and not multi:
            title, title_src = pr_title, "pr"
        else:
            title, title_src = textutil.why_title(prop) or pr_title, "why"
        title = textutil.mask(title) or nm
        if best:
            where = {"worktree": best["worktree"], "branch": best["branch"], "dirty": best["dirty"],
                     "dirtyAll": best["dirtyAll"], "ahead": best["ahead"]}
            subj = short_text(best["last"]["subject"], os.path.expanduser("~")) if best.get("last") else None
            if subj:                  # (v1.27) 이 가지의 마지막 커밋(진행 표시) — 훅의 글과 같은 엄한 가림
                where["lastCommit"] = {"at": best["last"]["at"], "subject": subj}
        else:
            br = (open_pr or pl["closed_pr"] or {}).get("headRefName") or remote.get("defaultBranch")
            where = {"worktree": None, "branch": br, "dirty": None, "dirtyAll": None, "ahead": None}
        sources = []
        if best:
            sources.append("worktree")
        if pl["pr_copy"] or open_pr:
            sources.append("pr")
        if pl["main_oid"] or pl["arch"]:
            sources.append("main")
        videos = textutil.find_videos(rec_md, prop_md)
        ch = {
            "key": key, "repo": gh_repo, "repoShort": short, "name": nm, "title": title,
            "stage": stage, "createdAt": iso_from_any(created), "updatedAt": iso(updated),
            "request": textutil.parse_request((docs or {}).get("proposal.md"), config.REQUEST_MAX),
            # (v1.23) 영업 연결 — proposal 「- 고객: CU-… · 이슈: IS-…」 줄의 ID 들(없으면 None). 연결의 원천은 이 줄이다
            "link": textutil.parse_link((docs or {}).get("proposal.md")),
            # (CS) 릴리즈 — record.md 의 「- 판: <제품> <버전>」 · 「- 이동 주의: …」 줄(반영된 change 만 「릴리즈」 탭에 비친다)
            "release": releases.parse_release((docs or {}).get("record.md")),
            "where": where, "pr": _pr_out(pr), "docs": docs_summary(docs),
            "videos": videos,
            "archivedAt": archived_at, "sources": sources,
            # (2026-12-30) 검수 결과물 — record.md 「## 영상」 · 「## 결과물」에 적힌 유튜브 · 드라이브 링크와 고친 것 · 없는 까닭
            "results": review_results.card(docs, videos, log),
            # (v1.3) 계획 검토 표시 · 문서 승인(record.md 「## 승인」)
            "reviewRequest": textutil.review_requested(rec_md),   # 검수 요청 줄의 값 그대로(없으면 None) — returns 가 피드백과 견줌
            "planReview": facts["plan_marked"],
            "approvals": approvals,
            # (v1.5) 걸려 있는 거절(승인 안 된 문서의 마지막 거절 줄) — {문서: {at, group, by, reason, fixedAt}}
            "rejections": rejections,
            # (v1.8) 추가 연구 — record.md 「## 연구」 절의 마지막 줄(요청됨 · 진행 중 · 가능 · 조건부 가능 · 불가 · 중단), 없으면 None
            "research": textutil.parse_research(rec_md),
            # (v1.10) 영상 만들기 — record.md 「## 영상 요청」 절의 마지막 줄(요청됨 · 만드는 중 · 못 만듦), 없으면 None
            "videoReq": textutil.parse_video_request(rec_md),
            # (v1.35) 구현 전 확인 · 가정 — 스펙이 쓰였으면 스펙의 Assumptions, 아니면 record.md 「## 구현 전 확인」(둘 다 없으면 None)
            "preflight": preflight.card(docs),
            # (v1.36) 기존 설계 — 앞선 change 의 그때 설계와 이번 판단(design.md 의 절 > record.md 의 조사 > 스펙 델타에서 센 것, 없으면 None)
            "prior": prior.card(docs, short, lambda: histories.of(wt_root), nm, hold=facts["prior_hold"] if facts["plan_marked"] else "", log=log),
            # (v1.6) Accept 하면 운영에 나가는 것(deploy.json + 대시보드 폴더를 바꾼 board change) — 없으면 None
            "deploy": deployplan.snapshot(
                (docs or {}).get("deploy.json"),
                repo.get("dashboard") if stage not in ("종료", "버림", "스펙 반영 대기")
                and scanner.dashboard_touched(repo.get("dashboard"), best, base[1]) else None),
        }
        # (v1.38) 영향 수준 — record.md 에 적힌 줄과, 사람이 요청해 만든 보고서(이 맥). 여기서 판정하지 않는다
        ch["impactLevel"], level_rows = impactlevel.attach(docs, key, scanner.level_sig(best, base[1], key), ended=stage in ("종료", "버림"), publish=repo.get("atlas", True), log=log, now=now)
        if stage == "종료":
            if pl["arch"]:
                ch["archivePath"] = "%s/archive/%s" % (CHANGES, pl["arch"][1])
            else:
                cd = ((pl["merged_pr"] or {}).get("changeDirs") or {}).get(nm) or {}
                ch["archivePath"] = cd.get("dir") if cd.get("archived") else None
        else:
            ch["archivePath"] = None
        # (v1.13) 사람 · 유형 · 재작업 · 영상 통계에 쓰는 기계 꼴 사실(runner 가 떼어 people 로 넘김 — 스냅숏에 싣지 않음)
        from . import people
        ch["_facts"] = people.facts_from_docs(docs)
        titles[key] = (title_src, (pr or {}).get("number"), prop, nm)
        # (v1.39) 프롬프트 — 고객 비공개 저장소와 글을 더 싣지 않기로 한 저장소("atlas": false)는 수와 이름만
        ch["prompts"], prompt_rows = (None, []) if stage == "버림" else prompts.attach(
            docs, key, lambda: _code_of(repo, pl, base[1], nm, scanner.prompt_memo), private=repo.get("customer_private") or not repo.get("atlas", True), log=log)
        out.append((ch, doc_rows(key, docs) + (prior.doc_rows(key, ch["prior"], wt_root) if stage not in ("종료", "버림") and repo.get("atlas", True) else []) + level_rows + prompt_rows))   # "atlas": false = 글을 더 싣지 않기로 한 저장소
    # 같은 PR 제목을 여러 change 가 나눠 가지면(한 PR 에 여럿 · main 기록의 PR) 그 change 들은 Why 첫 문장으로
    by_pr = {}
    for key, (src, num, _, _) in titles.items():
        if src == "pr" and num:
            by_pr.setdefault(num, []).append(key)
    for ch, _ in out:
        src, num, prop, nm = titles[ch["key"]]
        if src == "pr" and len(by_pr.get(num, [])) > 1:
            ch["title"] = textutil.mask(textutil.why_title(prop)) or nm
    stats["repos"][short] = {"worktreesWithChanges": len({h["worktree"] for hs in hits.values() for h in hs}),
                             "changes": len(out), "github": from_github}
    return out
