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

//! Frozen native output and real no-syntax family outcomes for conversion controls.
//! The no-syntax visitor is an explicit test protocol, not full body certification.
use super::*;
use crate::pure_semantics::{
    carrier::CheckSink,
    children::Children,
    conversion::{ConversionFacts, ConversionSource, fold_conversion},
    leaf::{LeafSource, fold_leaf},
    sink::{CheckedLeaf, ConversionSink, LeafSink, Typed},
};

struct NoSyntax {
    carrier: CheckSink,
}
impl LeafSink for NoSyntax {
    type Value = ();
    type Binding = ();
    type Carriers = CheckSink;
    fn carriers(&mut self) -> &mut CheckSink {
        &mut self.carrier
    }
    fn leaf(&mut self, _: CheckedLeaf<'_, (), ()>) {}
}
impl ConversionSink for NoSyntax {
    fn conversion(&mut self, _: ConversionFacts, _: ()) {}
}
struct TestChildren<'a> {
    bindings: HashMap<&'a str, (&'a Type, ())>,
}
impl Children<NoSyntax> for TestChildren<'_> {
    fn visit(&mut self, source: &Expr, sink: &mut NoSyntax) -> Result<Typed<()>, RenderError> {
        if let Some(conversion) = conversion_source(source) {
            return fold_conversion(conversion, self, sink);
        }
        let leaf = match source {
            Expr::Unit => LeafSource::Unit,
            Expr::Default { ty } => LeafSource::Default(ty),
            Expr::Boolean { value } => LeafSource::Boolean(*value),
            Expr::FieldLiteral { value } => LeafSource::FieldLiteral(value),
            Expr::BytesLiteral { bytes } => LeafSource::BytesLiteral(bytes),
            Expr::UnsignedLiteral { value, max } => LeafSource::UnsignedLiteral { value, max },
            Expr::Parameter { name } => LeafSource::Parameter(name),
            Expr::EnumVariant { ty, variant } => LeafSource::EnumVariant { ty, variant },
            Expr::KernelSelf { .. } => LeafSource::Effectful,
            _ => unreachable!("test protocol contains only conversion and leaf sources"),
        };
        fold_leaf(leaf, &self.bindings, sink)
    }
}
fn conversion_source(source: &Expr) -> Option<ConversionSource<'_>> {
    match source {
        Expr::FieldCast { value } => Some(ConversionSource::FieldCast { value }),
        Expr::FieldToBytes32 { value } => Some(ConversionSource::FieldToBytes32 { value }),
        Expr::Coerce { value, ty } => Some(ConversionSource::Coerce { value, ty }),
        Expr::UnsignedCast { max, value } => Some(ConversionSource::UnsignedCast { max, value }),
        _ => None,
    }
}
fn compare(source: &Expr, parameters: &HashMap<&str, (&Type, syn::Ident)>) {
    let current = observe(source, parameters, &HashMap::new());
    byte_literal_presentation::assert_matches_old(
        &current,
        &old_oracle::observe(source, parameters, &HashMap::new()),
        &format!("{source:?}"),
    );
    let bindings = parameters
        .iter()
        .map(|(name, (ty, _))| (*name, (*ty, ())))
        .collect();
    let checked = fold_conversion(
        conversion_source(source).unwrap(),
        &mut TestChildren { bindings },
        &mut NoSyntax { carrier: CheckSink },
    )
    .map(|typed| typed.ty);
    assert_eq!(
        checked,
        current.map(|(_, _, ty)| ty),
        "generic consumer {source:?}"
    );
}
fn uint(max: &str) -> Type {
    Type::Unsigned { max: max.into() }
}
fn vector(element: Type, length: usize) -> Type {
    Type::Vector {
        element: Box::new(element),
        length,
    }
}
fn tuple(elements: Vec<Type>) -> Type {
    Type::Tuple { elements }
}

