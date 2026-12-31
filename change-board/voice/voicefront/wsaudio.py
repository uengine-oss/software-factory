"""WebSocket 소리 전송 — WebRTC 직접 연결이 안 되는 망(휴대폰 데이터망 · 막힌 와이파이)에서 쓰는 대체 길(design.md 3장).

ngrok(HTTP) 터널은 WebRTC 미디어(UDP)를 나르지 못하지만 WebSocket 은 나른다. 외부 화면은 먼저 WebRTC(STUN)를 해 보고
정해진 시간(VOICE_REMOTE_WEBRTC_WAIT) 안에 붙지 않으면 같은 공개 주소의 /api/ws 로 소리를 보낸다.
- 서버: Pipecat FastAPIWebsocketTransport + ProtobufFrameSerializer(설치본 pipecat/transports/websocket/fastapi.py ·
  serializers/protobuf.py — RTVI 메시지도 같은 틀로 오간다). 세션은 WebRTC 와 같은 VoiceRuntime(한 번에 한 세션).
- 사람 가리기: 브라우저 WebSocket 은 머리글을 못 달아서 POST /api/ws-ticket(접속 키 머리글)로 한 번 쓰는 표(30초)를 받아
  주소 ?t= 에 붙인다. 표는 받은 서버(로컬 · 외부)에서만 쓰이고, Origin 이 그 주소와 같아야 한다.
- 소리 꼴: 사람 → 앞단 16kHz PCM16, 앞단 → 사람 24kHz PCM16(압축 없음 — 대략 위로 256kbps · 말할 때 아래로 384kbps).
"""
from __future__ import annotations

import asyncio
import contextlib

from fastapi import Request, WebSocket
from loguru import logger
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from . import tv as tv_mod
from .boardactions import is_local


class _WsTransport(FastAPIWebsocketTransport):
    """끊김 처리기(앞단이 세션을 닫음)를 뒤에서 돌린다 — 전송 정리가 처리기가 끝나길 기다리고 세션 닫기는 전송 정리를
    기다리므로, 처리기 안에서 기다리면 서로 기다리다 10초 시간 초과로 끝난다(시험에서 확인)."""

    _bg: set = set()

    def add_event_handler(self, event_name, handler):
        if event_name == "on_client_disconnected" and asyncio.iscoroutinefunction(handler):
            inner = handler

            async def handler(*args):
                task = asyncio.get_running_loop().create_task(inner(*args))
                self._bg.add(task)
                task.add_done_callback(self._bg.discard)

        super().add_event_handler(event_name, handler)


def origin_ok(ws: WebSocket) -> bool:
    origin = ws.headers.get("origin", "")
    host = ws.headers.get("host", "")
    return bool(host) and origin in (f"https://{host}", f"http://{host}")


def install(app, front) -> None:
    tunnel = front.tunnel

    @app.post("/api/ws-ticket")
    async def ws_ticket(request: Request):
        who = front.identify(request)
        return {"ticket": tunnel.issue_ticket(who, bool(request.scope.get("voice_remote")))}

    @app.websocket("/api/ws")
    async def ws_audio(websocket: WebSocket):
        remote = bool(websocket.scope.get("voice_remote"))
        who = tunnel.take_ticket(websocket.query_params.get("t", ""), remote)
        if who is None or not origin_ok(websocket):
            await websocket.close(code=4401)
            return
        screen = websocket.query_params.get("tv")  # 저널 TV 모드에서 묻는 연결 — 맞는 물음이 없으면 보통 대화로 열지 않는다
        tv = await tv_mod.claim(front, who, screen) if screen else None
        if screen and tv is None:
            await websocket.close(code=4409)
            return
        await websocket.accept()
        transport = _WsTransport(websocket, FastAPIWebsocketParams(
            audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False,
            serializer=ProtobufFrameSerializer(), allowed_origins=[]))
        await front.open_session(None, who, transport=transport, local=not remote and is_local(websocket), tv=tv)
        rt = front.runtime
        logger.info("WebSocket 소리 세션 시작({})", "외부" if remote else "로컬")
        task = getattr(rt, "_runner_task", None)
        if task is not None:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await asyncio.shield(task)
        with contextlib.suppress(Exception):
            await websocket.close()
