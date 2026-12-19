---
name: oda-specify
description: >-
  ODA / TM Forum standards-aware feature specification — a superset of spec-kit's /speckit-specify. Grounds the spec in the captured ODA knowledge base (SID/GB922 data model, TMF Open APIs, ODA Canvas use-case library, BDD feature kit, ODA Component model): maps the request onto existing standards, reuses standard entities/interfaces, classifies every element as REUSE / EXTEND / NEW, enforces "comply then extend" governance, and emits spec.md + oda-conformance.md + real Cucumber/Gherkin .feature files in the ODA feature-kit dialect. Use whenever the user wants to specify/design an ODA Component or TMF-aligned feature, "ODA Specify", spec-driven development on the TM Forum standard, or asks to draft a SID-grounded spec with BDD acceptance.
extends: speckit-specify
argument-hint: "<feature description>  (e.g. 'customer can expedite an order with a fee')"
user-invocable: true
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty). It is the
feature description. Do not ask the user to repeat it unless it is empty.

# ODA Specify

This skill produces a **standards-grounded feature specification** for ODA /
TM Forum work. It is a **superset of `/speckit-specify`**: it keeps the entire
spec-kit `specify` workflow and adds an ODA standards layer on top — mapping the
feature onto the captured TM Forum knowledge base, reusing what the standard
already defines, and governing every extension.

## Inheritance

This skill **inherits the workflow of `/speckit-specify`**. If that skill is
installed (look for `.claude/skills/speckit-specify/SKILL.md` in the project or
in your user-level skills folder), read it first and follow its
outline (short-name generation, `before_specify`/`after_specify` extension
hooks, `specs/NNN-<slug>/` directory creation, `.specify/feature.json`
persistence, the quality checklist, the ≤3 `[NEEDS CLARIFICATION]` rule).
**Then apply the ODA overrides below on top of it.**

If `speckit-specify` is **not** installed, run standalone: create
`specs/NNN-<slug>/` yourself (next free 3-digit NNN, kebab-case slug from a
2–4 word short name) and proceed — the overrides below are self-contained.

## Step 0 — Resolve the ODA knowledge base (do this first)

Read `references/oda-knowledge-map.md` and resolve the knowledge root
(`$ODA_KNOWLEDGE_ROOT` → walk up for `sid/`+`repo/usecase-library/` →
`<YOUR_WORKSPACE>/oda-canvas` (wherever you cloned the ODA Canvas knowledge base)). Verify it exists. If not found, ask the user for
the path before continuing — the standards are the point of this skill.

Read `references/conformance-and-extension.md` for the REUSE/EXTEND/NEW rules.

## ODA Overrides (apply on top of the inherited specify workflow)

### Override 1 — Standards alignment BEFORE writing requirements

Before filling requirements, map the feature onto the standard:

1. **Find the use case.** Grep `repo/usecase-library/` for the closest
   UC(s). Quote the matching UC's intent. If none fits, say so.
2. **Find the SID domain & entities.** Search `sid/json/_index.json` and the
   relevant `sid/markdown/<Domain>.md` for the nouns in the request
   (customer, order, product, service, resource, party…). List candidate
   entities with their SID source.
3. **Find the TMF API(s).** Use the cheat-sheet in the knowledge map (§2) and
   `repo/source/tmf-services/` to pick the interface baseline (e.g. TMF622 for
   ordering). Cite version.
4. **Find the ODA Component block(s).** Decide whether the feature lives in
   `coreFunction`, `managementFunction`, or `securityFunction`.

Record all of this in the spec's **★ ODA Standards Alignment** section.

### Override 2 — Use the ODA spec template

Use `references/oda-spec-template.md` instead of the bare spec-kit template
(it is the spec-kit template plus the ★ ODA sections). Still write the spec to
`specs/NNN-<slug>/spec.md`.

### Override 3 — Reuse SID entities for Key Entities

When filling **Key Entities**, prefer an existing SID entity over an invented
one. Cite `sid/markdown/<Domain>.md#<entity>`. Reuse its standard attributes;
only list the *added* attributes, each tagged with the sanctioned extension
mechanism (`characteristic` / `@type` subtyping) and a one-line justification.

### Override 4 — Generate real Cucumber/Gherkin `.feature` files

BDD is a **first-class ODA standard** (`repo/feature-definition-and-test-kit/`),
so acceptance is not just prose inside `spec.md` — it is **actual `.feature`
files**, produced now as a primary deliverable of this skill (not "later").

