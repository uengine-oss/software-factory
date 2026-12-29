"""스펙 문서(Spec Kit 의 spec.md 꼴)를 읽고, 꼴을 확인하고, 본 스펙에 합친다. (change spec-kit-constitution · 2026-12-27)

사람이 쓰는 문서는 Spec Kit 의 절과 차례 그대로다: User Scenarios & Testing(User Story N · Edge Cases) → Requirements(Functional
Requirements · Key Entities) → Success Criteria → Assumptions. openspec CLI 는 「### Requirement:」 밖의 글을 버리므로 이 꼴의 스펙은
CLI 대신 여기서 합친다. change 폴더와 archive 폴더의 자리는 OpenSpec 그대로다.

- 항목의 열쇠: 이야기 = User Story N · EC-001 · FR-001 · SC-001 · AS-001 · Key Entity 는 굵은 이름.
- 이미 있는 스펙을 고치는 change 는 건드리는 항목만 쓰고 [ADDED] · [MODIFIED] · [REMOVED] 를 붙인다. 새 스펙은 표시가 필요 없다.
- [ADDED] 의 번호를 그 사이 다른 change 가 썼으면 다음 번호로 옮기고, 그 문서 안에서 그 번호를 가리킨 글도 함께 바꾼다. 뺀 번호는 다시 쓰지 않는다.
- [MODIFIED] · [REMOVED] 는 옮겨 올 때의 지문(<!-- base:… -->)을 갖는다. 그 사이 본 스펙의 그 항목이 바뀌었으면 덮지 않고 멈춘다.
- 본 스펙의 항목에는 그것을 더하고 고친 change 의 이름이 남는다(<!-- 온 곳: a, b -->, v1.36). 합치는 도구만 쓰고, 델타에 있는 것은 읽고 버린다.
- 옛 꼴(### Requirement: 블록 · ## ADDED Requirements …)도 읽는다. 본 스펙과 델타가 모두 옛 꼴이면 부르는 쪽이 전처럼 openspec CLI 를 쓴다.
- 두 꼴이 섞인 본 스펙은 옛 요구사항을 글자 그대로 Requirements 끝에 두고, 그 앞에 머리글(LEGACY_HEAD) 하나를 쓴다. 머리글은 쓸 때마다 새로 만든다.
글의 뜻은 보지 않는다 — 머리 · 번호 · 표시 같은 꼴만 본다."""
import hashlib
import re

MARKS = ("ADDED", "MODIFIED", "REMOVED")
MARK = r"\[(ADDED|MODIFIED|REMOVED)\]"
STORY_RE = re.compile(r"^### User Story (\d+)\s*[-–—]\s*(.+?)\s*$")
PRIORITY_RE = re.compile(r"\(Priority:\s*(P\d)\)")
BULLET_RE = re.compile(r"^- \*\*(FR|SC|EC|AS)-(\d+)\b\s*([^*]*?)\*\*\s*(.*)$")
ENTITY_RE = re.compile(r"^- \*\*([^*]+?)\*\*\s*(.*)$")
FROM_RE = re.compile(r"\s+<!-- 온 곳: ([a-z0-9][\w.-]*(?:, [a-z0-9][\w.-]*)*) -->$")
BASE_RE = re.compile(r"\s*<!--\s*base:([0-9a-f]{8})\s*-->")
RETIRED_RE = re.compile(r"^<!-- 뺀 번호\(다시 쓰지 않음\): (.*?) -->$")
LEGACY_RE = re.compile(r"^### Requirement:\s*(.+?)\s*$")
LEGACY_DELTA_RE = re.compile(r"^## (ADDED|MODIFIED|REMOVED|RENAMED) Requirements\s*$", re.I)
META_RE = re.compile(r"^\*\*(Feature Branch|Created|Status|Input)\*\*:")
CLARIFY_RE = re.compile(r"\[NEEDS CLARIFICATION:\s*(.+?)\]", re.S)
# 갈래: 이름 · 큰 절 · 작은 절 · 번호 앞말
KINDS = (("story", "User Scenarios & Testing", None), ("edge", "User Scenarios & Testing", "Edge Cases"),
         ("fr", "Requirements", "Functional Requirements"), ("entity", "Requirements", "Key Entities"),
         ("sc", "Success Criteria", "Measurable Outcomes"), ("as", "Assumptions", None))
