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

use crate::{ledger_contract as c, ledger_slots, runtime as r};
use anyhow::{Result, bail, ensure};
use midnight_onchain_vm::ops::Op;
use midnight_serialize::tagged_serialize;
use r::{
    context::{CircuitContext, ConstructorContext},
    ledger::{DefaultDB, StateValue},
    recording::{RecordedCircuitResult, RecordingFrame},
};
use sha2::{Digest, Sha256};

struct Private(u8); // Intentionally not Clone and not a witness implementation.

fn initial() -> Result<CircuitContext<Private>> {
    Ok(c::initial_state(ConstructorContext::new(Private(91)))?
        .into_circuit_context(Default::default()))
}

fn whole_state(state: &StateValue<DefaultDB>) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    tagged_serialize(state, &mut bytes)?;
    ensure!(bytes.len() <= 1024 * 1024, "bounded complete state");
    Ok(bytes)
}

fn empty(context: &CircuitContext<Private>) -> Result<()> {
    let view = c::PublicStateView::from(context);
    let set = view.c()?;
    ensure!(set.is_empty() && set.size()?.value() == 0, "empty Set");
    for value in [
        r::Field::from(0u64),
        r::Field::from(1u64),
        r::Field::from(2u64),
    ] {
        ensure!(!set.member(value), "empty Set membership: {value:?}");
    }
    ensure!(context.private_state.0 == 91, "private state continuity");
    Ok(())
}

fn authenticate_fixture() -> Result<()> {
    let source = include_bytes!(
        "../../tools/compact-rust-backend/fixtures/upstream-672/set-field-original/set_field.compact"
    );
    let ir = include_bytes!(
        "../../tools/compact-rust-backend/tests/adt-set-field-original-schema20-ir.json"
    );
    let rust = include_bytes!(concat!(env!("OUT_DIR"), "/contract.rs"));
    ensure!(source.len() == 1459, "whole original source");
    ensure!(
        format!("{:x}", Sha256::digest(source))
            == "07a6b0aae4ce176b55fd33e7004856461dfe0922cc53c799f11bd1e3fb76e673",
        "original source SHA"
    );
    ensure!(
        format!("{:x}", Sha256::digest(ir))
            == "24df2844220763cd1cbbb8b65e305674102d9b77c0c35d5606f25f6f2bb470e9",
        "actual fresh IR SHA"
    );
    ensure!(
        format!("{:x}", Sha256::digest(rust))
            == "e0b90c28ed4968341124b0bc52e773edc1d0af68af5865a5709fd18edba18755",
        "actual fresh generated Rust SHA"
    );
    let parsed: serde_json::Value = serde_json::from_slice(ir)?;
    ensure!(
        parsed["schema_version"] == 20 && parsed["witnesses"] == serde_json::json!([]),
        "actual schema20/no witnesses"
    );
    ensure!(r::RUST_RUNTIME_ABI == 54, "matching ABI54");
    Ok(())
}

// Independent typed SDK query sequence of the unchanged original body. This
// supplies expected order/operands; it never substitutes for c::test below.
fn reference() -> Result<RecordedCircuitResult<Private, ()>> {
    let frame = RecordingFrame::new(initial()?);
    let frame = ledger_slots::c.record_remove(frame, r::Field::from(0u64))?;
    let (frame, value) = ledger_slots::c.record_is_empty(frame)?;
    ensure!(value, "original first empty query");
    let (frame, value) = ledger_slots::c.record_size(frame)?;
    ensure!(value == 0, "size0");
    let frame = ledger_slots::c.record_insert(frame, r::Field::from(0u64))?;
    let (frame, value) = ledger_slots::c.record_size(frame)?;
    ensure!(value == 1, "size1");
    let (frame, value) = ledger_slots::c.record_member(frame, r::Field::from(0u64))?;
    ensure!(value, "original Key 0 should have value 1");
    let frame = ledger_slots::c.record_insert(frame, r::Field::from(1u64))?;
    let (frame, value) = ledger_slots::c.record_size(frame)?;
    ensure!(value == 2, "size2");
    let (frame, value) = ledger_slots::c.record_member(frame, r::Field::from(1u64))?;
    ensure!(value, "original Key 1 should be member");
    let frame = ledger_slots::c.record_remove(frame, r::Field::from(0u64))?;
    let (frame, value) = ledger_slots::c.record_size(frame)?;
    ensure!(value == 1, "size1 after remove");
    let (frame, value) = ledger_slots::c.record_member(frame, r::Field::from(1u64))?;
    ensure!(value, "original Key 1 should be member");
    let frame = ledger_slots::c.record_reset(frame)?;
    let (frame, value) = ledger_slots::c.record_size(frame)?;
    ensure!(value == 0, "reset size0");
    let (frame, value) = ledger_slots::c.record_is_empty(frame)?;
    ensure!(value, "reset empty");
    Ok(frame.finish(()))
}

// Only public cost dimensions, in the same integer units exposed by RunningCost.
fn public_gas(cost: &r::context::RunningCost) -> serde_json::Value {
    serde_json::json!({
        "computeTime": cost.compute_time.into_picoseconds().to_string(),
        "readTime": cost.read_time.into_picoseconds().to_string(),
        "bytesWritten": cost.bytes_written.to_string(),
        "bytesDeleted": cost.bytes_deleted.to_string(),
    })
}

