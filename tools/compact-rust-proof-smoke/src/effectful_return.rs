// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//   http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Prove both selected branches of the declared current typed effectful return companion.
//! Original source/IR and all branch/state/private/transcript assertions stay separate.
use super::effectful_scenario::ChooseScenario;
use super::*;
use compact_rust_effectful_return_oracle_fixture::ledger_contract as contract;
use midnight_compact_runtime::CompactError;
use midnight_compact_runtime::context::{CircuitContext, CircuitResult};
use midnight_compact_runtime::ledger::ContractAddress;

struct Mark;
impl contract::Witnesses<u64> for Mark {
    fn mark(&self, context: WitnessContext<'_, u64, contract::LedgerView<'_>>) -> (u64, Field) {
        (*context.private_state + 1, Field::from(77_u64))
    }
}

struct Scenario;
impl ChooseScenario for Scenario {
    fn initial_context() -> Result<CircuitContext<u64>, CompactError> {
        Ok(contract::initial_state(ConstructorContext::new(0_u64))?
            .into_circuit_context(ContractAddress::default()))
    }
    fn native(
        context: CircuitContext<u64>,
        next: Field,
    ) -> Result<CircuitResult<u64, Field>, CompactError> {
        contract::choose(context, &Mark, next)
    }
    fn recorded(
        context: CircuitContext<u64>,
        next: Field,
    ) -> Result<RecordedCircuitResult<u64, Field>, CompactError> {
        contract::recorded::choose(context, &Mark, next)
    }
    fn prepared(
        observed: &ObservedContractState,
        next: Field,
        verifier: VerifierKey,
    ) -> Result<ContractCallPrototype<DefaultDB>, Box<dyn Error>> {
        let contract = contract::Contract::from(Mark);
        let call = contract.recording().choose_call(observed, 0_u64, next)?;
        Ok(call.prepare(verifier, Fr::from(0_u64))?)
    }
}

pub(super) fn run(root: &Path, verify: bool) -> Result<(), Box<dyn Error>> {
    let retained_ir = include_str!(
        "../../compact-rust-backend/tests/current-typed-scenarios/effectful-return/compact-rust-ir.json"
    );
    counter_scenario::validate_ir(
        &std::fs::read(root.join("contract/compact-rust-ir.json"))?,
        retained_ir,
    )?;
    let descriptor_bytes = include_str!(
        "../../compact-rust-backend/tests/effectful-return-current-typed-ledger9-artifacts.json"
    );
    let descriptor: serde_json::Value = serde_json::from_str(descriptor_bytes)?;
    let artifacts: std::collections::BTreeMap<String, String> =
        serde_json::from_value(descriptor["artifacts"].clone())?;
    for (path, expected) in artifacts {
        let expected = super::current_readable_raw::expected_digest(
            "typed:effectful-return",
            descriptor_bytes.as_bytes(),
            &path,
            &expected,
        )?;
        let bytes = std::fs::read(root.join(&path))?;
        if hex::encode(midnight_base_crypto::hash::persistent_hash(&bytes).0) != expected {
            return Err(format!("effectful current source artifact differs: {path}").into());
        }
    }
    effectful_scenario::run::<Scenario>(root, verify)
}
