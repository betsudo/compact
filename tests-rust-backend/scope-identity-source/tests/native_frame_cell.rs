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

//! Current-emitter specialized Cell return controls over retained scopes.compact
//! IR. build.rs emits the compiled contract with the current backend. Direct
//! official CellSlot reads independently construct the real VM reference.
//! No synthetic rewritten contract, frontend refresh or proof/funding claim.

use compact_rust_scope_identity_source_fixture::{
    ledger_contract as contract, ledger_slots, runtime,
};
use midnight_base_crypto::{cost_model::CostDuration, time::Timestamp};
use runtime::context::{
    CircuitContext, CircuitResult, ConstructorContext, ConstructorResult, RunningCost,
};
use runtime::ledger::{
    self, CoinRecipient, ContractAddress, ContractState, DefaultDB, HashOutput, LedgerHashMap,
    PublicAddress, StateValue, constructor_cell, contract_state,
};
use runtime::{Field, FixedBytes};

// Deliberately not Clone: both the generated call and direct reference must
// transfer the complete private-state owner through the same single VM query.
#[derive(Debug, PartialEq, Eq)]
struct Private {
    marker: u64,
}

fn with_fields(fields: Vec<StateValue<DefaultDB>>) -> CircuitContext<Private> {
    let address = ContractAddress(HashOutput([17; 32]));
    let mut constructor = ConstructorContext::new(Private { marker: 73 });
    constructor.zswap_state.first_free = 17;
    let mut context = ConstructorResult::new(constructor, contract_state(fields))
        .into_circuit_context(address)
        .with_coin_public_key_bytes([37; 32]);
    context.query.call_context.tblock = Timestamp::from_secs(12345);
    context.query.call_context.tblock_err = 7;
    context.query.call_context.parent_block_hash = HashOutput([23; 32]);
    context.query.call_context.last_block_time = Timestamp::from_secs(12300);
    context.query.call_context.caller = Some(PublicAddress::Contract(ContractAddress(HashOutput(
        [29; 32],
    ))));
    context.gas_limit = Some(RunningCost {
        read_time: CostDuration::from_picoseconds(u64::MAX),
        compute_time: CostDuration::from_picoseconds(u64::MAX),
        bytes_written: u64::MAX,
        // The SDK treats deleted bytes as a minimum refund, unlike the other
        // three upper bounds. A read-only query deletes zero bytes.
        bytes_deleted: 0,
    });
    // Populate wallet state, the output plan and commitment indices through the
    // real context API. Cell reads must preserve this unrelated accepted state.
    let coin =
        ledger::coin_info_from_compact(FixedBytes::new([1; 32]), FixedBytes::new([2; 32]), 42);
    let recipient = CoinRecipient::Contract(address);
    let commitment = coin.commitment(&recipient);
    context.zswap_state.pending_outputs =
        context.zswap_state.pending_outputs.insert(commitment, coin);
    context.set_zswap_output_start(9).unwrap();
    context.create_zswap_output(coin, recipient).unwrap();
    context
}

fn context(marker: Field) -> CircuitContext<Private> {
    // Use independent typed SDK state setup, rather than call the generated
    // constructor whose own action sequence is outside this Cell-return slice.
    with_fields(vec![constructor_cell(marker), constructor_cell(11_u64)])
}

fn state_bytes(state: &StateValue<DefaultDB>) -> Vec<u8> {
    let envelope = ContractState::new(state.clone(), LedgerHashMap::new(), Default::default());
    let mut bytes = Vec::new();
    midnight_serialize::tagged_serialize(&envelope, &mut bytes).unwrap();
    bytes
}

