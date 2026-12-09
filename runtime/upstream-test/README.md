# Opt-in pinned upstream runtime tests

This directory retains four COMPLETE runtime unit modules from Compact commit
`672bd0f226f47a7d036c5c074ce71fbe1af1925e`: compact-types, conformance,
schnorr and stdlib. Every byte, inline fixture, assertion, refusal and
parameterized loop is retained. The filename-only transport is documented in
`provenance.json`. These are four selected modules, not the entire upstream test
inventory. Their fresh parameterized case count must be observed, not inferred
from a historical run.

From `runtime/`, with the repository's normal build prerequisites and exact
current lock installation available, run:

```sh
npm run test:upstream
```

The command runs the existing runtime build, then executes all four files through
`vitest.upstream.config.mjs`. It returns the real build/test status: unresolved
compatibility failures remain red exit 1. There are no waivers, exclusions,
expected-failure rewrites, green-only subsets or `|| true`. The standard command
must be run without a test-name filter, grep, skip/focus, shard or passing-only
retry when recording compatibility evidence.

## Compiled runtime transport

The original test imports remain `../src/index.js`. This opt-in config maps that
EXACT specifier to this package's freshly built `dist/index.js`, using its own
config URL rather than the caller's working directory. All relative runtime
imports then use the real emitted dist tree; no source/class extraction or
replacement upstream runtime is substituted. The config has one worker, no file
parallelism, no retry/bail, and refuses an empty selection. Build prerequisites
include the existing Scheme version generator and TypeScript toolchain.

Current package/runtime version 0.18.0 and its lock select onchain runtime 4.0.1
and Vitest 4.1.4. The pinned original context was development runtime 0.21.101,
onchain 4.0.0-rc.3 and Vitest 4.1.11. This harness runs the preserved ORIGINAL
TESTS against the CURRENT implementation/dependency profile. It does not install
or relabel the old lock, claim released 0.21.0 parity, or change dependency policy.

The `.original.ts` filenames deliberately do not match default Vitest
`.test.*`/`.spec.*` discovery, and the config filename is not a default config
name. Existing current `test/*.test.ts`, the existing `npm test` command and all
production files remain unchanged. Current tests and pinned originals are both
maintained; one set must not replace the other.

## Evidence and limits

Collection evaluates descriptors and other module-level public samples, so it
is a real runtime phase. Keep full list/run reports, both exits, warnings,
failures and stacks. Compare `Counter(relative file, exact full test title)` with
multiplicity and every raw row/status; duplicate parameterized titles are valid.
Do not use sets, sum this selection with overlapping focused/current gates, or
infer global unique coverage. A successful build or nonempty report alone is
not a pass of the four modules.

Local Darwin arm64 qualification at `9be5c77d94ef4e2e6c2edccc03a53779f7e7e6cf`
used authentic version generation and strict compilation before direct pinned
Node/Vitest execution through this exact config. All 924 original cases ran:
909 passed and 15 failed, with no pending or todo cases. The failures remain
three export-coverage differences and six each for strict JubjubScalar and
Curve25519 samples; they are not waived. The separate current 151 cases, bounds
three and focused original descriptor/BOM nine all passed. See the
[signed scoped qualification](../../doc/rust/qualification/qualification-runtime-upstream-darwin-v1.json).

The controlled run did not dispatch the npm wrapper itself. Default files-only
discovery excluded these four originals in the prepared current/mirror layout;
it did not execute the full repository's default suite. Required CI, native Linux
and full runtime compatibility remain unqualified. Pure runtime tests do not
qualify Ledger SDK proofs/funding/replay, generated Rust parity or physical width
policy. Public EntryPoint and real two-contract holds remain. No stored
proof/key/SRS/bZKIR/private store fixture is part of these four files.
