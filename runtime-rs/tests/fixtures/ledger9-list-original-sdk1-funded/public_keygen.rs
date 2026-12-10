// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Distinct PUBLIC keygen purpose; all activation pins closed. No app private
//! role, wallet, context, entropy, proof or network API. Root watchdog REQUIRED.
use super::{original_keygen::{generate_original_keys, OriginalKeyMaterial, OriginalKeyPart},
    worker_role_io::{PublicDirectoryExpectation as Directory, PublicFileExpectation as Role}};
use midnight_curves::Bls12;
use midnight_proofs::{poly::{commitment::Params, kzg::params::ParamsKZG}, utils::SerdeFormat};
use midnight_transient_crypto::proofs::ParamsProver;
use rustix::fs::{open, openat, mkdirat, fchmod, Mode, OFlags};
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{fs::{File, Metadata}, io::{self, Read, Write, Seek, SeekFrom, Cursor},
    os::unix::fs::MetadataExt, path::{Path, Component}, process::{Command, Stdio}, sync::Arc};
const PRIMARY: &str = "F8851C118C66BF98DB9B1B5DB75A9FB8C6327844";
const PARAM_SHA: &str = "46b2290933cbed4c378889e4ba971f1a92888331ffb09466acd4ff61a1e2cb42";
const PARAM_BYTES: u64 = 196996;
const RAW_SHA: &str = "f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
const EACH: u64 = 16 * 1024 * 1024;
#[derive(Clone, Copy)] struct PublicInput { path: &'static str, cap: u64 }
#[derive(Clone, Copy)] struct PublicPin { path: &'static str, sha: &'static str, cap: u64 }
// Terms omit own source/ELF hashes to avoid a fixed point. Actual signed Go
// binds both; Root independently qualifies their full source-to-ELF relation.
const EXPECTED_TERMS: Option<&[u8]> = None;
const GO_BODY: Option<&str> = None;
const GO_SIGNATURE: Option<PublicInput> = None;
const GPG: Option<PublicPin> = None;
const KEYRING: Option<PublicPin> = None;
const PUBLIC_HOME: Option<&[u8]> = None;
const RAW_IR: Option<PublicPin> = None;
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum Error { Arguments, Unarmed, Format, Scope, PublicInput, Signature,
    Image, Metadata, Namespace, Parameters, Keygen, Output }
impl Error { pub(crate) fn code(self) -> &'static str { match self {
    Self::Arguments => "REFUSED: PUBLIC_KEYGEN_NO_ARGUMENTS", Self::Unarmed => "REFUSED: PUBLIC_KEYGEN_UNARMED",
    Self::Format => "REFUSED: PUBLIC_KEYGEN_FORMAT", Self::Scope => "REFUSED: PUBLIC_KEYGEN_SCOPE",
    Self::PublicInput => "REFUSED: PUBLIC_KEYGEN_INPUT", Self::Signature => "REFUSED: PUBLIC_KEYGEN_SIGNATURE",
    Self::Image => "REFUSED: PUBLIC_KEYGEN_ELF", Self::Metadata => "REFUSED: PUBLIC_KEYGEN_METADATA",
    Self::Namespace => "REFUSED: PUBLIC_KEYGEN_NAMESPACE", Self::Parameters => "REFUSED: PUBLIC_KEYGEN_CHECKED_PARAMS",
    Self::Keygen => "REFUSED: PUBLIC_KEYGEN_SDK", Self::Output => "REFUSED: PUBLIC_KEYGEN_OUTPUT",
}}}
#[derive(Deserialize, PartialEq, Eq)] #[serde(deny_unknown_fields)]
struct Limits { seconds: u64, rss_bytes: u64, stdout_bytes: u64, stderr_bytes: u64,
    output_bytes_each: u64, output_bytes_total: u64, keygen_count: u8, cpus: u8,
    host_floor_bytes: u64, guest_floor_bytes: u64 }
#[derive(Deserialize, PartialEq, Eq)] #[serde(deny_unknown_fields)]
struct Terms { operation: String, purpose: String, source_head: String, raw_sha256: String,
    sdk_matrix_sha256: String, model_k: u8, rows: usize, generic_proof_cap: u8,
    parameter_directory: Directory, parameter: Role, parameter_sha256: String,
    parameter_family_qualification_sha256: String, output_parent: Directory,
    output_basename: String, native_output_namespace: bool, limits: Limits,
    app_private_roles: bool, wallet: bool, context: bool, proof: bool, network: bool }
