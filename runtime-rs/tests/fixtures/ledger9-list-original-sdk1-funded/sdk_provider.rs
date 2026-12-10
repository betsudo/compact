// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Concrete released-SDK check/resolver composition. No proof implementation.
use super::binding_capture::{capture_intent, CaptureError, CapturedPublicBinding};
use midnight_compact_runtime::ledger::ContractAddress;
use midnight_ledger::{
    prove::Resolver as LedgerResolver,
    structure::{Intent, ProofPreimageMarker, Signature},
};
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_onchain_runtime::cost_model::CostModel;
use midnight_transient_crypto::{
    commitment::{Pedersen, PedersenRandomness},
    curve::Fr,
    proofs::{Proof, ProofPreimage, ProvingProvider, Resolver},
};
use midnight_zkir::IrSource;
use std::{io::Cursor, sync::Arc};

type OriginalIntent = Intent<Signature, ProofPreimageMarker, PedersenRandomness, DefaultDB>;

// No generic caller-supplied check implementation: this check is the official
// ProofPreimage::check against the selected v3 IrSource. The official resolver
// instance is supplied by the future exact source-owned worker; this module
// creates no network/default/cache/fallback resolver or material provider.
struct SdkCheckProvider {
    ir: Arc<IrSource>,
    resolver: Arc<LedgerResolver>,
}
impl SdkCheckProvider {
    fn from_raw_ir(raw: &[u8], resolver: LedgerResolver) -> Result<Self, CaptureError> {
        // Root must bind these exact fresh raw bytes and resolver roles before
        // invoking this private-bearing lane. A size/header check is not auth.
        if raw.is_empty() || raw.len() > 4 * 1024 * 1024 {
            return Err(CaptureError::Check);
        }
        let ir = IrSource::load(Cursor::new(raw)).map_err(|_| CaptureError::Check)?;
        Ok(Self { ir: Arc::new(ir), resolver: Arc::new(resolver) })
    }
}
impl ProvingProvider for SdkCheckProvider {
    async fn check(&self, preimage: &ProofPreimage) -> Result<Vec<Option<usize>>, anyhow::Error> {
        if preimage.key_location.0.as_ref() != "test" {
            return Err(anyhow::anyhow!("ORIGINAL_LIST_SDK_CHECK_KEY_REFUSED"));
        }
        preimage.check(self.ir.as_ref())
            .map_err(|_| anyhow::anyhow!("ORIGINAL_LIST_SDK_CHECK_REFUSED"))
    }

    async fn prove(self, _preimage: &ProofPreimage, _binding: Option<Fr>)
        -> Result<Proof, anyhow::Error>
    {
        // Even direct misuse of this concrete provider cannot generate a proof.
        Err(anyhow::anyhow!("ORIGINAL_LIST_CHECK_ONLY_PROVIDER_NEVER_PROVES"))
    }

    fn split(&mut self) -> Self {
        Self { ir: Arc::clone(&self.ir), resolver: Arc::clone(&self.resolver) }
    }
    fn resolver(&self) -> &impl Resolver { self.resolver.as_ref() }
}

/// The only concrete composition entry in this source gate. Root's later NEW
/// generation/check/PUBLIC-capture admission must bind raw IR, genuine resolver
/// VK roles, private frame, final balanced intent/address/segment/public parent,
/// source/ELF and resource limits. No authority or authenticated context is minted.
/// The enclosing capture provider, then this provider independently, always Err
/// before proving; official Intent::prove therefore never reaches its Dust lane.
pub(crate) async fn capture_original_sdk_binding(
    intent: &OriginalIntent,
    segment: u16,
    frozen_public_parent_binding: Pedersen,
    expected_address: ContractAddress,
    source_bound_raw_ir: &[u8],
    source_bound_resolver: LedgerResolver,
    cost_model: &CostModel,
) -> Result<CapturedPublicBinding, CaptureError> {
    let provider = SdkCheckProvider::from_raw_ir(source_bound_raw_ir, source_bound_resolver)?;
    capture_intent(intent, segment, frozen_public_parent_binding, expected_address,
                   provider, cost_model).await
}
