// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Only the new authenticated child reads actual roles; no observer reader.
use super::{Dir,Error,load_canonical_materials,closed_resolver,journal_line,sha,read_role32,ff};
use super::super::{hold_metadata,stable_metadata,facts,WorkerRole};
use super::super::super::{genuine_reuse_admission::AuthenticatedReuseGo,
 capture_core::build_genuine_original_candidate,original_proof_reuse::{self,ReuseInputs,ReusePublic}};
use midnight_ledger::prove::Resolver as LedgerResolver;
use midnight_transient_crypto::{curve::Fr,proofs::VerifierKey};
use rand::{RngCore,SeedableRng,rngs::{OsRng,StdRng}};
use rustix::fs::{openat,fchmod,Mode,OFlags};
use serde::Serialize;use std::{fs::File,io::Write};
// No constructor outside this private authenticated child, frame/accessor or serde.
pub(crate)struct BoundReuseRoles{raw:Vec<u8>,resolver:LedgerResolver,vk:VerifierKey,inputs:ReuseInputs,admission_sha256:String}
impl BoundReuseRoles{
 pub(crate)fn consume_bound(self,auth:&AuthenticatedReuseGo)->Result<(Vec<u8>,LedgerResolver,VerifierKey,ReuseInputs),()>{
  if self.admission_sha256!=auth.body_sha256(){return Err(());}Ok((self.raw,self.resolver,self.vk,self.inputs))
 }
}
struct Secrets{seed:[u8;32],opening:[u8;32],signing:[u8;32]}
impl Drop for Secrets{fn drop(&mut self){self.seed.fill(0);self.opening.fill(0);self.signing.fill(0);}}
// Best-effort temporary clearing, never an optimizer-resistant erasure claim.
#[derive(Serialize)]struct Receipt<'a>{
 schema:&'static str,status:&'static str,operation_id:&'a str,admission_sha256:&'a str,
 source_head:&'a str,core_sha256:&'a str,full_source_manifest_sha256:&'a str,normal_elf_sha256:&'a str,
 canonical_read_sha256:&'a str,prior_capture_sha256:&'a str,genuine_parity_qualification_sha256:&'a str,
 genuine_parity_report_sha256:&'a str,producer_qualification_sha256:&'a str,producer_admission_sha256:&'a str,
 retained_intent_sha256:&'a str,producer_json_sha256:&'a str,verifier_sha256:&'a str,verifier_parameter_sha256:&'a str,
 fresh_original_snapshot:&'a super::super::super::canonical_original_snapshot::CanonicalOriginalSnapshot,
 actual_original_call_parent_tagged_bytes:&'a[u8],#[serde(flatten)]actual:ReusePublic,
 signed_prefix_and_full_original_match:bool,actual_normalized_statement_from_sdk:bool,
 retained_proof_payload_unchanged:bool,reused_proof_verified_on_fresh_candidate:bool,
 original_semantic_members_compared:u8,public_fields_compared:u16,skips_compared:u16,proof_reused:bool,
 callback_binding_and_commitment_equal_returned_first_two_fields:bool,
 official_verify_calls:u8,changed_first_two_fields_official_error:bool,changed_payload_official_error:bool,
 algebraic_counterproof_claimed:bool,reported_worker_os_rng_calls:u8,signing_entropy_bytes:u8,
 kernel_rng_calls_measured:bool,private_frames_readonly:bool,private_body_hash_log_archive:bool,
 contract_proof_generated:bool,proof_rng:bool,dust:bool,seal:bool,original_application:bool,replay_qualified:bool,
 ledger_ready_intent:bool,network:bool,new_secret_writes:bool,funded_qualified:bool,native_linux_ci:bool,qualified:bool,
}
fn no_tracing()->bool{tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>())}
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
pub(super)fn execute(auth:AuthenticatedReuseGo)->Result<(),Error>{
 if !no_tracing(){return Err(Error::Tracing);}let t=auth.terms();let binding=super::super::super::reuse_binding::ReuseBindingView::from_reuse(&auth).map_err(|_|Error::Material)?;let journal=Dir::open(&t.targets.journal)?;
 let mut consumed=journal.create(&format!("original-list-sdk1-genuine-reuse-{}.consumed",t.operation_slot)).map_err(|_|Error::Consumed)?;
 journal_line(&mut consumed,&journal,serde_json::json!({"schema":"original-list-sdk1-genuine-reuse-consumption/v1",
  "operation_id":t.operation_id,"admission_sha256":auth.body_sha256(),"state":"CONSUMED_NO_RETRY",
  "private_read_may_have_occurred":false,"signing_entropy_may_have_occurred":false,"proof_generation_forbidden":true}))?;
 let result=(||->Result<(),Error>{
  let output=Dir::open(&t.targets.output)?;let mut result_file=output.create(&t.targets.result_basename)?;
  let material=load_canonical_materials(&t.materials)?;
  let produced=Dir::open(&t.produced.directory)?;
  let intent=produced.material(&t.produced.intent,&t.produced.intent_sha256,1048576)?;
  let producer=produced.material(&t.produced.json,&t.produced.json_sha256,262144)?;
  let parameters=Dir::open(&t.parameters.directory)?;
  let params=parameters.material(&t.parameters.file,&t.parameters.sha256,196996)?;
  // Canonical real material+public proof+verifier-onlyparams BEFORE secret READ.
  let inputs=original_proof_reuse::decode_public_inputs(&intent,&producer,&params,&binding).map_err(|_|Error::Material)?;
  let capture_resolver=closed_resolver(material.pk.clone(),material.vk.clone(),material.binary.clone())?;
  let reuse_resolver=closed_resolver(material.pk,material.vk,material.binary)?;
  let roles=BoundReuseRoles{raw:material.raw.clone(),resolver:reuse_resolver,vk:material.verifier.clone(),inputs,admission_sha256:auth.body_sha256().into()};
  let seed=hold_metadata(&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
  let opening=hold_metadata(&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
  journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_READ_NO_RETRY","private_read_may_have_occurred":true,
   "signing_entropy_may_have_occurred":true,"signing_only_bytes":32,"new_contract_proofs":0}))?;
  let mut secrets=Secrets{seed:[0;32],opening:[0;32],signing:[0;32]};
  read_role32(&seed,&t.store,&t.seed,WorkerRole::Seed,&mut secrets.seed)?;read_role32(&opening,&t.store,&t.opening,WorkerRole::Opening,&mut secrets.opening)?;
  let scalar=Fr::from_le_bytes(&secrets.opening).ok_or(Error::Secret)?;
  if scalar.as_le_bytes().as_slice()!=secrets.opening.as_slice()||scalar==Fr::from(0u64)||secrets.seed.iter().all(|b|*b==0){return Err(Error::Secret);}
  let baseline_rng=StdRng::from_seed(secrets.seed);let rng=StdRng::from_seed(secrets.seed);secrets.seed.fill(0);secrets.opening.fill(0);
  OsRng.try_fill_bytes(&mut secrets.signing).map_err(|_|Error::Entropy)?;let mut signing=StdRng::from_seed(secrets.signing);secrets.signing.fill(0);
  if !no_tracing(){return Err(Error::Tracing);}
  let candidate=futures_executor::block_on(build_genuine_original_candidate(baseline_rng,rng,&mut signing,scalar,
   material.verifier,&material.raw,&capture_resolver)).map_err(|_|Error::Capture)?;
  let (matched,observation)=futures_executor::block_on(candidate.observe_signed_original_match(auth.reference(),&material.raw,capture_resolver)).map_err(|_|Error::Capture)?;
  stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
  journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_RETAINED_PROOF_ATTACHMENT_AND_VERIFY","new_contract_proofs":0,"official_verification_may_have_occurred":true}))?;
  // Consumes its OWN retained signed observation, not the public copy below.
  let (continuation,actual)=futures_executor::block_on(original_proof_reuse::reuse_authenticated(matched,&auth,roles)).map_err(|_|Error::Capture)?;
  stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
  unchanged(&produced,&t.produced.intent)?;unchanged(&produced,&t.produced.json)?;unchanged(&parameters,&t.parameters.file)?;
  let receipt=Receipt{schema:"original-list-sdk1-genuine-bound-original-proof-reuse/v1",status:"RETAINED_ORIGINAL_PROOF_VERIFIED_ON_FRESH_GENUINE_CANDIDATE_NO_DUST_OR_APPLICATION",
   operation_id:&t.operation_id,admission_sha256:auth.body_sha256(),source_head:&t.source_head,core_sha256:&t.core_sha256,
   full_source_manifest_sha256:auth.source_manifest_sha256(),normal_elf_sha256:auth.normal_elf_sha256(),canonical_read_sha256:&t.canonical_read_sha256,
   prior_capture_sha256:&t.prior_capture_sha256,genuine_parity_qualification_sha256:&t.genuine_parity_qualification_sha256,
   genuine_parity_report_sha256:&t.genuine_parity_report_sha256,producer_qualification_sha256:&t.producer.qualification_sha256,
   producer_admission_sha256:&t.producer.admission_sha256,retained_intent_sha256:&t.produced.intent_sha256,producer_json_sha256:&t.produced.json_sha256,
   verifier_sha256:&t.materials.verifier_sha256,verifier_parameter_sha256:&t.parameters.sha256,fresh_original_snapshot:&observation.canonical,
   actual_original_call_parent_tagged_bytes:&observation.actual_original_call_parent_tagged_bytes,actual,
   signed_prefix_and_full_original_match:true,actual_normalized_statement_from_sdk:true,retained_proof_payload_unchanged:true,
   reused_proof_verified_on_fresh_candidate:true,original_semantic_members_compared:19,public_fields_compared:468,skips_compared:160,proof_reused:true,
   callback_binding_and_commitment_equal_returned_first_two_fields:true,official_verify_calls:3,changed_first_two_fields_official_error:true,changed_payload_official_error:true,
   algebraic_counterproof_claimed:false,reported_worker_os_rng_calls:1,signing_entropy_bytes:32,kernel_rng_calls_measured:false,
   private_frames_readonly:true,private_body_hash_log_archive:false,contract_proof_generated:false,proof_rng:false,dust:false,seal:false,
   original_application:false,replay_qualified:false,ledger_ready_intent:false,network:false,new_secret_writes:false,funded_qualified:false,native_linux_ci:false,qualified:false};
  let bytes=serde_json::to_vec(&receipt).map_err(|_|Error::Output)?;publish(&output,&t.targets.result_basename,&mut result_file,&bytes)?;
  journal_line(&mut consumed,&journal,serde_json::json!({"state":"REUSED_ORIGINAL_VERIFIED_NO_DUST_NO_APPLY","public_metadata_sha256":sha(&bytes),"new_contract_proofs":0,"official_verify_calls":3,"private_hash_log_archive":false}))?;
  println!("{}",String::from_utf8(bytes).map_err(|_|Error::Output)?);
  // In-process continuation retained THROUGH publication, then dropped. No
  // durable private serialization or Dust/seal/application authority escapes.
  drop(continuation);Ok(())
 })();
 if result.is_err(){let _=journal_line(&mut consumed,&journal,serde_json::json!({"state":"FAILED_CONSUMED_NO_RETRY","private_read_may_have_occurred":true,
  "signing_entropy_may_have_occurred":true,"official_verification_may_have_occurred":true,"new_contract_proofs":0}));}result
}
