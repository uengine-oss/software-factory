# ODA Component CRD anatomy

The `Component` custom resource (`oda.tmforum.org/v1`) is the single declaration the developer
writes. The Canvas operators read it and produce everything else (ExposedAPI resources, Istio
VirtualServices, Keycloak clients/roles).

A component has three **functional blocks**. Declare only what your app provides.

```yaml
apiVersion: oda.tmforum.org/v1
kind: Component
metadata:
  name: {release}-{componentName}
  labels:
    oda.tmforum.org/componentName: {release}-{componentName}   # REQUIRED label
spec:
  componentMetadata:
    id: TMFC622                 # a TMF component id (or your own)
    name: {componentName}
    functionalBlock: CoreCommerce
    publicationDate: 2026-01-01T00:00:00.000Z
    status: specified
    version: "1.0.0"
    description: "..."
    maintainers: [{name: ..., email: ...}]
    owners:      [{name: ..., email: ...}]

  # 1) coreFunction — the business API(s) the component exposes
  coreFunction:
    exposedAPIs:
      - name: {apiName}
        specification:                       # one or more OpenAPI/Swagger URLs
          - url: "https://.../TMF622-ProductOrdering-v4.0.0.swagger.json"
        implementation: {release}-impl       # MUST equal the backing Service name (chart-template uses {release}-impl)
        apiType: openapi
        path: /{release}-{componentName}/tmf-api/productOrderingManagement/v4
        developerUI: /{release}-{componentName}/.../docs   # optional
        port: 8080
    dependentAPIs: []                         # APIs this component consumes (optional)

  eventNotification:
    publishedEvents: []
    subscribedEvents: []

  # 2) managementFunction — operations/observability (metrics, etc.)
  managementFunction:
    exposedAPIs:
      - name: metrics
        apiType: prometheus
        implementation: {release}-impl
        path: /{release}-{componentName}/metrics
        port: 8080

  # 3) securityFunction — drives identity/Keycloak integration
  securityFunction:
    canvasSystemRole: Admin                   # role mirrored into Keycloak
    exposedAPIs:
      - name: partyrole                       # TMF669 Party Role (or TMF672 permissions)
        specification:
          - url: "https://.../TMF669-PartyRole-v4.0.0.swagger.json"
        implementation: {release}-impl
        apiType: openapi
        path: /{release}-{componentName}/tmf-api/partyRoleManagement/v4
        port: 8080
```

## The connection rules (get these right or it won't route)

| Field | Meaning |
|---|---|
| `implementation` | The **Kubernetes Service name** that receives traffic for this API. |
| `path` | The ingress path. Must match what the app actually serves (app context-path). |
| `port` | The Service port (and the app's container port). |
| `apiType` | `openapi` for REST, `prometheus` for metrics. |
| `securityFunction` present | Causes the Canvas to create an `IdentityConfig` and register with Keycloak. |
| `oda.tmforum.org/componentName` label | Required on the Component (and used on its Service/Deployment). |

## How the Canvas reacts

1. `component-operator` reads the Component → creates one `ExposedAPI` CR per exposedAPI and an `IdentityConfig` CR from `securityFunction`.
2. `api-operator-istio` reads each `ExposedAPI` → creates an Istio `VirtualService` routing `path` → `implementation:port`, and marks `status.implementation.ready=true` when the impl Service has endpoints.
3. `identityconfig-operator-keycloak` reads `IdentityConfig` → creates the Keycloak client + role and registers a listener on the security API `/hub`.
4. The Component `status.summary/status.deployment_status` becomes `Complete` once all of the above succeed.
