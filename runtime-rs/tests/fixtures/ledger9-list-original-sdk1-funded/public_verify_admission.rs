// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Distinct public-only actual-GPG verification capability; no private role.
use super::{public_verify_config as config,worker_admission,
    worker_role_io::{PublicDirectoryExpectation,PublicFileExpectation},
    canonical_original_snapshot::{self,ParsedCanonicalReference}};
use serde::{Serialize,Deserialize};use sha2::{Digest,Sha256};
use std::{path::Path,fs::File,io::Read};
#[derive(Clone,Copy,PartialEq,Eq)]pub(super) enum Error{Unarmed,Arguments,Format,Scope,Signature,Image,Execution}
impl Error{pub(super) fn code(self)->&'static str{match self{
    Self::Unarmed=>"REFUSED: PUBLIC_INTENT_VERIFY_UNARMED",Self::Arguments=>"REFUSED: PUBLIC_INTENT_VERIFY_NO_ARGUMENTS",
    Self::Format=>"REFUSED: PUBLIC_INTENT_VERIFY_FORMAT",Self::Scope=>"REFUSED: PUBLIC_INTENT_VERIFY_SCOPE",
    Self::Signature=>"REFUSED: PUBLIC_INTENT_VERIFY_ROOT_SIGNATURE",Self::Image=>"REFUSED: PUBLIC_INTENT_VERIFY_ELF",
    Self::Execution=>"REFUSED: PUBLIC_INTENT_VERIFY_EXECUTION"}}}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct Role{pub(crate) directory:PublicDirectoryExpectation,pub(crate) file:PublicFileExpectation,pub(crate) sha256:String}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct Produced{pub(crate) directory:PublicDirectoryExpectation,
    pub(crate) intent:PublicFileExpectation,pub(crate) intent_sha256:String,
    pub(crate) json:PublicFileExpectation,pub(crate) json_sha256:String}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct ProducerBinding{pub(crate) operation_id:String,pub(crate) admission_sha256:String,
    pub(crate) full_source_manifest_sha256:String,pub(crate) normal_elf_sha256:String,
    pub(crate) qualification_sha256:String,pub(crate) read_qualification_sha256:String}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct Limits{pub(crate) seconds:u64,pub(crate) sampled_rss_bytes:u64,pub(crate) stdout_bytes:u64,
    pub(crate) stderr_bytes:u64,pub(crate) cpus:u8,pub(crate) max_verify_calls:u8,pub(crate) max_worker_os_rng_calls:u8}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct Scope{pub(crate) public_marker_read:bool,pub(crate) producer_json_read:bool,pub(crate) vk_read:bool,
    pub(crate) checked_srs_read:bool,pub(crate) official_verify_and_two_refusals:bool,pub(crate) metadata_output:bool,
    pub(crate) private_seed_opening_read:bool,pub(crate) entropy:bool,pub(crate) keygen:bool,pub(crate) prove:bool,
    pub(crate) dust:bool,pub(crate) apply:bool,pub(crate) seal:bool,pub(crate) network:bool,pub(crate) new_private_writes:bool}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct Targets{pub(crate) journal:PublicDirectoryExpectation,pub(crate) output:PublicDirectoryExpectation,
    pub(crate) journal_permanent:bool,pub(crate) basename:String,pub(crate) max_bytes:u64}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate) struct VerifyTerms{pub(crate) operation_id:String,pub(crate) operation_slot:String,pub(crate) purpose:String,
    pub(crate) source_head:String,pub(crate) sdk_matrix_sha256:String,pub(crate) producer_core_sha256:String,
    pub(crate) canonical_read_sha256:String,pub(crate) prior_capture_sha256:String,pub(crate) fresh_keygen_qualification_sha256:String,
    pub(crate) parameter_family_qualification_sha256:String,pub(crate) segment:u16,pub(crate) expected_address:Vec<u8>,
    pub(crate) expected_parent_tagged:Vec<u8>,pub(crate) expected_ttl:u64,pub(crate) producer:ProducerBinding,
    pub(crate) produced:Produced,pub(crate) verifier:Role,pub(crate) parameters:Role,
    pub(crate) targets:Targets,pub(crate) scope:Scope,pub(crate) limits:Limits}