fn assert_execution(
    actual: &CircuitResult<Private, Field>,
    expected: &CircuitResult<Private, Field>,
) {
    assert_eq!(actual.result, expected.result);
    assert_eq!(actual.context.private_state, Private { marker: 73 });
    assert_eq!(actual.context.private_state, expected.context.private_state);
    assert_eq!(actual.context.query.state, expected.context.query.state);
    assert_eq!(
        state_bytes(actual.context.query.state.get_ref()),
        state_bytes(expected.context.query.state.get_ref())
    );
    assert_eq!(actual.context.query.effects, expected.context.query.effects);
    assert_eq!(actual.context.query.address, expected.context.query.address);
    // Official serde covers every CallContext field, including block time,
    // caller, balances and nonempty output commitment indices.
    assert_eq!(
        serde_json::to_value(&actual.context.query.call_context).unwrap(),
        serde_json::to_value(&expected.context.query.call_context).unwrap()
    );
    assert_eq!(actual.context.cost_model, expected.context.cost_model);
    assert_eq!(actual.context.gas_limit, expected.context.gas_limit);
    assert!(actual.context.gas_limit.is_some());
    assert_eq!(actual.context.own_coin_public_key().unwrap(), [37; 32]);
    assert_eq!(
        actual.context.own_coin_public_key(),
        expected.context.own_coin_public_key()
    );
    assert_eq!(actual.context.zswap_state.first_free, 17);
    assert_eq!(
        actual.context.zswap_state.first_free,
        expected.context.zswap_state.first_free
    );
    assert_eq!(
        actual.context.zswap_state.coins,
        expected.context.zswap_state.coins
    );
    assert_eq!(
        actual.context.zswap_state.pending_spends,
        expected.context.zswap_state.pending_spends
    );
    assert_eq!(
        actual.context.zswap_state.pending_outputs,
        expected.context.zswap_state.pending_outputs
    );
    assert_eq!(
        actual.context.zswap_state.merkle_tree,
        expected.context.zswap_state.merkle_tree
    );
    assert_eq!(actual.context.circuit_zswap().next_index(), 10);
    assert_eq!(
        actual.context.circuit_zswap(),
        expected.context.circuit_zswap()
    );
    assert_eq!(
        actual.private_transcript_outputs,
        expected.private_transcript_outputs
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
fn current_emitter_query_only_cell_preserves_field_result_and_full_context() {
    for marker in [
        Field::from(0_u64),
        Field::from(1_u64),
        Field::from(u64::MAX),
        Field::from(u64::MAX) + Field::from(1_u64),
        -Field::from(1_u64),
    ] {
        let before = state_bytes(context(marker).query.state.get_ref());
        let expected = ledger_slots::marker.read(context(marker)).unwrap();
        let actual = contract::read_marker(context(marker)).unwrap();
        assert_eq!(expected.result, marker);
        assert_ne!(expected.gas_cost, RunningCost::ZERO);
        assert_execution(&actual, &expected);
        assert_eq!(state_bytes(actual.context.query.state.get_ref()), before);
    }
}

#[derive(Clone, Copy, Debug)]
enum MalformedCell {
    MissingSlot,
    BooleanAlignment,
    Array,
}

fn malformed_context(kind: MalformedCell) -> CircuitContext<Private> {
    let fields = match kind {
        MalformedCell::MissingSlot => Vec::new(),
        MalformedCell::BooleanAlignment => vec![constructor_cell(false), constructor_cell(11_u64)],
        MalformedCell::Array => vec![
            StateValue::Array(Vec::new().into()),
            constructor_cell(11_u64),
        ],
    };
    with_fields(fields)
}

#[test]
fn current_emitter_query_only_cell_keeps_real_vm_and_decoder_refusals() {
    for kind in [
        MalformedCell::MissingSlot,
        MalformedCell::BooleanAlignment,
        MalformedCell::Array,
    ] {
        let expected = ledger_slots::marker
            .read(malformed_context(kind))
            .err()
            .expect("the real Cell read must refuse this malformed state");
        let actual = contract::read_marker(malformed_context(kind))
            .err()
            .expect("the generated Cell read must refuse the same malformed state");
        // A common early gas refusal would not exercise the malformed state.
        match kind {
            MalformedCell::BooleanAlignment => assert_eq!(
                expected,
                runtime::CompactError::InvalidLedgerCell(
                    "alignment differs from declared type".into(),
                ),
            ),
            MalformedCell::MissingSlot | MalformedCell::Array => {
                assert!(matches!(
                    &expected,
                    runtime::CompactError::LedgerQueryRejected(_)
                ));
                assert!(!format!("{expected:?}").contains("OutOfGas"));
            }
        }
        assert_eq!(actual, expected, "{kind:?}");
    }
    let limited = || {
        let mut context = context(Field::from(1_u64));
        context.gas_limit = Some(RunningCost::ZERO);
        context
    };
    let expected = ledger_slots::marker
        .read(limited())
        .err()
        .expect("the direct real query must honor its zero gas limit");
    let actual = contract::read_marker(limited())
        .err()
        .expect("the generated real query must honor the same zero gas limit");
    assert!(
        matches!(&expected, runtime::CompactError::LedgerQueryRejected(detail)
        if detail.contains("OutOfGas"))
    );
    assert_eq!(actual, expected);
}
