// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Fixed single original call plus SDK-owned auxiliary Dust balance intent.
use super::{
    binding_capture::{CaptureError, CapturedPublicBinding},
    original_call::prepare_original_test,
    sdk_provider::capture_original_sdk_binding,
};
use midnight_base_crypto::{rng::SplittableRng, time::Timestamp};
use midnight_compact_runtime::{ledger::{ContractAddress, DefaultDB}, transaction::ObservedContractState};
use midnight_ledger::{
    prove::Resolver as LedgerResolver,
    structure::{ContractAction, Intent, ProofPreimageMarker, Signature, Transaction},
    test_utilities::TestState,
};
use midnight_onchain_runtime::cost_model::CostModel;
use midnight_storage::storage::HashMap;
use midnight_transient_crypto::{
    commitment::{Pedersen, PedersenRandomness}, curve::Fr,
    proofs::{ProofPreimage, VerifierKey},
};
use rand::CryptoRng;

type OriginalIntent = Intent<Signature, ProofPreimageMarker, PedersenRandomness, DefaultDB>;
type OriginalTransaction = Transaction<Signature, ProofPreimageMarker, PedersenRandomness, DefaultDB>;
const CALL_SEGMENT: u16 = 1;
// Exact released TestState.balance_tx auxiliary namespace, not a proof degree.
const DUST_SEGMENT: u16 = 0xFEED;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum BalanceError { Observation, DebugOutput, OriginalCall, Balance, Shape, Parent, Time }

// Own the private-bearing transaction. No Debug/Clone/serde/transaction accessor.
// Frozen means this adapter exposes no mutation API; it is not ledger finality.
pub(crate) struct FrozenOriginalCall {
    transaction: OriginalTransaction,
    address: ContractAddress,
    parent: Pedersen,
    ledger_time: Timestamp,
}
impl FrozenOriginalCall {
    pub(crate) fn address(&self) -> ContractAddress { self.address }
    pub(crate) fn segment(&self) -> u16 { CALL_SEGMENT }
    pub(crate) fn parent_binding(&self) -> Pedersen { self.parent }
    pub(crate) fn ledger_time(&self) -> Timestamp { self.ledger_time }

    /// Only PUBLIC metadata leaves this holder. The future NEW Root admission
    /// must cover private-bearing SDK check and genuine resolver VK lookup.
    /// No source/type/API availability grants that runtime authority.
    pub(crate) async fn capture_binding(
        &self, source_bound_raw_ir: &[u8], source_bound_resolver: LedgerResolver,
        cost_model: &CostModel,
    ) -> Result<CapturedPublicBinding, CaptureError> {
        let Transaction::Standard(standard) = &self.transaction else {
            return Err(CaptureError::Shape);
        };
        let intent = standard.intents.get(&CALL_SEGMENT).ok_or(CaptureError::Shape)?;
        capture_original_sdk_binding(&intent, CALL_SEGMENT, self.parent, self.address,
                                    source_bound_raw_ir, source_bound_resolver, cost_model).await
    }
}

fn original_shape(intent: &OriginalIntent, address: ContractAddress) -> bool {
    if intent.dust_actions.is_some() || intent.guaranteed_unshielded_offer.is_some()
        || intent.fallible_unshielded_offer.is_some() { return false; }
    let mut actions = intent.actions.iter_deref();
    matches!(actions.next(), Some(ContractAction::Call(call))
        if call.address == address && call.entry_point.0.as_slice() == b"test")
        && actions.next().is_none()
}

/// The supplied RNG/state/resolver are selected by Root's future source-owned
/// worker under a NEW finite generation/check/capture admission. This function
/// constructs no RNG, provider, key, proof or fallback. It must not be invoked
/// merely because the source gate compiled. Failed balance may mutate wallet
/// state: retain failure, no rollback or automatic retry is promised.
pub(crate) async fn balance_and_freeze_original_test<Private, R: CryptoRng + SplittableRng>(
    state: &mut TestState<DefaultDB>,
    observed: &ObservedContractState,
    private_state: Private,
    verifier: VerifierKey,
    communication_randomness: Fr,
    mut rng: R,
    resolver: &LedgerResolver,
) -> Result<FrozenOriginalCall, BalanceError> {
    if state.debug_print { return Err(BalanceError::DebugOutput); }
    let address = observed.address();
    let before = state.ledger.index(address).ok_or(BalanceError::Observation)?;
    if &before != observed.contract() { return Err(BalanceError::Observation); }
    let time = state.time;
    let ttl = time + state.ledger.parameters.global_ttl;
    let prepared = prepare_original_test(observed, private_state, verifier, communication_randomness)
        .map_err(|_| BalanceError::OriginalCall)?;
    if prepared.address != address || prepared.entry_point.0.as_slice() != b"test" {
        return Err(BalanceError::Shape);
    }
    // Official add_call constructs the private-bearing preimage. Its internal
    // placeholder binding is NEVER authenticated/exposed as final context.
    let intent: OriginalIntent = Intent::empty(&mut rng, ttl).add_call::<ProofPreimage>(prepared);
    if !original_shape(&intent, address) { return Err(BalanceError::Shape); }
    let parent: Pedersen = intent.binding_commitment.into();
    let transaction = Transaction::from_intents("local-test", HashMap::new().insert(CALL_SEGMENT, intent));
    // ProofPreimageMarker's from_unproven AND mock_from_unproven are identity
    // in the released SDK: this balance creates unproven Dust, not dummy Proofs.
    // No actual contract/Dust proving is performed by this selected marker.
    let balanced = state.balance_tx(rng, transaction, resolver).await
        .map_err(|_| BalanceError::Balance)?;
    if state.time != time { return Err(BalanceError::Time); }
    if state.ledger.index(address).as_ref() != Some(&before) {
        return Err(BalanceError::Observation);
    }
    let Transaction::Standard(standard) = &balanced else { return Err(BalanceError::Shape); };
    if standard.network_id != "local-test" || standard.guaranteed_coins.is_some()
        || !standard.fallible_coins.is_empty() || standard.intents.size() != 2 {
        return Err(BalanceError::Shape);
    }
    let original = standard.intents.get(&CALL_SEGMENT).ok_or(BalanceError::Shape)?;
    if !original_shape(&original, address) || original.ttl != ttl {
        return Err(BalanceError::Shape);
    }
    let final_parent: Pedersen = original.binding_commitment.into();
    if final_parent != parent { return Err(BalanceError::Parent); }
    let auxiliary = standard.intents.get(&DUST_SEGMENT).ok_or(BalanceError::Shape)?;
    let dust = auxiliary.dust_actions.as_ref().ok_or(BalanceError::Shape)?;
    if auxiliary.actions.iter_deref().next().is_some()
        || auxiliary.guaranteed_unshielded_offer.is_some()
        || auxiliary.fallible_unshielded_offer.is_some()
        || auxiliary.ttl != time || dust.ctime != time
        || dust.spends.iter_deref().next().is_none() {
        return Err(BalanceError::Shape);
    }
    // SDK merge can change whole-transaction binding randomness; it must retain
    // the selected call intent's public Pedersen commitment and distinct segment.
    // No serialization/hash/private-preimage accessor or final-state inequality.
    Ok(FrozenOriginalCall { transaction: balanced, address, parent, ledger_time: time })
}
