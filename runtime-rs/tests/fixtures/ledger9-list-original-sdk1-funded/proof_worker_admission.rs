// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Actual-GPG proof admission only; GEN/READ tokens cannot convert to this type.
use super::{proof_worker_config as config,worker_admission::{self,Materials},
    worker_role_io::{PublicDirectoryExpectation,PublicFileExpectation,WorkerRole},
    canonical_original_snapshot::{self,ParsedCanonicalReference}};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::path::Path;
const CORE:&str="4486f76918579cff3bb5d728d234953531f2fcb738e6af7ea480ba0f94217af9";
const READ:&str="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6";
const PRIOR:&str="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c";
const RAW:&str="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
const PARAMS:&str="46b2290933cbed4c378889e4ba971f1a92888331ffb09466acd4ff61a1e2cb42";
#[derive(Clone,Copy,PartialEq,Eq)]
pub(super) enum Error{Unarmed,Arguments,Format,Scope,Signature,Image,Execution}
impl Error{pub(super) fn code(self)->&'static str{match self{
    Self::Unarmed=>"REFUSED: ORIGINAL_PROOF_WORKER_UNARMED",Self::Arguments=>"REFUSED: ORIGINAL_PROOF_NO_ARGUMENTS",
    Self::Format=>"REFUSED: ORIGINAL_PROOF_FORMAT",Self::Scope=>"REFUSED: ORIGINAL_PROOF_SCOPE",
    Self::Signature=>"REFUSED: ORIGINAL_PROOF_ROOT_SIGNATURE",Self::Image=>"REFUSED: ORIGINAL_PROOF_ELF",
    Self::Execution=>"REFUSED: ORIGINAL_PROOF_EXECUTION",
}}}
#[derive(Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ProofLimits{pub(crate) seconds:u64,pub(crate) sampled_rss_bytes:u64,
    pub(crate) stdout_bytes:u64,pub(crate) stderr_bytes:u64,pub(crate) cpus:u8,
    pub(crate) max_worker_os_rng_calls:u8,pub(crate) proof_rng_seed_bytes:u16,pub(crate) original_proof_max:u8}
#[derive(Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ProofScope{pub(crate) existing_private_read:bool,pub(crate) seeded_reconstruction:bool,
    pub(crate) key_material_read:bool,pub(crate) checked_parameter_read:bool,pub(crate) full_original_match:bool,
    pub(crate) one_fee_bootstrap:bool,pub(crate) registration_bootstrap_exceptions:bool,
    pub(crate) unit_reward_signature_bootstrap:bool,pub(crate) fresh_proof_entropy:bool,
    pub(crate) original_intent_proof:bool,pub(crate) public_artifact_write:bool,
    pub(crate) new_private_roles:bool,pub(crate) dust_proof:bool,pub(crate) original_apply:bool,pub(crate) network:bool}
#[derive(Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ParameterRole{pub(crate) directory:PublicDirectoryExpectation,pub(crate) file:PublicFileExpectation,
    pub(crate) sha256:String,pub(crate) family_qualification_sha256:String,pub(crate) trust_scope:String}
#[derive(Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ProofTargets{pub(crate) journal:PublicDirectoryExpectation,pub(crate) output:PublicDirectoryExpectation,
    pub(crate) journal_permanent:bool,pub(crate) intent_basename:String,pub(crate) public_basename:String,
    pub(crate) intent_max_bytes:u64,pub(crate) public_max_bytes:u64}
