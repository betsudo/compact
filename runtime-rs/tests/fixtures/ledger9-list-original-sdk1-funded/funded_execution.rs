// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Only the new authenticated child reads roles and owns the continuation.
use super::{Dir,Error,load_canonical_materials,closed_resolver,journal_line,sha,read_role32,ff};
use super::super::{hold_metadata,stable_metadata,facts,WorkerRole};
use super::super::super::{funded_admission::AuthenticatedFundedGo,capture_core::{build_genuine_original_candidate,OpaqueGenuineVerifiedReuse},original_proof_reuse::{self,ReuseInputs,ReusePublic},funded_transition::{self,FundedPublic},reuse_binding::ReuseBindingView,dust_checked_legacy_params::K13OnlyProvider};
use midnight_ledger::prove::Resolver as LedgerResolver;
use midnight_transient_crypto::{curve::Fr,proofs::{VerifierKey,ProvingKeyMaterial}};
use rand::{RngCore,SeedableRng,rngs::{OsRng,StdRng}};
use rustix::fs::{openat,fchmod,Mode,OFlags};
use serde::Serialize;use std::{fs::File,io::Write};
pub(crate)struct BoundFundedReuseRoles{raw:Vec<u8>,resolver:LedgerResolver,vk:VerifierKey,inputs:ReuseInputs,admission_sha256:String}
impl BoundFundedReuseRoles{pub(crate)fn consume_bound(self,a:&AuthenticatedFundedGo)->Result<(Vec<u8>,LedgerResolver,VerifierKey,ReuseInputs),()>{if self.admission_sha256!=a.body_sha256(){return Err(());}Ok((self.raw,self.resolver,self.vk,self.inputs))}}
pub(crate)struct BoundFundedDustRoles{material:ProvingKeyMaterial,params:K13OnlyProvider,admission_sha256:String}
impl BoundFundedDustRoles{pub(crate)fn consume_bound(self,a:&AuthenticatedFundedGo)->Result<(ProvingKeyMaterial,K13OnlyProvider),()>{if self.admission_sha256!=a.body_sha256(){return Err(());}Ok((self.material,self.params))}}
// Private constructor: only this child's OWN reconstructed+verified holder.
struct BoundFundedContinuation<'a>{auth:&'a AuthenticatedFundedGo,own_candidate:OpaqueGenuineVerifiedReuse,own_dust:BoundFundedDustRoles,proof_rng:StdRng,seal_rng:StdRng}
impl BoundFundedContinuation<'_>{fn finish(self)->Result<FundedPublic,Error>{futures_executor::block_on(self.own_candidate.finish_funded(self.auth,self.own_dust,self.proof_rng,self.seal_rng)).map_err(|_|Error::Capture)}}
struct Secrets{seed:[u8;32],opening:[u8;32],signing:[u8;32],proof:[u8;32],seal:[u8;32]}
impl Drop for Secrets{fn drop(&mut self){self.seed.fill(0);self.opening.fill(0);self.signing.fill(0);self.proof.fill(0);self.seal.fill(0);}}
// Best-effort clearing only; no optimizer-resistant erasure or kernel-count claim.
fn unchanged(dir:&Dir<'_>,e:&super::super::PublicFileExpectation)->Result<(),Error>{
 let f=File::from(openat(&dir.file,e.basename.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Metadata)?);
 if !facts(&f).map_err(|_|Error::Metadata)?.file_matches(e){return Err(Error::Metadata);}
 let _=super::super::directory(dir.initial).map_err(|_|Error::Metadata)?;dir.stable()?;Ok(())
}
fn publish(dir:&Dir<'_>,name:&str,file:&mut File,body:&[u8])->Result<(),Error>{
 if body.is_empty()||body.len()+1>262144{return Err(Error::Output);}
 file.write_all(body).map_err(|_|Error::Output)?;file.sync_all().map_err(|_|Error::Output)?;
 fchmod(&*file,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Output)?;file.sync_all().map_err(|_|Error::Output)?;dir.file.sync_all().map_err(|_|Error::Output)?;
 let e=ff(name,facts(file).map_err(|_|Error::Output)?);if e.uid!=1000||e.mode!=0o400||e.nlink!=1||e.bytes!=body.len()as u64{return Err(Error::Output);}
 let n=File::from(openat(&dir.file,name,OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Output)?);
 if !facts(&n).map_err(|_|Error::Output)?.file_matches(&e){return Err(Error::Output);}dir.stable()?;Ok(())
}
#[derive(Serialize)]struct Receipt<'a>{
 schema:&'static str,status:&'static str,operation_id:&'a str,admission_sha256:&'a str,
 source_head:&'a str,core_sha256:&'a str,full_source_manifest_sha256:&'a str,normal_elf_sha256:&'a str,
 canonical_read_sha256:&'a str,prior_capture_sha256:&'a str,prior_reuse_qualification_sha256:&'a str,
 genuine_parity_qualification_sha256:&'a str,genuine_parity_report_sha256:&'a str,
 producer_qualification_sha256:&'a str,retained_intent_sha256:&'a str,producer_json_sha256:&'a str,
 verifier_sha256:&'a str,verifier_parameter_sha256:&'a str,
 dust_prover_sha256:&'a str,dust_verifier_sha256:&'a str,dust_binary_ir_sha256:&'a str,dust_parent14_sha256:&'a str,
 embedded_current14_source_sha256:&'a str,embedded_legacy14_source_sha256:&'a str,
 checked_native_degree:u8,checked_legacy13_conversion_equal:bool,
 fresh_original_snapshot:&'a super::super::super::canonical_original_snapshot::CanonicalOriginalSnapshot,
 actual_original_call_parent_tagged_bytes:&'a[u8],reuse:ReusePublic,funded:FundedPublic,
 original_semantic_members_compared:u8,public_fields_compared:u16,skips_compared:u16,
 original_proof_reused:bool,original_proof_generations:u8,reuse_verify_calls:u8,
 one_combined_first_two_fields_refused:bool,one_payload_refused:bool,algebraic_counterproof_claimed:bool,
 private_frames_readonly:bool,private_body_hash_log_archive:bool,network:bool,new_secret_writes:bool,
 chain_attestation:bool,native_linux_ci:bool,held_entrypoint_or_two_contract_credit:bool,qualified:bool,
}
pub(super)fn execute(auth:AuthenticatedFundedGo)->Result<(),Error>{
 if !funded_transition::no_tracing(){return Err(Error::Tracing);}
 let t=auth.terms();let journal=Dir::open(&t.targets.journal)?;
 let mut consumed=journal.create(&format!("original-list-sdk1-funded-original-{}.consumed",t.operation_slot)).map_err(|_|Error::Consumed)?;
 journal_line(&mut consumed,&journal,serde_json::json!({"schema":"original-list-sdk1-funded-original-consumption/v1",
  "operation_id":t.operation_id,"admission_sha256":auth.body_sha256(),"state":"CONSUMED_NO_RETRY",
  "private_read_may_have_occurred":false,"original_proof_generations":0}))?;
 let result=(||->Result<(),Error>{
  let output=Dir::open(&t.targets.output)?;let mut result_file=output.create(&t.targets.result_basename)?;
  let material=load_canonical_materials(&t.materials)?;
  let produced=Dir::open(&t.produced.directory)?;
  let intent=produced.material(&t.produced.intent,&t.produced.intent_sha256,1048576)?;
  let producer=produced.material(&t.produced.json,&t.produced.json_sha256,262144)?;
  let parameters=Dir::open(&t.parameters.directory)?;
  let params=parameters.material(&t.parameters.file,&t.parameters.sha256,196996)?;
  let view=ReuseBindingView::from_funded(&auth).map_err(|_|Error::Material)?;
  let inputs=original_proof_reuse::decode_public_inputs(&intent,&producer,&params,&view).map_err(|_|Error::Material)?;
  // All native codecs and the checked fixed-parent conversion precede saved
  // frame reads and every new signing/proving/sealing entropy request.
  let dust_dir=Dir::open(&t.dust.directory)?;
  let dust_pk=dust_dir.material(&t.dust.prover,&t.dust.prover_sha256,2175878)?;
  let dust_vk=dust_dir.material(&t.dust.verifier,&t.dust.verifier_sha256,1351)?;
  let dust_ir=dust_dir.material(&t.dust.binary_ir,&t.dust.binary_ir_sha256,2584)?;
  super::super::super::dust_native_degree::checked_funded_native(&dust_pk,&dust_vk,&dust_ir).map_err(|_|Error::Material)?;
  let parent_dir=Dir::open(&t.dust_parent14.directory)?;
  let parent14=parent_dir.material(&t.dust_parent14.file,&t.dust_parent14.sha256,3146116)?;
  let dust_params=K13OnlyProvider::from_fixed_parent(&parent14).map_err(|_|Error::Material)?;
  let conversion=futures_executor::block_on(dust_params.qualify_official_v1_conversion()).map_err(|_|Error::Material)?;
  if conversion.derived_sha256!=conversion.returned_sha256{return Err(Error::Material);}
  let capture_resolver=closed_resolver(material.pk.clone(),material.vk.clone(),material.binary.clone())?;
  let reuse_resolver=closed_resolver(material.pk,material.vk,material.binary)?;
  let reuse_roles=BoundFundedReuseRoles{raw:material.raw.clone(),resolver:reuse_resolver,vk:material.verifier.clone(),inputs,
   admission_sha256:auth.body_sha256().into()};
  let dust_roles=BoundFundedDustRoles{material:ProvingKeyMaterial{prover_key:dust_pk,verifier_key:dust_vk,ir_source:dust_ir},
   params:dust_params,admission_sha256:auth.body_sha256().into()};
  let seed=hold_metadata(&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
  let opening=hold_metadata(&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
  journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_READ_NO_RETRY",
   "private_read_may_have_occurred":true,"signing_entropy_may_have_occurred":true,"original_proof_generations":0}))?;
  let mut secrets=Secrets{seed:[0;32],opening:[0;32],signing:[0;32],proof:[0;32],seal:[0;32]};
  read_role32(&seed,&t.store,&t.seed,WorkerRole::Seed,&mut secrets.seed)?;
  read_role32(&opening,&t.store,&t.opening,WorkerRole::Opening,&mut secrets.opening)?;
  let scalar=Fr::from_le_bytes(&secrets.opening).ok_or(Error::Secret)?;
  if scalar.as_le_bytes().as_slice()!=secrets.opening.as_slice()||scalar==Fr::from(0u64)||secrets.seed.iter().all(|b|*b==0){return Err(Error::Secret);}
  let baseline_rng=StdRng::from_seed(secrets.seed);let rng=StdRng::from_seed(secrets.seed);
  secrets.seed.fill(0);secrets.opening.fill(0);
  OsRng.try_fill_bytes(&mut secrets.signing).map_err(|_|Error::Entropy)?;
  let mut signing=StdRng::from_seed(secrets.signing);secrets.signing.fill(0);
  if !funded_transition::no_tracing(){return Err(Error::Tracing);}
  let candidate=futures_executor::block_on(build_genuine_original_candidate(baseline_rng,rng,&mut signing,scalar,
   material.verifier,&material.raw,&capture_resolver)).map_err(|_|Error::Capture)?;
  let(matched,observation)=futures_executor::block_on(candidate.observe_signed_original_match(auth.reference(),&material.raw,capture_resolver)).map_err(|_|Error::Capture)?;
  stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
  stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
  let(own_candidate,reuse)=futures_executor::block_on(original_proof_reuse::reuse_authenticated_funded(matched,&auth,reuse_roles)).map_err(|_|Error::Capture)?;
  journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_AUXILIARY_PROOF_SEAL_APPLICATION_NO_RETRY",
   "dust_proof_may_have_occurred":true,"application_may_have_occurred":true,"original_proof_generations":0}))?;
  OsRng.try_fill_bytes(&mut secrets.proof).map_err(|_|Error::Entropy)?;
  OsRng.try_fill_bytes(&mut secrets.seal).map_err(|_|Error::Entropy)?;
  let proof_rng=StdRng::from_seed(secrets.proof);let seal_rng=StdRng::from_seed(secrets.seal);
  secrets.proof.fill(0);secrets.seal.fill(0);
  let funded=BoundFundedContinuation{auth:&auth,own_candidate,own_dust:dust_roles,proof_rng,seal_rng}.finish()?;
  if funded.proof_refusals.is_some()!=auth.proof_refusal_policy().is_some(){return Err(Error::Capture);}
  stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
  stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
  unchanged(&produced,&t.produced.intent)?;unchanged(&produced,&t.produced.json)?;
  unchanged(&parameters,&t.parameters.file)?;unchanged(&parent_dir,&t.dust_parent14.file)?;
  unchanged(&dust_dir,&t.dust.prover)?;unchanged(&dust_dir,&t.dust.verifier)?;unchanged(&dust_dir,&t.dust.binary_ir)?;
  let receipt=Receipt{schema:auth.receipt_schema(),status:auth.receipt_status(),
   operation_id:&t.operation_id,admission_sha256:auth.body_sha256(),source_head:&t.source_head,core_sha256:&t.core_sha256,
   full_source_manifest_sha256:auth.source_manifest_sha256(),normal_elf_sha256:auth.normal_elf_sha256(),
   canonical_read_sha256:&t.canonical_read_sha256,prior_capture_sha256:&t.prior_capture_sha256,
   prior_reuse_qualification_sha256:&t.prior_reuse_qualification_sha256,
   genuine_parity_qualification_sha256:&t.genuine_parity_qualification_sha256,genuine_parity_report_sha256:&t.genuine_parity_report_sha256,
   producer_qualification_sha256:&t.producer.qualification_sha256,retained_intent_sha256:&t.produced.intent_sha256,
   producer_json_sha256:&t.produced.json_sha256,verifier_sha256:&t.materials.verifier_sha256,
   verifier_parameter_sha256:&t.parameters.sha256,dust_prover_sha256:&t.dust.prover_sha256,
   dust_verifier_sha256:&t.dust.verifier_sha256,dust_binary_ir_sha256:&t.dust.binary_ir_sha256,
   dust_parent14_sha256:&t.dust_parent14.sha256,embedded_current14_source_sha256:&t.embedded_current14_source_sha256,
   embedded_legacy14_source_sha256:&t.embedded_legacy14_source_sha256,checked_native_degree:13,checked_legacy13_conversion_equal:true,
   fresh_original_snapshot:&observation.canonical,actual_original_call_parent_tagged_bytes:&observation.actual_original_call_parent_tagged_bytes,
   reuse,funded,original_semantic_members_compared:19,public_fields_compared:468,skips_compared:160,
   original_proof_reused:true,original_proof_generations:0,reuse_verify_calls:3,
   one_combined_first_two_fields_refused:true,one_payload_refused:true,algebraic_counterproof_claimed:false,
   private_frames_readonly:true,private_body_hash_log_archive:false,network:false,new_secret_writes:false,
   chain_attestation:false,native_linux_ci:false,held_entrypoint_or_two_contract_credit:false,qualified:false};
  let bytes=serde_json::to_vec(&receipt).map_err(|_|Error::Output)?;
  publish(&output,&t.targets.result_basename,&mut result_file,&bytes)?;
  journal_line(&mut consumed,&journal,serde_json::json!({"state":"FUNDED_ORIGINAL_COMMITTED_AND_REPLAY_REFUSED",
   "public_metadata_sha256":sha(&bytes),"original_proof_generations":0,"dust_proofs":1,"private_hash_log_archive":false}))?;
  println!("{}",String::from_utf8(bytes).map_err(|_|Error::Output)?);Ok(())
 })();
 if result.is_err(){let _=journal_line(&mut consumed,&journal,serde_json::json!({"state":"FAILED_CONSUMED_NO_RETRY",
  "private_read_may_have_occurred":true,"signing_or_proof_or_seal_entropy_may_have_occurred":true,
  "dust_proof_or_application_may_have_occurred":true,"original_proof_generations":0}));}
 result
}
