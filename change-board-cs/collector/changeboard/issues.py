"""(v1.15) 같은 이슈 — 들어온 요청이 결국 예전 change 와 같은 문제인지, 지난 change 들이 어떤 이슈 묶음으로 나뉘는지.

「같은 이슈인지」는 모델이 판단한다(tools/same-issue.py — 헤드리스 Claude). 여기서는 판단 결과를 담는 장부와, 그 장부로 셈하는 일만 한다.
낱말 · 정규식 · 유사도 문턱으로 같은 이슈를 정하지 않는다 — 읽는 것은 모두 기계 꼴(약속한 줄 · 장부 · 날짜 · 단계)이다.

- 장부 `<STATE_DIR>/follows.json` = `{key: {follows, kind, why, by, at, source}}` — source 「judge」(same-issue.py --scan --apply) ·
  「orchestrator」(tools/set-follows.py · new-change.sh 뒤) · 「scout」(조사 채택이 만든 change). 잠금 follows.lock · 임시 파일 뒤 바꿔 넣음(0600).
- 정하는 차례: proposal 「## 요청」의 `- 고치는 change: <key>` 줄 > 장부. kind · 까닭은 proposal 의 `- 같은 이슈: <같은 문제 다시|같은 요청 다시> · <까닭>`
  줄 > (같은 key 를 가리키는) 장부 > 없음(v1.13 의 「후속 change」 그대로 — 재작업으로 셈).
- kind: same-problem(같은 증상 · 결함이 다시) · same-request(같은 것을 다시 요청) → 재작업. related(같은 영역의 새 요구) → 기록만.
- 사슬 A ← B ← C(C 가 B 를, B 가 A 를 고침)면 뿌리 A 에 B · C 의 재작업(후속 change)을 붙이고, C 의 직접 부모 B 의 재작업 줄에도
  「→ 뿌리 A」로 보이기만 한다(세지 않음). 사슬이 돌면 가장 먼저 만든 change 의 고치는 줄을 끊어 뿌리로 둔다.
- 이슈 묶음 = 뿌리 + 같은 이슈로 뒤에 온 change(1개 이상). 묶음 재작업 = 묶음 안 모든 change 의 재작업 회차(뿌리의 후속 change 포함).
- 해결되지 않은 난제 = 묶음 가운데 (a) 끝나지 않은 change 가 있거나 (b) 끝난 change 뒤 30일 안에 같은 이슈가 다시 왔거나
  (c) 묶음 재작업이 2회 이상인 것. 조사 에이전트가 그날의 Gemini Deep Research 를 난제에 먼저 쓴다(tools/scout/run.py).
"""
import contextlib
import fcntl
import glob
import json
import os
import re
import subprocess
import tempfile

from . import config, textutil
from .core import iso, to_epoch

KINDS = ("same-problem", "same-request", "related")
REWORK_KINDS = ("same-problem", "same-request")
KIND_KO = {"same-problem": "같은 문제 다시", "same-request": "같은 요청 다시", "related": "관련"}
KO_KIND = {v: k for k, v in KIND_KO.items()}
SOURCES = ("judge", "orchestrator", "scout")
FOLLOW_ROUND = "후속 change"
UNKNOWN = "알 수 없음"
DONE_STAGES = ("종료", "스펙 반영 대기", "버림")
HARD_RECUR_DAYS = 30
HARD_REWORK = 2
HARD_OPEN = "끝나지 않은 change 있음"
HARD_RECUR = "끝난 뒤 %d일 안에 다시 옴" % HARD_RECUR_DAYS
HARD_MANY = "묶음 재작업 %d회"
WHY_MAX = 200
SEP = " · "
KEY_RE = re.compile(r"^[A-Za-z0-9._-]+/[a-z0-9][a-z0-9-]*$")
ROOT_MARK = "→ 뿌리 "
VIA_MARK = "거쳐 "
WHY_MARK = "까닭: "


def one_line(text, limit=WHY_MAX):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


def kind_of(v):
    """kind 낱말 또는 한국어 글(같은 문제 다시 …) → 약속 낱말, 모르면 None."""
    s = " ".join(str(v or "").split())
    if s in KINDS:
        return s
    return KO_KIND.get(s)


