// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
#![forbid(unsafe_code)]
//! Source-owned, closed-by-default original List<Names> SDK1 fixture.
//!
//! Root stages this as api.rs with the isolated Cargo.toml.in and exact f11
//! runtime Rust/macros, changing only reviewed dependency headers. Capture and
//! public-keygen entries require separate fixed-source activation and actual
//! signed Root admission bound to the normal ELF before SDK construction,
//! protected/material I/O or entropy. Compilation and closed controls grant
//! none; public admission reads authenticate that execution boundary.
//! public_inputs is official, but its pre-check value is NOT asserted equal to
//! the normalized intermediate call produced inside the SDK proving pipeline.
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_ledger::{
    construct::ContractCallPrototype,
    error::MalformedTransaction,
    structure::{ContractCall, Intent, ProofPreimageMarker, Signature},
};
use midnight_transient_crypto::{
    commitment::{Pedersen, PedersenRandomness},
    curve::Fr,
    proofs::ProofPreimage,
};

type Call = ContractCall<ProofPreimageMarker, DefaultDB>;
type OriginalIntent = Intent<Signature, ProofPreimageMarker, PedersenRandomness, DefaultDB>;

// Function items only: compilation checks the genuine selected SDK signatures.
// No call, dummy proof/preimage, zero binding or fabricated authenticated success.
const _: fn(&Call, Pedersen) -> Result<Vec<Fr>, MalformedTransaction<DefaultDB>> =
    Call::public_inputs;
const _: fn(&OriginalIntent, ContractCallPrototype<DefaultDB>) -> OriginalIntent =
    OriginalIntent::add_call::<ProofPreimage>;

// IMPLEMENTATION BOUNDARY: SDK prove.rs owns post-check skip/noop/cost
// normalization and forwards Some(binding_input) to ProvingProvider::prove.
// The later sealed capture provider must delegate genuine check/resolver,
// capture only this SDK-forwarded PUBLIC value/metadata, and ALWAYS return a
// fixed Err before actual proving. Root's NEW finite generation/check/capture
// authority is required for its private-bearing preimage. This source/API gate
// grants none. Complete authenticated context and separate proof/Dust/funded
// admissions follow actual capture, never bootstrap from the callback itself.

#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/binding_capture.rs"]
mod binding_capture;

#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/sdk_provider.rs"]
mod sdk_provider;
#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/original_call.rs"]
mod original_call;

#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/balance_freeze.rs"]
mod balance_freeze;

#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/fee_setup.rs"]
mod fee_setup;

#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/capture_core.rs"]
mod capture_core;

#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/worker_role_io.rs"]
mod worker_role_io;
#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/worker_config.rs"]
mod worker_config;
#[allow(dead_code)]
#[path = "ledger9-list-original-sdk1-funded/worker_admission.rs"]
mod worker_admission;
#[path = "ledger9-list-original-sdk1-funded/worker_entry.rs"]
mod worker_entry;

/// Closed-by-default fixed worker; errors are public fixed nondata codes only.
pub fn run_closed_original_list_capture_worker() -> Result<(), &'static str> {
    worker_entry::dispatch(std::env::args_os().skip(1).count()).map_err(|e| e.code())
}

#[allow(dead_code)]
#[path="ledger9-list-original-sdk1-funded/original_keygen.rs"]
mod original_keygen;

#[allow(dead_code)]
#[path="ledger9-list-original-sdk1-funded/public_keygen.rs"]
mod public_keygen;
pub use public_keygen::run_public_original_list_keygen;

#[path="ledger9-list-original-sdk1-funded/read_worker_config.rs"]
mod read_worker_config;
#[path="ledger9-list-original-sdk1-funded/read_worker_admission.rs"]
mod read_worker_admission;
pub fn run_closed_original_list_read_reconstruction() -> Result<(), &'static str> {
    read_worker_admission::dispatch(std::env::args_os().skip(1).count())
        .map_err(|e| e.code())
}

// Closed proof seam only: its private permit has no constructor or entry route.
#[path="ledger9-list-original-sdk1-funded/original_intent_proof.rs"]
mod original_intent_proof;

#[path="ledger9-list-original-sdk1-funded/canonical_original_snapshot.rs"]
mod canonical_original_snapshot;

#[allow(dead_code)]
#[path="ledger9-list-original-sdk1-funded/checked_original_params.rs"]
mod checked_original_params;

