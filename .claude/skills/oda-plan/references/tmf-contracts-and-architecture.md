# TMF Contracts & ODA Architecture (for `/oda-plan`)

`/oda-plan` produces two things spec-kit's plan does not specialize: the
**interface contracts** (from TMF Open APIs) and the **architecture**
(from the ODA Component / Canvas model).

## A. Interface contracts → `contracts/`

1. **Baseline from TMF.** For each interface the feature exposes/consumes, start
   from the TMF Open API named in the conformance report (knowledge map §2).
   If vendored locally (`repo/source/tmf-services/<TMF…>/api/*.oas.yaml`),
   reference that file. Otherwise reference the canonical TMF spec id+version.
2. **Contract files.** Write one contract per API into `contracts/`:
   - `contracts/<tmfId>-<name>.md` — the operations used (verb + path +
     request/response refs to SID entities), each tagged REUSE / EXTEND / NEW.
   - For EXTEND/NEW, include the **additive** OpenAPI fragment only (added
     optional fields, new optional params, or new endpoints) — never a rewrite
     of the standard operation. Keep the base contract intact.
3. **Map to ODA exposed APIs.** Each contract maps to an `exposedAPIs` entry in
   the Component CRD with `apiType: openapi`, a `specification` URL, and a
   `path` of the form `/{release}-{componentName}/tmf-api/<area>/v<n>`.

## B. Architecture → ODA Component model

Read `$CLAUDE_PROJECT_DIR/.claude/skills/oda-componentize/references/component-crd.md`. The plan's
architecture section maps the feature onto the **three functional blocks**:

- **coreFunction** — the business TMF API(s) the component exposes + any
  `dependentAPIs` it consumes from other components.
- **managementFunction** — metrics/observability (TMF628-style `prometheus`
  exposed API at `/metrics`).
- **securityFunction** — identity/Keycloak integration; the mandatory
  TMF669/TMF672 security API and the `/hub` listener endpoint.
- **eventNotification** — `publishedEvents` / `subscribedEvents` (TMF688) if the
  feature is event-driven (see UC004 / UC008).

Also decide which **Canvas operators** participate (knowledge map §5): Component
Lifecycle, API Management (UC003), Event Management (UC004/UC008), Identity
Config (UC005/UC009/UC010), Observability (UC006/UC011/UC012), Secrets (UC014).

## C. `plan.md` ODA architecture section format

```markdown
## ★ ODA Architecture

### Component shape
| Block | Exposed/Dependent API | TMF | apiType | path |
|---|---|---|---|---|
| coreFunction | productOrdering | TMF622 v4 | openapi | /{rel}-{name}/tmf-api/productOrderingManagement/v4 |
| managementFunction | metrics | TMF628 | prometheus | /{rel}-{name}/metrics |
| securityFunction | partyrole | TMF669 | openapi | /{rel}-{name}/tmf-api/partyRoleManagement/v4 |

### Canvas operators involved
- API Management (UC003) — exposes the core API …
- Identity Config (UC005/UC009) — Keycloak client + /hub listener …

### Events (if any)
- Published: <event> (TMF688) — UC004
- Subscribed: <event> — UC008

### Conformance carry-over
Restate the gate result from oda-conformance.md; update the interface/data-model
rows now that contracts and data-model are concrete.
```

## D. Verification plan (BDD)

`/oda-specify` already produced real `.feature` files in
`specs/NNN-<slug>/features/` (ODA feature-kit dialect). The plan does **not**
re-author them — it:
- references those existing `UCxxx-Fyyy-*.feature` files as the verification
  contract for the design;
- maps each scenario's exposed-API calls to the `exposedAPIs` paths defined in
  §C (so the BDD steps hit the right Canvas routes);
- lists any **new step-definitions** the features need beyond
  `repo/feature-definition-and-test-kit/features/step-definition/`;
- notes where the feature files will be copied/registered into the project's
  feature kit for execution.
Downstream, `/oda-componentize` deploys the component and runs the suite.
</content>
