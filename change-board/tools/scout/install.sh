#!/bin/bash
# (change 보드 v1.14) 조사 에이전트 launchd 설치 — 매시 정각 `run.py tick`(하루 조사는 한국 시각 05시대 첫 회차, 그 밖은 추가 조사 · 조사 요청만).
#   bash tools/scout/install.sh            plist 를 ~/Library/LaunchAgents/<수집기 라벨>.scout.plist 에 쓰고 올림(bootstrap)
#   bash tools/scout/install.sh --print    plist 만 화면에(쓰지 · 올리지 않음)
#   bash tools/scout/install.sh --remove   내리고(bootout) plist 를 지움
# 이 저장소의 **main 체크아웃**(수집기와 같은 자리)에서 부른다 — plist 가 이 파일 옆의 run.py 를 가리킨다.
# Gemini 계정은 <설정 폴더>/scout.json {"gemini": {"authuser": 1, "account": "<@ 앞>"}}(없으면 authuser 1 · 계정 확인 없이).
# (2026-12-20) 하루 조사 빈도는 같은 파일 {"daily": {"backlogMax": 15, "weeklyDay": "mon"}} — 밀린 조사가 기준 이상이면 주 1회. tick 이 회차마다
# 정하므로 plist · 이 설치는 그대로(다시 설치할 필요 없음).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
LABEL="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from changeboard import scout; print(scout.LABEL)' "$HERE/../../collector")"
STATE="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from changeboard import config; print(config.STATE_DIR)' "$HERE/../../collector")"
[ "$(uname)" = Darwin ] || { echo "맥이 아니면 crontab 에 한 줄을 직접 넣는다: 0 * * * * python3 $HERE/run.py tick" >&2; exit 2; }
DEST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"
case "${1:-}" in
  --print) /usr/bin/python3 "$HERE/run.py" plist; exit 0 ;;
  --remove)
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$DEST"; echo "내림 · 지움: $DEST"; exit 0 ;;
  "") ;;
  *) echo "usage: install.sh [--print | --remove]" >&2; exit 2 ;;
esac
command -v claude >/dev/null || [ -x /opt/homebrew/bin/claude ] || { echo "claude CLI 가 없음" >&2; exit 1; }
mkdir -p "$(dirname "$DEST")" "$STATE"
TMP="$(mktemp "$DEST.XXXXXX")"
/usr/bin/python3 "$HERE/run.py" plist > "$TMP"
plutil -lint "$TMP" >/dev/null
mv "$TMP" "$DEST"
launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$DEST"
echo "올림: $LABEL — 매시 정각(하루 조사 05시대) · 로그 $STATE/scout.out · 상태 python3 $HERE/run.py status"
