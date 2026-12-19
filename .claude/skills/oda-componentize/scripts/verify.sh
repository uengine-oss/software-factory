#!/usr/bin/env bash
# Machine-checkable verification of an ODA Component's lifecycle state.
# Usage: verify.sh <component-name> [namespace]
# Exits non-zero if any check fails. Prints a PASS/FAIL line per check.
set -uo pipefail

COMPONENT="${1:?component name e.g. myrelease-mycomponent}"
NS="${2:-components}"
fail=0

check() {  # check "label" "actual" "expected"
  if [ "$2" = "$3" ]; then echo "PASS  $1 ($2)"; else echo "FAIL  $1 (got '$2', want '$3')"; fail=1; fi
}

# NOTE: 'summary/status' is a LITERAL status key on the Component CRD (the slash is part of the key name), not a path separator.
ST="$(kubectl get component "$COMPONENT" -n "$NS" -o jsonpath='{.status.summary/status.deployment_status}' 2>/dev/null)"
check "component deployment_status=Complete" "$ST" "Complete"

PROV="$(kubectl get identityconfig "$COMPONENT" -n "$NS" -o jsonpath='{.status.identityConfig.identityProvider}' 2>/dev/null)"
check "identity provider=Keycloak" "$PROV" "Keycloak"

REG="$(kubectl get identityconfig "$COMPONENT" -n "$NS" -o jsonpath='{.status.identityConfig.listenerRegistered}' 2>/dev/null)"
check "security listener registered=true" "$REG" "true"

# Every ExposedAPI belonging to the component must be implementation-ready.
APIS="$(kubectl get exposedapi -n "$NS" -l oda.tmforum.org/componentName="$COMPONENT" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null)"
if [ -z "$APIS" ]; then echo "FAIL  no ExposedAPIs found for $COMPONENT"; fail=1; fi
for a in $APIS; do
  R="$(kubectl get exposedapi "$a" -n "$NS" -o jsonpath='{.status.implementation.ready}' 2>/dev/null)"
  check "exposedapi $a ready=true" "$R" "true"
done

echo "----"
[ "$fail" -eq 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $fail
