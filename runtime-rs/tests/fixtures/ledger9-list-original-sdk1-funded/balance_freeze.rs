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
use midnight_onchain_runtime::{cost_model::CostModel, transcript::Transcript};
use midnight_storage::storage::HashMap;
use midnight_transient_crypto::{
    commitment::{Pedersen, PedersenRandomness}, curve::Fr,
    proofs::{ProofPreimage, VerifierKey},
    repr::FieldRepr,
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
// PUBLIC ORIGINAL call descriptors only. No proof/preimage/signature/opening.
// A complete descriptor of this bounded two-intent shape, not wholeTx equality
// to the earlier count-only capture and not a future normalized proof statement.
pub(crate) struct OriginalPublicTranscripts {
    pub(crate) guaranteed: Option<Transcript<DefaultDB>>,
    pub(crate) fallible: Option<Transcript<DefaultDB>>,
    pub(crate) call_ttl: Timestamp,
    pub(crate) auxiliary: AuxiliaryDustPublic,
}
pub(crate) struct AuxiliaryDustPublic {
    pub(crate) segment: u16,
    pub(crate) parent_binding: Pedersen,
    pub(crate) ttl: Timestamp,
    pub(crate) ctime: Timestamp,
    // Official DustSpend::FieldRepr contains only v_fee, old_nullifier and
    // new_commitment. It never writes the private-bearing proof field.
    pub(crate) spend_public_fields: Vec<Vec<Fr>>,
    pub(crate) registrations_absent: bool,
}

// Retain BOTH the private unproven frozen transaction (including auxiliary Dust)
// and its actual proved selected original intent. No private continuation escapes.
pub(crate) struct OpaqueSelectedOriginalProof {
    _unproven: FrozenOriginalCall,
    _proved_original: super::original_intent_proof::ProvedOriginalIntent,
}

impl OpaqueSelectedOriginalProof {
    pub(crate) fn write_public_commitment_marker(&self,out:&mut impl std::io::Write)
        -> std::io::Result<()> {
        let p=&self._proved_original;
        let mut actions=p.actions.iter_deref();
        if p.dust_actions.is_some() || p.guaranteed_unshielded_offer.is_some()
            || p.fallible_unshielded_offer.is_some()
            || !matches!(actions.next(),Some(ContractAction::Call(call)) if call.entry_point.0.as_slice()==b"test")
            || actions.next().is_some() {
            return Err(std::io::Error::from(std::io::ErrorKind::InvalidData));
        }
        // Only actual PROOF-bearing public actions and a PUBLIC commitment.
        // This is NOT PureGeneratorPedersen sealing or a ledger-ready intent.
        let public:Intent<Signature,midnight_ledger::structure::ProofMarker,Pedersen,DefaultDB>=Intent {
            guaranteed_unshielded_offer:None,fallible_unshielded_offer:None,
            actions:p.actions.clone(),dust_actions:None,ttl:p.ttl,
            binding_commitment:p.binding_commitment.into(),
        };
        midnight_serialize::tagged_serialize(&public,out)
    }
}

impl FrozenOriginalCall {
    pub(crate) fn address(&self) -> ContractAddress { self.address }
    pub(crate) fn segment(&self) -> u16 { CALL_SEGMENT }
    pub(crate) fn parent_binding(&self) -> Pedersen { self.parent }
    pub(crate) fn ledger_time(&self) -> Timestamp { self.ledger_time }

    /// Snapshot only safe public fields from the actual frozen source call.
    /// No intent/preimage/wallet is serialized, hashed, cloned or returned.
    pub(crate) fn original_public_transcripts(&self)
        -> Result<OriginalPublicTranscripts, CaptureError>
    {
        let Transaction::Standard(standard) = &self.transaction else {
            return Err(CaptureError::Shape);
        };
        if standard.network_id != "local-test" || standard.intents.size() != 2
            || standard.guaranteed_coins.is_some() || !standard.fallible_coins.is_empty() {
            return Err(CaptureError::Shape);
        }
        let intent = standard.intents.get(&CALL_SEGMENT).ok_or(CaptureError::Shape)?;
        if !original_shape(&intent, self.address) { return Err(CaptureError::Shape); }
        let mut actions = intent.actions.iter_deref();
        let Some(ContractAction::Call(call)) = actions.next() else {
            return Err(CaptureError::Shape);
        };
        if actions.next().is_some() { return Err(CaptureError::Shape); }
        let auxiliary = standard.intents.get(&DUST_SEGMENT).ok_or(CaptureError::Shape)?;
        let dust = auxiliary.dust_actions.as_ref().ok_or(CaptureError::Shape)?;
        if auxiliary.actions.iter_deref().next().is_some()
            || auxiliary.guaranteed_unshielded_offer.is_some()
            || auxiliary.fallible_unshielded_offer.is_some()
            || auxiliary.ttl != self.ledger_time || dust.ctime != self.ledger_time
            || dust.registrations.iter_deref().next().is_some() {
            return Err(CaptureError::Shape);
        }
        let mut spend_public_fields = Vec::new();
        for spend in dust.spends.iter_deref() {
            if spend_public_fields.len() == 64 { return Err(CaptureError::Shape); }
            spend_public_fields.push(spend.field_vec());
        }
        if spend_public_fields.is_empty() { return Err(CaptureError::Shape); }
        Ok(OriginalPublicTranscripts {
            guaranteed: call.guaranteed_transcript.as_ref().map(|t| (**t).clone()),
            fallible: call.fallible_transcript.as_ref().map(|t| (**t).clone()),
            call_ttl: intent.ttl,
            auxiliary: AuxiliaryDustPublic {
                segment: DUST_SEGMENT, parent_binding: auxiliary.binding_commitment.into(),
                ttl: auxiliary.ttl, ctime: dust.ctime,
                spend_public_fields, registrations_absent: true,
            },
        })
    }

    /// Consuming selected-intent seam only. The separate authenticated proof
    /// worker must bind roles/full match before locally minting and immediately
    /// consuming a permit, with proof randomness separate from reconstruction.
    pub(crate) async fn prove_original_intent<R: CryptoRng + SplittableRng>(
        self, permit: super::original_intent_proof::OriginalIntentProofPermit,
        fresh_proof_rng: R,
    ) -> Result<(OpaqueSelectedOriginalProof, super::original_intent_proof::NormalizedOriginalProofPublic),
                super::original_intent_proof::OriginalProofError>
    {
        use super::original_intent_proof::{self, OriginalProofError};
        let (proved, public) = {
            let Transaction::Standard(standard) = &self.transaction else {
                return Err(OriginalProofError::Shape);
            };
            if standard.network_id != "local-test" || standard.intents.size() != 2
                || standard.guaranteed_coins.is_some() || !standard.fallible_coins.is_empty() {
                return Err(OriginalProofError::Shape);
            }
            // Validate/observe only public auxiliary descriptor, never prove it.
            self.original_public_transcripts().map_err(|_|OriginalProofError::Shape)?;
            let original = standard.intents.get(&CALL_SEGMENT).ok_or(OriginalProofError::Shape)?;
            if !original_shape(&original, self.address) {
                return Err(OriginalProofError::Shape);
            }
            original_intent_proof::prove_selected(&original, self.address, self.parent,
                                                  original.ttl, permit, fresh_proof_rng).await?
        };
        Ok((OpaqueSelectedOriginalProof { _unproven: self, _proved_original: proved }, public))
    }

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

// Exact fresh frozen unproven transaction plus actual SDK returned selected
// original with independently verified RETAINED proof. No private export API.
pub(crate)struct OpaqueReusedOriginal{
    _unproven:FrozenOriginalCall,_verified:super::original_proof_reuse::VerifiedSelectedOriginal,
}
impl FrozenOriginalCall{
    pub(super)async fn reuse_original_intent(self,op:super::original_proof_reuse::OriginalReuseOperation)
        ->Result<(OpaqueReusedOriginal,super::original_proof_reuse::ReusePublic),super::original_proof_reuse::Error>{
        use super::original_proof_reuse::Error;
        let (verified,public)={
            let Transaction::Standard(tx)=&self.transaction else{return Err(Error::Shape);};
            if tx.network_id!="local-test"||tx.intents.size()!=2||tx.guaranteed_coins.is_some()||!tx.fallible_coins.is_empty(){return Err(Error::Shape);}
            self.original_public_transcripts().map_err(|_|Error::Shape)?;
            let intent=tx.intents.get(&CALL_SEGMENT).ok_or(Error::Shape)?;
            if !original_shape(&intent,self.address){return Err(Error::Shape);}
            super::original_proof_reuse::reuse_selected(&intent,self.address,self.parent,intent.ttl,op).await?
        };
        Ok((OpaqueReusedOriginal{_unproven:self,_verified:verified},public))
    }
}
