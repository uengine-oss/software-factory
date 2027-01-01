#!/usr/bin/env bash
# 초기 설정 안내 — install/setup.py 를 부른다. 지금 무엇이 되어 있고 다음에 무엇을 할지 차례로 알려 준다.
#   bash install/setup.sh [go|practice|repo <경로>|role <이름>|later|ai-cto [on|off]] …   (Windows PowerShell 만 쓰면: python install\setup.py …)
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=pick-python.sh
. "$HERE/pick-python.sh"
if [ -z "$PY" ]; then
  echo "파이썬 3.9 이상이 없어요. 설치한 뒤 다시 부르세요."
  echo "  macOS: brew install python · Ubuntu/WSL: sudo apt install python3 · Windows: winget install Python.Python.3.12"
  exit 1
fi
exec $PY "$HERE/setup.py" "$@"
