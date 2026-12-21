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
//! Original Coracle moves from explicit prior states, not funded game starts.
// Current CI consumes the declared typed companion. Historical fixture IR and
// original application assertions remain separate; this is a new source epoch.
use super::coracle_guess_support as support;
use super::local_v3_application as v3;
use super::positional_transaction::{check_generated_trace, check_transaction, make_deploy};
use super::*;
use compact_rust_test_center_coracle_fixture::{
    ledger_contract as c, ledger_slots as slots, types,
};
#[cfg(test)]
fn validate_ir(bytes: &[u8]) -> Result<(), Box<dyn Error>> {
    let expected: serde_json::Value =
        serde_json::from_str(compact_rust_test_center_coracle_fixture::RETAINED_IR)?;
    let actual: serde_json::Value = serde_json::from_slice(bytes)?;
    if expected != actual {
        return Err("original full Coracle source/proof IR mismatch".into());
    }
    Ok(())
}

fn validate_current_ir(bytes: &[u8]) -> Result<(), Box<dyn Error>> {
    counter_scenario::validate_ir(
        bytes,
        include_str!(
            "../../compact-rust-backend/tests/current-typed-scenarios/coracle/compact-rust-ir.json"
        ),
    )
}

pub(super) fn run(root: &Path) -> Result<(), Box<dyn Error>> {
    validate_current_ir(&std::fs::read(root.join("contract/compact-rust-ir.json"))?)?;
    v3::validate_pinned_artifacts_current(
        root,
        include_str!(
            "../../compact-rust-backend/tests/coracle-guess-current-typed-ledger9-artifacts.json"
        ),
        "typed:coracle-guess",
    )?;
    for (i, red) in [true, false].into_iter().enumerate() {
        let settings = support::Settings {
            red,
            ..Default::default()
        };
        let seeded = support::seeded(&settings)?;
        let private = seeded.private_state.clone();
        let mut rng = StdRng::seed_from_u64(0x0193_0000 + i as u64);
        let deploy = make_deploy(
            root,
            "guess",
            seeded.query.state.get_ref().clone(),
            &mut rng,
        )?;
        let address = deploy.address();
        let observed = ObservedContractState::new(
            address,
            deploy.initial_state.clone(),
            Observation {
                transaction_hash: [0; 32],
                block_hash: [0; 32],
                block_height: 0,
            },
        );
        let position = Field::from(if red { 4u64 } else { 9u64 });
        let native = c::guess(
            observed.circuit_context(private.clone()),
            &support::Witness::new(settings.clone()),
            position,
        )?;
        let witness = support::Witness::new(settings.clone());
        let recorded = c::recorded::guess(
            observed.circuit_context(private.clone()),
            &witness,
            position,
        )?;
        if native.gas_cost != recorded.execution.gas_cost
            || native.context.private_state != recorded.execution.context.private_state
            || native.private_transcript_outputs != recorded.execution.private_transcript_outputs
            || native.context.query.state != recorded.execution.context.query.state
            || native.context.query.effects != recorded.execution.context.query.effects
            || recorded.execution.private_transcript_outputs.len() != 3
            || *witness.calls.borrow() != ["secret", "secret", "board"]
        {
            return Err("original Coracle guess native/recorded mismatch".into());
        }
        let expected = native.context.query.state.get_ref().clone();
        let manual = check_generated_trace(root, "guess", recorded, position)?;
        let verifier = v3::read_verifier(root, "guess")?;
        let generated = c::Contract::from(support::Witness::new(settings.clone()));
        let prepared = generated
            .recording()
            .guess_call(&observed, private.clone(), position)?
            .prepare(verifier, Fr::from(0u64))?;
        if format!("{manual:?}") != format!("{prepared:?}") {
            return Err("original Coracle typed/direct call differs".into());
        }
        check_transaction(root, "guess", deploy, prepared, &mut rng, |state| {
            let guessed = slots::last_guess.inspect(state.data.get_ref())?;
            if state.data.get_ref() != &expected
                || !guessed.is_some
                || guessed.value != position
                || slots::state.inspect(state.data.get_ref())?
                    != if red {
                        types::State::blue_turn
                    } else {
                        types::State::red_turn
                    }
            {
                return Err("applied Coracle guess/turn differs".into());
            }
            let applied = ObservedContractState::new(
                address,
                state.clone(),
                Observation {
                    transaction_hash: [0; 32],
                    block_hash: [0; 32],
                    block_height: 0,
                },
            );
            let repeated = c::recorded::guess(
                applied.circuit_context(private.clone()),
                &support::Witness::new(settings.clone()),
                position,
            )
            .err()
            .ok_or("repeated same-color move unexpectedly succeeded")?;
            let expected = if red {
                "Not Red's turn"
            } else {
                "Not Blue's turn"
            };
            if !repeated.to_string().contains(expected) {
                return Err("applied Coracle turn guard differs".into());
            }
            Ok(())
        })?;
        println!(
            "original Coracle.guess red={red} passed funded default-strict application and the applied-state repeated-turn refusal from an explicit prior-state fixture"
        );
    }
    Ok(())
}

#[cfg(test)]
mod source_pairing_tests {
    use super::*;
    #[test]
    fn rejects_mismatched_source_before_keys() {
        let source = compact_rust_test_center_coracle_fixture::RETAINED_IR;
        validate_ir(source.as_bytes()).unwrap();
        let mut altered: serde_json::Value = serde_json::from_str(source).unwrap();
        altered["stateful_circuits"][0]["name"] = "different".into();
        assert!(validate_ir(&serde_json::to_vec(&altered).unwrap()).is_err());
        // Historical guess dependency projection is not the complete source artifact.
        assert!(
            validate_ir(include_bytes!(
                "../../compact-rust-backend/tests/coracle-guess-schema20-ir.json"
            ))
            .is_err()
        );
    }
}

#[cfg(test)]
mod current_source_pairing_tests {
    use super::*;
    #[test]
    fn current_pair_accepts_only_complete_current_ir() {
        let current = include_bytes!(
            "../../compact-rust-backend/tests/current-typed-scenarios/coracle/compact-rust-ir.json"
        );
        validate_current_ir(current).unwrap();
        assert!(
            validate_current_ir(compact_rust_test_center_coracle_fixture::RETAINED_IR.as_bytes())
                .is_err()
        );
        let mut changed: serde_json::Value = serde_json::from_slice(current).unwrap();
        changed["stateful_circuits"][0]["name"] = "changed-current".into();
        assert!(validate_current_ir(&serde_json::to_vec(&changed).unwrap()).is_err());
    }
}
