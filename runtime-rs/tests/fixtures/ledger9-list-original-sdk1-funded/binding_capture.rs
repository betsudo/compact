// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Crate-internal, always-refusing SDK transaction-binding capture boundary.
//!
//! This is NOT opening authority, authenticated context, proof or funding.
//! A later exact Root generation/check/capture admission must bind the concrete
//! genuine provider/IR/VK/private frame, after final balance and intent freeze.
//! No worker, material loader, RNG or authority constructor is implemented here.
use midnight_compact_runtime::ledger::{ContractAddress, DefaultDB};
use midnight_ledger::structure::{ContractAction, Intent, ProofPreimageMarker, Signature};
use midnight_onchain_runtime::{cost_model::CostModel, ops::Op};
use midnight_transient_crypto::{
    commitment::{Pedersen, PedersenRandomness},
    curve::Fr,
    proofs::{Proof, ProofPreimage, ProvingProvider, Resolver},
};
use std::sync::{Arc, Mutex};

type OriginalIntent = Intent<Signature, ProofPreimageMarker, PedersenRandomness, DefaultDB>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum CaptureError { Shape, ParentBinding, Check, Outcome, State }

// PUBLIC fields only. No Debug/Clone/serde/private opening/preimage/key accessor.
pub(crate) struct CapturedPublicBinding {
    binding_input: Fr,
    communications_commitment: Fr,
    address: ContractAddress,
    parent_binding: Pedersen,
    segment: u16,
    active_impacts: usize,
    guaranteed_operations: usize,
    fallible_operations: usize,
    public_field_count: usize,
    // Entire ORIGINAL call encoding, not the SDK-private intermediate_call.
    original_public_inputs: Vec<Fr>,
    actual_check_skips: Vec<Option<usize>>,
}
impl CapturedPublicBinding {
    pub(crate) fn status(&self) -> &'static str {
        "UNSIGNED_SDK_PUBLIC_BINDING_CAPTURE_PROOF_NOT_ADMITTED"
    }
    // These are SDK-forwarded PUBLIC values, not a witness or caller PI vector.
    pub(crate) fn binding_input(&self) -> Fr { self.binding_input }
    pub(crate) fn communications_commitment(&self) -> Fr { self.communications_commitment }
    pub(crate) fn address(&self) -> ContractAddress { self.address }
    pub(crate) fn parent_binding(&self) -> Pedersen { self.parent_binding }
    pub(crate) fn segment(&self) -> u16 { self.segment }
    pub(crate) fn public_field_count(&self) -> usize { self.public_field_count }
    /// Official public_inputs of the ORIGINAL call after genuine check/capture.
    /// Not a normalized call, official checked-instance getter or proof PI claim.
    pub(crate) fn original_public_inputs(&self) -> &[Fr] { &self.original_public_inputs }
    pub(crate) fn actual_check_skips(&self) -> &[Option<usize>] { &self.actual_check_skips }
    pub(crate) fn operation_counts(&self) -> (usize, usize, usize) {
        (self.active_impacts, self.guaranteed_operations, self.fallible_operations)
    }
}

struct Shared {
    checked: bool,
    callbacks: usize,
    checked_commitment: Option<Fr>,
    checked_impacts: usize,
    checked_skips: Option<Vec<Option<usize>>>,
    binding: Option<Fr>,
    expected_operations: usize,
}
struct CaptureProvider<P> { inner: P, shared: Arc<Mutex<Shared>> }
impl<P: ProvingProvider> ProvingProvider for CaptureProvider<P> {
    async fn check(&self, preimage: &ProofPreimage) -> Result<Vec<Option<usize>>, anyhow::Error> {
        if preimage.key_location.0.as_ref() != "test" {
            return Err(anyhow::anyhow!("ORIGINAL_LIST_CAPTURE_KEY_REFUSED"));
        }
        // A genuine selected provider is supplied by the later source-bound
        // worker. The seam does not certify an arbitrary implementation of P.
        let active = self.inner.check(preimage).await
            .map_err(|_| anyhow::anyhow!("ORIGINAL_LIST_GENUINE_CHECK_REFUSED"))?;
        let commitment = preimage.communications_commitment.as_ref()
            .map(|pair| pair.0)
            .ok_or_else(|| anyhow::anyhow!("ORIGINAL_LIST_PUBLIC_COMMITMENT_REQUIRED"))?;
        let mut state = self.shared.lock()
            .map_err(|_| anyhow::anyhow!("ORIGINAL_LIST_CAPTURE_STATE_REFUSED"))?;
        // A bounded source lemma, NOT a precheck/prove equivalence assumption:
        // no original Noop + all genuine skips None => the SDK introduces no
        // suppressed Noops and adds no Noop gas. Otherwise refuse this slice.
        if state.checked || active.len() != state.expected_operations
            || active.iter().any(Option::is_some) {
            return Err(anyhow::anyhow!("ORIGINAL_LIST_ACTIVE_PROFILE_REFUSED"));
        }
        state.checked = true;
        state.checked_commitment = Some(commitment);
        state.checked_impacts = active.len();
        state.checked_skips = Some(active.clone());
        Ok(active)
    }

