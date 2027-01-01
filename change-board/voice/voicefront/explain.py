"""그림 설명 — 설명 계획(단계 목록)을 받아 단계마다 말하게 하고, 그 말이 **들리기 시작할 때** 화면에 그 단계의 강조를 알린다.

말과 강조를 맞추는 법(marin — OpenAI Realtime 소리 갈래, 2026-12-19)
- 한 단계 = 엔진 응답 하나. 앞단이 「[설명 단계 i/n] «말할 글»」을 대화에 넣으면(엔진의 inject — say 알림과 같은 길) 엔진이 그 글을 읽는다.
- 응답 번호: OutTap(엔진 바로 뒤)이 응답 시작 프레임(LLMFullResponseStartFrame)마다 번호를 매겨 프레임 metadata["vf_seq"] 에 적고,
  단계를 넣은 뒤 처음 시작한 응답을 그 단계로 묶는다.
- 들리는 때: 출력 transport 는 소리가 아닌 프레임(응답 시작 · 끝)을 소리와 같은 줄에 세워, 앞 소리를 다 내보낸 **뒤에** 아래로 보낸다
  (Pipecat 1.18 base_output MediaSender.handle_sync_frame — SmallWebRTC 는 10ms 조각이 실제로 나갈 때 write 가 끝남).
  그래서 transport.output 바로 뒤의 PlayTap 이 보는 「그 단계 응답의 첫 소리(BotStartedSpeaking)」가 사람이 그 대목을 듣기 시작하는 때,
  「그 단계 응답의 끝(LLMFullResponseEndFrame · BotStoppedSpeaking)」이 그 대목의 말 끝이다.
- 단계 넘김은 그 단계 응답의 **말 끝 사건**에 맞춘다 — 말 끝을 본 뒤 다음 단계를 넣는다(어시스턴트 집계도 말하는 중에는
  다음 응답을 미룸 — Pipecat 1.18 `_maybe_push_context`). 단계 사이에는 엔진의 첫 소리 지연만큼 틈이 생긴다(실측 「단계 사이 틈」).
- 소리가 없는 엔진(fake — 화면 시험)은 응답 시작을 「말 시작」으로 보고, 말 길이를 글자 수로 짐작해(VOICE_FAKE_CPS) 기다린다.
- 음성 입력 모드(captions — dictation.py)는 단계를 엔진에 넣지 않는다(글 토큰도 쓰지 않음). 단계 글은 화면 자막으로만 보이고, 단계 길이는
  글자 수로 짐작한다(VOICE_CAPTION_CPS).
- 가상 직원 목소리(localvoice.py)면 단계 글을 엔진에 넣지 않고 앞단이 바로 읽는다(엔진이 다르게 읽을 일이 없고 틈도 짧음). 음성 입력의
  「읽어 주기」도 같은 길이다. 들리는 때 · 말 끝은 위와 똑같이 PlayTap 에서 본다. 목소리가 도중에 멈추면 그 단계부터 자막으로 이어 간다.
- 사람이 끼어들거나(InterruptionFrame) 글로 말하면 설명을 멈춘다(focus-end interrupted). 낱말로 노드를 찾지 않는다 — 강조할 요소는
  계획에 적힌 id 뿐이다.

주간 보고(source="briefing" — briefing.py)의 문장도 같은 길로 읽는다. 화면이 스스로 장면을 그리므로 알림 이름만 다르고(brief-plan · brief-step · brief-end),
그림 설명 말풍선 · 대화 기록을 만들지 않는다.

화면에 보내는 것(RTVI server-message): plan{id, title, src, diagram_title, steps:[{say, focus}]} → focus{plan, step} …
→ focus-end{plan, reason(done · interrupted · notice · renew · replaced · error)}.
잣대(단계마다 기록): 넣음 → 응답 시작(엔진) → 들리기 시작(PlayTap) → 말 끝, 강조 알림 지연(들리기 시작 → 알림), 단계 사이 틈,
엔진이 읽은 글과 계획 글의 닮음, 어긋남(말이 안 나온 단계 · 단계가 아닌 응답이 끼어듦 · 읽은 글이 계획과 다름).
"""
from __future__ import annotations

import asyncio
import difflib
import re
import secrets
import time
from typing import TYPE_CHECKING, Any

from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    OutputAudioRawFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from .localvoice import SpokenMark

from .prompts import step_text

if TYPE_CHECKING:
    from .front import VoiceRuntime