#[test]
fn original_ten_assertions_ordinary_recorded_and_official_replay() -> Result<()> {
    authenticate_fixture()?;
    let ordinary_input = initial()?;
    let recorded_input = initial()?;
    empty(&ordinary_input)?;
    empty(&recorded_input)?;
    let initial_bytes = whole_state(ordinary_input.query.state.get_ref())?;
    ensure!(
        initial_bytes == whole_state(recorded_input.query.state.get_ref())?,
        "same actual constructor state"
    );
    // These are the two genuine generated complete original circuit bodies.
    let ordinary = c::test(ordinary_input)?;
    let recorded = c::recorded::test(recorded_input)?;
    // Unit patterns enforce the generated return types without vacuous comparisons.
    let () = ordinary.result;
    let () = recorded.execution.result;
    ensure!(
        ordinary.gas_cost == recorded.execution.gas_cost,
        "ordinary/recorded gas"
    );
    ensure!(
        ordinary.private_transcript_outputs.is_empty()
            && recorded.execution.private_transcript_outputs.is_empty(),
        "no witnesses"
    );
    for context in [&ordinary.context, &recorded.execution.context] {
        empty(context)?;
        ensure!(
            whole_state(context.query.state.get_ref())? == initial_bytes,
            "complete final state reset"
        );
        ensure!(
            context.query.address == Default::default()
                && context.query.call_context.own_address == Default::default(),
            "native default address"
        );
        ensure!(
            context.query.effects == ordinary.context.query.effects
                && context.circuit_zswap() == ordinary.context.circuit_zswap()
                && context.events() == ordinary.context.events()
                && context.gas_limit == ordinary.context.gas_limit,
            "ordinary/recorded effect context"
        );
    }
    let expected = reference()?;
    let ops = recorded.public.verify_ops();
    ensure!(
        !ops.is_empty() && ops.len() <= 4096,
        "bounded full transcript"
    );
    ensure!(
        serde_json::to_value(ops)? == serde_json::to_value(expected.public.verify_ops())?,
        "every ordered opcode/operand/alignment"
    );
    ensure!(
        whole_state(recorded.public.initial().state.get_ref())? == initial_bytes,
        "recorded initial state"
    );
    let replay = recorded
        .public
        .initial()
        .query(ops, None, &ordinary.context.cost_model)?;
    ensure!(
        whole_state(replay.context.state.get_ref())? == initial_bytes
            && replay.context.effects == ordinary.context.query.effects,
        "actual official VM complete replay"
    );
    let mut wrong = ops.to_vec();
    let first = wrong
        .iter_mut()
        .find_map(|op| match op {
            Op::Popeq { result, .. } => Some(result),
            _ => None,
        })
        .ok_or_else(|| anyhow::anyhow!("original public read required"))?;
    // Change the actual value, including if this source epoch's first read is false.
    let previous = first.clone();
    *first = if previous == r::fab::AlignedValue::from(false) {
        r::fab::AlignedValue::from(true)
    } else {
        r::fab::AlignedValue::from(false)
    };
    ensure!(*first != previous, "public read was actually corrupted");
    ensure!(
        recorded
            .public
            .initial()
            .query(&wrong, None, &ordinary.context.cost_model)
            .is_err(),
        "official VM rejects corrupted first public read"
    );
    // Emit only after every existing positive comparison/replay/refusal check.
    // These are actual public values, not a TS/native normalization or proof PI.
    let read_operations: Vec<_> = ops
        .iter()
        .enumerate()
        .filter_map(|(index, op)| match op {
            Op::Popeq { .. } => Some(serde_json::json!({
                "operationIndex": index,
                "operation": op,
            })),
            _ => None,
        })
        .collect();
    let observation = serde_json::json!({
        "schema": "original-set-field-native-public-observation/v1",
        "qualified": false,
        "stateEncoding": "midnight_serialize::tagged_serialize StateValue<DefaultDB>",
        "beforePublicStateTaggedBytes": &initial_bytes,
        "ordinaryAfterPublicStateTaggedBytes": whole_state(ordinary.context.query.state.get_ref())?,
        "recordedAfterPublicStateTaggedBytes": whole_state(recorded.execution.context.query.state.get_ref())?,
        "officialReplayAfterPublicStateTaggedBytes": whole_state(replay.context.state.get_ref())?,
        "ordinaryInvocationGas": public_gas(&ordinary.gas_cost),
        "recordedInvocationGas": public_gas(&recorded.execution.gas_cost),
        "publicTranscript": ops,
        "publicOperationCount": ops.len(),
        "publicReadOperationCount": read_operations.len(),
        "allPublicReadOperations": read_operations,
    });
    let encoded = serde_json::to_string(&observation)?;
    ensure!(
        encoded.len() <= 8 * 1024 * 1024,
        "bounded complete public observation"
    );
    println!("ORIGINAL_SET_FIELD_NATIVE_PUBLIC_OBSERVATION {encoded}");
    Ok(())
}

#[test]
fn supplemental_distinct_field_poison_preserves_exact_original_first_assertion() -> Result<()> {
    for recorded in [false, true] {
        // Genuine constructor plus actual typed Set API; no fabricated state/IR.
        let poisoned = ledger_slots::c
            .insert(initial()?, r::Field::from(2u64))?
            .context;
        let view = c::PublicStateView::from(&poisoned);
        ensure!(
            view.c()?.member(r::Field::from(2u64)) && view.c()?.size()?.value() == 1,
            "actual distinct Field2 poison"
        );
        let error = if recorded {
            match c::recorded::test(poisoned) {
                Err(error) => error,
                Ok(_) => bail!("recorded original admitted nonempty Field2 Set"),
            }
        } else {
            match c::test(poisoned) {
                Err(error) => error,
                Ok(_) => bail!("ordinary original admitted nonempty Field2 Set"),
            }
        };
        match error {
            r::CompactError::AssertionFailed(message) => ensure!(
                message == "Structure should be empty",
                "exact unchanged original first message: {message}"
            ),
            other => bail!("wrong original refusal cause: {other}"),
        }
        // The failed call consumes its context; no rollback claim is made.
    }
    Ok(())
}
