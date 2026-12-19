---
name: oda-componentize
description: Wrap an existing REST API project (any language — Spring Boot, Node, Python, Go) as a TM Forum ODA Component, deploy it to an ODA Canvas on a Kind/Kubernetes cluster, integrate it into the Canvas Keycloak authentication system, and validate the full lifecycle with BDD tests. Use this skill WHENEVER the user wants to turn a project/folder/app into an ODA Component, "ODA로 포장/컴포넌트화", onboard a service onto the ODA Canvas, expose an API through the Canvas, register a component with Keycloak/identity, or run lifecycle/BDD verification of an ODA component — even if they only point at a project folder and say "make this an ODA component" without naming each step.
---

# ODA Componentize

Turn an arbitrary REST API project into a fully working **TM Forum ODA Component** running on an **ODA Canvas**, integrated with **Keycloak**, and verified by **BDD**.

This skill generalizes the proven workflow in `order-management-tutorial/TUTORIAL.md`. Follow the phases in order; each ends with a concrete, checkable success criterion.

## When you are invoked

The user gives you a **project folder** (a REST API app) and wants it onboarded onto the ODA Canvas. Your end state: `kubectl get component -n components <name>` shows `Complete`, the Canvas created an ExposedAPI per functional block, `identityConfig` shows `listenerRegistered: true`, and a BDD suite passes.

## Phase 0 — Discover the environment and the project

Run these checks first; do not assume.

```bash
kind get clusters                              # an ODA Canvas cluster must exist
kubectl get crd | grep oda.tmforum.org         # components / exposedapis / identityconfigs
kubectl get pods -n canvas | grep -E "keycloak|component-operator|api-operator|identityconfig"
kubectl get ns | grep -E "components"          # target namespace (istio-injection=enabled)
kubectl get svc -n istio-ingress               # ingress LoadBalancer IP
```

