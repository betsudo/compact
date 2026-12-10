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

//! Real stateful dispatch and public assembly for the List<Vector<Field, 4>> fixture shape.
//! These are source proposals; execution and SDK qualification belong to the owner.
use super::*;
use crate::ir::{Contract, SCHEMA_VERSION, StateAction};
use syn::visit_mut::{self, VisitMut};

fn vector() -> Type {
    Type::Vector {
        element: Box::new(Type::Field),
        length: 4,
    }
}
fn maybe() -> Type {
    Type::Struct {
        name: "Maybe".into(),
        fields: vec![
            StructField {
                name: "is_some".into(),
                ty: Type::Boolean,
            },
            StructField {
                name: "value".into(),
                ty: vector(),
            },
        ],
    }
}
fn tuple() -> Expr {
    Expr::Tuple {
        elements: ["3", "320", "4", "4"]
            .into_iter()
            .map(|value| Expr::FieldLiteral {
                value: value.into(),
            })
            .collect(),
    }
}
fn tuple_type(elements: Vec<Type>) -> Type {
    Type::Tuple { elements }
}
fn head_value() -> Expr {
    Expr::StructField {
        value: Box::new(Expr::ListHead {
            field: "items".into(),
            index: 0,
            ty: maybe(),
        }),
        field: "value".into(),
        index: 1,
    }
}
fn equality(reverse: bool, negated: bool, tuple: Expr) -> Expr {
    let (left, right) = if reverse {
        (tuple, head_value())
    } else {
        (head_value(), tuple)
    };
    if negated {
        Expr::NotEqual {
            left: Box::new(left),
            right: Box::new(right),
        }
    } else {
        Expr::Equal {
            left: Box::new(left),
            right: Box::new(right),
        }
    }
}
fn declarations() -> Declarations {
    Declarations {
        ledger: vec![LedgerField {
            id: "items".into(),
            index: 0,
            path: vec![0],
            source: None,
            declaration: LedgerFieldKind::List { ty: vector() },
        }],
        ..Default::default()
    }
}
fn contract(reverse: bool, negated: bool, compared: Expr) -> Contract {
    // Unit return, zero aggregate parameters, no witnesses: native_frame cannot
    // substitute its witnessed scalar frame for the legacy stateful dispatcher.
    let mut compared = compared;
    if negated {
        // Make the positive Ne assertion meaningful if this source later runs.
        if let Expr::Tuple { elements } = &mut compared {
            if elements.len() == 4
                && elements
                    .iter()
                    .all(|e| matches!(e, Expr::FieldLiteral { .. }))
            {
                elements[3] = Expr::FieldLiteral { value: "5".into() };
            }
        }
    }
    Contract {
        schema_version: SCHEMA_VERSION,
        type_aliases: vec![],
        constructor: None,
        circuits: vec![],
        witnesses: vec![],
        ledger_fields: declarations().ledger,
        stateful_circuits: vec![StatefulCircuit {
            name: "list_vector_field_4_carrier".into(),
            source: None,
            internal: false,
            parameters: vec![],
            result: Type::Unit,
            return_value: StateReturn::Unit,
            actions: vec![
                StateAction::ListPushFront {
                    field: "items".into(),
                    index: 0,
                    value: tuple(),
                },
                StateAction::Assert {
                    condition: equality(reverse, negated, compared),
                    message: "List head value".into(),
                },
            ],
        }],
    }
}

