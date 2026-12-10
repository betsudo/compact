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

//! Native free-function source bindings: actual DID plus finite capture controls.
//! No generated-output normalization, ordinal alias prelude or old-oracle edit.

use compact_rust_backend::ir::{
    Contract, Expr, LedgerField, LedgerFieldKind, Parameter, ReturnPlan, SCHEMA_VERSION,
    StateAction, StateReturn, StatefulCircuit, Type, WitnessDeclaration,
};
use compact_rust_backend::{RenderError, render};
use quote::ToTokens;
use syn::visit_mut::{self, VisitMut};

fn parameter(name: &str) -> Parameter {
    Parameter {
        name: name.into(),
        ty: Type::Field,
    }
}

fn reference(name: &str) -> Expr {
    Expr::Parameter { name: name.into() }
}

fn circuit(name: &str, parameters: Vec<Parameter>, value: Expr) -> StatefulCircuit {
    StatefulCircuit {
        source: None,
        internal: false,
        name: name.into(),
        parameters,
        actions: vec![],
        result: Type::Field,
        return_value: StateReturn::Expression { value },
    }
}

fn contract(circuits: Vec<StatefulCircuit>) -> Contract {
    Contract {
        schema_version: SCHEMA_VERSION,
        type_aliases: vec![],
        constructor: None,
        witnesses: vec![],
        ledger_fields: vec![],
        circuits: vec![],
        stateful_circuits: circuits,
    }
}

fn native_function(source: &str, name: &str) -> syn::ItemFn {
    let file = syn::parse_file(source).unwrap();
    let module = file
        .items
        .iter()
        .find_map(|item| match item {
            syn::Item::Mod(module) if module.ident == "ledger_contract" => Some(module),
            _ => None,
        })
        .expect("native module");
    module
        .content
        .as_ref()
        .unwrap()
        .1
        .iter()
        .find_map(|item| match item {
            syn::Item::Fn(function) if function.sig.ident == name => Some(function.clone()),
            _ => None,
        })
        .expect("native function")
}

fn names(function: &syn::ItemFn) -> Vec<String> {
    function
        .sig
        .inputs
        .iter()
        .map(|argument| {
            let syn::FnArg::Typed(argument) = argument else {
                panic!("free function argument");
            };
            let syn::Pat::Ident(binding) = argument.pat.as_ref() else {
                panic!("named argument");
            };
            binding.ident.to_string()
        })
        .collect()
}

#[derive(Default)]
struct References(Vec<String>);
impl VisitMut for References {
    fn visit_expr_path_mut(&mut self, path: &mut syn::ExprPath) {
        if path.qself.is_none()
            && path.path.leading_colon.is_none()
            && let Some(ident) = path.path.get_ident()
        {
            self.0.push(ident.to_string());
        }
        visit_mut::visit_expr_path_mut(self, path);
    }
}

fn references(function: &syn::ItemFn) -> Vec<String> {
    let mut visitor = References::default();
    visitor.visit_block_mut(&mut function.block.clone());
    visitor.0
}

#[test]
fn actual_retained_did_schnorr_verify_uses_msg_signature_pk_in_header_and_body() {
    let contract: Contract =
        serde_json::from_str(include_str!("did-digest-schema20-ir.json")).unwrap();
    let retained = contract
        .stateful_circuits
        .iter()
        .find(|c| c.name == "schnorrVerify")
        .unwrap();
    assert_eq!(
        retained
            .parameters
            .iter()
            .map(|p| p.name.as_str())
            .collect::<Vec<_>>(),
        ["msg", "signature", "pk"]
    );
    let source = render(&contract).unwrap();
    let function = native_function(&source, "schnorrVerify");
    assert_eq!(
        names(&function),
        ["context", "witnesses", "msg", "signature", "pk"]
    );
    let body_references = references(&function);
    for (name, expected_count) in [("msg", 1), ("signature", 1), ("pk", 3)] {
        assert_eq!(
            body_references
                .iter()
                .filter(|value| value.as_str() == name)
                .count(),
            expected_count,
            "{name}"
        );
    }
    let body = function.block.to_token_stream().to_string();
    assert!(!body.contains("__compact_param_"), "{body}");
    assert!(matches!(function.vis, syn::Visibility::Restricted(_)));
    assert_eq!(function.sig.generics.params.len(), 2);
    eprintln!(
        "actual DID schnorrVerify: signature_tokens={} body_tokens={} parameter_uses=msg:1,signature:1,pk:3",
        function.sig.to_token_stream().to_string().len(),
        body.len()
    );
}

