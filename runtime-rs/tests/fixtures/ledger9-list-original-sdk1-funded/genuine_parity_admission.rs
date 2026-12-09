// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Separate actual-signature saved-original READ/parity authority, not proof.
use super::{genuine_parity_config as config,worker_admission::{self,Materials,Targets},
    worker_role_io::{PublicDirectoryExpectation,PublicFileExpectation,WorkerRole},
    canonical_original_snapshot::{self,ParsedCanonicalReference},read_worker_admission::FirstCapture};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::path::Path;
const PURPOSE:&str="genuine-signed-saved-original-parity-no-proof-or-application";
const SCHEMA:&str="original-list-sdk1-genuine-saved-parity-admission/v1";
const FIXTURE:&str="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf";
const RAW:&str="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
const FIRST:&str="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c";
const READ:&str="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6";
const MATRIX:&str="720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8";
const LEGACY_CORE:&str="d35683e17a082a94d3b1d2ad1e7625e9b0e81fa9e5de7ac5731aef9e922ad6c2";
#[derive(Clone,Copy,PartialEq,Eq,Debug)]
pub(super) enum Error{Unarmed,Arguments,Format,Scope,Signature,Image,Execution}
impl Error{pub(super)fn code(self)->&'static str{match self{
    Self::Unarmed=>"REFUSED: GENUINE_SAVED_PARITY_UNARMED",Self::Arguments=>"REFUSED: GENUINE_SAVED_PARITY_NO_ARGUMENTS",
    Self::Format=>"REFUSED: GENUINE_SAVED_PARITY_FORMAT",Self::Scope=>"REFUSED: GENUINE_SAVED_PARITY_SCOPE",
    Self::Signature=>"REFUSED: GENUINE_SAVED_PARITY_ROOT_SIGNATURE",Self::Image=>"REFUSED: GENUINE_SAVED_PARITY_NORMAL_ELF",
    Self::Execution=>"REFUSED: GENUINE_SAVED_PARITY_EXECUTION"}}}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Limits{pub(crate)seconds:u64,pub(crate)sampled_rss_bytes:u64,
    pub(crate)stdout_bytes:u64,pub(crate)stderr_bytes:u64,pub(crate)cpus:u8,
    pub(crate)max_os_rng_calls:u8,pub(crate)signing_entropy_bytes:u8}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Scope{
    pub(crate)read_existing_seed_and_opening:bool,pub(crate)seeded_reconstruction:bool,
    pub(crate)key_material_read:bool,pub(crate)private_sdk_check_and_public_capture:bool,
    pub(crate)baseline_unit_prefix:bool,pub(crate)genuine_signed_bootstrap:bool,
    pub(crate)registration_balancing_exception:bool,pub(crate)fresh_signing_entropy_only:bool,
    pub(crate)create_secret_roles:bool,pub(crate)proof_rng:bool,pub(crate)proof:bool,
    pub(crate)original_application:bool,pub(crate)network:bool,pub(crate)srs_read:bool,pub(crate)dust_material_read:bool}