STEP_START_TIMEOUT = 12.0  # 단계를 넣고 이만큼 말이 들리지 않으면 그 단계를 건너뜀(어긋남으로 셈)
STEP_END_TIMEOUT = 60.0  # 한 단계 말이 이보다 길면 끝난 것으로 보고 넘어감
IDLE_WAIT_MAX = 20.0  # 설명을 시작하기 전 엔진이 하던 말 · 응답 · 도구를 기다리는 최대
LEAD_WAIT_MAX = 8.0  # 앞말(say 의 말할 글 · 첫마디)을 넣은 뒤 그 응답이 시작되기를 기다리는 최대
TEXT_MATCH_MIN = 0.6  # 엔진이 읽은 글이 계획 글과 이보다 덜 닮으면 「읽은 글 다름」 어긋남
RESUME_WINDOW = 20.0  # 사람 말로 끊긴 설명 — 이 안에 무대 보기 바꾸기(stage_view)가 오면 끊긴 단계부터 잇는다(V-1219-11)
RESUME_GRACE = 2.0  # 끊은 뒤 이만큼 지나 시작한 사람 말이 있으면 다른 차례가 끼었다고 보고 잇지 않는다(끊은 말 자체는 이 안에 적힘)
SEQ_KEY = "vf_seq"


def similarity(a: str, b: str) -> float:
    """글 닮음(0~1) — 띄어쓰기 · 문장부호를 빼고 글자로 비교."""
    def n(s: str) -> str:
        return re.sub(r"[\s\W_]+", "", s or "")
    a, b = n(a), n(b)
    if not a and not b:
        return 1.0
    return round(difflib.SequenceMatcher(None, a, b).ratio(), 3)


def est_secs(text: str, cps: float) -> float:
    """글자 수로 짐작한 말 길이(소리 없는 엔진의 단계 길이)."""
    chars = len(re.sub(r"\s+", "", text or ""))
    return max(1.2, chars / max(1.0, cps))


def _event(plan: dict, name: str) -> str:
    """화면에 보낼 알림 이름 — 주간 보고는 화면(web/briefing.js)이 장면을 따로 그린다."""
    return {"plan": "brief-plan", "focus": "brief-step", "focus-end": "brief-end"}[name] if plan.get("source") == "briefing" else name


class Step:
    __slots__ = ("i", "say", "focus", "seq", "t_inject", "t_gen", "t_play", "t_emit", "t_end", "spoken", "status")

    def __init__(self, i: int, say: str, focus: list[str]):
        self.i, self.say, self.focus = i, say, list(focus)
        self.seq: int | None = None
        self.t_inject = self.t_gen = self.t_play = self.t_emit = self.t_end = None
        self.spoken = ""
        self.status = "waiting"

    def row(self, prev_end: float | None) -> dict:
        r = {"step": self.i, "status": self.status, "seq": self.seq, "focus": self.focus,
             "t_inject": self.t_inject, "t_gen": self.t_gen, "t_play": self.t_play, "t_end": self.t_end}
        if self.t_play is not None and self.t_inject is not None:
            r["inject_to_play"] = round(self.t_play - self.t_inject, 3)
        if self.t_emit is not None and self.t_play is not None:
            r["emit_lag"] = round(self.t_emit - self.t_play, 3)  # 들리기 시작 → 강조 알림(앞단 안)
        if prev_end is not None and self.t_play is not None:
            r["gap"] = round(self.t_play - prev_end, 3)  # 앞 단계 말 끝 → 이 단계 말 시작
        if self.spoken:
            r["match"] = similarity(self.spoken, self.say)
        return r


