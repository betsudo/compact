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

// Owned assembly confined to the NEW authenticated funded domain. Neither raw
// private transactions nor preimages cross a getter/callback boundary.
type FundedIntent=Intent<Signature,midnight_ledger::structure::ProofMarker,PedersenRandomness,DefaultDB>;
type FundedTransaction=Transaction<Signature,midnight_ledger::structure::ProofMarker,PedersenRandomness,DefaultDB>;
pub(crate)struct OpaqueFundedUnsealed{transaction:FundedTransaction,address:ContractAddress,parent:Pedersen,proof_refusal_policy:Option<super::funded_admission::ProofRefusalPolicy>}
impl OpaqueReusedOriginal{
 pub(super)async fn prove_auxiliary_funded(self,auth:&super::funded_admission::AuthenticatedFundedGo,
 provider:super::funded_transition::DustOnlyProvider)->Result<OpaqueFundedUnsealed,super::funded_transition::Error>{
  use super::funded_transition::{Error,exact_aux_shape,no_tracing};
  if !no_tracing(){return Err(Error::Tracing);}super::funded_admission::revalidate_for_view(auth).map_err(|_|Error::Scope)?;
  let before=self._unproven.original_public_transcripts().map_err(|_|Error::Shape)?;
  if before.auxiliary.spend_public_fields.len()!=1||!before.auxiliary.registrations_absent{return Err(Error::Shape);}
  let(segment,aux)={let Transaction::Standard(tx)=&self._unproven.transaction else{return Err(Error::Shape);};
   let a=tx.intents.get(&DUST_SEGMENT).ok_or(Error::Shape)?;let d=a.dust_actions.as_ref().ok_or(Error::Shape)?;
   if !exact_aux_shape(a.actions.iter_deref().count(),d.spends.iter_deref().count(),d.registrations.iter_deref().count(),
    a.guaranteed_unshielded_offer.is_some()||a.fallible_unshielded_offer.is_some(),DUST_SEGMENT)
    ||a.ttl!=self._unproven.ledger_time||d.ctime!=self._unproven.ledger_time{return Err(Error::Shape);}
   let counter=provider.counter();
   let result=a.prove(DUST_SEGMENT,provider,&midnight_onchain_runtime::cost_model::INITIAL_COST_MODEL).await.map_err(|_|Error::Dust)?;
   if *counter.lock().map_err(|_|Error::State)?!=1{return Err(Error::State);}result};
  if segment!=DUST_SEGMENT||Pedersen::from(aux.binding_commitment)!=before.auxiliary.parent_binding||aux.ttl!=before.auxiliary.ttl{return Err(Error::Shape);}
  let d=aux.dust_actions.as_ref().ok_or(Error::Shape)?;
  if !exact_aux_shape(aux.actions.iter_deref().count(),d.spends.iter_deref().count(),d.registrations.iter_deref().count(),
   aux.guaranteed_unshielded_offer.is_some()||aux.fallible_unshielded_offer.is_some(),segment)||d.ctime!=before.auxiliary.ctime{return Err(Error::Shape);}
  let fields:Vec<_>=d.spends.iter_deref().map(|s|s.field_vec()).collect();
  if fields!=before.auxiliary.spend_public_fields{return Err(Error::Shape);}
  self._verified.assemble_funded(self._unproven,aux,auth)
 }
}
impl FrozenOriginalCall{
 pub(super)fn assemble_funded(self,original:FundedIntent,aux:FundedIntent,auth:&super::funded_admission::AuthenticatedFundedGo)
 ->Result<OpaqueFundedUnsealed,super::funded_transition::Error>{
  use super::funded_transition::Error;
  super::funded_admission::revalidate_for_view(auth).map_err(|_|Error::Scope)?;
  let Transaction::Standard(tx)=self.transaction else{return Err(Error::Shape);};
  if tx.network_id!="local-test"||tx.intents.size()!=2||tx.guaranteed_coins.is_some()||!tx.fallible_coins.is_empty()
   ||original.ttl.to_secs()!=auth.terms().expected_ttl||Pedersen::from(original.binding_commitment)!=self.parent
   ||original.dust_actions.is_some()||original.guaranteed_unshielded_offer.is_some()||original.fallible_unshielded_offer.is_some(){return Err(Error::Shape);}
  // Preserve aggregate private randomness from the SDK-balanced transaction.
  // Never recreate it via Intent::empty/from_intents or a marker cast.
  let intents=HashMap::new().insert(CALL_SEGMENT,original).insert(DUST_SEGMENT,aux);
  let transaction=Transaction::Standard(midnight_ledger::structure::StandardTransaction{
   network_id:tx.network_id,intents,guaranteed_coins:None,fallible_coins:HashMap::new(),binding_randomness:tx.binding_randomness});
  Ok(OpaqueFundedUnsealed{transaction,address:self.address,parent:self.parent,proof_refusal_policy:auth.proof_refusal_policy().cloned()})
 }
}
impl OpaqueFundedUnsealed{
 pub(super)fn seal_apply_replay(self,mut state:TestState<DefaultDB>,before:midnight_storage::arena::ArenaHash<<DefaultDB as midnight_storage::db::DB>::Hasher>,
 time:Timestamp,rng:rand::rngs::StdRng)->Result<super::funded_transition::FundedPublic,super::funded_transition::Error>{
  use super::funded_transition::{Error,FundedPublic,ProofRefusalPublic,no_tracing};
  use midnight_ledger::{verify::{WellFormedStrictness,ProofVerificationMode},semantics::TransactionResult,error::{MalformedTransaction,TransactionInvalid,TransactionApplicationError}};
  if !no_tracing(){return Err(Error::Tracing);}if state.debug_print||state.ledger.state_hash()!=before||state.time!=time{return Err(Error::State);}
  let Transaction::Standard(tx)=&self.transaction else{return Err(Error::Shape);};
  let i=tx.intents.get(&CALL_SEGMENT).ok_or(Error::Shape)?;let aux=tx.intents.get(&DUST_SEGMENT).ok_or(Error::Shape)?;
  let original_parent:Pedersen=i.binding_commitment.into();let aux_parent:Pedersen=aux.binding_commitment.into();
  if original_parent!=self.parent{return Err(Error::Shape);}
  let mut acts=i.actions.iter_deref();let Some(ContractAction::Call(call))=acts.next()else{return Err(Error::Shape);};
  if acts.next().is_some()||call.address!=self.address||call.entry_point.0.as_slice()!=b"test"{return Err(Error::Shape);}
  let original_fields=call.public_inputs(original_parent).map_err(|_|Error::Shape)?;
  let original_proof=call.proof.clone();let g=call.guaranteed_transcript.clone();let f=call.fallible_transcript.clone();drop(acts);
  let sealed=self.transaction.seal(rng);
  let Transaction::Standard(sealed_tx)=&sealed else{return Err(Error::Seal);};
  let si=sealed_tx.intents.get(&CALL_SEGMENT).ok_or(Error::Seal)?;let sa=sealed_tx.intents.get(&DUST_SEGMENT).ok_or(Error::Seal)?;
  if Pedersen::from(si.binding_commitment.clone())!=original_parent||Pedersen::from(sa.binding_commitment.clone())!=aux_parent||si.ttl!=i.ttl||sa.ttl!=aux.ttl{return Err(Error::Seal);}
  let mut acts=si.actions.iter_deref();let Some(ContractAction::Call(sc))=acts.next()else{return Err(Error::Seal);};
  if acts.next().is_some()||sc.address!=self.address||sc.entry_point.0.as_slice()!=b"test"||sc.proof!=original_proof
   ||sc.guaranteed_transcript!=g||sc.fallible_transcript!=f||sc.public_inputs(original_parent).map_err(|_|Error::Seal)?!=original_fields{return Err(Error::Seal);}
  let strict=WellFormedStrictness::default();
  if !strict.enforce_balancing||!strict.verify_native_proofs||!strict.verify_contract_proofs||!strict.verify_signatures
   ||!strict.enforce_limits||!matches!(strict.proof_verification_mode,ProofVerificationMode::Real){return Err(Error::Strict);}
  // Official fixed embedded current+legacy14 verifiers are separately admitted
  // as immutable SDK-baseline lineages; no runtime resolver/parameter fallback.
  let context=state.context();
  // Adapter-owned counters increment immediately before each top-level API
  // invocation. These do not measure the SDK's internal verifier/kernel calls.
  let mut default_well_formed_calls=0u8;let mut ledger_apply_calls=0u8;
  default_well_formed_calls+=1;
  let verified=sealed.well_formed(&state.ledger,strict,time).map_err(|_|Error::Strict)?;
  if self.proof_refusal_policy.is_some(){
   use midnight_ledger::structure::{StandardTransaction,ProofVersioned};
   use midnight_storage::storage::Sp;
   use super::funded_transition::one_bit_payload;
   // Fixed two-intent sealed shape. Clone only the selected public intent/call
   // or spend; never clone/export/serialize the private holder or whole tx.
   if sealed_tx.intents.size()!=2||sealed_tx.guaranteed_coins.is_some()||!sealed_tx.fallible_coins.is_empty()
    ||si.dust_actions.is_some()||si.guaranteed_unshielded_offer.is_some()||si.fallible_unshielded_offer.is_some()
    ||sa.guaranteed_unshielded_offer.is_some()||sa.fallible_unshielded_offer.is_some(){return Err(Error::Shape);}
   let dust=sa.dust_actions.as_ref().ok_or(Error::Shape)?;
   if !super::funded_transition::exact_aux_shape(sa.actions.iter_deref().count(),dust.spends.iter_deref().count(),
    dust.registrations.iter_deref().count(),false,DUST_SEGMENT)||dust.ctime!=time||sa.ttl!=time{return Err(Error::Shape);}
   // ONE bit in the retained CALL V3 payload, length/version unchanged. The
   // intact sealed transaction remains the source of the later Dust variant.
   let mut call=(**sc).clone();
   let ProofVersioned::V3(payload)=&mut call.proof else{return Err(Error::Shape);};
   payload.0=one_bit_payload(&payload.0)?;
   let mut call_intent=(*si).clone();call_intent.actions=vec![ContractAction::Call(Sp::new(call))].into();
   let call_variant=Transaction::Standard(StandardTransaction{
    network_id:sealed_tx.network_id.clone(),intents:sealed_tx.intents.clone().insert(CALL_SEGMENT,call_intent),
    guaranteed_coins:None,fallible_coins:HashMap::new(),binding_randomness:sealed_tx.binding_randomness});
   // A compiled SDK proof-verifying no-op returns Ok and therefore fails
   // closed here. No alternate strictness, reseal or second bit is attempted.
   default_well_formed_calls+=1;
   if !matches!(call_variant.well_formed(&state.ledger,WellFormedStrictness::default(),time),
    Err(MalformedTransaction::InvalidProof(_))){return Err(Error::OriginalProofRefusal);}
   if state.ledger.state_hash()!=before{return Err(Error::State);}
   let spend=dust.spends.iter_deref().next().ok_or(Error::Shape)?;
   let mut changed_spend=(*spend).clone();changed_spend.proof.0=one_bit_payload(&changed_spend.proof.0)?;
   let mut changed_dust=(**dust).clone();changed_dust.spends=vec![changed_spend].into();
   let mut dust_intent=(*sa).clone();dust_intent.dust_actions=Some(Sp::new(changed_dust));
   let dust_variant=Transaction::Standard(StandardTransaction{
    network_id:sealed_tx.network_id.clone(),intents:sealed_tx.intents.clone().insert(DUST_SEGMENT,dust_intent),
    guaranteed_coins:None,fallible_coins:HashMap::new(),binding_randomness:sealed_tx.binding_randomness});
   default_well_formed_calls+=1;
   match dust_variant.well_formed(&state.ledger,WellFormedStrictness::default(),time){
    Err(MalformedTransaction::InvalidDustSpendProof{declared_time,dust_spend})
     if declared_time==dust.ctime&&dust_spend.v_fee==spend.v_fee&&dust_spend.old_nullifier==spend.old_nullifier
      &&dust_spend.new_commitment==spend.new_commitment=>{},_=>return Err(Error::DustProofRefusal),
   }
   if state.ledger.state_hash()!=before{return Err(Error::State);}
  }
  // Retain and apply the SAME original positive VerifiedTransaction only after
  // both typed refusals. Neither corrupted variant reaches ledger.apply.
  ledger_apply_calls+=1;
  let(post,result)=state.ledger.apply(&verified,&context);
  if !matches!(result,TransactionResult::Success(_)){return Err(Error::Application);}
  state.ledger=post;let committed=state.ledger.state_hash();
  // SAME VerifiedTransaction object on committed POSTstate; no second
  // well_formed call or same-prestate determinism test substitutes for replay.
  ledger_apply_calls+=1;
  let(replayed,refusal)=state.ledger.apply(&verified,&context);
  if !matches!(refusal,TransactionResult::Failure(TransactionInvalid::ReplayProtectionViolation(TransactionApplicationError::IntentAlreadyExists)))
   ||replayed.state_hash()!=committed{return Err(Error::Replay);}
  // Create the public record only after BOTH observed apply invocations and
  // their success/replay conditions. v1 still omits this field entirely.
  let proof_refusals=if self.proof_refusal_policy.is_some(){
   if default_well_formed_calls!=3||ledger_apply_calls!=2{return Err(Error::State);}
   // Internal verifier call-site bound remains Source-derived: 2 + 1 + 2.
   Some(ProofRefusalPublic{original_call_invalid_proof:true,native_dust_invalid_spend_proof:true,
    dust_error_time_and_public_fields_match:true,variants:2,bits_changed_per_variant:1,default_well_formed_calls,
    ledger_apply_calls,default_proof_verifier_callsite_upper_bound:5,internal_verifier_counter_measured:false,
    both_before_positive_application:true,pre_ledger_root_unchanged:true})
  }else{if default_well_formed_calls!=1||ledger_apply_calls!=2{return Err(Error::State);}None};
  Ok(FundedPublic{proof_refusals,post_ledger_root:format!("{:?}",committed),replay_ledger_root:format!("{:?}",replayed.state_hash()),auxiliary_segment:DUST_SEGMENT,
   actual_native_proofs:1,original_proof_generations:0,original_normalized_and_payload_preserved:true,both_sealed_parent_commitments_preserved:true,
   default_strictness_all_five_true:true,default_proof_verification_real:true,full_application_success:true,committed_before_replay:true,
   same_verified_transaction_replayed:true,exact_intent_already_exists:true,replay_post_root_unchanged:true,whole_transaction_prove_called:false,
   reported_worker_os_rng_calls:3,signing_entropy_bytes:32,proof_entropy_bytes:32,seal_entropy_bytes:32,kernel_rng_calls_measured:false,
   private_tx_explicit_serialization_hash_or_output:false,chain_attestation:false,native_linux_ci:false,held_entrypoint_or_two_contract_credit:false,qualified:false})
 }
}
