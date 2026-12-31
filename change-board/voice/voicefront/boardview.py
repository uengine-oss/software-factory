"""보드 보기(V-1219-12) — 엔진 도구 show_board 가 고른 보기의 요약 · 요소 id · 읽기 API.

「AI CTO 와 대화하기」에서 「칸반 보여 줘」 · 「검수 대기만」 · 「이번 주 처리 현황」 · 「요청 목록」이라고 하면 엔진이
show_board(view, filter)를 부르고, 앞단은 그 보기를 무대(그림 무대와 같은 무대 — 크게 보기 · 확대 · 이동 · 단계 강조)에 그리게 한다.
그리는 것은 대시보드의 화면 코드 그대로다(같은 주소의 /dash/ — dash.py). 이 모듈은 엔진이 말할 요약과 짚을 요소 id 만 만든다.

- 원천: 수집기 장부(<상태 폴더>/)의 snapshot.json(changes · requests · throughput — 시트와 같은 원천). 읽기만(등급 0).
  경로를 인자로 받지 않는다(Board 가 장부 폴더 하나만 읽음). change 문서 · 링크는 Board.docs · media(장부의 PR · 영상 · record 링크)와 같은 길.
- 돌려주는 것은 모두 mask()(수집기 textutil.mask — 비밀값 · 메일 · 전화 가림)를 거친다. 작업 트리 경로 · 커밋 sha 는 넣지 않는다.
- 요소 id(설명 계획의 focus): boardspec 머리말 — col:<단계> · card:<key> · bar:<날> · kind:<칸> · req:<번호> · field:<칸>.
  보기를 만들 때 그 보기에 실제로 그린 요소 id 를 함께 만들어, 설명 계획(explain_diagram · say --steps)의 id 를 확인한다
  (그림 무대의 Mermaid 뼈대와 같은 자리 — VoiceRuntime.diagrams / stage_diagram).
- 뜻을 판단하지 않는다: 어느 보기 · 어떤 거르기인지는 엔진(모델)이 고른다. 여기서는 장부를 거르고 세기만 한다.
"""
from __future__ import annotations

import asyncio
import os
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from fastapi import Request
from fastapi.responses import JSONResponse
from loguru import logger

from . import boardfacts
from . import boardspec as bs
from . import media
from .board import CLOSED_STAGES, Board, _cut, mask
from .tunnel import person_of

# 처리 현황의 칸 · 유형 칸 · 기간 하나 세기(「기록」 칸 규칙 포함)는 수집기 것을 그대로 쓴다(두 번째 셈을 만들지 않음 — spec-check B1-2)
from changeboard import throughput as cb_tp  # noqa: E402  (collector_path 는 board 가 이미 걸어 둠)
from changeboard.core import to_epoch  # noqa: E402

if TYPE_CHECKING:
    from .front import VoiceRuntime

COL_CARDS = 14  # 칸 하나에 그릴 카드(바뀐 때 최근 순) — 나머지는 「N개 더」
END_COL_CARDS = 6  # 종료 · 버림 칸(include_closed)
LIST_ROWS = 60
REQ_ROWS = 30
ENGINE_ELEMENTS = 80  # 엔진에 넘기는 요소 id 수
STAGE_DESC = {  # 대시보드 STAGES 의 설명을 줄인 것(칸 머리 아래 한 줄)
    "접수": "요청뿐 — 의도 · Why 를 채우면 proposal 검토로",
    "proposal 검토": "PO 의 proposal 승인을 기다림",
    "spec 검토": "계획 검토 — spec 승인을 기다림",
    "design 검토": "계획 검토 — design 승인을 기다림",
    "구현 중": "구현하는 중 — PR 초안이거나 검수 요청 전",
    "검수 대기": "열린 PR 또는 검수 요청 — Accept 를 기다림",
    "판단 보류": "PO 가 멈추거나 미뤄 둔 작업 — 구현 중이던 것은 재생하면 이어서, 검수 대기였던 것은 바로 Accept · 반려 가능",
    "병합 실패": "충돌 · 필수 CI 실패 — 풀어야 병합",
    "스펙 반영 대기": "PR 병합됨 — archive 를 기다림",
    "종료": "archive 끝 — 30일 동안 보임",
    "버림": "닫힌 PR · 거절 — 30일 동안 보임",
}
FIELDS = ("단계", "PR", "진행", "진행 계획", "영상", "문서", "막힌 것", "기다림", "승인 요청", "승인", "가치", "요청", "기록")


def _when(v: Any) -> str:
    return str(v or "")[:16]


def _pr(c: dict) -> dict | None:
    pr = c.get("pr") if isinstance(c.get("pr"), dict) else None
    if not pr or not pr.get("number"):
        return None
    return {"n": pr.get("number"), "state": pr.get("state"), "draft": bool(pr.get("draft")), "ci": pr.get("ci"),
            "conflict": pr.get("mergeable") == "CONFLICTING"}


