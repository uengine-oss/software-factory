"""(v1.26) 작업 진행 훅의 몸 — Claude Code PostToolUse · PostToolUseFailure 입력 한 건 → 진행 파일 한 줄.

훅(collector/progress_hook.py)이 도구 호출마다(서브 에이전트 포함) 부른다. 모델을 쓰지 않고 뜻을 판단하지 않는다 —
도구 이름 · 경로 · 끝 코드 · 명령의 첫 낱말(셸 문법으로 자른 것)만 본다. 표준 라이브러리만 쓴다(훅이 50ms 안에 끝나도록 무거운
모듈을 들이지 않는다 — shlex 는 Bash 일 때만, fcntl 은 쓸 때만).

어느 change 의 일인지는 수집기가 1분마다 쓰는 색인(<진행 폴더>/index.json — progress.write_index)으로만 안다. 색인은 수집기가
이미 계산한 「작업 트리 → change」(core.collect 의 where.worktree)를 그대로 옮긴 것이라 두 번째 판단을 만들지 않는다.
색인에 없는 곳(change 작업 트리 밖 — 고객 일 · 다른 폴더)의 호출은 아무것도 남기지 않는다.
(v1.31) 입력의 cwd 는 「어디서 일하는지」가 아니다: 서브 에이전트의 cwd 는 부모 세션이 그때 머물던 폴더로 굳어 있다(2026-12-26 실측 — 다른 일을
하던 워크플로 에이전트의 기록이 카드에 섞임). 그래서 파일 경로 · 명령의 cd · git -C · 명령에 적힌 경로로 정하고, cwd 는 그 세션이 처음부터 그 작업
트리에서 켜졌을 때(CLAUDE_PROJECT_DIR)만 믿는다. 풀 수 없는 cd(`cd "$X"`)면 모르는 것으로 두고 남기지 않는다.
비공개 저장소(repos.json customer_private)의 경로가 적힌 명령은 다른 저장소의 카드에 남기지 않는다.

진행 파일 = <진행 폴더>/<약칭>__<이름>.jsonl, 한 줄 = 한 호출:
  {"t": "2026-12-25T14:05:12+09:00", "ts": 1766639112.31, "tool": "Bash", "what": "python3",
   "exit": 0, "test": "python3 -m unittest", "commit": "제목", "push": true, "bg": true, "int": true, "fail": true,
   "media": true, "agent": "general-purpose", "aid": "ac02…", "desc": "카드 글 시험 돌리기", "todo": "대시보드 고치기"}
  - what: 파일 도구는 작업 트리 기준 상대 경로, Bash 는 명령의 첫 낱말(이름만 — 경로 · 값 · 인자는 남기지 않음), Agent 는 서브 에이전트 종류.
  - desc(v1.27): 도구 입력에 이미 있는 짧은 설명 글(Bash · Agent · Monitor 의 description), todo: 할 일 목록(TodoWrite)의 지금 항목. short_text 가
    한 줄 · DESC_MAX 자로 줄이고 비밀값 꼴 · 메일 · 전화 · 홈 경로를 가린 뒤에만 남긴다(가린 것만 디스크에 닿음).
  - items(v1.28): 할 일 목록(TodoWrite)의 모든 항목 [[상태, 글], …] — 상태 0 기다림 · 1 하는 중 · 2 마침. desc 와 같은 가림.
  - plan(v1.28): 계획 모드를 끝낼 때(ExitPlanMode) 계획 글의 첫 줄.
도구 호출이 아닌 줄(v1.28 — 읽는 쪽이 tool 로 가른다):
  - tool "report": 에이전트가 progress_report.py 로 남긴 보고 {"kind": plan · change · blocked · question, "text", "why"}. 갈래는 인자 그대로.
  - tool "doc": 수집기가 본 계획 문서의 달라짐(progress.watch_docs) — Bash 로 고친 문서는 훅 입력에 보이지 않아서다.
  - 전체 명령 · 파일 내용 · 도구 응답 · 오류 글은 남기지 않는다(비밀값이 섞일 수 있다). 커밋은 제목 한 줄(git 의 HEAD 기록에서), push 는 표시만.
"""
import json
import os
import time

VERSION = 1
INDEX = "index.json"
SUFFIX = ".jsonl"
# 사진 · 영상(확장자 — 구조로 안다). 드라이브에 올리는 것은 사진만(progress.IMAGE_EXT).
MEDIA_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov")
# 알려진 시험 실행기(명령 앞 낱말들). 저장소마다 repos.json "tests" 로 더한다(색인이 옮겨 온다).
NO_RUN = frozenset(("--version", "-V", "--help", "-h", "--list", "--collect-only", "--co", "--list-tests"))
RUNNERS = ("node --test", "pytest", "python3 -m pytest", "npx playwright test", "python3 -m unittest")
MAX_LINES = 2000          # 이보다 길어지면 최근 KEEP_LINES 줄(과 첫 움직임 · 계획 줄)만 남긴다
KEEP_LINES = 1500
CHECK_BYTES = 200_000     # 파일이 이보다 크면 줄 수를 세어 본다(작으면 세지 않음 — 빠르게)
COMMIT_FRESH_SEC = 600    # HEAD 기록의 마지막 줄이 이만큼 안에 생긴 커밋일 때만 제목을 쓴다
WORD_MAX = 40
WHAT_MAX = 200
# 명령 앞에 붙어 진짜 명령을 감싸는 것(첫 낱말로 치지 않음) — 이름 → 그 뒤에 건너뛸 인자 수(옵션은 따로 건너뜀)
WRAPPERS = {"env": 0, "time": 0, "nice": 0, "nohup": 0, "command": 0, "exec": 0, "builtin": 0, "sudo": 0,
            "caffeinate": 0, "timeout": 1, "gtimeout": 1, "rtk": 0}
