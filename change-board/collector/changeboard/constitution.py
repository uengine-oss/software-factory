"""(v1.35) 컨스티튜션 — 저장소마다 모든 변경이 지키는 원칙 한 파일을 읽는다(읽기만 — 고치는 일은 그 저장소의 change 로).

어느 파일을 쓰나(먼저 있는 것 하나):
  1. 그 저장소 기본 가지의 openspec/constitution.md
  2. 작업 트리의 openspec/constitution.md(아직 기본 가지에 없을 때 — 처음 넣는 change 자신)
  3. 이 보드의 constitutions/<약칭>.md — 저장소에 넣기 전의 초안
「바탕」 줄이 있으면 그 저장소의 원칙을 앞에 이어받는다. 「확정한 날」이 날짜가 아니면 초안이다 — 초안은 알리기만 하고 검수 요청을 막지 않는다.
읽는 꼴: 머리의 `- **이름**: 값` 줄 · `### P1. 이름` 과 그 아래 규칙 · 까닭 · 확인 · 출처 · 「## 고친 이력」 표.
"""
import json
import os
import re

from . import config, gitlocal, textutil

FILE = "openspec/constitution.md"
DRAFTS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "constitutions")
TAB = "컨스티튜션"
HEADER = ["저장소", "상태", "버전", "확정한 날", "고친 날", "바탕", "둔 곳", "소개", "원칙", "고친 이력", "꼴 문제"]
ST_DRAFT, ST_CONFIRMED, ST_NONE, ST_BROKEN = "초안", "확정", "없음", "읽지 못함"
FIELDS = (("rule", "규칙"), ("why", "까닭"), ("check", "확인"), ("source", "출처"))
MIN_OWN, MAX_ALL = 3, 14          # 한 파일의 원칙 수(바탕이 있으면 이어받은 것까지 MAX_ALL)
_META = re.compile(r"^- \*\*(.+?)\*\*:\s*(.*)$")
_HEAD = re.compile(r"^### ([A-Z]\d+)\.\s+(.+?)\s*$")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_VERSION = re.compile(r"\d+\.\d+\.\d+")


def parse(text):
    """컨스티튜션 글 → {title, intro, version, confirmed, edited, base, principles, history, problems}."""
    out = {"title": "", "intro": "", "version": "", "confirmed": "", "edited": "", "base": "", "principles": [], "history": [], "problems": []}
    part, cur, intro = "head", None, []
    for line in (text or "").splitlines():
        s = line.strip()
        if line.startswith("# ") and not out["title"]:
            out["title"] = s[2:].strip()
            continue
        if line.startswith("## "):
            part, cur = {"원칙": "principles", "고친 이력": "history"}.get(s[3:].strip(), "other"), None
            continue
        m = _META.match(s)
        if part == "head":
            if not m:
                intro.append(s)
                continue
            name, val = m.groups()
            found = {"버전": _VERSION, "확정한 날": _DATE, "고친 날": _DATE}.get(name)
            got = found.search(val) if found else None
            if name == "바탕":
                out["base"] = val.strip()
            elif found:
                out[{"버전": "version", "확정한 날": "confirmed", "고친 날": "edited"}[name]] = got.group(0) if got else ""
        elif part == "principles":
            h = _HEAD.match(line)
            if h:
                cur = {"id": h.group(1), "name": h.group(2), "rule": "", "why": "", "check": "", "source": ""}
                out["principles"].append(cur)
            elif m and cur is not None:
                key = next((k for k, ko in FIELDS if ko == m.group(1)), None)
                if key:
                    cur[key] = m.group(2).strip()
        elif part == "history" and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) == 4 and _VERSION.fullmatch(cells[0]):
                out["history"].append(dict(zip(("version", "date", "what", "why"), cells)))
    out["intro"] = " ".join(x for x in intro if x)
    out["problems"] = problems(out)
    return out


def problems(c):
    bad = []
    if not c["version"]:
        bad.append("「버전」 줄이 없음(1.2.3 꼴)")
    if not c["edited"]:
        bad.append("「고친 날」 줄이 없음")
    ids = [p["id"] for p in c["principles"]]
    bad += ["번호가 겹침: %s" % i for i in sorted({i for i in ids if ids.count(i) > 1})]
    for p in c["principles"]:
        lack = [ko for k, ko in FIELDS if not p[k]]
        if lack:
            bad.append("%s 에 %s 이(가) 없음" % (p["id"], " · ".join(lack)))
    n = len(ids)
    if n < MIN_OWN:
        bad.append("원칙이 %d개 — %d개 이상이어야 함" % (n, MIN_OWN))
    elif n > MAX_ALL:
        bad.append("원칙이 %d개 — 읽히지 않는다. %d개까지" % (n, MAX_ALL))
    if c["version"] and c["history"] and c["history"][0]["version"] != c["version"]:
        bad.append("고친 이력 맨 윗줄(%s)이 버전(%s)과 다름" % (c["history"][0]["version"], c["version"]))
    elif not c["history"]:
        bad.append("「고친 이력」 표가 비었음")
    return bad


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def text_of(repo, worktree=None, drafts=None):
    """저장소(repos.json 항목) → (글, 둔 곳). 어디에도 없으면 (None, ""). 메일 · 전화 · 비밀값은 가린다."""
    for p in [os.path.expanduser(x) for x in repo.get("paths") or []]:
        if not os.path.isdir(p):
            continue
        ref = gitlocal.base_ref(p, bool(repo.get("repo")))[0] or "HEAD"
        if gitlocal.git(["ls-tree", "--name-only", ref, "--", FILE], p).strip():       # 없는 것과 읽지 못한 것은 다르다 — 못 읽으면 GitError 를 그대로 낸다
            return textutil.mask(gitlocal.git(["show", "%s:%s" % (ref, FILE)], p)), "저장소"
    t = _read(os.path.join(worktree, FILE)) if worktree else None
    if t:
        return textutil.mask(t), "작업 트리"
    t = _read(os.path.join(drafts or DRAFTS, repo["short"] + ".md"))
    return (textutil.mask(t), "보드 초안") if t else (None, "")