    async fn prove(self, preimage: &ProofPreimage, overwrite_binding_input: Option<Fr>)
        -> Result<Proof, anyhow::Error>
    {
        let binding = overwrite_binding_input
            .ok_or_else(|| anyhow::anyhow!("SDK_TRANSACTION_BINDING_REQUIRED"))?;
        let commitment = preimage.communications_commitment.as_ref()
            .map(|pair| pair.0)
            .ok_or_else(|| anyhow::anyhow!("ORIGINAL_LIST_PUBLIC_COMMITMENT_REQUIRED"))?;
        let mut state = self.shared.lock()
            .map_err(|_| anyhow::anyhow!("ORIGINAL_LIST_CAPTURE_STATE_REFUSED"))?;
        if !state.checked || state.callbacks != 0
            || preimage.key_location.0.as_ref() != "test"
            || state.checked_commitment != Some(commitment) {
            return Err(anyhow::anyhow!("ORIGINAL_LIST_CAPTURE_ORDER_REFUSED"));
        }
        state.callbacks += 1;
        state.binding = Some(binding);
        // Never call inner.prove, make a dummy Proof or return Ok(Proof).
        // Official Intent::prove propagates this action error BEFORE Dust.
        Err(anyhow::anyhow!("STOPPED_AFTER_PUBLIC_BINDING_BEFORE_PROOF"))
    }

    fn split(&mut self) -> Self {
        Self { inner: self.inner.split(), shared: Arc::clone(&self.shared) }
    }
    fn resolver(&self) -> &impl Resolver { self.inner.resolver() }
}

/// ONLY a future Root source-owned worker in this crate may compose this seam.
/// Root must already have separately admitted this private-bearing check and VK
/// resolver read. Callback reachability grants no authority. The concrete P and
/// exact one-call source/ELF/IR/model/ledger/intent/budget require review/binding.
/// No SDK/private operation occurs merely by compiling this source.
pub(crate) async fn capture_intent<P: ProvingProvider>(
    intent: &OriginalIntent,
    segment: u16,
    frozen_public_parent_binding: Pedersen,
    expected_address: ContractAddress,
    provider: P,
    cost_model: &CostModel,
) -> Result<CapturedPublicBinding, CaptureError> {
    // The target call is selected from the actual final balanced/frozen intent,
    // never from caller field vectors or the standalone F22/c9/D30e context.
    let mut target = None;
    for action in intent.actions.iter_deref() {
        match action {
            ContractAction::Call(call) if target.is_none() => target = Some(&**call),
            _ => return Err(CaptureError::Shape),
        }
    }
    let call = target.ok_or(CaptureError::Shape)?;
    if call.address != expected_address || call.entry_point.0.as_slice() != b"test"
        || intent.dust_actions.is_some() {
        return Err(CaptureError::Shape);
    }
    let parent: Pedersen = intent.binding_commitment.into();
    if parent != frozen_public_parent_binding { return Err(CaptureError::ParentBinding); }
    let mut counts = [0usize; 2];
    for (index, transcript) in [call.guaranteed_transcript.as_ref(), call.fallible_transcript.as_ref()]
        .into_iter().enumerate()
    {
        if let Some(transcript) = transcript {
            for op in transcript.program.iter_deref() {
                if matches!(op, Op::Noop { .. }) { return Err(CaptureError::Shape); }
                counts[index] = counts[index].checked_add(1).ok_or(CaptureError::Shape)?;
            }
        }
    }
    let total = counts[0].checked_add(counts[1]).ok_or(CaptureError::Shape)?;
    if total == 0 { return Err(CaptureError::Shape); }
    let shared = Arc::new(Mutex::new(Shared {
        checked: false, callbacks: 0, checked_commitment: None,
        checked_impacts: 0, checked_skips: None, binding: None, expected_operations: total,
    }));
    let wrapped = CaptureProvider { inner: provider, shared: Arc::clone(&shared) };
    let result = intent.prove(segment, wrapped, cost_model).await;
    // Do not inspect/format/serialize SDK errors or the private-bearing intent.
    if result.is_ok() { return Err(CaptureError::Outcome); }
    let mut state = shared.lock().map_err(|_| CaptureError::State)?;
    if !state.checked || state.callbacks != 1 { return Err(CaptureError::Check); }
    let binding = state.binding.take().ok_or(CaptureError::Outcome)?;
    let commitment = state.checked_commitment.take().ok_or(CaptureError::Outcome)?;
    // AFTER genuine check and SDK-forwarded capture, use the public SDK method
    // to confirm the bounded no-suppression/no-existing-Noop shape. Never copy
    // the private binding hash algorithm or assume a precheck projection agrees.
    let public = call.public_inputs(parent).map_err(|_| CaptureError::Outcome)?;
    if public.first().copied() != Some(binding) || public.get(1).copied() != Some(commitment) {
        return Err(CaptureError::Outcome);
    }
    let public_field_count = public.len();
    let actual_check_skips = state.checked_skips.take().ok_or(CaptureError::Outcome)?;
    Ok(CapturedPublicBinding {
        binding_input: binding,
        communications_commitment: commitment,
        address: call.address, parent_binding: parent, segment,
        active_impacts: state.checked_impacts,
        guaranteed_operations: counts[0], fallible_operations: counts[1], public_field_count,
        original_public_inputs: public, actual_check_skips,
    })
}
