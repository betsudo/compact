// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

use crate::ir::*;
use crate::{RenderError, render_private_external_test_driver};
use std::collections::HashMap;

fn contract() -> Contract {
    crate::external_contract_calls::tests::contract()
}

fn compact(source: &str) -> String {
    source.chars().filter(|ch| !ch.is_whitespace()).collect()
}

#[test]
fn private_driver_keeps_every_public_renderer_closed() {
    let input = contract();
    for error in [
        crate::render(&input).err(),
        crate::render_with_capabilities(&input).err(),
        crate::render_with_proof_capabilities(&input, &serde_json::json!({})).err(),
        crate::render_with_standalone_proof_data(&input).err(),
    ] {
        assert!(matches!(
            error,
            Some(RenderError::UnsupportedExternalInvocation { .. })
        ));
    }
    let output = render_private_external_test_driver(&input, "caller").unwrap();
    assert!(output.capabilities.circuits.is_empty());
    let source = compact(&output.source);
    assert!(source.contains("structRemoteRenamed"));
    assert!(source.contains("traitPrivateExternalCalls<Private>"));
    assert!(source.contains("fncaller_private_recorded<"));
    assert!(source.contains("PRIVATE_SOURCE_CIRCUIT:&str=\"caller\""));
    assert!(source.contains("external_provider.call_0(\"transfer\","));
    assert!(source.contains("try_external_call_metered"));
    assert!(!source.contains("kernel_claim_contract_call("));
    assert!(!source.contains("expected_selector"));
    syn::parse_file(&output.source).unwrap();
}

#[test]
fn private_driver_does_not_hide_duplicates_dead_circuits_or_bad_siblings() {
    let mut duplicate = contract();
    duplicate.circuits.push(PureCircuit {
        source: None,
        name: "caller".into(),
        internal: false,
        parameters: vec![],
        result: Type::Unit,
        body: Expr::Unit,
    });
    assert!(matches!(
        render_private_external_test_driver(&duplicate, "caller"),
        Err(RenderError::DuplicateCircuit(_))
    ));
    let mut extra = contract();
    let mut dead = extra.stateful_circuits[0].clone();
    dead.name = "dead".into();
    extra.stateful_circuits.push(dead);
    assert!(render_private_external_test_driver(&extra, "caller").is_err());
    let mut outside = contract();
    let caller = &outside.stateful_circuits[0];
    let StateReturn::Expression { value } = &caller.return_value else {
        panic!("fixture")
    };
    outside.circuits.push(PureCircuit {
        source: None,
        name: "unused_external".into(),
        internal: true,
        parameters: caller.parameters.clone(),
        result: caller.result.clone(),
        body: value.clone(),
    });
    assert!(matches!(
        render_private_external_test_driver(&outside, "caller"),
        Err(RenderError::UnsupportedExternalInvocation { .. })
    ));
    let mut bad_sibling = contract();
    let StateReturn::Expression {
        value: Expr::ExternalContractCall { declaration, .. },
    } = &mut bad_sibling.stateful_circuits[0].return_value
    else {
        panic!("fixture")
    };
    declaration.circuits[1].name = declaration.circuits[0].name.clone();
    assert!(render_private_external_test_driver(&bad_sibling, "caller").is_err());
    assert!(render_private_external_test_driver(&contract(), "other").is_err());
}

