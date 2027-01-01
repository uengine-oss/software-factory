"""Mermaid 그림의 뼈대(요소 id · 이름표 · 간선)와 설명 계획(단계) 확인 — 표준 라이브러리만(bin/say 가 시스템 python3 3.9 로 부름).

그림 무대의 실시간 포커스는 「설명 계획(단계마다 말 한 대목 + 강조할 그림 요소 id)」을 먼저 받고 단계마다 말하며 강조한다.
엔진(또는 오케스트레이터)이 계획을 쓰려면 그림 요소의 id 를 알아야 하므로, 화면 본문(마크다운)에 든 Mermaid 원문에서
요소 id 를 뽑아 엔진에 짧은 목록으로 준다(그림 코드 전체를 다시 넘기지 않음 — 11-2 「화면 본문은 엔진을 거치지 않는다」).
계획의 id 는 그림 원문 그대로 쓴다 — 브라우저(web/focus.js)가 Mermaid 가 그린 SVG 에서 같은 id 를 찾는다.

id 쓰는 법(focus 칸)
- 흐름도(flowchart · graph): 노드 id(`GW`), 묶음(subgraph) id(`Mac`), 간선 `A-->B`(화살표 모양은 상관없음 · 거꾸로 써도 찾음,
  같은 두 노드 사이 두 번째 간선은 `A-->B#2`)
- 순서도(sequenceDiagram): 참여자 id(`P`), 메시지 `msg:3`(위에서 세 번째 화살표)
- 클래스도(classDiagram) · 상태도(stateDiagram): 클래스 · 상태 이름, 관계 `A-->B`
한 화면에 그림이 여럿이면 그림마다 번호(index — 0 부터)와 바로 앞 머리글(title)을 붙여 모두 넘기고, 계획은 그중 하나(diagram)를 고른다.
이것은 그림 문법을 읽는 것이지 사람 말의 뜻을 판단하는 것이 아니다(뜻 판단 규칙 없음 — 어느 그림인지는 엔진이 고름).
"""
from __future__ import annotations

import re
from typing import Any

MAX_STEPS = 12
MAX_SAY = 300
MAX_FOCUS = 12
MAX_ID = 80
ENGINE_MAX_NODES = 60
ENGINE_MAX_LABEL = 40
MAX_DIAGRAMS = 6  # 한 화면에서 엔진에 넘기는 그림 수

_FENCE = re.compile(r"^```\s*mermaid\s*\n(.*?)^```", re.S | re.M)
_HEAD = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
_ID = r"[A-Za-z0-9_](?:[A-Za-z0-9_.\-]*[A-Za-z0-9_])?"
# 흐름도 화살표: 앞 <, 몸(-- · == · -. · ~~~), 끝 > o x. 「-- 글 -->」 꼴도 받는다.
_ARROW = re.compile(r"\s*(<)?(?:(--|==)\s+([^-=>|]+?)\s+)?(-{2,}|={2,}|-\.+-|~{3,})(>|o|x)?(?:\|([^|]*)\|)?\s*")
_SHAPES = (("(((", ")))"), ("((", "))"), ("([", "])"), ("[[", "]]"), ("[(", ")]"), ("{{", "}}"), ("[/", "/]"), ("[\\", "\\]"),
           ("[/", "\\]"), ("[\\", "/]"), ("[", "]"), ("(", ")"), ("{", "}"), (">", "]"))
_SKIP = ("%%", "classDef ", "class ", "style ", "linkStyle ", "click ", "direction ", "accTitle", "accDescr")


def mermaid_blocks(md: str) -> list[str]:
    """마크다운에 든 ```mermaid 코드 블록 원문들(차례대로)."""
    return [m.group(1).strip("\n") for m in _FENCE.finditer(md or "")]


def diagram_blocks(md: str) -> list[dict]:
    """마크다운에 든 그림들 — [{src, title}] 차례대로(MAX_DIAGRAMS 까지). title 은 그 그림 바로 앞의 머리글.
    한 화면(설계 「그림」 절처럼)에 그림이 여럿이면 엔진이 그중 하나를 골라 설명한다(V-1219-08 — 첫 그림만 주어 둘째 그림인
    순서도를 설명 계획으로 쓸 수 없었음)."""
    md = md or ""
    out: list[dict] = []
    for m in _FENCE.finditer(md):
        title = ""
        for ln in reversed(md[: m.start()].splitlines()):
            h = _HEAD.match(ln)
            if h:
                title = _clean_label(h.group(1))
                break
        out.append({"src": m.group(1).strip("\n"), "title": title})
        if len(out) >= MAX_DIAGRAMS:
            break
    return out


