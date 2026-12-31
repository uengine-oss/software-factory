"""설정 — 모두 환경 변수에서 읽는다(작업 공간 .env 의 줄은 띄울 때 wsenv.py 가 환경 변수로 올린다).

키(GEMINI_API_KEY · OPENAI_API_KEY)는 여기서 읽지 않고, 엔진을 만들 때 그 엔진의 키 하나만
os.environ 에서 꺼낸다(engines.py). 그래서 설정 객체를 찍어도 키가 나오지 않는다.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_REPOS_FILE = Path(__file__).resolve().parents[2] / "collector" / "repos.json"
ENGINES = ("openai-realtime", "gemini-live", "gpt-live", "fake", "none")  # none: 음성 엔진 없이 음성 입력 · 글 · 판서만(키 필요 없음)
DEFAULT_ENGINE = "openai-realtime"
# 2027-01-20 종료 예정이라 쓰지 않는 Realtime 모델(조사 commercial.md 4-1)
RETIRED_REALTIME_MODELS = ("gpt-realtime", "gpt-realtime-mini")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _workspace_state() -> str:
    from . import collector_path  # noqa: F401
    from changeboard import config as cb_config

    return cb_config.STATE_DIR


def _int(name: str, default: int) -> int:
    raw = _env(name)
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


def _path(name: str) -> Path | None:
    raw = _env(name)
    return Path(raw).expanduser() if raw else None


def _hours(name: str, default: float) -> float:
    """0 이상 시간(0 은 끔). 꼴이 틀리거나 음수면 기본값."""
    try:
        v = float(_env(name) or default)
    except ValueError:
        return default
    return v if v >= 0 else default


def _float(name: str, default: float) -> float:
    try:
        v = float(_env(name) or default)
    except ValueError:
        return default
    return v if v > 0 else default


@dataclass
class Config:
    state_dir: Path
    voice_dir: Path
    engine: str = DEFAULT_ENGINE
    host: str = "127.0.0.1"
    port: int = 7860
    say_port: int = 7861
    access_key: str = ""
    local_only: bool = False
    codex_only: bool = False
    codex_direct: bool = False

    @property
    def direct_inbox(self) -> bool:
        return self.local_only and (self.codex_only or self.codex_direct)

    allowed_logins: list[str] = field(default_factory=list)
    openai_realtime_model: str = "gpt-realtime-2.1"
    openai_realtime_voice: str = "marin"
    openai_realtime_url: str = ""  # 시험용 — 이 맥의 가짜 서버(ws://127.0.0.1:…)만. 비우면 OpenAI
    openai_vad_eagerness: str = "auto"
    openai_transcribe_model: str = "gpt-realtime-whisper"
    openai_retranscribe_model: str = "gpt-transcribe"  # 빈칸 받아쓰기를 다시 받아쓰는 모델("" 이면 끔)
    renew_secs: int = 3300
    gemini_model: str = "models/gemini-live-1"
    gemini_voice: str = "Kore"
    openai_model: str = "gpt-live-1.1"
    openai_voice: str = "noeul"
    openai_backend_model: str = "gpt-5.4-mini"
    fake_script: Path | None = None
    repos_file: Path | None = None  # 수집기 repos.json(약칭 → 로컬 클론) — change 문서를 읽는 자리
    picture_source: str = ""  # (시험) 띄운 그림의 원본 — 폴더(<드라이브 번호>.png) 또는 off. 비우면 이 맥의 파일 · 드라이브 · 시트에서 찾음(picfind.py)
    fake_greets: bool = False  # 시험용: fake 엔진도 연결 첫마디 인사(openai-realtime 흉내)
    log_days: int = 30
    fake_cps: float = 7.0  # fake 엔진(소리 없음)의 그림 설명 한 단계 길이 짐작 — 초당 글자(공백 뺌)
    waitcue_sound_delay: float = 0.9  # 「찾는 중」 효과음 — 말이 끝난 뒤 이 시간(초) 안에 답이 없을 때만(VOICE_WAITCUE_SOUND_DELAY)
    fake_tool_delay: float = 0.0  # 시험용 — 읽기 도구를 이만큼(초) 늦춘다(VOICE_FAKE_TOOL_DELAY · 「찾는 중」 화면 시험, fake 엔진만)
    fake_usage: dict | None = None  # (시험) fake 엔진이 응답마다 흘릴 가짜 usage(OpenAI Realtime 꼴) — 비용 칩 시험
    history_hours: float = 12.0  # 대화 이어 붙이기 — 마지막 말 뒤 이만큼 지나면 새 대화(0 이면 남기지 않음 · 잇지 않음)
    review_cache_min: float = 30.0  # 영상 검토 — 받은 영상(장면 사진 · 클립용)을 이만큼 안 쓰면 지움(분)
    review_video_file: Path | None = None  # (시험 대역) 영상 검토가 유튜브에서 받는 대신 이 파일을 모든 영상으로 씀
    review_channels: list[str] = field(default_factory=list)  # 영상 검토 — 이 채널의 영상만 받음
    review_drive: bool = True  # 넘긴 장면의 그림 · 녹화를 회사 드라이브에도 올리나(VOICE_REVIEW_DRIVE=0 이면 이 컴퓨터에만 — 화면의 안내 글이 달라진다)
    # 음성 입력 모드(dictation.py) — 기본 방식 · 로컬 받아쓰기 모델 · 글로 답하는 엔진 모델 · 받아쓴 글을 보내기 전 고칠 틈 · 자막 단계 길이
    default_mode: str = "dictation"  # 값싼 방식이 기본(실시간 대화는 소리 토큰 — 10분에 $0.5~0.8)
    dictation_stt: str = "whisper-turbo"
    dictation_send_delay_ms: int = 1500
    caption_cps: float = 7.0
    fake_fail_in_dictation: bool = False  # (시험) 음성 입력 방식에서 엔진이 불리면(엔진에 가는 문맥 · 글 프레임) 곧바로 실패 — 엔진을 쓰지 않음을 시험이 지킴(direct-to-orchestrator)
    # 가상 직원(persona.py · localvoice.py) — 얼굴 자료 자리(이 판에는 얼굴 화면이 없어 늘 비어 있음) · 목소리 서버 · 그 목소리로 답할 때의 엔진 모델 · 기다리는 한도(초)
    avatar_dir: Path | None = None
    persona_tts_url: str = ""
    persona_model: str = "gpt-realtime-2.1-mini"
    persona_first_wait: float = 8.0
    persona_stall_wait: float = 4.0
    fake_voice_wav: Path | None = None  # (시험) fake 엔진의 「기존 목소리」 — 답마다 이 녹음(24kHz PCM16 WAV)을 낸다
    # 보드 화면 결정 단추(boardactions.py) — 외부 접속(ngrok 키)에서 기본으로 숨기는 Accept · 버림을 여는 설정(VOICE_REMOTE_ACTIONS=accept,drop)
    remote_actions: list[str] = field(default_factory=list)

    @property
    def voice_inbox(self) -> Path:
        return self.state_dir / "voice-inbox.jsonl"

    @property
    def say_queue(self) -> Path:
        return self.voice_dir / "say-queue.jsonl"

    def public(self) -> dict:
        """화면 · 로그에 내보내도 되는 값만(접속 키 · API 키 없음)."""
        return {
            "engine": self.engine,
            "host": self.host,
            "port": self.port,
            "say_port": self.say_port,
            "access_key_set": bool(self.access_key),
            "allowed_logins": len(self.allowed_logins),
            "state_dir": str(self.state_dir),
            "voice_dir": str(self.voice_dir),
            "model": self.model_name,
            "voice": self.voice_name,
        }

    @property
    def model_name(self) -> str:
        return {"openai-realtime": self.openai_realtime_model, "gemini-live": self.gemini_model,
                "gpt-live": self.openai_model, "none": ""}.get(self.engine, "fake")

    @property
    def voice_name(self) -> str:
        return {"openai-realtime": self.openai_realtime_voice, "gemini-live": self.gemini_voice,
                "gpt-live": self.openai_voice}.get(self.engine, "-")


def load(env_engine: str | None = None) -> Config:
    state = Path(_env("CHANGEBOARD_STATE_DIR") or _workspace_state()).expanduser()
    voice = Path(_env("VOICE_LOG_DIR") or state / "voice").expanduser()
    engine = (env_engine or _env("VOICE_ENGINE") or DEFAULT_ENGINE).lower()
    if engine not in ENGINES:
        raise SystemExit(f"VOICE_ENGINE 은 {' · '.join(ENGINES)} 중 하나여야 합니다: {engine}")
    logins = [s.strip().lower() for s in _env("VOICE_ALLOWED_LOGINS").split(",") if s.strip()]
    script = _env("VOICE_FAKE_SCRIPT")
    return Config(
        state_dir=state,
        voice_dir=voice,
        engine=engine,
        host=_env("VOICE_HOST", "127.0.0.1"),
        port=_int("VOICE_PORT", 7860),
        say_port=_int("VOICE_SAY_PORT", 7861),
        codex_direct=_env("VOICE_CODEX_DIRECT") == "1",
        codex_only=_env("VOICE_CODEX_ONLY") == "1",
        local_only=_env("VOICE_LOCAL_ONLY") == "1",
        access_key=_env("VOICE_ACCESS_KEY"),
        allowed_logins=logins,
        openai_realtime_model=_env("VOICE_OPENAI_REALTIME_MODEL", "gpt-realtime-2.1"),
        openai_realtime_voice=_env("VOICE_OPENAI_REALTIME_VOICE", "marin"),
        openai_realtime_url=_env("VOICE_OPENAI_REALTIME_URL"),
        openai_vad_eagerness=_env("VOICE_OPENAI_VAD_EAGERNESS", "auto"),
        openai_transcribe_model=_env("VOICE_OPENAI_TRANSCRIBE_MODEL", "gpt-realtime-whisper"),
        openai_retranscribe_model=os.environ.get("VOICE_OPENAI_RETRANSCRIBE_MODEL", "gpt-transcribe").strip(),
        renew_secs=_int("VOICE_SESSION_RENEW_SECS", 3300),
        gemini_model=_env("VOICE_GEMINI_MODEL", "models/gemini-live-1"),
        gemini_voice=_env("VOICE_GEMINI_VOICE", "Kore"),
        openai_model=_env("VOICE_OPENAI_MODEL", "gpt-live-1.1"),
        openai_voice=_env("VOICE_OPENAI_VOICE", "noeul"),
        openai_backend_model=_env("VOICE_OPENAI_BACKEND_MODEL", "gpt-5.4-mini"),
        fake_script=Path(script).expanduser() if script else None,
        persona_tts_url=_env("VOICE_PERSONA_TTS_URL").rstrip("/"),
        persona_model=_env("VOICE_PERSONA_MODEL", "gpt-realtime-2.1-mini"),
        persona_first_wait=_float("VOICE_PERSONA_FIRST_WAIT", 8.0),
        persona_stall_wait=_float("VOICE_PERSONA_STALL_WAIT", 4.0),
        fake_voice_wav=_path("VOICE_FAKE_VOICE_WAV"),
        repos_file=Path(_env("CHANGEBOARD_REPOS")).expanduser() if _env("CHANGEBOARD_REPOS") else DEFAULT_REPOS_FILE,
        picture_source=_env("VOICE_PICTURE_SOURCE"),
        log_days=_int("VOICE_LOG_DAYS", 30),
        fake_cps=_float("VOICE_FAKE_CPS", 7.0),
        waitcue_sound_delay=max(0.0, _float("VOICE_WAITCUE_SOUND_DELAY", 0.9)),
        fake_greets=_env("VOICE_FAKE_GREETS") in ("1", "true", "yes"),
        fake_tool_delay=max(0.0, _float("VOICE_FAKE_TOOL_DELAY", 0.0)),
        fake_usage=_fake_usage(_env("VOICE_FAKE_USAGE")),
        history_hours=_hours("VOICE_HISTORY_HOURS", 12.0),
        review_cache_min=_float("VOICE_REVIEW_CACHE_MIN", 30.0),
        review_video_file=Path(_env("VOICE_REVIEW_VIDEO_FILE")).expanduser() if _env("VOICE_REVIEW_VIDEO_FILE") else None,
        review_channels=[c.strip() for c in (_env("VOICE_REVIEW_CHANNELS")).split(",") if c.strip() and c.strip() != "none"],
        review_drive=_env("VOICE_REVIEW_DRIVE", "1") not in ("0", "off", "false", "no"),
        default_mode=_env("VOICE_DEFAULT_MODE", "dictation").lower(),
        dictation_stt=_env("VOICE_DICTATION_STT", "whisper-turbo"),
        dictation_send_delay_ms=max(0, _int("VOICE_DICTATION_SEND_DELAY_MS", 1500)),
        caption_cps=_float("VOICE_CAPTION_CPS", 7.0),
        fake_fail_in_dictation=_env("VOICE_FAKE_FAIL_IN_DICTATION") in ("1", "true", "yes"),
        remote_actions=[s.strip().lower() for s in _env("VOICE_REMOTE_ACTIONS").split(",") if s.strip()],
    )


# VOICE_FAKE_USAGE=1 이면 이 꼴(응답 하나에 드는 정도 — 짧은 질문 · 두 문장 대답), JSON 이면 그것
FAKE_USAGE_SAMPLE = {"input_tokens": 1500, "output_tokens": 180,
                     "input_token_details": {"text_tokens": 1200, "audio_tokens": 300, "cached_tokens": 800,
                                             "cached_tokens_details": {"text_tokens": 800, "audio_tokens": 0}},
                     "output_token_details": {"text_tokens": 40, "audio_tokens": 140}}


def _fake_usage(raw: str) -> dict | None:
    if not raw:
        return None
    if raw == "1":
        return dict(FAKE_USAGE_SAMPLE)
    try:
        d = json.loads(raw)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None