DESC_TOOLS = ("Bash", "Agent", "Task", "Monitor")   # 입력의 description 이 「무엇을 하는지」 짧은 글인 도구(2026-12-25 실측)
DESC_MAX = 120
REPORT = "report"          # 에이전트가 남긴 보고 줄(progress_report.py)
DOC = "doc"                # 수집기가 남긴 문서 달라짐 줄(progress.watch_docs)
REPORT_KINDS = ("plan", "change", "blocked", "question", "tried")   # tried 는 (design-recall) — 카드에는 안 보이고 까닭 기록에 쓰인다
REPORT_MAX = 160           # 보고 글 · 까닭 하나의 상한
ITEM_MAX = 80              # 할 일 한 항목의 상한
ITEMS_MAX = 80             # 할 일 목록에서 남기는 항목 수
KEEP_PLAN = 100            # 줄일 때(_trim) 오래됐어도 남기는 계획 줄 수
PLAN_MARKS = (b'"tool":"report"', b'"tool":"doc"', b'"items":[', b'"plan":"')   # append 가 쓰는 꼴 그대로(글 속 따옴표에는 역슬래시가 붙어 겹치지 않음)
TODO_STATES = {"pending": 0, "in_progress": 1, "completed": 2}
DESC_READ = 4000          # 가리기 전에 읽는 상한(가린 뒤에 DESC_MAX 로 자른다 — 먼저 자르면 비밀값이 꼴을 잃어 새어 나감)
FILE_KEYS = ("file_path", "notebook_path", "path")
SEPARATORS = set(";&|()\n")


def progress_dir(env=None):
    env = os.environ if env is None else env
    d = env.get("CHANGEBOARD_PROGRESS_DIR")
    if d:
        return os.path.abspath(os.path.expanduser(d))
    st = env.get("CHANGEBOARD_STATE_DIR")
    base = os.path.abspath(os.path.expanduser(st)) if st else os.path.join(os.path.expanduser("~"), ".claude", "change-board")
    return os.path.join(base, "progress")


def file_name(key):
    """key `<약칭>/<이름>` → `<약칭>__<이름>.jsonl`(이름 안의 / 는 _)."""
    short, _, name = str(key).partition("/")
    safe = lambda s: "".join(c if (c.isalnum() or c in "-_.") else "_" for c in s)
    return "%s__%s%s" % (safe(short), safe(name), SUFFIX)


def load_index(d):
    try:
        with open(os.path.join(d, INDEX), "rb") as f:
            data = json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("worktrees"), list):
        return None
    return data


def _norm(p):
    return os.path.normcase(os.path.normpath(p))


def _under(path, root):
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def match(index, path):
    """경로 → (작업 트리 항목, 작업 트리 기준 상대 경로) — 색인에 없는 곳이면 (None, None). 가장 깊은 작업 트리가 이긴다."""
    if not path or not isinstance(path, str):
        return None, None
    cands = [_norm(path)]
    try:
        r = _norm(os.path.realpath(path))
        if r not in cands:
            cands.append(r)
    except (OSError, ValueError):
        pass
    best, best_root, best_p = None, "", None
    for wt in index.get("worktrees") or ():
        for root in (wt.get("path"), wt.get("real")):
            if not root:
                continue
            nr = _norm(root)
            for p in cands:
                if _under(p, nr) and len(nr) > len(best_root):
                    best, best_root, best_p = wt, nr, p
    if best is None:
        return None, None
    rel = os.path.relpath(best_p, best_root) if best_p != best_root else "."
    return best, rel.replace(os.sep, "/")


def _expand(p, cwd, home):
    if p in ("~", "$HOME", "${HOME}"):
        return home
    for pre in ("~/", "$HOME/", "${HOME}/"):
        if p.startswith(pre):
            return os.path.join(home, p[len(pre):])
    if p.startswith(("~", "$", "`")):
        return None
    return p if os.path.isabs(p) else os.path.join(cwd or home, p)