def counted(rounds):
    """세는 재작업 회차 — 사슬의 「→ 뿌리」 줄(보이기만)은 뺀다."""
    return [r for r in rounds or [] if isinstance(r, dict) and not r.get("root")]


# ---- 장부 follows.json ------------------------------------------------------------------------------

def follows_file():
    return os.path.join(config.STATE_DIR, "follows.json")


def lock_file():
    return os.path.join(config.STATE_DIR, "follows.lock")


def _clean(key, v):
    """장부 한 줄 → 다듬은 줄, 꼴이 틀리면 None."""
    if not isinstance(key, str) or not KEY_RE.match(key) or not isinstance(v, dict):
        return None
    tgt = str(v.get("follows") or "").strip()
    kind = kind_of(v.get("kind"))
    if not KEY_RE.match(tgt) or tgt == key or not kind:
        return None
    out = {"follows": tgt, "kind": kind, "why": one_line(textutil.mask(str(v.get("why") or ""))), "by": one_line(v.get("by"), 40) or None,
           "at": str(v.get("at") or "") or None, "source": v.get("source") if v.get("source") in SOURCES else "orchestrator"}
    try:
        c = v.get("confidence")
        out["confidence"] = None if c is None else round(max(0.0, min(1.0, float(c))), 3)
    except (TypeError, ValueError):
        out["confidence"] = None
    return out


def load_follows(path=None, log=None):
    """follows.json → {key: 줄}. 없으면 {}. 깨졌으면 로그를 남기고 {}(수집은 그대로 돈다) · 꼴이 틀린 줄은 건너뛴다."""
    p = path or follows_file()
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        if log:
            log("같은 이슈 장부 읽기 실패(무시함): %s" % (str(e)[:200]))
        return {}
    if not isinstance(data, dict):
        if log:
            log("같은 이슈 장부 꼴이 틀림(무시함): 맨 위가 객체가 아님")
        return {}
    out, bad = {}, 0
    for k, v in data.items():
        c = _clean(k, v)
        if c:
            out[k] = c
        else:
            bad += 1
    if bad and log:
        log("같은 이슈 장부: 꼴이 틀린 줄 %d개를 건너뜀" % bad)
    return out


@contextlib.contextmanager
def locked():
    os.makedirs(config.STATE_DIR, exist_ok=True)
    with open(lock_file(), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


class BrokenLedger(Exception):
    pass


def _read_raw(p):
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise BrokenLedger("follows.json 을 읽지 못함 — 손으로 고치거나 옮긴 뒤 다시(%s)" % (str(e)[:120]))
    if not isinstance(data, dict):
        raise BrokenLedger("follows.json 맨 위가 객체가 아님 — 손으로 고치거나 옮긴 뒤 다시")
    return data


def update(fn, path=None):
    """잠금을 잡고 장부를 읽어 fn(data) 로 고친 뒤 임시 파일에 써서 바꿔 넣는다 → fn 의 돌려준 값. 깨진 장부는 덮어쓰지 않는다(BrokenLedger)."""
    p = path or follows_file()
    with locked():
        data = _read_raw(p)
        res = fn(data)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".follows.json.", dir=os.path.dirname(p))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({k: data[k] for k in sorted(data)}, f, ensure_ascii=False, indent=1)
                f.write("\n")
            os.chmod(tmp, 0o600)
            os.replace(tmp, p)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise
        return res


def entry(follows, kind, why, by, at, source, confidence=None):
    e = {"follows": follows, "kind": kind, "why": one_line(textutil.mask(why or "")), "by": by, "at": at, "source": source}
    if confidence is not None:
        e["confidence"] = round(float(confidence), 3)
    return e


def would_cycle(key, target, parent_of):
    """key 가 target 을 고친다고 적으면 사슬이 도는지 — parent_of(k) → 그 change 가 고치는 key(없으면 None)."""
    seen, k = set(), target
    while k and k not in seen:
        if k == key:
            return True
        seen.add(k)
        k = parent_of(k)
    return False


# ---- 사슬 → 뿌리 · 재작업 줄 · 묶음 · 난제 ---------------------------------------------------------------------

def _created(e):
    return to_epoch((e or {}).get("createdAt")) or 0


