---
title: Centralize runtime mechanisms and clarify compiler domain boundaries
date: 2026-12-04
decision_status: proposed
topics: [architecture, runtime, encoding, tooling]
assessed_implementation_revision: 0c8075019a21cd08538cdb8d2a4f7aa571cc6e66
delivery_status: selected-local-frame-and-reconstruction-slices-qualified-broader-research-open
---
# Proposal — Runtime reuse and cohesive domain boundaries

Status: **proposed for owner review**. Selected local query-frame and runtime reconstruction slices have bounded qualification. The broader ownership, encoding, transaction and invocation proposals below remain research; they are not all implemented. See the [readability guide](../guides/generated-rust-readability.md) for delivered scope. No numbered historical ADR ID or migration completion is claimed.

## Problem and evidence

The backend root module is 4,167 lines; `render_selected_with_refusals` spans
lines 3027–4155 (1,129 lines). It mixes admission, declaration discovery,
ledger layout, constructors, API families and output assembly. General native
emission repeats execution mechanics, while observed-call methods repeat
input/execute/output packaging.

Retained source composition demonstrates why wrapper-only compression has
limited reach in larger contracts:

| Artifact | Total bytes / lines | Final facade section bytes / share |
| --- | ---: | ---: |
| Coracle | 292,797 / 5,326 | 8,698 / 3.0% |
| microDAO | 262,546 / 5,166 | 18,045 / 6.9% |
| Ternary oracle | 152,570 / 3,313 | 54,962 / 36.0% |

