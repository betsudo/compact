# Original List<Names>: released-SDK1 transaction qualification

This fixture retains the pinned upstream original `list_enum.compact` (f4ab,
1,618 bytes, twelve original assertions). Its maintained source baseline is
`f11bf08f4e9de1335616ac9000ae1fd16165546f`. Interoperability targets Compact
0.36.0 and the Ledger **9.1.0.1 SDK matrix**; the actual published Ledger crate
is **midnight-ledger-v9 1.0.1**, not a crate named 9.1.0.1. ZKIR is explicitly
3.2.0; raw IR f148 is 15,460 bytes, SDK optimal/model k10 with 545 rows excluding
custom gates and lookups. The generic proof cap remains eight.

## Isolated transport and source binding

The default header profile remains the exact historical `f11` source. The
explicit `--runtime-source-profile pr831-cohort-v1` sibling accepts only Ledger
`054aaad9a514bc2716fbf19649d4831395608738` and ZK
`33b39fa72b806bb398f499fcd9f761b526c9aae6` headers before the same SDK1 registry
transport. Mixed or unreviewed revisions refuse. This source-only transport
adds no compilation, graph, proof, funded-run or historical-evidence credit.

`list_original_sdk1_transport.py` changes SDK dependency headers only. Runtime
Rust/macros stay byte-exact to the selected source. It neither mutates the
maintained lock nor admits material I/O. Registry pins include transient3.0.1,
proofs0.8.3, storage3.0.0/core1.2.3, ledger1.0.1, static10.0.0 and zswap9.0.1.
Static10 is an artifact namespace, not a proof degree. Mock verification in any root-reachable selected
node or git substitution refuses; legitimate legacy versions may coexist.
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

The capture entry has six activation pins `None`; public keygen has seven,
read-only reconstruction seven, original-intent proving eight and independent
public-intent verification eight. All 36 are unset in the publication fixture.
Each normal entry rejects arguments and an unarmed configuration before material,
private or SDK work. Separate purpose-specific admissions are required for every
activated operation; a previous consumed admission cannot authorize another.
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

GEN/READ `core_sha256` terms retain the historical `6d429d30` reconstruction
profile; first-capture origin uses `d35683e1`. Canonical reference provenance
deliberately keeps those historical pins. The current `capture_core.rs` file is
`4486f769`; full signed source-manifest and normal-ELF hashes bind the actual
executing code. Fresh activation must bind its complete source/ELF cohort.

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

Read-only protected reconstruction, one original-intent proof and independent
verification have since passed in separate admitted local source/ELF epochs.
The proof producer compares the complete ORIGINAL snapshot before drawing its
separate fresh proof seed; it exports only an unsealed public
`Intent<Signature, ProofMarker, Pedersen>`. It never serializes the private
`PedersenRandomness` intent. Reported original/returned fields and transcripts
match completely. The independent Rust reader checks the persisted artifact's
whole hash, canonical decoding and all 468 actual `ContractCall.public_inputs`,
then runs official VK verification: genuine positive, copied field0+1 refusal,
and copied opaque proof-payload byte0 XOR1 refusal. The last can be a transcript
or point-parser error, not an algebraic counterproof. Root observers/reviewers
never read proof/VK/SRS or saved private bodies. Scoped qualifications bd3bd862
and eef0dbde cover those local epochs only; all operation slots are consumed
permanently, with no retry/reset. The public marker is not ledger-ready.

The portable publication profile uses synthetic public test goldens, retaining
all 19 semantic members, 468 fields, 160 skips and original transcripts. It keeps
all eight parser-control assertions and adds a ninth that rejects the synthetic
profile through production parsing. Production reference hashes/provenance
remain fixed. See `PUBLICATION-TEST-PROFILES.md` in the companion directory.
Fresh local qualification of the closed 156-pin profile passes 47 unfiltered
controls, seven transport controls and ten exact CLI refusals across all five
normal binaries. This is separate from the activated proof/verification epochs;
no old result transfers to changed source or to CI.

A separate public-only Dust source gate now uses the official textual
`static/dust/spend.zkir` from Ledger1.0.1 (29,018 bytes, SHA256 `34a9adee`).
Its ZKIR2.0 source is parsed by the explicit `midnight-zkir=2.2.0` alias;
the current transient3 `Zkir::k` version-aware dispatch reports **k13**.
The header's `num_inputs=146` is neither the actual public-input count nor k.
The isolated graph keeps all408 packages/404 registry packages and existing
features, adding only the direct legacy alias edge and public normal binary.
The generic proof cap remains eight and all36 activation pins remain unset.