def resolve_follows(e, ledger_line):
    """통계 항목 하나의 고치는 change · kind · 까닭 · 출처를 정한다(proposal 줄 > 장부)."""
    p, kind, why, src = e.get("follows"), kind_of(e.get("followsKind")), e.get("followsWhy"), None
    led = ledger_line
    if p:
        src = "proposal"
        # 같은 key 를 가리키는 장부 줄이 kind · 까닭을 채운다. 다만 「관련」(재작업에서 뺌)은 오케스트레이터가 단 줄만 —
        # proposal 의 고치는 change 줄을 모델 판정(judge)이 뒤집지 않게(archive 된 change 의 잘못 단 줄은 사람이 set-follows 로 뺀다)
        if led and led.get("follows") == p and (led.get("kind") != "related" or led.get("source") == "orchestrator"):
            kind = kind or led.get("kind")
            why = why or led.get("why")
    elif led:
        p, kind, why, src = led.get("follows"), led.get("kind"), led.get("why"), led.get("source") or "orchestrator"
    e["follows"] = p or None
    e["followsKind"] = kind or None
    e["followsWhy"] = one_line(why) or None
    e["followsFrom"] = src if p else None


def _break_cycles(parent, entries):
    """고치는 줄이 돌면(A → B → A) 그 고리에서 가장 먼저 만든 change 의 줄을 끊는다 → 끊은 key 들."""
    cut = []
    for start in sorted(parent):
        path, k = [], start
        while k in parent and k not in path:
            path.append(k)
            k = parent[k]
        if k in path:                          # 고리
            ring = path[path.index(k):]
            first = min(ring, key=lambda x: (_created(entries.get(x)), x))
            parent.pop(first, None)
            cut.append(first)
    return cut


def link(entries, ledger=None, now=None):
    """entries = {key: 통계 항목}(이름 맞추기를 마친 것 — 고쳐 씀), ledger = load_follows().
    각 항목에 follows · followsKind · followsWhy · followsFrom · (뒤에 온 change) root · chain · (뿌리) issue · (관련) related 를 붙이고,
    재작업 줄(rounds)에 후속 change 회차를 더한다(뿌리) · 「→ 뿌리」 줄을 더한다(직접 부모가 뿌리가 아닐 때)."""
    ledger = ledger or {}
    for key, e in entries.items():
        for k in ("root", "chain", "issue", "related", "followsNote"):
            e.pop(k, None)
        resolve_follows(e, ledger.get(key))
    parent = {}
    for key, e in sorted(entries.items()):
        p = e.get("follows")
        if not p or p == key:
            continue
        if e.get("followsKind") == "related":
            e["related"] = {"key": p, "why": e.get("followsWhy"), "from": e.get("followsFrom")}
            continue
        if p in entries:
            parent[key] = p
    for k in _break_cycles(parent, entries):
        entries[k]["followsNote"] = "사슬이 돌아 끊음(이 change 를 뿌리로 둠)"
    members = {}
    for key in sorted(parent):
        chain, k = [], key
        while k in parent:
            k = parent[k]
            chain.append(k)
        entries[key]["root"] = k
        entries[key]["chain"] = chain
        members.setdefault(k, []).append(key)
    for r, ms in members.items():
        ms.sort(key=lambda m: (_created(entries[m]), m))
        for m in ms:
            x, p = entries[m], parent[m]
            base = {"at": x.get("createdAt"), "kind": FOLLOW_ROUND, "by": [x.get("requester") or UNKNOWN], "ref": m}
            if x.get("followsKind"):
                base["same"] = x["followsKind"]
            if x.get("followsWhy"):
                base["why"] = x["followsWhy"]
            entries[r].setdefault("rounds", []).append(dict(base, via=p) if p != r else dict(base))
            if p != r:
                entries[p].setdefault("rounds", []).append(dict(base, root=r))
    for e in entries.values():
        e["rounds"] = sorted(e.get("rounds") or [], key=lambda r: to_epoch(r.get("at")) or 0)
    for r, ms in members.items():
        entries[r]["issue"] = issue_summary(r, ms, entries)
    return members


