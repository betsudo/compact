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

//! Exact outer carriers share equality; element conversion remains explicit.
use super::*;

fn vector(element: Type, length: usize) -> Type {
    Type::Vector {
        element: Box::new(element),
        length,
    }
}
fn tuple(element: Type, length: usize) -> Type {
    Type::Tuple {
        elements: vec![element; length],
    }
}

#[test]
fn exact_tuple_vector_equality_and_inequality_convert_one_carrier_after_both_children() {
    struct OrderedChildren<'a>(LeafChildren<'a>);
    impl Children<Consumer> for OrderedChildren<'_> {
        fn visit(&mut self, source: &Expr, sink: &mut Consumer) -> Result<Typed<()>, RenderError> {
            assert!(
                sink.conversions.is_empty(),
                "conversion must follow both children"
            );
            self.0.visit(source, sink)
        }
    }
    let left = parameter("left");
    let right = parameter("right");
    for element in [Type::Field, Type::Boolean, uint("255")] {
        let vector = vector(element.clone(), 4);
        let tuple = tuple(element, 4);
        for (lt, rt) in [(&vector, &tuple), (&tuple, &vector)] {
            for negated in [false, true] {
                let mut children = OrderedChildren(LeafChildren {
                    bindings: HashMap::from([("left", (lt, ())), ("right", (rt, ()))]),
                    visits: vec![],
                });
                let mut sink = Consumer::default();
                let result = fold_arithmetic(
                    ArithmeticSource::Equality {
                        negated,
                        left: &left,
                        right: &right,
                    },
                    &mut children,
                    &mut sink,
                )
                .unwrap();
                assert_eq!(result.ty, Type::Boolean);
                assert_eq!(
                    children.0.visits,
                    [
                        std::ptr::from_ref(&left) as usize,
                        std::ptr::from_ref(&right) as usize
                    ]
                );
                assert!(
                    matches!(sink.conversions.as_slice(), [ConversionFacts::Coercion(plan)]
                    if matches!(plan.kind(), crate::pure_semantics::coercion::CoercionKind::Aggregate {
                        source: crate::pure_semantics::coercion::AggregateCarrier::Tuple,
                        target: crate::pure_semantics::coercion::AggregateCarrier::Vector,
                        elements,
                    } if elements.len() == 4 && elements.iter().all(|child| matches!(child.kind(), crate::pure_semantics::coercion::CoercionKind::Identity))))
                );
                assert!(
                    matches!(sink.facts.as_slice(), [ArithmeticFacts::Equality { negated: actual, unit_result: None }] if *actual == negated)
                );
            }
        }
    }
}

#[test]
fn mismatched_lengths_leaves_unsigned_bounds_and_empty_carriers_keep_exact_refusals() {
    let cases = [
        (vector(Type::Field, 4), tuple(Type::Field, 3)),
        (vector(Type::Field, 4), tuple(Type::Boolean, 4)),
        (vector(Type::Field, 4), tuple(uint("255"), 4)),
        (vector(uint("65535"), 4), tuple(uint("255"), 4)),
        (
            vector(Type::Field, 4),
            Type::Tuple {
                elements: vec![Type::Field, Type::Boolean, Type::Field, Type::Field],
            },
        ),
        (vector(Type::Field, 0), tuple(Type::Field, 0)),
    ];
    let left = parameter("left");
    let right = parameter("right");
    for (a, b) in cases {
        for (lt, rt) in [(&a, &b), (&b, &a)] {
            for negated in [false, true] {
                let mut children = LeafChildren {
                    bindings: HashMap::from([("left", (lt, ())), ("right", (rt, ()))]),
                    visits: vec![],
                };
                let mut sink = Consumer::default();
                assert_eq!(
                    fold_arithmetic(
                        ArithmeticSource::Equality {
                            negated,
                            left: &left,
                            right: &right
                        },
                        &mut children,
                        &mut sink,
                    )
                    .err(),
                    Some(RenderError::TypeMismatch {
                        expected: lt.clone(),
                        actual: rt.clone()
                    })
                );
                assert_eq!(children.visits.len(), 2);
                assert!(sink.conversions.is_empty());
                assert!(sink.facts.is_empty());
            }
        }
    }
    // Exact carriers with unsupported element traits retain that refusal before
    // any conversion sink is invoked.
    let element = tuple(Type::Field, 13);
    let a = vector(element.clone(), 2);
    let b = tuple(element, 2);
    let mut children = LeafChildren {
        bindings: HashMap::from([("left", (&a, ())), ("right", (&b, ()))]),
        visits: vec![],
    };
    let mut sink = Consumer::default();
    assert!(matches!(
        fold_arithmetic(
            ArithmeticSource::Equality {
                negated: false,
                left: &left,
                right: &right
            },
            &mut children,
            &mut sink,
        )
        .err(),
        Some(RenderError::UnsupportedTupleOperation { arity: 13, .. })
    ));
    assert!(sink.conversions.is_empty());
    assert!(sink.facts.is_empty());
}

#[test]
fn equality_carrier_refusal_observer_retains_actual_child_or_owner_occurrence() {
    use crate::pure_semantics::{
        body_check::ObservedBodyCheckSink, expression::fold_expression, scope::Scope,
    };
    for negated in [false, true] {
        for missing in [false, true] {
            let vector = vector(Type::Field, 4);
            let wrong = tuple(Type::Boolean, 4);
            let raw = Scope::from([("left", (&vector, ())), ("right", (&wrong, ()))]);
            let left = Box::new(parameter("left"));
            let right = Box::new(parameter(if missing { "missing" } else { "right" }));
            let source = if negated {
                Expr::NotEqual { left, right }
            } else {
                Expr::Equal { left, right }
            };
            let expected = if missing {
                RenderError::UnknownParameter("missing".into())
            } else {
                RenderError::TypeMismatch {
                    expected: vector.clone(),
                    actual: wrong.clone(),
                }
            };
            let mut seen = Vec::new();
            let mut observer = |source: &Expr, _: &RenderError| {
                seen.push(std::ptr::from_ref(source) as usize);
            };
            let result = fold_expression(
                &source,
                &raw,
                &HashMap::<&str, &crate::ir::PureCircuit>::new(),
                &mut ObservedBodyCheckSink::new(&mut observer),
            )
            .map(|typed| typed.ty);
            assert_eq!(result, Err(expected));
            let right = match &source {
                Expr::Equal { right, .. } | Expr::NotEqual { right, .. } => right.as_ref(),
                _ => unreachable!(),
            };
            assert_eq!(
                seen.first(),
                Some(
                    &(if missing {
                        std::ptr::from_ref(right) as usize
                    } else {
                        std::ptr::from_ref(&source) as usize
                    })
                )
            );
        }
    }
}
