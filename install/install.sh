#!/usr/bin/env bash
# 템플릿을 새 프로젝트 폴더에 풀어 놓은 뒤 한 번 돌린다(여러 번 돌려도 된다). macOS · Linux · WSL2 · Windows(Git Bash) 에서 같다.
# Windows 에서 Git Bash 없이 PowerShell 만 쓰면 install/install.ps1 (docs/windows.md).
#   bash install/install.sh            점검 · 메모리 씨앗 복사(이미 있는 파일은 그대로) · 실행 권한 · .env 만들기
#   bash install/install.sh --force    메모리 씨앗을 덮어쓴다(바꾼 씨앗을 다시 넣을 때)
#   bash install/install.sh --user     스킬을 사용자 범위(~/.claude/skills)에도 연결한다(여러 프로젝트에서 같은 스킬을 쓸 때)
#   bash install/install.sh --no-video 영상 도구(.claude/tools/video)의 npm 패키지를 받지 않는다
# 하는 일
#   1. 준비물 점검 — 없으면 무엇을 못 쓰는지만 알린다(멈추지 않는다)
#   2. .claude/memory 의 씨앗을 Claude Code 의 자동 메모리 폴더(~/.claude/projects/<이 저장소 경로를 바꾼 이름>/memory)로 복사
#      — 이름은 install/claude_paths.py 가 Claude Code 와 같은 규칙으로 계산한다(Windows 는 C--Users-… 꼴)
#   3. 스킬 · 도구 스크립트에 실행 권한
#   4. 영상 도구의 npm 패키지(playwright · pg)를 .claude/tools/video/node_modules 에 받는다(없을 때만)
#   5. install/env.example → .env (없을 때만). 값은 사람이 넣는다 — 이 스크립트는 비밀값을 읽거나 출력하지 않는다
#   6. change 보드의 이 작업 공간 폴더(.change-board/state · config, 0700 — git 이 무시함)와 repos.json(견본에서, 없을 때만)
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
FORCE=0; USERWIDE=0; VIDEO=1
for a in "$@"; do
  case "$a" in
    --force) FORCE=1 ;;
    --user) USERWIDE=1 ;;
    --no-video) VIDEO=0 ;;
    *) echo "모르는 옵션: $a" >&2; exit 2 ;;
  esac
done

echo "== 1. 준비물"
have() { command -v "$1" >/dev/null 2>&1; }
row() { printf '  %-12s %-6s %s\n' "$1" "$2" "$3"; }
check() { if have "$1"; then row "$1" "있음" "$2"; else row "$1" "없음" "$3"; fi; }
# shellcheck source=pick-python.sh
. "$ROOT/install/pick-python.sh"
check claude  "Claude Code"                       "필수 — https://code.claude.com/docs/en/setup 에서 설치"
check git     "저장소 · 작업 트리"                 "필수(2.38 이상)"
check node    "시험 · 녹화(Playwright) · 도구"      "필수(20 이상)"
if [ -n "$PY" ]; then row python "있음" "$PY — change 보드 · 영상 · 받아쓰기 도구"
else row python "없음" "필수(3.9 이상) — macOS: brew install python · Ubuntu/WSL: sudo apt install python3 · Windows: winget install Python.Python.3.12"; fi
check openspec "change 만들기 · archive"          "필수 — npm i -g @fission-ai/openspec"
check gh      "PR · CI 확인"                       "원격 저장소를 쓰면 필수 — GitHub CLI"
check ffmpeg  "영상 · 녹화 받아쓰기"               "영상을 만들려면 필요"
check whisper "녹화 받아쓰기(로컬)"                "screen-review-ship 를 쓰려면 pip install openai-whisper"
check codex   "한국어 윤문(codex exec)"            "선택 — 다른 모델로 바꾸는 법은 docs/tutorial/03"
check rtk     "명령 출력 줄이기"                   "선택"
if have node; then
  v=$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)
  [ "$v" -ge 20 ] || echo "  ! node 20 이상이 필요해요(지금 $v)"
fi

echo "== 2. 메모리 씨앗"
# Claude Code 는 저장소 경로의 글자 · 숫자가 아닌 것을 - 로 바꾼 이름의 폴더에 자동 메모리를 둔다. Windows 경로(C:\…)와 200자 규칙 ·
# CLAUDE_CONFIG_DIR 까지 맞추려고 파이썬(install/claude_paths.py)이 계산한다
if [ -n "$PY" ]; then
  $PY "$ROOT/install/claude_paths.py" seed $([ "$FORCE" = 1 ] && echo --force) || true
