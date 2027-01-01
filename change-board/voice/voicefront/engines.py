"""엔진 고르기 — openai-realtime(기본) · gemini-live · gpt-live · fake. 같은 파이프라인 · 같은 도구에 끼운다.

키는 엔진을 만들 때 그 엔진의 환경 변수 하나만 읽는다(OPENAI_API_KEY · GEMINI_API_KEY 또는 GOOGLE_API_KEY).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.frames.frames import FunctionCallResultProperties, LLMContextFrame, LLMMessagesAppendFrame, LLMRunFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.llm_service import FunctionCallParams, LLMService

from .config import RETIRED_REALTIME_MODELS, Config
from .dictation import DICTATION, REALTIME
from .diagram import diagram_blocks, engine_view, outline
from .fake import FakeLLMService, ScriptedBrain, load_script
from .prompts import BACKEND_INSTRUCTIONS, FRONT_INSTRUCTIONS, GPT_LIVE_EXTRA, greeting_text
from .tools import BRIEF_TOOLS, READ_TOOLS, SCREEN_TOOLS, STAGE_TOOLS, TOOL_SPECS, FactoryTools

COMMENTARY_MAX_CHARS = 900  # GPT-Live 문맥 덧붙이기는 한 번에 500토큰까지


class EngineConfigError(RuntimeError):
    """엔진을 만들 수 없음(키 없음 · 모르는 엔진). 서버를 죽이지 않도록 SystemExit 대신 쓴다."""


def check_keys(cfg: Config) -> None:
    """서버를 띄울 때 고른 엔진의 키가 환경 변수에 있는지만 본다(값은 보지 않음)."""
    if cfg.engine == "gemini-live" and not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        raise EngineConfigError("GEMINI_API_KEY(또는 GOOGLE_API_KEY) 환경 변수가 없습니다 — VOICE_ENGINE=fake 로 띄워 볼 수 있습니다")
    if cfg.engine in ("openai-realtime", "gpt-live") and not os.environ.get("OPENAI_API_KEY"):
        raise EngineConfigError("OPENAI_API_KEY 환경 변수가 없습니다 — VOICE_ENGINE=fake 로 띄워 볼 수 있습니다")
    retired = [m for m in (cfg.openai_realtime_model, cfg.persona_model) if m in RETIRED_REALTIME_MODELS]
    if cfg.engine == "openai-realtime" and retired:
        raise EngineConfigError(f"{retired[0]} 은 2027-01-20 종료 예정이라 쓰지 않습니다 — gpt-realtime-2.1 을 쓰세요")


def tools_schema(more: dict | None = None, only: tuple[str, ...] | None = None) -> ToolsSchema:
    """only 를 주면(저널 TV 모드의 물음) 그 도구만 — 그림을 보는 도구(more)도 싣지 않는다."""
    return ToolsSchema(standard_tools=[
        FunctionSchema(name=name, description=spec["description"], properties=spec["properties"], required=spec["required"])
        for name, spec in {**TOOL_SPECS, **(more or {})}.items() if only is None or name in only
    ])


def register_tools(llm: LLMService, tools: FactoryTools, more: dict | None = None) -> None:
    """읽기 도구는 비동기(cancel_on_interruption=False — 대화를 막지 않고 끼어들어도 취소되지 않음),
    readback · delegate 는 동기(엔진이 결과를 받은 뒤에 말하게 — 「맡겼어요」를 먼저 말하지 못하게)."""

    async def handler(params: FunctionCallParams):
        result = await tools.call(params.function_name, dict(params.arguments or {}))
        if isinstance(result, dict) and tools.on_result is not None:
            tools.on_result(params.function_name, dict(params.arguments or {}), result)
        if isinstance(result, dict) and result.get("screen"):
            # 화면 본문(마크다운 원문 — 표 · Mermaid 그림)은 엔진을 거치지 않고 화면으로 바로 간다.
            # 엔진에는 「화면에 띄웠다」는 표시와 말할 요약 · 읽을 글만 준다(그림 코드를 다시 쓰게 하지 않음).
            screen = result["screen"]
            if tools.on_screen is not None:
                tools.on_screen(screen)
            result = {k: v for k, v in result.items() if k != "screen"}
            result["screen_shown"] = screen.get("title") or True
            # 그림이 있으면 화면 무대에 크게 뜬다 — 설명 계획(explain_diagram)을 쓸 수 있게 그림마다 번호 · 제목 · 요소 id 와
            # 이름표만 준다. 한 화면에 그림이 여럿이면 모두(V-1219-08 — 첫 그림만 주어 같은 화면의 순서도를 설명 계획으로 못 씀)
            blocks = diagram_blocks(str(screen.get("md") or ""))
            if blocks and tools.on_explain is not None:
                result["diagrams"] = [{"index": i, "title": b["title"], **engine_view(outline(b["src"]))}
                                      for i, b in enumerate(blocks)]
        if isinstance(result, dict) and result.get("ok") and (
                params.function_name in SCREEN_TOOLS + BRIEF_TOOLS or (params.function_name == "readback" and tools.readback_card) or (params.function_name in STAGE_TOOLS and result.get("resumed"))):
            # 설명 계획을 받았다 · 끊긴 설명을 잇는다(stage_view — V-1219-11) — 엔진이 이 결과에 따로 답하지 않게 한다
            # (앞단이 단계마다 말하게 함, explain.py). 되읽기도 화면 카드로만 — 표(token)는 결과로 엔진에 가고 말은 만들지 않는다(12-27). 주간 보고도 앞단이 문장을 보낸다
            await params.result_callback(result, properties=FunctionCallResultProperties(run_llm=False))
            return
        await params.result_callback(result)

    for name in (*TOOL_SPECS, *(more or {})):  # more: 이 엔진에만 주는 읽기 도구(look_picture)
        llm.register_function(name, handler, cancel_on_interruption=name not in READ_TOOLS and name in TOOL_SPECS)


@dataclass
class Engine:
    name: str
    llm: LLMService
    # 대화 중에 오케스트레이터 알림을 넣는 방법(엔진마다 다름)
    inject: Callable[[Any, str], Awaitable[None]]
    # 첫 문맥 메시지(접속 전에 쌓인 알림이 있으면 첫마디)
    opening_messages: Callable[[str | None], list[dict]]
    # 세션 길이 제한이 있는 엔진: 끊기기 전에 새 세션으로 잇는다(지시문 + 최근 대화 요약). 없으면 None
    renew: Callable[[str], Awaitable[None]] | None = None
    # 연결 첫마디에 늘 한 번 답하는 엔진(쌓인 알림이 없으면 인사) — 측정 틀은 이 인사가 끝난 뒤 첫 말을 넣는다
    greets: bool = False
    # 실시간 받아쓰기가 빈칸인 사람 말을 다시 받아쓰는 함수(pcm16, 표본률) → 글. 없으면 None
    retranscribe: Callable[[bytes, int], Awaitable[str]] | None = None
    # 띄운 그림에 적힌 글을 읽는 이미지 입력 모델(pictureeye.py) — 있으면 look_picture 도구도 준다
    eye: Any = None

    @property
    def more_tools(self) -> dict:
        from .pictureeye import specs

        return specs(self.eye.only) if self.eye is not None else {}


async def _append_user(worker, text: str) -> None:
    await worker.queue_frames([LLMMessagesAppendFrame(messages=[{"role": "user", "content": text}], run_llm=True)])


class RelayLLM(FrameProcessor):
    """음성 입력(dictation)의 「엔진」 자리 — 아무것도 하지 않고 프레임을 그대로 지나 보낸다. 리얼타임 엔진 세션을 열지 않는다
    (direct-to-orchestrator · 12-20 V-1220-08). 사람 글은 화면이 POST /api/dictation/send 로 오케스트레이터에 바로 넘기고(dictation.py),
    이 파이프라인은 오케스트레이터의 답(say · say --md · --steps)을 화면(RTVI)에 글 · 본문 · 그림 · 자막으로 보내는 길만 쥔다.
    엔진 사용량 콜백(on_usage)이 없으므로 비용 줄은 로컬 받아쓰기(0원)뿐이다."""

    def __init__(self, strict: bool = False):
        super().__init__(name="RelayLLM")
        self.strict = strict  # (시험) 엔진이 답해야 할 요청(문맥 · 글 · 실행 프레임)이 오면 실패 — 음성 입력이 엔진을 부르지 않음을 지킴
        self.calls: list[str] = []

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if direction == FrameDirection.DOWNSTREAM and isinstance(frame, (LLMContextFrame, LLMRunFrame, LLMMessagesAppendFrame)):
            self.calls.append(type(frame).__name__)  # 엔진이 있었다면 불렸을 자리 — 답하지 않고 삼킨다(비용 0)
            if self.strict:
                raise RuntimeError("(시험) 음성 입력 방식에서 엔진이 불렸어요")
            return
        await self.push_frame(frame, direction)


async def _relay_inject(_worker, _text: str) -> None:
    """엔진이 없다 — 알림 · 단계 글을 넣을 곳이 없고, 화면 알림(notice)은 앞단이 따로 보낸다."""


def build_engine(cfg: Config, tools: FactoryTools, *, has_opening: bool, mode: str = REALTIME, local_voice: bool = False) -> Engine:
    """mode: 음성 입력(dictation — 엔진 없음, 오케스트레이터로 바로)이나 실시간 대화(realtime). dictation.py 의 resolve_mode 로 고른 것.
    local_voice: 이 맥 목소리로 답하는 연결 — 엔진은 글로만 답한다(localvoice.py)."""
    if mode == DICTATION:  # 엔진을 만들지 않는다(키도 읽지 않음) — 비용 0
        return Engine("relay", RelayLLM(strict=cfg.fake_fail_in_dictation), _relay_inject, lambda op: [], renew=None)

    if cfg.engine == "fake":
        llm = FakeLLMService(ScriptedBrain(load_script(cfg.fake_script), path=cfg.fake_script))
        llm.fake_usage = cfg.fake_usage
        llm.voice_wav, llm.fallback_wav = None if local_voice else cfg.fake_voice_wav, cfg.fake_voice_wav
        register_tools(llm, tools)
        if cfg.fake_greets:
            return Engine("fake", llm, _append_user, lambda op: [{"role": "user", "content": op or greeting_text()}],
                          renew=llm.renew_session, greets=True)
        return Engine("fake", llm, _append_user, lambda op: [{"role": "user", "content": op}] if op else [],
                      renew=llm.renew_session)

    if cfg.engine == "openai-realtime":
        return _openai_realtime(cfg, tools, local_voice)

    if cfg.engine == "gemini-live":
        from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService

        class FactoryGeminiLive(GeminiLiveLLMService):
            """gemini-live-1 은 도구가 기본 NON_BLOCKING 이다. Pipecat 1.18 은 모델 이름에서 판 번호를
            「1」로 읽어 동기 도구에 BLOCKING 을 달지 않으므로, readback · delegate 가 엔진을 기다리게 여기서 켠다."""

            @property
            def _tools_default_to_non_blocking(self) -> bool:  # noqa: D401
                model = str(self._settings.model or "")
                return "gemini-live-1" in model or super()._tools_default_to_non_blocking

        check_keys(cfg)
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        llm = FactoryGeminiLive(
            api_key=key,
            settings=GeminiLiveLLMService.Settings(
                model=cfg.gemini_model,
                voice=cfg.gemini_voice,
                language="ko-KR",
                system_instruction=FRONT_INSTRUCTIONS,
                context_window_compression={"enabled": True},
            ),
            inference_on_context_initialization=has_opening,
        )
        register_tools(llm, tools)
        return Engine("gemini-live", llm, _append_user, lambda op: [{"role": "user", "content": op}] if op else [])

    if cfg.engine == "gpt-live":
        from pipecat.services.openai.live import events as live_events
        from pipecat.services.openai.live.llm import OpenAILiveLLMService
        from pipecat.services.openai.responses.llm import OpenAIResponsesLLMService

        check_keys(cfg)
        key = os.environ.get("OPENAI_API_KEY")
        llm = OpenAILiveLLMService(
            api_key=key,
            settings=OpenAILiveLLMService.Settings(
                model=cfg.openai_model,
                voice=cfg.openai_voice,
                system_instruction=FRONT_INSTRUCTIONS + GPT_LIVE_EXTRA,
            ),
            delegation=OpenAILiveLLMService.ResponsesDelegation(
                settings=OpenAIResponsesLLMService.Settings(
                    model=cfg.openai_backend_model,
                    system_instruction=BACKEND_INSTRUCTIONS,
                ),
            ),
        )
        register_tools(llm, tools)

        async def inject(_worker, text: str) -> None:
            # GPT-Live 는 세션이 시작된 뒤 문맥 변경을 API 에 보내지 않는다 → 말할 것(commentary)으로 넣는다.
            await llm.send_client_event(live_events.SessionCommentaryAppendEvent(
                delegation_id=None, content=text[:COMMENTARY_MAX_CHARS]))

        # 맨 뒤 developer 메시지는 세션 시작 때 commentary 로 바뀌어 먼저 말하게 된다(Pipecat 1.18).
        return Engine("gpt-live", llm, inject, lambda op: [{"role": "developer", "content": op}] if op else [])

    raise EngineConfigError(f"모르는 엔진: {cfg.engine}")


def _openai_realtime(cfg: Config, tools: FactoryTools, local_voice: bool = False) -> Engine:
    """OpenAI Realtime(gpt-realtime-2.1) — 맥 서버가 WebSocket 을 쥔다. semantic_vad · 한국어 받아쓰기 · 정해진 목소리.

    - 도구: 읽기는 비동기(결과가 오면 말함), readback · delegate 는 동기(function_call_output 을 받은 뒤 response.create).
    - say: 대화 항목(conversation.item.create) + 응답 만들기(response.create) — Pipecat 이 LLMMessagesAppendFrame 을 그렇게 보낸다.
    - 세션 60분 제한: renew_session — 끊기기 전에 새 연결로 바꾸고, 지시문 뒤에 최근 대화 요약을 붙여 넘긴다(긴 기록 재생 없음).
    """
    from . import pictureeye, realtime_engine
    from .retranscribe import OpenAIRetranscriber

    check_keys(cfg)
    terms = tools.board.glossary()  # 받아쓰기 · 이해를 돕는 용어 철자(공장 낱말 + 열린 change 제목)
    llm = realtime_engine.build(cfg, os.environ["OPENAI_API_KEY"], terms, local_voice)
    retranscribe = (OpenAIRetranscriber(os.environ["OPENAI_API_KEY"], cfg.openai_retranscribe_model, "ko", terms)
                    if cfg.openai_retranscribe_model else None)
    eye = pictureeye.PictureReader(pictureeye.client_for(cfg, os.environ["OPENAI_API_KEY"]), only=llm._settings.model in pictureeye.WEAK_EYES)
    llm.base_instructions += pictureeye.EYE_TALK_STYLE if eye.only else pictureeye.READ_STYLE
    llm._apply_instructions(llm.base_instructions)
    register_tools(llm, tools, pictureeye.specs(eye.only))
    # 첫 문맥에서 늘 한 번 답하는 엔진이라, 쌓인 알림이 없으면 짧은 인사로 정해 둔다.
    return Engine("openai-realtime", llm, _append_user,
                  lambda op: [{"role": "user", "content": op or greeting_text()}],
                  renew=llm.renew_session, greets=True, retranscribe=retranscribe, eye=eye)