#[derive(Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ProofTerms{pub(crate) operation_id:String,pub(crate) operation_slot:String,pub(crate) purpose:String,
    pub(crate) source_head:String,pub(crate) core_sha256:String,pub(crate) original_fixture_sha256:String,
    pub(crate) raw_ir_sha256:String,pub(crate) sdk_matrix_sha256:String,
    pub(crate) sdk_ir_k:u8,pub(crate) model_k:u8,pub(crate) model_rows:usize,pub(crate) generic_proof_policy_cap:u8,
    pub(crate) canonical_read_sha256:String,pub(crate) prior_capture_sha256:String,pub(crate) read_qualification_sha256:String,
    pub(crate) store:PublicDirectoryExpectation,pub(crate) seed:PublicFileExpectation,pub(crate) opening:PublicFileExpectation,
    pub(crate) materials:Materials,pub(crate) parameters:ParameterRole,pub(crate) targets:ProofTargets,
    pub(crate) scope:ProofScope,pub(crate) limits:ProofLimits}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ParsedProofGo{schema:String,terms:ProofTerms,full_source_manifest_sha256:String,normal_elf_sha256:String}
// No Default/Clone/serde/public constructor or conversion from other grants.
pub(crate) struct AuthenticatedProofGo{parsed:ParsedProofGo,reference:ParsedCanonicalReference,body_sha256:String}
impl AuthenticatedProofGo{
    pub(crate) fn terms(&self)->&ProofTerms{&self.parsed.terms}
    pub(crate) fn reference(&self)->&ParsedCanonicalReference{&self.reference}
    pub(crate) fn body_sha256(&self)->&str{&self.body_sha256}
    pub(crate) fn source_manifest_sha256(&self)->&str{&self.parsed.full_source_manifest_sha256}
    pub(crate) fn normal_elf_sha256(&self)->&str{&self.parsed.normal_elf_sha256}
}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn digest(s:&str)->bool{s.len()==64&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c))}
fn slot(s:&str)->bool{s.len()==32&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c))}
fn file(f:&PublicFileExpectation,name:&str,cap:u64)->Result<(),Error>{
    if f.basename!=name||f.ino==0||f.uid!=1000||f.mode!=0o400||f.nlink!=1||f.bytes==0||f.bytes>cap
        ||!(0..1_000_000_000).contains(&f.mtime_nsec)||!(0..1_000_000_000).contains(&f.ctime_nsec){return Err(Error::Scope);}Ok(())
}
fn scope_limits(s:&ProofScope,l:&ProofLimits)->bool{
    s.existing_private_read&&s.seeded_reconstruction&&s.key_material_read&&s.checked_parameter_read
    &&s.full_original_match&&s.one_fee_bootstrap&&s.registration_bootstrap_exceptions&&s.unit_reward_signature_bootstrap
    &&s.fresh_proof_entropy&&s.original_intent_proof&&s.public_artifact_write
    &&!s.new_private_roles&&!s.dust_proof&&!s.original_apply&&!s.network
    &&l.seconds==300&&l.sampled_rss_bytes==1610612736&&l.stdout_bytes==262144&&l.stderr_bytes==262144
    &&l.cpus==2&&l.max_worker_os_rng_calls==1&&l.proof_rng_seed_bytes==32&&l.original_proof_max==1
}
fn validate(t:&ProofTerms)->Result<(),Error>{let s=&t.scope;let l=&t.limits;
    if !t.operation_id.starts_with("original-list-sdk1-original-proof-")||t.operation_id.len()>128
        ||!t.operation_id.bytes().all(|c|c.is_ascii_alphanumeric()||c==b'-')||!slot(&t.operation_slot)
        ||t.purpose!="original-intent-proof-public-commitment-marker-no-dust-no-apply"
        ||t.source_head!="f11bf08f4e9de1335616ac9000ae1fd16165546f"||t.core_sha256!=CORE
        ||t.original_fixture_sha256!="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
        ||t.raw_ir_sha256!=RAW||t.sdk_matrix_sha256!="720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8"
        ||t.sdk_ir_k!=10||t.model_k!=10||t.model_rows!=545||t.generic_proof_policy_cap!=8
        ||t.canonical_read_sha256!=READ||t.prior_capture_sha256!=PRIOR||!digest(&t.read_qualification_sha256)
        ||!scope_limits(s,l){return Err(Error::Scope);}
    t.store.validate().map_err(|_|Error::Scope)?;t.seed.validate(WorkerRole::Seed).map_err(|_|Error::Scope)?;
    t.opening.validate(WorkerRole::Opening).map_err(|_|Error::Scope)?;
    for d in [&t.materials.directory,&t.parameters.directory,&t.targets.journal,&t.targets.output]{d.validate().map_err(|_|Error::Scope)?;}
    if t.materials.raw_ir_sha256!=RAW||t.materials.raw_ir.bytes!=15460
        ||!digest(&t.materials.prover_sha256)||!digest(&t.materials.verifier_sha256)||!digest(&t.materials.binary_ir_sha256)
        ||t.materials.fresh_keygen_evidence_sha256!="431b5e1241ff520ec595b91206818849ca76f915f99bb3e03b83a7eca377ded5"
        ||t.parameters.sha256!=PARAMS||t.parameters.file.bytes!=196996
        ||t.parameters.family_qualification_sha256!="15de39c597010b588a53668b794b8231683a74153d764e4cef5592f832c594c4"
        ||t.parameters.trust_scope!="SDK_BASELINE_EXPECTED_HASH_ONLY_NO_NEW_CEREMONY"
        ||!t.targets.journal_permanent||t.targets.intent_basename!="original-list-sdk1-original-proof-intent.tagged"
        ||t.targets.public_basename!="original-list-sdk1-original-proof-public.json"
        ||t.targets.intent_max_bytes!=1048576||t.targets.public_max_bytes!=262144{return Err(Error::Scope);}
    for (f,n,c)in[(&t.materials.prover,"test.prover",67108864),(&t.materials.verifier,"test.verifier",1048576),
        (&t.materials.binary_ir,"test.bzkir",4194304),(&t.materials.raw_ir,"test.zkir",15460),
        (&t.parameters.file,"bls_midnight_2p10",196996)]{file(f,n,c)?;}
    let dirs=[&t.store,&t.materials.directory,&t.parameters.directory,&t.targets.journal,&t.targets.output];
    for(i,a)in dirs.iter().enumerate(){for b in dirs.iter().skip(i+1){
        if Path::new(&a.path).starts_with(&b.path)||Path::new(&b.path).starts_with(&a.path)||(a.dev,a.ino)==(b.dev,b.ino){return Err(Error::Scope);}}}
    Ok(())
}
fn parse(raw:&[u8],expected:&[u8])->Result<ParsedProofGo,Error>{
    if raw.is_empty()||raw.len()>65536||expected.len()>65536{return Err(Error::Format);}
    let go:ParsedProofGo=serde_json::from_slice(raw).map_err(|_|Error::Format)?;
    let expected:ProofTerms=serde_json::from_slice(expected).map_err(|_|Error::Format)?;
    validate(&go.terms)?;validate(&expected)?;
    if go.schema!="original-list-sdk1-original-intent-proof-admission/v1"||go.terms!=expected
        ||!digest(&go.full_source_manifest_sha256)||!digest(&go.normal_elf_sha256){return Err(Error::Scope);}Ok(go)
}
fn authenticate(pins:config::ActiveProof)->Result<AuthenticatedProofGo,Error>{
    let expected:ProofTerms=serde_json::from_slice(pins.transport.terms).map_err(|_|Error::Format)?;validate(&expected)?;
    // Fixed PUBLIC activation paths must be outside EVERY admitted body/output namespace before any public IO.
    let dirs=[&expected.store.path,&expected.materials.directory.path,&expected.parameters.directory.path,
              &expected.targets.journal.path,&expected.targets.output.path];
    for p in [pins.transport.body.path,pins.transport.signature.path,pins.transport.gpg.path,pins.transport.keyring.path,pins.transport.home.path]{
        if !Path::new(p).is_absolute()||dirs.iter().any(|d|Path::new(p).starts_with(d)){return Err(Error::Scope);}}
    let forbidden=Path::new(&expected.store.path);
    let raw=worker_admission::public_bytes(pins.transport.body.path,pins.transport.body.cap.min(65536),forbidden).map_err(|_|Error::Format)?;
    let parsed=parse(&raw,pins.transport.terms)?;
    worker_admission::verify_signed_public_body(&pins.transport,&raw,forbidden).map_err(|_|Error::Signature)?;
    worker_admission::verify_proof_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
    let reference=canonical_original_snapshot::parse_reference(pins.read,pins.prior).map_err(|_|Error::Scope)?;
    Ok(AuthenticatedProofGo{parsed,reference,body_sha256:sha(&raw)})
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error>{
    if arguments!=0{return Err(Error::Arguments);}let pins=config::active().ok_or(Error::Unarmed)?;
    let auth=authenticate(pins)?;super::worker_role_io::execute_authenticated_proof(auth).map_err(|_|Error::Execution)
}
#[cfg(test)]mod tests{use super::*;
    #[test]fn closed_proof_entry_refuses_before_gpg_sdk_or_io(){assert!(config::active().is_none());assert!(matches!(dispatch(0),Err(Error::Unarmed)));assert!(matches!(dispatch(1),Err(Error::Arguments)));}
    #[test]fn old_grants_missing_scope_and_reflected_role_names_refuse(){
        assert!(serde_json::from_slice::<ParsedProofGo>(br#"{"schema":"original-list-sdk1-read-reconstruction-admission/v1","terms":{},"full_source_manifest_sha256":"","normal_elf_sha256":""}"#).is_err());
        assert!(serde_json::from_slice::<ProofScope>(br#"{"original_intent_proof":true}"#).is_err());assert!(!slot("../slot"));assert!(!slot(&"A".repeat(32)));}
    #[test]fn no_dust_network_private_creation_or_entropy_budget_escalation(){
        let mut s=ProofScope{existing_private_read:true,seeded_reconstruction:true,key_material_read:true,checked_parameter_read:true,
            full_original_match:true,one_fee_bootstrap:true,registration_bootstrap_exceptions:true,unit_reward_signature_bootstrap:true,
            fresh_proof_entropy:true,original_intent_proof:true,public_artifact_write:true,new_private_roles:false,dust_proof:false,original_apply:false,network:false};
        let mut l=ProofLimits{seconds:300,sampled_rss_bytes:1610612736,stdout_bytes:262144,stderr_bytes:262144,
            cpus:2,max_worker_os_rng_calls:1,proof_rng_seed_bytes:32,original_proof_max:1};
        assert!(scope_limits(&s,&l));s.dust_proof=true;assert!(!scope_limits(&s,&l));s.dust_proof=false;
        s.network=true;assert!(!scope_limits(&s,&l));s.network=false;s.new_private_roles=true;assert!(!scope_limits(&s,&l));s.new_private_roles=false;
        l.max_worker_os_rng_calls=2;assert!(!scope_limits(&s,&l));l.max_worker_os_rng_calls=1;l.original_proof_max=2;assert!(!scope_limits(&s,&l));
    }
    #[test]fn exact_public_parameter_role_metadata_refuses_link_mode_name_or_cap(){
        let mut f=PublicFileExpectation{basename:"bls_midnight_2p10".into(),dev:1,ino:2,uid:1000,mode:0o400,nlink:1,
            bytes:196996,mtime:1,mtime_nsec:0,ctime:1,ctime_nsec:0};
        assert!(file(&f,"bls_midnight_2p10",196996).is_ok());f.nlink=2;assert!(file(&f,"bls_midnight_2p10",196996).is_err());
        f.nlink=1;f.mode=0o600;assert!(file(&f,"bls_midnight_2p10",196996).is_err());f.mode=0o400;
        f.basename="../parameters".into();assert!(file(&f,"bls_midnight_2p10",196996).is_err());f.basename="bls_midnight_2p10".into();
        assert!(file(&f,"bls_midnight_2p10",196995).is_err());f.ctime_nsec=1000000000;assert!(file(&f,"bls_midnight_2p10",196996).is_err());
    }

}
