"""도구를 찾는 동안의 신호(12-20 voice-front-tool-wait-cue) — 앞말을 줄인 뒤 말 끝 → 첫 소리 침묵이 길어진 것을 화면 표시 · 짧은 효과음으로 메운다.

사람 말이 끝난 순간(서버 말 감지의 말 끝 · 글로 보낸 때)부터 첫 답 소리 · 첫 답 글 · 사람이 다시 말하기 시작 · 끊길 때까지를 한 번의 「기다림」으로 본다.
처음 이름표는 「생각 중」, 도구를 부르면 그 도구의 이름표(연달아 불러도 이름표만 바뀜).
효과음의 때는 앞단이 정해 알린다 — 말 끝 뒤 sound_delay 안에 답이 없을 때, 또는 그 전에 도구 호출이 오면 그때 한 번(음성 입력 모드 제외).
화면에는 {"type": "wait", "on": true|false, ...} 알림을 보낸다(화면은 영상 팝업 · 끄기 설정을 한 번 더 본다). 지연 측정(bench)도 같은 기록(events)을 읽는다.
"""
from __future__ import annotations

import time
from typing import Callable

# 쉬운 말 이름표. 없는 도구는 「찾는 중」. 말 · 화면이 곧바로 따라오는 도구(그림 설명 · 무대 크게 보기)는 표시하지 않는다.
LABELS: dict[str, str] = {
    "status": "장부 찾는 중",
    "list_changes": "장부 찾는 중",
    "change_detail": "장부 찾는 중",
    "asks": "장부 찾는 중",
    "recent_events": "장부 찾는 중",
    "running_agents": "장부 찾는 중",
    "recent_done": "장부 찾는 중",
    "research_items": "장부 찾는 중",
    "search_changes": "장부 · 문서 찾는 중",
    "change_doc": "장부 · 문서 찾는 중",
    "show_board": "그림 준비 중",
    "show_video": "영상 찾는 중",
    "show_picture": "그림 준비 중",
    "look_picture": "그림 보는 중",
    "open_link": "주소 여는 중",
    "review_notes": "검토 메모 찾는 중",
    "ask_orchestrator": "작업 채팅에서 확인 중",
    "architecture": "아키텍처 자료 찾는 중",
    "delegate": "맡기는 중",
}
# 되읽기 · 논의 기록은 곧바로 끝나고 소리 답이 없을 수 있다 — 켜면 끌 답이 오지 않는다. 앞의 「생각 중」은 되읽기 카드가 뜰 때 끈다(front._audit).
NO_CUE = ("explain_diagram", "stage_view", "briefing", "readback", "discussion_notes", "discussion_record")
DEFAULT_LABEL = "찾는 중"
THINK_LABEL = "생각 중"  # 사람 말이 끝난 순간부터 도구를 부르기 전까지의 표시
SOUND_DELAY_SECS = 0.9  # 말이 끝난 뒤 이 시간 안에 답 소리 · 도구 호출이 없으면 효과음 한 번(VOICE_WAITCUE_SOUND_DELAY)
MAX_WAIT_SECS = 45.0  # 화면도 이 시간이 지나면 표시를 거둔다 — 그 뒤 도구는 새 기다림(효과음 다시)


def label_for(tool: str) -> str:
    return LABELS.get(tool, DEFAULT_LABEL)