def _join_lines(cmd):
    """셸처럼 역슬래시 + 줄바꿈(이어 쓴 줄)을 지운다 — 작은따옴표 안은 그대로."""
    if "\\\n" not in cmd:
        return cmd
    out, i, n, single = [], 0, len(cmd), False
    while i < n:
        c = cmd[i]
        if c == "'" :
            single = not single
        elif c == "\\" and not single and i + 1 < n:
            if cmd[i + 1] != "\n":
                out.append(cmd[i:i + 2])
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _sep(t):
    """구분자 낱말 → 뜻(`&&` · `||` · `|` · `|&` · `;` · `&` · 줄바꿈 · 괄호). `&&` 바로 뒤 줄바꿈처럼 붙은 것은 앞 연산자로."""
    core = t.replace("\n", "").replace("(", "").replace(")", "")
    if core:
        return core
    if "\n" in t:
        return "\n"
    return ")" if ")" in t else "("


def _tokens(cmd):
    import shlex
    lex = shlex.shlex(_join_lines(cmd), posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    out = []
    try:
        for t in lex:
            out.append(t)
    except ValueError:          # 따옴표가 닫히지 않음 — 거기까지만
        pass
    return out


def split_segments(cmd, parens=None):
    """명령 글 → [(단순 명령 낱말 목록, 그 뒤 구분자)]. 구분자는 `;` `&&` `||` `|` `&` 줄바꿈 · 괄호(끝이면 "").
    here-document(<<)를 만나면 그 뒤는 보지 않는다(본문이 명령으로 읽히지 않게 — 그 앞 조각의 구분자는 "<<").
    parens 에 목록을 주면 조각마다 그 뒤 구분자 낱말들의 괄호(`(` `)` 차례 그대로)를 담는다 — `$( … )` 를 셀 때."""
    out, cur = [], []
    for t in _tokens(cmd):
        if t and all(c in SEPARATORS for c in t):
            sp = _sep(t)
            pr = "".join(c for c in t if c in "()")
            if cur:
                out.append((cur, sp))
                if parens is not None:
                    parens.append(pr)
            elif out:
                if sp not in ("(", ")", "\n") and out[-1][1] in ("(", ")", "\n"):
                    out[-1] = (out[-1][0], sp)    # `(…) | tail` — 닫는 괄호 뒤 연산자. `&& ⏎` 의 줄바꿈은 앞 연산자를 덮지 않음
                if parens is not None:
                    parens[-1] += pr
            cur = []
            continue
        if t.startswith("<<"):
            if cur:
                out.append((cur, "<<"))
                if parens is not None:
                    parens.append("")
            return out
        cur.append(t)
    if cur:
        out.append((cur, ""))
        if parens is not None:
            parens.append("")
    return out


def segments(cmd):
    """명령 글 → 단순 명령들(낱말 목록). split_segments 에서 구분자를 뺀 것."""
    return [seg for seg, _ in split_segments(cmd)]


def _is_assign(t):
    k, eq, _ = t.partition("=")
    return bool(eq) and bool(k) and (k[0].isalpha() or k[0] == "_") and all(c.isalnum() or c == "_" for c in k)


def strip_wrappers(seg):
    """변수 대입(A=b) · 감싸는 명령(env · timeout 60 · rtk · rtk proxy …)을 건너뛴 진짜 명령 낱말들."""
    i, n = 0, len(seg)
    while i < n:
        t = seg[i]
        if _is_assign(t):
            i += 1
            continue
        base = os.path.basename(t)
        if base in WRAPPERS:
            i += 1
            if base == "rtk" and i < n and seg[i] == "proxy":
                i += 1
            while i < n and seg[i].startswith("-") and seg[i] != "--":
                takes = base in ("env", "sudo") and seg[i] in ("-u", "-C", "-g", "-S")
                i += 2 if takes else 1
            if base == "nice" and i < n and seg[i].lstrip("-").isdigit():
                i += 1
            i += WRAPPERS[base]
            continue
        break
    return seg[i:]


def _word(t):
    """첫 낱말 — 이름만(경로면 끝 이름). 대입 · 변수 · 따옴표가 섞인 것은 「명령」."""
    w = os.path.basename(t.rstrip("/")) if "/" in t else t
    if not w or len(w) > WORD_MAX or not all(c.isalnum() or c in "._+-" for c in w):
        return "명령"
    return w


def _norm_tokens(toks, wt_root):
    """실행기 비교용: 첫 낱말은 이름만 · python · python3.12 → python3, 경로 낱말은 ./ 를 떼고 작업 트리 기준 상대 경로로."""
    out = []
    for i, t in enumerate(toks):
        if i == 0:
            w = os.path.basename(t)
            if w == "python" or (w.startswith("python3") and w[7:].replace(".", "").isdigit()):
                w = "python3"
            out.append(w)
            continue
        if t.startswith("./"):
            t = t[2:]
        elif wt_root and os.path.isabs(t) and _under(_norm(t), _norm(wt_root)):
            t = os.path.relpath(t, wt_root).replace(os.sep, "/")
        out.append(t)
    return out


def test_label(segs, runners, wt_root=None):
    """단순 명령들 가운데 시험 실행기로 시작하는 것(앞 낱말이 같음) → 그 실행기 글(등록된 글 그대로), 없으면 None.
    감싼 명령(`… -- <명령>`)은 `--` 뒤도 본다."""
    found = find_test(segs, runners, wt_root)
    return found[0] if found else None


def find_test(segs, runners, wt_root=None):
    """test_label 과 같고 → (꼴, 그 조각의 차례) 또는 None."""
    rs = []
    for r in runners:
        parts = str(r).split()
        if parts:
            rs.append((parts, str(r)))
    for n, seg in enumerate(segs):
        body = strip_wrappers(seg)
        starts = [0] + [i + 1 for i, t in enumerate(body) if t == "--"]
        for s in starts:
            toks = _norm_tokens(strip_wrappers(body[s:]), wt_root)
            for parts, label in rs:
                if toks[:len(parts)] == _norm_tokens(parts, wt_root):
                    if any(t in NO_RUN for t in toks[len(parts):]):
                        break            # `pytest --version` · `npx playwright test --list` — 시험을 돌리지 않음
                    return label, n
    return None


def test_exit(seps, idx, code, pipefail=False, start=0, errexit=False, skip=()):
    """Bash 호출 하나의 끝 코드 → 그 안 시험 조각의 끝 코드(알 수 없으면 None). 셸 규칙으로만 정한다.
    seps[k] = k 번째 조각 뒤 구분자. start = 끝 코드에 끼지 않는 맨 앞 조각 수(있는 폴더로 가는 `cd` — 실패할 수 없음),
    skip = 끝 코드에 끼지 않는 조각 차례(`set -…` — 실패하지 않음).
    시험 앞:
    - `||` 가 있으면 모름(앞이 성공하면 시험은 돌지 않았다).
    - `&&`(pipefail 이면 `|` 도, `set -e` 면 `;` · 줄바꿈도)가 있는데 끝 코드가 0 이 아니면 모름(앞 조각이 실패해 시험이 돌지 않았을 수 있다).
    시험 뒤:
    - 시험이 마지막 조각(뒤에 `|` · `&` · here-document 가 없음)이면 호출 끝 코드가 곧 시험 끝 코드.
    - 시험 뒤가 `&&` 로만 이어졌으면(pipefail 이면 `|` 도) 끝 코드 0 일 때만 시험도 통과. 0 이 아니면 어느 조각이 실패했는지 모름.
    - `| tail` · `; echo` · `|| true` · 배경(`&`) 처럼 뒤 명령이 끝 코드를 정하면 모름."""
    if code is None or idx is None or idx >= len(seps):
        return None
    before = [seps[k] for k in range(max(0, start), idx) if k not in skip]
    if any(sp == "||" for sp in before):
        return None
    if code != 0 and any(sp == "&&" or (pipefail and sp in ("|", "|&")) or (errexit and sp in (";", "\n")) for sp in before):
        return None
    last = idx == len(seps) - 1
    if last and seps[idx] not in ("|", "|&", "&", "<<"):
        return code
    ok_seps = ("&&", "|", "|&") if pipefail else ("&&",)
    if code == 0 and all(seps[k] in ok_seps for k in range(idx, len(seps) - 1)) and seps[-1] not in ("|", "|&", "&", "<<"):
        return 0
    return None


def _git_sub(toks):
    """git 낱말들 → (하위 명령, -C 폴더)."""
    i, cdir = 1, None
    while i < len(toks):
        t = toks[i]
        if t == "-C" and i + 1 < len(toks):
            cdir = toks[i + 1]
            i += 2
        elif t in ("-c", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(toks):
            i += 2
        elif t.startswith("-"):
            i += 1
        else:
            return t, cdir
    return None, cdir


def bash_facts(cmd, cwd, home):
    """Bash 명령 글 → {word, dir(앞의 cd 로 옮겨 간 폴더), commit(커밋을 만듦), commit_dir, push, segs, seps(조각 뒤 구분자), pipefail_at, safe_cd(끝 코드에 끼지 않는 맨 앞 cd 수),
    lost(옮겨 간 폴더를 글만으로 알 수 없음)}."""
    parens = []
    pairs = split_segments(cmd or "", parens)
    segs = [seg for seg, _ in pairs]
    out = {"word": None, "dir": None, "commit": False, "commit_dir": None, "push": False, "segs": segs,
           "seps": [sep for _, sep in pairs], "lost": False, "pipefail_at": None, "errexit_at": None, "sets": [], "subst": set()}
    # `$( … )` 안의 조각 — 그 끝 코드는 바깥 명령이 삼키므로 시험 끝 코드를 정할 수 없다
    stack = []
    for n, (seg, _sp) in enumerate(pairs):
        if "s" in stack:
            out["subst"].add(n)
        first = True
        for c in parens[n] if n < len(parens) else "":   # `);` · `) &&` · `))` 처럼 붙은 닫는 괄호도 센다
            if c == "(":
                stack.append("s" if first and seg and seg[-1].endswith("$") else "g")
                first = False
            elif stack:
                stack.pop()
    d = None
    i = 0
    safe = True
    out["safe_cd"] = 0
    known = {}                 # 이 명령 안에서 글자 그대로 대입한 변수(`H="/…"; cd "$H"`)

    def assign(body):
        toks = body[1:] if body and body[0] == "export" else body
        if not toks or not all(_is_assign(t) for t in toks):
            return False
        for t in toks:
            k, _, v = t.partition("=")
            known[k] = None if "$" in v or "`" in v else v
        return True

    def goto(body):
        arg = next((t for t in body[1:] if not t.startswith("-")), None)
        if arg is None:
            return home
        for k, v in known.items():
            for pre in ("${%s}" % k, "$" + k):
                if v and (arg == pre or arg.startswith(pre + "/")):
                    arg = v + arg[len(pre):]
        return _expand(arg, d or cwd, home) if "$" not in arg or arg.startswith(("$HOME", "${HOME}")) else None
    # 맨 앞의 cd · pushd 들(그 뒤 명령이 도는 곳)
    while i < len(segs) and i not in out["subst"]:
        if assign(segs[i]):
            if safe:
                out["safe_cd"] = i + 1      # 글자 대입은 실패하지 않는다
            i += 1
            continue
        body = strip_wrappers(segs[i])
        if body and body[0] in ("cd", "pushd"):
            nd = goto(body)
            if nd is None:
                out["lost"] = True
                break
            d = os.path.normpath(nd)
            # 있는 폴더로 `&&` · `;` 로 이어 간 cd 는 실패하지 않으므로 시험 끝 코드 규칙에서 뺀다(stat 한 번)
            safe = safe and out["seps"][i] in ("&&", ";", "\n") and os.path.isdir(d)
            if safe:
                out["safe_cd"] = i + 1
            i += 1
            continue
        break
    if d is None and not out["lost"]:     # 앞에 다른 명령이 있어도(`set -e; cd …` · `mkdir …; cd …`) 처음 옮겨 간 곳이 일하는 곳
        for n in range(i, len(segs)):
            body = strip_wrappers(segs[n])
            if n in out["subst"] or assign(segs[n]) or not body or body[0] not in ("cd", "pushd"):
                continue
            nd = goto(body)
            d, out["lost"] = (os.path.normpath(nd), False) if nd else (None, True)
            break
    out["dir"] = d
    for n in range(i, len(segs)):
        body = strip_wrappers(segs[n])
        if not body:
            continue
        if body[0] == "set":
            out["sets"].append(n)
            # `set -o pipefail` · `set -euo pipefail` · `set -e`(끄는 `+o` · `+e` 는 아님) — 그 뒤 조각의 끝 코드 규칙에만 씀
            flags = [t for t in body[1:] if t.startswith("-") and not t.startswith("--")]
            on = not any(t.startswith("+") for t in body[1:])
            if on and "pipefail" in body[1:] and out["pipefail_at"] is None:
                out["pipefail_at"] = n
            if on and (any("e" in t[1:] for t in flags) or "errexit" in body[1:]) and out["errexit_at"] is None:
                out["errexit_at"] = n
            continue
        if out["word"] is None:
            out["word"] = _word(body[0])
        if os.path.basename(body[0]) == "git":
            sub, cdir = _git_sub(body)
            if sub == "commit":
                out["commit"] = True
                if cdir:
                    out["commit_dir"] = _expand(cdir, d or cwd, home)
            elif sub == "push":
                out["push"] = True
            if out["word"] == "git" and cdir and out["dir"] is None:
                nd = _expand(cdir, d or cwd, home)
                if nd:
                    out["dir"] = os.path.normpath(nd)
    return out


def _gitdir(wt_path):
    dotgit = os.path.join(wt_path, ".git")
    if os.path.isdir(dotgit):
        return dotgit
    try:
        with open(dotgit, encoding="utf-8") as f:
            line = f.read(4096).strip()
    except OSError:
        return None
    if line.startswith("gitdir:"):
        g = line[7:].strip()
        return g if os.path.isabs(g) else os.path.normpath(os.path.join(wt_path, g))
    return None


def commit_subject(wt_path, now):
    """그 작업 트리 HEAD 기록(logs/HEAD)의 마지막 줄이 방금 생긴 커밋이면 그 제목 한 줄. 이름 · 메일은 읽지 않는다(탭 뒤 글만)."""
    gd = _gitdir(wt_path)
    if not gd:
        return None
    try:
        with open(os.path.join(gd, "logs", "HEAD"), "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 8192))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    lines = [x for x in tail.split("\n") if x.strip()]
    if not lines:
        return None
    head, _, msg = lines[-1].partition("\t")
    parts = head.split()
    try:
        when = int(parts[-2])
    except (IndexError, ValueError):
        return None
    if now - when > COMMIT_FRESH_SEC:
        return None
    if not msg.startswith("commit"):
        return None
    _, _, subj = msg.partition(": ")
    subj = subj.strip()
    return subj or None                  # 자르기는 short_text 가 가린 뒤에


def _target(ti):
    for k in FILE_KEYS:
        v = ti.get(k)
        if isinstance(v, str) and v:
            return v
    return None


def _maybe_secret(s):
    """아래 가림 규칙이 하나라도 걸릴 수 있는 글인지(넉넉하게). 모든 규칙은 숫자 · `@ : = / ~ $` · 16자 넘는 낱말 · bearer 가운데 하나가 있어야 걸린다."""
    low = s.lower()
    return any(c.isdigit() or c in "@:=/~$" for c in s) or any(len(w) >= 16 for w in s.split()) or "bearer" in low or "begin" in low


def short_text(v, home=None, limit=DESC_MAX):
    """사람이 읽는 짧은 글 → 한 줄 · 가림 · 상한(비면 None). 가림은 저장소 공용 textutil.mask + 여기서만 더 엄하게:
    `password=…` 처럼 이름 붙은 짧은 값 · 글자와 숫자가 섞인 긴 덩어리 · 홈 아래 경로(끝 이름만)."""
    if not isinstance(v, str):
        return None
    s = "".join(c for c in " ".join(v[:DESC_READ].split()) if c.isprintable())
    if not s:
        return None
    if not _maybe_secret(s):         # 거의 모든 설명 글 — 정규식 모듈을 들이지 않는다(약 5ms)
        return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"
    import re
    from . import textutil
    s = textutil.mask(s).split("-----BEGIN", 1)[0]
    s = re.sub(r"(?i)((?:password|passwd|pwd|secret|token|credential|api[_ -]?key|access[_ -]?key|secret[_ -]?key|비밀번호|암호|비밀값|토큰)s?['\"]?\s*[:=]\s*)[!-~]{3,}",
               r"\1[비밀값 가림]", s)
    s = re.sub(r"(?i)\b(bearer|authorization:\s*basic)\s+[A-Za-z0-9_\-.=+/]{8,}", r"\1 [비밀값 가림]", s)
    s = re.sub(r"\b[0-9a-fA-F]{32,}\b|(?<![\w/.\-])(?=[\w\-+=]*[a-z])(?=[\w\-+=]*[A-Z])(?=[\w\-+=]*[0-9])[A-Za-z0-9_\-+=]{20,}", "[비밀값 가림]", s)
    roots = [r"/(?:Users|home)/[^/\s'\"`]+", r"~(?=/)", r"\$\{?HOME\}?"]
    if home and len(home) > 1:
        roots.insert(0, re.escape(home.rstrip("/")))
    s = re.sub(r"(?:%s)((?:/[^\s'\"`)\]」』]*)?)" % "|".join(roots), lambda m: m.group(1).rstrip("/").rsplit("/", 1)[-1] or "홈", s)
    s = " ".join(s.split())
    return (s if len(s) <= limit else s[:limit - 1].rstrip() + "…") or None


def _todo_now(ti):
    """할 일 목록 입력(TodoWrite todos: [{content, status, activeForm}]) → 지금 하는 항목의 글."""
    todos = ti.get("todos")
    for t in todos if isinstance(todos, list) else ():
        if isinstance(t, dict) and t.get("status") == "in_progress":
            return t.get("activeForm") or t.get("content")
    return None


def _todo_items(ti, home):
    """할 일 목록 입력 → [[상태, 글], …]. 비었거나 목록이 아니면 None."""
    todos = ti.get("todos")
    out = []
    for t in todos if isinstance(todos, list) else ():
        if isinstance(t, dict) and t.get("status") in TODO_STATES:
            s = short_text(t.get("content") or t.get("activeForm"), home, ITEM_MAX)
            if s:
                out.append([TODO_STATES[t["status"]], s])
        if len(out) >= ITEMS_MAX:
            break
    return out or None


def _first_line(v):
    """계획 글(마크다운)의 비지 않은 첫 줄 — 제목 표시(#)만 뗀다."""
    for line in v.splitlines() if isinstance(v, str) else ():
        if line.strip("# \t"):
            return line.strip("# \t")
    return None


def _names_path(text, root):
    """명령 글에 그 폴더(또는 그 안)의 절대 경로가 적혀 있는지 — `/a/b` 가 `/a/b-c` 에 걸리지 않게 바로 뒤 글자를 본다."""
    i = text.find(root) if root else -1
    while i >= 0:
        nxt = text[i + len(root):i + len(root) + 1]
        if not nxt or not (nxt.isalnum() or nxt in "-_."):
            return True
        i = text.find(root, i + 1)
    return False


def _roots(wt):
    return [r for r in (wt.get("path"), wt.get("real")) if r]


def _own_cwd(index, wt, start):
    """그 세션이 처음부터 이 작업 트리에서 켜졌는지(start = CLAUDE_PROJECT_DIR). 모르면 거짓."""
    return bool(start) and match(index, start)[0] is wt


def _only_named(index, wt, text):
    """명령에 이 작업 트리의 경로가 적혀 있고 다른 작업 트리의 경로는 없는지."""
    named = [w for w in index.get("worktrees") or () if any(_names_path(text, r) for r in _roots(w))]
    return named == [wt]


def _behind_wall(index, wt, text):
    """명령에 다른(비공개) 저장소의 경로가 적혀 있는지."""
    roots = [r for r in index.get("private") or () if isinstance(r, str)] if not wt.get("private") else []
    roots += [r for w in index.get("worktrees") or () if w.get("private") and w is not wt for r in _roots(w)]
    return any(_names_path(text, r) for r in roots)


def build(payload, index, now, home=None, start=None):
    """훅 입력(사전) → (진행 파일 이름, 한 줄 사전) — 기록하지 않을 호출이면 None."""
    if not isinstance(payload, dict):
        return None
    home = home or os.path.expanduser("~")
    tool = payload.get("tool_name")
    if not isinstance(tool, str) or not tool:
        return None
    ti = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
    failed = payload.get("hook_event_name") == "PostToolUseFailure"
    target = _target(ti)
    facts = None
    if target:
        if not os.path.isabs(target):
            target = os.path.join(cwd or home, target)
        base = target                 # 파일이 있는 곳이 정한다(작업 트리 밖 파일이면 기록하지 않음)
    elif tool == "Bash":
        cmd = ti.get("command") if isinstance(ti.get("command"), str) else ""
        facts = bash_facts(cmd, cwd, home)
        if facts["lost"]:
            return None
        base = facts["dir"] or cwd
    else:
        base = cwd
    wt, rel = match(index, base)
    if wt is None:
        return None
    if facts and _behind_wall(index, wt, cmd):
        return None
    if not target and not (facts and facts["dir"]) and not _own_cwd(index, wt, start) and not (facts and _only_named(index, wt, cmd)):
        return None                   # 빌려 온 cwd 뿐 — 누구의 일인지 모른다
    changes = wt.get("changes") or []
    if not changes:
        return None
    ch = changes[0]
    if rel and rel != ".":
        for c in changes:
            dd = (c.get("dir") or "").rstrip("/")
            if dd and (rel == dd or rel.startswith(dd + "/")):
                ch = c
                break
    ev = dict(stamp(now), tool=tool[:WORD_MAX])
    if failed:
        ev["fail"] = True
    if target:
        if rel and rel != ".":
            ev["what"] = rel[:WHAT_MAX]
            if rel.lower().endswith(MEDIA_EXT):
                ev["media"] = True
    elif tool == "Bash":
        if facts["word"]:
            ev["what"] = facts["word"]
        tr0 = payload.get("tool_response")
        if ti.get("run_in_background") is True or (isinstance(tr0, dict) and tr0.get("backgroundTaskId")):
            ev["bg"] = True              # 요청이 배경이었거나, 도중에 배경으로 넘어감(응답에 배경 작업 번호) — 끝 코드 모름
        elif failed:
            if payload.get("is_interrupt") is True:
                ev["int"] = True
            else:
                code = _exit_code(payload.get("error"))
                if code is not None:
                    ev["exit"] = code
        else:
            tr = payload.get("tool_response")
            if isinstance(tr, dict) and tr.get("interrupted") is True:
                ev["int"] = True
            else:
                ev["exit"] = 0
        runners = list(RUNNERS) + [r for r in (wt.get("tests") or []) if isinstance(r, str)]
        found = find_test(facts["segs"], runners, wt.get("path"))
        if found:
            ev["test"] = found[0]
            k = found[1]
            tx = None
            if k not in facts["subst"]:          # `echo $(pytest)` 는 바깥 명령의 끝 코드 — 모름
                pf = facts["pipefail_at"] is not None and facts["pipefail_at"] < k
                ee = facts["errexit_at"] is not None and facts["errexit_at"] < k
                tx = test_exit(facts["seps"], k, ev.get("exit"), pf, facts["safe_cd"], ee, facts["sets"])
            if tx is not None:
                ev["texit"] = tx         # 시험 조각의 끝 코드(셸 규칙으로 알 수 있을 때만)
        if facts["push"]:
            ev["push"] = True
        if facts["commit"] and not failed and not ev.get("bg"):
            cdir = facts["commit_dir"] or facts["dir"] or cwd
            cwt, _ = match(index, cdir)
            if cwt is not None:
                subj = short_text(commit_subject(cwt.get("path"), now), home)   # 커밋 제목도 가린 뒤 쓴다
                if subj:
                    ev["commit"] = subj
    elif tool in ("Agent", "Task"):
        st = ti.get("subagent_type")
        if isinstance(st, str) and st:
            ev["what"] = _word(st)
    say = short_text(ti.get("description"), home) if tool in DESC_TOOLS else None
    if say:
        ev["desc"] = say
    todo = short_text(_todo_now(ti), home)
    if todo:
        ev["todo"] = todo
    items = _todo_items(ti, home)
    if items:
        ev["items"] = items
    if tool == "ExitPlanMode" and not failed:
        plan = short_text(_first_line(ti.get("plan")), home, REPORT_MAX)
        if plan:
            ev["plan"] = plan
    at, aid = payload.get("agent_type"), payload.get("agent_id")
    if isinstance(at, str) and at:
        ev["agent"] = at[:WORD_MAX]
    if isinstance(aid, str) and aid:
        ev["aid"] = aid[:WORD_MAX]
    return ch.get("file") or file_name(ch.get("key") or ""), ev


def stamp(now):
    return {"t": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)) + _tz(now), "ts": round(now, 2)}


def _tz(now):
    off = time.localtime(now).tm_gmtoff or 0
    sign = "+" if off >= 0 else "-"
    off = abs(off)
    return "%s%02d:%02d" % (sign, off // 3600, (off % 3600) // 60)


def _exit_code(err):
    """PostToolUseFailure 의 error 첫 줄 「Exit code N」(Claude Code 가 쓰는 고정 꼴) → N."""
    if not isinstance(err, str) or not err.startswith("Exit code "):
        return None
    first = err.split("\n", 1)[0][len("Exit code "):].strip()
    return int(first) if first.lstrip("-").isdigit() else None


def append(path, ev):
    """한 줄 덧붙이기(파일 잠금 — 병렬 서브 에이전트의 훅이 함께 써도 줄이 섞이지 않게). 길어지면 최근 KEEP_LINES 줄(과 첫 움직임 · 계획 줄)만."""
    line = (json.dumps(ev, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    d = os.path.dirname(path)
    if not os.path.isdir(d):
        os.makedirs(d, mode=0o700, exist_ok=True)
    if os.name == "nt":          # Windows 에는 flock 이 없고 덧붙이기도 나뉘어 돈다 — 잠금 파일로 차례를 세운다
        from . import filelock
        with filelock.appending(path):
            _append(path, line)
    else:
        _append(path, line)


def _append(path, line):
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        try:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
        except (ImportError, OSError):
            fcntl = None
        os.write(fd, line)
        if os.fstat(fd).st_size > CHECK_BYTES:
            _trim(fd)
    finally:
        os.close(fd)


def _trim(fd):
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    while True:
        b = os.read(fd, 1 << 20)
        if not b:
            break
        chunks.append(b)
    data = b"".join(chunks)
    lines = data.splitlines(keepends=True)
    if len(lines) <= MAX_LINES:
        return
    # 첫 움직임(수집기의 문서 줄이 아닌 첫 줄 — 일을 시작한 때)과 계획 줄은 오래됐어도 남긴다. 긴 change 에서 처음 세운 계획이 사라지지 않게
    old = lines[:-KEEP_LINES]
    first = next((i for i, x in enumerate(old) if PLAN_MARKS[1] not in x), None)
    plan = [i for i, x in enumerate(old) if i != first and any(m in x for m in PLAN_MARKS)][-KEEP_PLAN:]
    keep = b"".join([old[i] for i in sorted(plan + ([first] if first is not None else []))] + lines[-KEEP_LINES:])
    os.ftruncate(fd, 0)
    os.lseek(fd, 0, os.SEEK_SET)
    os.write(fd, keep)


def prefilter(raw, index, home=None):
    """입력 글에 색인의 작업 트리 경로가 하나도 없으면 JSON 을 풀지 않고 끝낸다(작업 트리 밖 호출을 빠르게).
    명령이 `cd ~/…` · `cd $HOME/…` 로 들어가는 경우도 있어 홈 아래 작업 트리는 그 꼴로도 찾는다."""
    hp = (home.rstrip("/") + "/") if home else None
    for wt in index.get("worktrees") or ():
        for root in (wt.get("path"), wt.get("real")):
            if root:
                b = root.encode("utf-8")
                if b in raw or b.replace(b"\\", b"\\\\") in raw:
                    return True
                if hp and root.startswith(hp):
                    rel = root[len(hp):].encode("utf-8")
                    if b"~/" + rel in raw or b"$HOME/" + rel in raw or b"${HOME}/" + rel in raw:
                        return True
                name = os.path.basename(root.rstrip(os.sep)).encode("utf-8")
                if len(name) >= 3 and name in raw:
                    return True          # `cd ../<작업 트리>` 같은 상대 경로 — 끝 이름만 맞으면 풀어 보고 build 가 정한다
    return False


def run(raw, env=None, now=None):
    """훅 한 번: 표준 입력 바이트 → 쓴 줄(사전) 또는 None. 예외는 부르는 쪽(progress_hook)이 삼킨다."""
    env = os.environ if env is None else env
    d = progress_dir(env)
    index = load_index(d)
    home = env.get("HOME") or os.path.expanduser("~")
    if not index or not index.get("worktrees") or not raw or not prefilter(raw, index, home):
        return None
    payload = json.loads(raw.decode("utf-8", "replace"))
    now = time.time() if now is None else now
    got = build(payload, index, now, home=home, start=env.get("CLAUDE_PROJECT_DIR"))
    if not got:
        return None
    fname, ev = got
    if os.sep in fname or "/" in fname or not fname.endswith(SUFFIX):
        return None
    append(os.path.join(d, fname), ev)
    return ev
