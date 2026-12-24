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

use super::*;
use crate::ir::*;

fn reference(name: &str) -> Type {
    Type::Struct {
        name: name.into(),
        fields: vec![StructField {
            name: "bytes".into(),
            ty: Type::Bytes { length: 32 },
        }],
    }
}
fn declaration() -> ExternalContractDeclaration {
    ExternalContractDeclaration {
        name: "Remote$Interface".into(),
        reference_type: reference("RemoteRenamed"),
        circuits: ["transfer", "decoy"]
            .into_iter()
            .map(|name| ExternalContractCircuit {
                name: name.into(),
                declared_pure: false,
                parameter_types: vec![Type::Field],
                result_type: Type::Field,
            })
            .collect(),
    }
}
fn call() -> Expr {
    Expr::ExternalContractCall {
        receiver: Box::new(Expr::Parameter {
            name: "receiver".into(),
        }),
        declaration: declaration(),
        circuit: "transfer".into(),
        arguments: vec![Expr::Parameter {
            name: "amount".into(),
        }],
    }
}
pub(crate) fn contract() -> Contract {
    Contract {
        schema_version: EXPERIMENTAL_EXTERNAL_CALL_SCHEMA_VERSION,
        type_aliases: vec![],
        ledger_fields: vec![],
        constructor: None,
        witnesses: vec![],
        circuits: vec![],
        stateful_circuits: vec![StatefulCircuit {
            source: None,
            name: "caller".into(),
            internal: false,
            parameters: vec![
                Parameter {
                    name: "receiver".into(),
                    ty: reference("RemoteRenamed"),
                },
                Parameter {
                    name: "amount".into(),
                    ty: Type::Field,
                },
            ],
            actions: vec![],
            result: Type::Field,
            return_value: StateReturn::Expression { value: call() },
        }],
    }
}
fn infer(value: &Expr) -> Result<Type, RenderError> {
    match value {
        Expr::Parameter { name } if name == "receiver" => Ok(reference("RemoteRenamed")),
        Expr::Parameter { .. } => Ok(Type::Field),
        Expr::Default { ty } => Ok(ty.clone()),
        _ => panic!("unexpected test operand"),
    }
}
#[test]
fn external_contract_call_roundtrip_has_full_raw_interface_and_no_proof_inference() {
    let original = call();
    let raw = serde_json::to_value(&original).unwrap();
    assert_eq!(raw["declaration"]["name"], "Remote$Interface");
    assert_eq!(
        raw["declaration"]["reference_type"]["name"],
        "RemoteRenamed"
    );
    assert_eq!(raw["declaration"]["circuits"].as_array().unwrap().len(), 2);
    assert!(raw["declaration"]["circuits"][0].get("proof").is_none());
    assert_eq!(serde_json::from_value::<Expr>(raw).unwrap(), original);
}
#[test]
fn external_contract_call_requires_all_metadata_and_rejects_unknown_fields() {
    for field in ["name", "reference_type", "circuits"] {
        let mut raw = serde_json::to_value(call()).unwrap();
        raw["declaration"].as_object_mut().unwrap().remove(field);
        assert!(serde_json::from_value::<Expr>(raw).is_err());
    }
    for field in ["name", "declared_pure", "parameter_types", "result_type"] {
        let mut raw = serde_json::to_value(call()).unwrap();
        raw["declaration"]["circuits"][0]
            .as_object_mut()
            .unwrap()
            .remove(field);
        assert!(serde_json::from_value::<Expr>(raw).is_err());
    }
    let mut raw = serde_json::to_value(call()).unwrap();
    raw["declaration"]["circuits"][0]["requires_proof"] = true.into();
    assert!(serde_json::from_value::<Expr>(raw).is_err());
}
#[test]
fn external_contract_call_receiver_then_ordered_arguments_are_checked_once() {
    let mut declaration = declaration();
    declaration.circuits[0].parameter_types.push(Type::Boolean);
    let receiver = Expr::Parameter {
        name: "receiver".into(),
    };
    let args = vec![
        Expr::Parameter {
            name: "first".into(),
        },
        Expr::Parameter {
            name: "second".into(),
        },
    ];
    let mut visited = vec![];
    let result = validate_call(&declaration, &receiver, "transfer", &args, |value| {
        let Expr::Parameter { name } = value else {
            panic!()
        };
        visited.push(name.clone());
        if name == "second" {
            Ok(Type::Boolean)
        } else {
            infer(value)
        }
    })
    .unwrap();
    assert_eq!(*result, Type::Field);
    assert_eq!(visited, ["receiver", "first", "second"]);
}
#[test]
fn external_contract_call_declared_same_shape_sibling_is_valid_transport() {
    let mut declaration = declaration();
    let receiver = Expr::Parameter {
        name: "receiver".into(),
    };
    let args = [Expr::Parameter {
        name: "amount".into(),
    }];
    assert_eq!(
        validate_call(&declaration, &receiver, "decoy", &args, infer).unwrap(),
        &Type::Field
    );
    declaration.circuits[1].declared_pure = true;
    assert_eq!(
        validate_call(&declaration, &receiver, "decoy", &args, infer).unwrap(),
        &Type::Field
    );
    assert!(validate_call(&declaration, &receiver, "undeclared", &args, infer).is_err());
}
#[test]
fn external_contract_call_nominal_receiver_and_address_shape_are_required() {
    let declaration = declaration();
    let args = [Expr::Parameter {
        name: "amount".into(),
    }];
    for ty in [reference("WrongNominal"), Type::Bytes { length: 32 }] {
        assert!(
            validate_call(
                &declaration,
                &Expr::Default { ty },
                "transfer",
                &args,
                infer
            )
            .is_err()
        );
    }
    let mut malformed = declaration.clone();
    malformed.reference_type = Type::Bytes { length: 32 };
    assert!(validate_declaration(&malformed).is_err());
}
#[test]
fn external_contract_call_validates_unselected_members_and_exact_arity() {
    let declaration = declaration();
    let receiver = Expr::Parameter {
        name: "receiver".into(),
    };
    assert!(validate_call(&declaration, &receiver, "transfer", &[], infer).is_err());
    assert!(
        validate_call(
            &declaration,
            &receiver,
            "transfer",
            &[Expr::Default { ty: Type::Boolean }],
            infer
        )
        .is_err()
    );
    let mut duplicate = declaration.clone();
    duplicate.circuits[1].name = "transfer".into();
    assert!(validate_declaration(&duplicate).is_err());
    let mut bad_type = declaration;
    bad_type.circuits[1].result_type = Type::Unsigned {
        max: "invalid".into(),
    };
    assert!(validate_declaration(&bad_type).is_err());
}
#[test]
fn external_contract_call_reuses_generic_signature_types() {
    let types = vec![
        Type::Unit,
        Type::Boolean,
        Type::Field,
        Type::Bytes { length: 17 },
        Type::Unsigned {
            max: "18446744073709551615".into(),
        },
        Type::Tuple {
            elements: vec![Type::Field, Type::Boolean],
        },
        Type::Vector {
            element: Box::new(Type::Field),
            length: 3,
        },
        Type::Enum {
            name: "Choice".into(),
            variants: vec!["left".into(), "right".into()],
        },
        Type::Struct {
            name: "Payload".into(),
            fields: vec![StructField {
                name: "value".into(),
                ty: Type::Field,
            }],
        },
        Type::JubjubPoint,
        Type::Secp256k1Point,
        Type::Secp256r1Scalar,
        Type::Curve25519Base,
        Type::OpaqueString,
        Type::OpaqueBytes,
    ];
    for ty in types {
        let mut declaration = declaration();
        declaration.circuits[0].parameter_types = vec![ty.clone()];
        declaration.circuits[0].result_type = ty.clone();
        assert_eq!(
            validate_call(
                &declaration,
                &Expr::Parameter {
                    name: "receiver".into()
                },
                "transfer",
                &[Expr::Default { ty: ty.clone() }],
                infer
            )
            .unwrap(),
            &ty
        );
    }
}
#[test]
fn external_contract_call_schema20_and_future_schema_are_refused() {
    let mut contract = contract();
    contract.schema_version = SCHEMA_VERSION;
    assert!(matches!(
        crate::render(&contract),
        Err(RenderError::InvalidExternalContractCall(_))
    ));
    contract.schema_version = 22;
    assert!(matches!(
        crate::render(&contract),
        Err(RenderError::SchemaVersion(22))
    ));
    contract.schema_version = 21;
    contract.stateful_circuits.clear();
    assert!(matches!(
        crate::render(&contract),
        Err(RenderError::SchemaVersion(21))
    ));
}
#[test]
fn external_contract_call_renderer_is_explicitly_unavailable() {
    let error = crate::render_with_capabilities(&contract()).err().unwrap();
    assert!(
        error
            .to_string()
            .contains("unsupported external invocation"),
        "{error}"
    );
    assert!(error.to_string().contains("Remote$Interface.transfer"));
}
#[test]
fn external_contract_call_in_pure_body_still_refuses_effects() {
    let mut contract = contract();
    contract.circuits.push(PureCircuit {
        source: None,
        name: "pure".into(),
        internal: false,
        parameters: contract.stateful_circuits[0].parameters.clone(),
        result: Type::Field,
        body: call(),
    });
    contract.stateful_circuits.clear();
    assert!(matches!(
        crate::render(&contract),
        Err(RenderError::EffectfulExpression)
    ));
}
#[test]
fn external_contract_call_does_not_change_ordinary_schema20_roundtrip_or_render() {
    let raw = r#"{"schema_version":20,"ledger_fields":[],"circuits":[],"stateful_circuits":[]}"#;
    let contract: Contract = serde_json::from_str(raw).unwrap();
    assert_eq!(serde_json::to_string(&contract).unwrap(), raw);
    assert_eq!(SCHEMA_VERSION, 20);
    assert!(crate::render(&contract).is_ok());
}
#[test]
fn external_contract_call_child_walker_keeps_receiver_before_args_without_external_local_edge() {
    let mut value = call();
    let Expr::ExternalContractCall {
        receiver,
        arguments,
        ..
    } = &mut value
    else {
        panic!()
    };
    **receiver = Expr::Call {
        name: "receiver_helper".into(),
        arguments: vec![],
    };
    arguments[0] = Expr::Call {
        name: "arg_helper".into(),
        arguments: vec![],
    };
    let visited = std::cell::RefCell::new(vec![]);
    assert!(!crate::circuit_analysis::expression_contains(
        &value,
        &|child| {
            if let Expr::Call { name, .. } = child {
                visited.borrow_mut().push(name.clone());
            }
            false
        }
    ));
    assert_eq!(*visited.borrow(), ["receiver_helper", "arg_helper"]);
}

