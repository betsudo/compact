// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Rust-only fixed HTTPS acquisition into a fresh native namespace. No SDK
//! provider, material decoder, private role, SRS or application RNG route.
//! TLS transport uses cryptographic entropy; this does not authorize SDK RNG.
use super::{dust_material_stage_config as config,worker_admission as transport,
    worker_role_io::{PublicDirectoryExpectation as Directory,PublicFileExpectation as Role}};
use reqwest::{header::{HeaderMap,ACCEPT_ENCODING,CONTENT_ENCODING,CONTENT_LENGTH,CONTENT_RANGE},StatusCode};
use rustix::fs::{open,openat,mkdirat,fchmod,Dir,FileType,Mode,OFlags};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::{fs::{File,Metadata},io::{self,Read,Write,Seek,SeekFrom},
    os::unix::fs::MetadataExt,path::{Component,Path},time::Duration};
const PURPOSE:&str="acquire-three-exact-public-sdk10-dust-assets-with-sdk-user-agent-only";
// Official midnight-base-crypto1.1.1 data_provider.rs386-388 identity.
const USER_AGENT:&str="Midnight Data Provider";
const DESCRIPTOR:&str="c229c4df058fd9f90f885e2faefa4d9a75327aed44a40af0ae16b01299875d26";
#[derive(Clone,Copy)]
struct Asset{role:&'static str,url:&'static str,name:&'static str,bytes:u64,sha:&'static str}
const ASSETS:[Asset;3]=[
    Asset{role:"SDK10:dust/10/spend.prover",url:"https://srs.midnight.network/dust/10/spend.prover",name:"spend.prover",bytes:2175878,sha:"3dff9f54add761350ad02621a425d67fe3d656c8145fef8ef147870489ffdc81"},
    Asset{role:"SDK10:dust/10/spend.verifier",url:"https://srs.midnight.network/dust/10/spend.verifier",name:"spend.verifier",bytes:1351,sha:"d15a1295780549f534287a39c938005e1faa3232be21861573bd0cdb148949cb"},
    Asset{role:"SDK10:dust/10/spend.bzkir",url:"https://srs.midnight.network/dust/10/spend.bzkir",name:"spend.bzkir",bytes:2584,sha:"d211cacb22391b9db60f945787d98c16d344cbb4790246132117084c080399c1"},
];
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(super) enum Error{Arguments,Unarmed,Scope,Authentication,Image,Consumed,Namespace,Metadata,Http,Length,Hash,Output}
impl Error{pub(super) fn code(self)->&'static str{match self{
    Self::Arguments=>"REFUSED: DUST_MATERIAL_STAGE_NO_ARGUMENTS",Self::Unarmed=>"REFUSED: DUST_MATERIAL_STAGE_UNARMED",
    Self::Scope=>"REFUSED: DUST_MATERIAL_STAGE_SCOPE",Self::Authentication=>"REFUSED: DUST_MATERIAL_STAGE_SIGNATURE",
    Self::Image=>"REFUSED: DUST_MATERIAL_STAGE_IMAGE",Self::Consumed=>"REFUSED: DUST_MATERIAL_STAGE_CONSUMED",
    Self::Namespace=>"REFUSED: DUST_MATERIAL_STAGE_EXCLUSIVE_NAMESPACE",Self::Metadata=>"REFUSED: DUST_MATERIAL_STAGE_METADATA",
    Self::Http=>"REFUSED: DUST_MATERIAL_STAGE_HTTP",Self::Length=>"REFUSED: DUST_MATERIAL_STAGE_LENGTH",
    Self::Hash=>"REFUSED: DUST_MATERIAL_STAGE_HASH",Self::Output=>"REFUSED: DUST_MATERIAL_STAGE_OUTPUT",
}}}
#[derive(Deserialize,Serialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
struct ExpectedAsset{role:String,url:String,basename:String,bytes:u64,sha256:String}
#[derive(Deserialize,Serialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
struct Scope{https_acquisition:bool,tls_transport_entropy:bool,readback_new_outputs:bool,
    application_rng:bool,sdk_provider:bool,existing_material_read:bool,private_roles:bool,srs:bool,
    key_decode:bool,proof:bool,funding:bool}
#[derive(Deserialize,Serialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
struct Limits{seconds:u64,rss_bytes:u64,stdout_bytes:u64,stderr_bytes:u64,cpus:u8,
    requests:u8,redirects:u8,retries:u8,connect_seconds:u64,read_seconds:u64,request_seconds:u64,total_asset_bytes:u64}
