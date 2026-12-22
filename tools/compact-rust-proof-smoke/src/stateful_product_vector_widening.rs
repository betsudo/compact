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

//! Complete Stateful product Vector helper SDK, three selected proofs and separate strict transactions.
use super::{local_v3_application as v3, positional_transaction, *};
use crate::stateful_product_vector_fixture::{ledger_contract as c, ledger_slots as slots};
use midnight_compact_runtime::{BoundedUint, Field, FixedVector};
use midnight_transient_crypto::proofs::{Proof, ProverKey, Zkir};
use midnight_zkir_v3::IrSource as IrSourceV3;
const IR: &[u8] = include_bytes!(
    "../../compact-rust-backend/tests/stateful_product_vector_widening/goldens/proofs/source-ir.json"
);
const PROGRAMS: &[(&str, &[u8])] = &[
    (
        "program-0.json",
        include_bytes!(
            "../../compact-rust-backend/tests/stateful_product_vector_widening/ledger9-goldens/proofs/checked-programs/program-0.json"
        ),
    ),
    (
        "program-1.json",
        include_bytes!(
            "../../compact-rust-backend/tests/stateful_product_vector_widening/ledger9-goldens/proofs/checked-programs/program-1.json"
        ),
    ),
];
const ARTIFACTS: &str = include_str!(
    "../../compact-rust-backend/tests/stateful_product_vector_widening/ledger9-goldens/proofs/artifacts.json"
);

type InputProducts = FixedVector<(BoundedUint<255>, BoundedUint<65535>), 2>;
type ResultProducts = FixedVector<(BoundedUint<65535>, BoundedUint<4294967295>), 2>;
fn input(values: [(u128, u128); 2]) -> InputProducts {
    FixedVector::new(values.map(|(left, right)| {
        (
            BoundedUint::new(left).unwrap(),
            BoundedUint::new(right).unwrap(),
        )
    }))
}
fn result_vector(values: [(u128, u128); 2]) -> ResultProducts {
    FixedVector::new(values.map(|(left, right)| {
        (
            BoundedUint::new(left).unwrap(),
            BoundedUint::new(right).unwrap(),
        )
    }))
}
fn field_result(values: [(u128, u128); 2]) -> FixedVector<(Field, Field), 2> {
    FixedVector::new(values.map(|(left, right)| (Field::from(left), Field::from(right))))
}
fn validate_bindings(root: &Path) -> Result<(), Box<dyn Error>> {
    if super::current_vector_family::validate(root, "stateful_product_vector_widening", "proofs")? {
        return Ok(());
    }
    if std::fs::read(root.join("contract/compact-rust-ir.json"))? != IR {
        return Err("stateful-product-vector complete IR bytes differ".into());
    }
    let directory = root.join("contract/checked-programs");
    let mut names = std::fs::read_dir(&directory)?
        .map(|row| row.map(|row| row.file_name()))
        .collect::<Result<Vec<_>, _>>()?;
    names.sort();
    let mut expected = PROGRAMS
        .iter()
        .map(|(name, _)| std::ffi::OsString::from(name))
        .collect::<Vec<_>>();
    expected.sort();
    if names != expected {
        return Err("stateful-product-vector complete Program membership differs".into());
    }
    for (name, bytes) in PROGRAMS {
        if std::fs::read(directory.join(name))? != *bytes {
            return Err("stateful-product-vector complete Program bytes differ".into());
        }
    }
    Ok(())
}

