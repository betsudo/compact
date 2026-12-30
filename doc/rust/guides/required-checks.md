# Required Rust-AST checks

The `Rust Backend Checks` workflow defines **Rust AST / required** as the stable
branch-protection check for `codex/rust-backend-ast`. It runs on every PR targeting
that branch and every push to it, including documentation-only changes. There
are no path filters on this required workflow.

The aggregate requires successful completion of both matrix lanes and the public
Python job. A failed, cancelled, skipped or missing prerequisite cannot pass.
The core receipt also rejects incomplete checks or changed Cargo locks.

## What runs

| Lane | Checks |
| --- | --- |
| Rust core owners | Formatting; locked/offline all-feature tests and strict all-target Clippy for backend, runtime, macros and testkit |
| Ledger 9 MSRV, Rust 1.99.0 | Backend and generated Jubjub consumer; separately packaged backend; unchanged locks |
| Public Python controls | Ordinary backend Python discovery plus all eight explicit historical-sharder unit methods; exact manual-graph skip policy |

The public Python job runs:

```sh
python3 -B tools/compact-rust-backend/ci_python_checks.py --receipt /tmp/public-python.json
```

Leave `COMPACT_GUARDED_POINT_ROOT` and `COMPACT_CONFORMANCE_BASELINE_ROOT` unset.
The gate refuses environment overrides, empty/duplicate discovery, unrun cases,
unknown skips and changes to the expected manual skip population. Nineteen genuine
graph-dependent parent methods currently produce twenty skip events because one
parent contains two subtests. These are explicitly reported, not public coverage.
The new file-authentication population executes without skips or private setup;
see [retained Python fixtures](retained-python-fixtures.md).

The original authentic graph checks remain available through their explicit
qualification path. Synthetic unit inputs do not qualify historical graphs,
source-to-ZKIR equivalence, proofs or the original 974-case registry. Neither this
bounded workflow nor a green aggregate replaces compiler regeneration, full
consumer/adoption qualification or proof/application gates.

## Enable enforcement after merge

A workflow definition alone does not require passing checks before merge. Configure
the repository branch rule/ruleset for `codex/rust-backend-ast` to require the exact
check name **Rust AST / required**, then confirm its first actual hosted run and
merge-queue policy if one is used. Do not treat an empty check list or a skipped
workflow as qualification. Use ordinary commit messages without `[skip ci]` when
requesting that hosted run.

The local-only delivery prepares the workflow and tests; it does not mutate
GitHub rulesets or dispatch CI. A repository administrator must enable enforcement
when the workflow is merged. Issue #654 records that remaining operational step.

## Proof execution

Proof jobs generate keys with native ZKIR and run the proof, verification and
assertion checks. Build caches reuse build inputs and compiled dependencies.

### Draft Ledger 9 runtime-120 successor

At signed clean local `06947cc2`, the first component-product proof owner
has a 77-path finite Code roster, including 21 added Python modules and its
Node capture script. The manifest and dependent Rust/native/workflow hashes
match; focused source checks pass 43/43 on Mac and 42 pass with one existing
GPG skip in offline Docker Linux arm64. The owner/child process launcher,
distinct signed RAW input policy, native x86 and proof/application gates are
still held. The published draft #841 has not received this local revision.

At signed clean local `00ea66a4`, focused Mac checks pass 39/39 and offline
Docker Linux arm64 checks pass 38 with one existing GPG-tool skip. A reviewed
runtime gate binds the 82 RAW slices actually embedded by rustc to the
independently derived signed-v3 roster digest. The synthetic real-Cargo
late-mutation probe confirms selected runtime refusal after rustc embeds
changed bytes. This is runtime data integrity only; complete same-UID code
custody, signed PR841 input policy, proof-owner later processes, native x86
and final proof/application gates remain open. The published draft has no
new hosted CI for this local revision.

At signed clean local `078ed215`, the Source430 hydrate/consume commands
execute held entry bytes, and Rust `build.rs` runs the RAW selector with five
held transitive Python modules and an isolated import path. Combined focused
workflow, RAW and Source430 controls pass 59/59 on Mac and 58 pass with one
existing GPG skip in offline Docker Linux arm64. The 55-row Code closure and
eight manifest guards match. This source result leaves Rust `include_bytes!`
staging, proof-owner later processes, three signed authorities and native
x86/proof/application gates open. The published draft #841 remains at its
older failing head; no hosted CI was run for this local revision.

