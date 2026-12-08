// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Selected original intent proof seam, not an admitted proof actor.
//! No permit constructor, CLI, parameter/material loader or RNG constructor.
use midnight_base_crypto::{rng::SplittableRng, time::Timestamp};
use midnight_compact_runtime::ledger::{ContractAddress, DefaultDB};
use midnight_ledger::{prove::Resolver as LedgerResolver,
    structure::{ContractAction, ContractCall, Intent, ProofMarker, ProofPreimageMarker, Signature}};
use midnight_onchain_runtime::{cost_model::INITIAL_COST_MODEL, ops::Op};
use midnight_proofs::poly::commitment::Params;
use midnight_transient_crypto::{commitment::{Pedersen, PedersenRandomness}, curve::Fr,
    proofs::{ParamsProver, ParamsProverProvider, Proof, ProofPreimage, ProvingProvider, Resolver, Zkir}};
use midnight_zkir::IrSource;
use rand::CryptoRng;
use sha2::{Digest,Sha256};
use std::{io::{self, Cursor}, sync::{Arc,Mutex}};
type Unproven = Intent<Signature,ProofPreimageMarker,PedersenRandomness,DefaultDB>;
pub(super) type ProvedOriginalIntent = Intent<Signature,ProofMarker,PedersenRandomness,DefaultDB>;
const RAW: &str = "f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
#[derive(Clone,Copy,PartialEq,Eq)]
pub(crate) enum OriginalProofError { Source, Parameters, Tracing, Shape, State, Check, Prove, Returned }

// No free constructor, conversion, Deserialize/Default, Clone/Debug or
// caller bool/digest factory. Existing GEN/READ auth cannot mint this type.
// The concrete authenticated worker below supplies an unforgeable loaded-role
// bundle bound to the same actual Go. Minting stays local to the consuming
// operation and never returns a free permit usable with another candidate.
pub(crate) struct OriginalIntentProofPermit {
    raw_ir: Vec<u8>,
    checked_params_k10: ParamsProver,
    closed_resolver: LedgerResolver,
    // Ordinary PUBLIC provenance, not a caller digest authentication shortcut.
    // Future private minting must authenticate and compare the entire real
    // original snapshot before constructing this permit, not merely this hash.
    original_read_snapshot_sha256: &'static str,
    _sealed: (),
}
struct OnlyK10 { params: ParamsProver }
impl ParamsProverProvider for OnlyK10 {
    async fn get_params(&self,k:u8)->io::Result<ParamsProver> {
        if k!=10 || self.params.as_ref().max_k()!=10 {
            return Err(io::Error::from(io::ErrorKind::PermissionDenied));
        }
        Ok(self.params.clone())
    }
}
struct Shared {
    checked: bool, callbacks: usize, finished: bool,
    checked_commitment: Option<Fr>, binding: Option<Fr>,
    check_skips: Vec<Option<usize>>, proved_skips: Vec<Option<usize>>,
}
struct OriginalProvider<R> {
    fresh_proof_rng:R, ir:Arc<IrSource>, params:Arc<OnlyK10>,
    resolver:Arc<LedgerResolver>, shared:Arc<Mutex<Shared>>,
}
fn active_profile(skips:&[Option<usize>])->bool {
    skips.len()==160 && skips.iter().all(Option::is_none)
}
fn no_tracing()->bool {
    tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>())
}
impl<R:CryptoRng+SplittableRng> ProvingProvider for OriginalProvider<R> {
    async fn check(&self,p:&ProofPreimage)->Result<Vec<Option<usize>>,anyhow::Error> {
        if !no_tracing() || p.key_location.0.as_ref()!="test" {
            return Err(anyhow::anyhow!("ORIGINAL_INTENT_PROOF_CHECK_SCOPE"));
        }
        let active=p.check(self.ir.as_ref())
            .map_err(|_|anyhow::anyhow!("ORIGINAL_INTENT_PROOF_CHECK"))?;
        let commitment=p.communications_commitment.as_ref().map(|pair|pair.0)
            .ok_or_else(||anyhow::anyhow!("ORIGINAL_INTENT_PROOF_PUBLIC_COMMITMENT"))?;
        let mut s=self.shared.lock().map_err(|_|anyhow::anyhow!("ORIGINAL_INTENT_PROOF_STATE"))?;
        if s.checked || !active_profile(&active) {
            return Err(anyhow::anyhow!("ORIGINAL_INTENT_PROOF_ACTIVE_PROFILE"));
        }
        s.checked=true; s.checked_commitment=Some(commitment); s.check_skips=active.clone();
        Ok(active)
    }
    async fn prove(self,p:&ProofPreimage,overwrite:Option<Fr>)->Result<Proof,anyhow::Error> {
        let binding=overwrite.ok_or_else(||anyhow::anyhow!("ORIGINAL_INTENT_SDK_BINDING_REQUIRED"))?;
        if !no_tracing() || p.key_location.0.as_ref()!="test" {
            return Err(anyhow::anyhow!("ORIGINAL_INTENT_PROOF_SCOPE"));
        }
        let commitment=p.communications_commitment.as_ref().map(|pair|pair.0)
            .ok_or_else(||anyhow::anyhow!("ORIGINAL_INTENT_PROOF_PUBLIC_COMMITMENT"))?;
        {
            let mut s=self.shared.lock().map_err(|_|anyhow::anyhow!("ORIGINAL_INTENT_PROOF_STATE"))?;
            if !s.checked || s.callbacks!=0 || s.checked_commitment!=Some(commitment) {
                return Err(anyhow::anyhow!("ORIGINAL_INTENT_PROOF_CALLBACK_ORDER"));
            }
            s.callbacks=1; s.binding=Some(binding);
        }
        // Released SDK v3 pattern (test_utilities.rs795-803): this clone is
        // private, never formatted/serialized/exposed. The SDK supplies binding.
        let mut private_preimage=p.clone(); private_preimage.binding_input=binding;
        let (proof,skips)=private_preimage.prove::<IrSource>(
            self.fresh_proof_rng,self.params.as_ref(),self.resolver.as_ref()).await
            .map_err(|_|anyhow::anyhow!("ORIGINAL_INTENT_GENUINE_PROOF"))?;
        let mut s=self.shared.lock().map_err(|_|anyhow::anyhow!("ORIGINAL_INTENT_PROOF_STATE"))?;
        if !active_profile(&skips) || skips!=s.check_skips {
            return Err(anyhow::anyhow!("ORIGINAL_INTENT_PROOF_SKIPS"));
        }
        s.proved_skips=skips; s.finished=true; Ok(proof)
    }
    fn split(&mut self)->Self {
        Self { fresh_proof_rng:self.fresh_proof_rng.split(),ir:Arc::clone(&self.ir),
            params:Arc::clone(&self.params),resolver:Arc::clone(&self.resolver),
            shared:Arc::clone(&self.shared) }
    }
    fn resolver(&self)->&impl Resolver { self.resolver.as_ref() }
}

