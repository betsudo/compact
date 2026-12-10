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

//! Current-emitter Counter return controls over the retained scope-identity IR.
//! The package's build.rs renders that IR with the current backend. These tests
//! compare real VM execution with direct slot operations, not a mock runtime or
//! the checked-in historical Counter library. No frontend/proof/funding claim.

use compact_rust_scope_identity_source_fixture::{
    ledger_contract as contract, ledger_slots, runtime,
};
use runtime::context::{
    CircuitContext, CircuitResult, ConstructorContext, ConstructorResult, RunningCost,
};
use runtime::ledger::{
    ContractAddress, ContractState, DefaultDB, HashOutput, LedgerHashMap, StateValue,
    constructor_cell, contract_state,
};
use runtime::{BoundedUint, CompactError, Field};

type CounterValue = BoundedUint<{ u64::MAX as u128 }>;
type Amount = BoundedUint<65535>;

// Deliberately not Clone: native frame sequencing transfers private ownership.
#[derive(Debug, PartialEq, Eq)]
struct Private {
    marker: u64,
}

fn with_fields(fields: Vec<StateValue<DefaultDB>>) -> CircuitContext<Private> {
    let mut constructor = ConstructorContext::new(Private { marker: 73 });
    constructor.zswap_state.first_free = 17;
    let mut context = ConstructorResult::new(constructor, contract_state(fields))
        .into_circuit_context(ContractAddress(HashOutput([17; 32])))
        .with_coin_public_key_bytes([37; 32]);
    context.set_zswap_output_start(9).unwrap();
    context
}

fn context(count: u64) -> CircuitContext<Private> {
    // The source constructor accepts Uint16 and increments it. Independent SDK
    // state setup reaches the exact zero/full-width preconditions for this gate.
    with_fields(vec![
        constructor_cell(Field::from(9_u64)),
        constructor_cell(count),
    ])
}

fn state_bytes(state: &StateValue<DefaultDB>) -> Vec<u8> {
    // An identical empty-operation envelope compares canonical public data.
    // It does not claim installed entry points or transaction preparation.
    let envelope = ContractState::new(state.clone(), LedgerHashMap::new(), Default::default());
    let mut bytes = Vec::new();
    midnight_serialize::tagged_serialize(&envelope, &mut bytes).unwrap();
    bytes
}

fn assert_execution(
    actual: &CircuitResult<Private, CounterValue>,
    expected: &CircuitResult<Private, u64>,
) {
    assert_eq!(actual.result.value(), expected.result as u128);
    assert_eq!(actual.context.private_state, Private { marker: 73 });
    assert_eq!(actual.context.private_state, expected.context.private_state);
    assert_eq!(actual.context.query.state, expected.context.query.state);
    assert_eq!(
        state_bytes(actual.context.query.state.get_ref()),
        state_bytes(expected.context.query.state.get_ref()),
    );
    assert_eq!(actual.context.query.effects, expected.context.query.effects);
    assert_eq!(actual.context.query.address, expected.context.query.address);
    assert_eq!(
        actual.context.query.call_context.own_address,
        expected.context.query.call_context.own_address,
    );
    assert_eq!(actual.context.cost_model, expected.context.cost_model);
    assert_eq!(actual.context.gas_limit, expected.context.gas_limit);
    assert_eq!(actual.context.own_coin_public_key().unwrap(), [37; 32]);
    assert_eq!(
        actual.context.own_coin_public_key(),
        expected.context.own_coin_public_key(),
    );
    assert_eq!(actual.context.zswap_state.first_free, 17);
    assert_eq!(
        actual.context.zswap_state.first_free,
        expected.context.zswap_state.first_free,
    );
    assert_eq!(
        actual.context.zswap_state.coins,
        expected.context.zswap_state.coins
    );
    assert_eq!(
        actual.context.zswap_state.pending_spends,
        expected.context.zswap_state.pending_spends,
    );
    assert_eq!(
        actual.context.zswap_state.pending_outputs,
        expected.context.zswap_state.pending_outputs,
    );
    assert_eq!(
        actual.context.zswap_state.merkle_tree,
        expected.context.zswap_state.merkle_tree,
    );
    assert_eq!(actual.context.circuit_zswap().next_index(), 9);
    assert_eq!(
        actual.context.circuit_zswap(),
        expected.context.circuit_zswap()
    );
    assert_eq!(
        actual.private_transcript_outputs,
        expected.private_transcript_outputs,
    );
    assert!(actual.private_transcript_outputs.is_empty());
    assert!(actual.context.events() == expected.context.events());
    assert!(actual.context.events().is_empty());

    assert_eq!(actual.gas_cost, expected.gas_cost);
    let actual_cost = serde_json::to_value(&actual.gas_cost).unwrap();
    let expected_cost = serde_json::to_value(&expected.gas_cost).unwrap();
    for dimension in ["readTime", "computeTime", "bytesWritten", "bytesDeleted"] {
        assert!(actual_cost.get(dimension).is_some(), "{dimension}");
        assert_eq!(
            actual_cost[dimension], expected_cost[dimension],
            "{dimension}"
        );
    }
}

