// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Exact original List keygen composition only: no parameter loader, RNG,
//! context, proof or runtime authority. Typed writer is source-only/unlinked.
use midnight_proofs::poly::commitment::Params;
use midnight_transient_crypto::proofs::{ParamsProver, ParamsProverProvider, ProverKey, VerifierKey, Zkir};
use midnight_zkir::IrSource;
use sha2::{Digest, Sha256};
use std::io::{self, Cursor};

const RAW_BYTES: usize = 15460;
const RAW_SHA256: &str = "f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
const KEYGEN_K: u8 = 10;
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum OriginalKeygenError { Raw, Model, ParameterDegree, Keygen }

/// Owns the genuine generated SDK pair and SAME checked IR. No dummy material,
/// Debug/Clone/serde/raw accessor. The typed writer seam below must only be
/// linked/reviewed under exact Root material/output admission.
pub(crate) struct OriginalKeyMaterial {
    ir: IrSource,
    prover: ProverKey<IrSource>,
    verifier: VerifierKey,
}
/// Public description only: never a proof policy exception or admission token.
pub(crate) struct OriginalKeyProfile {
    pub(crate) raw_ir_sha256: &'static str,
    pub(crate) sdk_optimal_k: u8,
    pub(crate) model_k: u8,
    pub(crate) rows_excluding_custom_gates_and_lookups: usize,
    pub(crate) generic_proof_policy_cap: u8,
    pub(crate) proof_admitted: bool,
}
// Typed material writer seam only; no paths/raw key access or authority minted.
pub(super) enum OriginalKeyPart { Prover, Verifier, Ir }
impl OriginalKeyMaterial {
    pub(super) fn write_tagged(&self, part: OriginalKeyPart, out: &mut impl io::Write) -> io::Result<()> {
        match part {
            OriginalKeyPart::Prover => midnight_serialize::tagged_serialize(&self.prover, out),
            OriginalKeyPart::Verifier => midnight_serialize::tagged_serialize(&self.verifier, out),
            OriginalKeyPart::Ir => midnight_serialize::tagged_serialize(&self.ir, out),
        }
    }
    pub(crate) fn public_profile(&self) -> OriginalKeyProfile { OriginalKeyProfile {
        raw_ir_sha256: RAW_SHA256, sdk_optimal_k: KEYGEN_K, model_k: KEYGEN_K,
        rows_excluding_custom_gates_and_lookups: 545,
        generic_proof_policy_cap: 8, proof_admitted: false,
    }}
}
fn raw_matches(raw: &[u8]) -> bool {
    raw.len() == RAW_BYTES && format!("{:x}", Sha256::digest(raw)) == RAW_SHA256
}
// Concrete supplied in-memory parameters only: never a network/cache/default
// provider or a k14 downsize fallback. Max-k is NOT point/lineage validation.
struct OnlyK10<'a> { params: &'a ParamsProver }
impl ParamsProverProvider for OnlyK10<'_> {
    async fn get_params(&self, k: u8) -> io::Result<ParamsProver> {
        if k != KEYGEN_K || self.params.as_ref().max_k() != u32::from(KEYGEN_K) {
            return Err(io::Error::from(io::ErrorKind::InvalidInput));
        }
        Ok((*self.params).clone())
    }
}

/// Root must FIRST admit the actual public SRS role, fully checked decoding,
/// baseline/family provenance, exact source/ELF and finite keygen/output budget.
/// Accepting an SDK ParamsProver does not establish ANY of those conditions.
/// This module never reads parameters or creates unsafe_setup/static defaults.
/// The published keygen API has no RNG parameter. No app seed/opening or proof
/// randomness is accepted/generated here. Fresh invocation does not imply
/// deterministic key bytes differ from previous keys. Panic/resource bounds
/// and output namespace exclusivity remain external Root obligations.
pub(crate) async fn generate_original_keys(
    raw: &[u8], supplied_params_k10: &ParamsProver,
) -> Result<OriginalKeyMaterial, OriginalKeygenError> {
    if !raw_matches(raw) { return Err(OriginalKeygenError::Raw); }
    let ir = IrSource::load(Cursor::new(raw)).map_err(|_| OriginalKeygenError::Raw)?;
    let model = ir.model();
    if ir.k() != KEYGEN_K || model.k() != KEYGEN_K || model.rows() != 545 {
        return Err(OriginalKeygenError::Model);
    }
    if supplied_params_k10.as_ref().max_k() != u32::from(KEYGEN_K) {
        return Err(OriginalKeygenError::ParameterDegree);
    }
    let provider = OnlyK10 { params: supplied_params_k10 };
    let (prover, verifier) = ir.keygen(&provider).await.map_err(|_| OriginalKeygenError::Keygen)?;
    Ok(OriginalKeyMaterial { ir, prover, verifier })
}

#[cfg(test)] mod tests {
    use super::*;
    #[test] fn missing_or_wrong_length_raw_refuses_without_parameter_provider() {
        // Declared NONSECRET negative byte fixtures, not a valid IR/material.
        for len in [0, 1, RAW_BYTES - 1, RAW_BYTES + 1] {
            assert!(!raw_matches(&vec![0u8; len]));
        }
    }
    #[test] fn length_alone_cannot_substitute_for_source_digest() {
        // Exact-size synthetic public bytes must still fail the f148 binding.
        assert!(!raw_matches(&vec![0u8; RAW_BYTES]));
    }
}
