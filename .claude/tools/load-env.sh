#!/usr/bin/env bash
# SessionStart 훅: 프로젝트 .env 의 「설정값」을 이 세션의 모든 Bash 명령에 넘긴다.
#   Claude Code 는 SessionStart 훅에게 CLAUDE_ENV_FILE(세션 동안 Bash 명령 앞에 읽는 파일) 경로를 준다.
#   여기에 export 줄을 적으면 prodcheck.sh · prod-verify.sh · vm-deploy.sh 같은 도구가 PROD_URL 등을 그대로 쓴다.
# 넘기지 않는 것
#   - 비밀값: 이름에 KEY · TOKEN · SECRET · PASSWORD · PASS 가 든 줄(이런 값은 쓰는 도구가 .env 에서 직접 읽는다)
#   - 빈 값, 아직 <자리표시자> 인 값, 주석
# 아무것도 출력하지 않는다(값이 화면 · 대화에 나오지 않게).
set -u
[ -n "${CLAUDE_ENV_FILE:-}" ] || exit 0
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
# Windows(Git Bash): 이 세션의 파이썬을 UTF-8 모드로 — 한국어 출력이 cp1252 · cp949 에서 죽지 않게(.env 가 없어도)
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*)
  [ -n "${PYTHONUTF8:-}" ] || echo "export PYTHONUTF8=1" >> "$CLAUDE_ENV_FILE"
  [ -n "${PYTHONIOENCODING:-}" ] || echo "export PYTHONIOENCODING=utf-8" >> "$CLAUDE_ENV_FILE" ;;
esac
ENVF="$ROOT/.env"
[ -f "$ENVF" ] || exit 0
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in ''|'#'*) continue ;; esac
  key=${line%%=*}; val=${line#*=}
  [ "$key" = "$line" ] && continue
  key=$(printf '%s' "$key" | tr -d '[:space:]'); key=${key#export}
  printf '%s' "$key" | grep -Eq '^[A-Za-z_][A-Za-z0-9_]*$' || continue
  printf '%s' "$key" | grep -Eqi 'KEY|TOKEN|SECRET|PASSWORD|PASS' && continue
  val=${val%\"}; val=${val#\"}; val=${val%\'}; val=${val#\'}
  [ -n "$val" ] || continue
  case "$val" in *'<'*'>'*) continue ;; esac
  printf "export %s='%s'\n" "$key" "$(printf '%s' "$val" | sed "s/'/'\\\\''/g")" >> "$CLAUDE_ENV_FILE"
done < "$ENVF"
exit 0
