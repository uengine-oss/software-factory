"""보드 보기 약속 — 보기 이름 · 거르기 · 무대 원문(`board:{…}`) · 요소 id. 표준 라이브러리만(bin/say 가 시스템 python3 3.9 로 같이 씀).

보드 보기(V-1219-12)는 change 보드 대시보드의 화면 코드를 그대로 앞단 화면의 그림 무대에 띄운다(같은 주소의 /dash/ — dash.py · web/dashframe.js · dashboard/local.js).
무대는 그림 원문(src) 하나로 무엇을 그릴지 안다 — Mermaid 원문이면 그림, `board:` 로 시작하는 원문이면 보드 보기다.
보드 원문은 `board:` + {"view", "filter"} JSON(키 정렬) — 설명 계획(plan) · 대화 기록 · 「그림 다시 열기」가 그림과 같은 길로 다룬다.

보기(view)
- kanban      단계 칸 · 카드(key · 제목 · 유형 · PR · 진행률 · 막힌 것). 거르기: stage(여럿) · repo · type · q · include_closed
- list        목록(바뀐 때 최근 순). 거르기: stage · repo · type · q · include_closed
- detail      change 하나 자세히(PR · 영상 · 문서 · 막힌 것 · 승인 · 요청 · 기록). 거르기: key
- throughput  처리 현황 — 일별 · 주별 막대 · 표. 거르기: unit(day · week) · scope(this_week · last_week · recent) · repo · type
- requests    요청 목록(요청 장부). 거르기: via(대시보드 · 채팅 · 음성 · 조사) · q
- values      비즈니스 가치 통계(이번 주 · 지난주 · 지금까지 · 사람과 저장소마다)
- asks        승인 요청 · 물음(답은 이 화면에서)
- atlas       아키텍처 탐색기(이 맥에서만). 거르기: repo

요소 id(설명 계획의 focus — 화면은 dashboard/local.js 의 find 가 찾는다)
- col:<단계>   칸반 칸(예: col:검수 대기)
- card:<key>   change 카드 · 목록 줄 · 요청의 change 칩 · 자세히의 머리(예: card:notes/login-fix)
- bar:<시작 날>  처리 현황 막대 · 표 줄(일 = 그날, 주 = 그 주 월요일 — 예: bar:2026-12-19)
- kind:<칸>    처리 현황의 칸(범례 · 그 칸 막대 · 표 칸 — 예: kind:검수)
- req:<번호>   요청 줄(번호 없는 대시보드 줄은 req:#<차례>)
- ask:<번호>   승인 요청 · 물음 카드(예: ask:A-1205-11)
- value:<칸>   가치 통계의 칸(week 이번 주 · last 지난주 · done 지금까지 · plan 아직 끝나지 않은 일)
- field:<칸>   자세히의 칸(단계 · PR · 진행 · 진행 계획 · 영상 · 문서 · 막힌 것 · 기다림 · 승인 요청 · 승인 · 가치 · 요청 · 기록)
뜻을 판단하지 않는다 — 어느 보기 · 어떤 거르기인지는 엔진(모델)이 고르고, 여기서는 꼴만 확인한다.
"""
from __future__ import annotations

import json
from typing import Any

PREFIX = "board:"
VIEWS = ("kanban", "list", "detail", "throughput", "requests", "values", "asks", "atlas")
VIEW_KO = {"kanban": "칸반", "list": "목록", "detail": "자세히", "throughput": "처리 현황", "requests": "요청 목록",
           "values": "비즈니스 가치", "asks": "승인 요청", "atlas": "아키텍처"}
# 단계(약속 CONTRACT 「단계」 v1.5 — 흐름 순서 · 대시보드 STAGES 와 같은 이름 · 같은 차례)
STAGES = ("접수", "proposal 검토", "spec 검토", "design 검토", "구현 중", "검수 대기", "판단 보류", "병합 실패", "스펙 반영 대기", "종료", "버림")
HOLD_COL = "판단 보류"  # (v1.41) 보류한 검수 대기 · 멈춘 구현 중 — 화면에만 있는 열(장부의 단계는 그대로)
HOLD_FROM = ("구현 중", "검수 대기")  # 보류하면 그 열로 옮겨 보이는 단계(대시보드 HOLD_FROM 과 같음)
END_STAGES = ("종료", "버림")
STAGE_ALIAS = {"작업 중": "구현 중"}  # v1.4 이름
TYPES = ("기능 추가", "개선", "결함 수정", "운영", "문서 · 영상", "조사")  # 수집기 people.TYPES · 대시보드와 같은 낱말
NO_TYPE = "유형 없음"
TP_KINDS = ("구현 끝", "재검수", "검수", "버림", "홍보 게시", "홍보 안 함")  # 약속 「처리 현황」 칸
UNITS = {"day": "일", "week": "주"}
SCOPES = ("recent", "this_week", "last_week")
VIAS = ("대시보드", "채팅", "음성", "조사")
MAX_Q = 40


def _skey(s: Any) -> str:
    return "".join(str(s or "").split())


_STAGE_BY = {_skey(s): s for s in STAGES}
_TYPE_BY = {_skey(t).replace("·", ""): t for t in TYPES}


def stage_name(s: Any) -> str | None:
    """단계 이름을 약속의 이름으로(띄어쓰기 무시 · 옛 이름). 모르면 None."""
    k = _skey(s)
    return _STAGE_BY.get(k) or _STAGE_BY.get(_skey(STAGE_ALIAS.get(str(s or "").strip(), "")))


def column_of(c: dict) -> str:
    """change 가 보이는 열(대시보드 colOf 와 같음) — PO 가 미룬 검수 대기 · 멈춘 구현 중은 「판단 보류」, 나머지는 단계 그대로."""
    stage = stage_name(c.get("stage")) or str(c.get("stage") or "")
    return HOLD_COL if stage in HOLD_FROM and c.get("hold") else stage


