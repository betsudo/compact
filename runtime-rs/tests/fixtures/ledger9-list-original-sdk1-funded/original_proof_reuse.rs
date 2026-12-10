// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Only the new authenticated reuse actor can supply an operation. No proving
//! algorithm/provider/RNG is available here; SDK .prove only normalizes/attaches
//! the one retained proof. Pending SDK output cannot escape before real verify.
use super::{genuine_reuse_admission::{AuthenticatedReuseGo,ReuseTerms},
 canonical_original_snapshot::{self,CanonicalOriginalSnapshot,RequiredTranscript,AuxiliaryPublic},
 capture_core::{OpaqueSignedOriginalMatch,SignedOriginalParityPublic,OpaqueGenuineVerifiedReuse},
 worker_role_io::BoundReuseRoles,checked_original_params::decode_fixed_original_k10};
use midnight_base_crypto::time::Timestamp;
use midnight_compact_runtime::ledger::{DefaultDB,ContractAddress,contract_address_bytes};
use midnight_ledger::{structure::{Intent,Signature,ProofMarker,ProofPreimageMarker,ContractAction,ProofVersioned},prove::Resolver as LedgerResolver};
use midnight_serialize::{Tagged,peek_tag,tagged_deserialize,tagged_serialize};
use midnight_transient_crypto::{commitment::{Pedersen,PedersenRandomness},curve::Fr,
 proofs::{Proof,ProofPreimage,ProvingProvider,ParamsVerifier,VerifierKey,Zkir}};
