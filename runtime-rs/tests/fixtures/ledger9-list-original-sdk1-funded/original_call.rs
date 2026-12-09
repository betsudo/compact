// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Exactly the generated original List<Names>.test recorded-call route.
use original_list_generated::ledger_contract as contract;
use midnight_compact_runtime::transaction::{ObservedContractState, RecordedCall};
use midnight_ledger::construct::ContractCallPrototype;
use midnight_transient_crypto::{curve::Fr, proofs::VerifierKey};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum OriginalCallError { OriginalAssertionOrExecution, ObservedPreparation }

/// Executes the whole original generated body: all twelve source assertions,
/// including the original numeric-message mismatch, remain in that generated
/// code. No hand-written operation list or synthetic success substitutes for it.
/// The original resets its list, so no final-state inequality is required.
fn record_original_test<'a, Private>(
    observed: &'a ObservedContractState,
    private_state: Private,
) -> Result<RecordedCall<'a, Private, ()>, OriginalCallError> {
    contract::Contract::default().recording().test_call(observed, private_state)
        .map_err(|_| OriginalCallError::OriginalAssertionOrExecution)
}

/// Root's later source-owned worker supplies the observed installed operation,
/// fresh admitted VK and private commitment randomness. Official prepare checks
/// observed address/before-state and installed verifier and preserves the IR.
/// The private-bearing prototype stays crate-internal; never serialize/Debug it.
/// No commitment/binding hash algorithm, proof, RNG, loader or grant is added.
pub(crate) fn prepare_original_test<Private>(
    observed: &ObservedContractState,
    private_state: Private,
    verifier: VerifierKey,
    communication_randomness: Fr,
) -> Result<ContractCallPrototype<midnight_compact_runtime::ledger::DefaultDB>, OriginalCallError> {
    record_original_test(observed, private_state)?
        .prepare(verifier, communication_randomness)
        .map_err(|_| OriginalCallError::ObservedPreparation)
}
