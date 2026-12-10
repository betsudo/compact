# Readability of generated Rust

Generated Rust is meant to be inspected as well as compiled. The signed local implementation baseline `e1e8d8e7` (source map `59d9099b700c83917ab8ee1dc23f30e5c6838407b9567ef60db8391d20385b8e`) makes exact bytes easier to read, shortens safe type paths and flattens selected execution shapes. The complete generated siblings in the [DID/passport source map](examples/generated-readability/README.md) and their Cargo/registry selection are already present locally. Fresh current-emission body custody and coherent H2 application/qualification are separate transitions; neither module presence nor accepted generation grants final-source acceptance. See the [assembly plan](../plans/generated-rust-final-assembly.md) for dated evidence, architecture owners and delivery limits.

## Exact bytes, explicit padding

Fixed byte values use Rust byte-string spelling while preserving the original fixed array and its full length. This passport function shows the actual padded label:

```rust
    pub fn issuanceContextTag() -> Result<FixedBytes<32>, CompactError> {
        Ok(runtime::FixedBytes::new(
            *b"midnight:vc:issuance\0\0\0\0\0\0\0\0\0\0\0\0",
        ))
    }
```

NUL padding, embedded NUL, UTF-8 bytes and arbitrary binary remain exact bytes. This is a presentation change after Compact decoding, not a shorter-padding constructor or a new string encoding.

## Shorter paths, the same types

Safe scoped imports refer to the existing nominal types. These are exact slices from the DID module, shown separately rather than as a standalone consumer:

```rust
    use self::runtime::BoundedUint;
    use self::runtime::CompactError;
    use self::runtime::Field;
    use self::runtime::FixedVector;
    use self::runtime::JubjubPoint;
    use self::runtime::OpaqueString;
    use crate::types::ContractAddress;
    use crate::types::MapMutation;
    use crate::types::SetMutation;
    use crate::types::VerificationMethod;
    use crate::types::VerificationMethodRelation;
    use midnight_compact_runtime as runtime;
```

```rust
    pub fn controllerAuthorizationDigest(
        contractId: ContractAddress,
        expectedVersion: BoundedUint<18446744073709551615>,
        operationHash: Field,
        argsHash: Field,
    ) -> Result<FixedVector<Field, 4>, CompactError> {
        Ok(runtime::FixedVector::new([
            runtime::transient_hash(crate::types::ControllerAuthorizationDomain {
                domain: runtime::FixedBytes::new(*b"midnight-did-ctrl-sig:v1\0\0\0\0\0\0\0\0"),
            }),
            runtime::transient_hash(crate::types::ControllerAuthorizationState {
                contractId: contractId.clone(),
                version: expectedVersion,
            }),
            operationHash,
            argsHash,
        ]))
    }
```

The allocator accounts for local names, generated helpers and macro-sensitive syntax before choosing an import. Qualified paths remain where a collision, nominal owner, opaque scope or macro requires them. There is no public type alias or new prelude.

Naming improvements are bounded by the checked IR and lexical scope. This private native signature retains `msg`, `signature` and `pk`:

```rust
    pub(crate) fn schnorrVerify<Private, W: TryWitnesses<Private>>(
        context: CircuitContext<Private>,
        witnesses: &W,
        msg: FixedVector<Field, 4>,
        signature: crate::types::SchnorrSignature,
        pk: runtime::JubjubPoint,
    ) -> Result<CircuitResult<Private, ()>, CompactError> {
```

Witness-name presentation is bounded by the checked source and IR. The accepted local `e1e8d8e7` DID emission presents `getSchnorrReduction(challengeHash: Field)` at the trait argument; its earlier checked-in preimage used `__compact_param_0`. The admitted change preserves the Rust type and all other bytes. Positional names, Rust keyword escaping and deterministic collision fallbacks remain necessary outside admitted names; this does not restore every identifier or public surface. Ordered argument captures also remain where they preserve effects and ownership:

```rust
        let __compact_call_argument_0 = digest.clone();
        let __compact_call_argument_1 = signature.clone();
        let __compact_call_argument_2 = pk;
        let call_step = schnorrVerify(
            context,
            witnesses,
            __compact_call_argument_0,
            __compact_call_argument_1,
            __compact_call_argument_2,
        )?;
        private_transcript_outputs.extend(call_step.private_transcript_outputs);
        let context = call_step.context;
        total_cost += call_step.gas_cost;
```

## Bounded execution layout

Selected native Counter/Cell query returns reuse the existing consuming `CircuitFrame` after the original field, kind, index, result and naming checks. Cell payload/result admission is not limited to Field or Copy types. Actionful, witness-bearing and other unsupported shapes retain their existing layouts; this is not a universal frame or stack bound.

Experimental functional rendering classifies the complete checked graph first. Admitted Copy Unit/Boolean/Field/small-Uint graphs can use ordered consuming bindings and `?` barriers. Branches, calls, witnesses, Fold/Map and owned carriers retain the existing `Circuit` fallback. A later operand or callback is not evaluated after an earlier failure. Two private runtime `from_frame` helpers replace repeated successful frame reconstruction; they add no callback, clone, default or public ABI.

The functional DID remains a complete maintained expectation: 3,858,673 bytes and maximum indentation 400. Its owned/witnessed graph still uses the legacy layout. It must not be hand-flattened or reduced to a display fragment.

## Methods and context remain explicit

Stateful native functions still take their `CircuitContext` and witnesses. Recorded/observed entry points retain distinct private-state, preparation, effects, gas and FAB boundaries. Consuming frame transitions and successful finish remain ordered. Host-module placement rewrites checked Rust path spans while preserving literal/comment/UTF-8 bytes and `$crate` meaning; it is not text substitution over contract data.

Current siblings and Cargo/registry selection must identify the same whole source. Original `lib.rs`, capture records, assertions and proof/ArtifactIdentity preimages keep their historical identities. A source excerpt or unchanged IR cannot qualify a new proof or execution epoch.

All four readability ADRs remain proposed. Multi-file packaging (#816), generated Rust automatic tests (#817) and ambient context/invocation façade (#818) remain research, not delivered flags or frameworks. The Python source-binding/refusal controls exercise tooling guards; they do not implement generated Rust unit tests. As of the 9 December 2026 source-preparation cutoff, local e1 generation-only acceptance covers all 284 retained IDs with genuine GEN/SDK-source-copy/assets/format custody. H2 v6 has 37 bounded staging fixtures and complete 284-body custody; these are not coherent R application, compiled consumers or final H2 acceptance. Final current whole-output checker, backend 17 partitions, host/retained-IR/OUT_DIR/normal-SDK consumers, applicable proof/platform, integrated exact-head review and publication gates remain open.
