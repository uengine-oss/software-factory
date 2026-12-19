#!/usr/bin/env bash
# 작업 공간 점검 — install/doctor.py 를 부른다(아무것도 바꾸지 않음 · 값은 출력하지 않음).
#   bash install/doctor.sh [--quick] [--json]          (Windows PowerShell 만 쓰면: powershell -File install/doctor.ps1 [--quick])
# [실패] · [사람] 이 남으면 종료 코드 1. 설치 스킬(software-factory)이 처음과 끝에 돌린다.
# 파이썬은 install/pick-python.sh 가 고른다(python3 → python → py -3 → …). PATH 의 python3 가 표준 모듈(plistlib — pyexpat)을
# 못 읽으면(예: Homebrew 파이썬이 시스템 libexpat 과 어긋남) 읽히는 다른 파이썬으로 점검하고, 점검 결과에 [경고] 「파이썬」 줄로 남긴다.
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=pick-python.sh
. "$HERE/pick-python.sh"
if [ -z "$PY" ]; then
  echo "[실패] 파이썬 — 3.9 이상이 없음(python3 · python · py -3 모두 안 됨)"
  echo "        → macOS: brew install python · Ubuntu/WSL: sudo apt install python3 · Windows: winget install Python.Python.3.12"
  exit 1
fi
[ "$PY_FALLBACK" = 1 ] && export DOCTOR_PY_FALLBACK="$PY"
exec $PY "$HERE/doctor.py" "$@"
