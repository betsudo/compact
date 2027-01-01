# Recording effect algebra: capability and retirement

**Maintainer-reported local closure: compiler 0.31.135 / ledger8.1.3, with historical checkpoints retained separately.** The [closure report](closure-report.md) and [evidence index](closure-evidence.json) record the original eleven DoD, EA00–EA13 and contribution history. [Evidence availability](evidence-availability.md) separates published source/reviews from maintainer-only historical acceptance. This publication preserves all original 84 retirement rows and creates no new execution or coverage result.

## Architecture

Production recording follows typed lowering, composition checking, independent structural/type validation and rendering. Supported operations compose into a checked plan; unsupported operations produce checked compiler refusals. An invalid plan is fatal. Historical whole-contract recognizers are test references, with no production admission fallback.

Ordinary entry points use `select_checked_observed` → `lower_with_calls_observed` → `check_with_calls_observed` → `validate::check` → rendering. Effectful roots share the algebra at their preserved boundary. The common pure semantic fold has a syntax-producing `NativeSink` and a `BodyCheckSink` with unit output. Signature, carrier, layout, encoding and resource rules remain explicit obligations. Structural validation is not a formal semantic equivalence proof.

Domains include scalar and aggregate values; bounded arithmetic/coercions; bytes/enums/hashes/commitments/Jubjub; control and lexical scopes; typed ledger slots; witnesses/calls; ledger8 context, kernel and ordered Zswap intents. Native Map/Fold support and direct recording support are distinct: native Fold or a certified pure helper does not imply a new direct effect-plan Fold operation. Recursive calls, expanded work, layout and representation violations receive bounded refusals. Later-ledger primitives and a production network SDK remain outside the goal.

## Stages must stay separate

| Stage | Required evidence |
|---|---|
| Native emission/compilation | Source, IR, generated files, package inputs and actual toolchain |
| Native execution | Selected executable outcomes, ordering and errors |
| Recording | Checked plan, capability outcome and source identity |
| Public replay | Initial-state replay, effects, failures and metering |
| Preparation | Trace/intents/context reconciliation and official transcript partition |
| Proof | Applicable genuine circuit/key/runtime binding, proof and verification |
| Application | Balanced transaction under declared ledger policy and replay refusal |

An emitted API is not an executed proof. Applicability flags are not completed proofs. Native-valid code can receive a typed recording refusal. Selected successful and negative outcomes establish only their declared cases and premises.

## Current local readability implementation — 9 December 2026

The [readability guide](../guides/generated-rust-readability.md) describes the bounded implementation present at local e1: exact byte labels and padding, collision-safe scoped imports, private-native naming and ordered argument captures. Native query frames and selected Copy functional graphs reuse consuming owners; unsupported owned/witnessed graphs retain their existing renderer. The functional DID still reaches indentation 400. Explicit context, witness, private-state, effects, gas and FAB boundaries remain. Accepted e1 DID emission presents the source/IR-bound witness argument `challengeHash: Field`; its earlier stored preimage used `__compact_param_0`, and deterministic fallbacks remain elsewhere.

The earlier source composition preserved 13 historical libraries while selecting complete current siblings through coupled Cargo/registry paths; those selectors are already present locally and remain unchanged by the H2 body plan. A stdlib-only normal-unit identity leaf centralizes selected proof-checks/lib+ledger artifact custody with caller-owned family/history/IR tables. Pure VC keeps its different dev/proc-macro/metadata-feature policy and separates current Rust from historical capture validation. These bounded source-owner changes add no public ABI, invocation framework or proof applicability; coherent body refresh and fresh consumer/proof qualification stay separate.