These are physical committed-snapshot measurements at the assessed revision.
Sections include surrounding module syntax; they are not profiler results.
The existing [snapshot discipline](https://github.com/betsudo/compact/blob/0c8075019a21cd08538cdb8d2a4f7aa571cc6e66/tools/compact-rust-backend/tests/generated-snapshots/README.md)
already separates retained oracles, fresh rendering, compilation and behavior.

## Decisions and owners

| Boundary | Proposed responsibility and smallest slice |
| --- | --- |
| Contract admission/index | Extract validated names/references and type inventory from the root renderer without changing check order. |
| Constructor emission | Move initial state and initialization sequencing into one cohesive compiler owner. |
| Contract assembly | Assemble modules/exports from checked results; keep semantic checks in their domain. |
| Checked operation policy | Share crypto operand/type/encoding rules between pure and stateful consumers after their ordered child evaluation. |
| Public encoding | Add a borrowed fallible append interface for public FAB to avoid cloning aggregates only to encode them; retain owned conversion APIs. |
| Observed-call packaging | Consider one runtime helper for context creation, one recorded execution and call construction; generated entry-point/input identity and pre-callback validation remain explicit. |
| Recording adoption | Centralize private checked-read adoption; retain domain VM construction and native/recorded event distinctions. |
| Proof-data views | Read immutable transcript/op slices from the already owned recorded result instead of retaining duplicate cloned vectors. Keep captured input/output snapshot meaning. |
| Transaction reconciliation | First extract reconciliation unchanged; then index validated immutable offer inputs, outputs and allocations once, preserving refusal precedence. |
| Analysis | Build bounded call adjacency/facts once per render invocation; retain witness requirement and native private-output facts separately. |
| Qualification tooling | Share physical input binding, subprocess/receipt mechanics and test build support; retain each original fixture, assertion and refusal. |

The broad roadmap is not one implementation PR. [Linear execution](linear-generated-execution-proposal.md),
[literal readability](readable-fixed-byte-literals-proposal.md) and
[scoped imports](scoped-type-imports-proposal.md) have distinct acceptance scopes.

## Functional/domain rationale and alternatives

Prefer cohesive modules, algebraic data and explicit consuming functions over
additional service-class hierarchies. Existing typed slots already unify physical
paths and decoding across public, witness, native and recorded views. Keep that
owner. Existing pure semantics, checked effect plans and value lowering provide
extension points. Legacy profile/typed-plan implementations gated by `cfg(test)`
are useful differential oracles, not production admission alternatives to delete.

[Aiken's compiler](https://github.com/aiken-lang/aiken/blob/b298f3fe77a8f4704c79167294ab289f29c191fc/crates/aiken-lang/src/gen_uplc.rs#L308)
provides a concrete comparison for typed operations, reusable generated helpers
and explicit hoisting. [Its optimization guide](https://aiken-lang.org/optimizing-programs)
supports representative baselines and avoiding repeated traversal. These are
design inspirations; their VM cost model does not establish Compact performance.

Ordinary functions own execution mechanisms. Derives describe mechanical
representations; private declarative macros may share mechanical impl families.
A small Cell decoder cursor can reduce derive expansion, but field-representation
and FAB Cell decoding retain separate widths/errors. A body-wide macro would
hide sequencing and duplicate compiler authority. Blanket generated argument
builders, universal visitors and a second schema interpreter need measured
justification and are outside the first slices.

Related: [ADR0004](0004-derive-only-mechanical-rust-representation-rules.md),
[ADR0005](0005-use-a-typed-runtime-dsl-instead-of-a-body-wide-macro.md),
[ADR0012](0012-partition-the-ledger-adapter-by-value-domain.md),
[ADR0327](0327-independent-compiler-architecture-review-at-the-midpoint.md).
No historical decision, count or publication manifest is silently superseded.

## Verification, compatibility and delivery

Pure ownership moves should first preserve full output/capabilities and exact
diagnostic/source-origin ordering. Encoding work needs exact atom/alignment
order, opaque refusal timing, byte round trips and callback-once controls.
Reconciliation changes need duplicate and missing-input/refusal-order cases.
Do not deduplicate public input encoding with CellValue just because both encode
values. Preserve CompleteLedger versus observational trust boundaries.

Additive runtime contracts require explicit compatibility decisions; a breaking
existing generated/runtime contract requires ABI migration. Rebind changed
artifacts and retain old receipts. Report source bytes/tokens, expanded size,
binary size, build time, allocations and execution/proof cost separately.
Extend the finite readability corpus and use property-based differential cases
with shrinking where they test useful invariants. Test bodies and expected
results remain independent from shared runner mechanics.

Assign focused issues, owners and open milestones after RFC review. Keep
implementation in bounded slices with exact-head independent review. This
documentation-only publication performs no code generation, compiler/SDK/proof
run, funded application or native Linux qualification. Ledger 8/Forge archives,
ongoing Ledger 9 delivery and held two-contract/EntryPoint gates remain intact.


## Local read-only frame slices — 2026-12-04

Specialized action-free Counter and declared Cell returns now select the existing
runtime `CircuitFrame` after their original admission checks. Cell selection
follows field lookup, Cell-kind, physical index, declared result and identifier
validation. The final assembler requires no prior actions, witness requirements
or native private outputs. Actionful returns, including an empty Sequence, and
expression-form reads keep their original owners and accumulator layout.

The two checked return descriptors share frame assembly; Counter alone retains
its checked Uint64 conversion. Cell payloads move unchanged. The typed slot and
runtime Cell read still execute the original VM program and decoder. No new
runtime API, IR schema, capability or ABI is introduced.

All 179 render-domain cases and 16 original return guards pass locally in the
Linux ARM64 VM. A fresh current-emitter consumer passes two Cell VM cases plus
seven existing Counter/scope controls. The original source/IR/build script stay
unchanged. Field values include zero, one, the Uint64 boundary, a larger Field
and minus one. The canary compares full accepted context, wallet/output state,
all gas dimensions and actual malformed-state/decoder/zero-gas refusals with
independent direct slot reads. Its fixture shrinks another 239 bytes.

These are bounded local results. Non-Copy Cell payloads have AST controls here;
the VM canary uses Field/DefaultDB, non-Clone private state without a custom Drop
journal, and initially empty events. Broader corpus, proof/funded and native
Linux qualification remain separate gates. The proposal's other runtime and
compiler-owner follow-ups are not completed by these slices.

## Local adapter reconstruction — 2026-12-04

Reconciliation with #491/#506/#622/#683 selects the existing [#687](https://github.com/betsudo/compact/issues/687)
under #815 rather than creating a duplicate runtime issue. Both functional
adapters now have one private typed `from_frame(frame, bindings, witnesses)`
constructor. It only reconstructs the original three fields, in their original
order; native `CircuitFrame` and recorded `RecordingFrame` remain distinct.
Callers still resolve their typed slot and complete the original fallible
operation before moving these parts. No consuming `self` closure, shared adapter
trait, extra bound, public API, codec, VM operation or effect abstraction is added.

The 89 syntactic reconstruction sites include unexpanded witness/Merkle macros
across ten files. Their combined handwritten source changes from 57,464 to
52,026 bytes: 115 added and 441 removed lines, net 326 fewer. Constructor helper
overhead is included. This is source reduction, not generated-source, expanded
code, allocation, stack, binary-size or execution/proof performance evidence.
All 67 existing functional runtime laws pass with `experimental-functional`,
serially in the pinned Linux ARM64 Docker VM. They retain native/recorded state,
query replay, gas, witness, ownership and first-refusal assertions. Their source
and assertions are unchanged; no new tests merely mirror the constructors.
Exact-source review accepts this mechanical implementation scope. The reviewer
participated in slice selection, but did not author the implementation or execute
its tests; this is not an independent architecture or execution qualification.

Borrowed public FAB remains research. Observed-call opaque checks already run
before encoding and callbacks; encoding a borrowed opaque leaf still copies its
bytes into the owned atom. The pinned SDK's blanket `From<&T> for Value` itself
clones, so a reference-only spelling change is not an allocation improvement.
A useful aggregate append contract needs its own measured design and fallible
boundary checks. It is not replaced by this reconstruction cleanup.

#687 stays open for applicable broader qualification and evidence reconciliation.
No fresh proof, funded application, transaction replay, native Linux frontend or
native macOS generated-runtime result is implied. Old proof/Forge/Ledger 8
evidence and the held invocation/two-contract gates remain intact.
