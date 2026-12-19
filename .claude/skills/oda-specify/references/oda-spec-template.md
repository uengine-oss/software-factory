# ODA Feature Specification: [FEATURE NAME]

**Feature Branch**: `[###-feature-name]`
**Created**: [DATE]   **Status**: Draft
**Knowledge root**: [resolved ODA knowledge base path]
**Input**: User description: "$ARGUMENTS"

> This is a **superset of the spec-kit spec template**. All standard spec-kit
> sections are kept; ODA-specific sections (★) are added. WHAT/WHY only — no
> implementation. Architecture/data-model design happens in `/oda-plan`.

## ★ ODA Standards Alignment *(mandatory)*

Filled by consulting the knowledge map. This frames the whole spec.

- **Use case(s)**: UCxxx — <title>. Why this feature is an instance/extension of it.
- **SID domain(s)**: <Customer | Product | Service | Resource | EngagedParty | …>.
- **Candidate TMF API(s)**: TMFxxx <name> v<n> — the interface baseline.
- **ODA Component block(s) touched**: coreFunction | managementFunction | securityFunction.
- **Standard reuse summary**: one paragraph — how much is reuse vs extension vs new.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - [Brief Title] (Priority: P1)
[Plain-language journey]

**Why this priority**: …
**Independent Test**: …

**Acceptance Scenarios** (Gherkin, ODA BDD style — see knowledge map §4).
This block is embedded here for review **and** written as a standalone
`features/UCxxx-Fyyy-<Title>.feature` file (skill Override 4):
```gherkin
@UCxxx @UCxxx-Fyyy
Feature: UCxxx-Fyyy <Title>
  Scenario Outline: <behaviour>
    Given <initial state>
    When <action>
    Then <expected outcome>
  Examples:
    | ... | ... |
```

### User Story 2 - [Brief Title] (Priority: P2)
…

### Edge Cases
- What happens when [boundary]?
- How does the system handle [error]?

## Requirements *(mandatory)*

### Functional Requirements
- **FR-001**: System MUST … (cite the UC/TMF op it conforms to when applicable)
- **FR-002**: …

Tag each FR with its conformance bucket where useful: `[REUSE: TMF622]`,
`[EXTEND: SID Customer]`, `[NEW]`.

### Key Entities *(reuse SID first)*
For each entity, prefer an existing SID entity and cite it. Mark added attributes.

- **[Entity]** — SID source: `sid/markdown/<Domain>.md#<entity>` (or NEW).
  - Reused attributes: …
  - ★ Extended attributes: <name:type> via <characteristic | @type> — <why>

## ★ Standards Conformance & Extension *(mandatory)*

Summarize the conformance matrix; the full report is written to
`oda-conformance.md` (format in `references/conformance-and-extension.md`).

- Reuse: <list of standard elements used as-is>
- Extend: <list of standard elements + the sanctioned mechanism used>
- New (out-of-standard): <list + justification>
- Conformance gate: PASS | PASS-WITH-NOTES | FAIL

## Success Criteria *(mandatory)*

- **SC-001**: [measurable, technology-agnostic]
- **SC-002**: …

## Assumptions
- …

## ★ Open Standard Questions
Decisions that affect conformance/extension and need confirmation
(max 3 [NEEDS CLARIFICATION] markers, same limit as spec-kit).
</content>