#[test]
fn secp256k1_byte_cast_ir_is_explicit_and_only_accepts_its_exact_type_pairs() {
    let bytes = Type::Bytes { length: 32 };
    let value = serde_json::json!({"kind": "parameter", "name": "value"});
    for (source, target, expected) in [
        (
            &bytes,
            &Type::Secp256k1Base,
            "runtime :: Secp256k1Base :: from_le_bytes_reduced ((argument) . into_array ())",
        ),
        (
            &bytes,
            &Type::Secp256k1Scalar,
            "runtime :: Secp256k1Scalar :: from_le_bytes_reduced ((argument) . into_array ())",
        ),
        (
            &Type::Secp256k1Base,
            &bytes,
            "runtime :: FixedBytes :: < 32 > :: new ((argument) . to_le_bytes ())",
        ),
        (
            &Type::Secp256k1Scalar,
            &bytes,
            "runtime :: FixedBytes :: < 32 > :: new ((argument) . to_le_bytes ())",
        ),
        (
            &bytes,
            &Type::Secp256r1Base,
            "runtime :: Secp256r1Base :: from_le_bytes_reduced ((argument) . into_array ())",
        ),
        (
            &bytes,
            &Type::Secp256r1Scalar,
            "runtime :: Secp256r1Scalar :: from_le_bytes_reduced ((argument) . into_array ())",
        ),
        (
            &Type::Secp256r1Base,
            &bytes,
            "runtime :: FixedBytes :: < 32 > :: new ((argument) . to_le_bytes ())",
        ),
        (
            &Type::Secp256r1Scalar,
            &bytes,
            "runtime :: FixedBytes :: < 32 > :: new ((argument) . to_le_bytes ())",
        ),
    ] {
        let ir = serde_json::json!({"kind": "secp256k1_bytes_cast", "value": value, "ty": target});
        let expression: Expr = serde_json::from_value(ir.clone()).unwrap();
        assert_eq!(serde_json::to_value(&expression).unwrap(), ir);
        let parameters = HashMap::from([("value", (source, syn::parse_quote!(argument)))]);
        let (output, statements, actual) =
            observe(&expression, &parameters, &HashMap::new()).unwrap();
        assert_eq!(output, expected);
        assert!(statements.is_empty());
        assert_eq!(&actual, target);
        assert!(
            crate::pure_semantics::coercion::plan_coercion(source, target).is_err(),
            "explicit cast leaked into coercion"
        );
    }
    for (source, target) in [
        (Type::Bytes { length: 31 }, Type::Secp256k1Base),
        (Type::Secp256k1Scalar, Type::Bytes { length: 33 }),
        (Type::Secp256k1Base, Type::Secp256k1Scalar),
        (Type::Field, Type::Secp256k1Base),
        (Type::Bytes { length: 33 }, Type::Secp256r1Base),
        (Type::Secp256r1Scalar, Type::Bytes { length: 31 }),
        (Type::Secp256r1Base, Type::Secp256r1Scalar),
        (Type::Secp256k1Scalar, Type::Secp256r1Scalar),
        (bytes, Type::Boolean),
    ] {
        let expression = Expr::Secp256k1BytesCast {
            value: Box::new(reference("value")),
            ty: target.clone(),
        };
        let parameters = HashMap::from([("value", (&source, syn::parse_quote!(argument)))]);
        assert_eq!(
            observe(&expression, &parameters, &HashMap::new()),
            Err(RenderError::InvalidSecp256k1BytesCast { source, target })
        );
    }
}

#[test]
fn all_cast_carriers_and_field_conversion_outputs_match_frozen_owner() {
    const TWO_128: &str = "340282366920938463463374607431768211456";
    const MAX_248: &str =
        "452312848583266388373324160190187140051835877600158453279131187530910662655";
    for max in ["0", "15", "255", TWO_128, MAX_248, "01", "bad"] {
        let ty = uint(max);
        let parameters = HashMap::from([("original$source", (&ty, syn::parse_quote!(argument)))]);
        compare(
            &Expr::FieldCast {
                value: Box::new(reference("original$source")),
            },
            &parameters,
        );
        for target in ["0", "15", "255", TWO_128, MAX_248, "01", "bad"] {
            compare(
                &Expr::UnsignedCast {
                    max: target.into(),
                    value: Box::new(reference("original$source")),
                },
                &parameters,
            );
        }
    }
    for ty in [Type::Field, Type::Boolean, uint("255")] {
        let parameters = HashMap::from([("value", (&ty, syn::parse_quote!(argument)))]);
        compare(
            &Expr::FieldToBytes32 {
                value: Box::new(reference("value")),
            },
            &parameters,
        );
    }
}

