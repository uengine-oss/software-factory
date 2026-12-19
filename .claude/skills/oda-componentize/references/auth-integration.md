# Keycloak authentication integration

The ODA Canvas integrates a component into the identity platform automatically — but only if the
component's `securityFunction` is declared AND the security API implements a TMF event `/hub`.

## What the identityconfig operator does

When an `IdentityConfig` resource appears (created by the component operator from your
`securityFunction`), `identityconfig-operator-keycloak`:

1. Creates a Keycloak **client** named `{release}-{componentName}`.
2. Creates the **role** named by `canvasSystemRole` (e.g. `Admin`) and assigns it to the canvassystem client.
3. **Registers a listener** by POSTing to the security API's hub:
   ```
   POST http://{implementation}.{namespace}.svc.cluster.local:{port}{path}/hub
   Body: {"callback": "http://idlistkey.canvas:5000/listener"}
   ```
   For a TMF669 partyRole API, `{path}` is the partyRole path, so it hits `.../partyRoleManagement/v4/hub`.
   For a TMF672 permissionSpecificationSet API, the payload also includes `"@type": "Hub"`.

## ⭐ The mandatory `/hub` endpoint

Your security API **must** accept `POST .../hub` and return `201 Created`. If it returns 404, the
operator logs `Could not register listener for partyRoleAPI. Will retry.` and after 5 retries the
handler fails **permanently** — the component never reaches `Complete`.

Minimal implementation (any framework): accept the JSON body, store it, return 201 with an `id`/`href`.

```java
// Spring example, under @RequestMapping("/tmf-api/partyRoleManagement/v4")
@PostMapping("/hub")
public ResponseEntity<Map<String,Object>> registerHub(@RequestBody Map<String,Object> hub) {
    hub.put("id", "1");
    return ResponseEntity.status(201).body(hub);
}
```

## Re-triggering after a permanent failure

If you fixed `/hub` and redeployed but the operator already gave up (exceeded retries), it will not
retry until the resource changes. Re-trigger **only your component** (do NOT restart the shared
operator — that disrupts every component and is usually disallowed):

```bash
kubectl annotate identityconfig -n components {release}-{componentName} \
  oda.tmforum.org/retrigger="$(date +%s)" --overwrite
```

Within ~20s:
```bash
kubectl get identityconfig -n components {release}-{componentName} -o jsonpath='{.status.identityConfig}'
# {"identityProvider":"Keycloak","listenerRegistered":true}
```

## Verifying in Keycloak

```bash
kubectl logs -n canvas deploy/identityconfig-operator-keycloak \
  -c identityconfig-operator-keycloak --tail=80 | grep {componentName}
# Client ... created / Keycloak role Admin created / Successfully registered listener for partyRoleAPI
```
