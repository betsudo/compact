// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Fixed native Dust key inspection only. No SRS/provider/check/prove/entropy.
//! Material body access is private and dominated by genuine authentication and
//! durable consumption. Root alone may later activate a source-reviewed ELF.
use super::{dust_native_degree_config as config, worker_admission as transport,
    worker_role_io::{PublicDirectoryExpectation as Directory, PublicFileExpectation as Role}};
use midnight_serialize::{Deserializable, Serializable, tagged_deserialize, tagged_serialize};
use midnight_transient_crypto_dust_legacy::proofs::{VerifierKey, Zkir as OldZkir};
use midnight_zkir_dust_legacy::{IrMinorVersion, IrSource};
use midnight_zk_stdlib_dust_legacy::{MidnightPK, MidnightVK, Relation, ZkStdLibArch};
use midnight_proofs_dust_legacy::utils::SerdeFormat;
use rustix::fs::{open, openat, fchmod, Mode, OFlags};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{fs::{File, Metadata}, io::{self, Cursor, Read, Write},
    os::unix::fs::MetadataExt, path::{Component, Path}};
const PURPOSE: &str = "dust-native-material-degree-only-no-parameters-or-proof";
const STATIC_NAMESPACE: &str = "dust/10/spend"; // Blob version10; package version is10.0.0.
const DESCRIPTOR: &str = "c229c4df058fd9f90f885e2faefa4d9a75327aed44a40af0ae16b01299875d26";
const PK_HASH: &str = "3dff9f54add761350ad02621a425d67fe3d656c8145fef8ef147870489ffdc81";
const VK_HASH: &str = "d15a1295780549f534287a39c938005e1faa3232be21861573bd0cdb148949cb";
const IR_HASH: &str = "d211cacb22391b9db60f945787d98c16d344cbb4790246132117084c080399c1";
const PK_BYTES: usize = 2_175_878;
const VK_BYTES: usize = 1_351;
const IR_BYTES: usize = 2_584;
const INNER_CAP: usize = 64 * 1024 * 1024;
const MAX_INSPECTION_K: u8 = 14; // Resource policy only, never proving authority.
const TEXT: &[u8] = include_bytes!("official-dust-spend-v2-source.zkir");
const TEXT_HASH: &str = "34a9adee3f20e5042da73432dc081973b53687e7bc30dd9efc046061f3d172cb";
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Error { Unarmed, Arguments, Scope, Authentication, Image, Metadata,
    Consumed, Material, Codec, Bound, DegreeMismatch, Output }
impl Error { pub(super) fn code(self) -> &'static str { match self {
    Self::Unarmed=>"REFUSED: DUST_NATIVE_DEGREE_UNARMED",
    Self::Arguments=>"REFUSED: DUST_NATIVE_DEGREE_NO_ARGUMENTS",
    Self::Scope=>"REFUSED: DUST_NATIVE_DEGREE_SCOPE",
    Self::Authentication=>"REFUSED: DUST_NATIVE_DEGREE_SIGNATURE",
    Self::Image=>"REFUSED: DUST_NATIVE_DEGREE_IMAGE",
    Self::Metadata=>"REFUSED: DUST_NATIVE_DEGREE_METADATA",
    Self::Consumed=>"REFUSED: DUST_NATIVE_DEGREE_CONSUMED",
    Self::Material=>"REFUSED: DUST_NATIVE_DEGREE_ROLE",
    Self::Codec=>"REFUSED: DUST_NATIVE_DEGREE_CODEC",
    Self::Bound=>"REFUSED: DUST_NATIVE_DEGREE_RESOURCE_BOUND",
    Self::DegreeMismatch=>"REFUSED: DUST_NATIVE_DEGREE_MISMATCH_REQUIRES_NEW_POLICY",
    Self::Output=>"REFUSED: DUST_NATIVE_DEGREE_OUTPUT",
}}}
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Limits { seconds:u64, rss_bytes:u64, stdout_bytes:u64, stderr_bytes:u64,
    cpus:u8, inner_bytes:usize, inspection_max_k:u8 }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Terms { purpose:String, operation_id:String, slot:String, source_head:String,
    sdk_matrix_sha256:String, expected_descriptor_sha256:String,
    selector:String, static_namespace:String, textual_k:u8,
    materials:Directory, prover:Role, verifier:Role, binary_ir:Role,
    journal:Directory, journal_permanent:bool, limits:Limits }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parsed { schema:String, terms:Terms, full_source_manifest_sha256:String, normal_elf_sha256:String }
