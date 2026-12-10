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

use crate::{ledger_contract as contract, runtime};
use anyhow::{Result, ensure};
use midnight_onchain_vm::ops::Op;
use runtime::{
    Field,
    context::{CircuitContext, ConstructorContext},
    ledger::ContractAddress,
};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
struct Private(u8); // Deliberately neither Clone nor Copy.
type Cardinality = runtime::BoundedUint<{ u64::MAX as u128 }>;
fn state(s: &runtime::ledger::StateValue<runtime::ledger::DefaultDB>) -> Result<Vec<u8>> {
    let mut b = Vec::new();
    midnight_serialize::tagged_serialize(s, &mut b)?;
    ensure!(b.len() <= 1024 * 1024, "bounded complete public state");
    Ok(b)
}
fn gas(g: &runtime::context::RunningCost) -> Value {
    json!({"readTime":g.read_time.into_picoseconds().to_string(),"computeTime":g.compute_time.into_picoseconds().to_string(),"bytesWritten":g.bytes_written.to_string(),"bytesDeleted":g.bytes_deleted.to_string()})
}
fn fresh() -> Result<CircuitContext<Private>> {
    Ok(
        contract::initial_state(ConstructorContext::new(Private(91)))?
            .into_circuit_context(ContractAddress::default()),
    )
}
fn addresses(c: &CircuitContext<Private>) -> (ContractAddress, ContractAddress) {
    (
        c.query.address.clone(),
        c.query.call_context.own_address.clone(),
    )
}
fn wide() -> Field {
    let mut x = Field::from(1u64);
    for _ in 0..128 {
        x = x + x;
    }
    x + Field::from(1u64)
}
fn expect_set(cx: &CircuitContext<Private>, zero: bool, wide_present: bool) -> Result<()> {
    let view = contract::PublicStateView::from(cx);
    let set = view.c()?;
    ensure!(
        set.size()?.value() == u128::from(zero) + u128::from(wide_present)
            && set.is_empty() == !(zero || wide_present)
            && set.try_member(Field::from(0u64))? == zero
            && set.try_member(wide())? == wide_present,
        "actual complete finite Set contents"
    );
    Ok(())
}
fn authenticate_fixture() -> Result<()> {
    let source = include_bytes!(
        "../../tools/compact-rust-backend/fixtures/upstream-672/set-field-exports/set_field.compact"
    );
    let ir = include_bytes!(
        "../../tools/compact-rust-backend/tests/adt-set-field-exports-schema20-ir.json"
    );
    let rust = include_bytes!(concat!(env!("OUT_DIR"), "/contract.rs"));
    ensure!(
        source.len() == 1166
            && format!("{:x}", Sha256::digest(source))
                == "5f70d7788794b1a35f2539e14622b0002efeffb9f4411fd76b66fc25da2b5f2f",
        "whole original six-export source"
    );
    ensure!(
        format!("{:x}", Sha256::digest(ir))
            == "e46077ef8f56643bd6b3251e62bf67109875450de273e5cd0a545505c358f597",
        "fresh exact IR"
    );
    ensure!(
        format!("{:x}", Sha256::digest(rust))
            == "86ddd47c3822c6596b07faa29de1118e642d6821a9e0b78c68a34654cef2c3e2",
        "fresh exact OUT_DIR Rust"
    );
    ensure!(runtime::RUST_RUNTIME_ABI == 54, "ABI54");
    Ok(())
}