use midnight_zkir::IrSource;
use serde::{Serialize,Deserialize};
use std::{io::Cursor,sync::{Arc,Mutex}};
type Unproven=Intent<Signature,ProofPreimageMarker,PedersenRandomness,DefaultDB>;
type Proved=Intent<Signature,ProofMarker,PedersenRandomness,DefaultDB>;
type PublicIntent=Intent<Signature,ProofMarker,Pedersen,DefaultDB>;
#[derive(Clone,Copy,PartialEq,Eq)] pub(crate) enum Error{Material,Shape,State,Check,Attach,Verify,Tracing}
fn no_tracing()->bool{tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>())}
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct Artifact{basename:String,sha256:String,bytes:u64}
// All47 exact producer fields, including explicitly present null transcripts.
// Deserialize ORIGINAL bytes after duplicate checking: StateValue is tag-first.
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct ProducerPublic{
    schema:String,status:String,operation_id:String,admission_sha256:String,
    source_head:String,core_sha256:String,full_source_manifest_sha256:String,normal_elf_sha256:String,
    original_fixture_sha256:String,raw_ir_sha256:String,sdk_matrix_sha256:String,
    canonical_read_sha256:String,prior_capture_sha256:String,read_qualification_sha256:String,
    fresh_keygen_qualification_sha256:String,parameter_family_qualification_sha256:String,
    parameter_sha256:String,verifier_sha256:String,before_ledger_root:String,ledger_time:u64,
    sdk_ir_k:u8,model_k:u8,model_rows:usize,generic_proof_policy_cap:u8,
    full_original_match:bool,original_snapshot:CanonicalOriginalSnapshot,
    normalized_fields_le32:Vec<Vec<u8>>,actual_skips:Vec<Option<usize>>,
    normalized_guaranteed_transcript:RequiredTranscript,normalized_fallible_transcript:RequiredTranscript,
    normalized_statement_from_returned_sdk_call:bool,
    original_fields_equal_returned:bool,original_transcripts_equal_returned:bool,
    public_intent_artifact:Artifact,public_binding_marker:String,ledger_ready_intent:bool,
    reported_worker_os_rng_calls:u8,kernel_rng_calls_measured:bool,private_body_hash_log_archive:bool,
    authenticated_proof_admission:bool,context_authenticated:bool,proof_generated:bool,
    independently_vk_verified:bool,dust_proof_generated:bool,funded_original_application:bool,
    replay_qualified:bool,qualified:bool,
}
fn profile(p:&ProducerPublic,t:&super::reuse_binding::ReuseBindingView<'_>)->Result<(),Error>{
    if p.schema!="original-list-sdk1-original-intent-proof-public/v1"
        ||p.status!="ORIGINAL_PROOF_PUBLIC_COMMITMENT_MARKER_UNSEALED_NOT_INDEPENDENTLY_VERIFIED"
        ||p.operation_id!=t.producer.operation_id||p.admission_sha256!=t.producer.admission_sha256
        ||p.source_head!=t.producer.source_head||p.core_sha256!=t.producer.core_sha256
        ||p.full_source_manifest_sha256!=t.producer.full_source_manifest_sha256||p.normal_elf_sha256!=t.producer.normal_elf_sha256
        ||p.original_fixture_sha256!="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
        ||p.raw_ir_sha256!="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381"
        ||p.sdk_matrix_sha256!=t.sdk_matrix_sha256||p.canonical_read_sha256!=t.canonical_read_sha256
        ||p.prior_capture_sha256!=t.prior_capture_sha256||p.read_qualification_sha256!=t.producer.read_qualification_sha256
        ||p.fresh_keygen_qualification_sha256!=t.materials.fresh_keygen_evidence_sha256
        ||p.parameter_family_qualification_sha256!=t.parameter_family_qualification_sha256
        ||p.parameter_sha256!=t.parameters.sha256||p.verifier_sha256!=t.materials.verifier_sha256
        ||p.before_ledger_root!=p.original_snapshot.before_ledger_root||p.ledger_time!=p.original_snapshot.ledger_time
        ||p.sdk_ir_k!=10||p.model_k!=10||p.model_rows!=545||p.generic_proof_policy_cap!=8
        ||!p.full_original_match||!p.normalized_statement_from_returned_sdk_call
        ||p.normalized_fields_le32.len()!=468||p.actual_skips.len()!=160||p.actual_skips.iter().any(Option::is_some)
        ||p.actual_skips!=p.original_snapshot.actual_check_skips
        ||p.public_intent_artifact.basename!=t.produced.intent.basename
        ||p.public_intent_artifact.sha256!=t.produced.intent_sha256||p.public_intent_artifact.bytes!=t.produced.intent.bytes
        ||p.public_binding_marker!="Pedersen"||p.ledger_ready_intent||p.reported_worker_os_rng_calls!=1
        ||p.kernel_rng_calls_measured||p.private_body_hash_log_archive||!p.authenticated_proof_admission
        ||p.context_authenticated||!p.proof_generated||p.independently_vk_verified||p.dust_proof_generated
        ||p.funded_original_application||p.replay_qualified||p.qualified{return Err(Error::Material);}Ok(())
}
fn fields(raw:&[Vec<u8>])->Result<Vec<Fr>,Error>{
    if raw.len()!=468{return Err(Error::Material);}
    raw.iter().map(|b|{if b.len()!=32{return Err(Error::Material);}let f=Fr::from_le_bytes(b).ok_or(Error::Material)?;
        if f.as_le_bytes()!=*b{return Err(Error::Material);}Ok(f)}).collect()
}
fn public_intent(bytes:&[u8])->Result<PublicIntent,Error>{
    if bytes.len()!=4798{return Err(Error::Material);}
    let mut c=Cursor::new(bytes);
    if peek_tag(&mut c).map_err(|_|Error::Material)?!=<PublicIntent as Tagged>::tag().as_ref(){return Err(Error::Material);}
    let intent:PublicIntent=tagged_deserialize(&mut c).map_err(|_|Error::Material)?;
    if c.position()!=bytes.len()as u64{return Err(Error::Material);}
    let mut b=vec![0u8;bytes.len()];let n={let mut w=Cursor::new(b.as_mut_slice());tagged_serialize(&intent,&mut w).map_err(|_|Error::Material)?;w.position()};
    if n!=bytes.len()as u64||b!=bytes{return Err(Error::Material);}Ok(intent)
}
// Only this private helper can wrap the SAME immutable full checked buffer.
// ParamsVerifier::read internally uses RawBytesUnchecked; it never receives
// arbitrary/new bytes or a static/default parameter source in this worker.
fn checked_verifier_params(bytes:&[u8])->Result<ParamsVerifier,Error>{
    let _fully_checked=decode_fixed_original_k10(bytes).map_err(|_|Error::Material)?;
    let mut c=Cursor::new(bytes);let p=ParamsVerifier::read(&mut c).map_err(|_|Error::Material)?;
    if c.position()!=bytes.len()as u64{return Err(Error::Material);}Ok(p)
}