#[test]
fn external_contract_call_generic_nonzero_cell_receiver_is_typechecked() {
    let mut contract = contract();
    for index in 0..7 {
        contract.ledger_fields.push(LedgerField {
            id: format!("counter{index}"),
            index,
            path: vec![],
            source: None,
            declaration: LedgerFieldKind::Counter,
        });
    }
    contract.ledger_fields.push(LedgerField {
        id: "remote".into(),
        index: 7,
        path: vec![],
        source: None,
        declaration: LedgerFieldKind::Cell {
            ty: reference("RemoteRenamed"),
        },
    });
    let StateReturn::Expression {
        value: Expr::ExternalContractCall { receiver, .. },
    } = &mut contract.stateful_circuits[0].return_value
    else {
        panic!()
    };
    **receiver = Expr::CellRead {
        field: "remote".into(),
        index: 7,
    };
    let error = crate::render(&contract).unwrap_err();
    assert!(
        matches!(error, RenderError::UnsupportedExternalInvocation { .. }),
        "{error}"
    );
}
#[test]
fn external_contract_call_constructor_never_gains_invocation() {
    let mut contract = contract();
    contract.constructor = Some(Constructor {
        source: None,
        parameters: contract.stateful_circuits[0].parameters.clone(),
        steps: vec![ConstructorStep::Expression { value: call() }],
    });
    contract.stateful_circuits.clear();
    assert!(matches!(
        crate::render(&contract),
        Err(RenderError::UnsupportedExternalInvocation { .. })
    ));
}
#[test]
fn external_contract_call_has_no_available_recorded_entry() {
    let contract = contract();
    let circuit = &contract.stateful_circuits[0];
    let fields = std::collections::HashMap::new();
    let witnesses = std::collections::HashMap::new();
    let pure = std::collections::HashMap::new();
    let circuits = std::collections::HashMap::from([(circuit.name.as_str(), circuit)]);
    let shared = std::collections::HashSet::new();
    let outcome = crate::recorded::render_recorded_circuit(
        circuit, &fields, &witnesses, &pure, &circuits, &shared,
    )
    .unwrap();
    assert!(!outcome.is_supported());
}

