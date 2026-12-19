"""업로드 도구가 붙을 Chrome 원격 디버깅 포트 — --port 또는 환경변수 CHROME_DEBUG_PORT.

정하지 않았으면 멈춘다(다른 세션이 쓰는 Chrome 에 잘못 붙지 않도록 기본값을 두지 않는다).
크롬 규칙: 업로드용 크롬은 전용 프로필 하나를 따로 쓴다 · 공유 프로필을 쓰기 전에는 다른 세션에 알린다 ·
닫을 때는 내가 연 탭만 닫는다.
"""
import os


def debug_port(cli_value=None):
    v = cli_value or os.environ.get("CHROME_DEBUG_PORT")
    if not v:
        raise SystemExit("Chrome 원격 디버깅 포트를 정하세요: --port <포트> 또는 export CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT>")
    return int(v)