#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct ReferenceStage{phase:String,ledger_root:String,time:u64,night_utxos:usize,dust_utxos:usize,dust_balance:u128}
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
pub(crate) struct GenuineReference{schema:String,status:String,operation_id:String,admission_sha256:String,
    source_head:String,core_sha256:String,full_source_manifest_sha256:String,normal_elf_sha256:String,
    first_capture_sha256:String,canonical_read_sha256:String,origin_capture_qualification_sha256:String,
    actual_original_call_parent_tagged_bytes:Vec<u8>,

    public_bootstrap_stages:Vec<ReferenceStage>,
    five_public_stages_equal:bool,next_32_private_rng_samples_equal:bool,
    genuine_registration_signature_verified:bool,genuine_reward_signature_verified:bool,
    wrong_registration_message_refused:bool,wrong_reward_message_refused:bool,
    exact_registration_signing_key_shapes_checked:bool,registration_balancing_exception:bool,
    reward_default_strictness:bool,complete19_and468_and160_and_call_parent_match:bool,
    original_public_snapshot_complete:bool,sdk_normalized_checked_instance_obtained:bool,
    whole_tx_equality_to_first_generation:bool,reported_worker_os_rng_calls:u8,signing_entropy_bytes:u8,
    signing_only_entropy:bool,live_construction_rng_split_for_signing:bool,kernel_rng_calls_measured:bool,
    private_body_readonly:bool,private_body_hash_log_or_archive:bool,context_authenticated_for_this_parity_only:bool,
    proof_parameters_admitted:bool,proof_generated:bool,proof_attached:bool,dust_proof:bool,
    funded_original_application:bool,replay_qualified:bool,chain_attestation:bool,qualified:bool,

    pub(crate) before_ledger_root:String, pub(crate) ledger_time:u64,
    pub(crate) raw_ir_sha256:String, pub(crate) sdk_ir_k:u8, pub(crate) model_k:u8,
    pub(crate) model_rows_excluding_custom_gates_and_lookups:usize,
    pub(crate) generic_proof_policy_cap:u8,
    pub(crate) binding_input_le32:Vec<u8>, pub(crate) communications_commitment_le32:Vec<u8>,
    pub(crate) address:Vec<u8>, pub(crate) segment:u16,
    pub(crate) operation_counts:(usize,usize,usize), pub(crate) public_field_count:usize,
    pub(crate) original_public_fields_le32:Vec<Vec<u8>>,
    pub(crate) actual_check_skips:Vec<Option<usize>>,
    pub(crate) guaranteed_original_transcript:RequiredTranscript,
    pub(crate) fallible_original_transcript:RequiredTranscript,
    pub(crate) call_ttl:u64, pub(crate) auxiliary_dust_public:AuxiliaryPublic,}