CODE = {"edge": "EC", "fr": "FR", "sc": "SC", "as": "AS"}
KIND_OF = {v: k for k, v in CODE.items()}
TOPS = tuple(dict.fromkeys(k[1] for k in KINDS))
NONE_RE = re.compile(r"^- 해당 없음\s*[-–—:]\s*\S")
CLARIFY_MAX = 3
LEGACY_HEAD = "옛 양식의 요구사항"
LEGACY_NOTE = "> 양식을 바꾸기 전에 쓴 요구사항이다. 위에 적은 것과 똑같이 지금도 지켜야 한다."
SUBS = {k[2] for k in KINDS if k[2]} | {LEGACY_HEAD}


class SpecError(Exception):
    """합칠 수 없음 — 사람이 읽을 까닭."""


def plain_head(s):
    """절 이름에서 Spec Kit 의 안내(*(mandatory)* 등)를 뗀다."""
    return re.sub(r"\s*\*\(.*?\)\*\s*$", "", s).strip()


def digest(item):
    """항목의 지문 — 바꿔 넣을 때 덮이는 것(제목 · 우선순위 · 묶음 · 본문)을 모두 잰다."""
    t = "\n".join([item["title"], item["priority"] or "", item["group"]] + [x.rstrip() for x in item["text"].strip().splitlines()])
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:8]


def _lines(text):
    """(줄, 울타리 안인지) — 코드 울타리 안의 머리는 머리로 보지 않는다."""
    fence = False
    for ln in (text or "").replace("\r\n", "\n").split("\n"):
        mark = ln.lstrip().startswith("```")
        yield ln, fence or mark
        if mark:
            fence = not fence


def is_story(text):
    """이 꼴의 문서인가 — 큰 절의 이름으로만 본다. 옛 본 스펙(## Purpose · ## Requirements + ### Requirement:)은 아니다."""
    heads = [plain_head(x[3:]) for x, f in _lines(text) if not f and x.startswith("## ")]
    subs = [plain_head(x[4:]) for x, f in _lines(text) if not f and x.startswith("### ")]
    return any(h in heads for h in ("User Scenarios & Testing", "Success Criteria", "Assumptions")) or "Functional Requirements" in subs


