"""OpenAI Realtime 엔진(Pipecat OpenAIRealtimeLLMService 하위) — 세션 잇기 · 서버 사건 기록.

서버 사건 기록(voice-log 의 「engine-event」 줄 · 측정 틀의 원인 찾기)
- 오류(`error` · `*.failed` · 실패한 `response.done`)는 내용까지 — 가림(textutil.mask)을 거치고, 키 · 머리글은 보내지도 받지도 않는다.
- 말 감지(`input_audio_buffer.speech_*`) · 받아쓰기 끝(`…input_audio_transcription.completed`) · 응답 시작/끝 · 세션 만들기/고치기는 시각만
  (대화 항목 번호 item_id 는 남김 — 말 감지 시각과 늦게 온 받아쓴 글을 잇는 데 씀).
- 보낸 것: `session.update` 는 설정 요약(모델 · 목소리 · 말 차례 · 받아쓰기 · 도구 이름 · 지시문 길이), 소리 덧붙이기는 5초마다 합계
  (보낸 바이트 · 24kHz 로 친 초).
- 서버 사건의 꼴을 읽지 못하면(Pipecat 1.18 은 그때 수신 고리를 끝냄) 그 사건만 「(읽지 못한 서버 사건)」으로 남기고 건너뛴다.
  수신 고리가 끝나거나 오류로 멈추면 그 까닭을 남긴다.
"""
from __future__ import annotations

import asyncio
import base64
import json
import time
import uuid
from collections import deque
from typing import Any, Callable

from loguru import logger
from pipecat.frames.frames import LLMTextFrame
from pipecat.services.openai.realtime import events as rt_events
from pipecat.services.openai.realtime.llm import OpenAIRealtimeLLMService

from . import engine_end
from .board import mask
from .localvoice import ITEM
from .prompts import FRONT_INSTRUCTIONS, LOCAL_VOICE_STYLE

# 시각만 남기는 서버 사건
TIMED_EVENTS = {
    "session.created", "session.updated",
    "input_audio_buffer.speech_started", "input_audio_buffer.speech_stopped", "input_audio_buffer.committed",
    "conversation.item.input_audio_transcription.completed",
    "response.created", "response.done", "response.output_audio.done",
    "response.function_call_arguments.done",
}
AUDIO_SUMMARY_SECS = 5.0
OPEN_SECS = 10.0  # 세션이 열리기를 기다리는 한도
SILENT_TOOLS = ("readback",)  # 이 도구를 부르는 응답의 말은 내보내지 않는다(되읽기는 화면 카드로만)
HOLD_AUDIO_SECS = 6.0  # 사람 말에 이은 응답을 붙들어 두는 한도(만들어진 소리 길이) — 넘으면 앞말이 아니라 답으로 보고 흘려보낸다
TRIM_EVENT_PREFIX = "vf_heard_"  # 들려준 데까지만 남기려고 넣는 항목의 번호 머리(이 맥 목소리)
DELETE_EVENT_PREFIX = "vf_unheard_"  # 들려주지 않은 말을 엔진 대화에서 지우는 요청의 번호 머리
PICTURE_PREFIX = "vfpic_"  # 띄운 그림 항목 · 그 요청의 번호 머리(pictures.py) — 서버가 받았는지 · 거절했는지를 이 번호로 안다
OPENAI_RATE = 24000
TEXT_CPS = 7.0  # 글 답을 붙들 때 말 길이로 치는 속도(초당 글자) — 같은 한도(HOLD_AUDIO_SECS)를 쓰려고


class _LoggedSocket:
    """WebSocket 을 감싸 받은 글을 하나씩 기록 함수에 보여 준다(보내기 · 닫기는 그대로).

    Pipecat 1.18 은 서버 사건의 꼴을 읽지 못하면(새 필드 값 등) 예외로 수신 고리 전체를 끝내 그 뒤 사건을 모두 잃는다.
    여기서 먼저 읽어 보고, 읽지 못하는 사건은 「(읽지 못한 서버 사건)」으로 남기고 건너뛴다 — 나머지 사건은 계속 받는다.
    """

    def __init__(self, ws, on_message: Callable[[Any], None], on_unreadable: Callable[[str, str], None]):
        self._ws = ws
        self._on = on_message
        self._bad = on_unreadable

    def __getattr__(self, name):
        return getattr(self._ws, name)

    def __aiter__(self):
        return self._iter()

    async def _iter(self):
        async for message in self._ws:
            try:
                self._on(message)
            except Exception as e:  # 기록 실패가 수신을 막지 않게
                logger.debug(f"서버 사건 기록 실패: {e}")
            try:
                rt_events.parse_server_event(message)
            except Exception as e:
                try:
                    etype = str(json.loads(message).get("type"))
                except Exception:
                    etype = "?"
                self._bad(etype, str(e))
                continue
            yield message


