"""음성 세션 하나(한 사람 · 한 연결)의 Pipecat 파이프라인.

  [transport.input] → InTap → user 집계 → UpTap → 엔진(LLM) → (LocalVoice) → OutTap → [transport.output] → PlayTap → assistant 집계

- InTap: 화면에서 글로 보낸 말(send-text)을 사람 말로 적는다(오케스트레이터 알림은 사람 말이 아님).
- OutTap: 엔진이 받아쓴 사람 말(TranscriptionFrame)을 적고, 엔진이 한 말을 모으고, 말하는 중인지 본다.
- LocalVoice(가상 직원 목소리를 고른 연결에만): 엔진의 글을 이 맥의 목소리로 바꾼다(localvoice.py).
- SayDispatcher: say 큐 → 말하는 중이 아니면 바로, 말하는 중이면 끝난 뒤(--urgent 는 곧바로) 대화에 넣는다.
- PlayTap(transport.output 바로 뒤) · Explainer: 그림 설명 — 단계마다 말하게 하고 그 말이 들리기 시작할 때 화면에 강조를 알린다(explain.py).
transport 없이도 돈다(시험 · A/B 측정 틀이 글로 사람 말을 넣는다).
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from loguru import logger
from pipecat.frames.frames import (
    BotSpeakingFrame,
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    ErrorFrame,
    Frame,
    FunctionCallInProgressFrame,
    FunctionCallResultFrame,
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    LLMRunFrame,
    LLMTextFrame,
    OutputAudioRawFrame,
    TranscriptionFrame,
    TTSTextFrame,
    UserSpeakingFrame,
    UserStartedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.workers.runner import WorkerRunner

from .board import Board, mask
from . import boardview  # 보드 보기(칸반 · 목록 · 처리 현황 · 요청)를 무대에 — show_board · say --board
from . import discussions, screenctx, sources  # 논의 기록 · 지금 화면에 떠 있는 것 · 답의 출처(12-27 voice-front-grounded-and-verbatim)
from . import engine_end  # 엔진 연결이 끝난 까닭 · 되풀이되는 오류
from . import pictures  # 띄운 그림을 엔진에 실제 그림으로(aicto-sees-open-picture)
from . import convctx  # 대화 맥락(화면 칸반에서 고른 change)
from .waitcue import WaitCue  # 도구를 찾는 동안 화면 표시 · 효과음 신호(12-20 voice-front-tool-wait-cue)
from .config import Config
from .diagram import diagram_blocks, last_stage_diagram, outline, validate_steps
from .dictation import DICTATION, REALTIME, modes_for
from .engines import Engine, build_engine, tools_schema
from .explain import Explainer, PlayTap, stamp
from .localvoice import MARK, REASONS, AnswerFrame, LocalVoice, Talk, VoiceClient
from .inbox import VoiceInbox
from . import review as review_mod
from . import tv as tv_mod  # 저널 TV 모드에서 묻기
from .history import ANSWERS, ConversationLog, resume_summary
from .prompts import NOTICE_MARK, RENEW_HEAD, RESUME_HEAD, REVIEW_MARK, STEP_MARK, basis_note, notice_text, opening_text, spoken_of
from .tools import BRIEF_ACTS, READBACK_TTL_SECS, STAGE_MODES, FactoryTools, Session
from .usage import UsageMeter
# 알림 · 첫마디 · 앞 연결 기록의 그림도 엔진의 그림 목록으로(2026-12-20 voice-front-stage-stale-focus)
from .diagram import engine_diagrams, engine_view, last_diagram_md  # noqa: E402
from .prompts import diagrams_note  # noqa: E402

IDLE_WAIT_MAX_SECS = 30.0
IDLE_SESSION_SECS = 600


class TranscriptLog:
    """받아쓴 글 · 엔진 말 · 도구 호출을 맥에만 남긴다(<voice_dir>/log/YYYY-MM-DD.jsonl, 기본 30일)."""

    def __init__(self, voice_dir: Path, engine: str, days: int = 30):
        self.dir = Path(voice_dir) / "log"
        self.engine = engine
        self.days = days
        self.rows: list[dict] = []
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            os.chmod(self.dir, 0o700)
            self._prune()
        except OSError:
            pass

    def _prune(self) -> None:
        cutoff = (datetime.now() - timedelta(days=self.days)).strftime("%Y-%m-%d")
        for p in self.dir.glob("*.jsonl"):
            if p.stem < cutoff:
                p.unlink(missing_ok=True)

    def write(self, kind: str, **kw: Any) -> None:
        row = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "engine": self.engine, "kind": kind, **mask(kw)}
        self.rows.append(row)
        try:
            path = self.dir / f"{datetime.now():%Y-%m-%d}.jsonl"
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def audit(self, row: dict) -> None:
        self.write(row.get("kind", "tool"), **{k: v for k, v in row.items() if k != "kind"})


class InTap(FrameProcessor):
    def __init__(self, rt: "VoiceRuntime"):
        super().__init__(name="InTap")
        self.rt = rt

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMMessagesAppendFrame) and direction == FrameDirection.DOWNSTREAM:
            for m in frame.messages:
                if isinstance(m, dict) and m.get("role") == "user":
                    text = m.get("content") if isinstance(m.get("content"), str) else ""
                    if text and not text.startswith((NOTICE_MARK, STEP_MARK, REVIEW_MARK)):  # 앞단이 넣은 알림 · 단계 · 검토 메모는 사람 말이 아님
                        self.rt.note_user(text, via="text")
                        await asyncio.gather(self.rt.pictures.before_turn(), self.rt.review.before_turn())  # 떠 있는 그림 · 판서가 말보다 먼저 가게
                        if hasattr(self.rt.engine.llm, "note_user_turn"):
                            self.rt.engine.llm.note_user_turn()  # 이 글에 이은 응답이 되읽기면 앞말을 내보내지 않는다(realtime_engine)
                        self.rt.waitcue.turn_end()  # 글로 보냄 = 말이 끝난 것 — 「생각 중」
                        self.rt.explainer.cancel("interrupted")  # 설명 중에 사람이 글로 말함
        await self.push_frame(frame, direction)


class UpTap(FrameProcessor):
    """OpenAI Realtime 은 받아쓴 사람 말을 위쪽(UPSTREAM)으로 보내고 user 집계가 그것을 삼킨다 —
    엔진과 user 집계 사이에서 센다(아래쪽으로 보내는 엔진은 OutTap 이 셈)."""

    def __init__(self, rt: "VoiceRuntime"):
        super().__init__(name="UpTap")
        self.rt = rt

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, InputAudioRawFrame) and direction == FrameDirection.DOWNSTREAM:
            # 엔진 바로 앞에서 받은 사람 소리(시각 · 바이트 · 표본률) — 측정 틀이 형식 · 실시간 속도를 확인한다
            now = time.monotonic()
            self.rt.audio_in.append((now, len(frame.audio), frame.sample_rate, frame.num_channels,
                                     _is_silence(frame.audio)))
            # 다시 받아쓰기용 소리(최근 30초, 이 맥 메모리에만)
            self.rt.audio_raw.append((now, frame.audio, frame.sample_rate, frame.num_channels))
            self.rt.review.on_audio(frame.audio, frame.sample_rate, frame.num_channels)  # 검토 장면이 열려 있으면 그 사람 목소리(review.py)
        elif isinstance(frame, TranscriptionFrame) and not isinstance(frame, InterimTranscriptionFrame) \
                and direction == FrameDirection.UPSTREAM:
            self.rt.note_transcript(frame)
        elif isinstance(frame, ErrorFrame):  # 엔진 · 소리 길의 오류 — 그대로 올리면 화면에 하나씩 뜬다. 합쳐서 우리말로 알린다
            end = engine_end.of_exception(frame.exception) if frame.exception is not None and frame.processor is self.rt.engine.llm else None
            if end is not None and end[0] in engine_end.FINAL:
                self.rt._engine_ended(*end)
                return
            self.rt.note_error("", f"{type(frame.processor).__name__}: {engine_end.scrub(mask(frame.error))[:300]}")
            return
        await self.push_frame(frame, direction)


def _is_silence(audio: bytes) -> bool:
    """PCM16 조각이 무음(전부 0)인지 — 측정 틀이 말 조각과 무음을 나눠 보려고."""
    return not any(audio)


class OutTap(FrameProcessor):
    """엔진 말 모으기: 음성-음성 엔진은 같은 글을 LLMTextFrame · TTSTextFrame 둘로 내보내므로(Pipecat 1.18 Gemini Live)
    한 응답에 TTSTextFrame 이 있으면 그것만, 없으면(fake 등 글 엔진) LLMTextFrame 을 쓴다."""

    def __init__(self, rt: "VoiceRuntime"):
        super().__init__(name="OutTap")
        self.rt = rt
        self._llm: list[str] = []
        self._tts: list[str] = []

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        rt = self.rt
        if isinstance(frame, TranscriptionFrame) and not isinstance(frame, InterimTranscriptionFrame) \
                and direction == FrameDirection.DOWNSTREAM:
            rt.note_user(frame.text, via="voice")
        elif isinstance(frame, LLMFullResponseStartFrame):
            rt.responding = True
            # 응답 하나 = 번호 하나. OpenAI Realtime(Pipecat 1.18)은 한 응답에 시작 프레임을 두 번 이상 보낸다 — response.create 를
            # 보낼 때와 답 말(assistant item)이 생길 때마다. 끝 프레임은 response.done 에 한 번. 그래서 끝을 보기 전의 시작은 같은 응답으로
            # 센다(V-1219-08: 두 번째 시작을 새 응답으로 세어 단계 말을 「끼어든 응답」으로 세고, 단계 말이 설명 말풍선에 묶이지 않았음).
            new = not rt.response_open
            if new:
                rt.response_seq += 1
                rt.response_open = True
                rt.mark("bot_response_start")
            if direction == FrameDirection.DOWNSTREAM:
                stamp(frame, rt.response_seq)  # 응답 번호 — 들리는 자리(PlayTap)에서 어느 응답인지 안다
                if new:
                    rt.explainer.on_gen_start(rt.response_seq)
        elif isinstance(frame, AnswerFrame):  # 이 맥 목소리 — 답 글은 소리보다 먼저 화면에(「찾는 중」은 첫 소리까지 둠)
            frame.talk.seq = rt.response_seq
            if frame.talk.kind == "say" and rt.explainer.step_of_seq(rt.response_seq) is None:
                rt.log.write("read", chars=len(frame.text))  # 알림 카드로 이미 보이는 글(음성 입력의 읽어 주기) — 말풍선을 또 만들지 않음. 글은 say 줄에 있음
                return
            rt.mark("first_bot_text")
            rt.note_bot(frame.text)
            if frame.talk.failed:  # 소리가 오지 않을 답 — 글이 곧 답이다
                rt.waitcue.answer_start("text")
            return
        elif isinstance(frame, (LLMTextFrame, TTSTextFrame)) and direction == FrameDirection.DOWNSTREAM:
            if frame.metadata.get(MARK):  # 이 맥 목소리가 읽기 시작한 문장 — 글은 위에서 이미 적음
                rt.waitcue.answer_start("text")
            elif frame.text:
                rt.waitcue.answer_start("text")  # 답 글이 시작됨 — 「찾는 중」 거둠(글 답 · 음성 입력)
                if not self._llm and not self._tts:
                    rt.mark("first_bot_text")
                (self._tts if isinstance(frame, TTSTextFrame) else self._llm).append(frame.text)
        elif isinstance(frame, (OutputAudioRawFrame,)) and direction == FrameDirection.DOWNSTREAM:
            rt.note_bot_audio(len(frame.audio), frame.sample_rate, frame.num_channels)
        elif isinstance(frame, InterruptionFrame):
            rt.mark("interruption")
            rt.waitcue.answer_start("interrupted")
            if rt.voice is not None:
                rt.responding = False  # 이 맥 목소리의 끊긴 말에는 끝 프레임이 오지 않는다 — 두면 다음 알림이 30초를 기다린다
            rt.response_open = False  # 끊긴 응답은 끝 — 끝 프레임이 끼어들기에 버려져도 다음 응답을 같은 번호로 묶지 않게
            rt.explainer.cancel("interrupted")  # 사람이 끼어들면 그림 설명을 멈춘다
        elif isinstance(frame, LLMFullResponseEndFrame):
            rt.responding = False
            rt.response_open = False
            if direction == FrameDirection.DOWNSTREAM:
                stamp(frame, rt.response_seq)
            self._flush()
        elif isinstance(frame, BotStartedSpeakingFrame):
            if not rt.speaking:
                rt.mark("first_bot_audio")
            rt.waitcue.answer_start("audio")  # 답 소리가 시작됨 — 「찾는 중」 거둠
            rt.speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            rt.speaking = False
            rt.waitcue.speaking_stopped()  # 앞말이 끝났는데 도구가 아직 돌면 그때부터 「찾는 중」
            self._flush()
        elif isinstance(frame, FunctionCallInProgressFrame) and direction == FrameDirection.DOWNSTREAM:
            rt.waitcue.tool_start(frame.function_name, rt.speaking)  # 도구를 부름 — 「찾는 중」 + 효과음 신호
            rt.tool_calls.append({"name": frame.function_name, "args": dict(frame.arguments or {}), "t": rt.now()})
            rt.tools_in_flight.add(frame.tool_call_id)
        elif isinstance(frame, FunctionCallResultFrame) and direction == FrameDirection.DOWNSTREAM:
            rt.tool_results.append({"name": frame.function_name, "result": frame.result, "t": rt.now()})
            if frame.properties is None or getattr(frame.properties, "is_final", True):
                rt.tools_in_flight.discard(frame.tool_call_id)
            rt.explainer.on_tool_result(frame.function_name)  # 끊긴 설명 잇기(stage_view)는 그 결과가 지난 뒤에 단계를 넣음
        await self.push_frame(frame, direction)

    def _flush(self) -> None:
        parts = self._tts or self._llm
        text = "".join(parts).strip()
        self._llm, self._tts = [], []
        if text:
            self.rt.note_bot(text)


class SayDispatcher:
    def __init__(self, rt: "VoiceRuntime"):
        self.rt = rt
        self.queue: asyncio.Queue[dict] = asyncio.Queue()
        self.task: asyncio.Task | None = None
        self.delivered: list[dict] = []

    def start(self) -> None:
        if self.task is None:
            self.task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except (asyncio.CancelledError, Exception):
                pass
            self.task = None

    async def submit(self, item: dict) -> None:
        if item.get("urgent"):
            await self._deliver(item)
        else:
            await self.queue.put(item)

    async def _loop(self) -> None:
        while True:
            item = await self.queue.get()
            waited = 0.0
            while self.rt.busy() and waited < IDLE_WAIT_MAX_SECS:
                await asyncio.sleep(0.1)
                waited += 0.1
            await self._deliver(item)

    async def _deliver(self, item: dict) -> None:
        if not self.rt.relay and self.rt.tools.inbox.is_hushed(item.get("ref", "")):  # 고객 비공개 장면을 보며 물은 것의 답 — 엔진에 넣지 않고 화면에만
            self.delivered.append(item)
            self.rt.log.write("say", id=item.get("id"), ref=item.get("ref"), hush=True)
            await self.rt.emit({"type": "notice", "text": spoken_of(item), "ref": item.get("ref", ""), "urgent": bool(item.get("urgent")), "md": item.get("md") or None})
            if item.get("board"):
                await self.rt.boards.offer(item["board"], ref=item.get("ref", ""), hush=True)
            return
        steps = item.get("steps") or []
        spoken = spoken_of(item)
        md = item.get("md") or None
        if md:
            self.rt.remember_diagram(md, "")
        # say --board: 보드 보기를 무대의 그림으로(단계는 이 보기의 요소를 짚음) — 화면에는 알림 카드 뒤에 보낸다(본문 그림보다 보드가 무대에 남게)
        board_msg = await self.rt.boards.offer(item["board"], emit=False, ref=item.get("ref", "")) if item.get("board") else None
        self.rt.sources.found([sources.of_notice(item.get("ref", "")), *(f"작업 채팅이 댄 자리 · {b}" for b in item.get("basis") or [])], self.rt.response_seq)  # 이 알림을 전하는 말의 출처
        self.rt.tools.note_urls({"text": item.get("text"), "md": md}, "say")  # 알림에 나온 주소는 열어도 됨
        # 그림 설명 중에 알림을 넣는다(급한 알림 · 30초를 기다리고도 설명이 안 끝남) — 설명을 멈추고 알림을 전한다(끼어든 응답이 되지 않게)
        self.rt.explainer.cancel("notice")
        if item.get("urgent") and self.rt.relay and self.rt.voice is not None:
            await self.rt.hush()  # 급한 알림 — 읽던 말을 멈추고 먼저
        # 단계 설명(say --steps)이 있고 말할 글이 따로 없으면 「화면에 정리해 뒀어요」를 말하지 않고 곧바로 단계로 설명한다
        lead = (item.get("text") or "").strip() if steps else spoken
        # 본문의 그림 목록(번호 · 제목 · 종류 · 요소 id)을 알림에 함께 — 엔진이 「그 그림의 ○○ 부분 설명해 줘」를 explain_diagram 으로 짚게.
        # 앞단의 목록(rt.diagrams)에서 만든다 — say --board 가 함께 오면 무대에 남는 보드 보기가 목록이라 번호가 같다
        views = self.rt.diagram_views() if (md and diagram_blocks(md)) or board_msg else []
        # (12-20 ask-orchestrator-when-unknown) --ref 가 질문 번호면 알림 머리 · 화면 카드에 「접수」를 쓰지 않는다
        asked = self.rt.ref_asked(item.get("ref", ""))
        try:
            if lead:
                note = basis_note(item, self.rt.tools.inbox.is_why(item.get("ref", "")))
                await self.rt.engine.inject(self.rt.worker, notice_text(lead + note, item.get("ref", ""), bool(item.get("urgent")), asked=asked)
                                            + mask(diagrams_note(views)))
        except Exception as e:  # 엔진이 끊겼으면 파일 큐로 돌린다
            logger.warning(f"say 전달 실패 — 파일 큐로: {e}")
            if self.rt.on_say_failed:
                self.rt.on_say_failed(item)
            return
        self.delivered.append(item)
        self.rt.log.write("say", id=item.get("id"), ref=item.get("ref"), urgent=bool(item.get("urgent")),
                          text=item.get("text", ""), md_chars=len(md or ""), steps=len(steps), diagrams=len(views) if lead else 0)
        await self.rt.emit({"type": "notice", "text": lead, "ref": item.get("ref", ""),
                            "urgent": bool(item.get("urgent")), "md": md, **({"asked": True} if asked else {})})
        if board_msg:
            await self.rt.emit(board_msg)
        if lead and self.rt.relay and self.rt.voice_on:  # 음성 입력의 「읽어 주기」 — 짧은 말만(본문은 화면에)
            await self.rt.voice.say(lead)
        if steps:
            self.rt.start_explain(steps, source="say", ref=item.get("ref", ""), after_lead=bool(lead))


class VoiceRuntime:
    def __init__(
        self,
        cfg: Config,
        who: str,
        *,
        transport=None,
        pending: list[dict] | None = None,
        tools_kw: dict | None = None,
        on_say_failed=None,
        rtvi: bool | None = None,
        history: ConversationLog | None = None,
        resume: list[dict] | None = None,
        mode: str | None = None,
        local_voice: bool = False,
        quiet: bool = False,
        tv: dict | None = None,
    ):
        self.cfg = cfg
        self.who = who
        self.tv = tv  # 저널 TV 모드에서 물은 것 {key, question, item} — 그 일 하나만 아는 대화(tv.py)
        # 방식(dictation.py) — 음성 입력(글로만 답함 · 자막 · 로컬 받아쓰기)이나 실시간 대화. 주지 않았거나 이 엔진이 못 여는 방식이면
        # 실시간 대화(사람마다의 기본 · 기억은 앞단 Front 가 골라 줌 — 시험 · 측정 틀은 지금처럼 실시간 대화)
        self.mode = mode if mode in modes_for(cfg.engine) else REALTIME
        # 음성 입력(dictation)은 엔진 없이 — 사람 글은 오케스트레이터로 바로 가고(dictation.py /api/dictation/send), 이 세션은 답(say)을 화면에 보내는 길만 쥔다
        self.relay = self.mode == DICTATION
        self.quiet = quiet and not self.relay  # 물음을 가지고 여는 연결 — 인사 없이 그 물음에 바로 답한다
        # 가상 직원 목소리 — 엔진은 글로 답하고 이 맥이 소리를 만든다(실시간 대화) · 작업 채팅의 답을 읽어 준다(음성 입력)
        self.voice: LocalVoice | None = None
        if local_voice:
            self.voice = LocalVoice(VoiceClient(cfg.persona_tts_url, cfg.persona_first_wait, cfg.persona_stall_wait),
                                    on_fail=self._voice_failed, on_cut=self._voice_cut, on_done=self._voice_done)
        # 대화 이어 붙이기(history.py) — 화면에 보낸 것을 그 사람의 기록에 남기고, 앞 연결의 기록(resume)은 새 엔진 지시문에 요약으로
        self.history = history or ConversationLog(None, who)
        self.carried = [it for it in (resume or []) if it.get("type") in ("user", "bot")]
        self.transport = transport
        self.pending = list(pending or [])
        self.on_say_failed = on_say_failed
        self.log = TranscriptLog(cfg.voice_dir, cfg.engine, cfg.log_days)
        self.session = Session(who)
        board = tv_mod.OpenBoard(cfg.state_dir, repos_file=cfg.repos_file, key=tv["key"]) if tv else Board(cfg.state_dir, repos_file=cfg.repos_file)
        self.tools = FactoryTools(board, VoiceInbox(cfg.voice_inbox), self.session,
                                  audit=self._audit, only=tv_mod.TOOLS if tv else None, **(tools_kw or {}))
        # 쌓인 알림의 본문에 그림이 있으면 첫마디에 그 그림 목록도 — 앱 _ready 가 마지막으로 기억하는 본문과 같게
        # (단계가 있는 마지막 알림의 본문이 앞섬, 없으면 그림이 든 마지막 본문)
        steps_md = [str(it.get("md") or "") for it in self.pending if it.get("steps")][-1:]
        opening_md = steps_md[0] if steps_md and diagram_blocks(steps_md[0]) else last_diagram_md(self.pending)
        if any(it.get("board") for it in self.pending):  # 쌓인 보드 보기는 _ready 가 그때 만든다 — 요소를 아직 몰라 목록을 붙이지 않음
            opening_md = ""
        self._asked_refs: dict[str, bool] = {}  # 번호 → 질문 번호인지(ref_asked — voice-inbox 를 한 번만 읽음)
        opening = (opening_text(self.pending, asked=self.ref_asked, why=self.tools.inbox.is_why) + mask(diagrams_note(engine_diagrams(opening_md)))) if self.pending else None
        if tv:  # 첫 말 = 화면에서 물은 것
            opening = tv["question"]
        self.engine: Engine = build_engine(cfg, self.tools, has_opening=bool(opening), mode=self.mode, local_voice=local_voice)
        if tv:
            rules = tv_mod.instructions(tv["item"], local_voice)
            if hasattr(self.engine.llm, "carry_over"):  # 공장 전체를 맡는 지시문 대신 이 소식만
                self.engine.llm.base_instructions = rules
                self.engine.llm.carry_over("")
            else:
                opening = rules + "\n\n[물음] " + opening
        if self.voice is not None and hasattr(self.engine.llm, "on_held"):  # 들려줄지 아직 모르는 글의 첫 문장을 미리 만들어 둠
            self.engine.llm.on_held, self.engine.llm.on_held_drop = self.voice.peek, self.voice.drop_peek_soon
        self.resume_text = resume_summary(resume or [], RESUME_HEAD) if resume else ""
        if self.resume_text:  # 앞 연결에서 띄운 마지막 그림 본문의 그림 목록도(화면은 그 그림을 「그림 다시 열기」로 둠)
            self.resume_text += mask(diagrams_note(engine_diagrams(last_diagram_md(resume or []))))
        if self.resume_text and hasattr(self.engine.llm, "carry_over"):  # 새 엔진 세션 지시문에 앞 연결 요약(세션 잇기와 같은 길)
            self.engine.llm.carry_over(self.resume_text)
        if hasattr(self.engine.llm, "event_sink"):  # 엔진 서버 사건을 기록에(openai-realtime)
            self.engine.llm.event_sink = self._on_engine_event
        if hasattr(self.engine.llm, "on_end"):
            self.engine.llm.on_end, self.engine.llm.on_error = self._engine_ended, self.note_error
        self.engine_end: tuple[str, str] | None = None  # 엔진 연결이 끝난 까닭 — 이 대화는 여기서 끝난다
        self.errors = engine_end.Merged(time.monotonic)
        self.client_ready = asyncio.Event()
        if hasattr(self.engine.llm, "on_empty_transcript") and self.engine.retranscribe is not None:
            self.engine.llm.on_empty_transcript = self._on_empty_transcript
        self.context = LLMContext(messages=[] if self.quiet else self.engine.opening_messages(opening), tools=tools_schema(self.engine.more_tools, tv_mod.TOOLS if tv else None))
        self._opens_quietly = self.quiet and hasattr(self.engine.llm, "open_quietly")  # 첫 문맥에서 늘 답하는 엔진 — 첫 문맥을 보내지 않고 연다
        if self._opens_quietly:
            self.engine.llm.open_quietly(self.context)
        pair = LLMContextAggregatorPair(self.context)
        procs: list[FrameProcessor] = []
        if transport is not None:
            procs.append(transport.input())
        procs += [InTap(self), pair.user(), UpTap(self), self.engine.llm, *([self.voice] if self.voice else []), OutTap(self)]
        if transport is not None:
            procs.append(transport.output())
        procs += [PlayTap(self), pair.assistant()]
        self.worker = PipelineWorker(
            Pipeline(procs),
            params=PipelineParams(enable_metrics=True),
            enable_rtvi=(transport is not None) if rtvi is None else rtvi,
            # 사람 말(소리 · 글) · 엔진 말이 10분 동안 없으면 세션을 닫는다(글로만 주고받는 경우도 셈).
            # 엔진이 없으면 비용이 들지 않으니 이 맥 화면은 답을 기다리며 열어 둔다 — 외부 접속(ngrok) 화면은 그대로 10분(살아 있는 외부 세션이
            # 터널을 붙잡아 저절로 닫히지 않게 — tunnel.remote_busy)
            idle_timeout_secs=tv_mod.IDLE_SECS if tv else None if (self.relay and who != "remote-key") else IDLE_SESSION_SECS,
            idle_timeout_frames=(BotSpeakingFrame, InterimTranscriptionFrame, TranscriptionFrame, UserSpeakingFrame,
                                 UserStartedSpeakingFrame, LLMMessagesAppendFrame, LLMFullResponseStartFrame),
        )
        self.dispatcher = SayDispatcher(self)
        # 화면(RTVI)이 준비된 뒤에 첫 문맥을 보낸다 — 그 전에 말하면 화면에 글이 뜨지 않는다.
        self.on_ready = None
        self.rtvi_on = (transport is not None) if rtvi is None else rtvi
        if self.rtvi_on:
            @self.worker.rtvi.event_handler("on_client_ready")
            async def _client_ready(_rtvi):
                self.client_ready.set()
                if self.engine_end is not None:  # 화면이 준비되기 전에 엔진이 닫힘 — 쌓인 알림은 다음 연결에 둔다
                    return
                if self.on_ready is not None:
                    await self.on_ready()
                else:
                    await self.kickoff()
        self.responding = False
        self.speaking = False
        self.alive = False
        self.t0 = time.monotonic()
        self.marks: list[tuple[str, float]] = []
        self.user_lines: list[dict] = []
        self.bot_lines: list[dict] = []
        self.tool_calls: list[dict] = []
        self.tool_results: list[dict] = []
        self.audio_chunks: list[tuple[float, float]] = []
        self.tools_in_flight: set[str] = set()
        self.response_seq = 0  # 엔진 응답 번호 — 같은 응답의 말은 화면에서 말풍선 하나로
        self.response_open = False  # 응답 시작 프레임을 보고 아직 끝 프레임을 못 봄(그 사이의 시작 프레임은 같은 응답)
        self.screens: list[dict] = []
        self.tools.on_screen = self._on_screen
        # 그림 설명(무대 · 실시간 포커스) — 소리 없는 엔진(fake)은 말 길이를 글자 수로 짐작한다. 음성 입력 모드는 자막으로만(엔진에 넣지 않음)
        captions = self.mode == DICTATION
        self.explainer = Explainer(self, has_audio=(self.engine.name != "fake" or bool(cfg.fake_voice_wav)) and not captions,
                                   fake_cps=cfg.caption_cps if captions else cfg.fake_cps, captions=captions)
        self.diagram: dict | None = None  # 마지막 그림 본문의 첫 그림 뼈대(say --steps 가 기본으로 설명하는 그림)
        self.diagrams: list[dict] = []  # 마지막 그림 본문의 그림들 [{src, title, outline}] — explain_diagram 의 diagram 번호
        self.stage_diagram: dict | None = None  # 지금 무대의 그림 — 마지막 그림 본문의 첫 그림, 그 뒤 설명 계획이 고른 그림
        self.diagram_title = ""
        self.tools.on_explain = self._on_explain
        self.tools.on_briefing = self._on_briefing  # 주간 보고 띄우기 · 넘기기
        self.tools.on_stage_view = self._on_stage_view  # 무대 크게 보기 · 원래대로(V-1219-11)
        self.sources = sources.Sources()  # 도구 결과 → 다음 답 말풍선의 출처(sources.py)
        self.answers: list[dict] = []  # 출처가 있는 답(논의 기록이 「그때 확인한 답」으로 씀)
        self.stage_last = last_stage_diagram(resume or [])  # 앞 연결 기록의 마지막 그림(화면은 「그림 다시 열기」로 둠)
        self.waitcue = WaitCue(self._emit_soon, self.now, sound=self.mode != DICTATION, sound_delay=cfg.waitcue_sound_delay)  # 효과음은 실시간 대화만(waitcue.py)
        self.tools.on_event = self._emit_soon  # 영상 팝업 · 새 탭(show_video · open_link — media.py)
        self.boards = boardview.attach(self)  # 보드 보기 — 무대의 「지금 그림」을 보드로(설명 계획 id 는 col: · card: · bar: …)
        self.tools.on_result = lambda name, args, result: self.sources.found([sources.of(name, args, result)], self.response_seq)
        self.tools.readback_card = True  # 되읽기는 소리 없이 화면 카드로(PO 12-27)
        self.screenctx = screenctx.attach(self)  # 지금 화면에 떠 있는 change · 문서 · 그림(screenctx.py)
        self.screenctx.restore(resume or [])
        self.session.screen = self.screenctx.here  # 접수함 · 대화 기록에 남는 자리(엔진에는 가지 않는다)
        self.session.context = lambda: (self.convctx.current or {}).get("key") or ""
        self.session.unheard = self._unheard
        self.session.said.carry(resume or [])  # 앞 연결에서 아직 넘기지 않은 말
        self.heard_items: set[str] = set()  # 받아쓴 글이 온(또는 빈칸으로 끝난) 말의 번호
        self.convctx = convctx.attach(self)  # 대화 맥락 — 화면 칸반에서 고른 change 로 도구 · 작업 채팅 줄을 한정(convctx.py)
        self.pictures = pictures.attach(self)  # 띄운 그림 — 화면의 보고 → 엔진 · show_picture(pictures.py)
        self.discussions = discussions.attach(self)  # 논의 기록(discussions.py)
        self.discussions.carry(resume or [])
        # 토큰 사용량 → 추정 비용(화면 비용 칩 · 날짜별 합계 — usage.py). 사용량을 주는 엔진(openai-realtime · 가짜 usage 의 fake)만
        self.usage_meter: UsageMeter | None = None
        llm = self.engine.llm
        if self.relay:  # 음성 입력 — 엔진 차례 0(엔진이 없음), 받아쓰기는 이 맥(0원 · local-stt 줄)
            self.usage_meter = UsageMeter(cfg.voice_dir, cfg.openai_realtime_model, mode=DICTATION)
        elif hasattr(llm, "on_usage") and (cfg.engine == "openai-realtime" or getattr(llm, "fake_usage", None)):
            self.usage_meter = UsageMeter(cfg.voice_dir, cfg.persona_model if local_voice else cfg.openai_realtime_model,
                                          cfg.openai_transcribe_model or "gpt-realtime-whisper", cfg.openai_retranscribe_model)
            llm.on_usage = self._on_usage
        self.audio_in: deque = deque(maxlen=6000)  # 엔진 앞 사람 소리(최근 2분어치 20ms 조각)
        self.audio_raw: deque = deque(maxlen=1500)  # 다시 받아쓰기용 사람 소리 원본(최근 30초 · 메모리에만)
        self.retranscribed: list[dict] = []
        self.renewals = 0
        self._engine_started: float | None = None
        self._renew_task: asyncio.Task | None = None
        self._runner_task: asyncio.Task | None = None
        self._bot_event = asyncio.Event()
        # 영상 검토(판서 · 시점 · 검토 묶음 → 맡기기 첨부, review.py) — show_video 사건 · review_notes · readback 첨부 자리를 건다
        self.review = review_mod.attach(self)
        if self.resume_text:  # 앞 연결의 마지막 그림 본문 — 새로 이어도 그 그림을 explain_diagram 으로 짚을 수 있게(엔진도 요약 끝에서 목록을 받음)
            self.remember_diagram(last_diagram_md(resume or []), "")
            # 목록만 이어 받는다 — 무대의 「지금 그림」은 화면이 다시 그린 마지막 그림(stage_last — stage_view)이 맡음
            self.stage_diagram = None

    # ---- 토큰 사용량 · 비용 -------------------------------------------------------
    def _on_usage(self, row: dict) -> None:
        if self.usage_meter is None:
            return
        self.usage_meter.add(row)
        if row.get("kind") in ("response", "picture-read"):  # 차례(응답)가 끝날 때마다 화면 비용 칩을 고친다
            self._emit_soon(self.usage_meter.snapshot())

    def note_local_stt(self, row: dict, result: dict) -> None:
        """음성 입력 — 화면이 올린 말을 이 맥에서 받아씀(dictation.py /api/dictation). 0원 줄을 비용에 더하고 칩을 고친다(받아쓴 글은
        화면이 글 입력 길로 보내므로 여기서는 사람 말로 적지 않는다)."""
        self.log.write("local-stt", model=row.get("model"), secs=row.get("seconds"), ms=result.get("ms"),
                       quiet=bool(result.get("quiet")), chars=len(result.get("text") or ""))
        if self.usage_meter is not None:
            self.usage_meter.add(row)
            self._emit_soon(self.usage_meter.snapshot())

    # ---- 이 맥 목소리(localvoice.py) ---------------------------------------------
    @property
    def voice_on(self) -> bool:
        return self.voice is not None and self.voice.on

    @property
    def model_name(self) -> str:
        """이 대화의 엔진이 실제로 쓰는 모델 — 가상 직원 목소리 대화만 설정이 다르다(목소리가 멈춰도 연결이 끝날 때까지 그대로)."""
        return self.cfg.persona_model if self.voice and self.cfg.engine == "openai-realtime" else self.cfg.model_name

    async def hush(self) -> bool:
        """읽던 말을 멈춘다 — 끼어들기와 같은 길이라 만들던 소리 · 아직 안 나간 소리까지 버린다."""
        if not self.alive or not (self.speaking or (self.voice is not None and self.voice.talking)):
            return False
        if self.voice is not None:
            self.voice.cut.clear()
        await self.worker.queue_frames([InterruptionFrame()])
        if self.voice is not None:  # 다 버린 뒤에 돌아간다 — 바로 이어 넣는 급한 말까지 버려지지 않게
            try:
                await asyncio.wait_for(self.voice.cut.wait(), 2.0)
            except asyncio.TimeoutError:
                pass
        return True

    def _voice_failed(self, kind: str) -> None:
        """목소리 서버가 멈춤 · 늦음(가정 A6) — 그 답은 글로 남아 있다. 까닭과 앞으로의 소리 · 비용을 알리고 다음 답부터 기존 목소리로."""
        why = REASONS.get(kind, REASONS["broken"])
        self.log.write("voice-fallback", reason=kind)
        self.mark("voice_fallback")
        self.waitcue.answer_start("text")  # 소리를 기다리던 「생각 중」을 거둔다
        self._emit_soon({"type": "voice-fallback", "reason": kind, "why": why, "next": "text" if self.relay else "builtin"})
        llm = self.engine.llm
        if not self.relay and hasattr(llm, "use_builtin_voice"):
            asyncio.get_running_loop().create_task(self._to_builtin_voice())

    async def _to_builtin_voice(self) -> None:
        try:
            await self.engine.llm.use_builtin_voice(self.cfg.openai_realtime_voice)
        except Exception as e:  # 엔진 연결도 끊긴 때 — 다음 연결이 기존 목소리로 연다(목소리 서버가 죽어 있으므로)
            logger.warning(f"기존 목소리로 바꾸기 실패: {e}")

    def _voice_cut(self, talk: Talk, heard: str, shown: bool) -> None:
        """끼어들어 다 들려주지 못한 말 — 엔진 대화 · 앞단 기록 · 화면을 들은 데까지로 맞춘다."""
        self.log.write("voice-cut", seq=talk.seq, chars=len(talk.text), heard_chars=len(heard), kind_of=talk.kind)
        self._voice_done(talk)
        llm, loop = self.engine.llm, asyncio.get_running_loop()
        if talk.kind == "engine" and hasattr(llm, "trim_items"):
            loop.create_task(self._quiet(llm.trim_items(list(talk.items), heard)))
        elif talk.kind == "say" and heard and hasattr(llm, "add_said"):
            loop.create_task(self._quiet(llm.add_said(heard)))
        if shown and talk.kind == "engine" and talk.seq is not None:
            for row in reversed(self.bot_lines):
                if row["seq"] == talk.seq:
                    row["text"] = heard
                    break
            self._emit_soon({"type": "bot-cut", "seq": talk.seq, "heard": heard})

    def _voice_done(self, talk: Talk) -> None:
        """말 하나가 끝남 — 만든 소리 길이를 0원 줄로, 첫 소리까지의 시간은 기록에."""
        secs = sum(talk.secs.values())
        if not secs:
            return
        self.log.write("voice", seq=talk.seq, kind_of=talk.kind, secs=round(secs, 2), synth_secs=round(talk.synth, 2),
                       first_ms=round((talk.t_first - talk.t_open) * 1000) if talk.t_first else None)
        if talk.kind == "say" and talk.over.is_set() and talk.heard >= len(talk.lines) and hasattr(self.engine.llm, "add_said"):
            asyncio.get_running_loop().create_task(self._quiet(self.engine.llm.add_said(talk.text.strip())))
        if self.usage_meter is not None:
            self.usage_meter.add({"kind": "local-tts", "model": "qwen3-tts", "seconds": secs})
            self._emit_soon(self.usage_meter.snapshot())

    @staticmethod
    async def _quiet(job) -> None:
        try:
            await job
        except Exception as e:
            logger.warning(f"엔진 대화 맞추기 실패: {type(e).__name__}")

    # ---- 화면에 알림(RTVI server-message) ------------------------------------
    def ref_asked(self, ref: str) -> bool:
        """오케스트레이터 알림의 --ref 가 AI CTO 가 작업 채팅에 넘긴 질문의 번호인가(voice-inbox 의 kind=question 줄 · 원문 그대로 줄 제외).
        질문의 답이면 알림 머리 · 화면 카드 · 첫마디에 「접수 V-…」를 쓰지 않는다.
        뜻을 판단하지 않는다 — 줄의 kind 만 본다(질문인지는 엔진이 ask_orchestrator 를 고를 때 이미 판단함)."""
        ref = (ref or "").strip()
        if not ref:
            return False
        if ref not in self._asked_refs:
            self._asked_refs[ref] = self.tools.inbox.is_question(ref)
        return self._asked_refs[ref]

    def _audit(self, row: dict) -> None:
        self.log.audit(row)
        kind = row.get("kind")
        if kind == "ask":  # 질문 — 화면에 번호만 작게(「접수」 칩이 아님). 그 번호는 질문 번호로 기억해 둔다
            self._asked_refs[str(row.get("id"))] = True
            self._emit_soon({"type": "asked", "id": row.get("id"), "want": row.get("want") or "answer"})
        elif kind == "delegate":
            self._emit_soon({"type": "receipt", "id": row.get("id"), "duplicate": not row.get("new", True), "rb": row.get("rid")})
        elif kind == "readback":  # 소리로 읽지 않는다 — 카드가 유일한 되읽기라 확인에 쓸 것을 모두 싣는다
            self.waitcue.answer_start("readback")
            self._emit_soon({"type": "readback", "id": row.get("rid"), "text": row.get("text"), "added": row.get("added") or None,
                             "said": row.get("said") or [], "screen": (row.get("screen") or {}).get("label"), "pictures": row.get("pictures") or None, "ttl": READBACK_TTL_SECS})
        elif kind == "readback-cancelled":
            self.waitcue.answer_start("readback")
            self._emit_soon({"type": "readback-cancelled", "ids": row.get("rids") or [], "words": row.get("words") or []})
        elif kind == "delegate-refused":
            self._emit_soon({"type": "not-delegated", "code": row.get("code")})

    def _on_engine_event(self, row: dict) -> None:
        self.log.write("engine-event", **row)
        t = row.get("type")
        if row.get("dir") == "in":  # 서버 말 감지 — 사람 말이 끝난 순간에 「생각 중」, 다시 말하기 시작하면 곧바로 끔
            if t in ("input_audio_buffer.speech_started", "input_audio_buffer.speech_stopped"):
                self.review.speaking(t.endswith("started"))  # 판서해 둔 것을 말이 끝나기 전에 보낸다
            if t == "input_audio_buffer.speech_stopped":
                self.waitcue.turn_end()
            elif t == "input_audio_buffer.speech_started":
                self.waitcue.answer_start("interrupted")
                self.pictures.speaking()  # 떠 있는 그림을 말이 끝나기 전에 보낸다

    # ---- 엔진 연결의 끝 · 되풀이되는 오류(engine_end.py) ----------------------------------
    def _engine_ended(self, kind: str, code: str) -> None:
        if self.engine_end is not None:
            return
        self.engine_end = (kind, code)
        self.log.write("engine-end", reason=kind, code=code)
        self._end_task = asyncio.get_running_loop().create_task(self._close_ended(kind))

    async def _close_ended(self, kind: str) -> None:
        """까닭을 화면에 한 번 알리고 이 대화를 끝낸다. 화면이 아직 준비되지 않았으면 준비될 때까지 기다린다(그 전에 보내면 사라짐)."""
        self.explainer.cancel("session-end")
        self.waitcue.answer_start("error")
        if self.rtvi_on:
            try:
                await asyncio.wait_for(self.client_ready.wait(), 15.0)
            except asyncio.TimeoutError:
                pass
        await self.emit({"type": "engine-end", "reason": kind, "text": engine_end.TEXT[kind],
                         "dictation": DICTATION in modes_for(self.cfg.engine)})
        await asyncio.sleep(0.3)  # 알림이 나갈 틈
        await self.stop()

    def note_error(self, kind: str, detail: str) -> None:
        """대화는 이어지는 오류 — 같은 것이 되풀이되면 화면도 기록도 한 줄."""
        if self.engine_end is not None:
            return
        first, show, n = self.errors.add(detail)
        if first:
            self.log.write("engine-error", detail=detail)
            logger.warning(f"엔진 오류: {detail}")
        if show:
            self.waitcue.answer_start("error")
            self._emit_soon({"type": "engine-error", "key": kind or "answer", "text": engine_end.ONCE.get(kind, engine_end.ONCE[""]), "n": n})

    def _emit_soon(self, data: dict) -> None:
        if not self.rtvi_on:
            return
        try:
            asyncio.get_running_loop().create_task(self.emit(data))
        except RuntimeError:
            pass

    async def emit(self, data: dict) -> None:
        """화면(PWA)에 구조로 된 알림을 보낸다 — 접수 번호 칩 · 오케스트레이터 알림 카드. 다시 그릴 것은 대화 기록에도."""
        if data.get("type") in ANSWERS and self.tools.inbox.is_hushed(data.get("ref") or ""):
            data = {**data, "hush": True}  # 고객 비공개 물음의 답 — 화면도 그 그림을 보며 이어서 묻는 말을 실시간 대화로 보내지 않는다
        self.screenctx.on_emit(data)
        self.history.record(data)
        if not self.rtvi_on:
            return
        try:
            await self.worker.rtvi.send_server_message(mask(data))
        except Exception as e:
            logger.debug(f"화면 알림 실패: {e}")

    # ---- 상태 ---------------------------------------------------------------
    def now(self) -> float:
        return round(time.monotonic() - self.t0, 3)

    def mark(self, name: str) -> None:
        self.marks.append((name, self.now()))

    def busy(self) -> bool:
        return self.responding or self.speaking or self.explainer.active

    # ---- 다시 받아쓰기 — 실시간 받아쓰기가 빈칸을 돌려준 사람 말 ------------------------------
    def _on_empty_transcript(self, item: str) -> None:
        try:
            asyncio.get_running_loop().create_task(self.retranscribe_item(item))
        except RuntimeError:
            pass

    async def retranscribe_item(self, item: str) -> str:
        """그 말(item)의 소리를 말 감지 시각으로 잘라 한 번 더 받아쓴다. 글이 나오면 사람 말로 적는다(말 시작 시각과 함께).
        확인 답 판단은 여전히 사람 말의 받아쓰기로만 한다 — 다시 받아써도 빈칸이면 아무것도 적지 않는다."""
        llm = self.engine.llm
        started = getattr(llm, "speech_started_at", {}).get(item)
        stopped = getattr(llm, "speech_stopped_at", {}).get(item) or time.monotonic()
        if started is None or self.engine.retranscribe is None:
            return ""
        frames = [(t, a, r, ch) for (t, a, r, ch) in list(self.audio_raw) if started - 0.6 <= t <= stopped + 0.3]
        if not frames:
            return ""
        rate, ch = frames[0][2], frames[0][3]
        pcm = b"".join(a for (_t, a, r, c) in frames if r == rate and c == ch)
        secs = len(pcm) / 2 / max(1, rate) / max(1, ch)
        row = {"item_id": item, "secs": round(secs, 2)}
        text = ""
        try:
            text = await self.engine.retranscribe(pcm, rate)
            row.update({"ok": bool(text), "chars": len(text)})
        except Exception as e:
            row.update({"ok": False, "error": mask(f"{type(e).__name__}: {e}")[:300]})
        self.heard_items.add(item)  # 더 기다릴 글이 없다
        self.retranscribed.append(row)
        self.log.write("engine-event", dir="out", type="(다시 받아쓰기)", **row)
        if self.usage_meter is not None and secs > 0:  # 파일 받아쓰기(분당 단가)도 비용에
            self.usage_meter.add({"kind": "retranscribe", "seconds": secs, "model": self.cfg.openai_retranscribe_model})
        if text:
            self.note_user(text, via="voice-retry", spoken_at=started)
        return text

    def note_transcript(self, frame) -> None:
        """엔진이 받아쓴 사람 말 — 엔진이 그 말의 시작 시각을 알면(openai-realtime: item_id → 말 감지 시각) 함께 적는다."""
        item = getattr(getattr(frame, "result", None), "item_id", None)
        started = getattr(self.engine.llm, "speech_started_at", {}).get(str(item)) if item else None
        if item and (frame.text or "").strip():
            self.heard_items.add(str(item))
        self.note_user(frame.text, via="voice", spoken_at=started)

    def _unheard(self) -> bool:
        """말은 끝났는데 받아쓴 글이 아직 안 온 것이 있나 — 받아쓰기는 비동기라 엔진이 도구를 부른 뒤에 올 수 있다. 10초 넘은 것은 오지 않을 것으로 본다."""
        stopped = getattr(self.engine.llm, "speech_stopped_at", None) or {}
        now = time.monotonic()
        return any(now - t < 10 and i not in self.heard_items for i, t in list(stopped.items()))

    def note_user(self, text: str, via: str, spoken_at: float | None = None) -> None:
        text = (text or "").strip()
        if not text:
            return
        said = self.session.note_user(text, spoken_at=spoken_at)
        self.sources.user_spoke(spoken_at)
        self.history.user(text, via, screen=self.session.screen(), context=self.session.context(), said_at=said.epoch)
        row = {"text": text, "via": via, "t": self.now()}
        if spoken_at is not None:
            row["spoken_t"] = round(spoken_at - self.t0, 3)
        self.user_lines.append(row)
        self.log.write("user", via=via, text=text)
        self.review.note_user(text, via, spoken_at)  # 그 말이 시작된 때 열려 있던 검토 장면에 붙임

    def note_bot_audio(self, nbytes: int, sample_rate: int, channels: int) -> None:
        """엔진 소리 조각이 들어온 시각과 길이(측정 틀이 첫 소리 지연 · 끼어들기를 잰다)."""
        if not self.audio_chunks:
            self.mark("first_bot_audio_frame")
        secs = nbytes / 2 / max(1, sample_rate) / max(1, channels)
        self.audio_chunks.append((self.now(), secs))

    def note_bot(self, text: str) -> None:
        self.bot_lines.append({"text": text, "t": self.now(), "seq": self.response_seq})
        self.log.write("bot", text=text)
        msg = {"type": "bot", "text": text, "seq": self.response_seq}
        st = self.explainer.step_of_seq(self.response_seq)
        if st is not None and self.explainer.plan is not None:  # 그림 설명 단계의 말 — 화면은 설명 말풍선 하나에 단계로 잇는다
            self.explainer.on_bot_text(self.response_seq, text)
            msg.update({"plan": self.explainer.plan["id"], "step": st.i})
            srcs = [x for x in [self.explainer.plan.get("origin")] if x]
        else:
            srcs = self.sources.take(self.response_seq)
        if srcs:  # 출처는 말하지 않고 화면에 — 말풍선 아래 작은 글
            msg["sources"] = srcs
            epoch = time.time()
            self.answers.append({"epoch": epoch, "clock": datetime.fromtimestamp(epoch).strftime("%H:%M:%S"), "text": text, "sources": srcs,
                                 "change": (self.session.screen() or {}).get("change") or self.session.context()})
            del self.answers[:-300]
        self._emit_soon(msg)

    def remember_diagram(self, md: str, title: str) -> None:
        """화면에 보낸 본문에 그림이 있으면 그림마다 뼈대를 기억한다 — 화면은 첫 그림을 무대에 크게 띄우고, 설명 계획의 id 는
        계획이 고른 그림(diagram 번호)으로 확인한다. 계획은 그 그림의 원문을 화면에 함께 보내 무대가 그 그림으로 바뀐다."""
        blocks = diagram_blocks(md)
        if blocks:
            self.diagrams = [{"src": b["src"], "title": b["title"], "outline": outline(b["src"])} for b in blocks]
            self.diagram = self.diagrams[0]["outline"]
            self.stage_diagram = self.diagrams[0]  # 화면도 그 본문의 첫 그림을 무대에 띄움
            self.diagram_title = title

    def diagram_views(self) -> list[dict]:
        """지금 그림 목록(diagrams)을 엔진에 알리는 꼴 — 도구 결과의 diagrams 와 같은 꼴 · 같은 번호. 그림은 같은 뼈대(engine_view),
        보드 보기는 show_board 결과와 같은 요소(boardview.engine_elements — id=이름표)."""
        return [{"index": i, "title": d["title"], "kind": d["outline"].get("kind"),
                 "elements": d.get("elements") or list(d["outline"].get("ids") or [])}
                if d.get("board") else {"index": i, "title": d["title"], **engine_view(d["outline"])}
                for i, d in enumerate(self.diagrams)]

    def _on_explain(self, args: dict) -> dict:
        """엔진의 explain_diagram — 계획을 확인하고 설명을 시작한다(결과에 엔진이 따로 답하지 않음 — engines.register_tools)."""
        if not self.diagrams:
            return {"ok": False, "say": "설명할 그림이 화면에 없어요. 그림이 든 문서를 먼저 띄워야 해요."}
        try:
            idx = int(args.get("diagram") or 0)
        except (TypeError, ValueError):
            idx = 0
        if not 0 <= idx < len(self.diagrams):
            return {"ok": False, "say": f"그 그림은 지금 화면에 없어요. 화면의 그림은 {len(self.diagrams)}개예요(diagram 0~{len(self.diagrams) - 1})."}
        d = self.diagrams[idx]
        steps, notes = validate_steps(args.get("steps"), d["outline"])
        if not steps:
            return {"ok": False, "notes": notes, "say": "설명 순서를 만들지 못했어요."}
        raw = args.get("steps") if isinstance(args.get("steps"), list) else []
        if any(isinstance(s, dict) and s.get("focus") for s in raw) and not any(s["focus"] for s in steps):
            # 짚을 요소를 이 그림에서 하나도 찾지 못함 — 화면은 흐리게 하지 않고 말만 한다. 엔진에 알린다(다른 그림을 고른 것일 수 있음)
            notes.append(f"고른 그림(diagram {idx})에서 짚을 요소를 하나도 찾지 못해 강조 없이 말해요 — diagrams 의 번호 · id 를 확인하세요")
        self.stage_diagram = d  # 화면은 계획의 그림으로 무대를 바꾼다
        pid = self.explainer.start(steps, title=str(args.get("title") or d["title"] or self.diagram_title), source="engine",
                                   src=d["src"], diagram_title=d["title"] or self.diagram_title)
        return {"ok": True, "plan": pid, "steps": len(steps), "diagram": idx, "notes": notes,
                "note": "앞단이 곧 단계마다 「[설명 단계 i/n] «…»」을 보낸다. 지금은 아무 말도 하지 않는다."}

    async def _on_briefing(self, args: dict) -> dict:
        """엔진의 briefing — 화면의 단추와 같은 일을 한다(뜻은 엔진이 고름). 문장은 화면이 부탁하면 read_briefing 이 읽힌다."""
        act, n = str(args.get("action") or ""), args.get("n")
        n = int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) else None
        if act not in BRIEF_ACTS or (act in ("goto", "minutes") and n is None):
            return {"ok": False, "say": "보고에서 무엇을 볼지 한 번 더 말씀해 주세요."}
        self.explainer.cancel("briefing")
        self._emit_soon({"type": "briefing", "action": act, "n": n})
        return {"ok": True, "note": "앞단이 곧 읽을 글을 보낸다. 지금은 아무 말도 하지 않는다."}

    def read_briefing(self, steps: list[dict], start: int = 0) -> str:
        """주간 보고 한 장면의 문장을 실시간 대화가 차례로 읽는다 — 그림 설명과 같은 길(explain.py). 사람이 끼어들면 그 문장에서 멈춘다."""
        return self.explainer.start(steps, title="주간 보고", source="briefing", start_at=start)

    async def stop_briefing(self, cut: bool = False) -> None:
        """화면에서 멈추거나 다른 장면으로 넘겼다 — 읽던 말을 바로 그친다. cut: 물음에 답하던 말도 그친다(사람이 단추로 발표를 이어 감).
        그치라는 신호가 엔진 뒤를 지난 다음에 돌아온다 — 그 전에 새 문장을 맡기면 그 문장까지 끊긴다(OutTap 이 끼어들기를 보고 설명을 멈춤)."""
        mine = self.explainer.active and (self.explainer.plan or {}).get("source") == "briefing"
        if mine:
            self.explainer.cancel("paused")
        if not (mine or cut) or not (self.speaking or self.responding) or not self.rtvi_on:
            return
        n = sum(1 for m, _ in self.marks if m == "interruption")
        await self.worker.rtvi.interrupt_bot()
        for _ in range(50):
            if sum(1 for m, _ in self.marks if m == "interruption") > n:
                break
            await asyncio.sleep(0.02)

    def _on_stage_view(self, args: dict) -> dict:
        """엔진의 stage_view — 그림 무대를 크게 보기(그림만 화면 가득) · 원래대로. 뜻(「크게 보여 줘」 · 「원래대로」)은 엔진이 판단해
        mode 로 준다(낱말로 가르지 않음). 화면은 이 알림으로는 Fullscreen API 대신 창 가득으로 연다 — 사람의 누름이 아니라 브라우저가
        막을 수 있어서(design 2장). 무대가 닫혀 있으면 화면이 마지막 그림으로 연다(알림에 그 그림 원문도 실어 보냄 — 화면이 그림을
        모를 때만 씀). 그림 설명이 이 말로 막 끊겼으면(resume 기본 예) 같은 계획을 끊긴 단계부터 잇는다 — 엔진은 이 결과에
        답하지 않고(engines.register_tools — run_llm 끔), 앞단이 이 도구 결과가 엔진 뒤를 지난 뒤 단계를 넣는다(design 3-4)."""
        mode = str(args.get("mode") or "").strip().lower()
        if mode not in STAGE_MODES:
            return {"ok": False, "say": "그림을 크게 볼지 원래대로 볼지 한 번 더 말씀해 주세요."}
        d = self.stage_diagram or self.stage_last
        if mode == "full" and d is None:
            return {"ok": False, "mode": mode, "say": "크게 볼 그림이 아직 화면에 없어요. 어떤 그림을 띄울까요?"}
        ev: dict = {"type": "stage-view", "mode": mode}
        if d is not None:
            ev.update(src=d["src"], title=d.get("title") or self.diagram_title)
        self._emit_soon(ev)
        # 잇기: 엔진은 이 결과에 답하지 않고(engines.register_tools — run_llm 끔) 앞단이 곧바로 끊긴 단계를 넣는다 — 화면이 바뀐 것이
        # 대답이고, 엔진의 한마디를 기다리면 도구를 부른 응답과 그 한마디를 가르기 어렵다(fake 는 도구 응답의 시작 프레임이 늦게 옴 — 12-19 시험)
        pid = self.explainer.resume(after_tool="stage_view") if args.get("resume") not in (False, "false") else None
        if pid:
            return {"ok": True, "mode": mode, "resumed": True, "plan": pid,
                    "note": "앞단이 곧 끊긴 단계부터 「[설명 단계 i/n] «…»」을 보낸다. 지금은 아무 말도 하지 않는다."}
        return {"ok": True, "mode": mode, "resumed": False, "say": "크게 띄웠어요." if mode == "full" else "원래 크기로 돌렸어요.",
                "note": "결과의 say 한마디만 한다. 그림을 다시 설명하거나 그림 코드를 읽지 않는다."}

    def start_explain(self, steps: list[dict], *, title: str = "", source: str = "say", ref: str = "",
                      after_lead: bool = False, opening: bool = False) -> str | None:
        """오케스트레이터 say --steps(또는 쌓인 알림) — 계획을 지금 무대의 그림으로 확인하고 설명을 시작한다(음성 입력은 앞말을 엔진에 넣지 않아 기다리지 않음).
        `--md` 가 함께 오면 그 본문의 첫 그림(remember_diagram 이 먼저 바꿈), 없으면 지금 무대의 그림(엔진이 둘째 그림을 설명한 뒤면 그 그림).
        opening: 연결 전에 쌓인 알림 — 음성 입력에서는 읽어 주기를 켰어도 앞말도 단계도 읽지 않고 곧바로 자막으로만 보인다."""
        silent = opening and self.relay
        d = self.stage_diagram
        ok, notes = validate_steps(steps, d["outline"] if d else None)
        if notes:
            self.log.write("explain-notes", source=source, notes=notes)
        if not ok:
            return None
        return self.explainer.start(ok, title=title or self.diagram_title, source=source, ref=ref, silent=silent,
                                    after_lead=after_lead and not silent and (not self.relay or self.voice_on),
                                    src=d["src"] if d else "", diagram_title=(d["title"] if d else "") or self.diagram_title)

    def _on_screen(self, screen: dict) -> None:
        """도구 결과의 화면 본문(마크다운 원문)을 화면에 — 말은 엔진이 요약한다."""
        md = str(screen.get("md") or "")
        if not md.strip():
            return
        self.screens.append({"title": screen.get("title"), "chars": len(md), "t": self.now()})
        self.remember_diagram(md, screen.get("title") or "")
        self.log.write("screen", title=screen.get("title"), chars=len(md))
        self._emit_soon({"type": "doc", "title": screen.get("title") or "", "md": md, "ref": screen.get("ref")})
        ev, self._bot_event = self._bot_event, asyncio.Event()
        ev.set()

    # ---- 돌리기 -------------------------------------------------------------
    async def run(self) -> None:
        self.alive = True
        self.dispatcher.start()
        self.log.write("session-start", who=self.who, model="-" if self.relay else self.model_name, voice="persona" if self.voice else "-" if self.relay else self.cfg.voice_name,
                       pending=len(self.pending), mode=self.mode)
        if self.resume_text:
            self.log.write("session-resume", turns=len(self.carried), summary_chars=len(self.resume_text))
        try:
            runner = WorkerRunner(handle_sigint=False)
            await runner.add_workers(self.worker)
            await runner.run()
        finally:
            self.alive = False
            self.explainer.cancel("session-end")
            await self.dispatcher.stop()
            again = self.errors.repeated()
            self.log.write("session-end", who=self.who, **({"errors_repeated": again} if again else {}))

    def start(self) -> asyncio.Task:
        self._runner_task = asyncio.create_task(self.run())
        return self._runner_task

    async def kickoff(self) -> None:
        """첫 문맥을 엔진에 보낸다(세션 시작 · 쌓인 알림이 있으면 첫마디). 음성 입력 모드는 쌓인 알림이 없으면 보내지 않는다 —
        첫 인사 없이, 사람이 먼저 보낸 글이 첫 문맥이 된다(글 토큰을 인사에 쓰지 않음)."""
        if not self.relay and not self._opens_quietly:  # 음성 입력은 엔진이 없다 — 첫 문맥을 보내지 않음
            await self.worker.queue_frames([LLMRunFrame()])
        self._engine_started = time.monotonic()
        if self.usage_meter is not None:  # 화면 비용 칩 — 연결하자마자 오늘 · 이번 달
            self._emit_soon(self.usage_meter.snapshot())
        if self.engine.renew is not None and self.cfg.renew_secs > 0 and self._renew_task is None:
            self._renew_task = asyncio.create_task(self._renew_loop())

    # ---- 세션 길이 제한 — 끊기기 전에 새 세션으로 ----------------------------------
    async def _renew_loop(self) -> None:
        soft = float(self.cfg.renew_secs)
        hard = soft + max(5.0, soft * 0.07)  # 55분 → 약 59분: 그때까지 쉬는 틈이 없으면 그래도 잇는다
        tick = min(1.0, max(0.05, soft / 20))
        try:
            while True:
                await asyncio.sleep(tick)
                if not self.alive:
                    return
                age = time.monotonic() - (self._engine_started or time.monotonic())
                if age < soft:
                    continue
                if (self.busy() or self.tools_in_flight) and age < hard:
                    continue
                try:
                    await self.renew()
                except Exception as e:  # 잇기 실패 — 세션은 두고 30초 뒤 다시
                    logger.warning(f"새 세션으로 잇기 실패: {e}")
                    self.log.write("session-renew-failed", error=type(e).__name__)
                    self.note_error("renew", "session-renew-failed")
                    self._engine_started = time.monotonic() - soft + min(30.0, soft)
        except asyncio.CancelledError:
            pass

    def renewal_summary(self, turns: int = 10) -> str:
        """새 세션에 넘길 최근 대화 요약 — 마지막 몇 차례(사람 · 앞단)와 확인을 기다리는 되읽기 · 이번 세션 접수."""
        rows = [("사람", u["t"], u["text"]) for u in self.user_lines] + [("앞단", b["t"], b["text"]) for b in self.bot_lines]
        rows.sort(key=lambda r: r[1])
        # 앞 연결에서 이어 받은 차례(대화 이어 붙이기)가 앞에 — 이 연결의 차례가 모자라면 그것으로 채운다
        rows = [("사람" if it["type"] == "user" else "앞단", -1.0, it.get("text") or "") for it in self.carried] + rows
        lines = [RENEW_HEAD, "최근 대화(오래된 것부터):"]
        for who, _t, text in rows[-turns:]:
            text = " ".join(text.split())
            lines.append(f"- {who}: {text[:160] + '…' if len(text) > 160 else text}")
        for rb in self.session.pending_readbacks():
            lines.append(f"확인을 기다리는 되읽기: 「{rb.text}」(token {rb.token}) — 사람이 맞다고 하면 이 token 으로 delegate 를 부른다")
        line = screenctx.summary_line(self.screenctx.current(picture=False))  # 띄운 그림은 새 세션에 그림으로 다시 보낸다(pictures.renewed)
        if line:
            lines.append(line)
        lines += self.review.summary_lines()
        if self.session.delegated:
            lines.append("이번 연결에서 접수한 것: " + ", ".join(sorted(set(self.session.delegated.values()))))
        # 무대의 그림 목록(도구 결과 · 알림으로 받은 그림) — 이은 세션에서도 explain_diagram 으로 짚게(같은 번호). 보드 보기는 싣지 않는다 —
        # 대화 맥락을 풀면 요약에서 그 change 가 빠져야 하고(convctx), 엔진은 show_board 를 다시 부르면 된다
        if self.diagrams and not any(d.get("board") for d in self.diagrams):
            lines.append(diagrams_note(self.diagram_views()).strip())
        return mask("\n".join(lines))

    async def renew(self) -> None:
        self.explainer.cancel("renew")  # 59분 상한에서 설명 중에 이으면 — 연결이 바뀌면 단계 응답이 오지 않음
        summary = self.renewal_summary()
        self.context.set_messages([])  # 긴 기록은 다시 보내지 않는다 — 요약은 지시문으로 넘긴다
        await self.engine.renew(summary)
        self._engine_started = time.monotonic()
        self.renewals += 1
        self.log.write("session-renew", n=self.renewals, summary_chars=len(summary))

    async def user_says(self, text: str) -> None:
        """글로 사람 말을 넣는다(화면의 「글로 말하기」 · 시험 · 측정 틀과 같은 길)."""
        await self.worker.queue_frames([LLMMessagesAppendFrame(messages=[{"role": "user", "content": text}], run_llm=True)])

    async def wait_bot(self, n: int, timeout: float = 10.0) -> list[dict]:
        """엔진 말이 n 줄이 될 때까지 기다린다(시험 · 측정 틀용)."""
        deadline = time.monotonic() + timeout
        while len(self.bot_lines) < n:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            try:
                await asyncio.wait_for(self._bot_event.wait(), timeout=left)
            except asyncio.TimeoutError:
                break
        return self.bot_lines

    async def reset_conversation(self) -> None:
        """「대화 지우기」 — 이 연결의 차례 · 이어 받은 차례를 비우고, 엔진도 빈 문맥의 새 세션으로(요약 없음)."""
        self.explainer.cancel("cleared")
        if self.voice is not None:
            await self.hush()
        self.explainer.interrupted = None
        # 화면도 무대를 닫고 그림을 비운다(stage.reset) — 「크게 보여 줘」가 지운 그림을 다시 띄우지 않게
        self.diagrams, self.diagram, self.stage_diagram, self.stage_last = [], None, None, None
        self.carried, self.user_lines, self.bot_lines = [], [], []
        self.session.said.clear()  # 지운 말을 나중에 넘기는 줄에 싣지 않는다
        self.answers.clear()
        self.screenctx.forget()
        self.resume_text = ""
        if hasattr(self.engine.llm, "carry_over"):
            self.engine.llm.carry_over("")
        self.context.set_messages([])
        if self.engine.renew is not None and self.alive:
            try:
                await self.engine.renew("")
            except Exception as e:  # 빈 새 세션을 열지 못함 — 엔진이 없으니 까닭을 보이고 끝낸다(지우기는 이미 끝남)
                self._engine_ended(engine_end.LOST, type(e).__name__)
            self._engine_started = time.monotonic()
        self.log.write("conversation-cleared")

    async def stop(self) -> None:
        await self.pictures.stop()  # 그림을 읽던 연결을 닫는다
        self.review.detach()  # 열린 검토 장면을 닫는다(클립 · 묶음 기록)
        self.explainer.cancel("session-end")  # 끊긴 세션의 설명은 멈춘다(V-1219-08 두 번째 녹화: 끊긴 뒤에도 단계를 넣고 12초씩 기다렸음)
        if self._renew_task is not None:
            self._renew_task.cancel()
            self._renew_task = None
        if self.alive:
            await self.worker.cancel(reason="세션 끝")
        if self._runner_task:
            try:
                await asyncio.wait_for(self._runner_task, timeout=10)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                pass