def parse(text):
    """글 → {"title", "titleMark", "intro", "items": [{kind,id,title,priority,group,mark,base,text}], "legacy", "ops", "extra", "none", "retired"}."""
    d = {"title": "", "titleMark": None, "intro": "", "items": [], "legacy": [], "ops": [], "extra": [], "none": set(), "retired": set(), "stray": []}
    top = sub = op = None
    cur, group, intro = None, "", []

    def start(item):
        nonlocal cur
        cur = dict({"mark": None, "base": None, "group": "", "title": "", "priority": None, "from": source}, **item)
        d["items"].append(cur)

    for ln, fenced in _lines(text):
        s, source = ln.rstrip(), []
        m = FROM_RE.search(s) if not fenced and s.startswith(("- **", "### User Story ")) else None
        if m:
            s, source = s[:m.start()], m.group(1).split(", ")
        if not fenced:
            m = RETIRED_RE.match(s)
            if m:
                d["retired"].update(m.group(1).split())
                continue
            if s.startswith("# ") and not d["title"]:
                m = re.search(r"\s*" + MARK + r"$", s)
                d["title"], d["titleMark"] = (s[2:m.start()] if m else s[2:]).strip(), m.group(1) if m else None
                continue
            m = LEGACY_DELTA_RE.match(s)
            if m:
                top, sub, op, cur = "delta", None, m.group(1).upper(), None
                d["ops"].append({"op": op, "name": None, "text": ""})
                continue
            if s.startswith("## "):
                top, sub, cur, group = plain_head(s[3:]), None, None, ""
                if top not in TOPS:
                    d["extra"].append({"title": s[3:].strip(), "text": ""})
                continue
        if top is None:
            if not META_RE.match(s):
                intro.append(s)
            continue
        if top == "delta":
            m = None if fenced else LEGACY_RE.match(s)
            if m:
                d["ops"].append({"op": op, "name": m.group(1), "text": s})
            else:
                d["ops"][-1]["text"] += ("\n" if d["ops"][-1]["text"] else "") + s
            continue
        if top not in TOPS:
            d["extra"][-1]["text"] += s + "\n"
            continue
        if not fenced:
            m = LEGACY_RE.match(s) if top == "Requirements" else None
            if m:
                cur, sub = {"name": m.group(1), "text": s}, "legacy"
                d["legacy"].append(cur)
                continue
            m = STORY_RE.match(s) if top == "User Scenarios & Testing" else None
            if m:
                head, base = _base(m.group(2))
                k = re.search(r"\s*" + MARK, head)
                p = PRIORITY_RE.search(head)
                title = PRIORITY_RE.sub("", re.sub(r"\s*" + MARK, "", head)).strip()
                start({"kind": "story", "id": "US%d" % int(m.group(1)), "title": title, "priority": p.group(1) if p else None,
                       "mark": k.group(1) if k else None, "base": base, "text": ""})
                sub = "story"
                continue
            if s.startswith("### "):
                sub, cur, group = plain_head(s[4:]), None, ""
                if sub not in SUBS:                          # 모르는 머리 — 버리지 않고 알린다
                    d["stray"].append(s)
                continue
            if sub == LEGACY_HEAD and s.startswith(">"):     # 머리글의 안내 — render 가 다시 쓴다
                continue
            if s.strip() == "---" and sub != "legacy":
                continue
            kind = next((k for k, t, b in KINDS if k != "story" and t == top and (b == sub or (k == "as" and sub is None) or (k == "sc" and sub is None))), None)
            if kind and s.startswith("- "):
                if NONE_RE.match(s):
                    d["none"].add(kind)
                    cur = None
                    continue
                m = BULLET_RE.match(s)
                if m and KIND_OF[m.group(1)] == kind:
                    rest, base = _base(m.group(4))
                    k = re.match(MARK + r"\s*", rest)
                    body = rest[k.end():] if k else rest
                    start({"kind": kind, "id": "%s-%03d" % (m.group(1), int(m.group(2))), "title": m.group(3).strip(), "group": group,
                           "mark": k.group(1) if k else None, "base": base, "text": re.sub(r"^:\s*", "", body)})
                    continue
                m = ENTITY_RE.match(s) if kind == "entity" else None
                if m:
                    rest, base = _base(m.group(2))
                    k = re.match(MARK + r"\s*", rest)
                    start({"kind": kind, "id": m.group(1).strip(), "mark": k.group(1) if k else None, "base": base,
                           "text": re.sub(r"^:\s*", "", rest[k.end():] if k else rest)})
                    continue
                d["stray"].append(s)
                cur = None
                continue
            if kind == "fr" and re.match(r"^\*\*[^*]+\*\*$", s.strip()):
                group, cur = s.strip()[2:-2], None
                continue
        if cur is not None:
            cur["text"] += ("\n" if cur["text"] or cur.get("kind") == "story" else "") + s
        elif s.strip():
            d["stray"].append(s)
    d["intro"] = "\n".join(intro).strip()
    for x in d["items"] + d["legacy"]:
        x["text"] = x["text"].strip()
    d["ops"] = [dict(x, text=x["text"].strip()) for x in d["ops"] if x["name"] or x["op"] == "RENAMED"]
    for x in d["extra"]:
        x["text"] = x["text"].strip()
    return d


def _base(s):
    m = BASE_RE.search(s)
    return (BASE_RE.sub("", s), m.group(1)) if m else (s, None)


def of(d, kind):
    return [x for x in d["items"] if x["kind"] == kind]


