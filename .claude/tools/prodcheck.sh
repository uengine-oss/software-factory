#!/bin/bash
# prodcheck.sh <sha7> <string>...
#   Waits until the deploy of <sha7> has really reached production, then greps the production web bundle
#   for strings that exist only in this change. Read-only: it never pushes, edits or restarts anything.
#
#   1. waits for the app repository's deploy workflow run for that commit (gh run watch)
#   2. waits for the GitOps repository's manifest to carry that sha in its image tag (Argo CD applies it)
#   3. fetches <PROD_URL>/ and its JS assets until every string is found (or ~20 minutes pass)
#
# Settings (env; see install/env.example). All are required — the script stops if one is unset:
#   PROD_URL          production page that serves the bundle, e.g. https://<YOUR_DOMAIN>/<prefix>   (<YOUR_PROD_URL>)
#   APP_REPO          <YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO>   (비우면 PRODUCT_REPO)
#   DEPLOY_REPO       <YOUR_GITHUB_ORG>/<YOUR_DEPLOY_REPO>    (GitOps repository Argo CD watches)
#   DEPLOY_MANIFEST   path of the manifest in DEPLOY_REPO, e.g. deployments/<app>.yaml
#   IMAGE_RE          extended regex for the image names in that manifest, e.g. <app>-(web|server)
#   DEPLOY_WORKFLOW   (optional) workflow file name of the deploy run, e.g. deploy.yml
#
# Example:
#   PROD_URL=https://app.example.com/app APP_REPO=acme/acme-app DEPLOY_REPO=acme/acme-k8s \
#   DEPLOY_MANIFEST=deployments/acme-app.yaml IMAGE_RE='acme-app-(web|server)' \
#   bash "$CLAUDE_PROJECT_DIR/.claude/tools/prodcheck.sh" 1a2b3c4 '새 버튼 이름'
set -u
[ $# -ge 2 ] || { echo "usage: prodcheck.sh <sha7> <string>..." >&2; exit 2; }
APP_REPO=${APP_REPO:-${PRODUCT_REPO:-}}   # 비우면 .env 의 PRODUCT_REPO
for v in PROD_URL APP_REPO DEPLOY_REPO DEPLOY_MANIFEST IMAGE_RE; do
  [ -n "${!v:-}" ] || { echo "prodcheck: set $v (see the header of this script)" >&2; exit 2; }
  case "${!v}" in *'<'*) echo "prodcheck: $v still holds a <placeholder>" >&2; exit 2 ;; esac
done
SHA=$1; shift
B=${PROD_URL%/}
GREP=$(command -v ggrep || echo /usr/bin/grep)

RUN=""
if [ -n "${DEPLOY_WORKFLOW:-}" ]; then
  RUN=$(gh run list -R "$APP_REPO" --workflow "$DEPLOY_WORKFLOW" --limit 5 --json databaseId,headSha -q ".[] | select(.headSha|startswith(\"$SHA\")) | .databaseId" 2>/dev/null | head -1)
fi
[ -z "$RUN" ] && RUN=$(gh run list -R "$APP_REPO" --limit 8 --json databaseId,headSha,name -q ".[] | select(.headSha|startswith(\"$SHA\")) | select(.name|test(\"deploy\")) | .databaseId" | head -1)
echo "run ${RUN:-(not found)}"
if [ -n "$RUN" ]; then gh run watch "$RUN" -R "$APP_REPO" --exit-status --interval 45 >/dev/null 2>&1; echo "run exit $?"; fi

T=""
for _ in $(seq 1 40); do
  T=$(gh api "repos/$DEPLOY_REPO/contents/$DEPLOY_MANIFEST" -q .content 2>/dev/null | base64 -d 2>/dev/null | $GREP -o -E "${IMAGE_RE}:[A-Za-z0-9._-]+" | sort -u | tr '\n' ' ')
  echo "$T" | $GREP -q "$SHA" && break; sleep 30
done; echo "gitops: $T"

for _ in $(seq 1 40); do
  idx=$(curl -s "$B/" | $GREP -o -E 'assets/[A-Za-z0-9_.-]+\.js' | sort -u)
  all=""; for a in $idx; do all="$all $a $(curl -s "$B/$a" | $GREP -o -E 'assets/[A-Za-z0-9_.-]+\.js|[A-Za-z0-9_-]+-[A-Za-z0-9_-]{8}\.js' | sort -u)"; done
  # (the minifier writes string literals as `…` template strings: a "…" in the search also matches as `…`)
  ok=1
  for s in "$@"; do
    alt=${s//\"/\`}; found=0
    for a in $(echo $all | tr ' ' '\n' | sed 's#^\([^a]\)#assets/\1#' | sort -u); do
      body=$(curl -s "$B/$a")
      { printf %s "$body" | $GREP -q -F -- "$s" || printf %s "$body" | $GREP -q -F -- "$alt"; } && { found=1; break; }
    done
    [ $found = 1 ] || ok=0
  done
  [ $ok = 1 ] && { echo "bundle has: $*"; exit 0; }; sleep 30
done; echo "bundle check timed out"; exit 1