def _blocked(c: dict) -> list[str]:
    """막힌 것 — 장부 칸의 사실만(보류 · 앞 작업 기다림 · 충돌 · CI 실패 · 걸린 거절 · 반영 꼴 틀림 · 작업 트리를 지우지 못함)."""
    out: list[str] = []
    if c.get("hold") and bs.column_of(c) != bs.HOLD_COL:  # 판단 보류는 PO 가 스스로 미룬 것 — 막힌 것으로 재촉하지 않는다
        out.append("보류")
    if any(w.get("mode") == "wait" for w in c.get("waits") or []):
        out.append("앞 작업 기다림")
    pr = c.get("pr") if isinstance(c.get("pr"), dict) else {}
    if pr and (pr.get("state") == "OPEN" or c.get("stage") == "병합 실패"):
        if pr.get("mergeable") == "CONFLICTING":
            out.append("충돌")
        if pr.get("ci") == "FAILURE":
            out.append("CI 실패")
    if c.get("stage") == "병합 실패" and "충돌" not in out and "CI 실패" not in out:
        out.append("병합 실패")
    rej = c.get("rejections") if isinstance(c.get("rejections"), dict) else {}
    for doc in ("proposal", "spec", "design"):
        if doc in rej:
            out.append(f"거절 · {doc}" + (" · 고침" if (rej[doc] or {}).get("fixedAt") else ""))
    dep = c.get("deploy") if isinstance(c.get("deploy"), dict) else None
    if dep and dep.get("error"):
        out.append("반영 꼴 틀림")
    cl = c.get("cleanup") if isinstance(c.get("cleanup"), dict) else None
    if cl and cl.get("state") == "kept":
        out.append("지우지 못함")
    return out


# 승인 요청 칸이 있는 대시보드 주소(읽기만 — 답은 거기서). 카드의 종을 누르면 이 주소를 연다.
# 대시보드는 설치마다 도메인 · 경로가 다르다(dashboard/tools/build.mjs --domain --base) → 환경 변수 CHANGEBOARD_DASHBOARD_URL(기본 아래).
DEFAULT_DASHBOARD_URL = "https://www.example.com/factory/"


def dashboard_asks_url() -> str:
    base = (os.environ.get("CHANGEBOARD_DASHBOARD_URL") or "").strip() or DEFAULT_DASHBOARD_URL
    return base.split("?")[0].split("#")[0].rstrip("/") + "/?space=asks"


def asks_by_change(asks: list[dict]) -> dict[str, dict]:
    """장부 asks(Board._asks_items) → change key 별 {wait: [...], busy: [...]}. 끝남 · 보류 중(감춘 것) · 걸린 change 없음은 뺀다.

    wait = 답 기다림(그 change 를 멈추게 하는 것), busy = 답을 받아 처리 대기. 대시보드 카드의 종 · 「처리 중」과 같은 나눔.
    """
    out: dict[str, dict] = {}
    for a in asks:
        key = a.get("change")
        if not key or a.get("state") in ("끝남", "보류 중"):
            continue
        slot = out.setdefault(key, {"wait": [], "busy": []})
        slot["wait" if a.get("state") == "답 기다림" else "busy"].append({"id": a.get("id"), "title": a.get("title"), "kind": a.get("kind")})
    return out


def qa_by_change(qa_items: list[dict]) -> dict[str, dict]:
    """장부 qa(Board._qa_items) → change key 별 {wait, answered}(change 카드의 「질문하기」 — v1.25). 분류 「질문」만, 옮김 · 확인함 등 끝난 것은 뺀다.

    wait = 답 기다림(접수 · 답하는 중), answered = 답이 와서 아직 확인함을 누르지 않은 것(대시보드 「답 옴」에 해당 — 읽음은 브라우저마다라 여기서는 확인함 전까지)."""
    out: dict[str, dict] = {}
    for q in qa_items:
        key = q.get("change")
        if not key or q.get("class") != "질문":
            continue
        st = q.get("status")
        field = "wait" if st in ("접수", "답하는 중") else "answered" if st == "답함" else None
        if field:
            slot = out.setdefault(key, {"wait": 0, "answered": 0})
            slot[field] += 1
    return out


def card_of(c: dict, asks: dict | None = None, qa: dict | None = None) -> dict:
    """change 한 줄 → 카드(key · 제목 · 유형 배지 · PR · 진행률 · 막힌 것 · 걸린 승인 요청 …). 경로 · sha 는 넣지 않는다."""
    docs = c.get("docs") if isinstance(c.get("docs"), dict) else {}
    tasks = docs.get("tasks") if isinstance(docs.get("tasks"), list) and len(docs.get("tasks")) == 2 else None
    dep = c.get("deploy") if isinstance(c.get("deploy"), dict) else None
    rs = c.get("research") if isinstance(c.get("research"), dict) else None
    return {
        "key": c.get("key"), "title": _cut(c.get("title") or c.get("name"), 90), "stage": bs.column_of(c),
        "repo": c.get("repoShort") or str(c.get("key") or "").split("/")[0], "type": bs.type_name(c.get("type")) or None,
        "updated": c.get("updatedAt"), "pr": _pr(c), "tasks": tasks, "videos": len(c.get("videos") or []),
        "blocked": _blocked(c), "rework": int(c.get("rework") or 0),
        "deploy": len(dep.get("items") or []) if dep and not dep.get("error") else 0,
        "research": rs.get("state") if rs else None,
        "qa": (qa or {}).get(c.get("key")) or None,  # (v1.25) 이 change 에 한 질문 — 답 기다림 · 답 옴(읽기만)
        "asks": (asks or {}).get(c.get("key")) or None,  # 이 change 에 걸린 승인 요청(없으면 None) — 읽기만, 답은 대시보드에서
    }


