// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//  	http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Observed recording controls only: carrier keys, no proofs or admission.
#![cfg(feature = "ledger-transaction")]

use midnight_base_crypto::cost_model::RunningCost;
use midnight_base_crypto::time::Timestamp;
use midnight_coin_structure::coin::PublicAddress;
use midnight_compact_runtime as r;
use midnight_ledger_v9::construct::communication_commitment;
use midnight_ledger_v9::structure::LedgerState;
use midnight_onchain_state::state::{ContractOperation, EntryPointBuf};
use midnight_serialize::{Deserializable, Serializable};
use r::context::CircuitContext;
use r::fab::AlignedValue;
use r::ledger::{ContractAddress, ContractState, HashOutput, StateValue, constructor_cell};
use r::recording::{RecordedCircuitResult, RecordingFrame};
use r::transaction::{
    CallProofBinding, ExternalCallDispatch, Observation, ObservedCallError, ObservedContractState,
    PrepareCallError, RecordedCall, VerifierKey, prepare_cross_contract_call,
};
use r::{CompactError, Field};
use rand::{SeedableRng, rngs::StdRng};
use std::cell::Cell;

struct Fixture {
    ledger: LedgerState<r::ledger::DefaultDB>,
    caller: ObservedContractState,
    callee: ObservedContractState,
    caller_key: VerifierKey,
    callee_key: VerifierKey,
}

impl Fixture {
    fn new() -> Self {
        let caller_key = key(1);
        let callee_key = key(2);
        let observed = |byte, key: &VerifierKey, names: &[&str]| {
            let address = ContractAddress(HashOutput([byte; 32]));
            let mut state = ContractState::new(
                StateValue::Array(vec![constructor_cell(0_u64)].into()),
                Default::default(),
                Default::default(),
            );
            for name in names {
                state.operations = state
                    .operations
                    .insert(entry(name), ContractOperation::new(Some(key.clone()), None));
            }
            ObservedContractState::new(
                address,
                state,
                Observation {
                    transaction_hash: [byte; 32],
                    block_hash: [20; 32],
                    block_height: 12,
                },
            )
        };
        let caller = observed(1, &caller_key, &["pay"]);
        let callee = observed(2, &callee_key, &["transfer", "decoy"]);
        let mut ledger = LedgerState::new("observed-outcome-test");
        ledger.contract = ledger
            .contract
            .insert(caller.address(), caller.contract().clone())
            .insert(callee.address(), callee.contract().clone());
        Self {
            ledger,
            caller,
            callee,
            caller_key,
            callee_key,
        }
    }

    fn callee_context(&self) -> CircuitContext<()> {
        let mut context = self.callee.circuit_context(());
        context.query.call_context.caller = Some(PublicAddress::Contract(self.caller.address()));
        context
    }

    fn recorded<Output>(&self, output: Output) -> RecordedCircuitResult<(), Output> {
        let (frame, _) = RecordingFrame::new(self.callee_context())
            .kernel_self()
            .unwrap();
        frame.finish(output)
    }