The new local source epoch passes all53 controls (the prior47 plus six public
refusal controls) and its fixed normal-binary argument refusal. Its compiler
unit ELF exceeded the160MiB test-image cap, so the executed image is explicitly
a derived image: removing4,181 selected local diagnostic symbols reduced
169,789,344 bytes to165,494,112, preserving allocated code/data and program-load
bytes apart from ELF section-table offset metadata. It remains above128MiB,
retaining the existing128/160MiB boundary controls; no live image cap changed.
Independent actual reviews211f0383 and ac7fc7eb accept the public observation
and53-test/argument-refusal results; scoped signed qualification2aa2e29b records
that evidence. This is local Linux aarch64 on Darwin,
not native Linux CI. Numeric k13 does not establish initialized Dust PK degree,
legacy parameter conversion, a Dust proof, funded application or replay.



### Synthetic signed-bootstrap prefix · 8 December 2026

The qualified local run passed all 54 unfiltered controls in 13.98 seconds (194,887,680 bytes sampled RSS). The new public synthetic control exercises genuine SDK registration and reward signatures, rejects both exact wrong-message errors, and compares five phases of ledger roots, time, UTXO counts and Dust balance. A separate signing lane preserves one next-32-byte reconstruction-RNG comparison. Registration retains its balancing exception; reward uses `PureGeneratorPedersen` and default strictness.

Independent source review `6b05411e` and packaging review `31e3d9f1` accept preparation only. Derived executable `62bb593d` is 165,001,376 bytes after removing 9,613 local diagnostic names from compiler image `17b3bd34`; allocated code/data and the 128/160 MiB controls remain intact. The failed v1 compilation is preserved.

Independent actual review `c3421af4` and signed qualification `62a1b45b` accept only this synthetic-prefix and 54-control scope.

This synthetic result does not establish saved-original 19-member/468-input parity or funded original application. The checked legacy-Dust-parameter helper is source-reviewed but uncompiled; actual conversion/key degree, Dust proof/sealing, default-strict application/replay, native Linux CI and held EntryPoint/real two-contract work remain open. PR #820 remains at `d8c311e9`; this slice remains local.
Executed source assertions compare the old/new stage vectors; stdout retains only
the new public vector and success flags. The reviewer did not repeat a dual-vector
comparison. All36 activation pins remain unset; no normal entry is added.



### Checked legacy parameter helper: closed controls · 8 December 2026

The isolated 162-file composite compiled and passed 60 controls: the prior 54, including synthetic signature-prefix checks, plus six parameter framing/header/hash/request refusals. Six normal binaries built and eleven fixed CLI refusals passed. The 408-package/404-registry graph preserves prior package/feature objects, adding only two default-disabled codec aliases. A fresh public textual degree run again reported k13 with all nine authority flags false.

The executed 165,372,376-byte derived test image (`bdf15…`) comes from compiler image `0368…` (173,992,360 bytes); diagnostic-symbol removal preserves loaded code/data and the existing 128/160 MiB controls. Independent actual audit `fbfa3c03` and signed qualification `60792d7e` accept only this closed-control and public normal-surface scope.

Previously qualified public metadata identifies expected native Dust roles, not a freshly initialized PK degree. Positive parameter decode/downsize/conversion, saved-original 19/468 parity, Dust proof/sealing and funded default-strict application/replay remain open. Generic k8 is unchanged. This local Linux aarch64 sandbox on Darwin does not complete native Linux CI or held EntryPoint/real two-contract work. The publication profile retains unset activation pins; no activated proof result transfers to changed source. The broad goal remains incomplete.



### Native Dust degree worker: closed controls · 8 December 2026

The isolated 165-file composite passed 68 controls (60 retained plus eight new) and two normal-entry refusals, with all 42 activation inputs unset. Source guards require direct canonical VK rewriting, bounded nested PK degree and SDK namespace `dust/10/spend`. The 408-package/404-registry graph preserves features, adding three root aliases and one binary; flate2 1.1.11 matches the existing cohort.

V2's failed metadata resolution and a mistyped packaging bound remain retained. Corrected verification reused the same compiler/derived pair without another transformation; the 162,987,584-byte executed image preserves loaded code/data and the 128/160 MiB controls. Independent actual audit `ca64a982` and signed qualification `ec497543` accept only the closed68 and two-refusal scope.

Historical public role metadata establishes no fresh key degree. Positive key decode, parameter conversion, saved-original 19/468 parity, Dust/sealing and funded default-strict application/replay remain open. Local Linux aarch64 on Darwin does not complete native CI or held EntryPoint/real two-contract work; generic k8 is unchanged. This worker remains outside published PR #820. Next are separately signed staging/acquisition and a fresh native-degree admission, with metadata-only observers. The broad goal remains incomplete.

Next: Dust proof and sealing, funded default-strict original application and
exact replay refusal, remaining original suites and full SDK/TypeScript parity,
and the native Linux integration gate. Generated public EntryPoint invocation
and real secure two-contract joint finalization stay held. No F22/c9/D30e
context, material/proof or consumed-admission reuse. Preserve all earlier
evidence, Ledger8/Forge archives and stores. The broad migration remains
incomplete; this README grants no runtime authority.


