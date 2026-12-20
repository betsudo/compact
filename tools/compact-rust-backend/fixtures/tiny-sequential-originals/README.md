# Pinned Tiny sequential originals (Source data)

These files retain the whole pinned `test-center/ts/tiny.ts` (seven asynchronous
cases), `examples/tiny.compact`, and complete Tiny Scheme rendering case from
LFDT-Minokawa/compact at `672bd0f226f47a7d036c5c074ce71fbe1af1925e`.
The `.raw` files are canonical source DATA, not standalone test entry points.
No fixture body, await, assertion, refusal, source line or golden is normalized.
The original TS and Compact license headers are retained. The Scheme excerpt
starts at its original case; its original file header is retained separately.
This naming describes the data contract, not a CI policy exemption (#826).

The seven cases are initial get; clear/set/get; clear/set/set rejection;
clear/get; a large bigint; the returned call-proof trace; and ledger inspection.
The overwrite test must still reject with `runtime.CompactError`. The proof-data
test retains its original `toMatchObject` tree, contract/circuit identity,
encoded input/output and six public transcript operations. It is not replaced
by the fork's older synchronous test or a reduced ledger-only assertion.

There is deliberately no runner, framework copy, helper or CI wiring here.
A later opt-in host must wrap the unchanged TS data with its real globals,
generate an actual module from this exact Compact source, and bind authentic
get/set/clear IR and generated JS/declarations/maps. It must use the reviewed
full-state same-contract sequential lifecycle, preserving the exact contexts
returned and passed by the originals. Never retag a constructor seed or reset
state to reach the next named circuit. Pure public_key/persistentHash code and
the fixed public witness remain real generated dependencies.

That host must use strict actual helper/declaration typing, exact seven-case
collection/run accounting and mandatory awaited genuine IR-check completion;
unknown module/circuit/parameter access must refuse before I/O. It may not read
existing private keys, proving material or stores. This port supplies no IR,
keys, proofs, generated artifacts, runtime grant or execution controller.

The whole Scheme case retains exact d.ts/JS/source-map goldens and its original
stage-javascript call. It is a distinct native rendering assertion, not seven
extra tests. If later current output differs, retain its RED result and report
a separate semantic-only host honestly; do not rewrite or strip the goldens.

`provenance.json` records whole-source hashes, byte offsets and individual case
blocks. Its 7 initializations/13 invocations/12 successful returns/1 expected
refusal are Source-derived planning counts, not measured SDK/checker counters.
Nothing here has been executed or qualified: original execution/global credit
is zero. Current Tiny preservation, earlier byte-cast/event checks, Rust parity,
Linux, proof/funded application and held EntryPoint/_call/two-contract paths are
separate. No held route is released by this fixture port.