def _upd(c: dict) -> str:
    return str(c.get("updatedAt") or "")


class BoardViews:
    """장부 하나로 보기를 만든다(읽기만). now 는 시험에서 「오늘」을 고정하려고 Board 가 받는 것을 쓴다."""

    def __init__(self, board: Board):
        self.board = board

    # ---- 입구 ------------------------------------------------------------------
    def build(self, view: str, filt: dict | None = None) -> dict:
        spec, notes = bs.check(view, filt or {})
        view, f = spec["view"], spec["filter"]
        snap = self.board._snapshot()
        if snap is None:
            return {"ok": False, "view": view, "filter": f, "summary": "보드 스냅숏을 읽지 못했어요. 수집기가 돌고 있는지 화면에서 확인해 주세요."}
        try:
            out = getattr(self, "_" + view)(snap, f)
        except Exception as e:  # 장부 꼴이 어긋나도 앞단은 둔다
            logger.warning(f"보드 보기 실패({view}): {e}")
            return {"ok": False, "view": view, "filter": f, "summary": "보드를 그리지 못했어요."}
        out.setdefault("ok", True)
        repos: dict[str, int] = {}
        for c in self.board._changes(snap):  # 화면 거르기 칸의 저장소 고를 거리(많은 것부터)
            r = c.get("repoShort") or ""
            if r:
                repos[r] = repos.get(r, 0) + 1
        out.update({"view": view, "filter": f, "src": bs.board_src(view, f), "generated_at": snap.get("generatedAt"),
                    "age_min": self.board._age_min(snap), "repos": sorted(repos, key=lambda r: (-repos[r], r))})
        if notes:
            out["notes"] = notes
        return mask(out)

    # ---- 거르기 ------------------------------------------------------------------
    def _rows(self, snap: dict, f: dict, *, closed: bool) -> list[dict]:
        rows = [c for c in self.board._changes(snap)]
        if f.get("stage"):
            rows = [c for c in rows if bs.column_of(c) in f["stage"]]
        elif not closed:
            rows = [c for c in rows if c.get("stage") not in CLOSED_STAGES]
        if f.get("repo"):
            rows = [c for c in rows if f["repo"] in (c.get("repoShort") or "", c.get("repo") or "")]
        if f.get("type"):
            rows = [c for c in rows if (bs.type_name(c.get("type")) or bs.NO_TYPE) == f["type"]]
        if f.get("q"):
            q = f["q"].lower()
            rows = [c for c in rows if q in f"{c.get('key') or ''} {c.get('title') or ''}".lower()]
        return sorted(rows, key=_upd, reverse=True)

    @staticmethod
    def _what(f: dict, base: str) -> str:
        bits = [f["repo"]] if f.get("repo") else []
        if f.get("type"):
            bits.append(f["type"])
        if f.get("q"):
            bits.append(f"「{f['q']}」")
        if f.get("stage"):
            bits.append(" · ".join(f["stage"]))
        return base + (" — " + " · ".join(bits) if bits else "")

    # ---- 칸반 --------------------------------------------------------------------
    def _kanban(self, snap: dict, f: dict) -> dict:
        closed = bool(f.get("include_closed"))
        asks = asks_by_change(self.board._asks_items())
        qa = qa_by_change(self.board._qa_items())
        rows = self._rows(snap, f, closed=closed)
        if f.get("stage"):
            stages = [s for s in bs.STAGES if s in f["stage"]]
        else:
            stages = [s for s in bs.STAGES if closed or s not in bs.END_STAGES]
        known = set(bs.STAGES)
        extra = sorted({c.get("stage") for c in rows if c.get("stage") and (bs.stage_name(c.get("stage")) or c.get("stage")) not in known})
        cols, ids, labels = [], [], {}
        for st in stages + extra:
            items = [c for c in rows if bs.column_of(c) == st]
            cap = END_COL_CARDS if st in bs.END_STAGES else COL_CARDS
            if f.get("stage") and len(f["stage"]) == 1:
                cap = 40  # 한 칸만 볼 때는 넉넉히
            cards = [card_of(c, asks, qa) for c in items[:cap]]
            cols.append({"stage": st, "desc": STAGE_DESC.get(st, "약속에 없는 단계"), "n": len(items), "cards": cards,
                         "more": max(0, len(items) - len(cards))})
            ids.append(f"col:{st}")
            labels[f"col:{st}"] = f"{st} {len(items)}건"
            for cd in cards:
                ids.append(f"card:{cd['key']}")
                labels[f"card:{cd['key']}"] = _cut(cd["title"], 32)
        hidden = {}
        if not closed and not f.get("stage"):
            base = self._rows(snap, {k: v for k, v in f.items() if k != "stage"}, closed=True)
            hidden = {s: sum(1 for c in base if c.get("stage") == s) for s in bs.END_STAGES}
        open_n = sum(col["n"] for col in cols)
        busy = [f"{col['stage']} {col['n']}" for col in cols if col["n"]]
        blocked = sum(1 for col in cols for cd in col["cards"] if cd["blocked"])
        asking = sum(1 for col in cols for cd in col["cards"] if (cd["asks"] or {}).get("wait"))
        title = self._what(f, "칸반")
        summary = (f"{'고른 칸' if f.get('stage') else '열린'} change {open_n}건" + (f"({' · '.join(busy)})" if busy else "") + "."
                   + (f" 막힌 카드 {blocked}장." if blocked else "")
                   + (f" 승인 요청을 기다리는 카드 {asking}장." if asking else "")
                   + (f" 끝난 것은 종료 {hidden.get('종료', 0)} · 버림 {hidden.get('버림', 0)}(30일)." if hidden else ""))
        return {"title": title, "summary": summary, "data": {"columns": cols, "hidden": hidden, "total": open_n, "asks_url": dashboard_asks_url()},
                "ids": ids, "labels": labels}

    # ---- 목록 --------------------------------------------------------------------
    def _list(self, snap: dict, f: dict) -> dict:
        closed = bool(f.get("include_closed"))
        asks = asks_by_change(self.board._asks_items())
        qa = qa_by_change(self.board._qa_items())
        rows = self._rows(snap, f, closed=closed)
        limit = int(f.get("limit") or LIST_ROWS)
        cards = [card_of(c, asks, qa) for c in rows[:limit]]
        # 거르기 칸의 고를 거리(저장소 · 단계 · 유형마다 수) — 지금 거르기에서 그 칸만 뺀 것으로 센다
        facets = {}
        for dim in ("repo", "stage", "type"):
            base = self._rows(snap, {k: v for k, v in f.items() if k != dim}, closed=closed)
            cnt: dict[str, int] = {}
            for c in base:
                k = {"repo": c.get("repoShort") or "", "stage": bs.column_of(c),
                     "type": bs.type_name(c.get("type")) or bs.NO_TYPE}[dim]
                if k:
                    cnt[k] = cnt.get(k, 0) + 1
            order = list(bs.STAGES) if dim == "stage" else list(bs.TYPES) + [bs.NO_TYPE] if dim == "type" else sorted(cnt, key=lambda x: -cnt[x])
            facets[dim] = [{"name": k, "n": cnt[k]} for k in order if k in cnt]
        ids = [f"card:{cd['key']}" for cd in cards]
        labels = {f"card:{cd['key']}": f"{_cut(cd['title'], 28)} · {cd['stage']}" for cd in cards}
        by_stage: dict[str, int] = {}
        for c in rows:
            st = bs.column_of(c) or "?"
            by_stage[st] = by_stage.get(st, 0) + 1
        title = self._what(f, "목록" if not closed else "목록(끝난 것 포함)")
        summary = (f"change {len(rows)}건" + (f", 최근 {len(cards)}건을 그렸어요" if len(rows) > len(cards) else "")
                   + (" — " + " · ".join(f"{k} {v}" for k, v in sorted(by_stage.items(), key=lambda kv: -kv[1])[:5]) if rows else "") + ".")
        return {"title": title, "summary": summary,
                "data": {"rows": cards, "total": len(rows), "facets": facets, "include_closed": closed, "asks_url": dashboard_asks_url()},
                "ids": ids, "labels": labels}

    # ---- 자세히 ------------------------------------------------------------------
    def _detail(self, snap: dict, f: dict) -> dict:
        c, err = self.board._find(f["key"])
        if err:
            return {**err, "ok": False, "title": f"자세히 — {f['key']}"}
        cd = card_of(c, asks_by_change(self.board._asks_items()), qa_by_change(self.board._qa_items()))
        appr = c.get("approvals") if isinstance(c.get("approvals"), dict) else {}
        rej = c.get("rejections") if isinstance(c.get("rejections"), dict) else {}
        record, _src = self.board.docs.read(c, "record")
        verify, _ = self.board.docs.read(c, "verify")
        verdict = next((ln.strip() for ln in reversed((verify or "").splitlines()) if ln.startswith("판정:")), None)
        recent = [ln.strip() for ln in (record or "").splitlines() if ln.strip() and not ln.startswith("#")][-8:]
        vids = [{"id": v["id"], "label": v["label"] or ("데모" if v["kind"] == "demo" else "설명" if v["kind"] == "explain" else "영상"),
                 "kind": v["kind"]} for v in media.videos_of(c)]
        links = [x for x in media.links_of(c, record) if x["which"] in ("pr", "link")][:8]
        where = c.get("where") if isinstance(c.get("where"), dict) else {}
        data = {
            "card": cd, "stage_desc": STAGE_DESC.get(cd["stage"], ""), "request": _cut(_request_text(c.get("request")), 400),
            "requester": c.get("requester"), "created": c.get("createdAt"), "archived": c.get("archivedAt"),
            "branch": where.get("branch"),
            "approvals": [{"doc": d, "group": (appr[d] or {}).get("group"), "by": (appr[d] or {}).get("by"), "at": _when((appr[d] or {}).get("at"))}
                          for d in ("proposal", "spec", "design") if d in appr],
            "rejections": [{"doc": d, "group": (rej[d] or {}).get("group"), "by": (rej[d] or {}).get("by"),
                            "reason": _cut((rej[d] or {}).get("reason"), 160), "fixed": bool((rej[d] or {}).get("fixedAt"))}
                           for d in ("proposal", "spec", "design") if d in rej],
            "docs": self.board.docs.available(c), "videos": vids, "links": links,
            "record": [_cut(x, 160) for x in recent], "verify": verdict, "asks_url": dashboard_asks_url(),
        }
        fields = ["단계", "진행", "막힌 것", "요청", "문서", "기록"]
        if cd["pr"] or links:
            fields.insert(1, "PR")
        if vids:
            fields.insert(2, "영상")
        if cd["asks"]:
            fields.insert(fields.index("막힌 것") + 1, "승인 요청")
        if data["approvals"] or data["rejections"]:
            fields.append("승인")
        prog, val = boardfacts.progress(c, self.board._now()), boardfacts.value_of(snap, c.get("key"))
        doing = (prog or {}).get("plan_now") or (prog or {}).get("doing")
        fields += [n for n, on in (("진행 계획", prog), ("기다림", c.get("waits")), ("가치", val)) if on]
        ids = [f"card:{cd['key']}"] + [f"field:{x}" for x in FIELDS if x in fields]
        labels = {f"card:{cd['key']}": _cut(cd["title"], 32), **{f"field:{x}": x for x in fields}}
        summary = (f"{_cut(cd['title'], 60)} — 「{cd['stage']}」 단계예요."
                   + (f" 지금 하는 일: {_cut(doing['text'], 100)}." if doing and c.get("stage") not in CLOSED_STAGES else "")
                   + (f" PR #{cd['pr']['n']}." if cd["pr"] else "") + (f" 영상 {len(vids)}편." if vids else "")
                   + (f" 할 일 {cd['tasks'][0]}/{cd['tasks'][1]}." if cd["tasks"] else "")
                   + (f" 막힌 것: {' · '.join(cd['blocked'])}." if cd["blocked"] else "")
                   + (f" 답을 기다리는 승인 요청 {len(cd['asks']['wait'])}건." if (cd["asks"] or {}).get("wait") else ""))
        return {"title": f"{cd['key']} 자세히", "summary": summary, "data": data, "ids": ids, "labels": labels}

    # ---- 처리 현황 ---------------------------------------------------------------
    def _throughput(self, snap: dict, f: dict) -> dict:
        tp = snap.get("throughput") if isinstance(snap.get("throughput"), dict) else None
        if not tp or not isinstance(tp.get("periods"), list) or not tp["periods"]:
            return {"ok": False, "title": "처리 현황", "summary": "처리 현황이 아직 장부에 없어요(수집기 v1.21 부터)."}
        unit = f.get("unit") or "day"
        scope = f.get("scope") or "recent"
        unit_ko = bs.UNITS[unit]
        today = _date(tp.get("today")) or date.today()
        monday = today - timedelta(days=today.weekday())
        periods = [p for p in tp["periods"] if isinstance(p, dict) and p.get("unit") == unit_ko and _date(p.get("from"))]
        if scope == "this_week":
            periods = [p for p in periods if monday <= _date(p["from"]) <= today]
        elif scope == "last_week":
            periods = [p for p in periods if monday - timedelta(days=7) <= _date(p["from"]) < monday]
        periods.sort(key=lambda p: p["from"])  # 오래된 것부터(왼쪽 → 오른쪽). 이번 주는 오늘까지만(앞날은 장부에 없음)
        refilter = bool(f.get("repo") or f.get("type"))
        events = []
        since = tp.get("since") if isinstance(tp.get("since"), dict) else {}
        b0, h0 = to_epoch(since.get("board")), to_epoch(since.get("history"))
        if refilter:  # 저장소 · 유형으로 좁히면 사건 줄을 거른 뒤 수집기 _period 로 다시 센다(대시보드와 같은 셈 — (칸 · key · 시각)이 같으면 하나)
            seen = set()
            for e in tp.get("events") or []:
                if not isinstance(e, dict) or e.get("kind") not in cb_tp.KINDS:
                    continue
                if f.get("repo") and (e.get("repoShort") or str(e.get("key") or "").split("/")[0]) != f["repo"]:
                    continue
                if f.get("type") and (bs.type_name(e.get("type")) or bs.NO_TYPE) != f["type"]:
                    continue
                k = (e.get("kind"), e.get("key"), e.get("at"))
                if k not in seen:
                    seen.add(k)
                    events.append(e)
        no_rr = (cb_tp.COVER_EMPTY, cb_tp.COVER_PART, cb_tp.COVER_NO_RR)
        out_p, ids, labels = [], [], {}
        totals = {k: 0 for k in cb_tp.KINDS}
        for p in periods:
            cover = str(p.get("cover") or "")
            if refilter:
                mine = [{**e, "type": bs.type_name(e.get("type"))} for e in events
                        if (e.get("day") if unit == "day" else e.get("week")) == p["from"]]
                q = cb_tp._period(p.get("unit"), p.get("label"), _date(p["from"]), _date(p.get("to") or p["from"]), mine, b0, h0)
                counts, types, cover = dict(q["counts"]), dict(q["types"]), q["cover"]
            else:
                raw = p.get("counts") if isinstance(p.get("counts"), dict) else {}
                counts = {k: (raw.get(k) if raw.get(k) is not None else None) for k in cb_tp.KINDS}
                rt = p.get("types") if isinstance(p.get("types"), dict) else {}
                types = {t: int(rt.get(t) or 0) for t in cb_tp.TYPE_COLS}
            if cover in no_rr:
                counts["재검수"] = None  # 단계 기록 전 — 모름(0 이 아님)
            counts = {k: (None if v is None else int(v or 0)) for k, v in counts.items()}
            for k, v in counts.items():
                totals[k] += v or 0
            out_p.append({"from": p["from"], "to": p.get("to") or p["from"], "label": p.get("label") or p["from"], "cover": cover,
                          "counts": counts, "types": types, "today": unit == "day" and p["from"] == today.isoformat()})
            ids.append(f"bar:{p['from']}")
            labels[f"bar:{p['from']}"] = f"{p.get('label') or p['from']} 구현 끝 {counts['구현 끝'] or 0} · 검수 {counts['검수'] or 0}"
        for k in cb_tp.KINDS:
            ids.append(f"kind:{k}")
            labels[f"kind:{k}"] = f"{k} 합 {totals[k]}"
        scope_ko = {"this_week": "이번 주", "last_week": "지난주", "recent": "최근 14일" if unit == "day" else "최근 8주"}[scope]
        title = f"처리 현황 — {scope_ko}" + (" 일별" if unit == "day" else " 주별") + (f" · {f['repo']}" if f.get("repo") else "") \
            + (f" · {f['type']}" if f.get("type") else "")
        summary = (f"{scope_ko} 구현 끝 {totals['구현 끝']} · 검수 {totals['검수']} · 재검수 {totals['재검수']} · 버림 {totals['버림']}"
                   f" · 홍보 게시 {totals['홍보 게시']}." if out_p else f"{scope_ko} 처리 기록이 없어요.")
        if any(p["cover"] for p in out_p):
            summary += " 일부 기간은 장부가 모자라요(표의 「기록」 칸)."
        return {"title": title, "summary": summary,
                "data": {"unit": unit, "scope": scope, "periods": out_p, "kinds": list(cb_tp.KINDS),
                         "types": list(cb_tp.TYPE_COLS), "totals": totals, "today": today.isoformat(), "refiltered": refilter},
                "ids": ids, "labels": labels}

    # ---- 요청 목록 ---------------------------------------------------------------
    def _requests(self, snap: dict, f: dict) -> dict:
        reqs = [r for r in snap.get("requests") or [] if isinstance(r, dict)]
        if not reqs and "requests" not in snap:
            return {"ok": False, "title": "요청 목록", "summary": "요청 장부가 아직 스냅숏에 없어요(수집기 v1.20 부터)."}
        stages = {c.get("key"): c for c in self.board._changes(snap)}
        counts: dict[str, int] = {}
        for r in reqs:
            counts[_via(r.get("받은 곳"))] = counts.get(_via(r.get("받은 곳")), 0) + 1
        if f.get("via"):
            reqs = [r for r in reqs if _via(r.get("받은 곳")) == f["via"]]
        if f.get("q"):
            q = f["q"].lower()
            reqs = [r for r in reqs if q in f"{r.get('요청') or ''} {r.get('change') or ''} {r.get('번호') or ''}".lower()]
        reqs.sort(key=lambda r: str(r.get("받은 때") or ""), reverse=True)
        limit = int(f.get("limit") or REQ_ROWS)
        rows, ids, labels = [], [], {}
        for i, r in enumerate(reqs[:limit]):
            no = str(r.get("번호") or "").strip()
            rid = no or f"#{i + 1}"
            chg = []
            for k in _keys(r.get("change")):
                c = stages.get(k) or {}
                chg.append({"key": k, "stage": bs.column_of(c), "title": _cut(c.get("title"), 60)})
                if f"card:{k}" not in labels:
                    ids.append(f"card:{k}")
                    labels[f"card:{k}"] = _cut(c.get("title") or k, 28)
            rows.append({"id": rid, "no": no, "at": r.get("받은 때"), "via": str(r.get("받은 곳") or ""), "by": r.get("요청자") or "",
                         "text": _cut(r.get("요청"), 220), "changes": chg, "result": _cut(r.get("결과"), 80)})
            ids.append(f"req:{rid}")
            labels[f"req:{rid}"] = _cut(r.get("요청"), 30)
        title = "요청 목록" + (f" — {f['via']}" if f.get("via") else "") + (f" · 「{f['q']}」" if f.get("q") else "")
        summary = (f"요청 {len(reqs)}건" + (f", 최근 {len(rows)}건을 그렸어요" if len(reqs) > len(rows) else "")
                   + (" — " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) if counts and not f.get("via") else "")
                   + "." if reqs else "그런 요청이 없어요.")
        return {"title": title, "summary": summary, "data": {"rows": rows, "total": len(reqs), "counts": counts},
                "ids": ids, "labels": labels}

    # ---- 가치 · 승인 요청 · 아키텍처 — 그림은 대시보드가 그리고, 여기서는 말할 요약과 요소 id 만 -----------------
    def _values(self, snap: dict, f: dict) -> dict:
        r = self.board.values()
        if not r.get("ok"):
            return {**r, "title": "비즈니스 가치"}
        labels = {"value:week": f"이번 주 {r['this_week']}점", "value:last": f"지난주 {r['last_week']}점",
                  "value:done": f"지금까지 {r['total']}점", "value:plan": f"아직 끝나지 않은 일 {r['planned']}점"}
        return {"title": "비즈니스 가치", "summary": r["summary"], "data": {}, "ids": list(labels), "labels": labels}

    def _asks(self, snap: dict, f: dict) -> dict:
        r = self.board.asks()
        rows = [a for a in r["asks"] if a["state"] == "답 기다림"]
        labels = {f"ask:{a['id']}": _cut(a["title"], 32) for a in rows}
        return {"title": "승인 요청", "summary": r["summary"], "data": {}, "ids": list(labels), "labels": labels}

    def _atlas(self, snap: dict, f: dict) -> dict:
        what = f.get("repo") or ""
        return {"title": "아키텍처" + (f" — {what}" if what else ""), "summary": "아키텍처 탐색기를 띄웠어요.", "data": {}, "ids": [], "labels": {}}