def load(short, repos, worktree=None, drafts=None):
    """→ parse 한 것 + {repo, where, state, own, principles(바탕 것 포함 — 저마다 from · confirmed)} · 없으면 None."""
    by = {r["short"]: r for r in repos}
    repo = by.get(short) or {"short": short, "paths": []}
    text, where = text_of(repo, worktree, drafts)
    if not text:
        return None
    c = parse(text)
    c.update(repo=short, where=where, state=ST_CONFIRMED if c["confirmed"] else ST_DRAFT)
    own = [dict(p, **{"from": short, "confirmed": bool(c["confirmed"])}) for p in c["principles"]]
    base = []
    if c["base"] and c["base"] != short:
        b = parse(text_of(by.get(c["base"]) or {"short": c["base"], "paths": []}, None, drafts)[0] or "")
        if not b["principles"]:
            c["problems"].append("바탕 「%s」 의 컨스티튜션을 찾지 못함" % c["base"])
        base = [dict(p, **{"from": c["base"], "confirmed": bool(b["confirmed"])}) for p in b["principles"]]
        both = {p["id"] for p in own} & {p["id"] for p in base}
        if both:
            c["problems"].append("바탕과 번호가 겹침: %s" % ", ".join(sorted(both)))
    c["principles"] = base + own
    return c


def for_prompt(c):
    """모델에게 보일 원칙 목록(번호 · 이름 · 규칙 · 확인 · 확정 여부)."""
    return "\n".join("- %s %s [%s] — %s / 확인: %s" % (p["id"], p["name"], ST_CONFIRMED if p["confirmed"] else ST_DRAFT, p["rule"], p["check"])
                     for p in c["principles"]) if c else ""


def rows(repos, drafts=None, before=()):
    """「컨스티튜션」 탭 — 켠 저장소마다 한 줄(없어도 한 줄 — 어느 저장소에 아직 없는지 보이게). 이어받은 원칙은 싣지 않고 「바탕」만 적는다.
    repos.json "atlas": false 인 저장소(고객 비공개)는 글을 회사 시트에 싣지 않기로 한 곳이라 뺀다 — 확인과 검증은 이 맥에서 그대로 쓴다."""
    out, last = [], {x["저장소"]: [x.get(h, "") for h in HEADER] for x in before or ()}
    for r in repos:
        if not r.get("atlas", True):
            continue
        try:
            text, where = text_of(r, None, drafts)
        except gitlocal.GitError:
            out.append(last.get(r["short"]) or [r["short"], ST_BROKEN] + [""] * 6 + ["[]", "[]", "git 을 읽지 못함"])      # 확정한 원칙이 초안이나 「없음」으로 보이지 않게
            continue
        if not text:
            out.append([r["short"], ST_NONE] + [""] * 6 + ["[]", "[]", ""])
            continue
        c = parse(text)
        out.append([r["short"], ST_BROKEN if not c["principles"] else ST_CONFIRMED if c["confirmed"] else ST_DRAFT, c["version"], c["confirmed"],
                    c["edited"], c["base"], where, c["intro"], json.dumps(c["principles"], ensure_ascii=False),
                    json.dumps(c["history"], ensure_ascii=False), " · ".join(c["problems"])])
    return out


def public(rs):
    return [dict(zip(HEADER, r)) for r in rs]


def short_for(folder, repos):
    """작업 트리(또는 그 안의 폴더) → 약칭. 같은 git 저장소를 가리키는 repos.json 항목으로 찾는다."""
    def common(p):
        try:
            return os.path.realpath(os.path.join(p, gitlocal.git(["rev-parse", "--git-common-dir"], p).strip()))
        except gitlocal.GitError:
            return None
    mine = common(folder)
    for r in repos:
        for p in r.get("paths") or []:
            p = os.path.expanduser(p)
            if mine and os.path.isdir(p) and common(p) == mine:
                return r["short"]
    return None


def all_repos():
    return config.load_repos()
