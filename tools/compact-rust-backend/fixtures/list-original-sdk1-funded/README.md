# Original List<Names>: released-SDK1 transaction qualification

This fixture retains the pinned upstream original `list_enum.compact` (f4ab,
1,618 bytes, twelve original assertions). Its maintained source baseline is
`f11bf08f4e9de1335616ac9000ae1fd16165546f`. Interoperability targets Compact
0.36.0 and the Ledger **9.1.0.1 SDK matrix**; the actual published Ledger crate
is **midnight-ledger-v9 1.0.1**, not a crate named 9.1.0.1. ZKIR is explicitly
3.2.0; raw IR f148 is 15,460 bytes, SDK optimal/model k10 with 545 rows excluding
custom gates and lookups. The generic proof cap remains eight.

## Isolated transport and source binding

`list_original_sdk1_transport.py` changes SDK dependency headers only. Runtime
Rust/macros stay byte-exact to the selected source. It neither mutates the
maintained lock nor admits material I/O. Registry pins include transient3.0.1,
proofs0.8.3, storage3.0.0/core1.2.3, ledger1.0.1, static10.0.0 and zswap9.0.1.
Static10 is an artifact namespace, not a proof degree. Current-role mock
verification or git substitution refuses; legitimate legacy versions may coexist.
The qualified isolated graph has 408 packages, including 404 registry packages.

Copy `Cargo.toml.in` to the isolated `api/Cargo.toml`, the fixture entry
`runtime-rs/tests/fixtures/ledger9-list-original-sdk1-funded.rs` to `api/api.rs`,
and **all** files in its `ledger9-list-original-sdk1-funded/` companion directory
to the same relative sibling directory. Transport the exact runtime and macros
siblings. Stage `generated-Cargo.toml.in` and `generated-lib.rs.in` as
`../original-list/{Cargo.toml,lib.rs}` and supply only the freshly authenticated
generated Rust for this original fixture as `contract.rs`. Keep the generated
crate's `ledger-transaction` feature enabled. Archived renders/build hooks are
not substitutes. Bind the actual graph, source, generated Rust, raw IR and ELF;
never transfer a previous cohort's success to changed source.

## Separate public entries and protected boundary

The capture entry has six activation pins `None`; the separate public-keygen
entry has seven. Both refuse before material/private work when unarmed.
Public keygen requires a distinct signed one-use admission: exact official k10
SRS size/hash/header precede checked point decoding, EOF, degree and canonical
roundtrip checks. Genuine SDK keygen retains the same IR/PK/VK and writes tagged
material to a fresh exclusive native namespace. Its consumed journal and partial
outputs are permanent; no retry or overwrite. Expected-hash/family provenance
is not a new ceremony-trust claim or proof admission.

Capture source requires real primary-signature authentication and ELF binding,
then consumes its permanent operation slot **before entropy**. It creates fresh
raw seed32 and canonical opening32 roles with at most two explicit OS-RNG API
draws (32 and 64 bytes), exact32+EOF readback, fixed errors and a closed tracing
boundary. These are source-enforced responsibilities of the admitted Rust
worker, not independent reviewer inspection of secret bodies. No seed/opening
file-body hash, log or public copy is emitted. Reviewers never inspect actual
private/material paths; Root metadata-only checks are scoped separately.

The concrete official SDK resolver has no environment/network/cache fallback.
The original generated recording/prepare route retains the twelve assertions;
genuine SDK private check and normalization forward the SDK-owned public
binding. Capture always returns a fixed error from proving before any contract
or Dust proof. PK/VK initialization and exact initialized-PK roundtrip reject
lazy inner-key codec gaps before entropy. Public generated EntryPoint invocation
and real secure two-contract joint finalization remain held.

Fee setup explicitly relaxes registration balancing/signature checks, and the
reward bootstrap uses `SignatureKind<()>`, whose verifier always returns true.
Neither is genuine reward-signature/mainnet authentication, evidence that the
original transaction paid a fee, or default-strict original-application credit.

## Qualification cohorts and remaining work

Combined source qualification binds 138 source/lock pins: 21 closed controls
and four exact CLI refusals passed independent review (4b86). Single-job builds
succeeded after the preserved two-job memory-cap failure. This does not execute
activated keygen/capture or transfer either actual run to the combined source.

Separately, actual public keygen used normal ELF 246d, exited0 in 2.591127251s
with sampled RSS63,324,160 bytes, and wrote PK892,118/VK1,353/binaryIR4,614 bytes.
Independent actual review76782 and qualification431b accept genuine SDK keygen
with admitted-worker hashes and Root metadata joins, not independent material
body/full-fileset inspection. Its one-use operation is consumed forever.

Root reports capture under normal ELF e49: 4.31709846s, sampled RSS123,731,968
bytes, new private frames and namespace/process receipts. Operation counts
[160,0,160] mean active impacts/guaranteed/fallible, not skip or read counts.
SDK public-field count468 and first-two binding/commitment equality are not a
retained full468 vector or independent full-vector comparison. Source recording
supports reaching twelve assertions, not a new VM rerun, whole-transaction
equivalence or paid-fee credit. Independent actual review9314584f accepts
generation/genuine check/unsigned public binding provenance; Root qualification
c6ac records only that scope. The result remains `qualified=false`, `context_authenticated=false`,
`proof_generated=false` and `funded_original_application=false`. No actual
success transfers across these distinct source/ELF cohorts. Local timings are
observations, not benchmarks; Linux aarch64 on Darwin is not native Linux CI.

Next: separately admitted read-only protected reconstruction and an opaque
holder, comparing the complete ORIGINAL public candidate with a future
proof-bearing normalized `ContractCall.public_inputs`. This callback boundary
has no public normalized full-vector getter; the first capture proves no such
equivalence. Fresh contract/Dust proofs, independent VK verification,
default-strict funded application and exact replay refusal remain necessary. No F22/c9/D30e context, key/proof or consumed-admission reuse. Preserve
all previous evidence, Ledger8/Forge archives and stores. The broad migration
and native Linux gate remain incomplete; this README grants no runtime authority.