At signed clean local `5a3325876`, the two Source430 entry guards match the
committed entry digest. The workflow draft suite passes 14/14 on Mac,
offline Docker Linux arm64 and emulated `linux/amd64`. The separate RAW
policy/signature, transitive selector imports, Rust `include_bytes!` reads
and later proof-owner process imports remain held. The published draft #841
has not received this local change or a new hosted CI run.

For the local #841 source and refusal preflight, run the focused RAW proof-input
tests and the Source430 reader tests before spending a hosted CI run:

```sh
python3 -B -m unittest discover -s tools/compact-rust-backend \
  -p 'test_current_readable_raw_proof*' -q
PYTHONPATH=tools/compact-rust-backend:.github/scripts python3 -B -m unittest \
  test_source430_pr841_reader test_check_fixture_outputs \
  test_source430_pr841_render test_source430_pr841_native_authority \
  test_source430_hydration -q
```

At implementation commit `bd483547`, also run the exact native Vector and cross-job
transfer source roster:

```sh
PYTHONPATH=tools/compact-rust-backend:.github/scripts python3 -B -m unittest \
  test_authorize_native_vector_pr841 test_native_vector_pr841_archive \
  test_native_vector_pr841_authority test_native_vector_pr841_closed_entry \
  test_native_vector_pr841_completed test_native_vector_pr841_driver \
  test_native_vector_pr841_policy test_source430_pr841_transfer \
  test_current_vector_pr841_proof_routes \
  test_current_vector_pr841_qualification test_pr841_workflow_draft -q
PYTHONPATH=tools/compact-rust-backend:.github/scripts python3 -B -m unittest \
  test_current_vector_native_120_profile -q
```

The first command passed 40/40 on macOS arm64, offline Docker Linux arm64
and emulated Docker `linux/amd64` at that head. The original signed native120
command passed 7/7 on Mac and Docker arm64. Mount the exact committed tree
and authentic Git metadata read-only for Docker. Emulated amd64 is a fast
source check, not native x86 qualification.

At clean signed canonical local `05f7b838`, the seven RAW proof preflights
launch a retained-byte closed entry before selector import. The focused
workflow and closed-entry roster is:

```sh
PYTHONPATH=tools/compact-rust-backend:.github/scripts python3 -B -m unittest \
  test_pr841_workflow_draft test_native_vector_pr841_closed_entry -q
```

That roster passed 15/15 in offline Docker Linux arm64 and emulated
`linux/amd64`. On macOS arm64 it passed alongside the original RAW and native
Vector source/refusal rosters, 55/55 total. Independent review passed for
source only; the retained receipt is
`ledger9-pr841-raw-proof-selector-20261229/canonical-closed-bootstrap-05f7b838-20261229.md`
under local evidence. The distinct RAW input-selection policy/signature is
absent, so no positive proof route is authorized. Rust `build.rs` and later
proof-owner imports need separate exact-byte binding at use. Two Source430
zero-hash guards remain, and the published older draft #841 is red. No fresh
proof, native x86, funded default-strict application/replay or hosted CI is
qualified by these checks.

