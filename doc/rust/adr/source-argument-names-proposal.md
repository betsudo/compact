---
title: Preserve readable source arguments in generated free functions
date: 2026-12-04
decision_status: proposed
topics: [architecture, generated-api, naming, hygiene]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: not-implemented
---
# Proposal — Readable free-function argument names

Status: **owner-requested follow-up, not implemented or qualified**. Track in
[#819](https://github.com/betsudo/compact/issues/819), under
[#810](https://github.com/betsudo/compact/issues/810) / [RFC #809](https://github.com/betsudo/compact/discussions/809).
This proposal reserves no historical ADR ID. It continues the free/internal
function scope deliberately deferred by [ADR0067](0067-preserve-compact-names-in-generated-public-rust-methods.md)
and [#166](https://github.com/betsudo/compact/issues/166); public wrappers already
preserve names. Retain the semantic-occupancy fix in
[ADR0281](0281-track-semantic-rust-names-in-public-parameter-allocation.md).

## Problem and intended result

The retained DID schema-20 IR already names `schnorrVerify` arguments `msg`,
`signature`, `pk`. General native emission replaces them with positional
`__compact_param_N` bindings, making signatures and bodies harder to follow.
No schema extension or reconstruction from source snippets is needed.

The intended signature excerpt is:

```rust
pub(crate) fn schnorrVerify<Private, W: TryWitnesses<Private>>(
    context: runtime::context::CircuitContext<Private>,
    witnesses: &W,
    msg: runtime::FixedVector<runtime::Field, 4>,
    signature: crate::types::SchnorrSignature,
    pk: runtime::JubjubPoint,
) -> Result<runtime::context::CircuitResult<Private, ()>, runtime::CompactError>
```

Types, argument order, ownership, visibility and positional calling stay the
same. Type-path imports are the separate #812 proposal. “Source name” means the
retained binding spelling: the frontend already disambiguates lexical identities
and normalizes some spellings. Do not reverse those transformations or change
source-key lookup to improve presentation.

## Proposed ownership and collision policy

Reuse `naming::parameter_idents` through a small body-specific reservation
policy. Prefer checked source spelling, with the current deterministic fallback
for occupied names. Keep fatal header checks and their observer/error order in
their existing owners; allocation remains an originless presentation probe.

Reserve each owner's actual context/witness/frame/result/step locals, its
compiler-generated temporary namespace and relevant unqualified callees or
constructors. A source parameter named `__compact_query_0` must not be captured
by a generated query binding. A parameter named after a called circuit or `Ok`
must not capture an unqualified call. Reserve unsafe candidates rather than
newly refusing accepted source names. Entry aliases alone are insufficient:
the original argument remains lexically in scope after moving its value.

Keep raw-prefix-free occupancy, keyword escaping and `$` normalization; preserve
exact duplicate-source-key refusals. Rust also uses NFC identifier equality
([Rust Reference](https://doc.rust-lang.org/reference/identifiers.html#normalization)).
The current lexical policy deliberately retains distinct Unicode spellings as
source keys. Do not silently normalize those keys. A first bounded native policy
can retain synthetic fallbacks for non-ASCII candidates until a separately
reviewed binding-only collision key has compiled controls. This preserves
Unicode acceptance while deferring some readability.

## Owner map and staged integration

| Surface | Required treatment |
| --- | --- |
| General native and selected native-frame functions | Allocate with a consistent body-aware policy; retain original-key-to-selected-identifier maps and distinct existing admission/diagnostic ordering. |
| Pure functions and public wrappers | Already use the shared allocator; preserve their delivered policy instead of changing every caller implicitly. |
| Recorded free/helper functions | Coordinate header identifiers, checked-plan ingress and shared-helper forwarding through one allocated list. |
| Functional requests | Public fields already preserve names; private checked Value-ID/ordinal ingress is a separate readability decision. |
| Constructors | Account for constructor context/state preparation and loop scopes in a separate bounded slice. |
| Witness declarations | Preserve the fixed context argument required by the witness bridge and validate an actual implementation/adapter consumer. |

Do not globally replace tokens or rewrite frozen historical lowering oracles.
The first native implementation should cover general and selective-frame header
allocation together so route selection does not impose arbitrary naming changes.
Recorded/witness/constructor owners require their own focused controls before
adoption. No runtime, ABI, frontend schema or capability change is intended.

## Required acceptance

Compile the actual regenerated DID signature and an untouched positional caller.
Test fixed locals, generated prefixes, unqualified callees and constructors,
raw/plain and normalized collisions, future fallback occupancy, keywords,
accepted Unicode, twelve-argument order and genuine nested lexical shadowing.
Use same-typed values to detect silent capture as well as type errors. Preserve
first-error/source identities, original witness-once/failure behavior, gas and
transcript order. For recorded changes, execute the checked ingress/helper path;
a pretty header alone is insufficient.

Measure source changes and intentionally regenerate through the emitter. New
generated text requires fresh artifact/source identities even though parameter
names do not change Rust function types. Independent exact-source review and
focused consumer qualification remain required. This research has run no build,
runtime test, proof, funding, native Linux or CI gate.
