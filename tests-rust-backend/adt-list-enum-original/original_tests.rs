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

use crate::{
    ledger_contract as c, ledger_slots, runtime as r,
    types::{Maybe, Names},
};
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
    let list = view.c()?;
    ensure!(list.is_empty() && list.length()?.value() == 0, "empty List");
    ensure!(
        list.head()?.is_none(),
        "empty List head absent; no None payload assertion"
    );
    ensure!(context.private_state.0 == 91, "private state continuity");
    Ok(())
}

fn authenticate_fixture() -> Result<()> {
    let source = include_bytes!(
        "../../tools/compact-rust-backend/fixtures/upstream-672/list-enum-original/list_enum.compact"
    );
    let ir = include_bytes!(
        "../../tools/compact-rust-backend/tests/adt-list-enum-original-schema20-ir.json"
    );
    let rust = include_bytes!(concat!(env!("OUT_DIR"), "/contract.rs"));
    ensure!(source.len() == 1618, "whole original source");
    ensure!(
        format!("{:x}", Sha256::digest(source))
            == "f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf",
        "original source SHA"
    );
    ensure!(
        format!("{:x}", Sha256::digest(ir))
            == "172fe5906494f027bff8185162cbd7b604030929d34ec1db5c77ff06676807ae",
        "actual fresh IR SHA"
    );
    ensure!(
        format!("{:x}", Sha256::digest(rust))
            == "b2a1f14a6be28c25ce426f634b4785a7a8140a2eceea57e37f4814f490a7bf7d",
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
    let (frame, value) = ledger_slots::c.record_is_empty(frame)?;
    ensure!(value, "Structure should be empty");
    let (frame, value) = ledger_slots::c.record_length(frame)?;
    ensure!(value == 0, "Size should be 0");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(!head.is_some, "Head should not exist"); // deliberately no None payload assertion
    let frame = ledger_slots::c.record_push_front(frame, Names::bill)?;
    let (frame, value) = ledger_slots::c.record_length(frame)?;
    ensure!(value == 1, "Size should be 1");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(head.is_some, "Head should exist");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(head.value == Names::bill, "Head should have value 0");
    let frame = ledger_slots::c.record_push_front(frame, Names::sally)?;
    let (frame, value) = ledger_slots::c.record_length(frame)?;
    ensure!(value == 2, "Size should be 2");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(head.is_some, "Head should exist");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(head.value == Names::sally, "Head should have value 1");
    let frame = ledger_slots::c.record_pop_front(frame)?;
    let (frame, value) = ledger_slots::c.record_length(frame)?;
    // Preserve the original's message verbatim despite its numeric wording.
    ensure!(value == 1, "Size should be 2");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(head.is_some, "Head should exist");
    let (frame, head) = ledger_slots::c.record_head::<Maybe, _, _>(frame)?;
    ensure!(head.value == Names::bill, "Head should have value 0");
    let frame = ledger_slots::c.record_reset(frame)?;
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
fn original_twelve_assertions_ordinary_recorded_and_official_replay() -> Result<()> {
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
        // Reset may canonicalize storage; compare complete AFTER states across
        // routes rather than inventing constructor/final byte identity.
        ensure!(
            whole_state(context.query.state.get_ref())?
                == whole_state(ordinary.context.query.state.get_ref())?,
            "complete ordinary/recorded after state"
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
    empty(&expected.execution.context)?;
    ensure!(
        whole_state(expected.execution.context.query.state.get_ref())?
            == whole_state(ordinary.context.query.state.get_ref())?,
        "independent reference complete after state"
    );
    ensure!(
        expected.execution.context.query.effects == ordinary.context.query.effects,
        "independent reference effects"
    );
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
        whole_state(replay.context.state.get_ref())?
            == whole_state(ordinary.context.query.state.get_ref())?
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
        "schema": "original-list-enum-native-public-observation/v1",
        "qualified": false,
        "stateEncoding": "midnight_serialize::tagged_serialize StateValue<DefaultDB>",
        "beforePublicStateTaggedBytes": &initial_bytes,
        "ordinaryAfterPublicStateTaggedBytes": whole_state(ordinary.context.query.state.get_ref())?,
        "recordedAfterPublicStateTaggedBytes": whole_state(recorded.execution.context.query.state.get_ref())?,
        "independentReferenceAfterPublicStateTaggedBytes": whole_state(expected.execution.context.query.state.get_ref())?,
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
    println!("ORIGINAL_LIST_ENUM_NATIVE_PUBLIC_OBSERVATION {encoded}");
    Ok(())
}

#[test]
fn supplemental_nonempty_list_poison_preserves_exact_original_first_assertion() -> Result<()> {
    for recorded in [false, true] {
        // Genuine constructor plus actual typed List API; no fabricated state/IR.
        let poisoned = ledger_slots::c.push_front(initial()?, Names::fred)?.context;
        let view = c::PublicStateView::from(&poisoned);
        ensure!(
            view.c()?.head()? == Some(Names::fred) && view.c()?.length()?.value() == 1,
            "actual nonempty Names::fred List poison"
        );
        let error = if recorded {
            match c::recorded::test(poisoned) {
                Err(error) => error,
                Ok(_) => bail!("recorded original admitted nonempty Names::fred List"),
            }
        } else {
            match c::test(poisoned) {
                Err(error) => error,
                Ok(_) => bail!("ordinary original admitted nonempty Names::fred List"),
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