#[derive(Serialize,Deserialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
pub(crate)struct Terms{
    pub(crate)operation_id:String,pub(crate)operation_slot:String,pub(crate)origin_generation_slot:String,
    pub(crate)purpose:String,pub(crate)source_head:String,pub(crate)core_sha256:String,
    pub(crate)origin_legacy_core_sha256:String,pub(crate)original_fixture_sha256:String,
    pub(crate)raw_ir_sha256:String,pub(crate)sdk_matrix_sha256:String,
    pub(crate)first_capture_sha256:String,pub(crate)canonical_read_sha256:String,
    pub(crate)origin_capture_qualification_sha256:String,
    pub(crate)store:PublicDirectoryExpectation,pub(crate)seed:PublicFileExpectation,
    pub(crate)opening:PublicFileExpectation,pub(crate)materials:Materials,pub(crate)targets:Targets,
    pub(crate)scope:Scope,pub(crate)limits:Limits}
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct Parsed{schema:String,terms:Terms,full_source_manifest_sha256:String,normal_elf_sha256:String}
// Constructor is private and dominated by real detached GPG and image checks.
pub(crate)struct AuthenticatedParityGo{parsed:Parsed,reference:ParsedCanonicalReference,body_sha256:String}
impl AuthenticatedParityGo{
    pub(crate)fn terms(&self)->&Terms{&self.parsed.terms}
    pub(crate)fn reference(&self)->&ParsedCanonicalReference{&self.reference}
    pub(crate)fn body_sha256(&self)->&str{&self.body_sha256}
    pub(crate)fn source_manifest_sha256(&self)->&str{&self.parsed.full_source_manifest_sha256}
    pub(crate)fn normal_elf_sha256(&self)->&str{&self.parsed.normal_elf_sha256}
}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn digest(s:&str,n:usize)->bool{s.len()==n&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c))}
fn validate(t:&Terms)->Result<(),Error>{let s=&t.scope;let l=&t.limits;
    if !t.operation_id.starts_with("original-list-sdk1-genuine-parity-")||t.operation_id.len()>128
        || !t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-')
        || !digest(&t.operation_slot,32)||!digest(&t.origin_generation_slot,32)||t.operation_slot==t.origin_generation_slot
        || t.purpose!=PURPOSE||!digest(&t.source_head,40)||!digest(&t.core_sha256,64)
        ||t.origin_legacy_core_sha256!=LEGACY_CORE||t.original_fixture_sha256!=FIXTURE||t.raw_ir_sha256!=RAW
        ||t.sdk_matrix_sha256!=MATRIX||t.first_capture_sha256!=FIRST||t.canonical_read_sha256!=READ
        ||t.origin_capture_qualification_sha256!="c6ac3ec98f2e15e543a1825bca13a55202ab64a15ddd017ce935e580d287515e"
        ||!s.read_existing_seed_and_opening||!s.seeded_reconstruction||!s.key_material_read
        ||!s.private_sdk_check_and_public_capture||!s.baseline_unit_prefix||!s.genuine_signed_bootstrap
        ||!s.registration_balancing_exception||!s.fresh_signing_entropy_only
        ||s.create_secret_roles||s.proof_rng||s.proof||s.original_application||s.network||s.srs_read||s.dust_material_read
        ||l.seconds!=300||l.sampled_rss_bytes!=1536*1024*1024||l.stdout_bytes!=262144||l.stderr_bytes!=262144
        ||l.cpus!=2||l.max_os_rng_calls!=1||l.signing_entropy_bytes!=32{return Err(Error::Scope);}
    t.store.validate().map_err(|_|Error::Scope)?;
    t.seed.validate(WorkerRole::Seed).map_err(|_|Error::Scope)?;
    t.opening.validate(WorkerRole::Opening).map_err(|_|Error::Scope)?;
    if (t.seed.dev,t.seed.ino)==(t.opening.dev,t.opening.ino){return Err(Error::Scope);}
    t.materials.directory.validate().map_err(|_|Error::Scope)?;
    t.targets.journal.validate().map_err(|_|Error::Scope)?;
    t.targets.output.validate().map_err(|_|Error::Scope)?;
    if !t.targets.journal_permanent || t.targets.result_max_bytes!=262144
        || t.targets.result_basename!="original-list-sdk1-genuine-saved-parity.json"
        || t.materials.raw_ir_sha256!=RAW || t.materials.raw_ir.bytes!=15460
        || !digest(&t.materials.prover_sha256,64) || !digest(&t.materials.verifier_sha256,64)
        || !digest(&t.materials.binary_ir_sha256,64) || !digest(&t.materials.fresh_keygen_evidence_sha256,64) {
        return Err(Error::Scope);
    }
    for (f,name,cap) in [(&t.materials.prover,"test.prover",64*1024*1024),
        (&t.materials.verifier,"test.verifier",1024*1024),
        (&t.materials.binary_ir,"test.bzkir",4*1024*1024),(&t.materials.raw_ir,"test.zkir",15460)] {
        if f.basename!=name || f.uid!=1000 || f.mode!=0o400 || f.nlink!=1 || f.ino==0
            || f.bytes==0 || f.bytes>cap || !(0..1_000_000_000).contains(&f.mtime_nsec)
            || !(0..1_000_000_000).contains(&f.ctime_nsec) { return Err(Error::Scope); }
    }
    let dirs=[&t.store,&t.materials.directory,&t.targets.journal,&t.targets.output];
    for (i,a) in dirs.iter().enumerate() { for b in dirs.iter().skip(i+1) {
        if Path::new(&a.path).starts_with(&b.path) || Path::new(&b.path).starts_with(&a.path)
            || (a.dev,a.ino)==(b.dev,b.ino) { return Err(Error::Scope); }
    }}
    Ok(())
}fn parse_header(raw:&[u8],expected:&[u8])->Result<Parsed,Error>{
    if raw.is_empty()||raw.len()>65536||expected.is_empty()||expected.len()>65536{return Err(Error::Format);}
    let go:Parsed=serde_json::from_slice(raw).map_err(|_|Error::Format)?;
    let e:Terms=serde_json::from_slice(expected).map_err(|_|Error::Format)?;
    validate(&go.terms)?;validate(&e)?;
    if go.schema!=SCHEMA||go.terms!=e||!digest(&go.full_source_manifest_sha256,64)||!digest(&go.normal_elf_sha256,64){return Err(Error::Scope);}
    Ok(go)
}
fn authenticate(pins:config::ActiveParity)->Result<AuthenticatedParityGo,Error>{
    let expected:Terms=serde_json::from_slice(pins.transport.terms).map_err(|_|Error::Format)?;validate(&expected)?;
    for input in [pins.transport.body.path,pins.transport.signature.path,pins.transport.gpg.path,
        pins.transport.keyring.path,pins.transport.home.path]{
        for forbidden in [&expected.store.path,&expected.materials.directory.path,&expected.targets.journal.path,&expected.targets.output.path]{
            if Path::new(input).starts_with(forbidden){return Err(Error::Scope);}
        }
    }
    let forbidden=Path::new(&expected.store.path);
    let raw=worker_admission::public_bytes(pins.transport.body.path,pins.transport.body.cap.min(65536),forbidden)
        .map_err(|_|Error::Format)?;
    let parsed=parse_header(&raw,pins.transport.terms)?;
    if sha(pins.first_capture)!=FIRST||sha(pins.canonical_read)!=READ{return Err(Error::Scope);}
    let reference=canonical_original_snapshot::parse_reference(pins.canonical_read,pins.first_capture).map_err(|_|Error::Scope)?;
    let origin:FirstCapture=canonical_original_snapshot::strict_public_json(pins.first_capture,65536).map_err(|_|Error::Scope)?;
    if origin.protected_directory_post_generation_metadata!=parsed.terms.store
        ||origin.seed_post_generation_metadata!=parsed.terms.seed||origin.opening_post_generation_metadata!=parsed.terms.opening
        ||origin.authenticated_admission_provenance.sdk_matrix_sha256!=parsed.terms.sdk_matrix_sha256{return Err(Error::Scope);}
    worker_admission::verify_signed_public_body(&pins.transport,&raw,forbidden).map_err(|_|Error::Signature)?;
    worker_admission::verify_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
    Ok(AuthenticatedParityGo{parsed,reference,body_sha256:sha(&raw)})
}
pub(super)fn dispatch(arguments:usize)->Result<(),Error>{
    if arguments!=0{return Err(Error::Arguments);}
    let pins=config::active().ok_or(Error::Unarmed)?; // BEFORE even public reads/GPG.
    let authenticated=authenticate(pins)?;
    super::worker_role_io::execute_authenticated_genuine_parity(authenticated).map_err(|_|Error::Execution)
}

