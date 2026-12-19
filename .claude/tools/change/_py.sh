# shellcheck shell=bash
# change 도구가 source 한다(직접 돌리지 않음) — python3 가 없거나(Windows Git Bash) Microsoft Store 안내만 띄우는 별칭이면
# python · py -3 가운데 되는 것으로 python3 를 대신한다(이 셸 안에서만 — 함수). 맥 · 리눅스에서는 아무것도 하지 않는다.
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*)
  # Windows: 파이썬 표준 출력이 cp1252 · cp949 라 한국어에서 죽지 않게 — 이 셸이 부르는 파이썬은 UTF-8 모드로
  export PYTHONUTF8="${PYTHONUTF8:-1}" PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}" ;;
esac
if ! python3 -c 'import sys' >/dev/null 2>&1; then
  for _cb_py in python "py -3"; do
    command -v "${_cb_py%% *}" >/dev/null 2>&1 || continue
    if $_cb_py -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
      eval "python3() { $_cb_py \"\$@\"; }"
      break
    fi
  done
  unset _cb_py
fi