class Explainer:
    """세션 하나에 하나. 설명 하나가 도는 동안 다른 설명이 오면 앞 것을 멈추고 새 것을 한다."""

    def __init__(self, rt: "VoiceRuntime", *, has_audio: bool, fake_cps: float = 7.0, captions: bool = False):
        self.rt = rt
        self._has_audio = has_audio
        self.fake_cps = fake_cps
        self.captions = captions  # 음성 입력 모드 — 엔진에 읽히지 않고 자막으로만
        self.plan: dict | None = None
        self.steps: list[Step] = []
        self.task: asyncio.Task | None = None
        self.history: list[dict] = []  # 끝난 설명마다 요약(시험 · 측정)
        self._expect: Step | None = None  # 넣었고 아직 응답에 묶이지 않은 단계
        self._by_seq: dict[int, Step] = {}
        self._play: Step | None = None  # 응답 시작이 PlayTap 을 지났고 첫 소리를 기다리는 단계
        self._started: asyncio.Event | None = None
        self._ended: asyncio.Event | None = None
        self._stray = 0
        self._reasons: dict = {}  # 멈춘 까닭(task → 까닭)
        self._lead: asyncio.Event | None = None
        self._silent = False
        self._in_steps = False  # 계획을 화면에 보낸 뒤 ~ 끝(그 사이 단계가 아닌 응답을 「끼어듦」으로 셈)
        # 사람 말로 끊긴 설명(계획 · 끊긴 단계 · 시각) — 「크게 보여 줘」 · 「원래대로」로 끊겼으면 stage_view 가 그 단계부터 잇는다
        self.interrupted: dict | None = None
        self._after_tool: tuple[str, asyncio.Event] | None = None  # 이 도구의 결과가 엔진 뒤(OutTap)를 지난 뒤에 단계를 넣음

    @property
    def has_audio(self) -> bool:
        return self._has_audio or bool(getattr(self.rt, "voice_on", False))

    # ---- 시작 · 멈춤 --------------------------------------------------------------
    @property
    def active(self) -> bool:
        return self.task is not None and not self.task.done()

    def start(self, steps: list[dict], *, title: str = "", source: str = "engine", ref: str = "", after_lead: bool = False,
              src: str = "", diagram_title: str = "", plan_id: str = "", start_at: int = 0, silent: bool = False) -> str:
        """after_lead: 방금 앞말을 엔진에 넣었다 — 그 응답이 시작돼 끝날 때까지 기다린 뒤 단계를 넣는다
        (곧바로 넣으면 집계가 두 글을 한 응답으로 묶어 앞말을 건너뜀 — 12-19 시험에서 찾음).
        src: 이 계획이 설명하는 그림의 Mermaid 원문 — 화면은 계획을 받으면 무대를 이 그림으로 바꾸고 연다(사람이 앞서 닫았어도,
        V-1219-08). 앞 설명이 돌고 있으면 깨끗이 끝낸다(남은 단계 취소 · focus-end replaced · 그 응답의 늦은 사건은 번호로 버림).
        plan_id · start_at: 끊긴 설명을 잇는다(resume) — 같은 계획 번호로 start_at 단계부터(앞 단계는 「earlier」 — 이미 말함).
        silent: 소리로 읽지 않고 자막으로만."""
        if self.active:
            self.cancel("replaced")
        self.interrupted = self._after_tool = None
        pid = plan_id or "P-" + secrets.token_hex(3)
        self.plan = {"id": pid, "title": title, "source": source, "ref": ref, "src": src, "diagram_title": diagram_title,
                     "steps": [{"say": s["say"], "focus": list(s.get("focus") or [])} for s in steps],
                     "origin": self.rt.screenctx.origin(src) if src and hasattr(self.rt, "screenctx") else "",  # 이 그림이 든 문서(화면에 출처로)
                     "start": max(0, min(int(start_at or 0), max(len(steps) - 1, 0))), "resume": bool(plan_id)}
        self.steps = [Step(i, s["say"], s.get("focus") or []) for i, s in enumerate(steps)]
        for st in self.steps[:self.plan["start"]]:
            st.status = "earlier"
        self._by_seq, self._expect, self._play, self._stray = {}, None, None, 0
        self._in_steps, self._silent = False, silent
        self._lead = asyncio.Event() if after_lead else None
        self.task = asyncio.get_running_loop().create_task(self._run())
        return pid

    def cancel(self, reason: str) -> None:
        if not self.active:
            return
        self._reasons.setdefault(self.task, reason)  # 먼저 멈춘 까닭을 남김(알림이 멈춘 뒤 그 알림의 새 계획이 또 멈춰도 「notice」)
        self.task.cancel()

    def resume(self, *, after_tool: str = "") -> str | None:
        """사람 말로 끊긴 설명을 끊긴 단계부터 잇는다 — 무대 보기 바꾸기(stage_view: 「크게 보여 줘」 · 「원래대로」)가
        그 말로 설명을 끊었을 때(RESUME_WINDOW 안, 그 뒤 새 설명이 없을 때). 같은 계획 번호로 화면에 다시 보내면 화면은 단계 점 ·
        설명 말풍선을 그대로 두고 그 단계부터 강조한다. 엔진은 그 도구 결과에 답하지 않는다(engines.register_tools — run_llm 끔).
        after_tool: 그 도구(stage_view)의 결과가 엔진 뒤를 지난 뒤에 단계를 넣는다 — 도구를 부른 응답의 시작 · 끝 프레임이 도구 처리보다
        늦게 올 수 있고(fake), 결과보다 먼저 단계 글이 문맥에 들어가면 엔진이 그 글 대신 도구 결과에 답하려 함. 이을 것이 없으면 None."""
        it = self.interrupted
        if it is None or self.active or self.rt.now() - it["t"] > RESUME_WINDOW:
            return None
        # 그 말로 끊긴 설명만 — 끊긴 뒤 RESUME_GRACE 가 지나 시작한 사람 말이 있으면(「잠깐」 → 「네, 멈출게요」 → 「크게 보여 줘」처럼
        # 다른 차례가 끼었음) 잇지 않는다. 끊은 말 자체는 끊기 전에 시작했거나(소리: 말 감지 시작이 곧 끼어들기 — Session 은 말이 시작된
        # 시각을 적음) 끊은 바로 뒤에 적힌다(화면의 글: RTVI send-text 가 먼저 끼어들기를 하고 파이프라인을 비운 뒤 글을 넣음 — 12-20 화면 시험).
        turns = getattr(getattr(self.rt, "session", None), "user_turns", None) or []
        if any(at > it.get("mono", 0) + RESUME_GRACE for at, _ in turns):
            self.interrupted = None
            return None
        self.interrupted = None
        plan = it["plan"]
        pid = self.start(plan["steps"], title=plan["title"], source=plan["source"], ref=plan["ref"],
                         src=plan["src"], diagram_title=plan["diagram_title"], plan_id=plan["id"], start_at=it["from"])
        self._after_tool = (after_tool, asyncio.Event()) if after_tool else None
        return pid

    def on_tool_result(self, name: str) -> None:
        """엔진 바로 뒤(OutTap)를 도구 결과가 지남 — 잇는 설명이 그 결과를 기다리고 있으면 단계를 넣게 한다."""
        if self._after_tool is not None and self._after_tool[0] == name:
            self._after_tool[1].set()

    def step_of_seq(self, seq: int | None) -> Step | None:
        return self._by_seq.get(seq) if seq is not None else None

    # ---- 돌리기 ---------------------------------------------------------------
    async def _run(self) -> None:
        plan, steps = self.plan, self.steps  # 이 설명의 것(새 설명이 오면 self.* 는 바뀜)
        rt = self.rt
        reason = "done"
        try:
            if self._after_tool is not None:  # 잇는 설명 — 그 도구 결과가 엔진 뒤를 지나고 문맥에 들어간 뒤에
                try:
                    await asyncio.wait_for(self._after_tool[1].wait(), LEAD_WAIT_MAX)
                except asyncio.TimeoutError:
                    pass
                await asyncio.sleep(0.05)
            if self._lead is not None:
                try:
                    await asyncio.wait_for(self._lead.wait(), LEAD_WAIT_MAX)
                except asyncio.TimeoutError:
                    pass
            await self._wait_idle()
            await rt.emit({"type": _event(plan, "plan"), **{k: plan[k] for k in ("id", "title", "steps", "src", "diagram_title", "start", "resume")}, **({"ref": plan["ref"]} if plan["ref"] else {}),
                           "n": len(steps)})
            rt.log.write("explain-start", plan=plan["id"], source=plan["source"], ref=plan["ref"], steps=len(steps),
                         **({"resume_from": plan["start"]} if plan["resume"] else {}))
            self._in_steps = True
            for st in steps[plan["start"]:]:
                self._started, self._ended = asyncio.Event(), asyncio.Event()
                st.t_inject = rt.now()
                if getattr(rt, "voice_on", False) and not self._silent:  # 가상 직원 목소리 — 앞단이 바로 읽음
                    await self._speak_local(st)
                    continue
                if self.captions:  # 음성 입력 모드 — 화면 자막으로만(엔진에 넣지 않음), 단계 길이는 글자 수로 짐작
                    self._speech_started(st)
                    await asyncio.sleep(est_secs(st.say, self.fake_cps))
                    st.t_end, st.status = rt.now(), "spoken"
                    continue
                self._expect = st
                await rt.engine.inject(rt.worker, step_text(st.i, len(steps), st.say))
                try:
                    await asyncio.wait_for(self._started.wait(), STEP_START_TIMEOUT)
                except asyncio.TimeoutError:
                    st.status = "no-speech"
                    if self._expect is st:
                        self._expect = None
                    continue
                if self.has_audio:
                    try:
                        await asyncio.wait_for(self._ended.wait(), STEP_END_TIMEOUT)
                    except asyncio.TimeoutError:
                        st.status = "long"
                    if st.t_end is None:
                        st.t_end = rt.now()
                else:
                    await asyncio.sleep(est_secs(st.say, self.fake_cps))
                    st.t_end = rt.now()
                if st.status == "speaking":
                    st.status = "spoken"
        except asyncio.CancelledError:
            reason = self._reasons.pop(asyncio.current_task(), "cancelled")
        except Exception as e:  # 설명이 깨져도 세션은 둔다
            logger.warning(f"그림 설명 실패: {e}")
            reason = "error"
        finally:
            stray = self._stray
            if self.plan is plan:  # 새 설명으로 바뀌었으면 그 상태는 건드리지 않는다
                self._expect = self._play = None
                self._in_steps = False
                if reason == "interrupted":  # 사람 말로 끊김 — 그 말이 무대 보기 바꾸기면 이 단계부터 잇는다(resume)
                    left = next((st.i for st in steps if st.status in ("waiting", "speaking")), None)
                    self.interrupted = ({"plan": plan, "from": left, "t": rt.now(), "mono": time.monotonic()}
                                        if left is not None else None)
            await self._finish(plan, steps, reason, stray if self.plan is plan else 0)

    async def _speak_local(self, st: Step) -> None:
        await self.rt.voice.warmed()  # 목소리 서버가 깨는 중이면 기다린다 — 자막으로 넘긴 뒤에 지난 단계를 읽지 않게
        self._expect = st
        talk = await self.rt.voice.say(st.say)
        over = asyncio.ensure_future(talk.over.wait())
        started = asyncio.ensure_future(self._started.wait())
        try:
            await asyncio.wait({over, started}, timeout=STEP_START_TIMEOUT, return_when=asyncio.FIRST_COMPLETED)
            if not started.done():  # 소리를 내지 못함(목소리 서버) — 이 단계는 자막으로
                self._expect = self._play = None
                self._speech_started(st)
                await asyncio.sleep(est_secs(st.say, self.fake_cps))
            else:
                await asyncio.wait({over}, timeout=STEP_END_TIMEOUT)
        finally:
            over.cancel()
            started.cancel()
        st.t_end = st.t_end if st.t_end is not None else self.rt.now()
        st.status = "spoken"

    async def _wait_idle(self) -> None:
        rt = self.rt
        waited = 0.0
        while (rt.responding or rt.speaking or rt.tools_in_flight) and waited < IDLE_WAIT_MAX:
            await asyncio.sleep(0.05)
            waited += 0.05

    async def _finish(self, plan: dict, steps: list[Step], reason: str, stray: int) -> None:
        rows, prev_end = [], None
        for st in steps:
            rows.append(st.row(prev_end))
            prev_end = st.t_end if st.t_end is not None else prev_end
        no_speech = sum(1 for st in steps if st.status in ("no-speech", "waiting"))
        text_off = sum(1 for r in rows if r.get("match") is not None and r["match"] < TEXT_MATCH_MIN)
        gaps = [r["gap"] for r in rows if r.get("gap") is not None]
        lags = [r["emit_lag"] for r in rows if r.get("emit_lag") is not None]
        summary = {
            "plan": plan["id"], "source": plan["source"], "reason": reason, "steps": len(steps),
            **({"resume_from": plan["start"]} if plan.get("resume") else {}),
            "diagram_kind": (plan.get("src") or "").split(maxsplit=1)[0] if (plan.get("src") or "").strip() else "",  # 설명한 그림 종류
            "spoken": sum(1 for st in steps if st.status in ("spoken", "long")),
            "no_speech": no_speech if reason == "done" else 0, "stray": stray, "text_off": text_off,
            "mismatch": (no_speech if reason == "done" else 0) + stray + text_off,
            "gap_max": max(gaps) if gaps else None, "gap_mean": round(sum(gaps) / len(gaps), 3) if gaps else None,
            "emit_lag_max": max(lags) if lags else None, "rows": rows,
        }
        self.history.append(summary)
        self.rt.log.write("explain-end", **{k: v for k, v in summary.items() if k != "rows"})
        for r in rows:
            self.rt.log.write("explain-step", plan=plan["id"], **r)
        # 바뀐 것(replaced)도 끝을 알린다 — 화면이 그 설명 말풍선의 「지금 단계」를 지움(무대는 새 계획 id 만 따름)
        await self.rt.emit({"type": _event(plan, "focus-end"), "plan": plan["id"], "reason": reason})

    # ---- 엔진 바로 뒤(OutTap)에서 ----------------------------------------------------
    def on_gen_start(self, seq: int) -> None:
        if not self.active:
            return
        if self._expect is not None:
            st, self._expect = self._expect, None
            st.seq, st.t_gen = seq, self.rt.now()
            self._by_seq[seq] = st
        elif self._in_steps:
            self._stray += 1
        elif self._lead is not None:
            self._lead.set()  # 앞말 응답이 시작됨 — 그 말이 끝나면(_wait_idle) 단계를 넣는다  # 설명 중에 단계가 아닌 응답이 시작됨(알림 · 엔진의 덧말)

    def on_bot_text(self, seq: int | None, text: str) -> None:
        st = self.step_of_seq(seq)
        if st is not None:
            st.spoken = (st.spoken + " " + text).strip()

    # ---- 들리는 자리(PlayTap)에서 ---------------------------------------------------
    def on_play_response_start(self, seq: int | None) -> None:
        st = self.step_of_seq(seq)
        if st is None or not self.active or st.t_play is not None:
            return  # 이미 들리기 시작한 단계 — 같은 응답의 둘째 시작 프레임(답 말이 둘인 응답)이 강조를 다시 보내지 않게
        if self.has_audio:
            self._play = st  # 첫 소리를 기다림
        else:
            self._speech_started(st)

    def on_play_speech_start(self) -> None:
        if self._play is not None:
            st, self._play = self._play, None
            self._speech_started(st)

    def on_play_response_end(self, seq: int | None) -> None:
        st = self.step_of_seq(seq)
        if st is None:
            return
        if self._play is st:  # 소리 없이 끝난 응답
            self._play = None
        if st.t_play is not None and st.t_end is None and self.has_audio:
            st.t_end = self.rt.now()
            if self._ended is not None:
                self._ended.set()

    def _speech_started(self, st: Step) -> None:
        st.t_play = self.rt.now()
        st.status = "speaking"
        if self.plan is not None and st in self.steps:
            self.rt._emit_soon({"type": _event(self.plan, "focus"), "plan": self.plan["id"], "step": st.i, "n": len(self.steps)})
            st.t_emit = self.rt.now()
        if self._started is not None:
            self._started.set()


