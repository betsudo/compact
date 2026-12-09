// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Strict public generative admission; actual authentication dominates execution.
use super::{worker_config as config, worker_role_io::{PublicDirectoryExpectation,
    PublicFileExpectation}};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{fs::{self, File}, io::{Read, Write}, os::unix::fs::MetadataExt,
          path::Path, process::{Command, Stdio}};

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum AdmissionError { Unarmed, Arguments, PublicInput, Format, Scope, Signature, Image, Execution }
impl AdmissionError { pub(crate) fn code(self) -> &'static str { match self {
    Self::Unarmed => "REFUSED: CAPTURE_WORKER_UNARMED",
    Self::Arguments => "REFUSED: NO_ARGUMENTS_REQUIRED",
    Self::PublicInput => "REFUSED: FIXED_PUBLIC_INPUT",
    Self::Format => "REFUSED: ADMISSION_FORMAT",
    Self::Scope => "REFUSED: ADMISSION_SCOPE",
    Self::Signature => "REFUSED: ROOT_SIGNATURE",
    Self::Image => "REFUSED: NORMAL_ELF_BINDING",
    Self::Execution => "REFUSED: AUTHENTICATED_CAPTURE_EXECUTION",
}}}
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Limits { pub(crate) seconds: u64, pub(crate) sampled_rss_bytes: u64, pub(crate) stdout_bytes: u64,
    pub(crate) stderr_bytes: u64, pub(crate) cpus: u8, pub(crate) max_os_rng_calls: u8, pub(crate) seed_draw_bytes: u16, pub(crate) opening_draw_bytes: u16 }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Scope { pub(crate) create_new_seed_and_opening: bool, pub(crate) seeded_rng: bool, pub(crate) seed_read: bool, pub(crate) opening_read: bool,
    pub(crate) key_material_read: bool, pub(crate) sdk_private_check: bool, pub(crate) public_binding_capture: bool, pub(crate) one_fee_utxo: bool,
    pub(crate) registration_bootstrap_exceptions: bool, pub(crate) unit_reward_signature_bootstrap: bool,
    pub(crate) proof: bool, pub(crate) funded_original_application: bool, pub(crate) network: bool }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Materials { pub(crate) directory: PublicDirectoryExpectation, pub(crate) verifier: PublicFileExpectation,
    pub(crate) binary_ir: PublicFileExpectation, pub(crate) prover: PublicFileExpectation, pub(crate) raw_ir: PublicFileExpectation,
    pub(crate) verifier_sha256: String, pub(crate) binary_ir_sha256: String, pub(crate) prover_sha256: String, pub(crate) raw_ir_sha256: String,
    pub(crate) fresh_keygen_evidence_sha256: String }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct PlannedSecretRole { pub(crate) basename: String, pub(crate) bytes: u64, pub(crate) uid: u32, pub(crate) mode: u32, pub(crate) nlink: u64,
                           pub(crate) initially_absent: bool }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Targets { pub(crate) journal: PublicDirectoryExpectation, pub(crate) output: PublicDirectoryExpectation,
    pub(crate) journal_permanent: bool, pub(crate) result_basename: String, pub(crate) result_max_bytes: u64 }
#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Terms {
    pub(crate) operation_id: String, pub(crate) operation_slot: String, pub(crate) purpose: String, pub(crate) source_head: String,
    pub(crate) core_sha256: String, pub(crate) original_fixture_sha256: String, pub(crate) raw_ir_sha256: String,
    pub(crate) sdk_matrix_sha256: String, pub(crate) sdk_ir_k: u8, pub(crate) model_k: u8, pub(crate) model_rows: usize,
    pub(crate) generic_proof_policy_cap: u8, pub(crate) store: PublicDirectoryExpectation,
    pub(crate) seed: PlannedSecretRole, pub(crate) opening: PlannedSecretRole, pub(crate) materials: Materials,
    pub(crate) scope: Scope, pub(crate) limits: Limits, pub(crate) targets: Targets,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ParsedGo { schema: String, terms: Terms, full_source_manifest_sha256: String,
                  normal_elf_sha256: String }