1. **In `spec.md`**, still embed each user story's acceptance as a Gherkin block
   (so the spec is self-contained and reviewable).
2. **Also write standalone `.feature` files** to
   `specs/NNN-<slug>/features/` — one feature file per user story (or per
   logical functional group), in the **exact style** of the ODA feature kit
   (knowledge map §4):
   - Filename: `UC<nnn>-F<nnn>-<Title-Kebab>.feature` where `UC<nnn>` is the use
     case the feature mapped to in **★ ODA Standards Alignment**. Allocate
     `F<nnn>` as the next free feature number for that UC (scan the kit's
     existing `UCxxx-F*.feature` to avoid collisions; for a genuinely new UC,
     reuse the spec's `NNN` as `F<nnn>` and note it is provisional).
   - Header: leading comment naming the business stakeholders (mirror the kit's
     existing files), then `@UC<nnn>` and `@UC<nnn>-F<nnn>` tags, then
     `Feature: UC<nnn>-F<nnn> <Title>`.
   - Body: `Scenario Outline` + an `Examples:` table (the ODA convention), not
     bare `Scenario` blocks, whenever the behaviour is data-driven.
   - **Reuse existing step phrasing** from
     `repo/feature-definition-and-test-kit/features/step-definition/` wherever a
     matching step exists, so the scenarios are runnable against the kit; only
     introduce new step phrasing when no existing step fits, and list any new
     steps needed in `spec.md`'s verification notes.
3. Read `repo/docs/bdd-feature-generator-agent-guide.md` (if present) for the
   kit's authoring conventions before writing the files.

These `.feature` files are the verification contract `/oda-plan` references and
`/oda-componentize` runs — they must be valid Gherkin in the kit's dialect.

### Override 5 — Classify every element (REUSE / EXTEND / NEW)

While writing requirements and entities, classify each per
`references/conformance-and-extension.md`. Bias toward REUSE > EXTEND > NEW.
Tag FRs inline where helpful (`[REUSE: TMF622]`, `[EXTEND: SID Customer]`,
`[NEW]`).

### Override 6 — Emit the conformance report

After writing `spec.md`, write **`specs/NNN-<slug>/oda-conformance.md`** using
the report format in `references/conformance-and-extension.md`: standard
baseline, the conformance matrix, the extension delta detail, and the
**conformance gate result**. If the gate is **FAIL** (a hard rule violated —
standard field removed/retyped, base contract broken), surface it prominently
and tell the user it blocks `/oda-plan` until resolved or explicitly waived.

### Override 7 — Conformance items in the quality checklist

When generating the spec-kit quality checklist
(`specs/NNN-<slug>/checklists/requirements.md`), append an **ODA Conformance**
section:

```markdown
## ODA Conformance
- [ ] Feature mapped to at least one UCxxx use case
- [ ] Key entities reuse SID entities where they exist (cited)
- [ ] Every added attribute uses a sanctioned extension mechanism
- [ ] Real .feature files written under features/ in the ODA feature-kit dialect
- [ ] .feature files use @UCxxx tags + Scenario Outline/Examples and reuse existing steps where possible
- [ ] oda-conformance.md written and gate result recorded
- [ ] No hard conformance rule violated (or violation explicitly waived)
```

## Output

1. `specs/NNN-<slug>/spec.md` — ODA spec template, fully filled (with embedded Gherkin).
2. `specs/NNN-<slug>/features/UC<nnn>-F<nnn>-*.feature` — real Cucumber/Gherkin
   feature files in the ODA feature-kit dialect (Override 4).
3. `specs/NNN-<slug>/oda-conformance.md` — conformance matrix + gate result.
4. `specs/NNN-<slug>/checklists/requirements.md` — quality + ODA conformance.
5. `.specify/feature.json` updated (if spec-kit project) so `/oda-plan` finds it.

## Report to the user

- Feature directory + spec path.
- Standards alignment one-liner (UC, SID domain, TMF API, component block).
- REUSE / EXTEND / NEW counts and the conformance gate result.
- Next step: `/oda-plan` (architecture + SID data model + TMF contracts).

## What this skill does NOT do

- Does not design architecture, data-model.md, or contracts/ — that is `/oda-plan`.
- Does not deploy — that is `/oda-componentize`.
- Does not invent data fields where a SID entity already covers them.
- Does not break TMF base contracts; extensions are additive and sanctioned only.
</content>
