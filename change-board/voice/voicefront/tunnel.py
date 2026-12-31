"""외부 접속(ngrok) — 단추 하나로 「AI CTO 와 대화하기」를 이 맥 밖에서 잠깐 쓰게 연다(V-1219-07).

구조(design.md 1장):
- 켜면 **외부 전용 작은 서버**(127.0.0.1 의 빈 포트, 같은 페이지 · 신호 앱을 RemoteGate 로 감쌈)를 띄우고
  ngrok 하위 프로세스가 그 포트만 공개 HTTPS 주소로 내보낸다. 이 맥의 7860(로컬 화면)과 say 큐(7861)는 내보내지 않는다.
- 켤 때마다 새 외부 접속 키(이전 외부 키는 그때 무효). 외부 서버는 외부 키만, 로컬 7860 은 로컬 키(VOICE_ACCESS_KEY)만 받는다.
- 공개 주소는 ngrok 의 JSON 기록(stdout)의 「started tunnel」 줄에서 얻는다(4040 로컬 API 는 다른 ngrok 이 쓰고 있을 수 있음).
  주소 · 키는 기록 · 파일에 남기지 않는다(pid 파일에는 pid · 포트만).
- 아무 일 없으면 N 분(VOICE_TUNNEL_IDLE_MINUTES, 기본 30) 뒤 저절로 닫는다. 외부 세션이 살아 있는 동안은 「일 있음」.
  닫을 때 외부 세션도 끊는다(WebRTC 소리는 터널을 거치지 않아 터널만 닫으면 이어질 수 있으므로).
- 정리는 이 앞단이 띄운 ngrok pid 만(pid 파일 · 명령줄의 포트까지 맞을 때만). 다른 세션의 ngrok · cloudflared 는 건드리지 않는다.
- 켜기는 이 맥(127.0.0.1)에서 바로 연 화면만(외부 서버 · 프록시 머리글이 있는 요청은 거절), 끄기는 어디서나(키가 맞으면).
"""
from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import uvicorn
from fastapi import HTTPException, Request
from loguru import logger

PERSON_GRADES = ("읽기", "접수")  # (CS) 이름 붙은 접속 키의 등급 — 읽기(질문 읽기) · 접수(읽기 + 사례 등록을 CS 큐로). 공장으로 가는 일은 어떤 등급에도 없다
REMOTE_WHO = "remote-key"  # 외부 접속 키로 들어온 사람(voice-inbox 「누가」) — 로컬 키는 access-key
OPEN_PATH = "/api/tunnel/open"
IDLE_EXEMPT = ("/api/tunnel",)  # 키가 맞아도 저절로 닫기의 「일」로 세지 않는 외부 요청(GET — 화면이 10초마다 부르는 상태 읽기)
LOOPBACK = ("127.0.0.1", "::1", "localhost")
# 이 머리글이 있으면 프록시(tailscale serve · ngrok 등)를 거친 요청 — 켜기를 받지 않는다
PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "forwarded", "x-real-ip", "tailscale-user-login")
DEFAULT_STUN = "stun:stun.l.google.com:19302"
URL_RE = re.compile(r"\b(?:https?|wss?|tcp)://[^\s\"']+")

# ngrok 오류 번호 → 사람 말(https://ngrok.com/docs/errors/)
NGROK_ERRORS = {
    "ERR_NGROK_108": "ngrok 계정이 동시에 켤 수 있는 수를 넘었어요 — 다른 ngrok 을 끄고 다시 열어 주세요.",
    "ERR_NGROK_4018": "ngrok 로그인(authtoken)이 없어요 — 터미널에서 `ngrok config add-authtoken …` 을 한 번 해 주세요.",
    "ERR_NGROK_105": "ngrok authtoken 이 맞지 않아요 — ngrok 설정을 확인해 주세요.",
    "ERR_NGROK_107": "ngrok authtoken 이 맞지 않아요 — ngrok 설정을 확인해 주세요.",
    "ERR_NGROK_334": "같은 ngrok 주소가 이미 다른 곳에서 열려 있어요.",
}


def person_who(name: str, grade: str) -> str:
    """이름 · 등급이 묶인 접속 키로 들어온 사람의 「누가」 — remote-key:<등급>:<이름>."""
    return f"{REMOTE_WHO}:{grade}:{name}"


