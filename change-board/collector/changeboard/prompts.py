"""(v1.39) 프롬프트 — change 가 만든 기능이 모델을 어떻게 부르는지: 호출의 차례 · 넣는 것 · 받는 것 · 프롬프트 전문 · 실제로 부른 기록. (change change-prompts · 2026-12-28)

- 원천은 change 폴더의 prompts.json 하나. **모델을 쓰는 change 인지는 이 파일이 있는지로만 안다** — 코드나 글의 낱말로 짐작하지 않는다.
- 전문은 적지 않고 코드에서 읽는다. 일하는 동안은 작업 트리에서, 끝난 change 는 main 에 합친 그 커밋에서(나중에 바뀌어도 옛 카드는 그대로).
  새로 · 바꿈 · 그대로도 적지 않고, 갈라지기 전의 코드와 견줘 안다.
- 이 기능 전에 끝난 change 는 보드의 보충 기록(collector/prompts/<약칭>/<이름>.json)에서 읽는다. archive 폴더를 고치지 않는다. 꼴은 같다.
- 고객 비공개 저장소(customer_private · "atlas": false)는 호출의 수와 이름만 내보낸다. 코드를 읽지도 않는다.
꼴(tools/prompts.py new 가 뼈대를 만든다):
  {"about": "…", "features": [{"name", "note", "steps": [
    {"id", "name", "kind": "call|person|code"(기본 call), "after": [앞 단계 id …], "when": "이럴 때만", "retry": "다시 부르기", "note",
     "model": "모델 역할", "maxTokens", "temperature", "called": {"path", "name"},
     "prompts": [{"path", "name"(코드 안에 있을 때), "role", "seen"(기록을 맞춰 본 때의 지문)}],
     "in": [{"what", "limit"}], "out": {"what", "schema": {"path", "name"} 또는 글}, "change": "프롬프트 글 말고 달라진 것",
     "trace": "호출 기록에서 쓰는 프롬프트 이름(gen_ai.prompt.name)"}]}]}
  앞(after)이 같은 단계 둘은 나란히(when 이 있으면 그 가운데 하나)다. 수는 적지 않는다 — 적힌 호출에서 센다.
실제로 부른 기록: 같은 폴더의 prompt-run.json 하나 — notes-app 의 docs/model-call-trace/format.md 「model-trace/1」 문서 그대로. 지어낸 자료로 부른 것(source 가 test · eval)만 싣는다.
"""
import ast
import difflib
import fnmatch
import hashlib
import json
import os
import re

from . import config, gitlocal, textutil

FILE, RUN_FILE = gitlocal.PROMPTS_FILE, gitlocal.PROMPT_RUN_FILE
COL = "프롬프트"                          # 「변경」 탭의 칸
DOC, TEXT, DIFF, RUN = "prompts", "prompt", "prompt-diff", "prompt-run"      # 「문서」 탭의 이름(가운데 둘은 :p1 처럼 번호가 붙는다)
CHANGES = "openspec/changes"
KINDS = {"call": "모델 호출", "person": "사람", "code": "코드"}
TEXT_MAX = 120_000                       # 프롬프트 하나(글자) — 넘으면 앞부분만 싣고 잘렸다고 보인다. 찾기 · 견주기 · 지문은 자르지 않은 글로 한다
FILE_MAX = 5_000_000                     # 프롬프트가 든 파일(바이트) — 넘으면 「읽지 못함」
RUN_MAX = 400_000                        # 실제로 부른 기록 한 벌 — 넘으면 넣은 글과 받은 답을 빼고 값과 흐름만
RUN_FORMAT = "model-trace/1"
NEW, CHANGED, SAME, GONE, UNREAD = "new", "changed", "same", "gone", "unread"
STATE_KO = {NEW: "새로", CHANGED: "바꿈", SAME: "그대로", GONE: "코드에 없음", UNREAD: "읽지 못함"}


class Unread(Exception):
    """있는지 없는지 알 수 없음(git 실패 · 시간 초과 · 너무 큰 파일). 「코드에 없음」과 다르다."""


# ---- 기록 읽기 ----------------------------------------------------------------------------------------------