#[test]
fn external_contract_call_in_zero_length_map_cannot_gain_dead_code_fallback() {
    let mut contract = contract();
    contract.stateful_circuits[0].result = Type::Vector {
        element: Box::new(Type::Field),
        length: 0,
    };
    contract.stateful_circuits[0].return_value = StateReturn::Expression {
        value: Expr::VectorMap {
            parameter: Parameter {
                name: "item".into(),
                ty: Type::Field,
            },
            source: Box::new(Expr::Vector {
                element: Type::Field,
                elements: vec![],
            }),
            body: Box::new(call()),
            result: Type::Field,
            length: 0,
        },
    };
    assert!(crate::render_with_capabilities(&contract).is_err());
}

#[test]
fn external_contract_call_actual_producer_v3_preserves_interface_and_ordered_return_scope() {
    let contract: Contract = serde_json::from_str(include_str!("tests/caller-v3.json")).unwrap();
    assert_eq!(
        contract.schema_version,
        EXPERIMENTAL_EXTERNAL_CALL_SCHEMA_VERSION
    );
    let caller = &contract.stateful_circuits[0];
    assert_eq!(caller.name, "pay");
    assert!(caller.actions.is_empty());
    let StateReturn::Effectful {
        body: ReturnPlan::Let { bindings, result },
    } = &caller.return_value
    else {
        panic!("external initializer must scope the full continuation")
    };
    assert_eq!(bindings.len(), 1);
    assert_eq!(bindings[0].name, "remaining");
    let Expr::ExternalContractCall {
        declaration,
        circuit,
        receiver,
        arguments,
    } = &bindings[0].value
    else {
        panic!()
    };
    assert_eq!(declaration.name, "Callee");
    assert_eq!(circuit, "transfer");
    assert_eq!(
        declaration
            .circuits
            .iter()
            .map(|c| c.name.as_str())
            .collect::<Vec<_>>(),
        ["transfer", "decoy"]
    );
    assert!(matches!(&**receiver, Expr::CellRead { field, index: 0 } if field=="callee"));
    let field = contract
        .ledger_fields
        .iter()
        .find(|f| f.id == "callee")
        .unwrap();
    let LedgerFieldKind::Cell { ty } = &field.declaration else {
        panic!()
    };
    assert_eq!(ty, &declaration.reference_type);
    assert!(matches!(arguments.as_slice(), [Expr::Parameter { name }] if name=="amount"));
    let ReturnPlan::Sequence { actions, result } = &**result else {
        panic!()
    };
    assert_eq!(actions.len(), 1);
    assert!(
        matches!(&**result, ReturnPlan::Value { value: Expr::Parameter { name } } if name=="remaining")
    );
    let error = crate::render(&contract).unwrap_err();
    let mut inner = &error;
    while let RenderError::Located { error, .. } = inner {
        inner = error;
    }
    assert!(
        matches!(inner, RenderError::UnsupportedExternalInvocation { contract, circuit } if contract=="Callee" && circuit=="transfer"),
        "actual V3 Caller refusal: {error}"
    );
}
#[test]
fn external_contract_call_actual_producer_v3_callee20_retains_existing_capabilities() {
    let contract: Contract = serde_json::from_str(include_str!("tests/callee-v3.json")).unwrap();
    let info = serde_json::from_str(include_str!("tests/callee-info-v3.json")).unwrap();
    assert_eq!(contract.schema_version, SCHEMA_VERSION);
    let rendered = crate::render_with_proof_capabilities(&contract, &info).unwrap();
    assert_eq!(rendered.capabilities.circuits.len(), 2);
    assert!(
        rendered
            .capabilities
            .circuits
            .iter()
            .all(|c| c.recorded && c.observed_call && c.proof_required == Some(true))
    );
}