### Fixed-URL staging worker: closed qualification boundary · 8 December 2026

The isolated 168-file staging composite compiled with all 48 activation inputs unset. It preserves 68 controls and adds seven pure policy/refusal controls, for 75 expected. The 408-package/404-registry graph preserves prior package/feature objects, adding two direct HTTP/runtime dependencies and one binary. Unit and normal-binary compilation succeeded. The diagnostic-symbol-only derived test image preserves allocated/load bytes and inherited image limits; its pre-runtime packaging audit is separate from execution.

All 75 unfiltered controls and both new normal-CLI refusals passed independent actual audit `6b7a7e98` and F885-signed qualification `1d3c4634`; this qualifies only the closed scope.

The future actor allows only three fixed HTTPS assets, authenticated one-use consumption and fresh native outputs. TLS transport entropy is explicit; application RNG, SRS/private-role access, SDK decoding, proof and funding remain forbidden. Actual TLS trust/provider behavior and direct-network availability are unmeasured; source acceptance grants no execution authority. No assets have been acquired or native PK degree measured by this slice.

Earlier genuine original-List proof and independent VK-verification epochs remain separate. Parameter conversion, saved-original parity, Dust/sealing, funded default-strict application/replay, native Linux CI and held EntryPoint/real two-contract work remain open. Linux aarch64 on Darwin does not complete native CI; the broad goal remains incomplete.


### Fixed-URL staging: one consumed HTTP failure · 8 December 2026

The active 168-file source and normal `6f488` executable passed compile-only audit `758527`; controller review `b878` and final binding `8fbd` accepted preparation for one bounded acquisition. Fresh guest ToolQ verification then passed. The single `d4bc` attempt exited 1 after 0.938074876 seconds, with sampled peak RSS 16,973,824 bytes, empty stdout and the exact 34-byte `REFUSED: DUST_MATERIAL_STAGE_HTTP` stderr. No signals were reported and the worker group was reaped. A separate Root observation explicitly recorded guest controller PID 237 absent; host exit alone was not used.

Failure audit `8323a7be` retains the exact source/control/log joins. Execution through the admitted source places both permanent consumption claims before the HTTP refusal; no independent marker/output-body or complete-fileset audit was performed. Both operation and slot stay consumed: no retry, reset or partial cleanup. Preserve all partials and receipts. The failing stage, request count and downloaded bytes remain unknown. Root's read-only policy log records one allowed transparent connection to srs.midnight.network:443; this does not establish HTTP success. Signed record `000f70f6` records failure only.

This failed attempt qualifies no acquired assets, native PK degree, parameter conversion, proof or funding. Existing closed controls and earlier proof epochs remain separate; funded strict application/replay, native Linux CI and held routes remain open.


### One consumed HEAD diagnostic: metadata only · 8 December 2026

The separate `90437` Go / `f0ad` ToolQ diagnostic is consumed permanently. Both fresh guest GPG checks passed. Curl exited 0 after 0.411597125 seconds and reported HTTP 200, SSL verification result 0, no redirects and zero downloaded-body bytes; supervisor records report no signals and a reaped group. Source-bound actual audit `0f914` and F885-signed metadata-only record `2b4ddcfb` preserve this narrow observation.

The independent reviewer did not reopen or replay raw curl logs, CA, native or marker bodies. Root's allowlisted header projection reports only length 2,175,878 and absent encoding/range/location/cookie flags; this establishes neither GET success nor the earlier Rust cause. Later PID 237/start65 differs from controller PID 237/start71: PID absence and historical namespace continuity were not established.

Both acquisition and diagnostic claims remain consumed, with no retry. Preserve all receipts and partials. The prior Rust GET cause remains UNKNOWN while source investigation continues. Assets, degree, parameters, proof/funding, native Linux CI and held routes receive no new credit; the broad goal remains incomplete.


### Same-Rust-stack HEAD: one consumed 403 refusal · 8 December 2026

Five focused closed controls passed; the earlier 75 were filtered, preserved and not rerun. The separately admitted active 171-file Rust HEAD initialized its runtime/client and reached headers, then refused HTTP 403 under `STATUS_NOT200`: exit 1 after 1.114385917 seconds, no response-body API calls, no signals and a recorded reaped group. Both fresh guest GPG checks passed. Go `ac417` / ToolQ `4ebb` are permanently consumed, with no retry.

Actual audit `7f49` and F885-signed refusal record `adb6fea7` preserve this typed refusal only. Physical ELF/CA/native/claim bodies were not independently reopened. Controller PID 237/start68 is a recorded identity, not proof of absence or historical namespace continuity. The earlier Rust GET cause remains UNKNOWN; HEAD is not GET/body equivalence.

