"""(v1.13) 사람 · 역할별 검수 성과 · 유형 · 재작업 · 영상 통계 — 옛 작업 보드 대시보드의 「유형별 · 재작업 · 검수자 평가 · 사람」을
change 모델로 다시 들여온 것(docs/CONTRACT.md 「사람 · 유형 · 재작업 · 영상(v1.13)」, openspec/changes/people-stats/design.md).

사람 말의 뜻은 읽지 않는다. 쓰는 것은 모두 기계 꼴이다 — proposal 「## 요청」의 줄(받은 곳 · 유형 · 고치는 change), record.md 의
「## 승인」 · 「## 피드백」 · 검수 요청 · 제작 파일 줄, 「받은 사건」 처리 기록(events.json — 누가 · 언제 · 결과), inbox 의 accept 끝 줄,
수집기가 회차마다 남기는 단계 기록(stages.json), change 폴더를 바꾼 커밋 시각, 채팅 승인 커밋 제목의 「(채팅 승인 …)」 표시.

- 유형: change 마다 하나. 시트 「변경」 「유형」 칸에서 사람이 고른 값 > proposal `- 유형:` 줄 > types.json(이 맥 — 모델이 판단해 적음).
- 재작업 한 번(round) = 결과가 나온 뒤 다시 일이 더해진 것:
    검수 중   — 검수 요청(검수 대기) 뒤 온 피드백 다음에 일이 더해짐(change 폴더 커밋 · 검수 요청을 거둠 · 다시 검수 요청),
                또는 검수 요청을 거두고 구현 중으로 돌아감(누가 — 기록 없음)
    Accept 뒤 — Accept(병합 · archive)로 끝난 뒤 같은 change 에 온 피드백. (v1.19) 단계가 종료 · 버림일 때 온 피드백(events.json
                `ended`)은 빼고 — 이슈로만 보고 — 그 피드백으로 만든 후속 change 로 센다(한 재작업을 두 번 세지 않게)
    후속 change — 새 change 가 `- 고치는 change: <key>`(new-change.sh --follows)로 이 change 를 고침 · (v1.15) 또는 같은 이슈 장부
                follows.json(모델 판정 · 오케스트레이터) — 사슬이면 뿌리에 모은다(issues.py). 재작업률은 이슈(뿌리) 하나로 센다.
- 검수자 평가(역할별 — PO · 비즈니스 · 아키텍트, 한 사람이 여러 역할이면 줄을 나눔): 승인(proposal 승인 · Accept → PO,
  spec 승인 → 비즈니스, design 승인 → 아키텍트) · 놓침(승인 뒤 14일 안의 재작업 — 자기가 낸 이슈면 놓침 아님) · 잡아냄
  (자기가 낸 이슈로 실제 재작업 · spec · design 거절 뒤 고쳐짐) · 지켜보는 중 · 유지율 · 잡아낸 비율 · 점수(유지율의 윌슨 하한 95%) · 마지막 검수.
"""
import json
import math
import os
import re

from . import config, gitlocal, issues, queues, results, textutil
from .core import iso, to_epoch

TYPES = ["결함 수정", "기능 추가", "개선", "운영", "문서 · 영상", "조사"]   # 옛 작업 보드와 같은 낱말 · 같은 순서
TYPE_ALIASES = {"문서": "문서 · 영상", "영상": "문서 · 영상", "문서·영상": "문서 · 영상", "문서/영상": "문서 · 영상"}
ROLE_ROWS = ["PO", "비즈니스", "아키텍트"]
DOC_ROLE = {"proposal": "PO", "spec": "비즈니스", "design": "아키텍트"}
ROLE_OF_ROLE = {"po": "PO", "uiux": "비즈니스", "architect": "아키텍트"}     # 「역할」 탭 역할 → 평가 줄 역할
REGISTRANT = "등록"
FEEDBACK_ROLE = "피드백"
UNKNOWN = "알 수 없음"
CHAT = "채팅"
VOICE = "음성"                     # (v1.20) 음성 앞단 요청(받은 곳 「음성 · V-…」)의 요청자 · 갈래 — 채팅과 같은 셈
NOBODY = "기록 없음"
WINDOW_DAYS = 14                   # 놓침 · 지켜보는 중의 창(옛 보드 REVIEW_WINDOW_DAYS)
WILSON_Z = 1.96
REVIEW_STAGES = ("검수 대기", "병합 실패")
BY_FEEDBACK = "피드백"      # stages.json 줄의 넷째 칸 — 피드백으로 「구현 중」에 돌아가 있음(returns)
RESULT_STAGES = ("검수 대기", "병합 실패", "스펙 반영 대기", "종료")
LEDGER_KEEP_DAYS = 365             # 보드에서 빠진 change 의 통계를 남기는 날 수
HIST_KEEP = 200                    # change 마다 단계 기록 줄 수
HIST_KEEP_DAYS = 120
ROUND_KINDS = ("검수 중", "Accept 뒤", "후속 change")
ACT_ORDER = ["요청", "proposal 승인", "proposal 거절", "spec 승인", "spec 거절", "design 승인", "design 거절", "연구", "피드백", "이슈",
             "Accept", "버림", "마케팅", "홍보 안 함"]
SEP = " · "
ARCHIVE_SUBJECT = ("archive", "openspec: archive")     # change 폴더를 archive 로 옮기는 커밋(일이 더해진 것이 아님)
_CHAT_MARK = "채팅 승인"
_CHAT_NAME_RES = [re.compile(r"\barchive:?\s+([a-z0-9][a-z0-9-]*)"), re.compile(r"\bMerge\s+(?:branch\s+)?'?(?:[\w.-]+/)?([a-z0-9][a-z0-9-]*)'?")]


# ---- 유형 ------------------------------------------------------------------------------------------

def norm_type(v):
    """유형 글 → 약속한 유형(가운뎃점 · 빈칸 모양은 가리지 않음, 「문서」 · 「영상」은 「문서 · 영상」), 모르면 None."""
    s = " ".join(str(v or "").replace("•", "·").replace("‧", "·").replace("・", "·").split())
    if not s:
        return None
    s2 = re.sub(r"\s*·\s*", " · ", s)
    if s2 in TYPES:
        return s2
    for t in TYPES:
        if s2.replace(" ", "") == t.replace(" ", ""):
            return t
    return TYPE_ALIASES.get(s2.replace(" ", "")) or TYPE_ALIASES.get(s2)


def types_file():
    return os.path.join(config.STATE_DIR, "types.json")