// This DTO contains ONLY the actual returned proof-bearing PUBLIC call, its
// official statement and actual measured comparisons. No private proof preimage.
// Root may later bind/serialize this call through the official tagged codec for
// a separately admitted public-only verifier. No output writer is added here.
pub(crate) struct NormalizedOriginalProofPublic {
    pub(crate) call: ContractCall<ProofMarker,DefaultDB>,
    pub(crate) parent_binding: Pedersen,
    pub(crate) segment:u16, pub(crate) ttl:Timestamp,
    pub(crate) public_fields:Vec<Fr>, pub(crate) actual_skips:Vec<Option<usize>>,
    pub(crate) original_fields_equal_returned:bool,
    pub(crate) original_transcripts_equal_returned:bool,
    pub(crate) normalized_call_from_sdk_proof_result:bool,
    pub(crate) independently_vk_verified:bool,
    pub(crate) funded_transaction_complete:bool,
    pub(crate) canonical_original_read_reference_sha256: &'static str,
}

// Crate-internal; only the separate authenticated proof operation can mint
// and immediately consume its permit. GEN/READ grants cannot enter. RNG MUST be fresh proof
// randomness under a NEW authority, never the deterministic reconstruction RNG.
pub(super) async fn prove_selected<R:CryptoRng+SplittableRng>(
    original:&Unproven, expected_address:ContractAddress, expected_parent:Pedersen,
    expected_ttl:Timestamp, permit:OriginalIntentProofPermit, fresh_proof_rng:R,
)->Result<(ProvedOriginalIntent,NormalizedOriginalProofPublic),OriginalProofError> {
    if !no_tracing() { return Err(OriginalProofError::Tracing); }
    if permit.original_read_snapshot_sha256 != "ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6" {
        return Err(OriginalProofError::Source);
    }
    if original.dust_actions.is_some() || original.guaranteed_unshielded_offer.is_some()
        || original.fallible_unshielded_offer.is_some() || original.ttl!=expected_ttl {
        return Err(OriginalProofError::Shape);
    }
    let mut actions=original.actions.iter_deref();
    let Some(ContractAction::Call(before))=actions.next() else { return Err(OriginalProofError::Shape); };
    if actions.next().is_some() || before.address!=expected_address
        || before.entry_point.0.as_slice()!=b"test"
        || Pedersen::from(original.binding_commitment)!=expected_parent {
        return Err(OriginalProofError::Shape);
    }
    let mut operations=0usize;
    for transcript in [before.guaranteed_transcript.as_ref(),before.fallible_transcript.as_ref()]
        .into_iter().flatten() {
        for op in transcript.program.iter_deref() {
            if matches!(op,Op::Noop { .. }) { return Err(OriginalProofError::Shape); }
            operations=operations.checked_add(1).ok_or(OriginalProofError::Shape)?;
        }
    }
    if operations!=160 { return Err(OriginalProofError::Shape); }
    // These are ORIGINAL official inputs, used only for a later ACTUAL equality
    // observation. They are never supplied as the normalized proof statement.
    let original_fields=before.public_inputs(expected_parent).map_err(|_|OriginalProofError::Shape)?;
    if original_fields.len()!=468 { return Err(OriginalProofError::Shape); }
    if permit.raw_ir.len()!=15460 || format!("{:x}",Sha256::digest(&permit.raw_ir))!=RAW {
        return Err(OriginalProofError::Source);
    }
    let ir=IrSource::load(Cursor::new(&permit.raw_ir)).map_err(|_|OriginalProofError::Source)?;
    let model=ir.model();
    if ir.k()!=10 || model.k()!=10 || model.rows()!=545 { return Err(OriginalProofError::Source); }
    if permit.checked_params_k10.as_ref().max_k()!=10 { return Err(OriginalProofError::Parameters); }
    let shared=Arc::new(Mutex::new(Shared { checked:false,callbacks:0,finished:false,
        checked_commitment:None,binding:None,check_skips:Vec::new(),proved_skips:Vec::new() }));
    let provider=OriginalProvider { fresh_proof_rng,ir:Arc::new(ir),
        params:Arc::new(OnlyK10 { params:permit.checked_params_k10 }),
        resolver:Arc::new(permit.closed_resolver),shared:Arc::clone(&shared) };
    // Public official route, selected intent only. No Transaction::prove/Dust.
    let (segment,proved)=original.prove(1,provider,&INITIAL_COST_MODEL).await
        .map_err(|_|OriginalProofError::Prove)?;
    let s=shared.lock().map_err(|_|OriginalProofError::State)?;
    if !s.checked || s.callbacks!=1 || !s.finished || !active_profile(&s.proved_skips) {
        return Err(OriginalProofError::Check);
    }
    if segment!=1 || proved.dust_actions.is_some() || proved.guaranteed_unshielded_offer.is_some()
        || proved.fallible_unshielded_offer.is_some() || proved.ttl!=expected_ttl
        || Pedersen::from(proved.binding_commitment)!=expected_parent {
        return Err(OriginalProofError::Returned);
    }
    let mut returned=proved.actions.iter_deref();
    let Some(ContractAction::Call(call))=returned.next() else { return Err(OriginalProofError::Returned); };
    if returned.next().is_some() || call.address!=expected_address || call.entry_point.0.as_slice()!=b"test"
        || Some(call.communication_commitment)!=s.checked_commitment {
        return Err(OriginalProofError::Returned);
    }
    // Crucially: derive from the ACTUAL returned normalized proof-bearing call.
    let returned_parent:Pedersen=proved.binding_commitment.into();
    let fields=call.public_inputs(returned_parent).map_err(|_|OriginalProofError::Returned)?;
    if fields.len()!=468 || fields.first().copied()!=s.binding { return Err(OriginalProofError::Returned); }
    let dto=NormalizedOriginalProofPublic {
        call:(**call).clone(),parent_binding:returned_parent,segment,ttl:proved.ttl,
        original_fields_equal_returned:fields==original_fields,
        original_transcripts_equal_returned:before.guaranteed_transcript==call.guaranteed_transcript
            && before.fallible_transcript==call.fallible_transcript,
        public_fields:fields,actual_skips:s.proved_skips.clone(),
        normalized_call_from_sdk_proof_result:true,
        independently_vk_verified:false,funded_transaction_complete:false,
        canonical_original_read_reference_sha256:permit.original_read_snapshot_sha256,
    };
    drop(returned); drop(s);
    Ok((proved,dto))
}
#[cfg(test)] mod tests {
    use super::*;
    #[test] fn exact_original_skip_profile_refuses_suppression_or_wrong_length() {
        assert!(active_profile(&vec![None;160]));
        assert!(!active_profile(&vec![None;159])); assert!(!active_profile(&vec![None;161]));
        let mut skipped=vec![None;160];skipped[80]=Some(3);assert!(!active_profile(&skipped));
    }
}

/// Concrete authenticated consumption only: no caller preimage/provider/params
/// or free permit return. BoundProofRoles can only be made by the private new
/// proof executor after authenticating and loading the exact signed role tuple.
pub(crate) async fn prove_authenticated_matched<R:CryptoRng+SplittableRng>(
    matched:super::capture_core::OpaqueObservedOriginalMatch,
    auth:&super::proof_worker_admission::AuthenticatedProofGo,
    roles:super::worker_role_io::BoundProofRoles,fresh_proof_rng:R,
)->Result<(super::capture_core::OpaqueOriginalIntentProvedCandidate,super::capture_core::OriginalIntentProofPublic),OriginalProofError>{
    let (raw,params,resolver)=roles.consume_bound(auth).map_err(|_|OriginalProofError::Source)?;
    let permit=OriginalIntentProofPermit { raw_ir:raw,checked_params_k10:params,
        closed_resolver:resolver,original_read_snapshot_sha256:
            "ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6",_sealed:() };
    matched.consume_original_proof(permit,fresh_proof_rng).await
}
