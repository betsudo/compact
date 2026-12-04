---
title: Use deterministic scoped imports in generated execution modules
date: 2026-12-04
decision_status: proposed
topics: [generated-api, readability, naming]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: not-implemented
---
# Proposal — Scoped type imports in generated Rust

Status: **proposed for owner review**, not implemented. No numbered historical
ADR ID is allocated. Public type identity and namespace hygiene remain required.

## Problem and before

The retained DID adoption output has 1,895 `runtime::` and 420 `crate::types::`
occurrences; the experimental functional output has 4,231 and 710 respectively.
The runtime count matches a complete `runtime::` path segment, including
`crate::runtime::`, and excludes the identifier `midnight_compact_runtime::`.
These are textual counts, not counts of redundant work or predicted byte savings.

[An existing public signature](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tests-rust-backend/did-functional-lifecycle-source/lib.rs#L448)
illustrates the reading cost:

```rust
pub fn controllerAuthorizationDigest(
    contractId: crate::types::ContractAddress,
    expectedVersion: runtime::BoundedUint<18446744073709551615>,
    operationHash: runtime::Field,
    argsHash: runtime::Field,
) -> Result<runtime::FixedVector<runtime::Field, 4>, runtime::CompactError>
```

## Decision and illustrative after

Plan explicit imports separately for each generated execution module. A
collision-free module could render the same signature as:

```rust
use ::midnight_compact_runtime::{BoundedUint, CompactError, Field, FixedVector};
use crate::types::ContractAddress;

pub fn controllerAuthorizationDigest(
    contractId: ContractAddress,
    expectedVersion: BoundedUint<18446744073709551615>,
    operationHash: Field,
    argsHash: Field,
) -> Result<FixedVector<Field, 4>, CompactError>
```

These are imports of the exact existing types. Keep domain names and explicit
numeric bounds. A semantic alias such as `Version` needs a separately justified
source type; readability does not authorize inventing domain equivalences.

The planner collects use sites, reserves generated and source-owned names in
the relevant Rust namespaces, selects only used imports, and emits them in a
stable order. If a desired short name collides, retain that use site's existing
qualified path in the first slice. No glob imports, collision overwrite, source
renaming, or dependency on HashMap iteration order is permitted. Preserve
function-local shadowing safety as well as module declarations.

## Hygiene and syntax-sensitive boundaries

Initial scope is generated execution signatures and bodies. Keep the existing
absolute paths in arbitrary source-named `types` declarations and macro
expansions. [Type declarations explicitly protect support paths](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/type_declarations.rs#L37).

In addition, [the Merkle path derive](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/runtime-rs-macros/src/merkle.rs#L89)
inspects the last type-path segment `FixedVector` and its generic arguments.
An alias such as `RuntimeVector` or `MerklePathEntries` can break expansion even
when Rust type identity is equivalent. Keep its canonical field syntax; any
relaxation of the derive contract is a separate reviewed change.

Runtime functions may retain `runtime::operation` for clarity and name safety.
The goal is legible domain signatures and values, not elimination of every path.

## Ownership, alternatives and compatibility

A small backend import-plan module owns collection, collision checks and final
AST paths. It does not own type admission, encoding or public renaming. Preserve
existing runtime reexports and downstream consumer imports. Keep current
fully qualified fallback paths. Avoid a universal generated prelude or an
attribute macro that rewrites arbitrary user namespaces.

Related decisions: [ADR0031](0031-preserve-legacy-compactc-rust-target-invocations.md),
[ADR0331](0331-check-generated-facade-and-alias-names-in-the-rust-namespace.md),
and [byte-literal presentation](readable-fixed-byte-literals-proposal.md).
No IR schema or runtime ABI change is intended. Generated text, source maps and
fingerprints require reviewed updates; historical receipts are not rewritten.

## Verification and limits

Compile unedited external consumers before and after. Compare public type
identity, feature-gated APIs, macro expansions, exact execution/refusal traces,
and stable output under reordered input-map insertion. Exercise source names
`Field`, `FixedBytes`, `FixedVector`, `CompactError`, `runtime`, `types`, raw
keywords, normalized `$` names, nested modules and local parameters/bindings
that could shadow imported constructors. Cover macro-derived Merkle types,
opaque types, custom aliases, witness adapters and no_std assumptions only
where the current package actually supports them.

Measure imported-name use count and source bytes after rustfmt. Longer import
lists can make a tiny module larger; prefer a deterministic measured threshold
or leave it qualified. No compilation or binary-size benefit is established.

## Tracking and delivery

Companion RFC is the review entry point. Assign a focused issue, owner and open
milestone before implementation. Start with one execution module and hostile
name controls, then extend. Existing qualification and migration holds remain.