#[test]
fn private_provider_retains_full_types_aliases_nominal_receiver_and_raw_selector() {
    let mut input = contract();
    let value = Type::Struct {
        name: "Packet$Field$2".into(),
        fields: vec![StructField {
            name: "values".into(),
            ty: Type::Vector {
                length: 2,
                element: Box::new(Type::Field),
            },
        }],
    };
    input.type_aliases.push(TypeAlias {
        source: None,
        name: "PacketAlias".into(),
        ty: value.clone(),
    });
    let caller = &mut input.stateful_circuits[0];
    caller.parameters[1].ty = value.clone();
    caller.result = value.clone();
    let StateReturn::Expression {
        value:
            Expr::ExternalContractCall {
                declaration,
                circuit,
                ..
            },
    } = &mut caller.return_value
    else {
        panic!("fixture")
    };
    *circuit = "type$raw".into();
    declaration.circuits[0].name = circuit.clone();
    declaration.circuits[0].parameter_types = vec![value.clone()];
    declaration.circuits[0].result_type = value;
    let output = render_private_external_test_driver(&input, "caller").unwrap();
    let source = compact(&output.source);
    assert!(source.contains("pubtypePacketAlias="));
    assert!(source.contains("structPacket_Field_2"));
    let file = syn::parse_file(&output.source).unwrap();
    let syn::Item::Mod(ledger) = file
        .items
        .iter()
        .find(|item| {
            matches!(item,
        syn::Item::Mod(module) if module.ident == "ledger_contract")
        })
        .unwrap()
    else {
        panic!("ledger")
    };
    let syn::Item::Mod(recorded) = ledger
        .content
        .as_ref()
        .unwrap()
        .1
        .iter()
        .find(|item| {
            matches!(item,
        syn::Item::Mod(module) if module.ident == "recorded")
        })
        .unwrap()
    else {
        panic!("recorded")
    };
    let items = &recorded.content.as_ref().unwrap().1;
    let syn::Item::Trait(provider) = items
        .iter()
        .find(|item| {
            matches!(item,
        syn::Item::Trait(provider) if provider.ident == "PrivateExternalCalls")
        })
        .unwrap()
    else {
        panic!("provider")
    };
    let method = provider
        .items
        .iter()
        .find_map(|item| match item {
            syn::TraitItem::Fn(method) if method.sig.ident == "call_0" => Some(method),
            _ => None,
        })
        .unwrap();
    let nominal = |ty: &syn::Type, expected: &str| {
        let syn::Type::Path(path) = ty else {
            panic!("nominal source carrier")
        };
        assert!(path.qself.is_none() && path.path.leading_colon.is_none());
        assert!(
            path.path
                .segments
                .iter()
                .all(|part| matches!(part.arguments, syn::PathArguments::None))
        );
        let names: Vec<_> = path
            .path
            .segments
            .iter()
            .map(|part| part.ident.to_string())
            .collect();
        if names == [expected] {
            // A shortened carrier must resolve to the exact same source type.
            use quote::ToTokens;
            let imported: syn::ItemUse =
                syn::parse_str(&format!("use crate::types::{expected};")).unwrap();
            assert!(items.iter().any(|item| matches!(item, syn::Item::Use(item)
                if item.to_token_stream().to_string() == imported.to_token_stream().to_string())));
        } else {
            assert_eq!(names, ["crate", "types", expected]);
        }
    };
    let parameter = |name: &str| {
        method.sig.inputs.iter().find_map(|argument| match argument {
        syn::FnArg::Typed(argument) if matches!(argument.pat.as_ref(), syn::Pat::Ident(pattern) if pattern.ident == name) => Some(argument.ty.as_ref()),
        _ => None,
    }).unwrap()
    };
    nominal(parameter("receiver"), "RemoteRenamed");
    nominal(parameter("argument_0"), "Packet_Field_2");
    let syn::ReturnType::Type(_, output) = &method.sig.output else {
        panic!("provider output")
    };
    let syn::Type::Path(result) = output.as_ref() else {
        panic!("Result")
    };
    let result = result.path.segments.last().unwrap();
    assert_eq!(result.ident, "Result");
    let syn::PathArguments::AngleBracketed(arguments) = &result.arguments else {
        panic!("Result arguments")
    };
    let syn::GenericArgument::Type(syn::Type::Path(outcome)) = arguments.args.first().unwrap()
    else {
        panic!("checked outcome")
    };
    let outcome = outcome.path.segments.last().unwrap();
    assert_eq!(outcome.ident, "ObservedExternalCallOutcome");
    let syn::PathArguments::AngleBracketed(arguments) = &outcome.arguments else {
        panic!("outcome arguments")
    };
    let syn::GenericArgument::Type(result) = arguments.args.last().unwrap() else {
        panic!("result carrier")
    };
    nominal(result, "Packet_Field_2");
    assert!(source.contains("external_provider.call_0(\"type$raw\","));
    assert!(!source.contains("transfer\""));
}

