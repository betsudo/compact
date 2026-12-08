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