def _date(s: Any) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def _via(v: Any) -> str:
    s = str(v or "")
    for x in bs.VIAS:
        if s.startswith(x):
            return x
    return "그 밖"


def _keys(v: Any) -> list[str]:
    raw = v if isinstance(v, list) else str(v or "").replace("\n", ",").replace(" · ", ",").split(",")
    out = []
    for k in raw:
        k = str(k).strip()
        if k and "/" in k and k not in out:
            out.append(k)
    return out


def _request_text(req: Any) -> str:
    """proposal 「## 요청」 글에서 원문(인용 줄)만 — 없으면 앞부분."""
    lines = [ln.lstrip("> ").strip() for ln in str(req or "").splitlines() if ln.strip().startswith(">")]
    return " ".join(x for x in lines if x) or " ".join(str(req or "").split())


def engine_elements(built: dict) -> list[str]:
    """엔진에 넘기는 요소 목록 — 「id=이름표」(설명 계획의 focus 에 id 를 그대로 씀)."""
    labels = built.get("labels") or {}
    return [f"{i}={labels.get(i, '')}" if labels.get(i) else i for i in (built.get("ids") or [])[:ENGINE_ELEMENTS]]


def outline_of(built: dict) -> dict:
    return bs.board_outline(built.get("ids") or [], built.get("view") or "board")


