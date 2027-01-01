"""다시 받아쓰기 — 실시간 받아쓰기가 사람 말을 빈칸으로 돌려준 차례를 한 번 더 받아쓴다.

2026-12-19 실측: 확인 답 「응」(말소리 약 0.3초)은 같은 소리인데도 실시간 받아쓰기(gpt-realtime-whisper)가 일곱 번 가운데
여섯 번 빈칸을 돌려줬다. 그래서 delegate 가 「확인 답을 못 들었어요」로 거절했다(엔진은 소리로 알아들음).
확인 판단은 여전히 **사람이 실제로 한 말의 받아쓰기**로 한다 — 엔진의 말은 믿지 않는다. 다만 빈칸이 온 그 말의 소리를
파일 받아쓰기(기본 `gpt-transcribe`)로 한 번 더 받아쓴다. 받아쓰기 힌트에는 용어 철자만 넣고 「응 · 네」 같은 대답 예시는
넣지 않는다(잡음을 대답으로 받아쓰게 몰지 않도록).
"""
from __future__ import annotations

import io
import wave


def pcm_to_wav(pcm: bytes, rate: int, channels: int = 1) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


class OpenAIRetranscriber:
    """OpenAI 파일 받아쓰기(`/v1/audio/transcriptions`). 키는 엔진을 만들 때 받은 환경 변수 값만 쓴다."""

    def __init__(self, api_key: str, model: str = "gpt-transcribe", language: str = "ko", terms: list[str] | None = None):
        self.api_key = api_key
        self.model = model
        self.language = language
        self.prompt = ("용어: " + ", ".join(terms)) if terms else None

    async def __call__(self, pcm: bytes, rate: int) -> str:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=self.api_key)
        kwargs = {"model": self.model, "file": ("reply.wav", pcm_to_wav(pcm, rate), "audio/wav"), "language": self.language}
        if self.prompt:
            kwargs["prompt"] = self.prompt
        res = await client.audio.transcriptions.create(**kwargs)
        return (getattr(res, "text", "") or "").strip()
