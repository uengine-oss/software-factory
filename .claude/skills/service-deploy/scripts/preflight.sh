#!/bin/bash
# 배포 전 현재 상태를 읽기만 한다. 푸시·수정·fetch 를 하지 않는다.
# 사용법: preflight.sh
#   설정은 이 스킬 폴더의 deploy.conf (deploy.conf.example 을 복사해 채운다). DEPLOY_CONF=<경로> 로 바꿀 수 있다.
# 필요: gh(로그인), git
set -u
conf=${DEPLOY_CONF:-$(cd "$(dirname "$0")/.." && pwd)/deploy.conf}
[ -f "$conf" ] || { echo "설정이 없습니다: $conf (deploy.conf.example 을 복사해 채우세요)"; exit 2; }
# shellcheck disable=SC1090
. "$conf"
: "${ORG:?deploy.conf 에 ORG 가 없습니다}" "${DEPLOY_REPO:?deploy.conf 에 DEPLOY_REPO 가 없습니다}"
case "$ORG$DEPLOY_REPO" in *'<'*) echo "deploy.conf 에 아직 <...> 자리표시자가 남아 있습니다"; exit 2 ;; esac
K8S=$ORG/$DEPLOY_REPO

command -v gh >/dev/null || { echo "gh 가 없습니다"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "gh 로그인이 필요합니다"; exit 1; }

echo "== 로컬 저장소 =="
printf '%s\n' "${LOCAL:-}" | while IFS=: read -r name path; do
  [ -n "$name" ] || continue
  if [ ! -d "$path/.git" ] && [ ! -f "$path/.git" ]; then echo "  $name: 없음 ($path)"; continue; fi
  branch=$(git -C "$path" rev-parse --abbrev-ref HEAD)
  counts=$(git -C "$path" rev-list --left-right --count "@{u}...HEAD" 2>/dev/null | awk '{print "뒤 "$1" 앞 "$2}')
  dirty=$(git -C "$path" status --porcelain | wc -l | tr -d ' ')
  echo "  $name: $branch ${counts:-추적 브랜치 없음}, 변경 $dirty"
done

echo "== 운영 태그와 기본 브랜치의 차이 =="
printf '%s\n' "${SERVICES:-}" | while read -r repo file match; do
  [ -n "$repo" ] || continue
  yaml=$(gh api "repos/$K8S/contents/$file" --jq .content 2>/dev/null | base64 -d)
  tag=$(printf '%s\n' "$yaml" | grep -E '^\s*image:' | grep -F "$match" | head -1 | sed -E 's/.*:([^:]+)$/\1/')
  branch=$(gh api "repos/$ORG/$repo" --jq .default_branch 2>/dev/null)
  if [ -z "$tag" ] || [ -z "$branch" ]; then echo "  $file: 확인 못 함"; continue; fi
  behind=$(gh api "repos/$ORG/$repo/compare/$tag...$branch" --jq .ahead_by 2>/dev/null)
  echo "  $(basename "$file" .yaml): $tag, $repo/$branch 가 ${behind:-?}커밋 앞섬"
done

echo "== 최근 배포 실행 =="
for spec in ${WORKFLOWS:-}; do
  repo=${spec%%:*}; wf=${spec##*:}
  line=$(gh run list -R "$ORG/$repo" --workflow "$wf" -L 3 --json conclusion,status,createdAt \
    --jq 'map((.conclusion // .status) + " " + (.createdAt | .[0:10])) | join(", ")' 2>/dev/null)
  echo "  $repo: ${line:-확인 못 함}"
done

echo "== 이미지 공개 여부 =="
for image in ${IMAGES:-}; do
  echo "  $image: $(gh api "/orgs/$ORG/packages/container/$image" --jq .visibility 2>/dev/null || echo '확인 못 함')"
done

if [ -n "${SECRET_REPO:-}" ]; then
  echo "== $SECRET_REPO 저장소 Secret 이름 =="
  gh secret list -R "$ORG/$SECRET_REPO" --json name --jq '.[].name' 2>/dev/null | sed 's/^/  /'
fi

echo "== 운영 DB 적용 상태 =="
echo "  사람에게 조회를 부탁한다: ${MIGRATIONS_QUERY:-select name from <migrations_table> order by 1;}"