#[cfg(test)]mod tests{
    use super::*;
    fn synthetic_terms()->serde_json::Value{
        let dir=|p:&str,i:u64|serde_json::json!({"path":p,"dev":29,"ino":i,"uid":1000,"mode":448,
            "nlink":2,"bytes":0,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        let role=|n:&str,i:u64,mode:u32,bytes:u64|serde_json::json!({"basename":n,"dev":29,"ino":i,
            "uid":1000,"mode":mode,"nlink":1,"bytes":bytes,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        serde_json::json!({"operation_id":"original-list-sdk1-genuine-parity-SOURCE-ONLY","operation_slot":"0".repeat(32),
            "origin_generation_slot":"1".repeat(32),"purpose":PURPOSE,"source_head":"a".repeat(40),
            "core_sha256":"b".repeat(64),"origin_legacy_core_sha256":LEGACY_CORE,"original_fixture_sha256":FIXTURE,
            "raw_ir_sha256":RAW,"sdk_matrix_sha256":MATRIX,"first_capture_sha256":FIRST,"canonical_read_sha256":READ,
            "origin_capture_qualification_sha256":"c6ac3ec98f2e15e543a1825bca13a55202ab64a15ddd017ce935e580d287515e",
            "store":dir("/SOURCE_ONLY_NEVER_CREATE/store",1),
            "seed":role("original-list-worker-seed-v1.seed32",2,384,32),
            "opening":role("original-list-worker-opening-v1.fr32",3,384,32),
            "materials":{"directory":dir("/SOURCE_ONLY_NEVER_CREATE/materials",4),
                "prover":role("test.prover",7,256,1),"prover_sha256":"c".repeat(64),
                "verifier":role("test.verifier",8,256,1),"verifier_sha256":"d".repeat(64),
                "binary_ir":role("test.bzkir",9,256,1),"binary_ir_sha256":"e".repeat(64),
                "raw_ir":role("test.zkir",10,256,15460),"raw_ir_sha256":RAW,"fresh_keygen_evidence_sha256":"f".repeat(64)},
            "targets":{"journal":dir("/SOURCE_ONLY_NEVER_CREATE/journal",5),"journal_permanent":true,
                "output":dir("/SOURCE_ONLY_NEVER_CREATE/output",6),"result_basename":"original-list-sdk1-genuine-saved-parity.json",
                "result_max_bytes":262144},
            "scope":{"read_existing_seed_and_opening":true,"seeded_reconstruction":true,"key_material_read":true,
                "private_sdk_check_and_public_capture":true,"baseline_unit_prefix":true,"genuine_signed_bootstrap":true,
                "registration_balancing_exception":true,"fresh_signing_entropy_only":true,"create_secret_roles":false,
                "proof_rng":false,"proof":false,"original_application":false,"network":false,"srs_read":false,"dust_material_read":false},
            "limits":{"seconds":300,"sampled_rss_bytes":1610612736,"stdout_bytes":262144,"stderr_bytes":262144,
                "cpus":2,"max_os_rng_calls":1,"signing_entropy_bytes":32}})
    }
    fn header(t:&serde_json::Value)->serde_json::Value{serde_json::json!({"schema":SCHEMA,"terms":t,
        "full_source_manifest_sha256":"c".repeat(64),"normal_elf_sha256":"d".repeat(64)})}
    fn accepted(t:&serde_json::Value)->bool{
        parse_header(&serde_json::to_vec(&header(t)).unwrap(),&serde_json::to_vec(t).unwrap()).is_ok()
    }
    #[test]fn closed_new_capability_refuses_before_even_public_io(){
        assert!(config::active().is_none());assert_eq!(dispatch(0),Err(Error::Unarmed));assert_eq!(dispatch(1),Err(Error::Arguments));
    }
    #[test]fn parsed_header_is_strict_and_never_authenticates_synthetic_metadata(){
        let t=synthetic_terms();assert!(accepted(&t)); // Header only, never AuthenticatedParityGo.
        let expected=serde_json::to_vec(&t).unwrap();let go=header(&t);let raw=serde_json::to_vec(&go).unwrap();
        let duplicate=format!("{{\"schema\":\"other\",{}",std::str::from_utf8(&raw).unwrap().trim_start_matches('{'));
        assert!(parse_header(duplicate.as_bytes(),&expected).is_err());
        for field in ["schema","terms","full_source_manifest_sha256","normal_elf_sha256"]{
            let mut x=go.clone();x.as_object_mut().unwrap().remove(field);assert!(parse_header(&serde_json::to_vec(&x).unwrap(),&expected).is_err());
        }
        let mut x=go;x["unknown"]=serde_json::json!(true);assert!(parse_header(&serde_json::to_vec(&x).unwrap(),&expected).is_err());
        let mut x=t.clone();x["scope"]["unknown"]=serde_json::json!(false);assert!(!accepted(&x));
        let mut x=t;x["operation_slot"]=serde_json::json!("2".repeat(32));assert!(accepted(&x));
        assert!(parse_header(&serde_json::to_vec(&header(&x)).unwrap(),&expected).is_err());
    }
    #[test]fn consumed_old_purpose_and_broader_entropy_or_proof_scopes_refuse(){
        let t=synthetic_terms();let expected=serde_json::to_vec(&t).unwrap();
        for schema in ["original-list-sdk1-read-reconstruction-admission/v1","original-list-sdk1-original-proof-admission/v1"]{
            let mut x=header(&t);x["schema"]=serde_json::json!(schema);assert!(parse_header(&serde_json::to_vec(&x).unwrap(),&expected).is_err());
        }
        for field in ["create_secret_roles","proof_rng","proof","original_application","network","srs_read","dust_material_read"]{
            let mut x=t.clone();x["scope"][field]=serde_json::json!(true);assert!(!accepted(&x));
        }
        for field in ["baseline_unit_prefix","genuine_signed_bootstrap","registration_balancing_exception","fresh_signing_entropy_only"]{
            let mut x=t.clone();x["scope"][field]=serde_json::json!(false);assert!(!accepted(&x));
        }
        for (field,v) in [("max_os_rng_calls",0),("max_os_rng_calls",2),("signing_entropy_bytes",31),("signing_entropy_bytes",64)]{
            let mut x=t.clone();x["limits"][field]=serde_json::json!(v);assert!(!accepted(&x));
        }
    }
    #[test]fn exact_original_anchors_and_saved_role_aliases_refuse_without_reading(){
        let t=synthetic_terms();
        for field in ["original_fixture_sha256","raw_ir_sha256","sdk_matrix_sha256","first_capture_sha256","canonical_read_sha256"]{
            let mut x=t.clone();x[field]=serde_json::json!("0".repeat(64));assert!(!accepted(&x));
        }
        for (role,field,value) in [("seed","basename",serde_json::json!("other.seed32")),
            ("opening","bytes",serde_json::json!(31)),("seed","mode",serde_json::json!(256))]{
            let mut x=t.clone();x[role][field]=value;assert!(!accepted(&x));
        }
        let mut x=t.clone();x["opening"]["ino"]=x["seed"]["ino"].clone();assert!(!accepted(&x));
        let mut x=t;x["targets"]["journal"]["path"]=x["store"]["path"].clone();assert!(!accepted(&x));
    }
}