#[path="ledger9-list-original-sdk1-funded/proof_worker_config.rs"]
mod proof_worker_config;
#[path="ledger9-list-original-sdk1-funded/proof_worker_admission.rs"]
mod proof_worker_admission;
pub fn run_closed_original_list_original_proof_worker()->Result<(),&'static str>{
    proof_worker_admission::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

#[path="ledger9-list-original-sdk1-funded/public_verify_config.rs"]
mod public_verify_config;
#[path="ledger9-list-original-sdk1-funded/public_verify_admission.rs"]
mod public_verify_admission;
pub fn run_closed_original_list_public_verifier()->Result<(),&'static str>{
    public_verify_admission::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

// Public SOURCE only. No material/provider/private context or proving authority.
#[path="ledger9-list-original-sdk1-funded/dust_public_degree.rs"]
mod dust_public_degree;
pub fn run_original_list_public_dust_degree()->Result<(),&'static str>{
    dust_public_degree::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

// PUBLIC synthetic test lane only; never linked by a normal worker.
#[cfg(test)]
#[path="ledger9-list-original-sdk1-funded/signed_bootstrap_parity.rs"]
mod signed_bootstrap_parity;

// Checked codec helper; only the separately admitted parameter actor invokes it.
#[allow(dead_code)]
#[path="ledger9-list-original-sdk1-funded/dust_checked_legacy_params.rs"]
mod dust_checked_legacy_params;

#[path="ledger9-list-original-sdk1-funded/dust_native_degree_config.rs"]
mod dust_native_degree_config;
#[path="ledger9-list-original-sdk1-funded/dust_native_degree.rs"]
mod dust_native_degree;
/// Root-only material inspection, closed until separate signed source activation.
pub fn run_closed_dust_native_degree()->Result<(),&'static str>{
    dust_native_degree::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

#[path="ledger9-list-original-sdk1-funded/dust_material_stage_config.rs"]
mod dust_material_stage_config;
#[path="ledger9-list-original-sdk1-funded/dust_material_stage.rs"]
mod dust_material_stage;
/// Closed fixed-URL native acquisition; no decoder/private/proof permission.
pub fn run_closed_dust_material_staging()->Result<(),&'static str>{
    dust_material_stage::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

#[path="ledger9-list-original-sdk1-funded/dust_legacy_params_config.rs"]
mod dust_legacy_params_config;
#[path="ledger9-list-original-sdk1-funded/dust_legacy_params.rs"]
mod dust_legacy_params;
/// Closed checked legacy parameter conversion only; no native key or proof route.
pub fn run_closed_dust_legacy_params()->Result<(),&'static str>{
    dust_legacy_params::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

#[path="ledger9-list-original-sdk1-funded/signed_fee_setup.rs"]
mod signed_fee_setup;
#[path="ledger9-list-original-sdk1-funded/genuine_parity_config.rs"]
mod genuine_parity_config;
#[path="ledger9-list-original-sdk1-funded/genuine_parity_admission.rs"]
mod genuine_parity_admission;
/// Closed genuine-signature saved-original parity only. No proof/application.
pub fn run_closed_genuine_saved_parity()->Result<(),&'static str>{
    genuine_parity_admission::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

#[path="ledger9-list-original-sdk1-funded/original_proof_reuse.rs"]
mod original_proof_reuse;
#[path="ledger9-list-original-sdk1-funded/genuine_reuse_config.rs"]
mod genuine_reuse_config;
#[path="ledger9-list-original-sdk1-funded/genuine_reuse_admission.rs"]
mod genuine_reuse_admission;
/// Closed genuine-candidate proof reuse and actual VK verification only.
pub fn run_closed_genuine_proof_reuse()->Result<(),&'static str>{
    genuine_reuse_admission::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}

#[path="ledger9-list-original-sdk1-funded/reuse_binding.rs"]
mod reuse_binding;
#[path="ledger9-list-original-sdk1-funded/funded_config.rs"]
mod funded_config;
#[path="ledger9-list-original-sdk1-funded/funded_admission.rs"]
mod funded_admission;
#[path="ledger9-list-original-sdk1-funded/funded_transition.rs"]
mod funded_transition;
pub fn run_closed_funded_original()->Result<(),&'static str>{
 funded_admission::dispatch(std::env::args_os().skip(1).count()).map_err(|e|e.code())
}