Pinned SDK source explicitly configures `Midnight Data Provider` as User-Agent; the earlier acquisition client omitted it. Source plan `d9fdf208` proposes that setting under a fresh acquisition purpose/source/ELF/namespaces/admission, without causal or success claims or old-grant reuse. This diagnostic adds no asset, degree, parameter, proof or funding credit; funded strict replay, native Linux CI and held routes remain open. The broad goal is incomplete.


### SDK User-Agent successor: closed controls only · 8 December 2026

The SDK's explicit `Midnight Data Provider` User-Agent is ported into the closed acquisition successor. Its v2 Go schema, new purpose/prefix and required User-Agent reject legacy grants; all 48 pins remain unset. Offline normal/test compilation preserved the exact 408/404 graph/features. Eight focused controls passed (`d0e491`), with 68 filtered, not rerun; original seven staging assertions retain v2-valid fixtures plus one new refusal. Python checks passed 7 groups and 26 negatives. Root-signed record `79a178c3` covers closed scope only. No live UA request/availability, material/degree/parameters/proof/funded-replay/native-CI/held credit or prior-cause claim follows. This local contribution awaits grouped PR #820 review; lifecycle approval remains separate.


### SDK User-Agent: one completed staging attempt · 8 December 2026

Go `1522` and ToolQ `f75f` are consumed forever. Rust exited 0 in 2.132550209 seconds after three HTTPS requests, measuring each exact hash/length and fresh-output readback. Audit `2174b902` independently replayed the public DTO only; it did not probe physical roles or the complete fileset. Root-signed scope `1c76d7c3` qualifies staging only.

PR #820’s reviewed `c0202df` code supplies no automatic execution-epoch transfer or old-cause inference. Key decoding, actual k, PK/VK cryptographic correspondence, parameters, proof, funding, native Linux CI and held routes receive no staging credit. The existing native-degree actor needs no patch per plan `b19a5428`; it needs fresh separate admission. Preserve receipts, claims and partials; no retry.


### Native Dust degree observation

A newly admitted Rust run initialized the staged SDK10 Dust PK at k13, matching the public textual degree. Its validated 35-field report records checked legacy canonical codecs and complete public-relation equality. It exited 0 in 4.062 seconds (sampled RSS 121,552,896 bytes), an observation rather than a benchmark. Independent actual review passed; qualification `5dcb4578` covers only this codec and degree observation. No SRS, parameters, cryptographic PK/VK correspondence, ceremony, proof or funding are qualified. The admission remains consumed; further work requires separate authority. This local ARM sandbox observation supplies no native Linux CI or held-route credit.


### Closed checked-parameter entry

The new Dust parameter entry requires checked canonical fixed-family 14-to-13 derivation and whole-return equality through the official legacy adapter. All 85 controls passed unfiltered in one bounded run: the prior 76 plus nine new controls. All nine normal binaries compiled, and the new entry returned its exact unarmed and extra-argument refusals. The 408-package graph, including 404 registry packages and their features, is unchanged; one binary was added without dependencies. All 54 activation pins remain None. This qualifies closed behavior only: actual SRS conversion remains unexecuted, with no parameter-for-proof, proof, funding or new execution authority. The next step requires a separately admitted actual conversion.


### Actual checked legacy conversion

Root observed one admitted conversion from fixed SRS14 to checked current13 and canonical legacy13. The official V1Params return matched all 1,573,252 bytes (digest d3324910); exit 0 took 9.377 seconds. This active execution epoch is separate from publication source retaining 54 None pins. Claims remain consumed forever, without retry. It admits no proving parameters, private work, proof, PK/VK correspondence, ceremony, funding, replay, native CI or held routes. Next are genuine-signature reconstruction and exact saved original19/468 parity, followed by separately admitted Dust proof, sealing and default-strict application/replay.


### Closed genuine-signature saved-original parity entry

The new unarmed entry preserves the original funding/RNG sequence while checking genuine registration and reward signatures through a separate signing lane. Its public report includes the actual original CALL parent, distinct from the auxiliary parent, for independent comparison. All 93 controls passed unfiltered (85 retained plus eight new); ten normal binaries compiled and the new entry passed both exact CLI refusals. All 62 activation pins remain None. This qualifies closed behavior only. Actual saved-private 19/468 parity, fresh signing entropy, proof attachment, Dust proof/sealing, funded strict application/replay, native Linux and held routes remain unqualified.


### Qualified genuine saved-original parity

One separately admitted active2 SDK run passed in 4.765 seconds (sampled RSS 138,084,352 bytes; empty stderr, no recorded errors, signals, clipping or leftover owned group). Independent actual audit `1ae531b3` replayed the strict 61-field public report, all 19 semantic members, 468 canonical public fields, 160 skips and the actual original CALL parent, distinct from auxiliary Dust; 652 public mutation checks refused. Five public bootstrap stages, the next-32 RNG observation, genuine registration/reward signatures and wrong-message refusals passed. Signed Root qualification `9707be0b` covers this parity only. Source `5d596214`, normal `b2473132`, Go `87dca27f` and ToolQ `d31a78fd` bind this execution epoch separately from the closed publication profile with 62 unset activation inputs.