#[test]
fn general_native_arguments_feed_existing_body_bindings_without_entry_aliases() {
    let source = render(&contract(vec![circuit(
        "sum",
        vec![parameter("left"), parameter("right")],
        Expr::Add {
            left: Box::new(reference("left")),
            right: Box::new(reference("right")),
        },
    )]))
    .unwrap();
    let function = native_function(&source, "sum");
    assert_eq!(names(&function), ["context", "left", "right"]);
    let uses = references(&function);
    assert!(uses.contains(&"left".into()) && uses.contains(&"right".into()));
    assert!(
        !function
            .block
            .to_token_stream()
            .to_string()
            .contains("__compact_param_")
    );
}

#[test]
fn selected_frame_arguments_share_the_policy_and_body_binding_map() {
    let mut root = circuit(
        "write",
        vec![parameter("seed"), parameter("frame")],
        Expr::Unit,
    );
    root.result = Type::Unit;
    root.return_value = StateReturn::Unit;
    root.actions = vec![StateAction::CellWrite {
        field: "marker".into(),
        index: 0,
        value: Expr::WitnessCall {
            name: "echo".into(),
            arguments: vec![Expr::Add {
                left: Box::new(reference("seed")),
                right: Box::new(reference("frame")),
            }],
        },
    }];
    let mut input = contract(vec![root]);
    input.ledger_fields = vec![LedgerField {
        source: None,
        id: "marker".into(),
        index: 0,
        path: vec![0],
        declaration: LedgerFieldKind::Cell { ty: Type::Field },
    }];
    input.witnesses = vec![WitnessDeclaration {
        source: None,
        name: "echo".into(),
        parameters: vec![parameter("value")],
        result: Type::Field,
    }];
    let function = native_function(&render(&input).unwrap(), "write");
    assert_eq!(
        names(&function),
        ["context", "witnesses", "seed", "__compact_param_1"]
    );
    let body = function.block.to_token_stream().to_string();
    assert!(body.contains("CircuitFrame") && body.contains("try_witness_metered"));
    let uses = references(&function);
    assert!(uses.contains(&"seed".into()) && uses.contains(&"__compact_param_1".into()));
    assert!(!body.contains("__compact_param_0"));
}

#[test]
fn fixed_locals_generated_prefixes_and_unicode_candidates_use_distinct_fallbacks() {
    let source_names = [
        "context",
        "witnesses",
        "frame",
        "result",
        "read_step",
        "step",
        "Ok",
        "Vec",
        "runtime",
        "__compact_query_0",
        "é",
        "e\u{301}",
    ];
    let mut root = circuit(
        "pack",
        source_names.iter().map(|name| parameter(name)).collect(),
        Expr::Unit,
    );
    root.result = Type::Vector {
        element: Box::new(Type::Field),
        length: source_names.len(),
    };
    root.return_value = StateReturn::Expression {
        value: Expr::Vector {
            element: Type::Field,
            elements: source_names.iter().map(|name| reference(name)).collect(),
        },
    };
    let function = native_function(&render(&contract(vec![root])).unwrap(), "pack");
    let emitted = names(&function);
    let uses = references(&function);
    assert_eq!(emitted.len(), source_names.len() + 1);
    for (index, name) in emitted.iter().skip(1).enumerate() {
        assert_eq!(name, &format!("__compact_param_{index}"));
        assert!(uses.contains(name), "missing body reference {name}");
    }
    assert_eq!(
        emitted
            .iter()
            .collect::<std::collections::BTreeSet<_>>()
            .len(),
        emitted.len()
    );
}

#[test]
fn raw_keywords_dollar_collisions_and_twelve_argument_order_keep_source_keys() {
    let source_names = [
        "type", "r#type", "$value", "_value", "gen", "alpha", "beta", "gamma", "delta", "epsilon",
        "zeta", "eta",
    ];
    let mut root = circuit(
        "pack",
        source_names.iter().map(|name| parameter(name)).collect(),
        Expr::Unit,
    );
    root.result = Type::Vector {
        element: Box::new(Type::Field),
        length: source_names.len(),
    };
    root.return_value = StateReturn::Expression {
        value: Expr::Vector {
            element: Type::Field,
            elements: source_names.iter().map(|name| reference(name)).collect(),
        },
    };
    let function = native_function(&render(&contract(vec![root])).unwrap(), "pack");
    assert_eq!(
        names(&function),
        [
            "context",
            "r#type",
            "__compact_param_1",
            "_value",
            "__compact_param_3",
            "r#gen",
            "alpha",
            "beta",
            "gamma",
            "delta",
            "epsilon",
            "zeta",
            "eta"
        ]
    );
    let uses = references(&function);
    for name in names(&function).iter().skip(1) {
        assert!(uses.contains(name), "{name}");
    }
}