#[test]
fn private_external_call_stays_inside_the_selected_branch() {
    let mut input = contract();
    let caller = &mut input.stateful_circuits[0];
    caller.parameters.push(Parameter {
        name: "take".into(),
        ty: Type::Boolean,
    });
    let StateReturn::Expression { value } = &caller.return_value else {
        panic!("fixture")
    };
    caller.return_value = StateReturn::Expression {
        value: Expr::If {
            condition: Box::new(Expr::Parameter {
                name: "take".into(),
            }),
            then: Box::new(value.clone()),
            otherwise: Box::new(Expr::Parameter {
                name: "amount".into(),
            }),
        },
    };
    let output = render_private_external_test_driver(&input, "caller").unwrap();
    let file = syn::parse_file(&output.source).unwrap();
    let syn::Item::Mod(ledger) = file
        .items
        .iter()
        .find(|item| {
            matches!(item,
        syn::Item::Mod(module) if module.ident == "ledger_contract")
        })
        .unwrap()
    else {
        panic!("ledger")
    };
    let syn::Item::Mod(recorded) = ledger
        .content
        .as_ref()
        .unwrap()
        .1
        .iter()
        .find(|item| {
            matches!(item,
        syn::Item::Mod(module) if module.ident == "recorded")
        })
        .unwrap()
    else {
        panic!("recorded")
    };
    let syn::Item::Fn(function) = recorded
        .content
        .as_ref()
        .unwrap()
        .1
        .iter()
        .find(|item| {
            matches!(item,
        syn::Item::Fn(function) if function.sig.ident == "caller_private_recorded")
        })
        .unwrap()
    else {
        panic!("function")
    };
    let branch = function
        .block
        .stmts
        .iter()
        .find_map(|statement| {
            let syn::Stmt::Local(local) = statement else {
                return None;
            };
            let syn::Expr::If(branch) = local.init.as_ref()?.expr.as_ref() else {
                return None;
            };
            Some(branch)
        })
        .expect("source branch remains an execution branch");
    use quote::ToTokens;
    assert!(
        branch
            .then_branch
            .to_token_stream()
            .to_string()
            .contains("call_0")
    );
    assert!(
        !branch
            .else_branch
            .as_ref()
            .unwrap()
            .1
            .to_token_stream()
            .to_string()
            .contains("call_0")
    );
}

