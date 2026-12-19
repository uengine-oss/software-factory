# shellcheck shell=bash
# install.sh · doctor.sh 가 source 한다(직접 돌리지 않음) — 쓸 파이썬을 골라 PY 에 둔다(못 찾으면 비움).
# 차례: python3 → python → py -3(Windows) → /usr/bin/python3 → python3.13 … 3.10. 3.9 이상이고 표준 모듈(json · ssl · plistlib)이 읽혀야 한다.
#   - Windows 는 python3 가 없거나 Microsoft Store 안내만 띄우는 별칭일 수 있다(그래서 실제로 돌려 본다).
#   - 맥 Homebrew 파이썬이 시스템 libexpat 과 어긋나면 plistlib 을 못 읽는다 — 그때는 다음 후보를 쓰고 PY_FALLBACK=1.
# PY 는 낱말이 둘일 수 있다(py -3) — 따옴표 없이 $PY 로 부른다.
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*)
  # Windows: 파이썬 표준 출력이 cp1252 · cp949 라 한국어에서 죽지 않게 — 이 셸이 부르는 파이썬은 UTF-8 모드로
  export PYTHONUTF8="${PYTHONUTF8:-1}" PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}" ;;
esac
PY=""; PY_FALLBACK=0
_pp_ok() { $1 -c 'import sys, json, ssl, plistlib; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; }
for _pp in python3 python "py -3" /usr/bin/python3 python3.13 python3.12 python3.11 python3.10; do
  command -v "${_pp%% *}" >/dev/null 2>&1 || continue
  if _pp_ok "$_pp"; then PY="$_pp"; break; fi
  PY_FALLBACK=1
done
[ "$PY" = python3 ] && PY_FALLBACK=0
unset _pp
