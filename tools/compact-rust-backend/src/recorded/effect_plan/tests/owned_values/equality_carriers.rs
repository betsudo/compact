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

//! Explicit checked conversion precedes unchanged exact plan equality.
use super::super::super::type_environment::TypeEnvironment;
use super::*;

fn equality(negated: bool, left: Expr, right: Expr) -> Expr {
    if negated {
        Expr::NotEqual {
            left: Box::new(left),
            right: Box::new(right),
        }
    } else {
        eq(left, right)
    }
}
fn circuit(lt: Type, rt: Type, negated: bool) -> StatefulCircuit {
    let mut source = root(equality(negated, param("left"), param("right")));
    source.parameters = vec![
        Parameter {
            name: "left".into(),
            ty: lt,
        },
        Parameter {
            name: "right".into(),
            ty: rt,
        },
    ];
    source
}
fn environment(source: &StatefulCircuit) -> declarations::Declarations {
    let env = TypeEnvironment::from_sources(
        source,
        &HashMap::new(),
        &HashMap::new(),
        &HashMap::new(),
        &HashMap::new(),
    )
    .unwrap();
    declarations::Declarations::default().with_type_environment(env)
}

#[test]
fn recorded_equality_carriers_are_converted_explicitly_in_both_directions() {
    for element in [
        Type::Field,
        Type::Boolean,
        Type::Unsigned { max: "255".into() },
    ] {
        let v = vector(element.clone(), 4);
        let t = tuple(vec![element; 4]);
        for (lt, rt) in [(&v, &t), (&t, &v)] {
            for negated in [false, true] {
                let source = circuit(lt.clone(), rt.clone(), negated);
                let checked = check_root(&source, &[]).unwrap();
                let plan = checked.plan();
                let conversions = plan
                    .body
                    .bindings
                    .iter()
                    .filter(|binding| {
                        matches!(
                            binding.operation,
                            Operation::Convert {
                                kind: Conversion::Coerce,
                                ..
                            }
                        )
                    })
                    .collect::<Vec<_>>();
                assert_eq!(conversions.len(), 1);
                let converted = conversions[0];
                assert_eq!(converted.value.ty, v);
                let Operation::Convert {
                    value: original, ..
                } = &converted.operation
                else {
                    unreachable!()
                };
                assert_eq!(original.ty, t);
                let equal = plan
                    .body
                    .bindings
                    .iter()
                    .find(|binding| {
                        matches!(
                            binding.operation,
                            Operation::Equal(..) | Operation::NotEqual(..)
                        )
                    })
                    .unwrap();
                let (a, b) = match &equal.operation {
                    Operation::Equal(a, b) | Operation::NotEqual(a, b) => (a, b),
                    _ => unreachable!(),
                };
                assert_eq!(a.ty, v);
                assert_eq!(b.ty, v);
                assert_eq!(if *lt == t { a.id } else { b.id }, converted.value.id);
                assert_eq!(matches!(equal.operation, Operation::NotEqual(..)), negated);
                assert!(converted.value.id < equal.value.id);
                render(&checked).unwrap();
                crate::render_with_capabilities(&source_contract(source.clone(), vec![])).unwrap();
                // A live original tuple cannot bypass the exact validator by
                // removing the conversion at its use site.
                let mut forged = plan.clone();
                let equal = forged
                    .body
                    .bindings
                    .iter_mut()
                    .find(|binding| {
                        matches!(
                            binding.operation,
                            Operation::Equal(..) | Operation::NotEqual(..)
                        )
                    })
                    .unwrap();
                match &mut equal.operation {
                    Operation::Equal(a, b) | Operation::NotEqual(a, b) => {
                        if *lt == t {
                            *a = original.clone();
                        } else {
                            *b = original.clone();
                        }
                    }
                    _ => unreachable!(),
                }
                assert!(validate::check(forged, environment(&source)).is_err());
            }
        }
    }
}

#[test]
fn recorded_equality_refuses_length_leaf_bound_and_empty_mismatches() {
    for (v, t) in [
        (vector(Type::Field, 4), tuple(vec![Type::Field; 3])),
        (vector(Type::Field, 4), tuple(vec![Type::Boolean; 4])),
        (
            vector(Type::Field, 4),
            tuple(vec![Type::Unsigned { max: "255".into() }; 4]),
        ),
        (
            vector(
                Type::Unsigned {
                    max: "65535".into(),
                },
                4,
            ),
            tuple(vec![Type::Unsigned { max: "255".into() }; 4]),
        ),
        (
            vector(Type::Field, 4),
            tuple(vec![Type::Field, Type::Boolean, Type::Field, Type::Field]),
        ),
        (vector(Type::Field, 0), tuple(vec![])),
    ] {
        for (lt, rt) in [(&v, &t), (&t, &v)] {
            for negated in [false, true] {
                let source = circuit(lt.clone(), rt.clone(), negated);
                let error = check_root(&source, &[]).unwrap_err();
                assert!(
                    matches!(error, PlanError::Unsupported(ref gap) if gap.detail.contains("invalid arithmetic operand types")),
                    "{error:?}"
                );
            }
        }
    }
}

#[test]
fn recorded_carrier_conversion_follows_left_and_right_effects_once_in_source_order() {
    fn ordered(value: Expr, message: &str) -> Expr {
        Expr::Sequence {
            steps: vec![Expr::Assert {
                condition: Box::new(Expr::Boolean { value: true }),
                message: message.into(),
            }],
            value: Box::new(value),
        }
    }
    for reverse in [false, true] {
        for negated in [false, true] {
            let v = vector(Type::Field, 4);
            let t = tuple(vec![Type::Field; 4]);
            let (lt, rt) = if reverse { (t, v) } else { (v, t) };
            let mut source = circuit(lt, rt, negated);
            source.return_value = StateReturn::Expression {
                value: equality(
                    negated,
                    ordered(param("left"), "left"),
                    ordered(param("right"), "right"),
                ),
            };
            let checked = check_root(&source, &[]).unwrap();
            let events = checked
                .plan()
                .body
                .bindings
                .iter()
                .filter_map(|binding| match &binding.operation {
                    Operation::Assert { message, .. } => Some(message.as_str()),
                    Operation::Convert {
                        kind: Conversion::Coerce,
                        ..
                    } => Some("coerce"),
                    Operation::Equal(..) | Operation::NotEqual(..) => Some("equal"),
                    _ => None,
                })
                .collect::<Vec<_>>();
            assert_eq!(events, ["left", "right", "coerce", "equal"]);
            render(&checked).unwrap();
        }
    }
}