def extra_file(short, name, run=False):
    """보드의 보충 기록 자리(이 기능 전에 끝난 change)."""
    return os.path.join(config.PROMPTS_DIR, short, name + (".run.json" if run else ".json"))


def raw(docs, short="", name=""):
    """→ (글, 보충 기록인지). 기록이 없으면 (None, False)."""
    text = (docs or {}).get(FILE)
    if text is not None:
        return text, False
    text = gitlocal.read_text(extra_file(short, name)) if short and name else None
    return text, text is not None


def _s(v):
    return v.strip() if isinstance(v, str) else ""


def _l(v):
    return v if isinstance(v, list) else []


def _path(p):
    """저장소 맨 위에서의 자리 — 밖으로 나가는 것은 받지 않는다."""
    p = _s(p)
    return p if p and not p.startswith(("/", "~", "\\")) and not {"..", ".git", ""} & set(p.split("/")) else ""


def _ref(x):
    x = x if isinstance(x, dict) else {}
    return {"path": _path(x.get("path")), "name": _s(x.get("name")), "role": _s(x.get("role")), "seen": _s(x.get("seen"))}


def key_of(ref):
    return ref["path"] + ("#" + ref["name"] if ref["name"] else "")


def parse(text):
    """→ (기록, 꼴 문제들). JSON 이 아니면 (None, [까닭]). 문제가 있어도 읽을 수 있는 것은 읽는다."""
    try:
        d = json.loads(text)
    except ValueError as e:
        return None, ["JSON 이 아님 — %s" % e]
    if not isinstance(d, dict) or not isinstance(d.get("features"), list):
        return None, ["「features」 목록이 없음"]
    bad, ids, out = [], set(), []
    for i, f in enumerate(d["features"]):
        if not isinstance(f, dict) or not isinstance(f.get("steps"), list):
            bad.append("기능 %d — 「steps」 목록이 없음" % (i + 1))
            continue
        fname, steps = _s(f.get("name")), []
        if not fname:
            bad.append("기능 %d — 이름이 비어 있음" % (i + 1))
        for j, s in enumerate(f["steps"]):
            sid = _s(s.get("id")) if isinstance(s, dict) else ""
            if not sid or sid in ids:
                bad.append("%s — 같은 id 가 둘" % sid if sid else "「%s」 의 %d번째 단계 — id 가 없음" % (fname, j + 1))
                continue
            ids.add(sid)
            x, lacks = _step(s, sid)
            bad += ["%s — %s" % (sid, w) for w in lacks]
            steps.append(x)
        have = {s["id"] for s in steps}
        for s in steps:
            bad += ["%s — 앞 단계 「%s」 가 이 기능에 없음" % (s["id"], a) for a in s["after"] if a not in have]
            s["after"] = [a for a in s["after"] if a in have]
        if _loop(steps):
            bad.append("「%s」 — 앞뒤가 돌고 돎" % fname)
            for s in steps:
                s["after"] = []
        out.append({"name": fname, "note": _s(f.get("note")), "steps": steps})
    return {"about": _s(d.get("about")), "features": out}, bad


def _step(s, sid):
    """단계 하나 → (읽은 것, 모자란 것들)."""
    lacks, kind = [], _s(s.get("kind")) or "call"
    if kind not in KINDS:
        lacks.append("모르는 kind 「%s」(%s)" % (kind, " · ".join(KINDS)))
        kind = "call"
    o = s.get("out") if isinstance(s.get("out"), dict) else {}
    x = {"id": sid, "kind": kind, "after": [_s(a) for a in _l(s.get("after")) if _s(a)]}
    x.update({k: _s(s.get(k)) for k in ("name", "when", "retry", "note", "model", "change", "trace")})
    x.update({k: s[k] if type(s.get(k)) in (int, float) else None for k in ("maxTokens", "temperature")})
    x["prompts"] = [_ref(p) for p in _l(s.get("prompts"))]
    x["called"] = _ref(s["called"]) if isinstance(s.get("called"), dict) and s["called"].get("path") else None
    x["in"] = [{"what": _s(y.get("what")), "limit": _s(y.get("limit"))} for y in _l(s.get("in")) if isinstance(y, dict) and _s(y.get("what"))]
    x["out"] = {"what": _s(o.get("what")), "schema": _ref(o["schema"]) if isinstance(o.get("schema"), dict) else None, "where": _s(o.get("schema"))}
    if not x["name"]:
        lacks.append("이름이 비어 있음")
    if kind == "call":
        lacks += [w for ok, w in ((x["prompts"], "프롬프트의 자리가 없음"), (x["in"], "넣는 것이 비어 있음"), (x["out"]["what"], "받는 것이 비어 있음"), (x["model"], "모델이 비어 있음")) if not ok]
    if any(not r["path"] for r in x["prompts"] + [y for y in (x["called"], x["out"]["schema"]) if y]):
        lacks.append("자리(path)는 저장소 맨 위에서의 경로로 적는다")
    x["prompts"] = [r for r in x["prompts"] if r["path"]]
    return x, lacks