#[derive(Deserialize,Serialize,PartialEq,Eq)]#[serde(deny_unknown_fields)]
struct Terms{purpose:String,operation_id:String,slot:String,source_head:String,sdk_matrix_sha256:String,
    descriptor_sha256:String,selector:String,static_namespace:String,static_package_version:String,
    user_agent:String,assets:[ExpectedAsset;3],parent:Directory,output_leaf:String,journal:Directory,journal_permanent:bool,
    scope:Scope,limits:Limits}
#[derive(Deserialize)]#[serde(deny_unknown_fields)]
struct Parsed{schema:String,terms:Terms,full_source_manifest_sha256:String,normal_elf_sha256:String}
// Constructor is private and dominated by an actual verified GPG child/image.
// No old grant, caller bool, parsed Go or digest converts into this type.
struct Authenticated{parsed:Parsed,body_sha256:String}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn digest(s:&str,n:usize)->bool{s.len()==n&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c))}
fn leaf(slot:&str)->String{format!("dust-sdk10-assets-{slot}")}
fn validate(t:&Terms)->Result<(),Error>{
    let s=&t.scope;let l=&t.limits;
    if t.purpose!=PURPOSE||t.user_agent!=USER_AGENT||!t.operation_id.starts_with("original-list-sdk1-dust-stage-sdk-ua-")
        ||t.operation_id.len()>128||!t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'||b==b'_')
        ||!digest(&t.slot,64)||!digest(&t.source_head,40)||!digest(&t.sdk_matrix_sha256,64)
        ||t.descriptor_sha256!=DESCRIPTOR||t.selector!="midnight/dust/spend"
        ||t.static_namespace!="dust/10/spend"||t.static_package_version!="10.0.0"
        ||t.output_leaf!=leaf(&t.slot)||!t.journal_permanent
        ||!s.https_acquisition||!s.tls_transport_entropy||!s.readback_new_outputs
        ||s.application_rng||s.sdk_provider||s.existing_material_read||s.private_roles||s.srs||s.key_decode||s.proof||s.funding
        ||l.seconds!=120||l.rss_bytes!=512*1024*1024||l.stdout_bytes!=65536||l.stderr_bytes!=65536||l.cpus!=2
        ||l.requests!=3||l.redirects!=0||l.retries!=0||l.connect_seconds!=10||l.read_seconds!=10
        ||l.request_seconds!=30||l.total_asset_bytes!=2179813{return Err(Error::Scope);}
    for(e,a)in t.assets.iter().zip(ASSETS){if e.role!=a.role||e.url!=a.url||e.basename!=a.name||e.bytes!=a.bytes||e.sha256!=a.sha{
        return Err(Error::Scope);
    }}
    t.parent.validate().map_err(|_|Error::Scope)?;t.journal.validate().map_err(|_|Error::Scope)?;
    if t.parent.nlink.checked_add(1).is_none()||Path::new(&t.parent.path).starts_with(&t.journal.path)
        ||Path::new(&t.journal.path).starts_with(&t.parent.path)
        ||(t.parent.dev,t.parent.ino)==(t.journal.dev,t.journal.ino){return Err(Error::Scope);}Ok(())
}
fn parse(raw:&[u8],expected:&[u8])->Result<Parsed,Error>{
    if raw.is_empty()||raw.len()>65536||expected.is_empty()||expected.len()>65536{return Err(Error::Scope);}
    let p:Parsed=serde_json::from_slice(raw).map_err(|_|Error::Scope)?;
    let e:Terms=serde_json::from_slice(expected).map_err(|_|Error::Scope)?;validate(&p.terms)?;validate(&e)?;
    if p.schema!="original-list-sdk1-dust-material-stage-admission/v2"||p.terms!=e
        ||!digest(&p.full_source_manifest_sha256,64)||!digest(&p.normal_elf_sha256,64){return Err(Error::Scope);}Ok(p)
}
fn authenticate(pins:super::worker_config::Active)->Result<Authenticated,Error>{
    let e:Terms=serde_json::from_slice(pins.terms).map_err(|_|Error::Scope)?;validate(&e)?;
    for p in[pins.body.path,pins.signature.path,pins.gpg.path,pins.keyring.path,pins.home.path]{
        if Path::new(p).starts_with(&e.parent.path)||Path::new(p).starts_with(&e.journal.path){return Err(Error::Scope);}
    }
    let forbidden=Path::new(&e.parent.path);
    let raw=transport::public_bytes(pins.body.path,pins.body.cap.min(65536),forbidden).map_err(|_|Error::Authentication)?;
    let parsed=parse(&raw,pins.terms)?;
    transport::verify_signed_public_body(&pins,&raw,forbidden).map_err(|_|Error::Authentication)?;
    transport::verify_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
    // Root separately binds full source/ELF/tool/CA topology and owns watchdog,
    // permanent outer bodySHA claim and clean environment. No self-hash cycle.
    Ok(Authenticated{parsed,body_sha256:sha(&raw)})
}
fn meta_dir(path:String,m:&Metadata)->Directory{Directory{path,dev:m.dev(),ino:m.ino(),uid:m.uid(),mode:m.mode()&0o7777,
    nlink:m.nlink(),bytes:m.len(),mtime:m.mtime(),mtime_nsec:m.mtime_nsec(),ctime:m.ctime(),ctime_nsec:m.ctime_nsec()}}
