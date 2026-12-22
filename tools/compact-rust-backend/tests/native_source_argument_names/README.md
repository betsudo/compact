# Backend-constructed argument binding fixture

This schema-20 IR is a new bounded compiler-control fixture, not Compact frontend
issuance or a port of an upstream test. It retains distinct source keys for
prelude/raw keywords, NFC/NFD spellings, punctuation normalization, fixed locals,
and ordinal/callee fallbacks. Expected positional values in the manual generated
consumer are independent literals, never regenerated from emitter output.

The functional ingress exporter copies only pure_pack's twelve Field parameter
declarations and explicitly constructs its scalar base-16 control. Its checked
program metadata remains review-only with unknown consumed-source bytes. The
full generated outputs must be produced freshly in caller-owned paths; none is
checked in as a handwritten equivalent. See ../functional_linear/README.md for
the locked offline consumer gate and its platform/authority limitations.