The [assembly plan](../plans/generated-rust-final-assembly.md) retains accepted 166 source 3d consumer facts, the older 165 remaining-owner cutoff and focused 88/30 host-control limits as history. Normal 88's missing immediate pre-import 200 check remains C1; later zero-import/test admission cannot repair that history. VC's published-ledger/runtime/JS preimage refusals remain. Existing original FullFold1c evidence retains its own source/mode rather than becoming current3d acceptance. The prior 91-module host catalogue and 93-module Source catalogue do not establish final imports/discovery or dynamic Cargo dispatch.

At the 9 December 2026 source-preparation cutoff, local e1 has generation-only acceptance for all 284 retained IDs; H2 v6 has 37 bounded staging fixtures and complete 284-body custody. The exact plan references 47 changed bodies and skips 237 equal bodies, with separate current-only guard/registration/status postimages and exact restoration of the two published Ledger 8 archived registries. Their original Merkle `2b404e8b` pins must not be confused with e1 intermediate `d1a9b1d9` or current actual build `bcf80a68`; e1 preimages and original GEN metadata are retained, and historical test expectations stay strict. This does not close H2/current checker, backend 17 partitions, host/retained-IR/OUT_DIR/normal-SDK consumers, applicable proof/platform or independent integrated review. The signed implementation baseline remains e1 until future reviewed application/freeze; no final hash or final result is invented. Its read-only comparison with published `0c807501` is 41 local commits/430 files/98,623 physical changed lines (64,490 additions + 34,133 deletions). Frozen V2's 428 paths/98,284 lines is non-additive history; remeasure after integration. The approximate 10–20k planning target is materially exceeded. No split publication, CI or goal-completion claim follows. All four ADRs remain proposed; #816 modules, #817 generated Rust automatic tests and #818 ambient context/facade remain research. Python guards are not #817 delivery.

This subsection changes none of the historical 84 boundary rows, receipt epochs or proof populations below. It supplies no new proof/preimage/public-input equivalence and leaves Session2's held gates, worktrees, checkpoints, resources and stores untouched. Linux VM Rust execution remains distinct from native Linux/frontend or Mac startup qualification.

### Later Ledger 9 successor proof evidence — 29 December 2026

