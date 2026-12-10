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

//! New carrier acceptance is checked directly; historical oracle stays frozen.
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
fn native_equal_and_not_equal_normalize_each_tuple_direction_once() {
    for element in [Type::Field, Type::Boolean, uint("255")] {
        let v = vector(element.clone(), 4);
        let t = tuple(element, 4);
        let parameters = HashMap::from([
            ("vector", (&v, syn::parse_quote!(vector_argument))),
            ("tuple", (&t, syn::parse_quote!(tuple_argument))),
        ]);
        for reverse in [false, true] {
            for negated in [false, true] {
                let (left, right) = if reverse {
                    ("tuple", "vector")
                } else {
                    ("vector", "tuple")
                };
                let source = equality(negated, reference(left), reference(right));
                let (result, visits) =
                    visitation::observe(|| observe(&source, &parameters, &HashMap::new()));
                let (expression, statements, ty) = result.unwrap();
                assert_eq!(ty, Type::Boolean);
                assert_eq!(visits.len(), 3);
                assert!(visits.values().all(|count| *count == 1));
                assert_eq!(expression.matches("tuple_argument").count(), 1);
                assert_eq!(expression.matches("vector_argument").count(), 1);
                assert_eq!(expression.matches("FixedVector").count(), 1);
                assert!(expression.contains(if negated { "!=" } else { "==" }));
                assert!(statements.is_empty());
            }
        }
    }
}

#[test]
fn native_carrier_mismatch_and_child_failures_keep_exact_errors_and_one_visit() {
    for (v, t) in [
        (vector(Type::Field, 4), tuple(Type::Field, 3)),
        (vector(Type::Field, 4), tuple(Type::Boolean, 4)),
        (vector(Type::Field, 4), tuple(uint("255"), 4)),
        (vector(uint("65535"), 4), tuple(uint("255"), 4)),
        (vector(Type::Field, 0), tuple(Type::Field, 0)),
    ] {
        for (lt, rt) in [(&v, &t), (&t, &v)] {
            for negated in [false, true] {
                let parameters = HashMap::from([
                    ("left", (lt, syn::parse_quote!(left_argument))),
                    ("right", (rt, syn::parse_quote!(right_argument))),
                ]);
                let source = equality(negated, reference("left"), reference("right"));
                let (result, visits) =
                    visitation::observe(|| observe(&source, &parameters, &HashMap::new()));
                assert_eq!(
                    result.err(),
                    Some(RenderError::TypeMismatch {
                        expected: lt.clone(),
                        actual: rt.clone()
                    })
                );
                assert_eq!(visits.len(), 3);
                assert!(visits.values().all(|count| *count == 1));
            }
        }
    }
    let t = tuple(Type::Field, 4);
    let parameters = HashMap::from([("left", (&t, syn::parse_quote!(left_argument)))]);
    for negated in [false, true] {
        let source = equality(negated, reference("left"), reference("missing"));
        let (result, visits) =
            visitation::observe(|| observe(&source, &parameters, &HashMap::new()));
        assert_eq!(
            result.err(),
            Some(RenderError::UnknownParameter("missing".into()))
        );
        assert_eq!(visits.len(), 3);
        assert!(visits.values().all(|count| *count == 1));
    }
}