class FactoryOpenAIRealtime(OpenAIRealtimeLLMService):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.event_sink: Callable[[dict], None] | None = None
        self.events: deque[dict] = deque(maxlen=300)
        self._audio_bytes = 0
        self._audio_bytes_total = 0
        self._audio_since = time.monotonic()
        self._first_audio_delta: set[str] = set()
        # 사람 말이 시작 · 끝난 시각(item_id → time.monotonic) — 받아쓴 글이 늦게 와도 그 말이 언제였는지 알게
        self.speech_started_at: dict[str, float] = {}
        self.speech_stopped_at: dict[str, float] = {}
        # 받아쓰기가 빈칸(또는 실패)인 사람 말 — 런타임이 다시 받아쓴다
        self.on_empty_transcript: Callable[[str], None] | None = None
        self.base_instructions = FRONT_INSTRUCTIONS
        # 토큰 사용량(응답마다 response.done 의 usage, 받아쓰기마다 transcription.completed 의 usage) — 측정 틀이 비용을 셈
        self.usage_log: list[dict] = []
        self.transcribe_model = ""
        # 사용량 한 줄이 생길 때마다 부를 곳(앞단 세션 — 화면 비용 칩 · 날짜별 합계, stage-ui 12-19)
        self.on_usage: Callable[[dict], None] | None = None
        # 응답을 만드는 중(response.create 를 보낸 뒤)에 넣은 대화 항목이 있음 — 그 응답에는 들지 않는다(V-1219-08 실제 엔진 시험:
        # 연결 첫마디 인사 중에 글로 보낸 질문이 답을 받지 못했음)
        self._vf_late_item = False
        self._vf_opened = asyncio.Event()  # 세션이 열려 대화 항목을 넣을 수 있음(끝나도 켠다 — 기다리던 쪽이 풀려나게)
        self._vf_quiet = None  # 인사 없이 여는 연결의 문맥 — 세션이 열리면 쓰고 비운다
        self._vf_early = False  # 세션이 열리기 전에 온 말이 있음
        # 소리 없는 되읽기(12-27 실제 엔진: 되읽기를 부르는 응답이 「정리해서 진행할게요」부터 말함) — 아래 「되읽기의 앞말」
        self._vf_user_turn = False  # 사람 말이 끝남 → 다음 응답이 그 말에 대한 것
        self._vf_held: list | None = None  # 붙들어 둔 소리 · 글 사건(None = 붙들지 않음)
        self._vf_held_secs = 0.0
        self._vf_mute = False  # 이 응답의 남은 말을 버림
        self._vf_unheard: list[str] = []  # 버린 말의 대화 항목 번호 — 응답이 끝나면 엔진 대화에서도 지움
        self.preambles_dropped = 0  # 막은 앞말 수(측정 틀)
        # 이 맥 목소리(localvoice.py) — 엔진은 글로만 답한다. 붙들어 둔 글은 on_held 로 보여 첫 문장을 미리 만들게 하고, 버리면 on_held_drop
        self.local_voice = False
        self.on_held: Callable[[str], None] | None = None
        # 연결이 끝남(engine_end.py) — 까닭을 한 번만 알리고 그 뒤로는 아무것도 보내지 않는다. 대화가 이어지는 오류는 on_error 로
        self.on_end: Callable[[str, str], None] | None = None  # (종류, 코드)
        self.on_error: Callable[[str, str], None] | None = None
        self.ended = False
        self._renewing = False  # 새 세션으로 잇는 중 — 잠깐의 연결 오류로는 대화를 끝내지 않는다
        self._vf_last_error: tuple[str, str] = ("", "")  # 바로 앞 사건이 오류였으면 그 (코드, 종류) — 그 뒤 다른 사건이 오면 비운다
        self._vf_asked = ""  # 마지막 답 요청의 번호 — 그것이 거절되면 사람에게 알린다
        self.on_held_drop: Callable[[], None] | None = None
        self._vf_pics: dict[str, asyncio.Future] = {}  # 보낸 그림 항목 → 받음(빈 글) · 거절된 까닭
        self._vf_items_now: set[str] = set()  # 만들고 있는 응답의 말 항목
        self._vf_trim: list[tuple[str, str]] = []  # 그 응답이 끝나면 들은 데까지로 바꿀 항목

    # ---- 기록 --------------------------------------------------------------
    def _record(self, row: dict) -> None:
        row = {"t": round(time.monotonic(), 3), **row}
        self.events.append(row)
        if self.event_sink is not None:
            try:
                self.event_sink(row)
            except Exception as e:
                logger.debug(f"engine-event 기록 실패: {e}")

    def _on_server_message(self, message: Any) -> None:
        try:
            evt = json.loads(message)
        except (TypeError, ValueError):
            self._record({"dir": "in", "type": "(읽지 못한 글)", "size": len(message or "")})
            return
        etype = str(evt.get("type") or "")
        item = str(evt.get("item_id") or "")
        self._vf_last_error = ("", "")
        if self._vf_pics:
            if etype in ("conversation.item.added", "conversation.item.created", "conversation.item.done"):
                self._vf_pic_done(str((evt.get("item") or {}).get("id") or ""), "")
            elif etype == "error":
                err = evt.get("error") or {}
                self._vf_pic_done(str(err.get("event_id") or ""), str(err.get("code") or err.get("type") or "refused"))
        if etype == "conversation.item.input_audio_transcription.completed" and evt.get("usage"):
            self._note_usage("transcribe", evt.get("usage"), item=item)
        if etype == "error" or etype.endswith(".failed"):
            detail = evt.get("error") or {}
            code, kind = str(detail.get("code") or ""), str(detail.get("type") or "")
            if etype == "error":
                self._vf_last_error = (code, kind)
            if engine_end.kind_of(code, kind) != engine_end.LOST:  # 키 · 한도 · 권한 — 오류 글에 키 일부가 있을 수 있어 코드만
                detail = {"type": kind, "code": code}
            row = {"dir": "in", "type": etype, "error": mask(engine_end.scrub(json.dumps(detail, ensure_ascii=False))[:800])}
            if item:
                row["item_id"] = item
            self._record(row)
            if etype == "conversation.item.input_audio_transcription.failed" and item:
                self._empty_transcript(item)
        elif etype == "conversation.item.input_audio_transcription.completed" and not str(evt.get("transcript") or "").strip():
            # 받아쓴 글 본문은 남기지 않지만 「빈칸」인 것은 남긴다 — 짧은 대답이 빈칸이 되는 일을 가려내려고
            self._record({"dir": "in", "type": etype, "item_id": item, "empty": True})
            if item:
                self._empty_transcript(item)
        elif etype == "response.done":
            resp = evt.get("response") or {}
            row = {"dir": "in", "type": etype, "status": resp.get("status")}
            if resp.get("status") not in (None, "completed"):
                why = resp.get("status_details") or {}
                err = why.get("error") or {}
                if engine_end.kind_of(err.get("code"), err.get("type")) != engine_end.LOST:  # 오류 글은 빼고 코드 · 종류만(위와 같은 까닭)
                    why = {**why, "error": {"type": err.get("type"), "code": err.get("code")}}
                row["status_details"] = mask(engine_end.scrub(json.dumps(why, ensure_ascii=False))[:800])
            u = self._note_usage("response", resp.get("usage"), modalities=resp.get("output_modalities"))
            if u:
                row["usage"] = {k: v for k, v in u.items() if k not in ("t", "kind")}
            self._record(row)
        elif etype == "response.output_audio.delta":
            rid = str(evt.get("response_id") or "")
            if rid not in self._first_audio_delta:
                self._first_audio_delta.add(rid)
                self._record({"dir": "in", "type": "response.output_audio.delta(첫 조각)"})
        elif etype in TIMED_EVENTS:
            row = {"dir": "in", "type": etype}
            item = evt.get("item_id")
            if item:
                row["item_id"] = str(item)  # 대화 항목 번호(내용 아님)
            if etype in ("input_audio_buffer.speech_started", "input_audio_buffer.speech_stopped") and item:
                m = self.speech_started_at if etype.endswith("started") else self.speech_stopped_at
                m[str(item)] = time.monotonic()
                if len(m) > 300:
                    m.pop(next(iter(m)))
            self._record(row)
            if etype == "input_audio_buffer.committed":
                self.note_user_turn()

    def _note_usage(self, kind: str, usage, modalities=None, item: str = "") -> dict | None:
        """usage(토큰 수만 — 글 본문 없음)를 한 줄로. 입력은 글 · 소리 · 캐시된 글 · 캐시된 소리, 출력은 글 · 소리."""
        if not isinstance(usage, dict):
            return None
        row = usage_row(usage)
        row.update({"t": round(time.monotonic(), 3), "kind": kind})
        if kind == "transcribe":
            row["model"] = self.transcribe_model
            # 받아쓰기 usage 가 초(duration)가 아니면 그 말의 말 감지 길이로 분당 단가를 셈한다(화면 비용 칩 — usage.py)
            if "seconds" not in row and item and item in self.speech_started_at and item in self.speech_stopped_at:
                row["seconds_est"] = round(max(0.0, self.speech_stopped_at[item] - self.speech_started_at[item]), 2)
        elif modalities:
            row["modalities"] = list(modalities)
        self.usage_log.append(row)
        if len(self.usage_log) > 5000:
            self.usage_log.pop(0)
        if self.on_usage is not None:
            try:
                self.on_usage(row)
            except Exception as e:
                logger.debug(f"사용량 알림 실패: {e}")
        return row

    def _empty_transcript(self, item: str) -> None:
        if self.on_empty_transcript is not None:
            try:
                self.on_empty_transcript(item)
            except Exception as e:
                logger.debug(f"다시 받아쓰기 요청 실패: {e}")

    def _on_unreadable(self, etype: str, error: str) -> None:
        logger.warning(f"OpenAI Realtime 서버 사건을 읽지 못해 건너뜀: {etype}")
        self._record({"dir": "in", "type": "(읽지 못한 서버 사건)", "event": etype, "error": mask(engine_end.scrub(error))[:800]})

    # ---- 연결의 끝 ----------------------------------------------------------
    async def _end(self, kind: str, code: str) -> None:
        """이 연결은 끝났다(우리가 닫은 것이 아님) — 소켓을 놓아 보내기를 멈추고 까닭을 한 번 알린다. 저절로 다시 잇지 않는다."""
        if self.ended or self._disconnecting:
            return
        self.ended = True
        self._vf_opened.set()
        ws, self._websocket = self._websocket, None  # 이 뒤의 보내기는 모두 버려진다
        self._api_session_ready = False
        self._record({"dir": "in", "type": "(연결 끝)", "end": kind, "code": code})
        logger.warning(f"실시간 엔진 연결 끝: {kind} ({code or '-'})")
        if self.on_end is not None:
            self.on_end(kind, code)
        if ws is not None:
            try:
                await asyncio.wait_for(ws.close(), 2.0)
            except Exception:
                pass

    # ---- 연결의 시작 ----------------------------------------------------------
    def open_quietly(self, context) -> None:
        """연결 전에 — 물음을 가지고 여는 연결(주간 보고를 보다가 묻는 말). 인사할 첫 문맥을 보내지 않고, 세션이 열리면 도구만 알린 뒤 사람의 말을 기다린다."""
        self._vf_quiet = context

    async def wait_open(self, secs: float = OPEN_SECS) -> bool:
        """대화 항목을 넣을 수 있을 때까지 — 열리기 전에 보낸 항목은 Pipecat 이 말없이 버린다."""
        try:
            await asyncio.wait_for(self._vf_opened.wait(), secs)
        except asyncio.TimeoutError:
            pass
        return self._api_session_ready and not self.ended

    async def _handle_evt_session_updated(self, evt):
        await super()._handle_evt_session_updated(evt)
        context, self._vf_quiet = self._vf_quiet, None
        # 열리기 전에 말이 먼저 왔으면 Pipecat 의 길 그대로 — 그 말이 첫 문맥이 되어 답이 만들어진다(여기서 설정을 끝내면 그 말이 버려진다)
        if context is not None and self._context is None and not self._vf_early:
            self._context, self._llm_needs_conversation_setup = context, False
            await self._send_session_update()
        self._vf_opened.set()

    async def _handle_messages_append(self, frame):
        self._vf_early = self._vf_early or self._llm_needs_conversation_setup
        await super()._handle_messages_append(frame)

    async def push_error(self, error_msg: str, exception: Exception | None = None, **kw):
        """연결 오류는 끝으로, 나머지는 on_error 로(없으면 Pipecat 의 길). 끝난 뒤의 오류는 버린다 — 닫힌 연결에 보낼 때마다 오류가 쌓였음."""
        if self.ended:
            return
        end = engine_end.of_exception(exception) if exception is not None else None
        if end is not None and self._renewing and end[0] not in engine_end.FINAL:
            self._record({"dir": "in", "type": "(잇기 실패)", "code": end[1]})
        elif end is not None:
            await self._end(*end)
        elif self.on_error is not None:
            self.on_error("", engine_end.scrub(mask(error_msg))[:300])
        else:
            await super().push_error(error_msg=engine_end.scrub(error_msg), exception=exception, **kw)

    async def _handle_evt_error(self, evt):
        """오류 사건 — 내용은 _on_server_message 가 기록했다. Pipecat 은 여기서 수신 고리를 끝내므로 아래에서 연결의 끝으로 다룬다."""

    async def send_client_event(self, event):
        if self.ended:
            return
        etype = getattr(event, "type", "")
        if etype == "input_audio_buffer.append":
            n = (len(getattr(event, "audio", "") or "") * 3) // 4
            self._audio_bytes += n
            self._audio_bytes_total += n
            now = time.monotonic()
            if now - self._audio_since >= AUDIO_SUMMARY_SECS:
                secs = self._audio_bytes / 2 / OPENAI_RATE
                self._record({"dir": "out", "type": "input_audio_buffer.append(합계)", "bytes": self._audio_bytes,
                              "audio_secs": round(secs, 2), "wall_secs": round(now - self._audio_since, 2)})
                self._audio_bytes, self._audio_since = 0, now
        elif etype == "session.update":
            self._record({"dir": "out", "type": etype, **session_summary(getattr(event, "session", None))})
        elif etype:
            if etype == "response.create":
                self._vf_asked = str(getattr(event, "event_id", "") or "")
            self._record({"dir": "out", "type": etype})
        await super().send_client_event(event)

    async def _receive_task_handler(self):
        if self._websocket is not None and not isinstance(self._websocket, _LoggedSocket):
            self._websocket = _LoggedSocket(self._websocket, self._on_server_message, self._on_unreadable)
        try:
            await super()._receive_task_handler()
            self._record({"dir": "in", "type": "(수신 고리 끝남)"})
            code, kind = self._vf_last_error
            end = engine_end.kind_of(code, kind)
            closed = getattr(self._websocket, "close_code", None)
            await self._end(end if end != engine_end.LOST else engine_end.kind_of(status=closed), code or f"close-{closed or 0}")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            # Pipecat 1.18 은 서버 사건 꼴을 읽지 못하면 예외로 수신 고리를 끝낸다 — 까닭을 남기고 오류로 알린다.
            self._record({"dir": "in", "type": "(수신 고리 오류)", "error": mask(engine_end.scrub(e))[:800]})
            code, kind = self._vf_last_error  # 오류 사건을 먼저 받았으면 그 코드가 더 또렷하다
            end = engine_end.kind_of(code, kind)
            await self._end(*((end, code) if end != engine_end.LOST else engine_end.of_exception(e) or (engine_end.LOST, type(e).__name__)))

    # ---- 응답 중에 넣은 항목 — 그 응답이 끝나면 답한다 ------------------------------------
    async def _send_message_item(self, text: str, role: str = "system"):
        """응답을 만드는 중에 넣은 항목(사람이 글로 보낸 말 · 급한 알림)은 그 응답에 들지 않는다 — API 는 response.create 를 받은 때의
        대화로 답을 만들고, 같은 연결에서 그 뒤에 보낸 항목은 그 뒤에 처리한다. 표시해 두었다가 response.created 가 와도
        「답할 것이 남음」을 지우지 않게 한다(Pipecat 1.18 은 response.created 에서 지움 — 그래서 미뤄 둔 응답이 버려졌음)."""
        if self._response_active:
            self._vf_late_item = True
        await super()._send_message_item(text, role=role)

    async def _handle_evt_response_created(self, evt):
        late, self._vf_late_item = self._vf_late_item, False
        self._vf_held, self._vf_held_secs, self._vf_mute = ([] if self._vf_user_turn else None), 0.0, False
        self._vf_user_turn = False
        self._vf_items_now = set()
        await super()._handle_evt_response_created(evt)
        if late:
            self._results_awaiting_response = True  # 이 응답이 끝나면(response.done) 미뤄 둔 응답을 만든다

    # ---- 되읽기의 앞말 — 소리로 나가기 전에 막는다 ------------------------------------
    # 한 응답 안에서 말이 먼저, 도구 호출이 나중에 온다. 되읽기인지는 도구 호출 항목이 올 때에야 알므로, 사람 말에 이은 응답의 소리 · 글을
    # 잠깐 붙들었다가 되읽기면 버리고 아니면 차례대로 내보낸다. 말뜻은 보지 않는다(도구 이름만).
    # 붙들지 않는 응답: 도구 결과 뒤의 답 · 연결 첫마디 · 알림 · 그림 설명 단계(첫 소리가 늦어지지 않게).
    def note_user_turn(self) -> None:
        """사람이 말을 마쳤거나 글을 보냄 — 다음 응답을 붙들어 본다."""
        self._vf_user_turn = True

    async def _vf_hold(self, handler, evt, secs: float = 0.0) -> None:
        if self._vf_mute:
            self._vf_note_unheard(evt)
            return
        if self._vf_held is None:
            await handler(evt)
            return
        self._vf_held.append((handler, evt))
        self._vf_held_secs += secs
        if self._vf_held_secs > HOLD_AUDIO_SECS:
            await self._vf_release()

    def _vf_note_unheard(self, evt) -> None:
        item = str(getattr(evt, "item_id", "") or "")
        if item and item not in self._vf_unheard:
            self._vf_unheard.append(item)

    async def _vf_release(self) -> None:
        held, self._vf_held = self._vf_held, None
        for handler, evt in held or []:
            await handler(evt)

    def _vf_drop(self) -> None:
        """붙들어 둔 말을 버리고 이 응답의 남은 말도 내보내지 않는다."""
        held, self._vf_held, self._vf_mute = self._vf_held, None, True
        if self.on_held_drop is not None:
            self.on_held_drop()
        for _, evt in held or []:
            self._vf_note_unheard(evt)

    async def _handle_evt_audio_delta(self, evt):
        await self._vf_hold(super()._handle_evt_audio_delta, evt, len(evt.delta or "") * 3 / 4 / 2 / OPENAI_RATE)

    async def _handle_evt_audio_transcript_delta(self, evt):
        await self._vf_hold(super()._handle_evt_audio_transcript_delta, evt)

    async def _handle_evt_text_delta(self, evt):
        if self.on_held is not None and self._vf_held is not None and not self._vf_mute:
            self.on_held(evt.delta or "")
        await self._vf_hold(self._vf_push_text, evt, len(evt.delta or "") / TEXT_CPS)

    async def _vf_push_text(self, evt):
        """글 답 조각 — 어느 대화 항목의 글인지 달아 보낸다(끼어들면 그 항목을 들은 데까지로 바꿈)."""
        if not evt.delta:
            return
        item = str(getattr(evt, "item_id", "") or "")
        frame = LLMTextFrame(evt.delta)
        if item:
            self._vf_items_now.add(item)
            frame.metadata[ITEM] = item
        await self.push_frame(frame)

    # ---- 이 맥 목소리 — 엔진 대화에는 사람이 들은 말만 ------------------------------------
    async def trim_items(self, items: list[str], heard: str) -> None:
        """끼어들어 다 들려주지 못한 답 — 그 글 항목을 들은 데까지의 글로 바꾼다(듣지 못했으면 지움). 소리로 답할 때 Pipecat 이 하는
        conversation.item.truncate 는 소리 항목에만 되어 글 답에는 쓸 수 없다. 아직 만들고 있는 응답이면 끝난 뒤에 한다."""
        if not items:
            return
        rows = [(it, heard if n == 0 else "") for n, it in enumerate(items)]
        if self._response_active and self._vf_items_now & set(items):
            self._vf_trim += rows
            return
        await self._vf_send_trims(rows)

    async def _vf_send_trims(self, rows: list[tuple[str, str]]) -> None:
        for item, heard in rows:
            if heard:
                await self.send_client_event(rt_events.ConversationItemCreateEvent(
                    event_id=TRIM_EVENT_PREFIX + item, previous_item_id=item, item=_said(heard)))
            await self.send_client_event(rt_events.ConversationItemDeleteEvent(event_id=DELETE_EVENT_PREFIX + item, item_id=item))

    async def add_said(self, text: str) -> None:
        """앞단이 바로 읽어 준 말(그림 단계)을 엔진이 한 말로 남긴다 — 답을 만들지 않음."""
        await self.send_client_event(rt_events.ConversationItemCreateEvent(event_id=TRIM_EVENT_PREFIX + "said", item=_said(text)))

    async def use_builtin_voice(self, voice: str) -> None:
        """목소리 서버가 실패함 — 같은 연결에서 다음 답부터 엔진이 직접 말하게 한다(대화는 그대로 · 소리 출력 비용이 다시 듦)."""
        self.local_voice = False
        self.on_held = self.on_held_drop = None
        sp = self._settings.session_properties
        sp.output_modalities = ["audio"]
        sp.audio.output = rt_events.AudioOutput(voice=voice)
        self.base_instructions = self.base_instructions.replace(LOCAL_VOICE_STYLE, "")
        self._apply_instructions(str(self._settings.system_instruction or "").replace(LOCAL_VOICE_STYLE, ""))
        await self._send_session_update()

    async def _handle_evt_conversation_item_added(self, evt):
        if evt.item.type == "function_call":
            if evt.item.name in SILENT_TOOLS:
                if self._vf_held:
                    self.preambles_dropped += 1
                    self._record({"dir": "in", "type": "(되읽기 앞말 막음)", "audio_secs": round(self._vf_held_secs, 2)})
                self._vf_drop()
            elif self._vf_held is not None:
                await self._vf_release()  # 다른 도구 — 답과 함께 부른 것일 수 있어 막지 않는다
        await super()._handle_evt_conversation_item_added(evt)

    async def _handle_evt_speech_started(self, evt):
        if self._vf_held is not None:  # 아직 들려주지 않은 말 위로 사람이 말함 — 서버가 이 응답을 끊으므로 뒤늦게 내보내지 않는다
            self._vf_drop()
        await super()._handle_evt_speech_started(evt)

    async def _handle_evt_response_done(self, evt):
        if self._vf_held is not None:
            if evt.response.status == "cancelled":  # 들려주기 전에 끊긴 답
                self._vf_drop()
            else:
                await self._vf_release()
        self._vf_mute = False
        gone, self._vf_unheard = self._vf_unheard, []
        self._vf_items_now = set()
        trims, self._vf_trim = self._vf_trim, []
        await self._vf_send_trims(trims)
        for item in gone:  # 사람이 듣지 못한 말 — 엔진도 했다고 여기지 않게(다음 되읽기에서 되풀이하는 본보기가 되지 않게)
            await self.send_client_event(rt_events.ConversationItemDeleteEvent(event_id=DELETE_EVENT_PREFIX + item, item_id=item))
        failed = evt.response.status == "failed"
        err = ((evt.response.status_details or {}).get("error") or {}) if failed else {}
        kind = engine_end.kind_of(err.get("code"), err.get("type")) if failed else ""
        if kind in engine_end.FINAL:  # 한도 · 잔액처럼 다음 답도 같은 까닭으로 실패할 것
            await self._end(kind, str(err.get("code") or err.get("type") or ""))
        tell, self.on_error = self.on_error, (lambda *_: None) if failed and self.on_error else self.on_error  # Pipecat 이 오류 글 그대로 알리는 것 대신
        try:
            await super()._handle_evt_response_done(evt)
        finally:
            self.on_error = tell
        if failed and not self.ended and tell is not None:
            tell(kind if kind == engine_end.RATE else "", str(err.get("code") or err.get("type") or "response-failed"))

    async def _maybe_handle_evt_retrieve_conversation_item_error(self, evt):
        """요청 하나가 거절된 것(지우기 · 목소리 바꾸기 …)은 연결의 끝이 아니다 — Pipecat 1.18 은 모르는 오류를 받으면 수신 고리를 끝낸다.
        키 · 한도 · 권한만 끝으로 넘긴다. 서버가 정말 닫으면 수신 고리가 끝나 그때 알린다."""
        err = evt.error
        if str(err.event_id or "").startswith((DELETE_EVENT_PREFIX, TRIM_EVENT_PREFIX, PICTURE_PREFIX)):
            return True
        if await super()._maybe_handle_evt_retrieve_conversation_item_error(evt):
            return True
        kind = engine_end.kind_of(err.code, err.type)
        if kind in engine_end.FINAL:
            return False
        if err.event_id and err.event_id == self._vf_asked and err.code != "conversation_already_has_active_response" and self.on_error is not None:
            self.on_error(kind if kind == engine_end.RATE else "", str(err.code or err.type or "request-refused"))  # 답 요청이 거절됨 — 오지 않을 답을 기다리지 않게
        return True

    # ---- 대화 이어 붙이기 · 세션 잇기 ----------------------------------------------
    def carry_over(self, summary: str) -> None:
        """연결 전에 — 앞 연결의 대화 요약을 이 세션 지시문 끝에 붙인다(첫 session.update 에 실림). 빈 글이면 기본 지시문으로."""
        self._apply_instructions(self.base_instructions + (("\n\n" + summary) if summary else ""))

    def _apply_instructions(self, instructions: str) -> None:
        """지시문을 바꾼다 — 설정 두 자리 + Pipecat 이 쥔 「바탕 지시문」. 바탕 지시문을 빼면 도구가 등록 · 바뀔 때마다 Pipecat 이 처음 지시문으로
        다시 짜서(`_compose_system_instruction`) 앞 연결 요약 · 화면 맥락이 두 번째 session.update 에서 사라졌다(12-20 녹화: 지시문 7569 → 6537자)."""
        self._settings.system_instruction = instructions
        sp = self._settings.session_properties
        if hasattr(sp, "instructions"):
            sp.instructions = instructions
        if hasattr(self, "_base_system_instruction"):
            self._base_system_instruction = instructions
            compose = getattr(self, "_compose_system_instruction", None)
            if compose is not None:
                compose()

    # ---- 영상 검토 장면 그림(12-19 video-review) ------------------------------------------
    async def add_image_item(self, text: str, jpeg: bytes, detail: str = "auto") -> None:
        """대화에 사람 쪽 항목(글 + 그림)을 넣는다 — 대답을 만들지 않음(response.create 없음). 판서가 겹친 장면 그림을
        review_notes 결과보다 먼저 넣어, 엔진이 그 결과에 답할 때 그림을 보고 판서가 가리키는 것을 말로 바꾸게 한다(review.py)."""
        await self.send_client_event(rt_events.ConversationItemCreateEvent(item=image_item(text, jpeg, detail)))

    def _vf_pic_done(self, ref: str, why: str) -> None:
        f = self._vf_pics.pop(ref, None)
        if f is not None and not f.done():
            f.set_result(why)

    async def add_picture(self, text: str, jpeg: bytes, detail: str = "high", timeout: float = 8.0) -> tuple[bool, str]:
        """사람이 띄운 그림(pictures.py) — add_image_item 과 같은 항목을 넣고, 서버가 받았다고 답할 때까지 기다린다 → (받음, 까닭)."""
        if self.ended or self._websocket is None:
            return False, "no-connection"
        ref = PICTURE_PREFIX + uuid.uuid4().hex[:20]
        done = self._vf_pics[ref] = asyncio.get_running_loop().create_future()
        try:
            await self.send_client_event(rt_events.ConversationItemCreateEvent(event_id=ref, item=image_item(text, jpeg, detail, id=ref)))
            why = await asyncio.wait_for(done, timeout)
        except asyncio.TimeoutError:
            why = "no-answer"
        finally:
            self._vf_pics.pop(ref, None)
        return not why, why

    async def add_note_item(self, text: str) -> None:
        """대화에 앞단 메모(system 항목)를 넣는다 — 대답을 만들지 않고, 「응답 중에 넣은 항목」 표시(_send_message_item)도 하지 않는다
        (검토 장면 메모는 답할 것이 아님 — review.py)."""
        item = rt_events.ConversationItem(type="message", role="system",
                                          content=[rt_events.ItemContent(type="input_text", text=text)])
        await self.send_client_event(rt_events.ConversationItemCreateEvent(item=item))

    async def renew_session(self, summary: str) -> None:
        """새 세션으로 잇기. 문맥은 런타임이 비웠다(요약은 지시문으로 넘김) — 다시 보낼 대화가 없으므로
        대화 설정을 끝난 것으로 두어, 사람이 말하기 전에 엔진이 먼저 답하지 않게 한다(Pipecat 1.18 내부 상태)."""
        self._apply_instructions(self.base_instructions + "\n\n" + summary)
        await self._disconnect()
        self._llm_needs_conversation_setup = False
        self._renewing = True
        try:
            await self._connect()  # session.created → session.update(새 지시문 · 도구)
        finally:
            self._renewing = False
        if self._websocket is None and not self.ended:  # Pipecat 은 열지 못해도 예외를 내지 않는다 — 부른 쪽이 뒤에 다시 잇게
            raise ConnectionError("새 세션을 열지 못함")


