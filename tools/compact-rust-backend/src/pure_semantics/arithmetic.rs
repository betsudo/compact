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

//! Complete arithmetic-family semantics over independently visited children.
//! Both operands are visited before any operand-type, maximum or trait checks.
//! Child visitors retain DEFAULT inferred-type bounds before derived recursive
//! equality; coercion's charged relation is deliberately separate.
//! The complete generic Expr/body checker remains a later checkpoint.
use super::{
    children::Children,
    coercion::{exact_tuple_vector_carrier, plan_coercion},
    conversion::ConversionFacts,
    numeric::{
        ArithmeticKind, UnsignedArithmeticStrategy, UnsignedMaximum, checked_unsigned_arithmetic,
        unsigned_maximum,
    },
    sink::{ArithmeticSink, ConversionSink, Typed},
};
use crate::{
    RenderError,
    ir::{ComparisonOperator, Expr, Type},
    native_representation::{Operation, check_tuple_traits},
};

pub(crate) enum ArithmeticSource<'a> {
    Unsigned {
        kind: ArithmeticKind,
        max: &'a str,
        left: &'a Expr,
        right: &'a Expr,
    },
    Field {
        kind: ArithmeticKind,
        left: &'a Expr,
        right: &'a Expr,
    },
    Equality {
        negated: bool,
        left: &'a Expr,
        right: &'a Expr,
    },
    Ordered {
        operator: ComparisonOperator,
        left: &'a Expr,
        right: &'a Expr,
    },
}

impl<'a> ArithmeticSource<'a> {
    fn operands(&self) -> (&'a Expr, &'a Expr) {
        match self {
            Self::Unsigned { left, right, .. }
            | Self::Field { left, right, .. }
            | Self::Equality { left, right, .. }
            | Self::Ordered { left, right, .. } => (left, right),
        }
    }
}

pub(crate) enum ArithmeticFacts {
    Field(ArithmeticKind),
    Unsigned(UnsignedArithmeticStrategy),
    Equality {
        negated: bool,
        unit_result: Option<bool>,
    },
    Ordered(ComparisonOperator),
}

// Unit has exactly one semantic value. This fact does not skip visiting or
// checking either source operand; callers obtain it only after signature checks.
pub(crate) fn unit_equality_result(ty: &Type, negated: bool) -> Option<bool> {
    matches!(ty, Type::Unit).then_some(!negated)
}

#[derive(Clone, Copy, Debug)]
pub(crate) enum Secp256k1Unary {
    Negate,
    Invert,
    PointX,
    PointY,
}

impl Secp256k1Unary {
    pub(crate) fn from_expression(expression: &Expr) -> Option<(Self, &Expr)> {
        Some(match expression {
            Expr::Secp256k1Neg { value } => (Self::Negate, value.as_ref()),
            Expr::Secp256k1Inv { value } => (Self::Invert, value.as_ref()),
            Expr::Secp256k1PointX { value } => (Self::PointX, value.as_ref()),
            Expr::Secp256k1PointY { value } => (Self::PointY, value.as_ref()),
            _ => return None,
        })
    }

    pub(crate) fn result_type(self, operand: &Type) -> Result<Type, RenderError> {
        match self {
            Self::Negate | Self::Invert => {
                // The serialized operation names predate the shared field support.
                if matches!(
                    operand,
                    Type::Secp256k1Base
                        | Type::Secp256k1Scalar
                        | Type::Secp256r1Base
                        | Type::Curve25519Base
                        | Type::Secp256r1Scalar
                        | Type::Curve25519Scalar
                ) {
                    Ok(operand.clone())
                } else {
                    Err(RenderError::ExpectedSecp256k1Field(operand.clone()))
                }
            }
            Self::PointX | Self::PointY => match operand {
                Type::Secp256k1Point => Ok(Type::Secp256k1Base),
                Type::Secp256r1Point => Ok(Type::Secp256r1Base),
                Type::Curve25519Point => Ok(Type::Curve25519Base),
                actual => Err(RenderError::TypeMismatch {
                    expected: Type::Secp256k1Point,
                    actual: actual.clone(),
                }),
            },
        }
    }
}