    fn call<Output>(&self, name: &'static str, output: Output) -> RecordedCall<'_, (), Output> {
        RecordedCall::new(&self.callee, self.recorded(output), name, 10_u64)
    }

    fn observe<Output: Clone + r::HashInputValue + Into<AlignedValue>>(
        &self,
        call: &RecordedCall<'_, (), Output>,
    ) -> Result<(RecordingFrame<u64>, Output), CompactError> {
        RecordingFrame::new(self.caller.circuit_context(7_u64)).try_external_call_metered(
            |_, _, site| {
                call.checked_external_outcome(
                    site,
                    &self.caller,
                    &self.ledger,
                    &self.callee_key,
                    Field::from(101),
                )
                .map_err(Into::into)
            },
        )
    }
}

#[test]
fn dispatch_binding_checks_actual_selector_receiver_and_canonical_input() {
    let fixture = Fixture::new();
    let decoy = fixture.call("decoy", 10_u64);
    let actual_receiver = fixture.callee.address();
    let assert_dispatch = |selector: &str, receiver, input| {
        RecordingFrame::new(fixture.caller.circuit_context(7_u64))
            .try_external_call_metered(|_, _, site| {
                decoy
                    .checked_external_outcome_for_dispatch(
                        site,
                        &fixture.caller,
                        &fixture.ledger,
                        &fixture.callee_key,
                        Field::from(101),
                        ExternalCallDispatch::new(selector, receiver, input),
                    )
                    .map_err(Into::into)
            })
            .map(|(_, output)| output)
    };
    assert_eq!(
        assert_dispatch("decoy", actual_receiver, 10_u64).unwrap(),
        10
    );
    invalid(
        assert_dispatch("transfer", actual_receiver, 10_u64).unwrap_err(),
        "selector differs from staged record",
    );
    invalid(
        assert_dispatch("decoy", fixture.caller.address(), 10_u64).unwrap_err(),
        "receiver differs from staged record",
    );
    invalid(
        assert_dispatch("decoy", actual_receiver, 11_u64).unwrap_err(),
        "input differs from staged record",
    );
}

fn key(byte: u8) -> VerifierKey {
    let mut encoded = Vec::new();
    Serializable::serialize(&vec![byte], &mut encoded).unwrap();
    VerifierKey::deserialize(&mut encoded.as_slice(), 0).unwrap()
}
fn entry(name: &str) -> EntryPointBuf {
    EntryPointBuf(name.as_bytes().to_vec())
}
fn invalid(error: CompactError, text: &str) {
    assert!(matches!(error, CompactError::InvalidLedgerCell(message) if message.contains(text)));
}

#[test]
fn exact_tuple_keeps_private_state_and_staged_record_for_joint_preparation() {
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    let calls = Cell::new(0);
    // The staged call is immutably borrowed by the FnOnce move closure. Its
    // borrow ends on return, so the same call can be consumed by preparation.
    let staged = &callee;
    let fixture_ref = &fixture;
    let calls_ref = &calls;
    let (frame, output) = RecordingFrame::new(fixture.caller.circuit_context(7_u64))
        .try_external_call_metered(move |context, _, site| {
            calls_ref.set(calls_ref.get() + 1);
            assert_eq!(context.private_state, 7);
            staged
                .checked_external_outcome(
                    site,
                    &fixture_ref.caller,
                    &fixture_ref.ledger,
                    &fixture_ref.callee_key,
                    Field::from(101),
                )
                .map_err(Into::into)
        })
        .unwrap();
    assert_eq!(output, 990);
    assert_eq!(calls.get(), 1);
    let recorded = frame.finish(output);
    assert_eq!(recorded.execution.context.private_state, 7);
    assert_eq!(
        recorded.execution.private_transcript_outputs,
        vec![r::exact_private_output((990_u64, Field::from(101)))]
    );
    let claim = recorded
        .execution
        .context
        .query
        .effects
        .claimed_contract_calls
        .iter()
        .next()
        .unwrap()
        .into_inner();
    assert_eq!(
        claim,
        (
            0,
            fixture.callee.address(),
            entry("transfer").ep_hash(),
            communication_commitment(10_u64.into(), 990_u64.into(), Field::from(101))
        )
    );
    let caller = RecordedCall::new(&fixture.caller, recorded, "pay", 10_u64);
    let result = prepare_cross_contract_call(
        &fixture.ledger,
        caller,
        CallProofBinding {
            verifier: &fixture.caller_key,
            key_location: "caller/pay".into(),
            communication_commitment_rand: Field::from(102),
        },
        callee,
        CallProofBinding {
            verifier: &fixture.callee_key,
            key_location: "callee/transfer".into(),
            communication_commitment_rand: Field::from(101),
        },
        Timestamp::from_secs(100),
        &mut StdRng::seed_from_u64(1),
    );
    assert!(result.is_ok());
}

#[test]
fn exact_opaque_tuple_is_not_normalized_to_pass_final_transport() {
    let fixture = Fixture::new();
    let output = (r::OpaqueBytes(vec![1, 0]), 4_u64);
    let callee = fixture.call("transfer", output.clone());
    let (frame, value) = fixture.observe(&callee).unwrap();
    assert_eq!(value, output);
    let recorded = frame.finish(value);
    assert_eq!(
        recorded.execution.private_transcript_outputs,
        vec![r::exact_private_output((output, Field::from(101)))]
    );
    assert_eq!(
        recorded.execution.private_transcript_outputs[0].value.0[0].0,
        vec![1, 0]
    );
    let result = RecordedCall::new(&fixture.caller, recorded, "pay", 10_u64)
        .prepare(fixture.caller_key.clone(), Field::from(102));
    assert!(matches!(
        result,
        Err(ObservedCallError::Prepare(
            PrepareCallError::NonCanonicalPrivateOutput { .. }
        ))
    ));
}

#[test]
fn metered_reads_are_charged_once_with_unchanged_private_state() {
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    let calls = Cell::new(0);
    let context = fixture.caller.circuit_context(7_u64);
    {
        let meter = r::context::WitnessReadMeter::new(&context);
        assert_eq!(meter.read_cell::<u64>(&[0]).unwrap(), 0);
    }
    // Compare the otherwise identical recording with and without one witness read.
    let (unmetered, _) = fixture.observe(&callee).unwrap();
    let (metered, _) = RecordingFrame::new(context)
        .try_external_call_metered(|_, meter, site| {
            calls.set(calls.get() + 1);
            assert_eq!(meter.read_cell::<u64>(&[0])?, 0);
            callee
                .checked_external_outcome(
                    site,
                    &fixture.caller,
                    &fixture.ledger,
                    &fixture.callee_key,
                    Field::from(101),
                )
                .map_err(Into::into)
        })
        .unwrap();
    assert_eq!(calls.get(), 1);
    let unmetered = unmetered.finish(());
    let metered = metered.finish(());
    assert!(metered.execution.gas_cost != unmetered.execution.gas_cost);
    assert_eq!(metered.execution.context.private_state, 7);
}

#[test]
fn preceding_caller_writes_and_nonclone_private_state_are_allowed() {
    struct Private(u64); // Deliberately no Clone implementation.
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    let frame = RecordingFrame::new(fixture.caller.circuit_context(Private(7)))
        .write_cell(0_u8, 4_u64)
        .unwrap();
    let (frame, _) = frame
        .try_external_call_metered(|context, meter, site| {
            assert_eq!(context.private_state.0, 7);
            assert_eq!(meter.read_cell::<u64>(&[0])?, 4);
            callee
                .checked_external_outcome(
                    site,
                    &fixture.caller,
                    &fixture.ledger,
                    &fixture.callee_key,
                    Field::from(101),
                )
                .map_err(Into::into)
        })
        .unwrap();
    assert_eq!(frame.context().private_state.0, 7);
    let (frame, value) = frame.read_cell::<u64>(0_u8).unwrap();
    assert_eq!(value, 4);
    assert_eq!(frame.finish(()).execution.context.private_state.0, 7);
}

#[test]
fn installed_decoy_claims_its_actual_result_state_and_selector() {
    let fixture = Fixture::new();
    let (frame, _) = RecordingFrame::new(fixture.callee_context())
        .write_cell(0_u8, 1000_u64)
        .unwrap()
        .read_cell::<u64>(0_u8)
        .unwrap();
    let decoy = RecordedCall::new(&fixture.callee, frame.finish(10_u64), "decoy", 10_u64);
    let (frame, output) = fixture.observe(&decoy).unwrap();
    assert_eq!(output, 10);
    let claims = &frame.context().query.effects.claimed_contract_calls;
    let claim = claims.iter().next().unwrap().into_inner();
    assert_eq!(
        claim,
        (
            0,
            fixture.callee.address(),
            entry("decoy").ep_hash(),
            communication_commitment(10_u64.into(), 10_u64.into(), Field::from(101))
        )
    );
    assert_ne!(claim.2, entry("transfer").ep_hash());
    let meter = r::context::WitnessReadMeter::new(&decoy.recorded().execution.context);
    assert_eq!(meter.read_cell::<u64>(&[0]).unwrap(), 1000);
}

#[test]
fn provider_error_is_preserved_and_called_once() {
    let fixture = Fixture::new();
    let calls = Cell::new(0);
    let result = RecordingFrame::new(fixture.caller.circuit_context(7_u64))
        .try_external_call_metered::<u64, _>(|_, _, _| {
            calls.set(calls.get() + 1);
            Err(CompactError::AssertionFailed("provider refused".into()))
        });
    assert_eq!(
        result.err(),
        Some(CompactError::AssertionFailed("provider refused".into()))
    );
    assert_eq!(calls.get(), 1);
}

#[test]
fn kernel_failure_after_callback_preserves_original_error() {
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    let calls = Cell::new(0);
    let mut context = fixture.caller.circuit_context(7_u64);
    context.gas_limit = Some(RunningCost::ZERO);
    let result = RecordingFrame::new(context).try_external_call_metered(|_, _, site| {
        calls.set(calls.get() + 1);
        callee
            .checked_external_outcome(
                site,
                &fixture.caller,
                &fixture.ledger,
                &fixture.callee_key,
                Field::from(101),
            )
            .map_err(Into::into)
    });
    assert!(matches!(result, Err(CompactError::LedgerQueryRejected(_))));
    assert_eq!(calls.get(), 1);
    assert_eq!(callee.recorded().execution.result, 990);
}

#[test]
fn missing_or_replaced_callee_and_caller_snapshots_are_rejected() {
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    for missing_caller in [false, true] {
        let mut ledger = LedgerState::new("observed-outcome-test");
        let retained = if missing_caller {
            &fixture.callee
        } else {
            &fixture.caller
        };
        ledger.contract = ledger
            .contract
            .insert(retained.address(), retained.contract().clone());
        let result = RecordingFrame::new(fixture.caller.circuit_context(7_u64))
            .try_external_call_metered(|_, _, site| {
                callee
                    .checked_external_outcome(
                        site,
                        &fixture.caller,
                        &ledger,
                        &fixture.callee_key,
                        Field::from(101),
                    )
                    .map_err(Into::into)
            });
        invalid(
            result.err().unwrap(),
            if missing_caller {
                "caller snapshot"
            } else {
                "callee snapshot"
            },
        );
    }
    let mut ledger = fixture.ledger.clone();
    let mut changed = fixture.callee.contract().clone();
    changed.operations = changed.operations.insert(
        entry("transfer"),
        ContractOperation::new(Some(fixture.caller_key.clone()), None),
    );
    ledger.contract = ledger.contract.insert(fixture.callee.address(), changed);
    let result = RecordingFrame::new(fixture.caller.circuit_context(7_u64))
        .try_external_call_metered(|_, _, site| {
            callee
                .checked_external_outcome(
                    site,
                    &fixture.caller,
                    &ledger,
                    &fixture.callee_key,
                    Field::from(101),
                )
                .map_err(Into::into)
        });
    invalid(result.err().unwrap(), "callee snapshot");
}

#[test]
fn wrong_installed_verifier_or_missing_actual_operation_is_rejected() {
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    let result = RecordingFrame::new(fixture.caller.circuit_context(7_u64))
        .try_external_call_metered(|_, _, site| {
            callee
                .checked_external_outcome(
                    site,
                    &fixture.caller,
                    &fixture.ledger,
                    &fixture.caller_key,
                    Field::from(101),
                )
                .map_err(Into::into)
        });
    invalid(result.err().unwrap(), "verifier differs");
    let missing = fixture.call("missing", 990_u64);
    invalid(
        fixture.observe(&missing).err().unwrap(),
        "no missing operation",
    );
}

#[test]
fn wrong_caller_own_address_and_block_context_are_rejected() {
    let fixture = Fixture::new();
    for kind in 0..3 {
        let mut context = fixture.callee_context();
        match kind {
            0 => context.query.call_context.caller = None,
            1 => context.query.call_context.own_address = fixture.caller.address(),
            _ => context.query.call_context.tblock = Timestamp::from_secs(100),
        }
        let (frame, _) = RecordingFrame::new(context).kernel_self().unwrap();
        let call = RecordedCall::new(&fixture.callee, frame.finish(990_u64), "transfer", 10_u64);
        invalid(
            fixture.observe(&call).err().unwrap(),
            if kind == 2 {
                "different snapshots"
            } else {
                "callee context"
            },
        );
    }
}

#[test]
fn tampered_replay_state_effects_and_final_context_are_rejected() {
    let fixture = Fixture::new();
    for kind in 0..3 {
        let mut recorded = fixture.recorded(990_u64);
        match kind {
            0 => {
                recorded.execution.context.query.state =
                    r::ledger::ChargedState::new(StateValue::Null)
            }
            1 => {
                recorded.execution.context.query.effects.shielded_mints = recorded
                    .execution
                    .context
                    .query
                    .effects
                    .shielded_mints
                    .insert(HashOutput([7; 32]), 1)
            }
            _ => recorded.execution.context.query.call_context.caller = None,
        }
        let call = RecordedCall::new(&fixture.callee, recorded, "transfer", 10_u64);
        let error = fixture.observe(&call).err().unwrap();
        assert!(matches!(error, CompactError::InvalidLedgerCell(_)));
    }
}

#[test]
fn outcome_cannot_be_transplanted_to_a_different_initial_frame() {
    let fixture = Fixture::new();
    let callee = fixture.call("transfer", 990_u64);
    let result = RecordingFrame::new(fixture.caller.circuit_context(7_u64))
        .try_external_call_metered::<u64, _>(|_, _, site| {
            let outcome = callee.checked_external_outcome(
                site,
                &fixture.caller,
                &fixture.ledger,
                &fixture.callee_key,
                Field::from(101),
            )?;
            let other = RecordingFrame::new(fixture.callee.circuit_context(7_u64))
                .try_external_call_metered(|_, _, _| Ok(outcome));
            invalid(other.err().unwrap(), "caller context");
            Err(CompactError::AssertionFailed("outer stopped".into()))
        });
    assert_eq!(
        result.err(),
        Some(CompactError::AssertionFailed("outer stopped".into()))
    );
}

#[test]
fn neutral_outcome_does_not_apply_leaf_effect_admission_policy() {
    let fixture = Fixture::new();
    let frame = RecordingFrame::new(fixture.callee_context())
        .kernel_mint_shielded(HashOutput([9; 32]), 1)
        .unwrap();
    let callee = RecordedCall::new(&fixture.callee, frame.finish(990_u64), "transfer", 10_u64);
    let (frame, output) = fixture.observe(&callee).unwrap();
    assert_eq!(output, 990);
    assert!(
        !callee
            .recorded()
            .execution
            .context
            .query
            .effects
            .shielded_mints
            .is_empty()
    );
    assert_eq!(frame.context().private_state, 7);
}

#[test]
fn reset_then_read_compares_replayed_semantics_not_gc_history() {
    let mut fixture = Fixture::new();
    let empty_map = r::ledger::constructor_map();
    let StateValue::Map(map) = &empty_map else {
        unreachable!("Map constructor")
    };
    let mut map = map.clone();
    // Distinct values exceed storage's inline-object limit. Reset leaves a
    // bounded GC backlog under the original cost model, followed by a read.
    for byte in 1_u8..=64 {
        let value = r::FixedBytes::new([byte; 2048]);
        map = map.insert(u64::from(byte).into(), constructor_cell(value));
    }
    let mut contract = fixture.callee.contract().clone();
    contract.data =
        r::ledger::ChargedState::new(StateValue::Array(vec![StateValue::Map(map)].into()));
    fixture.callee = ObservedContractState::new(
        fixture.callee.address(),
        contract,
        fixture.callee.observation(),
    );
    fixture.ledger.contract = fixture
        .ledger
        .contract
        .insert(fixture.callee.address(), fixture.callee.contract().clone());
    let (frame, _) = RecordingFrame::new(fixture.callee_context())
        .reset_map(0_u8)
        .unwrap()
        .kernel_self()
        .unwrap();
    let recorded = frame.finish(990_u64);
    assert_eq!(
        recorded.public.initial().state.get_ref(),
        fixture.callee.contract().data.get_ref()
    );
    let replay = recorded
        .public
        .initial()
        .query(
            recorded.public.verify_ops(),
            None,
            &recorded.execution.context.cost_model,
        )
        .unwrap();
    let native = &recorded.execution.context.query;
    assert_eq!(replay.context.state.get_ref(), native.state.get_ref());
    assert_eq!(replay.context.effects, native.effects);
    assert_eq!(replay.context.address, native.address);
    macro_rules! context_equal {
        ($($field:ident),*) => { $(
            assert_eq!(replay.context.call_context.$field, native.call_context.$field);
        )* };
    }
    context_equal!(
        own_address,
        tblock,
        tblock_err,
        parent_block_hash,
        caller,
        balance,
        com_indices,
        last_block_time
    );
    assert!(
        replay.context.state != native.state,
        "fixture must expose query-local charged-key bookkeeping differences"
    );
    let call = RecordedCall::new(&fixture.callee, recorded, "transfer", 10_u64);
    let outcome = fixture.observe(&call);
    assert!(
        outcome.is_ok(),
        "semantically replayable outcome refused: {:?}",
        outcome.err()
    );
}
