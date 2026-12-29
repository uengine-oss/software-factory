"""(v1.36) 기존 설계 — 요구사항이 어느 change 에서 왔는지 세고, 그때 설계를 조사한 결과를 읽고 쓴다. (change prior-design-trace · 2026-12-27)

- 세기(이 파일): archive 폴더의 스펙 델타를 만든 차례로 다시 읽어 요구사항마다 더하고 고친 change 를 안다. Spec Kit 꼴 항목은 합칠 때 번호가
  옮겨질 수 있어, 합치는 도구가 본 스펙의 항목에 남긴 `<!-- 온 곳: a, b -->` 이 먼저다. 둘 다 없으면 그 줄을 더한 커밋이
  함께 담은 change 폴더, 그것도 없으면(change 없이 바로 넣은 스펙) 그 스펙의 설계 문서 docs/<스펙>/design.md 나 그 커밋이 더한 docs/ 의 글. 커밋의 날짜와 제목도 보인다.
  색인 파일은 두지 않는다 — 볼 때마다 저장소의 파일에서 다시 센다.
- 무엇이 관련 있고 다시 쓸지는 모델이 판단한다(tools/prior.py).
- 결과의 꼴은 record.md 「## 기존 설계 조사」와 design.md 「## 기존 설계와의 관계」가 같다. design 의 것이 있으면 그것이 이긴다:
  - 결과 · 2026-12-27 15:20 · 앞선 설계 3 | 앞선 설계 없음 | 조사하지 못함 | 조사 없이 진행 | 아직 · 요약
  - 왜 다시 나타났나 · 글
  - 스펙 · <스펙> · <요구사항> → 영향: 글
  - **이어 씀 | 넓힘 | 바꿈 | 관련 없음 | 조사하지 않음** · `openspec/changes/archive/<날짜-이름>/design.md` 「절」 · 그때: 글 → 버린 안: 글 → 이번: 글 → 그때 까닭: 글
"""
import json
import os
import re
import subprocess

from . import specmerge, textutil
from .preflight import flat, put as put_section

HEAD = textutil.PRIOR_HEAD
DESIGN_HEAD = "## 기존 설계와의 관계"
COL = "기존 설계"                         # 「변경」 탭의 칸
ST_FOUND, ST_NONE, ST_FAILED, ST_SKIP, ST_PENDING = "앞선 설계", "앞선 설계 없음", "조사하지 못함", "조사 없이 진행", "아직"
VERDICTS = (("replace", "바꿈"), ("extend", "넓힘"), ("keep", "이어 씀"), ("missed", "조사하지 않음"), ("unrelated", "관련 없음"))
KO = dict(VERDICTS)
OF_KO = {v: k for k, v in VERDICTS}
PARTS = (("then", "그때"), ("dropped", "버린 안"), ("now", "이번"), ("reason", "그때 까닭"))
AGAIN = "왜 다시 나타났나"
SEP = " · "
IMPACT = " → 영향: "
CHANGES = "openspec/changes"
ARCHIVE_RE = re.compile(r"^(\d{4}-\d\d-\d\d)-(.+)$")
LINE_RE = re.compile(r"^- \*\*(%s)\*\* · `(?:([\w.-]+):)?([^`]+)`(?: 「(.*?)」(?= · |$))?(?: · (.*))?$" % "|".join(KO.values()))
NAME_RE = re.compile(r"(?:^|/)openspec/changes/(?:archive/\d{4}-\d\d-\d\d-)?([^/]+)")
TEXT_MAX = 300
DOC_MAX = 20000                          # 카드에서 펼쳐 읽는 그때 설계(시트 한 칸)
SHOW_MAX = 12                            # 글까지 싣는 앞선 change(그 뒤는 이름과 판단만 — 거꾸로 세기가 빠뜨리지 않게)
LIST_MAX = 60


# ---- 세기 ---------------------------------------------------------------------------------------------------

