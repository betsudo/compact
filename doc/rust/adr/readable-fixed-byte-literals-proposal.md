---
title: Render readable fixed-byte literals from exact checked bytes
date: 2026-12-04
decision_status: proposed
topics: [generated-api, readability, encoding]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: bounded-local-implementation-qualified-corpus-and-integration-open
---
# Proposal — Readable fixed-byte literals

Status: **proposed for owner review**, with local implementation and bounded qualification; corpus and integrated acceptance remain open. The design below retains its assessed `0c807501` baseline. See the [current readability guide](../guides/generated-rust-readability.md) for implemented scope and evidence limits. No numbered historical ADR ID is allocated.

Literal-preserving host-module placement is implemented at signed Epoch B with scoped Python, Rust and SDK byte/FAB/hash controls. The fixed accepted158 checkpoint has independently reviewed original consumers within the scope recorded in the guide; full corpus and final-source delivery remain open. Remaining corpus, final formatting/current backend catalogue and integrated/proof-applicability gates remain open; historical proof receipts keep their original identities.

## Problem and current evidence

The DID source declares meaningful domain labels:

```compact
ControllerAuthorizationNoArgs { domain: pad(32, "no-args") }
ControllerAuthorizationDomain { domain: pad(32, "midnight-did-ctrl-sig:v1") }
```

See [the exact source, lines 187–199](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/examples/rust_backend/did_adoption/packages/contract/src/did.compact#L187).
[Generated Rust, lines 437–460](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tests-rust-backend/did-adoption/lib.rs#L437)
renders these as long decimal arrays. One exact 32-byte value is:

```rust
runtime::FixedBytes::new([
    110u8, 111u8, 45u8, 97u8, 114u8, 103u8, 115u8,
    0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8,
    0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8,
    0u8, 0u8, 0u8, 0u8, 0u8,
])
```

The source spelling is no longer available at this stage.
[Parser lowering](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/compiler/lparser-to-lsrc.ss#L154)
decodes strings, UTF-8 encodes them, and evaluates padding into bytevectors.
Rust IR retains `BytesLiteral { bytes: Vec<u8> }`, not a string/padding origin.
The emitter must not infer original spelling or reparse source to recover it.

## Decision and proposed output

Construct a `syn::LitByteStr` from the exact checked byte vector, then emit
`FixedBytes::new(*literal)`. The equivalent value above becomes:

```rust
runtime::FixedBytes::new(
    *b"no-args\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0",
)
```

There are exactly 25 zero bytes after the seven-byte prefix. Examples never use
an ellipsis as if it were executable output. Escaping is owned by the Rust AST
literal constructor. For example, Compact `"\nÄ"` remains the exact bytes
`[10, 195, 132]`, displayed as `*b"\n\xC3\x84"`. Compact `"\xFF"` denotes a decoded
character subsequently encoded as UTF-8; it must not become one raw `0xFF` byte.

The first slice uses one deterministic byte-string policy for every fixed byte
literal. A later measured binary-hex fallback or literal interning proposal may
improve very long binary values. Both would compare exact byte vectors and
typed lengths, without claiming recovered source provenance.

## Alternatives and rationale

- Decimal arrays are exact but obscure readable domain labels.
- Hand-written escaping adds a second escaping implementation; use `syn`.
- A Rust `String` or `OpaqueString` changes the carrier and encoding contract.
- Source-fragment recovery adds a second semantic parser and weakens binding.
- An optional future const `from_padded_bytes` helper could abbreviate long zero
  tails. It adds runtime surface and needs its own API/version decision. The
  initial byte-string change uses the existing const `FixedBytes::new` only.

## Ownership and compatibility

The backend leaf renderer owns Rust literal presentation. Compact decoding,
UTF-8 conversion and overflow refusal remain frontend responsibilities. Runtime
`FixedBytes<N>` remains an exact fixed array. Schema 20, generated ABI 54,
capabilities, public signatures, source types and default feature selection do
not change. Generated source and its artifact fingerprints will change; old
proof and source receipts must remain bound to their original artifacts.

Related decisions: [ADR0004](0004-derive-only-mechanical-rust-representation-rules.md),
[ADR0069](0069-retain-generated-values-according-to-compact-type-copyability.md),
and [scoped type imports](scoped-type-imports-proposal.md).

## Verification and limits

Before implementation acceptance, compare decoded byte vectors and lengths
through AST render/parse, generated consumers and existing TS assertions. Cover
empty bytes, ASCII, non-ASCII UTF-8, quotes/backslashes, every supported escape,
embedded/trailing NUL, exact padding boundaries, overflowing padding refusals,
and arbitrary binary. Retain the original non-ASCII, escape and padding suites.
Compare DID authorization hashes, FAB, native/recorded outputs and existing
proof preimages; use fresh bindings for changed artifacts when qualification
requires proving. A changed golden alone is not behavioral evidence.

The retained DID adoption file measures 430,117 bytes / 8,181 physical lines.
The functional DID file measures 4,056,694 bytes / 27,469 lines. This proposal
targets reviewability; no generated-size percentage, build or binary speedup is
qualified. Static research is not compiler, SDK, proof or Linux execution.

## Tracking and delivery

Discuss with the companion architecture RFC. Assign a focused issue, owner and
open milestone before implementation. This proposal is additive research and
does not supersede historical ADRs or close the Ledger 9 migration.
