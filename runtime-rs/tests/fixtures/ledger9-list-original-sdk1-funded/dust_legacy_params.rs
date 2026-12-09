// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! One authenticated fixed-family parameter conversion only. No native key,
//! private application role, entropy, setup, network, proof or funding route.
//! All SRS body reads follow genuine image/signature auth and durable consume.
use super::{dust_legacy_params_config as config, dust_checked_legacy_params::K13OnlyProvider,
    worker_admission as transport,
    worker_role_io::{PublicDirectoryExpectation as Directory, PublicFileExpectation as Role}};
use rustix::fs::{open, openat, fchmod, Mode, OFlags};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{fs::{File, Metadata}, io::{self, Read, Write},
    os::unix::fs::MetadataExt, path::{Component, Path}};
const PURPOSE: &str = "dust-k13-checked-legacy-parameters-only-no-proof";
const SCHEMA: &str = "original-list-sdk1-dust-legacy-parameters-admission/v1";
const MATRIX: &str = "720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8";
const DESCRIPTOR: &str = "c229c4df058fd9f90f885e2faefa4d9a75327aed44a40af0ae16b01299875d26";
const PARENT_NAME: &str = "bls_midnight_2p14";
const PARENT_HASH: &str = "fc253016885ec830e97808c9ec920bb5cab5c21af590380a6cb5eb0538e2b244";
const PARENT_BYTES: usize = 3_146_116;
const DERIVED_BYTES: usize = 1_573_252;
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Error { Unarmed, Arguments, Scope, Authentication, Image, Metadata,
    Consumed, Material, Parameters, Output }
impl Error { pub(super) fn code(self) -> &'static str { match self {
    Self::Unarmed=>"REFUSED: DUST_LEGACY_PARAMS_UNARMED",
    Self::Arguments=>"REFUSED: DUST_LEGACY_PARAMS_NO_ARGUMENTS",
    Self::Scope=>"REFUSED: DUST_LEGACY_PARAMS_SCOPE",
    Self::Authentication=>"REFUSED: DUST_LEGACY_PARAMS_SIGNATURE",
    Self::Image=>"REFUSED: DUST_LEGACY_PARAMS_IMAGE",
    Self::Metadata=>"REFUSED: DUST_LEGACY_PARAMS_METADATA",
    Self::Consumed=>"REFUSED: DUST_LEGACY_PARAMS_CONSUMED",
    Self::Material=>"REFUSED: DUST_LEGACY_PARAMS_ROLE",
    Self::Parameters=>"REFUSED: DUST_LEGACY_PARAMS_CHECKED_CONVERSION",
    Self::Output=>"REFUSED: DUST_LEGACY_PARAMS_OUTPUT",
}}}
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Limits { seconds:u64, rss_bytes:u64, stdout_bytes:u64, stderr_bytes:u64,
    cpus:u8, parent_bytes:usize, derived_bytes:usize }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Terms { purpose:String, operation_id:String, slot:String, source_head:String,
    sdk_matrix_sha256:String, expected_descriptor_sha256:String, selector:String,
    static_namespace:String, expected_native_k:u8, native_degree_qualification_sha256:String,
    native_degree_report_sha256:String, parameter_family_qualification_sha256:String,
    parent_k:u8, derived_k:u8, parent_sha256:String,
    materials:Directory, parent:Role, journal:Directory, journal_permanent:bool, limits:Limits }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parsed { schema:String, terms:Terms, full_source_manifest_sha256:String, normal_elf_sha256:String }
// Private constructor: parsed metadata/provenance hashes do not mint authority.
struct Authenticated { parsed:Parsed, go_sha256:String }
fn sha(b:&[u8])->String { format!("{:x}",Sha256::digest(b)) }
fn digest(s:&str,n:usize)->bool { s.len()==n && s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c)) }
fn role_policy(r:&Role)->bool { r.basename==PARENT_NAME && r.ino!=0 && r.uid==1000
    && r.mode==0o400 && r.nlink==1 && r.bytes==PARENT_BYTES as u64
    && (0..1_000_000_000).contains(&r.mtime_nsec) && (0..1_000_000_000).contains(&r.ctime_nsec) }
