# Deriving `data-model.md` from the SID

`/oda-plan`'s data model is **not invented** — it is assembled from the TM Forum
SID (knowledge map §1) and only *extended* where the spec's conformance report
said so.

## Procedure

1. **Read the conformance report** (`oda-conformance.md`) from the spec phase.
   Its conformance matrix tells you which SID entities to reuse and which fields
   are EXTEND / NEW.
2. **Pull the base entities from SID.** For each Key Entity, open
   `sid/markdown/<Domain>.md#<entity>` (and/or `sid/json/<Domain>.json` for the
   precise field list, types, and parent chain). Copy the standard attributes
   verbatim — name, type, cardinality, description — and cite the source.
3. **Resolve references & inheritance.** SID entities use `*Ref` reference
   patterns and `@baseType` inheritance. Keep them. Pull `EntityRef`,
   `Characteristic`, `Extensible`, `Addressable` from `Common` as needed.
4. **Apply extensions the sanctioned way** (see `conformance-and-extension.md`):
   - Added attribute → as a `Characteristic` entry, or as a `@type` subtype that
     `@baseType`s the standard entity. State which mechanism and why.
   - New enum value → list all standard values + the additions.
   - NEW entity (no SID equivalent) → model it in SID *style* (Entity/EntityRef,
     Characteristic for extensibility) so it could be upstreamed; flag as NEW.
5. **State transitions.** If the SID entity defines a `*StateType` lifecycle,
   reuse those states. Only add states additively.

## `data-model.md` format

```markdown
# Data Model: <feature>

**Derived from**: TM Forum SID (GB922) — knowledge root <path>
**Conformance**: see oda-conformance.md

## Entity: <Name>   [REUSE | EXTEND | NEW]
- **SID source**: sid/markdown/<Domain>.md#<entity>  (or "NEW — modelled in SID style")
- **@baseType**: <standard parent, if subtyping>
- **Standard attributes** (reused as-is):
  | attribute | type | card. | description |
  |---|---|---|---|
- **★ Extensions**:
  | attribute | type | mechanism | justification |
  |---|---|---|---|
  | loyaltyTier | string | characteristic | program-specific |
- **References**: <Entity>Ref → <Target>
- **Lifecycle** (if any): <states reused from SID *StateType> (+ additive states)

## Diagram
```mermaid
classDiagram
  ... (reuse stereotypes from sid/OVERVIEW.md: «aggregate root» «entity» «value object» «enumeration»)
```
```

Cross-check the resulting diagram style against `sid/OVERVIEW.md`.
</content>
