# Original sized-Uint-zero frontend fixture

This directory keeps the exact reviewed/qualified matcher harness and all twelve
pinned original bodies in Git. It is a fixture port, not a generic compiler test
runner or a new default-suite entry. `focused-sized-uint-zero.ss` is unchanged:
44,897 bytes, SHA256 `d17252c1...`. It includes the current 885-line test framework,
the `(go).failed` bootstrap, one original at `expand-modules-and-types` and eleven
at `infer-types`: three structural `returns`, six `succeeds`, three exact `oops`.
No matcher, IR projection, rewritten assertion or native-Field normalization is
added. `provenance.json` records full hashes, source spans and the explicit v3
profile.

`original-12-blocks.json` is byte-identical to the source-frontier snapshot
(`50ce42b7...`). Its `executed: false` is historical snapshot metadata, preserved
for that identity. The separately recorded qualification below reports the actual
frontend run; do not edit the original snapshot to relabel its epoch.

## Recorded scope

The owner-retained local Darwin arm64 run at `f1003741` passed the actual 1/1 and
11/11 groups with all twelve original assertions. Independent actual audit
`b1e3d2e0...` and signed Root qualification `7e372dcb...` bind that run; full hashes
and source/compiler identities are in `provenance.json`. Porting the same bytes
here neither reruns them nor adds duplicate unique original coverage. The scoped
record does not qualify aggregate/valid-JS suites, v2 regressions, generated
Rust/TypeScript, backend/SDK/proofs/funding/replay, native Linux, CI or the broad
Ledger 9 milestone. Held EntryPoint/two-contract policies remain unchanged.

## Execution boundary

**Do not invoke this file from the repository working directory, including with
`--list`.** Loading its inherited framework can recreate `compiler/testdir` and
touch `replacement-results.ss`. This exact file deliberately has no added safety
wrapper, because its qualified bytes are preserved. It must run only through a
separately reviewed qualification runner that creates and checks a fresh owned
build mirror and scratch working directory. It is not wired into the legacy
`compiler/test.ss` or default suite; v2 behavior needs its separate review/gate.

That runner is not included in this fixture port. A valid reproduction must:

- Bind the matching 69 compiler Source inputs and actual compiled import closure,
  including build helpers, toolchain objects and library search paths. A matching
  source filename or arbitrary installed `scheme` is insufficient.
- Build with a compatible Chez Scheme ABI/platform and the matching Nanopass and
  RoughDraft libraries. Recorded qualification used native Darwin arm64 Chez
  10.3.0/tarm64osx; those compiled objects are not portable Linux objects.
- Bind the current `compiler/standard-library.compact` hash in `provenance.json`;
  use the qualified compiler Source/profile, not an ambient installed compiler or
  a wholesale pinned-main standard-library replacement.
- Verify exact staged fixture/source hashes before and after, use exclusively
  owned working/output paths with disk/process limits and cleanup ownership,
  capture list/run stdout/stderr/status, and require the actual 1/1 + 11/11 group
  summaries, twelve success records, `failed=#f`, exit 0 and reaped descendants.
  Printed list/end labels or compilation alone are insufficient.

These are prerequisites for the future repo-owned runner, not a manual copy or
launch recipe. Fixture presence does not attest that any CI job exercised it.
