"""가상 직원 목소리로 한 문장 읽기 — 그 자리에서 목소리 서버(Qwen3-TTS, 이 맥 · 0원)에 시켜 WAV 로 받는다. AI CTO 앞단(voicefront/briefing.py)과 tools/briefing.py 가 함께 쓴다.

서버의 약속은 AI CTO 의 가상 직원 목소리와 같다(voice/bin/persona-voice): POST /say 글(UTF-8) → 24kHz s16le 모노를 조각 전송, GET /health.
주소는 앞단과 같은 VOICE_PERSONA_TTS_URL — 비어 있으면 읽지 않는다(준비하는 명령 tools/briefing.py 는 비어 있을 때 DEFAULT 를 쓴다). 이 맥의 주소만 부른다 — 보고의 글이 밖으로 나가지 않게.
같은 글은 한 번만 만든다: `<STATE_DIR>/briefing[/private]/voice/<글 지문>.wav`. KEEP 동안 듣지 않은 것은 지운다.
"""
import hashlib
import http.client
import os
import selectors
import socket
import threading
import time
import urllib.parse
import wave

from . import briefing as b

DEFAULT = "http://127.0.0.1:7862"
RATE = 24000
VOICE_V = 1
WAIT = 25                       # 첫 소리 · 다음 소리 조각을 기다리는 한도(초)
KEEP = 21 * 86400

_one = threading.Lock()         # 서버는 한 번에 한 문장 — 여기서도 차례로
_up = {"at": 0.0, "ok": False}


class NoVoice(Exception):
    pass


class Quit:
    """읽히던 것을 그만두게 하는 손잡이 — 부르면 연결을 끊는다. 서버는 듣는 쪽이 떠난 문장을 버리고 다음 부탁을 받는다."""
    sock, gone = None, False

    def __call__(self):
        self.gone = True
        try:
            if self.sock:
                self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def server():
    """(호스트, 포트) — 이 맥이 아니면 쓰지 않는다."""
    u = urllib.parse.urlsplit(os.environ.get("VOICE_PERSONA_TTS_URL") or "")
    if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost", "::1"):
        return None
    return u.hostname, u.port or 80


def alive(fresh=10.0):
    """목소리 서버가 떠 있는지(잠깐 기억해 둔다)."""
    now = time.monotonic()
    if now - _up["at"] < fresh and _up["at"]:
        return _up["ok"]
    ok, at = False, server()
    if at:
        c = http.client.HTTPConnection(*at, timeout=1.0)
        try:
            c.request("GET", "/health")
            ok = c.getresponse().status == 200
        except (OSError, http.client.HTTPException):
            pass
        finally:
            c.close()
    _up.update(at=now, ok=ok)
    return ok


def _wait(sock, quit):
    """첫 소리가 오거나 그만둘 때까지 기다린다. Windows 에서는 다른 스레드가 연결을 끊어도(shutdown) 기다리던 읽기가 깨지 않아, 짧게 나누어 기다리며 그만두었는지 본다."""
    end = time.monotonic() + WAIT
    with selectors.DefaultSelector() as s:
        s.register(sock, selectors.EVENT_READ)
        while not s.select(0.2):
            if quit and quit.gone:
                raise NoVoice("그만둠")
            if time.monotonic() > end:
                raise socket.timeout("첫 소리를 기다리다 그만둠")


def path_of(text, private=False):
    return os.path.join(b.root(private), "voice", hashlib.sha256(("%d|%s" % (VOICE_V, text)).encode()).hexdigest()[:20] + ".wav")


def speak(text, private=False, quit=None):
    """글 → WAV 자리. 이미 읽은 글이면 그대로 준다. 서버가 없거나 도중에 끊기면 NoVoice(반쪽 소리는 남기지 않는다).
    quit(Quit)을 부르면 만들던 것을 그만둔다."""
    p = path_of(text, private)
    if os.path.isfile(p):
        os.utime(p)
        return p
    at = server()
    if not at:
        raise NoVoice("목소리 서버 주소가 이 맥이 아님")
    with _one:
        if os.path.isfile(p):
            return p
        if quit and quit.gone:
            raise NoVoice("그만둠")
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        tmp = "%s.%d.part" % (p, os.getpid())
        c = http.client.HTTPConnection(*at, timeout=WAIT)
        try:
            c.request("POST", "/say", body=text.encode("utf-8"))
            if quit:
                quit.sock = c.sock
            _wait(c.sock, quit)
            r = c.getresponse()
            pcm = r.read() if r.status == 200 else b""
            if len(pcm) < RATE // 2:                    # 0.25초도 안 되면 소리가 아니다
                raise NoVoice("목소리 서버가 소리를 주지 않음(%d)" % r.status)
            with wave.open(tmp, "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
                w.writeframes(pcm[:len(pcm) // 2 * 2])
            os.replace(tmp, p)
        except (OSError, http.client.HTTPException) as e:
            _up["at"] = 0.0
            raise NoVoice("목소리 서버에 닿지 않음(%s)" % type(e).__name__)
        finally:
            c.close()
            if os.path.exists(tmp):
                os.unlink(tmp)
    return p


def prune(now):
    for prv in (False, True):
        d = os.path.join(b.root(prv), "voice")
        for n in os.listdir(d) if os.path.isdir(d) else []:
            p = os.path.join(d, n)
            if n.endswith((".wav", ".part")) and now - os.path.getmtime(p) > KEEP:
                os.unlink(p)
