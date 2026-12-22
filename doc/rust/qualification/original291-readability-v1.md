# Original291 authority: readability-v1

This revision admits the reviewed PR #828 registration changes after adopting
qualified delivery `34816fa827775834c22689633af39b662de10e49` into readability
head `56a37f9dee0c4a605dab06bbb55e0ec1398262b0`.

The canonical JSON projection removes only `current_source` and
`current_source_sha256` from each row, sorts object keys and uses compact JSON
separators. The strict current digest is
`58358d42081dcbd96bc52eda0c0c344a85cf3aa7564b149cdffb9e19102b5991`.
The prior delivery-v1 digest,
`507b073a484c357fcd64c528eff22f6c047a3f377915be14b3cc0d6a421d1b7e`,
identifies historical evidence only. Readers accept one current revision; there
is no old-digest fallback, inferred authority or rewritten receipt.

The independently reviewed delta changes 21 rows and 39 fields: 13 library and
generated-library pairs move to the manifest's `current_generated.rs`; 13
consumer fingerprints name 12 changed files. Six ADT original harnesses and
five build scripts retain exact generated-Rust assertions with readability
successor digests. The shared Merkle build script uses source-aware module
placement and a byte-literal control. These are reviewed consumer changes,
not unchanged proof evidence. The two qualified export-library pins survive.

All 291 original identities, source hashes, roles, flags, qualifications,
retained IR and 75 paired current identities remain unchanged. Independent
review checked all 739 explicit current hashes and each historical target
against its own commit. The finite old/new field receipt has SHA-256
`aefd688d1b1ec3151692797b6fce98140d34770d62117cdbc86f8dc8d0bc4b81`;
it is retained with the local PR #828 integration evidence.

This authority revision grants no compiler-output, SDK, proof, replay or native
qualification. Those checks must run against the integrated candidate, retaining
all original assertions and refusals. Historical receipts and their exact
verifier sources remain intact.
