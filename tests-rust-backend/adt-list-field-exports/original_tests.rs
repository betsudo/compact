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

// Authored API scenarios over the intact original six exports. This does not
// rerun the separate original thirteen-assertion circuit body.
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
    let mut bytes = Vec::new();
    midnight_serialize::tagged_serialize(s, &mut bytes)?;
    ensure!(bytes.len() <= 1024 * 1024, "bounded complete public state");
    Ok(bytes)
}
fn gas(cost: &runtime::context::RunningCost) -> Value {
    json!({"computeTime":cost.compute_time.into_picoseconds().to_string(),
        "readTime":cost.read_time.into_picoseconds().to_string(),
        "bytesWritten":cost.bytes_written.to_string(),"bytesDeleted":cost.bytes_deleted.to_string()})
}
fn fresh() -> Result<CircuitContext<Private>> {
    Ok(
        contract::initial_state(ConstructorContext::new(Private(91)))?
            .into_circuit_context(ContractAddress::default()),
    )
}
fn addresses(context: &CircuitContext<Private>) -> (ContractAddress, ContractAddress) {
    (
        context.query.address.clone(),
        context.query.call_context.own_address.clone(),
    )
}
fn wide() -> Field {
    let mut value = Field::from(1u64);
    for _ in 0..128 {
        value = value + value;
    }
    value + Field::from(1u64)
}

// The retained runtime has no List iterator. Inspect successive public tail
// paths with its genuine typed views, checking every remaining length. This
// performs no circuit/VM call and does not fabricate a state or None payload.
fn ordered_values(context: &CircuitContext<Private>) -> Result<Vec<Field>> {
    let mut path = vec![0u8];
    let mut values = Vec::new();
    let total = contract::PublicStateView::from(context)
        .c()?
        .length()?
        .value();
    ensure!(total <= 64, "bounded authored List snapshot");
    loop {
        let view =
            runtime::ledger::list_view_at_path::<Field, _>(context.query.state.get_ref(), &path)?;
        ensure!(
            view.length()?.value() == total - values.len() as u128,
            "each actual tail has the remaining length"
        );
        if values.len() as u128 == total {
            ensure!(
                view.is_empty() && view.head()?.is_none(),
                "actual empty terminal tail"
            );
            return Ok(values);
        }
        ensure!(!view.is_empty(), "actual nonempty tail");
        values.push(
            view.head()?
                .ok_or_else(|| anyhow::anyhow!("nonempty actual head required"))?,
        );
        path.push(1u8);
    }
}
fn authenticate_fixture() -> Result<()> {
    let source = include_bytes!(
        "../../tools/compact-rust-backend/fixtures/upstream-672/list-field-exports/list_field.compact"
    );
    let ir = include_bytes!(
        "../../tools/compact-rust-backend/tests/adt-list-field-exports-schema20-ir.json"
    );
    let rust = include_bytes!(concat!(env!("OUT_DIR"), "/contract.rs"));
    ensure!(
        source.len() == 1130
            && format!("{:x}", Sha256::digest(source))
                == "02284078c3f50d020e1f5081c87e178d7c818494bdc2cd8a3784095325bca899",
        "whole original six-export source"
    );
    ensure!(
        format!("{:x}", Sha256::digest(ir))
            == "b0924829475503f04dec2ae323e61b431c20e0ee3b7bbecb30cf37633ffe819d",
        "fresh exact IR"
    );
    ensure!(
        format!("{:x}", Sha256::digest(rust))
            == "68e455d4a132f5bb57d40ba4d2fec86db34830933d0eebb47099c978960c0e37",
        "fresh exact OUT_DIR Rust"
    );
    ensure!(runtime::RUST_RUNTIME_ABI == 54, "matching ABI54");
    Ok(())
}

// A fixed typed runner per method keeps Context-bearing temporaries out of the
// 28-row driver. This is a test harness refactor, not a generated/runtime change.
type Context = CircuitContext<Private>;
type CaseRunner = fn(&contract::Contract<()>, Context, Context, &CaseSpec) -> Result<CaseOutcome>;