#[test]
fn external_contract_call_raw_purity_roundtrips_without_execution_or_proof_inference() {
    let mut contract = contract();
    let StateReturn::Expression {
        value:
            Expr::ExternalContractCall {
                declaration,
                circuit,
                ..
            },
    } = &mut contract.stateful_circuits[0].return_value
    else {
        panic!()
    };
    declaration.circuits[1].declared_pure = true;
    *circuit = "decoy".into();
    let raw = serde_json::to_value(&*declaration).unwrap();
    let retained: ExternalContractDeclaration = serde_json::from_value(raw.clone()).unwrap();
    assert!(retained.circuits[1].declared_pure);
    assert!(raw["circuits"][1].get("proof").is_none());
    assert_eq!(
        validate_call(
            &retained,
            &Expr::Parameter {
                name: "receiver".into()
            },
            "decoy",
            &[Expr::Parameter {
                name: "amount".into()
            }],
            infer
        )
        .unwrap(),
        &Type::Field
    );
    assert!(
        matches!(crate::render(&contract), Err(RenderError::UnsupportedExternalInvocation { circuit, .. }) if circuit=="decoy")
    );
}

#[test]
fn external_contract_call_unavailable_diagnostic_observes_exact_original_leaf() {
    #[derive(Default)]
    struct Trace(std::cell::RefCell<Vec<usize>>);
    impl crate::source_diagnostics::RefusalObserver for Trace {
        fn refused(&self, site: crate::source_diagnostics::RefusalSite<'_>) {
            if let Some(crate::source_diagnostics::Owner::Expr(value)) = site.owner {
                self.0.borrow_mut().push(std::ptr::from_ref(value) as usize);
            }
        }
    }
    let value = call();
    let trace = Trace::default();
    let receiver_type = reference("RemoteRenamed");
    let field_type = Type::Field;
    let parameters = std::collections::HashMap::from([
        ("receiver", (&receiver_type, syn::parse_quote!(__receiver))),
        ("amount", (&field_type, syn::parse_quote!(__amount))),
    ]);
    let witnesses = std::collections::HashMap::new();
    let circuits = std::collections::HashMap::new();
    let stateful_circuits = std::collections::HashMap::new();
    let ledger_fields = std::collections::HashMap::new();
    let environment = crate::stateful::NativeExpressionContext {
        witnesses: &witnesses,
        circuits: &circuits,
        stateful_circuits: &stateful_circuits,
        ledger_fields: &ledger_fields,
        observer: Some(&trace),
    };
    let mut statements = vec![];
    let mut temp = 0;
    let mut query_effect = false;
    let error = crate::stateful::render_state_expression_observed(
        &value,
        &parameters,
        &mut statements,
        &mut temp,
        &mut query_effect,
        &environment,
    )
    .err()
    .expect("external invocation remains unavailable");
    assert!(matches!(
        error,
        RenderError::UnsupportedExternalInvocation { .. }
    ));
    assert_eq!(*trace.0.borrow(), [std::ptr::from_ref(&value) as usize]);
}

