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

//! Nonrecursive operation signatures stay off nested block traversal frames.
use super::*;
use crate::pure_semantics::jubjub::Curve;

pub(super) fn validate(
    binding: &Binding,
    declarations: &Declarations,
    scope: &HashMap<usize, Type>,
    state: &mut Validation,
) -> Result<bool, RecordingGap> {
    let path = &binding.path;
    let ty = &binding.value.ty;
    let use_value = |value: &Value| used(value, scope, declarations, path);
    Ok(match &binding.operation {
        Operation::Literal(literal) => match literal {
            Literal::Unit => *ty == Type::Unit,
            Literal::Boolean(_) => *ty == Type::Boolean,
            Literal::Field(bytes) => {
                *ty == Type::Field
                    && midnight_transient_crypto::curve::Fr::from_le_bytes(bytes).is_some()
            }
            Literal::Unsigned(n) => bound(ty).is_some_and(|max| *n <= max),
            Literal::WideUnsigned(bytes) => wide_literal_fits(bytes, ty),
            Literal::Bytes(bytes) => {
                *ty == (Type::Bytes {
                    length: bytes.len(),
                })
            }
        },
        Operation::EnumVariant { .. }
        | Operation::Default
        | Operation::StructConstruct { .. }
        | Operation::StructProject { .. }
        | Operation::TupleProject { .. }
        | Operation::VectorProject { .. }
        | Operation::Tuple { .. }
        | Operation::Vector { .. } => aggregates::validate(binding, declarations, scope)?,
        Operation::CreateZswapInput { coin } => {
            use_value(coin)?;
            coin.ty == crate::coin_shapes::qualified_coin_type() && *ty == Type::Unit
        }
        Operation::CreateZswapOutput { coin, recipient } => {
            use_value(coin)?;
            use_value(recipient)?;
            coin.ty == crate::coin_shapes::shielded_coin_type()
                && recipient.ty == crate::coin_shapes::shielded_recipient_type()
                && *ty == Type::Unit
        }
        Operation::OwnPublicKey => {
            *ty == crate::ir::NativeWitnessBuiltin::OwnPublicKey.result_type()
        }
        Operation::KernelBlockTimeLessThan { bound }
        | Operation::KernelBlockTimeGreaterThan { bound } => {
            use_value(bound)?;
            bound.ty == uint(&u64::MAX.to_string()) && *ty == Type::Boolean
        }
        Operation::KernelSelf => *ty == crate::ir::contract_address_type(),
        Operation::KernelBalance { token } => {
            use_value(token)?;
            crate::coin_shapes::same_either_instantiation(
                &token.ty,
                &crate::coin_shapes::token_type(),
            ) && *ty == uint(&u128::MAX.to_string())
        }
        Operation::KernelBalanceLessThan { token, amount }
        | Operation::KernelBalanceGreaterThan { token, amount } => {
            use_value(token)?;
            use_value(amount)?;
            crate::coin_shapes::same_either_instantiation(
                &token.ty,
                &crate::coin_shapes::token_type(),
            ) && amount.ty == uint(&u128::MAX.to_string())
                && *ty == Type::Boolean
        }
        Operation::EmitShieldedSpend(value) | Operation::KernelClaim { value, .. } => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 32 }) && *ty == Type::Unit
        }
        Operation::EmitShieldedBurn(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 49 }) && *ty == Type::Unit
        }
        Operation::EmitShieldedMint(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 81 }) && *ty == Type::Unit
        }
        Operation::EmitShieldedReceive(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 578 }) && *ty == Type::Unit
        }
        Operation::EmitUnshieldedSpend(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 145 }) && *ty == Type::Unit
        }
        Operation::EmitUnshieldedReceive(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 145 }) && *ty == Type::Unit
        }
        Operation::EmitUnshieldedMint(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 80 }) && *ty == Type::Unit
        }
        Operation::EmitUnshieldedBurn(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 113 }) && *ty == Type::Unit
        }
        Operation::EmitMisc(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 288 }) && *ty == Type::Unit
        }
        Operation::EmitPaused(value) | Operation::EmitUnpaused(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 0 }) && *ty == Type::Unit
        }
        Operation::KernelMintShielded { domain, amount } => {
            use_value(domain)?;
            use_value(amount)?;
            domain.ty == (Type::Bytes { length: 32 })
                && amount.ty == uint("18446744073709551615")
                && *ty == Type::Unit
        }
        Operation::KernelUnshieldedEffect {
            kind,
            key,
            recipient,
            amount,
        } => {
            use_value(key)?;
            if let Some(recipient) = recipient {
                use_value(recipient)?;
            }
            use_value(amount)?;
            let mint = *kind == crate::ir::KernelUnshieldedEffectKind::Mint;
            let claim = *kind == crate::ir::KernelUnshieldedEffectKind::Claim;
            (if mint {
                key.ty == (Type::Bytes { length: 32 })
            } else {
                super::super::kernel_shapes::is_token_type(&key.ty)
            }) && recipient.is_some() == claim
                && recipient.as_ref().is_none_or(|recipient| {
                    super::super::kernel_shapes::is_recipient_type(&recipient.ty)
                })
                && amount.ty
                    == (if mint {
                        uint(&u64::MAX.to_string())
                    } else {
                        uint(&u128::MAX.to_string())
                    })
                && *ty == Type::Unit
        }
        Operation::PersistentCommit { value, opening } => {
            use_value(value)?;
            use_value(opening)?;
            fixed_aligned_fab_type(&value.ty)
                && opening.ty == (Type::Bytes { length: 32 })
                && *ty == (Type::Bytes { length: 32 })
        }
        Operation::FieldToBytes32(value) => {
            use_value(value)?;
            value.ty == Type::Field && *ty == (Type::Bytes { length: 32 })
        }
        Operation::DegradeToTransient(value) => {
            use_value(value)?;
            value.ty == (Type::Bytes { length: 32 }) && *ty == Type::Field
        }
        Operation::UpgradeFromTransient(value) => {
            use_value(value)?;
            value.ty == Type::Field && *ty == (Type::Bytes { length: 32 })
        }
        Operation::HashToCurve(value) => {
            use_value(value)?;
            aligned_fab_type(&value.ty) && *ty == Type::JubjubPoint
        }
        Operation::TransientHash(value) => {
            use_value(value)?;
            aligned_fab_type(&value.ty) && *ty == Type::Field
        }
        Operation::TransientCommit { value, opening } => {
            use_value(value)?;
            use_value(opening)?;
            aligned_fab_type(&value.ty) && opening.ty == Type::Field && *ty == Type::Field
        }
        Operation::PersistentHash(value) => {
            use_value(value)?;
            fixed_aligned_fab_type(&value.ty) && *ty == (Type::Bytes { length: 32 })
        }
        Operation::Keccak256(value, encoding) => {
            use_value(value)?;
            keccak_input_type(&value.ty, *encoding) && *ty == (Type::Bytes { length: 32 })
        }
        Operation::Sha512(value) => {
            use_value(value)?;
            fixed_aligned_fab_type(&value.ty) && *ty == (Type::Bytes { length: 64 })
        }
        Operation::Add(a, b) | Operation::Subtract(a, b) | Operation::Multiply(a, b) => {
            use_value(a)?;
            use_value(b)?;
            *ty == a.ty
                && crate::pure_semantics::arithmetic::check_field_arithmetic_pair(&a.ty, &b.ty)
                    .is_ok()
        }
        Operation::UnsignedAdd(a, b) => {
            use_value(a)?;
            use_value(b)?;
            unsigned_add_type(&a.ty, &b.ty, ty)
        }
        Operation::UnsignedMultiply(a, b) => {
            use_value(a)?;
            use_value(b)?;
            unsigned_multiply_type(&a.ty, &b.ty, ty)
        }
        Operation::UnsignedSubtract(a, b) => {
            use_value(a)?;
            use_value(b)?;
            bound(&a.ty).is_some() && bound(&b.ty).is_some() && bound(ty).is_some()
        }
        Operation::Compare { left, right, .. } => {
            use_value(left)?;
            use_value(right)?;
            bound(&left.ty).is_some() && bound(&right.ty).is_some() && *ty == Type::Boolean
        }
        Operation::Equal(a, b) | Operation::NotEqual(a, b) => {
            use_value(a)?;
            use_value(b)?;
            equality_type(&a.ty) && a.ty == b.ty && *ty == Type::Boolean
        }
        Operation::JubjubPointX(value) | Operation::JubjubPointY(value) => {
            use_value(value)?;
            value.ty == Type::JubjubPoint && *ty == Type::Field
        }
        Operation::JubjubScalarFromNative(value) => {
            use_value(value)?;
            value.ty == Type::Field && *ty == Type::Field
        }
        Operation::EcMulGenerator(scalar) => {
            use_value(scalar)?;
            let curve = Curve::for_scalar(&scalar.ty);
            scalar.ty == curve.scalar() && *ty == curve.point()
        }
        Operation::EcNeg(value) => {
            use_value(value)?;
            value.ty == Type::JubjubPoint && *ty == Type::JubjubPoint
        }
        Operation::ConstructJubjubPoint { x, y } => {
            use_value(x)?;
            use_value(y)?;
            x.ty == Type::Field && y.ty == Type::Field && *ty == Type::JubjubPoint
        }
        Operation::EcMul { point, scalar } => {
            use_value(point)?;
            use_value(scalar)?;
            let curve = Curve::for_point(&point.ty);
            point.ty == curve.point() && scalar.ty == curve.scalar() && *ty == curve.point()
        }
        Operation::EcAdd { left, right } => {
            use_value(left)?;
            use_value(right)?;
            let point = Curve::for_point(&left.ty).point();
            left.ty == point && right.ty == point && *ty == point
        }
        Operation::Secp256k1Unary { kind, value } => {
            use_value(value)?;
            kind.result_type(&value.ty)
                .is_ok_and(|expected| expected == *ty)
        }
        Operation::Convert { value, kind } => {
            use_value(value)?;
            match kind {
                Conversion::Coerce => coercible(&value.ty, ty),
                Conversion::UnsignedCast => {
                    unsigned_bound(&value.ty).is_some() && unsigned_bound(ty).is_some()
                }
                Conversion::FixedBytes(operation) => operation
                    .result_type(&value.ty)
                    .is_ok_and(|expected| expected == *ty),
                Conversion::JubjubCast => {
                    crate::pure_semantics::conversion::JubjubCast::check(&value.ty, ty).is_ok()
                }
                Conversion::EnumCast => {
                    crate::pure_semantics::conversion::EnumCast::check(&value.ty, ty).is_ok()
                }
                Conversion::Secp256k1BytesCast => {
                    crate::pure_semantics::conversion::Secp256k1BytesCast::check(&value.ty, ty)
                        .is_ok()
                }
            }
        }
        Operation::Merkle { slot, operation } => {
            merkle::validate(*slot, operation, ty, declarations, scope, path)?
        }
        Operation::List { slot, operation } => {
            lists::validate(*slot, operation, ty, declarations, scope, path)?
        }
        Operation::CellRead(slot) => cell(declarations, *slot, path)? == ty && *ty != Type::Unit,
        Operation::CellWrite { slot, value } => {
            use_value(value)?;
            let declared = cell(declarations, *slot, path)?;
            *declared == value.ty && *declared != Type::Unit && *ty == Type::Unit
        }
        Operation::CellWriteCoin {
            slot,
            coin,
            recipient,
        } => {
            use_value(coin)?;
            use_value(recipient)?;
            *cell(declarations, *slot, path)? == crate::coin_shapes::qualified_coin_type()
                && coin.ty == crate::coin_shapes::shielded_coin_type()
                && recipient.ty == crate::coin_shapes::shielded_recipient_type()
                && *ty == Type::Unit
        }
        Operation::SetInsertCoin {
            slot,
            coin,
            recipient,
        } => {
            use_value(coin)?;
            use_value(recipient)?;
            *sets::element(declarations, *slot, path)? == crate::coin_shapes::qualified_coin_type()
                && coin.ty == crate::coin_shapes::shielded_coin_type()
                && recipient.ty == crate::coin_shapes::shielded_recipient_type()
                && *ty == Type::Unit
        }
        Operation::MapMember { .. }
        | Operation::MapLookup { .. }
        | Operation::NestedMapLookup { .. }
        | Operation::NestedMapInsert { .. }
        | Operation::MapInitChild { .. }
        | Operation::MapInsert { .. }
        | Operation::MapRemove { .. }
        | Operation::MapInsertDefault { .. }
        | Operation::MapReset { .. }
        | Operation::MapSize { .. }
        | Operation::MapIsEmpty { .. } => {
            maps::validate(&binding.operation, ty, declarations, scope, path)?
        }
        Operation::SetMember { slot, value }
        | Operation::SetInsert { slot, value }
        | Operation::SetRemove { slot, value } => {
            use_value(value)?;
            let declared = sets::element(declarations, *slot, path)?;
            *declared == value.ty
                && *ty
                    == if matches!(binding.operation, Operation::SetMember { .. }) {
                        Type::Boolean
                    } else {
                        Type::Unit
                    }
        }
        Operation::SetReset { slot }
        | Operation::SetSize { slot }
        | Operation::SetIsEmpty { slot } => {
            sets::element(declarations, *slot, path)?;
            *ty == match binding.operation {
                Operation::SetSize { .. } => uint("18446744073709551615"),
                Operation::SetIsEmpty { .. } => Type::Boolean,
                _ => Type::Unit,
            }
        }
        Operation::CounterRead { slot } => {
            counter(declarations, *slot, path)?;
            *ty == uint("18446744073709551615")
        }
        Operation::CounterIncrement { slot, amount }
        | Operation::CounterDecrement { slot, amount } => {
            counter(declarations, *slot, path)?;
            use_value(amount)?;
            amount.ty == uint("65535") && *ty == Type::Unit
        }
        Operation::CounterReset { slot } => {
            counter(declarations, *slot, path)?;
            *ty == Type::Unit
        }
        Operation::CounterLessThan { slot, threshold } => {
            counter(declarations, *slot, path)?;
            use_value(threshold)?;
            threshold.ty == uint("18446744073709551615") && *ty == Type::Boolean
        }
        Operation::ExternalCall {
            site,
            receiver,
            arguments,
        } => {
            let source = declarations
                .external_site(*site)
                .ok_or_else(|| invalid(path, "unknown private external source site"))?;
            let signature = crate::external_contract_calls::validate_signature(
                &source.declaration,
                &source.circuit,
                arguments.len(),
            )
            .map_err(|error| invalid(path, error.to_string()))?;
            use_value(receiver)?;
            for value in arguments {
                use_value(value)?;
            }
            source.path == *path
                && *receiver == source.receiver
                && *arguments == source.arguments
                && receiver.ty == source.declaration.reference_type
                && signature.result_type == *ty
                && signature
                    .parameter_types
                    .iter()
                    .zip(arguments)
                    .all(|(t, v)| *t == v.ty)
        }
        Operation::Witness {
            declaration,
            arguments,
        } => {
            let witness = declarations
                .witness(*declaration)
                .ok_or_else(|| invalid(path, "unknown witness declaration"))?;
            declarations.types().validate_at(&witness.result, path)?;
            for parameter in &witness.parameters {
                declarations.types().validate_at(&parameter.ty, path)?;
            }
            for value in arguments {
                use_value(value)?;
            }
            witness_result_type(&witness.result)
                && witness.result == *ty
                && witness.parameters.len() == arguments.len()
                && witness
                    .parameters
                    .iter()
                    .zip(arguments)
                    .all(|(p, a)| witness_parameter_type(&p.ty) && p.ty == a.ty)
        }
        Operation::PureCall { .. } => {
            pure::validate(binding, declarations, scope, state)?;
            true
        }
        Operation::Assert { condition, .. } => {
            use_value(condition)?;
            condition.ty == Type::Boolean && *ty == Type::Unit
        }
        Operation::VectorMap { .. }
        | Operation::VectorFold { .. }
        | Operation::Call { .. }
        | Operation::If { .. } => {
            unreachable!("recursive operations are validated by block traversal")
        }
    })
}
