// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Source-owned single original test capture composition; no loader/CLI/Go.
use super::{balance_freeze::{balance_and_freeze_original_test, FrozenOriginalCall, OriginalPublicTranscripts},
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

// Crate-internal retained candidate; never reexport this as a transaction or
// state getter. The post-balance SDK state owns the wallet/private continuation.
// No Debug/Clone/serde/private accessors. The selected-intent proof seam below
// exists, but only the new separately authenticated proof worker can mint
// and immediately consume its permit. GEN/READ grants cannot reach it.
pub(crate) struct OpaqueOriginalCandidate {
    frozen: FrozenOriginalCall,
    _post_balance_state: TestState<DefaultDB>,
    before_ledger_root: PublicLedgerRoot,
    ledger_time: Timestamp,
    sdk_ir_k: u8,
    model_k: u8,
    model_rows: usize,
    snapshot_attempted: bool,
}

// COMPLETE ORIGINAL-public encoding/transcripts/actual skips/auxiliary Dust,
// with the limited SDK-forwarded binding anchor. NOT a complete normalized
// checked-instance getter, proof statement or wholeTx first-capture equality.
pub(crate) struct OriginalReconstructionPublic {
    pub(crate) binding: CapturedPublicBinding,
    pub(crate) transcripts: OriginalPublicTranscripts,
    pub(crate) before_ledger_root: PublicLedgerRoot,
    pub(crate) ledger_time: Timestamp,
    pub(crate) raw_ir_sha256: &'static str,
    pub(crate) sdk_ir_k: u8,
    pub(crate) model_k: u8,
    pub(crate) model_rows_excluding_custom_gates_and_lookups: usize,
    pub(crate) sdk_normalized_checked_instance_obtained: bool,
    pub(crate) proof_parameters_admitted: bool,
}
// Future complete funded-transaction continuation stays entirely private.
// Only a typed PUBLIC commitment-marker writer is exposed. No private
// proof/state/intent getter, Clone/Debug/serde or private serialization exists.
pub(crate) struct OpaqueOriginalIntentProvedCandidate {
    _selected: super::balance_freeze::OpaqueSelectedOriginalProof,
    _post_balance_state: TestState<DefaultDB>,
    _before_ledger_root: PublicLedgerRoot,
    _ledger_time: Timestamp,
}
impl OpaqueOriginalIntentProvedCandidate {
    pub(crate) fn write_public_commitment_marker(&self,out:&mut impl std::io::Write)
        -> std::io::Result<()> { self._selected.write_public_commitment_marker(out) }
}
pub(crate) struct OriginalIntentProofPublic {
    pub(crate) normalized: super::original_intent_proof::NormalizedOriginalProofPublic,
    pub(crate) before_ledger_root: PublicLedgerRoot,
    pub(crate) ledger_time: Timestamp,
    pub(crate) raw_ir_sha256: &'static str,
    pub(crate) sdk_ir_k: u8,
    pub(crate) model_k: u8,
    pub(crate) model_rows_excluding_custom_gates_and_lookups: usize,
    pub(crate) generic_proof_policy_cap: u8,
}

// A full PUBLIC match observation attached to its exact private candidate.
// This is NOT authenticated authority and has no proof/private-handle accessor.
pub(crate) struct OpaqueObservedOriginalMatch {
    _candidate: OpaqueOriginalCandidate,
    _reference_sha256: &'static str,
}

impl OpaqueObservedOriginalMatch {
    // Consumes the exact successfully observed candidate; no private getter.
    // Only the new authenticated worker's bound-role operation mints a permit,
    // and that operation immediately consumes it here, never returns it freely.
    pub(super) async fn consume_original_proof<R:CryptoRng+SplittableRng>(
        self,permit:super::original_intent_proof::OriginalIntentProofPermit,fresh_proof_rng:R,
    )->Result<(OpaqueOriginalIntentProvedCandidate,OriginalIntentProofPublic),super::original_intent_proof::OriginalProofError>{
        self._candidate.prove_original_intent(permit,fresh_proof_rng).await
    }
}

impl OpaqueOriginalCandidate {
    /// Consuming observation only. Reference parsing/hash equality is NOT auth;
    /// the future proof actor must authenticate its own Go before SDK/private work.
    /// No public supplied snapshot/bool can replace this candidate's own capture.
    pub(crate) async fn observe_canonical_match(
        mut self, reference: &super::canonical_original_snapshot::ParsedCanonicalReference,
        source_bound_raw_ir: &[u8], resolver: LedgerResolver,
    ) -> Result<(OpaqueObservedOriginalMatch, super::canonical_original_snapshot::ComparisonObservation), CaptureCoreError> {
        let actual=self.capture_original_public_snapshot(source_bound_raw_ir,resolver).await?;
        let comparison=reference.compare(&actual).map_err(|_|CaptureCoreError::Capture)?;
        Ok((OpaqueObservedOriginalMatch {
            _candidate:self,
            _reference_sha256:"ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6",
        },comparison))
    }

    /// Consuming proof seam. No free permit constructor exists; current GEN/READ
    /// grants cannot reach it. The separate proof actor must FIRST authenticate
    /// and compare the actual complete original snapshot
    /// and exact protected roles, source/ELF/materials/params/fresh-RNG/budget.
    pub(crate) async fn prove_original_intent<R: CryptoRng + SplittableRng>(
        self, permit: super::original_intent_proof::OriginalIntentProofPermit,
        fresh_proof_rng: R,
    ) -> Result<(OpaqueOriginalIntentProvedCandidate, OriginalIntentProofPublic),
                super::original_intent_proof::OriginalProofError>
    {
        use super::original_intent_proof::OriginalProofError;
        if self._post_balance_state.ledger.state_hash() != self.before_ledger_root
            || self._post_balance_state.time != self.ledger_time
            || self.frozen.ledger_time() != self.ledger_time
            || self.sdk_ir_k != 10 || self.model_k != 10 || self.model_rows != 545 {
            return Err(OriginalProofError::Shape);
        }
        let (selected, normalized) = self.frozen.prove_original_intent(permit, fresh_proof_rng).await?;
        let public = OriginalIntentProofPublic {
            normalized, before_ledger_root: self.before_ledger_root.clone(),
            ledger_time: self.ledger_time, raw_ir_sha256: RAW_SHA256,
            sdk_ir_k: self.sdk_ir_k, model_k: self.model_k,
            model_rows_excluding_custom_gates_and_lookups: self.model_rows,
            generic_proof_policy_cap: 8,
        };
        Ok((OpaqueOriginalIntentProvedCandidate {
            _selected: selected, _post_balance_state: self._post_balance_state,
            _before_ledger_root: self.before_ledger_root, _ledger_time: self.ledger_time,
        }, public))
    }

    /// A later separately admitted actor can collect this public ORIGINAL
    /// snapshot while this object retains private continuation. No actor, loader,
    /// read permit or authority is minted here; this is not wired to the worker.
    pub(crate) async fn capture_original_public_snapshot(
        &mut self, source_bound_raw_ir: &[u8], resolver: LedgerResolver,
    ) -> Result<OriginalReconstructionPublic, CaptureCoreError> {
        // Same exact raw/model source cohort as construction; later Root must
        // bind the whole candidate reconstruction and its protected READ epoch.
        if source_bound_raw_ir.len() != 15460
            || format!("{:x}", Sha256::digest(source_bound_raw_ir)) != RAW_SHA256 {
            return Err(CaptureCoreError::Raw);
        }
        if self.snapshot_attempted { return Err(CaptureCoreError::Capture); }
        self.snapshot_attempted = true; // failure consumes this candidate attempt
        let binding = self.frozen.capture_binding(source_bound_raw_ir, resolver,
                                                 &INITIAL_COST_MODEL).await
            .map_err(|_| CaptureCoreError::Capture)?;
        if binding.address() != self.frozen.address() || binding.segment() != 1
            || binding.parent_binding() != self.frozen.parent_binding()
            || binding.public_field_count() != 468
            || binding.actual_check_skips().len() != 160
            || binding.operation_counts().0 != 160 {
            return Err(CaptureCoreError::Capture);
        }
        let transcripts = self.frozen.original_public_transcripts()
            .map_err(|_| CaptureCoreError::Capture)?;
        Ok(OriginalReconstructionPublic {
            binding, transcripts, before_ledger_root: self.before_ledger_root.clone(),
            ledger_time: self.ledger_time, raw_ir_sha256: RAW_SHA256,
            sdk_ir_k: self.sdk_ir_k, model_k: self.model_k,
            model_rows_excluding_custom_gates_and_lookups: self.model_rows,
            sdk_normalized_checked_instance_obtained: false,
            proof_parameters_admitted: false,
        })
    }
}

/// Root's future exact normal worker supplies the admitted source-owned RNG,
/// communication opening, genuine freshly bound VK, public raw IR and closed
/// official resolver. NEW finite source/ELF/roles/entropy/funding/check/capture
/// admission and NoTracing are external obligations: this API grants none.
/// All errors are fixed nondata enums. There is no RNG constructor or file I/O.
/// Failures may consume private state/randomness; never automatically retry.
pub(crate) async fn build_original_test_candidate<R: CryptoRng + SplittableRng>(
    mut rng: R, communication_randomness: Fr, verifier: VerifierKey,
    source_bound_raw_ir: &[u8], resolver: &LedgerResolver,
) -> Result<OpaqueOriginalCandidate, CaptureCoreError> {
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
    fund_one_fee_token(&mut state, &mut rng, resolver).await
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
                                                 communication_randomness, rng, resolver).await
        .map_err(|_| CaptureCoreError::Balance)?;
    if state.ledger.state_hash() != before_ledger_root || state.time != ledger_time
        || frozen.address() != address || frozen.segment() != 1
        || frozen.ledger_time() != ledger_time {
        return Err(CaptureCoreError::Ledger);
    }
    Ok(OpaqueOriginalCandidate {
        frozen, _post_balance_state: state, before_ledger_root, ledger_time,
        sdk_ir_k, model_k, model_rows, snapshot_attempted: false,
    })
}

