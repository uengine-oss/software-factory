"""작업 공간의 설정을 AI CTO(앞단 · bin/ 도구)가 함께 읽는다. 표준 라이브러리만 쓴다.

차례: 환경 변수 > 작업 공간 `.env` > 아래 기본값. 상태 폴더 · 저장소 목록은 수집기 설정(changeboard.config)을 그대로 따른다.
- `.env` 에서는 `VOICE_*` 줄만 읽는다(이름에 KEY · TOKEN · SECRET · PASS 가 든 줄은 뺀다).
- 비밀값(SECRETS)은 앞단을 띄울 때만(`apply(secrets=True)`) 읽어 그 프로세스에만 둔다. 찍거나 남기지 않는다.
- 기본값은 「이 컴퓨터에서만 · 음성 엔진 없이 · 바깥에 올리지 않음」이다. 켜고 싶은 것만 `.env` 에 적는다(install/env.example).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import collector_path  # noqa: F401  (수집기 모듈 경로)
from changeboard import config as cb_config  # noqa: E402  (CHANGEBOARD_* 줄은 여기서 올라간다)

DEFAULTS = {"VOICE_ENGINE": "none", "VOICE_LOCAL_ONLY": "1", "VOICE_REVIEW_DRIVE": "0"}
SECRETS = ("OPENAI_API_KEY", "GEMINI_API_KEY", "VOICE_ACCESS_KEY")
_SECRET_WORDS = re.compile(r"KEY|TOKEN|SECRET|PASS", re.I)
_LINE = re.compile(r"^(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=(.*)$")


def env_file() -> Path:
    return Path(os.environ.get("CHANGEBOARD_ENV_FILE") or os.path.join(cb_config.WORKSPACE_DIR, ".env"))


def run_file() -> Path:
    """도는 앞단의 자리(pid · 포트) — install/ai_cto.py 가 쓴다."""
    return Path(cb_config.STATE_DIR) / "voice" / "run.json"


def _lines(secrets: bool) -> dict[str, str]:
    try:
        text = env_file().read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    out = {}
    for line in text.splitlines():
        m = _LINE.match(line.strip())
        if not m:
            continue
        name, val = m[1], m[2].strip()
        if not ((secrets and name in SECRETS) or (name.startswith("VOICE_") and not _SECRET_WORDS.search(name))):
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        if val and not re.search(r"<[A-Z][A-Z0-9_]*>", val):
            out[name] = val
    return out


def value(name: str) -> str:
    """VOICE_* 설정 하나 — 환경 변수 > 작업 공간 .env > 기본값."""
    return os.environ.get(name) or _lines(False).get(name) or DEFAULTS.get(name, "")


def apply(secrets: bool = False) -> None:
    for name, val in {**DEFAULTS, **_lines(secrets)}.items():
        os.environ.setdefault(name, val)
    os.environ.setdefault("CHANGEBOARD_STATE_DIR", cb_config.STATE_DIR)
    os.environ.setdefault("CHANGEBOARD_REPOS", cb_config.REPOS_FILE)
    if "VOICE_SAY_PORT" not in os.environ and not secrets:  # 도구 — 이 작업 공간이 띄운 앞단의 say 자리로만. 꺼져 있으면 0(파일 큐에 쌓임) — 한 컴퓨터의 다른 AI CTO 로 가지 않게
        try:
            port = int(json.loads(run_file().read_text(encoding="utf-8"))["say_port"])
        except (OSError, ValueError, KeyError, TypeError):
            port = 0
        os.environ["VOICE_SAY_PORT"] = str(port)