#[test]
fn external_contract_call_raw_metadata_names_preserve_compact_spellings() {
    for raw in ["self", "Self", "crate", "_", "$", "match", "move", "async"] {
        let mut contract = contract();
        let StateReturn::Expression {
            value:
                Expr::ExternalContractCall {
                    declaration,
                    circuit,
                    ..
                },
        } = &mut contract.stateful_circuits[0].return_value
        else {
            panic!()
        };
        declaration.name = raw.into();
        declaration.circuits[0].name = raw.into();
        *circuit = raw.into();
        assert_eq!(
            validate_call(
                declaration,
                &Expr::Parameter {
                    name: "receiver".into()
                },
                raw,
                &[Expr::Parameter {
                    name: "amount".into()
                }],
                infer
            )
            .unwrap(),
            &Type::Field
        );
        assert_eq!(declaration.reference_type, reference("RemoteRenamed"));
        let encoded = serde_json::to_value(&*declaration).unwrap();
        assert_eq!(encoded["name"], raw);
        assert_eq!(encoded["circuits"][0]["name"], raw);
        assert_eq!(
            serde_json::from_value::<ExternalContractDeclaration>(encoded).unwrap(),
            *declaration
        );
        let error = crate::render_with_capabilities(&contract)
            .err()
            .expect("raw metadata cannot enable invocation");
        assert!(
            matches!(&error, RenderError::UnsupportedExternalInvocation { contract, circuit } if contract == raw && circuit == raw),
            "{raw}: {error}"
        );
    }
}
#[test]
fn external_contract_call_raw_metadata_rejects_empty_names_and_exact_duplicates() {
    let mut empty_contract = declaration();
    empty_contract.name.clear();
    assert!(matches!(
        validate_declaration(&empty_contract),
        Err(RenderError::InvalidExternalContractCall(_))
    ));
    let mut empty_member = declaration();
    empty_member.circuits[1].name.clear();
    assert!(matches!(
        validate_declaration(&empty_member),
        Err(RenderError::InvalidExternalContractCall(_))
    ));
    for raw in ["self", "$"] {
        let mut duplicate = declaration();
        duplicate.circuits[0].name = raw.into();
        duplicate.circuits[1].name = raw.into();
        assert!(matches!(
            validate_declaration(&duplicate),
            Err(RenderError::InvalidExternalContractCall(_))
        ));
    }
}
#[test]
fn external_contract_call_distinct_raw_members_do_not_share_a_rust_name_namespace() {
    let mut declaration = declaration();
    declaration.circuits[0].name = "$".into();
    declaration.circuits[1].name = "_".into();
    assert!(validate_declaration(&declaration).is_ok());
    assert_eq!(validate_signature(&declaration, "$", 1).unwrap().name, "$");
    assert_eq!(validate_signature(&declaration, "_", 1).unwrap().name, "_");
}
