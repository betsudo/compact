// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Distinct Root-authenticated READ capability. No generation-token conversion.
use super::{read_worker_config as config, worker_admission::{self, Materials, Targets},
    worker_role_io::{PublicDirectoryExpectation, PublicFileExpectation, WorkerRole},
    capture_core::OriginalReconstructionPublic};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::path::Path;
const HEAD: &str = "f11bf08f4e9de1335616ac9000ae1fd16165546f";
const CORE: &str = "6d429d30c1ca4184cfd04731282e58905e9b5212c12fa3503e231686b8ee8974";
const LEGACY_CORE: &str = "d35683e17a082a94d3b1d2ad1e7625e9b0e81fa9e5de7ac5731aef9e922ad6c2";
const RAW: &str = "f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
const FIXTURE: &str = "f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf";
const FIRST_CAPTURE: &str = "d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c";
#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Error { Unarmed, Arguments, Format, Scope, Signature, Image, Execution }
impl Error { pub(super) fn code(self) -> &'static str { match self {
    Self::Unarmed => "REFUSED: READ_RECONSTRUCTION_UNARMED",
    Self::Arguments => "REFUSED: READ_RECONSTRUCTION_NO_ARGUMENTS",
    Self::Format => "REFUSED: READ_RECONSTRUCTION_FORMAT",
    Self::Scope => "REFUSED: READ_RECONSTRUCTION_SCOPE",
    Self::Signature => "REFUSED: READ_RECONSTRUCTION_ROOT_SIGNATURE",
    Self::Image => "REFUSED: READ_RECONSTRUCTION_NORMAL_ELF",
    Self::Execution => "REFUSED: READ_RECONSTRUCTION_EXECUTION",
}}}
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ReadLimits {
    pub(crate) seconds: u64, pub(crate) sampled_rss_bytes: u64,
    pub(crate) stdout_bytes: u64, pub(crate) stderr_bytes: u64,
    pub(crate) cpus: u8, pub(crate) max_os_rng_calls: u8,
}
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ReadScope {
    pub(crate) read_existing_seed_and_opening: bool,
    pub(crate) seeded_reconstruction: bool, pub(crate) key_material_read: bool,
    pub(crate) private_sdk_check_and_public_capture: bool,
    pub(crate) one_fee_bootstrap: bool, pub(crate) unsigned_bootstrap_exceptions: bool,
    pub(crate) create_secret_roles: bool, pub(crate) new_entropy: bool,
    pub(crate) proof: bool, pub(crate) original_application: bool, pub(crate) network: bool,
}
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ReadTerms {
    pub(crate) operation_id: String, pub(crate) operation_slot: String,
    pub(crate) origin_generation_slot: String, pub(crate) purpose: String,
    pub(crate) source_head: String, pub(crate) core_sha256: String,
    pub(crate) origin_legacy_core_sha256: String, pub(crate) original_fixture_sha256: String,
    pub(crate) raw_ir_sha256: String, pub(crate) sdk_matrix_sha256: String,
    pub(crate) first_capture_sha256: String, pub(crate) origin_capture_qualification_sha256: String,
    pub(crate) store: PublicDirectoryExpectation,
    pub(crate) seed: PublicFileExpectation, pub(crate) opening: PublicFileExpectation,
    pub(crate) materials: Materials, pub(crate) targets: Targets,
    pub(crate) scope: ReadScope, pub(crate) limits: ReadLimits,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ParsedReadGo { schema: String, terms: ReadTerms,
    full_source_manifest_sha256: String, normal_elf_sha256: String }
#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct OriginProvenance { pub(super) source_head: String, pub(super) core_sha256: String,
    pub(super) original_fixture_sha256: String, pub(super) sdk_matrix_sha256: String }
