# Troubleshooting ODA componentization

| Symptom | Root cause | Fix |
|---|---|---|
| `identityConfig`: `Could not register listener for partyRoleAPI` | App has no `/hub` endpoint → 404 | Add `POST /hub` returning 201 to the security API; rebuild + redeploy. See `auth-integration.md`. |
| Auth still not integrated after redeploy | kopf exceeded 5 retries → "permanently failed" | `kubectl annotate identityconfig ... oda.tmforum.org/retrigger="$(date +%s)" --overwrite` (only your resource). |
| Component stuck at `In-Progress-IDConfOp` | securityFunction registration incomplete | Check the two rows above. |
| `kubectl get pods -l oda.tmforum.org/componentName=...` finds nothing | Pod template labels use `impl=...`, not the componentName label | `kubectl get pods -n components -l impl={release}-impl` |
| ImagePullBackOff after `kind load` | `imagePullPolicy: Always` pulls from a registry | Set `imagePullPolicy: IfNotPresent`. |
| ExposedAPI never `IMPLEMENTATION_READY=true` | impl Service has no endpoints (app not Ready) | Check startup/readiness probe paths include the component prefix; `kubectl describe deploy {release}-impl`. |
| API 404 through ingress but 200 on direct service call | App not serving the component path prefix | Ensure the app honors `COMPONENT_PREFIX` (context-path/root_path). |
| `503 upstream connect error` via the ingress LB IP / port-forward to gateway | gateway→upstream connection fails for sidecar-less workloads in some Kind setups; affects ALL components incl. references | Validate via direct `port-forward` to the implementation Service. Mesh wiring is an environment concern, not a component defect. |
| `helm install` rejected by webhook | Component CRD schema mismatch | `helm template ... --show-only templates/component-*.yaml` and compare to `component-crd.md`. |

## Useful one-liners

```bash
# Full lifecycle snapshot
kubectl get component,exposedapis,identityconfig,virtualservice -n components | grep {release}

# Why is the component not Complete?
kubectl get identityconfig -n components {release}-{name} -o jsonpath='{.status.kopf.progress}'; echo

# Operator logs for this component
kubectl logs -n canvas deploy/identityconfig-operator-keycloak \
  -c identityconfig-operator-keycloak --tail=120 | grep {name}
```