Fresh `no-manu` signing preserved both strict signature-status parsers. The earlier pre-private `0304` failure (`3ee4`) remains archived without retry; the new parity admissions are permanently consumed and cannot be reused. Closed93/two CLI refusals/ten compiled binaries and the earlier checked legacy conversion remain separate evidence. No normalized SDK instance, whole-transaction equality, proof permit/generation/attachment, Dust proof, sealing, funded application, replay, chain attestation, native Linux or held-route credit follows. The next gate reuses and independently verifies the retained contract proof against this candidate's actual normalized statement; contract re-proving stays forbidden. Dust proof/sealing and funded DEFAULT-STRICT application with committed-poststate replay refusal follow. Full original-suite coverage, SDK/TypeScript parity and native Linux remain open; generated EntryPoint and real secure two-contract joint finalization stay held. Local Linux aarch64 on Darwin is not native Linux CI or a benchmark.

Independent actual audit: `genuine-saved-original-parity-active2-actual-independent-review-20261208-v1/review.json` — `1ae531b3b82579ca7c640f4ab338614bce12de881221f8eb1efbe91f9a0fadc5`.
Root qualification: `genuine-saved-original-parity-active2-qualification-20261208-v1/qualification-one-genuine-signed-saved-original-parity-only-v1.json` — `9707be0bdf97d009eca9d07629329eba5bdd8b593a25b4c30a2a909ec73c9e2f`.

### Closed genuine-bound proof-reuse gate — 2026-12-08

Closed Source181 (`0c4f051c`) keeps all 71 activation inputs unset. All 101 closed controls passed unfiltered (93 retained plus eight new), and the new normal entry passed both exact unarmed and extra-argument refusals. All eleven normal binaries compiled; only the new entry's refusal paths were runtime-qualified in this gate. The fixed 128/160 MiB policies remain unchanged. The derived 165,575,424-byte test image (`7c8c962a`) is distinct from raw Cargo's 178,603,728-byte image: independent ordinary-code byte checks confirm that removing 18,551 exact local diagnostic names preserves allocated/load bytes and other normalized symbols, apart from the ELF section-table offset. The earlier floor-stop attempt stays preserved.

The new purpose-specific route prepares SDK normalization and retained-original-proof attachment followed by three official VK calls: positive, one combined field0+field1 mutation and one payload mutation. Combined refusal does not establish independent field0-only/field1-only refusal; errors may occur in parsing or transcript processing. This SDK/private route remains **UNRUN**: no new contract proof, proof RNG, proof permit or application credit follows from the closed gate. Genuine-signature saved-original parity remains separately qualified by `9707be0b`; prior admissions and proof epochs do not transfer.

Next: a fresh exact admission for actual SDK-normalized retained-proof reuse, then Dust proof/sealing, funded DEFAULT-STRICT original application and exact committed-poststate replay refusal. Full suite/Rust–TypeScript/native Linux integration and held EntryPoint/two-contract gates remain open.

Actual closed audit: `genuine-proofreuse101-v2-closed-runtime-actual-independent-review-20261208-v1/review.json` — `d0f9d29cfed7db99508e698919d25f0d5a7158a1fdf36c3db20330669033d8ad`. Root closed qualification: `genuine-bound-proof-reuse-closed101-qualification-20261208-v1/qualification-closed101-normal2-compile11-only-v1.json` — `2363e03834d3f048631b16ea7f3e0e8cc10600e56d1b7b9b6fe5e97cac6be4d5`.

### Actual normalized retained-proof reuse — 2026-12-08

One separately admitted local epoch now qualifies SDK normalization and retained-original-proof attachment/VK verification on the fresh genuine candidate. The published `1cb6063` profile remains closed with 71 None and closed101 qualification `2363e038`; actual Source `891c88a9`, normal `56714080`, Go `34f87434` and ToolQ `757c53f7` bind a separate epoch. All 19 original members, 468 returned fields, 160 skips, full normalized transcripts and actual CALL parent matched; proof payload and callback first-two-field equality passed. Original-field/transcript equality was observed TRUE. Three official VK calls cover positive verification, ONE combined field0+field1 refusal and ONE payload refusal, without independent per-field or algebraic counterproof claims. All 685 public mutations refused: 668 report plus 17 Go-scope cases. The actor exited 0 in 5.889424211 s with sampled group RSS 137,396,224 B, empty stderr, no errors/signals/clipping and a reaped group. No contract re-proving or proof RNG occurred. Both new admissions remain consumed forever, without retry.