def last_stage_diagram(items: list[dict]) -> dict | None:
    """앞 연결의 대화 기록(history.py)에서 무대에 남은 마지막 그림 {src, title} — 화면은 기록을 다시 그릴 때 화면 본문 · 알림의
    첫 그림과 설명 계획의 그림을 차례로 무대에 기억해 두고 마지막 것을 「그림 다시 열기」로 둔다(app.js replayItem). 그 그림을
    앞단도 알아야 새로 고친 뒤 「크게 보여 줘」(stage_view)에 「그림이 없어요」라고 하지 않는다. 없으면 None."""
    for it in reversed(items or []):
        t = it.get("type")
        if t == "plan" and (it.get("src") or "").strip():
            return {"src": it["src"].strip(), "title": it.get("diagram_title") or it.get("title") or ""}
        if t in ("doc", "notice") and it.get("md"):
            blocks = diagram_blocks(str(it["md"]))
            if blocks:
                return {"src": blocks[0]["src"], "title": it.get("title") or blocks[0]["title"]}
    return None


def _clean_label(s: str) -> str:
    s = (s or "").strip().strip('"').strip("`")
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return " ".join(s.split())


def _take_shape(line: str, i: int) -> tuple[str, int]:
    """line[i:] 이 모양 괄호로 시작하면 (이름표, 끝 다음 자리). 따옴표 안의 괄호는 건너뛴다."""
    for op, cl in _SHAPES:
        if line.startswith(op, i):
            j = i + len(op)
            quoted = False
            while j < len(line):
                if line[j] == '"':
                    quoted = not quoted
                elif not quoted and line.startswith(cl, j):
                    return _clean_label(line[i + len(op):j]), j + len(cl)
                j += 1
            return _clean_label(line[i + len(op):]), len(line)
    return "", i


def _flow_nodes(line: str, nodes: dict, order: list, edges: list, pair_count: dict) -> None:
    """흐름도 한 줄: `A["x"] -->|l| B & C --> D` — 노드와 간선을 모은다."""
    i, n = 0, len(line)
    prev: list[str] = []
    pending: tuple[str, str] | None = None  # (간선 이름표, 화살표 모양) — 다음 노드 무리를 기다림
    while i < n:
        group: list[str] = []
        while True:
            m = re.match(r"\s*(" + _ID + r")", line[i:])
            if not m:
                return
            nid = m.group(1)
            i += m.end()
            label, i = _take_shape(line, i)
            m2 = re.match(r":::[A-Za-z0-9_\-]+", line[i:])
            if m2:
                i += m2.end()
            if nid not in nodes:
                nodes[nid] = label or nid
                order.append(nid)
            elif label and nodes[nid] == nid:
                nodes[nid] = label
            group.append(nid)
            m3 = re.match(r"\s*&\s*", line[i:])
            if not m3:
                break
            i += m3.end()
        if pending is not None:
            for a in prev:
                for b in group:
                    k = (a, b)
                    pair_count[k] = pair_count.get(k, 0) + 1
                    eid = f"{a}-->{b}" + (f"#{pair_count[k]}" if pair_count[k] > 1 else "")
                    edges.append({"id": eid, "from": a, "to": b, "label": _clean_label(pending[0])})
        prev, pending = group, None
        am = _ARROW.match(line, i)
        if not am or am.end() == i:
            return
        pending = (am.group(6) or am.group(3) or "", am.group(4))
        i = am.end()