fn validate(t:&Terms)->Result<(),Error> {
    let l=&t.limits;
    if t.purpose!=PURPOSE || !t.operation_id.starts_with("original-list-sdk1-dust-params-")
        || t.operation_id.len()>128 || !t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'||b==b'_')
        || !digest(&t.slot,64) || !digest(&t.source_head,40)
        || t.sdk_matrix_sha256!=MATRIX || t.expected_descriptor_sha256!=DESCRIPTOR
        || t.selector!="midnight/dust/spend" || t.static_namespace!="dust/10/spend"
        || t.expected_native_k!=13 || t.parent_k!=14 || t.derived_k!=13 || t.parent_sha256!=PARENT_HASH
        || !digest(&t.native_degree_qualification_sha256,64) || !digest(&t.native_degree_report_sha256,64)
        || !digest(&t.parameter_family_qualification_sha256,64) || !t.journal_permanent
        || l.seconds!=120 || l.rss_bytes!=1024*1024*1024 || l.stdout_bytes!=65536
        || l.stderr_bytes!=65536 || l.cpus!=2 || l.parent_bytes!=PARENT_BYTES
        || l.derived_bytes!=DERIVED_BYTES { return Err(Error::Scope); }
    t.materials.validate().map_err(|_|Error::Scope)?;
    t.journal.validate().map_err(|_|Error::Scope)?;
    if Path::new(&t.materials.path).starts_with(&t.journal.path)
        || Path::new(&t.journal.path).starts_with(&t.materials.path)
        || (t.materials.dev,t.materials.ino)==(t.journal.dev,t.journal.ino)
        || !role_policy(&t.parent) { return Err(Error::Scope); }
    Ok(())
}
fn parse(raw:&[u8],expected:&[u8])->Result<Parsed,Error> {
    if raw.is_empty() || raw.len()>65536 || expected.is_empty() || expected.len()>65536 {
        return Err(Error::Scope);
    }
    let p:Parsed=serde_json::from_slice(raw).map_err(|_|Error::Scope)?;
    let e:Terms=serde_json::from_slice(expected).map_err(|_|Error::Scope)?;
    validate(&p.terms)?; validate(&e)?;
    if p.schema!=SCHEMA || p.terms!=e || !digest(&p.full_source_manifest_sha256,64)
        || !digest(&p.normal_elf_sha256,64) { return Err(Error::Scope); }
    Ok(p)
}
fn authenticate(pins:super::worker_config::Active)->Result<Authenticated,Error> {
    let expected:Terms=serde_json::from_slice(pins.terms).map_err(|_|Error::Scope)?;
    validate(&expected)?;
    // Fixed PUBLIC transport controls cannot point into either material/journal.
    for p in [pins.body.path,pins.signature.path,pins.gpg.path,pins.keyring.path,pins.home.path] {
        for forbidden in [&expected.materials.path,&expected.journal.path] {
            if Path::new(p).starts_with(forbidden) { return Err(Error::Scope); }
        }
    }
    let forbidden=Path::new(&expected.materials.path);
    let raw=transport::public_bytes(pins.body.path,pins.body.cap.min(65536),forbidden)
        .map_err(|_|Error::Authentication)?;
    let parsed=parse(&raw,pins.terms)?;
    transport::verify_signed_public_body(&pins,&raw,forbidden).map_err(|_|Error::Authentication)?;
    transport::verify_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
    // Root separately authenticates Source/ELF/ToolQ/native13/family receipts and
    // enforces the finite watchdog. No hash-only provenance grants a capability.
    Ok(Authenticated {parsed,go_sha256:sha(&raw)})
}
fn ident(m:&Metadata)->(u64,u64,u32,u32,u64,u64,i64,i64,i64,i64) {
    (m.dev(),m.ino(),m.uid(),m.mode()&0o7777,m.nlink(),m.len(),m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec())
}
fn dir_matches(m:&Metadata,e:&Directory,exact:bool)->bool {
    m.is_dir() && m.dev()==e.dev && m.ino()==e.ino && m.uid()==e.uid
        && m.mode()&0o7777==e.mode && m.nlink()==e.nlink
        && (!exact || (m.len(),m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec())
            ==(e.bytes,e.mtime,e.mtime_nsec,e.ctime,e.ctime_nsec))
}
fn file_matches(m:&Metadata,e:&Role)->bool { m.is_file() && ident(m)==
    (e.dev,e.ino,e.uid,e.mode,e.nlink,e.bytes,e.mtime,e.mtime_nsec,e.ctime,e.ctime_nsec) }
