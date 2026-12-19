#!/bin/bash
# 튜토리얼 VM 에 붙은 개발 서버 두 개(포털 + 휴대폰 웹)를 띄운다. 배포 없이 작업 트리의 코드를 VM 데이터로 본다.
#   start.sh <작업 트리> <포털 포트> <휴대폰 웹 포트>      예) start.sh $PWD 5297 5198
#   멈추기: start.sh stop <포털 포트> <휴대폰 웹 포트>
# 환경 변수:
#   VM_GATEWAY      VM 게이트웨이 주소(<YOUR_TUTORIAL_VM>, 예: http://<VM IP>:8088) — 꼭 준다
#   VM_HOST_HEADER  게이트웨이에 보낼 Host 헤더(테넌트를 Host 첫 라벨로 고르는 경우, 기본 VM_GATEWAY 의 host:port)
#   NM              node_modules 폴더(작업 트리에 없을 때 다른 작업 트리의 것, 기본 <작업 트리>/node_modules)
# 작업 트리에 vite.config.* 와 vite.mobile.config.* 가 있는 Vite 앱을 가정한다. 휴대폰 웹이 없으면 vite.mobile-vm.config.ts 줄을 지운다.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ "$1" = stop ]; then for p in "$2" "$3"; do pid=$(lsof -tiTCP:$p -sTCP:LISTEN || true); [ -n "$pid" ] && kill $pid && echo "stopped $p"; done; exit 0; fi
WT="$1"; PP="$2"; MP="$3"; NM="${NM:-$WT/node_modules}"
: "${VM_GATEWAY:?VM_GATEWAY=<YOUR_TUTORIAL_VM> 를 정한다}"; export VM_GATEWAY
for p in $PP $MP; do if lsof -tiTCP:$p -sTCP:LISTEN >/dev/null; then echo "포트 $p 를 이미 쓰고 있다 — 다른 포트를 고른다"; exit 1; fi; done
D="${TMPDIR:-/tmp}/vm-devserver-$PP"; mkdir -p "$D"; cp "$HERE/vmEnv.mjs" "$D/"
for f in vite.portal-vm.config.ts vite.mobile-vm.config.ts; do
  sed -e "s#__WT__#$WT#g" -e "s#__NM__#$NM#g" -e "s#__PORTAL__#$PP#g" -e "s#__MOBILE__#$MP#g" -e "s#__CACHE__#$D/cache#g" "$HERE/$f" > "$D/$f"
done
cd "$WT"
nohup npx vite --config "$D/vite.mobile-vm.config.ts" > "$D/mobile.log" 2>&1 &
nohup npx vite --config "$D/vite.portal-vm.config.ts" > "$D/portal.log" 2>&1 &
for i in $(seq 1 40); do curl -s -o /dev/null http://127.0.0.1:$PP/ && curl -s -o /dev/null http://127.0.0.1:$PP/m/ && break; sleep 1; done
echo "포털 http://127.0.0.1:$PP · 휴대폰 웹 http://127.0.0.1:$PP/m/ (로그: $D/*.log)"
