#!/bin/bash
# 튜토리얼 VM(촬영 · 시험용 설치본, <YOUR_TUTORIAL_VM>)의 프런트를 작업 트리의 빌드로 바꾼다.
#   vm-deploy.sh [프런트 작업 트리]      기본: $TUTORIAL_FRONT_TREE
# 기본 트리는 튜토리얼 전용 브랜치 + 반영한 PR 들의 cherry-pick 이다(튜토리얼 전용 커밋이 있어 main 으로 바꾸지 않는다).
# 새 PR 을 VM 에 올릴 때는 그 트리에 cherry-pick 한 뒤 이 스크립트를 돌린다.
#
# 환경 변수(설치 때 한 번 정해 .env 나 셸 설정에 둔다):
#   TUTORIAL_FRONT_TREE      튜토리얼 프런트 작업 트리(인자를 안 주면 이것)
#   TUTORIAL_OVERRIDES_DIR   VM 의 프런트 컨테이너가 정적 파일로 마운트하는 호스트 폴더
#   TUTORIAL_DOCKER_CONTEXT  VM 의 docker context 이름(예: colima-<이름>). 비우면 기본 context
#   TUTORIAL_FRONT_CONTAINER 프런트 컨테이너 이름
#   MOBILE_VITE_CONFIG       휴대폰 웹(/m/)을 따로 빌드하면 그 Vite 설정 파일(예: vite.mobile.config.ts). 비우면 건너뛴다
#   MOBILE_ENV_INJECT=1      /m/index.html 에 메인 index.html 의 window._env_ 블록을 넣어야 하면(런타임 env 주입형 컨테이너)
set -euo pipefail
SRC="${1:-${TUTORIAL_FRONT_TREE:?TUTORIAL_FRONT_TREE 또는 첫 인자로 프런트 작업 트리를 준다}}"
O="${TUTORIAL_OVERRIDES_DIR:?TUTORIAL_OVERRIDES_DIR(VM 프런트 정적 파일 폴더)를 정한다}"
C="${TUTORIAL_FRONT_CONTAINER:?TUTORIAL_FRONT_CONTAINER(프런트 컨테이너 이름)를 정한다}"
DK=(docker); [ -n "${TUTORIAL_DOCKER_CONTEXT:-}" ] && DK=(docker --context "$TUTORIAL_DOCKER_CONTEXT")
OUT="${TMPDIR:-/tmp}/vm-dist-$$"
cd "$SRC"
NODE_OPTIONS=--max-old-space-size=8192 npx vite build --outDir "$OUT" --emptyOutDir > "$OUT.log" 2>&1
if [ -n "${MOBILE_VITE_CONFIG:-}" ]; then
  npx vite build --config "$MOBILE_VITE_CONFIG" --mode web --outDir "$OUT/m" --emptyOutDir >> "$OUT.log" 2>&1
fi
rsync -a --delete "$OUT/" "$O/"
"${DK[@]}" restart "$C" >/dev/null
if [ "${MOBILE_ENV_INJECT:-0}" = 1 ]; then
  # 컨테이너의 시작 스크립트가 끝나 정적 서버가 PID 1 이 된 뒤 /m/ 에 env 를 넣는다(먼저 넣으면 시작 스크립트가 덮는다).
  for i in $(seq 1 30); do "${DK[@]}" exec "$C" sh -c 'tr "\0" " " < /proc/1/cmdline | grep -q http-server' 2>/dev/null && break; sleep 2; done
  "${DK[@]}" exec "$C" sh -c 'grep -q "window._env_ = {" /opt/www/m/index.html || { ENV=$(sed -n "/^  <script>$/,/<\/script>/p" /opt/www/index.html | sed -n "1,/<\/script>/p"); awk -v env="$ENV" "{print} /<head>/{print env}" /opt/www/m/index.html > /tmp/m.html && cp /tmp/m.html /opt/www/m/index.html; }; grep -c "window._env_ = {" /opt/www/m/index.html'
fi
echo "VM 반영: $(git -C "$SRC" log --oneline -1)"