#[test]
fn actual_unqualified_callees_are_reserved_but_unused_declarations_are_not() {
    let helper = circuit("helper", vec![parameter("value")], reference("value"));
    let unused = circuit("unused", vec![parameter("value")], reference("value"));
    let caller = circuit(
        "caller",
        vec![parameter("helper"), parameter("unused")],
        Expr::Call {
            name: "helper".into(),
            arguments: vec![reference("helper")],
        },
    );
    let function = native_function(
        &render(&contract(vec![helper, unused, caller])).unwrap(),
        "caller",
    );
    assert_eq!(names(&function), ["context", "__compact_param_0", "unused"]);
    let body = function.block.to_token_stream().to_string();
    assert!(body.contains("helper (context"), "{body}");
    assert!(references(&function).contains(&"__compact_param_0".into()));
}

#[test]
fn effectful_plan_action_callees_use_the_same_body_reservation_owner() {
    let mut helper = circuit("helper", vec![parameter("value")], Expr::Unit);
    helper.result = Type::Unit;
    helper.return_value = StateReturn::Unit;
    let mut caller = circuit("caller", vec![parameter("helper")], Expr::Unit);
    caller.return_value = StateReturn::Effectful {
        body: ReturnPlan::Sequence {
            actions: vec![StateAction::CircuitCall {
                name: "helper".into(),
                arguments: vec![reference("helper")],
            }],
            result: Box::new(ReturnPlan::Value {
                value: reference("helper"),
            }),
        },
    };
    let function = native_function(&render(&contract(vec![helper, caller])).unwrap(), "caller");
    assert_eq!(names(&function), ["context", "__compact_param_0"]);
    let body = function.block.to_token_stream().to_string();
    assert!(body.contains("helper (context"), "{body}");
    assert!(references(&function).contains(&"__compact_param_0".into()));
}

#[test]
fn fallback_allocation_cannot_capture_an_ordinal_spelled_callee() {
    let helper = circuit(
        "__compact_param_0",
        vec![parameter("value")],
        reference("value"),
    );
    let caller = circuit(
        "caller",
        vec![parameter("context")],
        Expr::Call {
            name: "__compact_param_0".into(),
            arguments: vec![reference("context")],
        },
    );
    let function = native_function(&render(&contract(vec![helper, caller])).unwrap(), "caller");
    assert_eq!(names(&function), ["context", "__compact_param_0_1"]);
    let body = function.block.to_token_stream().to_string();
    assert!(body.contains("__compact_param_0 (context"), "{body}");
    assert!(references(&function).contains(&"__compact_param_0_1".into()));
}

#[test]
fn retained_lexical_shadowing_uses_outer_source_arguments_after_inner_actions() {
    let input: Contract =
        serde_json::from_str(include_str!("scope-identity-schema20-ir.json")).unwrap();
    let function = native_function(&render(&input).unwrap(), "siblings");
    assert_eq!(names(&function), ["context", "value"]);
    let body = function.block.to_token_stream().to_string();
    assert!(body.contains("__compact_action_local_"));
    assert!(body.contains("let result = value"), "{body}");
    assert!(!body.contains("__compact_param_"));
}

#[test]
fn duplicate_and_invalid_source_parameter_refusals_remain_fatal() {
    let duplicate = circuit(
        "run",
        vec![parameter("same"), parameter("same")],
        reference("same"),
    );
    assert_eq!(
        render(&contract(vec![duplicate])),
        Err(RenderError::DuplicateParameter("same".into()))
    );
    for name in ["_", "self", "Self", "super", "crate"] {
        let invalid = circuit("run", vec![parameter(name)], reference(name));
        assert_eq!(
            render(&contract(vec![invalid])),
            Err(RenderError::InvalidIdentifier(name.into()))
        );
    }
}