#[test]
fn receiver_then_argument_are_recorded_once_before_call_and_post_call_payment() {
    let mut input = contract();
    let reference = input.stateful_circuits[0].parameters[0].ty.clone();
    input.witnesses = vec![
        WitnessDeclaration {
            source: None,
            name: "read_receiver".into(),
            parameters: vec![],
            result: reference,
        },
        WitnessDeclaration {
            source: None,
            name: "read_amount".into(),
            parameters: vec![],
            result: Type::Field,
        },
    ];
    input.ledger_fields.push(LedgerField {
        id: "payments".into(),
        index: 0,
        path: vec![],
        source: None,
        declaration: LedgerFieldKind::Counter,
    });
    let caller = &mut input.stateful_circuits[0];
    let StateReturn::Expression { value } = &mut caller.return_value else {
        panic!("fixture")
    };
    let Expr::ExternalContractCall {
        receiver,
        arguments,
        ..
    } = value
    else {
        panic!("fixture")
    };
    **receiver = Expr::WitnessCall {
        name: "read_receiver".into(),
        arguments: vec![],
    };
    arguments[0] = Expr::WitnessCall {
        name: "read_amount".into(),
        arguments: vec![],
    };
    let value = value.clone();
    caller.return_value = StateReturn::Effectful {
        body: ReturnPlan::Let {
            bindings: vec![LocalBinding {
                name: "remaining".into(),
                ty: Type::Field,
                value,
            }],
            result: Box::new(ReturnPlan::Sequence {
                actions: vec![StateAction::CounterIncrement {
                    field: "payments".into(),
                    index: 0,
                    amount: CounterAmount::Literal { value: 1 },
                }],
                result: Box::new(ReturnPlan::Value {
                    value: Expr::Parameter {
                        name: "remaining".into(),
                    },
                }),
            }),
        },
    };
    let output = render_private_external_test_driver(&input, "caller").unwrap();
    let source = compact(&output.source);
    let positions: Vec<_> = [
        "witnesses.read_receiver(",
        "witnesses.read_amount(",
        "external_provider.call_0(",
        ".record_increment(",
    ]
    .into_iter()
    .map(|needle| {
        assert_eq!(
            source.matches(needle).count(),
            1,
            "exactly one ordered {needle}"
        );
        source.find(needle).unwrap()
    })
    .collect();
    assert!(positions.windows(2).all(|pair| pair[0] < pair[1]));
    assert!(source.contains("structLedgerView"));
    assert!(source.contains("pubmodledger_slots"));
    assert!(source.contains("fninitial_state"));
}

#[test]
fn private_source_registry_rejects_same_typed_argument_substitution() {
    use super::super::{
        declarations::Declarations, lower, model::Operation, type_environment::TypeEnvironment,
        validate,
    };
    let mut input = contract();
    input.stateful_circuits[0].parameters.push(Parameter {
        name: "decoy_amount".into(),
        ty: Type::Field,
    });
    let caller = &input.stateful_circuits[0];
    let ledger = HashMap::new();
    let witnesses = HashMap::new();
    let pure = HashMap::new();
    let circuits = HashMap::from([(caller.name.as_str(), caller)]);
    let types =
        TypeEnvironment::from_sources_observed(caller, &ledger, &witnesses, &pure, &circuits, None)
            .unwrap();
    let declarations = Declarations::with_calls(&ledger, &witnesses, &pure, &circuits)
        .with_type_environment(types)
        .with_root(caller);
    let mut lowered =
        lower::lower_private_external(caller, &declarations, &pure, &circuits).unwrap();
    let decoy = lowered.plan.parameters[2].clone();
    let operation = lowered
        .plan
        .body
        .bindings
        .iter_mut()
        .find_map(|binding| match &mut binding.operation {
            Operation::ExternalCall { arguments, .. } => Some(arguments),
            _ => None,
        })
        .unwrap();
    operation[0] = decoy;
    let declarations = declarations
        .with_certificates(lowered.certificates, &pure)
        .unwrap()
        .with_vector_projections(lowered.vector_projections)
        .with_external_sites(lowered.external_sites);
    assert!(validate::check(lowered.plan, declarations).is_err());
}

/// An explicitly selected unit-test driver, not a compiler/public CLI option.
/// The input is a real frontend IR artifact and all support comes from that IR.
#[test]
#[ignore = "private source-bound artifact emitter; requires explicit input and output paths"]
fn emit_private_external_artifact_from_ir() {
    let input = std::env::var_os("COMPACT_PRIVATE_EXTERNAL_IR").expect("explicit IR input path");
    let output = std::env::var_os("COMPACT_PRIVATE_EXTERNAL_OUTPUT")
        .expect("explicit generated output path");
    let name =
        std::env::var("COMPACT_PRIVATE_EXTERNAL_CIRCUIT").expect("actual Compact source circuit");
    let contract: Contract = serde_json::from_slice(&std::fs::read(input).unwrap()).unwrap();
    let rendered = render_private_external_test_driver(&contract, &name).unwrap();
    assert!(rendered.capabilities.circuits.is_empty());
    std::fs::write(output, rendered.source).unwrap();
}