def label(item):
    return "User Story %s" % item["id"][2:] if item["kind"] == "story" else item["id"]


def render_item(x, mark=False):
    tail = (" [%s]" % x["mark"] if mark and x.get("mark") else "")
    base = " <!-- base:%s -->" % x["base"] if mark and x.get("base") else ""
    if not mark and x.get("from"):                           # 본 스펙에만 — 항목의 첫 줄 끝
        first, _, rest = render_item(dict(x, **{"from": []})).partition("\n")
        return "%s <!-- 온 곳: %s -->%s" % (first, ", ".join(x["from"]), "\n" + rest if rest else "")
    if x["kind"] == "story":
        return "### User Story %s - %s%s%s%s\n\n%s" % (x["id"][2:], x["title"], " (Priority: %s)" % x["priority"] if x["priority"] else "", tail, base, x["text"])
    head = "- **%s%s**%s" % (x["id"], " " + x["title"] if x["title"] else "", tail)
    if x["kind"] == "edge" and x["title"]:
        return "%s %s%s" % (head, x["text"], base)
    return "%s: %s%s" % (head, x["text"], base) if "\n" not in x["text"] or not base else "%s:%s %s" % (head, base, x["text"])


def render(d, mark=False):
    """읽은 것 → 글. 절의 차례는 늘 Spec Kit 의 차례다."""
    out = ["# " + d["title"] + (" [%s]" % d["titleMark"] if mark and d["titleMark"] else "")]
    if d["intro"]:
        out.append(d["intro"])
    purpose = [x for x in d["extra"] if x["title"] == "Purpose"]
    out += ["## Purpose\n\n" + x["text"] for x in purpose]
    for top in TOPS:
        body = []
        for kind, t, sub in KINDS:
            xs = of(d, kind) if t == top else []
            if not xs:
                continue
            if sub:
                body.append("### " + sub)
            if kind == "story":
                body.append("\n\n---\n\n".join(render_item(x, mark) for x in xs))
                continue
            groups = list(dict.fromkeys(x["group"] for x in xs))
            for g in groups:
                if g:
                    body.append("**%s**" % g)
                body.append("\n".join(render_item(x, mark) for x in xs if x["group"] == g))
        if top == "Requirements" and d["legacy"]:
            body += (["### " + LEGACY_HEAD, LEGACY_NOTE] if d["items"] else []) + [x["text"] for x in d["legacy"]]
        if body:
            out.append("## " + top)
            out += body
    out += ["## %s\n\n%s" % (x["title"], x["text"]) for x in d["extra"] if x["title"] != "Purpose"]
    if d["retired"]:
        out.append("<!-- 뺀 번호(다시 쓰지 않음): %s -->" % " ".join(sorted(d["retired"])))
    return "\n\n".join(x.strip("\n") for x in out if x.strip()) + "\n"


# ---- 꼴 확인 ------------------------------------------------------------------------------------------------

def example(kind, id_, mark="ADDED"):
    """표시를 바르게 쓴 줄의 예."""
    return {"story": "`### User Story %s - 제목 (Priority: P2) [%s]`" % (id_[2:], mark), "edge": "`- **%s 무엇이라면?** [%s] …`" % (id_, mark)}.get(
        kind, "`- **%s** [%s]: …`" % (id_, mark))


def misplaced(x):
    """읽히지 않는 자리에 쓴 표시(굵은 글씨 안 · 쌍점 뒤 · 줄 끝 · 소문자) → "ADDED" 등. 없으면 None. `코드` 안의 것은 글로 본다."""
    if x["mark"]:
        return None
    first = re.sub(r"`[^`]*`", "", x["text"].split("\n")[0]) if x["kind"] != "story" else ""
    m = re.search(MARK, x["title"] or x["id"], re.I) or re.match(r"\W*?" + MARK, first, re.I) or re.search(MARK + r"\W*$", first, re.I)
    return m.group(1).upper() if m else None


