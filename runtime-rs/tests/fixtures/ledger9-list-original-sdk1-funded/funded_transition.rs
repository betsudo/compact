// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! New funded domain only. No constructor from public matches or old grants.
use super::{funded_admission::AuthenticatedFundedGo,worker_role_io::BoundFundedDustRoles};
use midnight_base_crypto::rng::SplittableRng;
use midnight_transient_crypto::{curve::Fr,proofs::{Proof,ProofPreimage,ProvingProvider,Resolver,KeyLocation,ProvingKeyMaterial}};
use midnight_zkir_dust_legacy::LocalProvingProvider;
use rand::rngs::StdRng;
use serde::Serialize;
use std::{io,sync::{Arc,Mutex}};
#[derive(Clone,Copy,PartialEq,Eq)]pub(crate)enum Error{Scope,Shape,State,Dust,Seal,Strict,Application,Replay,Tracing,OriginalProofRefusal,DustProofRefusal}
pub(crate)fn no_tracing()->bool{tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>())}
pub(crate)fn exact_aux_shape(actions:usize,spends:usize,registrations:usize,offers:bool,segment:u16)->bool{
 actions==0&&spends==1&&registrations==0&&!offers&&segment==0xFEED
}
fn proof_request(selector:&str,has_binding:bool,prior:usize)->bool{
 selector=="midnight/dust/spend"&&has_binding&&prior==0
}
struct ClosedDustResolver{material:ProvingKeyMaterial}
impl Resolver for ClosedDustResolver{
 async fn resolve_key(&self,key:KeyLocation)->io::Result<Option<ProvingKeyMaterial>>{
  if key.0.as_ref()!="midnight/dust/spend"{return Err(io::Error::from(io::ErrorKind::PermissionDenied));}
  Ok(Some(self.material.clone()))
 }
}
// Resolver owns ONLY the three checked native public SDK roles. No defaults,
// URLs, environment, filesystem or network fallback.
pub(crate)struct DustOnlyProvider{
 rng:StdRng,resolver:Arc<ClosedDustResolver>,params:Arc<super::dust_checked_legacy_params::K13OnlyProvider>,used:Arc<Mutex<usize>>,
}
impl DustOnlyProvider{
 pub(super)fn from_authenticated(auth:&AuthenticatedFundedGo,roles:BoundFundedDustRoles,rng:StdRng)->Result<Self,Error>{
  super::funded_admission::revalidate_for_view(auth).map_err(|_|Error::Scope)?;
  let(material,params)=roles.consume_bound(auth).map_err(|_|Error::Scope)?;
  Ok(Self{rng,resolver:Arc::new(ClosedDustResolver{material}),params:Arc::new(params),used:Arc::new(Mutex::new(0))})
 }
 pub(super)fn counter(&self)->Arc<Mutex<usize>>{Arc::clone(&self.used)}
}
impl ProvingProvider for DustOnlyProvider{
 // SDK Intent's native Dust path does not call this method. No new standalone
 // caller/private-check route is authorized by the funded adapter.
 async fn check(&self,_:&ProofPreimage)->Result<Vec<Option<usize>>,anyhow::Error>{
  Err(anyhow::Error::msg("REFUSED: FUNDED_DUST_CHECK_ROUTE"))
 }
 async fn prove(self,p:&ProofPreimage,overwrite:Option<Fr>)->Result<Proof,anyhow::Error>{
  if !no_tracing(){return Err(anyhow::Error::msg("REFUSED: FUNDED_NO_TRACING"));}
  {let mut n=self.used.lock().map_err(|_|anyhow::Error::msg("REFUSED: FUNDED_DUST_STATE"))?;
   if !proof_request(p.key_location.0.as_ref(),overwrite.is_some(),*n){return Err(anyhow::Error::msg("REFUSED: FUNDED_DUST_SCOPE"));}*n+=1;}
  // EXACT published V0/V1 dispatch and official V1Params conversion; no
  // original key selector, generic parameter provider or hand-written PI math.
  let delegate=LocalProvingProvider{rng:self.rng,resolver:self.resolver.as_ref(),params:self.params.as_ref()};
  delegate.prove(p,overwrite).await.map_err(|_|anyhow::Error::msg("REFUSED: FUNDED_DUST_PROOF"))
 }
 fn split(&mut self)->Self{Self{rng:self.rng.split(),resolver:Arc::clone(&self.resolver),params:Arc::clone(&self.params),used:Arc::clone(&self.used)}}
 fn resolver(&self)->&impl Resolver{self.resolver.as_ref()}
}
// Source-derived verifier upper bound; not a measured cryptographic counter.
#[derive(Serialize)]pub(crate)struct ProofRefusalPublic{
 pub(crate)original_call_invalid_proof:bool,pub(crate)native_dust_invalid_spend_proof:bool,
 pub(crate)dust_error_time_and_public_fields_match:bool,pub(crate)variants:u8,pub(crate)bits_changed_per_variant:u8,
 pub(crate)default_well_formed_calls:u8,pub(crate)ledger_apply_calls:u8,
 pub(crate)default_proof_verifier_callsite_upper_bound:u8,pub(crate)internal_verifier_counter_measured:bool,
 pub(crate)both_before_positive_application:bool,pub(crate)pre_ledger_root_unchanged:bool,
}
pub(super)fn one_bit_payload(bytes:&[u8])->Result<Vec<u8>,Error>{
 let mut changed=bytes.to_vec();let first=changed.first_mut().ok_or(Error::Shape)?;*first^=1;Ok(changed)
}
#[derive(Serialize)]pub(crate)struct FundedPublic{
 #[serde(skip_serializing_if="Option::is_none")]pub(crate)proof_refusals:Option<ProofRefusalPublic>,
 pub(crate)post_ledger_root:String,pub(crate)replay_ledger_root:String,
 pub(crate)auxiliary_segment:u16,pub(crate)actual_native_proofs:u8,pub(crate)original_proof_generations:u8,
 pub(crate)original_normalized_and_payload_preserved:bool,pub(crate)both_sealed_parent_commitments_preserved:bool,
 pub(crate)default_strictness_all_five_true:bool,pub(crate)default_proof_verification_real:bool,
 pub(crate)full_application_success:bool,pub(crate)committed_before_replay:bool,
 pub(crate)same_verified_transaction_replayed:bool,pub(crate)exact_intent_already_exists:bool,
 pub(crate)replay_post_root_unchanged:bool,pub(crate)whole_transaction_prove_called:bool,
 pub(crate)reported_worker_os_rng_calls:u8,pub(crate)signing_entropy_bytes:u8,
 pub(crate)proof_entropy_bytes:u8,pub(crate)seal_entropy_bytes:u8,pub(crate)kernel_rng_calls_measured:bool,
 pub(crate)private_tx_explicit_serialization_hash_or_output:bool,pub(crate)chain_attestation:bool,
 pub(crate)native_linux_ci:bool,pub(crate)held_entrypoint_or_two_contract_credit:bool,pub(crate)qualified:bool,
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn auxiliary_route_has_exact_one_native_spend_and_no_contract_or_offers(){
  assert!(exact_aux_shape(0,1,0,false,0xFEED));
  for(a,s,r,o,g)in[(1,1,0,false,0xFEED),(0,0,0,false,0xFEED),(0,2,0,false,0xFEED),(0,1,1,false,0xFEED),(0,1,0,true,0xFEED),(0,1,0,false,1)]{assert!(!exact_aux_shape(a,s,r,o,g));}
 }
 #[test]fn native_provider_rejects_contract_key_missing_binding_and_second_callback(){
  assert!(proof_request("midnight/dust/spend",true,0));
  assert!(!proof_request("test",true,0));assert!(!proof_request("midnight/dust/spend",false,0));assert!(!proof_request("midnight/dust/spend",true,1));
 }
 #[test]fn fixed_payload_variant_preserves_length_input_and_all_other_bits(){
  let original=vec![0xA6,0,0xFF];let changed=one_bit_payload(&original).unwrap_or_else(|_|panic!("nonempty public fixture"));
  assert!(original==[0xA6,0,0xFF]);assert!(changed==[0xA7,0,0xFF]);
  assert!(one_bit_payload(&[]).is_err());
 }
 #[test]fn v1_public_wire_omits_refusal_record_and_v2_adds_only_that_key(){
  // Public shape fixture only: these false/zero values assert no SDK success.
  let mut public=FundedPublic{proof_refusals:None,post_ledger_root:"synthetic".into(),replay_ledger_root:"synthetic".into(),
   auxiliary_segment:0xFEED,actual_native_proofs:0,original_proof_generations:0,
   original_normalized_and_payload_preserved:false,both_sealed_parent_commitments_preserved:false,
   default_strictness_all_five_true:false,default_proof_verification_real:false,full_application_success:false,
   committed_before_replay:false,same_verified_transaction_replayed:false,exact_intent_already_exists:false,
   replay_post_root_unchanged:false,whole_transaction_prove_called:false,reported_worker_os_rng_calls:0,
   signing_entropy_bytes:0,proof_entropy_bytes:0,seal_entropy_bytes:0,kernel_rng_calls_measured:false,
   private_tx_explicit_serialization_hash_or_output:false,chain_attestation:false,native_linux_ci:false,
   held_entrypoint_or_two_contract_credit:false,qualified:false};
  let v1=serde_json::to_value(&public).unwrap();assert_eq!(v1.as_object().unwrap().len(),25);
  assert!(v1.get("proof_refusals").is_none());
  public.proof_refusals=Some(ProofRefusalPublic{original_call_invalid_proof:false,native_dust_invalid_spend_proof:false,
   dust_error_time_and_public_fields_match:false,variants:0,bits_changed_per_variant:0,default_well_formed_calls:0,
   ledger_apply_calls:0,default_proof_verifier_callsite_upper_bound:0,internal_verifier_counter_measured:false,
   both_before_positive_application:false,pre_ledger_root_unchanged:false});
  let mut v2=serde_json::to_value(&public).unwrap();assert_eq!(v2.as_object().unwrap().len(),26);
  assert!(v2.as_object_mut().unwrap().remove("proof_refusals").unwrap().is_object());assert_eq!(v2,v1);
  public.proof_refusals=None;assert_eq!(serde_json::to_value(public).unwrap(),v1);
 }
}