#[derive(Clone, Copy)]
enum Method {
    Reset,
    Head,
    IsEmpty,
    Length,
    Pop,
    Push,
}
impl Method {
    fn name(self) -> &'static str {
        match self {
            Self::Reset => "reset_to_default",
            Self::Head => "head",
            Self::IsEmpty => "is_empty",
            Self::Length => "length",
            Self::Pop => "pop_front",
            Self::Push => "push_front",
        }
    }
    fn runner(self) -> CaseRunner {
        match self {
            Self::Reset => run_reset,
            Self::Head => run_head,
            Self::IsEmpty => run_is_empty,
            Self::Length => run_length,
            Self::Pop => run_pop,
            Self::Push => run_push,
        }
    }
    fn is_read(self) -> bool {
        matches!(self, Self::Head | Self::IsEmpty | Self::Length)
    }
}

enum Expected {
    Unit,
    Boolean(bool),
    Length(Cardinality),
    Head(Option<Field>),
}
struct CaseSpec {
    id: &'static str,
    method: Method,
    input: Option<Field>,
    expected: Expected,
    values: Vec<Field>,
    raw_state_unchanged: bool,
}
struct CaseOutcome {
    ordinary: Context,
    recorded: Context,
    observation: Value,
    changed_read_refused: bool,
}

fn check_unit(ordinary: &(), recorded: &(), expected: &Expected) -> Result<Value> {
    ensure!(
        matches!(expected, Expected::Unit),
        "typed authored Unit expectation"
    );
    let () = *ordinary;
    let () = *recorded;
    Ok(
        json!({"ordinaryDebug":format!("{ordinary:?}"),"recordedDebug":format!("{recorded:?}"),
        "kind":"unit","semanticTypedResultsEqual":true,"rawTSUnitShapeEqualityClaimed":false}),
    )
}
fn check_boolean(ordinary: &bool, recorded: &bool, expected: &Expected) -> Result<Value> {
    let Expected::Boolean(expected) = expected else {
        anyhow::bail!("typed Boolean expectation required")
    };
    ensure!(
        ordinary == recorded && ordinary == expected,
        "actual typed Boolean matches expected and other route"
    );
    Ok(
        json!({"ordinaryDebug":format!("{ordinary:?}"),"recordedDebug":format!("{recorded:?}"),
        "kind":"value","semanticTypedResultsEqual":true}),
    )
}
fn check_length(
    ordinary: &Cardinality,
    recorded: &Cardinality,
    expected: &Expected,
) -> Result<Value> {
    let Expected::Length(expected) = expected else {
        anyhow::bail!("typed length expectation required")
    };
    ensure!(
        ordinary == recorded && ordinary == expected,
        "actual typed length matches expected and other route"
    );
    Ok(
        json!({"ordinaryDebug":format!("{ordinary:?}"),"recordedDebug":format!("{recorded:?}"),
        "kind":"value","semanticTypedResultsEqual":true}),
    )
}
fn check_head(
    ordinary: &crate::types::Maybe,
    recorded: &crate::types::Maybe,
    expected: &Expected,
) -> Result<Value> {
    let Expected::Head(expected) = expected else {
        anyhow::bail!("typed head expectation required")
    };
    ensure!(
        ordinary.is_some == expected.is_some() && recorded.is_some == expected.is_some(),
        "actual Maybe discriminants"
    );
    if let Some(value) = expected {
        ensure!(
            &ordinary.value == value && &recorded.value == value,
            "actual Some Field payloads"
        );
    }
    // Observe both carriers; never prescribe/compare the unused None payload.
    Ok(
        json!({"ordinaryDebug":format!("{ordinary:?}"),"recordedDebug":format!("{recorded:?}"),
        "kind":"head","semanticTypedResultsEqual":true,"rawNonePayloadEqualityClaimed":false}),
    )
}

