---
title: Research generated contract tests with independent expected behavior
date: 2026-12-04
decision_status: proposed
topics: [testing, generated-api, interoperability, provenance]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: local-manual-fixture-prototype
---
# Proposal — Generated contract test cases

Status: **owner-requested research, pending a design decision**. This is not a
requirement to implement test generation in the first readability PR. No new
automatic test-generation option or numbered historical ADR ID is introduced.
The local prototype below supplies focused evidence, not whole-corpus coverage. Track
research in [#817](https://github.com/betsudo/compact/issues/817), under
[#810](https://github.com/betsudo/compact/issues/810) and [RFC #809](https://github.com/betsudo/compact/discussions/809).

## Problem and existing evidence

Generated test plumbing could reduce repeated setup and expose type/codec,
pure-operation and stateful boundaries consistently. The generator cannot infer
an application's intended behavior from method names or derive its expected
answers from the same implementation being tested.

The current [List bytes test](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tests-rust-backend/adt-list-bytes/tests/adt_list_bytes.rs#L84)
loads a TypeScript oracle and compares initial/after-state bytes, result, gas,
effects and Verify shape. [WitnessScript](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/testkit-rs/src/witness.rs#L19)
already provides an owned answer queue and invocation journal; ordinary typed
adapters implement each generated `TryWitnesses` interface. Reuse these patterns
with an explicitly compatible runtime/SDK matrix rather than replacing them.

## Proposed responsibilities and examples

Generate typed invocations, fixture decoding and assertions against reviewed
case data. Keep expected behavior with the original test, an independent
reference model, known vectors or mainstream TypeScript captures.

| Test family | Generated mechanics | Independent authority |
| --- | --- | --- |
| Representation | Construct declared types; encode/decode and invoke malformed inputs | Exact known bytes/atoms/alignment and expected refusals; round trips supplement these |
| Pure semantics | Call typed functions over finite boundary cases or property inputs | Original assertions, reviewed laws with preconditions, or independent reference results |
| Stateful execution | Set up constructors/contexts, scripted witnesses, native/recorded calls and replay | Original expected state/result/effects/transcripts, witness order, refusal and gas dimensions |

For example, a reviewed case might supply the following data; this is an
illustrative case description, not a shipped file format or inferred law:

```json
{
  "case": "declared-uint8-maximum",
  "input": 255,
  "expectedValueAtomsHex": ["ff"],
  "invalidInput": 256,
  "expectedRefusal": "UnsignedOutOfRange"
}
```

The runtime already checks concrete Uint alignment/encoding independently in
[bounded_uint.rs](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/runtime-rs/tests/bounded_uint.rs#L99).
Generated tests should exercise the actual generated declaration or circuit
boundary with reviewed cases, not merely repeat that primitive test everywhere.
Preserve the complete typed refusal and its fields in actual assertions; the
short label above is illustrative. Bounded arithmetic laws require overflow
preconditions. Native summed query gas and replay gas remain separate measures.

## Oracle independence and ownership

The test generator owns setup, typed binding, deterministic case enumeration
and reporting. Original fixtures and assertions remain explicit and independent
from shared runner mechanics. Witness fixtures supply reviewed answers and
expected invocation order, including injected errors and inactive branches.
Never synthesize successful witnesses to make an arbitrary circuit pass.

Do not set `expected = generated_function(input)`, derive expectations from a
freshly updated golden, or treat a compiler-produced capability report as proof
that the corresponding operation executed. Encode/decode round trips can share
a bug; native/recorded equality can share a checked-plan bug. Pair these useful
properties with independent expected values and refusals. Preserve original
mainstream tests even when generated cases overlap them.

## Packaging, compatibility and smallest canary

Research separate opt-in test files or an external consumer package. Keep
default production output, dependencies and features unchanged. User-owned
assertions and adapters belong outside an output directory that the compiler
replaces. Hash-bind copied case/oracle files, input source/compiler/runtime
versions, test generator version and seeds. Any generated files join the complete
output manifest and existing staged publication boundary. Do not mix developer
private witness data or secret material into published fixtures.

First select one generated struct with an independently specified FAB vector
and exact malformed-input refusal, then one existing original stateful case
with a scripted witness failure. Compile unedited external consumers and check
callback-once, first-error and no-later-callback behavior. Require a deliberate
test mutation, such as a changed expected atom order or refusal, to make the
suite fail; restore the reviewed case afterward. Record that negative control
separately. An independent reviewer verifies case authority, assertions and the
actual generated boundary under test before extending coverage.

## Related decisions and limits

Read with [literal readability](readable-fixed-byte-literals-proposal.md),
[scoped imports](scoped-type-imports-proposal.md),
[linear execution](linear-generated-execution-proposal.md),
[runtime/domain boundaries](runtime-reuse-and-domain-boundaries-proposal.md) and
[module layout](generated-rust-module-layout-proposal.md). Assign an owner and
bounded implementation issue after the research decision. Test generation does
not create recording/proof eligibility, port an unexecuted original suite, or
qualify skipped/unsupported cases. No implementation, measured coverage,
cryptographic proof, funded application or native Linux result is claimed.
Historical receipts, Ledger 8/Forge and held EntryPoint/two-contract gates stay.


## Local prototype — fresh generated modules with independent consumers

The existing functional_linear standalone manual consumer now hosts three
raw-body journal/adapter cases, four native/pure/facade resolver cases, and two
complete Program ingress cases. A retained backend-constructed IR fixture
provides the unusual original source keys. Actual renderers export the Rust
module, bodies and checked review assets into new caller-owned paths; mandatory
compile-time includes have no fallback. No generated body is checked in as a
handwritten equivalent and no expected answer is derived from emitter output.

The scalar Program oracle uses independent base-16 literals in two argument
orders, plus explicit finish/Drop and native/recorded assertions. The native
oracles retain distinct positional values through raw/prelude/Unicode/callee
collisions. All nine cases execute against the existing runtime and pinned SDK
in the bounded Linux ARM64 VM; package/lock identity and exact generated bytes
are recorded separately. This establishes that generated test plumbing can be
reused while keeping expected behavior independently reviewable.

It is a manual fixture prototype, not a public test-generation command. Automatic
case discovery, adversarial witness/refusal cases, original upstream-suite
coverage, proof/funding/replay and native Linux qualification remain separate
work. Checked-program JSON is review-only and unknown consumed source stays
unknown; this backend fixture does not establish frontend/source issuance.