pub(crate) fn check_field_arithmetic_operand(ty: &Type) -> Result<(), RenderError> {
    if matches!(
        ty,
        Type::Field
            | Type::Secp256k1Base
            | Type::Secp256k1Scalar
            | Type::Secp256r1Base
            | Type::Curve25519Base
            | Type::Secp256r1Scalar
            | Type::Curve25519Scalar
    ) {
        return Ok(());
    }
    Err(RenderError::TypeMismatch {
        expected: Type::Field,
        actual: ty.clone(),
    })
}

pub(crate) fn check_field_arithmetic_pair(left: &Type, right: &Type) -> Result<(), RenderError> {
    check_field_arithmetic_operand(left)?;
    if left != right {
        return Err(RenderError::TypeMismatch {
            expected: left.clone(),
            actual: right.clone(),
        });
    }
    Ok(())
}

pub(crate) fn fold_arithmetic<S: ArithmeticSink + ConversionSink, C: Children<S>>(
    source: ArithmeticSource<'_>,
    children: &mut C,
    sink: &mut S,
) -> Result<Typed<S::Value>, RenderError> {
    let (left_source, right_source) = source.operands();
    let mut left = children.visit(left_source, sink)?;
    let mut right = children.visit(right_source, sink)?;
    let mut left_conversion = None;
    let mut right_conversion = None;
    // One shared output slot. Child/semantic checks complete before formatting.
    let (facts, ty) = match source {
        ArithmeticSource::Unsigned { kind, max, .. } => {
            let Type::Unsigned { max: left_max } = left.ty else {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Unsigned {
                        max: max.to_owned(),
                    },
                    actual: left.ty,
                });
            };
            let Type::Unsigned { max: right_max } = right.ty else {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Unsigned {
                        max: max.to_owned(),
                    },
                    actual: right.ty,
                });
            };
            let strategy = checked_unsigned_arithmetic(kind, &left_max, &right_max, max)?;
            (
                ArithmeticFacts::Unsigned(strategy),
                Type::Unsigned {
                    max: max.to_owned(),
                },
            )
        }
        ArithmeticSource::Field { kind, .. } => {
            check_field_arithmetic_pair(&left.ty, &right.ty)?;
            (ArithmeticFacts::Field(kind), left.ty)
        }
        ArithmeticSource::Equality { negated, .. } => {
            // Both children have completed before carrier normalization. Admit
            // only a nonempty Tuple with exactly the peer Vector's leaf Types.
            // Checked conversion facts are rendered after all equality checks.
            if right.ty != left.ty {
                if exact_tuple_vector_carrier(&left.ty, &right.ty)? {
                    left_conversion = Some(plan_coercion(&left.ty, &right.ty)?);
                    left.ty = right.ty.clone();
                } else if exact_tuple_vector_carrier(&right.ty, &left.ty)? {
                    right_conversion = Some(plan_coercion(&right.ty, &left.ty)?);
                    right.ty = left.ty.clone();
                }
            }
            if right.ty != left.ty {
                return Err(RenderError::TypeMismatch {
                    expected: left.ty,
                    actual: right.ty,
                });
            }
            check_tuple_traits(
                if negated {
                    Operation::NotEqual
                } else {
                    Operation::Equal
                },
                &left.ty,
            )?;
            (
                ArithmeticFacts::Equality {
                    negated,
                    unit_result: unit_equality_result(&left.ty, negated),
                },
                Type::Boolean,
            )
        }
        ArithmeticSource::Ordered { operator, .. } => {
            for actual in [left.ty, right.ty] {
                let Type::Unsigned { max } = &actual else {
                    return Err(RenderError::ExpectedUnsigned(actual));
                };
                if matches!(unsigned_maximum(max)?, UnsignedMaximum::Wide { .. }) {
                    return Err(RenderError::UnsupportedWideUnsignedOperation {
                        operation: "ordered comparison",
                        max: max.clone(),
                    });
                }
            }
            (ArithmeticFacts::Ordered(operator), Type::Boolean)
        }
    };
    let left = match left_conversion {
        Some(plan) => sink.conversion(ConversionFacts::Coercion(plan), left.output),
        None => left.output,
    };
    let right = match right_conversion {
        Some(plan) => sink.conversion(ConversionFacts::Coercion(plan), right.output),
        None => right.output,
    };
    Ok(Typed {
        output: sink.arithmetic(facts, left, right),
        ty,
    })
}

#[cfg(test)]
mod tests;
