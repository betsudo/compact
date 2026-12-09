// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Only the parent authenticated entry reaches these private role/material APIs.
use super::{directory, facts, stable_metadata, same_ancestors, Facts, HeldRoleMetadata,
            PublicDirectoryExpectation, PublicFileExpectation, WorkerRole, SEED_BASENAME, OPENING_BASENAME};
use super::super::{worker_admission::{AuthenticatedGo, Terms}, capture_core::capture_original_test_core};
use midnight_base_crypto::data_provider::{FetchMode, MidnightDataProvider, OutputMode};
use midnight_ledger::{dust::DustResolver, prove::Resolver as LedgerResolver};
use midnight_serialize::{tagged_deserialize, tagged_serialize};
use midnight_transient_crypto::{curve::Fr, proofs::{ProvingKeyMaterial, VerifierKey, Zkir}};
use midnight_zkir::IrSource;
use midnight_zswap::prove::ZswapResolver;
use rand::{RngCore, SeedableRng, rngs::{OsRng, StdRng}};
use rustix::fs::{openat, fchmod, Mode, OFlags};
use sha2::{Digest,Sha256};
use std::{fs::File, io::{self, Read, Write, Seek, SeekFrom, Cursor}, path::PathBuf, sync::Arc};
#[derive(Clone, Copy)]
pub(super) enum Error { Metadata, Consumed, Existing, Entropy, Secret, Material, Capture, Output, Tracing }
fn sha(b:&[u8])->String { format!("{:x}",Sha256::digest(b)) }
fn df(e:&PublicDirectoryExpectation, f:Facts)->PublicDirectoryExpectation { PublicDirectoryExpectation {
    path:e.path.clone(),dev:f.dev,ino:f.ino,uid:f.uid,mode:f.mode,nlink:f.nlink,bytes:f.bytes,
    mtime:f.mtime,mtime_nsec:f.mtime_nsec,ctime:f.ctime,ctime_nsec:f.ctime_nsec,
}}
fn ff(name:&str,f:Facts)->PublicFileExpectation { PublicFileExpectation { basename:name.into(),
    dev:f.dev,ino:f.ino,uid:f.uid,mode:f.mode,nlink:f.nlink,bytes:f.bytes,
    mtime:f.mtime,mtime_nsec:f.mtime_nsec,ctime:f.ctime,ctime_nsec:f.ctime_nsec,
}}
struct Dir<'a> { file:File, initial:&'a PublicDirectoryExpectation, ancestors:Vec<(u64,u64)> }
impl<'a> Dir<'a> {
    fn open(e:&'a PublicDirectoryExpectation)->Result<Self,Error> {
        let (file,ancestors)=directory(e).map_err(|_|Error::Metadata)?;
        Ok(Self{file,initial:e,ancestors})
    }
    fn stable(&self)->Result<PublicDirectoryExpectation,Error> {
        let f=facts(&self.file).map_err(|_|Error::Metadata)?; let e=self.initial;
        // Child creation legitimately changes directory size/mtime/ctime, never
        // its inode/owner/mode/links. Do not relax the mounted-inode guard.
        if !f.directory || f.dev!=e.dev || f.ino!=e.ino || f.uid!=e.uid || f.mode!=e.mode || f.nlink!=e.nlink {
            return Err(Error::Metadata);
        }
        let post=df(e,f); let (_,ancestors)=directory(&post).map_err(|_|Error::Metadata)?;
        if !same_ancestors(&self.ancestors,&ancestors) { return Err(Error::Metadata); }
        Ok(post)
    }
    fn create(&self,name:&str)->Result<File,Error> {
        let flags=OFlags::CREATE|OFlags::EXCL|OFlags::RDWR|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK;
        let file=File::from(openat(&self.file,name,flags,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Existing)?);
        fchmod(&file,Mode::from_bits_truncate(0o600)).map_err(|_|Error::Metadata)?;
        let f=facts(&file).map_err(|_|Error::Metadata)?;
        if !f.regular || f.directory || f.uid!=1000 || f.mode!=0o600 || f.nlink!=1 || f.bytes!=0 || f.dev!=self.initial.dev {
            return Err(Error::Metadata);
        }
        self.file.sync_all().map_err(|_|Error::Metadata)?; self.stable()?; Ok(file)
    }
    fn material(&self,e:&PublicFileExpectation,hash:&str,cap:u64)->Result<Vec<u8>,Error> {
        let flags=OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK;
        let file=File::from(openat(&self.file,e.basename.as_str(),flags,Mode::empty()).map_err(|_|Error::Material)?);
        let before=facts(&file).map_err(|_|Error::Material)?;
        if !before.file_matches(e) || e.bytes==0 || e.bytes>cap { return Err(Error::Material); }
        let mut b=Vec::new(); (&file).take(cap+1).read_to_end(&mut b).map_err(|_|Error::Material)?;
        if b.len() as u64!=e.bytes || sha(&b)!=hash || !facts(&file).map_err(|_|Error::Material)?.file_matches(e) {
            return Err(Error::Material);
        }
        let reopened=File::from(openat(&self.file,e.basename.as_str(),flags,Mode::empty()).map_err(|_|Error::Material)?);
        if !facts(&reopened).map_err(|_|Error::Material)?.file_matches(e) { return Err(Error::Material); }
        self.stable()?; Ok(b)
    }
}
struct Secrets { seed:[u8;32], uniform:[u8;64], opening:[u8;32], seed_read:[u8;32], opening_read:[u8;32] }
impl Drop for Secrets { fn drop(&mut self) {
    self.seed.fill(0); self.uniform.fill(0); self.opening.fill(0);
    self.seed_read.fill(0); self.opening_read.fill(0);
    // Best-effort temporary clearing; no optimizer-resistant erasure claim.
}}
fn secret_write_read(file:&mut File, bytes:&[u8;32])->Result<[u8;32],Error> {
    file.write_all(bytes).map_err(|_|Error::Secret)?; file.sync_all().map_err(|_|Error::Secret)?;
    file.seek(SeekFrom::Start(0)).map_err(|_|Error::Secret)?;
    let mut read=[0u8;32];
    if file.read_exact(&mut read).is_err() { read.fill(0); return Err(Error::Secret); }
    let mut eof=[0u8;1]; let end=file.read(&mut eof);
    if !matches!(end,Ok(0)) || read!=*bytes {
        read.fill(0); return Err(Error::Secret);
    }
    Ok(read)
}
fn secret_facts(dir:&Dir<'_>,file:&File,name:&str,kind:WorkerRole)->Result<PublicFileExpectation,Error> {
    let expected=ff(name,facts(file).map_err(|_|Error::Metadata)?);
    expected.validate(kind).map_err(|_|Error::Metadata)?;
    let directory=dir.stable()?;
    let held=HeldRoleMetadata { directory:dir.file.try_clone().map_err(|_|Error::Metadata)?,
        file:file.try_clone().map_err(|_|Error::Metadata)?,ancestors:dir.ancestors.clone() };
    stable_metadata(&held,&directory,&expected,kind).map_err(|_|Error::Metadata)?;
    Ok(expected)
}
fn closed_resolver(pk:Vec<u8>,vk:Vec<u8>,ir:Vec<u8>)->Result<LedgerResolver,Error> {
    if pk.is_empty() || vk.is_empty() || ir.is_empty() { return Err(Error::Material); }
    // Public SDK fields let us avoid new(), all environment/cache discovery,
    // BASE_URL and defaults. Built-in selectors return None for exact key=test.
    // Even accidental built-in requests cannot access a directory or network:
    // synchronous reads use /dev/null/... (ENOTDIR), URL is non-network file:.
    let disabled=|| -> Result<MidnightDataProvider,Error> { Ok(MidnightDataProvider {
        fetch_mode:FetchMode::Synchronous, base_url:url::Url::parse("file:///CLOSED-NO-NETWORK/").map_err(|_|Error::Material)?,
        output_mode:OutputMode::Log, expected_data:vec![],
        dir:PathBuf::from("/dev/null/original-list-sdk1-disabled-builtins"),
    }) };
    let material=Arc::new(ProvingKeyMaterial { prover_key:pk,verifier_key:vk,ir_source:ir });
    Ok(LedgerResolver::new(ZswapResolver(disabled()?),DustResolver(disabled()?),Box::new(move|key| {
        let material=Arc::clone(&material); Box::pin(async move {
            if key.0.as_ref()!="test" { return Err(io::Error::from(io::ErrorKind::PermissionDenied)); }
            Ok(Some((*material).clone()))
        })
    })))
}
fn materials(t:&Terms)->Result<(Vec<u8>,VerifierKey,LedgerResolver),Error> {
    load_materials(&t.materials)
}
// Canonical real material loader stays private to this operational module and
// its authenticated children. This factor does not grant role/read authority.
struct CanonicalMaterialBundle {raw:Vec<u8>,verifier:VerifierKey,pk:Vec<u8>,vk:Vec<u8>,binary:Vec<u8>}
fn load_canonical_materials(m:&super::super::worker_admission::Materials)
    ->Result<CanonicalMaterialBundle,Error> { let dir=Dir::open(&m.directory)?;
    let pk=dir.material(&m.prover,&m.prover_sha256,64*1024*1024)?;
    let vk=dir.material(&m.verifier,&m.verifier_sha256,1024*1024)?;
    let binary=dir.material(&m.binary_ir,&m.binary_ir_sha256,4*1024*1024)?;
    let raw=dir.material(&m.raw_ir,&m.raw_ir_sha256,15460)?;
    // Genuine official codecs and EOF, not an empty/dummy PK bundle. Root's
    // signed fresh-keygen qualification still binds exact IR/PK/VK provenance.
    let mut pc=Cursor::new(pk.as_slice());
    let key=IrSource::load_prover_key_from_tagged(&mut pc).map_err(|_|Error::Material)?;
    if pc.position()!=pk.len() as u64 { return Err(Error::Material); }
    key.init().map_err(|_|Error::Material)?;
    // SDK PK.init does not require inner EOF. Initialized reserialization into
    // a fixed original-length buffer rejects inner suffixes/noncanonical bytes.
    let mut initialized_pk=vec![0u8;pk.len()];
    let initialized_bytes={
        let mut bounded=Cursor::new(initialized_pk.as_mut_slice());
        tagged_serialize(&key,&mut bounded).map_err(|_|Error::Material)?;
        bounded.position()
    };
    if initialized_bytes!=pk.len() as u64 || initialized_pk!=pk { return Err(Error::Material); }
    let mut vc=Cursor::new(vk.as_slice());
    let verifier:VerifierKey=tagged_deserialize(&mut vc).map_err(|_|Error::Material)?;
    if vc.position()!=vk.len() as u64 { return Err(Error::Material); }
    verifier.init().map_err(|_|Error::Material)?; // official inner EOF check
    let ir=IrSource::load(Cursor::new(&raw)).map_err(|_|Error::Material)?;
    let model=ir.model(); if ir.k()!=10 || model.k()!=10 || model.rows()!=545 { return Err(Error::Material); }
    let mut canonical=Vec::new(); tagged_serialize(&ir,&mut canonical).map_err(|_|Error::Material)?;
    if canonical!=binary { return Err(Error::Material); }
    Ok(CanonicalMaterialBundle{raw,verifier,pk,vk,binary})
}
fn load_materials(m:&super::super::worker_admission::Materials)
    ->Result<(Vec<u8>,VerifierKey,LedgerResolver),Error>{
    let b=load_canonical_materials(m)?;
    Ok((b.raw,b.verifier,closed_resolver(b.pk,b.vk,b.binary)?))
}
fn journal_line(file:&mut File,dir:&Dir<'_>,value:serde_json::Value)->Result<(),Error> {
    let mut bytes=serde_json::to_vec(&value).map_err(|_|Error::Output)?; bytes.push(b'\n');
    if bytes.len()>4096 { return Err(Error::Output); }
    file.write_all(&bytes).map_err(|_|Error::Output)?; file.sync_all().map_err(|_|Error::Output)?;
    dir.file.sync_all().map_err(|_|Error::Output)?; dir.stable()?; Ok(())
}
pub(super) fn execute(auth:AuthenticatedGo)->Result<(),Error> {
    // AuthenticatedGo has no public constructor; the entire side-effect boundary
    // is dominated by actual direct-primary GPG and executing-ELF verification.
    if !tracing::dispatcher::get_default(|dispatch| dispatch.is::<tracing::subscriber::NoSubscriber>()) {
        return Err(Error::Tracing);
    }
    let t=auth.terms();
    let journal=Dir::open(&t.targets.journal)?;
    let name=format!("original-list-sdk1-{}.consumed",t.operation_slot);
    let mut consumed=journal.create(&name).map_err(|_|Error::Consumed)?;
    journal_line(&mut consumed,&journal,serde_json::json!({"schema":"original-list-sdk1-consumption/v1",
        "operation_id":t.operation_id,"operation_slot":t.operation_slot,
        "admission_sha256":auth.body_sha256(),"state":"CONSUMED_NO_RETRY"}))?;
    // Permanent slot is consumed BEFORE role creation/entropy/material/SDK work.
    // Never delete/reset this journal or roll back partial files on any failure.
    let result=(|| -> Result<(),Error> {
        let store=Dir::open(&t.store)?; let output=Dir::open(&t.targets.output)?;
        let mut seed_file=store.create(SEED_BASENAME)?;
        let mut opening_file=store.create(OPENING_BASENAME)?;
        let mut result_file=output.create(&t.targets.result_basename)?;
        let (raw,verifier,resolver)=materials(t)?; // fail material/profile before entropy
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_ENTROPY_NO_RETRY"}))?;
        let mut secrets=Secrets{seed:[0;32],uniform:[0;64],opening:[0;32],seed_read:[0;32],opening_read:[0;32]};
        // Exact at-most-two API calls, not a claim about kernel syscall counts.
        OsRng.try_fill_bytes(&mut secrets.seed).map_err(|_|Error::Entropy)?;
        OsRng.try_fill_bytes(&mut secrets.uniform).map_err(|_|Error::Entropy)?;
        let derived=Fr::from_uniform_bytes(&secrets.uniform);
        if secrets.seed.iter().all(|x|*x==0) || derived==Fr::from(0u64) { return Err(Error::Entropy); }
        secrets.opening.copy_from_slice(&derived.as_le_bytes()); secrets.uniform.fill(0);
        secrets.seed_read=secret_write_read(&mut seed_file,&secrets.seed)?;
        secrets.opening_read=secret_write_read(&mut opening_file,&secrets.opening)?;
        store.file.sync_all().map_err(|_|Error::Secret)?;
        let opening=match Fr::from_le_bytes(&secrets.opening_read) {
            Some(value)=>value, None=>return Err(Error::Secret)
        };
        if opening.as_le_bytes().as_slice()!=secrets.opening_read.as_slice() { return Err(Error::Secret); }
        secrets.opening_read.fill(0);
        let seed_meta=secret_facts(&store,&seed_file,SEED_BASENAME,WorkerRole::Seed)?;
        let opening_meta=secret_facts(&store,&opening_file,OPENING_BASENAME,WorkerRole::Opening)?;
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"PRIVATE_ROLES_CREATED_AND_READ",
            "seed_metadata":seed_meta,"opening_metadata":opening_meta,"body_hash_or_log":false}))?;
        let rng=StdRng::from_seed(secrets.seed_read); secrets.seed_read.fill(0);
        if !tracing::dispatcher::get_default(|dispatch| dispatch.is::<tracing::subscriber::NoSubscriber>()) {
            return Err(Error::Tracing);
        }
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_SDK_GENERATION_CHECK_CAPTURE",
            "private_sdk_work_may_occur":true,"proof_forbidden":true}))?;
        let actual=futures_executor::block_on(capture_original_test_core(rng,opening,verifier,&raw,resolver))
            .map_err(|_|Error::Capture)?;
        // Recheck exact held roles after SDK work; never hash their bodies.
        let seed_after=secret_facts(&store,&seed_file,SEED_BASENAME,WorkerRole::Seed)?;
        let opening_after=secret_facts(&store,&opening_file,OPENING_BASENAME,WorkerRole::Opening)?;
        if seed_after!=seed_meta || opening_after!=opening_meta { return Err(Error::Metadata); }
        let binding=actual.binding.binding_input().as_le_bytes();
        let commitment=actual.binding.communications_commitment().as_le_bytes();
        if binding.len()!=32 || commitment.len()!=32 { return Err(Error::Capture); }
        let mut public_parent=Vec::new();
        tagged_serialize(&actual.binding.parent_binding(),&mut public_parent).map_err(|_|Error::Output)?;
        let value=serde_json::json!({"schema":"original-list-sdk1-generated-public-capture/v1",
            "operation_id":t.operation_id,"admission_sha256":auth.body_sha256(),
            "authenticated_admission_provenance":{"source_head":t.source_head,"core_sha256":t.core_sha256,
                "original_fixture_sha256":t.original_fixture_sha256,"sdk_matrix_sha256":t.sdk_matrix_sha256},
            "status":actual.binding.status(),"binding_input_le32":binding,
            "communications_commitment_le32":commitment,
            "address":midnight_compact_runtime::ledger::contract_address_bytes(&actual.binding.address()).0.as_slice(),
            "segment":actual.binding.segment(),"public_intent_parent_tagged_bytes":public_parent,
            "public_field_count":actual.binding.public_field_count(),
            "operation_counts":actual.binding.operation_counts(),
            "before_ledger_root":format!("{:?}",actual.before_ledger_root),
            "ledger_time":actual.ledger_time.to_secs(),"raw_ir_sha256":actual.raw_ir_sha256,
            "sdk_ir_k":actual.sdk_ir_k,"model_k":actual.model_k,
            "model_rows_excluding_custom_gates_and_lookups":actual.model_rows_excluding_custom_gates_and_lookups,
            "generic_proof_policy_cap":actual.generic_proof_policy_cap,
            "local_bootstrap_observation_not_chain_attestation":actual.local_bootstrap_observation_not_chain_attestation,
            "protected_directory_post_generation_metadata":store.stable()?,
            "seed_post_generation_metadata":seed_after,"opening_post_generation_metadata":opening_after,
            "reported_os_rng_api_calls":2,"kernel_rng_call_count_measured":false,
            "private_body_hash_or_log":false,"context_authenticated":false,
            "proof_parameters_admitted":false,"proof_generated":false,"funded_original_application":false,
            "qualified":false});
        let bytes=serde_json::to_vec(&value).map_err(|_|Error::Output)?;
        if bytes.len() as u64+1>t.targets.result_max_bytes { return Err(Error::Output); }
        result_file.write_all(&bytes).map_err(|_|Error::Output)?; result_file.sync_all().map_err(|_|Error::Output)?;
        fchmod(&result_file,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Output)?;
        result_file.sync_all().map_err(|_|Error::Output)?; output.file.sync_all().map_err(|_|Error::Output)?;
        let result_meta=ff(&t.targets.result_basename,facts(&result_file).map_err(|_|Error::Output)?);
        if result_meta.uid!=1000 || result_meta.mode!=0o400 || result_meta.nlink!=1 || result_meta.bytes!=bytes.len() as u64 {
            return Err(Error::Output);
        }
        let named=File::from(openat(&output.file,t.targets.result_basename.as_str(),
            OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Output)?);
        if !facts(&named).map_err(|_|Error::Output)?.file_matches(&result_meta) { return Err(Error::Output); }
        output.stable()?;
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"CAPTURE_COMPLETED_NO_PROOF",
            "public_result_sha256":sha(&bytes),"public_result_metadata":result_meta}))?;
        println!("{}",String::from_utf8(bytes).map_err(|_|Error::Output)?);
        Ok(())
    })();
    if result.is_err() { let _=journal_line(&mut consumed,&journal,serde_json::json!({"state":"FAILED_CONSUMED_NO_RETRY"})); }
    result
}

