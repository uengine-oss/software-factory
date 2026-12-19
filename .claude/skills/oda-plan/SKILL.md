---
name: oda-plan
description: ODA / TM Forum standards-aware implementation planning — a superset of spec-kit's /speckit-plan. Consumes an oda-specify spec + oda-conformance.md and produces plan.md, a SID-derived data-model.md, TMF Open API contracts/, and an ODA Component/Canvas architecture (coreFunction/managementFunction/securityFunction, exposed/dependent APIs, events, Canvas operators) — reusing standard SID entities and TMF operations, applying only sanctioned additive extensions, and carrying the conformance gate forward. Use whenever the user wants to plan/architect an ODA Component or TMF-aligned feature, "ODA Plan", design the SID data model + TMF contracts, or run the planning phase after /oda-specify.
extends: speckit-plan
argument-hint: "<feature-id or feature-dir>  (optional; defaults to the latest oda-specify feature)"
user-invocable: true
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty). It names
the feature directory (e.g. `specs/003-expedite-order`) or feature id; if empty,
use the latest feature from `.specify/feature.json` or the highest `specs/NNN-*`.

# ODA Plan

This skill produces a **standards-grounded implementation plan** for ODA /
TM Forum work. It is a **superset of `/speckit-plan`**: it keeps the entire
spec-kit `plan` workflow (Technical Context, Constitution Check, research,
data-model, contracts, quickstart) and specializes the design artifacts to the
ODA standards — the data model is derived from the **SID**, the contracts from
**TMF Open APIs**, and the architecture from the **ODA Component / Canvas model**.

## Inheritance

This skill **inherits the workflow of `/speckit-plan`**. If that skill is
installed (`.claude/skills/speckit-plan/SKILL.md` in-project or in your
user-level skills folder), read it first and follow its outline (setup, load
context/constitution, Phase 0 research, Phase 1 data-model/contracts/quickstart,
constitution re-check, `before_plan`/`after_plan` extension hooks, stop &
report). **Then apply the ODA overrides below on top of it.**

If `speckit-plan` is **not** installed, run standalone: locate the feature
directory, write `plan.md` there, and proceed — the overrides are self-contained.

## Step 0 — Resolve knowledge base + load the spec & conformance

1. Read `references/oda-knowledge-map.md`; resolve the knowledge root
   (`$ODA_KNOWLEDGE_ROOT` → walk up for `sid/`+`repo/usecase-library/` →
   `<YOUR_WORKSPACE>/oda-canvas` (wherever you cloned the ODA Canvas knowledge base)). If not found, ask the user. 
2. Read the feature's **`spec.md`** and **`oda-conformance.md`** (from
   `/oda-specify`). If `oda-conformance.md` is missing, warn the user that the
   plan will be weakly grounded and offer to run `/oda-specify` first.
3. If the conformance gate result is **FAIL**, stop and report — do not design on
   top of a broken-conformance spec unless the user explicitly waives it.
4. Read `references/conformance-and-extension.md`,
   `references/sid-data-model-guide.md`, and
   `references/tmf-contracts-and-architecture.md`.

## ODA Overrides (apply on top of the inherited plan workflow)

### Override 1 — Technical Context is ODA-shaped

In the inherited Technical Context, fix the platform to the ODA stack unless the
spec says otherwise: Kubernetes + ODA Canvas, ODA Component CRD
(`oda.tmforum.org/v1`), Istio service mesh / API gateway, Keycloak identity,
container image deployed via Helm. Mark genuine unknowns NEEDS CLARIFICATION.

### Override 2 — `data-model.md` is derived from the SID

Replace the generic "extract entities from spec" step. Build `data-model.md`
per `references/sid-data-model-guide.md`: pull each entity from
`sid/markdown/<Domain>.md` / `sid/json/<Domain>.json`, reuse standard attributes
verbatim with citation, apply only the sanctioned extensions
(`characteristic` / `@type` subtyping / additive enum) named in the conformance
report, reuse SID `*Ref` and `*StateType` patterns, and draw the Mermaid class
diagram in `sid/OVERVIEW.md` stereotype style.

### Override 3 — `contracts/` is derived from TMF Open APIs

Build `contracts/` per `references/tmf-contracts-and-architecture.md` §A: one
contract per TMF API, operations tagged REUSE/EXTEND/NEW, **additive-only**
OpenAPI fragments for extensions (never rewrite a standard operation), each
mapped to an ODA `exposedAPIs` entry (apiType/path/specification URL).

### Override 4 — add the ODA Architecture section

Add the **★ ODA Architecture** section to `plan.md` per
`references/tmf-contracts-and-architecture.md` §C: map the feature onto the three
functional blocks (`coreFunction` / `managementFunction` / `securityFunction`),
`dependentAPIs`, `eventNotification` (TMF688), and list the participating Canvas
operators with their UCxxx references. Reference the Component CRD anatomy in
`$CLAUDE_PROJECT_DIR/.claude/skills/oda-componentize/references/component-crd.md`.

### Override 5 — Constitution + Conformance gate

Keep the inherited Constitution Check. Additionally re-run the **conformance
gate** from `references/conformance-and-extension.md` now that data-model and
contracts are concrete (the design must not have introduced a
non-additive/standard-breaking change). Record the updated gate result and
refresh the conformance matrix rows in `oda-conformance.md`.

### Override 6 — BDD verification plan

Add a short verification plan per `tmf-contracts-and-architecture.md` §D: which
`UCxxx-Fyyy-*.feature` files will be authored (ODA Gherkin style) and which
existing `step-definition/` steps they reuse. Note that `/oda-componentize`
deploys and runs them.

## Output (in the feature directory `specs/NNN-<slug>/`)

1. `plan.md` — inherited plan sections + **★ ODA Architecture** + conformance carry-over.
2. `data-model.md` — SID-derived entities (reuse + sanctioned extensions) + Mermaid.
3. `contracts/` — one file per TMF API; additive-only extension fragments.
4. `research.md`, `quickstart.md` — as in spec-kit (quickstart = deploy via Canvas).
5. `oda-conformance.md` — updated matrix + design-time gate result.

## Report to the user

- Feature dir, plan path, and generated artifacts.
- Component shape one-liner (blocks → TMF APIs → paths).
- Canvas operators involved.
- REUSE / EXTEND / NEW counts and the design-time conformance gate result.
- Next step: `/speckit-tasks` (or `/oda-componentize` to scaffold, deploy & BDD-verify).

## What this skill does NOT do

- Does not re-specify — that is `/oda-specify`. It consumes its spec + conformance.
- Does not deploy or run BDD — that is `/oda-componentize`.
- Does not invent a data model where the SID covers it, nor break TMF base
  contracts; all extensions are additive and sanctioned only.
</content>
