# Sized-zero original frontend aggregate fixtures

This directory retains the two complete pinned mainstream TypeScript frontend
suites, their Compact contracts and refusal fixtures, and the exact local input
closure used by the separately reviewed qualification actor. It is an auditable
fixture port, not a standalone test package or a general qualification runner.

`source-manifest.json` and `provenance.json` retain the historical 43-file
source-port identity unchanged. Forty files from mainstream commit
`672bd0f226f47a7d036c5c074ce71fbe1af1925e` remain exact beneath `inputs/`.
The three explicitly local controls under `inputs/supplementals/` now carry the
required license header; their entire prior bodies, including EOF bytes, are
unchanged. `current-header-amendment.json` records the old exact texts and hashes,
the added header identity and the three current file hashes. It reconstructs the
historical closure without rewriting its source map or qualification pins.

The current header-amended controls have **not been executed or qualified**.
Earlier results belong to the historical closure. To reproduce it, restore the
three historical text fields in a fresh owned layout and validate all 43 original
manifest hashes. To use the current closure, validate the forty unchanged rows and
the three current replacement hashes instead. Neither choice transfers execution
rights or prior qualification. Original package files, lockfile, configuration and
setup remain source context; they add no workspace, install hook or CI job.

## Assertions and accounting

The complete original suites are:

- `inputs/tests-e2e/src/tests/bugs/compiler.bugs.pm20028.e2e.test.ts`: six tests.
- `inputs/tests-e2e/src/tests/compiler/compiler.types.e2e.test.ts`: seven tests.

Their 13 frontend cases cover two valid aggregate contracts and all eleven
adjacent refusal contracts. Original test bodies, helper semantics, assertions,
fixtures, setup and package selection are unchanged. Listing or compiling the
contracts alone does not establish that the TypeScript assertions passed.

The four separate controls are three local default-v2 width-zero refusals and
a v3 range-end-zero refusal using the retained original Compact input. The
original standalone range `compile.fail.test.ts` and its helper context are
retained, but invoking that input through a supplemental transport does not
execute the original standalone test framework or earn an additional original
credit. The controls' diagnostic contract is a declared diagnostic substring,
exit 255, empty stdout and no generated files, not a whole-stderr exact match.

The sibling `../sized-uint-zero-originals/` contains the separate twelve Scheme
frontend expansion/inference assertions. These are different fixtures and gates;
this port does not rerun them or add coverage credit by retaining source.

## Reproduction boundary

Do not invoke these original configurations, package scripts or helpers directly
from this repository. They assume their original working layout and can write
outputs. No portable repository-owned runner is supplied here. A fresh owned
scratch layout, explicit output paths and a separately reviewed qualification
actor are required even for collection. Copy source byte for byte into that
layout; keep generated code, reports and dependency caches outside this fixture.

A reproduction must bind the matching current 69 compiler source inputs, Chez
Scheme 10.3 and Nanopass/RoughDraft libraries, the matching compiled-library and
retained compiler closure, current standard library and explicit v3 profile.
It must also bind the original Yarn lock, actual selected Vitest 4.1.11 with
Node 24.14.0, complete admitted dependency Code/link inventories, and the declared
native runtime/tool closure. Mere dependency presence is insufficient.

The owner-retained local actor supplies an exact frontend compiler transport and
JSON reporter transport, dedicated working layout, captures and resource guards.
That actor is separate from this source port; its local absolute paths and
retained objects are not portable end-user commands. A future repository runner
must preserve the whole original TS assertion execution, exact thirteen (file, title) pairs in
collection and thirteen passing results, plus source/compiler/capture binding,
process reaping, disk/resource limits and before/after checks. It must not replace
the TS tests with compiler-exit-only checks or adopt historical execution rights.

## Limits

Source retention is not execution qualification. The qualification history lives
in the maintained Ledger 9 plans and independent evidence, rather than being
inferred from this directory. This port grants no SDK, proofs, Rust backend,
physical encoding, generated Rust/TypeScript parity, native Linux or full-suite
coverage. Public EntryPoint and real two-contract gates remain separately held.
It adds no generic package setup, default-suite wiring, CI or generated artifacts.
