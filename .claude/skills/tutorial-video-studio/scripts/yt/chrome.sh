#!/usr/bin/env bash
# 유튜브 업로드용 Chrome — 사용자의 평소 프로필과 따로, 원격 디버깅 포트를 열고 YouTube Studio 를 연다.
# 로그인은 사람이 한다(프로필 폴더에 남으니 다음에는 다시 하지 않아도 된다). 프로필 폴더는 git 에 넣지 않는다.
#   CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT> bash chrome.sh <프로필 폴더> [포트]
# 크롬 규칙: 업로드용 크롬은 전용 프로필 하나를 따로 쓴다 · 공유 프로필을 쓰기 전에는 다른 세션에 알린다 ·
#            닫을 때는 내가 연 탭만 닫는다. 다른 작업이 쓰는 디버깅 포트는 피한다.
# CHROME_BIN 으로 Chrome 실행 파일 위치를 바꿀 수 있다(기본: macOS 의 Google Chrome).
set -euo pipefail
PROFILE="${1:?profile folder}"
PORT="${2:-${CHROME_DEBUG_PORT:-}}"
[ -n "$PORT" ] || { echo "CHROME_DEBUG_PORT 를 정하세요(예: export CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT>) 또는 두 번째 인자로 포트" >&2; exit 2; }
CHROME_BIN="${CHROME_BIN:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
if lsof -iTCP:"$PORT" -sTCP:LISTEN -n -P >/dev/null 2>&1; then echo "port $PORT already in use — 다른 세션이 쓰는 중인지 먼저 확인"; exit 1; fi
mkdir -p "$PROFILE"
nohup "$CHROME_BIN" --user-data-dir="$PROFILE" \
  --remote-debugging-port="$PORT" --no-first-run --no-default-browser-check --window-size=1400,1000 \
  "https://studio.youtube.com" >/dev/null 2>&1 &
sleep 3
curl -s "http://127.0.0.1:$PORT/json/version" | head -3