/// Observe every complete corpus export, including unselected or over-cap models.
/// Python binds the entire producer directory before and after this observation.
pub(super) fn inventory(root: &Path) -> Result<(), Box<dyn Error>> {
    let definitions: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../../compact-rust-backend/tests/stateful_product_vector_widening/sources.json"
    ))?;
    let mut rows = Vec::new();
    for source in definitions.as_array().ok_or("invalid source roster")? {
        let name = source["source"].as_str().ok_or("missing source name")?;
        super::current_vector_family::validate(
            &root.join(name),
            "stateful_product_vector_widening",
            name,
        )?;
        let entries = source["entries"].as_array().ok_or("missing exports")?;
        let proof_required = source["proof_required"]
            .as_bool()
            .ok_or("missing proof applicability")?;
        if !proof_required {
            if root.join(name).join("zkir").exists() {
                return Err("proof-not-applicable source acquired ZKIR".into());
            }
            for entry in entries {
                rows.push(serde_json::json!({"source":name,"circuit":entry,"k":null,
                    "proof_required":false,"selected_for_proof":false}));
            }
            continue;
        }
        let mut actual = std::fs::read_dir(root.join(name).join("zkir"))?
            .map(|row| row.map(|row| row.file_name()))
            .collect::<Result<Vec<_>, _>>()?;
        actual.sort();
        let mut expected = entries
            .iter()
            .map(|entry| {
                entry
                    .as_str()
                    .map(|entry| std::ffi::OsString::from(format!("{entry}.zkir")))
                    .ok_or("invalid export name")
            })
            .collect::<Result<Vec<_>, _>>()?;
        expected.sort();
        if actual != expected {
            return Err("complete model membership differs".into());
        }
        for entry in entries {
            let entry = entry.as_str().ok_or("invalid export name")?;
            let ir = IrSourceV3::load(BufReader::new(File::open(
                root.join(name).join(format!("zkir/{entry}.zkir")),
            )?))?;
            rows.push(
                serde_json::json!({"source":name,"circuit":entry,"k":ir.k(),"proof_required":true,
                "selected_for_proof":name == "proofs"}),
            );
        }
    }
    println!(
        "{}",
        serde_json::json!({"format":"compact-stateful-product-vector-model-inventory/v1",
        "circuits":rows,"proof_execution":false,"scope":"complete model observation, no key generation or all-source proof acceptance"})
    );
    Ok(())
}

/// Validate exact bindings and inspect selected tiny models before key generation.
pub(super) fn models(root: &Path) -> Result<(), Box<dyn Error>> {
    validate_bindings(root)?;
    let mut rows = Vec::new();
    for name in ["run", "run_field"] {
        let ir = IrSourceV3::load(BufReader::new(File::open(
            root.join(format!("zkir/{name}.zkir")),
        )?))?;
        let k = ir.k();
        rows.push(serde_json::json!({"circuit":name,"k":k}));
    }
    println!(
        "{}",
        serde_json::json!({"format":"compact-stateful-product-vector-models/v1","circuits":rows,
            "selected_for_proof":["run","run_field"],"unselected":[],"proof_execution":false})
    );
    if rows
        .iter()
        .any(|row| row["k"].as_u64().is_none_or(|k| k > 8))
    {
        return Err(
            "stateful-product-vector model exceeds tiny automatic k<=8; full roster retained above"
                .into(),
        );
    }
    Ok(())
}

