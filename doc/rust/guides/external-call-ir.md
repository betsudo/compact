# Private external-call IR — experimental schema 21

This slice preserves a typed external-contract call for the Rust consumer. Generated external invocation remains unavailable. Ordinary IR schema **20**, runtime ABI **54** and existing compatibility requirements stay unchanged. Only the private producer with `compile-contract-statements` and ZKIR v3 selects experimental **21**, and only when the program contains an external-call leaf. Public v2/v3 source-call refusals remain in place.

## Transport and refusal

The serialized expression tag is `external_contract_call`. Its complete typed shape is:

```text
ExternalContractCall {
    receiver: Expr,
    declaration: {
        name: String,
        reference_type: Type,
        circuits: [{
            name: String,
            declared_pure: bool,
            parameter_types: [Type],
            result_type: Type,
        }],
    },
    circuit: String,
    arguments: [Expr],
}
```

`name` and `circuit` preserve raw Compact names, including the selected selector. Declaration names must be nonempty; member names must be nonempty and unique, without Rust identifier sanitization: spellings such as `self`, `Self`, `crate`, `_`, `$`, `match`, `move` and `async` stay byte-exact. This structural check supplies neither source lexical validation nor installed interface authority. Rust representation checks still apply to `reference_type`. `reference_type` retains the producer's exact nominal address struct, including any collision-renamed Rust name: one `bytes: Bytes<32>` field. The inferred receiver must match that full type. This checks transport consistency; it does not authenticate a contract interface or installed operation.

The producer resolves transparent and nominal receiver aliases to extract the complete contract interface while retaining the exact `type-ir` receiver carrier in `reference_type`. The consumer checks unique interface members, complete signature types, selector membership and arity with existing generic type rules. It walks the receiver before ordered arguments once. Full interface/type metadata enters resource accounting and origin binding; the external selector adds no local-call graph edge. There is no Callee/Uint64/Cell0 signature allowlist.

`declared_pure` remains a raw source bool. Neither value determines exported proof applicability or installed verifier authority. Both values round-trip in the Rust transport. The current fork's private producer rejects pure interface declarations; this is a **current-profile limitation**, not a claimed blanket pinned-mainstream refusal. Ordinary pure-context and constructor invocation refusals remain.

Rendering returns `UnsupportedExternalInvocation`, preserving existing source-location wrappers and the original leaf occurrence. External leaves under schema 20, schema 21 without such a leaf and unknown future versions refuse. An external operation cannot disappear through dead-code lowering and publish a supported contract. No local-call/witness substitution or new recorded/observed capability is supplied.

See the complete [actual Caller IR](../../../tools/compact-rust-backend/src/external_contract_calls/tests/caller-v3.json), [ordinary Callee IR](../../../tools/compact-rust-backend/src/external_contract_calls/tests/callee-v3.json) and [typed definition](../../../tools/compact-rust-backend/src/ir.rs).

## Measured scope

| Boundary | Status in this slice |
|---|---|
| Private source transport and typed consumer | 45 source assertions and 25 focused Rust tests pass, including receiver aliases and raw metadata names. Caller retains its external-call let and ordered continuation. |
| Full backend library and source-owner controls | Host Darwin ARM64 and native Linux ARM64 Docker each pass 2,101 tests, 0 failures and 9 original ignores. The 25 focused and 3 new historical-inverse controls are included in that census. Nine Python source-owner controls, `check-external`, formatting and strict Clippy pass. |
| Ordinary schema 20 control | One complete fresh-process Callee IR comparison is exactly 4,379 bytes equal, without alpha normalization. Callee renders with real metadata and retains its existing recorded/observed capabilities. |
| Ordinary RAW capture | All 76 generation cases and two original refusals passed. Independent comparison checked all 1,906 output files: 76 Rust libraries, 76 IRs, 91 Programs and 146 ZKIR files are byte-exact; 221 environment-context members have exact, separately reviewed afterimages. Current source/RAW admission remains separate. |
| Typed refusals and selected formatting | All fourteen original typed refusals and five disposable formatting comparisons pass in Docker and independent retained-body review. The standalone host build-script admission/default/refusal probe passes without building its SDK graph. Current CI context wiring and native qualification remain separate. |
| Generated external invocation | Unavailable. Caller reaches the explicit refusal; its post-call continuation is preserved structurally, not executed or fully admitted. |
| Released SDK1, fresh proofs and joint transaction | No new qualification. Public EntryPoint and real secure two-contract finalization remain held/open. |