def _read(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _ls(p):
    try:
        return sorted(os.listdir(p))
    except OSError:
        return []


class History:
    """한 저장소(작업 트리)의 archive 를 만든 차례로 읽은 것. seen = 여러 작업 트리가 함께 쓰는 읽은 폴더(한 회차 안에서만)."""

    def __init__(self, root, seen=None):
        self.root, self.items, self.dates, self._git, self._main = root, {}, {}, {}, {}
        seen = {} if seen is None else seen
        adir = os.path.join(root, CHANGES, "archive")
        rows = []
        for folder in _ls(adir):
            m = ARCHIVE_RE.match(folder)
            if not m:
                continue
            if folder not in seen:
                at = textutil.parse_received_at(_read(os.path.join(adir, folder, "proposal.md")))
                seen[folder] = (str(at or ""), self._deltas(os.path.join(adir, folder)))
            rows.append((m.group(1), seen[folder][0], m))
        for date, _, m in sorted(rows, key=lambda r: (r[0], r[1], r[2].group(0))):    # 같은 날 합친 것은 요청을 받은 차례로
            self.dates[m.group(2)] = date
            for cap, op, name, was in seen[m.group(0)][1]:
                if op == "RENAMED":
                    self.items[cap, name] = self.items.pop((cap, was), []) + self.items.get((cap, name), [])
                    op = "MODIFIED"
                got = self.items.setdefault((cap, name), [])
                if m.group(2) not in [x["name"] for x in got]:
                    got.append({"name": m.group(2), "op": op})

    @staticmethod
    def _deltas(folder):
        out, sdir = [], os.path.join(folder, "specs")
        for cap in _ls(sdir):
            text = _read(os.path.join(sdir, cap, "spec.md"))
            if not text:
                continue
            d = specmerge.parse(text)
            for x in d["ops"]:
                if x["op"] == "RENAMED":
                    out += [(cap, "RENAMED", b, a) for a, b in specmerge.renames(x["text"])]
            out += [(cap, x["op"], x["name"], None) for x in d["ops"] if x["op"] != "RENAMED"]
            out += [(cap, x["mark"] or "ADDED", x["id"], None) for x in d["items"] if x["kind"] != "entity"]
        return out

    def main(self, cap):
        """본 스펙의 요구사항 → {열쇠: {"title", "from"}} (열쇠 = 옛 꼴은 제목, 새 꼴은 US1 · FR-001 …)."""
        if cap not in self._main:
            d = specmerge.parse(_read(os.path.join(self.root, "openspec", "specs", cap, "spec.md")) or "")
            out = {x["name"]: {"title": x["name"], "from": []} for x in d["legacy"]}
            for x in d["items"]:
                if x["kind"] != "entity":
                    out[x["id"]] = {"title": "%s %s" % (x["id"], x["title"] or flat(x["text"], 80)), "from": x["from"]}
            self._main[cap] = out
        return self._main[cap]

    def trace(self, cap, item, git=False):
        """요구사항 하나를 더하고 고친 change 이름들(오래된 것부터). git=True 면 archive 에 없을 때 커밋에서도 찾는다."""
        names = list((self.main(cap).get(item) or {}).get("from") or []) or [x["name"] for x in self.items.get((cap, item), [])]
        return names or (self._commits(cap).get(item, ([], ""))[0] if git else [])

    def commit(self, cap, item):
        """그 요구사항 줄을 처음 더한 커밋 — 「2026-11-28 a0c27583 제목」. 못 찾으면 ""."""
        return self._commits(cap).get(item, ([], ""))[1]

    def _run(self, *args):
        try:
            r = subprocess.run(["git", "-c", "core.quotepath=off"] + list(args), cwd=self.root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", timeout=20)
            return r.stdout if r.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            return ""

    def _commits(self, cap):
        """요구사항 → ([change 이름 · 없으면 docs/ 의 설계 문서], 처음 더한 커밋). change 가 여럿인 커밋이면 그 스펙의 델타가 있는 것만."""
        if cap in self._git:
            return self._git[cap]
        out, sha, says = {}, "", {}
        for line in self._run("log", "--reverse", "--format=%x00%H%x09%cs %h %s", "-p", "-U0", "--", "openspec/specs/%s/spec.md" % cap).split("\n"):
            if line.startswith("\0"):
                sha, _, says[line[1:].partition("\t")[0]] = line[1:].partition("\t")
            m = re.match(r"\+### Requirement:\s*(.+?)\s*$", line) or re.match(r"\+(?:- \*\*((?:FR|SC|EC|AS)-\d+)\b|### User Story (\d+))", line)
            if m:
                key = m.group(1) or "US" + m.group(2)
                out.setdefault(key, [])
                if sha not in out[key]:
                    out[key].append(sha)
        folders, docs = {}, {}
        for sha in {s for v in out.values() for s in v}:
            files = [f for f in self._run("show", "--name-only", "--format=", sha, "--", CHANGES, "docs").split("\n") if f]
            names = lambda fs: sorted({m.group(1) for m in map(NAME_RE.search, fs) if m and m.group(1) != "archive"})
            here = names([f for f in files if "/specs/%s/" % cap in f])
            docs[sha] = [f for f in files if re.fullmatch(r"docs/.+\.md", f)]
            folders[sha] = here or (names(files) if len(names(files)) == 1 else [])
        own = [p for p in ("docs/%s/design.md" % cap, "docs/%s.md" % cap) if self.doc(p)]
        uniq = lambda v, by: list(dict.fromkeys(n for s in v for n in by[s]))
        self._git[cap] = {k: (uniq(v, folders) or own or [p for p in uniq(v[:1], docs) if self.doc(p)][:2], says.get(v[0], "")) for k, v in out.items()}
        return self._git[cap]

    def folder(self, name):
        """change 이름 → 이 작업 트리의 폴더(저장소 맨 위에서). 없으면 None."""
        rel = "%s/archive/%s-%s" % (CHANGES, self.dates[name], name) if name in self.dates else "%s/%s" % (CHANGES, name)
        return rel if os.path.isdir(os.path.join(self.root, rel)) else None

    def doc(self, name):
        """그때 설계의 자리 — design.md, 없으면 record.md · proposal.md. 이름이 docs/ 의 글이면 그 글."""
        if name.startswith("docs/"):
            return name if ".." not in name and os.path.isfile(os.path.join(self.root, name)) else None
        d = self.folder(name)
        return next(("%s/%s" % (d, f) for f in ("design.md", "record.md", "proposal.md") if os.path.isfile(os.path.join(self.root, d, f))), None) if d else None


class Histories:
    """한 저장소의 작업 트리마다 History 하나 — 같은 archive 폴더는 한 번만 읽는다. 수집기가 회차마다 새로 만든다."""

    def __init__(self):
        self.seen, self.by = {}, {}

    def of(self, root):
        if root and root not in self.by:
            self.by[root] = History(root, self.seen)
        return self.by.get(root)


# ---- 꼴 ------------------------------------------------------------------------------------------------------

def line_of(x):
    where = "`%s%s`" % (x["repo"] + ":" if x.get("repo") else "", x["path"])
    text = " → ".join("%s: %s" % (ko, flat(x[k], TEXT_MAX)) for k, ko in PARTS if x.get(k))
    return SEP.join(y for y in ("- **%s**" % KO[x["verdict"]], where + (" 「%s」" % flat(x["section"], 120) if x.get("section") else ""), text) if y)


def render(res):
    """조사 결과 → 절의 줄들(record.md 와 design.md 가 같은 꼴)."""
    out = [SEP.join(["- 결과", res["at"], res["state"], flat(res.get("summary"), 500) or "-"])]
    if res.get("again"):
        out.append("- %s%s%s" % (AGAIN, SEP, flat(res["again"], 500)))
    for s in res.get("specs") or []:
        out.append("- 스펙%s%s%s%s%s%s" % (SEP, s["spec"], SEP, flat(s["item"], 200), IMPACT, flat(s["why"])))
    return out + [line_of(x) for x in res.get("prior") or []]


def name_of(path):
    """그때 설계의 자리 → change 이름. change 없이 docs/ 에 둔 설계는 그 자리가 이름이다."""
    m = NAME_RE.search(path or "")
    return m.group(1) if m else path if re.fullmatch(r"docs/[^\s`]+\.md", path or "") else ""


def parse(text, head=HEAD):
    """→ {"state", "at", "summary", "again", "specs", "prior"} · 절이 없으면 None. 약속한 꼴이 아닌 줄은 사람이 쓴 설명으로 보고 지나간다."""
    lines = (text or "").splitlines()
    span = textutil._section_span(lines, head)
    if not span:
        return None
    out = {"state": "", "at": "", "summary": "", "again": "", "specs": [], "prior": []}
    for line in lines[span[0] + 1:span[1]]:
        line = line.strip()
        p = line.split(SEP)
        m = LINE_RE.match(line)
        if m:
            x = {"verdict": OF_KO[m.group(1)], "repo": m.group(2) or "", "path": m.group(3), "name": name_of(m.group(3)), "section": m.group(4) or ""}
            rest, cut = " → " + (m.group(5) or ""), []
            for k, ko in PARTS:
                i = rest.find(" → %s: " % ko)
                if i >= 0:
                    cut.append((i, k, len(" → %s: " % ko)))
            cut.sort()
            for n, (i, k, w) in enumerate(cut):
                x[k] = rest[i + w:cut[n + 1][0] if n + 1 < len(cut) else None].strip()
            if x["name"]:
                out["prior"].append(x)
        elif p[0] == "- 결과" and len(p) >= 4:
            out.update(at=p[1], state=p[2], summary="" if p[3] == "-" else SEP.join(p[3:]))
        elif p[0] == "- " + AGAIN and len(p) >= 2:
            out["again"] = SEP.join(p[1:])
        elif p[0] == "- 스펙" and len(p) >= 3 and IMPACT in line:
            item, why = SEP.join(p[2:]).split(IMPACT, 1)
            out["specs"].append({"spec": p[1], "item": item, "why": why})
    n = related(out)
    if not out["state"] or out["state"] != ST_NONE and out["state"].startswith(ST_FOUND):     # 사람이 줄을 고친 뒤에도 수가 맞게 센다
        out["state"] = "%s %d" % (ST_FOUND, len(n)) if n else ST_PENDING
    return out


def related(res):
    return [x for x in (res or {}).get("prior") or [] if x["verdict"] in ("replace", "extend", "keep", "missed")]


def put(text, lines, head, name=""):
    """글에 절을 갈아 끼운다(없으면 첫 「## 」 절 앞)."""
    return put_section(text, lines, name, head=head)


# ---- 관문 ----------------------------------------------------------------------------------------------------

def survey(docs):
    return parse((docs or {}).get("record.md"))


def holding(docs):
    """먼저 검토하는 change 를 스펙 · 설계 검토에 올리지 않을 까닭(없으면 ""). 이 기능 전에 만든 change(절이 없음)는 막지 않는다."""
    from . import preflight
    got = survey(docs)
    if got:
        return got["state"] if got["state"] in (ST_PENDING, ST_FAILED) else ""
    lines = ((docs or {}).get("record.md") or "").splitlines()
    span = textutil._section_span(lines, preflight.HEAD)       # change 를 만드는 도구가 넣은 「아직」 줄 그대로일 때만(사람이 손으로 쓴 절은 붙잡지 않는다)
    return ST_PENDING if span and preflight.PENDING in [x.strip() for x in lines[span[0] + 1:span[1]]] else ""


def problems(docs):
    """검수를 요청해도 되는지 — 조사에서 이어진 설계가 나왔으면 design.md 에 「기존 설계와의 관계」가 있어야 한다. → [고칠 것]."""
    got = survey(docs)
    if not got:
        return []                        # 이 기능 전에 만든 change
    if got["state"] == ST_PENDING:
        return ["기존 설계를 조사하지 않음 — tools/prior.py <change 폴더>"]
    want = related(got)
    if not want or got["state"] == ST_FAILED:      # 조사하지 못한 것은 카드에 보이고, 곧바로 구현하는 일을 멈추지 않는다
        return []
    text = (docs or {}).get("design.md")
    have = parse(text, DESIGN_HEAD)
    if not have:
        return ["design.md 에 「%s」 절이 없음 — tools/prior.py put <change 폴더> 로 조사 결과를 옮기고, 실제로 만든 것에 맞게 고친다" % DESIGN_HEAD[3:]]
    names = {x["name"] for x in have["prior"]}
    out = ["design.md 「%s」 에 %s 가 없음(조사에서 이어진 설계)" % (DESIGN_HEAD[3:], x["name"]) for x in want if x["name"] not in names]
    for x in have["prior"]:
        if x["verdict"] == "missed":
            out.append("%s — 읽고 「이어 씀 · 넓힘 · 바꿈 · 관련 없음」 가운데 하나로 정한다" % x["name"])
        elif x["verdict"] == "replace" and not x.get("reason"):
            out.append("%s — 바꿈이면 그때 정한 까닭이 아직 맞는지를 「→ 그때 까닭: …」 에 쓴다" % x["name"])
    return out


# ---- 카드 ----------------------------------------------------------------------------------------------------

def _clean(x):
    """카드 · 시트로 나가는 글은 사람이 고친 줄까지 모두 가린다(메일 · 전화 · 비밀값)."""
    if isinstance(x, str):
        return flat(x, 500)
    if isinstance(x, dict):
        return {flat(k, 200): _clean(v) for k, v in x.items()}
    return [_clean(y) for y in x] if isinstance(x, list) else x


def card(docs, short="", hist=None, name="", hold="", log=None):
    """_card 를 가려서. hold = 이 조사를 기다리느라 spec · design 검토에 올리지 않는 change 의 까닭(없으면 "").
    여기서 난 오류는 이 칸만 비운다 — 다른 change 의 수집은 이어진다(기다림은 그대로 알린다)."""
    try:
        c = _card(docs, short, hist, name)
    except Exception as e:                              # noqa: BLE001
        if log:
            log("기존 설계를 읽지 못함(%s/%s): %s: %s" % (short, name, type(e).__name__, e))
        c = None
    if hold and not c:
        c = {"state": hold, "at": "", "summary": "", "again": "", "specs": [], "prior": [], "more": 0, "origins": {}, "from": "record"}
    return dict(_clean(c), hold=bool(hold)) if c else None


def _card(docs, short="", hist=None, name=""):
    """change 문서 → 카드 · 자세히에 실을 것(없으면 None). design 의 절 > record 의 조사 > 스펙 델타에서 센 것(조사 전).
    hist = 그 작업 트리의 History(또는 부르면 주는 함수 — 셀 것이 있을 때만 읽는다)."""
    docs = docs or {}
    got, src = parse(docs.get("design.md"), DESIGN_HEAD), "design"
    old = survey(docs)
    if got and old:
        got = dict(got, **{k: got[k] or old[k] for k in ("again", "specs", "summary", "at")})
        if got["state"] == ST_PENDING:
            got = None
    if not got:
        got, src = old, "record"
    origins, h = {}, []

    def of():
        if not h:
            h.append(hist() if callable(hist) else hist)
        return h[0]
    for cap, text in sorted((docs.get("specs") or {}).items()):
        d = specmerge.parse(text or "")
        touched = [x["name"] for x in d["ops"] if x["name"] and x["op"] in ("MODIFIED", "REMOVED")] + \
                  [x["id"] for x in d["items"] if x["mark"] in ("MODIFIED", "REMOVED")]
        for item in touched:
            names = of().trace(cap, item) if of() else []
            names = names[:names.index(name)] if name in names else names      # 이미 합친 change 는 자기보다 앞선 것만
            if names:
                origins.setdefault(cap, {})[item] = names
    if not got and not origins:
        return None
    if not got:
        n = list(dict.fromkeys(x for v in origins.values() for names in v.values() for x in names))
        got = {"state": "", "at": "", "summary": "", "again": "", "specs": [],
               "prior": [{"verdict": "", "repo": "", "path": of().doc(x) or "", "name": x, "section": ""} for x in reversed(n)]}
        src = "specs"
    prior = []
    for i, x in enumerate(got["prior"][:LIST_MAX]):
        if i >= SHOW_MAX:
            x = {k: v for k, v in x.items() if k not in dict(PARTS)}
        x = dict(x, key="%s/%s" % (x["repo"] or short, x["name"]))
        if not x["repo"]:
            m = re.search(r"/archive/(\d{4}-\d\d-\d\d)-", x["path"])
            x["date"] = m.group(1) if m else ""
        prior.append(x)
    return dict(got, prior=prior, more=max(0, len(got["prior"]) - LIST_MAX), origins=origins, **{"from": src})


def doc_rows(key, c, root):
    """「문서」 탭의 `prior:<이름>` 줄 — 카드에서 바로 펼쳐 읽는 그때 설계. 다른 저장소의 것과 관련 없는 것은 싣지 않는다."""
    out = []
    for x in ((c or {}).get("prior") or [])[:SHOW_MAX]:
        if x["verdict"] == "unrelated" or x["repo"] or not x["path"] or not root:
            continue
        p = os.path.realpath(os.path.join(root, x["path"]))
        if not p.startswith(tuple(os.path.realpath(os.path.join(root, d)) + os.sep for d in (CHANGES, "docs"))):
            continue
        text = _read(p)
        if text:
            out.append([key, "prior:" + x["name"], textutil.truncate_cell(textutil.mask(text), DOC_MAX)])
    return out


def drop_shown(docs_rows):
    """앞선 change 가 보드에 있으면 그 change 의 문서를 열면 되므로 사본을 싣지 않는다."""
    have = {key for key, rows in docs_rows.items() if any(r[1] == "design" for r in rows)}
    for key, rows in docs_rows.items():
        short = key.split("/", 1)[0]
        docs_rows[key] = [r for r in rows if not (r[1].startswith("prior:") and "%s/%s" % (short, r[1][6:]) in have)]


def line(c):
    """카드 한 줄 — 「앞선 설계 3 · 바꿈 1」."""
    if not c:
        return ""
    n = len([x for x in c["prior"] if x["verdict"] == "replace"])
    return SEP.join(x for x in (c["state"] or "앞선 change %d" % len(c["prior"]), "바꿈 %d" % n if n else "") if x)


def cell(c):
    """「기존 설계」 칸 — 첫 줄은 사람이 읽는 한 줄, 다음 줄은 화면이 읽는 JSON."""
    return "%s\n%s" % (line(c), json.dumps(c, ensure_ascii=False, separators=(",", ":"))) if c else ""