def type_name(t: Any) -> str | None:
    k = _skey(t).replace("·", "").replace("•", "")
    if k == _skey(NO_TYPE):
        return NO_TYPE
    return _TYPE_BY.get(k)


def _str(v: Any, n: int = MAX_Q) -> str:
    return " ".join(str(v or "").split())[:n]


def norm_filter(view: str, raw: Any) -> tuple[dict, list[str]]:
    """보기의 거르기를 약속 꼴로 — (깨끗한 거르기, 알릴 말). 모르는 칸 · 값은 빼고 알린다. 빈 값은 넣지 않는다."""
    notes: list[str] = []
    f: dict[str, Any] = {}
    raw = raw if isinstance(raw, dict) else {}
    for k, v in raw.items():
        if v in (None, "", [], False) and k != "include_closed":
            continue
        if k == "stage" and view in ("kanban", "list"):
            vals = v if isinstance(v, list) else [x for x in str(v).replace("·", ",").split(",")]
            names = []
            for x in vals:
                n = stage_name(x)
                if n and n not in names:
                    names.append(n)
                elif str(x).strip():
                    notes.append(f"모르는 단계 「{_str(x, 20)}」")
            if names:
                f["stage"] = names
        elif k == "repo" and view in ("kanban", "list", "throughput", "atlas"):
            r = _str(v, 30)
            if r:
                f["repo"] = r
        elif k == "type" and view in ("kanban", "list", "throughput"):
            t = type_name(v)
            if t:
                f["type"] = t
            else:
                notes.append(f"모르는 유형 「{_str(v, 20)}」")
        elif k == "q" and view in ("kanban", "list", "requests"):
            q = _str(v)
            if q:
                f["q"] = q
        elif k == "include_closed" and view in ("kanban", "list"):
            if v is True or str(v).lower() in ("1", "true", "yes", "예"):
                f["include_closed"] = True
        elif k == "key" and view == "detail":
            key = _str(v, 120)
            if key:
                f["key"] = key
        elif k == "unit" and view == "throughput":
            u = {"일": "day", "주": "week"}.get(str(v).strip(), str(v).strip().lower())
            if u in UNITS:
                f["unit"] = u
            else:
                notes.append(f"모르는 단위 「{_str(v, 10)}」(day · week)")
        elif k == "scope" and view == "throughput":
            s = str(v).strip().lower()
            if s in SCOPES:
                f["scope"] = s
            else:
                notes.append(f"모르는 기간 「{_str(v, 12)}」(this_week · last_week · recent)")
        elif k == "via" and view == "requests":
            via = _str(v, 10)
            if via in VIAS:
                f["via"] = via
            else:
                notes.append(f"모르는 받은 곳 「{via}」")
        elif k == "limit":
            try:
                n = int(v)
                if n > 0:
                    f["limit"] = min(n, 80)
            except (TypeError, ValueError):
                pass
        else:
            notes.append(f"{VIEW_KO.get(view, view)} 보기에 없는 거르기 「{_str(k, 20)}」")
    if f.get("scope") in ("this_week", "last_week"):
        f["unit"] = "day"  # 이번 주 · 지난주 = 그 주의 날마다
    return f, notes


def check(view: Any, filt: Any = None) -> tuple[dict, list[str]]:
    """보기 · 거르기 확인 — ({view, filter}, 알릴 말). 보기가 틀리면 ValueError."""
    v = str(view or "").strip().lower()
    v = {"칸반": "kanban", "board": "kanban", "목록": "list", "자세히": "detail", "처리 현황": "throughput", "요청": "requests", "가치": "values", "승인 요청": "asks", "아키텍처": "atlas"}.get(v, v)
    if v not in VIEWS:
        raise ValueError(f"보드 보기는 {' · '.join(VIEWS)} 가운데 하나예요(받은 것: {_str(view, 20)})")
    if filt is not None and not isinstance(filt, dict):
        raise ValueError("보드 거르기(filter)는 JSON 객체여야 해요")
    f, notes = norm_filter(v, filt or {})
    if v == "detail" and not f.get("key"):
        raise ValueError("자세히(detail) 보기에는 filter.key(change 키나 이름)가 있어야 해요")
    return {"view": v, "filter": f}, notes


def board_src(view: str, filt: dict | None = None) -> str:
    """무대 원문 — `board:` + JSON(키 정렬 · 한글 그대로). 같은 보기 · 거르기면 같은 글(무대가 「같은 그림」으로 앎)."""
    return PREFIX + json.dumps({"view": view, "filter": filt or {}}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def is_board_src(src: Any) -> bool:
    return isinstance(src, str) and src.startswith(PREFIX)


def parse_src(src: str) -> dict:
    """무대 원문 → {view, filter}(확인을 거침). 틀리면 ValueError."""
    if not is_board_src(src):
        raise ValueError("보드 원문이 아니에요")
    try:
        d = json.loads(src[len(PREFIX):])
    except ValueError as e:
        raise ValueError(f"보드 원문이 JSON 이 아니에요: {e}") from None
    if not isinstance(d, dict):
        raise ValueError("보드 원문이 JSON 객체가 아니에요")
    spec, _ = check(d.get("view"), d.get("filter") or {})
    return spec


def board_outline(ids: list[str], view: str) -> dict:
    """설명 계획 확인용 뼈대(diagram.check_focus 가 kind 「board…」면 이 id 목록으로 확인)."""
    return {"kind": f"board-{view}", "ids": list(ids), "nodes": [], "edges": [], "groups": [], "messages": []}
