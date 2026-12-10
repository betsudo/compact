---
title: Research an optional domain-oriented generated Rust module layout
date: 2026-12-04
decision_status: proposed
topics: [architecture, generated-api, packaging, provenance]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: not-implemented
---
# Proposal — Generated Rust module layout

Status: **owner-requested research, pending a design decision**. This proposal
does not require module splitting in the first readability PR, enable an option,
or allocate a numbered historical ADR ID. Track the research in [#816](https://github.com/betsudo/compact/issues/816),
under [#810](https://github.com/betsudo/compact/issues/810) and [RFC #809](https://github.com/betsudo/compact/discussions/809).

## Problem and current evidence

Large generated libraries contain distinct type, pure execution, slot, witness,
native and recorded domains in one file. Smaller files could improve navigation
and review without introducing service classes or changing execution semantics.

The current [RenderedContract](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/lib.rs#L110)
contains one source string. The backend assembles a typed `syn::File` before
formatting at lines 4134–4148. Both [compactc](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/bin/compactc.rs#L717)
and [compact-rustc](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/bin/compact-rustc.rs#L88)
write `contract/lib.rs`; the generated Cargo manifest selects that root.

## Proposed shape and ownership

Research an additive package-layout API with the existing single-file layout
remaining the default. An illustrative stateful layout is:

```text
contract/
  Cargo.toml
  lib.rs
  types.rs
  pure_circuits.rs
  ledger_slots.rs
  ledger_contract/
    mod.rs
    recorded.rs
```

The root declares the same public modules. Preserve paths such as
`crate::types::T` and `crate::ledger_contract::recorded::f`. Omit absent domains
as today. Later research may split witnesses, views and initialization into
private modules with explicit reexports; it must not widen private fields into
public API merely to repair visibility. Prefer cohesive domain ownership over
one file per function or arbitrary line-count limits.

The compiler owns item partitioning, source names, scopes and deterministic
layout. Partition typed AST items before formatting, not generated text with
regular expressions. A source-bundle result can own a root plus an ordered map
of validated relative paths and contents. Keep the existing render API's source
string contract intact; choose a separate additive API rather than silently
making that string an incomplete library. No CLI spelling is selected here.

## Whole-bundle publication and compatibility

The [recursive manifest](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/bin_support/output_manifest.rs#L21)
already records nested files' hashes and sizes in stable order and refuses
unsupported entry kinds. Extend the existing staged publication to write every
module before manifest refresh and whole-directory promotion. Retain its output
lock, failure recovery and destination preservation. Never publish files one at
a time or retain stale modules when switching layouts.

Bind the layout/version and complete relative-path/hash inventory wherever a
receipt currently binds only `lib.rs`. Preserve exact IR/origin, source/runtime,
capability and proof bindings; a manifest hash is not authenticated provenance.
Apply bounded file-count/total-byte limits and reject escaping, duplicate or
colliding paths. Preserve feature gates, attributes, macro support paths,
`super::` resolution, visibility and downstream public imports.

The current [source-map helper](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/bin_support/source_maps.rs#L1)
only rebases `contract/index.js.map`; it does not supply Rust generated-file
mapping. Any Rust span map needs explicit filenames and reviewed new positions.
Existing functional `include_str!` assets are review-only files, not execution
authority or an already implemented Rust module-bundle API.

## Alternatives and smallest independent acceptance

Retain a single library with better sections if navigation gains do not justify
packaging complexity. Splitting files does not inherently reduce tokens,
monomorphization, binary size or proving cost; measure compilation separately.

First externalize existing modules for one pure and one witnessed/recorded
contract. Compile unchanged external consumers against both layouts, compare
public API/capabilities and original behavioral/refusal cases, and inspect the
complete bundle. Keep existing OUT_DIR `include!` fixtures on their default
layout until their path resolution and single-artifact registry bindings receive
separate bundle-aware checks. Test hostile names, macros, features, missing and
extra files, tampered hashes, interrupted publication and layout replacement.
An independent reviewer must verify the exact bundle and unchanged default
output. Changed snapshots alone do not establish compatibility.

## Related decisions and delivery limits

Read with [literal readability](readable-fixed-byte-literals-proposal.md),
[scoped imports](scoped-type-imports-proposal.md),
[linear execution](linear-generated-execution-proposal.md) and
[runtime/domain boundaries](runtime-reuse-and-domain-boundaries-proposal.md).
Owner acceptance and a bounded canary precede broader implementation. No build,
compiler/SDK/proof result or native Linux qualification is claimed here.
Historical ADR counts and receipts, Ledger 8/Forge evidence and held
EntryPoint/two-contract gates remain unchanged.