def _said(text: str):
    return rt_events.ConversationItem(type="message", role="assistant", content=[rt_events.ItemContent(type="output_text", text=text)])


def image_item(text: str, jpeg: bytes, detail: str, **kw) -> rt_events.ConversationItem:
    """사람 쪽 대화 항목 하나(글 + 그림) — 영상 검토 장면과 띄운 그림이 함께 쓴다."""
    uri = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
    return rt_events.ConversationItem(type="message", role="user", content=[
        rt_events.ItemContent(type="input_text", text=text),
        rt_events.ItemContent(type="input_image", image_url=uri, detail=detail),
    ], **kw)


def usage_row(usage: dict) -> dict:
    """OpenAI Realtime usage → 숫자 칸. type: duration(초로 셈하는 받아쓰기)이면 seconds 만."""
    if usage.get("type") == "duration":
        return {"seconds": float(usage.get("seconds") or 0)}
    ind = usage.get("input_token_details") or {}
    cached = ind.get("cached_tokens_details") or {}
    outd = usage.get("output_token_details") or {}
    in_text = int(ind.get("text_tokens") or 0)
    in_image = int(ind.get("image_tokens") or 0)  # 띄운 그림 · 영상 검토 장면 — 글과 단가가 다르다
    in_audio = int(ind.get("audio_tokens") or 0)
    if not ind and usage.get("input_tokens"):
        in_text = int(usage.get("input_tokens") or 0)  # 나눔이 없으면 글로 침
    out_text = int(outd.get("text_tokens") or 0)
    out_audio = int(outd.get("audio_tokens") or 0)
    if not outd and usage.get("output_tokens"):
        out_text = int(usage.get("output_tokens") or 0)
    c_text = int(cached.get("text_tokens") or 0)
    c_audio = int(cached.get("audio_tokens") or 0)
    c_image = int(cached.get("image_tokens") or 0)
    if not cached and ind.get("cached_tokens"):
        c_text = int(ind.get("cached_tokens") or 0)  # 나눔이 없으면 글로 침
    return {"in_text": in_text, "in_audio": in_audio, "in_cached_text": c_text, "in_cached_audio": c_audio,
            **({"in_image": in_image, "in_cached_image": c_image} if in_image else {}),
            "out_text": out_text, "out_audio": out_audio,
            "input_tokens": int(usage.get("input_tokens") or in_text + in_audio + in_image),
            "output_tokens": int(usage.get("output_tokens") or out_text + out_audio)}