/// Legacy capture ABI and output behavior retained. This wrapper still returns
/// only the previous public metadata and drops its private continuation.
pub(crate) async fn capture_original_test_core<R: CryptoRng + SplittableRng>(
    rng: R, communication_randomness: Fr, verifier: VerifierKey,
    source_bound_raw_ir: &[u8], resolver: LedgerResolver,
) -> Result<CaptureCorePublic, CaptureCoreError> {
    let candidate = build_original_test_candidate(rng, communication_randomness, verifier,
                                                 source_bound_raw_ir, &resolver).await?;
    let binding = candidate.frozen.capture_binding(source_bound_raw_ir, resolver,
                                                  &INITIAL_COST_MODEL).await
        .map_err(|_| CaptureCoreError::Capture)?;
    if binding.address() != candidate.frozen.address() || binding.segment() != 1
        || binding.parent_binding() != candidate.frozen.parent_binding() {
        return Err(CaptureCoreError::Capture);
    }
    Ok(CaptureCorePublic {
        binding, before_ledger_root: candidate.before_ledger_root,
        ledger_time: candidate.ledger_time, raw_ir_sha256: RAW_SHA256,
        sdk_ir_k: candidate.sdk_ir_k, model_k: candidate.model_k,
        model_rows_excluding_custom_gates_and_lookups: candidate.model_rows,
        generic_proof_policy_cap: 8, local_bootstrap_observation_not_chain_attestation: true,
        proof_parameters_admitted: false,
    })
}