def issue_summary(root, members, entries):
    """뿌리 하나의 이슈 묶음 → {"members", "rework", "kinds", "open", "recur", "hard", "lastAt"}."""
    allk = [root] + list(members)
    rework = sum(len(counted(entries[k].get("rounds"))) for k in allk)
    kinds = {}
    for m in members:
        kd = entries[m].get("followsKind") or ""
        kinds[kd] = kinds.get(kd, 0) + 1
    open_ = [k for k in allk if entries[k].get("stage") not in DONE_STAGES]
    ends = [(to_epoch(entries[k].get("endedAt")), k) for k in allk if entries[k].get("stage") == "종료" and to_epoch(entries[k].get("endedAt"))]
    recur = []
    for m in members:
        t = _created(entries[m])
        if any(k != m and e_t < t <= e_t + HARD_RECUR_DAYS * 86400 for e_t, k in ends):
            recur.append(m)
    hard = []
    if open_:
        hard.append(HARD_OPEN)
    if recur:
        hard.append(HARD_RECUR)
    if rework >= HARD_REWORK:
        hard.append(HARD_MANY % rework)
    times = [_created(entries[k]) for k in allk] + [to_epoch(r.get("at")) or 0 for k in allk for r in entries[k].get("rounds") or []]
    last = max([t for t in times if t] or [0])
    return {"members": list(members), "rework": rework, "kinds": kinds, "open": open_, "recur": recur, "hard": hard,
            "lastAt": iso(last) if last else None}


def is_member(e):
    return bool(e.get("root")) and e.get("root") != e.get("key")


def units(entries):
    """재작업률을 세는 단위(이슈) — 뒤에 온 change 는 빼고 뿌리 하나로 센다. → [{"key", "type", "resultAt", "reworked", "rework"}]
    resultAt = 묶음 안에서 결과가 처음 나온 때(뿌리 · 뒤에 온 change 가운데 가장 이른 firstResultAt), reworked = 뿌리의 재작업(후속 change
    포함 — 묶음이 있으면 늘 1 이상) 1번 이상, rework = 묶음 재작업(뿌리면 issue.rework, 혼자면 제 회차 수)."""
    by = {e.get("key"): e for e in entries}
    out = []
    for e in entries:
        if is_member(e):
            continue
        ks = [e.get("key")] + list((e.get("issue") or {}).get("members") or [])
        res = [to_epoch((by.get(k) or {}).get("firstResultAt")) for k in ks]
        res = [t for t in res if t]
        n = len(counted(e.get("rounds")))
        out.append({"key": e.get("key"), "type": e.get("type"), "resultAt": min(res) if res else None, "reworked": n > 0,
                    "rework": (e.get("issue") or {}).get("rework", n)})
    return out


def issue_text(e):
    """「통계」 「같은 이슈」 칸 — 뒤에 온 change: `<뿌리 key> · <같은 문제 다시|같은 요청 다시|후속 change>[ · 거쳐 <부모 key>][ · 까닭: <까닭>]`,
    뿌리: `뿌리 · 뒤에 온 change <N> · 묶음 재작업 <M>[ · 난제: <까닭>[ / <까닭>…]]`, 관련만: `관련 · <key>[ · 까닭: <까닭>]`, 그 밖 빈칸.
    까닭은 늘 맨 뒤라 ` · ` 가 들어 있어도 된다."""
    if is_member(e):
        parts = [e["root"], KIND_KO.get(e.get("followsKind")) or FOLLOW_ROUND]
        chain = e.get("chain") or []
        if len(chain) > 1:
            parts.append(VIA_MARK + chain[0])
        if e.get("followsWhy"):
            parts.append(WHY_MARK + e["followsWhy"])
        return SEP.join(parts)
    i = e.get("issue")
    if i:
        parts = ["뿌리", "뒤에 온 change %d" % len(i.get("members") or []), "묶음 재작업 %d" % (i.get("rework") or 0)]
        if i.get("hard"):
            parts.append("난제: " + " / ".join(i["hard"]))
        return SEP.join(parts)
    rl = e.get("related")
    if rl:
        return SEP.join(["관련", rl["key"]] + ([WHY_MARK + rl["why"]] if rl.get("why") else []))
    return ""


def round_tail(r):
    """재작업 줄 끝(후속 change) — `[ · <같은 문제 다시|같은 요청 다시>][ · 거쳐 <key>][ · → 뿌리 <key>][ · 까닭: <까닭>]`."""
    out = []
    if r.get("same") in KIND_KO:
        out.append(KIND_KO[r["same"]])
    if r.get("via"):
        out.append(VIA_MARK + r["via"])
    if r.get("root"):
        out.append(ROOT_MARK + r["root"])
    if r.get("why"):
        out.append(WHY_MARK + one_line(r["why"]))
    return out