def outline(src: str) -> dict[str, Any]:
    """Mermaid 원문 → {kind, nodes:[{id, label}], edges:[{id, from, to, label}], groups:[{id, label}], messages:[{id, label}]}."""
    lines = [ln.strip() for ln in (src or "").splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("%%")]
    if not lines:
        return {"kind": "empty", "nodes": [], "edges": [], "groups": [], "messages": []}
    head = lines[0].split()[0]
    nodes: dict[str, str] = {}
    order: list[str] = []
    edges: list[dict] = []
    groups: list[dict] = []
    messages: list[dict] = []
    pair_count: dict = {}
    if head in ("flowchart", "graph"):
        kind = "flowchart"
        for ln in lines[1:]:
            if ln.startswith(_SKIP) or ln == "end":
                continue
            if ln.startswith("subgraph"):
                rest = ln[len("subgraph"):].strip()
                m = re.match(_ID, rest)
                if m:
                    label, _ = _take_shape(rest, m.end())
                    gid = m.group(0)
                else:  # 「subgraph 이름표」 — Mermaid 는 이름표를 id 로 씀
                    gid = label = _clean_label(rest)
                groups.append({"id": gid, "label": label or gid})
                continue
            _flow_nodes(ln.rstrip(";"), nodes, order, edges, pair_count)
    elif head == "sequenceDiagram":
        kind = "sequence"
        for ln in lines[1:]:
            m = re.match(r"(participant|actor)\s+(" + _ID + r")(?:\s+as\s+(.+))?$", ln)
            if m:
                if m.group(2) not in nodes:
                    order.append(m.group(2))
                nodes[m.group(2)] = _clean_label(m.group(3) or m.group(2))
                continue
            m = re.match(r"(" + _ID + r")\s*(?:-{1,2}>>|-{1,2}>|-{1,2}x|-{1,2}\)|<<-{1,2}>>)\s*[+-]?\s*(" + _ID + r")\s*:\s*(.*)$", ln)
            if m:
                for p in (m.group(1), m.group(2)):
                    if p not in nodes:
                        nodes[p] = p
                        order.append(p)
                messages.append({"id": f"msg:{len(messages) + 1}", "from": m.group(1), "to": m.group(2),
                                 "label": _clean_label(m.group(3))})
    elif head in ("classDiagram", "classDiagram-v2", "stateDiagram", "stateDiagram-v2"):
        kind = "class" if head.startswith("class") else "state"
        rel = re.compile(r"(" + _ID + r'|\[\*\])\s*(?:"[^"]*"\s*)?(<\|--|--\|>|\*--|--\*|o--|--o|-->|<--|\.\.>|<\.\.|\.\.\|>|<\|\.\.|--|\.\.)'
                         r'\s*(?:"[^"]*"\s*)?(' + _ID + r"|\[\*\])\s*(?::\s*(.*))?$")
        for ln in lines[1:]:
            m = re.match(r"class\s+(" + _ID + r")", ln) if kind == "class" else None
            if m:
                if m.group(1) not in nodes:
                    nodes[m.group(1)] = m.group(1)
                    order.append(m.group(1))
                continue
            m = re.match(r'state\s+"([^"]+)"\s+as\s+(' + _ID + r")", ln) if kind == "state" else None
            if m:
                if m.group(2) not in nodes:
                    order.append(m.group(2))
                nodes[m.group(2)] = _clean_label(m.group(1))
                continue
            m = rel.match(ln)
            if m:
                a, b = m.group(1), m.group(3)
                for x in (a, b):
                    if x != "[*]" and x not in nodes:
                        nodes[x] = x
                        order.append(x)
                if a != "[*]" and b != "[*]":
                    k = (a, b)
                    pair_count[k] = pair_count.get(k, 0) + 1
                    eid = f"{a}-->{b}" + (f"#{pair_count[k]}" if pair_count[k] > 1 else "")
                    edges.append({"id": eid, "from": a, "to": b, "label": _clean_label(m.group(4) or "")})
    else:
        kind = head
    return {"kind": kind, "nodes": [{"id": k, "label": nodes[k]} for k in order], "edges": edges,
            "groups": groups, "messages": messages}


def known_ids(ol: dict) -> set[str]:
    ids = {n["id"] for n in ol.get("nodes", [])} | {g["id"] for g in ol.get("groups", [])} \
        | {m["id"] for m in ol.get("messages", [])}
    for e in ol.get("edges", []):
        ids.add(e["id"])
    return ids


def norm_focus_id(fid: str) -> str:
    """간선 쓰기 꼴을 하나로: `A --> B` · `A->B` · `A-.->B` · `A==>B` · `A<-->B` → `A-->B`(#n 은 그대로)."""
    fid = " ".join(str(fid or "").split())[:MAX_ID]
    m = re.match(r"^(" + _ID + r")\s*<?(?:-{1,}\.*-*|={2,}|~{3,})>?\s*(" + _ID + r")(#\d+)?$", fid)
    if m and not fid.startswith("msg:"):
        return f"{m.group(1)}-->{m.group(2)}" + (m.group(3) or "")
    return fid


def check_focus(ol: dict | None, ids: list[str]) -> tuple[list[str], list[str]]:
    """계획의 id 가 그림에 있는지 — (있는 것, 없는 것). 간선은 거꾸로 써도 있다고 본다. 뼈대를 모르는 그림이면 모두 통과."""
    ids = [norm_focus_id(x) for x in ids if str(x or "").strip()]
    if ol and str(ol.get("kind") or "").startswith("board"):  # 보드 보기(boardspec.board_outline) — 화면 요소 id 목록 그대로
        have = set(ol.get("ids") or [])
        return [x for x in ids if x in have], [x for x in ids if x not in have]
    if not ol or ol.get("kind") not in ("flowchart", "sequence", "class", "state"):
        return ids, []
    have = known_ids(ol)
    ok, bad = [], []
    for x in ids:
        if x in have:
            ok.append(x)
            continue
        m = re.match(r"^(.+)-->(.+?)(#\d+)?$", x)
        if m and f"{m.group(2)}-->{m.group(1)}{m.group(3) or ''}" in have:
            ok.append(x)
            continue
        bad.append(x)
    return ok, bad