def _loop(steps):
    left, done = {s["id"]: set(s["after"]) for s in steps}, set()
    while left:
        ready = [k for k, v in left.items() if v <= done]
        if not ready:
            return True
        done.update(ready)
        for k in ready:
            del left[k]
    return False


def calls(rec):
    return [s for f in (rec or {}).get("features") or [] for s in f["steps"] if s["kind"] == "call"]


# ---- 실제로 부른 기록(model-trace/1) -----------------------------------------------------------------------------

def read_run(docs, short="", name="", extra=False):
    """→ (문서, 까닭). 없으면 (None, ""). 지어낸 자료로 부른 것만 — 제품에서 내려받은 것(app)은 싣지 않는다. 모르는 칸은 그대로 지나간다."""
    text = gitlocal.read_text(extra_file(short, name, run=True), gitlocal.RUN_BYTES) if extra else (docs or {}).get(RUN_FILE)
    if not text:
        return None, ""
    try:
        d = json.loads(text)
    except ValueError as e:
        return None, "너무 큼(%dMB 까지)" % (gitlocal.RUN_BYTES // 1_000_000) if len(text.encode("utf-8")) >= gitlocal.RUN_BYTES - 4 else "JSON 이 아님 — %s" % e
    if not isinstance(d, dict) or d.get("format") != RUN_FORMAT or not isinstance(d.get("run"), dict) or not isinstance(d.get("spans"), list):
        return None, "%s 꼴이 아님" % RUN_FORMAT
    if d["run"].get("source") not in ("test", "eval"):
        return None, "시험이나 평가에서 지어낸 자료로 부른 기록만 붙인다(source 가 test · eval)"
    return d, ""


def run_rows(key, doc):
    """프롬프트 틀은 코드에서 따로 싣고 있어 뺀다. 너무 크면 넣은 글과 받은 답을 뺀다."""
    d, light = _clean({k: v for k, v in doc.items() if k != "prompts"}), False
    out = _json({"trace": d, "light": light})
    if len(out) > RUN_MAX:
        d["spans"] = [dict(s, body=None) if isinstance(s, dict) else s for s in d["spans"]]
        out = _json({"trace": d, "light": True})
    return chunks(key, RUN, out)


# ---- 코드에서 읽기 --------------------------------------------------------------------------------------------

def pick(text, name, path=""):
    """파일 글 → (그 부분, 첫 줄 번호). name 이 없으면 통째. 그 이름을 정한 곳이 없으면 None."""
    if text is None:
        return None
    if not name:
        return text, 1
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return None
        for n in ast.walk(tree):
            own = [n.name] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else \
                  [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else \
                  [n.target.id] if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.value else []
            if name in own:
                return "\n".join(text.splitlines()[n.lineno - 1:n.end_lineno]), n.lineno
        return None
    q = re.escape(name)
    for rx in (r"^[^\n/*#]*?\b(?:const|let|var|val|function\*?|class|String|def|fun|func)\s+%s(?![\w$])" % q,
               r"^[ \t]*(?:[\w<>\[\],]+[ \t]+)*['\"]?%s['\"]?(?=[ \t]*(?:=(?![=>])|:|\([^;{}]*\)[^;{}()]*\{))" % q):
        m = re.search(rx, text, re.M)
        if m:
            return text[m.start():_end(text, m.end())].rstrip(), text.count("\n", 0, m.start()) + 1
    return None


def _end(t, i):
    """이름 바로 뒤(i)에서 그 정의가 끝나는 자리 — 따옴표 · 여러 줄 글 · 주석 · 괄호를 건너뛴다. 못 찾으면 파일 끝."""
    func = bool(re.match(r"\s*\(", t[i:i + 200]) or re.search(r"\b(?:function\*?|class|def|fun|func)\s+[\w$]+$", t[max(0, i - 200):i]))
    depth, last, body, n = 0, "", False, len(t)
    after = lambda s, frm: n if t.find(s, frm) < 0 else t.find(s, frm) + len(s)        # noqa: E731
    while i < n:
        c = t[i]
        if t.startswith('"""', i):
            i, last = after('"""', i + 3), '"'
            continue
        if c in "'\"":
            i += 1
            while i < n and t[i] not in (c, "\n"):
                i += 2 if t[i] == "\\" else 1
            i, last = i + 1, c
            continue
        if c == "`":
            i, last = _tick(t, i), c
            continue
        if t.startswith("//", i):
            i = after("\n", i) - 1 if "\n" in t[i:] else n
            continue
        if t.startswith("/*", i):
            i = after("*/", i)
            continue
        if c == "/" and (not last or last in "(=,:[!&|?{};"):          # 정규식
            m = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/\w*").match(t, i)
            if m:
                i, last = m.end(), "/"
                continue
        if c in "([{":
            body = body or (func and c == "{" and depth == 0)
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth < 0:
                return i
            if depth == 0 and c == "}" and body:
                return i + 1
        elif depth == 0 and (c == ";" or c == "," and not func):
            return i + (c == ";")
        elif depth == 0 and c == "\n" and not func and last and last not in "=+,([{?:&|\\" and not re.match(r"\s*(?:[+.?:]|&&|\|\|)", t[i:i + 400]):
            return i
        if not c.isspace():
            last = c
        i += 1
    return n


def _tick(t, i):
    """`…` 글(${ } 안의 글까지)이 끝난 바로 뒤."""
    i, n = i + 1, len(t)
    while i < n:
        if t[i] == "\\":
            i += 2
        elif t[i] == "`":
            return i + 1
        elif t.startswith("${", i):
            d, i = 1, i + 2
            while i < n and d:
                if t[i] == "`":
                    i = _tick(t, i)
                    continue
                d += (t[i] == "{") - (t[i] == "}")
                i += 1
        else:
            i += 1
    return n


class Source:
    """한 change 의 코드 — now(자리) · before(자리) → 글 또는 None(그 파일이 없음). 읽을 자리가 없으면 ok 가 거짓, 읽다가 실패하면 Unread."""

    def __init__(self, repo_path, memo=None, tree="", now="", before=""):
        self.repo, self.memo, self.tree, self.rev, self.old = repo_path, {} if memo is None else memo, tree, now, before
        self.ok, self.files = bool(tree or now), {}

    def _show(self, rev, path):
        """커밋의 글은 바뀌지 않는다 → 캐시. 읽지 못한 것(Unread)은 적어 두지 않아 다음 회차에 다시 읽는다."""
        k = "%s:%s" % (rev, path)
        if k not in self.memo:
            self.memo[k] = {"t": git_text(self.repo, rev, path)}
        self.memo[k]["used"] = 1
        return self.memo[k]["t"]

    def now(self, path):
        if path not in self.files:
            self.files[path] = tree_text(self.tree, path) if self.tree else self._show(self.rev, path)
        return self.files[path]

    def before(self, path):
        return self._show(self.old, path) if self.old else None

    @classmethod
    def worktree(cls, tree, base, head, memo=None):
        """일하는 중 — 지금은 작업 트리의 파일(커밋 전 것까지), 그전은 기본 가지에서 갈라진 커밋."""
        memo = {} if memo is None else memo
        return cls(tree, memo, tree=tree, before=_memo(memo, "mb:%s:%s" % (base, head), lambda: merge_base(tree, base, head)))

    @classmethod
    def commit(cls, repo_path, base, head, memo=None):
        """작업 트리 없이 열린 PR — 그 PR 의 마지막 커밋(이 맥에 받아 둔 것일 때만)."""
        memo = {} if memo is None else memo
        old = _memo(memo, "mb:%s:%s" % (base, head), lambda: merge_base(repo_path, base, head))
        return cls(repo_path, memo, now=head if old else "", before=old)

    @classmethod
    def merged(cls, repo_path, base, name, folder="", memo=None):
        """main 에 있는 change — 지금은 archive 폴더가 생긴 커밋(없으면 main 의 지금), 그전은 이 change 의 폴더가 main 에 처음 생기기 바로 앞."""
        memo = {} if memo is None else memo
        end = _memo(memo, "add:%s:%s" % (repo_path, folder), lambda: added(repo_path, base, folder)) if folder else base
        first = _memo(memo, "first:%s:%s:%s" % (repo_path, folder, name), lambda: added(repo_path, base, "%s/%s" % (CHANGES, name), folder)) if end else ""
        return cls(repo_path, memo, now=end or "", before=first + "^" if first else "")


def _memo(memo, k, get):
    if not (memo.get(k) or {}).get("t"):          # 못 찾은 것은 적어 두지 않는다(아직 받아 오지 않은 커밋일 수 있다)
        got = get()
        if not got:
            return ""
        memo[k] = {"t": got}
    memo[k]["used"] = 1
    return memo[k]["t"]


def merge_base(root, base, head):
    try:
        return gitlocal.git(["merge-base", base, head or "HEAD"], root, check=False).strip() if base else ""
    except gitlocal.GitError:
        return ""


def added(repo_path, base, *folders):
    """main 의 줄기에서 그 폴더들 가운데 하나가 처음 생긴 커밋."""
    try:
        out = gitlocal.git(["log", "--first-parent", "-m", "--diff-filter=A", "--format=%H", base or "HEAD", "--"] + [f for f in folders if f], repo_path, check=False).split()
        return out[-1] if out else ""
    except gitlocal.GitError:
        return ""


def git_text(repo_path, rev, path):
    """커밋의 파일 글. 그 커밋에 없으면 None, git 이 실패하면 Unread."""
    try:
        got = gitlocal.git(["--literal-pathspecs", "ls-tree", "-l", rev, "--", path], repo_path).split()
        if not got or not got[0].startswith("100"):       # 파일만(링크 · 폴더는 아님)
            return None
        if int(got[3]) > FILE_MAX:
            raise Unread("너무 큰 파일: %s" % path)
        return gitlocal.git(["show", "%s:%s" % (rev, path)], repo_path).replace("\r\n", "\n")
    except gitlocal.GitError as e:
        raise Unread(str(e))


def tree_text(root, path):
    """작업 트리의 파일 — git 이 아는 것과 새로 만든 것만. git 이 무시하는 파일(.env 등)과 다른 곳을 가리키는 링크는 읽지 않는다."""
    full = os.path.join(root, *path.split("/"))
    if os.path.realpath(full) != os.path.join(os.path.realpath(root), *path.split("/")) or not os.path.isfile(full):
        return None
    try:
        if not gitlocal.git(["--literal-pathspecs", "ls-files", "-co", "--exclude-standard", "--", path], root).strip():
            return None
        if os.path.getsize(full) > FILE_MAX:
            raise Unread("너무 큰 파일: %s" % path)
    except (gitlocal.GitError, OSError) as e:
        raise Unread(str(e))
    text = gitlocal.read_text(full, FILE_MAX + 1)
    if text is None:
        raise Unread("파일을 열지 못함: %s" % path)
    return text


def prune(memo):
    for k in [k for k, v in memo.items() if not v.pop("used", 0)]:
        del memo[k]


# ---- 견주기 ---------------------------------------------------------------------------------------------------

def look(ref, src):
    """자리 하나 → {"state", "text", "line", "was"}. 읽지 못하면 없다고도 새것이라고도 하지 않는다(UNREAD)."""
    none = {"state": UNREAD, "text": None, "line": 0, "was": None}
    if not src or not src.ok:
        return none
    try:
        got = pick(src.now(ref["path"]), ref["name"], ref["path"])
    except Unread:
        return none
    if got is None:
        return {"state": GONE, "text": None, "line": 0, "was": None}
    try:
        was = pick(src.before(ref["path"]), ref["name"], ref["path"]) if src.old else None
    except Unread:
        return dict(none, text=got[0], line=got[1])
    state = UNREAD if not src.old else NEW if was is None else SAME if was[0] == got[0] else CHANGED
    return {"state": state, "text": got[0], "line": got[1], "was": was and was[0]}


def finger(text):
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:10]


def diff(a, b):
    """달라진 줄 — 앞 글자가 공백(그대로) · -(그전) · +(지금) · @(건너뜀)."""
    return "\n".join("@" if x.startswith("@@") else x for x in list(difflib.unified_diff((a or "").splitlines(), (b or "").splitlines(), lineterm="", n=2))[2:])


def step_state(states):
    """프롬프트가 여럿인 호출 — 하나라도 없으면 없음, 모두 새것이면 새로, 하나라도 달라졌으면 바꿈."""
    got = set(states)
    if len(got) == 1:
        return states[0]
    return GONE if GONE in got else CHANGED if got & {CHANGED, NEW} else UNREAD


# ---- 카드 · 문서 -----------------------------------------------------------------------------------------------

def _clean(x):
    """밖으로 나가는 글은 모두 가린다(메일 · 전화 · 비밀값)."""
    if isinstance(x, str):
        return textutil.mask(x)
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    return [_clean(y) for y in x] if isinstance(x, list) else x


def _json(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def attach(docs, key, src=None, private=False, log=None):
    """→ (카드에 실을 것 또는 None, 「문서」 행들). src = Source 또는 부르면 주는 함수(기록이 있을 때만 부른다).
    여기서 난 오류는 이 카드에만 「읽기 실패」로 보인다 — 다른 change 의 수집은 이어진다."""
    short, _, name = key.partition("/")
    try:
        text, extra = raw(docs, short, name)
        if text is None:
            return None, []
        rec, bad = parse(text)
        if rec is None:
            return {"n": 0, "bad": "기록을 읽을 수 없음" if private else textutil.mask(bad[0])[:200]}, []
        cs = calls(rec)
        if private:
            return dict({"n": len(cs), "private": True, "names": _clean([s["name"] or s["id"] for s in cs])}, **({"lacks": len(bad)} if bad else {})), []
        run, why = read_run(docs, short, name, extra)
        card, rows = _public(key, rec, cs, extra, src() if callable(src) else src, why, bad)
        if run:
            card["run"] = True
            rows += run_rows(key, run)
        card["mark"] = finger("\0".join(r[1] + "\0" + r[2] for r in rows))        # 코드의 프롬프트만 바뀌어도(change 의 「바뀐 때」는 그대로) 화면이 다시 읽게
        return card, rows
    except Exception as e:                              # noqa: BLE001
        if log:
            log("프롬프트 기록을 읽지 못함(%s): %s: %s" % (key, type(e).__name__, e))
        return {"n": 0, "bad": "기록을 읽다가 오류가 남"}, []


def _public(key, rec, cs, extra, src, run_why, lacks=()):
    refs, rows = {}, []

    def add(ref, kind):
        k = key_of(ref)
        if k not in refs:
            got = look(ref, src)
            x = refs[k] = dict(id="p%d" % (len(refs) + 1), path=ref["path"], name=ref["name"], state=got["state"], line=got["line"], kind=kind)
            if got["text"] is not None:
                x["size"], text = len(got["text"]), textutil.mask(got["text"])
                rows.extend(chunks(key, "%s:%s" % (TEXT, x["id"]), text[:TEXT_MAX]))
                changed = diff(textutil.mask(got["was"]), text) if got["state"] == CHANGED else ""
                if changed:
                    rows.extend(chunks(key, "%s:%s" % (DIFF, x["id"]), changed[:TEXT_MAX]))
                if len(text) > TEXT_MAX or len(changed) > TEXT_MAX:
                    x["cut"] = TEXT_MAX
        return refs[k]
    feats, count = [], {}
    for f in rec["features"]:
        steps = []
        for s in f["steps"]:
            x = {k: v for k, v in s.items() if v not in (None, "", [])}
            ps = [add(r, "prompt") for r in s["prompts"]]
            if ps:
                x["prompts"] = [dict({"id": p["id"]}, **({"role": r["role"]} if r["role"] else {})) for p, r in zip(ps, s["prompts"])]
                x["state"] = step_state([p["state"] for p in ps])
                if s["kind"] == "call":
                    count[x["state"]] = count.get(x["state"], 0) + 1
            x["out"] = {k: s["out"][k] for k in ("what", "where") if s["out"][k]}
            if s["out"]["schema"] and s["out"]["schema"]["path"]:
                x["out"]["schema"] = add(s["out"]["schema"], "schema")["id"]
            if s["called"] and s["called"]["path"]:
                x["called"] = key_of(s["called"])
            steps.append(x)
        feats.append({k: v for k, v in (("name", f["name"]), ("note", f["note"]), ("steps", steps)) if v})
    view = {"about": rec["about"], "extra": extra, "commit": src.rev if src else "", "features": feats, "texts": list(refs.values()), "runWhy": run_why, "lacks": list(lacks)}
    card = {"n": len(cs), "new": count.get(NEW, 0), "changed": count.get(CHANGED, 0), "gone": count.get(GONE, 0), "lacks": len(lacks), "extra": extra}
    return {k: v for k, v in card.items() if v or k == "n"}, chunks(key, DOC, _json(_clean(view))) + rows


def chunks(key, doc, text, size=None):
    """시트 한 칸에 못 담는 글은 자르지 않고 여러 줄로 나눈다: <이름> · <이름>+2 · <이름>+3 … (화면이 차례로 잇는다)."""
    size = size or config.DOC_CELL_MAX
    parts = [text[i:i + size] for i in range(0, len(text), size)] or [""]
    return [[key, doc + ("+%d" % (i + 1) if i else ""), p] for i, p in enumerate(parts)]


def line(c):
    """카드 한 줄 — 「프롬프트 3 · 바꿈 1」."""
    if not c:
        return ""
    if c.get("bad"):
        return "프롬프트 기록을 읽지 못함"
    return " · ".join(["프롬프트 %d" % c["n"]] + ["%s %d" % (STATE_KO[k], c[k]) for k in (NEW, CHANGED, GONE) if c.get(k)] + (["확인 필요 %d" % c["lacks"]] if c.get("lacks") else []))


def cell(c):
    """「프롬프트」 칸 — 첫 줄은 사람이 읽는 한 줄, 다음 줄은 화면이 읽는 JSON."""
    return "%s\n%s" % (line(c), _json(c)) if c else ""


# ---- 이 컴퓨터의 사본(로컬 대시보드가 읽는다 — 시트의 「문서」와 같은 줄) ------------------------------------------------------

def saved_file():
    return os.path.join(config.STATE_DIR, "prompts.json")


def mine(doc):
    return doc.split(":")[0].split("+")[0] in (DOC, TEXT, DIFF, RUN)


def save(docs_rows):
    data = json.dumps({k: [r[1:] for r in v if mine(r[1])] for k, v in sorted(docs_rows.items()) if any(mine(r[1]) for r in v)}, ensure_ascii=False)
    if gitlocal.read_text(saved_file(), 100_000_000) != data:
        with open(saved_file() + ".tmp", "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(saved_file() + ".tmp", saved_file())


def saved(key, state_dir=None):
    try:
        with open(os.path.join(state_dir, "prompts.json") if state_dir else saved_file(), encoding="utf-8") as f:
            return json.load(f).get(key) or []
    except (OSError, ValueError, AttributeError):
        return []


# ---- 검사(검수 요청 때) -------------------------------------------------------------------------------------------

def known(root, short="", but=""):
    """이 저장소에서 프롬프트라고 **적어 둔** 자리들 — 다른 change 의 prompts.json 과 보드의 보충 기록에 나온 것."""
    out, files = {}, []
    ls = lambda d: sorted(os.listdir(d)) if os.path.isdir(d) else []        # noqa: E731
    for d in (CHANGES, CHANGES + "/archive"):
        files += [os.path.join(root, d, x, FILE) for x in ls(os.path.join(root, d)) if x != but]
    if short:
        files += [os.path.join(config.PROMPTS_DIR, short, x) for x in ls(os.path.join(config.PROMPTS_DIR, short)) if x.endswith(".json") and not x.endswith(".run.json")]
    for p in files:
        text = gitlocal.read_text(p) if os.path.isfile(p) else None
        for s in calls(parse(text)[0] if text else None):
            for r in s["prompts"]:
                out[key_of(r)] = {"path": r["path"], "name": r["name"]}
    return list(out.values())


def changed_files(root, before):
    """이 change 가 바꾼 파일(커밋한 것 · 안 한 것 · 새로 만든 것)."""
    a = gitlocal.git(["diff", "--name-only", "-z", before], root).split("\0") if before else []
    return {x for x in a + gitlocal.git(["ls-files", "-o", "--exclude-standard", "-z"], root).split("\0") if x}


def touched(src, root, globs=(), short="", but=""):
    """이 change 가 새로 만들거나 바꾼 프롬프트 자리들 — 저장소가 정한 폴더(repos.json "prompts")나 앞선 기록에 있는 것만. 낱말로 짐작하지 않는다. 지운 것은 뺀다."""
    files = changed_files(root, src.old)
    refs = {f: {"path": f, "name": ""} for f in files if any(_glob(f, g) for g in globs)}
    refs.update({key_of(r): r for r in known(root, short, but) if r["path"] in files})
    return [r for _, r in sorted(refs.items()) if look(r, src)["state"] in (NEW, CHANGED)]


def _glob(path, g):
    """폴더 하나씩 견준다(* 가 / 를 넘지 않게)."""
    a, b = path.split("/"), g.split("/")
    return len(a) == len(b) and all(fnmatch.fnmatchcase(x, y) for x, y in zip(a, b))


def problems(docs, src, root, globs=(), short="", but=""):
    """→ 알릴 것들. 기록이 없으면 바꾼 프롬프트가 있을 때만 알린다."""
    if not src.old:
        return ["갈라지기 전의 코드를 찾지 못해(git 실패) 바꾼 프롬프트를 견주지 못함 — 다시 돌린다"]
    text, want = (docs or {}).get(FILE), touched(src, root, globs, short, but)
    if text is None:
        return ["프롬프트를 바꿨는데 기록(%s)이 없음: %s" % (FILE, " · ".join(key_of(r) for r in want))] if want else []
    rec, out = parse(text)
    if rec is None:
        return out
    have = {}
    for s in calls(rec):
        for r in s["prompts"]:
            got = have[key_of(r)] = have.get(key_of(r)) or look(r, src)
            if got["state"] == GONE:
                out.append("%s — 프롬프트가 코드에 없음: %s" % (s["id"], key_of(r)))
            elif got["text"] is None:
                out.append("%s — 프롬프트를 읽지 못함(git 실패나 너무 큰 파일): %s" % (s["id"], key_of(r)))
            elif not r["seen"]:
                out.append("%s — 프롬프트를 보고 기록을 맞췄다는 표시(seen)가 없음: %s (맞는지 보고 `prompts.py check <change 폴더> --seen`)" % (s["id"], key_of(r)))
            elif r["seen"] != finger(got["text"]):
                out.append("%s — 기록을 맞춘 뒤 프롬프트가 바뀜: %s (넣는 것 · 받는 것이 그대로인지 보고 `prompts.py check <change 폴더> --seen`)" % (s["id"], key_of(r)))
        for what, r in (("부르는 곳", s["called"]), ("받는 꼴", s["out"]["schema"])):
            if r and r["path"] and look(r, src)["state"] == GONE:
                out.append("%s — %s이 코드에 없음: %s" % (s["id"], what, key_of(r)))
    out += ["이 change 가 바꾼 프롬프트가 기록에 없음: %s" % key_of(r) for r in want if key_of(r) not in have and r["path"] not in have]
    run, why = read_run(docs)
    if why:
        out.append("%s — %s" % (RUN_FILE, why))
    if run:
        names = {(x.get("attributes") or {}).get("gen_ai.prompt.name") for x in run["spans"] if isinstance(x, dict)}
        out += ["%s — 실제로 부른 기록에 「%s」 가 없음" % (s["id"], s["trace"]) for s in calls(rec) if s["trace"] and s["trace"] not in names and not s["when"]]
    return out