impl GenuineReference{
 fn canonical(&self)->CanonicalOriginalSnapshot{CanonicalOriginalSnapshot{before_ledger_root:self.before_ledger_root.clone(),ledger_time:self.ledger_time.clone(),raw_ir_sha256:self.raw_ir_sha256.clone(),sdk_ir_k:self.sdk_ir_k.clone(),model_k:self.model_k.clone(),model_rows_excluding_custom_gates_and_lookups:self.model_rows_excluding_custom_gates_and_lookups.clone(),generic_proof_policy_cap:self.generic_proof_policy_cap.clone(),binding_input_le32:self.binding_input_le32.clone(),communications_commitment_le32:self.communications_commitment_le32.clone(),address:self.address.clone(),segment:self.segment.clone(),operation_counts:self.operation_counts.clone(),public_field_count:self.public_field_count.clone(),original_public_fields_le32:self.original_public_fields_le32.clone(),actual_check_skips:self.actual_check_skips.clone(),guaranteed_original_transcript:self.guaranteed_original_transcript.clone(),fallible_original_transcript:self.fallible_original_transcript.clone(),call_ttl:self.call_ttl.clone(),auxiliary_dust_public:self.auxiliary_dust_public.clone()}}
 pub(crate) fn parse(raw:&[u8])->Result<Self,Error>{
  if raw.len()!=49507{return Err(Error::Material);}
  if format!("{:x}",sha2::Sha256::digest(raw))!="f9efcf77377cf10616e67ca08087c2a9b12bd660daa134ea27028398a6af7d23"{return Err(Error::Material);}
  let p:Self=canonical_original_snapshot::strict_public_json(raw,65536).map_err(|_|Error::Material)?;
  if p.schema!="original-list-sdk1-genuine-saved-original-parity/v1"||p.status!="GENUINE_SIGNED_PREFIX_AND_COMPLETE_ORIGINAL_PARITY_ONLY"
   ||p.operation_id!="original-list-sdk1-genuine-parity-saved-20261208-v2"
   ||p.admission_sha256!="87dca27fe271bbaee0c5b28c2e6b76e3eea50a7e9777fea202346baaf8e5fca6"
   ||p.source_head!="6791410ebc3c282487f176a64b55241f8d3d81d1"||p.core_sha256!="0e3e5c59b10430ccbfe842f7cdbe6a66985ab8f5cf19997c066fe119c7686acb"
   ||p.full_source_manifest_sha256!="5d596214c4e63aea6a9e7e94f9f67e61281f2d7c962b5beff20a9b31cdf5f8bc"
   ||p.normal_elf_sha256!="b2473132b3d176c963c93606912f9f93a8026e5a4a4efa000202dfd925fccb10"
   ||p.first_capture_sha256!="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c"
   ||p.canonical_read_sha256!="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6"
   ||p.origin_capture_qualification_sha256!="c6ac3ec98f2e15e543a1825bca13a55202ab64a15ddd017ce935e580d287515e"
   ||!p.five_public_stages_equal||!p.next_32_private_rng_samples_equal||!p.genuine_registration_signature_verified
   ||!p.genuine_reward_signature_verified||!p.wrong_registration_message_refused||!p.wrong_reward_message_refused
   ||!p.exact_registration_signing_key_shapes_checked||!p.registration_balancing_exception||!p.reward_default_strictness
   ||!p.complete19_and468_and160_and_call_parent_match||!p.original_public_snapshot_complete
   ||p.sdk_normalized_checked_instance_obtained||p.whole_tx_equality_to_first_generation||p.reported_worker_os_rng_calls!=1
   ||p.signing_entropy_bytes!=32||!p.signing_only_entropy||p.live_construction_rng_split_for_signing||p.kernel_rng_calls_measured
   ||!p.private_body_readonly||p.private_body_hash_log_or_archive||!p.context_authenticated_for_this_parity_only
   ||p.proof_parameters_admitted||p.proof_generated||p.proof_attached||p.dust_proof||p.funded_original_application
   ||p.replay_qualified||p.chain_attestation||p.qualified{return Err(Error::Material);}Ok(p)
 }
 pub(crate)fn bind_terms(&self,t:&ReuseTerms)->Result<(),Error>{
  if self.address!=t.expected_address||self.segment!=t.segment||self.call_ttl!=t.expected_ttl
   ||self.actual_original_call_parent_tagged_bytes!=t.expected_parent_tagged{return Err(Error::Shape);}Ok(())
 }
 pub(crate)fn bind_funded_terms(&self,t:&super::funded_admission::FundedTerms)->Result<(),Error>{
  if self.address!=t.expected_address||self.segment!=t.segment||self.call_ttl!=t.expected_ttl
   ||self.actual_original_call_parent_tagged_bytes!=t.expected_parent_tagged{return Err(Error::Shape);}Ok(())
 }

 fn compare(&self,p:&SignedOriginalParityPublic)->Result<(),Error>{
  if self.canonical()!=p.canonical||self.actual_original_call_parent_tagged_bytes!=p.actual_original_call_parent_tagged_bytes
   ||self.public_bootstrap_stages.len()!=5||p.stages.len()!=5{return Err(Error::Shape);}
  for((a,b),phase)in self.public_bootstrap_stages.iter().zip(&p.stages).zip(["initial","registration","distribution","claim","mature"]){
   if a.phase!=phase||b.phase!=phase||a.ledger_root!=b.ledger_root||a.time!=b.time||a.night_utxos!=b.night_utxos
    ||a.dust_utxos!=b.dust_utxos||a.dust_balance!=b.dust_balance{return Err(Error::Shape);}
  }Ok(())
 }
}