# ---- 앞단 세션(VoiceRuntime)에 거는 손잡이 ------------------------------------------------------
class BoardRuntime:
    """세션 하나 — 엔진의 show_board · say --board 를 받아 보기를 만들고, 무대의 「지금 그림」을 그 보기로 바꾼다.

    그림 무대와 같은 자리를 쓴다: rt.diagrams = [보기 하나](src = board:… · outline = 요소 id) → explain_diagram(diagram=0) ·
    say --steps 가 그 보기의 요소를 단계마다 강조한다. 화면에는 {"type": "board", src, title, view, summary} 를 보낸다(무대가 그 원문으로
    읽기 API 를 불러 그린다 — 데이터는 엔진을 거치지 않는다)."""

    def __init__(self, rt: "VoiceRuntime"):
        self.rt = rt
        self.shown: list[dict] = []  # 이 세션에서 띄운 보기(시험 · 기록)
        rt.tools.on_board = self.on_tool

    def _views(self) -> BoardViews:
        return BoardViews(self.rt.tools.board)

    async def build(self, view: Any, filt: Any = None) -> dict:
        try:
            spec, notes = bs.check(view, filt if isinstance(filt, dict) else {})
        except ValueError as e:
            return {"ok": False, "summary": str(e)}
        built = await asyncio.to_thread(self._views().build, spec["view"], spec["filter"])
        if notes:
            built["notes"] = sorted(set((built.get("notes") or []) + notes))
        return built

    def stage(self, built: dict) -> dict:
        """만든 보기를 무대의 「지금 그림」으로(설명 계획이 이 보기의 id 로 확인) — 화면에 보낼 알림을 돌려준다."""
        rt = self.rt
        entry = {"src": built["src"], "title": built["title"], "outline": outline_of(built), "board": True,
                 "elements": engine_elements(built)}  # 엔진에 알리는 요소(id=이름표) — 알림의 그림 목록도 이것(front.diagram_views)
        rt.diagrams = [entry]
        rt.diagram = entry["outline"]
        rt.stage_diagram = entry
        rt.diagram_title = built["title"]
        self.shown.append({"view": built["view"], "filter": built["filter"], "src": built["src"], "ids": len(built.get("ids") or [])})
        rt.log.write("board", view=built["view"], filter=built["filter"], ids=len(built.get("ids") or []))
        return {"type": "board", "src": built["src"], "title": built["title"], "view": built["view"], "summary": built.get("summary", "")}

    async def on_tool(self, args: dict) -> dict:
        """엔진의 show_board(view, filter)."""
        built = await self.build(args.get("view"), args.get("filter"))
        if not built.get("ok"):
            out = {"ok": False, "say": built.get("summary") or "보드를 그리지 못했어요."}
            for k in ("candidates", "notes"):
                if built.get(k):
                    out[k] = built[k]
            return out
        await self.rt.emit(self.stage(built))
        return {
            "ok": True, "view": built["view"], "title": built["title"], "summary": built["summary"], "screen_shown": built["title"],
            "diagrams": [{"index": 0, "title": built["title"], "kind": f"board-{built['view']}", "elements": engine_elements(built)}],
            **({"notes": built["notes"]} if built.get("notes") else {}),
            "note": "보드를 화면 무대에 직접 그렸다(카드 · 칸 · 막대는 화면에). 말로는 summary 를 바탕으로 한두 문장만 — 카드 · 숫자를 하나하나 읽지 않는다. "
                    "이 보드를 짚으며 설명해 달라고 하면 explain_diagram(diagram=0)을 부르고 focus 에는 elements 의 「=」 앞 id 를 그대로 쓴다.",
        }

    async def offer(self, board: Any, *, emit: bool = True, ref: str = "", hush: bool = False) -> dict | None:
        """say --board(오케스트레이터) — 보기를 만들어 무대의 그림으로. emit=False 면 알림을 돌려주기만(보내는 차례를 부르는 쪽이 정함).
        ref: 이 보드가 답하는 물음의 번호(기록에 남김). hush: 고객 비공개 장면에서 물은 것의 답 — 화면에만 띄우고 엔진이 짚을 그림으로 두지 않는다."""
        if not isinstance(board, dict):
            return None
        built = await self.build(board.get("view"), board.get("filter"))
        if not built.get("ok"):
            self.rt.log.write("board-failed", view=board.get("view"), summary=built.get("summary"))
            return None
        msg = {**({k: built.get(k, "") for k in ("src", "title", "view", "summary")} | {"type": "board"} if hush else self.stage(built)), **({"ref": ref} if ref else {})}
        if emit:
            await self.rt.emit(msg)
        return msg