#[inline(never)]
fn execute_case<T, Ordinary, Recorded, Check>(
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
    ordinary_call: Ordinary,
    recorded_call: Recorded,
    check: Check,
) -> Result<CaseOutcome>
where
    Ordinary: FnOnce(
        Context,
    ) -> std::result::Result<
        runtime::context::CircuitResult<Private, T>,
        runtime::CompactError,
    >,
    Recorded: FnOnce(
        Context,
    ) -> std::result::Result<
        runtime::recording::RecordedCircuitResult<Private, T>,
        runtime::CompactError,
    >,
    Check: FnOnce(&T, &T, &Expected) -> Result<Value>,
{
    let before = state(ordinary.query.state.get_ref())?;
    ensure!(
        before == state(recorded.query.state.get_ref())?,
        "full route state equality before call"
    );
    let before_values = ordered_values(&ordinary)?;
    ensure!(
        before_values == ordered_values(&recorded)?,
        "actual ordered contents before call"
    );
    let replay_before = recorded.query.clone();
    let address = addresses(&recorded);
    let effects = recorded.query.effects.clone();
    let intents = recorded.circuit_zswap().clone();
    let events = recorded.events().to_vec();
    let limit = recorded.gas_limit;
    let inputs: Vec<Field> = case.input.iter().cloned().collect();
    let native = ordinary_call(ordinary)?;
    let replayable = recorded_call(recorded)?;
    let output = check(&native.result, &replayable.execution.result, &case.expected)?;
    let after = state(native.context.query.state.get_ref())?;
    ensure!(
        after == state(replayable.execution.context.query.state.get_ref())?,
        "complete after-state equality"
    );
    if case.raw_state_unchanged {
        ensure!(
            after == before,
            "read-only operation preserves complete public state"
        );
    }
    for context in [&native.context, &replayable.execution.context] {
        ensure!(
            context.private_state.0 == 91
                && addresses(context) == address
                && context.query.effects == effects
                && context.circuit_zswap() == &intents
                && context.events() == events.as_slice()
                && context.gas_limit == limit,
            "nonClone91 and supported effect context preserved"
        );
        ensure!(
            ordered_values(context)? == case.values,
            "entire actual ordered List contents"
        );
    }
    ensure!(
        native.private_transcript_outputs.is_empty()
            && replayable.execution.private_transcript_outputs.is_empty(),
        "no witnesses/private outputs"
    );
    ensure!(
        native.gas_cost == replayable.execution.gas_cost,
        "exact per-call route gas equality"
    );
    let ops = replayable.public.verify_ops();
    ensure!(
        !ops.is_empty() && ops.len() <= 4096,
        "bounded complete per-call transcript"
    );
    let replay = replay_before.query(ops, None, &replayable.execution.context.cost_model)?;
    ensure!(
        state(replay.context.state.get_ref())? == after && replay.context.effects == effects,
        "official per-call Verify replay complete state/effects"
    );
    ensure!(
        gas(&replay.gas_cost) == gas(&native.gas_cost),
        "official replay and route gas"
    );
    let reads: Vec<_> = ops
        .iter()
        .enumerate()
        .filter_map(|(index, op)| match op {
            Op::Popeq { .. } => Some(json!({"operationIndex":index,"operation":op})),
            _ => None,
        })
        .collect();
    let is_read = case.method.is_read();
    ensure!(
        reads.len() == usize::from(is_read),
        "actual declared read versus mutation shape"
    );
    if is_read {
        let mut wrong = ops.to_vec();
        let value = wrong
            .iter_mut()
            .find_map(|op| match op {
                Op::Popeq { result, .. } => Some(result),
                _ => None,
            })
            .ok_or_else(|| anyhow::anyhow!("actual public read required"))?;
        let old = value.clone();
        *value = if old == runtime::fab::AlignedValue::from(false) {
            runtime::fab::AlignedValue::from(true)
        } else {
            runtime::fab::AlignedValue::from(false)
        };
        ensure!(*value != old, "actual public read changed");
        ensure!(
            replay_before
                .query(&wrong, None, &replayable.execution.context.cost_model)
                .is_err(),
            "official Verify refuses corrupted public read"
        );
    }
    let observation = json!({"case":case.id,"method":case.method.name(),"result":output,
        "inputDebug":format!("{inputs:?}"),"beforeOrderedValuesDebug":format!("{before_values:?}"),
        "ordinaryAfterOrderedValuesDebug":format!("{:?}",ordered_values(&native.context)?),
        "recordedAfterOrderedValuesDebug":format!("{:?}",ordered_values(&replayable.execution.context)?),
        "expectedOrderedValuesDebug":format!("{:?}",case.values),
        "beforePublicStateTaggedBytes":before,"ordinaryAfterPublicStateTaggedBytes":&after,
        "recordedAfterPublicStateTaggedBytes":state(replayable.execution.context.query.state.get_ref())?,
        "replayAfterPublicStateTaggedBytes":state(replay.context.state.get_ref())?,
        "stateUnchanged":before==after,"private91Preserved":true,"noWitnessOutputs":true,
        "supportedContextPreserved":true,"ordinaryInvocationGas":gas(&native.gas_cost),
        "recordedInvocationGas":gas(&replayable.execution.gas_cost),"officialReplayGas":gas(&replay.gas_cost),
        "officialVMVerifyReplayPassed":true,"publicOperationCount":ops.len(),
        "publicTranscript":serde_json::to_value(ops)?,"allPublicReadOperations":reads,
        "changedReadRefused":is_read});
    Ok(CaseOutcome {
        ordinary: native.context,
        recorded: replayable.execution.context,
        observation,
        changed_read_refused: is_read,
    })
}