struct HeldDir<'a>{ file:File,expected:&'a Directory,ancestors:Vec<(u64,u64)> }
struct HeldRole<'a>{file:File,expected:&'a Role,bytes:Vec<u8>}
impl HeldRole<'_>{fn stable(&self,d:&HeldDir<'_>)->Result<(),Error>{
    let flags=OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK;
    let named=File::from(openat(&d.file,self.expected.basename.as_str(),flags,Mode::empty()).map_err(|_|Error::Material)?);
    if !file_matches(&self.file.metadata().map_err(|_|Error::Material)?,self.expected)
        || !file_matches(&named.metadata().map_err(|_|Error::Material)?,self.expected){return Err(Error::Material);}
    d.stable(true)
}}

fn walk(e:&Directory,exact:bool)->Result<(File,Vec<(u64,u64)>),Error> {
    let flags=OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC;
    let mut at=File::from(open("/",flags,Mode::empty()).map_err(|_|Error::Metadata)?);
    let m=at.metadata().map_err(|_|Error::Metadata)?; let mut chain=vec![(m.dev(),m.ino())];
    for c in Path::new(&e.path).components() { match c {
        Component::RootDir=>{}, Component::Normal(n)=>{
            at=File::from(openat(&at,n,flags,Mode::empty()).map_err(|_|Error::Metadata)?);
            let m=at.metadata().map_err(|_|Error::Metadata)?;chain.push((m.dev(),m.ino()));
        }, _=>return Err(Error::Metadata),
    }}
    if !dir_matches(&at.metadata().map_err(|_|Error::Metadata)?,e,exact) {return Err(Error::Metadata);}
    Ok((at,chain))
}
impl<'a> HeldDir<'a>{
    fn open(e:&'a Directory)->Result<Self,Error>{
        let(file,ancestors)=walk(e,true)?; Ok(Self{file,expected:e,ancestors})
    }
    fn stable(&self,exact:bool)->Result<(),Error>{
        if !dir_matches(&self.file.metadata().map_err(|_|Error::Metadata)?,self.expected,exact) {
            return Err(Error::Metadata);
        }
        let(_,chain)=walk(self.expected,exact)?;
        if chain!=self.ancestors{return Err(Error::Metadata);}Ok(())
    }
    fn read_role<'b>(&self,e:&'b Role,len:usize,hash:&str)->Result<HeldRole<'b>,Error>{
        let flags=OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK;
        let f=File::from(openat(&self.file,e.basename.as_str(),flags,Mode::empty()).map_err(|_|Error::Material)?);
        if !file_matches(&f.metadata().map_err(|_|Error::Material)?,e){return Err(Error::Material);}
        let mut b=Vec::with_capacity(len);(&f).take(len as u64+1).read_to_end(&mut b).map_err(|_|Error::Material)?;
        let named=File::from(openat(&self.file,e.basename.as_str(),flags,Mode::empty()).map_err(|_|Error::Material)?);
        if b.len()!=len || sha(&b)!=hash || !file_matches(&f.metadata().map_err(|_|Error::Material)?,e)
            || !file_matches(&named.metadata().map_err(|_|Error::Material)?,e){return Err(Error::Material);}
        self.stable(true)?;Ok(HeldRole{file:f,expected:e,bytes:b})
    }
}
fn consume(auth:&Authenticated)->Result<(),Error>{
    let t=&auth.parsed.terms;let d=HeldDir::open(&t.journal)?;
    let name=format!("dust-legacy-params-{}.consumed.json",t.slot);
    let mut f=File::from(openat(&d.file,name.as_str(),OFlags::CREATE|OFlags::EXCL|OFlags::WRONLY
        |OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Consumed)?);
    fchmod(&f,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Consumed)?;
    let m=f.metadata().map_err(|_|Error::Consumed)?;
    if !m.is_file() || m.uid()!=1000 || m.mode()&0o7777!=0o600 || m.nlink()!=1 || m.len()!=0 {
        return Err(Error::Consumed);
    }
    let body=serde_json::to_vec(&serde_json::json!({"schema":"dust-legacy-params-consumed/v1",
        "operation_id":t.operation_id,"go_sha256":auth.go_sha256,"permanent":true,"retry":false}))
        .map_err(|_|Error::Consumed)?;
    f.write_all(&body).map_err(|_|Error::Consumed)?;
    fchmod(&f,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Consumed)?;
    f.sync_all().map_err(|_|Error::Consumed)?;d.file.sync_all().map_err(|_|Error::Consumed)?;
    let done=f.metadata().map_err(|_|Error::Consumed)?;
    let named=File::from(openat(&d.file,name.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW
        |OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Consumed)?);
    if !done.is_file() || done.uid()!=1000 || done.mode()&0o7777!=0o400 || done.nlink()!=1
        || done.len()!=body.len() as u64 || ident(&done)!=ident(&named.metadata().map_err(|_|Error::Consumed)?) {
        return Err(Error::Consumed);
    }
    d.stable(false)?; // Creation changed parent times/bytes; identity stays bound.
    // Never delete/replace this receipt, including partial failure. Root keeps
    // the permanent namespace outside rebuildable source/cache cleanup.
    Ok(())
}
#[derive(Serialize)]
struct Report<'a>{schema:&'static str,status:&'static str,operation_id:&'a str,go_sha256:&'a str,
    source_head:&'a str,full_source_manifest_sha256:&'a str,normal_elf_sha256:&'a str,
    sdk_matrix_sha256:&'a str,expected_public_descriptor_sha256:&'static str,
    selector:&'static str,static_namespace:&'static str,expected_native_k:u8,
    native_degree_qualification_sha256:&'a str,native_degree_report_sha256:&'a str,
    parameter_family_qualification_sha256:&'a str,parent_k:u8,parent_bytes:usize,parent_sha256:&'static str,
    derived_k:u8,derived_bytes:usize,derived_sha256:&'a str,official_returned_k:u8,
    official_returned_bytes:usize,official_returned_sha256:&'a str,
    checked_current_parent_eof_canonical:bool,checked_current_derived_eof_canonical:bool,
    checked_legacy_derived_eof_canonical:bool,checked_official_return_eof_canonical:bool,
    official_return_full_bytes_equal:bool,k13_only_provider:bool,srs_read:bool,
    native_degree_remeasured:bool,native_material_or_key_decoded:bool,private_application_roles:bool,
    entropy:bool,setup:bool,network:bool,proof:bool,parameters_admitted_for_proof:bool,funding:bool,
    pk_vk_correspondence_proved:bool,ceremony_proved:bool,conversion_qualified_only:bool,qualified:bool}