fn run() -> Result<Value> {
    authenticate_fixture()?;
    let c = contract::Contract::default();
    let mut nx = fresh()?;
    let mut rx = fresh()?;
    let initial = state(nx.query.state.get_ref())?;
    ensure!(
        initial == state(rx.query.state.get_ref())?,
        "independent fresh constructors"
    );
    expect_set(&nx, false, false)?;
    expect_set(&rx, false, false)?;
    let mut observations = Vec::new();
    let mut changed_read_refusals = 0usize;
    // Unit patterns type-check actual Unit without vacuous value equality.
    macro_rules! check_result {
        (unit, $native:expr, $recorded:expr, $expected:expr) => {{
            let () = $native;
            let () = $recorded;
        }};
        (value, $native:expr, $recorded:expr, $expected:expr) => {{
            ensure!(
                $native == $recorded && $native == $expected,
                "actual typed result native/recorded"
            );
        }};
    }
    // Every row makes exactly one genuine native and one ordinary-recorded call.
    macro_rules! step {
        ($id:literal,$method:ident,[$($arg:expr),*],$kind:ident,$expected:expr,[$zero:expr,$wide:expr],$unchanged:expr) => {{
            let before = state(nx.query.state.get_ref())?;
            ensure!(before == state(rx.query.state.get_ref())?, "full route state equality before call");
            let replay_before = rx.query.clone(); let address = addresses(&rx);
            let effects = rx.query.effects.clone(); let intents = rx.circuit_zswap().clone();
            let events = rx.events().to_vec();
            let n = c.$method(nx $(,$arg)*)?;
            let r = c.recording.$method(rx $(,$arg)*)?;
            check_result!($kind, n.result, r.execution.result, $expected);
            let after = state(n.context.query.state.get_ref())?;
            ensure!(after == state(r.execution.context.query.state.get_ref())?, "complete after-state equality");
            if $unchanged { ensure!(after == before, "read/absent-remove/duplicate insert is state-equivalent"); }
            for cx in [&n.context, &r.execution.context] {
                ensure!(cx.private_state.0 == 91 && addresses(cx) == address
                    && cx.query.effects == effects && cx.circuit_zswap() == &intents
                    && cx.events() == events.as_slice(), "nonClone91 and full supported context preserved");
                expect_set(cx, $zero, $wide)?;
            }
            ensure!(n.private_transcript_outputs.is_empty() && r.execution.private_transcript_outputs.is_empty(), "no witnesses/private outputs");
            ensure!(gas(&n.gas_cost) == gas(&r.execution.gas_cost), "exact per-call route gas equality");
            let ops = r.public.verify_ops();
            ensure!(!ops.is_empty() && ops.len() <= 4096, "bounded full per-call transcript");
            let replay = replay_before.query(ops, None, &r.execution.context.cost_model)?;
            ensure!(state(replay.context.state.get_ref())? == after && replay.context.effects == effects,
                "official per-call recorded Verify replay complete state/effects");
            ensure!(gas(&replay.gas_cost) == gas(&n.gas_cost), "official replay and route gas");
            let read_operations: Vec<_> = ops.iter().enumerate().filter_map(|(index, op)| {
                match op { Op::Popeq { .. } => Some(json!({"operationIndex":index,"operation":op})), _ => None }
            }).collect();
            let is_read = matches!(stringify!($method), "is_empty" | "member" | "size");
            ensure!(read_operations.len() == usize::from(is_read), "exact declared read versus mutation shape");
            if is_read {
                let mut wrong = ops.to_vec();
                let result = wrong.iter_mut().find_map(|op| match op {
                    Op::Popeq { result, .. } => Some(result), _ => None,
                }).ok_or_else(|| anyhow::anyhow!("actual read required"))?;
                let before = result.clone();
                *result = if before == runtime::fab::AlignedValue::from(false) {
                    runtime::fab::AlignedValue::from(true)
                } else { runtime::fab::AlignedValue::from(false) };
                ensure!(*result != before, "actual read changes");
                ensure!(replay_before.query(&wrong, None, &r.execution.context.cost_model).is_err(),
                    "official Verify refuses corrupted public read");
                changed_read_refusals += 1;
            }
            observations.push(json!({"case":$id,"method":stringify!($method),"resultDebug":format!("{:?}",n.result),
                "resultKind":stringify!($kind),"allPublicReadOperations":read_operations,"changedReadRefused":is_read,
                "beforePublicStateTaggedBytes":before,"ordinaryAfterPublicStateTaggedBytes":&after,
                "recordedAfterPublicStateTaggedBytes":state(r.execution.context.query.state.get_ref())?,
                "replayAfterPublicStateTaggedBytes":state(replay.context.state.get_ref())?,
                "nativeRecordedTypedResultEqual":true,"completeStateEqual":true,"stateUnchanged":before==after,
                "private91Preserved":true,"noWitnessOutputs":true,"supportedContextPreserved":true,
                "expectedZeroMember":$zero,"expectedWideMember":$wide,
                "nativeRecordedGasEqual":true,"routeGas":gas(&n.gas_cost),"ordinaryInvocationGas":gas(&n.gas_cost),"recordedInvocationGas":gas(&r.execution.gas_cost),"replayGas":gas(&replay.gas_cost),
                "officialVMVerifyReplayPassed":true,"recordedOpCount":ops.len(),"publicTranscript":serde_json::to_value(ops)?}));
            nx = n.context; rx = r.execution.context;
        }};
    }
    step!(
        "constructor-empty",
        is_empty,
        [],
        value,
        true,
        [false, false],
        true
    );
    step!(
        "constructor-size-zero",
        size,
        [],
        value,
        Cardinality::new(0)?,
        [false, false],
        true
    );
    step!(
        "constructor-member-absent",
        member,
        [Field::from(0u64)],
        value,
        false,
        [false, false],
        true
    );
    step!(
        "remove-absent-noop",
        remove,
        [Field::from(0u64)],
        unit,
        (),
        [false, false],
        true
    );
    step!(
        "insert-zero",
        insert,
        [Field::from(0u64)],
        unit,
        (),
        [true, false],
        false
    );
    step!(
        "zero-present",
        member,
        [Field::from(0u64)],
        value,
        true,
        [true, false],
        true
    );
    step!(
        "duplicate-zero-cardinality-preserved",
        insert,
        [Field::from(0u64)],
        unit,
        (),
        [true, false],
        true
    );
    step!(
        "singleton-size-one",
        size,
        [],
        value,
        Cardinality::new(1)?,
        [true, false],
        true
    );
    step!(
        "singleton-not-empty",
        is_empty,
        [],
        value,
        false,
        [true, false],
        true
    );
    step!(
        "insert-wide-field",
        insert,
        [wide()],
        unit,
        (),
        [true, true],
        false
    );
    step!(
        "wide-present",
        member,
        [wide()],
        value,
        true,
        [true, true],
        true
    );
    step!(
        "two-elements-size-two",
        size,
        [],
        value,
        Cardinality::new(2)?,
        [true, true],
        true
    );
    step!(
        "remove-zero-preserve-wide",
        remove,
        [Field::from(0u64)],
        unit,
        (),
        [false, true],
        false
    );
    step!(
        "zero-now-absent",
        member,
        [Field::from(0u64)],
        value,
        false,
        [false, true],
        true
    );
    step!(
        "wide-still-present",
        member,
        [wide()],
        value,
        true,
        [false, true],
        true
    );
    step!(
        "after-remove-size-one",
        size,
        [],
        value,
        Cardinality::new(1)?,
        [false, true],
        true
    );
    step!(
        "reset-populated",
        reset_to_default,
        [],
        unit,
        (),
        [false, false],
        false
    );
    step!(
        "reset-empty",
        is_empty,
        [],
        value,
        true,
        [false, false],
        true
    );
    step!(
        "reset-size-zero",
        size,
        [],
        value,
        Cardinality::new(0)?,
        [false, false],
        true
    );
    step!(
        "reset-wide-absent",
        member,
        [wide()],
        value,
        false,
        [false, false],
        true
    );
    ensure!(
        state(nx.query.state.get_ref())? == initial && state(rx.query.state.get_ref())? == initial,
        "entire six-export scenario resets to constructor state"
    );
    ensure!(observations.len() == 20, "finite twenty-step scenario");
    ensure!(
        changed_read_refusals
            == observations
                .iter()
                .filter(|row| row["changedReadRefused"] == true)
                .count()
            && changed_read_refusals > 0,
        "all actual read calls exercised refusal"
    );
    Ok(
        json!({"schema":"original-set-six-export-native-recorded-replay/v2","qualified":false,
        "changedReadRefusals":changed_read_refusals,
        "fixtureBytes":1166,"fixtureSHA256":"5f70d7788794b1a35f2539e14622b0002efeffb9f4411fd76b66fc25da2b5f2f",
        "exportMethods":["reset_to_default","insert","is_empty","member","remove","size"],
        "scenarioSteps":20,"actualNativeCalls":20,"actualOrdinaryRecordedCalls":20,"officialVMReplayCalls":20,
        "wideFieldDecimal":"340282366920938463463374607431768211457","observations":observations,
        "nonClonePrivate91":true,"fullScenarioStateReset":true,"globalNewUniqueCaseCredit":0,
        "nativeOperationStreamAvailable":false,"observedWrapperExecuted":false,"optionalProofDataHelperExecuted":false,
        "modelProofParameterKeygenOrTransactionExecuted":false,"wholeOriginalTenAssertionTestRerun":false}),
    )
}

#[test]
fn all_six_exports_twenty_calls_ordinary_recorded_replay_and_read_refusals() -> Result<()> {
    let observation = run()?;
    let encoded = serde_json::to_string(&observation)?;
    ensure!(
        encoded.len() <= 8 * 1024 * 1024,
        "bounded full public observation"
    );
    println!("ORIGINAL_SET_FIELD_SIX_NATIVE_PUBLIC_OBSERVATION {encoded}");
    Ok(())
}
