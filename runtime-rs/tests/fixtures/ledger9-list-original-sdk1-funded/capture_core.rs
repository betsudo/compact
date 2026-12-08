// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Source-owned single original test capture composition; no loader/CLI/Go.
use super::{balance_freeze::balance_and_freeze_original_test,
            binding_capture::CapturedPublicBinding, fee_setup::fund_one_fee_token};
use original_list_generated::ledger_contract as contract;
use midnight_base_crypto::{rng::SplittableRng, time::Timestamp};
use midnight_compact_runtime::{
    context::ConstructorContext, ledger::DefaultDB,
    transaction::{Observation, ObservedContractState},
};
use midnight_ledger::{structure::ContractDeploy, prove::Resolver as LedgerResolver,
                      test_utilities::TestState};
use midnight_onchain_runtime::cost_model::INITIAL_COST_MODEL;
use midnight_onchain_state::state::{ContractMaintenanceAuthority, ContractOperation,
                                   ContractState, EntryPointBuf, IrBuf};
use midnight_serialize::tagged_serialize;
use midnight_storage::{arena::{ArenaHash, Sp}, db::DB, storage::HashMap};
use midnight_transient_crypto::{curve::Fr, proofs::{VerifierKey, Zkir}};
use midnight_zkir::IrSource;
use rand::CryptoRng;
use sha2::{Digest, Sha256};
use std::io::Cursor;

const RAW_SHA256: &str = "f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
type PublicLedgerRoot = ArenaHash<<DefaultDB as DB>::Hasher>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum CaptureCoreError { Raw, Model, Funding, Constructor, PublicIr, Balance, Capture, Ledger }

// Only public capture/ledger/time/model metadata. No state/wallet/transaction/
// private preimage/accessor, Debug/Clone/serde or authenticated-context token.
pub(crate) struct CaptureCorePublic {
    pub(crate) binding: CapturedPublicBinding,
    pub(crate) before_ledger_root: PublicLedgerRoot,
    pub(crate) ledger_time: Timestamp,
    pub(crate) raw_ir_sha256: &'static str,
    pub(crate) sdk_ir_k: u8,
    pub(crate) model_k: u8,
    pub(crate) model_rows_excluding_custom_gates_and_lookups: usize,
    pub(crate) generic_proof_policy_cap: u8,
    pub(crate) local_bootstrap_observation_not_chain_attestation: bool,
    pub(crate) proof_parameters_admitted: bool,
}

/// Root's future exact normal worker supplies the admitted source-owned RNG,
/// communication opening, genuine freshly bound VK, public raw IR and closed
/// official resolver. NEW finite source/ELF/roles/entropy/funding/check/capture
/// admission and NoTracing are external obligations: this API grants none.
/// All errors are fixed nondata enums. There is no RNG constructor or file I/O.
/// Failures may consume private state/randomness; never automatically retry.
pub(crate) async fn capture_original_test_core<R: CryptoRng + SplittableRng>(
    mut rng: R, communication_randomness: Fr, verifier: VerifierKey,
    source_bound_raw_ir: &[u8], resolver: LedgerResolver,
) -> Result<CaptureCorePublic, CaptureCoreError> {
    // Only public raw hashing/model/binary encoding occurs before private state
    // construction. Bind the freshly reproduced f11 source cohort, not oldproof
    // credit merely because the raw/model bytes happen to match an older lane.
    if source_bound_raw_ir.len() != 15460
        || format!("{:x}", Sha256::digest(source_bound_raw_ir)) != RAW_SHA256 {
        return Err(CaptureCoreError::Raw);
    }
    let ir = IrSource::load(Cursor::new(source_bound_raw_ir)).map_err(|_| CaptureCoreError::Raw)?;
    let model = ir.model();
    let (sdk_ir_k, model_k, model_rows) = (ir.k(), model.k(), model.rows());
    if sdk_ir_k != 10 || model_k != 10 || model_rows != 545 {
        return Err(CaptureCoreError::Model);
    }
    // k10 is this fresh public model, NOT the unchanged generic proof-policy
    // cap8 and NOT admission of any proving parameters or keygen/prove budget.
    let mut binary = Vec::new();
    tagged_serialize(&ir, &mut binary).map_err(|_| CaptureCoreError::PublicIr)?;
    if binary.len() > 4 * 1024 * 1024 { return Err(CaptureCoreError::PublicIr); }

    let mut state: TestState<DefaultDB> = TestState::new(&mut rng);
    fund_one_fee_token(&mut state, &mut rng, &resolver).await
        .map_err(|_| CaptureCoreError::Funding)?;
    let initial = contract::initial_state(ConstructorContext::new(()))
        .map_err(|_| CaptureCoreError::Constructor)?;
    let operation = ContractOperation::new(Some(verifier.clone()),
        Some(Sp::new(IrBuf::from(binary))));
    let contract_state = ContractState::new(initial.ledger_state.get_ref().clone(),
        HashMap::new().insert(EntryPointBuf(b"test".to_vec()), operation),
        ContractMaintenanceAuthority::default());
    let deploy = ContractDeploy::new(&mut rng, contract_state);
    let address = deploy.address();
    // Published local SDK fixture bootstrap: install actual public contract
    // state, not a purported on-chain deployment/finality transaction.
    state.ledger.contract = state.ledger.contract.insert(address, deploy.initial_state.clone());
    let before_ledger_root = state.ledger.state_hash();
    let ledger_time = state.time;
    let observed = ObservedContractState::new(address, deploy.initial_state, Observation {
        // Explicit local harness sentinels: no chain block/transaction was
        // observed. They are NOT a fake binding or authenticated chain context.
        transaction_hash: [0; 32], block_hash: [0; 32], block_height: 0,
    });
    let frozen = balance_and_freeze_original_test(&mut state, &observed, (), verifier,
                                                 communication_randomness, rng, &resolver).await
        .map_err(|_| CaptureCoreError::Balance)?;
    if state.ledger.state_hash() != before_ledger_root || state.time != ledger_time
        || frozen.address() != address || frozen.segment() != 1
        || frozen.ledger_time() != ledger_time {
        return Err(CaptureCoreError::Ledger);
    }
    // Only the SDK-forwarded PUBLIC binding can leave the private holder. This
    // calls genuine SDK check/VK resolution, then ALWAYS stops before proving.
    let binding = frozen.capture_binding(source_bound_raw_ir, resolver, &INITIAL_COST_MODEL).await
        .map_err(|_| CaptureCoreError::Capture)?;
    if binding.address() != address || binding.segment() != 1
        || binding.parent_binding() != frozen.parent_binding() {
        return Err(CaptureCoreError::Capture);
    }
    Ok(CaptureCorePublic {
        binding, before_ledger_root, ledger_time, raw_ir_sha256: RAW_SHA256,
        sdk_ir_k, model_k, model_rows_excluding_custom_gates_and_lookups: model_rows,
        generic_proof_policy_cap: 8, local_bootstrap_observation_not_chain_attestation: true,
        proof_parameters_admitted: false,
    })
}
