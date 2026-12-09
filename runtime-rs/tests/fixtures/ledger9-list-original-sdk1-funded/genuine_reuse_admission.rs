// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! New real-GPG/source/image-bound one-use reuse domain; no old grant conversion.
use super::{genuine_reuse_config as config,worker_admission::{self,Materials,Targets},
 worker_role_io::{PublicDirectoryExpectation,PublicFileExpectation,WorkerRole},
 public_verify_admission::{Produced,Role},canonical_original_snapshot::{self,ParsedCanonicalReference},
 read_worker_admission::FirstCapture,original_proof_reuse::GenuineReference};
use serde::{Serialize,Deserialize};use sha2::{Digest,Sha256};use std::path::Path;
const PURPOSE:&str="genuine-signed-original-proof-reuse-and-verification-no-new-proof-or-application";
const SCHEMA:&str="original-list-sdk1-genuine-bound-proof-reuse-admission/v1";
const CORE:&str="256f557dd43b9329cfb21e052b36bfb703c5d22588b2c4bfd88b22601ec0f12c";
#[derive(Clone,Copy,PartialEq,Eq)]pub(super)enum Error{Unarmed,Arguments,Format,Scope,Signature,Image,Execution}
impl Error{pub(super)fn code(self)->&'static str{match self{
 Self::Unarmed=>"REFUSED: GENUINE_PROOF_REUSE_UNARMED",Self::Arguments=>"REFUSED: GENUINE_PROOF_REUSE_NO_ARGUMENTS",
 Self::Format=>"REFUSED: GENUINE_PROOF_REUSE_FORMAT",Self::Scope=>"REFUSED: GENUINE_PROOF_REUSE_SCOPE",
 Self::Signature=>"REFUSED: GENUINE_PROOF_REUSE_ROOT_SIGNATURE",Self::Image=>"REFUSED: GENUINE_PROOF_REUSE_NORMAL_ELF",
 Self::Execution=>"REFUSED: GENUINE_PROOF_REUSE_EXECUTION"}}}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct ReuseProducer{pub(crate)source_head:String,pub(crate)core_sha256:String,pub(crate)operation_id:String,
 pub(crate)admission_sha256:String,pub(crate)full_source_manifest_sha256:String,pub(crate)normal_elf_sha256:String,
 pub(crate)qualification_sha256:String,pub(crate)read_qualification_sha256:String}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Scope{pub(crate)readonly_saved_frames:bool,pub(crate)genuine_signed_reconstruction:bool,
 pub(crate)contract_material_init:bool,pub(crate)retained_public_proof_read:bool,pub(crate)checked_verifier_parameters_read:bool,
 pub(crate)sdk_normalize_and_attach_retained_proof:bool,pub(crate)official_vk_and_two_refusals:bool,
 pub(crate)signing_only_entropy:bool,pub(crate)metadata_output:bool,pub(crate)proof_generation:bool,pub(crate)proof_rng:bool,
 pub(crate)dust:bool,pub(crate)seal:bool,pub(crate)apply:bool,pub(crate)replay:bool,pub(crate)network:bool,pub(crate)new_secret_writes:bool}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Limits{pub(crate)seconds:u64,pub(crate)sampled_rss_bytes:u64,pub(crate)stdout_bytes:u64,pub(crate)stderr_bytes:u64,
 pub(crate)cpus:u8,pub(crate)max_os_rng_calls:u8,pub(crate)signing_entropy_bytes:u8,pub(crate)max_sdk_checks:u8,
 pub(crate)max_reuse_callbacks:u8,pub(crate)max_verify_calls:u8}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct ReuseTerms{pub(crate)operation_id:String,pub(crate)operation_slot:String,pub(crate)origin_generation_slot:String,
 pub(crate)purpose:String,pub(crate)source_head:String,pub(crate)core_sha256:String,pub(crate)original_fixture_sha256:String,
 pub(crate)raw_ir_sha256:String,pub(crate)sdk_matrix_sha256:String,pub(crate)canonical_read_sha256:String,
 pub(crate)prior_capture_sha256:String,pub(crate)genuine_parity_qualification_sha256:String,pub(crate)genuine_parity_report_sha256:String,
 pub(crate)parameter_family_qualification_sha256:String,pub(crate)segment:u16,pub(crate)expected_address:Vec<u8>,
 pub(crate)expected_parent_tagged:Vec<u8>,pub(crate)expected_ttl:u64,pub(crate)producer:ReuseProducer,pub(crate)produced:Produced,
 pub(crate)store:PublicDirectoryExpectation,pub(crate)seed:PublicFileExpectation,pub(crate)opening:PublicFileExpectation,
 pub(crate)materials:Materials,pub(crate)parameters:Role,pub(crate)targets:Targets,pub(crate)scope:Scope,pub(crate)limits:Limits}
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]struct Parsed{schema:String,terms:ReuseTerms,full_source_manifest_sha256:String,normal_elf_sha256:String}
pub(crate)struct AuthenticatedReuseGo{parsed:Parsed,reference:ParsedCanonicalReference,parity:&'static[u8],body_sha256:String}
impl AuthenticatedReuseGo{
 pub(crate)fn terms(&self)->&ReuseTerms{&self.parsed.terms}pub(crate)fn reference(&self)->&ParsedCanonicalReference{&self.reference}
 pub(crate)fn parity_bytes(&self)->&[u8]{self.parity}pub(crate)fn body_sha256(&self)->&str{&self.body_sha256}
 pub(crate)fn source_manifest_sha256(&self)->&str{&self.parsed.full_source_manifest_sha256}
 pub(crate)fn normal_elf_sha256(&self)->&str{&self.parsed.normal_elf_sha256}
}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn hex(s:&str,n:usize)->bool{s.len()==n&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))}
fn file(f:&PublicFileExpectation,name:&str,cap:u64,dev:u64)->Result<(),Error>{
 if f.basename!=name||f.ino==0||f.dev!=dev||f.uid!=1000||f.mode!=0o400||f.nlink!=1||f.bytes==0||f.bytes>cap
  ||!(0..1000000000).contains(&f.mtime_nsec)||!(0..1000000000).contains(&f.ctime_nsec){return Err(Error::Scope);}Ok(())
}
fn scope(s:&Scope,l:&Limits)->bool{s.readonly_saved_frames&&s.genuine_signed_reconstruction&&s.contract_material_init&&s.retained_public_proof_read
 &&s.checked_verifier_parameters_read&&s.sdk_normalize_and_attach_retained_proof&&s.official_vk_and_two_refusals&&s.signing_only_entropy&&s.metadata_output
 &&!s.proof_generation&&!s.proof_rng&&!s.dust&&!s.seal&&!s.apply&&!s.replay&&!s.network&&!s.new_secret_writes
 &&l.seconds==300&&l.sampled_rss_bytes==1610612736&&l.stdout_bytes==262144&&l.stderr_bytes==262144&&l.cpus==2
 &&l.max_os_rng_calls==1&&l.signing_entropy_bytes==32&&l.max_sdk_checks==2&&l.max_reuse_callbacks==1&&l.max_verify_calls==3}
