"""지금 화면에 떠 있는 것 — change · 문서(절) · 그림 · 보기(voice-front-grounded-and-verbatim).

2026-12-27 오전: 사람이 설계 그림을 보며 「이 건」이라고 했는데 엔진은 화면에 무엇이 떠 있는지 몰라 어느 change 인지 되물었다. 카드를 고르는
대화 맥락(convctx)은 사람이 골라야 생긴다. 여기서는 **화면에 떠 있는 것 자체**를 엔진과 맡기기 · 묻기 줄에 알린다.

아는 길 둘:
- 앞단이 띄운 것 — 화면으로 보내는 알림(doc · board · plan · notice)이 지나는 자리(front.emit)에서 적는다. 문서에 든 그림은 원문으로 출처를 기억해 둔다.
- 화면의 보고 — `POST /api/screen`. 사람이 무대를 닫거나 끼운 보드에서 다른 카드 · 아키텍처로 옮긴 것은 화면만 안다(web/screenreport.js).
엔진에는 바뀔 때만 system 항목으로 알리고 답하게 하지 않는다. 새 연결 · 세션 잇기의 요약에도 한 줄 싣는다.
고른 카드(convctx)와의 차례: 고른 카드가 있으면 「이거 · 이 change」는 그 카드, 「지금 화면 · 이 그림 · 이 문서」는 여기. 고른 카드가 없으면 「이 건」도 여기.
"""
from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

from fastapi import Request

from . import boardspec as bs
from . import collector_path  # noqa: F401
from .board import mask
from .diagram import diagram_blocks
from .prompts import NOTICE_MARK
from changeboard import briefing as briefs  # noqa: E402

if TYPE_CHECKING:
    from .front import VoiceRuntime

SCREEN_MARK = NOTICE_MARK + " · 지금 화면]"
TELL_DELAY = 0.4  # 문서 · 그림이 잇달아 뜰 때 한 번만 알리려고 모으는 시간
VIEW_KO = {"kanban": "칸반", "list": "change 목록", "detail": "change 자세히", "throughput": "처리 현황", "requests": "요청 목록",
           "values": "가치 창출", "asks": "승인 요청", "atlas": "아키텍처"}
ATLAS_KO = {"map": "구성 요소 지도", "erd": "ERD", "specs": "스펙 문서"}
CUE_MAX = 1400  # 주간 보고 한 장면의 글
SCENES_MAX = 800  # 그 보고의 장면 번호와 이름
FIELDS = ("change", "doc", "section", "diagram", "view", "repo", "picture")


def _s(x: Any, n: int = 160) -> str:
    return " ".join(str(x or "").split())[:n] if isinstance(x, (str, int)) else ""


def label(d: dict | None) -> str:
    if not d:
        return ""
    parts = [d.get("change"), d.get("view"), d.get("repo"), d.get("doc"), f"「{d['section']}」 절" if d.get("section") else "",
             f"그림 「{d['diagram']}」" if d.get("diagram") else "", f"그림 보기 {d['picture']}" if d.get("picture") else ""]
    return " · ".join(p for p in parts if p)


def _clean(d: dict, here: bool = False) -> dict | None:
    """자리 하나를 다듬는다. 고객 비공개 장면(hush)의 change 는 here(이 맥의 접수함 · 기록)일 때만 남는다."""
    if d.get("veil") and not here:  # 고객 비공개 물음의 답으로 뜬 그림 — 엔진에는 이름도 자리도 알리지 않는다
        d = {"view": briefs.HUSH}
    out = {k: _s(d.get(k)) for k in FIELDS if d.get(k) and not (k == "change" and d.get("hush") and not here)}
    if not out:
        return None
    out["label"] = label(out)
    if d.get("pic"):
        out["pic"] = d["pic"]  # 크게 띄운 그림(pictures.py) — 어느 그림에 대한 말인지 줄에 남긴다
    if d.get("cue"):
        out["cue"] = _s(d["cue"], CUE_MAX)
    if d.get("scenes"):
        out["scenes"] = _s(d["scenes"], SCENES_MAX)
    return mask(out)


def note_text(d: dict | None) -> str:
    if d:
        cue = f" 이 장면의 큐카드(발표하는 글): {d['cue']}" if d.get("cue") else ""
        cue += f" 보고의 장면 번호(briefing 도구 goto 의 n): {d['scenes']}." if d.get("scenes") else ""
        return (f"{SCREEN_MARK} 화면에 지금 떠 있는 것: {d['label']}. 사람이 「지금 화면」 · 「이 문서」 · 「이 그림」이라고 하면 이것이고, 고른 대화 맥락이 없으면 "
                f"「이 건」 · 「이 change」도 이것이다 — 어느 것인지 되묻지 않는다.{cue} 이 알림에는 답하지 않는다.")
    return f"{SCREEN_MARK} 화면에 떠 있던 문서 · 그림이 닫혔다. 이 알림에는 답하지 않는다."