def session_summary(session) -> dict:
    """session.update 로 보낸 설정의 요약(지시문 본문 · 키는 넣지 않음)."""
    if session is None:
        return {}
    out: dict[str, Any] = {"model": getattr(session, "model", None)}
    instr = getattr(session, "instructions", None)
    out["instructions_chars"] = len(instr or "")
    audio = getattr(session, "audio", None)
    inp = getattr(audio, "input", None) if audio else None
    outp = getattr(audio, "output", None) if audio else None
    if outp is not None:
        out["voice"] = getattr(outp, "voice", None)
        fmt = getattr(outp, "format", None)
        out["output_format"] = fmt.model_dump(exclude_none=True) if hasattr(fmt, "model_dump") else fmt
    if inp is not None:
        td = getattr(inp, "turn_detection", None)
        out["turn_detection"] = td.model_dump(exclude_none=True) if hasattr(td, "model_dump") else td
        tr = getattr(inp, "transcription", None)
        out["transcription"] = tr.model_dump(exclude_none=True) if hasattr(tr, "model_dump") else tr
        fmt = getattr(inp, "format", None)
        out["input_format"] = fmt.model_dump(exclude_none=True) if hasattr(fmt, "model_dump") else fmt
    tools = getattr(session, "tools", None) or []
    names = []
    for t in tools if isinstance(tools, list) else []:
        names.append(t.get("name") if isinstance(t, dict) else getattr(t, "name", None))
    out["tools"] = names
    return out


