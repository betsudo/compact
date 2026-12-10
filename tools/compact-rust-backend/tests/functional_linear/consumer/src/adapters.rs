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
// Copyright (C) 2026 contributors to Minokawa Compact

use super::journal::Case;
use super::*;
use actual_runtime::{
    context::{CircuitContext, CircuitResult, ConstructorContext, ConstructorResult, RunningCost},
    functional::ledger8::{CellBinding, Ledger8Bindings, NativeLedger8, RecordedLedger8},
    ledger::{
        ContractAddress, DefaultDB, HashOutput, StateValue, constructor_cell, contract_state,
    },
    recording::RecordedCircuitResult,
};
use midnight_onchain_vm::ops::Op;
use runtime::functional::{Cell, SlotId};
use std::{cell::Cell as Count, rc::Rc};

const DECLARATIONS: [CellBinding; 1] = [CellBinding::new(SlotId::new(0), &[0])];
fn bindings(case: Case) -> Ledger8Bindings<'static> {
    // Real public binding validation; absent read binding is a real adapter refusal.
    Ledger8Bindings::new(if case == Case::ReadRefusal {
        &[]
    } else {
        &DECLARATIONS
    })
    .unwrap()
}
struct Private {
    marker: u64,
    drops: Rc<Count<usize>>,
}
impl Drop for Private {
    fn drop(&mut self) {
        assert_eq!(self.marker, 73);
        assert_eq!(
            self.drops.get(),
            0,
            "private ownership dropped more than once"
        );
        self.drops.set(1);
        event("drop");
    }
}
fn context(initial: u128, drops: Rc<Count<usize>>) -> CircuitContext<Private> {
    let mut constructor = ConstructorContext::new(Private { marker: 73, drops });
    constructor.zswap_state.first_free = 17;
    let mut context = ConstructorResult::new(
        constructor,
        contract_state(vec![constructor_cell::<U8, DefaultDB>(
            U8::new(initial).unwrap(),
        )]),
    )
    .into_circuit_context(ContractAddress(HashOutput([17; 32])))
    .with_coin_public_key_bytes([37; 32]);
    context.set_zswap_output_start(9).unwrap();
    context
}
fn prepared(case: Case, drops: Rc<Count<usize>>) -> CircuitContext<Private> {
    let mut context = context(case.initial(), drops);
    if case == Case::WriteRefusal {
        // Select the real SDK's exact read budget, not an injected write error.
        // The successful read consumes no write budget, so a changing write must
        // fail its per-query gas guard. The test asserts the actual error below.
        let (read, _): (_, U8) = actual_runtime::ledger::query_cell_at_path(
            &context.query,
            &[0],
            None,
            &context.cost_model,
        )
        .unwrap();
        context.gas_limit = Some(read.gas_cost);
    }
    context
}
// Observation-only forwarding wrapper; actual adapters perform every storage
// operation and finish. Their actual returned result owns the private Drop token.
struct Observed<E>(E);
impl<E: Executor> Executor for Observed<E> {
    type Outcome<T> = E::Outcome<T>;
    fn finish<T>(self, value: T) -> Self::Outcome<T> {
        event("finish");
        self.0.finish(value)
    }
}
impl<E: CellRead<U8>> CellRead<U8> for Observed<E> {
    fn read(self, cell: Cell<U8>) -> Result<(Self, U8), CompactError> {
        assert_eq!(cell.id().index(), 0);
        event("read");
        self.0.read(cell).map(|(next, value)| (Self(next), value))
    }
}
impl<E: CellWrite<U8>> CellWrite<U8> for Observed<E> {
    fn write(self, cell: Cell<U8>, value: U8) -> Result<Self, CompactError> {
        assert_eq!(cell.id().index(), 0);
        event(format!("write:{}", value.value()));
        self.0.write(cell, value).map(Self)
    }
}
fn state_bytes(state: &StateValue<DefaultDB>) -> Vec<u8> {
    let mut bytes = Vec::new();
    midnight_serialize::tagged_serialize(state, &mut bytes).unwrap();
    bytes
}
fn assert_execution(a: &CircuitResult<Private, ()>, b: &CircuitResult<Private, ()>) {
    assert_eq!(a.result, ());
    assert_eq!(a.result, b.result);
    assert_eq!(a.context.private_state.marker, 73);
    assert_eq!(
        a.context.private_state.marker,
        b.context.private_state.marker
    );
    assert_eq!(a.context.private_state.drops.get(), 0);
    assert_eq!(b.context.private_state.drops.get(), 0);
    assert_eq!(a.context.query.state, b.context.query.state);
    assert_eq!(
        state_bytes(a.context.query.state.get_ref()),
        state_bytes(b.context.query.state.get_ref())
    );
    let expected = contract_state(vec![constructor_cell::<U8, DefaultDB>(U8::new(6).unwrap())]);
    assert_eq!(
        state_bytes(a.context.query.state.get_ref()),
        state_bytes(expected.get_ref())
    );
    assert_eq!(
        actual_runtime::ledger::read_cell_at_path::<U8, DefaultDB>(
            a.context.query.state.get_ref(),
            &[0]
        )
        .unwrap()
        .value(),
        6
    );
    assert_eq!(a.context.query.effects, b.context.query.effects);
    assert_eq!(a.context.query.address, b.context.query.address);
    assert_eq!(
        a.context.query.call_context.own_address,
        b.context.query.call_context.own_address
    );
    assert_eq!(a.context.cost_model, b.context.cost_model);
    assert_eq!(a.context.gas_limit, b.context.gas_limit);
    assert_eq!(a.context.own_coin_public_key().unwrap(), [37; 32]);
    assert_eq!(
        a.context.own_coin_public_key(),
        b.context.own_coin_public_key()
    );
    assert_eq!(a.context.zswap_state.first_free, 17);
    assert_eq!(
        a.context.zswap_state.first_free,
        b.context.zswap_state.first_free
    );
    assert_eq!(a.context.zswap_state.coins, b.context.zswap_state.coins);
    assert_eq!(
        a.context.zswap_state.pending_spends,
        b.context.zswap_state.pending_spends
    );
    assert_eq!(
        a.context.zswap_state.pending_outputs,
        b.context.zswap_state.pending_outputs
    );
    assert_eq!(
        a.context.zswap_state.merkle_tree,
        b.context.zswap_state.merkle_tree
    );
    assert_eq!(a.context.circuit_zswap().next_index(), 9);
    assert_eq!(a.context.circuit_zswap(), b.context.circuit_zswap());
    assert!(a.context.events().is_empty());
    assert!(a.context.events() == b.context.events());
    assert!(a.private_transcript_outputs.is_empty());
    assert_eq!(a.private_transcript_outputs, b.private_transcript_outputs);
    assert_ne!(a.gas_cost, RunningCost::ZERO);
    assert_eq!(a.gas_cost, b.gas_cost);
}
fn assert_replay(output: &RecordedCircuitResult<Private, ()>) -> RunningCost {
    let trace = &output.public;
    assert_eq!(trace.initial_coin_public_key(), Some([37; 32]));
    assert_eq!(trace.final_coin_public_key(), Some([37; 32]));
    assert_eq!(trace.initial_intents(), trace.final_intents());
    assert_eq!(
        trace.final_intents(),
        output.execution.context.circuit_zswap()
    );
    assert!(!trace.verify_ops().is_empty());
    let replay = trace
        .initial()
        .query(
            trace.verify_ops(),
            None,
            &output.execution.context.cost_model,
        )
        .unwrap();
    assert_eq!(replay.context.state, output.execution.context.query.state);
    assert_eq!(
        state_bytes(replay.context.state.get_ref()),
        state_bytes(output.execution.context.query.state.get_ref())
    );
    assert_eq!(
        replay.context.effects,
        output.execution.context.query.effects
    );
    assert_eq!(
        replay.context.address,
        output.execution.context.query.address
    );
    assert_ne!(replay.gas_cost, RunningCost::ZERO);
    let mut tampered = trace.verify_ops().to_vec();
    let read = tampered
        .iter_mut()
        .find(|op| matches!(op, Op::Popeq { .. }))
        .expect("read assertion");
    if let Op::Popeq { result, .. } = read {
        *result = actual_runtime::fab::AlignedValue::from(false);
    }
    assert!(
        trace
            .initial()
            .query(&tampered, None, &output.execution.context.cost_model)
            .is_err()
    );
    let mut changed_start = trace.initial().clone();
    changed_start.state = output.execution.context.query.state.clone();
    assert!(
        changed_start
            .query(
                trace.verify_ops(),
                None,
                &output.execution.context.cost_model
            )
            .is_err()
    );
    // A public VM trace refusal on altered inputs is not funded transaction replay protection.
    replay.gas_cost
}
fn native_success(mode: Mode) -> (CircuitResult<Private, ()>, Rc<Count<usize>>) {
    let drops = Rc::new(Count::new(0));
    reset();
    let output = run(
        mode,
        Observed(NativeLedger8::new(
            prepared(Case::Success, drops.clone()),
            bindings(Case::Success),
        )),
        ingress(2),
    )
    .unwrap();
    assert_eq!(events(), Case::Success.prefix());
    assert_eq!(drops.get(), 0);
    (output, drops)
}
fn recorded_success(mode: Mode) -> (RecordedCircuitResult<Private, ()>, Rc<Count<usize>>) {
    let drops = Rc::new(Count::new(0));
    reset();
    let output = run(
        mode,
        Observed(RecordedLedger8::new(
            prepared(Case::Success, drops.clone()),
            bindings(Case::Success),
        )),
        ingress(2),
    )
    .unwrap();
    assert_eq!(events(), Case::Success.prefix());
    assert_eq!(drops.get(), 0);
    (output, drops)
}
#[test]
fn actual_native_recorded_success_and_replay_preserve_context_transcript_and_cost() {
    let (native_old, drops_no) = native_success(Mode::Legacy);
    let (native_flat, drops_nf) = native_success(Mode::Flat);
    let (recorded_old, drops_ro) = recorded_success(Mode::Legacy);
    let (recorded_flat, drops_rf) = recorded_success(Mode::Flat);
    assert_execution(&native_old, &native_flat);
    assert_execution(&native_old, &recorded_old.execution);
    assert_execution(&native_old, &recorded_flat.execution);
    assert_eq!(
        recorded_old.public.verify_ops(),
        recorded_flat.public.verify_ops()
    );
    assert_eq!(
        recorded_old.public.initial().state,
        recorded_flat.public.initial().state
    );
    assert_eq!(
        recorded_old.public.initial().effects,
        recorded_flat.public.initial().effects
    );
    // Replay cost is compared separately: one combined VM trace and multiple
    // per-operation queries have distinct SDK state-update accounting boundaries.
    assert_eq!(assert_replay(&recorded_old), assert_replay(&recorded_flat));
    reset();
    drop(native_old);
    assert_eq!(events(), vec!["drop"]);
    assert_eq!(drops_no.get(), 1);
    reset();
    drop(native_flat);
    assert_eq!(events(), vec!["drop"]);
    assert_eq!(drops_nf.get(), 1);
    reset();
    drop(recorded_old);
    assert_eq!(events(), vec!["drop"]);
    assert_eq!(drops_ro.get(), 1);
    reset();
    drop(recorded_flat);
    assert_eq!(events(), vec!["drop"]);
    assert_eq!(drops_rf.get(), 1);
}
#[test]
fn actual_adapters_preserve_every_failure_prefix_and_private_drop_without_finish() {
    for case in Case::ALL.into_iter().filter(|case| *case != Case::Success) {
        let mut previous: Option<(CompactError, Vec<String>)> = None;
        for mode in [Mode::Legacy, Mode::Flat] {
            for recorded in [false, true] {
                let drops = Rc::new(Count::new(0));
                reset();
                let error = if recorded {
                    run(
                        mode,
                        Observed(RecordedLedger8::new(
                            prepared(case, drops.clone()),
                            bindings(case),
                        )),
                        ingress(case.delta()),
                    )
                    .err()
                    .expect("recorded refusal")
                } else {
                    run(
                        mode,
                        Observed(NativeLedger8::new(
                            prepared(case, drops.clone()),
                            bindings(case),
                        )),
                        ingress(case.delta()),
                    )
                    .err()
                    .expect("native refusal")
                };
                match case {
                    Case::ReadRefusal => assert_eq!(
                        error,
                        CompactError::InvalidLedgerCell("unbound logical Cell 0".into())
                    ),
                    Case::InnerBound | Case::OuterBound => assert_eq!(
                        error,
                        CompactError::UnsignedOutOfRange {
                            value: 256,
                            max: 255
                        }
                    ),
                    Case::WriteRefusal => {
                        assert!(matches!(error, CompactError::LedgerQueryRejected(_)))
                    }
                    Case::Success => unreachable!(),
                }
                assert_eq!(
                    events(),
                    case.prefix(),
                    "{case:?} {mode:?} recorded={recorded}"
                );
                assert_eq!(drops.get(), 1);
                let current = (error, events());
                if let Some(previous) = &previous {
                    assert_eq!(&current, previous);
                }
                previous = Some(current);
            }
        }
    }
}
