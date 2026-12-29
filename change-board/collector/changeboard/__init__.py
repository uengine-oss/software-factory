"""change 보드 수집기 — 등록 저장소의 열린 OpenSpec change 를 모아 스냅숏과 새 구글 시트에 비춘다."""

VERSION = "0.44.0"
CONTRACT_VERSION = "1.44"

from .textio import utf8_stdio as _utf8_stdio  # noqa: E402 — Windows 출력 UTF-8(맥 · 리눅스는 그대로)

_utf8_stdio()