# 받아쓰기 용어 힌트(keywords)를 받는 실시간 받아쓰기 모델(Pipecat 1.18 events.InputAudioTranscription 설명)
KEYWORD_TRANSCRIBE_MODELS = ("gpt-transcribe", "gpt-live-transcribe")


def transcription_config(cfg, terms: list[str]):
    model = cfg.openai_transcribe_model or "gpt-realtime-whisper"
    if model in KEYWORD_TRANSCRIBE_MODELS:
        return rt_events.InputAudioTranscription(model=model, keywords=terms or None, languages=["ko", "en"])
    return rt_events.InputAudioTranscription(model=model, language="ko")


def test_url(url: str) -> str:
    """시험용 가짜 서버의 주소 — 이 맥 안만(키를 다른 곳에 보내지 않게)."""
    from urllib.parse import urlparse

    u = urlparse(url)
    if u.scheme != "ws" or u.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("VOICE_OPENAI_REALTIME_URL 은 이 맥의 시험용 서버(ws://127.0.0.1:…)만 받습니다")
    return url


def build(cfg, api_key: str, terms: list[str] | None = None, local_voice: bool = False) -> FactoryOpenAIRealtime:
    """local_voice: 엔진은 듣고 글로만 답한다 — 소리는 이 맥이 만든다(localvoice.py). 모델도 그때 쓰는 것(cfg.persona_model)."""
    from .prompts import glossary_line

    instructions = FRONT_INSTRUCTIONS + (LOCAL_VOICE_STYLE if local_voice else "") + glossary_line(terms or [])
    llm = FactoryOpenAIRealtime(
        api_key=api_key,
        **({"base_url": test_url(cfg.openai_realtime_url)} if cfg.openai_realtime_url else {}),
        settings=OpenAIRealtimeLLMService.Settings(
            model=cfg.persona_model if local_voice else cfg.openai_realtime_model,
            system_instruction=instructions,
            session_properties=rt_events.SessionProperties(
                **({"output_modalities": ["text"]} if local_voice else {}),
                audio=rt_events.AudioConfiguration(
                    input=rt_events.AudioInput(
                        transcription=transcription_config(cfg, terms or []),
                        turn_detection=rt_events.SemanticTurnDetection(eagerness=cfg.openai_vad_eagerness or None),
                    ),
                    output=None if local_voice else rt_events.AudioOutput(voice=cfg.openai_realtime_voice),
                ),
            ),
        ),
    )
    llm.base_instructions = instructions
    llm.local_voice = local_voice
    llm.transcribe_model = cfg.openai_transcribe_model or "gpt-realtime-whisper"
    return llm