use sha2::Digest;
pub(crate) struct ReuseInputs{intent:PublicIntent,producer:ProducerPublic,params:ParamsVerifier}
pub(crate) fn decode_public_inputs(intent:&[u8],producer:&[u8],params:&[u8],t:&super::reuse_binding::ReuseBindingView<'_>)->Result<ReuseInputs,Error>{
 if intent.len()!=4798||producer.is_empty()||producer.len()>262144||params.len()!=196996{return Err(Error::Material);}
 let p:ProducerPublic=canonical_original_snapshot::strict_public_json(producer,262144).map_err(|_|Error::Material)?;profile(&p,t)?;
 let intent=public_intent(intent)?;
 if intent.dust_actions.is_some()||intent.guaranteed_unshielded_offer.is_some()||intent.fallible_unshielded_offer.is_some()
  ||intent.ttl.to_secs()!=t.expected_ttl{return Err(Error::Shape);}
 let mut parent=[0u8;1024];let n={let mut w=Cursor::new(parent.as_mut_slice());tagged_serialize(&intent.binding_commitment,&mut w).map_err(|_|Error::Shape)?;w.position()as usize};
 if n==0||n>parent.len()||&parent[..n]!=t.expected_parent_tagged.as_slice(){return Err(Error::Shape);}
 let mut a=intent.actions.iter_deref();let Some(ContractAction::Call(c))=a.next()else{return Err(Error::Shape);};
 if a.next().is_some()||contract_address_bytes(&c.address).0.as_slice()!=t.expected_address.as_slice()||c.entry_point.0.as_slice()!=b"test"{return Err(Error::Shape);}
 if !matches!(&c.proof,ProofVersioned::V3(p)if !p.0.is_empty())||c.public_inputs(intent.binding_commitment).map_err(|_|Error::Shape)?!=fields(&p.normalized_fields_le32)?{return Err(Error::Shape);}
 let params=checked_verifier_params(params)?;drop(a);
 Ok(ReuseInputs{intent,producer:p,params})
}
// Constructor private: only authenticated actual-role consumption below can mint.
pub(crate) struct OriginalReuseOperation{raw:Vec<u8>,resolver:LedgerResolver,vk:VerifierKey,inputs:ReuseInputs,reference:GenuineReference}
impl OriginalReuseOperation{
 pub(super)fn compare_observed(&self,p:&SignedOriginalParityPublic)->Result<(),Error>{
  self.reference.compare(p)?;
  if self.inputs.producer.original_snapshot!=p.canonical{return Err(Error::Shape);}Ok(())
 }
}
pub(crate)async fn reuse_authenticated(m:OpaqueSignedOriginalMatch,auth:&AuthenticatedReuseGo,roles:BoundReuseRoles)
 ->Result<(OpaqueGenuineVerifiedReuse,ReusePublic),Error>{
 let view=super::reuse_binding::ReuseBindingView::from_reuse(auth).map_err(|_|Error::State)?;
 let (raw,resolver,vk,inputs)=roles.consume_bound(auth).map_err(|_|Error::State)?;
 reuse_common(m,&view,raw,resolver,vk,inputs).await
}
// Distinct typed parent; no old grant is converted or scope widened.
pub(crate)async fn reuse_authenticated_funded(m:OpaqueSignedOriginalMatch,
 auth:&super::funded_admission::AuthenticatedFundedGo,roles:super::worker_role_io::BoundFundedReuseRoles)
 ->Result<(OpaqueGenuineVerifiedReuse,ReusePublic),Error>{
 let view=super::reuse_binding::ReuseBindingView::from_funded(auth).map_err(|_|Error::State)?;
 let (raw,resolver,vk,inputs)=roles.consume_bound(auth).map_err(|_|Error::State)?;
 reuse_common(m,&view,raw,resolver,vk,inputs).await
}
async fn reuse_common(m:OpaqueSignedOriginalMatch,view:&super::reuse_binding::ReuseBindingView<'_>,
 raw:Vec<u8>,resolver:LedgerResolver,vk:VerifierKey,inputs:ReuseInputs)
 ->Result<(OpaqueGenuineVerifiedReuse,ReusePublic),Error>{
 let reference=GenuineReference::parse(view.parity_bytes())?;
 let op=OriginalReuseOperation{raw,resolver,vk,inputs,reference};m.consume_original_reuse(op).await
}

