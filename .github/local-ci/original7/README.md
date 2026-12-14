# Local Original7 qualification

Run the unchanged three owned-calls and four owned-values tests from an audited
current75 capture. This command does not compile Compact, format Rust, issue an
epoch, arm a reader, or create a workflow. It requires a clean consumer checkout,
existing tools image and complete offline Cargo source cache.

```sh
python3 -B .github/scripts/local_original7_qualification.py run \
  --manifest /absolute/inputs.json --manifest-sha256 REVIEWED_SHA256 \
  --expect-source-head EXACT_CONSUMER_GIT_HEAD \
  --cargo-cache-root /absolute/cargo-home --evidence /absolute/fresh-receipt
```

The `local-original7-inputs/v1` manifest contains exactly `schema`, `mode`,
`capture`, `formatted`, and `tools`. Mode is `docker-arm64` or `docker-amd64`.
Every file pin is `{path, bytes, sha256}`; paths may be absolute or relative to the
manifest. Capture has `data` and `receiptZIP`; formatted has `data` and `rust`
with `owned_calls`/`owned_values` pins; tools has `readiness` and `inventory`.
The supplied independent Data must bind those exact bodies. Capture producer
Git/run/Scheme remain separate from the newly captured consumer Git and tools.
Native-host execution is not implemented and refuses before resources.

`profile-v1.json` fixes the original tests, Source69, cache layout, Cargo arguments
and budgets. Cache paths are mounted read-only at `/cache`; only a private Cargo
home may unpack checksum-verified Root-lock archives. No network or automatic
pull/build occurs. The pinned ARM64 Dockerfile is a manual recipe, not a claim that
an existing image was built from this checkout. A rebuilt or AMD64 tools image
needs its own actual readiness/role/dependency inventory. The launcher checks its
platform and the worker derives the toolchain path from that validated inventory.

The run enforces 34.5 GiB startup/30 GiB live, 2 CPUs/3 GiB, a 2.75 GiB target,
512 MiB outputs/host receipts, 128 MiB private cache, and 900/1200 second worker/host
bounds. Results remain unqualified. Source, lock, tool, artifact and raw dependency
custody is retained; the exact owned container stops for independent Data review.
After accepted Data retains any unique generated target source, close it with:

```sh
python3 -B .github/scripts/local_original7_qualification.py cleanup \
  --evidence /absolute/receipt --accepted-data /absolute/review.json \
  --accepted-data-sha256 ACCEPTED_DATA_SHA256
```

Cleanup verifies this run's CID/owner/image/source/plan/result pins, records a
bounded pre-deletion FD/maps census, closes a copy of the private resource ledger,
and removes only that container without volumes. Original evidence/ledger,
read-only cache and tools image remain. Failed runs require the explicit failed
custody Data schema; no automatic retry or cleanup of another owner's resources.