fn execute(auth:Authenticated)->Result<(),Error>{
    consume(&auth)?; // Permanent claim BEFORE SRS role body or SDK/provider call.
    let t=&auth.parsed.terms;let d=HeldDir::open(&t.materials)?;
    let parent=d.read_role(&t.parent,PARENT_BYTES,PARENT_HASH)?;
    let provider=K13OnlyProvider::from_fixed_parent(&parent.bytes).map_err(|_|Error::Parameters)?;
    let summary=futures_executor::block_on(provider.qualify_official_v1_conversion())
        .map_err(|_|Error::Parameters)?;
    parent.stable(&d)?;d.stable(true)?;
    // No provider/params object, raw bytes or transferable admission is returned.
    let report=Report{schema:"original-list-sdk1-dust-legacy-parameters/v1",
        status:"CHECKED_CURRENT14_TO_LEGACY13_OFFICIAL_CONVERSION_ONLY",
        operation_id:&t.operation_id,go_sha256:&auth.go_sha256,source_head:&t.source_head,
        full_source_manifest_sha256:&auth.parsed.full_source_manifest_sha256,
        normal_elf_sha256:&auth.parsed.normal_elf_sha256,sdk_matrix_sha256:&t.sdk_matrix_sha256,
        expected_public_descriptor_sha256:DESCRIPTOR,selector:"midnight/dust/spend",static_namespace:"dust/10/spend",
        expected_native_k:13,native_degree_qualification_sha256:&t.native_degree_qualification_sha256,
        native_degree_report_sha256:&t.native_degree_report_sha256,
        parameter_family_qualification_sha256:&t.parameter_family_qualification_sha256,
        parent_k:14,parent_bytes:PARENT_BYTES,parent_sha256:PARENT_HASH,derived_k:13,
        derived_bytes:DERIVED_BYTES,derived_sha256:&summary.derived_sha256,official_returned_k:13,
        official_returned_bytes:DERIVED_BYTES,official_returned_sha256:&summary.returned_sha256,
        checked_current_parent_eof_canonical:true,checked_current_derived_eof_canonical:true,
        checked_legacy_derived_eof_canonical:true,checked_official_return_eof_canonical:true,
        official_return_full_bytes_equal:true,k13_only_provider:true,srs_read:true,
        native_degree_remeasured:false,native_material_or_key_decoded:false,private_application_roles:false,
        entropy:false,setup:false,network:false,proof:false,parameters_admitted_for_proof:false,funding:false,
        pk_vk_correspondence_proved:false,ceremony_proved:false,conversion_qualified_only:true,qualified:false};
    let mut out=serde_json::to_vec(&report).map_err(|_|Error::Output)?;out.push(b'\n');
    if out.len()>65536{return Err(Error::Output);}
    io::stdout().lock().write_all(&out).map_err(|_|Error::Output)?;Ok(())
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error>{
    if arguments!=0{return Err(Error::Arguments);}
    let pins=config::active().ok_or(Error::Unarmed)?; // BEFORE public/tool/role IO.
    let auth=authenticate(pins)?;
    tracing::subscriber::with_default(tracing::subscriber::NoSubscriber::default(),||execute(auth))
}

#[cfg(test)]mod tests{
    use super::*;
    fn synthetic_terms()->serde_json::Value {
        let dir=|path:&str,ino:u64|serde_json::json!({"path":path,"dev":29,"ino":ino,"uid":1000,
            "mode":448,"nlink":2,"bytes":0,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        serde_json::json!({"purpose":PURPOSE,"operation_id":"original-list-sdk1-dust-params-SOURCE_ONLY",
            "slot":"0".repeat(64),"source_head":"a".repeat(40),"sdk_matrix_sha256":MATRIX,
            "expected_descriptor_sha256":DESCRIPTOR,"selector":"midnight/dust/spend",
            "static_namespace":"dust/10/spend","expected_native_k":13,
            "native_degree_qualification_sha256":"b".repeat(64),"native_degree_report_sha256":"c".repeat(64),
            "parameter_family_qualification_sha256":"d".repeat(64),"parent_k":14,"derived_k":13,
            "parent_sha256":PARENT_HASH,"materials":dir("/SOURCE_ONLY_NEVER_CREATE/params",1),
            "parent":{"basename":PARENT_NAME,"dev":29,"ino":3,"uid":1000,"mode":256,"nlink":1,
                "bytes":PARENT_BYTES,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0},
            "journal":dir("/SOURCE_ONLY_NEVER_CREATE/permanent",2),"journal_permanent":true,
            "limits":{"seconds":120,"rss_bytes":1073741824,"stdout_bytes":65536,
                "stderr_bytes":65536,"cpus":2,"parent_bytes":PARENT_BYTES,"derived_bytes":DERIVED_BYTES}})
    }
    fn synthetic_go(terms:&serde_json::Value)->serde_json::Value {
        serde_json::json!({"schema":SCHEMA,"terms":terms,"full_source_manifest_sha256":"e".repeat(64),
            "normal_elf_sha256":"f".repeat(64)})
    }
    fn accepted(terms:&serde_json::Value)->bool {
        parse(&serde_json::to_vec(&synthetic_go(terms)).unwrap(),&serde_json::to_vec(terms).unwrap()).is_ok()
    }
    #[test]fn closed_entry_and_arguments_refuse_before_all_io(){
        assert_eq!(dispatch(0),Err(Error::Unarmed));assert_eq!(dispatch(1),Err(Error::Arguments));
    }
    #[test]fn admission_requires_exact_strict_shape_not_just_provenance_hashes(){
        let t=synthetic_terms();let expected=serde_json::to_vec(&t).unwrap();
        let go=synthetic_go(&t);let raw=serde_json::to_vec(&go).unwrap();
        assert!(parse(&raw,&expected).is_ok()); // Parsed only; never Authenticated.
        let duplicate=format!("{{\"schema\":\"other\",{}",std::str::from_utf8(&raw).unwrap().trim_start_matches('{'));
        assert!(parse(duplicate.as_bytes(),&expected).is_err());
        let nested_duplicate=std::str::from_utf8(&raw).unwrap().replacen(
            "\"parent_k\":14", "\"parent_k\":14,\"parent_k\":14", 1);
        assert_ne!(nested_duplicate.as_bytes(),raw.as_slice());
        assert!(parse(nested_duplicate.as_bytes(),&expected).is_err());
        for member in ["schema","terms","full_source_manifest_sha256","normal_elf_sha256"] {
            let mut changed=go.clone();changed.as_object_mut().unwrap().remove(member);
            assert!(parse(&serde_json::to_vec(&changed).unwrap(),&expected).is_err());
        }
        let mut changed=go;changed["unknown"]=serde_json::json!(true);
        assert!(parse(&serde_json::to_vec(&changed).unwrap(),&expected).is_err());
        let mut nested=t.clone();nested["parent"]["unknown"]=serde_json::json!(true);assert!(!accepted(&nested));
        let mut missing=t;missing.as_object_mut().unwrap().remove("native_degree_qualification_sha256");
        assert!(!accepted(&missing));
    }
    #[test]fn old_admission_purpose_and_changed_expected_terms_never_mint_auth(){
        let t=synthetic_terms();let expected=serde_json::to_vec(&t).unwrap();let go=synthetic_go(&t);
        for schema in ["original-list-sdk1-dust-native-degree-admission/v1",
            "original-list-sdk1-dust-material-stage-admission/v2"] {
            let mut changed=go.clone();changed["schema"]=serde_json::json!(schema);
            assert!(parse(&serde_json::to_vec(&changed).unwrap(),&expected).is_err());
        }
        let mut changed=t.clone();changed["purpose"]=serde_json::json!("dust-native-material-degree-only-no-parameters-or-proof");
        assert!(!accepted(&changed));
        // Both independently valid parsed scopes still require complete equality.
        let mut other=t;other["slot"]=serde_json::json!("1".repeat(64));
        assert!(accepted(&other));assert!(parse(&serde_json::to_vec(&synthetic_go(&other)).unwrap(),&expected).is_err());
    }
    #[test]fn fixed_parent_family_and_degree_policy_refuse_before_sdk(){
        for (field,value) in [("expected_native_k",12),("parent_k",13),("derived_k",14)] {
            let mut t=synthetic_terms();t[field]=serde_json::json!(value);assert!(!accepted(&t));
        }
        for field in ["parent_sha256","sdk_matrix_sha256","expected_descriptor_sha256"] {
            let mut t=synthetic_terms();t[field]=serde_json::json!("0".repeat(64));assert!(!accepted(&t));
        }
        for field in ["native_degree_qualification_sha256","native_degree_report_sha256","parameter_family_qualification_sha256"] {
            let mut t=synthetic_terms();t[field]=serde_json::json!("not-a-digest");assert!(!accepted(&t));
        }
    }
    #[test]fn role_substitution_aliases_and_directory_overlap_refuse_without_files(){
        for (field,value) in [("basename",serde_json::json!("bls_midnight_2p10")),
            ("basename",serde_json::json!("../bls_midnight_2p14")),("bytes",serde_json::json!(PARENT_BYTES-1)),
            ("uid",serde_json::json!(0)),("mode",serde_json::json!(384)),("nlink",serde_json::json!(2))] {
            let mut t=synthetic_terms();t["parent"][field]=value;assert!(!accepted(&t));
        }
        for path in ["/SOURCE_ONLY_NEVER_CREATE/params", "/SOURCE_ONLY_NEVER_CREATE/params/subdir",
            "/SOURCE_ONLY_NEVER_CREATE/params/../journal"] {
            let mut t=synthetic_terms();t["journal"]["path"]=serde_json::json!(path);assert!(!accepted(&t));
        }
        let mut t=synthetic_terms();t["journal"]["ino"]=t["materials"]["ino"].clone();assert!(!accepted(&t));
    }
    #[test]fn limits_and_broader_provider_private_or_proof_scope_cannot_be_added(){
        for (field,value) in [("seconds",121),("rss_bytes",1073741825),("cpus",3),
            ("parent_bytes",3146117),("derived_bytes",1573253)] {
            let mut t=synthetic_terms();t["limits"][field]=serde_json::json!(value);assert!(!accepted(&t));
        }
        for field in ["private_roles","native_prover","proof","provider_path","network"] {
            let mut t=synthetic_terms();t[field]=serde_json::json!(true);assert!(!accepted(&t));
        }
        let mut t=synthetic_terms();t["journal_permanent"]=serde_json::json!(false);assert!(!accepted(&t));
    }
}