#[derive(Default)]
struct Calls(Vec<&'static str>);
impl VisitMut for Calls {
    fn visit_expr_method_call_mut(&mut self, call: &mut syn::ExprMethodCall) {
        if call.method == "item"
            && matches!(call.receiver.as_ref(), syn::Expr::Path(p) if p.path.is_ident("witnesses"))
        {
            self.0.push("witness");
        }
        if call.method == "head"
            && matches!(call.receiver.as_ref(), syn::Expr::Path(p)
            if p.path.segments.iter().map(|s| s.ident.to_string()).collect::<Vec<_>>() == ["crate", "ledger_slots", "items"])
        {
            self.0.push("query");
        }
        visit_mut::visit_expr_method_call_mut(self, call);
    }
    fn visit_expr_call_mut(&mut self, call: &mut syn::ExprCall) {
        if matches!(call.func.as_ref(), syn::Expr::Path(p)
            if p.path.segments.iter().map(|s| s.ident.to_string()).collect::<Vec<_>>() == ["runtime", "FixedVector", "new"])
        {
            self.0.push("carrier");
        }
        visit_mut::visit_expr_call_mut(self, call);
    }
}

#[test]
fn stateful_list_head_equal_and_not_equal_normalize_both_carrier_directions() {
    for reverse in [false, true] {
        for negated in [false, true] {
            let mut observed = declarations().lower(equality(reverse, negated, tuple()));
            let mut calls = Calls::default();
            for statement in &mut observed.statements {
                calls.visit_stmt_mut(statement);
            }
            assert_eq!(calls.0, ["query"]);
            let (mut value, ty, witness) = observed.result.unwrap();
            assert_eq!(ty, Type::Boolean);
            assert!(!witness);
            assert!(observed.query_effect);
            let mut final_calls = Calls::default();
            final_calls.visit_expr_mut(&mut value);
            assert_eq!(
                final_calls.0,
                ["carrier"],
                "no repeated query in the final expression"
            );
            let syn::Expr::Binary(binary) = value else {
                panic!("native equality syntax");
            };
            assert_eq!(matches!(binary.op, syn::BinOp::Ne(_)), negated);
            assert_eq!(matches!(binary.left.as_ref(), syn::Expr::Block(_)), reverse);
            assert_eq!(
                matches!(binary.right.as_ref(), syn::Expr::Block(_)),
                !reverse
            );
        }
    }
}

#[test]
fn stateful_carrier_conversion_keeps_witness_query_order_and_single_evaluation() {
    let mut declarations = declarations();
    declarations.witnesses.push(WitnessDeclaration {
        name: "item".into(),
        parameters: vec![],
        result: Type::Field,
        source: None,
    });
    for reverse in [false, true] {
        for negated in [false, true] {
            let operand = Expr::Tuple {
                elements: (0..4)
                    .map(|_| Expr::WitnessCall {
                        name: "item".into(),
                        arguments: vec![],
                    })
                    .collect(),
            };
            let mut observed = declarations.lower(equality(reverse, negated, operand));
            let mut calls = Calls::default();
            let mut rhs_effect_index = None;
            let rhs_effect = if reverse { "query" } else { "witness" };
            for (index, statement) in observed.statements.iter_mut().enumerate() {
                let mut statement_calls = Calls::default();
                statement_calls.visit_stmt_mut(statement);
                if statement_calls.0.contains(&rhs_effect) && rhs_effect_index.is_none() {
                    rhs_effect_index = Some(index);
                }
                calls.0.extend(statement_calls.0);
            }
            let expected = if reverse {
                vec!["witness", "witness", "witness", "witness", "query"]
            } else {
                vec!["query", "witness", "witness", "witness", "witness"]
            };
            assert_eq!(calls.0, expected);
            let (mut expression, ty, witness) = observed.result.unwrap();
            assert_eq!(ty, Type::Boolean);
            assert!(witness && observed.query_effect);
            let mut final_calls = Calls::default();
            final_calls.visit_expr_mut(&mut expression);
            assert_eq!(
                final_calls.0,
                ["carrier"],
                "conversion consumes only materialized values"
            );
            let syn::Expr::Binary(binary) = expression else {
                panic!("native equality syntax");
            };
            // Every left operand, including a witness tuple, is unconditionally
            // bound before statements for the right operand. The final left
            // expression must consume exactly that existing binding once.
            let left = binary.left;
            let tokens = quote::quote!(#left).to_string();
            let bound = observed
                .statements
                .iter()
                .enumerate()
                .filter_map(|(index, s)| {
                    let syn::Stmt::Local(local) = s else {
                        return None;
                    };
                    let syn::Pat::Ident(pat) = &local.pat else {
                        return None;
                    };
                    let name = pat.ident.to_string();
                    if name.starts_with("__compact_value_")
                        && tokens.split_whitespace().any(|token| token == name)
                    {
                        Some((index, name))
                    } else {
                        None
                    }
                })
                .collect::<Vec<_>>();
            assert_eq!(
                bound.len(),
                1,
                "comparison left consumes one existing binding"
            );
            assert_eq!(
                tokens
                    .split_whitespace()
                    .filter(|token| *token == bound[0].1)
                    .count(),
                1
            );
            assert!(
                bound[0].0 < rhs_effect_index.expect("right operand effect"),
                "left value materialization precedes right operand effects"
            );
        }
    }
}

#[test]
fn public_render_list_vector_fixture_shape_reaches_stateful_and_recorded_assembly() {
    for reverse in [false, true] {
        for negated in [false, true] {
            let contract = contract(reverse, negated, tuple());
            let circuit = &contract.stateful_circuits[0];
            let fields = contract
                .ledger_fields
                .iter()
                .map(|f| (f.id.as_str(), f))
                .collect();
            let item = crate::stateful::render_stateful_circuit(
                circuit,
                &fields,
                &HashMap::new(),
                &HashMap::new(),
                &HashMap::new(),
            )
            .unwrap();
            let mut item_calls = Calls::default();
            let mut item = item;
            item_calls.visit_item_mut(&mut item);
            assert_eq!(item_calls.0, ["carrier", "query", "carrier"]);
            let rendered = crate::render_with_capabilities(&contract).unwrap();
            assert!(rendered.source.contains("list_vector_field_4_carrier"));
            syn::parse_file(&rendered.source).unwrap();
        }
    }
}

#[test]
fn stateful_and_public_render_keep_width_boolean_and_unsigned_leaf_refusals() {
    let candidates = [
        (
            Expr::Tuple {
                elements: vec![Expr::FieldLiteral { value: "3".into() }; 3],
            },
            vec![Type::Field; 3],
        ),
        (
            Expr::Tuple {
                elements: vec![Expr::Boolean { value: true }; 4],
            },
            vec![Type::Boolean; 4],
        ),
        (
            Expr::Tuple {
                elements: vec![
                    Expr::UnsignedLiteral {
                        value: "3".into(),
                        max: "255".into()
                    };
                    4
                ],
            },
            vec![uint("255"); 4],
        ),
    ];
    for (tuple, types) in candidates {
        for reverse in [false, true] {
            for negated in [false, true] {
                let (expected, actual) = if reverse {
                    (tuple_type(types.clone()), vector())
                } else {
                    (vector(), tuple_type(types.clone()))
                };
                let error = mismatch(expected, actual);
                let mut observed = declarations().lower(equality(reverse, negated, tuple.clone()));
                let mut calls = Calls::default();
                for statement in &mut observed.statements {
                    calls.visit_stmt_mut(statement);
                }
                assert_eq!(
                    calls.0,
                    ["query"],
                    "original child evaluation precedes exact mismatch"
                );
                assert!(observed.query_effect);
                assert_eq!(observed.result.err(), Some(error));
                let contract = contract(reverse, negated, tuple.clone());
                let (expected, actual) = if reverse {
                    (tuple_type(types.clone()), vector())
                } else {
                    (vector(), tuple_type(types.clone()))
                };
                assert_eq!(
                    crate::render_with_capabilities(&contract).err(),
                    Some(mismatch(expected, actual))
                );
            }
        }
    }
}