def _stray_hint(s):
    """꼴이 틀린 줄에 붙일 예."""
    m, k = re.search(r"\b(FR|SC|EC|AS)-(\d+)", s), re.search(MARK, s, re.I)
    u = re.match(r"### User Story (\d+)", s)
    if u:
        return " — 예: " + example("story", "US" + u.group(1), k.group(1).upper() if k else "ADDED")
    return " — 예: " + example(KIND_OF[m.group(1)], "%s-%03d" % (m.group(1), int(m.group(2))), k.group(1).upper()) if m and k else ""


def check(text, main=None):
    """델타 글(과 지금 본 스펙) → [고칠 것]. 비면 합칠 수 있는 꼴이다."""
    d, bad = parse(text), []
    m = parse(main) if main else None
    have = {(x["kind"], x["id"]): x for x in m["items"]} if m else {}
    seen = set()
    if not d["title"]:
        bad.append("맨 위 제목(# Feature Specification: …)이 없음")
    if not d["items"] and not d["ops"]:
        bad.append("항목이 하나도 없음")
    for x in d["items"]:
        k = (x["kind"], x["id"])
        if k in seen:
            bad.append("%s 이 두 번 나옴" % label(x))
        seen.add(k)
        wrong = misplaced(x)
        if wrong:
            name = re.sub(r"\s*" + MARK, "", x["id"], flags=re.I) if x["kind"] == "entity" else x["id"]
            bad.append("%s 의 표시 [%s] 가 읽히지 않는 자리에 있음 — 이렇게 쓴다: %s" % (label(dict(x, id=name)), wrong, example(x["kind"], name, wrong)))
        elif m is not None:
            old = have.get(k)
            if not x["mark"]:
                bad.append("%s 에 표시가 없음 — 본 스펙이 이미 있으므로 [ADDED] · [MODIFIED] · [REMOVED] 가운데 하나를 붙인다. 예: %s" % (
                    label(x), example(x["kind"], x["id"])))
            elif x["mark"] != "ADDED" and not old:
                bad.append("%s [%s] — 본 스펙에 그 항목이 없음" % (label(x), x["mark"]))
            elif x["mark"] != "ADDED" and not x["base"]:
                bad.append("%s [%s] 에 옮겨 온 지문이 없음 — tools/spec.py stamp 로 넣는다" % (label(x), x["mark"]))
            elif x["mark"] != "ADDED" and x["base"] != digest(old):
                bad.append("%s — 옮겨 온 뒤 본 스펙의 그 항목이 바뀜. 지금 글을 읽고 다시 고친 뒤 stamp" % label(x))
        elif x["mark"] in ("MODIFIED", "REMOVED"):
            bad.append("%s [%s] — 본 스펙이 아직 없음" % (label(x), x["mark"]))
        if x["mark"] == "REMOVED":
            if not x["text"]:
                bad.append("%s [REMOVED] 에 까닭이 없음" % label(x))
            continue
        if not x["text"]:
            bad.append("%s 의 글이 비었음" % label(x))
        if x["kind"] == "story":
            miss = [n for n, ok in (("(Priority: P1)", x["priority"]), ("**Why this priority**", "**Why this priority**:" in x["text"]),
                                    ("**Independent Test**", "**Independent Test**:" in x["text"]),
                                    ("**Acceptance Scenarios**", "**Acceptance Scenarios**:" in x["text"])) if not ok]
            if miss:
                bad.append("%s 에 빠짐: %s" % (label(x), " · ".join(miss)))
            acc = x["text"].split("**Acceptance Scenarios**:", 1)[-1]
            for n, s in re.findall(r"(?ms)^(\d+)\. (.*?)(?=^\d+\. |\Z)", acc):
                lack = [w for w in ("**Given**", "**When**", "**Then**") if w not in s]
                if lack:
                    bad.append("%s 의 시나리오 %s 에 빠짐: %s" % (label(x), n, " · ".join(lack)))
            if not re.search(r"(?m)^1\. ", acc):
                bad.append("%s 에 시나리오가 없음" % label(x))
    if d["items"]:
        for kind, name in (("edge", "Edge Cases"), ("as", "Assumptions")):
            if not of(d, kind) and kind not in d["none"]:
                bad.append("%s 가 비었음 — 항목을 쓰거나 「- 해당 없음 — 까닭」" % name)
        if m is None:
            bad += ["%s 가 없음" % n for k, n in (("story", "User Story"), ("fr", "Functional Requirements"), ("sc", "Success Criteria")) if not of(d, k)]
    n = len(CLARIFY_RE.findall(text))
    if n > CLARIFY_MAX:
        bad.append("[NEEDS CLARIFICATION] 이 %d개 — %d개까지. 나머지는 지금 동작을 Assumptions 에" % (n, CLARIFY_MAX))
    bad += ["번호가 없거나 꼴이 틀린 줄: %s%s" % (s[:80], _stray_hint(s)) for s in d["stray"]]
    bad += ["옛 양식의 요구사항은 「## ADDED Requirements」 같은 절 아래에 쓴다: %s" % x["name"] for x in d["legacy"]]
    return bad


