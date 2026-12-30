# change 도구가 함께 읽는 설정(source 해서 쓴다 — 직접 돌리지 않음).
# 차례: 이미 있는 환경 변수 > 작업 공간 .env(CHANGEBOARD_ENV_FILE 로 바꿀 수 있음)의 CHANGEBOARD_* · CHANGE_* 줄 > 아래 기본값.
# .env 에서는 이름에 비밀값 낱말(KEY · TOKEN · SECRET · PASS)이 든 줄 · 빈 값 · 아직 <자리표시자> 인 값은 읽지 않는다.
# 아무것도 출력하지 않는다. python3 가 없는 Windows(Git Bash)에서는 _py.sh 가 python · py -3 으로 대신한다.
CHANGE_TOOLS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_py.sh
. "$CHANGE_TOOLS_DIR/_py.sh"
CHANGE_WS_ROOT="${CHANGE_WS_ROOT:-$(cd "$CHANGE_TOOLS_DIR/../../.." && pwd)}"
_cb_envf="${CHANGEBOARD_ENV_FILE:-$CHANGE_WS_ROOT/.env}"
if [ -f "$_cb_envf" ]; then
  while IFS= read -r _cb_line || [ -n "$_cb_line" ]; do
    _cb_line="${_cb_line#export }"
    case "$_cb_line" in CHANGEBOARD_*=*|CHANGE_*=*) ;; *) continue;; esac
    _cb_key="${_cb_line%%=*}"; _cb_val="${_cb_line#*=}"
    _cb_key="$(printf '%s' "$_cb_key" | tr -d '[:space:]')"
    printf '%s' "$_cb_key" | grep -Eq '^[A-Z][A-Z0-9_]*$' || continue
    printf '%s' "${_cb_key#CHANGE}" | grep -Eqi 'KEY|TOKEN|SECRET|PASS' && continue
    [ -n "${!_cb_key+x}" ] && continue
    _cb_val="${_cb_val%\"}"; _cb_val="${_cb_val#\"}"; _cb_val="${_cb_val%\'}"; _cb_val="${_cb_val#\'}"
    [ -n "$_cb_val" ] || continue
    case "$_cb_val" in *'<'[A-Z]*'>'*) continue;; esac
    case "$_cb_val" in '~'|'~/'*) _cb_val="$HOME${_cb_val#\~}";; esac
    export "$_cb_key=$_cb_val"
  done < "$_cb_envf"
fi
unset _cb_envf _cb_line _cb_key _cb_val
# 수집기(collect.py) — link-request 에 쓴다. 기본은 이 작업 공간의 change-board
export CHANGEBOARD_COLLECT="${CHANGEBOARD_COLLECT:-$CHANGE_WS_ROOT/change-board/collector/collect.py}"
# 보드 폴더 — 검수 요청 · 검증이 tools/spec.py · prior.py · impact-level.py · prompts.py 를 여기서 찾는다
export CHANGEBOARD_ROOT="${CHANGEBOARD_ROOT:-$(dirname "$(dirname "$CHANGEBOARD_COLLECT")")}"
