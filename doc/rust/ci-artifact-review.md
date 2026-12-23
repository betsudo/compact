# Compact CI artifact review

Use a small review index before moving a large custody archive. The index keeps
the original artifact's identity and explicitly selected JSON receipts together;
the archive remains the authority for its retained bodies. Neither an index nor a
successful download grants compiler, SDK, proof or transaction qualification.

The tools use Python's standard library. GitHub downloads also use the existing
authenticated `gh` CLI. Supported execution here is Linux and macOS; the downloader
uses POSIX process groups for its hard deadline.

## Produce a review manifest

Save the artifact's GitHub API metadata and supply a context file with these exact
fields. Use full immutable Git IDs and integer service IDs:

```json
{
  "repository": "OWNER/REPO",
  "source_commit": "FULL_PR_HEAD_SHA",
  "execution_commit": "FULL_ACTUAL_CHECKOUT_SHA",
  "tree": "FULL_CHECKOUT_TREE_SHA",
  "run_id": 123,
  "run_attempt": 1,
  "job_id": 456,
  "artifact_id": 789
}
```

The service's run/head/artifact identities must match. Execution commit, tree,
attempt and job are explicit caller context, to be joined to the original job's
checkout log and receipts; the artifact API alone does not prove those fields.
Do not substitute a PR head for its actual synthetic merge checkout.

```sh
gh api repos/OWNER/REPO/actions/artifacts/789 > artifact-metadata.json
python3 -B .github/scripts/review_artifacts.py describe \
  --context context.json --metadata artifact-metadata.json \
  --review-json owner-result=owner-result.json --output descriptor.json

python3 -B .github/scripts/review_artifacts.py create \
  --manifest descriptor.json --archive custody.zip \
  --review-json commands=commands.json \
  --output review-manifest.json

python3 -B .github/scripts/review_artifacts.py verify \
  --manifest review-manifest.json --archive custody.zip
```

`describe` records service metadata and selected local receipts, with
`body_verified:false`. A producer can emit this small index immediately after
uploading its existing artifact, without downloading the bulk ZIP again. Its
receipt bodies are explicit producer assertions, not verified ZIP contents.
`create` preserves those receipt bodies, appends any additional unique receipts,
and reads the
whole archive, checks its original byte length and SHA-256, then streams every
ZIP member through its CRC check without extracting files. It records the outer
ZIP namespace and embeds the exact UTF-8 bytes of selected JSON receipts, including
their lengths and hashes. It does not expand a nested custody tarball or reproduce
the owner tests. A receiver runs `verify` rather than trusting the producer's
`body_verified` flag.

Select bounded result, command and provenance receipts deliberately; do not include
credentials, signed URLs, private proof frames or secret keys. Receipt selection
is explicit, with no directory sweep. Preserve the full owner's stdout/stderr,
negative controls and body custody separately. Upload the compact manifest as a
separate small review artifact alongside the unchanged whole archive when adopting
this command in an owning pipeline. Existing workflow/admission contracts are not
changed by these standalone tools.

Default hard caps are 4 MiB for the manifest, 256 KiB per selected JSON receipt,
2 MiB total selected receipts, 2 GiB compressed archive, 8 GiB expanded ZIP bodies
and 50,000 ZIP members. Oversize inputs refuse; they are not truncated or silently
omitted. Output creation is exclusive. These are transport/index bounds, not an
increase to an original owner's smaller limits.

## Download with a finite budget

```sh
python3 -B .github/scripts/download_review_artifact.py \
  --manifest descriptor.json --cache /absolute/owned-download-cache \
  --output /absolute/evidence/custody.zip --receipt /absolute/evidence/download.json \
  --seconds 600 --request-seconds 20 --attempts 2 --chunk-bytes 1048576
```

One invocation has a finite work budget and bounded per-range attempts. The parent
supervises a separate process group and terminates/reaps it on timeout. Before a
network request, fresh service metadata binds artifact ID, source/run, size and digest. Only
allowlisted HTTPS storage redirects are accepted; authentication is not forwarded
to storage and credentials/signed URLs are not written to receipts.

The cache binds the exact descriptor and range geometry. Complete ranges are
rehashed before reuse. Failed partial bodies remain evidence and are never
credited as completed ranges. Explicitly resume a closed matching cache with the
same descriptor and geometry, a new receipt filename, and an absent final output.
A complete cached download can be checked offline against its pinned descriptor;
this does not claim a fresh service observation. No automatic retry-until-green
loop is provided. For a slow link,
choose a smaller supported chunk size before starting a new cache. The immutable
geometry of an existing cache cannot be changed silently.

The final output is published only after the original whole length/SHA and ZIP
integrity checks pass. A transport receipt describes bytes and process closure,
not the truth of test-result JSON or proof eligibility. Retain failed attempts and
their partial files independently of later success. Register exclusive caches and
worktrees with the iteration resource ledger used by the session, preserve durable
receipts and evidence, and clean owned duplicate caches when readers release them.

## Feedback loop

Run both behavioral owners locally, then inside local Docker before hosted CI:

```sh
python3 -B tools/compact-rust-backend/test_review_artifact_tools.py
```

The bridge includes both owners in the existing complete public Python lane. Its
HTTP tests use a local range server and inject the resolver internally; production
CLI networking has no localhost or plaintext bypass. Preserve the existing full
public discovery and skip accounting. Freeze the reviewed candidate during hosted
CI and keep one PR active. A failed download is not a reason to change product code
or rerun compiler/proof jobs. Rust 1.99 is the supported toolchain; Rust 1.88
qualification is retired.