pub(super) fn run(root: &Path) -> Result<(), Box<dyn Error>> {
    validate_bindings(root)?;
    let artifacts = if super::current_vector_family::selection()? {
        super::current_vector_family::artifacts("stateful_product_vector_widening", "proofs")?
    } else {
        ARTIFACTS
    };
    v3::validate_pinned_artifacts_current(
        root,
        artifacts,
        "family:stateful_product_vector_widening/proofs",
    )?;
    if root
        .join("stateful-product-vector-proof-result.json")
        .exists()
    {
        return Err("Stateful product Vector proof already exists".into());
    }
    let mut rows = Vec::new();
    for (index, (name, initial_seen, input_values, values, seen)) in [
        (
            "run",
            0_u64,
            [(3_u128, 31), (4, 41)],
            [(3_u128, 31), (4, 41)],
            1_u64,
        ),
        ("run", 1, [(3, 31), (4, 41)], [(4, 41), (3, 31)], 3),
        ("run_field", 0, [(3, 31), (4, 41)], [(3, 31), (4, 41)], 2),
    ]
    .into_iter()
    .enumerate()
    {
        let mut rng = StdRng::seed_from_u64(0x0177_0000 + index as u64);
        let initial = c::initial_state(ConstructorContext::new(7_u64), Field::from(initial_seen))?;
        let (ir, verifier, operation) = v3::operation(root, name, 8)?;
        let deploy = v3::deploy(
            initial.ledger_state.get_ref().clone(),
            name,
            operation,
            &mut rng,
        );
        let observed = ObservedContractState::new(
            deploy.address(),
            deploy.initial_state.clone(),
            Observation {
                transaction_hash: [0; 32],
                block_hash: [0; 32],
                block_height: 0,
            },
        );
        // Each complete generated API is exercised at its genuine Rust type.
        // Only the upstream prepared call is shared after typed comparisons.
        macro_rules! check_routes {
            ($entry:ident, $call:ident, $expected:expr) => {{
                let expected = $expected;
                let native = c::$entry(observed.circuit_context(7), input(input_values))?;
                let recorded = c::recorded::$entry(observed.circuit_context(7), input(input_values))?;
                let functional_native = c::functional::$entry::Program::new(input(input_values))
                    .execute_native(observed.circuit_context(7))?;
                let functional = c::functional::$entry::Program::new(input(input_values))
                    .execute_recorded(observed.circuit_context(7))?;
                for actual in [&native, &recorded.execution, &functional_native, &functional.execution] {
                    if actual.result != expected
                        || actual.context.private_state != 7
                        || actual.context.query.state != native.context.query.state
                        || actual.context.query.effects != native.context.query.effects
                        || actual.gas_cost != native.gas_cost
                        || !actual.private_transcript_outputs.is_empty()
                    {
                        return Err("Stateful product Vector four-route output/state/effects/private/gas mismatch".into());
                    }
                }
                if recorded.public.verify_ops() != functional.public.verify_ops()
                    || slots::seen.inspect(native.context.query.state.get_ref())? != Field::from(seen)
                {
                    return Err("Stateful product Vector recording or seen Cell differs".into());
                }
                let state = native.context.query.state.get_ref().clone();
                let prepared = positional_transaction::check_generated_trace(root, name, functional, AlignedValue::from(input(input_values)))?;
                let facade = c::Contract::default();
                let ordinary = facade.recording().$call(&observed, 7, input(input_values))?
                    .prepare(verifier.clone(), Fr::from(0_u64))?;
                if format!("{prepared:?}") != format!("{ordinary:?}") {
                    return Err("Stateful product Vector observed call differs from functional preparation".into());
                }
                (prepared, state)
            }};
        }
        let (prepared, state) = match name {
            "run" => check_routes!(run, run_call, result_vector(values)),
            "run_field" => check_routes!(run_field, run_field_call, field_result(values)),
            _ => return Err("unknown selected export".into()),
        };
        let stem = format!("stateful-product-vector-{index}");
        let mut reordered = values;
        reordered.swap(0, 1);
        let changed_output = if name == "run" {
            AlignedValue::from(result_vector(reordered))
        } else {
            AlignedValue::from(field_result(reordered))
        };
        let proof = prove(root, name, &stem, &prepared, &verifier, &ir, changed_output)?;
        positional_transaction::verify_separately(root, name, &stem)?;
        let transaction_proof_bytes =
            v3::apply(root, name, &stem, prepared, deploy, &state, &proof)?;
        let transaction_bytes =
            std::fs::metadata(root.join(format!("{stem}-transaction.bin")))?.len();
        rows.push(serde_json::json!({"circuit":name,"initial_seen":initial_seen,"input":input_values,"expected":values,"seen":seen,
            "result_type":if name == "run" {"Vector<2,[Uint<16>,Uint<32>]>"} else {"Vector<2,[Field,Field]>"},"witness_count":0,"proof_bytes":proof.0.len(),"transaction_bytes":transaction_bytes,
            "transaction_proof_bytes":transaction_proof_bytes,"transaction_proof_version":3,"positive_fee_dust_spends":1,"standalone_verified_separately":true,
            "standalone_proof":format!("stateful-product-vector-{index}.proof"),"applied_transaction":format!("stateful-product-vector-{index}-transaction.bin"),
            "transaction_proof_relationship":"independently proved","corrupt_proof_rejected":true,"changed_binding_rejected":true,
            "changed_result_rejected":true,"changed_result_same_geometry":true,"wrong_verifier_rejected":true,
            "strict_application":"default","replay_refusal":"IntentAlreadyExists","replay_unchanged":true}));
    }
    let result = serde_json::json!({"format":"compact-stateful-product-vector-proof/v2","status":"passed",
        "scope":"both complete product helper branch outcomes and Field export, fresh proofs and independently proved funded default-strict transactions",
        "constructor_execution_proved":false,"all_exports_proved":false,"selected_source_exports_proved":["run","run_field"],"unproved_selected_source_exports":[],"calls":rows});
    v3::write_new(
        root.join("stateful-product-vector-proof-result.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    println!("{result}");
    Ok(())
}
fn commitment(call: &ContractCallPrototype<DefaultDB>) -> Fr {
    let mut fields = Vec::new();
    call.input.value_only_field_repr(&mut fields);
    call.output.value_only_field_repr(&mut fields);
    transient_commit(&fields[..], call.communication_commitment_rand)
}

fn prove(
    root: &Path,
    name: &str,
    stem: &str,
    call: &ContractCallPrototype<DefaultDB>,
    verifier: &VerifierKey,
    ir: &IrSourceV3,
    changed_output: AlignedValue,
) -> Result<Proof, Box<dyn Error>> {
    let commitment = commitment(call);
    let preimage =
        match <ProofPreimage as ContractCallExt<DefaultDB>>::construct_proof(call, commitment) {
            ProofPreimageVersioned::V2(value) => value,
            _ => return Err("unexpected stateful-product-vector proof version".into()),
        };
    let pk: ProverKey<IrSourceV3> = tagged_deserialize(&mut BufReader::new(File::open(
        root.join(format!("keys/{name}.prover")),
    )?))?;
    let checked = preimage.check(ir)?;
    let params = MidnightDataProvider::new(FetchMode::Synchronous, OutputMode::Log, vec![])?;
    let (proof, inputs, skips) = futures_executor::block_on(ir.prove(
        ChaCha20Rng::from_rng(rand::rngs::OsRng)?,
        &params,
        pk,
        &preimage,
    ))?;
    if skips != checked
        || inputs.first() != Some(&preimage.binding_input)
        || inputs.get(1) != Some(&commitment)
    {
        return Err(
            "stateful-product-vector proof statement geometry differs from upstream binding/communication inputs"
                .into(),
        );
    }
    verifier.verify(&PARAMS_VERIFIER, &proof, inputs.iter().copied())?;
    if proof.0.is_empty() {
        return Err("stateful-product-vector proof is empty".into());
    }
    let mut corrupt = proof.clone();
    corrupt.0[0] ^= 1;
    if verifier
        .verify(&PARAMS_VERIFIER, &corrupt, inputs.iter().copied())
        .is_ok()
    {
        return Err("stateful-product-vector accepted corrupted proof bytes".into());
    }
    // A genuinely different source relation, not merely a second key for the same erased circuit.
    let other = if name == "run" { "run_field" } else { "run" };
    let wrong_path = root.join(format!("keys/{other}.verifier"));
    if std::fs::read(&wrong_path)? == std::fs::read(root.join(format!("keys/{name}.verifier")))? {
        return Err("wrong-verifier control has identical key bytes".into());
    }
    let wrong: VerifierKey = tagged_deserialize(&mut BufReader::new(File::open(wrong_path)?))?;
    if wrong
        .verify(&PARAMS_VERIFIER, &proof, inputs.iter().copied())
        .is_ok()
    {
        return Err("stateful-product-vector accepted wrong immutable verifier".into());
    }
    let mut changed_binding = inputs.clone();
    changed_binding[0] = if inputs[0] == Fr::from(0_u64) {
        Fr::from(1_u64)
    } else {
        Fr::from(0_u64)
    };
    if verifier
        .verify(&PARAMS_VERIFIER, &proof, changed_binding.into_iter())
        .is_ok()
    {
        return Err("stateful-product-vector proof accepted changed public binding".into());
    }
    // Bind a genuinely different public result through the exact upstream
    // communication commitment, rather than changing an arbitrary input slot.
    let mut changed_call = call.clone();
    changed_call.output = changed_output;
    if changed_call.output.alignment != call.output.alignment
        || changed_call.output.value.0.len() != call.output.value.0.len()
        || changed_call
            .output
            .value
            .0
            .iter()
            .zip(&call.output.value.0)
            .any(|(left, right)| left.0.len() != right.0.len())
    {
        return Err("changed stateful-product-vector result geometry differs".into());
    }
    let changed_commitment = self::commitment(&changed_call);
    if changed_commitment == commitment {
        return Err("changed result did not change commitment".into());
    }
    let mut changed_result = inputs.clone();
    changed_result[1] = changed_commitment;
    if verifier
        .verify(&PARAMS_VERIFIER, &proof, changed_result.into_iter())
        .is_ok()
    {
        return Err("stateful-product-vector proof accepted changed result commitment".into());
    }
    let changed_preimage = match <ProofPreimage as ContractCallExt<DefaultDB>>::construct_proof(
        &changed_call,
        changed_commitment,
    ) {
        ProofPreimageVersioned::V2(value) => value,
        _ => return Err("unexpected changed stateful-product-vector proof version".into()),
    };
    if changed_preimage.check(ir).is_ok() {
        return Err("stateful-product-vector IR accepted changed result".into());
    }
    v3::write_new(root.join(format!("{stem}.proof")), &proof.0)?;
    let mut bytes = Vec::new();
    tagged_serialize(preimage.as_ref(), &mut bytes)?;
    v3::write_new(root.join(format!("{stem}.preimage")), &bytes)?;
    bytes.clear();
    tagged_serialize(&inputs, &mut bytes)?;
    v3::write_new(root.join(format!("{stem}.inputs")), &bytes)?;
    println!(
        "{stem}: {}-byte proof verified; changed binding/result refused",
        proof.0.len()
    );
    Ok(proof)
}
