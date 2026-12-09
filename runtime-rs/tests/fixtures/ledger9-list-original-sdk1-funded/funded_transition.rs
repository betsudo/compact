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
#[derive(Clone,Copy,PartialEq,Eq)]pub(crate)enum Error{Scope,Shape,State,Dust,Seal,Strict,Application,Replay,Tracing}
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
#[derive(Serialize)]pub(crate)struct FundedPublic{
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
}
