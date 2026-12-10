# Actual flat and legacy functional execution qualification

This standalone consumer compares actual exported backend bodies using the real runtime traits, arithmetic and NativeLedger8/RecordedLedger8 adapters. It is an explicit manual qualification gate. No generated-body source or handwritten equivalent is checked in.

First run the ignored backend library test `export_checked_linear_execution_bodies`, selecting only that test and supplying `COMPACT_LINEAR_PROBE_OUTPUT` as a new absolute file in a caller-owned existing directory. The exporter passes the retained backend-only constructed canary through the original authoritative checker and FunctionalProgram projector with its labelled test-double authority. It requires the production selector to choose LinearResult and the control to choose Circuit, then exports each actual production finisher with its actual bounds and slots. It refuses to overwrite output.

Then set `LINEAR_PROBE_BODIES` to that exact emitted file and run this directory's `consumer/Cargo.toml` tests using the parent's approved target, disk/resource budget and locked offline SDK setup. The consumer fails compilation if the export environment is absent. Its runtime dependency resolves repository-relatively to the actual runtime-rs; its SDK patch table and lockfile retain the previously qualified graph. Record backend source/head, exporter source, emitted bytes, manifest/lock, runtime dependency and executable hashes, then retain results and clean only owned rebuildable outputs. Do not copy a historical output as a substitute for the current export.

The three consumer tests retain the qualified exact ownership, ingress/producer/first-error/Drop/finish journals and real native/recorded state/effect/private/transcript/cost/replay comparisons. They cover success, read refusal, inner and outer Uint8 bound refusal, and changing-write gas refusal. Outcome retains the executor/private Drop token until explicit drop. Shared arithmetic logging delegates actual add_unsigned rather than inferring side effects for literal construction.

The fixture is backend-constructed IR, not new Compact frontend issuance or authenticated source evidence. This consumer does not qualify branches, calls, witnesses, folds, owned carriers, proofs, funding, transaction replay protection or whole-corpus behavior. A public trace refusing tampered reads or changed starting state is a VM trace check. Fresh production-selector output and a new successful run are required after any relevant change; historical three-test proof-of-concept results do not qualify this integration automatically.


## Reproducible unusual-name and complete Program gates

The adjacent ../native_source_argument_names/capture-ir.json is explicitly
backend-constructed control IR. The standalone consumer also contains four
native/pure/facade name-resolution tests and two complete functional Program
ingress tests. Their expected values, finish and Drop checks are independent
oracles; no generated body or metadata fallback is checked in.

Render that fixture freshly with the current compact-rust-backend executable
(stdin IR, stdout Rust) to a new caller-owned file. Set
NATIVE_SOURCE_NAMES_MODULE to that exact absolute Rust file. The native consumer
provides the conventional extern name for its existing actual_runtime dependency
alias, and includes the unmodified generated file. It does not rewrite paths or
replace the runtime.

Run the ignored library test
recorded::effect_plan::functional_items::artifact_tests::export_checked_functional_ingress_program
with COMPACT_FUNCTIONAL_INGRESS_FIXTURE pointing to the same retained capture IR
and COMPACT_FUNCTIONAL_INGRESS_OUTPUT pointing to an absent owned directory. It
uses the actual checker/projector/full Program owner with a labelled source
authority double. Set FUNCTIONAL_INGRESS_MODULE to the resulting programs.rs,
retaining its sibling checked-programs/program-0.json. Also supply
LINEAR_PROBE_BODIES from the existing actual-body exporter described above;
compilation requires all applicable outputs, with no historical substitution.

Then use this consumer's locked offline manifest and the parent's registered
resource budget to run its unit and integration tests. The original three raw
body cases, four native binding cases and two full Program cases are distinct;
repeated variants add no coverage. Preserve exact emitter/fixture/output/metadata/
manifest/lock/executable hashes. Other source/type/member Unicode policies,
effects, witnesses, failure prefixes, proofs, funding, transaction replay and
native Linux/frontend qualification are outside the scalar ingress canary.


The manual harness registers the generated ledger-transaction cfg value as
expected, using Cargo's check-cfg lint configuration, and keeps that predicate
disabled. It does not expose a transaction feature or resolve additional optional
SDK dependencies. Transaction qualification remains separate; unexpected other
cfg values still warn. See https://doc.rust-lang.org/rustc/check-cfg/cargo-specifics.html.