#[inline(never)]
fn run_reset(
    contract: &contract::Contract<()>,
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
) -> Result<CaseOutcome> {
    ensure!(
        case.input.is_none(),
        "reset_to_default has no authored argument"
    );
    execute_case(
        ordinary,
        recorded,
        case,
        |context| contract.reset_to_default(context),
        |context| contract.recording.reset_to_default(context),
        check_unit,
    )
}

#[inline(never)]
fn run_head(
    contract: &contract::Contract<()>,
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
) -> Result<CaseOutcome> {
    ensure!(case.input.is_none(), "head has no authored argument");
    execute_case(
        ordinary,
        recorded,
        case,
        |context| contract.head(context),
        |context| contract.recording.head(context),
        check_head,
    )
}

#[inline(never)]
fn run_is_empty(
    contract: &contract::Contract<()>,
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
) -> Result<CaseOutcome> {
    ensure!(case.input.is_none(), "is_empty has no authored argument");
    execute_case(
        ordinary,
        recorded,
        case,
        |context| contract.is_empty(context),
        |context| contract.recording.is_empty(context),
        check_boolean,
    )
}

#[inline(never)]
fn run_length(
    contract: &contract::Contract<()>,
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
) -> Result<CaseOutcome> {
    ensure!(case.input.is_none(), "length has no authored argument");
    execute_case(
        ordinary,
        recorded,
        case,
        |context| contract.length(context),
        |context| contract.recording.length(context),
        check_length,
    )
}

#[inline(never)]
fn run_pop(
    contract: &contract::Contract<()>,
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
) -> Result<CaseOutcome> {
    ensure!(case.input.is_none(), "pop_front has no authored argument");
    execute_case(
        ordinary,
        recorded,
        case,
        |context| contract.pop_front(context),
        |context| contract.recording.pop_front(context),
        check_unit,
    )
}

#[inline(never)]
fn run_push(
    contract: &contract::Contract<()>,
    ordinary: Context,
    recorded: Context,
    case: &CaseSpec,
) -> Result<CaseOutcome> {
    let value = case
        .input
        .as_ref()
        .ok_or_else(|| anyhow::anyhow!("push_front requires its authored Field"))?;
    execute_case(
        ordinary,
        recorded,
        case,
        |context| contract.push_front(context, value.clone()),
        |context| contract.recording.push_front(context, value.clone()),
        check_unit,
    )
}

