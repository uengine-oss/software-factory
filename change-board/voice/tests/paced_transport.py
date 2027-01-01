"""소리를 실제 시간대로 내보내는 시험용 전송 — Pipecat 의 진짜 출력 처리(차례 · 끼어들기 비우기 · 말 시작/끝 판정)를 그대로 지난다."""
import asyncio
import time

from pipecat.frames.frames import OutputAudioRawFrame, StartFrame
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import TransportParams


class _In(FrameProcessor):
    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        await self.push_frame(frame, direction)


class _Out(BaseOutputTransport):
    def __init__(self, speed: float):
        super().__init__(TransportParams(audio_out_enabled=True))
        self.speed, self._due = speed, 0.0
        self.sounds: list[tuple[float, int]] = []  # (때, 바이트)

    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)

    async def write_audio_frame(self, frame: OutputAudioRawFrame) -> bool:
        now = time.monotonic()
        self.sounds.append((now, len(frame.audio)))
        self._due = max(now, self._due) + len(frame.audio) / 2 / frame.sample_rate / self.speed
        await asyncio.sleep(max(0.0, self._due - now))
        return True


class PacedTransport:
    def __init__(self, speed: float = 1.0):
        self._in, self._out = _In(), _Out(speed)

    def input(self):
        return self._in

    def output(self):
        return self._out

    @property
    def sounds(self):
        return self._out.sounds