These tests check source routing, historical behavior, cross-job custody and
early refusals. They do not issue either Root subject, run a native x86 owner,
prove a circuit, verify a fresh proof or apply a funded transaction. The
Source430 consumer must enter through its isolated native Linux x86 `consume`
action; direct Python execution is not an authoritative full75/67 run.
Freeze the workflow and both closed-entry hashes, issue the Source430 F885
subject/signature/roles, then freeze the cohort and issue the native Vector
Root subject/signature before a positive native run. The workflow's two
Source430 entry guards now pin the committed entry bytes; RAW proof refusal
remains until its separate signed inputs and tests are complete. The
[Ledger 9 status digest](../ledger9-status.md#draft-841-local-successor-boundary)
tracks the current signed local head and remaining native/CI gates.

## Temporary repository workflow profiles

GitHub supports enabling and disabling individual workflows through its API.
[`workflow_control.py`](../../../scripts/workflow_control.py) wraps those controls
with a read-only plan, an explicit repository, a create-only state snapshot and
live state verification. It uses the existing `gh` login and never edits workflow
files, cancels running jobs, merges PRs or changes branch protection.

```sh
python3 scripts/workflow_control.py --repo betsudo/compact list
python3 scripts/workflow_control.py --repo betsudo/compact focus

# Apply the displayed focus plan; retain the snapshot until it is restored.
CI_STATE_DIR="$(mktemp -d)"
python3 scripts/workflow_control.py --repo betsudo/compact focus \
  --apply --snapshot "$CI_STATE_DIR/before.json"

# Enable one workflow when its component needs qualification.
python3 scripts/workflow_control.py --repo betsudo/compact enable ci-specification.yml \
  --apply --snapshot "$CI_STATE_DIR/enable-agda.json"

# Restore only the operations from the original focus plan.
python3 scripts/workflow_control.py --repo betsudo/compact restore "$CI_STATE_DIR/before.json" \
  --apply --snapshot "$CI_STATE_DIR/restore.json"
```

`enable` and `disable` accept exact workflow filenames. Without `--apply`, every
command is a dry run. Apply writes its snapshot before the first remote mutation;
if a later API call fails, the same snapshot can reconcile partial changes.
Restoration checks repository, workflow identity and current state. Unknown
workflows are left unchanged; an explicitly requested unregistered workflow is an
error. The script protects Rust-AST, compiler-build and security workflows
from disabling. It refuses unexpected states such as inactivity suspension.

The `focus` profile pauses editor, TypeScript debugger/runtime, Agda, unrelated
CLI/release/publishing, upstream contract qualification, documentation sync and
scheduled fuzzing workflows. Rust, compiler-build, security, ledger-line checks,
changelog checks and result reporting remain available. This is a temporary Rust
backend delivery profile: restore or enable the relevant workflows before changing
those components, specification work or full release qualification.

**Workflow state is repository-wide, across all branches.** Disabling a workflow
can leave a required check on another branch pending; inspect that branch's rules
before applying a profile there. Enabling a workflow does not replay missed events.
Use an eligible new PR event or an explicit dispatch where the workflow supports
it. Manual dispatch registration may require the file on GitHub's default branch;
new feature-branch workflows can run from a fresh PR event. A disabled workflow or
an empty check list never counts as a passing gate.

## Header regressions versus inherited header debt

The AST line has pre-existing files that do not meet the repository's full license
header template. Short SPDX notices are **not** accepted as replacements by this
policy. Pull requests run `scripts/check_header_regressions.py` against the frozen
PR base commit: it runs the original full-tree validator, reports all missing
headers, and tolerates a violation only when the file's current bytes equal its
base blob. New, renamed or modified violations fail. The receipt identifies every
inherited path and digest; a passing PR result means **no new violations**, not
full-tree compliance. All newly authored/modified Python files in these PRs carry
the full template.

The original `python3 add_headers.py --validate` remains unchanged and runs strictly
for scheduled/manual Compiler Build qualification. It will still report inherited
debt until that work is remediated; this is an explicit limitation tracked in
[issue #659](https://github.com/betsudo/compact/issues/659).
Retained and generated fixture bytes are not rewritten to make the gate green.
Base objects are read with two batched Git calls rather than one process per file.

## PR #841 first component proof owner source checks (30 December 2026)

The retained first-owner route has separate source/refusal checks for its Python import domain, original Node capture and workflow pins. At the final candidate head, run `test_pr841_first_owner_launcher.py`, `test_pr841_owner_import_domain.py`, `test_vector_component_products_capture_at_use.py` and `test_pr841_workflow_draft.py` under `tools/compact-rust-backend/` on macOS and offline Linux Docker with the authentic repository Git directory mounted read-only. Check the 80-row Code manifest against physical mode, size and SHA, and run `scripts/check_header_regressions.py` against the actual PR base commit, not a recent local slice base.

Passing these checks establishes source controls only. The distinct RAW proof-input subject and detached signature must bind the frozen final Code/workflow bytes before the original owner can run in selected mode. Then retain genuine proof, independent verification, funded default-strict application and replay refusal evidence at that exact head. Emulated x86 checks do not replace native Linux/x86 qualification; hosted CI follows local validation. The full-header regression gate against #841’s actual PR base `4ac997b` passed at signed local `abb5daf` with zero new violations. Draft #841 remains unmerged while the signed selection, proof, native and CI gates remain open.

The reviewed distinct RAW subject/signature is present at signed local `a0bbc25e4`. Validate `inspect_authority()` with `COMPACT_CURRENT_READABLE_RAW_EPOCH=pr841-runtime120-v1:<subject SHA256>` at the clean head; it must return `RAW_PROOF_INPUT_SELECTION_ONLY`, 1,142 input pins and 82 members. The affected 60-test roster passed on macOS and offline Docker Linux ARM64, with the repository Git directory mounted read-only. Source-only route dispatch checks supplement central and named-owner behavioral missing-policy refusals. This inspector does not prove execution. Run the original owner with real proof and refusal evidence, then complete separate Source430/native admission and native x86/final-head CI before considering #841 for merge.