def attach(rt: "VoiceRuntime") -> BoardRuntime:
    return BoardRuntime(rt)


def check_say_steps(board_obj: Board, item: dict) -> list[str]:
    """say --board --steps 를 받을 때(앞단 say 서버) — 지금 장부로 보기를 만들어 단계의 id 를 확인한다(없는 id 는 빼고 알림).
    단계를 보낼 때(세션) 한 번 더 확인한다(그 사이 장부가 바뀔 수 있음)."""
    from .diagram import validate_steps

    board = item.get("board") or {}
    built = BoardViews(board_obj).build(board.get("view"), board.get("filter"))
    if not built.get("ok"):
        return [f"보드: {built.get('summary')}"]
    notes = list(built.get("notes") or [])
    if item.get("steps"):
        steps, why = validate_steps(item["steps"], outline_of(built))
        item["steps"] = steps
        notes += why
    return notes


# ---- 읽기 API(등급 0 — 접속 키 · 외부 키 모두. 경로 인자 없음) --------------------------------------------
def install(app, front) -> None:
    def views(who: str) -> BoardViews:
        b = Board(front.cfg.state_dir, repos_file=front.cfg.repos_file)
        b.hide_values = bool(person_of(who))
        return BoardViews(b)

    @app.get("/api/board")
    async def board_api(request: Request):
        """보기 하나의 데이터 — ?spec=<board: 뒤 JSON>(무대 원문) 또는 ?view=…&stage=…&repo=…&type=…&key=…&unit=…&scope=…&via=…&q=…"""
        who = front.identify(request)
        qp = request.query_params
        try:
            if qp.get("spec"):
                raw = qp["spec"]
                spec = bs.parse_src(raw if bs.is_board_src(raw) else bs.PREFIX + raw)
            else:
                filt: dict[str, Any] = {}
                for k in qp.keys():
                    if k in ("view", "spec"):
                        continue
                    filt[k] = qp.getlist(k) if k == "stage" else qp.get(k)
                spec, _ = bs.check(qp.get("view") or "kanban", filt)
        except ValueError as e:
            return JSONResponse({"ok": False, "summary": str(e)}, status_code=400)
        out = await asyncio.to_thread(views(who).build, spec["view"], spec["filter"])
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @app.get("/api/board/doc")
    async def board_doc(request: Request):
        """카드 자세히의 「문서」 단추 — change_doc 도구와 같은 읽기(원천 문서 · 절 · 가림). 화면은 대화에 문서 카드로 띄운다."""
        front.identify(request)
        qp = request.query_params
        key, doc = (qp.get("key") or "").strip(), (qp.get("doc") or "design").strip()
        if not key:
            return JSONResponse({"ok": False, "summary": "key 가 필요해요"}, status_code=400)
        b = Board(front.cfg.state_dir, repos_file=front.cfg.repos_file)
        res = await asyncio.to_thread(b.change_doc, key, doc, qp.get("section") or "")
        screen = res.get("screen") or {}
        return JSONResponse({"ok": bool(res.get("ok")), "summary": res.get("summary"), "title": screen.get("title") or "",
                             "md": screen.get("md") or ""}, headers={"Cache-Control": "no-store"})