// These exact28 literal rows preserve the accepted source sequence. Metadata
// construction has no CircuitContext, VM or native circuit invocation.
#[inline(never)]
fn scenarios() -> Result<Vec<CaseSpec>> {
    Ok(vec![
        CaseSpec {
            id: "constructor-empty",
            method: Method::IsEmpty,
            input: None,
            expected: Expected::Boolean(true),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "constructor-length-zero",
            method: Method::Length,
            input: None,
            expected: Expected::Length(Cardinality::new(0)?),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "constructor-head-none",
            method: Method::Head,
            input: None,
            expected: Expected::Head(None),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "push-zero",
            method: Method::Push,
            input: Some(Field::from(0u64)),
            expected: Expected::Unit,
            values: vec![Field::from(0u64)],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "singleton-head-zero",
            method: Method::Head,
            input: None,
            expected: Expected::Head(Some(Field::from(0u64))),
            values: vec![Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "singleton-length-one",
            method: Method::Length,
            input: None,
            expected: Expected::Length(Cardinality::new(1)?),
            values: vec![Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "singleton-not-empty",
            method: Method::IsEmpty,
            input: None,
            expected: Expected::Boolean(false),
            values: vec![Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "push-one",
            method: Method::Push,
            input: Some(Field::from(1u64)),
            expected: Expected::Unit,
            values: vec![Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "lifo-head-one",
            method: Method::Head,
            input: None,
            expected: Expected::Head(Some(Field::from(1u64))),
            values: vec![Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "two-length",
            method: Method::Length,
            input: None,
            expected: Expected::Length(Cardinality::new(2)?),
            values: vec![Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "push-duplicate-one",
            method: Method::Push,
            input: Some(Field::from(1u64)),
            expected: Expected::Unit,
            values: vec![Field::from(1u64), Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "duplicates-increase-length",
            method: Method::Length,
            input: None,
            expected: Expected::Length(Cardinality::new(3)?),
            values: vec![Field::from(1u64), Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "duplicate-head-one",
            method: Method::Head,
            input: None,
            expected: Expected::Head(Some(Field::from(1u64))),
            values: vec![Field::from(1u64), Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "pop-duplicate",
            method: Method::Pop,
            input: None,
            expected: Expected::Unit,
            values: vec![Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "duplicate-tail-head-still-one",
            method: Method::Head,
            input: None,
            expected: Expected::Head(Some(Field::from(1u64))),
            values: vec![Field::from(1u64), Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "pop-one",
            method: Method::Pop,
            input: None,
            expected: Expected::Unit,
            values: vec![Field::from(0u64)],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "previous-head-restored",
            method: Method::Head,
            input: None,
            expected: Expected::Head(Some(Field::from(0u64))),
            values: vec![Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "after-two-pops-length-one",
            method: Method::Length,
            input: None,
            expected: Expected::Length(Cardinality::new(1)?),
            values: vec![Field::from(0u64)],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "pop-last",
            method: Method::Pop,
            input: None,
            expected: Expected::Unit,
            values: vec![],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "after-pop-empty",
            method: Method::IsEmpty,
            input: None,
            expected: Expected::Boolean(true),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "after-pop-head-none",
            method: Method::Head,
            input: None,
            expected: Expected::Head(None),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "push-wide",
            method: Method::Push,
            input: Some(wide()),
            expected: Expected::Unit,
            values: vec![wide()],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "wide-head",
            method: Method::Head,
            input: None,
            expected: Expected::Head(Some(wide())),
            values: vec![wide()],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "reset-populated",
            method: Method::Reset,
            input: None,
            expected: Expected::Unit,
            values: vec![],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "reset-already-empty",
            method: Method::Reset,
            input: None,
            expected: Expected::Unit,
            values: vec![],
            raw_state_unchanged: false,
        },
        CaseSpec {
            id: "reset-length-zero",
            method: Method::Length,
            input: None,
            expected: Expected::Length(Cardinality::new(0)?),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "reset-head-none",
            method: Method::Head,
            input: None,
            expected: Expected::Head(None),
            values: vec![],
            raw_state_unchanged: true,
        },
        CaseSpec {
            id: "final-empty",
            method: Method::IsEmpty,
            input: None,
            expected: Expected::Boolean(true),
            values: vec![],
            raw_state_unchanged: true,
        },
    ])
}

#[inline(never)]
fn run() -> Result<Value> {
    authenticate_fixture()?;
    let contract = contract::Contract::default();
    let mut ordinary = fresh()?;
    let mut recorded = fresh()?;
    let initial = state(ordinary.query.state.get_ref())?;
    ensure!(
        initial == state(recorded.query.state.get_ref())?,
        "independent constructor states"
    );
    ensure!(
        ordered_values(&ordinary)?.is_empty() && ordered_values(&recorded)?.is_empty(),
        "both actual initial ordered Lists are empty"
    );
    let mut observations = Vec::new();
    let mut changed_read_refusals = 0usize;
    let cases = scenarios()?;
    ensure!(
        cases.len() == 28,
        "exact unchanged twenty-eight authored cases"
    );
    for case in &cases {
        let outcome = (case.method.runner())(&contract, ordinary, recorded, case)?;
        ordinary = outcome.ordinary;
        recorded = outcome.recorded;
        changed_read_refusals += usize::from(outcome.changed_read_refused);
        observations.push(outcome.observation);
    }
    ensure!(
        ordered_values(&ordinary)?.is_empty() && ordered_values(&recorded)?.is_empty(),
        "entire scenario returns to the semantic empty List"
    );
    ensure!(
        state(ordinary.query.state.get_ref())? == state(recorded.query.state.get_ref())?,
        "complete final route states agree; no constructor/reset raw equality assumption"
    );
    ensure!(
        observations.len() == 28,
        "finite twenty-eight-step authored scenario"
    );
    ensure!(
        changed_read_refusals > 0
            && changed_read_refusals
                == observations
                    .iter()
                    .filter(|row| row["changedReadRefused"] == true)
                    .count(),
        "all actual read calls exercised refusal"
    );
    Ok(
        json!({"schema":"original-list-six-export-native-recorded-replay/v1","qualified":false,
        "fixtureBytes":1130,"fixtureSHA256":"02284078c3f50d020e1f5081c87e178d7c818494bdc2cd8a3784095325bca899",
        "exportMethods":["reset_to_default","head","is_empty","length","pop_front","push_front"],
        "authoredScenarioSteps":observations.len(),"ordinaryInvocationCount":observations.len(),"recordedInvocationCount":observations.len(),
        "combinedOrdinaryRecordedInvocationCount":2 * observations.len(),"officialVMReplayCalls":observations.len(),
        "changedReadRefusals":changed_read_refusals,"observations":observations,
        "wideFieldDecimal":"340282366920938463463374607431768211457","nonClonePrivate91":true,
        "semanticScenarioStateReset":true,"scenarioInitialFinalRawStateEqualityClaimed":false,
        "initialPublicStateTaggedBytes":initial,
        "ordinaryFinalPublicStateTaggedBytes":state(ordinary.query.state.get_ref())?,
        "recordedFinalPublicStateTaggedBytes":state(recorded.query.state.get_ref())?,
        "emptyPopCalled":false,"rawNonePayloadEqualityClaimed":false,
        "ordinaryOperationStreamCaptured":false,"observedWrapperExecuted":false,
        "optionalProofDataHelperExecuted":false,"wholeOriginalThirteenAssertionBodyRerun":false,
        "proofOrParameterOrKeygenOrTransactionExecuted":false,"globalNewUniqueCaseCredit":0}),
    )
}

#[test]
fn all_six_exports_twenty_eight_calls_ordinary_recorded_replay_and_read_refusals() -> Result<()> {
    let observation = run()?;
    let encoded = serde_json::to_string(&observation)?;
    ensure!(
        encoded.len() <= 8 * 1024 * 1024,
        "bounded complete public observation"
    );
    println!("ORIGINAL_LIST_FIELD_SIX_NATIVE_PUBLIC_OBSERVATION {encoded}");
    Ok(())
}
