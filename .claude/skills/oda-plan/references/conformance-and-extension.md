# Standard Conformance & Extension Rules

The governing principle of ODA spec-driven development:

> **Comply with the standard first. Extend only the delta, and extend the way
> the standard tells you to.**

A feature must be expressed, as far as possible, in terms of existing TM Forum
SID entities, TMF Open API operations, ODA Component blocks, and Canvas use
cases. Anything the standard does not cover is an **extension** — and extensions
are governed, not free-form.

## The three-bucket classification

Every entity, field, interface, and behaviour in the spec/plan is classified:

1. **REUSE (conformant)** — covered by the standard as-is. Cite the source
   (SID entity, TMF API operation, UCxxx). No change.
2. **EXTEND (compliant extension)** — the standard's object/interface is the
   base, but the feature needs *additional* fields/values/operations. Allowed
   **only** through the standard's own extension mechanisms (below).
3. **NEW (out-of-standard)** — no standard equivalent exists. Allowed, but must
   be explicitly flagged, justified, and (where it touches a domain the standard
   covers) modelled in the standard's *style* so it can later be upstreamed.

Bias the ratio toward REUSE > EXTEND > NEW. A spec that is mostly NEW on a
domain the SID already covers is a smell — re-examine before proceeding.

## Sanctioned extension mechanisms (SID / TMF Open API)

Use these — do **not** redefine standard objects:

1. **Characteristic pattern** — add custom attributes as
   `characteristic: [{ name, value, valueType }]` on any entity that carries
   `Characteristic` (the SID-blessed name/value extensibility). This is the
   default way to add a field without breaking the schema.
2. **Polymorphic extension via `@type` / `@schemaLocation`** — subclass a
   standard entity by setting `@type` to your subtype and publishing the
   extended schema at `@schemaLocation`. The base contract still validates.
3. **`@baseType`** — declare the standard parent so consumers can treat the
   extended object as its base type.
4. **Additive API extension** — add optional fields, new optional query params,
   or new endpoints *alongside* the TMF operations. Never remove, rename, or
   change the type/semantics of a standard field, and never make a previously
   optional standard field required in a way that breaks the base contract.
5. **New enumeration values** — extend a standard enum additively; keep all
   standard values.

### Hard rules (conformance gates — a violation must be justified or fixed)

- MUST NOT remove or rename a standard field.
- MUST NOT change the data type or meaning of a standard field.
- MUST NOT break the base TMF operation's request/response contract.
- MUST keep all standard enum values when extending an enum.
- Custom fields SHOULD go through `characteristic` or `@type` subtyping, not as
  bare top-level fields on a standard object, unless an additive top-level
  optional field is clearly cleaner and still validates against the base.
- Every EXTEND/NEW item MUST carry a one-line justification.

## The conformance report (`oda-conformance.md`)

`/oda-specify` emits this file alongside `spec.md`. `/oda-plan` updates the
data-model and interface rows once design is concrete. Format:

```markdown
# ODA Standards Conformance Report

**Feature**: <name>   **Knowledge root**: <path>   **Date**: <date>

## Standard baseline
- Use case(s): UCxxx <title> — <why this feature maps here>
- SID domain(s): <Customer | Product | ...>
- TMF API(s): TMFxxx <name> v<n> — <role in this feature>
- ODA Component block(s): coreFunction | managementFunction | securityFunction

## Conformance matrix
| Element | Bucket | Standard source | Extension mechanism | Justification |
|---|---|---|---|---|
| Customer.email | REUSE | SID Customer | — | standard field |
| Customer.loyaltyTier | EXTEND | SID Customer | characteristic | program-specific |
| TMF622 createOrder | REUSE | TMF622 v4 | — | standard op |
| POST /order/{id}/expedite | NEW | — (no TMF op) | additive endpoint | no standard equivalent; modelled in TMF style |

## Extension delta (detail)
For each EXTEND/NEW row: what is added, on which base, via which mechanism,
and the exact added shape (field name + type, or endpoint signature).

## Conformance gate result
- [ ] No standard field removed/renamed/retyped
- [ ] Base TMF contracts preserved (additive only)
- [ ] All enums extended additively
- [ ] Every EXTEND/NEW item justified
- Result: PASS | PASS-WITH-NOTES | FAIL (list violations)
```

A `FAIL` blocks progression to `/oda-plan` until resolved or explicitly waived
by the user with a recorded rationale.
</content>
