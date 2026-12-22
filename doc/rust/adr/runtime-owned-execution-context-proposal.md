---
title: Reuse runtime-owned execution state in generated Rust
date: 2026-12-04
decision_status: proposed
topics: [architecture, generated-api, runtime, effect-ordering]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: not-implemented
---
# Proposal — Runtime-owned execution context

Status: **owner-requested research, pending a design decision**. Track in
[#818](https://github.com/betsudo/compact/issues/818), under
[#810](https://github.com/betsudo/compact/issues/810) and
[RFC #809](https://github.com/betsudo/compact/discussions/809). This proposal does
not automatically expand the current #811/#812 implementation scope or allocate
a numbered historical ADR ID. Inspection included local integration revision
`9f2cbd7eba6c7f0977fcd101f8c42b083c3983b6`; source anchors below identify the
published baseline. No execution or qualification result is claimed.

## Problem and existing owners

Generated native bodies still transfer `context`, sum query cost, append private
outputs, meter witness reads, and assemble results repeatedly. The DID example
manually performs witness bookkeeping in
[`did-adoption/lib.rs:1331–1341`](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tests-rust-backend/did-adoption/lib.rs#L1331),
and nested-call bookkeeping at lines 1415–1430. The runtime already owns most of
this machinery; the main opportunity is wider compiler reuse of those owners.

- [`CircuitFrame`](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/runtime-rs/src/context/frame.rs#L24)
  owns native successor context, summed cost and private FAB outputs. Existing
  `apply`/`finish`, metered witness methods and exact-output variants avoid manual
  merging. Its identity/Zswap helpers already append their prescribed outputs.
- [`RecordingFrame`](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/runtime-rs/src/recording.rs#L84)
  additionally owns initial state, identity/intents and ordered Verify operations.
  `call_local` admits only its checked local-helper boundary; it is not a generic
  adapter for an arbitrary native state-changing call.
- Typed slots already own declared paths and delegate VM queries. Functional
  `NativeLedger8` and `RecordedLedger8` delegate to the corresponding frames;
  their historical names do not establish which SDK matrix has been qualified.
- Generated functional
  [`Program::execute_native` / `execute_recorded`](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/src/recorded/effect_plan/functional_items.rs#L444)
  already hide binding/interpreter/witness-adapter setup around one checked body.
  Constructing a request performs no execution.

## Illustrative generated-body changes

Current native bookkeeping resembles:

```rust
let step = ledger_slots::round.read(context)?;
let context = step.context;
total_cost += step.gas_cost;
let value = step.result;
// Later: assemble CircuitResult from context, cost and private outputs.
```

The existing runtime can instead express:

```rust
let (frame, value) = frame.apply(|context| ledger_slots::round.read(context))?;
// Other checked Rust expressions and operations remain explicit and ordered.
Ok(frame.finish(value))
```

The compiler still inserts the existing Counter-to-Compact-Uint conversion when
required. This sketch does not replace that conversion or change result types.
Initialize the frame once at the execution boundary. A fresh frame cannot adopt
already accumulated manual cost/transcripts: no existing `from_parts` or
`from_result` bridge exists. Do not mix the two representations by dropping a
partial result's fields.

For a witnessed body, existing frame methods can replace meter creation, private
state adoption, cost addition and FAB insertion:

```rust
let (frame, reduction) = frame.try_witness_metered(|context, meter| {
    witnesses.getSchnorrReduction(
        context.witness_context_with(LedgerView {
            state: context.query.state.get_ref(),
            meter,
        }),
        challenge,
    )
})?;
```

The contract-specific `LedgerView` projection remains generated. A private
projection helper may later centralize its repeated construction; runtime code
must not guess a contract's fields or manufacture witnesses. Exact opaque-bearing
outputs retain the separately selected `try_witness_metered_exact` transport;
ordinary aligned conversion is not a universal substitute.

## Responsibility and effect boundary

| Concern | Runtime owner | Compiler / caller responsibility |
| --- | --- | --- |
| Context succession and result assembly | Consuming native/recording frame | Select the admitted operation and preserve control flow and return conversion |
| State paths and VM operations | Typed slots and official ledger adapters | Emit declaration-bound descriptors and reject unsupported shapes |
| Query and witness-read cost | Context methods, meter and frame accumulation | Preserve query order and policy; per-query gas limits differ from summed execution gas |
| Private state and transcript | Frame adopts successful callback result and prescribed FAB | Typed witness identity, argument evaluation, exact/aligned output strategy and callback order |
| Identity, events and Zswap intents | Existing context/frame methods and recording state | Caller explicitly supplies execution identity; retain event order and missing-identity refusals |
| Initialization | Constructor context/result transfer | Preserve constructor-specific result policy, state shape and address semantics |
| Replay and preparation | Existing trace/call adapters | Explicit observed state, verifier, randomness, source/artifact binding and replay checks |
| Funding and network trust | Application/SDK integration | Select wallet, fees, network and provenance; execution context is not authorization or finality |

`CircuitContext::from_contract_state` explicitly requires the caller to associate
the snapshot with its address and establish provenance. Keep this boundary.
`ConstructorResult` does not expose a circuit's cost/private-transcript fields;
do not silently change its policy while introducing a constructor helper.
Keep `ownPublicKey` as the configured execution identity, not an inferred wallet
identity. Native recording, proof eligibility, proving, strict application and
funded replay remain distinct operations.

## Priority and relation to existing work

1. **Extend [#813](https://github.com/betsudo/compact/issues/813):** migrate one
   checked non-witness query through `CircuitFrame`, then selected native nested
   calls and witnesses. Reuse the authoritative return/operation checks; do not
   add another whole-circuit shape recognizer before general admission. A checked
   query-return descriptor can let the existing assembler choose presentation
   without duplicating field/type/name policy.
2. **Continue [#814](https://github.com/betsudo/compact/issues/814):** simplify
   functional sequencing over the same checked graph and both existing adapters.
   A successful straight-line executor can use ordered `let`/`?`; branches remain
   lazy. Preserve suppression of all later operands and callbacks after failure.
   Ordinary Rust method arguments are eager, so shortening `.bind(...)` into a
   chain with eagerly evaluated fallible arguments is unsafe.
3. **Consider only after measurement:** additional typed slot/frame convenience
   methods or a contract-local witness projection helper. Existing `apply` is
   sufficient for the first canary; adding every operation twice would move
   boilerplate rather than remove it. Constructor helpers need their own bounded
   design because they have a different result policy.
4. **Separate public ergonomics decision:** immutable generated requests already
   hide setup through `execute_native(context, witnesses)` and
   `execute_recorded(context, witnesses)`. An optional consuming invocation/session
   facade could bind these inputs once, but it introduces lifecycle, retry and
   per-call accounting questions. Keep current public functions and typed results
   compatible; do not add this surface merely to shorten internal bodies.

No ambient global or thread-local execution context, invisible network/IO,
implicit wallet funding, automatic proof acceptance, body-wide macro or new
universal DSL is proposed. Rust modules and existing typed execution owners are
the intended reuse mechanism.

## Verification and limits

First qualify the actual regenerated non-witness query, not only a retained
fixture. Compare exact result/state/private state/effects, all cost dimensions,
and typed malformed-state/target/result refusals. Preserve original observer and
first-error ordering. Then add a witness/nested-call canary comparing full private
FAB, one callback per source occurrence, failure prefixes and inactive branches.
Keep native query gas separate from batched replay gas.

Useful existing controls include `stateful/returns/diagnostic_tests.rs` and
`guard_tests.rs`, render `counter_read_returns_uint64`, `runtime-rs/tests/context.rs`,
`exact_witness_output.rs`, `recording_local_boundary.rs`, and functional consumer
tests for local calls, kernel identity, collections and inactive branches.
Existing assertions are starting controls, not evidence that a new emitter path
has executed. Request/native/recorded parity alone is not independent proof of
Compact semantics. Measure generated bytes/LOC and compilation separately;
runtime reuse does not establish smaller binaries or proving cost.

Read with [linear execution](linear-generated-execution-proposal.md) and
[runtime/domain boundaries](runtime-reuse-and-domain-boundaries-proposal.md).
This source-only proposed design leaves historical receipts, Ledger 8/Forge,
session 2's delivery resources and held EntryPoint/two-contract gates unchanged.