def validate_steps(raw: Any, ol: dict | None = None) -> tuple[list[dict], list[str]]:
    """설명 계획(단계 목록) 확인 — [{say, focus:[id]}]. 돌려줌: (고친 단계들, 알릴 말들).
    말할 글이 없는 단계는 뺀다. 그림에 없는 id 는 빼고 알린다(그 단계의 말은 남김 — 강조만 없음)."""
    notes: list[str] = []
    if isinstance(raw, dict):
        raw = raw.get("steps")
    if not isinstance(raw, list):
        return [], ["steps 는 단계 목록이어야 해요"]
    steps: list[dict] = []
    for i, s in enumerate(raw[: MAX_STEPS + 1]):
        if i >= MAX_STEPS:
            notes.append(f"단계는 {MAX_STEPS}개까지만 써요")
            break
        if isinstance(s, str):
            s = {"say": s, "focus": []}
        if not isinstance(s, dict):
            notes.append(f"{i + 1}단계 꼴이 맞지 않아 뺐어요")
            continue
        say = " ".join(str(s.get("say") or "").split())
        if not say:
            notes.append(f"{i + 1}단계에 말할 글이 없어 뺐어요")
            continue
        if len(say) > MAX_SAY:
            say = say[: MAX_SAY - 1] + "…"
        focus = s.get("focus") or []
        if isinstance(focus, str):
            focus = [focus]
        focus = [str(x) for x in focus if isinstance(x, (str, int))][:MAX_FOCUS]
        ok, bad = check_focus(ol, focus)
        if bad:
            what = "보드" if ol and str(ol.get("kind") or "").startswith("board") else "그림"
            notes.append(f"{i + 1}단계: {what}에 없는 요소 {', '.join(bad)}")
        steps.append({"say": say, "focus": ok})
    return steps, notes


def engine_view(ol: dict) -> dict:
    """엔진에 넘기는 짧은 뼈대 — 계획을 쓰는 데 필요한 id 와 이름표만(그림 코드는 넘기지 않음)."""
    def lab(s: str) -> str:
        return s if len(s) <= ENGINE_MAX_LABEL else s[: ENGINE_MAX_LABEL - 1] + "…"

    view: dict[str, Any] = {"kind": ol.get("kind")}
    nodes = ol.get("nodes", [])[:ENGINE_MAX_NODES]
    view["nodes"] = [f"{n['id']}={lab(n['label'])}" if n["label"] != n["id"] else n["id"] for n in nodes]
    if ol.get("groups"):
        view["groups"] = [f"{g['id']}={lab(g['label'])}" for g in ol["groups"][:20]]
    if ol.get("edges"):
        view["edges"] = [e["id"] + (f"({lab(e['label'])})" if e.get("label") else "") for e in ol["edges"][:ENGINE_MAX_NODES]]
    if ol.get("messages"):
        view["messages"] = [f"{m['id']}={lab(m['from'] + '→' + m['to'] + ' ' + m['label'])}" for m in ol["messages"][:40]]
    return view


def engine_diagrams(md: str) -> list[dict]:
    """화면 본문의 그림들을 엔진에 알리는 꼴 — [{index, title, kind, nodes, edges, …}](도구 결과의 diagrams 와 같은 꼴 · 같은 번호).
    오케스트레이터 알림(say --md) · 연결 첫마디(쌓인 알림) · 앞 연결 기록의 그림도 이 꼴로 엔진에 알린다 — 2026-12-20 녹화에서
    알림 본문의 그림은 엔진이 번호 · 요소 id 를 몰라 「그 부분 설명해 줘」를 짚지 못했다."""
    return [{"index": i, "title": b["title"], **engine_view(outline(b["src"]))} for i, b in enumerate(diagram_blocks(md))]


def last_diagram_md(items: list[dict]) -> str:
    """항목들(쌓인 say · 앞 연결의 대화 기록) 가운데 그림이 든 마지막 본문(md). 없으면 빈 글."""
    for it in reversed(items or []):
        md = str(it.get("md") or "")
        if md and diagram_blocks(md):
            return md
    return ""
