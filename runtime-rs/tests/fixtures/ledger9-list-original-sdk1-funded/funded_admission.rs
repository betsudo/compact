// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Distinct authenticated funded-purpose actor. Public parsed data is never auth.
//! SDK embedded14 verification is explicitly baseline-only, not a ceremony claim.
use super::{funded_config as config,worker_admission::{self,Materials,Targets},
 worker_role_io::{PublicDirectoryExpectation,PublicFileExpectation,WorkerRole},
 public_verify_admission::{Produced,Role},genuine_reuse_admission::ReuseProducer,
 canonical_original_snapshot::{self,ParsedCanonicalReference},read_worker_admission::FirstCapture,
 original_proof_reuse::GenuineReference};
use serde::{Serialize,Deserialize};use sha2::{Digest,Sha256};use std::path::Path;
const PURPOSE:&str="genuine-signed-original-retained-proof-dust-seal-default-strict-application-and-replay";
const SCHEMA:&str="original-list-sdk1-funded-original-application-admission/v1";
const REFUSAL_PURPOSE:&str="genuine-signed-original-retained-proof-dust-default-strict-proof-refusals-application-and-replay";
const REFUSAL_SCHEMA:&str="original-list-sdk1-funded-original-proof-refusals-admission/v2";
const FUNDED_Q:&str="16cf7158516dd8ac04dc08d6c9211dc95d5bd1f87d3b528d6fe368414c0e47ab";
// Closed fixed policy, never a generic mutation recipe or a capability.
#[derive(Clone,Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct ProofRefusalPolicy{
 prior_funded_qualification_sha256:String,original_call_payload_one_bit:bool,native_dust_payload_one_bit:bool,
 max_variants:u8,bits_changed_per_variant:u8,max_default_well_formed_calls:u8,max_ledger_apply_calls:u8,
}
impl ProofRefusalPolicy{
 fn fixed()->Self{Self{prior_funded_qualification_sha256:FUNDED_Q.into(),original_call_payload_one_bit:true,
  native_dust_payload_one_bit:true,max_variants:2,bits_changed_per_variant:1,max_default_well_formed_calls:3,max_ledger_apply_calls:2}}
 fn valid(&self)->bool{*self==Self::fixed()}
}
#[derive(Clone,Copy)]enum Profile{Funded,ProofRefusals}
const CORE:&str="256f557dd43b9329cfb21e052b36bfb703c5d22588b2c4bfd88b22601ec0f12c";
const REUSE_Q:&str="f86599d5bbc27b7c667bb4a4fd55a805705cc23f87809e99b1b2165a6ca5c659";
const CURRENT14_SOURCE:&str="4b5552c53f69ba230ddc0ee775220d4b88e2672814e68b3e3686ca35b6d50fe0";
const LEGACY14_SOURCE:&str="481705d42129f6c2daaf5ca7711ff6513a0ba4cbcfa1d858566adc80141fc0a4";
const DUST_DESCRIPTOR:&str="c229c4df058fd9f90f885e2faefa4d9a75327aed44a40af0ae16b01299875d26";
const DUST_PK:&str="3dff9f54add761350ad02621a425d67fe3d656c8145fef8ef147870489ffdc81";
const DUST_VK:&str="d15a1295780549f534287a39c938005e1faa3232be21861573bd0cdb148949cb";
const DUST_IR:&str="d211cacb22391b9db60f945787d98c16d344cbb4790246132117084c080399c1";
const PARENT14:&str="fc253016885ec830e97808c9ec920bb5cab5c21af590380a6cb5eb0538e2b244";
#[derive(Clone,Copy,PartialEq,Eq)]pub(super)enum Error{Unarmed,Arguments,Format,Scope,Signature,Image,Execution}
impl Error{pub(super)fn code(self)->&'static str{match self{
 Self::Unarmed=>"REFUSED: FUNDED_ORIGINAL_UNARMED",Self::Arguments=>"REFUSED: FUNDED_ORIGINAL_NO_ARGUMENTS",
 Self::Format=>"REFUSED: FUNDED_ORIGINAL_FORMAT",Self::Scope=>"REFUSED: FUNDED_ORIGINAL_SCOPE",
 Self::Signature=>"REFUSED: FUNDED_ORIGINAL_ROOT_SIGNATURE",Self::Image=>"REFUSED: FUNDED_ORIGINAL_NORMAL_ELF",
 Self::Execution=>"REFUSED: FUNDED_ORIGINAL_EXECUTION"}}}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Scope{
 pub(crate)readonly_saved_frames:bool,pub(crate)genuine_signed_reconstruction:bool,
 pub(crate)contract_material_init:bool,pub(crate)retained_public_proof_read:bool,
 pub(crate)checked_verifier_parameters_read:bool,pub(crate)sdk_normalize_and_attach_retained_proof:bool,
 pub(crate)official_vk_and_two_refusals:bool,pub(crate)metadata_output:bool,
 pub(crate)signing_entropy:bool,pub(crate)fresh_dust_proof_entropy:bool,pub(crate)fresh_seal_entropy:bool,
 pub(crate)dust_proof:bool,pub(crate)checked_k13_native_proving_only:bool,pub(crate)seal:bool,pub(crate)default_strict_original_application:bool,
 pub(crate)committed_state_replay:bool,pub(crate)embedded_current14_sdk_baseline:bool,
 pub(crate)embedded_legacy14_sdk_baseline:bool,pub(crate)original_proof_generation:bool,
 pub(crate)whole_transaction_prove:bool,pub(crate)network:bool,pub(crate)new_secret_writes:bool,
 pub(crate)generic_cap_widening:bool,pub(crate)ceremony_claim:bool,
}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Limits{
 pub(crate)seconds:u64,pub(crate)sampled_rss_bytes:u64,pub(crate)stdout_bytes:u64,pub(crate)stderr_bytes:u64,
 pub(crate)cpus:u8,pub(crate)max_os_rng_calls:u8,pub(crate)signing_entropy_bytes:u8,
 pub(crate)dust_proof_entropy_bytes:u8,pub(crate)seal_entropy_bytes:u8,pub(crate)max_original_proofs:u8,
 pub(crate)max_dust_proofs:u8,pub(crate)max_transaction_prove_calls:u8,pub(crate)max_sdk_checks:u8,
 pub(crate)max_reuse_callbacks:u8,pub(crate)max_reuse_verify_calls:u8,
 pub(crate)max_default_proof_verifications:u8,pub(crate)max_intent_seals:u8,
}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct DustRoles{
 pub(crate)directory:PublicDirectoryExpectation,pub(crate)prover:PublicFileExpectation,
 pub(crate)verifier:PublicFileExpectation,pub(crate)binary_ir:PublicFileExpectation,
 pub(crate)prover_sha256:String,pub(crate)verifier_sha256:String,pub(crate)binary_ir_sha256:String,
}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct FundedTerms{
 pub(crate)operation_id:String,pub(crate)operation_slot:String,pub(crate)origin_generation_slot:String,
 pub(crate)purpose:String,pub(crate)source_head:String,pub(crate)core_sha256:String,pub(crate)original_fixture_sha256:String,
 pub(crate)raw_ir_sha256:String,pub(crate)sdk_matrix_sha256:String,pub(crate)canonical_read_sha256:String,
 pub(crate)prior_capture_sha256:String,pub(crate)genuine_parity_qualification_sha256:String,pub(crate)genuine_parity_report_sha256:String,
 pub(crate)parameter_family_qualification_sha256:String,pub(crate)segment:u16,pub(crate)expected_address:Vec<u8>,
 pub(crate)expected_parent_tagged:Vec<u8>,pub(crate)expected_ttl:u64,pub(crate)producer:ReuseProducer,pub(crate)produced:Produced,
 pub(crate)store:PublicDirectoryExpectation,pub(crate)seed:PublicFileExpectation,pub(crate)opening:PublicFileExpectation,
 pub(crate)materials:Materials,pub(crate)parameters:Role,pub(crate)targets:Targets,
 pub(crate)dust:DustRoles,pub(crate)dust_parent14:Role,pub(crate)dust_descriptor_sha256:String,
 pub(crate)prior_reuse_qualification_sha256:String,pub(crate)embedded_current14_source_sha256:String,
 pub(crate)embedded_legacy14_source_sha256:String,pub(crate)auxiliary_spend_count:u8,
 pub(crate)scope:Scope,pub(crate)limits:Limits,
}
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct Parsed{schema:String,terms:FundedTerms,full_source_manifest_sha256:String,normal_elf_sha256:String}
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct ParsedRefusals{schema:String,terms:FundedTerms,full_source_manifest_sha256:String,normal_elf_sha256:String,
 proof_refusal_policy:ProofRefusalPolicy}
