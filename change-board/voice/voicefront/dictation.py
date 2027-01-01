"""음성 입력 모드(값싼 방식, 기본) — 로컬 받아쓰기 · 두 방식 전환 · 사람마다 기억.

두 방식
- dictation(음성 입력 · 기본): 브라우저(또는 Electron 앱)가 녹음해 WAV 로 올리면 이 맥의 로컬 모델(MLX — 이미 받아 둔 것만)이
  받아쓴다(0원). 받아쓴 글(확정) · 쓴 글은 **리얼타임 엔진을 거치지 않고** 원문 그대로 voice-inbox 에 한 줄 — 「음성 질문」(kind=question) 꼴에
  raw=true(raw_handoff). 질문인지 일 맡기기인지는 오케스트레이터가 판단하고 되읽기는 없다. 오케스트레이터의 답(say · say --md · --steps)은
  엔진 없는 세션(engines.RelayLLM)으로 화면에 글 · 본문 · 그림 · 자막으로만 온다(소리 없음).
- realtime(실시간 대화): 지금의 OpenAI Realtime 음성 대화 그대로.

사람마다 고른 방식은 `<VOICE_LOG_DIR>/modes.json`(0600, 접속 신원 → 방식)에 남는다. 세션을 열 때(app.Front.open_session) 그 방식으로
엔진을 만든다. 방식을 바꾸면 화면이 연결을 끊고 다시 붙는다(대화는 history.py 가 이어 줌).

받아쓰기 모델(VOICE_DICTATION_STT, 기본 whisper-turbo): HF 캐시에서만 읽는다(local_files_only — 새로 받지 않음). 모델 하나를 전용 스레드
하나에서 한 번에 하나씩 돌린다(MLX · 이 맥 GPU). 처음 쓰기 전에 화면이 음성 입력 모드로 열리면 미리 불러 둔다.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import re
import tempfile
import time
import uuid
import unicodedata
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException, Request
from loguru import logger

if TYPE_CHECKING:
    from fastapi import FastAPI

    from .config import Config

DICTATION = "dictation"
REALTIME = "realtime"
MODES = (DICTATION, REALTIME)
MODE_LABEL = {DICTATION: "음성 입력", REALTIME: "실시간 대화"}
# 글 출력 방식(음성 입력)을 열 수 있는 엔진 — gemini-live · gpt-live 는 비교용이라 실시간 대화만
TEXT_ENGINES = ("openai-realtime", "fake")

RATE = 16000
RAW_TAG = "[글 그대로]"  # 해석 없이 원문 그대로 넘긴 줄의 표시(감시가 줄 필드 raw 를 못 보여도 글로 알 수 있게 — DRAW_TAG 와 같은 방식)
MAX_RAW_CHARS = 4000
MAX_AUDIO_SECS = 60.0  # 한 번에 받는 말 길이 상한(눌러서 말하기 · 말 끝 감지 모두 화면이 30초에 끊음)
MAX_BODY_BYTES = int(MAX_AUDIO_SECS * 48000 * 2 * 2) + 4096  # 본문 상한(48kHz 2채널 60초) — 읽기 전에 Content-Length 로도 막음
QUIET_RMS = 0.004  # 이보다 작은 소리(거의 무음)는 받아쓰지 않는다 — Whisper 가 무음에서 지어내는 글(「시청해 주셔서 …」)을 막음

# 이 맥에 이미 받아 둔 로컬 받아쓰기 모델(12-17 조사 · 12-19 측정 — research/stt-local.md). 이름 → HF 저장소 · 언어 값
MODELS: dict[str, dict[str, str]] = {
    # MLX 판 저장소에는 낱말 표(토크나이저 · 특징 추출기)가 없다 — 같은 캐시의 OpenAI 판에서 빌린다(12-17 조사 stt_bench 와 같음)
    "whisper-turbo": {"repo": "mlx-community/whisper-large-v3-turbo", "language": "ko", "label": "Whisper large-v3-turbo",
                      "processor": "openai/whisper-large-v3-turbo"},
    "qwen3-asr": {"repo": "mlx-community/Qwen3-ASR-0.6B-8bit", "language": "ko", "label": "Qwen3-ASR 0.6B"},
    "nemotron": {"repo": "mlx-community/nemotron-3.5-asr-streaming-0.6b-8bit", "language": "ko-KR", "label": "Nemotron 3.5 ASR 0.6B"},
}
DEFAULT_STT = "whisper-turbo"

# ---- 방식 -------------------------------------------------------------------------
def modes_for(engine: str) -> tuple[str, ...]:
    return MODES if engine in TEXT_ENGINES else (DICTATION,) if engine == "none" else (REALTIME,)


def resolve_mode(cfg: "Config", mode: str | None) -> str:
    """세션을 열 방식 — 고른 것이 없거나 이 엔진이 못 여는 방식이면 기본(VOICE_DEFAULT_MODE) · 그것도 못 열면 실시간 대화."""
    if cfg.codex_only:
        return DICTATION
    allowed = modes_for(cfg.engine)
    for m in (mode, cfg.default_mode):
        if m in allowed:
            return m
    return REALTIME if REALTIME in allowed else DICTATION


BORROW_SECS = 60  # 잠깐 빌린 방식으로 연결을 여는 데 주는 시간(직접 붙기 → WebSocket 까지)


class ModePrefs:
    """사람(접속 신원)마다 고른 방식 — `<voice_dir>/modes.json`(0600). 신원 글자만 열쇠로 쓴다(접속 키는 남기지 않음).
    앞단을 여럿 띄워 같은 VOICE_LOG_DIR 를 써도 어긋나지 않게 읽을 때마다 파일에서 읽고, 쓸 때는 잠금(`modes.json.lock`) 안에서
    다시 읽어 그 사람 줄만 바꾼 뒤 임시 파일 → 바꿔 넣기로 쓴다(캐시하지 않음)."""

    def __init__(self, voice_dir: Path):
        self.path = Path(voice_dir) / "modes.json"
        self._borrowed: dict[str, tuple[str, float]] = {}

    # 잠깐 다른 방식으로(주간 보고를 보다가 묻는 말 — briefing.js) — 고른 방식은 그대로 두고, 곧 여는 연결 하나에만 쓴다
    def borrow(self, who: str, mode: str) -> None:
        self._borrowed[who] = (mode, time.monotonic() + BORROW_SECS)

    def give_back(self, who: str) -> None:
        self._borrowed.pop(who, None)

    def borrowed(self, who: str) -> str | None:
        mode, until = self._borrowed.get(who) or (None, 0.0)
        return mode if time.monotonic() < until else None

    def _read(self) -> dict[str, dict]:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, who: str) -> str | None:
        row = self._read().get(who) or {}
        m = row.get("mode") if isinstance(row, dict) else None
        return m if m in MODES else None

    def set(self, who: str, mode: str) -> None:
        if mode not in MODES:
            raise ValueError(f"모르는 방식: {mode}")
        import fcntl

        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path.with_name("modes.json.lock"), "a") as lk:
                fcntl.flock(lk, fcntl.LOCK_EX)
                data = self._read()
                data[who] = {"mode": mode, "at": int(time.time())}
                fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".modes-")
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                os.chmod(tmp, 0o600)
                os.replace(tmp, self.path)
        except OSError as e:
            logger.warning(f"방식 저장 실패: {e}")


# ---- 소리 ------------------------------------------------------------------------
class AudioError(ValueError):
    """받은 소리를 읽을 수 없음(꼴 · 길이)."""


def read_wav(data: bytes) -> tuple[Any, float]:
    """WAV(PCM16, 모노 · 여러 채널은 평균) → 16kHz float32 배열 · 초. 다른 표본률이면 선형 보간으로 바꾼다.
    길이 상한(60초)은 머리의 표본률 · 채널로 센다(48kHz 2채널도 60초까지)."""
    import numpy as np

    if len(data) > MAX_BODY_BYTES:
        raise AudioError(f"말이 너무 길어요({MAX_AUDIO_SECS:.0f}초까지)")
    try:
        with wave.open(io.BytesIO(data)) as w:
            if w.getsampwidth() != 2:
                raise AudioError("PCM16 WAV 만 받아요")
            ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
            if rate <= 0 or n / rate > MAX_AUDIO_SECS + 0.5:
                raise AudioError(f"말이 너무 길어요({MAX_AUDIO_SECS:.0f}초까지)")
            raw = w.readframes(n)
    except (wave.Error, EOFError) as e:
        raise AudioError(f"WAV 를 읽지 못했어요: {e}") from e
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        a = a[: len(a) - len(a) % ch].reshape(-1, ch).mean(axis=1)
    if rate != RATE and len(a):
        x = np.linspace(0.0, 1.0, num=len(a), endpoint=False)
        m = max(1, int(round(len(a) * RATE / rate)))
        a = np.interp(np.linspace(0.0, 1.0, num=m, endpoint=False), x, a).astype(np.float32)
    secs = len(a) / RATE
    if secs > MAX_AUDIO_SECS + 0.5:
        raise AudioError(f"말이 너무 길어요({MAX_AUDIO_SECS:.0f}초까지)")
    return a, secs


def rms(a) -> float:
    import numpy as np

    return float(np.sqrt(np.mean(np.square(a)))) if len(a) else 0.0


def norm_chars(s: str) -> str:
    """CER 을 셀 글자 — NFC · 글자와 숫자만(띄어쓰기 · 문장부호 뺌) · 소문자."""
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFC", s or "")).replace("_", "").lower()


def cer(ref: str, hyp: str) -> float:
    """글자 오류율 — 띄어쓰기 · 문장부호를 빼고 글자로(12-17 조사 stt_bench 와 같은 잣대). 숫자 표기가 다르면 오류로 센다.
    측정 틀(run_ab · stt_local)이 모두 이것을 쓴다(한 구현)."""
    r, h = norm_chars(ref), norm_chars(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return round(d[len(h)] / max(len(r), 1), 4)


# ---- 로컬 받아쓰기 모델 ---------------------------------------------------------------
class DictationUnavailable(RuntimeError):
    """로컬 받아쓰기를 쓸 수 없음(이 맥이 아님 · mlx-audio 없음 · 모델이 캐시에 없음)."""


class LocalTranscriber:
    """MLX 받아쓰기 모델 하나(동기 — 부르는 쪽이 한 스레드에서 차례로 부른다)."""

    def __init__(self, name: str = DEFAULT_STT):
        spec = MODELS.get(name)
        if spec is None:  # 이름 대신 HF 저장소를 줘도 된다(언어는 ko)
            spec = {"repo": name, "language": "ko", "label": name.rsplit("/", 1)[-1]}
        self.name = name
        self.repo = spec["repo"]
        self.language = spec["language"]
        self.label = spec["label"]
        self.processor = spec.get("processor")
        self.model = None
        self.load_secs: float | None = None

    def _path(self) -> str:
        try:
            import mlx_audio.stt  # noqa: F401  (Apple Silicon · voice/.venv 에만)
        except Exception as e:  # ImportError · 이 맥이 아님
            raise DictationUnavailable(f"로컬 받아쓰기(mlx-audio)를 이 기기에서 쓸 수 없어요: {type(e).__name__}") from e
        from huggingface_hub import snapshot_download

        try:
            path = snapshot_download(self.repo, local_files_only=True)
        except Exception as e:
            raise DictationUnavailable(f"받아쓰기 모델이 이 맥에 없어요. 터미널에서 python3 install/ai_cto.py stt 로 받아요({self.repo})") from e
        if self.processor:
            try:
                snapshot_download(self.processor, local_files_only=True)
            except Exception as e:
                raise DictationUnavailable(f"받아쓰기 낱말 표가 이 맥에 없어요. 터미널에서 python3 install/ai_cto.py stt 로 받아요({self.processor})") from e
        return path

    def available(self) -> bool:
        try:
            self._path()
            return True
        except DictationUnavailable:
            return False

    def why_unavailable(self) -> str:
        try:
            self._path()
            return ""
        except DictationUnavailable as e:
            return str(e)

    def load(self) -> None:
        if self.model is not None:
            return
        path = self._path()
        from mlx_audio.stt import load as stt_load

        import warnings

        t = time.perf_counter()
        with warnings.catch_warnings():  # MLX 판에 낱말 표가 없다는 경고 — 아래에서 OpenAI 판으로 채운다
            warnings.simplefilter("ignore", UserWarning)
            model = stt_load(path)
        if self.processor and getattr(model, "_processor", None) is None:
            from transformers import WhisperProcessor

            try:
                model._processor = WhisperProcessor.from_pretrained(self.processor, local_files_only=True)
            except Exception as e:
                raise DictationUnavailable(f"받아쓰기 낱말 표가 이 맥에 없어요({self.processor}) — 새로 받지 않습니다") from e
        self.model = model
        self.load_secs = round(time.perf_counter() - t, 2)
        logger.info(f"로컬 받아쓰기 모델을 불러옴: {self.repo} ({self.load_secs}s)")

    def unload(self) -> None:
        self.model = None
        try:
            import gc

            import mlx.core as mx

            gc.collect()
            mx.clear_cache()
        except Exception:
            pass

    def transcribe(self, audio, hotwords: list[str] | None = None) -> dict:
        """audio: WAV 바이트 또는 16kHz float32 배열 → {text, ms, audio_s, quiet}."""
        import mlx.core as mx

        if isinstance(audio, (bytes, bytearray)):
            a, secs = read_wav(bytes(audio))
        else:
            a, secs = audio, len(audio) / RATE
        if rms(a) < QUIET_RMS:
            return {"text": "", "ms": 0, "audio_s": round(secs, 2), "quiet": True}
        self.load()
        kw: dict[str, Any] = {"language": self.language}
        if hotwords and self.name != "nemotron":  # Nemotron 은 힌트 글을 받지 않는다
            kw["hotwords"] = hotwords
        if self.name == "whisper-turbo" or "whisper" in self.repo:
            kw.update({"verbose": None, "condition_on_previous_text": False})  # None = 진행 막대도 없이
        t = time.perf_counter()
        out = self.model.generate(mx.array(a), **kw)
        ms = round((time.perf_counter() - t) * 1000)
        text = getattr(out, "text", None)
        if text is None:
            text = str(out)
        return {"text": " ".join(str(text).split()), "ms": ms, "audio_s": round(secs, 2), "quiet": False}


class DictationService:
    """앞단 하나에 하나 — 모델 하나를 전용 스레드 하나에서 한 번에 하나씩(MLX 를 같은 스레드에서만 부름)."""

    def __init__(self, cfg: "Config"):
        self.cfg = cfg
        self.tr = LocalTranscriber(cfg.dictation_stt)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="dictation")
        self._warm: asyncio.Task | None = None
        self.count = 0
        self.last: dict | None = None
        self._why: str | None = None

    def status(self) -> dict:
        if self._why is None:
            self._why = self.tr.why_unavailable()
        return {"model": self.tr.label, "repo": self.tr.repo, "available": not self._why, "why": self._why or None,
                "loaded": self.tr.model is not None, "load_s": self.tr.load_secs, "count": self.count}

    def warm_soon(self) -> None:
        """화면이 음성 입력 모드로 열리면 미리 불러 둔다(처음 받아쓰기가 불러오기를 기다리지 않게). 한 번만."""
        if self.tr.model is not None or self._warm is not None or not self.status()["available"]:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._warm = loop.create_task(self._load())

    async def _load(self) -> None:
        try:
            await asyncio.get_running_loop().run_in_executor(self.pool, self.tr.load)
        except Exception as e:
            self._why = str(e)
            logger.warning(f"로컬 받아쓰기 모델을 불러오지 못함: {e}")

    async def transcribe(self, wav: bytes) -> dict:
        if not self.status()["available"]:
            raise DictationUnavailable(self._why or "로컬 받아쓰기를 쓸 수 없어요")
        a, _secs = read_wav(wav)  # 꼴 확인은 스레드 밖에서(오류를 곧바로 돌려줌)
        # 장부 용어를 받아쓰기 힌트로 주지 않는다 — 12-19 측정에서 영어 철자가 조금 나아진 대신 한국어 낱말까지 영어로 받아씀
        # (「마일스톤」→「milestone」, 「로그인 화면」→「로그인하면」 — research/stt-local.md)
        t = time.perf_counter()
        r = await asyncio.get_running_loop().run_in_executor(self.pool, self.tr.transcribe, a, None)
        r["wall_ms"] = round((time.perf_counter() - t) * 1000)  # 줄 서서 기다린 시간 + 불러오기 포함
        r["model"] = self.tr.label
        self.count += 1
        self.last = {k: r[k] for k in ("ms", "wall_ms", "audio_s", "quiet")}
        return r

    def close(self) -> None:
        self.pool.shutdown(wait=False, cancel_futures=True)


# ---- 경로(app.py 가 install 로 건다) ---------------------------------------------------------
def install(app: "FastAPI", front) -> None:
    """GET /api/mode · POST /api/mode {mode} · POST /api/dictation(WAV 본문) — 모두 접속 키(front.identify)."""

    @app.get("/api/mode")
    async def get_mode(request: Request):
        who = front.identify(request)
        mode = resolve_mode(front.cfg, front.modes.get(who))
        if mode == DICTATION and front.dictation is not None:
            front.dictation.warm_soon()
        return mode_view(front, who, mode)

    @app.post("/api/mode")
    async def set_mode(request: Request):
        who = front.identify(request)
        try:
            body = await request.json()
        except ValueError:
            body = {}
        body = body if isinstance(body, dict) else {}
        mode = str(body.get("mode") or "")
        if front.cfg.codex_only and mode != DICTATION:
            raise HTTPException(403, "이 맥에서는 Codex로만 전달합니다.")
        if mode not in modes_for(front.cfg.engine):
            raise HTTPException(400, f"이 엔진({front.cfg.engine})에서 쓸 수 없는 방식이에요: {mode or '(없음)'}")
        if body.get("once"):  # 이 연결 하나만(주간 보고를 보다가 묻는 말) — 고른 방식은 그대로
            front.modes.borrow(who, mode)
        else:
            front.modes.give_back(who)
            if not body.get("back"):  # back: 빌린 것을 돌려줌 — 고른 방식이 이미 이것이다
                front.modes.set(who, mode)
        if mode == DICTATION and front.dictation is not None:
            front.dictation.warm_soon()
        rt = front.runtime
        live = rt is not None and rt.alive and rt.who == who and getattr(rt, "mode", REALTIME) != mode
        if live:  # 세션은 방식마다 따로 — 옛 방식 세션은 서버가 닫는다(화면도 끊고 다시 붙음)
            await rt.stop()
            if front.runtime is rt:
                front.runtime = None
        return {**mode_view(front, who, mode), "reconnect": bool(live)}

    @app.post("/api/question/media")
    async def send_media(request: Request):
        from .question_media import receive
        who = front.identify(request)
        return await receive(request, front, who, raw_handoff, MAX_RAW_CHARS)

    @app.post("/api/dictation/send")
    async def send_raw(request: Request):
        """음성 입력 — 받아쓴 글(확정) · 쓴 글을 해석 없이 원문 그대로 작업 채팅(오케스트레이터)으로. 엔진을 부르지 않는다(비용 0)."""
        who = front.identify(request)
        if resolve_mode(front.cfg, front.modes.get(who)) != DICTATION:
            raise HTTPException(409, "실시간 대화에서는 쓰지 않아요 — 음성 입력 방식에서만 글을 바로 넘겨요")
        try:
            body = await request.json()
        except ValueError:
            body = {}
        body = body if isinstance(body, dict) else {}
        kw = front.tunnel.tools_kw(who)
        if kw and kw.get("allow_delegate") is False:  # 외부 접속에서 일 맡기기를 끈 설정 — 되읽기 없이 일까지 맡겨질 수 있는 길이라 같은 설정을 따른다
            raise HTTPException(403, "외부 접속에서는 일 맡기기를 꺼 두었어요. 이 맥에서 보내 주세요.")
        text = " ".join(str(body.get("text") or "").split())
        if not text:
            raise HTTPException(400, "넘길 글이 비었어요")
        if len(text) > MAX_RAW_CHARS:
            raise HTTPException(413, f"글이 너무 길어요({MAX_RAW_CHARS}자까지)")
        via = "voice" if body.get("via") == "voice" else "text"
        try:
            return await raw_handoff(front, who, text, str(body.get("heard") or ""), via, str(body.get("sid") or "")[:64], brief=body.get("brief"))
        except (OSError, ValueError) as e:
            raise HTTPException(500, "접수 파일에 쓰지 못했어요") from e

    @app.post("/api/dictation")
    async def dictate(request: Request):
        who = front.identify(request)
        if front.dictation is None:
            raise HTTPException(409, "이 앞단은 음성 입력 모드를 쓰지 않아요")
        try:
            if int(request.headers.get("content-length") or 0) > MAX_BODY_BYTES:
                raise HTTPException(413, f"말이 너무 길어요({MAX_AUDIO_SECS:.0f}초까지)")
        except ValueError:
            pass
        came = time.monotonic()
        data = await request.body()  # 소리 · 받아쓴 글은 남기지 않는다(비용 줄은 초 · 0원만). 판서 · 영상 검토 중일 때만 그 장면의 말소리로 이 맥에 남는다
        if not data:
            raise HTTPException(400, "소리가 없어요")
        try:
            r = await front.dictation.transcribe(data)
        except AudioError as e:
            raise HTTPException(400, str(e)) from e
        except DictationUnavailable as e:
            raise HTTPException(503, str(e)) from e
        if not r["quiet"]:
            from .review import desk_for

            a, secs = read_wav(data)
            desk_for(front.cfg).on_recording(a, came - secs, who)
        rt = front.runtime
        note = {"kind": "local-stt", "seconds": r["audio_s"], "model": front.dictation.tr.repo, "mode": DICTATION}
        if rt is not None and rt.alive and rt.who == who:
            rt.note_local_stt(note, r)
        else:
            from .usage import UsageMeter  # 세션이 없을 때도 오늘 · 이번 달 받아쓰기 횟수에 센다(0원)

            UsageMeter(front.cfg.voice_dir, front.cfg.openai_realtime_model, mode=DICTATION).add(note)
        return {"text": r["text"], "ms": r["ms"], "wall_ms": r["wall_ms"], "audio_s": r["audio_s"], "quiet": r["quiet"],
                "model": r["model"]}


async def raw_handoff(front, who: str, text: str, heard: str, via: str, sid: str, *, attachments=None, brief=None) -> dict:
    """원문 그대로 voice-inbox 에 한 줄 — 「음성 질문」(kind=question) 꼴에 raw=true. 질문인지 일 맡기기인지는 오케스트레이터가 판단한다(앞단은
    낱말로 가르지 않음). 되읽기 · 확인이 없다 — 쓴 글 · 확정한 받아쓰기가 곧 원문이다. 줄은 `text`(앞에 「[맥락 <key>] 」 · 「[글 그대로]」 표시),
    `heard`(받아쓴 원문 — 쓴 글이면 같은 글), `who`, `raw: true`, `via`(voice|text), `context`(고른 보드 카드 key, 그림을 크게 띄워 뒀으면 그 그림의 change, 화면에 표시했으면 그 change — 있을 때만), `review`(화면 · 영상에 표시한 장면). 엔진은 쓰지 않는다."""
    from .inbox import VoiceInbox
    from .review import desk_for
    from .said import pictures_of, subject

    rt = front.runtime
    live = rt is not None and rt.alive and rt.who == who and not rt.tv
    if live and hasattr(rt, "convctx"):
        ctx = rt.convctx.current
    else:  # 연결 전 — 대화 기록의 마지막 맥락(convctx 와 같은 길)
        items = [it for it in front.history.load(who) if it.get("type") == "context"]
        ctx = items[-1] if items and items[-1].get("key") else None
    key = str((ctx or {}).get("key") or "")
    shown = rt.screenctx.here() if live and hasattr(rt, "screenctx") else None  # 지금 화면에 떠 있는 것(12-27)
    pics = pictures_of([], shown)
    key = subject({"pictures": pics}, key)
    desk = desk_for(front.cfg)
    if not live:  # 연결이 없으면 rt.note_user 가 적지 못한다
        desk.note_user(text, via, who=who)
    marked = desk.pending(who)  # 방금 화면 · 영상에 표시한 것 — 원문과 함께 넘긴다
    att = desk.attachment(marked, who=who) if marked else None
    if att:
        key = att["change"] or key
        last = att["moments"][-1]
        last["heard"] = last["heard"] if text in last["heard"] else " / ".join(x for x in (last["heard"], text) if x)
    brief = dict(brief) if isinstance(brief, dict) else {}
    hush = brief.pop("veil", None) is True  # 고객 비공개 물음의 답으로 온 그림을 띄워 둔 채 한 말
    if brief:  # 보고를 보며 쓴 글 — 보낸 그때의 장면(연결이 없어도)
        from .screenctx import here_of, hushed_scene
        try:
            hush = await asyncio.to_thread(hushed_scene, brief) or hush
            shown = await asyncio.to_thread(here_of, brief) or shown
        except Exception:  # noqa: BLE001 — 자리를 못 읽어도 물은 글은 넘어간다
            logger.warning("보고의 자리를 읽지 못함 — 글만 넘김")
            hush = True  # 어느 장면인지 모르면 비공개로 친다
    from .site_mentions import candidates
    sites = await asyncio.to_thread(candidates, front.cfg, who, text)
    site_meta = {"siteCandidates": sites} if sites else {}
    if len(sites) == 1:
        site_meta["siteId"] = sites[0]["siteId"]
    line = (f"[맥락 {key}] " if key else "") + f"{RAW_TAG} {text}"
    # 같은 보내기(sid)를 다시 보내면 같은 줄 — sid 가 없으면 보낼 때마다 새 줄
    nonce = f"raw:{sid or uuid.uuid4().hex}"
    if attachments:
        nonce += "|" + "|".join(a["path"] for a in attachments)
    row, new = VoiceInbox(front.cfg.voice_inbox).append(
        who=who, text=line, heard=heard or text, nonce=nonce, kind="question",
        extra={"raw": True, "via": via, **site_meta, **({"attachments": attachments} if attachments else {}), **({"context": key} if key else {}), **({"screen": shown} if shown else {}), **({"pictures": pics} if pics else {}), **({"review": att} if att else {}), **({"hush": True} if hush else {})})
    if new:
        if attachments:
            text += f" · 첨부 {len(attachments)}개"
        if live:
            rt.explainer.cancel("interrupted")  # 설명 중에 사람이 글로 말함
            rt.note_user(text, via="voice" if via == "voice" else "text")
            rt.session.said.handed(row["id"])  # 이 말은 이미 원문으로 넘김
            rt.log.write("handoff", id=row["id"], via=via, chars=len(text), context=key or None)
        else:
            front.history.append(who, {"type": "user", "text": text, "via": "voice" if via == "voice" else "text"})
        front.history.append(who, {"type": "handoff", "id": row["id"], **({"media": True} if attachments else {})})
        if att:
            desk.attachment(marked, receipt=row["id"], who=who)  # 장면에 번호를 적고 화면의 판서를 걷는다
    return {"ok": True, "id": row["id"], "duplicate": not new, "context": key or None, "reviewed": marked, "siteCandidates": row.get("siteCandidates", [])}


def mode_view(front, who: str, mode: str) -> dict:
    cfg = front.cfg
    return {
        "mode": mode, "modes": [DICTATION] if cfg.codex_only else list(modes_for(cfg.engine)), "default": cfg.default_mode,
        "codexOnly": cfg.direct_inbox and mode == DICTATION,
        "labels": MODE_LABEL,
        "dictation": {"stt": front.dictation.status() if front.dictation is not None else None,
                      "engine": None,  # 음성 입력은 리얼타임 엔진을 쓰지 않는다 — 작업 채팅(오케스트레이터)으로 바로
                      "send_delay_ms": cfg.dictation_send_delay_ms},
        "realtime": {"engine_model": cfg.model_name, "voice": cfg.voice_name},
    }