The Docker Rust/Python controls run natively on Linux ARM64; Docker Scheme runs through AMD64 emulation. These are local source/library checks, not native x86 CI or SDK/proof qualification. Counts overlap and must not be added. The formatting-only final helper change composes the recorded full-library passes through exact non-whitespace equality; its final formatting and Clippy checks pass separately.

Five retained exhaustive oracle matchers need explicit new enum arms. A separately pinned, test-only inverse authenticates each whole current file and one unique exact hunk, reconstructs its complete merged predecessor bytes, then enters the unchanged historical projection chain. Historical manifests, assertions and refusal controls remain required; no historical oracle is repinned to current semantics.

These checks cover the finite ordinary corpus, without claiming every upstream fixture or generated external-call execution. The audit preserves all 364 original descriptor outcomes, including 98 already-unequal baseline observations. Source-origin substitutions are restricted to seven unchanged absolute-source arguments and their exact manifest bindings; no bytes are normalized. The fresh fourteen-refusal and five-format observations pass their independent data gates. Current authority and native qualification remain separate gates.

The original [EntryPoint fixtures](../../../test-center/composable/EntryPoint/) and assertions remain unchanged. Their honest transfer oracle returns 990, with balance 990, decoys 0 and payments 1. Substitution to the declared same-shaped `decoy` returns 10, with balance 1000, decoys 1 and payments 1, before the original proof-binding refusal. Those runtime/proof assertions remain acceptance requirements; this slice does not execute them. `decoy` is a valid declared selector, so schema validation cannot replace the later source/artifact/proof-binding refusal with an unknown-selector error.

## Reproduce the focused controls

Run from the repository root in the prepared compiler-source environment, with Chez Scheme 10.3.0 and its matching `CHEZSCHEMELIBDIRS`. The driver creates the output directory: supply an **absent** path whose parent already exists.

```sh
scheme --script compiler/test-rust-external-contract-call-ir.ss \
  /absolute/path/to/new-external-ir-output
```

The source driver owns the private flags and preserves the ordinary source refusals. The checked-in source owner validates its pinned inputs with `python3 -B .github/scripts/scheme_ci.py check-external --root .`; `python3 -B .github/scripts/test_scheme_ci.py` runs the nine Python controls. The private Scheme driver remains bounded by its owner's 300-second timeout. For the Rust controls, register an exclusive target and apply the existing local resource policy. The retained host checks used 900-second command bounds, a 2 GiB target and a 50 GiB Data floor; those are source-check budgets, not prover budgets.

```sh
export CARGO_TARGET_DIR=/absolute/path/to/owned-external-ir-target
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 RAYON_NUM_THREADS=2
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
rustup run 1.99.0 cargo test \
  --manifest-path tools/compact-rust-backend/Cargo.toml \
  --lib external_contract_call --locked --offline --jobs 2
# Full existing library owner: preserve original ignores and default stack.
rustup run 1.99.0 cargo test \
  --manifest-path tools/compact-rust-backend/Cargo.toml \
  --lib --locked --offline --jobs 2
rustup run 1.99.0 cargo clippy \
  --manifest-path tools/compact-rust-backend/Cargo.toml \
  --lib --tests --locked --offline --jobs 2 -- -D warnings
```

Compiler **0.31.227** uses Ledger 8 language **0.23.105**, while explicit ZKIR v3/Ledger 9 selects language **0.28.0**. This internal, unavailable invocation route adds no compiler/package version bump or generated/runtime compatibility change; ordinary schema 20 and ABI 54 remain the contracts.

## Remaining connection

The next connection must join the preserved leaf and its eventual call record to one compiler-owned proof-binding boundary. Existing `lower-bound-call` in [circuit-passes.ss](../../../compiler/circuit-passes.ss) is the source-statement owner to share or extract; do not add a second commitment/hash construction in Rust. Existing [`RecordingFrame::kernel_claim_contract_call`](../../../runtime-rs/src/recording/kernel.rs), [`ledger::kernel_claim_contract_call_program`](../../../runtime-rs/src/ledger/kernel.rs) and [`transaction::prepare_cross_contract_call`](../../../runtime-rs/src/transaction/pair.rs) are building blocks. Connecting the source-bound selector, installed operation/verifier and joint caller/callee traces remains separate work under [#730](https://github.com/betsudo/compact/issues/730).