Inspect the user's project to determine:
- **Language/build** (Maven/Gradle/npm/pip/go) and whether a `Dockerfile` exists.
- **The HTTP port** the app listens on.
- **Whether the app can serve under a path prefix.** This is critical — see Phase 2.
- **What its core business API path should be** (map onto a TMF API when reasonable, e.g. TMF622 ordering, TMF620 catalog; otherwise keep the app's own path).

Read `references/component-crd.md` for the Component CRD anatomy before writing the chart.

## Phase 1 — Containerize and load the image

If no Dockerfile exists, create a minimal multi-stage one appropriate to the language. Then:

```bash
docker build -t <image>:<tag> <project-dir>
kind load docker-image <image>:<tag> --name <cluster>     # Kind does not share host Docker
```

Use `imagePullPolicy: IfNotPresent` in the chart so the loaded image is used (no external registry pull).

Success: `docker exec <cluster>-control-plane crictl images | grep <image>`.

## Phase 2 — The path-prefix rule (the #1 cause of breakage)

The Canvas exposes every component API under `/{release}-{componentName}/...` and **Istio does not rewrite the path**. The app must therefore serve that exact prefix. Wire the prefix via an env var the Canvas injects:

- Spring Boot: `server.servlet.context-path: ${COMPONENT_PREFIX:}`
- Express/Node: mount the router under `process.env.COMPONENT_PREFIX`
- FastAPI: `FastAPI(root_path=os.environ.get("COMPONENT_PREFIX",""))`

The Deployment sets `COMPONENT_PREFIX=/{release}-{componentName}`. If the app cannot serve a prefix, you must add a reverse-proxy/rewrite — flag this to the user.

## Phase 3 — Generate the ODA Component Helm chart

Copy `assets/chart-template/` and fill the placeholders. The chart has four templates:
- `component-*.yaml` — the **Component CRD** declaring `coreFunction`, `managementFunction`, `securityFunction` (read `references/component-crd.md`).
- `deployment-*.yaml` — runs the image, injects `COMPONENT_PREFIX`, sets probes.
- `service-*.yaml` — NodePort Service named exactly as the `implementation` field; port name must start with `http-`.
- `job-roleinitialization.yaml` — optional Admin-role seed (disabled by default).

The `securityFunction` block is what pulls the component into the auth system. **The app's security API must expose a TMF669-style `/hub` endpoint** — read `references/auth-integration.md`; this is mandatory and easy to miss.

Validate before deploying:
```bash
helm lint <chart>
helm template <release> <chart> --show-only templates/component-<name>.yaml
```

## Phase 4 — Deploy and watch the lifecycle

```bash
helm install <release> <chart> -n components
```

Watch the operators reconcile:
```bash
kubectl get component   -n components <release>-<name>
kubectl get exposedapis -n components | grep <release>
kubectl get identityconfig -n components | grep <release>
kubectl get virtualservice -n components | grep <release>   # api-operator-istio output
```

Expect one ExposedAPI per functional block, each `IMPLEMENTATION_READY=true`. Status passes through `In-Progress-IDConfOp` until auth completes.

## Phase 5 — Keycloak authentication integration

The `identityconfig-operator-keycloak` reads `securityFunction` and automatically creates a Keycloak client, creates+assigns the `canvasSystemRole`, and registers a listener on the security API's `/hub`. Confirm:

```bash
kubectl get identityconfig -n components <release>-<name> -o jsonpath='{.status.identityConfig}'
# => {"identityProvider":"Keycloak","listenerRegistered":true}
kubectl get component -n components <release>-<name>     # DEPLOYMENT_STATUS: Complete
```

If listener registration failed (404 on `/hub`) and then exceeded retries, fix the app's `/hub`, redeploy, then **re-trigger only your component** (never restart the shared operator):
```bash
kubectl annotate identityconfig -n components <release>-<name> oda.tmforum.org/retrigger="$(date +%s)" --overwrite
```
See `references/auth-integration.md` and `references/troubleshooting.md`.

## Phase 6 — Validate APIs and run BDD

Direct service call (most reliable; ingress→upstream may 503 in sidecar-less Kind — see troubleshooting):
```bash
kubectl port-forward -n components svc/<release>-impl 18080:8080 &
curl -s http://localhost:18080/<release>-<name>/<core-path> ...
```

Copy `assets/bdd-template/` next to the project. **The BDD steps are configured by ENV VARS in `run-bdd.sh`, not by editing the `.feature` file** — set `RELEASE`, `NAME`, `CORE_API`, `METRICS_API`, `CORE_PATH`, `METRICS_PATH` at the top of `run-bdd.sh`. Note the Canvas appends a version suffix to openapi ExposedAPIs (e.g. `…-customermanagement-v4`); discover exact names with:
```bash
kubectl get exposedapi -n components -l oda.tmforum.org/componentName=<release>-<name>
```
Then:
```bash
cd bdd && bash run-bdd.sh
```
The suite checks: deployment `Complete`, every ExposedAPI ready, Keycloak `listenerRegistered`, and the core/management/security APIs responding. All scenarios must pass.

## Phase 7 — Report

Summarize for the user: image+tag, release/namespace, the three exposed API URLs, identity status, and BDD pass count. Offer cleanup: `helm uninstall <release> -n components`.

## Reference files

- `references/component-crd.md` — Component CRD anatomy, the three functional blocks, field-by-field meaning.
- `references/auth-integration.md` — how Keycloak integration works and the mandatory `/hub` endpoint.
- `references/troubleshooting.md` — the known failure modes and fixes (table).

## Asset templates

- `assets/chart-template/` — parameterized ODA Component Helm chart.
- `assets/bdd-template/` — cucumber-js lifecycle BDD suite + `run-bdd.sh`.

## Helper scripts

- `scripts/deploy.sh` — build → kind load → helm install → wait for Complete.
- `scripts/verify.sh` — assert component/exposedapi/identityconfig states (machine-checkable).