#[test]
fn paired_child_target_and_kind_failures_keep_exact_priority() {
    for source in [
        Expr::UnsignedCast {
            max: "bad".into(),
            value: Box::new(reference("missing")),
        },
        Expr::UnsignedCast {
            max: "255".into(),
            value: Box::new(reference("missing")),
        },
        Expr::UnsignedCast {
            max: "bad".into(),
            value: Box::new(Expr::KernelSelf { ty: Type::Field }),
        },
        Expr::UnsignedCast {
            max: "255".into(),
            value: Box::new(Expr::FieldLiteral { value: "1".into() }),
        },
        Expr::FieldCast {
            value: Box::new(Expr::FieldLiteral { value: "1".into() }),
        },
        Expr::FieldToBytes32 {
            value: Box::new(Expr::Boolean { value: true }),
        },
        Expr::Coerce {
            value: Box::new(reference("missing")),
            ty: uint("bad"),
        },
        Expr::FieldCast {
            value: Box::new(reference("original_source")),
        },
    ] {
        compare(&source, &HashMap::new());
    }
}

#[test]
fn owned_aggregate_and_identity_coercions_reuse_exact_neutral_relation() {
    for (actual, target) in [
        (uint("255"), uint("15")),
        (uint("15"), Type::Field),
        (uint("bad"), uint("bad")),
        (Type::OpaqueString, Type::OpaqueString),
        (tuple(Vec::new()), tuple(Vec::new())),
        (tuple(Vec::new()), vector(Type::Field, 0)),
        (vector(uint("15"), 0), vector(uint("255"), 0)),
        (
            vector(uint("15"), 1_000_000),
            vector(uint("255"), 1_000_000),
        ),
        (
            vector(tuple(vec![uint("15"), Type::OpaqueBytes]), 2),
            vector(tuple(vec![uint("255"), Type::OpaqueBytes]), 2),
        ),
        (tuple(vec![uint("15"), uint("255")]), vector(Type::Field, 2)),
        (vector(uint("15"), 2), tuple(vec![uint("255"), Type::Field])),
        (
            Type::LedgerMap {
                key: Box::new(Type::Field),
                value: Box::new(Type::Boolean),
            },
            Type::LedgerMap {
                key: Box::new(Type::Field),
                value: Box::new(Type::Boolean),
            },
        ),
    ] {
        let parameters = HashMap::from([("value", (&actual, syn::parse_quote!(argument)))]);
        compare(
            &Expr::Coerce {
                value: Box::new(reference("value")),
                ty: target,
            },
            &parameters,
        );
    }
}

#[test]
fn nested_conversion_visits_each_source_child_once_and_preserves_native_views() {
    let source = Expr::FieldToBytes32 {
        value: Box::new(Expr::FieldCast {
            value: Box::new(Expr::UnsignedCast {
                max: "255".into(),
                value: Box::new(Expr::UnsignedLiteral {
                    value: "7".into(),
                    max: "15".into(),
                }),
            }),
        }),
    };
    compare(&source, &HashMap::new());
    let (result, visits) =
        visitation::observe(|| observe(&source, &HashMap::new(), &HashMap::new()));
    result.unwrap();
    assert_eq!(visits.len(), 4);
    assert!(visits.values().all(|count| *count == 1));
}

#[test]
#[should_panic(expected = "private pure-expression dispatcher selects this family")]
fn wrong_family_private_conversion_adapter_retains_misuse_contract() {
    let _ = crate::pure_conversion_expression(&Expr::Unit, &HashMap::new(), &HashMap::new());
}

mod workers;

#[test]
fn enum_cast_ir_refuses_invalid_numeric_and_enum_pairs() {
    let color = Type::Enum {
        name: "Color".into(),
        variants: vec!["Red".into(), "Green".into(), "Blue".into()],
    };
    for (source, target) in [(Type::Boolean, color.clone()), (color.clone(), color)] {
        let expression = Expr::EnumCast {
            value: Box::new(reference("value")),
            ty: target.clone(),
        };
        let parameters = HashMap::from([("value", (&source, syn::parse_quote!(argument)))]);
        assert_eq!(
            observe(&expression, &parameters, &HashMap::new()),
            Err(RenderError::InvalidEnumCast { source, target })
        );
    }
}