#[test]
fn current_emitter_query_only_counter_preserves_full_width_state_and_cost() {
    assert_eq!(RunningCost::ZERO, RunningCost::default());
    for count in [0_u64, 1, u64::MAX] {
        let before = state_bytes(context(count).query.state.get_ref());
        let expected = ledger_slots::count.read(context(count)).unwrap();
        let actual = contract::read_count(context(count)).unwrap();
        assert_eq!(expected.result, count);
        assert_ne!(expected.gas_cost, RunningCost::ZERO);
        assert_execution(&actual, &expected);
        assert_eq!(state_bytes(actual.context.query.state.get_ref()), before);
    }
}

fn manual_counter_scopes(
    initial: CircuitContext<Private>,
    amount: u16,
) -> Result<CircuitResult<Private, u64>, CompactError> {
    // The source increments by the inner binding's 2, then the outer argument,
    // then reads. Explicit accumulation is independent of CircuitFrame::apply.
    let first = ledger_slots::count.increment(initial, 2)?;
    let second = ledger_slots::count.increment(first.context, amount)?;
    let read = ledger_slots::count.read(second.context)?;
    let mut gas_cost = first.gas_cost;
    gas_cost += second.gas_cost;
    gas_cost += read.gas_cost;
    let mut private_transcript_outputs = first.private_transcript_outputs;
    private_transcript_outputs.extend(second.private_transcript_outputs);
    private_transcript_outputs.extend(read.private_transcript_outputs);
    Ok(CircuitResult {
        context: read.context,
        result: read.result,
        gas_cost,
        private_transcript_outputs,
    })
}

#[test]
fn current_emitter_actionful_counter_keeps_prefix_state_cost_and_refusals() {
    for (count, amount) in [
        (0_u64, 0_u16),
        (1, 17),
        (u64::MAX - 2, 0),
        (u64::MAX - 3, 1),
    ] {
        let expected = manual_counter_scopes(context(count), amount).unwrap();
        let actual =
            contract::counter_scopes(context(count), Amount::new(amount as u128).unwrap()).unwrap();
        assert_eq!(expected.result, count + 2 + amount as u64);
        assert_execution(&actual, &expected);

        // Dropping the prefix by creating a fresh frame at the terminal read
        // would retain only this query's cost instead of the full execution.
        let read_only = ledger_slots::count.read(context(expected.result)).unwrap();
        assert_ne!(expected.gas_cost, read_only.gas_cost);
    }
    for (count, amount) in [(u64::MAX, 0_u16), (u64::MAX - 2, 1)] {
        let expected = manual_counter_scopes(context(count), amount)
            .err()
            .expect("the real VM must refuse Counter overflow");
        let actual = contract::counter_scopes(context(count), Amount::new(amount as u128).unwrap())
            .err()
            .expect("generated actionful execution must refuse the same overflow");
        assert_eq!(actual, expected);
    }
}

#[derive(Clone, Copy, Debug)]
enum MalformedCounter {
    MissingSlot,
    BooleanCell,
    Array,
}

fn malformed_context(kind: MalformedCounter) -> CircuitContext<Private> {
    let mut fields = vec![constructor_cell(Field::from(9_u64))];
    match kind {
        MalformedCounter::MissingSlot => {}
        MalformedCounter::BooleanCell => fields.push(constructor_cell(false)),
        MalformedCounter::Array => fields.push(StateValue::Array(Vec::new().into())),
    }
    with_fields(fields)
}

#[test]
fn current_emitter_query_only_counter_keeps_actual_vm_refusals() {
    for kind in [
        MalformedCounter::MissingSlot,
        MalformedCounter::BooleanCell,
        MalformedCounter::Array,
    ] {
        let expected = ledger_slots::count
            .read(malformed_context(kind))
            .err()
            .expect("the real slot read must refuse malformed Counter state");
        let actual = contract::read_count(malformed_context(kind))
            .err()
            .expect("the generated read must refuse the same malformed state");
        assert_eq!(actual, expected, "{kind:?}");
    }
    let limited = || {
        let mut context = context(1);
        context.gas_limit = Some(Default::default());
        context
    };
    let expected = ledger_slots::count
        .read(limited())
        .err()
        .expect("the real query must honor its zero gas limit");
    let actual = contract::read_count(limited())
        .err()
        .expect("the generated query must honor the same gas limit");
    assert_eq!(actual, expected);
}
