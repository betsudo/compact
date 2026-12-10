# Generated Rust readability — local integration plan

Status: **active local implementation**, 2026-12-04. Parent [#810](https://github.com/betsudo/compact/issues/810),
[RFC #809](https://github.com/betsudo/compact/discussions/809). Starting published
implementation: `0c8075019a21cd08538cdb8d2a4f7aa571cc6e66`; proposed ADRs:
`6af9df102cd4f4703fd4d0304b3f3caebf6b207f`.

## Delivery contract

The owner authorized autonomous local refactoring in an isolated worktree while
session 2 continues Ledger 9 delivery and long-running qualification. Keep all
selected slices on one `codex/rust-ast-readability-integration-20261204` branch
for **one eventual PR**, with reviewable signed/DCO commits. Approximately
10k–20k changed lines, including necessary generated-output updates, is a
planning target. Do not pad the diff or broaden semantics to reach it. Report
handwritten, generated and documentation deltas separately. Implementation push,
PR creation, CI and merge require later publication authorization.

## Ordered work and exit criteria

| Slice | Issue / ADR | Exit before moving to the next semantic scope |
| --- | --- | --- |
| Exact byte-literal presentation | [#811](https://github.com/betsudo/compact/issues/811), [ADR](../adr/readable-fixed-byte-literals-proposal.md) | Preserve every byte/length and refusal; keep numeric Field/wide-uint and opaque carriers unchanged; focused render/compile checks and independent review. |
| Scoped execution-module type imports | [#812](https://github.com/betsudo/compact/issues/812), [ADR](../adr/scoped-type-imports-proposal.md) | Deterministic syn paths/imports, qualified collision fallback, unchanged nominal types, hostile names, lint/source-map and syntax-sensitive derive controls. |
| General native consuming frames | [#813](https://github.com/betsudo/compact/issues/813), [ADR](../adr/linear-generated-execution-proposal.md) | Start with one non-witness query; preserve serialized state, private state, result, witness/order/failure traces and all gas dimensions. |
| Flat experimental functional sequencing | [#814](https://github.com/betsudo/compact/issues/814), same ADR | One straight-line program plus retained branch control; previous failure suppresses all later operands/callbacks; preserve one checked graph and both adapters. |
| Selected runtime/owner improvements | [#815](https://github.com/betsudo/compact/issues/815), [ADR](../adr/runtime-reuse-and-domain-boundaries-proposal.md) | Select by measured benefit; create focused children before a new domain implementation; reconcile existing #491/#506/#622/#683/#687. |

Qualification began with #811. Selected local slices now have bounded Linux
ARM64 VM compilation and execution evidence; the native macOS startup issue and
native Linux frontend qualification remain separate. The dated progress ledger
retains earlier failures and unqualified stages rather than describing current
completion. Full retained-corpus, identity-successor and integrated gates remain
open. Intentionally regenerate reviewed current outputs through the changed
emitter, compare exact bytes and preserve all historical receipts.

## Additional research requested by the owner

- [#816](https://github.com/betsudo/compact/issues/816): opt-in multi-file generated
  Rust package. Evaluate `lib.rs` plus types, slots, witnesses, pure circuits,
  native execution and recorded domains using Rust modules. Preserve default
  single-file rendering, public paths, atomic publication, source maps and
  all-file manifest/provenance binding. Research does not preapprove a package
  redesign in this PR.
- [#817](https://github.com/betsudo/compact/issues/817): useful generated-contract
  tests. Separate generated harness mechanics from retained independent oracle
  assertions; investigate byte/codec invariants, negative consumer controls,
  original TS/native/recorded cases and justified metamorphic properties. Missing
  expectations must be explicit, not converted into generated success claims.
- [#818](https://github.com/betsudo/compact/issues/818): runtime-owned context
  plumbing. Map residual generated state/gas/witness/transcript adoption to
  existing frames and executors, primarily extending #813/#814. Investigate
  public invocation ergonomics separately; retain explicit identity, resources,
  trust/funding, replay and proof boundaries. No ambient execution context or
  new universal DSL is implied.
- [#819](https://github.com/betsudo/compact/issues/819): preserve source argument
  names in free/internal circuit functions where safe. Continue the deliberately
  deferred part of #166/ADR0067 using the existing allocator and a reviewed
  body-aware collision policy; retain deterministic fallbacks and original source
  binding keys. Keep this naming follow-up separate from importing type paths.

These tracks began as bounded research. The #819 implementation and #817 manual
fixture prototype now have local qualification recorded below; multi-file
packaging and wider invocation/context redesign remain research. Rust modules
and domain types are preferred to an OO class hierarchy or universal framework.

## Resource and verification policy

- Preserve session 2's source, checkpoints, stores, services and active targets.
  No shared target writes, broad cleanup, CI dispatch or full proof campaign.
- Register exact owned worktree/target paths with iteration-disk-cleanup. Check
  Data free space before builds; require at least 50 GiB before a large batch.
- Prefer offline, one-job, nonincremental, debug-symbol-free focused targets.
  Set and record wall/RSS/disk limits. Stop and retain the terminal result if a
  budget is exceeded; do not retry an identical heavy batch repeatedly.
- Run focused checks once per material change. Broaden tests only when a new
  failure, semantic scope or unresolved concern justifies it. Schedule the final
  integrated gate with resource availability rather than repeatedly running it.
- Independent reviewers bind their verdict to actual source/commit and checked
  scope. Source/AST checks, compiled tests, runtime/TS, proofs, strict funded
  application/replay and native Linux are separate claims.
- Keep exact input/output/source and proof identities. Existing Ledger 8/Forge
  archives, original assertions/refusals and held EntryPoint/two-contract gates
  remain intact. Remove owned rebuildable outputs when not needed; preserve
  source commits, diffs, logs and receipts.

## Progress ledger

- Planning and linked issue inventory created; broad Ledger 9 delivery remains
  session 2's responsibility. The four ADRs remain proposed until their selected
  implementation slices are reviewed and qualified.
- #811 implementation started. No focused test or generated-consumer success is
  implied until a command result is recorded in a dated amendment below.

### 2026-12-04 — First byte-literal source slice

Local signed/DCO commit `b8a59b3ab` changes only checked fixed-byte literal
presentation, updates current presentation assertions, and adds a narrowly
guarded test-only historical comparison adapter. Frozen old-oracle sources stay
unchanged. A public-render probe covers empty bytes, DID ASCII/padding, UTF-8
versus raw FF, escaping/NULs and all 256 byte values; its intended Rust execution
checks independently supplied decimal arrays. These tests are written, not yet
qualified as passed.

Independent Codex source review verified all 15 changed/new Rust file hashes
before and after inspection and returned **PASS_SOURCE_ONLY**, no actionable
findings. Changed-file Rust syntax/format and `git diff --check` pass.

One offline one-job `cargo +1.99.0 test --locked --offline -p
compact-rust-backend --test byte_literal_readability -- --test-threads=1` attempt
stalled at the first proc-macro2 dependency build script, before tests started.
It was stopped after 182.103 seconds; exit -15, sampled process-tree peak about
131 MiB, owned target about 1.2 MB. A process sample showed only `_dyld_start`;
no cause or Daybreak diagnosis is inferred. Preserve the diagnostic and terminal
receipt. The owned target was removed after confirming processes and open files
were gone. No identical retry, full suite, SDK/proof or CI batch ran.

**Still open for #811:** actual compiled checks and original ordering controls,
emitter-driven snapshot regeneration and exact-byte comparisons, representative
DID qualification and final integrated review. Keep the issue open. Source-only
approval is not implementation acceptance. Proceed with bounded source work on
#812 while the local execution obstacle and shared-machine budgets are recorded.

Research #816/#817 now has local proposed ADR drafts with module/package and
independent-oracle test canaries. They do not add generated-file or test options.

### 2026-12-04 — Scoped-import prototype and context research

#812 has a test-only AST prototype. The library includes it only under
`cfg(test)`; default rendering never calls it. Source controls exercise names,
relative path heads, conditional imports, raw identifiers, QSelf, macros,
determinism and opaque scopes. They have not executed. Independent source review
identified lexical `runtime` shadowing, parent-import capture through child
globs, and inherited macro lookup as cases requiring conservative fallback.
Keep production integration held until corrected source review, actual compiled
controls, external-consumer hygiene and intentional snapshot review are complete.

The #818 research proposal finds that consuming frames and functional Program
facades already own most desired context handling. General native lowering
should reuse them under #813 before introducing another context/session layer.
Private generated-body plumbing and public invocation ergonomics have separate
compatibility and accounting boundaries. This research adds no runtime API.

The corrected #812 prototype is preserved in local signed/DCO commit
`e80b27832`, with 28 AST controls written and none executed. Exact-source
independent re-review returned **PASS_SOURCE_ONLY_INERT_TEST_PROTOTYPE** after
verifying shadowed qualifiers, nested-module capture and inherited/rebound macro
fallbacks. Unknown root/module scopes remain untouched; only closed compiler-owned
leaf scopes are candidates. This is not a general Rust name resolver. Default
rendering has no call to the pass. Compiled controls, real generated-consumer
hygiene (including include-based consumers), corpus/diagnostic checks and a
measured import threshold remain required. Repetition count alone does not
guarantee smaller output for tiny modules.

All implementation commits remain local on the one integration branch; no PR,
implementation push or CI dispatch occurred. No owned Cargo target remains.
The worktree is retained for follow-up and tracked in the resource ledger.

### 2026-12-04 — First general native query frame

#813 now has a bounded source implementation for the specialized, action-free
Counter-read return. The existing return owner performs the original field,
kind/index, result-type and ledger-identifier guards before constructing a checked
descriptor. Circuit assembly chooses the existing `CircuitFrame::apply/finish`
layout only afterward, using the final witness/private-output facts. Actionful
bodies (including empty Sequence IR actions) and expression-form Counter reads
retain their original accumulator layout. Early selective frame admission,
public signatures, full-width conversion, runtime APIs and dependencies stay
unchanged. This is the first source slice, not broad native-frame acceptance.

Renderer controls retain the original result-type refusal and cover both fallback
forms. A new test in the existing `scope-identity-source` package renders retained
schema-20 IR through the current backend during its ordinary build. It compares
query-only and actionful execution against direct SDK slot operations: zero/one/
full-width results, canonical state bytes, effects, non-Clone private state,
transcripts/events, nondefault identity/wallet/output cursor, policy and all four
gas dimensions. Malformed states, overflow and zero-gas refusals are written
controls. **None of these tests have executed.** No checked-in generated output
has been manually edited or refreshed.

A bounded standalone diagnostic compiled a tiny Rust executable successfully;
its execution then timed out after 15 seconds (15.285 seconds total, exit -9).
The earlier dependency build-script stall therefore remains an obstacle before
project tests execute. These observations do not establish its cause. No
identical Cargo retry or security/trust-setting change was attempted. Terminal
receipts are retained; the owned 456 KiB diagnostic target was removed after
confirming no live process or open file used it.

#818 research confirms that functional `Program::execute_native/execute_recorded`
already hide interpreter, binding and witness-adapter setup. The next #814 seam
is private `Renderer::sequence` plus result finalization. A later inert probe can
flatten one already-checked Copy-valued sequence with ordered `let`/`?`, retaining
both existing adapters and one finish. Branch/callback laziness and owned-value
destruction order require their own controls before broadening; no new ambient
context or runtime Program service is needed. This follow-up is research only.

The four-file Counter source slice is preserved in signed/DCO commit
`2eeefedf1c481ff809afe4f7f8445d0fa87634b9`. Independent review binds the final
source manifest `8df16e7811217f7ac3c7547c80623afcfaca0eddd2cbe0154b912a6e2c691923`
and returns **PASS_SOURCE_ONLY**, with no actionable findings. Rust formatting
and diff checks pass. Compiled backend tests and the current-emitter SDK canary,
consumer linting, corpus output/capability comparison and required execution
qualification remain open; the source commit is not acceptance of #813.

#819 research confirms the retained DID names `msg`, `signature`, `pk` and the
existing shared allocator. The [proposed decision](../adr/source-argument-names-proposal.md)
preserves readable names only under a body-aware collision policy: generated
locals/prefixes, unqualified callees and constructors, raw/normalized names and
Rust's Unicode identifier equality must remain safe. No naming code changed.
General/selective native headers are the first proposed coordinated owners;
recorded ingress/forwarding, witnesses and constructors remain later sub-slices.

### 2026-12-04 — Inert flat functional probe

#814 now has a test-only child module; normal rendering and Program assembly do
not invoke it. It borrows an already checked/projected FunctionalProgram, reuses
the existing Copy classification and pure/Cell syntax owners, and restricts
carriers/operations to a small straight-line subset. An immediately invoked
Result-returning closure contains ordered `?` barriers and returns `(executor,
result)`; finalization stays outside. A typed local alone would not have supplied
that error boundary. Runtime traits, both adapters and public APIs are unchanged.

Four AST tests are written and unrun. The read/add/write canary is a constructed
backend Contract passed through the authoritative checker/projector; it is not
new frontend/source qualification. Retained `read_marker` source/IR is a separate
control. Branch, call, witness and owned-parameter controls retain legacy rendering;
the fold control is excluded at its vector ingress, so it does not qualify fold
body handling. Actual generated-consumer execution, first-error/suppressed-operand
and executor-Drop journals, both real adapters and measured output/compile costs
remain required before any default integration. Copy values do not imply a
drop-free executor.

After Data free space increased from about 65 GiB to 130 GiB, one bounded startup
retry compiled the same tiny source in 0.629 seconds. Execution still timed out
at 15.002 seconds (15.632 total, exit -9). This establishes no cause for the
startup failure. No Cargo retry followed. The owned diagnostic binary was removed
after open-file/process checks; input and terminal receipts remain. Further disk
variation alone is not a reason to repeat this probe.

### 2026-12-04 — Focused Linux VM qualification and first import consumer

Source revision `14344114fc3275dda7cee8a06c08bf8b0abc7267` now has **172 distinct
passing focused tests** in a Docker Desktop Linux ARM64 VM. The groups are two
byte-literal tests, 28 import AST controls, 16 original return diagnostic/guard
tests, four inert linear-probe AST controls, ten state-validation render tests,
105 pure-native controls, three current-emitter Counter SDK tests and four
original scope-identity tests. One pre-existing, explicitly manual probe-export
test remains ignored. This is focused execution, not a coverage percentage or a
full-suite result. The SDK test build rendered current IR through the current
backend; generated source, inputs, source files and test results are fingerprinted.

The first Linux build exposed an unavailable Syn `Debug` implementation in the
byte test's panic message. Signed/DCO commit `14344114f` uses the existing token
display instead; independent review confirmed all assertions and dependencies
unchanged. Three existing pure execution probes initially failed on the runner's
non-executable `/tmp` mount. They passed when rerun with scratch files in the
owned executable build directory. Preserve both failed receipts and corrections;
do not hide these setup/compile failures or count them as behavior passes.

The first actual #812 consumer pair also passed seven unchanged scope/Counter
SDK assertions **per variant**. Those repeat existing cases against different
artifacts; do not add them to the 172 distinct-test count. The formatting-only
control exactly equals the current generated input (43,865 bytes). Applying the
exact inert import pass yields 41,823 bytes, a 2,042-byte reduction for this one
fixture. The real include-wrapper and original fixture/test bytes were retained.
Both resolved SDK graphs match the original lock's external versions, sources
and checksums. No package/dependency upgrade is part of this refactoring.

Artifact inspection rejected an earlier shortened-consumer run: identically
named disposable Cargo packages reused the control artifact in the shared owned
target. The corrected harness uses distinct Cargo package names with the same
explicit public Rust library name. Separate compiled OUT_DIR source hashes and
test binaries now identify the two variants. Do not treat the rejected run as
shortened-code acceptance. This cache issue is separate from the macOS launch
failure, which also reproduces without Cargo.

**Still open:** current DID and witness/macro/negative-consumer qualification,
parent-scope import safety and measured thresholds, default import integration,
intentional corpus regeneration/capability review, flat functional execution and
Drop/operand/real-adapter journals, broader frame work and selected owner
refactors. The current leaf-only import prototype leaves native DID
`ledger_contract` signatures qualified; it is not the final answer to that
readability problem. #819 remains a proposed naming follow-up.

The Linux runs used one CPU, a 3 GiB memory cap, offline dependencies, read-only
project/shared caches and an exclusive target. Existing Midnight services and
volumes stayed untouched. This establishes no native macOS pass, bare/native
Linux hardware gate, fresh cryptographic proof, funded application/replay, CI or
broad milestone completion. No implementation was pushed or PR opened. Keep the
warm owned Linux target and pinned Rust image only for active qualification
follow-up; all completed test containers and tiny macOS probe targets were removed.

A dedicated macOS investigation reproduced the startup wait with fresh C,
Rust 1.99 and Rust 1.88 executables. Each correlated PID waited before `main`;
no direct Nix dependency, shared compiler target or responsible Daybreak service
was identified. The cause remains unknown. Target-only kernel sampling returned
`spindump must be run as root`; no escalation or security-setting change followed.

### 2026-12-04 — Current DID and actual flat-body execution

The current CLI rendered the retained DID schema20 IR, producing a 453,629-byte
control. The parent-scope import candidate produces 437,636 bytes (15,993 fewer)
and shortens native DID signatures. Both variants passed the same 13 original
pure-API tests and one original bounded native/recorded lab test. Tests, support
and TypeScript oracles stayed byte-identical; package IDs and executed binaries
are distinct, while the public Rust library name stays unchanged. All external
lockfile versions, sources and checksums match the canonical root. A copied
metadata file still named the control package and was rejected as parent
provenance; fresh locked Cargo metadata now names the parent package and direct
library source. Retain the correction alongside the original evidence.

Independent source review found a cross-root macro-provider gap in that scratch
candidate. The default remains unchanged. Whole-file provider preflight and
exact generated-derive handling require their own controls and consumer checks;
the passing DID pair does not approve arbitrary macro expansion or adoption.

The inert flat probe now has an explicitly ignored, cfg(test) manual exporter.
It passes the constructed canary through the authoritative checker/projector
and exports the actual legacy and flat bodies; no handwritten equivalent body
or frontend authority is supplied. Three isolated execution tests passed against
the actual runtime: ownership/producer journals, real native/recorded success
and trace replay, and real adapter refusals. Success and read/inner-bound/
outer-bound/write refusal preserve the expected prefix, first error, one private
Drop, and finish only on success. State, effects, gas, context and recorded verify
operations are compared. Altered public VM trace/start-state refusal is not
funded transaction replay protection. The exported legacy wrapper is 6,772 bytes,
114 lines and 68 spaces maximum indentation; flat is 2,218 bytes, 52 lines and
16 spaces. These are one canary's wrapper measurements, not whole-contract or
compile/prover performance results.

Both efforts remain bounded Docker Linux ARM64 VM qualification. Flat default
selection, reusable checked-in execution coverage, non-Copy/branch/call/fold/
witness paths, corpus regeneration, macro/refusal consumers, broader frame and
owner refactors, #819 names and integrated qualification remain open. No source
publication, CI, cryptographic proof, funded application, native macOS or bare
Linux gate is claimed. Session 2 retains the main migration and held gates.


### 2026-12-04 — Guarded imports integrated locally

#812 now runs at the final AST presentation seam after canonical-path metadata
passes. The expansion-provider boundary has its own module. A same-formatter,
whole-file byte comparison retains qualified output on ties or growth. Fifty-seven
planner/hygiene/fallback controls pass. Independent reviews found and resolved
cross-root macro providers and providers nested in trusted outer macro tokens;
unknown providers and unaudited derives preserve the original file.

The current DID CLI output is byte-identical to the executed parent consumer
(437,636 vs 453,629 bytes). A fresh build-script-generated scope/Counter consumer
passes all seven original SDK cases; its source is 40,623 vs 43,865 bytes.
Distinct package IDs, actual OUT_DIR source and executed ELF identities are
recorded. The render domain passes all 170 original cases plus six independent
import-origin controls. Eleven syntax expectations now use the actual shortened
types with explicit origin checks; fixtures, refusals and operation ordering
remain intact. Exact Map proof-helper bodies, bounds and API checks also pass;
the deliberate signature successors independently verify their imports.

The 164-input retained-IR differential finds 142 accepted and 22 refused inputs,
identical diagnostics/exit codes, and no accepted source growth. 129 accepted
outputs shrink by 184,609 bytes in total. These are backend input/output checks,
not the full source corpus or an execution/coverage percentage.

A bounded library run plus unfinished-test continuation accounts for all 2,042
then-listed cases: 2,032 passed, two historical source-identity checks failed,
and eight explicit manual exporters/measurements stayed ignored. The failures
exposed three earlier byte-literal test sentinel edits in a hash-pinned source.
Signed local commit `95d66cdae` adds a strict one-owner inverse presentation
projection, restoring the exact immutable predecessor bytes before the existing
history chain. All 35 old authorities/manifests and every old assertion remain
unchanged. All 19 projection controls, including the two original failures and
three new drift/forgery controls, now pass. This is bounded-batch accounting plus
a focused repair, not a claim that one full-suite invocation completed.

The current-source frontend runs through installed Chez, avoiding a fresh native
Rust executable. Its first actual field_add compilation reached a missing
`sha256sum` diagnostic after 17.5 seconds; that failure, source bindings and logs
are retained. The owned failed cache was removed. The pinned dependency
successor now compiles the original field_add source in 26.2 seconds, producing
schema20 IR, raw origins, contract metadata and TypeScript with no input drift.
This proves one actual current-source frontend run, not Rust public issuance or
the full corpus. Full frontend/corpus and readability-successor qualification
remain open; cached older frontend output is not relabelled current.

The next broader #813 Cell-read frame implementation and VM canary are prepared
in scratch only. #814 still needs reusable checked-in execution coverage and
default integration; #819 remains a naming follow-up. No implementation push,
PR, CI, proof/funded claim or main migration/held-gate mutation occurred.


The final integration also covers functional augmentation: its initial native
AST remains qualified until the actual functional module has been appended and
linted. One complete-file provider/size decision then runs. A phase control and
independent review protect against providers introduced after an earlier import
decision. Native-only and standalone APIs keep their direct readable path.


### 2026-12-04 — Specialized Cell return frame qualified locally

The next #813 slice adds a checked Cell return descriptor only after the existing
ordered field/kind/index/result/name checks. The final assembler's existing
no-actions/no-witness/no-private-output condition selects CircuitFrame. Cell and
Counter share frame assembly; Counter conversion and every actionful/expression
fallback remain in their original domain owners. No runtime or ABI changes.

All 179 render tests and 16 original return guards pass. The original scope IR,
source, wrapper and build.rs remain unchanged; a distinct consumer package
compiles the current emitter's actual OUT_DIR output. Two new Cell VM cases and
seven original Counter/scope cases pass. The actual read_marker body selects
CircuitFrame and the fixture is 40,384 bytes, 239 fewer than the prior signed
import result. Actual generated-source and executed-binary identities are bound.

The first canary success attempt failed in the direct SDK reference before
calling generated code: bytes_deleted is a minimum-refund budget, so setting all
four dimensions to maxima makes a read-only query fail. The test now keeps a
nondefault budget with zero minimum refund. Malformed-state cases explicitly
exclude that early gas failure and pin decoder versus VM errors; the zero-gas
case requires a genuine OutOfGas result. Keep the failed receipt and correction.
Production code did not change for that setup correction.

Runtime coverage is Field/DefaultDB with non-Clone private state and full context
comparison; non-Copy payloads remain AST-only in this slice, events start empty,
and no Drop-journal/proof/funded/native-Linux claim is made. Flat sequencing and
native source-argument naming candidates remain prepared for subsequent bounded
qualification. Full corpus and publication gates stay open.


### 2026-12-04 — Bounded flat production selection qualified locally

The #814 renderer now classifies the complete already-checked/projected graph
before lowering any prefix. Copy-valued Unit, Boolean, Field and small Uint
parameters/results/bindings with CellRead, CellWrite, supported literals and
small unsigned addition select ordered consuming `let`/`?` steps. Branches,
calls, witnesses, folds, maps, owned carriers and other operations retain the
existing Circuit renderer. Genuine shared-renderer failures still propagate.
An explicit private Circuit/LinearResult representation and one `finished_body`
owner preserve the public Program/Executor APIs and success-only finish.

Focused Linux ARM64 Docker VM checks pass: 104 functional controls (including
six linear AST controls), a separate actual-production-body exporter, and three
actual-body journal/native/recorded consumer tests. The production backend
library also compiles with `-Dwarnings`; this is not a full-tree Clippy/CI gate.
The checked-in standalone manual consumer requires the actual export environment
at compilation, retains all original assertion/journal cases, and uses the
repository's exact SDK patch table. All 394 external locked packages match the
root graph. Two earlier consumer repetitions add no new coverage; the final
ELF and emitted bytes are bound in the local qualification receipt.

The actual generic canary wrappers measure 6,772 vs 2,542 bytes, 114 vs 59 lines,
and maximum indentation 68 vs 20 spaces (legacy vs selected flat). The production
finisher is included in both measurements. These are wrapper source metrics,
not whole-contract, binary-size, build-time or runtime performance results.

Execution covers the Uint8 Cell read/add/write canary, first-error operand and
Drop/finish journals, real native/recorded state/effects/context/cost and VM trace
checks. Other eligible scalar carriers still need execution coverage. The fixture
uses backend-constructed IR and a labelled test-double authority; it does not
establish fresh frontend issuance, proof, funding or transaction replay refusal.
The full frontend corpus, retained functional consumers/assets and integrated
review remain open. No implementation publication or CI was dispatched.


### 2026-12-04 — Readable native source arguments and shared ingress hygiene

The #819 native owners now share a scoped allocator, retaining original source
keys in their existing body-binding maps. Original header/refusal order and
observer identity remain; Cell frame selection and controls were preserved
while restacking the prepared header edits. Actually referenced unqualified
callees, fixed native locals and generated prefixes get deterministic fallback.
Fresh DID `schnorrVerify` uses `msg`, `signature`, `pk` in header and body (uses
1/1/3), with no ordinal ingress alias prelude.

A real resolver compile found `Ok` shadowing and NFC/NFD duplicate identifiers
in existing recorded/native facades. The shared allocator now reserves prelude
variants and gives non-ASCII source keys ASCII positional bindings. The original
keys, identifier acceptance, nominal/member names and positional APIs remain.
All shared caller mappings were audited; functional Program request fields are
private. The original failing fixture and compile log remain in local evidence.
The corrected actual-emission consumer passes four runtime cases, including
pure ingress and native/recorded facade forwarding with distinct source values.

Final focused checks pass: ten new naming controls and 179 render tests; 13
naming-filter and 57 parameter-filter library cases (overlap, not additive
coverage). The original ten header-diagnostic cases also passed. Fifteen DID
and nine scope SDK cases passed, with final-current-emitter bytes independently
regenerated and matched to those executed artifacts. Fresh Cargo metadata binds
three distinct packages and unchanged public library identities to their actual
source paths; all external package identities match the pinned root lock.
Backend-library `-Dwarnings` passes, independently of inherited SDK patch warnings
and broader Clippy/CI gates.

Current actual DID output is 436,408 bytes (SHA `7d5380c4…`), compared with the
437,636-byte import-only artifact. That 1,228-byte difference spans intervening
Cell/frame and naming work; it is not isolated naming savings. Current scope
output is 40,157 bytes (SHA `5ecb322a…`). No new performance or proof claim follows.
Functional Program variant/Unicode execution is being prepared separately;
full corpus, other current consumers, generated fixture succession and integrated
review remain open. No source was pushed and no CI was dispatched.


### 2026-12-04 — Complete Program ingress and bounded Field arithmetic

The actual full functional Program canary now executes twelve unusual source
keys through private request fields, new/run and the native/recorded adapters.
Independent base-16 literals check both argument orders; a non-Clone executor
checks one finish and retained ownership until one Drop. Original input/control
IR and checked-program review metadata remain byte-identical across legacy and
flat outputs, with consumed source explicitly unknown under a labelled authority
double. This is backend-only qualification, not frontend issuance.

The initial exporter overflowed its normal test-thread stack. The unchanged
source/ELF succeeded with an explicit 16 MiB test-stack diagnostic, producing
an actual 136,069-byte, 782-line legacy module with maximum indentation 332.
A bounded selector extension now accepts only exact-Field Add and Multiply
operands/results and delegates to the unchanged shared arithmetic syntax owner.
It preserves complete eligibility before rendering, SSA order, error barriers,
private ownership and the single success finish. Other arithmetic, owned values,
branches, calls, witnesses and collections retain legacy selection.

Fresh export succeeds on the normal test stack and produces an actual
18,525-byte, 312-line module with maximum indentation 36. Both actual versions
pass the same two independent consumer cases. These are one full canary-module
source metrics; no whole-contract, binary-size or general performance claim.
All 105 functional unit controls pass, with two manual exporters ignored in the
normal run and exercised separately. Backend-library strict-warning compilation
passes; full Clippy/integrated/corpus/native Linux gates remain separate.

The checked-in manual consumer now retains all nine executable controls in one
existing locked package: three raw-body journal/adapter cases, four native/pure/
facade resolver cases, and two full Program ingress cases. It requires fresh
actual output for all relevant includes; the constructed input and independent
oracles are retained, with no handwritten generated body or expected-output
regeneration. Runtime aliases preserve nominal identity. All 394 external
packages match the root lock and the standalone lock is unchanged. The known
transaction cfg predicate is registered but disabled; no transaction feature or
additional optional SDK graph was enabled.

Separately, one genuine current-source Scheme frontend invocation completed
through the normal fresh-stage Linux public CLI at signed a2b2b1ab2. Real
frontend/CLI exits are zero, with original IR/raw-origin/info bytes bound through
eight published artifacts. Independent review accepts the hybrid fixture with
separate later cleanup reconciliation; the original failed-cleanup verdict is
retained. This is Mac Chez plus Linux ARM64 VM backend evidence, not a native
Linux frontend or a proof/funded/replay result. Duplicate owned output remains
deferred while shared Docker Desktop retains read-only directory handles.

### 2026-12-04 — Retained-output audit and selected runtime reuse

The maintained fixture checker has an opt-in `--retain-output` destination.
It archives complete raw compiler and separate final trees, command results,
exceptions and predecessor hashes before temporary cleanup. Final archiving
precedes explicit oracle updates. Its nine integrity controls plus seven
unchanged existing controls pass; exact-source independent review passed.
These are mocked Python controls, not genuine compiler/corpus qualification.
The signed local tooling commit is `73d8ddde971a94e7e3dd8f945a2860b5094437a1`.

The current-source CLI build passed in the pinned Linux VM. Prerequisite checks
then established that image lacks Python and the selected toolchain's rustfmt.
Do not treat the original inside-VM checker/formatter proposal as executable.
A separately reviewed hybrid transport can use installed host Python/Chez and
the bound installed host formatter with the actual Linux public CLI; that is
distinct from native Linux frontend/tool qualification. No fresh corpus success
is claimed until actual comparisons and their raw/final bundles are recorded.

#815 owner reconciliation reuses existing #687 under #683 for the current
adapter reconstruction gap. Two private typed constructors replace 89 exact
literal sites across ten runtime files, including unexpanded macros. Source
shrinks by 5,438 bytes and 326 net lines including helper overhead. Every slot,
VM, witness, guard and `?` remains in its prior order; no public bound or interface
changes. All 67 original functional runtime laws pass in the Linux ARM64 VM
with `experimental-functional`; exact-source review accepts the mechanical
implementation scope, with slice-design participation disclosed.
No fresh proof/funded or generated-size/performance claim follows. Keep #687
open until its applicable evidence is reconciled. A borrowed opaque-leaf FAB
helper alone does not demonstrate allocation savings; aggregate encoding remains
a separately justified candidate.

### 2026-12-04 — First three genuine output refreshes

The original `field_add`, `adt/tests/set_enum` and `direct_fold/single` sources
have now run through the current-source frontend and Linux public CLI, with the
maintained checker on installed host Python and the bound installed formatter.
All three frontend/CLI/formatter exits are zero. Initial checker results remain
recorded as STALE/exit 1, with no other failures. Independent recorded-run and
generated-diff reviews accept the bounded evidence. The failed shebang-launch
attempts remain failed; explicit interpreter invocation unblocks this harness
without establishing a macOS root cause or native generated-runtime result.

Only their three current Rust goldens are deliberately refreshed from the exact
reviewed formatted output. Changes are scoped type imports and matching native
parameter names. Original Compact, retained IR, raw origins, capabilities,
complete functional program roster, assertions and TS oracle stay unchanged.
The raw CLI publication and its manifest remain separate from the formatted
comparison snapshot; no manifest is rewritten to authenticate formatted bytes.

The original Field and Set tests pass in the Linux ARM64 VM. Set's actual
OUT_DIR contract is byte-identical to the genuine raw emitted Rust. Its test
retains the independent TS state/transcript/gas oracle and VM replay assertions;
this is not a new TS invocation. Optional observed-call APIs for Set and the
functional Fold crate also compile. The Fold package has zero runtime tests;
its original four-route/TS consumer remains an additional gate. No invocation,
fresh proof, funding or native Linux frontend qualification follows from compile
checks. These four focused commands complete in 74.508 seconds, serial/offline
with the existing one-CPU/3-GiB VM limits.

Historical source/proof records and original golden bytes are preserved. The
readability literal-signature report needs a linked current-source successor;
Fold's full Rust/source/proof gate needs its applicable successor qualification.
Three refreshed emissions do not qualify the other 281 retained emissions or
the remaining functional assets. Integrated review and publication remain open.

### 2026-12-04 — Fresh single-Fold four-route subset

The original `single_zero`, `single_one` and `single_capture_zero` scenarios now
pass against fresh TypeScript 0.18 execution and all four current Rust routes.
The extraction retains the original shared macros, assertions, input data and
expected results 2/12/2; only unrelated source-module implementations are omitted.
It executes 12 route calls and six official VM query replays, including original
FAB, state, private state/output, effects, events, gas and ownership assertions.
The package's earlier zero-test compile result remains separate from this actual
three-test consumer result.

Current Chez source emits new JS and matching original IR/raw origins. The bound
existing Node/runtime package executes that JS; all 26 cached TS source files
match this repository and its onchain runtime is 4.0.1 WASM. The runtime production
closure and loaded libraries are recorded. No older 0.17 oracle substitutes for
the new capture. Scheme and Node finish in 22.927 seconds; the original Rust
tests pass in 8.314 seconds, using the existing offline one-CPU/3-GiB VM budget.
The private lock's 394 external identities/checksums match the canonical lock.

A separate copy of the live reference with only one result atom changed from
12 to 13 makes the unchanged original `single_one` assertion fail with test exit
101. The genuine capture stays unchanged. This is oracle sensitivity, not one
of the original runtime-refusal cases. Copied unused callback helpers still warn;
no assertion/helper trimming or warning suppression makes this a Clippy pass.

The fixture's `readability-source-successor-20261204.json` indexes exact current
Rust and unchanged companion bytes, fresh-output lineage and this bounded
qualification. It grants no compiler, recording or proof authority. The full
21-source/50-case Fold gate, its 13 TS refusals and remaining negative/legacy
controls, current source/proof qualification and native Linux gate stay open.
No proof, funding, held invocation, shared service, CI or publication ran here.


## Guarded and ordered Fold source successors — 2026-12-04

The next two complete generated libraries now use the reviewed scoped type imports, and the guarded native entry retains its original `seed` and `values` names. Current source-bound Chez, the clean-head Linux public CLI and host formatter produced both libraries. Their original IR, raw origins, capabilities and checked programs remain byte-identical. The original comparison reported two stale libraries with no generation failures; those exact reviewed formatted outputs replace the two goldens. Raw authenticated publications remain separate from formatted comparison snapshots.

The six original guarded/ordered cases passed against the fresh generated packages and actual TypeScript runtime 0.18.0: two successes and four original refusals, across 24 Rust routes and four successful official query replays. Original assertions check exact errors, callback/private order, results, persistent state, costs, effects and held-state isolation. Both generated crates use the maintained Fold gate’s shared-runtime configuration, with one concrete runtime and macro crate. All 394 external dependency identities and checksums match the root lock. The locked offline Rust run took 6.109 seconds; its six tests took 0.17 seconds. No assertions, source fixtures or original cases changed.

Together with the separately qualified single-source cases, current bounded coverage is nine of the original 50 cases: five successes and four refusals, 36 routes and ten successful official VM query replays. This does not close the full 21-source Fold gate, remaining refusals, ordinary compile-fail/source refusals, legacy, Clippy, current-source proof or integrated/native Linux gates. Results use Mac Chez/Node and Docker Desktop Linux ARM64; no fresh proof, funded application or CI claim follows. Historical proof bindings remain untouched. Exact source, output and qualification hashes are in [`fold-guarded-ordered-20261204.json`](../../../tools/compact-rust-backend/tests/readability/fold-guarded-ordered-20261204.json).


## Witness and empty-vector Fold source successors — 2026-12-04

Two more complete generated libraries now use the reviewed scoped type imports, and the witness-reducer native entry retains its original `seed` and `values` names. Fresh current Chez, the clean-head Linux public CLI and host formatter produced the outputs; original IR, raw origins, capabilities and checked programs remain byte-identical. Both original comparisons correctly reported stale libraries, with no generation failures. The two exact reviewed and executed formatted libraries replace their goldens; authenticated raw publication remains separately retained.

All seven original cases passed against fresh TypeScript 0.18.0 and actual generated shared-runtime packages: three successes and four refusals, 28 Rust routes and six successful official VM query replays. The empty-vector control with a configured failing step witness remains successful because that witness is never called. Original assertions retain successful result/state/cost/effect/private-output comparisons and refusal error/callback/private-prefix/held-state checks. They do not claim callback rollback or unavailable partial failure costs. Locked offline Rust execution took 6.122 seconds, with seven tests in 0.22 seconds. One runtime and macro crate and all 394 root-locked external identities/checksums were verified.

The two original ordinary API misuse fixtures also refused as required: `wrong_callback` rejects a Boolean accumulator and `wrong_empty_witness` rejects a unit result instead of `FixedVector<Field, 0>`. Each actual Cargo check returned 101 with `E0053` at its original misuse source; the unchanged original acceptance block validated the recorded JSON. The complete retained `direct` crate supplies only the fixtures’ original `direct::runtime` alias, with the same concrete runtime source as both freshly generated target crates. This is not a fresh direct-source emission claim. Warnings remain visible; Clippy is still separate.

Cumulative separate bounded coverage is 16 of 50 original cases: eight successes and eight refusals, 64 routes and 16 successful official VM query replays. There are 34 original cases, five runtime refusals and seven ordinary API compile-refusal fixtures still open, alongside the full source-refusal/legacy/Clippy, current-source proof, integrated and native Linux gates. No fresh proof, funded application, transaction replay or CI claim follows. Historical proof bindings remain untouched. Exact source, output and qualification hashes are in [`fold-witness-empty-20261204.json`](../../../tools/compact-rust-backend/tests/readability/fold-witness-empty-20261204.json).


## Multi-operand and inline-branch Fold source successors — 2026-12-04

Two more complete generated libraries now use the reviewed scoped type imports, and the inline native entry preserves original `seed`, `factor`, `choice` and `values` names. Fresh current Chez, the clean-head Linux public CLI and host formatter produced the outputs; original IR, raw origins, capabilities and checked programs remain byte-identical. Both original comparisons correctly reported stale libraries, with no generation failures. The two exact reviewed and executed formatted libraries replace their goldens; authenticated raw publication remains separately retained.

All nine original cases passed against fresh TypeScript 0.18.0 and actual generated shared-runtime packages: four successes and five refusals, 36 Rust routes and eight successful official VM query replays. Original assertions retain successful result/state/cost/effect/private-output comparisons and refusal error/callback/private-prefix/held-state checks. The multi-input callbacks keep seed-before-left-before-right order and refusal prefixes; inline writes before assertion and both nested branch results remain unchanged. No callback rollback or unavailable partial failure costs are claimed. Locked offline Rust execution took 6.338 seconds, with nine tests in 0.41 seconds. One runtime and macro crate and all 394 root-locked external identities/checksums were verified.

The original Program reuse misuse fixture also refused with `E0382` at its original second-use source. The unchanged original acceptance block validated the actual terminal Cargo check JSON through a source-reviewed read-only validator, with actual receipt/log bindings reviewed before use. The complete retained `direct` crate supplies only its original `direct::runtime` alias with the same concrete runtime source as the fresh branch package; no fresh direct-source emission is claimed. The compile-time check confirms that `execute_native` consumes the request, preventing its reuse for `execute_recorded`.

Cumulative separate bounded coverage is 25 of 50 original cases: 12 successes and all 13 original runtime refusal cases, 100 routes and 24 successful official VM query replays. The other 25 success cases, six ordinary API compile-refusal fixtures, full source-refusal/legacy/Clippy and integrated gates remain open. This is not a full 21-source gate, current-source proof, native Linux or CI qualification. Historical proof bindings remain untouched. Exact source, output and qualification hashes are in [`fold-multi-branch-20261204.json`](../../../tools/compact-rust-backend/tests/readability/fold-multi-branch-20261204.json).


## Captured, multi-vector and unit Fold successors — 2026-12-04

Three more complete generated libraries now use the reviewed scoped type imports and preserve original native argument names. Fresh current Chez, the clean-head Linux public CLI and host formatter produced the outputs; original IR, raw origins, capabilities and checked programs remain byte-identical. All three original comparisons reported stale libraries, with no generation failures. The exact reviewed and executed formatted libraries replace their goldens; authenticated raw publication remains separately retained.

All five original cases passed against fresh TypeScript 0.18.0 and actual generated shared-runtime packages, across 20 Rust routes and ten successful official VM query replays. They retain captured-factor results 123, 11 and 3, paired-vector result 24 and unit-accumulator result 5. Original result/state/cost/effect/private-output/held-state assertions remain unchanged. Locked offline Rust execution took 6.135 seconds, with five tests in 0.25 seconds. One runtime and macro crate and all 394 root-locked external identities/checksums were verified. Three copied unused-helper warnings remain visible; Clippy is separate.

All three original API misuse fixtures refused with `E0308` at their original call sites: Boolean captured factor, wrong second-vector length and Boolean vector items for a unit-accumulator fold that still requires `Field` items. The unchanged original acceptance block validated actual terminal Cargo check JSON through the source-reviewed read-only validator, whose actual receipt/log bindings were reviewed before use. The retained complete `direct` crate supplies only its original `direct::runtime` alias with the same concrete runtime source as the three fresh packages; no fresh direct-source emission is claimed.

Cumulative separate bounded coverage is 30 of 50 original cases: 17 successes and all 13 runtime refusal cases, 120 routes and 34 successful official VM query replays. The other 20 success cases, three ordinary API compile-refusal fixtures, full source-refusal/legacy/Clippy and integrated gates remain open. This is not a full 21-source gate, current-source proof, native Linux or CI qualification. Historical proof bindings remain untouched. Exact source, output and qualification hashes are in [`fold-capture-vector-unit-20261204.json`](../../../tools/compact-rust-backend/tests/readability/fold-capture-vector-unit-20261204.json).


## Counter captures and owned-value Fold successors — 2026-12-04

Four more complete generated libraries now use the reviewed scoped type imports and preserve original native argument names where admitted. Fresh current Chez, the clean-head Linux public CLI and host formatter produced the outputs; original IR, raw origins, capabilities and checked programs remain byte-identical. All four original comparisons reported stale libraries, with no generation failures. The exact reviewed and executed formatted libraries replace their goldens; authenticated raw publication remains separately retained.

All nine original cases passed against fresh TypeScript 0.18.0 and actual generated shared-runtime packages, across 36 Rust routes and 18 successful official VM query replays. Original assertions retain Counter states 0, 6 and 12, including the captured increment used by both local-capture folds, and all owned seed/tag/item clone, equality and result cases. Result/state/cost/effect/private-output/held-state assertions remain unchanged. Locked offline Rust execution took 6.144 seconds, with nine tests in 0.80 seconds. One runtime and macro crate and all 394 root-locked external identities/checksums were verified. Three copied unused-helper warnings remain visible; Clippy is separate.

The remaining three original ordinary API misuse fixtures refused with their expected errors at their original call sites: `wrong_counter_capture` and `bare_string` with `E0308`, and `owned_reuse` with `E0382`. Thus the bounded counter argument, nominal `OpaqueString` identity and consumed owned seed remain enforced. The unchanged original acceptance block validated actual terminal Cargo check JSON through the source-reviewed read-only validator, whose actual receipt/log bindings were reviewed before use. The retained complete `direct` crate supplies only its original `direct::runtime` alias with the same concrete runtime source as the fresh targets; no fresh direct-source emission is claimed.

Cumulative separate bounded coverage is 39 of 50 original cases: 26 successes and all 13 runtime refusal cases, 156 routes and 52 successful official VM query replays. All nine original ordinary API compile-refusal IDs have passing bounded checks. The other 11 success cases and the full source-refusal/legacy/Clippy and integrated gates remain open, including a single complete original 21-source/50-case run. This is not current-source proof, native Linux or CI qualification. Historical proof bindings remain untouched. Exact source, output and qualification hashes are in [`fold-counter-owned-20261204.json`](../../../tools/compact-rust-backend/tests/readability/fold-counter-owned-20261204.json).


### Basic Fold forms: six original successes (2026-12-04)

The direct, empty-vector, helper and named effectful-reducer packages now use
the reviewed current emitter output. All six original success cases passed
against fresh TypeScript runtime 0.18.0 results: 24 Rust route calls and 12
successful official VM query replays. The consumer is an exact concatenation
of original source segments with no added Rust aliases; the fresh direct
package supplies the original runtime name. Private effectful reducer argument
names follow the original `acc` and `item` bindings.

Fresh source generation retained exact IR, origins, capability and checked
program companions. The actual public CLI shared-runtime option is recorded
separately from unchanged original checker arguments. Raw manifest binding
remains distinct from separately formatted comparison and execution copies.
One runtime and macro crate resolve with 394 root-exact external package
identities/checksums. Three copied original helper warnings remain; this is
not a Clippy pass. Rust ran in 6.152 seconds, host Scheme/Node in 87.474 seconds,
using the existing bounded offline Linux ARM64 VM lane and host phase controls.

The evidence-only index is
`tools/compact-rust-backend/tests/readability/fold-basic-forms-20261204.json`.
The four generated files save 5168 bytes and 82 lines together. Cumulative
separate bounded coverage reaches 45/50 original cases (32 successes and all
13 runtime refusals), 180 route calls and 64 successful VM query replays. All
nine original API compile-refusal IDs have prior bounded passing checks.
Five successes in inline-effectful/shadow/shadow-effectful remain, followed
by the single full Fold gate, source refusals and legacy/library/Clippy
controls. Broader generated/functional/current compiler, exact proof
successors, bare/native Linux and CI gates remain open. No new proof, funded
application, transaction replay, held invocation, native macOS acceptance or
publication is claimed; original sources/assertions and historical proof
evidence remain unchanged.


### Inline and shadowed Fold bindings: final five original IDs (2026-12-04)

All five original inline-effectful, shadow and shadow-effectful success cases
passed against fresh TypeScript runtime 0.18.0 results: 20 Rust route calls and
10 successful official VM query replays. Original result/stored values are
123/144/106/144/106, with private state 7. Outer `acc`, `item` and `factor` reads
remain distinct from closure parameters and the local `factor = item + 1`;
per-iteration effectful writes and post-fold writes retain their order.

The sole Rust adaptation is an explicit `inline_effectful as direct` runtime
namespace alias; removing it restores the exact original selected consumer
segments, helpers and assertions. All three freshly generated packages use
one `/work/runtime-rs` and one macro crate, with 394 root-exact external
package identities/checksums. Source, IR, origins, capabilities and checked
program companions remain exact. Raw manifest binding stays separate from
formatted comparison/execution copies. Three copied original helper warnings
remain; no Clippy pass is claimed. Rust ran in 6.162 seconds and host
Scheme/Node in 52.894 seconds under the existing bounded offline VM/host
controls. The three generated files save 7275 bytes and 102 lines together.

The evidence-only index is
`tools/compact-rust-backend/tests/readability/fold-shadow-inline-20261204.json`.
Cumulative separate bounded coverage now includes all 21 source contracts and
50 original case IDs: 37 successes, 13 runtime refusals, 200 route calls and
74 successful VM query replays. All nine original API compile-refusal IDs
have prior bounded passing checks. This is not the full original script gate:
dual-target require-recording generation, a single complete consumer/reference,
eight source-refusal invocations, legacy/library controls, the exact original
`direct_1` atom-42 sensitivity and Clippy remain open. Broader corpus, functional,
current compiler, source/proof successor and native Linux gates also remain
open. No fresh proof, funded application, transaction replay, held invocation,
native macOS acceptance, CI or publication is claimed. Original assertions
and historical source/proof evidence are preserved.


### Three default-bundled source successors — 2026-12-04

Nested Map removal, Field observation and the original coracle contract now
retain reviewed current generated snapshots. Each was emitted from its original
Compact source with the original empty frontend flags and default bundled runtime
packaging. Live Chez, the current clean-head Linux public CLI and host formatter
completed successfully. Before the explicit successor update, the maintained
checker reported precisely these three stale goldens and no assertion failures.
Raw compiler manifests continue to authenticate only the raw trees; formatted
snapshots are independently bound, without manifest rewriting.

All ten original integration test IDs passed in both the registered retained-IR
build and a separate consumer of each actual emitted crate and its bundled SDK.
The three executed registered OUT_DIR files equal the actual raw emitted Rust
byte for byte. Original tests retain 132 oracle rows: 42 successes and 90 expected
refusals, plus the original pure API and stack controls. Coracle retains its four
stack-test child invocations. These are ten distinct tests across two variants,
not twenty distinct tests or a fresh TypeScript capture. Each fresh graph has one
runtime and macro crate and 405 external identities/checksums matching the root
lock's 524-entry external roster. Resolution, build and test phases all completed
within the serial 180-second, one-CPU, 3-GiB VM budgets.

Independent generation/diff and both consumer audits passed without findings.
They verify exact literal bytes, nominal types and ordered effects/calls, including
the two direct Field Cell frame conversions. The three snapshots save 24,941 bytes
overall; nested Map grows by 76 bytes while Field and coracle shrink. There is no
monotonic-size or performance claim. The evidence-only index is
`tools/compact-rust-backend/tests/readability/default-bundled-source-triple-20261204.json`.

Qualification binds source epoch `5955be84f0d2130cc50a98e23a0b7072fc873ed1`; this
successor changes only three snapshots, this progress entry and the evidence
index. Original sources, IR, origins, capabilities, checked programs, assertions,
refusals and historical proof bindings remain unchanged. This bounded Linux ARM64
VM result does not complete the corpus, full Fold, Clippy, fresh proof/funded
application/replay, native macOS, bare/native Linux, integration or CI gates.
Publication and Session 2's held invocation/two-contract gates remain on hold.


### Qualified coin Cell source successors — 2026-12-04

Canonical output ordering and qualified coin Cell now retain independently
reviewed current generated snapshots. Both original sources use empty registry
flags and default bundled runtime packaging. Live frontend, public Linux CLI and
host formatter succeeded; the original checker found only these two stale goldens.
The first dispatch stopped before compilation because its full-workspace binding
exceeded the existing checker size limit. Its failure remains recorded; the
supported separate six-file checker binding corrected the command without
changing guards, code or assertions.

All six original test IDs passed in both registered retained-IR builds and
separate consumers of the actual unchanged emitted crates and bundled SDKs.
Both raw libraries equal the executed registered OUT_DIR files. Each fresh graph
uses one runtime and macro crate and 405 root-exact external identities/checksums.
The canonical test preserves provisional output/query order and its native read.
Qualified Cell preserves all five original tests, including eight numeric/manual
boundary combinations and three held-state allocation refusals. Its four chunked
runtime-slot successes do not establish nested frontend emission or execution of
unused negative fixture rows. Six distinct tests run across two variants.

Source/diff and both consumer audits passed without findings. The two native
read_coin bodies adopt the existing Cell frame; write/distribute operation order,
nominal types, literal values and recorded paths are preserved. The two snapshots
save 1,581 bytes. Full raw publication manifests remain separate from independently
bound formatted snapshots. The evidence-only index is
`tools/compact-rust-backend/tests/readability/qualified-coin-cell-source-pair-20261204.json`.

Qualification binds source epoch `cc2aee282f8338a6c159e1a1afa74bb2674f08f2`. This
successor changes only two snapshots, this entry and the index. Original source,
IR, origins, capabilities, programs, tests/oracles/refusals and historical proof
bindings are unchanged. Require-recording/proof-required compatibility owners,
chunked frontend emission, applicable fresh proof/funded strict application/replay,
full corpus/Fold/Clippy and platform/integration gates remain separate. No fresh
TypeScript capture, proof, native macOS/bare Linux or CI acceptance is claimed.
Session 2's held gates and the local publication hold remain intact.


### Shielded read source successors — 2026-12-04

Kernel shielded effects, native Zswap intents and Zswap transfer now retain
independently reviewed current snapshots from their original sources and empty
registry flags, using default bundled runtime packaging. Live frontend, public
Linux CLI and host formatter succeeded. The original checker found only these
three stale goldens; its assertions and both source-binding size guards stayed
unchanged, with the supported six-file checker binding supplied from the start.

All five original tests passed in both registered retained-IR builds and separate
consumers of the actual unchanged emitted crates and bundled SDKs. All three raw
libraries equal the executed registered OUT_DIR files. Each fresh graph has one
runtime and macro crate and 405 root-exact external identities/checksums. Original
coverage includes 23 retained TypeScript rows (22 successes and Kernel overflow),
Kernel marker values 0/23 and both gated intent-only EmptyTranscript preparation
refusals. These are five distinct tests across two variants, with no fresh TS
capture or cryptographic proof. Kernel's original RENDERED_SOURCE/RETAINED_IR
wrapper constants and proof owners remain unchanged; fresh tests require neither
constant, so no facade or constants were added to emitted source.

Generation/diff and both consumer audits passed without findings. The selected
read_state uses marker Cell<Field>; the two read_coin owners use qualified-coin
Cell pot. Each adopts the existing CircuitFrame, preserving nominal types, source
names, values, slot/effect order, private data and gas behavior. Empty IR actions
on other effectful return expressions do not make those roots read-only. Native
produce/consume/witness_order remain proof-inapplicable; Kernel witness_order is
separately applicable. The three snapshots save 5,867 bytes. Raw authenticated
publication and formatted snapshot bindings remain separate. The evidence index is
`tools/compact-rust-backend/tests/readability/shielded-read-source-triple-20261204.json`.

Qualification binds source epoch `c507a205c643872815f0b6e0628921ff75e2329e`; this
successor changes only three snapshots, this entry and the index. Original source,
IR, origins, capabilities, programs, assertions and historical proof identities
remain unchanged. Separate recording/checkpoint guards, applicable fresh proof
and funded strict application/replay, full corpus/Fold/Clippy, platform and CI
gates remain open. Session 2's held gates and the local publication hold remain.


### Qualified functional source snapshots and original owners — 2026-12-04

Field return wrappers and constant Vector projection now have qualified local
snapshot successors. Their original registry commands use functional Rust emission
and default bundled runtime packaging. Live frontend, current Linux public CLI
and host formatter succeeded; the original checker found only the two stale
libraries. The ten complete checked-program JSON predecessors remain byte-identical.
The two formatted libraries save 8,949 and 6,375 bytes respectively, with no
performance claim. Raw publication manifests authenticate only raw bytes;
formatted snapshots retain separate bindings.

Every original Field owner acceptance gate passed in bounded phases: fresh TS 36
(31 successes and five refusals), one unchanged Rust test covering 36 cases,
135 route calls and 56 official VM query replays, four genuine source refusals,
two API refusals, copied atom42 sensitivity and both library-report controls.
The exact original focused Clippy `-D warnings` command also passed using the
verified matching 1.99 toolchain; inherited Cargo unused-patch notices remain.

Every original Vector owner gate also passed in bounded phases: three fresh TS
captures, all 17 original Rust tests (8 main/5 numeric/4 guards), two source refusals,
four API refusals with original error codes and intended primary spans, copied
choose-first atom42 rejection and library-report controls. The original guard TS
self-assertions and four Rust guard tests are separate checks; no cross-comparison
was invented. The five packages retain 73 raw files on each raw/custody side:
21+11+15+13+13. Earlier 74 total/53 extra prose was arithmetic error only; all original
per-case artifact maps were complete. Vector's original owner requires no Clippy.

Both semantic owners used their original dual Rust/TS shared-runtime setup with
one `/work/runtime-rs` and macro crate and 394 root-exact external identities from
the 524-entry roster. After the formatted snapshot refresh, the maintained Vector
fixture also passed its eight original registered tests, and the Field fixture
compiled with zero registered semantic tests. Those flat fixture crates use the
workspace SDK; execution of the default-bundled emitted crates is not claimed.
Original assertions, refusals and generated companions remain unchanged. The evidence index is
`tools/compact-rust-backend/tests/readability/functional-source-pair-20261204.json`.

### Genuine frontend flat let execution — 2026-12-04

A genuine current source compile of `let_return_oracle.compact` selected the
bounded flat functional body. Its actual issued IR reads `stored` into `previous`,
writes `next`, then returns `previous`; emitted code performs ordered fallible
Cell reads/writes and one success-only finish. The exact original selected helper
and test passed for 0/99/1000: one test, three scenarios, 12 route calls and six
official VM query replays. Actual source, generated body, Cargo artifacts, executed
ELF and the single shared SDK graph are bound. Original unused-import warnings
and Cargo patch notices remain. No stack override was introduced.

This is actual bounded semantic evidence for that genuine graph, not a proof from
coarse metadata. Checked-program JSON still reports explicit root fallback and
unknown per-node consumption/privacy facts, with review-only authority. The
full 56-test functional owner, default baseline, timing and broader error
coverage are separate. See
`tools/compact-rust-backend/tests/readability/genuine-flat-let-source-20261204.json`.

These results bind clean source epoch `7ef47031b017b54e41403466d433de24d6ce1ee1`.
They are serial bounded original fragments, not unmodified monolithic owner-script
invocations. Host Scheme/Node plus offline Linux ARM64 VM execution does not close
native Linux integration, native macOS recovery, CI, fresh proofs, funded strict
application or transaction replay. Full corpus/Fold and remaining functional gates,
publication and Session 2's held invocation/two-contract gates remain open.


### Map size and Tuple functional source successors — 2026-12-05

The original Map size and Tuple return registry commands completed genuine
functional Rust generation with default bundled runtime packaging. Live frontend,
current Linux public CLI and host formatter succeeded; the original checker found
only the two stale libraries. All sixteen complete checked programs remain
byte-identical. Their formatted successors save 8,976 and 29,137 bytes respectively
(38,113 bytes and 628 lines combined), with no performance claim. All sixteen
functional roots retain existing Circuit begin/bind/finish fallback; these results
add no genuine flat-path or native-frame qualification.

Every original Map owner acceptance predicate passed in bounded phases: eight
unchanged Rust tests, fresh TS 19 main cases/two boundaries/four refusals, two
source refusals, two code-set API refusals, copied put-2 atom42 rejection and
library controls. Its original owner requires no Clippy. Every original Tuple
predicate also passed: fresh TS42 (37 successes/five refusals), one unchanged Rust
test covering 42 cases/159 route calls/68 official VM query replays, eight genuine
Rust/TS source refusals, five code-set API refusals, two separate inferred-0
component42 rejections, library controls and the exact original focused Clippy
`-D warnings` command. Matching pinned Rust/Clippy 1.99 tools and fresh Tuple
source/capture bindings were verified; original Cargo unused-patch notices remain.
These are separately bounded original fragments, not unmodified monolithic scripts.

The original semantic owners use dual Rust/TS generation and one shared runtime
and macro crate with 394 root-exact external identities from the 524-entry roster.
Execution of default-bundled registry crates is not claimed. Raw manifests
authenticate only raw publication; formatted snapshots have separate hashes.
Map has no retained origins/capability predecessor, while Tuple's retained IR,
origins and capabilities remain exact. The evidence-only index is
`tools/compact-rust-backend/tests/readability/map-tuple-source-pair-20261205.json`.

Qualification binds source epoch `3722fc8517a3be79218554cf24f1807bf44ca874`.
This successor changes only these two libraries, this entry and the index.
Original sources, assertions/refusals, companions, complete programs and historical
proof identities remain unchanged. After refresh, all eight registered Map tests passed with the fresh TS reference,
and the Tuple library compiled with zero registered semantic tests. Full retained-source corpus and integrated owners,
applicable fresh proofs/funded strict application/transaction replay, native
platform, CI/publication and Session 2's held invocation/two-contract gates remain
open.


### DID lifecycle and constant-valued Vector indices — 2026-12-05

The two snapshot successors come from the original selected source
owners: dual Rust/TS functional generation with a shared runtime mapped to
`/work`, using relative main sources and `--skip-zk`. This slice has no
Rust-only/default-bundled registry qualification. The twelve DID and five indices
complete programs remain byte-identical, as do both retained IRs and DID's retained
origins and capabilities. Indices has no retained origins/capability predecessor;
its fresh reports are bound without inventing an older authority.

The full formatted diffs preserve statements, calls, error order, nominal types
and literal bytes. DID's `schnorrVerify(msg, signature, pk)` now exposes its original
source parameter names; thirteen fixed-byte values use exact byte literals,
including their original padding. Scoped type imports resolve to the same
qualified types. Existing recorded Circuit fallback bodies remain; no new flat
execution or native-frame qualification is claimed. The DID snapshot
saves 198,021 bytes and indices saves 8,172 bytes, 206,193 bytes combined, with no
performance claim. Raw publication manifests still authenticate only raw trees;
the formatted snapshots have separate reviewed hashes.

Seven original DID integration tests passed on the actual fresh formatted library
in the reviewed miniature workspace: four `functional_lifecycle` and three
`lifecycle` tests. Fresh positional TS captured 24 rows, twelve crypto and twelve
DID. The DID rows exactly match the retained v2 oracle: two successes and ten
refusals. Its retained runtime label remains 0.17.0 while the live runtime is
0.18.0. The original owner declares eight selected success and forty refusal
routes; this is not coverage of every circuit root or a measured total across
all constructor and journal tests. The three original code-set API refusals and strict
all-target Clippy also passed the independent final audit. The API manifest
preserves the original seventeen patches: root thirteen plus four prover patches.

All original selected indices owner predicates passed in separately reviewed
bounded phases: seventeen fresh Rust tests (eight main, five numeric, four guards),
three fresh TS captures, two exact source bounds refusals, four API refusals with
original codes and all intended primary spans, sole choose-first atom42 rejection
and library-report controls. Four unchanged historical auxiliary raw packages
were reused with explicit source/runtime/compiler-core lineage; their nine tests
ran freshly with the actual new indices main. No prior semantic pass was
transferred. The guard TS self-assertions and four Rust guard tests remain
separate. The indices owner has no Clippy requirement.

Each original owner retains one shared SDK and macro crate. Both active metadata
graphs select 394 root-exact external identities from the 524-entry roster.
DID's child lock retains 405 external entries and four local manifests including
Testkit; indices retains 394 external entries and eight locals. The evidence-only
index is `tools/compact-rust-backend/tests/readability/did-indices-source-pair-20261205.json`.

Qualification binds source epoch `351716f72eaf78b2317305987ee6509da85f0ecb`.
This successor changes only two libraries, this entry and the index. Canonical
DID's existing `--tests` target passed all seven original tests after refresh.
The canonical indices fixture has no registered semantic tests; its post-refresh
`--lib` check compiles the formatted snapshot with zero tests. The eight original
indices main tests already passed against the genuine raw new package within the
seventeen-test owner. That raw semantic evidence, the reviewed full formatted diff
and the canonical compile remain distinct gates. The existing projection test
wrapper keeps its original source alias; no tests or private harness are added.
The canonical DID seven-test check passed in 14.645 seconds, and indices compiled
with zero tests in 2.194 seconds.
Original sources, assertions/refusals, companions, complete programs and historical
proof identities remain unchanged. These are bounded fragments, not unmodified
monolithic owners. Full corpus/Fold, remaining functional owners, applicable fresh
proofs/funded application/replay, native platforms, CI/publication and the held
invocation/two-contract gates remain open.


## Unit initializers and wide-zero source qualification (2026-12-05)

Two more functional source snapshots now use reviewed scoped type imports and
original argument names. The full generated diffs preserve nominal types, literal
bytes and padding, statement/call order, refusals, effects, gas and witness order.
The Unit snapshot saves 28,490 bytes and 340 lines; Wide saves 3,687 bytes and
112 lines. All nineteen retained main checked programs and their available
companions remain byte-identical. Missing older Wide origins/capabilities are
recorded as absent. This adds no flat-body or native-frame selection claim.

All original Unit owner predicates passed through independently reviewed bounded
phases: one test with 95 cases, 344 route executions and 126 official VM query
replays; fresh TS with 66 successes and 29 refusals; four source refusals; six
exact ordered API error lists; sole conditional-0 atom42 rejection; and both
library-report controls. Two boundary fixtures passed TS/Rust admission, with
nonempty entries, and their Rust crates passed metadata resolution and
all-target compilation. Strict Clippy passed for the consumer, emitted main and
both Rust boundary crates. Boundary runtime execution is not claimed.

Wide passed its six behavior tests, conditional test and positive API program.
The fresh original TS capture contains 24 pure, 16 stateful, eight error and
24 conditional rows; eight witness failures are asserted but not serialized.
Both API refusals preserve the original intended primary spans. Four separate
copied-reference mutations are rejected. Both generated dependencies retain
`ledger-transaction`. Wide has no original Clippy, source-refusal or library
control gate. Its owner requires recording; its registry uses functional-only
flags. This qualification does not conflate those modes or establish execution
of default-bundled packages.

Qualification binds source epoch `8675adc7da9e95585e61a9af22595659cf6a6bbb`.
Each graph retains one SDK and macro crate with root-exact external identities
and checksums. Consumer manifests retain thirteen patches; emitted manifests
retain their original seventeen. Private lock resolution does not rewrite raw
publication manifests. Canonical post-refresh library checks compile both
formatted snapshots with zero registered semantic tests; the original fresh
raw-owner tests above remain separate evidence. The portable evidence index is
`tools/compact-rust-backend/tests/readability/unit-wide-source-pair-20261205.json`.

These are bounded host Python/Chez/Node and Docker Linux ARM64 results, not an
unmodified monolithic owner or native Linux qualification. Original fixtures,
assertions/refusals, source/artifact/proof identities and historical stores remain
unchanged. Full corpus/Fold closure, applicable proofs/funded application/replay,
held invocation/two-contract gates, native platforms and CI/publication remain
open. Implementation remains local pending publication authorization.


## Local delivery documentation draft — 2026-12-06

At clean signed `3d13966c` (Epoch B, 9,984 tracked files), literal-preserving
host-module placement and its focused controls have actual independent evidence.
The [readability guide](../guides/generated-rust-readability.md) distinguishes
current artifact bindings from genuine generation at `1c7cf9b0` (Epoch A).
All earlier dated entries above remain unchanged, including then-open scopes.
This section is an unapplied docs draft, not whole-goal acceptance.

The first eleven canonical consumers have independently reviewed current
metadata/lock/source and raw/OUT_DIR joins, 17 original integration-test passes
across ten targets, and eleven zero-test libraries. Two zero-test-only packages
establish compilation/target accounting, not behavior. Both accepted probes
retain separate genuine Epoch A generation and original locked private-crate
compilation; the nine retained laws have historical applicability only. The
remaining canonical corpus is open. The next-seven/nine-test selection remains
research planning and is not qualified execution.

Full Fold's recorded 21-source/50-TS/50-Rust-plus-two-legacy bounded closure
keeps its original phase epochs and explicit eight historical source refusals.
The functional/default owner keeps 46 generations, 56 tests / 160 markers /
16 × 256 = 4,096 timed executions and original 24-package strict Clippy scope;
its default outputs remain artifact/size baselines and retained warnings are
not reclassified as universally warning-free generated code. Fifteen exact
registry historical lineages and eight extra-host scopes remain historical,
not fresh Epoch B execution. None closes proof/funding or held Session 2 gates.

The 15 focused controls comprise eight Python, two Rust and five SDK tests,
including independent numeric byte/FAB/transient-hash checks. Full Unicode
predicate-table/formula parity is separate, not a compiled-parser proof.
After final source formatting/assembly, run the complete current backend
library catalogue in its 17 bounded partitions. Enabling existing locked
`proc_macro2` span-locations changes the build context, so old 2,042-law
qualification is not silently transferred. Preserve byte oracles unchanged.

Measured Git size from `0c807501` is 29,125 additions / 14,011 deletions =
43,136 changed lines across 156 files. The approximate 10k–20k estimate
is exceeded without padding or cutting required assertions/goldens. Recompute
size after final presentation; this E-only draft is excluded. Selected checked
Cell admission is not Field/Copy-only, and bounded functional selector/fallback,
name hygiene and research #816–818 limits remain as documented in the guide.

The proof matrix preserves original source/runtime/key/artifact identities and
explicit unavailable payloads; Epoch B source/build controls add no new proof
or current preimage/public-input binding. Linux ARM64 Docker VM Rust/SDK tests
and Mac host Python tools do not establish native Linux/macOS qualification.
Final corpus, proof applicability, formatting/docs/goldens, portable evidence,
integrated review and cleanup/handoff remain required; publication and S2
held main-Ledger9 proof/application/EntryPoint/two-contract gates stay separate.


## Final assembly draft — source3d, accepted158 cutoff

The [final assembly sequence](generated-rust-final-assembly.md) proposes permanent whole-current DID/passport siblings while retaining original `lib.rs` provenance preimages. Its source map is exact to the separately qualified genuine1c/current3d inputs. This is a new path/source assembly proposal, not proof equivalence or final qualification. The existing original tests/refusals and full registry denominator remain required. Final code formatting changes the backend source identity; frozen3d receipts are never renamed as a later pass. One coherent local PR remains the delivery unit, with honest size beyond the approximate10k–20k estimate and no publication authorization.