def assumptions(text):
    """PO 가 먼저 볼 것: [{"id", "text", "mark"}] 과 [물음]."""
    d = parse(text)
    return ([{"id": x["id"], "text": " ".join(x["text"].split()), "mark": x["mark"]} for x in of(d, "as") if x["mark"] != "REMOVED"],
            [" ".join(q.split()) for q in CLARIFY_RE.findall(text)])


# ---- 합치기 -------------------------------------------------------------------------------------------------

def stamp(text, main):
    """[MODIFIED] · [REMOVED] 가운데 지문이 없는 항목에 지금 본 스펙의 지문을 넣은 글. 항목 줄만 바꾸고 나머지는 그대로."""
    d, m = parse(text), {(x["kind"], x["id"]): x for x in parse(main)["items"]}
    lines = text.split("\n")
    for x in d["items"]:
        old = m.get((x["kind"], x["id"]))
        if x["mark"] not in ("MODIFIED", "REMOVED") or x["base"] or not old:
            continue
        for i, ln in enumerate(lines):
            y = parse("# x\n\n## %s\n\n%s%s" % (next(t for k, t, _ in KINDS if k == x["kind"]),
                      "### %s\n\n" % next(b for k, _, b in KINDS if k == x["kind"]) if x["kind"] not in ("story", "as") else "", ln))["items"]
            if y and (y[0]["kind"], y[0]["id"], y[0]["mark"]) == (x["kind"], x["id"], x["mark"]):
                lines[i] = ln.rstrip() + " <!-- base:%s -->" % digest(old)
                break
    return "\n".join(lines)


def _number(id_):
    return int(re.search(r"\d+$", id_).group())


def _renumber(d, m):
    """더하는 항목의 번호가 이미 쓰였으면 다음 번호로 → {옛: 새}."""
    moved = {}
    for kind in ("story", "edge", "fr", "sc", "as"):
        used = {x["id"] for x in of(m, kind)} | {r for r in m["retired"] if (r.startswith("US") if kind == "story" else r.startswith(CODE[kind]))}
        mine = [x for x in of(d, kind) if x["mark"] in (None, "ADDED")]
        top = max([_number(i) for i in used | {x["id"] for x in of(d, kind)}] or [0])
        for x in mine:
            if x["id"] in used:
                top += 1
                moved[x["id"]] = "US%d" % top if kind == "story" else "%s-%03d" % (CODE[kind], top)
    if not moved:
        return moved
    refs = {("User Story " + k[2:] if k.startswith("US") else k): ("User Story " + v[2:] if v.startswith("US") else v) for k, v in moved.items()}
    pat = re.compile("|".join(r"%s(?!\d)" % re.escape(k) for k in sorted(refs, key=len, reverse=True)))
    for x in d["items"]:
        if x["mark"] in (None, "ADDED"):
            x["id"] = moved.get(x["id"], x["id"])
        x["text"], x["title"] = (pat.sub(lambda g: refs[g.group()], x[f]) for f in ("text", "title"))
    return moved