struct CallbackState{checked:bool,callbacks:usize,commitment:Option<Fr>,binding:Option<Fr>,skips:Vec<Option<usize>>,proof:Option<Proof>}
struct ReuseOnlyProvider{ir:Arc<IrSource>,resolver:Arc<LedgerResolver>,state:Arc<Mutex<CallbackState>>}
fn active(skips:&[Option<usize>])->bool{skips.len()==160&&skips.iter().all(Option::is_none)}
// Public shape only: not an authentication/permission or proof constructor.
fn callback_shape(checked:bool,callbacks:usize,expected:Option<Fr>,observed:Fr,proof_present:bool)->bool{
 checked&&callbacks==0&&expected==Some(observed)&&proof_present
}
fn callback_allowed(s:&CallbackState,c:Fr)->bool{
 callback_shape(s.checked,s.callbacks,s.commitment,c,s.proof.is_some())
}
impl ProvingProvider for ReuseOnlyProvider{
 async fn check(&self,p:&ProofPreimage)->Result<Vec<Option<usize>>,anyhow::Error>{
  if !no_tracing()||p.key_location.0.as_ref()!="test"{return Err(anyhow::anyhow!("REUSE_CHECK_SCOPE"));}
  let skips=p.check(self.ir.as_ref()).map_err(|_|anyhow::anyhow!("REUSE_CHECK"))?;
  let c=p.communications_commitment.as_ref().map(|x|x.0).ok_or_else(||anyhow::anyhow!("REUSE_COMMITMENT"))?;
  let mut s=self.state.lock().map_err(|_|anyhow::anyhow!("REUSE_STATE"))?;
  if s.checked||!active(&skips){return Err(anyhow::anyhow!("REUSE_CHECK_COUNT"));}
  s.checked=true;s.commitment=Some(c);s.skips=skips.clone();Ok(skips)
 }
 async fn prove(self,p:&ProofPreimage,overwrite:Option<Fr>)->Result<Proof,anyhow::Error>{
  if !no_tracing()||p.key_location.0.as_ref()!="test"{return Err(anyhow::anyhow!("REUSE_CALLBACK_SCOPE"));}
  let binding=overwrite.ok_or_else(||anyhow::anyhow!("REUSE_SDK_BINDING"))?;
  let c=p.communications_commitment.as_ref().map(|x|x.0).ok_or_else(||anyhow::anyhow!("REUSE_COMMITMENT"))?;
  let mut s=self.state.lock().map_err(|_|anyhow::anyhow!("REUSE_STATE"))?;
  if !callback_allowed(&s,c){return Err(anyhow::anyhow!("REUSE_CALLBACK_ORDER"));}
  s.callbacks=1;s.binding=Some(binding);
  // The actual authenticated retained proof ONLY. Never private-preimage.prove.
  s.proof.take().ok_or_else(||anyhow::anyhow!("REUSE_PROOF_ALREADY_TAKEN"))
 }
 fn split(&mut self)->Self{Self{ir:Arc::clone(&self.ir),resolver:Arc::clone(&self.resolver),state:Arc::clone(&self.state)}}
 fn resolver(&self)->&impl midnight_transient_crypto::proofs::Resolver{self.resolver.as_ref()}
}
// No raw intent/proof getter, Debug/Clone/serde or public constructor.
pub(crate)struct VerifiedSelectedOriginal{_intent:Proved}
// Pending .prove result is kept local and never exported as verified.
struct PendingOriginalReuse{intent:Proved}
#[derive(Serialize)]
pub(crate)struct ReusePublic{
 pub(crate) normalized_fields_le32:Vec<Vec<u8>>,pub(crate) actual_skips:Vec<Option<usize>>,
 pub(crate) original_fields_equal_returned:bool,pub(crate) original_transcripts_equal_returned:bool,
 pub(crate) normalized_guaranteed:RequiredTranscript,pub(crate) normalized_fallible:RequiredTranscript,
}
// Use concrete marker types: no unchecked generic marker conversion.
fn initial_shape(i:&Unproven,address:ContractAddress,parent:Pedersen,ttl:Timestamp)->bool{
 let mut a=i.actions.iter_deref();i.dust_actions.is_none()&&i.guaranteed_unshielded_offer.is_none()&&i.fallible_unshielded_offer.is_none()
 &&i.ttl==ttl&&Pedersen::from(i.binding_commitment)==parent
 &&matches!(a.next(),Some(ContractAction::Call(c))if c.address==address&&c.entry_point.0.as_slice()==b"test")&&a.next().is_none()
}
pub(super)async fn reuse_selected(original:&Unproven,address:ContractAddress,parent:Pedersen,ttl:Timestamp,op:OriginalReuseOperation)
 ->Result<(VerifiedSelectedOriginal,ReusePublic),Error>{
 if !no_tracing(){return Err(Error::Tracing);}if !initial_shape(original,address,parent,ttl){return Err(Error::Shape);}
 let p=&op.inputs.producer;let retained=&op.inputs.intent;
 let mut pa=Vec::new();tagged_serialize(&parent,&mut pa).map_err(|_|Error::Shape)?;
 if pa!=op.reference.actual_original_call_parent_tagged_bytes||retained.binding_commitment!=parent||retained.ttl!=ttl
  ||p.original_snapshot.call_ttl!=ttl.to_secs()||p.original_snapshot.address.as_slice()!=contract_address_bytes(&address).0.as_slice(){return Err(Error::Shape);}
 if retained.dust_actions.is_some()||retained.guaranteed_unshielded_offer.is_some()||retained.fallible_unshielded_offer.is_some(){return Err(Error::Shape);}
 let mut actions=retained.actions.iter_deref();let Some(ContractAction::Call(old))=actions.next()else{return Err(Error::Shape);};
 if actions.next().is_some()||old.address!=address||old.entry_point.0.as_slice()!=b"test"{return Err(Error::Shape);}
 let ProofVersioned::V3(proof)=&old.proof else{return Err(Error::Shape);};if proof.0.is_empty(){return Err(Error::Shape);}
 let old_fields=old.public_inputs(parent).map_err(|_|Error::Shape)?;
 let reported=fields(&p.normalized_fields_le32)?;if old_fields!=reported{return Err(Error::Shape);}
 let ir=IrSource::load(Cursor::new(&op.raw)).map_err(|_|Error::Material)?;
 if ir.k()!=10||ir.model().k()!=10||ir.model().rows()!=545{return Err(Error::Material);}
 let shared=Arc::new(Mutex::new(CallbackState{checked:false,callbacks:0,commitment:None,binding:None,skips:Vec::new(),proof:Some(proof.clone())}));
 let provider=ReuseOnlyProvider{ir:Arc::new(ir),resolver:Arc::new(op.resolver),state:Arc::clone(&shared)};
 // Official SDK normalizer/attachment only: selected one-call intent has noDust.
 let (segment,intent)=original.prove(1,provider,&midnight_onchain_runtime::cost_model::INITIAL_COST_MODEL).await.map_err(|_|Error::Attach)?;
 let pending=PendingOriginalReuse{intent};let s=shared.lock().map_err(|_|Error::State)?;
 if !s.checked||s.callbacks!=1||s.proof.is_some()||!active(&s.skips)||s.skips!=p.actual_skips||segment!=1{return Err(Error::State);}
 let i=&pending.intent;let returned_parent:Pedersen=i.binding_commitment.into();
 if i.ttl!=ttl||returned_parent!=parent||i.dust_actions.is_some()||i.guaranteed_unshielded_offer.is_some()||i.fallible_unshielded_offer.is_some(){return Err(Error::Shape);}
 let mut a=i.actions.iter_deref();let Some(ContractAction::Call(call))=a.next()else{return Err(Error::Shape);};
 if a.next().is_some()||call.address!=address||call.entry_point.0.as_slice()!=b"test"{return Err(Error::Shape);}
 let actual=call.public_inputs(returned_parent).map_err(|_|Error::Shape)?;
 if actual.len()!=468||actual!=reported||actual.first().copied()!=s.binding||actual.get(1).copied()!=s.commitment{return Err(Error::Shape);}
 let ProofVersioned::V3(reused)=&call.proof else{return Err(Error::Shape);};if reused.0!=proof.0{return Err(Error::Shape);}
 let g=RequiredTranscript(call.guaranteed_transcript.as_ref().map(|x|(**x).clone()));
 let f=RequiredTranscript(call.fallible_transcript.as_ref().map(|x|(**x).clone()));
 if g!=p.normalized_guaranteed_transcript||f!=p.normalized_fallible_transcript||call.communication_commitment!=old.communication_commitment{return Err(Error::Shape);}
 if p.original_fields_equal_returned!=(p.original_snapshot.original_public_fields_le32==p.normalized_fields_le32)
  ||p.original_transcripts_equal_returned!=(p.original_snapshot.guaranteed_original_transcript==g&&p.original_snapshot.fallible_original_transcript==f){return Err(Error::Shape);}
 if !no_tracing(){return Err(Error::Tracing);}
 op.vk.verify(&op.inputs.params,reused,actual.iter().copied()).map_err(|_|Error::Verify)?;
 let mut changed=actual.clone();changed[0]=changed[0]+Fr::from(1u64);changed[1]=changed[1]+Fr::from(1u64);
 if op.vk.verify(&op.inputs.params,reused,changed.into_iter()).is_ok(){return Err(Error::Verify);}
 let mut corrupt=reused.clone();corrupt.0[0]^=1;
 if op.vk.verify(&op.inputs.params,&corrupt,actual.iter().copied()).is_ok(){return Err(Error::Verify);}
 let public=ReusePublic{normalized_fields_le32:actual.iter().map(Fr::as_le_bytes).collect(),actual_skips:s.skips.clone(),
  original_fields_equal_returned:p.original_fields_equal_returned,original_transcripts_equal_returned:p.original_transcripts_equal_returned,
  normalized_guaranteed:g,normalized_fallible:f};drop(a);drop(s);
 Ok((VerifiedSelectedOriginal{_intent:pending.intent},public))
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn reuse_fields_refuse_bad_width_modulus_and_lengths(){
  assert!(fields(&vec![vec![0;32];468]).is_ok());assert!(fields(&vec![vec![0;32];467]).is_err());
  let mut x=vec![vec![0;32];468];x[467]=vec![0;31];assert!(fields(&x).is_err());x[467]=vec![255;32];assert!(fields(&x).is_err());
 }
 #[test]fn no_skip_or_callback_count_substitution(){
  assert!(active(&vec![None;160]));assert!(!active(&vec![None;159]));let mut x=vec![None;160];x[159]=Some(1);assert!(!active(&x));
  // Public synthetic scalar/counter/bool shapes only. A true shape cannot
  // construct a Proof, AuthGo, operation or private verified continuation.
  let c=Fr::from(1u64);let other=Fr::from(2u64);
  assert!(callback_shape(true,0,Some(c),c,true));
  assert!(!callback_shape(false,0,Some(c),c,true)); // checked only
  assert!(!callback_shape(true,1,Some(c),c,true)); // callback count only
  assert!(!callback_shape(true,0,None,c,true)); // expected commitment absent
  assert!(!callback_shape(true,0,Some(other),c,true)); // expected commitment only
  assert!(!callback_shape(true,0,Some(c),other,true)); // observed commitment only
  assert!(!callback_shape(true,0,Some(c),c,false)); // proof presence only
  let state=CallbackState{checked:true,callbacks:0,commitment:Some(c),binding:None,skips:Vec::new(),proof:None};
  assert!(!callback_allowed(&state,c)); // production wrapper uses actual None
 }
 #[test]fn public_framing_is_not_a_proof_or_reference_factory(){assert!(public_intent(b"not a tagged intent").is_err());assert!(public_intent(&vec![0;4798]).is_err());assert!(GenuineReference::parse(b"{}").is_err());}
}

impl VerifiedSelectedOriginal{
 // A consuming transfer INSIDE the owners, never a private-Intent getter.
 pub(super)fn assemble_funded(self,frozen:super::balance_freeze::FrozenOriginalCall,aux:Proved,
 auth:&super::funded_admission::AuthenticatedFundedGo)
 ->Result<super::balance_freeze::OpaqueFundedUnsealed,super::funded_transition::Error>{
  frozen.assemble_funded(self._intent,aux,auth)
 }
}