// Exactly the existing PUBLIC first-capture DTO. It contains no private body.
#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct FirstCapture {
    pub(super) schema: String, pub(super) operation_id: String, pub(super) admission_sha256: String,
    pub(super) authenticated_admission_provenance: OriginProvenance, pub(super) status: String,
    pub(super) binding_input_le32: Vec<u8>, pub(super) communications_commitment_le32: Vec<u8>,
    pub(super) address: Vec<u8>, pub(super) segment: u16, pub(super) public_intent_parent_tagged_bytes: Vec<u8>,
    pub(super) public_field_count: usize, pub(super) operation_counts: (usize,usize,usize),
    pub(super) before_ledger_root: String, pub(super) ledger_time: u64, pub(super) raw_ir_sha256: String,
    pub(super) sdk_ir_k: u8, pub(super) model_k: u8, pub(super) model_rows_excluding_custom_gates_and_lookups: usize,
    pub(super) generic_proof_policy_cap: u8, pub(super) local_bootstrap_observation_not_chain_attestation: bool,
    pub(super) protected_directory_post_generation_metadata: PublicDirectoryExpectation,
    pub(super) seed_post_generation_metadata: PublicFileExpectation,
    pub(super) opening_post_generation_metadata: PublicFileExpectation,
    pub(super) reported_os_rng_api_calls: u8, pub(super) kernel_rng_call_count_measured: bool,
    pub(super) private_body_hash_or_log: bool, pub(super) context_authenticated: bool,
    pub(super) proof_parameters_admitted: bool, pub(super) proof_generated: bool,
    pub(super) funded_original_application: bool, pub(super) qualified: bool,
}
pub(crate) struct AuthenticatedReadGo { parsed: ParsedReadGo, origin: FirstCapture, body_sha256: String }
impl AuthenticatedReadGo {
    pub(crate) fn terms(&self) -> &ReadTerms { &self.parsed.terms }
    pub(crate) fn body_sha256(&self) -> &str { &self.body_sha256 }
    pub(crate) fn available_first_capture_matches(&self, a: &OriginalReconstructionPublic)
        -> Result<(), ()>
    {
        let o=&self.origin;
        let mut parent=Vec::new();
        midnight_serialize::tagged_serialize(&a.binding.parent_binding(), &mut parent).map_err(|_|())?;
        let address=midnight_compact_runtime::ledger::contract_address_bytes(&a.binding.address());
        if a.binding.binding_input().as_le_bytes()!=o.binding_input_le32
            || a.binding.communications_commitment().as_le_bytes()!=o.communications_commitment_le32
            || address.0.as_slice()!=o.address.as_slice() || a.binding.segment()!=o.segment
            || parent!=o.public_intent_parent_tagged_bytes
            || a.binding.public_field_count()!=o.public_field_count
            || a.binding.operation_counts()!=o.operation_counts
            || format!("{:?}",a.before_ledger_root)!=o.before_ledger_root
            || a.ledger_time.to_secs()!=o.ledger_time || a.raw_ir_sha256!=o.raw_ir_sha256
            || a.sdk_ir_k!=o.sdk_ir_k || a.model_k!=o.model_k
            || a.model_rows_excluding_custom_gates_and_lookups!=o.model_rows_excluding_custom_gates_and_lookups {
            return Err(());
        }
        // First capture did NOT retain all fields/skips/transcripts/auxDust.
        // This is only equality of the actually retained PUBLIC tuple above.
        Ok(())
    }
}
fn sha(b:&[u8])->String { format!("{:x}",Sha256::digest(b)) }
fn digest(s:&str)->bool { s.len()==64 && s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c)) }
fn slot(s:&str)->bool { s.len()==32 && s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c)) }
fn validate(t:&ReadTerms)->Result<(),Error> {
    let s=&t.scope; let l=&t.limits;
    if !t.operation_id.starts_with("original-list-sdk1-read-reconstruct-") || t.operation_id.len()>128
        || !t.operation_id.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-')
        || !slot(&t.operation_slot) || !slot(&t.origin_generation_slot)
        || t.operation_slot==t.origin_generation_slot
        || t.purpose!="read-reconstruct-original-public-snapshot-no-proof"
        || t.source_head!=HEAD || t.core_sha256!=CORE || t.origin_legacy_core_sha256!=LEGACY_CORE
        || t.original_fixture_sha256!=FIXTURE || t.raw_ir_sha256!=RAW
        || t.first_capture_sha256!=FIRST_CAPTURE || !digest(&t.sdk_matrix_sha256)
        || !digest(&t.origin_capture_qualification_sha256)
        || !s.read_existing_seed_and_opening || !s.seeded_reconstruction || !s.key_material_read
        || !s.private_sdk_check_and_public_capture || !s.one_fee_bootstrap || !s.unsigned_bootstrap_exceptions
        || s.create_secret_roles || s.new_entropy || s.proof || s.original_application || s.network
        || l.seconds==0 || l.seconds>300 || l.sampled_rss_bytes==0 || l.sampled_rss_bytes>1536*1024*1024
        || l.stdout_bytes!=262144 || l.stderr_bytes!=262144 || l.cpus!=2 || l.max_os_rng_calls!=0 {
        return Err(Error::Scope);
    }
    t.store.validate().map_err(|_|Error::Scope)?;
    t.seed.validate(WorkerRole::Seed).map_err(|_|Error::Scope)?;
    t.opening.validate(WorkerRole::Opening).map_err(|_|Error::Scope)?;
    t.materials.directory.validate().map_err(|_|Error::Scope)?;
    t.targets.journal.validate().map_err(|_|Error::Scope)?;
    t.targets.output.validate().map_err(|_|Error::Scope)?;
    if !t.targets.journal_permanent || t.targets.result_max_bytes!=262144
        || t.targets.result_basename!="original-list-sdk1-read-reconstruction.json"
        || t.materials.raw_ir_sha256!=RAW || t.materials.raw_ir.bytes!=15460
        || !digest(&t.materials.prover_sha256) || !digest(&t.materials.verifier_sha256)
        || !digest(&t.materials.binary_ir_sha256) || !digest(&t.materials.fresh_keygen_evidence_sha256) {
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
}
fn parse(raw:&[u8], expected:&[u8], origin:&[u8])->Result<(ParsedReadGo,FirstCapture),Error> {
    if raw.is_empty() || raw.len()>65536 || expected.len()>65536 || origin.len()>65536
        || sha(origin)!=FIRST_CAPTURE { return Err(Error::Format); }
    let go:ParsedReadGo=serde_json::from_slice(raw).map_err(|_|Error::Format)?;
    let expected:ReadTerms=serde_json::from_slice(expected).map_err(|_|Error::Format)?;
    validate(&go.terms)?; validate(&expected)?;
    if go.schema!="original-list-sdk1-read-reconstruction-admission/v1" || go.terms!=expected
        || !digest(&go.full_source_manifest_sha256) || !digest(&go.normal_elf_sha256) {
        return Err(Error::Scope);
    }
    let o:FirstCapture=serde_json::from_slice(origin).map_err(|_|Error::Format)?;
    let p=&o.authenticated_admission_provenance;
    if o.schema!="original-list-sdk1-generated-public-capture/v1" || !digest(&o.admission_sha256)
        || !o.operation_id.starts_with("original-list-sdk1-funded-capture-")
        || o.status!="UNSIGNED_SDK_PUBLIC_BINDING_CAPTURE_PROOF_NOT_ADMITTED"
        || p.source_head!=HEAD || p.core_sha256!=LEGACY_CORE || p.original_fixture_sha256!=FIXTURE
        || p.sdk_matrix_sha256!=go.terms.sdk_matrix_sha256 || o.raw_ir_sha256!=RAW
        || o.sdk_ir_k!=10 || o.model_k!=10 || o.model_rows_excluding_custom_gates_and_lookups!=545
        || o.generic_proof_policy_cap!=8 || !o.local_bootstrap_observation_not_chain_attestation
        || o.segment!=1 || o.public_field_count!=468 || o.operation_counts.0!=160
        || o.binding_input_le32.len()!=32 || o.communications_commitment_le32.len()!=32
        || o.address.len()!=32 || o.public_intent_parent_tagged_bytes.len()>1024
        || o.reported_os_rng_api_calls!=2 || o.kernel_rng_call_count_measured
        || o.private_body_hash_or_log || o.context_authenticated || o.proof_parameters_admitted
        || o.proof_generated || o.funded_original_application || o.qualified
        || o.protected_directory_post_generation_metadata!=go.terms.store
        || o.seed_post_generation_metadata!=go.terms.seed
        || o.opening_post_generation_metadata!=go.terms.opening { return Err(Error::Scope); }
    Ok((go,o))
}
fn authenticate(pins:config::ActiveRead)->Result<AuthenticatedReadGo,Error> {
    let expected:ReadTerms=serde_json::from_slice(pins.transport.terms).map_err(|_|Error::Format)?;
    validate(&expected)?;
    let forbidden=Path::new(&expected.store.path);
    let raw=worker_admission::public_bytes(pins.transport.body.path,
        pins.transport.body.cap.min(65536),forbidden).map_err(|_|Error::Format)?;
    let (parsed,origin)=parse(&raw,pins.transport.terms,pins.first_capture)?;
    worker_admission::verify_signed_public_body(&pins.transport,&raw,forbidden).map_err(|_|Error::Signature)?;
    worker_admission::verify_executing_image(&parsed.normal_elf_sha256).map_err(|_|Error::Image)?;
    Ok(AuthenticatedReadGo { parsed, origin, body_sha256:sha(&raw) })
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error> {
    if arguments!=0 { return Err(Error::Arguments); }
    let pins=config::active().ok_or(Error::Unarmed)?; // BEFORE even PUBLIC IO/GPG
    let authenticated=authenticate(pins)?;
    super::worker_role_io::execute_authenticated_read(authenticated).map_err(|_|Error::Execution)
}
#[cfg(test)] mod tests {
    use super::*;
    #[test] fn closed_read_route_refuses_before_io() {
        assert!(config::active().is_none()); assert!(matches!(dispatch(0),Err(Error::Unarmed)));
        assert!(matches!(dispatch(1),Err(Error::Arguments)));
    }
    #[test] fn original_generation_body_cannot_parse_as_read_go() {
        assert!(serde_json::from_slice::<ParsedReadGo>(br#"{"schema":"original-list-sdk1-generative-capture-admission/v1","terms":{},"full_source_manifest_sha256":"","normal_elf_sha256":""}"#).is_err());
    }
    #[test] fn readonly_scope_is_not_default_or_caller_claim() {
        assert!(serde_json::from_slice::<ReadScope>(br#"{"read_existing_seed_and_opening":true}"#).is_err());
        assert!(!slot("../not-a-slot")); assert!(!slot(&"A".repeat(32)));
    }
}