// Private constructor: neither parsed metadata, caller bool nor digest mints auth.
struct Authenticated { parsed:Parsed, go_sha256:String }
fn sha(b:&[u8])->String { format!("{:x}",Sha256::digest(b)) }
fn digest(s:&str,n:usize)->bool { s.len()==n && s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c)) }
fn name(s:&str)->bool { !s.is_empty() && s.len()<=255 && s!="." && s!=".."
    && !s.contains('/') && !s.contains('\0') }
fn namespace(s:&str)->bool { s==STATIC_NAMESPACE }
fn role_policy(r:&Role, len:usize)->bool { name(&r.basename) && r.ino!=0 && r.uid==1000
    && r.mode==0o400 && r.nlink==1 && r.bytes==len as u64
    && (0..1_000_000_000).contains(&r.mtime_nsec) && (0..1_000_000_000).contains(&r.ctime_nsec) }
fn validate(t:&Terms)->Result<(),Error> {
    let l=&t.limits;
    if t.purpose!=PURPOSE || !t.operation_id.starts_with("original-list-sdk1-dust-degree-")
        || t.operation_id.len()>128 || !t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'||b==b'_')
        || !digest(&t.slot,64) || !digest(&t.source_head,40)
        || !digest(&t.sdk_matrix_sha256,64) || t.expected_descriptor_sha256!=DESCRIPTOR
        || t.selector!="midnight/dust/spend" || !namespace(&t.static_namespace)
        || t.textual_k!=13 || !t.journal_permanent
        || l.seconds!=120 || l.rss_bytes!=1024*1024*1024 || l.stdout_bytes!=65536
        || l.stderr_bytes!=65536 || l.cpus!=2 || l.inner_bytes!=INNER_CAP
        || l.inspection_max_k!=MAX_INSPECTION_K { return Err(Error::Scope); }
    t.materials.validate().map_err(|_|Error::Scope)?;
    t.journal.validate().map_err(|_|Error::Scope)?;
    if Path::new(&t.materials.path).starts_with(&t.journal.path)
        || Path::new(&t.journal.path).starts_with(&t.materials.path)
        || (t.materials.dev,t.materials.ino)==(t.journal.dev,t.journal.ino)
        || !role_policy(&t.prover,PK_BYTES) || !role_policy(&t.verifier,VK_BYTES)
        || !role_policy(&t.binary_ir,IR_BYTES) { return Err(Error::Scope); }
    let roles=[&t.prover,&t.verifier,&t.binary_ir];
    for (i,a) in roles.iter().enumerate() { for b in roles.iter().skip(i+1) {
        if a.basename==b.basename || (a.dev,a.ino)==(b.dev,b.ino) { return Err(Error::Scope); }
    }}
    Ok(())
}
fn parse(raw:&[u8],expected:&[u8])->Result<Parsed,Error> {
    if raw.is_empty() || raw.len()>65536 || expected.is_empty() || expected.len()>65536 {
        return Err(Error::Scope);
    }
    let p:Parsed=serde_json::from_slice(raw).map_err(|_|Error::Scope)?;
    let e:Terms=serde_json::from_slice(expected).map_err(|_|Error::Scope)?;
    validate(&p.terms)?; validate(&e)?;
    if p.schema!="original-list-sdk1-dust-native-degree-admission/v1" || p.terms!=e
        || !digest(&p.full_source_manifest_sha256,64) || !digest(&p.normal_elf_sha256,64) {
        return Err(Error::Scope);
    }
    Ok(p)
}
fn authenticate(pins:super::worker_config::Active)->Result<Authenticated,Error> {
    let expected:Terms=serde_json::from_slice(pins.terms).map_err(|_|Error::Scope)?;
    validate(&expected)?;
    // All transport inputs are separately fixed SOURCE pins, never reflected
    // role names. Refuse overlap BEFORE any public input/tool read.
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
    // Root independently binds full source/ELF/tool topology and finite outer
    // watchdog. This signature helper is not an OS sandbox or internal timer.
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
    let name=format!("dust-native-degree-{}.consumed.json",t.slot);
    let mut f=File::from(openat(&d.file,name.as_str(),OFlags::CREATE|OFlags::EXCL|OFlags::WRONLY
        |OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Consumed)?);
    fchmod(&f,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Consumed)?;
    let m=f.metadata().map_err(|_|Error::Consumed)?;
    if !m.is_file() || m.uid()!=1000 || m.mode()&0o7777!=0o600 || m.nlink()!=1 || m.len()!=0 {
        return Err(Error::Consumed);
    }
    let body=serde_json::to_vec(&serde_json::json!({"schema":"dust-native-degree-consumed/v1",
        "operation_id":t.operation_id,"go_sha256":auth.go_sha256,"permanent":true,"retry":false}))
        .map_err(|_|Error::Consumed)?;
    f.write_all(&body).map_err(|_|Error::Consumed)?;f.sync_all().map_err(|_|Error::Consumed)?;
    d.file.sync_all().map_err(|_|Error::Consumed)?;d.stable(false)?;
    // Never delete/replace this receipt, including partial failure. Root must
    // preserve this namespace outside rebuildable stage/target cleanup.
    Ok(())
}
struct Capped { bytes:Vec<u8>, cap:usize }
impl Write for Capped {
    fn write(&mut self,b:&[u8])->io::Result<usize>{
        if b.len()>self.cap.saturating_sub(self.bytes.len()){
            return Err(io::Error::from(io::ErrorKind::InvalidData));
        }
        self.bytes.extend_from_slice(b);Ok(b.len())
    }
    fn flush(&mut self)->io::Result<()>{Ok(())}
}
fn encode_exact(n:usize,f:impl FnOnce(&mut Cursor<&mut [u8]>)->io::Result<()>)->Result<Vec<u8>,Error>{
    let mut b=vec![0;n];let mut c=Cursor::new(b.as_mut_slice());f(&mut c).map_err(|_|Error::Codec)?;
    if c.position()!=n as u64{return Err(Error::Codec);}Ok(b)
}
fn prefix(inner:&[u8])->Result<u8,Error>{
    if inner.len()<2 || inner.len()>INNER_CAP || inner[1]==0 || inner[1]>MAX_INSPECTION_K {
        return Err(Error::Bound);
    }Ok(inner[1])
}
// Fixed framing probe, not a copied curve/key decoder. The pinned old
// proofs0.7.3 plonk/mod.rs VERSION=0x03 and read_from_cs consume these TWO
// bytes before EvaluationDomain::new. Require the bound BEFORE that allocation.
fn domain_header(r:&mut impl Read,outer:Option<u8>)->Result<u8,Error>{
    let mut h=[0u8;2];r.read_exact(&mut h).map_err(|_|Error::Codec)?;
    if h[0]!=0x03{return Err(Error::Codec);}
    let k=h[1];
    if k==0 || k>MAX_INSPECTION_K || outer.is_some_and(|expected|k!=expected){
        return Err(Error::Bound);
    }Ok(k)
}
// Official MidnightVK layout starts with the official architecture, then one
// max-bit byte and four public-input-count bytes, then the nested proof-VK.
// Parsing these bounded fields makes no evaluation-domain allocation.
fn standalone_vk_domain(inner:&[u8])->Result<u8,Error>{
    if inner.is_empty() || inner.len()>VK_BYTES{return Err(Error::Bound);}
    let mut h=Cursor::new(inner);
    ZkStdLibArch::read(&mut h).map_err(|_|Error::Codec)?;
    let mut fixed=[0u8;5];h.read_exact(&mut fixed).map_err(|_|Error::Codec)?;
    domain_header(&mut h,None)
}
fn inflate(compressed:&[u8])->Result<Vec<u8>,Error>{
    if compressed.is_empty() || compressed.len()>PK_BYTES{return Err(Error::Bound);}
    // bufread single-member decoder retains its exact compressed cursor. Full
    // read validates CRC/trailer; suffix/concatenated members are refused.
    let mut gz=flate2::bufread::GzDecoder::new(Cursor::new(compressed));
    let mut out=Capped{bytes:Vec::new(),cap:INNER_CAP};
    io::copy(&mut gz,&mut out).map_err(|_|Error::Codec)?;
    if gz.into_inner().position()!=compressed.len() as u64{return Err(Error::Codec);}
    prefix(&out.bytes)?;Ok(out.bytes)
}
fn inspect(pk:&[u8],vk:&[u8],binary:&[u8])->Result<u8,Error>{
    // Exact externally qualified immutable body identities BEFORE SDK decode.
    if pk.len()!=PK_BYTES || sha(pk)!=PK_HASH || vk.len()!=VK_BYTES || sha(vk)!=VK_HASH
        || binary.len()!=IR_BYTES || sha(binary)!=IR_HASH {return Err(Error::Material);}
    let mut ic=Cursor::new(binary);let ir=IrSource::load_from_tagged(&mut ic).map_err(|_|Error::Codec)?;
    if ic.position()!=binary.len() as u64 || !matches!(ir.version,IrMinorVersion::V0){return Err(Error::Codec);}
    if encode_exact(binary.len(),|w|ir.serialize_to_tagged(w))?!=binary{return Err(Error::Codec);}
    if TEXT.len()!=29018 || sha(TEXT)!=TEXT_HASH{return Err(Error::Codec);}
    let text=IrSource::load(Cursor::new(TEXT)).map_err(|_|Error::Codec)?;
    if text!=ir{return Err(Error::Codec);}
    let mut vc=Cursor::new(vk);let verifier:VerifierKey=tagged_deserialize(&mut vc).map_err(|_|Error::Codec)?;
    if vc.position()!=vk.len() as u64{return Err(Error::Codec);}
    // The wrapper's Initialized(_, original) serializer echoes the original
    // inner bytes. It is NOT a canonical initialized-key writer. Extract its
    // bounded official Vec container and directly decode/rewrite MidnightVK.
    let mut vk_container=Capped{bytes:Vec::new(),cap:VK_BYTES+16};
    Serializable::serialize(&verifier,&mut vk_container).map_err(|_|Error::Codec)?;
    let mut vcc=Cursor::new(vk_container.bytes.as_slice());
    let vk_inner=<Vec<u8> as Deserializable>::deserialize(&mut vcc,0).map_err(|_|Error::Codec)?;
    if vcc.position()!=vk_container.bytes.len() as u64{return Err(Error::Codec);}
    let vk_domain=standalone_vk_domain(&vk_inner)?; // BEFORE direct decode/domain allocation.
    let mut direct_vc=Cursor::new(vk_inner.as_slice());
    let direct_vk=MidnightVK::read(&mut direct_vc,SerdeFormat::Processed).map_err(|_|Error::Codec)?;
    if direct_vc.position()!=vk_inner.len() as u64 || direct_vk.k()!=vk_domain
        || direct_vk.vk().get_domain().k()!=u32::from(vk_domain){return Err(Error::Codec);}
    if encode_exact(vk_inner.len(),|w|direct_vk.write(w,SerdeFormat::Processed))?!=vk_inner{
        return Err(Error::Codec);
    }
    verifier.init().map_err(|_|Error::Codec)?;
    // Outer tagged framing equality is retained; INNER canonicality was
    // established above by the direct initialized MidnightVK writer.
    if encode_exact(vk.len(),|w|tagged_serialize(&verifier,w))?!=vk{return Err(Error::Codec);}
    let mut pc=Cursor::new(pk);
    let key=<IrSource as OldZkir>::load_prover_key_from_tagged(&mut pc).map_err(|_|Error::Codec)?;
    if pc.position()!=pk.len() as u64{return Err(Error::Codec);}
    // Official public Vec serialization exposes the compressed native KEY
    // container, not application private data or a private-field accessor.
    // Normal entry is a fresh process, with no other key/cache initialization.
    let mut container=Capped{bytes:Vec::new(),cap:PK_BYTES+16};
    Serializable::serialize(&key,&mut container).map_err(|_|Error::Codec)?;
    let mut cc=Cursor::new(container.bytes.as_slice());
    let compressed=<Vec<u8> as Deserializable>::deserialize(&mut cc,0).map_err(|_|Error::Codec)?;
    if cc.position()!=container.bytes.len() as u64{return Err(Error::Codec);}
    let inner=inflate(&compressed)?;let k=prefix(&inner)?;
    // Official relation reader binds the PK's complete embedded public IR,
    // rather than inferring correspondence from k or the key selector.
    let mut rel=Cursor::new(&inner[2..]);
    let relation=<IrSource as Relation>::read_relation(&mut rel).map_err(|_|Error::Codec)?;
    if relation!=ir{return Err(Error::Codec);}
    // rel is now positioned at the embedded proofs proving-key VK. Its own
    // version/domain k controls EvaluationDomain allocation independently of
    // MidnightPK's outer byte1. Validate both and their equality FIRST.
    domain_header(&mut rel,Some(k))?;
    let mut checked_cursor=Cursor::new(inner.as_slice());
    let checked=MidnightPK::<IrSource>::read(&mut checked_cursor,SerdeFormat::RawBytes).map_err(|_|Error::Codec)?;
    if checked_cursor.position()!=inner.len() as u64 || checked.k()!=k
        || checked.pk().get_vk().get_domain().k()!=u32::from(k){return Err(Error::Codec);}
    if encode_exact(inner.len(),|w|checked.write(w,SerdeFormat::RawBytes))?!=inner{return Err(Error::Codec);}
    // ONLY AFTER the complete checked pass may SDK's unchecked lazy init run.
    let initialized=key.init().map_err(|_|Error::Codec)?;
    if initialized.k()!=k || initialized.pk().get_vk().get_domain().k()!=u32::from(k){
        return Err(Error::Codec);
    }
    if encode_exact(pk.len(),|w|IrSource::serialize_stdlib_v1_prover_key_to_tagged(
        IrMinorVersion::V0,&key,w))?!=pk{return Err(Error::Codec);}
    Ok(initialized.k())
}
#[derive(Serialize)]
struct Report<'a>{schema:&'static str,status:&'static str,operation_id:&'a str,go_sha256:&'a str,
    source_head:&'a str,full_source_manifest_sha256:&'a str,normal_elf_sha256:&'a str,
    sdk_matrix_sha256:&'a str,expected_public_descriptor_sha256:&'static str,
    selector:&'static str,static_namespace:&'static str,textual_expected_k:u8,actual_initialized_pk_k:u8,
    degree_matches_textual:bool,legacy_codec:&'static str,checked_inner_points_eof_canonical:bool,
    checked_relation_equals_full_public_text:bool,canonical_initialized_tagged_pk:bool,
    canonical_initialized_vk:bool,pk_bytes:usize,pk_sha256:&'static str,vk_bytes:usize,vk_sha256:&'static str,
    binary_ir_bytes:usize,binary_ir_sha256:&'static str,inspection_resource_max_k:u8,
    srs_read:bool,private_application_roles:bool,entropy:bool,proof:bool,parameters_admitted:bool,
    funding:bool,pk_vk_correspondence_proved:bool,ceremony_proved:bool,qualified:bool}