def summary_line(d: dict | None) -> str:
    return f"지금 화면에 떠 있는 것: {d['label']}. 「지금 화면」 · 「이 문서」 · 「이 그림」은 이것이다." if d else ""


def of_board(src: str) -> dict:
    """무대의 보드 보기 원문(board:…) → 떠 있는 것."""
    try:
        spec = bs.parse_src(src)
    except ValueError:
        return {}
    f = spec["filter"]
    return {"view": VIEW_KO.get(spec["view"], spec["view"]), "change": f.get("key") if spec["view"] == "detail" else "", "repo": f.get("repo")}


def of_where(w: Any) -> dict:
    """끼운 대시보드 화면이 알린 자리(dashboard/local.js where) — 사람이 그 안에서 옮겨 다닌 것까지."""
    if not isinstance(w, dict):
        return {}
    if w.get("open"):
        return {"view": VIEW_KO["detail"], "change": _s(w["open"])}
    if w.get("space") == "atlas" and isinstance(w.get("atlas"), dict):
        a = w["atlas"]
        return {"view": VIEW_KO["atlas"], "repo": _s(a.get("repo"), 40), "doc": ATLAS_KO.get(_s(a.get("doc"), 10), ""), "section": _s(a.get("at"))}
    view = {"requests": "requests", "asks": "asks"}.get(_s(w.get("space"), 20)) or {"board": "kanban", "list": "list", "stats": "throughput"}.get(_s(w.get("view"), 20), "")
    return {"view": VIEW_KO.get(view, "")}


def of_brief(w: dict) -> dict:
    """주간 보고의 지금 장면(web/briefing.js where) — 「이 건」이 그 장면의 change 가 되고, 보다가 묻는 말에 큐카드로 답하게."""
    n, of = w.get("n"), w.get("of")
    key, spots, ids = _s(w.get("change")), w.get("at"), w.get("list")
    hush = bool(key) and briefs.is_private(key)  # 엔진에는 이 일의 key 도 알리지 않는다(ScreenContext.full) — 작업 채팅으로 넘어가는 줄에만 싣는다
    if hush or w.get("cue") and not briefs.still_public(spots[:8] if isinstance(spots, list) else [], [key, *(ids[:16] if isinstance(ids, list) else [])]):
        w = {**w, "title": briefs.HUSH if hush else "", "cue": ""}  # 띄워 둔 사이에 가려졌거나 거둔 글 — 밖의 엔진으로 가므로 지금 장부로 다시 보고 싣지 않는다
    from .briefing import scene_titles          # 비공개 일의 이름은 장부로 보고 가린다
    names = scene_titles(w["scenes"]) if isinstance(w.get("scenes"), list) else []
    at = f" {n}/{of}번 장면" if isinstance(n, int) and isinstance(of, int) else ""
    return {"view": f"주간 보고{at}", "change": key, "hush": hush, "section": " · ".join(x for x in (_s(w.get("title"), 80), _s(w.get("level"), 20)) if x), "cue": _s(w.get("cue"), CUE_MAX),
            "scenes": " · ".join(f"{i}. {t[:44]}" for i, t in enumerate(names, 1))}


def here_of(brief: Any) -> dict | None:
    """글과 함께 온 보고의 자리 → 접수함 줄에 실을 자리(ScreenContext.here 와 같은 꼴). 연결이 없을 때도 어느 장면에서 한 말인지 남는다."""
    return _spot(_clean(of_brief(brief), here=True)) if isinstance(brief, dict) else None


def hushed_scene(brief: Any) -> bool:
    """고객 비공개 장면을 보며 한 말인가 — 화면의 말이 아니라 장부로 본다."""
    return isinstance(brief, dict) and bool(of_brief(brief)["hush"])


def _spot(d: dict | None) -> dict | None:
    return {k: v for k, v in d.items() if k not in ("cue", "scenes")} if d else None