else
  echo "  ! 파이썬이 없어 건너뜀 — 파이썬을 설치한 뒤 install.sh 를 다시"
fi

echo "== 3. 실행 권한"
find "$ROOT/.claude/skills" "$ROOT/.claude/tools" -type f \( -name '*.sh' -o -name '*.py' -o -name '*.mjs' \) -exec chmod +x {} + 2>/dev/null || true
echo "  스킬 · 도구 스크립트"

if [ "$USERWIDE" = 1 ]; then
  echo "== 3b. 사용자 범위 스킬 연결(~/.claude/skills)"
  mkdir -p "$HOME/.claude/skills"
  for d in "$ROOT"/.claude/skills/*/; do
    s=$(basename "$d")
    if [ -e "$HOME/.claude/skills/$s" ]; then echo "  $s — 이미 있음(그대로)"; else ln -s "$d" "$HOME/.claude/skills/$s"; echo "  $s — 연결"; fi
  done
fi

echo "== 4. 영상 도구"
VD="$ROOT/.claude/tools/video"
if [ "$VIDEO" != 1 ]; then echo "  건너뜀(--no-video)"
elif [ -d "$VD/node_modules/playwright" ]; then echo "  이미 있음"
elif have npm; then
  if (cd "$VD" && npm i --no-audit --no-fund --no-update-notifier --loglevel=error >/dev/null); then echo "  playwright · pg 받음 — 브라우저가 없으면: (cd .claude/tools/video && npx playwright install chromium)"
  else echo "  ! npm i 실패 — 나중에 (cd .claude/tools/video && npm i) 를 다시 돌린다"; fi
else echo "  npm 이 없어 건너뜀 — 영상을 만들려면 Node 를 설치한 뒤 (cd .claude/tools/video && npm i)"; fi

echo "== 5. .env"
if [ -e "$ROOT/.env" ]; then echo "  .env 가 이미 있어요(그대로)"; else cp "$ROOT/install/env.example" "$ROOT/.env"; chmod 600 "$ROOT/.env"; echo "  .env 를 만들었어요 — 값을 채워 넣으세요(커밋하지 않음)"; fi

echo "== 6. change 보드"
mkdir -p "$ROOT/.change-board/state" "$ROOT/.change-board/config"
chmod 700 "$ROOT/.change-board" "$ROOT/.change-board/state" "$ROOT/.change-board/config"
echo "  .change-board/{state,config} (0700 · git 이 무시) — .env 의 CHANGEBOARD_STATE_DIR · CHANGEBOARD_CONFIG_DIR 로 다른 곳을 줄 수 있어요"
# 지켜볼 저장소 파일 — CHANGEBOARD_REPOS(환경 · .env)가 있으면 그곳, 없으면 기본 자리
RJ="${CHANGEBOARD_REPOS:-}"
[ -z "$RJ" ] && [ -f "$ROOT/.env" ] && RJ="$(sed -n 's/^CHANGEBOARD_REPOS=//p' "$ROOT/.env" | tail -1 | sed 's/^"//; s/"$//')"
RJ="${RJ/#\~/$HOME}"; [ -z "$RJ" ] && RJ="$ROOT/change-board/collector/repos.json"
if [ -e "$RJ" ]; then echo "  repos.json 이 이미 있어요(그대로)"; else mkdir -p "$(dirname "$RJ")" && cp "$ROOT/change-board/collector/repos.example.json" "$RJ"; echo "  repos.json 을 견본에서 만들었어요($RJ) — 지켜볼 저장소로 고치세요(커밋하지 않음)"; fi

cat <<EOF

다음 단계 — 이 폴더에서 claude 를 열고 「초기 설정 해 줘」(설치 스킬 software-factory 이 사람이 할 일과 Claude 가 할 일을 나눠 차례로 진행)
  점검만: bash install/doctor.sh        (몇 번이든 — 아무것도 바꾸지 않음)
  1. 자리표시자(<YOUR_…>) → install/checklist.md · fill-placeholders.py        (docs/tutorial/03)
  2. 지켜볼 저장소 → change-board/collector/repos.json                       (docs/tutorial/04)
  3. 구글 연결(사람이 「허용」) → ${PY:-python3} change-board/collector/auth.py login --client-json <JSON>
  4. 시트 · 1분마다 → collect.py --gh-now · schedule.py install   (macOS launchd · Linux systemd 타이머 또는 crontab · Windows 작업 스케줄러)
  5. 첫 요청을 채팅으로 → change 가 생기고 대시보드에 보임               (docs/tutorial/05)
EOF