def hard_issues(entries):
    """난제 묶음(뿌리 항목들) — 묶음 재작업 많은 것 · 최근 것 먼저."""
    out = [e for e in entries if (e.get("issue") or {}).get("hard")]
    out.sort(key=lambda e: (-(e["issue"].get("rework") or 0), -(to_epoch(e["issue"].get("lastAt")) or 0), e.get("key") or ""))
    return out


# ---- 요청 글 · 피드백 글 읽기(판정 후보 · 난제 질문) ------------------------------------------------------------
# 어디서 읽나: ① 스냅숏 change 의 `request`(수집기가 proposal 「## 요청」에서 읽은 것 · 가림) ② 작업 트리 · 등록 저장소 주 체크아웃의
# `openspec/changes/<이름>/` · archive 폴더(`archivePath` · `archive/<날짜>-<이름>`) ③ 기본 가지 git 객체(주 체크아웃이 뒤처진 때)
# ④ 버린 change 흔적(dropped.json 문서 행). 「## 요청」이 없는 옛 proposal 은 「## Why」, 그것도 없으면 앞부분.

MACHINE_LINES = ("- 받은 때:", "- 유형:", "- 고치는 change:", "- 같은 이슈:", "- 계획 검토:", "- 첨부:", "- 첨부 폴더:")


def request_excerpt(text, limit=400):
    """「## 요청」 글 → 사람 말만(인용 표시 `> ` 를 떼고, 도구가 쓴 기계 줄은 뺌), 빈칸을 줄여 앞 limit 자."""
    out = []
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith(MACHINE_LINES):
            continue
        if s.startswith(">"):
            s = s[1:].strip()
        if s:
            out.append(s)
    return one_line(textutil.mask(" ".join(out)), limit)


def proposal_excerpt(proposal, limit=400):
    """proposal → 요청 앞부분(「## 요청」 > 「## Why」 > 앞부분)."""
    if not proposal:
        return ""
    body = textutil.section(proposal, "요청")
    if body:
        ex = request_excerpt(body, limit)
        if ex:
            return ex
    body = textutil.section(proposal, "Why")
    if body:
        return one_line(textutil.mask(re.sub(r"[#*`>]", "", body)), limit)
    lines = [x for x in proposal.splitlines() if x.strip() and not x.startswith("#")]
    return one_line(textutil.mask(re.sub(r"[*`>]", "", " ".join(lines))), limit)


def feedback_lines(record):
    """record.md 「## 피드백」의 수집기 줄 `- <ISO 시각> — <글>` → [(시각, 글)…](코드 울타리 밖)."""
    out, inside, fence = [], False, False
    rx = re.compile(r"^- (\d{4}-\d{2}-\d{2}T[\d:+\-]+) — (.*)$")
    for line in (record or "").splitlines():
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if s.startswith("#"):
            inside = s == textutil.FEEDBACK_HEAD
            continue
        if inside:
            m = rx.match(s)
            if m:
                out.append((m.group(1), m.group(2)))
    return out


