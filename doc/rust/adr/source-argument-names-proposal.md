---
title: Preserve readable source arguments in generated free functions
date: 2026-12-04
decision_status: proposed
topics: [architecture, generated-api, naming, hygiene]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: bounded-local-implementation-under-qualification
---
# Proposal — Readable free-function argument names

Status: **proposed; bounded local implementation and qualification recorded below**. Track in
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
| Functional requests | Private request fields use the shared allocator; private checked Value-ID/ordinal body ingress remains a separate readability decision. |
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


## Local implementation and qualification — 2026-12-04

Both general and selected native free-function owners now allocate readable
bindings after their existing identifier/duplicate/carrier guards. The original
source keys remain the lexical-map keys for body lowering; no alias prelude or
post-render token replacement is introduced. One native presentation owner
reserves fixed native locals, the generated SSA prefix and actually referenced
unqualified stateful callees. Deterministic positional fallback preserves those
names without changing admission, nominal identities or argument order.

A real generated-consumer compile exposed two existing facade problems beyond
the native owner: Rust forbids parameters named prelude enum variants, and merges
canonically equivalent Unicode identifiers. The shared parameter-binding owner
now reserves `Ok`/`Err`/`Some`/`None` (including raw forms), and uses ASCII positional
bindings for non-ASCII candidates. Original source-key acceptance and semantic
identifier/member/type policies are unchanged. All allocator callers were
source-audited for consistent header/body/forwarding use; functional Program
request fields are private and use that same allocation throughout construction
and loads. No public nominal type or method is renamed.

Fresh actual DID rendering preserves `msg`, `signature` and `pk`, with body uses
1/1/3 and no ordinal alias prelude. Ten naming controls and all 179 render tests
pass after the correction. The original ten header-diagnostic cases passed;
13 naming-filter and 57 parameter-filter library cases pass with overlap, not
an aggregate unique coverage count. Fifteen original DID and nine scope SDK
cases passed; final-emitter regenerations are byte-identical to their tested
artifacts. Four additional actual generated-consumer checks compile and execute
native/recorded facade forwarding, unqualified/ordinal callees, prelude/raw names,
NFC/NFD source keys and pure ingress. The first failing compile is preserved.

These are bounded Linux ARM64 Docker VM results. A separately retained complete
Program canary now executes variant/Unicode/private-field ingress through new/run
and both real adapters. Its two cases join the same locked manual consumer as
the four native binding cases and three original raw-body cases. The full retained
corpus and integrated qualification remain open. Source-only independent reviews are separate from parent-run execution.
No native macOS, bare Linux, proof, funding or transaction replay result is
claimed by this source presentation slice.
