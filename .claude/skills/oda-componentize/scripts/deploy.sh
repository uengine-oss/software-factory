#!/usr/bin/env bash
# Build the project image, load it into the Kind cluster, and helm-install the ODA Component.
# Usage: deploy.sh <project-dir> <chart-dir> <release> [namespace] [cluster] [image:tag]
set -euo pipefail

PROJECT_DIR="${1:?project dir}"
CHART_DIR="${2:?chart dir}"
RELEASE="${3:?release name}"
NS="${4:-components}"
CLUSTER="${5:-oda-canvas}"
IMAGE="${6:-}"

if [ -z "$IMAGE" ]; then
  REPO="$(awk '/repository:/{print $2; exit}' "$CHART_DIR/values.yaml")"
  TAG="$(awk '/^[[:space:]]*tag:/{gsub(/"/,"",$2); print $2; exit}' "$CHART_DIR/values.yaml")"
  IMAGE="${REPO}:${TAG}"
fi

echo "==> Building image $IMAGE from $PROJECT_DIR"
docker build -t "$IMAGE" "$PROJECT_DIR"

echo "==> Loading $IMAGE into kind cluster $CLUSTER"
kind load docker-image "$IMAGE" --name "$CLUSTER"

echo "==> Installing/upgrading release $RELEASE in namespace $NS"
helm upgrade --install "$RELEASE" "$CHART_DIR" -n "$NS"

NAME="$(awk '/^[[:space:]]*name:/{print $2; exit}' "$CHART_DIR/values.yaml")"
COMPONENT="${RELEASE}-${NAME}"
echo "==> Waiting for component $COMPONENT to reach Complete (up to ~3 min)"
for i in $(seq 1 36); do
  ST="$(kubectl get component "$COMPONENT" -n "$NS" -o jsonpath='{.status.summary/status.deployment_status}' 2>/dev/null || true)"
  echo "    [$i] deployment_status=${ST:-<none>}"
  [ "$ST" = "Complete" ] && { echo "==> Component is Complete"; exit 0; }
  sleep 5
done
echo "!! Component did not reach Complete. See scripts/verify.sh and references/troubleshooting.md" >&2
exit 1