def is_remote_who(who: str) -> bool:
    return who == REMOTE_WHO or str(who).startswith(REMOTE_WHO + ":")


def person_of(who: str) -> tuple[str, str] | None:
    """(이름, 등급) — 이름 붙은 키가 아니면 None."""
    parts = str(who).split(":", 2)
    if len(parts) == 3 and parts[0] == REMOTE_WHO and parts[1] in PERSON_GRADES and parts[2]:
        return parts[2], parts[1]
    return None


class TunnelError(RuntimeError):
    pass


def _truthy(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in ("0", "false", "no", "off", "아니오")


def _float_env(name: str, default: float) -> float:
    try:
        v = float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default
    return v if v > 0 else default


def mask_urls(text: str) -> str:
    """기록 · 화면 오류 글에서 주소를 가린다(공개 주소를 남기지 않음)."""
    return URL_RE.sub("<주소>", text or "")


@dataclass
class TunnelSettings:
    ngrok_bin: str = ""
    idle_secs: float = 30 * 60
    allow_delegate: bool = True  # 외부 세션의 등급 1(일 맡기기)
    stun_urls: list[str] = field(default_factory=lambda: [DEFAULT_STUN])
    webrtc_wait_secs: float = 8.0  # 외부 화면이 WebRTC 를 기다리다 WebSocket 소리로 넘어가는 때
    stun_gather_secs: float = 2.0  # 앞단(aiortc)이 STUN 답을 기다리는 한도(aioice 기본 5초 — design 3-3)
    start_timeout: float = 25.0  # ngrok 이 공개 주소를 줄 때까지
    ready_timeout: float = 15.0  # 공개 주소로 /api/health 가 닿을 때까지
    tick: float = 5.0  # 저절로 닫기 확인 간격
    remote_port: int = 0  # 외부 전용 서버 포트(0 = 빈 포트)

    @classmethod
    def from_env(cls) -> "TunnelSettings":
        stun_raw = os.environ.get("VOICE_STUN_URLS")
        stun = [DEFAULT_STUN] if stun_raw is None else [s.strip() for s in stun_raw.split(",") if s.strip()]
        try:
            remote_port = int(os.environ.get("VOICE_TUNNEL_PORT", "0") or 0)
        except ValueError:
            remote_port = 0
        return cls(
            ngrok_bin=os.environ.get("VOICE_NGROK_BIN", "").strip() or shutil.which("ngrok") or "/opt/homebrew/bin/ngrok",
            idle_secs=_float_env("VOICE_TUNNEL_IDLE_MINUTES", 30.0) * 60,
            allow_delegate=_truthy(os.environ.get("VOICE_REMOTE_ALLOW_DELEGATE"), True),
            stun_urls=stun,
            webrtc_wait_secs=_float_env("VOICE_REMOTE_WEBRTC_WAIT", 8.0),
            stun_gather_secs=_float_env("VOICE_STUN_GATHER_SECS", 2.0),
        )

    @property
    def ice_servers(self) -> list[dict]:
        """브라우저 RTCPeerConnection 꼴."""
        return [{"urls": u} for u in self.stun_urls]


def _ngrok_env() -> dict:
    """ngrok 하위 프로세스에는 앞단의 비밀값(엔진 키 · 접속 키)을 물려주지 않는다 — ngrok 은 자기 설정 파일을 스스로 읽는다."""
    keep = ("PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "SHELL")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update({k: v for k, v in os.environ.items() if k.startswith("NGROK_") or k.startswith("FAKE_NGROK_")})
    return env


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _command_of(pid: int) -> str:
    try:
        out = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip()


def cap_stun_wait(secs: float) -> bool:
    """aiortc 가 후보를 다 모은 뒤에야 답(answer)을 보내는데, aioice 는 STUN 답이 오지 않는 주소(가상 브리지 · VPN 등)를
    5초 기다린다 — 이 맥 실측: STUN 없이 0.0초 · 있으면 5.0초(주소 3개 중 1개만 답), 1.5초로 줄이면 1.5초에 같은 srflx 1개.
    외부 화면의 WebRTC 기다림(8초) 안에 넉넉히 들도록 그 한도만 줄인다(설치본 aioice 0.15 의 기본 인자 — 꼴이 다르면 손대지 않음)."""
    try:
        import inspect

        import aioice.ice as ice

        fn = ice.Connection.get_component_candidates
        params = list(inspect.signature(fn).parameters)
        if params[-1:] != ["timeout"] or not fn.__defaults__:
            return False
        fn.__defaults__ = fn.__defaults__[:-1] + (secs,)
        return True
    except Exception:  # noqa: BLE001 — 줄이지 못하면 기본(5초) 그대로
        return False


def qr_data_uri(text: str) -> str:
    import segno

    return segno.make(text, error="m").svg_data_uri(scale=6, border=2, dark="#1d1d1f", light="#ffffff")


class _Listener(uvicorn.Server):
    """외부 전용 작은 서버 — 신호(Ctrl-C)는 앞단 본 서버가 받는다. 이 서버는 신호 처리기를 바꾸지 않는다."""

    @contextlib.contextmanager
    def capture_signals(self):
        yield


class RemoteGate:
    """외부 전용 서버의 ASGI 감싸개 — 요청에 「외부」 표시(scope["voice_remote"])를 붙이고 켜기 경로를 막고 일 있음을 적는다."""

    def __init__(self, app, tunnel: "Tunnel"):
        self.app = app
        self.tunnel = tunnel

    async def __call__(self, scope, receive, send):
        kind = scope.get("type")
        if kind not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        if self.tunnel.state not in ("opening", "open"):
            return await _deny(scope, receive, send, 503, "외부 접속이 닫혀 있어요")
        if scope.get("path") == OPEN_PATH:
            return await _deny(scope, receive, send, 403, "외부 접속은 이 맥에서 연 화면에서만 열 수 있어요")
        # 「일 있음」은 여기서 적지 않는다 — 키를 확인한 요청(identify) · 표를 쓴 WebSocket(take_ticket) · 살아 있는 외부 세션만.
        # 공개 주소만 아는 스캐너 · 봇 · 키가 틀린 요청이 터널을 열어 두지 못하게(spec-check 12-19).
        scope = dict(scope)
        scope["voice_remote"] = True
        await self.app(scope, receive, send)


async def _deny(scope, receive, send, status: int, detail: str) -> None:
    if scope.get("type") == "websocket":
        await receive()  # websocket.connect
        await send({"type": "websocket.close", "code": 4000 + status})
        return
    body = json.dumps({"detail": detail}, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json; charset=utf-8"), (b"cache-control", b"no-store")]})
    await send({"type": "http.response.body", "body": body})


class Tunnel:
    """ngrok 하위 프로세스 · 외부 전용 서버 · 외부 접속 키 · 저절로 닫기. 앞단(Front) 하나에 하나."""

    def __init__(self, cfg, front=None, *, settings: TunnelSettings | None = None, clock: Callable[[], float] = time.monotonic):
        self.cfg = cfg
        self.front = front
        self.settings = settings or TunnelSettings.from_env()
        self.clock = clock
        self.app = None  # 페이지 · 신호 앱(install 때)
        self.state = "closed"  # closed · opening · open · closing
        self.url: str | None = None
        self.key: str | None = None
        self.person_keys: dict[str, tuple[str, str]] = {}  # (CS) 접속 키 → (이름, 등급) — 이 맥에서 묶고 서버가 신원으로 쓴다. 닫으면 모두 무효
        self.error: str | None = None
        self.closed_reason: str | None = None
        self.opened_at: float | None = None
        self.last_activity = 0.0
        self.remote_port: int | None = None
        self._proc: asyncio.subprocess.Process | None = None
        self._server: _Listener | None = None
        self._server_task: asyncio.Task | None = None
        self._reader_task: asyncio.Task | None = None
        self._idle_task: asyncio.Task | None = None
        self._lock: asyncio.Lock | None = None
        self._tickets: dict[str, tuple[str, bool, float]] = {}  # WebSocket 소리 표 → (누가, 외부?, 만든 때)
        self.webrtc_remote = None  # 외부 세션용 SmallWebRTC 요청 처리기(STUN) — 앞단이 처음 쓸 때 만든다

    # ---- 상태 ----------------------------------------------------------------
    @property
    def pid_file(self) -> Path:
        return Path(self.cfg.voice_dir) / f"tunnel-{self.cfg.port}.json"

    @property
    def ngrok_pid(self) -> int | None:
        return self._proc.pid if self._proc is not None else None

    def available(self) -> bool:
        b = self.settings.ngrok_bin
        return bool(b) and (os.path.isfile(b) and os.access(b, os.X_OK))

    def touch(self) -> None:
        self.last_activity = self.clock()

    def remaining(self) -> float:
        if self.state != "open":
            return 0.0
        return max(0.0, self.last_activity + self.settings.idle_secs - self.clock())

    def link(self) -> str | None:
        if self.state != "open" or not self.url or not self.key:
            return None
        return f"{self.url.rstrip('/')}/#k={self.key}"

    def issue_person_key(self, name: str, grade: str) -> str:
        """(CS) 이 맥에서 사람 이름 · 등급을 묶은 새 접속 키 하나(열 때마다 새로, 닫으면 무효). 이름 · 등급은 모델이나 사용자 글이 아니라 여기서만 정한다."""
        name = " ".join(str(name or "").split())[:40]
        if self.state != "open":
            raise TunnelError("외부 접속이 열려 있지 않아요")
        if grade not in PERSON_GRADES:
            raise TunnelError(f"등급은 {' · '.join(PERSON_GRADES)} 중 하나예요")
        if not name or ":" in name:
            raise TunnelError("이름이 필요해요(콜론 없이)")
        key = secrets.token_urlsafe(18)
        self.person_keys[key] = (name, grade)
        return key

    def person_link(self, key: str) -> str | None:
        if self.state != "open" or not self.url or key not in self.person_keys:
            return None
        return f"{self.url.rstrip('/')}/#k={key}"

    def status(self, *, local: bool) -> dict:
        d: dict[str, Any] = {
            "state": self.state,
            "remote": not local,
            "idle_minutes": round(self.settings.idle_secs / 60, 2),
            "remaining": int(self.remaining()) if self.state == "open" else None,
            "ice": self.settings.ice_servers,
            "webrtc_wait": self.settings.webrtc_wait_secs,
            "allow_delegate": self.settings.allow_delegate,
            "closed_reason": self.closed_reason,
            "error": self.error,
        }
        if local:
            d["can_open"] = self.available()
            if self.state == "open":
                d["url"] = self.url
                d["link"] = self.link()
                d["qr"] = qr_data_uri(self.link() or "")
        return d

    # ---- 사람 가리기 ------------------------------------------------------------
    def identify(self, request: Request) -> str:
        """외부 전용 서버로 온 요청 — 지금 외부 키만 받는다(로컬 키 · 이전 외부 키는 안 됨)."""
        key = request.headers.get("x-voice-key", "")
        who = REMOTE_WHO
        primary = self.state == "open" and bool(self.key) and hmac.compare_digest(key.encode(), self.key.encode())
        if not primary:
            hit = None
            if self.state == "open":
                for k, v in self.person_keys.items():       # 이름 붙은 키 — 모든 키를 같은 방식으로 견준다
                    if hmac.compare_digest(key.encode(), k.encode()):
                        hit = v
            if hit is None:
                raise HTTPException(401, "접속 키가 맞지 않습니다")
            who = person_who(hit[0], hit[1])
        # (board-embed) 늘 보이는 칸반이 저절로 다시 읽는 GET(1분마다 · 탭이 다시 보일 때 — 머리글 X-Voice-Auto: 1)도 「일」이 아니다
        # (weekly-briefing) 보고 화면이 20초마다 저절로 알리는 본 자리도 — 사람이 넘기거나 누른 때의 것은 머리글이 없어 센다
        auto = request.headers.get("x-voice-auto") == "1" and (request.method == "GET" or request.method == "POST" and request.url.path == "/api/briefing/seen")
        if not (request.method == "GET" and request.url.path in IDLE_EXEMPT) and not auto:
            self.touch()  # 키가 맞는 요청만 「일」 — 상태 읽기(열어 둔 탭이 10초마다)는 세지 않는다
        return who

    def webrtc_handler(self, request: Request, local_handler):
        """외부 세션의 WebRTC 는 STUN 으로 바깥 주소 후보까지 모으는 따로 된 처리기(로컬 세션은 그대로 — STUN 기다림 없음).
        offer · ICE(PATCH) 가 같은 서버로 오므로 pc_id 가 같은 처리기에 있다."""
        if not request.scope.get("voice_remote"):
            return local_handler
        if self.webrtc_remote is None:
            from pipecat.transports.smallwebrtc.request_handler import SmallWebRTCRequestHandler

            if self.settings.stun_urls:
                cap_stun_wait(self.settings.stun_gather_secs)
            self.webrtc_remote = SmallWebRTCRequestHandler(ice_servers=list(self.settings.stun_urls) or None)
        return self.webrtc_remote

    def tools_kw(self, who: str) -> dict | None:
        """외부 세션에서 일 맡기기(등급 1)를 끈 설정이면 그 세션의 도구에 알린다."""
        p = person_of(who)
        if p is not None:  # (CS) 이름 붙은 키 — 일 맡기기는 어떤 등급에도 없고, 이름 · 등급은 서버가 묶은 값 그대로 현장 도구에 간다(cs_write = 외부 쓰기 스위치 VOICE_REMOTE_ALLOW_DELEGATE — 꺼 두면 접수 등급도 사례를 남기지 못한다)
            return {"allow_delegate": False, "cs_name": p[0], "cs_grade": p[1], "cs_write": bool(self.settings.allow_delegate)}
        if who == REMOTE_WHO and not self.settings.allow_delegate:
            return {"allow_delegate": False}
        return None

    @staticmethod
    def from_this_mac(request: Request) -> bool:
        """이 맥의 브라우저가 7860 에 바로 연 요청인가(외부 전용 서버 · 프록시를 거치지 않음)."""
        if request.scope.get("voice_remote"):
            return False
        host = request.client.host if request.client else ""
        if host not in LOOPBACK:
            return False
        return not any(h in request.headers for h in PROXY_HEADERS)

    # WebSocket 소리 표 — 브라우저 WebSocket 은 머리글을 못 달아서, 키로 받은 한 번 쓰는 표(30초)를 주소에 붙인다
    def issue_ticket(self, who: str, remote: bool) -> str:
        now = self.clock()
        self._tickets = {t: v for t, v in self._tickets.items() if now - v[2] < 30}
        t = secrets.token_urlsafe(18)
        self._tickets[t] = (who, remote, now)
        return t

    def take_ticket(self, ticket: str, remote: bool) -> str | None:
        v = self._tickets.pop(ticket or "", None)
        if v is None or self.clock() - v[2] >= 30 or v[1] != remote:
            return None
        if remote and self.state != "open":
            return None
        if remote:
            self.touch()  # 표를 쓴 외부 WebSocket(키로 받은 표) — 일 있음
        return v[0]

    # ---- 켜기 · 끄기 ------------------------------------------------------------
    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def open(self) -> dict:
        if self.cfg.local_only:
            raise TunnelError("로컬 전용 모드에서는 외부 접속을 열 수 없습니다")
        async with self._get_lock():
            if self.state == "open":
                return self.status(local=True)
            if self.app is None:
                raise TunnelError("앞단 앱이 아직 준비되지 않았어요")
            self.state, self.error, self.closed_reason = "opening", None, None
            try:
                port = await self._start_listener()
                await self._spawn(port)
                url = await self._wait_url()
                await self._wait_ready(url)
            except TunnelError as e:
                await self._teardown()
                self.state, self.error = "closed", str(e)
                logger.warning("외부 접속을 열지 못함: {}", self.error)
                return self.status(local=True)
            except Exception as e:  # noqa: BLE001 — 하위 프로세스 · 서버가 남지 않게
                await self._teardown()
                self.state, self.error = "closed", f"외부 접속을 열지 못했어요({type(e).__name__})"
                logger.exception("외부 접속 열기 실패")
                return self.status(local=True)
            self.key = secrets.token_urlsafe(18)  # 켤 때마다 새 외부 키 — 이전 키는 여기서 무효
            self.url = url
            self.state = "open"
            self.opened_at = time.time()
            self._tickets = {t: v for t, v in self._tickets.items() if not v[1]}
            self.touch()
            self._write_pid()
            self._idle_task = asyncio.create_task(self._idle_loop())
            logger.info("외부 접속 열림(ngrok pid {} · 외부 서버 127.0.0.1:{} · {}분 동안 아무 일 없으면 닫음)",
                        self.ngrok_pid, self.remote_port, round(self.settings.idle_secs / 60, 1))
            return self.status(local=True)

    async def close(self, reason: str = "manual") -> dict:
        async with self._get_lock():
            if self.state == "closed":
                return self.status(local=True)
            self.state = "closing"
            self.key = None  # 외부 키 무효 — 닫는 사이에 온 요청도 거절
            self.person_keys = {}
            self._tickets = {t: v for t, v in self._tickets.items() if not v[1]}
            await self._stop_remote_session()
            await self._teardown()
            self.state, self.url, self.closed_reason = "closed", None, reason
            logger.info("외부 접속 닫음({})", reason)
            return self.status(local=True)

    async def _stop_remote_session(self) -> None:
        front = self.front
        rt = getattr(front, "runtime", None) if front is not None else None
        if rt is not None and is_remote_who(rt.who):
            try:
                await rt.stop()
            finally:
                if front.runtime is rt:
                    front.runtime = None

    def remote_busy(self) -> bool:
        rt = getattr(self.front, "runtime", None) if self.front is not None else None
        return bool(rt is not None and rt.alive and is_remote_who(rt.who))

    async def _idle_loop(self) -> None:
        try:
            while self.state == "open":
                await asyncio.sleep(self.settings.tick)
                if self.state != "open":
                    return
                if self.remote_busy():
                    self.touch()
                if self.remaining() <= 0:
                    asyncio.get_running_loop().create_task(self.close("idle"))
                    return
        except asyncio.CancelledError:
            pass

    # ---- 외부 전용 서버 ------------------------------------------------------------
    async def _start_listener(self) -> int:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", self.settings.remote_port or 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(RemoteGate(self.app, self), log_level="warning", lifespan="off", access_log=False)
        server = _Listener(config)
        self._server = server
        self._server_task = asyncio.create_task(server.serve(sockets=[sock]))
        for _ in range(200):
            if server.started:
                break
            if self._server_task.done():
                raise TunnelError("외부 전용 서버를 띄우지 못했어요")
            await asyncio.sleep(0.02)
        if not server.started:
            raise TunnelError("외부 전용 서버를 띄우지 못했어요")
        self.remote_port = port
        return port

    # ---- ngrok -------------------------------------------------------------------
    def ngrok_args(self, port: int) -> list[str]:
        """내보내는 것은 외부 전용 서버 포트 하나뿐(say 큐 · 로컬 화면 포트는 넣지 않는다)."""
        return [self.settings.ngrok_bin, "http", f"http://127.0.0.1:{port}",
                "--log", "stdout", "--log-format", "json", "--inspect=false"]

    async def _spawn(self, port: int) -> None:
        if not self.available():
            raise TunnelError("ngrok 이 설치돼 있지 않아요(VOICE_NGROK_BIN 또는 PATH 의 ngrok).")
        try:
            self._proc = await asyncio.create_subprocess_exec(
                *self.ngrok_args(port), stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT, env=_ngrok_env())
        except OSError as e:
            raise TunnelError(f"ngrok 을 띄우지 못했어요({type(e).__name__}).") from e

    async def _wait_url(self) -> str:
        proc = self._proc
        assert proc is not None and proc.stdout is not None
        errors: list[str] = []
        deadline = self.clock() + self.settings.start_timeout
        while True:
            left = deadline - self.clock()
            if left <= 0:
                raise TunnelError("ngrok 이 공개 주소를 주지 않았어요(시간 초과)." + _err_tail(errors))
            try:
                raw = await asyncio.wait_for(proc.stdout.readline(), timeout=left)
            except asyncio.TimeoutError:
                continue
            if not raw:
                await proc.wait()
                raise TunnelError(_friendly(errors) or f"ngrok 이 끝났어요(끝 코드 {proc.returncode})." + _err_tail(errors))
            try:
                row = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            err = str(row.get("err") or "")
            if err and err != "<nil>":
                errors.append(mask_urls(err))
            if row.get("lvl") in ("eror", "crit") and row.get("msg"):
                errors.append(mask_urls(str(row.get("msg"))))
            url = str(row.get("url") or "")
            if row.get("msg") == "started tunnel" and url.startswith(("https://", "http://")):
                self._reader_task = asyncio.create_task(self._drain())
                return url

    async def _drain(self) -> None:
        """ngrok 기록을 계속 읽어 버린다(관이 차서 멈추지 않게 — 주소가 든 줄을 어디에도 남기지 않는다). 끝나면 닫는다."""
        proc = self._proc
        try:
            while proc is not None and proc.stdout is not None:
                raw = await proc.stdout.readline()
                if not raw:
                    break
            if proc is not None:
                await proc.wait()
        except asyncio.CancelledError:
            return
        if self.state == "open" and self._proc is proc:
            logger.warning("ngrok 이 스스로 끝났어요(끝 코드 {}) — 외부 접속을 닫습니다", proc.returncode if proc else None)
            asyncio.get_running_loop().create_task(self.close("ngrok-exited"))

    async def _wait_ready(self, url: str) -> None:
        """공개 주소로 /api/health 가 닿는지 본다(ngrok 무료판 경고 화면은 머리글로 건너뜀).
        ngrok 공개 이름은 와일드카드 DNS 라 새 이름도 곧바로 풀린다(cloudflared Quick Tunnel 의 DNS 캐시 함정 없음)."""
        import httpx

        deadline = self.clock() + self.settings.ready_timeout
        last = ""
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
            while self.clock() < deadline:
                if self._proc is not None and self._proc.returncode is not None:
                    raise TunnelError(f"ngrok 이 끝났어요(끝 코드 {self._proc.returncode}).")
                try:
                    r = await client.get(url.rstrip("/") + "/api/health",
                                         headers={"ngrok-skip-browser-warning": "1", "user-agent": "voice-front-tunnel-check"})
                    if r.status_code == 200 and r.json().get("ok"):
                        return
                    last = f"HTTP {r.status_code}"
                except (httpx.HTTPError, ValueError) as e:
                    last = type(e).__name__
                await asyncio.sleep(0.5)
        raise TunnelError(f"공개 주소로 앞단에 닿지 않아요({last}).")

    async def _teardown(self) -> None:
        current = asyncio.current_task()
        proc, self._proc = self._proc, None
        if proc is not None and proc.returncode is None:
            try:
                proc.send_signal(signal.SIGTERM)
                await asyncio.wait_for(proc.wait(), timeout=4)
            except asyncio.TimeoutError:
                proc.kill()
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(proc.wait(), timeout=3)
            except ProcessLookupError:
                pass
        for name in ("_reader_task", "_idle_task"):
            task = getattr(self, name)
            setattr(self, name, None)
            if task is not None and task is not current and not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
        server, task = self._server, self._server_task
        self._server, self._server_task = None, None
        if server is not None:
            server.should_exit = True
            if task is not None:
                try:
                    await asyncio.wait_for(asyncio.shield(task), timeout=5)
                except asyncio.TimeoutError:
                    server.force_exit = True
                    with contextlib.suppress(Exception):
                        await asyncio.wait_for(task, timeout=3)
                except Exception:  # noqa: BLE001
                    pass
        self.remote_port = None
        with contextlib.suppress(OSError):
            self.pid_file.unlink()

    # ---- pid 파일 · 남은 ngrok 정리 -----------------------------------------------------
    def _write_pid(self) -> None:
        path = self.pid_file
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"front_pid": os.getpid(), "ngrok_pid": self.ngrok_pid, "remote_port": self.remote_port,
                "local_port": self.cfg.port, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)

    def reap_orphan(self) -> str | None:
        """앞단이 갑자기 죽어 남은 ngrok(이 앞단이 적어 둔 pid · 그 포트를 내보내는 ngrok 일 때만)을 끈다."""
        path = self.pid_file
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return None
        front_pid, ngrok_pid, port = data.get("front_pid"), data.get("ngrok_pid"), data.get("remote_port")
        if isinstance(front_pid, int) and front_pid != os.getpid() and _pid_alive(front_pid):
            return None  # 그 앞단이 아직 살아 있다 — 그 앞단 것
        outcome = "gone"
        if isinstance(ngrok_pid, int) and _pid_alive(ngrok_pid):
            cmd = _command_of(ngrok_pid)
            if "ngrok" in cmd and port and f"127.0.0.1:{port}" in cmd:
                with contextlib.suppress(OSError):
                    os.kill(ngrok_pid, signal.SIGTERM)
                outcome = "killed"
            else:
                outcome = "not-ours"  # pid 가 다른 프로세스로 다시 쓰였다 — 건드리지 않음
        with contextlib.suppress(OSError):
            path.unlink()
        logger.info("앞서 남은 외부 접속 기록 정리: {}", outcome)
        return outcome


def take_signals(servers: list) -> None:
    """앞단 본 서버들(페이지 · say)의 Ctrl-C · SIGTERM 을 한 곳에서 받는다.

    uvicorn 은 서버마다 신호 처리기를 바꿔 끼우고, 끝날 때 원래 처리기로 돌린 뒤 그 신호를 다시 올린다. 서버가 둘이면 마지막에
    다시 올린 SIGTERM 이 기본 처리(곧바로 끝남)를 만나 프로세스가 죽고 serve() 의 finally(외부 접속 닫기)가 돌지 않아
    ngrok 이 남았다(12-19 실측). 그래서 서버들의 신호 잡기를 끄고 여기서 모두 멈추게 한다 — 5초 안에 안 끝나면 강제로."""
    loop = asyncio.get_running_loop()

    def stop() -> None:
        first = not any(getattr(s, "should_exit", False) for s in servers)
        for s in servers:
            if s.should_exit:
                s.force_exit = True
            s.should_exit = True
        if first:
            loop.call_later(5.0, lambda: [setattr(s, "force_exit", True) for s in servers])

    for s in servers:
        s.capture_signals = contextlib.nullcontext
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop)


def _friendly(errors: list[str]) -> str:
    for e in errors:
        for code, text in NGROK_ERRORS.items():
            if code in e:
                return text + f" ({code})"
    return ""


def _err_tail(errors: list[str]) -> str:
    if not errors:
        return ""
    tail = errors[-1]
    return " " + (tail[:160] + "…" if len(tail) > 160 else tail)


def install(app, front) -> None:
    """페이지 · 신호 앱에 외부 접속 길을 건다(StaticFiles 를 붙이기 전에 불러야 한다)."""
    from . import wsaudio

    tunnel: Tunnel = front.tunnel
    tunnel.app = app

    def _local(request: Request) -> bool:
        return not request.scope.get("voice_remote")

    @app.get("/api/tunnel")
    async def tunnel_status(request: Request):
        front.identify(request)
        return tunnel.status(local=_local(request))

    @app.post(OPEN_PATH)
    async def tunnel_open(request: Request):
        front.identify(request)
        if not Tunnel.from_this_mac(request):
            raise HTTPException(403, "외부 접속은 이 맥에서 연 화면에서만 열 수 있어요")
        try:
            return await tunnel.open()
        except TunnelError as e:
            raise HTTPException(503, str(e)) from e

    @app.post("/api/tunnel/close")
    async def tunnel_close(request: Request):
        front.identify(request)
        if request.scope.get("voice_remote"):
            # 외부 화면이 누른 닫기 — 이 요청을 받은 외부 전용 서버를 닫으므로 답을 먼저 보내고 뒤에서 닫는다
            asyncio.get_running_loop().create_task(tunnel.close("remote"))
            return {**tunnel.status(local=False), "state": "closing"}
        return await tunnel.close("manual")

    @app.post("/api/tunnel/person-key")
    async def tunnel_person_key(request: Request):
        """(CS) 이 맥에서 이름 · 등급을 묶은 접속 키 하나를 새로 만든다(외부 · 프록시를 거친 요청은 403)."""
        front.identify(request)
        if not Tunnel.from_this_mac(request):
            raise HTTPException(403, "접속 키는 이 맥 화면에서만 만들 수 있어요")
        body = await request.json()
        try:
            key = tunnel.issue_person_key(str(body.get("name") or ""), str(body.get("grade") or ""))
        except TunnelError as e:
            raise HTTPException(400, str(e)) from e
        return {"key": key, "link": tunnel.person_link(key), "grade": body.get("grade")}

    wsaudio.install(app, front)