This qualifies the selected original normalized instance/proof reuse/VK only. The process-local continuation was dropped. A future fresh worker must rebuild/full-match/reuse again, then qualify auxiliary Dust proof, assembly, official sealing, funded DEFAULT-STRICT application and exact committed-poststate replay. Source plan `c50bfcad` / independent review `ee067d7d` found no pinned SDK API blocker for checked13 proving plus explicitly admitted current+legacy SDK-embedded14 verification lineage; this is source investigation, not implementation, grant or proof qualification. Ledger-ready/full transaction, Dust/seal/app/funding/replay, native Linux/full Rust–TypeScript and held EntryPoint/two-contract gates remain open.

Actual qualification: `genuine-bound-proof-reuse-actual-qualification-20261208-v1/qualification-one-actual-normalized-retained-proof-reuse-v1.json` — `f86599d5bbc27b7c667bb4a4fd55a805705cc23f87809e99b1b2165a6ca5c659`. Independent actual audit: `65e078aabc110f7598ab139f0927fe7733ac018e9e2d84cdac7e4a2f20be0e7b`. Keep these documentation successors local for the next coherent code batch.

### Closed funded continuation: compilation and CLI refusals — 2026-12-09

Source187 (`599784cd`, code `c2bf9d6c`) implements a distinct signed, image-bound, permanent one-use funded route; all 81 activation inputs stay unset. The reviewed source rebuilds/full-matches/reuses the original proof, proves only AUX `0xFEED` with the official legacy provider/checked13, preserves the two-intent network/aggregate binding, and seals officially. It requires DEFAULT-STRICT/Real with all five checks, full `Success` before committing the returned ledger, then the same `VerifiedTransaction` on that committed state with exact `IntentAlreadyExists` and unchanged root. No original re-proving or whole-transaction proving is allowed.

All twelve normal binaries and the library tests compiled. The new normal entry passed both exact unarmed/extra-argument refusals with exit 1, empty stdout and reaped groups. The full 408-package/404-registry graph changes only source transport and one binary. All 108 controls (101 retained byte-exact plus seven new) remain **UNRUN**: reported host Data free space is 45.3 GiB, below the unchanged 50 GiB floor. There is no closed108 runtime qualification.

Independent code-byte audit accepts diagnostic packaging only: raw 185,557,560 B remains unexecuted; derived 166,812,680 B (`b2a0a0b3`) fits the unchanged 160 MiB cap. Removing 38,820 local names/38,849 symbol entries preserves all 15 allocated sections, two load ranges except `e_shoff`, and other normalized symbols. The pre-objcopy capacity-stop evidence remains preserved.

Actual reuse `f86599d5` / audit `65e078aa` remains separate. New Dust/seal/funded application/replay is **UNRUN** pending fresh admission; checked13 conversion grants neither proving nor current+legacy SDK-embedded14 verifier authority. Linux aarch64 on Darwin is not native Linux CI. Full suite/SDK–TypeScript and held EntryPoint/real two-contract gates remain open.

Independent audits: compiler `6d166b72`; actual normal CLI2 `a54d677d`; diagnostic packaging `9528c098`. No unit108, funded SDK, CI or merge credit follows. Group this code/docs batch in existing draft #820.

### Closed funded controls qualified — 2026-12-09

Root qualification `2455a570` and independent actual audit `ce956d00` now qualify all 108 closed controls, unfiltered (101 retained byte-exact plus seven new): exit 0 in 14.013500381 s, sampled RSS 199,770,112 B, empty stderr, no errors/signals/clipping and a reaped group. Source187/`599784cd` remains all 81 inputs unset. The executed derived image `b2a0a0b3` is distinct from unexecuted raw Cargo code; prior compile12, exact normal CLI2 and diagnostic packaging evidence remain separately bound.

This supersedes only the earlier unit108 disk hold. Root reports restored Data headroom; the reviewed retired-CODE archive plan was not executed and all 50 CODE images remain live. Local host-tool port `22d1d284` is untested/unpublished and excluded from this SDK gate.

No new funded grant or actual Dust proof/seal/funded strict commit/replay is qualified. Earlier actual reuse `f86599d5` stays separate. Fresh funded admission, both embedded14 verifier lineages, native Linux/full SDK–TypeScript coverage and held EntryPoint/real two-contract gates remain required. PR #820's `2bca606c` advisory remains source-only; no CI/merge credit follows.

### One actual funded SDK run qualified — 2026-12-09

Root inventory `03fe8261` records actor exit 0 in 40.076346727 s, sampled RSS 159,825,920 B, empty stderr, no errors/signals/clipping and a reaped group. The 95,509-byte public receipt `6e3953a8` and outcome `487115e8` pass the controller's public consistency/readback checks. Independent actual audit `1b0be714` (257 checks) and signed Root qualification `16cf7158516dd8ac04dc08d6c9211dc95d5bd1f87d3b528d6fe368414c0e47ab` qualify this one source-bound local run. The 762 PURE public negative controls (721 receipt, 24 scope, 17 limits) are data checks, not additional SDK or proof executions.

