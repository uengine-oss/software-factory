# ODA / TM Forum Knowledge Map

This is the catalogue of **ODA standards already captured as local knowledge**.
Both `/oda-specify` and `/oda-plan` ground their output in these sources. Always
reuse what is here *before* inventing anything new — that is the whole point of
spec-driven development on top of a standard.

## 0. Locating the knowledge base

The standards live under a single **knowledge root**. Resolve it in this order
and stop at the first hit:

1. `$ODA_KNOWLEDGE_ROOT` environment variable, if set.
2. Walk up from the current working directory looking for a directory that
   contains **both** `sid/` and `repo/usecase-library/`.
3. Fall back to `<YOUR_WORKSPACE>/oda-canvas` (wherever you cloned the ODA Canvas knowledge base).

Verify with: `test -d "<root>/sid" && test -d "<root>/repo/usecase-library"`.
If none resolves, tell the user the knowledge base was not found and ask for the
path — do **not** silently proceed without the standards, that defeats the skill.

All paths below are relative to the resolved `<root>`.

## 1. TM Forum SID / Information Framework (the data/domain model)

> Standard: **SID / Information Framework (GB922)**. 1099 entities, draft-07
> JSON-Schema form of the TMF Open API data model.

- `sid/README.md` — index + domain table.
- `sid/OVERVIEW.md` — Mermaid class diagrams + DDD stereotypes (aggregate root /
  entity / value object / reference / enumeration) + cross-domain map.
- `sid/markdown/<Domain>.md` — human-readable data dictionary per domain.
- `sid/json/<Domain>.json` — normalized machine-readable entity definitions.
- `sid/json/_index.json` — flat index of every entity (name, domain, kind, parents).

**Domains**: Analytics, Common (base patterns), Customer, Customer360,
EngagedParty, Iot, MarketingSales, Product, Resource, Service.

**Core reusable patterns (in `Common`)** — always prefer these to ad-hoc fields:
- `Entity` / `EntityRef` — identifiable object + reference pattern.
- `Characteristic` — name/value extensibility (the SID Characteristic pattern;
  this is the **standard-sanctioned way to add custom fields**).
- `Extensible` / `Addressable` — `@type`/`@schemaLocation`, `id`/`href` mix-ins.

How to query: grep the domain `.md` for an entity name, or `jq` the domain JSON.
Example: `grep -i "customer" sid/json/_index.json`.

## 2. TM Forum Open APIs (the interface contracts)

OpenAPI/Swagger specs are the SID model in serialized request/response form.

- Locally vendored OAS: `repo/source/tmf-services/<TMFxxx_*>/api/*.oas.yaml`
  (currently TMF628 Performance, TMF638 Service Inventory, TMF639 Resource Inventory).
- Component definitions reference TMF API swagger URLs directly (see §4).
- For TMF APIs **not** vendored locally, reference the canonical TMF spec by id
  and version (e.g. TMF622 Product Ordering v4, TMF620 Product Catalog,
  TMF669 Party Role, TMF672 User Roles & Permissions) and treat its published
  OAS as the contract baseline.

Common ODA component ↔ TMF API mapping cheat-sheet:
| Capability | TMF API |
|---|---|
| Product ordering | TMF622 |
| Product catalog | TMF620 |
| Customer management | TMF629 |
| Service inventory / activation | TMF638 / TMF640 |
| Resource inventory | TMF639 |
| Party / party role | TMF632 / TMF669 |
| Roles & permissions (security fn) | TMF672 |
| Performance / metrics | TMF628 |
| Events (published/subscribed) | TMF688 |

## 3. ODA Canvas Use-Case Library (the behavioural baseline)

> The interactions between an ODA Component and the ODA Canvas.

- `repo/usecase-library/README.md` — UC list + operator inventory.
- `repo/usecase-library/UCxxx-*.md` — one file per use case (UC001 Install Canvas,
  UC002 Manage Components, UC003 Configure Exposed APIs, UC004 Published Events,
  UC005 Clients & Roles, UC006 Observability, UC007 Dependent APIs, UC008
  Subscribed Events, UC009/010 Auth, UC011/012 Observability views, UC013 Upgrade,
  UC014 Secrets, UC016 Component & API Registry).
- `repo/usecase-library/use-case-naming-conventions.md` — naming rules.

## 4. BDD Feature & Test Kit (the acceptance/verification standard)

> ODA uses **Behaviour-Driven Development**. Specs become Gherkin features.

- `repo/feature-definition-and-test-kit/README.md` — how features map to UCs.
- `repo/feature-definition-and-test-kit/features/UCxxx-Fyyy-*.feature` — the
  canonical Gherkin style: `@UCxxx` / `@UCxxx-Fyyy` tags, `Scenario Outline`
  with an `Examples:` table. **Match this exact style** when emitting acceptance.
- `repo/feature-definition-and-test-kit/features/step-definition/` — reusable steps.
- `repo/docs/bdd-feature-generator-agent-guide.md` — guidance for writing features.
- Naming: `UC<nnn>-F<nnn>-<Title>.feature`, feature tagged to its use case.

## 5. ODA Component model & Canvas (the architecture standard)

- Component CRD anatomy: `$CLAUDE_PROJECT_DIR/.claude/skills/oda-componentize/references/component-crd.md`
  — three functional blocks (`coreFunction`, `managementFunction`,
  `securityFunction`), `exposedAPIs`, `dependentAPIs`, `eventNotification`.
- Auth integration & mandatory `/hub`:
  `$CLAUDE_PROJECT_DIR/.claude/skills/oda-componentize/references/auth-integration.md`.
- Canvas operators (from the UC library): Component Lifecycle, API Management,
  Event Management, Identity Config, Observability Config, Secrets, Carbon/Cost.
- The `/oda-componentize` skill is the downstream implementation/deployment path
  once spec + plan are done.

## 6. How the skills use this map

- **oda-specify** uses §1–§4 to: find the standard use case(s) the feature
  belongs to, reuse SID entities for Key Entities, and emit BDD-style acceptance.
- **oda-plan** uses §1, §2, §5 to: derive `data-model.md` from SID, `contracts/`
  from TMF Open APIs, and the architecture from the ODA Component/Canvas model.
- Both record **conformance + extensions** per
  `references/conformance-and-extension.md`.
</content>
</invoke>
