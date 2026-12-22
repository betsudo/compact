---
title: Use deterministic scoped imports in generated execution modules
date: 2026-12-04
decision_status: proposed
topics: [generated-api, readability, naming]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: bounded-local-implementation-qualified-corpus-and-integration-open
---
# Proposal — Scoped type imports in generated Rust

Status: **proposed for owner review**, with local implementation and bounded qualification; corpus and integrated acceptance remain open. Public type identity and namespace hygiene remain required. The baseline analysis below stays historical; the [readability guide](../guides/generated-rust-readability.md) records current scope. No numbered historical ADR ID is allocated.

Literal-preserving host-module placement is implemented at signed Epoch B with scoped Python, Rust and SDK byte/FAB/hash controls. The first eleven current consumers have independent original-suite qualification. Remaining corpus, final formatting/current backend catalogue and integrated/proof-applicability gates remain open; historical proof receipts keep their original identities.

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


## Local implementation checkpoint — 2026-12-04

Issue #812 now has a local final-AST implementation after signature metadata and
Boolean-literal passes. The planner and expansion-provider guard have separate
owners. Repeated unambiguous types receive deterministic private imports; source
`types` declarations, expression paths, trait bounds, macro tokens and metadata
retain their syntax. Parent runtime imports require closed descendant scopes;
source imports remain leaf-only. Unknown providers, nested macro/attribute
punctuation in opaque macro operands, globals, conditional scopes, normalized
name uncertainty and collisions retain qualified output. The provider guard
recognizes only two exact, audited fully qualified generated struct/enum derive
lists, while source type modules remain opaque.

Both alternatives use the same formatter. The generator selects imports only
when the complete generated file has fewer bytes; ties and growth retain the
original. This is a whole-file rule, not a per-module size or compiler-speed
claim. The exact locked runtime/macro dependency remains part of qualification.

Bounded Linux ARM64 VM checks pass: 57 planner/fallback controls, 176 render
cases including independent import-origin and wrong-origin checks, the existing
scope/Counter SDK cases, and exact opt-in proof-helper API/body checks. The
actual current DID output matches the previously executed 14-case consumer
artifact and is 15,993 bytes smaller. Across 164 retained backend IR inputs,
142 remain accepted and 22 refused with identical diagnostics and exit codes;
accepted source never grows. This differential checks behavior selection and
source size, not executable equivalence of every accepted output.

The full 284-output frontend corpus, eight extra generated hosts, functional
IR/program asset equality and finite readability-baseline successor remain
required. Historical proof/capture identities stay frozen. No native macOS,
bare Linux hardware, fresh proof, funded application or publication acceptance
is granted by this checkpoint.


Functional augmentation defers the initial native formatting decision. Its
new module receives canonical-path lints, then the complete assembled AST goes
through the same provider guard and size comparison. This prevents a later
appended provider from invalidating imports chosen earlier. Native-only and
standalone proof-data APIs use the readable presentation directly. No public
render API or checked-program asset format changes.