The [Ledger 9 status](../ledger9-status.md#pr-841-map-proof-bounded-local-result-29-december-2026)
records a bounded runtime-120 Map proof owner at clean signed `4724471c`:
two fresh `put` calls, four distinct standalone/transaction proof bodies,
separate same-runner verification, two funded default-strict applications and
unchanged `IntentAlreadyExists` replay refusals. Independent review checked
its signed one-use authority, exact source, generated artifacts and proof
data. The verifier invocation is separate, but its implementation is the
same Rust runner. This successor evidence does not change the original
Ledger 8 retirement rows or their proof population. Six other original
readable proof invocations, native Linux and the held public EntryPoint and
two-contract gates remain open.

## Original boundary accounting

The [retirement ledger](retirement-ledger.json) retains all **84 original boundaries: 69 retired, seven production semantic/integration obligations and eight historical test artifacts**. The remaining 15 do not authorize whole-contract shape admission. These counts are historical boundary accounting, not language coverage. All original row fields and issue identities are unchanged.

Original family source maps, manifests, inverse payloads and laws retain their own authority. Machine-specific receipt locators in the old document have become explicit historical labels with availability statements. This is a metadata successor; it neither repins original authorities nor makes missing external receipts available. The original document is preserved at signed staging commit `05a7885f6518e1ca358896aec03cc028a66f8c13`.

## Reviewed corrections and limits

- #618 uses checked compiler refusals at the actual failed node, including resource limits. Exact old shape diagnostics remain historical.
- #621/#624 enforce tuple trait obligations where operations require them; #627 bounds conversion work.
- #626/#629 correct Rust keyword escaping and lexical allocation/collision handling.
- #630 uses direct Rust AST assembly to avoid deep token reparsing; selected Map/Fold and stack controls have separate scope.
- Fixed-width Field commitments are supported. Tests that formerly used them as unsupported sentinels moved to genuine refusal controls. Transient-origin diagnostics (#612) remain proposed, not enforced here.
- #633 preserves source occurrences and bounded related callers where available. Missing source metadata does not reject an otherwise supported native program. Selected frame reductions are not a universal stack bound.
- Successful-only `TypeBoundsSession` facts are scoped to immutable bindings and invalidated on raw-key shadowing. They do not certify semantic type/carrier rules.
- ADR0499 and successors correct nonproof native Zswap recording expectations. Recording/observed availability never turns a nonproof export into a proof-required one.

## Evidence epochs

| Population / checkpoint | Recorded outcome and scope |
|---|---|
| Extracted core `d18cddae` | Fresh 1,673 backend unit and 154 rendering tests passed; seven existing ignored unit tests; 162 default runtime tests; 121 focused Python checks. Six source-qualified frontend emissions, three selected generated snapshot comparisons. |
| Retained ledger8.1.3 `904964b6` / `7dece65f` | Accepted affected proof, consumer and archive evidence retains its original commands, keys, compiler label and policy. Current production sources/dependency inputs were separately matched. This is authenticated reuse, not newly executed current-core proof totals. |
| Retained 257-source qualification | 169 flat goldens, 86 generated consumers and two export-only probes; 605 recorded/observed API rows, 545 proof-applicable. All 257 isolated crates compiled in their original recorded epoch. Flags are not 545 proofs. |
| Deferred Forge `82654354` | Separate opt-in local tooling, excluded by the owner from this contribution stack. Historical adapter controls passed; a newer installed Forge build is not automatically qualified. Forge qualification is not a #508 closure gate. |
| Frozen historical source `ab132650` | On 2026-10-16, independent review accepted all 974 exact cases and original outer source/authority/final Git checks. Complete wall time was 27,005.032 seconds. This is historical-law qualification, not current proof execution. The disclosed configuration incident remains part of acceptance. |
| Retained fixture/discovery qualification | Explicit authenticated conformance and graph inputs repair ordinary discovery. All 281 current cases passed in 18.27 seconds complete process after independent review; direct graph CLI compatibility passed its ten overlapping cases separately. Original 30 conformance and ten graph test methods remain unchanged. Earlier 90 affected passes are included in this population, not additive coverage. |

Earlier source continuity checked 814 backend, 47 runtime, nine macro, nine testkit and 169 proof-smoke source-tree files against accepted `7dece65f`; these are file counts, not test totals. All 59 prior runtime pins and 606 source/IR/consumer pins matched. Runtime8.0.3 evidence cannot be relabeled8.1.3. Compiler .133 artifacts cannot be relabeled .134. Original 487-export and later 605-row populations must not be added together.

## Current contribution qualification — 2026-10-16

The original `d18cddae` / `b2d1122e` / `a1d6dc33` rows above describe their own earlier source epochs. The reconstructed contribution stack has separate accepted current-profile evidence:

| Current checkpoint | Accepted finite scope |
|---|---|
| Ledger8.1.3 npm-scope cohort | 31 packaging controls and both real Nix adapter outputs; current compiler 0.31.134 Scheme suite: 46 reported groups and 3,881 passed occurrences. Current normal CLIs and three source-consumer roles were checked, including two Rust behavior methods. Tuple12 was compilation only. |
| Unchanged affected source/input premises | Earlier 1,673 backend passes / seven ignored cases, 21 compatibility passes and 89 Python passes retain their original execution epoch. Independent review accepted relevant-premise reuse after the Nix-only change. These are not new executions or additive coverage. |
| Runtime refresh | 18 fresh current controls: nine helper-boundary, four VM and five testkit methods. Helper and VM controls overlap retained runtime populations. Testkit resolver/IR/assertion controls generate no proofs, parameters or keys. |
| Historical machinery / retained fixtures | 28 and 83 methods passed in their respective earlier source epochs. Independent review accepted unchanged relevant test/source/input premises after the seven-path Nix cohort inheritance: 71 machinery inputs, and the fixture modules plus 150 archive and six graph inputs. This does not relabel the whole-source execution epoch or rerun the historical 974 cases. |

These accepted results have recorded source, tool, input, artifact and feature bindings. The present documentation overlay executes nothing. The ledger preserves both the original source checkpoint and the subsequent publication checkpoint; the original local implementation is identified in the [maintainer-only evidence record](evidence-availability.md), separately from the published source checkpoint. Later closure corrections change documentation only. Original 70 proof calls remain ledger8.0.3 historical evidence. Current 8.1.3 affected proof receipts retain their own narrower circuit/key/runtime scope. The 605 applicability rows are not proofs.

## Reported local composed closure

The [closure report](closure-report.md) separates fresh affected checks, authenticated retained proof/consumer/historical evidence, source identity and all original completion conditions. The original local epoch reported 1,829 Rust passes and seven existing ignored tests. Authenticated Python discovery at that epoch reported 289 passes and zero skips. Default discovery reports manual skips honestly; invalid explicit inputs fail.

The original local contribution train was checked against its recorded qualified epoch. That historical source-identity and acceptance claim follows the [availability policy](evidence-availability.md); it is not a claim that the public whole tree is identical to the private checkpoint. Public source and reviewer-reported local checks have their own linked anchors. Original refs, failed attempts and raw signatures remain retained.

The wide-add producer hold is resolved: the portable current 3.1.2 capture has its own epoch and leaves the old 3.0.0 oracle unchanged. Restored independent output snapshots and checker controls remain present. The private replay-input archive retains original path-bearing provenance and is not an approved public upload or an outer-qualification substitute.

No universal TS/spec parity, Agda semantic proof, production network readiness or newly executed monolithic release gate is claimed. Compiler-level Forge integration remains deferred; the separate opt-in local adapter is already published. Coordinated Rust crate/version/lock migration is required before registry publication and is outside this local epic.

## Candidate-runner incident

An external candidate invocation inherited repository-selection Git environment variables. Temporary Git fixtures then added an accidental common `core.worktree` setting; that 281-case attempt with nine errors remains failed evidence. The setting was removed with every other configuration byte preserved relative to the corrupted pre-repair backup, not a pristine pre-incident snapshot. The accepted run used a real worktree without Git overrides. All 5,602 frozen source hashes/sizes still matched. Independent review found no source-view authentication dependency on the transient setting. The original terminal source/authority/cleanup and post-run Git checks subsequently passed and were independently accepted. Continuous metadata invariance is not claimed.

## Historical terminal acceptance — 2026-10-16

The unchanged four-worker run accounted for **974 unique cases**: 292 ordinary,
548 earlier historical, 128 latest historical and six retained measurement laws.
There were no failures, errors, skips or unrun cases. The measurement laws retain
their D5 inputs; they are not new current performance measurements. Worker
fixtures and original authentication/cleanup contracts passed independent review.
The complete outer execution receipt is bound to report SHA-256
`7cae10e33764e51486e9300d9c937a567ebb85ca8ec0cb92c3053ebc0ae0907b`.

The postterminal audit rechecked the accepted source and evidence premises and
found no additional finite compiler implementation gap. The final composed contribution/history and publication record is now
identified in the closure report. This successor neither reruns proofs nor
changes the original 84 ledger rows or their authorities.

## Runtime-120 literal Vector proof boundary — 2026-12-29

The PR #841 local line has a bounded original literal constant Vector
projection proof result at clean signed `9a5f6816`. A signed one-use GO ran
the unchanged original checker and a separate postrun reviewer accepted its
grant, claim, watchdog and receipt binding. Seven original goldens matched
whole-file; four distinct retained proof bodies, two funded default-strict
applications and unchanged replay refusals were audited. The verifier was
invoked separately through the same Rust implementation, so this is no claim
of a second verifier. The maintainer-local evidence index is
`pr841-literal-vector-final-9a5f6816-20261229/verification.md` under
`~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`, SHA-256
`8213d0d126f63abc587f98c79048efd9de0bf5b73c876c99c6f2ed1d345ed277`.
The 4.1 GiB exclusive Cargo target was removed; proof material remains.
Final-head Map hardening/rerun, five original proof invocations, native Linux,
public generated EntryPoint and real secure two-contract execution remain
outside this bounded result. Draft #841 is not merge-ready.


## Runtime-120 Map proof admission repair — 2026-12-29

The local PR #841 Map route now checks Python bytecode isolation before local
imports and rehashes its physical proof gate at Rust build and runner entry.
A fresh one-use GO ran the unchanged original checker at clean `01fef4c1`.
Independent grant review and pre-cleanup data audit accepted ten original
whole-file goldens, four proof bodies, two funded strict applications and
unchanged replay refusals. Separate verification used the same Rust
implementation. Evidence index: `pr841-map-final-bind-01fef4c1-20261229/verification.md`
under `~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`,
SHA-256 `6ff27a550cd59bc0f5044682a659471b9fc933b2e3bccd54b6b875376516824b`.
The 4.1 GiB target was cleaned. The full auditor needs its now-removed runner
source to rerun, while passed JSON and matching snapshot/logs remain. Five
other original proof owners and native/two-contract qualification remain open.

## Runtime-120 constant-valued Vector proof boundary — 2026-12-29

The constant-valued Vector projection has a distinct one-use signed grant
at clean `b0a9c065`. Its original checker produced two fresh proofs and
reported two funded default-strict applications and unchanged-ledger replay
refusals. Independent grant review and strict pre-cleanup output audit passed;
the latter rehashed seven whole-file original goldens and the physical runner
source. Evidence:
`pr841-valued-proof-final-b0a9c065-20261229/verification.md` under
`~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`,
SHA-256 `ccba3349f108d02e812903f1f112171dd003283970d1718ccbd3e239e4e105a5`.
The exclusive 4.1 GiB target was cleaned and the labeled post-cleanup audit
offers weaker data-only custody. Verification reused the same Rust
implementation; native Linux and secure two-contract execution remain open.

## Runtime-120 original direct Fold proof boundary — 2026-12-29

At clean signed `84dee4f8`, the complete original ten-case Fold checker
exited 0 under its own signed one-use GO. Independent postrun review and
strict pre-cleanup output audit matched 50 original whole-file goldens,
11 fresh proofs, 11 funded default-strict applications and unchanged-ledger
replay refusals, plus ten changed-IR-before-keys refusals. The receipt is
`60db6c5453969ac6da7297989fc77c1e7e68dd30635714125053dfd9ceb742e1`;
see `pr841-direct-fold-final-84dee4f8-20261229/verification.md` under `~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`, SHA-256 `2982b0f2d207ed0d9b841e21ce49d8e6089eaf75611c64f468daaa53eef5f679`. The exclusive target was
cleaned only after strict audit. This is Darwin arm64 and same-implementation
separate verifier evidence; native Linux and real secure two-contract
qualification remain open.

## Runtime-120 original Field wrapper proof boundary — 2026-12-29

At clean signed `7377c6b4`, the original Field wrapper checker exited 0
under a distinct signed one-use GO. Independent grant review and strict
pre-cleanup output audit matched seven whole-file original goldens, two fresh
call proofs/four distinct bodies, two funded default-strict applications,
unchanged-ledger replay refusals and changed IR before keys. The receipt is
`895032e1f0dd8c48c6da31fa7f885c6ac960894a3b10b76c8838a6eb60213fcb`;
see `pr841-field-proof-final-7377c6b4-20261229/verification.md` under `~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`, SHA-256 `41f32f39e28729791f70a5685e39123f2140419cbfe154e6a2d7ca15ef74d5cb`. The exclusive target was
cleaned only after strict audit. This is Darwin arm64 and same-implementation
separate verifier evidence; tuple and Unit proof owners, native Linux and
secure two-contract qualification remain open.

## Runtime-120 original tuple wrapper proof boundary — 2026-12-29

At clean signed `3c3556fa`, the complete original tuple wrapper checker
exited 0 under its own signed one-use GO. Independent grant review and
strict pre-cleanup audit matched ten original whole-file goldens, three
selected k7 keygens, four fresh calls/eight proof bodies, funded
default-strict applications, unchanged-ledger replay refusals and changed
IR before keys. The receipt is
`d751a298e1ed18dd8cdabb7ffae1c2b157526942216dc8020398be9e4ab49db2`;
see `pr841-tuple-proof-final-3c3556fa-20261229/verification.md` under `~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`, SHA-256 `c943c0cb410361c90190b5fe5a956c415770555f527b5bdab305d64e73347a76`. Current folded geometry
is k7/99. The exclusive target was cleaned only after strict audit. This
is Darwin arm64 and same-implementation separate verifier evidence; Unit
proofs, native Linux and secure two-contract qualification remain open.

## Runtime-120 original Unit initializer proof boundary — 2026-12-29

At clean signed `c0ecaf38`, the complete original Unit mutation initializer
proof checker exited 0 under its own signed one-use Darwin arm64 GO.
Independent signed-chain review and strict physical-runner audit passed before
target cleanup: 17 original whole-file goldens, 13 ZKIR models, two selected
k7/61 keygens, 23 commands, four fresh calls/eight distinct proof bodies, four
funded default-strict applications, unchanged-ledger `IntentAlreadyExists`
replay refusals, and separate changed-IR and changed-program refusals before
keys or state. Receipt SHA-256
`f74583442af0b7ba1f8bde3a81475f6845620256823fc2fd43764a8f62f1196f`.

Evidence: `pr841-unit-proof-final-c0ecaf38-20261229/verification.md` under
`~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`, SHA-256
`e94b29ae4bf51b8dc396abac6ba863fe9040d0d486e95131d7f97028d5c46d16`.

Mac and network-disabled Docker Linux ARM64 source checks passed 14/14 each.
The exclusive 4.1 GiB target was cleaned after strict audit; postcleanup
custody is explicitly weaker. Separate verification invokes the same Rust
implementation.

This closes the bounded original proof-owner list locally;
RAW/Source430/native/workflow/final-head CI, native Linux/x86, public
generated EntryPoint and real secure two-contract execution remain open. Draft
#841 is not merge-ready.

## Runtime-120 exact-head signed RAW v3 boundary — 2026-12-29

At clean signed/DCO `338cd9f0`, a fresh offline compiler recipe and the
complete signed RAW v3 roster passed 22/22 original no-proof source commands
and 25/25 owner rows. Both original literal frontend refusals matched exit
255, exact stderr and absent output. Independent full-byte audit rehashed the
signed owner table, physical inputs, compiler logs and whole generated Rust
libraries. Batch SHA-256
`3d26d14ecd25749244397671477d8de90b9e1bc5070870183b1677f9d23820ed`; refusal
SHA-256 `5d593db033d683c85d5e8409ed903ec1738ede6ae0569f551a94fb96bb40a7ff`.

Evidence: `pr841-raw-final-338cd9f0-20261229/verification.md` under
`~/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/`, SHA-256
`f5f0a97cfbf3bde5f19fbb705b2ef2ab19fed651912e96715a22226cf8a4d0dd`. Focused
Mac and offline Docker Linux ARM64 source tests passed 22/22 each. The earlier
signed-but-not-DCO docs head was correctly refused before output; its failure
record remains separate.

This RAW-only Darwin arm64 result adds no SDK, proof, Source430, native Linux,
funded application, public EntryPoint or two-contract authority. A versioned
Source430/workflow successor and final frozen-head native/CI gates remain
open; draft #841 is not merge-ready.
