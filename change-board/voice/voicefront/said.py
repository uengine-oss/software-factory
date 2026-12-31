"""사람이 한 말의 기록 — 맡기기 · 묻기 줄과 논의 기록이 여기서 말을 꺼낸다(voice-front-grounded-and-verbatim).

2026-12-27 오전: 여러 마디에 나눠 한 요청이 맡기기 줄의 `heard` 에 마지막 한 마디만 들어가 받는 쪽이 뜻을 되물었다. `heard` 는 엔진이 써 넣는 값이라
빠지거나 다듬어질 수 있다 → 앞단이 받아쓴 말을 시각순으로 쥐고 있다가 넘길 때 스스로 붙인다.

어디서부터 어디까지인가는 구조로만 정한다(뜻을 읽지 않는다):
- 시작 = 마지막으로 넘긴 자리(맡기기 · 묻기 · 음성 입력 원문 넘기기) 다음. 아직 맡기지 않은 되읽기가 있으면 그 되읽기의 시작 자리(고쳐 말한 것이 이어지게).
- 끝 = 맡기기는 되읽기를 만든 때(그 뒤에 시작한 말은 확인 답이라 `confirm` 칸으로 따로), 묻기는 지금.
- 너무 길면 오래된 마디부터 빼고 몇 마디 · 몇 글자를 뺐는지 남긴다.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .board import mask

MAX_CHARS = 6000  # 한 줄에 싣는 사람 말(받는 쪽이 줄마다 통째로 읽음)
MAX_ROWS = 600


@dataclass
class Said:
    at: float  # 말이 시작된 때(세션 시계 — 되읽기와 견줌)
    epoch: float  # 벽시계(초 · 천분의 일까지 — 대화 기록에서 되읽은 값과 같아야 넘긴 자리를 견준다)
    text: str
    screen: dict | None = None  # 그때 화면에 떠 있던 것(screenctx.current)
    context: str = ""  # 그때 고른 대화 맥락(change key)
    dropped: bool = False  # 이 말로 만든 되읽기를 사람이 그만두게 함 — 다음 줄에 실려도 요구가 아님을 받는 쪽이 안다

    @property
    def clock(self) -> str:
        return datetime.fromtimestamp(self.epoch).strftime("%H:%M:%S")

    @property
    def change(self) -> str:
        """이 말을 할 때 보고 있던 change — 화면이 먼저, 화면에 change 가 없으면 고른 카드."""
        return str((self.screen or {}).get("change") or "") or self.context


def pic_of(screen: dict | None) -> dict | None:
    """그때 크게 띄워 둔 그림(pictures.place_of)."""
    p = (screen or {}).get("pic")
    return p if isinstance(p, dict) and p.get("name") else None


def pid(p: dict) -> str:
    """그림을 가리는 값 — 파일 번호. 가린 그림은 번호가 없어 change 와 몇 번째로 가린다."""
    return str(p.get("id") or " ".join(str(p.get(k) or "") for k in ("change", "name", "at")))


def pictures_of(rows: list[Said], screen: dict | None = None) -> list[dict]:
    """그 말들을 할 때 떠 있던 그림 — 본 차례로, 같은 그림은 한 번(마지막에 본 자리). 말할 때 떠 있던 것이 없으면 되읽을 때(screen) 떠 있던 것."""
    out: dict[str, dict] = {}
    for p in [p for r in rows if not r.dropped and (p := pic_of(r.screen))] or [p for p in [pic_of(screen)] if p]:
        p = mask(p)
        out.pop(pid(p), None)  # 다시 본 그림은 뒤로 — 열둘을 넘어 자를 때 마지막에 본 것이 남는다
        out[pid(p)] = p
    return list(out.values())[-12:]


def subject(extra: dict, key: str) -> str:
    """줄 머리 「[맥락 …]」 의 change — 판서를 함께 넘기면 표시한 곳, 마지막 말을 할 때 그림을 크게 띄워 뒀으면 그 그림의 change, 아니면 고른 카드(key)."""
    if marked := (extra.get("review") or {}).get("change"):
        return str(marked)
    pics = extra.get("pictures") or []
    said = [x for x in extra.get("said") or [] if not x.get("dropped")]
    if said:  # 말한 뒤에 띄운 그림은 pictures 에 실려도 머리를 바꾸지 않는다. 이름이 같은 그림이 있어 번호로 찾는다
        last = said[-1].get("picId")
        pics = [p for p in pics if last and last == pid(p)]
    return str((pics[-1].get("change") if pics else "") or key)


def clip(rows: list[Said], limit: int = MAX_CHARS) -> tuple[list[dict], dict | None]:
    """줄에 실을 꼴 [{at, text}] 과 자른 표시. 가린(mask) 글로 센다. 마지막 마디는 길어도 앞부분을 남긴다."""
    items = [{"at": r.clock, "text": mask(r.text), **({"dropped": True} if r.dropped else {}), **({"pic": mask(p["name"]), "picId": pid(mask(p))} if (p := pic_of(r.screen)) else {})} for r in rows]
    kept: list[dict] = []
    left, turns, chars = limit, 0, 0
    for it in reversed(items):
        n = len(it["text"])
        if turns or (n > left and kept):  # 한 번 자르기 시작하면 그 앞은 모두 뺀다(가운데가 비지 않게)
            turns += 1
            chars += n
            continue
        if n > left:
            chars += n - left
            it = {**it, "text": it["text"][:left], "cut": True}
        kept.append(it)
        left -= len(it["text"])
    kept.reverse()
    return kept, ({"turns": turns, "chars": chars} if chars else None)


class SaidLog:
    def __init__(self, clock: Callable[[], float] = time.monotonic, wall: Callable[[], float] = time.time):
        self.clock, self.wall = clock, wall
        self.rows: list[Said] = []
        self.cut = float("-inf")  # 이 때까지 시작한 말은 이미 넘김
        self.prev = ""  # 바로 앞에 넘긴 줄의 번호

    def add(self, text: str, at: float | None = None, screen: dict | None = None, context: str = "") -> Said:
        now = self.clock()
        at = now if at is None else min(at, now)
        row = Said(at, round(self.wall() - (now - at), 3), text, screen, context)
        self.rows.append(row)
        self.rows.sort(key=lambda r: r.at)  # 받아쓴 글이 차례를 바꿔 와도 말한 차례로
        del self.rows[:-MAX_ROWS]
        return row

    def carry(self, items: list[dict]) -> None:
        """앞 연결의 대화 기록(history)을 이어받는다 — 끊겼다 다시 이어도 요청의 앞부분이 빠지지 않게."""
        for it in items:
            t = it.get("type")
            epoch = float((it.get("said_at") if t == "user" else None) or it.get("at") or 0)  # 받아쓴 글이 늦게 왔으면 적은 때가 아니라 말한 때
            if not epoch:
                continue
            at = min(self.clock() - (self.wall() - epoch), self.clock())
            if t == "user" and it.get("text"):
                self.rows.append(Said(at, epoch, it["text"], it.get("screen"), str(it.get("context") or ""), bool(it.get("dropped"))))
            elif t in ("receipt", "asked", "handoff", "handed"):
                self.handed(str(it.get("id") or ""), at)
        self.rows.sort(key=lambda r: r.at)

    def between(self, start: float, end: float = float("inf")) -> list[Said]:
        """start 뒤에 시작해서 end 까지 시작한 말."""
        return [r for r in self.rows if start < r.at <= end]

    def handed(self, ref: str, upto: float | None = None) -> None:
        """여기까지의 말을 ref 로 넘겼다. upto 가 없으면 지금까지 받아쓴 마지막 말까지 — 넘기는 동안 시작한 말은 다음 줄에 실린다."""
        if upto is None:
            upto = self.rows[-1].at if self.rows else self.clock()
        if upto >= self.cut:
            self.cut, self.prev = upto, ref or self.prev

    def clear(self) -> None:
        self.rows, self.cut, self.prev = [], self.clock(), ""


def row_extra(log: SaidLog, start: float, end: float, *, screen: dict | None = None, prev: str = "",
              confirm: list[str] | None = None) -> tuple[dict, str]:
    """voice-inbox 줄에 덧붙일 칸(said · saidCut · screen · pictures · prev · confirm)과 heard 로 쓸 이은 글(기록이 없으면 빈 글)."""
    rows = log.between(start, end)
    said, cut = clip(rows)
    extra: dict = {}
    if said:
        extra["said"] = said
    if cut:
        extra["saidCut"] = cut
    if screen:
        extra["screen"] = mask(screen)
    if pics := pictures_of(rows, screen):
        extra["pictures"] = pics
    if prev:
        extra["prev"] = prev
    if confirm:
        extra["confirm"] = [mask(x) for x in confirm][-5:]
    return extra, " ".join(x["text"] for x in said)