class Docs:
    """change 의 proposal · record 글을 찾아 읽는다(읽기만 — git 은 ls-tree · cat-file 만)."""

    def __init__(self, repos=None, snapshot=None, dropped=None, bases=None, git_timeout=20):
        self.repos = {r["short"]: r for r in (repos or [])}
        self.snap = {c.get("key"): c for c in ((snapshot or {}).get("changes") or []) if isinstance(c, dict)}
        self.dropped = (dropped or {}).get("items") if isinstance((dropped or {}).get("items"), dict) else {}
        self.bases = bases or {}
        self.timeout = git_timeout
        self._cache = {}

    def _git(self, args, cwd):
        try:
            r = subprocess.run(["git"] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=self.timeout)
            return r.stdout if r.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            return ""

    def _dirs(self, key):
        """그 change 폴더가 있을 만한 곳(먼저 볼 것부터) — (작업 트리 · 주 체크아웃의 openspec/changes/<이름> · archive 폴더)."""
        c = self.snap.get(key) or {}
        short, name = key.split("/", 1)
        out = []
        wt = (c.get("where") or {}).get("worktree")
        if wt:
            out.append(os.path.join(wt, "openspec", "changes", name))
        for rp in (self.repos.get(short) or {}).get("paths") or []:
            if c.get("archivePath"):
                out.append(os.path.join(rp, c["archivePath"]))
            out.append(os.path.join(rp, "openspec", "changes", name))
            out += sorted(glob.glob(os.path.join(rp, "openspec", "changes", "archive", "*-" + name)), reverse=True)
        return out

    def _from_git(self, key, fn):
        short, name = key.split("/", 1)
        for rp in (self.repos.get(short) or {}).get("paths") or []:
            if not os.path.isdir(rp):
                continue
            ref = (self.bases.get(rp) or [None, None])[1] or "HEAD"
            for d in ("openspec/changes/" + name, ):
                out = self._git(["cat-file", "-p", "%s:%s/%s" % (ref, d, fn)], rp)
                if out:
                    return out
            listing = self._git(["ls-tree", "--name-only", ref, "openspec/changes/archive/"], rp)
            hits = sorted([p for p in listing.splitlines() if p.rstrip("/").endswith("-" + name)], reverse=True)
            for h in hits:
                out = self._git(["cat-file", "-p", "%s:%s/%s" % (ref, h.rstrip("/"), fn)], rp)
                if out:
                    return out
        return ""

    def read(self, key, fn):
        """key 의 문서 파일(proposal.md · record.md) 글 — 못 찾으면 빈 글."""
        ck = (key, fn)
        if ck in self._cache:
            return self._cache[ck]
        text = ""
        if "/" in key:
            for d in self._dirs(key):
                p = os.path.join(d, fn)
                if os.path.isfile(p):
                    try:
                        with open(p, encoding="utf-8", errors="replace") as f:
                            text = f.read(400000)
                    except OSError:
                        text = ""
                    if text:
                        break
            if not text:
                text = self._from_git(key, fn)
            if not text:
                doc = fn.rsplit(".", 1)[0]
                for row in ((self.dropped.get(key) or {}).get("docs") or []):
                    if isinstance(row, list) and len(row) >= 3 and row[1] == doc:
                        text = str(row[2] or "")
                        break
        self._cache[ck] = text
        return text

    def request(self, key, limit=400):
        """요청 앞부분(스냅숏 request > proposal 파일)."""
        c = self.snap.get(key) or {}
        if c.get("request"):
            ex = request_excerpt(c["request"], limit)
            if ex:
                return ex
        return proposal_excerpt(self.read(key, "proposal.md"), limit)

    def section(self, key, heading, limit=400):
        body = textutil.section(self.read(key, "proposal.md"), heading)
        return one_line(textutil.mask(re.sub(r"[#*`>]", "", body or "")), limit)

    def feedback(self, key, inbox=None, limit=6):
        """피드백 글(받은 사건 inbox 줄 · record.md 「## 피드백」 — 같은 때는 하나) → [(시각, 한 줄)…] 오래된 것부터."""
        out = []
        for d in inbox or []:
            if isinstance(d, dict) and d.get("kind") == "feedback" and d.get("key") == key and d.get("text"):
                out.append((str(d.get("at") or ""), one_line(textutil.mask(str(d["text"])), 240)))
        for at, text in feedback_lines(self.read(key, "record.md")):
            if not any(abs((to_epoch(at) or 0) - (to_epoch(a) or 0)) < 120 for a, _ in out):
                out.append((at, one_line(textutil.mask(text), 240)))
        out.sort(key=lambda x: to_epoch(x[0]) or 0)
        return out[-limit:]


def load_docs(repos=None):
    """수집기 상태 폴더의 스냅숏 · 버린 change 흔적 · 캐시의 기본 가지 sha 로 Docs 를 만든다(읽기만)."""
    def rd(p):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    if repos is None:
        try:
            repos = config.load_repos()
        except (OSError, ValueError, KeyError):
            repos = []
    snap = rd(config.SNAPSHOT_FILE)
    cache = rd(config.CACHE_FILE)
    return Docs(repos, snap, rd(os.path.join(config.STATE_DIR, "dropped.json")), (cache or {}).get("bases") or {}), snap
