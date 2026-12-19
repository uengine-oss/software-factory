# shellcheck shell=bash
# change 도구가 source 한다(직접 돌리지 않음) — python3 가 없거나(Windows Git Bash) Microsoft Store 안내만 띄우는 별칭이면
# python · py -3 가운데 되는 것으로 python3 를 대신한다(이 셸 안에서만 — 함수). 맥 · 리눅스에서는 아무것도 하지 않는다.
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*)
    # Windows(Git Bash): 파이썬 표준 출력이 cp1252 · cp949 라 한국어에서 죽지 않게 UTF-8 모드로. 환경 변수(PYTHONUTF8)는
    # `python3 -I`(격리 모드 — review-request.sh 가 씀)에서 무시되므로 python3 를 늘 `-X utf8` 을 붙여 부르는 함수로 둔다.
    export PYTHONUTF8="${PYTHONUTF8:-1}" PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}"
    for _cb_py in python3 python "py -3"; do
      command -v "${_cb_py%% *}" >/dev/null 2>&1 || continue
      if $_cb_py -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
        eval "python3() { command $_cb_py -X utf8 \"\$@\"; }"
        break
      fi
    done
    unset _cb_py
    ;;
  *)
    if ! python3 -c 'import sys' >/dev/null 2>&1; then
      for _cb_py in python "py -3"; do
        command -v "${_cb_py%% *}" >/dev/null 2>&1 || continue
        if $_cb_py -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
          eval "python3() { command $_cb_py \"\$@\"; }"
          break
        fi
      done
      unset _cb_py
    fi
    ;;
esac