def renames(text):
    """RENAMED 절의 글 → [(옛 제목, 새 제목)]."""
    return re.findall(r"FROM:\s*`?### Requirement:\s*(.+?)`?\s*\n\s*-?\s*TO:\s*`?### Requirement:\s*(.+?)`?\s*(?:\n|$)", text)


def _legacy(m, ops):
    names = lambda: [x["name"] for x in m["legacy"]]
    for x in ops:
        if x["op"] == "RENAMED":
            for a, b in renames(x["text"]):
                if a not in names() or b in names():
                    raise SpecError("RENAMED — 본 스펙에 옛 제목이 없거나 새 제목이 이미 있음: %s" % a)
                old = m["legacy"][names().index(a)]
                old["name"], old["text"] = b, old["text"].replace("### Requirement: " + a, "### Requirement: " + b, 1)
    for x in ops:
        if x["op"] == "RENAMED":
            continue
        i = names().index(x["name"]) if x["name"] in names() else None
        if x["op"] == "ADDED":
            if i is not None:
                raise SpecError("ADDED — 본 스펙에 이미 있음: %s" % x["name"])
            m["legacy"].append({"name": x["name"], "text": x["text"]})
        elif i is None:
            raise SpecError("%s — 본 스펙에 없음: %s" % (x["op"], x["name"]))
        elif x["op"] == "REMOVED":
            del m["legacy"][i]
        else:
            m["legacy"][i]["text"] = x["text"]


def merge(text, main=None, cap="", change="", known=None):
    """델타 글 + 본 스펙(없으면 None) → (새 본 스펙, {옛 번호: 새 번호}). 합칠 수 없으면 SpecError.
    change = 합치는 change 의 이름(더하고 바꾼 항목의 「온 곳」에 남긴다) · known(항목 열쇠) = 「온 곳」이 아직 없는 본 스펙 항목의 앞선 change 들."""
    if is_story(text):
        bad = check(text, main)
        if bad:
            raise SpecError(" · ".join(bad[:4]) + (" · 외 %d" % (len(bad) - 4) if len(bad) > 4 else ""))
    d = parse(text)
    if main is None:
        m = {"title": d["title"] or cap, "titleMark": None, "intro": d["intro"], "items": [], "legacy": [], "extra": [], "retired": set()}
    else:
        m = parse(main)
        if m["stray"]:
            raise SpecError("본 스펙에 번호가 없거나 모르는 줄이 있음(합치면 사라짐): %s" % m["stray"][0][:80])
        if d["titleMark"] == "MODIFIED":
            m["title"], m["intro"] = d["title"], d["intro"]
    for x in m["extra"]:                                     # openspec CLI 가 남긴 자리 글은 소개로 채운다
        if x["title"] == "Purpose" and x["text"].startswith("TBD - created by archiving change") and d["intro"]:
            x["text"] = d["intro"]
    moved = _renumber(d, m)
    _legacy(m, d["ops"])
    for x in d["items"]:
        mark, x = x["mark"] or "ADDED", dict(x, mark=None, base=None, **{"from": [change] if change else []})
        at = next((i for i, y in enumerate(m["items"]) if (y["kind"], y["id"]) == (x["kind"], x["id"])), None)
        if mark == "ADDED":
            if at is not None:
                raise SpecError("%s [ADDED] — 본 스펙에 이미 있음" % label(x))
            m["items"].append(x)
        elif mark == "MODIFIED":
            old = m["items"][at]
            was = old["from"] or (known(x["id"]) if known else [])
            m["items"][at] = dict(x, group=x["group"] or old["group"], **{"from": [n for n in was if n != change] + x["from"]})
        else:
            del m["items"][at]
            if x["kind"] != "entity":
                m["retired"].add(x["id"])
    known = {x["title"]: x for x in m["extra"]}
    for x in d["extra"]:
        if x["title"] in known and x["title"] != "Purpose":
            known[x["title"]]["text"] = x["text"]
        elif x["title"] not in known:
            m["extra"].append(dict(x))
    return render(m), moved