The fixed public receipt reports fresh retained-original matching/reuse across all 19 members, 468 fields, 160 skips and full transcripts; three VK calls (positive, one combined first-two-field refusal, one payload refusal); one new native Dust proof; official sealing; DEFAULT-STRICT/Real with all five checks; full `Success` committed before replaying the same `VerifiedTransaction`, refused as `IntentAlreadyExists` with unchanged committed root. No original re-proving or whole-transaction proving is reported. JSON consistency and booleans alone do not independently establish cryptographic execution or verified-object identity; qualification also binds actual admitted execution to Source `e8643035`, normal `dd725b94` and the exact admissions. The actor/public outcome intentionally retain `qualified: false`; Root qualification applies to the bound execution chain. There is no independent post-process proof-payload replay.

This is one contract plus native Dust AUX `0xFEED`; the real secure two-contract and public EntryPoint routes remain held. Darwin-hosted Linux ARM is not native Linux CI, and no chain attestation is claimed. Go `82cd0e8f` / corrected ToolQ `478c7db5` are consumed forever, without retry. Preserve the earlier pre-SDK controller-v1 shortened-core failure before GPG/claim/SDK and its logs; corrected controller `28773adf` leaves that history intact. Both current+legacy SDK-embedded14 verifier lineages were admitted for this bounded run; checked13 conversion and prior qualifications grant no future authority. Prior closed108 and actual-reuse qualifications remain distinct. Broad coverage and full Rust/TypeScript parity remain open.

### Closed proof-refusal source and 112 controls — 2026-12-09

Local code `05b80c7e` adds a distinct v2 policy for two fixed, same-length one-bit CALL/Dust proof variants on the original reconstructed candidate. Source requires exact `InvalidProof` / `InvalidDustSpendProof` refusals before positive application, then the same positive `VerifiedTransaction` for committed-state replay. The v2 source increments adapter counters before three default `well_formed` and two `apply` calls; the internal verifier upper bound 5 remains Source-derived. Preserve the first compile's E0603/private `storage::Sp` failure and the one-line public `arena::Sp` correction; core and dependencies are unchanged.

Closed Source187/`f27b9dc0` remains 82 None/0 Some. The derived 166,904,424-byte image `a571d39e` passed all 112 controls unfiltered (108 retained source bodies plus four local controls): exit 0 in 12.731010173 s, sampled RSS 200,065,024 B, empty stderr, no errors/signals/clipping and a reaped group. The raw Cargo unit image remains unexecuted; the 160 MiB cap is unchanged. Normal `2621c820` passed both exact closed CLI refusals with exit 1 and empty stdout. Terminal summaries: unit `3b06e936`, normal `32a3ffd6`. These local controls add zero original-upstream test credits. Independent actual audit `313c1fcf0a084b3d54fadcfa8f68b5dc59587639d111b81d01e04e6b7e002766` accepted this closed gate. Signed Root qualification `cd967c68f8baa76144d6ca35d4e8e0c3e7cbca8a8cdf8372b9b6096f724b6194`, verified on host and guest with direct primary F885, qualifies closed112/normal2 only.

Genuine v2 default-strict CALL/Dust mutation execution is **UNRUN**. No new Go/ToolQ, nonce, native directories or active profile is created by this closed gate; prior funded qualification `16cf7158` / audit `1b0be714` remains separate and its grants stay consumed forever. Next: prepare fresh active Source/normal, review pre-pinned admission/semantic controls and new one-use Go/ToolQ, then admit one bounded SDK attempt. At closed qualification time PR #820 was published at `6b545177`; `05b80c7e` was local. Darwin-hosted Linux aarch64 SBX is not native Linux CI. Full coverage/Rust–TypeScript parity and held EntryPoint/real two-contract routes remain open; no chain attestation or broad-goal completion follows.

### One v2 SDK proof-refusal run qualified — 2026-12-09

The recorded one-use SDK job exited 0 in 20.204300051 s with sampled RSS 160,301,056 B, target usage 0, empty stderr, no errors/signals/clipping and a reaped group. Public receipt `2840e419` is 95,939 B; outcome `dbfac75a` records successful consistency/readback and no failure. Exact epoch: Source `52435965`, normal `0810d902`, Go `124def8d`, ToolQ `4c0d7667`, controller `f0f3d13a`, host `86d38292`. Independent actual audit `50fad91276251754b0d35987e9f9a3cd872c5415f343e317d238f8dd9afdb2c7` and signed Root qualification `9664019f47dd4693d8bfc7af727475dae187c332afe306ec9e83bc75994d4873` qualify this one source-bound local run; host and guest verification used direct primary F885. Actor/outcome qualification flags remain false; Root qualification binds the Source/admission/artifact/execution chain.