fn meta_role(name:&str,m:&Metadata)->Role{Role{basename:name.into(),dev:m.dev(),ino:m.ino(),uid:m.uid(),mode:m.mode()&0o7777,
    nlink:m.nlink(),bytes:m.len(),mtime:m.mtime(),mtime_nsec:m.mtime_nsec(),ctime:m.ctime(),ctime_nsec:m.ctime_nsec()}}
fn same_dir(m:&Metadata,e:&Directory)->bool{m.is_dir()&&meta_dir(e.path.clone(),m)==*e}
fn same_role(m:&Metadata,e:&Role)->bool{m.is_file()&&meta_role(&e.basename,m)==*e}
fn dir_identity(m:&Metadata,e:&Directory,nlink:u64)->bool{m.is_dir()&&m.dev()==e.dev&&m.ino()==e.ino
    &&m.uid()==e.uid&&m.mode()&0o7777==e.mode&&m.nlink()==nlink}
fn walk(e:&Directory)->Result<(File,Vec<(u64,u64)>),Error>{
    let flags=OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC;
    let mut at=File::from(open("/",flags,Mode::empty()).map_err(|_|Error::Metadata)?);
    let m=at.metadata().map_err(|_|Error::Metadata)?;let mut chain=vec![(m.dev(),m.ino())];
    for c in Path::new(&e.path).components(){match c{Component::RootDir=>{},Component::Normal(n)=>{
        at=File::from(openat(&at,n,flags,Mode::empty()).map_err(|_|Error::Metadata)?);
        let m=at.metadata().map_err(|_|Error::Metadata)?;chain.push((m.dev(),m.ino()));
    },_=>return Err(Error::Metadata)}}
    if !same_dir(&at.metadata().map_err(|_|Error::Metadata)?,e){return Err(Error::Metadata);}Ok((at,chain))
}
struct HeldDir<'a>{file:File,expected:&'a Directory,chain:Vec<(u64,u64)>}
impl<'a> HeldDir<'a>{
    fn open(e:&'a Directory)->Result<Self,Error>{let(file,chain)=walk(e)?;Ok(Self{file,expected:e,chain})}
    fn observe(&self,nlink:u64)->Result<Directory,Error>{
        let m=self.file.metadata().map_err(|_|Error::Metadata)?;
        if !dir_identity(&m,self.expected,nlink){return Err(Error::Metadata);}
        let post=meta_dir(self.expected.path.clone(),&m);let(_,chain)=walk(&post)?;
        if chain!=self.chain{return Err(Error::Metadata);}Ok(post)
    }
    fn exact(&self,e:&Directory)->Result<(),Error>{
        if !same_dir(&self.file.metadata().map_err(|_|Error::Metadata)?,e){return Err(Error::Metadata);}
        let(_,chain)=walk(e)?;if chain!=self.chain{return Err(Error::Metadata);}Ok(())
    }
}
fn consume(auth:&Authenticated)->Result<(),Error>{
    let t=&auth.parsed.terms;let d=HeldDir::open(&t.journal)?;
    let n=format!("dust-material-stage-{}.consumed.json",t.slot);
    let mut f=File::from(openat(&d.file,n.as_str(),OFlags::CREATE|OFlags::EXCL|OFlags::RDWR|OFlags::NOFOLLOW|OFlags::CLOEXEC,
        Mode::from_bits_truncate(0o600)).map_err(|_|Error::Consumed)?);
    fchmod(&f,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Consumed)?;
    let before=f.metadata().map_err(|_|Error::Consumed)?;
    if !before.is_file()||before.uid()!=1000||before.mode()&0o7777!=0o600||before.nlink()!=1||before.len()!=0{return Err(Error::Consumed);}
    let b=serde_json::to_vec(&serde_json::json!({"schema":"dust-material-stage-consumed/v1","operation_id":t.operation_id,
        "go_sha256":auth.body_sha256,"permanent":true,"retry":false})).map_err(|_|Error::Consumed)?;
    f.write_all(&b).map_err(|_|Error::Consumed)?;f.sync_all().map_err(|_|Error::Consumed)?;
    d.file.sync_all().map_err(|_|Error::Consumed)?;d.observe(t.journal.nlink)?;
    let e=meta_role(&n,&f.metadata().map_err(|_|Error::Consumed)?);
    let named=File::from(openat(&d.file,n.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,
        Mode::empty()).map_err(|_|Error::Consumed)?);
    if !same_role(&named.metadata().map_err(|_|Error::Consumed)?,&e){return Err(Error::Consumed);}Ok(())
}
struct Output{file:File,initial:Directory,leaf:String}
impl Output{
    fn create(parent:&HeldDir<'_>,name:&str)->Result<(Self,Directory),Error>{
        mkdirat(&parent.file,name,Mode::from_bits_truncate(0o700)).map_err(|_|Error::Namespace)?;
        let f=File::from(openat(&parent.file,name,OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC,
            Mode::empty()).map_err(|_|Error::Namespace)?);
        fchmod(&f,Mode::from_bits_truncate(0o700)).map_err(|_|Error::Namespace)?;
        let m=f.metadata().map_err(|_|Error::Namespace)?;
        if !m.is_dir()||m.uid()!=1000||m.mode()&0o7777!=0o700||m.nlink()!=2||m.dev()!=parent.expected.dev{
            return Err(Error::Namespace);
        }
        let initial=meta_dir(format!("{}/{}",parent.expected.path,name),&m);
        f.sync_all().map_err(|_|Error::Namespace)?;parent.file.sync_all().map_err(|_|Error::Namespace)?;
        let parent_after=parent.observe(parent.expected.nlink.checked_add(1).ok_or(Error::Namespace)?)?;
        Ok((Self{file:f,initial,leaf:name.into()},parent_after))
    }
    fn stable(&self,parent:&HeldDir<'_>,parent_after:&Directory)->Result<Directory,Error>{
        parent.exact(parent_after)?;
        let m=self.file.metadata().map_err(|_|Error::Metadata)?;
        if !dir_identity(&m,&self.initial,2){return Err(Error::Metadata);}
        let named=File::from(openat(&parent.file,self.leaf.as_str(),OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC,
            Mode::empty()).map_err(|_|Error::Metadata)?);
        let post=meta_dir(self.initial.path.clone(),&m);
        if !same_dir(&named.metadata().map_err(|_|Error::Metadata)?,&post){return Err(Error::Metadata);}Ok(post)
    }
    fn names_exact(&self)->Result<(),Error>{
        let mut d=Dir::read_from(&self.file).map_err(|_|Error::Metadata)?;let mut seen=[false;3];let mut count=0;
        for entry in &mut d{
            let e=entry.map_err(|_|Error::Metadata)?;let n=e.file_name().to_bytes();
            count+=1;if count>5{return Err(Error::Metadata);}if n==b"."||n==b".."{continue;}
            if e.file_type()!=FileType::RegularFile{return Err(Error::Metadata);}
            let i=ASSETS.iter().position(|a|a.name.as_bytes()==n).ok_or(Error::Metadata)?;
            if seen[i]{return Err(Error::Metadata);}seen[i]=true;
        }
        if seen!=[true;3]{return Err(Error::Metadata);}Ok(())
    }
}
fn response_policy(status:u16,url:&str,h:&HeaderMap,a:Asset)->Result<(),Error>{
    if status!=StatusCode::OK.as_u16()||url!=a.url||h.contains_key(CONTENT_RANGE){return Err(Error::Http);}
    let enc:Vec<_>=h.get_all(CONTENT_ENCODING).iter().collect();
    if enc.len()>1||enc.first().is_some_and(|x|!x.as_bytes().eq_ignore_ascii_case(b"identity")){return Err(Error::Http);}
    let lens:Vec<_>=h.get_all(CONTENT_LENGTH).iter().collect();
    if lens.len()>1{return Err(Error::Length);}
    if let Some(v)=lens.first(){
        let s=v.to_str().map_err(|_|Error::Length)?;
        if s.is_empty()||!s.bytes().all(|b|b.is_ascii_digit())||s.parse::<u64>().map_err(|_|Error::Length)?!=a.bytes{return Err(Error::Length);}
    }Ok(())
}
fn count_chunk(count:u64,len:usize,expected:u64)->Result<u64,Error>{
    let next=count.checked_add(u64::try_from(len).map_err(|_|Error::Length)?).ok_or(Error::Length)?;
    if next>expected{return Err(Error::Length);}Ok(next)
}
fn complete(count:u64,expected:u64)->Result<(),Error>{if count!=expected{return Err(Error::Length);}Ok(())}
#[derive(Serialize)]
struct StagedRole{role:&'static str,url:&'static str,sha256:String,metadata:Role}
struct HeldNew{file:File,reported:StagedRole}
impl HeldNew{fn stable(&self,out:&Output)->Result<(),Error>{
    if !same_role(&self.file.metadata().map_err(|_|Error::Metadata)?,&self.reported.metadata){return Err(Error::Metadata);}
    let named=File::from(openat(&out.file,self.reported.metadata.basename.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,
        Mode::empty()).map_err(|_|Error::Metadata)?);
    if !same_role(&named.metadata().map_err(|_|Error::Metadata)?,&self.reported.metadata){return Err(Error::Metadata);}Ok(())
}}
async fn acquire(client:&reqwest::Client,out:&Output,a:Asset)->Result<HeldNew,Error>{
    // This is a new, actor-created descriptor ONLY. No existing source/cache
    // role is opened, read, adopted, chmod-ed, replaced or discovered.
    let mut f=File::from(openat(&out.file,a.name,OFlags::CREATE|OFlags::EXCL|OFlags::RDWR|OFlags::NOFOLLOW|OFlags::CLOEXEC,
        Mode::from_bits_truncate(0o600)).map_err(|_|Error::Namespace)?);
    fchmod(&f,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Metadata)?;
    let initial=f.metadata().map_err(|_|Error::Metadata)?;
    if !initial.is_file()||initial.uid()!=1000||initial.nlink()!=1||initial.len()!=0||initial.mode()&0o7777!=0o600
        ||initial.dev()!=out.initial.dev{return Err(Error::Metadata);}
    out.file.sync_all().map_err(|_|Error::Metadata)?;
    let mut response=client.get(a.url).header(ACCEPT_ENCODING,"identity").send().await.map_err(|_|Error::Http)?;
    response_policy(response.status().as_u16(),response.url().as_str(),response.headers(),a)?;
    let mut count=0;let mut hash=Sha256::new();
    while let Some(chunk)=response.chunk().await.map_err(|_|Error::Http)?{
        let next=count_chunk(count,chunk.len(),a.bytes)?; // BEFORE write/hash.
        f.write_all(&chunk).map_err(|_|Error::Output)?;f.sync_data().map_err(|_|Error::Output)?;
        hash.update(&chunk);count=next;
    }
    complete(count,a.bytes)?;let actual=format!("{:x}",hash.finalize());if actual!=a.sha{return Err(Error::Hash);}
    // Full readback is restricted to this held CREATE_NEW output descriptor.
    // No arbitrary reader/path or caller callback is exposed.
    f.seek(SeekFrom::Start(0)).map_err(|_|Error::Output)?;
    let mut b=Vec::new();(&f).take(a.bytes+1).read_to_end(&mut b).map_err(|_|Error::Output)?;
    if b.len() as u64!=a.bytes||sha(&b)!=a.sha{return Err(Error::Hash);}
    let before=f.metadata().map_err(|_|Error::Metadata)?;
    if !before.is_file()||before.dev()!=initial.dev()||before.ino()!=initial.ino()||before.uid()!=1000
        ||before.nlink()!=1||before.len()!=a.bytes||before.mode()&0o7777!=0o600{return Err(Error::Metadata);}
    fchmod(&f,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Metadata)?;
    f.sync_all().map_err(|_|Error::Output)?;out.file.sync_all().map_err(|_|Error::Output)?;
    let post=f.metadata().map_err(|_|Error::Metadata)?;
    if post.dev()!=initial.dev()||post.ino()!=initial.ino()||!post.is_file()||post.uid()!=1000
        ||post.mode()&0o7777!=0o400||post.nlink()!=1||post.len()!=a.bytes{return Err(Error::Metadata);}
    let held=HeldNew{file:f,reported:StagedRole{role:a.role,url:a.url,sha256:actual,metadata:meta_role(a.name,&post)}};
    held.stable(out)?;Ok(held)
}
#[derive(Serialize)]
struct Report<'a>{schema:&'static str,status:&'static str,operation_id:&'a str,go_sha256:&'a str,
    source_head:&'a str,full_source_manifest_sha256:&'a str,normal_elf_sha256:&'a str,sdk_matrix_sha256:&'a str,
    expected_descriptor_sha256:&'static str,selector:&'static str,static_namespace:&'static str,static_package_version:&'static str,
    parent_before:&'a Directory,parent_after:Directory,directory:Directory,roles:[StagedRole;3],
    https_requests:u8,redirects:u8,retries:u8,response_decompression:bool,live_new_outputs_readback:bool,
    permanent_consumed:bool,no_retry:bool,tls_transport_entropy:bool,kernel_entropy_measured:bool,application_rng:bool,
    existing_cache_material_read:bool,srs_read:bool,private_roles:bool,key_decoded:bool,native_degree_measured:bool,
    proof:bool,funding:bool,qualified:bool}
