"""음성 앞단 서버 — 한 프로세스에 둘.

1) 페이지 · 신호 서버 http://VOICE_HOST:VOICE_PORT(기본 127.0.0.1:7860) — tailscale serve 가 이 주소를 HTTPS 로 내보낸다.
   - GET  /                 PWA 음성 페이지(정적)
   - GET  /api/whoami       접속 키 · tailnet 신원 확인 → {who, engine, model, voice}
   - POST /api/offer        WebRTC 연결(SmallWebRTC) — 접속 키 필요
   - PATCH /api/offer       ICE 후보 — 접속 키 필요
   - GET  /api/health       살아 있는지만
   - GET  /api/history      이 사람의 앞 대화(다시 그릴 줄 — 화면 본문 · 그림 설명 · 접수 칩 …) · 보관 시간 — 접속 키 필요
   - DELETE /api/history    「대화 지우기」 — 기록을 지우고, 연결 중이면 엔진도 빈 문맥으로 — 접속 키 필요
   - GET /api/board/actions · POST /api/board/action   카드 결정 단추(Accept · 피드백 · 보류 · 버림 · 영상 만들기) — 수집기의 로컬 사건 파일에 덧붙임 · 외부 접속은 Accept · 버림 기본 거부(boardactions.py)
   - GET · POST /api/context   대화 맥락(화면 칸반에서 고른 change · 「해제」) — 접속 키 필요(convctx.py)
   - POST /api/screen   화면에 지금 떠 있는 것의 보고(무대 · 옆 보드) · POST /api/discussion/remove   논의 기록 지우기(이 맥에서만)
   - GET  /api/board · /api/board/doc   보드 보기 데이터(칸반 · 목록 · 자세히 · 처리 현황 · 요청) · 카드의 change 문서 — 읽기만 · 가림(boardview.py) — 접속 키 필요
   - GET  /api/briefing · /api/briefing/voice/… · POST /api/briefing/read · /api/briefing/seen · /api/briefing/say   주간 보고(briefing.py)
   - GET  /api/tunnel · POST /api/tunnel/open · /api/tunnel/close   외부 접속(ngrok — tunnel.py, 열기는 이 맥에서만)
   - POST /api/ws-ticket · WS /api/ws   WebSocket 소리(wsaudio.py — 외부 화면이 WebRTC 로 못 붙을 때)
   - GET · POST /api/mode · POST /api/dictation   음성 입력(로컬 받아쓰기 · 글로 답함) ↔ 실시간 대화 — 사람마다 기억(dictation.py)
   외부 접속이 열리면 같은 앱을 127.0.0.1 의 외부 전용 서버로도 내보낸다(그 서버로 온 요청은 외부 키만 — tunnel.RemoteGate).
   - POST /api/review/video · moment · ink · close, GET /api/review/file   영상 검토(판서 · 시점 · 장면 그림 — review.py) — 접속 키 필요
   - POST /api/picture   크게 띄운 그림의 보고(→ 엔진에 그림으로) · GET /api/picture/file   그림 보기의 원본(이 맥 화면만 — pictures.py)
2) say 서버 http://127.0.0.1:VOICE_SAY_PORT(기본 7861) — 이 맥 안에서만(bin/say 가 부름). tailscale serve 로 내보내지 않는다.
   - POST /say {text, ref?, urgent?, id?, at?} → {delivered: session|queued}
   - GET  /health

사람 가리기: 접속 키(VOICE_ACCESS_KEY, 화면은 주소의 #k=… 를 X-Voice-Key 머리글로 보냄) +
tailnet 신원(tailscale serve 가 붙이는 Tailscale-User-Login 머리글, VOICE_ALLOWED_LOGINS 가 있으면 그 목록만).
한 번에 한 세션 — 새 연결이 오면 앞 세션을 닫는다.
"""
from __future__ import annotations

