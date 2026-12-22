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
use crate::{ir::StructField, value_lowering::carrier::NativeCarrierSink};
use quote::ToTokens;

#[path = "reference.rs"]
mod reference;

fn emitted(ty: &Type) -> Result<String, RenderError> {
    fold_carrier(ty, &mut NativeCarrierSink).map(|value| value.into_token_stream().to_string())
}

fn old(ty: &Type) -> Result<String, RenderError> {
    reference::rust_type(ty).map(|value| value.into_token_stream().to_string())
}

fn agree(ty: &Type) {
    assert_eq!(emitted(ty), old(ty), "native carrier changed for {ty:?}");
    assert_eq!(
        check_carrier(ty),
        old(ty).map(|_| ()),
        "check outcome changed for {ty:?}"
    );
}

fn unsigned(max: &str) -> Type {
    Type::Unsigned { max: max.into() }
}

fn map() -> Type {
    Type::LedgerMap {
        key: Box::new(Type::Field),
        value: Box::new(Type::Boolean),
    }
}

#[test]
fn every_leaf_and_unsigned_carrier_boundary_matches_frozen_policy() {
    for ty in [
        Type::Unit,
        Type::Boolean,
        Type::Field,
        Type::JubjubPoint,
        Type::OpaqueString,
        Type::OpaqueBytes,
        Type::Bytes { length: 0 },
        Type::Bytes { length: 32 },
        Type::Bytes { length: usize::MAX },
    ] {
        agree(&ty);
    }
    for max in [
        "0",
        "1",
        "255",
        "340282366920938463463374607431768211455",
        "340282366920938463463374607431768211456",
        "452312848583266388373324160190187140051835877600158453279131187530910662655",
        "452312848583266388373324160190187140051835877600158453279131187530910662656",
        "",
        "00",
        "-1",
        " 1",
        "1u128",
        "１２",
    ] {
        agree(&unsigned(max));
    }
}