#[derive(Deserialize)]#[serde(deny_unknown_fields)]struct Parsed{schema:String,terms:VerifyTerms,full_source_manifest_sha256:String,normal_elf_sha256:String}
pub(crate) struct AuthenticatedVerifyGo{parsed:Parsed,reference:ParsedCanonicalReference,body_sha256:String}
impl AuthenticatedVerifyGo{
    pub(crate) fn terms(&self)->&VerifyTerms{&self.parsed.terms}pub(crate) fn reference(&self)->&ParsedCanonicalReference{&self.reference}
    pub(crate) fn body_sha256(&self)->&str{&self.body_sha256}
    pub(crate) fn source_manifest_sha256(&self)->&str{&self.parsed.full_source_manifest_sha256}
    pub(crate) fn normal_elf_sha256(&self)->&str{&self.parsed.normal_elf_sha256}
}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn digest(s:&str)->bool{s.len()==64&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c))}
fn slot(s:&str)->bool{s.len()==32&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c))}
fn file(f:&PublicFileExpectation,n:&str,cap:u64)->Result<(),Error>{if f.basename!=n||f.ino==0||f.uid!=1000||f.mode!=0o400||f.nlink!=1||f.bytes==0||f.bytes>cap
    ||!(0..1000000000).contains(&f.mtime_nsec)||!(0..1000000000).contains(&f.ctime_nsec){return Err(Error::Scope);}Ok(())}
fn scope(s:&Scope,l:&Limits)->bool{s.public_marker_read&&s.producer_json_read&&s.vk_read&&s.checked_srs_read&&s.official_verify_and_two_refusals&&s.metadata_output
    &&!s.private_seed_opening_read&&!s.entropy&&!s.keygen&&!s.prove&&!s.dust&&!s.apply&&!s.seal&&!s.network&&!s.new_private_writes
    &&l.seconds==120&&l.sampled_rss_bytes==536870912&&l.stdout_bytes==65536&&l.stderr_bytes==65536&&l.cpus==2&&l.max_verify_calls==3&&l.max_worker_os_rng_calls==0}
fn validate(t:&VerifyTerms)->Result<(),Error>{
    if !t.operation_id.starts_with("original-list-sdk1-public-verify-")||t.operation_id.len()>128
        ||!t.operation_id.bytes().all(|c|c.is_ascii_alphanumeric()||c==b'-')||!slot(&t.operation_slot)
        ||t.purpose!="public-original-intent-vk-verify-and-two-official-refusals-only"
        ||t.source_head!="f11bf08f4e9de1335616ac9000ae1fd16165546f"
        ||t.sdk_matrix_sha256!="720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8"
        ||t.producer_core_sha256!="4486f76918579cff3bb5d728d234953531f2fcb738e6af7ea480ba0f94217af9"
        ||t.canonical_read_sha256!="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6"
        ||t.prior_capture_sha256!="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c"
        ||t.fresh_keygen_qualification_sha256!="431b5e1241ff520ec595b91206818849ca76f915f99bb3e03b83a7eca377ded5"
        ||t.parameter_family_qualification_sha256!="15de39c597010b588a53668b794b8231683a74153d764e4cef5592f832c594c4"
        ||t.segment!=1||t.expected_address.len()!=32||t.expected_parent_tagged.is_empty()||t.expected_parent_tagged.len()>1024||!scope(&t.scope,&t.limits)
        ||!t.producer.operation_id.starts_with("original-list-sdk1-original-proof-")||t.producer.operation_id==t.operation_id
        ||!digest(&t.producer.admission_sha256)||!digest(&t.producer.full_source_manifest_sha256)||!digest(&t.producer.normal_elf_sha256)
        ||!digest(&t.producer.qualification_sha256)||!digest(&t.producer.read_qualification_sha256)
        ||!digest(&t.produced.intent_sha256)||!digest(&t.produced.json_sha256)||!digest(&t.verifier.sha256)
        ||t.parameters.sha256!="46b2290933cbed4c378889e4ba971f1a92888331ffb09466acd4ff61a1e2cb42"
        ||t.parameters.file.bytes!=196996||!t.targets.journal_permanent
        ||t.targets.basename!="original-list-sdk1-public-verification.json"||t.targets.max_bytes!=65536{return Err(Error::Scope);}
    file(&t.produced.intent,"original-list-sdk1-original-proof-intent.tagged",1048576)?;
    file(&t.produced.json,"original-list-sdk1-original-proof-public.json",262144)?;
    file(&t.verifier.file,"test.verifier",1048576)?;file(&t.parameters.file,"bls_midnight_2p10",196996)?;
    let dirs=[&t.produced.directory,&t.verifier.directory,&t.parameters.directory,&t.targets.journal,&t.targets.output];
    for d in dirs{d.validate().map_err(|_|Error::Scope)?;}
    for(i,a)in dirs.iter().enumerate(){for b in dirs.iter().skip(i+1){if Path::new(&a.path).starts_with(&b.path)||Path::new(&b.path).starts_with(&a.path)||(a.dev,a.ino)==(b.dev,b.ino){return Err(Error::Scope);}}}Ok(())
}
// Verification-only160MiB cap. GEN/READ128MiB helper is unchanged. Root may
// mechanically share the separately reviewed proof-specific160 helper later.
fn image(expected:&str)->Result<(),Error>{let mut b=Vec::new();File::open("/proc/self/exe").map_err(|_|Error::Image)?
    .take(160*1024*1024+1).read_to_end(&mut b).map_err(|_|Error::Image)?;
    if b.len()>160*1024*1024||sha(&b)!=expected{return Err(Error::Image);}Ok(())}