fn execute(auth:Authenticated)->Result<(),Error>{
    consume(&auth)?; // No role body or key/IR decode before permanent claim.
    let t=&auth.parsed.terms;let d=HeldDir::open(&t.materials)?;
    let pk=d.read_role(&t.prover,PK_BYTES,PK_HASH)?;
    let vk=d.read_role(&t.verifier,VK_BYTES,VK_HASH)?;
    let binary=d.read_role(&t.binary_ir,IR_BYTES,IR_HASH)?;
    let k=inspect(&pk.bytes,&vk.bytes,&binary.bytes)?;
    pk.stable(&d)?;vk.stable(&d)?;binary.stable(&d)?;d.stable(true)?;
    let report=Report{schema:"original-list-sdk1-dust-native-degree/v1",
        status:if k==13{"NATIVE_DEGREE_MEASURED_ONLY_NO_PARAMETERS_OR_PROOF"}else{"DEGREE_MISMATCH_REQUIRES_NEW_PARAMETER_POLICY"},
        operation_id:&t.operation_id,go_sha256:&auth.go_sha256,source_head:&t.source_head,
        full_source_manifest_sha256:&auth.parsed.full_source_manifest_sha256,
        normal_elf_sha256:&auth.parsed.normal_elf_sha256,sdk_matrix_sha256:&t.sdk_matrix_sha256,
        expected_public_descriptor_sha256:DESCRIPTOR,selector:"midnight/dust/spend",static_namespace:STATIC_NAMESPACE,
        textual_expected_k:13,actual_initialized_pk_k:k,degree_matches_textual:k==13,
        legacy_codec:"zkir2.2/transient2.2/stdlib1.3/proofs0.7.3/V0",checked_inner_points_eof_canonical:true,
        checked_relation_equals_full_public_text:true,canonical_initialized_tagged_pk:true,canonical_initialized_vk:true,
        pk_bytes:PK_BYTES,pk_sha256:PK_HASH,vk_bytes:VK_BYTES,vk_sha256:VK_HASH,binary_ir_bytes:IR_BYTES,
        binary_ir_sha256:IR_HASH,inspection_resource_max_k:MAX_INSPECTION_K,srs_read:false,
        private_application_roles:false,entropy:false,proof:false,parameters_admitted:false,funding:false,
        pk_vk_correspondence_proved:false,ceremony_proved:false,qualified:false};
    let mut out=serde_json::to_vec(&report).map_err(|_|Error::Output)?;out.push(b'\n');
    if out.len()>65536{return Err(Error::Output);}
    io::stdout().lock().write_all(&out).map_err(|_|Error::Output)?;
    if k!=13{return Err(Error::DegreeMismatch);}Ok(())
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error>{
    if arguments!=0{return Err(Error::Arguments);}
    let pins=config::active().ok_or(Error::Unarmed)?; // BEFORE public/private IO.
    let auth=authenticate(pins)?;
    tracing::subscriber::with_default(tracing::subscriber::NoSubscriber::default(),||execute(auth))
}
#[cfg(test)]mod tests{
    use super::*;
    #[test]fn closed_entry_and_arguments_refuse_before_io(){
        assert_eq!(dispatch(0),Err(Error::Unarmed));assert_eq!(dispatch(1),Err(Error::Arguments));
    }
    #[test]fn bounded_inner_header_is_not_a_measured_degree(){
        assert_eq!(prefix(&[]),Err(Error::Bound));assert_eq!(prefix(&[0]),Err(Error::Bound));
        assert_eq!(prefix(&[0,0]),Err(Error::Bound));assert_eq!(prefix(&[0,15]),Err(Error::Bound));
        assert_eq!(prefix(&[0,14]),Ok(14)); // Allows inspection, never proving.
    }
    #[test]fn nested_proof_vk_header_bounds_precede_sdk_domain_allocation(){
        assert_eq!(domain_header(&mut Cursor::new([]),None),Err(Error::Codec));
        assert_eq!(domain_header(&mut Cursor::new([0x03]),None),Err(Error::Codec));
        assert_eq!(domain_header(&mut Cursor::new([0x02,13]),Some(13)),Err(Error::Codec));
        assert_eq!(domain_header(&mut Cursor::new([0x03,0]),None),Err(Error::Bound));
        assert_eq!(domain_header(&mut Cursor::new([0x03,15]),None),Err(Error::Bound));
        assert_eq!(domain_header(&mut Cursor::new([0x03,14]),Some(13)),Err(Error::Bound));
        assert_eq!(domain_header(&mut Cursor::new([0x03,13]),Some(13)),Ok(13));
        assert_eq!(domain_header(&mut Cursor::new([0x03,14]),None),Ok(14));
        // Header inspection only: no SDK key/domain is constructed here.
    }
    #[test]fn static_blob_version_is_distinct_from_cargo_package_version(){
        assert!(namespace("dust/10/spend"));
        for n in ["dust/10.0.0/spend","dust/13/spend","midnight/dust/spend",""]{
            assert!(!namespace(n));
        }
    }
    #[test]fn hostile_names_are_rejected_without_files(){
        for n in ["",".","..","a/b","a\0b"]{assert!(!name(n));}assert!(name("spend.prover"));
    }
    #[test]fn admission_unknown_duplicate_purpose_and_role_lengths_refuse(){
        let dir=|path:&str,ino:u64|serde_json::json!({"path":path,"dev":29,"ino":ino,"uid":1000,
            "mode":448,"nlink":2,"bytes":0,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        let role=|name:&str,ino:u64,n:usize|serde_json::json!({"basename":name,"dev":29,"ino":ino,
            "uid":1000,"mode":256,"nlink":1,"bytes":n,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        let terms=serde_json::json!({"purpose":PURPOSE,"operation_id":"original-list-sdk1-dust-degree-SOURCE_ONLY",
            "slot":"0".repeat(64),"source_head":"a".repeat(40),"sdk_matrix_sha256":"b".repeat(64),
            "expected_descriptor_sha256":DESCRIPTOR,"selector":"midnight/dust/spend",
            "static_namespace":"dust/10/spend","textual_k":13,
            "materials":dir("/SOURCE_ONLY_NEVER_CREATE/materials",1),
            "journal":dir("/SOURCE_ONLY_NEVER_CREATE/permanent",2),"journal_permanent":true,
            "prover":role("spend.prover",3,PK_BYTES),"verifier":role("spend.verifier",4,VK_BYTES),
            "binary_ir":role("spend.bzkir",5,IR_BYTES),"limits":{"seconds":120,"rss_bytes":1073741824,
            "stdout_bytes":65536,"stderr_bytes":65536,"cpus":2,"inner_bytes":INNER_CAP,"inspection_max_k":14}});
        let expected=serde_json::to_vec(&terms).unwrap();
        let mut go=serde_json::json!({"schema":"original-list-sdk1-dust-native-degree-admission/v1",
            "terms":terms,"full_source_manifest_sha256":"c".repeat(64),"normal_elf_sha256":"d".repeat(64)});
        let raw=serde_json::to_vec(&go).unwrap();assert!(parse(&raw,&expected).is_ok()); // Parsed only, never auth.
        let duplicate=format!("{{\"schema\":\"other\",{}",std::str::from_utf8(&raw).unwrap().trim_start_matches('{'));
        assert!(parse(duplicate.as_bytes(),&expected).is_err());
        go["unknown"]=serde_json::json!(true);assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_err());
        go.as_object_mut().unwrap().remove("unknown");
        go["terms"]["purpose"]=serde_json::json!("generate-check-public-capture-only-no-proof");
        assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_err());
        go["terms"]["purpose"]=serde_json::json!(PURPOSE);
        go["terms"]["prover"]["bytes"]=serde_json::json!(PK_BYTES-1);
        assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_err());
    }
    #[test]fn capped_writer_stops_before_overflow(){
        let mut w=Capped{bytes:vec![],cap:2};assert!(w.write_all(b"ab").is_ok());
        assert!(w.write_all(b"c").is_err());assert_eq!(w.bytes,b"ab");
        assert!(encode_exact(2,|w|w.write_all(b"a")).is_err());
    }
    #[test]fn malformed_codec_input_and_wrong_roles_never_reach_sdk(){
        assert_eq!(inflate(&[]),Err(Error::Bound));assert_eq!(inflate(b"not gzip"),Err(Error::Codec));
        assert_eq!(inspect(b"ordinary",b"ordinary",b"ordinary"),Err(Error::Material));
    }
}

// Pure codec reuse only: authenticated funded child supplies the exact3 held
// bodies. This helper performs no I/O, constructs no authority or provider.
pub(super)fn checked_funded_native(pk:&[u8],vk:&[u8],ir:&[u8])->Result<(),()>{
 if pk.len()!=PK_BYTES||vk.len()!=VK_BYTES||ir.len()!=IR_BYTES
  ||sha(pk)!=PK_HASH||sha(vk)!=VK_HASH||sha(ir)!=IR_HASH{return Err(());}
 if inspect(pk,vk,ir).map_err(|_|())?!=13{return Err(());}Ok(())
}