// Constructor/fields stay private: no old grant, public digest or bool mints this.
pub(crate)struct AuthenticatedFundedGo{
 parsed:Parsed,reference:ParsedCanonicalReference,parity:&'static[u8],body_sha256:String,proof_refusal_policy:Option<ProofRefusalPolicy>,
}
impl AuthenticatedFundedGo{
 pub(crate)fn proof_refusal_policy(&self)->Option<&ProofRefusalPolicy>{self.proof_refusal_policy.as_ref()}
 pub(crate)fn receipt_schema(&self)->&'static str{if self.proof_refusal_policy.is_some(){"original-list-sdk1-funded-original-proof-refusals/v2"}else{"original-list-sdk1-funded-original-application/v1"}}
 pub(crate)fn receipt_status(&self)->&'static str{if self.proof_refusal_policy.is_some(){"ORIGINAL_REUSED_NATIVE_DUST_PROVED_BOTH_DEFAULT_STRICT_PROOF_REFUSALS_APPLIED_COMMITTED_REPLAY_REFUSED"}else{"ORIGINAL_REUSED_NATIVE_DUST_PROVED_SEALED_DEFAULT_STRICT_APPLIED_COMMITTED_REPLAY_REFUSED"}}
 pub(crate)fn terms(&self)->&FundedTerms{&self.parsed.terms}
 pub(crate)fn reference(&self)->&ParsedCanonicalReference{&self.reference}
 pub(crate)fn parity_bytes(&self)->&[u8]{self.parity}
 pub(crate)fn body_sha256(&self)->&str{&self.body_sha256}
 pub(crate)fn source_manifest_sha256(&self)->&str{&self.parsed.full_source_manifest_sha256}
 pub(crate)fn normal_elf_sha256(&self)->&str{&self.parsed.normal_elf_sha256}
}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn hex(s:&str,n:usize)->bool{s.len()==n&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))}
fn file(f:&PublicFileExpectation,name:&str,cap:u64,dev:u64)->Result<(),Error>{
 if f.basename!=name||f.ino==0||f.dev!=dev||f.uid!=1000||f.mode!=0o400||f.nlink!=1||f.bytes==0||f.bytes>cap
  ||!(0..1000000000).contains(&f.mtime_nsec)||!(0..1000000000).contains(&f.ctime_nsec){return Err(Error::Scope);}Ok(())
}
fn scope(s:&Scope,l:&Limits)->bool{
 s.readonly_saved_frames&&s.genuine_signed_reconstruction&&s.contract_material_init&&s.retained_public_proof_read
 &&s.checked_verifier_parameters_read&&s.sdk_normalize_and_attach_retained_proof&&s.official_vk_and_two_refusals
 &&s.metadata_output&&s.signing_entropy&&s.fresh_dust_proof_entropy&&s.fresh_seal_entropy&&s.dust_proof&&s.checked_k13_native_proving_only&&s.seal
 &&s.default_strict_original_application&&s.committed_state_replay&&s.embedded_current14_sdk_baseline
 &&s.embedded_legacy14_sdk_baseline&&!s.original_proof_generation&&!s.whole_transaction_prove&&!s.network
 &&!s.new_secret_writes&&!s.generic_cap_widening&&!s.ceremony_claim
 &&l.seconds==300&&l.sampled_rss_bytes==1610612736&&l.stdout_bytes==262144&&l.stderr_bytes==262144&&l.cpus==2
 &&l.max_os_rng_calls==3&&l.signing_entropy_bytes==32&&l.dust_proof_entropy_bytes==32&&l.seal_entropy_bytes==32
 &&l.max_original_proofs==0&&l.max_dust_proofs==1&&l.max_transaction_prove_calls==0&&l.max_sdk_checks==2
 &&l.max_reuse_callbacks==1&&l.max_reuse_verify_calls==3&&l.max_default_proof_verifications==2&&l.max_intent_seals==2
}
fn refusal_scope(s:&Scope,l:&Limits)->bool{
 // max_sdk_checks counts only the two original ProofPreimage::check lanes:
 // capture delegation and retained attachment. It is not a global SDK-call
 // counter. The separate fixed policy binds three default well_formed calls
 // and two ledger.apply calls; final proof verifier call-site upper bound is 5.
 s.readonly_saved_frames&&s.genuine_signed_reconstruction&&s.contract_material_init&&s.retained_public_proof_read
 &&s.checked_verifier_parameters_read&&s.sdk_normalize_and_attach_retained_proof&&s.official_vk_and_two_refusals
 &&s.metadata_output&&s.signing_entropy&&s.fresh_dust_proof_entropy&&s.fresh_seal_entropy&&s.dust_proof&&s.checked_k13_native_proving_only&&s.seal
 &&s.default_strict_original_application&&s.committed_state_replay&&s.embedded_current14_sdk_baseline
 &&s.embedded_legacy14_sdk_baseline&&!s.original_proof_generation&&!s.whole_transaction_prove&&!s.network
 &&!s.new_secret_writes&&!s.generic_cap_widening&&!s.ceremony_claim
 &&l.seconds==300&&l.sampled_rss_bytes==1610612736&&l.stdout_bytes==262144&&l.stderr_bytes==262144&&l.cpus==2
 &&l.max_os_rng_calls==3&&l.signing_entropy_bytes==32&&l.dust_proof_entropy_bytes==32&&l.seal_entropy_bytes==32
 &&l.max_original_proofs==0&&l.max_dust_proofs==1&&l.max_transaction_prove_calls==0&&l.max_sdk_checks==2
 &&l.max_reuse_callbacks==1&&l.max_reuse_verify_calls==3&&l.max_default_proof_verifications==5&&l.max_intent_seals==2
}
fn validate(t:&FundedTerms)->Result<(),Error>{validate_profile(t,Profile::Funded)}
fn profile(t:&FundedTerms)->Result<Profile,Error>{match t.purpose.as_str(){PURPOSE=>Ok(Profile::Funded),REFUSAL_PURPOSE=>Ok(Profile::ProofRefusals),_=>Err(Error::Scope)}}
fn validate_profile(t:&FundedTerms,p:Profile)->Result<(),Error>{
 let(expected_purpose,scope_ok)=match p{Profile::Funded=>(PURPOSE,scope(&t.scope,&t.limits)),
  Profile::ProofRefusals=>(REFUSAL_PURPOSE,refusal_scope(&t.scope,&t.limits))};
 if !t.operation_id.starts_with("original-list-sdk1-funded-original-")||t.operation_id.len()>128
  ||!t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-')
  ||!hex(&t.operation_slot,32)||!hex(&t.origin_generation_slot,32)||t.operation_slot==t.origin_generation_slot||t.purpose!=expected_purpose
  ||!hex(&t.source_head,40)||t.core_sha256!=CORE||!hex(CORE,64)
  ||t.original_fixture_sha256!="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
  ||t.raw_ir_sha256!="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381"
  ||t.sdk_matrix_sha256!="720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8"
  ||t.canonical_read_sha256!="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6"
  ||t.prior_capture_sha256!="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c"
  ||t.genuine_parity_qualification_sha256!="9707be0bdf97d009eca9d07629329eba5bdd8b593a25b4c30a2a909ec73c9e2f"
  ||t.genuine_parity_report_sha256!="f9efcf77377cf10616e67ca08087c2a9b12bd660daa134ea27028398a6af7d23"
  ||t.parameter_family_qualification_sha256!="15de39c597010b588a53668b794b8231683a74153d764e4cef5592f832c594c4"
  ||t.materials.fresh_keygen_evidence_sha256!="431b5e1241ff520ec595b91206818849ca76f915f99bb3e03b83a7eca377ded5"
  ||t.prior_reuse_qualification_sha256!=REUSE_Q||t.embedded_current14_source_sha256!=CURRENT14_SOURCE
  ||t.embedded_legacy14_source_sha256!=LEGACY14_SOURCE||t.dust_descriptor_sha256!=DUST_DESCRIPTOR
  ||t.segment!=1||t.expected_address.len()!=32||t.expected_parent_tagged.is_empty()||t.expected_parent_tagged.len()>1024
  ||t.auxiliary_spend_count!=1||!scope_ok
  ||t.producer.source_head!="f11bf08f4e9de1335616ac9000ae1fd16165546f"
  ||t.producer.core_sha256!="4486f76918579cff3bb5d728d234953531f2fcb738e6af7ea480ba0f94217af9"
  ||!t.producer.operation_id.starts_with("original-list-sdk1-original-proof-")
  ||t.producer.qualification_sha256!="bd3bd8629083a00c75c0bcef0afde9f04aa5fabd8e3c5b2482ece989beef657a"
  ||[&t.producer.admission_sha256,&t.producer.full_source_manifest_sha256,&t.producer.normal_elf_sha256,
     &t.producer.read_qualification_sha256,&t.produced.intent_sha256,&t.produced.json_sha256,
     &t.materials.prover_sha256,&t.materials.verifier_sha256,&t.materials.binary_ir_sha256].iter().any(|h|!hex(h,64))
  ||t.parameters.sha256!="46b2290933cbed4c378889e4ba971f1a92888331ffb09466acd4ff61a1e2cb42"
  ||t.parameters.file.bytes!=196996||t.materials.raw_ir_sha256!=t.raw_ir_sha256||t.materials.raw_ir.bytes!=15460
  ||t.produced.intent.bytes!=4798||!t.targets.journal_permanent||t.targets.result_max_bytes!=262144
  ||t.targets.result_basename!="original-list-sdk1-funded-original.json"
  ||t.dust.prover_sha256!=DUST_PK||t.dust.verifier_sha256!=DUST_VK||t.dust.binary_ir_sha256!=DUST_IR
  ||t.dust.prover.bytes!=2175878||t.dust.verifier.bytes!=1351||t.dust.binary_ir.bytes!=2584
  ||t.dust_parent14.sha256!=PARENT14||t.dust_parent14.file.bytes!=3146116{return Err(Error::Scope);}
 t.seed.validate(WorkerRole::Seed).map_err(|_|Error::Scope)?;
 t.opening.validate(WorkerRole::Opening).map_err(|_|Error::Scope)?;
 if t.seed.dev!=t.store.dev||t.opening.dev!=t.store.dev||t.targets.journal.nlink!=2||t.targets.output.nlink!=2
  ||(t.seed.dev,t.seed.ino)==(t.opening.dev,t.opening.ino){return Err(Error::Scope);}
 for(f,n,c)in[(&t.materials.prover,"test.prover",64*1024*1024),(&t.materials.verifier,"test.verifier",1048576),
  (&t.materials.binary_ir,"test.bzkir",4*1024*1024),(&t.materials.raw_ir,"test.zkir",15460)]{file(f,n,c,t.materials.directory.dev)?;}
 file(&t.produced.intent,"original-list-sdk1-original-proof-intent.tagged",1048576,t.produced.directory.dev)?;
 file(&t.produced.json,"original-list-sdk1-original-proof-public.json",262144,t.produced.directory.dev)?;
 file(&t.parameters.file,"bls_midnight_2p10",196996,t.parameters.directory.dev)?;
 file(&t.dust.prover,"spend.prover",2175878,t.dust.directory.dev)?;
 file(&t.dust.verifier,"spend.verifier",1351,t.dust.directory.dev)?;
 file(&t.dust.binary_ir,"spend.bzkir",2584,t.dust.directory.dev)?;
 file(&t.dust_parent14.file,"bls_midnight_2p14",3146116,t.dust_parent14.directory.dev)?;
 let dr=[&t.dust.prover,&t.dust.verifier,&t.dust.binary_ir];
 for(i,a)in dr.iter().enumerate(){for b in dr.iter().skip(i+1){if(a.dev,a.ino)==(b.dev,b.ino){return Err(Error::Scope);}}}
 let dirs=[&t.store,&t.materials.directory,&t.produced.directory,&t.parameters.directory,
  &t.targets.journal,&t.targets.output,&t.dust.directory,&t.dust_parent14.directory];
 for d in dirs{d.validate().map_err(|_|Error::Scope)?;}
 for(i,a)in dirs.iter().enumerate(){for(j,b)in dirs.iter().enumerate().skip(i+1){
  // The exact10/14 parameter roles may share their immutable source-owned parent.
  if i==3&&j==7&&*a==*b{
   if(t.parameters.file.dev,t.parameters.file.ino)==(t.dust_parent14.file.dev,t.dust_parent14.file.ino){return Err(Error::Scope);}continue;
  }
  if Path::new(&a.path).starts_with(&b.path)||Path::new(&b.path).starts_with(&a.path)||(a.dev,a.ino)==(b.dev,b.ino){return Err(Error::Scope);}
 }}Ok(())
}
fn parse(raw:&[u8],expected:&[u8])->Result<(Parsed,Option<ProofRefusalPolicy>),Error>{
 if raw.is_empty()||raw.len()>65536||expected.is_empty()||expected.len()>65536{return Err(Error::Format);}
 // Both alternatives deny duplicate/unknown fields. A v1-shaped body cannot
 // acquire v2 authority by changing its schema/purpose or widening one limit.
 let(p,policy)=match canonical_original_snapshot::strict_public_json::<Parsed>(raw,65536){
  Ok(p)=>{if p.schema!=SCHEMA{return Err(Error::Scope);}validate(&p.terms)?;(p,None)},
  Err(_)=>{let p:ParsedRefusals=canonical_original_snapshot::strict_public_json(raw,65536).map_err(|_|Error::Format)?;
   if p.schema!=REFUSAL_SCHEMA||!p.proof_refusal_policy.valid(){return Err(Error::Scope);}
   validate_profile(&p.terms,Profile::ProofRefusals)?;
   (Parsed{schema:p.schema,terms:p.terms,full_source_manifest_sha256:p.full_source_manifest_sha256,
    normal_elf_sha256:p.normal_elf_sha256},Some(p.proof_refusal_policy))}
 };
 let e:FundedTerms=canonical_original_snapshot::strict_public_json(expected,65536).map_err(|_|Error::Format)?;
 validate_profile(&e,profile(&e)?)?;
 if p.terms!=e||!hex(&p.full_source_manifest_sha256,64)||!hex(&p.normal_elf_sha256,64){return Err(Error::Scope);}Ok((p,policy))
}
fn authenticate(p:config::ActiveFunded)->Result<AuthenticatedFundedGo,Error>{
 let e:FundedTerms=canonical_original_snapshot::strict_public_json(p.transport.terms,65536).map_err(|_|Error::Format)?;validate_profile(&e,profile(&e)?)?;
 let dirs=[&e.store.path,&e.materials.directory.path,&e.produced.directory.path,&e.parameters.directory.path,
  &e.targets.journal.path,&e.targets.output.path,&e.dust.directory.path,&e.dust_parent14.directory.path];
 for path in[p.transport.body.path,p.transport.signature.path,p.transport.gpg.path,p.transport.keyring.path,p.transport.home.path]{
  if !Path::new(path).is_absolute()||dirs.iter().any(|d|Path::new(path).starts_with(d)){return Err(Error::Scope);}}
 let forbidden=Path::new(&e.store.path);
 let raw=worker_admission::public_bytes(p.transport.body.path,p.transport.body.cap.min(65536),forbidden).map_err(|_|Error::Format)?;
 let(parsed,proof_refusal_policy)=parse(&raw,p.transport.terms)?;
 worker_admission::verify_signed_public_body(&p.transport,&raw,forbidden).map_err(|_|Error::Signature)?;
 worker_admission::verify_proof_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
 if p.reuse_qualification.is_empty()||p.reuse_qualification.len()>65536||sha(p.reuse_qualification)!=REUSE_Q{return Err(Error::Scope);}
 if proof_refusal_policy.is_some(){let q=p.funded_qualification.ok_or(Error::Scope)?;
   if q.is_empty()||q.len()>65536||sha(q)!=FUNDED_Q{return Err(Error::Scope);}}
  let reference=canonical_original_snapshot::parse_reference(p.read,p.first).map_err(|_|Error::Scope)?;
 let origin:FirstCapture=canonical_original_snapshot::strict_public_json(p.first,65536).map_err(|_|Error::Scope)?;
 if origin.protected_directory_post_generation_metadata!=parsed.terms.store||origin.seed_post_generation_metadata!=parsed.terms.seed
  ||origin.opening_post_generation_metadata!=parsed.terms.opening||origin.authenticated_admission_provenance.sdk_matrix_sha256!=parsed.terms.sdk_matrix_sha256{return Err(Error::Scope);}
 let typed_reference=GenuineReference::parse(p.parity).map_err(|_|Error::Scope)?;
 typed_reference.bind_funded_terms(&parsed.terms).map_err(|_|Error::Scope)?;
 Ok(AuthenticatedFundedGo{parsed,reference,parity:p.parity,body_sha256:sha(&raw),proof_refusal_policy})
}
// Called by the sealed view ONLY with the private authenticated object. Never
// lower a parsed public term set, purpose bool, hash or old capability to auth.
pub(super)fn revalidate_for_view(a:&AuthenticatedFundedGo)->Result<(),()>{
 let p=match(&a.proof_refusal_policy,a.parsed.schema.as_str()){
  (None,SCHEMA)=>Profile::Funded,(Some(policy),REFUSAL_SCHEMA)if policy.valid()=>Profile::ProofRefusals,_=>return Err(())};
 if !hex(a.body_sha256(),64)||!hex(a.source_manifest_sha256(),64)||!hex(a.normal_elf_sha256(),64){return Err(());}
 validate_profile(a.terms(),p).map_err(|_|())
}
pub(super)fn dispatch(arguments:usize)->Result<(),Error>{
 if arguments!=0{return Err(Error::Arguments);}let p=config::active().ok_or(Error::Unarmed)?;
 let auth=authenticate(p)?;super::worker_role_io::execute_authenticated_funded(auth).map_err(|_|Error::Execution)
}
#[cfg(test)]mod tests{use super::*;
 fn public_scope()->Scope{Scope{readonly_saved_frames:true,genuine_signed_reconstruction:true,contract_material_init:true,
  retained_public_proof_read:true,checked_verifier_parameters_read:true,sdk_normalize_and_attach_retained_proof:true,
  official_vk_and_two_refusals:true,metadata_output:true,signing_entropy:true,fresh_dust_proof_entropy:true,
  fresh_seal_entropy:true,dust_proof:true,checked_k13_native_proving_only:true,seal:true,default_strict_original_application:true,committed_state_replay:true,
  embedded_current14_sdk_baseline:true,embedded_legacy14_sdk_baseline:true,original_proof_generation:false,
  whole_transaction_prove:false,network:false,new_secret_writes:false,generic_cap_widening:false,ceremony_claim:false}}
 fn public_limits()->Limits{Limits{seconds:300,sampled_rss_bytes:1610612736,stdout_bytes:262144,stderr_bytes:262144,cpus:2,
  max_os_rng_calls:3,signing_entropy_bytes:32,dust_proof_entropy_bytes:32,seal_entropy_bytes:32,max_original_proofs:0,
  max_dust_proofs:1,max_transaction_prove_calls:0,max_sdk_checks:2,max_reuse_callbacks:1,max_reuse_verify_calls:3,
  max_default_proof_verifications:2,max_intent_seals:2}}
 #[test]fn funded_closed_before_public_or_private_io(){assert!(config::active().is_none());assert!(matches!(dispatch(0),Err(Error::Unarmed)));assert!(matches!(dispatch(1),Err(Error::Arguments)));}
 #[test]fn funded_scope_requires_each_new_authority_and_no_old_scope_conversion(){
  let s=public_scope();let l=public_limits();assert!(scope(&s,&l));
  for field in["dust_proof","checked_k13_native_proving_only","seal","default_strict_original_application","committed_state_replay","embedded_current14_sdk_baseline","embedded_legacy14_sdk_baseline"]{
   let mut x=serde_json::to_value(public_scope()).unwrap();x[field]=serde_json::json!(false);
   let x:Scope=serde_json::from_value(x).unwrap();assert!(!scope(&x,&l));
  }
  for field in["original_proof_generation","whole_transaction_prove","network","new_secret_writes","generic_cap_widening","ceremony_claim"]{
   let mut x=serde_json::to_value(public_scope()).unwrap();x[field]=serde_json::json!(true);
   let x:Scope=serde_json::from_value(x).unwrap();assert!(!scope(&x,&l));
  }
 }
 #[test]fn funded_limits_bind_independent_entropy_and_exact_counts(){
  let s=public_scope();let mut l=public_limits();assert!(scope(&s,&l));
  l.max_os_rng_calls=1;assert!(!scope(&s,&l));l=public_limits();l.dust_proof_entropy_bytes=0;assert!(!scope(&s,&l));
  l=public_limits();l.max_dust_proofs=2;assert!(!scope(&s,&l));l=public_limits();l.max_original_proofs=1;assert!(!scope(&s,&l));
  l=public_limits();l.max_default_proof_verifications=1;assert!(!scope(&s,&l));
 }
 #[test]fn funded_wire_rejects_old_schema_duplicate_unknown_and_numeric_bool(){
  for raw in[br#"{"schema":"original-list-sdk1-genuine-bound-proof-reuse-admission/v1","terms":{}}"#.as_slice(),
   br#"{"schema":"x","schema":"x"}"#.as_slice()]{assert!(parse(raw,b"{}").is_err());}
  let raw=serde_json::to_vec(&public_scope()).unwrap();let mut x=serde_json::to_value(public_scope()).unwrap();
  x["new_authority"]=serde_json::json!(true);assert!(canonical_original_snapshot::strict_public_json::<Scope>(&serde_json::to_vec(&x).unwrap(),65536).is_err());
  let duplicate=format!("{{\"dust_proof\":true,{}",std::str::from_utf8(&raw).unwrap().trim_start_matches('{'));
  assert!(canonical_original_snapshot::strict_public_json::<Scope>(duplicate.as_bytes(),65536).is_err());
  let mut x=serde_json::to_value(public_scope()).unwrap();x["seal"]=serde_json::json!(1);
  assert!(canonical_original_snapshot::strict_public_json::<Scope>(&serde_json::to_vec(&x).unwrap(),65536).is_err());
 }
 #[test]fn funded_role_metadata_refuses_nul_wrong_native_size_and_host_owner(){
  let mut f=PublicFileExpectation{basename:"spend.verifier".into(),dev:29,ino:2,uid:1000,mode:0o400,nlink:1,bytes:1351,
   mtime:1,mtime_nsec:0,ctime:1,ctime_nsec:0};assert!(file(&f,"spend.verifier",1351,29).is_ok());
  f.basename.push('\0');assert!(file(&f,"spend.verifier",1351,29).is_err());f.basename="spend.verifier".into();
  f.uid=501;assert!(file(&f,"spend.verifier",1351,29).is_err());f.uid=1000;f.bytes=1352;assert!(file(&f,"spend.verifier",1351,29).is_err());
 }
  #[test]fn refusal_profile_does_not_widen_legacy_authority(){
   let s=public_scope();let mut l=public_limits();assert!(!refusal_scope(&s,&l));
   l.max_default_proof_verifications=5;assert!(refusal_scope(&s,&l));assert!(!scope(&s,&l));
   l.max_sdk_checks=3;assert!(!refusal_scope(&s,&l));
  }
  #[test]fn refusal_policy_rejects_missing_duplicate_unknown_and_widened_controls(){
   let fixed=ProofRefusalPolicy::fixed();let bytes=serde_json::to_vec(&fixed).unwrap();
   let parsed:ProofRefusalPolicy=canonical_original_snapshot::strict_public_json(&bytes,65536).unwrap();assert!(parsed.valid());
   for field in["max_variants","bits_changed_per_variant","max_default_well_formed_calls","max_ledger_apply_calls"]{
    let mut x=serde_json::to_value(&fixed).unwrap();x[field]=serde_json::json!(99);
    let p:ProofRefusalPolicy=serde_json::from_value(x).unwrap();assert!(!p.valid());
   }
   let mut x=serde_json::to_value(&fixed).unwrap();x.as_object_mut().unwrap().remove("original_call_payload_one_bit");
   assert!(canonical_original_snapshot::strict_public_json::<ProofRefusalPolicy>(&serde_json::to_vec(&x).unwrap(),65536).is_err());
   let mut x=serde_json::to_value(&fixed).unwrap();x["new_authority"]=serde_json::json!(true);
   assert!(canonical_original_snapshot::strict_public_json::<ProofRefusalPolicy>(&serde_json::to_vec(&x).unwrap(),65536).is_err());
   let duplicate=format!("{{\"max_variants\":2,{}",std::str::from_utf8(&bytes).unwrap().trim_start_matches('{'));
   assert!(canonical_original_snapshot::strict_public_json::<ProofRefusalPolicy>(duplicate.as_bytes(),65536).is_err());
  }
}