#[derive(Deserialize)] #[serde(deny_unknown_fields)]
struct Go { schema: String, terms: Terms, full_source_manifest_sha256: String, normal_elf_sha256: String }
struct Authenticated { go: Go, admission_sha256: String }
fn sha(b: &[u8]) -> String { format!("{:x}", Sha256::digest(b)) }
fn digest(s: &str) -> bool { s.len() == 64 && s.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)) }
fn safe_name(s: &str) -> bool { !s.is_empty() && s.len() <= 128 && s.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-' || c == b'_') }
fn terms(t: &Terms) -> Result<(), Error> {
    t.parameter_directory.validate().map_err(|_| Error::Scope)?;
    t.output_parent.validate().map_err(|_| Error::Scope)?;
    let l = &t.limits; let p = &t.parameter;
    if !safe_name(&t.operation) || !t.operation.starts_with("original-list-keygen-")
        || t.output_basename != t.operation || !t.native_output_namespace
        || t.purpose != "public-original-list-keygen-only-v1"
        || t.source_head != "f11bf08f4e9de1335616ac9000ae1fd16165546f"
        || t.raw_sha256 != RAW_SHA || !digest(&t.sdk_matrix_sha256)
        || t.model_k != 10 || t.rows != 545 || t.generic_proof_cap != 8
        || p.basename != "bls_midnight_2p10" || p.uid != 1000 || p.mode != 0o400
        || p.nlink != 1 || p.bytes != PARAM_BYTES || p.ino == 0
        || !(0..1_000_000_000).contains(&p.mtime_nsec) || !(0..1_000_000_000).contains(&p.ctime_nsec)
        || t.parameter_sha256 != PARAM_SHA || !digest(&t.parameter_family_qualification_sha256)
        || Path::new(&t.output_parent.path).starts_with(&t.parameter_directory.path)
        || Path::new(&t.parameter_directory.path).starts_with(&t.output_parent.path)
        || t.app_private_roles || t.wallet || t.context || t.proof || t.network
        || l.seconds == 0 || l.seconds > 120 || l.rss_bytes == 0 || l.rss_bytes > 1073741824
        || l.stdout_bytes != 65536 || l.stderr_bytes != 65536 || l.keygen_count != 1
        || l.output_bytes_each != EACH || l.output_bytes_total != 2 * EACH || l.cpus != 2
        || l.host_floor_bytes < 50 * 1024 * 1024 * 1024 || l.guest_floor_bytes < 4 * 1024 * 1024 * 1024 { return Err(Error::Scope); }
    Ok(())
}
fn parse(raw: &[u8], expected: &[u8]) -> Result<Go, Error> {
    if raw.len() > 65536 || expected.len() > 65536 { return Err(Error::Format); }
    let go: Go = serde_json::from_slice(raw).map_err(|_| Error::Format)?;
    let e: Terms = serde_json::from_slice(expected).map_err(|_| Error::Format)?;
    terms(&go.terms)?; terms(&e)?;
    if go.schema != "original-list-public-keygen-go/v1" || go.terms != e
        || !digest(&go.full_source_manifest_sha256) || !digest(&go.normal_elf_sha256) { return Err(Error::Scope); }
    Ok(go)
}
type Identity = (u64,u64,u32,u32,u64,u64,i64,i64,i64,i64);
fn identity(m: &Metadata) -> Identity { (m.dev(),m.ino(),m.uid(),m.mode()&0o7777,m.nlink(),m.len(),m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec()) }
fn dir_matches(m: &Metadata, e: &Directory) -> bool { m.is_dir() && identity(m) == (e.dev,e.ino,e.uid,e.mode,e.nlink,e.bytes,e.mtime,e.mtime_nsec,e.ctime,e.ctime_nsec) }
fn file_matches(m: &Metadata, e: &Role) -> bool { m.is_file() && identity(m) == (e.dev,e.ino,e.uid,e.mode,e.nlink,e.bytes,e.mtime,e.mtime_nsec,e.ctime,e.ctime_nsec) }
fn walk(path: &str) -> Result<(File, Vec<(u64,u64)>), Error> {
    let p = Path::new(path);
    if !p.is_absolute() || path.contains('\0') || path.contains("//") || p.components().count() > 64
        || path.split('/').any(|s| s == "." || s == ".." || s.starts_with("private-") || s.starts_with("protected-")) { return Err(Error::Scope); }
    let flags = OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC;
    let mut at = File::from(open("/",flags,Mode::empty()).map_err(|_| Error::Metadata)?);
    let m = at.metadata().map_err(|_| Error::Metadata)?; let mut chain = vec![(m.dev(),m.ino())];
    for c in p.components() { match c { Component::RootDir=>{}, Component::Normal(n)=>{
        at=File::from(openat(&at,n,flags,Mode::empty()).map_err(|_| Error::Metadata)?);
        let m=at.metadata().map_err(|_| Error::Metadata)?;chain.push((m.dev(),m.ino()));
    }, _=>return Err(Error::Scope) }} Ok((at,chain))
}
fn public_bytes(path: &str, cap: u64) -> Result<Vec<u8>, Error> {
    let p=Path::new(path);let name=p.file_name().ok_or(Error::PublicInput)?;
    let parent=p.parent().and_then(Path::to_str).ok_or(Error::PublicInput)?;let (at,chain)=walk(parent)?;
    let file=File::from(openat(&at,name,OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_| Error::PublicInput)?);
    let before=file.metadata().map_err(|_| Error::PublicInput)?;
    if !before.is_file() || before.nlink()!=1 || before.len()==0 || before.len()>cap { return Err(Error::PublicInput); }
    let mut raw=Vec::new();(&file).take(cap+1).read_to_end(&mut raw).map_err(|_| Error::PublicInput)?;
    let (again,after_chain)=walk(parent)?;let named=File::from(openat(&again,name,OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_| Error::PublicInput)?);
    if chain!=after_chain || identity(&before)!=identity(&file.metadata().map_err(|_| Error::PublicInput)?)
        || identity(&before)!=identity(&named.metadata().map_err(|_| Error::PublicInput)?) || raw.len() as u64!=before.len() { return Err(Error::PublicInput); }
    Ok(raw)
}
fn accepted(success: bool, status: &[u8]) -> bool {
    if !success || status.len()>65536 { return false; } let Ok(s)=std::str::from_utf8(status) else {return false;};let mut n=0;
    for line in s.lines() { let f:Vec<_>=line.split_whitespace().collect();if f.len()<2||f[0]!="[GNUPG:]" {return false;}
        match f[1] { "VALIDSIG"=>{if (f.len()!=11&&f.len()!=12)||f[2]!=PRIMARY||(f.len()==12&&f[11]!=PRIMARY){return false;}n+=1;},
            "NEWSIG"|"KEY_CONSIDERED"|"SIG_ID"|"GOODSIG"|"TRUST_UNDEFINED"|"TRUST_FULLY"|"TRUST_ULTIMATE"=>{},_=>return false }
    } n==1
}
fn authenticate(expected:&[u8],body:&str,sig:PublicInput,gpg:PublicPin,keyring:PublicPin,home:&[u8]) -> Result<Authenticated,Error> {
    let raw=public_bytes(body,65536)?;let go=parse(&raw,expected)?;
    let signature=public_bytes(sig.path,sig.cap.min(65536))?;
    if sha(&public_bytes(gpg.path,gpg.cap.min(128*1024*1024))?)!=gpg.sha
        || sha(&public_bytes(keyring.path,keyring.cap.min(1024*1024))?)!=keyring.sha {return Err(Error::Signature);}
    let home:Directory=serde_json::from_slice(home).map_err(|_| Error::Format)?;home.validate().map_err(|_| Error::Scope)?;
    let (hd,_)=walk(&home.path)?;if !dir_matches(&hd.metadata().map_err(|_| Error::Signature)?,&home){return Err(Error::Signature);}
    // EXTERNAL Root watchdog must bound child tree/time/RSS/capture. This
    // synchronous transport is not an internal deadline or hermetic sandbox.
    let mut child=Command::new(gpg.path).env_clear().env("LC_ALL","C").args(["--no-options","--batch","--no-tty","--homedir",&home.path,"--no-default-keyring","--keyring",keyring.path,"--lock-never","--no-auto-check-trustdb","--no-auto-key-retrieve","--auto-key-locate","clear","--status-fd=1","--verify",sig.path,"-"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().map_err(|_| Error::Signature)?;
    if child.stdin.take().ok_or(Error::Signature)?.write_all(&raw).is_err(){let _=child.kill();let _=child.wait();return Err(Error::Signature);}
    let out=child.wait_with_output().map_err(|_| Error::Signature)?;
    if out.stderr.len()>65536 || !accepted(out.status.success(),&out.stdout)
        || public_bytes(sig.path,sig.cap.min(65536))?!=signature
        || sha(&public_bytes(gpg.path,gpg.cap.min(128*1024*1024))?)!=gpg.sha
        || sha(&public_bytes(keyring.path,keyring.cap.min(1024*1024))?)!=keyring.sha {return Err(Error::Signature);}
    let mut image=Vec::new();File::open("/proc/self/exe").map_err(|_| Error::Image)?.take(128*1024*1024+1).read_to_end(&mut image).map_err(|_| Error::Image)?;
    if image.len()>128*1024*1024 || sha(&image)!=go.normal_elf_sha256 {return Err(Error::Image);}
    Ok(Authenticated{go,admission_sha256:sha(&raw)})
}
fn checked_params(raw:&[u8]) -> Result<ParamsProver,Error> {
    // Bound header/hash BEFORE SDK allocation or point decoding.
    if raw.len() as u64!=PARAM_BYTES || raw.get(..4)!=Some(10u32.to_le_bytes().as_slice()) || sha(raw)!=PARAM_SHA {return Err(Error::Parameters);}
    let mut c=Cursor::new(raw);let p=ParamsKZG::<Bls12>::read_custom(&mut c,SerdeFormat::RawBytes).map_err(|_| Error::Parameters)?;
    if c.position()!=PARAM_BYTES || p.max_k()!=10 {return Err(Error::Parameters);}
    let mut round=Vec::new();p.write_custom(&mut round,SerdeFormat::RawBytes).map_err(|_| Error::Parameters)?;
    if round!=raw {return Err(Error::Parameters);}Ok(ParamsProver(Arc::new(p)))
}
struct Capped<'a> { file:&'a mut File, written:u64, limit:u64 }
impl Write for Capped<'_> {
    fn write(&mut self,b:&[u8])->io::Result<usize>{if b.len() as u64>self.limit-self.written{return Err(io::Error::from(io::ErrorKind::FileTooLarge));}let n=self.file.write(b)?;self.written+=n as u64;Ok(n)}
    fn flush(&mut self)->io::Result<()>{self.file.flush()}
}
fn create(at:&File,name:&str)->Result<File,Error>{Ok(File::from(openat(at,name,OFlags::RDWR|OFlags::CREATE|OFlags::EXCL|OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::from_raw_mode(0o600)).map_err(|_| Error::Namespace)?))}
fn finish(mut file:File,expected:u64,at:&File,name:&str)->Result<(u64,String),Error>{
    file.flush().and_then(|_|file.sync_all()).map_err(|_| Error::Output)?;fchmod(&file,Mode::from_raw_mode(0o400)).map_err(|_| Error::Output)?;file.sync_all().map_err(|_| Error::Output)?;
    let before=file.metadata().map_err(|_| Error::Output)?;
    if !before.is_file()||before.uid()!=1000||before.mode()&0o7777!=0o400||before.nlink()!=1||before.len()!=expected||expected==0||expected>EACH{return Err(Error::Output);}
    file.seek(SeekFrom::Start(0)).map_err(|_| Error::Output)?;let mut hash=Sha256::new();let mut count=0;let mut buf=[0u8;8192];
    loop{let n=file.read(&mut buf).map_err(|_| Error::Output)?;if n==0{break;}count+=n as u64;if count>EACH{return Err(Error::Output);}hash.update(&buf[..n]);}
    let named=File::from(openat(at,name,OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_| Error::Output)?);
    if count!=expected||identity(&before)!=identity(&file.metadata().map_err(|_| Error::Output)?)||identity(&before)!=identity(&named.metadata().map_err(|_| Error::Output)?){return Err(Error::Output);}Ok((count,format!("{:x}",hash.finalize())))
}
fn stable_namespace(parent:&File,dir:&File,t:&Terms,chain:&[(u64,u64)],identity_before:(u64,u64))->Result<(),Error>{
    let (named,now)=walk(&t.output_parent.path)?;let pm=parent.metadata().map_err(|_| Error::Namespace)?;let nm=named.metadata().map_err(|_| Error::Namespace)?;
    if now!=chain||(pm.dev(),pm.ino(),pm.uid(),pm.mode()&0o7777)!=(nm.dev(),nm.ino(),1000,0o700){return Err(Error::Namespace);}
    let reopened=File::from(openat(&named,t.output_basename.as_str(),OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::empty()).map_err(|_| Error::Namespace)?);
    for f in [dir,&reopened]{let m=f.metadata().map_err(|_| Error::Namespace)?;if !m.is_dir()||(m.dev(),m.ino())!=identity_before||m.uid()!=1000||m.mode()&0o7777!=0o700{return Err(Error::Namespace);}}Ok(())
}
async fn execute(a:Authenticated,raw_pin:PublicPin)->Result<Vec<u8>,Error>{
    let t=&a.go.terms;if raw_pin.cap!=15460{return Err(Error::PublicInput);}let raw=public_bytes(raw_pin.path,15460)?;if raw.len()!=15460||sha(&raw)!=RAW_SHA||raw_pin.sha!=RAW_SHA{return Err(Error::PublicInput);}
    let (parent,chain)=walk(&t.output_parent.path)?;if !dir_matches(&parent.metadata().map_err(|_| Error::Metadata)?,&t.output_parent){return Err(Error::Metadata);}
    mkdirat(&parent,t.output_basename.as_str(),Mode::from_raw_mode(0o700)).map_err(|_| Error::Namespace)?;
    let dir=File::from(openat(&parent,t.output_basename.as_str(),OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::empty()).map_err(|_| Error::Namespace)?);
    let dm=dir.metadata().map_err(|_| Error::Namespace)?;let id=(dm.dev(),dm.ino());
    stable_namespace(&parent,&dir,t,&chain,id)?;
    // Durable exclusive namespace + consumed journal BEFORE SRS/keygen. No
    // retry/reset/delete; partial output stays. Not a global cross-store ledger.
    let journal=serde_json::to_vec(&serde_json::json!({"purpose":t.purpose,"operation":t.operation,"admission_sha256":a.admission_sha256,"consumed":true,"keygen_count_max":1,"proof_admitted":false})).map_err(|_| Error::Output)?;
    let mut jf=create(&dir,"consumed.json")?;jf.write_all(&journal).map_err(|_| Error::Output)?;finish(jf,journal.len() as u64,&dir,"consumed.json")?;dir.sync_all().and_then(|_|parent.sync_all()).map_err(|_| Error::Namespace)?;
    let (pd,pchain)=walk(&t.parameter_directory.path)?;if !dir_matches(&pd.metadata().map_err(|_| Error::Metadata)?,&t.parameter_directory){return Err(Error::Metadata);}
    let pf=File::from(openat(&pd,t.parameter.basename.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_| Error::Parameters)?);
    if !file_matches(&pf.metadata().map_err(|_| Error::Metadata)?,&t.parameter){return Err(Error::Metadata);}
    let mut bytes=Vec::new();(&pf).take(PARAM_BYTES+1).read_to_end(&mut bytes).map_err(|_| Error::Parameters)?;
    let params=checked_params(&bytes)?;let keys=generate_original_keys(&raw,&params).await.map_err(|_| Error::Keygen)?;
    let mut rows=Vec::new();let mut total=journal.len() as u64;
    for (name,part) in [("test.prover",OriginalKeyPart::Prover),("test.verifier",OriginalKeyPart::Verifier),("test.bzkir",OriginalKeyPart::Ir)]{
        stable_namespace(&parent,&dir,t,&chain,id)?;let mut f=create(&dir,name)?;let mut writer=Capped{file:&mut f,written:0,limit:EACH.min(2*EACH-total)};keys.write_tagged(part,&mut writer).map_err(|_| Error::Output)?;let n=writer.written;drop(writer);
        let (n,digest)=finish(f,n,&dir,name)?;total+=n;if total>2*EACH{return Err(Error::Output);}dir.sync_all().map_err(|_| Error::Output)?;rows.push(serde_json::json!({"basename":name,"bytes":n,"sha256":digest,"mode":256,"uid":1000,"nlink":1}));
    }
    let (named,pc)=walk(&t.parameter_directory.path)?;let pn=File::from(openat(&named,t.parameter.basename.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_| Error::Metadata)?);
    if pc!=pchain||!dir_matches(&pd.metadata().map_err(|_| Error::Metadata)?,&t.parameter_directory)||!file_matches(&pf.metadata().map_err(|_| Error::Metadata)?,&t.parameter)||!file_matches(&pn.metadata().map_err(|_| Error::Metadata)?,&t.parameter){return Err(Error::Metadata);}
    stable_namespace(&parent,&dir,t,&chain,id)?;
    let mut result=serde_json::to_vec(&serde_json::json!({"schema":"original-list-public-keygen-result/v1","status":"SDK_KEYS_GENERATED_AND_TAGGED_ONLY","operation":t.operation,"raw_ir_sha256":RAW_SHA,"params_k":10,"params_sha256":PARAM_SHA,"family_qualification_sha256":t.parameter_family_qualification_sha256,"generic_proof_cap":8,"files":rows,"proof_admitted":false,"qualified":false})).map_err(|_| Error::Output)?;result.push(b'\n');if result.len()>65536{return Err(Error::Output);}Ok(result)
}
/// Closed before all IO if any activation pin is absent. Root must supply a
/// finite signed Go AND external whole-process watcher before any normal run.
pub(crate) async fn dispatch(argument_count:usize)->Result<Vec<u8>,Error>{
    if argument_count!=0{return Err(Error::Arguments);}
    let expected=EXPECTED_TERMS.ok_or(Error::Unarmed)?;let body=GO_BODY.ok_or(Error::Unarmed)?;
    let sig=GO_SIGNATURE.ok_or(Error::Unarmed)?;let gpg=GPG.ok_or(Error::Unarmed)?;let keyring=KEYRING.ok_or(Error::Unarmed)?;
    let home=PUBLIC_HOME.ok_or(Error::Unarmed)?;let raw=RAW_IR.ok_or(Error::Unarmed)?;
    let a=authenticate(expected,body,sig,gpg,keyring,home)?;execute(a,raw).await
}
/// Root registers this distinct entry; only fixed source pins, no caller config.
pub async fn run_public_original_list_keygen()->Result<Vec<u8>, &'static str>{
    dispatch(std::env::args_os().skip(1).count()).await.map_err(|e|e.code())
}
#[cfg(test)]mod tests{
    use super::*;
    #[test]fn all_seven_source_pins_are_unarmed(){
        assert!(EXPECTED_TERMS.is_none()&&GO_BODY.is_none()&&GO_SIGNATURE.is_none()&&GPG.is_none()&&KEYRING.is_none()&&PUBLIC_HOME.is_none()&&RAW_IR.is_none());
        assert!(matches!(futures_executor::block_on(dispatch(0)),Err(Error::Unarmed)));
    }
    #[test]fn argument_refusal_precedes_activation(){assert!(matches!(futures_executor::block_on(dispatch(1)),Err(Error::Arguments)));}
    #[test]fn old_or_unsafe_operation_name_refuses(){for name in ["","../old","old/x","old\0x"]{assert!(!safe_name(name));}}
    #[test]fn status_string_or_wrong_exit_cannot_authenticate(){
        let valid=format!("[GNUPG:] VALIDSIG {} 2026-12-08 1796688000 0 4 0 1 10 00 {}\n",PRIMARY,PRIMARY);
        assert!(accepted(true,valid.as_bytes()));assert!(!accepted(false,valid.as_bytes()));
        assert!(!accepted(true,b"verified:true"));assert!(!accepted(true,format!("{valid}{valid}").as_bytes()));
    }
    #[test]fn bad_header_or_length_refuses_before_sdk_decode(){
        // Declared NONSECRET negative bytes, not actual parameter material.
        assert!(checked_params(&[]).is_err());assert!(checked_params(&[0u8;4]).is_err());
        let mut bad=vec![0u8;PARAM_BYTES as usize];assert!(checked_params(&bad).is_err());
        bad[..4].copy_from_slice(&10u32.to_le_bytes());assert!(checked_params(&bad).is_err());
    }
}