fn authenticate(p:config::ActiveVerify)->Result<AuthenticatedVerifyGo,Error>{
    let expected:VerifyTerms=serde_json::from_slice(p.transport.terms).map_err(|_|Error::Format)?;validate(&expected)?;
    let dirs=[&expected.produced.directory.path,&expected.verifier.directory.path,&expected.parameters.directory.path,&expected.targets.journal.path,&expected.targets.output.path];
    for path in[p.transport.body.path,p.transport.signature.path,p.transport.gpg.path,p.transport.keyring.path,p.transport.home.path]{if !Path::new(path).is_absolute()||dirs.iter().any(|d|Path::new(path).starts_with(d)){return Err(Error::Scope);}}
    let forbidden=Path::new(&expected.produced.directory.path);
    let raw=worker_admission::public_bytes(p.transport.body.path,p.transport.body.cap.min(65536),forbidden).map_err(|_|Error::Format)?;
    let go:Parsed=serde_json::from_slice(&raw).map_err(|_|Error::Format)?;validate(&go.terms)?;
    if go.schema!="original-list-sdk1-public-intent-verification-admission/v1"||go.terms!=expected||!digest(&go.full_source_manifest_sha256)||!digest(&go.normal_elf_sha256){return Err(Error::Scope);}
    worker_admission::verify_signed_public_body(&p.transport,&raw,forbidden).map_err(|_|Error::Signature)?;image(&go.normal_elf_sha256)?;
    let reference=canonical_original_snapshot::parse_reference(p.read,p.prior).map_err(|_|Error::Scope)?;
    Ok(AuthenticatedVerifyGo{parsed:go,reference,body_sha256:sha(&raw)})
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error>{if arguments!=0{return Err(Error::Arguments);}let p=config::active().ok_or(Error::Unarmed)?;
    let auth=authenticate(p)?;super::worker_role_io::execute_authenticated_public_verify(auth).map_err(|_|Error::Execution)}
#[cfg(test)]mod tests{use super::*;
    #[test]fn unarmed_or_arguments_refuse_before_all_body_or_sdk_reads(){assert!(config::active().is_none());assert!(matches!(dispatch(0),Err(Error::Unarmed)));assert!(matches!(dispatch(1),Err(Error::Arguments)));}
    #[test]fn old_grants_or_partial_scope_cannot_create_verification_authority(){assert!(serde_json::from_slice::<Parsed>(br#"{"schema":"original-list-sdk1-original-intent-proof-admission/v1","terms":{}}"#).is_err());assert!(serde_json::from_slice::<Scope>(br#"{"official_verify_and_two_refusals":true}"#).is_err());assert!(!slot("../role"));}
}