def load_types(path=None):
    """types.json `{key: 유형}` — 이 맥(모델이 기존 change 의 proposal 을 읽고 판단해 적은 것). 맞지 않는 값은 건너뜀."""
    try:
        with open(path or types_file(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if isinstance(data, dict) and isinstance(data.get("types"), dict):
        data = data["types"]
    out = {}
    for k, v in (data or {}).items() if isinstance(data, dict) else []:
        t = norm_type(v)
        if t and isinstance(k, str) and "/" in k:
            out[k] = t
    return out


def save_types(types, path=None):
    """types.json 을 통째로 쓴다(key 순 · 임시 파일 뒤 바꿔 넣기 — 수집기가 읽는 중에도 반쯤 쓴 파일을 보지 않게)."""
    path = path or types_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({k: types[k] for k in sorted(types)}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def resolve_type(key, type_line, sheet_overrides, file_types):
    """→ (유형, 출처) — 시트 칸(사람이 고름) > proposal 줄 > types.json. 없으면 (None, None)."""
    t = norm_type((sheet_overrides or {}).get(key))
    if t:
        return t, "시트"
    t = norm_type(type_line)
    if t:
        return t, "proposal"
    t = (file_types or {}).get(key)
    if t:
        return t, "types.json"
    return None, None


def sheet_type_changes(rows, written, overrides):
    """(v1.13) 「변경」 「유형」 칸을 읽은 것으로 사람이 고친 값을 찾는다.
    rows = [(key, 칸 글)…], written = {key: 수집기가 지난번 그 행에 쓴 유형 글}, overrides = {key: 사람이 고른 유형}(고쳐 씀).
    수집기가 쓴 값과 다르면 사람이 고친 것: 맞는 유형이면 그 값, 빈칸이면 사람이 지운 것(자동으로 돌아감), 모르는 글은 무시.
    → 바뀐 key 목록."""
    changed = []
    for key, cell in rows:
        if not key or key not in written:
            continue
        cell = " ".join(str(cell or "").split())
        if cell == (written.get(key) or ""):
            continue
        if not cell:
            if key in overrides:
                overrides.pop(key)
                changed.append(key)
            continue
        t = norm_type(cell)
        if t and overrides.get(key) != t:
            overrides[key] = t
            changed.append(key)
    return changed


# ---- 이름 ------------------------------------------------------------------------------------------

def clean_name(n):
    n = " ".join(str(n or "").replace("·", " ").split())[:40]
    return n


class Names:
    """이름 맞추기: 「역할」 탭(이메일 → 이름)이 있으면 계정의 @ 앞 글(이름을 정하기 전에 남은 승인 줄 · 사건)을 그 사람의 이름으로.
    새 이름을 지어내지 않는다 — 시트 「역할」 탭에 있는 이름 · 계정 이름만 쓴다."""

    def __init__(self, people=None):
        self.alias = {}
        for email, p in (people or {}).items():
            local = email.split("@")[0]
            name = clean_name(p.get("name")) if isinstance(p, dict) else ""
            if local and name and local != name:
                self.alias[local] = name
        self.roles = {}
        for email, p in (people or {}).items():
            name = clean_name((p or {}).get("name")) or email.split("@")[0]
            self.roles[name] = [ROLE_OF_ROLE[r] for r in (p or {}).get("roles") or [] if r in ROLE_OF_ROLE]

    def __call__(self, n):
        n = clean_name(n)
        if not n:
            return UNKNOWN
        if "@" in n:
            n = n.split("@")[0]
        return self.alias.get(n, n)

    def main_role(self, name):
        """잡아냄을 셀 줄 — 그 사람이 「역할」 탭에서 가진 첫 역할(PO → 비즈니스 → 아키텍트), 모르면 PO(결과 검수는 PO 의 일)."""
        rs = self.roles.get(name) or []
        for r in ROLE_ROWS:
            if r in rs:
                return r
        return "PO"


# ---- 단계 기록(stages.json) -------------------------------------------------------------------------

def stages_file():
    return os.path.join(config.STATE_DIR, "stages.json")


def load_history(path=None):
    try:
        with open(path or stages_file(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict) or not isinstance(data.get("changes"), dict):
        data = {"version": 1, "changes": {}}
    return data


def record_history(hist, changes, facts, now):
    """회차마다: change 의 (단계, 검수 요청 줄 시각)이 지난 줄과 다르면 한 줄 덧붙인다 → 바뀌었는지.
    「검수 대기 → 구현 중」(검수 요청을 거둠) · 「다시 검수 요청」을 알아보는 원천. 120일 동안 안 보인 change 는 지운다."""
    dirty = False
    ch = hist.setdefault("changes", {})
    stamp = iso(now)
    for c in changes:
        f = (facts or {}).get(c["key"]) or {}
        rr = f.get("rr")
        row = [stamp, c.get("stage") or "", iso(rr) if rr else ""] + ([BY_FEEDBACK] if c.get("returned") else [])
        ent = ch.setdefault(c["key"], {"log": []})
        log = ent.setdefault("log", [])
        if not log or log[-1][1:] != row[1:]:
            log.append(row)
            del log[:-HIST_KEEP]
            dirty = True
        if ent.get("seen", "")[:10] != stamp[:10]:
            dirty = True
        ent["seen"] = stamp
    cutoff = now - HIST_KEEP_DAYS * 86400
    for key in list(ch):
        if (to_epoch(ch[key].get("seen")) or 0) < cutoff:
            del ch[key]
            dirty = True
    return dirty


def _hist_rows(hist, key):
    """→ [(때, 단계, 검수 요청 줄 시각)]. 피드백만으로 「구현 중」에 간 줄(BY_FEEDBACK)은 「검수 대기」로 읽는다 — 답만 하고 끝난 피드백이나
    질문으로 되돌린 것을 재작업 · 재검수로 세지 않게. 일이 더해진 것은 그 뒤의 커밋 · 새 검수 요청으로 안다."""
    out = []
    for r in ((hist or {}).get("changes", {}).get(key) or {}).get("log") or []:
        t = to_epoch(r[0]) if r else None
        if t is not None and len(r) >= 3:
            out.append((t, "검수 대기" if len(r) > 3 and r[3] == BY_FEEDBACK else r[1], to_epoch(r[2]) if r[2] else None))
    return out


def _in_review(stage, rr):
    return stage in REVIEW_STAGES or rr is not None


# ---- git(채팅 승인 커밋 · change 폴더 커밋) ----------------------------------------------------------

def chat_accepts(repos, cache, now, log=None, git=None):
    """저장소마다 기본 가지 기록에서 「(채팅 승인 …)」 표시가 있는 archive · Merge 커밋 → {key: 가장 이른 커밋 시각(epoch)}.
    기본 가지 sha 마다 cache.json 「chatAccepts」에 둔다(같으면 git 을 다시 부르지 않음)."""
    git = git or gitlocal.git
    store = cache.setdefault("chatAccepts", {})
    bases = cache.get("bases") or {}
    out, used = {}, set()
    since = "%d days ago" % (config.KEEP_DAYS + WINDOW_DAYS + 30)
    for repo in repos:
        for rp in repo.get("paths") or []:
            ref = bases.get(rp)
            if not ref or not ref[1] or not os.path.isdir(rp):
                continue
            ck = "%s|%s" % (rp, ref[1])
            used.add(ck)
            if ck not in store:
                try:
                    txt = git(["log", ref[1], "--since=" + since, "--format=%cI%x00%s", "--grep=" + _CHAT_MARK], rp, check=False)
                except gitlocal.GitError as e:
                    if log:
                        log("채팅 승인 커밋 읽기 실패(%s): %s" % (repo["short"], str(e)[:200]))
                    continue
                found = {}
                for line in (txt or "").splitlines():
                    if "\x00" not in line:
                        continue
                    when, subj = line.split("\x00", 1)
                    if _CHAT_MARK not in subj:
                        continue
                    for rx in _CHAT_NAME_RES:
                        m = rx.search(subj)
                        if m:
                            t = to_epoch(when)
                            if t and (m.group(1) not in found or t < found[m.group(1)]):
                                found[m.group(1)] = t
                            break
                store[ck] = found
            for name, t in (store.get(ck) or {}).items():
                key = "%s/%s" % (repo["short"], name)
                if key not in out or t < out[key]:
                    out[key] = t
            break   # 첫 경로(주 체크아웃)만
    for k in list(store):
        if k not in used:
            del store[k]
    return out


class FolderCommits:
    """change 폴더(openspec/changes/<이름> · archive 폴더)를 바꾼 커밋 시각 — 병합 커밋 · archive 커밋은 뺀다. (경로 · ref sha · 이름)마다 캐시."""

    def __init__(self, cache, repos, git=None, log=None):
        self.store = cache.setdefault("folderCommits", {})
        self.used = set()
        self.git = git or gitlocal.git
        self.log = log
        self.repos = {r["short"]: r for r in repos or []}
        self.bases = cache.get("bases") or {}

    def __call__(self, c):
        """→ 오름차순 epoch 목록(모르면 [])."""
        w = c.get("where") or {}
        name = c.get("name") or c["key"].split("/", 1)[-1]
        paths = ["openspec/changes/" + name]
        if c.get("archivePath"):
            paths.append(c["archivePath"])
        if w.get("worktree") and os.path.isdir(w["worktree"]):
            cwd, ref = w["worktree"], "HEAD"
            try:
                ref = self.git(["rev-parse", "HEAD"], cwd, check=False).strip() or "HEAD"
            except gitlocal.GitError:
                return []
        else:
            repo = self.repos.get(c.get("repoShort") or c["key"].split("/")[0]) or {}
            rp = next((p for p in repo.get("paths") or [] if os.path.isdir(p)), None)
            base = self.bases.get(rp) if rp else None
            if not rp or not base or not base[1]:
                return []
            cwd, ref = rp, base[1]
        ck = "%s|%s|%s" % (cwd, ref, name)
        self.used.add(ck)
        if ck not in self.store:
            try:
                txt = self.git(["log", "--no-merges", "--format=%cI%x00%s", ref, "--"] + paths, cwd, check=False)
            except gitlocal.GitError:
                return []
            times = []
            for line in (txt or "").splitlines():
                if "\x00" not in line:
                    continue
                when, subj = line.split("\x00", 1)
                if subj.strip().lower().startswith(ARCHIVE_SUBJECT):
                    continue
                t = to_epoch(when)
                if t:
                    times.append(t)
            self.store[ck] = sorted(times)
        return list(self.store.get(ck) or [])

    def prune(self):
        for k in list(self.store):
            if k not in self.used:
                del self.store[k]


# ---- change 하나의 사실(core 가 문서에서 만든다) ----------------------------------------------------

def facts_from_docs(docs, video_req=None):
    """proposal · record.md 에서 통계에 쓰는 기계 꼴 사실만 → dict(스냅숏에 그대로 싣지 않음 — runner 가 뗀다)."""
    docs = docs or {}
    prop, rec = docs.get("proposal.md"), docs.get("record.md")
    allv = textutil.find_videos(rec, prop, with_old=True)
    allv += [{"old": bool(i.get("old"))} for i in (results.quiet(rec) or {"items": []})["items"] if i["kind"] == results.VIDEO and i["src"] != "yt"]   # 드라이브 영상
    return {
        "typeLine": textutil.parse_type_line(prop),
        "follows": textutil.parse_follows(prop),
        "followsSame": textutil.parse_same_issue(prop),        # (v1.15) (kind, 까닭) — 「- 같은 이슈:」 줄
        "source": textutil.parse_source(prop),
        "feedback": textutil.parse_feedback_times(rec),
        "rr": textutil.review_request_epoch(rec),
        "decisions": textutil.parse_decisions(rec),
        "videosNow": sum(1 for v in allv if not v["old"]),
        "videosOld": sum(1 for v in allv if v["old"]),
        "prodFiles": textutil.parse_prod_files(rec),
    }


def facts_from_rows(rows):
    """「문서」 탭 행([key, 문서, 본문]…) → facts_from_docs — 작업 트리가 사라진 버린 change(흔적 카드)에 쓴다."""
    docs = {}
    for r in rows or []:
        if len(r) >= 3 and r[1] in ("proposal", "record"):
            docs[r[1] + ".md"] = r[2]
    return facts_from_docs(docs)


def load_inbox(path=None):
    """inbox.jsonl 줄들(못 읽는 줄은 건너뜀)."""
    out = []
    try:
        with open(path or config.inbox_file(), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict):
                    out.append(d)
    except OSError:
        pass
    return out


# ---- 회차 맥락(사건 · inbox · 요청 잇기 · 질문 큐) ------------------------------------------------------

OK_PREFIX = {
    "accept": ("병합됨", "archive 됨"),
    "drop": ("버림",),
    "feedback": ("피드백 받음",),
    "marketing": ("홍보 요청 받음",),
    "marketing-skip": ("홍보 안 함",),
    "research": ("연구 요청 받음",),
}


def _ok(rec):
    r = str(rec.get("result") or "")
    return r.startswith(OK_PREFIX.get(rec.get("kind"), ("\x00",)))


class Context:
    """회차마다 한 번 만든다. events = events.json 「processed」 값들(v1.13 은 by · sentAt · role 을 가짐), inbox = inbox.jsonl 줄들,
    requests = requests.json 「requests」, qa = 질문 큐(queues.read_all()[QA]), names = Names, chat = {key: epoch}, commits = FolderCommits."""

    def __init__(self, events=None, inbox=None, requests=None, qa=None, names=None, chat=None, commits=None, hist=None, now=None):
        self.names = names or Names()
        self.chat = chat or {}
        self.commits = commits or (lambda c: [])
        self.hist = hist or {}
        self.qa = qa
        self.now = now
        self.by_key = {}
        for rec in (events or []):
            if isinstance(rec, dict) and rec.get("key"):
                self.by_key.setdefault(rec["key"], []).append(rec)
        self.accept_done = {}       # key → [끝난 때(epoch)…]  (inbox 의 accept 병합 · 끝 줄)
        self.propose = {}           # fp → inbox propose 줄
        for d in inbox or []:
            if not isinstance(d, dict):
                continue
            if d.get("kind") == "accept" and d.get("status") in ("병합", "끝"):
                t = to_epoch(d.get("at"))
                if t:
                    self.accept_done.setdefault(d.get("key"), []).append(t)
            elif d.get("kind") == "propose" and d.get("fp"):
                self.propose[d["fp"]] = d
        self.requester_of = {}      # key → (이름, 받은 곳)
        for fp, link in (requests or {}).items():
            keys = link.get("keys") or ([link["key"]] if link.get("key") else [])
            src = self.propose.get(fp) or {}
            who = _who_of_propose(src, self._event_by_fp(fp))
            if not who:
                continue
            for k in keys:
                self.requester_of.setdefault(k, who)

    def _event_by_fp(self, fp):
        for recs in self.by_key.values():
            for r in recs:
                if r.get("fp") == fp:
                    return r
        return None

    def events_of(self, key, kind=None):
        return [r for r in self.by_key.get(key, []) if kind is None or r.get("kind") == kind]


def _who_of_propose(line, rec):
    """대시보드 새 요청을 보낸 사람 — inbox propose 줄의 「대시보드 · <이름>」(수집기가 「역할」 탭 이름으로 쓴 것) > 처리 기록의 by > 계정 @ 앞."""
    src = str((line or {}).get("source") or "")
    if src.startswith("대시보드 · "):
        return src[len("대시보드 · "):].strip()
    if rec and rec.get("by"):
        return rec["by"]
    who = str((line or {}).get("who") or "")
    return who.split("@")[0] if who else None


def _t(rec):
    return to_epoch(rec.get("sentAt")) or to_epoch(rec.get("at"))


def _when(v):
    """시각 글 → epoch. 날짜만 있는 값(openspec archive 폴더의 날짜 — UTC 날짜)은 그날(UTC)의 끝으로 본다(한국 시각 다음 날 08:59:59) —
    그날 안의 어느 때인지 모르니 일찍 잡아 다른 일(피드백 · 검수 요청)을 「결과 뒤」로 잘못 보지 않게."""
    t = to_epoch(v)
    if t is not None and len(str(v).strip()) == 10:
        t += 86400 + 9 * 3600 - 1
    return t


# ---- change 하나 → 통계 항목 ---------------------------------------------------------------------------

def requester_of(c, facts, ctx):
    """→ (이름, 받은 곳 갈래 「대시보드」 · 「채팅」 · (v1.20) 「음성」 · 「그 밖」 | None). 대시보드 새 요청(requests.json 으로 이은 propose 줄)의
    보낸 사람 > proposal 「받은 곳」(채팅 → 「채팅」, 대시보드 · <이름> → 그 이름, (v1.20) 음성 · V-… → 「음성」, 그 밖은 적힌 글 그대로) >
    「알 수 없음」. (requests.json 의 v1.20 채팅 · 음성 줄은 지문 열쇠가 아니라 여기 첫 갈래에 걸리지 않는다 — proposal 「받은 곳」으로 셈)"""
    who = ctx.requester_of.get(c["key"])
    if who:
        return ctx.names(who), "대시보드"
    src = (facts or {}).get("source")
    if src:
        if src == CHAT:
            return CHAT, "채팅"
        if src.startswith("대시보드 · "):
            return ctx.names(src[len("대시보드 · "):]), "대시보드"
        # (v1.20) 음성 앞단 요청(받은 곳 「음성 · V-MMDD-NN」)은 채팅처럼 한 갈래 — 접수 번호마다 다른 요청자로 세지 않는다
        if textutil.source_via(src)[0] == textutil.VIA_VOICE:
            return VOICE, "음성"
        return clean_name(src) or UNKNOWN, "그 밖"
    return UNKNOWN, None


def _accepts(c, ctx):
    """끝난 Accept → [(때, 이름)] — 대시보드 Accept(events.json, 끝난 때는 inbox 의 병합 줄) · 채팅 승인 커밋 · 그 밖의 병합(이름 없음)."""
    out = []
    dones = sorted(ctx.accept_done.get(c["key"]) or [])
    for rec in ctx.events_of(c["key"], "accept"):
        if not _ok(rec):
            continue
        t0 = _t(rec) or 0
        t = next((d for d in dones if d >= t0 - 60), None) or to_epoch(rec.get("at")) or t0
        out.append((t, ctx.names(rec.get("by")) if rec.get("by") else UNKNOWN))
    chat = ctx.chat.get(c["key"])
    if chat and not any(abs(t - chat) < 3600 for t, _ in out):
        out.append((chat, CHAT))
    if not out and c.get("stage") in ("종료", "스펙 반영 대기"):
        pr = c.get("pr") or {}
        t = to_epoch(pr.get("mergedAt")) or _when(c.get("archivedAt")) or to_epoch(c.get("updatedAt"))
        if t:
            out.append((t, UNKNOWN))
    return sorted(out)


def change_entry(c, facts, ctx):
    """스냅숏 change 하나 + 사실 + 맥락 → 통계 항목(ledger · 「통계」 탭 한 줄). 후속 change 재작업은 모아 셀 때 더한다(aggregate)."""
    key = c["key"]
    facts = facts or {}
    now = ctx.now
    names = ctx.names
    hist = _hist_rows(ctx.hist, key)
    acts = []
    requester, via = requester_of(c, facts, ctx)
    created = to_epoch(c.get("createdAt"))
    acts.append((REGISTRANT, requester, "요청", created))
    # 문서 승인 · 거절(record.md 「## 승인」)
    dec = facts.get("decisions") or {"approvals": {}, "rejects": {}}
    approvals = []
    for doc, a in (dec.get("approvals") or {}).items():
        role = DOC_ROLE.get(doc)
        t = to_epoch(a.get("at"))
        if role:
            nm = names(a.get("by"))
            approvals.append({"role": role, "name": nm, "at": t, "what": doc + " 승인"})
            acts.append((role, nm, doc + " 승인", t))
    rejects = []
    for doc, lst in (dec.get("rejects") or {}).items():
        role = DOC_ROLE.get(doc)
        appr = to_epoch(((dec.get("approvals") or {}).get(doc) or {}).get("at"))
        fixed = to_epoch((((c.get("rejections") or {}).get(doc) or {}).get("fixedAt")))
        for r in lst:
            t = to_epoch(r.get("at"))
            nm = names(r.get("by"))
            acts.append((role, nm, doc + " 거절", t))
            if doc != "proposal":
                caught = bool((appr and t and appr > t) or (fixed and t and fixed > t))
                rejects.append({"role": role, "name": nm, "at": t, "caught": caught})
    # Accept(끝난 것)
    accepts = _accepts(c, ctx)
    for t, nm in accepts:
        approvals.append({"role": "PO", "name": nm, "at": t, "what": "Accept"})
        acts.append(("PO", nm, "Accept", t))
    accept_done = accepts[0][0] if accepts else None
    # 그 밖의 사건(버림 · 마케팅 · 홍보 안 함 · 연구)
    for kind, act, role in (("drop", "버림", "PO"), ("marketing", "마케팅", "PO"), ("marketing-skip", "홍보 안 함", "PO"),
                            ("research", "연구", None)):
        for rec in ctx.events_of(key, kind):
            if _ok(rec):
                r = role or ROLE_OF_ROLE.get(rec.get("role"), "아키텍트")
                acts.append((r, names(rec.get("by")) if rec.get("by") else UNKNOWN, act, _t(rec)))
    # 결과가 처음 나온 때(단계 기록 · 검수 요청 줄 · 끝난 Accept · PR 병합 — 날짜만 아는 archive 는 그날 끝으로) · 끝난 때
    pr = c.get("pr") or {}
    first = [t for t, st, rr in hist if st in RESULT_STAGES or rr is not None]
    first += [x for x in (facts.get("rr"), accept_done, to_epoch(pr.get("mergedAt")) if pr.get("state") == "MERGED" else None) if x]
    if not first and c.get("stage") in RESULT_STAGES:
        first.append(_when(c.get("archivedAt")) or to_epoch(c.get("updatedAt")) or now)
    first_result = min(first) if first else None
    ended = None
    if c.get("stage") == "종료":
        ended = accept_done or to_epoch(pr.get("mergedAt")) or _when(c.get("archivedAt"))
    elif c.get("stage") == "버림":
        drops = [_t(r) for r in ctx.events_of(key, "drop") if _ok(r) and _t(r)]
        rj = ((c.get("rejections") or {}).get("proposal") or {}).get("at")
        ended = min(drops) if drops else (to_epoch(rj) or to_epoch(c.get("updatedAt")))
    # 피드백(받은 사건 + record.md 줄 — 같은 때는 하나)
    fbs = []
    ended_fbs = set()     # (v1.19) 끝난(종료 · 버림) change 에 온 피드백(events.json `ended`) — 재작업은 후속 change 로 센다
    for rec in ctx.events_of(key, "feedback"):
        if _ok(rec) and _t(rec):
            fbs.append((_t(rec), names(rec.get("by")) if rec.get("by") else UNKNOWN))
            if rec.get("ended"):
                ended_fbs.add(_t(rec))
    for s in facts.get("feedback") or []:
        t = to_epoch(s)
        if t and not any(abs(t - x) < 90 for x, _ in fbs):
            fbs.append((t, UNKNOWN))
    fbs.sort()
    rounds, issue_times = _rounds(c, facts, ctx, hist, fbs, accept_done, first_result, ended_fbs)
    for t, nm in fbs:
        acts.append((FEEDBACK_ROLE, nm, "이슈" if t in issue_times else "피드백", t))
    # 영상
    vr = c.get("videoReq") or {}
    mk = queues.marketing_of(ctx.qa, key) if ctx.qa else None
    video = {"now": facts.get("videosNow", len(c.get("videos") or [])), "old": facts.get("videosOld", 0),
             "req": vr.get("state") if vr else None,
             "marketing": queues.marketing_label(mk) if mk else None,
             "files": facts.get("prodFiles")}
    acts = [{"role": r, "name": n, "act": a, "at": iso(t) if t else None} for r, n, a, t in acts if r]
    acts.sort(key=lambda x: (x["at"] or "", ACT_ORDER.index(x["act"]) if x["act"] in ACT_ORDER else 99))
    return {
        "key": key, "repo": c.get("repo") or c.get("repoShort"), "repoShort": c.get("repoShort") or key.split("/")[0],
        "title": c.get("title") or c.get("name") or key, "stage": c.get("stage"),
        "type": c.get("type"), "typeFrom": c.get("typeFrom"),
        "requester": requester, "via": via, "follows": facts.get("follows"),
        "followsKind": (facts.get("followsSame") or (None, None))[0] if facts.get("follows") else None,     # (v1.15) proposal 「- 같은 이슈:」
        "followsWhy": (facts.get("followsSame") or (None, None))[1] if facts.get("follows") else None,
        "createdAt": c.get("createdAt"), "firstResultAt": iso(first_result) if first_result else None,
        "endedAt": iso(ended) if ended else None,
        "rounds": rounds, "acts": acts,
        "approvals": [dict(a, at=iso(a["at"]) if a["at"] else None) for a in approvals],
        "rejects": [dict(r, at=iso(r["at"]) if r["at"] else None) for r in rejects],
        "video": video,
    }


def _rounds(c, facts, ctx, hist, fbs, accept_done, first_result, ended_fbs=()):
    """→ (재작업 회차 목록, 이슈로 본 피드백 시각들). 회차 = {"at", "kind", "by": [이름…], "ref": None}.
    (v1.19) ended_fbs = 끝난(종료 · 버림) change 에 대시보드로 보낸 피드백 시각 — 이슈로는 보지만 회차로 세지 않는다. 오케스트레이터가 그 피드백으로
    만든 후속 change(`- 고치는 change: <key>`)가 이 change 의 「후속 change」 회차가 되므로, 「Accept 뒤」로도 세면 한 재작업을 두 번 센다.
    후속 change 를 만들지 않고 답만 하면 재작업이 아니다(옛 정의와 같음)."""
    rr_now = facts.get("rr")
    issues = set()
    review = []          # 검수 중 피드백

    def reviewing(t):
        prev = [h for h in hist if h[0] <= t]
        if prev and _in_review(prev[-1][1], prev[-1][2]):
            return True
        if rr_now and rr_now <= t:
            return True
        return bool(first_result and first_result <= t and not prev)

    after = []
    for t, nm in fbs:
        if t in ended_fbs:
            issues.add(t)
            continue
        if accept_done and t > accept_done:
            after.append((t, nm))
            issues.add(t)
        elif reviewing(t):
            review.append((t, nm))
            issues.add(t)
    rounds = []
    commits = None
    clusters = {}        # 일이 더해진 때 → 회차
    for t, nm in review:
        ev = None
        prev = [h for h in hist if h[0] <= t]
        rr_at = prev[-1][2] if prev else None
        for h in hist:
            if h[0] <= t:
                continue
            if not _in_review(h[1], h[2]) or (h[2] and h[2] > (rr_at or t - 60)):      # 줄 없이 PR 로 검수 중이던 change 의 첫 줄도 새 요청
                ev = h[0]
                break
        if commits is None:
            commits = ctx.commits(c) or []
        cm = next((x for x in commits if x > t and (not accept_done or x <= accept_done)), None)
        if cm and (ev is None or cm < ev):
            ev = cm
        if ev is None or (accept_done and ev > accept_done):
            continue                # 답만 하고 끝남(일이 더해지지 않음) — 이슈이지만 재작업은 아님
        r = clusters.get(ev)
        if r is None:
            r = clusters[ev] = {"at": iso(t), "kind": "검수 중", "by": [], "ref": None, "_t": t}
            rounds.append(r)
        if nm not in r["by"]:
            r["by"].append(nm)
    # 피드백 없이 검수 요청을 거두고 구현 중으로 돌아간 것(단계 기록 — 그 검수 기간에 일을 부른 피드백이 있으면 이미 셈)
    start = None
    for i, (t, st, rr) in enumerate(hist):
        if _in_review(st, rr):
            if start is None:
                start = t
            continue
        if start is not None and st == "구현 중" and not (accept_done and t > accept_done):
            if not any(start - 1 <= r["_t"] <= t for r in rounds):
                rounds.append({"at": iso(t), "kind": "검수 중", "by": [], "ref": None, "_t": t})
        start = None
    for t, nm in after:
        rounds.append({"at": iso(t), "kind": "Accept 뒤", "by": [nm], "ref": None, "_t": t})
    rounds.sort(key=lambda r: r["_t"])
    for r in rounds:
        r.pop("_t", None)
        r["by"] = [x for x in r["by"] if x and x != UNKNOWN] or ([UNKNOWN] if r["by"] else [])
    return rounds, issues


# ---- ledger(people.json) -------------------------------------------------------------------------------

def ledger_file():
    return os.path.join(config.STATE_DIR, "people.json")


def load_ledger(path=None):
    try:
        with open(path or ledger_file(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict) or not isinstance(data.get("changes"), dict):
        data = {"version": 1, "changes": {}}
    return data


def update_ledger(ledger, entries, now):
    """이번 회차 항목으로 고쳐 쓰고(보이는 change), 보드에서 빠진 change 는 마지막 항목을 그대로 둔다(365일). → 바뀌었는지."""
    ch = ledger.setdefault("changes", {})
    stamp = iso(now)
    dirty = False
    for e in entries:
        old = ch.get(e["key"]) or {}
        new = dict(e, seenAt=stamp)
        if {k: v for k, v in old.items() if k != "seenAt"} != e or old.get("seenAt", "")[:10] != stamp[:10]:
            dirty = True
        ch[e["key"]] = new
    cutoff = now - LEDGER_KEEP_DAYS * 86400
    for key in list(ch):
        if (to_epoch(ch[key].get("seenAt")) or 0) < cutoff:
            del ch[key]
            dirty = True
    return dirty


def all_entries(ledger, names=None, follows=None):
    """ledger 의 모든 항목 + 이름 맞추기 + 후속 change 재작업 → 새 목록(원본은 그대로).
    (v1.15) 후속 change 는 proposal 「고치는 change」 줄 > 같은 이슈 장부(follows = issues.load_follows())로 정하고, 사슬이면 뿌리에 모은다 —
    항목에 followsKind · followsWhy · followsFrom · root · chain · issue · related 가 붙는다(issues.link)."""
    names = names or Names()
    out = {}
    for key, e in sorted((ledger or {}).get("changes", {}).items()):
        e = json.loads(json.dumps(e))
        e.pop("seenAt", None)
        e["requester"] = names(e.get("requester")) if e.get("requester") not in (None, UNKNOWN) else (e.get("requester") or UNKNOWN)
        for a in e.get("acts") or []:
            a["name"] = names(a["name"]) if a.get("name") not in (UNKNOWN, CHAT) else a.get("name")
        for a in (e.get("approvals") or []) + (e.get("rejects") or []):
            a["name"] = names(a["name"]) if a.get("name") not in (UNKNOWN, CHAT) else a.get("name")
        for r in e.get("rounds") or []:
            r["by"] = [names(x) if x not in (UNKNOWN, CHAT) else x for x in r.get("by") or []]
        out[key] = e
    issues.link(out, follows or {})
    return list(out.values())


# ---- 검수자 평가 --------------------------------------------------------------------------------------

def wilson_lower(k, n, z=WILSON_Z):
    """성공 k / 시도 n 의 윌슨 점수 구간 아래 끝(95% — z 1.96). n 이 0 이면 None. (옛 작업 보드 board.py 와 같은 셈)"""
    if not n or n <= 0:
        return None
    p = float(k) / n
    z2 = z * z
    centre = p + z2 / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return max(0.0, (centre - margin) / (1 + z2 / n))


def reviewer_stats(entries, now, names=None, window_days=WINDOW_DAYS):
    """역할별 검수자 평가 → [{name, role, approvals, escaped, caught, watching, held, catchRate, score, last, unknown}]
    (점수 높은 순 — 점수 없는 줄은 뒤, 「알 수 없음」은 맨 뒤). 옛 작업 보드 reviewer_stats 를 change 모델로:
      승인 A    역할마다 그 사람이 승인한 change 회차 수(같은 change · 같은 회차에 두 번이어도 한 번 — 가장 이른 때)
      놓침 E    그 승인 뒤 14일 안에 그 change 의 다음 재작업이 옴 — 그 재작업을 낸 사람이 그 사람이면 놓침 아님
      잡아냄 C  그 사람이 낸 이슈(검수 중 · Accept 뒤 피드백 · 후속 change 요청)로 실제 재작업 + spec · design 거절 뒤 고쳐짐
      지켜보는 중  승인한 지 14일이 안 됐고 아직 다음 재작업이 없는 승인(A 에 들어 있음)."""
    names = names or Names()
    win = window_days * 86400
    S = {}

    def row(name, role):
        k = (name, role)
        if k not in S:
            S[k] = {"name": name, "role": role, "approvals": 0, "escaped": 0, "caught": 0, "watching": 0, "last": None}
        return S[k]

    def touch(r, t):
        if t and (r["last"] is None or t > r["last"]):
            r["last"] = t

    for e in entries:
        rounds = [(to_epoch(r.get("at")), r) for r in issues.counted(e.get("rounds"))]   # (v1.15) 「→ 뿌리」 줄은 세지 않음
        rounds = sorted([x for x in rounds if x[0]], key=lambda x: x[0])
        firsts = {}
        for a in e.get("approvals") or []:
            t = to_epoch(a.get("at"))
            if t is None:
                continue
            k_round = sum(1 for rt, _ in rounds if rt <= t)
            k = (a.get("role"), a.get("name") or UNKNOWN, k_round)
            if k not in firsts or t < firsts[k]:
                firsts[k] = t
        for (role, name, k_round), t in sorted(firsts.items(), key=lambda x: (x[1], x[0][0], x[0][1])):
            r = row(name, role)
            r["approvals"] += 1
            touch(r, t)
            nxt = rounds[k_round] if k_round < len(rounds) else None
            if nxt and nxt[0] - t <= win:
                if name in (UNKNOWN,) or name not in (nxt[1].get("by") or []):
                    r["escaped"] += 1
            elif not nxt and now - t < win:
                r["watching"] += 1
        for rt, rd in rounds:
            for by in sorted(set(rd.get("by") or [])):
                if by in (UNKNOWN, NOBODY):
                    continue
                r = row(by, names.main_role(by))
                r["caught"] += 1
                touch(r, rt)
        for rj in e.get("rejects") or []:
            r = row(rj.get("name") or UNKNOWN, rj.get("role") or "PO")
            touch(r, to_epoch(rj.get("at")))
            if rj.get("caught"):
                r["caught"] += 1
    out = []
    for (name, role), r in S.items():
        unknown = name == UNKNOWN
        A, E, C = r["approvals"], r["escaped"], r["caught"]
        held = None if unknown or not A else float(A - E) / A
        catch = None if unknown or not (C + E) else float(C) / (C + E)
        score = None if unknown else wilson_lower(A - E, A)
        out.append({"name": name, "role": role, "approvals": A, "escaped": E, "caught": C, "watching": r["watching"],
                    "held": held, "catchRate": catch, "score": score, "last": iso(r["last"]) if r["last"] else None, "unknown": unknown})
    out.sort(key=lambda x: (x["unknown"], x["score"] is None, -(x["score"] or 0), -x["approvals"], x["name"],
                            ROLE_ROWS.index(x["role"]) if x["role"] in ROLE_ROWS else 9))
    return out


# ---- 시트 글 꼴 ----------------------------------------------------------------------------------------

STATS_HEADER = ["key", "저장소", "제목", "단계", "유형", "유형 출처", "요청자", "받은 곳", "만든 때", "처음 결과", "끝난 때",
                "재작업", "사람", "영상", "고치는 change", "같은 이슈"]          # (v1.15 뒤에 덧붙임) 같은 이슈
REVIEWER_HEADER = ["검수자", "역할", "승인", "놓침", "잡아냄", "지켜보는 중", "유지율", "잡아낸 비율", "점수(하한)", "마지막 검수"]
REVIEWER_HELP = [
    "읽는 법(역할마다 한 줄 — 한 사람이 여러 역할이면 줄을 나눔: PO = proposal 승인 · Accept, 비즈니스 = spec 승인, 아키텍트 = design 승인)",
    "· 승인: 그 역할로 승인한 change 회차 수입니다(같은 회차에 두 번 승인해도 한 번).",
    "· 놓침: 승인한 뒤 %d일 안에 같은 change 에 재작업이 생긴 수입니다. 누가 이슈를 냈든 셉니다. 자기가 낸 이슈로 다시 작업하면 놓침이 아니라 잡아냄입니다." % WINDOW_DAYS,
    "· 잡아냄: 그 사람이 낸 이슈(검수 중 · Accept 뒤 피드백, 후속 change 요청)로 실제 재작업이 생긴 수와, spec · design 을 거절한 뒤 고쳐진 수입니다.",
    "· 지켜보는 중: 승인한 지 %d일이 안 됐고 아직 재작업이 없는 승인입니다. 승인 수에 들어 있고, 놓침으로 바뀔 수 있습니다." % WINDOW_DAYS,
    "· 유지율 = (승인 − 놓침) ÷ 승인. 잡아낸 비율 = 잡아냄 ÷ (잡아냄 + 놓침).",
    "· 점수(하한) = 유지율의 윌슨 하한(95%)입니다. 승인이 적으면 낮게 나옵니다. 「알 수 없음」(검수자 이름 없이 끝난 병합)은 점수에서 뺍니다.",
    "· 예: 승인 10 · 놓침 2 → 유지율 80% · 점수 49%. 승인 2 · 놓침 0 → 유지율 100%이지만 점수 34%. 승인 10 · 놓침 0 → 점수 72%.",
]


def rounds_text(rounds):
    """「재작업」 칸: 회차마다 한 줄 `<시각> · <검수 중|Accept 뒤|후속 change> · <누가(「 / 」로)|기록 없음>[ · <후속 key>]`
    (v1.15) 후속 change 는 그 뒤에 `[ · <같은 문제 다시|같은 요청 다시>][ · 거쳐 <key>][ · → 뿌리 <key>][ · 까닭: <까닭>]` — 「→ 뿌리」 줄은
    사슬의 중간 change 에 보이기만 하는 줄이다(재작업 수에 넣지 않음 — 뿌리에서 셈)."""
    out = []
    for r in rounds or []:
        by = " / ".join(clean_name(x) for x in r.get("by") or [] if x) or NOBODY
        out.append(SEP.join([r.get("at") or "", r.get("kind") or "", by] + ([r["ref"]] if r.get("ref") else []) + issues.round_tail(r)))
    return "\n".join(out)


def acts_text(acts):
    """「사람」 칸: 일마다 한 줄 `<역할> · <이름> · <일> · <시각>` — 역할 = 등록 · PO · 비즈니스 · 아키텍트 · 피드백."""
    return "\n".join(SEP.join([a["role"], clean_name(a["name"]) or UNKNOWN, a["act"], a.get("at") or ""]) for a in acts or [])


def video_text(v):
    """「영상」 칸: `<N>편 · 이전 <M> · 요청 <없음|요청됨|만드는 중|못 만듦> · 마케팅 <안 정함|요청됨|만드는 중|홈페이지 반영됨|안 함|못 함> ·
    제작 파일 <지움|남김|모름>`."""
    v = v or {}
    return SEP.join(["%d편" % (v.get("now") or 0), "이전 %d" % (v.get("old") or 0), "요청 " + (v.get("req") or "없음"),
                     "마케팅 " + (v.get("marketing") or "안 정함"), "제작 파일 " + (v.get("files") or "모름")])


def stats_rows(entries):
    """「통계」 탭: change 마다 한 줄(보드에서 빠진 것도 365일) — 만든 때 늦은 것부터."""
    rows = []
    for e in sorted(entries, key=lambda e: (-(to_epoch(e.get("createdAt")) or 0), e["key"])):
        rows.append([e["key"], e.get("repo") or e.get("repoShort") or "", e.get("title") or "", e.get("stage") or "", e.get("type") or "",
                     e.get("typeFrom") or "", clean_name(e.get("requester")) or UNKNOWN, e.get("via") or "", e.get("createdAt") or "",
                     e.get("firstResultAt") or "", e.get("endedAt") or "", rounds_text(e.get("rounds")), acts_text(e.get("acts")),
                     video_text(e.get("video")), e.get("follows") or "", issues.issue_text(e)])
    return rows


def _rate(x):
    return "" if x is None else round(x, 4)


def reviewer_rows(stats):
    """「검수자 평가」 탭: 2행부터 한 줄씩, 빈 줄 하나 뒤 읽는 법(대시보드는 첫 빈 「검수자」에서 멈춤)."""
    rows = [[r["name"], r["role"], r["approvals"], r["escaped"], r["caught"], r["watching"], _rate(r["held"]), _rate(r["catchRate"]),
             _rate(r["score"]), r["last"] or ""] for r in stats]
    return rows + [[""] * len(REVIEWER_HEADER)] + [[line] + [""] * (len(REVIEWER_HEADER) - 1) for line in REVIEWER_HELP]


def summary(entries, reviewers):
    """사람이 읽는 요약(collect.py stats) — 유형별 · 재작업률 · 역할별 검수자 평가 · 영상."""
    lines = []
    by_type = {}
    for e in entries:
        t = e.get("type") or "유형 없음"
        g = by_type.setdefault(t, {"n": 0, "rw": 0, "res": 0, "rwres": 0, "v": 0, "mk": 0, "del": 0, "nov": 0, "fail": 0, "old": 0})
        g["n"] += 1
        g["rw"] += len(issues.counted(e.get("rounds"))) > 0
        v = e.get("video") or {}
        g["v"] += (v.get("now") or 0) > 0
        g["nov"] += not (v.get("now") or 0)
        g["old"] += v.get("old") or 0
        g["fail"] += v.get("req") == "못 만듦"
        g["mk"] += v.get("marketing") in ("요청됨", "만드는 중", "홈페이지 반영됨", "못 함")
        g["del"] += v.get("files") == "지움"
    # (v1.15) 재작업률은 이슈(뿌리) 단위 — 같은 이슈로 뒤에 온 change 는 분모에서 빼고 뿌리 하나로 센다
    us = issues.units(entries)
    for u in us:
        g = by_type.setdefault(u["type"] or "유형 없음", {"n": 0, "rw": 0, "res": 0, "rwres": 0, "v": 0, "mk": 0, "del": 0, "nov": 0, "fail": 0, "old": 0})
        if u["resultAt"]:
            g["res"] += 1
            g["rwres"] += u["reworked"]
    order = TYPES + ["유형 없음"]
    lines.append("유형별(건수 · 재작업 있는 건 · 재작업률 = 재작업 1번 이상인 이슈 ÷ 결과가 나온 이슈 — 같은 이슈는 뿌리 하나로)")
    for t in sorted(by_type, key=lambda x: (-by_type[x]["n"], order.index(x) if x in order else 99)):
        g = by_type[t]
        rate = ("%d%%" % round(100.0 * g["rwres"] / g["res"])) if g["res"] else "—"
        lines.append("  %-8s %3d건 · 재작업 %d · 재작업률 %s(결과 %d건 중 %d)" % (t, g["n"], g["rw"], rate, g["res"], g["rwres"]))
    res = [u for u in us if u["resultAt"]]
    tot_rw = sum(1 for u in res if u["reworked"])
    members = sum(1 for e in entries if issues.is_member(e))
    lines.append("전체 재작업률 %s(결과가 나온 이슈 %d건 중 %d) · 재작업 회차 %d · 같은 이슈로 다시 온 change %d" % (
        ("%d%%" % round(100.0 * tot_rw / len(res))) if res else "—", len(res), tot_rw,
        sum(len(issues.counted(e.get("rounds"))) for e in entries), members))
    hard = issues.hard_issues(entries)
    if any(e.get("issue") for e in entries):
        lines.append("같은 이슈 묶음(뿌리 · 뒤에 온 change · 묶음 재작업 · 난제)")
        for e in sorted([x for x in entries if x.get("issue")], key=lambda x: -(x["issue"].get("rework") or 0)):
            i = e["issue"]
            lines.append("  %s %s — 뒤에 온 %d(%s) · 재작업 %d%s" % (
                e["key"], issues.one_line(e.get("title"), 40), len(i["members"]), ", ".join(i["members"]), i["rework"],
                (" · 난제: " + " / ".join(i["hard"])) if i.get("hard") else ""))
        lines.append("  난제 %d개" % len(hard))
    lines.append("검수자 평가(역할별)")
    pct = lambda x: "—" if x is None else "%d%%" % round(x * 100)   # noqa: E731
    for r in reviewers:
        lines.append("  %-10s %-5s 승인 %d · 놓침 %d · 잡아냄 %d · 지켜보는 중 %d · 유지율 %s · 잡아낸 비율 %s · 점수 %s · 마지막 %s" % (
            r["name"], r["role"], r["approvals"], r["escaped"], r["caught"], r["watching"], pct(r["held"]), pct(r["catchRate"]),
            pct(r["score"]), (r["last"] or "—")[:16]))
    lines.append("영상(유형별 — 영상 있음 · 영상 없음 · 이전 판 · 못 만듦 · 마케팅 함 · 제작 파일 지움)")
    for t in sorted(by_type, key=lambda x: (-by_type[x]["n"], order.index(x) if x in order else 99)):
        g = by_type[t]
        lines.append("  %-8s 영상 있음 %d · 없음 %d · 이전 판 %d편 · 못 만듦 %d · 마케팅 함 %d · 제작 파일 지움 %d" % (
            t, g["v"], g["nov"], g["old"], g["fail"], g["mk"], g["del"]))
    return "\n".join(lines)
