"""이 맥 목소리 — 엔진이 글로 답하면 문장마다 소리를 받아 지금의 소리 길로 내보낸다(가상 직원 목소리, change persona-avatar-ai-cto).

  엔진(LLM) → **LocalVoice** → OutTap → transport.output → PlayTap

- 엔진의 글 프레임(LLMTextFrame)은 여기서 멈추고 `TTSTextFrame + TTSAudioRawFrame` 으로 바뀌어 나간다. 그 뒤는 엔진이 소리를 직접 내던 때와
  같은 길이라 그림 단계 강조 · 기다림 표시 · 끼어들기가 그대로 「들리는 자리」에 맞는다.
- 말 하나 = `Talk`. 엔진의 응답 하나이거나 앞단이 바로 읽는 글 하나(그림 단계 · 음성 입력의 읽어 주기 — 엔진을 거치지 않음).
  한 번에 하나씩 차례로 낸다. 응답 끝 프레임은 소리를 다 넣은 뒤에 보낸다.
- 답 글은 엔진이 글을 마치는 대로 화면에 한 번에 보낸다(소리를 기다리지 않음 — 목소리가 실패해도 글은 남음).
- 끼어들면 만들던 소리(HTTP 를 끊어 목소리 서버도 멈춤) · 남은 문장 · 아직 안 나간 소리를 함께 버리고, 사람이 들은 데까지를 센다
  (`transport.output` 뒤의 PlayTap 이 문장의 시작과 끝을 알려 줌). 엔진 대화와 앞단 기록은 그만큼만 남긴다.
- 엔진이 말할지 되읽기를 부를지 아직 모르는 동안(realtime_engine 의 붙들기)에는 첫 문장을 미리 만들어만 둔다(`peek`) — 되읽기면 버린다.
- 목소리 서버가 없거나 늦거나 도중에 멈추면 그 말은 글로 남기고 `on_fail` 을 부른 뒤, 새 응답부터는 손대지 않고 지나 보낸다(엔진의 기존 목소리).
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import AsyncIterator, Callable

import httpx
from loguru import logger
from pipecat.frames.frames import (
    CancelFrame,
    DataFrame,
    EndFrame,
    Frame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TTSAudioRawFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
    TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.utils.text.base_text_aggregator import TextType

from .speakable import Sentence, Sentences, spoken

RATE = 24000
CHUNK = RATE * 2 // 10  # 0.1초씩 내보낸다
MARK = "vf_voice"  # 이 목소리가 만든 프레임의 표시(OutTap 이 글을 두 번 세지 않게)
ITEM = "vf_item"  # 엔진 글 프레임에 달린 대화 항목 번호(realtime_engine)
TEXT_WAIT = 45.0  # 응답 끝이 오지 않을 때 다음 말을 막지 않게
WARM_WAIT = 20.0  # 오래 쉰 목소리 서버가 깨는 데 기다려 주는 한도 — 모델이 메모리에서 밀려나 있으면 첫 소리에 몇 초가 걸린다
SEC_PER_CHAR = 0.12  # 글자마다 걸리는 말의 길이 어림(잰 값 0.10~0.14) — 얼마나 모아 두고 시작할지 셀 때만
BUSY_FIRST = 1.0  # 첫 조각이 이보다 늦으면 맥이 바쁜 것으로 본다(한가할 때 0.3~0.5초)
TOO_SLOW = 0.3  # 말하는 빠르기의 이만큼도 못 만들면 한도 안에 시작할 수 없는 말은 기다리지 않는다
HEARD_LAG = 0.25  # 내보낸 때 → 귀에 닿는 때(브라우저 버퍼 · 입 맞춤 지연)의 어림 — 들은 데까지를 셀 때 뺀다
REASONS = {"down": "이 맥에서 가상 직원 목소리를 켜지 않았어요.", "slow": "목소리가 제때 나오지 않았어요.",
           "broken": "목소리가 도중에 끊겼어요. 답 전체는 화면에서 글로 볼 수 있어요."}


class VoiceError(RuntimeError):
    """목소리 서버가 소리를 주지 못함 — kind: down · slow · broken."""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(detail or kind)
        self.kind = kind


async def probe(url: str, timeout: float = 0.7) -> str:
    """목소리 서버가 살아 있나 — 살아 있으면 빈 글, 아니면 까닭. 소리를 만들지는 않는다."""
    if not url:
        return "down"
    try:
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as c:
            await c.get(url + "/health")  # 상태 길이 없는 서버(501 · 404)도 답하면 살아 있는 것
        return ""
    except httpx.ReadTimeout:
        return ""  # 붙었고 소리를 만드느라 답이 늦음(한 번에 하나만 하는 서버) — 정말 멎었으면 첫 문장에서 드러난다(VoiceError slow)
    except httpx.TimeoutException:
        return "slow"
    except httpx.HTTPError:
        return "down"


class VoiceClient:
    """POST /say(글) → 24kHz s16le 모노를 만들어지는 대로."""

    def __init__(self, url: str, first_wait: float = 8.0, stall_wait: float = 4.0):
        self.url, self.first_wait, self.stall_wait = url, first_wait, stall_wait
        self.first = 0.0  # 마지막 문장의 첫 조각이 온 데 걸린 시간
        self.rate: float | None = None  # 만드는 빠르기 ÷ 말하는 빠르기(1 보다 작으면 이어 틀 수 없음) — 모르면 None

    async def warm(self) -> None:
        """짧은 말을 한 번 만들게 해 서버를 깨운다(소리는 버림). 실패는 삼킨다 — 정말 안 되면 첫 문장에서 드러난다."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(WARM_WAIT, connect=1.0), trust_env=False) as c:
                await c.post(self.url + "/say", content="네.".encode("utf-8"), headers={"Content-Type": "text/plain; charset=utf-8", "X-Warm": "1"})
        except httpx.HTTPError:
            pass

    async def say(self, text: str) -> AsyncIterator[bytes]:
        got, t0, secs = False, time.monotonic(), 0.0
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(self.first_wait, connect=1.0), trust_env=False) as c:
                async with c.stream("POST", self.url + "/say", content=text.encode("utf-8"),
                                    headers={"Content-Type": "text/plain; charset=utf-8"}) as r:
                    if r.status_code != 200:
                        raise VoiceError("broken", f"목소리 서버 {r.status_code}")
                    left, it = b"", r.aiter_raw().__aiter__()
                    while True:
                        try:
                            part = await asyncio.wait_for(it.__anext__(), self.stall_wait if got else self.first_wait)
                        except StopAsyncIteration:
                            break
                        now = time.monotonic()
                        if not got:
                            got, self.first, t0 = True, now - t0, now
                            if self.first > BUSY_FIRST:
                                self.rate = None  # 앞 문장 때와 사정이 다르다 — 이 문장에서 다시 잰다
                        elif now - t0 > 0.05:
                            secs += len(part) / 2 / RATE
                            self.rate = secs / (now - t0)
                        left += part
                        while len(left) >= CHUNK:
                            yield left[:CHUNK]
                            left = left[CHUNK:]
                    if len(left) > 1:
                        yield left[: len(left) // 2 * 2]
                    if not got:
                        raise VoiceError("broken", "빈 소리")
        except (asyncio.TimeoutError, httpx.TimeoutException) as e:
            raise VoiceError("broken" if got else "slow", type(e).__name__) from e
        except httpx.HTTPError as e:
            raise VoiceError("broken" if got else "down", type(e).__name__) from e


@dataclass
class SpokenMark(DataFrame):
    """문장의 소리가 시작 · 끝나는 자리 — 소리와 같은 줄에 서서 PlayTap 에 닿을 때가 들리는 때다. index -1 = 말 전체의 끝."""

    talk: "Talk" = None  # type: ignore[assignment]
    index: int = 0
    end: bool = False


@dataclass
class AnswerFrame(DataFrame):
    """답 글 전체 — OutTap 이 화면 · 기록에 적고 그 응답의 번호를 말(talk)에 남긴다."""

    talk: "Talk" = None  # type: ignore[assignment]
    text: str = ""


@dataclass
class Talk:
    kind: str  # engine(엔진의 응답) · say(앞단이 바로 읽는 글)
    cut: Sentences = field(default_factory=Sentences)
    lines: list[Sentence] = field(default_factory=list)
    items: list[str] = field(default_factory=list)  # 엔진 대화 항목 번호
    closed: bool = False
    started: bool = False  # 응답 시작 프레임을 내보냄
    noted: bool = False  # 답 글을 화면에 보냄
    seq: int | None = None
    more: asyncio.Event = field(default_factory=asyncio.Event)
    over: asyncio.Event = field(default_factory=asyncio.Event)  # 끝까지 들렸거나 · 끊겼거나 · 실패함
    failed: bool = False
    secs: dict[int, float] = field(default_factory=dict)  # 문장마다 만든 소리 길이
    heard: int = 0  # 끝까지 들린 문장 수
    playing: tuple[int, float] | None = None  # 지금 들리는 문장 · 시작한 때
    t_open: float = field(default_factory=time.monotonic)
    t_first: float | None = None
    synth: float = 0.0

    @property
    def text(self) -> str:
        return self.cut.text

    def feed(self, piece: str) -> None:
        self.lines += self.cut.feed(piece)
        self.more.set()

    def close(self) -> None:
        if not self.closed:
            self.lines += self.cut.close()
            self.closed = True
            self.more.set()

    def heard_text(self, now: float) -> str:
        """사람이 들은 데까지의 글 — 끝난 문장은 모두, 듣던 문장은 들린 시간만큼(낱말 단위)."""
        end = self.lines[self.heard - 1].end if self.heard else 0
        if self.playing is not None and self.playing[0] == self.heard < len(self.lines):
            i, at = self.playing
            total = self.secs.get(i, 0.0)
            share = min(1.0, max(0.0, now - at - HEARD_LAG) / total) if total else 0.0
            part = self.text[end:self.lines[i].end]
            n = len(part) if share >= 1 else part.rfind(" ", 0, int(len(part) * share) + 1)
            end += max(0, n)
        return self.text[:end].strip()


class LocalVoice(FrameProcessor):
    def __init__(self, client: VoiceClient, *, on_fail: Callable[[str], None], on_cut: Callable[[Talk, str, bool], None],
                 on_done: Callable[[Talk], None] | None = None, log: Callable[..., None] | None = None):
        super().__init__(name="LocalVoice")
        self.client = client
        self.on = True  # 거짓이면 손대지 않고 지나 보낸다(기존 목소리로 이어 감)
        self._on_fail, self._on_cut, self._on_done, self._log = on_fail, on_cut, on_done, log
        self._line: asyncio.Queue[Talk] = asyncio.Queue()
        self._open: Talk | None = None  # 엔진이 글을 쓰는 중인 응답
        self._live: list[Talk] = []  # 시작했고 아직 끝까지 들리지 않은 말
        self._task: asyncio.Task | None = None
        self.cut = asyncio.Event()  # 끼어들기가 여기를 지나 말을 다 버림 — 그 뒤에 넣은 말은 버려지지 않는다
        self._warm: asyncio.Task | None = None  # 연결을 열자마자 목소리 서버를 깨움
        self._pass = False  # 지금 응답은 엔진이 스스로 소리를 내는 응답
        self._ahead: tuple[str, asyncio.Queue, asyncio.Task] | None = None
        self._peek = Sentences()

    # ---- 밖에서 부르는 것 -----------------------------------------------------------
    @property
    def talking(self) -> bool:
        return bool(self._live) or not self._line.empty()

    async def say(self, text: str) -> Talk:
        """글을 엔진을 거치지 않고 바로 읽는다(차례를 기다림)."""
        talk = Talk("say")
        talk.feed(text)
        talk.close()
        self._line.put_nowait(talk)
        return talk

    def peek(self, piece: str) -> None:
        """엔진이 쓰고 있지만 아직 들려줄지 모르는 글 — 첫 문장이 되면 소리를 미리 만들어 둔다(내보내지는 않음)."""
        if not self.on or self._ahead is not None or not self._line.empty() or any(t is not self._open for t in self._live):
            return
        for s in self._peek.feed(piece)[:1]:
            q: asyncio.Queue = asyncio.Queue()
            self._ahead = (s.spoken, q, self.create_task(self._make_ahead(s.spoken, q), "ahead"))

    def drop_peek_soon(self) -> None:
        """되읽기였다 · 사람이 말했다 — 미리 만든 소리를 버린다(엔진의 사건 처리 안에서 부름)."""
        self.create_task(self.drop_peek(), "drop-ahead")

    async def drop_peek(self) -> None:
        self._peek = Sentences()
        ahead, self._ahead = self._ahead, None
        if ahead is not None:
            await self.cancel_task(ahead[2])

    def played(self, mark: SpokenMark) -> None:
        """PlayTap — 문장의 소리가 들리는 자리에 닿음."""
        t = mark.talk
        if mark.index < 0:
            t.over.set()
            if t in self._live:
                self._live.remove(t)
                if self._on_done is not None:
                    self._on_done(t)
        elif mark.end:
            t.heard, t.playing = mark.index + 1, None
        else:
            t.playing = (mark.index, time.monotonic())

    # ---- 프레임 --------------------------------------------------------------------
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if self._task is None and not isinstance(frame, (EndFrame, CancelFrame)):
            self._task = self.create_task(self._run(), "speak")
            if self._warm is None:
                self._warm = self.create_task(self.client.warm(), "warm")
        if isinstance(frame, InterruptionFrame):
            notes = await self._interrupt()
            await self.push_frame(frame, direction)
            for n in notes:  # 끼어들기가 지나간 뒤에 — 앞에서 보내면 함께 버려진다
                await self.push_frame(n)
            return
        if direction != FrameDirection.DOWNSTREAM:
            await self.push_frame(frame, direction)
            return
        if isinstance(frame, (EndFrame, CancelFrame)):
            await self._stop()
            await self.push_frame(frame, direction)
        elif isinstance(frame, LLMFullResponseStartFrame):
            if self._open is None and not self._pass:
                if self.on:
                    self._open = Talk("engine")
                    self._line.put_nowait(self._open)
                else:
                    self._pass = True
            if self._pass:
                await self.push_frame(frame, direction)
        elif isinstance(frame, LLMFullResponseEndFrame):
            talk, self._open = self._open, None
            if talk is None:
                self._pass = False
                await self.push_frame(frame, direction)
            else:
                talk.close()
                await self._note(talk)
                if self._ahead is not None and not talk.lines:
                    await self.drop_peek()
                self._peek = Sentences()
        elif isinstance(frame, LLMTextFrame) and not self._pass:
            if self._open is None:
                return  # 끊긴 응답의 늦은 글
            item = (getattr(frame, "metadata", None) or {}).get(ITEM)
            if item and item not in self._open.items:
                self._open.items.append(item)
            self._open.feed(frame.text or "")
        else:
            await self.push_frame(frame, direction)

    async def cleanup(self):
        await self._stop()
        if self._warm is not None and not self._warm.done():
            await self.cancel_task(self._warm)
        await super().cleanup()

    async def _stop(self) -> None:
        await self.drop_peek()
        task, self._task = self._task, None
        if task is not None:
            await self.cancel_task(task)

    # ---- 말하기 --------------------------------------------------------------------
    async def _run(self) -> None:
        while True:
            talk = await self._line.get()
            self._live.append(talk)
            await self.push_frame(LLMFullResponseStartFrame())
            talk.started = True
            await self._note(talk)
            try:
                if self.on:
                    await self._speak(talk)
                else:
                    talk.failed = True
            except VoiceError as e:
                self._fail(talk, e)
            if talk.failed:
                await self._until_closed(talk)
            await self._note(talk)
            await self.push_frame(SpokenMark(talk=talk, index=-1, end=True))
            await self.push_frame(LLMFullResponseEndFrame())
            if talk.failed:
                talk.over.set()

    async def _until_closed(self, talk: Talk) -> None:
        while not talk.closed:
            if not await self._more(talk):
                talk.close()

    async def _more(self, talk: Talk) -> bool:
        talk.more.clear()
        if talk.closed:
            return True
        try:
            await asyncio.wait_for(talk.more.wait(), TEXT_WAIT)
            return True
        except asyncio.TimeoutError:
            return False

    async def _note(self, talk: Talk) -> None:
        """글이 다 왔고 응답 시작을 내보냈으면 답 글을 화면에 — 한 번만."""
        if talk.started and talk.closed and not talk.noted:
            talk.noted = True
            if talk.text.strip():
                await self.push_frame(AnswerFrame(talk=talk, text=talk.text.strip()))

    async def _speak(self, talk: Talk) -> None:
        i, opened = 0, False
        try:
            while True:
                while i >= len(talk.lines):
                    if talk.closed:
                        return
                    if not await self._more(talk):
                        talk.close()
                t0, n = time.monotonic(), 0
                async for pcm in self._held(talk.lines[i].spoken):
                    if not n:
                        if talk.t_first is None:
                            talk.t_first = time.monotonic()
                        if not opened:
                            opened = True
                            await self.push_frame(TTSStartedFrame())
                        await self.push_frame(SpokenMark(talk=talk, index=i))
                        begin = talk.lines[i - 1].end if i else 0
                        text = TTSTextFrame(talk.text[begin:talk.lines[i].end].strip() + " ", text_type=TextType.SENTENCE)
                        text.metadata[MARK] = True
                        await self.push_frame(text)
                    n += len(pcm)
                    talk.secs[i] = n / 2 / RATE
                    await self.push_frame(TTSAudioRawFrame(audio=pcm, sample_rate=RATE, num_channels=1))
                talk.synth += time.monotonic() - t0
                await self.push_frame(SpokenMark(talk=talk, index=i, end=True))
                i += 1
        finally:
            if opened and not asyncio.current_task().cancelling():  # 끊긴 말은 끼어들기가 대신 비운다
                await self.push_frame(TTSStoppedFrame())

    async def _held(self, text: str) -> AsyncIterator[bytes]:
        """맥이 바빠 소리가 말보다 느리게 만들어지면, 문장이 도중에 끊기지 않을 만큼 모은 뒤에 시작한다. 빠르면 오는 대로 낸다."""
        await self.warmed()  # 깨우는 동안은 기다린 시간으로 치지 않는다
        t0, kept, secs, total = time.monotonic(), [], 0.0, max(0.5, len(text) * SEC_PER_CHAR)
        async for pcm in self._sound(text):
            if kept is None:
                yield pcm
                continue
            kept.append(pcm)
            secs += len(pcm) / 2 / RATE
            if self._enough(secs, total, time.monotonic() - t0):
                for x in kept:
                    yield x
                kept = None
        for x in kept or ():
            yield x

    def _enough(self, secs: float, total: float, waited: float) -> bool:
        first, rate, limit = self.client.first, self.client.rate, self.client.first_wait
        if first < BUSY_FIRST and (rate is None or rate >= 1):
            return True
        if rate is None:
            return waited >= limit
        lack = total * 1.2 * (1 - rate) + 0.2 - secs  # 이만큼 더 모으면 끝까지 이어진다(길이 어림과 조각 사이 흔들림만큼 넉넉히)
        if lack <= 0:
            return True
        if rate < TOO_SLOW and waited + lack / rate > limit:
            raise VoiceError("slow", f"만드는 빠르기 {rate:.2f}배")  # 띄엄띄엄 들려주느니 까닭을 알리고 넘어간다(답의 둘째 문장부터면 나머지는 글로 남는다)
        return waited >= limit

    async def _sound(self, text: str) -> AsyncIterator[bytes]:
        ahead, self._ahead = self._ahead, None
        if ahead is not None and ahead[0] != text:
            await self.cancel_task(ahead[2])
            ahead = None
        if ahead is None:
            await self.warmed()
            async for pcm in self.client.say(text):
                yield pcm
            return
        try:
            while (x := await ahead[1].get()) is not None:
                if isinstance(x, VoiceError):
                    raise x
                yield x
        finally:
            if not ahead[2].done():
                await self.cancel_task(ahead[2])

    async def warmed(self) -> None:
        """깨우는 중이면 끝나기를 기다린다 — 첫 답이 「느림」으로 잘못 걸려 기존 목소리로 넘어가지 않게."""
        if self._warm is not None and not self._warm.done():
            await asyncio.wait({self._warm}, timeout=WARM_WAIT)

    async def _make_ahead(self, text: str, q: asyncio.Queue) -> None:
        try:
            await self.warmed()
            async for pcm in self.client.say(text):
                q.put_nowait(pcm)
            q.put_nowait(None)
        except VoiceError as e:
            q.put_nowait(e)

    def _fail(self, talk: Talk, e: VoiceError) -> None:
        logger.warning(f"이 맥 목소리 실패({e.kind}): {e}")
        self.on = False
        talk.failed = True
        self._on_fail(e.kind)

    # ---- 끼어들기 ------------------------------------------------------------------
    async def _interrupt(self) -> list[Frame]:
        """만들던 소리 · 남은 문장 · 기다리던 말을 버리고, 들은 데까지를 알린다."""
        await self._stop()
        now, notes = time.monotonic(), []
        while not self._line.empty():  # 시작도 안 한 말
            t = self._line.get_nowait()
            t.over.set()
            if t.kind == "engine":
                self._on_cut(t, "", False)
        for t in self._live:
            heard = t.heard_text(now) if not t.failed else t.text.strip()  # 실패한 말은 글로 남긴 것이 답이다
            shown = t.noted
            if not shown:
                t.noted = True
                if heard:
                    notes.append(AnswerFrame(talk=t, text=heard))
            if not (t.failed or (t.closed and t.lines and t.heard >= len(t.lines))):
                self._on_cut(t, heard, shown)
            t.over.set()
        self._live = []
        self._open = None
        self._pass = False
        self._task = self.create_task(self._run(), "speak")
        self.cut.set()
        return notes


__all__ = ["AnswerFrame", "ITEM", "LocalVoice", "MARK", "REASONS", "SpokenMark", "Talk", "VoiceClient", "VoiceError", "probe", "spoken"]
