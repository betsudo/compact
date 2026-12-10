// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Child of the existing private executor, reached only by AuthenticatedReadGo.
use super::{Dir, Error, load_materials, journal_line, sha, read_role32};
use super::super::{HeldRoleMetadata, hold_metadata, stable_metadata, facts, WorkerRole,
                  PublicDirectoryExpectation, PublicFileExpectation};
use super::super::super::{canonical_original_snapshot::{self, CanonicalOriginalSnapshot},
    read_worker_admission::AuthenticatedReadGo,
    capture_core::build_original_test_candidate};
use midnight_transient_crypto::curve::Fr;
use rand::{SeedableRng, rngs::StdRng};
use rustix::fs::{openat, fchmod, Mode, OFlags};
use serde::Serialize;
use std::{fs::File, io::{Read, Write}};
struct ReadSecrets { seed:[u8;32], opening:[u8;32] }
impl Drop for ReadSecrets { fn drop(&mut self) {
    self.seed.fill(0); self.opening.fill(0);
    // Best-effort temporary clearing; no optimizer-resistant erasure claim.
}}
// Private fixed-role helper, no reader/callback/accessor outside this module.
// Publication provenance is separate; all semantic conversion is shared with
// canonical comparison. Serialize flatten only (not flattened Deserialize).
#[derive(Serialize)]
struct ReadPublic<'a> {
    schema:&'static str,status:&'static str,operation_id:&'a str,admission_sha256:&'a str,
    source_head:&'a str,core_sha256:&'a str,origin_legacy_core_sha256:&'a str,
    first_capture_sha256:&'a str,origin_capture_qualification_sha256:&'a str,
    available_first_capture_tuple_matches:bool,
    #[serde(flatten)] canonical:CanonicalOriginalSnapshot,
    original_public_snapshot_complete:bool,
    sdk_normalized_checked_instance_obtained:bool,whole_tx_equality_to_first_generation:bool,
    reported_worker_os_rng_calls:u8,kernel_rng_calls_measured:bool,
    private_body_readonly:bool,private_body_hash_log_or_archive:bool,
    context_authenticated:bool,proof_parameters_admitted:bool,proof_generated:bool,
    funded_original_application:bool,replay_qualified:bool,qualified:bool,
}
pub(super) fn execute(auth:AuthenticatedReadGo)->Result<(),Error> {
    if !tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>()) {
        return Err(Error::Tracing);
    }
    let t=auth.terms();
    let journal=Dir::open(&t.targets.journal)?;
    // A distinct permanent one-use slot, before materials/private body reads.
    let name=format!("original-list-sdk1-read-{}.consumed",t.operation_slot);
    let mut consumed=journal.create(&name).map_err(|_|Error::Consumed)?;
    journal_line(&mut consumed,&journal,serde_json::json!({
        "schema":"original-list-sdk1-read-consumption/v1","operation_id":t.operation_id,
        "operation_slot":t.operation_slot,"admission_sha256":auth.body_sha256(),
        "state":"CONSUMED_NO_RETRY","private_read_may_have_occurred":false}))?;
    let result=(||->Result<(),Error>{
        let output=Dir::open(&t.targets.output)?;
        let mut result_file=output.create(&t.targets.result_basename)?;
        // Reuse the canonical genuine initialized PK/VK/binary/raw loader,
        // exact closed resolver. Material failure occurs before secret READ.
        let (raw,verifier,resolver)=load_materials(&t.materials)?;
        let seed=hold_metadata(&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
        let opening=hold_metadata(&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
        journal_line(&mut consumed,&journal,serde_json::json!({
            "state":"BEFORE_PROTECTED_READ_NO_RETRY","private_read_may_have_occurred":true,
            "new_entropy_forbidden":true,"proof_forbidden":true}))?;
        let mut secrets=ReadSecrets{seed:[0;32],opening:[0;32]};
        read_role32(&seed,&t.store,&t.seed,WorkerRole::Seed,&mut secrets.seed)?;
        read_role32(&opening,&t.store,&t.opening,WorkerRole::Opening,&mut secrets.opening)?;
        let scalar=Fr::from_le_bytes(&secrets.opening).ok_or(Error::Secret)?;
        if scalar.as_le_bytes().as_slice()!=secrets.opening.as_slice()
            || scalar==Fr::from(0u64) || secrets.seed.iter().all(|b|*b==0) {
            return Err(Error::Secret);
        }
        let rng=StdRng::from_seed(secrets.seed); secrets.seed.fill(0); secrets.opening.fill(0);
        if !tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>()) {
            return Err(Error::Tracing);
        }
        // No RNG constructor using entropy. Root must separately admit this
        // private seeded SDK reconstruction/check; API availability grants none.
        let mut candidate=futures_executor::block_on(build_original_test_candidate(
            rng,scalar,verifier,&raw,&resolver)).map_err(|_|Error::Capture)?;
        let snapshot=futures_executor::block_on(candidate.capture_original_public_snapshot(
            &raw,resolver)).map_err(|_|Error::Capture)?;
        auth.available_first_capture_matches(&snapshot).map_err(|_|Error::Capture)?;
        stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
        stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
        let projection=canonical_original_snapshot::project(&snapshot).map_err(|_|Error::Output)?;
        let dto=ReadPublic {
            schema:"original-list-sdk1-read-original-public-snapshot/v1",
            status:"AVAILABLE_ORIGIN_TUPLE_MATCHED_ORIGINAL_PUBLIC_SNAPSHOT_NO_PROOF",
            operation_id:&t.operation_id,admission_sha256:auth.body_sha256(),
            source_head:&t.source_head,core_sha256:&t.core_sha256,
            origin_legacy_core_sha256:&t.origin_legacy_core_sha256,
            first_capture_sha256:&t.first_capture_sha256,
            origin_capture_qualification_sha256:&t.origin_capture_qualification_sha256,
            available_first_capture_tuple_matches:true,
            canonical:projection.canonical,
            original_public_snapshot_complete:true,
            sdk_normalized_checked_instance_obtained:false,whole_tx_equality_to_first_generation:false,
            reported_worker_os_rng_calls:0,kernel_rng_calls_measured:false,
            private_body_readonly:true,private_body_hash_log_or_archive:false,
            context_authenticated:false,proof_parameters_admitted:false,proof_generated:false,
            funded_original_application:false,replay_qualified:false,qualified:false,
        };
        let bytes=serde_json::to_vec(&dto).map_err(|_|Error::Output)?;
        if bytes.len() as u64+1>t.targets.result_max_bytes { return Err(Error::Output); }
        result_file.write_all(&bytes).map_err(|_|Error::Output)?;
        result_file.sync_all().map_err(|_|Error::Output)?;
        fchmod(&result_file,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Output)?;
        result_file.sync_all().map_err(|_|Error::Output)?; output.file.sync_all().map_err(|_|Error::Output)?;
        let post=facts(&result_file).map_err(|_|Error::Output)?;
        if !post.regular || post.uid!=1000 || post.mode!=0o400 || post.nlink!=1 || post.bytes!=bytes.len() as u64 {
            return Err(Error::Output);
        }
        let named=File::from(openat(&output.file,t.targets.result_basename.as_str(),
            OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty())
            .map_err(|_|Error::Output)?);
        let named=facts(&named).map_err(|_|Error::Output)?;
        if (post.dev,post.ino,post.uid,post.mode,post.nlink,post.bytes,post.mtime,post.mtime_nsec,post.ctime,post.ctime_nsec)
            != (named.dev,named.ino,named.uid,named.mode,named.nlink,named.bytes,named.mtime,named.mtime_nsec,named.ctime,named.ctime_nsec) {
            return Err(Error::Output);
        }
        output.stable()?;
        journal_line(&mut consumed,&journal,serde_json::json!({
            "state":"ORIGINAL_PUBLIC_SNAPSHOT_COMPLETED_NO_PROOF","public_result_sha256":sha(&bytes),
            "private_body_hash_log_or_archive":false,"normalized_instance_obtained":false}))?;
        println!("{}",String::from_utf8(bytes).map_err(|_|Error::Output)?);
        // candidate retains its sealed SDK state/transaction through publication
        // and drops here. No private handle or proof continuation escapes.
        Ok(())
    })();
    if result.is_err() { let _=journal_line(&mut consumed,&journal,serde_json::json!({
        "state":"FAILED_CONSUMED_NO_RETRY","private_read_may_have_occurred":true})); }
    result
}