class PlayTap(FrameProcessor):
    """transport.output 바로 뒤 — 프레임이 여기 오는 때가 사람이 그 소리를 듣는 때다(소리가 아닌 프레임도 앞 소리 뒤에 옴)."""

    def __init__(self, rt: "VoiceRuntime"):
        super().__init__(name="PlayTap")
        self.rt = rt

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        ex = self.rt.explainer
        if direction == FrameDirection.DOWNSTREAM and ex is not None:
            if isinstance(frame, SpokenMark):
                self.rt.voice.played(frame)
                return
            if isinstance(frame, LLMFullResponseStartFrame):
                ex.on_play_response_start(_seq(frame))
            elif isinstance(frame, (BotStartedSpeakingFrame, OutputAudioRawFrame)):
                ex.on_play_speech_start()
            elif isinstance(frame, LLMFullResponseEndFrame):
                ex.on_play_response_end(_seq(frame))
            elif isinstance(frame, BotStoppedSpeakingFrame) and ex._play is None and ex.active:
                # 응답 끝 프레임보다 말 멈춤이 먼저 오면(엔진 판마다 다를 수 있음) 그 단계 말 끝으로
                for st in ex.steps:
                    if st.status == "speaking" and st.t_end is None:
                        ex.on_play_response_end(st.seq)
        await self.push_frame(frame, direction)


def _seq(frame: Frame) -> int | None:
    md: Any = getattr(frame, "metadata", None)
    return md.get(SEQ_KEY) if isinstance(md, dict) else None


def stamp(frame: Frame, seq: int) -> None:
    md = getattr(frame, "metadata", None)
    if isinstance(md, dict):
        md[SEQ_KEY] = seq


def now_s() -> float:
    return time.monotonic()