class WaitCue:
    """VoiceRuntime 하나에 하나. 사실만 알린다 — hook: 사람 말이 끝남(turn_end) · 도구 호출(tool_start) · 답 시작(answer_start) · 앞말 끝(speaking_stopped).

    기다림 = 사람 말이 끝난 순간(또는 도구 호출)부터 첫 답 소리 · 첫 답 글 · 끼어들기까지. 처음 글은 「생각 중」, 도구를 부르면 그 도구의 글.
    효과음은 기다림당 한 번: 말이 끝난 뒤 sound_delay 안에 답이 없을 때(시간이 되면) 또는 그 전에 도구 호출이 오면 그때. 소리 길이 아닌 모드는 없음."""

    def __init__(self, emit: Callable[[dict], None], clock: Callable[[], float] | None = None, sound: bool = True,
                 sound_delay: float = SOUND_DELAY_SECS, schedule: Callable | None = None):
        self._emit = emit
        self._clock = clock or time.monotonic
        self.sound = sound  # 실시간 대화(소리 길)면 True — 음성 입력은 화면 표시만(효과음 없음)
        self.sound_delay = sound_delay
        self._schedule = schedule or self._call_later
        self._timer = None
        self.waiting = False  # 사람 말이 끝났거나 도구를 불렀고 답이 아직 시작 안 됨
        self.shown = False  # 화면에 켜 둔 상태
        self.sound_done = False  # 이 기다림에서 효과음을 냈거나(또는 내지 않기로) 정함
        self.label = ""
        self.tool = ""
        self.since = 0.0
        self.events: list[dict] = []  # 측정용 — {"t", "on", "kind", "tool", "label", "first", "sound", "why"}

    @staticmethod
    def _call_later(delay: float, cb: Callable):
        import asyncio

        try:
            return asyncio.get_running_loop().call_later(delay, cb)
        except RuntimeError:
            return None

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            try:
                self._timer.cancel()
            except Exception:
                pass
            self._timer = None

    def _stale(self) -> None:
        if self.waiting and self._clock() - self.since > MAX_WAIT_SECS:  # 화면이 거둔 오래된 기다림 — 새로 시작
            self._cancel_timer()
            self.waiting = self.shown = False

    def _begin(self) -> None:
        self.waiting = True
        self.since = self._clock()
        self.sound_done = not self.sound

    def turn_end(self) -> None:
        """사람 말이 끝남(서버 말 감지 speech_stopped · 글 보내기) — 「생각 중」을 켜고 효과음 시간을 잰다."""
        self._stale()
        if self.waiting:
            return
        self._begin()
        self.label, self.tool = THINK_LABEL, ""
        self._show("think", sound=False, first=True)
        if not self.sound_done:
            self._cancel_timer()
            self._timer = self._schedule(self.sound_delay, self.sound_due)

    def tool_start(self, tool: str, speaking: bool = False) -> None:
        if tool in NO_CUE:
            return
        self._stale()
        first = not self.waiting
        if first:
            self._begin()
        self.label, self.tool = label_for(tool), tool  # 앞말 도중이면 말 끝에 켤 때 이 도구 이름으로 효과음 여부를 정한다
        if speaking and not self.shown:  # 앞말을 말하는 중이면 말이 끝난 뒤(speaking_stopped)에 켠다
            return
        self._show("tool", sound=self._take_sound(), first=first or not self.shown)

    def _take_sound(self) -> bool:
        """지금 효과음을 낼 차례인가 — 기다림당 한 번."""
        if self.sound_done:
            return False
        self.sound_done = True
        self._cancel_timer()
        return True

    def sound_due(self) -> None:
        """말이 끝난 뒤 정해진 시간이 지났는데 아직 답이 없다 — 효과음 한 번(타이머가 부름)."""
        self._timer = None
        if not (self.waiting and self.shown) or not self._take_sound():
            return
        self._show("sound", sound=True, first=False)

    def _show(self, kind: str, sound: bool, first: bool) -> None:
        self.shown = True
        self.events.append({"t": self._clock(), "on": True, "kind": kind, "tool": self.tool, "label": self.label, "first": first, "sound": sound})
        self._emit({"type": "wait", "on": True, "tool": self.tool, "label": self.label, "first": first, "sound": sound})

    def speaking_stopped(self) -> None:
        if self.waiting and not self.shown:
            self._show("tool", sound=self._take_sound(), first=True)

    def answer_start(self, why: str) -> None:
        """답이 시작됨(소리 · 글) · 사람이 끼어듦 · 끊김 — 기다림이 끝."""
        self._cancel_timer()
        if not self.waiting and not self.shown:
            return
        self.waiting = False
        was, self.shown = self.shown, False
        if was:
            self.events.append({"t": self._clock(), "on": False, "why": why})
            self._emit({"type": "wait", "on": False, "why": why})

    def first_on_between(self, start: float, until: float = float("inf")) -> float | None:
        """[start, until) 안에 처음 켜진 시각(측정용 — 같은 시계). 「생각 중」 시작도 신호로 센다."""
        return next((e["t"] for e in self.events if e["on"] and e.get("first") and start <= e["t"] < until), None)
