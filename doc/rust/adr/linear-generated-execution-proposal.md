---
title: Present checked execution as flat consuming Rust steps
date: 2026-12-04
decision_status: proposed
topics: [architecture, generated-api, functional]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: not-implemented
---
# Proposal — Linear generated execution

Status: **proposed**, with two implementation slices requiring separate
qualification. This document does not enable experimental APIs, change defaults
or allocate an ADR ID.

## Problem and measured current state

General native emission still constructs context replacement, gas addition and
private-output adoption individually. The runtime already owns the same
mechanism in [CircuitFrame::apply/finish](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/runtime-rs/src/context/frame.rs#L138).
Existing frame emission is deliberately selective.

The experimental functional path already has one checked graph and shared
native/recorded body. Its [sequence renderer](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/recorded/effect_plan/functional_render.rs#L142)
nests the remaining sequence inside every `.bind` closure. The retained DID
functional file measures 4,056,694 bytes, 27,469 lines, 3,298,840 leading spaces
(81.3% of bytes), and maximum indentation 400 spaces. These are static physical
source measurements, not fresh rendering or execution results.

## Decision and illustrative after

First extend existing native frame lowering through one non-witness query:

```rust
let frame = CircuitFrame::new(context);
let (frame, value) = frame.apply(|ctx| checked_operation(ctx))?;
Ok(frame.finish(value))
```

Separately, probe straight-line functional lowering using the existing consuming
executor traits, whose operations already return `Result<(Self, T)>` or
`Result<Self>`:

```rust
let (executor, address) = executor.read(address_slot)?;
let digest = checked_digest(address)?;
let executor = executor.write(digest_slot, digest)?;
Ok(executor.finish(()))
```

The second example is an illustrative lowering shape, not shipped API usage.
It consumes the existing checked graph and uses both existing target adapters.
Branches remain conditional and execution finishes exactly once. No new semantic
IR, universal mutable executor, interpreter, or public body-wide macro is needed.

## Why functional-language inspiration helps

[Gleam use](https://tour.gleam.run/advanced-features/use/) presents callback
sequencing at flat indentation. [Aiken control flow](https://aiken-lang.org/language-tour/control-flow)
uses expression blocks and pipelines. The transferable goal is a reviewable
sequence of typed bindings. Rust can express it through ownership and `?`.
Compact's bounded arithmetic, static proof shapes, error identity and ordered
effects retain their own semantics; language syntax is not an interoperability
specification. Aiken runtime recursion and fail-fast reordering do not authorize
changing Compact's accepted ordering or bounded-loop decisions.

## Ownership and safety conditions

Compiler-owned admission, operation choice, bindings, branches and source
identity remain explicit. Runtime frames/adapters own state, gas and transcript
adoption. The current outer `.bind` intentionally prevents eager evaluation of
later clones, operands, defaults and fallible pure calls after failure.
Flattening is valid only where the previous `?` has already propagated failure.
Keep branch-local scopes, temporary destruction, witness count and order,
private-state adoption, exact event/Verify/FAB ordering and all gas dimensions.

This extends [ADR0005](0005-use-a-typed-runtime-dsl-instead-of-a-body-wide-macro.md)
and [ADR0069](0069-retain-generated-values-according-to-compact-type-copyability.md).
It does not supersede them or remove test-only historical lowering oracles.
Private helper hoisting is a later experiment: capture tuples and generic bounds
can introduce their own complexity.

## Verification and limits

For native frames, begin with a Counter read and retain a witnessed/nested
control. For functional flattening, begin with one straight-line checked program
and an unchanged effectful branch control. Compare native/recorded result,
serialized state, private state, exact public/private transcripts, four-dimensional
gas, left-to-right operands, first-error traces and exactly one finish. Inject
failure at each step and assert no subsequent operand/callback runs.

Check public signatures and external consumers, source maps, macro behavior and
Clippy. Measure source bytes, non-whitespace tokens, AST/closure depth, clean and
warm consumer build cost, stack/RSS and allocations separately. Generic runtime
functions may still monomorphize; a shorter source is not proof of a smaller
binary. Keep exact source/artifact/proof bindings, independent verification and
funded default-strict application/replay where a changed slice requires them.

## Tracking and delivery

The companion RFC supplies the proposed sequence. Assign separate issues and
owners to native-frame and functional-rendering slices before implementation.
Owner acceptance, native Linux qualification, held EntryPoint and real
two-contract qualification remain separate gates. No build, proof or CI result
is claimed by publication of this proposal.