class ScreenContext:
    """세션 하나 — 자리 셋(무대 · 문서 · 옆 보드) 가운데 가장 나중에 바뀐 것이 「지금 화면」이다."""

    def __init__(self, rt: "VoiceRuntime"):
        self.rt = rt
        self.sources: dict[str, dict] = {}  # 그림 원문 → 그 그림이 든 곳(출처 표시 · 논의 기록에도 씀)
        self.veils: set[str] = set()  # 고객 비공개 물음의 답으로 온 그림의 원문
        self.places: dict[str, dict | None] = {"stage": None, "doc": None, "panel": None}
        self.pic: dict | None = None  # 「그림 보기」로 크게 띄운 그림 — 화면을 덮으므로 떠 있는 동안은 늘 이것이 「지금 화면」이다
        self.order: list[str] = []  # 나중에 바뀐 것이 뒤
        self.reported: dict = {}
        self.told = ""
        self.tells: list[str] = []  # 엔진에 알린 글(시험)
        self._task: asyncio.Task | None = None
        self._line = asyncio.Lock()  # 모아 알리기와 지금 알리기가 겹쳐도 한 번만

    # ---- 읽기 -----------------------------------------------------------------
    def picture(self, d: dict | None) -> None:
        """그림을 띄우고 · 넘기고 · 닫음(pictures.py). 엔진에는 그림과 함께 그쪽에서 알린다."""
        self.pic = d

    def current(self, picture: bool = True) -> dict | None:
        """지금 화면의 자리. 주간 보고의 큐카드 글과 장면 이름은 뺀다 — 엔진에만 알리고 대화 기록 · 되읽기에는 자리만 남긴다."""
        return _clean(self.pic) if picture and self.pic else _spot(self.full())

    def here(self, picture: bool = True) -> dict | None:
        """이 맥에만 남는 줄(접수함 · 대화 기록)에 싣는 자리 — 고객 비공개 장면이면 그 일의 key 까지. 엔진에 가는 글에는 쓰지 않는다."""
        return _clean(self.pic, here=True) if picture and self.pic else _spot(self.full(here=True))

    def full(self, here: bool = False) -> dict | None:
        """띄운 그림은 빼고 본다 — 그림은 pictures.py 가 따로 알린다."""
        for place in reversed(self.order):
            d = _clean(self.places.get(place) or {}, here)
            if not d:
                continue
            stage = _clean(self.places.get("stage") or {}, here)
            if not d.get("change") and stage and stage.get("change"):  # 설계를 무대에 둔 채 테이블을 찾아봄 — 아직 그 change 를 보는 중
                d = {**d, "change": stage["change"], "label": f"{d['label']}(무대에는 {stage['label']})"}
            return d
        return None

    def origin(self, src: str) -> str:
        """그림 원문이 어디서 왔는지 — 화면에 보일 출처 글. 모르면 빈 글."""
        d = self.sources.get((src or "").strip())
        if not d and bs.is_board_src(src or ""):
            return "change 장부"
        return str(d.get("origin") or "") if d else ""

    # ---- 적기 -----------------------------------------------------------------
    def _put(self, place: str, d: dict | None) -> None:
        self.places[place] = d
        self.order = [p for p in self.order if p != place] + [place]
        self._tell_soon()

    def on_emit(self, m: dict) -> None:
        """화면으로 보내는 알림이 지나간다(front.emit)."""
        t = m.get("type")
        if m.get("hush"):
            self.veil(m)
        if t == "doc":
            ref = m.get("ref") or {}
            base = {**ref} if ref else {"doc": m.get("title")}
            for b in diagram_blocks(str(m.get("md") or "")):
                self.sources[b["src"].strip()] = {**base, "diagram": b["title"], "origin": m.get("title") or ""}
            self._put("doc", base)
        elif t == "notice" and m.get("md"):
            who = f"작업 채팅의 답 {m['ref']}" if m.get("ref") else "작업 채팅의 알림"
            for b in diagram_blocks(str(m["md"])):
                self.sources[b["src"].strip()] = {"diagram": b["title"], "origin": who}
        elif t == "board":
            self._put("stage", self._veiled(str(m.get("src") or ""), of_board(str(m.get("src") or ""))))
        elif t == "plan" and m.get("src"):
            self._put("stage", self._of_src(str(m["src"]), str(m.get("diagram_title") or "")))
        while len(self.sources) > 200:
            self.sources.pop(next(iter(self.sources)))

    def veil(self, m: dict) -> None:
        """고객 비공개 장면에서 물은 것의 답(hush) — 거기 든 그림이 무대에 떠 있으면 그 자리를 엔진에 알리지 않는다."""
        self.veils |= {x.strip() for x in (str(m.get("src") or ""), *(b["src"] for b in diagram_blocks(str(m.get("md") or "")))) if x.strip()}

    def _veiled(self, src: str, d: dict) -> dict:
        return {**d, "veil": True} if src.strip() in self.veils else d

    def _of_src(self, src: str, title: str = "") -> dict:
        return self._veiled(src, of_board(src) if bs.is_board_src(src) else dict(self.sources.get(src.strip()) or {"diagram": title}))

    def report(self, body: dict) -> dict | None:
        """화면의 보고 {stage: {open, src, title, where}, panel: {where}} — 앞 보고와 달라진 자리만 새것으로 친다."""
        stage = body.get("stage") if isinstance(body.get("stage"), dict) else {}
        panel = body.get("panel") if isinstance(body.get("panel"), dict) else {}
        if panel != self.reported.get("panel"):
            first = "panel" not in self.reported
            self.reported["panel"] = panel
            d = of_where(panel.get("where"))
            if first:  # 처음 보고는 그 자리에 있던 것 — 앞서 띄운 문서 · 그림보다 새것으로 치지 않는다
                self.places["panel"] = d
                self.order = ["panel"] + [p for p in self.order if p != "panel"]
                self._tell_soon()
            else:
                self._put("panel", d)
        if stage != self.reported.get("stage"):
            self.reported["stage"] = stage
            if stage.get("open"):
                src = str(stage.get("src") or "")
                d = of_brief(stage["brief"]) if isinstance(stage.get("brief"), dict) else self._of_src(src, _s(stage.get("title"))) if src else {}
                if bs.is_board_src(src) and stage.get("where"):
                    d = self._veiled(src, of_where(stage["where"]) or d)
                self._put("stage", d)
            elif self.places["stage"]:
                self.places["stage"] = None
                self._tell_soon()
        return self.current()

    def restore(self, items: list[dict]) -> None:
        """앞 연결의 기록에서 — 마지막으로 띄운 문서 · 보드 · 설명. 화면이 다시 보고하면 그것으로 바뀐다."""
        for it in items:
            if it.get("type") in ("doc", "board", "plan", "notice"):
                self.on_emit(it)
        self.told = json.dumps(self.full(), ensure_ascii=False)

    def forget(self) -> None:
        """대화 맥락을 풀거나 대화를 지움 — 앞단이 띄웠던 것은 잊는다. 화면이 열려 있다고 알린 무대와 띄운 그림만 남긴다."""
        open_now = bool((self.reported.get("stage") or {}).get("open"))
        self.places = {"stage": self.places["stage"] if open_now else None, "doc": None, "panel": None}
        self.told = json.dumps(self.full(), ensure_ascii=False)

    # ---- 엔진에 알리기 -----------------------------------------------------------
    def _tell_soon(self) -> None:
        if self.rt.relay or not self.rt.alive or (self._task is not None and not self._task.done()):
            return
        try:
            self._task = asyncio.get_running_loop().create_task(self._tell())
        except RuntimeError:
            pass

    async def _tell(self, delay: float = TELL_DELAY) -> bool:
        await asyncio.sleep(delay)
        async with self._line:
            while self.rt.alive and not self.rt.relay:
                cur = self.full()
                sig = json.dumps(cur, ensure_ascii=False)
                if sig == self.told:
                    return True
                note = note_text(cur)
                try:
                    await self.rt.convctx._tell_engine(note)
                except Exception:  # 엔진이 끊겼으면 다음 연결의 요약으로
                    self.told = ""
                    return False
                self.told = sig  # 닿은 뒤에 적는다 — 기다리는 사이에 화면이 또 바뀌었으면 한 번 더
                self.tells.append(note)
                self.rt.log.write("screen-context", label=(cur or {}).get("label"))
        return False

    async def tell_now(self) -> bool:
        """모으지 않고 지금 알린다 — 곧 이 화면에 대한 물음이 온다. 엔진에 닿았으면 True."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
        return await self._tell(0)


def attach(rt: "VoiceRuntime") -> ScreenContext:
    return ScreenContext(rt)


def install(app, front) -> None:
    @app.post("/api/screen")
    async def screen(request: Request):
        """화면의 보고 — 이 사람의 살아 있는 세션에만 적는다(남기지 않음)."""
        who = front.identify(request)
        raw = await request.body()
        if len(raw) > 200_000:
            return {"ok": False, "summary": "보고가 너무 커요."}
        try:
            body = json.loads(raw or b"{}")
        except ValueError:
            body = None
        rt = front.runtime
        if not isinstance(body, dict) or rt is None or not rt.alive or rt.who != who or rt.tv:
            return {"ok": False, "summary": "연결된 대화가 없어요."}
        row = {"ok": True, "screen": rt.screenctx.report(body)}
        return {**row, "told": await rt.screenctx.tell_now()} if body.get("now") else row
