#!/usr/bin/env bash
# Generic ODA Component BDD runner. Port-forwards the implementation service, runs cucumber, cleans up.
#
# CONFIGURE THESE for your component (override via env or edit the defaults below).
# NOTE: the BDD steps read configuration from ENV VARS, not from the .feature file — set them here.
set -euo pipefail

NS="${COMPONENT_NAMESPACE:-components}"
RELEASE="${RELEASE:-myrelease}"
NAME="${NAME:-mycomponent}"
COMPONENT="${COMPONENT_NAME:-${RELEASE}-${NAME}}"
IMPL_SERVICE="${IMPL_SERVICE:-${RELEASE}-impl}"        # chart-template Service is {release}-impl
LOCAL_PORT="${LOCAL_PORT:-18080}"
PORT="${CONTAINER_PORT:-8080}"

# ExposedAPI resource names — the Canvas appends a version suffix (e.g. -v4) to openapi APIs.
# Discover the exact names with: kubectl get exposedapi -n <ns> -l oda.tmforum.org/componentName=<component>
CORE_API="${CORE_API:-${COMPONENT}-mycoreapi-v4}"
METRICS_API="${METRICS_API:-${COMPONENT}-metrics}"
# HTTP paths (appended after the component prefix) used by the API scenarios.
CORE_PATH="${CORE_PATH:-/tmf-api/productOrderingManagement/v4/productOrder}"
METRICS_PATH="${METRICS_PATH:-/metrics}"

cd "$(dirname "$0")"
[ -d node_modules ] || npm install --silent

echo "==> Port-forwarding svc/${IMPL_SERVICE} -> localhost:${LOCAL_PORT}"
kubectl port-forward -n "$NS" "svc/${IMPL_SERVICE}" "${LOCAL_PORT}:${PORT}" > /tmp/bdd-pf.log 2>&1 &
PF_PID=$!
trap 'kill $PF_PID 2>/dev/null || true' EXIT

for i in $(seq 1 20); do
  curl -s -o /dev/null "http://localhost:${LOCAL_PORT}/${COMPONENT}${METRICS_PATH}" && break || sleep 1
done

# Export everything the steps read.
export BASE_URL="http://localhost:${LOCAL_PORT}/${COMPONENT}"
export COMPONENT_NAMESPACE="$NS"
export COMPONENT_NAME="$COMPONENT"
export CORE_API METRICS_API CORE_PATH METRICS_PATH

echo "==> Running cucumber against ${BASE_URL} (CORE_API=${CORE_API})"
npx cucumber-js