#[test]
fn foreign_curve_schema_types_emit_distinct_rust_carriers_without_implicit_conversions() {
    let base: Type = serde_json::from_str(r#"{"kind":"secp256k1_base"}"#).unwrap();
    let scalar: Type = serde_json::from_str(r#"{"kind":"secp256k1_scalar"}"#).unwrap();
    let point: Type = serde_json::from_str(r#"{"kind":"secp256k1_point"}"#).unwrap();
    let p256: Type = serde_json::from_str(r#"{"kind":"secp256r1_point"}"#).unwrap();
    for (ty, variant, name) in [
        (&base, Type::Secp256k1Base, "runtime :: Secp256k1Base"),
        (&scalar, Type::Secp256k1Scalar, "runtime :: Secp256k1Scalar"),
        (&point, Type::Secp256k1Point, "runtime :: Secp256k1Point"),
        (&p256, Type::Secp256r1Point, "runtime :: Secp256r1Point"),
    ] {
        assert_eq!(*ty, variant);
        assert_eq!(
            serde_json::from_value::<Type>(serde_json::to_value(ty).unwrap()).unwrap(),
            *ty
        );
        assert_eq!(emitted(ty).unwrap(), name);
        assert!(crate::pure_semantics::coercion::plan_coercion(ty, ty).is_ok());
        assert!(crate::pure_semantics::coercion::plan_coercion(ty, &Type::Field).is_err());
        assert!(crate::pure_semantics::coercion::plan_coercion(&Type::Field, ty).is_err());
    }
    assert!(crate::pure_semantics::coercion::plan_coercion(&base, &scalar).is_err());
    assert!(crate::pure_semantics::coercion::plan_coercion(&scalar, &base).is_err());
    for other in [base, scalar, Type::JubjubPoint] {
        assert!(crate::pure_semantics::coercion::plan_coercion(&point, &other).is_err());
        assert!(crate::pure_semantics::coercion::plan_coercion(&other, &point).is_err());
    }
}

#[test]
fn aggregates_preserve_order_commas_and_vector_lengths() {
    let leaves = [
        Type::Unit,
        Type::Boolean,
        Type::Field,
        unsigned("255"),
        Type::OpaqueString,
        Type::Bytes { length: 8 },
    ];
    for count in 0..=14 {
        agree(&Type::Tuple {
            elements: (0..count)
                .map(|i| leaves[i % leaves.len()].clone())
                .collect(),
        });
    }
    for length in [0, 1, 7, usize::MAX] {
        agree(&Type::Vector {
            element: Box::new(Type::Tuple {
                elements: leaves.to_vec(),
            }),
            length,
        });
    }
    let mut nested = Type::Boolean;
    for _ in 0..10 {
        nested = Type::Tuple {
            elements: vec![
                Type::Field,
                Type::Vector {
                    element: Box::new(nested),
                    length: 3,
                },
            ],
        };
        agree(&nested);
    }
}

#[test]
fn named_carriers_validate_only_names_not_member_semantics() {
    for name in [
        "Example",
        "match",
        "r#match",
        "a$b",
        "λ",
        " /* ordinary */ Example ",
        "",
        "_",
        "not a name",
        "self",
    ] {
        agree(&Type::Struct {
            name: name.into(),
            fields: vec![
                StructField {
                    name: "invalid field!".into(),
                    ty: unsigned("bad"),
                },
                StructField {
                    name: "map".into(),
                    ty: map(),
                },
            ],
        });
        agree(&Type::Enum {
            name: name.into(),
            variants: vec!["invalid variant!".into(), "".into()],
        });
    }
}

#[test]
fn invalid_children_and_map_refusals_keep_declared_order() {
    let invalid_name = Type::Struct {
        name: "bad name".into(),
        fields: vec![],
    };
    let invalid_uint = unsigned("not decimal");
    for first in [invalid_name.clone(), invalid_uint.clone(), map()] {
        for second in [invalid_name.clone(), invalid_uint.clone(), map()] {
            let ty = Type::Tuple {
                elements: vec![first.clone(), second],
            };
            agree(&ty);
            assert_eq!(check_carrier(&ty), check_carrier(&first));
        }
    }
    agree(&Type::Vector {
        element: Box::new(invalid_uint),
        length: 0,
    });
    agree(&Type::LedgerMap {
        key: Box::new(unsigned("bad")),
        value: Box::new(invalid_name),
    });
}

struct NoOutput;
impl CarrierSink for NoOutput {
    type Value = ();
    type Tuple = ();
    fn leaf(&mut self, _: Leaf<'_>) {
        panic!("output before preflight")
    }
    fn tuple(&mut self) {
        panic!("output before preflight")
    }
    fn element(&mut self, _: &mut (), _: ()) {
        panic!("output before preflight")
    }
    fn finish_tuple(&mut self, _: ()) {
        panic!("output before preflight")
    }
    fn vector(&mut self, _: (), _: usize) {
        panic!("output before preflight")
    }
}

#[test]
fn whole_annotation_is_bounded_before_sink_or_owned_refusal() {
    let mut deep = map();
    for _ in 0..60 {
        deep = Type::Vector {
            element: Box::new(deep),
            length: 0,
        };
    }
    assert!(matches!(
        fold_carrier(&deep, &mut NoOutput),
        Err(RenderError::ResourceLimit { .. })
    ));
    let wide = Type::Tuple {
        elements: vec![Type::Boolean; 5000],
    };
    assert!(matches!(
        fold_carrier(&wide, &mut NoOutput),
        Err(RenderError::ResourceLimit { .. })
    ));
    // Named members remain semantically independent but cannot evade budgets.
    let named = Type::Struct {
        name: "bad name".into(),
        fields: vec![StructField {
            name: "hidden".into(),
            ty: deep,
        }],
    };
    assert!(matches!(
        fold_carrier(&named, &mut NoOutput),
        Err(RenderError::ResourceLimit { .. })
    ));
}

#[test]
fn check_sink_owns_no_output_accumulator_or_vector_expansion() {
    assert_eq!(std::mem::size_of::<CheckSink>(), 0);
    assert_eq!(std::mem::size_of::<<CheckSink as CarrierSink>::Value>(), 0);
    assert_eq!(std::mem::size_of::<<CheckSink as CarrierSink>::Tuple>(), 0);
    assert_eq!(
        check_carrier(&Type::Vector {
            element: Box::new(Type::Boolean),
            length: usize::MAX
        }),
        Ok(())
    );
    assert_eq!(
        check_carrier(&Type::Tuple {
            elements: vec![Type::Field; 13]
        }),
        Ok(())
    );
}

/// The optional observer follows the same bounded carrier recursion on the
/// ordinary worker stack. The whole-type guard still wins before any sink.
#[test]
fn observed_carrier_keeps_default_boundary_on_two_mib_worker() {
    std::thread::Builder::new()
        .stack_size(2 * 1024 * 1024)
        .spawn(|| {
            use crate::source_diagnostics::{Owner, RefusalObserver, RefusalSite, Slot};
            use std::cell::Cell;
            struct Capture<'a> {
                leaf: &'a Type,
                calls: Cell<usize>,
            }
            impl RefusalObserver for Capture<'_> {
                fn refused(&self, site: RefusalSite<'_>) {
                    assert_eq!(site.owner, Some(Owner::Type(self.leaf)));
                    assert_eq!(site.slot, Slot::Field("max"));
                    self.calls.set(self.calls.get() + 1);
                }
            }
            fn nested(depth: usize, leaf: Type) -> Type {
                (0..depth).fold(leaf, |ty, _| Type::Vector {
                    element: Box::new(ty),
                    length: 1,
                })
            }
            let valid = nested(47, Type::Field);
            let bad = nested(46, unsigned("bad"));
            let mut leaf = &bad;
            for _ in 0..46 {
                let Type::Vector { element, .. } = leaf else {
                    unreachable!()
                };
                leaf = element;
            }
            let capture = Capture {
                leaf,
                calls: Cell::new(0),
            };
            let plain = fold_carrier(&valid, &mut NativeCarrierSink)
                .unwrap()
                .into_token_stream()
                .to_string();
            let observed = fold_carrier_observed(&valid, &mut NativeCarrierSink, Some(&capture))
                .unwrap()
                .into_token_stream()
                .to_string();
            assert_eq!(observed, plain);
            assert_eq!(capture.calls.get(), 0);
            assert_eq!(
                fold_carrier_observed(&bad, &mut CheckSink, Some(&capture)),
                check_carrier(&bad)
            );
            assert_eq!(capture.calls.get(), 1);
            let over = nested(48, unsigned("bad"));
            assert!(matches!(
                fold_carrier_observed(&over, &mut NoOutput, Some(&capture)),
                Err(RenderError::ResourceLimit { .. })
            ));
            assert_eq!(
                capture.calls.get(),
                1,
                "unavailable preflight must not invent a leaf"
            );
        })
        .unwrap()
        .join()
        .unwrap();
}

// Retained comparison controls for #823. The adapter retains the old vector
// quote/parse operation; it does not copy the proposed shallow construction.
mod vector_construction_equivalence {
    use super::*;

    struct RetainedVectorAdapter;
    impl CarrierSink for RetainedVectorAdapter {
        type Value = syn::Type;
        type Tuple = syn::TypeTuple;
        fn leaf(&mut self, leaf: Leaf<'_>) -> syn::Type {
            NativeCarrierSink.leaf(leaf)
        }
        fn tuple(&mut self) -> syn::TypeTuple {
            NativeCarrierSink.tuple()
        }
        fn element(&mut self, tuple: &mut syn::TypeTuple, value: syn::Type) {
            NativeCarrierSink.element(tuple, value);
        }
        fn finish_tuple(&mut self, tuple: syn::TypeTuple) -> syn::Type {
            NativeCarrierSink.finish_tuple(tuple)
        }
        fn vector(&mut self, element: syn::Type, length: usize) -> syn::Type {
            let length = syn::LitInt::new(&length.to_string(), proc_macro2::Span::call_site());
            syn::parse_quote!(runtime::FixedVector<#element, #length>)
        }
    }

    fn views(ty: &syn::Type) -> (String, String) {
        let file: syn::File = syn::parse_quote!(type RetainedCarrier = #ty;);
        (
            ty.to_token_stream().to_string(),
            prettyplease::unparse(&file),
        )
    }

    fn vector(child: Type, length: usize) -> Type {
        Type::Vector {
            element: Box::new(child),
            length,
        }
    }

    fn shapes(leaf: Type) -> Vec<Type> {
        vec![
            vector(leaf.clone(), 0),
            vector(leaf.clone(), 1),
            vector(vector(leaf.clone(), 1), 0),
            vector(Type::Tuple { elements: vec![] }, 1),
            vector(
                Type::Tuple {
                    elements: vec![leaf.clone()],
                },
                1,
            ),
            Type::Tuple {
                elements: vec![Type::Unit, vector(leaf.clone(), 7), leaf.clone()],
            },
            vector(
                Type::Tuple {
                    elements: vec![Type::Unit, leaf],
                },
                usize::MAX,
            ),
        ]
    }

    #[test]
    fn original_vector_adapter_and_frozen_owner_keep_exact_tokens_and_pretty_bytes() {
        // Independent frozen owner remains authoritative for its original
        // admitted leaf domain, including raw/Unicode named types.
        for leaf in [
            Type::Unit,
            Type::Boolean,
            Type::Field,
            Type::JubjubPoint,
            Type::OpaqueString,
            Type::OpaqueBytes,
            Type::Bytes { length: 0 },
            Type::Bytes { length: 32 },
            unsigned("255"),
            unsigned("340282366920938463463374607431768211456"),
            Type::Struct {
                name: "λ".into(),
                fields: vec![],
            },
            Type::Struct {
                name: "r#match".into(),
                fields: vec![],
            },
            Type::Enum {
                name: "Choice".into(),
                variants: vec!["First".into()],
            },
        ] {
            for ty in shapes(leaf) {
                let frozen = reference::rust_type(&ty).unwrap();
                let old_vector = fold_carrier(&ty, &mut RetainedVectorAdapter).unwrap();
                let proposed = fold_carrier(&ty, &mut NativeCarrierSink).unwrap();
                assert_eq!(
                    views(&old_vector),
                    views(&frozen),
                    "retained adapter: {ty:?}"
                );
                assert_eq!(views(&proposed), views(&frozen), "proposed carrier: {ty:?}");
            }
        }
        // Frozen807 owner intentionally refuses these later runtime carriers.
        // Exact independent expected leaf spelling plus the retained VECTOR
        // operation covers them without pretending the frozen domain expanded.
        for (leaf, expected) in [
            (Type::JubjubScalar, "runtime :: JubjubScalar"),
            (Type::Secp256k1Base, "runtime :: Secp256k1Base"),
            (Type::Secp256k1Scalar, "runtime :: Secp256k1Scalar"),
            (Type::Secp256k1Point, "runtime :: Secp256k1Point"),
            (Type::Secp256r1Base, "runtime :: Secp256r1Base"),
            (Type::Secp256r1Scalar, "runtime :: Secp256r1Scalar"),
            (Type::Secp256r1Point, "runtime :: Secp256r1Point"),
            (Type::Curve25519Base, "runtime :: Curve25519Base"),
            (Type::Curve25519Scalar, "runtime :: Curve25519Scalar"),
            (Type::Curve25519Point, "runtime :: Curve25519Point"),
        ] {
            assert_eq!(emitted(&leaf).unwrap(), expected);
            for ty in shapes(leaf) {
                let old_vector = fold_carrier(&ty, &mut RetainedVectorAdapter).unwrap();
                let proposed = fold_carrier(&ty, &mut NativeCarrierSink).unwrap();
                assert_eq!(
                    views(&proposed),
                    views(&old_vector),
                    "later carrier: {ty:?}"
                );
            }
        }
    }

    #[test]
    fn original_first_refusal_and_observer_occurrence_survive_nested_vector_construction() {
        use crate::source_diagnostics::{Owner, RefusalObserver, RefusalSite, Slot};
        use std::cell::Cell;
        struct First<'a> {
            expected: &'a Type,
            calls: Cell<usize>,
        }
        impl RefusalObserver for First<'_> {
            fn refused(&self, site: RefusalSite<'_>) {
                let Some(Owner::Type(actual)) = site.owner else {
                    panic!("original type owner")
                };
                assert!(
                    std::ptr::eq(actual, self.expected),
                    "original occurrence, not equal clone"
                );
                assert_eq!(site.slot, Slot::Field("max"));
                self.calls.set(self.calls.get() + 1);
            }
        }
        for length in [0, 1, 7] {
            let ty = Type::Tuple {
                elements: vec![
                    vector(unsigned("bad first"), length),
                    Type::Struct {
                        name: "bad later name".into(),
                        fields: vec![],
                    },
                ],
            };
            let Type::Tuple { elements } = &ty else {
                unreachable!()
            };
            let Type::Vector { element, .. } = &elements[0] else {
                unreachable!()
            };
            let capture = First {
                expected: element,
                calls: Cell::new(0),
            };
            let expected = reference::rust_type(&ty).err().unwrap();
            assert_eq!(
                fold_carrier(&ty, &mut RetainedVectorAdapter).err().unwrap(),
                expected
            );
            assert_eq!(
                fold_carrier_observed(&ty, &mut NativeCarrierSink, Some(&capture))
                    .err()
                    .unwrap(),
                expected
            );
            assert_eq!(capture.calls.get(), 1);
        }
    }

    #[test]
    fn moved_named_child_keeps_token_locations_and_does_not_change_parameter_names() {
        // Span has no stable Eq/hygiene identity API. These ranges are a narrow
        // preservation contract for the moved compiler-owned child, not proof
        // that old parser-created aggregate delimiter metadata is identical.
        fn token_locations(
            tokens: proc_macro2::TokenStream,
        ) -> Vec<(String, std::ops::Range<usize>)> {
            tokens
                .into_iter()
                .map(|token| (token.to_string(), token.span().byte_range()))
                .collect()
        }
        let named = Type::Struct {
            name: "λ".into(),
            fields: vec![],
        };
        let child = fold_carrier(&named, &mut NativeCarrierSink).unwrap();
        let locations = token_locations(child.to_token_stream());
        let wrapped = NativeCarrierSink.vector(child, 1);
        let syn::Type::Path(path) = wrapped else {
            panic!("vector type")
        };
        let syn::PathArguments::AngleBracketed(args) =
            &path.path.segments.last().unwrap().arguments
        else {
            panic!("vector arguments")
        };
        let syn::GenericArgument::Type(moved) = &args.args[0] else {
            panic!("child type")
        };
        assert_eq!(token_locations(moved.to_token_stream()), locations);
        let parameters = [crate::ir::Parameter {
            name: "challengeHash".into(),
            ty: named,
        }];
        let before = crate::naming::parameter_idents(&parameters, &["context"]);
        let _ = fold_carrier(&vector(parameters[0].ty.clone(), 0), &mut NativeCarrierSink).unwrap();
        let after = crate::naming::parameter_idents(&parameters, &["context"]);
        assert_eq!(before[0].to_string(), "challengeHash");
        assert_eq!(before[0].to_string(), after[0].to_string());
        assert_eq!(before[0].span().byte_range(), after[0].span().byte_range());
    }
}