// Construction private to this module and dominated by an actual GPG child.
// No bool/status/digest factory, Clone/Debug/serde, private permission or IO API.
pub(crate) struct AuthenticatedGo { _parsed: ParsedGo, body_sha256: String }
impl AuthenticatedGo {
    // PUBLIC metadata access only, never a secret reader/permission constructor.
    pub(crate) fn terms(&self) -> &Terms { &self._parsed.terms }
    pub(crate) fn body_sha256(&self) -> &str { &self.body_sha256 }
}
fn sha(bytes: &[u8]) -> String { format!("{:x}", Sha256::digest(bytes)) }
fn digest(s: &str) -> bool { s.len() == 64 && s.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)) }
fn validate_terms(t: &Terms) -> Result<(), AdmissionError> {
    let s = &t.scope; let l = &t.limits;
    if !t.operation_id.starts_with("original-list-sdk1-funded-") || t.operation_id.len() > 128
        || t.operation_slot.len() != 32 || !t.operation_slot.bytes().all(|c| c.is_ascii_hexdigit())
        || t.purpose != "generate-check-public-capture-only-no-proof"
        || t.source_head != "f11bf08f4e9de1335616ac9000ae1fd16165546f"
        || t.core_sha256 != "6d429d30c1ca4184cfd04731282e58905e9b5212c12fa3503e231686b8ee8974"
        || t.original_fixture_sha256 != "f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
        || t.raw_ir_sha256 != "f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381"
        || !digest(&t.sdk_matrix_sha256) || t.sdk_ir_k != 10 || t.model_k != 10
        || t.model_rows != 545 || t.generic_proof_policy_cap != 8
        || !s.create_new_seed_and_opening || !s.seeded_rng || !s.seed_read || !s.opening_read || !s.sdk_private_check
        || !s.key_material_read || !s.public_binding_capture || !s.one_fee_utxo || !s.registration_bootstrap_exceptions
        || !s.unit_reward_signature_bootstrap || s.proof || s.funded_original_application || s.network
        || l.seconds == 0 || l.seconds > 300 || l.sampled_rss_bytes > 1536 * 1024 * 1024
        || l.sampled_rss_bytes == 0 || l.max_os_rng_calls != 2 || l.seed_draw_bytes != 32
        || l.opening_draw_bytes != 64 || l.stdout_bytes != 65536 || l.stderr_bytes != 65536 || l.cpus != 2 {
        return Err(AdmissionError::Scope);
    }
    t.store.validate().map_err(|_| AdmissionError::Scope)?;
    // Generation roles do not exist yet: final inode/time facts are unknown.
    // Future post-generation admission must bind observed held-FD metadata;
    // these planned names/caps are never a claim that files already exist.
    for (r, name) in [(&t.seed,"original-list-worker-seed-v1.seed32"),
                      (&t.opening,"original-list-worker-opening-v1.fr32")] {
        if r.basename != name || r.bytes != 32 || r.uid != 1000 || r.mode != 0o600
            || r.nlink != 1 || !r.initially_absent { return Err(AdmissionError::Scope); }
    }
    t.materials.directory.validate().map_err(|_| AdmissionError::Scope)?;
    if t.store.path == t.materials.directory.path
        || !digest(&t.materials.verifier_sha256) || !digest(&t.materials.binary_ir_sha256)
        || !digest(&t.materials.fresh_keygen_evidence_sha256)
        || !digest(&t.materials.prover_sha256) || t.materials.raw_ir_sha256 != t.raw_ir_sha256 {
        return Err(AdmissionError::Scope);
    }
    for (f, cap) in [(&t.materials.verifier, 1024 * 1024), (&t.materials.binary_ir, 4 * 1024 * 1024),
                      (&t.materials.prover,64 * 1024 * 1024), (&t.materials.raw_ir,15460)] {
        if f.basename.is_empty() || f.basename.len()>255 || f.basename.contains('/') || f.basename.contains('\0')
            || f.basename == "." || f.basename == ".."
            || !(0..1_000_000_000).contains(&f.mtime_nsec) || !(0..1_000_000_000).contains(&f.ctime_nsec)
            || f.uid != 1000 || f.mode != 0o400 || f.nlink != 1 || f.ino == 0 || f.bytes == 0 || f.bytes > cap {
            return Err(AdmissionError::Scope);
        }
    }
    t.targets.journal.validate().map_err(|_| AdmissionError::Scope)?;
    t.targets.output.validate().map_err(|_| AdmissionError::Scope)?;
    if !t.targets.journal_permanent || t.targets.result_basename != "original-list-sdk1-public-capture.json"
        || t.targets.result_max_bytes != 65536 || t.materials.raw_ir.bytes != 15460 {
        return Err(AdmissionError::Scope);
    }
    let dirs=[&t.store.path,&t.materials.directory.path,&t.targets.journal.path,&t.targets.output.path];
    for (i,a) in dirs.iter().enumerate() { for b in dirs.iter().skip(i+1) {
        if Path::new(a).starts_with(b) || Path::new(b).starts_with(a) { return Err(AdmissionError::Scope); }
    }}
    let identities=[(&t.store.dev,&t.store.ino),(&t.materials.directory.dev,&t.materials.directory.ino),
                    (&t.targets.journal.dev,&t.targets.journal.ino),(&t.targets.output.dev,&t.targets.output.ino)];
    for (i,a) in identities.iter().enumerate() { if identities.iter().skip(i+1).any(|b|a==b) { return Err(AdmissionError::Scope); }}
    let names=[&t.materials.verifier.basename,&t.materials.binary_ir.basename,
               &t.materials.prover.basename,&t.materials.raw_ir.basename];
    for (i,a) in names.iter().enumerate() { if names.iter().skip(i+1).any(|b|a==b) { return Err(AdmissionError::Scope); }}
    Ok(())
}
fn parse(raw: &[u8], expected: &[u8]) -> Result<ParsedGo, AdmissionError> {
    if raw.is_empty() || raw.len() > 65536 || expected.len() > 65536 { return Err(AdmissionError::Format); }
    let go: ParsedGo = serde_json::from_slice(raw).map_err(|_| AdmissionError::Format)?;
    let terms: Terms = serde_json::from_slice(expected).map_err(|_| AdmissionError::Format)?;
    validate_terms(&go.terms)?; validate_terms(&terms)?;
    if go.schema != "original-list-sdk1-generative-capture-admission/v1" || go.terms != terms
        || !digest(&go.full_source_manifest_sha256) || !digest(&go.normal_elf_sha256) {
        return Err(AdmissionError::Scope);
    }
    Ok(go)
}
pub(super) fn public_bytes(path: &str, cap: u64, forbidden: &Path) -> Result<Vec<u8>, AdmissionError> {
    let p = Path::new(path);
    if !p.is_absolute() || p.starts_with(forbidden) || p.components().count() > 64
        || path.split('/').any(|x| x == "." || x == "..") {
        return Err(AdmissionError::PublicInput);
    }
    // Fixed PUBLIC source paths only; Go-provided paths are never followed.
    if fs::canonicalize(p).map_err(|_| AdmissionError::PublicInput)? != p { return Err(AdmissionError::PublicInput); }
    let f = File::from(rustix::fs::open(p, rustix::fs::OFlags::RDONLY | rustix::fs::OFlags::NOFOLLOW
        | rustix::fs::OFlags::CLOEXEC, rustix::fs::Mode::empty()).map_err(|_| AdmissionError::PublicInput)?);
    let before = f.metadata().map_err(|_| AdmissionError::PublicInput)?;
    if !before.is_file() || before.nlink() != 1 || before.len() == 0 || before.len() > cap { return Err(AdmissionError::PublicInput); }
    let mut bytes = Vec::new(); (&f).take(cap + 1).read_to_end(&mut bytes).map_err(|_| AdmissionError::PublicInput)?;
    let after = f.metadata().map_err(|_| AdmissionError::PublicInput)?;
    let ident = |m: &fs::Metadata| (m.dev(),m.ino(),m.uid(),m.mode(),m.nlink(),m.len(),m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec());
    let named = fs::symlink_metadata(p).map_err(|_| AdmissionError::PublicInput)?;
    if ident(&before) != ident(&after) || ident(&after) != ident(&named) || bytes.len() as u64 != after.len() {
        return Err(AdmissionError::PublicInput);
    }
    Ok(bytes)
}
// Pure parser is private; only actual spawned-GPG output reaches it in production.
fn accepted_status(success: bool, status: &[u8]) -> bool {
    if !success || status.len() > 65536 { return false; }
    let Ok(s) = std::str::from_utf8(status) else { return false; }; let mut valid = 0;
    for line in s.lines() {
        let fields: Vec<_> = line.split_whitespace().collect();
        if fields.len() < 2 || fields[0] != "[GNUPG:]" { return false; }
        match fields[1] {
            "VALIDSIG" => { if (fields.len() != 11 && fields.len() != 12) || fields[2] != config::ROOT_PRIMARY
                || (fields.len() == 12 && fields[11] != config::ROOT_PRIMARY) { return false; } valid += 1; },
            "NEWSIG"|"KEY_CONSIDERED"|"SIG_ID"|"GOODSIG"|"TRUST_UNDEFINED"|"TRUST_FULLY"|"TRUST_ULTIMATE" => {},
            _ => return false,
        }
    }
    valid == 1
}
// Shared cryptographic PUBLIC transport only; does not parse scope or mint
// either generative or reconstruction authority. Each caller validates its own
// distinct schema/source-owned expected Terms before invoking actual GPG.
pub(super) fn verify_signed_public_body(pins: &config::Active, raw: &[u8], forbidden: &Path)
    -> Result<(), AdmissionError>
{
    let signature = public_bytes(pins.signature.path, pins.signature.cap.min(65536), forbidden)?;
    let binary = public_bytes(pins.gpg.path, pins.gpg.cap.min(128*1024*1024), forbidden)?;
    let keyring = public_bytes(pins.keyring.path, pins.keyring.cap.min(1024*1024), forbidden)?;
    if sha(&binary) != pins.gpg.sha256 || sha(&keyring) != pins.keyring.sha256 { return Err(AdmissionError::Signature); }
    let home = Path::new(pins.home.path);
    if !home.is_absolute() || home.starts_with(forbidden)
        || fs::canonicalize(home).map_err(|_| AdmissionError::Signature)? != home { return Err(AdmissionError::Signature); }
    let hm = fs::symlink_metadata(home).map_err(|_| AdmissionError::Signature)?;
    if !hm.is_dir() || hm.dev() != pins.home.dev || hm.ino() != pins.home.ino
        || hm.uid() != pins.home.uid || hm.mode() & 0o7777 != pins.home.mode { return Err(AdmissionError::Signature); }
    // Root MUST supervise exact tool topology, time/RSS/capture caps and process
    // groups. This reused transport is not an OS sandbox or internal hard timer.
    let mut child = Command::new(pins.gpg.path).env_clear().env("LC_ALL","C")
        .args(["--no-options","--batch","--no-tty","--homedir",pins.home.path,
            "--no-default-keyring","--keyring",pins.keyring.path,"--lock-never",
            "--no-auto-check-trustdb","--no-auto-key-retrieve","--auto-key-locate","clear",
            "--status-fd=1","--verify",pins.signature.path,"-"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| AdmissionError::Signature)?;
    if child.stdin.take().ok_or(AdmissionError::Signature)?.write_all(&raw).is_err() {
        let _ = child.kill(); let _ = child.wait(); return Err(AdmissionError::Signature);
    }
    let output = child.wait_with_output().map_err(|_| AdmissionError::Signature)?;
    if output.stderr.len() > 65536 || !accepted_status(output.status.success(), &output.stdout)
        || public_bytes(pins.signature.path,pins.signature.cap.min(65536),forbidden)? != signature
        || sha(&public_bytes(pins.gpg.path,pins.gpg.cap.min(128*1024*1024),forbidden)?) != pins.gpg.sha256
        || sha(&public_bytes(pins.keyring.path,pins.keyring.cap.min(1024*1024),forbidden)?) != pins.keyring.sha256 {
        return Err(AdmissionError::Signature);
    }
    Ok(())
}
const LEGACY_EXECUTING_IMAGE_BYTES: u64 = 128 * 1024 * 1024;
const PROOF_EXECUTING_IMAGE_BYTES: u64 = 160 * 1024 * 1024;

// Private size-bound implementation. No caller path, environment override or
// unbounded limit is accepted by either fixed operational wrapper below.
fn verify_executing_image_bounded(expected: &str, cap: u64) -> Result<(), AdmissionError> {
    if cap == 0 || cap > PROOF_EXECUTING_IMAGE_BYTES {
        return Err(AdmissionError::Image); // refuse invalid budgets BEFORE image IO
    }
    let read_cap = cap.checked_add(1).ok_or(AdmissionError::Image)?;
    let mut image = Vec::new(); File::open("/proc/self/exe").map_err(|_| AdmissionError::Image)?
        .take(read_cap).read_to_end(&mut image).map_err(|_| AdmissionError::Image)?;
    if image.len() as u64 > cap || sha(&image) != expected { return Err(AdmissionError::Image); }
    Ok(())
}
// GEN/READ retain their exact prior 128MiB policy and whole-image SHA check.
pub(super) fn verify_executing_image(expected: &str) -> Result<(), AdmissionError> {
    verify_executing_image_bounded(expected, LEGACY_EXECUTING_IMAGE_BYTES)
}
// Only the separately authenticated original-proof entry uses this limit.
// This is an image-input cap, NOT an SDK actor/RSS/proof budget increase.
pub(super) fn verify_proof_executing_image(expected: &str) -> Result<(), AdmissionError> {
    verify_executing_image_bounded(expected, PROOF_EXECUTING_IMAGE_BYTES)
}

pub(crate) fn authenticate_fixed(pins: config::Active) -> Result<AuthenticatedGo, AdmissionError> {
    let expected: Terms = serde_json::from_slice(pins.terms).map_err(|_| AdmissionError::Format)?;
    validate_terms(&expected)?; let forbidden = Path::new(&expected.store.path);
    let raw = public_bytes(pins.body.path, pins.body.cap.min(65536), forbidden)?;
    let go = parse(&raw, pins.terms)?;
    verify_signed_public_body(&pins, &raw, forbidden)?;
    // No embedded own-ELF/full-source digest: that would introduce a fixed point.
    // Root signature binds both; actual executing public ELF is measured here.
    verify_executing_image(&go.normal_elf_sha256)?;
    // Root's independent full-source-to-ELF qualification is still mandatory;
    // a signed source manifest digest is provenance, not local source readback.
    Ok(AuthenticatedGo { _parsed: go, body_sha256: sha(&raw) })
}
#[cfg(test)] mod tests {
    use super::*;
    #[test] fn exact_primary_status_parser_is_not_authentication() {
        let valid = format!("[GNUPG:] VALIDSIG {} 2026-12-08 1796688000 0 4 0 1 10 00 {}\n",config::ROOT_PRIMARY,config::ROOT_PRIMARY);
        assert!(accepted_status(true,valid.as_bytes())); assert!(!accepted_status(false,valid.as_bytes()));
        assert!(!accepted_status(true,b"verified:true")); assert!(!accepted_status(true,format!("{valid}{valid}").as_bytes()));
        assert!(!accepted_status(true,valid.replace(config::ROOT_PRIMARY,"0000000000000000000000000000000000000000").as_bytes()));
    }
    // Synthetic PUBLIC metadata only: no files, seed, opening, context or PI.
    fn synthetic_terms() -> serde_json::Value {
        let dir = |path| { let ino=match path {
            "/SOURCE_ONLY_NEVER_CREATE/store"=>1, "/SOURCE_ONLY_NEVER_CREATE/materials"=>3,
            "/SOURCE_ONLY_NEVER_CREATE/permanent-journal"=>4, _=>5 };
            serde_json::json!({"path":path,"dev":29,"ino":ino,"uid":1000,"mode":448,
            "nlink":1,"bytes":0,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0}) };
        let file = |name| serde_json::json!({"basename":name,"dev":29,"ino":2,"uid":1000,
            "mode":256,"nlink":1,"bytes":100,"mtime":1,"mtime_nsec":0,"ctime":1,"ctime_nsec":0});
        let planned = |name| serde_json::json!({"basename":name,"bytes":32,"uid":1000,
            "mode":384,"nlink":1,"initially_absent":true});
        let raw_file={ let mut f=file("test.zkir"); f["bytes"]=serde_json::json!(15460); f };
        serde_json::json!({"operation_id":"original-list-sdk1-funded-SOURCE-ONLY-UNCREATED",
            "operation_slot":"00000000000000000000000000000001",
            "purpose":"generate-check-public-capture-only-no-proof",
            "source_head":"f11bf08f4e9de1335616ac9000ae1fd16165546f",
            "core_sha256":"6d429d30c1ca4184cfd04731282e58905e9b5212c12fa3503e231686b8ee8974",
            "original_fixture_sha256":"f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf",
            "raw_ir_sha256":"f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381",
            "sdk_matrix_sha256":"1".repeat(64),"sdk_ir_k":10,"model_k":10,"model_rows":545,
            "generic_proof_policy_cap":8,"store":dir("/SOURCE_ONLY_NEVER_CREATE/store"),
            "seed":planned("original-list-worker-seed-v1.seed32"),
            "opening":planned("original-list-worker-opening-v1.fr32"),
            "materials":{"directory":dir("/SOURCE_ONLY_NEVER_CREATE/materials"),
                "verifier":file("test.verifier"),"binary_ir":file("test.bzkir"),
                "prover":file("test.prover"),"raw_ir":raw_file,
                "verifier_sha256":"2".repeat(64),"binary_ir_sha256":"3".repeat(64),
                "prover_sha256":"7".repeat(64),
                "raw_ir_sha256":"f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381",
                "fresh_keygen_evidence_sha256":"4".repeat(64)},
            "scope":{"create_new_seed_and_opening":true,"seeded_rng":true,"seed_read":true,"opening_read":true,
                "key_material_read":true,"sdk_private_check":true,"public_binding_capture":true,"one_fee_utxo":true,
                "registration_bootstrap_exceptions":true,"unit_reward_signature_bootstrap":true,
                "proof":false,"funded_original_application":false,"network":false},
            "limits":{"seconds":300,"sampled_rss_bytes":1610612736,
                "stdout_bytes":65536,"stderr_bytes":65536,"cpus":2,
                "max_os_rng_calls":2,"seed_draw_bytes":32,"opening_draw_bytes":64},
            "targets":{"journal":dir("/SOURCE_ONLY_NEVER_CREATE/permanent-journal"),
                "output":dir("/SOURCE_ONLY_NEVER_CREATE/public-output"),"journal_permanent":true,
                "result_basename":"original-list-sdk1-public-capture.json","result_max_bytes":65536}})
    }
    fn unsigned(terms: &serde_json::Value) -> Vec<u8> {
        serde_json::to_vec(&serde_json::json!({"schema":"original-list-sdk1-generative-capture-admission/v1",
            "terms":terms,"full_source_manifest_sha256":"5".repeat(64),
            "normal_elf_sha256":"6".repeat(64)})).unwrap()
    }
    #[test] fn parsing_public_terms_never_mints_authenticated_go() {
        let t=synthetic_terms(); assert!(parse(&unsigned(&t),&serde_json::to_vec(&t).unwrap()).is_ok());
        // ParsedGo is not AuthenticatedGo; no public success/permission factory.
    }
    #[test] fn unknown_nested_fields_and_old_epoch_refuse_without_io() {
        let t=synthetic_terms(); let expected=serde_json::to_vec(&t).unwrap();
        let mut unknown=t.clone(); unknown["seed"]["ino"]=serde_json::json!(42);
        assert!(parse(&unsigned(&unknown),&expected).is_err());
        let mut old=t.clone(); old["source_head"]=serde_json::json!("ca1b289493e23d693892de9e7f8e80dfccb7fd90");
        assert!(parse(&unsigned(&old),&serde_json::to_vec(&old).unwrap()).is_err());
        assert!(serde_json::from_slice::<ParsedGo>(b"{\"schema\":\"x\",\"schema\":\"y\"}").is_err());
    }
    #[test] fn reflected_paths_existing_roles_and_proof_escalation_refuse() {
        let t=synthetic_terms(); let expected=serde_json::to_vec(&t).unwrap();
        let mut changed=t.clone(); changed["store"]["path"]=serde_json::json!("/SOURCE_ONLY_NEVER_CREATE/other");
        assert!(parse(&unsigned(&changed),&expected).is_err());
        for path in ["initially_absent","proof"] {
            let mut changed=t.clone();
            if path=="proof" { changed["scope"][path]=serde_json::json!(true); }
            else { changed["seed"][path]=serde_json::json!(false); }
            assert!(parse(&unsigned(&changed),&serde_json::to_vec(&changed).unwrap()).is_err());
        }
    }
    #[test] fn empty_material_nonpermanent_journal_and_directory_alias_refuse() {
        let t=synthetic_terms();
        for variant in 0..6 {
            let mut changed=t.clone();
            match variant {
                0=>changed["materials"]["prover"]["bytes"]=serde_json::json!(0),
                1=>changed["targets"]["journal_permanent"]=serde_json::json!(false),
                2=>changed["targets"]["output"]["ino"]=changed["store"]["ino"].clone(),
                3=>changed["materials"]["prover"]["basename"]=serde_json::json!("bad\0name"),
                4=>changed["materials"]["prover"]["mtime_nsec"]=serde_json::json!(-1),
                _=>changed["materials"]["verifier"]["ctime_nsec"]=serde_json::json!(1_000_000_000),
            }
            assert!(parse(&unsigned(&changed),&serde_json::to_vec(&changed).unwrap()).is_err());
        }
    }
    #[test] fn noncanonical_digest_and_oversize_public_body_refuse() {
        assert!(!digest(&"A".repeat(64))); assert!(!digest("F22"));
        assert!(parse(&vec![b' ';65537],b"{}").is_err());
    }

    #[test]
    fn invalid_executing_image_budget_refuses_before_image_io() {
        for cap in [0, PROOF_EXECUTING_IMAGE_BYTES + 1, u64::MAX] {
            assert!(matches!(verify_executing_image_bounded("not-consulted", cap),
                Err(AdmissionError::Image)));
        }
    }

    #[test]
    fn ordinary_public_self_image_hash_matches_fixed_profile_limits() {
        // PUBLIC ordinary test ELF only. This is a reader/hash regression,
        // not an AuthenticatedGo/proof permit or a private/SDK operation.
        // Stream its independently expected test digest with bounded memory;
        // never log the body or infer source/signature authority from this hash.
        let mut file = File::open("/proc/self/exe").expect("public test image");
        let mut digest = Sha256::new();
        let mut total = 0u64;
        let mut chunk = [0u8; 8192];
        loop {
            let n = file.read(&mut chunk).expect("public test image read");
            if n == 0 { break; }
            total = total.checked_add(n as u64).expect("public image length");
            assert!(total <= PROOF_EXECUTING_IMAGE_BYTES);
            digest.update(&chunk[..n]);
        }
        let expected = format!("{:x}", digest.finalize());
        assert!(verify_proof_executing_image(&expected).is_ok());
        // Exercise the real prior wrapper too, without padding/forging an ELF.
        let legacy = verify_executing_image(&expected);
        if total > LEGACY_EXECUTING_IMAGE_BYTES {
            assert!(matches!(legacy, Err(AdmissionError::Image)));
        } else {
            assert!(legacy.is_ok());
        }
    }
}
