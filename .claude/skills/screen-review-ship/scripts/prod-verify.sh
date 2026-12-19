#!/bin/bash
# 화면(프런트) 저장소를 main 에 병합한 뒤 운영(<YOUR_PROD_URL>) 반영을 확인한다.
#   prod-verify.sh <병합 커밋 sha> [바뀐 번들에 있어야 하는 문자열]
#
# 환경 변수:
#   PROD_URL         운영 화면 주소(예: https://<YOUR_TENANT>.<YOUR_DOMAIN>, 끝 / 없이)
#   PROD_FRONT_REPO  프런트 저장소(<YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO>)
#   DEPLOY_WORKFLOW  기다릴 배포 워크플로 이름에 들어 있는 낱말(정규식, 기본 deploy)
#   SMOKE_JOB        스모크 잡 이름에 들어 있는 낱말(정규식, 기본 smoke)
#   BUNDLE_RE        첫 화면 HTML 에서 메인 번들을 찾는 정규식(기본 Vite: assets/index-*.js)
# gh CLI 로그인이 필요하다.
# 1) 그 커밋의 배포 실행을 headSha 로 고른다(워크플로 이름이 deploy-prod.yaml · deploy.yaml 로 애매하다)
# 2) 실행이 끝나면 스모크 · 롤백 결과를 읽는다
# 3) 운영 번들에 그 문자열이 있는지 본다
#
# 배포 워크플로가 스모크 실패 때 이미지를 배포 전 것으로 되돌리게(GitOps 저장소에 rollback 커밋) 만들어 두었다면,
# 그 뒤에 스모크 잡만 다시 돌리면 되돌린 옛 이미지를 시험할 뿐이다 — 같은 커밋이 세 번 롤백된 적이 있다.
# 다시 배포하려면 실행 전체를 다시 돌린다(`gh run rerun <id>`, --failed · --job 아님).
set -euo pipefail
SHA="$1"; NEEDLE="${2:-}"; UA='Mozilla/5.0 (Macintosh) Chrome/140'
R="${PROD_FRONT_REPO:-${PRODUCT_REPO:-}}"; [ -n "$R" ] || { echo "PROD_FRONT_REPO(또는 PRODUCT_REPO)=<YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO> 를 정한다" >&2; exit 2; }
U="${PROD_URL:?PROD_URL=<YOUR_PROD_URL> 을 정한다}"; U="${U%/}"
WF="${DEPLOY_WORKFLOW:-deploy}"; SM="${SMOKE_JOB:-smoke}"; BRE="${BUNDLE_RE:-assets/index-[A-Za-z0-9_-]*\.js}"
bundle() { curl -s -A "$UA" "$U/" | grep -o "$BRE" | head -1; }
echo "지금 번들: $(bundle)"
# 같은 커밋에 워크플로가 여럿 돈다(Docker 이미지 · 보안 검사 · 배포). 기다릴 것은
# 배포다 — 아무 실행이나 끝났다고 넘어가면 스모크 잡이 아직 없다(겪은 일).
for i in $(seq 1 120); do
  run=$(gh run list -R $R --branch main --limit 30 --json databaseId,headSha,status,conclusion,name -q ".[] | select(.headSha|startswith(\"$SHA\")) | select(.name|test(\"$WF\";\"i\")) | \"\(.databaseId) \(.name) \(.status) \(.conclusion)\"" | head -1)
  echo "$run" | grep -q "completed" && break; sleep 20
done
echo "배포 실행: $run"
id=$(echo "$run" | awk '{print $1}')
[ -z "$id" ] && { echo "배포 실행을 찾지 못함"; exit 1; }
# 겪은 일: GitHub 이 잠깐 멎은 사이 만든 실행은 잡 없이 queued 로 남는다(취소하려 하면 "completed" 라고 거절).
# 그때는 스모크 실패가 아니다 — main 에 새 커밋이 들어가면 새 배포 실행이 생긴다. 새 커밋의 sha 로 다시 확인한다.
if ! echo "$run" | grep -q "completed"; then
  echo "배포 실행이 끝나지 않았다(40분) — 잡: $(gh api "repos/$R/actions/runs/$id/jobs" --jq .total_count)개. 실행이 시작되지 않았으면 새 커밋으로 새 실행을 만든다."
  exit 3
fi
gh run view "$id" -R $R --json jobs -q '.jobs[] | "  \(.name) \(.conclusion)"'
smoke=$(gh run view "$id" -R $R --json jobs -q '.jobs[] | select(.name|test("'"$SM"'";"i")) | "\(.databaseId) \(.conclusion)"' | head -1)
if [ "$(echo "$smoke" | awk '{print $2}')" != "success" ]; then
  job=$(echo "$smoke" | awk '{print $1}')
  echo "스모크 실패 → 자동 롤백을 켜 두었다면 이 실행이 배포 전 이미지로 되돌렸다."
  # 원인 가르기: 브라우저 설치(apt · DNS)에서 죽었으면 인프라, 시험 단계면 화면 결함
  log=$(gh api "repos/$R/actions/jobs/$job/logs" 2>/dev/null || true)
  if echo "$log" | grep -q 'Failed to install browsers'; then
    echo "원인: Playwright 브라우저 설치 실패(apt · DNS) — 코드 문제 아님. 나아지면 gh run rerun $id -R $R (실행 전체)"
  else
    echo "원인: 스모크 시험 실패 — 로그: gh api repos/$R/actions/jobs/$job/logs"
  fi
  exit 2
fi
# 문자열은 첫 번들에 없고 화면별 조각(lazy chunk)에 있을 수 있다 — 첫 번들이 가리키는 조각까지 뒤진다.
found() {
  local tmp; tmp=$(mktemp -d)
  curl -s -A "$UA" "$U/$1" -o "$tmp/main.js"
  grep -oE '[A-Za-z0-9_.-]+-[A-Za-z0-9_-]{8}\.js' "$tmp/main.js" | sort -u |
    xargs -P 16 -I{} curl -s -A "$UA" "$U/assets/{}" -o "$tmp/c_{}"
  grep -lF -- "$NEEDLE" "$tmp"/* 2>/dev/null | wc -l | tr -d ' '
  rm -rf "$tmp"
}
for i in $(seq 1 30); do
  cur=$(bundle); [ -n "$NEEDLE" ] || break
  n=$(found "$cur")
  [ "$n" -gt 0 ] && break; sleep 20
done
echo "운영 번들: $cur"
[ -n "$NEEDLE" ] && echo "번들(조각 포함)에 '$NEEDLE' 이 든 파일: $n"
exit 0