fn validate(t:&ReuseTerms)->Result<(),Error>{
 if !t.operation_id.starts_with("original-list-sdk1-genuine-reuse-")||t.operation_id.len()>128||!t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-')
  ||!hex(&t.operation_slot,32)||!hex(&t.origin_generation_slot,32)||t.operation_slot==t.origin_generation_slot||t.purpose!=PURPOSE
  ||!hex(&t.source_head,40)||t.core_sha256!=CORE||t.original_fixture_sha256!="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
  ||t.raw_ir_sha256!="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381"
  ||t.sdk_matrix_sha256!="720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8"
  ||t.canonical_read_sha256!="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6"
  ||t.prior_capture_sha256!="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c"
  ||t.genuine_parity_qualification_sha256!="9707be0bdf97d009eca9d07629329eba5bdd8b593a25b4c30a2a909ec73c9e2f"
  ||t.genuine_parity_report_sha256!="f9efcf77377cf10616e67ca08087c2a9b12bd660daa134ea27028398a6af7d23"
  ||t.parameter_family_qualification_sha256!="15de39c597010b588a53668b794b8231683a74153d764e4cef5592f832c594c4"
  ||t.materials.fresh_keygen_evidence_sha256!="431b5e1241ff520ec595b91206818849ca76f915f99bb3e03b83a7eca377ded5"
  ||t.segment!=1||t.expected_address.len()!=32||t.expected_parent_tagged.is_empty()||t.expected_parent_tagged.len()>1024||!scope(&t.scope,&t.limits)
  ||t.producer.source_head!="f11bf08f4e9de1335616ac9000ae1fd16165546f"
  ||t.producer.core_sha256!="4486f76918579cff3bb5d728d234953531f2fcb738e6af7ea480ba0f94217af9"
  ||!t.producer.operation_id.starts_with("original-list-sdk1-original-proof-")
  ||t.producer.qualification_sha256!="bd3bd8629083a00c75c0bcef0afde9f04aa5fabd8e3c5b2482ece989beef657a"
  ||[&t.producer.admission_sha256,&t.producer.full_source_manifest_sha256,&t.producer.normal_elf_sha256,&t.producer.read_qualification_sha256,
     &t.produced.intent_sha256,&t.produced.json_sha256,&t.materials.prover_sha256,&t.materials.verifier_sha256,&t.materials.binary_ir_sha256].iter().any(|h|!hex(h,64))
  ||t.parameters.sha256!="46b2290933cbed4c378889e4ba971f1a92888331ffb09466acd4ff61a1e2cb42"
  ||t.parameters.file.bytes!=196996||t.materials.raw_ir_sha256!=t.raw_ir_sha256||t.materials.raw_ir.bytes!=15460
  ||t.produced.intent.bytes!=4798||!t.targets.journal_permanent||t.targets.result_max_bytes!=262144
  ||t.targets.result_basename!="original-list-sdk1-genuine-bound-proof-reuse.json"{return Err(Error::Scope);}
 t.seed.validate(WorkerRole::Seed).map_err(|_|Error::Scope)?;t.opening.validate(WorkerRole::Opening).map_err(|_|Error::Scope)?;
 if t.seed.dev!=t.store.dev||t.opening.dev!=t.store.dev||t.targets.journal.nlink!=2||t.targets.output.nlink!=2
  ||(t.seed.dev,t.seed.ino)==(t.opening.dev,t.opening.ino){return Err(Error::Scope);}
 for(f,n,c)in[(&t.materials.prover,"test.prover",64*1024*1024),(&t.materials.verifier,"test.verifier",1048576),
  (&t.materials.binary_ir,"test.bzkir",4*1024*1024),(&t.materials.raw_ir,"test.zkir",15460)]{file(f,n,c,t.materials.directory.dev)?;}
 file(&t.produced.intent,"original-list-sdk1-original-proof-intent.tagged",1048576,t.produced.directory.dev)?;
 file(&t.produced.json,"original-list-sdk1-original-proof-public.json",262144,t.produced.directory.dev)?;
 file(&t.parameters.file,"bls_midnight_2p10",196996,t.parameters.directory.dev)?;
 let dirs=[&t.store,&t.materials.directory,&t.produced.directory,&t.parameters.directory,&t.targets.journal,&t.targets.output];
 for d in dirs{d.validate().map_err(|_|Error::Scope)?;}
 for(i,a)in dirs.iter().enumerate(){for b in dirs.iter().skip(i+1){if Path::new(&a.path).starts_with(&b.path)||Path::new(&b.path).starts_with(&a.path)||(a.dev,a.ino)==(b.dev,b.ino){return Err(Error::Scope);}}}Ok(())
}
fn parse(raw:&[u8],expected:&[u8])->Result<Parsed,Error>{
 if raw.is_empty()||raw.len()>65536||expected.is_empty()||expected.len()>65536{return Err(Error::Format);}
 let p:Parsed=canonical_original_snapshot::strict_public_json(raw,65536).map_err(|_|Error::Format)?;
 let e:ReuseTerms=canonical_original_snapshot::strict_public_json(expected,65536).map_err(|_|Error::Format)?;
 validate(&p.terms)?;validate(&e)?;
 if p.schema!=SCHEMA||p.terms!=e||!hex(&p.full_source_manifest_sha256,64)||!hex(&p.normal_elf_sha256,64){return Err(Error::Scope);}Ok(p)
}
fn authenticate(p:config::ActiveReuse)->Result<AuthenticatedReuseGo,Error>{
 let e:ReuseTerms=canonical_original_snapshot::strict_public_json(p.transport.terms,65536).map_err(|_|Error::Format)?;validate(&e)?;
 let dirs=[&e.store.path,&e.materials.directory.path,&e.produced.directory.path,&e.parameters.directory.path,&e.targets.journal.path,&e.targets.output.path];
 for path in[p.transport.body.path,p.transport.signature.path,p.transport.gpg.path,p.transport.keyring.path,p.transport.home.path]{
  if !Path::new(path).is_absolute()||dirs.iter().any(|d|Path::new(path).starts_with(d)){return Err(Error::Scope);}}
 let forbidden=Path::new(&e.store.path);
 let raw=worker_admission::public_bytes(p.transport.body.path,p.transport.body.cap.min(65536),forbidden).map_err(|_|Error::Format)?;
 let parsed=parse(&raw,p.transport.terms)?;
 worker_admission::verify_signed_public_body(&p.transport,&raw,forbidden).map_err(|_|Error::Signature)?;
 worker_admission::verify_proof_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
 let reference=canonical_original_snapshot::parse_reference(p.read,p.first).map_err(|_|Error::Scope)?;
 let origin:FirstCapture=canonical_original_snapshot::strict_public_json(p.first,65536).map_err(|_|Error::Scope)?;
 if origin.protected_directory_post_generation_metadata!=parsed.terms.store||origin.seed_post_generation_metadata!=parsed.terms.seed
  ||origin.opening_post_generation_metadata!=parsed.terms.opening||origin.authenticated_admission_provenance.sdk_matrix_sha256!=parsed.terms.sdk_matrix_sha256{return Err(Error::Scope);}
 let typed_reference=GenuineReference::parse(p.parity).map_err(|_|Error::Scope)?;typed_reference.bind_terms(&parsed.terms).map_err(|_|Error::Scope)?;
 Ok(AuthenticatedReuseGo{parsed,reference,parity:p.parity,body_sha256:sha(&raw)})
}
pub(super)fn dispatch(arguments:usize)->Result<(),Error>{if arguments!=0{return Err(Error::Arguments);}
 let p=config::active().ok_or(Error::Unarmed)?;let auth=authenticate(p)?;
 super::worker_role_io::execute_authenticated_genuine_reuse(auth).map_err(|_|Error::Execution)
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn reuse_is_closed_before_even_public_or_sdk_io(){assert!(config::active().is_none());assert!(matches!(dispatch(0),Err(Error::Unarmed)));assert!(matches!(dispatch(1),Err(Error::Arguments)));}
 #[test]fn old_partial_and_duplicate_auth_headers_refuse(){
  for x in [br#"{"schema":"original-list-sdk1-original-proof-admission/v1","terms":{}}"#.as_slice(),
   br#"{"schema":"x","schema":"x"}"#.as_slice()]{assert!(parse(x,b"{}").is_err());}
  assert!(!hex("../old",32));assert!(!hex("0",64));
 }
 #[test]fn exact_public_role_policy_precedes_reads(){
  let mut f=PublicFileExpectation{basename:"test.verifier".into(),dev:29,ino:1,uid:1000,mode:256,nlink:1,bytes:1353,mtime:1,mtime_nsec:0,ctime:1,ctime_nsec:0};
  assert!(file(&f,"test.verifier",1048576,29).is_ok());f.mtime_nsec=1000000000;assert!(file(&f,"test.verifier",1048576,29).is_err());
  f.mtime_nsec=0;f.basename="test.verifier\0".into();assert!(file(&f,"test.verifier",1048576,29).is_err());f.basename="test.verifier".into();assert!(file(&f,"test.verifier",1048576,30).is_err());
 }
 fn public_scope()->Scope{Scope{readonly_saved_frames:true,genuine_signed_reconstruction:true,contract_material_init:true,
 retained_public_proof_read:true,checked_verifier_parameters_read:true,sdk_normalize_and_attach_retained_proof:true,
 official_vk_and_two_refusals:true,signing_only_entropy:true,metadata_output:true,proof_generation:false,proof_rng:false,
 dust:false,seal:false,apply:false,replay:false,network:false,new_secret_writes:false}}
 fn public_limits()->Limits{Limits{seconds:300,sampled_rss_bytes:1610612736,stdout_bytes:262144,stderr_bytes:262144,
 cpus:2,max_os_rng_calls:1,signing_entropy_bytes:32,max_sdk_checks:2,max_reuse_callbacks:1,max_verify_calls:3}}
 #[test]fn no_proving_or_entropy_budget_escalation_from_reuse_scope(){
  let s=public_scope();let l=public_limits();assert!(scope(&s,&l));
  let mut x=public_scope();x.proof_generation=true;assert!(!scope(&x,&l));x=public_scope();x.proof_rng=true;assert!(!scope(&x,&l));
  x=public_scope();x.dust=true;assert!(!scope(&x,&l));x=public_scope();x.sdk_normalize_and_attach_retained_proof=false;assert!(!scope(&x,&l));
  let mut b=public_limits();b.max_os_rng_calls=2;assert!(!scope(&s,&b));b=public_limits();b.max_verify_calls=4;assert!(!scope(&s,&b));
 }
 #[test]fn scope_unknown_duplicate_or_numeric_boolean_refuses_without_auth(){
  let raw=serde_json::to_vec(&public_scope()).unwrap();assert!(canonical_original_snapshot::strict_public_json::<Scope>(&raw,65536).is_ok());
  let mut extra=serde_json::to_value(public_scope()).unwrap();extra["new_authority"]=serde_json::json!(true);
  assert!(canonical_original_snapshot::strict_public_json::<Scope>(&serde_json::to_vec(&extra).unwrap(),65536).is_err());
  let duplicate=format!("{{\"proof_generation\":false,{}",std::str::from_utf8(&raw).unwrap().trim_start_matches('{'));
  assert!(canonical_original_snapshot::strict_public_json::<Scope>(duplicate.as_bytes(),65536).is_err());
  let mut numeric=serde_json::to_value(public_scope()).unwrap();numeric["proof_generation"]=serde_json::json!(0);
  assert!(canonical_original_snapshot::strict_public_json::<Scope>(&serde_json::to_vec(&numeric).unwrap(),65536).is_err());
 }

}

// Revalidate the COMPLETE old purpose/scope/limits before private lowering.
pub(super)fn revalidate_for_view(auth:&AuthenticatedReuseGo)->Result<(),()>{
 validate(auth.terms()).map_err(|_|())
}