import argparse
import asyncio
import hmac
import os
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from . import config as config_mod
from . import discussions
from .config import Config
from .dictation import DictationService, ModePrefs, modes_for, resolve_mode
from .dictation import DICTATION as MODE_DICTATION
from .dictation import REALTIME as MODE_REALTIME
from .dictation import install as install_dictation
from . import engine_end
from .engines import EngineConfigError, check_keys
from .front import VoiceRuntime
from .history import ConversationLog, ConversationStore, for_engine
from .inbox import VoiceInbox
from .prompts import spoken_of
from .review import install as install_review
from .sayq import FileSayQueue, make_item
from .local_only import LocalOnly
from .tunnel import Tunnel
from .tunnel import install as install_remote
from .tunnel import take_signals
from .boardview import check_say_steps
from .boardview import install as install_board
from .convctx import install as install_context
from .boardactions import install as install_board_actions
from .boardactions import is_local
from .discussions import install as install_discussions
from .screenctx import install as install_screen
from .pictures import install as install_pictures
from .dash import install as install_dash
from .briefing import install as install_briefing
from . import persona as persona_mod
from . import localvoice
from . import tv as tv_mod

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


class Front:
    """세션 하나와 say 큐를 쥔다."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.file_queue = FileSayQueue(cfg.say_queue)
        self.runtime: VoiceRuntime | None = None
        self.webrtc = SmallWebRTCRequestHandler()
        self._lock = asyncio.Lock()
        self.history = ConversationStore(cfg.voice_dir, cfg.history_hours)  # 대화 이어 붙이기(사람마다 한 파일)
        self.history.sweep()  # 보관 시간이 지난 기록(0 이면 모두)을 띄울 때 지운다
        discussions.sweep(cfg.voice_dir)  # 30일 지난 논의 파일
        self.tv = tv_mod.Tickets()
        self.tunnel = Tunnel(cfg, self)  # 외부 접속(ngrok) — tunnel.py
        # 방식(음성 입력 ↔ 실시간 대화) — 사람마다 기억, 음성 입력의 로컬 받아쓰기(dictation.py)
        self.modes = ModePrefs(cfg.voice_dir)
        self.persona = persona_mod.PersonaPrefs(cfg.voice_dir)  # 가상 직원 목소리 · 읽어 주기 — 사람마다 기억
        self.dictation = DictationService(cfg) if MODE_DICTATION in modes_for(getattr(cfg, "engine", "")) else None

    def identify(self, request: Request) -> str:
        if self.cfg.local_only:
            if not request.scope.get("voice_local_verified") or request.scope.get("voice_remote"):
                raise HTTPException(403, "로컬 전용")
            return "access-key"  # preserve this Mac's conversation and mode
        if request.scope.get("voice_remote"):  # 외부 전용 서버(ngrok)로 온 요청 — 지금 외부 키만
            return self.tunnel.identify(request)
        if not self.cfg.access_key:
            raise HTTPException(503, "VOICE_ACCESS_KEY 가 설정되지 않았습니다")
        key = request.headers.get("x-voice-key", "")
        if not hmac.compare_digest(key.encode(), self.cfg.access_key.encode()):
            raise HTTPException(401, "접속 키가 맞지 않습니다")
        login = request.headers.get("tailscale-user-login", "").strip().lower()
        if self.cfg.allowed_logins and login not in self.cfg.allowed_logins:
            raise HTTPException(403, "이 tailnet 계정은 허용 목록에 없습니다")
        return login or "access-key"

    def _tools_kw(self, who: str, local: bool = False) -> dict | None:
        kw = dict(self.tunnel.tools_kw(who) or {})
        kw["local"] = local  # 이 맥 화면의 접속인가 — 아키텍처 자료 · 논의 기록은 이 맥에서만
        if self.cfg.fake_tool_delay:  # 시험용 — 느린 장부 흉내(「찾는 중」 화면 시험)
            kw["read_delay_secs"] = self.cfg.fake_tool_delay
        return kw or None

    async def open_session(self, connection: SmallWebRTCConnection | None, who: str, transport=None, local: bool = False, mac: bool = False, tv: dict | None = None) -> None:
        """local: 이 맥 화면의 접속(읽기 자료). mac: 프록시도 거치지 않은 이 맥의 브라우저(가상 직원 목소리를 쓸 수 있음). tv: 저널 TV 모드에서 물은 것(tv.claim) — 쌓인 알림 · 앞 대화는 싣지 않고 다음 연결에 둔다."""
        async with self._lock:
            if self.runtime is not None:
                old, self.runtime = self.runtime, None
                await old.stop()
            borrowed = None if tv else self.modes.borrowed(who)
            mode = MODE_REALTIME if tv else borrowed or resolve_mode(self.cfg, self.modes.get(who))  # 고른 적 없으면 기본(음성 입력) · 주간 보고를 보다가 물으면 이 연결만 실시간 대화
            quiet = bool(borrowed) and mode != MODE_DICTATION  # 물음을 가지고 여는 연결 — 인사도, 쌓인 알림을 전하는 첫마디도 없이 그 물음에 답한다
            hushed = VoiceInbox(self.cfg.voice_inbox).is_hushed
            engine = mode != MODE_DICTATION
            pending = [] if tv or quiet else [x for x in self.file_queue.peek() if not (engine and hushed(x.get("ref", "")))]  # 쌓인 알림은 두었다가 다음 연결에서
            transport = transport or SmallWebRTCTransport(  # WebSocket 소리(wsaudio.py)면 그 전송을 받는다
                connection, TransportParams(audio_in_enabled=True, audio_out_enabled=True))
            # 앞 연결의 대화(보관 시간 안) — 새 엔진 세션 지시문에 요약으로 붙인다(화면은 페이지가 GET /api/history 로 다시 그림)
            self.history.sweep()
            discussions.sweep(self.cfg.voice_dir)
            items = [] if tv else self.history.load(who)
            resume, hidden = for_engine(items, hushed)
            # 가상 직원 목소리 — 이 맥 화면이 골랐고 목소리 서버가 살아 있을 때만. 외부 접속은 골라 두었어도 기존 목소리
            wants = mac and bool(self.cfg.persona_tts_url) and persona_mod.wants_voice(self.persona.get(who), mode) \
                and (mode == MODE_DICTATION or self.cfg.engine in ("openai-realtime", "fake"))
            down = await localvoice.probe(self.cfg.persona_tts_url) if wants else ""
            rt = VoiceRuntime(self.cfg, who, transport=transport, pending=pending,
                              on_say_failed=self.file_queue.push, tools_kw=self._tools_kw(who, local),
                              history=ConversationLog(self.history if self.history.on and not tv else None, who), resume=resume if engine else items,
                              mode=mode, local_voice=wants and not down, quiet=quiet, tv=tv)
            for it in hidden:
                rt.screenctx.veil(it)
            spoken = {p.get("id") for p in pending}

            async def _ready():
                if down:  # 고른 목소리로 열지 못함 — 까닭과 앞으로의 소리 · 비용
                    rt.log.write("voice-fallback", reason=down, at_open=True)
                    await rt.emit({"type": "voice-fallback", "reason": down, "why": localvoice.REASONS.get(down, ""), "at_open": True,
                                   "next": "text" if rt.relay else "builtin"})
                if tv:
                    await rt.emit({"type": "tv-on"})  # 화면은 이것을 받은 뒤의 말만 답으로 본다
                    rt.note_user(tv["question"], via="text")
                    rt.tv_watch = asyncio.create_task(tv_mod.watch(rt))
                    await rt.kickoff()
                    return
                # 화면이 준비되면: 첫마디로 넣은 것은 큐에서 지우고, 그 사이 새로 쌓인 것은 대화로 보낸다.
                for item in pending:
                    rt.tools.note_urls({"text": item.get("text"), "md": item.get("md")}, "say")
                    if item.get("md"):
                        rt.remember_diagram(item["md"], "")
                    await rt.emit({"type": "notice", "text": spoken_of(item), "ref": item.get("ref", ""), "md": item.get("md") or None,
                                   "urgent": bool(item.get("urgent")), "opening": True})
                    if item.get("board"):  # say --board — 쌓인 알림의 보드도 무대에
                        await rt.boards.offer(item["board"], ref=item.get("ref", ""))
                await rt.kickoff()
                # 쌓인 알림에 그림 설명 단계가 있으면 첫마디 뒤에 마지막 것 하나만 설명한다
                explain = [it for it in pending if it.get("steps")]
                if explain:
                    if explain[-1].get("md"):
                        rt.remember_diagram(explain[-1]["md"], "")
                    if explain[-1].get("board"):
                        await rt.boards.offer(explain[-1]["board"], emit=False, ref=explain[-1].get("ref", ""))
                    rt.start_explain(explain[-1]["steps"], source="say", ref=explain[-1].get("ref", ""), after_lead=True, opening=True)
                for item in [] if quiet else self.file_queue.drain(how="opening"):
                    if item.get("id") not in spoken:
                        await rt.dispatcher.submit(item)

            rt.on_ready = _ready

            @transport.event_handler("on_client_disconnected")
            async def _disconnected(_t, _client):
                await rt.stop()
                if self.runtime is rt:
                    self.runtime = None

            self.runtime = rt
            rt.start()

    async def say(self, item: dict) -> str:
        rt = self.runtime
        if rt is not None and rt.alive and not rt.tv:  # 방송 화면에서 알림을 읽지 않는다 — 다음 연결에
            await rt.dispatcher.submit(item)
            return "session"
        self.file_queue.push(item)
        return "queued"


def create_app(front: Front) -> FastAPI:
    app = FastAPI(title="공장 음성 앞단", docs_url=None, redoc_url=None, openapi_url=None)
    if front.cfg.local_only:
        app.add_middleware(LocalOnly, port=front.cfg.port)

    @app.get("/api/health")
    async def health():
        return {"ok": True}

    @app.get("/api/whoami")
    async def whoami(request: Request):
        who = front.identify(request)
        cfg, rt = front.cfg, front.runtime
        live = rt if rt is not None and rt.alive and rt.who == who and not rt.relay else None  # 이어진 대화가 있으면 그 대화의 실제 모델 · 목소리
        return {"who": who, "localOnly": cfg.local_only, "codexOnly": cfg.codex_only, "directInbox": cfg.direct_inbox, "queued": bool(front.file_queue.peek()), "reviewDrive": cfg.review_drive, "engine": cfg.engine, "model": live.model_name if live else cfg.model_name, "voice": "가상 직원(이 맥)" if live and live.voice_on else cfg.voice_name,
                "session": bool(front.runtime and front.runtime.alive),
                # 얼굴 · 목소리 고르기가 있는 화면인가(이 맥만) — 외부 화면에는 칸 자체를 주지 않는다
                **({"persona": True} if (cfg.avatar_dir or cfg.persona_tts_url) and front.tunnel.from_this_mac(request) else {})}

    @app.get("/api/history")
    async def history(request: Request):
        who = front.identify(request)
        items = front.history.load(who)
        gone = {id(x) for x in for_engine(items, VoiceInbox(front.cfg.voice_inbox).is_hushed)[1]}
        return {"items": [{**x, "hush": True} if id(x) in gone else x for x in items], "hours": front.cfg.history_hours}

    @app.delete("/api/history")
    async def clear_history(request: Request):
        who = front.identify(request)
        cleared = front.history.clear(who)
        rt = front.runtime
        if rt is not None and rt.alive and rt.who == who:
            await rt.reset_conversation()
            await asyncio.sleep(0)
            front.history.clear(who)  # 읽던 말을 멈추면서 적힌 줄(들려준 데까지의 글)도 남기지 않는다
        return {"ok": True, "cleared": cleared}

    install_board(app, front)  # 보드 보기 읽기 API(등급 0 — boardview.py)
    install_context(app, front)  # 대화 맥락 보기 · 바꾸기(convctx.py)
    install_screen(app, front)  # 화면의 보고 — 지금 떠 있는 것(screenctx.py)
    install_pictures(app, front)  # 띄운 그림의 보고 · 그림 보기의 원본(pictures.py)
    install_discussions(app, front)  # 논의 기록 지우기(이 맥만 — discussions.py)
    install_board_actions(app, front)  # 보드 카드 결정 단추 — 로컬 사건 길(boardactions.py)
    tv_mod.install(app, front)  # 저널 TV 모드에서 묻기(tv.py)
    install_dash(app, front)  # 대시보드 화면 그대로(/dash/) · 그 자료(dash.py) — StaticFiles 앞에
    install_briefing(app, front)  # 주간 보고 — 한 벌 · 조각 파일 · 본 자리 · 보며 하는 말(briefing.py)

    @app.post("/api/offer")
    async def offer(request: Request, background_tasks: BackgroundTasks):
        who = front.identify(request)
        body = await request.json()
        screen = request.query_params.get("tv")  # 저널 TV 모드에서 묻는 연결
        tv = await tv_mod.claim(front, who, screen) if screen else None
        if screen and tv is None:
            raise HTTPException(409, "지금은 이 질문에 답할 수 없어요.")
        req = SmallWebRTCRequest.from_dict(body)

        async def on_conn(connection: SmallWebRTCConnection):
            await front.open_session(connection, who, local=is_local(request), mac=front.tunnel.from_this_mac(request), tv=tv)

        handler = front.tunnel.webrtc_handler(request, front.webrtc)  # 외부 세션은 STUN 처리기
        return await handler.handle_web_request(request=req, webrtc_connection_callback=on_conn)

    @app.patch("/api/offer")
    async def ice(request: Request):
        front.identify(request)
        body = await request.json()
        await front.tunnel.webrtc_handler(request, front.webrtc).handle_patch_request(SmallWebRTCPatchRequest(
            pc_id=body["pc_id"],
            candidates=[_candidate(c) for c in body.get("candidates") or []],
        ))
        return {"status": "success"}

    @app.get("/")
    async def index():
        return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    install_remote(app, front)  # 외부 접속 열기 · 닫기 · WebSocket 소리(tunnel.py · wsaudio.py) — StaticFiles 앞에
    install_review(app, front)  # 영상 검토 — 장면 · 판서 · 닫기 · 장면 그림(review.py) — StaticFiles 앞에
    install_dictation(app, front)  # 방식 고르기 · 로컬 받아쓰기(dictation.py) — StaticFiles 앞에
    persona_mod.install(app, front)  # 가상 직원 얼굴 · 목소리(이 맥 화면만 — persona.py) — StaticFiles 앞에
    app.mount("/", StaticFiles(directory=WEB_DIR), name="web")
    return app


def _candidate(c: dict):
    from pipecat.transports.smallwebrtc.request_handler import IceCandidate

    return IceCandidate(candidate=c.get("candidate", ""), sdp_mid=c.get("sdp_mid") or c.get("sdpMid") or "",
                        sdp_mline_index=int(c.get("sdp_mline_index", c.get("sdpMLineIndex", 0)) or 0))


def create_say_app(front: Front) -> FastAPI:
    app = FastAPI(title="say 큐", docs_url=None, redoc_url=None, openapi_url=None)
    if front.cfg.local_only:
        app.add_middleware(LocalOnly, port=front.cfg.say_port)

    @app.post("/say")
    async def say(request: Request):
        if request.client and request.client.host not in ("127.0.0.1", "::1", "localhost"):
            raise HTTPException(403, "say 는 이 맥 안에서만")
        body = await request.json()
        try:
            notes: list = []
            item = make_item(body.get("text", ""), body.get("ref", ""), bool(body.get("urgent")), md=body.get("md"), basis=body.get("basis") if isinstance(body.get("basis"), list) else None,
                             steps=body.get("steps"), notes=notes, board=body.get("board"))
            if item.get("board"):  # 보드 요소 id 를 지금 장부로 확인(없는 id 는 뺌 — 세션에 보낼 때 한 번 더)
                from .board import Board

                notes += check_say_steps(Board(front.cfg.state_dir, repos_file=front.cfg.repos_file), item)
                if body.get("steps") and not item.get("steps"):
                    raise ValueError("설명 단계가 비었습니다: " + "; ".join(notes))
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        if body.get("id"):
            item["id"] = str(body["id"])[:20]
        how = await front.say(item)
        out = {"delivered": how, "id": item["id"]}
        if notes:
            out["notes"] = notes
        return out

    @app.get("/health")
    async def health():
        return {"ok": True, "engine": front.cfg.engine, "session": bool(front.runtime and front.runtime.alive),
                "queued": len(front.file_queue.peek())}

    return app


async def serve(cfg: Config) -> None:
    if cfg.local_only and (cfg.host != "127.0.0.1" or cfg.allowed_logins):
        raise SystemExit("로컬 전용은 127.0.0.1에서만 사용하며 프록시 로그인을 허용하지 않습니다")
    if not cfg.local_only and not cfg.access_key:
        raise SystemExit("VOICE_ACCESS_KEY 가 없습니다 — 예: export VOICE_ACCESS_KEY=$(openssl rand -hex 16)")
    if cfg.allowed_logins and cfg.host not in ("127.0.0.1", "localhost", "::1"):
        logger.warning("VOICE_ALLOWED_LOGINS 는 tailscale serve 뒤(127.0.0.1)에서만 믿을 수 있습니다 — VOICE_HOST 를 127.0.0.1 로 두세요")
    try:
        if cfg.codex_only:
            if not cfg.local_only or MODE_DICTATION not in modes_for(cfg.engine):
                raise SystemExit("Codex 직접 전달은 이 맥의 음성 입력 모드에서만 가능합니다")
        else:
            check_keys(cfg)
    except EngineConfigError as e:
        raise SystemExit(str(e))
    cfg.voice_dir.mkdir(parents=True, exist_ok=True)
    front = Front(cfg)
    page = uvicorn.Server(uvicorn.Config(create_app(front), host=cfg.host, proxy_headers=not cfg.local_only, port=cfg.port, log_level="warning"))
    say = uvicorn.Server(uvicorn.Config(create_say_app(front), host="127.0.0.1", proxy_headers=False, port=cfg.say_port, log_level="warning"))
    print(f"음성 앞단: http://{cfg.host}:{cfg.port}/  (엔진 {cfg.engine} · {cfg.model_name} · 목소리 {cfg.voice_name})", flush=True)
    print(f"say 큐:   http://127.0.0.1:{cfg.say_port}/say  (쌓인 것 {len(front.file_queue.peek())}건)", flush=True)
    front.tunnel.reap_orphan()  # 앞서 갑자기 끝난 이 앞단이 남긴 ngrok 만
    take_signals([page, say])  # Ctrl-C · SIGTERM 에도 아래 finally 가 돌게(외부 접속 닫기)
    try:
        await asyncio.gather(page.serve(), say.serve())
    finally:
        await front.tunnel.close("shutdown")  # 앞단을 끄면 외부 접속도 닫는다
        if front.dictation is not None:
            front.dictation.close()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="공장 음성 앞단(Pipecat)")
    p.add_argument("--engine", choices=config_mod.ENGINES, help="VOICE_ENGINE 대신")
    a = p.parse_args(argv)
    logger.remove()
    logger.add(sys.stderr, level=os.environ.get("VOICE_LOG_LEVEL", "INFO"), filter=engine_end.QuietLog(time.monotonic))
    from . import wsenv

    wsenv.apply(secrets=True)  # 작업 공간 .env 의 VOICE_* · 엔진 키(이 프로세스에만)
    cfg = config_mod.load(a.engine)
    asyncio.run(serve(cfg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