#[path = "read_worker_execution.rs"]
mod read_execution;
pub(super) fn execute_read(auth: super::super::read_worker_admission::AuthenticatedReadGo)
    -> Result<(), Error>
{ read_execution::execute(auth) }

fn read_role32(held:&HeldRoleMetadata, directory:&PublicDirectoryExpectation,
    expected:&PublicFileExpectation, kind:WorkerRole, out:&mut[u8;32]) -> Result<(),Error>
{
    stable_metadata(held,directory,expected,kind).map_err(|_|Error::Metadata)?;
    if (&held.file).read_exact(out).is_err() { out.fill(0); return Err(Error::Secret); }
    let mut eof=[0u8;1];
    if !matches!((&held.file).read(&mut eof),Ok(0)) {
        out.fill(0); return Err(Error::Secret);
    }
    stable_metadata(held,directory,expected,kind).map_err(|_|Error::Metadata)?;
    Ok(())
}

#[path="proof_worker_execution.rs"]
mod proof_execution;
pub(crate) use proof_execution::BoundProofRoles;
pub(super) fn execute_proof(auth:super::super::proof_worker_admission::AuthenticatedProofGo)
    ->Result<(),Error>{proof_execution::execute(auth)}

#[path="public_verify_execution.rs"]
mod public_verify_execution;
pub(super) fn execute_public_verify(auth:super::super::public_verify_admission::AuthenticatedVerifyGo)
    ->Result<(),Error>{public_verify_execution::execute(auth)}

#[path="genuine_parity_execution.rs"]
mod genuine_parity_execution;
pub(super)fn execute_genuine_parity(auth:super::super::genuine_parity_admission::AuthenticatedParityGo)
    ->Result<(),Error>{genuine_parity_execution::execute(auth)}

#[path="genuine_reuse_execution.rs"]
mod genuine_reuse_execution;
pub(crate)use genuine_reuse_execution::BoundReuseRoles;
pub(super)fn execute_genuine_reuse(auth:super::super::genuine_reuse_admission::AuthenticatedReuseGo)
    ->Result<(),Error>{genuine_reuse_execution::execute(auth)}

#[path="funded_execution.rs"]
mod funded_execution;
pub(crate)use funded_execution::{BoundFundedReuseRoles,BoundFundedDustRoles};
pub(super)fn execute_funded(auth:super::super::funded_admission::AuthenticatedFundedGo)
 ->Result<(),Error>{funded_execution::execute(auth)}
