# Original ShieldedSpend compiler case (opt-in Source fixture)

original-save-manifest.ss.raw retains the complete pinned672 compiler/test.ss
78436–78746 case, byte-exact: six Compact lines, witness bar, exported S,
ShieldedSpend emit, empty-output foo, full returns IR and whole JS/d.ts goldens.
Its generated JS includes the log instruction; this is NOT an original runtime
log assertion. One original compiler case, ZERO original JavaScript cases:
there is no stage-javascript callback or semantic witness/checker invocation.
All original assertions/refusals remain intact. Source retention is not a pass.

run-original-unarmed.ss reuses the accepted Tiny bootstrap and exact current
885-line matcher framework. It contains the original case once, without an IR
projection, normalization or golden rewrite. It is intentionally UNARMED:
root-owned-cwd#f must be bound to a freshly registered exclusive Source/object
mirror before anything executes. Even loading the inherited prefix writes
compiler/testdir and replacement-results. Never run from a checkout or reused
working directory, and never invoke run-javascript to claim this case passed.

Pinned mainstream's top-level save-manifest group is not under feature/profile
parameters; skip-zk defaults true. Its compiler is unconditionally ZKIR3/async.
The current-fork mapping is explicit v3=true, contract-statements=true,
ts-runtime-profile=false, skip-zk=true, skip-ts=false, Rust=false and verifier-
metadata=false. These are an adaptation, not upstream flag equivalence. No
new flag or metadata enablement is introduced to force old expectedVk goldens.
Current IR/rendering/expectedVk/plain-object/ABI differences may legitimately
make this original RED; preserve its child/nonzero result and actual outputs.
A baseline comparison is separate, never a waiver or substitute for assertions.

After a reviewed Root-owned native actor binds Source/object/tool/identity and
resource pins, the only proposed invocation is pinned Chez --script the bound
driver --original-shielded-spend in that exact fresh mirror. Require actual
save-manifest1/1 +test1succeeded+matching ENDfailed#f/child0 for compiler-case
success; any mismatch/error remains RED. No runtime, Node, witness, checker,
proof/key generation, funded application or held flow belongs to this gate.
This fixture alone is not a portable build/qualification command or default-suite
registration. The native execution actor, exact artifacts and Linux gate remain
separate work. A genuine SDK event-array/payload/private-transcript control is
supplemental and earns no original runtime event credit from this Source port.

original-save-manifest.ss.raw is the canonical excerpt DATA/provenance, not a
standalone Scheme entry. The driver embeds the identical raw bytes once; it
does not read or dynamically wrap this data file. This filename describes that
retention role, not a claim of CI/header-policy compliance. The containing
upstream license is preserved in the driver framework and provenance; the raw
excerpt itself remains unmodified. Issue #826 tracks retained-source-copy and
authenticated-header policy. No repository policy or test/scanner exclusion is
changed by this Source proposal.