async fn fetch_all(auth:&Authenticated,parent:&HeldDir<'_>,out:&Output,parent_after:Directory)->Result<(),Error>{
    let client=reqwest::Client::builder().https_only(true).http1_only().no_proxy().referer(false)
        .user_agent(USER_AGENT)
        .redirect(reqwest::redirect::Policy::none()).retry(reqwest::retry::never())
        .no_gzip().no_brotli().no_zstd().no_deflate()
        .connect_timeout(Duration::from_secs(10)).read_timeout(Duration::from_secs(10)).timeout(Duration::from_secs(30))
        .build().map_err(|_|Error::Http)?;
    let first=acquire(&client,out,ASSETS[0]).await?;out.stable(parent,&parent_after)?;
    let second=acquire(&client,out,ASSETS[1]).await?;out.stable(parent,&parent_after)?;
    let third=acquire(&client,out,ASSETS[2]).await?;out.stable(parent,&parent_after)?;
    first.stable(out)?;second.stable(out)?;third.stable(out)?;out.names_exact()?;
    let directory=out.stable(parent,&parent_after)?;
    let t=&auth.parsed.terms;
    let report=Report{schema:"original-list-sdk1-dust-material-stage/v1",status:"THREE_EXACT_PUBLIC_NATIVE_ASSETS_STAGED_ONLY",
        operation_id:&t.operation_id,go_sha256:&auth.body_sha256,source_head:&t.source_head,
        full_source_manifest_sha256:&auth.parsed.full_source_manifest_sha256,normal_elf_sha256:&auth.parsed.normal_elf_sha256,
        sdk_matrix_sha256:&t.sdk_matrix_sha256,expected_descriptor_sha256:DESCRIPTOR,selector:"midnight/dust/spend",
        static_namespace:"dust/10/spend",static_package_version:"10.0.0",parent_before:&t.parent,parent_after,directory,
        roles:[first.reported,second.reported,third.reported],https_requests:3,redirects:0,retries:0,response_decompression:false,
        live_new_outputs_readback:true,permanent_consumed:true,no_retry:true,tls_transport_entropy:true,kernel_entropy_measured:false,
        application_rng:false,existing_cache_material_read:false,srs_read:false,private_roles:false,key_decoded:false,
        native_degree_measured:false,proof:false,funding:false,qualified:false};
    let mut b=serde_json::to_vec(&report).map_err(|_|Error::Output)?;b.push(b'\n');
    if b.len()>65536{return Err(Error::Output);}io::stdout().lock().write_all(&b).map_err(|_|Error::Output)
}
fn execute(auth:Authenticated)->Result<(),Error>{
    consume(&auth)?; // BEFORE native mkdir, HTTP runtime/client or asset access.
    let t=&auth.parsed.terms;let parent=HeldDir::open(&t.parent)?;
    let(out,parent_after)=Output::create(&parent,&t.output_leaf)?;
    let runtime=tokio::runtime::Builder::new_current_thread().enable_io().enable_time().build().map_err(|_|Error::Http)?;
    runtime.block_on(fetch_all(&auth,&parent,&out,parent_after))
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error>{
    if arguments!=0{return Err(Error::Arguments);}let pins=config::active().ok_or(Error::Unarmed)?;
    let auth=authenticate(pins)?;
    // No tracing/log subscriber/sink is initialized. Root must preserve that
    // topology; all library errors/panics are mapped to fixed nondata text.
    tracing::subscriber::with_default(tracing::subscriber::NoSubscriber::default(),||execute(auth))
}
#[cfg(test)]mod tests{
    use super::*;
    #[test]fn closed_and_argument_routes_refuse_before_all_io(){
        assert_eq!(dispatch(0),Err(Error::Unarmed));assert_eq!(dispatch(1),Err(Error::Arguments));
    }
    #[test]fn http_status_url_encoding_range_and_lengths_are_strict(){
        let a=ASSETS[2];let mut h=HeaderMap::new();assert_eq!(response_policy(200,a.url,&h,a),Ok(()));
        for status in[206,301,302,307,404,500]{assert_eq!(response_policy(status,a.url,&h,a),Err(Error::Http));}
        assert_eq!(response_policy(200,"http://srs.midnight.network/dust/10/spend.bzkir",&h,a),Err(Error::Http));
        h.insert(CONTENT_ENCODING,reqwest::header::HeaderValue::from_static("gzip"));
        assert_eq!(response_policy(200,a.url,&h,a),Err(Error::Http));h.remove(CONTENT_ENCODING);
        h.insert(CONTENT_ENCODING,reqwest::header::HeaderValue::from_static("identity"));
        assert_eq!(response_policy(200,a.url,&h,a),Ok(()));
        h.append(CONTENT_ENCODING,reqwest::header::HeaderValue::from_static("identity"));
        assert_eq!(response_policy(200,a.url,&h,a),Err(Error::Http));h.remove(CONTENT_ENCODING);
        h.insert(CONTENT_RANGE,reqwest::header::HeaderValue::from_static("bytes 0-1/2"));
        assert_eq!(response_policy(200,a.url,&h,a),Err(Error::Http));h.remove(CONTENT_RANGE);
        h.insert(CONTENT_LENGTH,reqwest::header::HeaderValue::from_static("2584"));assert_eq!(response_policy(200,a.url,&h,a),Ok(()));
        h.append(CONTENT_LENGTH,reqwest::header::HeaderValue::from_static("2584"));assert_eq!(response_policy(200,a.url,&h,a),Err(Error::Length));
    }
    #[test]fn chunk_accounting_refuses_before_writing_and_requires_eof_length(){
        assert_eq!(count_chunk(0,4,10),Ok(4));assert_eq!(count_chunk(4,7,10),Err(Error::Length));
        assert_eq!(count_chunk(u64::MAX,1,u64::MAX),Err(Error::Length));
        assert_eq!(complete(9,10),Err(Error::Length));assert_eq!(complete(10,10),Ok(()));
    }
    fn terms_value()->serde_json::Value{
        let dir=|name:&str,ino:u64|serde_json::json!({"path":name,"dev":29,"ino":ino,"uid":1000,"mode":448,
            "nlink":2,"bytes":0,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        serde_json::json!({"purpose":PURPOSE,"operation_id":"original-list-sdk1-dust-stage-sdk-ua-SOURCE_ONLY",
            "slot":"0".repeat(64),"source_head":"a".repeat(40),"sdk_matrix_sha256":"b".repeat(64),"descriptor_sha256":DESCRIPTOR,
            "selector":"midnight/dust/spend","static_namespace":"dust/10/spend","static_package_version":"10.0.0",
            "user_agent":USER_AGENT,"assets":ASSETS.map(|a|serde_json::json!({"role":a.role,"url":a.url,"basename":a.name,"bytes":a.bytes,"sha256":a.sha})),
            "parent":dir("/SOURCE_ONLY_NEVER_CREATE/native",1),"output_leaf":leaf(&"0".repeat(64)),
            "journal":dir("/SOURCE_ONLY_NEVER_CREATE/permanent",2),"journal_permanent":true,
            "scope":{"https_acquisition":true,"tls_transport_entropy":true,"readback_new_outputs":true,"application_rng":false,
                "sdk_provider":false,"existing_material_read":false,"private_roles":false,"srs":false,"key_decode":false,"proof":false,"funding":false},
            "limits":{"seconds":120,"rss_bytes":536870912,"stdout_bytes":65536,"stderr_bytes":65536,"cpus":2,
                "requests":3,"redirects":0,"retries":0,"connect_seconds":10,"read_seconds":10,"request_seconds":30,"total_asset_bytes":2179813}})
    }
    #[test]fn purpose_and_privacy_scope_cannot_be_broadened(){
        let mut v=terms_value();let t:Terms=serde_json::from_value(v.clone()).unwrap();assert_eq!(validate(&t),Ok(()));
        for field in["application_rng","sdk_provider","existing_material_read","private_roles","srs","key_decode","proof","funding"]{
            v=terms_value();v["scope"][field]=serde_json::json!(true);
            assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        }
        v=terms_value();v["purpose"]=serde_json::json!("dust-native-material-degree-only-no-parameters-or-proof");
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
    }
    #[test]fn source_fixed_assets_and_exclusive_leaf_reject_reflection(){
        for field in["url","basename","sha256"]{
            let mut v=terms_value();v["assets"][0][field]=serde_json::json!("../arbitrary");
            assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        }
        let mut v=terms_value();v["output_leaf"]=serde_json::json!("../existing");
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        v=terms_value();v["static_namespace"]=serde_json::json!("dust/10.0.0/spend");
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
    }
    #[test]fn unverified_parser_rejects_duplicate_unknown_and_altered_terms(){
        let terms=terms_value();let expected=serde_json::to_vec(&terms).unwrap();
        let mut go=serde_json::json!({"schema":"original-list-sdk1-dust-material-stage-admission/v2","terms":terms,
            "full_source_manifest_sha256":"c".repeat(64),"normal_elf_sha256":"d".repeat(64)});
        let raw=serde_json::to_vec(&go).unwrap();assert!(parse(&raw,&expected).is_ok()); // Parsed, NOT authenticated.
        let duplicate=format!("{{\"schema\":\"other\",{}",std::str::from_utf8(&raw).unwrap().trim_start_matches('{'));
        assert!(parse(duplicate.as_bytes(),&expected).is_err());
        go["unknown"]=serde_json::json!(true);assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_err());
        go.as_object_mut().unwrap().remove("unknown");go["terms"]["limits"]["retries"]=serde_json::json!(1);
        assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_err());
    }
    #[test]fn parent_and_permanent_journal_must_be_disjoint(){
        let mut v=terms_value();v["journal"]["path"]=v["parent"]["path"].clone();
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        v=terms_value();v["journal_permanent"]=serde_json::json!(false);
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
    }
    #[test]fn sdk_user_agent_and_v2_admission_refuse_legacy_authority(){
        let terms=terms_value();let expected=serde_json::to_vec(&terms).unwrap();
        for ua in["","curl/8.18.0","midnight data provider","Midnight Data Provider "]{
            let mut v=terms_value();v["user_agent"]=serde_json::json!(ua);
            assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        }
        let mut v=terms_value();v.as_object_mut().unwrap().remove("user_agent");
        assert!(serde_json::from_value::<Terms>(v).is_err());
        v=terms_value();v["user_agent"]=serde_json::json!(true);
        assert!(serde_json::from_value::<Terms>(v).is_err());
        v=terms_value();v["purpose"]=serde_json::json!("acquire-three-exact-public-sdk10-dust-assets-only");
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        v=terms_value();v["operation_id"]=serde_json::json!("original-list-sdk1-dust-stage-SOURCE_ONLY");
        assert_eq!(validate(&serde_json::from_value(v).unwrap()),Err(Error::Scope));
        let mut go=serde_json::json!({"schema":"original-list-sdk1-dust-material-stage-admission/v2","terms":terms,
            "full_source_manifest_sha256":"c".repeat(64),"normal_elf_sha256":"d".repeat(64)});
        assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_ok()); // Parsed only, never Authenticated.
        go["schema"]=serde_json::json!("original-list-sdk1-dust-material-stage-admission/v1");
        assert!(parse(&serde_json::to_vec(&go).unwrap(),&expected).is_err());
    }
}