The source-bound worker reports exact CALL `InvalidProof` and native Dust `InvalidDustSpendProof` refusals, including matching Dust time/public fields, for two fixed same-length one-bit variants on the same sealed prestate before positive application. Its adapter counters report three default `well_formed` and two `apply` calls; internal verifier upper bound 5 remains Source-derived, not measured. The intact positive transaction passed all five DEFAULT-STRICT/Real checks, full `Success` was committed, and the same positive `VerifiedTransaction` replay was refused as exact `IntentAlreadyExists` with committed root unchanged (`b44e176b`).

The report retains all 19 original members, 468 fields, 160 skips, full transcripts and actual CALL parent, preserving the retained proof. Three separate reuse VK calls cover positive verification, one combined first-two-field refusal and one payload refusal; no independent per-field or algebraic counterproof claim follows. One fresh native Dust proof, zero original proofs and no whole-transaction proving are reported. Three source OsRng requests of 32 B each are not a kernel-call measurement. Go/ToolQ are consumed forever, without retry; prior funded epoch `16cf7158` remains separate. Preserve the precompile operation-prefix finding `62c40446` and one-label correction `7e3b1c04`, which widened no Rust policy.

Root cleanup `707d` removed only owned cache, retaining Source, code, 113 dependency rows, proof/PK/VK/SRS/store/claim evidence, Ledger 8 and Forge; this completed epoch needs no further build. Public JSON alone cannot prove hidden proof/sealed-transaction/error bodies or object identity, and no independent post-process proof-payload replay is claimed. This is one contract plus native Dust AUX, not the held real secure two-contract route. Darwin-hosted Linux aarch64 SBX is not native Linux CI. Chain attestation, full pinned coverage/Rust–TypeScript parity and held EntryPoint/two-contract gates remain open; the broad goal is incomplete. With this epoch qualified, continue those remaining gates in bounded slices.

### Original host incomplete-installation repair — 2026-12-09

An existing installation containing only its downloaded ZIP now reinstalls instead of taking the already-installed shortcut. The default-link helper also refuses a missing compiler before changing the link. Source `01c39fd7` preserves the pinned upstream original function, both output comparisons, four filesystem assertions and exact retry golden; the isolated 0.36 fixture leaves shared 0.31 behavior unchanged.

Darwin arm64 qualification passed the original case exactly (1 passed), its complete harness (2 passed), and retained update/archive-fixture regressions (11 and 4 passed). This adds one unique upstream original; repeated executions and inherited transport controls add no new original credit. Expected harness debug stderr is retained; the original child CLI assertions still require empty stderr and exit 0. Independent actual audit `13f5d8a935d9334fb0205c1e3eebf8a51695eb84d1bc95cf41b6ae8f1099a160` verifies source, matching CLI/harness depfiles, four retained binaries and runtime records. Signed Root qualification: `112d816688068f9ecd20e8d63e977242e28025e091a61276195028f5142bcccb`.

The official 0.36 Darwin arm64 archive was byte-verified separately from historical 0.31 fixtures. Other-platform 0.36 catalogue rows remain metadata. The idle owned Cargo target was removed after retaining code and receipts. Corrupt-archive recovery is the next original host case. Native Linux, other platforms, full host-suite coverage, full Rust/TypeScript parity and the broad Ledger 9 milestone remain incomplete; held EntryPoint and real two-contract gates are unchanged.

### Original installer repair coverage — 2026-12-09

Source `17171c3f` preserves the pinned extractor, 16 original unit fixtures/refusals, original integration body and exact goldens. It stages extraction, publishes the compiler last and refetches only a typed corrupt archive, once. Prior incomplete-installation repair and its one-download control remain intact.

Recorded Darwin arm64 runs passed: original ZIP prefix 16/12 filtered; full library 28/0 filtered (12 retained); corrupt original 1 exact and isolated harness 2 unfiltered; prior incomplete original 1 exact and harness 2 unfiltered; retained update/fixture targets 11/4 unfiltered. New unique upstream credit is 17 here and 18 across both slices; repeated runs and shared controls add no credit. Expected harness debug stderr is retained; original child stderr/default-exit assertions are unchanged.

Official 0.36 bytes and historical 0.31 fixtures stay separate. Root retained six code artifacts with Cargo/depfile bindings and removed only the idle owned target. Actual audit `ca21851a8ece1e1be3a6a170ddcca08239e73040bbe3043f81be1776815ec1e5` and Root qualification `d763628341e10b3e898a5c2607d913518f9448d7a86307cc4e85882db1aeb1b1` record this scoped result. Native Linux, other platforms, full host coverage, broad Ledger9 parity and held EntryPoint/real two-contract gates remain open.
